import pandas as pd
import pytest

from bdc.features.coverage import build, regular_dividends, split_factor

T = pd.Timestamp


def _inputs(split=False):
    dates = pd.DataFrame({"cik": [1] * 3, "date": [T("2024-05-03"), T("2024-05-10"), T("2024-08-09")]})
    nii = pd.DataFrame({"cik": [1, 1], "period_end": [T("2024-03-31"), T("2024-06-30")],
                        "nii_ps": [0.50, 0.40], "nii_ok": [True, True],
                        "filed_date": [T("2024-05-06"), T("2024-08-05")],
                        "known_date": [T("2024-05-06"), T("2024-08-05")]})
    div = pd.DataFrame({"cik": [1] * 4,
                        "ex_date": [T("2023-09-15"), T("2023-12-15"), T("2024-03-15"), T("2024-06-14")],
                        "div_raw": [0.45, 0.45, 0.45, 0.45], "irregular": [False] * 4,
                        "declared_kind": [None] * 4, "declared_date": [pd.NaT] * 4})
    rates = pd.DataFrame({"date": pd.date_range("2024-01-01", "2024-09-30", freq="D")})
    rates["r_now"] = 5.0
    rates.loc[rates.date >= T("2024-08-01"), "r_now"] = 4.5
    rates["implied_12m"] = rates.r_now - 1.0
    fil = pd.DataFrame({"ticker": ["X"], "cik": [1], "accession": ["a1"], "filed": [T("2024-05-06")],
                        "period_end": [T("2024-03-31")], "n_rows": [2], "qc": [""], "pct_basis": [None]})
    rows = pd.DataFrame({"accession": ["a1", "a1"], "shock_bp": [-100, 100], "net_ps": [-0.20, 0.20]})
    splits = pd.DataFrame({"cik": [1], "date": [T("2024-07-01")], "split_ratio": [0.5]}) if split else \
        pd.DataFrame({"cik": pd.Series([], dtype=int), "date": pd.Series([], dtype="datetime64[ns]"), "split_ratio": []})
    return dates, nii, div, rates, rows, fil, splits


def test_no_lookahead_and_forward_coverage():
    o = build(*_inputs()).set_index("date")
    # 2024-05-03: NII (known 05-06) and the 7A table (filed 05-06) are not public yet
    assert pd.isna(o.loc[T("2024-05-03"), "nii_run_ps"])
    assert pd.isna(o.loc[T("2024-05-03"), "nii_fwd_ps"])
    r = o.loc[T("2024-05-10")]
    assert r.nii_run_ps == pytest.approx(2.00)
    assert r.div_annual_ps == pytest.approx(1.80)
    assert r.cov_now == pytest.approx(2.00 / 1.80)
    # base 5.0 = now; market prices 4.0 -> read the table at -100 bp
    assert r.nii_fwd_ps == pytest.approx(1.80)
    assert r.cov_fwd == pytest.approx(1.0)
    assert r.d_cov == pytest.approx(1.0 - 2.0 / 1.8)


def test_shock_is_measured_from_the_tables_base_rate():
    r = build(*_inputs()).set_index("date").loc[T("2024-08-09")]
    # NII now 0.40*4; rates already fell 50 bp since the table, forward 3.5 => -150 bp (flat beyond -100)
    assert r.shock_now_bp == pytest.approx(-50)
    assert r.shock_fwd_bp == pytest.approx(-150)
    assert r.nii_fwd_ps == pytest.approx(1.60 + (-0.20) - (-0.10))
    assert r.extrapolated


def test_reverse_split_moves_old_per_share_figures_to_todays_basis():
    r = build(*_inputs(split=True)).set_index("date").loc[T("2024-08-09")]
    # 1-for-2 reverse split on 2024-07-01: the May table and the June dividend double
    assert r.div_annual_ps == pytest.approx(3.60)
    assert r.nii_fwd_ps == pytest.approx(1.60 + 2 * (-0.20 + 0.10))
    assert split_factor(_inputs(split=True)[-1], 1, T("2024-05-06"), T("2024-08-09")) == 0.5


def test_percent_only_tables_scale_run_rate_nii():
    dates, nii, div, rates, rows, fil, splits = _inputs()
    fil["pct_basis"] = "nii"
    rows = pd.DataFrame({"accession": ["a1", "a1"], "shock_bp": [-100, 100], "pct": [-10.0, 10.0]})
    r = build(dates, nii, div, rates, rows, fil, splits).set_index("date").loc[T("2024-05-10")]
    assert r.method == "pct"
    assert r.nii_fwd_ps == pytest.approx(2.00 * 0.90)


def test_regular_dividends_monthly_and_named_regular_override():
    div = pd.DataFrame({"cik": [2] * 4, "ex_date": pd.date_range("2024-01-15", periods=4, freq="MS") + pd.Timedelta(days=14),
                        "div_raw": [0.25, 0.25, 0.10, 0.25], "irregular": [False, False, False, True],
                        "declared_kind": [None, None, "special", "monthly"], "declared_date": [pd.NaT] * 4})
    d = regular_dividends(div)
    assert list(d.div_raw) == [0.25, 0.25, 0.25]  # special dropped, flagged-but-named-monthly kept
    assert d.per_year.iloc[-1] == 12
    assert d.div_annual_ps.iloc[-1] == pytest.approx(3.0)
