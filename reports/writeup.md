# Do BDC Discounts Lag Rate Expectations? A Pre-Registered Test

December 2026. Detailed reports: [M7](m7_gate.md), [M8-M9](m8_m9_gate.md), [M10](m10_backtest.md). Every run is logged in [spec_log.csv](spec_log.csv).

## Summary

The question was whether BDC discounts to NAV react slowly to changes in expected interest rates, slowly enough to trade on. They do not. We tested 62 credit BDCs over 2012-2024, including names that later died or merged, and then ran an untouched 2025-26 holdout. None of the six pre-registered hypotheses produced a tradeable edge after costs.

- **Rates matter, but only a little, and only in the same week.** A 1-point drop in the 12-month implied policy rate widens discounts by about 1.7 points of NAV. The effect is gone the next week, and BDCs with more disclosed rate sensitivity react no more than the rest.
- **The market prices dividend-cut risk.** A cut costs about 6% on announcement, even when weak coverage made it predictable. Weak-coverage BDCs that did not cut rallied 0.8%, and the two reactions net to roughly zero.
- **Coverage does not predict returns.** Forward coverage forecasts cuts modestly (out-of-sample AUC about 0.59). It does not forecast hedged returns, and every coverage strategy lost money both before and during the holdout.

Two findings are worth keeping:

1. Wide discounts close because NAV falls toward the price, not because the price rises.
2. Discounts under-react to credit news, not to rate news. This was not pre-registered.

## Hypotheses and results

| # | Hypothesis | Result |
| --- | --- | --- |
| H1 | Falling rate expectations widen discounts | Weak yes: small, same-week, sector-wide |
| H2 | Larger effect for more rate-sensitive BDCs | No |
| H3 | Part of the response arrives weeks later | No |
| H4 | Cuts move discounts even when predictable | Cuts are punished, but consistent with efficient pricing |
| H5 | Forward coverage predicts discount changes and cuts | Predicts cuts a little; does not predict returns |
| H6 | A hedged strategy earns alpha after costs | No; every strategy is negative in the holdout |

## Data

All data comes from free public sources: SEC EDGAR, Yahoo, Tiingo, FRED and Databento (CME futures). Every row carries the date it became public.

- **Universe:** 74 listed BDCs from historical EDGAR filings, 20 of them dead.
- **NAV:** point-in-time NAV taken from each period's own filing, covering 97% of quarters.
- **NII:** NII per share for 72% of quarters.
- **Rate sensitivity:** Item 7A tables parsed from 2,284 filings.
- **Dividend cuts:** 49 hand-reviewed cuts, each dated by its EDGAR declaration.

## Guardrails

- Every as-of join uses `known_date < t`, and a test enforces it.
- The 2025+ holdout was untouched until one final run from frozen commit dd1ddbc.
- All 169 runs are logged, including the failures.
- Standard errors are Driscoll-Kraay.
- Backtests include realistic costs, a $1M ADV filter and a 2x cost stress.

## Key results

![Local projections](figures/m7_local_projections.png)

| Dividend-cut event group | n | CAR day -1 to +1 |
| --- | --- | --- |
| All cuts | 47 | -6.0% (t=-5.0) |
| Predicted (forward coverage < 1) | 18 | -5.6% (t=-3.8) |
| Surprise | 14 | -6.8% (t=-4.2) |
| Placebo: weak coverage, no cut | 182 | +0.8% (t=2.9) |

![Dividend cut CARs](figures/m8_dividend_cut_car.png)

Backtest results are annualized and net of costs, BIZD-hedged:

| Strategy | 2013-2024 | Holdout 2025-26 |
| --- | --- | --- |
| Naive widest discount | +3.9% (Sharpe 0.45, alpha t=1.4) | -8.1% |
| Forward coverage | -3.7% | -4.0% |
| 1-month coverage change | -4.7% | -8.6% |
| Rate-implied coverage change | -4.1% | -7.2% |
| Current coverage | -3.3% | -5.2% |

## Limits and next steps

**Limits:**

- The samples are small: 47 cuts and a 24-month holdout.
- Forward coverage exists for only 60% of BDC-months.
- Some cut announcements are dated by the 10-Q, so a few dates may be a day or two late.
- The holdout is now spent.

**Next steps:**

- Pre-register a test of credit-news under-reaction, with a new holdout.
- Rebuild NAV at the loan level from schedules of investments, to test whether discounts lead NAV markdowns.
- Revisit coverage in cutting regimes once new cycles exist.
