# M8-M9 gate: do investors ignore the NII math? (H4, H5)

Run 2026-12-09. Sample 2012-2024; the 2025-26 holdout (26 more cut events) is untouched.
Rebuild:

```
python scripts/build_cut_events.py
python scripts/m8_fomc.py
python scripts/m8_cuts.py
python scripts/m8_cuts.py --placebo
python scripts/m9_predict.py
```

Results are in `reports/m8/`, `reports/m9/` and `reports/spec_log.csv` (38 M8 rows, 29 M9 rows).
Figures: `reports/figures/m8_dividend_cut_car.png` and `m8_fomc_car.png`.

## Dividend-cut events

- **Candidates:** 148 drops of at least 5% in the split-adjusted, annualized regular dividend
  that persist for the next two payments (`src/bdc/events/cuts.py`). Of these, 101 fall in
  2012-2024.
- **Announcement date:** the earliest 8-K, 10-Q or 10-K in the 150 days before the ex-date
  whose text declares the new amount. All 8-K bodies and exhibits in those windows were
  downloaded from EDGAR.
- **Review:**
  - Dropped automatically, 7: the "cut" was only a special or supplemental that stopped.
  - Dropped by hand review, 23: listed with reasons in `config/dividend_cut_review.yaml`.
  - No declaration found, 22.
- **Result: 49 clean cuts in 2012-2024, 47 with enough price history.**
  - Median cut: 25%.
  - Median discount just before: -24%.
  - Announcement source: 29 from 8-Ks, 18 from 10-Q/10-K. For the 10-Q/10-K ones, a press
    release may have come out the same day, so the date could be a little late.
- **Predicted vs surprise:** a cut is "predicted" if the median forward coverage over the 13
  weeks before the announcement was below 1.0. Forward coverage is M6's rate-adjusted forward
  NII divided by the regular dividend, using only data dated before the announcement. The
  split is 18 predicted, 14 surprise, and 15 with no coverage data.

## H4: are predictable cuts still punished? Yes, but this is consistent with efficient pricing

**Abnormal return vs the BDC sector (leave-one-out), SPY and HYG, estimated on days -250 to -30:**

| Group | n | Days -5 to -2 | Days -1 to +1 | Days +2 to +60 | Days -1 to +60 |
| --- | --- | --- | --- | --- | --- |
| All cuts | 47 | +0.8% | **-6.0%** (t=-5.0) | -2.3% | **-8.2%** (t=-3.9) |
| Predicted (fwd coverage < 1) | 18 | +0.1% | **-5.6%** (t=-3.8) | -1.1% | -6.6% (t=-2.7) |
| Surprise (fwd coverage >= 1) | 14 | +1.3% | **-6.8%** (t=-4.2) | -1.7% | -8.5% (t=-2.4) |
| Predicted by current coverage (< 1) | 26 | +0.7% | -5.8% (t=-4.1) | -3.3% | **-9.1%** (t=-5.5) |

- Prices do not drift down before the announcement. A predicted cut still costs about 5.6%
  on the day, almost as much as a surprise cut. Read alone, that looks like H4: the market
  did not price public information.

**The placebo changes that reading.** We also looked at earnings releases from BDCs that
looked just as weak (forward coverage below 1) but did **not** cut within 120 days. Those got
**+0.8%** over days -1 to +1 (n=182, t=2.9). For BDCs with coverage at or above 1, the
same-day reaction was +0.5%.

If the market prices the chance of a cut, then a cut should bring a drop and no cut should
bring a relief rally. That is what happens. At -5.6% for a cut and +0.8% for no cut, the
reactions net to zero when the cut probability is about 13%. In the sample, about 9% of
weak-coverage earnings days led to a cut: 18 cuts out of roughly 200 weak-coverage releases.
**The average reaction across all weak-coverage releases is close to zero**, which is what
efficient pricing implies. There is no evidence that the market systematically ignored the
coverage math.

In the cross-section of the 29 cuts with coverage data, pre-announcement forward coverage does
not explain the size of the announcement reaction (t = -0.9).

## FOMC event study: no significant reaction or drift

The rate surprise is the decision-day change in the 12M implied rate (SD 0.08 pt), and in the
2Y yield as a check. Across 98 meetings in 2012-2024, the mean BDC abnormal return (vs SPY and
HYG) is regressed on the surprise. No horizon from day 0 to day 60 is significant at 5%: the
12M-rate coefficient has t between -1.4 and 1.8, and the 2Y coefficient is n.s. throughout.
FOMC-day rate news does not move BDCs beyond what it does to stocks and high yield, then or
later. This matches M7.

