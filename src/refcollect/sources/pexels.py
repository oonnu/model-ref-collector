from __future__ import annotations

from ..http import get_json
from ..models import ImageResult
from .base import Source

API = "https://api.pexels.com/v1/search"


class PexelsSource(Source):
    """Pexels: free photos under the Pexels License. Needs PEXELS_API_KEY."""

    name = "pexels"
    key_env = "PEXELS_API_KEY"
    signup_url = "https://www.pexels.com/api/"

    def search(self, query: str, limit: int) -> list[ImageResult]:
        out: list[ImageResult] = []
        page = 1
        while len(out) < limit and page <= 5:
            data = get_json(API, {"query": query, "per_page": min(80, limit), "page": page},
                            headers={"Authorization": self.api_key or ""})
            photos = data.get("photos", [])
            for ph in photos:
                out.append(ImageResult(
                    source=self.name,
                    id=str(ph["id"]),
                    download_url=(ph.get("src") or {}).get("original", ""),
                    page_url=ph.get("url", ""),
                    width=ph.get("width"),
                    height=ph.get("height"),
                    title=ph.get("alt") or "",
                    creator=ph.get("photographer") or "",
                    creator_url=ph.get("photographer_url") or "",
                    license="Pexels License",
                    license_url="https://www.pexels.com/license/",
                ))
            if not photos or not data.get("next_page"):
                break
            page += 1
        return out[:limit]
