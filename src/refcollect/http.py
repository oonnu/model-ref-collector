"""Tiny stdlib HTTP helpers (no third-party dependencies)."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from . import __version__

USER_AGENT = f"refcollect/{__version__} (+https://github.com/oonnu/model-ref-collector)"


class HTTPError(RuntimeError):
    pass


def _request(url: str, params: dict | None, headers: dict | None, timeout: float) -> bytes:
    if params:
        url = f"{url}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **(headers or {})})
    last_err: Exception | None = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError as e:
            last_err = e
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(1.5 * (attempt + 1))
                continue
            raise HTTPError(f"{e.code} {e.reason} for {url}") from e
        except (urllib.error.URLError, TimeoutError) as e:
            last_err = e
            time.sleep(1.0 * (attempt + 1))
    raise HTTPError(f"request failed for {url}: {last_err}")


def get_json(url: str, params: dict | None = None, headers: dict | None = None,
             timeout: float = 20) -> Any:
    return json.loads(_request(url, params, headers, timeout).decode("utf-8"))


def get_bytes(url: str, headers: dict | None = None, timeout: float = 60) -> bytes:
    return _request(url, None, headers, timeout)
