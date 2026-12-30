"""The series that are forecast, and everything that differs between them.

Code that saves, adds up, words or draws a forecast reads it from here. Every weekly, monthly or
quarterly series in the catalogue is in ``TARGETS``, worded from its entry there. Those with wording
of their own are listed first. Scenarios for a series are files in ``scenarios/library`` that name
it. They are optional, and only monthly series can have them.

In the tables of figures and forecasts, the column ``month`` holds the first day of each period,
whatever its length.
"""

from dataclasses import dataclass
from datetime import date

import pandas as pd

from forecaster.season import CYCLE
from forecaster.series.catalogue import CATALOGUE, Series
from forecaster.states import CENSUS_REGIONS, REGION_OF, STATES

AHEAD = {"week": 52, "month": 24, "quarter": 4}
"""Periods a base case covers. Quarterly figures stop at a year, because "Like last year" would
repeat the same level in a second one."""
ALL_STATES = "US"
NATIONAL = frozenset(state for states in CENSUS_REGIONS.values() for state in states)
"""The 50 states and DC, which a national rate covers."""


@dataclass(frozen=True)
class Target:
    series: str
    """Its id in the series catalogue."""
    name: str
    noun: str
    """What one value counts or measures, in the middle of a sentence."""
    figures: str
    """What its published numbers are called, as in "New SNAP figures"."""
    forecast_type: str
    assumes: str
    """What the base case leaves out, in a sentence."""
    source_note: str
    color: str
    """Its color on every chart and label. Chosen to stay apart for color-blind readers."""
    icon: str
    """A Material icon, so that color is never the only thing that tells series apart."""
    weight: str | None = None
    """None for a count, which states add up. A rate names the series of people employed, from
    which each state's share of a combined rate is worked out."""
    seasonal: bool = False
    """Whether the figures swing with the time of year enough to hide what an event did."""
    dollars: int = 0
    """Dollars that one unit of the figures stands for. 0 when they are not money."""

    @property
    def is_rate(self) -> bool:
        return self.weight is not None

    @property
    def is_average(self) -> bool:
        """Whether areas are averaged, each counting the same, as for a price index."""
        return CATALOGUE[self.series].combine == "average"

    def area(self, state: str) -> str | None:
        """Return the area whose figures stand for a state: itself, or its census region."""
        return state if CATALOGUE[self.series].area == "state" else REGION_OF.get(state)

    @property
    def frequency(self) -> str:
        """``week``, ``month`` or ``quarter``."""
        return CATALOGUE[self.series].frequency

    @property
    def ahead(self) -> int:
        return AHEAD[self.frequency]

    @property
    def per_year(self) -> int:
        return CYCLE[self.frequency]

    @property
    def year(self) -> pd.DateOffset:
        """The step back to the same time a year earlier."""
        return pd.DateOffset(weeks=52) if self.frequency == "week" else pd.DateOffset(years=1)

    def period(self, day: date) -> str:
        """Name the period that starts on ``day``, in the middle of a sentence."""
        if self.frequency == "week":
            return f"the week of {day:%-d %B %Y}"
        if self.frequency == "quarter":
            last = pd.Timestamp(day) + pd.DateOffset(months=2)
            return f"{day:%B} to {last:%B %Y}"
        return f"{day:%B %Y}"

    def format(self, value: float) -> str:
        if self.is_rate:
            return f"{value:.1f}%"
        if self.is_average:
            return f"{value:,.1f}"
        if not self.dollars:
            return f"{value:,.0f}"
        amount = value * self.dollars
        for size, name in ((1e12, "trillion"), (1e9, "billion"), (1e6, "million")):
            if abs(amount) >= size:
                return f"${amount / size:,.3g} {name}"
        return f"${amount:,.0f}"

    def approximately(self, value: float) -> str:
        """Round so that a what-if does not look exact."""
        return f"{value:.1f}%" if self.is_rate else f"{float(f'{value:.3g}'):,.0f}"


