"""Try the one method on every series saved locally, each a year or two ahead.

Run ``python -m forecaster.pull`` first, then ``python -m forecaster.backtest.any_series``.
"""

from pathlib import Path

import pandas as pd

from forecaster import method
from forecaster.pull import DATA
from forecaster.season import CYCLE
from forecaster.series import CATALOGUE, bea, bls, medicaid, sources

READERS = {
    "eta539.csv": lambda path: sources.read_claims(path.parent),
    "snap.zip": lambda path: sources.read_snap(path.parent),
    "bls.json": bls.load,
    "SQINC.zip": lambda path: bea.load(path.parent),
    "medicaid.csv": medicaid.load,
}


def compare(observations: pd.DataFrame, years: int = 1) -> pd.DataFrame:
    """Return a row per series: the method chosen, and how the choice did on past dates."""
    rows = {}
    for series, table in observations.groupby("series"):
        frequency = CATALOGUE[series].frequency
        if frequency not in CYCLE:
            continue
        history = method.prepare(table, frequency)
        result = method.run(history, frequency, CYCLE[frequency] * years)
        tested = result.tested[["miss", "no_change", "covered"]].mean()
        rows[series] = {"method": result.method.id, "tests": len(result.tested), **tested}
    return pd.DataFrame.from_dict(rows, orient="index")


def main(folder: Path = DATA) -> None:
    found = [read(folder / name) for name, read in READERS.items() if (folder / name).exists()]
    observations = pd.concat(found, ignore_index=True)
    for years in (1, 2):
        print(f"\n{years} year{'s' * (years > 1)} ahead. Misses are shares of the usual level.")
        print(compare(observations, years).round(3).to_string())


if __name__ == "__main__":
    main()
