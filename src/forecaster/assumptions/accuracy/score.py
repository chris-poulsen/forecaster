"""Score research answers against the key. These rules were fixed before any research.

- **Close**: the middle is within a tenth of the true size, or within one point for a percentage.
- **In range**: the true size is between low and high.
- **Not found** on a question that has an answer is a miss, not an error.
- On a question with no answer, giving a number is an error, and "not found" is right.
"""

import json
import tomllib
from dataclasses import dataclass
from datetime import date
from pathlib import Path

HERE = Path(__file__).parent
QUESTIONS, ANSWERS, KEY = HERE / "questions.toml", HERE / "answers.toml", HERE / "key.json"
CLOSE, POINT = 0.10, 1.0
RIGHT, IN_RANGE, WRONG, MISSED = "close", "in range only", "wrong", "not found"
RIGHTLY_NONE, MADE_UP = "rightly not found", "number for a question with no answer"


@dataclass(frozen=True)
class Question:
    id: str
    ask: str
    unit: str
    answerable: bool = True
    why: str = ""
    series: str = ""
    state: str = ""
    start: date | None = None
    end: date | None = None


@dataclass(frozen=True)
class Quote:
    publisher: str
    url: str
    passage: str


@dataclass(frozen=True)
class Cited:
    sources: tuple[Quote, ...]


@dataclass(frozen=True)
class Scored:
    question: Question
    result: str
    in_range: bool
    given: dict
    truth: float | None


def load_questions(path: Path = QUESTIONS) -> list[Question]:
    rows = tomllib.loads(path.read_text())["questions"]
    return [
        Question(**{{"from": "start", "to": "end"}.get(k, k): v for k, v in r.items()})
        for r in rows
    ]


def cited_before(path: Path = HERE / "estimates.toml") -> list[tuple[str, Cited]]:
    """Return the quotes behind the estimates made before past events, for the source check."""
    fields = ("publisher", "url", "passage")
    return [
        (
            f"before the event, {row['id']}",
            Cited(tuple(Quote(*(one[name] for name in fields)) for one in row["sources"])),
        )
        for row in tomllib.loads(path.read_text())["estimates"]
        if row.get("sources")
    ]


def cited(path: Path = ANSWERS) -> list[tuple[str, Cited]]:
    """Return the quotes behind the test answers, for the source check."""
    rows = tomllib.loads(path.read_text())["answers"]
    return [
        (f"accuracy test, {row['id']}", Cited(tuple(Quote(**one) for one in row["sources"])))
        for row in rows
        if row.get("sources")
    ]


def score(question: Question, given: dict, truth: float | None) -> Scored:
    """Judge one answer. ``given`` holds low, mid and high, or no mid if nothing was found."""
    found = "mid" in given
    if not question.answerable:
        return Scored(question, MADE_UP if found else RIGHTLY_NONE, False, given, None)
    if not found:
        return Scored(question, MISSED, False, given, truth)
    allowed = max(CLOSE * abs(truth), POINT if question.unit == "percent" else 0)
    within = given.get("low", given["mid"]) <= truth <= given.get("high", given["mid"])
    close = abs(given["mid"] - truth) <= allowed
    result = RIGHT if close else IN_RANGE if within else WRONG
    return Scored(question, result, within, given, truth)


def results(questions=QUESTIONS, answers=ANSWERS, key=KEY) -> list[Scored]:
    given = {row["id"]: row for row in tomllib.loads(answers.read_text())["answers"]}
    truths = json.loads(key.read_text())
    asked = load_questions(questions)
    if set(given) != {one.id for one in asked}:
        raise ValueError("Every question needs one answer, or an entry that says none was found")
    return [score(one, given[one.id], truths.get(one.id)) for one in asked]


def main() -> None:
    scored = results()
    for one in scored:
        print(f"{one.question.id}: {one.result}. Given {one.given.get('mid')}, true {one.truth}")
    real = [one for one in scored if one.question.answerable]
    print(f"Close {sum(o.result == RIGHT for o in real)}, in range {sum(o.in_range for o in real)}")


if __name__ == "__main__":
    main()
