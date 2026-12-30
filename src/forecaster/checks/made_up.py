"""Measure how often the checks are wrong, on made-up histories where the truth is known.

Run ``python -m forecaster.checks.made_up``. It takes a few minutes. Everything here is synthetic.
"""

import zlib
from datetime import date

import numpy as np
import pandas as pd

from forecaster import season
from forecaster.checks.cases import Case
from forecaster.checks.link import Link
from forecaster.checks.score import CHECKS, FAILED, run

LINK = Link(
    id="made-up",
    title="Made up",
    events="made_up",
    series="snap_households",
    direction="higher",
    delay=(1, 3),
    makes_sense=True,
    reason="Made up.",
    against="Made up.",
    others="Made up.",
    drafted=date(2026, 12, 30),
)
YEARS = 30
CASES = (3, 5, 10, 20)
SIZES = (0.0, 1.0, 2.0)
"""The real effect, as a multiple of the usual move over the same time."""


def history(rng: np.random.Generator, frequency: str = "month") -> pd.Series:
    """Return figures that wander, swing with the time of year and are a little noisy."""
    cycle = season.CYCLE[frequency]
    index = pd.date_range("1990-01-01", periods=YEARS * cycle, freq=season.STEP[frequency])
    steps = rng.standard_t(4, len(index)) * 0.01
    steps += 0.4 * np.concatenate([[0], steps[:-1]])
    swing = 0.05 * np.sin(2 * np.pi * np.arange(len(index)) / cycle)
    noise = rng.normal(0, 0.005, len(index))
    return pd.Series(np.exp(12 + np.cumsum(steps) + swing + noise), index)


def usual_move(values: pd.Series) -> float:
    logs = np.log(values)
    moves = logs.rolling(3).mean().shift(-3) - logs.rolling(3).mean().shift(1)
    return float((moves - moves.shift(12)).std() / np.sqrt(2))


def trial(rng: np.random.Generator, cases: int, size: float):
    values = history(rng)
    # Room for the usual move to be measured first, and for the last effect to show.
    free = np.arange(72, len(values) - 6)
    picked: list[int] = []
    for row in rng.permutation(free):
        if all(abs(row - other) > 7 for other in picked):
            picked.append(int(row))
        if len(picked) == cases:
            break
    effect = np.zeros(len(values))
    for row in picked:
        effect[row + 1 : row + 4] += size * usual_move(values)
    moved = (values * np.exp(effect)).to_frame("US")
    events = [
        Case(f"c{row}", "made_up", values.index[row].date(), values.index[row].date())
        for row in sorted(picked)
    ]
    return run(LINK, moved, "month", events)


def rates(trials: int = 1000) -> pd.DataFrame:
    """Return how often each check passed, and all of them together, by cases and effect."""
    rows = []
    for cases in CASES:
        for size in SIZES:
            rng = np.random.default_rng(zlib.crc32(f"{cases} {size}".encode()))
            cards = [trial(rng, cases, size) for _ in range(trials)]
            passed = {
                name: np.mean([bool(card.checks[n].passed) for card in cards])
                for n, name in enumerate(CHECKS)
            }
            accepted = np.mean([card.verdict != FAILED for card in cards])
            rows.append({"cases": cases, "size": size, **passed, "accepted": accepted})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    print("Made-up histories. Share of trials that passed.")
    print(rates().round(3).to_string(index=False))
