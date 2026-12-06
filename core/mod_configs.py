"""Dynamic mod configuration discovery, schema inference, and format-preserving editor."""

from __future__ import annotations

import json
import os
import re
import subprocess
import time
import tomllib
import zipfile
from pathlib import Path
from typing import Any

import requests

from .config import CACHE_DIR
from .instances import InstanceManager

CONFIG_EXTS = {".toml", ".json", ".json5", ".yaml", ".yml", ".cfg", ".ini", ".properties", ".txt"}
MAX_CONFIG_BYTES = 512 * 1024

BUILTIN_SUGGESTIONS: dict[str, list[str]] = {
    "biome": [
        "minecraft:plains", "minecraft:sunflower_plains", "minecraft:snowy_plains", "minecraft:ice_spikes",
        "minecraft:desert", "minecraft:swamp", "minecraft:mangrove_swamp", "minecraft:forest",
        "minecraft:flower_forest", "minecraft:birch_forest", "minecraft:old_growth_birch_forest",
        "minecraft:dark_forest", "minecraft:taiga", "minecraft:snowy_taiga", "minecraft:old_growth_pine_taiga",
        "minecraft:old_growth_spruce_taiga", "minecraft:jungle", "minecraft:sparse_jungle", "minecraft:bamboo_jungle",
        "minecraft:savanna", "minecraft:savanna_plateau", "minecraft:windswept_savanna", "minecraft:badlands",
        "minecraft:eroded_badlands", "minecraft:wooded_badlands", "minecraft:meadow", "minecraft:cherry_grove",
        "minecraft:grove", "minecraft:snowy_slopes", "minecraft:jagged_peaks", "minecraft:frozen_peaks",
        "minecraft:stony_peaks", "minecraft:windswept_hills", "minecraft:windswept_gravelly_hills",
        "minecraft:windswept_forest", "minecraft:beach", "minecraft:snowy_beach", "minecraft:stony_shore",
        "minecraft:river", "minecraft:frozen_river", "minecraft:ocean", "minecraft:deep_ocean",
        "minecraft:cold_ocean", "minecraft:deep_cold_ocean", "minecraft:frozen_ocean", "minecraft:deep_frozen_ocean",
        "minecraft:lukewarm_ocean", "minecraft:deep_lukewarm_ocean", "minecraft:warm_ocean", "minecraft:mushroom_fields",
        "minecraft:dripstone_caves", "minecraft:lush_caves", "minecraft:deep_dark",
        "minecraft:nether_wastes", "minecraft:crimson_forest", "minecraft:warped_forest",
        "minecraft:soul_sand_valley", "minecraft:basalt_deltas",
        "minecraft:the_end", "minecraft:end_highlands", "minecraft:end_midlands",
        "minecraft:small_end_islands", "minecraft:end_barrens",
    ],
    "biome_tag": [
        "minecraft:is_overworld", "minecraft:is_nether", "minecraft:is_end",
        "minecraft:is_forest", "minecraft:is_taiga", "minecraft:is_jungle",
        "minecraft:is_ocean", "minecraft:is_deep_ocean", "minecraft:is_river",
        "minecraft:is_mountain", "minecraft:is_hill", "minecraft:is_badlands",
        "minecraft:is_beach", "minecraft:is_savanna",
        "forge:is_swamp", "forge:is_desert", "forge:is_plains", "forge:is_snowy",
        "forge:is_coniferous", "forge:is_hot", "forge:is_cold", "forge:is_wet",
        "forge:is_dry", "forge:is_mushroom", "forge:is_spooky", "forge:no_default_monsters",
        "c:is_swamp", "c:is_desert", "c:is_plains", "c:is_snowy", "c:is_forest",
        "c:is_taiga", "c:is_jungle", "c:is_ocean", "c:is_mountain", "c:is_overworld",
    ],
    "dimension": [
        "minecraft:overworld", "minecraft:the_nether", "minecraft:the_end",
    ],
    "entity": [
        "minecraft:zombie", "minecraft:skeleton", "minecraft:creeper", "minecraft:spider",
        "minecraft:cave_spider", "minecraft:enderman", "minecraft:witch", "minecraft:slime",
        "minecraft:phantom", "minecraft:drowned", "minecraft:husk", "minecraft:stray",
        "minecraft:blaze", "minecraft:ghast", "minecraft:magma_cube", "minecraft:piglin",
        "minecraft:zombified_piglin", "minecraft:wither_skeleton", "minecraft:warden",
        "minecraft:ender_dragon", "minecraft:wither", "minecraft:pillager", "minecraft:vindicator",
        "minecraft:evoker", "minecraft:ravager", "minecraft:villager", "minecraft:iron_golem",
        "minecraft:cow", "minecraft:pig", "minecraft:sheep", "minecraft:chicken",
        "minecraft:horse", "minecraft:wolf", "minecraft:cat", "minecraft:fox",
        "minecraft:axolotl", "minecraft:bee", "minecraft:allay", "minecraft:player",
    ],
    "effect": [
        "minecraft:speed", "minecraft:slowness", "minecraft:haste", "minecraft:mining_fatigue",
        "minecraft:strength", "minecraft:instant_health", "minecraft:instant_damage",
        "minecraft:jump_boost", "minecraft:nausea", "minecraft:regeneration",
        "minecraft:resistance", "minecraft:fire_resistance", "minecraft:water_breathing",
        "minecraft:invisibility", "minecraft:blindness", "minecraft:night_vision",
        "minecraft:hunger", "minecraft:weakness", "minecraft:poison", "minecraft:wither",
        "minecraft:health_boost", "minecraft:absorption", "minecraft:saturation",
        "minecraft:glowing", "minecraft:levitation", "minecraft:luck", "minecraft:slow_falling",
    ],
    "enchantment": [
        "minecraft:protection", "minecraft:fire_protection", "minecraft:feather_falling",
        "minecraft:blast_protection", "minecraft:projectile_protection", "minecraft:respiration",
        "minecraft:aqua_affinity", "minecraft:thorns", "minecraft:depth_strider",
        "minecraft:frost_walker", "minecraft:sharpness", "minecraft:smite",
        "minecraft:bane_of_arthropods", "minecraft:knockback", "minecraft:fire_aspect",
        "minecraft:looting", "minecraft:sweeping", "minecraft:efficiency",
        "minecraft:silk_touch", "minecraft:unbreaking", "minecraft:fortune",
        "minecraft:power", "minecraft:punch", "minecraft:flame", "minecraft:infinity",
        "minecraft:mending",
    ],
    "block": [
        "minecraft:stone", "minecraft:deepslate", "minecraft:cobblestone", "minecraft:dirt",
        "minecraft:grass_block", "minecraft:sand", "minecraft:gravel", "minecraft:obsidian",
        "minecraft:bedrock", "minecraft:oak_log", "minecraft:chest", "minecraft:spawner",
        "minecraft:diamond_ore", "minecraft:iron_ore", "minecraft:gold_ore", "minecraft:coal_ore",
        "minecraft:water", "minecraft:lava", "minecraft:tnt",
    ],
    "item": [
        "minecraft:diamond", "minecraft:iron_ingot", "minecraft:gold_ingot", "minecraft:emerald",
        "minecraft:netherite_ingot", "minecraft:ender_pearl", "minecraft:blaze_rod",
        "minecraft:golden_apple", "minecraft:enchanted_golden_apple", "minecraft:totem_of_undying",
        "minecraft:elytra", "minecraft:torch", "minecraft:arrow",
    ],
}

