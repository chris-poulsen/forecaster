"""Find series in the catalogue, and draw any of them for one state or for all together.

Nothing here names a series, so a new entry in the catalogue needs no change to this file or to
the pages that use it.
"""

import pandas as pd

from forecaster.series.catalogue import CATALOGUE, Series
from forecaster.series.observations import for_state
from forecaster.states import REGION_OF
from forecaster.targets import ALL_STATES, TARGETS, actual, history

MOST_COMPARED = 6
ENOUGH_AREAS = 0.97
"""The share of the usual number of areas that a period needs before it gives a national figure."""


def shown(hidden: frozenset[str] = frozenset()) -> list[Series]:
    """Return the catalogue without ``hidden``, such as suggestions nobody has approved."""
    return [series for series in CATALOGUE.values() if series.id not in hidden]


def search(
    query: str = "", topics: list[str] | None = None, hidden: frozenset[str] = frozenset()
) -> list[Series]:
    """Return the series that match every word of ``query`` and any of ``topics``, by name."""
    words = query.lower().split()
    found = [
        series
        for series in shown(hidden)
        if (not topics or series.category in topics)
        and all(
            word in f"{series.name} {series.category} {series.source}".lower() for word in words
        )
    ]
    return sorted(found, key=lambda series: series.name)


def topics(hidden: frozenset[str] = frozenset()) -> dict[str, int]:
    """Return each topic that has a series, and how many it has."""
    names = [series.category for series in shown(hidden)]
    return {name: names.count(name) for name in sorted(set(names))}


def needed(ids: list[str]) -> list[str]:
    """Return ``ids`` and any other series that are needed to work them out."""
    weights = [TARGETS[i].weight for i in ids if i in TARGETS and TARGETS[i].weight]
    return list(dict.fromkeys([*ids, *weights]))


def values(observations: pd.DataFrame, series: str, state: str) -> pd.Series:
    """Return one series by period, for a state or for all areas together.

    Periods in which some areas are missing have no national figure, because a missing area
    would look like a fall. The result is empty when there is nothing to show.
    """
    if state != ALL_STATES:
        return for_state(observations, series, state)
    if series in TARGETS:
        target = TARGETS[series]
        return actual(history(observations, target), target, ALL_STATES)
    rows = observations[observations["series"] == series]
    by_period = rows.groupby("period")["value"].agg(["sum", "mean", "count"]).sort_index()
    usual = by_period["count"].rolling(9, center=True, min_periods=1).median()
    whole = by_period[by_period["count"] >= usual * ENOUGH_AREAS]
    column = "sum" if CATALOGUE[series].combine == "add" else "mean"
    return whole[column].rename("value")


def covers(series: Series, state: str) -> str:
    """Say what area a figure is for when that is not plainly the chosen state."""
    regions = series.area == "census region"
    if state == ALL_STATES:
        if series.combine == "average":
            return f"Average of the {'four regions' if regions else 'states'}, each counted equally"
        return ""
    if regions and state in REGION_OF:
        return f"The {REGION_OF[state].title()}, because nothing is published for one state"
    return ""


def since_start(lines: dict[str, pd.Series]) -> tuple[dict[str, pd.Series], pd.Timestamp | None]:
    """Return each line as its change from the first date they all share, and that date.

    A line that is zero there is left out, because nothing can be a percentage of zero. So is one
    with a single figure.
    """
    lines = {name: line for name, line in lines.items() if len(line) > 1}
    if not lines:
        return {}, None
    start = max(line.index[0] for line in lines.values())
    changes = {}
    for name, line in lines.items():
        # The figure in force at the start: a yearly figure stands until the next one.
        first = line[: start if line.index[0] <= start else None].iloc[-1]
        kept = line[line.index >= start]
        if first != 0 and len(kept) > 1:
            changes[name] = kept / first - 1
    return changes, start


def choose(chosen: list[str], ticks: dict[str, bool]) -> tuple[list[str], bool]:
    """Apply ``ticks`` to the chosen series. Also say whether any were refused as too many."""
    kept = [series for series in chosen if ticks.get(series, True)]
    wanted = [series for series, on in ticks.items() if on and series not in kept]
    room = MOST_COMPARED - len(kept)
    return kept + wanted[:room], len(wanted) > room


def slots(chosen: list[str], before: dict[str, int], preferred: dict[str, int]) -> dict[str, int]:
    """Give each chosen series a place in the colors, keeping the place it already has.

    So removing one series does not repaint the others. ``preferred`` is the place a series takes
    if it is free.
    """
    places = {series: before[series] for series in chosen if series in before}
    for series in chosen:
        if series in places:
            continue
        free = [slot for slot in range(MOST_COMPARED) if slot not in places.values()]
        wish = preferred.get(series)
        others = [slot for slot in free if slot not in preferred.values()]
        places[series] = wish if wish in free else (others or free)[0]
    return {series: places[series] for series in chosen}
