import sys,json; sys.path.insert(0,'/home/user/bdc-rates/src')
from pathlib import Path
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
from bdc.utils.http import sec_get, cached_download
o=pd.read_csv('offers0.csv',parse_dates=['date'])
def sub(cik):
    p=Path(f'subs/{cik}.json')
    try:
        cached_download(f'https://data.sec.gov/submissions/CIK{cik:010d}.json',p)
        j=json.loads(p.read_text())
        for f in j['filings'].get('files',[]):
            cached_download('https://data.sec.gov/submissions/'+f['name'],Path('subs')/f['name'])
    except Exception as e: print('sub',cik,e)
def doc(cik,acc):
    try: cached_download(f'https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace("-","")}/{acc}.txt',Path(f'docs/{acc}.txt'))
    except Exception as e: print('doc',acc,e)
with ThreadPoolExecutor(4) as ex:
    list(ex.map(sub,o.cik.unique()))
print('subs done',flush=True)
# amendments per offer
rows=[]
for r in o.itertuples():
    fs=[]
    for p in [Path(f'subs/{r.cik}.json')]+sorted(Path('subs').glob(f'CIK{r.cik:010d}-submissions-*.json')):
        if not p.exists(): continue
        j=json.loads(p.read_text()); f=j['filings']['recent'] if 'filings' in j else j
        fs.append(pd.DataFrame({k:f[k] for k in ('accessionNumber','filingDate','form')}))
    if not fs: continue
    f=pd.concat(fs); f['filingDate']=pd.to_datetime(f.filingDate)
    nxt=f[(f.form=='SC TO-I')&(f.filingDate>r.date+pd.Timedelta(days=90))].filingDate.min()
    am=f[(f.form=='SC TO-I/A')&(f.filingDate>=r.date)&(f.filingDate<=r.date+pd.Timedelta(days=200))]
    if pd.notna(nxt): am=am[am.filingDate<nxt]
    am=am.sort_values('filingDate')
    rows.append(dict(cik=r.cik,acc=r.acc,date=r.date,names=r.names,n_amend=len(am),
        last_acc=am.accessionNumber.iloc[-1] if len(am) else None,last_date=am.filingDate.iloc[-1] if len(am) else None,
        amends=';'.join(am.accessionNumber)))
a=pd.DataFrame(rows); a.to_csv('offers1.csv',index=False); print(len(a),flush=True)
jobs=[(r.cik,r.acc) for r in a.itertuples()]
for r in a.itertuples():
    if isinstance(r.amends,str):
        jobs+=[(r.cik,x) for x in r.amends.split(';')]
print(len(jobs),flush=True)
with ThreadPoolExecutor(4) as ex: list(ex.map(lambda j:doc(*j),jobs))
print('docs done')