_SUGGESTION_CACHE: dict[str, tuple[float, dict[str, list[str]]]] = {}


def collect_instance_suggestions(mc_dir: Path) -> dict[str, list[str]]:
    """Gather built-in Minecraft IDs merged with modded biomes/tags/dimensions from the instance."""
    key = str(mc_dir.resolve())
    cached = _SUGGESTION_CACHE.get(key)
    if cached and time.time() - cached[0] < 60:
        return cached[1]

    buckets: dict[str, set[str]] = {k: set(v) for k, v in BUILTIN_SUGGESTIONS.items()}

    mods_dir = mc_dir / "mods"
    if mods_dir.is_dir():
        for jar in mods_dir.iterdir():
            if not (jar.is_file() and (jar.name.endswith(".jar") or jar.name.endswith(".jar.disabled"))):
                continue
            try:
                with zipfile.ZipFile(jar, "r") as zf:
                    for name in zf.namelist():
                        if not name.startswith("data/") or not name.endswith(".json"):
                            continue
                        if "/worldgen/biome/" in name:
                            parts = name.split("/")
                            if len(parts) >= 5:
                                ns = parts[1]
                                bid = "/".join(parts[4:])[:-5]
                                buckets["biome"].add(f"{ns}:{bid}")
                        elif "/tags/worldgen/biome/" in name:
                            parts = name.split("/")
                            if len(parts) >= 6:
                                ns = parts[1]
                                tid = "/".join(parts[5:])[:-5]
                                buckets["biome_tag"].add(f"{ns}:{tid}")
                        elif "/dimension/" in name:
                            parts = name.split("/")
                            if len(parts) >= 4:
                                ns = parts[1]
                                did = "/".join(parts[3:])[:-5]
                                buckets["dimension"].add(f"{ns}:{did}")
            except Exception:
                continue

    # Also harvest existing configured IDs from instance configs (e.g. Terralith/BoP biomes)
    cfg_dir = mc_dir / "config"
    if cfg_dir.is_dir():
        for cf in cfg_dir.rglob("*.json"):
            if not cf.is_file():
                continue
            try:
                if cf.stat().st_size > 128 * 1024:
                    continue
                txt = cf.read_text(encoding="utf-8", errors="ignore")
                if '"BIOME_TAG"' in txt or '"REGISTRY_NAME"' in txt:
                    for m_type, m_val in re.findall(r'"type"\s*:\s*"([^"]+)"[^}]*?"value"\s*:\s*"([^"]+)"', txt):
                        if m_type == "BIOME_TAG":
                            buckets["biome_tag"].add(m_val)
                        elif m_type == "REGISTRY_NAME":
                            buckets["biome"].add(m_val)
            except Exception:
                continue

    result = {k: sorted(v) for k, v in buckets.items()}
    _SUGGESTION_CACHE[key] = (time.time(), result)
    return result


def _infer_suggest_kind(key_path: str, comment: str = "", val: Any = None) -> str:
    txt = f"{key_path} {comment}".lower()
    if any(w in txt for w in ("biome", "biomes")):
        return "biome"
    if any(w in txt for w in ("dimension", "dimensions", "world_type")):
        return "dimension"
    if any(w in txt for w in ("entity", "entities", "mob", "mobs", "creature", "monster")):
        return "entity"
    if any(w in txt for w in ("effect", "effects", "potion", "potions")):
        return "effect"
    if "enchant" in txt:
        return "enchantment"
    if any(w in txt for w in ("block", "blocks", "ore", "ores", "stone", "foliage")):
        return "block"
    if any(w in txt for w in ("item", "items", "loot", "material", "tool", "food", "seed", "drop")):
        return "item"
    # Fallback inspection of existing list/string entries
    sample = " ".join(str(x) for x in (val[:4] if isinstance(val, list) else [val]))
    if "is_overworld" in sample or "is_swamp" in sample or "BIOME_TAG" in sample:
        return "biome"
    if "minecraft:the_nether" in sample or "minecraft:overworld" in sample:
        return "dimension"
    return ""


def _is_rule_dict(d: Any) -> bool:
    return isinstance(d, dict) and ("value" in d or "type" in d)

_HEX_COLOR_RE = re.compile(r"^(?:#|0x)[0-9a-fA-F]{6}(?:[0-9a-fA-F]{2})?$")
_RANGE_BETWEEN_RE = re.compile(r"(?:Range:\s*|in the range\s*\[)\s*([+-]?\d+(?:\.\d+)?)\s*(?:~|,)\s*([+-]?\d+(?:\.\d+)?)", re.IGNORECASE)
_RANGE_CMP_RE = re.compile(r"(?:Range:\s*|greater than or equal to\s*|less than or equal to\s*|greater than\s*|less than\s*)(>=|<=|>|<)?\s*([+-]?\d+(?:\.\d+)?)", re.IGNORECASE)
_ALLOWED_VALUES_RE = re.compile(
    r"(?:Allowed|Valid|Possible|Accepted)\s+Values:\s*(?:\[([^\]]+)\]|(.+?))(?:\s+Default(?:\s+Value)?:|$)",
    re.IGNORECASE,
)
_TOML_SECTION_RE = re.compile(r"^\s*\[([^\[\]]+)\]\s*(?:#.*)?$")
_TOML_KV_RE = re.compile(r'^\s*(?:"([^"]+)"|\'([^\']+)\'|([A-Za-z0-9_.-]+))\s*=\s*(.+)$')
_KV_LINE_RE = re.compile(r"^\s*(?:([BIDS]):)?([A-Za-z0-9_.\-\/\"' ]+?)\s*([=:])\s*(.*)$")


def _norm_token(val: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (val or "").lower())


def _extract_jar_mod_ids(jar_path: Path) -> list[str]:
    """Read mod IDs and display names from Fabric/Quilt/Forge/NeoForge mod archives."""
    ids: list[str] = []
    if not jar_path.is_file():
        return ids
    try:
        with zipfile.ZipFile(jar_path, "r") as zf:
            names = set(zf.namelist())
            if "fabric.mod.json" in names:
                try:
                    data = json.loads(zf.read("fabric.mod.json").decode("utf-8", errors="ignore"))
                    if data.get("id"):
                        ids.append(str(data["id"]))
                    if data.get("name"):
                        ids.append(str(data["name"]))
                except Exception:
                    pass
            if "quilt.mod.json" in names:
                try:
                    data = json.loads(zf.read("quilt.mod.json").decode("utf-8", errors="ignore"))
                    ql = data.get("quilt_loader") or {}
                    if ql.get("id"):
                        ids.append(str(ql["id"]))
                    meta_name = (ql.get("metadata") or {}).get("name")
                    if meta_name:
                        ids.append(str(meta_name))
                except Exception:
                    pass
            for toml_name in ("META-INF/neoforge.mods.toml", "META-INF/mods.toml"):
                if toml_name in names:
                    try:
                        parsed = tomllib.loads(zf.read(toml_name).decode("utf-8", errors="ignore"))
                        for mod in parsed.get("mods", []) or []:
                            if mod.get("modId"):
                                ids.append(str(mod["modId"]))
                            if mod.get("displayName"):
                                ids.append(str(mod["displayName"]))
                    except Exception:
                        pass
            if "mcmod.info" in names:
                try:
                    raw_info = json.loads(zf.read("mcmod.info").decode("utf-8", errors="ignore"))
                    mod_list = raw_info if isinstance(raw_info, list) else raw_info.get("modList", [])
                    for mod in mod_list or []:
                        if mod.get("modid"):
                            ids.append(str(mod["modid"]))
                        if mod.get("name"):
                            ids.append(str(mod["name"]))
                except Exception:
                    pass
    except Exception:
        pass
    return ids


