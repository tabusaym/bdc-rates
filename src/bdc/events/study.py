"""Daily event-study machinery (M8).

Abnormal return AR_{i,t} = r_{i,t} - (a_i + b_i' X_t), with (a_i, b_i) estimated
by OLS on trading days -250 to -30 before the event (at least 120 days).
r is the BDC's daily total return. Using returns rather than discount changes
keeps NAV arrivals (often on the same day as a dividend announcement) from
showing up as a mechanical jump; at a fixed NAV a return of x% moves the
discount by x% x (P/NAV).

Two return models:
  'sector'  X = leave-one-out equal-weighted return of the other credit BDCs, SPY, HYG
            (abnormal relative to the BDC sector: used for company events)
  'market'  X = SPY, HYG (no sector factor: used for FOMC days, where the
            sector-wide move is the effect being measured)
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from bdc.utils.paths import PROCESSED

EST = (-250, -30)
MIN_EST = 120


def daily_returns() -> tuple[pd.DataFrame, pd.DataFrame]:
    d = pd.read_parquet(PROCESSED / "discount_daily.parquet",
                        columns=["cik", "date", "ret_tr", "discount", "category", "dollar_volume"])
    d = d[d.category != "venture"].dropna(subset=["ret_tr"])
    d = d[d.ret_tr.abs() < 0.5]  # data errors / corporate actions
    r = d.pivot_table(index="date", columns="cik", values="ret_tr")
    n = r.notna().sum(axis=1)
    tot = r.sum(axis=1)
    c = pd.read_parquet(PROCESSED / "controls_daily.parquet").set_index("date")[["spy_ret", "hyg_ret"]]
    c.index = pd.to_datetime(c.index)
    r.index = pd.to_datetime(r.index)
    c = c.reindex(r.index)
    c["sector_sum"], c["sector_n"] = tot, n
    disc = d.pivot_table(index="date", columns="cik", values="discount")
    disc.index = pd.to_datetime(disc.index)
    return r, c, disc


def car_path(r: pd.DataFrame, c: pd.DataFrame, cik: int, day0, model="sector",
             window=(-5, 60)) -> pd.Series | None:
    """Abnormal returns for one event, indexed by event day; NaN if not estimable."""
    if cik not in r:
        return None
    dates = r.index
    pos = dates.searchsorted(pd.Timestamp(day0))  # first trading day on/after day0
    if pos >= len(dates) or pos + EST[0] < 0:
        return None
    y = r[cik]
    X = pd.DataFrame(index=dates)
    if model == "sector":
        own = y.fillna(0)
        X["sector"] = (c.sector_sum - own) / (c.sector_n - y.notna().astype(int)).replace(0, np.nan)
    X["spy"] = c.spy_ret
    X["hyg"] = c.hyg_ret
    est = slice(pos + EST[0], pos + EST[1])
    ye, Xe = y.iloc[est], X.iloc[est]
    ok = ye.notna() & Xe.notna().all(axis=1)
    if ok.sum() < MIN_EST:
        return None
    A = np.column_stack([np.ones(ok.sum()), Xe[ok].values])
    beta, *_ = np.linalg.lstsq(A, ye[ok].values, rcond=None)
    lo, hi = pos + window[0], min(pos + window[1] + 1, len(dates))
    yw, Xw = y.iloc[lo:hi], X.iloc[lo:hi]
    ar = yw - (beta[0] + Xw.values @ beta[1:])
    ar.index = np.arange(window[0], window[0] + len(ar))
    resid_sd = np.std(ye[ok].values - A @ beta, ddof=A.shape[1])
    ar.attrs["sd"] = resid_sd
    return ar


def car_table(events: pd.DataFrame, r, c, model="sector", window=(-5, 60), day_col="day0") -> pd.DataFrame:
    """events: cik, day0 (+ any columns). Returns one row per event with AR by day (columns)."""
    rows = []
    for e in events.itertuples():
        ar = car_path(r, c, e.cik, getattr(e, day_col), model, window)
        if ar is None:
            continue
        s = ar.to_dict()
        s["event_id"] = e.Index
        s["sd"] = ar.attrs["sd"]
        rows.append(s)
    return pd.DataFrame(rows).set_index("event_id")


def summarize(ar: pd.DataFrame, windows=((-5, -2), (-1, 1), (2, 10), (11, 30), (31, 60), (-1, 60))) -> pd.DataFrame:
    """Mean CAR per window with a cross-sectional t (events are spread over time, so
    cross-correlation is small) and a sign-free count."""
    out = []
    for a, b in windows:
        cols = [k for k in ar.columns if isinstance(k, (int, np.integer)) and a <= k <= b]
        car = ar[cols].sum(axis=1, min_count=len(cols) // 2 + 1)
        car = car.dropna()
        out.append(dict(window=f"[{a},{b}]", n=len(car), mean_car_pct=100 * car.mean(),
                        median_car_pct=100 * car.median(), t=car.mean() / (car.std(ddof=1) / np.sqrt(len(car))),
                        share_negative=(car < 0).mean()))
    return pd.DataFrame(out)
