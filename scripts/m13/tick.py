import sys,re,json,collections; sys.path.insert(0,'/home/user/bdc-rates/src')
from pathlib import Path
import pandas as pd
from bdc.utils.http import cached_download
from concurrent.futures import ThreadPoolExecutor
df=pd.read_parquet('idx_sel.parquet')
F=lambda fs:set(df[df.form.isin(fs)].cik)
n2=F(['N-2','N-2/A']); oe=F(['485BPOS','497K','N-1A']); bdc=F(['N-54A']); ncsr=F(['N-CSR','N-CSRS','N-30D']); intv=F(['N-23C3A']); nse=F(['25-NSE'])
cef=((n2&ncsr)|(ncsr&nse))-oe-bdc-intv
for c in cef:
    cached_download(f"https://data.sec.gov/submissions/CIK{c:010d}.json", Path(f"/home/user/subs/{c}.json"))
u=[]
for c in cef:
    j=json.load(open(f'/home/user/subs/{c}.json'))
    fn=set(j['filings']['recent'].get('fileNumber',[]))
    u.append(dict(cik=c,name=j['name'],tickers=','.join(j.get('tickers',[])),f001=any(str(s).startswith('001-') for s in fn),nse=c in nse,former=';'.join(x['name'] for x in j.get('formerNames',[]))))
u=pd.DataFrame(u); u=u[u.f001|u.nse|(u.tickers!='')]
u.to_csv('cef_universe_raw.csv',index=False); print(len(u))
# docs for text extraction
pri={'SC TO-I':0,'SC TO-C':0,'25-NSE':1,'N-CSRS':2,'N-CSR':2,'DEFC14A':3,'N-30D':2}
d=df[df.cik.isin(u.cik)&df.form.isin(pri)].copy(); d['p']=d.form.map(pri)
d=d.sort_values(['cik','p','date'],ascending=[True,True,False]).groupby(['cik','p']).head(1).groupby('cik').head(3)
print(len(d))
def g(f):
    try: cached_download("https://www.sec.gov/Archives/"+f, Path('/home/user/docs/'+f.split('/')[-1]))
    except Exception as e: print(f,e)
list(ThreadPoolExecutor(6).map(g,d.file))
d.to_csv('tick_docs.csv',index=False)