SNAP = Target(
    series="snap_households",
    name="SNAP households",
    noun="households",
    figures="SNAP figures",
    forecast_type="SNAP households, monthly",
    assumes="It assumes no new recession, pandemic or rule change.",
    source_note="Source: U.S. Department of Agriculture.",
    color="#2a78d6",
    icon=":material/shopping_basket:",
)

UNEMPLOYMENT = Target(
    series="unemployment_rate",
    name="Unemployment rate",
    noun="unemployment rate",
    figures="unemployment figures",
    forecast_type="Unemployment rate, monthly, not seasonally adjusted",
    assumes="It assumes no new recession or pandemic.",
    source_note=(
        "Source: U.S. Bureau of Labor Statistics, not seasonally adjusted. BLS.gov cannot vouch "
        "for the data or analyses derived from these data after the data have been retrieved "
        "from BLS.gov."
    ),
    color="#c2408f",
    icon=":material/work:",
    weight="employment",
    seasonal=True,
)

CLAIMS = Target(
    series="initial_claims",
    name="Unemployment claims",
    noun="new unemployment claims",
    figures="unemployment claims figures",
    forecast_type="Initial unemployment claims, weekly, not seasonally adjusted",
    assumes="It assumes no new recession, pandemic or large layoffs.",
    source_note="Source: U.S. Department of Labor.",
    color="#d9581a",
    icon=":material/assignment:",
    seasonal=True,
)

INCOME = Target(
    series="personal_income",
    name="Personal income",
    noun="personal income",
    figures="personal income figures",
    forecast_type="Personal income, quarterly, seasonally adjusted at a yearly rate",
    assumes=(
        "Figures are yearly rates and are not adjusted for inflation. It assumes no new "
        "recession, pandemic or one-time government payments."
    ),
    source_note=(
        "Source: U.S. Bureau of Economic Analysis. This product uses the Bureau of Economic "
        "Analysis (BEA) Data API but is not endorsed or certified by BEA."
    ),
    color="#00a386",
    icon=":material/payments:",
    dollars=1000,
)

LOOKS = {
    "labor market": ("#8a5a00", ":material/engineering:"),
    "prices": ("#b03a48", ":material/sell:"),
    "housing": ("#5b6bbf", ":material/home:"),
    "energy": ("#9a6a00", ":material/bolt:"),
    "income and wages": ("#00a386", ":material/payments:"),
    "benefit administration": ("#3f7f93", ":material/volunteer_activism:"),
}
"""A color and icon by topic, because no set of colors stays apart for dozens of series."""
OTHER_LOOK = ("#6b7280", ":material/show_chart:")
PROPER_NAMES = {"Medicaid", "SNAP"}
ENOUGH_AREAS = 0.97
"""The share of the usual number of areas that a period needs before it gives a national figure."""
NOT_FORECAST = {"benefit rules"}
"""Topics whose series are decisions, not something with a course of its own."""


def described(series: Series) -> Target:
    """Return a target worded from the catalogue alone."""
    color, icon = LOOKS.get(series.category, OTHER_LOOK)
    noun = series.title
    if noun.split()[0] not in PROPER_NAMES:
        noun = noun[0].lower() + noun[1:]
    money = series.unit.startswith("thousands of dollars")
    assumes = "It assumes no new recession, pandemic or rule change."
    if money:
        assumes = "Figures are not adjusted for inflation. " + assumes
    return Target(
        series=series.id,
        name=series.title,
        noun=noun,
        figures="figures",
        forecast_type=f"{series.name}, every {series.frequency}",
        assumes=assumes,
        source_note=f"Source: {series.source}. {series.notice}".strip(),
        color=color,
        icon=icon,
        dollars=1000 if money else 0,
    )


