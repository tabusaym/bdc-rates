"""M12 F1: daily prices 2005-2012 for credit BDCs listed before 2012 (fresh backcast sample).

Live names: Yahoo, current ticker, from 2005. Names that died after 2012: Tiingo (as in M1).
Died before 2012: Patriot Capital (PCAP, merged into PSEC 2009-12-02) from Tiingo.
Allied Capital (ALD, merged into ARCC 2010-04-01) is not available from Tiingo, Yahoo or
Stooq, so it is missing (survivorship gap, logged in the M12 report).
Output: data/processed/backcast_daily.parquet (date, cik, ticker, ret_tr, close, volume, dollar_volume, adv_60d)
"""
import pandas as pd

from bdc.clean.prices import parse_chart, parse_tiingo
from bdc.ingest import prices as yahoo
from bdc.ingest import prices_tiingo as tiingo
from bdc.utils.paths import PROCESSED

END = "2012-12-31"
u = pd.read_parquet(PROCESSED / "universe.parquet")
th = pd.read_parquet(PROCESSED / "ticker_history.parquet")
src = pd.read_parquet(PROCESSED / "prices_daily.parquet", columns=["cik", "source", "source_ticker"]).drop_duplicates("cik")
names = u[(u.listed < "2012-01-01") & (u.category == "credit")].merge(src, on="cik", how="left")

frames = []
for r in names.itertuples():
    if pd.isna(r.source):
        print("no price source:", r.name)
        continue
    if r.source == "yahoo":
        yahoo.pull(r.source_ticker, start="2005-01-01")
        df, _ = parse_chart(max((yahoo.YAHOO_DIR / r.source_ticker).glob("*.json")))
        tk = r.source_ticker
    else:
        # dead after 2012: Tiingo keeps the ticker used at death; earlier tickers listed in ticker_history
        tks = th[th.cik == r.cik].sort_values("start").ticker.tolist()
        df = None
        for tk in tks:
            try:
                tiingo.pull(tk, start="2005-01-01", pull_date="m12")
                d, _ = parse_tiingo(tiingo.TIINGO_DIR / tk / "m12.json")
                d = d[d.date <= (th[(th.cik == r.cik) & (th.ticker == tk)].end.iloc[0] or pd.Timestamp(END))]
                df = d if df is None else pd.concat([df, d[d.date > df.date.max()]])
            except Exception as e:
                print("tiingo", tk, str(e)[:80])
        if df is None:
            continue
    df = df.assign(cik=r.cik, ticker=tk)
    frames.append(df)

tiingo.pull("PCAP", start="2005-01-01", pull_date="m12")
d, _ = parse_tiingo(tiingo.TIINGO_DIR / "PCAP" / "m12.json")
frames.append(d[d.date <= "2009-12-01"].assign(cik=1321560, ticker="PCAP"))

p = pd.concat(frames, ignore_index=True)
p = p[(p.date >= "2005-01-01") & (p.date <= END)].sort_values(["cik", "date"])
p.loc[p.ret_tr.abs() > 0.75, "ret_tr"] = float("nan")
p["dollar_volume"] = p.close * p.volume
p["adv_60d"] = p.groupby("cik").dollar_volume.transform(lambda s: s.rolling(60, min_periods=40).median())
p = p[["date", "cik", "ticker", "close", "volume", "ret_tr", "dollar_volume", "adv_60d"]]
p.to_parquet(PROCESSED / "backcast_daily.parquet", index=False)
print(p.groupby("ticker").date.agg(["min", "max", "count"]).to_string())
print("names per year:", p.groupby(p.date.dt.year).cik.nunique().to_dict())
