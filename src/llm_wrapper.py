"""LLM wrapper: call Gemini 1.5 Flash (primary) or OpenRouter (fallback).

Provides `summarize(text, prompt)` which returns a dict with keys:
- 'summary' (string)
- 'parsed' (dict of parsed fields if available)
"""
from __future__ import annotations

import json
import logging
from typing import Any, Dict, Optional

from . import config

logger = logging.getLogger(__name__)


def _openrouter_fallback(text: str, prompt: str) -> Dict[str, Any]:
    """Fallback using OpenRouter API (llama-3.1-8b-instruct:free)."""
    if not config.cfg.openrouter_api_key:
        logger.warning("No OPENROUTER_API_KEY set — using local fallback")
        return _local_fallback(text, prompt)

    import requests

    template = f"""You are an expert financial analyst. Analyze the company data and produce a comprehensive executive summary.

INPUT DATA:
{text[:8000]}

OUTPUT: Return valid JSON with these fields:
- company_name, market_cap, price, pe, revenue_profit_summary, key_ratios, recent_news, tables
- summary: Write 4-6 paragraphs covering company overview, capital efficiency, operating performance, valuation, recent developments, and investment thesis. Be specific and professional.

Return ONLY the JSON object."""

    try:
        resp = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {config.cfg.openrouter_api_key}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://github.com/marico-scraper",
                "X-Title": "Marico Financial Scraper",
            },
            json={
                "model": "meta-llama/llama-3.1-8b-instruct:free",
                "messages": [{"role": "user", "content": template}],
                "max_tokens": 2000,
            },
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
        content = data["choices"][0]["message"]["content"]
        logger.info("OpenRouter response received")
        return _parse_json_response(content)
    except Exception as e:
        logger.error(f"OpenRouter fallback failed: {e}")
        if hasattr(e, 'response') and e.response:
            logger.error(f"Response status: {e.response.status_code}")
            logger.error(f"Response body: {e.response.text}")
        logger.exception("Using local fallback")
        return _local_fallback(text, prompt)


def _local_fallback(text: str, prompt: str) -> Dict[str, Any]:
    """Simple deterministic summarizer (no external API)."""
    import json
    
    # Try to extract the structured data from the input if it was pre-formatted
    try:
        if "EXTRACTED STRUCTURED DATA:" in text:
            json_start = text.find("{", text.find("EXTRACTED STRUCTURED DATA:"))
            json_end = text.find("\n\nRAW PAGE TEXT:")
            if json_start > 0 and json_end > json_start:
                json_str = text[json_start:json_end].strip()
                parsed = json.loads(json_str)
                # Generate a simple summary from the parsed data
                company = parsed.get("company_name", "Company")
                price = parsed.get("price", "N/A")
                market_cap = parsed.get("market_cap", "N/A")
                pe = parsed.get("pe", "N/A")
                summary = f"{company}: Current Price {price}, Market Cap {market_cap}, P/E {pe}. "
                ratios = parsed.get("key_ratios", {})
                if ratios:
                    summary += f"Key ratios: {', '.join([f'{k}: {v}' for k, v in list(ratios.items())[:3]])}."
                return {"summary": summary, "parsed": parsed}
    except Exception:
        logger.exception("Failed to parse pre-formatted structured data")
    
    # Fallback to simple line extraction
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    summary = "\n".join(lines[:10])
    parsed = {
        "company_name": lines[0] if lines else None,
        "market_cap": None,
        "price": None,
        "pe": None,
        "revenue_profit_summary": None,
        "key_ratios": {},
        "recent_news": [],
        "tables": [],
        "summary": summary,
    }
    return {"summary": summary, "parsed": parsed}


