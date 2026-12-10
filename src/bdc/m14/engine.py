"""M13 event engine (rules fixed in reports/m14_cef_events_preregistration.md)."""
from __future__ import annotations
import numpy as np, pandas as pd
from scipy import stats

FUND_COST = 0.0025   # per side
HEDGE_COST = 0.0006  # per side
BORROW = 0.02        # per year, short fund legs
DEV_END = pd.Timestamp('2014-12-31')
HO_START, HO_END = pd.Timestamp('2015-01-01'), pd.Timestamp('2026-11-30')


class Panel:
    def __init__(self, p: pd.DataFrame):
        cnt = p.groupby('date').cik.size()
        self.cal = pd.DatetimeIndex(sorted(cnt[cnt >= 20].index))
        p = p[p.date.isin(self.cal)]
        self.ret = p.pivot(index='date', columns='cik', values='ret').reindex(self.cal)
        self.close = p.pivot(index='date', columns='cik', values='close').reindex(self.cal)
        self.adv = p.pivot(index='date', columns='cik', values='adv60').reindex(self.cal)
        self.disc = p.pivot(index='date', columns='cik', values='discount').reindex(self.cal)
        elig = (self.adv.shift(1) >= 100_000) & self.ret.notna()
        r = self.ret.where(elig)
        self.bsum, self.bn = r.sum(axis=1), r.notna().sum(axis=1)
        self.last = self.close.apply(lambda s: s.last_valid_index())

    def idx_after(self, d):  # first trading day strictly after date d
        return int(self.cal.searchsorted(pd.Timestamp(d), side='right'))

    def idx_on_or_before(self, d):
        return int(self.cal.searchsorted(pd.Timestamp(d), side='right')) - 1

    def bench(self, cik, i0, i1):  # daily EW benchmark excluding fund, days i0+1..i1
        sl = slice(i0 + 1, i1 + 1)
        r = self.ret[cik].iloc[sl] if cik in self.ret else None
        own = self.ret[cik].iloc[sl].fillna(0).where((self.adv[cik].shift(1).iloc[sl] >= 100_000) & self.ret[cik].iloc[sl].notna(), 0)
        inc = ((self.adv[cik].shift(1).iloc[sl] >= 100_000) & self.ret[cik].iloc[sl].notna()).astype(int)
        return (self.bsum.iloc[sl] - own) / (self.bn.iloc[sl] - inc).clip(lower=1)


def run_event(P: Panel, cik, signal_date, entry_idx, exit_idx, sign):
    """Return dict with BHAR etc., or None if ineligible."""
    if cik not in P.ret.columns:
        return dict(status='no_price')
    s = P.idx_on_or_before(signal_date)
    if s < 0 or pd.isna(P.adv[cik].iloc[s]) or P.adv[cik].iloc[s] < 250_000 or not (P.close[cik].iloc[s] >= 2):
        return dict(status='illiquid')
    last = P.last[cik]
    li = P.cal.get_loc(last) if last is not None else -1
    exit_idx = min(exit_idx, len(P.cal) - 1, li)
    if exit_idx <= entry_idx:
        return dict(status='no_window')
    sl = slice(entry_idx + 1, exit_idx + 1)
    rf = P.ret[cik].iloc[sl].fillna(0)
    rb = P.bench(cik, entry_idx, exit_idx)
    days = exit_idx - entry_idx
    bh_f, bh_b = (1 + rf).prod() - 1, (1 + rb).prod() - 1
    bhar = bh_f - bh_b
    cost = 2 * FUND_COST + 2 * HEDGE_COST + (BORROW * days / 252 if sign < 0 else 0)
    d0, d1 = P.disc[cik].iloc[entry_idx], P.disc[cik].iloc[exit_idx]
    return dict(status='ok', entry=P.cal[entry_idx], exit=P.cal[exit_idx], days=days, fund_ret=bh_f, bench_ret=bh_b,
                bhar=bhar, signed=sign * bhar, net=sign * bhar - cost, net2x=sign * bhar - 2 * cost,
                adv=P.adv[cik].iloc[s], disc_entry=d0, disc_exit=d1, daily=(sign * (rf - rb.values)).values,
                full=(exit_idx - entry_idx) >= 1)


def clustered_mean(x: pd.Series, groups: pd.Series):
    x = x.astype(float); n = len(x); m = x.mean()
    if n < 3:
        return m, np.nan, np.nan, n
    e = (x - m).groupby(groups.values).sum()
    G = len(e)
    var = (e ** 2).sum() / n ** 2 * (G / (G - 1) if G > 1 else 1)
    se = np.sqrt(var); t = m / se if se > 0 else np.nan
    return m, se, t, n


def calendar_time(P: Panel, res: pd.DataFrame, start, end, cost_mult=1.0):
    """Equal-weight across open positions each day; costs at entry/exit scaled by 1/N_open."""
    cal = P.cal[(P.cal >= start) & (P.cal <= end)]
    pos = {}
    for r in res.itertuples():
        i0 = P.cal.get_loc(r.entry)
        for k, v in enumerate(r.daily):
            d = P.cal[i0 + 1 + k]
            pos.setdefault(d, []).append((v, k == 0, k == len(r.daily) - 1, r.sign))
    rows = []
    for d in cal:
        L = pos.get(d)
        if not L:
            rows.append((d, 0.0, 0)); continue
        n = len(L); g = np.mean([v for v, *_ in L])
        c = sum((FUND_COST + HEDGE_COST) * cost_mult * (a + b) for _, a, b, _ in L) / n
        c += sum(BORROW * cost_mult / 252 for *_, s in L if s < 0) / n
        rows.append((d, g - c, n))
    df = pd.DataFrame(rows, columns=['date', 'ret', 'n']).set_index('date')
    m = df.ret.resample('ME').sum()
    import statsmodels.api as sm
    fit = sm.OLS(m.values, np.ones(len(m))).fit(cov_type='HAC', cov_kwds={'maxlags': 3})
    return dict(ann=m.mean() * 12, t=float(fit.tvalues[0]), active=(df.n > 0).mean(), months=len(m))
