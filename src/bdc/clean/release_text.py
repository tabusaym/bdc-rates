"""Extract NAV per share and NII per share from earnings-release / filing text.

Deliberately simple and auditable: regexes over the visible text, returning
every candidate with its character offset so a human can check any value.
Validated against XBRL-tagged values where both exist (tests + report).
"""
from __future__ import annotations

import html
import re
from collections import Counter
from pathlib import Path

import pandas as pd

MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
_DATE = re.compile(rf"\b({MONTHS})\s+(\d{{1,2}}),\s+(\d{{4}})")
_NUM = r"\$?\s*\(?(\d{1,4}(?:,\d{3})*\.\d{2,4})\)?"

NAV_PATTERNS = [
    # prose: "net asset value per share was $15.51", "NAV per share of $9.87"
    re.compile(r"(?i)\b(?:net asset value|NAV)\s*(?:\(\s*\"?NAV\"?\s*\)\s*)?per\s+(?:common\s+)?share\b[^$\d]{0,60}?" + _NUM),
    # table rows: "Net assets per share $ 15.51", "Net asset value per common share 9.87"
    re.compile(r"(?i)\bnet\s+assets?\s+(?:value\s+)?per\s+(?:common\s+)?share\b[^$\d]{0,40}?" + _NUM),
]
NII_PATTERNS = [
    re.compile(r"(?i)\bnet investment income\b[^.;]{0,80}?(?:or|of|was|totaled)?\s*" + _NUM + r"\s*per\s+(?:common\s+)?share"),
    re.compile(r"(?i)\b(?:net investment income|NII)\s+per\s+(?:common\s+)?share\b[^$\d]{0,60}?" + _NUM),
]


def visible_text(path: Path) -> str:
    raw = Path(path).read_text(errors="ignore")
    raw = re.sub(r"(?is)<(script|style).*?</\1>", " ", raw)
    t = re.sub(r"<[^>]+>", " ", raw)
    t = html.unescape(t).replace("\xa0", " ")
    return re.sub(r"\s+", " ", t)


def candidates(text: str, patterns) -> list[tuple[int, float]]:
    out = []
    for p in patterns:
        for m in p.finditer(text):
            try:
                out.append((m.start(), float(m.group(1).replace(",", ""))))
            except ValueError:
                pass
    return sorted(out)


def period_end_guess(text: str, filed: pd.Timestamp) -> pd.Timestamp | None:
    """Most frequently mentioned month-end date on or before the filing date (within 200 days)."""
    c = Counter()
    for m in _DATE.finditer(text):
        try:
            d = pd.Timestamp(f"{m.group(1)} {m.group(2)} {m.group(3)}")
        except ValueError:
            continue
        if d.is_month_end and pd.Timedelta(days=5) <= filed - d <= pd.Timedelta(days=200):
            c[d] += 1
    if not c:
        return None
    best = max(c.values())
    return max(d for d, n in c.items() if n == best)  # ties: latest


def pick(cands: list[tuple[int, float]]) -> tuple[float | None, int, float]:
    """First-mentioned value; also return candidate count and agreement share of the modal value."""
    if not cands:
        return None, 0, 0.0
    vals = [v for _, v in cands]
    mode, n_mode = Counter(vals).most_common(1)[0]
    return cands[0][1], len(vals), n_mode / len(vals)


def _near_date(text: str, pos: int, filed: pd.Timestamp, window: int = 160):
    """Month-end date mentioned closest to `pos` (within `window` chars), before the filing date."""
    best, best_dist = None, None
    lo = max(0, pos - window)
    for m in _DATE.finditer(text, lo, pos + window):
        try:
            d = pd.Timestamp(f"{m.group(1)} {m.group(2)} {m.group(3)}")
        except ValueError:
            continue
        if not d.is_month_end or not (pd.Timedelta(days=0) < filed - d <= pd.Timedelta(days=200)):
            continue
        dist = abs(m.start() - pos)
        if best_dist is None or dist < best_dist:
            best, best_dist = d, dist
    return best


_ESTIMATE = re.compile(r"(?i)estimat|preliminary|range of")


def dated_values(text: str, patterns, filed: pd.Timestamp) -> pd.DataFrame:
    """Every candidate value with the period it refers to and an 'estimate' flag."""
    doc_period = period_end_guess(text, filed)
    rows = []
    for pos, val in candidates(text, patterns):
        d = _near_date(text, pos, filed)
        ctx = text[max(0, pos - 200):pos + 80]
        rows.append(dict(pos=pos, value=val, period_end=d if d is not None else doc_period,
                         period_from="near" if d is not None else "doc", estimate=bool(_ESTIMATE.search(ctx))))
    return pd.DataFrame(rows, columns=["pos", "value", "period_end", "period_from", "estimate"])


def choose(c: pd.DataFrame):
    """Latest period mentioned; within it, the modal non-estimate value. Returns (value, period, n, agree, estimate)."""
    c = c.dropna(subset=["period_end"])
    if c.empty:
        return None, None, 0, 0.0, False
    final = c[~c.estimate]
    use = final if len(final) else c
    p = use.period_end.max()
    v = use[use.period_end == p].value
    mode = v.mode().iloc[0] if v.duplicated().any() else v.iloc[0]
    return float(mode), p, len(v), float((v == mode).mean()), final.empty


