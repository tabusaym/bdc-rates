"""Point-in-time NAV per share table.

One row per (cik, period_end) with:
  nav_ps        value as originally reported (never split-restated)
  nav_source    xbrl | filing_text (balance-sheet row) | filing_text_corroborated
  filed_date    date of the 10-Q/10-K that carried it
  release_date  date of an earlier 8-K earnings release that printed the same
                value (within 1 cent), if any
  known_date    min(filed_date, release_date): first day the value was public.
                All downstream joins use known_date <= t.

Values found only by the loose "first mention" rule are kept only when an
earnings release printed the same number for that period.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from bdc.clean.xbrl_pit import facts_pit
from bdc.ingest.edgar_submissions import filings
from bdc.utils.paths import INTERIM, PROCESSED


def periodic_filing_dates(ciks) -> pd.DataFrame:
    """First 10-Q/10-K filed for each report period. A 10-Q/10-K always carries
    its own period's NAV on the balance sheet, so this is when NAV was public
    at the latest (an earlier earnings release can only move it earlier)."""
    out = []
    for c in ciks:
        f = filings(c)
        f = f[f.form.isin(["10-Q", "10-K"]) & (f.reportDate.astype(str) != "")]
        f = f.assign(period_end=pd.to_datetime(f.reportDate), filed_date=pd.to_datetime(f.filingDate))
        f = f.rename(columns={"accessionNumber": "own_accession"})
        out.append(f.sort_values("filed_date").drop_duplicates("period_end")[["cik", "period_end", "filed_date", "own_accession"]])
    return pd.concat(out, ignore_index=True)


def extra_splits() -> pd.DataFrame:
    """Share splits not visible in the price data (e.g. done at listing), from config."""
    import yaml
    from bdc.utils.paths import CONFIG
    rows = yaml.safe_load((CONFIG / "corporate_actions.yaml").read_text()).get("splits_not_in_prices", [])
    return pd.DataFrame([{"cik": r["cik"], "date": pd.Timestamp(r["date"]), "split_ratio": r["ratio"]} for r in rows],
                        columns=["cik", "date", "split_ratio"])


def split_factor_after(nav: pd.DataFrame) -> pd.Series:
    """Product of share-split ratios after each NAV's known date (from the price panel),
    to put all NAVs on today's share basis (splits after period_end) for outlier checks only."""
    px = pd.read_parquet(PROCESSED / "prices_daily.parquet", columns=["cik", "date", "split_ratio"])
    sp = pd.concat([px[px.split_ratio != 1.0], extra_splits()], ignore_index=True)
    f = []
    for r in nav.itertuples():
        s = sp[(sp.cik == r.cik) & (sp.date > r.filed_date)].split_ratio  # GAAP restates per-share data for splits before issuance
        f.append(float(np.prod(s)) if len(s) else 1.0)
    return pd.Series(f, index=nav.index)


def build_nav(ciks) -> pd.DataFrame:
    x = pd.concat([facts_pit(c) for c in ciks], ignore_index=True)
    pf = periodic_filing_dates(list(ciks))
    x = x[x["var"] == "nav_ps"].merge(pf[["cik", "period_end", "own_accession"]], on=["cik", "period_end"])
    # only trust an XBRL value that came from the period's own 10-Q/10-K; values first tagged
    # in a later filing can be restated (reverse splits) and were not what was public at the time
    x = x[x.accession == x.own_accession]
    xb = x.rename(columns={"value": "nav_ps", "filed": "filed_date"})[["cik", "period_end", "nav_ps", "filed_date", "accession"]]
    xb["nav_source"] = "xbrl"

    p = pd.read_parquet(INTERIM / "edgar" / "periodic_values.parquet")
    p = p[p.form.isin(["10-Q", "10-K"])].dropna(subset=["nav_ps"])
    p = p.rename(columns={"filed": "filed_date"})[["cik", "period_end", "nav_ps", "filed_date", "accession", "nav_rule"]]

    rel = pd.read_parquet(INTERIM / "edgar" / "release_values.parquet").dropna(subset=["nav_ps", "nav_period"])
    rel = rel[~rel.nav_estimate][["cik", "nav_period", "nav_ps", "known_date"]].rename(
        columns={"nav_period": "period_end", "nav_ps": "rel_nav", "known_date": "release_date"})

    def corroborated(df):
        m = df.merge(rel, on=["cik", "period_end"], how="left")
        m["match"] = (m.nav_ps - m.rel_nav).abs() <= 0.011
        return m.groupby(["cik", "period_end", "nav_ps"], as_index=False)["match"].any()

    loose = p[p.nav_rule == "first_mention"]
    ok = corroborated(loose)
    loose = loose.merge(ok[ok.match][["cik", "period_end", "nav_ps"]], on=["cik", "period_end", "nav_ps"])
    loose["nav_source"] = "filing_text_corroborated"
    strict = p[p.nav_rule == "bs_row"].assign(nav_source="filing_text")

    # precedence: XBRL > balance-sheet row > corroborated loose; earliest filing within a source
    allv = pd.concat([xb, strict.drop(columns="nav_rule"), loose.drop(columns="nav_rule")], ignore_index=True)
    allv["prio"] = allv.nav_source.map({"xbrl": 0, "filing_text": 1, "filing_text_corroborated": 2})
    nav = allv.sort_values(["prio", "filed_date"]).drop_duplicates(["cik", "period_end"], keep="first")
    # filing date = the period's own 10-Q/10-K (XBRL may have first tagged it a quarter later)
    nav = nav.drop(columns="filed_date").merge(pf, on=["cik", "period_end"], how="inner")  # drops odd non-period dates

    # earliest release that printed the same value, after period end and no later than the filing
    m = nav.merge(rel, on=["cik", "period_end"], how="left")
    m = m[(m.rel_nav - m.nav_ps).abs() <= 0.011]
    m = m[(m.release_date > m.period_end) & (m.release_date <= m.filed_date)]
    first_rel = m.groupby(["cik", "period_end"]).release_date.min()
    nav = nav.set_index(["cik", "period_end"]).join(first_rel).reset_index()
    nav["known_date"] = nav[["filed_date", "release_date"]].min(axis=1)
    nav["report_lag_days"] = (nav.known_date - nav.period_end).dt.days
    nav = nav.drop(columns="prio").sort_values(["cik", "period_end"]).reset_index(drop=True)

    # outlier screen on a split-consistent basis: compare with the median of the 2 quarters
    # before and after. Flagged rows stay in the table (nav_ok=False) for manual review.
    nav["nav_ps_today_basis"] = nav.nav_ps / split_factor_after(nav)
    g = nav.groupby("cik").nav_ps_today_basis
    neigh = pd.concat([g.shift(k) for k in (-2, -1, 1, 2)], axis=1).median(axis=1)
    nav["nav_jump"] = nav.nav_ps_today_basis / neigh - 1
    nav["nav_flag"] = nav.nav_jump.abs() > 0.35
    nav["nav_review"] = None
    import yaml
    from bdc.utils.paths import CONFIG
    for r in yaml.safe_load((CONFIG / "corporate_actions.yaml").read_text()).get("nav_reviewed", []):
        m = (nav.cik == r["cik"]) & nav.period_end.between(pd.Timestamp(r["period_from"]), pd.Timestamp(r["period_to"]))
        nav.loc[m, "nav_review"] = r["verdict"]
    nav["nav_ok"] = ~nav.nav_flag | nav.nav_review.notna()
    return nav
