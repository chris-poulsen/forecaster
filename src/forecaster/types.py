"""Data formats shared by every part of the package."""

from dataclasses import dataclass
from datetime import date, datetime


@dataclass(frozen=True)
class Event:
    """Something that happened, or might happen, in one region."""

    id: str
    category: str
    region: str
    start: date
    severity: float
    """How large the event is within its category, from 0 (minor) to 1 (extreme)."""

    def __post_init__(self) -> None:
        if not 0 <= self.severity <= 1:
            raise ValueError(f"severity must be between 0 and 1, got {self.severity}")


@dataclass(frozen=True)
class MarketQuote:
    """The probability a prediction market gave to a question at one moment."""

    source: str
    market_id: str
    question: str
    probability: float
    as_of: datetime

    def __post_init__(self) -> None:
        if not 0 <= self.probability <= 1:
            raise ValueError(f"probability must be between 0 and 1, got {self.probability}")
        if self.as_of.tzinfo is None:
            raise ValueError("as_of must include a time zone")


@dataclass(frozen=True)
class Impact:
    """Change in demand if an event happens, as a fraction of expected demand.

    A value of 0.08 means demand is 8% above what was expected without the event.
    ``low`` and ``high`` are the 10th and 90th percentiles of the similar past events.
    """

    low: float
    mean: float
    high: float
    similar_event_ids: tuple[str, ...]
