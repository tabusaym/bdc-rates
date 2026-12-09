import numpy as np
import pandas as pd
import pytest

from bdc.features import rate_expectations as rx


def _meetings(*decisions):
    return pd.DataFrame({"decision": pd.to_datetime(list(decisions)), "kind": "scheduled"})


def _avg(pre, post, eff_day, n):
    return (pre * (eff_day - 1) + post * (n - eff_day + 1)) / n


def test_single_meeting_cut_probability_recovered():
    # Sept 2024-like: meeting decides on the 18th, new rate from the 19th; 30-day month
    pre, post = 5.33, 5.33 - 0.40  # market expects -40bp
    implied = {pd.Period("2024-09", "M"): _avg(pre, post, 19, 30)}
    path = rx.meeting_path(pd.Timestamp("2024-08-30"), implied, pre, None, _meetings("2024-09-18"), 1)
    assert path[0]["exp_change_bp"] == pytest.approx(-40, abs=1e-9)
    assert path[0]["p_cut"] == 1 and path[0]["p_cut50"] == pytest.approx(0.6)
    assert (path[0]["outcome_lo_bp"], path[0]["outcome_hi_bp"]) == (-50, -25)
    assert path[0]["p_outcome_hi"] == pytest.approx(0.4)


def test_realized_days_in_current_month_are_used():
    # asof the 10th; EFFR on days 1-9 was 0.05 higher than the pre-meeting rate assumption
    pre, post = 4.00, 3.75
    n, eff = 31, 18
    days = pd.date_range("2025-10-01", "2025-10-09")
    realized = pd.Series(4.05, index=days)
    A = (realized.sum() + pre * (eff - 1 - len(days)) + post * (n - eff + 1)) / n
    path = rx.meeting_path(pd.Timestamp("2025-10-10"), {pd.Period("2025-10", "M"): A}, pre, realized,
                           _meetings("2025-10-17"), 1)
    assert path[0]["exp_change_bp"] == pytest.approx(-25, abs=1e-9)


def test_chain_two_meetings_with_anchor_month():
    pre, p1, p2 = 5.0, 4.75, 4.50
    implied = {
        pd.Period("2025-03", "M"): _avg(pre, p1, 20, 31),  # meeting 19th
        pd.Period("2025-04", "M"): p1,                     # no meeting: anchor
        pd.Period("2025-05", "M"): _avg(p1, p2, 8, 31),    # meeting 7th
    }
    path = rx.meeting_path(pd.Timestamp("2025-02-28"), implied, pre, None,
                           _meetings("2025-03-19", "2025-05-07"), 2)
    assert [round(p["exp_change_bp"], 6) for p in path] == [-25, -25]


def test_late_month_meeting_uses_next_month_contract():
    pre, post = 2.40, 2.15
    # decision on the 29th -> 2 post-meeting days in July, too few to solve reliably
    implied = {pd.Period("2019-07", "M"): _avg(pre, post, 30, 31) + 0.02,  # noisy
               pd.Period("2019-08", "M"): post}
    path = rx.meeting_path(pd.Timestamp("2019-07-15"), implied, pre, None, _meetings("2019-07-29"), 1)
    assert path[0]["method"] == "next_month_contract"
    assert path[0]["exp_change_bp"] == pytest.approx(-25, abs=1e-9)


def test_past_meetings_ignored():
    implied = {pd.Period("2024-09", "M"): 5.0}
    path = rx.meeting_path(pd.Timestamp("2024-09-20"), implied, 5.0, None, _meetings("2024-09-18"), 1)
    assert path == []


def test_futures_symbol_decade_resolution():
    from bdc.ingest.futures import _contract_month
    t = pd.Timestamp("2019-12-20")
    assert _contract_month("ZQZ9", t) == pd.Period("2019-12", "M")
    assert _contract_month("ZQF0", t) == pd.Period("2020-01", "M")
    assert _contract_month("SR3H1", t) == pd.Period("2021-03", "M")
    assert _contract_month("ZQZ24", t) == pd.Period("2024-12", "M")
    assert _contract_month("ZQZ9-ZQF0", t) is None
