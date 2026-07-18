# 🛰️ Competitive Intelligence & Market Scraping Agent

Paste competitor URLs → get a structured, visual market map. The agent
**scrapes** each page, uses **Claude** to **extract** structured intel,
**organizes** it into a normalized comparison, and **visualizes** pricing,
feature coverage, and positioning.

![Built with Claude AI](https://img.shields.io/badge/Built%20with-Claude%20AI-8A63D2)
![Python](https://img.shields.io/badge/Python-3.11+-3776AB)
![Streamlit](https://img.shields.io/badge/Streamlit-app-FF4B4B)

## What it does

| Step | How |
| --- | --- |
| **Research / Scrape** | `requests` + `BeautifulSoup` fetch a page and reduce it to clean, readable text |
| **Extract** | Claude turns that text into a structured record: positioning, pricing tiers, features, strengths/weaknesses, differentiators |
| **Organize** | A second Claude pass normalizes synonymous features into a shared matrix and plots competitors on positioning axes |
| **Visualize** | Plotly renders a pricing bar chart, a feature-coverage heatmap, and a market-positioning scatter — plus a downloadable CSV |

## Views

- **📇 Profiles** — expandable card per competitor with pricing tiers and pill-tagged strengths/weaknesses/features
- **💰 Pricing** — horizontal bar chart of entry price per competitor
- **🧩 Feature Matrix** — heatmap of who covers which normalized feature, plus feature-breadth ranking
- **🗺️ Market Map** — positioning scatter, market summary, whitespace opportunities, and threats
- **📋 Raw Table** — full tabular view with CSV export

## Quickstart

```bash
cd competitive-intel
pip install -r requirements.txt
cp .env.example .env      # add your ANTHROPIC_API_KEY
streamlit run app.py
```

Then paste a competitor URL (a **pricing page** gives the richest data) and click
**Add & Analyze**. Add a second competitor, then hit **Build / Refresh Comparison**
to unlock the feature matrix and market map.

## Configuration

Set your key in `.env`:

```
ANTHROPIC_API_KEY=your_key_here
```

## Notes

- Findings persist to `data/competitors.json` (gitignored) so your research
  accumulates across sessions. **Clear all** wipes it.
- Built for **public** marketing/pricing pages. It won't get past auth or paywalls.
- Extraction quality depends on the page; each record carries a `confidence` score.

## AI

Claude Code scaffolded the scraper, the two structured-extraction prompts, and the
Streamlit UI, which were then tested and refined.
