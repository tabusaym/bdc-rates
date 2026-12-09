"""Fetch 10-Q/10-K primary documents for periods with no XBRL NAV per share,
plus a validation sample of periods that DO have XBRL (to measure parser accuracy)."""
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

from bdc.clean.xbrl_pit import facts_pit
from bdc.ingest.edgar_docs import fetch_docs, target_filings
from bdc.utils.paths import INTERIM, PROCESSED

u = pd.read_parquet(PROCESSED / "universe.parquet")
todo = []
for r in u.itertuples():
    x = facts_pit(r.cik)
    navp = set(x.loc[x["var"] == "nav_ps", "period_end"]) if len(x) else set()
    f = target_filings(r.cik, kinds=("periodic",))
    f = f[f.form.isin(["10-Q", "10-K"])]
    has = pd.to_datetime(f.reportDate).isin(navp)
    f = f.assign(has_xbrl_nav=has.values)
    todo.append(pd.concat([f[~has], f[has].sample(min(3, int(has.sum())), random_state=0)]))
todo = pd.concat(todo, ignore_index=True)
todo.to_parquet(INTERIM / "edgar" / "periodic_todo.parquet", index=False)
print(len(todo), "periodic filings;", int(todo.has_xbrl_nav.sum()), "for validation")
with ThreadPoolExecutor(max_workers=6) as ex:
    list(ex.map(fetch_docs, todo.itertuples()))
print("done")
