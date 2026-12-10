# M13 results: buying tokenized funds below NAV on exchanges (USDY, ONyc)

Run Dec 10, 2026. Rules: `reports/m13_tokenized_preregistration.md` (committed 87ad058 before any hourly data; one logged
deviation: hours more than 10% from NAV dropped, 7 of about 30,000). Dev run and frozen thresholds: commit 8bb07cb. Holdout run once
after that. Code: `src/bdc/m13/backtest.py`. Data: Allium hourly DEX trades (pulled on Taha's Mac, `data/raw/m13/`), issuer daily NAV,
FRED DTB3.

## Verdict

**No strategy passes.** The best one, an eligible non-US investor buying USDY below NAV on an exchange and redeeming it with Ondo,
made money per dollar in both periods (holdout: +0.74% per trade after costs, about 36% a year on capital in use, t = 2.4). But under
the pre-registered size limit it only traded about $27,000 a month, far under the $100,000 bar, for $2,982 of profit over 16.5 months.
Buying cheap and waiting to sell higher on the same exchange (Holder) earned nothing. Moving USDY between bridged chains
(Cross-chain) earned too little to matter.

The gap is real, but it was large only while it lasted on one chain (Sui, Jul 2025 to Feb 2026), and the people who could close it
needed KYC, a non-US bank and a week of waiting. US investors (Taha, RiverNorth) can't legally hold USDY.

![USDY by chain](figures/m13_usdy_by_chain.png)

## Holdout (Jul 1, 2025 to Nov 14, 2026), thresholds frozen from dev

| Strategy | Threshold | Trades | Mean excess per trade | Excess a year on capital in use | t (weekly) | Traded a month | Profit | Pass |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Redeemer (buy, redeem at NAV in 7 days) | 0.25% | 123 | +0.74% | +36% | 2.41 | $27,331 | $2,982 | No (size) |
| Holder (buy, sell when the gap closes) | 0.75% | 30 | +0.03% | +2.2% | 0.28 | $5,642 | $131 | No |
| Cross-chain (bridged chains only) | 0.25% | 81 | +0.19% | n.m. (hours held) | 1.84 | $4,168 | $228 | No |

Redeemer profit by chain: Sui $2,309 (64 trades), Solana $403, Ethereum $194, Arbitrum $55, Sei $21. By month: $1,242 in Jul 2025,
$100 to $400 a month through Oct 2025, near zero from Mar to Aug 2026.

## Dev (Feb 1, 2024 to Jun 30, 2025)

| Strategy | Best threshold | Trades | Mean excess per trade | t (weekly) | Traded a month | Profit |
| --- | --- | --- | --- | --- | --- | --- |
| Redeemer | 0.25% | 78 | +0.50% | 2.92 | $18,345 | $1,546 |
| Holder | 0.75% | 19 | +0.38% | 0.74 | $2,951 | $123 |
| Cross-chain | 0.25% | 34 | +0.44% | 1.84 | $2,170 | $98 |

## The gap itself (descriptive)

- Sui minus Solana daily price gap: dev mean +0.87 points (Sui at a premium, spring 2025), holdout mean -0.84 points (Sui at a
  discount). Half-life of the gap: about 21 days in dev, 6 days in holdout.
- Sui went from a premium of up to 2.4% (Mar to May 2025) to a discount right after the Cetus exploit (May 22, 2025), reaching about
  3.4% below NAV in Oct 2025, then narrowed to about 0.3% to 0.5% by late 2026. Solana and Sei stayed within about 0.5%.
- Capacity, exploratory (not part of the test): in the holdout, Sui hours priced at least 0.25% below NAV traded $146M at an
  average 1.5% discount, $110M of it from Jul to Oct 2025. A trader allowed to take 10% of that volume with overlapping positions
  would have traded about $15M and made very roughly $190,000, almost all in four months. The pre-registered one-position-per-chain
  rule (needed because redemption takes a week) is what kept the tested version small.
- Solana's price drifts below NAV between jumps (a sawtooth, 2024): the exchange price lags the daily NAV accrual, then catches up.

## Limits

- Hourly volume-weighted prices are not executable quotes; the 0.10% cost per swap and the 10%-of-volume cap are the guard.
- Sui's bridged-USDC pools (the main Sui market before Nov 2024, $413M traded) are excluded as pre-registered, so Sui enters only
  from Nov 2024.
- Redemption assumes an investor already onboarded with Ondo (KYC, non-US bank, $500 minimum, past any lockup). ONyc was tested only
  as Holder because its redemption terms were not checked.

## What this means

- For Taha's own trading: nothing to trade. USDY is closed to US persons, and the US-accessible tokens have no secondary market.
- For RiverNorth and recruiting: a clean, pre-registered example that a tokenized fund without open redemption trades like a
  closed-end fund. A 1% to 3% discount opened on one chain when its market was hit and arbitrage was gated, lasted months, and closed
  as volume left. It was capturable at small size by a qualified non-US redeemer.
- Next clean check: paper-track the Sui and Solana gaps from Jan 2027.
