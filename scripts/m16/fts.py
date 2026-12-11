import sys,json,urllib.parse; sys.path.insert(0,'/home/user/bdc-rates/src')
from pathlib import Path
import pandas as pd
from bdc.utils.http import sec_get
OUT=Path('/home/user/m16/fts')
rows=[]
for forms in ('SC TO-I','SC TO-I/A'):
  for y in range(2001,2027):
    fr=0
    while True:
        p=OUT/f'{forms.replace("/","_").replace(" ","")}_{y}_{fr}.json'
        if not p.exists():
            url='https://efts.sec.gov/LATEST/search-index?'+urllib.parse.urlencode(dict(q='"odd lots"',forms=forms,dateRange='custom',startdt=f'{y}-01-01',enddt=f'{y}-12-31',**({'from':fr} if fr else {})))
            p.write_text(sec_get(url).text)
        j=json.loads(p.read_text()); hs=j['hits']['hits']
        for h in hs:
            s=h['_source']
            rows.append(dict(form=s['form'],date=s['file_date'],ciks=';'.join(s.get('ciks',[])),names=';'.join(s.get('display_names',[])),id=h['_id'],root=s.get('root_forms')))
        fr+=len(hs)
        if not hs or fr>=min(j['hits']['total']['value'],9900): break
    print(forms,y,j['hits']['total']['value'],flush=True)
pd.DataFrame(rows).to_csv('/home/user/m16/fts_hits.csv',index=False)
