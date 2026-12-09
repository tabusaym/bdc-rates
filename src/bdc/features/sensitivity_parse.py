"""Parse the Item 7A rate-sensitivity table (and floor / fixed-rate prose) from
the flattened market-risk text written by scripts/extract_item7a.py.

The tables look different across BDCs and years, e.g.

    Up 300 basis points | 379,020 | (79,415) | 299,605          (BXSL)
    (50) | (6,301 | 1,250 | (5,051 | (0.08                       (MAIN)
    Basis point decrease | ... then rows '100 | (11,422 | ...'   (OCSL)
    Down 100 basis points | (24,165 | (4,805 | (19,360 | (6.5 | )%   (FSK)

so the parser works row by row: a row is a shock row if its first cell names a
rate move and the rest are numbers; columns are labelled from the nearest header
row above it. Everything returned is in the filing's own sign convention for the
net line (positive = NII goes up), with dollar amounts converted to $ thousands.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

NUM = re.compile(r"^\(?-?\$?\s*\(?\s*([0-9][0-9,]*\.?[0-9]*)\s*\)?\s*%?\)?$")
DASH = {"—", "–", "-", "--", "— —", "*", "nm", "n/a"}

_SHOCK = re.compile(
    r"""^\s*(?P<dir>up|down|increase|decrease|plus|minus|\+|-|−)?\s*(?:of\s*|by\s*)?
        (?P<paren>\()?\s*(?P<n>\d{1,3}(?:\.\d+)?)\s*(?P<unit>%|basis\s*points?|bps?|bp|b\.p\.)?\s*\)?
        \s*(?:basis\s*points?|bps?)?\s*(?P<dir2>increase|decrease|up|down)?\s*(?:in\s+(?:interest\s+)?rates?)?\s*$""",
    re.I | re.X,
)


def parse_num(cell: str):
    """'(6,301' -> -6301.0, '1,250' -> 1250.0, '—' -> 0.0, junk -> None."""
    c = cell.strip().replace("$", "").replace(" ", "").replace("−", "-")
    if c.lower() in DASH or c in {"—", "–"}:
        return 0.0
    c = re.sub(r"\(\d\)$", "", c)  # footnote marker
    m = NUM.match(c)
    if not m:
        return None
    v = float(m.group(1).replace(",", ""))
    neg = c.startswith("(") or c.startswith("-") or c.endswith(")") and "(" in c
    return -v if neg else v


def parse_shock(cell: str, default_sign: int = 0):
    """Return the shock in bp (signed) or None. '(50)' -> -50, 'Up 1%' -> 100."""
    c = re.sub(r"\(\d\)", "", cell).strip()
    m = _SHOCK.match(c)
    if not m:
        return None
    n = float(m.group("n"))
    unit = (m.group("unit") or "").lower()
    if unit == "%" or (not unit and n <= 5 and "." in m.group("n")):
        n *= 100
    elif not unit and n < 10:  # a bare '1' or '2' is a percent move
        n *= 100
    if n == 0 or n > 1000:
        return None
    d = ((m.group("dir") or "") + (m.group("dir2") or "")).lower()
    if m.group("paren") or d.startswith(("down", "decrease", "minus", "-", "−")) or d.endswith(("down", "decrease")):
        sign = -1
    elif d:
        sign = 1
    else:
        sign = default_sign or 1
    return int(round(sign * n))


def _label(h: str) -> str | None:
    h = h.lower()
    if "external" in h or "adviser" in h and "net" not in h:
        return None  # e.g. MAIN's 'NII from the External Investment Manager'
    if "per share" in h or "eps" in h or "per common share" in h:
        return "nii_ps"
    if "percent" in h or "%" in h:
        return "pct"
    if re.search(r"net\s+of\s+(interest\s+)?expense|less\s+interest\s+expense|income,?\s+net\b", h):
        return "net"
    if "expense" in h:
        return "expense"
    if "net" in h:  # net income / net investment income / net interest income
        return "net"
    if "income" in h:
        return "income"
    return None


def column_labels(header_lines: list[list[str]], n: int) -> list:
    """Label n numeric columns from (possibly multi-line) header rows.

    Each header line's last n cells are stacked column-wise, so a header split
    over 'Increase | (Increase)' / 'in Interest | in Interest' / 'Income |
    Expense' reads as 'Increase in Interest Income' etc.
    """
    cols = [""] * n
    for cells in header_lines:
        if len(cells) >= n:
            for j, c in enumerate(cells[-n:]):
                cols[j] += " " + c
    labels = [_label(c) for c in cols]
    if all(lb is None for lb in labels):
        return {1: ["net"], 2: ["income", "net"], 3: ["income", "expense", "net"],
                4: ["income", "expense", "net", "nii_ps"]}.get(n, [None] * n)
    if "net" not in labels and labels.count("income") >= 2:  # 'Income | Expense | Income'
        labels[max(j for j, lb in enumerate(labels) if lb == "income")] = "net"
    return labels


def _units(context: str) -> float:
    """Multiplier that converts the table's dollars to $ thousands."""
    c = context.lower()
    if re.search(r"in\s+millions|\$\s*millions|millions\s+of\s+dollars|\(\$\s*in\s+millions", c):
        return 1000.0
    if re.search(r"in\s+thousands|\$\s*000|000s|thousands", c):
        return 1.0
    return float("nan")


