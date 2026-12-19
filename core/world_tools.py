"""Pure-Python NBT reader, Worlds/Servers/Screenshots/ResourcePacks scanner, and World Backups."""

from __future__ import annotations

import base64
import gzip
import io
import json
import socket
import struct
import time
import zipfile
import tempfile
import uuid
from . import center
from pathlib import Path
from typing import Any


# ---- Minimal Pure-Python NBT Reader (sufficient for level.dat and servers.dat) ----

def _read_str(buf: io.BytesIO) -> str:
    raw = buf.read(2)
    if len(raw) < 2:
        return ""
    length = struct.unpack(">H", raw)[0]
    return buf.read(length).decode("utf-8", errors="replace")


def _read_tag(buf: io.BytesIO, tag_type: int) -> Any:
    if tag_type == 1:
        return struct.unpack(">b", buf.read(1))[0]
    if tag_type == 2:
        return struct.unpack(">h", buf.read(2))[0]
    if tag_type == 3:
        return struct.unpack(">i", buf.read(4))[0]
    if tag_type == 4:
        return struct.unpack(">q", buf.read(8))[0]
    if tag_type == 5:
        return struct.unpack(">f", buf.read(4))[0]
    if tag_type == 6:
        return struct.unpack(">d", buf.read(8))[0]
    if tag_type == 7:
        n = struct.unpack(">i", buf.read(4))[0]
        buf.read(max(0, n))
        return None
    if tag_type == 8:
        return _read_str(buf)
    if tag_type == 9:
        sub_type = struct.unpack(">B", buf.read(1))[0]
        count = struct.unpack(">i", buf.read(4))[0]
        return [_read_tag(buf, sub_type) for _ in range(max(0, count))]
    if tag_type == 10:
        out: dict[str, Any] = {}
        while True:
            t_raw = buf.read(1)
            if not t_raw:
                break
            t = t_raw[0]
            if t == 0:
                break
            name = _read_str(buf)
            out[name] = _read_tag(buf, t)
        return out
    if tag_type == 11:
        n = struct.unpack(">i", buf.read(4))[0]
        buf.read(max(0, n) * 4)
        return None
    if tag_type == 12:
        n = struct.unpack(">i", buf.read(4))[0]
        buf.read(max(0, n) * 8)
        return None
    return None


def parse_nbt_file(path: Path) -> dict[str, Any]:
    """Parse gzipped or raw NBT file into a Python dict."""
    raw = path.read_bytes()
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    buf = io.BytesIO(raw)
    root_type = buf.read(1)
    if not root_type or root_type[0] != 10:
        return {}
    _read_str(buf)  # root name
    res = _read_tag(buf, 10)
    return res if isinstance(res, dict) else {}


# ---- Worlds & Backups ----

GAME_TYPES = {0: "Выживание", 1: "Творческий", 2: "Приключение", 3: "Наблюдатель"}


def list_worlds(mc_dir: Path, inst_dir: Path) -> list[dict[str, Any]]:
    saves_dir = mc_dir / "saves"
    if not saves_dir.exists():
        return []
    backups_dir = inst_dir / "backups"
    counts = {}
    if backups_dir.exists():
        for item in backups_dir.glob("*.zip"):
            key = item.stem.rpartition("__")[0]
            counts[key] = counts.get(key, 0) + 1
    worlds: list[dict[str, Any]] = []

    for entry in sorted(saves_dir.iterdir(), key=lambda p: p.name.lower()):
        if not entry.is_dir():
            continue
        level_dat = entry / "level.dat"
        if not level_dat.exists():
            continue
        name = entry.name
        last_played = int(level_dat.stat().st_mtime * 1000)
        gamemode = "Выживание"
        hardcore = False
        try:
            nbt = parse_nbt_file(level_dat)
            data = nbt.get("Data", nbt)
            name = data.get("LevelName") or name
            last_played = int(data.get("LastPlayed") or last_played)
            hardcore = bool(data.get("hardcore", 0))
            gt = int(data.get("GameType", 0))
            gamemode = "Хардкор" if hardcore else GAME_TYPES.get(gt, "Выживание")
        except Exception:
            pass

        icon_path = entry / "icon.png"
        icon_url = f"{icon_path.as_uri()}?v={int(icon_path.stat().st_mtime)}" if icon_path.exists() else ""

        backup_count = counts.get(entry.name, 0)
        worlds.append(
            {
                "folder": entry.name,
                "name": str(name),
                "gamemode": gamemode,
                "hardcore": hardcore,
                "last_played": last_played,
                "icon_url": icon_url,
                "backup_count": backup_count,
            }
        )
    worlds.sort(key=lambda w: w["last_played"], reverse=True)
    return worlds


