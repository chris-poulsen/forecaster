"""Load weekly initial unemployment claims by state as an outcome table.

Source: U.S. Department of Labor, report ETA 539. The file uses coded column names:
``st`` is the state, ``rptdate`` the Saturday that ends the week, and ``c3`` the number
of initial claims.
"""

from pathlib import Path

import pandas as pd

from forecaster.download import download
from forecaster.outcomes.weekly import validate

URL = "https://oui.doleta.gov/unemploy/csv/ar539.csv"

COLUMNS = ["st", "rptdate", "c3"]

LAG_DAYS = 10
"""Days from the end of a Monday-to-Sunday week until its claims are published.

Pass this as ``lag_days``. It is a cautious reading of one observation: on 24 December
2026 the newest week in the file ended on Saturday 12 December.
"""


def parse(report: pd.DataFrame) -> pd.DataFrame:
    """Return ``region``, ``week`` and ``value``, where ``value`` is initial claims.

    Each source week runs Sunday to Saturday and is labelled with the Monday inside it.
    Weeks with no claims reported (zero or empty) are left out.
    """
    missing = set(COLUMNS) - set(report.columns)
    if missing:
        raise ValueError(f"claims report is missing columns: {sorted(missing)}")
    ends = pd.to_datetime(report["rptdate"], format="%Y-%m-%d")
    if not (ends.dt.day_of_week == 5).all():
        raise ValueError("every report week must end on a Saturday")
    outcomes = pd.DataFrame(
        {
            "region": report["st"],
            "week": ends - pd.Timedelta(days=5),
            "value": pd.to_numeric(report["c3"]),
        }
    )
    return validate(outcomes[outcomes["value"] > 0])


def fetch(path: Path) -> Path:
    """Download the full report to ``path``."""
    return download(URL, path)


def load(path: Path) -> pd.DataFrame:
    """Read a downloaded file and return the outcome table."""
    return parse(pd.read_csv(path, usecols=COLUMNS))
