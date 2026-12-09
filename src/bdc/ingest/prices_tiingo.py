"""Daily prices for dead BDCs from Tiingo (free tier keeps delisted tickers).

Token is read from $TIINGO_API_KEY or ~/.config/bdc-rates/tiingo_token (never
committed). If the environment injects the Authorization header itself (a
network secret), no token is needed here. Raw JSON is saved untouched to
data/raw/prices/tiingo/<TICKER>/<pull_date>.json.
"""
from __future__ import annotations

import datetime as dt
import json
import os
from pathlib import Path

import requests

from bdc.utils.paths import RAW

TIINGO_DIR = RAW / "prices" / "tiingo"


def _headers() -> dict:
    tok = os.environ.get("TIINGO_API_KEY")
    f = Path.home() / ".config" / "bdc-rates" / "tiingo_token"
    if not tok and f.exists():
        tok = f.read_text().strip()
    return {"Authorization": f"Token {tok}"} if tok else {}


def pull(ticker: str, start: str = "2010-01-01", pull_date: str | None = None) -> dict:
    pull_date = pull_date or dt.date.today().isoformat()
    dest = TIINGO_DIR / ticker / f"{pull_date}.json"
    if dest.exists():
        return json.loads(dest.read_text())
    base = f"https://api.tiingo.com/tiingo/daily/{ticker}"
    meta = requests.get(base, headers=_headers(), timeout=60).json()
    prices = requests.get(base + "/prices", params={"startDate": start}, headers=_headers(), timeout=120).json()
    if not isinstance(prices, list) or not prices or "detail" in meta:
        raise RuntimeError(f"Tiingo error for {ticker}: {meta.get('detail') or prices}")  # don't cache errors
    doc = {"meta": meta, "prices": prices}
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(doc))
    return doc
