import urllib.error
from datetime import date

import pandas as pd
import pytest

from forecaster.events import policy
from forecaster.series import waivers


def report(full=("Guam",), partial=("Virginia", "New York"), counts=None, quarter="2026 – 2"):
    """Made-up text in the layout of a waiver report."""
    none = [name for name in waivers.AREAS if name not in {*full, *partial}]
    groups = (full, partial, none)
    counts = counts or [len(group) for group in groups]
    sections = "\n".join(
        f"States with waivers — ({count})\n{' '.join(group)}"
        for count, group in zip(counts, groups, strict=True)
    )
    return f"Fiscal Year {quarter}nd Quarter\n{sections}\nWaivers are generally approved"


def test_each_state_gets_the_value_of_its_section():
    table = waivers.parse(report()).set_index("region")["value"]

    assert len(table) == 53
    assert table[["GU", "VA", "NY", "WV", "PA"]].to_list() == [1, 0.5, 0.5, 0, 0]


def test_the_period_is_the_start_of_the_fiscal_quarter():
    assert set(waivers.parse(report())["period"]) == {pd.Timestamp("2026-01-01")}
    assert waivers.quarter_start(2027, 1) == pd.Timestamp("2026-10-01")
    assert waivers.fiscal_quarter(date(2026, 12, 25)) == (2027, 1)
    assert waivers.fiscal_quarter(date(2026, 9, 30)) == (2026, 4)


def test_a_count_that_does_not_match_is_an_error():
    with pytest.raises(ValueError, match="counts 2 states at 1.0, but 1 were read"):
        waivers.parse(report(counts=(2, 2, 49)))


def test_a_state_left_out_or_listed_twice_has_no_value():
    text = report(full=("Guam", "Alaska")).replace("Montana", "Alaska")

    table = waivers.parse(text)

    assert len(table) == 51
    assert not {"AK", "MT"} & set(table["region"])


def test_too_many_unclear_states_is_an_error():
    text = report()
    for name in ("Montana", "Wyoming", "Utah"):
        text = text.replace(name, "")

    with pytest.raises(ValueError, match="unclear about 3 states"):
        waivers.parse(text.replace("(50)", "(47)"))


def test_a_changed_layout_is_an_error():
    with pytest.raises(ValueError, match="layout"):
        waivers.parse("Fiscal Year 2026 – 2nd Quarter")


@pytest.mark.parametrize("today, missing", [(date(2027, 1, 5), False), (date(2027, 4, 5), True)])
def test_only_the_current_quarter_may_be_unpublished(monkeypatch, tmp_path, today, missing):
    def download(url, path):
        if "FY27-Quarter-2" in url or "FY27-Quarter-3" in url:
            raise urllib.error.HTTPError(url, 404, "Not Found", None, None)

    monkeypatch.setattr(waivers, "download", download)

    if missing:
        with pytest.raises(LookupError, match="fiscal 2027 quarter 2"):
            waivers.fetch(tmp_path, today)
    else:
        waivers.fetch(tmp_path, today)


def test_policy_changes_are_hidden_until_announced():
    before = {change.id for change in policy.load(as_of=date(2025, 7, 3))}
    after = {change.id for change in policy.load(as_of=date(2025, 7, 4))}

    assert "time-limit-age-64" not in before
    assert "state-benefit-share-begins" in after
    assert "job-shortage-waivers-end" not in after


def test_a_policy_change_needs_a_source(tmp_path):
    path = tmp_path / "list.csv"
    path.write_text(
        "id,announced,starts,category,change,source\na,2026-01-01,2026-02-01,benefit rules,x,\n"
    )

    with pytest.raises(ValueError, match="source"):
        policy.load(path)
