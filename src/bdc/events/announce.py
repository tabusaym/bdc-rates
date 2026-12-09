"""Announcement dates for dividend cuts (M8).

For each cut, search every 8-K, 10-Q and 10-K the company filed in the 150 days
up to the cut's ex-date for a declaration of the new per-share amount
("declared a ... dividend/distribution of $0.30 per share"). The earliest such
filing's EDGAR date is the announcement date. A declaration whose wording calls
it supplemental/special/variable is not accepted (it is not the regular level).
8-K bodies and exhibits are downloaded to data/raw/edgar/docs/<cik>/<acc>/.
Filing dates have no time of day; many releases come out after the close, so
event day 0 is the filing date and the event window starts at day -1.
"""
from __future__ import annotations

import json
import re

import pandas as pd

from bdc.clean.release_text import visible_text
from bdc.ingest.edgar_docs import ARCH, DOC_DIR
from bdc.ingest.edgar_submissions import filings
from bdc.utils.http import cached_download

NON_REGULAR = ("supplemental", "special", "variable", "additional", "spillover")


def _decl(amount: float) -> re.Pattern:
    amts = {f"{amount:.2f}", f"{amount:.3f}", f"{amount:.4f}"}
    amts = {a.rstrip("0") if a.count(".") and len(a.split(".")[1]) > 2 else a for a in amts}
    alt = "|".join(sorted({re.escape(a) for a in amts}, key=len, reverse=True))
    # one sentence: a declaration verb, then dividend/distribution, then the amount
    return re.compile(
        r"(?is)\b(?:declar|approv|announc)\w*[^.;]{0,200}?(?:dividend|distribution)s?[^;]{0,140}?\$\s*0?(?:"
        + alt + r")0*(?!\d)")


def fetch_filing(cik: int, acc: str, primary: str) -> list:
    a = acc.replace("-", "")
    base = DOC_DIR / str(cik) / a
    paths = []
    try:
        idx = cached_download(ARCH.format(cik=cik, acc=a, name="index.json"), base / "index.json")
        items = json.loads(idx.read_text())["directory"]["item"]
        names = [i["name"] for i in items if i["name"].lower().endswith((".htm", ".html", ".txt"))
                 and "index" not in i["name"].lower() and not i["name"].endswith("-index-headers.html")
                 and (("99" in i["name"]) or i["name"] == primary)]
    except Exception as e:  # noqa: BLE001
        print("index fail", cik, acc, e)
        names = [primary]
    if primary not in names:
        names.append(primary)
    for n in names:
        try:
            paths.append(cached_download(ARCH.format(cik=cik, acc=a, name=n), base / n))
        except Exception as e:  # noqa: BLE001
            print("FAIL", cik, acc, n, e)
    return paths


def filing_text(cik: int, acc: str) -> str:
    d = DOC_DIR / str(cik) / acc.replace("-", "")
    if not d.exists():
        return ""
    return " ".join(visible_text(p) for p in d.glob("*")
                    if p.suffix.lower() in (".htm", ".html", ".txt") and "index" not in p.name.lower())


def find_announcement(cik: int, ex_date, amount: float, lookback_days=150, fetch=True) -> dict:
    f = filings(cik)
    f["filingDate"] = pd.to_datetime(f.filingDate)
    w = f[(f.filingDate <= ex_date) & (f.filingDate >= ex_date - pd.Timedelta(days=lookback_days))
          & f.form.isin(["8-K", "10-Q", "10-K"])].sort_values("filingDate")
    pat = _decl(amount)
    for r in w.itertuples():
        d = DOC_DIR / str(cik) / r.accessionNumber.replace("-", "")
        if fetch and r.form == "8-K" and not any(p.suffix.lower() in (".htm", ".html", ".txt") for p in d.glob("*")):
            fetch_filing(cik, r.accessionNumber, r.primaryDocument)
        text = filing_text(cik, r.accessionNumber)
        for m in pat.finditer(text):
            ctx = text[max(0, m.start() - 80):m.end() + 60].lower()
            if any(k in ctx for k in NON_REGULAR) and not any(k in ctx for k in ("regular", "base ", "quarterly")):
                continue
            return dict(announce_date=r.filingDate, announce_accession=r.accessionNumber, announce_form=r.form,
                        announce_items=str(r.items), snippet=text[max(0, m.start() - 60):m.end() + 40][:300])
    return dict(announce_date=pd.NaT, announce_accession=None, announce_form=None, announce_items=None,
                snippet=None, n_filings_searched=len(w))
