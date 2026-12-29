"""The series that are forecast, and everything that differs between them.

Code that saves, adds up, words or draws a forecast reads it from here, so that another series is
one more entry in ``TARGETS``. Each needs monthly figures by state. Scenarios for it are files in
``scenarios/library`` that name it, and they are optional.
"""

from dataclasses import dataclass

import pandas as pd

from forecaster.states import CENSUS_REGIONS, STATES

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
    base_description: str
    method: str
    base_title: str
    """What the base case assumes, in a few words."""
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

    @property
    def is_rate(self) -> bool:
        return self.weight is not None

    def format(self, value: float) -> str:
        return f"{value:.1f}%" if self.is_rate else f"{value:,.0f}"

    def approximately(self, value: float) -> str:
        """Round so that a what-if does not look exact."""
        return f"{value:.1f}%" if self.is_rate else f"{float(f'{value:.3g}'):,.0f}"


SNAP = Target(
    series="snap_households",
    name="SNAP households",
    noun="households",
    figures="SNAP figures",
    forecast_type="SNAP households, monthly",
    base_description=(
        "Each state stays at its latest published number of households. Since 2020, no method "
        "tested has been more accurate. It assumes no new recession, pandemic or rule change."
    ),
    source_note="Source: U.S. Department of Agriculture.",
    method="no-change-v1",
    base_title="Nothing changes",
    color="#2a78d6",
    icon=":material/shopping_basket:",
)

UNEMPLOYMENT = Target(
    series="unemployment_rate",
    name="Unemployment rate",
    noun="unemployment rate",
    figures="unemployment figures",
    forecast_type="Unemployment rate, monthly, not seasonally adjusted",
    base_description=(
        "Each state stays at its latest unemployment rate, apart from the usual swing with the "
        "time of year. In tests from 1995 to 2026, no method tried was more accurate. It assumes "
        "no new recession or pandemic."
    ),
    source_note=(
        "Source: U.S. Bureau of Labor Statistics, not seasonally adjusted. BLS.gov cannot vouch "
        "for the data or analyses derived from these data after the data have been retrieved "
        "from BLS.gov."
    ),
    method="same-season-v1",
    base_title="Nothing changes but the season",
    color="#c2408f",
    icon=":material/work:",
    weight="employment",
    seasonal=True,
)

TARGETS = {target.series: target for target in (SNAP, UNEMPLOYMENT)}
"""In the order they are shown everywhere."""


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

    Counts are added. A rate is averaged, weighting each state by ``by_region``.
    """
    if state != ALL_STATES:
        values = values[values["region"] == state]
    elif target.is_rate:
        values = values[values["region"].isin(NATIONAL & set(by_region.index))]
        share = values["region"].map(by_region)
        totals = (values[column] * share).groupby(values["month"]).sum()
        return (totals / share.groupby(values["month"]).sum()).rename(column)
    return values.groupby("month")[column].sum()


def actual(outcomes: pd.DataFrame, target: Target, state: str) -> pd.Series:
    """Return what happened, by month, for one state or all of them together.

    States report at different speeds, so the combined figure stops at the last month that has
    as many states as usual. Otherwise a missing state would look like a fall.
    """
    if state != ALL_STATES:
        rows = outcomes[outcomes["region"] == state]
        return rows.set_index("month")["value"].sort_index()
    if target.is_rate:
        outcomes = outcomes[outcomes["region"].isin(NATIONAL)]
        parts = outcomes.assign(top=outcomes["value"] * outcomes["weight"])
    else:
        parts = outcomes.assign(top=outcomes["value"], weight=1.0)
    totals = parts.groupby("month").agg(
        top=("top", "sum"), bottom=("weight", "sum"), count=("top", "count")
    )
    usual = totals["count"].iloc[-9:-1].median() if len(totals) > 1 else 0
    while len(totals) > 1 and totals["count"].iloc[-1] < usual * 0.97:
        totals = totals.iloc[:-1]
    result = totals["top"] / totals["bottom"] if target.is_rate else totals["top"]
    return result.rename("value")


def place(state: str) -> str:
    return STATES.get(state, "All states")
