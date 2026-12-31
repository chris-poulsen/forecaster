"""The accuracy test of research. Figures in the unit tests here are made up."""

import hashlib
from datetime import date

import pandas as pd
import pytest

from forecaster.assumptions.accuracy import before, key, score
from forecaster.assumptions.accuracy.score import (
    IN_RANGE,
    MADE_UP,
    MISSED,
    RIGHT,
    RIGHTLY_NONE,
    WRONG,
    Question,
)
from forecaster.assumptions.check_sources import quoted

SIZE = Question("a", "?", "percent")
NONE = Question("b", "?", "percent", answerable=False)


@pytest.mark.parametrize(
    ("question", "given", "result"),
    [
        (SIZE, {"mid": -21}, RIGHT),
        (SIZE, {"low": -30, "mid": -26, "high": -15}, IN_RANGE),
        (SIZE, {"low": -30, "mid": -26, "high": -24}, WRONG),
        (SIZE, {}, MISSED),
        (NONE, {}, RIGHTLY_NONE),
        (NONE, {"mid": 1}, MADE_UP),
    ],
)
def test_each_kind_of_result(question, given, result):
    assert score.score(question, given, -20).result == result


def test_the_key_is_the_one_sealed_before_the_research():
    sealed = (score.HERE / "key.sha256").read_text().strip()
    assert hashlib.sha256(score.KEY.read_bytes()).hexdigest() == sealed


def test_the_published_result():
    scored = score.results()
    assert [one.result for one in scored].count(RIGHT) == 6
    assert sum(one.in_range for one in scored) == 7
    assert [one.result for one in scored].count(RIGHTLY_NONE) == 4


def test_a_gap_in_a_state_is_refused():
    rows = [("s", "PA", "2020-01-01", 10), ("s", "PA", "2020-02-01", 12)]
    table = pd.DataFrame(rows, columns=["series", "region", "period", "value"])
    table["period"] = pd.to_datetime(table["period"])
    question = Question("c", "?", "percent", True, "", "s", "", date(2020, 1, 1), date(2020, 2, 1))

    assert key.truth(question, table) == pytest.approx(20)
    extra = pd.concat([table, table.head(1).assign(region="OH")])
    with pytest.raises(ValueError, match="same states"):
        key.truth(question, extra)


def test_every_quote_is_long_enough_to_check():
    passages = [
        one.passage for _, cited in [*score.cited(), *score.cited_before()] for one in cited.sources
    ]
    assert passages and all(quoted(passage, passage) for passage in passages)


def monthly(values) -> pd.DataFrame:
    months = pd.date_range("2015-01-01", periods=len(values), freq="MS")
    return pd.DataFrame(
        {"series": "snap_households", "region": "PA", "period": months, "value": values}
    )


def test_the_base_before_an_event_ignores_later_figures():
    event = before.Event("e", "", "", "snap_households", date(2018, 1, 1), date(2018, 12, 1), "PA")
    table = monthly([1000.0 + n % 12 for n in range(48)])
    changed = table.assign(
        value=table["value"].where(table["period"] < pd.Timestamp("2017-12-01"), 5000.0)
    )

    first, second = (before.base_and_actual(event, one) for one in (table, changed))
    assert first["base"] == second["base"]
    assert (first["actual"], second["actual"]) == (1011, 5000)


def test_an_estimate_is_the_median_and_the_widest_range():
    sources = [{"mid": -9, "low": -13, "high": -5}, {"mid": -17}, {"mid": -20}]
    assert before.combine(sources) == (-20, -17, -5)
    assert before.combine([]) == (None, None, None)


def test_a_source_from_after_the_event_is_refused(tmp_path):
    late = before.ESTIMATES.read_text().replace("published = 2015-01-07", "published = 2016-03-18")
    (tmp_path / "late.toml").write_text(late)
    with pytest.raises(ValueError, match="time-limit-2016: a source is from after"):
        before.compare(estimates=tmp_path / "late.toml")


def test_the_published_result_before_events():
    sealed = (score.HERE / "before.sha256").read_text().strip()
    assert hashlib.sha256(before.KEY.read_bytes()).hexdigest() == sealed
    compared = before.compare()
    assert sum(one.miss_with < one.miss_without for one in compared) == 8
    assert sum(one.in_range for one in compared) == 3
    assert sum(one.miss_without for one in compared) / 9 == pytest.approx(19.5, abs=0.05)
    assert sum(one.miss_with for one in compared) / 9 == pytest.approx(12.9, abs=0.05)


def test_a_scanned_document_is_reported_as_unreadable():
    import io

    from pypdf import PdfWriter

    from forecaster.assumptions import check_sources

    writer, file = PdfWriter(), io.BytesIO()
    writer.add_blank_page(200, 200)
    writer.write(file)
    with pytest.raises(ValueError, match="scanned document"):
        check_sources.page_text(file.getvalue(), "application/pdf")
