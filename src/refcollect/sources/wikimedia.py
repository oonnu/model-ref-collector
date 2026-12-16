from __future__ import annotations

import re

from ..http import get_json
from ..models import ImageResult
from .base import Source

API = "https://commons.wikimedia.org/w/api.php"
_TAG = re.compile(r"<[^>]+>")


def _strip(html: str) -> str:
    return _TAG.sub("", html or "").strip()


class WikimediaSource(Source):
    """Wikimedia Commons: free-licensed media. No key needed."""

    name = "wikimedia"

    def search(self, query: str, limit: int) -> list[ImageResult]:
        data = get_json(API, {
            "action": "query", "format": "json", "formatversion": 2,
            "generator": "search", "gsrsearch": f"filetype:bitmap {query}",
            "gsrnamespace": 6, "gsrlimit": min(50, limit),
            "prop": "imageinfo", "iiprop": "url|size|extmetadata|mime",
        })
        pages = (data.get("query") or {}).get("pages") or []
        pages = sorted(pages, key=lambda p: p.get("index", 0))
        out: list[ImageResult] = []
        for p in pages:
            info = (p.get("imageinfo") or [{}])[0]
            if not info.get("mime", "").startswith("image/") or info.get("mime") == "image/svg+xml":
                continue
            meta = info.get("extmetadata") or {}
            val = lambda k: _strip((meta.get(k) or {}).get("value", ""))  # noqa: E731
            out.append(ImageResult(
                source=self.name,
                id=str(p.get("pageid")),
                download_url=info.get("url", ""),
                page_url=info.get("descriptionurl", ""),
                width=info.get("width"),
                height=info.get("height"),
                title=p.get("title", "").removeprefix("File:"),
                creator=val("Artist"),
                license=val("LicenseShortName"),
                license_url=val("LicenseUrl"),
            ))
        return out[:limit]
