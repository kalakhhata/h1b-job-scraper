"""Hard-filter, sponsor-match, and scoring tests."""
from __future__ import annotations

from datetime import date, timedelta

import pytest

from filters.keyword_filter import (
    contains_negative_phrase,
    is_us_location,
    passes_hard_filters,
    posted_within_window,
    title_is_cleared_role,
    title_matches,
)
from filters.score import score_posting
from filters.sponsor_check import SponsorRegistry
from scrapers.base import JobPosting


# ---------- Sponsor registry ------------------------------------------------

def _registry() -> SponsorRegistry:
    return SponsorRegistry([
        {"name": "Microsoft", "aliases": ["MSFT"], "tier": "A"},
        {"name": "LTIMindtree", "aliases": ["LTI Mindtree", "LTI"], "tier": "B"},
        {"name": "TCS", "aliases": ["Tata Consultancy Services"], "tier": "A"},
    ])


def test_sponsor_canonical_exact_match():
    reg = _registry()
    assert reg.canonical("Microsoft") == "Microsoft"


def test_sponsor_canonical_alias():
    reg = _registry()
    assert reg.canonical("Tata Consultancy Services") == "TCS"


def test_sponsor_canonical_normalizes_suffix():
    reg = _registry()
    # "Microsoft Corporation" should normalize to "microsoft"
    assert reg.canonical("Microsoft Corporation") == "Microsoft"


def test_sponsor_canonical_returns_none_for_unknown():
    reg = _registry()
    assert reg.canonical("Some Random Co") is None


def test_sponsor_is_sponsor_truthy():
    reg = _registry()
    assert reg.is_sponsor("LTIMindtree") is True
    assert reg.is_sponsor("Bogus Inc") is False


# ---------- Title / cleared-role filters ------------------------------------

def test_title_matches_simple():
    assert title_matches("Software Engineer II", ["software engineer"]) is True


def test_title_matches_case_insensitive():
    assert title_matches("PYTHON DEVELOPER", ["python developer"]) is True


def test_cleared_role_ctj_blocked():
    # The exact title that slipped through before TITLE_NEGATIVE_PHRASES was added
    assert title_is_cleared_role("Software Engineer II - CTJ - Poly") is True


def test_cleared_role_ts_sci_blocked():
    assert title_is_cleared_role("Backend Engineer (TS/SCI)") is True


def test_cleared_role_clean_title_passes():
    assert title_is_cleared_role("Software Engineer") is False


# ---------- Negative phrase + location --------------------------------------

def test_negative_phrase_detection():
    assert contains_negative_phrase("Must be a US Citizen") is True
    assert contains_negative_phrase("Open to all candidates") is False


def test_us_location_accepts_remote_and_us():
    assert is_us_location("Remote") is True
    assert is_us_location("United States") is True
    assert is_us_location("Charlotte, NC") is True


def test_us_location_rejects_offshore():
    assert is_us_location("Bangalore, India") is False
    assert is_us_location("Hyderabad") is False


def test_posted_within_window_recent():
    today = date.today().isoformat()
    assert posted_within_window(today, days=7) is True


def test_posted_within_window_stale():
    old = (date.today() - timedelta(days=30)).isoformat()
    assert posted_within_window(old, days=7) is False


def test_posted_within_window_unknown_passes():
    # Unknown dates shouldn't be filtered out
    assert posted_within_window("unknown") is True
    assert posted_within_window("") is True


# ---------- passes_hard_filters end-to-end ----------------------------------

def _posting(**overrides) -> JobPosting:
    base = dict(
        source="test",
        company_name="Microsoft",
        job_title="Software Engineer II",
        location="Redmond, WA",
        date_posted=date.today().isoformat(),
        apply_url="https://example.com/job/1",
        job_description_snippet="Looking for a backend engineer with Python.",
    )
    base.update(overrides)
    return JobPosting(**base)


def test_hard_filter_happy_path():
    ok, reason = passes_hard_filters(_posting(), ["software engineer"], None)
    assert ok is True
    assert reason == "ok"


def test_hard_filter_rejects_cleared_role():
    p = _posting(job_title="Software Engineer II - CTJ - Poly")
    ok, reason = passes_hard_filters(p, ["software engineer"], None)
    assert ok is False
    assert reason == "cleared_role"


def test_hard_filter_rejects_offshore():
    p = _posting(location="Bangalore, India")
    ok, reason = passes_hard_filters(p, ["software engineer"], None)
    assert ok is False
    assert reason == "non_us_location"


def test_hard_filter_rejects_negative_phrase():
    p = _posting(job_description_snippet="Must be a US citizen with active clearance.")
    ok, reason = passes_hard_filters(p, ["software engineer"], None)
    assert ok is False
    assert reason == "negative_phrase"


def test_hard_filter_rejects_title_mismatch():
    p = _posting(job_title="Marketing Manager")
    ok, reason = passes_hard_filters(p, ["software engineer"], None)
    assert ok is False
    assert reason == "title_mismatch"


# ---------- Scoring ---------------------------------------------------------

def test_score_picks_up_stack_keywords():
    p = _posting(job_description_snippet="Python, Java, FastAPI, AWS, Kafka.")
    score, _ = score_posting(p)
    assert score >= 4  # 4 stack hits at least


def test_score_sponsorship_signal_boost():
    p = _posting(job_description_snippet="H1B visa sponsorship available for OPT candidates.")
    score, mentioned = score_posting(p)
    assert mentioned == "yes"
    assert score >= 3


def test_score_entry_level_bonus():
    p = _posting(job_title="Junior Software Engineer")
    score, _ = score_posting(p)
    assert score >= 2


def test_score_remote_bonus():
    p = _posting(location="Remote")
    score, _ = score_posting(p)
    assert score >= 1


def test_score_no_signals_zero():
    p = _posting(
        job_title="Software Engineer",
        job_description_snippet="We build things.",
        location="Detroit, MI",
    )
    score, mentioned = score_posting(p)
    assert score == 0
    assert mentioned == "unknown"
