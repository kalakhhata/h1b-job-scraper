"""Hard filters: title match, negative phrase detection, posting age, location."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Iterable

import config
from scrapers.base import JobPosting


def title_matches(title: str, keywords: Iterable[str]) -> bool:
    t = title.lower()
    return any(kw.lower() in t for kw in keywords)


def contains_negative_phrase(text: str) -> bool:
    t = text.lower()
    return any(p in t for p in config.NEGATIVE_PHRASES)


def title_is_cleared_role(title: str) -> bool:
    """Catch short cleared-role markers that only appear in job titles
    (e.g. 'CTJ', '- Poly', 'TS/SCI'). Description-level checks miss these
    when the snippet gets truncated."""
    t = title.lower()
    return any(p in t for p in config.TITLE_NEGATIVE_PHRASES)


def posted_within_window(date_str: str, days: int = config.POSTED_WITHIN_DAYS) -> bool:
    if not date_str or date_str == "unknown":
        return True
    try:
        if "T" in date_str:
            d = datetime.fromisoformat(date_str.replace("Z", "+00:00")).date()
        else:
            d = date.fromisoformat(date_str)
    except Exception:
        return True
    return d >= (date.today() - timedelta(days=days))


def is_us_location(location: str) -> bool:
    if not location:
        return True
    t = location.lower()
    us_hints = ["united states", "usa", "remote", "hybrid", "onsite"]
    if any(h in t for h in us_hints):
        return True
    non_us = ["india", "canada", "united kingdom", "germany", "london", "bangalore",
              "hyderabad", "pune", "chennai", "mumbai", "noida", "gurgaon", "dublin"]
    if any(n in t for n in non_us):
        return False
    return True


def passes_hard_filters(
    posting: JobPosting,
    keywords: Iterable[str],
    allowed_companies: Iterable[str] | None,
) -> tuple[bool, str]:
    if not title_matches(posting.job_title, keywords):
        return False, "title_mismatch"
    if title_is_cleared_role(posting.job_title):
        return False, "cleared_role"
    if not is_us_location(posting.location):
        return False, "non_us_location"
    if not posted_within_window(posting.date_posted):
        return False, "stale_posting"
    combined = f"{posting.job_title} {posting.job_description_snippet} {posting.location}"
    if contains_negative_phrase(combined):
        return False, "negative_phrase"
    if allowed_companies:
        allowed = {c.lower() for c in allowed_companies}
        if posting.company_name.lower() not in allowed and not any(c in posting.company_name.lower() for c in allowed):
            return False, "not_in_company_filter"
    return True, "ok"
