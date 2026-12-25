"""Load monthly unemployment and employment by state, and consumer prices by census region.

Source: U.S. Bureau of Labor Statistics, Local Area Unemployment Statistics and Consumer Price
Index, through the BLS Public Data API. BLS.gov cannot vouch for the data or analyses derived
from these data after the data have been retrieved from BLS.gov.

The API needs a free registration key in the environment variable BLS_API_KEY. Without one,
the daily limit is shared with everyone on the same network address, so it is often used up.

The figures are not seasonally adjusted. Adjusted ones are recalculated using later months,
which would let a backtest see the future.
"""

import json
import os
import urllib.request
from datetime import date
from pathlib import Path

import pandas as pd

from forecaster.download import TIMEOUT_SECONDS
from forecaster.series.observations import validate

URL = "https://api.bls.gov/publicAPI/v2/timeseries/data/"
KEY_NAME = "BLS_API_KEY"

FIRST_YEAR = 1976
SERIES_PER_REQUEST = 50
YEARS_PER_REQUEST = 20

MEASURES = {"03": "unemployment_rate", "05": "employment"}

PRICES = {"SAF11": "food_prices", "SEHA": "rent_prices", "SA0E": "energy_prices"}
PRICE_AREAS = {"northeast": "0100", "midwest": "0200", "south": "0300", "west": "0400"}

STATE_NUMBERS = dict(
    zip(
        "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH "
        "NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY PR".split(),
        "01 02 04 05 06 08 09 10 11 12 13 15 16 17 18 19 20 21 22 23 24 25 26 27 28 29 30 31 32 33 "
        "34 35 36 37 38 39 40 41 42 44 45 46 47 48 49 50 51 53 54 55 56 72".split(),
        strict=True,
    )
)

SERIES = {
    f"LAUST{number}{'0' * 11}{measure}": (name, state)
    for measure, name in MEASURES.items()
    for state, number in STATE_NUMBERS.items()
} | {
    f"CUUR{area}{item}": (name, region)
    for item, name in PRICES.items()
    for region, area in PRICE_AREAS.items()
}
"""BLS series id to our series and area."""


class MissingKey(RuntimeError):
    """No API key is set, so the source cannot be loaded."""


def requests(last_year: int) -> list[dict]:
    """Return the body of each request needed for every series and year."""
    ids = list(SERIES)
    return [
        {
            "seriesid": ids[i : i + SERIES_PER_REQUEST],
            "startyear": str(start),
            "endyear": str(min(start + YEARS_PER_REQUEST - 1, last_year)),
        }
        for start in range(FIRST_YEAR, last_year + 1, YEARS_PER_REQUEST)
        for i in range(0, len(ids), SERIES_PER_REQUEST)
    ]


def fetch(path: Path) -> Path:
    """Download every series and save the replies to ``path``."""
    key = os.environ.get(KEY_NAME, "").strip()
    if not key:
        raise MissingKey(f"{KEY_NAME} is not set")
    replies = []
    for body in requests(date.today().year):
        request = urllib.request.Request(
            URL,
            json.dumps({**body, "registrationkey": key}).encode(),
            {"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            reply = json.load(response)
        if reply.get("status") != "REQUEST_SUCCEEDED":
            # BLS repeats the key in some messages, and the load's log is public.
            reason = " ".join(map(str, reply.get("message", []))).replace(key, "[key]")
            raise OSError(f"BLS refused the request: {reason}")
        replies.append(reply)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(replies))
    return path


def parse(replies: list[dict]) -> pd.DataFrame:
    """Return the observations. Months that BLS marks as unavailable ("-") are left out."""
    rows = []
    for reply in replies:
        results = reply["Results"]
        # The documentation shows a list here.
        for group in results if isinstance(results, list) else [results]:
            for series in group["series"]:
                name, area = SERIES[series["seriesID"]]
                for item in series["data"]:
                    if item["period"] == "M13" or item["value"].strip() == "-":
                        continue
                    month = pd.Timestamp(int(item["year"]), int(item["period"][1:]), 1)
                    rows.append((name, area, month, float(item["value"].replace(",", ""))))
    table = validate(pd.DataFrame(rows, columns=["series", "region", "period", "value"]))
    absent = set(SERIES.values()) - set(zip(table["series"], table["region"], strict=True))
    if absent:
        raise ValueError(f"BLS returned nothing for {len(absent)} series: {sorted(absent)[:5]}")
    return table


def load(path: Path) -> pd.DataFrame:
    """Read the saved replies and return the observations."""
    return parse(json.loads(path.read_text()))
