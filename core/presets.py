"""Smart Modpack Presets and automatic (MC version + Mod Loader + Mod version) resolver."""

from __future__ import annotations

import concurrent.futures
import re
import time
import uuid
from pathlib import Path
from typing import Any, Callable

import requests

from .config import DATA_DIR, ensure_dirs, load_json, save_json
from .instances import InstanceManager
from .launcher import GameLauncher
from .mod_sources import MODRINTH_API, ModRepository, _mod_identity_keys, _mr_headers, _norm_key

PRESETS_PATH = DATA_DIR / "presets.json"
SUPPORTED_LOADERS = ("fabric", "neoforge", "forge", "quilt")
LOADER_PRIORITY = {"fabric": 4, "neoforge": 3, "forge": 2, "quilt": 1}
RELEASE_VER_RE = re.compile(r"^\d+\.\d+(?:\.\d+)?$")


def _version_tuple(ver: str) -> tuple[int, ...]:
    try:
        return tuple(int(p) for p in ver.split("."))
    except Exception:
        return (0,)


DEFAULT_PRESETS: list[dict[str, Any]] = [
    {
        "id": "fps-shaders",
        "name": "FPS & Шейдеры",
        "description": "Максимальная производительность + поддержка шейдеров и меню модов",
        "cover": "cyan",
        "icon": "sparkles",
        "created_at": 1700000001,
        "mods": [
            {
                "source": "modrinth",
                "project_id": "AANobbMI",
                "title": "Sodium",
                "author": "jellysquid3",
                "icon_url": "https://cdn.modrinth.com/data/AANobbMI/295862f4724dc3f78df3447ad6072b2dcd3ef0c9_96.webp",
            },
            {
                "source": "modrinth",
                "project_id": "YL57xq9U",
                "title": "Iris Shaders",
                "author": "coderbot",
                "icon_url": "https://cdn.modrinth.com/data/YL57xq9U/dc2330992f0e93a830b624f500d399c4c2f74b68_96.webp",
            },
            {
                "source": "modrinth",
                "project_id": "gvQqBUqZ",
                "title": "Lithium",
                "author": "jellysquid3",
                "icon_url": "https://cdn.modrinth.com/data/gvQqBUqZ/icon.png",
            },
            {
                "source": "modrinth",
                "project_id": "uXXizFIs",
                "title": "FerriteCore",
                "author": "malte0811",
                "icon_url": "https://cdn.modrinth.com/data/uXXizFIs/icon.png",
            },
            {
                "source": "modrinth",
                "project_id": "mOgUt4GM",
                "title": "Mod Menu",
                "author": "Prospector",
                "icon_url": "https://cdn.modrinth.com/data/mOgUt4GM/icon.png",
            },
        ],
    },
    {
        "id": "vanilla-plus-qol",
        "name": "Vanilla+ Удобство",
        "description": "Рецепты, подсказки блоков, сытость и карта без изменения баланса",
        "cover": "emerald",
        "icon": "compass",
        "created_at": 1700000002,
        "mods": [
            {
                "source": "modrinth",
                "project_id": "u6dRKJwZ",
                "title": "Just Enough Items (JEI)",
                "author": "mezz",
                "icon_url": "https://cdn.modrinth.com/data/u6dRKJwZ/icon.png",
            },
            {
                "source": "modrinth",
                "project_id": "nvQzSEkH",
                "title": "Jade",
                "author": "Snownee",
                "icon_url": "https://cdn.modrinth.com/data/nvQzSEkH/icon.png",
            },
            {
                "source": "modrinth",
                "project_id": "EsAfCjCV",
                "title": "AppleSkin",
                "author": "squeek502",
                "icon_url": "https://cdn.modrinth.com/data/EsAfCjCV/icon.png",
            },
            {
                "source": "modrinth",
                "project_id": "aC3cM3Vq",
                "title": "Mouse Tweaks",
                "author": "YaLTeR",
                "icon_url": "https://cdn.modrinth.com/data/aC3cM3Vq/icon.png",
            },
        ],
    },
]


