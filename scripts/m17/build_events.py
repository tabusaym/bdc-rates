"""M17: build insider-unlock events from the DefiLlama schedule (no prices).
Writes reports/m17/events_all.csv (every aggregated insider cliff with size) and data/processed/m17_cum_unlocked.parquet
(daily cumulative scheduled unlocked amount per protocol, all sections, for the market-cap proxy).
Rules: reports/m17_token_unlocks_preregistration.md (incl. Amendment 1)."""
import re, numpy as np, pandas as pd
RAW = 'data/raw/m17/'
e = pd.read_csv(RAW + 'unlock_events.csv.gz')
meta = pd.read_csv(RAW + 'protocol_meta.csv.gz')
INSIDER_RE = re.compile(r'team|investor|advisor|founder|core contributor|private sale|strategic sale|seed|kol round|backers|early contributor', re.I)

def is_insider(r):
    if r.category in ('insiders', 'privateSale'): return True
    if r.category == 'Uncategorized':   # Amendment 1
        s = str(r.section)
        return bool(INSIDER_RE.search(s)) and '(incentives)' not in s.lower()
    return False

c = e[e.type == 'cliff'].copy()
c['day'] = pd.to_datetime(c.date, utc=True).dt.tz_localize(None).dt.normalize()
c['insider'] = c.apply(is_insider, axis=1)
c['group'] = np.where(c.insider, 'insider', 'other')
ms = meta.set_index('protocol').max_supply
tot = e.groupby('protocol').amount.sum()
agg = (c.groupby(['protocol', 'gecko_id', 'group', 'day'])
         .agg(amount=('amount', 'sum'), categories=('category', lambda x: '|'.join(sorted(set(x)))),
              sections=('section', lambda x: '|'.join(sorted(set(map(str, x))))[:200]),
              first_cliff_of_section=('section_n_cliffs', 'size')).reset_index())
# first cliff of any of its sections?
firsts = c.sort_values('day').groupby(['protocol', 'section']).day.first().reset_index().assign(is_first=True)
cf = c.merge(firsts, on=['protocol', 'section', 'day'], how='left')
anyfirst = cf.groupby(['protocol', 'group', 'day']).is_first.any().rename('any_first_cliff')
agg = agg.drop(columns='first_cliff_of_section').join(anyfirst, on=['protocol', 'group', 'day'])
denom = agg.protocol.map(ms)
denom = denom.where(denom > 0, agg.protocol.map(tot))
agg['size'] = agg.amount / denom
agg = agg.sort_values(['protocol', 'group', 'day'])
agg.to_csv('reports/m17/events_all.csv', index=False)

# cumulative scheduled unlocked amount per protocol per day (cliffs + linear pro rata), for the mcap proxy
days = pd.date_range('2015-01-01', '2026-12-11', freq='D')
rows = []
lin = e[e.type == 'linear'].copy()
lin['s'] = pd.to_datetime(lin.start, utc=True).dt.tz_localize(None); lin['t'] = pd.to_datetime(lin.end, utc=True).dt.tz_localize(None)
for p in e.protocol.unique():
    daily = pd.Series(0.0, index=days)
    cc = c[c.protocol == p]
    pre = cc[cc.day < days[0]].amount.sum()
    daily = daily.add(cc[cc.day >= days[0]].groupby('day').amount.sum(), fill_value=0).reindex(days, fill_value=0)
    daily.iloc[0] += pre
    for r in lin[lin.protocol == p].itertuples():
        if pd.isna(r.s) or pd.isna(r.t) or r.t <= r.s: continue
        n = (r.t - r.s).days or 1
        rng = pd.date_range(r.s.normalize(), periods=n, freq='D')
        inside = rng[(rng >= days[0]) & (rng <= days[-1])]
        daily.loc[inside] += r.amount / n
        before = (rng < days[0]).sum(); daily.iloc[0] += r.amount / n * before
    rows.append(pd.DataFrame({'protocol': p, 'day': days, 'cum_unlocked': daily.cumsum().values}))
pd.concat(rows).to_parquet('data/processed/m17_cum_unlocked.parquet', index=False)
ins = agg[agg.group == 'insider']
print('aggregated insider cliffs:', len(ins), ' >=0.5%:', (ins['size'] >= .005).sum(), ' 2020-01..2026-10:',
      ((ins['size'] >= .005) & ins.day.between('2020-01-01', '2026-10-31')).sum())
