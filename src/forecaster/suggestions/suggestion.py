"""What a suggestion holds, the checks it must pass and how its file is read.

The checks here are the ones code can make. Whether the terms were read correctly and the idea is
a good one is for the person who approves it.
"""

import hashlib
import tomllib
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

import pandas as pd

from forecaster.download import download
from forecaster.series.catalogue import CATALOGUE, SUGGESTIONS, Series
from forecaster.series.observations import validate
from forecaster.states import STATES
from forecaster.targets import TARGETS

FREQUENCIES = {"week": "W-SUN", "month": "M"}
"""The kinds of period a suggested file can be read by, and how pandas names them."""


@dataclass(frozen=True)
class File:
    url: str
    region: str
    """The column of two-letter state codes."""
    date: str
    """A column with any day in the period, such as the day it ended."""
    value: str
    """The one column of figures that is read."""


@dataclass(frozen=True)
class Suggestion:
    series: Series
    file: File
    drafted: date
    forecast: str
    """The forecast series it might help."""
    why: str
    helps: str
    license: str
    license_checked: date
    personal: str
    limits: tuple[str, ...]

    def __post_init__(self) -> None:
        name = self.series.id
        address = urlsplit(self.file.url)
        if address.scheme != "https" or not (address.hostname or "").endswith(".gov"):
            raise ValueError(f"{name}: only https files from government sites can be suggested")
        if address.username or address.password or address.query:
            raise ValueError(f"{name}: the file must be open to anyone, with no key or sign-in")
        if self.forecast not in TARGETS:
            raise ValueError(f"{name}: unknown forecast {self.forecast!r}")
        if self.series.frequency not in FREQUENCIES or self.series.area != "state":
            raise ValueError(f"{name}: only weekly or monthly figures by state can be read")
        if self.series.combine != "add":
            raise ValueError(f"{name}: only counts can be suggested")
        texts = (self.why, self.helps, self.license, self.personal, self.series.terms_url)
        if not all(text.strip() for text in texts) or not self.limits:
            raise ValueError(f"{name}: every check needs an answer, and at least one limit")

    @property
    def id(self) -> str:
        return self.series.id

    @property
    def version(self) -> str:
        """Changes when what would be loaded, or the right to load it, changes."""
        parts = (self.series, self.file, self.license)
        return hashlib.sha256(repr(parts).encode()).hexdigest()[:12]


def load(path: Path) -> Suggestion:
    raw = tomllib.loads(path.read_text(encoding="utf-8"))
    return Suggestion(
        series=CATALOGUE[raw.pop("series")["id"]],
        file=File(**raw.pop("file")),
        limits=tuple(raw.pop("limits")),
        **raw,
    )


def load_all(folder: Path = SUGGESTIONS) -> list[Suggestion]:
    return [load(path) for path in sorted(folder.glob("*.toml"))]


def hidden(approved_ids: Iterable[str]) -> frozenset[str]:
    """Return the suggested series that pages should not list, because nobody has approved them."""
    return frozenset(s.id for s in load_all()) - frozenset(approved_ids)


def parse(suggestion: Suggestion, path: Path) -> pd.DataFrame:
    """Read a downloaded file into observations.

    Only the three named columns are read. Two rows for one state and period raise ValueError, so
    a file with a row for each person or case cannot load. Rows with no figure, or zero, are left
    out, because these files use both for a report that did not arrive.
    """
    columns = suggestion.file
    table = pd.read_csv(path, usecols=[columns.region, columns.date, columns.value])
    days = pd.to_datetime(table[columns.date], format="%Y-%m-%d")
    figures = pd.to_numeric(table[columns.value])
    if (figures < 0).any():
        raise ValueError(f"{suggestion.id}: a figure is below zero")
    periods = days.dt.to_period(FREQUENCIES[suggestion.series.frequency]).dt.start_time
    observations = pd.DataFrame(
        {
            "series": suggestion.id,
            "region": table[columns.region],
            "period": periods,
            "value": figures.astype(float),
        }
    )
    known = observations["region"].isin(list(STATES))
    return validate(observations[known & (observations["value"] > 0)])


def fetch(suggestion: Suggestion, folder: Path) -> Path:
    """Download a suggestion's file. Only call this once it is approved."""
    return download(suggestion.file.url, folder / "suggested" / f"{suggestion.id}.csv")
