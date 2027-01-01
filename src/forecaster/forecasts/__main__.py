"""Save base cases from the files in ``data/``: ``python -m forecaster.forecasts --by NAME``.

Run ``python -m forecaster.pull`` first. The weekly load does the same in Databricks.
"""

import argparse
from datetime import UTC, datetime

from forecaster import assumptions
from forecaster.backtest.any_series import READERS
from forecaster.forecasts import base
from forecaster.forecasts.store import FileStore
from forecaster.pull import DATA
from forecaster.scenarios import carry_over, load_all
from forecaster.targets import TARGETS, history


def main() -> None:
    parser = argparse.ArgumentParser(description="Save base cases from local files.")
    parser.add_argument("--by", default="Local run", help="your name, saved with the version")
    run_by = parser.parse_args().by
    figures = {}
    for name, read in READERS.items():
        if (DATA / name).exists():
            read_at = datetime.fromtimestamp((DATA / name).stat().st_mtime, UTC)
            observations = read(DATA / name)
            for series in observations["series"].unique():
                figures[series] = (observations, read_at)
    store = FileStore(DATA / "forecasts")
    stored = assumptions.FileStore(DATA / "assumptions")
    today = datetime.now(UTC).date()
    for target in TARGETS.values():
        if target.series not in figures:
            print(f"{target.name}: skipped, its file is not in {DATA}")
            continue
        observations, read_at = figures[target.series]
        approved = assumptions.active(
            assumptions.listed(stored), stored.answers(), stored.decisions(), target.series, today
        )
        outcomes = history(observations, target)
        saved = base.update(store, outcomes, read_at, run_by, target, approved)
        print(f"{target.name}: " + (f"saved {saved.id}" if saved else "nothing new"))
        latest = saved or [f for f in store.forecasts() if f.series == target.series][-1]
        for note in carry_over(
            store, latest, load_all(), outcomes, assumptions.overlapped(approved)
        ):
            print(f"  {note}")


if __name__ == "__main__":
    main()
