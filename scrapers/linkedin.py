"""LinkedIn public Jobs search scraper (no login)."""
from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Iterable, Optional

from bs4 import BeautifulSoup

import config
from .base import BaseScraper, JobPosting

log = logging.getLogger(__name__)

GUEST_URL = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
TIME_FILTER = "r604800"  # past 7d
DETAIL_URL = "https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{job_id}"


class LinkedInScraper(BaseScraper):
    name = "linkedin"

    def search(self, keywords: Iterable[str], companies: Optional[Iterable[str]] = None) -> list[JobPosting]:
        postings: list[JobPosting] = []
        seen = set()

        if companies:
            queries = [f"{kw} {co}" for kw in keywords for co in companies]
        else:
            queries = list(keywords)

        for query in queries:
            postings.extend(self._search_one(query, seen))
            self._sleep()
        return postings

    def _search_one(self, query: str, seen: set[str]) -> list[JobPosting]:
        results: list[JobPosting] = []
        for start in (0, 25):
            params = {
                "keywords": query,
                "location": config.LOCATION,
                "f_TPR": TIME_FILTER,
                "start": start,
            }
            resp = self.get(GUEST_URL, params=params)
            if not resp:
                break
            soup = BeautifulSoup(resp.text, "lxml")
            cards = soup.select("li, div.base-card")
            log.info("[linkedin] %s start=%d -> %d cards", query, start, len(cards))
            page_results = []
            for card in cards:
                posting = self._parse_card(card)
                if not posting:
                    continue
                if posting.apply_url in seen:
                    continue
                seen.add(posting.apply_url)
                page_results.append(posting)
            results.extend(page_results)
            if not page_results:
                break
            self._sleep()
        return results

    def hydrate(self, postings: list[JobPosting]) -> None:
        """Fill in descriptions for a SUBSET of postings (call after filtering)."""
        for p in postings:
            self._hydrate(p)
            self._sleep()

    def _hydrate(self, posting: JobPosting) -> None:
        """Fetch the job detail page and fill in description + salary."""
        m = re.search(r"/view/[^/]*-(\d+)", posting.apply_url) or re.search(r"(\d{8,})", posting.apply_url)
        if not m:
            log.debug("[linkedin] hydrate: no job_id from %s", posting.apply_url)
            return
        job_id = m.group(1)
        resp = self.get(DETAIL_URL.format(job_id=job_id))
        if not resp:
            return
        soup = BeautifulSoup(resp.text, "lxml")
        # Try multiple known selectors; fall back to any markup div, then raw body.
        desc_el = (
            soup.select_one(".show-more-less-html__markup")
            or soup.select_one(".description__text")
            or soup.select_one("div.description")
            or soup.select_one("[class*=description]")
        )
        if desc_el:
            text = desc_el.get_text(" ", strip=True)
        else:
            # Last resort: strip whole document to plain text
            text = soup.get_text(" ", strip=True)
        if text:
            posting.job_description_snippet = text[:600]  # wider window, scoring benefits
        # Salary — LinkedIn often surfaces it in the criteria list
        salary_el = (
            soup.select_one(".salary")
            or soup.select_one(".compensation__salary")
            or soup.find(string=re.compile(r"\$[0-9,]+"))
        )
        if salary_el:
            posting.salary_range = (
                salary_el if isinstance(salary_el, str) else salary_el.get_text(" ", strip=True)
            )

    def _parse_card(self, card) -> Optional[JobPosting]:
        try:
            title_el = card.select_one("h3.base-search-card__title, .base-search-card__title")
            company_el = card.select_one("h4.base-search-card__subtitle a, .base-search-card__subtitle")
            loc_el = card.select_one(".job-search-card__location")
            link_el = card.select_one("a.base-card__full-link, a.base-search-card__media-link")
            date_el = card.select_one("time")

            title = title_el.get_text(strip=True) if title_el else ""
            company = company_el.get_text(strip=True) if company_el else ""
            location = loc_el.get_text(strip=True) if loc_el else ""
            link = link_el.get("href") if link_el else ""
            link = link.split("?")[0] if link else ""

            if not title or not company or not link:
                return None

            date_posted = "unknown"
            if date_el and date_el.has_attr("datetime"):
                date_posted = date_el["datetime"]
            elif date_el:
                date_posted = _parse_relative(date_el.get_text(strip=True))

            return JobPosting(
                source="linkedin",
                company_name=company,
                job_title=title,
                location=location,
                date_posted=date_posted,
                apply_url=link,
                salary_range="",
                job_description_snippet="",
            )
        except Exception as e:
            log.debug("[linkedin] card parse error: %s", e)
            return None


def _parse_relative(text: str) -> str:
    t = text.lower()
    m = re.search(r"(\d+)\s+day", t)
    if m:
        return (datetime.now(timezone.utc).date() - timedelta(days=int(m.group(1)))).isoformat()
    if "hour" in t or "minute" in t or "just" in t:
        return datetime.now(timezone.utc).date().isoformat()
    return "unknown"
