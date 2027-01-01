"""What a scenario is, and how past data turns it into numbers.

Each suggestion is one TOML file in ``library``. It names similar past cases, and the size of the
effect is measured from the series' own figures after each one began. AI writes the words and
picks the cases. It never types the size.

A rule that has never been tried has no past case. Its size can instead be an official estimate,
quoted word for word with its source, which ``assumptions.check_sources`` looks up.

The effect is a curve counted in months from the scenario's start, and is applied once. It is the
same percentage in every state, because one state's past figures are too uneven to use alone.
States an estimate says are untouched are the exception.
"""

import hashlib
import tomllib
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from forecaster import season
from forecaster.series.catalogue import CATALOGUE
from forecaster.stories.story import Report
from forecaster.targets import NATIONAL, TARGETS

LIBRARY = Path(__file__).with_name("library")
CURVE_MONTHS = 24
ONE_CASE_RANGE = (0.5, 1.5)
"""With a single past case or estimate nothing shows how much the effect varies. The range is then
assumed to run from half to one and a half times its size."""


@dataclass(frozen=True)
class PastCase:
    name: str
    began: date


@dataclass(frozen=True)
class Estimate:
    """A published size, for an event with no past case."""

    percent_lower: float
    """The full effect, as a share of the whole country's figure."""
    months: int
    """How long the effect takes to build, evenly."""
    publisher: str
    url: str
    published: date
    passage: str
    """The words that hold the size."""
    untouched: tuple[str, ...] = ()
    """States the event does not reach. The others then carry the whole effect."""

    def __post_init__(self) -> None:
        if not 0 < self.percent_lower * max(ONE_CASE_RANGE) < 100 or self.months < 1:
            raise ValueError("an estimate needs a possible size and at least a month to build")
        if f"{self.percent_lower:g}" not in self.passage:
            raise ValueError("the quote must hold the size")


@dataclass(frozen=True)
class Scenario:
    id: str
    title: str
    series: str
    summary: str
    drafted: date
    signs: str
    """Why it is worth considering now, or that there is no sign of it."""
    leaves_out: tuple[str, ...]
    reports: tuple[Report, ...]
    cases: tuple[PastCase, ...] = ()
    estimate: Estimate | None = None
    """The size, when there is no past case."""
    remove_trend: bool = True
    """Take away the growth of the year before each case, so only the change is left."""
    starts_after: int | None = None
    """The suggested start, in months after the latest figures."""
    starts_on: date | None = None
    """The suggested start, for an event tied to the calendar."""
    continues_from: date | None = None
    """Set when the event has already begun. The past case is then read from the same point on,
    and there is no start to choose."""
    reworded: tuple[str, str] | None = None
    """The version these words have, and the one they replace without changing what it says. Any
    later change to the idea or its size no longer matches, so it is reviewed again."""

    def __post_init__(self) -> None:
        if self.series not in CATALOGUE:
            raise ValueError(f"unknown series {self.series!r}")
        if bool(self.cases) == bool(self.estimate):
            raise ValueError(f"{self.id}: needs either past cases or an estimate")
        if not self.reports or not self.leaves_out:
            raise ValueError(f"{self.id}: needs a source and what it leaves out")
        begins = (self.starts_after, self.starts_on, self.continues_from)
        if sum(one is not None for one in begins) != 1:
            raise ValueError(f"{self.id}: needs either a start or what it continues from")

    @property
    def version(self) -> str:
        """Changes when the idea or its size could, so that it is reviewed again."""
        parts = (
            self.title,
            self.summary,
            self.signs,
            self.cases,
            self.remove_trend,
            self.continues_from,
        )
        if self.estimate:  # Left out otherwise, so that earlier answers still stand.
            parts += (self.estimate, self.starts_on)
        found = hashlib.sha256(repr(parts).encode()).hexdigest()[:12]
        new, old = self.reworded or ("", "")
        return old if found == new else found


def load(path: Path) -> Scenario:
    raw = tomllib.loads(path.read_text(encoding="utf-8"))
    estimate = raw.pop("estimate", None)
    if estimate:
        estimate = Estimate(**estimate | {"untouched": tuple(estimate.get("untouched", ()))})
    reworded = raw.pop("reworded", None)
    return Scenario(
        id=path.stem,
        reworded=tuple(reworded) if reworded else None,
        estimate=estimate,
        cases=tuple(PastCase(**case) for case in raw.pop("cases", ())),
        reports=tuple(Report(**report) for report in raw.pop("reports")),
        leaves_out=tuple(raw.pop("leaves_out")),
        **raw,
    )


def load_all(folder: Path = LIBRARY) -> list[Scenario]:
    return [load(path) for path in sorted(folder.glob("*.toml"))]


def national(outcomes: pd.DataFrame) -> pd.Series:
    """Return the monthly total of the areas with a figure in every month that any area has.

    Figures with a ``weight`` column are rates, and are averaged over the states by weight. A
    month missing everywhere, such as February 2019, is filled from the months beside it.
    """
    outcomes = outcomes.assign(month=pd.to_datetime(outcomes["month"]))
    rate = "weight" in outcomes
    if rate:
        outcomes = outcomes[outcomes["region"].isin(NATIONAL)]
    table = outcomes.pivot(index="month", columns="region", values="value").dropna(axis="columns")
    if not rate:
        total = table.sum(axis=1)
    else:
        share = outcomes.pivot(index="month", columns="region", values="weight")[table.columns]
        total = (table * share).sum(axis=1) / share.sum(axis=1)
    return total.asfreq("MS").interpolate()


