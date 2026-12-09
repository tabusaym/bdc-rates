"""Monthly tercile backtest (M10).

Timeline for each rebalance:
  signal date s  = last trading day of the month; signals are the latest weekly
                   values dated on or before s (all built from data known before
                   their own date: M2-M6 as-of joins)
  execution day e = next trading day after s; trades at e's close
  holding        = close of e to close of the next execution day; weights drift
                   with prices inside the month (buy and hold)
Eligible: credit BDCs with 60-day median dollar volume >= $1M at s and a signal.
Version A: long the top tercile, short BIZD for the same dollar amount.
Version B: long the top tercile, short the bottom tercile (equal dollars).
Costs: (half spread + slippage) on every dollar traded, BIZD hedge traded at
5 bp + 1 bp; borrow cost accrues daily on short dollars. A stock that stops
trading inside a month is held as cash until the next rebalance.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
import yaml

from bdc.utils.paths import CONFIG, PROCESSED

S = yaml.safe_load(open(CONFIG / "settings.yaml"))


@dataclass
class Costs:
    trade_bps: float = S["costs"]["half_spread_bps_default"] + S["costs"]["slippage_bps"]
    hedge_bps: float = 6.0
    borrow_bps: float = S["costs"]["borrow_bps_annual_default"]

    def scaled(self, k: float) -> "Costs":
        return Costs(self.trade_bps * k, self.hedge_bps * k, self.borrow_bps * k)


def load_inputs():
    d = pd.read_parquet(PROCESSED / "discount_daily.parquet", columns=["cik", "date", "ret_tr", "category"])
    d = d[d.category != "venture"]
    d["date"] = pd.to_datetime(d.date)
    R = d.pivot_table(index="date", columns="cik", values="ret_tr")
    R = R.where(R.abs() < 0.75)  # obvious data errors
    c = pd.read_parquet(PROCESSED / "controls_daily.parquet")
    c["date"] = pd.to_datetime(c.date)
    c = c.set_index("date").reindex(R.index)
    w = pd.read_parquet(PROCESSED / "discount_weekly.parquet")
    w = w[w.category != "venture"]
    cov = pd.read_parquet(PROCESSED / "coverage_weekly.parquet")
    cov["date"] = cov.date.astype("datetime64[us]")
    w = w.merge(cov[["cik", "date", "cov_fwd", "cov_now", "d_cov"]], on=["cik", "date"], how="left")
    w = w.sort_values(["cik", "date"])
    w["dcov_fwd_4w"] = w.cov_fwd - w.groupby("cik").cov_fwd.shift(4)
    w["date"] = pd.to_datetime(w.date)
    return R, c, w


# signal name -> (column, sign): sign +1 = long the highest values
SIGNALS = {
    "fwd_coverage": ("cov_fwd", +1),
    "coverage_change_1m": ("dcov_fwd_4w", +1),
    "rate_implied_cov_change": ("d_cov", +1),
    "naive_widest_discount": ("discount", -1),
    "current_coverage": ("cov_now", +1),
}


def rebalance_dates(idx: pd.DatetimeIndex, start, end):
    s = pd.Series(idx, index=idx)
    me = s.groupby(idx.to_period("M")).max()
    me = me[(me >= pd.Timestamp(start)) & (me <= pd.Timestamp(end))]
    out = []
    for sd in me:
        pos = idx.searchsorted(sd) + 1
        if pos < len(idx):
            out.append((sd, idx[pos]))
    return out


def signal_snapshot(w, sd):
    snap = w[(w.date <= sd) & (w.date > sd - pd.Timedelta(days=10))]
    return snap.sort_values("date").groupby("cik").last()


def run(R, c, w, signal: str | None, version="A", start="2013-02-28", end="2024-12-31",
        costs: Costs = Costs(), min_adv=S["backtest_liquidity_min_adv_usd"], n_groups=3):
    """Daily net return series of a strategy plus a per-rebalance log.
    signal=None -> equal-weighted basket of all eligible names (benchmark)."""
    endt = pd.Timestamp(end)
    rb = [x for x in rebalance_dates(R.index, start, end) if x[1] <= endt]
    last_day = R.index[R.index <= endt][-1]
    daily, logs = [], []
    held = pd.Series(dtype=float)  # current long weights (drifted)
    held_s = pd.Series(dtype=float)
    hedge_prev = 0.0
    for k, (sd, ed) in enumerate(rb):
        # the last holding period stops at `end`: nothing after it is ever used
        nxt = rb[k + 1][1] if k + 1 < len(rb) else last_day
        snap = signal_snapshot(w, sd)
        snap = snap[(snap.adv_usd_60d >= min_adv) & snap.index.isin(R.columns)]
        if signal is None:
            longs, shorts = snap.index, pd.Index([])
        else:
            col, sign = SIGNALS[signal]
            x = (snap[col] * sign).dropna()
            if len(x) < 3 * n_groups:
                continue
            q = pd.qcut(x.rank(method="first"), n_groups, labels=False)
            longs, shorts = x.index[q == n_groups - 1], x.index[q == 0]
        new_l = pd.Series(1.0 / len(longs), index=longs)
        new_s = pd.Series(1.0 / len(shorts), index=shorts) if (version == "B" and len(shorts)) else pd.Series(dtype=float)
        turn = new_l.sub(held, fill_value=0).abs().sum() + new_s.sub(held_s, fill_value=0).abs().sum()
        hedge = 1.0 if version == "A" else 0.0
        cost = turn * costs.trade_bps / 1e4 + abs(hedge - hedge_prev) * costs.hedge_bps / 1e4
        # hold from close of ed to close of nxt
        period = R.loc[(R.index > ed) & (R.index <= nxt)]
        rl = period.reindex(columns=new_l.index).fillna(0.0)
        gl = (1 + rl).cumprod()
        vl = gl.mul(new_l, axis=1)
        long_val = vl.sum(axis=1)
        long_ret = long_val.pct_change().fillna(long_val.iloc[0] - 1) if len(long_val) else long_val
        ret = long_ret.copy()
        short_val = None
        if version == "B" and len(new_s):
            rs = period.reindex(columns=new_s.index).fillna(0.0)
            vs = (1 + rs).cumprod().mul(new_s, axis=1)
            short_val = vs.sum(axis=1)
            short_ret = short_val.pct_change().fillna(short_val.iloc[0] - 1)
            ret = long_ret - short_ret - costs.borrow_bps / 1e4 / 252
            held_s = vs.iloc[-1] / vs.iloc[-1].sum()
        elif version == "A":
            b = c.bizd_ret.reindex(period.index).fillna(0.0)
            ret = long_ret - b - costs.borrow_bps / 1e4 / 252
        if len(ret):
            ret.iloc[0] -= cost
        daily.append(ret)
        held = vl.iloc[-1] / vl.iloc[-1].sum() if len(vl) else new_l
        hedge_prev = hedge
        logs.append(dict(signal_date=sd, exec_date=ed, n_eligible=len(snap), n_long=len(longs),
                         n_short=len(new_s), turnover=turn, cost=cost,
                         period_ret=(1 + ret).prod() - 1 if len(ret) else np.nan))
    s = pd.concat(daily) if daily else pd.Series(dtype=float)
    s = s[~s.index.duplicated()]
    return s, pd.DataFrame(logs)


def stats(r: pd.Series, logs: pd.DataFrame | None = None) -> dict:
    r = r.dropna()
    if r.empty:
        return {}
    ann = (1 + r).prod() ** (252 / len(r)) - 1
    vol = r.std() * np.sqrt(252)
    nav = (1 + r).cumprod()
    dd = (nav / nav.cummax() - 1).min()
    m = (1 + r).groupby(r.index.to_period("M")).prod() - 1
    out = dict(ann_return=ann, ann_vol=vol, sharpe=(r.mean() * 252) / vol if vol else np.nan, max_drawdown=dd,
               hit_rate_monthly=(m > 0).mean(), months=len(m))
    if logs is not None and len(logs):
        out["turnover_per_rebalance"] = logs.turnover.mean()
        out["avg_names_long"] = logs.n_long.mean()
    return out
