"""Build the dividend-cut event list with announcement dates (M8).

Output: data/processed/dividend_cuts.parquet, reports/m8/cut_events.csv.
A candidate is dropped as 'not_a_cut' when the new amount had already been
declared as the regular amount before the previous payment (the previous
payment was regular + an extra paid on the same day).
"""
import sys
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import yaml

sys.path.insert(0, "src")
from bdc.events.announce import find_announcement  # noqa: E402
from bdc.events.cuts import find_cuts  # noqa: E402
from bdc.utils.paths import CONFIG, PROCESSED, REPORTS  # noqa: E402

cuts, sus = find_cuts()
u = pd.read_parquet(PROCESSED / "universe.parquet")
cuts = cuts.merge(u[["cik", "name", "category"]], on="cik", how="left")
cuts = cuts[cuts.category != "venture"].reset_index(drop=True)


def one(r):
    a = find_announcement(r.cik, r.ex_date, r.div_raw)
    # was the new amount already the declared regular level before the previous payment?
    pre = find_announcement(r.cik, r.prev_ex_date - pd.Timedelta(days=1), r.div_raw, lookback_days=200)
    a["already_regular_before"] = pd.notna(pre["announce_date"]) and any(
        k in (pre["snippet"] or "").lower() for k in ("regular", "quarterly", "monthly", "base"))
    a["pre_snippet"] = pre["snippet"]
    a["pre_announce_date"], a["pre_announce_accession"] = pre["announce_date"], pre["announce_accession"]
    return a


with ThreadPoolExecutor(4) as ex:
    res = list(ex.map(one, cuts.itertuples()))
ev = pd.concat([cuts, pd.DataFrame(res)], axis=1)
pre = ev[["pre_announce_date", "pre_announce_accession", "pre_snippet"]].rename(
    columns=lambda c: c.replace("pre_announce_", "announce_").replace("pre_snippet", "snippet"))
# the new amount was already declared before the previous payment:
#  - alongside a special/supplemental/additional amount -> the regular level did not fall
#  - otherwise (monthly payers declare three months ahead) -> a real cut, announced then
pre_extra = ev.pre_snippet.fillna("").str.lower().str.contains("special|supplemental|additional|totaling")
earlier = ev.already_regular_before & ~pre_extra
ev["status"] = "ok"
ev.loc[ev.already_regular_before & pre_extra, "status"] = "not_a_cut"
ev.loc[earlier, ["announce_date", "announce_accession", "snippet"]] = pre.loc[earlier, ["announce_date", "announce_accession", "snippet"]].values
ev.loc[(ev.status == "ok") & ev.announce_date.isna(), "status"] = "no_announcement_found"
rev = yaml.safe_load(open(CONFIG / "dividend_cut_review.yaml"))
key = list(zip(ev.cik, ev.ex_date.dt.strftime("%Y-%m-%d")))
drop = {(d["cik"], str(d["ex_date"])): d["reason"] for d in rev["drop"]}
ev["review_note"] = [drop.get(k) for k in key]
ev.loc[ev.review_note.notna(), "status"] = "dropped_in_review"
for f in rev.get("fix_cut_pct", []):
    ev.loc[(ev.cik == f["cik"]) & (ev.ex_date == pd.Timestamp(str(f["ex_date"]))), "cut_pct"] = f["cut_pct"]
ev["holdout"] = ev.ex_date >= "2025-01-01"
(REPORTS / "m8").mkdir(exist_ok=True)
ev.to_parquet(PROCESSED / "dividend_cuts.parquet", index=False)
ev.drop(columns=["snippet", "pre_snippet"]).to_csv(REPORTS / "m8" / "cut_events.csv", index=False)
print(ev.groupby(["holdout", "status"]).size())
