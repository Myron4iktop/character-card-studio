"""
wiki_suggest.py — suggestions for the "Paste a wiki URL" box.

GET /api/wiki/suggest?q=...

  "under"                                    -> wikis: Undertale Wiki (https://undertale.fandom.com/wiki/), ...
  "https://undertale.fandom.com/wiki/San"    -> pages: Sans, Sans/In Battle, Papyrus, ...
  "undertale.fandom.com"                     -> that wiki, ready for a page name

Wikis come from Fandom's own site search (services.fandom.com/unified-search, what fandom.com's search box uses;
undocumented, so a failure falls back to checking <q>.fandom.com directly). Pages come from the wiki's standard
MediaWiki opensearch API, which also works for Wikipedia and other MediaWiki sites.

Answers are cached for ten minutes: the box asks on every pause in typing.
"""
import re
import threading
import time
from urllib.parse import quote, unquote, urlparse

import requests
from flask import jsonify, request

UA = "CharacterCardStudio (+https://github.com/accipe1342/character-card-studio)"
TIMEOUT = 6
CACHE_S = 600
LIMIT = 8

_cache = {}
_lock = threading.Lock()


def _cached(key, fn):
    now = time.time()
    with _lock:
        hit = _cache.get(key)
        if hit and now - hit[0] < CACHE_S:
            return hit[1]
    value = fn()
    with _lock:
        if len(_cache) > 500:
            _cache.clear()
        _cache[key] = (now, value)
    return value


def _get_json(url, params):
    r = requests.get(url, params=params, headers={"User-Agent": UA, "Accept": "application/json"}, timeout=TIMEOUT)
    r.raise_for_status()
    return r.json()


def search_wikis(q):
    """Fandom wikis whose name matches q, the likeliest first."""
    needle = q.lower().strip()
    slug = re.sub(r"[^a-z0-9-]", "", needle.replace(" ", ""))
    found = []
    try:
        data = _get_json("https://services.fandom.com/unified-search/community-search",
                         {"query": q, "lang": "en", "limit": 25})
        for w in data.get("results") or []:
            url = str(w.get("url") or "").rstrip("/")
            host = urlparse(url).netloc
            if not host:
                continue
            found.append({"name": w.get("name") or host, "host": host, "url": url,
                          "pages": int(w.get("pageCount") or 0)})
    except Exception:
        found = []
    if not found and slug:
        # the search is unofficial: if it fails, at least recognise a wiki typed by its exact name
        try:
            info = _get_json(f"https://{slug}.fandom.com/api.php",
                             {"action": "query", "meta": "siteinfo", "format": "json"})
            general = (info.get("query") or {}).get("general") or {}
            found.append({"name": general.get("sitename") or f"{slug}.fandom.com", "host": f"{slug}.fandom.com",
                          "url": f"https://{slug}.fandom.com", "pages": 0})
        except Exception:
            pass

    def rank(w):
        sub = w["host"].split(".")[0]
        return (not sub.startswith(slug or needle), not w["name"].lower().startswith(needle), -w["pages"])

    found.sort(key=rank)
    out, seen = [], set()
    for w in found:
        if w["host"] in seen:
            continue
        seen.add(w["host"])
        detail = w["host"] + (f" · {w['pages']:,} pages" if w["pages"] else "")
        out.append({"kind": "wiki", "label": w["name"], "detail": detail, "value": f"https://{w['host']}/wiki/"})
        if len(out) >= LIMIT:
            break
    return out


def _api_paths(host):
    # Fandom serves the API at /api.php; Wikipedia and most other MediaWiki sites at /w/api.php
    return ["/api.php", "/w/api.php"] if host.endswith("fandom.com") else ["/w/api.php", "/api.php"]


def search_pages(base, prefix):
    """Page titles on one wiki starting like prefix (MediaWiki opensearch)."""
    host = urlparse(base).netloc
    for path in _api_paths(host):
        try:
            data = _get_json(f"https://{host}{path}",
                             {"action": "opensearch", "search": prefix, "limit": LIMIT, "namespace": 0,
                              "redirects": "resolve", "format": "json"})
        except Exception:
            continue
        titles = data[1] if isinstance(data, list) and len(data) > 1 else []
        urls = data[3] if isinstance(data, list) and len(data) > 3 else []
        out = []
        for i, title in enumerate(titles):
            url = urls[i] if i < len(urls) and urls[i] else f"{base}{quote(title.replace(' ', '_'))}"
            out.append({"kind": "page", "label": title, "detail": host, "value": url})
        return out
    return []


def suggest(q):
    q = (q or "").strip()
    if len(q) < 2:
        return []
    m = re.match(r"^(?:https?://)?([^/\s]+)/wiki/(.*)$", q, re.I)
    if m:
        host, page = m.group(1).lower(), unquote(m.group(2)).replace("_", " ").strip()
        if not page:
            return []
        return _cached(("page", host, page.lower()), lambda: search_pages(f"https://{host}/wiki/", page))
    m = re.match(r"^(?:https?://)?([a-z0-9-]+(?:\.[a-z0-9-]+)+)/?$", q, re.I)
    if m:
        host = m.group(1).lower()
        if host.endswith(".fandom.com") or host.endswith(".wikipedia.org"):
            return [{"kind": "wiki", "label": host, "detail": "type a page name next", "value": f"https://{host}/wiki/"}]
        return []
    if q.lower().startswith(("http:", "https:")):
        return []
    return _cached(("wiki", q.lower()), lambda: search_wikis(q))


def register_wiki_suggest(app):
    @app.get("/api/wiki/suggest")
    def api_wiki_suggest():
        try:
            return jsonify({"suggestions": suggest(request.args.get("q", ""))[:LIMIT]})
        except Exception as e:      # suggestions are a convenience: never an error the user has to deal with
            return jsonify({"suggestions": [], "error": str(e)})
