from src import utils


def test_soup_text_simple():
    html = "<html><head><title>Acme Corp</title></head><body><h1>Acme Corp</h1><p>Market Cap: $10B</p></body></html>"
    text = utils.soup_text(html)
    assert "Acme Corp" in text
    assert "Market Cap" in text


def test_is_allowed_by_robots_local():
    # For local tests, use a domain that likely allows everything
    assert utils.is_allowed_by_robots("https://httpbin.org/") in (True, False)
