"""The rules here are made up, in the format of the Federal Register API."""

from datetime import date

import pandas as pd
import pytest

from forecaster import dashboard
from forecaster.events import policy, rules


def row(number="2025-1", action="Final rule.", title="A rule", kind="Rule", effective=None):
    return {
        "document_number": number,
        "publication_date": "2025-01-10",
        "effective_on": effective,
        "type": kind,
        "action": action,
        "title": title,
    }


def parse(*rows, **settings) -> list[rules.Rule]:
    return rules.parse({"count": len(rows), "results": list(rows)}, **settings)


@pytest.mark.parametrize(
    ("action", "kind", "expected"),
    [
        ("Final rule.", "Rule", "final"),
        (None, "Rule", "final"),
        ("Final rule with comment period.", "Rule", "final"),
        ("Proposed rule.", "Proposed Rule", "proposed"),
        ("Proposed rule; withdrawal.", "Proposed Rule", "withdrawn"),
        ("Final rule; delay of effective date and extension of comment period.", "Rule", "delayed"),
    ],
)
def test_each_document_is_named_by_what_it_does(action, kind, expected):
    [rule] = parse(row(action=action, kind=kind))
    assert rule.kind == expected


@pytest.mark.parametrize(
    "action",
    [
        "Final rule; correction.",
        "Correcting amendments.",
        "Proposed rule; extension of comment period.",
        "Final rule; notice of approval of Information Collection Request (ICR).",
    ],
)
def test_housekeeping_is_left_out(action):
    assert parse(row(action=action)) == []


def test_only_a_final_rule_starts_later_than_it_was_published():
    final, proposed = parse(
        row(effective="2025-03-01"), row("2025-2", kind="Proposed Rule", effective="2025-03-01")
    )
    assert (final.published, final.starts) == (date(2025, 1, 10), date(2025, 3, 1))
    assert proposed.starts == date(2025, 1, 10)


def test_a_rule_is_hidden_until_published():
    assert parse(row(), as_of=date(2025, 1, 9)) == []
    assert len(parse(row(), as_of=date(2025, 1, 10))) == 1


def test_missing_rules_or_fields_are_refused():
    with pytest.raises(ValueError, match="only 1 of 2"):
        rules.parse({"count": 2, "results": [row()]})
    with pytest.raises(ValueError, match="title or date"):
        parse(row(title=""))


def test_the_ledger_leaves_out_a_rule_that_the_list_already_describes():
    long = "Supplemental Nutrition Assistance Program (SNAP): Work Rules"
    found = parse(row("2025-00001", title=long), row("2025-00002"))
    link = "https://www.federalregister.gov/d/2025-00002"
    day = date(2025, 1, 10)
    change = policy.PolicyChange("a", day, day, "benefit rules", "In plain words", link)
    empty = pd.DataFrame(columns=["began", "state", "title", "counties", "declared", "type"])

    ledger = dashboard.all_events(empty.assign(incident=[]), [], [change], found)

    assert sorted(ledger["title"]) == ["In plain words", "New rule: SNAP: Work Rules"]
