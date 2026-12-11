"""M16 engine: odd-lot tender offer trade. Protocol: reports/m16_oddlot_tender_preregistration.md"""
import json,sys,re,numpy as np,pandas as pd
from pathlib import Path
import statsmodels.api as sm
H=Path('/home/user/m16')
o=pd.read_csv(H/'offers2c.csv',parse_dates=['date','exp_final','exp2','last_date','fb'])
keep=set(pd.read_csv(H/'offers3.csv').acc)
o=o[o.acc.isin(keep)].copy().merge(pd.read_csv(H/'stated.csv',parse_dates=['stated_date']),on='acc',how='left')
ad=json.load(open(H/'acc_dates.json'))
def prices(acc):
    f=H/'yx'/f'{acc}.json'
    if f.exists():
        j=json.load(open(f))
        if j['status']==200 and j['data']['chart']['result']:
            r=j['data']['chart']['result'][0]; q=r['indicators']['quote'][0]
            if 'timestamp' in r:
                d=pd.DataFrame(dict(date=pd.to_datetime(r['timestamp'],unit='s').normalize(),close=q['close'],volume=q['volume'])).dropna()
                sp=json.load(open(H/'ysplit'/f'{acc}.json')) if (H/'ysplit'/f'{acc}.json').exists() else {}
                mult=np.ones(len(d))
                for s in sp.values():
                    sd=pd.to_datetime(s['date'],unit='s').normalize()
                    mult*=np.where(d.date<sd,s['numerator']/s['denominator'],1.0)
                d['dv']=d.close*d.volume; d['close']=d.close*mult
                return d.set_index('date'),'yahoo'
    f=H/'px'/f'{acc}.json'
    if f.exists():
        j=json.load(open(f))
        if j['status']==200 and j['data']:
            d=pd.DataFrame(j['data']); d['date']=pd.to_datetime(d.date).dt.tz_localize(None).dt.normalize()
            d['dv']=d.adjClose*d.adjVolume
            return d.set_index('date')[['close','volume','dv']],'tiingo'
    return None,None
rows=[];drop={}
def dropit(k): drop[k]=drop.get(k,0)+1
for r in o.itertuples():
    term=r.terminated==True
    fbok=pd.notna(r.fb) and r.date<=r.fb<=r.date+pd.Timedelta(days=120)
    exp=r.exp2 if pd.notna(r.exp2) else (r.fb if fbok else (r.exp_final if term else pd.NaT))
    exp_src='stated' if pd.notna(r.exp2) else 'schedule'
    if pd.isna(exp): dropit('no stated expiration'); continue
    seq=[(r.date,r.kind,r.low,r.high)]+[(pd.Timestamp(ad.get(a,'2100-01-01')),k,l,h) for a,k,l,h in json.loads(r.seq)]
    # resolve P*
    ps=None
    if not term:
        for c in (r.pstar2,r.pstar):
            if pd.isna(c): continue
            if r.kind=='dutch' and any(k=='dutch' and l-1e-6<=c<=h+1e-6 for _,k,l,h in seq): ps=c;break
            if r.kind=='fixed' and any(abs(c-l)<1e-6 for _,k,l,h in seq): ps=c;break
        if ps is None: dropit('final price not resolved'); continue
    px,src=prices(r.acc)
    if px is None or len(px)<30: dropit('no price series'); continue
    idx=px.index
    if pd.notna(r.stated_px) and r.date-pd.Timedelta(days=45)<=r.stated_date<=r.date+pd.Timedelta(days=5):
        j=idx.searchsorted(r.stated_date,side='right')-1
        if j<0 or abs(px.close.iloc[j]/r.stated_px-1)>0.05: dropit('series disagrees with price stated in offer (>5%)'); continue
    pos=idx.searchsorted(exp,side='right')-1   # last trading day <= exp
    if pos<23 or idx[pos]<exp-pd.Timedelta(days=5): dropit('prices do not cover expiration'); continue
    out={}
    for lag in (1,3,5):
        e=idx[pos-lag]
        st=[s for s in seq if s[0]<e and s[1]==r.kind]
        g=st[-1][2] if st else r.low
        c=px.close.iloc[pos-lag]
        adv=px.dv.iloc[max(0,pos-lag-19):pos-lag+1].median()
        hs=0.0025 if adv>=1e6 else 0.01
        ask=c*(1+hs)
        if term:
            la=r.last_date if pd.notna(r.last_date) else exp
            j=idx.searchsorted(la,side='right')
            if j>=len(idx): dropit('no price after termination'); out=None; break
            pay=px.close.iloc[j]; held=j-(pos-lag)
        else:
            pay=ps; held=lag+5
        out[lag]=dict(entry=e,close=c,guar=g,ask=ask,hs=hs,adv=adv,payoff=pay,held=held)
    if out is None: continue
    m=out[3]
    if r.kind=='fixed' and not term and ps<m['guar']-1e-6: dropit('fixed: final price below stated price (misparsed)'); continue
    if abs(m['close']/m['guar']-1)>0.40: dropit('price vs offer mismatch >40% (ticker check)'); continue
    for lag,m in out.items():
        rows.append(dict(acc=r.acc,exp_src=exp_src,name=r.names,kind=r.kind,exp=exp,lag=lag,terminated=term,pstar=ps,high=r.high,src=src,
                         fund=bool(re.search(r'FUND|TRUST INC|INCOME|CAPITAL CORP',r.names.upper())),**m))
t=pd.DataFrame(rows)
t['buy']=t.close<t.guar
t['ret0']=t.payoff/t.ask-1
t['ret25']=(99*t.payoff-99*t.ask-25)/(99*t.ask)
t['usd0']=99*(t.payoff-t.ask); t['usd25']=t.usd0-25
t['sample']=np.where(t.exp<'2014-01-01','dev',np.where(t.exp<='2026-11-30','holdout','after'))
t.to_csv(H/'trades.csv',index=False)
print('dropped:',drop); print('priced offers',t.acc.nunique()); print(t[t.lag==3].groupby(['sample','kind']).agg(n=('acc','size'),buy=('buy','sum')))
