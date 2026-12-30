"""Find each separate time that a kind of event happened.

The same storm in several states is one case. So is a national rule, whatever it is called in each
state.
"""

import csv
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import pandas as pd

from forecaster.events import fema, policy

SHUTDOWNS = Path(policy.__file__).with_name("shutdowns.csv")
"""Shutdowns of several departments that lasted five days or more. Shorter ones, and those of a
single department, are left out because few people miss a paycheck."""
TIME_LIMIT_WIDENED = (
    "time-limit-age-50",
    "time-limit-age-52",
    "time-limit-age-54",
    "time-limit-age-64",
)
LARGE = 0.5
"""The severity a disaster needs in a state to count there: about 9 counties or more."""
DISASTERS = ("hurricane", "flood", "severe_ice_storm", "tornado")
NAMES = {
    "shutdown": "government shutdown",
    "hurricane": "large hurricane",
    "flood": "large flood",
    "severe_ice_storm": "large ice storm",
    "tornado": "large tornado outbreak",
    "time_limit_widened": "wider SNAP work time limit",
}


@dataclass(frozen=True)
class Case:
    id: str
    kind: str
    start: date
    known: date
    """The first day it could have been known, such as when a disaster was declared."""
    states: tuple[str, ...] = ()
    """The states it hit. Empty for the whole country."""


def shutdowns(path: Path = SHUTDOWNS) -> list[Case]:
    with path.open(newline="", encoding="utf-8") as file:
        starts = {row["id"]: date.fromisoformat(row["starts"]) for row in csv.DictReader(file)}
    return [Case(name, "shutdown", start, start) for name, start in starts.items()]


def time_limits() -> list[Case]:
    return [
        Case(change.id, "time_limit_widened", change.starts, change.announced)
        for change in policy.load()
        if change.id in TIME_LIMIT_WIDENED
    ]


def disasters(declarations: pd.DataFrame) -> list[Case]:
    """Return a case per disaster that was large in at least one state."""
    declared = pd.to_datetime(declarations["declarationDate"].str[:10])
    known = declared.groupby([declarations["incidentId"], declarations["state"]]).min()
    known.index = [f"fema-{incident}-{state}" for incident, state in known.index]
    grouped = defaultdict(list)
    for event in fema.parse(declarations):
        if event.category in DISASTERS and event.severity >= LARGE:
            grouped[event.id.rsplit("-", 1)[0], event.category].append(event)
    return [
        Case(
            name,
            kind,
            min(event.start for event in events),
            # The day by which at least half of the states had a declaration.
            sorted(known[event.id].date() for event in events)[len(events) // 2],
            tuple(sorted(event.region for event in events)),
        )
        for (name, kind), events in grouped.items()
    ]


def find(declarations: pd.DataFrame | None = None) -> list[Case]:
    """Return every case of every kind, oldest first."""
    found = shutdowns() + time_limits()
    if declarations is not None:
        found += disasters(declarations)
    return sorted(found, key=lambda case: (case.start, case.id))
