# M12 pre-registration: second search for a tradeable edge

Written 2026-12-10, **before any of the tests below were run**. The commit that adds this file
is the time stamp. Anything not written here is exploratory and will be labelled that way.

## Why a new protocol

M7-M10 found no edge, and the 2025-26 holdout is spent. Searching many new ideas on the same
2013-2024 data invites data mining. So:

1. Every hypothesis, signal, target, hedge, cost and pass rule is fixed here first.
2. All six primary tests form one family, with a Holm correction at 5% on the development p-values.
3. No edge is claimed without **fresh data that no earlier milestone touched**:
   - **F1, BDC backcast 2007-05 to 2011-12.** Prices only, from Yahoo plus Tiingo for BDCs that
     died before 2012 (Allied Capital, Patriot Capital and others found in EDGAR). HYG starts
     2007-04, which sets the start.
   - **F2, credit closed-end funds (CEFs).** A new asset class with daily NAV. The fund list is
     fixed below. The time split is set now: **CEF-dev 2006-01 to 2015-12**, **CEF-OOS 2016-01
     to 2026-11**. CEF-OOS stays untouched until every dev result is written down and committed.
4. The BDC 2025-26 period was seen in M10. It is reported for these new signals but labelled
   "seen", and it does not count as confirmation.

## Samples

| Name | Universe | Period | Role |
| --- | --- | --- | --- |
| BDC-dev | Credit BDCs, existing panel | 2013-01 to 2024-12 | Development; Holm family |
| F1 BDC backcast | Credit BDCs listed at the time, incl. names dead before 2012 | 2007-07 to 2011-12 (first 12 weeks used for the signal) | Fresh confirmation for B1 and B3 |
| CEF-dev | Credit CEFs below | 2006-01 to 2015-12 (C2 from 2007-07) | Development; Holm family |
| CEF-OOS | Credit CEFs below | 2016-01 to 2026-11 | Fresh confirmation for C1 and C2 |
| BDC-seen | Credit BDCs | 2025-01 to 2026-11 | Reported, labelled seen |

**CEF list (fixed; every taxable credit CEF found with a daily NAV series on Yahoo, `X<ticker>X`):**
EFR, EFT, EVF, VVR, FRA, BGT, BGB, BSL, BLW, JFR, JQC, DSU, KIO, PFL, PFN, HYT, DHY, DHF, GHY,
EHI, ISD, PHK, BGH, CIK, EAD, ERC, HIO, HYI, PTY, PDI, PCN, PCM, GOF, JGH, FTF, NHS, ACP, OPP,
JPC, BIT, EOT, DFP. (DFP, JPC are preferred-share credit; EOT is a municipal fund and is
**dropped** as non-taxable. FTF and NHS NAV histories start later than prices; a fund enters
when both exist.) Funds that died before 2026 are missing from Yahoo, so the CEF sample has
survivorship bias. Dead discounted CEFs were usually merged or liquidated near NAV, which would
have **helped** a discount strategy, so the bias most likely understates C1.

## Common definitions

- **Returns:** daily total return (dividends reinvested on the ex-date). Weekly = Friday close.
- **EW hedge:** the equal-weighted total return of all eligible names in the same universe on
  the same day. It is the primary hedge everywhere because BIZD does not exist before 2013.
  BIZD-hedged results are reported for BDC-dev as a secondary check.
- **Eligible:** 60-day median dollar volume >= $1M for BDCs (as in M10); >= $0.5M for CEFs
  (CEFs trade less; capacity is reported).
- **Timing:** signal on day s from data known on or before s; trade at the close of s+1.
- **Costs:** BDCs as M10 (15 bp half spread + 5 bp slippage per dollar traded, 100 bp/yr borrow
  on short dollars). CEFs: 20 bp + 5 bp per dollar traded, 100 bp/yr borrow. ETF legs (HYG, SPY,
  BIZD): 6 bp. Every strategy is also run at 2x costs.
- **Standard errors:** Newey-West (lags: 6 for weekly overlapping 4-week targets, 3 for monthly
  portfolio returns); B2 clusters by calendar month.

## The six primary hypotheses

