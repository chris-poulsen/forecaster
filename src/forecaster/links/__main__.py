"""Score every link on the figures saved locally.

Run ``python -m forecaster.pull`` first, then ``python -m forecaster.links``.
"""

from pathlib import Path

import pandas as pd

from forecaster import targets
from forecaster.backtest.any_series import READERS
from forecaster.links.grid import score_all
from forecaster.links.score import Score
from forecaster.pull import DATA
from forecaster.targets import TARGETS


def local(folder: Path = DATA) -> list[Score]:
    found = [load(folder / name) for name, load in READERS.items() if (folder / name).exists()]
    observations = pd.concat(found, ignore_index=True)
    return score_all(
        lambda series: targets.history(observations, TARGETS[series]),
        lambda link, error: print(f"{link} could not be scored: {error!r}"),
    )


if __name__ == "__main__":
    for score in local():
        print(
            f"{score.link.title}: {score.verdict}. Miss {score.without:.2%}, with the link "
            f"{score.with_it:.2%}, knowing the driver {score.knowing:.2%}. "
            f"Size {score.size:.2f}, {score.dates} dates"
        )
