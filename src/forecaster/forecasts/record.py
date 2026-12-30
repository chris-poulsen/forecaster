"""Saved forecasts and their IDs.

Each saved forecast has a serial ID such as ``F-0042``. Under it is one base case, the likeliest
path, and any number of scenarios. An upside is higher than the base case and a downside is
lower, so ``F-0042 U1`` and ``F-0042 D2`` need no judgment about what is good or bad. A case is
described in words, and holds a value for each area and month.

Saved rows are never changed. New data or a new method makes a new forecast that names the one
it replaces. ``store`` keeps them.
"""

from dataclasses import dataclass
from datetime import date, datetime

KINDS = ("base", "without", "upside", "downside")
"""``without`` is the base case before approved assumptions, saved only when there are any."""
LETTERS = {"upside": "U", "downside": "D"}
VALUE_COLUMNS = ("region", "month", "low", "mid", "high")
"""``mid`` is the estimate. ``low`` and ``high`` are empty until a method can give a range."""


ANSWERS = ("plan", "not expected", "possible, not planned")
"""What a person can say about a suggested scenario. The last two are kept apart, because one is a
view of the future and the other a choice about what to prepare for."""


def forecast_id(number: int) -> str:
    return f"F-{number:04d}"


@dataclass(frozen=True)
class Forecast:
    ref: str
    """A hidden code that cases point to. It exists before the number does."""
    series: str
    forecast_type: str
    """What is forecast and how often, in words."""
    description: str
    """A sentence on why this version was saved."""
    as_of: date
    """The day the forecast was made. Nothing published later is in it."""
    data_to: date
    """The latest month of the series that was known."""
    data_read_at: datetime
    """When the data was read, to rebuild the forecast from the history tables."""
    method: str
    code_version: str
    run_by: str
    """The person who ran it, or the automatic job."""
    created: datetime
    replaces: int | None = None
    owner: str = "public"
    number: int | None = None
    """Given by the store when the forecast is saved. Numbers only go up, but may skip."""

    def __post_init__(self) -> None:
        if not self.description.strip() or not self.run_by.strip():
            raise ValueError("a forecast needs a description and who ran it")

    @property
    def id(self) -> str:
        if self.number is None:
            raise ValueError("this forecast has not been saved")
        return forecast_id(self.number)


@dataclass(frozen=True)
class Case:
    ref: str
    forecast_ref: str
    kind: str
    rank: int
    """0 for the base case, with and without assumptions. Upsides and downsides are each counted
    from 1."""
    title: str
    description: str
    made_by: str
    created: datetime

    def __post_init__(self) -> None:
        if self.kind not in KINDS:
            raise ValueError(f"unknown kind of case {self.kind!r}")
        if (self.kind in ("base", "without")) != (self.rank == 0) or self.rank < 0:
            raise ValueError("only the base case has rank 0, and it always does")
        if not self.title.strip() or not self.description.strip():
            raise ValueError("a case needs a title and a description")

    @property
    def label(self) -> str:
        names = {"base": "Base", "without": "Without assumptions"}
        return names.get(self.kind) or f"{LETTERS[self.kind]}{self.rank}"


@dataclass(frozen=True)
class Answer:
    """What a person said about a suggested scenario."""

    scenario: str
    version: str
    """The suggestion's version. An answer to an older one asks for a new review."""
    answer: str
    reviewer: str
    answered: datetime
    comment: str = ""
    starts: date | None = None
    strength: float | None = None
    forecast: int | None = None
    """The forecast it was first saved in, when it is planned for."""

    def __post_init__(self) -> None:
        if self.answer not in ANSWERS:
            raise ValueError(f"unknown answer {self.answer!r}")
        if not self.reviewer.strip():
            raise ValueError("an answer needs a name")
        if self.answer == "plan" and None in (self.starts, self.strength, self.forecast):
            raise ValueError("a scenario to plan for needs a start, a strength and a forecast")
