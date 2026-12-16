"""Instance management, Prism Launcher importer, and .mrpack support."""

from __future__ import annotations

import base64
import concurrent.futures
import configparser
import hashlib
import json
import os
import re
import shutil
import threading
import time
import tomllib
import uuid
import zipfile
from pathlib import Path
from typing import Any, Callable

import minecraft_launcher_lib as mll
import requests
from PIL import Image
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .config import INSTANCES_DIR, SHARED_MC_DIR, ensure_dirs, get_effective_language, load_json, load_settings, save_json
from .options_preset import apply_game_options_to_instance, parse_options_txt_to_preset

INSTANCE_META_FILE = ".nova_instance.json"
MODS_META_FILE = ".nova_mods.json"

MILLIDA_API_V2 = "https://api.millida.net/v2"
MILLIDA_CODE_ALPHABET = set("ABCDEFGHJKLMNPQRSTUVWXYZ23456789")
MILLIDA_ALLOWED_FILE_HOSTS = {
    "cdn.modrinth.com",
    "api.modrinth.com",
    "mediafilez.forgecdn.net",
    "edge.forgecdn.net",
    "media.forgecdn.net",
    "cdn.millida.net",
}


def normalize_millida_code(raw: str) -> str:
    """Extract and validate an 8-char Millida share code from a code or millida.net/p/<code> URL."""
    s = str(raw or "").strip()
    if not s:
        return ""
    s = s.split("?", 1)[0].split("#", 1)[0].rstrip("/")
    if "/" in s:
        s = s.rsplit("/", 1)[-1]
    code = "".join(ch for ch in s.upper() if ch.isalnum())
    if len(code) != 8 or any(ch not in MILLIDA_CODE_ALPHABET for ch in code):
        return ""
    return code


def _make_dl_session(pool_size: int = 16) -> requests.Session:
    """Create a Keep-Alive requests session with automatic transient retries."""
    sess = requests.Session()
    retry = Retry(
        total=2,
        backoff_factor=0.2,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=("GET", "HEAD"),
    )
    adapter = HTTPAdapter(pool_connections=pool_size, pool_maxsize=pool_size, max_retries=retry)
    sess.mount("https://", adapter)
    sess.mount("http://", adapter)
    sess.headers.update({"User-Agent": "NovaPrismLauncher/1.1"})
    return sess

COVER_PRESETS = [
    "emerald",
    "violet",
    "cyan",
    "amber",
    "rose",
    "indigo",
]

VIDEO_BANNER_EXTS = {".mp4", ".webm", ".mov", ".m4v", ".ogg"}
IMAGE_BANNER_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"}


def _slugify(name: str) -> str:
    clean = re.sub(r"[^a-zA-Z0-9_-]+", "-", name.strip()).strip("-").lower()
    return clean or f"instance-{uuid.uuid4().hex[:6]}"


def _unique_dir_name(base_name: str) -> str:
    slug = _slugify(base_name)
    candidate = slug
    counter = 2
    while (INSTANCES_DIR / candidate).exists():
        candidate = f"{slug}-{counter}"
        counter += 1
    return candidate


def _resolve_project_url(
    source: str,
    project_id: str,
    slug: str = "",
    stored_url: str = "",
    project_type: str = "mod",
) -> str:
    if stored_url:
        return str(stored_url)
    src = (source or "").lower()
    pid = str(project_id or "").strip()
    sl = str(slug or "").strip()
    if src == "modrinth" and (sl or pid):
        mr_type = "resourcepack" if project_type == "resourcepack" else ("shader" if project_type == "shader" else "mod")
        return f"https://modrinth.com/{mr_type}/{sl or pid}"
    if src == "curseforge" and (sl or pid):
        cf_sec = "texture-packs" if project_type == "resourcepack" else ("shaders" if project_type == "shader" else "mc-mods")
        return f"https://www.curseforge.com/minecraft/{cf_sec}/{sl}" if sl else f"https://www.curseforge.com/projects/{pid}"
    return ""


def _read_jar_mod_meta(jar_path: Path) -> dict[str, str]:
    """Read display name, version, and optional embedded icon from a mod JAR."""
    info: dict[str, str] = {}
    try:
        with zipfile.ZipFile(jar_path, "r") as zf:
            names = set(zf.namelist())
            icon_entry = ""
            if "fabric.mod.json" in names:
                data = json.loads(zf.read("fabric.mod.json").decode("utf-8", errors="ignore"))
                if data.get("name"):
                    info["name"] = str(data["name"]).strip()
                if data.get("version"):
                    info["version"] = str(data["version"]).strip()
                ic = data.get("icon")
                if isinstance(ic, str):
                    icon_entry = ic
                elif isinstance(ic, dict) and ic:
                    icon_entry = str(next(iter(ic.values())))
            elif "quilt.mod.json" in names:
                data = json.loads(zf.read("quilt.mod.json").decode("utf-8", errors="ignore"))
                md = ((data.get("quilt_loader") or {}).get("metadata") or {})
                if md.get("name"):
                    info["name"] = str(md["name"]).strip()
                ver = (data.get("quilt_loader") or {}).get("version")
                if ver:
                    info["version"] = str(ver).strip()
                if isinstance(md.get("icon"), str):
                    icon_entry = md["icon"]
            else:
                toml_name = "META-INF/neoforge.mods.toml" if "META-INF/neoforge.mods.toml" in names else (
                    "META-INF/mods.toml" if "META-INF/mods.toml" in names else ""
                )
                if toml_name:
                    parsed = tomllib.loads(zf.read(toml_name).decode("utf-8", errors="ignore"))
                    mods = parsed.get("mods") or []
                    if isinstance(mods, list) and mods and isinstance(mods[0], dict):
                        m0 = mods[0]
                        if m0.get("displayName"):
                            info["name"] = str(m0["displayName"]).strip()
                        v = str(m0.get("version") or "").strip()
                        if v and v != "${file.jarVersion}":
                            info["version"] = v
                        if m0.get("logoFile"):
                            icon_entry = str(m0["logoFile"]).lstrip("/")
            if icon_entry:
                icon_entry = icon_entry.lstrip("/")
                if icon_entry in names:
                    raw = zf.read(icon_entry)
                    if 0 < len(raw) <= 256 * 1024 and icon_entry.lower().endswith(".png"):
                        info["icon_url"] = "data:image/png;base64," + base64.b64encode(raw).decode("ascii")
    except Exception:
        pass
    return info


def _count_mods(mc_dir: Path) -> tuple[int, int]:
    mods_dir = mc_dir / "mods"
    if not mods_dir.exists():
        return 0, 0
    enabled = 0
    disabled = 0
    for item in mods_dir.iterdir():
        if item.is_file():
            if item.name.endswith(".jar"):
                enabled += 1
            elif item.name.endswith(".jar.disabled"):
                disabled += 1
    return enabled, disabled


_JVM_PRESETS: dict[str, str] = {
    "global": "",
    "aikar": "-XX:+UseG1GC -XX:+ParallelRefProcEnabled -XX:MaxGCPauseMillis=200 -XX:+UnlockExperimentalVMOptions -XX:+DisableExplicitGC -XX:+AlwaysPreTouch -XX:G1NewSizePercent=30 -XX:G1MaxNewSizePercent=40 -XX:G1HeapRegionSize=8M -XX:G1ReservePercent=20",
    "zgc": "-XX:+UseZGC -XX:+ZGenerational -XX:+AlwaysPreTouch -XX:+DisableExplicitGC",
    "shenandoah": "-XX:+UseShenandoahGC -XX:ShenandoahGCMode=iu -XX:+AlwaysPreTouch",
    "g1gc": "-XX:+UseG1GC -XX:+UnlockExperimentalVMOptions -XX:G1NewSizePercent=20 -XX:G1ReservePercent=20 -XX:MaxGCPauseMillis=50",
    "lite": "-XX:+UseSerialGC -XX:MinHeapFreeRatio=5 -XX:MaxHeapFreeRatio=15",
}


def _resolve_preset_jvm_args(preset: dict[str, Any]) -> str:
    mode = str(preset.get("jvm_preset") or "global").lower().strip()
    if mode == "custom":
        return str(preset.get("jvm_args") or "").strip()
    return _JVM_PRESETS.get(mode, "")


