"""GitHub Releases auto-update checker and downloader for NovaPrism Launcher."""

from __future__ import annotations

import os
import hashlib
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path
from typing import Any, Callable

import requests

from core.config import APP_VERSION, BASE_DIR, DATA_DIR

GITHUB_OWNER = "Leshanchiks"
GITHUB_REPO = "NovaPrism-Launcher"
RELEASES_LATEST_API = f"https://api.github.com/repos/{GITHUB_OWNER}/{GITHUB_REPO}/releases/latest"
RELEASES_PAGE_URL = f"https://github.com/{GITHUB_OWNER}/{GITHUB_REPO}/releases"
MAIN_BRANCH_ZIP_URL = f"https://codeload.github.com/{GITHUB_OWNER}/{GITHUB_REPO}/zip/refs/heads/main"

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
    def parts(version):
        base, _, suffix = str(version).split("+",1)[0].partition("-")
        return parse_version(base), suffix.lower()
    a, pre_a = parts(latest)
    b, pre_b = parts(current)
    max_len = max(len(a), len(b))
    a_pad = a + (0,) * (max_len - len(a))
    b_pad = b + (0,) * (max_len - len(b))
    if a_pad != b_pad:
        return a_pad > b_pad
    if not pre_a or not pre_b:
        return bool(pre_b and not pre_a)
    def tokens(value):
        return [(0,int(v)) if v.isdigit() else (1,v) for v in re.findall(r"[a-z]+|[0-9]+", value)]
    return tokens(pre_a)>tokens(pre_b)


def _pick_asset(assets: list[dict[str, Any]], name: str) -> dict[str, Any] | None:
    target = name.lower()
    for a in assets:
        if str(a.get("name", "")).lower() == target:
            return {
                "name": a.get("name"),
                "url": a.get("browser_download_url"),
                "size": int(a.get("size") or 0),
                "digest": str(a.get("digest") or ""),
            }
    return None


def check_for_update(
    current_version: str = APP_VERSION,
    force: bool = False,
    timeout: float = 10.0,
    channel: str = "stable",
    tag: str = "",
) -> dict[str, Any]:
    """Check GitHub latest release for a newer version of NovaPrism Launcher."""
    global _cached_check, _cached_at
    now = time.monotonic()
    if not tag and not force and _cached_check is not None and (now - _cached_at) < _CACHE_TTL:
        if _cached_check.get("current_version") == current_version and _cached_check.get("channel")==channel:
            return dict(_cached_check)

    try:
        url = RELEASES_LATEST_API
        if tag or channel=="preview":
            url = url.rsplit("/",1)[0]
        resp = requests.get(url, headers=_REQUEST_HEADERS, timeout=timeout)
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
        if isinstance(data,list):
            data = next((x for x in data if not x.get("draft") and (not tag or x["tag_name"]==tag)
                         and any(_pick_asset(x.get("assets",[]),n) for n in ("NovaPrism.exe","NovaPrismSetup.exe"))),None)
            if not data:
                raise ValueError("Нет доступного релиза")
        selected = bool(tag)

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
            "channel":channel,
            "release_name": data.get("name") or f"NovaPrism {tag}",
            "notes": (data.get("body") or "").strip(),
            "html_url": data.get("html_url") or RELEASES_PAGE_URL,
            "published_at": data.get("published_at") or "",
            "setup_asset": setup_asset,
            "exe_asset": exe_asset,
            "is_frozen": bool(getattr(sys, "frozen", False)),
            "error": "",
        }
        if selected:
            return result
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

    try:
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
    
        verify_file(tmp_path,asset,total)
        os.replace(tmp_path, dest_path)
    finally:
        tmp_path.unlink(missing_ok=True)


    if on_progress:
        on_progress(98.0, "applying", str(dest_path.name))

    is_frozen = bool(getattr(sys, "frozen", False))
    pid = os.getpid()

    # Drop any previous live_patch before switching to a fresh release binary
    shutil.rmtree(DATA_DIR / "live_patch", ignore_errors=True)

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


