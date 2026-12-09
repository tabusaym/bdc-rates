"""Weekly BDC panel for M7 (Stage 1 and Stage 2 regressions).

One row per credit BDC (cik) and W-FRI week. Everything on the right-hand side
is known by the week's last trading day:

* discount and its change come from discount_weekly (NAV as-of joined on
  known_date < t, M3);
* rate expectations (M4) and market controls (M5) are taken at the last trading
  day of the same week and differenced week on week;
* rate sensitivity (M6) is the latest usable Item 7A table filed before the
  week (filing date + 1 day), divided by the run-rate NII known at that date (M2).

The dependent variable `dd` is the weekly change in the discount with the
week's cash dividends added back (the ex-date drop is not a valuation change).
`dd_px` is the same change holding NAV fixed (price-only), which strips the
mechanical jump when a new NAV arrives.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from bdc.features import sensitivity as sens
from bdc.utils.paths import PROCESSED

RATE_MEASURES = {
    # name: (column in rate_expectations_daily, scale to percentage points)
    "dgs2": ("dgs2", 1.0),
    "implied_12m": ("implied_12m", 1.0),
    "sr3_12m": ("sr3_implied_12m", 1.0),
    "next2_meetings": ("m1m2_cum_change_bp", 0.01),
    "dgs10": ("dgs10", 1.0),
}
MARKET_CONTROLS = ["spy_ret", "hyg_ret", "bkln_ret", "d_baa10y", "d_vix"]


def _week(s: pd.Series) -> pd.Series:
    return s.dt.to_period("W-FRI").dt.end_time.dt.normalize()


def weekly_rates() -> pd.DataFrame:
    r = pd.read_parquet(PROCESSED / "rate_expectations_daily.parquet")
    r["week_end"] = _week(r.date)
    last = r.sort_values("date").groupby("week_end").last()
    out = pd.DataFrame(index=last.index)
    for name, (col, scale) in RATE_MEASURES.items():
        lvl = last[col] * scale
        out[f"E_{name}"] = lvl
        out[f"dE_{name}"] = lvl.diff()
    out["target_mid"] = last.target_mid
    # regime from the realised policy path over the prior 26 weeks (backward-looking)
    ch = last.target_mid - last.target_mid.shift(26)
    out["regime"] = np.select([ch > 0.01, ch < -0.01], ["hiking", "cutting"], "holding")
    return out.reset_index()


def weekly_controls() -> pd.DataFrame:
    c = pd.read_parquet(PROCESSED / "controls_weekly.parquet")
    c["week_end"] = _week(c.date)
    return c.drop(columns="date").groupby("week_end").last().reset_index()


def sensitivity_asof(panel: pd.DataFrame) -> pd.DataFrame:
    """NII rate beta per row: S(+/-100bp) / run-rate NII, both public before the week."""
    rows, fil = sens.load()
    feats = sens.features(rows, fil)
    feats["known"] = feats.filed + pd.Timedelta(days=1)
    nii = pd.read_parquet(PROCESSED / "nii_pit.parquet")
    nii = nii[nii.nii_ok].sort_values("known_date")
    nii["nii_run_ps"] = nii.groupby("cik").nii_ps.transform(lambda s: s.rolling(4, min_periods=2).mean()) * 4
    left = panel[["cik", "date"]].drop_duplicates().sort_values("date")
    f = feats.sort_values("known")[["cik", "known", "s_up100_ps", "s_dn100_ps", "beta_up100_pct",
                                    "beta_dn100_pct", "liability_offset", "pct_floating_with_floor",
                                    "avg_floor_pct", "downside_asymmetry"]]
    m = pd.merge_asof(left, f, left_on="date", right_on="known", by="cik",
                      direction="backward", allow_exact_matches=False)
    n = nii[["cik", "known_date", "nii_run_ps"]].dropna()
    m = pd.merge_asof(m.sort_values("date"), n, left_on="date", right_on="known_date", by="cik",
                      direction="backward", allow_exact_matches=False)
    assert (m.known.isna() | (m.known < m.date)).all()
    assert (m.known_date.isna() | (m.known_date < m.date)).all()
    # stale inputs (> 400 days) are dropped
    m.loc[(m.date - m.known).dt.days > 400, ["s_up100_ps", "s_dn100_ps", "beta_up100_pct", "beta_dn100_pct"]] = np.nan
    m.loc[(m.date - m.known_date).dt.days > 400, "nii_run_ps"] = np.nan
    run = m.nii_run_ps.where(m.nii_run_ps > 0.05)
    for d in ("up", "dn"):
        b = m[f"s_{d}100_ps"] / run
        m[f"beta_{d}"] = b.fillna(m[f"beta_{d}100_pct"] / 100.0)
    # downside beta as a positive number: % of NII lost per 100 bp of cuts
    m["sens_dn"] = -m.beta_dn
    m["sens_up"] = m.beta_up
    return m[["cik", "date", "sens_dn", "sens_up", "liability_offset", "avg_floor_pct",
              "pct_floating_with_floor", "nii_run_ps"]]


def build(start="2012-01-01", end="2024-12-31", include_venture=False) -> pd.DataFrame:
    """Weekly panel. Default end is the day before the 2025 holdout."""
    w = pd.read_parquet(PROCESSED / "discount_weekly.parquet")
    d = pd.read_parquet(PROCESSED / "discount_daily.parquet", columns=["cik", "date", "div_raw"])
    d["week_end"] = _week(d.date)
    divw = d.groupby(["cik", "week_end"]).div_raw.sum().rename("div_w").reset_index()
    w = w.merge(divw, on=["cik", "week_end"], how="left")
    if not include_venture:
        w = w[w.category != "venture"]
    w = w.sort_values(["cik", "week_end"]).copy()
    g = w.groupby("cik")
    w["disc_lag"] = g.discount.shift(1)
    w["px_lag"] = g.close_raw.shift(1)
    w["nav_lag"] = g.nav_ps_px_basis.shift(1)
    w["gap"] = (w.week_end - g.week_end.shift(1)).dt.days
    # discount change with the week's dividends added back
    w["dd"] = w.d_discount + w.div_w.fillna(0) / w.nav_ps_px_basis
    # price-only change at last week's NAV: no NAV-arrival jump
    w["dd_px"] = w.ret_tr_w * (1 + w.disc_lag)
    bad = w.gap.ne(7) | w.nav_lag.isna()
    w.loc[bad, ["dd", "dd_px"]] = np.nan
    # firm controls, known at t-1
    w["log_adv_lag"] = np.log(g.adv_usd_60d.shift(1).clip(lower=1e4))
    w["nav_age_lag"] = g.nav_age_days.shift(1) / 91.0
    w = w.merge(weekly_rates(), on="week_end", how="left")
    w = w.merge(weekly_controls(), on="week_end", how="left")
    w = w.merge(sensitivity_asof(w), on=["cik", "date"], how="left")
    w = w[(w.week_end >= start) & (w.week_end <= end)]
    return w.reset_index(drop=True)
