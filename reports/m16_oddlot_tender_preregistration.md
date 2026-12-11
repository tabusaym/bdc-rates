# M16 pre-registration: odd-lot tender offers (a trade only small investors can make)

Written 2026-12-11, **before any offer list or price was pulled**. The commit that adds this file
is the time stamp.

## Why this idea

When a company buys back its own shares through a tender offer, the offer usually says that holders
of fewer than 100 shares ("odd lots") who tender all of them are bought first, with no proration.
Large holders get prorated if the offer is oversubscribed, so they cannot capture the gap between
the market price and the tender price. A holder of 99 shares can. If the stock trades below the
price the company will pay, buying 99 shares and tendering them locks in that gap, unless the offer
is cancelled. The edge is capped at 99 shares per offer, which is exactly why no fund arbitrages
it away. It is the "many small positive-EV bets" idea from Taha's Quant VC paper, applied where
the odds are close to certain and the price is set by a contract.

## Offer list (built after this file)

- **Source:** EDGAR full-text search (2001 onward) for `"odd lots"` in issuer tender filings
  (SC TO-I, SC TO-I/A). An *offer* = the first SC TO-I by a filer after 90 days with no tender
  filing from it, plus all its amendments.
- **From the Offer to Purchase:** class of security, ticker and exchange, offer type
  (fixed price, or Dutch auction with a range `[low, high]`), scheduled expiration date.
- **From the last amendment (final results press release):** completed or terminated, final
  expiration date, final purchase price `P*`.
- **Kept:** offers for common stock (or ADS) listed on a US exchange, with a parsed price, a
  final outcome, and a daily price series (Tiingo, else Yahoo) covering the entry day.
  Funds (CEFs, BDCs) are kept and flagged. Offers that are parsed but cannot be priced are
  counted and reported. Parse quality is checked by hand on 20 random offers before prices are
  looked at.

## The trade

- **Entry:** close of the 3rd trading day before the final expiration date (time to buy, settle
  and send the tender instruction).
- **Buy rule (uses only information known at entry):** enter if the entry close is below the
  *guaranteed* price: the fixed price, or the **low end** of a Dutch auction range. (An odd-lot
  holder who tenders "at the purchase price" gets `P*`, which is at least the low end.)
- **Payoff:** if completed, `P*` paid on the expiration date + 5 trading days. If terminated, sell
  at the close of the first trading day after the last amendment (or after expiration if none).
- **Return per trade:** payoff / (entry close × (1 + half spread)) − 1, minus the per-tender fee
  ÷ position size. Position = 99 shares.
- **Half spread:** 25 bp if the 20-day median dollar volume ≥ $1M, else 100 bp.
- **Fee:** $0 (Interactive Brokers lists US voluntary corporate actions as free). Sensitivity:
  $25 per tender.

## Hypotheses (one Holm family)

| # | Offers | Predicted |
| --- | --- | --- |
| H1 | Dutch auctions that pass the buy rule | mean net return per trade > 0 |
| H2 | Fixed-price offers that pass the buy rule | mean net return per trade > 0 |

**Test.** t-test on per-trade net returns, standard errors clustered by calendar month of the
expiration. Dev: two-sided p, Holm across H1-H2 at 5%. Holdout: one-sided p.

## Samples (fixed now)

| Sample | Final expiration date | Role |
| --- | --- | --- |
| Dev | 2001-01-01 to 2013-12-31 | Development |
| Holdout | 2014-01-01 to 2026-11-30 | Run once, after dev results are committed |

## Pass rules (all four)

1. Dev: Holm p < 0.05, positive.
2. Holdout: one-sided p < 0.05.
3. Holdout mean net return > 0 at $25 fee.
4. **Worth doing:** holdout dollar profit ≥ $500 a year at 99 shares per offer. (A strategy can be
   real and still not worth a person's time; this rule says so in advance.)

## Secondary (reported, not part of the decision)

Annualized return per trade (days held); termination rate and loss when terminated; entry 1 and
5 days before expiration; Dutch auctions where the close is between the low and high end (needs a
guess of `P*`, so riskier); dollar profit per year by year; live offers open now.

## Known weaknesses, stated in advance

- Full-text search starts in 2001 and finds only filings whose text says "odd lots".
- Using the *final* expiration date for entry assumes you know an extension won't happen. If an
  offer is extended you simply hold longer; the payoff is unchanged, so the bias is in days held,
  not in return.
- Close prices, not quotes. 99-share orders get filled at the ask; the half-spread charge is meant
  to cover this, and for illiquid names it may not.
- Some brokers do not let clients tender odd lots with priority, or set early cut-offs. This is a
  practical risk, not modelled.
