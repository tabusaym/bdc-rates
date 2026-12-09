"""Fetch 10-Q/10-K docs for periods whose XBRL NAV came from a LATER filing (possibly
split-restated), so the as-reported value can be read from the period's own filing."""
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
from bdc.clean.nav import periodic_filing_dates
from bdc.clean.xbrl_pit import facts_pit
from bdc.ingest.edgar_docs import fetch_docs, target_filings
from bdc.utils.paths import INTERIM, PROCESSED

u = pd.read_parquet(PROCESSED / "universe.parquet")
todo = pd.read_parquet(INTERIM / "edgar" / "periodic_todo.parquet")
pf = periodic_filing_dates(u.cik.tolist())
add = []
for c in u.cik:
    x = facts_pit(c)
    if x.empty:
        continue
    x = x[x["var"] == "nav_ps"].merge(pf, on=["cik", "period_end"])
    late = x[x.accession != x.own_accession]
    if len(late):
        f = target_filings(c, kinds=("periodic",))
        add.append(f[f.accessionNumber.isin(late.own_accession)].assign(has_xbrl_nav=False))
add = pd.concat(add, ignore_index=True)
add = add[~add.accessionNumber.isin(todo.accessionNumber)]
print(len(add), "extra filings")
with ThreadPoolExecutor(max_workers=6) as ex:
    list(ex.map(fetch_docs, add.itertuples()))
pd.concat([todo, add], ignore_index=True).to_parquet(INTERIM / "edgar" / "periodic_todo.parquet", index=False)
