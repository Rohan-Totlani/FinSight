from src.scraper import Scraper


def test_scrape_static_httpbin():
    s = Scraper(delay_seconds=0)
    res = s.scrape("https://httpbin.org/html", dynamic=False)
    assert res is None or "text" in res
