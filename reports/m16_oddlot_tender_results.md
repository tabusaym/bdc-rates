# M16: odd-lot tender offers, results

Run 2026-12-11. Protocol: [m16_oddlot_tender_preregistration.md](m16_oddlot_tender_preregistration.md),
committed (b511979) before the offer list or any price was pulled. Commit order: pre-registration →
offer list, frozen prices and dev results (98277ef) → holdout (run once) and this write-up.
Code: `scripts/m16/`. Data: `data/processed/m16/`. Outputs: `reports/m16/`.

## Bottom line

**Neither pre-registered trade passes. The mechanism is real, but the money is too small to matter.**

- **The pre-registered "sure thing" (buy only when the stock is below the lowest price the company
  can pay) almost never happens:** 5 Dutch auctions and 10-16 fixed-price offers in each 13-year
  period. Markets already price these offers. When the gap is big, it is because the market thinks
  the offer may be cancelled, and sometimes it is: MGM pulled its tender in March 2020 and the
  stock was 43% lower by the time you could sell.
- **The classic odd-lot play does work, but pays pocket money.** Buying 99 shares of a Dutch-auction
  stock that trades *inside* the price range 3 days before expiration and tendering earned
  +1.7% (2001-2013, t = 3.8) and +1.4% (2014-2026, t = 3.6) per trade in about 7 trading days, with
  no cancellations in these 96 offers. At 99 shares that is **$140-300 a year** in our sample. Even if
  we found every offer (we priced about 1 in 5 of the 860 EDGAR finds), it would be roughly
  $700-1,500 a year. This was a pre-listed secondary test, not part of the decision.
- **Pre-registered rule 4 did its job:** it said in advance that a real edge worth under $500 a year
  is not a strategy. Both primary trades fail it by a wide margin.

## Results (pre-registered)

Entry 3 trading days before expiration; 99 shares; half spread 25 bp (≥ $1M/day volume) or 100 bp.
p clustered by expiration month; dev two-sided (Holm), holdout one-sided.

| # | Trade | Dev n | Dev mean (t) | Holm p | Holdout n | Holdout mean (t) | Holdout net at $25 fee | Holdout $/yr ($0 / $25 fee) | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| H1 | Dutch auction, stock below the low end | 5 | +5.3% (5.4) | 0.012 | 5 | −1.5% (−0.1) | −4.4% | −$38 / −$48 | Fail (rules 2-4) |
| H2 | Fixed price, stock below the offer | 10 | +5.6% (2.2) | 0.056 | 16 | +3.7% (1.4) | −1.7% | +$31 / +$0.50 | Fail (rules 1-4) |

Medians are much lower than means (H2 holdout median +0.7%): a few large gaps (ADT 2022 +7.5%,
KBS REIT III +38%, which is a thinly traded REIT) carry the average.

## Secondary (pre-listed, not part of the decision)

| Trade (entry 3 days before expiry) | Dev n | Dev mean (t) | Holdout n | Holdout mean (t) | Holdout $/yr at $0 fee |
| --- | --- | --- | --- | --- | --- |
| **Dutch auction, stock inside the range** | 46 | +1.7% (3.8) | 50 | +1.4% (3.6) | ~$300 |
| Every Dutch auction, no buy rule | 63 | +0.9% (1.8) | 63 | +0.5% (0.6) | ~$220 |
| Every fixed-price offer, no buy rule | 13 | +3.6% (1.6) | 19 | +1.4% (0.5) | ~$6 |

Entering 1 or 5 days before expiration changes little. Using only offers whose expiration date is
stated in the results filing (not inferred from the schedule) gives the same picture.

## Why so little money

The 99-share cap is the whole reason the edge exists, and it is also the ceiling. A typical
qualifying stock costs $10-40, so one trade risks $1,000-4,000 and makes $15-60. Issuer tender
offers with odd-lot priority have also become rarer: 2-3 a year in our priced sample since 2024,
versus 9-12 a year in 2020-2022.

## Data and what was dropped

- 860 offers from EDGAR full-text search (2001-2026). 498 had a parsed price, a ticker, and were
  not NAV-based fund tenders or preferred-stock offers.
- Dropped before any return was computed: no stated or inferable expiration (187), no price series
  (117; mostly delisted companies Tiingo lacks), final price not resolvable against the stated range
  (19), price series not matching the company (12), coverage gaps (4), misparsed fixed price (1).
  **Kept: 158 offers.**
- **Data checks added after the dev run, before the holdout:** (1) the price series must agree within
  5% with the "last reported sale price" the offer itself states (it caught a reused ticker,
  COHR, and a bad Yahoo history for WW in 2007); (2) a fixed-price offer whose final price is below
  the stated price is a parse error. Neither looks at returns. Before these checks the dev sample
  showed H1 +11.3% (n 7) and H2 +5.3% (n 13), both Holm p = 0.0505; the two bad series were the
  largest "gains".
- Expiration dates are inferred from the original schedule plus extensions for about half the
  offers (~8% error rate where we could check). Prices are closes; 99-share orders may pay more.

## What it means

- **For Taha's own account:** the Dutch-auction odd-lot trade is a fine thing to do by hand when one
  comes up, for the learning, not the money. Rules: 99 shares or fewer, stock inside the range, tender
  "at the purchase price", check your broker's deadline (often a day before expiration) and fee
  (Interactive Brokers lists US voluntary corporate actions as free).
- **For a fund:** nothing. It does not scale, by design.
- **For the Quant VC framing:** many small positive-EV bets only add up if there are many of them
  and the tail risk is controlled. Here there are 2-12 a year and one cancellation (MGM) wipes out
  about 30 normal trades.
