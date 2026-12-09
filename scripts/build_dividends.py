"""Dividends by ex-date from the price data (raw per-share amounts as paid).

Declaration dates (needed for the M8 dividend-cut event study) are not in
price data; they come later from 8-K/press-release parsing.
Heuristic tag: `irregular` = amount differs from the trailing median of the
last 4 payments by more than 25% (specials, supplementals, cuts, frequency
changes). It is a screen, not a classification of regular vs special.
"""
import pandas as pd
from bdc.utils.paths import PROCESSED

px = pd.read_parquet(PROCESSED / "prices_daily.parquet", columns=["cik", "date", "div_raw", "div", "in_window", "source"])
d = px[(px.div_raw > 0)].rename(columns={"date": "ex_date"}).sort_values(["cik", "ex_date"])
d["trail_med"] = d.groupby("cik").div_raw.transform(lambda s: s.shift(1).rolling(4, min_periods=2).median())
d["irregular"] = (d.div_raw / d.trail_med - 1).abs() > 0.25
d["days_since_prev"] = d.groupby("cik").ex_date.diff().dt.days
d.to_parquet(PROCESSED / "dividends_ex.parquet", index=False)
print(len(d), "dividend ex-dates,", d.cik.nunique(), "companies,", int(d.irregular.sum()), "irregular")
