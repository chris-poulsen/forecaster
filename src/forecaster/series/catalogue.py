"""Describes every series the project loads.

To add one, describe it here and return its values from a source in ``sources``. A series that was
suggested and waits for approval is described in its file in ``forecaster/suggestions/library``
instead, and joins the catalogue from there.
"""

import tomllib
from dataclasses import dataclass
from pathlib import Path

CATEGORIES = {
    "labor market",
    "prices",
    "income and wages",
    "interest rates and credit",
    "housing",
    "energy",
    "benefit rules",
    "benefit administration",
    "government funding",
    "disasters and weather",
    "public health",
    "population and migration",
}
"""Areas of effect, shared by series and events so that one can be matched to the other."""


@dataclass(frozen=True)
class Series:
    id: str
    name: str
    unit: str
    frequency: str
    """``day``, ``week`` (starting Monday), ``month``, ``quarter`` or ``year``."""
    lag_days: int
    """Days from the end of a period until its value is published. Err on the late side."""
    category: str
    source: str
    terms_url: str
    area: str = "state"
    """``state``, or ``census region`` when the source publishes nothing smaller."""
    combine: str = "add"
    """How areas make one national figure: ``add`` a count, ``average`` a score or an index, or
    ``weight`` a rate, which then needs an entry in ``forecaster.targets`` that says by what."""
    notice: str = ""
    """Words the publisher asks for wherever its figures are shown."""

    @property
    def title(self) -> str:
        """The name without its fine print, for labels with little room."""
        return self.name.split(",")[0]

    def __post_init__(self) -> None:
        if self.frequency not in ("day", "week", "month", "quarter", "year"):
            raise ValueError(f"{self.id}: unknown frequency {self.frequency!r}")
        if self.area not in ("state", "census region"):
            raise ValueError(f"{self.id}: unknown area {self.area!r}")
        if self.category not in CATEGORIES:
            raise ValueError(f"{self.id}: unknown category {self.category!r}")
        if self.combine not in ("add", "average", "weight"):
            raise ValueError(f"{self.id}: unknown way to combine areas {self.combine!r}")
        if self.lag_days < 0:
            raise ValueError(f"{self.id}: lag_days cannot be negative")


LABOR = "U.S. Department of Labor, ETA 539"
LABOR_TERMS = "https://www.dol.gov/general/aboutdol/copyright"
BLS = "U.S. Bureau of Labor Statistics, Local Area Unemployment Statistics"
BLS_PRICES = "U.S. Bureau of Labor Statistics, Consumer Price Index"
BEA = "U.S. Bureau of Economic Analysis, regional accounts"
BEA_TERMS = "https://apps.bea.gov/API/_pdf/bea_api_tos.pdf"
USDA_TERMS = "https://www.usda.gov/policies-and-links"
CENSUS = "U.S. Census Bureau, Small Area Income and Poverty Estimates"
CENSUS_TERMS = "https://www.census.gov/about/policies/open-gov/open-data.html"
BLS_TERMS = "https://www.bls.gov/developers/termsOfService.htm"
BLS_NOTICE = (
    "BLS.gov cannot vouch for the data or analyses derived from these data after the data have "
    "been retrieved from BLS.gov."
)
BEA_NOTICE = (
    "This product uses the Bureau of Economic Analysis (BEA) Data API but is not endorsed or "
    "certified by BEA."
)

