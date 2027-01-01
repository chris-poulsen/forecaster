"""What people decided about each assumption, the answers they added, and where both are kept.

Rows are only ever added. An approval holds the answers as they stood when it was given, so a later
answer changes nothing until somebody approves again. Approving means wanting it in the forecast,
not having checked it: each answer says what it rests on.
"""

import csv
import hashlib
import json
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass, fields, replace
from datetime import UTC, date, datetime
from pathlib import Path

from forecaster.assumptions.assumption import Answer, Assumption, Source, load_all
from forecaster.assumptions.effect import sized
from forecaster.assumptions.proposal import Proposal, Refused, as_assumption

APPROVE, RESEARCH, DECLINE, WITHDRAW = "approve", "research", "decline", "withdraw"
DECISIONS = (APPROVE, RESEARCH, DECLINE, WITHDRAW)


@dataclass(frozen=True)
class Decision:
    assumption: str
    version: str
    answers: str
    """The code of the exact answers that were on the page."""
    decision: str
    reviewer: str
    decided: datetime
    comment: str = ""

    def __post_init__(self) -> None:
        if self.decision not in DECISIONS:
            raise ValueError(f"unknown decision {self.decision!r}")
        if not self.reviewer.strip():
            raise ValueError("a decision needs a name")
        if self.decided.tzinfo is None:
            raise ValueError("a decision needs a time zone")


@dataclass(frozen=True)
class Added:
    """An answer added to an assumption after it was proposed."""

    assumption: str
    answer: Answer


@dataclass(frozen=True)
class Approved:
    """An assumption that belongs in the base forecast, with the answers approved."""

    assumption: Assumption
    answers: dict[str, Answer]
    decision: Decision


def current(
    assumption: Assumption, added: Iterable[Added], by: datetime | None = None
) -> dict[str, Answer]:
    """Return the latest answer to each question, or the latest as of ``by``."""
    found = {answer.question: answer for answer in assumption.proposed}
    ours = [finding.answer for finding in assumption.findings]
    ours += [row.answer for row in added if row.assumption == assumption.id]
    for answer in sorted(ours, key=lambda answer: answer.answered):
        if by is None or answer.answered <= by:
            found[answer.question] = answer
    return found


def answers_code(answers: dict[str, Answer]) -> str:
    text = repr(sorted(answers.items()))
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def latest(decisions: Iterable[Decision]) -> dict[str, Decision]:
    """Return the last decision about each assumption."""
    found: dict[str, Decision] = {}
    for decision in sorted(decisions, key=lambda decision: decision.decided):
        found[decision.assumption] = decision
    return found


def approval(
    assumption: Assumption, added: Iterable[Added], decisions: Iterable[Decision]
) -> Approved | None:
    """Return the approval that stands, or None.

    Asking for research does not end an approval. Declining or withdrawing does, and so does a
    change to the proposal itself.
    """
    ours = [d for d in decisions if d.assumption == assumption.id and d.decision != RESEARCH]
    last = latest(ours).get(assumption.id)
    if last is None or last.decision != APPROVE or last.version != assumption.version:
        return None
    answers = current(assumption, added, last.decided)
    if answers_code(answers) != last.answers:
        return None
    return Approved(assumption, answers, last)


def active(
    assumptions: Iterable[Assumption],
    added: Iterable[Added],
    decisions: Iterable[Decision],
    series: str,
    as_of: date,
) -> list[Approved]:
    """Return what belongs in a series' base forecast made on ``as_of``.

    It must be approved and sized, and rest only on what the public knew by that date.
    """
    added, decisions = list(added), list(decisions)
    found = []
    for assumption in assumptions:
        if assumption.series != series or assumption.known_on > as_of:
            continue
        approved = approval(assumption, added, decisions)
        if approved is None or not sized(approved.answers):
            continue
        if approved.decision.decided.date() > as_of:
            continue
        if all(answer.known_on <= as_of for answer in approved.answers.values()):
            found.append(approved)
    return found


