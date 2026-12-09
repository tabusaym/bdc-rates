"""Fetch 10-Q/10-K docs for credit-BDC quarters that still lack NII per share."""
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
from bdc.clean.nav import periodic_filing_dates
from bdc.ingest.edgar_docs import fetch_docs, target_filings
from bdc.utils.paths import INTERIM, PROCESSED

u = pd.read_parquet(PROCESSED / "universe.parquet")
n = pd.read_parquet(PROCESSED / "nii_pit.parquet")
todo = pd.read_parquet(INTERIM / "edgar" / "periodic_todo.parquet")
pf = periodic_filing_dates(u.cik.tolist())
add = []
for r in u[u.category == "credit"].itertuples():
    s = max(x for x in [pd.Timestamp("2011-09-30"), r.listed, r.bdc_start] if pd.notna(x)) - pd.Timedelta(days=100)
    e = min(x for x in [pd.Timestamp("2026-12-09"), r.delisted, r.bdc_end] if pd.notna(x))
    need = pf[(pf.cik == r.cik) & pf.period_end.between(s, e)]
    miss = need[~need.period_end.isin(n[(n.cik == r.cik) & n.nii_ok].period_end)]
    f = target_filings(r.cik, kinds=("periodic",))
    add.append(f[f.accessionNumber.isin(miss.own_accession)].assign(has_xbrl_nav=True))
add = pd.concat(add, ignore_index=True)
add = add[~add.accessionNumber.isin(todo.accessionNumber)]
print(len(add), "filings to fetch")
with ThreadPoolExecutor(max_workers=6) as ex:
    list(ex.map(fetch_docs, add.itertuples()))
pd.concat([todo, add], ignore_index=True).to_parquet(INTERIM / "edgar" / "periodic_todo.parquet", index=False)
