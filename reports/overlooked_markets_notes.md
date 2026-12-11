# Overlooked markets: shortlist, notes on the Quant VC paper, Bloomberg export list

Written 2026-12-11 for the thread "Find alpha in overlooked markets".

## 1. Shortlist

Ranked by (a) can a US retail account actually trade it, (b) can we test it with data we have,
(c) is the edge structural (someone is forced to lose money) rather than a pattern.

| Rank | Idea | Why it might be left alone | Data | Retail cost / access | Status |
| --- | --- | --- | --- | --- | --- |
| 1 | **CEF rights offerings: short or avoid for 21 days after the record date** | Price pressure from rights arbitrage; funds too small for big shops | Have it (M14) | Borrow is the catch | **Passed M14 holdout.** Paper-trade |
| 2 | **Odd-lot tender offers** (buy 99 shares, tender at the buyback price) | Capped at 99 shares per offer by design, so no fund can scale it | EDGAR + Tiingo/Yahoo | ~Zero (IBKR: free) | **M16: primary trades fail; the inside-the-range Dutch play works but pays ~$300/yr** |
| 3 | **Year-end tax-loss selling in CEFs** (professor's idea) | Taxable retail holders forced to sell before Dec 31 | Have it (M14 panel) | 50 bp round trip | **M15: fails after costs** |
| 4 | Tax-loss selling in $25-par preferreds and baby bonds | Retail-owned, thin, rate-hit since 2022, nobody models them | **Needs Bloomberg** (list below) | Wide spreads | Next, if Bloomberg export works |
| 5 | Activist 13Ds on CEFs | Small funds, activists are few | Have it | Normal | M14 near miss: wait for new events |
| 6 | Microcap January / tax-loss | Small, illiquid | Needs dead microcap prices | Spreads 1-3% | Heavily published; low odds after costs |
| 7 | Structured notes, ETNs (professor's "opaque" market) | Retail can't see fair value | Bloomberg only | You can buy but can't short; issuer is the only bid | The edge belongs to the issuer. Use as a "what not to buy" study, not a trade |
| 8 | SPAC trust arbitrage | Boring | EDGAR | Normal | Pays about T-bill + a little; well arbitraged |
| 9 | Muni / corporate bond odd lots (OTC) | Opaque dealer market, retail pays markups | MSRB / TRACE via Bloomberg | Retail is on the losing side | Not tradeable for us |

What ties the survivors together: the edge exists **because something stops big money from
taking it** (99-share caps, borrow limits, $1M/day volume). That also caps how much money it can
make. Expect "real but small" as the best case.

## 2. Notes on "Quantitative Venture Capital: A Law of Large Numbers Approach" (Oct 2025)

The framework idea is good. Separate *how likely is it* (calibrated probability) from *what am I
paying* (price), and only bet when probability × payoff beats the price. That is the same discipline
we used in M7-M16. Keep that part.

The results section claims more than the data shows. A reviewer at a fund will spot these:

1. **The model is not calibrated where it matters.** "6.8% calibration error" is the gap between
   the average prediction (24.6%) and the average outcome (17.8%) across all 107 companies. For the
   40 companies you invested in, the model said 33.9% and the real rate was 17.5%. That is off
   by about 2x, exactly in the group the money went to. Expected MOIC is p × multiple, so a 2x
   overestimate of p halves it.
2. **2.30x MOIC and 51.7% a year are not realized returns.** They assume every company that raised
   a Series A is worth a $100M exit within 2 years. A Series A is a new round, not an exit. Real seed
   returns come in 7-10 years, after dilution, and most Series A companies never reach $100M.
3. **"100% positive expected value, mathematically guaranteed"** is true only given your own
   inputs (p and c). It guarantees nothing about outcomes.
4. **Founder asks are simulated** (2.5-3.5x the seed amount). The top-ranked deals ($0.2-0.3M asks,
   100x+ E[MOIC]) look like rounds recorded with tiny amounts, which is a data artifact the formula rewards.
5. **The Law of Large Numbers needs independent bets.** Startups in one vintage are not independent:
   the 2023 funding drought hit all of them at once. Venture payoffs are also heavy-tailed, so averages
   converge slowly. The N = 100 / 300 / 500 convergence numbers are not derived from anything.
6. **Small sample:** 197 training companies, 107 validation, 40 investments, one vintage year.

How to make it a strong portfolio piece: call it a prototype, not "validated"; show a calibration
plot by probability bucket; report outcomes you actually observed (graduation rate of picks vs
non-picks) separately from modelled returns; show how results change with c ($50M, $100M, $200M);
and add a pre-registered holdout (2024 vintage). The honesty of the write-up is what impresses.

## 3. Bloomberg export list (for idea 4: preferreds and baby bonds tax-loss test)

Goal: test whether exchange-listed $25-par preferreds and baby bonds that are down for the year sell
off into December and rebound in January, net of their real bid-ask spreads. Bloomberg is needed
because free sources do not list dead/called preferreds or give their quoted spreads.

**Export 1: the universe (one sheet).** Use `SRCH` (or `PSCH` for preferreds) for US
exchange-listed preferred stock and exchange-traded debt ($25 par), **including called, matured and
delisted** issues, issued 2005 or later. Columns:
`TICKER`, `ID_CUSIP`, `ID_BB_GLOBAL`, `NAME`, `SECURITY_TYP`, `EXCH_CODE`, `PAR_AMT`, `CPN`,
`CPN_TYP` (fixed / floating / fixed-to-float), `ISSUE_DT`, `MATURITY`, `NXT_CALL_DT`, `CALLED`,
`CALLED_DT`, `CUMULATIVE_FLAG`, `QUALIFIED_DIVIDEND` (if offered), `INDUSTRY_SECTOR`,
`ISSUER_PARENT_EQY_TICKER`, `RTG_SP`.

**Export 2: daily prices (one sheet per ~200 securities, Excel `BDH`).** 2010-01-01 to today,
daily: `PX_LAST`, `PX_BID`, `PX_ASK`, `PX_VOLUME`. Bloomberg's Excel add-in caps how much you can
pull a day, so start with **issues that were alive in December of any year 2018-2025** and add
earlier years only if the first pull works.

**Export 3: dividends.** `BDS(..., "DVD_HIST_ALL")` per security: ex-date, pay date, amount.
(Needed for total returns; the ex-dividend drop on a $25 preferred is ~1.5% a quarter.)

Save each sheet as CSV and upload it to the project chat. I will pre-register the test before
looking at any December or January return, as in M15.
