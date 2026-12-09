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
