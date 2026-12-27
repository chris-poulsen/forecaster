"""Shape the stored tables into what the app shows. No Streamlit code belongs here."""

import pandas as pd

from forecaster.events import fema

ALL_STATES = "US"
EXTRA_COLUMNS = ["declarationTitle"]
DECLARATION_COLUMNS = fema.COLUMNS + EXTRA_COLUMNS


def total_series(table: pd.DataFrame, state: str, period: str) -> pd.Series:
    """Return one state's values by ``period`` ("week" or "month"), or the national total.

    States report at different speeds, so the total for ``ALL_STATES`` stops at the last
    period that has as many states as usual. Otherwise a missing state would look like a fall.
    """
    if state != ALL_STATES:
        rows = table[table["region"] == state]
        return rows.set_index(period)["value"].sort_index()
    totals = table.groupby(period)["value"].agg(["sum", "count"]).sort_index()
    usual = totals["count"].iloc[-9:-1].median() if len(totals) > 1 else 0
    while len(totals) > 1 and totals["count"].iloc[-1] < usual * 0.97:
        totals = totals.iloc[:-1]
    return totals["sum"].rename("value")


def change(series: pd.Series, back: pd.DateOffset) -> float | None:
    """Return the latest value's change from the value ``back`` earlier, as a fraction."""
    if series.empty:
        return None
    earlier = series.index[-1] - back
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
            (
                pd.Timestamp(e.start),
                e.region,
                *details[e.id],
                e.category.replace("_", " ").title(),
                e.id.split("-")[1],
            )
            for e in events
        ],
        columns=["began", "state", "title", "counties", "declared", "type", "incident"],
    )
    ledger["counties"] = ledger["counties"].astype("Int64")
    return ledger.sort_values("began", ascending=False, ignore_index=True)


def events_by_period(
    events: pd.DataFrame, index: pd.DatetimeIndex, period: str, shown: int = 3
) -> pd.DataFrame:
    """Return ``start`` and a hover ``label`` for each charted period in which events began."""
    if period == "week":
        start = events["began"] - pd.to_timedelta(events["began"].dt.day_of_week, unit="D")
    else:
        start = events["began"].dt.to_period("M").dt.start_time
    rows = []
    for when, group in events[start.isin(index)].groupby(start):
        names = [
            f"{state}: {title}" for state, title in zip(group["state"], group["title"], strict=True)
        ]
        if len(names) > shown:
            names = [*names[:shown], f"and {len(names) - shown} more"]
        rows.append((when, "<br>".join(names)))
    return pd.DataFrame(rows, columns=["start", "label"])
