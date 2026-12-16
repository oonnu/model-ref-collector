from __future__ import annotations

from ..http import get_json
from ..models import ImageResult
from .base import Source

API = "https://pixabay.com/api/"


class PixabaySource(Source):
    """Pixabay: free images under the Pixabay Content License. Needs PIXABAY_API_KEY."""

    name = "pixabay"
    key_env = "PIXABAY_API_KEY"
    signup_url = "https://pixabay.com/api/docs/"

    def search(self, query: str, limit: int) -> list[ImageResult]:
        data = get_json(API, {"key": self.api_key, "q": query[:100], "image_type": "photo",
                              "per_page": max(3, min(200, limit)), "safesearch": "true"})
        out: list[ImageResult] = []
        for it in data.get("hits", []):
            out.append(ImageResult(
                source=self.name,
                id=str(it["id"]),
                download_url=it.get("largeImageURL") or it.get("webformatURL", ""),
                page_url=it.get("pageURL", ""),
                width=it.get("imageWidth"),
                height=it.get("imageHeight"),
                title=it.get("tags", ""),
                creator=it.get("user", ""),
                license="Pixabay Content License",
                license_url="https://pixabay.com/service/license-summary/",
                tags=[t.strip() for t in (it.get("tags") or "").split(",") if t.strip()],
            ))
        return out[:limit]
