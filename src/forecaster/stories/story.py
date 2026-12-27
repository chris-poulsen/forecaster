"""The format of a story and its events, and the files that hold them.

Each story is one TOML file in ``library``. Its phases are not written there, because they are
worked out from the events in ``phases``. An event can also come from another source of single
events, such as the list of SNAP rule changes or FEMA declarations.
"""

import tomllib
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import pandas as pd

from forecaster.events import fema, policy
from forecaster.series.catalogue import CATALOGUE, CATEGORIES

LIBRARY = Path(__file__).with_name("library")
PUBLIC = "public"
"""The owner of everything in this repository. Uploaded data will name its own owner."""

NATIONAL = "US"
SIGNALS = ("worse", "better", "over", "none")
"""What an event says about its story. ``none`` belongs to the story but does not move its
phase, such as a benefit rule adopted in response."""

PHASES = ("emerging", "escalating", "sustained", "easing", "dormant")
DIRECTIONS = ("up", "down")


def _one_of(value: str, allowed: Iterable[str], what: str) -> None:
    if value not in allowed:
        raise ValueError(f"unknown {what} {value!r}")


@dataclass(frozen=True)
class Report:
    """One article or official record. Many can describe the same event."""

    publisher: str
    url: str

    def __post_init__(self) -> None:
        if not self.url.startswith("https://"):
            raise ValueError(f"{self.publisher}: needs a link")


@dataclass(frozen=True)
class StoryEvent:
    id: str
    title: str
    known: date
    """The first day the public could have known. When unsure, use a later day."""
    starts: date
    """The day it happened or took effect, which can be before or after ``known``."""
    category: str
    reports: tuple[Report, ...]
    signal: str = "none"
    binding: bool = False
    """A decision with legal force, by the federal government or by several states. One of these
    is enough to change a phase. Advice, news and scientific findings are not binding, and nor are
    court orders that are temporary or cover only part of a policy."""
    region: str = NATIONAL
    series: str | None = None
    """The data series that measures this decision, such as an interest rate."""
    owner: str = PUBLIC

    def __post_init__(self) -> None:
        _one_of(self.category, CATEGORIES, f"category for {self.id}")
        _one_of(self.signal, SIGNALS, f"signal for {self.id}")
        if self.series is not None:
            _one_of(self.series, CATALOGUE, f"series for {self.id}")
        if not self.reports:
            raise ValueError(f"{self.id}: needs a source")

    @property
    def counts_from(self) -> date:
        """The first day the event had both happened and been made public."""
        return max(self.known, self.starts)


@dataclass(frozen=True)
class Channel:
    """How a story is expected to reach a series. Written down before any test."""

    series: str
    name: str
    direction: str
    lag_months: tuple[int, int]
    reason: str
    carried_by: str | None = None
    """A series that already shows this effect, so that it is not counted twice."""
    owner: str = PUBLIC

    def __post_init__(self) -> None:
        for series in (self.series, self.carried_by):
            if series is not None:
                _one_of(series, CATALOGUE, f"series for {self.name}")
        _one_of(self.direction, DIRECTIONS, f"direction for {self.name}")
        first, last = self.lag_months
        if not 0 <= first <= last:
            raise ValueError(f"{self.name}: the lag must run from earliest to latest")


@dataclass(frozen=True)
class Correction:
    """A phase put right with hindsight. For charts only: no forecast or backtest may read it."""

    phase: str
    starts: date
    made: date
    reviewer: str
    reason: str

    def __post_init__(self) -> None:
        _one_of(self.phase, PHASES, "phase")


@dataclass(frozen=True)
class AssumedEvent:
    """Something a user expects, for their own forecast. It is an assumption, not a finding."""

    owner: str
    title: str
    starts: date
    likelihood: float
    series: str
    effect: tuple[float, float]
    """The lowest and highest expected change, as fractions. 0.05 is a rise of 5%."""
    comment: str = ""

    def __post_init__(self) -> None:
        _one_of(self.series, CATALOGUE, f"series for {self.title}")
        if not 0 <= self.likelihood <= 1:
            raise ValueError(f"{self.title}: likelihood must be between 0 and 1")
        low, high = self.effect
        if not -1 <= low <= high:
            raise ValueError(f"{self.title}: the effect must run from lowest to highest")


@dataclass(frozen=True)
class Story:
    id: str
    title: str
    summary: str
    drafted: date
    """When the story was written. Before this day nobody had chosen it, so a backtest that uses
    it for an earlier date has the benefit of hindsight."""
    events: tuple[StoryEvent, ...]
    channels: tuple[Channel, ...]
    uncertain: tuple[str, ...] = ()
    fema_incidents: tuple[str, ...] = ()
    corrections: tuple[Correction, ...] = ()
    owner: str = PUBLIC

    def __post_init__(self) -> None:
        if len({event.id for event in self.events}) != len(self.events):
            raise ValueError(f"{self.id} has a repeated event")

    def known_as_of(self, as_of: date) -> tuple[StoryEvent, ...]:
        """Return the events that were public by ``as_of``, including any still to take effect."""
        return tuple(event for event in self.events if event.known <= as_of)


def from_policy(
    change: policy.PolicyChange, signal: str = "none", binding: bool = False
) -> StoryEvent:
    """Turn a SNAP rule change into an event. What it says about a story depends on the story."""
    return StoryEvent(
        id=change.id,
        title=change.change,
        known=change.announced,
        starts=change.starts,
        category=change.category,
        reports=(Report("Official source", change.source),),
        signal=signal,
        binding=binding,
    )


def from_fema(
    declarations: pd.DataFrame, incidents: Iterable[str], as_of: date | None = None
) -> list[StoryEvent]:
    """Return one event per state for the FEMA incidents that belong to a story."""
    rows = declarations[declarations["incidentId"].isin(set(incidents))]
    declared = pd.to_datetime(rows["declarationDate"].str[:10]).groupby(
        [rows["incidentId"], rows["state"]]
    )
    known = {f"fema-{incident}-{state}": day.min() for (incident, state), day in declared}
    return [
        StoryEvent(
            id=event.id,
            title=f"FEMA declaration: {event.category.replace('_', ' ')}",
            known=known[event.id].date(),
            starts=event.start,
            category="disasters and weather",
            reports=(Report("FEMA", "https://www.fema.gov/disaster/declarations"),),
            region=event.region,
        )
        for event in fema.parse(rows, as_of)
    ]


def load(path: Path) -> Story:
    """Read one story. Its events come back in the order they counted from."""
    raw = tomllib.loads(path.read_text(encoding="utf-8"))
    changes = {change.id: change for change in policy.load()}
    events = [
        StoryEvent(**{**event, "reports": tuple(Report(**report) for report in event["reports"])})
        for event in raw.pop("events")
    ]
    events += [
        from_policy(changes[item.pop("id")], **item) for item in raw.pop("snap_rule_changes", [])
    ]
    channels = [
        Channel(**{**channel, "lag_months": tuple(channel["lag_months"])})
        for channel in raw.pop("channels")
    ]
    return Story(
        id=path.stem,
        events=tuple(sorted(events, key=lambda event: (event.counts_from, event.id))),
        channels=tuple(channels),
        uncertain=tuple(raw.pop("uncertain", [])),
        fema_incidents=tuple(raw.pop("fema_incidents", [])),
        corrections=tuple(Correction(**item) for item in raw.pop("corrections", [])),
        **raw,
    )


def load_all(folder: Path = LIBRARY) -> list[Story]:
    """Return every story, in order of title."""
    return sorted((load(path) for path in folder.glob("*.toml")), key=lambda story: story.title)
