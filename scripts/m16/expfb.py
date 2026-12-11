import re,pandas as pd,json
exec(open('parse.py').read().split('rows=[]')[0])
o=pd.read_csv('offers2b.csv',parse_dates=['date','exp_sched','exp2','last_date'])
EXT=re.compile(r'(?:extend\w*|extension of)[^.]{0,200}?(?:to|until|through)[^.]{0,80}?'+DATE,re.I)
SCH=re.compile(r'(?:will |shall )?expire[s]?(?: at| on)?[^.]{0,140}?'+DATE+r'[^.]{0,40}?unless',re.I)
res=[]
for r in o.itertuples():
    t0=text(r.acc)
    m=SCH.search(t0); sched=pdate(m.groups()[-3:]) if m else r.exp_sched
    ext=[]
    ams=r.amends.split(';') if isinstance(r.amends,str) else []
    for x in ams:
        for m in EXT.finditer(text(x)):
            d=pdate(m.groups()[-3:])
            if pd.notna(d) and pd.notna(sched) and sched<=d<=r.date+pd.Timedelta(days=200): ext.append(d)
    fb=max(ext) if ext else sched
    res.append(dict(acc=r.acc,sched2=sched,fb=fb))
x=o.merge(pd.DataFrame(res),on='acc')
x.to_csv('offers2c.csv',index=False)
b=x[x.exp2.notna()]
print('fb avail',x.fb.notna().sum(),'agree with exp2', ((b.fb-b.exp2).dt.days==0).sum(),'of',b.fb.notna().sum())
print(((b.fb-b.exp2).dt.days).value_counts().head(8))
print('no exp2 but fb', (x.exp2.isna()&x.fb.notna()).sum())
