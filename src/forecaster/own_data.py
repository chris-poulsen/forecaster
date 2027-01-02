"""Figures that a person brings: read a spreadsheet, check it, forecast it and save it to a file.

Nothing here stores, sends or logs what was brought. The forecast goes back to the person as a
file, which holds their figures and every version. Figures must be totals or averages, never
records about people, so a file that looks like records is refused.
"""

import io
import json
import re
import zipfile
from dataclasses import dataclass, field
from datetime import date, timedelta

import numpy as np
import pandas as pd

from forecaster import areas, causes, own_events, season
from forecaster.causes import Cause
from forecaster.own_events import Effect, Event
from forecaster.states import STATES

MOST_BYTES = 5_000_000
MOST_UNPACKED = 100_000_000
MOST_ROWS = 50_000
MOST_COLUMNS = 50
MOST_VERSIONS = 200
MOST_EVENTS = 100
MOST_CAUSES = 5
"""Public series tested at once. With more, one is likely to look useful by luck."""
FEWEST = 8
"""Periods needed to forecast at all."""
MOSTLY = 0.9
"""Share of a column's cells that must be dates, or numbers, for it to count as such."""
AHEAD = {
    "week": {"3 months": 13, "6 months": 26, "1 year": 52},
    "month": {"3 months": 3, "6 months": 6, "1 year": 12},
    "quarter": {"1 year": 4, "2 years": 8},
}
TOTAL, AVERAGE = "total", "average"
FORMAT = "forecaster-own-numbers"
AREA = "yours"

PERSONAL = re.compile(
    r"^name$|(first|last|full|client|patient|guest|student|member|participant|person|customer|"
    r"volunteer|donor)s?[\s_-]*(name|id)\b|surname|e-?mail|phone|\bssn\b|social[\s_-]*security|"
    r"birth|\bdob\b|address",
    re.IGNORECASE,
)
PERSONAL_CELL = re.compile(
    r"^\s*([^@\s]+@[^@\s]+\.\w+|\d{3}-\d{2}-\d{4}|\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4})\s*$"
)
SLASHED = re.compile(r"^\s*(\d{1,2})[/.-](\d{1,2})[/.-](\d{2}|\d{4})\b")


class Problem(ValueError):
    """Something wrong with a file, worded for the person who brought it."""


def read_table(content: bytes, name: str) -> pd.DataFrame:
    """Return the first sheet of a CSV or Excel file, or raise Problem."""
    if len(content) > MOST_BYTES:
        raise Problem("This file is over 5 MB. Upload totals for each week or month instead.")
    try:
        if name.lower().endswith(".xlsx"):
            with zipfile.ZipFile(io.BytesIO(content)) as packed:
                if sum(item.file_size for item in packed.infolist()) > MOST_UNPACKED:
                    raise Problem("This spreadsheet is too large to open.")
            table = pd.read_excel(io.BytesIO(content), nrows=MOST_ROWS + 1)
        else:
            try:
                text = content.decode("utf-8-sig")
            except UnicodeDecodeError:
                text = content.decode("cp1252")
            table = pd.read_csv(
                io.StringIO(text),
                sep=None,
                engine="python",
                dtype=str,
                nrows=MOST_ROWS + 1,
                index_col=False,
            )
    except Problem:
        raise
    except Exception:
        # The original message can quote the file, so it is left out.
        raise Problem(
            "This file could not be read. Save it as CSV or .xlsx and try again."
        ) from None
    table = table.dropna(how="all").dropna(how="all", axis=1)
    table.columns = [str(column).strip() for column in table.columns]
    if len(table) > MOST_ROWS or len(table.columns) > MOST_COLUMNS:
        raise Problem("This file has too many rows or columns. Upload totals instead.")
    if table.empty or not table.columns.is_unique:
        raise Problem("The file needs rows of figures under column names that differ.")
    refuse_records(table)
    return table


def refuse_records(table: pd.DataFrame) -> None:
    """Raise Problem if the table looks like records about people."""
    for column in table.columns:
        cells = table[column].dropna().astype(str)
        found = cells.str.match(PERSONAL_CELL).mean() if len(cells) else 0
        if PERSONAL.search(column) or found > 0.2:
            raise Problem(
                "This file looks like records about people, so it was not used. Upload only "
                "totals, such as meals served each week, with no names or contact details."
            )


def _text(cells: pd.Series) -> pd.Series:
    text = cells.astype("string").str.strip()
    return text.mask(text == "")


