"""Run the SNAP backtest and save the summaries that the app draws.

Run ``python -m forecaster.pull`` first, then ``python app/export_backtest.py``. It takes about
five minutes and rewrites the three files in ``app/backtest/``.
"""

import sys
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from forecaster.backtest import stories  # noqa: E402
from forecaster.backtest.monthly import MonthlyBacktest, run_monthly_backtest  # noqa: E402
from forecaster.backtest.snap import MODELS, PERIODS, observations  # noqa: E402

OUT = ROOT / "app" / "backtest"
EVERY_STATE = "all"
START_MONTHS = (1, 7)
"""Forecasts made in these months are saved for the chart. Their six months do not overlap."""


def errors_table(result: MonthlyBacktest) -> pd.DataFrame:
    """Return each method's error by state, for each period and each year forecasts were made."""
    spans = [("period", name, start, end) for name, (start, end) in PERIODS.items()]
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


def paths_table(result: MonthlyBacktest) -> pd.DataFrame:
    """Return forecasts and outcomes by state, and their totals over all states.

    A month is totalled only when every state has a forecast, so the total is comparable.
    """
    forecasts = result.forecasts[result.forecasts["as_of"].dt.month.isin(START_MONTHS)]
    values = ["actual", *result.methods]
    grouped = forecasts.groupby(["as_of", "month"])
    total = grouped[values].sum()[grouped.size() == result.forecasts["region"].nunique()]
    total = total.reset_index().assign(region=EVERY_STATE)
    table = pd.concat([total, forecasts], ignore_index=True)
    return table[["region", "as_of", "month", *values]]


def main() -> None:
    series = observations()
    result = run_monthly_backtest(
        series,
        "snap_households",
        MODELS,
        first=date(1991, 1, 1),
        test_from=date(2000, 1, 1),
    )
    OUT.mkdir(exist_ok=True)
    errors_table(result).to_csv(OUT / "errors.csv", index=False, float_format="%.5f")
    paths_table(result).to_csv(
        OUT / "paths.csv", index=False, float_format="%.0f", date_format="%Y-%m-%d"
    )
    stories.run(series).errors().rename_axis("span").to_csv(
        OUT / "stories.csv", float_format="%.5f"
    )
    print(f"Saved errors.csv, paths.csv and stories.csv in {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