class PresetManager:
    """Manages reusable modpack presets and smart version/loader auto-resolution."""

    def __init__(
        self,
        instance_mgr: InstanceManager,
        mod_repo: ModRepository,
        launcher: GameLauncher,
    ) -> None:
        self.instance_mgr = instance_mgr
        self.mod_repo = mod_repo
        self.launcher = launcher
        ensure_dirs()
        self._ensure_defaults()

    def _ensure_defaults(self) -> None:
        if not PRESETS_PATH.exists():
            save_json(PRESETS_PATH, {"presets": DEFAULT_PRESETS})

    def _load(self) -> list[dict[str, Any]]:
        self._ensure_defaults()
        raw = load_json(PRESETS_PATH, {"presets": []})
        return raw.get("presets", []) if isinstance(raw, dict) else []

    def _save(self, presets: list[dict[str, Any]]) -> None:
        save_json(PRESETS_PATH, {"presets": presets})

    def list_presets(self) -> list[dict[str, Any]]:
        return self._load()

    def get_preset(self, preset_id: str) -> dict[str, Any]:
        for p in self._load():
            if p["id"] == preset_id:
                return p
        raise ValueError(f"Пресет '{preset_id}' не найден.")

    def create_preset(
        self,
        name: str,
        description: str = "",
        cover: str = "violet",
        icon: str = "prism",
    ) -> dict[str, Any]:
        clean = name.strip()
        if not clean:
            raise ValueError("Введите название пресета.")
        presets = self._load()
        preset = {
            "id": f"preset-{uuid.uuid4().hex[:8]}",
            "name": clean,
            "description": description.strip(),
            "cover": cover or "violet",
            "icon": icon or "prism",
            "created_at": int(time.time()),
            "mods": [],
        }
        presets.insert(0, preset)
        self._save(presets)
        return preset

    def update_preset(self, preset_id: str, updates: dict[str, Any]) -> dict[str, Any]:
        presets = self._load()
        for p in presets:
            if p["id"] == preset_id:
                for key in ("name", "description", "cover", "icon"):
                    if key in updates:
                        p[key] = updates[key]
                self._save(presets)
                return p
        raise ValueError("Пресет не найден.")

    def delete_preset(self, preset_id: str) -> list[dict[str, Any]]:
        presets = [p for p in self._load() if p["id"] != preset_id]
        self._save(presets)
        return presets

    def add_mod(self, preset_id: str, mod_item: dict[str, Any]) -> dict[str, Any]:
        presets = self._load()
        for p in presets:
            if p["id"] == preset_id:
                src = mod_item["source"]
                pid = str(mod_item["project_id"])
                if any(m["source"] == src and str(m["project_id"]) == pid for m in p["mods"]):
                    return p
                p["mods"].append(
                    {
                        "source": src,
                        "project_id": pid,
                        "slug": mod_item.get("slug", ""),
                        "project_url": mod_item.get("project_url", ""),
                        "title": mod_item.get("title", pid),
                        "author": mod_item.get("author", ""),
                        "icon_url": mod_item.get("icon_url", ""),
                    }
                )
                self._save(presets)
                return p
        raise ValueError("Пресет не найден.")

    def remove_mod(self, preset_id: str, source: str, project_id: str) -> dict[str, Any]:
        presets = self._load()
        for p in presets:
            if p["id"] == preset_id:
                p["mods"] = [
                    m for m in p["mods"] if not (m["source"] == source and str(m["project_id"]) == str(project_id))
                ]
                self._save(presets)
                return p
        raise ValueError("Пресет не найден.")

    def save_instance_as_preset(self, instance_id: str, name: str = "", description: str = "") -> dict[str, Any]:
        inst = self.instance_mgr.get_instance(instance_id)
        installed = self.instance_mgr.list_installed_mods(instance_id)
        tracked = [m for m in installed if m.get("source") in ("modrinth", "curseforge") and m.get("project_id")]
        if not tracked:
            raise ValueError("В сборке нет отслеживаемых модов с Modrinth или CurseForge.")

        preset = self.create_preset(
            name=name or f"Пресет: {inst['name']}",
            description=description or f"Создан из сборки {inst['name']}",
            cover=inst.get("cover", "emerald"),
            icon=inst.get("icon", "prism") if inst.get("icon") != "custom" else "prism",
        )
        presets = self._load()
        for p in presets:
            if p["id"] == preset["id"]:
                seen: set[tuple[str, str]] = set()
                for m in tracked:
                    key = (m["source"], str(m["project_id"]))
                    if key in seen:
                        continue
                    seen.add(key)
                    p["mods"].append(
                        {
                            "source": m["source"],
                            "project_id": str(m["project_id"]),
                            "title": m.get("project_name", m["filename"]),
                            "author": m.get("author", ""),
                            "icon_url": m.get("icon_url", ""),
                        }
                    )
                self._save(presets)
                return p
        return preset

    # ---- Smart Compatibility Auto-Resolver ----

    def _fetch_mod_compat_matrix(self, mod: dict[str, Any]) -> dict[tuple[str, str], dict[str, str]]:
        """Return {(mc_version, loader): {version_id, version_number}} for a single mod."""
        matrix: dict[tuple[str, str], dict[str, str]] = {}
        source = mod["source"]
        pid = str(mod["project_id"])

        if source == "modrinth":
            resp = self.mod_repo._get_session().get(
                f"{MODRINTH_API}/project/{pid}/version",
                headers=_mr_headers(),
                timeout=15,
            )
            resp.raise_for_status()
            for v in resp.json():
                loaders = [l.lower() for l in v.get("loaders", []) if l.lower() in SUPPORTED_LOADERS]
                gvs = [gv for gv in v.get("game_versions", []) if RELEASE_VER_RE.match(gv)]
                for gv in gvs:
                    for ld in loaders:
                        pair = (gv, ld)
                        if pair not in matrix:
                            matrix[pair] = {
                                "version_id": v["id"],
                                "version_number": v.get("version_number", v["id"]),
                            }
            return matrix

        # CurseForge
        files = self.mod_repo._cf_get(f"/mods/{pid}/files", params={"pageSize": 50}, req_timeout=12).get("data", [])
        for f in files:
            tags = f.get("gameVersions", [])
            loaders = [t.lower() for t in tags if t.lower() in SUPPORTED_LOADERS]
            gvs = [t for t in tags if RELEASE_VER_RE.match(t)]
            for gv in gvs:
                for ld in loaders:
                    pair = (gv, ld)
                    if pair not in matrix:
                        matrix[pair] = {
                            "version_id": str(f["id"]),
                            "version_number": f.get("displayName") or f.get("fileName", str(f["id"])),
                        }
        return matrix

    def resolve_preset(
        self,
        preset_id: str,
        preferred_mc: str = "",
        preferred_loader: str = "",
    ) -> dict[str, Any]:
        """Analyze all mods in a preset and automatically find the best (MC version + Mod Loader)."""
        preset = self.get_preset(preset_id)
        mods = preset.get("mods", [])
        if not mods:
            raise ValueError("Пресет пуст — добавьте хотя бы один мод.")

        per_mod_matrices: list[dict[tuple[str, str], dict[str, str]]] = [{} for _ in mods]
        fetch_errors: list[str] = []

        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            futures = {pool.submit(self._fetch_mod_compat_matrix, m): idx for idx, m in enumerate(mods)}
            for fut, idx in futures.items():
                try:
                    per_mod_matrices[idx] = fut.result()
                except Exception as exc:
                    fetch_errors.append(f"{mods[idx]['title']}: {exc}")

        all_pairs: set[tuple[str, str]] = set()
        for mat in per_mod_matrices:
            all_pairs.update(mat.keys())

        if preferred_mc:
            all_pairs = {p for p in all_pairs if p[0] == preferred_mc}
        if preferred_loader and preferred_loader != "vanilla":
            all_pairs = {p for p in all_pairs if p[1] == preferred_loader.lower()}

        if not all_pairs:
            raise RuntimeError("Не удалось найти совместимые версии Minecraft и модлоадера для выбранных модов.")

        # Score candidate pairs
        scored: list[tuple[tuple[int, tuple[int, ...], int], tuple[str, str], int]] = []
        for pair in all_pairs:
            gv, ld = pair
            matches = sum(1 for mat in per_mod_matrices if pair in mat)
            score = (matches, _version_tuple(gv), LOADER_PRIORITY.get(ld, 0))
            scored.append((score, pair, matches))

        scored.sort(key=lambda item: item[0], reverse=True)

        # Pick top candidates and verify loader actually has an installer for that MC version
        candidates: list[dict[str, Any]] = []
        for _, (gv, ld), matches in scored[:18]:
            loader_vers = self.launcher.get_loader_versions(ld, gv)
            if not loader_vers:
                continue
            mod_statuses = []
            for idx, m in enumerate(mods):
                hit = per_mod_matrices[idx].get((gv, ld))
                mod_statuses.append(
                    {
                        "source": m["source"],
                        "project_id": m["project_id"],
                        "slug": m.get("slug", ""),
                        "title": m["title"],
                        "author": m.get("author", ""),
                        "icon_url": m.get("icon_url", ""),
                        "compatible": hit is not None,
                        "version_id": hit["version_id"] if hit else "",
                        "version_number": hit["version_number"] if hit else "Нет версии",
                    }
                )
            candidates.append(
                {
                    "mc_version": gv,
                    "loader": ld,
                    "loader_version": loader_vers[0],
                    "matched_count": matches,
                    "total_count": len(mods),
                    "mods": mod_statuses,
                }
            )
            if len(candidates) >= 6:
                break

        if not candidates:
            # Fallback if loader metadata lookup failed transiently
            _, (gv, ld), matches = scored[0]
            mod_statuses = [
                {
                    "source": m["source"],
                    "project_id": m["project_id"],
                    "slug": m.get("slug", ""),
                    "title": m["title"],
                    "author": m.get("author", ""),
                    "icon_url": m.get("icon_url", ""),
                    "compatible": (gv, ld) in per_mod_matrices[idx],
                    "version_id": per_mod_matrices[idx].get((gv, ld), {}).get("version_id", ""),
                    "version_number": per_mod_matrices[idx].get((gv, ld), {}).get("version_number", "Нет версии"),
                }
                for idx, m in enumerate(mods)
            ]
            candidates.append(
                {
                    "mc_version": gv,
                    "loader": ld,
                    "loader_version": "",
                    "matched_count": matches,
                    "total_count": len(mods),
                    "mods": mod_statuses,
                }
            )

        return {
            "preset": preset,
            "best": candidates[0],
            "alternatives": candidates[1:],
            "errors": fetch_errors,
        }

    def deploy_preset(
        self,
        preset_id: str,
        instance_name: str = "",
        target_instance_id: str = "",
        mc_version: str = "",
        loader: str = "",
        loader_version: str = "",
        cover: str = "",
        icon: str = "",
        progress_cb: Callable[[str, int, int], None] | None = None,
        cancel_event: Any = None,
    ) -> dict[str, Any]:
        """Create (or reuse) an instance with the resolved loader/MC version and install all mods + dependencies."""
        if cancel_event is not None and cancel_event.is_set():
            raise InterruptedError("Установка пресета прервана.")
        preset = self.get_preset(preset_id)

        if target_instance_id:
            inst = self.instance_mgr.get_instance(target_instance_id)
            resolved = self.resolve_preset(
                preset_id,
                preferred_mc=inst["mc_version"],
                preferred_loader="" if inst["loader"] == "vanilla" else inst["loader"],
            )
            chosen = resolved["best"]
            if inst["loader"] == "vanilla":
                inst = self.instance_mgr.update_instance(
                    inst["id"],
                    {"loader": chosen["loader"], "loader_version": chosen["loader_version"]},
                )
        else:
            if not mc_version or not loader:
                resolved = self.resolve_preset(preset_id, preferred_mc=mc_version, preferred_loader=loader)
                chosen = resolved["best"]
                mc_version = chosen["mc_version"]
                loader = chosen["loader"]
                loader_version = chosen["loader_version"]
            else:
                if not loader_version and loader != "vanilla":
                    vers = self.launcher.get_loader_versions(loader, mc_version)
                    loader_version = vers[0] if vers else ""
                resolved = self.resolve_preset(preset_id, preferred_mc=mc_version, preferred_loader=loader)
                chosen = resolved["best"]

            inst = self.instance_mgr.create_instance(
                name=(instance_name or preset["name"]).strip(),
                mc_version=mc_version,
                loader=loader,
                loader_version=loader_version,
                cover=cover or preset.get("cover", "violet"),
                icon=icon or preset.get("icon", "prism"),
                notes=preset.get("description", ""),
            )

        compat_mods = [m for m in chosen["mods"] if m["compatible"]]
        skipped = [m["title"] for m in chosen["mods"] if not m["compatible"]]
        already_installed: list[str] = []
        installed: list[str] = []

        mods_to_install = compat_mods
        if target_instance_id and compat_mods:
            try:
                existing_mods = self.mod_repo.enrich_instance_mods(inst["id"])
            except Exception:
                existing_mods = self.instance_mgr.list_installed_mods(inst["id"])

            existing_ids: set[str] = set()
            existing_keys: set[str] = set()
            for ex in existing_mods:
                pid = str(ex.get("project_id") or "").strip()
                if pid:
                    existing_ids.add(pid)
                existing_keys.update(
                    _mod_identity_keys(
                        ex.get("project_name", ""),
                        ex.get("slug", ""),
                        ex.get("author", ""),
                    )
                )
                base_stem = re.sub(r"\.jar(?:\.disabled)?$", "", ex.get("base_filename") or ex.get("filename") or "", flags=re.IGNORECASE)
                stem_no_ver = re.sub(r"[-+_][vV]?\d.*$", "", base_stem).strip("-_ ")
                if stem_no_ver:
                    nk = _norm_key(stem_no_ver)
                    if len(nk) >= 3:
                        existing_keys.add(f"n:{nk}")
                        existing_keys.add(f"s:{nk}")

            filtered: list[dict[str, Any]] = []
            for mod_entry in compat_mods:
                mpid = str(mod_entry.get("project_id") or "").strip()
                mkeys = set(
                    _mod_identity_keys(
                        mod_entry.get("title", ""),
                        mod_entry.get("slug", ""),
                        mod_entry.get("author", ""),
                    )
                )
                if (mpid and mpid in existing_ids) or (mkeys & existing_keys):
                    already_installed.append(mod_entry["title"])
                else:
                    filtered.append(mod_entry)
            mods_to_install = filtered

        total = max(1, len(mods_to_install))

        if mods_to_install:
            if progress_cb:
                progress_cb(f"[0/{total}] Установка модов ({len(mods_to_install)})...", 0, total)

            def _install_preset_mod(mod_entry: dict[str, Any]) -> tuple[str | None, str | None]:
                if cancel_event is not None and cancel_event.is_set():
                    raise InterruptedError("Установка пресета прервана.")
                try:
                    res = self.mod_repo.install_content(
                        instance_id=inst["id"],
                        source=mod_entry["source"],
                        project_id=mod_entry["project_id"],
                        version_id=mod_entry["version_id"] or None,
                        project_type="mod",
                        install_deps=True,
                        cancel_event=cancel_event,
                    )
                    return res.get("installed"), None
                except InterruptedError:
                    raise
                except Exception:
                    return None, mod_entry["title"]

            done_cnt = 0
            with concurrent.futures.ThreadPoolExecutor(max_workers=min(6, len(mods_to_install))) as pool:
                futures = [pool.submit(_install_preset_mod, m) for m in mods_to_install]
                for fut in concurrent.futures.as_completed(futures):
                    inst_name, failed_title = fut.result()
                    done_cnt += 1
                    if inst_name:
                        installed.append(inst_name)
                    if failed_title:
                        skipped.append(failed_title)
                    if progress_cb:
                        progress_cb(
                            f"[{done_cnt}/{total}] Установка {inst_name or failed_title or 'мода'}...",
                            done_cnt,
                            total,
                        )

        if progress_cb:
            progress_cb("Готово!", total, total)

        return {
            "instance": self.instance_mgr.get_instance(inst["id"]),
            "installed": installed,
            "already_installed": already_installed,
            "skipped": skipped,
        }