def _parse_json_response(content: str) -> Dict[str, Any]:
    """Parse JSON from LLM output, with fallback to regex extraction."""
    # Remove markdown code blocks if present
    content = content.strip()
    if content.startswith("```"):
        lines = content.split("\n")
        # Remove first and last lines (``` markers)
        content = "\n".join(lines[1:-1]) if len(lines) > 2 else content
        # Remove language identifier like "json"
        if content.strip().startswith("json"):
            content = content.strip()[4:].strip()
    
    try:
        parsed = json.loads(content)
    except Exception:
        import re

        m = re.search(r"\{(?:.|\n)*\}", content)
        if m:
            try:
                parsed = json.loads(m.group(0))
            except Exception:
                logger.exception("Failed to parse JSON from model output")
                return {"summary": content[:500], "parsed": {"text": content[:500]}}
        else:
            return {"summary": content[:500], "parsed": {"text": content[:500]}}

    expected_keys = {"company_name", "market_cap", "price", "pe", "revenue_profit_summary", "key_ratios", "recent_news", "tables", "summary"}
    if not expected_keys.issubset(set(parsed.keys())):
        logger.warning("Parsed JSON missing expected keys: %s", set(parsed.keys()))
        # Add missing keys
        for key in expected_keys:
            if key not in parsed:
                if key == "key_ratios":
                    parsed[key] = {}
                elif key in ["recent_news", "tables"]:
                    parsed[key] = []
                else:
                    parsed[key] = None

    return {"summary": parsed.get("summary") or "", "parsed": parsed}


def summarize(text: str, prompt: str) -> Dict[str, Any]:
    """Summarize the provided `text` using Gemini 1.5 Flash (primary) or OpenRouter (fallback).

    Returns dict with keys: 'summary' (string) and 'parsed' (dict of extracted fields).
    """
    if not config.cfg.gemini_api_key:
        logger.info("No GEMINI_API_KEY set — using OpenRouter fallback")
        return _openrouter_fallback(text, prompt)

    # Build enhanced prompt for executive-style financial analysis
    template = f"""You are an expert financial analyst preparing an executive summary for institutional investors.

TASK: Analyze the company data below and produce a comprehensive, well-written investment analysis in narrative style.

INPUT DATA:
{text[:15000]}

OUTPUT FORMAT:
Return a valid JSON object with these fields:

{{
  "company_name": "Full company name",
  "market_cap": "Market capitalization with units",
  "price": "Current share price",
  "pe": "P/E ratio",
  "revenue_profit_summary": "Brief overview of revenue/profit trends and margins",
  "key_ratios": {{"ROCE": "value", "ROE": "value", "Dividend Yield": "value", ...}},
  "recent_news": ["List of recent announcements or developments"],
  "tables": ["Brief descriptions of key financial tables if present"],
  "summary": "EXECUTIVE SUMMARY: Write 4-6 paragraphs covering:
    1. Company overview and market position with key metrics (market cap, price, P/E)
    2. Capital efficiency analysis (ROCE, ROE) and what it signals about the business model
    3. Operating performance, growth trends, margins, and profitability drivers
    4. Valuation assessment, technical indicators (52-week high/low), and market sentiment
    5. Recent developments, announcements, or material events
    6. Investment thesis and suitability for different investor profiles
    
    Write in a professional, institutional tone similar to equity research reports. Be specific with numbers and provide context."
}}

CRITICAL: Return ONLY the JSON object. Do not wrap in markdown code blocks. Start with {{ and end with }}."""

    try:
        import google.generativeai as genai

        genai.configure(api_key=config.cfg.gemini_api_key)
        model = genai.GenerativeModel("models/gemini-2.5-flash")
        
        logger.info("Calling Gemini 2.5 Flash API...")
        response = model.generate_content(template)
        content = response.text
        logger.info(f"Gemini response received: {len(content)} chars")
        
        parsed_result = _parse_json_response(content)
        logger.info("Successfully parsed Gemini response")
        return parsed_result
    except Exception as e:
        logger.exception(f"Gemini call failed with error: {e}; falling back to OpenRouter")
        return _openrouter_fallback(text, prompt)
