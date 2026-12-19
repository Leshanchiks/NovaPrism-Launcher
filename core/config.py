"""Configuration and persistent storage helpers for NovaPrism Launcher."""

from __future__ import annotations

import ctypes
import json
import locale
import os
import tempfile
import sys
from pathlib import Path
from typing import Any

APP_NAME = "NovaPrism Launcher"
APP_VERSION = "1.1.6"
APP_AUTHOR = "Levas_Ananas"

if getattr(sys, "frozen", False):
    EXE_DIR = Path(sys.executable).resolve().parent
    BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", EXE_DIR))
    if (EXE_DIR / "portable.flag").exists():
        BASE_DIR = EXE_DIR
        DATA_DIR = EXE_DIR / "data"
    else:
        BASE_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "NovaPrismLauncher"
        DATA_DIR = BASE_DIR / "data"
else:
    BASE_DIR = Path(__file__).resolve().parent.parent
    BUNDLE_DIR = BASE_DIR
    DATA_DIR = BASE_DIR / "data"
INSTANCES_DIR = DATA_DIR / "instances"
RUNTIMES_DIR = DATA_DIR / "runtimes"
SHARED_MC_DIR = DATA_DIR / "minecraft_shared"
CACHE_DIR = DATA_DIR / "cache"
SKINS_DIR = DATA_DIR / "skins"

CONFIG_PATH = DATA_DIR / "settings.json"
ACCOUNTS_PATH = DATA_DIR / "accounts.json"

DEFAULT_SETTINGS: dict[str, Any] = {
    "language": "auto",  # auto | ru | en
    "accent": "emerald",  # emerald | violet | cyan | amber | rose | custom
    "custom_accent": "#10b981",
    "custom_accent_2": "#38bdf8",
    "base_theme": "obsidian",  # obsidian | amoled | midnight | slate | graphite
    "bg_mode": "orbs",  # orbs | solid | image | video
    "bg_media_url": "",
    "bg_blur": 0,
    "bg_dim": 55,
    "adaptive_palette": True,
    "glass_blur": True,
    "glass_strength": 20,
    "card_opacity": 62,
    "border_radius": 16,
    "font_preset": "sans",  # sans | mono | rounded
    "ui_scale": 100,
    "compact_sidebar": False,
    "animations_enabled": True,
    "default_ram_mb": 4096,
    "min_ram_mb": 1024,
    "jvm_args": "-XX:+UseG1GC -XX:+ParallelRefProcEnabled -XX:MaxGCPauseMillis=200 -XX:+UnlockExperimentalVMOptions",
    "java_mode": "auto",  # auto | custom
    "custom_java_path": "",
    "window_width": 1280,
    "window_height": 720,
    "minimize_to_tray": True,
    "close_on_launch": False,
    "auto_update_mods_on_launch": False,
    "auto_check_mod_updates": True,
    "auto_backup_on_update": True,
    "translate_mod_configs": True,
    "discord_rpc": True,
    "curseforge_api_key": "",
    "show_snapshots": False,
    "new_instance_preset": {
        "enabled": True,
        "loader": "fabric",
        "ram_mb": 4096,
        "window_width": 1280,
        "window_height": 720,
        "jvm_preset": "global",
        "jvm_args": "",
        "auto_update_mods": True,
        "cover": "emerald",
        "icon": "prism",
        "game_options": {
            "enabled": True,
            "render_distance": 12,
            "simulation_distance": 12,
            "max_fps": 120,
            "enable_vsync": False,
            "fov": 80,
            "graphics": "fancy",
            "ao": True,
            "render_clouds": "true",
            "particles": 0,
            "entity_shadows": True,
            "gui_scale": 0,
            "gamma": 100,
            "fullscreen": False,
            "bob_view": True,
            "lang": "auto",
            "mouse_sensitivity": 100,
            "auto_jump": False,
            "raw_mouse_input": True,
            "toggle_sprint": False,
            "toggle_crouch": False,
            "sound_master": 100,
            "sound_music": 25,
            "keybinds": {
                "key_key.forward": "key.keyboard.w",
                "key_key.back": "key.keyboard.s",
                "key_key.left": "key.keyboard.a",
                "key_key.right": "key.keyboard.d",
                "key_key.jump": "key.keyboard.space",
                "key_key.sprint": "key.keyboard.left.control",
                "key_key.sneak": "key.keyboard.left.shift",
                "key_key.inventory": "key.keyboard.e",
                "key_key.swapOffhand": "key.keyboard.f",
                "key_key.drop": "key.keyboard.q",
                "key_key.togglePerspective": "key.keyboard.f5",
                "key_key.playerlist": "key.keyboard.tab",
                "key_key.chat": "key.keyboard.t",
                "key_key.fullscreen": "key.keyboard.f11",
            },
            "extra_raw": {},
        },
    },
}


