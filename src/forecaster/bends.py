"""Say why a forecast line rises or falls, so that a chart can label its bends.

A base forecast moves for only two reasons of its own: the usual swing with the time of year, or
the pattern of the past year that ``method.last_year`` repeats. Anything else comes from something
a person added, such as an assumption or a what-if. This module describes only the first kind. It
never names an outside event as the cause of a move, because nothing tests that.
"""

from dataclasses import dataclass

import pandas as pd

from forecaster import method, season

SEASON, REPEAT, FAULT = "season", "repeat", "fault"
ASSUMPTION, WHAT_IF, PLAN = "assumption", "what-if", "plan"
LEAST_MOVE = 0.01
"""A rise or fall smaller than this share of the level is not worth a label."""
LEAST_OF_RANGE = 0.25
"""Nor is one this small beside the whole swing of the line, which keeps weekly noise out."""
SEASON_SHARE = 0.5
"""The usual season must explain this much of a move, in the same direction, to be named."""
MOST_MOVES = 5


@dataclass(frozen=True)
class Note:
    """One thing to mark on a forecast."""

    at: pd.Timestamp
    """Where its mark goes: the period where the move or event begins."""
    until: pd.Timestamp | None
    kind: str
    title: str
    detail: str
    color: str | None = None
    """The color of the line it is about, where that line has its own."""


def legs(line: pd.Series, least: float) -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    """Return the start and end of each rise or fall of at least ``least``.

    Smaller wiggles against the direction of a move do not break it.
    """
    if len(line) < 2:
        return []
    found = []
    start = high = low = line.index[0]
    direction = 0
    for when, value in line.items():
        if direction >= 0 and value > line[high]:
            high = when
        if direction <= 0 and value < line[low]:
            low = when
        if direction == 0:
            if value - line[low] >= least:
                start, direction, high = low, 1, when
            elif line[high] - value >= least:
                start, direction, low = high, -1, when
        elif direction > 0 and line[high] - value >= least:
            found.append((start, high))
            start, direction, low = high, -1, when
        elif direction < 0 and value - line[low] >= least:
            found.append((start, low))
            start, direction, high = low, 1, when
    if direction:
        found.append((start, high if direction > 0 else low))
    return [(_leaves(line, first, last, least), last) for first, last in found]


def _leaves(line: pd.Series, first, last, least: float) -> pd.Timestamp:
    """Return where a move really begins, past any flat stretch at its start."""
    part = line[first:last]
    moved = (part - part.iloc[0]).abs() > least / 10
    return part.index[max(moved.to_numpy().argmax() - 1, 0)]


def _usual(history: pd.Series, frequency: str) -> pd.Series | None:
    try:
        return season.factors(history, frequency)
    except ValueError:
        return None


def _change(before: float, after: float, rate: bool) -> str:
    way = "up" if after > before else "down"
    if rate:
        return f"{way} {abs(after - before):.1f} points"
    return f"{way} {abs(after / before - 1):.0%}" if before else way


def span(first: pd.Timestamp, last: pd.Timestamp, frequency: str) -> str:
    """Write a stretch of time, such as Jan to Mar 2027."""
    if frequency == "week":
        day = "%-d %b %Y"
    elif frequency == "quarter":
        return f"Q{first.quarter} {first.year} to Q{last.quarter} {last.year}"
    else:
        day = "%b %Y"
    if first == last:
        return f"{first:{day}}"
    head = f"{first:%b}" if frequency == "month" and first.year == last.year else f"{first:{day}}"
    return f"{head} to {last:{day}}"


def moves(
    line: pd.Series,
    history: pd.Series,
    frequency: str,
    method_id: str,
    rate: bool = False,
) -> list[Note]:
    """Label the larger rises and falls of a forecast that has nothing added to it.

    ``history`` holds the figures the forecast was made from, and ``line`` the forecast. The move
    from the latest figure into the forecast counts too.
    """
    if line.empty:
        return []
    if not history.empty:
        history = history[history.index < line.index[0]]
        line = pd.concat([history.iloc[-1:], line])
    level = float(line.abs().mean())
    least = max(LEAST_MOVE * level, LEAST_OF_RANGE * float(line.max() - line.min()))
    if not least > 0:
        return []
    found = legs(line, least)
    found = sorted(found, key=lambda leg: -abs(line[leg[1]] - line[leg[0]]))[:MOST_MOVES]
    # An old method fell back to the first year's level when the second began.
    faulty = method_id == method.FAULTY_LAST_YEAR
    after_a_year = line.index[0] + pd.DateOffset(years=1) if faulty else None
    swing = _usual(history, frequency) if len(history) else None
    notes = []
    for first, last in sorted(found):
        rose = line[last] > line[first]
        word = "rise" if rose else "fall"
        change = _change(line[first], line[last], rate)
        usual = 0.0
        if swing is not None:
            places = season.position(pd.DatetimeIndex([first, last]), frequency)
            usual = swing[places[1]] / swing[places[0]] - 1
        moved = line[last] / line[first] - 1 if line[first] else 0.0
        seasonal = usual * moved > 0 and abs(usual) >= SEASON_SHARE * abs(moved)
        when = span(first, last, frequency)
        if faulty and first <= after_a_year < last:
            notes.append(
                Note(
                    first,
                    last,
                    FAULT,
                    "A fault in this version, not a prediction",
                    f"{when}: {change}. The second year started from the wrong level.",
                )
            )
            continue
        if method_id == method.SAME_SEASON or seasonal:
            notes.append(
                Note(
                    first,
                    last,
                    SEASON,
                    f"Usual {word} for the time of year",
                    f"{when}: {change}.",
                )
            )
        elif method_id in (method.LAST_YEAR, method.FAULTY_LAST_YEAR):
            notes.append(
                Note(
                    first,
                    last,
                    REPEAT,
                    f"Last year's {word}, repeated",
                    f"{when}: {change}.",
                )
            )
    return notes
