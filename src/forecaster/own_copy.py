"""A person's own copy of a shared forecast: which changes it holds, and how large they are.

A copy starts from the saved base forecast. Shared assumptions can be turned on or off and resized,
and a person can add changes of their own. Nothing here is stored by the app or changes the shared
forecast. A copy is kept in a file that holds only these settings, so opening it again applies them
to the latest forecast.
"""

import json
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass, replace
from datetime import date

import numpy as np
import pandas as pd

from forecaster import assumptions
from forecaster.assumptions import Answer, Assumption
from forecaster.assumptions.decisions import Added
from forecaster.assumptions.effect import full_effect, level_before, progress, sized
from forecaster.targets import TARGETS

FORMAT, VERSION = "forecaster-own-copy", 1
MOST_BYTES = 100_000
MOST_CHANGES = 5
LONGEST_TITLE = 80
LOWER, HIGHER = "lower", "higher"


class Problem(ValueError):
    """A reason, in plain words, that is safe to show."""


def _checked(percent: float, months: float) -> None:
    if not (np.isfinite([percent, months]).all() and 0 <= percent <= 100 and 1 <= months <= 120):
        raise Problem("A change is from 0 to 100%, and takes 1 to 120 months.")


@dataclass(frozen=True)
class Choice:
    """What this copy does with one shared assumption."""

    assumption: str
    version: str
    included: bool
    percent: float
    """The full effect, as a share of the level before it starts."""
    months: float

    def __post_init__(self) -> None:
        _checked(self.percent, self.months)


@dataclass(frozen=True)
class OwnChange:
    """A change the person added. Its size is their own guess."""

    title: str
    direction: str
    percent: float
    starts: date
    months: float

    def __post_init__(self) -> None:
        _checked(self.percent, self.months)
        if not self.title.strip() or len(self.title) > LONGEST_TITLE:
            raise Problem(f"Give the change a name of up to {LONGEST_TITLE} characters.")
        if self.direction not in (LOWER, HIGHER):
            raise Problem("A change is either lower or higher.")


@dataclass(frozen=True)
class Copy:
    series: str
    made_from: str
    """The ID of the shared forecast it was last seen with."""
    choices: tuple[Choice, ...] = ()
    own: tuple[OwnChange, ...] = ()

    def __post_init__(self) -> None:
        if len(self.own) > MOST_CHANGES:
            raise Problem(f"A copy can hold up to {MOST_CHANGES} changes of your own.")


def sizes(
    found: Iterable[Assumption],
    added: Iterable[Added],
    outcomes: pd.DataFrame,
    data_to: date,
) -> dict[str, tuple[Assumption, dict[str, Answer], dict[str, float]]]:
    """Return each assumption that has a size, with its latest answers and its full effect."""
    added, known = list(added), {}
    for assumption in found:
        answers = assumptions.current(assumption, added)
        if sized(answers):
            level = level_before(assumption, outcomes, data_to).sum()
            try:
                known[assumption.id] = (assumption, answers, full_effect(answers, level))
            except ValueError:
                continue  # Its size does not fit these figures, so there is nothing to switch on.
    return known


def start(series: str, made_from: str, known: Mapping, approved: Mapping[str, Mapping]) -> Copy:
    """Return a copy that matches the shared forecast.

    ``approved`` holds the approved answers' full effect and months by assumption. Those are on.
    The rest are off, with their latest answers.
    """
    choices = []
    for key, (assumption, answers, effect) in known.items():
        ours = approved.get(key, {"percent": effect["mid"] * 100, "months": answers["timing"].mid})
        choices.append(Choice(key, assumption.version, key in approved, **ours))
    return Copy(series, made_from, tuple(choices))


def refresh(copy: Copy, fresh: Copy, titles: Mapping[str, str]) -> tuple[Copy, list[str]]:
    """Fit an opened copy to what is shared now, and say what is different.

    Its own sizes are kept. An assumption it has never seen stays off, so that opening a file
    never adds something the person did not choose.
    """
    notes, before = [], {choice.assumption: choice for choice in copy.choices}
    if copy.made_from != fresh.made_from:
        notes.append(
            f"Your copy was made from {copy.made_from}. It now uses the latest forecast, "
            f"{fresh.made_from}."
        )
    choices = []
    for now in fresh.choices:
        old = before.pop(now.assumption, None)
        name = titles[now.assumption]
        if old is None:
            choices.append(replace(now, included=False))
            notes.append(f"New since you saved it, and off on your copy: {name}.")
            continue
        if old.version != now.version:
            notes.append(f"The shared version has changed since. Yours is kept: {name}.")
        choices.append(replace(old, version=now.version))
    if any(old.included for old in before.values()):
        notes.append("A shared assumption on your copy no longer exists, so it was removed.")
    return replace(copy, made_from=fresh.made_from, choices=tuple(choices)), notes


def forecast(
    copy: Copy,
    known: Mapping,
    plain: pd.DataFrame,
    outcomes: pd.DataFrame,
    data_to: date,
) -> pd.DataFrame:
    """Return the base forecast without assumptions, changed by what this copy holds.

    The range of a shared assumption is resized with its middle. A change of the person's own
    moves the whole range, because nothing is known about how wrong it could be.
    """
    chosen = []
    for choice in copy.choices:
        if not choice.included or choice.assumption not in known:
            continue
        assumption, answers, effect = known[choice.assumption]
        scale = choice.percent / (effect["mid"] * 100) if effect["mid"] else 0
        low = min(effect["low"] * 100 * scale, choice.percent)
        high = min(max(effect["high"] * 100 * scale, choice.percent), 100)
        guess = replace(answers["timing"], basis="judgment", sources=(), low=None, high=None)
        size = replace(guess, question="past_case", low=low, mid=choice.percent, high=high)
        full = replace(guess, mid=choice.months)
        chosen.append((assumption, {"past_case": size, "timing": full}))
    values = assumptions.apply(chosen, plain, outcomes, data_to)
    for change in copy.own:
        reached = progress(
            values["month"], change.starts, change.months, TARGETS[copy.series].frequency
        )
        sign = -1 if change.direction == LOWER else 1
        for column in ("low", "mid", "high"):
            values[column] *= 1 + sign * change.percent / 100 * reached
    return values


def to_file(copy: Copy) -> str:
    return json.dumps({"format": FORMAT, "version": VERSION} | asdict(copy), default=str, indent=1)


def from_file(content: bytes) -> Copy:
    """Read a saved copy. Raises Problem with a reason to show for anything else."""
    wrong = Problem("This is not a copy saved from this page.")
    if len(content) > MOST_BYTES:
        raise wrong
    try:
        raw = json.loads(content.decode("utf-8"))
        if raw.pop("format") != FORMAT or raw.pop("version") != VERSION:
            raise wrong
        if raw["series"] not in TARGETS:
            raise Problem("This copy is of a forecast that is no longer here.")
        choices = tuple(
            Choice(
                str(one["assumption"]),
                str(one["version"]),
                one["included"] is True,
                float(one["percent"]),
                float(one["months"]),
            )
            for one in raw["choices"]
        )
        own = tuple(
            OwnChange(
                str(one["title"]),
                one["direction"],
                float(one["percent"]),
                date.fromisoformat(one["starts"]),
                float(one["months"]),
            )
            for one in raw["own"]
        )
        return Copy(raw["series"], str(raw["made_from"])[:20], choices, own)
    except Problem:
        raise
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        raise wrong from None