class InstanceManager:
    """Manages isolated Minecraft instances inside data/instances."""

    def __init__(self) -> None:
        ensure_dirs()
        self._db_locks: dict[str, threading.RLock] = {}
        self._db_locks_guard = threading.Lock()

    def _get_db_lock(self, key: str) -> threading.RLock:
        with self._db_locks_guard:
            lock = self._db_locks.get(key)
            if lock is None:
                lock = threading.RLock()
                self._db_locks[key] = lock
            return lock

    def _instance_path(self, instance_id: str) -> Path:
        path = INSTANCES_DIR / instance_id
        if not path.exists():
            raise ValueError(f"Инстанс '{instance_id}' не найден.")
        return path

    def get_instance_dir(self, instance_id: str) -> Path:
        return self._instance_path(instance_id)

    def get_mc_dir(self, instance_id: str) -> Path:
        inst = self._instance_path(instance_id)
        mc_dir = inst / ".minecraft"
        mc_dir.mkdir(parents=True, exist_ok=True)
        return mc_dir

    def _read_meta(self, inst_dir: Path) -> dict[str, Any]:
        meta = load_json(inst_dir / INSTANCE_META_FILE, {})
        if not meta:
            return {}
        mc_dir = inst_dir / ".minecraft"
        enabled, disabled = _count_mods(mc_dir)
        meta["mods_enabled"] = enabled
        meta["mods_disabled"] = disabled
        meta["mods_total"] = enabled + disabled
        meta["path"] = str(inst_dir)
        custom_url = ""
        for fname in (".nova_icon.png", ".nova_icon.svg"):
            p = inst_dir / fname
            if p.exists():
                custom_url = f"{p.as_uri()}?v={int(p.stat().st_mtime)}"
                break
        meta["custom_icon_url"] = custom_url

        banner_url = ""
        banner_type = ""
        for p in inst_dir.iterdir():
            if p.is_file() and p.name.startswith(".nova_banner"):
                ext = p.suffix.lower()
                if ext in VIDEO_BANNER_EXTS:
                    banner_url = f"{p.as_uri()}?v={int(p.stat().st_mtime)}"
                    banner_type = "video"
                    break
                if ext in IMAGE_BANNER_EXTS:
                    banner_url = f"{p.as_uri()}?v={int(p.stat().st_mtime)}"
                    banner_type = "image"
                    break
        meta["custom_banner_url"] = banner_url
        meta["custom_banner_type"] = banner_type
        return meta

    def list_instances(self) -> list[dict[str, Any]]:
        ensure_dirs()
        items: list[dict[str, Any]] = []
        for entry in sorted(INSTANCES_DIR.iterdir(), key=lambda p: p.name.lower()):
            if not entry.is_dir():
                continue
            meta_file = entry / INSTANCE_META_FILE
            if not meta_file.exists():
                continue
            meta = self._read_meta(entry)
            if meta:
                items.append(meta)
        items.sort(key=lambda x: (x.get("last_played", 0), x.get("created_at", 0)), reverse=True)
        return items

    def get_instance(self, instance_id: str) -> dict[str, Any]:
        inst_dir = self._instance_path(instance_id)
        meta = self._read_meta(inst_dir)
        if not meta:
            raise ValueError(f"Метаданные инстанса '{instance_id}' повреждены.")
        return meta

    def create_instance(
        self,
        name: str,
        mc_version: str,
        loader: str | None = None,
        loader_version: str = "",
        cover: str | None = None,
        icon: str | None = None,
        ram_mb: int | None = None,
        notes: str = "",
        jvm_args: str | None = None,
        window_width: int | None = None,
        window_height: int | None = None,
        auto_update_mods: bool | None = None,
    ) -> dict[str, Any]:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Введите название сборки.")

        settings = load_settings()
        preset = settings.get("new_instance_preset") or {}
        use_preset = bool(preset.get("enabled", True))

        eff_loader = (loader if loader is not None else (preset.get("loader") if use_preset else "vanilla")) or "vanilla"
        eff_cover = (cover if cover is not None else (preset.get("cover") if use_preset else "emerald")) or "emerald"
        eff_icon = (icon if icon is not None else (preset.get("icon") if use_preset else "prism")) or "prism"
        eff_ram = ram_mb if ram_mb is not None else (int(preset.get("ram_mb") or settings.get("default_ram_mb") or 4096) if use_preset else None)
        eff_jvm = jvm_args if jvm_args is not None else (_resolve_preset_jvm_args(preset) if use_preset else "")
        eff_w = window_width if window_width is not None else (int(preset.get("window_width") or 0) if use_preset else 0)
        eff_h = window_height if window_height is not None else (int(preset.get("window_height") or 0) if use_preset else 0)
        eff_auto_upd = auto_update_mods if auto_update_mods is not None else (bool(preset.get("auto_update_mods", True)) if use_preset else True)

        inst_id = _unique_dir_name(clean_name)
        inst_dir = INSTANCES_DIR / inst_id
        mc_dir = inst_dir / ".minecraft"
        for sub in ("mods", "resourcepacks", "shaderpacks", "config", "saves"):
            (mc_dir / sub).mkdir(parents=True, exist_ok=True)

        meta = {
            "id": inst_id,
            "name": clean_name,
            "mc_version": mc_version.strip(),
            "loader": str(eff_loader).lower().strip() or "vanilla",
            "loader_version": loader_version.strip(),
            "installed_version_id": "",
            "cover": eff_cover if eff_cover in COVER_PRESETS else "emerald",
            "icon": eff_icon or "cube",
            "ram_mb": eff_ram,
            "jvm_args": eff_jvm,
            "java_path": "",
            "window_width": eff_w if eff_w >= 640 else None,
            "window_height": eff_h if eff_h >= 480 else None,
            "auto_update_mods": eff_auto_upd,
            "notes": notes,
            "play_seconds": 0,
            "last_played": 0,
            "created_at": int(time.time()),
        }
        save_json(inst_dir / INSTANCE_META_FILE, meta)
        save_json(inst_dir / MODS_META_FILE, {"mods": {}, "packs": {}})
        if use_preset:
            apply_game_options_to_instance(
                mc_dir,
                preset.get("game_options"),
                mc_version=mc_version.strip(),
                ui_language=get_effective_language(settings),
            )
        return self._read_meta(inst_dir)

    def apply_preset_to_all_instances(self) -> int:
        """Apply current new_instance_preset values and options.txt defaults to all existing instances."""
        settings = load_settings()
        preset = settings.get("new_instance_preset") or {}
        ui_lang = get_effective_language(settings)
        game_opts = preset.get("game_options")
        updates = {
            "ram_mb": int(preset.get("ram_mb") or settings.get("default_ram_mb") or 4096),
            "jvm_args": _resolve_preset_jvm_args(preset),
            "window_width": int(preset.get("window_width") or settings.get("window_width") or 1280),
            "window_height": int(preset.get("window_height") or settings.get("window_height") or 720),
            "auto_update_mods": bool(preset.get("auto_update_mods", True)),
        }
        count = 0
        for inst in self.list_instances():
            self.update_instance(inst["id"], updates)
            if isinstance(game_opts, dict) and game_opts.get("enabled", True):
                apply_game_options_to_instance(
                    self.get_mc_dir(inst["id"]),
                    game_opts,
                    mc_version=inst.get("mc_version", ""),
                    ui_language=ui_lang,
                )
            count += 1
        return count

    def import_options_preset_from_instance(self, instance_id: str) -> dict[str, Any]:
        """Extract options.txt from an existing instance and save as the global preset game_options."""
        mc_dir = self.get_mc_dir(instance_id)
        parsed = parse_options_txt_to_preset(mc_dir)
        return save_settings({"new_instance_preset": {"game_options": parsed}})

    def update_instance(self, instance_id: str, updates: dict[str, Any]) -> dict[str, Any]:
        inst_dir = self._instance_path(instance_id)
        meta = load_json(inst_dir / INSTANCE_META_FILE, {})
        prev_mc = meta.get("mc_version", "")
        prev_loader = (meta.get("loader") or "vanilla").lower()
        prev_loader_ver = meta.get("loader_version") or ""
        allowed_keys = {
            "name",
            "mc_version",
            "loader",
            "loader_version",
            "installed_version_id",
            "cover",
            "icon",
            "ram_mb",
            "jvm_args",
            "java_path",
            "window_width",
            "window_height",
            "auto_update_mods",
            "notes",
            "play_seconds",
            "last_played",
        }
        for key, value in updates.items():
            if key in allowed_keys:
                if key == "loader":
                    meta[key] = str(value or "vanilla").lower().strip() or "vanilla"
                elif key in ("mc_version", "loader_version"):
                    meta[key] = str(value or "").strip()
                else:
                    meta[key] = value

        new_loader = (meta.get("loader") or "vanilla").lower()
        if new_loader == "vanilla":
            meta["loader_version"] = ""

        env_changed = (
            meta.get("mc_version", "") != prev_mc
            or new_loader != prev_loader
            or (meta.get("loader_version") or "") != prev_loader_ver
        )
        if env_changed:
            meta["installed_version_id"] = ""
            if meta.get("mc_version", "") != prev_mc or new_loader != prev_loader:
                db = self._load_mods_db(inst_dir)
                for rec in (db.get("mods") or {}).values():
                    if isinstance(rec, dict):
                        rec["update_available"] = None
                self._save_mods_db(inst_dir, db)

        save_json(inst_dir / INSTANCE_META_FILE, meta)
        return self._read_meta(inst_dir)

    def clone_instance(self, instance_id: str, new_name: str | None = None) -> dict[str, Any]:
        src_dir = self._instance_path(instance_id)
        src_meta = load_json(src_dir / INSTANCE_META_FILE, {})
        clone_name = (new_name or f"{src_meta.get('name', instance_id)} (Копия)").strip()
        new_id = _unique_dir_name(clone_name)
        dst_dir = INSTANCES_DIR / new_id
        shutil.copytree(src_dir, dst_dir)

        dst_meta = load_json(dst_dir / INSTANCE_META_FILE, {})
        dst_meta["id"] = new_id
        dst_meta["name"] = clone_name
        dst_meta["created_at"] = int(time.time())
        dst_meta["last_played"] = 0
        dst_meta["play_seconds"] = 0
        save_json(dst_dir / INSTANCE_META_FILE, dst_meta)
        return self._read_meta(dst_dir)

    def delete_instance(self, instance_id: str) -> None:
        inst_dir = self._instance_path(instance_id)
        shutil.rmtree(inst_dir)

    def set_custom_icon(self, instance_id: str, image_path: str) -> dict[str, Any]:
        """Set a custom PNG/JPG/WebP/ICO/SVG icon for an instance."""
        inst_dir = self._instance_path(instance_id)
        src = Path(image_path)
        if not src.exists():
            raise ValueError("Файл иконки не найден.")

        for old in (".nova_icon.png", ".nova_icon.svg"):
            (inst_dir / old).unlink(missing_ok=True)

        if src.suffix.lower() == ".svg":
            shutil.copy2(src, inst_dir / ".nova_icon.svg")
        else:
            with Image.open(src) as im:
                rgba = im.convert("RGBA")
                rgba.thumbnail((256, 256), Image.Resampling.LANCZOS)
                rgba.save(inst_dir / ".nova_icon.png", format="PNG")

        return self.update_instance(instance_id, {"icon": "custom"})

    def clear_custom_icon(self, instance_id: str, icon: str = "prism") -> dict[str, Any]:
        """Remove custom icon file and revert to a preset icon."""
        inst_dir = self._instance_path(instance_id)
        for old in (".nova_icon.png", ".nova_icon.svg"):
            (inst_dir / old).unlink(missing_ok=True)
        return self.update_instance(instance_id, {"icon": icon or "prism"})

    def set_custom_banner(self, instance_id: str, media_path: str) -> dict[str, Any]:
        """Set a custom image, animated GIF/WebP, or MP4/WebM video banner for an instance."""
        inst_dir = self._instance_path(instance_id)
        src = Path(media_path)
        if not src.exists():
            raise ValueError("Файл баннера не найден.")

        ext = src.suffix.lower()
        if ext not in VIDEO_BANNER_EXTS and ext not in IMAGE_BANNER_EXTS:
            raise ValueError("Поддерживаются форматы: MP4, WebM, MOV, GIF, PNG, JPG, WebP, SVG.")

        for p in list(inst_dir.iterdir()):
            if p.is_file() and p.name.startswith(".nova_banner"):
                p.unlink(missing_ok=True)

        if ext in VIDEO_BANNER_EXTS or ext in {".gif", ".webp", ".svg"}:
            shutil.copy2(src, inst_dir / f".nova_banner{ext}")
        else:
            with Image.open(src) as im:
                rgba = im.convert("RGBA")
                rgba.thumbnail((1200, 600), Image.Resampling.LANCZOS)
                rgba.save(inst_dir / ".nova_banner.png", format="PNG")

        return self._read_meta(inst_dir)

    def clear_custom_banner(self, instance_id: str) -> dict[str, Any]:
        """Remove custom banner and revert to gradient cover."""
        inst_dir = self._instance_path(instance_id)
        for p in list(inst_dir.iterdir()):
            if p.is_file() and p.name.startswith(".nova_banner"):
                p.unlink(missing_ok=True)
        return self._read_meta(inst_dir)

    def open_instance_folder(self, instance_id: str, subfolder: str = "") -> str:
        mc_dir = self.get_mc_dir(instance_id)
        target = mc_dir / subfolder if subfolder else mc_dir
        target.mkdir(parents=True, exist_ok=True)
        os.startfile(str(target))
        return str(target)

    # ---- Installed Mods Management ----

    def _load_mods_db(self, inst_dir: Path) -> dict[str, Any]:
        with self._get_db_lock(str(inst_dir)):
            data = load_json(inst_dir / MODS_META_FILE, {"mods": {}, "packs": {}})
            if not isinstance(data, dict) or not isinstance(data.get("mods"), dict):
                return {"mods": {}, "packs": {}}
            if not isinstance(data.get("packs"), dict):
                data["packs"] = {}
            return data

    def _save_mods_db(self, inst_dir: Path, data: dict[str, Any]) -> None:
        with self._get_db_lock(str(inst_dir)):
            save_json(inst_dir / MODS_META_FILE, data)

    def record_installed_mod(self, instance_id: str, filename: str, record: dict[str, Any]) -> None:
        inst_dir = self._instance_path(instance_id)
        with self._get_db_lock(str(inst_dir)):
            db = self._load_mods_db(inst_dir)
            db["mods"][filename] = record
            self._save_mods_db(inst_dir, db)

    def record_installed_pack(self, instance_id: str, project_type: str, filename: str, record: dict[str, Any]) -> None:
        inst_dir = self._instance_path(instance_id)
        with self._get_db_lock(str(inst_dir)):
            db = self._load_mods_db(inst_dir)
            db["packs"][f"{project_type}:{filename}"] = record
            self._save_mods_db(inst_dir, db)

    def remove_pack_record(self, instance_id: str, project_type: str, filename: str) -> None:
        inst_dir = self._instance_path(instance_id)
        with self._get_db_lock(str(inst_dir)):
            db = self._load_mods_db(inst_dir)
            base = filename[: -len(".disabled")] if filename.endswith(".disabled") else filename
            db["packs"].pop(f"{project_type}:{filename}", None)
            db["packs"].pop(f"{project_type}:{base}", None)
            self._save_mods_db(inst_dir, db)

    def sync_prism_index(self, instance_id: str, force: bool = False) -> bool:
        """Import metadata from Prism Launcher .index/*.pw.toml and jar manifests into .nova_mods.json."""
        inst_dir = self._instance_path(instance_id)
        mc_dir = self.get_mc_dir(instance_id)
        db_file = inst_dir / MODS_META_FILE
        db = self._load_mods_db(inst_dir)
        changed = False

        sections = (
            ("mod", mc_dir / "mods", (".jar",)),
            ("resourcepack", mc_dir / "resourcepacks", (".zip",)),
            ("shader", mc_dir / "shaderpacks", (".zip",)),
        )

        # Fast skip when .index hasn't changed and db already populated
        if not force and db_file.exists():
            db_mtime = db_file.stat().st_mtime
            needs = False
            for ptype, folder, exts in sections:
                idx_dir = folder / ".index"
                if idx_dir.is_dir() and idx_dir.stat().st_mtime > db_mtime:
                    needs = True
                    break
                if ptype == "mod" and folder.is_dir():
                    mods_map = db.get("mods", {})
                    for f in folder.iterdir():
                        if not f.is_file():
                            continue
                        n = f.name
                        base = n[: -len(".disabled")] if n.endswith(".disabled") else n
                        if not any(base.endswith(ext) for ext in exts):
                            continue
                        if base not in mods_map and n not in mods_map:
                            needs = True
                            break
                if needs:
                    break
            if not needs:
                return False

        for ptype, folder, exts in sections:
            if not folder.is_dir():
                continue
            idx_dir = folder / ".index"
            if idx_dir.is_dir():
                for toml_path in idx_dir.glob("*.pw.toml"):
                    try:
                        parsed = tomllib.loads(toml_path.read_text(encoding="utf-8", errors="ignore"))
                    except Exception:
                        continue
                    fname = str(parsed.get("filename") or "").strip()
                    if not fname:
                        continue
                    if not ((folder / fname).exists() or (folder / f"{fname}.disabled").exists()):
                        continue

                    upd = parsed.get("update") or {}
                    dl = parsed.get("download") or {}
                    src = "local"
                    pid = ""
                    vid = ""
                    if isinstance(upd.get("modrinth"), dict):
                        src = "modrinth"
                        pid = str(upd["modrinth"].get("mod-id") or "").strip()
                        vid = str(upd["modrinth"].get("version") or "").strip()
                    elif isinstance(upd.get("curseforge"), dict):
                        src = "curseforge"
                        pid = str(upd["curseforge"].get("project-id") or "").strip()
                        vid = str(upd["curseforge"].get("file-id") or "").strip()

                    pname = str(parsed.get("name") or "").strip()
                    vnum = str(parsed.get("x-prismlauncher-version-number") or "").strip()
                    sha1_val = str(dl.get("hash") or "").strip() if str(dl.get("hash-format") or "").lower() == "sha1" else ""

                    if ptype == "mod":
                        rec = dict(db["mods"].get(fname) or {})
                        prev_rec = dict(rec)
                        if not rec.get("source") or rec.get("source") == "local":
                            rec["source"] = src
                        if not rec.get("project_id") and pid:
                            rec["project_id"] = pid
                        if not rec.get("version_id") and vid:
                            rec["version_id"] = vid
                        if not rec.get("version_number") and vnum:
                            rec["version_number"] = vnum
                        raw_stem = fname.replace(".jar", "")
                        if pname and (not rec.get("project_name") or rec.get("project_name") == raw_stem):
                            rec["project_name"] = pname
                        if not rec.get("sha1") and sha1_val:
                            rec["sha1"] = sha1_val
                        if not rec.get("project_url"):
                            url = _resolve_project_url(rec.get("source", src), rec.get("project_id", pid), rec.get("slug", ""), "", "mod")
                            if url:
                                rec["project_url"] = url
                        if rec != prev_rec:
                            db["mods"][fname] = rec
                            changed = True
                    else:
                        key = f"{ptype}:{fname}"
                        rec = dict(db["packs"].get(key) or {})
                        prev_rec = dict(rec)
                        if not rec.get("source") or rec.get("source") == "local":
                            rec["source"] = src
                        if not rec.get("project_id") and pid:
                            rec["project_id"] = pid
                        if not rec.get("version_id") and vid:
                            rec["version_id"] = vid
                        if not rec.get("version_number") and vnum:
                            rec["version_number"] = vnum
                        if pname and not rec.get("project_name"):
                            rec["project_name"] = pname
                        if not rec.get("project_url"):
                            url = _resolve_project_url(rec.get("source", src), rec.get("project_id", pid), rec.get("slug", ""), "", ptype)
                            if url:
                                rec["project_url"] = url
                        if rec != prev_rec:
                            db["packs"][key] = rec
                            changed = True

            if ptype == "mod":
                for file in folder.iterdir():
                    if not file.is_file():
                        continue
                    name = file.name
                    if name.endswith(".jar"):
                        base_name = name
                    elif name.endswith(".jar.disabled"):
                        base_name = name[: -len(".disabled")]
                    else:
                        continue
                    rec = dict(db["mods"].get(base_name) or db["mods"].get(name) or {})
                    if not rec.get("project_name") or (rec.get("source", "local") == "local" and not rec.get("_jar_scanned")):
                        jar_meta = _read_jar_mod_meta(file)
                        prev_rec = dict(rec)
                        if not rec.get("source"):
                            rec["source"] = "local"
                        if jar_meta.get("name") and (not rec.get("project_name") or rec.get("project_name") == base_name.replace(".jar", "")):
                            rec["project_name"] = jar_meta["name"]
                        if jar_meta.get("version") and not rec.get("version_number"):
                            rec["version_number"] = jar_meta["version"]
                        if jar_meta.get("icon_url") and not rec.get("icon_url"):
                            rec["icon_url"] = jar_meta["icon_url"]
                        rec["_jar_scanned"] = True
                        if rec != prev_rec:
                            db["mods"][base_name] = rec
                            changed = True

        if changed or not db_file.exists():
            self._save_mods_db(inst_dir, db)
        return changed

    def get_pack_records(self, instance_id: str) -> dict[str, dict[str, Any]]:
        inst_dir = self._instance_path(instance_id)
        return self._load_mods_db(inst_dir).get("packs", {})

    def list_installed_mods(self, instance_id: str) -> list[dict[str, Any]]:
        self.sync_prism_index(instance_id)
        inst_dir = self._instance_path(instance_id)
        mc_dir = self.get_mc_dir(instance_id)
        mods_dir = mc_dir / "mods"
        mods_dir.mkdir(parents=True, exist_ok=True)
        db = self._load_mods_db(inst_dir)["mods"]

        results: list[dict[str, Any]] = []
        for file in sorted(mods_dir.iterdir(), key=lambda p: p.name.lower()):
            if not file.is_file():
                continue
            name = file.name
            if name.endswith(".jar"):
                enabled = True
                base_name = name
            elif name.endswith(".jar.disabled"):
                enabled = False
                base_name = name[: -len(".disabled")]
            else:
                continue

            meta = db.get(base_name) or db.get(name) or {}
            src = meta.get("source", "local")
            pid = meta.get("project_id", "")
            slug = meta.get("slug", "")
            proj_url = _resolve_project_url(src, pid, slug, meta.get("project_url", ""), "mod")
            stat = file.stat()
            results.append(
                {
                    "filename": name,
                    "base_filename": base_name,
                    "enabled": enabled,
                    "size_bytes": stat.st_size,
                    "modified_at": int(stat.st_mtime),
                    "source": src,
                    "project_id": pid,
                    "slug": slug,
                    "project_url": proj_url,
                    "project_name": meta.get("project_name") or base_name.replace(".jar", ""),
                    "version_id": meta.get("version_id", ""),
                    "version_number": meta.get("version_number", ""),
                    "icon_url": meta.get("icon_url", ""),
                    "author": meta.get("author", ""),
                    "sha1": meta.get("sha1", ""),
                    "update_available": meta.get("update_available"),
                }
            )
        return results

    def toggle_mod(self, instance_id: str, filename: str) -> list[dict[str, Any]]:
        mc_dir = self.get_mc_dir(instance_id)
        mods_dir = mc_dir / "mods"
        src = mods_dir / filename
        if not src.exists():
            raise ValueError(f"Файл мода '{filename}' не найден.")

        if filename.endswith(".jar.disabled"):
            dst = mods_dir / filename[: -len(".disabled")]
        elif filename.endswith(".jar"):
            dst = mods_dir / f"{filename}.disabled"
        else:
            raise ValueError("Неподдерживаемое расширение файла мода.")

        if dst.exists():
            dst.unlink()
        src.rename(dst)
        return self.list_installed_mods(instance_id)

    def delete_mod(self, instance_id: str, filename: str) -> list[dict[str, Any]]:
        inst_dir = self._instance_path(instance_id)
        mc_dir = self.get_mc_dir(instance_id)
        target = mc_dir / "mods" / filename
        if target.exists():
            target.unlink()
        db = self._load_mods_db(inst_dir)
        base = filename[: -len(".disabled")] if filename.endswith(".disabled") else filename
        db["mods"].pop(filename, None)
        db["mods"].pop(base, None)
        self._save_mods_db(inst_dir, db)
        return self.list_installed_mods(instance_id)

    def list_installed_catalog(self, instance_id: str) -> list[dict[str, Any]]:
        """Return all installed mods, resourcepacks, and shaderpacks for catalog matching."""
        items: list[dict[str, Any]] = []
        for m in self.list_installed_mods(instance_id):
            row = dict(m)
            row["project_type"] = "mod"
            items.append(row)

        inst_dir = self._instance_path(instance_id)
        mc_dir = self.get_mc_dir(instance_id)
        packs_db = self._load_mods_db(inst_dir).get("packs", {})
        for project_type, folder in (("resourcepack", "resourcepacks"), ("shader", "shaderpacks")):
            pdir = mc_dir / folder
            if not pdir.exists():
                continue
            for entry in sorted(pdir.iterdir(), key=lambda p: p.name.lower()):
                name = entry.name
                enabled = not name.endswith(".disabled")
                base_name = name[: -len(".disabled")] if not enabled else name
                meta = packs_db.get(f"{project_type}:{base_name}") or packs_db.get(f"{project_type}:{name}") or {}
                items.append(
                    {
                        "project_type": project_type,
                        "filename": name,
                        "base_filename": base_name,
                        "enabled": enabled,
                        "source": meta.get("source", "local"),
                        "project_id": meta.get("project_id", ""),
                        "slug": meta.get("slug", ""),
                        "project_name": meta.get("project_name") or entry.stem.replace(".disabled", ""),
                        "version_id": meta.get("version_id", ""),
                        "version_number": meta.get("version_number", ""),
                    }
                )
        saves_dir = mc_dir / "saves"
        if saves_dir.exists():
            for entry in sorted(saves_dir.iterdir(), key=lambda p: p.name.lower()):
                if not entry.is_dir() or entry.name.startswith("."):
                    continue
                meta = packs_db.get(f"world:{entry.name}") or {}
                items.append(
                    {
                        "project_type": "world",
                        "filename": entry.name,
                        "base_filename": entry.name,
                        "enabled": True,
                        "source": meta.get("source", "local"),
                        "project_id": meta.get("project_id", ""),
                        "slug": meta.get("slug", ""),
                        "project_name": meta.get("project_name") or entry.name,
                        "version_id": meta.get("version_id", ""),
                        "version_number": meta.get("version_number", ""),
                    }
                )
        return items

    # ---- .mrpack & Prism Launcher Importer ----

    def import_mrpack(
        self,
        mrpack_path: str,
        custom_name: str | None = None,
        progress_cb: Callable[[str, int, int], None] | None = None,
        cancel_event: Any = None,
    ) -> dict[str, Any]:
        """Install a Modrinth .mrpack file into a brand new instance."""
        if cancel_event is not None and cancel_event.is_set():
            raise InterruptedError("Импорт модпака прерван.")
        pack = Path(mrpack_path)
        if not pack.exists():
            raise ValueError("Файл .mrpack не найден.")

        info = mll.mrpack.get_mrpack_information(str(pack))
        with zipfile.ZipFile(pack, "r") as zf:
            index = json.loads(zf.read("modrinth.index.json").decode("utf-8"))

        deps = index.get("dependencies", {})
        mc_version = deps.get("minecraft", "1.21.1")
        loader = "vanilla"
        loader_version = ""
        for candidate in ("fabric-loader", "quilt-loader", "neoforge", "forge"):
            if candidate in deps:
                loader = "fabric" if candidate == "fabric-loader" else ("quilt" if candidate == "quilt-loader" else candidate)
                loader_version = deps[candidate]
                break

        if cancel_event is not None and cancel_event.is_set():
            raise InterruptedError("Импорт модпака прерван.")

        inst_name = (custom_name or info.get("name") or pack.stem).strip()
        instance = self.create_instance(
            name=inst_name,
            mc_version=mc_version,
            loader=loader,
            loader_version=loader_version,
            cover="cyan",
            icon="pack",
            notes=info.get("summary", ""),
        )
        mc_dir = self.get_mc_dir(instance["id"])

        state = {"max": 100}

        def set_status(text: str) -> None:
            if cancel_event is not None and cancel_event.is_set():
                raise InterruptedError("Импорт модпака прерван.")
            if progress_cb:
                progress_cb(text, 0, state["max"])

        def set_progress(val: int) -> None:
            if cancel_event is not None and cancel_event.is_set():
                raise InterruptedError("Импорт модпака прерван.")
            if progress_cb:
                progress_cb("", val, state["max"])

        def set_max(val: int) -> None:
            if cancel_event is not None and cancel_event.is_set():
                raise InterruptedError("Импорт модпака прерван.")
            state["max"] = max(1, val)

        try:
            with zipfile.ZipFile(pack, "r") as zf:
                with zf.open("modrinth.index.json", "r") as fh:
                    mr_index = json.load(fh)

                raw_files = mr_index.get("files", [])
                file_list: list[dict[str, Any]] = []
                for f in raw_files:
                    env = f.get("env")
                    if not env or env.get("client") == "required":
                        file_list.append(f)

                mc_root = mc_dir.resolve()
                total_files = max(1, len(file_list))
                if progress_cb:
                    progress_cb(f"Скачивание модов модпака (0/{total_files})...", 0, total_files)

                tls = threading.local()

                def _worker_session() -> requests.Session:
                    sess = getattr(tls, "session", None)
                    if sess is None:
                        sess = requests.Session()
                        retry = Retry(
                            total=2,
                            backoff_factor=0.2,
                            status_forcelist=(429, 500, 502, 503, 504),
                            allowed_methods=("GET", "HEAD"),
                        )
                        adapter = HTTPAdapter(pool_connections=16, pool_maxsize=16, max_retries=retry)
                        sess.mount("https://", adapter)
                        sess.mount("http://", adapter)
                        sess.headers.update({"User-Agent": "NovaPrismLauncher/1.0"})
                        tls.session = sess
                    return sess

                def _download_mr_entry(entry: dict[str, Any]) -> None:
                    if cancel_event is not None and cancel_event.is_set():
                        raise InterruptedError("Импорт модпака прерван.")
                    rel = str(entry.get("path", "")).lstrip("/\\")
                    out_path = (mc_root / rel).resolve()
                    if mc_root != out_path and mc_root not in out_path.parents:
                        raise ValueError(f"Недопустимый путь в модпаке: {rel}")
                    out_path.parent.mkdir(parents=True, exist_ok=True)
                    expected_sha1 = (entry.get("hashes") or {}).get("sha1", "").lower()

                    if out_path.is_file() and expected_sha1:
                        h_exist = hashlib.sha1()
                        with out_path.open("rb") as ef:
                            for buf in iter(lambda: ef.read(262144), b""):
                                h_exist.update(buf)
                        if h_exist.hexdigest().lower() == expected_sha1:
                            return

                    urls = [u for u in (entry.get("downloads") or []) if u]
                    if not urls:
                        return
                    sess = _worker_session()
                    last_exc: Exception | None = None
                    for url in urls:
                        if cancel_event is not None and cancel_event.is_set():
                            raise InterruptedError("Импорт модпака прерван.")
                        tmp = out_path.with_suffix(out_path.suffix + ".part")
                        try:
                            with sess.get(url, stream=True, timeout=30) as resp:
                                resp.raise_for_status()
                                h_dl = hashlib.sha1() if expected_sha1 else None
                                with tmp.open("wb") as df:
                                    for chunk in resp.iter_content(chunk_size=262144):
                                        if cancel_event is not None and cancel_event.is_set():
                                            df.close()
                                            tmp.unlink(missing_ok=True)
                                            raise InterruptedError("Импорт модпака прерван.")
                                        if chunk:
                                            df.write(chunk)
                                            if h_dl is not None:
                                                h_dl.update(chunk)
                            if h_dl is not None and h_dl.hexdigest().lower() != expected_sha1:
                                tmp.unlink(missing_ok=True)
                                raise ValueError(f"SHA-1 mismatch for {rel}")
                            tmp.replace(out_path)
                            return
                        except InterruptedError:
                            raise
                        except Exception as exc:
                            tmp.unlink(missing_ok=True)
                            last_exc = exc
                    if last_exc is not None:
                        raise last_exc

                if file_list:
                    done_cnt = 0
                    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
                        futures = [pool.submit(_download_mr_entry, f) for f in file_list]
                        for fut in concurrent.futures.as_completed(futures):
                            fut.result()
                            done_cnt += 1
                            if progress_cb and (done_cnt == total_files or done_cnt % 2 == 0 or total_files <= 12):
                                progress_cb(f"Скачивание модов модпака ({done_cnt}/{total_files})...", done_cnt, total_files)

                if cancel_event is not None and cancel_event.is_set():
                    raise InterruptedError("Импорт модпака прерван.")
                if progress_cb:
                    progress_cb("Распаковка конфигов модпака...", total_files, total_files)

                for zname in zf.namelist():
                    if cancel_event is not None and cancel_event.is_set():
                        raise InterruptedError("Импорт модпака прерван.")
                    if (not zname.startswith("overrides/") and not zname.startswith("client-overrides/")) or zf.getinfo(zname).file_size == 0:
                        continue
                    rel_override = zname[len("client-overrides/"):] if zname.startswith("client-overrides/") else zname[len("overrides/"):]
                    out_path = (mc_root / rel_override).resolve()
                    if mc_root != out_path and mc_root not in out_path.parents:
                        continue
                    out_path.parent.mkdir(parents=True, exist_ok=True)
                    with zf.open(zname, "r") as zsrc, out_path.open("wb") as zdst:
                        shutil.copyfileobj(zsrc, zdst, length=262144)

            if cancel_event is not None and cancel_event.is_set():
                raise InterruptedError("Импорт модпака прерван.")
            mll_cb = {"setStatus": set_status, "setProgress": set_progress, "setMax": set_max}
            mll.install.install_minecraft_version(mc_version, str(mc_dir), callback=mll_cb)
            if loader in ("forge", "neoforge", "fabric", "quilt") and loader_version:
                mll.mod_loader.get_mod_loader(loader).install(
                    mc_version,
                    str(mc_dir),
                    loader_version=loader_version,
                    callback=mll_cb,
                )
            launch_ver = mll.mrpack.get_mrpack_launch_version(str(pack))
            self.update_instance(instance["id"], {"installed_version_id": launch_ver})
            return self.get_instance(instance["id"])
        except InterruptedError:
            try:
                self.delete_instance(instance["id"])
            except Exception:
                pass
            raise

    def detect_prism_instances(self) -> list[dict[str, Any]]:
        """Scan %APPDATA%/PrismLauncher/instances (read-only) to offer optional one-click import."""
        appdata = os.environ.get("APPDATA", "")
        if not appdata:
            return []
        prism_dir = Path(appdata) / "PrismLauncher" / "instances"
        if not prism_dir.exists():
            return []

        found: list[dict[str, Any]] = []
        for entry in sorted(prism_dir.iterdir(), key=lambda p: p.name.lower()):
            if not entry.is_dir():
                continue
            cfg_path = entry / "instance.cfg"
            pack_path = entry / "mmc-pack.json"
            mc_dir = entry / ".minecraft"
            if not mc_dir.exists():
                mc_dir = entry / "minecraft"
            if not cfg_path.exists() or not mc_dir.exists():
                continue

            name = entry.name
            try:
                cp = configparser.ConfigParser()
                cp.read(cfg_path, encoding="utf-8")
                if cp.has_option("General", "name"):
                    name = cp.get("General", "name")
            except Exception:
                pass

            mc_ver = "1.20.1"
            loader = "vanilla"
            loader_ver = ""
            if pack_path.exists():
                try:
                    pdata = json.loads(pack_path.read_text(encoding="utf-8"))
                    for comp in pdata.get("components", []):
                        uid = comp.get("uid", "")
                        ver = comp.get("version", "")
                        if uid == "net.minecraft":
                            mc_ver = ver
                        elif uid == "net.fabricmc.fabric-loader":
                            loader, loader_ver = "fabric", ver
                        elif uid == "org.quiltmc.quilt-loader":
                            loader, loader_ver = "quilt", ver
                        elif uid == "net.neoforged":
                            loader, loader_ver = "neoforge", ver
                        elif uid == "net.minecraftforge":
                            loader, loader_ver = "forge", ver
                except Exception:
                    pass

            enabled, disabled = _count_mods(mc_dir)
            found.append(
                {
                    "prism_folder": entry.name,
                    "name": name,
                    "mc_version": mc_ver,
                    "loader": loader,
                    "loader_version": loader_ver,
                    "mods_count": enabled + disabled,
                    "path": str(entry),
                }
            )
        return found

    def import_prism_instance(self, prism_folder: str) -> dict[str, Any]:
        """Safely copy an instance from PrismLauncher into NovaPrism without modifying Prism."""
        appdata = os.environ.get("APPDATA", "")
        src_entry = Path(appdata) / "PrismLauncher" / "instances" / prism_folder
        if not src_entry.exists():
            raise ValueError("Сборка Prism Launcher не найдена.")

        detected = [x for x in self.detect_prism_instances() if x["prism_folder"] == prism_folder]
        info = detected[0] if detected else {"name": prism_folder, "mc_version": "1.20.1", "loader": "vanilla", "loader_version": ""}

        new_inst = self.create_instance(
            name=info["name"],
            mc_version=info["mc_version"],
            loader=info["loader"],
            loader_version=info["loader_version"],
            cover="indigo",
            icon="prism",
            notes="Импортировано из Prism Launcher",
        )
        dst_mc = self.get_mc_dir(new_inst["id"])
        src_mc = src_entry / ".minecraft"
        if not src_mc.exists():
            src_mc = src_entry / "minecraft"

        for sub in ("mods", "config", "resourcepacks", "shaderpacks", "saves", "options.txt", "servers.dat"):
            s = src_mc / sub
            d = dst_mc / sub
            if s.is_dir():
                shutil.copytree(s, d, dirs_exist_ok=True)
            elif s.is_file():
                shutil.copy2(s, d)

        self.sync_prism_index(new_inst["id"], force=True)
        return self.get_instance(new_inst["id"])

    # ---- Millida Launcher Pack & Instance Importer ----

    def _fetch_millida_pack_raw(self, code_or_url: str, token: str = "") -> tuple[str, dict[str, Any]]:
        code = normalize_millida_code(code_or_url)
        if not code:
            raise ValueError("Некорректная ссылка или код сборки Millida (ожидается millida.net/p/КОД или 8 символов).")
        headers = {"User-Agent": "NovaPrismLauncher/1.1", "Accept": "application/json"}
        tok = (token or "").strip()
        if tok:
            headers["Authorization"] = f"Bearer {tok}"
        sess = _make_dl_session(pool_size=4)
        resp = sess.get(f"{MILLIDA_API_V2}/launcher/packs/{code}", headers=headers, timeout=20)
        if resp.status_code == 404:
            raise ValueError(f"Сборка Millida с кодом «{code}» не найдена.")
        if resp.status_code in (401, 403):
            raise RuntimeError("Автор ограничил доступ к этой сборке (только для себя или друзей — укажите токен Millida).")
        resp.raise_for_status()
        payload = resp.json()
        if not isinstance(payload, dict) or not isinstance(payload.get("manifest"), dict):
            raise RuntimeError("Сервер Millida вернул некорректный манифест сборки.")
        return code, payload

    def preview_millida_pack(self, code_or_url: str, token: str = "") -> dict[str, Any]:
        """Fetch metadata and contents preview for a shared Millida modpack without downloading files."""
        code, payload = self._fetch_millida_pack_raw(code_or_url, token=token)
        man = payload.get("manifest") or {}
        files = [
            f for f in (man.get("files") or [])
            if isinstance(f, dict) and f.get("envClient") != "unsupported"
        ]
        mods_count = sum(1 for f in files if (f.get("kind") or "mod") == "mod")
        other_files_count = len(files) - mods_count
        total_bytes = sum(int(f.get("size") or 0) for f in files)
        jars = [j for j in (man.get("jars") or []) if isinstance(j, dict)]
        overrides = [o for o in (man.get("overrides") or []) if isinstance(o, dict)]
        return {
            "code": code,
            "url": f"https://millida.net/p/{code}",
            "name": (man.get("name") or payload.get("name") or f"Millida {code}").strip(),
            "summary": (man.get("summary") or payload.get("summary") or "").strip(),
            "author": (payload.get("author") or "").strip(),
            "mc_version": (man.get("game") or payload.get("game") or "1.21.1").strip(),
            "loader": (man.get("loader") or payload.get("loader") or "vanilla").strip().lower(),
            "loader_version": (man.get("loaderVersion") or "").strip(),
            "ram_recommended_mb": int(man.get("ramRecommendedMb") or man.get("ramMinMb") or 0),
            "icon_url": (man.get("icon") or "").strip(),
            "mods_count": mods_count,
            "other_files_count": other_files_count,
            "overrides_count": len(overrides),
            "total_bytes": total_bytes,
            "custom_jars": [
                {"name": Path(str(j.get("path", ""))).name, "size": int(j.get("size") or 0), "sha512": str(j.get("sha512") or "")}
                for j in jars
            ],
        }

    def install_millida_pack(
        self,
        code_or_url: str,
        custom_name: str = "",
        token: str = "",
        loader_version_resolver: Callable[[str, str], str] | None = None,
        progress_cb: Callable[[str, int, int], None] | None = None,
        cancel_event: Any = None,
    ) -> dict[str, Any]:
        """Download and create an instance from a Millida share link (millida.net/p/<code>) or 8-char code."""
        from urllib.parse import urlparse

        if cancel_event is not None and cancel_event.is_set():
            raise InterruptedError("Импорт сборки Millida прерван.")

        code, payload = self._fetch_millida_pack_raw(code_or_url, token=token)
        man = payload.get("manifest") or {}

        mc_version = (man.get("game") or payload.get("game") or "1.21.1").strip()
        raw_loader = (man.get("loader") or payload.get("loader") or "vanilla").strip().lower()
        loader = raw_loader if raw_loader in ("vanilla", "fabric", "forge", "neoforge", "quilt") else "vanilla"
        loader_version = (man.get("loaderVersion") or "").strip()
        if not loader_version and loader != "vanilla" and loader_version_resolver is not None:
            try:
                loader_version = loader_version_resolver(loader, mc_version) or ""
            except Exception:
                loader_version = ""

        files_all = [
            f for f in (man.get("files") or [])
            if isinstance(f, dict) and f.get("envClient") != "unsupported" and f.get("url") and f.get("path")
        ]
        overrides = [o for o in (man.get("overrides") or []) if isinstance(o, dict) and o.get("path")]
        custom_jars = [j for j in (man.get("jars") or []) if isinstance(j, dict) and j.get("path")]
        if not files_all and not custom_jars:
            raise RuntimeError("В этой сборке Millida нет файлов для скачивания.")

        inst_name = (custom_name or man.get("name") or payload.get("name") or f"Millida {code}").strip()
        summary = (man.get("summary") or payload.get("summary") or f"Millida ({code})").strip()

        ram_rec = int(man.get("ramRecommendedMb") or man.get("ramMinMb") or 0)
        instance = self.create_instance(
            name=inst_name,
            mc_version=mc_version,
            loader=loader,
            loader_version=loader_version,
            cover="cyan",
            icon="pack",
            notes=summary,
        )
        if ram_rec >= 2048:
            ram_clamped = max(1024, min(16384, (ram_rec // 512) * 512))
            self.update_instance(instance["id"], {"ram_mb": ram_clamped})

        inst_dir = self._instance_path(instance["id"])
        mc_dir = self.get_mc_dir(instance["id"])
        mc_root = mc_dir.resolve()
        tls = threading.local()

        def _worker_sess() -> requests.Session:
            sess = getattr(tls, "session", None)
            if sess is None:
                sess = _make_dl_session(pool_size=16)
                tls.session = sess
            return sess

        def _safe_target(rel_raw: str) -> Path:
            rel = str(rel_raw or "").lstrip("/\\")
            out_path = (mc_root / rel).resolve()
            if mc_root != out_path and mc_root not in out_path.parents:
                raise ValueError(f"Недопустимый путь в сборке Millida: {rel}")
            return out_path

        try:
            # Optional custom pack icon from HTTPS URL
            icon_url = (man.get("icon") or "").strip()
            if icon_url.startswith("https://"):
                try:
                    ir = _worker_sess().get(icon_url, timeout=10)
                    if ir.status_code == 200 and ir.content:
                        from io import BytesIO
                        with Image.open(BytesIO(ir.content)) as im:
                            rgba = im.convert("RGBA")
                            rgba.thumbnail((256, 256), Image.Resampling.LANCZOS)
                            rgba.save(inst_dir / ".nova_icon.png", format="PNG")
                        self.update_instance(instance["id"], {"icon": "custom"})
                except Exception:
                    pass

            total_files = max(1, len(files_all))
            if progress_cb:
                progress_cb(f"Скачивание сборки Millida (0/{total_files})...", 0, total_files)

            downloaded_mods: list[tuple[str, dict[str, Any]]] = []

            def _download_entry(entry: dict[str, Any]) -> tuple[str, dict[str, Any] | None]:
                if cancel_event is not None and cancel_event.is_set():
                    raise InterruptedError("Импорт сборки Millida прерван.")
                url = str(entry.get("url") or "").strip()
                parsed = urlparse(url)
                host = (parsed.hostname or "").lower()
                if parsed.scheme != "https" or host not in MILLIDA_ALLOWED_FILE_HOSTS:
                    raise ValueError(f"Неразрешённый источник файла в манифесте Millida: {host}")

                out_path = _safe_target(entry["path"])
                out_path.parent.mkdir(parents=True, exist_ok=True)
                exp_sha1 = str(entry.get("sha1") or "").strip().lower()

                actual_sha1 = ""
                if out_path.is_file() and exp_sha1:
                    h_ex = hashlib.sha1()
                    with out_path.open("rb") as ef:
                        for buf in iter(lambda: ef.read(262144), b""):
                            h_ex.update(buf)
                    if h_ex.hexdigest().lower() == exp_sha1:
                        actual_sha1 = exp_sha1

                if not actual_sha1:
                    tmp = out_path.with_suffix(out_path.suffix + ".part")
                    try:
                        with _worker_sess().get(url, stream=True, timeout=30) as resp:
                            resp.raise_for_status()
                            h_dl = hashlib.sha1()
                            with tmp.open("wb") as df:
                                for chunk in resp.iter_content(chunk_size=262144):
                                    if cancel_event is not None and cancel_event.is_set():
                                        df.close()
                                        tmp.unlink(missing_ok=True)
                                        raise InterruptedError("Импорт сборки Millida прерван.")
                                    if chunk:
                                        df.write(chunk)
                                        h_dl.update(chunk)
                            actual_sha1 = h_dl.hexdigest().lower()
                            if exp_sha1 and actual_sha1 != exp_sha1:
                                tmp.unlink(missing_ok=True)
                                raise ValueError(f"SHA-1 mismatch for {out_path.name}")
                            tmp.replace(out_path)
                    except InterruptedError:
                        raise
                    except Exception:
                        tmp.unlink(missing_ok=True)
                        raise

                rel_norm = str(entry.get("path") or "").replace("\\", "/")
                if (entry.get("kind") == "mod" or rel_norm.startswith("mods/")) and out_path.name.lower().endswith(".jar"):
                    src_name = "modrinth" if "modrinth.com" in host else ("curseforge" if "forgecdn.net" in host else "local")
                    pid = str(entry.get("projectId") or "")
                    vid = str(entry.get("versionId") or "")
                    rec = {
                        "source": src_name,
                        "project_id": pid,
                        "slug": "",
                        "project_url": _resolve_project_url(src_name, pid, "", "", "mod"),
                        "project_name": out_path.stem,
                        "version_id": vid,
                        "version_number": "",
                        "icon_url": "",
                        "author": "",
                        "sha1": exp_sha1 or actual_sha1,
                        "update_available": None,
                    }
                    return out_path.name, rec
                return out_path.name, None

            if files_all:
                done_cnt = 0
                with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
                    futures = [pool.submit(_download_entry, f) for f in files_all]
                    for fut in concurrent.futures.as_completed(futures):
                        fname, mod_rec = fut.result()
                        if mod_rec is not None:
                            downloaded_mods.append((fname, mod_rec))
                        done_cnt += 1
                        if progress_cb and (done_cnt == total_files or done_cnt % 4 == 0 or total_files <= 16):
                            progress_cb(f"Скачивание модов Millida ({done_cnt}/{total_files})...", done_cnt, total_files)

            # Write verified inline config overrides (base64 + sha1)
            overrides_written = 0
            if overrides:
                if progress_cb:
                    progress_cb(f"Запись конфигов ({len(overrides)})...", total_files, total_files)
                for ov in overrides:
                    if cancel_event is not None and cancel_event.is_set():
                        raise InterruptedError("Импорт сборки Millida прерван.")
                    raw_b64 = str(ov.get("data") or "")
                    if not raw_b64:
                        continue
                    data_bytes = base64.b64decode(raw_b64)
                    exp_ov = str(ov.get("sha1") or "").strip().lower()
                    if exp_ov and hashlib.sha1(data_bytes).hexdigest().lower() != exp_ov:
                        continue
                    out_ov = _safe_target(ov["path"])
                    out_ov.parent.mkdir(parents=True, exist_ok=True)
                    out_ov.write_bytes(data_bytes)
                    overrides_written += 1

            # Try custom author JARs (require Millida auth if private)
            installed_jars = 0
            skipped_jars: list[str] = []
            tok = (token or "").strip()
            jar_headers = {"User-Agent": "NovaPrismLauncher/1.1", "Accept": "application/json"}
            if tok:
                jar_headers["Authorization"] = f"Bearer {tok}"
            for jar in custom_jars:
                if cancel_event is not None and cancel_event.is_set():
                    raise InterruptedError("Импорт сборки Millida прерван.")
                j_name = Path(str(jar.get("path", ""))).name
                sha512 = str(jar.get("sha512") or "").strip().lower()
                exp_sha1 = str(jar.get("sha1") or "").strip().lower()
                if not sha512:
                    skipped_jars.append(j_name)
                    continue
                try:
                    jr = _worker_sess().get(
                        f"{MILLIDA_API_V2}/launcher/packs/{code}/jars/{sha512}",
                        headers=jar_headers,
                        timeout=15,
                    )
                    if jr.status_code != 200:
                        skipped_jars.append(j_name)
                        continue
                    jurl = str((jr.json() or {}).get("url") or "").strip()
                    jp = urlparse(jurl)
                    if jp.scheme != "https" or not (jp.hostname or "").lower().endswith("millida.net"):
                        skipped_jars.append(j_name)
                        continue
                    dest_j = _safe_target(jar["path"])
                    dest_j.parent.mkdir(parents=True, exist_ok=True)
                    tmp_j = dest_j.with_suffix(dest_j.suffix + ".part")
                    with _worker_sess().get(jurl, stream=True, timeout=30) as dr:
                        dr.raise_for_status()
                        h1 = hashlib.sha1()
                        h512 = hashlib.sha512()
                        with tmp_j.open("wb") as jf:
                            for chunk in dr.iter_content(chunk_size=262144):
                                if chunk:
                                    jf.write(chunk)
                                    h1.update(chunk)
                                    h512.update(chunk)
                    if h512.hexdigest().lower() != sha512 or (exp_sha1 and h1.hexdigest().lower() != exp_sha1):
                        tmp_j.unlink(missing_ok=True)
                        skipped_jars.append(j_name)
                        continue
                    tmp_j.replace(dest_j)
                    installed_jars += 1
                except InterruptedError:
                    raise
                except Exception:
                    skipped_jars.append(j_name)

            # Save mod metadata database cleanly in one atomic write
            if downloaded_mods:
                with self._get_db_lock(str(inst_dir)):
                    db = self._load_mods_db(inst_dir)
                    for fname, rec in downloaded_mods:
                        db["mods"][fname] = rec
                    self._save_mods_db(inst_dir, db)

            return {
                "instance": self.get_instance(instance["id"]),
                "code": code,
                "installed_files": len(files_all),
                "overrides_written": overrides_written,
                "installed_jars": installed_jars,
                "skipped_jars": skipped_jars,
            }
        except InterruptedError:
            try:
                self.delete_instance(instance["id"])
            except Exception:
                pass
            raise

    def _millida_data_dir(self) -> Path | None:
        appdata = os.environ.get("APPDATA", "")
        if not appdata:
            return None
        p = Path(appdata) / "net.millida.launcher"
        return p if p.is_dir() else None

    def detect_millida_instances(self) -> list[dict[str, Any]]:
        """Scan %APPDATA%/net.millida.launcher (read-only) to offer one-click local import."""
        mdir = self._millida_data_dir()
        if not mdir:
            return []
        prof_file = mdir / "profiles.json"
        if not prof_file.is_file():
            return []
        root_txt = mdir / "game-root.txt"
        game_root = mdir / "minecraft"
        if root_txt.is_file():
            custom = root_txt.read_text(encoding="utf-8", errors="ignore").strip()
            if custom:
                game_root = Path(custom)
        profiles_dir = game_root / "profiles"
        if not profiles_dir.is_dir():
            return []

        raw = load_json(prof_file, [])
        if not isinstance(raw, list):
            return []
        found: list[dict[str, Any]] = []
        for p in raw:
            if not isinstance(p, dict):
                continue
            pname = str(p.get("name") or "").strip()
            if not pname:
                continue
            mc_dir = profiles_dir / pname
            if not mc_dir.is_dir():
                continue
            loader = str(p.get("loader") or ("fabric" if p.get("fabric") else "vanilla")).strip().lower()
            if loader not in ("vanilla", "fabric", "forge", "neoforge", "quilt"):
                loader = "vanilla"
            mc_ver = str(p.get("version") or "1.21.1").strip()
            lver = str(p.get("loaderVersion") or p.get("loader_version") or "").strip()
            enabled, disabled = _count_mods(mc_dir)
            found.append(
                {
                    "name": pname,
                    "mc_version": mc_ver,
                    "loader": loader,
                    "loader_version": lver,
                    "mods_count": enabled + disabled,
                    "path": str(mc_dir),
                }
            )
        return found

    def import_millida_instance(self, profile_name: str) -> dict[str, Any]:
        """Safely copy a local Millida Launcher instance into NovaPrism."""
        matches = [x for x in self.detect_millida_instances() if x["name"] == profile_name]
        if not matches:
            raise ValueError("Локальная сборка Millida Launcher не найдена.")
        info = matches[0]
        src_mc = Path(info["path"])
        new_inst = self.create_instance(
            name=info["name"],
            mc_version=info["mc_version"],
            loader=info["loader"],
            loader_version=info["loader_version"],
            cover="cyan",
            icon="pack",
            notes="Импортировано из Millida Launcher",
        )
        dst_mc = self.get_mc_dir(new_inst["id"])
        for sub in ("mods", "config", "resourcepacks", "shaderpacks", "saves", "options.txt", "servers.dat"):
            s = src_mc / sub
            d = dst_mc / sub
            if s.is_dir():
                shutil.copytree(s, d, dirs_exist_ok=True)
            elif s.is_file():
                shutil.copy2(s, d)
        return self.get_instance(new_inst["id"])

    def export_mrpack(self, instance_id: str, dest_path: str) -> str:
        """Export an instance as a standard Modrinth .mrpack archive."""
        import hashlib

        inst = self.get_instance(instance_id)
        inst_dir = Path(inst["path"])
        mc_dir = self.get_mc_dir(instance_id)
        db = self._load_mods_db(inst_dir).get("mods", {})

        deps: dict[str, str] = {"minecraft": inst["mc_version"]}
        ld = (inst.get("loader") or "vanilla").lower()
        lver = inst.get("loader_version") or ""
        if ld == "fabric" and lver:
            deps["fabric-loader"] = lver
        elif ld == "quilt" and lver:
            deps["quilt-loader"] = lver
        elif ld in ("forge", "neoforge") and lver:
            deps[ld] = lver

        files_entries: list[dict[str, Any]] = []
        included_mod_files: set[str] = set()

        mods_dir = mc_dir / "mods"
        if mods_dir.exists():
            for mf in sorted(mods_dir.iterdir(), key=lambda p: p.name.lower()):
                if not mf.is_file() or not mf.name.endswith(".jar"):
                    continue
                rec = db.get(mf.name, {})
                # Include Modrinth/CurseForge tracked mods with direct URL or pack into overrides
                dl_url = ""
                if rec.get("source") == "modrinth" and rec.get("version_id"):
                    try:
                        import requests
                        v_resp = requests.get(f"https://api.modrinth.com/v2/version/{rec['version_id']}", timeout=8)
                        if v_resp.status_code == 200:
                            for f in v_resp.json().get("files", []):
                                if f.get("filename") == mf.name or f.get("primary"):
                                    dl_url = f.get("url", "")
                                    break
                    except Exception:
                        pass
                if dl_url:
                    raw = mf.read_bytes()
                    files_entries.append(
                        {
                            "path": f"mods/{mf.name}",
                            "hashes": {
                                "sha1": hashlib.sha1(raw).hexdigest(),
                                "sha512": hashlib.sha512(raw).hexdigest(),
                            },
                            "env": {"client": "required", "server": "required"},
                            "downloads": [dl_url],
                            "fileSize": len(raw),
                        }
                    )
                    included_mod_files.add(mf.name)

        index = {
            "formatVersion": 1,
            "game": "minecraft",
            "versionId": "1.0.0",
            "name": inst["name"],
            "summary": inst.get("notes") or f"Exported from NovaPrism Launcher ({inst['mc_version']})",
            "dependencies": deps,
            "files": files_entries,
        }

        out_path = Path(dest_path)
        if out_path.suffix.lower() != ".mrpack":
            out_path = out_path.with_suffix(".mrpack")

        with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("modrinth.index.json", json.dumps(index, indent=2, ensure_ascii=False))
            # Overrides: config, resourcepacks, shaderpacks, options.txt, and untracked mods
            if mods_dir.exists():
                for mf in mods_dir.iterdir():
                    if mf.is_file() and mf.name.endswith(".jar") and mf.name not in included_mod_files:
                        zf.write(mf, arcname=f"overrides/mods/{mf.name}")
            for sub in ("config", "resourcepacks", "shaderpacks", "options.txt", "servers.dat"):
                p = mc_dir / sub
                if p.is_file():
                    zf.write(p, arcname=f"overrides/{sub}")
                elif p.is_dir():
                    for child in p.rglob("*"):
                        if child.is_file():
                            zf.write(child, arcname=f"overrides/{sub}/{child.relative_to(p).as_posix()}")

        return str(out_path)

    # ---- Instance Snapshots (mods + config + options.txt) ----

    def _snapshots_dir(self, instance_id: str) -> Path:
        inst_dir = self._instance_path(instance_id)
        sdir = inst_dir / "snapshots"
        sdir.mkdir(parents=True, exist_ok=True)
        return sdir

    def list_instance_snapshots(self, instance_id: str) -> list[dict[str, Any]]:
        sdir = self._snapshots_dir(instance_id)
        items: list[dict[str, Any]] = []
        for f in sorted(sdir.glob("*.zip"), key=lambda p: p.stat().st_mtime, reverse=True):
            stat = f.stat()
            manifest: dict[str, Any] = {}
            try:
                with zipfile.ZipFile(f, "r") as zf:
                    if "manifest.json" in zf.namelist():
                        manifest = json.loads(zf.read("manifest.json").decode("utf-8", errors="ignore"))
            except Exception:
                pass
            items.append(
                {
                    "filename": f.name,
                    "label": manifest.get("label") or f.stem,
                    "mc_version": manifest.get("mc_version", ""),
                    "loader": manifest.get("loader", ""),
                    "mods_count": manifest.get("mods_count", 0),
                    "created_at": int(manifest.get("created_at") or stat.st_mtime),
                    "size_bytes": stat.st_size,
                }
            )
        return items

    def create_instance_snapshot(self, instance_id: str, label: str = "") -> dict[str, Any]:
        inst = self.get_instance(instance_id)
        inst_dir = Path(inst["path"])
        mc_dir = self.get_mc_dir(instance_id)
        sdir = self._snapshots_dir(instance_id)

        stamp = time.strftime("%Y%m%d-%H%M%S")
        clean_lbl = (label or "").strip() or f"{inst.get('loader', 'vanilla').upper()} {inst.get('mc_version', '')}".strip()
        slug_lbl = re.sub(r"[^a-zA-Z0-9а-яА-ЯёЁ_-]+", "-", clean_lbl).strip("-")[:32] or "snapshot"
        snap_name = f"{stamp}_{slug_lbl}.zip"
        dest = sdir / snap_name

        mods_count = len(self.list_installed_mods(instance_id))
        manifest = {
            "label": clean_lbl,
            "created_at": int(time.time()),
            "mc_version": inst.get("mc_version", ""),
            "loader": inst.get("loader", "vanilla"),
            "loader_version": inst.get("loader_version", ""),
            "mods_count": mods_count,
        }

        with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=5) as zf:
            zf.writestr("manifest.json", json.dumps(manifest, indent=2, ensure_ascii=False))
            mods_meta = inst_dir / MODS_META_FILE
            if mods_meta.is_file():
                zf.write(mods_meta, arcname=MODS_META_FILE)
            for rel in ("mods", "config", "defaultconfigs", "options.txt"):
                target = mc_dir / rel
                if target.is_file():
                    zf.write(target, arcname=f"mc/{rel}")
                elif target.is_dir():
                    for child in target.rglob("*"):
                        if child.is_file():
                            zf.write(child, arcname=f"mc/{rel}/{child.relative_to(target).as_posix()}")

        return {
            "filename": snap_name,
            "label": clean_lbl,
            "mc_version": manifest["mc_version"],
            "loader": manifest["loader"],
            "mods_count": mods_count,
            "created_at": manifest["created_at"],
            "size_bytes": dest.stat().st_size,
        }

    def restore_instance_snapshot(self, instance_id: str, filename: str) -> dict[str, Any]:
        inst_dir = self._instance_path(instance_id)
        mc_dir = self.get_mc_dir(instance_id)
        sdir = self._snapshots_dir(instance_id)
        snap_path = (sdir / filename).resolve()
        if sdir.resolve() not in snap_path.parents or not snap_path.is_file():
            raise FileNotFoundError("Файл снапшота не найден.")

        manifest: dict[str, Any] = {}
        with zipfile.ZipFile(snap_path, "r") as zf:
            names = zf.namelist()
            if "manifest.json" in names:
                try:
                    manifest = json.loads(zf.read("manifest.json").decode("utf-8", errors="ignore"))
                except Exception:
                    pass

            for folder in ("mods", "config", "defaultconfigs"):
                d = mc_dir / folder
                if d.exists():
                    shutil.rmtree(d)
                d.mkdir(parents=True, exist_ok=True)

            mc_resolved = mc_dir.resolve()
            for info in zf.infolist():
                if info.is_dir():
                    continue
                if info.filename == MODS_META_FILE:
                    with zf.open(info, "r") as src, open(inst_dir / MODS_META_FILE, "wb") as dst:
                        shutil.copyfileobj(src, dst)
                elif info.filename.startswith("mc/"):
                    rel = info.filename[3:].lstrip("/")
                    out_p = (mc_dir / rel).resolve()
                    if mc_resolved not in out_p.parents:
                        continue
                    out_p.parent.mkdir(parents=True, exist_ok=True)
                    with zf.open(info, "r") as src, open(out_p, "wb") as dst:
                        shutil.copyfileobj(src, dst, length=131072)

        if manifest.get("loader") or manifest.get("mc_version"):
            self.update_instance(
                instance_id,
                {
                    "mc_version": manifest.get("mc_version") or self.get_instance(instance_id).get("mc_version", ""),
                    "loader": manifest.get("loader") or self.get_instance(instance_id).get("loader", "vanilla"),
                    "loader_version": manifest.get("loader_version", ""),
                },
            )
        return self.get_instance(instance_id)

    def delete_instance_snapshot(self, instance_id: str, filename: str) -> list[dict[str, Any]]:
        sdir = self._snapshots_dir(instance_id)
        target = (sdir / filename).resolve()
        if sdir.resolve() in target.parents and target.is_file():
            target.unlink()
        return self.list_instance_snapshots(instance_id)
