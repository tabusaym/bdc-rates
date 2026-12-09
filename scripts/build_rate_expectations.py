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
  sr3_implied_12m             3M SOFR futures rate for the quarter starting ~12 months out (2018-05 on)

With the free Yahoo source only, m1 is filled only when the next meeting is in
the current month and m2 / implied_12m are empty; Databento fills all of them.
"""
import pandas as pd

from bdc.features import rate_expectations as rx
from bdc.ingest import futures
from bdc.utils.paths import PROCESSED, RAW

START = "2012-01-01"


def futures_panel() -> tuple[pd.DataFrame, str]:
    """Databento settlements if available (raw file is gitignored, the extracted
    data/processed/zq_settlements.parquet is committed), else the free Yahoo front month."""
    pq = PROCESSED / "zq_settlements.parquet"
    db = sorted((RAW / "futures" / "databento").glob("ZQ_statistics_*.csv.zst"))
    if db and not pq.exists():
        futures.parse_databento_settlements(db[-1]).to_parquet(pq, index=False)
    if pq.exists():
        return pd.read_parquet(pq), "databento_settle"
    return futures.yahoo_front_month(), "yahoo_front_month"


def sr3_12m() -> pd.DataFrame:
    """3M SOFR futures (2018-05 on): the quarterly contract whose 3-month reference
    period (IMM date of its month to the next IMM date) contains t + 12 months.
    A cross-check on the fed funds 12M measure (SOFR vs EFFR basis, compounded)."""
    pq = PROCESSED / "sr3_settlements.parquet"
    if not pq.exists():
        return pd.DataFrame(columns=["date", "sr3_implied_12m"])
    sr = pd.read_parquet(pq)
    sr = sr[sr["contract_month"].map(lambda p: p.month % 3 == 0)]
    target = (sr["date"] + pd.DateOffset(months=12) - pd.Timedelta(days=15)).dt.to_period("M")
    q_month = target.map(lambda p: pd.Period(year=p.year, month=p.month - (p.month % 3), freq="M")
                         if p.month % 3 else p)
    pick = sr[sr["contract_month"] == q_month]
    return pick[["date", "implied_rate"]].rename(columns={"implied_rate": "sr3_implied_12m"})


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
    out = out.merge(sr3_12m(), on="date", how="left")
    out.to_parquet(PROCESSED / "rate_expectations_daily.parquet", index=False)
    cov = out.drop(columns="date").notna().groupby(out["date"].dt.year).mean().round(2)
    print(cov[["dgs2", "effr", "sofr", "fwd_6m12m_bill", "zq_front_implied", "m1_p_cut"]
              + [c for c in ("m2_p_cut", "implied_12m", "sr3_implied_12m") if c in cov]].to_string())


if __name__ == "__main__":
    main()
