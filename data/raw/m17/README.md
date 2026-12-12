# M17 token-unlock calendar (Dec 11, 2026)

Source: DefiLlama emissions-adapters outputs. The GitHub repo DefiLlama/emissions-adapters is no longer public
(clone returns "Repository not found"; only stale third-party forks remain), and DefiLlama's emissions API is paid (HTTP 402).
DefiLlama still publishes each adapter's built output at https://defillama-datasets.llama.fi/emissions/<protocol>
(list: /emissionsProtocolsList), so I took those (raw/, 378 files) instead of running the adapters. Rebuild: python3 build_unlocks.py

- unlock_events.csv: one row per cliff (protocol, timestamp, section) and per linear segment (start, end, rate_per_week, amount = rate x weeks).
  Built from metadata.unlockEvents, which is the documented schedule (data_basis = documented_schedule). On-chain/realtime-only
  sections are not in it; they are listed per protocol in protocol_meta.sections_only_in_chart.
  Helper columns: pct_of_max_supply, section_n_cliffs and section_median_gap_days (small regular cliffs are emissions, not unlock events),
  after_2026_12_11 (scheduled future rows).
- protocol_meta.csv: token, supply, notes, incompleteSections. Sources are not in the published output.
- section_check.csv: schedule total vs DefiLlama's documented cumulative chart per section.
- failures.csv: protocols with no schedule events in the published output.
No price fields were read (unlockUsdChart ignored).
