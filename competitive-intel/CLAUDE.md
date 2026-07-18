# Project: Competitive Intelligence & Market Scraping Agent

## Overview
A Streamlit web app that turns a list of competitor URLs into a live market map.
For each URL it **scrapes** the page, uses the **Claude API** to **extract**
structured competitive intel, **organizes** everything into a normalized
comparison, and **visualizes** pricing, feature coverage, and positioning.

## Target User
Founders, PMs, and analysts doing competitive research who want a fast,
structured read on a set of competitors without manually reading every site.

## App Flow
1. User pastes one or more **competitor URLs** (comma-separated is fine)
2. App scrapes each page (`scraper.py`) and cleans it to readable text
3. App sends the text to Claude (`analyzer.analyze_page`) → one structured
   competitor record (positioning, pricing tiers, features, strengths/weaknesses)
4. Records persist to `data/competitors.json` (`storage.py`), keyed by URL
5. With 2+ competitors, **Build Comparison** (`analyzer.build_comparison`)
   normalizes features into a shared matrix + a market map
6. UI renders: Profiles, Pricing chart, Feature Matrix heatmap, Market Map
   scatter, and a downloadable Raw Table

## Stack
- Python 3.11+
- Streamlit (UI)
- Anthropic Python SDK (`anthropic`)
- requests + BeautifulSoup (scraping)
- pandas + plotly (organization & visualization)
- python-dotenv (API key)

## File Structure
```
competitive-intel/
├── app.py           ← Streamlit UI, charts, tabs
├── scraper.py       ← fetch + clean page text
├── analyzer.py      ← Claude extraction (per page) + comparison (across pages)
├── storage.py       ← JSON persistence, upsert by source_url
├── data/            ← competitors.json lives here (gitignored)
├── requirements.txt
├── .env.example
├── CLAUDE.md
└── README.md
```

## Claude API Usage
- Model: `claude-sonnet-4-6` (matches the sibling Resume Keyword Analyzer app)
- Two structured-JSON prompts, both return raw JSON (fences stripped defensively):
  - `analyze_page`: per-URL extraction, `max_tokens=1500`
  - `build_comparison`: cross-competitor normalization, `max_tokens=2500`
- All calls wrapped in try/except; parse failures surface Claude's raw text

## Extraction Schema (per competitor)
`company_name, category, positioning, target_market, pricing_model,
pricing_tiers[], entry_price_usd, key_features[], strengths[], weaknesses[],
differentiators[], confidence` — plus `source_url` and `scraped_at` added locally.

## What NOT to Do
- Do not hardcode the API key — load from `.env`
- Do not commit `data/competitors.json` (it's gitignored)
- Do not scrape behind auth/paywalls or ignore robots — this is for public pages
- Keep the model output strictly JSON; never render un-parsed text as if structured

## How to Run Locally
```bash
pip install -r requirements.txt
cp .env.example .env   # then add your key
streamlit run app.py
```

## Portfolio Notes
- Good pin candidate: shows scraping + LLM structured extraction + data viz
- README should include a screenshot of the Feature Matrix and Market Map
- Note in README that Claude Code scaffolded the scraper/analyzer/UI
```