@dataclass
class ParsedTable:
    rows: list = field(default_factory=list)  # dicts: shock_bp, income, expense, net, net_after_fees, nii_ps, pct
    unit_mult: float = float("nan")
    kind: str = "change"  # 'change' or 'level'
    horizon: str = "annual"  # 'quarter' when the table shows a three-month impact
    header: str = ""
    note: str = ""


def _cells(ln: str) -> list[str]:
    cells = [c.strip() for c in ln.split("|")]
    return [c for c in cells if c and c.lower() not in (")%", "%", ")", "$", "million", "millions", "thousand", "thousands")]


def _data_row(cells, sign):
    if len(cells) < 2:
        return None
    shock = parse_shock(cells[0], sign)
    nums = [parse_num(c) for c in cells[1:]]
    if shock is None or not all(v is not None for v in nums):
        return None
    return shock, nums


def parse_table(text: str) -> ParsedTable:
    """Parse the first sensitivity table (stopping where a comparative table starts)."""
    lines = text.splitlines()
    out = ParsedTable()
    seen: set = set()
    block_sign = 0
    labels = None
    first_i = None
    gap = 0
    for i, ln in enumerate(lines):
        low = ln.lower()
        m_blk = re.search(r"basis\s*points?\s*(increase|decrease)", low.split("|")[0])
        if m_blk:  # OCSL split tables
            block_sign = 1 if m_blk.group(1) == "increase" else -1
        cells = _cells(ln)
        dr = _data_row(cells, block_sign)
        if dr is None:
            if first_i is not None:
                gap += 1
                if gap > 3 and len(out.rows) >= 2:
                    break
            continue
        shock, nums = dr
        if first_i is None:
            ctx_hdr = " ".join(lines[max(0, i - 4): i + 1]).lower()
            if not re.search(r"basis|bps|\bbp\b|change in (interest )?rates|rate change|up|down", ctx_hdr):
                continue  # e.g. a floor-distribution table row '1% | 1,516 | 59.3'
        if shock in seen:  # a second (comparative) table starts: keep only the first
            break
        gap = 0
        if first_i is None:
            first_i = i
            hdr = []
            for k in range(i - 1, max(-1, i - 9), -1):
                c = _cells(lines[k])
                if len(c) < 2 and not re.match(r"^\(?(dollars|\$|in )", lines[k].strip().lower()):
                    if len(lines[k]) > 150:
                        break
                    continue
                if len(c) >= 2:
                    hdr.insert(0, c)
            labels = column_labels(hdr, len(nums))
            out.header = " / ".join(" | ".join(h) for h in hdr)
            if re.search(r"\|\s*millions?\s*(\||$)", ln, re.I):
                out.unit_mult = 1000.0
            for k in ([] if out.unit_mult == out.unit_mult else range(i, max(-1, i - 25), -1)):  # nearest unit statement wins
                out.unit_mult = _units(lines[k])
                if out.unit_mult == out.unit_mult:
                    break
            ctx = " ".join(lines[max(0, i - 12): i]).lower()
            if re.search(r"(impact|effect)[^.]{0,60}?\b(for|over)\s+the\s+(three|3)[ -]months?\s+ended|quarterly\s+impact", ctx):
                out.horizon = "quarter"
        seen.add(shock)
        cur = labels if len(nums) == len(labels) else column_labels([], len(nums))
        row = {"shock_bp": shock}
        for lb, v in zip(cur, nums):
            if lb is None:
                continue
            if lb == "net" and "net" in row:
                row["net_after_fees"] = v
            elif lb not in row:
                row[lb] = v
        out.rows.append(row)
    if out.rows:
        _fix_signs(out)
    return out


