import re,pandas as pd
exec(open('parse.py').read().split('rows=[]')[0])
o=pd.read_csv('offers2c.csv')
R=re.compile(r'On (?:\w+day, )?'+DATE+r'[^.]{0,200}?(?:last|closing) (?:reported )?(?:sale|sales|closing)? ?price[^$]{0,150}?\$\s?([\d,]+(?:\.\d+)?)',re.I)
R2=re.compile(r'(?:last|closing) (?:reported )?(?:sale|sales|closing)? ?price[^$]{0,150}?(?:on|as of) (?:\w+day, )?'+DATE+r'[^$]{0,60}?\$\s?([\d,]+(?:\.\d+)?)',re.I)
R3=re.compile(r'On (?:\w+day, )?'+DATE+r'[^$]{0,250}?(?:last|closing) (?:reported )?(?:sale|sales|closing)? ?price[^$]{0,100}?(?:was|of) \$\s?([\d,]+(?:\.\d+)?)',re.I)
rows=[]
for r in o.itertuples():
    t=text(r.acc); d=dict(acc=r.acc)
    for rx in (R,R2,R3):
        m=rx.search(t)
        if m:
            g=m.groups(); d.update(stated_date=pdate(g[:3]),stated_px=num(g[3])); break
    rows.append(d)
x=pd.DataFrame(rows); x.to_csv('stated.csv',index=False); print(x.stated_px.notna().sum(),len(x))
