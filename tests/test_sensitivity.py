import math

import pandas as pd
import pytest

from bdc.features.sensitivity import (SensCurve, asof, coverage, forward_nii, forward_nii_linear,
                                      nii_rate_beta)
from bdc.features.sensitivity_collect import cover_shares, extract_item7a
from bdc.features.sensitivity_parse import (floor_buckets_avg, parse_num, parse_prose, parse_shock,
                                            parse_table, resolve_unit, validate)

# ---------------------------------------------------------------- parsing

BXSL = """Based on our balance sheet ... (dollar amounts in thousands):
Interest Income | Interest Expense | Net Income (1)
Up 300 basis points | 379,020 | (79,415) | 299,605
Up 200 basis points | 252,681 | (52,944) | 199,737
Up 100 basis points | 126,340 | (26,472) | 99,868
Down 100 basis points | (126,340) | 26,472 | (99,868)
Down 200 basis points | (252,461) | 52,944 | (199,517)
(1)Excludes the impact of incentive fees.
We may in the future hedge against interest rate fluctuations.
"""

MAIN = """Basis Point Change | Increase (Decrease) in Interest Income | (Increase) Decrease in Interest Expense | Increase (Decrease) in Net Investment Income from the External Investment Manager (1) | Increase (Decrease) in Net Investment Income | Increase (Decrease) in Net Investment Income per Share
(dollars in thousands, except per share amounts)
(100) | (22,941) | 5,180 | (513) | (18,274) | (0.20)
(50) | (11,470) | 2,590 | (256) | (9,136) | (0.10)
50 | 11,231 | (2,590) | 250 | 8,891 | 0.10
100 | 22,341 | (5,180) | 498 | 17,659 | 0.20
The hypothetical results assume no changes.
"""

OCSL = """($ in thousands) Basis point increase | Increase in Interest Income | (Increase) in Interest Expense | Net increase in net assets resulting from operations
200 | 53,072 | (29,700) | 23,372
100 | 26,523 | (14,850) | 11,673
101
($ in thousands) Basis point decrease | (Decrease) in Interest Income | Decrease in Interest Expense | Net (decrease) in net assets resulting from operations
100 | (26,523) | 14,850 | (11,673)
200 | (53,033) | 29,700 | (23,333)
We regularly measure exposure to interest rate risk.
"""

ARCC_TWO_TABLES = """(in millions) | Interest | Interest | Net
Basis Point Change | Income | Expense | Income
Up 100 basis points | (14.3 | 6.6 | (20.9
Down 100 basis points | 5.6 | (1.4 | 7.0
Based on our December 31, 2012 balance sheet, the following table shows the annual impact:
(in millions) | Interest | Interest | Net
Basis Point Change | Income | Expense | Income
Up 100 basis points | (14.8 | 3.0 | (17.8
Down 100 basis points | 5.8 | (0.6 | 6.4
"""

FSK_LEVELS = """LIBOR Basis Point Change | Interest Income | Interest Expense | Net Interest Income
Down 35 basis points | 148,478 | (11,108 | 137,370
Up 100 basis points | 149,137 | (16,939 | 132,198
Up 200 basis points | 158,396 | (21,259 | 137,136
"""

FLOOR_DIST = """Rows before: some 1% | 2 | 3 text
following table shows the change in interest rates
"""


def test_parse_num_and_shock():
    assert parse_num("(6,301") == -6301
    assert parse_num("1,250") == 1250
    assert parse_num("—") == 0
    assert parse_num("(0.08") == -0.08
    assert parse_num("abc") is None
    assert parse_shock("Up 300 basis points") == 300
    assert parse_shock("Down 25 basis points") == -25
    assert parse_shock("(50)") == -50
    assert parse_shock("100") == 100
    assert parse_shock("100", default_sign=-1) == -100
    assert parse_shock("Up 1%") == 100
    assert parse_shock("Total") is None


def test_bxsl_table_and_expense_sign():
    t = parse_table(BXSL)
    assert [r["shock_bp"] for r in t.rows] == [300, 200, 100, -100, -200]
    up = t.rows[2]
    assert up["net"] == 99868 and up["income"] == 126340
    assert up["expense"] == 26472  # normalised: + means expense rises
    assert t.unit_mult == 1.0 and t.kind == "change"
    assert validate(t) == []


def test_main_skips_external_manager_column_and_reads_per_share():
    t = parse_table(MAIN)
    r = {x["shock_bp"]: x for x in t.rows}
    assert r[100]["net"] == 17659 and r[100]["nii_ps"] == 0.20
    assert "net_after_fees" not in r[100]
    assert r[-100]["expense"] == -5180  # expense falls when rates fall
    assert t.unit_mult == 1.0


def test_ocsl_split_increase_decrease_tables():
    t = parse_table(OCSL)
    assert sorted(x["shock_bp"] for x in t.rows) == [-200, -100, 100, 200]
    r = {x["shock_bp"]: x for x in t.rows}
    assert r[-100]["net"] == -11673


def test_first_of_two_comparative_tables_only():
    t = parse_table(ARCC_TWO_TABLES)
    assert len(t.rows) == 2
    assert t.rows[0]["net"] == -20.9  # floors: NII falls when rates rise from near zero
    assert t.unit_mult == 1000.0


def test_level_tables_are_flagged():
    t = parse_table(FSK_LEVELS)
    assert t.kind == "level"
    assert "level_table" in validate(t)


