"""Fetch earnings releases (8-K Item 2.02 exhibits) for every universe company.

Requests are paced globally under SEC's 10 req/s limit; a few worker threads
hide network latency.
"""
import sys
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

from bdc.ingest.edgar_docs import fetch_docs, target_filings
from bdc.utils.paths import PROCESSED

u = pd.read_parquet(PROCESSED / "universe.parquet")
only = set(sys.argv[1:])
rows = [row for r in u.itertuples() if not only or str(r.cik) in only for row in target_filings(r.cik).itertuples()]
with ThreadPoolExecutor(max_workers=6) as ex:
    list(ex.map(fetch_docs, rows))
print("filings processed", len(rows))
