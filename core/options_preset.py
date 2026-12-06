"""Minecraft options.txt preset serializer, parser, and instance applicator."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

SKIP_EXTRA_KEYS = {
    "version",
    "resourcePacks",
    "incompatibleResourcePacks",
    "lastServer",
    "overrideWidth",
    "overrideHeight",
}

KEYBIND_KEYS: tuple[str, ...] = (
    "key_key.forward",
    "key_key.back",
    "key_key.left",
    "key_key.right",
    "key_key.jump",
    "key_key.sprint",
    "key_key.sneak",
    "key_key.inventory",
    "key_key.swapOffhand",
    "key_key.drop",
    "key_key.togglePerspective",
    "key_key.playerlist",
    "key_key.chat",
    "key_key.fullscreen",
)

DEFAULT_KEYBINDS: dict[str, str] = {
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
}

DEFAULT_GAME_OPTIONS: dict[str, Any] = {
    "enabled": True,
    "render_distance": 12,
    "simulation_distance": 12,
    "max_fps": 120,
    "enable_vsync": False,
    "fov": 80,
    "graphics": "fancy",  # fast | fancy | fabulous
    "ao": True,
    "render_clouds": "true",  # true | fast | false
    "particles": 0,  # 0=all, 1=decreased, 2=minimal
    "entity_shadows": True,
    "gui_scale": 0,  # 0=auto, 1..4
    "gamma": 100,  # 0..100 (%)
    "fullscreen": False,
    "bob_view": True,
    "lang": "auto",  # auto | ru_ru | en_us | uk_ua
    "mouse_sensitivity": 100,  # 10..200 (%) -> 0.05..1.0
    "auto_jump": False,
    "raw_mouse_input": True,
    "toggle_sprint": False,
    "toggle_crouch": False,
    "sound_master": 100,
    "sound_music": 25,
    "keybinds": dict(DEFAULT_KEYBINDS),
    "extra_raw": {},
}


def merge_game_options(saved: dict[str, Any] | None) -> dict[str, Any]:
    """Deep-merge saved game_options with defaults."""
    out = copy.deepcopy(DEFAULT_GAME_OPTIONS)
    if not isinstance(saved, dict):
        return out
    kb_saved = saved.get("keybinds")
    ex_saved = saved.get("extra_raw")
    for k, v in saved.items():
        if k in out and k not in ("keybinds", "extra_raw"):
            out[k] = v
    if isinstance(kb_saved, dict):
        out["keybinds"].update({str(k): str(v) for k, v in kb_saved.items()})
    if isinstance(ex_saved, dict):
        out["extra_raw"] = {
            str(k): str(v)
            for k, v in ex_saved.items()
            if str(k) not in SKIP_EXTRA_KEYS
        }
    return out


def _uses_modern_graphics_preset(mc_version: str) -> bool:
    """MC 26.x / 1.21.11+ replaced numeric graphicsMode with quoted graphicsPreset."""
    parts = [int(p) for p in mc_version.split(".")[:3] if p.isdigit()]
    if not parts:
        return False
    if parts[0] >= 26:
        return True
    return len(parts) >= 3 and parts[0] == 1 and parts[1] >= 21 and parts[2] >= 11


def _mc_bool(val: Any) -> str:
    return "true" if bool(val) else "false"


def _build_mc_kv_map(
    game_options: dict[str, Any],
    mc_version: str = "",
    ui_language: str = "ru",
) -> dict[str, str]:
    opts = merge_game_options(game_options)
    kv: dict[str, str] = {}

    for k, v in (opts.get("extra_raw") or {}).items():
        if k not in SKIP_EXTRA_KEYS:
            kv[str(k)] = str(v)

    rd = max(2, min(32, int(opts.get("render_distance") or 12)))
    sd = max(5, min(32, int(opts.get("simulation_distance") or 12)))
    fps = max(30, min(260, int(opts.get("max_fps") or 120)))
    fov_deg = max(30, min(110, int(opts.get("fov") or 70)))
    fov_val = round((fov_deg - 70.0) / 40.0, 4)
    gamma_pct = max(0, min(100, int(opts.get("gamma") if opts.get("gamma") is not None else 50)))
    gamma_val = round(gamma_pct / 100.0, 2)
    sens_pct = max(10, min(200, int(opts.get("mouse_sensitivity") or 100)))
    sens_val = round(sens_pct / 200.0, 4)

    gfx = str(opts.get("graphics") or "fancy").lower()
    if gfx not in ("fast", "fancy", "fabulous"):
        gfx = "fancy"

    clouds = str(opts.get("render_clouds") or "true").strip('"').lower()
    if clouds not in ("true", "fast", "false"):
        clouds = "true"

    lang = str(opts.get("lang") or "auto").lower()
    if lang == "auto":
        lang = "ru_ru" if ui_language == "ru" else "en_us"

    kv["renderDistance"] = str(rd)
    kv["simulationDistance"] = str(sd)
    kv["maxFps"] = str(fps)
    kv["enableVsync"] = _mc_bool(opts.get("enable_vsync"))
    kv["fov"] = str(fov_val)
    kv["ao"] = _mc_bool(opts.get("ao", True))
    kv["renderClouds"] = f'"{clouds}"'
    kv["particles"] = str(max(0, min(2, int(opts.get("particles") or 0))))
    kv["entityShadows"] = _mc_bool(opts.get("entity_shadows", True))
    kv["guiScale"] = str(max(0, min(4, int(opts.get("gui_scale") or 0))))
    kv["gamma"] = str(gamma_val)
    kv["fullscreen"] = _mc_bool(opts.get("fullscreen", False))
    kv["bobView"] = _mc_bool(opts.get("bob_view", True))
    kv["lang"] = lang
    kv["mouseSensitivity"] = str(sens_val)
    kv["autoJump"] = _mc_bool(opts.get("auto_jump", False))
    kv["rawMouseInput"] = _mc_bool(opts.get("raw_mouse_input", True))
    kv["toggleSprint"] = _mc_bool(opts.get("toggle_sprint", False))
    kv["toggleCrouch"] = _mc_bool(opts.get("toggle_crouch", False))
    kv["soundCategory_master"] = str(round(max(0, min(100, int(opts.get("sound_master") if opts.get("sound_master") is not None else 100))) / 100.0, 2))
    kv["soundCategory_music"] = str(round(max(0, min(100, int(opts.get("sound_music") if opts.get("sound_music") is not None else 25))) / 100.0, 2))

    if _uses_modern_graphics_preset(mc_version):
        kv["graphicsPreset"] = f'"{gfx}"'
    else:
        mode_map = {"fast": "0", "fancy": "1", "fabulous": "2"}
        kv["graphicsMode"] = mode_map.get(gfx, "1")

    for kb_key, kb_val in (opts.get("keybinds") or {}).items():
        if kb_val:
            kv[str(kb_key)] = str(kb_val)

    return kv


def apply_game_options_to_instance(
    mc_dir: Path,
    game_options: dict[str, Any] | None,
    mc_version: str = "",
    ui_language: str = "ru",
) -> None:
    """Create or merge preset Minecraft options into <instance>/.minecraft/options.txt."""
    opts = merge_game_options(game_options)
    if not opts.get("enabled", True):
        return

    mc_dir.mkdir(parents=True, exist_ok=True)
    opt_path = mc_dir / "options.txt"
    kv = _build_mc_kv_map(opts, mc_version=mc_version, ui_language=ui_language)

    existing_order: list[str] = []
    existing_map: dict[str, str] = {}
    if opt_path.exists():
        for raw in opt_path.read_text(encoding="utf-8", errors="replace").splitlines():
            if ":" not in raw:
                continue
            k, v = raw.split(":", 1)
            if k not in existing_map:
                existing_order.append(k)
            existing_map[k] = v

    for k, v in kv.items():
        if k not in existing_map:
            existing_order.append(k)
        existing_map[k] = v

    lines = [f"{k}:{existing_map[k]}" for k in existing_order if k in existing_map]
    tmp = opt_path.with_suffix(".txt.tmp")
    tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    tmp.replace(opt_path)


def parse_options_txt_to_preset(mc_dir: Path) -> dict[str, Any]:
    """Read an existing instance options.txt into a reusable game_options preset dict."""
    opt_path = mc_dir / "options.txt"
    if not opt_path.exists():
        raise ValueError("В выбранной сборке ещё нет файла options.txt (запустите игру хотя бы один раз).")

    raw_map: dict[str, str] = {}
    for line in opt_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        raw_map[k.strip()] = v.strip()

    out = copy.deepcopy(DEFAULT_GAME_OPTIONS)
    out["enabled"] = True

    def _int(key: str, default: int, lo: int, hi: int) -> int:
        try:
            return max(lo, min(hi, int(float(raw_map[key]))))
        except Exception:
            return default

    out["render_distance"] = _int("renderDistance", out["render_distance"], 2, 32)
    out["simulation_distance"] = _int("simulationDistance", out["simulation_distance"], 5, 32)
    out["max_fps"] = _int("maxFps", out["max_fps"], 30, 260)
    out["gui_scale"] = _int("guiScale", out["gui_scale"], 0, 4)
    out["particles"] = _int("particles", out["particles"], 0, 2)

    if "fov" in raw_map:
        try:
            out["fov"] = max(30, min(110, round(float(raw_map["fov"]) * 40.0 + 70.0)))
        except Exception:
            pass
    if "gamma" in raw_map:
        try:
            out["gamma"] = max(0, min(100, round(float(raw_map["gamma"]) * 100.0)))
        except Exception:
            pass
    if "mouseSensitivity" in raw_map:
        try:
            out["mouse_sensitivity"] = max(10, min(200, round(float(raw_map["mouseSensitivity"]) * 200.0)))
        except Exception:
            pass

    for dst, src in (
        ("enable_vsync", "enableVsync"),
        ("ao", "ao"),
        ("entity_shadows", "entityShadows"),
        ("fullscreen", "fullscreen"),
        ("bob_view", "bobView"),
        ("auto_jump", "autoJump"),
        ("raw_mouse_input", "rawMouseInput"),
        ("toggle_sprint", "toggleSprint"),
        ("toggle_crouch", "toggleCrouch"),
    ):
        if src in raw_map:
            out[dst] = raw_map[src].lower() == "true"

    if "graphicsPreset" in raw_map:
        gp = raw_map["graphicsPreset"].strip('"').lower()
        if gp in ("fast", "fancy", "fabulous"):
            out["graphics"] = gp
    elif "graphicsMode" in raw_map:
        out["graphics"] = {"0": "fast", "1": "fancy", "2": "fabulous"}.get(raw_map["graphicsMode"], "fancy")

    if "renderClouds" in raw_map:
        rc = raw_map["renderClouds"].strip('"').lower()
        if rc in ("true", "fast", "false"):
            out["render_clouds"] = rc

    if "lang" in raw_map and raw_map["lang"]:
        out["lang"] = raw_map["lang"].lower()

    if "soundCategory_master" in raw_map:
        try:
            out["sound_master"] = max(0, min(100, round(float(raw_map["soundCategory_master"]) * 100.0)))
        except Exception:
            pass
    if "soundCategory_music" in raw_map:
        try:
            out["sound_music"] = max(0, min(100, round(float(raw_map["soundCategory_music"]) * 100.0)))
        except Exception:
            pass

    keybinds = dict(DEFAULT_KEYBINDS)
    extra: dict[str, str] = {}
    handled_structured = {
        "renderDistance", "simulationDistance", "maxFps", "enableVsync", "fov", "ao",
        "renderClouds", "particles", "entityShadows", "guiScale", "gamma", "fullscreen",
        "bobView", "lang", "mouseSensitivity", "autoJump", "rawMouseInput",
        "toggleSprint", "toggleCrouch", "soundCategory_master", "soundCategory_music",
        "graphicsPreset", "graphicsMode",
    }
    for k, v in raw_map.items():
        if k in KEYBIND_KEYS:
            keybinds[k] = v
        elif k.startswith("key_key.") or k.startswith("soundCategory_"):
            extra[k] = v
        elif k not in handled_structured and k not in SKIP_EXTRA_KEYS:
            if not k.startswith(("key_key.debug.", "tutorialStep", "joinedFirstServer", "startedCleanly")):
                extra[k] = v

    out["keybinds"] = keybinds
    out["extra_raw"] = extra
    return out
