"""Load yearly poverty estimates for states and counties.

Source: U.S. Census Bureau, Small Area Income and Poverty Estimates (SAIPE). No key is needed.
Each year is a separate file, published about a year after the year it describes. The figures are
model estimates, and a small county's can be off by a fifth or more.
"""

import re
import urllib.error
from datetime import date
from pathlib import Path

import pandas as pd

from forecaster import areas
from forecaster.download import download
from forecaster.series.observations import validate
from forecaster.states import STATE_NUMBERS

URL = (
    "https://www2.census.gov/programs-surveys/saipe/datasets/"
    "{year}/{year}-state-and-county/est{short:02d}all.xls"
)
FIRST_YEAR = 2010
COLUMNS = {
    "povertyestimateallages": "people_in_poverty",
    "povertypercentallages": "poverty_rate",
}
"""Columns used, named without spaces and punctuation, which differ between years."""


def fetch(folder: Path, today: date | None = None) -> Path:
    """Download every published year into ``folder`` that is not already there."""
    folder = folder / "saipe"
    last = (today or date.today()).year - 1
    for year in range(FIRST_YEAR, last + 1):
        path = folder / f"{year}.xls"
        if path.exists():
            continue
        try:
            download(URL.format(year=year, short=year % 100), path)
        except urllib.error.HTTPError as error:
            # The latest years may not be published yet.
            if error.code != 404 or year < last - 1:
                raise
    return folder


def parse_year(cells: pd.DataFrame, year: int) -> pd.DataFrame:
    """Return ``series``, ``state``, ``county``, ``period`` and ``value`` from one year's sheet.

    ``state`` and ``county`` are FIPS numbers. A county of ``000`` is the state's total.
    """
    names = cells.fillna("").map(lambda cell: re.sub(r"[^a-z]", "", str(cell).lower()))
    headers = [i for i in names.index if names.iloc[i, 0].startswith("statefips")]
    if not headers:
        raise ValueError(f"{year}: no row of column headings")
    header = names.iloc[headers[0]]
    found = {series: header[header == column].index for column, series in COLUMNS.items()}
    if any(len(columns) != 1 for columns in found.values()):
        raise ValueError(f"{year}: the poverty columns were not found")
    rows = cells.iloc[headers[0] + 1 :]
    rows = rows[rows[0].astype(str).str.fullmatch(r"\d{1,2}") & rows[1].notna()]
    frames = [
        pd.DataFrame(
            {
                "series": series,
                "state": rows[0].astype(str).str.zfill(2),
                "county": rows[1].astype(str).str.zfill(3),
                "period": pd.Timestamp(year, 1, 1),
                "value": pd.to_numeric(rows[columns[0]], errors="coerce"),
            }
        )
        for series, columns in found.items()
    ]
    return pd.concat(frames, ignore_index=True).dropna(subset="value")


def read(folder: Path) -> pd.DataFrame:
    paths = sorted(folder.glob("*.xls"))
    if not paths:
        raise ValueError("no poverty files were downloaded")
    return pd.concat(
        [parse_year(pd.read_excel(p, header=None, dtype=str), int(p.stem)) for p in paths],
        ignore_index=True,
    )


def states(table: pd.DataFrame) -> pd.DataFrame:
    """Return the state totals as observations."""
    codes = {number: code for code, number in STATE_NUMBERS.items()}
    rows = table[(table["county"] == "000") & table["state"].isin(codes)]
    return validate(rows.assign(region=rows["state"].map(codes)))


def counties(table: pd.DataFrame) -> pd.DataFrame:
    """Return the county rows, with our county codes. Codes no longer listed are left out."""
    rows = table.assign(region=table["state"] + table["county"], level=areas.COUNTY)
    known = {code for state in STATE_NUMBERS for code in areas.within(state) if len(code) == 5}
    return rows[rows["region"].isin(known)]


def load(folder: Path) -> pd.DataFrame:
    """Return state observations from files that were downloaded earlier."""
    return states(read(folder))
