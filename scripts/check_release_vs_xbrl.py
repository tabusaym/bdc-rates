"""Compare release-parsed NAV/NII per share with XBRL-tagged values (same company, same period end)."""
import json
import pandas as pd
from bdc.ingest.edgar_xbrl import FACTS_DIR
from bdc.utils.paths import INTERIM, REPORTS

rel = pd.read_parquet(INTERIM / "edgar" / "release_values.parquet")
rows = []
for cik in rel.cik.unique():
    p = FACTS_DIR / f"CIK{cik:010d}.json"
    if not p.exists():
        continue
    g = json.loads(p.read_text())["facts"].get("us-gaap", {})
    for tag, col in (("NetAssetValuePerShare", "nav_x"), ("InvestmentCompanyInvestmentIncomeLossPerShare", "nii_x")):
        for f in g.get(tag, {}).get("units", {}).get("USD/shares", []):
            if f.get("form") in ("10-Q", "10-K"):
                dur = (pd.Timestamp(f["end"]) - pd.Timestamp(f["start"])).days if "start" in f else 0
                if col == "nii_x" and not (80 <= dur <= 100):
                    continue  # quarterly NII only
                rows.append(dict(cik=cik, period_end=pd.Timestamp(f["end"]), col=col, val=f["val"], filed=f["filed"]))
# first-reported value = what was public at the time (later filings restate for splits)
x = pd.DataFrame(rows).sort_values("filed").drop_duplicates(["cik", "period_end", "col"], keep="first").pivot(index=["cik", "period_end"], columns="col", values="val").reset_index()
for a, b, per in (("nav_ps", "nav_x", "nav_period"), ("nii_ps", "nii_x", "nii_period")):
    m = rel.rename(columns={per: "period_end"}).merge(x, on=["cik", "period_end"], how="inner")
    mm = m.dropna(subset=[a, b])
    ok = (mm[a] - mm[b]).abs() <= 0.011
    print(f"{a}: {len(mm)} overlapping, {ok.mean():.1%} match within 1 cent")
    bad = mm[~ok][["cik", "period_end", "known_date", a, b, "source"]]
    bad.to_csv(REPORTS / f"m2_{a}_mismatches.csv", index=False)
