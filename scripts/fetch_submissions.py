"""Fetch EDGAR submissions JSON for every BDC candidate CIK.

Candidates = companies that filed a BDC election/withdrawal/intent form
(N-54A, N-54C, N-6F), plus companies that filed a fund registration (N-2)
AND an exchange registration (8-A12B), plus any hand-listed supplement.
BDC status is confirmed downstream from the 814- file number.
"""
import sys

import pandas as pd
import yaml

from bdc.ingest.edgar_submissions import fetch
from bdc.utils.paths import CONFIG, INTERIM

forms = pd.read_parquet(INTERIM / "edgar" / "universe_forms.parquet")
election = set(forms.loc[forms.form.str.match(r"N-(54|6F)"), "cik"])
n2 = set(forms.loc[forms.form.str.startswith("N-2"), "cik"])
a12b = set(forms.loc[forms.form.str.startswith("8-A12B"), "cik"])
ciks = election | (n2 & a12b)
extra = CONFIG / "universe_supplement.yaml"
if extra.exists():
    ciks |= {int(r["cik"]) for r in yaml.safe_load(extra.read_text())["companies"] if r.get("cik")}
fails = 0
for c in sorted(ciks):
    try:
        fetch(c)
    except Exception as e:  # keep going; failures are reported
        fails += 1
        print("FAIL", c, e, file=sys.stderr)
print(len(ciks), "ciks,", fails, "failures")
