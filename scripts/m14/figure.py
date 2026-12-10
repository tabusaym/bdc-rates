"""Figure: average cumulative abnormal return (signed: fund minus EW CEF benchmark) after rights-offering record date, and after activist 13Ds."""
import numpy as np, pandas as pd, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from bdc.m14.engine import Panel
from bdc.utils.paths import PROCESSED, ROOT
P = Panel(pd.read_parquet(PROCESSED / 'm14' / 'cef_panel.parquet'))
fig, ax = plt.subplots(1, 2, figsize=(11, 4))
for k, (h, horizon, title) in enumerate([('H5', 42, 'Rights offering: fund minus CEF benchmark\nfrom the day after record date'), ('H1', 252, 'Activist 13D: fund minus CEF benchmark\nfrom the day after filing')]):
    for mode, col in (('dev', '#888888'), ('holdout', '#1f5fa8')):
        e = pd.read_csv(ROOT / 'reports' / 'm14' / f'{mode}_events.csv', parse_dates=['entry'])
        e = e[e.h == h]; paths = []
        for r in e.itertuples():
            i0 = P.cal.get_loc(r.entry); i1 = min(i0 + horizon, len(P.cal) - 1)
            rf = P.ret[r.cik].iloc[i0 + 1:i1 + 1].fillna(0).values
            rb = P.bench(r.cik, i0, i1).values
            c = np.cumprod(1 + rf) - np.cumprod(1 + rb)
            paths.append(np.pad(c, (0, horizon - len(c)), constant_values=np.nan))
        m = np.nanmean(np.array(paths), axis=0) * 100
        ax[k].plot(range(1, horizon + 1), m, color=col, label=f'{"1996-2014 (dev)" if mode=="dev" else "2015-2026 (holdout)"}, n={len(e)}')
    ax[k].axhline(0, color='k', lw=0.5); ax[k].set_title(title, fontsize=10); ax[k].set_xlabel('trading days'); ax[k].set_ylabel('%'); ax[k].legend(fontsize=8)
    ax[k].axvline(21 if h == 'H5' else 126, color='r', ls=':', lw=0.8)
plt.tight_layout(); plt.savefig(ROOT / 'reports' / 'figures' / 'm14_cef_events.png', dpi=130)
