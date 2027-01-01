"""Labels for the rises and falls of a forecast."""

import pandas as pd

from forecaster import bends, method

SWING = [80, 90, 100, 110, 120, 130, 130, 120, 110, 100, 90, 80]


def months(values, start="2022-01-01") -> pd.Series:
    return pd.Series(values, pd.date_range(start, periods=len(values), freq="MS"), dtype=float)


def test_small_wiggles_do_not_break_a_move():
    line = months([100, 110, 109, 120, 90])

    found = bends.legs(line, least=5)

    assert [(a.month, b.month) for a, b in found] == [(1, 4), (4, 5)]


def test_a_flat_start_is_not_part_of_the_move():
    [(first, last)] = bends.legs(months([100, 100, 100, 130]), least=5)

    assert (first.month, last.month) == (3, 4)


def test_a_seasonal_swing_is_named_as_one():
    history = months(SWING * 4)
    line = months(SWING, "2026-01-01")

    notes = bends.moves(line, history, "month", method.LAST_YEAR)

    assert {note.kind for note in notes} == {bends.SEASON}
    assert [note.title.split()[1] for note in notes] == ["rise", "fall"]


def test_a_repeated_one_off_is_not_called_seasonal():
    history = months([100] * 48)
    line = months([100, 100, 100, 150, 150, 150, 100, 100], "2026-01-01")

    notes = bends.moves(line, history, "month", method.LAST_YEAR)

    assert [note.kind for note in notes] == [bends.REPEAT, bends.REPEAT]
    assert notes[0].title == "Last year's rise, repeated"


def test_a_flat_forecast_has_nothing_to_label():
    history = months([100] * 48)

    assert bends.moves(months([100] * 12, "2026-01-01"), history, "month", "no-change-v1") == []


def test_the_move_into_the_forecast_counts():
    notes = bends.moves(
        months([120] * 6, "2026-01-01"), months([100] * 48), "month", method.LAST_YEAR
    )

    assert [note.at for note in notes] == [pd.Timestamp("2025-12-01")]


def test_a_short_history_still_labels_the_moves():
    line = months([100, 150], "2026-01-01")

    [note] = bends.moves(line, months([100] * 6, "2025-07-01"), "month", method.LAST_YEAR)

    assert note.kind == bends.REPEAT


def test_only_the_largest_moves_are_kept():
    line = months([100, 200, 100, 190, 100, 180, 100, 170, 100], "2026-01-01")

    notes = bends.moves(line, months([], "2025-01-01"), "month", method.LAST_YEAR)

    assert len(notes) == bends.MOST_MOVES


def test_an_old_version_says_its_drop_after_a_year_is_a_fault():
    year = [100 + n for n in range(1, 13)]
    line = months(year + year, "2026-01-01")

    notes = bends.moves(line, months([100] * 48), "month", method.FAULTY_LAST_YEAR)

    assert [note.kind for note in notes] == [bends.REPEAT, bends.FAULT, bends.REPEAT]
    assert notes[1].at == pd.Timestamp("2026-12-01")
