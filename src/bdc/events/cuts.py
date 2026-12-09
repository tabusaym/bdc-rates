"""Regular dividend cuts (M8 / H4).

A cut is a payment whose annualised, split-adjusted amount is at least 5% below
the median of the previous three payments' annualised amounts, and the lower
level persists: neither of the next two payments (where they exist) is back
above 97% of that prior median, and the payment frequency did not change. The persistence rule removes one-off dips (e.g. a supplemental that
shrank in a single quarter) and payments after a special.
Payments per year come from the gap to the previous payment (<= 45 days:
monthly). Suspensions (no payment for > 200 days after a regular payer) are
listed separately because they have no ex-date.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from bdc.utils.paths import PROCESSED

EXCLUDE_KINDS = {"supplemental", "special", "additional", "variable", "spillover"}


def payments() -> pd.DataFrame:
    d = pd.read_parquet(PROCESSED / "dividends.parquet")
    kind = d.declared_kind.fillna("")
    d = d[~kind.isin(EXCLUDE_KINDS) & (d["div"] > 0)].copy()
    # same-day duplicates (base + supplemental paid together) are summed by Yahoo already
    d = d.sort_values(["cik", "ex_date"])
    g = d.groupby("cik")
    gap = g.ex_date.diff().dt.days
    gap_med = gap.groupby(d.cik).transform(lambda s: s.rolling(3, min_periods=1).median())
    d["per_year"] = np.where(gap_med <= 45, 12, 4)
    d["ann"] = d["div"] * d.per_year
    return d


def find_cuts(threshold=0.05) -> tuple[pd.DataFrame, pd.DataFrame]:
    d = payments()
    out = []
    for cik, x in d.groupby("cik"):
        x = x.reset_index(drop=True)
        prior = x.ann.shift(1).rolling(3, min_periods=2).median()
        for i in range(2, len(x)):
            if (x.ex_date[i] - x.ex_date[i - 1]).days > 200:
                continue  # resumption after a suspension: not comparable
            chg = x.ann[i] / prior[i] - 1
            if chg > -threshold:
                continue
            if x.per_year[i] != x.per_year[i - 1]:
                continue  # monthly <-> quarterly switch: amounts not comparable
            # the lower level persists for the next two payments (where they exist)
            nxt = x.ann.iloc[i + 1:i + 3]
            if (nxt > 0.97 * prior[i]).any():
                continue
            # skip if the previous payment was itself already flagged at this level
            if out and out[-1]["cik"] == cik and out[-1]["i"] == i - 1:
                continue
            out.append(dict(cik=cik, i=i, ex_date=x.ex_date[i], prev_ex_date=x.ex_date[i - 1],
                            div=x["div"][i], div_raw=x.div_raw[i], prior_ann=prior[i], new_ann=x.ann[i],
                            cut_pct=chg, per_year=x.per_year[i], declared_date=x.declared_date[i],
                            declared_accession=x.declared_accession[i]))
    cuts = pd.DataFrame(out).drop(columns="i")
    # suspensions: a regular payer goes > 200 days without a payment while still listed
    px = pd.read_parquet(PROCESSED / "prices_daily.parquet", columns=["cik", "date"])
    last_px = px.groupby("cik").date.max()
    sus = []
    for cik, x in d.groupby("cik"):
        nxt = x.ex_date.shift(-1)
        end = nxt.fillna(last_px.get(cik, pd.NaT))
        for e, n, per in zip(x.ex_date, end, x.per_year):
            if pd.notna(n) and (n - e).days > 200:
                sus.append(dict(cik=cik, last_ex_date=e, next_ex_date=nxt.loc[x.ex_date == e].iloc[0]))
    return cuts, pd.DataFrame(sus)
