"""GitHub Releases auto-update checker and downloader for NovaPrism Launcher."""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Callable

import requests

from core.config import APP_VERSION

GITHUB_OWNER = "Leshanchiks"
GITHUB_REPO = "NovaPrism-Launcher"
RELEASES_LATEST_API = f"https://api.github.com/repos/{GITHUB_OWNER}/{GITHUB_REPO}/releases/latest"
RELEASES_PAGE_URL = f"https://github.com/{GITHUB_OWNER}/{GITHUB_REPO}/releases"

_REQUEST_HEADERS = {
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
    "User-Agent": f"NovaPrism-Launcher/{APP_VERSION}",
}

_cached_check: dict[str, Any] | None = None
_cached_at: float = 0.0
_CACHE_TTL = 300.0


def parse_version(raw: str) -> tuple[int, ...]:
    """Parse version tag like 'v1.0.1' into a comparable integer tuple."""
    cleaned = str(raw or "").strip().lstrip("vV")
    nums = [int(x) for x in re.findall(r"\d+", cleaned)]
    return tuple(nums) if nums else (0,)


def is_newer_version(latest: str, current: str) -> bool:
    """Return True if latest semver tuple is strictly greater than current."""
    a = parse_version(latest)
    b = parse_version(current)
    max_len = max(len(a), len(b))
    a_pad = a + (0,) * (max_len - len(a))
    b_pad = b + (0,) * (max_len - len(b))
    return a_pad > b_pad


def _pick_asset(assets: list[dict[str, Any]], name: str) -> dict[str, Any] | None:
    target = name.lower()
    for a in assets:
        if str(a.get("name", "")).lower() == target:
            return {
                "name": a.get("name"),
                "url": a.get("browser_download_url"),
                "size": int(a.get("size") or 0),
            }
    return None


def check_for_update(
    current_version: str = APP_VERSION,
    force: bool = False,
    timeout: float = 10.0,
) -> dict[str, Any]:
    """Check GitHub latest release for a newer version of NovaPrism Launcher."""
    global _cached_check, _cached_at
    now = time.monotonic()
    if not force and _cached_check is not None and (now - _cached_at) < _CACHE_TTL:
        if _cached_check.get("current_version") == current_version:
            return dict(_cached_check)

    try:
        resp = requests.get(RELEASES_LATEST_API, headers=_REQUEST_HEADERS, timeout=timeout)
        if resp.status_code == 404:
            return {
                "ok": False,
                "current_version": current_version,
                "latest_version": current_version,
                "update_available": False,
                "error": "No published releases found on GitHub yet.",
                "html_url": RELEASES_PAGE_URL,
            }
        resp.raise_for_status()
        data = resp.json()

        tag = str(data.get("tag_name") or "").strip()
        latest_clean = tag.lstrip("vV") or current_version
        assets = data.get("assets") or []
        setup_asset = _pick_asset(assets, "NovaPrismSetup.exe")
        exe_asset = _pick_asset(assets, "NovaPrism.exe")
        has_binary = bool(setup_asset or exe_asset)

        result = {
            "ok": True,
            "current_version": current_version,
            "latest_version": latest_clean,
            "tag_name": tag or f"v{latest_clean}",
            "update_available": bool(has_binary and is_newer_version(latest_clean, current_version)),
            "release_name": data.get("name") or f"NovaPrism {tag}",
            "notes": (data.get("body") or "").strip(),
            "html_url": data.get("html_url") or RELEASES_PAGE_URL,
            "published_at": data.get("published_at") or "",
            "setup_asset": setup_asset,
            "exe_asset": exe_asset,
            "is_frozen": bool(getattr(sys, "frozen", False)),
            "error": "",
        }
        _cached_check = dict(result)
        _cached_at = now
        return result
    except Exception as exc:
        return {
            "ok": False,
            "current_version": current_version,
            "latest_version": current_version,
            "update_available": False,
            "html_url": RELEASES_PAGE_URL,
            "is_frozen": bool(getattr(sys, "frozen", False)),
            "error": str(exc),
        }


def _choose_download_asset(info: dict[str, Any]) -> tuple[dict[str, Any] | None, str]:
    """Select the cleanest update binary for the current installation type."""
    setup_asset = info.get("setup_asset")
    exe_asset = info.get("exe_asset")
    is_frozen = bool(getattr(sys, "frozen", False))

    if is_frozen:
        exe_dir = Path(sys.executable).resolve().parent
        is_folder_install = (exe_dir / "_internal").exists()
        if not is_folder_install and exe_asset:
            return exe_asset, "standalone_exe"
    if setup_asset:
        return setup_asset, "setup_exe"
    if exe_asset:
        return exe_asset, "standalone_exe"
    return None, ""


