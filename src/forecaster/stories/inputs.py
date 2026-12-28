"""Turn story phases into numbers that a forecast can use."""

from collections.abc import Iterable, Sequence

import pandas as pd

from forecaster.stories.phases import phases
from forecaster.stories.story import Story

STAGES = {
    "emerging": "active",
    "escalating": "active",
    "sustained": "active",
    "easing": "easing",
    "dormant": None,
}
"""Phases are grouped in two, because each story is too short to learn five separate effects."""


def phase_inputs(stories: Iterable[Story], days: Sequence[pd.Timestamp]) -> pd.DataFrame:
    """Return 1 where a story was active or easing on each day, as known that day, and 0 elsewhere.

    Only national phases are used. A phase announced for a later day does not count yet.
    """
    table = pd.DataFrame(index=pd.DatetimeIndex(days))
    for story in stories:
        stages = []
        for day in table.index:
            begun = [phase for phase in phases(story, day.date()) if phase.starts <= day.date()]
            stages.append(STAGES[begun[-1].name] if begun else None)
        for stage in ("active", "easing"):
            table[f"{story.id}: {stage}"] = [float(found == stage) for found in stages]
    return table
