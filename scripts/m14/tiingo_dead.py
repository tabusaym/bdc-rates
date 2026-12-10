import tg,json,pandas as pd,time
from pathlib import Path
D=Path('/home/user/tprices'); D.mkdir(exist_ok=True)
r=pd.read_csv('cef_tick_extract.csv'); live=pd.read_csv('live_tickers.csv')
df=pd.read_parquet('idx_sel.parquet'); life=df.groupby('cik').date.agg(['min','max'])
ev=set()
for f in ['ev_13d','ev_proxy','ev_tender']: ev|=set(pd.read_csv(f'm13/{f}.csv').cik)
dead=r[~r.cik.isin(live.cik)&(r.cands.fillna('')!='')].copy()
dead['pri']=~dead.cik.isin(ev); dead=dead.sort_values('pri')
res=Path('/home/user/tiingo_dead_map.csv')
done=set(pd.read_csv(res).cik) if res.exists() else set()
for x in dead.itertuples():
    if x.cik in done: continue
    lo,hi=life.loc[x.cik]
    got=None
    for c in [c.split(':')[0] for c in x.cands.split(';')][:3]:
        p=D/f'{c}.json'
        if not p.exists():
            rr=tg.get(f'https://api.tiingo.com/tiingo/daily/{c}/prices',{'startDate':'1995-01-01'})
            p.write_text(rr.text)
        try: j=json.loads(p.read_text())
        except: continue
        if not isinstance(j,list) or not j: continue
        s=pd.to_datetime(j[0]['date'][:10]); e=pd.to_datetime(j[-1]['date'][:10])
        ok= (abs((e-hi).days)<=400) and (s<hi-pd.Timedelta(days=365))
        if ok: got=(c,s.date(),e.date()); break
    with open(res,'a') as fh:
        if res.stat().st_size==0 if res.exists() else True: fh.write('cik,ticker,pstart,pend,last_filing\n')
        fh.write(f"{x.cik},{got[0] if got else ''},{got[1] if got else ''},{got[2] if got else ''},{hi.date()}\n")
    print(x.cik,x.name[:40],got,flush=True)