def _strip_json5(text: str) -> str:
    """Strip // and /* */ comments and trailing commas outside string literals."""
    out: list[str] = []
    i = 0
    n = len(text)
    in_str: str | None = None
    while i < n:
        ch = text[i]
        if in_str:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if ch == in_str:
                in_str = None
            i += 1
            continue
        if ch in ('"', "'"):
            in_str = ch
            out.append(ch)
            i += 1
            continue
        if ch == "/" and i + 1 < n:
            nxt = text[i + 1]
            if nxt == "/":
                while i < n and text[i] != "\n":
                    i += 1
                continue
            if nxt == "*":
                i += 2
                while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                    if text[i] == "\n":
                        out.append("\n")
                    i += 1
                i += 2
                continue
        out.append(ch)
        i += 1
    cleaned = "".join(out)
    # Quote unquoted JS object keys on lines cleanly (simple identifier keys)
    cleaned = re.sub(r'([{\[,]\s*)([A-Za-z_][A-Za-z0-9_-]*)(\s*:)', r'\1"\2"\3', cleaned)
    # Remove trailing commas before } or ]
    cleaned = re.sub(r",(\s*[}\]])", r"\1", cleaned)
    return cleaned


def _humanize_label(key: str) -> str:
    s = key.strip().strip('"').strip("'")
    if " " in s:
        return s
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", s)
    s = s.replace("_", " ").replace("-", " ").strip()
    return s[:1].upper() + s[1:] if s else key


def _infer_numeric_meta(
    key: str,
    val: int | float,
    explicit_min: float | None = None,
    explicit_max: float | None = None,
    comment: str = "",
) -> tuple[float | None, float | None, float, bool]:
    """Choose slider bounds and step from explicit metadata or sensible value heuristics."""
    is_float = isinstance(val, float)
    step = 0.05 if is_float else 1

    if explicit_min is not None and explicit_max is not None and explicit_max > explicit_min:
        span = explicit_max - explicit_min
        if is_float:
            step = 0.01 if span <= 2.0 else (0.05 if span <= 10.0 else (0.1 if span <= 100.0 else 1.0))
        return explicit_min, explicit_max, step, True

    low_key = (key + " " + comment).lower()
    if any(w in low_key for w in ("hash", "seed", "port", "uuid")):
        return explicit_min, explicit_max, step, False

    if explicit_min is not None and explicit_max is None:
        top = max(explicit_min + (10.0 if is_float else 100), float(val) * 2.0 if val > explicit_min else explicit_min + 20)
        if not is_float:
            top = float(int(round(top)))
        span = top - explicit_min
        if span <= 500:
            if is_float:
                step = 0.01 if span <= 2.0 else 0.1
            return explicit_min, top, step, True
        return explicit_min, None, step, False

    if explicit_max is not None and explicit_min is None:
        bottom = min(0.0, float(val))
        return bottom, explicit_max, (0.05 if is_float else 1), True

    # Heuristic bounds when comments don't specify #Range:
    if is_float:
        if 0.0 <= val <= 1.0:
            return 0.0, 1.0, 0.01, True
        if 0.0 <= val <= 10.0:
            return 0.0, 10.0, 0.1, True
        if 0.0 <= val <= 100.0:
            return 0.0, 100.0, 0.5, True
        return None, None, 0.1, False

    # Int heuristic
    if 0 <= val <= 100:
        return 0, 100, 1, True
    if 100 < val <= 256:
        return 0, 256, 1, True
    if 256 < val <= 1000:
        return 0, 1000, 10, True
    return None, None, 1, False


