"""Figures that a person brings. Everything here is made up."""

import io
import json
import logging
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from forecaster import own_data
from forecaster.own_data import AVERAGE, TOTAL, Problem
from forecaster.own_events import Event

TODAY = date(2026, 12, 29)


def csv(dates, values, names=("Week", "Meals")) -> bytes:
    return pd.DataFrame(dict(zip(names, (dates, values), strict=True))).to_csv(index=False).encode()


def weekly(size: int = 60, end: str = "2026-12-14") -> pd.DatetimeIndex:
    return pd.date_range(end=end, periods=size, freq="7D")


def checked(content: bytes, kind: str = TOTAL, name: str = "a.csv", **settings) -> own_data.Figures:
    table = own_data.read_table(content, name)
    dates, numbers = own_data.columns(table)
    return own_data.check(table, dates[0], numbers[0], kind, TODAY, **settings)


def test_a_weekly_file_is_read_as_it_is():
    found = checked(csv(weekly().strftime("%m/%d/%Y"), range(100, 160)))

    assert found.frequency == "week"
    assert found.notices == ()
    assert found.history.index[-1] == pd.Timestamp("2026-12-14")
    assert found.history.tolist() == list(range(100, 160))


def test_an_excel_file_with_money_and_a_total_row():
    months = [f"{month:%b %Y}" for month in pd.date_range("2025-01-01", periods=12, freq="MS")]
    table = pd.DataFrame({"Month": [*months, "Total"], "Raised": ["$1,200.50"] * 12 + ["$14,406"]})
    content = io.BytesIO()
    table.to_excel(content, index=False)

    found = checked(content.getvalue(), name="a.xlsx")

    assert found.frequency == "month"
    assert set(found.history) == {1200.5}
    assert "1 row had no readable date" in found.notices[0]


def test_daily_figures_become_whole_weeks():
    days = pd.bdate_range("2026-09-02", "2026-12-16")
    found = checked(csv(days.strftime("%Y-%m-%d"), [10] * len(days)))

    assert found.frequency == "week"
    assert set(found.history) == {50.0}
    assert found.history.index[0] == pd.Timestamp("2026-09-07")
    assert found.history.index[-1] == pd.Timestamp("2026-12-07")
    assert set(checked(csv(days, [10] * len(days)), AVERAGE).history) == {10.0}


def test_a_period_that_is_not_over_is_left_out():
    months = pd.date_range("2025-01-01", "2026-12-01", freq="MS")
    found = checked(csv(months, [5] * 24))

    assert found.history.index[-1] == pd.Timestamp("2026-11-01")
    assert any("not over yet" in notice for notice in found.notices)


def test_gaps_and_repeats_are_reported():
    weeks = weekly().delete([10, 11]).insert(0, weekly()[0])
    found = checked(csv(weeks, [5] * len(weeks)))

    assert found.history.iloc[0] == 10
    assert found.history.isna().sum() == 2
    assert any("2 weeks are missing" in notice for notice in found.notices)
    assert any("same week" in notice for notice in found.notices)


@pytest.mark.parametrize(
    ("dates", "expected"),
    [
        (["13/01/2026", "02/03/2026"], True),
        (["01/13/2026", "02/03/2026"], False),
        (["01/02/2026", "02/03/2026"], None),
        (["2026-01-02", "2026-03-04"], False),
    ],
)
def test_the_order_of_day_and_month(dates, expected):
    assert own_data.day_first(pd.Series(dates)) is expected


def test_a_chosen_order_is_used():
    dates = own_data.as_dates(pd.Series(["01/02/2026", "2026-03-04"]), days_first=True)

    assert dates.tolist() == [pd.Timestamp("2026-02-01"), pd.Timestamp("2026-03-04")]


