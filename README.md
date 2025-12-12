# Marico Financial Page Scraper & Summarizer

Overview
- A Streamlit app to scrape public financial pages (static + JS), extract key company financials, summarize via an LLM, and optionally schedule email summaries.

Features
- Static scraping with `requests` + `BeautifulSoup`.
- Dynamic scraping via `playwright` (headless browser) for JS-rendered pages.
- Robots.txt compliance and a basic rate limiter.
- LLM wrapper that calls Google Gemini 1.5 Flash (primary) when `GEMINI_API_KEY` is set, falls back to OpenRouter (llama-3.1-8b-instruct:free) when `OPENROUTER_API_KEY` is set, or uses a local deterministic summarizer if neither key is provided.
- Scheduling via `APScheduler` and email sending via SMTP.

Quickstart

### Option 1: Using Python 3.11 with `pyenv` (recommended)

If you don't have Python 3.11, install it via `pyenv`:

```bash
# Install pyenv (if not already installed)
brew install pyenv

# Install Python 3.11
pyenv install 3.11.5

# Create a virtual environment named marico-py311
pyenv virtualenv 3.11.5 marico-py311

# Activate the environment
pyenv activate marico-py311
```

### Option 2: Using system Python 3.11 directly

If you already have Python 3.11 available:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
```

### Install dependencies

From the project root, with your venv activated:

```bash
# Upgrade pip and build tools
python -m pip install --upgrade pip setuptools wheel build

# Install project dependencies
pip install -r requirements.txt
```

### Install Playwright browsers

Playwright needs browser binaries (Chrome, Firefox, WebKit) for dynamic page rendering:

```bash
playwright install
```

This downloads ~500MB of browser binaries. You can also use `playwright install --with-deps` to install system dependencies automatically.

### Set up environment variables

Copy the example `.env` file and edit it with your API keys:

```bash
cp .env.example .env
```

Edit `.env` and add:

```
# Google Gemini API key (primary LLM) — get from https://ai.google.dev/
GEMINI_API_KEY=your-gemini-api-key-here

# OpenRouter API key (optional fallback LLM) — get from https://openrouter.ai/keys
OPENROUTER_API_KEY=your-openrouter-key-here

# SMTP settings (optional, for scheduled email delivery)
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your-email@gmail.com
SMTP_PASSWORD=your-app-password
SMTP_FROM=your-email@gmail.com

# Scheduler persistence (optional)
SCHEDULER_DB_URL=sqlite:///jobs.sqlite
```

### Run the Streamlit app

With your venv activated:

```bash
streamlit run streamlit_app.py
```

The app will open at `http://localhost:8501`. You can now:
- Enter a financial website URL to scrape
- Choose between static (requests) or dynamic (Playwright) scraping
- View LLM-generated summaries (powered by Gemini 1.5 Flash)
- Schedule daily/weekly email summaries (requires SMTP config)

### Run tests

```bash
pytest -q
```

This runs 7 unit tests for core functions (scraper, utils, LLM, emailer, scheduler).

Notes

- If `GEMINI_API_KEY` is not provided, the app uses OpenRouter (if available) or a local deterministic fallback summarizer
- Playwright stealth mode patches 30+ automation detection indicators; sites like Moneycontrol should now work
- The scraper respects `robots.txt` and rate limits (configurable via `REQUESTS_DELAY_SECONDS`)
- Scheduled jobs can be persisted across restarts using SQLite if `SCHEDULER_DB_URL` is set

