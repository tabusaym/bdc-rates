import json,time,requests,pandas as pd
from pathlib import Path
k=pd.read_csv('offers3.csv',parse_dates=['date','exp_final'])
S=requests.Session(); S.headers['User-Agent']='Mozilla/5.0'
for r in k.itertuples():
    p=Path(f'yx/{r.acc}.json')
    if p.exists(): continue
    t=r.ticker_use.replace('.','-')
    s=int((r.date-pd.Timedelta(days=90)).timestamp()); e=int((r.exp_final+pd.Timedelta(days=45)).timestamp())
    try:
        x=S.get(f'https://query2.finance.yahoo.com/v8/finance/chart/{t}',params=dict(period1=s,period2=e,interval='1d',events='div,split'),timeout=30)
        p.write_text(json.dumps(dict(status=x.status_code,ticker=t,data=x.json())))
    except Exception as ex: print(t,ex)
    time.sleep(0.4)
print('done')
