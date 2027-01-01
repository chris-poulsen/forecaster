"""An assumption that a person proposed in the app, for others to approve or decline.

Only what is in ``Proposal`` is shared. It becomes an ordinary assumption, so it has the same
questions, approval and effect as one from the library, and its size is marked as judgment.
"""

import hashlib
import re
from dataclasses import dataclass
from datetime import UTC, date, datetime, time

from forecaster.assumptions.assumption import Answer, Assumption
from forecaster.series.catalogue import CATALOGUE
from forecaster.targets import TARGETS

PREFIX = "person-"
LONGEST = {"title": 80, "reason": 500, "against": 500, "proposer": 60}
NAMES = {
    "title": "the name of the change",
    "reason": "why it would happen",
    "against": "why it could be wrong",
    "proposer": "your name",
}
MARKUP = re.compile(r"[<>\[\]`*_#|\\$~]|://|www\.", re.IGNORECASE)
"""Anything a page could draw as a link, an image or formatting. Everyone sees these words."""


class Refused(ValueError):
    """A reason, in plain words, that is safe to show."""


def can_propose(series: str) -> bool:
    """Whether a series takes assumptions. Only counts and amounts by state do so far."""
    return not TARGETS[series].is_rate and CATALOGUE[series].area == "state"


@dataclass(frozen=True)
class Proposal:
    series: str
    title: str
    direction: str
    low: float
    """The smallest, likeliest and largest full effect, in percent of the whole series."""
    mid: float
    high: float
    starts: date
    months: float
    reason: str
    against: str
    review: date
    proposer: str
    proposed: datetime

    def __post_init__(self) -> None:
        for name, longest in LONGEST.items():
            text = " ".join(getattr(self, name).split())
            object.__setattr__(self, name, text)
            if not text:
                raise Refused(f"Fill in {NAMES[name]}.")
            if len(text) > longest:
                raise Refused(f"Shorten {NAMES[name]} to {longest} characters.")
            if MARKUP.search(text):
                raise Refused(f"Use plain words for {NAMES[name]}, without links or symbols.")
        if self.series not in TARGETS or not can_propose(self.series):
            raise Refused("This series cannot take shared changes yet.")
        if self.direction not in ("lower", "higher"):
            raise Refused("A change is either lower or higher.")
        if not 0 <= self.low <= self.mid <= self.high <= 100 or not self.mid:
            raise Refused("The sizes must run from low to high, above 0 and up to 100%.")
        if not 1 <= self.months <= 120:
            raise Refused("The full effect takes 1 to 120 months.")
        if self.proposed.tzinfo is None:
            raise ValueError("a proposal needs a time zone")
        if self.review <= self.proposed.astimezone(UTC).date():
            raise Refused("Choose a review date in the future.")

    @property
    def id(self) -> str:
        """The same change has the same ID whoever sends it, so it is listed only once."""
        what = (self.series, self.title.lower(), self.direction, self.starts.isoformat())
        return PREFIX + hashlib.sha256(repr(what).encode()).hexdigest()[:10]


def as_assumption(proposal: Proposal) -> Assumption:
    day = proposal.proposed.astimezone(UTC).date()
    given = {
        "basis": "judgment",
        "known_on": day,
        "answered_by": proposal.proposer,
        "answered": datetime.combine(day, time(), UTC),
    }
    low, mid, high = (float(size) for size in (proposal.low, proposal.mid, proposal.high))
    size = Answer("past_case", "The proposer's own guess.", low=low, mid=mid, high=high, **given)
    timing = Answer("timing", "The proposer's own guess.", mid=float(proposal.months), **given)
    return Assumption(
        id=proposal.id,
        title=proposal.title,
        series=proposal.series,
        direction=proposal.direction,
        summary=f"Proposed by {proposal.proposer} on {day:%-d %B %Y}. Nobody has checked its size.",
        reason=proposal.reason,
        against=proposal.against,
        known_on=day,
        starts=proposal.starts,
        drafted=day,
        leaves_out=("Any source or past case for its size, unless someone adds one below.",),
        proposed=(size, timing, Answer("wrong_if", proposal.against, day=proposal.review, **given)),
    )
