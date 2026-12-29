"""Run the SNAP backtest and save the summaries that the app draws.

Run ``python -m forecaster.pull`` first, with a BLS key for unemployment, then
``python app/export_backtest.py``. It takes about five minutes. SNAP's files are in
``app/backtest/``, and each other series has a folder of its own there.
"""

import sys
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from forecaster.backtest import stories, unemployment  # noqa: E402
from forecaster.backtest.monthly import MonthlyBacktest, run_monthly_backtest  # noqa: E402
from forecaster.backtest.snap import MODELS, PERIODS, observations  # noqa: E402
from forecaster.pull import DATA  # noqa: E402
from forecaster.series import bls  # noqa: E402
from forecaster.targets import NATIONAL, TARGETS, history, weights  # noqa: E402

OUT = ROOT / "app" / "backtest"
EVERY_STATE = "all"
START_MONTHS = (1, 7)
"""Forecasts made in these months are saved for the chart. Their six months do not overlap."""


def errors_table(result: MonthlyBacktest, periods: dict = PERIODS) -> pd.DataFrame:
    """Return each method's error by state, for each period and each year forecasts were made."""
    spans = [("period", name, start, end) for name, (start, end) in periods.items()]
    for year in sorted(set(result.forecasts["as_of"].dt.year)):
        spans.append(("year", str(year), date(year, 1, 1), date(year + 1, 1, 1)))

    rows = []
    groups = [(EVERY_STATE, result.forecasts), *result.forecasts.groupby("region")]
    for region, forecasts in groups:
        chosen = MonthlyBacktest(forecasts, result.methods)
        for kind, span, start, end in spans:
            errors = chosen.errors(start, end).dropna()
            rows += [(region, kind, span, method, error) for method, error in errors.items()]
    return pd.DataFrame(rows, columns=["region", "kind", "span", "method", "error"])


def paths_table(result: MonthlyBacktest, by_region: pd.Series | None = None) -> pd.DataFrame:
    """Return forecasts and outcomes by state, and their totals over all states.

    A month is totalled only when every state has a forecast, so the total is comparable. A rate
    is averaged over the states instead, weighted by ``by_region``.
    """
    forecasts = result.forecasts[result.forecasts["as_of"].dt.month.isin(START_MONTHS)]
    values = ["actual", *result.methods]
    combined = forecasts
    if by_region is not None:
        combined = forecasts[forecasts["region"].isin(NATIONAL)]
    share = 1.0 if by_region is None else combined["region"].map(by_region)
    weighted = combined.assign(**{name: combined[name] * share for name in values}, share=share)
    grouped = weighted.groupby(["as_of", "month"])
    total = grouped[values].sum()
    if by_region is not None:
        total = total.div(grouped["share"].sum(), axis=0)
    total = total[grouped.size() == combined["region"].nunique()]
    total = total.reset_index().assign(region=EVERY_STATE)
    table = pd.concat([total, forecasts], ignore_index=True)
    return table[["region", "as_of", "month", *values]]


def save(result: MonthlyBacktest, folder: Path, periods: dict, by_region=None) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    errors_table(result, periods).to_csv(folder / "errors.csv", index=False, float_format="%.5f")
    digits = "%.0f" if by_region is None else "%.2f"
    paths_table(result, by_region).to_csv(
        folder / "paths.csv", index=False, float_format=digits, date_format="%Y-%m-%d"
    )
    print(f"Saved errors.csv and paths.csv in {folder.relative_to(ROOT)}")


def export_snap() -> None:
    series = observations()
    result = run_monthly_backtest(
        series,
        "snap_households",
        MODELS,
        first=date(1991, 1, 1),
        test_from=date(2000, 1, 1),
    )
    save(result, OUT, PERIODS)
    stories.run(series).errors().rename_axis("span").to_csv(
        OUT / "stories.csv", float_format="%.5f"
    )


def export_unemployment() -> None:
    result = run_monthly_backtest(
        unemployment.observations(),
        unemployment.TARGET,
        unemployment.MODELS,
        first=unemployment.FIRST,
        test_from=unemployment.TEST_FROM,
    )
    target = TARGETS[unemployment.TARGET]
    outcomes = history(bls.load(DATA / "bls.json"), target)
    # The latest labor force, for every month, so that the combined line moves only with rates.
    by_region = weights(outcomes, outcomes["month"].max())
    save(result, OUT / target.series, unemployment.PERIODS, by_region)
    # The source's terms ask for the date its figures were retrieved.
    retrieved = date.fromtimestamp((DATA / "bls.json").stat().st_mtime)
    (OUT / target.series / "retrieved.txt").write_text(f"{retrieved:%-d %B %Y}\n")


def main() -> None:
    """Export the series named on the command line, or all of them."""
    exports = {"snap_households": export_snap, "unemployment_rate": export_unemployment}
    for name in sys.argv[1:] or exports:
        exports[name]()


if __name__ == "__main__":
    main()
