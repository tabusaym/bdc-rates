"""Build data/processed/prices_daily.parquet and the M1 price coverage report.

Only the CURRENT ticker of each company is trusted: Yahoo serves the full
history under the latest ticker after a rename, and drops dead tickers. Dead
or old tickers that "resolve" on Yahoo are usually a different security that
reused the symbol (e.g. SUNS, TINY, TAXI), so they are never used.
"""
from __future__ import annotations

import pandas as pd

from bdc.clean.prices import parse_chart, parse_tiingo
from bdc.ingest.prices import YAHOO_DIR
from bdc.ingest.prices_tiingo import TIINGO_DIR
from bdc.utils.paths import PROCESSED, REPORTS

SAMPLE_START = pd.Timestamp("2012-01-01")
TODAY = pd.Timestamp.today().normalize()

u = pd.read_parquet(PROCESSED / "universe.parquet")
th = pd.read_parquet(PROCESSED / "ticker_history.parquet")

panels, rows = [], []
for r in u.itertuples():
    spells = th[th.cik == r.cik].sort_values("start")
    cur = spells[spells.end.isna()]
    win_start = max(x for x in [SAMPLE_START, r.listed, r.bdc_start] if pd.notna(x))
    win_end = min(x for x in [TODAY, r.delisted, r.bdc_end] if pd.notna(x))
    rec = dict(cik=r.cik, name=r.name, fate=r.fate, need_start=win_start.date(), need_end=win_end.date(),
               tickers="/".join(spells.ticker))
    if win_end <= win_start:
        rows.append({**rec, "status": "outside sample"}); continue
    files = sorted((YAHOO_DIR / cur.ticker.iloc[0]).glob("*.json")) if len(cur) else []
    df = None
    if files:
        try:
            df, meta = parse_chart(files[-1])
        except (KeyError, TypeError, IndexError):
            df = None
    source, src_ticker = "yahoo", (cur.ticker.iloc[0] if len(cur) else None)
    if df is None and r.dead:
        # dead names: Tiingo keeps delisted tickers, keyed by the LAST ticker used
        last = spells.ticker.iloc[-1]
        tf = sorted((TIINGO_DIR / last).glob("*.json"))
        if tf:
            df, meta = parse_tiingo(tf[-1])
            source, src_ticker = "tiingo", last
    if df is None:
        rows.append({**rec, "status": "NO FREE SOURCE (dead ticker)"}); continue
    df = df[(df.date >= win_start - pd.Timedelta(days=10)) & (df.date <= win_end)].copy()
    df["cik"] = r.cik
    df["source_ticker"] = src_ticker
    df["source"] = source
    # ticker in force on each date
    df["ticker"] = None
    for s in spells.itertuples():
        m = (df.date >= s.start) & (df.date < (s.end if pd.notna(s.end) else TODAY + pd.Timedelta(days=1)))
        df.loc[m, "ticker"] = s.ticker
    df["in_window"] = (df.date >= win_start) & (df.date <= win_end)
    got = df[df.in_window]
    bdays = len(pd.bdate_range(win_start, win_end))
    first_gap = (got.date.min() - win_start).days if len(got) else None
    tr_check = (got.ret_tr - got.ret_yahoo_adj).abs()
    rows.append({**rec, "status": "ok", "source": source, "first_date": got.date.min().date(), "last_date": got.date.max().date(),
                 "days": len(got), "coverage_vs_bdays": round(len(got) / bdays, 3), "start_gap_days": first_gap,
                 "yahoo_name": meta.get("longName"), "n_divs": int((got["div"] > 0).sum()),
                 "n_splits": int((got.split_ratio != 1).sum()),
                 "tr_vs_yahoo_max_abs_diff": float(tr_check.max()) if len(got) > 1 else None,
                 "zero_volume_days": int((got.volume == 0).sum())})
    panels.append(df)

cov = pd.DataFrame(rows)
panel = pd.concat(panels, ignore_index=True)
panel.to_parquet(PROCESSED / "prices_daily.parquet", index=False)
REPORTS.mkdir(exist_ok=True)
cov.to_csv(REPORTS / "m1_price_coverage.csv", index=False)
pd.set_option("display.width", 250, "display.max_rows", 200, "display.max_columns", 30)
print(cov.drop(columns=["tickers"]).to_string())
