# M15 pre-registration: year-end tax-loss selling in closed-end funds (CEFs)

Written 2026-12-11, **before any December or January return was computed**. The commit that adds
this file is the time stamp. Data: the M14 CEF price panel (`data/processed/m14/cef_panel.parquet`,
398 funds live and dead, 1996-2026), built for M14 and unchanged. M14 looked at returns around
corporate events only, never at a calendar pattern.

## Why this idea

Taxable investors sell funds that lost money before December 31 to book the tax loss. CEFs are
held mostly by individuals in taxable accounts, have a fixed share count, and trade thinly, so the
selling can push the price below what the portfolio is worth. The pressure stops on January 1.
Starks, Yong and Zheng (J. Finance 2006) found this in muni CEFs (1990-2002); Carrion and Zhang
(J. Financial Research 2024) say it got stronger in 19 more years. **This is a known effect.**
What is new here: all CEF asset classes, a fixed split into a development and a holdout period,
and costs a retail trader would pay. Caveat: Carrion and Zhang's sample overlaps our holdout, so
the holdout is unseen by us, but not by the literature.

## Definitions

- **Year Y** has last December trading day **D**. Trading days are the panel's dates.
- **Eligible fund on a signal day:** price >= $2, 60-day median dollar volume >= $250k (same as M14),
  and a non-missing total return on at least 200 of the trading days of year Y up to the signal day.
- **YTD loss signal:** total return from the last close of year Y-1 to the close of the signal day.
- **Losers:** bottom quintile of eligible funds by YTD return.
- **Muni funds:** fund name matches `MUNI|TAX[- ]FREE|TAX[- ]EXEMPT` (case-insensitive).
- **Benchmark:** equal-weight buy-and-hold return of all eligible funds over the same window.
- **BHAR:** equal-weight buy-and-hold return of the loser portfolio minus the benchmark. A fund that
  stops trading mid-window is held at 0 return for the rest of the window (cash).

## The three primary hypotheses (one Holm family)

| # | Universe | Signal day | Window (enter close, exit close) | Position | Predicted sign |
| --- | --- | --- | --- | --- | --- |
| H1 | All CEFs | D-1 | D to the 10th January trading day of Y+1 | Long losers, short benchmark | + |
| H2 | Muni CEFs (losers ranked within munis; benchmark = all eligible munis) | D-1 | D to the 10th January trading day | Long | + |
| H3 | All CEFs | D-11 | D-10 to D (the last 10 trading days of December) | Short losers, long benchmark | − (losers lag) |

H1 and H2 are the trades. H3 is the selling-pressure side; it would only be traded by a holder
who delays a purchase, or as a borrow-limited short.

**Test.** One BHAR per year. t-test across years. Dev: two-sided p, Holm across H1-H3 at 5%.
Holdout: one-sided p in the predicted direction.

## Samples (fixed now)

| Sample | Years Y (December) | Count |
| --- | --- | --- |
| Dev | 1996-2013 (January exits 1997-2014) | 18 |
| Holdout | 2014-2025 (January exits 2015-2026) | 12 |

The holdout is run once, after the dev results are committed.

## Costs (net per trade)

- Fund leg: 25 bp per side (50 bp round trip). Year-end loser CEFs are thin, so all results are
  also shown at 2x (100 bp round trip).
- Benchmark hedge leg: 6 bp per side (ETF-like, e.g. PCEF). A long-only investor can skip it.
- H3 short leg: 200 bp a year borrow, pro rata (negligible over 10 days).
- **Net per trade** = sign × BHAR − costs.

## Pass rules (all three)

1. Dev: Holm-adjusted p < 0.05 with the predicted sign.
2. Holdout: one-sided p < 0.05.
3. Holdout mean net per trade > 0 at 1x costs.

## Secondary (reported, not part of the decision)

Exit after 5 and 20 January trading days; terciles instead of quintiles; muni vs non-muni losers;
raw (unhedged) loser return; share of years positive; dropping the funds that died within 60 days
of D. Then, if H1 or H2 passes, the live 2026 loser list for paper trading (signal on Dec 30, 2026,
buy at the Dec 31, 2026 close).

## Known weaknesses, stated in advance

- Only 12 holdout years, so power is low: a real +1% effect with a 1.5% yearly s.d. gives t ≈ 2.3.
- Before ~2003 the panel holds 110-190 funds (dead funds are under-covered), so the dev sample
  is survivor-tilted.
- Prices are closes, not quotes. Year-end spreads in small CEFs can exceed 25 bp a side.