FEATURED = {target.series: target for target in (SNAP, UNEMPLOYMENT, CLAIMS, INCOME)}
"""The series with wording of their own."""
TARGETS = FEATURED | {
    series.id: described(series)
    for series in sorted(CATALOGUE.values(), key=lambda series: series.name)
    if series.id not in FEATURED
    and series.frequency in AHEAD
    and series.category not in NOT_FORECAST
}
"""In the order they are shown everywhere. Includes suggested sources, which have no figures until a
person approves them."""


def history(observations: pd.DataFrame, target: Target) -> pd.DataFrame:
    """Return a target's ``region``, ``month`` and ``value`` from the observations table.

    A rate also gets ``weight``, the labor force, from employment and the rate itself. Months
    without both are left out. Other columns, such as ``loaded_at``, are kept.
    """
    rows = observations[observations["series"] == target.series]
    table = rows.drop(columns="series").rename(columns={"period": "month"})
    table = table.assign(month=pd.to_datetime(table["month"]))
    if target.is_rate:
        employed = observations[observations["series"] == target.weight]
        employed = employed.assign(month=pd.to_datetime(employed["period"]))
        table = table.merge(
            employed[["region", "month", "value"]].rename(columns={"value": "employed"}),
            on=["region", "month"],
        )
        table["weight"] = table.pop("employed") / (1 - table["value"] / 100)
    return table.sort_values(["region", "month"], ignore_index=True)


def weights(outcomes: pd.DataFrame, month) -> pd.Series | None:
    """Return each state's weight in its latest month up to ``month``, or None for a count."""
    if "weight" not in outcomes:
        return None
    known = outcomes[pd.to_datetime(outcomes["month"]) <= pd.Timestamp(month)]
    return known.sort_values("month").groupby("region")["weight"].last()


def combine(
    values: pd.DataFrame,
    target: Target,
    state: str,
    by_region: pd.Series | None = None,
    column: str = "mid",
) -> pd.Series:
    """Return a saved case's months for one state, or for all of them together.

    Counts are added. A rate is averaged, weighting each state by ``by_region``. An index is
    averaged with every area counting the same.
    """
    if state != ALL_STATES:
        values = values[values["region"] == target.area(state)]
    elif target.is_rate:
        values = values[values["region"].isin(NATIONAL & set(by_region.index))]
        share = values["region"].map(by_region)
        totals = (values[column] * share).groupby(values["month"]).sum()
        return (totals / share.groupby(values["month"]).sum()).rename(column)
    by_month = values.groupby("month")[column]
    return by_month.mean() if target.is_average else by_month.sum()


def actual(outcomes: pd.DataFrame, target: Target, state: str) -> pd.Series:
    """Return what happened, by month, for one state or all of them together.

    A month with fewer states than usual has no combined figure, because a missing state would
    look like a fall. States report at different speeds, so this is common in the latest month.
    """
    if state != ALL_STATES:
        rows = outcomes[outcomes["region"] == target.area(state)]
        return rows.set_index("month")["value"].sort_index()
    if target.is_rate:
        outcomes = outcomes[outcomes["region"].isin(NATIONAL)]
        parts = outcomes.assign(top=outcomes["value"] * outcomes["weight"])
    else:
        parts = outcomes.assign(top=outcomes["value"], weight=1.0)
    totals = parts.groupby("month").agg(
        top=("top", "sum"), bottom=("weight", "sum"), count=("top", "count")
    )
    nearby = totals["count"].rolling(9, center=True, min_periods=1).median()
    totals = totals[totals["count"] >= nearby * ENOUGH_AREAS]
    usual = totals["count"].iloc[-9:-1].median() if len(totals) > 1 else 0
    while len(totals) > 1 and totals["count"].iloc[-1] < usual * ENOUGH_AREAS:
        totals = totals.iloc[:-1]
    averaged = target.is_rate or target.is_average
    result = totals["top"] / totals["bottom"] if averaged else totals["top"]
    return result.rename("value")


def place(state: str) -> str:
    return STATES.get(state, "All states")
