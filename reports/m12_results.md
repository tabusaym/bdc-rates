# M12: second search for an edge, results

Run 2026-12-10. Protocol: [m12_preregistration.md](m12_preregistration.md), committed (ad8cd02)
before any test. Order of commits: pre-registration → data and code (1a3b072) → dev results
(f3989a8) → fresh results (this commit). Code: `src/bdc/m12/core.py`, `scripts/m12_run.py`.
Outputs: `reports/m12/`.

## Bottom line

**No hypothesis passes all three pre-registered rules, so there is still no edge to trade.**
Two effects are real but too small to beat trading costs as specified:

1. **CEF discount mean reversion (C1).** Buying the credit CEFs whose discount is widest
   against their own past year beats the equal-weight CEF basket. It held up on 11 years of
   fresh data (t = 3.7, gross return positive in all 11 years). But the fresh-data edge is only
   ~3% a year before costs, and at 25 bp a trade plus 1% borrow it nets **-0.5% a year**.
   It breaks even at ~20 bp a trade. In 2006-2015 it earned 9% a year gross, so it has shrunk.
2. **Drift after BDC NAV releases (B2).** BDCs with a better NAV change than peers keep
   outperforming for 3 months (dev t = 2.5, passes Holm; 2025-26 t = 4.4 but that period was
   seen before). As a monthly strategy it nets -1.6% a year because turnover is high. There is no
   fresh BDC NAV data, so it is a candidate only.

The credit under-reaction lead from M7 (B1, C2) did **not** hold: wrong sign for BDCs, nothing
on fresh data. Insider buying (B3) does not predict returns.

## Results

Two-sided p for dev; one-sided p (predicted sign +) for fresh. Net = after pre-registered costs.

| # | Hypothesis | Dev coef (t) | Holm p | Dev net/yr | Fresh sample | Fresh coef (t) | Fresh net/yr | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B1 | BDCs under-react to credit (HYG 12w) | -0.11 (-1.3) | 0.55 | -5.1% | F1 2007-11 | -0.00 (-0.0) | -13.8% | Fail |
| B2 | Drift after NAV releases | +0.26 (2.5) | **0.049** | -1.6% | none (2025-26 seen: +0.74, t 4.4) | | | Candidate; costs eat it |
| B3 | Insider open-market buys | -0.13%/mo (-0.7) | 0.55 | -6.5% | F1 2007-11 | +1.0%/mo (1.3) | +1.2% | Fail |
| B4 | BDC discount vs own history | +0.49%/mo (3.2) | **0.006** | +2.6% | none (2025-26 seen: -0.11%/mo) | | | Candidate; weak; seen period negative |
| C1 | CEF discount vs own history | +0.75%/mo (3.5) | **0.002** | +5.3% | CEF-OOS 2016-26 | **+0.25%/mo (3.7)** | **-0.5%** | Real, but fails the money rule |
| C2 | CEFs under-react to credit | +0.06 (1.3) | 0.55 | +5.5% | CEF-OOS 2016-26 | +0.06 (1.4) | +0.2% | Fail |

Full numbers: `reports/m12/dev_results.csv`, `reports/m12/fresh_results.csv`.

![C1 cumulative](figures/m12_cef_zscore.png)

## What the costs do

| Strategy | Gross/yr | Turnover/yr | Trading cost/yr | Borrow/yr | Break-even cost a trade |
| --- | --- | --- | --- | --- | --- |
| C1 CEF, 2016-26 (fresh) | 3.0% | 10x | 2.5% | 1.0% | ~20 bp |
| C1 CEF, 2006-15 (dev) | 9.0% | 10x | 2.6% | 1.0% | ~78 bp |
| B4 BDC, 2013-24 (dev) | 5.9% | 11x | 2.2% | 1.0% | ~45 bp |
| B2 BDC, 2013-24 (dev) | 2.8% | 17x | 3.3% | 1.0% | ~11 bp |

What this means for C1:

- **For a fund that already holds CEFs**, such as RiverNorth, the signal is a tilt inside the
  existing book. There is no borrow and trades can be patient limit orders. At 10 bp a trade it
  would add roughly 2% a year (rough, not tested).
- **For a small personal account** paying the spread, it does not pay.
- **Capacity is small.** Eligible CEFs trade a median $1.5M a day, so the strategy can hold
  roughly $10-20M before it moves prices. This is a rough estimate.

## Caveats

- **CEF survivorship.** Yahoo has only funds alive today. Dead discounted CEFs were usually
  merged or liquidated near NAV, which would have helped C1, so the bias likely understates it.
  This is not measured.
- **Backcast gaps.** Allied Capital (ALD) is missing from every free source. Only 7-14 BDCs
  pass the $1M ADV filter in 2007-2011, so F1 has little power.
- **Weak dev evidence for B4 and B2.** Neither has untouched BDC data. In the seen 2025-26
  period B4 was slightly negative, while B2 was strong.
- **Prices.** Yahoo closes are last trades, not mid quotes. Trading at the next day's close
  avoids bid-ask bounce on the signal day.

## Exploratory (not tested): BDCs that listed after being non-traded

There were 20 listings since 2014, from TSLX to OTF. Average return vs the EW BDC basket,
counted from the day after listing, was +1.7% at 20 days, +2.6% at 60, +5.1% at 120 and +3.6%
at 250. 14 of 20 were positive at 120 days. The sample is small and it was not pre-registered.
Table: `reports/m12/listings_exploratory.csv`.

## Recommendation

- **Do not trade or pitch any of these as alpha yet.**
- **The honest pitch for RiverNorth is C1 as a replication.** The classic CEF discount
  mean-reversion effect survives 11 years out of sample in credit CEFs, but it has decayed to
  about 20 bp of break-even cost. That makes it an execution business, not a signal business,
  which matches how RiverNorth describes its edge.
- **The only clean way forward is new data.** Paper-trade C1 and B2 with the rules frozen
  here from January 2027, plus the listing effect on future listings. Judge them after 12-24
  months.
