"""Made-up events and demand with a known answer, for tests and the demo.

Nothing here describes a real organization. Because the true effect of each event is
chosen by us, the rest of the package can be checked against it.
"""

from datetime import date, timedelta

import numpy as np
import pandas as pd

from forecaster.outcomes.weekly import validate, week_start
from forecaster.types import Event

REGIONS = ("North", "South", "East", "West")
EFFECT_WEEKS = 6


def true_lift(event: Event) -> float:
    """Return the effect built into the synthetic data: up to 30% for a severe storm."""
    return 0.30 * event.severity if event.category == "storm" else 0.0


def make_dataset(
    seed: int = 0, years: int = 10, events_per_region: int = 12
) -> tuple[pd.DataFrame, list[Event]]:
    """Return weekly outcomes and the events that affected them."""
    rng = np.random.default_rng(seed)
    first_week = pd.Timestamp("2015-01-05")
    weeks = pd.date_range(first_week, periods=52 * years, freq="W-MON")
    # Events are spread out so that the effects of two events never overlap in a region.
    first_event, last_event = 70, len(weeks) - EFFECT_WEEKS
    slot = (last_event - first_event) // events_per_region

    frames, events = [], []
    for region in REGIONS:
        level = rng.uniform(800, 1500)
        position = np.arange(len(weeks))
        season = 1 + 0.12 * np.cos(2 * np.pi * (position - 50) / 52)
        values = level * season * (1 + 0.0005 * position) * rng.normal(1, 0.03, len(weeks))

        for number in range(events_per_region):
            start = first_event + slot * number + int(rng.integers(0, slot - EFFECT_WEEKS))
            event = Event(
                id=f"{region.lower()}-{number:02d}",
                category="storm" if rng.random() < 0.7 else "festival",
                region=region,
                start=(weeks[start] + timedelta(days=int(rng.integers(0, 7)))).date(),
                severity=float(rng.uniform(0.1, 1.0)),
            )
            values[start : start + EFFECT_WEEKS] *= 1 + true_lift(event)
            events.append(event)
        frames.append(pd.DataFrame({"region": region, "week": weeks, "value": values}))

    return validate(pd.concat(frames)), sorted(events, key=lambda e: (e.start, e.id))


def upcoming_storm(as_of: date) -> Event:
    """Return an example event that has not happened yet."""
    start = (week_start(as_of) + timedelta(weeks=2)).date()
    return Event("upcoming-storm", "storm", "North", start, severity=0.8)