@pytest.mark.parametrize(
    ("names", "cells"),
    [
        (("Date", "Client name"), ["Sam"] * 20),
        (("Date", "Email"), ["x"] * 20),
        (("Date", "Contact"), ["sam@example.org"] * 20),
        (("Date", "Contact"), ["(555) 010-1234"] * 20),
    ],
)
def test_records_about_people_are_refused(names, cells):
    with pytest.raises(Problem, match="records about people"):
        own_data.read_table(csv(weekly(20), cells, names), "a.csv")


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (b"", "could not be read"),
        (b"\x00\x01\x02", "(could not be read|needs rows|column of dates)"),
        (b"a,b\n1,2\n3,4\n", "column of dates"),
        (csv(weekly(20), ["many"] * 20), "column of numbers"),
        (csv(weekly(5), [1] * 5), "At least 8"),
        (csv(weekly(20), [-1] * 20), "below zero"),
        (csv(pd.date_range("2000-01-01", periods=20, freq="YS"), [1] * 20), "need to be daily"),
    ],
)
def test_a_file_that_cannot_be_used_says_why(content, message):
    with pytest.raises(Problem, match=message):
        checked(content)


def test_an_excel_file_that_is_not_one_is_refused():
    with pytest.raises(Problem, match="could not be read"):
        own_data.read_table(b"not a spreadsheet", "a.xlsx")


def plan() -> own_data.Plan:
    figures = checked(own_data.example(TODAY).to_csv(index=False).encode())
    events = own_data.example_events(TODAY)
    months = pd.date_range("2018-01-01", "2026-09-01", freq="MS")
    level = 100 + 10 * np.sin(np.arange(len(months)) / 9)
    public = {"snap_households": pd.Series(level, months), "initial_claims": pd.Series(dtype=float)}
    return own_data.Plan("Meals", (own_data.forecast(figures, 26, TODAY, events, "PA", public),))


def test_a_saved_file_opens_as_it_was():
    first = plan()
    again = own_data.from_file(own_data.to_file(first).encode())

    assert again.name == "Meals"
    (before,), (after,) = first.versions, again.versions
    pd.testing.assert_series_equal(
        before.figures, after.figures, check_freq=False, check_names=False
    )
    pd.testing.assert_frame_equal(before.values, after.values, check_freq=False)
    assert (after.method, after.description) == (before.method, before.description)
    assert after.events == before.events
    assert after.state == before.state == "PA"
    assert [c.describe() for c in after.causes] == [c.describe() for c in before.causes]
    assert [e.describe() for e in after.effects] == [e.describe() for e in before.effects]
    pd.testing.assert_series_equal(
        before.without, after.without, check_freq=False, check_names=False
    )


def test_a_file_saved_before_plans_were_added_still_opens():
    saved = json.loads(own_data.to_file(plan()))
    for name in ("plans", "effects", "without", "state", "causes"):
        del saved["versions"][0][name]

    (version,) = own_data.from_file(json.dumps(saved).encode()).versions

    assert version.events == () and version.effects == () and version.without is None


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("plans", [["Flyer", "2026-02-01", "2026-01-01", None]]),
        ("plans", [["Flyer", "2026-01-01", "2026-01-02", 99]]),
        ("plans", [["Flyer", "soon", "2026-01-02", None]]),
        ("effects", [["Flyer", "certain", 3, 0.1, 0, 0.2]]),
        ("without", [["2026-01-01", 5]]),
        ("state", "ZZ"),
        ("causes", [["my_series", "used", 0.1, 0.1, 5, 0]]),
        ("causes", [["snap_households", "proven", 0.1, 0.1, 5, 0]]),
    ],
)
def test_edited_plans_in_a_file_are_refused(name, value):
    saved = json.loads(own_data.to_file(plan()))
    saved["versions"][0][name] = value

    with pytest.raises(Problem, match="not a forecast file"):
        own_data.from_file(json.dumps(saved).encode())


def test_plans_survive_the_table_they_are_edited_in():
    events = (*own_data.example_events(TODAY), Event("Fair", TODAY, TODAY, 0.25))

    assert set(own_data.read_events(own_data.events_table(events))) == set(events)
    assert own_data.read_events(own_data.events_table(())) == ()


@pytest.mark.parametrize(
    ("row", "message"),
    [
        (["Flyer", None, None, None], "a first day"),
        ([None, TODAY, None, None], "needs a name"),
        ([None, None, None, 5], "needs a name"),
        (["Flyer", TODAY, date(2026, 1, 1), None], "ends before"),
        (["Flyer", TODAY, None, 900], "from -100%"),
        (["sam@example.org", TODAY, None, None], "contact details"),
    ],
)
def test_a_plan_that_cannot_be_used_says_why(row, message):
    with pytest.raises(Problem, match=message):
        own_data.read_events(pd.DataFrame([row], columns=list(own_data.EVENT_COLUMNS)))


