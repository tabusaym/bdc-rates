import sys,json,urllib.parse; sys.path.insert(0,'/home/user/bdc-rates/src')
from pathlib import Path
import pandas as pd
from bdc.utils.http import sec_get
OUT=Path('/home/user/fts'); OUT.mkdir(exist_ok=True)
Q={
 'rights': ('"subscription rights" "record date" "rights offering"', '497,424B3,424B2,497AD'),
 'liq': ('"plan of liquidation"', 'PRE 14A,DEF 14A,DEFA14A'),
 'openend': ('"open-end"  "conversion" "closed-end"', 'PRE 14A,DEF 14A'),
 'reorg': ('"agreement and plan of reorganization" "closed-end"', 'N-14,N-14 8C,PRE 14A,DEF 14A'),
}
u=set(pd.read_csv('/home/user/cef_universe_raw.csv').cik)
rows=[]
for k,(q,forms) in Q.items():
    for y in range(2001,2027):
        fr=0
        while True:
            p=OUT/f'{k}_{y}_{fr}.json'
            if not p.exists():
                url='https://efts.sec.gov/LATEST/search-index?'+urllib.parse.urlencode(dict(q=q,forms=forms,dateRange='custom',startdt=f'{y}-01-01',enddt=f'{y}-12-31',**({'from':fr} if fr else {})))
                p.write_text(sec_get(url).text)
            j=json.loads(p.read_text()); hs=j['hits']['hits']
            for h in hs:
                s=h['_source']
                for c in s.get('ciks',[]):
                    if int(c) in u: rows.append(dict(kind=k,cik=int(c),date=s['file_date'],form=s['form'],id=h['_id'],nciks=len(s.get('ciks',[]))))
            fr+=len(hs)
            if not hs or fr>=min(j['hits']['total']['value'],9900): break
        print(k,y,j['hits']['total']['value'],flush=True)
pd.DataFrame(rows).to_csv('/home/user/m13/fts_hits.csv',index=False)
