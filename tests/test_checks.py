"""The eight checks on events that repeat, all on made-up figures."""

import json
from dataclasses import replace
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from forecaster import suggestions
from forecaster.assumptions import Answer
from forecaster.checks import CHECKS, Case, find, grid, load_all, made_up, one_off, run
from forecaster.checks.cases import NAMES
from forecaster.checks.score import DISRUPTED, FAILED, PASSED, UNEXPLAINED
from forecaster.targets import TARGETS

LINK = made_up.LINK
STARTS = [date(y, 5, 1) for y in (1998, 2001, 2005, 2009, 2013, 2016)]


def declared(state: str, counties: int, day: str) -> list[dict]:
    return [
        {
            "state": state,
            "incidentId": "9",
            "declarationType": "DR",
            "declarationDate": day,
            "incidentType": "Hurricane",
            "incidentBeginDate": "2005-08-29",
            "placeCode": str(n),
            "designatedArea": f"County {n}",
        }
        for n in range(counties)
    ]


DECLARED = pd.DataFrame(
    declared("LA", 40, "2005-08-29")
    + declared("MS", 40, "2005-08-30")
    + declared("GA", 2, "2005-09-10")
)


def cases(starts=STARTS, kind="made_up", states=()) -> list[Case]:
    return [Case(f"{kind}-{start}-{states}", kind, start, start, states) for start in starts]


def figures(effect=0.2, starts=STARTS, areas=("US",), hit=("US",), seed=3) -> pd.DataFrame:
    index = pd.date_range("1990-01-01", "2025-12-01", freq="MS")
    rng = np.random.default_rng(seed)
    swing = 0.1 * np.sin(2 * np.pi * index.month.to_numpy() / 12)
    logs = pd.DataFrame(
        {area: 10 + swing + np.cumsum(rng.normal(0, 0.01, len(index))) for area in areas}, index
    )
    for start in starts:
        row = index.get_loc(pd.Timestamp(start))
        logs.loc[index[row + 1 : row + 4], list(hit)] += effect
    return np.exp(logs)


def results(card) -> dict:
    return {check.id: check.passed for check in card.checks}


def test_a_real_effect_passes_and_is_sized():
    card = run(LINK, figures(), "month", cases())

    assert card.verdict == PASSED
    assert card.size == pytest.approx(np.exp(0.2) - 1, abs=0.05)
    assert [check.id for check in card.checks] == list(CHECKS)


def test_no_effect_or_the_wrong_direction_is_not_used():
    assert run(LINK, figures(0), "month", cases()).verdict == FAILED
    down = run(LINK, figures(-0.2), "month", cases())
    assert not results(down)["consistent"] and not results(down)["chance"]
    assert run(replace(LINK, direction="lower"), figures(-0.2), "month", cases()).verdict == PASSED


def test_numbers_without_a_reason_are_an_unexplained_match():
    card = run(replace(LINK, makes_sense=False), figures(), "month", cases())

    assert card.verdict == UNEXPLAINED


def test_later_figures_and_events_change_nothing():
    history = figures()
    as_of = date(2014, 1, 15)
    changed = history.copy()
    # With 100 days of delay, September 2013 is the last month that was out.
    changed.loc["2013-10-01":] *= 7
    given = run(LINK, history, "month", cases(), 100, as_of)
    same = run(LINK, changed, "month", cases(STARTS[:5]), 100, as_of)

    assert given.checks == same.checks
    pd.testing.assert_frame_equal(given.moves, same.moves)
    assert given.data_to == date(2013, 9, 1)


def test_a_move_that_came_first_is_the_wrong_order():
    early = [(pd.Timestamp(s) - pd.DateOffset(months=4)).date() for s in STARTS]
    history = figures(0.2, early)
    # The level also stays up through the months where the effect should show.
    for start in STARTS:
        history.loc[pd.Timestamp(start) : pd.Timestamp(start) + pd.DateOffset(months=3)] *= 1.25
    assert not results(run(LINK, history, "month", cases()))["order"]


def test_the_same_event_in_many_states_is_one_case():
    areas = ("OH", "PA", "NY", "TX")
    history = figures(areas=areas, hit=("OH", "PA"))
    card = run(LINK, history, "month", cases(states=("OH", "PA")))

    assert len(card.moves) == len(STARTS)
    assert set(card.moves["areas"]) == {2}
    assert card.verdict == PASSED


def test_a_move_everywhere_is_not_put_down_to_a_local_event():
    areas = ("OH", "PA", "NY", "TX")
    card = run(LINK, figures(areas=areas, hit=areas), "month", cases(states=("OH",)))

    assert card.verdict == FAILED
    assert abs(card.size) < 0.05


