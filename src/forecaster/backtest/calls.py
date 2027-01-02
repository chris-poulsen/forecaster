"""How well can daily fire department calls be forecast, and would weather help?

Run with ``python -m forecaster.backtest.calls``.

The weather test uses the weather **that happened**. No forecast can know that in advance, so its
result is the most that weather could add, not what it would add in use.
"""

import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

from forecaster import method
from forecaster.series import calls

AHEAD = 7
FIT_DAYS = 5 * 364
"""Past days used to learn how calls move with the weather."""
TEST_FROM = "2019-01-01"


def weekday_level(values: pd.Series, origin: int, ahead: int) -> np.ndarray:
    """Return the average of the same weekday over the four weeks up to ``origin``."""
    recent = values.iloc[origin - 27 : origin + 1].to_numpy()
    week = recent.reshape(4, 7).mean(axis=0)
    return week[np.arange(ahead) % 7]


def weather_terms(weather: pd.DataFrame, known: pd.DataFrame) -> np.ndarray:
    """Describe each day's weather against what was usual in the ``known`` days."""
    month = known.groupby(known.index.month)[["high", "low"]].mean()
    usual = month.loc[weather.index.month]
    warmer = weather["high"].to_numpy() - usual["high"].to_numpy()
    colder = usual["low"].to_numpy() - weather["low"].to_numpy()
    hot = np.maximum(weather["high"] - known["high"].quantile(0.95), 0).to_numpy()
    cold = np.maximum(known["low"].quantile(0.05) - weather["low"], 0).to_numpy()
    return np.column_stack(
        [np.ones(len(weather)), warmer, colder, hot, cold, weather["rain"].to_numpy()]
    )


def weather_test(values: pd.Series, weather: pd.DataFrame, every: int = 7) -> pd.DataFrame:
    """Forecast a week from many past days, with and without the weather that happened.

    Both start from the recent level of each weekday. The second adds how much calls have moved
    with the weather, learned only from days up to the start. Returns one row per start.
    """
    weather = weather.reindex(values.index).ffill().bfill()
    usual = sum(values.shift(7 * week) for week in range(1, 5)) / 4
    moved = values / usual - 1
    rows = []
    first = max(values.index.searchsorted(pd.Timestamp(TEST_FROM)), 400)
    for origin in range(first, len(values) - AHEAD, every):
        known = slice(max(origin + 1 - FIT_DAYS, 28), origin + 1)
        past = weather.iloc[known]
        terms, answers = weather_terms(past, past), moved.iloc[known].to_numpy()
        weights = np.linalg.lstsq(terms, answers, rcond=None)[0]
        days = weather.iloc[origin + 1 : origin + 1 + AHEAD]
        base = weekday_level(values, origin, AHEAD)
        adjusted = base * (1 + weather_terms(days, past) @ weights)
        actual = values.iloc[origin + 1 : origin + 1 + AHEAD].to_numpy()
        level = values.iloc[origin - 363 : origin + 1].mean()
        # Hot for this city, judged from earlier days only.
        extreme = bool((days["high"] >= past["high"].quantile(0.95)).any())
        rows.append(
            {
                "day": values.index[origin],
                "hot": extreme,
                "plain": np.abs(actual - base).mean() / level,
                "weather": np.abs(actual - adjusted).mean() / level,
                "last_week": np.abs(actual - values.iloc[origin - 6 : origin + 1]).mean() / level,
            }
        )
    return pd.DataFrame(rows)


def main() -> None:
    with tempfile.TemporaryDirectory() as folder:
        for key, city in calls.CITIES.items():
            values, weather = calls.fetch(key, Path(folder))
            span = f"{values.index[0]:%Y-%m-%d} to {values.index[-1]:%Y-%m-%d}"
            print(f"\n{city.name}: {span}, {values.iloc[-364:].mean():,.0f} calls a day lately")
            result = method.run(values.to_frame("city"), "day", AHEAD)
            for number, (title, _) in method.DAILY.items():
                if number in result.misses:
                    used = " (chosen)" if number == result.method.id else ""
                    print(f"  {title}{used}: off by {result.misses[number]:.1%}")
            tested = result.tested
            print(
                f"  Choice tested on past dates: {tested['miss'].mean():.1%}, "
                f"same day last week {tested['no_change'].mean():.1%}, "
                f"range covered {tested['covered'].mean():.0%}"
            )
            found = weather_test(values, weather)
            better = (found["weather"] < found["plain"]).mean()
            print(
                f"  From {TEST_FROM[:4]}, {len(found)} weeks: same day last week "
                f"{found['last_week'].mean():.2%}, recent weekdays {found['plain'].mean():.2%}, "
                f"with the weather that happened {found['weather'].mean():.2%} "
                f"(better in {better:.0%} of weeks)"
            )
            hot = found[found["hot"]]
            print(
                f"  The {len(hot)} weeks with a very hot day: recent weekdays "
                f"{hot['plain'].mean():.2%}, with weather {hot['weather'].mean():.2%}"
            )
            years = found.groupby(found["day"].dt.year)[["last_week", "plain", "weather"]].mean()
            print(years.map("{:.1%}".format).to_string())


if __name__ == "__main__":
    main()
