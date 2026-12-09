# M7 gate: Stages 1 and 2 (H1-H3)

Run 2026-12-09. Rebuild: `python scripts/m7_stage1.py && python scripts/m7_stage2.py`.
Results: `reports/m7/*.csv`; every regression is logged in `reports/spec_log.csv`
(66 M7 rows). Figure: `reports/figures/m7_local_projections.png`.

## Setup

- **Panel:** 62 credit BDCs (venture BDCs excluded), weekly (last trading day of each
  Friday week), 2012-01 to 2024-12, about 28,000 BDC-weeks. **The 2025-26 holdout was not
  used**, so the latest cut cycle and the widening seen in Stage 0 are still untested.
- **Dependent:** the weekly change in the discount, with that week's dividends added back.
  It is winsorized at 1/99% and scaled to points of NAV. The weekly SD is 2.8 points.
- **Rate shock:** the weekly change, in percentage points, in the 12M implied policy rate
  (fed funds futures), the 2Y yield, the next-two-meetings expected change, the 10Y yield, and
  the SOFR-futures 12M rate (2018 onward). The 1 SD weekly move is 0.13 pt for the 12M rate
  and 0.10 pt for the 2Y.
- **Controls:**
  - Market, same week: SPY, HYG and BKLN returns, and changes in Baa-10Y and VIX.
  - Firm, as of the previous week: the lagged discount, log 60-day ADV, NAV age, and a flag for
    weeks when a new NAV arrived.
  - BDC fixed effects.
- **Errors:** Driscoll-Kraay (bandwidth 4), with two-way clustered as a check.
- **Rate sensitivity (H2):** S(-100 bp) from the latest Item 7A table filed before the week,
  divided by run-rate NII (trailing 4 quarters x 4) known before the week, so it measures the
  % of NII lost per 100 bp of cuts. It is also tested with S(+100) and the liability offset.
  Available for 61% of BDC-weeks.

**Sign convention:** H1 predicts a **positive** coefficient on the change in expected rates.
Expected rates falling (more cuts priced) should widen the discount.

## H1: is there a contemporaneous rate effect? Yes, but it is small

| Spec | Coef (pts of NAV per 1 pt rate move) | t | p |
| --- | --- | --- | --- |
| 12M implied rate, full controls | **1.66** | 3.48 | 0.001 |
| 2Y yield, full controls | 1.40 | 2.09 | 0.037 |
| Next-two-meetings expected change | 1.58 | 2.36 | 0.018 |
| 10Y yield | 1.43 | 2.40 | 0.016 |
| SOFR futures 12M (2018-24) | 1.14 | 2.11 | 0.035 |
| Equal-weighted average, time series, Newey-West | 1.64 | 3.50 | <0.001 |
| 2Y, two-way clustered | 1.40 | 1.76 | 0.078 |
| 2Y, not winsorized | 0.60 | 0.60 | 0.55 |
| 2Y, + BIZD return as a control | -0.11 | -0.23 | 0.82 |
| 2Y, falling-rate weeks only | 1.93 | 2.33 | 0.020 |
| 2Y, rising-rate weeks only | 0.85 | 0.86 | 0.39 |

- The sign is right and the effect is significant for every rate measure, but it is
  economically small. A 1 SD weekly move in the 12M rate moves the discount by about
  **0.2 points**, against a weekly SD of 2.8 points. Credit news is about 2.5x larger per SD
  (a 1 SD HYG return moves it by 0.5 points).
- The effect is sector-wide. It disappears once BIZD (the BDC sector itself) is a control, so
  rates move all BDCs together rather than some more than others.
- Falling-rate weeks carry it (1.93, p=0.02); rising-rate weeks do not (0.85, n.s.). This
  matches the thesis's asymmetry.
