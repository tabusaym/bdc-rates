"""M13: buying tokenized funds below NAV on exchanges (USDY, ONyc). Rules: reports/m13_tokenized_preregistration.md.

    python -m bdc.m13.backtest --stage dev        # pick T on 2024-02-01..2025-06-30
    python -m bdc.m13.backtest --stage holdout    # run once, frozen T from reports/m13/dev_choice.json
Inputs: data/raw/m13/m13_hourly_<chain>.csv (Allium, pulled on Taha's Mac), issuer_nav_daily.csv, DTB3.csv.
"""
import argparse, glob, json, math, os
import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
RAW = os.path.join(ROOT, 'data', 'raw', 'm13')
OUT = os.path.join(ROOT, 'reports', 'm13')
DEV = ('2024-02-01', '2025-07-01')
HOLD = ('2025-07-01', '2026-11-15')
TS = [0.0025, 0.0050, 0.0075, 0.0100]
SWAP = 0.0010          # 0.05% pool fee + 0.05% impact, per swap
BRIDGE = 0.0005
CAP = 250_000
VOL_SHARE = 0.10
BRIDGED = {'solana', 'sei', 'arbitrum', 'ethereum', 'mantle'}
# Real dollar stablecoins by address (Circle USDC, plus USDT and USDG where listed). Bridged USDC variants excluded.
STABLE = {
    'sui': {'0xdba34672e30cb065b1f93e3ab55318768fd6fef66c15942c9f7cb846e2f900e7::usdc::USDC'},
    'solana': {'EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v', 'Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB',
               '2u1tszSeqZ3qBWF3uNGPFc8TzMk2tdiwknnRMWGWjGWH'},
    'ethereum': {'0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48', '0xdac17f958d2ee523a2206206994597c13d831ec7'},
    'arbitrum': {'0xaf88d065e77c8cc2239327c5edb3a432268e5831', '0xfd086bc7cd5c481dcc9c85ebe478a1c0b69fcbb9'},
    'mantle': {'0x09bc4e0d864854c6afb6eb9a9cdf58ac190d0df9', '0x201eba5cc46d216ce6dc03f6a759e8e766e956ae'},
    'sei': {'0xe15fc38f6d8c56af07bbcbe3baf5708a2bf42392'},
}


def load_prices():
    fs = sorted(glob.glob(os.path.join(RAW, 'm13_hourly_*.csv')))
    d = pd.concat([pd.read_csv(f) for f in fs], ignore_index=True)
    d['ok'] = [t in STABLE.get(c, set()) for c, t in zip(d.chain, d.other_token)]
    d = d[d.ok].copy()
    d['hr'] = pd.to_datetime(d.hr, utc=True).dt.tz_localize(None)
    d['usd'] = d.usd.fillna(d.other_amount)
    g = d.groupby(['product_id', 'chain', 'hr']).agg(fund=('fund_amount', 'sum'), stable=('other_amount', 'sum'),
                                                    trades=('trades', 'sum'), usd=('usd', 'sum')).reset_index()
    g['price'] = g.stable / g.fund
    g = g[(g.trades >= 2) & (g.usd >= 1000)].copy()
    nav = pd.read_csv(os.path.join(RAW, 'issuer_nav_daily.csv'))
    nav['product_id'] = nav.ticker.str.lower(); nav['date'] = pd.to_datetime(nav.date)
    navs = {}
    for p, s in nav.groupby('product_id'):
        s = s.set_index('date').nav.sort_index()
        navs[p] = s.reindex(pd.date_range(s.index.min(), '2026-12-31')).ffill()
    g['date'] = g.hr.dt.normalize()
    g['nav'] = [navs[p].get(dt, np.nan) for p, dt in zip(g.product_id, g.date)]
    g = g.dropna(subset=['nav'])
    g['disc'] = 1 - g.price / g.nav
    # Deviation 1 (Dec 10, after the dev run showed it, before any holdout run): drop bad prints more than 10% from NAV (7 hours of 30,281)
    g = g[g.disc.abs() <= 0.10]
    return g.sort_values('hr').reset_index(drop=True), navs


