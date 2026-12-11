# M17 Allium feasibility (Dec 11, 2026)

Three tiny queries (LIMIT 10) through `Agents/scripts/allium_api.py`; saved-query ids in `m17_saved_queries.json`.

## (a) Labeled centralized-exchange addresses

- Table tried: `common.identity.entities` (key columns, from our Nov 17-18 use: `chain`, `address`, `category` (values include `cex`, `dex`, `dex_aggregator`, `lending`, `stablecoin`), `project`, `name`).
- Result today: both queries failed with "You used invalid tables: common.identity.entities". The same table worked on Nov 18 (`Data/raw/allium_edge_labels_2026-11-18.csv`), so it has been renamed, moved or taken off our plan since.
- Verdict: **not available right now under that name.** Next step (one query, not run because of the 3-query cap): list `information_schema` tables matching `%identity%` / `%label%` / `%entit%`, or ask Allium where the entity labels moved. Fallback: the Nov 18 labels we already hold cover only our own fund addresses, not exchange deposit wallets in general.

## (b) ERC-20 transfers on Ethereum

- Table: `ethereum.assets.erc20_token_transfers`: works.
- Key columns: `block_timestamp`, `block_number`, `transaction_hash`, `log_index`, `token_address`, `token_symbol`, `from_address`, `to_address`, `amount` (decimal-adjusted), `raw_amount`, `transaction_from_address`, `transaction_to_address`, `unique_id`. It also carries `usd_amount` / `usd_exchange_rate` (price-derived: leave out of M17 pulls to keep the pre-registration clean).
- Verdict: **feasible.** Filter on `token_address` and a `block_timestamp` window around each unlock to see unlocked tokens moving; to tell exchange deposits apart we still need (a).
