from __future__ import annotations

from ..http import get_json
from ..models import ImageResult
from .base import Source

API = "https://serpapi.com/search.json"


class GoogleSource(Source):
    """Google Images results via SerpApi (Google's own Custom Search JSON API is closed to
    new customers and shuts down on 2027-01-01). Needs SERPAPI_API_KEY (free: 250 searches/month).

    Licenses of these images are unknown: use them as private modeling reference only.
    """

    name = "google"
    key_env = "SERPAPI_API_KEY"
    signup_url = "https://serpapi.com/users/sign_up"
    note = "저작권 불명: 개인 참고용으로만"

    def search(self, query: str, limit: int) -> list[ImageResult]:
        out: list[ImageResult] = []
        page = 0
        while len(out) < limit and page < 3:
            data = get_json(API, {"engine": "google_images", "q": query, "ijn": page,
                                  "safe": "active", "api_key": self.api_key})
            if data.get("error"):
                if not out and "hasn't returned any results" not in data["error"]:
                    raise RuntimeError(f"SerpApi: {data['error']}")
                break
            items = data.get("images_results") or []
            for it in items:
                if it.get("is_product"):
                    continue
                url = it.get("original") or ""
                out.append(ImageResult(
                    source=self.name,
                    id=str(it.get("related_content_id") or it.get("position") or url)[:60],
                    download_url=url,
                    page_url=it.get("link") or url,
                    width=it.get("original_width"),
                    height=it.get("original_height"),
                    title=it.get("title") or "",
                    creator=it.get("source") or "",
                    license="Unknown (personal reference only)",
                ))
            if not items:
                break
            page += 1
        return out[:limit]