def _fix_signs(t: ParsedTable) -> None:
    """Normalise expense to '+ = expense rises' and detect level tables."""
    ups = [r for r in t.rows if r["shock_bp"] > 0 and "income" in r]
    downs = [r for r in t.rows if r["shock_bp"] < 0 and "income" in r]
    if ups and downs:
        u, d = ups[0]["income"], downs[0]["income"]
        if u > 0 and d > 0 and min(u, d) > 0.5 * max(u, d):
            t.kind = "level"
    for r in t.rows:
        if "income" in r and "expense" in r and "net" in r:
            inc, exp, net = r["income"], r["expense"], r["net"]
            if abs((inc - exp) - net) <= abs((inc + exp) - net):
                pass
            else:
                r["expense"] = -exp
        elif "income" in r and "net" in r and "expense" not in r:
            r["expense"] = r["income"] - r["net"]
    # a net column of the wrong sign (e.g. reported as a decrease) is left alone:
    # validate() flags tables where up and down shocks move NII the same way.


def validate(t: ParsedTable) -> list[str]:
    flags = []
    if not t.rows:
        return ["no_table"]
    if t.kind == "level":
        flags.append("level_table")
    if t.unit_mult != t.unit_mult and any("net" in r or "income" in r for r in t.rows):
        flags.append("unit_unknown")
    if not any("net" in r for r in t.rows):
        if any("pct" in r for r in t.rows):
            flags.append("pct_only")
        elif any("nii_ps" in r for r in t.rows):
            flags.append("per_share_only")
        else:
            flags.append("no_net_column")
    if not any(r["shock_bp"] == 100 for r in t.rows) and not any(r["shock_bp"] == -100 for r in t.rows):
        flags.append("no_100bp_row")
    return flags


# ------------------------------------------------------------------ prose facts
_PCT = r"(\d{1,3}(?:\.\d+)?)\s*%"


def parse_prose(text: str) -> dict:
    """Pull floating-share, floor and fixed-rate debt facts from the prose.

    Only what is found is returned:
      pct_floating_assets      share of debt investments (or portfolio) at floating rates
      pct_floating_with_floor  share of floating-rate investments that carry a floor
      avg_floor_pct            weighted average base-rate floor on loans, in percent
      pct_fixed_debt           share of borrowings at fixed rates, where stated
    """
    t = re.sub(r"\s+", " ", text)
    sents = re.split(r"(?<=[.;])\s", t)
    out = {}
    for s in sents:
        low = s.lower()
        if "pct_floating_assets" not in out:
            m = re.search(_PCT + r"[^%]{0,160}?(?:bore|bear|had|have|were|was|are|paying|at)[^%]{0,60}?(?:floating|variable|adjustable)[ -](?:interest )?rates?", s, re.I)
            if m and "loan" in low or m and "investment" in low:
                out["pct_floating_assets"] = float(m.group(1))
        if "floor" in low and "pct_floating_with_floor" not in out:
            j = re.search(r"(?:contain|contained|subject to|with an? (?:interest rate )?floor|with floors|had|have)[^%]{0,60}?floors?", s, re.I)
            pcts = list(re.finditer(_PCT, s[: j.start()])) if j else []
            if pcts and float(pcts[-1].group(1)) > 5 and not re.search(r"credit facilit|clo|notes|borrowings", low):
                out["pct_floating_with_floor"] = float(pcts[-1].group(1))
        if "floor" in low and "avg_floor_pct" not in out:
            m = re.search(r"weighted[ -]average\s+(?:interest rate |libor |sofr |base rate |reference rate |cash interest rate )?floor[^%]{0,160}?" + _PCT, s, re.I)
            if m and float(m.group(1)) <= 5:
                out["avg_floor_pct"] = float(m.group(1))
        if "fixed" in low and "pct_fixed_debt" not in out:
            m = re.search(_PCT + r"\s+of\s+(?:our|the)\s+(?:total\s+|outstanding\s+)*(?:debt|borrowings|indebtedness|debt obligations)[^%]{0,80}?\bfixed\b", s, re.I)
            if m:
                out["pct_fixed_debt"] = float(m.group(1))
    fl = floor_buckets_avg(text)
    if fl is not None and "avg_floor_pct" not in out:
        out["avg_floor_pct"] = fl
    out["no_material_change"] = bool(re.search(r"no material changes?|not materially changed|has not changed materially", t[:2500], re.I)) and "basis point" not in t.lower()
    return out


