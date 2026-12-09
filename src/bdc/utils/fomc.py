"""FOMC meeting calendar (config/fomc_calendar.yaml), incl. unscheduled meetings."""
from __future__ import annotations

import pandas as pd
import yaml

from bdc.utils.paths import CONFIG

RATE_SETTING = {"scheduled", "unscheduled", "tentative"}


def load(include_all: bool = False) -> pd.DataFrame:
    """Meetings as a DataFrame sorted by decision date.

    By default returns only events that could change the policy rate and that
    the futures math should know about: scheduled and tentative meetings, and
    unscheduled meetings with a statement. ``include_all`` also returns
    cancelled meetings, notation votes and statement-less conference calls,
    which matter for event studies but not for rate pricing.
    """
    rows = yaml.safe_load((CONFIG / "fomc_calendar.yaml").read_text())["meetings"]
    df = pd.DataFrame(rows)
    df["start"] = pd.to_datetime(df["start"])
    df["decision"] = pd.to_datetime(df["decision"])
    # first trading session that can react to the decision (Sunday 2020-03-15 -> Monday)
    df["reaction_date"] = df["decision"].where(df["decision"].dt.dayofweek < 5,
                                               df["decision"] + pd.offsets.BDay(1))
    df = df.sort_values(["decision", "start"]).reset_index(drop=True)
    if include_all:
        return df
    keep = df["kind"].isin({"scheduled", "tentative"}) | ((df["kind"] == "unscheduled") & df["statement"])
    return df[keep].reset_index(drop=True)


def scheduled_as_of(asof: pd.Timestamp, meetings: pd.DataFrame | None = None) -> pd.DataFrame:
    """Meetings the market could know about on ``asof``.

    Unscheduled meetings are, by definition, unknown before they happen, so they
    are dropped from any forward-looking calendar used on dates before them.
    Scheduled dates are published about a year ahead, so they are all kept.
    A meeting later cancelled (2020-03-17/18) is kept until it was cancelled.
    """
    m = load(include_all=True) if meetings is None else meetings
    asof = pd.Timestamp(asof)
    rate = m["kind"].isin({"scheduled", "tentative"}) | ((m["kind"] == "unscheduled") & m["statement"])
    known = (m["kind"] != "unscheduled") | (m["decision"] <= asof)
    # a cancelled meeting was still expected until the day it was cancelled
    if "cancelled_on" in m:
        canc = (m["kind"] == "cancelled") & (pd.to_datetime(m["cancelled_on"]) > asof)
    else:
        canc = False
    return m[(rate & known) | canc].reset_index(drop=True)
