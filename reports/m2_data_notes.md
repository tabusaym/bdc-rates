# M2: fundamentals point-in-time (2026-12-09)

## Result

| Table | Rows | Coverage | Key columns |
| --- | --- | --- | --- |
| `data/processed/nav_pit.parquet` | 3,227 quarter-ends, 74 BDCs | 2,893 of 2,998 quarters needed for the listed-and-BDC windows (96.5%) | `nav_ps` as originally reported, `known_date`, `nav_source`, `nav_ok` |
| `data/processed/nii_pit.parquet` | 2,278 quarters | 72% of credit-BDC quarters (95%+ since 2023, ~60-70% for 2012-2021) | `nii_ps`, `known_date`, `nii_source`, `nii_ok` |
| `data/processed/dividends_ex.parquet` | 3,903 ex-dates, 67 BDCs | all priced names | raw amount, `irregular` screen |
| `data/processed/dividends.parquet` | same ex-dates + `declared_date`, `declared_kind` | 24% of in-window payments have a declaration date | matched only when the release's record date sits next to the ex-date |
| `data/processed/prices_daily.parquet` | 71 of 74 BDCs | survivors from Yahoo, 17 dead names from Tiingo | see M1 notes |

## How `known_date` is set (the look-ahead rule)

1. Every NAV is tied to its period's **own** 10-Q/10-K. That filing date is the latest the value could have been public.
2. If an earlier **8-K earnings release** printed the same number (within 1 cent) after quarter end, `known_date` moves to the release date. This applies to 42% of NAVs; releases typically beat the 10-Q by days to weeks.
3. `utils/asof_join.py` only uses a value on trading days **strictly after** `known_date` (releases often hit after the close). The function asserts this on every call, and `tests/test_asof_join.py` checks it on the toy cases and on the full price panel.

## Why NAV is parsed from filings and not just taken from XBRL

- Most BDCs did not tag NAV per share in XBRL before 2017-2022, and 15 dead BDCs have no XBRL at all.
- Many XBRL NAVs were first tagged in a *later* filing, already **restated for later reverse splits**. For example, Oaktree's 9/30/2022 NAV shows as 20.38 in XBRL, but the filing at the time printed the pre-split figure. Using those would be look-ahead and the wrong share basis. So an XBRL value is accepted only if it came from the period's own filing. The other 487 periods were re-read from the original filing text.

## Accuracy checks

- Balance-sheet-row parser vs XBRL (own-filing values): **81 of 81** match within 1 cent (validation sample).
- 10-Q NII-per-share parser vs XBRL: **33 of 33** match.
- Filing NAV vs an independently parsed earnings-release NAV for the same period: 94% agree on 1,518 pairs. The disagreements are release-side: releases quote prior-period or prior-year NAVs in comparison tables (`reports/m2_filing_vs_release_disagreements.csv`). Release values are therefore only used to *date* a NAV, never as its value.
- Outlier screen: a NAV more than 35% away from the median of its neighbors (on a split-consistent basis) is flagged. All flags were reviewed and recorded in `config/corporate_actions.yaml`: Firsthand's collapse, pre-IPO per-unit NAVs, a Medley stub period, and reverse splits at listing for CCT, FSKR and CION.
- Spot-check sheet for a human: `reports/m2_spot_checks.md` (ARCC, MAIN, FSK, ACAS, PSEC, with EDGAR links).

## Known gaps and caveats

- **NII coverage is 72%.** The sources, in order: XBRL quarterly from the period's own filing; XBRL year-to-date differences; the 10-Q statement-of-operations row; the 10-Q financial-highlights table (de-cumulated per company when it is year-to-date, which validated 28/28 against XBRL); and 10-K fiscal year minus three quarters. `nii_ok` screens out 67 implausible values. Gaps are mostly 2012-2021 filings whose wording the parsers miss. For M6, use a trailing-four-quarter run rate that tolerates a missing quarter.
- **Dividend declaration dates** cover 24% of payments: those announced inside earnings releases with a record date that matches the ex-date. Regular dividends repeat the same amount for years, so a looser amount-only match would date payments wrongly. M8 needs stand-alone dividend 8-Ks (items 8.01/7.01) for the rest.
- **Split basis.** Per-share data is usually restated for splits before the filing is issued, but not always (GLAD 3/31/2024 was reported pre-split). The M3 discount step must convert NAV to the price's share basis explicitly. Cases are listed in `config/corporate_actions.yaml`.
- Remaining NAV gaps (105 quarters) are mostly Rand (venture), plus a few quarters each for Stellus, Logan Ridge, Alcentra and ACSF.
- Missing prices: Solar Senior (SUNS), Alcentra (ABDC), Harris & Harris.

## Reproduce

```
python scripts/fetch_docs.py            # earnings releases (8-K item 2.02)
python scripts/fetch_periodic_docs.py   # 10-Q/10-K for periods without own-filing XBRL
python scripts/fetch_restated_docs.py
python scripts/parse_releases.py
python scripts/parse_periodic.py
python scripts/fetch_nii_gap_docs.py
python scripts/build_nav.py && python scripts/build_dividends.py && python scripts/build_dividend_declarations.py
python scripts/build_nii.py
python scripts/m2_checks.py
pytest
```
