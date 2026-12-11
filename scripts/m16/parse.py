import re,html,pandas as pd,numpy as np
from pathlib import Path
a=pd.read_csv('offers1.csv',parse_dates=['date','last_date'])
MON='(January|February|March|April|May|June|July|August|September|October|November|December)'
DATE=MON+r'\s+(\d{1,2}),?\s+(\d{4})'
def text(acc):
    p=Path(f'docs/{acc}.txt')
    if not p.exists(): return ''
    t=p.read_text(errors='ignore')
    # drop binary/graphics sections
    t=re.sub(r'<DOCUMENT>\s*<TYPE>(GRAPHIC|ZIP|EXCEL|PDF|JSON|XML)[\s\S]*?</DOCUMENT>',' ',t)
    t=re.sub(r'<[^>]+>',' ',t); t=html.unescape(t); t=t.replace('\xa0',' ')
    return re.sub(r'\s+',' ',t)
def num(s): return float(s.replace(',',''))
def pdate(m): return pd.to_datetime(f'{m[0]} {m[1]} {m[2]}',errors='coerce')
P=r'\$\s?([\d,]*\d\.\d{2,4}|\d[\d,]*)'
DUTCH=[rf'not (?:less|lower) than {P}(?: per (?:share|unit|ADS))?,? (?:n?or|and not|and) (?:greater|more) than {P}',
       rf'not (?:greater|more) than {P}(?: per (?:share|unit|ADS))?,? (?:n?or|and not) (?:less|lower) than {P}',
       rf'price range of {P} to {P}', rf'range of (?:prices )?(?:between )?{P} (?:to|and) {P}',
       rf'(?:between|from) {P} (?:and|to) {P} per (?:share|unit|ADS)']
FIXED=[rf'(?<!minimum tender offer )(?<!maximum tender offer )at a (?:cash )?(?:purchase )?price of {P},? (?:net )?per', rf'(?:purchase|offer) price of {P} per', rf'for {P} per (?:share|unit|ADS),? net to the seller']
def parse_offer(t):
    out={}
    for i,pat in enumerate(DUTCH):
        m=re.search(pat,t,re.I)
        if m:
            x,y=num(m.group(1)),num(m.group(2)); out.update(kind='dutch',low=min(x,y),high=max(x,y)); break
    if 'kind' not in out and re.search(r'dutch auction|not (?:greater|more) than \$[\d.]+ (?:per [A-Za-z ]+)?(?:nor|or)',t,re.I):
        out['kind']='dutch_unparsed'
    if 'kind' not in out:
        ms=[num(m) for pat in FIXED for m in re.findall(pat,t[:200000],re.I)]
        if ms:
            v=pd.Series(ms).mode().iloc[0]; out.update(kind='fixed',low=v,high=v)
    if re.search(r'net asset value per (?:share|unit)',t[:20000],re.I) and re.search(r'\d{2}(?:\.\d)?% of (?:the )?(?:Fund.s )?net asset value',t[:60000],re.I):
        out['nav_based']=True
    m=re.search(r'expire[sd]? at[^.]{0,120}?'+DATE,t,re.I)
    if m: out['exp_sched']=pdate(m.groups()[-3:])
    m=re.search(r'(?:under|using) the (?:trading |ticker )?symbols? [“"\'‘]{0,2}\s?([A-Z][A-Z.\-]{0,6})',t)
    if m: out['ticker']=m.group(1).strip('.')
    head=t[:6000]
    out['pref']=bool(re.search(r'preferred',head,re.I)) and not re.search(r'common (?:stock|shares)|ordinary shares|American Depositary',head,re.I)
    return out
FINAL=[rf'(?:at or below|at) (?:the|a) (?:final )?(?:purchase |final )?price (?:per share )?of {P}', rf'price per (?:share|Share) of {P}',rf'accepted for (?:purchase|payment)[^.]{{0,250}}?(?:price|at) (?:of )?{P}',
       rf'final (?:purchase )?price (?:of|was|is) {P}', rf'(?:purchase|repurchase)[d]? [^.]{{0,120}}?shares[^.]{{0,60}}? at a (?:purchase )?price of {P}',
       rf'at a (?:final )?purchase price of {P}']
