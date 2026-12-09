"""Fed funds (CME ZQ) and 3M SOFR (CME SR3) futures prices.

Two sources, same tidy output: one row per (date, contract month) with the
settlement-style price and the implied rate ``100 - price``.

1. Databento (GLBX.MDP3, history from 2010): every contract, live and expired.
   Needs an API key: $DATABENTO_API_KEY or ~/.config/bdc-rates/databento_key
   (never committed). Always call ``databento_cost`` first; the project rule is
   to stay inside the free signup credit and ask before spending money.
2. Yahoo (free): the continuous front-month ``ZQ=F`` (rolls on the first
   trading day of the month, so it is always the current-month contract) and
   contracts that are still trading. Yahoo drops expired contracts, so this
   source cannot give the full curve before ~2025.

Raw responses are saved untouched under data/raw/futures/<source>/.
"""
from __future__ import annotations

import datetime as dt
import io
import json
import os
import time
from pathlib import Path

import pandas as pd
import requests

from bdc.utils.paths import RAW

FUT_DIR = RAW / "futures"
MONTH_CODES = "FGHJKMNQUVXZ"  # Jan..Dec
_S = requests.Session()
_S.headers["User-Agent"] = "Mozilla/5.0"


# --------------------------------------------------------------------------- Yahoo
def _yahoo_chart(symbol: str, start: str, pull_date: str) -> dict:
    dest = FUT_DIR / "yahoo" / symbol.replace("=", "_") / f"{pull_date}.json"
    if dest.exists():
        return json.loads(dest.read_text())
    p1 = int(dt.datetime.fromisoformat(start).replace(tzinfo=dt.timezone.utc).timestamp())
    p2 = int(time.time()) + 86400
    for attempt in range(4):
        r = _S.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}",
                   params=dict(period1=p1, period2=p2, interval="1d"), timeout=60)
        if r.status_code in (200, 404):
            break
        time.sleep(2 ** attempt)
    doc = r.json()
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(doc))
    return doc


def _chart_to_df(doc: dict) -> pd.DataFrame:
    res = (doc.get("chart", {}).get("result") or [None])[0]
    if not res or not res.get("timestamp"):
        return pd.DataFrame(columns=["date", "price"])
    tz = res["meta"].get("exchangeTimezoneName", "America/Chicago")
    idx = pd.to_datetime(res["timestamp"], unit="s", utc=True).tz_convert(tz).tz_localize(None).normalize()
    df = pd.DataFrame({"date": idx, "price": res["indicators"]["quote"][0]["close"]}).dropna()
    return df.drop_duplicates("date", keep="last").reset_index(drop=True)


def yahoo_front_month(start: str = "2010-01-01", pull_date: str | None = None) -> pd.DataFrame:
    """Continuous front-month ZQ=F, labelled with the contract month it represents."""
    pull_date = pull_date or dt.date.today().isoformat()
    df = _chart_to_df(_yahoo_chart("ZQ=F", start, pull_date))
    df = df[df["date"] < pd.Timestamp(pull_date)]  # the pull day's bar is not a final settle
    df["contract_month"] = df["date"].dt.to_period("M")
    df["implied_rate"] = 100 - df["price"]
    df["root"], df["source"] = "ZQ", "yahoo_front"
    return df


def yahoo_live_contracts(root: str = "ZQ", months_ahead: int = 24, pull_date: str | None = None) -> pd.DataFrame:
    """Contracts still trading today (Yahoo symbols like ZQF27.CBT / SR3Z26.CME)."""
    pull_date = pull_date or dt.date.today().isoformat()
    exch = "CBT" if root == "ZQ" else "CME"
    first = pd.Period(pull_date, "M")
    out = []
    for k in range(months_ahead + 1):
        m = first + k
        sym = f"{root}{MONTH_CODES[m.month - 1]}{m.year % 100:02d}.{exch}"
        df = _chart_to_df(_yahoo_chart(sym, "2015-01-01", pull_date))
        if df.empty:
            continue
        df["contract_month"], df["symbol"] = m, sym
        out.append(df)
    if not out:
        return pd.DataFrame()
    df = pd.concat(out, ignore_index=True)
    df["implied_rate"] = 100 - df["price"]
    df["root"], df["source"] = root, "yahoo_contract"
    return df


