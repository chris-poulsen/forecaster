"""Load whether each state waived the SNAP work time limit, by quarter.

Source: U.S. Department of Agriculture, quarterly "ABAWD Waiver Status" reports, one PDF per
fiscal quarter. Adults without dependents can lose SNAP after three months unless they work.
A waiver lifts that limit across a state or in part of it.

The value is 1 for a waiver covering the whole state, 0.5 for part of it and 0 for none. It
says nothing about how large that part is.
"""

import re
import urllib.error
from datetime import date
from pathlib import Path

import pandas as pd
from pypdf import PdfReader

from forecaster.download import download
from forecaster.series.observations import validate
from forecaster.states import STATES

BASE_URL = "https://fna-bwbufwdzbabpezgc.z01.azurefd.us/sites/default/files/"

REPORTS = {
    (2019, 2): "media/file/FY19-Quarter2-ABAWD-Waiver-Status.pdf",
    (2020, 1): "media/file/FY20-Quarter%201-ABAWD-Waiver-Status.pdf",
    (2020, 2): "media/file/FY20-Quarter%202-ABAWD-Waiver-Status.pdf",
    (2020, 3): "media/file/FY20-Quarter%203-ABAWD-Waiver-Status.pdf",
    (2021, 1): "media/file/FY21-Quarter%201-ABAWD-Waiver-Status%20.pdf",
    (2021, 2): "media/file/FY21-Quarter%202-ABAWD-Waiver-Status.pdf",
    (2021, 3): "media/file/FY21-Quarter%203-ABAWD-Waiver-Status.pdf",
    (2021, 4): "media/file/FY21-Quarter%204-ABAWD-Waiver-Status.pdf",
    (2022, 1): "resource-files/FY22-Quarter%201-ABAWD-Waiver-Status.pdf",
    (2022, 2): "resource-files/FY22-Quarter%202-ABAWD-Waiver-Status.pdf",
    (2022, 4): "resource-files/FY22-Quarter%204-ABAWD-Waiver-Status.pdf",
    (2023, 1): "resource-files/FY23-Quarter%201-ABAWD-Waiver-Status.pdf",
    (2023, 2): "resource-files/fy23-quarter2-abawd-waiver-status.pdf",
    (2023, 3): "resource-files/fy23-q3-abawd-waiver-status.pdf",
    (2023, 4): "resource-files/fy23-q4-abawd-waiverstatus-071423.pdf",
    (2024, 1): "media/file/FY24-Quarter-1-ABAWD-Waiver-Status-Correction.pdf",
    (2024, 2): "resource-files/FY24-Quarter-2-ABAWD-Waiver-Status.pdf",
    (2024, 3): "resource-files/FY24-Quarter-3-ABAWD-Waiver-Status.pdf",
    (2024, 4): "resource-files/FY24-Quarter-4-ABAWD-Waiver-Status.pdf",
    (2025, 1): "resource-files/FY25-Quarter-1-ABAWD-Waiver-Status.pdf",
    (2025, 2): "resource-files/FY25-Quarter-2-ABAWD-Waiver-Status-Revised.pdf",
    (2025, 4): "resource-files/FY25-Quarter-4-ABAWD-Waiver-Status.pdf",
    (2026, 1): "resource-files/FY26-Quarter-1-ABAWD-Waiver-Status.pdf",
    (2026, 2): "resource-files/FY26-Quarter-2-ABAWD-Waiver-Status.pdf",
    (2026, 3): "resource-files/FY26-Quarter-3-ABAWD-Waiver-Status.pdf",
    (2026, 4): "resource-files/FY26-Quarter-4-ABAWD-Waiver-Status.pdf",
    (2027, 1): "resource-files/FY27-Quarter-1-ABAWD-Waiver-Status.pdf",
}
"""Known reports by fiscal year and quarter. File names vary, so each is listed. Quarters
that could not be found are left out."""

USUAL_NAME = "resource-files/FY{year:02}-Quarter-{quarter}-ABAWD-Waiver-Status.pdf"
"""Recent reports follow this, so it is tried for quarters after the last one listed."""

LEVELS = (1.0, 0.5, 0.0)
"""The value for each section, in the order that the reports list them."""