def _build_field(
    *,
    key_path: str,
    section: str,
    raw_key: str,
    val: Any,
    comment: str = "",
    explicit_min: float | None = None,
    explicit_max: float | None = None,
    allowed_values: list[str] | None = None,
    line_no: int | None = None,
    meta_extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    base: dict[str, Any] = {
        "key_path": key_path,
        "section": section or "General",
        "label": _humanize_label(raw_key),
        "raw_key": raw_key,
        "comment": comment.strip(),
        "line_no": line_no,
    }
    if meta_extra:
        base.update(meta_extra)

    if isinstance(val, bool):
        base.update({"type": "bool", "value": val, "has_slider": False})
        return base

    if isinstance(val, (int, float)):
        fmin, fmax, step, has_slider = _infer_numeric_meta(raw_key, val, explicit_min, explicit_max, comment)
        base.update(
            {
                "type": "float" if isinstance(val, float) else "int",
                "value": val,
                "min": fmin,
                "max": fmax,
                "step": step,
                "has_slider": has_slider,
            }
        )
        return base

    if isinstance(val, list):
        suggest_kind = _infer_suggest_kind(key_path, comment, val)
        # Nested 2D rule groups: [[{type, negate, value}, ...], ...] (Alex's Mobs / Citadel style)
        if val and all(isinstance(grp, list) and all(_is_rule_dict(r) for r in grp) for grp in val):
            base.update(
                {
                    "type": "biome_rules",
                    "value": val,
                    "is_nested_2d": True,
                    "suggest_kind": suggest_kind or "biome",
                    "has_slider": False,
                }
            )
            return base
        # Flat 1D rule list: [{type, negate, value}, ...]
        if val and all(_is_rule_dict(r) for r in val):
            base.update(
                {
                    "type": "biome_rules",
                    "value": [val],
                    "is_nested_2d": False,
                    "suggest_kind": suggest_kind or "biome",
                    "has_slider": False,
                }
            )
            return base
        # Generic list of structured objects: [{key: val}, ...]
        if val and any(isinstance(x, dict) for x in val):
            clean_objs = [x for x in val if isinstance(x, dict)]
            base.update(
                {
                    "type": "object_list",
                    "value": clean_objs,
                    "suggest_kind": suggest_kind,
                    "has_slider": False,
                }
            )
            return base
        base.update(
            {
                "type": "list",
                "value": [str(x) for x in val],
                "suggest_kind": suggest_kind,
                "has_slider": False,
            }
        )
        return base

    sval = str(val if val is not None else "")
    if allowed_values and len(allowed_values) >= 2:
        opts = list(dict.fromkeys(allowed_values))
        if sval and sval not in opts:
            opts.insert(0, sval)
        base.update({"type": "enum", "value": sval, "options": opts, "has_slider": False})
        return base

    # Binary toggle words without explicit metadata still render as 1-click pill buttons
    for pair in (("ENABLED", "DISABLED"), ("enabled", "disabled"), ("ON", "OFF"), ("on", "off"), ("YES", "NO"), ("yes", "no")):
        if sval in pair:
            base.update({"type": "enum", "value": sval, "options": list(pair), "has_slider": False})
            return base

    if _HEX_COLOR_RE.match(sval):
        base.update({"type": "color", "value": sval, "has_slider": False})
        return base

    suggest_kind = _infer_suggest_kind(key_path, comment, sval)
    base.update({"type": "string", "value": sval, "suggest_kind": suggest_kind, "has_slider": False})
    return base


def _parse_toml_comment_hints(comments: list[str]) -> tuple[str, float | None, float | None, list[str] | None]:
    desc_lines: list[str] = []
    rmin: float | None = None
    rmax: float | None = None
    allowed: list[str] | None = None

    for raw in comments:
        c = raw.strip().lstrip("#").strip()
        if not c:
            continue
        m_btw = _RANGE_BETWEEN_RE.search(c)
        if m_btw:
            try:
                rmin = float(m_btw.group(1))
                rmax = float(m_btw.group(2))
            except ValueError:
                pass
            if c.lower().startswith(("range:", "valid values:")):
                continue
        else:
            m_gte = re.search(r"greater than or equal to\s*([+-]?\d+(?:\.\d+)?)", c, re.IGNORECASE)
            if m_gte:
                try:
                    rmin = float(m_gte.group(1))
                except ValueError:
                    pass
                continue
            m_cmp = re.search(r"Range:\s*(>=|<=|>|<)\s*([+-]?\d+(?:\.\d+)?)", c, re.IGNORECASE)
            if m_cmp:
                try:
                    op, num = m_cmp.group(1), float(m_cmp.group(2))
                    if op in (">", ">="):
                        rmin = num if op == ">=" else (num + (0.01 if "." in m_cmp.group(2) else 1))
                    else:
                        rmax = num if op == "<=" else (num - (0.01 if "." in m_cmp.group(2) else 1))
                except ValueError:
                    pass
                continue

        m_alw = _ALLOWED_VALUES_RE.search(c)
        if m_alw:
            raw_str = (m_alw.group(1) or m_alw.group(2) or "").strip()
            low_raw = raw_str.lower()
            if not low_raw.startswith(("a ", "an ", "any ")):
                raw_opts = [x.strip().strip('"').strip("'") for x in raw_str.split(",")]
                opts = [x for x in raw_opts if x and len(x) <= 40]
                if len(opts) >= 2:
                    allowed = opts
            if c.lower().startswith(("allowed values:", "valid values:", "possible values:", "accepted values:")):
                continue

        low_c = c.lower()
        if low_c.startswith(("default:", "default value:", "name:")):
            continue
        if low_c.startswith("description:"):
            body = c.split(":", 1)[1].strip()
            if not body or body.endswith((".description", ".tooltip")) or (" " not in body and "." in body):
                continue
            c = body
        if c.startswith("- ") or low_c.startswith(("a bracketed list", "a comma-separated list")):
            continue
        desc_lines.append(c)

    return " ".join(desc_lines), rmin, rmax, allowed


def _flatten_toml_dict(
    data: dict[str, Any],
    prefix: str,
    comment_map: dict[str, tuple[str, float | None, float | None, list[str] | None, int | None]],
    fields: list[dict[str, Any]],
) -> None:
    for k, v in data.items():
        dotted = f"{prefix}.{k}" if prefix else str(k)
        if isinstance(v, dict):
            _flatten_toml_dict(v, dotted, comment_map, fields)
            continue
        desc, rmin, rmax, allowed, line_no = comment_map.get(dotted, ("", None, None, None, None))
        if desc == "" and line_no is None:
            desc, rmin, rmax, allowed, line_no = comment_map.get(str(k), ("", None, None, None, None))
        section = prefix or "General"
        fields.append(
            _build_field(
                key_path=dotted,
                section=section,
                raw_key=str(k),
                val=v,
                comment=desc,
                explicit_min=rmin,
                explicit_max=rmax,
                allowed_values=allowed,
                line_no=line_no,
            )
        )


def _parse_toml(text: str) -> list[dict[str, Any]]:
    parsed = tomllib.loads(text)
    comment_map: dict[str, tuple[str, float | None, float | None, list[str] | None, int | None]] = {}
    cur_section = ""
    pending_comments: list[str] = []
    bracket_depth = 0

    for idx, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if bracket_depth > 0:
            bracket_depth += stripped.count("[") - stripped.count("]")
            pending_comments.clear()
            continue
        if not stripped:
            pending_comments.clear()
            continue
        if stripped.startswith("#"):
            pending_comments.append(stripped)
            continue
        m_sec = _TOML_SECTION_RE.match(line)
        if m_sec:
            cur_section = m_sec.group(1).strip().strip('"').strip("'")
            pending_comments.clear()
            continue
        m_kv = _TOML_KV_RE.match(line)
        if m_kv:
            raw_key = m_kv.group(1) or m_kv.group(2) or m_kv.group(3) or ""
            rhs = m_kv.group(4).strip()
            if rhs.startswith("[") and rhs.count("[") > rhs.count("]"):
                bracket_depth = rhs.count("[") - rhs.count("]")
            info = _parse_toml_comment_hints(pending_comments)
            dotted = f"{cur_section}.{raw_key}" if cur_section else raw_key
            comment_map[dotted] = (*info, idx)
            comment_map.setdefault(raw_key, (*info, idx))
            pending_comments.clear()
            continue
        pending_comments.clear()

    fields: list[dict[str, Any]] = []
    _flatten_toml_dict(parsed, "", comment_map, fields)
    return fields


def _extract_json_comments(text: str) -> dict[str, str]:
    """Collect preceding // or /* */ comments keyed by property name."""
    comments: dict[str, str] = {}
    pending: list[str] = []
    in_block = False
    for line in text.splitlines():
        s = line.strip()
        if in_block:
            if "*/" in s:
                in_block = False
                part = s.split("*/", 1)[0].strip(" *")
                if part:
                    pending.append(part)
            else:
                part = s.lstrip(" *")
                if part:
                    pending.append(part)
            continue
        if s.startswith("/*"):
            body = s[2:]
            if "*/" in body:
                part = body.split("*/", 1)[0].strip(" *")
                if part:
                    pending.append(part)
            else:
                in_block = True
                part = body.strip(" *")
                if part:
                    pending.append(part)
            continue
        if s.startswith("//"):
            part = s[2:].strip()
            if part:
                pending.append(part)
            continue
        m = re.match(r'^["\']?([A-Za-z0-9_.\-]+)["\']?\s*:', s)
        if m:
            if pending:
                comments[m.group(1)] = " ".join(pending)
            pending.clear()
        elif s:
            pending.clear()
    return comments


def _parse_json_or_json5(text: str, ext: str) -> list[dict[str, Any]]:
    comment_map = _extract_json_comments(text) if ext == ".json5" or "//" in text or "/*" in text else {}
    cleaned = _strip_json5(text)
    data = json.loads(cleaned)
    if not isinstance(data, dict):
        return []

    fields: list[dict[str, Any]] = []

    def walk(obj: dict[str, Any], prefix: str) -> None:
        for k, v in obj.items():
            dotted = f"{prefix}.{k}" if prefix else str(k)
            if isinstance(v, dict):
                walk(v, dotted)
            else:
                fields.append(
                    _build_field(
                        key_path=dotted,
                        section=prefix or "General",
                        raw_key=str(k),
                        val=v,
                        comment=comment_map.get(str(k), ""),
                    )
                )

    walk(data, "")
    return fields


def _coerce_scalar(raw_val: str) -> Any:
    s = raw_val.strip()
    if (len(s) >= 2) and ((s[0] == '"' and s[-1] == '"') or (s[0] == "'" and s[-1] == "'")):
        return s[1:-1]
    low = s.lower()
    if low == "true":
        return True
    if low == "false":
        return False
    if re.fullmatch(r"[+-]?\d+", s):
        try:
            return int(s)
        except ValueError:
            pass
    if re.fullmatch(r"[+-]?\d+\.\d+", s):
        try:
            return float(s)
        except ValueError:
            pass
    return s


def _parse_kv_config(text: str) -> list[dict[str, Any]]:
    """Parse .cfg, .ini, .properties, .txt, and simple .yml/.yaml key-value configs."""
    fields: list[dict[str, Any]] = []
    lines = text.splitlines()
    section_stack: list[str] = []
    pending_comments: list[str] = []
    i = 0
    while i < len(lines):
        raw_line = lines[i]
        s = raw_line.strip()
        i += 1
        if not s:
            pending_comments.clear()
            continue
        if s.startswith("#") or s.startswith("!") or s.startswith("//"):
            txt_c = s.lstrip("#!/ ").strip()
            if txt_c and not txt_c.startswith("="):
                pending_comments.append(txt_c)
            continue
        # INI [section]
        m_ini = re.match(r"^\[([^\[\]]+)\]$", s)
        if m_ini:
            section_stack = [m_ini.group(1).strip()]
            pending_comments.clear()
            continue
        # Forge cfg section {
        m_blk = re.match(r'^([A-Za-z0-9_.\-" ]+)\s*\{$', s)
        if m_blk:
            section_stack.append(m_blk.group(1).strip().strip('"'))
            pending_comments.clear()
            continue
        if s == "}":
            if section_stack:
                section_stack.pop()
            pending_comments.clear()
            continue
        # Forge multiline list e.g. S:items < ... >
        m_list = re.match(r"^([BIDS]):([A-Za-z0-9_.\- ]+)\s*<$", s)
        if m_list:
            prefix_t, raw_k = m_list.group(1), m_list.group(2).strip()
            list_vals: list[str] = []
            start_ln = i
            while i < len(lines):
                nxt = lines[i].strip()
                i += 1
                if nxt == ">":
                    break
                if nxt:
                    list_vals.append(nxt)
            sec = ".".join(section_stack) or "General"
            kp = f"{sec}.{raw_k}" if section_stack else raw_k
            desc, rmin, rmax, allowed = _parse_toml_comment_hints(pending_comments)
            fields.append(
                _build_field(
                    key_path=kp,
                    section=sec,
                    raw_key=raw_k,
                    val=list_vals,
                    comment=desc,
                    line_no=start_ln,
                    meta_extra={"cfg_prefix": prefix_t, "multiline_list": True},
                )
            )
            pending_comments.clear()
            continue

        # Standard key=value or key: value (ignore YAML list items or nested YAML map header `section:`)
        if re.match(r"^[A-Za-z0-9_.\-\" ]+\s*:\s*$", s):
            section_stack = [s.rstrip(":").strip().strip('"')]
            pending_comments.clear()
            continue

        m_kv = _KV_LINE_RE.match(raw_line)
        if m_kv:
            cfg_prefix, raw_k, sep, rhs = m_kv.group(1) or "", m_kv.group(2).strip(), m_kv.group(3), m_kv.group(4).strip()
            # Strip trailing inline comment outside quotes if simple
            if "#" in rhs and not rhs.startswith(('"', "'", "#")):
                rhs = rhs.split("#", 1)[0].strip()
            val = _coerce_scalar(rhs)
            sec = ".".join(section_stack) or "General"
            kp = f"{sec}.{raw_k}" if section_stack else raw_k
            desc, rmin, rmax, allowed = _parse_toml_comment_hints(pending_comments)
            fields.append(
                _build_field(
                    key_path=kp,
                    section=sec,
                    raw_key=raw_k,
                    val=val,
                    comment=desc,
                    explicit_min=rmin,
                    explicit_max=rmax,
                    allowed_values=allowed,
                    line_no=i,
                    meta_extra={"cfg_prefix": cfg_prefix, "kv_sep": sep},
                )
            )
            pending_comments.clear()
            continue
        pending_comments.clear()
    return fields


def _group_fields(fields: list[dict[str, Any]]) -> list[dict[str, Any]]:
    sections: list[dict[str, Any]] = []
    sec_map: dict[str, list[dict[str, Any]]] = {}
    for f in fields:
        sec_name = f.get("section") or "General"
        if sec_name not in sec_map:
            sec_map[sec_name] = []
            sections.append({"name": sec_name, "fields": sec_map[sec_name]})
        sec_map[sec_name].append(f)
    return sections


def parse_config_file(path: Path) -> dict[str, Any]:
    raw_text = path.read_text(encoding="utf-8", errors="replace")
    ext = path.suffix.lower()
    parse_error = ""
    fields: list[dict[str, Any]] = []

    try:
        if ext == ".toml":
            fields = _parse_toml(raw_text)
        elif ext in (".json", ".json5"):
            fields = _parse_json_or_json5(raw_text, ext)
        else:
            fields = _parse_kv_config(raw_text)
    except Exception as exc:
        parse_error = str(exc)

    return {
        "ext": ext,
        "sections": _group_fields(fields),
        "field_count": len(fields),
        "raw_text": raw_text,
        "parse_error": parse_error,
    }


def _format_toml_value(val: Any) -> str:
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, int):
        return str(val)
    if isinstance(val, float):
        # Avoid scientific notation or ugly float tails
        return f"{val:.6g}" if abs(val) >= 1e-4 or val == 0 else str(val)
    if isinstance(val, list):
        items = ", ".join(json.dumps(str(x), ensure_ascii=False) for x in val)
        return f"[{items}]"
    return json.dumps(str(val), ensure_ascii=False)