def _ps_escape(val: str) -> str:
    return val.replace("'", "''")


def download_and_apply_update(
    release_info: dict[str, Any] | None = None,
    on_progress: Callable[[float, str, str], None] | None = None,
    on_exit_request: Callable[[], None] | None = None,
) -> dict[str, Any]:
    """Download the latest release binary from GitHub and apply it cleanly."""
    info = release_info if (release_info and release_info.get("setup_asset") or (release_info or {}).get("exe_asset")) else check_for_update(force=True)
    if not info.get("ok"):
        raise RuntimeError(info.get("error") or "Failed to fetch release info from GitHub.")

    asset, mode = _choose_download_asset(info)
    if not asset or not asset.get("url"):
        raise RuntimeError("No downloadable Windows installer or executable found in the GitHub release.")

    update_dir = Path(tempfile.gettempdir()) / "NovaPrismUpdate"
    update_dir.mkdir(parents=True, exist_ok=True)
    dest_path = update_dir / str(asset["name"])
    tmp_path = update_dir / f"{asset['name']}.part"

    if on_progress:
        on_progress(2.0, "connecting", str(asset["name"]))

    with requests.get(asset["url"], headers={"User-Agent": _REQUEST_HEADERS["User-Agent"]}, stream=True, timeout=60) as resp:
        resp.raise_for_status()
        total = int(resp.headers.get("Content-Length") or asset.get("size") or 0)
        downloaded = 0
        last_emit = 0.0
        with tmp_path.open("wb") as fh:
            for chunk in resp.iter_content(chunk_size=65536):
                if not chunk:
                    continue
                fh.write(chunk)
                downloaded += len(chunk)
                now = time.monotonic()
                if on_progress and (now - last_emit >= 0.08 or (total > 0 and downloaded >= total)):
                    last_emit = now
                    pct = min(96.0, 4.0 + (downloaded / total) * 92.0) if total > 0 else 50.0
                    mb_done = downloaded / (1024 * 1024)
                    mb_tot = total / (1024 * 1024) if total > 0 else 0.0
                    detail = f"{mb_done:.1f} / {mb_tot:.1f} MB" if total > 0 else f"{mb_done:.1f} MB"
                    on_progress(pct, "downloading", detail)

    os.replace(tmp_path, dest_path)

    if on_progress:
        on_progress(98.0, "applying", str(dest_path.name))

    is_frozen = bool(getattr(sys, "frozen", False))
    pid = os.getpid()

    if not is_frozen:
        subprocess.Popen([str(dest_path)], cwd=str(update_dir))
        if on_progress:
            on_progress(100.0, "launched_setup", str(dest_path.name))
        return {"started": True, "will_exit": False, "mode": "source_setup", "path": str(dest_path)}

    exe_path = Path(sys.executable).resolve()
    exe_dir = exe_path.parent

    if mode == "setup_exe":
        subprocess.Popen(
            [
                str(dest_path),
                "--target",
                str(exe_dir),
                "--wait-pid",
                str(pid),
                "--auto-update",
                "--relaunch",
            ],
            cwd=str(update_dir),
        )
    else:
        ps_script = update_dir / "apply_exe_update.ps1"
        ps_body = (
            f"$targetPid = {pid}\n"
            f"$src = '{_ps_escape(str(dest_path))}'\n"
            f"$dst = '{_ps_escape(str(exe_path))}'\n"
            f"$wd = '{_ps_escape(str(exe_dir))}'\n"
            "for ($i = 0; $i -lt 60; $i++) {\n"
            "  if (-not (Get-Process -Id $targetPid -ErrorAction SilentlyContinue)) { break }\n"
            "  Start-Sleep -Milliseconds 250\n"
            "}\n"
            "Start-Sleep -Milliseconds 350\n"
            "for ($retry = 0; $retry -lt 15; $retry++) {\n"
            "  try { Copy-Item -LiteralPath $src -Destination $dst -Force; break } catch { Start-Sleep -Milliseconds 400 }\n"
            "}\n"
            "Start-Process -FilePath $dst -WorkingDirectory $wd\n"
            "Remove-Item -LiteralPath $src -Force -ErrorAction SilentlyContinue\n"
        )
        ps_script.write_text(ps_body, encoding="utf-8")
        subprocess.Popen(
            [
                "powershell",
                "-NoProfile",
                "-WindowStyle",
                "Hidden",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(ps_script),
            ],
            cwd=str(update_dir),
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )

    if on_progress:
        on_progress(100.0, "restarting", str(dest_path.name))
    if on_exit_request:
        on_exit_request()
    return {"started": True, "will_exit": True, "mode": mode, "path": str(dest_path)}
