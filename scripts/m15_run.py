"""M15: CEF year-end tax-loss test. Protocol: reports/m15_cef_taxloss_preregistration.md

Usage: python scripts/m15_run.py dev|holdout|live
Outputs: reports/m15/{sample}_*.csv
"""
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'reports' / 'm15'
OUT.mkdir(parents=True, exist_ok=True)
SAMPLES = {'dev': range(1996, 2014), 'holdout': range(2014, 2026)}
MUNI = re.compile(r'MUNI|TAX[- ]FREE|TAX[- ]EXEMPT', re.I)
FUND_SIDE, HEDGE_SIDE, BORROW = 0.0025, 0.0006, 0.02


def load():
    p = pd.read_parquet(ROOT / 'data/processed/m14/cef_panel.parquet')
    u = pd.read_csv(ROOT / 'data/processed/m14/cef_universe_raw.csv')
    muni = set(u.loc[u.name.str.contains(MUNI, na=False), 'cik'])
    p['muni'] = p.cik.isin(muni)
    ret = p.pivot_table(index='date', columns='cik', values='ret')
    close = p.pivot_table(index='date', columns='cik', values='close')
    adv = p.pivot_table(index='date', columns='cik', values='adv60')
    disc = p.pivot_table(index='date', columns='cik', values='discount')
    dates = ret.index
    return ret, close, adv, disc, dates, muni


def eligible(ret, close, adv, dates, y, sig):
    yr = dates[(dates.year == y) & (dates <= sig)]
    nret = ret.loc[yr].notna().sum()
    ok = (close.loc[sig] >= 2) & (adv.loc[sig] >= 250e3) & (nret >= 200)
    return ok[ok].index


def ytd(ret, dates, y, sig):
    yr = dates[(dates.year == y) & (dates <= sig)]
    return (1 + ret.loc[yr].fillna(0)).prod() - 1


def bh(ret, funds, d0, d1):
    """Equal-weight buy-and-hold return entering at close d0, exiting at close d1 (missing = cash)."""
    w = ret.loc[(ret.index > d0) & (ret.index <= d1), funds].fillna(0)
    return (1 + w).prod() - 1


def one_year(ret, close, adv, dates, muni, y, h, q=5, exit_n=10):
    dec = dates[(dates.year == y) & (dates.month == 12)]
    D = dec[-1]
    jan = dates[(dates.year == y + 1) & (dates.month == 1)]
    iD = dates.get_loc(D)
    if h in ('H1', 'H2'):
        sig, d0 = dates[iD - 1], D
        if len(jan) < exit_n:
            return None
        d1 = jan[exit_n - 1]
    else:
        sig, d0, d1 = dates[iD - 11], dates[iD - 10], D
    el = eligible(ret, close, adv, dates, y, sig)
    if h == 'H2':
        el = el[el.isin(muni)]
    if len(el) < 10:
        return None
    r = ytd(ret, dates, y, sig)[el]
    cut = r.quantile(1 / q)
    los = r[r <= cut].index
    rl, rb = bh(ret, los, d0, d1), bh(ret, el, d0, d1)
    l = rl.mean()
    b = rb.mean()
    sign = -1 if h == 'H3' else 1
    days = len(dates[(dates > d0) & (dates <= d1)])
    borrow = BORROW * days / 252 if h == 'H3' else 0
    net1 = sign * (l - b) - 2 * FUND_SIDE - 2 * HEDGE_SIDE - borrow
    net2 = sign * (l - b) - 4 * FUND_SIDE - 2 * HEDGE_SIDE - borrow
    raw_net = l - 2 * FUND_SIDE
    return dict(year=y, hyp=h, n_elig=len(el), n_losers=len(los), ytd_cut=cut, d0=d0.date(), d1=d1.date(),
                loser_ret=l, bench_ret=b, bhar=l - b, net_1x=net1, net_2x=net2, long_only_net=raw_net,
                losers=' '.join(map(str, los)))


def ttest(x, two_sided, sign):
    x = np.asarray(x, float)
    t = x.mean() / (x.std(ddof=1) / np.sqrt(len(x)))
    p = 2 * stats.t.sf(abs(t), len(x) - 1) if two_sided else stats.t.sf(sign * t, len(x) - 1)
    return t, p


def run(sample):
    ret, close, adv, disc, dates, muni = load()
    rows = []
    for h in ('H1', 'H2', 'H3'):
        for y in SAMPLES[sample]:
            r = one_year(ret, close, adv, dates, muni, y, h)
            if r:
                rows.append(r)
    ev = pd.DataFrame(rows)
    ev.to_csv(OUT / f'{sample}_years.csv', index=False)
    summ = []
    for h, g in ev.groupby('hyp'):
        sign = -1 if h == 'H3' else 1
        t, p = ttest(g.bhar, sample == 'dev', sign)
        summ.append(dict(hyp=h, years=len(g), mean_bhar=g.bhar.mean(), t=t, p=p,
                         pct_years_right=(sign * g.bhar > 0).mean(), net_1x=g.net_1x.mean(),
                         net_2x=g.net_2x.mean(), long_only_net=g.long_only_net.mean() if h != 'H3' else np.nan,
                         avg_losers=g.n_losers.mean()))
    s = pd.DataFrame(summ)
    if sample == 'dev':
        order = s.p.sort_values().index
        m, run_max = len(s), 0
        holm = {}
        for k, i in enumerate(order):
            run_max = max(run_max, min(1, (m - k) * s.p[i]))
            holm[i] = run_max
        s['holm_p'] = pd.Series(holm)
    s.to_csv(OUT / f'{sample}_summary.csv', index=False)
    print(s.to_string())

    # secondary (labelled exploratory)
    sec = []
    for h in ('H1', 'H2'):
        for q in (3, 5):
            for n in (5, 10, 20):
                xs = [one_year(ret, close, adv, dates, muni, y, h, q=q, exit_n=n) for y in SAMPLES[sample]]
                xs = pd.DataFrame([x for x in xs if x])
                t, p = ttest(xs.bhar, False, 1)
                sec.append(dict(hyp=h, quantiles=q, exit_days=n, years=len(xs), mean_bhar=xs.bhar.mean(), t=t,
                                net_1x=xs.net_1x.mean(), pct_pos=(xs.bhar > 0).mean()))
    sec = pd.DataFrame(sec)
    sec.to_csv(OUT / f'{sample}_secondary.csv', index=False)
    print(sec.to_string())


if __name__ == '__main__':
    run(sys.argv[1])
