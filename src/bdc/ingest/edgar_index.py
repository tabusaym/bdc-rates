"""Download EDGAR quarterly form-type indexes (full-index/form.idx).

These list every filing by form type, company, CIK and filing date. We use
them to find every company that ever elected BDC status (Form N-54A),
withdrew it (N-54C), registered shares on an exchange (8-A12B) or was
delisted (25-NSE), which is how the universe avoids survivorship bias.
"""
from __future__ import annotations

import argparse
import datetime as dt
import re

import pandas as pd

from bdc.utils.http import cached_download
from bdc.utils.paths import RAW, INTERIM

INDEX_DIR = RAW / "edgar" / "full-index"
FIRST_YEAR = 1996


def quarters(start_year: int = FIRST_YEAR, today: dt.date | None = None):
    today = today or dt.date.today()
    cur_q = (today.month - 1) // 3 + 1
    for y in range(start_year, today.year + 1):
        for q in range(1, 5):
            if (y, q) > (today.year, cur_q):
                return
            yield y, q, (y, q) == (today.year, cur_q)


def download_all(start_year: int = FIRST_YEAR) -> None:
    for y, q, is_current in quarters(start_year):
        url = f"https://www.sec.gov/Archives/edgar/full-index/{y}/QTR{q}/form.idx"
        cached_download(url, INDEX_DIR / f"form_{y}Q{q}.idx", refresh=is_current)


_ROW = re.compile(r"^(?P<form>\S+(?: \S+)*?)\s{2,}(?P<name>.+?)\s{2,}(?P<cik>\d+)\s+(?P<date>\d{4}-\d{2}-\d{2})\s+(?P<file>\S+)\s*$")


def parse_index(path, forms: set[str]) -> pd.DataFrame:
    rows = []
    with open(path, encoding="latin-1") as fh:
        for line in fh:
            form = line[:12].strip() if line[:1] != " " else ""
            # cheap prefilter on the leading form-type column
            if not form or form.split()[0] not in forms and form not in forms:
                continue
            m = _ROW.match(line.rstrip("\n"))
            if m and m["form"] in forms:
                rows.append(m.groupdict())
    return pd.DataFrame(rows, columns=["form", "name", "cik", "date", "file"])


UNIVERSE_FORMS = {
    "N-54A", "N-54A/A",          # election to be regulated as a BDC
    "N-54C", "N-54C/A",          # withdrawal of BDC election
    "N-6F", "N-6F/A",            # notice of intent to elect BDC status
    "N-2", "N-2/A", "N-2ASR", "N-2MEF", "N-2 POSASR",  # closed-end/BDC registration (BDC status
                                 # is confirmed later from the 814- file number)
    "8-A12B", "8-A12B/A",        # registration of a class on a national exchange
    "25-NSE", "25", "25/A",      # removal from listing
    "15-12B", "15-12G", "15-15D",  # deregistration
}


def extract_universe_forms() -> pd.DataFrame:
    frames = [parse_index(p, UNIVERSE_FORMS) for p in sorted(INDEX_DIR.glob("form_*.idx"))]
    df = pd.concat(frames, ignore_index=True)
    df["cik"] = df["cik"].astype(int)
    df["date"] = pd.to_datetime(df["date"])
    df = df.drop_duplicates().sort_values(["cik", "date", "form"]).reset_index(drop=True)
    out = INTERIM / "edgar" / "universe_forms.parquet"
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(out, index=False)
    return df


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--start-year", type=int, default=FIRST_YEAR)
    ap.add_argument("--skip-download", action="store_true")
    a = ap.parse_args()
    if not a.skip_download:
        download_all(a.start_year)
    df = extract_universe_forms()
    print(df["form"].value_counts().to_string())
