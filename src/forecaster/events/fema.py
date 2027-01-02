"""Turn FEMA disaster declarations into past events.

Source: OpenFEMA Disaster Declarations Summaries, one row per declaration and county.
This product uses the Federal Emergency Management Agency's OpenFEMA API, but is not
endorsed by FEMA.
"""

import math
from datetime import date
from pathlib import Path

import pandas as pd

from forecaster.download import download
from forecaster.types import Event

URL = "https://www.fema.gov/api/open/v2/DisasterDeclarationsSummaries.csv?$allrecords=true"

COLUMNS = [
    "state",
    "incidentId",
    "declarationType",
    "declarationDate",
    "incidentType",
    "incidentBeginDate",
    "placeCode",
    "designatedArea",
]

COUNTIES_SINCE = date(1964, 1, 1)
"""Earlier declarations name no counties, so their size is unknown and they are left out."""

FULL_SEVERITY_AREAS = 100
"""Number of designated areas at which severity reaches 1."""

TYPE_PRIORITY = {"DR": 0, "EM": 1, "FM": 2}
"""Which declaration names the category when one incident has several."""


def severity(areas: int) -> float:
    """Score an event from the number of counties (or similar areas) designated.

    The scale is logarithmic, so going from 1 county to 10 counts for more than going
    from 60 to 70. It uses nothing about other events, so later data cannot change it.
    """
    return min(1.0, math.log1p(areas) / math.log1p(FULL_SEVERITY_AREAS))


def parse(declarations: pd.DataFrame, as_of: date | None = None) -> list[Event]:
    """Return one event per incident and state, oldest first.

    With ``as_of``, only declarations made by that date are used.
    """
    missing = set(COLUMNS) - set(declarations.columns)
    if missing:
        raise ValueError(f"declarations are missing columns: {sorted(missing)}")
    rows = declarations[COLUMNS].copy()
    if rows.isna().any().any():
        raise ValueError("declarations have empty values")
    for column in ("declarationDate", "incidentBeginDate"):
        rows[column] = pd.to_datetime(rows[column].str[:10], format="%Y-%m-%d")
    rows = rows[rows["declarationDate"] >= pd.Timestamp(COUNTIES_SINCE)]
    if as_of is not None:
        rows = rows[rows["declarationDate"] <= pd.Timestamp(as_of)]

    events = []
    for (incident, state), group in rows.groupby(["incidentId", "state"]):
        main = min(
            group.itertuples(),
            key=lambda r: (TYPE_PRIORITY.get(r.declarationType, 3), r.declarationDate),
        )
        # Fire declarations marked "Statewide" do not mean the whole state was affected.
        whole_state = group["designatedArea"] == "Statewide"
        statewide = (whole_state & (group["declarationType"] != "FM")).any()
        events.append(
            Event(
                id=f"fema-{incident}-{state}",
                category=main.incidentType.strip().lower().replace(" ", "_"),
                region=state,
                start=group["incidentBeginDate"].min().date(),
                severity=1.0 if statewide else severity(group["placeCode"].nunique()),
            )
        )
    return sorted(events, key=lambda e: (e.start, e.id))


def by_county(declarations: pd.DataFrame) -> pd.DataFrame:
    """Return one row per event and county named in its declarations.

    ``declared`` is the first day the county's declaration was known, as far as the file says.
    Declarations for a whole state name no county and are left to ``parse``.
    """
    columns = [*COLUMNS, "fipsStateCode", "fipsCountyCode"]
    rows = declarations[columns].dropna()
    rows = rows[(rows["fipsCountyCode"] != "000") & (rows["declarationDate"].str[:10] >= "1964")]
    rows = rows.assign(
        county=rows["fipsStateCode"] + rows["fipsCountyCode"],
        id="fema-" + rows["incidentId"] + "-" + rows["state"],
        category=rows["incidentType"].str.strip().str.lower().str.replace(" ", "_"),
        start=rows["incidentBeginDate"].str[:10],
        declared=rows["declarationDate"].str[:10],
    )
    found = rows.groupby(["id", "county"], as_index=False).agg(
        category=("category", "first"), start=("start", "min"), declared=("declared", "min")
    )
    return found[["id", "county", "category", "start", "declared"]]


def fetch(path: Path) -> Path:
    """Download every declaration to ``path``."""
    return download(URL, path)


def load(path: Path, as_of: date | None = None) -> list[Event]:
    """Read a downloaded file and return its events."""
    return parse(pd.read_csv(path, dtype=str, usecols=COLUMNS), as_of)
