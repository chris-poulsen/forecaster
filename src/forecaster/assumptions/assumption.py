"""What an assumption is: an event, and a short list of questions with fixed answer types.

Each proposal is one TOML file in ``library``, with first answers drafted by AI. Research that a
person asks for is a file of the same name in ``research``, and a person can add answers in the app.
The latest answer to each question counts. Nothing here enters a forecast until a person approves it
(``decisions``).
"""

import hashlib
import tomllib
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time
from pathlib import Path

from forecaster.series.catalogue import CATALOGUE
from forecaster.states import STATES
from forecaster.targets import TARGETS

LIBRARY = Path(__file__).with_name("library")
RESEARCH = Path(__file__).with_name("research")
DRAFTED_BY = "Claude"
RESEARCHED_BY = "Claude, by research"
SURE = ("low", "medium", "high")
BASES = ("measured", "researched", "judgment")
"""Measured from our own figures, researched with sources, or somebody's judgment."""

NUMBER, PERCENT, MONTHS, DAY, TEXT = "number", "percent", "months", "day", "text"


@dataclass(frozen=True)
class Question:
    text: str
    kind: str
    helps: str
    """What the answer is used for."""


QUESTIONS = {
    "reach": Question(
        "How many does it reach?", NUMBER, "Counted the same way as the series it changes."
    ),
    "share": Question(
        "What share of them would be affected?", PERCENT, "Low, middle and high, in percent."
    ),
    "past_case": Question(
        "How far would the whole series move, going by past cases or official estimates?",
        PERCENT,
        "Used for the size when the first two questions have no answer.",
    ),
    "timing": Question(
        "How many months until the full effect?", MONTHS, "The effect builds evenly until then."
    ),
    "states": Question(
        "Were some states hit differently?", TEXT, "For reading only. It does not change the size."
    ),
    "wrong_if": Question(
        "What would show that this is wrong, and when should we look?",
        DAY,
        "The date is when a person should review it.",
    ),
}


@dataclass(frozen=True)
class Source:
    publisher: str
    url: str
    published: date
    passage: str
    """The words that support the answer."""


@dataclass(frozen=True)
class Answer:
    question: str
    text: str
    basis: str
    known_on: date
    """The first day the public could have known this. No earlier forecast may use it."""
    answered_by: str
    answered: datetime
    low: float | None = None
    mid: float | None = None
    high: float | None = None
    day: date | None = None
    sources: tuple[Source, ...] = ()

    def __post_init__(self) -> None:
        if self.question not in QUESTIONS:
            raise ValueError(f"unknown question {self.question!r}")
        if self.basis not in BASES:
            raise ValueError(f"unknown basis {self.basis!r}")
        if not self.text.strip() or not self.answered_by.strip():
            raise ValueError("an answer needs an explanation and a name")
        if self.answered.tzinfo is None:
            raise ValueError("an answer needs a time zone")
        if self.basis == "researched" and not self.sources:
            raise ValueError("a researched answer needs a source")
        if any(source.published > self.known_on for source in self.sources):
            raise ValueError("an answer cannot be known before its sources were published")
        kind = QUESTIONS[self.question].kind
        if kind == DAY and self.day is None:
            raise ValueError("this answer needs a date")
        if kind in (NUMBER, PERCENT, MONTHS):
            if self.mid is None:
                raise ValueError("this answer needs a middle figure")
            low, high = self.limits
            if not 0 <= low <= self.mid <= high:
                raise ValueError("figures must run from low to high, and not be negative")
            if kind == PERCENT and high > 100:
                raise ValueError("a share cannot be above 100%")
            if kind == MONTHS and self.mid < 1:
                raise ValueError("the full effect takes at least a month")

    @property
    def limits(self) -> tuple[float, float]:
        """The low and high, which are the middle when only that was given."""
        low = self.mid if self.low is None else self.low
        return low, self.mid if self.high is None else self.high


@dataclass(frozen=True)
class Finding:
    """A researched answer, with what a person needs to judge it."""

    answer: Answer
    sure: str
    disagree: str
    """Where the sources differ."""
    would_change: str
    """What new fact would change the answer."""

    def __post_init__(self) -> None:
        if self.sure not in SURE:
            raise ValueError(f"unknown {self.sure!r}: say low, medium or high")
        if self.answer.basis != "researched":
            raise ValueError("a finding must be researched")
        if any(not source.url.startswith("https://") for source in self.answer.sources):
            raise ValueError("a source needs an https link")


