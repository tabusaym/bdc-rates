"""Download the documents that carry NAV / NII per share for each period.

Two sources per company, both stamped with their EDGAR filing date:
  * 8-K Item 2.02 earnings releases (exhibit 99.x). Their filing date is the
    real moment NAV became public, usually days before the 10-Q.
  * 10-Q / 10-K primary documents. Fallback where no release exists, and the
    conservative known date.
Raw files go to data/raw/edgar/docs/<cik>/<accession>/<filename>.
"""
from __future__ import annotations

import json

import pandas as pd

from bdc.ingest.edgar_submissions import filings
from bdc.utils.http import cached_download, sec_get
from bdc.utils.paths import RAW

DOC_DIR = RAW / "edgar" / "docs"
ARCH = "https://www.sec.gov/Archives/edgar/data/{cik}/{acc}/{name}"


def target_filings(cik: int, start: str = "2011-07-01", kinds=("release",)) -> pd.DataFrame:
    f = filings(cik)
    f = f[f.filingDate >= start]
    is_rel = (f.form == "8-K") & f["items"].astype(str).str.contains("2.02")
    is_per = f.form.isin(["10-Q", "10-K", "10-Q/A", "10-K/A"])
    out = f[is_rel | is_per].copy()
    out["kind"] = (is_rel[is_rel | is_per]).map({True: "release", False: "periodic"})
    out = out[out.kind.isin(kinds)]
    return out[["cik", "accessionNumber", "filingDate", "reportDate", "form", "kind", "primaryDocument", "items"]]


def fetch_docs(row) -> list:
    acc = row.accessionNumber.replace("-", "")
    base = DOC_DIR / str(row.cik) / acc
    if row.kind == "periodic":
        names = [row.primaryDocument]
    else:
        idx = cached_download(ARCH.format(cik=row.cik, acc=acc, name="index.json"), base / "index.json")
        items = json.loads(idx.read_text())["directory"]["item"]
        names = [i["name"] for i in items
                 if i["name"].lower().endswith((".htm", ".html", ".txt"))
                 and ("99" in i["name"].lower() or "ex" in i["name"].lower())
                 and "index" not in i["name"].lower()]
        if not names:  # fall back to the 8-K body
            names = [row.primaryDocument]
    paths = []
    for n in names:
        try:
            paths.append(cached_download(ARCH.format(cik=row.cik, acc=acc, name=n), base / n))
        except Exception as e:
            print("FAIL", row.cik, acc, n, e)
    return paths
