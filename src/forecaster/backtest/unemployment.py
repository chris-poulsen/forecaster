"""Backtest the unemployment rate by state, with and without initial claims.

Run ``python -m forecaster.pull`` with a BLS key first, then
``python -m forecaster.backtest.unemployment``.
"""

from datetime import date

import pandas as pd

from forecaster.backtest.monthly import Model, run_monthly_backtest
from forecaster.outcomes import claims
from forecaster.pull import DATA
from forecaster.series import bls
from forecaster.series.observations import from_outcomes

TARGET = "unemployment_rate"
MODELS = {
    "past growth": Model(),
    "with claims": Model(("initial_claims",)),
}
FIRST = date(1986, 1, 1)
TEST_FROM = date(1995, 1, 1)
PERIODS = {
    "1995 to 2007": (date(1995, 1, 1), date(2008, 1, 1)),
    "2008 to 2019": (date(2008, 1, 1), date(2020, 1, 1)),
    "2020 to 2022": (date(2020, 1, 1), date(2023, 1, 1)),
    "2023 on": (date(2023, 1, 1), None),
    "All": (TEST_FROM, None),
}


def observations() -> pd.DataFrame:
    """Return the target and driver from the files saved by ``forecaster.pull``."""
    rates = bls.load(DATA / "bls.json")
    return pd.concat(
        [
            rates[rates["series"] == TARGET],
            from_outcomes("initial_claims", claims.load(DATA / "eta539.csv"), "week"),
        ],
        ignore_index=True,
    )


def main() -> None:
    result = run_monthly_backtest(observations(), TARGET, MODELS, first=FIRST, test_from=TEST_FROM)
    table = pd.DataFrame({name: result.errors(*period) for name, period in PERIODS.items()}).T
    areas = result.forecasts["region"].nunique()
    print(f"Average percentage error over {len(result.forecasts):,} forecasts, {areas} areas\n")
    print((table * 100).round(1).to_string())


if __name__ == "__main__":
    main()
