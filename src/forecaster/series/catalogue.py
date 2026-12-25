"""Describes every series the project loads.

To add one, describe it here and return its values from a source in ``sources``.
"""

from dataclasses import dataclass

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
    """``week`` (starting Monday), ``month``, ``quarter`` or ``year``."""
    lag_days: int
    """Days from the end of a period until its value is published. Err on the late side."""
    category: str
    source: str
    terms_url: str
    area: str = "state"
    """``state``, or ``census region`` when the source publishes nothing smaller."""

    def __post_init__(self) -> None:
        if self.frequency not in ("week", "month", "quarter", "year"):
            raise ValueError(f"{self.id}: unknown frequency {self.frequency!r}")
        if self.area not in ("state", "census region"):
            raise ValueError(f"{self.id}: unknown area {self.area!r}")
        if self.category not in CATEGORIES:
            raise ValueError(f"{self.id}: unknown category {self.category!r}")
        if self.lag_days < 0:
            raise ValueError(f"{self.id}: lag_days cannot be negative")


LABOR = "U.S. Department of Labor, ETA 539"
LABOR_TERMS = "https://www.dol.gov/general/aboutdol/copyright"
BLS = "U.S. Bureau of Labor Statistics, Local Area Unemployment Statistics"
BLS_PRICES = "U.S. Bureau of Labor Statistics, Consumer Price Index"
BEA = "U.S. Bureau of Economic Analysis, regional accounts"
BEA_TERMS = "https://apps.bea.gov/API/_pdf/bea_api_tos.pdf"
USDA_TERMS = "https://www.usda.gov/policies-and-links"
BLS_TERMS = "https://www.bls.gov/developers/termsOfService.htm"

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
        ),
    )
}
