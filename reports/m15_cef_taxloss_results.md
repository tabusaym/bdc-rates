# M15: year-end tax-loss selling in closed-end funds, results

Run 2026-12-11. Protocol: [m15_cef_taxloss_preregistration.md](m15_cef_taxloss_preregistration.md),
committed (0149ec9) before any December or January return was computed. Commit order:
pre-registration → dev results → holdout results (run once) → this write-up.
Code: `scripts/m15_run.py`. Outputs: `reports/m15/`.

## Bottom line

**No hypothesis passes, so there is no tax-loss trade to make in CEFs after costs.**
The effect was real in 1996-2013 and has mostly gone since:

- **All CEFs (H1).** Buying the year's worst fifth at the Dec 31 close and selling on the 10th
  trading day of January beat other CEFs by +1.2% in 1996-2013 (14 of 18 years). That is short of
  the Holm bar (p = 0.08). In 2014-2025 it fell to +0.3% (t = 0.4), which is less than the 62 bp
  round-trip cost.
- **Muni CEFs (H2).** The original Starks-Yong-Zheng effect is still there: muni losers beat other
  munis by +0.4% in the holdout (t = 2.4, 8 of 12 years). But +0.4% is smaller than the cost of
  getting in and out, so it nets −0.2%.
- **The December selling pressure (H3)** was visible before 2014 (losers lag by 1.1% in the last
  10 trading days of December) and is gone since (−0.1%).

## Results

BHAR = loser portfolio minus all eligible funds, equal-weight buy-and-hold. One observation a year.
Dev p two-sided (Holm across H1-H3); holdout p one-sided.

| # | Trade | Dev BHAR (t) | Holm p | Dev net | Holdout BHAR (t) | Holdout p | Holdout net (1x / 2x costs) | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| H1 | All CEFs, long losers Dec 31 → 10th Jan day | +1.18% (2.4) | 0.08 | +0.56% | +0.31% (0.4) | 0.34 | −0.31% / −0.81% | Fail |
| H2 | Muni CEFs, same | +0.75% (2.1) | 0.10 | +0.13% | +0.41% (2.4) | 0.02 | −0.21% / −0.71% | Fail (rules 1, 3) |
| H3 | All CEFs, short losers last 10 Dec days | −1.07% (−2.1) | 0.10 | +0.37% | −0.11% (−0.4) | 0.36 | −0.59% / −1.09% | Fail |

Average losers per year: 30 (dev), 56 (holdout); munis 7 and 12.

Secondary (not part of the decision, `reports/m15/*_secondary.csv`): exiting after 5 or 20 days,
or using terciles, does not rescue H1 in the holdout (best: +0.7% gross at 20 days, t = 1.1).
Muni terciles held 10-20 days give +0.4-0.6% (t = 3.3-3.4) but still net slightly negative.

## What it looks like year by year (exploratory)

The holdout H1 average is dragged down by one year: losers lost another 6.4% versus other CEFs in
early January 2016 (energy and MLP funds during the oil crash). In years with deep losers (the
bottom-fifth cut-off below −5% YTD: 2015, 2018, 2020, 2022) the gains were +4.3%, +2.8%, +1.9%
and the −6.4%. That is four years. It is a reason to watch, not a rule.

## What it means

- **This is a known effect** (Starks, Yong and Zheng, *J. Finance* 2006; Carrion and Zhang,
  *J. Financial Research* 2024). Known effects in liquid-enough markets tend to shrink, and this one
  did outside munis.
- **For a buyer who is going to buy anyway**, it is free to use: a muni CEF investor should buy
  on the last trading day of December, not in mid-January. This costs nothing extra and the
  holdout says it is worth about 0.4%. That is a RiverNorth-style tilt, not a trade.
- **2026 is not a deep-loss year** for most CEFs, so there is little reason to paper-trade H1 this
  December.

## Caveats

- 12 holdout years is little data. A true +0.5% effect would often look like this.
- Pre-2003 the panel covers 110-190 funds and under-covers dead ones.
- Close prices, not quotes; small CEFs at year-end can have wider spreads than 25 bp a side.
