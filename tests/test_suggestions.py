from dataclasses import replace
from datetime import UTC, datetime

import pandas as pd
import pytest

from forecaster import suggestions
from forecaster.series import CATALOGUE, library
from forecaster.series.sources import approved_sources, collect
from forecaster.suggestions import Decision

FOUND = {s.id: s for s in suggestions.load_all()}


def decision(suggestion, approved=True, day=1, version=None):
    when = datetime(2027, 1, day, tzinfo=UTC)
    return Decision(suggestion.id, version or suggestion.version, "Sam", when, approved)


def test_every_suggestion_passes_the_checks_and_is_described():
    assert FOUND
    for suggestion in FOUND.values():
        assert CATALOGUE[suggestion.id] == suggestion.series


@pytest.mark.parametrize(
    "url",
    [
        "http://oui.doleta.gov/a.csv",
        "https://example.com/a.csv",
        "https://oui.doleta.gov.example.com/a.csv",
        "https://api.bls.gov/a?key=secret",
    ],
)
def test_only_open_government_files_can_be_suggested(url):
    suggestion = FOUND["continued_claims"]

    with pytest.raises(ValueError):
        replace(suggestion, file=replace(suggestion.file, url=url))


def test_only_the_last_answer_about_the_current_version_counts():
    one, two = FOUND["continued_claims"], FOUND["benefit_exhaustions"]
    every = [one, two]

    assert suggestions.approved(every, []) == []
    assert suggestions.approved(every, [decision(one)]) == [one]
    assert suggestions.approved(every, [decision(one), decision(one, False, 2)]) == []
    assert suggestions.approved(every, [decision(one, version="old")]) == []
    assert suggestions.hidden([one.id]) == set(FOUND) - {one.id}


def test_lists_leave_out_what_is_not_approved():
    hidden = suggestions.hidden([])

    assert not hidden & {series.id for series in library.search(hidden=hidden)}
    assert sum(library.topics(hidden).values()) == len(CATALOGUE) - len(FOUND)


def test_a_week_is_labelled_with_its_monday_and_missing_reports_are_left_out(tmp_path):
    path = tmp_path / "file.csv"
    path.write_text("st,rptdate,c2,c8,c9\nPA,2026-12-19,2026-12-12,500,x\nOH,x,2026-12-12,0,x\n")

    rows = suggestions.parse(FOUND["continued_claims"], path)

    assert rows.to_dict("records") == [
        {
            "series": "continued_claims",
            "region": "PA",
            "period": pd.Timestamp("2026-12-07"),
            "value": 500.0,
        }
    ]


def test_a_file_with_a_row_per_person_cannot_load(tmp_path):
    path = tmp_path / "file.csv"
    path.write_text("st,rptdate,c56\nPA,2026-11-30,1\nPA,2026-11-30,1\n")

    with pytest.raises(ValueError, match="more than one row"):
        suggestions.parse(FOUND["benefit_exhaustions"], path)


def test_a_missing_column_or_a_negative_figure_fails(tmp_path):
    path = tmp_path / "file.csv"
    path.write_text("st,rptdate\nPA,2026-11-30\n")
    with pytest.raises(ValueError):
        suggestions.parse(FOUND["benefit_exhaustions"], path)

    path.write_text("st,rptdate,c56\nPA,2026-11-30,-4\n")
    with pytest.raises(ValueError, match="below zero"):
        suggestions.parse(FOUND["benefit_exhaustions"], path)


def test_nothing_is_read_for_a_suggestion_nobody_approved(tmp_path):
    assert approved_sources([]) == {}
    assert collect(tmp_path, approved_sources([])).observations.empty


def test_decisions_are_added_and_read_back(tmp_path):
    store = suggestions.FileStore(tmp_path / "data" / "source_approvals.csv")
    suggestion = FOUND["continued_claims"]

    store.add(decision(suggestion))
    store.add(decision(suggestion, False, 2))

    assert store.read() == [decision(suggestion), decision(suggestion, False, 2)]
