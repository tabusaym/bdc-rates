"""M17 engine. Usage: python scripts/m17/run.py dev|holdout   (rules: reports/m17_token_unlocks_preregistration.md)"""
import sys, numpy as np, pandas as pd, statsmodels.api as sm
SAMPLE = sys.argv[1]
RANGES = {'dev': ('2020-01-01', '2024-06-30'), 'holdout': ('2024-07-01', '2026-10-31')}
lo, hi = RANGES[SAMPLE]
px = pd.read_csv('data/raw/m17/prices.csv.gz', parse_dates=['day']).pivot(index='day', columns='gecko_id', values='price')
px = px.reindex(pd.date_range(px.index.min(), px.index.max(), freq='D'))
R = px.pct_change(fill_method=None)
R = R.mask(R.abs() > 0.8)
B = R[['bitcoin', 'ethereum']].mean(axis=1, skipna=False)
cum = pd.read_parquet('data/processed/m17_cum_unlocked.parquet').set_index(['protocol', 'day']).cum_unlocked
ALL = pd.read_csv('reports/m17/events_all.csv', parse_dates=['day'])
D = pd.Timedelta(days=1)

def select(ev, thr, group='insider'):
    ev = ev[(ev.group == group) & (ev['size'] >= thr) & ev.day.between(lo, hi) & ev.gecko_id.notna()].sort_values('day')
    keep, last = [], {}
    for r in ev.itertuples():   # spacing: no kept event for this token in the previous 25 days
        k = r.gecko_id
        if k in last and (r.day - last[k]).days <= 25: continue
        keep.append(r.Index); last[k] = r.day
    return ev.loc[keep]

def tradeable(r):
    t0 = r.day - 31 * D; g = r.gecko_id
    if g not in px or t0 not in px.index or pd.isna(px.at[t0, g]): return 'no price t-31'
    if px[g].loc[:t0].notna().sum() < 150: return 'short history'
    cu = cum.get((r.protocol, t0), np.nan)
    if not (px.at[t0, g] * cu >= 50e6): return 'mcap proxy < $50M'
    return 'ok'

def beta(g, t):
    y = R[g].loc[t - 210 * D: t - 31 * D]; x = B.loc[y.index]; m = y.notna() & x.notna()
    if m.sum() < 90: return 1.0
    return float(np.polyfit(x[m], y[m], 1)[0])

def bhar(g, t, a, b, bt, eth_only=False):
    idx = pd.date_range(t + (a + 1) * D, t + b * D, freq='D')
    if idx[-1] > R.index[-1]: return np.nan, np.nan
    y = R[g].reindex(idx); x = (R['ethereum'] if eth_only else B).reindex(idx)
    if y.notna().mean() < 0.9 or x.notna().mean() < 0.9: return np.nan, np.nan
    ry = (1 + y.fillna(0)).prod() - 1; rx = (1 + x.fillna(0)).prod() - 1
    return ry - (1.0 if eth_only else bt) * rx, ry

WIN = {'H1': (-31, -1, -1), 'H2': (-1, 14, -1), 'H3': (14, 44, 1)}

def cl_mean(v, months):
    m = pd.Series(v).notna().values
    if m.sum() < 3: return np.nan, np.nan, np.nan
    f = sm.OLS(np.asarray(v)[m], np.ones(m.sum())).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(np.asarray(months)[m])[0]})
    return f.params[0], f.tvalues[0], f.pvalues[0]

def costs(days, sign, route, mult=1):
    if route == 'perp': return mult * (0.006 + 0.001 + 0.10 * days / 365)
    return mult * 0.012

def calendar(rows, H, mult=1):
    a, b, s = WIN[H]; rets = {}
    for r in rows.itertuples():
        idx = pd.date_range(r.day + (a + 1) * D, r.day + b * D, freq='D'); n = len(idx)
        ar = s * (R[r.gecko_id].reindex(idx) - r.beta * B.reindex(idx)) - costs(n, s, 'perp', mult) / n
        for d, v in ar.dropna().items(): rets.setdefault(d, []).append(v)
    if not rets: return np.nan, np.nan, np.nan
    d = pd.Series({k: np.mean(v) for k, v in rets.items()}).sort_index()
    full = d.reindex(pd.date_range(lo, pd.Timestamp(hi) + 45 * D, freq='D'), fill_value=0.0)
    mo = full.groupby(full.index.to_period('M')).apply(lambda x: (1 + x).prod() - 1)
    f = sm.OLS(mo.values, np.ones(len(mo))).fit(cov_type='HAC', cov_kwds={'maxlags': 3})
    return (1 + mo.mean()) ** 12 - 1, f.tvalues[0], (mo != 0).mean()