def create_world_backup(mc_dir: Path, inst_dir: Path, world_folder: str) -> dict[str, Any]:
    src = center.child(mc_dir / "saves", world_folder)
    if not src.exists():
        raise ValueError("Папка мира не найдена.")
    backups_dir = inst_dir / "backups"
    backups_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    zip_path = backups_dir / f"{world_folder}__{stamp}-{uuid.uuid4().hex[:8]}.zip"
    with center.archive(zip_path, compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for file in src.rglob("*"):
            if file.is_file() and file.name != "session.lock":
                zf.write(file, arcname=file.relative_to(src))
    return {"filename": zip_path.name, "size_bytes": zip_path.stat().st_size, "created_at": int(time.time())}


def list_world_backups(inst_dir: Path, world_folder: str = "") -> list[dict[str, Any]]:
    backups_dir = inst_dir / "backups"
    if not backups_dir.exists():
        return []
    out: list[dict[str, Any]] = []
    for f in sorted(backups_dir.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
        if not f.is_file() or f.suffix.lower() != ".zip":
            continue
        if world_folder and f.stem.rpartition("__")[0] != world_folder:
            continue
        parts = f.name.rsplit("__", 1)
        out.append(
            {
                "filename": f.name,
                "world_folder": parts[0] if len(parts) == 2 else "",
                "size_bytes": f.stat().st_size,
                "created_at": int(f.stat().st_mtime),
            }
        )
    return out


def restore_world_backup(mc_dir: Path, inst_dir: Path, filename: str) -> str:
    archive = center.child(inst_dir / "backups", filename)
    folder = filename.rpartition("__")[0]
    saves = mc_dir / "saves"
    saves.mkdir(exist_ok=True)
    dest = center.child(saves, folder)
    with tempfile.TemporaryDirectory(dir=mc_dir) as tmp:
        stage = Path(tmp)/"world"
        with zipfile.ZipFile(archive) as z:
            if "level.dat" not in z.namelist() or not z.getinfo("level.dat").file_size:
                raise ValueError("Нет данных мира в архиве")
            z.extractall(stage)
        if dest.exists():
            create_world_backup(mc_dir, inst_dir, folder)
        with center.replace_set([(stage, dest)], mc_dir):
            pass
    return folder


def delete_world_backup(inst_dir: Path, filename: str) -> None:
    p = inst_dir / "backups" / filename
    if p.exists():
        p.unlink()


# ---- Servers & Live SLP Ping ----

def list_servers(mc_dir: Path) -> list[dict[str, Any]]:
    srv_file = mc_dir / "servers.dat"
    if not srv_file.exists():
        return []
    try:
        nbt = parse_nbt_file(srv_file)
        raw_list = nbt.get("servers", [])
    except Exception:
        return []

    servers: list[dict[str, Any]] = []
    for item in raw_list:
        if not isinstance(item, dict):
            continue
        ip = str(item.get("ip", "")).strip()
        if not ip:
            continue
        icon_b64 = str(item.get("icon", "")).strip()
        servers.append(
            {
                "name": str(item.get("name", ip)),
                "ip": ip,
                "icon_data_url": f"data:image/png;base64,{icon_b64}" if icon_b64 else "",
            }
        )
    return servers


def _encode_varint(val: int) -> bytes:
    out = bytearray()
    while True:
        part = val & 0x7F
        val >>= 7
        if val != 0:
            part |= 0x80
        out.append(part)
        if val == 0:
            break
    return bytes(out)


def _read_varint(sock: socket.socket) -> int:
    num = 0
    for i in range(5):
        b = sock.recv(1)
        if not b:
            raise EOFError("Connection closed")
        val = b[0]
        num |= (val & 0x7F) << (7 * i)
        if not (val & 0x80):
            return num
    raise ValueError("VarInt too big")


def _flatten_motd(desc: Any) -> str:
    if isinstance(desc, str):
        return desc
    if isinstance(desc, dict):
        text = str(desc.get("text", ""))
        for extra in desc.get("extra", []):
            text += _flatten_motd(extra)
        return text
    if isinstance(desc, list):
        return "".join(_flatten_motd(x) for x in desc)
    return ""


def ping_minecraft_server(address: str, timeout: float = 2.5) -> dict[str, Any]:
    """Perform Minecraft Server List Ping (1.7+) to fetch online status, players, MOTD, latency."""
    host = address.strip()
    port = 25565
    if ":" in host and not host.startswith("["):
        parts = host.rsplit(":", 1)
        if parts[1].isdigit():
            host, port = parts[0], int(parts[1])

    t0 = time.monotonic()
    try:
        with socket.create_connection((host, port), timeout=timeout) as sock:
            sock.settimeout(timeout)
            host_bytes = host.encode("utf-8")
            handshake_data = (
                b"\x00"
                + _encode_varint(767)
                + _encode_varint(len(host_bytes))
                + host_bytes
                + struct.pack(">H", port)
                + _encode_varint(1)
            )
            sock.sendall(_encode_varint(len(handshake_data)) + handshake_data)
            sock.sendall(b"\x01\x00")

            _read_varint(sock)  # packet length
            pkt_id = _read_varint(sock)
            if pkt_id != 0:
                raise RuntimeError("Invalid SLP response")
            json_len = _read_varint(sock)
            chunks = bytearray()
            while len(chunks) < json_len:
                chunk = sock.recv(min(4096, json_len - len(chunks)))
                if not chunk:
                    break
                chunks.extend(chunk)
            latency_ms = int((time.monotonic() - t0) * 1000)
            payload = json.loads(chunks.decode("utf-8", errors="replace"))
            players = payload.get("players") or {}
            motd = _flatten_motd(payload.get("description", ""))
            return {
                "online": True,
                "players_online": int(players.get("online", 0)),
                "players_max": int(players.get("max", 0)),
                "version": (payload.get("version") or {}).get("name", ""),
                "motd": motd.strip(),
                "latency_ms": latency_ms,
                "favicon": payload.get("favicon", ""),
            }
    except Exception:
        return {"online": False, "players_online": 0, "players_max": 0, "motd": "", "latency_ms": 0}


# ---- Screenshots, Resource Packs, Shaders ----

def list_screenshots(mc_dir: Path, limit=120) -> list[dict[str, Any]]:
    ss_dir = mc_dir / "screenshots"
    if not ss_dir.exists():
        return []
    files = [
        f
        for f in ss_dir.iterdir()
        if f.is_file() and f.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}
    ]
    files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return [
        {
            "filename": f.name,
            "path": str(f),
            "url": f"{f.as_uri()}?v={int(f.stat().st_mtime)}",
            "size_bytes": f.stat().st_size,
            "created_at": int(f.stat().st_mtime),
        }
        for f in files[:limit]
    ]


def _extract_pack_icon(entry: Path) -> str:
    try:
        if entry.is_dir():
            p = entry / "pack.png"
            if p.exists():
                return "data:image/png;base64," + base64.b64encode(p.read_bytes()).decode("ascii")
        elif entry.is_file() and (entry.name.endswith(".zip") or entry.name.endswith(".zip.disabled")):
            with zipfile.ZipFile(entry, "r") as zf:
                if "pack.png" in zf.namelist():
                    return "data:image/png;base64," + base64.b64encode(zf.read("pack.png")).decode("ascii")
    except Exception:
        pass
    return ""


def _read_options_resourcepacks(mc_dir: Path) -> list[str]:
    opt = mc_dir / "options.txt"
    if not opt.is_file():
        return []
    try:
        for line in opt.read_text(encoding="utf-8", errors="ignore").splitlines():
            if line.startswith("resourcePacks:"):
                raw = line.split(":", 1)[1].strip()
                arr = json.loads(raw)
                if isinstance(arr, list):
                    return [str(x) for x in arr]
    except Exception:
        pass
    return []


def _write_options_resourcepacks(mc_dir: Path, packs_arr: list[str]) -> None:
    opt = mc_dir / "options.txt"
    serialized = "resourcePacks:" + json.dumps(packs_arr, separators=(",", ":"), ensure_ascii=False)
    lines: list[str] = []
    if opt.is_file():
        lines = opt.read_text(encoding="utf-8", errors="ignore").splitlines()
    replaced = False
    for idx, ln in enumerate(lines):
        if ln.startswith("resourcePacks:"):
            lines[idx] = serialized
            replaced = True
            break
    if not replaced:
        lines.append(serialized)
    opt.write_text("\n".join(lines) + "\n", encoding="utf-8")


def list_packs(mc_dir: Path, kind: str) -> list[dict[str, Any]]:
    """List resourcepacks or shaderpacks with enable/disable status, icon, and priority order."""
    folder = "resourcepacks" if kind == "resourcepack" else "shaderpacks"
    pack_dir = mc_dir / folder
    pack_dir.mkdir(parents=True, exist_ok=True)
    items: list[dict[str, Any]] = []

    active_order: dict[str, int] = {}
    if kind == "resourcepack":
        # In Minecraft options.txt, later items in resourcePacks:[...] have higher priority
        raw_rp = [p for p in _read_options_resourcepacks(mc_dir) if p.startswith("file/")]
        for rank, entry in enumerate(reversed(raw_rp)):
            active_order[entry[5:]] = rank

    for entry in sorted(pack_dir.iterdir(), key=lambda p: p.name.lower()):
        name = entry.name
        if name.startswith("."):
            continue
        enabled = not name.endswith(".disabled")
        clean_name = name[: -len(".disabled")] if not enabled else name
        items.append(
            {
                "filename": name,
                "name": clean_name.replace(".zip", ""),
                "enabled": enabled,
                "is_dir": entry.is_dir(),
                "icon_url": _extract_pack_icon(entry) if kind == "resourcepack" else "",
                "size_bytes": entry.stat().st_size if entry.is_file() else 0,
                "priority": active_order.get(clean_name, 9999) if enabled else 99999,
            }
        )

    if kind == "resourcepack":
        items.sort(key=lambda x: (0 if x["enabled"] else 1, x["priority"], x["name"].lower()))
    return items


def _sync_resourcepack_options_toggle(mc_dir: Path, base_filename: str, enabled: bool) -> None:
    opt = mc_dir / "options.txt"
    if not opt.is_file():
        return
    arr = _read_options_resourcepacks(mc_dir)
    if not arr:
        arr = ["vanilla"]
    token = f"file/{base_filename}"
    if enabled:
        if token not in arr:
            arr.append(token)
    else:
        arr = [x for x in arr if x != token]
    _write_options_resourcepacks(mc_dir, arr)


def move_resourcepack_priority(mc_dir: Path, filename: str, direction: int) -> list[dict[str, Any]]:
    """Move an enabled resourcepack up (-1, higher priority) or down (+1, lower priority) in options.txt."""
    base = filename[: -len(".disabled")] if filename.endswith(".disabled") else filename
    items = list_packs(mc_dir, "resourcepack")
    enabled_bases = [it["filename"] for it in items if it["enabled"]]
    if base not in enabled_bases:
        return items

    idx = enabled_bases.index(base)
    new_idx = max(0, min(len(enabled_bases) - 1, idx + (-1 if direction < 0 else 1)))
    if new_idx != idx:
        enabled_bases[idx], enabled_bases[new_idx] = enabled_bases[new_idx], enabled_bases[idx]

    existing = _read_options_resourcepacks(mc_dir)
    builtins = [x for x in existing if not x.startswith("file/")] or ["vanilla"]
    if "vanilla" not in builtins:
        builtins.insert(0, "vanilla")
    # Highest UI rank goes LAST in Minecraft options.txt resourcePacks array
    new_arr = builtins + [f"file/{b}" for b in reversed(enabled_bases)]
    _write_options_resourcepacks(mc_dir, new_arr)
    return list_packs(mc_dir, "resourcepack")


def toggle_pack(mc_dir: Path, kind: str, filename: str) -> list[dict[str, Any]]:
    folder = "resourcepacks" if kind == "resourcepack" else "shaderpacks"
    pack_dir = mc_dir / folder
    src = pack_dir / filename
    if not src.exists():
        raise ValueError("Файл пака не найден.")
    will_enable = filename.endswith(".disabled")
    base = filename[: -len(".disabled")] if will_enable else filename
    dst = pack_dir / (base if will_enable else f"{filename}.disabled")
    if dst.exists():
        dst.unlink()
    src.rename(dst)
    if kind == "resourcepack":
        _sync_resourcepack_options_toggle(mc_dir, base, will_enable)
    return list_packs(mc_dir, kind)


def delete_pack(mc_dir: Path, kind: str, filename: str) -> list[dict[str, Any]]:
    import shutil
    folder = "resourcepacks" if kind == "resourcepack" else "shaderpacks"
    base = filename[: -len(".disabled")] if filename.endswith(".disabled") else filename
    target = mc_dir / folder / filename
    if target.is_dir():
        shutil.rmtree(target)
    elif target.is_file():
        target.unlink()
    if kind == "resourcepack":
        _sync_resourcepack_options_toggle(mc_dir, base, False)
    return list_packs(mc_dir, kind)