CATALOGUE = {
    series.id: series
    for series in (
        Series(
            "initial_claims",
            "Initial unemployment claims",
            "claims",
            "week",
            10,
            "labor market",
            LABOR,
            LABOR_TERMS,
        ),
        Series(
            "snap_households",
            "Households receiving SNAP",
            "households",
            "month",
            100,
            "benefit administration",
            "U.S. Department of Agriculture, SNAP Data Tables",
            USDA_TERMS,
        ),
        Series(
            "unemployment_rate",
            "Unemployment rate, not seasonally adjusted",
            "percent",
            "month",
            45,
            "labor market",
            BLS,
            BLS_TERMS,
            combine="weight",
            notice=BLS_NOTICE,
        ),
        Series(
            "employment",
            "Employed people, not seasonally adjusted",
            "people",
            "month",
            45,
            "labor market",
            BLS,
            BLS_TERMS,
            notice=BLS_NOTICE,
        ),
        Series(
            "food_prices",
            "Food at home prices, not seasonally adjusted",
            "index, 1982-84 = 100",
            "month",
            20,
            "prices",
            BLS_PRICES,
            BLS_TERMS,
            "census region",
            "average",
            BLS_NOTICE,
        ),
        Series(
            "rent_prices",
            "Rent prices, not seasonally adjusted",
            "index, 1982-84 = 100",
            "month",
            20,
            "housing",
            BLS_PRICES,
            BLS_TERMS,
            "census region",
            "average",
            BLS_NOTICE,
        ),
        Series(
            "energy_prices",
            "Energy prices, not seasonally adjusted",
            "index, 1982-84 = 100",
            "month",
            20,
            "energy",
            BLS_PRICES,
            BLS_TERMS,
            "census region",
            "average",
            BLS_NOTICE,
        ),
        Series(
            "personal_income",
            "Personal income, seasonally adjusted",
            "thousands of dollars, annual rate",
            "quarter",
            100,
            "income and wages",
            BEA,
            BEA_TERMS,
            notice=BEA_NOTICE,
        ),
        Series(
            "transfer_receipts",
            "Government benefits paid to people, seasonally adjusted",
            "thousands of dollars, annual rate",
            "quarter",
            100,
            "benefit administration",
            BEA,
            BEA_TERMS,
            notice=BEA_NOTICE,
        ),
        Series(
            "medicaid_benefits",
            "Medicaid benefits, seasonally adjusted",
            "thousands of dollars, annual rate",
            "quarter",
            100,
            "benefit administration",
            BEA,
            BEA_TERMS,
            notice=BEA_NOTICE,
        ),
        Series(
            "people_in_poverty",
            "People in poverty, yearly estimate",
            "people",
            "year",
            380,
            "income and wages",
            CENSUS,
            CENSUS_TERMS,
        ),
        Series(
            "poverty_rate",
            "Poverty rate, yearly estimate",
            "percent",
            "year",
            380,
            "income and wages",
            CENSUS,
            CENSUS_TERMS,
            combine="average",
        ),
        Series(
            "medicaid_enrollment",
            "People enrolled in Medicaid or CHIP",
            "people",
            "month",
            100,
            "benefit administration",
            "Centers for Medicare & Medicaid Services, Performance Indicator dataset",
            "https://www.usa.gov/government-works",
        ),
        Series(
            "population",
            "Population at midyear",
            "people",
            "year",
            120,
            "population and migration",
            BEA,
            BEA_TERMS,
            notice=BEA_NOTICE,
        ),
        Series(
            "snap_time_limit_waiver",
            "SNAP work time limit waived",
            "1 = whole state, 0.5 = part, 0 = none",
            "quarter",
            0,
            "benefit rules",
            "U.S. Department of Agriculture, ABAWD Waiver Status",
            USDA_TERMS,
            combine="average",
        ),
    )
}

SUGGESTIONS = Path(__file__).resolve().parents[1] / "suggestions" / "library"


def _suggested() -> dict[str, Series]:
    """Return the series described by suggestions, approved or not.

    Being here only says what a series is. ``forecaster.suggestions`` decides whether it loads.
    """
    found = {}
    for path in sorted(SUGGESTIONS.glob("*.toml")):
        series = Series(**tomllib.loads(path.read_text(encoding="utf-8"))["series"])
        if series.id in CATALOGUE or series.id in found:
            raise ValueError(f"{path.name}: {series.id} is already a series")
        found[series.id] = series
    return found


SUGGESTED = _suggested()
CATALOGUE |= SUGGESTED