def _save_toml_in_place(raw_text: str, updates: dict[str, Any], parsed_fields: list[dict[str, Any]]) -> str:
    """Update modified keys inside TOML text while preserving comments and formatting."""
    by_path = {f["key_path"]: f for f in parsed_fields}
    line_updates: dict[int, tuple[dict[str, Any], Any]] = {}
    for kp, new_val in updates.items():
        meta = by_path.get(kp)
        if meta and meta.get("line_no"):
            line_updates[int(meta["line_no"])] = (meta, new_val)

    lines = raw_text.splitlines(keepends=True)
    out: list[str] = []
    idx = 0
    while idx < len(lines):
        ln_num = idx + 1
        line = lines[idx]
        if ln_num in line_updates:
            meta, new_val = line_updates[ln_num]
            eol = "\r\n" if line.endswith("\r\n") else ("\n" if line.endswith("\n") else "")
            body = line[:-len(eol)] if eol else line
            m_kv = re.match(r'^(\s*(?:"[^"]+"|\'[^\']+\'|[A-Za-z0-9_.-]+)\s*=\s*)(.*)$', body)
            if m_kv:
                prefix, old_rhs = m_kv.group(1), m_kv.group(2).strip()
                # Skip original multiline bracket block if old_rhs opened '[' without closing ']'
                if old_rhs.startswith("[") and old_rhs.count("[") > old_rhs.count("]"):
                    depth = old_rhs.count("[") - old_rhs.count("]")
                    while depth > 0 and idx + 1 < len(lines):
                        idx += 1
                        nxt = lines[idx]
                        depth += nxt.count("[") - nxt.count("]")
                coerced = _coerce_like(new_val, meta)
                out.append(f"{prefix}{_format_toml_value(coerced)}{eol}")
                idx += 1
                continue
        out.append(line)
        idx += 1
    return "".join(out)


