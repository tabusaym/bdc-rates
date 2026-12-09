"""Download EDGAR submissions JSON (company metadata + full filing history).

Raw JSON is cached under data/raw/edgar/submissions/ and never edited. Older
filings beyond the first 1000 live in extra pages listed under filings.files.
"""
from __future__ import annotations

import json

import pandas as pd

from bdc.utils.http import cached_download
from bdc.utils.paths import RAW

SUB_DIR = RAW / "edgar" / "submissions"


def fetch(cik: int, refresh: bool = False) -> dict:
    main = cached_download(f"https://data.sec.gov/submissions/CIK{cik:010d}.json",
                           SUB_DIR / f"CIK{cik:010d}.json", refresh=refresh)
    doc = json.loads(main.read_text())
    for f in doc.get("filings", {}).get("files", []):
        cached_download(f"https://data.sec.gov/submissions/{f['name']}", SUB_DIR / f["name"], refresh=refresh)
    return doc


def filings(cik: int) -> pd.DataFrame:
    doc = json.loads((SUB_DIR / f"CIK{cik:010d}.json").read_text())
    parts = [pd.DataFrame(doc["filings"]["recent"])]
    for f in doc["filings"].get("files", []):
        parts.append(pd.DataFrame(json.loads((SUB_DIR / f["name"]).read_text())))
    df = pd.concat(parts, ignore_index=True)
    df["cik"] = cik
    return df
