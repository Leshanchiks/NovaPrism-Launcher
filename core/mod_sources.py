"""Unified Modrinth + CurseForge search, installation, dependency resolution, and auto-updater."""

from __future__ import annotations

import concurrent.futures
import hashlib
import json
import re
import shutil
import threading
import time
import zipfile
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
    "world": 17,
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


_LOADER_TAG_RE = re.compile(
    r"(?:\bfor\s+)?(?:(?:fabric|neoforge|forge|quilt)(?:\s*[/,|&+\-]\s*(?:fabric|neoforge|forge|quilt))*)\b",
    re.IGNORECASE,
)


def _norm_key(text: str) -> str:
    stripped = re.sub(r"\s*[\(\[].*?[\)\]]\s*", " ", text or "")
    stripped = _LOADER_TAG_RE.sub(" ", stripped)
    return re.sub(r"[^a-z0-9а-яё]", "", stripped.lower())


def _mod_identity_keys(title: str = "", slug: str = "", author: str = "") -> list[str]:
    """Generate canonical keys to match identical mods across Modrinth and CurseForge."""
    keys: list[str] = []
    raw_t = re.sub(r"[^a-z0-9а-яё]", "", (title or "").lower())
    clean_t = _norm_key(title)
    slug_k = re.sub(r"[^a-z0-9]", "", (slug or "").lower())
    clean_slug_k = re.sub(r"[^a-z0-9]", "", _LOADER_TAG_RE.sub("", (slug or "")).lower())
    author_k = re.sub(r"[^a-z0-9а-яё]", "", (author or "").lower())

    for prefix, val in (("t", raw_t), ("n", clean_t), ("s", slug_k), ("s", clean_slug_k)):
        if val and len(val) >= 2:
            k = f"{prefix}:{val}"
            if k not in keys:
                keys.append(k)

    # Pair author with short bracketed acronym e.g. "(JEI)" / "(REI)"
    for m in re.findall(r"[\(\[]([A-Za-z0-9]{2,10})[\)\]]", title or ""):
        acr = m.lower()
        if author_k:
            k = f"au:{author_k}:{acr}"
            if k not in keys:
                keys.append(k)
        elif len(acr) >= 3:
            k = f"s:{acr}"
            if k not in keys:
                keys.append(k)

    if author_k and clean_t and len(clean_t) >= 3:
        k = f"au:{author_k}:{clean_t}"
        if k not in keys:
            keys.append(k)
    return keys


