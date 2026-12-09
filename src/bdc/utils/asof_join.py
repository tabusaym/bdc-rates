"""As-of joins with no look-ahead.

Rule: a fundamental value with known_date d is usable on trading day t only if
d < t (strictly). Filings and earnings releases often hit after the close, and
EDGAR timestamps are not reliable enough to split the day, so the value is
first used on the next trading day. This is conservative by at most one day.
"""
from __future__ import annotations

import pandas as pd


def asof_join(panel: pd.DataFrame, facts: pd.DataFrame, by: str = "cik", on: str = "date",
              known: str = "known_date", suffix: str = "") -> pd.DataFrame:
    left = panel.sort_values(on).reset_index(drop=True)
    right = facts.sort_values(known).reset_index(drop=True)
    right = right.rename(columns={c: f"{c}{suffix}" for c in right.columns if c not in (by,)})
    k = f"{known}{suffix}"
    out = pd.merge_asof(left, right, left_on=on, right_on=k, by=by, direction="backward", allow_exact_matches=False)
    assert (out[k].isna() | (out[k] < out[on])).all(), "look-ahead in as-of join"
    return out
