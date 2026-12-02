"""Unified Modrinth + CurseForge search, installation, dependency resolution, and auto-updater."""

from __future__ import annotations

import concurrent.futures
import hashlib
import json
import re
import time
from pathlib import Path
from typing import Any, Callable

import requests

from .config import load_settings
from .instances import InstanceManager

MODRINTH_API = "https://api.modrinth.com/v2"
CURSE_TOOLS_API = "https://api.curse.tools/v1/cf"
CURSEFORGE_OFFICIAL_API = "https://api.curseforge.com/v1"

USER_AGENT = "NovaPrismLauncher/1.0 (https://github.com/novaprism)"
TIMEOUT = 20

CF_CLASS_MAP = {
    "mod": 6,
    "modpack": 4471,
    "resourcepack": 12,
    "shader": 6552,
}

CF_LOADER_MAP = {
    "forge": 1,
    "fabric": 4,
    "quilt": 5,
    "neoforge": 6,
}

MODRINTH_CATEGORIES = [
    {"id": "", "label": "Все категории"},
    {"id": "optimization", "label": "Оптимизация"},
    {"id": "technology", "label": "Технологии"},
    {"id": "magic", "label": "Магия"},
    {"id": "adventure", "label": "Приключения"},
    {"id": "worldgen", "label": "Генерация мира"},
    {"id": "mobs", "label": "Мобы"},
    {"id": "equipment", "label": "Снаряжение"},
    {"id": "storage", "label": "Хранение"},
    {"id": "utility", "label": "Утилиты"},
    {"id": "decoration", "label": "Декор"},
    {"id": "library", "label": "Библиотеки"},
]

CF_CATEGORY_MAP = {
    "optimization": 423,
    "technology": 412,
    "magic": 419,
    "adventure": 422,
    "worldgen": 406,
    "mobs": 411,
    "equipment": 434,
    "storage": 420,
    "utility": 5191,
    "decoration": 424,
    "library": 421,
}


def sha1_file(path: Path) -> str:
    h = hashlib.sha1()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _cf_base_and_headers() -> tuple[str, dict[str, str]]:
    settings = load_settings()
    api_key = (settings.get("curseforge_api_key") or "").strip()
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if api_key:
        headers["x-api-key"] = api_key
        return CURSEFORGE_OFFICIAL_API, headers
    return CURSE_TOOLS_API, headers


def _mr_headers() -> dict[str, str]:
    return {"User-Agent": USER_AGENT, "Accept": "application/json"}


def _norm_key(text: str) -> str:
    stripped = re.sub(r"\s*[\(\[].*?[\)\]]\s*", " ", text or "")
    return re.sub(r"[^a-z0-9а-яё]", "", stripped.lower())


def _merge_search_hits(mr_hits: list[dict[str, Any]], cf_hits: list[dict[str, Any]], sort: str) -> list[dict[str, Any]]:
    """Combine Modrinth and CurseForge hits into deduplicated multi-source mod cards."""
    merged: list[dict[str, Any]] = []
    key_to_idx: dict[str, int] = {}

    def add_hit(hit: dict[str, Any]) -> None:
        src = hit["source"]
        slug_k = re.sub(r"[^a-z0-9]", "", (hit.get("slug") or "").lower())
        title_k = _norm_key(hit.get("title") or "")
        raw_title_k = re.sub(r"[^a-z0-9а-яё]", "", (hit.get("title") or "").lower())

        match_idx = None
        for k in (f"t:{raw_title_k}", f"n:{title_k}", f"s:{slug_k}"):
            if len(k) > 4 and k in key_to_idx:
                cand_idx = key_to_idx[k]
                if src not in merged[cand_idx]["sources"]:
                    match_idx = cand_idx
                    break

        src_entry = {
            "id": str(hit["id"]),
            "slug": hit.get("slug", ""),
            "downloads": int(hit.get("downloads", 0)),
            "url": hit.get("url", ""),
        }

        if match_idx is not None:
            card = merged[match_idx]
            card["sources"][src] = src_entry
            card["available_sources"] = [s for s in ("modrinth", "curseforge") if s in card["sources"]]
            card["downloads"] = sum(v["downloads"] for v in card["sources"].values())
            if not card.get("icon_url") and hit.get("icon_url"):
                card["icon_url"] = hit["icon_url"]
            if len(hit.get("description", "")) > len(card.get("description", "")) and src == "modrinth":
                card["description"] = hit["description"]
            if hit.get("updated", "") > card.get("updated", ""):
                card["updated"] = hit["updated"]
            return

        card = dict(hit)
        card["sources"] = {src: src_entry}
        card["available_sources"] = [src]
        idx = len(merged)
        merged.append(card)
        for k in (f"t:{raw_title_k}", f"n:{title_k}", f"s:{slug_k}"):
            if len(k) > 4 and k not in key_to_idx:
                key_to_idx[k] = idx

    for h in mr_hits:
        add_hit(h)
    for h in cf_hits:
        add_hit(h)

    if sort == "downloads":
        merged.sort(key=lambda x: x.get("downloads", 0), reverse=True)
    elif sort == "updated":
        merged.sort(key=lambda x: x.get("updated", ""), reverse=True)
    return merged