def _coerce_like(val: Any, meta: dict[str, Any]) -> Any:
    t = meta.get("type")
    if t == "bool":
        if isinstance(val, bool):
            return val
        return str(val).strip().lower() in ("1", "true", "yes", "on")
    if t == "int":
        try:
            return int(round(float(val)))
        except Exception:
            return meta.get("value", 0)
    if t == "float":
        try:
            return float(val)
        except Exception:
            return meta.get("value", 0.0)
    if t == "list":
        if isinstance(val, list):
            return [str(x) for x in val]
        return [s.strip() for s in str(val).split(",") if s.strip()]
    if t == "biome_rules":
        groups: list[list[dict[str, Any]]] = []
        raw_groups = val if isinstance(val, list) else []
        for grp in raw_groups:
            if not isinstance(grp, list):
                continue
            cleaned_grp: list[dict[str, Any]] = []
            for r in grp:
                if not isinstance(r, dict):
                    continue
                val_str = str(r.get("value", "")).strip()
                if not val_str:
                    continue
                cleaned_grp.append(
                    {
                        "type": str(r.get("type") or "REGISTRY_NAME"),
                        "negate": bool(r.get("negate", False)),
                        "value": val_str,
                    }
                )
            if cleaned_grp:
                groups.append(cleaned_grp)
        if not meta.get("is_nested_2d", True):
            return groups[0] if groups else []
        return groups
    if t == "object_list":
        if isinstance(val, list):
            return [dict(x) for x in val if isinstance(x, dict)]
        return meta.get("value", [])
    return str(val if val is not None else "")


def _save_json_updates(raw_text: str, ext: str, updates: dict[str, Any], parsed_fields: list[dict[str, Any]]) -> str:
    by_path = {f["key_path"]: f for f in parsed_fields}
    cleaned = _strip_json5(raw_text)
    data = json.loads(cleaned)
    for kp, new_val in updates.items():
        meta = by_path.get(kp)
        coerced = _coerce_like(new_val, meta) if meta else new_val
        parts = kp.split(".")
        cur = data
        for seg in parts[:-1]:
            if isinstance(cur, dict) and seg in cur and isinstance(cur[seg], dict):
                cur = cur[seg]
            else:
                cur = None
                break
        if isinstance(cur, dict):
            cur[parts[-1]] = coerced
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def _save_kv_in_place(raw_text: str, updates: dict[str, Any], parsed_fields: list[dict[str, Any]]) -> str:
    by_path = {f["key_path"]: f for f in parsed_fields}
    line_updates: dict[int, tuple[dict[str, Any], Any]] = {}
    for kp, new_val in updates.items():
        meta = by_path.get(kp)
        if meta and meta.get("line_no"):
            line_updates[int(meta["line_no"])] = (meta, new_val)

    lines = raw_text.splitlines(keepends=True)
    out: list[str] = []
    idx = 0
    while idx < len(lines):
        ln_num = idx + 1
        line = lines[idx]
        if ln_num in line_updates:
            meta, new_val = line_updates[ln_num]
            eol = "\r\n" if line.endswith("\r\n") else ("\n" if line.endswith("\n") else "")
            indent = re.match(r"^(\s*)", line).group(1)
            coerced = _coerce_like(new_val, meta)
            if meta.get("multiline_list") and isinstance(coerced, list):
                prefix_t = meta.get("cfg_prefix", "S")
                raw_k = meta.get("raw_key", "")
                out.append(f"{indent}{prefix_t}:{raw_k} <{eol}")
                for item in coerced:
                    out.append(f"{indent}    {item}{eol}")
                # Skip original list body until >
                while idx + 1 < len(lines):
                    idx += 1
                    if lines[idx].strip() == ">":
                        out.append(lines[idx])
                        break
                idx += 1
                continue
            body = line[:-len(eol)] if eol else line
            m_kv = re.match(r"^(\s*(?:[BIDS]:)?[A-Za-z0-9_.\-\/\"' ]+?\s*[=:]\s*)(.*)$", body)
            if m_kv:
                prefix = m_kv.group(1)
                if isinstance(coerced, bool):
                    val_str = "true" if coerced else "false"
                elif isinstance(coerced, float):
                    val_str = f"{coerced:.6g}" if abs(coerced) >= 1e-4 or coerced == 0 else str(coerced)
                else:
                    val_str = str(coerced)
                out.append(f"{prefix}{val_str}{eol}")
                idx += 1
                continue
        out.append(line)
        idx += 1
    return "".join(out)


def save_config_file(
    path: Path,
    updates: dict[str, Any] | None = None,
    raw_text_override: str | None = None,
) -> dict[str, Any]:
    if raw_text_override is not None:
        path.write_text(raw_text_override, encoding="utf-8")
        return parse_config_file(path)

    cur_text = path.read_text(encoding="utf-8", errors="replace")
    parsed = parse_config_file(path)
    all_fields = [f for sec in parsed["sections"] for f in sec["fields"]]
    ext = path.suffix.lower()

    if updates:
        if ext == ".toml":
            new_text = _save_toml_in_place(cur_text, updates, all_fields)
        elif ext in (".json", ".json5"):
            new_text = _save_json_updates(cur_text, ext, updates, all_fields)
        else:
            new_text = _save_kv_in_place(cur_text, updates, all_fields)
        path.write_text(new_text, encoding="utf-8")

    return parse_config_file(path)


def _safe_config_path(mc_dir: Path, rel_path: str) -> Path:
    clean = str(rel_path or "").replace("\\", "/").lstrip("/")
    target = (mc_dir / clean).resolve()
    mc_resolved = mc_dir.resolve()
    if mc_resolved not in target.parents:
        raise ValueError("Недопустимый путь конфигурации.")
    cfg_root = (mc_dir / "config").resolve()
    def_root = (mc_dir / "defaultconfigs").resolve()
    if cfg_root not in target.parents and def_root not in target.parents:
        raise ValueError("Редактировать можно только файлы в config/ или defaultconfigs/.")
    if not target.is_file():
        raise FileNotFoundError(f"Файл конфигурации не найден: {rel_path}")
    return target


