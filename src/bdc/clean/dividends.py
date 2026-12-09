"""Dividend declaration dates from earnings releases.

Many BDCs announce the next dividend in the earnings release ("the Board
declared a regular quarterly dividend of $0.48 per share, payable on ... to
stockholders of record as of ..."). We pull every declared amount and its
kind (regular/base, supplemental, special) from each release, then match it to
an actual ex-date payment of the same raw amount within 0-150 days after the
release. Unmatched ex-dates keep declared_date = NaT (a later pass can fetch
stand-alone dividend 8-Ks).
"""
from __future__ import annotations

import re

import pandas as pd

_MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
_RECORD = re.compile(rf"(?i)record\s+(?:date\s+)?(?:as\s+of|on|at\s+the\s+close\s+of\s+business\s+on|of)?\s*(?:the\s+close\s+of\s+business\s+on\s+)?({_MONTHS})\s+(\d{{1,2}}),\s*(\d{{4}})")

from bdc.clean.release_text import visible_text
from bdc.ingest.edgar_docs import DOC_DIR, target_filings
from bdc.utils.paths import INTERIM, PROCESSED

_DECL = re.compile(
    r"(?i)declar\w*[^.$]{0,160}?\b(?P<kind>regular|quarterly|monthly|base|supplemental|special|additional|variable|spillover)?"
    r"[^.$]{0,60}?(?:dividend|distribution)s?[^.$]{0,40}?of\s+\$\s*(?P<amt>\d{1,2}\.\d{2,4})\s+per\s+share")


def declared_from_releases(ciks) -> pd.DataFrame:
    rows = []
    for cik in ciks:
        for f in target_filings(cik).itertuples():
            d = DOC_DIR / str(cik) / f.accessionNumber.replace("-", "")
            if not d.exists():
                continue
            text = " ".join(visible_text(p) for p in d.glob("*") if p.suffix.lower() in (".htm", ".html", ".txt") and "index" not in p.name.lower())
            for m in _DECL.finditer(text):
                ctx = text[max(0, m.start() - 120):m.end() + 40].lower()
                kind = (m.group("kind") or "").lower()
                if not kind:
                    kind = next((k for k in ("supplemental", "special", "variable", "additional", "regular", "base", "quarterly", "monthly") if k in ctx), "unspecified")
                rec = _RECORD.search(text, m.end(), m.end() + 350)
                try:
                    record = pd.Timestamp(f"{rec.group(1)} {rec.group(2)} {rec.group(3)}") if rec else pd.NaT
                except ValueError:
                    record = pd.NaT
                rows.append(dict(cik=cik, release_date=pd.Timestamp(f.filingDate), accession=f.accessionNumber,
                                 amount=float(m.group("amt")), kind=kind, record_date=record))
    return pd.DataFrame(rows).drop_duplicates()


def match_to_exdates(decl: pd.DataFrame) -> pd.DataFrame:
    ex = pd.read_parquet(PROCESSED / "dividends_ex.parquet")
    m = ex.merge(decl, on="cik", how="left")
    m = m[(m.amount - m.div_raw).abs() <= 0.0005]
    lag = (m.ex_date - m.release_date).dt.days
    m = m[(lag >= 0) & (lag <= 150)]
    # same regular amount repeats for years: require the stated record date to sit next to
    # the ex-date (ex-date is the record date or one business day before since 2024; 2 before earlier)
    rec_gap = (m.record_date - m.ex_date).dt.days
    m = m[m.record_date.notna() & rec_gap.between(-1, 5)]
    # earliest release that announced this payment
    m = m.sort_values("release_date").drop_duplicates(["cik", "ex_date"], keep="first")
    out = ex.merge(m[["cik", "ex_date", "release_date", "kind", "accession", "record_date"]], on=["cik", "ex_date"], how="left")
    return out.rename(columns={"release_date": "declared_date", "kind": "declared_kind", "accession": "declared_accession"})
