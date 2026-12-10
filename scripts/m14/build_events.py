import pandas as pd,re
df=pd.read_parquet('/home/user/idx_sel.parquet'); u=pd.read_csv('/home/user/cef_universe_raw.csv')
x=pd.read_csv('/home/user/a13d.csv',parse_dates=['date'])
BANK=r'BANK|WELLS FARGO|JPMORGAN|J\.P\. MORGAN|TORONTO DOMINION|CITIGROUP|MORGAN STANLEY|BARCLAYS|ROYAL BANK|RBC |BARINGS|BRIGADE|EAGLE POINT|NUVEEN|BLACKROCK|INSURANCE|LIFE '
x['bank']=x.filed_by.str.upper().str.contains(BANK)
a=x[(x.cls!='pref')&~x.bank].sort_values('date').copy()
a['fk']=a.filed_by.str.upper().str.replace(r'[^A-Z ]','',regex=True).str.split().str[:2].str.join(' ')
a['prev']=a.groupby(['cik','fk']).date.shift()
a=a[a.prev.isna()|((a.date-a.prev).dt.days>365)]
# first activist 13D on the fund in 365d (any filer) -> event
a['prevany']=a.groupby('cik').date.shift()
a['first_in_year']=a.prevany.isna()|((a.date-a.prevany).dt.days>365)
KNOWN=r'SABA|KARPUS|BULLDOG|CITY OF LONDON|WESTERN INVESTMENT|LAZARD|LAXEY|DEEP DISCOUNT|OPPORTUNITY PARTNERS|GOLDSTEIN|ANCORA|RIVERNORTH|SIT INVESTMENT|GAMCO|VALUE CATALYST|SOWOOD|HOREJSI|ELLIOTT|MILLER VALUE|1607 CAPITAL|ALMITAS|BOAZ|WEINSTEIN|DOLIVER|SPECIAL OPPORTUNITIES|ARTISAN|PARADIGM'
a['known']=a.filed_by.str.upper().str.contains(KNOWN)
A=a[['cik','subject','date','filed_by','known','first_in_year','file']].assign(etype='13D')
# proxy contests: dissident PREC14A/DEFC14A, first per fund per 365d
p=df[df.form.isin(['PREC14A','DEFC14A'])&df.cik.isin(u.cik)].merge(pd.read_csv('/home/user/hdr_parsed.csv'),on='file')
p=p[(p.cik==p.subject_cik)]
p=p[p.apply(lambda r: str(r.filed_by)[:10].lower()!=str(r.subject)[:10].lower(),axis=1)].sort_values('date')
p['prev']=p.groupby('cik').date.shift(); p=p[p.prev.isna()|((p.date-p.prev).dt.days>365)]
P=p[['cik','subject','date','filed_by','file']].assign(etype='PROXY')
# tender offers
t=df[df.form.isin(['SC TO-I','SC TO-I/A','SC TO-C'])&df.cik.isin(u.cik)].sort_values('date')
off=[]
for c,g in t.groupby('cik'):
    cur=None
    for r in g.itertuples():
        if r.form in('SC TO-I','SC TO-C') and (cur is None or (r.date-cur['last']).days>60):
            if cur: off.append(cur)
            cur=dict(cik=c,ann=r.date,start=r.date if r.form=='SC TO-I' else pd.NaT,last=r.date,n=1,file=r.file)
        elif cur is not None:
            cur['last']=r.date; cur['n']+=1
            if r.form=='SC TO-I' and pd.isna(cur['start']): cur['start']=r.date
    if cur: off.append(cur)
T=pd.DataFrame(off).merge(u[['cik','name']],on='cik'); T=T[T.start.notna()]
T['prev']=T.groupby('cik').ann.shift(); T['days_since_prev']=(T.ann-T.prev).dt.days
T['periodic']=T.days_since_prev.between(120,400)  # repeat program: previous offer 4-13 months earlier
A.to_csv('/home/user/m13/ev_13d.csv',index=False); P.to_csv('/home/user/m13/ev_proxy.csv',index=False); T.to_csv('/home/user/m13/ev_tender.csv',index=False)
for n,e,dc in (('13D',A,'date'),('PROXY',P,'date'),('TENDER',T,'ann')):
    print(n,len(e),e.cik.nunique(), e[dc].dt.year.value_counts().sort_index().to_dict())
print('13D known',A.known.sum(),'first_in_year',A.first_in_year.sum(),'tender periodic',T.periodic.sum())
# rights offerings and liquidation / reorganization proposals from EDGAR full-text search (2001+)
h=pd.read_csv('/home/user/m13/fts_hits.csv',parse_dates=['date']).sort_values('date')
def cluster(k,gap):
    g=h[h.kind==k].drop_duplicates(['cik','date']).copy()
    g['prev']=g.groupby('cik').date.shift()
    return g[g.prev.isna()|((g.date-g.prev).dt.days>gap)][['cik','date','form','id']]
R=cluster('rights',180).merge(u[['cik','name']],on='cik')
L=cluster('liq',365).merge(u[['cik','name']],on='cik')
M=h[(h.kind=='reorg')&h.form.isin(['PRE 14A','DEF 14A'])]
M=M.drop_duplicates(['cik','date']).sort_values('date'); M['prev']=M.groupby('cik').date.shift()
M=M[M.prev.isna()|((M.date-M.prev).dt.days>365)][['cik','date','form','id']].merge(u[['cik','name']],on='cik')
R.to_csv('/home/user/m13/ev_rights.csv',index=False); L.to_csv('/home/user/m13/ev_liq.csv',index=False); M.to_csv('/home/user/m13/ev_reorg.csv',index=False)
for n,e in (('RIGHTS',R),('LIQ',L),('REORG',M)):
    print(n,len(e),e.cik.nunique(), e.date.dt.year.value_counts().sort_index().to_dict())
