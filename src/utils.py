"""Utility helpers: robots.txt checking and small parsers."""
from __future__ import annotations

import logging
import time
from typing import Optional
from urllib.parse import urlparse
from urllib import robotparser

import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)


def is_allowed_by_robots(url: str, user_agent: str = "*") -> bool:
    """Check robots.txt for the given URL.

    Returns True if fetch is allowed, False otherwise.
    """
    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    rp = robotparser.RobotFileParser()
    try:
        rp.set_url(robots_url)
        rp.read()
        allowed = rp.can_fetch(user_agent, url)
        logger.debug("robots.txt %s allowed=%s", robots_url, allowed)
        return allowed
    except Exception:
        logger.exception("Failed to read robots.txt; defaulting to disallow")
        return False


def fetch_static(url: str, timeout: int = 15) -> Optional[str]:
    """Fetch a static page and return HTML text or None on error."""
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate, br",
        "DNT": "1",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
    }
    try:
        resp = requests.get(url, timeout=timeout, headers=headers)
        resp.raise_for_status()
        return resp.text
    except Exception:
        logger.exception("Static fetch failed for %s", url)
        return None


def soup_text(html: str) -> str:
    """Return visible text from HTML using BeautifulSoup."""
    soup = BeautifulSoup(html, "html.parser")
    # remove scripts and styles
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    text = soup.get_text(separator="\n")
    # compact whitespace
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return "\n".join(lines)


def rate_limit_sleep(seconds: float) -> None:
    """Simple sleep for rate limiting; wrap for easier testing."""
    time.sleep(seconds)
