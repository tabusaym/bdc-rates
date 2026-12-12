"""M17: daily USD prices from DefiLlama coins API (coins.llama.fi/chart) for every token with an insider cliff >= 0.1%
in 2019-2026, plus BTC and ETH. Writes data/raw/m17/prices.csv.gz (gecko_id, day, price)."""
import time, json, requests, pandas as pd, datetime as dt
ev = pd.read_csv('reports/m17/events_all.csv', parse_dates=['day'])
ids = sorted(set(ev[(ev['size'] >= .001) & ev.day.between('2019-06-01', '2026-12-31')].gecko_id.dropna()) | {'bitcoin', 'ethereum'})
print(len(ids), 'ids')
out = []
START = int(dt.datetime(2019, 1, 1).timestamp())
def pull(i, start, span):
    for k in range(4):
        try:
            r = requests.get(f'https://coins.llama.fi/chart/coingecko:{i}', params=dict(start=start, span=span, period='1d', searchWidth='12h'), timeout=60)
            if r.status_code == 200: return r.json()['coins'].get(f'coingecko:{i}', {}).get('prices', [])
        except Exception as ex: pass
        time.sleep(2 * (k + 1))
    return None
def one(i):
    res, s = [], START
    while s < time.time():
        ps = pull(i, s, 500)
        if ps is None: print('fail', i, s, flush=True); break
        res += [(i, p['timestamp'], p['price']) for p in ps]
        s += 500 * 86400
    return res
from concurrent.futures import ThreadPoolExecutor
with ThreadPoolExecutor(4) as ex:
    for res in ex.map(one, ids): out += res
df = pd.DataFrame(out, columns=['gecko_id', 'ts', 'price'])
df['day'] = pd.to_datetime((df.ts + 43200) // 86400 * 86400, unit='s')   # snapshots straddle midnight: round to nearest UTC day
df = df.sort_values('ts').drop_duplicates(['gecko_id', 'day'], keep='last')[['gecko_id', 'day', 'ts', 'price']]
df.to_csv('data/raw/m17/prices.csv.gz', index=False)
print(df.gecko_id.nunique(), 'priced ids,', len(df), 'rows')
