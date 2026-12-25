"""Load monthly Medicaid and CHIP enrollment by state.

Source: Centers for Medicare & Medicaid Services, "State Medicaid and CHIP Applications,
Eligibility Determinations, and Enrollment Data". No key is needed.

Each month appears twice, first as a preliminary count and a month later as an updated one.
The updated count is used where there is one.
"""

from pathlib import Path

import pandas as pd

from forecaster.download import download
from forecaster.series.observations import validate
from forecaster.states import STATES

DATASET = "6165f45b-ca93-5bb5-9d06-db29c692a360"
URL = f"https://data.medicaid.gov/api/1/datastore/query/{DATASET}/0/download?format=csv"

FIRST_MONTH = "201706"
"""The only earlier month in the file is September 2013, on its own."""

TERRITORIES = {"GU", "PR", "VI"}
"""Not in the source."""


def fetch(path: Path) -> Path:
    """Download the whole history to ``path``."""
    return download(URL, path)


def parse(table: pd.DataFrame) -> pd.DataFrame:
    """Return the observations, leaving out months a state reported as zero.

    Raises ValueError if a value is not a number or a state is missing.
    """
    rows = table[table["Reporting Period"] >= FIRST_MONTH]
    # "P" sorts before "U", so the last row for a month is the updated one if it exists.
    rows = rows.sort_values("Preliminary or Updated")
    observations = pd.DataFrame(
        {
            "series": "medicaid_enrollment",
            "region": rows["State Abbreviation"],
            "period": pd.to_datetime(rows["Reporting Period"], format="%Y%m"),
            "value": pd.to_numeric(rows["Total Medicaid and CHIP Enrollment"]),
        }
    )
    observations = observations[observations["value"] != 0].dropna(subset="value")
    observations = observations.drop_duplicates(["region", "period"], keep="last")
    absent = set(STATES) - TERRITORIES - set(observations["region"])
    if absent:
        raise ValueError(f"Medicaid data has nothing for {sorted(absent)}")
    return validate(observations)


def load(path: Path) -> pd.DataFrame:
    """Read a downloaded file and return the observations."""
    return parse(pd.read_csv(path, dtype=str))