# ----------------------------------------------------------------------- Databento
DB_HUB = "https://hub.databento.com/v0"


def databento_key() -> str | None:
    k = os.environ.get("DATABENTO_API_KEY")
    f = Path.home() / ".config" / "bdc-rates" / "databento_key"
    if not k and f.exists():
        k = f.read_text().strip()
    return k or None


def _db_params(root: str, schema: str, start: str, end: str) -> dict:
    return dict(dataset="GLBX.MDP3", symbols=f"{root}.FUT", stype_in="parent", schema=schema,
                start=start, end=end)


def databento_cost(root: str = "ZQ", schema: str = "statistics", start: str = "2011-01-01",
                   end: str | None = None) -> float:
    """USD cost of a request, from Databento's free metadata endpoint."""
    end = end or dt.date.today().isoformat()
    r = _S.get(f"{DB_HUB}/metadata.get_cost", params=_db_params(root, schema, start, end),
               auth=(databento_key(), ""), timeout=60)
    r.raise_for_status()
    return float(r.json())


def databento_pull(root: str = "ZQ", schema: str = "statistics", start: str = "2011-01-01",
                   end: str | None = None, max_usd: float = 25.0) -> Path:
    """Download one request as CSV into data/raw/futures/databento/. Refuses above ``max_usd``."""
    end = end or dt.date.today().isoformat()
    dest = FUT_DIR / "databento" / f"{root}_{schema}_{start}_{end}.csv.zst"
    if dest.exists():
        return dest
    cost = databento_cost(root, schema, start, end)
    if cost > max_usd:
        raise RuntimeError(f"Databento {root} {schema} would cost ${cost:.2f} > max_usd={max_usd}")
    p = {**_db_params(root, schema, start, end), "encoding": "csv", "compression": "zstd",
         "pretty_px": "true", "pretty_ts": "true", "map_symbols": "true"}
    r = _S.post(f"{DB_HUB}/timeseries.get_range", data=p, auth=(databento_key(), ""), timeout=600, stream=True)
    r.raise_for_status()
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".part")
    with open(tmp, "wb") as fh:
        for chunk in r.iter_content(1 << 20):
            fh.write(chunk)
    tmp.replace(dest)
    return dest


def _contract_month(symbol: str) -> pd.Period | None:
    """'ZQZ4' / 'ZQZ24' / 'SR3H25' -> Period. Single-digit years are resolved to 2010-2029."""
    s = symbol.strip()
    for root in ("SR3", "ZQ"):
        if s.startswith(root):
            rest = s[len(root):]
            break
    else:
        return None
    if len(rest) < 2 or rest[0] not in MONTH_CODES or not rest[1:].isdigit() or "-" in s:
        return None
    y = int(rest[1:])
    y = 2000 + y if y >= 10 else (2010 + y if y >= 0 else None)
    return pd.Period(year=y, month=MONTH_CODES.index(rest[0]) + 1, freq="M")


def parse_databento_settlements(path: Path) -> pd.DataFrame:
    """Settlement prices (stat_type 3) from a statistics CSV -> date, contract_month, price.

    Databento single-digit year codes are ambiguous across decades; the
    resolver above assumes 2010-2029, and a contract is dropped if its implied
    expiry is before the trade date (an expired symbol reused a decade later).
    """
    import zstandard  # optional dependency, only needed for Databento files

    with open(path, "rb") as fh:
        raw = zstandard.ZstdDecompressor().stream_reader(fh).read()
    df = pd.read_csv(io.BytesIO(raw))
    df = df[df["stat_type"] == 3]  # settlement price
    df["date"] = pd.to_datetime(df["ts_ref"].where(df["ts_ref"].notna(), df["ts_event"]), utc=True,
                                format="mixed").dt.tz_convert("America/Chicago").dt.tz_localize(None).dt.normalize()
    df["contract_month"] = df["symbol"].map(_contract_month)
    df = df.dropna(subset=["contract_month"])
    df = df[df["contract_month"] >= df["date"].dt.to_period("M")]
    df = (df.sort_values("ts_recv").drop_duplicates(["date", "symbol"], keep="last")
            .rename(columns={"price": "price"}))
    out = df[["date", "contract_month", "symbol", "price"]].copy()
    out["implied_rate"] = 100 - out["price"]
    return out.reset_index(drop=True)
