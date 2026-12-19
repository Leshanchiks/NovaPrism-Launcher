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
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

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


def make_http_session(pool_size: int = 24, retries: int = 2) -> requests.Session:
    """Create a persistent Keep-Alive HTTP session with connection pooling and retries."""
    sess = requests.Session()
    retry = Retry(
        total=retries,
        backoff_factor=0.2,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=("GET", "HEAD", "POST"),
    )
    adapter = HTTPAdapter(pool_connections=pool_size, pool_maxsize=pool_size, max_retries=retry)
    sess.mount("https://", adapter)
    sess.mount("http://", adapter)
    sess.headers.update({"User-Agent": USER_AGENT})
    return sess


def sha1_file(path: Path) -> str:
    h = hashlib.sha1()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(262144), b""):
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


_VIDEO_EXT_RE = re.compile(r"\.(?:mp4|webm|mov|m4v|ogv)(?:$|[?#])", re.IGNORECASE)
_IMGUR_GIFV_RE = re.compile(r"^(https?://(?:i\.)?imgur\.com/([A-Za-z0-9]+))\.gifv(?:$|[?#])", re.IGNORECASE)
_YT_ID_RE = re.compile(
    r"(?:youtube(?:-nocookie)?\.com/(?:watch\?(?:[^\"'\s<>)]*&)?v=|embed/|shorts/)|youtu\.be/)([A-Za-z0-9_-]{11})",
    re.IGNORECASE,
)
_HTML_VIDEO_SRC_RE = re.compile(r"<(?:video|source)\b[^>]*\bsrc=[\"']([^\"']+)[\"']", re.IGNORECASE)
_DIRECT_VIDEO_URL_RE = re.compile(
    r"(https?://[^\s\"'<>)\]]+\.(?:mp4|webm|mov|m4v|gifv)(?:\?[^\s\"'<>)\]]*)?)",
    re.IGNORECASE,
)
_HTML_IMG_SRC_RE = re.compile(r"<img\b[^>]*\bsrc=[\"']([^\"']+)[\"']", re.IGNORECASE)
_MD_IMG_RE = re.compile(r"!\[[^\]]*\]\((https?://[^\s)\"'>]+)\)")
_SKIP_BADGE_HOST_RE = re.compile(
    r"(?:shields\.io|badgen\.net|badge\.fury\.io|bstats\.org|ko-fi\.com|patreon\.com|opencollective\.com|discord(?:app)?\.com|bisecthosting|apexminecrafthosting|creeperhost|nodecraft)",
    re.IGNORECASE,
)


_MEDIA_EMBED_LOCK = threading.Lock()
_MEDIA_EMBED_PORT = 0