### B1. BDC prices under-react to credit news (sector timing)
- **Idea:** M7 found BDC discounts keep moving for ~12 weeks after HYG moves.
- **Signal S_t:** HYG total return over the 12 weeks ending at week t.
- **Target:** the hedged BDC sector return over weeks t+1 to t+4. Hedged return = EW credit-BDC
  return minus b_H x HYG minus b_S x SPY, with b from a trailing 104-week OLS (data through t only;
  26-week minimum).
- **Test:** OLS of target on S_t, weekly, overlapping, NW(6). **Predicted sign: +.**
- **Strategy:** each week hold sign(S_t) units of the hedged sector for one week; costs on changes
  in each leg.
- **Fresh test:** F1 backcast. Note that the dev sample is not independent (M7 saw it).

### B2. Drift after NAV releases
- **Event:** each credit-BDC NAV release (known_date), BDC-dev.
- **Surprise:** log change in split-adjusted NAV per share vs the prior quarter, minus the median
  of that log change across BDCs releasing in the same calendar quarter. Winsorized 1/99.
- **Target:** return from the close of trading day +1 to the close of day +61, minus the EW hedge
  over the same days.
- **Test:** pooled OLS of target on surprise, calendar-quarter fixed effects, SE clustered by
  month. **Predicted sign: +.**
- **Strategy:** at each month-end, among names with a release in the past 60 days, long the top
  tercile by surprise, short the EW hedge.
- **Fresh test:** none exists (pre-2012 NAV is not built). B2 can at most become a candidate.

### B3. Insider open-market purchases
- **Data:** every Form 4 filed for each BDC issuer (EDGAR). Purchase = non-derivative
  transaction code P by a reporting owner flagged as director or officer, value >= $10,000.
  Known date = EDGAR filing date.
- **Signal:** at each month-end, the name had >= 1 qualifying purchase filed in the past 30 days.
- **Target / strategy:** calendar-time portfolio, equal-weight long the flagged names, short the
  EW hedge, one month.
- **Test:** mean monthly hedged return, NW(3). **Predicted sign: +.**
- **Fresh test:** F1 backcast (2007-07 to 2011-12).

### B4. BDC discount vs its own history (CEF-style)
- **Signal:** z = (discount - its trailing 52-week mean) / trailing 52-week SD, weekly data,
  >= 40 weeks required. Different from M10's level signal.
- **Strategy / test:** at each month-end, long the bottom tercile (cheapest vs own history),
  short the EW hedge; mean monthly hedged return, NW(3). **Predicted sign: +.**
- **Fresh test:** none for BDCs; C1 is the same mechanism in a new asset class.

### C1. CEF discount vs its own history
- Same as B4 on the CEF universe, with daily NAV (z on weekly Friday values). Long the bottom
  tercile, short the EW CEF hedge, monthly. **Predicted sign: +.**
- **Fresh test:** CEF-OOS.

### C2. CEF prices under-react to credit news
- Same as B1, with the EW credit-CEF price return in place of the BDC sector.
- **Fresh test:** CEF-OOS.

## Pass rules (all three needed to claim an edge)

1. **Dev:** Holm-adjusted p < 0.05 across the six dev p-values (two-sided), with the predicted sign.
2. **Fresh:** same sign, one-sided p < 0.05 on the fresh sample.
3. **Money:** the net-of-cost strategy earns > 0 in the fresh sample at 1x costs (2x reported).

B2 and B4 have no fresh sample, so they can be at most "candidates to monitor".

## Exploratory (labelled, not part of the family)

- Size of each effect by year, liquidity bucket and capacity in dollars.
- Newly listed (formerly non-traded) BDCs after listing: descriptive event table only (< 15
  events).
- If a hypothesis passes, its natural variants (other lookbacks, quintiles) are shown only as
  robustness, not as new tests.

## Order of work

1. Commit this file.
2. Build data: CEF prices/NAV, BDC backcast prices, Form 4 purchases.
3. Run all six tests on dev samples only; write the dev results to `reports/m12/dev_results.csv`
   and commit.
4. Then run the fresh samples once and commit.
