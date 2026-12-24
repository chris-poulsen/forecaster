import pandas as pd
import pytest

from forecaster.outcomes import snap

SHEET = [
    ["National Data Bank", None],
    ["Connecticut", None],
    ["Oct 2018", 217619.0],
    ["Jan 2019 /2", 215132],
    ["Feb 2019 /2", 19891],
    ["Mar 2019", "--"],
    ["Total", 197760.75],
    ["Apr 2019", 1],
    ["Guam", None],
    ["Oct 2018", 15000],
    ["Footnotes:", None],
]


def test_rows_belong_to_the_state_named_above_them():
    table = snap.parse(snap.parse_rows(SHEET))

    assert list(table["region"]) == ["CT", "CT", "GU"]
    assert list(table["month"]) == [pd.Timestamp(m) for m in ("2018-10", "2019-01", "2018-10")]
    assert list(table["value"]) == [217619, 215132, 15000]


def test_a_month_listed_twice_is_rejected():
    with pytest.raises(ValueError, match="more than one row"):
        snap.parse(snap.parse_rows([["Guam"], ["Oct 2018", 1], ["Oct 2018", 2]]))


def test_history_file_is_found_under_its_current_name():
    page = '<a href="/sites/default/files/resource-files/snap-zip-fy69tocurrent-13.zip">'

    assert snap.zip_url(page).startswith("https://www.fna.usda.gov/sites/")
    with pytest.raises(ValueError, match="no longer links"):
        snap.zip_url("<p>moved</p>")
