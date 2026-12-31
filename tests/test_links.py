"""Links between series. Every figure here is made up."""

import numpy as np
import pandas as pd
import pytest

from forecaster import links
from forecaster.links import grid, made_up, score
from forecaster.links.link import load_all, overlaps
from forecaster.series import CATALOGUE

AREAS = ["AL", "GA", "ME", "VT", "OH", "TX"]
LINK = made_up.LINK


def pair(size: float, years: int = 28, seed: int = 1):
    """Return a follower and a driver that move together by ``size``."""
    rng = np.random.default_rng(seed)
    months = years * 12
    driver = made_up.wander(rng, months)[:, : len(AREAS)]
    follower = made_up.wander(rng, months)[:, : len(AREAS)]
    follower[3:] += size * driver[:-3]
    index = pd.date_range("1990-01-01", periods=months, freq="MS")
    return (
        pd.DataFrame(np.exp(9 + follower), index, AREAS),
        pd.DataFrame(np.exp(8 + driver), index, AREAS),
    )


def test_a_real_link_helps_and_is_sized():
    follower, driver = pair(1.5)

    found = links.run(LINK, score.replay(follower, "month"), driver, 100, 10)

    assert found.verdict == links.HELPS and found.used
    assert found.knowing <= found.with_it < found.without
    assert 0.8 < found.size < 1.8


def test_an_unrelated_series_does_not_help():
    follower, driver = pair(0)

    assert links.run(LINK, score.replay(follower, "month"), driver, 100, 10).verdict == links.NO


def test_a_link_the_wrong_way_round_is_given_no_size():
    follower, driver = pair(-1.5)

    found = links.run(LINK, score.replay(follower, "month"), driver, 100, 10)

    assert found.size == 0 and found.verdict == links.NO


@pytest.mark.parametrize("driver_lag", [10, 70])
def test_figures_that_were_not_out_yet_change_nothing(driver_lag):
    """SNAP comes out slowly, so as a driver it is often known later than what it follows."""
    follower, driver = pair(1.5)
    base, cut, follower_lag = score.replay(follower, "month"), pd.Timestamp("2010-01-01"), 15
    changed = driver.copy()
    changed.loc[cut:] *= np.linspace(1.5, 3, len(changed.loc[cut:]))[:, None]
    out = cut + pd.DateOffset(months=1) + pd.Timedelta(days=driver_lag)

    one, _ = score.by_date(LINK, base, driver, follower_lag, driver_lag)
    two, _ = score.by_date(LINK, base, changed, follower_lag, driver_lag)

    before = one.index + pd.DateOffset(months=1) + pd.Timedelta(days=follower_lag) < out
    assert before.sum() > 50
    pd.testing.assert_frame_equal(
        one.loc[before, ["without", "with_it"]], two.loc[before, ["without", "with_it"]]
    )
    assert not np.allclose(one.loc[~before, "with_it"], two.loc[~before, "with_it"])


def test_a_driver_that_comes_out_too_late_can_explain_but_not_help():
    follower, driver = pair(1.5)

    found = links.run(LINK, score.replay(follower, "month"), driver, 15, 150)

    assert found.verdict == links.EXPLAINS
    assert found.with_it == pytest.approx(found.without)


def test_a_short_history_is_not_judged():
    follower, driver = pair(1.5, years=8)

    assert links.run(LINK, score.replay(follower, "month"), driver, 100, 10).verdict == links.SHORT


def test_a_driver_is_averaged_over_the_periods_of_its_follower():
    weeks = pd.DataFrame(
        {"US": range(1, 14)}, pd.date_range("2025-12-28", periods=13, freq="7D"), dtype=float
    )

    months = score.to_frequency(weeks, "week", "month")

    # Weeks end on Saturdays, 3 January to 28 March. April's first week shows March is not over.
    assert list(months.index) == [pd.Timestamp("2026-01-01"), pd.Timestamp("2026-02-01")] + (
        [pd.Timestamp("2026-03-01")] if len(months) == 3 else []
    )
    assert months["US"].iloc[0] == 3
    with pytest.raises(ValueError, match="less often"):
        score.to_frequency(weeks, "quarter", "month")


def test_no_link_joins_a_series_to_part_of_itself_or_forms_a_loop(tmp_path):
    assert ("snap_households", "transfer_receipts") in overlaps()
    fields = 'direction = "with"\ndelay = 0\nmakes_sense = true\nreason = "x"\nagainst = "x"\n'

    def library(*pairs, banned=()):
        rows = [f'[[links]]\ndriver = "{a}"\nfollower = "{b}"\n{fields}' for a, b in pairs]
        rows += [f'[[overlaps]]\ndriver = "{a}"\nfollower = "{b}"\nwhy = "x"' for a, b in banned]
        path = tmp_path / f"{len(pairs)}{len(banned)}.toml"
        path.write_text("\n".join(rows) if banned else "overlaps = []\n" + "\n".join(rows))
        return path

    there, back = ("snap_households", "employment"), ("employment", "snap_households")
    assert len(load_all(library(there))) == 1
    with pytest.raises(ValueError, match="loop"):
        load_all(library(there, back))
    with pytest.raises(ValueError, match="contains"):
        load_all(library(there, banned=[back]))


def test_every_link_is_scored_and_one_that_fails_does_not_stop_the_rest():
    def read(series):
        if series == "energy_prices":
            raise ValueError("no table")
        days = pd.date_range("1995-01-01", periods=120, freq="MS")
        return pd.DataFrame(
            [(a, day, 100.0 + n) for a in AREAS for n, day in enumerate(days)],
            columns=["region", "month", "value"],
        ).assign(weight=1.0)

    failed = []
    found = grid.score_all(read, lambda link, error: failed.append(link))
    table = grid.as_table(found)

    assert any(link.startswith("energy_prices") for link in failed)
    assert {"snap_households--food_prices"} <= set(table["link"])
    assert "NaN" not in "".join(table["score"])


def test_a_regional_driver_is_tested_on_each_state_of_its_region():
    follower, driver = pair(1.5)
    regional = driver[["AL", "ME"]].set_axis(["south", "northeast"], axis=1)

    by_state = grid.to_states(regional, follower.columns)

    assert list(by_state) == ["AL", "GA", "ME", "VT", "TX"]
    assert by_state["GA"].equals(driver["AL"].rename("GA"))


def test_every_link_finds_areas_that_its_two_series_share():
    """A link between a region and a state once had no dates, and looked like a short history."""
    days = pd.date_range("1985-01-01", periods=480, freq="MS")

    def read(series):
        area = CATALOGUE[series].area
        areas = AREAS if area == "state" else ["south", "northeast"]
        rng = np.random.default_rng(len(series))
        return pd.DataFrame(
            [
                (a, day, value)
                for a in areas
                for day, value in zip(
                    days, np.exp(5 + rng.normal(0, 0.01, len(days)).cumsum()), strict=True
                )
            ],
            columns=["region", "month", "value"],
        ).assign(weight=1.0)

    found = grid.score_all(read, lambda link, error: pytest.fail(f"{link}: {error}"))

    empty = [one.link.id for one in found if not one.dates]
    assert len(found) == 14 and not empty


def test_a_rate_is_averaged_over_a_region_by_its_labor_force():
    rows = pd.DataFrame(
        [("ME", "2026-01-01", 2.0, 1.0), ("VT", "2026-01-01", 5.0, 3.0)],
        columns=["region", "month", "value", "weight"],
    )

    assert grid.wide("unemployment_rate", rows, by_region=True).iloc[0, 0] == pytest.approx(4.25)
