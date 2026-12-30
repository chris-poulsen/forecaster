"""What a person said about each suggested scenario, and what follows from it.

An answer is never changed or removed, only followed by another. A scenario that is planned for is
saved beside the base case, and carried over to each new one with the same settings.
"""

from collections.abc import Collection, Iterable
from datetime import UTC, date, datetime

import pandas as pd

from forecaster.forecasts import book
from forecaster.forecasts.record import Answer, Case, Forecast
from forecaster.scenarios.scenario import Scenario, apply, by_id, first_month


def latest_answers(answers: Iterable[Answer]) -> dict[str, Answer]:
    """Return the last answer about each scenario."""
    found: dict[str, Answer] = {}
    for answer in sorted(answers, key=lambda answer: answer.answered):
        found[answer.scenario] = answer
    return found


def is_waiting(scenario: Scenario, answers: Iterable[Answer]) -> bool:
    """Whether a scenario has no answer yet, or has changed since its last one."""
    answer = latest_answers(answers).get(scenario.id)
    return answer is None or answer.version != scenario.version


def described(scenario: Scenario, starts: date, strength: float) -> str:
    """Return the description saved with the case, including what was chosen for it."""
    chosen = "" if scenario.continues_from else f" Starts in {starts:%B %Y}."
    size = "" if strength == 1 else f" At {strength:.0%} of the size seen before."
    return f"{scenario.summary.strip()}{chosen}{size}"


def _base(store: book.Store, forecast: Forecast) -> pd.DataFrame:
    base = next(case for case in store.cases(forecast.ref) if case.kind == "base")
    return store.values(base.ref)


def plan(
    store: book.Store,
    forecast: Forecast,
    scenario: Scenario,
    outcomes: pd.DataFrame,
    *,
    starts: date,
    strength: float,
    reviewer: str,
    comment: str = "",
) -> Case:
    """Save a scenario beside the base case, and record that it is planned for."""
    before = latest_answers(store.answers()).get(scenario.id)
    settings = (forecast.number, scenario.version, "plan", starts, strength)
    if before and settings == (
        before.forecast,
        before.version,
        before.answer,
        before.starts,
        before.strength,
    ):
        raise ValueError("this scenario is already saved with these settings")
    values = apply(scenario, _base(store, forecast), outcomes, forecast.data_to, starts, strength)
    case = book.add_scenario(
        store,
        forecast.number,
        values,
        title=scenario.title,
        description=described(scenario, starts, strength),
        made_by=f"{reviewer}, suggested by AI",
    )
    store.add_answer(
        Answer(
            scenario.id,
            scenario.version,
            "plan",
            reviewer,
            datetime.now(UTC),
            comment,
            starts,
            strength,
            forecast.number,
        )
    )
    return case


def put_away(
    store: book.Store, scenario: Scenario, answer: str, reviewer: str, comment: str = ""
) -> None:
    """Record that a scenario is not expected, or possible but not planned for."""
    if answer == "plan":
        raise ValueError("a scenario to plan for has to be saved with its values")
    store.add_answer(
        Answer(scenario.id, scenario.version, answer, reviewer, datetime.now(UTC), comment)
    )


def carry_over(
    store: book.Store,
    forecast: Forecast,
    scenarios: Iterable[Scenario],
    outcomes: pd.DataFrame,
    covered: Collection[str] = (),
) -> list[str]:
    """Add every scenario still planned for to a new forecast, and say what happened to each.

    One the forecast already holds is passed over, so running this again adds nothing. One is left
    for review instead if it has changed, or if its start has passed. By then the figures show
    whether it happened. So is one in ``covered``, because an approved assumption about the same
    event is already in the base case.
    """
    known, notes = by_id(scenarios), []
    held = {case.title for case in store.cases(forecast.ref)}
    for answer in latest_answers(store.answers()).values():
        scenario = known.get(answer.scenario)
        if answer.answer != "plan" or scenario is None or scenario.series != forecast.series:
            continue
        if scenario.title in held:
            continue
        if scenario.id in covered:
            notes.append(f"{scenario.title}: not carried over, because the base case has it")
            continue
        starts = answer.starts
        if scenario.version != answer.version:
            notes.append(f"{scenario.title}: not carried over, because it changed. Review it")
            continue
        if scenario.continues_from:
            starts = first_month(scenario, forecast.data_to)
        elif starts <= forecast.data_to:
            notes.append(f"{scenario.title}: not carried over, because its start has passed")
            continue
        case = book.add_scenario(
            store,
            forecast.number,
            apply(
                scenario,
                _base(store, forecast),
                outcomes,
                forecast.data_to,
                starts,
                answer.strength,
            ),
            title=scenario.title,
            description=described(scenario, starts, answer.strength),
            made_by=f"{answer.reviewer}, carried over",
        )
        notes.append(f"{scenario.title}: carried over as {forecast.id} {case.label}")
    return notes
