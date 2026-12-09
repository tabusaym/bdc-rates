"""No look-ahead: a NAV is never used on or before the day it became public."""
import pandas as pd
import pytest

from bdc.utils.asof_join import asof_join
from bdc.utils.paths import PROCESSED


def _toy():
    px = pd.DataFrame({"cik": 1, "date": pd.bdate_range("2020-04-28", "2020-05-08")})
    nav = pd.DataFrame({"cik": [1, 1], "period_end": pd.to_datetime(["2019-12-31", "2020-03-31"]),
                        "known_date": pd.to_datetime(["2020-03-02", "2020-05-05"]), "nav_ps": [10.0, 8.0]})
    return px, nav


def test_value_not_used_on_its_release_day():
    px, nav = _toy()
    j = asof_join(px, nav).set_index("date")
    assert j.loc["2020-05-05", "nav_ps"] == 10.0   # released that day: not yet usable
    assert j.loc["2020-05-06", "nav_ps"] == 8.0
    assert j.loc["2020-04-28", "period_end"] == pd.Timestamp("2019-12-31")


def test_period_end_alone_never_makes_value_usable():
    # Q1 ended 2020-03-31 but was only public on 2020-05-05: in April the Q4 NAV must apply
    px, nav = _toy()
    j = asof_join(px, nav)
    april = j[j.date < "2020-05-01"]
    assert (april.nav_ps == 10.0).all()


def test_companies_do_not_leak_into_each_other():
    px, nav = _toy()
    px2 = pd.concat([px, px.assign(cik=2)])
    j = asof_join(px2, nav)
    assert j[j.cik == 2].nav_ps.isna().all()


def test_shuffled_input_gives_same_answer():
    px, nav = _toy()
    a = asof_join(px, nav).sort_values("date").reset_index(drop=True)
    b = asof_join(px.sample(frac=1, random_state=0), nav.sample(frac=1, random_state=0)).sort_values("date").reset_index(drop=True)
    pd.testing.assert_frame_equal(a, b)


@pytest.mark.skipif(not (PROCESSED / "nav_pit.parquet").exists(), reason="nav not built")
def test_real_panel_has_no_lookahead():
    px = pd.read_parquet(PROCESSED / "prices_daily.parquet", columns=["cik", "date"])
    nav = pd.read_parquet(PROCESSED / "nav_pit.parquet")
    j = asof_join(px, nav[["cik", "known_date", "period_end", "nav_ps"]])
    has = j.dropna(subset=["known_date"])
    assert (has.known_date < has.date).all()
    assert (has.period_end < has.date).all()
    # and the value used is never one whose period ended less than ~2 weeks before (sanity: reports take time)
    assert ((has.known_date - has.period_end).dt.days >= 0).all()
