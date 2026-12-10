import os,time,requests
TOKS=[open(os.path.expanduser(f'~/.config/bdc-rates/{f}')).read().strip() for f in ('tiingo_token','tiingo_token_alt')]
_i=[0]; _last=[0.0]
def get(url,params=None,gap=0.6):
    params=dict(params or {})
    for att in range(400):
        w=gap-(time.time()-_last[0])
        if w>0: time.sleep(w)
        _last[0]=time.time()
        try:
            r=requests.get(url,params=params,headers={"Authorization":f"Token {TOKS[_i[0]]}"},timeout=60)
        except Exception as e:
            time.sleep(3); continue
        if r.status_code==429 or 'exceeding your API' in r.text[:300] or 'hourly request' in r.text[:300] or 'daily request' in r.text[:300]:
            _i[0]=(_i[0]+1)%len(TOKS); print('rotate token ->',_i[0], r.text[:120],flush=True); time.sleep(3700 if att%2 else 1); continue
        return r
    raise RuntimeError('tiingo failed '+url)
