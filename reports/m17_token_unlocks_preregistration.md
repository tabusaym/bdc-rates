# M17 pre-registration: scheduled token unlocks

Written 2026-12-11, **before any token price was downloaded or looked at**. The commit that adds
this file is the time stamp. The unlock calendar was built first (from schedules only; no price
fields were read). Anything not written here is exploratory and will be labelled that way.

## Question

Do crypto tokens underperform around scheduled unlocks of insider (team, investor, advisor)
tokens, and does a trade timed off the public schedule pay after realistic costs? A published
industry study (Keyrock, 2025, ~16,000 unlocks, 40 tokens, ETH-normalised) reports declines that
start about 30 days before an unlock and fade about 14 days after. This test asks whether that
holds out of sample on a broader, rule-built event list, and whether it survives costs and the
access a US retail trader actually has.

## Data

- **Unlock calendar.** DefiLlama's published emissions output for every protocol it tracks
  (`defillama-datasets.llama.fi/emissions/<protocol>`), downloaded 2026-12-11: 378 protocols,
  366 with schedule events, 55,276 rows (43,126 cliff events, 12,150 linear segments). Only
  DefiLlama's *documented* schedules are used; sections DefiLlama tracks only on-chain (mostly
  farming and staking rewards) are absent. Each row has protocol, token id, date, DefiLlama
  category (insiders, privateSale, publicSale, airdrop, farming, noncirculating, liquidity,
  Uncategorized), section name, amount, and max supply.
- **Prices.** DefiLlama coins API (`coins.llama.fi/chart`) daily USD prices by CoinGecko id, for
  each event token plus BTC and ETH. One price per UTC day (the first point after 00:00).
- **Returns.** Daily log-free simple returns; any daily |return| > 80% is set to missing.

## Known biases (stated now)

1. **Survivorship and look-ahead in the calendar.** DefiLlama's list is today's list, and
   schedules are today's documented versions. Dead tokens are under-represented and some past
   schedules may have been revised. Direction: survivors did better than average, which works
   *against* finding post-unlock underperformance, but revisions could go either way.
2. **Public schedule, not actual sales.** A scheduled unlock is not proof that anyone sold.
3. The pre-unlock effect is published, so it may have been arbitraged away in recent years.

## Events (code `scripts/m17/build_events.py`)

- **Insider cliff.** A cliff row whose DefiLlama category is `insiders` or `privateSale`. Rows
  for the same token on the same date are summed into one event.
- **Size.** Event amount / token max supply (as given by DefiLlama). If max supply is missing,
  the schedule's total amount is used instead.
- **Primary event set.** Insider cliffs with size >= 0.5% of max supply.
- **Spacing.** For each token, an event is kept only if no other kept primary event for that
  token falls in the previous 25 days (so monthly schedules stay in; daily dribbles merge into
  the first one in a 25-day span).
- **Tradeability (needs prices, checked mechanically, not by eye).** On day t-31 the token must
  have a price, at least 150 priced days of history, and a market cap proxy (price x schedule
  cumulative unlocked amount, all sections) of at least $50M. Events failing this are counted
  and dropped.
- Day t is the scheduled unlock date (UTC). All windows are calendar days (crypto trades daily).

## Benchmark and abnormal return

Benchmark = equal-weight BTC and ETH daily return. For each event, beta is estimated by OLS of
the token's daily return on the benchmark over days t-210 to t-31 (at least 90 priced days; if
fewer, beta = 1). Abnormal return over a window = buy-and-hold token return minus
beta x buy-and-hold benchmark return (BHAR). A window needs at least 90% of its days priced.

## Samples (time split, fixed now)

| Sample | Unlock dates | Role |
| --- | --- | --- |
| Dev | 2020-01-01 to 2024-06-30 | Development; Holm family |
| Holdout | 2024-07-01 to 2026-10-31 | Untouched until all dev results are committed; run once |

## Primary hypotheses (one Holm family)

