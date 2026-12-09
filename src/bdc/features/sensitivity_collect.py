"""M6 collection helpers: which filings, and where their Item 7A extracts live."""
from __future__ import annotations

from bdc.ingest.edgar_docs import target_filings
from bdc.utils.paths import RAW

# Top 10 by size first (handoff doc M6), extended later.
SENS_CIKS = {
    "ARCC": 1287750, "OBDC": 1655888, "BXSL": 1736035, "FSK": 1422183, "MAIN": 1396440,
    "GBDC": 1476765, "HTGC": 1280784, "TSLX": 1508655, "PSEC": 1287032, "OCSL": 1414932,
}
EXTRACT_DIR = RAW / "edgar" / "item7a"


def universe_ciks() -> dict:
    """Latest ticker -> CIK for every company in config/universe.yaml (top 10 first)."""
    import yaml

    from bdc.utils.paths import CONFIG
    u = yaml.safe_load((CONFIG / "universe.yaml").read_text())["companies"]
    out = dict(SENS_CIKS)
    for c in u:
        t = c["tickers"][-1]["ticker"]
        if c["cik"] not in out.values():
            out[t] = c["cik"]
    return out


def resolve_tickers(args: list[str]) -> dict:
    """CLI helper: no args = top 10, '--all' = whole universe, else the named tickers."""
    allc = universe_ciks()
    names = [a for a in args if not a.startswith("--")]
    if "--all" in args:
        return allc
    if names:
        return {t: allc[t] for t in names}
    return dict(SENS_CIKS)


def periodic_filings(cik: int, start: str = "2011-07-01"):
    f = target_filings(cik, start=start, kinds=("periodic",))
    return f[f.form.isin(["10-Q", "10-K", "10-Q/A", "10-K/A"])]


# ---------------------------------------------------------------- HTML -> text
import re
from pathlib import Path

from lxml import html as lxml_html

_WS = re.compile(r"[ \t ​]+")


def _cell_text(el) -> str:
    return re.sub(r"\s+", " ", el.text_content()).strip()


def html_to_text(path: Path) -> str:
    """Flatten a filing to text; each table row becomes one 'a | b | c' line."""
    raw = Path(path).read_bytes()
    doc = lxml_html.fromstring(raw)
    for bad in doc.xpath("//script|//style|//ix:header", namespaces={"ix": "http://www.xbrl.org/2013/inlineXBRL"}):
        bad.drop_tree()
    for tr in doc.xpath("//tr"):
        cells = [_cell_text(td) for td in tr.xpath("./td|./th")]
        cells = [c for c in cells if c not in ("", "$", "%", ")", "(")]
        tr.clear()
        tr.text = "\n" + " | ".join(cells) + "\n"
    for el in doc.xpath("//p|//div|//br|//li|//h1|//h2|//h3|//h4|//table"):
        el.tail = "\n" + (el.tail or "")
    text = doc.text_content()
    lines = [_WS.sub(" ", ln).strip() for ln in text.splitlines()]
    return "\n".join(ln for ln in lines if ln)


_SP = r"[\s|]+"  # words may be split across table cells
_START = re.compile(rf"quantitative{_SP}and{_SP}qualitative{_SP}disclosures?{_SP}(about|of|regarding|on){_SP}market{_SP}risks?", re.I)
_END = re.compile(r"^(item\s*(4|8)\b|controls\s+and\s+procedures\b|financial\s+statements\s+and\s+supplementary\s+data\b)", re.I | re.M)


def extract_item7a(text: str) -> str:
    """Return the market-risk section: the candidate chunk with the most rate content.

    Each mention of the heading starts a candidate that runs to the next Item 4 /
    Item 8 heading or the next mention, whichever is first, so a cross-reference
    in the risk factors cannot swallow the real section.
    """
    starts = list(_START.finditer(text))
    best, best_score = "", -1
    for k, m in enumerate(starts):
        e = _END.search(text, m.end())
        stop = e.start() if e else m.start() + 60000
        if k + 1 < len(starts):
            stop = min(stop, starts[k + 1].start())
        chunk = text[m.start(): stop][:60000]
        score = len(re.findall(r"basis\s+points?|bps\b|interest\s+rate", chunk, re.I)) * 1000 + min(len(chunk), 999)
        if len(chunk) > 1500 and re.search(r"\n\s*item\s*(7a|3)\W*$", text[max(0, m.start() - 15): m.start()], re.I):
            score += 1_000_000  # the real heading beats any long cross-referencing chunk
        if score > best_score:
            best, best_score = chunk, score
    return best


_ANCHOR = re.compile(
    r"indicate the number of shares outstanding|registrant had|number of (?:outstanding )?(?:common )?shares|"
    r"shares outstanding of the registrant|common stock[^.]{0,80}outstanding (?:at|as of)|outstanding at [a-z]+ \d|"
    r"there were [\d,]+ shares", re.I)
_BIG = re.compile(r"(?<![$\d.,])(\d{1,3}(?:,\d{3}){1,})(?![\d,]*\s*(?:shares\s+)?authorized)")
_IX = re.compile(rb'name="dei:EntityCommonStockSharesOutstanding"[^>]*>([\d,]+)<', re.I)


def cover_shares(text: str, raw: bytes | None = None) -> float | None:
    """Common shares outstanding from the cover page.

    Inline-XBRL filings tag it (dei:EntityCommonStockSharesOutstanding); older
    ones state it in a sentence or small table right after the check boxes.
    """
    head = text[:30000]
    for a in _ANCHOR.finditer(head):
        win = head[a.start(): a.start() + 500]
        for m in _BIG.finditer(win):
            v = float(m.group(1).replace(",", ""))
            if 1e3 < v < 5e9:
                return v
    if raw is not None:  # inline-XBRL tag as a fallback (it can carry a scale we ignore)
        m = _IX.search(raw)
        if m:
            return float(m.group(1).replace(b",", b""))
    return None