def _merge_search_hits(mr_hits: list[dict[str, Any]], cf_hits: list[dict[str, Any]], sort: str) -> list[dict[str, Any]]:
    """Combine Modrinth and CurseForge hits into deduplicated multi-source mod cards."""
    merged: list[dict[str, Any]] = []
    key_to_idx: dict[str, int] = {}

    def add_hit(hit: dict[str, Any]) -> None:
        src = hit["source"]
        cand_keys = _mod_identity_keys(hit.get("title") or "", hit.get("slug") or "", hit.get("author") or "")

        match_idx = None
        for k in cand_keys:
            if k in key_to_idx:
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
            for k in cand_keys:
                key_to_idx.setdefault(k, match_idx)
            return

        card = dict(hit)
        card["sources"] = {src: src_entry}
        card["available_sources"] = [src]
        idx = len(merged)
        merged.append(card)
        for k in cand_keys:
            key_to_idx.setdefault(k, idx)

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
        self._enrich_locks: dict[str, threading.Lock] = {}
        self._enriched_done: set[str] = set()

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
        environment: str = "",  # "" | client | server | client_only | server_only
    ) -> dict[str, Any]:
        """Search Modrinth, CurseForge, or both in parallel with unified result cards."""
        cache_key = (query, source, project_type, mc_version, loader, category, sort, offset, limit, environment)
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
                limit=limit if source == "modrinth" else max(15, limit),
                environment=environment,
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
                limit=limit if source == "curseforge" else max(15, limit),
                environment=environment,
            )

        mr_hits: list[dict[str, Any]] = []
        cf_hits: list[dict[str, Any]] = []
        mr_total = 0
        cf_total = 0
        per_src_limit = limit if source != "all" else max(15, limit)
        mr_offset = offset if source == "modrinth" else offset // 2
        cf_offset = offset if source == "curseforge" else offset // 2

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            fut_mr = pool.submit(run_mr) if (source in ("all", "modrinth") and project_type != "world") else None
            fut_cf = pool.submit(run_cf) if (source in ("all", "curseforge") or project_type == "world") else None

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
        if source == "curseforge" and environment in ("client", "client_only", "server") and not errors:
            errors.append("CurseForge API не поддерживает точный фильтр Client/Server — для него лучше выбрать Modrinth.")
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
        environment: str = "",
    ) -> dict[str, Any]:
        facets: list[list[str]] = [[f"project_type:{project_type}"]]
        if mc_version:
            facets.append([f"versions:{mc_version}"])
        if loader and loader != "vanilla" and project_type in ("mod", "modpack"):
            facets.append([f"categories:{loader.lower()}"])
        if category:
            facets.append([f"categories:{category}"])
        if project_type in ("mod", "modpack"):
            if environment in ("client", "client_only"):
                facets.append(["client_side:required", "client_side:optional"])
                facets.append(["server_side:unsupported"])
            elif environment in ("server", "server_only"):
                facets.append(["server_side:required", "server_side:optional"])
                facets.append(["client_side:unsupported"])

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
                    "client_side": item.get("client_side", ""),
                    "server_side": item.get("server_side", ""),
                    "updated": item.get("date_modified", ""),
                    "url": f"https://modrinth.com/{item.get('project_type', 'mod')}/{item.get('slug', item['project_id'])}",
                }
            )
        if project_type in ("mod", "modpack") and hits:
            if environment in ("client", "client_only"):
                strict = [h for h in hits if h.get("server_side") == "unsupported"]
                if strict:
                    hits = strict
            elif environment in ("server", "server_only"):
                strict = [h for h in hits if h.get("client_side") == "unsupported"]
                if strict:
                    hits = strict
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
        environment: str = "",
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
        elif environment in ("server", "server_only") and project_type == "mod":
            params["categoryId"] = 435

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
                "slug": proj.get("slug", ""),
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
        cf_class_rev = {v: k for k, v in CF_CLASS_MAP.items()}
        cf_ptype = cf_class_rev.get(int(proj.get("classId") or 6), "mod")

        f_params: dict[str, Any] = {"pageSize": 40}
        if mc_version:
            f_params["gameVersion"] = mc_version
        if loader and loader.lower() in CF_LOADER_MAP and cf_ptype in ("mod", "modpack"):
            f_params["modLoaderType"] = CF_LOADER_MAP[loader.lower()]

        files_raw = self._cf_get(f"/mods/{project_id}/files", params=f_params).get("data", [])
        if not files_raw and mc_version and cf_ptype == "world":
            f_params.pop("gameVersion", None)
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
            "slug": proj.get("slug", ""),
            "title": proj.get("name", ""),
            "description": proj.get("summary", ""),
            "body": proj.get("summary", ""),
            "author": authors[0].get("name", "") if authors else "",
            "icon_url": logo.get("thumbnailUrl") or logo.get("url") or "",
            "downloads": int(proj.get("downloadCount", 0)),
            "categories": [c.get("name", "") for c in (proj.get("categories") or [])],
            "project_type": cf_ptype,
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
        cancel_event: Any = None,
        _visited: set[str] | None = None,
    ) -> dict[str, Any]:
        """Download and install a mod, resourcepack, shader, or modpack into an instance."""
        if cancel_event is not None and cancel_event.is_set():
            raise InterruptedError("Установка отменена.")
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
        if version_id and not any(str(v["id"]) == str(version_id) for v in versions):
            fallback_details = self.get_project_details(
                source=source,
                project_id=project_id,
                mc_version="",
                loader=inst["loader"],
            )
            if not any(str(v["id"]) == str(version_id) for v in fallback_details.get("versions", [])):
                fallback_details = self.get_project_details(
                    source=source,
                    project_id=project_id,
                    mc_version="",
                    loader="",
                )
            if any(str(v["id"]) == str(version_id) for v in fallback_details.get("versions", [])):
                details = fallback_details
                versions = details.get("versions", [])
        if not versions:
            raise RuntimeError(
                f"Не найдена совместимая версия '{details.get('title', project_id)}' для MC {inst['mc_version']} ({inst['loader']})."
            )

        chosen = next((v for v in versions if str(v["id"]) == str(version_id)), versions[0])
        actual_type = details.get("project_type", project_type)

        if actual_type == "modpack" and chosen["filename"].endswith(".mrpack"):
            tmp_pack = self.instance_mgr.get_mc_dir(instance_id).parent / chosen["filename"]
            if progress_cb:
                progress_cb(f"Скачивание модпака {details['title']}...")
            self._download_file(chosen["url"], tmp_pack, cancel_event=cancel_event)
            try:
                new_inst = self.instance_mgr.import_mrpack(str(tmp_pack), custom_name=details["title"], cancel_event=cancel_event)
            finally:
                tmp_pack.unlink(missing_ok=True)
            return {"installed": details["title"], "instance": new_inst}

        mc_dir = self.instance_mgr.get_mc_dir(instance_id)
        if actual_type == "world":
            saves_dir = mc_dir / "saves"
            saves_dir.mkdir(parents=True, exist_ok=True)
            tmp_zip = mc_dir.parent / f".tmp_world_{chosen['id']}.zip"
            if progress_cb:
                progress_cb(f"Скачивание мира {details['title']}...")
            self._download_file(chosen["url"], tmp_zip, cancel_event=cancel_event)
            try:
                safe_title = re.sub(r'[\\/:*?"<>|]+', "_", details.get("title") or Path(chosen["filename"]).stem).strip(" .") or "World"
                with zipfile.ZipFile(tmp_zip, "r") as zf:
                    names = [n for n in zf.namelist() if n and not n.startswith("__MACOSX/")]
                    lvl_candidates = sorted(
                        [n for n in names if n == "level.dat" or n.endswith("/level.dat")],
                        key=lambda s: s.count("/"),
                    )
                    prefix = ""
                    if lvl_candidates:
                        first_lvl = lvl_candidates[0]
                        if "/" in first_lvl:
                            prefix = first_lvl.rsplit("/", 1)[0] + "/"
                            top_folder = re.sub(r'[\\/:*?"<>|]+', "_", prefix.strip("/").split("/")[-1]).strip(" .")
                            if top_folder:
                                safe_title = top_folder

                    # Remove previous world folder of the same CurseForge/Modrinth project if tracked
                    for existing in self.instance_mgr.list_installed_catalog(instance_id):
                        if (
                            existing.get("project_type") == "world"
                            and existing.get("project_id") == str(project_id)
                            and existing.get("source") == source
                        ):
                            old_dir = saves_dir / existing["filename"]
                            if old_dir.exists():
                                shutil.rmtree(old_dir, ignore_errors=True)
                            self.instance_mgr.remove_pack_record(instance_id, "world", existing["filename"])

                    dest_folder = safe_title
                    idx = 2
                    while (saves_dir / dest_folder).exists():
                        dest_folder = f"{safe_title} ({idx})"
                        idx += 1
                    dest_world = (saves_dir / dest_folder).resolve()
                    dest_world.mkdir(parents=True, exist_ok=True)

                    if progress_cb:
                        progress_cb(f"Распаковка мира {details['title']}...")
                    for info in zf.infolist():
                        if cancel_event is not None and cancel_event.is_set():
                            shutil.rmtree(dest_world, ignore_errors=True)
                            raise InterruptedError("Установка мира отменена.")
                        raw_name = info.filename
                        if not raw_name or raw_name.startswith("__MACOSX/"):
                            continue
                        if prefix:
                            if not raw_name.startswith(prefix):
                                continue
                            rel = raw_name[len(prefix):]
                        else:
                            rel = raw_name
                        rel = rel.lstrip("/")
                        if not rel:
                            continue
                        out_path = (dest_world / rel).resolve()
                        if dest_world != out_path and dest_world not in out_path.parents:
                            continue
                        if info.is_dir():
                            out_path.mkdir(parents=True, exist_ok=True)
                        else:
                            out_path.parent.mkdir(parents=True, exist_ok=True)
                            with zf.open(info, "r") as src, open(out_path, "wb") as dst:
                                shutil.copyfileobj(src, dst, length=131072)

                record_payload = {
                    "source": source,
                    "project_id": str(project_id),
                    "slug": details.get("slug", ""),
                    "project_url": details.get("url", ""),
                    "project_name": details.get("title", dest_folder),
                    "version_id": chosen["id"],
                    "version_number": chosen["version_number"],
                    "icon_url": details.get("icon_url", ""),
                    "author": details.get("author", ""),
                    "sha1": chosen.get("sha1", ""),
                    "update_available": None,
                }
                self.instance_mgr.record_installed_pack(instance_id, "world", dest_folder, record_payload)
                return {
                    "installed": details.get("title", dest_folder),
                    "filename": dest_folder,
                    "dependencies": [],
                }
            finally:
                tmp_zip.unlink(missing_ok=True)

        folder_map = {
            "mod": "mods",
            "resourcepack": "resourcepacks",
            "shader": "shaderpacks",
        }
        target_dir = mc_dir / folder_map.get(actual_type, "mods")
        target_dir.mkdir(parents=True, exist_ok=True)

        # Remove older version of the same project (including cross-source duplicates)
        if actual_type == "mod":
            new_keys = set(_mod_identity_keys(details.get("title", ""), details.get("slug", ""), details.get("author", "")))
            for existing in self.instance_mgr.list_installed_mods(instance_id):
                same_proj = existing.get("project_id") == str(project_id) and existing.get("source") == source
                ex_keys = set(_mod_identity_keys(existing.get("project_name", ""), existing.get("slug", ""), existing.get("author", "")))
                same_mod = bool(new_keys & ex_keys)
                if same_proj or same_mod:
                    if existing["base_filename"] != chosen["filename"]:
                        self.instance_mgr.delete_mod(instance_id, existing["filename"])
        elif actual_type in ("resourcepack", "shader"):
            for existing in self.instance_mgr.list_installed_catalog(instance_id):
                if (
                    existing.get("project_type") == actual_type
                    and existing.get("project_id") == str(project_id)
                    and existing.get("source") == source
                    and existing["base_filename"] != chosen["filename"]
                ):
                    (target_dir / existing["filename"]).unlink(missing_ok=True)
                    self.instance_mgr.remove_pack_record(instance_id, actual_type, existing["filename"])

        dest = target_dir / chosen["filename"]
        if progress_cb:
            progress_cb(f"Скачивание {details['title']} ({chosen['version_number']})...")
        self._download_file(chosen["url"], dest, cancel_event=cancel_event)
        actual_sha1 = sha1_file(dest)

        record_payload = {
            "source": source,
            "project_id": str(project_id),
            "slug": details.get("slug", ""),
            "project_url": details.get("url", ""),
            "project_name": details.get("title", chosen["filename"]),
            "version_id": chosen["id"],
            "version_number": chosen["version_number"],
            "icon_url": details.get("icon_url", ""),
            "author": details.get("author", ""),
            "sha1": chosen.get("sha1") or actual_sha1,
            "update_available": None,
        }
        if actual_type == "mod":
            self.instance_mgr.record_installed_mod(instance_id, chosen["filename"], record_payload)
        elif actual_type in ("resourcepack", "shader"):
            self.instance_mgr.record_installed_pack(instance_id, actual_type, chosen["filename"], record_payload)

        installed_deps: list[str] = []
        if install_deps and actual_type == "mod":
            cur_installed = self.instance_mgr.list_installed_mods(instance_id)
            already_ids = {m.get("project_id") for m in cur_installed if m.get("project_id")}
            already_keys: set[str] = set()
            for m in cur_installed:
                already_keys.update(_mod_identity_keys(m.get("project_name", ""), m.get("slug", ""), m.get("author", "")))
            for dep_id in chosen.get("dependencies", []):
                if cancel_event is not None and cancel_event.is_set():
                    raise InterruptedError("Установка отменена.")
                if str(dep_id) in already_ids:
                    continue
                try:
                    dep_det = self.get_project_details(source=source, project_id=str(dep_id), mc_version=inst["mc_version"], loader=inst["loader"])
                    dep_keys = set(_mod_identity_keys(dep_det.get("title", ""), dep_det.get("slug", ""), dep_det.get("author", "")))
                    if dep_keys & already_keys:
                        continue
                    dep_res = self.install_content(
                        instance_id=instance_id,
                        source=source,
                        project_id=str(dep_id),
                        project_type="mod",
                        install_deps=True,
                        progress_cb=progress_cb,
                        cancel_event=cancel_event,
                        _visited=_visited,
                    )
                    if dep_res.get("installed"):
                        installed_deps.append(dep_res["installed"])
                except InterruptedError:
                    raise
                except Exception:
                    pass

        return {
            "installed": details.get("title", chosen["filename"]),
            "filename": chosen["filename"],
            "dependencies": installed_deps,
        }

    def _download_file(self, url: str, dest: Path, cancel_event: Any = None) -> None:
        with requests.get(url, stream=True, headers={"User-Agent": USER_AGENT}, timeout=30) as resp:
            resp.raise_for_status()
            tmp = dest.with_suffix(dest.suffix + ".part")
            with tmp.open("wb") as fh:
                for chunk in resp.iter_content(chunk_size=65536):
                    if cancel_event is not None and cancel_event.is_set():
                        fh.close()
                        tmp.unlink(missing_ok=True)
                        raise InterruptedError("Скачивание отменено.")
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

    def get_installed_mod_versions(
        self,
        instance_id: str,
        filename: str,
        include_all_mc: bool = False,
    ) -> dict[str, Any]:
        """Resolve an installed mod's source project and return available versions."""
        inst = self.instance_mgr.get_instance(instance_id)
        mods = self.instance_mgr.list_installed_mods(instance_id)
        target = next((m for m in mods if m["filename"] == filename or m["base_filename"] == filename), None)
        if not target:
            raise ValueError(f"Мод '{filename}' не найден в сборке.")

        source = (target.get("source") or "local").lower()
        project_id = str(target.get("project_id") or "").strip()
        current_vid = str(target.get("version_id") or "").strip()
        current_vnum = target.get("version_number") or ""
        mc_dir = self.instance_mgr.get_mc_dir(instance_id)
        mod_path = mc_dir / "mods" / target["filename"]

        if (source == "local" or not project_id) and mod_path.exists():
            file_hash = target.get("sha1") or sha1_file(mod_path)
            try:
                resp = requests.post(
                    f"{MODRINTH_API}/version_files",
                    json={"hashes": [file_hash], "algorithm": "sha1"},
                    headers=_mr_headers(),
                    timeout=TIMEOUT,
                )
                if resp.status_code == 200:
                    data = resp.json() or {}
                    ver_obj = data.get(file_hash)
                    if ver_obj and ver_obj.get("project_id"):
                        source = "modrinth"
                        project_id = str(ver_obj["project_id"])
                        current_vid = str(ver_obj.get("id") or "")
                        current_vnum = ver_obj.get("version_number") or current_vnum
                        self.instance_mgr.record_installed_mod(
                            instance_id,
                            target["base_filename"],
                            {
                                "source": source,
                                "project_id": project_id,
                                "project_name": target.get("project_name") or target["base_filename"],
                                "version_id": current_vid,
                                "version_number": current_vnum,
                                "icon_url": target.get("icon_url", ""),
                                "sha1": file_hash,
                            },
                        )
            except Exception:
                pass

        if source not in ("modrinth", "curseforge") or not project_id:
            raise ValueError("Не удалось определить источник этого мода на Modrinth или CurseForge.")

        mc_ver = "" if include_all_mc else inst["mc_version"]
        details = self.get_project_details(
            source=source,
            project_id=project_id,
            mc_version=mc_ver,
            loader=inst["loader"],
        )
        all_mc_fallback = False
        if not details.get("versions") and not include_all_mc:
            fallback = self.get_project_details(
                source=source,
                project_id=project_id,
                mc_version="",
                loader=inst["loader"],
            )
            if fallback.get("versions"):
                details = fallback
                all_mc_fallback = True

        versions = details.get("versions", [])
        if not current_vid and versions:
            matched = next(
                (
                    v for v in versions
                    if (target.get("sha1") and v.get("sha1") == target["sha1"])
                    or v.get("filename") == target["base_filename"]
                ),
                None,
            )
            if matched:
                current_vid = str(matched["id"])

        return {
            "source": source,
            "project_id": project_id,
            "project_name": details.get("title") or target.get("project_name"),
            "current_version_id": current_vid,
            "current_version_number": current_vnum,
            "mc_version": inst["mc_version"],
            "loader": inst["loader"],
            "all_mc_fallback": all_mc_fallback or include_all_mc,
            "versions": versions,
        }

    def switch_installed_mod_version(
        self,
        instance_id: str,
        old_filename: str,
        source: str,
        project_id: str,
        version_id: str,
        progress_cb: Callable[[str], None] | None = None,
        cancel_event: Any = None,
    ) -> dict[str, Any]:
        """Switch an installed mod to another version while preserving enabled state."""
        was_enabled = not old_filename.endswith(".disabled")
        res = self.install_content(
            instance_id=instance_id,
            source=source,
            project_id=project_id,
            version_id=version_id,
            project_type="mod",
            install_deps=True,
            progress_cb=progress_cb,
            cancel_event=cancel_event,
        )
        new_filename = res.get("filename") or ""
        old_base = old_filename[: -len(".disabled")] if not was_enabled else old_filename
        if new_filename and old_base != new_filename:
            mc_mods = self.instance_mgr.get_mc_dir(instance_id) / "mods"
            if (mc_mods / old_filename).exists():
                self.instance_mgr.delete_mod(instance_id, old_filename)
        if new_filename and not was_enabled:
            self.instance_mgr.toggle_mod(instance_id, new_filename)
        return {
            **res,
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
                "slug": old_rec.get("slug", ""),
                "project_url": old_rec.get("project_url", ""),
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

    def enrich_instance_mods(self, instance_id: str, force: bool = False) -> list[dict[str, Any]]:
        """Batch-resolve icons, proper titles, slugs, and website URLs for installed mods and packs."""
        lock = self._enrich_locks.setdefault(instance_id, threading.Lock())
        with lock:
            if not force and instance_id in self._enriched_done:
                return self.instance_mgr.list_installed_mods(instance_id)

            self.instance_mgr.sync_prism_index(instance_id, force=force)
            inst_dir = Path(self.instance_mgr.get_instance(instance_id)["path"])
            mc_dir = self.instance_mgr.get_mc_dir(instance_id)
            mods_dir = mc_dir / "mods"
            db = self.instance_mgr._load_mods_db(inst_dir)
            changed = False

            # 1. Identify local/untracked JARs via Modrinth batch SHA-1 lookup
            hash_to_file: dict[str, tuple[str, Path]] = {}
            if mods_dir.is_dir():
                for file in mods_dir.iterdir():
                    if not file.is_file():
                        continue
                    n = file.name
                    if n.endswith(".jar"):
                        base = n
                    elif n.endswith(".jar.disabled"):
                        base = n[: -len(".disabled")]
                    else:
                        continue
                    rec = db["mods"].get(base) or db["mods"].get(n) or {}
                    if rec.get("source", "local") == "local" or not rec.get("project_id"):
                        h = rec.get("sha1") or sha1_file(file)
                        hash_to_file[h] = (base, file)

            if hash_to_file:
                hashes = list(hash_to_file.keys())
                for i in range(0, len(hashes), 100):
                    chunk = hashes[i : i + 100]
                    try:
                        resp = self._session.post(
                            f"{MODRINTH_API}/version_files",
                            json={"hashes": chunk, "algorithm": "sha1"},
                            headers=_mr_headers(),
                            timeout=TIMEOUT,
                        )
                        if resp.status_code == 200:
                            data = resp.json() or {}
                            for h_val, ver in data.items():
                                pair = hash_to_file.get(h_val)
                                if not pair or not ver.get("project_id"):
                                    continue
                                base = pair[0]
                                rec = dict(db["mods"].get(base) or {})
                                rec["source"] = "modrinth"
                                rec["project_id"] = str(ver["project_id"])
                                rec["version_id"] = str(ver.get("id") or "")
                                if ver.get("version_number"):
                                    rec["version_number"] = ver["version_number"]
                                rec["sha1"] = h_val
                                db["mods"][base] = rec
                                changed = True
                    except Exception:
                        pass

            # 2. Batch Modrinth project metadata (icons, canonical titles, slugs, URLs)
            mr_ids: set[str] = set()
            for rec in db.get("mods", {}).values():
                if rec.get("source") == "modrinth" and rec.get("project_id"):
                    if not rec.get("icon_url") or not rec.get("slug") or not rec.get("project_url"):
                        mr_ids.add(str(rec["project_id"]))
            for rec in db.get("packs", {}).values():
                if rec.get("source") == "modrinth" and rec.get("project_id"):
                    if not rec.get("icon_url") or not rec.get("slug") or not rec.get("project_url"):
                        mr_ids.add(str(rec["project_id"]))

            mr_map: dict[str, dict[str, Any]] = {}
            mr_list = sorted(mr_ids)
            for i in range(0, len(mr_list), 100):
                chunk = mr_list[i : i + 100]
                try:
                    resp = self._session.get(
                        f"{MODRINTH_API}/projects",
                        params={"ids": json.dumps(chunk)},
                        headers=_mr_headers(),
                        timeout=TIMEOUT,
                    )
                    if resp.status_code == 200:
                        for proj in resp.json() or []:
                            if proj.get("id"):
                                mr_map[str(proj["id"])] = proj
                except Exception:
                    pass

            if mr_map:
                for rec in db.get("mods", {}).values():
                    if rec.get("source") == "modrinth":
                        proj = mr_map.get(str(rec.get("project_id", "")))
                        if proj:
                            if proj.get("title"):
                                rec["project_name"] = proj["title"]
                            if proj.get("slug"):
                                rec["slug"] = proj["slug"]
                                rec["project_url"] = f"https://modrinth.com/{proj.get('project_type', 'mod')}/{proj['slug']}"
                            if proj.get("icon_url"):
                                rec["icon_url"] = proj["icon_url"]
                            changed = True
                for rec in db.get("packs", {}).values():
                    if rec.get("source") == "modrinth":
                        proj = mr_map.get(str(rec.get("project_id", "")))
                        if proj:
                            if proj.get("title"):
                                rec["project_name"] = proj["title"]
                            if proj.get("slug"):
                                rec["slug"] = proj["slug"]
                                ptype = proj.get("project_type", "mod")
                                rec["project_url"] = f"https://modrinth.com/{ptype}/{proj['slug']}"
                            if proj.get("icon_url"):
                                rec["icon_url"] = proj["icon_url"]
                            changed = True

            # 3. Parallel CurseForge project metadata (icons, names, slugs, websiteUrl)
            cf_ids: set[str] = set()
            for container in (db.get("mods", {}), db.get("packs", {})):
                for rec in container.values():
                    if rec.get("source") == "curseforge" and rec.get("project_id"):
                        if not rec.get("icon_url") or not rec.get("slug") or not rec.get("project_url"):
                            cf_ids.add(str(rec["project_id"]))

            cf_map: dict[str, dict[str, Any]] = {}
            if cf_ids:
                def _fetch_cf_proj(pid: str) -> tuple[str, dict[str, Any] | None]:
                    try:
                        data = self._cf_get(f"/mods/{pid}", req_timeout=8).get("data") or {}
                        return pid, data if data.get("id") else None
                    except Exception:
                        return pid, None

                with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
                    for pid, proj in pool.map(_fetch_cf_proj, sorted(cf_ids)):
                        if proj:
                            cf_map[pid] = proj

            if cf_map:
                for container in (db.get("mods", {}), db.get("packs", {})):
                    for rec in container.values():
                        if rec.get("source") == "curseforge":
                            proj = cf_map.get(str(rec.get("project_id", "")))
                            if proj:
                                if proj.get("name"):
                                    rec["project_name"] = proj["name"]
                                if proj.get("slug"):
                                    rec["slug"] = proj["slug"]
                                web = (proj.get("links") or {}).get("websiteUrl")
                                if web:
                                    rec["project_url"] = web
                                logo = proj.get("logo") or {}
                                icon = logo.get("thumbnailUrl") or logo.get("url") or ""
                                if icon:
                                    rec["icon_url"] = icon
                                authors = proj.get("authors") or []
                                if authors and not rec.get("author"):
                                    rec["author"] = authors[0].get("name", "")
                                changed = True

            if changed:
                self.instance_mgr._save_mods_db(inst_dir, db)
            self._enriched_done.add(instance_id)
            return self.instance_mgr.list_installed_mods(instance_id)