def overlapped(approved: Iterable[Approved]) -> set[str]:
    """Return the scenarios already covered by assumptions in the base."""
    return {scenario for one in approved for scenario in one.assumption.overlaps}


def status(
    assumption: Assumption,
    added: Iterable[Added],
    decisions: Iterable[Decision],
    today: date,
) -> str:
    """Say where an assumption stands, in a few words."""
    added, decisions = list(added), list(decisions)
    answers = current(assumption, added)
    approved = approval(assumption, added, decisions)
    last = latest(decisions).get(assumption.id)
    if approved:
        if not sized(approved.answers):
            return "Approved, but needs a size"
        review = approved.answers.get("wrong_if")
        if review and review.day <= today:
            return "In the main forecast, review due"
        if answers_code(answers) != approved.decision.answers:
            return "In the main forecast, with new answers to approve"
        return "In the main forecast"
    if last and last.version != assumption.version:
        return "Changed since the last decision"
    if last and last.decision == DECLINE:
        return "Declined"
    if last and last.decision == WITHDRAW:
        return "Withdrawn"
    if last and last.decision == RESEARCH:
        return "Researching"
    return "Waiting for your answer" if sized(answers) else "Needs a size"


DECISION_COLUMNS = tuple(field.name for field in fields(Decision))
PROPOSAL_COLUMNS = tuple(field.name for field in fields(Proposal))
ANSWER_COLUMNS = ("assumption", *(field.name for field in fields(Answer)))
CREATE = (
    "CREATE TABLE IF NOT EXISTS {schema}.assumption_decisions "
    "(assumption STRING, version STRING, answers STRING, decision STRING, reviewer STRING, "
    "decided TIMESTAMP, comment STRING)",
    "CREATE TABLE IF NOT EXISTS {schema}.assumption_answers "
    "(assumption STRING, question STRING, text STRING, basis STRING, known_on DATE, "
    "answered_by STRING, answered TIMESTAMP, low DOUBLE, mid DOUBLE, high DOUBLE, day DATE, "
    "sources STRING)",
    "CREATE TABLE IF NOT EXISTS {schema}.assumption_proposals "
    "(series STRING, title STRING, direction STRING, low DOUBLE, mid DOUBLE, high DOUBLE, "
    "starts DATE, months DOUBLE, reason STRING, against STRING, review DATE, proposer STRING, "
    "proposed TIMESTAMP)",
)


def as_time(value: datetime | str) -> datetime:
    """Databricks stores times in UTC, but may leave the time zone out when it returns them."""
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def as_date(value: date | str) -> date:
    return date.fromisoformat(value) if isinstance(value, str) else value


def answer_row(added: Added) -> dict:
    sources = [
        {**asdict(source), "published": source.published.isoformat()}
        for source in added.answer.sources
    ]
    row = asdict(added.answer) | {"assumption": added.assumption, "sources": json.dumps(sources)}
    return {column: row[column] for column in ANSWER_COLUMNS}


def as_added(row: dict) -> Added:
    def given(name: str, kind: Callable):
        return None if row[name] in (None, "") else kind(row[name])

    sources = tuple(
        replace(Source(**source), published=date.fromisoformat(source["published"]))
        for source in json.loads(row["sources"] or "[]")
    )
    answer = Answer(
        question=row["question"],
        text=row["text"],
        basis=row["basis"],
        known_on=as_date(row["known_on"]),
        answered_by=row["answered_by"],
        answered=as_time(row["answered"]),
        low=given("low", float),
        mid=given("mid", float),
        high=given("high", float),
        day=given("day", as_date),
        sources=sources,
    )
    return Added(row["assumption"], answer)


def as_decision(row: dict) -> Decision:
    return Decision(**{**row, "decided": as_time(row["decided"]), "comment": row["comment"] or ""})


def as_proposal(row: dict) -> Proposal:
    numbers = {name: float(row[name]) for name in ("low", "mid", "high", "months")}
    days = {name: as_date(row[name]) for name in ("starts", "review")}
    return Proposal(**{**row, **numbers, **days, "proposed": as_time(row["proposed"])})


