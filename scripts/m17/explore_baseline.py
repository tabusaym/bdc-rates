"""M17 EXPLORATORY (not pre-registered): is the unlock-window underperformance different from these tokens' everyday drift?
Per-day mean abnormal return (token - beta x (BTC+ETH)/2, beta = event beta) inside each window vs on 'quiet' days
(no insider or other cliff >= 0.1% within 45 days), same tokens and same sample period."""
import numpy as np, pandas as pd
px = pd.read_csv('data/raw/m17/prices.csv.gz', parse_dates=['day']).pivot(index='day', columns='gecko_id', values='price')
px = px.reindex(pd.date_range(px.index.min(), px.index.max(), freq='D'))
R = px.pct_change(fill_method=None); R = R.mask(R.abs() > 0.8)
B = R[['bitcoin', 'ethereum']].mean(axis=1)
allc = pd.read_csv('reports/m17/events_all.csv', parse_dates=['day']); allc = allc[allc['size'] >= .001]
rows = []
for S, (lo, hi) in {'dev': ('2020-01-01', '2024-06-30'), 'holdout': ('2024-07-01', '2026-10-31')}.items():
    ok = pd.read_csv(f'reports/m17/{S}_events.csv', parse_dates=['day'])
    bet = ok.groupby('gecko_id').beta.median()
    idx = pd.date_range(lo, hi)
    for g, b in bet.items():
        ar = (R[g] - b * B).reindex(idx)
        near = pd.Series(False, index=idx)
        for d in allc[allc.gecko_id == g].day: near |= (idx >= d - pd.Timedelta(days=45)) & (idx <= d + pd.Timedelta(days=45))
        lab = pd.Series('other', index=idx); lab[~near] = 'quiet'
        for d in ok[ok.gecko_id == g].day:
            for w, (a, z) in {'H1 pre [-30,-1]': (-30, -1), 'H2 [0,+14]': (0, 14), 'H3 [+15,+44]': (15, 44)}.items():
                m = (idx >= d + pd.Timedelta(days=a)) & (idx <= d + pd.Timedelta(days=z)); lab[m] = w
        rows.append(pd.DataFrame({'sample': S, 'g': g, 'lab': lab.values, 'ar': ar.values}))
df = pd.concat(rows).dropna()
t = df.groupby(['sample', 'lab']).ar.agg(['count', 'mean', 'median'])
t['mean_x30_pct'] = t['mean'] * 30 * 100
print(t.round(5).to_string())
t.to_csv('reports/m17/explore_baseline.csv')
