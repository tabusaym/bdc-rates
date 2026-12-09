"""Parse NAV (and NII) per share from 10-Q/10-K primary documents.

Rule (validated against first-reported XBRL values, see report): the first
NAV-per-share mention with a value >= $1 is the balance-sheet figure for the
filing's own period (current period is always the first column).
Output: data/interim/edgar/periodic_values.parquet
"""
import pandas as pd

from bdc.clean.release_text import NAV_PATTERNS, NII_PATTERNS, balance_sheet_nav, candidates, fh_nii, nii_row, visible_text
from bdc.ingest.edgar_docs import DOC_DIR
from bdc.utils.paths import INTERIM

todo = pd.read_parquet(INTERIM / "edgar" / "periodic_todo.parquet")
rows = []
for r in todo.itertuples():
    p = DOC_DIR / str(r.cik) / r.accessionNumber.replace("-", "") / r.primaryDocument
    if not p.exists():
        continue
    t = visible_text(p)
    bs = balance_sheet_nav(t)
    nav = [bs] if bs is not None else [v for _, v in candidates(t, NAV_PATTERNS) if v >= 1.0]
    nii = [v for _, v in candidates(t, NII_PATTERNS) if 0 < v < 5]
    rows.append(dict(cik=r.cik, accession=r.accessionNumber, form=r.form, filed=pd.Timestamp(r.filingDate),
                     period_end=pd.Timestamp(r.reportDate), nav_ps=nav[0] if nav else None, nav_rule="bs_row" if bs is not None else "first_mention", nav_n=len(nav),
                     nii_ps_text=nii[0] if nii else None, nii_ps_row=nii_row(t), nii_ps_fh=fh_nii(t), has_xbrl_nav=r.has_xbrl_nav, source=r.primaryDocument))
df = pd.DataFrame(rows)
df.to_parquet(INTERIM / "edgar" / "periodic_values.parquet", index=False)
print(len(df), "parsed;", df.nav_ps.notna().mean().round(3), "with NAV")