| # | Trade | Window (entry close to exit close) | Predicted sign of token BHAR |
| --- | --- | --- | --- |
| H1 | Short token, long beta x benchmark, ahead of the unlock | t-31 to t-1 (30 days) | − |
| H2 | Short through the unlock | t-1 to t+14 (15 days) | − |
| H3 | Long the rebound after the unlock | t+14 to t+44 (30 days) | + |
| H4 | Size dose-response: OLS of BHAR(t-31, t+14) on log(size) | — | slope < 0 |

**Test.** Mean BHAR across events, standard errors clustered by calendar month of the unlock
(H4: same clustering). Dev: two-sided p, Holm across H1-H4 at 5%. Holdout: one-sided p in the
predicted direction.

## Costs

Two access routes, both reported; the **perp route is the base case** for pass rule 3.

- **Perp route (short or long via perpetual futures).** 10 bp fee + 20 bp slippage per side
  (60 bp round trip). Funding: shorts pay 10% a year, pro rata (conservative; alt funding often
  pays shorts, but turns negative when hedgers crowd in before unlocks). Benchmark hedge
  leg: 5 bp per side. Note: a US retail account can reach US perps on only ~13 large coins
  (Coinbase Derivatives); most unlock tokens are reachable only on offshore venues that bar US
  persons. So a pass here is "tradeable by a non-US or institutional account".
- **US retail spot route ("sell before, rebuy after").** For a holder: 40 bp fee + 20 bp spread
  per side (120 bp round trip), no hedge leg, no funding. The gain is a loss avoided, not a
  stand-alone trade.
- Every result is also shown at 2x costs.
- **Calendar-time strategy.** Each day hold every open position at equal weight (one unit
  gross per open event, rescaled to one unit total); annualized net return, Newey-West t (3 lags
  on monthly returns), share of months with an open position.

## Pass rules (all three needed, per hypothesis)

1. Dev: Holm-adjusted p < 0.05 with the predicted sign.
2. Holdout: one-sided p < 0.05 in the predicted sign.
3. Holdout: mean net per event > 0 **and** calendar-time net annualized return > 0, perp route,
   base costs.

Passing 1 and 2 but failing 3 = "real but not tradeable as specified".

## Secondary (reported, not in the Holm family)

- H1-H3 split by category (insiders vs privateSale) and by first cliff of a section vs repeats.
- Looser threshold (size >= 0.1%) and stricter (>= 2%).
- All non-insider cliffs >= 0.5% (airdrop, publicSale, ecosystem) as a placebo-like contrast.
- ETH-only benchmark with beta = 1 (Keyrock's normalisation).
- Event counts at each filter step; capacity note.
- Exchange-deposit sharpening (insider wallets sending to exchanges, via Allium) is **deferred**:
  Allium's exchange-label table was unavailable on 2026-12-11. If it is restored, it will get its
  own pre-registration before use.

## Amendment 1 (2026-12-11, after building the event list, before any price download)

DefiLlama labels 19,468 calendar rows "Uncategorized", including some plainly insider sections
("Investors", "Team", "Team & advisors", "Private sale claims", "Core contributors"). The insider
rule is widened to also take Uncategorized cliff rows whose section name matches
`team|investor|advisor|founder|core contributor|private sale|strategic sale|seed|kol round|backers|early contributor`
and does not contain "(incentives)". This adds 88 of 2,776 aggregated insider cliffs >= 0.5%
(all years). The event-builder output before prices: 2,776 insider cliff-days >= 0.5% of max
supply on 222 tokens; 1,738 fall in 2020-01-01 to 2026-10-31 (before the spacing and
tradeability filters). Nothing else changes.

## Data fix 1 (2026-12-12, after a first dev run, before the holdout)

The first dev run showed only 88 of 331 events with a usable window, beta stuck at 1 and no
2022 events. Cause: DefiLlama's daily price points fall a few seconds either side of midnight
UTC, and the downloader dated them by the calendar day of the timestamp, so ~10% of days
(including BTC/ETH days) went missing and doubled up. Fix: date each point by the *nearest*
UTC midnight (prices re-downloaded; coverage now ~99%). No rule changed. The dev numbers
reported are from the fixed data; the buggy run's numbers are not used.
