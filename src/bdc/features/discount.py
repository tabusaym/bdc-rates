"""Daily and weekly discount-to-NAV panel.

D_{i,t} = P_raw_{i,t} / NAV*_{i,t} - 1, where NAV* is the latest NAV with
known_date < t (strict; see utils/asof_join.py), converted to the share basis
of the price on day t:

  NAV*_{i,t} = NAV_reported / prod(split ratios with basis_date < split_date <= t)

basis_date is the NAV's filing date (GAAP restates per-share data for splits
before a filing is issued) unless config/corporate_actions.yaml says the NAV
was reported on the pre-split basis. Raw (unadjusted) prices are used because
NAV is never dividend-adjusted.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import yaml

from bdc.clean.nav import extra_splits
from bdc.utils.asof_join import asof_join
from bdc.utils.paths import CONFIG, PROCESSED


def _splits() -> pd.DataFrame:
    px = pd.read_parquet(PROCESSED / "prices_daily.parquet", columns=["cik", "date", "split_ratio"])
    return pd.concat([px[px.split_ratio != 1.0], extra_splits()], ignore_index=True)


def _basis_date(nav: pd.DataFrame) -> pd.Series:
    b = nav.filed_date.copy()
    for r in yaml.safe_load((CONFIG / "corporate_actions.yaml").read_text()).get("nav_reviewed", []):
        if r.get("verdict") == "real_pre_split_basis":
            m = (nav.cik == r["cik"]) & nav.period_end.between(pd.Timestamp(r["period_from"]), pd.Timestamp(r["period_to"]))
            b[m] = nav.loc[m, "period_end"]
    return b


def build_daily() -> pd.DataFrame:
    u = pd.read_parquet(PROCESSED / "universe.parquet")
    px = pd.read_parquet(PROCESSED / "prices_daily.parquet")
    px = px[px.in_window][["cik", "date", "ticker", "close", "close_raw", "volume", "div_raw", "ret_tr", "tr_index", "source"]]
    nav = pd.read_parquet(PROCESSED / "nav_pit.parquet")
    nav = nav[nav.nav_ok & (nav.nav_ps > 0)].copy()
    nav["basis_date"] = _basis_date(nav)
    cols = ["cik", "known_date", "period_end", "nav_ps", "basis_date", "nav_source"]
    d = asof_join(px, nav[cols])

    # split adjustment between the NAV's basis date and t
    sp = _splits()
    d["nav_split_adj"] = 1.0
    for r in sp.itertuples():
        m = (d.cik == r.cik) & (d.basis_date < r.date) & (d.date >= r.date)
        d.loc[m, "nav_split_adj"] *= r.split_ratio
    d["nav_ps_px_basis"] = d.nav_ps / d.nav_split_adj
    d["discount"] = d.close_raw / d.nav_ps_px_basis - 1
    d["nav_age_days"] = (d.date - d.known_date).dt.days          # days since NAV became public
    d["nav_staleness_days"] = (d.date - d.period_end).dt.days    # days since the NAV's valuation date
    d["dollar_volume"] = d.close_raw * d.volume
    d = d.merge(u[["cik", "name", "category", "fate"]], on="cik", how="left")
    return d.sort_values(["cik", "date"]).reset_index(drop=True)


def to_weekly(d: pd.DataFrame) -> pd.DataFrame:
    """Last trading day of each week (normally Friday). Discount change and
    total return are measured between consecutive weekly observations."""
    d = d.assign(week=d.date.dt.to_period("W-FRI"))
    w = d.sort_values("date").groupby(["cik", "week"]).tail(1).copy()
    w["week_end"] = w.week.dt.end_time.dt.normalize()  # Friday label; use this to align names
    w = w.sort_values(["cik", "date"])
    g = w.groupby("cik")
    w["d_discount"] = g.discount.diff()
    w["ret_tr_w"] = g.tr_index.pct_change()
    w["nav_changed"] = g.period_end.shift(1) != w.period_end  # new NAV arrived this week
    w["adv_usd_60d"] = np.nan
    adv = d.groupby("cik").dollar_volume.transform(lambda s: s.rolling(60, min_periods=20).median())
    w["adv_usd_60d"] = adv.loc[w.index].values
    return w.drop(columns="week").reset_index(drop=True)
