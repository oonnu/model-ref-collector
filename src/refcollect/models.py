from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass
class ImageResult:
    """One candidate image returned by a source."""

    source: str
    id: str
    download_url: str
    page_url: str
    width: int | None = None
    height: int | None = None
    title: str = ""
    creator: str = ""
    creator_url: str = ""
    license: str = ""
    license_url: str = ""
    tags: list[str] = field(default_factory=list)
    #: URL the source asks us to ping when the image is downloaded (Unsplash guideline)
    track_url: str = ""

    @property
    def key(self) -> str:
        return f"{self.source}:{self.id}"

    def attribution(self) -> str:
        who = self.creator or "Unknown"
        lic = self.license or "see source"
        title = f'"{self.title}" ' if self.title else ""
        return f"{title}by {who} on {self.source} ({lic}) - {self.page_url}"

    def to_dict(self) -> dict:
        d = asdict(self)
        d.pop("track_url", None)  # may contain an API key; never write it to disk
        return d
