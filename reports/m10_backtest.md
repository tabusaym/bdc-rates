# M10: backtest with costs, and the one-shot 2025-26 holdout

Run 2026-12-09.

- **Development sample** (2013-03 to 2024-12) from commit `dd1ddbc`. That commit froze the
  code.
- **Holdout** (2025-01 to 2026-12-09) run once, from that same commit, with no changes.
- **Rebuild:**

  ```
  python scripts/m10_backtest.py
  python scripts/m10_backtest.py --holdout
  ```

- **Outputs:** in `reports/m10/` (summary, by year, by rate regime, daily returns) and the
  figures `reports/figures/m10_backtest_{dev,holdout}.png`.

## Design

**Timing:**

- **Signal:** monthly, on the last trading day. Each signal is the latest weekly value, built
  only from data known before its own date.
- **Execution:** at the next day's close.
- **Holding:** buy and hold until the next execution day.

**Universe:** credit BDCs with a 60-day median dollar volume of at least $1M.

**Versions:**

- **A (primary):** long the best tercile, short the same dollars of BIZD.
- **B:** long the best tercile, short the worst.

**Costs:**

- 15 bp half spread plus 5 bp slippage on every dollar traded.
- 6 bp for the BIZD hedge.
- 100 bp a year borrow on short dollars.
- A stress run at 2x costs.

**Signals (all pre-registered in the handoff, no fitted parameters, so no walk-forward refit
is needed):**

- Forward coverage, long high.
- Its 1-month change, long improving.
- The rate-implied coverage change (forward minus current), long least damaged.
- Current coverage.
- The naive widest discount, the benchmark that the model has to beat.

Coverage signals start in mid-2015, when enough names have a coverage value. Terciles hold
about 6 names in 2015-2024 and about 12 in 2025-26.

## Development sample 2013-2024 (net of costs)

| Strategy | Ann. return | Vol | Sharpe | Max DD | Alpha/yr (t) vs BIZD, HYG, BKLN, SPY |
| --- | --- | --- | --- | --- | --- |
| EW credit BDCs, long only | 8.1% | 21.0% | 0.48 | -59% | -0.4% (-0.5) |
| BIZD | 8.1% | 20.1% | 0.49 | -55% | |
| EW credit BDCs - BIZD | -0.9% | 6.0% | -0.13 | -16% | -1.4% (-2.0) |
| **Naive widest discount, A** | **+3.9%** | 9.4% | **0.45** | -17% | +2.5% (1.4) |
| Naive widest discount, A, 2x costs | +2.0% | 9.4% | 0.26 | -22% | +0.7% (0.4) |
| Naive widest discount, B | +4.1% | 11.2% | 0.41 | -22% | +2.9% (1.2) |
| Forward coverage, A | -3.7% | 9.6% | -0.34 | -30% | -4.5% (-1.8) |
| Forward coverage, B | -1.6% | 12.3% | -0.07 | -38% | -1.1% (-0.3) |
| Coverage change 1m, A | -4.7% | 9.5% | -0.46 | -37% | -5.6% (-3.9) |
| Rate-implied coverage change, A | -4.1% | 10.3% | -0.35 | -34% | -4.8% (-2.1) |
| Current coverage, A | -3.3% | 9.0% | -0.33 | -33% | -4.1% (-2.0) |

- **No coverage signal makes money.** All are negative after costs. Long-high-coverage
  portfolios hold the premium names (narrow discounts), so the signal is largely the reverse
  of the discount trade. It also loses in hiking and holding regimes. It only works in cutting
  regimes (+9.5% a year in version A, +23% in B), which is 2019-20 and 2024 in this sample.
  The coverage-change signal also turns over 136% a month, and costs eat it.
- **The naive discount strategy is the best thing here, and it is not significant.**
  - Sharpe 0.45 over 12 years, so t ≈ 1.6. Alpha t = 1.4.
  - It halves at 2x costs.
  - About half the gain is the 2020 COVID rebound (+19.5% that year). Excluding Mar-Dec 2020
    it earns 2.4% a year, Sharpe 0.37.
  - In M9 the discount did not predict hedged returns at the 1-6 month horizon either.

## Holdout 2025-01 to 2026-12 (24 months, run once)

| Strategy | Ann. return | Sharpe | Max DD | Alpha/yr (t) |
| --- | --- | --- | --- | --- |
| EW credit BDCs, long only | -11.1% | -0.50 | -25% | -3.5% (-1.2) |
| BIZD | -7.2% | -0.28 | -23% | |
| EW credit BDCs - BIZD | -5.3% | -0.99 | -12% | -4.8% (-1.7) |
| Naive widest discount, A | **-8.1%** | -0.88 | -16% | -8.4% (-1.6) |
| Forward coverage, A | -4.0% | -0.60 | -11% | -7.1% (-1.7) |
| Forward coverage, B | +0.5% | 0.10 | -10% | -2.4% (-0.4) |
| Coverage change 1m, A | -8.6% | -1.42 | -17% | -11.0% (-2.6) |
| Rate-implied coverage change, A | -7.2% | -1.04 | -17% | -6.6% (-1.7) |
| Current coverage, A | -5.2% | -0.81 | -12% | -7.5% (-2.7) |
| Current coverage, B | +1.9% | 0.27 | -9% | -5.3% (-1.2) |

- **Every strategy has a negative alpha in the holdout.** The naive discount trade, the only
  one that looked positive in development, lost 8% a year as discounts kept widening through
  the 2025-26 cuts.
- The long/short coverage versions were about flat (+0.5% and +1.9%). That is not
  significant, and they were negative in development.
- Part of the BIZD-hedged losses is the hedge itself: the equal-weighted basket trailed BIZD by
  5% a year, because BIZD is cap-weighted and its larger names held up better.

## Conclusion (M7-M10)

The thesis was that BDC discounts react to rate expectations with a delay because investors do
not work through the NII math. Over 2012-2024, and again in the untouched 2025-26 holdout, the
data do not support a tradeable version of it:

- **Rates:** a small same-week, sector-wide effect. No lag, and no difference by disclosed
  rate sensitivity (M7). No FOMC drift (M8).
- **Dividend cuts:** punished on announcement, but non-cuts at weak-coverage BDCs rally by
  enough to offset. This is consistent with the market pricing cut risk (M8).
- **Forward coverage:** forecasts cuts a little (AUC about 0.59). It does not forecast hedged
  returns or discount changes (M9). It loses money as a strategy before and after 2025 (M10).
- **The naive discount trade:** an insignificant edge in development, mostly from 2020, and a
  loss in the holdout.

Per the handoff's definition of done, no result holds out of sample after costs. **Do not trade
this, and do not pitch it as an alpha source.** The defensible write-up is a rigorous null:

- a survivorship-free, point-in-time BDC dataset;
- pre-registered hypotheses, with 133 regression specs and every backtest variant logged;
- two genuinely interesting findings: discounts close by NAV falling to the price, and the
  cut/relief symmetry;
- a clean holdout test.

**Untested ideas (not pre-registered; each would need its own new holdout):**

- Slow incorporation of credit news (M7: the HYG response keeps building for 12 weeks).
- Coverage as a cutting-regime-only signal.
- A NAV-markdown predictor.
