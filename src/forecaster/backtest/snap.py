"""Backtest SNAP households on the real files, with and without drivers.

Run ``python -m forecaster.pull`` first, then ``python -m forecaster.backtest.snap``. It takes
about a minute. Unemployment and prices are not included, and neither are the policy series,
which are too recent to fit.
"""

from datetime import date

import pandas as pd

from forecaster.backtest.monthly import Model, run_monthly_backtest
from forecaster.outcomes import claims, snap
from forecaster.pull import DATA
from forecaster.series import bea
from forecaster.series.observations import from_outcomes

MODELS = {
    "past growth": Model(),
    "with claims": Model(("initial_claims",)),
    "with income": Model(("personal_income",)),
    "with both": Model(("initial_claims", "personal_income")),
}

PERIODS = {
    "2000 to 2019": (date(2000, 1, 1), date(2020, 1, 1)),
    "2020 to 2022": (date(2020, 1, 1), date(2023, 1, 1)),
    "2023 to June 2025": (date(2023, 1, 1), date(2025, 7, 1)),
    "July 2025 on": (date(2025, 7, 1), None),
    "All": (date(2000, 1, 1), None),
}


def observations() -> pd.DataFrame:
    """Return the target and drivers from the files saved by ``forecaster.pull``."""
    return pd.concat(
        [
            from_outcomes("snap_households", snap.load(DATA / "snap.zip"), "month"),
            from_outcomes("initial_claims", claims.load(DATA / "eta539.csv"), "week"),
            bea.load(DATA),
        ],
        ignore_index=True,
    )


def main() -> None:
    result = run_monthly_backtest(
        observations(),
        "snap_households",
        MODELS,
        first=date(1991, 1, 1),
        test_from=date(2000, 1, 1),
    )
    table = pd.DataFrame({name: result.errors(*period) for name, period in PERIODS.items()}).T
    areas = result.forecasts["region"].nunique()
    print(f"Average percentage error over {len(result.forecasts):,} forecasts, {areas} areas\n")
    print((table * 100).round(1).to_string())


if __name__ == "__main__":
    main()