@dataclass(frozen=True)
class NotFound:
    """A question that research could not answer. It is never filled with a guess."""

    question: str
    looked: str
    """Where it looked, and what was missing."""

    def __post_init__(self) -> None:
        if self.question not in QUESTIONS or not self.looked.strip():
            raise ValueError("name the question and say where you looked")


@dataclass(frozen=True)
class Assumption:
    id: str
    title: str
    series: str
    direction: str
    """``lower`` or ``higher``: which way it moves the series."""
    summary: str
    reason: str
    against: str
    """The best case for this being wrong."""
    known_on: date
    starts: date
    """The first period with any effect. Only effects from here on are sized."""
    drafted: date
    leaves_out: tuple[str, ...]
    proposed: tuple[Answer, ...]
    states: tuple[str, ...] = ()
    """Where it applies. Empty means everywhere."""
    overlaps: tuple[str, ...] = ()
    """Scenarios about the same event, which must not be added on top of it."""
    # These stay out of ``version``, so research never ends an approval. It waits to be approved.
    findings: tuple[Finding, ...] = field(default=(), repr=False)
    not_found: tuple[NotFound, ...] = field(default=(), repr=False)
    reworded: tuple[str, str] | None = field(default=None, repr=False)
    """The version these words have, and the one they replace without changing what it says. Any
    later change no longer matches, so a person decides again."""

    def __post_init__(self) -> None:
        if self.series not in TARGETS:
            raise ValueError(f"{self.id}: {self.series!r} has no base forecast")
        if TARGETS[self.series].is_rate or CATALOGUE[self.series].area != "state":
            raise ValueError(f"{self.id}: only counts and amounts by state can be changed so far")
        if self.direction not in ("lower", "higher"):
            raise ValueError(f"{self.id}: unknown direction {self.direction!r}")
        if set(self.states) - set(STATES):
            raise ValueError(f"{self.id}: unknown states {set(self.states) - set(STATES)}")
        if not self.leaves_out:
            raise ValueError(f"{self.id}: say what it leaves out")

    @property
    def version(self) -> str:
        """Changes with anything a person read before deciding, so that they decide again."""
        found = hashlib.sha256(repr(self).encode()).hexdigest()[:12]
        new, old = self.reworded or ("", "")
        return old if found == new else found


def _answer(fields: dict, by: str, when: datetime) -> Answer:
    sources = tuple(Source(**source) for source in fields.pop("sources", []))
    return Answer(answered_by=by, answered=when, sources=sources, **fields)


def load_research(path: Path) -> tuple[tuple[Finding, ...], tuple[NotFound, ...]]:
    """Read what research found for one assumption, or nothing if there is no file."""
    if not path.exists():
        return (), ()
    raw = tomllib.loads(path.read_text(encoding="utf-8"))
    findings = tuple(
        Finding(
            sure=fields.pop("sure"),
            disagree=fields.pop("disagree"),
            would_change=fields.pop("would_change"),
            answer=_answer(fields, RESEARCHED_BY, raw["researched"]),
        )
        for fields in raw.get("answers", [])
    )
    return findings, tuple(NotFound(**fields) for fields in raw.get("not_found", []))


def load(path: Path, research: Path = RESEARCH) -> Assumption:
    raw = tomllib.loads(path.read_text(encoding="utf-8"))
    drafted = datetime.combine(raw["drafted"], time(), UTC)
    proposed = tuple(_answer(fields, DRAFTED_BY, drafted) for fields in raw.pop("answers"))
    findings, not_found = load_research(research / path.name)
    lists = {name: tuple(raw.pop(name, ())) for name in ("leaves_out", "states", "overlaps")}
    reworded = raw.pop("reworded", None)
    return Assumption(
        id=path.stem,
        proposed=proposed,
        findings=findings,
        not_found=not_found,
        reworded=tuple(reworded) if reworded else None,
        **lists,
        **raw,
    )


def load_all(folder: Path = LIBRARY) -> list[Assumption]:
    return [load(path) for path in sorted(folder.glob("*.toml"))]
