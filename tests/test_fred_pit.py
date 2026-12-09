import pandas as pd

from bdc.ingest import fred


def test_publication_lag_applied():
    txt = "observation_date,EFFR\n2024-09-18,5.33\n2024-09-19,4.83\n2024-09-20,4.83\n"
    df = fred.parse(txt, "EFFR")
    # EFFR for the 19th is published on the morning of the 20th
    assert df.loc[df.date == "2024-09-19", "known_date"].iloc[0] == pd.Timestamp("2024-09-20")
    # Friday's fixing is known Monday
    assert df.loc[df.date == "2024-09-20", "known_date"].iloc[0] == pd.Timestamp("2024-09-23")


def test_asof_never_looks_ahead(monkeypatch):
    txt = "observation_date,EFFR\n2024-09-18,5.33\n2024-09-19,4.83\n"
    monkeypatch.setattr(fred, "latest_raw", lambda s: fred.parse(txt, s))
    s = fred.asof_daily("EFFR", pd.DatetimeIndex(["2024-09-19", "2024-09-20"]))
    assert s.iloc[0] == 5.33  # on the 19th only the 18th's fixing is public
    assert s.iloc[1] == 4.83


def test_missing_marker_dropped():
    df = fred.parse("observation_date,DGS2\n2024-01-01,.\n2024-01-02,4.33\n", "DGS2")
    assert len(df) == 1
