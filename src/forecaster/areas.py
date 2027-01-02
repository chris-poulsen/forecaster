"""The places a figure can be about, and the code that stands for each.

A code's shape says what kind of area it is, so that state figures keep the codes they always had:

==============  ================================  =================
Kind            Code                              Example
==============  ================================  =================
census region   its name                          ``west``
state           two-letter postal code            ``CA``
county          5-digit Census (FIPS) code        ``06037``
city            7-digit Census (FIPS) place code  ``0644000``
==============  ================================  =================

The county and city lists are the Census Bureau's 2020 codes, in ``areas_lists``. Connecticut
also has the planning regions that replaced its counties, from the 2024 list, because sources use
either. Cities are incorporated places only.
"""

import csv
from functools import cache
from pathlib import Path

from forecaster.states import CENSUS_REGIONS, STATES

REGION, STATE, COUNTY, CITY = "census region", "state", "county", "city"
LOCAL = (COUNTY, CITY)
"""Kinds of area smaller than a state."""

FOLDER = Path(__file__).parent / "areas_lists"


@cache
def _listed(file: str) -> dict[str, tuple[str, str]]:
    """Return ``code`` to (state, name) from one list."""
    with (FOLDER / file).open(encoding="utf-8", newline="") as rows:
        return {row["code"]: (row["state"], row["name"]) for row in csv.DictReader(rows)}


def _entry(code: str) -> tuple[str, str, str] | None:
    """Return the level, state and name of a county or city code."""
    for level, file in ((COUNTY, "counties.csv"), (CITY, "cities.csv")):
        if code in _listed(file):
            return (level, *_listed(file)[code])
    return None


def level_of(code: str) -> str:
    """Return what kind of area a code stands for, or raise ValueError."""
    if code in STATES:
        return STATE
    if code in CENSUS_REGIONS:
        return REGION
    found = _entry(code)
    if found is None:
        raise ValueError(f"unknown area code: {code!r}")
    return found[0]


def state_of(code: str) -> str | None:
    """Return the state an area is in. None for a census region."""
    level = level_of(code)
    if level == REGION:
        return None
    return code if level == STATE else _entry(code)[1]


def name_of(code: str) -> str:
    """Return a name that makes sense on its own, such as "Kern County, California"."""
    level = level_of(code)
    if level == REGION:
        return f"The {code.title()} census region"
    if level == STATE:
        return STATES[code]
    _, state, name = _entry(code)
    return f"{name}, {STATES[state]}"


def within(state: str) -> dict[str, str]:
    """Return the counties and then the cities of a state, as code to name, each in name order."""
    found = {}
    for file in ("counties.csv", "cities.csv"):
        rows = sorted((name, code) for code, (of, name) in _listed(file).items() if of == state)
        found |= {code: name for name, code in rows}
    return found
