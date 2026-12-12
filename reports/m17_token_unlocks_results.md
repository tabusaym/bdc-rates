# M17: scheduled token unlocks, results

Run 2026-12-12. Protocol: [m17_token_unlocks_preregistration.md](m17_token_unlocks_preregistration.md)
(Amendment 1 before prices; Data fix 1 before the holdout). Code: `scripts/m17/`. Outputs: `reports/m17/`.
Commit order: pre-registration → calendar + amendment → prices + engine + data fix + dev results → holdout (this).

## Bottom line

**No hypothesis passes all three pre-registered rules.** Tokens do fall around insider unlocks
relative to BTC/ETH, but they fall about as much in the weeks *after* the unlock, and on days
far from any unlock. The weakness belongs to the type of token (one still paying out vested
supply), not to the unlock date. The timing trade the published research suggests
(short 30 days before, re-buy 14 days after) does not hold up:

- **H1, short in the 30 days before an unlock:** +4.0% per event in dev (t = 1.9, Holm p = 0.16)
  and +3.6% in the holdout (t = 1.5, one-sided p = 0.06). It fails both tests. Calendar-time
  net results switch sign between the two periods (−9%/yr dev, +24%/yr holdout).
- **H2, short from the day before to 14 days after:** fails dev (+1.5%, Holm p = 0.42), but is
  strong in the holdout (+3.6%, t = 3.3; net +2.5%/trade on perps; calendar-time +50%/yr,
  t = 1.7). Under our rules that is a holdout-only result and does not count, like the M14
  activist 13D near miss.
- **H3, buy the rebound 14-44 days after:** wrong sign in both periods (−2.0% dev, −6.0% holdout).
  There is no rebound. Following the published "re-enter 14 days after" advice would have lost money.
- **H4, bigger unlocks hurt more:** slope negative in both periods (dev Holm p = 0.08; holdout t = −1.0). Not significant.

## Results (primary set: insider cliffs >= 0.5% of max supply, tradeable at t−31)

Signed BHAR: + means the trade made money. Short trades are hedged with beta × (BTC+ETH)/2.

| # | Trade | Dev n | Dev signed BHAR (t) | Holm p | Holdout n | Holdout (t) | one-sided p | Net/trade perp | Net spot route | Calendar net/yr (t) | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| H1 | Short t−31→t−1 | 406 | +4.0% (1.9) | 0.16 | 597 | +3.6% (1.5) | 0.063 | +2.1% | +2.2% | +24% (0.9) | Fail |
| H2 | Short t−1→t+14 | 405 | +1.5% (1.3) | 0.42 | 596 | +3.6% (3.3) | 0.0005 | +2.5% | +2.0% | +50% (1.7) | Fail rule 1 (holdout only) |
| H3 | Long t+14→t+44 | 406 | −2.0% (−0.8) | 0.42 | 596 | −6.0% (−3.1) | 0.999 | −7.6% | −7.5% | −58% (−3.3) | Fail (wrong sign) |
| H4 | Slope on log size | 406 | −0.046 (−2.3) | 0.08 | 596 | −0.017 (−1.0) | 0.15 | | | | Fail |

Holdout costs at 2x: H1 +0.6%, H2 +1.4% per trade. Events dropped (dev / holdout): no price at
t−31 90 / 50, under 150 days of history 63 / 24, market cap proxy under $50M 163 / 271.
Typical per-event spread is wide: 5th to 95th percentile of H1 BHAR is about −45% to +36%.

## Why the timing doesn't matter (exploratory, not pre-registered)

`scripts/m17/explore_baseline.py`: mean daily abnormal return of the same tokens, scaled to 30 days.

| Window | Dev | Holdout |
| --- | --- | --- |
| 30 days before unlock | −4.0% | −4.2% |
| Unlock day to +14 | −3.3% | −12.3% |
| +15 to +44 | −1.0% | −8.1% |
| "Quiet" days (no cliff >= 0.1% within 45 days) | +2.6% | −3.5% |

In 2020-24, the pre-unlock month was about 6.5 points worse than quiet days, which matches the
published finding. In 2024-26, after the finding was widely circulated, it is under 1 point
worse. The unlock-day window is still bad, but so are the weeks after. The figure
(`reports/figures/m17_unlock_car.png`) shows a nearly straight downward line from t−45 to t+45.
Secondary splits (first cliff of a section, size >= 2%, insiders vs private sale, non-insider
contrast) are in `reports/m17/*_results.csv`. The non-insider cliffs look about the same as
the insider ones, which again points to a general token effect rather than insider selling.

## Can a US retail trader use it?

Mostly no. Shorting needs perps, and US-accessible perps (Coinbase Derivatives) list only about
13 large coins. Most of the unlock tokens here (ARB, OP, APT, TIA, STRK, etc.) are on offshore
venues that bar US persons. For a holder, the "sell before, rebuy after" route saved about
+2% per event in the holdout (H1 and H2) after 1.2% round-trip costs. But the bigger lesson
from H3 and the quiet-day numbers is to avoid holding tokens with large vesting schedules at
all, not to time around the unlock.

## Caveats

- The calendar is DefiLlama's *current* list and documented schedules (survivorship, possible
  revisions). Dead tokens are under-represented, so the real bleed is probably worse.
- Prices are DefiLlama aggregates (one daily snapshot near 00:00 UTC), not exchange closes.
  There is no volume data, so the liquidity filter is a market cap proxy.
- The exchange-deposit add-on (do insider wallets send tokens to exchanges?) was not run:
  Allium's old label table is gone. Its docs now name `allium_identity.common.address_labels`;
  plan access is unconfirmed.
- Both periods are now spent.
