"""National changes to SNAP rules, from a short list kept by hand in ``snap_policy.csv``.

Each entry needs an official source. ``announced`` is the first day the change could have
been known. When that date is not confirmed, use the day the change started, which is later.
"""

import csv
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from forecaster.series.catalogue import CATEGORIES

LIST = Path(__file__).with_name("snap_policy.csv")


@dataclass(frozen=True)
class PolicyChange:
    id: str
    announced: date
    starts: date
    category: str
    change: str
    source: str
    replaces: str = ""
    """The id of an earlier change that this one cancelled or moved before it started."""

    def __post_init__(self) -> None:
        if self.category not in CATEGORIES:
            raise ValueError(f"{self.id}: unknown category {self.category!r}")
        if self.announced > self.starts:
            raise ValueError(f"{self.id}: announced after it started")
        if not self.source.startswith("https://"):
            raise ValueError(f"{self.id}: needs a link to its source")


def load(path: Path = LIST, as_of: date | None = None) -> list[PolicyChange]:
    """Return the changes in order of their start, or only those announced by ``as_of``."""
    with path.open(newline="", encoding="utf-8") as file:
        changes = [
            PolicyChange(
                **{
                    **row,
                    "announced": date.fromisoformat(row["announced"]),
                    "starts": date.fromisoformat(row["starts"]),
                }
            )
            for row in csv.DictReader(file)
        ]
    if len({change.id for change in changes}) != len(changes):
        raise ValueError(f"{path.name} has a repeated id")
    if not {change.replaces for change in changes if change.replaces} <= {c.id for c in changes}:
        raise ValueError(f"{path.name} replaces an id that is not listed")
    known = [change for change in changes if as_of is None or change.announced <= as_of]
    return sorted(known, key=lambda change: (change.starts, change.id))
