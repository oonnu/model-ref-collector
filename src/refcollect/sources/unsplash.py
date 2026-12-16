from __future__ import annotations

from ..http import get_json
from ..models import ImageResult
from .base import Source

API = "https://api.unsplash.com/search/photos"


class UnsplashSource(Source):
    """Unsplash: free photos under the Unsplash License. Needs UNSPLASH_ACCESS_KEY."""

    name = "unsplash"
    key_env = "UNSPLASH_ACCESS_KEY"
    signup_url = "https://unsplash.com/developers"

    def search(self, query: str, limit: int) -> list[ImageResult]:
        out: list[ImageResult] = []
        page = 1
        while len(out) < limit and page <= 5:
            data = get_json(API, {"query": query, "per_page": min(30, limit), "page": page},
                            headers={"Authorization": f"Client-ID {self.api_key}",
                                     "Accept-Version": "v1"})
            items = data.get("results", [])
            for it in items:
                user = it.get("user") or {}
                out.append(ImageResult(
                    source=self.name,
                    id=str(it["id"]),
                    download_url=(it.get("urls") or {}).get("full", ""),
                    page_url=(it.get("links") or {}).get("html", ""),
                    width=it.get("width"),
                    height=it.get("height"),
                    title=it.get("alt_description") or it.get("description") or "",
                    creator=user.get("name") or "",
                    creator_url=(user.get("links") or {}).get("html", ""),
                    license="Unsplash License",
                    license_url="https://unsplash.com/license",
                    tags=[t.get("title", "") for t in it.get("tags") or []],
                    track_url=self._track(it),
                ))
            if not items or page >= (data.get("total_pages") or 1):
                break
            page += 1
        return out[:limit]

    def _track(self, it: dict) -> str:
        loc = (it.get("links") or {}).get("download_location", "")
        if not loc:
            return ""
        sep = "&" if "?" in loc else "?"
        return f"{loc}{sep}client_id={self.api_key}"