def ensure_dirs() -> None:
    """Create all required launcher data directories."""
    for directory in (
        DATA_DIR,
        INSTANCES_DIR,
        RUNTIMES_DIR,
        SHARED_MC_DIR,
        CACHE_DIR,
        SKINS_DIR,
    ):
        directory.mkdir(parents=True, exist_ok=True)


def load_json(path: Path, default: Any) -> Any:
    """Load JSON safely from disk, returning a copy of default if absent or corrupt."""
    if not path.exists():
        return json.loads(json.dumps(default))
    try:
        with path.open("r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return json.loads(json.dumps(default))


def save_json(path: Path, data: Any) -> None:
    """Atomically write JSON data to disk."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, suffix=".tmp") as tmp:
        tmp_path = Path(tmp.name)
    try:
        tmp_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp_path, path)
    finally:
        tmp_path.unlink(missing_ok=True)


def detect_system_language() -> str:
    """Detect Windows UI language ('ru' if Russian UI, otherwise 'en')."""
    try:
        lang_id = ctypes.windll.kernel32.GetUserDefaultUILanguage()
        if (lang_id & 0x3FF) == 0x19:  # LANG_RUSSIAN
            return "ru"
        return "en"
    except Exception:
        pass
    try:
        loc = (locale.getlocale()[0] or "").lower()
        if loc.startswith("ru"):
            return "ru"
    except Exception:
        pass
    return "en"


def get_effective_language(settings: dict[str, Any] | None = None) -> str:
    lang = str((settings or {}).get("language") or "auto").lower()
    if lang in ("ru", "en"):
        return lang
    return detect_system_language()


def _merge_preset_dict(base_preset: dict[str, Any], patch: Any) -> dict[str, Any]:
    out = json.loads(json.dumps(base_preset))
    if not isinstance(patch, dict):
        return out
    for k, v in patch.items():
        if k == "game_options" and isinstance(v, dict):
            go = dict(out.get("game_options") or {})
            for gk, gv in v.items():
                if gk == "keybinds" and isinstance(gv, dict):
                    sub = dict(go.get(gk) or {})
                    sub.update(gv)
                    go[gk] = sub
                elif gk == "extra_raw" and isinstance(gv, dict):
                    go["extra_raw"] = dict(gv)
                else:
                    go[gk] = gv
            out["game_options"] = go
        else:
            out[k] = v
    return out


def load_settings() -> dict[str, Any]:
    """Load launcher settings merged with defaults."""
    ensure_dirs()
    saved = load_json(CONFIG_PATH, {})
    merged = dict(DEFAULT_SETTINGS)
    merged["new_instance_preset"] = _merge_preset_dict(DEFAULT_SETTINGS["new_instance_preset"], None)
    if isinstance(saved, dict):
        preset_saved = saved.get("new_instance_preset")
        merged.update(saved)
        merged["new_instance_preset"] = _merge_preset_dict(DEFAULT_SETTINGS["new_instance_preset"], preset_saved)
    return merged


def save_settings(new_settings: dict[str, Any]) -> dict[str, Any]:
    """Persist launcher settings merged with defaults."""
    ensure_dirs()
    merged = load_settings()
    if isinstance(new_settings, dict):
        preset_upd = new_settings.get("new_instance_preset")
        merged.update(new_settings)
        if isinstance(preset_upd, dict):
            cur_preset = load_settings().get("new_instance_preset") or DEFAULT_SETTINGS["new_instance_preset"]
            merged["new_instance_preset"] = _merge_preset_dict(cur_preset, preset_upd)
    save_json(CONFIG_PATH, merged)
    return merged


class _MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_ulong),
        ("dwMemoryLoad", ctypes.c_ulong),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


def get_system_ram_mb() -> int:
    """Return total physical system RAM in megabytes."""
    try:
        stat = _MEMORYSTATUSEX()
        stat.dwLength = ctypes.sizeof(_MEMORYSTATUSEX)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
            return max(2048, int(stat.ullTotalPhys // (1024 * 1024)))
    except Exception:
        pass
    return 16384
    return merged
