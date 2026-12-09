"""Daily prices, dividends and splits from Yahoo Finance's chart endpoint.

Raw JSON responses are saved untouched to data/raw/prices/yahoo/<TICKER>/<pull_date>.json.
Parsing into a tidy table lives in bdc.clean.prices.

Limitation (logged in reports/m1_data_notes.md): Yahoo drops tickers that
were delisted, so dead BDCs return 404 here and need another source.
"""
from __future__ import annotations

import datetime as dt
import json
import time

import requests

from bdc.utils.paths import RAW

YAHOO_DIR = RAW / "prices" / "yahoo"
URL = "https://query1.finance.yahoo.com/v8/finance/chart/{t}"
_S = requests.Session()
_S.headers["User-Agent"] = "Mozilla/5.0"


def pull(ticker: str, start: str = "2010-01-01", pull_date: str | None = None) -> dict:
    pull_date = pull_date or dt.date.today().isoformat()
    dest = YAHOO_DIR / ticker / f"{pull_date}.json"
    if dest.exists():
        return json.loads(dest.read_text())
    p1 = int(dt.datetime.fromisoformat(start).replace(tzinfo=dt.timezone.utc).timestamp())
    p2 = int(time.time()) + 86400
    params = dict(period1=p1, period2=p2, interval="1d", events="div,split,capitalGain", includeAdjustedClose="true")
    for attempt in range(4):
        r = _S.get(URL.format(t=ticker), params=params, timeout=60)
        if r.status_code in (200, 404):
            break
        time.sleep(2 ** attempt)
    doc = r.json()
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(doc))
    return doc
