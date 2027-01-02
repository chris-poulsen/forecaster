import pandas as pd
import pytest

from forecaster.series import saipe

HEADER = ["State FIPS Code", "County FIPS Code", "Postal Code", "Name",
          "Poverty Estimate, All Ages", "Poverty Percent, All Ages"]  # fmt: skip


def sheet(*rows: list) -> pd.DataFrame:
    return pd.DataFrame([["A title", None, None, None, None, None], HEADER, *rows])


def test_state_and_county_rows_are_read():
    table = saipe.parse_year(
        sheet(
            ["00", "000", "US", "United States", "900", "12.1"],
            ["06", "0", "CA", "California", "500", "11.9"],
            ["6", "37", "CA", "Los Angeles County", "200", "13.0"],
            ["06", "999", "CA", "No such county", "1", "1"],
            ["06", "029", "CA", "Kern County", ".", "."],
            ["Source: Census", None, None, None, None, None],
        ),
        2024,
    )
    states = saipe.states(table)
    assert set(states["region"]) == {"CA"} and len(states) == 2
    counties = saipe.counties(table)
    assert set(counties["region"]) == {"06037"}
    assert counties.set_index("series")["value"]["poverty_rate"] == 13.0


def test_headings_from_2010_are_understood():
    old = sheet(["06", "037", "CA", "Los Angeles County", "200", "13.0"])
    old.iloc[1] = ["State FIPS", "County FIPS", "Postal", "Name",
                   "Poverty Estimate All Ages", "Poverty Percent All Ages"]  # fmt: skip
    assert len(saipe.parse_year(old, 2010)) == 2


def test_a_sheet_without_the_columns_is_refused():
    with pytest.raises(ValueError, match="poverty columns"):
        saipe.parse_year(pd.DataFrame([["State FIPS Code", "x"]]), 2024)