def _prettify_config_entry(
    file: Path,
    rel_inside: str,
    owner_name: str = "",
    owner_tokens: list[str] | None = None,
) -> tuple[str, str]:
    """Generate a clean human title and subtitle without ugly folder/suffix noise."""
    stem = file.stem
    ext_label = file.suffix.lstrip(".").upper() or "CFG"
    role = ""

    role_patterns = [
        (r"[_-]+spawns?$", "Спавн"),
        (r"[_-]+client$", "Клиент"),
        (r"[_-]+common$", "Общие"),
        (r"[_-]+server$", "Сервер"),
        (r"[_-]+startup$", "Запуск"),
    ]
    clean_stem = stem
    for pat, label in role_patterns:
        if re.search(pat, clean_stem, flags=re.IGNORECASE):
            role = label
            clean_stem = re.sub(pat, "", clean_stem, flags=re.IGNORECASE)
            break

    # Strip folder/mod prefix when redundant (e.g. aether-client -> "", alexsmobs -> "")
    stem_norm = _norm_token(clean_stem)
    dir_part = rel_inside.split("/", 1)[0] if "/" in rel_inside else ""
    dir_norm = _norm_token(dir_part)
    toks = list(owner_tokens or [])
    if dir_norm and dir_norm not in toks:
        toks.append(dir_norm)

    is_main = not clean_stem or (stem_norm and any(stem_norm == t for t in toks))
    if not is_main and dir_norm and stem_norm.startswith(dir_norm):
        trimmed = re.sub(rf"^{re.escape(dir_part)}[_.\-\s]+", "", clean_stem, flags=re.IGNORECASE)
        if trimmed:
            clean_stem = trimmed

    pretty_core = " ".join(w.capitalize() if not w.isupper() else w for w in re.split(r"[_\-\s]+", clean_stem) if w)
    mod_label = (owner_name or "").strip()

    if is_main:
        if role:
            title = role
            sub_parts = [p for p in (mod_label, ext_label) if p]
        else:
            title = mod_label or pretty_core or file.stem
            sub_parts = ["Основные настройки", ext_label]
    else:
        if role and role != "Спавн":
            title = f"{pretty_core} · {role}" if pretty_core else role
            sub_parts = [p for p in (mod_label, ext_label) if p]
        else:
            title = pretty_core or mod_label or file.stem
            sub_parts = [p for p in (mod_label, role, ext_label) if p]

    return title, " · ".join(sub_parts)


def find_mod_configs(
    instance_mgr: InstanceManager,
    instance_id: str,
    mod_filename: str = "",
    mod_name: str = "",
    mod_slug: str = "",
) -> dict[str, Any]:
    mc_dir = instance_mgr.get_mc_dir(instance_id)
    tokens: list[str] = []

    def add_tok(raw: str) -> None:
        t = _norm_token(raw)
        if t and len(t) >= 2 and t not in tokens:
            tokens.append(t)

    if mod_slug:
        add_tok(mod_slug)
        add_tok(re.sub(r"-(?:fabric|neoforge|forge|quilt)$", "", mod_slug, flags=re.IGNORECASE))
    if mod_name:
        cleaned_name = re.sub(r"\s*[\(\[].*?[\)\]]\s*", " ", mod_name)
        cleaned_name = re.sub(
            r"(?:\bfor\s+)?(?:(?:fabric|neoforge|forge|quilt)(?:\s*[/,|&+\-]\s*(?:fabric|neoforge|forge|quilt))*)\b",
            " ",
            cleaned_name,
            flags=re.IGNORECASE,
        )
        add_tok(cleaned_name)
        for acr in re.findall(r"[\(\[]([A-Za-z0-9_-]{2,14})[\)\]]", mod_name):
            add_tok(acr)
    if mod_filename:
        jar_file = mc_dir / "mods" / mod_filename
        for mid in _extract_jar_mod_ids(jar_file):
            add_tok(mid)
        base = re.sub(r"\.(?:jar|disabled)+$", "", mod_filename, flags=re.IGNORECASE)
        base = re.sub(r"[-_+](?:v?\d[\d.+a-z-]*|mc[\d.]+|fabric|forge|neoforge|quilt).*$", "", base, flags=re.IGNORECASE)
        add_tok(base)

    # Index installed mods in this instance to resolve icons & mod titles for every config file
    installed_index: list[tuple[list[str], str, str]] = []
    current_mod_icon = ""
    try:
        for im in instance_mgr.list_installed_mods(instance_id):
            m_toks: list[str] = []
            for cand in (im.get("slug", ""), im.get("project_name", ""), im.get("base_filename", "").replace(".jar", "")):
                c_clean = re.sub(r"\s*[\(\[].*?[\)\]]\s*", " ", str(cand or ""))
                c_clean = re.sub(r"[-_+](?:v?\d[\d.+a-z-]*|mc[\d.]+|fabric|forge|neoforge|quilt).*$", "", c_clean, flags=re.IGNORECASE)
                nt = _norm_token(c_clean)
                if nt and len(nt) >= 2 and nt not in m_toks:
                    m_toks.append(nt)
            pname = im.get("project_name") or ""
            picon = im.get("icon_url") or ""
            installed_index.append((m_toks, pname, picon))
            if im.get("filename") == mod_filename or (mod_slug and im.get("slug") == mod_slug):
                if picon:
                    current_mod_icon = picon
    except Exception:
        pass

    def _lookup_owner(top_dir_norm: str, stem_norm: str) -> tuple[str, str, list[str]]:
        for m_toks, pname, picon in installed_index:
            for mt in m_toks:
                if top_dir_norm and (top_dir_norm == mt or top_dir_norm.startswith(mt) or (len(top_dir_norm) >= 4 and mt.startswith(top_dir_norm))):
                    return pname, picon, m_toks
                if stem_norm and (stem_norm == mt or stem_norm.startswith(mt) or (len(mt) >= 4 and mt in stem_norm)):
                    return pname, picon, m_toks
        return "", "", []

    all_configs: list[dict[str, Any]] = []
    matched: list[dict[str, Any]] = []

    for dir_name in ("config", "defaultconfigs"):
        root = mc_dir / dir_name
        if not root.is_dir():
            continue
        for file in sorted(root.rglob("*"), key=lambda p: p.as_posix().lower()):
            if not file.is_file():
                continue
            ext = file.suffix.lower()
            if ext not in CONFIG_EXTS:
                continue
            try:
                sz = file.stat().st_size
            except OSError:
                continue
            if sz > MAX_CONFIG_BYTES:
                continue
            rel = file.relative_to(mc_dir).as_posix()
            rel_inside = file.relative_to(root).as_posix()
            stem_norm = _norm_token(file.stem)
            top_dir_norm = _norm_token(rel_inside.split("/", 1)[0]) if "/" in rel_inside else ""

            is_match = False
            for tok in tokens:
                if top_dir_norm and (top_dir_norm == tok or top_dir_norm.startswith(tok) or (len(top_dir_norm) >= 4 and tok.startswith(top_dir_norm))):
                    is_match = True
                    break
                if stem_norm and (
                    stem_norm == tok
                    or stem_norm.startswith(tok)
                    or (len(tok) >= 4 and tok in stem_norm)
                    or (len(stem_norm) >= 4 and tok.startswith(stem_norm))
                ):
                    is_match = True
                    break

            if is_match:
                owner_name = mod_name or ""
                owner_icon = current_mod_icon
                owner_toks = tokens
            else:
                owner_name, owner_icon, owner_toks = _lookup_owner(top_dir_norm, stem_norm)

            pretty_title, pretty_sub = _prettify_config_entry(file, rel_inside, owner_name, owner_toks)
            entry = {
                "rel_path": rel,
                "display_name": rel_inside,
                "pretty_title": pretty_title,
                "pretty_sub": pretty_sub,
                "mod_name": owner_name,
                "icon_url": owner_icon,
                "name": file.name,
                "ext": ext,
                "size_bytes": sz,
                "dir_group": dir_name,
            }
            all_configs.append(entry)
            if is_match:
                matched.append(entry)

    return {
        "matched": matched,
        "all_configs": all_configs,
        "tokens": tokens,
        "config_dir": str(mc_dir / "config"),
    }


def open_mod_config_file(instance_mgr: InstanceManager, instance_id: str, rel_path: str) -> None:
    mc_dir = instance_mgr.get_mc_dir(instance_id)
    target = _safe_config_path(mc_dir, rel_path)
    try:
        os.startfile(str(target))
    except Exception:
        subprocess.Popen(["explorer", "/select,", str(target)])


