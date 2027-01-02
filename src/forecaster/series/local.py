"""County figures from sources the project already uses.

They keep the series ids of the state figures, but not always their frequency: BEA publishes county
income once a year, and USDA counts SNAP households by county in January and July only. Rows have
the columns of ``observations`` plus ``level`` and are stored apart from the state figures.
"""

import io
import json
import os
import re
import time
import urllib.parse
import urllib.request
import zipfile
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path

import pandas as pd

from forecaster import areas
from forecaster.download import TIMEOUT_SECONDS, download
from forecaster.outcomes import snap
from forecaster.series import bea, bls, saipe
from forecaster.series.observations import validate_local
from forecaster.states import STATE_NUMBERS

FREQUENCIES = {
    "unemployment_rate": "month",
    "employment": "month",
    "snap_households": "month",
    "personal_income": "year",
    "population": "year",
    "people_in_poverty": "year",
    "poverty_rate": "year",
}
"""How often each county series comes, which may differ from the state series of the same id."""

BLS_FIRST_YEAR = 2008
"""Keeps a load to about 130 of the 500 requests BLS allows each day."""
BLS_PAUSE_SECONDS = 0.25
BLS_MOSTLY = 0.9
"""Share of counties BLS must answer for. A few codes have changed and have no figures."""

SNAP_FIRST_YEAR = 2008
SNAP_MOSTLY = 0.75
"""Share of a state's households that county offices must hold for its counties to be used."""
SNAP_SHORTEST = 0.7
"""Share of a county's name that a shortened office name must keep."""
SNAP_ROW = re.compile(r"^(\d{5})\d{2} ([A-Z]{2}) \w+ (.*)$")
SNAP_HOUSEHOLDS = 11
"""Column holding all households, with and without other public assistance."""
SNAP_FILE = re.compile(r"(JAN|JUL) (\d{4})\.xlsx?", re.IGNORECASE)

BEA_LINES = {"1": "personal_income", "2": "population"}


def _rows(series: str, region: Iterable[str], period, value) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "series": series,
            "level": areas.COUNTY,
            "region": list(region),
            "period": period,
            "value": value,
        }
    )


def county_codes() -> list[str]:
    """Return every county code of the states and territories that BLS covers."""
    return sorted(code for state in STATE_NUMBERS for code in areas.within(state) if len(code) == 5)


# Unemployment and employment


def bls_ids() -> dict[str, tuple[str, str]]:
    """BLS series id to our series and county code."""
    return {
        f"LAUCN{county}{'0' * 8}{measure}": (series, county)
        for county in county_codes()
        for measure, series in bls.MEASURES.items()
    }


def bls_requests(last_year: int) -> list[dict]:
    ids = list(bls_ids())
    return [
        {
            "seriesid": ids[i : i + bls.SERIES_PER_REQUEST],
            "startyear": str(start),
            "endyear": str(min(start + bls.YEARS_PER_REQUEST - 1, last_year)),
        }
        for start in range(BLS_FIRST_YEAR, last_year + 1, bls.YEARS_PER_REQUEST)
        for i in range(0, len(ids), bls.SERIES_PER_REQUEST)
    ]


def parse_bls(replies: list[dict]) -> pd.DataFrame:
    """Return county observations, or raise ValueError if many counties are missing."""
    ids = bls_ids()
    rows = []
    for reply in replies:
        results = reply["Results"]
        for group in results if isinstance(results, list) else [results]:
            for series in group["series"]:
                name, county = ids[series["seriesID"]]
                for item in series["data"]:
                    if item["period"] == "M13" or item["value"].strip() == "-":
                        continue
                    month = pd.Timestamp(int(item["year"]), int(item["period"][1:]), 1)
                    value = float(item["value"].replace(",", ""))
                    rows.append((name, areas.COUNTY, county, month, value))
    table = pd.DataFrame(rows, columns=["series", "level", "region", "period", "value"])
    for series in bls.MEASURES.values():
        found = table.loc[table["series"] == series, "region"].nunique()
        if found < BLS_MOSTLY * len(county_codes()):
            raise ValueError(f"BLS returned {series} for only {found:,} counties")
    return validate_local(table, FREQUENCIES)


def read_bls(folder: Path) -> pd.DataFrame:
    key = os.environ.get(bls.KEY_NAME, "").strip()
    if not key:
        raise bls.MissingKey(f"{bls.KEY_NAME} is not set")
    replies = []
    for body in bls_requests(pd.Timestamp.today().year):
        replies.append(bls.ask(body, key))
        time.sleep(BLS_PAUSE_SECONDS)
    (folder / "bls_counties.json").write_text(json.dumps(replies))
    return parse_bls(replies)


# Income and population


def parse_bea(table: pd.DataFrame) -> pd.DataFrame:
    """Return county income and population from BEA's CAINC1 table.

    State totals are dropped, as are the areas BEA makes by joining small Virginia cities to a
    county, which have codes of its own.
    """
    known = set(county_codes())
    rows = table.assign(
        region=table["GeoFIPS"].str.strip(' "'),
        series=table["LineCode"].str.strip().map(BEA_LINES),
    ).dropna(subset=["series"])
    rows = rows[rows["region"].isin(known)]
    years = [column for column in table.columns if column[:4].isdigit()]
    long = rows.melt(["series", "region"], years, "period", "value")
    long["value"] = pd.to_numeric(long["value"].str.strip(), errors="coerce")
    long = long.dropna(subset="value")
    long["period"] = long["period"].map(bea.period_start)
    return validate_local(long.assign(level=areas.COUNTY), FREQUENCIES)


