"""Streamlit app entrypoint for Marico.

UI inputs: URL, email, prompt, schedule (none/daily/weekly), time.
"""
from __future__ import annotations

import logging
from datetime import time as dtime
from typing import Optional

import streamlit as st

from src.scraper import Scraper
from src.llm_wrapper import summarize
from src.emailer import send_email
from src.scheduler import get_scheduler, schedule_summary

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


st.set_page_config(page_title="Marico — Financial Summaries", layout="wide")


def run_scrape_and_summarize(url: str, prompt: str, dynamic: bool = False):
    scraper = Scraper()
    result = scraper.scrape(url, dynamic=dynamic)
    if not result:
        st.error("Failed to scrape the page. Check robots.txt or URL.")
        return None

    # Debug: show what was extracted
    st.info(f"Scraped {len(result['text'])} characters of text")
    
    # Show extracted meta fields before LLM
    with st.expander("🔍 Debug: Extracted Meta Fields (before LLM)"):
        st.json(result["meta"])
    
    # Enhance the text with extracted meta so LLM has structured data
    import json
    enhanced_text = f"""
EXTRACTED STRUCTURED DATA:
{json.dumps(result["meta"], indent=2)}

RAW PAGE TEXT:
{result["text"][:6000]}
"""
    
    llm_out = summarize(enhanced_text, prompt)
    
    # If LLM didn't populate parsed fields, use our extracted meta as fallback
    if not llm_out.get("parsed") or llm_out["parsed"].get("company_name") is None:
        llm_out["parsed"] = result["meta"]
    
    return {"scrape": result, "llm": llm_out}


def main() -> None:
    st.title("Marico — Financial Page Scraper & Summarizer")

    with st.form("input_form"):
        url = st.text_input("Page URL", value="")
        email = st.text_input("Email to send summary to (optional)")
        prompt = st.text_area("LLM prompt (instructions for summarization)", value="Give a concise JSON summary with fields: company_name, market_cap, price, pe, revenue_profit_summary, key_ratios, recent_news, tables, summary")
        dynamic = st.checkbox("Use Playwright (for JS-rendered pages)")
        schedule_opt = st.selectbox("Schedule summary", ["none", "daily", "weekly"])
        run_time = st.time_input("Schedule time (server local)", value=dtime(hour=8, minute=0))
        submitted = st.form_submit_button("Run Now / Schedule")

    if submitted:
        if not url:
            st.warning("Please provide a URL.")
        else:
            with st.spinner("Scraping and generating summary..."):
                out = run_scrape_and_summarize(url, prompt, dynamic=dynamic)

            if out:
                st.header("LLM Summary")
                st.write(out["llm"]["summary"])

                st.header("Parsed Fields")
                st.json(out["llm"].get("parsed", {}))

                st.header("Raw Scraped Text (snippet)")
                st.text(out["scrape"]["meta"]["sample_text"])

                if schedule_opt != "none" and email:
                    # schedule a job which will fetch and email the summary
                    scheduler = get_scheduler()

                    def job_func(u=url, p=prompt, em=email):
                        res = run_scrape_and_summarize(u, p, dynamic=dynamic)
                        if res:
                            from src.emailer import format_summary_email

                            body = format_summary_email(u, res["llm"]["summary"])
                            ok = send_email(em, f"Summary for {u}", body)
                            if not ok:
                                st.warning("Scheduled job executed but failed to send email (check SMTP settings).")

                    try:
                        job_id = schedule_summary(scheduler, job_func, schedule_opt, run_time)
                        st.success(f"Scheduled job {job_id} ({schedule_opt} at {run_time})")
                        st.info("Server must keep running for scheduled jobs to execute. For persistence across restarts, set SCHEDULER_DB_URL (sqlite:///jobs.sqlite).")
                    except Exception as e:
                        st.error(f"Failed to schedule job: {e}")

                elif schedule_opt != "none" and not email:
                    st.warning("Provide an email address to schedule summaries.")


if __name__ == "__main__":
    main()
