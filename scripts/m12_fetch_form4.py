"""M12 B3: insider transactions from every Form 4 filed for each BDC issuer.

Raw XML cached under data/raw/edgar/form4/<cik>/<accession>.xml (gitignored, re-downloadable).
Output: data/processed/insider_tx.parquet, one row per non-derivative transaction:
  cik, accession, filed (EDGAR filing date = known date), owner, is_director, is_officer,
  is_ten_pct, tx_date, code, shares, price, value, acq_disp
"""
import sys
from concurrent.futures import ThreadPoolExecutor
from xml.etree import ElementTree as ET

import pandas as pd

from bdc.ingest.edgar_submissions import fetch, filings
from bdc.utils.http import cached_download
from bdc.utils.paths import PROCESSED, RAW

F4 = RAW / "edgar" / "form4"
u = pd.read_parquet(PROCESSED / "universe.parquet")
ciks = u.cik.tolist() + [1321560]  # + Patriot Capital (backcast only)

todo = []
for c in ciks:
    fetch(c)
    f = filings(c)
    f = f[f.form.isin(["4", "4/A"]) & (f.filingDate >= "2005-01-01")]
    for r in f.itertuples():
        doc = r.primaryDocument.split("/")[-1]
        if not doc.endswith(".xml"):
            continue
        acc = r.accessionNumber
        url = f"https://www.sec.gov/Archives/edgar/data/{c}/{acc.replace('-', '')}/{doc}"
        todo.append((c, acc, r.filingDate, r.form, url))
print(len(todo), "Form 4 XML documents", file=sys.stderr)


def get(t):
    c, acc, filed, form, url = t
    try:
        return t, cached_download(url, F4 / str(c) / f"{acc}.xml")
    except Exception as e:
        return t, None


def txt(node, path):
    x = node.find(path)
    return None if x is None or x.text is None else x.text.strip()


rows = []
with ThreadPoolExecutor(max_workers=8) as ex:
    for (c, acc, filed, form, url), p in ex.map(get, todo):
        if p is None:
            continue
        try:
            root = ET.parse(p).getroot()
        except ET.ParseError:
            continue
        if txt(root, "issuer/issuerCik") and int(txt(root, "issuer/issuerCik")) != c:
            continue  # filing where this BDC is the reporting owner, not the issuer
        owners = root.findall("reportingOwner")
        name = "; ".join(filter(None, (txt(o, "reportingOwnerId/rptOwnerName") for o in owners)))
        flag = lambda k: any((txt(o, f"reportingOwnerRelationship/{k}") or "").lower() in ("1", "true") for o in owners)
        for tx in root.findall("nonDerivativeTable/nonDerivativeTransaction"):
            sh = txt(tx, "transactionAmounts/transactionShares/value")
            px = txt(tx, "transactionAmounts/transactionPricePerShare/value")
            rows.append(dict(cik=c, accession=acc, form=form, filed=filed, owner=name,
                             is_director=flag("isDirector"), is_officer=flag("isOfficer"), is_ten_pct=flag("isTenPercentOwner"),
                             tx_date=txt(tx, "transactionDate/value"), code=txt(tx, "transactionCoding/transactionCode"),
                             shares=pd.to_numeric(sh, errors="coerce"), price=pd.to_numeric(px, errors="coerce"),
                             acq_disp=txt(tx, "transactionAmounts/transactionAcquiredDisposedCode/value")))
d = pd.DataFrame(rows)
d["filed"] = pd.to_datetime(d.filed)
d["tx_date"] = pd.to_datetime(d.tx_date.str[:10], errors="coerce")
d["value"] = d.shares * d.price
d.to_parquet(PROCESSED / "insider_tx.parquet", index=False)
print(len(d), "transactions;", d.code.value_counts().head(8).to_dict())
p = d[(d.code == "P") & (d.is_director | d.is_officer) & (d.value >= 10_000)]
print("qualifying purchases:", len(p), "filings:", p.accession.nunique(), "by year:", p.filed.dt.year.value_counts().sort_index().to_dict())
