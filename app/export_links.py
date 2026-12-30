"""Save the results and error rates that the Series links page falls back on.

The weekly load saves results for every series to Databricks, and the page prefers those. Run
``python -m forecaster.pull`` first, then ``python app/export_links.py``. Add ``--rates`` to
measure the error rates again, which takes several minutes and is needed only when the test changes.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from forecaster.links import as_table, made_up  # noqa: E402
from forecaster.links.__main__ import local  # noqa: E402

OUT = ROOT / "app" / "links"


def main(rates: bool = False) -> None:
    OUT.mkdir(exist_ok=True)
    as_table(local()).to_csv(OUT / "results.csv", index=False)
    if rates:
        made_up.rates().round(3).to_csv(OUT / "error_rates.csv", index=False)


if __name__ == "__main__":
    main("--rates" in sys.argv)
