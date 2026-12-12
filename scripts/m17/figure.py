"""M17 figure: mean and median cumulative abnormal return (token - beta x BTC/ETH) from t-45 to t+45, dev vs holdout."""
import numpy as np, pandas as pd, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
px = pd.read_csv('data/raw/m17/prices.csv.gz', parse_dates=['day']).pivot(index='day', columns='gecko_id', values='price')
px = px.reindex(pd.date_range(px.index.min(), px.index.max(), freq='D'))
R = px.pct_change(fill_method=None).mask(lambda x: x.abs() > 0.8); B = R[['bitcoin', 'ethereum']].mean(axis=1)
fig, ax = plt.subplots(figsize=(8, 4.5))
for S, c in [('dev', '#4C72B0'), ('holdout', '#DD8452')]:
    ok = pd.read_csv(f'reports/m17/{S}_events.csv', parse_dates=['day'])
    M = []
    for r in ok.itertuples():
        idx = pd.date_range(r.day - pd.Timedelta(days=44), r.day + pd.Timedelta(days=45))
        if idx[-1] > R.index[-1]: continue
        ar = (R[r.gecko_id].reindex(idx) - r.beta * B.reindex(idx)).fillna(0)
        M.append(np.log1p(ar.clip(lower=-0.99)).cumsum().values)
    M = np.array(M); x = np.arange(-44, 46)
    ax.plot(x, 100 * np.expm1(M.mean(0)), color=c, label=f'{S} (n={len(M)}), mean of log CAR')
    ax.plot(x, 100 * np.expm1(np.median(M, 0)), color=c, ls='--', label=f'{S}, median')
ax.axvline(0, color='k', lw=.8); ax.axhline(0, color='grey', lw=.5)
for a in (-31, -1, 14, 44): ax.axvline(a, color='grey', lw=.5, ls=':')
ax.set_xlabel('days from scheduled insider unlock'); ax.set_ylabel('cumulative abnormal return vs beta x BTC/ETH (%)')
ax.set_title('M17: insider token unlocks >= 0.5% of max supply'); ax.legend(fontsize=8)
fig.tight_layout(); fig.savefig('reports/figures/m17_unlock_car.png', dpi=150)
