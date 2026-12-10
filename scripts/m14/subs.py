import sys,json; sys.path.insert(0,'/home/user/bdc-rates/src')
from pathlib import Path
import pandas as pd
from bdc.utils.http import cached_download
from concurrent.futures import ThreadPoolExecutor
ciks=pd.read_csv('cef_ciks.csv').iloc[:,0].tolist()
def f(c):
    try: cached_download(f"https://data.sec.gov/submissions/CIK{c:010d}.json", Path(f"/home/user/subs/{c}.json"))
    except Exception as e: print(c,e)
list(ThreadPoolExecutor(6).map(f,ciks))
