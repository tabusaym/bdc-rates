import os,time,requests,json,pandas as pd
from pathlib import Path
TOKS=[open(os.path.expanduser(f'~/.config/bdc-rates/{f}')).read().strip() for f in ('tiingo_token','tiingo_token2')]
i=[0]
def get(url,params):
    for att in range(20):
        r=requests.get(url,params=params,headers={"Authorization":f"Token {TOKS[i[0]]}"},timeout=60)
        if r.status_code==429 or any(s in r.text[:300] for s in ('exceeding your API','hourly request','daily request','reached')):
            i[0]=(i[0]+1)%2; print('rotate',i[0],r.text[:100],flush=True); time.sleep(5 if att<2 else 600); continue
        return r
k=pd.read_csv('offers3.csv',parse_dates=['date','exp_final']); k=k[k.acc.isin(set(pd.read_csv('need.csv').acc))]
import glob
ok={Path(f).stem for f in glob.glob('yx/*.json') if json.load(open(f))['status']==200}
for r in k.itertuples():
    if r.acc in ok: continue
    p=Path(f'px/{r.acc}.json')
    if p.exists(): continue
    t=r.ticker_use.replace('.','-').lower()
    s=(r.date-pd.Timedelta(days=90)).date(); e=(r.exp_final+pd.Timedelta(days=45)).date()
    x=get(f'https://api.tiingo.com/tiingo/daily/{t}/prices',dict(startDate=str(s),endDate=str(e)))
    p.write_text(json.dumps(dict(status=x.status_code,ticker=t,data=x.json() if x.status_code==200 else x.text[:200])))
    time.sleep(0.3)
print('done')
