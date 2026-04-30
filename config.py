"""Global configuration for the H-1B job scraper."""
from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

ROOT_DIR = Path(__file__).resolve().parent
DATA_DIR = ROOT_DIR / "data"
JOBS_DIR = DATA_DIR / "jobs"
DB_PATH = DATA_DIR / "jobs.db"
SPONSOR_FILE = DATA_DIR / "h1b_companies.json"

JOBS_DIR.mkdir(parents=True, exist_ok=True)

# --- Search defaults -------------------------------------------------------
DEFAULT_KEYWORDS = [
    "software engineer",
    "backend engineer",
    "java developer",
    "python developer",
    "full stack developer",
    "software developer",
    "genai engineer",
    "ml engineer",
    "data engineer",
    "associate engineer",
    "programmer analyst",
    # common abbreviations seen in real postings
    "sde",
    "swe",
    "member of technical staff",
]

LOCATION = "United States"
POSTED_WITHIN_DAYS = 7

# --- Hard negative filters -------------------------------------------------
NEGATIVE_PHRASES = [
    "will not sponsor",
    "no sponsorship",
    "without sponsorship",
    "permanently and without restriction",
    "us citizen",
    "u.s. citizen",
    "security clearance required",
    "active clearance",
    "secret clearance",
    "top secret",
    "ts/sci",
    "itar",
    "polygraph",
    "cleared to join",
]

# Title-only negatives — short/surgical matches that would false-positive
# in long descriptions. Checked case-insensitively against the title alone.
TITLE_NEGATIVE_PHRASES = [
    "ctj",           # Microsoft's "Cleared To Join" marker
    "- poly",        # "... - Poly" polygraph tag
    "ts/sci",
    "top secret",
    "govt cloud",
    "gov cloud",
    "public trust",
]

# --- Soft scoring signals --------------------------------------------------
ENTRY_LEVEL_KEYWORDS = ["entry", "associate", "junior", "new grad", "i - ", " i "]

STACK_KEYWORDS = [
    "python", "java", "fastapi", "spring boot", "kafka", "redis",
    "docker", "kubernetes", "aws", "rest api", "microservices",
    "generative ai", "rag", "llm", "distributed systems",
]

SPONSORSHIP_SIGNALS = ["sponsorship available", "h1b", "h-1b", "opt", "visa sponsorship"]

SALARY_FLOOR = 65_000

# --- Networking ------------------------------------------------------------
REQUEST_TIMEOUT = 15
MIN_DELAY_SEC = 2.0
MAX_DELAY_SEC = 3.5
MAX_RETRIES = 3

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_4) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0",
]

# --- Email -----------------------------------------------------------------
GMAIL_USER = os.getenv("GMAIL_USER", "")
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD", "")
RECIPIENT_EMAIL = os.getenv("RECIPIENT_EMAIL", GMAIL_USER)
SERPAPI_KEY = os.getenv("SERPAPI_KEY", "")
RUN_HOUR = int(os.getenv("RUN_HOUR", "8"))
EMAIL_DIGEST_DESCRIPTION = os.getenv(
    "EMAIL_DIGEST_DESCRIPTION",
    "H-1B-friendly entry-level SWE roles scored for Python, Java, FastAPI, distributed systems."
)
EMAIL_DIGEST_FOOTER = os.getenv(
    "EMAIL_DIGEST_FOOTER",
    "Built by Om Patel — documenting my F-1 OPT job search."
)

# --- Dedup -----------------------------------------------------------------
DEDUP_WINDOW_DAYS = 30