def tbill():
    t = pd.read_csv(os.path.join(RAW, 'DTB3.csv'))
    t.columns = ['date', 'r']; t['date'] = pd.to_datetime(t.date); t['r'] = pd.to_numeric(t.r, errors='coerce') / 100
    s = t.set_index('date').r.reindex(pd.date_range('2023-01-01', '2026-12-31')).ffill()
    return (s / 365).cumsum()   # cumulative simple daily accrual


def carry(cum, a, b):
    return float(cum.get(b.normalize(), np.nan) - cum.get(a.normalize(), np.nan)) + 0.0


def trade_row(strategy, product, chain, t_sig, t_in, t_out, p_in, p_out, size, cum):
    gross = p_out / p_in - 1
    days = max((t_out - t_in).total_seconds() / 86400, 1 / 24)
    ex = gross - carry(cum, t_in, t_out)
    return dict(strategy=strategy, product=product, chain=chain, t_signal=t_sig, t_in=t_in, t_out=t_out, p_in=p_in, p_out=p_out,
                size=size, days=days, ret=gross, excess=ex, usd_excess=ex * size)


def next_hour(s, t):
    i = s.hr.searchsorted(t, side='right')
    return None if i >= len(s) else s.iloc[i]


def redeemer(px, navs, cum, T, a, b):
    out = []
    for (p, c), s in px[(px.product_id == 'usdy')].groupby(['product_id', 'chain']):
        s = s.reset_index(drop=True); free = pd.Timestamp(a)
        for _, r in s[(s.hr >= a) & (s.hr < b) & (s.disc >= T)].iterrows():
            if r.hr < free: continue
            n = next_hour(s, r.hr)
            if n is None or n.hr >= pd.Timestamp(b): continue
            exit_d = n.hr.normalize() + pd.Timedelta(days=7)
            p_out = navs[p].get(exit_d, np.nan)
            if not np.isfinite(p_out): continue
            size = min(CAP, VOL_SHARE * n.usd)
            out.append(trade_row('redeemer', p, c, r.hr, n.hr, exit_d, n.price * (1 + SWAP), p_out, size, cum))
            free = exit_d
    return out


def holder(px, navs, cum, T, a, b):
    out = []
    for (p, c), s in px.groupby(['product_id', 'chain']):
        s = s.reset_index(drop=True); free = pd.Timestamp(a)
        for _, r in s[(s.hr >= a) & (s.hr < b) & (s.disc >= T)].iterrows():
            if r.hr < free: continue
            n = next_hour(s, r.hr)
            if n is None or n.hr >= pd.Timestamp(b): continue
            later = s[(s.hr > n.hr) & (s.disc < T / 4) & (s.hr < n.hr + pd.Timedelta(days=90))]
            if len(later):
                x = next_hour(s, later.iloc[0].hr)
            else:
                x = next_hour(s, n.hr + pd.Timedelta(days=90) - pd.Timedelta(seconds=1))
            if x is None: continue   # no exit inside the data: dropped (counted in the report)
            size = min(CAP, VOL_SHARE * n.usd)
            out.append(trade_row('holder', p, c, r.hr, n.hr, x.hr, n.price * (1 + SWAP), x.price * (1 - SWAP), size, cum))
            free = x.hr
    return out


def crosschain(px, navs, cum, T, a, b):
    s = px[(px.product_id == 'usdy') & (px.chain.isin(BRIDGED))]
    by = {c: g.reset_index(drop=True) for c, g in s.groupby('chain')}
    wide = s[(s.hr >= a) & (s.hr < b)].pivot_table(index='hr', columns='chain', values='price')
    out, free = [], pd.Timestamp(a)
    for h, row in wide.iterrows():
        if h < free: continue
        r = row.dropna()
        if len(r) < 2: continue
        lo, hi = r.idxmin(), r.idxmax()
        if r[lo] > r[hi] * (1 - T): continue
        n = next_hour(by[lo], h)
        if n is None or n.hr >= pd.Timestamp(b): continue
        x = next_hour(by[hi], n.hr)
        if x is None: continue
        size = min(CAP, VOL_SHARE * n.usd, VOL_SHARE * x.usd)
        t = trade_row('crosschain', 'usdy', f'{lo}->{hi}', h, n.hr, x.hr, n.price * (1 + SWAP + BRIDGE), x.price * (1 - SWAP), size, cum)
        out.append(t); free = x.hr
    return out


