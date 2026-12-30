"""A proposed link from one series to another, with the reason written before any test."""

import tomllib
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from forecaster.targets import TARGETS

LIBRARY = Path(__file__).with_name("library.toml")
WITH, AGAINST = "with", "against"


@dataclass(frozen=True)
class Link:
    driver: str
    follower: str
    direction: str
    """``with`` if both move the same way, or ``against``."""
    delay: int
    """Periods of the follower before a change in the driver shows in it."""
    makes_sense: bool
    """AI's verdict after arguing both sides."""
    reason: str
    against: str
    seen: str = ""
    """What the writer already knew about the result, if anything."""

    def __post_init__(self) -> None:
        if self.driver not in TARGETS or self.follower not in TARGETS:
            raise ValueError(f"{self.id}: both series need a forecast")
        if self.driver == self.follower:
            raise ValueError(f"{self.id}: a series cannot drive itself")
        if self.direction not in (WITH, AGAINST) or self.delay < 0:
            raise ValueError(f"{self.id}: needs a direction, and a delay of 0 or more")

    @property
    def id(self) -> str:
        return f"{self.driver}--{self.follower}"

    @property
    def title(self) -> str:
        return f"{TARGETS[self.driver].name} → {TARGETS[self.follower].name}"

    @property
    def sign(self) -> int:
        return 1 if self.direction == WITH else -1


@cache
def _read(path: Path) -> dict:
    return tomllib.loads(path.read_text(encoding="utf-8"))


def overlaps(path: Path = LIBRARY) -> dict[tuple[str, str], str]:
    """Return the pairs that must not be linked, with why."""
    return {(pair["driver"], pair["follower"]): pair["why"] for pair in _read(path)["overlaps"]}


def load_all(path: Path = LIBRARY) -> list[Link]:
    """Return every link. Raises ValueError for an overlap or a loop."""
    links = [Link(**fields) for fields in _read(path)["links"]]
    banned = overlaps(path)
    for link in links:
        if (link.driver, link.follower) in banned or (link.follower, link.driver) in banned:
            raise ValueError(f"{link.id}: one series contains the other")
    left = {(link.driver, link.follower) for link in links}
    if len(left) != len(links):
        raise ValueError("a link is listed twice")
    while left:
        followers = {follower for _, follower in left}
        free = {pair for pair in left if pair[0] not in followers}
        if not free:
            raise ValueError(f"these links form a loop: {sorted(left)}")
        left -= free
    return links
