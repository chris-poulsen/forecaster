"""Load monthly SNAP households by state.

Source: U.S. Department of Agriculture, "SNAP Data Tables". One zip file holds a workbook
for each federal fiscal year from 1989, with a sheet per region. Within a sheet, a state's
name is followed by one row per month.

The result is monthly, with columns ``region``, ``month`` and ``value``, so it is not the
weekly outcome format used by ``run_backtest``. ``run_monthly_backtest`` uses it instead.
"""

import io
import re
import urllib.parse
import urllib.request
import zipfile
from collections.abc import Iterable, Sequence
from pathlib import Path

import openpyxl
import pandas as pd
import xlrd

from forecaster.download import TIMEOUT_SECONDS, download
from forecaster.states import STATES

PAGE_URL = "https://www.fna.usda.gov/pd/supplemental-nutrition-assistance-program-snap"

COLUMNS = ["region", "month", "value"]

CODES = {name.lower(): code for code, name in STATES.items()}

MONTH = re.compile(
    r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+(\d{4})(?:\s*/\d)?"
)

DISTORTED = {pd.Timestamp("2019-02-01")}
"""A government shutdown paid most February 2019 benefits in January, so its count of
households is a small fraction of the real one."""


def zip_url(page: str) -> str:
    """Find the history file on the data page. Its name changes with each release."""
    match = re.search(r'href="([^"]*snap-zip-fy69tocurrent[^"]*\.zip)"', page)
    if not match:
        raise ValueError("the SNAP data page no longer links to the history file")
    return urllib.parse.urljoin(PAGE_URL, match[1])


def parse_rows(rows: Iterable[Sequence]) -> list[tuple[str, pd.Timestamp, float]]:
    """Return (state code, month, households) from the rows of one regional sheet."""
    found = []
    state = None
    for row in rows:
        label = str(row[0] or "").strip() if row else ""
        month = MONTH.fullmatch(label)
        if month:
            households = row[1]
            when = pd.Timestamp(f"1 {month[1]} {month[2]}")
            usable = isinstance(households, int | float) and households > 0
            if state and usable and when not in DISTORTED:
                found.append((state, when, float(households)))
        elif label.lower() in CODES:
            state = CODES[label.lower()]
        elif label.lower() == "total":
            state = None
    return found


def workbook_rows(name: str, content: bytes) -> Iterable[list[Sequence]]:
    """Yield the rows of each regional sheet in an ``.xls`` or ``.xlsx`` workbook."""
    if name.lower().endswith(".xlsx"):
        book = openpyxl.load_workbook(io.BytesIO(content), data_only=True)
        for sheet in book:
            if "summary" not in sheet.title.lower():
                yield list(sheet.iter_rows(values_only=True))
    else:
        book = xlrd.open_workbook(file_contents=content)
        for sheet in book.sheets():
            if "summary" not in sheet.name.lower():
                yield [sheet.row_values(i) for i in range(sheet.nrows)]


def parse(rows: list[tuple[str, pd.Timestamp, float]]) -> pd.DataFrame:
    """Return the sorted table, or raise ValueError if a state has a month twice."""
    table = pd.DataFrame(rows, columns=COLUMNS)
    if table.duplicated(["region", "month"]).any():
        raise ValueError("SNAP data has more than one row for the same state and month")
    return table.sort_values(["region", "month"], ignore_index=True)


def fetch(path: Path) -> Path:
    """Download the history file to ``path``."""
    with urllib.request.urlopen(PAGE_URL, timeout=TIMEOUT_SECONDS) as response:
        page = response.read().decode("utf-8", errors="replace")
    return download(zip_url(page), path)


def load(path: Path) -> pd.DataFrame:
    """Read a downloaded history file and return the table."""
    rows = []
    with zipfile.ZipFile(path) as archive:
        for name in archive.namelist():
            if Path(name).name.upper().startswith("FY"):
                for sheet in workbook_rows(name, archive.read(name)):
                    rows.extend(parse_rows(sheet))
    return parse(rows)