def floor_buckets_avg(text: str) -> float | None:
    """Weighted average floor from an OCSL-style floor distribution table
    ('0% | fv | pct', '>0% and <1% | ...', '1% | ...'). Bucket midpoints are used,
    so this is approximate (open top bucket taken as its lower bound)."""
    i = re.search(r"by (?:cash )?interest rate floor", text, re.I)
    if not i:
        return None
    tot = num = 0.0
    for ln in text[i.end(): i.end() + 2500].splitlines():
        cells = [c.strip() for c in ln.split("|")]
        if len(cells) < 3:
            continue
        lab = cells[0].lower()
        if lab.startswith("total"):
            break
        nums = re.findall(r"(\d+(?:\.\d+)?)\s*%", lab)
        if not nums:
            continue
        lo = float(nums[0])
        hi = float(nums[1]) if len(nums) > 1 else lo
        if "under" in lab and len(nums) == 1:
            lo, hi = 0.0, float(nums[0])
        mid = (lo + hi) / 2
        w = parse_num(cells[2]) if len(cells) > 2 else None  # '% of floating rate portfolio'
        if w is None or w < 0 or w > 100:
            continue
        tot += w
        num += w * mid
    return round(num / tot, 3) if tot > 50 else None


# ------------------------------------------------------------- unit checking
PLAUSIBLE_PS = (0.002, 2.0)  # |annual $ per share| of the interest-income line for a 100 bp move


def resolve_unit(stated: float, income_100: float, shares: float, horizon_mult: float = 1.0,
                 fallback: float = float("nan")) -> tuple[float, str]:
    """Pick the $-thousands multiplier for a table.

    The stated unit wins when it gives a plausible per-share size. Otherwise
    (unit missing, or misstated as OBDC's '$ in millions' over figures that are
    really in thousands) try thousands, millions and dollars, then the company's
    previous unit. Returns (multiplier, note).
    """
    def ok(m):
        if not (shares and shares == shares and income_100 == income_100) or income_100 == 0:
            return None  # cannot check
        v = abs(income_100 * m * 1000 * horizon_mult / shares)
        return PLAUSIBLE_PS[0] <= v <= PLAUSIBLE_PS[1]

    if stated == stated:
        chk = ok(stated)
        if chk is None or chk:
            return stated, ""
    cands = [m for m in (1.0, 1000.0, 0.001) if ok(m)]
    if fallback == fallback and fallback in cands:
        return fallback, "unit_from_prior" if stated != stated else "unit_corrected"
    if len(cands) == 1:
        return cands[0], "unit_inferred" if stated != stated else "unit_corrected"
    if stated != stated and fallback == fallback:
        return fallback, "unit_from_prior"
    return stated, "unit_unverified"


# ------------------------------------------------------- prose sensitivities
_WORDNUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
            "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
            "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50}
_FRAC = {"one-quarter of one percent": 25, "one quarter of one percent": 25, "one-half of one percent": 50,
         "one half of one percent": 50, "one-half percent": 50, "one percent": 100, "two percent": 200,
         "three percent": 300, "four percent": 400}
_P_SHOCK = re.compile(
    r"(?P<amt>one[- ]quarter of one percent|one[- ]half of one percent|one[- ]half percent|one percent|two percent|"
    r"three percent|four percent|\d+(?:\.\d+)?\s*%|\d+\s*basis[- ]points?|\d+\s*bps?)\s*"
    r"(?:\(\s*\d+\s*basis points\s*\)\s*)?(?P<dir>increase|decrease|rise|decline|reduction|change|drop)", re.I)
