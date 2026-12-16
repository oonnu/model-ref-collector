"""Search sources, filter, download, dedupe and record attribution."""

from __future__ import annotations

import hashlib
import json
import re
import sys
import threading
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterable

from .http import get_bytes
from .models import ImageResult
from .sources.base import Source

# Reference-sheet views. Each view expands into the search phrase appended to the query.
VIEWS: dict[str, str] = {
    "front": "front view",
    "side": "side view profile",
    "back": "back view from behind",
    "three-quarter": "three quarter view",
    "top": "top view from above",
    "closeup": "close-up detail",
    "pose": "full body pose",
}
VIEW_ALIASES = {
    "정면": "front", "앞": "front",
    "측면": "side", "옆": "side", "profile": "side",
    "후면": "back", "뒤": "back", "rear": "back",
    "3/4": "three-quarter", "34": "three-quarter", "반측면": "three-quarter",
    "위": "top", "클로즈업": "closeup", "디테일": "closeup", "포즈": "pose",
}
PRESETS = {
    "turnaround": ["front", "side", "back", "three-quarter"],
    "basic": ["front", "side", "back"],
}

MAGIC = [
    (b"\xff\xd8\xff", ".jpg"),
    (b"\x89PNG\r\n\x1a\n", ".png"),
    (b"GIF8", ".gif"),
    (b"RIFF", ".webp"),  # checked further below
]

MANIFEST = "manifest.json"


def normalize_view(v: str) -> str:
    v = v.strip().lower()
    return VIEW_ALIASES.get(v, v)


def expand_views(views: Iterable[str]) -> list[str]:
    out: list[str] = []
    for v in views:
        v = normalize_view(v)
        for item in PRESETS.get(v, [v]):
            if item not in out:
                out.append(item)
    return out


def slugify(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).strip().lower()
    text = re.sub(r"[^\w\s-]", "", text)
    return re.sub(r"[\s_-]+", "-", text).strip("-") or "query"


def detect_ext(data: bytes) -> str | None:
    for sig, ext in MAGIC:
        if data.startswith(sig):
            if ext == ".webp" and data[8:12] != b"WEBP":
                continue
            return ext
    return None


@dataclass
class Options:
    query: str
    views: list[str] = field(default_factory=list)
    per_view: int = 10
    min_width: int = 0
    min_height: int = 0
    orientation: str = "any"  # any | portrait | landscape | square
    out_dir: Path = Path("references")
    dry_run: bool = False


@dataclass
class Report:
    downloaded: int = 0
    duplicates: int = 0
    filtered: int = 0
    failed: int = 0
    files: list[Path] = field(default_factory=list)


def passes_filters(r: ImageResult, opt: Options) -> bool:
    w, h = r.width or 0, r.height or 0
    if opt.min_width and w and w < opt.min_width:
        return False
    if opt.min_height and h and h < opt.min_height:
        return False
    if (opt.min_width and not w) or (opt.min_height and not h):
        return False
    if opt.orientation != "any" and w and h:
        ratio = w / h
        if opt.orientation == "portrait" and ratio >= 0.95:
            return False
        if opt.orientation == "landscape" and ratio <= 1.05:
            return False
        if opt.orientation == "square" and not 0.9 <= ratio <= 1.1:
            return False
    return bool(r.download_url)


class Manifest:
    """Tracks every saved image across runs so nothing is downloaded twice."""

    def __init__(self, root: Path):
        self.path = root / MANIFEST
        self.data: dict = {"hashes": {}, "keys": {}}
        if self.path.exists():
            self.data = json.loads(self.path.read_text(encoding="utf-8"))
            self.data.setdefault("hashes", {})
            self.data.setdefault("keys", {})

    def has_key(self, key: str) -> bool:
        return key in self.data["keys"]

    def has_hash(self, digest: str) -> bool:
        return digest in self.data["hashes"]

    def add(self, key: str, digest: str, rel_path: str) -> None:
        self.data["keys"][key] = rel_path
        self.data["hashes"][digest] = rel_path

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.data, ensure_ascii=False, indent=1), encoding="utf-8")


def _log(msg: str) -> None:
    print(msg, file=sys.stderr)


