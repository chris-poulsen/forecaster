"""A proposed link from a kind of event to a series, with the reason written before any test."""

import tomllib
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from forecaster.series.catalogue import CATALOGUE

LIBRARY = Path(__file__).with_name("library")
HIGHER, LOWER = "higher", "lower"


@dataclass(frozen=True)
class Link:
    id: str
    title: str
    events: str
    """The kind of event, as ``cases.find`` names it."""
    series: str
    direction: str
    delay: tuple[int, int]
    """The first and last period after the one the event starts in where the effect should show."""
    makes_sense: bool
    """AI's verdict after arguing both sides."""
    reason: str
    against: str
    others: str
    """What else could explain a move at the same time."""
    drafted: date
    states: tuple[str, ...] = ()
    """Where the effect should show. Empty for the states each event hit, or the whole country."""
    seen: str = ""
    """What the writer already knew about the results, if anything."""

    def __post_init__(self) -> None:
        if self.series not in CATALOGUE:
            raise ValueError(f"{self.id}: unknown series {self.series!r}")
        if self.direction not in (HIGHER, LOWER):
            raise ValueError(f"{self.id}: direction must be higher or lower")
        if not 0 <= self.delay[0] <= self.delay[1]:
            raise ValueError(f"{self.id}: the delay must run from an earlier to a later period")
        if not all((self.reason, self.against, self.others)):
            raise ValueError(f"{self.id}: needs a reason, a case against and other explanations")

    @property
    def sign(self) -> int:
        return 1 if self.direction == HIGHER else -1


def load(path: Path) -> Link:
    fields = tomllib.loads(path.read_text(encoding="utf-8"))
    for name in ("delay", "states"):
        if name in fields:
            fields[name] = tuple(fields[name])
    return Link(id=path.stem, **fields)


def load_all(folder: Path = LIBRARY) -> list[Link]:
    return [load(path) for path in sorted(folder.glob("*.toml"))]