AREAS = {name: code for code, name in STATES.items() if code != "PR"}
"""Puerto Rico is not in SNAP, so no report lists it."""

MOST_UNCLEAR = 2
"""States a report may leave out or list twice, whose values are then missing. The reports for
October 2022 and January 2023 leave out Montana, and the second lists Alaska in two sections."""

HEADING = re.compile(r"waivers ?— ?\((\d+)\)")
QUARTER = re.compile(r"Fiscal\s*Year (\d{4}) ?– ?(\d)")
END = "Waivers are generally"


def fiscal_quarter(day: date) -> tuple[int, int]:
    """Return the federal fiscal year, which starts in October, and quarter of ``day``."""
    month = (day.month - 10) % 12
    return day.year + (day.month >= 10), month // 3 + 1


def quarter_start(year: int, quarter: int) -> pd.Timestamp:
    """Return the first day of a fiscal quarter."""
    return pd.Timestamp(year - 1, 10, 1) + pd.DateOffset(months=3 * (quarter - 1))


def following(year: int, quarter: int) -> tuple[int, int]:
    return (year + 1, 1) if quarter == 4 else (year, quarter + 1)


def fetch(folder: Path, today: date | None = None) -> Path:
    """Download every report to ``folder``.

    Raises LookupError if the previous quarter's report cannot be found, because the
    file has probably been published under an unexpected name.
    """
    current = fiscal_quarter(today or date.today())
    for (year, quarter), name in REPORTS.items():
        download(BASE_URL + name, folder / f"{year}-{quarter}.pdf")

    upcoming = following(*max(REPORTS))
    while upcoming <= current:
        year, quarter = upcoming
        name = USUAL_NAME.format(year=year % 100, quarter=quarter)
        try:
            download(BASE_URL + name, folder / f"{year}-{quarter}.pdf")
        except urllib.error.HTTPError as error:
            if error.code != 404:
                raise
            if upcoming != current:
                raise LookupError(
                    f"no waiver report found for fiscal {year} quarter {quarter}; "
                    "add its file name to REPORTS"
                ) from error
        upcoming = following(*upcoming)
    return folder


def parse(text: str) -> pd.DataFrame:
    """Return one row per state from the text of a report.

    Raises ValueError if the states found do not match the counts printed in the report.
    """
    text = " ".join(text.split())
    when = QUARTER.search(text)
    headings = list(HEADING.finditer(text))
    end = text.find(END)
    if when is None or len(headings) != len(LEVELS) or end < 0:
        raise ValueError("the waiver report's layout has changed")
    period = quarter_start(int(when[1]), int(when[2]))

    # Longest first, so that West Virginia is not also read as Virginia.
    names = "|".join(re.escape(name) for name in sorted(AREAS, key=len, reverse=True))
    ends = [*(heading.start() for heading in headings[1:]), end]
    rows = []
    for level, heading, stop in zip(LEVELS, headings, ends, strict=True):
        found = set(re.findall(rf"\b(?:{names})\b", text[heading.end() : stop]))
        if len(found) != int(heading[1]):
            raise ValueError(
                f"the {period:%Y-%m} report counts {heading[1]} states at {level}, "
                f"but {len(found)} were read"
            )
        rows += [("snap_time_limit_waiver", AREAS[name], period, level) for name in found]
    table = pd.DataFrame(rows, columns=["series", "region", "period", "value"])
    table = table[~table.duplicated("region", keep=False)]
    unclear = len(AREAS) - len(table)
    if unclear > MOST_UNCLEAR:
        raise ValueError(f"the {period:%Y-%m} report is unclear about {unclear} states")
    return validate(table)


def load(folder: Path) -> pd.DataFrame:
    """Read the downloaded reports and return the observations."""
    tables = []
    for path in sorted(folder.glob("*.pdf")):
        table = parse(" ".join(page.extract_text() for page in PdfReader(path).pages))
        year, quarter = map(int, path.stem.split("-"))
        if table["period"].iloc[0] != quarter_start(year, quarter):
            raise ValueError(f"{path.name} holds the report for another quarter")
        tables.append(table)
    if not tables:
        raise ValueError(f"no waiver reports in {folder}")
    return validate(pd.concat(tables, ignore_index=True))
