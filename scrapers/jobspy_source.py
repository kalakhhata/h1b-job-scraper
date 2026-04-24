"""Scraper backed by python-jobspy. Handles Indeed + Glassdoor + ZipRecruiter
without tripping their anti-bot protection. Falls back gracefully if jobspy
isn't installed."""
from __future__ import annotations

import logging
from datetime import date, datetime, timedelta
from typing import Iterable, Optional

import config
from .base import BaseScraper, JobPosting

log = logging.getLogger(__name__)

try:
    from jobspy import scrape_jobs  # python-jobspy
    _HAS_JOBSPY = True
except ImportError:
    _HAS_JOBSPY = False


class JobSpyScraper(BaseScraper):
    """Uses jobspy under the hood. One entry covers multiple sites."""

    name = "jobspy"

    # Sites jobspy supports — Indeed is the main prize here.
    # Glassdoor dropped: its adapter keeps returning 400 "location not parsed"
    # on "United States". ZipRecruiter + Indeed already cover the same market.
    SITES = ("indeed", "zip_recruiter")

    def search(self, keywords: Iterable[str], companies: Optional[Iterable[str]] = None) -> list[JobPosting]:
        if not _HAS_JOBSPY:
            log.warning("[jobspy] python-jobspy not installed. Skipping. "
                        "Install with: pip install python-jobspy")
            return []

        results: list[JobPosting] = []
        seen: set[str] = set()

        queries = list(keywords)
        if companies:
            queries = [f"{kw} {co}" for kw in keywords for co in companies]

        for query in queries:
            try:
                df = scrape_jobs(
                    site_name=list(self.SITES),
                    search_term=query,
                    location="United States",
                    results_wanted=30,
                    hours_old=config.POSTED_WITHIN_DAYS * 24,
                    country_indeed="USA",
                    verbose=0,
                )
            except Exception as e:
                log.warning("[jobspy] %s failed: %s", query, e)
                continue
            if df is None or df.empty:
                continue
            log.info("[jobspy] %s -> %d rows", query, len(df))
            for _, row in df.iterrows():
                url = str(row.get("job_url") or "")
                if not url or url in seen:
                    continue
                seen.add(url)

                date_posted = row.get("date_posted")
                if date_posted is not None and not isinstance(date_posted, str):
                    try:
                        date_posted = date_posted.strftime("%Y-%m-%d")
                    except Exception:
                        date_posted = "unknown"

                salary = ""
                lo, hi = row.get("min_amount"), row.get("max_amount")
                if lo or hi:
                    salary = f"{lo or ''}-{hi or ''} {row.get('currency', '') or ''}".strip()

                desc = str(row.get("description") or "")[:600]

                results.append(JobPosting(
                    source=f"jobspy:{row.get('site', '?')}",
                    company_name=str(row.get("company") or ""),
                    job_title=str(row.get("title") or ""),
                    location=str(row.get("location") or ""),
                    date_posted=str(date_posted or "unknown"),
                    apply_url=url,
                    salary_range=salary,
                    job_description_snippet=desc,
                ))
            self._sleep()
        return results
