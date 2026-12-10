"""M13 price panel: live CEFs from Yahoo (price + NAV), dead CEFs from Tiingo.
Output: data/processed/m13/cef_panel.parquet (date, cik, ticker, ret, close, dv, adv60, discount)
"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
from bdc.clean.prices import parse_chart, parse_tiingo
from bdc.ingest.prices import YAHOO_DIR
from bdc.utils.paths import PROCESSED
W = Path('/home/user')
out = []
live = pd.read_csv(W / 'live_tickers.csv')
for r in live.itertuples():
    p = YAHOO_DIR / r.ticker / 'm13.json'
    try:
        d, _ = parse_chart(p)
    except Exception as e:
        print('yahoo fail', r.ticker, str(e)[:60]); continue
    d = d.reset_index() if 'date' not in d.columns else d
    d = d[['date', 'close', 'volume', 'ret_tr']].copy()
    try:
        n, _ = parse_chart(YAHOO_DIR / f'X{r.ticker}X' / 'm13.json')
        n = (n.reset_index() if 'date' not in n.columns else n)[['date', 'close']].rename(columns={'close': 'nav'})
        d = d.merge(n, on='date', how='left')
        disc = d.close / d.nav - 1
        d['discount'] = disc.where(disc.between(-0.6, 1.0))
    except Exception:
        d['discount'] = np.nan
    out.append(d.assign(cik=r.cik, ticker=r.ticker, src='yahoo'))
dm = pd.read_csv(W / 'tiingo_dead_map.csv') if (W / 'tiingo_dead_map.csv').exists() else pd.DataFrame(columns=['cik','ticker'])
for r in dm.dropna(subset=['ticker']).itertuples():
    prices = json.loads((W / 'tprices' / f'{r.ticker}.json').read_text())
    tmp = W / 'tprices' / f'_{r.ticker}.doc.json'
    tmp.write_text(json.dumps({'meta': {'ticker': r.ticker}, 'prices': prices}))
    d, _ = parse_tiingo(tmp)
    d = (d.reset_index() if 'date' not in d.columns else d)[['date', 'close', 'volume', 'ret_tr']]
    d = d[d.date <= pd.Timestamp(r.last_filing) + pd.Timedelta(days=400)]
    out.append(d.assign(cik=r.cik, ticker=r.ticker, src='tiingo', discount=np.nan))
p = pd.concat(out, ignore_index=True)
p['date'] = pd.to_datetime(p.date).dt.tz_localize(None).dt.normalize()
p = p.sort_values(['cik', 'date']).drop_duplicates(['cik', 'date'])
p.loc[p.ret_tr.abs() > 0.5, 'ret_tr'] = np.nan
p['dv'] = p.close * p.volume
p['adv60'] = p.groupby('cik').dv.transform(lambda s: s.rolling(60, min_periods=40).median())
p = p.rename(columns={'ret_tr': 'ret'})[['date', 'cik', 'ticker', 'src', 'ret', 'close', 'dv', 'adv60', 'discount']]
(PROCESSED / 'm13').mkdir(exist_ok=True)
p.to_parquet(PROCESSED / 'm13' / 'cef_panel.parquet', index=False)
print(p.groupby('src').cik.nunique().to_dict(), p.date.min().date(), p.date.max().date())
print(p.groupby(p.date.dt.year).cik.nunique().to_dict())
