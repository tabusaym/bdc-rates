"""M13 runner. Usage: python scripts/m13/run.py dev   |   python scripts/m13/run.py holdout"""
import sys, re
import numpy as np, pandas as pd
from statsmodels.stats.multitest import multipletests
from bdc.m13.engine import Panel, run_event, clustered_mean, calendar_time, DEV_END, HO_START, HO_END
from bdc.utils.paths import PROCESSED, ROOT

MODE = sys.argv[1]
E = PROCESSED / 'm13'
OUT = ROOT / 'reports' / 'm13'; OUT.mkdir(exist_ok=True, parents=True)
P = Panel(pd.read_parquet(E / 'cef_panel.parquet'))
rd = lambda f, *c: pd.read_csv(E / f, parse_dates=list(c))

def specs():
    a = rd('ev_13d.csv', 'date')
    for r in a.itertuples():
        i = P.idx_after(r.date); yield 'H1', r.cik, r.date, i, i + 126, +1, dict(known=r.known, first=r.first_in_year)
    for r in rd('ev_proxy.csv', 'date').itertuples():
        i = P.idx_after(r.date); yield 'H2', r.cik, r.date, i, i + 126, +1, {}
    for r in rd('ev_tender.csv', 'ann', 'start', 'last').itertuples():
        i = P.idx_after(r.ann); j = P.idx_after(r.last)
        yield 'H3', r.cik, r.ann, i, min(j, i + 60), +1, dict(periodic=r.periodic)
        yield 'H4', r.cik, r.last, j, j + 63, -1, dict(periodic=r.periodic)
    for r in rd('ev_rights.csv', 'date', 'record').itertuples():
        if r.real is True or str(r.real) == 'True':
            i = P.idx_after(r.date); yield 'H5_orig_biased', r.cik, r.date, i, i + 21, -1, {}
            if pd.notna(r.record):
                i = max(P.idx_after(r.date), P.idx_after(r.record)); yield 'H5', r.cik, r.date, i, i + 21, -1, {}
    for r in rd('ev_liq.csv', 'date').itertuples():
        i = P.idx_after(r.date); yield 'H6', r.cik, r.date, i, i + 252, +1, {}
    for r in rd('ev_reorg.csv', 'date').itertuples():
        i = P.idx_after(r.date); yield 'X_REORG', r.cik, r.date, i, i + 252, +1, {}

rows, status = [], []
for h, cik, d, i, j, sign, extra in specs():
    if MODE == 'dev' and d > DEV_END: continue
    if MODE == 'holdout' and not (HO_START <= d <= HO_END): continue
    if i >= len(P.cal):
        status.append((h, 'no_window')); continue
    full_needed = h in ('H1', 'H2', 'H4', 'H5', 'H5_orig_biased', 'X_REORG')
    if full_needed and j > len(P.cal) - 1:
        status.append((h, 'incomplete')); continue
    r = run_event(P, cik, d, i, j, sign)
    status.append((h, r['status']))
    if r['status'] == 'ok':
        rows.append(dict(h=h, cik=cik, date=d, sign=sign, **extra, **r))
res = pd.DataFrame(rows)
st = pd.DataFrame(status, columns=['h', 'status']).value_counts().unstack(fill_value=0)
res['q'] = res.date.dt.to_period('Q')
start, end = (pd.Timestamp('1996-01-01'), DEV_END + pd.Timedelta(days=400)) if MODE == 'dev' else (HO_START, P.cal[-1])
out = []
def summarize(name, g):
    m, se, t, n = clustered_mean(g.signed, g.q)
    mn = g.net.mean(); mn2 = g.net2x.mean()
    ct = calendar_time(P, g, start, end); ct2 = calendar_time(P, g, start, end, 2.0)
    dd = (g.disc_exit - g.disc_entry).dropna()
    return dict(test=name, n=n, funds=g.cik.nunique(), mean_bhar_signed=m, t=t, hit=(g.signed > 0).mean(),
                median_signed=g.signed.median(), mean_net=mn, mean_net_2x=mn2, avg_days=g.days.mean(),
                ct_ann_net=ct['ann'], ct_t=ct['t'], ct_ann_net_2x=ct2['ann'], active=ct['active'],
                disc_change=dd.mean() if len(dd) else np.nan, n_disc=len(dd), median_adv=g.adv.median())
for h, g in res.groupby('h'):
    out.append(summarize(h, g))
s = res[res.h == 'H1']
out.append(summarize('H1_known', s[s.known == True]))
out.append(summarize('H1_first', s[s['first'] == True]))
s = res[res.h == 'H3']
out.append(summarize('H3_first', s[s.periodic != True])); out.append(summarize('H3_repeat', s[s.periodic == True]))
T = pd.DataFrame(out)
from scipy import stats
prim = T.test.isin(['H1', 'H2', 'H3', 'H4', 'H5', 'H6'])
if MODE == 'dev':
    T['p'] = 2 * stats.norm.sf(T.t.abs())
    T.loc[prim, 'p_holm'] = multipletests(T.loc[prim, 'p'], method='holm')[1]
else:
    T['p_one_sided'] = stats.norm.sf(T.t)
pd.set_option('display.width', 250)
print(st.to_string()); print(T.round(4).to_string())
T.to_csv(OUT / f'{MODE}_results.csv', index=False)
res.drop(columns=['daily']).to_csv(OUT / f'{MODE}_events.csv', index=False)
st.to_csv(OUT / f'{MODE}_event_status.csv')