## H5: does forward coverage predict discount changes or returns? No

**Setup:** a monthly panel of credit BDCs, with each month's cross-section the unit of
prediction (week fixed effects) and Driscoll-Kraay errors.

**In sample (2012-2024):**

- **Discount changes over 1, 3 and 6 months:**
  - The discount itself predicts them. Wide discounts narrow: -0.04 points per point of
    discount over 3 months, t=-3.9.
  - Forward coverage, the rate-implied change in coverage, and the 1-month change in coverage
    add nothing (all |t| < 1.4).
- **Sector-hedged returns over 1, 3 and 6 months:** no signal, including the discount, is
  significant. **The discount narrowing comes from NAV falling toward the price, not from the
  price rising.** This is the "price leading NAV" pitfall in the handoff doc. The naive "buy
  the widest discount" signal predicts discount changes but earns nothing.

**Out of sample (expanding window, 9 test years 2016-2024):**

| Target | Discount only: mean monthly rank IC | + coverage signals |
| --- | --- | --- |
| Discount change, 3 months | 0.10 (t=3.0) | 0.09 (t=3.3) |
| Discount change, 6 months | 0.11 (t=1.9) | 0.07 (t=1.3) |
| Sector-hedged return, 1 month | 0.02 (n.s.) | 0.00 (n.s.) |
| Sector-hedged return, 3 months | -0.03 (n.s.) | -0.04 (n.s.) |
| Sector-hedged return, 6 months | 0.02 (n.s.) | -0.02 (n.s.) |

Out-of-sample R2 is at or below zero everywhere. Coverage does not improve on the discount for
any target.

**Cut logit (P(cut within 26 weeks), out-of-sample AUC, expanding window by year):**

| Model | Mean of yearly AUC | Pooled AUC |
| --- | --- | --- |
| Discount only | 0.53 | 0.62 |
| Coverage only (current + rate-implied change) | **0.59** (7 of 9 years > 0.5) | 0.46 |
| Discount + NAV change + yield | 0.57 | 0.66 |
| All of the above | 0.59 | 0.62 |

- Current coverage below 1 does raise cut risk: 9-14% of months see a cut within 6 months,
  vs 2% when coverage is above 1.2.
- Coverage worked in 2022-23, when the discount signal failed (AUC 0.63-0.76 vs 0.13-0.18):
  rising rates lifted NII at BDCs the market had marked down.
- The predictive power is modest and unstable.
- **The rate-implied part (forward minus current coverage) has the wrong sign and is n.s.** in
  the full-sample logit. Current NII does the work; the futures-curve adjustment adds nothing.

## Gate verdict for M10

| Hypothesis | Result |
| --- | --- |
| H1 (M7) | Weak: a small same-week, sector-wide rate effect |
| H2 (M7) | No |
| H3 (M7) | No lag |
| H4 | Cuts are punished, predicted or not, but non-cuts get a matching relief rally. Consistent with the market pricing cut risk |
| H5 | Coverage does not predict discount changes or hedged returns out of sample. It helps a little at forecasting cuts |

**There is nothing with an edge to backtest.** In 2012-2024, no signal tested here (rate
shocks, forward coverage, its change, or the discount) predicts sector-hedged BDC returns out
of sample. The handoff's own rule is that the model must beat the naive discount strategy, and
the naive strategy itself earns nothing.

Options for M10:

1. **Run M10 as the documented null.** Build the hedged tercile backtest on forward coverage
   and on the naive discount, with costs, for completeness. Then run the 2025-26 holdout once,
   as the pre-registered final test. Expected result: no alpha. This makes the cleanest
   portfolio write-up: a full, honest pipeline with a rigorous null.
2. **Stop and write up.** The M7-M9 results already answer the question.
3. **A new hypothesis** (not pre-registered, so it would need a fresh holdout): credit news
   under-reaction (M7: the HYG response keeps building for 12 weeks), or the cut-risk relief
   trade.

## Caveats

- Only 47 cut events, with 18 and 14 per group, so the confidence intervals are wide.
- Forward coverage exists for 60% of BDC-months, because it needs both a sensitivity table and
  run-rate NII.
- Cut announcements that only appear in a 10-Q may be dated a little late.
- 2025-26 (the deepest cut cycle) has not been looked at.