def test_resolve_unit_catches_misstated_millions():
    # OBDC 2023: header says '$ in millions' but +100 bp income is 110,916 (thousands)
    u, note = resolve_unit(1000.0, 110_916, 389_732_868)
    assert u == 1.0 and note == "unit_corrected"
    # stated unit that checks out is kept
    assert resolve_unit(1000.0, 93.0, 426_000_000) == (1000.0, "")
    # missing unit falls back to the company's previous one when plausible
    assert resolve_unit(float("nan"), 26_523, 77_000_000, fallback=1.0) == (1.0, "unit_from_prior")


def test_prose_facts():
    txt = ("As of September 30, 2026, 97.6% of our debt investments based on fair value in our portfolio bore "
           "interest at floating rates, with 100.0% of these subject to interest rate floors. "
           "As of September 30, 2026 and 2025, the weighted average floor on loans subject to floating interest "
           "rates was 0.75% and 0.78%, respectively. As of September 30, 2026, 69% of our debt obligations bore "
           "interest at fixed rates.")
    p = parse_prose(txt)
    assert p["pct_floating_assets"] == 97.6
    assert p["pct_floating_with_floor"] == 100.0
    assert p["avg_floor_pct"] == 0.75
    assert p["pct_fixed_debt"] == 69.0


def test_floor_bucket_average():
    txt = ("The composition of our floating rate debt investments by interest rate floor was as follows:\n"
           "($ in thousands) | Fair Value | % of Floating Rate Portfolio\n"
           "0% | 100 | 20.0\n"
           ">0% and <1% | 200 | 40.0\n"
           "1% | 200 | 40.0\n"
           "Total Floating Rate Investments | 500 | 100.0\n")
    assert floor_buckets_avg(txt) == pytest.approx(0.2 * 0 + 0.4 * 0.5 + 0.4 * 1.0)


def test_extract_item7a_ignores_toc_and_cross_reference():
    text = ("Item 7A. | Quantitative and Qualitative Disclosures About Market Risk | 67\nItem 8. | Financial\n"
            "risk factor ... see Item 7A. Quantitative and Qualitative Disclosures about Market Risk.\n"
            "interest rate interest rate interest rate interest rate\n"
            "Item 7A. Quantitative and Qualitative Disclosures about Market Risk\n"
            "Up 100 basis points | 1 | 1 | 1\n" + "We are subject to financial market risks.\n" * 40 +
            "Item 8. Consolidated Financial Statements and Supplementary Data\n")
    sec = extract_item7a(text)
    assert sec.startswith("Quantitative") and "Up 100 basis points" in sec and "risk factor" not in sec


def test_cover_shares():
    t = ("Indicate the number of shares outstanding of each of the issuer's classes of common stock.\n"
         "Class | Outstanding at August 4, 2011\nCommon stock, $0.001 par value | 205,129,966\n")
    assert cover_shares(t) == 205_129_966
    t2 = "The number of shares of the Registrant's common stock, $.01 par value per share, outstanding at August 2, 2022 was 80,993,977."
    assert cover_shares(t2) == 80_993_977


# ---------------------------------------------------------------- formulas

def curve():
    # floors make the downside flatter than the upside
    return SensCurve.from_rows([-200, -100, 100, 200], [-0.20, -0.15, 0.20, 0.40])


def test_curve_interpolation_and_extrapolation():
    c = curve()
    assert c(0) == 0
    assert c(50) == pytest.approx(0.10)
    assert c(-50) == pytest.approx(-0.075)
    assert c(-300, "flat") == pytest.approx(-0.20)
    assert c(-300, "linear") == pytest.approx(-0.25)
    assert math.isnan(c(300, "nan"))


def test_forward_nii_reads_curve_relative_to_base_rate():
    c = curve()
    # table as of a quarter-end with base 4.0%; today 3.5%; market prices 3.0% in 12 months
    nii = forward_nii(2.00, c, r_base=4.0, r_now=3.5, r_fwd=3.0)
    # dNII(-100) - dNII(-50) = -0.15 - (-0.075)
    assert nii == pytest.approx(2.00 - 0.075)
    # no change in rates => run-rate NII
    assert forward_nii(2.00, c, 4.0, 3.5, 3.5) == pytest.approx(2.00)


def test_forward_nii_linear_with_floor():
    # S = +0.20 per +100 bp; floor 1%: a cut from 1.5% to 0.5% only bites down to 1%
    assert forward_nii_linear(2.0, 0.20, r_now=1.5, r_fwd=0.5, floor=1.0) == pytest.approx(2.0 - 0.10)
    assert forward_nii_linear(2.0, 0.20, r_now=4.0, r_fwd=3.0) == pytest.approx(1.80)


def test_coverage_and_beta():
    assert coverage(1.80, 2.00) == pytest.approx(0.9)
    assert math.isnan(coverage(1.8, 0))
    assert nii_rate_beta(0.20, 2.0) == pytest.approx(0.10)


def test_asof_uses_only_filings_public_before_the_date():
    fil = pd.DataFrame({
        "ticker": ["X", "X", "X"],
        "accession": ["a1", "a2", "a3"],
        "filed": pd.to_datetime(["2024-02-20", "2024-05-06", "2024-08-05"]),
        "n_rows": [6, 0, 6],
        "qc": ["", "refers_to_prior", ""],
    })
    assert asof(fil, "X", "2024-02-20", lag_days=1) is None  # filed that day: not yet usable
    assert asof(fil, "X", "2024-02-21").accession == "a1"
    assert asof(fil, "X", "2024-07-01").accession == "a1"  # 'no material change' filing carries a1 forward
    assert asof(fil, "X", "2024-08-06").accession == "a3"
