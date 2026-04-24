"""Soft scoring. Higher score = better match for Om's profile."""
from __future__ import annotations

import re

import config
from scrapers.base import JobPosting


def score_posting(posting: JobPosting) -> tuple[int, str]:
    """Return (score, sponsorship_mentioned: yes|no|unknown)."""
    score = 0
    text = f"{posting.job_title} {posting.job_description_snippet}".lower()

    for kw in config.ENTRY_LEVEL_KEYWORDS:
        if kw in text:
            score += 2
            break

    for kw in config.STACK_KEYWORDS:
        if kw in text:
            score += 1

    salary_val = _extract_salary(posting.salary_range + " " + text)
    if salary_val and salary_val >= config.SALARY_FLOOR:
        score += 1

    if any(w in text or w in posting.location.lower() for w in ("remote", "hybrid")):
        score += 1

    sponsorship_mentioned = "unknown"
    if any(sig in text for sig in config.SPONSORSHIP_SIGNALS):
        score += 3
        sponsorship_mentioned = "yes"
    elif any(n in text for n in ("no sponsorship", "will not sponsor", "without sponsorship")):
        sponsorship_mentioned = "no"

    return score, sponsorship_mentioned


def _extract_salary(text: str) -> int | None:
    if not text:
        return None
    matches = re.findall(r"\$?\s*([0-9]{2,3}(?:,[0-9]{3})+|[0-9]{2,3}k|[0-9]{2,3}\.?[0-9]?)", text.lower())
    best = 0
    for m in matches:
        m = m.replace(",", "")
        try:
            if m.endswith("k"):
                val = int(float(m[:-1]) * 1000)
            else:
                val = int(float(m))
                if val < 1000:
                    val *= 1000
        except ValueError:
            continue
        if 20_000 <= val <= 500_000:
            best = max(best, val)
    return best or None
