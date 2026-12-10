# M14: closed-end fund (CEF) events, results

Numbered M13 in the earlier commits on this branch; renamed M14 because a parallel thread used M13 for tokenized funds.

Run 2026-12-10. Protocol: [m14_cef_events_preregistration.md](m14_cef_events_preregistration.md) (with Amendment 1, made
before the full dev run). Code: `scripts/m14/`, `src/bdc.m14.engine.py`. Outputs: `reports/m14/`.
Commit order: event lists + pre-registration → amendment + engine → dev results → holdout (this).

## Bottom line

**One event passes all three pre-registered rules: CEFs underperform after a rights offering.**
From the day after the rights record date, the fund lags the equal-weight CEF benchmark by
about 2.5-3% over the next 21 trading days. That held in 1996-2014 (36 offerings, Holm p = 0.012)
and again in the untouched 2015-2026 holdout (87 offerings, t = 5.9, 76% of cases). After 50 bp of
round-trip trading costs, hedge costs and 2%/yr borrow, a short earns **+1.8% per trade** (+1.0% at
2x costs), and a calendar-time portfolio earned **+10.3% a year net** (t = 3.4), with a position open
44% of the time.

**Activist 13Ds are a near miss.** Funds hit by an activist 13D beat the benchmark by +2.1% over
6 months in the holdout (t = 2.6, +5.9%/yr net in calendar time) but only +1.4% (t = 0.8) in the
dev sample, so the pre-registered rule says no. Tender offers, post-tender re-widening and proxy
fights do not work. Liquidation proposals have too few tradeable cases.

## Results

BHAR = buy-and-hold fund return minus buy-and-hold EW CEF benchmark, signed so + means the trade
made money. Dev p two-sided (Holm across H1-H6); holdout p one-sided.

| # | Event, trade | Dev n | Dev BHAR (t) | Holm p | Holdout n | Holdout BHAR (t) | Net/trade | Calendar-time net/yr (t) | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| H1 | Activist 13D, long 126d | 76 | +1.4% (0.8) | 1.00 | 157 | +2.1% (2.6) | +1.5% | +5.9% (2.0) | Fails rule 1 (dev) |
| H2 | Proxy fight, long 126d | 30 | +1.5% (0.7) | 1.00 | 71 | +1.9% (1.4) | +1.2% | +4.1% (1.3) | Fail |
| H3 | Tender announced, long to completion | 73 | −1.8% (−2.4) | 0.06 | 149 | −0.6% (−1.0) | −1.2% | −5.4% | Fail (wrong sign) |
| H4 | After tender, short 63d | 87 | +0.7% (0.7) | 1.00 | 156 | +0.6% (1.0) | −0.5% | −2.9% | Fail |
| **H5** | **Rights offering, short 21d after record date** | **36** | **+2.8% (3.0)** | **0.012** | **87** | **+2.6% (5.9)** | **+1.8%** | **+10.3% (3.4)** | **Pass** |
| H6 | Liquidation proposal, long to delisting | 3 | +12.1% | (n = 3) | 11 | +9.2% (1.5) | +8.6% | +4.1% (1.3) | Fail; too few cases |

Secondary: known activists only (Saba, Karpus, Bulldog, etc.) give the same holdout result
(+2.1%, t = 2.6). Repeat tender programs lose more than first-time ones. The pre-registered H5
before the amendment (entry the day after the filing, so it can include the ex-rights drop) shows
larger numbers that are not real gains for a short seller. Reorganization proposals: nothing.
Full tables: `reports/m14/{dev,holdout}_results.csv`; event-level rows in `*_events.csv`.

![M13 event paths](figures/m14_cef_events.png)

## Why the rights effect could be real

Rights offerings at a discount dilute NAV. During the ~3-week subscription period, arbitrageurs
who buy rights short the shares to hedge, and new shares arrive at the end. Discounts widen by
~2-3 points (live funds with NAV data). The figure shows the loss builds over the first ~12
trading days and does not reverse within 2 months. This is the price-pressure story from the CEF
literature, and it survives 12 fresh years.

## Caveats

- **Borrow.** CEFs in a rights offering are often hard to borrow. The model charges 2%/yr. The
  trade still breaks even at roughly 20% a year more in borrow fees, but availability is not
  modelled. A long-only holder can use it instead by **not owning, or selling, a fund during its
  subscription period** and buying back after.
- **Capacity.** Median event fund trades about $1M a day. A short of a few hundred thousand dollars
  per event is realistic; this is a small-account or tilt strategy, not a fund-size one.
- **Repeat issuers.** 87 holdout events come from 48 funds (Oxford Lane 6, RiverNorth
  Opportunities 6, RiverNorth/DoubleLine 5). Dropping the most frequent issuer leaves the result
  unchanged (+2.5%).
- **Dead funds.** 70 dead CEFs got Tiingo prices; ~250 dead funds could not be matched to a price
  series (Tiingo's free tier lacks many pre-2005 deaths, and filings name tickers inconsistently).
  These events are dropped, not guessed.
- **Holdout re-run after a data fix.** After the first holdout run, I found that 18 dead funds
  were mapped to a ticker shared with another fund (fund families file one report for several
  funds; one ticker was the adviser's stock). All 18 were dropped and dev and holdout were re-run.
  H5 barely moved (holdout +2.6% before and after); H6 lost its holdout significance (it was
  driven by five Pioneer funds wrongly sharing one ticker); H1 fell from +3.0% to +2.1%.
- **Dating.** Rights record dates were parsed from the prospectus for 157 of 276 offerings; the rest
  are dropped. Event dates are EDGAR filing dates, usually later than the press release.
- **Prices** are closes from Yahoo / Tiingo, not quotes, so small-fund spreads may exceed 25 bp a
  side. At 2x costs the trade still nets +1.0% per trade.

## Recommendation

- **H5 is the first result in this project that passes a pre-registered out-of-sample test after
  costs.** It is worth paper-trading from now: every new CEF rights offering, short (or avoid)
  from the day after the record date for 21 trading days, and log the borrow quote you could get.
- **For a RiverNorth conversation:** RiverNorth runs rights offerings on its own funds, so the
  pitch is the holder's side: CEF investors lose ~2.5% versus peers during a subscription period,
  which an allocator can avoid by timing purchases. Frame it carefully.
- **H1 (activist 13Ds)** is the next candidate: strong in 2015-2026, weak before. It needs new
  data (future 13Ds) before it counts.