def get_youtube_embed_url(video_id: str) -> str:
    """Return a localhost loopback wrapper URL so WebView2 file:// UI plays YouTube embeds cleanly."""
    global _MEDIA_EMBED_PORT
    vid = str(video_id or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", vid):
        return ""
    with _MEDIA_EMBED_LOCK:
        if not _MEDIA_EMBED_PORT:
            class _MediaEmbedHandler(BaseHTTPRequestHandler):
                def do_GET(self) -> None:
                    m = re.match(r"^/yt/([A-Za-z0-9_-]{11})(?:$|\?)", self.path or "")
                    if not m:
                        self.send_response(404)
                        self.end_headers()
                        return
                    y_id = m.group(1)
                    html = (
                        "<!doctype html><html><head><meta charset='utf-8'>"
                        "<meta name='referrer' content='origin'>"
                        "<style>html,body,iframe{margin:0;padding:0;width:100%;height:100%;"
                        "background:#070a10;border:0;overflow:hidden}</style></head><body>"
                        f"<iframe src='https://www.youtube.com/embed/{y_id}?autoplay=1&rel=0&playsinline=1' "
                        "allow='accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share; fullscreen' "
                        "allowfullscreen referrerpolicy='origin'></iframe>"
                        "</body></html>"
                    ).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Referrer-Policy", "origin")
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Content-Length", str(len(html)))
                    self.end_headers()
                    self.wfile.write(html)

                def log_message(self, format: str, *args: Any) -> None:
                    return

            srv = ThreadingHTTPServer(("127.0.0.1", 0), _MediaEmbedHandler)
            srv.daemon_threads = True
            _MEDIA_EMBED_PORT = int(srv.server_address[1])
            threading.Thread(target=srv.serve_forever, daemon=True).start()
        return f"http://127.0.0.1:{_MEDIA_EMBED_PORT}/yt/{vid}"


def _extract_project_media(
    gallery_raw: list[dict[str, Any]] | None = None,
    body_text: str = "",
    cf_screenshots: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Extract normalized images, direct HTML5 videos, and YouTube videos for a project."""
    videos: list[dict[str, Any]] = []
    images: list[dict[str, Any]] = []
    seen_keys: set[str] = set()

    def _add_video(url: str, title: str = "", thumb: str = "") -> None:
        u = (url or "").strip()
        if not u.startswith(("http://", "https://")):
            return
        m_gifv = _IMGUR_GIFV_RE.match(u)
        if m_gifv:
            u = f"{m_gifv.group(1)}.mp4"
            if not thumb:
                thumb = f"https://i.imgur.com/{m_gifv.group(2)}h.jpg"
        k = f"v:{u.split('?', 1)[0]}"
        if k in seen_keys:
            return
        seen_keys.add(k)
        videos.append({"kind": "video", "url": u, "thumb": thumb, "title": title or "Video"})

    def _add_youtube(vid_id: str, title: str = "") -> None:
        vid = (vid_id or "").strip()
        if not vid:
            return
        k = f"yt:{vid}"
        if k in seen_keys:
            return
        seen_keys.add(k)
        videos.append(
            {
                "kind": "youtube",
                "video_id": vid,
                "url": f"https://www.youtube.com/watch?v={vid}",
                "embed_url": get_youtube_embed_url(vid),
                "thumb": f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
                "title": title or "YouTube Video",
            }
        )

    def _add_image(url: str, title: str = "", thumb: str = "") -> None:
        u = (url or "").strip()
        if not u.startswith(("http://", "https://")):
            return
        if _VIDEO_EXT_RE.search(u) or _IMGUR_GIFV_RE.match(u):
            _add_video(u, title=title, thumb=thumb)
            return
        k = f"img:{u}"
        if k in seen_keys:
            return
        seen_keys.add(k)
        images.append({"kind": "image", "url": u, "thumb": thumb or u, "title": title or ""})

    for g in gallery_raw or []:
        if isinstance(g, dict):
            u = g.get("raw_url") or g.get("url") or ""
            th = g.get("url") or u
            _add_image(u, title=g.get("title") or "", thumb=th)
        elif isinstance(g, str):
            _add_image(g)

    for s in cf_screenshots or []:
        if isinstance(s, dict):
            u = s.get("url") or ""
            th = s.get("thumbnailUrl") or u
            _add_image(u, title=s.get("title") or "", thumb=th)

    body = body_text or ""
    if body:
        for src_url in _HTML_VIDEO_SRC_RE.findall(body):
            _add_video(src_url)
        for direct_url in _DIRECT_VIDEO_URL_RE.findall(body):
            _add_video(direct_url)
        for yt_id in _YT_ID_RE.findall(body):
            _add_youtube(yt_id)

        if len(images) < 8:
            for img_url in _HTML_IMG_SRC_RE.findall(body) + _MD_IMG_RE.findall(body):
                if _SKIP_BADGE_HOST_RE.search(img_url):
                    continue
                _add_image(img_url)
                if len(images) >= 8:
                    break

    return (videos[:4] + images[:8])[:12]


class ModRepository:
    """Handles searching, installing, and auto-updating mods from Modrinth and CurseForge."""

    def __init__(self, instance_mgr: InstanceManager) -> None:
        self.instance_mgr = instance_mgr
        self._session = make_http_session(pool_size=32, retries=2)
        self._thread_local = threading.local()
        self._search_cache: dict[tuple[Any, ...], tuple[float, dict[str, Any]]] = {}
        self._details_cache: dict[tuple[str, str, str, str], tuple[float, dict[str, Any]]] = {}
        self._cache_lock = threading.Lock()
        self._inflight_locks: dict[tuple[str, str, str], threading.Lock] = {}
        self._inflight_guard = threading.Lock()
        self._enrich_locks: dict[str, threading.Lock] = {}
        self._enriched_done: set[str] = set()

    def _get_session(self) -> requests.Session:
        """Return a thread-local persistent Keep-Alive session for safe parallel pooling."""
        sess = getattr(self._thread_local, "session", None)
        if sess is None:
            sess = make_http_session(pool_size=16, retries=2)
            self._thread_local.session = sess
        return sess

    def _cache_details(self, key, result):
        if len(self._details_cache)>=96 and key not in self._details_cache:
            self._details_cache.pop(next(iter(self._details_cache)))
        self._details_cache[key] = (time.time(),result)

    def _get_inflight_lock(self, instance_id: str, source: str, project_id: str) -> threading.Lock:
        key = (instance_id, source, str(project_id))
        with self._inflight_guard:
            lock = self._inflight_locks.get(key)
            if lock is None:
                lock = threading.Lock()
                self._inflight_locks[key] = lock
            return lock

    def _cf_get(self, path: str, params: dict[str, Any] | None = None, req_timeout: int = 10) -> dict[str, Any]:
        base, headers = _cf_base_and_headers()
        url = f"{base}{path}"
        try:
            resp = self._get_session().get(url, params=params, headers=headers, timeout=req_timeout)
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
        with self._cache_lock:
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
        mr_raw = 0
        cf_raw = 0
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
                    mr_raw = int(mr_res.get("raw_count", len(mr_hits)))
                    mr_total = int(mr_res["total"])
                    total_hits += mr_total
                except Exception as exc:
                    errors.append(f"Modrinth: {exc}")

            if fut_cf is not None:
                try:
                    cf_res = fut_cf.result()
                    cf_hits = cf_res["hits"]
                    cf_raw = int(cf_res.get("raw_count", len(cf_hits)))
                    cf_total = int(cf_res["total"])
                    total_hits += cf_total
                except Exception as exc:
                    errors.append(str(exc))

        results = _merge_search_hits(mr_hits, cf_hits, sort) if (mr_hits or cf_hits) else []
        if source == "curseforge" and environment in ("client", "client_only", "server") and not errors:
            errors.append("CurseForge API не поддерживает точный фильтр Client/Server — для него лучше выбрать Modrinth.")
        has_more = (
            (mr_raw >= per_src_limit and (mr_offset + mr_raw < mr_total))
            or (cf_raw >= per_src_limit and (cf_offset + cf_raw < cf_total))
        )

        payload = {"items": results, "total": total_hits, "has_more": has_more, "errors": errors}
        if not errors:
            with self._cache_lock:
                now = time.time()
                if len(self._search_cache) >= 64:
                    self._search_cache = {k:v for k,v in self._search_cache.items() if now-v[0]<30}
                    if len(self._search_cache) >= 64:
                        self._search_cache.pop(next(iter(self._search_cache)))
                self._search_cache[cache_key] = (now, payload)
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
        resp = self._get_session().get(f"{MODRINTH_API}/search", params=params, headers=_mr_headers(), timeout=TIMEOUT)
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
        raw_count = len(hits)
        if project_type in ("mod", "modpack") and hits:
            if environment in ("client", "client_only"):
                strict = [h for h in hits if h.get("server_side") == "unsupported"]
                if strict:
                    hits = strict
            elif environment in ("server", "server_only"):
                strict = [h for h in hits if h.get("client_side") == "unsupported"]
                if strict:
                    hits = strict
        return {"hits": hits, "raw_count": raw_count, "total": payload.get("total_hits", raw_count)}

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
        cache_key = (source, str(project_id), mc_version or "", (loader or "").lower())
        with self._cache_lock:
            cached = self._details_cache.get(cache_key)
        if cached and time.time() - cached[0] < 90:
            return cached[1]

        if source == "modrinth":
            mr_headers = _mr_headers()
            v_params: dict[str, str] = {}
            if mc_version:
                v_params["game_versions"] = json.dumps([mc_version])
            use_loader_filter = bool(loader and loader != "vanilla")
            if use_loader_filter:
                v_params["loaders"] = json.dumps([loader.lower()])

            def _fetch_mr_proj() -> dict[str, Any]:
                r = self._get_session().get(f"{MODRINTH_API}/project/{project_id}", headers=mr_headers, timeout=TIMEOUT)
                r.raise_for_status()
                return r.json()

            def _fetch_mr_vers(params_override: dict[str, str]) -> list[dict[str, Any]]:
                r = self._get_session().get(
                    f"{MODRINTH_API}/project/{project_id}/version",
                    params=params_override,
                    headers=mr_headers,
                    timeout=TIMEOUT,
                )
                r.raise_for_status()
                return r.json()

            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
                f_proj = pool.submit(_fetch_mr_proj)
                f_vers = pool.submit(_fetch_mr_vers, v_params)
                proj = f_proj.result()
                versions_raw = f_vers.result()

            if use_loader_filter and proj.get("project_type") not in ("mod", "modpack"):
                v_params_no_loader = {"game_versions": json.dumps([mc_version])} if mc_version else {}
                versions_raw = _fetch_mr_vers(v_params_no_loader)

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

            raw_gallery = proj.get("gallery", [])
            media_items = _extract_project_media(
                gallery_raw=raw_gallery,
                body_text=proj.get("body", ""),
            )
            gallery = [m["thumb"] or m["url"] for m in media_items if m["kind"] == "image"][:8]
            result = {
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
                "gallery": gallery,
                "media": media_items,
                "url": f"https://modrinth.com/{proj.get('project_type', 'mod')}/{proj.get('slug', proj['id'])}",
                "versions": versions,
            }
            with self._cache_lock:
                self._cache_details(cache_key, result)
            return result

        # CurseForge — fetch metadata & files concurrently
        cf_class_rev = {v: k for k, v in CF_CLASS_MAP.items()}
        f_params: dict[str, Any] = {"pageSize": 40}
        if mc_version:
            f_params["gameVersion"] = mc_version
        used_cf_loader = bool(loader and loader.lower() in CF_LOADER_MAP)
        if used_cf_loader:
            f_params["modLoaderType"] = CF_LOADER_MAP[loader.lower()]

        def _safe_cf_desc() -> str:
            try:
                return str(self._cf_get(f"/mods/{project_id}/description", req_timeout=8).get("data") or "")
            except Exception:
                return ""

        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            f_proj = pool.submit(self._cf_get, f"/mods/{project_id}")
            f_files = pool.submit(self._cf_get, f"/mods/{project_id}/files", f_params)
            f_desc = pool.submit(_safe_cf_desc)
            proj = f_proj.result().get("data", {})
            files_raw = f_files.result().get("data", [])
            cf_desc_html = f_desc.result()

        cf_ptype = cf_class_rev.get(int(proj.get("classId") or 6), "mod")
        if used_cf_loader and cf_ptype not in ("mod", "modpack"):
            f_params.pop("modLoaderType", None)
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
        media_items = _extract_project_media(
            body_text=cf_desc_html,
            cf_screenshots=proj.get("screenshots") or [],
        )
        gallery = [m["thumb"] or m["url"] for m in media_items if m["kind"] == "image"][:8]
        result = {
            "source": "curseforge",
            "id": str(proj.get("id", project_id)),
            "slug": proj.get("slug", ""),
            "title": proj.get("name", ""),
            "description": proj.get("summary", ""),
            "body": cf_desc_html or proj.get("summary", ""),
            "author": authors[0].get("name", "") if authors else "",
            "icon_url": logo.get("thumbnailUrl") or logo.get("url") or "",
            "downloads": int(proj.get("downloadCount", 0)),
            "categories": [c.get("name", "") for c in (proj.get("categories") or [])],
            "project_type": cf_ptype,
            "gallery": gallery,
            "media": media_items,
            "url": (proj.get("links") or {}).get("websiteUrl", ""),
            "versions": versions,
        }
        with self._cache_lock:
            self._cache_details(cache_key, result)
        return result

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
        with self._get_inflight_lock(instance_id, source, str(project_id)):
            actual_sha1 = self._download_file(
                chosen["url"],
                dest,
                cancel_event=cancel_event,
                expected_sha1=chosen.get("sha1", ""),
            )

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
        if install_deps and actual_type == "mod" and chosen.get("dependencies"):
            installed_deps = self._install_dependencies_bfs(
                instance_id=instance_id,
                inst=inst,
                source=source,
                initial_dep_ids=chosen.get("dependencies", []),
                visited=_visited,
                progress_cb=progress_cb,
                cancel_event=cancel_event,
            )

        return {
            "installed": details.get("title", chosen["filename"]),
            "filename": chosen["filename"],
            "dependencies": installed_deps,
        }

    def _install_dependencies_bfs(
        self,
        instance_id: str,
        inst: dict[str, Any],
        source: str,
        initial_dep_ids: list[str],
        visited: set[str],
        progress_cb: Callable[[str], None] | None = None,
        cancel_event: Any = None,
    ) -> list[str]:
        """Resolve and download missing required dependencies concurrently wave-by-wave."""
        installed_deps: list[str] = []
        dep_lock = threading.Lock()
        cur_installed = self.instance_mgr.list_installed_mods(instance_id)
        already_ids: set[str] = {str(m.get("project_id")) for m in cur_installed if m.get("project_id")}
        already_keys: set[str] = set()
        for m in cur_installed:
            already_keys.update(_mod_identity_keys(m.get("project_name", ""), m.get("slug", ""), m.get("author", "")))

        mods_dir = self.instance_mgr.get_mc_dir(instance_id) / "mods"
        mods_dir.mkdir(parents=True, exist_ok=True)

        wave: list[str] = []
        for raw_id in initial_dep_ids:
            pid = str(raw_id or "").strip()
            vkey = f"{source}:{pid}"
            if not pid or pid in already_ids or vkey in visited or pid in wave:
                continue
            visited.add(vkey)
            wave.append(pid)

        def _install_one_dep(dep_id: str) -> tuple[str | None, list[str]]:
            if cancel_event is not None and cancel_event.is_set():
                raise InterruptedError("Установка отменена.")
            with self._get_inflight_lock(instance_id, source, dep_id):
                inst_dir = Path(inst["path"])
                with self.instance_mgr._get_db_lock(str(inst_dir)):
                    live_db = self.instance_mgr._load_mods_db(inst_dir).get("mods", {})
                    if any(str(v.get("project_id", "")) == dep_id for v in live_db.values()):
                        with dep_lock:
                            already_ids.add(dep_id)
                        return None, []
                with dep_lock:
                    if dep_id in already_ids:
                        return None, []
                dep_det = self.get_project_details(
                    source=source,
                    project_id=dep_id,
                    mc_version=inst["mc_version"],
                    loader=inst["loader"],
                )
                dep_keys = set(_mod_identity_keys(dep_det.get("title", ""), dep_det.get("slug", ""), dep_det.get("author", "")))
                with dep_lock:
                    if dep_id in already_ids or (dep_keys & already_keys):
                        return None, []
                versions = dep_det.get("versions", [])
                if not versions:
                    return None, []
                dep_chosen = versions[0]
                if dep_det.get("project_type", "mod") != "mod":
                    return None, []

                dest = mods_dir / dep_chosen["filename"]
                if progress_cb:
                    progress_cb(f"Скачивание зависимости {dep_det.get('title', dep_id)}...")
                actual_sha1 = self._download_file(
                    dep_chosen["url"],
                    dest,
                    cancel_event=cancel_event,
                    expected_sha1=dep_chosen.get("sha1", ""),
                )
                self.instance_mgr.record_installed_mod(
                    instance_id,
                    dep_chosen["filename"],
                    {
                        "source": source,
                        "project_id": dep_id,
                        "slug": dep_det.get("slug", ""),
                        "project_url": dep_det.get("url", ""),
                        "project_name": dep_det.get("title", dep_chosen["filename"]),
                        "version_id": dep_chosen["id"],
                        "version_number": dep_chosen["version_number"],
                        "icon_url": dep_det.get("icon_url", ""),
                        "author": dep_det.get("author", ""),
                        "sha1": dep_chosen.get("sha1") or actual_sha1,
                        "update_available": None,
                    },
                )
                with dep_lock:
                    already_ids.add(dep_id)
                    already_keys.update(dep_keys)
                return dep_det.get("title", dep_chosen["filename"]), list(dep_chosen.get("dependencies", []))

        depth = 0
        while wave and depth < 6:
            depth += 1
            if cancel_event is not None and cancel_event.is_set():
                raise InterruptedError("Установка отменена.")
            next_wave_raw: list[str] = []
            max_w = min(6, len(wave))
            with concurrent.futures.ThreadPoolExecutor(max_workers=max_w) as pool:
                futures = [pool.submit(_install_one_dep, pid) for pid in wave]
                for fut in concurrent.futures.as_completed(futures):
                    try:
                        title, sub_deps = fut.result()
                        if title:
                            installed_deps.append(title)
                        next_wave_raw.extend(sub_deps)
                    except InterruptedError:
                        raise
                    except Exception:
                        pass

            next_wave: list[str] = []
            for raw_sub in next_wave_raw:
                pid = str(raw_sub or "").strip()
                vkey = f"{source}:{pid}"
                with dep_lock:
                    if not pid or pid in already_ids or vkey in visited or pid in next_wave:
                        continue
                    visited.add(vkey)
                next_wave.append(pid)
            wave = next_wave

        return installed_deps

    def _download_file(
        self,
        url: str,
        dest: Path,
        cancel_event: Any = None,
        expected_sha1: str = "",
    ) -> str:
        exp = (expected_sha1 or "").strip().lower()
        if exp and dest.is_file():
            try:
                existing_digest = sha1_file(dest).lower()
                if existing_digest == exp:
                    return existing_digest
            except Exception:
                pass
        with self._get_session().get(url, stream=True, headers={"User-Agent": USER_AGENT}, timeout=30) as resp:
            resp.raise_for_status()
            tmp = dest.with_suffix(dest.suffix + ".part")
            h = hashlib.sha1()
            with tmp.open("wb") as fh:
                for chunk in resp.iter_content(chunk_size=262144):
                    if cancel_event is not None and cancel_event.is_set():
                        fh.close()
                        tmp.unlink(missing_ok=True)
                        raise InterruptedError("Скачивание отменено.")
                    if chunk:
                        fh.write(chunk)
                        h.update(chunk)
            digest = h.hexdigest()
            if exp and digest.lower() != exp:
                tmp.unlink(missing_ok=True)
                raise ValueError(f"Ошибка контрольной суммы SHA-1 для {dest.name}")
            tmp.replace(dest)
            return digest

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
                resp = self._get_session().post(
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

        # 2. Check tracked CurseForge mods in parallel
        cf_mods = [m for m in mods if m["source"] == "curseforge" and m.get("project_id")]
        if cf_mods:
            def _check_one_cf(m: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any] | None]:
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
                        return m, {
                            "source": "curseforge",
                            "project_id": m["project_id"],
                            "version_id": latest["id"],
                            "version_number": latest["version_number"],
                            "filename": latest["filename"],
                            "url": latest["url"],
                            "sha1": latest.get("sha1", ""),
                        }
                return m, None

            with concurrent.futures.ThreadPoolExecutor(max_workers=min(6, len(cf_mods))) as pool:
                for fut in concurrent.futures.as_completed([pool.submit(_check_one_cf, m) for m in cf_mods]):
                    try:
                        m_item, upd = fut.result()
                        if upd is not None:
                            rec = db["mods"].get(m_item["base_filename"], {})
                            rec["update_available"] = upd
                            db["mods"][m_item["base_filename"]] = rec
                            updates.append({"mod": m_item["base_filename"], **upd})
                        elif m_item["base_filename"] in db["mods"]:
                            db["mods"][m_item["base_filename"]]["update_available"] = None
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
                resp = self._get_session().post(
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
        """Download and apply all pending mod updates for an instance concurrently."""
        mods = [m for m in self.instance_mgr.list_installed_mods(instance_id) if m.get("update_available")]
        if not mods:
            return {
                "updated_count": 0,
                "updated": [],
                "mods": self.instance_mgr.list_installed_mods(instance_id),
            }

        mc_dir = self.instance_mgr.get_mc_dir(instance_id)
        mods_dir = mc_dir / "mods"
        inst_dir = Path(self.instance_mgr.get_instance(instance_id)["path"])
        updated_names: list[str] = []

        if progress_cb:
            progress_cb(f"Загрузка обновлений (0/{len(mods)})...")

        def _update_one(m: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any], str]:
            upd = m["update_available"]
            was_enabled = m["enabled"]
            old_path = mods_dir / m["filename"]
            new_filename = upd["filename"] if was_enabled else f"{upd['filename']}.disabled"
            dest = mods_dir / new_filename
            actual_sha1 = self._download_file(upd["url"], dest, expected_sha1=upd.get("sha1", ""))
            if old_path.exists() and old_path != dest:
                old_path.unlink(missing_ok=True)
            return m, upd, actual_sha1

        results: list[tuple[dict[str, Any], dict[str, Any], str]] = []
        done = 0
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(6, len(mods))) as pool:
            for fut in concurrent.futures.as_completed([pool.submit(_update_one, m) for m in mods]):
                m_item, upd, actual_sha1 = fut.result()
                results.append((m_item, upd, actual_sha1))
                done += 1
                if progress_cb:
                    progress_cb(f"Обновление ({done}/{len(mods)}): {m_item['project_name']}...")

        with self.instance_mgr._get_db_lock(str(inst_dir)):
            db = self.instance_mgr._load_mods_db(inst_dir)
            for m, upd, actual_sha1 in results:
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
                    "sha1": upd.get("sha1") or actual_sha1,
                    "update_available": None,
                }
                updated_names.append(m["project_name"])
            self.instance_mgr._save_mods_db(inst_dir, db)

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

    def _jar_supports_loader(self, jar_path: Path, target_loader: str) -> bool:
        """Check whether an existing mod archive already contains manifests for target_loader."""
        if not jar_path.is_file():
            return False
        tl = target_loader.lower()
        try:
            with zipfile.ZipFile(jar_path, "r") as zf:
                names = set(zf.namelist())
                if tl == "fabric":
                    return "fabric.mod.json" in names
                if tl == "quilt":
                    return "quilt.mod.json" in names or "fabric.mod.json" in names
                if tl == "forge":
                    return "META-INF/mods.toml" in names or "mcmod.info" in names
                if tl == "neoforge":
                    return "META-INF/neoforge.mods.toml" in names or "META-INF/mods.toml" in names
        except Exception:
            pass
        return False

    def _find_best_cross_source_version(
        self,
        clean_name: str,
        orig_keys: set[str],
        mc: str,
        tloader: str,
        preferred_order: tuple[str, ...] = ("modrinth", "curseforge"),
    ) -> tuple[dict[str, Any], dict[str, Any]] | None:
        if not clean_name:
            return None
        for src in preferred_order:
            try:
                if src == "modrinth":
                    res = self._search_modrinth(
                        query=clean_name,
                        project_type="mod",
                        mc_version=mc,
                        loader=tloader,
                        category="",
                        sort="relevance",
                        offset=0,
                        limit=6,
                    )
                else:
                    res = self._search_curseforge(
                        query=clean_name,
                        project_type="mod",
                        mc_version=mc,
                        loader=tloader,
                        category="",
                        sort="relevance",
                        offset=0,
                        limit=6,
                    )
                for hit in res.get("hits", []):
                    hit_keys = set(_mod_identity_keys(hit.get("title", ""), hit.get("slug", ""), hit.get("author", "")))
                    if orig_keys & hit_keys:
                        det = self.get_project_details(src, str(hit["id"]), mc_version=mc, loader=tloader)
                        if det.get("versions"):
                            return det, det["versions"][0]
            except Exception:
                continue
        return None

    def plan_loader_migration(
        self,
        instance_id: str,
        target_loader: str,
        target_mc_version: str = "",
        progress_cb: Callable[[str, int, int], None] | None = None,
    ) -> dict[str, Any]:
        """Inspect installed mods and find compatible versions/ports for target_loader & MC version."""
        inst = self.instance_mgr.get_instance(instance_id)
        from_loader = (inst.get("loader") or "vanilla").lower()
        from_mc = inst.get("mc_version") or ""
        tloader = (target_loader or "forge").lower()
        mc = (target_mc_version or from_mc).strip()

        # Enrich untracked local JARs once so Modrinth IDs are known if possible
        try:
            self.enrich_instance_mods(instance_id, force=False)
        except Exception:
            pass

        mods = self.instance_mgr.list_installed_mods(instance_id)
        mc_dir = self.instance_mgr.get_mc_dir(instance_id)
        mods_dir = mc_dir / "mods"
        total = len(mods)

        # Smart cross-loader port replacements for common loader-exclusive mods
        port_aliases: dict[tuple[str, str], list[tuple[str, str]]] = {
            ("sodium", "forge"): [("modrinth", "sk9rgfiA")],       # Embeddium
            ("sodium", "neoforge"): [("modrinth", "sk9rgfiA")],
            ("iris", "forge"): [("curseforge", "581495")],         # Oculus
            ("iris", "neoforge"): [("curseforge", "581495")],
            ("fabricapi", "forge"): [("modrinth", "Aqlf1Shp")],    # Forgified Fabric API
            ("fabricapi", "neoforge"): [("modrinth", "Aqlf1Shp")],
            ("embeddium", "fabric"): [("modrinth", "AANobbMI")],   # Sodium
            ("oculus", "fabric"): [("modrinth", "YL57xq9U")],      # Iris Shaders
        }

        done_count = 0
        count_lock = threading.Lock()

        def inspect_one(m: dict[str, Any]) -> dict[str, Any]:
            nonlocal done_count
            fn = m["filename"]
            src = m.get("source", "local")
            pid = str(m.get("project_id") or "")
            pname = m.get("project_name") or m["base_filename"].replace(".jar", "")
            slug = m.get("slug") or ""

            clean_title = re.sub(r"\s*[\(\[].*?[\)\]]\s*", " ", pname)
            clean_title = _LOADER_TAG_RE.sub(" ", clean_title)
            clean_title = re.sub(r"[-_+](?:v?\d[\d.+a-z-]*|mc[\d.]+).*$", "", clean_title, flags=re.IGNORECASE).strip(" -_")
            orig_keys = set(_mod_identity_keys(pname, slug, m.get("author", "")))
            if not orig_keys and clean_title:
                orig_keys.update(_mod_identity_keys(clean_title, slug, ""))

            base_row: dict[str, Any] = {
                "filename": fn,
                "base_filename": m["base_filename"],
                "enabled": bool(m.get("enabled", True)),
                "project_name": pname,
                "icon_url": m.get("icon_url") or "",
                "current_source": src,
                "current_version": m.get("version_number") or m["base_filename"],
                "status": "missing",
                "selected": False,
                "note": "",
            }

            try:
                jar_path = mods_dir / fn
                if tloader != "vanilla" and mc == from_mc and self._jar_supports_loader(jar_path, tloader):
                    base_row["status"] = "compatible"
                    base_row["note"] = f"Файл уже поддерживает {tloader}"
                    return base_row

                if tloader == "vanilla":
                    return base_row

                # 1. Check same project on its current source
                chosen_det = None
                chosen_ver = None
                if src in ("modrinth", "curseforge") and pid:
                    try:
                        det = self.get_project_details(src, pid, mc_version=mc, loader=tloader)
                        if det.get("versions"):
                            chosen_det = det
                            chosen_ver = det["versions"][0]
                    except Exception:
                        pass

                # 2. Check alternate platform & search by name/slug
                if chosen_ver is None:
                    alt_order = ("curseforge", "modrinth") if src == "modrinth" else ("modrinth", "curseforge")
                    found = self._find_best_cross_source_version(clean_title or slug, orig_keys, mc, tloader, preferred_order=alt_order)
                    if found:
                        chosen_det, chosen_ver = found

                # 3. Check known cross-loader port replacements (Sodium <-> Embeddium, etc.)
                if chosen_ver is None:
                    norm_tok = re.sub(r"[^a-z0-9]", "", (slug or clean_title).lower())
                    for p_src, p_id in port_aliases.get((norm_tok, tloader), []):
                        try:
                            det = self.get_project_details(p_src, p_id, mc_version=mc, loader=tloader)
                            if det.get("versions"):
                                chosen_det = det
                                chosen_ver = det["versions"][0]
                                base_row["note"] = f"Аналог для {tloader}: {det.get('title', '')}"
                                break
                        except Exception:
                            continue

                if chosen_det and chosen_ver:
                    base_row.update(
                        {
                            "status": "ready",
                            "selected": True,
                            "target_source": chosen_det["source"],
                            "target_project_id": str(chosen_det["id"]),
                            "target_project_name": chosen_det.get("title") or pname,
                            "target_slug": chosen_det.get("slug") or slug,
                            "target_url": chosen_det.get("url") or "",
                            "target_icon_url": chosen_det.get("icon_url") or base_row["icon_url"],
                            "target_author": chosen_det.get("author") or m.get("author", ""),
                            "target_version_id": str(chosen_ver["id"]),
                            "target_version_number": chosen_ver.get("version_number") or chosen_ver.get("name") or "",
                            "target_filename": chosen_ver["filename"],
                            "target_download_url": chosen_ver["url"],
                            "target_sha1": chosen_ver.get("sha1") or "",
                            "target_dependencies": chosen_ver.get("dependencies") or [],
                        }
                    )
            finally:
                with count_lock:
                    done_count += 1
                    if progress_cb:
                        progress_cb(f"Поиск под {tloader}: {pname}", done_count, max(1, total))

            return base_row

        items: list[dict[str, Any]] = []
        if mods:
            with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
                items = list(pool.map(inspect_one, mods))

        ready_cnt = sum(1 for x in items if x["status"] == "ready")
        comp_cnt = sum(1 for x in items if x["status"] == "compatible")
        miss_cnt = sum(1 for x in items if x["status"] == "missing")
        return {
            "instance_id": instance_id,
            "from_loader": from_loader,
            "target_loader": tloader,
            "from_mc": from_mc,
            "target_mc": mc,
            "items": items,
            "summary": {"ready": ready_cnt, "compatible": comp_cnt, "missing": miss_cnt, "total": total},
        }

    def apply_loader_migration(
        self,
        instance_id: str,
        target_loader: str,
        target_mc_version: str = "",
        selected_items: list[dict[str, Any]] | None = None,
        disable_unmatched: bool = True,
        all_items: list[dict[str, Any]] | None = None,
        progress_cb: Callable[[str, int, int], None] | None = None,
        cancel_event: Any = None,
    ) -> dict[str, Any]:
        """Apply mod replacements/disables for target_loader inside instance."""
        mc_dir = self.instance_mgr.get_mc_dir(instance_id)
        mods_dir = mc_dir / "mods"
        mods_dir.mkdir(parents=True, exist_ok=True)
        inst_dir = self.instance_mgr.get_instance_dir(instance_id)
        tloader = (target_loader or "forge").lower()
        cur_inst = self.instance_mgr.get_instance(instance_id)
        eff_mc = (target_mc_version or cur_inst.get("mc_version") or "").strip()
        if (cur_inst.get("loader") or "").lower() != tloader or (eff_mc and cur_inst.get("mc_version") != eff_mc):
            self.instance_mgr.update_instance(instance_id, {"loader": tloader, "mc_version": eff_mc})

        chosen = [it for it in (selected_items or []) if it.get("target_download_url") and it.get("target_filename")]
        total_steps = max(1, len(chosen))
        migrated_count = 0
        disabled_count = 0
        deps_to_install: list[tuple[str, str]] = []  # (source, project_id)

        def _migrate_one(it: dict[str, Any]) -> tuple[dict[str, Any], str]:
            if cancel_event is not None and cancel_event.is_set():
                raise InterruptedError("Перенос прерван.")
            old_filename = it.get("filename", "")
            was_enabled = bool(it.get("enabled", True))
            new_base = it["target_filename"]
            dest_name = new_base if was_enabled else f"{new_base}.disabled"
            dest = mods_dir / dest_name
            actual_sha1 = self._download_file(
                it["target_download_url"],
                dest,
                cancel_event=cancel_event,
                expected_sha1=it.get("target_sha1", ""),
            )
            if old_filename and old_filename != dest_name:
                old_path = mods_dir / old_filename
                if old_path.exists():
                    old_path.unlink(missing_ok=True)
            return it, actual_sha1

        migrated_results: list[tuple[dict[str, Any], str]] = []
        if chosen:
            if progress_cb:
                progress_cb(f"Скачивание модов (0/{total_steps})...", 0, total_steps)
            done_m = 0
            with concurrent.futures.ThreadPoolExecutor(max_workers=min(6, len(chosen))) as pool:
                for fut in concurrent.futures.as_completed([pool.submit(_migrate_one, it) for it in chosen]):
                    it_res, actual_sha1 = fut.result()
                    migrated_results.append((it_res, actual_sha1))
                    done_m += 1
                    if progress_cb:
                        progress_cb(
                            f"Скачивание {it_res.get('target_project_name', it_res.get('project_name', ''))}...",
                            done_m,
                            total_steps,
                        )

        with self.instance_mgr._get_db_lock(str(inst_dir)):
            db = self.instance_mgr._load_mods_db(inst_dir)
            for it, actual_sha1 in migrated_results:
                old_filename = it.get("filename", "")
                old_base = it.get("base_filename") or old_filename
                new_base = it["target_filename"]
                db["mods"].pop(old_filename, None)
                db["mods"].pop(old_base, None)
                db["mods"][new_base] = {
                    "source": it.get("target_source", "modrinth"),
                    "project_id": str(it.get("target_project_id", "")),
                    "slug": it.get("target_slug", ""),
                    "project_url": it.get("target_url", ""),
                    "project_name": it.get("target_project_name") or it.get("project_name", new_base),
                    "version_id": str(it.get("target_version_id", "")),
                    "version_number": it.get("target_version_number", ""),
                    "icon_url": it.get("target_icon_url") or it.get("icon_url", ""),
                    "author": it.get("target_author", ""),
                    "sha1": it.get("target_sha1") or actual_sha1,
                    "update_available": None,
                }
                migrated_count += 1
                for dep_id in it.get("target_dependencies") or []:
                    deps_to_install.append((it.get("target_source", "modrinth"), str(dep_id)))
            self.instance_mgr._save_mods_db(inst_dir, db)

        # Disable missing/unselected old incompatible mods so Minecraft does not crash on boot
        selected_old = {it.get("filename") for it in chosen}
        if disable_unmatched and all_items:
            for it in all_items:
                fn = it.get("filename", "")
                if not fn or fn in selected_old or it.get("status") == "compatible":
                    continue
                if fn.endswith(".jar"):
                    src_p = mods_dir / fn
                    dst_p = mods_dir / f"{fn}.disabled"
                    if src_p.is_file():
                        if dst_p.exists():
                            dst_p.unlink()
                        src_p.rename(dst_p)
                        disabled_count += 1

        # Install missing required dependencies on new loader concurrently
        deps_installed: list[str] = []
        if deps_to_install and tloader != "vanilla":
            inst_now = self.instance_mgr.get_instance(instance_id)
            if target_mc_version:
                inst_now = {**inst_now, "mc_version": target_mc_version, "loader": tloader}
            by_src: dict[str, list[str]] = {}
            for d_src, d_pid in deps_to_install:
                by_src.setdefault(d_src, []).append(d_pid)
            visited_deps: set[str] = set()
            for d_src, pids in by_src.items():
                deps_installed.extend(
                    self._install_dependencies_bfs(
                        instance_id=instance_id,
                        inst=inst_now,
                        source=d_src,
                        initial_dep_ids=pids,
                        visited=visited_deps,
                        cancel_event=cancel_event,
                    )
                )

        return {
            "migrated_count": migrated_count,
            "disabled_count": disabled_count,
            "deps_installed": deps_installed,
            "mods": self.instance_mgr.list_installed_mods(instance_id),
        }

    # ---- Mod Health: Duplicate / Dependency / Loader Conflict Checker ----

    def _read_jar_health(self, jar_path: Path) -> dict[str, Any]:
        import io
        import tomllib

        info: dict[str, Any] = {
            "filename": jar_path.name,
            "name": jar_path.stem,
            "root_ids": [],
            "provided_ids": set(),
            "loaders": set(),
            "required_deps": set(),
        }

        def scan_zip_bytes(zf: zipfile.ZipFile, is_root: bool) -> None:
            names = set(zf.namelist())
            if "fabric.mod.json" in names:
                info["loaders"].add("fabric")
                try:
                    data = json.loads(zf.read("fabric.mod.json").decode("utf-8", errors="ignore"))
                    mid = str(data.get("id") or "").strip().lower()
                    if mid:
                        info["provided_ids"].add(mid)
                        if is_root:
                            info["root_ids"].append(mid)
                            if data.get("name"):
                                info["name"] = str(data["name"])
                    for p in data.get("provides") or []:
                        info["provided_ids"].add(str(p).strip().lower())
                    if is_root and isinstance(data.get("depends"), dict):
                        for dep_id in data["depends"].keys():
                            info["required_deps"].add(str(dep_id).strip().lower())
                except Exception:
                    pass
            if "quilt.mod.json" in names:
                info["loaders"].add("quilt")
                try:
                    data = json.loads(zf.read("quilt.mod.json").decode("utf-8", errors="ignore"))
                    ql = data.get("quilt_loader") or {}
                    qid = str(ql.get("id") or "").strip().lower()
                    if qid:
                        info["provided_ids"].add(qid)
                        if is_root and qid not in info["root_ids"]:
                            info["root_ids"].append(qid)
                    for prov in ql.get("provides") or []:
                        pid = prov.get("id") if isinstance(prov, dict) else prov
                        if pid:
                            info["provided_ids"].add(str(pid).strip().lower())
                    if is_root:
                        for dep in ql.get("depends") or []:
                            did = dep.get("id") if isinstance(dep, dict) else dep
                            if isinstance(dep, dict) and dep.get("optional"):
                                continue
                            if did:
                                info["required_deps"].add(str(did).strip().lower())
                except Exception:
                    pass
            for toml_path, ldr_name in (("META-INF/neoforge.mods.toml", "neoforge"), ("META-INF/mods.toml", "forge")):
                if toml_path in names:
                    info["loaders"].add(ldr_name)
                    try:
                        parsed = tomllib.loads(zf.read(toml_path).decode("utf-8", errors="ignore"))
                        mod_ids_here: list[str] = []
                        for mod in parsed.get("mods", []) or []:
                            mid = str(mod.get("modId") or "").strip().lower()
                            if mid:
                                info["provided_ids"].add(mid)
                                mod_ids_here.append(mid)
                                if is_root and mid not in info["root_ids"]:
                                    info["root_ids"].append(mid)
                                    if mod.get("displayName"):
                                        info["name"] = str(mod["displayName"])
                        if is_root:
                            deps_tbl = parsed.get("dependencies") or {}
                            for owner_id, dep_list in deps_tbl.items():
                                if not isinstance(dep_list, list):
                                    continue
                                for dep in dep_list:
                                    if not isinstance(dep, dict):
                                        continue
                                    is_req = dep.get("mandatory") is True or str(dep.get("type") or "").lower() == "required"
                                    did = str(dep.get("modId") or "").strip().lower()
                                    if is_req and did:
                                        info["required_deps"].add(did)
                    except Exception:
                        pass

            # Scan nested Jar-in-Jar (META-INF/jars/*.jar) so bundled libs count as provided
            if is_root:
                for n in names:
                    if n.startswith("META-INF/jars/") and n.endswith(".jar"):
                        try:
                            raw_inner = zf.read(n)
                            with zipfile.ZipFile(io.BytesIO(raw_inner), "r") as inner_zf:
                                scan_zip_bytes(inner_zf, False)
                        except Exception:
                            pass

        try:
            with zipfile.ZipFile(jar_path, "r") as zf:
                scan_zip_bytes(zf, True)
        except Exception:
            pass
        return info

    def check_instance_mod_health(self, instance_id: str) -> dict[str, Any]:
        """Inspect enabled JARs in mods/ for duplicate IDs, loader mismatches, and missing dependencies."""
        inst = self.instance_mgr.get_instance(instance_id)
        loader = (inst.get("loader") or "vanilla").lower()
        mc_dir = self.instance_mgr.get_mc_dir(instance_id)
        mods_dir = mc_dir / "mods"
        jars = sorted(p for p in mods_dir.iterdir() if p.is_file() and p.name.endswith(".jar")) if mods_dir.is_dir() else []

        builtins = {
            "minecraft", "java", "fmlcore", "javafml", "lowcodefml", "mclanguage",
            "forge", "neoforge", "fabricloader", "quilt_loader", "mixinextras",
        }
        scanned = [self._read_jar_health(p) for p in jars]

        provided_all: set[str] = set(builtins)
        mod_id_files: dict[str, list[str]] = {}
        for item in scanned:
            provided_all.update(item["provided_ids"])
            for mid in item["root_ids"]:
                if mid not in builtins:
                    mod_id_files.setdefault(mid, []).append(item["filename"])

        has_connector = bool({"connector", "sinytra_connector"} & provided_all)
        has_fabric_api = bool({"fabric-api", "fabric", "quilted_fabric_api", "forgified_fabric_api"} & provided_all)

        duplicates = [{"mod_id": mid, "files": files} for mid, files in sorted(mod_id_files.items()) if len(files) > 1]

        loader_mismatch: list[dict[str, Any]] = []
        if loader != "vanilla":
            for item in scanned:
                ldrs = item["loaders"]
                if not ldrs:
                    continue
                ok = loader in ldrs
                if loader == "quilt" and "fabric" in ldrs:
                    ok = True
                if loader == "neoforge" and "forge" in ldrs and len(ldrs) == 1:
                    ok = True
                if loader == "forge" and has_connector and "fabric" in ldrs:
                    ok = True
                if not ok:
                    loader_mismatch.append(
                        {
                            "filename": item["filename"],
                            "name": item["name"],
                            "jar_loaders": sorted(ldrs),
                            "expected_loader": loader,
                        }
                    )

        missing_map: dict[str, list[str]] = {}
        for item in scanned:
            for dep in item["required_deps"]:
                if dep in provided_all or dep in item["provided_ids"]:
                    continue
                norm_dep = dep
                if loader in ("fabric", "quilt") and (dep == "fabric" or re.fullmatch(r"fabric-[a-z0-9-]+-v\d+", dep)):
                    if has_fabric_api:
                        continue
                    norm_dep = "fabric-api"
                missing_map.setdefault(norm_dep, [])
                if item["name"] not in missing_map[norm_dep]:
                    missing_map[norm_dep].append(item["name"])

        missing = [{"dep_id": k, "required_by": v} for k, v in sorted(missing_map.items())]
        return {
            "total_jars": len(jars),
            "loader": loader,
            "mc_version": inst.get("mc_version", ""),
            "duplicates": duplicates,
            "loader_mismatch": loader_mismatch,
            "missing": missing,
        }

    def install_missing_dependencies(
        self,
        instance_id: str,
        dep_ids: list[str],
        progress_cb: Callable[[str], None] | None = None,
    ) -> dict[str, Any]:
        """Search and install missing mod dependencies by mod ID on Modrinth / CurseForge."""
        inst = self.instance_mgr.get_instance(instance_id)
        mc = inst.get("mc_version", "")
        loader = (inst.get("loader") or "fabric").lower()

        known_mr_ids: dict[str, str] = {
            "fabric-api": "P7dR8mSH",
            "cloth-config": "9s6osm5g",
            "cloth_config": "9s6osm5g",
            "architectury": "lhGA9TYQ",
            "architectury-api": "lhGA9TYQ",
            "curios": "vvuO3ImH",
            "trinkets": "5aaWibi9",
            "geckolib": "8BmcQJ2H",
            "geckolib3": "8BmcQJ2H",
            "citadel": "10B5y58f",
            "yungsapi": "Ua7DFN59",
            "midnightlib": "codAaoxh",
            "fzzy_config": "hYTYd114",
            "placeholder-api": "eXts2L7r",
            "modmenu": "mOgUt4GM",
            "balm": "MBAkmtvl",
            "bookshelf": "uy4Cnpcm",
            "puzzleslib": "QAGBst4M",
            "moonlight": "twkfTQRg",
            "collective": "e0M1UDsY",
            "yet_another_config_lib_v3": "1eAoo2KR",
            "iceberg": "5faXoLqX",
        }

        installed: list[str] = []
        failed: list[str] = []
        cleaned_deps: list[str] = []
        for dep in dep_ids:
            d_clean = str(dep or "").strip().lower()
            if d_clean and d_clean not in cleaned_deps:
                cleaned_deps.append(d_clean)

        if not cleaned_deps:
            return {"installed": installed, "failed": failed}

        if progress_cb:
            progress_cb(f"Поиск и установка зависимостей ({len(cleaned_deps)})...")

        def _resolve_and_install_dep(d_clean: str) -> tuple[str, str | None]:
            pid = known_mr_ids.get(d_clean)
            src = "modrinth" if pid else ""

            if not pid:
                try:
                    res = self._search_modrinth(query=d_clean, project_type="mod", mc_version=mc, loader=loader, category="", sort="downloads", offset=0, limit=5)
                    d_norm = re.sub(r"[^a-z0-9]", "", d_clean)
                    for hit in res.get("hits", []):
                        sl_norm = re.sub(r"[^a-z0-9]", "", (hit.get("slug") or "").lower())
                        t_norm = _norm_key(hit.get("title") or "")
                        if sl_norm == d_norm or t_norm == d_norm or d_norm in sl_norm:
                            src, pid = "modrinth", str(hit["id"])
                            break
                except Exception:
                    pass

            if not pid:
                try:
                    cf_res = self._search_curseforge(query=d_clean, project_type="mod", mc_version=mc, loader=loader, category="", sort="downloads", offset=0, limit=5)
                    d_norm = re.sub(r"[^a-z0-9]", "", d_clean)
                    for hit in cf_res.get("hits", []):
                        sl_norm = re.sub(r"[^a-z0-9]", "", (hit.get("slug") or "").lower())
                        if sl_norm == d_norm or d_norm in sl_norm:
                            src, pid = "curseforge", str(hit["id"])
                            break
                except Exception:
                    pass

            if src and pid:
                try:
                    r = self.install_content(instance_id=instance_id, source=src, project_id=pid, project_type="mod", install_deps=True, progress_cb=progress_cb)
                    return d_clean, (r.get("installed") or d_clean)
                except Exception:
                    pass
            return d_clean, None

        with concurrent.futures.ThreadPoolExecutor(max_workers=min(6, len(cleaned_deps))) as pool:
            for fut in concurrent.futures.as_completed([pool.submit(_resolve_and_install_dep, d) for d in cleaned_deps]):
                d_clean, inst_name = fut.result()
                if inst_name:
                    installed.append(inst_name)
                else:
                    failed.append(d_clean)

        return {"installed": installed, "failed": failed}
