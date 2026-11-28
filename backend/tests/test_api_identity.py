"""Wiki API requests identify the app honestly instead of claiming to be a browser.

On Android, Fandom's Cloudflare answered the app's honest api.php requests (the wiki URL suggestions)
and challenged the same api.php when the scrape claimed to be Chrome. These tests pin the honest shape
for every path that calls a wiki API, and keep the lore crawler from fetching the plain page again.
"""
import lore_crawler
import scraper
import text_module


class Resp:
    def __init__(self, body, status=200):
        self.body, self.status_code, self.headers = body, status, {}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")

    def json(self):
        return self.body


PARSE = {"parse": {"title": "Sans", "text": "<div class='mw-parser-output'><p>Sans is a skeleton. "
                                              "His brother is <a href='/wiki/Papyrus'>Papyrus</a>.</p></div>"}}


def assert_honest(headers):
    ua = headers["User-Agent"]
    assert ua.startswith("CharacterCardStudio/"), ua
    assert "Mozilla" not in ua and "Chrome" not in ua, ua
    assert not any(k.lower().startswith("sec-fetch") for k in headers), headers


def test_api_headers_name_the_app():
    assert_honest(scraper._headers(api=True))
    assert scraper.API_USER_AGENT.startswith(f"CharacterCardStudio/{scraper.APP_VERSION} (+")


def test_page_headers_unchanged_for_other_sites():
    h = scraper._headers(api=False)
    assert h["User-Agent"] == scraper.USER_AGENT and "Sec-Fetch-Mode" in h


def test_fandom_scrape_sends_honest_headers(monkeypatch):
    seen = []

    def fake_get(self, url, params=None, headers=None, timeout=None):
        seen.append((url, headers))
        return Resp(PARSE)

    monkeypatch.setattr(scraper.requests.Session, "get", fake_get)
    out = scraper.scrape_url("https://undertale.fandom.com/wiki/Sans")
    assert out["title"] == "Sans"
    assert len(seen) == 1 and seen[0][0] == "https://undertale.fandom.com/api.php"
    assert_honest(seen[0][1])


def test_text_tab_wiki_import_sends_honest_headers(monkeypatch):
    seen = []
    long_page = {"parse": {"title": "Sans", "text": "<p>" + "Sans tells bad jokes. " * 20 + "</p>"}}

    def fake_get(url, params=None, headers=None, timeout=None):
        seen.append(headers)
        return Resp(long_page)

    monkeypatch.setattr(text_module.requests, "get", fake_get)
    title, _text = text_module.fetch_wiki_page("https://undertale.fandom.com/wiki/Sans")
    assert title == "Sans" and seen
    assert_honest(seen[0])


def test_crawler_takes_links_from_the_scraped_html(monkeypatch):
    def fake_scrape(url):
        name = url.rsplit("/", 1)[-1]
        return {"title": name, "raw_html": PARSE["parse"]["text"] if name == "Sans" else "<p>end</p>"}

    def no_page_fetch(url, timeout=20):
        raise AssertionError(f"fetched the plain page {url}")

    monkeypatch.setattr(lore_crawler, "scrape_url", fake_scrape)
    monkeypatch.setattr(lore_crawler, "fetch_html", no_page_fetch)
    monkeypatch.setattr(lore_crawler, "CRAWL_DELAY", 0)
    results = lore_crawler.crawl_worldbook("https://undertale.fandom.com/wiki/Sans", max_pages=3, max_depth=1)
    assert [r["url"] for r in results] == ["https://undertale.fandom.com/wiki/Sans",
                                           "https://undertale.fandom.com/wiki/Papyrus"]