_RU_CACHE_PATH = CACHE_DIR / "config_ru_cache.json"
_RU_CACHE: dict[str, str] | None = None

_BUILTIN_RU_TERMS: dict[str, str] = {
    "general": "Общие",
    "common": "Общие",
    "client": "Клиент",
    "server": "Сервер",
    "rendering": "Рендеринг",
    "graphics": "Графика",
    "gui": "Интерфейс",
    "hud": "HUD",
    "overlay": "Оверлей",
    "overlays": "Оверлеи",
    "sound": "Звук",
    "sounds": "Звуки",
    "audio": "Аудио",
    "particles": "Частицы",
    "spawning": "Спавн",
    "spawn": "Спавн",
    "biomes": "Биомы",
    "biome": "Биом",
    "dimensions": "Измерения",
    "dimension": "Измерение",
    "entities": "Сущности",
    "entity": "Сущность",
    "mobs": "Мобы",
    "worldgen": "Генерация мира",
    "world": "Мир",
    "debug": "Отладка",
    "performance": "Производительность",
    "optimization": "Оптимизация",
    "optimizations": "Оптимизация",
    "compatibility": "Совместимость",
    "integration": "Интеграция",
    "tooltip": "Подсказки",
    "tooltips": "Подсказки",
    "handlers": "Обработчики",
    "effects": "Эффекты",
    "effect": "Эффект",
    "explosion": "Взрыв",
    "damage": "Урон",
    "enabled": "Включено",
    "enable": "Включить",
    "disabled": "Отключено",
    "disable": "Отключить",
    "opacity": "Непрозрачность",
    "volume": "Громкость",
    "scale": "Масштаб",
    "size": "Размер",
    "range": "Дальность",
    "radius": "Радиус",
    "delay": "Задержка",
    "duration": "Длительность",
    "cooldown": "Перезарядка",
    "chance": "Шанс",
    "speed": "Скорость",
    "health": "Здоровье",
    "whitelist": "Белый список",
    "blacklist": "Чёрный список",
    "items": "Предметы",
    "blocks": "Блоки",
    "enchantments": "Зачарования",
    "misc": "Разное",
    "miscellaneous": "Разное",
    "advanced": "Расширенные",
    "colors": "Цвета",
    "color": "Цвет",
}


def _load_ru_cache() -> dict[str, str]:
    global _RU_CACHE
    if _RU_CACHE is not None:
        return _RU_CACHE
    try:
        if _RU_CACHE_PATH.is_file():
            data = json.loads(_RU_CACHE_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                _RU_CACHE = {str(k): str(v) for k, v in data.items()}
                return _RU_CACHE
    except Exception:
        pass
    _RU_CACHE = {}
    return _RU_CACHE


def _save_ru_cache(cache: dict[str, str]) -> None:
    try:
        _RU_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        # Cap cache at 8000 entries to stay compact
        trimmed = dict(list(cache.items())[-8000:])
        _RU_CACHE_PATH.write_text(json.dumps(trimmed, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


def _is_already_ru(text: str) -> bool:
    return bool(re.search(r"[а-яА-ЯёЁ]", text or ""))


def _batch_translate_en_ru(texts: list[str]) -> dict[str, str]:
    """Translate unique English config labels/descriptions into Russian using cache + batched API."""
    cache = _load_ru_cache()
    out: dict[str, str] = {}
    pending: list[str] = []

    for raw in texts:
        t = (raw or "").strip()
        if not t or _is_already_ru(t):
            continue
        low = t.lower()
        if low in _BUILTIN_RU_TERMS:
            out[t] = _BUILTIN_RU_TERMS[low]
        elif t in cache:
            out[t] = cache[t]
        elif t not in pending:
            pending.append(t)

    if not pending:
        return out

    def _call_batch(chunk: list[str]) -> list[str] | None:
        sep = "\n@@\n"
        try:
            resp = requests.get(
                "https://translate.googleapis.com/translate_a/single",
                params={"client": "gtx", "sl": "en", "tl": "ru", "dt": "t", "q": sep.join(chunk)},
                timeout=4.5,
            )
            resp.raise_for_status()
            data = resp.json()
            joined = "".join(seg[0] for seg in (data[0] or []) if seg and seg[0])
            parts = [p.strip() for p in joined.split("@@")]
            if len(parts) == len(chunk):
                return parts
        except Exception:
            return None
        return None

    # Pack into batches under ~1400 chars
    batches: list[list[str]] = []
    cur: list[str] = []
    cur_len = 0
    for item in pending:
        if len(item) > 900:
            item_s = item[:900]
        else:
            item_s = item
        if cur and cur_len + len(item_s) + 4 > 1400:
            batches.append(cur)
            cur = [item_s]
            cur_len = len(item_s)
        else:
            cur.append(item_s)
            cur_len += len(item_s) + 4
    if cur:
        batches.append(cur)

    updated_cache = False
    for batch in batches[:12]:
        translated = _call_batch(batch)
        if translated is None and len(batch) > 1:
            # Split once to halves on separator mismatch
            mid = len(batch) // 2
            left = _call_batch(batch[:mid]) or []
            right = _call_batch(batch[mid:]) or []
            if len(left) + len(right) == len(batch):
                translated = left + right
        if not translated:
            continue
        for src, dst in zip(batch, translated):
            if dst:
                clean_dst = dst[:1].upper() + dst[1:] if len(dst) > 1 and src[:1].isupper() else dst
                out[src] = clean_dst
                cache[src] = clean_dst
                updated_cache = True

    if updated_cache:
        _save_ru_cache(cache)
    return out


def translate_parsed_config_ru(parsed: dict[str, Any]) -> dict[str, Any]:
    """Translate section titles, field labels, and comments to Russian in-place, preserving orig_* keys."""
    sections = parsed.get("sections") or []
    to_translate: list[str] = []

    for sec in sections:
        sec_name = sec.get("name") or ""
        sec.setdefault("orig_name", sec_name)
        for seg in sec_name.split("."):
            seg_human = _humanize_label(seg)
            if seg_human:
                to_translate.append(seg_human)
        for f in sec.get("fields") or []:
            lbl = f.get("label") or ""
            f.setdefault("orig_label", lbl)
            if lbl:
                to_translate.append(lbl)
            cmt = (f.get("comment") or "").strip()
            f.setdefault("orig_comment", cmt)
            if cmt:
                to_translate.append(cmt)

    if not to_translate:
        return parsed

    tr_map = _batch_translate_en_ru(to_translate)

    for sec in sections:
        orig_sec = sec.get("orig_name") or sec.get("name") or ""
        if "." in orig_sec:
            sec["name"] = " · ".join(tr_map.get(_humanize_label(s), _humanize_label(s)) for s in orig_sec.split("."))
        else:
            hh = _humanize_label(orig_sec)
            sec["name"] = tr_map.get(hh, orig_sec)
        for f in sec.get("fields") or []:
            olbl = f.get("orig_label") or f.get("label") or ""
            if olbl in tr_map:
                f["label"] = tr_map[olbl]
            ocmt = f.get("orig_comment") or f.get("comment") or ""
            if ocmt in tr_map:
                f["comment"] = tr_map[ocmt]

    parsed["translated_ru"] = True
    return parsed