- It is not stable by period:

  | Period | 12M rate | 2Y |
  | --- | --- | --- |
  | 2012-15 ZLB | 2.5 (p=0.09) | n.s. |
  | 2016-19 | n.s. | n.s. |
  | 2020-24 | 1.56 (p=0.01) | n.s. |
  | 2022-24 | 1.32 (p=0.02) | n.s. |

- By policy regime (2Y): significant only in holding periods. Cutting periods give 1.59, but
  the coefficient is not significant (only 3,300 obs before 2025).
- It is fragile to outliers: the unwinsorized estimate is n.s.

## H2: do more rate-sensitive BDCs react more? No

Across 15 interaction specs (3 sensitivity measures x 2 rate measures, with and without week
fixed effects, plus 3 subperiods), no interaction is significant. The smallest p-value is
0.19. With week fixed effects, which absorb every common shock and leave only cross-sectional
differences, the estimate for 2022-24 is +0.25 per 1 SD of sensitivity (p=0.20).

The market does not price BDCs differently for their disclosed NII rate sensitivity when rate
expectations move, at least week to week.

## H3: is there a lag? No. The rate effect fades instead of building

**Local projections** (cumulative discount change t to t+h on the shock at t; 4 lags of the
shock and of the discount change; same controls):

| Weeks after shock | 0 | 1 | 4 | 8 | 12 |
| --- | --- | --- | --- | --- | --- |
| 12M implied rate (pts per 1 pt) | **1.57** (t=3.0) | 0.0 | -1.6 | -1.5 | -2.4 (n.s.) |
| 2Y yield | 1.28 (t=1.8) | -0.8 | -1.5 | -1.7 | -3.6 (n.s.) |
| HY bond return (pts per 1%) | **0.40** (t=3.9) | 0.72 | 0.79 | 0.74 | **0.93** (t=2.6) |

- **The rate response appears in the same week and is gone the next.** After that it drifts
  negative with very wide bands. Meanwhile the rate shock itself keeps building (1.2-1.3x by
  weeks 8-12), so a lagged reaction would have to show up as a rising line. It does not.
- **Credit news is the reverse:** the response to a HY bond return is immediate and keeps
  growing to about 2.3x the week-0 effect by week 12, while the credit shock itself partly
  fades. Discounts under-react to credit and over-react, briefly, to rates. That is the
  opposite of the "tedious math" story in the handoff doc.
- **Distributed lags (weeks t-1 to t-8):** no single lag is significant at 5%. The joint Wald
  test of all 8 lags gives p = 0.20 (12M rate) and p = 0.12 (2Y), and the sum of the lags is
  n.s.

## Gate verdict

- **H1: weakly yes.** Right sign and significant, but small, sector-wide, and not robust to
  outliers or to the period.
- **H2: no.**
- **H3: no.** There is no evidence that discounts adjust to rate news with a delay in
  2012-2024.

In the handoff doc's own words, that is the "market prices rate risk efficiently, no
tradeable lag" case for the weekly rate channel. A momentum or lag strategy on rate news
alone should not be built.

What is still open before giving up on the thesis:

1. **H4 and H5 are at the firm level, not in the weekly beta.** Stage 3 (dividend-cut events:
   were predicted cuts still a surprise?) and Stage 4 (does forward coverage predict discount
   changes 1-6 months out?) test whether investors ignore NII math. They do not need a
   rate-beta lag to work. That is where the thesis can still hold.
2. **The 2025-26 holdout** contains the deepest cut cycle and the largest widening. It stays
   untouched until the final evaluation, per the rules.
3. **The credit under-reaction** (the HY response keeps building for 12 weeks) was not a
   pre-registered hypothesis. It is a finding to note, not something to trade on without a
   fresh out-of-sample test.

**Multiple testing:** 66 M7 specs were run. At 5%, about 3 false positives are expected by
chance. For the 5 primary H1 specs, the 12M-rate result (p=0.0005) and the equal-weighted time
series survive a Bonferroni bar (p<0.01); the 2Y result (p=0.037) does not.