# Balance-sheet row: label followed directly by two column values ("$ 15.51 $ 15.34").
NAV_ROW = re.compile(r"(?i)\b(?:net\s+asset\s+value|net\s+assets?|NAV)\s+(?:value\s+)?per\s+(?:common\s+)?(?:share|unit)(?:\s+(?:of\s+common\s+stock\s+)?outstanding)?(?:\s+at\s+end\s+of\s+(?:period|year))?[^$\d]{0,40}?"
                     r"\$?\s*(\d{1,4}\.\d{2})\s*\$?\s*(\d{1,4}\.\d{2})\b")


# "Net asset value per share (15,718,126 shares outstanding at ...) $ 17.39 $ 17.34"  (Capital Southwest)
NAV_ROW_PAREN = re.compile(r"(?i)\bnet\s+asset\s+value\s+per\s+(?:common\s+)?share\s*\([^)]{0,250}\)\s*\$?\s*(\d{1,4}\.\d{2})\s*\$?\s*(\d{1,4}\.\d{2})\b")
# "(per share 6/30/16: $5.28, 12/31/15: $5.35)"  (Rand Capital)
NAV_PER_SHARE_PAREN = re.compile(r"(?i)\(\s*per\s+share\s+[\d/]+\s*:\s*\$\s*(\d{1,4}\.\d{2})")

_BAD_PREFIX = re.compile(r"(?i)(increase|decrease|change|premium to|discount to|resulting|dilution|accretion)\W*(?:in\s+)?$")
_BAD_CONTEXT = re.compile(r"(?i)subscription rights|exercise price|prior to (?:exercise|sale)|after (?:exercise|sale)|premium to net|discount to net|example|hypothetical|offering price")
_BS_CONTEXT = re.compile(r"(?i)net assets,? (?:at )?end of (?:period|year)|total liabilities and (?:net assets|stockholders|shareholders)|total net assets|shares (?:of common stock )?outstanding|common shares outstanding|net assets \$")


def balance_sheet_nav(text: str) -> float | None:
    """First two-column NAV-per-share row that sits right under balance-sheet totals;
    falls back to the first clean two-column row. Skips 'change in net assets per
    share' rows and rights-offering illustration tables."""
    clean = []
    for m in NAV_ROW.finditer(text):
        v = float(m.group(1))
        if v < 1.0 or _BAD_PREFIX.search(text[max(0, m.start() - 30):m.start()]) \
                or _BAD_CONTEXT.search(text[max(0, m.start() - 300):m.start()]):
            continue
        in_bs = bool(_BS_CONTEXT.search(text[max(0, m.start() - 400):m.start()]))
        clean.append((in_bs, m.start(), v))
    if not clean:
        for pat in (NAV_ROW_PAREN, NAV_PER_SHARE_PAREN):
            m = pat.search(text)
            if m and float(m.group(1)) >= 1.0:
                return float(m.group(1))
        return None
    bs = [c for c in clean if c[0]]
    return (bs or clean)[0][2]


# Statement of operations / financial highlights row, e.g.
# "Net investment income per share (basic and diluted) $ 0.48 $ 0.46 $ 0.95 $ 0.90"
NII_ROW = re.compile(r"(?i)\b(?:net\s+investment\s+income|NII)\s*(?:\(\s*loss\s*\)\s*)?(?:,\s*)?per\s+(?:common\s+)?share(?:\s*[-\u2014:]\s*basic(?:\s+and\s+diluted)?|\s*\([^)]{0,40}\))?[^$\d(]{0,25}?"
                     r"\$?\s*(\(?\d{1,2}\.\d{2,3}\)?)\s*\$?\s*(\(?\d{1,2}\.\d{2,3}\)?)")


def nii_row(text: str) -> float | None:
    for m in NII_ROW.finditer(text):
        raw = m.group(1)
        v = float(raw.strip("()"))
        if _BAD_CONTEXT.search(text[max(0, m.start() - 300):m.start()]):
            continue
        return -v if raw.startswith("(") else v
    return None


# Financial-highlights table: "Net asset value, beginning of period $ 10.18 $ 10.51 Net investment income (1) 0.20 0.30"
# NOTE: in Q2/Q3 10-Qs many filers show year-to-date columns here; callers must de-cumulate.
FH_NII = re.compile(r"(?i)net\s+asset\s+value,?\s+(?:at\s+)?beginning\s+of\s+(?:the\s+)?(?:period|year)[^A-Za-z]{0,60}?"
                    r"(?:income\s+from\s+operations\s*(?:\(\w\))?\s*)?(?:\(\d\)\s*)?"
                    r"net\s+investment\s+(?:income|loss)(?:\s*\(loss\))?\s*(?:\(\w{1,2}\)\s*)*\$?\s*(\(?\d{1,2}\.\d{2,3}\s*\)?)")


def fh_nii(text: str) -> float | None:
    m = FH_NII.search(text)
    if not m:
        return None
    raw = m.group(1).replace(" ", "")
    v = float(raw.strip("()"))
    return -v if raw.startswith("(") else v
