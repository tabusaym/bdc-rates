# M14 pre-registration: closed-end fund (CEF) events

Written 2026-12-10, **before any event return was computed**. The commit that adds this file is
the time stamp. The event lists and price downloads were built first; no price was looked at
around any event. Anything not written here is exploratory and will be labelled that way.

## Question

Do CEF prices move predictably *after* a public corporate event that pushes the discount
toward net asset value (NAV), or away from it? And does a trade that starts the day after the
filing is public pay after realistic costs? Events: activist stakes, proxy fights, issuer
tender offers, rights offerings, and liquidation proposals.

## Universe and data

- **Funds.** Every SEC registrant that filed an N-2 (or a 25-NSE delisting) and N-CSR/N-30D
  reports, minus open-end funds (any 485BPOS/497K/N-1A), BDCs (N-54A) and interval funds
  (N-23C3A), and that shows signs of an exchange listing (an Exchange Act `001-` file number,
  a 25-NSE, or a current ticker). 906 funds, live and dead, all asset classes.
- **Prices.** Live funds: Yahoo price and NAV (`X<T>X`). Dead funds: Tiingo daily prices
  (adjusted for distributions). A dead fund's ticker is taken from its own filings and accepted
  only if Tiingo's price history ends within 400 days of the fund's last EDGAR filing and starts
  at least a year before it (guards against reused tickers). Funds with no accepted price
  series are dropped and counted.
- **Returns.** Daily total return. Days with |return| > 50% are set to missing.
- **Benchmark.** Equal-weighted daily total return of all CEFs in the price panel with 60-day
  median dollar volume >= $100k that day, excluding the event fund.
- **Event eligibility.** On the signal day: 60-day median dollar volume >= $250k and price >= $2.

## Timing

Filing date t (EDGAR "date filed"). The trade enters at the **close of trading day t+1** and
exits at the close of the exit day. Abnormal return = buy-and-hold fund return minus
buy-and-hold benchmark return over the same days (BHAR).

## Samples (time split, fixed now)

| Sample | Event dates | Role |
| --- | --- | --- |
| Dev | 1996-01-01 to 2014-12-31 (full-text-search events from 2001) | Development; Holm family |
| Holdout | 2015-01-01 to 2026-11-30 | Untouched until all dev results are committed; run once |

Events whose fixed window is not complete by the last price date are dropped (H3 and H6 have
natural exits and are kept with whatever window exists).

Caveat: M12 used prices of 41 live credit CEFs over 2006-2026. It never looked at returns around
these events, so the holdout is fresh for these hypotheses, but not fresh price data.

## Events (built before this file; code `scripts/m13_build_events.py`)

| Code | Event | Source | Rule |
| --- | --- | --- | --- |
| 13D | Activist stake | Initial SC 13D / SCHEDULE 13D where the CEF is the subject | Drop 13Ds on preferred shares and those filed by banks, insurers or fund sponsors (they buy auction-rate/VRDP preferreds). First filing per filer-fund pair in 365 days. |
| PROXY | Proxy fight | PREC14A / DEFC14A on the CEF filed by someone other than the fund | First per fund in 365 days |
| TENDER | Issuer tender offer | SC TO-C / SC TO-I filed by the fund | An offer = first SC TO-C or SC TO-I with no tender filing in the prior 60 days; announcement = that filing; completion = last SC TO-I/A of the cluster |
| RIGHTS | Rights offering | Full-text search: 497 / 424B2 / 424B3 / 497AD with "subscription rights", "record date", "rights offering"; first per fund in 180 days, and the filing must state a rights ratio ("one right for each share" etc.) | |
| LIQ | Liquidation proposal | Full-text search: PRE 14A / DEF 14A / DEFA14A with "plan of liquidation"; first per fund in 365 days | |

## The six primary hypotheses (one Holm family)

| # | Event | Position | Window (trading days) | Predicted sign of BHAR |
| --- | --- | --- | --- | --- |
| H1 | 13D | Long fund, short benchmark | t+1 to t+127 (126 days) | + |
| H2 | PROXY | Long | t+1 to t+127 | + |
| H3 | TENDER announcement | Long | t+1 to the completion date + 1, capped at 60 days | + |
| H4 | After TENDER completion | Short fund, long benchmark | completion + 1 to + 64 (63 days) | − (fund lags) |
| H5 | RIGHTS | Short | t+1 to t+22 (21 days) | − |
| H6 | LIQ | Long | t+1 to the fund's last price day − 1, capped at 252 days | + |

**Test.** Mean BHAR across events; standard errors clustered by calendar quarter of the event.
Dev: two-sided p, Holm across H1-H6 at 5%. Holdout: one-sided p in the predicted direction.

## Costs

- Fund leg: 25 bp per side (20 bp half spread + 5 bp slippage), so 50 bp round trip. CEF event
  names are small, so every result is also shown at 2x costs.
- Benchmark leg: 6 bp per side (as an ETF-like hedge).
- Short fund legs (H4, H5): 200 bp a year borrow, pro rata.
- **Net per event** = sign x BHAR − costs.
- **Calendar-time strategy.** Each day hold every open position at equal weight (one unit
  gross per open event, rescaled to one unit total); report the annualized net return, its
  Newey-West t (3 lags on monthly returns), and the share of months with an open position.

## Pass rules (all three needed)

1. Dev: Holm-adjusted p < 0.05 with the predicted sign.
2. Holdout: one-sided p < 0.05 in the predicted sign.
3. Holdout: mean net per event > 0 **and** calendar-time net annualized return > 0 at base costs.

A hypothesis that passes 1 and 2 but fails 3 is "real but not tradeable as specified".

## Secondary (reported, not in the Holm family)

- H1 restricted to known CEF activists (Saba, Karpus, Bulldog, City of London, Western
  Investment, Lazard, Laxey and others listed in the code) and to the first activist 13D on a
  fund in a year.
- H3 split into first-time vs. repeat (periodic) tender programs.
- Reorganization proposals (PRE 14A / DEF 14A with "agreement and plan of reorganization"):
  long 252 days, sign not predicted (fund may be target or acquirer).
- Discount change over each window for live funds (Yahoo NAV), to show the mechanism.
- Event counts, funds dropped for no price, and capacity (median dollar volume of event funds).

## Amendment 1 (2026-12-10, after a partial dev run, before the full dev run and the holdout)

While checking the engine on development data (live funds only, dead-fund prices still
downloading), H5 looked very strong (short rights-offering funds: +4% in 21 days). Data
validation then showed why: the rights **record date is a median 8 days after** the filing we
date the event by, so the ex-rights price drop usually falls inside the window. That drop is not
a gain to a short seller, who must hand the rights (or their value) to the share lender. The
pre-registered H5 is therefore mechanically biased and is replaced, for both dev and holdout, by:

- **H5 (amended).** Entry at the close of the later of t+1 and the first trading day after the
  record date (record date parsed from the same filing). Exit 21 trading days later. Short
  fund, long benchmark, predicted sign −. Events whose record date cannot be parsed are dropped
  (157 of 276 parse).

The original H5 is still reported, labelled "biased (ex-rights)". Nothing else changes.
