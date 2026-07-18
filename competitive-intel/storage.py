"""Local JSON persistence so competitor findings accumulate across sessions.

Deliberately a flat file, not a database — this is a portfolio tool and the
data is small. Each competitor is keyed by its source URL so re-scraping the
same page updates in place rather than duplicating.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

DATA_FILE = Path(__file__).parent / "data" / "competitors.json"


def _ensure_dir() -> None:
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)


def load() -> list[dict]:
    """Return all saved competitor records (newest scrape first)."""
    if not DATA_FILE.exists():
        return []
    try:
        with DATA_FILE.open(encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError):
        return []
    return data if isinstance(data, list) else []


def _save_all(records: list[dict]) -> None:
    _ensure_dir()
    with DATA_FILE.open("w", encoding="utf-8") as f:
        json.dump(records, f, indent=2, ensure_ascii=False)


def upsert(record: dict) -> list[dict]:
    """Insert or replace a competitor by its source_url; return the full list."""
    record = dict(record)
    record["scraped_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    records = load()
    url = record.get("source_url")
    records = [r for r in records if r.get("source_url") != url]
    records.insert(0, record)
    _save_all(records)
    return records


def remove(source_url: str) -> list[dict]:
    """Delete the competitor scraped from `source_url`; return the full list."""
    records = [r for r in load() if r.get("source_url") != source_url]
    _save_all(records)
    return records


def clear() -> None:
    """Remove all saved competitors."""
    _save_all([])