def read_bea(folder: Path) -> pd.DataFrame:
    path = download(bea.URL.format(archive="CAINC1"), folder / "CAINC1.zip")
    with zipfile.ZipFile(path) as archive:
        names = [name for name in archive.namelist() if name.startswith("CAINC1__ALL_AREAS")]
        if len(names) != 1:
            raise ValueError(f"expected one CAINC1__ALL_AREAS file, found {len(names)}")
        with archive.open(names[0]) as file:
            return parse_bea(pd.read_csv(file, dtype=str, encoding="latin-1"))


# SNAP households


def _plain(name: str) -> str:
    """Reduce a county or office name to letters, for comparing them."""
    name = re.sub(r"\b(SAINT|ST\.)\s", "ST ", name.upper())
    return re.sub(r"[^A-Z]", "", name)


def _county_name(code: str) -> str:
    name = areas.name_of(code).rsplit(", ", 1)[0]
    kinds = r" (County|Parish|Borough|Census Area|Municipality|Municipio|Planning Region|city)$"
    return _plain(re.sub(kinds, "", name))


def _named(county: str, office: str) -> bool:
    """Say whether an office is named after a county, allowing letters to be left out.

    The file writes San Bernardino as ``SAN BRNDINO``. The office's number has already pointed at
    the county, so a shortened name is enough to confirm it.
    """
    full = _county_name(county)
    if full in _plain(office):
        return True
    short = _plain(re.split(r" (?:CO|COUNTY)\b", office.upper())[0])
    letters = iter(full)
    return (
        short[:3] == full[:3]
        and len(short) >= SNAP_SHORTEST * len(full)
        and all(letter in letters for letter in short)
    )


def parse_snap_month(rows: Iterable[Sequence]) -> dict[str, float]:
    """Return households by county code from one January or July file.

    The file lists offices, not counties. An office's number starts with a county code, but some
    states report regions or the whole state under such numbers. So a county counts only if every
    office under its code is named after it, and a state only if its counties hold most of its
    households.
    """
    known = set(county_codes())
    households: dict[str, float] = {}
    state_of: dict[str, str] = {}
    doubtful: set[str] = set()
    totals: dict[str, float] = {}
    for row in rows:
        found = SNAP_ROW.match(str(row[0] or "").strip()) if row else None
        if not found or len(row) <= SNAP_HOUSEHOLDS:
            continue
        code, state, office = found.groups()
        count = row[SNAP_HOUSEHOLDS]
        if not isinstance(count, int | float) or count <= 0:
            continue
        totals[state] = totals.get(state, 0) + count
        if code in known and areas.state_of(code) == state and _named(code, office):
            households[code] = households.get(code, 0) + float(count)
            state_of[code] = state
        else:
            doubtful.add(code)
    households = {code: n for code, n in households.items() if code not in doubtful}
    held: dict[str, float] = {}
    for code, count in households.items():
        held[state_of[code]] = held.get(state_of[code], 0) + count
    return {
        code: count
        for code, count in households.items()
        if held[state_of[code]] >= SNAP_MOSTLY * totals[state_of[code]]
    }


def parse_snap(path: Path) -> pd.DataFrame:
    frames = []
    with zipfile.ZipFile(path) as archive:
        for name in archive.namelist():
            when = SNAP_FILE.fullmatch(Path(name).name)
            if not when or int(when[2]) < SNAP_FIRST_YEAR:
                continue
            rows = [r for sheet in snap.workbook_rows(name, archive.read(name)) for r in sheet]
            found = parse_snap_month(rows)
            if not found:
                raise ValueError(f"no counties found in {name}")
            month = pd.Timestamp(f"1 {when[1]} {when[2]}")
            frames.append(_rows("snap_households", found, month, list(found.values())))
    if not frames:
        raise ValueError("the county file holds no January or July workbooks")
    return validate_local(pd.concat(frames, ignore_index=True), FREQUENCIES)


def snap_zip_url(page: str) -> str:
    match = re.search(r'href="([^"]*snap-zip-fns388a[^"]*\.zip)"', page)
    if not match:
        raise ValueError("the SNAP data page no longer links to the county file")
    return urllib.parse.urljoin(snap.PAGE_URL, match[1])


def read_snap(folder: Path) -> pd.DataFrame:
    with urllib.request.urlopen(snap.PAGE_URL, timeout=TIMEOUT_SECONDS) as response:
        page = io.TextIOWrapper(response, encoding="utf-8", errors="replace").read()
    return parse_snap(download(snap_zip_url(page), folder / "snap_counties.zip"))


def read_poverty(folder: Path) -> pd.DataFrame:
    rows = saipe.counties(saipe.read(saipe.fetch(folder)))
    return validate_local(rows, FREQUENCIES)


SOURCES: dict[str, Callable[[Path], pd.DataFrame]] = {
    "County unemployment (BLS)": read_bls,
    "County income and population (BEA)": read_bea,
    "County SNAP households": read_snap,
    "County poverty (Census)": read_poverty,
}
