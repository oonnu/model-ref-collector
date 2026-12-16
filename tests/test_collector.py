import json

from refcollect.cli import main
from refcollect.collector import (Options, collect, detect_ext, expand_views, passes_filters,
                                  slugify)
from refcollect.models import ImageResult
from refcollect.sources import ALL_SOURCES
from refcollect.sources.base import Source

JPG = b"\xff\xd8\xff\xe0" + b"0" * 20
PNG = b"\x89PNG\r\n\x1a\n" + b"1" * 20


class FakeSource(Source):
    name = "fake"

    def __init__(self, results):
        super().__init__()
        self.results = results
        self.queries = []

    def search(self, query, limit):
        self.queries.append(query)
        return self.results[:limit]


def img(i, w=2000, h=3000, url=None):
    return ImageResult(source="fake", id=str(i), download_url=url or f"http://x/{i}",
                       page_url=f"http://x/p/{i}", width=w, height=h, creator="Ann",
                       license="CC BY 4.0", license_url="https://cc/by")


def test_expand_views_presets_and_korean():
    assert expand_views(["turnaround"]) == ["front", "side", "back", "three-quarter"]
    assert expand_views(["정면", "측면", "front"]) == ["front", "side"]


def test_slugify():
    assert slugify("Knight Armor!") == "knight-armor"
    assert slugify("기사 갑옷") == "기사-갑옷"


def test_detect_ext():
    assert detect_ext(JPG) == ".jpg"
    assert detect_ext(PNG) == ".png"
    assert detect_ext(b"RIFF1234WEBPxx") == ".webp"
    assert detect_ext(b"<html>") is None


def test_filters():
    o = Options(query="q", min_width=1000, orientation="portrait")
    assert passes_filters(img(1, 2000, 3000), o)
    assert not passes_filters(img(1, 800, 3000), o)
    assert not passes_filters(img(1, 3000, 2000), o)
    assert not passes_filters(img(1, None, None), o)


def test_collect_dedupes_and_writes_credits(tmp_path):
    payload = {"http://x/1": JPG, "http://x/2": JPG, "http://x/3": PNG, "http://x/4": b"<html>"}
    src = FakeSource([img(1), img(2), img(3), img(4)])
    opt = Options(query="knight armor", views=["front"], per_view=10, out_dir=tmp_path)
    rep = collect(opt, [src], fetch=payload.__getitem__)

    assert src.queries == ["knight armor front view"]
    assert rep.downloaded == 2  # 1 (jpg), 3 (png); 2 is same bytes as 1; 4 not an image
    assert rep.duplicates == 1 and rep.failed == 1
    folder = tmp_path / "knight-armor" / "front"
    assert (folder / "fake_1.jpg").exists() and (folder / "fake_3.png").exists()
    lines = (folder / "metadata.jsonl").read_text(encoding="utf-8").splitlines()
    assert json.loads(lines[0])["license"] == "CC BY 4.0"
    assert "Ann" in (folder / "CREDITS.md").read_text(encoding="utf-8")

    # second run: everything already known -> nothing new downloaded
    rep2 = collect(opt, [src], fetch=payload.__getitem__)
    assert rep2.downloaded == 0


def test_per_view_quota(tmp_path):
    payload = {f"http://x/{i}": JPG + bytes([i]) for i in range(10)}
    src = FakeSource([img(i) for i in range(10)])
    opt = Options(query="q", views=["front", "back"], per_view=3, out_dir=tmp_path)
    rep = collect(opt, [src], fetch=payload.__getitem__)
    assert rep.downloaded == 6
    assert len(list((tmp_path / "q" / "back").glob("*.jpg"))) == 3


def test_dry_run_writes_nothing(tmp_path):
    src = FakeSource([img(1)])
    opt = Options(query="q", out_dir=tmp_path, dry_run=True)
    rep = collect(opt, [src], fetch=lambda u: (_ for _ in ()).throw(AssertionError))
    assert rep.downloaded == 0 and not any(tmp_path.iterdir())


def test_keyless_sources_available(monkeypatch):
    for k in ("PEXELS_API_KEY", "UNSPLASH_ACCESS_KEY", "PIXABAY_API_KEY", "SERPAPI_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    avail = {n for n, c in ALL_SOURCES.items() if c().available}
    assert avail == {"openverse", "wikimedia"}


def test_cli_lists(capsys):
    assert main(["views"]) == 0
    assert "turnaround" in capsys.readouterr().out
    assert main(["sources"]) == 0


def test_broken_source_does_not_stop_run(tmp_path):
    class Broken(Source):
        name = "broken"

        def search(self, q, limit):
            raise ValueError("unknown url type: 'abc?engine=x'")

    good = FakeSource([img(1)])
    lines = []
    rep = collect(Options(query="q", out_dir=tmp_path), [Broken(), good],
                  fetch=lambda u: JPG, log=lines.append)
    assert rep.downloaded == 1
    assert any("broken" in l and "ValueError" in l for l in lines)


def test_google_endpoint_is_serpapi():
    from refcollect.sources import google
    assert google.API == "https://serpapi.com/search.json"
