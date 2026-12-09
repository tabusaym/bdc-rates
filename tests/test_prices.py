import json

import numpy as np
import pandas as pd

from bdc.clean.prices import parse_chart


def _chart(tmp_path, closes, divs=None, splits=None):
    ts = [int(pd.Timestamp(d, tz="America/New_York").timestamp()) + 9.5 * 3600 for d in closes]
    ts = [int(t) for t in ts]
    doc = {"chart": {"error": None, "result": [{
        "meta": {"exchangeTimezoneName": "America/New_York"},
        "timestamp": ts,
        "indicators": {"quote": [{"open": list(closes.values()), "high": list(closes.values()), "low": list(closes.values()),
                                  "close": list(closes.values()), "volume": [100] * len(closes)}],
                       "adjclose": [{"adjclose": list(closes.values())}]},
        "events": {
            "dividends": {str(int(pd.Timestamp(d).timestamp())): {"amount": a} for d, a in (divs or {}).items()},
            "splits": {str(int(pd.Timestamp(d).timestamp())): {"numerator": n, "denominator": m} for d, (n, m) in (splits or {}).items()},
        }}]}}
    p = tmp_path / "x.json"
    p.write_text(json.dumps(doc))
    return parse_chart(p)[0]


def test_total_return_includes_dividend_on_ex_date(tmp_path):
    df = _chart(tmp_path, {"2024-01-02": 10.0, "2024-01-03": 9.8, "2024-01-04": 9.8}, divs={"2024-01-03": 0.2})
    assert np.isclose(df.ret_tr.iloc[1], 0.0)          # 9.8 + 0.2 = 10.0
    assert np.isclose(df.ret_px.iloc[1], -0.02)
    assert np.isclose(df.tr_index.iloc[-1], 1.0)


def test_reverse_split_is_undone_for_raw_close(tmp_path):
    # 1-for-10 reverse split effective 2024-01-04: Yahoo shows earlier closes x10 (split-adjusted)
    df = _chart(tmp_path, {"2024-01-02": 20.0, "2024-01-03": 21.0, "2024-01-04": 21.5}, splits={"2024-01-04": (1, 10)})
    assert np.allclose(df.close_raw.tolist(), [2.0, 2.1, 21.5])
    assert np.isclose(df.split_ratio.iloc[2], 0.1)
