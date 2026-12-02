"""Instance management, Prism Launcher importer, and .mrpack support."""

from __future__ import annotations

import configparser
import json
import os
import re
import shutil
import time
import uuid
import zipfile
from pathlib import Path
from typing import Any, Callable

import minecraft_launcher_lib as mll
from PIL import Image

from .config import INSTANCES_DIR, SHARED_MC_DIR, ensure_dirs, load_json, save_json

INSTANCE_META_FILE = ".nova_instance.json"
MODS_META_FILE = ".nova_mods.json"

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


class InstanceManager:
    """Manages isolated Minecraft instances inside data/instances."""

    def __init__(self) -> None:
        ensure_dirs()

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
        loader: str = "vanilla",
        loader_version: str = "",
        cover: str = "emerald",
        icon: str = "prism",
        ram_mb: int | None = None,
        notes: str = "",
    ) -> dict[str, Any]:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Введите название сборки.")

        inst_id = _unique_dir_name(clean_name)
        inst_dir = INSTANCES_DIR / inst_id
        mc_dir = inst_dir / ".minecraft"
        for sub in ("mods", "resourcepacks", "shaderpacks", "config", "saves"):
            (mc_dir / sub).mkdir(parents=True, exist_ok=True)

        # Link or keep shared assets/libraries cleanly handled at launch/install time via SHARED_MC_DIR
        meta = {
            "id": inst_id,
            "name": clean_name,
            "mc_version": mc_version.strip(),
            "loader": loader.lower().strip() or "vanilla",
            "loader_version": loader_version.strip(),
            "installed_version_id": "",
            "cover": cover if cover in COVER_PRESETS else "emerald",
            "icon": icon or "cube",
            "ram_mb": ram_mb,
            "jvm_args": "",
            "java_path": "",
            "auto_update_mods": True,
            "notes": notes,
            "play_seconds": 0,
            "last_played": 0,
            "created_at": int(time.time()),
        }
        save_json(inst_dir / INSTANCE_META_FILE, meta)
        save_json(inst_dir / MODS_META_FILE, {"mods": {}})
        return self._read_meta(inst_dir)

    def update_instance(self, instance_id: str, updates: dict[str, Any]) -> dict[str, Any]:
        inst_dir = self._instance_path(instance_id)
        meta = load_json(inst_dir / INSTANCE_META_FILE, {})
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
            "auto_update_mods",
            "notes",
            "play_seconds",
            "last_played",
        }
        for key, value in updates.items():
            if key in allowed_keys:
                meta[key] = value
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
        data = load_json(inst_dir / MODS_META_FILE, {"mods": {}})
        if not isinstance(data, dict) or "mods" not in data:
            return {"mods": {}}
        return data

    def _save_mods_db(self, inst_dir: Path, data: dict[str, Any]) -> None:
        save_json(inst_dir / MODS_META_FILE, data)

    def record_installed_mod(self, instance_id: str, filename: str, record: dict[str, Any]) -> None:
        inst_dir = self._instance_path(instance_id)
        db = self._load_mods_db(inst_dir)
        db["mods"][filename] = record
        self._save_mods_db(inst_dir, db)

    def list_installed_mods(self, instance_id: str) -> list[dict[str, Any]]:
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
            stat = file.stat()
            results.append(
                {
                    "filename": name,
                    "base_filename": base_name,
                    "enabled": enabled,
                    "size_bytes": stat.st_size,
                    "modified_at": int(stat.st_mtime),
                    "source": meta.get("source", "local"),
                    "project_id": meta.get("project_id", ""),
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

    # ---- .mrpack & Prism Launcher Importer ----

    def import_mrpack(
        self,
        mrpack_path: str,
        custom_name: str | None = None,
        progress_cb: Callable[[str, int, int], None] | None = None,
    ) -> dict[str, Any]:
        """Install a Modrinth .mrpack file into a brand new instance."""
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

        # Prepare shared assets/libraries symlinks or install directly to shared+instance
        # Use minecraft_launcher_lib.mrpack.install_mrpack into mc_dir
        state = {"max": 100}

        def set_status(text: str) -> None:
            if progress_cb:
                progress_cb(text, 0, state["max"])

        def set_progress(val: int) -> None:
            if progress_cb:
                progress_cb("", val, state["max"])

        def set_max(val: int) -> None:
            state["max"] = max(1, val)

        mll.mrpack.install_mrpack(
            str(pack),
            str(mc_dir),
            callback={"setStatus": set_status, "setProgress": set_progress, "setMax": set_max},
        )
        launch_ver = mll.mrpack.get_mrpack_launch_version(str(pack))
        self.update_instance(instance["id"], {"installed_version_id": launch_ver})
        return self.get_instance(instance["id"])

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
