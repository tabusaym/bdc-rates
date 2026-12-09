"""Parse raw Yahoo chart JSON into a tidy daily price panel.

Conventions
  close        split-adjusted close as served by Yahoo (NOT dividend-adjusted)
  close_raw    close as actually printed that day (splits undone). Use this
               against reported NAV per share, which is never split-adjusted
               retroactively in old filings.
  div          cash dividend per share on its ex-date, split-adjusted
  div_raw      same, in that day's share units
  tr_index     own total-return index (dividends reinvested at the ex-date
               close), built from close + div; checked against Yahoo adjclose
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd


def parse_chart(path: Path) -> tuple[pd.DataFrame, dict]:
    doc = json.loads(Path(path).read_text())
    res = doc["chart"]["result"][0]
    meta = res["meta"]
    tz = meta.get("exchangeTimezoneName", "America/New_York")
    idx = pd.to_datetime(res["timestamp"], unit="s", utc=True).tz_convert(tz).tz_localize(None).normalize()
    q = res["indicators"]["quote"][0]
    df = pd.DataFrame({"open": q["open"], "high": q["high"], "low": q["low"], "close": q["close"],
                       "volume": q["volume"]}, index=idx)
    df["adjclose"] = res["indicators"].get("adjclose", [{}])[0].get("adjclose", np.nan)
    df.index.name = "date"
    df = df[~df.index.duplicated(keep="last")].sort_index()

    ev = res.get("events", {})
    divs = pd.Series({pd.Timestamp(int(k), unit="s").normalize(): v["amount"] for k, v in ev.get("dividends", {}).items()}, dtype=float)
    spl = pd.Series({pd.Timestamp(int(k), unit="s").normalize(): v["numerator"] / v["denominator"] for k, v in ev.get("splits", {}).items()}, dtype=float)
    df["div"] = divs.groupby(level=0).sum().reindex(df.index).fillna(0.0)
    df["split_ratio"] = spl.groupby(level=0).prod().reindex(df.index).fillna(1.0)
    unmatched = set(divs.index) - set(df.index)
    if unmatched:
        meta = {**meta, "unmatched_dividend_dates": sorted(str(d.date()) for d in unmatched)}

    # factor to undo split adjustment: product of split ratios strictly after t
    after = df["split_ratio"][::-1].cumprod()[::-1].shift(-1).fillna(1.0)
    df["close_raw"] = df["close"] * after
    df["div_raw"] = df["div"] * after

    df = df.dropna(subset=["close"])
    gross = (df["close"] + df["div"]) / df["close"].shift(1)
    df["ret_tr"] = gross - 1
    df["tr_index"] = gross.fillna(1.0).cumprod()
    df["ret_px"] = df["close"].pct_change()
    df["ret_yahoo_adj"] = df["adjclose"].pct_change()
    return df.reset_index(), meta


def parse_tiingo(path: Path) -> tuple[pd.DataFrame, dict]:
    """Same output columns as parse_chart. Tiingo `close` is unadjusted (as printed);
    `splitFactor` on the split date uses the same convention as Yahoo (2.0 = 2-for-1)."""
    doc = json.loads(Path(path).read_text())
    meta = doc["meta"]
    p = pd.DataFrame(doc["prices"])
    p["date"] = pd.to_datetime(p["date"]).dt.tz_localize(None).dt.normalize()
    p = p.sort_values("date").drop_duplicates("date", keep="last").reset_index(drop=True)
    after = p["splitFactor"][::-1].cumprod()[::-1].shift(-1).fillna(1.0)
    df = pd.DataFrame({"date": p.date, "open": p.open / after, "high": p.high / after, "low": p.low / after,
                       "close": p.close / after, "volume": p.volume * after, "adjclose": p.adjClose,
                       "div": p.divCash / after, "split_ratio": p.splitFactor,
                       "close_raw": p.close, "div_raw": p.divCash})
    gross = (df["close"] + df["div"]) / df["close"].shift(1)
    df["ret_tr"] = gross - 1
    df["tr_index"] = gross.fillna(1.0).cumprod()
    df["ret_px"] = df["close"].pct_change()
    df["ret_yahoo_adj"] = df["adjclose"].pct_change()  # Tiingo adjClose; name kept for one schema
    return df, {"longName": meta.get("name"), "startDate": meta.get("startDate"), "endDate": meta.get("endDate")}
