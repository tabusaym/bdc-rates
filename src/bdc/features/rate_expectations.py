"""Market-implied rate expectations, point-in-time, daily.

Three families of measures, all aligned to the US close of each trading day
using only information public by then:

1. 2Y Treasury yield (FRED DGS2): first-pass proxy, 2012 onward.
2. FedWatch-style meeting probabilities from fed funds futures: expected change
   and cut probability at the next and next-but-one FOMC meetings.
3. Market-implied policy rate 12 months ahead: the fed funds futures contract
   for the month 12 months out (100 - price); when only free data exists, a
   T-bill forward proxy (6m->12m forward from the 6M and 1Y CMT yields).

Why build both 2 and 3 (Taha's question, 2026-12-09): long-horizon probabilities
are poor *forecasts* of what the Fed will do, but this project measures how BDC
discounts *react to changes in* expectations, not whether expectations are right.
A change in the 12-month rate is still news the market traded on. The two
measures are compared in the regressions; near-meeting odds are cleaner but
mostly flat between meetings, the 12-month rate moves every day.

FedWatch method (CME): a ZQ contract settles at 100 minus the month's average
daily effective fed funds rate (EFFR). If a meeting changes the rate effective
on day e of a month with N days, the month average A satisfies

    N * A = sum(rate on days 1..e-1) + (N - e + 1) * r_post

Days already past use published EFFR; days before e use the pre-meeting rate.
Months without a meeting anchor the chain (r = A for that month).
"""
from __future__ import annotations

import calendar

import numpy as np
import pandas as pd

from bdc.ingest import fred
from bdc.utils import fomc

STEP_BP = 25.0
LATE_MEETING_DAYS = 7  # if fewer post-meeting days remain in the month, use next month's contract


def _days_in_month(p: pd.Period) -> int:
    return calendar.monthrange(p.year, p.month)[1]


def meeting_path(asof: pd.Timestamp, implied: dict[pd.Period, float], r_now: float,
                 realized: pd.Series | None, meetings: pd.DataFrame, n_meetings: int = 2) -> list[dict]:
    """Expected policy change at the next ``n_meetings`` meetings after ``asof``.

    implied   month -> implied average EFFR (100 - futures price), as of the close of asof
    r_now     current EFFR level (last published EFFR, shifted by any target change
              already announced but not yet in published EFFR)
    realized  daily EFFR already published for days of asof's month (calendar-day index),
              used for the part of the current month that is in the past
    meetings  calendar known on asof (fomc.scheduled_as_of)
    """
    asof = pd.Timestamp(asof).normalize()
    fut = meetings[meetings["decision"] > asof].sort_values("decision")
    out: list[dict] = []
    r_pre = r_now
    m0 = asof.to_period("M")
    month = m0
    eff_by_month: dict[pd.Period, list[pd.Timestamp]] = {}
    for d in fut["decision"]:
        eff = d + pd.Timedelta(days=1)
        eff_by_month.setdefault(eff.to_period("M"), []).append(eff)

    last_needed = fut["decision"].iloc[n_meetings - 1].to_period("M") + 1 if len(fut) >= n_meetings else None
    while len(out) < n_meetings and last_needed is not None and month <= last_needed:
        N = _days_in_month(month)
        A = implied.get(month)
        effs = eff_by_month.get(month, [])
        if A is None:
            if effs:  # a meeting in a month with no price: cannot continue the chain
                break
            month += 1
            continue
        # rate-days already fixed (past days of the current month)
        fixed_sum, fixed_n = 0.0, 0
        if month == m0 and realized is not None and len(realized):
            past = realized[(realized.index.to_period("M") == m0) & (realized.index <= asof)]
            fixed_sum, fixed_n = float(past.sum()), len(past)
        if not effs:
            # no meeting this month: anchor the chain on the contract
            r_pre = (A * N - fixed_sum) / (N - fixed_n) if fixed_n < N else r_pre
            month += 1
            continue
        e = effs[0]
        day_e = e.day  # rate changes on day_e (1-indexed)
        post_days = N - day_e + 1
        pre_days = day_e - 1 - fixed_n
        nxt = month + 1
        if post_days < LATE_MEETING_DAYS and implied.get(nxt) is not None and not eff_by_month.get(nxt):
            r_post = implied[nxt]
            method = "next_month_contract"
        else:
            r_post = (A * N - fixed_sum - r_pre * max(pre_days, 0)) / post_days
            method = "same_month_contract"
        chg_bp = (r_post - r_pre) * 100
        lo = np.floor(chg_bp / STEP_BP) * STEP_BP  # two adjacent 25bp outcomes bracket the mean
        mtg = fut.iloc[len(out)]
        out.append(dict(meeting=mtg["decision"], r_pre=r_pre, r_post=r_post, exp_change_bp=chg_bp,
                        p_cut=float(np.clip(-chg_bp / STEP_BP, 0, 1)),
                        p_cut50=float(np.clip(-chg_bp / STEP_BP - 1, 0, 1)),
                        p_hike=float(np.clip(chg_bp / STEP_BP, 0, 1)),
                        outcome_lo_bp=lo, outcome_hi_bp=lo + STEP_BP, p_outcome_hi=(chg_bp - lo) / STEP_BP,
                        method=method))
        r_pre = r_post
        if len(effs) > 1:  # two rate-setting meetings in one month: rare, not priced separately
            break
        month += 1
    return out


