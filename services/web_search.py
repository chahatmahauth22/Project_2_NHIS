"""services/web_search.py - free web search for the AI assistant (no key needed).

DuckDuckGo's plain-HTML page first, Wikipedia as a backup.  Blocking network calls:
run them from a background thread.
"""
from __future__ import annotations

import html
import json
import re
import urllib.parse
import urllib.request
from typing import Dict, List

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) NEXUS-Calculator/1.0"
TIMEOUT = 10

_CURRENT = re.compile(
    r"\b(today|tonight|latest|news|current(ly)?|right now|now|recent(ly)?|this (week|month|year)|live|score|"
    r"price of|rate of|weather|forecast|trending|who is the (current )?(president|prime minister|pm|ceo|cm|chief minister)|"
    r"result(s)?|release date|202[4-9]|203\d|stock|exchange rate|update)\b", re.I)


def looks_current(text: str) -> bool:
    """Questions that probably need fresh information from the internet."""
    return bool(_CURRENT.search(text or ""))


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s))).strip()


def parse_ddg(page: str, limit: int = 5) -> List[Dict[str, str]]:
    anchors = list(re.finditer(r'<a[^>]+class="[^"]*result__a[^"]*"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', page, re.S))
    out = []
    for i, m in enumerate(anchors):
        end = anchors[i + 1].start() if i + 1 < len(anchors) else len(page)
        sn = re.search(r'class="[^"]*result__snippet[^"]*"[^>]*>(.*?)</(?:a|td|div)>', page[m.end():end], re.S)
        url = m.group(1)
        q = urllib.parse.urlparse(html.unescape(url)).query
        if "uddg=" in q:
            url = urllib.parse.unquote(urllib.parse.parse_qs(q)["uddg"][0])
        elif url.startswith("//"):
            url = "https:" + url
        title, snippet = _clean(m.group(2)), _clean(sn.group(1)) if sn else ""
        if title and url.startswith("http") and "duckduckgo.com/y.js" not in url:
            out.append({"title": title, "snippet": snippet, "url": url})
        if len(out) >= limit:
            break
    return out


def _ddg(query: str, limit: int) -> List[Dict[str, str]]:
    data = urllib.parse.urlencode({"q": query}).encode()
    req = urllib.request.Request("https://html.duckduckgo.com/html/", data=data, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return parse_ddg(r.read().decode("utf-8", "replace"), limit)


def _wikipedia(query: str, limit: int) -> List[Dict[str, str]]:
    url = ("https://en.wikipedia.org/w/api.php?action=query&generator=search&gsrlimit=%d&prop=extracts"
           "&exintro=1&explaintext=1&exchars=600&format=json&gsrsearch=%s" % (limit, urllib.parse.quote(query)))
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=TIMEOUT) as r:
        pages = json.loads(r.read().decode("utf-8")).get("query", {}).get("pages", {})
    items = sorted(pages.values(), key=lambda p: p.get("index", 99))
    return [{"title": p["title"], "snippet": _clean(p.get("extract", ""))[:500],
             "url": "https://en.wikipedia.org/wiki/" + urllib.parse.quote(p["title"].replace(" ", "_"))} for p in items]


def search(query: str, limit: int = 5) -> List[Dict[str, str]]:
    """Top results as [{'title','snippet','url'}]; [] when nothing could be fetched."""
    query = re.sub(r"\s+", " ", query).strip()[:200]
    for engine in (_ddg, _wikipedia):
        try:
            res = engine(query, limit)
            if res:
                return res
        except Exception:
            continue
    return []


def as_context(results: List[Dict[str, str]]) -> str:
    return "\n".join(f"[{i}] {r['title']} ({urllib.parse.urlparse(r['url']).netloc}): {r['snippet']}"
                     for i, r in enumerate(results, 1))
