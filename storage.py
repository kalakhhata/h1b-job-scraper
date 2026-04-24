"""SQLite-backed dedup store and CSV writer."""
from __future__ import annotations

import csv
import logging
import sqlite3
from datetime import date, timedelta
from pathlib import Path

import config
from scrapers.base import JobPosting

log = logging.getLogger(__name__)


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(config.DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS seen_jobs (
            url TEXT PRIMARY KEY,
            company TEXT,
            title TEXT,
            date_first_seen TEXT
        )
    """)
    return conn


def filter_unseen(postings: list[JobPosting]) -> list[JobPosting]:
    cutoff = (date.today() - timedelta(days=config.DEDUP_WINDOW_DAYS)).isoformat()
    fresh: list[JobPosting] = []
    with _conn() as conn:
        cur = conn.cursor()
        for p in postings:
            row = cur.execute(
                "SELECT date_first_seen FROM seen_jobs WHERE url = ?",
                (p.apply_url,),
            ).fetchone()
            if row and row[0] >= cutoff:
                continue
            fresh.append(p)
    return fresh


def mark_seen(postings: list[JobPosting]) -> None:
    today = date.today().isoformat()
    with _conn() as conn:
        conn.executemany(
            "INSERT OR REPLACE INTO seen_jobs (url, company, title, date_first_seen) VALUES (?, ?, ?, ?)",
            [(p.apply_url, p.company_name, p.job_title, today) for p in postings],
        )
        conn.commit()


CSV_FIELDS = [
    "company_name", "job_title", "location", "date_posted",
    "salary_range", "sponsorship_mentioned", "relevance_score",
    "apply_url", "job_description_snippet", "source", "scraped_at",
]


def write_csv(postings: list[JobPosting]) -> Path:
    path = config.JOBS_DIR / f"jobs_{date.today().isoformat()}.csv"
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for p in postings:
            writer.writerow({k: getattr(p, k, "") for k in CSV_FIELDS})
    log.info("Wrote %d rows -> %s", len(postings), path)
    return path
