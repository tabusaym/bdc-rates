"""Discount panel: split basis and point-in-time checks on the built data."""
import pandas as pd
import pytest

from bdc.utils.paths import PROCESSED

pytestmark = pytest.mark.skipif(not (PROCESSED / "discount_daily.parquet").exists(), reason="panel not built")


@pytest.fixture(scope="module")
def d():
    return pd.read_parquet(PROCESSED / "discount_daily.parquet")


def test_nav_used_only_after_public(d):
    x = d.dropna(subset=["known_date"])
    assert (x.known_date < x.date).all()


def test_reverse_split_does_not_create_fake_premium(d):
    # Portman Ridge 1-for-10 reverse split (Aug 2021): discount must be continuous across it
    g = d[(d.cik == 1372807) & d.date.between("2021-08-15", "2021-09-15")].set_index("date").discount
    assert g.abs().max() < 0.6
    assert g.diff().abs().max() < 0.15


def test_discount_definition(d):
    x = d.dropna(subset=["discount"]).sample(1000, random_state=0)
    recomputed = x.close_raw / (x.nav_ps / x.nav_split_adj) - 1
    assert ((recomputed - x.discount).abs() < 1e-9).all()


def test_credit_bdc_discounts_in_plausible_range(d):
    x = d[(d.category == "credit")].discount.dropna()
    assert x.between(-0.95, 1.5).all()
    assert -0.3 < x.median() < 0.1
