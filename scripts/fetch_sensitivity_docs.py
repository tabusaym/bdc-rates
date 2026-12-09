"""M6: download every 10-Q/10-K primary document for the rate-sensitivity set.

Full documents are cached under data/raw/edgar/docs/<cik>/<acc>/ (re-downloadable,
not committed); the Item 7A extracts built from them are committed.
Usage: python scripts/fetch_sensitivity_docs.py [--all | TICKER ...]   (default: top 10)
"""
import sys
from concurrent.futures import ThreadPoolExecutor

from bdc.features.sensitivity_collect import periodic_filings, resolve_tickers
from bdc.ingest.edgar_docs import fetch_docs
from bdc.ingest.edgar_submissions import fetch

CIKS = resolve_tickers(sys.argv[1:])
tickers = list(CIKS)
rows = []
for t in tickers:
    fetch(CIKS[t])
    rows += list(periodic_filings(CIKS[t]).itertuples())
print(len(rows), "filings")
with ThreadPoolExecutor(max_workers=6) as ex:
    list(ex.map(fetch_docs, rows))
