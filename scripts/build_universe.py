"""Build the point-in-time BDC universe from config/universe.yaml + EDGAR evidence.

Outputs
  data/processed/universe.parquet   one row per company (CIK)
  data/processed/ticker_history.parquet   one row per (cik, ticker, start, end)
Fails loudly if any EDGAR-derived candidate is unaccounted for.
"""
from __future__ import annotations

import json
import sys

import pandas as pd
import yaml

from bdc.ingest.edgar_submissions import SUB_DIR, filings
from bdc.utils.paths import CONFIG, PROCESSED

SAMPLE_START = "2012-01-01"


def edgar_candidates() -> pd.DataFrame:
    rows = []
    for p in sorted(SUB_DIR.glob("CIK??????????.json")):
        d = json.loads(p.read_text())
        cik = int(d["cik"])
        f = filings(cik)
        if not f.fileNumber.astype(str).str.startswith("814-").any():
            continue
        per = f[f.form.isin(["10-K", "10-Q"])]
        exch = {e for e in (d.get("exchanges") or []) if e}
        listed_evidence = f.form.str.startswith("8-A12B").any() or bool(exch & {"NYSE", "Nasdaq"})
        n54a = f.loc[f.form == "N-54A", "filingDate"].min()
        n54c = f.loc[f.form == "N-54C", "filingDate"].max()
        rows.append(dict(cik=cik, edgar_name=d["name"], current_tickers=",".join(d.get("tickers") or []),
                         listed_evidence=listed_evidence, n54a_date=n54a, n54c_date=n54c,
                         first_periodic=per.filingDate.min(), last_periodic=per.filingDate.max()))
    df = pd.DataFrame(rows)
    return df[df.listed_evidence & (df.last_periodic >= SAMPLE_START)]


def main() -> int:
    cfg = yaml.safe_load((CONFIG / "universe.yaml").read_text())
    comp = pd.DataFrame(cfg["companies"])
    excl = pd.DataFrame(cfg["excluded"])
    cand = edgar_candidates()

    problems = []
    dup = comp.cik[comp.cik.duplicated()]
    if len(dup):
        problems.append(f"duplicate CIKs in universe.yaml: {list(dup)}")
    unaccounted = set(cand.cik) - set(comp.cik) - set(excl.cik)
    for c in sorted(unaccounted):
        r = cand.set_index("cik").loc[c]
        problems.append(f"EDGAR candidate not in universe.yaml or excluded: {c} {r.edgar_name} {r.current_tickers}")
    not_bdc = set(comp.cik) - set(cand.cik)
    # names listed by hand but not found by the EDGAR scan: must at least be 814- filers
    for c in sorted(not_bdc):
        f = filings(c) if (SUB_DIR / f"CIK{c:010d}.json").exists() else None
        if f is None or not f.fileNumber.astype(str).str.startswith("814-").any():
            problems.append(f"universe.yaml CIK {c} has no 814- file number in EDGAR (or no submissions file)")

    u = comp.merge(cand.drop(columns="listed_evidence"), on="cik", how="left")
    # BDC window: yaml overrides EDGAR (N-54A/N-54C), else EDGAR, else open
    for col, ed in (("bdc_start", "n54a_date"), ("bdc_end", "n54c_date")):
        if col not in u:
            u[col] = None
        u[col] = pd.to_datetime(u[col].where(u[col].notna(), u[ed]))
    u["bdc_end"] = u["bdc_end"].where(~((u.fate == "active") & u.bdc_end.notna() & (u.bdc_end < u.n54a_date)), pd.NaT)
    for c in ("listed", "delisted"):
        u[c] = pd.to_datetime(u[c])
    u["dead"] = u.fate.isin(["merged", "acquired", "delisted"])

    th = []
    for r in comp.itertuples():
        for t in r.tickers:
            th.append(dict(cik=r.cik, name=r.name, ticker=t["ticker"], start=pd.Timestamp(t["start"]),
                           end=pd.Timestamp(t["end"]) if t["end"] else pd.NaT))
    th = pd.DataFrame(th)
    ov = th.merge(th, on="ticker").query("cik_x != cik_y")
    if len(ov):
        problems.append(f"ticker reused across CIKs inside universe: {ov.ticker.unique()}")

    PROCESSED.mkdir(parents=True, exist_ok=True)
    u["category"] = u["category"].fillna("credit") if "category" in u else "credit"
    keep = ["cik", "name", "edgar_name", "category", "fate", "successor", "listed", "delisted", "bdc_start", "bdc_end", "dead",
            "first_periodic", "last_periodic", "note", "verify"]
    u = u[[c for c in keep if c in u]]
    for c in ("successor", "note", "verify"):
        if c in u:
            u[c] = u[c].astype("string")
    u.to_parquet(PROCESSED / "universe.parquet", index=False)
    th.to_parquet(PROCESSED / "ticker_history.parquet", index=False)

    print(f"universe: {len(u)} companies ({u.dead.sum()} dead, {(u.fate=='converted').sum()} converted), "
          f"{len(th)} ticker spells; EDGAR candidates {len(cand)}, excluded {len(excl)}")
    for p in problems:
        print("PROBLEM:", p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
