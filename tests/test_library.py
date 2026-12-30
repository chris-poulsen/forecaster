import pandas as pd
import pytest

from forecaster.series import CATALOGUE, library
from forecaster.series.catalogue import SUGGESTED
from forecaster.targets import TARGETS


def observations(series: str, values: dict[str, list[float]], first="2025-01-01", freq="MS"):
    return pd.concat(
        pd.DataFrame(
            {
                "series": series,
                "region": region,
                "period": pd.date_range(first, periods=len(figures), freq=freq),
                "value": figures,
            }
        )
        for region, figures in values.items()
    )


def test_search_matches_every_word_in_any_order():
    assert [s.id for s in library.search("prices food")] == ["food_prices"]
    assert {s.id for s in library.search("labor statistics")} >= {"employment", "rent_prices"}
    assert library.search("no such thing") == []
    assert len(library.search()) == len(CATALOGUE)


def test_search_keeps_to_the_chosen_topics():
    found = library.search("unemployment", ["labor market"], frozenset(SUGGESTED))

    assert {s.id for s in found} == {"initial_claims", "unemployment_rate", "employment"}
    assert library.search("unemployment", ["prices"]) == []
    assert sum(library.topics().values()) == len(CATALOGUE)


def test_every_rate_says_what_its_areas_are_weighted_by():
    for series in CATALOGUE.values():
        rate = series.id in TARGETS and TARGETS[series.id].is_rate
        assert (series.combine == "weight") == bool(rate)


def test_counts_are_added_and_indexes_averaged():
    people = observations("medicaid_enrollment", {"PA": [10, 20], "OH": [1, 2]})
    prices = observations("food_prices", {"south": [100, 110], "west": [200, 210]})

    assert library.values(people, "medicaid_enrollment", "US").tolist() == [11, 22]
    assert library.values(prices, "food_prices", "US").tolist() == [150, 160]


def test_a_rate_is_weighted_by_the_labor_force():
    table = pd.concat(
        [
            observations("unemployment_rate", {"PA": [10.0], "OH": [5.0]}),
            observations("employment", {"PA": [90.0], "OH": [285.0]}),
        ]
    )

    assert library.needed(["unemployment_rate"]) == ["unemployment_rate", "employment"]
    # Labor forces of 100 and 300.
    assert library.values(table, "unemployment_rate", "US").tolist() == pytest.approx([6.25])


def test_a_missing_state_is_not_shown_as_a_fall():
    table = observations("medicaid_enrollment", {"PA": [10] * 6, "OH": [10] * 6})
    gap = table[~((table["region"] == "OH") & (table["period"] == "2025-03-01"))]

    line = library.values(gap, "medicaid_enrollment", "US")

    assert pd.Timestamp("2025-03-01") not in line.index
    assert set(line) == {20}


def test_a_state_gets_its_region_and_is_told_so():
    prices = observations("food_prices", {"northeast": [100], "south": [90]})

    assert library.values(prices, "food_prices", "PA").tolist() == [100]
    assert "Northeast" in library.covers(CATALOGUE["food_prices"], "PA")
    assert "four regions" in library.covers(CATALOGUE["food_prices"], "US")
    assert library.covers(CATALOGUE["snap_households"], "PA") == ""


def test_changes_start_together():
    monthly = pd.Series([100, 200, 220], pd.date_range("2025-01-01", periods=3, freq="MS"))
    late = pd.Series([50, 40], pd.date_range("2025-02-01", periods=2, freq="MS"))
    zero = pd.Series([0, 1, 1], monthly.index)

    changes, start = library.since_start({"a": monthly, "b": late, "zero": zero * 0})

    assert start == pd.Timestamp("2025-02-01")
    assert changes["a"].tolist() == pytest.approx([0, 0.1])
    assert changes["b"].tolist() == pytest.approx([0, -0.2])
    assert "zero" not in changes


def test_a_yearly_line_is_measured_from_the_figure_in_force():
    yearly = pd.Series([100, 110, 121], pd.date_range("2024-01-01", periods=3, freq="YS"))
    monthly = pd.Series(range(1, 13), pd.date_range("2024-06-01", periods=12, freq="MS"))

    changes, start = library.since_start({"yearly": yearly, "monthly": monthly})

    assert start == pd.Timestamp("2024-06-01")
    assert changes["yearly"].tolist() == pytest.approx([0.1, 0.21])


def test_nothing_to_compare_is_not_an_error():
    assert library.since_start({"one": pd.Series([1.0], [pd.Timestamp("2025-01-01")])}) == (
        {},
        None,
    )


def test_only_six_can_be_chosen():
    chosen, refused = library.choose(list("abcde"), {"f": True, "g": True})
    assert chosen == list("abcdef")
    assert refused

    assert library.choose(list("abc"), {"b": False, "d": True}) == (list("acd"), False)


def test_removing_a_series_does_not_repaint_the_others():
    before = library.slots(["a", "b", "c"], {}, {})
    after = library.slots(["b", "c", "d"], before, {})

    assert after["b"] == before["b"]
    assert after["c"] == before["c"]
    assert len(set(after.values())) == 3


def test_a_series_takes_its_own_color_when_free():
    places = library.slots(["x", "own"], {}, {"own": 0})

    assert places == {"x": 1, "own": 0}
    assert library.slots(["own"], {}, {"own": 3}) == {"own": 3}
