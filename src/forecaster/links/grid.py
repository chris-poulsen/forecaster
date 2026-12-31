"""Score every link between series, and save the results.

The weekly load does this for all the series it holds. To do it on local files, run
``python -m forecaster.pull`` and then ``python -m forecaster.links``.
"""

import json
from collections.abc import Callable, Iterable, Sequence
from dataclasses import asdict
from datetime import UTC, date, datetime

import pandas as pd

from forecaster import method
from forecaster.links.link import load_all
from forecaster.links.score import Score, replay, run, to_frequency
from forecaster.series import CATALOGUE
from forecaster.states import REGION_OF
from forecaster.targets import NATIONAL, TARGETS


def wide(series: str, outcomes: pd.DataFrame, by_region: bool) -> pd.DataFrame:
    """Return a column per state, or per census region.

    Counts are added up over a region's states. A rate is averaged, weighted by its labor force.
    """
    table = outcomes.assign(period=pd.to_datetime(outcomes["month"]))
    if CATALOGUE[series].area == "state":
        table = table[table["region"].isin(NATIONAL)]
        if by_region:
            table = table.assign(region=table["region"].map(REGION_OF))
            groups = table.groupby(["region", "period"])
            if TARGETS[series].is_rate:
                top = (table["value"] * table["weight"]).groupby([table["region"], table["period"]])
                value = top.sum() / groups["weight"].sum()
            else:
                value = groups["value"].sum()
            table = value.rename("value").reset_index()
    return method.prepare(table, CATALOGUE[series].frequency)


def to_states(regional: pd.DataFrame, states: Iterable[str]) -> pd.DataFrame:
    """Give each state its region's figures, for a driver published only by region."""
    return pd.DataFrame(
        {
            state: regional[REGION_OF[state]]
            for state in states
            if REGION_OF.get(state) in regional.columns
        },
        index=regional.index,
    )


def score_all(
    read: Callable[[str], pd.DataFrame], failed: Callable[[str, Exception], None]
) -> list[Score]:
    """Return a score for every link whose two series have figures.

    ``read`` returns a series' ``region``, ``month`` and ``value``. ``failed`` is told of a link
    that could not be scored, and the others go on.
    """
    figures, replays, scores = {}, {}, []
    for link in load_all():
        try:
            for series in (link.driver, link.follower):
                if series not in figures:
                    figures[series] = read(series)
            if figures[link.driver].empty or figures[link.follower].empty:
                continue
            driver, follower = CATALOGUE[link.driver], CATALOGUE[link.follower]
            by_region = follower.area != "state"
            if follower.id not in replays:
                history = wide(follower.id, figures[follower.id], by_region)
                replays[follower.id] = replay(history, follower.frequency)
            moved = wide(driver.id, figures[driver.id], by_region)
            if driver.area != "state" and not by_region:
                moved = to_states(moved, replays[follower.id].history.columns)
            moved = to_frequency(moved, driver.frequency, follower.frequency)
            scores.append(
                run(link, replays[follower.id], moved, follower.lag_days, driver.lag_days)
            )
        except Exception as error:
            failed(link.id, error)
    return scores


def as_table(scores: Sequence[Score], day: date | None = None) -> pd.DataFrame:
    """Return a row per link, with its result written as JSON."""
    run_on = str(day or datetime.now(UTC).date())
    rows = []
    for score in scores:
        found = {name: value for name, value in asdict(score).items() if name != "link"}
        for name, value in found.items():
            if isinstance(value, pd.Timestamp):
                found[name] = str(value.date())
            elif value is not None and value != value:
                found[name] = None
        rows.append((score.link.id, run_on, json.dumps(found)))
    return pd.DataFrame(rows, columns=["link", "run_on", "score"])