def parse_amends(ts, t0):
    out={}
    exps=[]
    for t in [t0]+ts:
        for m in re.finditer(r'(?:expire[sd]?|extended|extend)[^.]{0,160}?'+DATE,t,re.I):
            d=pdate(m.groups()[-3:]); 
            if pd.notna(d): exps.append(d)
    out['exps']=exps
    for t in reversed(ts):
        if re.search(r'(?:has|have|had) (?:terminated|withdrawn) (?:the|its) (?:tender |exchange )?offer|(?:tender )?offer (?:has been|was|is hereby) (?:terminated|withdrawn)|announced (?:the|its) (?:decision to terminate|termination of)|decided to terminate',t,re.I):
            out['terminated']=True
        for pat in FINAL:
            m=re.search(pat,t,re.I)
            if m: out['pstar']=num(m.group(1)); break
        if 'pstar' in out: break
    return out
rows=[]
for r in a.itertuples():
    t0=text(r.acc)
    d=dict(cik=r.cik,acc=r.acc,date=r.date,names=r.names,n_amend=r.n_amend,last_date=r.last_date,doclen=len(t0))
    d.update(parse_offer(t0))
    ams=r.amends.split(';') if isinstance(r.amends,str) else []
    ts=[text(x) for x in ams]
    pa=parse_amends(ts,t0)
    exps=[e for e in pa.pop('exps') if r.date<=e<=r.date+pd.Timedelta(days=200)]
    # final expiration: latest plausible date mentioned, not after last amendment + 10d
    if isinstance(r.last_date,pd.Timestamp): exps=[e for e in exps if e<=r.last_date+pd.Timedelta(days=10)]
    d['exp_final']=max(exps) if exps else d.get('exp_sched')
    # range / price as stated in each amendment, with filing date
    seq=[]
    dates=[]
    import json
    for x,t in zip(ams,ts):
        po=parse_offer(t)
        if po.get('kind') in ('dutch','fixed'): seq.append((x,po['kind'],po['low'],po['high']))
    d['seq']=json.dumps(seq)
    d.update(pa)
    rows.append(d)
o=pd.DataFrame(rows); o.to_csv('offers2.csv',index=False)
print(len(o)); print(o.kind.value_counts(dropna=False)); print('pstar',o.pstar.notna().sum(),'term',o.terminated.fillna(False).sum(),'ticker',o.ticker.notna().sum(),'nav',o.nav_based.fillna(False).sum(),'pref',o.pref.sum())

# ---- v2 outcome extraction (anchored on results language) ----
ANCH=re.compile(r'(?:final|preliminary) (?:results|count)|accepted for (?:purchase|payment)|has accepted|expired at|offer expired',re.I)
PX=re.compile(rf'(?:purchase price|price per (?:share|Share|ADS)|price) (?:of|was|is|equal to|at) {P}|{P} per (?:share|Share|ADS)',re.I)
EXP=re.compile(r'expired (?:at [^.]{0,90}?)?(?:on |, )?(?:\w+day, )?'+DATE,re.I)
def outcome(ts):
    for t in reversed(ts):
        prices=[];exps=[]
        for m in ANCH.finditer(t):
            w=t[max(0,m.start()-300):m.start()+900]
            for e in EXP.finditer(w):
                d=pdate(e.groups()[-3:]); 
                if pd.notna(d): exps.append(d)
            w2=t[m.start():m.start()+900]
            for p in PX.finditer(w2):
                v=p.group(1) or p.group(2)
                try: prices.append(num(v))
                except: pass
        if prices or exps:
            return dict(pstar2=pd.Series(prices).mode().iloc[0] if prices else np.nan,
                        exp2=pd.Series(exps).mode().iloc[0] if exps else pd.NaT)
    return {}
o=pd.read_csv('offers2.csv',parse_dates=['date','exp_final','exp_sched'])
am=pd.read_csv('offers1.csv')[['acc','amends']]
o=o.merge(am,on='acc')
res=[]
for r in o.itertuples():
    ams=r.amends.split(';') if isinstance(r.amends,str) else []
    res.append(outcome([text(x) for x in ams]))
o=pd.concat([o,pd.DataFrame(res,index=o.index)],axis=1)
o.to_csv('offers2b.csv',index=False)
print(o[['pstar','pstar2']].notna().sum(), (abs(o.pstar-o.pstar2)<1e-6).sum(), o.exp2.notna().sum(), ((o.exp2-o.exp_final).dt.days!=0).sum())
