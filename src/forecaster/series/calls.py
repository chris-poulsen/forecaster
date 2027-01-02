"""Daily counts of fire department calls in Seattle and San Francisco, and the weather there.

Only totals for each day are asked for. Single call records, which hold addresses, are never
downloaded. Terms are in ``docs/data-sources.md``. Nothing here is loaded weekly yet.
"""

import json
import urllib.parse
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from forecaster.download import download

WEATHER_URL = "https://noaa-ghcn-pds.s3.amazonaws.com/csv/by_station/{station}.csv"
FIRST_DAY = "2012-01-01"
LATE_DAYS = 2
"""The latest days are still being filled in."""


@dataclass(frozen=True)
class City:
    name: str
    url: str
    when: str
    """The column that holds the time of a call."""
    counted: str
    station: str
    """The weather station, by its NOAA GHCN code."""


CITIES = {
    "seattle": City(
        "Seattle",
        "https://data.seattle.gov/resource/kzjm-xkqj.json",
        "datetime",
        "count(*)",
        "USW00024233",
    ),
    "san_francisco": City(
        "San Francisco",
        "https://data.sf.gov/resource/nuek-vuh3.json",
        "call_date",
        # There is a row for each unit sent, so count calls rather than rows.
        "count(distinct call_number)",
        "USW00023272",
    ),
}


def calls_url(city: City) -> str:
    query = {
        "$select": f"date_trunc_ymd({city.when}) AS day, {city.counted} AS calls",
        "$where": f"{city.when} >= '{FIRST_DAY}'",
        "$group": "day",
        "$order": "day",
        "$limit": "50000",
    }
    return f"{city.url}?{urllib.parse.urlencode(query)}"


def parse_calls(rows: list[dict]) -> pd.Series:
    """Return calls by day, without the latest days, or raise ValueError for a gap."""
    found = pd.Series(
        {pd.Timestamp(row["day"]): float(row["calls"]) for row in rows if "day" in row}
    ).sort_index()
    found = found.iloc[:-LATE_DAYS]
    if found.empty:
        raise ValueError("there are no calls")
    missing = pd.date_range(found.index[0], found.index[-1]).difference(found.index)
    if len(missing) > 0.01 * len(found):
        raise ValueError(f"{len(missing)} days have no calls")
    return found.asfreq("D").ffill()


def parse_weather(table: pd.DataFrame) -> pd.DataFrame:
    """Return each day's highest and lowest temperature in Celsius, and rain in millimetres."""
    rows = table[table["ELEMENT"].isin(["TMAX", "TMIN", "PRCP"]) & table["Q_FLAG"].isna()]
    wide = rows.assign(day=pd.to_datetime(rows["DATE"].astype(str), format="%Y%m%d"))
    wide = wide.pivot_table(index="day", columns="ELEMENT", values="DATA_VALUE") / 10
    return wide.rename(columns={"TMAX": "high", "TMIN": "low", "PRCP": "rain"})


def fetch(key: str, folder: Path) -> tuple[pd.Series, pd.DataFrame]:
    """Download one city's daily calls and weather."""
    city = CITIES[key]
    calls = download(calls_url(city), folder / f"{key}_calls.json")
    weather = download(WEATHER_URL.format(station=city.station), folder / f"{key}_weather.csv")
    return (
        parse_calls(json.loads(calls.read_text())),
        parse_weather(pd.read_csv(weather, low_memory=False)),
    )