def without_season(total: pd.Series, began: pd.Timestamp) -> pd.Series:
    """Take out the usual swing of each calendar month, measured only before ``began``."""
    swing = season.factors(total[total.index < began])
    return total / swing.reindex(total.index.month).to_numpy()


def case_effect(total: pd.Series, began: pd.Timestamp, remove_trend: bool) -> np.ndarray:
    """Return the log change in each month after ``began``, from 0 to ``CURVE_MONTHS``."""
    months = [began + pd.DateOffset(months=ahead) for ahead in range(CURVE_MONTHS + 1)]
    year_before = began - pd.DateOffset(months=12)
    if year_before not in total.index or months[-1] not in total.index:
        raise ValueError(f"the figures do not cover the case that began in {began:%B %Y}")
    change = np.log(total[months].to_numpy() / total[began])
    if remove_trend:
        change -= np.log(total[began] / total[year_before]) / 12 * np.arange(CURVE_MONTHS + 1)
    return change


def effect(scenario: Scenario, outcomes: pd.DataFrame, data_to: date) -> pd.DataFrame:
    """Return the low, middle and high log change by month since the start.

    With several past cases these are the smallest, the average and the largest.
    """
    if scenario.estimate:
        return estimated(scenario.estimate, 1)
    total = national(outcomes)
    skip = 0
    if scenario.continues_from:
        since = scenario.continues_from
        skip = (data_to.year - since.year) * 12 + data_to.month - since.month
        if skip < 0:
            raise ValueError(f"{scenario.id} has not begun in these figures")
    target = TARGETS.get(scenario.series)
    changes = []
    for case in scenario.cases:
        began = pd.Timestamp(case.began) + pd.DateOffset(months=skip)
        steady = without_season(total, began) if target and target.seasonal else total
        changes.append(case_effect(steady, began, scenario.remove_trend))
    changes = np.array(changes)
    if len(changes) == 1:
        ends = np.array([changes[0] * share for share in (*ONE_CASE_RANGE, 1)])
    else:
        ends = np.array([*changes, changes.mean(axis=0)])
    middle = ends[-1]
    return pd.DataFrame({"low": ends.min(axis=0), "mid": middle, "high": ends.max(axis=0)})


def estimated(estimate: Estimate, carried: float) -> pd.DataFrame:
    """Return the log change by month from a published size.

    ``carried`` is above 1 where some states are untouched, and the rest carry the whole effect.
    """
    built = np.clip(np.arange(CURVE_MONTHS + 1) / estimate.months, 0, 1)
    least, most = ONE_CASE_RANGE
    share = estimate.percent_lower / 100 * carried
    if share * most >= 1:
        raise ValueError("the estimate is larger than the states it reaches")
    return pd.DataFrame(
        {
            name: np.log(1 - share * size * built)
            for name, size in (("low", most), ("mid", 1), ("high", least))
        }
    )


def carried_by_the_rest(untouched: tuple[str, ...], outcomes: pd.DataFrame, by: date) -> float:
    """Return the whole country's figure as a multiple of the states that are not untouched."""
    month = pd.to_datetime(outcomes["month"])
    known = outcomes[month <= pd.Timestamp(by)].sort_values("month")
    last = known.groupby("region")["value"].last()
    return float(last.sum() / last[~last.index.isin(untouched)].sum())


def first_month(scenario: Scenario, data_to: date) -> date:
    """Return the suggested start. A scenario already under way counts from the latest figures."""
    if scenario.starts_on:
        return max(scenario.starts_on, data_to)
    after = scenario.starts_after or 0
    return (pd.Timestamp(data_to) + pd.DateOffset(months=after)).date()


def apply(
    scenario: Scenario,
    base: pd.DataFrame,
    outcomes: pd.DataFrame,
    data_to: date,
    starts: date | None = None,
    strength: float = 1.0,
) -> pd.DataFrame:
    """Return the base case changed by the scenario, with a low and high estimate.

    The start month itself is unchanged, and the effect builds from the month after. ``strength``
    of 0.5 halves it. After the last month of the curve the effect stays where it is.
    """
    if strength <= 0:
        raise ValueError("a scenario needs a strength above zero")
    starts = starts or first_month(scenario, data_to)
    estimate = scenario.estimate
    if estimate:
        carried = carried_by_the_rest(estimate.untouched, outcomes, data_to)
        curve = estimated(estimate, carried) * strength
    else:
        curve = effect(scenario, outcomes, data_to) * strength
    month = pd.to_datetime(base["month"])
    since = (month.dt.year - starts.year) * 12 + month.dt.month - starts.month
    rows = curve.iloc[since.clip(0, CURVE_MONTHS)].set_axis(base.index)
    values = base[["region", "month"]].copy()
    for column in ("low", "mid", "high"):
        values[column] = base["mid"] * np.exp(rows[column])
        if estimate:
            spared = base["region"].isin(estimate.untouched)
            values[column] = values[column].where(~spared, base["mid"])
    return values


def by_id(scenarios: Iterable[Scenario]) -> dict[str, Scenario]:
    return {scenario.id: scenario for scenario in scenarios}
