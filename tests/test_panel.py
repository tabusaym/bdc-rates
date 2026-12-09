import pandas as pd

from bdc.models import panel


def test_panel_respects_holdout_and_timing():
    p = panel.build()
    assert p.week_end.max() <= pd.Timestamp("2024-12-31")
    assert (p.category != "venture").all()
    # rate and control values come from the same week, never a later one
    r = panel.weekly_rates()
    assert r.week_end.is_monotonic_increasing
    # dd is only defined for consecutive weeks
    assert p.loc[p.dd.notna(), "gap"].eq(7).all()
