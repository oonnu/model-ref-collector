from __future__ import annotations

from ..http import get_json
from ..models import ImageResult
from .base import Source

API = "https://api.openverse.org/v1/images/"


class OpenverseSource(Source):
    """Openverse: CC-licensed images aggregated from Flickr, Wikimedia, museums... No key needed."""

    name = "openverse"

    def search(self, query: str, limit: int) -> list[ImageResult]:
        out: list[ImageResult] = []
        page = 1
        while len(out) < limit and page <= 5:
            data = get_json(API, {"q": query, "page": page, "page_size": min(20, limit),
                                  "mature": "false"})
            items = data.get("results", [])
            for it in items:
                lic = (it.get("license") or "").upper()
                ver = it.get("license_version") or ""
                out.append(ImageResult(
                    source=self.name,
                    id=str(it["id"]),
                    download_url=it.get("url") or "",
                    page_url=it.get("foreign_landing_url") or it.get("url") or "",
                    width=it.get("width"),
                    height=it.get("height"),
                    title=it.get("title") or "",
                    creator=it.get("creator") or "",
                    creator_url=it.get("creator_url") or "",
                    license=f"CC {lic} {ver}".strip() if lic not in ("CC0", "PDM") else lic,
                    license_url=it.get("license_url") or "",
                    tags=[t.get("name", "") for t in it.get("tags") or []][:15],
                ))
            if not items or page >= (data.get("page_count") or 1):
                break
            page += 1
        return out[:limit]