def as_numbers(cells: pd.Series) -> pd.Series:
    """Return a column as numbers. Cells that are not numbers become missing."""
    if pd.api.types.is_datetime64_any_dtype(cells):
        return pd.Series(np.nan, index=cells.index)
    text = _text(cells).str.replace(r"[$,\s%]", "", regex=True)
    text = text.str.replace(r"^\((.*)\)$", r"-\1", regex=True)
    numbers = pd.to_numeric(text, errors="coerce").astype(float)
    return numbers.where(np.isfinite(numbers))


def day_first(cells: pd.Series) -> bool | None:
    """Say whether 03/04 means 3 April. None if the column could be read either way."""
    if pd.api.types.is_datetime64_any_dtype(cells):
        return False
    parts = _text(cells).str.extract(SLASHED).dropna()
    if parts.empty:
        return False
    if (parts[0].astype(int) > 12).any():
        return True
    return False if (parts[1].astype(int) > 12).any() else None


def as_dates(cells: pd.Series, days_first: bool = False) -> pd.Series:
    """Return a column as dates. Cells that are not dates become missing."""
    if pd.api.types.is_datetime64_any_dtype(cells):
        dates = pd.to_datetime(cells)
    else:
        text = _text(cells)
        # A plain number such as 1200 would be read as a year, unless it is written as 20240131.
        plain = pd.to_numeric(text, errors="coerce").notna()
        text = text.mask(plain & ~text.str.fullmatch(r"(19|20)\d{6}").fillna(False))
        slashed = text.str.match(SLASHED).fillna(False)
        dates = pd.to_datetime(text.mask(slashed), errors="coerce", format="mixed", utc=True)
        others = pd.to_datetime(
            text.where(slashed), errors="coerce", format="mixed", dayfirst=days_first, utc=True
        )
        dates = dates.fillna(others)
    if dates.dt.tz is not None:
        dates = dates.dt.tz_localize(None)
    return dates.where(dates.dt.year.between(1900, 2100)).dt.normalize()


def columns(table: pd.DataFrame) -> tuple[list[str], list[str]]:
    """Return the columns that hold dates and those that hold numbers."""
    dates, numbers = [], []
    for column in table.columns:
        cells = table[column]
        filled = _text(cells).notna().sum()
        if as_dates(cells, bool(day_first(cells))).notna().sum() >= MOSTLY * filled:
            dates.append(column)
        elif as_numbers(cells).notna().sum() >= MOSTLY * filled:
            numbers.append(column)
    if not dates:
        raise Problem("No column of dates was found. Each row needs a date, such as 2026-01-31.")
    if not numbers:
        raise Problem("No column of numbers was found beside the dates.")
    return dates, numbers


@dataclass(frozen=True)
class Figures:
    """One checked series, ready to forecast."""

    history: pd.Series
    """Indexed by the first day of each week, month or quarter. A gap is a missing value."""
    frequency: str
    kind: str
    notices: tuple[str, ...] = ()


def _frequency(dates: pd.DatetimeIndex) -> tuple[str, bool]:
    """Return how often the figures come, and whether they are daily and need adding up."""
    if len(dates) < 2:
        raise Problem("The file needs more than one date.")
    gap = np.median(np.diff(dates).astype("timedelta64[D]").astype(int))
    for most, frequency in ((4, "week"), (10, "week"), (45, "month"), (135, "quarter")):
        if gap <= most:
            return frequency, most == 4
    raise Problem("The figures need to be daily, weekly, monthly or quarterly.")


def _starts(dates: pd.Series, frequency: str) -> pd.Series:
    if frequency == "week":
        return dates - pd.to_timedelta(dates.dt.day_of_week, unit="D")
    return dates.dt.to_period("M" if frequency == "month" else "Q").dt.start_time


def _count(number: int, word: str) -> str:
    return f"{number:,} {word}{'s' * (number != 1)}"