def test_new_plans_replace_a_version_made_today_and_follow_an_older_one():
    first = plan()

    assert len(own_data.replan(first, (), TODAY).versions) == 1
    later = own_data.replan(first, (), date(2026, 12, 30))
    assert len(later.versions) == 2
    assert later.versions[0].events and not later.versions[1].events


@pytest.mark.parametrize(
    "change",
    [
        {"format": "other"},
        {"versions": []},
        {"versions": [{"made": "2026-01-01"}]},
        {"versions": "x"},
    ],
)
def test_an_edited_file_is_refused(change):
    saved = {**json.loads(own_data.to_file(plan())), **change}

    with pytest.raises(Problem, match="not a forecast file"):
        own_data.from_file(json.dumps(saved).encode())


def test_text_in_a_saved_file_cannot_carry_links_or_images():
    saved = json.loads(own_data.to_file(plan()))
    saved["name"] = "![x](https://example.org/a.png) Meals"
    saved["versions"][0]["description"] = "<img src=x> [a](https://example.org)"

    opened = own_data.from_file(json.dumps(saved).encode())

    text = opened.name + opened.versions[0].description
    assert not set("[]()<>!/") & set(text)


def upload_page():
    import sys
    from pathlib import Path

    import pandas as pd

    sys.path.insert(0, str(Path.cwd() / "app"))
    import upload_view

    def read(series):
        months = pd.date_range("2018-01-01", periods=120, freq="MS")
        return pd.concat(
            pd.DataFrame({"series": name, "region": "PA", "period": months, "value": 100.0})
            for name in series
        )

    upload_view.show(read)


def test_the_page_forecasts_the_example_and_starts_over():
    app = AppTest.from_function(upload_page, default_timeout=60).run()
    press(app, "Try a made-up example")
    assert "weeks**, from" in " ".join(text.value for text in app.markdown)
    press(app, "Make the forecast")

    assert app.header[0].value == "Meal sign-ups"
    assert any("made up" in info.value for info in app.info)
    assert "Flyer campaign:** about" in " ".join(text.value for text in app.markdown)
    press(app, "Use my changes")
    assert app.header[0].value == "Meal sign-ups"

    press(app, "Add this plan")
    assert "needs a name" in app.warning[0].value
    app.text_input[0].set_value("Holiday closure")
    app.number_input[0].set_value(-50)
    app.date_input[0].set_value(date.today() + timedelta(days=60))
    press(app, "Add this plan")
    assert not app.warning
    said = " ".join(text.value for text in app.markdown)
    assert "Holiday closure (coming):** about 50% less" in said
    assert "Flyer campaign:** about" in said
    press(app, "Test them")
    assert not app.warning
    app.multiselect[0].set_value(["snap_households"])
    press(app, "Test them")
    assert "Choose your state" in app.warning[0].value
    app.selectbox[-1].set_value("PA")
    app.multiselect[0].set_value(["snap_households"])
    press(app, "Test them")
    said = " ".join(text.value for text in app.markdown)
    assert "Public data for Pennsylvania" in said
    assert "Households receiving SNAP" in said or "SNAP" in said
    # Plans are kept when public data is tested.
    assert "Holiday closure (coming)" in said
    press(app, "Start over")
    assert not app.header


def press(app: AppTest, label: str) -> None:
    next(button for button in app.button if button.label == label).click().run()
    assert not app.exception


def test_nothing_brought_is_cached_or_logged(monkeypatch, caplog):
    source = Path("app/upload_view.py").read_text() + Path(own_data.__file__).read_text()
    assert "cache_data" not in source and "cache_resource" not in source
    assert "logging.exception" not in source

    def fail(*_, **__):
        raise RuntimeError("secret figures")

    monkeypatch.setattr(own_data, "columns", fail)
    app = AppTest.from_function(upload_page, default_timeout=60).run()
    with caplog.at_level(logging.DEBUG):
        press(app, "Try a made-up example")
    assert "could not be used" in app.error[0].value
    assert "secret" not in caplog.text


def test_the_example_is_the_same_each_time():
    pd.testing.assert_frame_equal(own_data.example(TODAY), own_data.example(TODAY))
    assert np.isfinite(own_data.example(TODAY)["Meal sign-ups"]).all()