def current_rate(asof: pd.Timestamp, effr: pd.DataFrame, target_mid: pd.Series,
                 decision_days: set | None = None) -> tuple[float, pd.Series]:
    """Last published EFFR plus any target change already announced but not in EFFR yet.

    effr        FRED parse output (date, value, known_date)
    target_mid  daily target-range midpoint indexed by effective date
    Returns (r_now, realized daily EFFR for asof's month, forward-filled over calendar days).
    """
    pub = effr[effr["known_date"] <= asof]
    last = pub.iloc[-1]
    tgt_then = target_mid.asof(last["date"])
    # FRED dates target changes inconsistently (2015-12-16 on the decision day,
    # 2020+ on the effective day = decision + 1). Look one day ahead only on
    # decision days, when the new range is public by the close.
    ahead = decision_days is not None and asof in decision_days
    tgt_next = target_mid.asof(asof + pd.Timedelta(days=1) if ahead else asof)
    r_now = float(last["value"] + (tgt_next - tgt_then))
    m0 = asof.to_period("M")
    s = pub.set_index("date")["value"]
    days = pd.date_range(m0.start_time, asof, freq="D")
    realized = s.reindex(s.index.union(days)).ffill().reindex(days)
    realized = realized[realized.index <= last["date"]]  # only days with a published fixing
    return r_now, realized


def target_midpoint() -> pd.Series:
    up = fred.latest_raw("DFEDTARU").set_index("date")["value"]
    lo = fred.latest_raw("DFEDTARL").set_index("date")["value"]
    return ((up + lo) / 2).sort_index()


def fedwatch_daily(prices: pd.DataFrame, dates: pd.DatetimeIndex, n_meetings: int = 2) -> pd.DataFrame:
    """Daily next-meeting measures from a futures panel (date, contract_month, implied_rate)."""
    effr = fred.latest_raw("EFFR").sort_values("known_date")
    tmid = target_midpoint()
    cal_all = fomc.load(include_all=True)
    decision_days = set(fomc.load()["reaction_date"])
    by_date = {d: g.set_index("contract_month")["implied_rate"].to_dict() for d, g in prices.groupby("date")}
    rows = []
    for t in dates:
        implied = by_date.get(t)
        if not implied:
            continue
        r_now, realized = current_rate(t, effr, tmid, decision_days)
        path = meeting_path(t, implied, r_now, realized, fomc.scheduled_as_of(t, cal_all), n_meetings)
        row = {"date": t, "r_now": r_now}
        for k, p in enumerate(path, 1):
            for key in ("meeting", "exp_change_bp", "p_cut", "p_cut50", "p_hike", "outcome_lo_bp",
                        "outcome_hi_bp", "p_outcome_hi", "method"):
                row[f"m{k}_{key}"] = p[key]
        if len(path) >= 2:
            row["m1m2_cum_change_bp"] = path[0]["exp_change_bp"] + path[1]["exp_change_bp"]
        m12 = t.to_period("M") + 12
        if m12 in implied:
            row["implied_12m"] = implied[m12]
            row["exp_change_12m_bp"] = (implied[m12] - r_now) * 100
        rows.append(row)
    return pd.DataFrame(rows)


def bill_forward_proxy(dates: pd.DatetimeIndex) -> pd.DataFrame:
    """Free 12-month-ahead proxy: 6m->12m forward rate from 6M and 1Y CMT yields.

    CMT yields are bond-equivalent; with simple annual compounding the forward
    for months 6-12 is (1+y1)/(1+y6/2) - 1, annualised x2. Includes term premium
    and the bill-EFFR basis, so use it in changes, not levels.
    """
    y6 = fred.asof_daily("DGS6MO", dates) / 100
    y1 = fred.asof_daily("DGS1", dates) / 100
    fwd = 2 * ((1 + y1) / (1 + y6 / 2) - 1) * 100
    return pd.DataFrame({"date": y1.index, "dgs6mo": y6.to_numpy() * 100, "dgs1": y1.to_numpy() * 100,
                         "fwd_6m12m_bill": fwd.to_numpy()})


def basic_rates(dates: pd.DatetimeIndex) -> pd.DataFrame:
    df = pd.DataFrame({"date": pd.DatetimeIndex(dates)})
    for s, col in [("DGS2", "dgs2"), ("DGS10", "dgs10"), ("EFFR", "effr"), ("SOFR", "sofr")]:
        df[col] = fred.asof_daily(s, dates).to_numpy()
    tmid = target_midpoint()
    df["target_mid"] = tmid.reindex(tmid.index.union(df["date"])).ffill().reindex(df["date"]).to_numpy()
    return df
