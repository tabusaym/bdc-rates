# M3: discount panel and Stage 0 (2026-12-09)

## Panels

| File | Rows | Notes |
| --- | --- | --- |
| `data/processed/discount_daily.parquet` | 176,672 (98% with a discount) | 71 BDCs, listed-and-BDC windows only |
| `data/processed/discount_weekly.parquet` | 36,716 | last trading day of each week; aligned on `week_end` (Friday) |

Definition: `discount = close_raw / NAV* - 1`. `NAV*` is the latest NAV with
`known_date < t` (strict), converted to the price's share basis for any split
between the NAV's filing date and `t` (`nav_split_adj`). Also stored:
`nav_age_days` (days since NAV became public), `nav_staleness_days` (days since
the valuation date), dollar volume and 60-day median ADV, weekly discount change
`d_discount`, weekly total return `ret_tr_w`, and `nav_changed` (a new NAV
arrived that week, so the discount change mixes price and NAV news).

Venture-equity BDCs are kept in the panel but tagged `category = venture`, and
Stage 0 excludes them.

## Stage 0 (descriptive only, not a test)

![Discount vs rates](figures/stage0_discount_vs_rates.png)

| Episode | Median discount before | Trough | At end |
| --- | --- | --- | --- |
| 2015-16 energy / HY selloff | -5% | -31% | -27% |
| 2020 COVID | -5% | -60% | -46% |
| 2022-23 Fed hikes | -5% | -23% | -8% |
| 2024-25 Fed cuts | -4% | -22% | -19% |

Now (Dec 2026): median -36%, 10th percentile -57%, 90th percentile -2%.

What the picture suggests, to be tested in M7 and not before:

- Discounts were near NAV through the 2022-23 hikes once the initial risk-off passed,
  and widened steadily after cuts began in Sept 2024. That direction fits the
  earnings channel in the thesis (cuts lower BDC NII).
- The Baa-Treasury credit spread stayed low (about 1.5-1.8%) while BDC discounts
  widened in 2025-26. So the widening is not a broad credit selloff, which matters
  for separating the rate channel from the credit channel. It may also be
  private-credit-specific stress (defaults, software loans), which the rate story
  alone does not capture.
- The cross-section is wide (10th to 90th percentile often 40-60 points apart),
  consistent with the "tier one near NAV, tier two at 60-70 cents" bifurcation.
- Dividend decreases (screen) rose to 46% / 50% / 68% of credit BDCs in 2024 /
  2025 / 2026, vs 25-35% in typical years
  (![](figures/stage0_dividend_decreases.png)). The screen also catches the end of
  supplemental dividends; proper cut events with declaration dates come in M8.

## Caveats

- FRED's ICE HY OAS series is truncated to about 3 years, so the Stage 0 chart uses
  Baa-10Y (BAA10Y) as the long-history credit spread. M5 owns the real controls.
- Single-name extremes are real but worth knowing: the March 2020 discounts of -60% to
  -90%, the 2026 deep discounts (PSEC, BCIC, ICMB, AFCG at -60% to -78%), and
  premiums of +60% to +130% (MAIN, HTGC, TCAP 2013, NEWT 2021, CSWC).
- Equal-weighted only; cap-weighting needs shares outstanding (next pass).

## Reproduce

```
python scripts/build_discount.py
python scripts/stage0_charts.py
pytest tests/test_discount.py
```
