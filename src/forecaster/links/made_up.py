"""Measure how often the test of a link is wrong, on made-up series where the truth is known.

Run ``python -m forecaster.links.made_up``. It takes several minutes, and uses every processor.
Everything here is synthetic.
"""

import warnings
import zlib
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from forecaster.links.link import WITH, Link
from forecaster.links.score import EXPLAINS, HELPS, replay, run

DELAY = 3
LINK = Link("initial_claims", "snap_households", WITH, DELAY, True, "Made up.", "Made up.")
YEARS = (20, 35)
SIZES = (0.0, 0.5, 1.0)
"""Percent that the follower really moves for each percent that the driver does."""
AREAS = 8
LAGS = (100, 10)
"""Days until the follower and the driver are published, close to those of SNAP and claims."""


def wander(rng: np.random.Generator, months: int) -> np.ndarray:
    """Return logs that drift in every area, partly together, as states do."""

    def walk(columns: int) -> np.ndarray:
        steps = rng.standard_t(4, (months, columns)) * 0.008
        for row in range(1, months):
            steps[row] += 0.6 * steps[row - 1]
        return steps.cumsum(axis=0)

    return 0.6 * walk(1) + 0.4 * walk(AREAS)


def trial(years: int, size: float, number: int) -> str:
    """Return the verdict on one made-up pair. The same arguments always give the same pair."""
    warnings.simplefilter("ignore")
    rng = np.random.default_rng(zlib.crc32(f"{years} {size} {number}".encode()))
    months = years * 12
    driver, follower = wander(rng, months), wander(rng, months)
    follower[DELAY:] += size * driver[:-DELAY]
    index = pd.date_range("1990-01-01", periods=months, freq="MS")
    areas = [f"area {n}" for n in range(AREAS)]
    return run(
        LINK,
        replay(pd.DataFrame(np.exp(9 + follower), index, areas), "month"),
        pd.DataFrame(np.exp(8 + driver), index, areas),
        *LAGS,
    ).verdict


def rates(trials: int = 200) -> pd.DataFrame:
    """Return how often a link was said to help, or only to explain, by years and real size."""
    rows = []
    with ProcessPoolExecutor() as pool:
        for years in YEARS:
            for size in SIZES:
                same = [years] * trials, [size] * trials, range(trials)
                verdicts = list(pool.map(trial, *same, chunksize=5))
                share = {name: np.mean([v == name for v in verdicts]) for name in (HELPS, EXPLAINS)}
                rows.append({"years": years, "size": size, **share})
                print(rows[-1], flush=True)
    return pd.DataFrame(rows)


if __name__ == "__main__":
    rates()
