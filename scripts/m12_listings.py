"""M12 exploratory: BDCs that listed after operating as non-traded/private BDCs (bdc_start
at least 1 year before listing). Return vs the EW credit-BDC basket from listing day +1 to
+20/+60/+120/+250 trading days. Descriptive only (not a pre-registered test)."""
import pandas as pd

from bdc.m12 import core
from bdc.utils.paths import PROCESSED, REPORTS

u = pd.read_parquet(PROCESSED / "universe.parquet")
x = u[(u.category == "credit") & (u.listed >= "2012-01-01") & ((u.listed - u.bdc_start).dt.days > 365)]
R, A = core.bdc_panel("main")
ew = core.ew_return(R, core.eligible(A, 1e6))
out = []
for r in x.itertuples():
    if r.cik not in R.columns:
        continue
    s = R[r.cik].dropna()
    row = dict(name=r.name, listed=r.listed.date(), first_px=s.index.min().date())
    for h in (20, 60, 120, 250):
        seg = s.iloc[1:h + 1]
        if len(seg) < h:
            row[f"car_{h}"] = None
            continue
        row[f"car_{h}"] = (1 + seg).prod() - (1 + ew.reindex(seg.index).fillna(0)).prod()
    out.append(row)
d = pd.DataFrame(out).sort_values("listed")
d.to_csv(REPORTS / "m12" / "listings_exploratory.csv", index=False)
print(d.round(3).to_string())
print(d[[c for c in d if c.startswith("car")]].agg(["mean", "median", "count"]).round(3).to_string())
