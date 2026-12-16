"""Parsing tests with canned API responses (no network)."""

from refcollect.sources import openverse, pexels, pixabay, unsplash, wikimedia


def test_openverse(monkeypatch):
    monkeypatch.setattr(openverse, "get_json", lambda *a, **k: {"page_count": 1, "results": [{
        "id": "abc", "url": "https://i/abc.jpg", "foreign_landing_url": "https://f/abc",
        "width": 1200, "height": 1600, "title": "Pose", "creator": "Bo",
        "license": "by-sa", "license_version": "2.0", "license_url": "https://cc",
        "tags": [{"name": "man"}]}]})
    r = openverse.OpenverseSource().search("q", 5)[0]
    assert (r.id, r.license, r.width, r.tags) == ("abc", "CC BY-SA 2.0", 1200, ["man"])


def test_wikimedia(monkeypatch):
    monkeypatch.setattr(wikimedia, "get_json", lambda *a, **k: {"query": {"pages": [
        {"pageid": 7, "index": 1, "title": "File:A.jpg", "imageinfo": [{
            "url": "https://u/A.jpg", "descriptionurl": "https://d/A", "width": 10, "height": 20,
            "mime": "image/jpeg", "extmetadata": {
                "Artist": {"value": "<a href='x'>Cy</a>"},
                "LicenseShortName": {"value": "CC0"}}}]},
        {"pageid": 8, "index": 2, "title": "File:B.svg",
         "imageinfo": [{"url": "u", "mime": "image/svg+xml"}]}]}})
    res = wikimedia.WikimediaSource().search("q", 5)
    assert len(res) == 1 and res[0].creator == "Cy" and res[0].license == "CC0"


def test_pexels(monkeypatch):
    monkeypatch.setattr(pexels, "get_json", lambda *a, **k: {"photos": [{
        "id": 1, "url": "https://p/1", "width": 3000, "height": 4000, "alt": "a",
        "photographer": "Di", "src": {"original": "https://o/1.jpg"}}]})
    r = pexels.PexelsSource(api_key="k").search("q", 5)[0]
    assert r.download_url == "https://o/1.jpg" and r.license == "Pexels License"


def test_unsplash(monkeypatch):
    monkeypatch.setattr(unsplash, "get_json", lambda *a, **k: {"total_pages": 1, "results": [{
        "id": "u1", "width": 1, "height": 2, "urls": {"full": "https://f"},
        "links": {"html": "https://h"}, "user": {"name": "Ed", "links": {"html": "https://e"}}}]})
    r = unsplash.UnsplashSource(api_key="k").search("q", 5)[0]
    assert r.creator == "Ed" and r.download_url == "https://f"


def test_pixabay(monkeypatch):
    monkeypatch.setattr(pixabay, "get_json", lambda *a, **k: {"hits": [{
        "id": 9, "largeImageURL": "https://l", "pageURL": "https://pg", "imageWidth": 5,
        "imageHeight": 6, "tags": "man, pose", "user": "Fi"}]})
    r = pixabay.PixabaySource(api_key="k").search("q", 5)[0]
    assert r.tags == ["man", "pose"] and r.license == "Pixabay Content License"


def test_unsplash_track_url_not_saved(monkeypatch):
    monkeypatch.setattr(unsplash, "get_json", lambda *a, **k: {"total_pages": 1, "results": [{
        "id": "u1", "urls": {"full": "https://f"},
        "links": {"html": "https://h", "download_location": "https://api/dl"}}]})
    r = unsplash.UnsplashSource(api_key="SECRET").search("q", 5)[0]
    assert r.track_url == "https://api/dl?client_id=SECRET"
    assert "SECRET" not in str(r.to_dict())
