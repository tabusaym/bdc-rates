# M13 pre-registration: buying tokenized funds below NAV on exchanges (USDY, ONyc)

Written Dec 10, 2026, before any hourly data was pulled. Committed to git before the data, so the commit time is the proof.
What we had already seen (monthly averages only, from the RiverNorth map's Allium pull, Nov 18, 2026): USDY on Sui traded
1.0% to 2.6% below NAV each month from Jul 2025 to Feb 2026, while Solana stayed within 0.25%; 2024 and early 2025 show smaller
Sui gaps both ways. That knowledge is why the holdout below is the later period: the rules are set on 2024 to mid-2025 and then
judged on the period with the big gap, without tuning to it. Scoping report: https://claude.ai/artifact/R2LaU9GJ4uV7kagsn7YXoq

## Question

Could an eligible investor have bought USDY or ONyc below NAV on decentralized exchanges and earned more than T-bills after costs?
(Taha, a US person, is not eligible for USDY. This is research, not a plan to trade.)

## Data

- Trades: Allium `<chain>.dex.trades`, USDY on sui, solana, sei, arbitrum, ethereum, mantle; ONyc on solana. Only trades against
  real dollar stablecoins identified by address: Circle USDC on each chain, plus USDG and USDT on Solana and EVM chains.
  Sui's bridged Wormhole USDC (`0x5d4b...::coin::COIN`) is excluded (thin, mispriced).
- Price: hourly volume-weighted price per chain (all qualifying pools together) = stablecoin amount / fund tokens. An hour counts
  if it has at least 2 trades and $1,000 of volume.
- NAV: issuer daily NAV (`issuer_nav_history_daily_2026-11-15.csv` in the map; Ondo for USDY, OnRe for ONyc), for the trade's
  UTC date; last known value if a date is missing.
- T-bill: FRED DTB3, daily, as the cost of money.
- Premium p = price / NAV - 1. Discount D = -p.

## Periods

- Dev: 2024-02-01 to 2025-06-30. Holdout: 2025-07-01 to 2026-11-14. Holdout run once, with the code frozen at a commit named in the
  results. Then paper tracking from Jan 2027.

## Strategies (all trade at the NEXT qualifying hour's price after the signal hour, never the signal hour itself)

1. **Redeemer (USDY only).** Signal: D >= T in hour h on a chain. Buy at hour h+1's price. Redeem at the NAV of entry date + 7 calendar
   days (Ondo: processed within 5 business days). One open position per chain; a new one only after the last is redeemed.
2. **Holder (USDY and ONyc).** Same entry. Sell on the same chain at the first later hour with D < T/4 (at the hour after that, h+1 rule),
   or after 90 days at the next qualifying hour. One open position per chain.
3. **Cross-chain (USDY, bridged chains only: solana, sei, arbitrum, ethereum, mantle).** Signal: in hour h, chain A's price is at least
   T below chain B's. Buy on A at h+1, sell on B at h+2 (bridge time). Sui is excluded: it is not on Ondo's bridge.

## Costs

- Each swap: 0.05% pool fee (the actual tiers are 0.01% to 0.05%) plus 0.05% price impact = 0.10% per swap.
- Network fees ignored (cents on Sui, Solana, Sei; at $10,000 or more, Ethereum gas is under 0.05%). Bridge: 0.05% extra on cross-chain.
- Redemption fee: 0. Every return is measured as excess over the T-bill for the days held.
- Size per trade: min($250,000, 10% of the entry hour's qualifying volume). Results in % per trade and in dollars.

## Choosing T

T is picked in dev, per strategy, from {0.25%, 0.50%, 0.75%, 1.00%}: the value with the largest sum of dollar excess profit. If no T
makes money in dev, the strategy still goes to the holdout at T = 0.50% and is expected to fail.

## Pass bar (holdout, per strategy)

All three:
1. Excess return over T-bills of at least 2% a year on capital in use, after costs.
2. t-statistic above 2 on weekly sums of dollar excess profit.
3. Average traded size of at least $100,000 a month.

## Also reported (descriptive, no pass/fail)

- Gap persistence: half-life of the Sui-minus-Solana price gap (AR(1) on daily averages), dev and holdout.
- Gross results (before costs), the number of trades, and which months the profit came from.
- Whether the Sui gap changed around the Cetus exploit (May 22, 2025).

## Known limits

- An hourly volume-weighted price is not a quote you could have traded at; the 0.10% impact charge and the size cap are the guard.
- Redemption needs KYC, a non-US bank, a $500 minimum and (for new subscriptions) a 40 to 50 day lockup; a secondary-market buyer
  is assumed to be already set up with Ondo.
- ONyc redemption terms were not checked, so ONyc is tested as Holder only.

## Deviations (logged before the holdout run)

1. Dec 10, after the first dev run: a few hourly prints were absurd (one Ethereum hour at 46x NAV made the Holder dev mean +211%).
   Hours more than 10% from NAV are dropped (7 of about 30,000 qualifying hours: 5 Ethereum, 1 Arbitrum, 1 Sui). Nothing else changed.
2. Note, no change: Sui's bridged Wormhole USDC pairs, excluded as pre-registered, were Sui's main USDY market before Nov 2024
   ($413M traded in total). So Sui enters the test only from Nov 2024, when Circle USDC pools began.
