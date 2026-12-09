"""Parse NAV and NII per share out of downloaded earnings releases.

Output: data/interim/edgar/release_values.parquet, one row per release with
  cik, accession, known_date (= 8-K filing date), period_end (guessed from text),
  nav_ps, nii_ps, candidate counts / agreement (for auditing), source file.
"""
import pandas as pd

from bdc.clean.release_text import NAV_PATTERNS, NII_PATTERNS, choose, dated_values, period_end_guess, visible_text
from bdc.ingest.edgar_docs import DOC_DIR, target_filings
from bdc.utils.paths import INTERIM, PROCESSED

u = pd.read_parquet(PROCESSED / "universe.parquet")
rows = []
for r in u.itertuples():
    for f in target_filings(r.cik).itertuples():
        d = DOC_DIR / str(r.cik) / f.accessionNumber.replace("-", "")
        docs = [p for p in sorted(d.glob("*")) if p.suffix.lower() in (".htm", ".html", ".txt") and "index" not in p.name.lower()] if d.exists() else []
        text = " ".join(visible_text(p) for p in docs)
        filed = pd.Timestamp(f.filingDate)
        nav, nav_p, nav_n, nav_agree, nav_est = choose(dated_values(text, NAV_PATTERNS, filed))
        nii, nii_p, nii_n, nii_agree, nii_est = choose(dated_values(text, NII_PATTERNS, filed))
        rows.append(dict(cik=r.cik, accession=f.accessionNumber, known_date=filed, doc_period=period_end_guess(text, filed),
                         nav_ps=nav, nav_period=nav_p, nav_n=nav_n, nav_agree=nav_agree, nav_estimate=nav_est,
                         nii_ps=nii, nii_period=nii_p, nii_n=nii_n, nii_agree=nii_agree, nii_estimate=nii_est,
                         n_docs=len(docs), source=";".join(p.name for p in docs)))
df = pd.DataFrame(rows)
(INTERIM / "edgar").mkdir(parents=True, exist_ok=True)
df.to_parquet(INTERIM / "edgar" / "release_values.parquet", index=False)
print(len(df), "releases;", df.nav_ps.notna().mean().round(3), "with NAV;", df.nii_ps.notna().mean().round(3), "with NII;",
      df.doc_period.notna().mean().round(3), "with period")
