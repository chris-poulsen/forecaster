"""Save a base case from the files in ``data/``: ``python -m forecaster.forecasts``.

Run ``python -m forecaster.pull`` first. The weekly load does the same in Databricks.
"""

from datetime import UTC, datetime

from forecaster.forecasts import base
from forecaster.forecasts.store import FileStore
from forecaster.outcomes import snap
from forecaster.pull import DATA


def main() -> None:
    source = DATA / "snap.zip"
    read_at = datetime.fromtimestamp(source.stat().st_mtime, UTC)
    saved = base.update(FileStore(DATA / "forecasts"), snap.load(source), read_at, "local run")
    print(f"Saved {saved.id}" if saved else "Nothing new, so no forecast was saved")


if __name__ == "__main__":
    main()
