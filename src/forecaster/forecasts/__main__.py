"""Save base cases from the files in ``data/``: ``python -m forecaster.forecasts --by NAME``.

Run ``python -m forecaster.pull`` first. The weekly load does the same in Databricks.
"""

import argparse
from datetime import UTC, datetime

from forecaster.forecasts import base
from forecaster.forecasts.store import FileStore
from forecaster.outcomes import snap
from forecaster.pull import DATA
from forecaster.scenarios import carry_over, load_all
from forecaster.series import bea, bls
from forecaster.series.sources import read_claims
from forecaster.targets import CLAIMS, INCOME, SNAP, UNEMPLOYMENT, history


def main() -> None:
    parser = argparse.ArgumentParser(description="Save base cases from local files.")
    parser.add_argument("--by", default="Local run", help="your name, saved with the version")
    run_by = parser.parse_args().by
    sources = {
        SNAP: DATA / "snap.zip",
        UNEMPLOYMENT: DATA / "bls.json",
        CLAIMS: DATA / "eta539.csv",
        INCOME: DATA / "SQINC.zip",
    }
    store = FileStore(DATA / "forecasts")
    for target, source in sources.items():
        if not source.exists():
            print(f"{target.name}: skipped, {source} is not there")
            continue
        read_at = datetime.fromtimestamp(source.stat().st_mtime, UTC)
        if target is SNAP:
            outcomes = snap.load(source)
        elif target is UNEMPLOYMENT:
            outcomes = history(bls.load(source), target)
        elif target is CLAIMS:
            outcomes = history(read_claims(DATA), target)
        else:
            outcomes = history(bea.load(DATA), target)
        saved = base.update(store, outcomes, read_at, run_by, target)
        print(f"{target.name}: " + (f"saved {saved.id}" if saved else "nothing new"))
        latest = saved or [f for f in store.forecasts() if f.series == target.series][-1]
        for note in carry_over(store, latest, load_all(), outcomes):
            print(f"  {note}")


if __name__ == "__main__":
    main()