class ModRepository:
    """Handles searching, installing, and auto-updating mods from Modrinth and CurseForge."""

    def __init__(self, instance_mgr: InstanceManager) -> None:
        self.instance_mgr = instance_mgr
        self._session = requests.Session()
        self._search_cache: dict[tuple[Any, ...], tuple[float, dict[str, Any]]] = {}

    def _cf_get(self, path: str, params: dict[str, Any] | None = None, req_timeout: int = 10) -> dict[str, Any]:
        base, headers = _cf_base_and_headers()
        url = f"{base}{path}"
        try:
            resp = self._session.get(url, params=params, headers=headers, timeout=req_timeout)
            if resp.status_code == 403:
                raise RuntimeError(
                    "CurseForge шлюз временно вернул 403. Показаны результаты Modrinth — для прямого доступа добавьте CurseForge API Key в Настройках."
                )
            if resp.status_code == 429:
                raise RuntimeError("CurseForge шлюз временно ограничил частоту запросов (429).")
            resp.raise_for_status()
            return resp.json()
        except requests.Timeout:
            raise RuntimeError("CurseForge шлюз не ответил вовремя (таймаут).")
        except RuntimeError:
            raise
        except requests.HTTPError as exc:
            code = exc.response.status_code if exc.response is not None else "?"
            raise RuntimeError(f"CurseForge вернул HTTP {code}.")
        except Exception as exc:
            raise RuntimeError(f"CurseForge недоступен ({exc}).")

    def get_categories(self) -> list[dict[str, str]]:
        return MODRINTH_CATEGORIES

    def search(
        self,
        query: str = "",
        source: str = "all",  # all | modrinth | curseforge
        project_type: str = "mod",  # mod | modpack | resourcepack | shader
        mc_version: str = "",
        loader: str = "",
        category: str = "",
        sort: str = "downloads",  # relevance | downloads | updated | newest
        offset: int = 0,
        limit: int = 20,
    ) -> dict[str, Any]:
        """Search Modrinth, CurseForge, or both in parallel with unified result cards."""
        cache_key = (query, source, project_type, mc_version, loader, category, sort, offset, limit)
        cached = self._search_cache.get(cache_key)
        if cached and time.time() - cached[0] < 30:
            return cached[1]

        results: list[dict[str, Any]] = []
        errors: list[str] = []
        total_hits = 0

        def run_mr() -> dict[str, Any]:
            return self._search_modrinth(
                query=query,
                project_type=project_type,
                mc_version=mc_version,
                loader=loader,
                category=category,
                sort=sort,
                offset=offset if source == "modrinth" else offset // 2,
                limit=limit if source == "modrinth" else max(10, limit // 2),
            )

        def run_cf() -> dict[str, Any]:
            return self._search_curseforge(
                query=query,
                project_type=project_type,
                mc_version=mc_version,
                loader=loader,
                category=category,
                sort=sort,
                offset=offset if source == "curseforge" else offset // 2,
                limit=limit if source == "curseforge" else max(10, limit // 2),
            )

        mr_hits: list[dict[str, Any]] = []
        cf_hits: list[dict[str, Any]] = []
        mr_total = 0
        cf_total = 0
        per_src_limit = limit if source != "all" else max(10, limit // 2)
        mr_offset = offset if source == "modrinth" else offset // 2
        cf_offset = offset if source == "curseforge" else offset // 2

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            fut_mr = pool.submit(run_mr) if source in ("all", "modrinth") else None
            fut_cf = pool.submit(run_cf) if source in ("all", "curseforge") else None

            if fut_mr is not None:
                try:
                    mr_res = fut_mr.result()
                    mr_hits = mr_res["hits"]
                    mr_total = int(mr_res["total"])
                    total_hits += mr_total
                except Exception as exc:
                    errors.append(f"Modrinth: {exc}")

            if fut_cf is not None:
                try:
                    cf_res = fut_cf.result()
                    cf_hits = cf_res["hits"]
                    cf_total = int(cf_res["total"])
                    total_hits += cf_total
                except Exception as exc:
                    errors.append(str(exc))

        results = _merge_search_hits(mr_hits, cf_hits, sort) if (mr_hits or cf_hits) else []
        has_more = (
            (len(mr_hits) >= per_src_limit and (mr_offset + len(mr_hits) < mr_total))
            or (len(cf_hits) >= per_src_limit and (cf_offset + len(cf_hits) < cf_total))
        )

        payload = {"items": results, "total": total_hits, "has_more": has_more, "errors": errors}
        if not errors:
            self._search_cache[cache_key] = (time.time(), payload)
        return payload

    def _search_modrinth(
        self,
        query: str,
        project_type: str,
        mc_version: str,
        loader: str,
        category: str,
        sort: str,
        offset: int,
        limit: int,
    ) -> dict[str, Any]:
        facets: list[list[str]] = [[f"project_type:{project_type}"]]
        if mc_version:
            facets.append([f"versions:{mc_version}"])
        if loader and loader != "vanilla" and project_type in ("mod", "modpack"):
            facets.append([f"categories:{loader.lower()}"])
        if category:
            facets.append([f"categories:{category}"])

        mr_sort = sort if sort in ("relevance", "downloads", "follows", "newest", "updated") else "downloads"
        params = {
            "query": query,
            "facets": json.dumps(facets),
            "index": mr_sort,
            "offset": offset,
            "limit": limit,
        }
        resp = requests.get(f"{MODRINTH_API}/search", params=params, headers=_mr_headers(), timeout=TIMEOUT)
        resp.raise_for_status()
        payload = resp.json()

        hits = []
        for item in payload.get("hits", []):
            hits.append(
                {
                    "source": "modrinth",
                    "id": item["project_id"],
                    "slug": item.get("slug", ""),
                    "title": item.get("title", ""),
                    "description": item.get("description", ""),
                    "author": item.get("author", ""),
                    "downloads": item.get("downloads", 0),
                    "follows": item.get("follows", 0),
                    "icon_url": item.get("icon_url") or "",
                    "categories": item.get("categories", []),
                    "versions": item.get("versions", []),
                    "project_type": item.get("project_type", project_type),
                    "updated": item.get("date_modified", ""),
                    "url": f"https://modrinth.com/{item.get('project_type', 'mod')}/{item.get('slug', item['project_id'])}",
                }
            )
        return {"hits": hits, "total": payload.get("total_hits", len(hits))}

    def _search_curseforge(
        self,
        query: str,
        project_type: str,
        mc_version: str,
        loader: str,
        category: str,
        sort: str,
        offset: int,
        limit: int,
    ) -> dict[str, Any]:
        sort_field_map = {"relevance": 1, "downloads": 6, "updated": 3, "newest": 11}
        params: dict[str, Any] = {
            "gameId": 432,
            "classId": CF_CLASS_MAP.get(project_type, 6),
            "sortField": sort_field_map.get(sort, 6),
            "sortOrder": "desc",
            "index": offset,
            "pageSize": min(50, limit),
        }
        if query:
            params["searchFilter"] = query
        if mc_version:
            params["gameVersion"] = mc_version
        if loader and loader.lower() in CF_LOADER_MAP and project_type in ("mod", "modpack"):
            params["modLoaderType"] = CF_LOADER_MAP[loader.lower()]
        if category and category in CF_CATEGORY_MAP:
            params["categoryId"] = CF_CATEGORY_MAP[category]

        payload = self._cf_get("/mods/search", params=params, req_timeout=8)

        hits = []
        for item in payload.get("data", []):
            logo = item.get("logo") or {}
            authors = item.get("authors") or []
            author_name = authors[0].get("name", "") if authors else ""
            cats = [c.get("name", "") for c in (item.get("categories") or [])]
            hits.append(
                {
                    "source": "curseforge",
                    "id": str(item["id"]),
                    "slug": item.get("slug", ""),
                    "title": item.get("name", ""),
                    "description": item.get("summary", ""),
                    "author": author_name,
                    "downloads": int(item.get("downloadCount", 0)),
                    "follows": int(item.get("thumbsUpCount", 0)),
                    "icon_url": logo.get("thumbnailUrl") or logo.get("url") or "",
                    "categories": cats,
                    "versions": [],
                    "project_type": project_type,
                    "updated": item.get("dateModified", ""),
                    "url": (item.get("links") or {}).get("websiteUrl", ""),
                }
            )
        pagination = payload.get("pagination") or {}
        return {"hits": hits, "total": pagination.get("totalCount", len(hits))}

    def get_project_details(
        self,
        source: str,
        project_id: str,
        mc_version: str = "",
        loader: str = "",
    ) -> dict[str, Any]:
        """Fetch full project info, screenshots, and compatible downloadable versions."""
        if source == "modrinth":
            p_resp = requests.get(f"{MODRINTH_API}/project/{project_id}", headers=_mr_headers(), timeout=TIMEOUT)
            p_resp.raise_for_status()
            proj = p_resp.json()

            v_params: dict[str, str] = {}
            if mc_version:
                v_params["game_versions"] = json.dumps([mc_version])
            if loader and loader != "vanilla" and proj.get("project_type") in ("mod", "modpack"):
                v_params["loaders"] = json.dumps([loader.lower()])

            v_resp = requests.get(
                f"{MODRINTH_API}/project/{project_id}/version",
                params=v_params,
                headers=_mr_headers(),
                timeout=TIMEOUT,
            )
            v_resp.raise_for_status()
            versions_raw = v_resp.json()

            versions = []
            for v in versions_raw[:40]:
                files = v.get("files", [])
                primary = next((f for f in files if f.get("primary")), files[0] if files else None)
                if not primary:
                    continue
                versions.append(
                    {
                        "id": v["id"],
                        "name": v.get("name", v.get("version_number", "")),
                        "version_number": v.get("version_number", ""),
                        "version_type": v.get("version_type", "release"),
                        "game_versions": v.get("game_versions", []),
                        "loaders": v.get("loaders", []),
                        "date_published": v.get("date_published", ""),
                        "downloads": v.get("downloads", 0),
                        "filename": primary["filename"],
                        "url": primary["url"],
                        "size": primary.get("size", 0),
                        "sha1": (primary.get("hashes") or {}).get("sha1", ""),
                        "dependencies": [
                            d["project_id"]
                            for d in v.get("dependencies", [])
                            if d.get("dependency_type") == "required" and d.get("project_id")
                        ],
                    }
                )

            gallery = [g.get("url") for g in proj.get("gallery", []) if g.get("url")]
            return {
                "source": "modrinth",
                "id": proj["id"],
                "title": proj.get("title", ""),
                "description": proj.get("description", ""),
                "body": proj.get("body", ""),
                "icon_url": proj.get("icon_url") or "",
                "downloads": proj.get("downloads", 0),
                "categories": proj.get("categories", []),
                "project_type": proj.get("project_type", "mod"),
                "gallery": gallery[:8],
                "url": f"https://modrinth.com/{proj.get('project_type', 'mod')}/{proj.get('slug', proj['id'])}",
                "versions": versions,
            }

        # CurseForge
        proj = self._cf_get(f"/mods/{project_id}").get("data", {})

        f_params: dict[str, Any] = {"pageSize": 40}
        if mc_version:
            f_params["gameVersion"] = mc_version
        if loader and loader.lower() in CF_LOADER_MAP:
            f_params["modLoaderType"] = CF_LOADER_MAP[loader.lower()]

        files_raw = self._cf_get(f"/mods/{project_id}/files", params=f_params).get("data", [])

        versions = []
        rel_map = {1: "release", 2: "beta", 3: "alpha"}
        for f in files_raw:
            dl_url = f.get("downloadUrl")
            if not dl_url and f.get("id") and f.get("fileName"):
                # Fallback standard ForgeCDN format if omitted
                fid = str(f["id"])
                if len(fid) >= 5:
                    dl_url = f"https://edge.forgecdn.net/files/{fid[:4]}/{fid[4:].lstrip('0') or '0'}/{f['fileName']}"
            if not dl_url:
                continue
            sha1_val = ""
            for h in f.get("hashes", []):
                if h.get("algo") == 1:
                    sha1_val = h.get("value", "")
                    break
            versions.append(
                {
                    "id": str(f["id"]),
                    "name": f.get("displayName") or f.get("fileName", ""),
                    "version_number": f.get("displayName") or f.get("fileName", ""),
                    "version_type": rel_map.get(f.get("releaseType", 1), "release"),
                    "game_versions": f.get("gameVersions", []),
                    "loaders": [loader] if loader else [],
                    "date_published": f.get("fileDate", ""),
                    "downloads": int(f.get("downloadCount", 0)),
                    "filename": f["fileName"],
                    "url": dl_url,
                    "size": f.get("fileLength", 0),
                    "sha1": sha1_val,
                    "dependencies": [
                        str(d["modId"])
                        for d in f.get("dependencies", [])
                        if d.get("relationType") == 3 and d.get("modId")
                    ],
                }
            )

        logo = proj.get("logo") or {}
        authors = proj.get("authors") or []
        gallery = [s.get("url") for s in (proj.get("screenshots") or []) if s.get("url")]
        return {
            "source": "curseforge",
            "id": str(proj.get("id", project_id)),
            "title": proj.get("name", ""),
            "description": proj.get("summary", ""),
            "body": proj.get("summary", ""),
            "author": authors[0].get("name", "") if authors else "",
            "icon_url": logo.get("thumbnailUrl") or logo.get("url") or "",
            "downloads": int(proj.get("downloadCount", 0)),
            "categories": [c.get("name", "") for c in (proj.get("categories") or [])],
            "project_type": "mod",
            "gallery": gallery[:8],
            "url": (proj.get("links") or {}).get("websiteUrl", ""),
            "versions": versions,
        }

    def install_content(
        self,
        instance_id: str,
        source: str,
        project_id: str,
        version_id: str | None = None,
        project_type: str = "mod",
        install_deps: bool = True,
        progress_cb: Callable[[str], None] | None = None,
        _visited: set[str] | None = None,
    ) -> dict[str, Any]:
        """Download and install a mod, resourcepack, shader, or modpack into an instance."""
        if _visited is None:
            _visited = set()
        visit_key = f"{source}:{project_id}"
        if visit_key in _visited:
            return {"skipped": True}
        _visited.add(visit_key)

        inst = self.instance_mgr.get_instance(instance_id)
        details = self.get_project_details(
            source=source,
            project_id=project_id,
            mc_version=inst["mc_version"],
            loader=inst["loader"],
        )
        versions = details.get("versions", [])
        if not versions:
            raise RuntimeError(
                f"Не найдена совместимая версия '{details.get('title', project_id)}' для MC {inst['mc_version']} ({inst['loader']})."
            )

        chosen = next((v for v in versions if v["id"] == version_id), versions[0])
        actual_type = details.get("project_type", project_type)

        if actual_type == "modpack" and chosen["filename"].endswith(".mrpack"):
            tmp_pack = self.instance_mgr.get_mc_dir(instance_id).parent / chosen["filename"]
            if progress_cb:
                progress_cb(f"Скачивание модпака {details['title']}...")
            self._download_file(chosen["url"], tmp_pack)
            new_inst = self.instance_mgr.import_mrpack(str(tmp_pack), custom_name=details["title"])
            tmp_pack.unlink(missing_ok=True)
            return {"installed": details["title"], "instance": new_inst}

        mc_dir = self.instance_mgr.get_mc_dir(instance_id)
        folder_map = {
            "mod": "mods",
            "resourcepack": "resourcepacks",
            "shader": "shaderpacks",
        }
        target_dir = mc_dir / folder_map.get(actual_type, "mods")
        target_dir.mkdir(parents=True, exist_ok=True)

        # Remove older version of the same project if tracked
        if actual_type == "mod":
            for existing in self.instance_mgr.list_installed_mods(instance_id):
                if existing.get("project_id") == str(project_id) and existing.get("source") == source:
                    if existing["base_filename"] != chosen["filename"]:
                        self.instance_mgr.delete_mod(instance_id, existing["filename"])

        dest = target_dir / chosen["filename"]
        if progress_cb:
            progress_cb(f"Скачивание {details['title']} ({chosen['version_number']})...")
        self._download_file(chosen["url"], dest)
        actual_sha1 = sha1_file(dest)

        if actual_type == "mod":
            self.instance_mgr.record_installed_mod(
                instance_id,
                chosen["filename"],
                {
                    "source": source,
                    "project_id": str(project_id),
                    "project_name": details.get("title", chosen["filename"]),
                    "version_id": chosen["id"],
                    "version_number": chosen["version_number"],
                    "icon_url": details.get("icon_url", ""),
                    "author": details.get("author", ""),
                    "sha1": chosen.get("sha1") or actual_sha1,
                    "update_available": None,
                },
            )

        installed_deps: list[str] = []
        if install_deps and actual_type == "mod":
            already_ids = {
                m.get("project_id")
                for m in self.instance_mgr.list_installed_mods(instance_id)
                if m.get("project_id")
            }
            for dep_id in chosen.get("dependencies", []):
                if str(dep_id) in already_ids:
                    continue
                try:
                    dep_res = self.install_content(
                        instance_id=instance_id,
                        source=source,
                        project_id=str(dep_id),
                        project_type="mod",
                        install_deps=True,
                        progress_cb=progress_cb,
                        _visited=_visited,
                    )
                    if dep_res.get("installed"):
                        installed_deps.append(dep_res["installed"])
                except Exception:
                    pass

        return {
            "installed": details.get("title", chosen["filename"]),
            "filename": chosen["filename"],
            "dependencies": installed_deps,
        }

    def _download_file(self, url: str, dest: Path) -> None:
        with requests.get(url, stream=True, headers={"User-Agent": USER_AGENT}, timeout=30) as resp:
            resp.raise_for_status()
            tmp = dest.with_suffix(dest.suffix + ".part")
            with tmp.open("wb") as fh:
                for chunk in resp.iter_content(chunk_size=65536):
                    if chunk:
                        fh.write(chunk)
            tmp.replace(dest)

    # ---- Auto-Update Engine ----

    def check_updates(self, instance_id: str) -> dict[str, Any]:
        """Check for newer mod versions on Modrinth (via SHA-1 batch API) and CurseForge."""
        inst = self.instance_mgr.get_instance(instance_id)
        inst_dir = Path(inst["path"])
        mc_dir = self.instance_mgr.get_mc_dir(instance_id)
        mods_dir = mc_dir / "mods"
        mods = self.instance_mgr.list_installed_mods(instance_id)

        db = self.instance_mgr._load_mods_db(inst_dir)
        updates: list[dict[str, Any]] = []

        # 1. Batch check Modrinth by SHA-1 hash for ALL mods (even manually added / Prism-imported!)
        hash_to_mod: dict[str, dict[str, Any]] = {}
        for m in mods:
            if m["source"] == "curseforge":
                continue
            file_path = mods_dir / m["filename"]
            if not file_path.exists():
                continue
            h = m.get("sha1") or sha1_file(file_path)
            hash_to_mod[h] = m

        if hash_to_mod and inst["loader"] != "vanilla":
            try:
                resp = requests.post(
                    f"{MODRINTH_API}/version_files/update",
                    json={
                        "hashes": list(hash_to_mod.keys()),
                        "algorithm": "sha1",
                        "loaders": [inst["loader"].lower()],
                        "game_versions": [inst["mc_version"]],
                    },
                    headers=_mr_headers(),
                    timeout=TIMEOUT,
                )
                if resp.status_code == 200:
                    data = resp.json()
                    for file_hash, latest_ver in data.items():
                        mod_info = hash_to_mod.get(file_hash)
                        if not mod_info:
                            continue
                        files = latest_ver.get("files", [])
                        primary = next((f for f in files if f.get("primary")), files[0] if files else None)
                        if not primary:
                            continue
                        latest_sha1 = (primary.get("hashes") or {}).get("sha1", "")
                        if latest_sha1 and latest_sha1 != file_hash:
                            upd = {
                                "source": "modrinth",
                                "project_id": latest_ver["project_id"],
                                "version_id": latest_ver["id"],
                                "version_number": latest_ver.get("version_number", ""),
                                "filename": primary["filename"],
                                "url": primary["url"],
                                "sha1": latest_sha1,
                            }
                            rec = db["mods"].get(mod_info["base_filename"], {})
                            rec["source"] = "modrinth"
                            rec["project_id"] = latest_ver["project_id"]
                            rec["project_name"] = mod_info["project_name"]
                            rec["sha1"] = file_hash
                            rec["update_available"] = upd
                            db["mods"][mod_info["base_filename"]] = rec
                            updates.append({"mod": mod_info["base_filename"], **upd})
                        else:
                            if mod_info["base_filename"] in db["mods"]:
                                db["mods"][mod_info["base_filename"]]["update_available"] = None
            except Exception:
                pass

        # 2. Check tracked CurseForge mods
        for m in mods:
            if m["source"] != "curseforge" or not m.get("project_id"):
                continue
            try:
                details = self.get_project_details(
                    source="curseforge",
                    project_id=m["project_id"],
                    mc_version=inst["mc_version"],
                    loader=inst["loader"],
                )
                versions = details.get("versions", [])
                if versions:
                    latest = versions[0]
                    if str(latest["id"]) != str(m.get("version_id")):
                        upd = {
                            "source": "curseforge",
                            "project_id": m["project_id"],
                            "version_id": latest["id"],
                            "version_number": latest["version_number"],
                            "filename": latest["filename"],
                            "url": latest["url"],
                            "sha1": latest.get("sha1", ""),
                        }
                        rec = db["mods"].get(m["base_filename"], {})
                        rec["update_available"] = upd
                        db["mods"][m["base_filename"]] = rec
                        updates.append({"mod": m["base_filename"], **upd})
                    else:
                        if m["base_filename"] in db["mods"]:
                            db["mods"][m["base_filename"]]["update_available"] = None
            except Exception:
                pass

        self.instance_mgr._save_mods_db(inst_dir, db)
        return {
            "updates_count": len(updates),
            "updates": updates,
            "mods": self.instance_mgr.list_installed_mods(instance_id),
        }

    def apply_updates(
        self,
        instance_id: str,
        progress_cb: Callable[[str], None] | None = None,
    ) -> dict[str, Any]:
        """Download and apply all pending mod updates for an instance."""
        mods = self.instance_mgr.list_installed_mods(instance_id)
        updated_names: list[str] = []

        for m in mods:
            upd = m.get("update_available")
            if not upd:
                continue
            if progress_cb:
                progress_cb(f"Обновление {m['project_name']} -> {upd['version_number']}...")
            mc_dir = self.instance_mgr.get_mc_dir(instance_id)
            mods_dir = mc_dir / "mods"
            was_enabled = m["enabled"]
            old_path = mods_dir / m["filename"]
            new_filename = upd["filename"] if was_enabled else f"{upd['filename']}.disabled"
            dest = mods_dir / new_filename

            self._download_file(upd["url"], dest)
            if old_path.exists() and old_path != dest:
                old_path.unlink()

            inst_dir = Path(self.instance_mgr.get_instance(instance_id)["path"])
            db = self.instance_mgr._load_mods_db(inst_dir)
            old_rec = db["mods"].pop(m["base_filename"], {})
            db["mods"][upd["filename"]] = {
                "source": upd["source"],
                "project_id": upd["project_id"],
                "project_name": old_rec.get("project_name", m["project_name"]),
                "version_id": upd["version_id"],
                "version_number": upd["version_number"],
                "icon_url": old_rec.get("icon_url", m.get("icon_url", "")),
                "author": old_rec.get("author", m.get("author", "")),
                "sha1": upd.get("sha1") or sha1_file(dest),
                "update_available": None,
            }
            self.instance_mgr._save_mods_db(inst_dir, db)
            updated_names.append(m["project_name"])

        return {
            "updated_count": len(updated_names),
            "updated": updated_names,
            "mods": self.instance_mgr.list_installed_mods(instance_id),
        }
