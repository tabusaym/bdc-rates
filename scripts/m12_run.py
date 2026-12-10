"""M12: run the six pre-registered tests.

  python scripts/m12_run.py dev     # development samples only -> reports/m12/dev_results.csv
  python scripts/m12_run.py fresh   # fresh samples, once, after dev results are committed
"""
import subprocess
import sys

import numpy as np
import pandas as pd
from statsmodels.stats.multitest import multipletests

from bdc.m12 import core
from bdc.utils.paths import PROCESSED, REPORTS

stage = sys.argv[1]
OUT = REPORTS / "m12"
OUT.mkdir(exist_ok=True)

BDC_DEV = ("2013-01-01", "2024-12-31")
BDC_SEEN = ("2025-01-01", "2026-11-30")
F1 = ("2007-07-01", "2011-12-31")
CEF_DEV = ("2006-01-01", "2015-12-31")
CEF_DEV_C2 = ("2007-07-01", "2015-12-31")
CEF_OOS = ("2016-01-01", "2026-11-30")

etf = core.etf_returns()
R, A = core.bdc_panel("main")
E = core.eligible(A, 1e6)
CR, CA, CD = core.cef_panel()
CE = core.eligible(CA, 5e5)
CD_w = CD.resample("W-FRI").last()
Zc = core.zscore_weekly(CD_w)
w = pd.read_parquet(PROCESSED / "discount_weekly.parquet")
w = w[w.category != "venture"]
Zb = core.zscore_weekly(w.pivot_table(index=pd.to_datetime(w.week_end), columns="cik", values="discount"))
ins_pick, ins = core.insider_picker()

rows, series = [], {}


def add(h, sample, st, extra=None):
    rows.append(dict(hypothesis=h, sample=sample, **st, **(extra or {})))
    print(h, sample, {k: (round(v, 4) if isinstance(v, float) else v) for k, v in st.items()})


def run_b1(sample, Rx, Ex, win, cost=core.BDC_COST, h="B1"):
    st, net = core.credit_underreaction(core.ew_return(Rx, Ex), etf, *win, cost)
    add(h, sample, st)
    series[(h, sample)] = net


def run_monthly(h, sample, Rx, Ex, pick, win, cost=core.BDC_COST, hedge=None):
    m = core.long_vs_ew(Rx, Ex, pick, *win, cost, hedge=hedge)
    m.to_csv(OUT / f"{h}_{sample}_monthly.csv", index=False)
    add(h, sample, core.summarize_monthly(m))
    series[(h, sample)] = m.set_index("exec").net


if stage == "dev":
    run_b1("BDC-dev", R, E, BDC_DEV)
    ev = core.nav_events(R, E, "2012-06-01", BDC_DEV[1])
    ev = ev[ev.known_date >= BDC_DEV[0]]
    ev.to_csv(OUT / "B2_events_dev.csv", index=False)
    st = core.nav_drift_test(ev)
    m = core.long_vs_ew(R, E, core.nav_drift_picker(ev), *BDC_DEV, core.BDC_COST)
    m.to_csv(OUT / "B2_BDC-dev_monthly.csv", index=False)
    ms = core.summarize_monthly(m)
    add("B2", "BDC-dev", st, {f"strategy_{k}": v for k, v in ms.items() if k.startswith("net") or k in ("gross_ann", "avg_n_long")})
    run_monthly("B3", "BDC-dev", R, E, ins_pick, BDC_DEV)
    run_monthly("B4", "BDC-dev", R, E, core.bottom_tercile_picker(Zb), BDC_DEV)
    run_monthly("C1", "CEF-dev", CR, CE, core.bottom_tercile_picker(Zc), CEF_DEV, core.CEF_COST)
    run_b1("CEF-dev", CR, CE, CEF_DEV_C2, core.CEF_COST, h="C2")
    res = pd.DataFrame(rows)
    res["p_holm"] = multipletests(res.p, method="holm")[1]
    pred_sign = 1.0  # every hypothesis predicts a positive coefficient
    res["dev_pass"] = (res.p_holm < 0.05) & (np.sign(res.coef) == pred_sign)
    # secondary (not in the family): BIZD hedge instead of the EW basket
    sec = []
    for h, pick in [("B3", ins_pick), ("B4", core.bottom_tercile_picker(Zb)), ("B2", core.nav_drift_picker(ev))]:
        m = core.long_vs_ew(R, E, pick, *BDC_DEV, core.BDC_COST, hedge=etf.BIZD)
        sec.append(dict(hypothesis=h, sample="BDC-dev, BIZD hedge", **core.summarize_monthly(m)))
    res = pd.concat([res, pd.DataFrame(sec)], ignore_index=True)
    res["git_commit"] = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    res.to_csv(OUT / "dev_results.csv", index=False)
    pd.DataFrame(series).to_csv(OUT / "dev_net_returns.csv")
    print(res[["hypothesis", "sample", "coef", "t", "p", "p_holm", "dev_pass", "net_ann_ret", "net_sharpe"]].to_string())

elif stage == "fresh":
    dev = pd.read_csv(OUT / "dev_results.csv")
    Rb, Ab = core.bdc_panel("backcast")
    Eb = core.eligible(Ab, 1e6)
    run_b1("F1 backcast", Rb, Eb, F1)
    run_monthly("B3", "F1 backcast", Rb, Eb, ins_pick, F1)
    run_monthly("C1", "CEF-OOS", CR, CE, core.bottom_tercile_picker(Zc), CEF_OOS, core.CEF_COST)
    run_b1("CEF-OOS", CR, CE, CEF_OOS, core.CEF_COST, h="C2")
    # BDC 2025-26: seen period, reported only
    run_b1("BDC-seen", R, E, BDC_SEEN)
    ev = core.nav_events(R, E, "2024-06-01", BDC_SEEN[1])
    ev = ev[ev.known_date >= BDC_SEEN[0]]
    add("B2", "BDC-seen", core.nav_drift_test(ev))
    run_monthly("B3", "BDC-seen", R, E, ins_pick, BDC_SEEN)
    run_monthly("B4", "BDC-seen", R, E, core.bottom_tercile_picker(Zb), BDC_SEEN)
    res = pd.DataFrame(rows)
    res["p_one_sided"] = np.where(res.coef > 0, res.p / 2, 1 - res.p / 2)
    res["fresh_pass"] = (res.p_one_sided < 0.05) & ~res["sample"].str.contains("seen")
    res["money_pass"] = res.net_ann_ret > 0
    res.to_csv(OUT / "fresh_results.csv", index=False)
    pd.DataFrame(series).to_csv(OUT / "fresh_net_returns.csv")
    print(res[["hypothesis", "sample", "coef", "t", "p_one_sided", "fresh_pass", "net_ann_ret", "net_sharpe", "net2x_ann_ret"]].to_string())