STRATS = {'redeemer': redeemer, 'holder': holder, 'crosschain': crosschain}


def summarize(tr, a, b):
    weeks = pd.date_range(a, b, freq='W-SUN')
    if tr.empty:
        return dict(trades=0, usd_excess=0.0, ann_excess_on_capital=np.nan, t_weekly=np.nan, traded_per_month=0.0,
                    mean_excess_pct=np.nan, gross_mean_pct=np.nan)
    wk = tr.set_index('t_in').usd_excess.resample('W-SUN').sum().reindex(weeks, fill_value=0.0)
    sd = wk.std(ddof=1)
    months = (pd.Timestamp(b) - pd.Timestamp(a)).days / 30.44
    cap_years = (tr['size'] * tr.days / 365).sum()
    return dict(trades=len(tr), usd_excess=float(tr.usd_excess.sum()),
                ann_excess_on_capital=float(tr.usd_excess.sum() / cap_years) if cap_years > 0 else np.nan,
                t_weekly=float(wk.mean() / (sd / math.sqrt(len(wk)))) if sd > 0 else np.nan,
                traded_per_month=float(tr['size'].sum() / months),
                mean_excess_pct=float(tr.excess.mean() * 100), gross_mean_pct=float(tr.ret.mean() * 100))


def gap_halflife(px, a, b):
    s = px[(px.product_id == 'usdy') & (px.hr >= a) & (px.hr < b)]
    d = s.assign(prem=-s.disc).groupby(['date', 'chain']).prem.mean().unstack()
    if 'sui' not in d or 'solana' not in d: return dict(n=0)
    g = (d.sui - d.solana).dropna()
    full = g.reindex(pd.date_range(g.index.min(), g.index.max()))
    y, x = full.shift(-1), full
    m = y.notna() & x.notna()
    phi = float(np.polyfit(x[m], y[m], 1)[0]) if m.sum() > 10 else np.nan
    hl = math.log(0.5) / math.log(phi) if 0 < phi < 1 else np.nan
    return dict(n_days=int(g.size), mean_gap_pct=float(g.mean() * 100), median_gap_pct=float(g.median() * 100), ar1=phi, halflife_days=hl)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--stage', choices=['dev', 'holdout'], required=True); A = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    px, navs = load_prices(); cum = tbill()
    a, b = DEV if A.stage == 'dev' else HOLD
    res = {'stage': A.stage, 'period': [a, b], 'strategies': {}, 'gap': gap_halflife(px, a, b)}
    if A.stage == 'dev':
        choice = {}
        for k, f in STRATS.items():
            rows = {}
            for T in TS:
                tr = pd.DataFrame(f(px, navs, cum, T, a, b))
                rows[T] = summarize(tr, a, b)
                tr.to_csv(os.path.join(OUT, f'dev_trades_{k}_{int(T * 1e4)}bp.csv'), index=False)
            best = max(TS, key=lambda T: rows[T]['usd_excess'])
            choice[k] = best if rows[best]['usd_excess'] > 0 else 0.005
            res['strategies'][k] = {f'{int(T * 1e4)}bp': v for T, v in rows.items()}
        res['choice'] = choice
        json.dump(choice, open(os.path.join(OUT, 'dev_choice.json'), 'w'), indent=1)
    else:
        choice = json.load(open(os.path.join(OUT, 'dev_choice.json')))
        for k, f in STRATS.items():
            T = choice[k]; tr = pd.DataFrame(f(px, navs, cum, T, a, b))
            tr.to_csv(os.path.join(OUT, f'holdout_trades_{k}.csv'), index=False)
            s = summarize(tr, a, b)
            s['T_bp'] = int(T * 1e4)
            s['pass'] = bool(s['trades'] and s['ann_excess_on_capital'] >= 0.02 and s['t_weekly'] > 2 and s['traded_per_month'] >= 100_000)
            res['strategies'][k] = s
    json.dump(res, open(os.path.join(OUT, f'{A.stage}_results.json'), 'w'), indent=1, default=str)
    print(json.dumps(res, indent=1, default=str))


if __name__ == '__main__':
    main()
