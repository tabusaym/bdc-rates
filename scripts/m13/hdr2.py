import sys,re; sys.path.insert(0,'/home/user/bdc-rates/src')
from pathlib import Path
import pandas as pd
from bdc.utils.http import sec_get
from concurrent.futures import ThreadPoolExecutor
df=pd.read_parquet('idx_sel.parquet'); u=pd.read_csv('cef_universe_raw.csv')
d=df[df.cik.isin(u.cik)&df.form.isin(['SC 13D','DEFC14A','PREC14A'])]
def f(fl):
    acc=fl.split('/')[-1].replace('.txt','')
    p=Path(f'/home/user/hdr/{acc}.hdr')
    if p.exists(): return
    try: r=sec_get("https://www.sec.gov/Archives/"+fl); p.write_text(r.text[:20000])
    except Exception as e: print(fl,e)
list(ThreadPoolExecutor(5).map(f,d.file.unique()))
rows=[]
for fl in d.file.unique():
    acc=fl.split('/')[-1].replace('.txt',''); p=Path(f'/home/user/hdr/{acc}.hdr')
    if not p.exists(): continue
    t=re.sub(r'<[^>]+>',' ',p.read_text(errors='ignore'))
    sub=re.search(r'SUBJECT COMPANY:.*?CENTRAL INDEX KEY:\s*(\d+)',t,re.S)
    subn=re.search(r'SUBJECT COMPANY:.*?COMPANY CONFORMED NAME:\s*([^\n]+)',t,re.S)
    fb=re.findall(r'FILED BY:.*?COMPANY CONFORMED NAME:\s*([^\n]+)',t,re.S)
    rows.append(dict(file=fl,subject_cik=int(sub.group(1)) if sub else None,subject=subn.group(1).strip() if subn else None,filed_by=fb[0].strip() if fb else None))
h=pd.DataFrame(rows); h.to_csv('hdr_parsed.csv',index=False); print(len(h), h.subject_cik.isna().sum())
