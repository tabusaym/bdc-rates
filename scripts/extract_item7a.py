"""M6: cut the Item 7A (10-K) / Item 3 (10-Q) market-risk section out of each
cached filing and save it as plain text (tables flattened to 'a | b' rows).

Output: data/raw/edgar/item7a/<TICKER>/<filingDate>_<accession>.txt and
data/raw/edgar/item7a/index.csv (one row per filing, with its EDGAR filing date,
which is the point-in-time known date for everything parsed from it).
"""
import sys
from concurrent.futures import ProcessPoolExecutor

import pandas as pd

from bdc.features.sensitivity_collect import EXTRACT_DIR, extract_item7a, html_to_text, periodic_filings, resolve_tickers
from bdc.ingest.edgar_docs import DOC_DIR


REFRESH = "--refresh" in sys.argv


def one(args):
    t, r = args
    acc = r["accessionNumber"].replace("-", "")
    out = EXTRACT_DIR / t / f"{r['filingDate']}_{acc}.txt"
    src = DOC_DIR / str(r["cik"]) / acc / r["primaryDocument"]
    if not src.exists():
        return dict(r, ticker=t, path=None, chars=0, status="missing_doc")
    if REFRESH or not out.exists():
        sec = extract_item7a(html_to_text(src))
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(f"# {t} {r['form']} period {r['reportDate']} filed {r['filingDate']} acc {r['accessionNumber']}\n{sec}\n")
    n = len(out.read_text())
    return dict(r, ticker=t, path=str(out.relative_to(EXTRACT_DIR)), chars=n, status="ok" if n > 500 else "short")


if __name__ == "__main__":
    CIKS = resolve_tickers(sys.argv[1:])
    tickers = list(CIKS)
    jobs = [(t, r) for t in tickers for r in periodic_filings(CIKS[t]).to_dict("records")]
    with ProcessPoolExecutor(8) as ex:
        res = pd.DataFrame(list(ex.map(one, jobs, chunksize=4)))
    idx_path = EXTRACT_DIR / "index.csv"
    if idx_path.exists():
        old = pd.read_csv(idx_path)
        res = pd.concat([old[~old.accessionNumber.isin(res.accessionNumber)], res])
    res = res.drop(columns=["items"]).sort_values(["ticker", "filingDate"])
    res.to_csv(idx_path, index=False)
    print(res.groupby("ticker").status.value_counts().unstack(fill_value=0))
