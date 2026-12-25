"""Load personal income, government benefits and population by state.

Source: U.S. Bureau of Economic Analysis, regional accounts, from the zip files on its
download page. No key is needed. The population figures in it are made by the Census Bureau.

Quarterly figures are seasonally adjusted at annual rates, because BEA publishes no
unadjusted ones by state. Revisions can use later quarters.
"""

import zipfile
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from forecaster.download import download
from forecaster.series.observations import validate
from forecaster.states import STATE_NUMBERS

URL = "https://apps.bea.gov/regional/zip/{archive}.zip"

UNAVAILABLE = {"(NA)", "(NM)"}


@dataclass(frozen=True)
class Report:
    archive: str
    table: str
    lines: dict[str, str]
    """BEA line number to our series."""


REPORTS = (
    Report(
        "SQINC",
        "SQINC35",
        {"10": "personal_income", "1000": "transfer_receipts", "2221": "medicaid_benefits"},
    ),
    Report("SAINC", "SAINC1", {"2": "population"}),
)

STATES_BY_FIPS = {f"{number}000": state for state, number in STATE_NUMBERS.items()}


def fetch(folder: Path) -> Path:
    """Download each zip file to ``folder``."""
    for report in REPORTS:
        download(URL.format(archive=report.archive), folder / f"{report.archive}.zip")
    return folder


def period_start(column: str) -> pd.Timestamp:
    """Return the first day of a column named like ``2026:Q3`` or ``2025``."""
    year, _, quarter = column.partition(":Q")
    return pd.Timestamp(int(year), 3 * int(quarter) - 2 if quarter else 1, 1)


def parse(table: pd.DataFrame, lines: dict[str, str]) -> pd.DataFrame:
    """Return the observations for the chosen lines, leaving out unavailable figures.

    National and regional totals are dropped, as are the notes at the foot of the file.
    """
    rows = table.assign(
        region=table["GeoFIPS"].str.strip(' "').map(STATES_BY_FIPS),
        series=table["LineCode"].str.strip().map(lines),
    ).dropna(subset=["region", "series"])
    periods = [column for column in table.columns if column[:4].isdigit()]
    long = rows.melt(["series", "region"], periods, "period", "value")
    long["value"] = long["value"].str.strip()
    long = long[~long["value"].isin(UNAVAILABLE)]
    long["value"] = pd.to_numeric(long["value"])
    long["period"] = long["period"].map(period_start)
    observations = validate(long)

    expected = {(s, r) for s in lines.values() for r in STATES_BY_FIPS.values() if r != "PR"}
    absent = expected - set(zip(observations["series"], observations["region"], strict=True))
    if absent:
        raise ValueError(f"BEA returned nothing for {len(absent)} series: {sorted(absent)[:5]}")
    return observations


def load(folder: Path) -> pd.DataFrame:
    """Read the downloaded zip files and return the observations."""
    frames = []
    for report in REPORTS:
        with zipfile.ZipFile(folder / f"{report.archive}.zip") as archive:
            prefix = f"{report.table}__ALL_AREAS"
            names = [name for name in archive.namelist() if name.startswith(prefix)]
            if len(names) != 1:
                raise ValueError(f"expected one {prefix} file, found {len(names)}")
            with archive.open(names[0]) as file:
                table = pd.read_csv(file, dtype=str, encoding="latin-1")
        frames.append(parse(table, report.lines))
    return validate(pd.concat(frames, ignore_index=True))
