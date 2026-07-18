"""Fetch and clean the readable text of a web page.

Kept dependency-light on purpose: requests + BeautifulSoup only. The goal is
to hand Claude clean, human-readable page text — not perfect structure — so we
aggressively strip scripts, styles, nav chrome, and collapse whitespace.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

# Cap the text we send to the model. Pricing/positioning/feature copy almost
# always lives near the top of a page, so a generous head slice is plenty and
# keeps token cost predictable.
MAX_CHARS = 8000
REQUEST_TIMEOUT = 20
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/125.0 Safari/537.36 CompetitiveIntelBot/1.0"
)

# Tags whose text is almost never useful competitive signal.
_STRIP_TAGS = ("script", "style", "noscript", "svg", "iframe", "template")
_CHROME_TAGS = ("nav", "header", "footer", "aside", "form")


class ScrapeError(Exception):
    """Raised when a URL cannot be fetched or yields no usable text."""


@dataclass
class ScrapedPage:
    url: str
    title: str
    text: str


def normalize_url(url: str) -> str:
    """Add a scheme if the user pasted a bare domain, and trim whitespace."""
    url = url.strip()
    if not url:
        raise ScrapeError("Empty URL.")
    if not re.match(r"^https?://", url, re.IGNORECASE):
        url = "https://" + url
    parsed = urlparse(url)
    if not parsed.netloc:
        raise ScrapeError(f"That doesn't look like a valid URL: {url!r}")
    return url


def scrape(url: str) -> ScrapedPage:
    """Fetch `url` and return its title plus cleaned body text."""
    url = normalize_url(url)
    try:
        resp = requests.get(
            url,
            headers={"User-Agent": USER_AGENT, "Accept-Language": "en-US,en;q=0.9"},
            timeout=REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
    except requests.exceptions.RequestException as e:
        raise ScrapeError(f"Could not fetch the page: {e}") from e

    content_type = resp.headers.get("Content-Type", "")
    if "html" not in content_type.lower() and "<html" not in resp.text.lower():
        raise ScrapeError(f"URL did not return an HTML page (Content-Type: {content_type}).")

    soup = BeautifulSoup(resp.text, "html.parser")

    title = soup.title.string.strip() if soup.title and soup.title.string else url

    for tag in soup(list(_STRIP_TAGS)):
        tag.decompose()
    for tag in soup(list(_CHROME_TAGS)):
        tag.decompose()

    text = soup.get_text(separator="\n")
    text = _collapse_whitespace(text)

    if not text:
        raise ScrapeError("Fetched the page but found no readable text.")

    return ScrapedPage(url=url, title=title, text=text[:MAX_CHARS])


def _collapse_whitespace(text: str) -> str:
    """Drop blank lines and runs of spaces so the model sees dense, clean copy."""
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines()]
    lines = [ln for ln in lines if ln]
    return "\n".join(lines)
