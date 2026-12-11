import sys,numpy as np,pandas as pd,statsmodels.api as sm
from scipy import stats
S=sys.argv[1]
t=pd.read_csv('/home/user/m16/trades.csv',parse_dates=['exp','entry'])
def test(x,two):
    x=x.dropna()
    if len(x)<3: return dict(n=len(x),mean=x.mean(),t=np.nan,p=np.nan)
    g=x.index.map(lambda i: t.loc[i,'exp'].strftime('%Y-%m'))
    m=sm.OLS(x.values,np.ones(len(x))).fit(cov_type='cluster',cov_kwds={'groups':pd.factorize(g)[0]})
    tt=m.tvalues[0]; df=len(set(g))-1
    p=2*stats.t.sf(abs(tt),df) if two else stats.t.sf(tt,df)
    return dict(n=len(x),mean=x.mean(),t=tt,p=p)
d=t[(t['sample']==S)&(t.lag==3)&t.buy]
yrs={'dev':13,'holdout':12.92}[S]
rows=[]
for h,k in (('H1','dutch'),('H2','fixed')):
    g=d[d.kind==k]
    r=test(g.ret0,S=='dev'); r.update(hyp=h,kind=k,mean25=g.ret25.mean(),usd0_total=g.usd0.sum(),usd25_total=g.usd25.sum(),
        usd25_per_year=g.usd25.sum()/yrs,terminated=g.terminated.sum(),median_ret=g.ret0.median(),min_ret=g.ret0.min(),days_held=g.held.mean())
    rows.append(r)
s=pd.DataFrame(rows)
if S=='dev':
    ps=s.p.values; o=np.argsort(ps); hp=np.zeros(2); run=0
    for i,j in enumerate(o): run=max(run,min(1,(2-i)*ps[j])); hp[j]=run
    s['holm_p']=hp
pd.set_option('display.width',250); print(s.to_string())
s.to_csv(f'/home/user/m16/{S}_summary.csv',index=False)
print(d[['name','kind','exp','close','guar','pstar','payoff','ret0','usd25','terminated','exp_src','src']].sort_values('exp').to_string())