def check(
    table: pd.DataFrame,
    date_column: str,
    number_column: str,
    kind: str,
    today: date,
    days_first: bool = False,
) -> Figures:
    """Turn two columns into one figure per week, month or quarter, and say what was changed."""
    notices = []
    rows = pd.DataFrame(
        {
            "date": as_dates(table[date_column], days_first),
            "value": as_numbers(table[number_column]),
        }
    )
    unread = int(rows.isna().any(axis=1).sum())
    rows = rows.dropna()
    if unread:
        notices.append(f"{_count(unread, 'row')} had no readable date or number and was left out.")
    if (rows["value"] < 0).any():
        raise Problem("Some figures are below zero. Only figures of zero or more can be forecast.")
    frequency, daily = _frequency(pd.DatetimeIndex(sorted(set(rows["date"]))))
    rows["period"] = _starts(rows["date"], frequency)

    if daily:
        notices.append(f"Daily figures were made into weekly {kind}s, with weeks from Monday.")
        # A week cut short at either end would look like a fall.
        weekdays = rows.drop_duplicates("date")["date"].dt.day_of_week.value_counts()
        usual = weekdays.index[weekdays >= weekdays.max() / 2]
        for week, ends in (
            (rows["period"].max(), rows["date"].max().weekday() < max(usual)),
            (rows["period"].min(), rows["date"].min().weekday() > min(usual)),
        ):
            if ends:
                rows = rows[rows["period"] != week]
                notices.append(f"The week of {week:%-d %B %Y} is incomplete and was left out.")
    elif rows.duplicated("period").any():
        done = "added up" if kind == TOTAL else "averaged"
        notices.append(f"Some rows fall in the same {frequency}. They were {done}.")

    after = {"week": pd.DateOffset(weeks=1), "month": pd.DateOffset(months=1)}
    ends = rows["period"] + after.get(frequency, pd.DateOffset(months=3))
    if (ends > pd.Timestamp(today)).any():
        rows = rows[ends <= pd.Timestamp(today)]
        notices.append(f"Figures for a {frequency} that is not over yet were left out.")

    grouped = rows.groupby("period")["value"]
    history = grouped.sum() if kind == TOTAL else grouped.mean()
    if len(history) < FEWEST:
        raise Problem(
            f"The file has {_count(len(history), f'complete {frequency}')}. At least {FEWEST} are "
            "needed, and two years or more give a much better forecast."
        )
    history = history.asfreq(season.STEP[frequency]).rename("value")
    gaps = int(history.isna().sum())
    if gaps:
        verb = "is" if gaps == 1 else "are"
        notices.append(
            f"{_count(gaps, frequency)} {verb} missing. The figure before is used. If nothing "
            "happened then, put a 0 in the file."
        )
    if gaps > len(history) / 2:
        raise Problem(f"More than half of the {frequency}s between the first and last are missing.")
    return Figures(history, frequency, kind, tuple(notices))


@dataclass(frozen=True)
class Version:
    """One forecast and the figures it was made from."""

    made: date
    frequency: str
    kind: str
    figures: pd.Series
    values: pd.DataFrame
    """``low``, ``mid`` and ``high`` by period. No range if the history was too short."""
    method: str
    description: str
    events: tuple[Event, ...] = ()
    effects: tuple[Effect, ...] = ()
    without: pd.Series | None = None
    """The estimate without the coming plans, if any of them count."""
    state: str | None = None
    """Where the figures are from, if public series were tested."""
    causes: tuple[Cause, ...] = ()


@dataclass(frozen=True)
class Plan:
    """What the person's file holds: a name and every version, oldest first."""

    name: str
    versions: tuple[Version, ...] = field(default_factory=tuple)
    area: str | None = None
    """The code of the state, county or city the figures are about, if the person said."""


def forecast(
    figures: Figures,
    steps: int,
    today: date,
    events: tuple[Event, ...] = (),
    state: str | None = None,
    public: dict[str, pd.Series] | None = None,
) -> Version:
    """Forecast checked figures. ``public`` holds public series for ``state`` to test."""
    found = own_events.forecast(figures.history.ffill(), figures.frequency, steps, events, public)
    changed = not np.allclose(found.values["mid"], found.without)
    description = found.result.describe()
    if any(effect.past and effect.counts for effect in found.effects):
        description += (
            " Past plans were first taken out of the figures, so this miss is apart from them."
        )
    return Version(
        today,
        figures.frequency,
        figures.kind,
        figures.history,
        found.values,
        found.result.method.id,
        description,
        tuple(events),
        found.effects,
        found.without if changed else None,
        state if public else None,
        found.causes,
    )


def replan(
    plan: Plan,
    events: tuple[Event, ...],
    today: date,
    state: str | None = None,
    public: dict[str, pd.Series] | None = None,
) -> Plan:
    """Forecast the latest figures again with these plans and public series.

    It replaces a version made today, so that trying out plans does not fill the list.
    """
    last = plan.versions[-1]
    figures = Figures(last.figures, last.frequency, last.kind)
    version = forecast(figures, len(last.values), today, events, state, public)
    kept = plan.versions[:-1] if last.made == today else plan.versions
    return Plan(plan.name, (*kept, version)[-MOST_VERSIONS:], plan.area)


EVENT_COLUMNS = ("Plan", "First day", "Last day", "Your guess (%)")


