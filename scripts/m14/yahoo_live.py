import sys; sys.path.insert(0,'/home/user/bdc-rates/src')
import pandas as pd, re
from bdc.ingest.prices import pull
r=pd.read_csv('cef_tick_extract.csv')
rows=[]
for x in r.itertuples():
    ts=[t for t in str(x.tickers).split(',') if re.fullmatch(r'[A-Z]{1,4}',t)]
    if not ts: continue
    t= x.best if isinstance(x.best,str) and x.best in ts else sorted(ts,key=len)[0]
    rows.append((x.cik,t))
pd.DataFrame(rows,columns=['cik','ticker']).to_csv('live_tickers.csv',index=False); print(len(rows),flush=True)
for c,t in rows:
    for s in (t,f'X{t}X'):
        try: pull(s,start='1996-01-01',pull_date='m13')
        except Exception as e: print(s,e,flush=True)
print('done')
