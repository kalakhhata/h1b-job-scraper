"""H-1B sponsor verification. Loads seed list and does fuzzy matching on company names."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Optional

import config


class SponsorRegistry:
    """Lookup-optimized registry of known H-1B sponsor companies."""

    def __init__(self, sponsors: list[dict]) -> None:
        self._sponsors = sponsors
        self._index: dict[str, str] = {}
        for s in sponsors:
            canonical = s["name"]
            for name in [canonical, *s.get("aliases", [])]:
                self._index[_normalize(name)] = canonical

    def is_sponsor(self, company_name: str) -> bool:
        return self.canonical(company_name) is not None

    def canonical(self, company_name: str) -> Optional[str]:
        if not company_name:
            return None
        norm = _normalize(company_name)
        if norm in self._index:
            return self._index[norm]
        for key, canonical in self._index.items():
            if len(key) >= 4 and (key in norm or norm in key):
                return canonical
        return None

    @property
    def companies(self) -> list[str]:
        return [s["name"] for s in self._sponsors]


def _normalize(s: str) -> str:
    s = s.lower()
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    s = re.sub(r"\b(inc|llc|ltd|limited|corp|corporation|co|plc|gmbh|sa|ag|group|solutions|systems|technologies|technology)\b",
               " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def load_sponsors(path: Path = config.SPONSOR_FILE) -> SponsorRegistry:
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return SponsorRegistry(data.get("sponsors", []))
