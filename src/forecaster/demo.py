"""Run the whole pipeline on synthetic data: ``python -m forecaster.demo``."""

from datetime import UTC, date, datetime

from forecaster.backtest import run_backtest
from forecaster.impact import Scenario, estimate_impact
from forecaster.impact.estimate import DEFAULT_WEEKS
from forecaster.markets import InMemoryMarket
from forecaster.outcomes.synthetic import make_dataset, upcoming_storm
from forecaster.types import MarketQuote

TODAY = date(2024, 12, 23)


def main() -> None:
    outcomes, events = make_dataset()
    now = datetime(TODAY.year, TODAY.month, TODAY.day, tzinfo=UTC)
    market = InMemoryMarket(
        [MarketQuote("synthetic", "storm-north", "Will a storm hit North?", 0.30, now)]
    )

    print("All data below is synthetic.\n")
    quote = market.quote("storm-north", now)
    impact = estimate_impact(upcoming_storm(TODAY), events, outcomes, TODAY)
    scenario = Scenario(quote, impact, DEFAULT_WEEKS)
    print(scenario.describe())
    print(f"Expected change, weighing both outcomes: {scenario.expected_lift:+.1%}\n")

    result = run_backtest(events, outcomes, test_from=date(2020, 1, 1))
    print(f"Backtest on {len(result.forecasts)} events ({len(result.skipped)} skipped)")
    print(f"  Average error, seasonal baseline:   {result.baseline_error:.1%}")
    print(f"  Average error, with similar events: {result.model_error:.1%}")
    print(f"  Actual result inside the range:     {result.coverage:.0%}")


if __name__ == "__main__":
    main()
