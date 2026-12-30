"""Score every kind of event against every series, and save the scorecards.

The weekly load does this for all the series it holds. To do it on local files, run
``python -m forecaster.pull`` and then ``python -m forecaster.checks``.
"""

import json
from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import UTC, date, datetime

import pandas as pd

from forecaster import method, season, targets
from forecaster.checks.cases import Case, find
from forecaster.checks.link import Link, load_all
from forecaster.checks.score import Scorecard, run
from forecaster.series import CATALOGUE
from forecaster.states import REGION_OF
from forecaster.targets import ALL_STATES, TARGETS


def in_regions(cases: Sequence[Case]) -> list[Case]:
    """Return the cases by census region, for series published only that way.

    A case only in places that belong to no region is dropped, or it would look national.
    """
    moved = []
    for case in cases:
        regions = tuple(sorted({REGION_OF[state] for state in case.states if state in REGION_OF}))
        if regions or not case.states:
            moved.append(replace(case, states=regions))
    return moved


def score(link: Link, outcomes: pd.DataFrame, cases: Sequence[Case]) -> Scorecard:
    """Score one link on ``region``, ``month`` and ``value`` rows of its series."""
    target, series = TARGETS[link.series], CATALOGUE[link.series]
    outcomes = outcomes.assign(month=pd.to_datetime(outcomes["month"]))
    if series.area != "state":
        cases = in_regions(cases)
    if link.states or any(case.states for case in cases if case.kind == link.events):
        table = outcomes.rename(columns={"month": "period"})
        history = method.prepare(table, series.frequency)
    else:
        history = targets.actual(outcomes, target, ALL_STATES).to_frame(ALL_STATES)
        history = history.asfreq(season.STEP[series.frequency])
    return run(link, history, series.frequency, cases, series.lag_days)


def score_all(
    read: Callable[[str], pd.DataFrame],
    declarations: pd.DataFrame,
    failed: Callable[[str, Exception], None],
) -> list[Scorecard]:
    """Return a scorecard for every link whose series has figures.

    ``read`` returns a series' outcomes. ``failed`` is told of a series that could not be scored,
    and the others go on.
    """
    cases, links, cards = find(declarations), load_all(), []
    for series in dict.fromkeys(link.series for link in links):
        try:
            outcomes = read(series)
            if not outcomes.empty:
                mine = [link for link in links if link.series == series]
                cards += [score(link, outcomes, cases) for link in mine]
        except Exception as error:
            failed(series, error)
    return cards


def as_dict(card: Scorecard) -> dict:
    moves = card.moves[["case", "start", "areas", "move"]]
    return {
        "link": card.link.id,
        "verdict": card.verdict,
        "size": card.size,
        "data_to": str(card.data_to),
        "left_out": card.left_out,
        "checks": [
            {"id": check.id, "passed": check.passed, "detail": check.detail}
            for check in card.checks
        ],
        "cases": [
            {**row, "start": str(row["start"]), "move": round(row["move"], 4)}
            for row in moves.to_dict("records")
        ],
    }


def as_table(cards: Sequence[Scorecard], day: date | None = None) -> pd.DataFrame:
    """Return a row per scorecard, with everything the page shows written as JSON."""
    run_on = day or datetime.now(UTC).date()
    rows = [(card.link.id, str(run_on), json.dumps(as_dict(card))) for card in cards]
    return pd.DataFrame(rows, columns=["link", "run_on", "card"])
