import pandas as pd
from bdc.clean.nav import build_nav
from bdc.utils.paths import PROCESSED

u = pd.read_parquet(PROCESSED / "universe.parquet")
nav = build_nav(u.cik.tolist())
nav.to_parquet(PROCESSED / "nav_pit.parquet", index=False)
print(len(nav), "NAV observations,", nav.cik.nunique(), "companies")
print(nav.nav_source.value_counts().to_string())
print("share dated by an earlier release:", nav.release_date.notna().mean().round(3))
print(nav.report_lag_days.describe().round(1).to_string())