_P_EFFECT = re.compile(
    r"(?P<edir>increase|decrease|reduce|lower|raise|change|affect)\w*\s+(?:in\s+)?(?:our\s+)?(?:annual\s+|annualized\s+)?"
    r"(?:pre-incentive fee\s+)?net\s+(?:investment|interest)\s+income\s+(?:\([^)]*\)\s+)?(?:per share\s+)?(?:by\s+)?(?:approximately\s+|about\s+)?"
    r"(?P<val>\$\s*[\d,.]+\s*(?:million|thousand)?|[\d.]+\s*%|[\d.]+\s*percent|[a-z]+(?:[- ][a-z]+)?\s+cents?|[\d.]+\s+cents?)"
    r"(?P<ps>\s*(?:,\s*or\s*\$?[\d.]+\s*)?per\s+(?:average\s+|common\s+)?share)?", re.I)


def _shock_bp(m) -> int | None:
    a = m.group("amt").lower().replace("-", " ").replace("  ", " ")
    a2 = m.group("amt").lower()
    bp = _FRAC.get(a2) or _FRAC.get(a2.replace("-", " "))
    if bp is None:
        n = float(re.match(r"[\d.]+", a).group(0))
        bp = n * 100 if "%" in a or "percent" in a else n
    if not 5 <= bp <= 500:
        return None
    sign = -1 if m.group("dir").lower() in ("decrease", "decline", "reduction", "drop") else 1
    return int(round(sign * bp))


def _val(v: str):
    """-> (value, kind) where kind is 'usd_k', 'ps' (dollars per share) or 'pct'."""
    v = v.lower().strip()
    if "cent" in v:
        w = v.replace("cents", "").replace("cent", "").strip()
        if re.match(r"[\d.]+$", w):
            return float(w) / 100, "ps"
        parts = re.split(r"[- ]", w)
        if all(p in _WORDNUM for p in parts):
            return sum(_WORDNUM[p] for p in parts) / 100, "ps"
        return None, None
    if "%" in v or "percent" in v:
        return float(re.search(r"[\d.]+", v).group(0)), "pct"
    n = float(re.search(r"[\d,.]+", v).group(0).replace(",", "").rstrip("."))
    if "million" in v:
        return n * 1000, "usd_k"
    if "thousand" in v:
        return n, "usd_k"
    return n / 1000, "usd_k"


def parse_prose_sensitivity(text: str) -> list[dict]:
    """Shock rows from sentences like 'a hypothetical one percent increase in LIBOR
    ... would increase our net investment income by approximately fourteen cents
    per average share' or '$9.3 million'. Returns rows shaped like parse_table's
    (keys: shock_bp and one of net [$k], nii_ps, pct)."""
    t = re.sub(r"\s+", " ", text)
    rows, seen = [], set()
    for sent in re.split(r"(?<=[.;])\s", t):
        if not re.search(r"net (investment|interest) income", sent, re.I):
            continue
        shocks = list(_P_SHOCK.finditer(sent))
        effects = list(_P_EFFECT.finditer(sent))
        for sm in shocks:
            bp = _shock_bp(sm)
            if bp is None:
                continue
            nxt = [e for e in effects if e.start() > sm.end()]
            if not nxt:
                continue
            e = nxt[0]
            later = [s2 for s2 in shocks if sm.end() < s2.start() < e.start()]
            if later:  # another shock sits between this one and the effect
                continue
            v, kind = _val(e.group("val"))
            if v is None:
                continue
            ed = e.group("edir").lower()
            if ed.startswith(("decrease", "reduce", "lower")):
                v = -abs(v)
            elif ed.startswith(("increase", "raise")):
                v = abs(v)
            else:  # 'change/affect ... by X' : same sign as the shock
                v = abs(v) * (1 if bp > 0 else -1)
            row = {"shock_bp": bp, "source": "prose"}
            ps = e.group("ps") or ""
            psn = re.search(r"\$?\s*([\d.]+)", ps)
            if kind == "usd_k" and psn:  # '$3.2 million, or $0.17 per share'
                row["nii_ps"] = float(psn.group(1)) * (1 if v >= 0 else -1)
            elif kind == "usd_k" and ps:  # '$0.14 per share'
                kind, v = "ps", v * 1000
            row[{"usd_k": "net", "ps": "nii_ps", "pct": "pct"}[kind]] = v
            if bp in seen:
                continue
            seen.add(bp)
            rows.append(row)
    return rows
