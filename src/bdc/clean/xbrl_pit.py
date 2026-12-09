"""Point-in-time XBRL values: the FIRST-reported value for each period, with the
filing it came from. Later filings restate prior periods (e.g. after reverse
splits), and those restatements were not public at the original time.
"""
from __future__ import annotations

import json

import pandas as pd

from bdc.ingest.edgar_xbrl import FACTS_DIR

TAGS = {
    "nav_ps": ("NetAssetValuePerShare", "USD/shares", "instant"),
    "nii_ps": ("InvestmentCompanyInvestmentIncomeLossPerShare", "USD/shares", "quarter"),
    "nii": ("NetInvestmentIncome", "USD", "quarter"),
    "total_inv_income": ("GrossInvestmentIncomeOperating", "USD", "quarter"),
    "div_declared_ps": ("InvestmentCompanyDistributionToShareholdersPerShare", "USD/shares", "quarter"),
    "div_declared_ps_alt": ("CommonStockDividendsPerShareDeclared", "USD/shares", "quarter"),
}


def facts_pit(cik: int) -> pd.DataFrame:
    p = FACTS_DIR / f"CIK{cik:010d}.json"
    if not p.exists():
        return pd.DataFrame()
    g = json.loads(p.read_text())["facts"].get("us-gaap", {})
    rows = []
    for col, (tag, unit, kind) in TAGS.items():
        for f in g.get(tag, {}).get("units", {}).get(unit, []):
            if f.get("form") not in ("10-Q", "10-K", "10-Q/A", "10-K/A"):
                continue
            if kind == "quarter":
                if "start" not in f:
                    continue
                dur = (pd.Timestamp(f["end"]) - pd.Timestamp(f["start"])).days
                if not 80 <= dur <= 100:
                    continue
            rows.append(dict(cik=cik, var=col, period_end=pd.Timestamp(f["end"]), value=f["val"],
                             filed=pd.Timestamp(f["filed"]), accession=f["accn"], form=f["form"]))
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df = df.sort_values(["filed", "accession"]).drop_duplicates(["cik", "var", "period_end"], keep="first")
    # a value first tagged years later (often split-restated) is not what was public at the time
    df["timely"] = (df.filed - df.period_end).dt.days <= 150
    return df
