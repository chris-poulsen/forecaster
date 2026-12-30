"""Score every link on the figures saved locally.

Run ``python -m forecaster.pull`` first, then ``python -m forecaster.checks``.
"""

from pathlib import Path

import pandas as pd

from forecaster import targets
from forecaster.backtest.any_series import READERS
from forecaster.checks.grid import score_all
from forecaster.checks.score import CHECKS, Scorecard
from forecaster.events import fema
from forecaster.pull import DATA
from forecaster.targets import TARGETS


def local(folder: Path = DATA) -> list[Scorecard]:
    found = [load(folder / name) for name, load in READERS.items() if (folder / name).exists()]
    observations = pd.concat(found, ignore_index=True)
    path = folder / "fema_declarations.csv"
    return score_all(
        lambda series: targets.history(observations, TARGETS[series]),
        pd.read_csv(path, dtype=str, usecols=fema.COLUMNS),
        lambda series, error: print(f"{series} could not be scored: {error}"),
    )


if __name__ == "__main__":
    for card in local():
        print(f"\n{card.link.title}: {card.verdict}. Left out: {card.left_out or 'none'}")
        for check in card.checks:
            mark = {True: "pass", False: "FAIL", None: "-"}[check.passed]
            print(f"  {mark:5}{CHECKS[check.id][0]:20}{check.detail}")
