from __future__ import annotations

from .base import Source
from .openverse import OpenverseSource
from .pexels import PexelsSource
from .pixabay import PixabaySource
from .unsplash import UnsplashSource
from .wikimedia import WikimediaSource

ALL_SOURCES: dict[str, type[Source]] = {
    "openverse": OpenverseSource,
    "wikimedia": WikimediaSource,
    "pexels": PexelsSource,
    "unsplash": UnsplashSource,
    "pixabay": PixabaySource,
}

__all__ = ["ALL_SOURCES", "Source"]
