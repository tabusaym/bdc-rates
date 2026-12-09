"""Pull Yahoo daily history for every ticker spell in the universe, plus market/control ETFs."""
import pandas as pd

from bdc.ingest.prices import pull
from bdc.utils.paths import PROCESSED

CONTROLS = ["BIZD", "SPY", "IWM", "HYG", "JNK", "BKLN", "SRLN", "KRE", "^VIX"]

th = pd.read_parquet(PROCESSED / "ticker_history.parquet")
status = []
for t in sorted(set(th.ticker)) + CONTROLS:
    doc = pull(t)
    err = doc["chart"]["error"]
    n = 0 if err else len(doc["chart"]["result"][0].get("timestamp") or [])
    status.append((t, "ok" if not err else err["code"], n))
    print(t, status[-1][1], n)
