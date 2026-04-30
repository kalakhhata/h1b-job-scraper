# H-1B Job Scraper

A Python job scraper that surfaces entry-level SWE / backend / GenAI roles from companies with a proven H-1B sponsorship history. Built for F-1 OPT students who can't afford to waste applications on no-sponsor postings.

> Built by Om Patel — documenting my F-1 OPT job search.

## What it does

- Scrapes Indeed, ZipRecruiter (via [python-jobspy](https://github.com/Bunsly/JobSpy)) and LinkedIn's public guest endpoints — no login required.
- Hard-filters against a 40+ company H-1B sponsor seed list (fuzzy name matching), title keywords, US location, posting age, and cleared-role markers (`CTJ`, `TS/SCI`, `polygraph`, `US citizen`, etc.).
- Soft-scores each match on entry-level cues, stack keywords (Python/Java/FastAPI/Kafka/AWS/LLM/RAG), remote/hybrid, salary floor, and explicit sponsorship mentions.
- SQLite-backed 30-day dedup — you never see the same posting twice.
- Writes a daily CSV to `data/jobs/jobs_YYYY-MM-DD.csv`.
- Optional Gmail SMTP HTML digest of the top 10 matches.
- Runs once with `--test`, or schedules a daily 8 AM run (configurable).

## Setup

```bash
git clone https://github.com/YOUR_USERNAME/h1b-job-scraper.git
cd h1b-job-scraper
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                # then edit with your Gmail creds
```

### If `pip install python-jobspy` fails

On Python 3.13 / macOS with modern Xcode, jobspy's pinned `numpy==1.26.3` fails to compile. Workaround:

```bash
pip install tls-client markdownify regex pandas beautifulsoup4 lxml pydantic
pip install python-jobspy --no-deps
```

jobspy works fine with newer numpy/pandas despite the warnings.

### Gmail App Password setup

The email digest uses Gmail SMTP, which requires an **App Password** — not your regular password.

1. Enable **2-Step Verification** at [myaccount.google.com/security](https://myaccount.google.com/security).
2. Generate an app password at [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords).
3. Google shows it as `xxxx xxxx xxxx xxxx` — **remove the spaces** when pasting into `.env`. Python's `smtplib` sends the value as-is and Gmail rejects the spaced form with 535 BadCredentials.
4. No quotes around the value. `.env` should look like:
   ```
   GMAIL_USER=you@gmail.com
   GMAIL_APP_PASSWORD=abcdefghijklmnop
   RECIPIENT_EMAIL=you@gmail.com
   ```

Email is optional — without it, the CSV still writes every run.

## Run

```bash
# One-off run (recommended for first test)
python main.py --test

# Limit to specific companies
python main.py --company "TCS" "Cognizant" "LTIMindtree"

# Override keywords
python main.py --keywords "genai engineer" "rag developer"

# Scheduled daily (runs once immediately, then every day at RUN_HOUR)
python main.py
```

A typical run takes 3–4 minutes and produces ~15–25 matched jobs out of ~500 scraped.

## Adding companies to the sponsor list

Edit `data/h1b_companies.json`. Each entry takes `name`, optional `aliases`, and `tier`.

```json
{
  "name": "NewCompany",
  "aliases": ["New Co", "NewCo Inc"],
  "tier": "A"
}
```

Validate sponsorship history first at [myvisajobs.com](https://myvisajobs.com/Search_Visa_Sponsors.aspx) or [h1bgrader.com](https://h1bgrader.com).

## Configuration

All tunables live in `config.py`:

| Setting | Purpose |
|---|---|
| `DEFAULT_KEYWORDS` | Title keywords to match (SDE, SWE, backend engineer, etc.) |
| `NEGATIVE_PHRASES` | Description-level kill-phrases (citizenship, clearance) |
| `TITLE_NEGATIVE_PHRASES` | Title-only kill-phrases (CTJ, TS/SCI) |
| `STACK_KEYWORDS` | Tech stack terms that boost score |
| `SPONSORSHIP_SIGNALS` | Phrases like "H1B", "visa sponsorship" that boost score |
| `SALARY_FLOOR` | Minimum posted salary to get the salary bonus |
| `POSTED_WITHIN_DAYS` | Max posting age (default 7) |
| `RUN_HOUR` | Hour of day for scheduled mode (24h, default 8) |

## Project structure

```
h1b_job_scraper/
|-- main.py                 # entry point; orchestrates the pipeline
|-- config.py               # all tunables
|-- storage.py              # SQLite dedup + CSV writer
|-- requirements.txt
|-- .env.example
|-- scrapers/
|   |-- base.py             # BaseScraper: retries, UA rotation, rate limit
|   |-- indeed.py           # direct Indeed scraper (mostly superseded by jobspy)
|   |-- linkedin.py         # LinkedIn guest search + detail hydration
|   |-- jobspy_source.py    # jobspy wrapper (Indeed + ZipRecruiter)
|-- filters/
|   |-- sponsor_check.py    # fuzzy company match against seed list
|   |-- keyword_filter.py   # hard filters
|   |-- score.py            # soft scoring
|-- notifier/
|   |-- email_sender.py     # Gmail SMTP digest
|-- data/
    |-- h1b_companies.json  # sponsor seed list (tracked)
    |-- jobs.db             # SQLite dedup state (gitignored)
    |-- jobs/               # CSV output (gitignored)
```

## Pipeline

```mermaid
flowchart LR
    A[JobSpy<br/>Indeed] --> M[Merge sources]
    B[LinkedIn<br/>guest API] --> M
    M --> S[Sponsor match<br/>fuzzy name lookup]
    S --> H[Hard filters<br/>title, location, age,<br/>cleared-role, negatives]
    H --> Y[Hydrate LinkedIn<br/>detail pages]
    Y --> R[Soft score<br/>stack, salary, signals]
    R --> D[SQLite dedup<br/>30-day window]
    D --> O[CSV + Email digest]
```

LinkedIn hydration (fetching each posting's detail page for description/salary) runs only on filter survivors — typically ~20 postings — which keeps runtime under 4 minutes instead of 15+.

## Scoring rubric

Each posting that survives hard filters gets soft-scored. Higher score = better fit.

| Signal | Points | Source |
|---|---|---|
| Stack keyword in description (Python, Java, FastAPI, Kafka, Redis, AWS, RAG, LLM, etc.) | +1 each | `STACK_KEYWORDS` in `config.py` |
| Entry-level cue in title (junior, associate, new grad, " I ", etc.) | +2 | `ENTRY_LEVEL_KEYWORDS` |
| Salary parsed and floor met (>= `$65k` by default) | +1 | jobspy salary fields |
| Remote or hybrid in location | +1 | location string |
| Sponsorship signal in description (`H1B`, `H-1B`, `OPT`, `visa sponsorship`) | +3 | `SPONSORSHIP_SIGNALS` |

The result is sorted descending. The email digest sends the top 10. Scoring weights are intentionally simple — they're tunable in `config.py` without touching code.

## Example output

```
| # | Company     | Title                    | Location        | Posted     | Score | Apply Link  |
|---|-------------|--------------------------|-----------------|------------|-------|-------------|
| 1 | Microsoft   | Software Engineer        | United States   | 2026-04-23 | 4     | https://... |
| 2 | Infosys     | Python Developer         | Jersey City, NJ | 2026-04-22 | 3     | https://... |
| 3 | LTIMindtree | Python Developer         | Charlotte, NC   | 2026-04-17 | 2     | https://... |
| 4 | Netflix     | Software Engineer L4/L5  | United States   | 2026-04-23 | 1     | https://... |
```

## Troubleshooting

**Glassdoor 400 "location not parsed"** — jobspy's Glassdoor adapter is picky. Already dropped from `SITES` in `scrapers/jobspy_source.py`. Indeed + ZipRecruiter cover the same market.

**LinkedIn scores all 0** — card previews don't include the description. The scraper hydrates the detail page for filter survivors; if that's broken, selectors in `scrapers/linkedin.py:_hydrate()` may need updating (LinkedIn changes markup often).

**Email 535 BadCredentials** — 99% of the time it's spaces in the App Password, quotes around the value in `.env`, or 2SV not actually enabled. Diagnostic:

```bash
python -c "import os; from dotenv import load_dotenv; load_dotenv('.env'); \
p=os.getenv('GMAIL_APP_PASSWORD',''); \
print(f'len={len(p)} spaces={chr(32) in p} quotes={chr(34) in p}')"
```

Expected: `len=16 spaces=False quotes=False`.

**Indeed 403/401** — the direct `IndeedScraper` gets blocked often. JobSpy's `tls-client`-based adapter handles fingerprinting better and is the primary source.

## Notes

Scrapers break when sites change their markup. Check logs for `0 cards` or empty rows, then inspect the current HTML and update selectors in the relevant scraper. The `BaseScraper` handles 429s, retries, and UA rotation for you.

This tool is for personal research. Respect each site's robots.txt and rate limits. Don't abuse the free endpoints.

## Contributors

Thanks to everyone who has helped improve this project:

- [@DathwikK](https://github.com/DathwikK) — type hints, deprecated API fixes, configurable email digest (v0.2.0)

PRs welcome. If you hit a bug or have an improvement, open an issue first so we can discuss the approach before you sink time into a PR.

## License

MIT — use it, fork it, make it better.
