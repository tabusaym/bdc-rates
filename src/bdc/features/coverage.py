"""Forward NII and dividend coverage, point in time (M6 wired to M2 + M4).

For each company and panel date t (weekly Friday by default), using only
information public before t (known_date < t, see utils/asof_join.py):

  nii_run_ps     latest quarterly NII per share x 4 (M2 nii_pit, nii_ok only)
  div_annual_ps  latest regular dividend x payments per year (supplemental,
                 special and irregular payments excluded; decisions log)
  sensitivity    latest usable Item 7A table (M6), read as a curve
  r_base         policy rate (M4 r_now) on the table's balance-sheet date
  r_now, r_fwd   M4 r_now and implied_12m (fed funds futures 12 months out) on t

  nii_fwd_ps = nii_run_ps + curve(r_fwd - r_base) - curve(r_now - r_base)
  cov_now    = nii_run_ps / div_annual_ps
  cov_fwd    = nii_fwd_ps / div_annual_ps
  d_cov      = cov_fwd - cov_now   (rate-implied deterioration)

Tables shift every rate in parallel, so using the policy rate for r_base, r_now
and r_fwd is fine even though loans reference LIBOR/SOFR: only differences enter.
Per-share figures carry different share bases (sensitivity: cover-page shares at
filing; NII: its own filing; dividend: ex-date), so each is moved to the share
basis of date t with the split ratios from the price panel. Percent-only tables
(NII % change) are applied to the run-rate NII directly.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from bdc.features.sensitivity import SensCurve, curves, load, usable
from bdc.utils.asof_join import asof_join
from bdc.utils.paths import PROCESSED

EXCLUDE_KINDS = {"supplemental", "special", "additional", "variable", "spillover"}


# ------------------------------------------------------------------ inputs
def regular_dividends(div: pd.DataFrame) -> pd.DataFrame:
    """Regular payments with an annualised run rate, keyed by when they were known.

    Known date = declaration date where matched (M2), else the ex-date (late but
    safe). Payments per year from the median gap between recent regular payments:
    <= 45 days -> 12 (monthly payers such as MAIN, PSEC), else 4 (a longer gap is a
    skipped or missing payment, not a semi-annual payer).
    """
    kind = div.declared_kind.fillna("")
    # M2's 'irregular' flag (amount off the trailing median) also catches regular
    # payments in years with specials (BXSL 2022); a release that calls the payment
    # regular/quarterly/monthly/base overrides it
    named_regular = kind.isin({"regular", "quarterly", "monthly", "base"})
    d = div[((~div.irregular) | named_regular) & (~kind.isin(EXCLUDE_KINDS)) & (div.div_raw > 0)].copy()
    d = d.sort_values(["cik", "ex_date"])
    gap = d.groupby("cik").ex_date.diff().dt.days
    med = gap.groupby(d.cik).transform(lambda s: s.rolling(4, min_periods=1).median())
    d["per_year"] = np.where(med <= 45, 12, 4)
    d["div_annual_ps"] = d.div_raw * d.per_year
    d["known_date"] = d.declared_date.where(d.declared_date.notna() & (d.declared_date <= d.ex_date), d.ex_date)
    d["div_basis_date"] = d.ex_date
    return d[["cik", "known_date", "ex_date", "div_raw", "per_year", "div_annual_ps", "div_basis_date"]]


def split_factor(splits: pd.DataFrame, cik, start, end) -> float:
    """Product of split ratios with start < date <= end (shares x ratio); <1 for reverse splits."""
    if pd.isna(start) or pd.isna(end):
        return 1.0
    s = splits[(splits.cik == cik) & (splits.date > start) & (splits.date <= end)]
    return float(s.split_ratio.prod()) if len(s) else 1.0


def to_basis(value_ps: float, splits, cik, from_date, to_date) -> float:
    """Per-share value from the share basis of from_date to that of to_date."""
    return value_ps / split_factor(splits, cik, from_date, to_date)


# ------------------------------------------------------------------ panel
def build(dates: pd.DataFrame, nii: pd.DataFrame, div: pd.DataFrame, rates: pd.DataFrame,
          rows: pd.DataFrame, fil: pd.DataFrame, splits: pd.DataFrame,
          extrapolate: str = "flat", review: set | None = None) -> pd.DataFrame:
    """dates: cik, date. Returns one row per input row with the coverage measures."""
    def ns(df):  # parquet files mix us/ms/ns datetime units; merge_asof needs one
        df = df.copy()
        for c in df.columns:
            if pd.api.types.is_datetime64_any_dtype(df[c]):
                df[c] = df[c].astype("datetime64[ns]")
        return df
    dates, nii, div, rates, fil, splits = map(ns, (dates, nii, div, rates, fil, splits))
    panel = dates[["cik", "date"]].drop_duplicates().copy()

    n = nii[nii.nii_ok].dropna(subset=["nii_ps", "known_date"])
    n = n.assign(nii_run_ps=n.nii_ps * 4, nii_basis_date=n.filed_date.fillna(n.known_date))
    panel = asof_join(panel, n[["cik", "known_date", "period_end", "nii_run_ps", "nii_basis_date"]], suffix="_nii")

    panel = asof_join(panel, regular_dividends(div), suffix="_div")

    f = fil[usable(fil)].copy()
    if review is not None:  # |S| > $1/share per 100 bp: usually a unit slip (see M6 notes)
        f = f[~f.accession.isin(review)]
    f["known_date"] = f.filed  # usable from the next day (strict <)
    f = f[["cik", "known_date", "accession", "period_end", "pct_basis"]]
    panel = asof_join(panel, f, suffix="_sens")

    r = rates[["date", "r_now", "implied_12m"]].dropna(subset=["r_now"]).sort_values("date")
    # rates at the close of t: market data, so the same day is fine
    panel = pd.merge_asof(panel.sort_values("date"), r.rename(columns={"implied_12m": "r_fwd"}), on="date", direction="backward")
    base = pd.merge_asof(panel[["period_end_sens"]].dropna().drop_duplicates().sort_values("period_end_sens"),
                         r[["date", "r_now"]].rename(columns={"date": "period_end_sens", "r_now": "r_base"}),
                         on="period_end_sens", direction="backward")
    panel = panel.merge(base, on="period_end_sens", how="left")

    cv_ps = curves(rows, fil, "net_ps")
    cv_pct = curves(rows, fil, "pct") if "pct" in rows else {}

    out = []
    for p in panel.itertuples(index=False):
        rec = {"cik": p.cik, "date": p.date}
        nii_run = to_basis(p.nii_run_ps_nii, splits, p.cik, p.nii_basis_date_nii, p.date) if pd.notna(p.nii_run_ps_nii) else np.nan
        dv = to_basis(p.div_annual_ps_div, splits, p.cik, p.div_basis_date_div, p.date) if pd.notna(p.div_annual_ps_div) else np.nan
        rec.update(nii_run_ps=nii_run, div_annual_ps=dv, cov_now=nii_run / dv if dv and dv == dv else np.nan)
        acc = p.accession_sens
        fwd = np.nan
        method = None
        sh_now = sh_fwd = np.nan
        if isinstance(acc, str) and pd.notna(p.r_base) and pd.notna(p.r_fwd) and pd.notna(nii_run):
            sh_now = (p.r_now - p.r_base) * 100
            sh_fwd = (p.r_fwd - p.r_base) * 100
            c = cv_ps.get(acc)
            if c is not None:
                k = 1.0 / split_factor(splits, p.cik, p.known_date_sens, p.date)
                fwd = nii_run + k * (c(sh_fwd, extrapolate) - c(sh_now, extrapolate))
                method = "per_share"
            elif acc in cv_pct and p.pct_basis_sens == "nii":
                c = cv_pct[acc]
                fwd = nii_run * (1 + (c(sh_fwd, extrapolate) - c(sh_now, extrapolate)) / 100)
                method = "pct"
            if c is not None:
                rec["extrapolated"] = not (c.min_shock <= min(sh_now, sh_fwd) and max(sh_now, sh_fwd) <= c.max_shock)
        rec.update(nii_fwd_ps=fwd, cov_fwd=fwd / dv if dv and dv == dv else np.nan, method=method,
                   sens_accession=acc if isinstance(acc, str) else None,
                   sens_age_days=(p.date - p.known_date_sens).days if pd.notna(p.known_date_sens) else np.nan,
                   nii_period_end=p.period_end_nii, nii_age_days=(p.date - p.known_date_nii).days if pd.notna(p.known_date_nii) else np.nan,
                   r_base=p.r_base, r_now=p.r_now, r_fwd=p.r_fwd, shock_now_bp=sh_now, shock_fwd_bp=sh_fwd)
        out.append(rec)
    o = pd.DataFrame(out)
    o["d_cov"] = o.cov_fwd - o.cov_now
    o["d_nii_fwd_pct"] = o.nii_fwd_ps / o.nii_run_ps - 1
    return o


def build_weekly() -> pd.DataFrame:
    from bdc.features.discount import _splits
    w = pd.read_parquet(PROCESSED / "discount_weekly.parquet", columns=["cik", "date"])
    nii = pd.read_parquet(PROCESSED / "nii_pit.parquet")
    div = pd.read_parquet(PROCESSED / "dividends.parquet")
    rates = pd.read_parquet(PROCESSED / "rate_expectations_daily.parquet")
    rows, fil = load()
    ft = pd.read_csv(PROCESSED / "rate_sensitivity_features.csv", usecols=["accession", "review"])
    return build(w, nii, div, rates, rows, fil, _splits(), review=set(ft.loc[ft.review, "accession"]))