def force_update_from_main(
    on_progress: Callable[[float, str, str], None] | None = None,
    on_exit_request: Callable[[], None] | None = None,
) -> dict[str, Any]:
    """Download latest code/UI from GitHub main branch, apply patch/files, and relaunch."""
    import json

    update_dir = Path(tempfile.gettempdir()) / "NovaPrismUpdate"
    update_dir.mkdir(parents=True, exist_ok=True)
    zip_path = update_dir / "main.zip"
    tmp_path = update_dir / "main.zip.part"

    if on_progress:
        on_progress(5.0, "connecting", "GitHub main")

    with requests.get(MAIN_BRANCH_ZIP_URL, headers={"User-Agent": _REQUEST_HEADERS["User-Agent"]}, stream=True, timeout=60) as resp:
        resp.raise_for_status()
        total = int(resp.headers.get("Content-Length") or 0)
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
                    pct = min(88.0, 8.0 + (downloaded / total) * 80.0) if total > 0 else 55.0
                    mb_done = downloaded / (1024 * 1024)
                    mb_tot = total / (1024 * 1024) if total > 0 else 0.0
                    detail = f"{mb_done:.1f} / {mb_tot:.1f} MB" if total > 0 else f"{mb_done:.1f} MB"
                    on_progress(pct, "downloading", detail)

    os.replace(tmp_path, zip_path)
    if on_progress:
        on_progress(92.0, "applying", "main.zip")

    is_frozen = bool(getattr(sys, "frozen", False))
    target_root = (DATA_DIR / "live_patch") if is_frozen else BASE_DIR
    target_root.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(zip_path, "r") as zf:
        names = zf.namelist()
        root_prefix = names[0].split("/", 1)[0] + "/" if names and "/" in names[0] else ""
        stage_dir = update_dir / "main_stage"
        if stage_dir.exists():
            shutil.rmtree(stage_dir, ignore_errors=True)
        stage_dir.mkdir(parents=True, exist_ok=True)

        extracted = 0
        for info in zf.infolist():
            if info.is_dir() or not info.filename.startswith(root_prefix):
                continue
            rel = info.filename[len(root_prefix):].lstrip("/")
            if not (rel.startswith("core/") or rel.startswith("ui/") or rel == "main.py"):
                continue
            out_p = (stage_dir / rel).resolve()
            if stage_dir.resolve() not in out_p.parents:
                continue
            out_p.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info, "r") as src, out_p.open("wb") as dst:
                shutil.copyfileobj(src, dst)
            extracted += 1

        if extracted == 0:
            raise RuntimeError("Архив main.zip не содержит файлов core/ или ui/.")

        for sub in ("core", "ui"):
            src_sub = stage_dir / sub
            dst_sub = target_root / sub
            if src_sub.is_dir():
                if dst_sub.exists():
                    shutil.rmtree(dst_sub, ignore_errors=True)
                shutil.copytree(src_sub, dst_sub)
        if (stage_dir / "main.py").is_file() and not is_frozen:
            shutil.copy2(stage_dir / "main.py", target_root / "main.py")

    if is_frozen:
        exe_mtime = Path(sys.executable).resolve().stat().st_mtime
        manifest = {
            "base_version": APP_VERSION,
            "exe_mtime": exe_mtime,
            "updated_at": time.time(),
        }
        (target_root / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    # Relaunch app after current process exits cleanly
    pid = os.getpid()
    ps_script = update_dir / "relaunch_main.ps1"
    launch_exe = str(Path(sys.executable).resolve())
    launch_args = "" if is_frozen else f" -ArgumentList '\"{BASE_DIR / 'main.py'}\"'"
    launch_wd = str(Path(sys.executable).resolve().parent if is_frozen else BASE_DIR)
    ps_body = (
        f"$targetPid = {pid}\n"
        "for ($i = 0; $i -lt 50; $i++) {\n"
        "  if (-not (Get-Process -Id $targetPid -ErrorAction SilentlyContinue)) { break }\n"
        "  Start-Sleep -Milliseconds 200\n"
        "}\n"
        "Start-Sleep -Milliseconds 250\n"
        f"Start-Process -FilePath '{_ps_escape(launch_exe)}'{launch_args} -WorkingDirectory '{_ps_escape(launch_wd)}'\n"
    )
    ps_script.write_text(ps_body, encoding="utf-8")
    subprocess.Popen(
        ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-ExecutionPolicy", "Bypass", "-File", str(ps_script)],
        cwd=str(update_dir),
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )

    if on_progress:
        on_progress(100.0, "restarting", "GitHub main")
    if on_exit_request:
        on_exit_request()
    return {"started": True, "will_exit": True, "mode": "force_main", "path": str(target_root)}

def verify_file(path, asset, total):
    try:
        size = path.stat().st_size
        if not size or any(n and size!=n for n in (total, asset.get("size"))):
            raise ValueError("Размер файла обновления не совпадает")
        digest = asset.get("digest")
        if digest:
            with path.open("rb") as fh:
                actual = "sha256:"+hashlib.file_digest(fh,"sha256").hexdigest()
            if digest.lower()!=actual:
                raise ValueError("SHA-256 не совпадает")
    except Exception:
        path.unlink(missing_ok=True)
        raise


def releases():
    r = requests.get(RELEASES_LATEST_API.rsplit("/",1)[0],headers=_REQUEST_HEADERS,timeout=10)
    r.raise_for_status()
    return [dict(tag=x["tag_name"],notes=(x.get("body") or "")[:5000],
                 preview=bool(x.get("prerelease")),older=is_newer_version(APP_VERSION,x["tag_name"]))
            for x in r.json() if not x.get("draft") and
            any(_pick_asset(x.get("assets",[]),n) for n in ("NovaPrism.exe","NovaPrismSetup.exe"))]
