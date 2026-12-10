import re,collections,pandas as pd,html
d=pd.read_csv('tick_docs.csv'); u=pd.read_csv('cef_universe_raw.csv')
pats=[r'\b(?:NYSE|New York Stock Exchange|AMEX|NYSE\s*(?:MKT|Amex|American|Alternext(?: US)?)|American Stock Exchange|NASDAQ|Nasdaq)(?:\s*(?:symbol|ticker))?\s*[:\-]\s*["“]?([A-Z]{2,5})\b',
      r'(?:[Ss]ymbol|[Tt]icker(?: [Ss]ymbol)?)\s*(?:is|:)?\s*[:\-]?\s*["“(]?([A-Z]{2,5})\b',
      r'\(\s*(?:NYSE|AMEX|NASDAQ|NYSE MKT|NYSE American)\s*[:\-]\s*([A-Z]{2,5})\s*\)']
bad={'THE','FUND','NAV','INC','LLC','USD','SEC','NYSE','AMEX','CUSIP','LP','FOR','AND','NET','CEF','SHARE','THIS','ETF','USA','ISIN','RULE','DATE'}
res=[]
for c,g in d.groupby('cik'):
    cnt=collections.Counter(); 
    for f in g.file:
        p='/home/user/docs/'+f.split('/')[-1]
        try: t=open(p,encoding='latin-1').read()[:3_000_000]
        except: continue
        t=html.unescape(re.sub(r'<[^>]+>',' ',t)); t=re.sub(r'\s+',' ',t)
        for k,pt in enumerate(pats):
            for m in re.findall(pt,t): 
                if m not in bad: cnt[m]+= 3 if k!=1 else 1
    res.append(dict(cik=c,cands=';'.join(f'{k}:{v}' for k,v in cnt.most_common(4)),best=cnt.most_common(1)[0][0] if cnt else ''))
r=u.merge(pd.DataFrame(res),on='cik',how='left')
r.to_csv('cef_tick_extract.csv',index=False)
live=r[r.tickers.fillna('')!='']
print('live',len(live),'agree w/ best', (live.apply(lambda x: str(x.best) in str(x.tickers).split(','),axis=1)).mean())
dead=r[r.tickers.fillna('')=='']; print('dead',len(dead),'with best',(dead.best.fillna('')!='').sum())
print(dead.sample(15,random_state=0)[['name','cands']].to_string())
