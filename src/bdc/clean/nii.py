"""Point-in-time quarterly NII per share.

Sources, in order of preference:
  1. XBRL InvestmentCompanyInvestmentIncomeLossPerShare, quarterly duration,
     from the period's own 10-Q/10-K.
  2. 10-Q text: first "net investment income per share" row (current quarter
     is the first column).
  3. 10-K text gives the FISCAL YEAR figure; Q4 = FY - (Q1 + Q2 + Q3) when the
     three earlier quarters of that fiscal year are available.
known_date: the period's own filing date, moved earlier to an earnings release
that printed the same quarterly NII per share (within 1 cent).
"""
from __future__ import annotations

import pandas as pd

from bdc.clean.nav import periodic_filing_dates
from bdc.clean.xbrl_pit import facts_pit
from bdc.utils.paths import INTERIM


def build_nii(ciks) -> pd.DataFrame:
    pf = periodic_filing_dates(list(ciks))
    x = pd.concat([facts_pit(c) for c in ciks], ignore_index=True)
    x = x[x["var"] == "nii_ps"].merge(pf, on=["cik", "period_end"])
    x = x[x.accession == x.own_accession][["cik", "period_end", "value"]].assign(nii_source="xbrl")

    p = pd.read_parquet(INTERIM / "edgar" / "periodic_values.parquet")
    q = p[(p.form == "10-Q")].dropna(subset=["nii_ps_row"])[["cik", "period_end", "nii_ps_row"]].rename(columns={"nii_ps_row": "value"})
    q = q.assign(nii_source="filing_text")
    base = pd.concat([x, q]).drop_duplicates(["cik", "period_end"], keep="first")

    k = p[(p.form == "10-K")].dropna(subset=["nii_ps_row"])
    q4 = []
    for r in k.itertuples():
        prior = base[(base.cik == r.cik) & (base.period_end < r.period_end) & (base.period_end > r.period_end - pd.Timedelta(days=300))]
        if len(prior) == 3:
            q4.append(dict(cik=r.cik, period_end=r.period_end, value=round(r.nii_ps_row - prior.value.sum(), 4), nii_source="10k_fy_minus_9m"))
    nii = pd.concat([base, pd.DataFrame(q4)]).drop_duplicates(["cik", "period_end"], keep="first")
    nii = nii.rename(columns={"value": "nii_ps"}).merge(pf, on=["cik", "period_end"])

    rel = pd.read_parquet(INTERIM / "edgar" / "release_values.parquet").dropna(subset=["nii_ps", "nii_period"])
    m = nii.merge(rel[["cik", "nii_period", "nii_ps", "known_date"]].rename(
        columns={"nii_period": "period_end", "nii_ps": "rel_nii", "known_date": "release_date"}), on=["cik", "period_end"])
    m = m[((m.rel_nii - m.nii_ps).abs() <= 0.011) & (m.release_date > m.period_end) & (m.release_date <= m.filed_date)]
    nii = nii.set_index(["cik", "period_end"]).join(m.groupby(["cik", "period_end"]).release_date.min()).reset_index()
    nii["known_date"] = nii[["filed_date", "release_date"]].min(axis=1)
    return nii.sort_values(["cik", "period_end"]).reset_index(drop=True)
