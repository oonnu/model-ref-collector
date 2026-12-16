from __future__ import annotations

import os
from abc import ABC, abstractmethod

from ..models import ImageResult


class Source(ABC):
    name: str = ""
    #: environment variable holding the API key; None means no key needed
    key_env: str | None = None
    signup_url: str = ""
    #: short warning shown in the GUI next to the source
    note: str = ""

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or (os.environ.get(self.key_env) if self.key_env else None)

    @property
    def available(self) -> bool:
        return self.key_env is None or bool(self.api_key)

    @abstractmethod
    def search(self, query: str, limit: int) -> list[ImageResult]:
        """Return up to ``limit`` results for ``query``."""
