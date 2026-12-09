"""M6: one row per usable filing with the rate-sensitivity features, written to
data/processed/rate_sensitivity_features.csv (keyed by filing date = known date).

Fixed-rate share of debt: stated in prose by few BDCs, so it is also implied from
the table: floating debt ~= 100 x the interest-expense change for +100 bp, and
total debt comes from XBRL (us-gaap:LongTermDebt; BDC balance sheets are only
XBRL-tagged from ~2022). Earlier filings keep the liability_offset ratio
(expense change / income change), which captures the same thing without a
total-debt figure.
"""
import json

import numpy as np
import pandas as pd

from bdc.features.sensitivity import features, load
from bdc.ingest.edgar_xbrl import FACTS_DIR
from bdc.utils.paths import PROCESSED

rows, fil = load()
ft = features(rows, fil)

debt = []
for cik in ft.cik.unique():
    p = FACTS_DIR / f"CIK{int(cik):010d}.json"
    if not p.exists():
        continue
    g = json.loads(p.read_text())["facts"].get("us-gaap", {})
    for f in g.get("LongTermDebt", {}).get("units", {}).get("USD", []):
        debt.append(dict(cik=cik, period_end=pd.Timestamp(f["end"]), accession=f["accn"], total_debt_usd=f["val"]))
debt = pd.DataFrame(debt)
if len(debt):
    # the value reported in the same filing for its own period end
    ft = ft.merge(debt.drop_duplicates(["accession", "period_end"]), on=["cik", "accession", "period_end"], how="left")
    ft["pct_fixed_debt_implied"] = (1 - ft.implied_float_debt_usd / ft.total_debt_usd).clip(0, 1) * 100
else:
    ft["total_debt_usd"] = ft["pct_fixed_debt_implied"] = np.nan
ft.to_csv(PROCESSED / "rate_sensitivity_features.csv", index=False)
cols = ["s_dn100_ps", "s_up100_ps", "liability_offset", "pct_fixed_debt_implied", "pct_fixed_debt_stated", "avg_floor_pct"]
print(len(ft), "filings with usable tables")
print(ft.sort_values("filed").groupby("ticker").tail(1).set_index("ticker")[["period_end"] + cols].round(3).to_string())
