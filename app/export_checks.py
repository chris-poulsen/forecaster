"""Save the scorecards and error rates that the Event checks page falls back on.

The weekly load saves scorecards for every series to Databricks, and the page prefers those. Run
``python -m forecaster.pull`` first, then ``python app/export_checks.py``. Add ``--rates`` to
measure the error rates again, which takes a few minutes and is needed only when a check changes.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from forecaster.checks import made_up  # noqa: E402
from forecaster.checks.__main__ import local  # noqa: E402
from forecaster.checks.grid import as_table  # noqa: E402

OUT = ROOT / "app" / "checks"


def main(rates: bool = False) -> None:
    OUT.mkdir(exist_ok=True)
    as_table(local()).to_csv(OUT / "scorecards.csv", index=False)
    if rates:
        made_up.rates().round(3).to_csv(OUT / "error_rates.csv", index=False)


if __name__ == "__main__":
    main("--rates" in sys.argv)
