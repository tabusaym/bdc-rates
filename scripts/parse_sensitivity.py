"""M6: parse every Item 7A extract into a long table of shock rows plus one
row of filing-level facts. Writes data/processed/rate_sensitivity_rows.csv and
data/processed/rate_sensitivity_filings.csv (both keyed by accession, with the
filing date as the point-in-time known date). Manual overrides from
config/sensitivity_overrides.yaml are applied last."""
import pandas as pd
import yaml

from bdc.features.sensitivity_collect import EXTRACT_DIR
import re

from bdc.features.sensitivity_parse import parse_prose, parse_prose_sensitivity, parse_table, resolve_unit, validate
from bdc.utils.paths import CONFIG, PROCESSED

idx = pd.read_csv(EXTRACT_DIR / "index.csv")
idx = idx[~idx.form.str.endswith("/A") | (idx.status == "ok")]
ov_path = CONFIG / "sensitivity_overrides.yaml"
ov = (yaml.safe_load(ov_path.read_text()) or {}) if ov_path.exists() else {}
rows, fil = [], []
for r in idx.itertuples():
    if r.status != "ok":
        if r.form.endswith("/A"):
            continue
        fil.append(dict(ticker=r.ticker, cik=r.cik, accession=r.accessionNumber, form=r.form,
                        period_end=r.reportDate, filed=r.filingDate, qc="no_section"))
        continue
    text = (EXTRACT_DIR / r.path).read_text()
    t = parse_table(text)
    o = ov.get(r.accessionNumber, {})
    if "rows" in o:
        t.rows, t.unit_mult, t.kind = o["rows"], o.get("unit_mult", 1.0), "change"
    for k in ("unit_mult", "horizon", "kind"):
        if k in o:
            setattr(t, k, o[k])
    source = "table"
    if not t.rows or validate(t) == ["no_net_column"]:
        pr = parse_prose_sensitivity(text)
        if pr:
            t.rows, t.unit_mult, t.kind, t.horizon, source = pr, 1.0, "change", "annual", "prose"
    flags = validate(t) if not o.get("no_table") else ["no_table_confirmed"]
    if source == "prose":
        flags = [f for f in flags if f != "unit_unknown"] + ["prose"]
    p = parse_prose(text)
    p.update(o.get("facts", {}))
    if t.rows and (p.get("no_material_change") and not t.rows):
        flags.append("refers_to_prior")
    if not t.rows and p.get("no_material_change"):
        flags = ["refers_to_prior"]
    fil.append(dict(ticker=r.ticker, cik=r.cik, accession=r.accessionNumber, form=r.form,
                    period_end=r.reportDate, filed=r.filingDate, n_rows=len(t.rows), kind=t.kind, horizon=t.horizon, source=source,
                    pct_basis=("nii" if source == "prose" or re.search(r"net\s+(investment|interest)|net\s+of|net\s+income|net\s+increase", t.header, re.I)
                               else "income") if any("pct" in x for x in t.rows) else None,
                    unit_mult=t.unit_mult, qc=";".join(flags), note=o.get("note", ""),
                    **{k: v for k, v in p.items() if k != "no_material_change"}))
    if t.kind == "change" and not o.get("no_table"):
        for x in t.rows:
            rows.append(dict(ticker=r.ticker, cik=r.cik, accession=r.accessionNumber, period_end=r.reportDate,
                             filed=r.filingDate, **x, unit_mult=t.unit_mult, horizon=t.horizon))
rows, fil = pd.DataFrame(rows), pd.DataFrame(fil)

# shares outstanding from the cover page: forward-fill gaps, drop >5x jumps that revert
sh = pd.read_csv(EXTRACT_DIR / "cover_shares.csv").drop_duplicates("accession")
fil = fil.merge(sh, on="accession", how="left").sort_values(["ticker", "filed", "accession"])
for k, v in ov.items():
    if "cover_shares" in v:
        fil.loc[fil.accession == k, "cover_shares"] = v["cover_shares"]
g = fil.groupby("ticker").cover_shares
prev, nxt = g.transform(lambda x: x.shift(1).ffill()), g.transform(lambda x: x.shift(-1).bfill())
odd = (fil.cover_shares < 0.2 * prev) & (fil.cover_shares < 0.2 * nxt) | (fil.cover_shares > 5 * prev) & (fil.cover_shares > 5 * nxt)
fil.loc[odd, "cover_shares"] = float("nan")
fil["shares"] = fil.groupby("ticker").cover_shares.ffill()

# check every table's unit against per-share size (see resolve_unit)
hmult = {"annual": 1.0, "quarter": 4.0}
inc100 = {}
for acc, d in rows.groupby("accession"):
    d = d.dropna(subset=["income"]) if "income" in d else d.iloc[0:0]
    if len(d):
        j = d.income.abs().idxmax()  # largest line: least affected by floors and rounding
        inc100[acc] = d.loc[j, "income"] * 100 / abs(d.loc[j, "shock_bp"])
last = {}
units, notes = [], []
for r in fil.itertuples():
    if r.accession in ov and "unit_mult" in ov[r.accession]:
        u, n = ov[r.accession]["unit_mult"], "unit_override"
    elif r.accession in inc100:
        u, n = resolve_unit(r.unit_mult, inc100[r.accession], r.shares, hmult.get(r.horizon, 1.0), last.get(r.ticker, float("nan")))
    else:
        u, n = r.unit_mult, ""
    if u == u and r.accession in inc100:
        last[r.ticker] = u
    units.append(u)
    notes.append(n)
fil["unit_mult"] = units
fil["qc"] = [";".join(x for x in (q, n) if isinstance(x, str) and x) for q, n in zip(fil.qc.fillna(""), notes)]
fil["qc"] = fil.qc.str.replace("unit_unknown;?", "", regex=True).where(fil.unit_mult.notna(), fil.qc).str.strip(";")
rows = rows.drop(columns=["unit_mult", "horizon"]).merge(fil[["accession", "unit_mult", "horizon", "shares"]], on="accession")
for c in ["income", "expense", "net", "net_after_fees"]:
    if c in rows:
        # $ thousands, annualised (a few early tables show a three-month impact)
        rows[c + "_k"] = rows[c] * rows.unit_mult * rows.horizon.map(hmult)
        rows[c + "_ps"] = rows[c + "_k"] * 1000 / rows.shares
if "nii_ps" in rows:  # tables / prose that give only the per-share figure
    rows["net_ps"] = rows["net_ps"].fillna(rows["nii_ps"] * rows.horizon.map(hmult))
rows.to_csv(PROCESSED / "rate_sensitivity_rows.csv", index=False)
fil.to_csv(PROCESSED / "rate_sensitivity_filings.csv", index=False)
print(fil.groupby("ticker").qc.value_counts().unstack(fill_value=0).T.to_string())
