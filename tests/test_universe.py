"""Integrity checks on the built universe (run after scripts/build_universe.py)."""
import pandas as pd
import pytest

from bdc.utils.paths import PROCESSED

pytestmark = pytest.mark.skipif(not (PROCESSED / "universe.parquet").exists(), reason="universe not built")


def test_ticker_spells_do_not_overlap_within_company():
    th = pd.read_parquet(PROCESSED / "ticker_history.parquet").sort_values(["cik", "start"])
    for _, g in th.groupby("cik"):
        ends = g.end.fillna(pd.Timestamp.max).iloc[:-1].values
        starts = g.start.iloc[1:].values
        assert (starts >= ends).all()


def test_dead_names_have_delisting_date_and_are_kept():
    u = pd.read_parquet(PROCESSED / "universe.parquet")
    dead = u[u.dead]
    assert len(dead) >= 15, "survivorship: dead BDCs must stay in the universe"
    assert dead.delisted.notna().all()


def test_prices_only_inside_company_windows():
    p = pd.read_parquet(PROCESSED / "prices_daily.parquet", columns=["cik", "date", "in_window"])
    u = pd.read_parquet(PROCESSED / "universe.parquet").set_index("cik")
    w = p[p.in_window].groupby("cik").date.agg(["min", "max"]).join(u[["listed", "delisted", "bdc_start", "bdc_end"]])
    assert (w["min"] >= w.listed).all()
    assert ((w["max"] <= w.delisted) | w.delisted.isna()).all()
    assert ((w["max"] <= w.bdc_end) | w.bdc_end.isna()).all()
    assert ((w["min"] >= w.bdc_start) | w.bdc_start.isna()).all()
