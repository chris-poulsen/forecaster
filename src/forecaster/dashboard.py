"""Shape the stored tables into what the app shows. No Streamlit code belongs here."""

import pandas as pd

from forecaster.events import fema

ALL_STATES = "US"
EXTRA_COLUMNS = ["declarationTitle"]
DECLARATION_COLUMNS = fema.COLUMNS + EXTRA_COLUMNS


def claims_series(claims: pd.DataFrame, state: str) -> pd.Series:
    """Return weekly claims for one state, or the total for ``ALL_STATES``.

    States report at different speeds, so the total stops at the last week that has as
    many states as usual. Otherwise a missing state would look like a fall in claims.
    """
    if state != ALL_STATES:
        rows = claims[claims["region"] == state]
        return rows.set_index("week")["value"].sort_index()
    by_week = claims.groupby("week")["value"].agg(["sum", "count"]).sort_index()
    usual = by_week["count"].iloc[-9:-1].median() if len(by_week) > 1 else 0
    while len(by_week) > 1 and by_week["count"].iloc[-1] < usual * 0.97:
        by_week = by_week.iloc[:-1]
    return by_week["sum"].rename("value")


def change(series: pd.Series, weeks_back: int) -> float | None:
    """Return the latest value's change from ``weeks_back`` weeks earlier, as a fraction."""
    if series.empty:
        return None
    earlier = series.index[-1] - pd.Timedelta(weeks=weeks_back)
    if earlier not in series.index:
        return None
    return float(series.iloc[-1] / series[earlier] - 1)


def event_ledger(declarations: pd.DataFrame) -> pd.DataFrame:
    """Return one row per incident and state, newest first."""
    events = fema.parse(declarations)
    groups = declarations.groupby(["incidentId", "state"])
    details = {}
    for (incident, state), rows in groups:
        main = rows.assign(
            priority=rows["declarationType"].map(fema.TYPE_PRIORITY).fillna(3)
        ).sort_values(["priority", "declarationDate"])
        statewide = (
            (rows["designatedArea"] == "Statewide") & (rows["declarationType"] != "FM")
        ).any()
        details[f"fema-{incident}-{state}"] = (
            main["declarationTitle"].iloc[0].title(),
            None if statewide else rows["placeCode"].nunique(),
            pd.Timestamp(rows["declarationDate"].min()[:10]),
        )
    ledger = pd.DataFrame(
        [
            (pd.Timestamp(e.start), e.region, *details[e.id], e.category.replace("_", " ").title())
            for e in events
        ],
        columns=["began", "state", "title", "counties", "declared", "type"],
    )
    ledger["counties"] = ledger["counties"].astype("Int64")
    return ledger.sort_values("began", ascending=False, ignore_index=True)


def events_by_week(events: pd.DataFrame, weeks: pd.DatetimeIndex, shown: int = 3) -> pd.DataFrame:
    """Return ``week`` and a hover ``label`` for each charted week in which events began."""
    monday = events["began"] - pd.to_timedelta(events["began"].dt.day_of_week, unit="D")
    rows = []
    for week, group in events[monday.isin(weeks)].groupby(monday):
        names = [
            f"{state}: {title}" for state, title in zip(group["state"], group["title"], strict=True)
        ]
        if len(names) > shown:
            names = [*names[:shown], f"and {len(names) - shown} more"]
        rows.append((week, "<br>".join(names)))
    return pd.DataFrame(rows, columns=["week", "label"])
