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


def _fiscal_quarters(ciks) -> pd.DataFrame:
    """Number every 10-Q within its fiscal year (fq 1-3; the 10-K is fq 4), from the
    COMPLETE filing history, not just the filings we parsed."""
    from bdc.ingest.edgar_submissions import filings
    out = []
    for cik in ciks:
        f = filings(cik)
        f = f[f.form.isin(["10-Q", "10-K"]) & (f.reportDate.astype(str) != "")]
        f = f.assign(period_end=pd.to_datetime(f.reportDate)).sort_values("filingDate").drop_duplicates("period_end")
        k, fy = 0, 0
        for r in f.sort_values("period_end").itertuples():
            if r.form == "10-K":
                out.append((cik, r.period_end, 4, fy)); k = 0; fy += 1
            else:
                k += 1
                out.append((cik, r.period_end, k, fy))
    return pd.DataFrame(out, columns=["cik", "period_end", "fq", "fy"])


def _from_highlights(p: pd.DataFrame, known: pd.DataFrame) -> pd.DataFrame:
    """Financial-highlights NII per share from 10-Qs. Some filers show quarter
    columns, others year-to-date; decide per company (agreement with known
    quarterly values, else the Q2/Q1 ratio) and de-cumulate YTD values using
    the previous YTD value or the known quarters of the same fiscal year."""
    cols = ["cik", "period_end", "value", "nii_source"]
    if "nii_ps_fh" not in p:
        return pd.DataFrame(columns=cols)
    h = p[p.form == "10-Q"].dropna(subset=["nii_ps_fh"])[["cik", "period_end", "nii_ps_fh"]]
    fq = _fiscal_quarters(h.cik.unique())
    h = h.merge(fq, on=["cik", "period_end"])
    out = []
    for cik, g in h.groupby("cik"):
        k = known[known.cik == cik].merge(fq, on=["cik", "period_end"])
        both = g[g.fq >= 2].merge(k, on=["cik", "period_end", "fq", "fy"])
        if len(both) >= 2:
            ytd = (both.nii_ps_fh - both.value).abs().gt(0.011).mean() > 0.5
        else:
            q1, q2 = g[g.fq == 1].nii_ps_fh.median(), g[g.fq == 2].nii_ps_fh.median()
            ytd = bool(q1 and q2 and q1 > 0 and q2 / q1 > 1.6)
        rows = []
        for r in g.itertuples():
            if not ytd or r.fq == 1:
                rows.append((r.period_end, r.nii_ps_fh)); continue
            prev = g[(g.fy == r.fy) & (g.fq == r.fq - 1)]
            if len(prev):
                rows.append((r.period_end, r.nii_ps_fh - prev.nii_ps_fh.iloc[0])); continue
            earlier = k[(k.fy == r.fy) & (k.fq < r.fq)]
            if len(earlier) == r.fq - 1:
                rows.append((r.period_end, r.nii_ps_fh - earlier.value.sum()))
        out.append(pd.DataFrame(rows, columns=["period_end", "value"]).assign(
            cik=cik, nii_source="filing_highlights_ytd" if ytd else "filing_highlights"))
    return pd.concat(out, ignore_index=True)[cols].round({"value": 4}) if out else pd.DataFrame(columns=cols)


def _xbrl_ytd_quarters(ciks, pf) -> pd.DataFrame:
    """Quarterly NII/share from XBRL year-to-date facts: YTD(start S, end E) minus
    YTD(start S, end = previous quarter end), both as first reported."""
    import json
    from bdc.ingest.edgar_xbrl import FACTS_DIR
    rows = []
    for cik in ciks:
        fp = FACTS_DIR / f"CIK{cik:010d}.json"
        if not fp.exists():
            continue
        g = json.loads(fp.read_text())["facts"].get("us-gaap", {})
        facts = g.get("InvestmentCompanyInvestmentIncomeLossPerShare", {}).get("units", {}).get("USD/shares", [])
        f = pd.DataFrame([x for x in facts if "start" in x and x.get("form") in ("10-Q", "10-K")])
        if f.empty:
            continue
        f["start"], f["end"], f["filed"] = pd.to_datetime(f.start), pd.to_datetime(f.end), pd.to_datetime(f.filed)
        f = f.sort_values("filed").drop_duplicates(["start", "end"], keep="first")
        f["days"] = (f.end - f.start).dt.days
        for r in f[f.days > 100].itertuples():
            prev = f[(f.start == r.start) & (f.end < r.end) & ((r.end - f.end).dt.days.between(80, 100))]
            if len(prev):
                rows.append(dict(cik=cik, period_end=r.end, value=round(r.val - prev.val.iloc[0], 4), accession=r.accn))
    out = pd.DataFrame(rows, columns=["cik", "period_end", "value", "accession"])
    out = out.merge(pf, on=["cik", "period_end"])
    out = out[out.accession == out.own_accession]  # from the period's own filing only
    return out[["cik", "period_end", "value"]].assign(nii_source="xbrl_ytd_diff")


def build_nii(ciks) -> pd.DataFrame:
    pf = periodic_filing_dates(list(ciks))
    x = pd.concat([facts_pit(c) for c in ciks], ignore_index=True)
    x = x[x["var"] == "nii_ps"].merge(pf, on=["cik", "period_end"])
    x = x[x.accession == x.own_accession][["cik", "period_end", "value"]].assign(nii_source="xbrl")
    x = pd.concat([x, _xbrl_ytd_quarters(list(ciks), pf)]).drop_duplicates(["cik", "period_end"], keep="first")

    p = pd.read_parquet(INTERIM / "edgar" / "periodic_values.parquet")
    q = p[(p.form == "10-Q")].dropna(subset=["nii_ps_row"])[["cik", "period_end", "nii_ps_row"]].rename(columns={"nii_ps_row": "value"})
    q = q.assign(nii_source="filing_text")
    base = pd.concat([x, q]).drop_duplicates(["cik", "period_end"], keep="first")
    base = pd.concat([base, _from_highlights(p, base)]).drop_duplicates(["cik", "period_end"], keep="first")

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
    # screen: |NII/share| above $3 a quarter is a parse error for these funds, or a value far
    # from its neighbors (relative to the NAV scale is better, but NII is small and noisy)
    nii = nii.sort_values(["cik", "period_end"]).reset_index(drop=True)
    g = nii.groupby("cik").nii_ps
    neigh = pd.concat([g.shift(k) for k in (-2, -1, 1, 2)], axis=1).median(axis=1)
    nii["nii_ok"] = (nii.nii_ps.abs() <= 3) & ~((nii.nii_ps - neigh).abs() > 0.5 + 0.75 * neigh.abs())
    return nii.sort_values(["cik", "period_end"]).reset_index(drop=True)
