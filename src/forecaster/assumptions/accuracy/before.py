"""Would estimates published before an event have made our base forecasts better?

The rules, fixed before any research:

- Only sources published by ``as_of`` count. Each gives a percent change against no event.
- The estimate is the median of the sources' middles. The range runs from their lowest to their
  highest figure. Nobody adjusts either.
- An estimate of the full effect is used as it is, unless the source gives a figure nearer the
  check date.
- An estimate in people is turned into a percent of the people enrolled at the time. For SNAP, the
  same percent is used for households.
- The base forecast sees only figures published by ``as_of``. The estimate is multiplied on top.
- An event with no source found is left at the base forecast, and counted as "not found".

What counts is the miss at the check date with the estimate, against the miss without it.

Run ``python -m forecaster.assumptions.accuracy.before seal PATH`` to write the base forecasts and
the outcomes without showing them, and without ``seal PATH`` to score.
"""

import hashlib
import json
import sys
import tomllib
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from statistics import median

import pandas as pd

from forecaster import method
from forecaster.assumptions.accuracy.key import READERS
from forecaster.assumptions.accuracy.score import HERE
from forecaster.series.observations import known_as_of
from forecaster.targets import NATIONAL

EVENTS, ESTIMATES, KEY = (
    HERE / f"{name}" for name in ("events.toml", "estimates.toml", "before.json")
)


@dataclass(frozen=True)
class Event:
    id: str
    event: str
    ask: str
    series: str
    as_of: date
    check: date
    state: str = ""


@dataclass(frozen=True)
class Compared:
    event: Event
    base: float
    actual: float
    low: float | None
    mid: float | None
    high: float | None

    def _with(self, percent: float) -> float:
        return self.base * (1 + percent / 100)

    @property
    def needed(self) -> float:
        """The percent change that would have made the base forecast exactly right."""
        return (self.actual / self.base - 1) * 100

    @property
    def miss_without(self) -> float:
        return abs(self.base / self.actual - 1) * 100

    @property
    def miss_with(self) -> float:
        return (
            self.miss_without
            if self.mid is None
            else abs(self._with(self.mid) / self.actual - 1) * 100
        )

    @property
    def in_range(self) -> bool:
        return self.mid is not None and self._with(self.low) <= self.actual <= self._with(self.high)


def load_events(path: Path = EVENTS) -> list[Event]:
    return [Event(**row) for row in tomllib.loads(path.read_text())["events"]]


def base_and_actual(event: Event, table: pd.DataFrame) -> dict[str, float]:
    """Return the base forecast for the check date, seeing only figures known then, and the outcome.

    A national total adds up the 50 states and DC.
    """
    areas = [event.state] if event.state else sorted(NATIONAL)
    rows = table[(table["series"] == event.series) & table["region"].isin(areas)]
    check = pd.Timestamp(event.check)
    outcome = rows[rows["period"] == check]
    if set(outcome["region"]) != set(areas):
        raise ValueError(f"{event.id}: not every state has a figure for the check date")
    history = method.prepare(known_as_of(rows, event.as_of), "month")
    steps = (check.year - history.index[-1].year) * 12 + check.month - history.index[-1].month
    values = method.run(history, "month", steps).values
    base = values[values["period"] == check]["mid"].sum()
    return {"base": round(float(base)), "actual": round(float(outcome["value"].sum()))}


def combine(sources: list[dict]) -> tuple[float, float, float] | tuple[None, None, None]:
    """Return low, middle and high. A source with one figure uses it for all three."""
    if not sources:
        return None, None, None
    lows = [one.get("low", one["mid"]) for one in sources]
    highs = [one.get("high", one["mid"]) for one in sources]
    return min(lows), median(one["mid"] for one in sources), max(highs)


def compare(events=EVENTS, estimates=ESTIMATES, key=KEY) -> list[Compared]:
    found = {row["id"]: row for row in tomllib.loads(estimates.read_text())["estimates"]}
    sealed = json.loads(key.read_text())
    asked = load_events(events)
    if set(found) != {event.id for event in asked}:
        raise ValueError("Every event needs one entry, with sources or without")
    compared = []
    for event in asked:
        sources = found[event.id].get("sources", [])
        if any(one["published"] > event.as_of for one in sources):
            raise ValueError(f"{event.id}: a source is from after the event")
        compared.append(
            Compared(
                event,
                **sealed[event.id],
                **dict(zip(("low", "mid", "high"), combine(sources), strict=True)),
            )
        )
    return compared


def seal(path: Path) -> None:
    events = load_events()
    tables = {name: READERS[name](Path("data")) for name in {event.series for event in events}}
    key = {event.id: base_and_actual(event, tables[event.series]) for event in events}
    text = json.dumps(key, indent=2) + "\n"
    path.write_text(text)
    print(f"{len(key)} events. Fingerprint {hashlib.sha256(text.encode()).hexdigest()}")


def main() -> None:
    if sys.argv[1:2] == ["seal"]:
        return seal(Path(sys.argv[2]))
    compared = compare()
    for one in compared:
        print(
            f"{one.event.id}: estimate {one.mid} ({one.low} to {one.high}), "
            f"needed {one.needed:.1f}. Miss {one.miss_without:.1f}% without, "
            f"{one.miss_with:.1f}% with. In range: {one.in_range}"
        )
    used = [one for one in compared if one.mid is not None]
    print(
        f"Better in {sum(one.miss_with < one.miss_without for one in used)} of {len(used)}. "
        f"Average miss {sum(o.miss_without for o in used) / len(used):.1f}% without, "
        f"{sum(o.miss_with for o in used) / len(used):.1f}% with. "
        f"In range {sum(one.in_range for one in used)}"
    )


if __name__ == "__main__":
    main()