def events_table(events: tuple[Event, ...]) -> pd.DataFrame:
    """Return the plans as a table to edit. ``read_events`` reads it back."""
    rows = [
        (e.kind, e.start, e.end, None if e.guess is None else round(e.guess * 100, 1))
        for e in events
    ]
    table = pd.DataFrame(rows, columns=list(EVENT_COLUMNS))
    return table.astype({EVENT_COLUMNS[0]: "string", EVENT_COLUMNS[3]: "float64"}).assign(
        **{name: pd.to_datetime(table[name]) for name in EVENT_COLUMNS[1:3]}
    )


def read_events(table: pd.DataFrame) -> tuple[Event, ...]:
    """Check an edited table of plans. Empty rows are skipped."""
    events = []
    for row in table.itertuples(index=False):
        kind, start, end, guess = (None if pd.isna(cell) else cell for cell in row)
        kind = _event_kind(str(kind)) if kind is not None else ""
        if not kind and start is None and end is None and guess is None:
            continue
        if not kind or start is None:
            raise Problem("Each plan needs a name and a first day.")
        start = pd.Timestamp(start).date()
        end = start if end is None else pd.Timestamp(end).date()
        events.append(_event(kind, start, end, None if guess is None else guess / 100))
    if len(events) > MOST_EVENTS:
        raise Problem(f"List up to {MOST_EVENTS} plans.")
    return tuple(sorted(events, key=lambda event: (event.start, event.key)))


def _event_kind(text: str) -> str:
    if PERSONAL_CELL.match(text):
        raise Problem("A plan's name looks like contact details. Use a kind, such as Flyer.")
    return re.sub(r"[^\w\s,.'&+-]", "", text).strip()[:60]


def _event(kind: str, start: date, end: date, guess: float | None) -> Event:
    if end < start:
        raise Problem(f"{kind} ends before it starts.")
    if (end - start).days > 366:
        raise Problem(f"{kind} lasts over a year. List it as shorter plans.")
    if guess is not None and not -1 <= guess <= 5:
        raise Problem("A guess can be from -100% to 500%.")
    return Event(kind, start, end, guess)


def _plain(value: float | None) -> float | None:
    return None if value is None or pd.isna(value) else round(float(value), 6)


def to_file(plan: Plan) -> str:
    """Return the plan as text to save. ``from_file`` reads it back."""
    versions = [
        {
            "made": version.made.isoformat(),
            "frequency": version.frequency,
            "kind": version.kind,
            "method": version.method,
            "description": version.description,
            "figures": [[f"{p:%Y-%m-%d}", _plain(v)] for p, v in version.figures.items()],
            "plans": [
                [e.kind, e.start.isoformat(), e.end.isoformat(), _plain(e.guess)]
                for e in version.events
            ],
            "effects": [
                [e.kind, e.basis, e.past, _plain(e.size), _plain(e.low), _plain(e.high)]
                for e in version.effects
            ],
            "state": version.state,
            "causes": [
                [c.series, c.verdict, _plain(c.before), _plain(c.after), c.tests, _plain(c.effect)]
                for c in version.causes
            ],
            "without": None
            if version.without is None
            else [[f"{p:%Y-%m-%d}", _plain(v)] for p, v in version.without.items()],
            "forecast": [
                [f"{row.Index:%Y-%m-%d}", _plain(row.low), _plain(row.mid), _plain(row.high)]
                for row in version.values.itertuples()
            ],
        }
        for version in plan.versions
    ]
    saved = {"format": FORMAT, "version": 1, "name": plan.name, "versions": versions}
    if plan.area:
        saved["area"] = plan.area
    return json.dumps(saved)


def _table(rows: list, names: list[str], frequency: str) -> pd.DataFrame:
    """Rebuild a table by period, or raise ValueError."""
    if not 1 <= len(rows) <= MOST_ROWS:
        raise ValueError("size")
    index = pd.DatetimeIndex([pd.Timestamp(row[0]) for row in rows], name="period")
    cells = [[np.nan if cell is None else float(cell) for cell in row[1:]] for row in rows]
    table = pd.DataFrame(cells, index=index, columns=names, dtype=float)
    if np.isinf(table.to_numpy()).any() or (table < 0).any(axis=None):
        raise ValueError("figures")
    expected = pd.date_range(index[0], periods=len(index), freq=season.STEP[frequency])
    if not index.equals(expected):
        raise ValueError("dates")
    return table


