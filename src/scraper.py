"""Scraper module supporting static and dynamic (Playwright) scraping.

Provides `Scraper` with `scrape(url, dynamic=False)` which returns a dict
with keys: 'raw_html', 'text', 'tables' (list of HTML tables), and 'meta'.
"""
from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional

from bs4 import BeautifulSoup

from . import config, utils

logger = logging.getLogger(__name__)

# Realistic user-agent string (Chrome on macOS)
REALISTIC_USER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"


class Scraper:
    def __init__(self, delay_seconds: float | None = None):
        self.delay = delay_seconds or config.cfg.requests_delay_seconds

    def scrape(self, url: str, dynamic: bool = False) -> Optional[Dict[str, Any]]:
        """Scrape the given URL and return structured content.

        If `dynamic` is True, uses Playwright to render JS.
        """
        if not utils.is_allowed_by_robots(url):
            logger.warning("Blocked by robots.txt: %s", url)
            return None

        utils.rate_limit_sleep(self.delay)

        if dynamic:
            html = self._fetch_dynamic(url)
        else:
            html = utils.fetch_static(url)

        if not html:
            return None

        soup = BeautifulSoup(html, "html.parser")
        text = utils.soup_text(html)
        tables = self._extract_tables(soup)
        meta = self._extract_meta(soup, text)

        return {"raw_html": html, "text": text, "tables": tables, "meta": meta}

    def _fetch_dynamic(self, url: str) -> Optional[str]:
        """Fetch page using Playwright with stealth mode to bypass anti-bot defenses."""
        try:
            # local import to avoid requiring Playwright if not used
            from playwright.sync_api import sync_playwright
            from playwright_stealth import stealth_sync

            with sync_playwright() as p:
                # Launch browser with realistic args to avoid detection
                browser = p.chromium.launch(
                    headless=False,  # Use headed mode (visible browser) for better success
                    args=[
                        "--disable-blink-features=AutomationControlled",
                        "--no-sandbox",
                        "--disable-dev-shm-usage",
                        "--disable-web-security",
                        "--disable-features=IsolateOrigins,site-per-process",
                    ],
                )
                
                # Create context with realistic viewport and user-agent
                context = browser.new_context(
                    user_agent=REALISTIC_USER_AGENT,
                    viewport={"width": 1920, "height": 1080},
                    locale="en-US",
                    timezone_id="Asia/Kolkata",  # India timezone for Moneycontrol
                    geolocation={"longitude": 77.2090, "latitude": 28.6139},  # New Delhi
                    permissions=["geolocation"],
                )
                
                # Add extra HTTP headers to appear more genuine
                context.set_extra_http_headers({
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
                    "Accept-Language": "en-US,en;q=0.9",
                    "Accept-Encoding": "gzip, deflate, br",
                    "DNT": "1",
                    "Connection": "keep-alive",
                    "Upgrade-Insecure-Requests": "1",
                    "Sec-Fetch-Dest": "document",
                    "Sec-Fetch-Mode": "navigate",
                    "Sec-Fetch-Site": "none",
                })
                
                page = context.new_page()
                
                # Apply stealth mode (patches all automation indicators)
                stealth_sync(page)
                
                # Navigate with realistic timeout and wait strategy
                page.goto(url, wait_until="domcontentloaded", timeout=30000)
                
                # Wait a bit for JS to render (simulate human browsing)
                page.wait_for_timeout(3000)
                
                # Additional wait for network idle (some pages lazy-load)
                try:
                    page.wait_for_load_state("networkidle", timeout=10000)
                except Exception:
                    logger.warning("Network idle timeout; proceeding anyway")
                
                html = page.content()
                browser.close()
                return html
        except Exception:
            logger.exception("Playwright dynamic fetch failed for %s", url)
            return None

    def _extract_tables(self, soup: BeautifulSoup) -> List[str]:
        tables_html: List[str] = []
        for table in soup.find_all("table"):
            try:
                tables_html.append(str(table))
            except Exception:
                logger.exception("Failed to serialize a table")
        return tables_html

    def _extract_meta(self, soup: BeautifulSoup, text: str) -> Dict[str, Any]:
        """Heuristic extraction of company fields from parsed HTML/text.

        Returns a dict with keys: company_name, market_cap, price, pe,
        revenue_profit_summary, key_ratios, recent_news, and sample_text.
        """
        import re

        meta: Dict[str, Any] = {}
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        
        # Extract company name
        title = soup.title.string.strip() if soup.title and soup.title.string else None
        if title:
            # For Screener.in, extract company name from title (e.g., "Marico Ltd share price | About Marico | Key Insights - Screener")
            company_match = re.match(r"^(.*?)\s+(?:share price|Ltd|Limited)", title)
            if company_match:
                meta["company_name"] = company_match.group(1).strip()
            else:
                meta["company_name"] = title.split("|")[0].strip() if "|" in title else title

        # Screener.in specific patterns
        # Look for "Market Cap" followed by rupee symbol and value
        market_cap_re = re.compile(r"Market Cap\s*₹\s*([0-9,]+)\s*(Cr\.?)", re.IGNORECASE)
        current_price_re = re.compile(r"Current Price\s*₹\s*([0-9,]+)", re.IGNORECASE)
        stock_pe_re = re.compile(r"Stock P/E\s*([0-9\.]+)", re.IGNORECASE)
        roce_re = re.compile(r"ROCE\s*([0-9\.]+)\s*%", re.IGNORECASE)
        roe_re = re.compile(r"ROE\s*([0-9\.]+)\s*%", re.IGNORECASE)
        div_yield_re = re.compile(r"Dividend Yield\s*([0-9\.]+)\s*%", re.IGNORECASE)
        
        market_cap = None
        price = None
        pe = None
        roce = None
        roe = None
        div_yield = None

        full_text = "\n".join(lines)
        
        # Extract key metrics
        m = market_cap_re.search(full_text)
        if m:
            market_cap = f"₹{m.group(1)} {m.group(2)}"
        
        m = current_price_re.search(full_text)
        if m:
            price = f"₹{m.group(1)}"
        
        m = stock_pe_re.search(full_text)
        if m:
            pe = m.group(1)
        
        m = roce_re.search(full_text)
        if m:
            roce = f"{m.group(1)}%"
        
        m = roe_re.search(full_text)
        if m:
            roe = f"{m.group(1)}%"
        
        m = div_yield_re.search(full_text)
        if m:
            div_yield = f"{m.group(1)}%"

        meta["market_cap"] = market_cap
        meta["price"] = price
        meta["pe"] = pe

        # Extract key ratios from the text
        ratios = {}
        if roce:
            ratios["ROCE"] = roce
        if roe:
            ratios["ROE"] = roe
        if div_yield:
            ratios["Dividend Yield"] = div_yield
        
        # Look for other ratio patterns (Book Value, High/Low, Face Value)
        book_value_re = re.compile(r"Book Value\s*₹\s*([0-9\.]+)", re.IGNORECASE)
        m = book_value_re.search(full_text)
        if m:
            ratios["Book Value"] = f"₹{m.group(1)}"
        
        high_low_re = re.compile(r"High / Low\s*₹\s*([0-9,]+)\s*/\s*([0-9,]+)", re.IGNORECASE)
        m = high_low_re.search(full_text)
        if m:
            ratios["52w High/Low"] = f"₹{m.group(1)}/₹{m.group(2)}"
        
        meta["key_ratios"] = ratios

        # Extract revenue/profit summary from Quarterly Results section
        revenue_profit_lines = []
        in_quarterly = False
        for i, line in enumerate(lines):
            if "quarterly results" in line.lower() or "sales" in line.lower() and "profit" in lines[i:i+5]:
                in_quarterly = True
            if in_quarterly and any(w in line.lower() for w in ["sales", "profit", "operating profit", "opm"]):
                revenue_profit_lines.append(line)
                if len(revenue_profit_lines) >= 15:
                    break
        
        meta["revenue_profit_summary"] = "\n".join(revenue_profit_lines[:15]) if revenue_profit_lines else "Not available"

        # Extract tables (Quarterly Results, Peer Comparison, etc.)
        tables: List[Dict[str, Any]] = []
        for table in soup.find_all("table"):
            try:
                rows = []
                for tr in table.find_all("tr"):
                    cells = [td.get_text(strip=True) for td in tr.find_all(["th", "td"])]
                    if cells:
                        rows.append(cells)
                if rows:
                    tables.append({"rows": rows, "html": str(table)[:500]})
            except Exception:
                logger.exception("Failed to parse table")

        meta["tables"] = tables

        # Extract recent news/announcements
        news = []
        # Look for sections with "announcements", "news", or date patterns
        date_re = re.compile(r"\b\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+\d{4}|\b\d{4}-\d{2}-\d{2}\b", re.IGNORECASE)
        for idx, line in enumerate(lines[:1000]):
            if date_re.search(line) or "announcement" in line.lower():
                # capture context
                start = max(0, idx - 1)
                window = " ".join(lines[start:start + 3])
                news.append(window)
                if len(news) >= 10:
                    break
        
        meta["recent_news"] = news if news else ["No recent news found"]
        meta["sample_text"] = "\n".join(lines[:400])
        return meta


def extract_company_fields_from_summary(summary_json: str) -> Dict[str, Any]:
    """Try to parse JSON produced by an LLM back into dict.

    This is a helper used by other modules/tests.
    """
    try:
        return json.loads(summary_json)
    except Exception:
        logger.exception("Failed to parse JSON summary")
        return {}
