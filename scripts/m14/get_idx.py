import sys; sys.path.insert(0,'/home/user/bdc-rates/src')
from pathlib import Path
from bdc.utils.http import cached_download
from concurrent.futures import ThreadPoolExecutor
jobs=[(y,q) for y in range(1996,2027) for q in range(1,5) if not (y==2026 and q>4)]
def f(yq):
    y,q=yq
    try: cached_download(f"https://www.sec.gov/Archives/edgar/full-index/{y}/QTR{q}/form.idx", Path(f"/home/user/raw_idx/{y}Q{q}.idx"))
    except Exception as e: print(y,q,e)
list(ThreadPoolExecutor(4).map(f,jobs))
