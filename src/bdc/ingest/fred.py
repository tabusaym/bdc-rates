"""Daily series from FRED (fredgraph.csv endpoint, no API key needed).

Raw CSVs are saved untouched to data/raw/fred/<SERIES>/<pull_date>.csv.

Point-in-time rule: every observation gets a ``known_date``, the first trading
day on which its value was public by the US close. FRED stores observations by
the date they describe, not the date they were published, so we add a per-series
publication lag in business days (see PUB_LAG_BD). Market series are not
revised after publication, so the latest vintage is used; ALFRED vintages are not
needed for these.
"""
from __future__ import annotations

import datetime as dt
import io
import time

import pandas as pd
import requests

from bdc.utils.paths import RAW

FRED_DIR = RAW / "fred"
URL = "https://fred.stlouisfed.org/graph/fredgraph.csv"

# series -> (description, publication lag in business days relative to the
# observation date, as of the US equity close)
SERIES: dict[str, tuple[str, int]] = {
    # rates (M4)
    "DGS2": ("2Y Treasury constant maturity (H.15, posted ~4:15pm ET same day)", 0),
    "DGS1": ("1Y Treasury constant maturity", 0),
    "DGS6MO": ("6M Treasury constant maturity", 0),
    "DGS3MO": ("3M Treasury constant maturity", 0),
    "DGS10": ("10Y Treasury constant maturity", 0),
    "EFFR": ("Effective fed funds rate (NY Fed, published ~9am next business day)", 1),
    "SOFR": ("SOFR (NY Fed, published ~8am next business day); starts 2018-04-03", 1),
    "DFEDTARU": ("Fed funds target range upper limit (effective date)", 0),
    "DFEDTARL": ("Fed funds target range lower limit (effective date)", 0),
    # controls (M5)
    "BAMLH0A0HYM2": ("ICE BofA US HY OAS. FRED serves only the last ~3 years (ICE licence)", 1),
    "BAA10Y": ("Moody's Baa corporate yield minus 10Y Treasury", 0),
    "VIXCLS": ("CBOE VIX close", 0),
}

_S = requests.Session()


def pull(series: str, start: str = "2010-01-01", pull_date: str | None = None) -> pd.DataFrame:
    """Download (or reuse today's cached) CSV and return [date, value]."""
    pull_date = pull_date or dt.date.today().isoformat()
    dest = FRED_DIR / series / f"{pull_date}.csv"
    if not dest.exists():
        for attempt in range(4):
            r = _S.get(URL, params={"id": series, "cosd": start}, timeout=60)
            if r.status_code == 200 and r.text.startswith("observation_date"):
                break
            time.sleep(2 ** attempt)
        else:
            r.raise_for_status()
            raise RuntimeError(f"FRED returned no CSV for {series}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(r.text)
    return parse(dest.read_text(), series)


def latest_raw(series: str) -> pd.DataFrame:
    files = sorted((FRED_DIR / series).glob("*.csv"))
    if not files:
        return pull(series)
    return parse(files[-1].read_text(), series)


def parse(text: str, series: str) -> pd.DataFrame:
    df = pd.read_csv(io.StringIO(text))
    df.columns = ["date", "value"]
    df["date"] = pd.to_datetime(df["date"])
    df["value"] = pd.to_numeric(df["value"], errors="coerce")  # "." = missing
    df = df.dropna(subset=["value"]).reset_index(drop=True)
    lag = SERIES.get(series, ("", 0))[1]
    df["known_date"] = df["date"] + pd.offsets.BDay(lag) if lag else df["date"]
    df["series"] = series
    return df


def asof_daily(series: str, dates: pd.DatetimeIndex, max_stale_days: int = 10) -> pd.Series:
    """Value of ``series`` known at the close of each date in ``dates`` (no look-ahead).

    Values older than ``max_stale_days`` calendar days are treated as missing, so a
    discontinued or truncated series does not get carried forward silently.
    """
    df = latest_raw(series).sort_values("known_date")
    df["known_date"] = df["known_date"].astype("datetime64[ns]")
    left = pd.DataFrame({"t": pd.DatetimeIndex(dates).sort_values().astype("datetime64[ns]")})
    out = pd.merge_asof(left, df[["known_date", "value", "date"]], left_on="t", right_on="known_date",
                        tolerance=pd.Timedelta(days=max_stale_days))
    return pd.Series(out["value"].to_numpy(), index=out["t"], name=series)


if __name__ == "__main__":
    for s in SERIES:
        d = pull(s)
        print(f"{s:14s} {len(d):6d} rows  {d.date.min().date()} .. {d.date.max().date()}")
