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


def test_google_serpapi(monkeypatch):
    from refcollect.sources import google
    calls = []

    def fake(url, params, **k):
        calls.append(params)
        if params["ijn"] > 0:
            return {"error": "Google hasn't returned any results for this query."}
        return {"images_results": [
            {"position": 1, "related_content_id": "abc", "original": "https://s/1.jpg",
             "original_width": 1600, "original_height": 2400, "title": "T", "link": "https://s/p",
             "source": "site.com"},
            {"position": 2, "original": "https://s/2.jpg", "is_product": True}]}

    monkeypatch.setattr(google, "get_json", fake)
    res = google.GoogleSource(api_key="k").search("q", 5)
    assert len(res) == 1 and res[0].download_url == "https://s/1.jpg"
    assert res[0].license.startswith("Unknown") and calls[0]["engine"] == "google_images"


def test_google_error_raises(monkeypatch):
    import pytest
    from refcollect.sources import google
    monkeypatch.setattr(google, "get_json", lambda *a, **k: {"error": "Invalid API key."})
    with pytest.raises(RuntimeError):
        google.GoogleSource(api_key="bad").search("q", 5)


def test_google_request_url(monkeypatch):
    import io
    import json as _json
    import urllib.request

    from refcollect.sources import google
    seen = []

    def fake_urlopen(req, timeout=0):
        seen.append(req.full_url)
        return io.BytesIO(_json.dumps({"images_results": []}).encode())

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    google.GoogleSource(api_key="KEY123").search("PS2 game character", 5)
    assert seen[0].startswith("https://serpapi.com/search.json?engine=google_images&q=PS2")
    assert seen[0].endswith("api_key=KEY123")
