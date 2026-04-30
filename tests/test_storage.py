"""SQLite dedup tests. We override config.DB_PATH to a tmp file per test."""
from __future__ import annotations

from datetime import date

import pytest

import config
from scrapers.base import JobPosting


@pytest.fixture
def tmp_db(tmp_path, monkeypatch):
    """Point config.DB_PATH at a fresh sqlite file for each test."""
    db_file = tmp_path / "jobs_test.db"
    monkeypatch.setattr(config, "DB_PATH", db_file)
    monkeypatch.setattr(config, "JOBS_DIR", tmp_path)
    return db_file


def _posting(url: str, title: str = "Software Engineer") -> JobPosting:
    return JobPosting(
        source="test",
        company_name="Microsoft",
        job_title=title,
        location="Redmond, WA",
        date_posted=date.today().isoformat(),
        apply_url=url,
    )


def test_filter_unseen_first_run_keeps_all(tmp_db):
    from storage import filter_unseen
    postings = [_posting("https://x.com/1"), _posting("https://x.com/2")]
    fresh = filter_unseen(postings)
    assert len(fresh) == 2


def test_mark_seen_then_filter_drops_dupes(tmp_db):
    from storage import filter_unseen, mark_seen
    p1 = _posting("https://x.com/1")
    p2 = _posting("https://x.com/2")
    mark_seen([p1])
    fresh = filter_unseen([p1, p2])
    assert len(fresh) == 1
    assert fresh[0].apply_url == "https://x.com/2"


def test_mark_seen_idempotent(tmp_db):
    from storage import filter_unseen, mark_seen
    p1 = _posting("https://x.com/1")
    mark_seen([p1])
    mark_seen([p1])  # second call should not blow up
    assert filter_unseen([p1]) == []


def test_write_csv_creates_file_with_header(tmp_db, tmp_path):
    from storage import write_csv
    p = _posting("https://x.com/csv")
    p.relevance_score = 5
    out_path = write_csv([p])
    assert out_path.exists()
    contents = out_path.read_text(encoding="utf-8")
    assert "company_name,job_title" in contents.splitlines()[0]
    assert "Microsoft" in contents
    assert "https://x.com/csv" in contents
