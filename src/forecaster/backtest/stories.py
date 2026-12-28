"""Test whether the phases of stories improve the SNAP forecast.

Run ``python -m forecaster.pull`` first, then ``python -m forecaster.backtest.stories``.

The rules below were set before any result was seen. Stories help only if all of these hold for
forecasts made from 2021, the first year that could learn from one:

- the error is lower with stories than without them, for the same model
- it is also lower than the error of "no change"
- the gain is larger than at least 90% of the gains from the same stories at the wrong dates

The last rule is needed because a few national phases can match almost anything by luck.
"""

from dataclasses import dataclass
from datetime import date

import pandas as pd

from forecaster.backtest.monthly import Model, MonthlyBacktest, prepare, score
from forecaster.backtest.snap import observations
from forecaster.stories import load_all, phase_inputs

TARGET = "snap_households"
MODELS = {
    "past growth": Model(),
    "past growth and stories": Model(stories=True),
    "claims": Model(("initial_claims",)),
    "claims and stories": Model(("initial_claims",), stories=True),
    "no change and stories": Model(stories=True, corrects="unchanged"),
}
PAIRS = {
    "past growth and stories": "past growth",
    "claims and stories": "claims",
    "no change and stories": "unchanged",
}
"""Each model with stories, and the same forecast without them."""

LEARNED_FROM = date(2021, 1, 1)
PERIODS = {
    "2020": (date(2020, 1, 1), LEARNED_FROM),
    "2021 to 2022": (LEARNED_FROM, date(2023, 1, 1)),
    "2023 to June 2025": (date(2023, 1, 1), date(2025, 7, 1)),
    "July 2025 on": (date(2025, 7, 1), None),
    "2021 on": (LEARNED_FROM, None),
}
SMALLEST_SHIFT = 6
"""Months. Smaller shifts leave the stories at nearly the right dates."""
NEEDED_SHARE = 0.9


def gains(result: MonthlyBacktest) -> pd.Series:
    """Return how much each model's error falls when stories are added, from 2021."""
    errors = result.errors(LEARNED_FROM)
    return pd.Series({name: errors[without] - errors[name] for name, without in PAIRS.items()})


def shifted(phases: pd.DataFrame, months: int) -> pd.DataFrame:
    """Move every story later by ``months``. What runs off the end returns at the start.

    Only the span in which stories exist is moved, so each story keeps its length and the
    stories keep their distance from one another.
    """
    span = phases.index >= phases.index[phases.any(axis=1)][0]
    moved = phases.copy()
    kept = phases[span].to_numpy()
    moved.loc[span] = (
        pd.DataFrame(kept)
        .reindex([(row - months) % len(kept) for row in range(len(kept))])
        .to_numpy()
    )
    return moved


@dataclass(frozen=True)
class StoryTest:
    result: MonthlyBacktest
    wrong_dates: pd.DataFrame
    """The gains from stories at the wrong dates: a row per shift and a column per model."""

    def errors(self) -> pd.DataFrame:
        """Return each method's error, with a row per period."""
        spans = {name: self.result.errors(*period) for name, period in PERIODS.items()}
        return pd.DataFrame(spans).T

    def verdicts(self) -> pd.DataFrame:
        """Return the gain of each model with stories, and whether it passes every rule."""
        errors, gain = self.result.errors(LEARNED_FROM), gains(self.result)
        beaten = (self.wrong_dates < gain).mean()
        beats_no_change = errors[list(PAIRS)] < errors["unchanged"]
        helps = (gain > 0) & beats_no_change & (beaten >= NEEDED_SHARE)
        return pd.DataFrame(
            {
                "gain": gain,
                "beats no change": beats_no_change,
                "share of wrong dates beaten": beaten,
                "stories help": helps,
            }
        )


def run(series: pd.DataFrame, first: date = date(1991, 1, 1)) -> StoryTest:
    table = prepare(series, TARGET, ["initial_claims"], first)
    phases = phase_inputs(load_all(), sorted(set(table["as_of"])))
    test_from = PERIODS["2020"][0]
    result = score(table, TARGET, MODELS, test_from, phases)
    length = int((phases.index >= phases.index[phases.any(axis=1)][0]).sum())
    wrong = {
        months: gains(score(table, TARGET, MODELS, test_from, shifted(phases, months)))
        for months in range(SMALLEST_SHIFT, length - SMALLEST_SHIFT + 1, 3)
    }
    return StoryTest(result, pd.DataFrame(wrong).T)


def main() -> None:
    test = run(observations())
    print("Average percentage error, by when the forecast was made\n")
    print((test.errors() * 100).round(1).to_string())
    verdicts = test.verdicts()
    verdicts["gain"] = (verdicts["gain"] * 100).round(2)
    print(f"\nGain in percentage points from 2021, against {len(test.wrong_dates)} wrong dates\n")
    print(verdicts.round(2).to_string())


if __name__ == "__main__":
    main()
