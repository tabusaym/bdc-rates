"""M12: credit CEF daily prices, NAV and discount (fund list fixed in reports/m12_preregistration.md).

Price ticker <T> and NAV ticker X<T>X from Yahoo, pulled from 2005. Total return uses the
price ticker's distributions; NAV total return adds the same distribution on the ex-date.
Output: data/processed/cef_daily.parquet
"""
import numpy as np
import pandas as pd

from bdc.clean.prices import parse_chart
from bdc.ingest.prices import YAHOO_DIR, pull
from bdc.utils.paths import PROCESSED

FUNDS = ("EFR EFT EVF VVR FRA BGT BGB BSL BLW JFR JQC DSU KIO PFL PFN HYT DHY DHF GHY EHI ISD PHK "
         "BGH CIK EAD ERC HIO HYI PTY PDI PCN PCM GOF JGH FTF NHS ACP OPP JPC BIT DFP").split()

rows = []
for t in FUNDS:
    pull(t, start="2005-01-01")
    pull(f"X{t}X", start="2005-01-01")
    p, _ = parse_chart(max((YAHOO_DIR / t).glob("*.json")))
    n, _ = parse_chart(max((YAHOO_DIR / f"X{t}X").glob("*.json")))
    # Yahoo NAV tickers and price tickers are split-adjusted inconsistently (ACP 1:4 in 2025,
    # DHY 1:10 in 2026 only partly adjusted). Take served price / served NAV and divide by the
    # nearest whole split factor of that fund (1 if it never had a split >= 2:1 either way).
    n = n[["date", "close"]].rename(columns={"close": "nav_served"})
    d = p.merge(n, on="date", how="inner")
    d = d[(d.close > 0) & (d.nav_served > 0)].copy()
    big = [s for s in p.split_ratio if abs(np.log(s)) > 0.69]
    cands = np.array(sorted({1.0, *big, *[1 / s for s in big]}))
    r = (d.close / d.nav_served).to_numpy()
    k = cands[np.abs(np.log(r[:, None] / cands[None, :])).argmin(axis=1)]
    d["ticker"] = t
    d["discount"] = r / k - 1
    d["nav"] = d.close / (1 + d.discount)  # NAV on the price ticker's adjusted basis
    d["nav_ret_tr"] = (d.nav + d["div"]) / d.nav.shift(1) - 1
    d["dollar_volume"] = d.close * d.volume
    d["adv_60d"] = d.dollar_volume.rolling(60, min_periods=40).median()
    rows.append(d[["date", "ticker", "close", "nav", "div", "ret_tr", "nav_ret_tr", "discount", "volume",
                   "dollar_volume", "adv_60d"]])
    print(t, d.date.min().date(), d.date.max().date(), len(d))
out = pd.concat(rows, ignore_index=True)
# data-error guard: single-day |return| > 50% or |discount| > 60% -> NaN
bad = (out.ret_tr.abs() > 0.5) | (out.nav_ret_tr.abs() > 0.5) | (out.discount < -0.6) | (out.discount > 1.0)
print("flagged rows:", int(bad.sum()))
out.loc[bad, ["ret_tr", "nav_ret_tr", "discount"]] = float("nan")
out.to_parquet(PROCESSED / "cef_daily.parquet", index=False)
print(out.groupby("ticker").date.min().dt.year.value_counts().sort_index().to_string())
