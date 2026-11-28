"""Pages clipped in the Android app's own browser: POST /api/scrape/html builds a source without fetching."""
import pytest

import scraper

INFOBOX = """<aside class="portable-infobox"><h2 class="pi-title" data-source="name">Denji</h2>
<figure class="pi-image"><img data-src="https://static.wikia.nocookie.net/x/images/d/d1/Denji.png/revision/latest" src="data:image/gif;base64,R0"></figure>
<div class="pi-item pi-data" data-source="age"><h3 class="pi-data-label">Age</h3><div class="pi-data-value">16</div></div></aside>"""

BODY = """<p><b>Denji</b> is the main protagonist of Chainsaw Man.</p>
<h2><span class="mw-headline" id="Appearance">Appearance</span></h2><p>Denji has blond hair and sharp teeth.</p>
<h2><span class="mw-headline" id="Personality">Personality</span></h2><p>He is crude but kind-hearted.</p>
<ul><li>Loves bread with jam.</li></ul>"""

# the same article, the ways a browser may render it
PLAIN = f'<div class="mw-parser-output">{INFOBOX}{BODY}</div>'
WRAPPED = ('<div class="mw-parser-output">' + INFOBOX + '<p><b>Denji</b> is the main protagonist of Chainsaw Man.</p>'
           '<section class="mobile-collapsible"><div class="mw-heading mw-heading2"><h2 id="Appearance">Appearance</h2>'
           '<span class="mw-editsection">edit</span></div><p>Denji has blond hair and sharp teeth.</p></section>'
           '<section class="mobile-collapsible"><div class="mw-heading mw-heading2"><h2 id="Personality">Personality</h2></div>'
           '<div><p>He is crude but kind-hearted.</p><ul><li>Loves bread with jam.</li></ul></div></section></div>')


def page(content):
    return (f'<!doctype html><html><head><title>Denji | Chainsaw Man Wiki | Fandom</title><script>var x=1</script></head>'
            f'<body><header><nav>Fan Feed Games Movies</nav></header><h1 id="firstHeading">Denji</h1>'
            f'<div id="mw-content-text">{content}</div><footer>Community content is CC-BY-SA</footer></body></html>')


@pytest.mark.parametrize("content", [PLAIN, WRAPPED], ids=["api-shaped", "browser-wrapped"])
def test_clipped_page_reads_like_a_scraped_one(content):
    src = scraper.source_from_html("https://chainsaw-man.fandom.com/wiki/Denji#Appearance", page(content), "Denji")
    n = src["normalized"]
    assert src["wiki_base"] == "https://chainsaw-man.fandom.com" and src["url"].endswith("/wiki/Denji")
    assert src["title"] == "Denji"
    assert "blond hair" in n["appearance"]
    assert "crude but kind-hearted" in n["personality"] and "bread with jam" in n["personality"]
    assert "main protagonist" in n["summary"]
    assert any("16" in str(v) for v in n["infobox"].values())
    assert "Fan Feed" not in src["raw_html"] and "CC-BY-SA" not in src["raw_html"], "only the article is kept"


def test_endpoint_saves_a_source(client, H, monkeypatch):
    monkeypatch.setattr(scraper.requests, "get", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no fetching")))
    r = client.post("/api/scrape/html", json={"url": "https://chainsaw-man.fandom.com/wiki/Denji",
                                               "title": "Denji", "html": page(PLAIN)}, headers=H)
    body = r.get_json()
    assert r.status_code == 200, body
    assert body["source_id"] and body["source"]["title"] == "Denji"


def test_endpoint_wants_url_and_html(client, H):
    assert client.post("/api/scrape/html", json={"url": "https://x.fandom.com/wiki/A"}, headers=H).status_code == 400
