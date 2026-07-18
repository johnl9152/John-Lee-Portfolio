"""Claude-powered extraction and organization of competitive intelligence.

Two phases:

1. `analyze_page()` — turn one scraped page into a structured competitor record
   (positioning, pricing, features, strengths/weaknesses, ...).
2. `build_comparison()` — take every competitor collected so far and normalize
   them into a shared feature matrix plus a market-level summary. This is the
   "organize" step that makes cross-competitor visualization possible.

Both return plain dicts parsed from JSON so the UI layer stays dumb.
"""

from __future__ import annotations

import json
import re

import anthropic

# Matches the model string used by the sibling Streamlit app in this repo.
MODEL = "claude-sonnet-4-6"

PAGE_PROMPT = """You are a senior competitive-intelligence analyst. You are given the \
cleaned text of a single company's web page (usually a homepage, product, or pricing page).

Extract what this company offers and how it positions itself in its market.

PAGE TITLE: {title}
SOURCE URL: {url}

PAGE TEXT:
{page_text}

Respond ONLY with a JSON object using these EXACT keys:
- company_name: string (best guess of the company/product name)
- category: string (the market/product category, e.g. "Project management software")
- positioning: string (one sentence on how they position themselves)
- target_market: string (who they sell to, e.g. "SMB marketing teams")
- pricing_model: string, one of: "Free", "Freemium", "Subscription", "One-time", "Usage-based", "Enterprise / Contact sales", "Unknown"
- pricing_tiers: list of objects, each {{"name": string, "monthly_usd": number or null, "notes": string}}. Use null for monthly_usd when the price is custom/unlisted. Convert annual prices to a monthly figure.
- entry_price_usd: number or null (the lowest non-zero monthly price a customer can pay; null if only free or only "contact sales")
- key_features: list of 4-10 short feature strings (2-4 words each, title case)
- strengths: list of 2-4 short strings
- weaknesses: list of 2-4 short strings (gaps, risks, or things notably missing)
- differentiators: list of 1-3 short strings (what makes them distinct)
- confidence: integer 0-100 (how confident you are given the page text available)

Base every field ONLY on the page text. If something is not stated, infer conservatively \
and lower `confidence`. Return raw JSON only — no markdown, no backticks, no preamble."""

COMPARISON_PROMPT = """You are a competitive-intelligence analyst building a market map.

Below is structured data on {n} competitors already extracted from their websites.

COMPETITORS (JSON):
{competitors_json}

Produce a normalized cross-competitor comparison.

Respond ONLY with a JSON object using these EXACT keys:
- market_summary: string (3-4 sentences describing the competitive landscape, where it is crowded, and where there is whitespace)
- canonical_features: list of 6-12 normalized feature names that span the set (merge synonyms, e.g. "AI Assistant" and "AI Copilot" -> one entry). Title case, 1-4 words each.
- feature_matrix: object mapping each competitor's company_name to a list of the canonical_features it offers (subset of canonical_features). Include EVERY competitor as a key.
- positioning_axes: object with keys "x_label" and "y_label" naming two useful axes to plot these competitors on (e.g. "Price", "Feature Breadth").
- competitor_positions: object mapping each company_name to {{"x": number 0-100, "y": number 0-100}} on those axes.
- whitespace_opportunities: list of 2-4 short strings describing unmet needs or gaps no competitor covers well.
- threats: list of 2-4 short strings describing the most competitively dangerous players or dynamics.

Use the EXACT company_name values from the input as keys. Return raw JSON only — no markdown, no backticks, no preamble."""


class AnalysisError(Exception):
    """Raised when Claude's response cannot be produced or parsed."""

    def __init__(self, message: str, raw: str = "") -> None:
        super().__init__(message)
        self.raw = raw


def _parse_json(text: str) -> dict:
    """Parse JSON, stripping markdown fences Claude sometimes adds anyway."""
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return json.loads(text.strip())


def _call(prompt: str, max_tokens: int) -> dict:
    client = anthropic.Anthropic()
    try:
        message = client.messages.create(
            model=MODEL,
            max_tokens=max_tokens,
            messages=[{"role": "user", "content": prompt}],
        )
    except anthropic.APIError as e:
        raise AnalysisError(f"Claude API call failed: {e}") from e

    if not message.content:
        raise AnalysisError("Claude returned an empty response.")

    raw = message.content[0].text
    try:
        return _parse_json(raw)
    except (json.JSONDecodeError, ValueError) as e:
        raise AnalysisError("Could not parse Claude's response as JSON.", raw=raw) from e


def analyze_page(title: str, url: str, page_text: str) -> dict:
    """Extract a single structured competitor record from one scraped page."""
    prompt = PAGE_PROMPT.format(title=title, url=url, page_text=page_text)
    record = _call(prompt, max_tokens=1500)
    record["source_url"] = url
    return record


def build_comparison(competitors: list[dict]) -> dict:
    """Normalize all collected competitors into a shared, chartable comparison."""
    if len(competitors) < 2:
        raise AnalysisError("Need at least two competitors to build a comparison.")

    # Only send the fields the model needs to reason across competitors — keeps
    # the prompt lean and avoids leaking bulky raw fields.
    slim = [
        {
            "company_name": c.get("company_name", "Unknown"),
            "category": c.get("category", ""),
            "positioning": c.get("positioning", ""),
            "target_market": c.get("target_market", ""),
            "entry_price_usd": c.get("entry_price_usd"),
            "key_features": c.get("key_features", []),
            "strengths": c.get("strengths", []),
            "weaknesses": c.get("weaknesses", []),
        }
        for c in competitors
    ]
    prompt = COMPARISON_PROMPT.format(
        n=len(slim),
        competitors_json=json.dumps(slim, indent=2),
    )
    return _call(prompt, max_tokens=2500)
