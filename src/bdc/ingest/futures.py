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
DB_HUB = "https://hist.databento.com/v0"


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


def _contract_month(symbol: str, trade_date: pd.Timestamp) -> pd.Period | None:
    """'ZQZ4' / 'ZQZ24' / 'SR3H5' -> Period. A single-digit year is resolved to the
    first year >= the trade date's year with that last digit (CME lists < 10 years out).
    Spreads ('ZQZ4-ZQF5') and anything else return None."""
    s = symbol.strip()
    if "-" in s or ":" in s:
        return None
    for root in ("SR3", "ZQ"):
        if s.startswith(root):
            rest = s[len(root):]
            break
    else:
        return None
    if len(rest) < 2 or rest[0] not in MONTH_CODES or not rest[1:].isdigit():
        return None
    month = MONTH_CODES.index(rest[0]) + 1
    if len(rest) == 2:
        y0 = trade_date.year
        y = y0 + (int(rest[1]) - y0 % 10) % 10
        if pd.Period(year=y, month=month, freq="M") < trade_date.to_period("M"):
            y += 10
    else:
        y = 2000 + int(rest[1:])
    return pd.Period(year=y, month=month, freq="M")


def parse_databento_settlements(path: Path, chunksize: int = 2_000_000) -> pd.DataFrame:
    """Settlement prices (stat_type 3) from a statistics CSV -> date, contract_month, symbol, price, final.

    Streams the file (it is several GB uncompressed). ``ts_ref`` is the trading
    session the settlement belongs to; the last message per (session, symbol)
    wins, so a final settlement replaces a preliminary one.
    """
    import zstandard  # optional dependency: pip install .[databento]

    cols = ["ts_recv", "ts_ref", "price", "stat_type", "stat_flags", "symbol"]
    parts = []
    with open(path, "rb") as fh, zstandard.ZstdDecompressor().stream_reader(fh) as zr:
        text = io.TextIOWrapper(zr, encoding="utf-8")
        for ch in pd.read_csv(text, usecols=cols, chunksize=chunksize):
            ch = ch[(ch["stat_type"] == 3) & ~ch["symbol"].str.contains("-", regex=False)]
            if len(ch):
                parts.append(ch)
    df = pd.concat(parts, ignore_index=True)
    ref = pd.to_datetime(df["ts_ref"], utc=True, format="ISO8601", errors="coerce")
    n_bad = int(ref.isna().sum())
    if n_bad:
        print(f"parse_databento_settlements: dropped {n_bad} rebroadcast settlements with no ts_ref")
    df, ref = df[ref.notna()], ref[ref.notna()]
    # ts_ref is 00:00 UTC of the CME trade date (the Monday session that opens Sunday
    # evening has Monday's ts_ref), so the UTC calendar date is the trade date.
    # Rows without ts_ref are open-of-session rebroadcasts of an earlier settlement.
    df["date"] = ref.dt.tz_localize(None).dt.normalize()
    # stat_flags bit 0 = final settlement; prefer final, then the latest message
    df["final"] = (df["stat_flags"] & 1).astype(bool)
    df = df.sort_values(["final", "ts_recv"]).drop_duplicates(["date", "symbol"], keep="last")
    df["contract_month"] = [_contract_month(sym, d) for sym, d in zip(df["symbol"], df["date"])]
    df = df.dropna(subset=["contract_month"])
    out = df[["date", "contract_month", "symbol", "price", "final"]].sort_values(["date", "contract_month"])
    out["implied_rate"] = 100 - out["price"]
    return out.reset_index(drop=True)