def build(thr=0.005, group='insider'):
    ev = select(ALL, thr, group).copy()
    ev['status'] = [tradeable(r) for r in ev.itertuples()]
    ok = ev[ev.status == 'ok'].copy()
    ok['beta'] = [beta(r.gecko_id, r.day) for r in ok.itertuples()]
    for H, (a, b, s) in WIN.items():
        v = [bhar(r.gecko_id, r.day, a, b, r.beta) for r in ok.itertuples()]
        ok[H + '_bhar'] = [x[0] for x in v]; ok[H + '_raw'] = [x[1] for x in v]
        ok[H + '_eth'] = [bhar(r.gecko_id, r.day, a, b, 1, True)[0] for r in ok.itertuples()]
    ok['H4_bhar'] = [bhar(r.gecko_id, r.day, -31, 14, r.beta)[0] for r in ok.itertuples()]
    ok['month'] = ok.day.dt.to_period('M').astype(str)
    return ev, ok

def summarize(ok, label):
    out = []
    for H, (a, b, s) in WIN.items():
        v = ok[H + '_bhar']; n = v.notna().sum(); days = b - a
        mu, t, p = cl_mean(s * v, ok.month)
        net = (s * v - costs(days, s, 'perp')).mean(); net2 = (s * v - costs(days, s, 'perp', 2)).mean()
        spot = (s * ok[H + '_raw'] - costs(days, s, 'spot')).mean()
        mu_eth = (s * ok[H + '_eth']).mean()
        ct = calendar(ok[v.notna()], H) if label == 'primary' else (np.nan,) * 3
        out.append(dict(set=label, H=H, n=n, signed_bhar=mu, t=t, p_two=p, p_one=p / 2 if t > 0 else 1 - p / 2,
                        hit=(s * v > 0).mean(), net_perp=net, net_perp_2x=net2, net_spot_route=spot, signed_eth_beta1=mu_eth,
                        cal_net_ann=ct[0], cal_t=ct[1], cal_share_months=ct[2]))
    m = ok.H4_bhar.notna() & (ok['size'] > 0)
    if m.sum() > 10:
        X = sm.add_constant(np.log(ok.loc[m, 'size'].values))
        f = sm.OLS(ok.loc[m, 'H4_bhar'].values, X).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(ok.loc[m, 'month'])[0]})
        out.append(dict(set=label, H='H4', n=int(m.sum()), signed_bhar=f.params[1], t=f.tvalues[1], p_two=f.pvalues[1],
                        p_one=f.pvalues[1] / 2 if f.params[1] < 0 else 1 - f.pvalues[1] / 2))
    return out

ev, ok = build()
res = summarize(ok, 'primary')
st = ev.status.value_counts(); print(st.to_string())
if SAMPLE == 'dev':
    from statsmodels.stats.multitest import multipletests
    ps = [r['p_two'] for r in res]; holm = multipletests(ps, method='holm')[1]
    for r, h in zip(res, holm): r['p_holm'] = h
# secondary
sec = []
for name, sub in [('cat=insiders only', ok[ok.categories.str.contains('insiders') & ~ok.categories.str.contains('privateSale')]),
                  ('cat=has privateSale', ok[ok.categories.str.contains('privateSale')]),
                  ('first cliff of a section', ok[ok.any_first_cliff == True]), ('repeat cliffs', ok[ok.any_first_cliff != True]),
                  ('size >= 2%', ok[ok['size'] >= 0.02])]:
    if len(sub) > 5: sec += summarize(sub, name)
for thr, name in [(0.001, 'size >= 0.1%')]:
    sec += summarize(build(thr)[1], name)
sec += summarize(build(0.005, 'other')[1], 'non-insider cliffs >= 0.5% (contrast)')
pd.DataFrame(res + sec).to_csv(f'reports/m17/{SAMPLE}_results.csv', index=False)
ev.to_csv(f'reports/m17/{SAMPLE}_event_status.csv', index=False)
ok.to_csv(f'reports/m17/{SAMPLE}_events.csv', index=False)
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 30)
print(pd.DataFrame(res + sec).round(4).to_string())
