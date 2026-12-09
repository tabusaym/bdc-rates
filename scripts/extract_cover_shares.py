"""M6: shares outstanding from each filing's cover page, used to put the
sensitivity tables on a per-share basis (XBRL dei facts only start ~2019-22)."""
import sys
from concurrent.futures import ProcessPoolExecutor

import pandas as pd

from bdc.features.sensitivity_collect import EXTRACT_DIR, cover_shares, html_to_text
from bdc.ingest.edgar_docs import DOC_DIR


def one(r):
    src = DOC_DIR / str(r["cik"]) / r["accessionNumber"].replace("-", "") / r["primaryDocument"]
    s = cover_shares(html_to_text(src), src.read_bytes()) if src.exists() else None
    return {"accession": r["accessionNumber"], "cover_shares": s}


if __name__ == "__main__":
    idx = pd.read_csv(EXTRACT_DIR / "index.csv")
    with ProcessPoolExecutor(4) as ex:
        res = pd.DataFrame(list(ex.map(one, idx.to_dict("records"), chunksize=4)))
    res.to_csv(EXTRACT_DIR / "cover_shares.csv", index=False)
    print(res.cover_shares.notna().mean())
