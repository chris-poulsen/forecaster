"""The accuracy test of research. Figures in the unit tests here are made up."""

import hashlib
from datetime import date

import pandas as pd
import pytest

from forecaster.assumptions.accuracy import key, score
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
    passages = [one.passage for _, cited in score.cited() for one in cited.sources]
    assert passages and all(quoted(passage, passage) for passage in passages)
