"""Entry point for the H-1B job scraper.

Usage:
    python main.py --test
    python main.py --company "TCS" "Cognizant" "LTIMindtree"
    python main.py --keywords "genai engineer" "rag developer"
"""
from __future__ import annotations

import argparse
import logging
import sys
from collections import Counter
from datetime import datetime, timezone

import schedule
from tabulate import tabulate

import config
from scrapers import IndeedScraper, LinkedInScraper, JobSpyScraper, JobPosting
from filters import load_sponsors, passes_hard_filters, score_posting
from notifier import send_digest
from storage import filter_unseen, mark_seen, write_csv


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("main")


def run_pipeline(keywords: list[str], companies: list[str] | None) -> None:
    started = datetime.now(timezone.utc)
    log.info("=== Run started %s ===", started.isoformat(timespec="seconds"))
    log.info("Keywords: %s", keywords)
    if companies:
        log.info("Company filter: %s", companies)

    sponsors = load_sponsors()

    all_postings: list[JobPosting] = []
    for scraper_cls in (JobSpyScraper, LinkedInScraper):
        scraper = scraper_cls()
        try:
            postings = scraper.search(keywords, companies=companies)
            log.info("[%s] scraped %d postings", scraper.name, len(postings))
            all_postings.extend(postings)
        except Exception as e:
            log.error("[%s] scraper crashed: %s", scraper_cls.__name__, e)

    total_found = len(all_postings)

    sponsor_filtered = []
    for p in all_postings:
        canonical = sponsors.canonical(p.company_name)
        if canonical:
            p.company_name = canonical
            sponsor_filtered.append(p)
    after_sponsor = len(sponsor_filtered)

    allowed = companies if companies else None
    kept = []
    for p in sponsor_filtered:
        ok, _ = passes_hard_filters(p, keywords, allowed)
        if ok:
            kept.append(p)
    after_keywords = len(kept)

    # Hydrate LinkedIn cards ONLY for postings that survived filtering (huge time win).
    li_kept = [p for p in kept if p.source == "linkedin"]
    if li_kept:
        log.info("Hydrating %d LinkedIn postings for scoring...", len(li_kept))
        LinkedInScraper().hydrate(li_kept)

    for p in kept:
        score, sponsor_mention = score_posting(p)
        p.relevance_score = score
        p.sponsorship_mentioned = sponsor_mention

    fresh = filter_unseen(kept)
    new_count = len(fresh)
    mark_seen(fresh)

    fresh.sort(key=lambda p: p.relevance_score, reverse=True)

    _print_table(fresh)
    if fresh:
        write_csv(fresh)
    send_digest(fresh[:10])

    top_companies = Counter(p.company_name for p in fresh).most_common(3)
    log.info("---- STATS ----")
    log.info("Total jobs found:        %d", total_found)
    log.info("After H-1B filter:       %d", after_sponsor)
    log.info("After keyword filter:    %d", after_keywords)
    log.info("New jobs (unseen):       %d", new_count)
    log.info("Top 3 companies:         %s", top_companies or "(none)")
    log.info("Elapsed: %s", datetime.now(timezone.utc) - started)


def _print_table(postings: list[JobPosting]) -> None:
    if not postings:
        print("\nNo matching jobs this run.\n")
        return
    rows = []
    for i, p in enumerate(postings, 1):
        rows.append([
            i, p.company_name, _trunc(p.job_title, 40),
            _trunc(p.location, 24), p.date_posted, p.relevance_score,
            _trunc(p.apply_url, 60),
        ])
    print("\n" + tabulate(
        rows,
        headers=["#", "Company", "Title", "Location", "Posted", "Score", "Apply Link"],
        tablefmt="github",
    ) + "\n")


def _trunc(s: str, n: int) -> str:
    if not s:
        return ""
    return s if len(s) <= n else s[: n - 1] + "..."


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="H-1B-friendly job scraper")
    p.add_argument("--test", action="store_true",
                   help="Run the pipeline once immediately and exit (no scheduling).")
    p.add_argument("--company", nargs="+", default=None,
                   help="Limit to specific companies (e.g. --company TCS Cognizant)")
    p.add_argument("--keywords", nargs="+", default=None,
                   help="Override default keywords (e.g. --keywords 'genai engineer')")
    return p.parse_args()


def main() -> int:
    args = parse_args()
    keywords = args.keywords or config.DEFAULT_KEYWORDS
    companies = args.company

    if args.test:
        run_pipeline(keywords, companies)
        return 0

    def job():
        try:
            run_pipeline(keywords, companies)
        except Exception as e:
            log.exception("Scheduled run failed: %s", e)

    schedule.every().day.at(f"{config.RUN_HOUR:02d}:00").do(job)
    log.info("Scheduled daily run at %02d:00 local time. Ctrl+C to exit.", config.RUN_HOUR)

    job()
    import time
    while True:
        schedule.run_pending()
        time.sleep(30)


if __name__ == "__main__":
    sys.exit(main())
