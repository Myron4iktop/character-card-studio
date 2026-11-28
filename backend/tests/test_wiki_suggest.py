"""The wiki URL box's suggestions, with Fandom's answers replayed (shapes recorded from the live services)."""
import pytest

import wiki_suggest as W


class Resp:
    def __init__(self, body, status=200):
        self.body, self.status_code = body, status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")

    def json(self):
        return self.body


SEARCH = {"paging": {"current": 0, "total": 3}, "results": [
    {"name": "Under The Sea Wiki", "url": "https://under-the-sea.fandom.com/", "pageCount": 400},
    {"name": "Undertale Wiki", "url": "https://undertale.fandom.com/", "pageCount": 5200},
    {"name": "Underworld Wiki", "url": "https://underworld.fandom.com/", "pageCount": 900},
]}
OPENSEARCH = ["san", ["Sans", "Sans/In Battle", "Papyrus"], ["", "", ""],
              ["https://undertale.fandom.com/wiki/Sans", "https://undertale.fandom.com/wiki/Sans/In_Battle",
               "https://undertale.fandom.com/wiki/Papyrus"]]


@pytest.fixture(autouse=True)
def fresh_cache():
    W._cache.clear()


def test_wikis_by_name_biggest_first(monkeypatch):
    calls = []

    def fake_get(url, params=None, headers=None, timeout=None):
        calls.append(url)
        return Resp(SEARCH)

    monkeypatch.setattr(W.requests, "get", fake_get)
    out = W.suggest("under")
    assert [s["label"] for s in out] == ["Undertale Wiki", "Underworld Wiki", "Under The Sea Wiki"]
    assert out[0]["value"] == "https://undertale.fandom.com/wiki/"
    assert out[0]["kind"] == "wiki" and "5,200 pages" in out[0]["detail"]
    W.suggest("under")
    assert len(calls) == 1, "answers are cached"


def test_pages_once_a_wiki_is_chosen(monkeypatch):
    seen = {}

    def fake_get(url, params=None, headers=None, timeout=None):
        seen.update(url=url, params=params)
        return Resp(OPENSEARCH)

    monkeypatch.setattr(W.requests, "get", fake_get)
    out = W.suggest("https://undertale.fandom.com/wiki/San")
    assert seen["url"] == "https://undertale.fandom.com/api.php" and seen["params"]["search"] == "San"
    assert [s["label"] for s in out] == ["Sans", "Sans/In Battle", "Papyrus"]
    assert out[0]["value"] == "https://undertale.fandom.com/wiki/Sans" and out[0]["kind"] == "page"


def test_search_down_falls_back_to_the_exact_wiki(monkeypatch):
    def fake_get(url, params=None, headers=None, timeout=None):
        if "unified-search" in url:
            return Resp({}, 503)
        assert url == "https://undertale.fandom.com/api.php"
        return Resp({"query": {"general": {"sitename": "Undertale Wiki"}}})

    monkeypatch.setattr(W.requests, "get", fake_get)
    out = W.suggest("undertale")
    assert out == [{"kind": "wiki", "label": "Undertale Wiki", "detail": "undertale.fandom.com",
                    "value": "https://undertale.fandom.com/wiki/"}]


def test_short_or_unknown_input_gives_nothing(monkeypatch):
    monkeypatch.setattr(W.requests, "get", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no network")))
    assert W.suggest("u") == []
    assert W.suggest("https://example.com/some/page") == []
    assert W.suggest("https://undertale.fandom.com/wiki/") == []


def test_route_never_errors(client, H, monkeypatch):
    monkeypatch.setattr(W.requests, "get", lambda *a, **k: (_ for _ in ()).throw(OSError("offline")))
    r = client.get("/api/wiki/suggest?q=undertale", headers=H)
    assert r.status_code == 200 and r.get_json()["suggestions"] == []
