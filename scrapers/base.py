"""Base scraper with shared HTTP handling, retries, rotating UAs, and rate limiting."""
from __future__ import annotations

import logging
import random
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Iterable, Optional

import requests

import config

log = logging.getLogger(__name__)


@dataclass
class JobPosting:
    """Normalized job record used across all scrapers."""
    source: str
    company_name: str
    job_title: str
    location: str
    date_posted: str           # ISO date or "unknown"
    apply_url: str
    salary_range: str = ""
    job_description_snippet: str = ""
    sponsorship_mentioned: str = "unknown"   # yes|no|unknown
    relevance_score: int = 0
    scraped_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds"))

    def to_dict(self) -> dict:
        return asdict(self)


class BaseScraper(ABC):
    """Common HTTP helpers. Subclasses implement `search()`."""

    name: str = "base"

    def __init__(self) -> None:
        self.session = requests.Session()

    def _headers(self) -> dict:
        return {
            "User-Agent": random.choice(config.USER_AGENTS),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Cache-Control": "no-cache",
        }

    def _sleep(self) -> None:
        time.sleep(random.uniform(config.MIN_DELAY_SEC, config.MAX_DELAY_SEC))

    def get(self, url: str, params: Optional[dict] = None) -> Optional[requests.Response]:
        """GET with retries + exponential backoff + rotating UA."""
        for attempt in range(1, config.MAX_RETRIES + 1):
            try:
                resp = self.session.get(
                    url,
                    headers=self._headers(),
                    params=params,
                    timeout=config.REQUEST_TIMEOUT,
                )
                if resp.status_code == 200:
                    return resp
                if resp.status_code in (429, 503):
                    backoff = 2 ** attempt + random.random()
                    log.warning("[%s] %s throttled (%s). Sleeping %.1fs", self.name, url, resp.status_code, backoff)
                    time.sleep(backoff)
                    continue
                log.warning("[%s] %s returned %s", self.name, url, resp.status_code)
                return None
            except requests.RequestException as e:
                backoff = 2 ** attempt + random.random()
                log.warning("[%s] request error %s (attempt %d): %s. Sleeping %.1fs",
                            self.name, url, attempt, e, backoff)
                time.sleep(backoff)
        log.error("[%s] giving up on %s", self.name, url)
        return None

    @abstractmethod
    def search(self, keywords: Iterable[str], companies: Optional[Iterable[str]] = None) -> list[JobPosting]:
        """Return raw job postings. Filtering happens downstream."""
        ...
