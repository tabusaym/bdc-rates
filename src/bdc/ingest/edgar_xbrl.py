"""Download EDGAR XBRL company facts (all tagged values a company ever filed).

Each fact carries the period it describes (end), the form and accession it
came from, and the date it was filed. Raw JSON is cached under
data/raw/edgar/companyfacts/ and never edited.
"""
from __future__ import annotations

import json

from bdc.utils.http import cached_download
from bdc.utils.paths import RAW

FACTS_DIR = RAW / "edgar" / "companyfacts"


def fetch(cik: int, refresh: bool = False) -> dict | None:
    dest = FACTS_DIR / f"CIK{cik:010d}.json"
    try:
        cached_download(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json", dest, refresh=refresh)
    except Exception as e:  # some old filers have no XBRL facts (404)
        print("no companyfacts", cik, e)
        return None
    return json.loads(dest.read_text())
