import re,glob,pandas as pd
keep={'SC TO-I','SC TO-I/A','SC TO-C','SC 13D','SC 13D/A','SCHEDULE 13D','SCHEDULE 13D/A','N-2','N-2/A','N-CSR','N-CSRS','N-14','N-14 8C','N-14/A','N-14 8C/A','485BPOS','497K','N-1A','N-PORT-P','NPORT-P','DEF 14A','DEFC14A','PREC14A','DEFA14A','N-8F','N-23C3A','497','424B3','N-30D','25-NSE','DFAN14A','PRE 14A','N-54A','N-6F'}
rows=[]
for f in sorted(glob.glob('/home/user/raw_idx/*.idx')+glob.glob('/home/user/raw_daily/*.idx')):
    with open(f,encoding='latin-1') as fh:
        for line in fh:
            m0=re.match(r'^(\S+(?: \S+)*?)\s{2,}',line)
            ft=m0.group(1) if m0 else ''
            if ft in keep:
                # fixed width: form(12) company(62) cik(12) date(12) file
                m=re.match(r'^(\S+(?: \S+)*?)\s{2,}(.+?)\s+(\d+)\s+(\d{4}-?\d{2}-?\d{2})\s+(\S+)\s*$',line)
                if m: rows.append((ft,m.group(2).strip(),int(m.group(3)),m.group(4),m.group(5)))
df=pd.DataFrame(rows,columns=['form','name','cik','date','file'])
df['form']=df.form.replace({'SCHEDULE 13D':'SC 13D','SCHEDULE 13D/A':'SC 13D/A'}); df=df.drop_duplicates(['form','cik','file']); df['date']=pd.to_datetime(df.date.str.replace('-',''),format='%Y%m%d')
df.to_parquet('/home/user/idx_sel.parquet'); print(df.form.value_counts())
