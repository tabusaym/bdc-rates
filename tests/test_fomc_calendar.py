import pandas as pd

from bdc.utils import fomc


def test_calendar_counts_and_unscheduled():
    m = fomc.load(include_all=True)
    sched = m[m.kind == "scheduled"]
    per_year = sched.groupby(sched.decision.dt.year).size()
    assert (per_year.drop(2020) == 8).all() and per_year[2020] == 7  # 2020-03-17/18 cancelled
    uns = set(m.loc[m.kind == "unscheduled", "decision"].dt.strftime("%Y-%m-%d"))
    assert {"2020-03-03", "2020-03-15", "2019-10-11"} <= uns
    assert m.decision.is_monotonic_increasing


def test_rate_setting_filter():
    m = fomc.load()
    assert "notation_vote" not in set(m.kind) and "cancelled" not in set(m.kind)
    assert not ((m.kind == "unscheduled") & ~m.statement).any()


def test_unscheduled_unknown_before_it_happens():
    before = fomc.scheduled_as_of(pd.Timestamp("2020-03-02"))
    assert pd.Timestamp("2020-03-03") not in set(before.decision)
    assert pd.Timestamp("2020-03-18") in set(before.decision)  # cancelled one still expected
    after = fomc.scheduled_as_of(pd.Timestamp("2020-03-16"))
    assert pd.Timestamp("2020-03-15") in set(after.decision)
    assert pd.Timestamp("2020-03-18") not in set(after.decision)


def test_sunday_decision_reacts_monday():
    m = fomc.load()
    r = m.loc[m.decision == pd.Timestamp("2020-03-15"), "reaction_date"].iloc[0]
    assert r == pd.Timestamp("2020-03-16")
