"""Indeed scraper (public search results, HTML)."""
from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta
from typing import Iterable, Optional
from urllib.parse import quote_plus, urljoin

from bs4 import BeautifulSoup

import config
from .base import BaseScraper, JobPosting

log = logging.getLogger(__name__)

BASE_URL = "https://www.indeed.com"
SEARCH_PATH = "/jobs"


class IndeedScraper(BaseScraper):
    name = "indeed"

    def search(self, keywords: Iterable[str], companies: Optional[Iterable[str]] = None) -> list[JobPosting]:
        postings: list[JobPosting] = []
        seen_urls: set[str] = set()

        if companies:
            queries = [f"{kw} {co}" for kw in keywords for co in companies]
        else:
            queries = list(keywords)

        for query in queries:
            postings.extend(self._search_one(query, seen_urls))
            self._sleep()

        return postings

    def _search_one(self, query: str, seen_urls: set[str]) -> list[JobPosting]:
        url = (
            f"{BASE_URL}{SEARCH_PATH}"
            f"?q={quote_plus(query)}"
            f"&l={quote_plus(config.LOCATION)}"
            f"&fromage={config.POSTED_WITHIN_DAYS}"
            f"&sort=date"
        )
        resp = self.get(url)
        if not resp:
            return []

        soup = BeautifulSoup(resp.text, "lxml")
        cards = soup.select("div.job_seen_beacon, div.cardOutline, a.tapItem")
        results: list[JobPosting] = []
        log.info("[indeed] %s -> %d cards", query, len(cards))

        for card in cards:
            posting = self._parse_card(card)
            if not posting:
                continue
            if posting.apply_url in seen_urls:
                continue
            seen_urls.add(posting.apply_url)
            results.append(posting)

        return results

    def _parse_card(self, card) -> Optional[JobPosting]:
        try:
            title_el = card.select_one("h2.jobTitle, h2.jobTitle span, a.jcs-JobTitle span")
            title = title_el.get_text(strip=True) if title_el else ""

            company_el = card.select_one(
                "span[data-testid='company-name'], span.companyName, div.companyName"
            )
            company = company_el.get_text(strip=True) if company_el else ""

            location_el = card.select_one(
                "div[data-testid='text-location'], div.companyLocation"
            )
            location = location_el.get_text(strip=True) if location_el else ""

            link_el = card.select_one("a.jcs-JobTitle, a[id^='job_']")
            href = link_el.get("href") if link_el else None
            apply_url = urljoin(BASE_URL, href) if href else ""

            snippet_el = card.select_one(
                "div[data-testid='job-snippet'], div.job-snippet, ul[data-testid='attribute_snippet_testid']"
            )
            snippet = snippet_el.get_text(" ", strip=True) if snippet_el else ""

            salary_el = card.select_one(
                "div[data-testid='attribute_snippet_testid'], div.salary-snippet-container, div.metadata.salary-snippet-container"
            )
            salary = salary_el.get_text(" ", strip=True) if salary_el else ""

            date_el = card.select_one("span[data-testid='myJobsStateDate'], span.date")
            date_posted = _parse_relative_date(date_el.get_text(strip=True) if date_el else "")

            if not title or not company or not apply_url:
                return None

            return JobPosting(
                source="indeed",
                company_name=company,
                job_title=title,
                location=location,
                date_posted=date_posted,
                apply_url=apply_url,
                salary_range=salary,
                job_description_snippet=snippet[:300],
            )
        except Exception as e:
            log.debug("[indeed] card parse error: %s", e)
            return None


def _parse_relative_date(text: str) -> str:
    if not text:
        return "unknown"
    t = text.lower()
    if "just posted" in t or "today" in t:
        return datetime.utcnow().date().isoformat()
    m = re.search(r"(\d+)\s+day", t)
    if m:
        return (datetime.utcnow().date() - timedelta(days=int(m.group(1)))).isoformat()
    m = re.search(r"(\d+)\s+hour", t)
    if m:
        return datetime.utcnow().date().isoformat()
    return "unknown"