def test_events_too_close_together_or_in_the_pandemic_are_left_out():
    extra = [date(1998, 7, 1), date(2020, 5, 1)]
    card = run(LINK, figures(), "month", cases(STARTS + extra))

    assert len(card.moves) == len(STARTS)
    assert card.left_out == {
        "too soon after another of the same kind": 1,
        "during the COVID-19 disruption": 1,
    }
    assert DISRUPTED[0] < DISRUPTED[1]


def test_overlaps_with_another_kind_of_event_count_against_it():
    others = cases([date(s.year, 6, 1) for s in STARTS[:4]], "other")
    card = run(LINK, figures(), "month", cases() + others)

    assert card.moves["clean"].sum() == 2
    assert not results(card)["else"]


def test_an_event_known_only_after_the_figures_is_too_late():
    late = [replace(case, known=date(case.start.year + 1, 1, 1)) for case in cases()]
    card = run(LINK, figures(), "month", late)

    assert not results(card)["time"]
    assert card.verdict == FAILED


def test_too_few_cases_stop_the_other_checks():
    card = run(LINK, figures(), "month", cases(STARTS[:2]))

    assert results(card)["repeats"] is False
    assert results(card)["chance"] is None
    assert card.verdict == FAILED


def test_every_kind_of_event_is_paired_with_every_series():
    suggested = {suggestion.id for suggestion in suggestions.load_all()}
    pairs = {(link.events, link.series) for link in load_all()}

    assert pairs == {
        (kind, series) for kind in NAMES for series in TARGETS if series not in suggested
    }


def test_a_regional_series_is_scored_by_the_region_a_storm_hit():
    regions = ("midwest", "northeast", "south", "west")
    wide = figures(areas=regions, hit=("south",))
    outcomes = wide.rename_axis("month").melt(ignore_index=False, var_name="region").reset_index()
    storms = [replace(c, kind="hurricane", states=("LA", "MS")) for c in cases()]
    storms.append(Case("guam", "hurricane", date(2011, 5, 1), date(2011, 5, 1), ("GU",)))
    link = replace(LINK, events="hurricane", series="energy_prices")
    card = grid.score(link, outcomes, storms)

    assert card.verdict == PASSED
    assert set(card.moves["areas"]) == {1}
    assert len(card.moves) == len(STARTS)


def test_one_series_that_cannot_be_read_does_not_stop_the_rest():
    def read(series):
        if series == "snap_households":
            raise ValueError("no table")
        if series != "medicaid_enrollment":
            return pd.DataFrame(columns=["region", "month", "value"])
        wide = figures(areas=("LA", "TX", "DC", "MD", "VA"), hit=())
        return wide.rename_axis("month").melt(ignore_index=False, var_name="region").reset_index()

    failed = []
    cards = grid.score_all(read, DECLARED, lambda series, error: failed.append(series))

    assert failed == ["snap_households"]
    assert {card.link.series for card in cards} == {"medicaid_enrollment"}
    saved = grid.as_table(cards, date(2026, 12, 30))
    assert list(saved.columns) == ["link", "run_on", "card"]
    assert json.loads(saved["card"][0])["link"] == saved["link"][0]


def test_disasters_become_one_case_with_the_states_they_hit():
    [storm] = [case for case in find(DECLARED) if case.kind == "hurricane"]

    assert storm.states == ("LA", "MS")
    assert (storm.start, storm.known) == (date(2005, 8, 29), date(2005, 8, 30))


def test_made_up_trials_rarely_accept_nothing_and_find_a_large_effect():
    rng = np.random.default_rng(1)
    nothing = [made_up.trial(rng, 10, 0.0).verdict for _ in range(15)]
    large = [made_up.trial(rng, 10, 3.0).verdict for _ in range(15)]

    assert nothing.count(PASSED) <= 2
    assert large.count(PASSED) >= 12


def test_saved_scorecards_match_the_reasons():
    folder = Path(__file__).parents[1] / "app" / "checks"
    saved = pd.read_csv(folder / "scorecards.csv")

    assert set(saved["link"]) <= {link.id for link in load_all()}
    assert set(pd.read_csv(folder / "error_rates.csv")["cases"]) == set(made_up.CASES)


def test_a_one_off_event_needs_more_than_a_judgment():
    from forecaster import assumptions

    proposal = assumptions.load_all()[0]
    answers = assumptions.current(proposal, [])
    met = {check.id: check.passed for check in one_off.needs(proposal, answers, "Sam")}
    assert all(met.values())

    guess = Answer(
        "past_case",
        "A guess",
        "judgment",
        date(2026, 1, 1),
        "Sam",
        answers["timing"].answered,
        mid=5,
    )
    unmet = {c.id: c.passed for c in one_off.needs(proposal, {"past_case": guess}, None)}
    assert unmet == {
        "both_sides": True,
        "size": False,
        "range": False,
        "review": False,
        "approved": None,
    }