class FileStore:
    def __init__(self, folder: Path):
        self.folder = folder

    def _rows(self, name: str) -> list[dict]:
        path = self.folder / f"{name}.csv"
        if not path.exists():
            return []
        with path.open(newline="", encoding="utf-8") as file:
            return list(csv.DictReader(file))

    def _append(self, name: str, columns: tuple[str, ...], row: dict) -> None:
        path = self.folder / f"{name}.csv"
        new = not path.exists()
        self.folder.mkdir(parents=True, exist_ok=True)
        with path.open("a", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, columns)
            if new:
                writer.writeheader()
            writer.writerow(row)

    def decisions(self) -> list[Decision]:
        return [as_decision(row) for row in self._rows("assumption_decisions")]

    def answers(self) -> list[Added]:
        return [as_added(row) for row in self._rows("assumption_answers")]

    def decide(self, decision: Decision) -> None:
        self._append("assumption_decisions", DECISION_COLUMNS, asdict(decision))

    def add_answer(self, added: Added) -> None:
        self._append("assumption_answers", ANSWER_COLUMNS, answer_row(added))

    def proposals(self) -> list[Proposal]:
        return [as_proposal(row) for row in self._rows("assumption_proposals")]

    def propose(self, proposal: Proposal) -> None:
        self._append("assumption_proposals", PROPOSAL_COLUMNS, asdict(proposal))


class TableStore:
    """``connect`` opens a Databricks connection. The weekly load creates the tables."""

    def __init__(self, connect: Callable, schema: str):
        self.connect = connect
        self.schema = schema

    def _rows(self, name: str, columns: tuple[str, ...]) -> list[dict]:
        with self.connect() as connection, connection.cursor() as cursor:
            cursor.execute(f"SELECT {', '.join(columns)} FROM {self.schema}.{name}")
            return [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]

    def _insert(self, name: str, columns: tuple[str, ...], row: dict) -> None:
        places = ", ".join(f":{column}" for column in columns)
        with self.connect() as connection, connection.cursor() as cursor:
            cursor.execute(
                f"INSERT INTO {self.schema}.{name} ({', '.join(columns)}) VALUES ({places})", row
            )

    def decisions(self) -> list[Decision]:
        return [as_decision(r) for r in self._rows("assumption_decisions", DECISION_COLUMNS)]

    def answers(self) -> list[Added]:
        return [as_added(row) for row in self._rows("assumption_answers", ANSWER_COLUMNS)]

    def decide(self, decision: Decision) -> None:
        self._insert("assumption_decisions", DECISION_COLUMNS, asdict(decision))

    def add_answer(self, added: Added) -> None:
        self._insert("assumption_answers", ANSWER_COLUMNS, answer_row(added))

    def proposals(self) -> list[Proposal]:
        try:
            rows = self._rows("assumption_proposals", PROPOSAL_COLUMNS)
        except Exception as error:
            # Until the next weekly load creates the table, there are none. Any other failure is
            # raised, because a missing proposal would drop out of the base forecast.
            if "TABLE_OR_VIEW_NOT_FOUND" in str(error):
                return []
            raise
        return [as_proposal(row) for row in rows]

    def propose(self, proposal: Proposal) -> None:
        self._insert("assumption_proposals", PROPOSAL_COLUMNS, asdict(proposal))


MOST_WAITING = 20
"""Proposals that may wait for a decision at once, because anyone can send one."""


def listed(store) -> list[Assumption]:
    """Return every assumption: those in the library, then those that people proposed."""
    found = {}
    for proposal in store.proposals():
        found.setdefault(proposal.id, as_assumption(proposal))
    return [*load_all(), *found.values()]


def propose(store, proposal: Proposal) -> Assumption:
    """Save a proposal and return it as an assumption. Raises Refused with a reason to show."""
    decided = latest(store.decisions())
    known = {item.id for item in store.proposals()}
    if proposal.id in known:
        raise Refused("This change is already on the shared list.")
    if len(known - set(decided)) >= MOST_WAITING:
        raise Refused("Too many changes are waiting for a decision. Try again later.")
    store.propose(proposal)
    return as_assumption(proposal)
