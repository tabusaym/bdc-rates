"""Build data/processed/rate_expectations_daily.parquet (M4).

Columns (all known at the US close of ``date``):
  dgs2, dgs10, dgs6mo, dgs1   Treasury CMT yields (FRED)
  effr, sofr                  last published fixings (FRED, 1-business-day lag)
  target_mid                  fed funds target-range midpoint
  fwd_6m12m_bill              free 12-month-ahead proxy from the bill curve
  zq_front_implied            100 - current-month fed funds futures (Yahoo)
  m1_*, m2_*                  FedWatch-method next / next-but-one meeting measures
  implied_12m                 fed funds futures implied rate 12 months ahead
  exp_change_12m_bp           implied_12m minus current rate, in bp
  fut_source                  which futures data produced m1/m2/implied_12m

With the free Yahoo source only, m1 is filled only when the next meeting is in
the current month and m2 / implied_12m are empty; Databento fills all of them.
"""
import pandas as pd

from bdc.features import rate_expectations as rx
from bdc.ingest import futures
from bdc.utils.paths import PROCESSED, RAW

START = "2012-01-01"


def futures_panel() -> tuple[pd.DataFrame, str]:
    db = sorted((RAW / "futures" / "databento").glob("ZQ_statistics_*.csv.zst"))
    if db:
        return futures.parse_databento_settlements(db[-1]), "databento_settle"
    return futures.yahoo_front_month(), "yahoo_front_month"


def main():
    ctl = pd.read_parquet(PROCESSED / "controls_daily.parquet", columns=["date"])
    dates = pd.DatetimeIndex(ctl["date"])
    base = rx.basic_rates(dates).merge(rx.bill_forward_proxy(dates), on="date")
    fp, src = futures_panel()
    front = fp[fp["contract_month"] == fp["date"].dt.to_period("M")][["date", "implied_rate"]]
    base = base.merge(front.rename(columns={"implied_rate": "zq_front_implied"}), on="date", how="left")
    fw = rx.fedwatch_daily(fp, dates, n_meetings=2)
    out = base.merge(fw, on="date", how="left")
    out["fut_source"] = src
    out.to_parquet(PROCESSED / "rate_expectations_daily.parquet", index=False)
    cov = out.drop(columns="date").notna().groupby(out["date"].dt.year).mean().round(2)
    print(cov[["dgs2", "effr", "sofr", "fwd_6m12m_bill", "zq_front_implied", "m1_p_cut"]
              + [c for c in ("m2_p_cut", "implied_12m") if c in cov]].to_string())


if __name__ == "__main__":
    main()
