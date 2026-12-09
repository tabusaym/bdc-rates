"""Market controls (M5), daily from 2012, point-in-time at the US close.

ETFs (Yahoo, total-return index built from close + dividends):
  SPY  S&P 500            IWM  Russell 2000        KRE  regional banks
  BIZD BDC sector (2013-02 on)                     BKLN, SRLN leveraged loans (SRLN 2013-04 on)
  HYG, JNK high-yield bonds (credit control with full 2012+ history)
FRED:
  hy_oas  ICE BofA HY OAS. FRED only serves the last ~3 years (2023-12 on) because
          of ICE licensing, so it cannot be the main credit control for 2012+.
  baa10y  Moody's Baa minus 10Y Treasury: long-history credit spread substitute.
  vix     CBOE VIX close.

Every column is what was known at the close of ``date``: ETF closes and VIX are
same-day, HY OAS is published the next morning (1 business day lag, see
bdc.ingest.fred.SERIES).
"""
from __future__ import annotations

import pandas as pd

from bdc.clean.prices import parse_chart
from bdc.ingest import fred
from bdc.ingest import prices as yahoo
from bdc.utils.paths import PROCESSED

ETFS = ["SPY", "IWM", "KRE", "BIZD", "BKLN", "SRLN", "HYG", "JNK"]
FRED_COLS = {"BAMLH0A0HYM2": "hy_oas", "BAA10Y": "baa10y", "VIXCLS": "vix"}
START = "2012-01-01"


def etf_panel(tickers=ETFS) -> pd.DataFrame:
    frames = []
    for t in tickers:
        files = sorted((yahoo.YAHOO_DIR / t).glob("*.json"))
        if not files:
            yahoo.pull(t)
            files = sorted((yahoo.YAHOO_DIR / t).glob("*.json"))
        df, _ = parse_chart(files[-1])
        today = pd.Timestamp(files[-1].stem)
        df = df[df["date"] < today]  # the pull day's bar may be intraday
        frames.append(df[["date", "close", "tr_index", "ret_tr"]].assign(ticker=t))
    return pd.concat(frames, ignore_index=True)


def build_daily(start: str = START) -> pd.DataFrame:
    etf = etf_panel()
    spy_days = etf.loc[etf.ticker == "SPY", "date"]
    dates = pd.DatetimeIndex(sorted(spy_days[spy_days >= start]))
    wide_tr = etf.pivot(index="date", columns="ticker", values="tr_index").reindex(dates)
    out = pd.DataFrame(index=dates)
    out.index.name = "date"
    for t in ETFS:
        s = wide_tr[t]
        out[f"{t.lower()}_tr"] = s
        out[f"{t.lower()}_ret"] = s / s.shift(1) - 1  # NaN across gaps, never filled forward
    for sid, col in FRED_COLS.items():
        out[col] = fred.asof_daily(sid, dates).to_numpy()
        out[f"d_{col}"] = out[col].diff()
    return out.reset_index()


def to_weekly(daily: pd.DataFrame) -> pd.DataFrame:
    """Friday (or last trading day of the week) snapshot: levels at week end,
    compounded returns and level changes over the week."""
    d = daily.set_index("date")
    wk = d.index.to_period("W-FRI")
    last = d.groupby(wk).tail(1)
    res = pd.DataFrame(index=last.index)
    for c in d.columns:
        if c.endswith("_tr"):
            res[c] = last[c]
            res[c.replace("_tr", "_ret")] = last[c] / last[c].shift(1) - 1
        elif c in FRED_COLS.values():
            res[c] = last[c]
            res[f"d_{c}"] = last[c].diff()
    return res.reset_index()


def main():
    d = build_daily()
    PROCESSED.mkdir(parents=True, exist_ok=True)
    d.to_parquet(PROCESSED / "controls_daily.parquet", index=False)
    w = to_weekly(d)
    w.to_parquet(PROCESSED / "controls_weekly.parquet", index=False)
    cov = d.drop(columns="date").notna().groupby(d["date"].dt.year).mean().round(2)
    print(cov[[c for c in cov.columns if not c.startswith("d_") and not c.endswith("_ret")]].to_string())


if __name__ == "__main__":
    main()