def from_file(content: bytes) -> Plan:
    """Read a plan saved by ``to_file``. It may have been edited, so every part is checked."""
    if len(content) > MOST_BYTES:
        raise Problem("This file is over 5 MB.")
    try:
        saved = json.loads(content.decode("utf-8"))
        if saved["format"] != FORMAT or saved["version"] != 1:
            raise ValueError("format")
        if not 1 <= len(saved["versions"]) <= MOST_VERSIONS:
            raise ValueError("versions")
        versions = []
        for item in saved["versions"]:
            frequency, kind = item["frequency"], item["kind"]
            if frequency not in AHEAD or kind not in (TOTAL, AVERAGE):
                raise ValueError("kind")
            values = _table(item["forecast"], ["low", "mid", "high"], frequency)
            if values["mid"].isna().any():
                raise ValueError("forecast")
            without = item.get("without")
            if without is not None:
                without = _table(without, ["without"], frequency)["without"]
                if not without.index.equals(values.index) or without.isna().any():
                    raise ValueError("without")
            # A file saved before plans were added has none.
            events, effects = item.get("plans", []), item.get("effects", [])
            if len(events) > MOST_EVENTS or len(effects) > 2 * MOST_EVENTS:
                raise ValueError("plans")
            state, tested = item.get("state"), item.get("causes", [])
            if (state is not None and state not in STATES) or len(tested) > MOST_CAUSES:
                raise ValueError("causes")
            if tested and state is None:
                raise ValueError("state")
            versions.append(
                Version(
                    date.fromisoformat(item["made"]),
                    frequency,
                    kind,
                    _table(item["figures"], ["value"], frequency)["value"],
                    values,
                    str(item["method"])[:50],
                    re.sub(r"[^\w\s.,:%'-]", "", str(item["description"]))[:2000],
                    tuple(
                        _event(
                            _event_kind(str(kind)) or "Plan",
                            date.fromisoformat(start),
                            date.fromisoformat(end),
                            None if guess is None else float(guess),
                        )
                        for kind, start, end, guess in events
                    ),
                    tuple(_saved_effect(*effect) for effect in effects),
                    without,
                    state,
                    tuple(_saved_cause(*cause) for cause in tested),
                )
            )
        area = saved.get("area")
        if area is not None and areas.level_of(area) == areas.REGION:
            raise ValueError("area")
        return Plan(clean_name(str(saved["name"])), tuple(versions), area)
    except (ValueError, KeyError, TypeError, IndexError, AttributeError, RecursionError):
        raise Problem("This is not a forecast file saved from this page.") from None


def _saved_effect(kind, basis, past, *sizes) -> Effect:
    size, low, high = (float(value) for value in sizes)
    if basis not in own_events.BASES or not np.isfinite([size, low, high]).all():
        raise ValueError("effect")
    return Effect(_event_kind(str(kind)) or "Plan", basis, int(past), size, low, high)


def _saved_cause(series, verdict, before, after, tests, effect) -> Cause:
    before, after, effect = float(before), float(after), float(effect)
    if series not in causes.offered() or verdict not in causes.VERDICTS:
        raise ValueError("cause")
    if not np.isfinite([before, after, effect]).all():
        raise ValueError("cause")
    return Cause(series, verdict, before, after, int(tests), effect)


def clean_name(name: str) -> str:
    """Return a short name with nothing that could be read as formatting or a link."""
    return re.sub(r"[^\w\s,.'&+-]", "", name).strip()[:80] or "My numbers"


def example(today: date) -> pd.DataFrame:
    """Return made-up weekly meal sign-ups, for trying the page without a file."""
    monday = pd.Timestamp(today) - pd.Timedelta(days=today.weekday())
    weeks = pd.date_range(end=monday - pd.Timedelta(weeks=1), periods=260, freq="7D")
    chance = np.random.default_rng(12)
    season_ = 1 + 0.18 * np.cos(2 * np.pi * (weeks.day_of_year.to_numpy() - 340) / 365)
    level = 400 * np.exp(np.cumsum(chance.normal(0.001, 0.015, len(weeks))))
    lifted = np.ones(len(weeks))
    for event in example_events(today):
        lifted *= 1 + 0.2 * own_events.share(event, weeks, "week")
    meals = chance.poisson(level * season_ * lifted)
    return pd.DataFrame({"Week starting": weeks.strftime("%Y-%m-%d"), "Meal sign-ups": meals})


def example_events(today: date) -> tuple[Event, ...]:
    """Return the example's made-up flyer campaigns, four past and one to come."""
    monday = today - timedelta(days=today.weekday())
    starts = [monday + timedelta(weeks=weeks) for weeks in (-140, -103, -64, -27, 6)]
    return tuple(Event("Flyer campaign", start, start + timedelta(days=20)) for start in starts)