def collect(opt: Options, sources: list[Source],
            fetch: Callable[[str], bytes] = get_bytes,
            log: Callable[[str], None] = _log,
            cancel: threading.Event | None = None,
            progress: Callable[[int, int], None] | None = None) -> Report:
    """Run a collection. ``log`` receives progress lines, ``cancel`` stops early,
    ``progress(done, total)`` is called after each view."""
    report = Report()
    stopped = lambda: cancel is not None and cancel.is_set()  # noqa: E731
    root = Path(opt.out_dir)
    base = root / slugify(opt.query)
    manifest = Manifest(root)
    views = opt.views or [""]

    for vi, view in enumerate(views):
        if stopped():
            log("\n중지됨 / stopped")
            break
        phrase = f"{opt.query} {VIEWS.get(view, view)}".strip()
        folder = base / (view or "all")
        log(f"\n== {phrase} -> {folder}")
        saved_here = 0
        quota = opt.per_view
        per_source = max(quota, 10) * 2  # over-fetch to survive filtering / duplicates

        candidates: list[ImageResult] = []
        for src in sources:
            if stopped():
                break
            try:
                res = src.search(phrase, per_source)
                log(f"  {src.name}: {len(res)} results")
                candidates.extend(res)
            except Exception as e:  # one broken source must not stop the whole run
                log(f"  {src.name}: 오류/error ({type(e).__name__}: {e})")

        # interleave sources so one source doesn't dominate
        by_src: dict[str, list[ImageResult]] = {}
        for c in candidates:
            by_src.setdefault(c.source, []).append(c)
        mixed: list[ImageResult] = []
        while any(by_src.values()):
            for lst in by_src.values():
                if lst:
                    mixed.append(lst.pop(0))

        credits: list[dict] = []
        for r in mixed:
            if saved_here >= quota or stopped():
                break
            if not passes_filters(r, opt):
                report.filtered += 1
                continue
            if manifest.has_key(r.key):
                report.duplicates += 1
                continue
            if opt.dry_run:
                log(f"  [dry-run] {r.key} {r.width}x{r.height} {r.page_url}")
                saved_here += 1
                continue
            try:
                data = fetch(r.download_url)
            except Exception as e:  # any site can fail; skip that image
                log(f"  ! {r.key}: {e}")
                report.failed += 1
                continue
            ext = detect_ext(data)
            if not ext:
                log(f"  ! {r.key}: not an image, skipped")
                report.failed += 1
                continue
            digest = hashlib.sha256(data).hexdigest()
            if manifest.has_hash(digest):
                report.duplicates += 1
                manifest.data["keys"][r.key] = manifest.data["hashes"][digest]
                continue
            folder.mkdir(parents=True, exist_ok=True)
            fname = f"{r.source}_{slugify(r.id)[:40]}{ext}"
            path = folder / fname
            path.write_bytes(data)
            rel = path.relative_to(root).as_posix()
            manifest.add(r.key, digest, rel)
            entry = {**r.to_dict(), "file": fname, "sha256": digest, "view": view,
                     "query": opt.query,
                     "downloaded_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
            credits.append(entry)
            report.downloaded += 1
            report.files.append(path)
            saved_here += 1
            if r.track_url:
                try:
                    fetch(r.track_url)
                except Exception:  # tracking is best-effort
                    pass
            log(f"  + {rel}  ({r.license or 'license: see source'})")

        if credits:
            _write_credits(folder, credits)
        if not opt.dry_run:
            manifest.save()
        if progress:
            progress(vi + 1, len(views))

    return report


def _write_credits(folder: Path, entries: list[dict]) -> None:
    with (folder / "metadata.jsonl").open("a", encoding="utf-8") as f:
        for e in entries:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
    credits = folder / "CREDITS.md"
    new = not credits.exists()
    with credits.open("a", encoding="utf-8") as f:
        if new:
            f.write("# Credits\n\n| File | Creator | License | Source |\n|---|---|---|---|\n")
        for e in entries:
            creator = (e["creator"] or "Unknown").replace("|", "/")
            lic = e["license"] or "see source"
            if e["license_url"]:
                lic = f"[{lic}]({e['license_url']})"
            f.write(f"| {e['file']} | {creator} | {lic} | [{e['source']}]({e['page_url']}) |\n")
