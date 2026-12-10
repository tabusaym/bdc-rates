import tg,json,os,re,requests,difflib,pandas as pd
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
tok=open(os.path.expanduser('~/.config/bdc-rates/tiingo_token')).read().strip()
H={"Authorization":f"Token {tok}"}
MD=Path('/home/user/tmeta'); MD.mkdir(exist_ok=True)
def meta(t):
    p=MD/f'{t}.json'
    if p.exists(): return json.loads(p.read_text())
    r=tg.get(f"https://api.tiingo.com/tiingo/daily/{t}")
    if r.status_code in (200,404): j=r.json(); p.write_text(json.dumps(j)); return j
    return {}
def norm(s):
    s=s.lower(); s=re.sub(r'\b(inc|incorporated|the|fund|trust|co|company|corp|llc|lp|of|and|&|ltd)\b',' ',s); return re.sub(r'[^a-z0-9]+',' ',s).strip()
r=pd.read_csv('cef_tick_extract.csv')
cand={}
for x in r.itertuples():
    cs=[t for t in str(x.tickers).split(',') if t and t!='nan']+[c.split(':')[0] for c in str(x.cands).split(';') if c and c!='nan']
    cand[x.cik]=list(dict.fromkeys(cs))[:6]
allt=sorted({t for v in cand.values() for t in v})
print('meta calls',len(allt))
[meta(t) for t in allt]
out=[]
for x in r.itertuples():
    names=[x.name]+[n for n in str(x.former).split(';') if n and n!='nan']
    best=(0,None,None)
    for t in cand[x.cik]:
        m=meta(t)
        if not m.get('name'): continue
        s=max(difflib.SequenceMatcher(None,norm(m['name']),norm(n)).ratio() for n in names)
        if s>best[0]: best=(s,t,m)
    out.append(dict(cik=x.cik,name=x.name,live=str(x.tickers)!='nan',ticker=best[1],score=round(best[0],2),tname=best[2]['name'] if best[2] else None,start=best[2]['startDate'] if best[2] else None,end=best[2]['endDate'] if best[2] else None))
o=pd.DataFrame(out); o.to_csv('cef_match.csv',index=False)
print(o.groupby('live').score.describe())
print(o[(o.score<0.75)&(o.score>0.4)].sample(20,random_state=1)[['name','tname','score']].to_string())
