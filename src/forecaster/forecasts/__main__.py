"""Save a base case from the files in ``data/``: ``python -m forecaster.forecasts --by NAME``.

Run ``python -m forecaster.pull`` first. The weekly load does the same in Databricks.
"""

import argparse
from datetime import UTC, datetime

from forecaster.forecasts import base
from forecaster.forecasts.store import FileStore
from forecaster.outcomes import snap
from forecaster.pull import DATA


def main() -> None:
    parser = argparse.ArgumentParser(description="Save a base case from local files.")
    parser.add_argument("--by", default="Local run", help="your name, saved with the version")
    run_by = parser.parse_args().by
    source = DATA / "snap.zip"
    read_at = datetime.fromtimestamp(source.stat().st_mtime, UTC)
    saved = base.update(FileStore(DATA / "forecasts"), snap.load(source), read_at, run_by)
    print(f"Saved {saved.id}" if saved else "Nothing new, so no forecast was saved")


if __name__ == "__main__":
    main()
