"""M2 validation: (1) filing NAV vs independently parsed earnings-release NAV,
(2) spot-check sheet with EDGAR links for 5 BDCs, for a human to verify."""
import pandas as pd
from bdc.utils.paths import INTERIM, PROCESSED, REPORTS

nav = pd.read_parquet(PROCESSED / "nav_pit.parquet")
rel = pd.read_parquet(INTERIM / "edgar" / "release_values.parquet").dropna(subset=["nav_ps", "nav_period"])
rel = rel[~rel.nav_estimate]
m = nav.merge(rel[["cik", "nav_period", "nav_ps", "known_date", "accession"]].rename(
    columns={"nav_period": "period_end", "nav_ps": "rel_nav", "known_date": "rel_date", "accession": "rel_acc"}), on=["cik", "period_end"])
# a release can mention several periods; keep the release closest after period end
m = m[m.rel_date > m.period_end].sort_values("rel_date").drop_duplicates(["cik", "period_end"])
m["agree"] = (m.nav_ps - m.rel_nav).abs() <= 0.011
by_src = m.groupby("nav_source").agree.agg(["size", "mean"]).round(3)
print("filing NAV vs release NAV, same period:\n", by_src.to_string())
print("overall agreement", round(m.agree.mean(), 3), "on", len(m))
m[~m.agree][["cik", "period_end", "nav_ps", "nav_source", "rel_nav", "rel_date", "rel_acc"]].to_csv(REPORTS / "m2_filing_vs_release_disagreements.csv", index=False)

u = pd.read_parquet(PROCESSED / "universe.parquet").set_index("cik")
picks = {1287750: "ARCC", 1396440: "MAIN", 1422183: "FSK", 817473: "ACAS", 1287032: "PSEC"}
lines = ["# M2 spot-check sheet", "", "Open each link and confirm the NAV per share on the balance sheet. "
         "`known_date` is the first day the value was public (earnings release or 10-Q/10-K).", "",
         "| BDC | Period end | NAV/share | Source | Known date | Filing |", "| --- | --- | --- | --- | --- | --- |"]
for cik, t in picks.items():
    g = nav[(nav.cik == cik)]
    g = g[g.period_end.dt.year.isin([2013, 2016, 2020, 2024])].groupby(g.period_end.dt.year).head(1)
    for r in g.itertuples():
        acc = r.own_accession
        url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace('-', '')}/{acc}-index.htm"
        lines.append(f"| {t} | {r.period_end.date()} | {r.nav_ps:.2f} | {r.nav_source} | {r.known_date.date()} | [{acc}]({url}) |")
(REPORTS / "m2_spot_checks.md").write_text("\n".join(lines) + "\n")
print("\n".join(lines))
