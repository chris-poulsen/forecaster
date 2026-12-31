"""Shape the stored tables into what the app shows. No Streamlit code belongs here."""

from collections.abc import Iterable

import pandas as pd

from forecaster.events import fema, policy, rules
from forecaster.stories import Story, StoryEvent
from forecaster.stories.story import from_policy

ALL_STATES = "US"
EXTRA_COLUMNS = ["declarationTitle"]
DECLARATION_COLUMNS = fema.COLUMNS + EXTRA_COLUMNS
DISASTERS = "disasters and weather"
RULE_KINDS = {
    "final": "New rule",
    "proposed": "Proposed rule",
    "withdrawn": "Rule withdrawn",
    "delayed": "Rule delayed",
}
FEMA_PAGE = "https://www.fema.gov/disaster/declarations"


def total_series(table: pd.DataFrame, state: str, period: str) -> pd.Series:
    """Return one state's values by ``period`` ("week" or "month"), or the national total.

    States report at different speeds, so the total for ``ALL_STATES`` stops at the last
    period that has as many states as usual. Otherwise a missing state would look like a fall.
    """
    if state != ALL_STATES:
        rows = table[table["region"] == state]
        return rows.set_index(period)["value"].sort_index()
    totals = table.groupby(period)["value"].agg(["sum", "count"]).sort_index()
    usual = totals["count"].iloc[-9:-1].median() if len(totals) > 1 else 0
    while len(totals) > 1 and totals["count"].iloc[-1] < usual * 0.97:
        totals = totals.iloc[:-1]
    return totals["sum"].rename("value")


def change(series: pd.Series, back: pd.DateOffset) -> float | None:
    """Return the latest value's change from the value ``back`` earlier, as a fraction."""
    if series.empty:
        return None
    earlier = series.index[-1] - back
    if earlier not in series.index:
        return None
    return float(series.iloc[-1] / series[earlier] - 1)


def event_ledger(declarations: pd.DataFrame) -> pd.DataFrame:
    """Return one row per incident and state, newest first."""
    events = fema.parse(declarations)
    groups = declarations.groupby(["incidentId", "state"])
    details = {}
    for (incident, state), rows in groups:
        main = rows.assign(
            priority=rows["declarationType"].map(fema.TYPE_PRIORITY).fillna(3)
        ).sort_values(["priority", "declarationDate"])
        statewide = (
            (rows["designatedArea"] == "Statewide") & (rows["declarationType"] != "FM")
        ).any()
        details[f"fema-{incident}-{state}"] = (
            main["declarationTitle"].iloc[0].title(),
            None if statewide else rows["placeCode"].nunique(),
            pd.Timestamp(rows["declarationDate"].min()[:10]),
        )
    ledger = pd.DataFrame(
        [
            (
                pd.Timestamp(e.start),
                e.region,
                *details[e.id],
                e.category.replace("_", " ").title(),
                e.id.split("-")[1],
            )
            for e in events
        ],
        columns=["began", "state", "title", "counties", "declared", "type", "incident"],
    )
    ledger["counties"] = ledger["counties"].astype("Int64")
    return ledger.sort_values("began", ascending=False, ignore_index=True)


def replacements(changes: Iterable[policy.PolicyChange]) -> dict[str, str]:
    """Say, by the id of each rule change that was replaced, what date holds now."""
    changes = list(changes)
    now = {change.replaces: change for change in changes if change.replaces}

    def last(change: policy.PolicyChange) -> policy.PolicyChange:
        # A date can be moved more than once.
        return last(now[change.id]) if change.id in now else change

    return {
        change.id: f"Replaced, now {last(change).starts:%-d %b %Y}"
        for change in changes
        if change.id in now
    }


def all_events(
    declarations: pd.DataFrame,
    stories: Iterable[Story],
    changes: Iterable[policy.PolicyChange],
    federal: Iterable[rules.Rule] = (),
) -> pd.DataFrame:
    """Return every event the project holds, newest first, with the stories each belongs to.

    ``declarations`` comes from ``event_ledger``. An event in several stories, or in a story and
    the list of SNAP rule changes, is one row. ``status`` says which were replaced before they
    began. A federal rule that another event links to is left out, because that event describes it.
    """
    stories, changes = list(stories), list(changes)
    replaced = replacements(changes)
    titles = {story.id: story.title for story in stories}
    single: dict[str, StoryEvent] = {change.id: from_policy(change) for change in changes}
    member_of: dict[str, list[str]] = {}
    for story in stories:
        for event in story.events:
            # Only rule changes share their ids between stories.
            key = event.id if event.id in single else f"{story.id}/{event.id}"
            single.setdefault(key, event)
            member_of.setdefault(key, []).append(titles[story.id])
    dated = pd.DataFrame(
        [
            {
                "began": pd.Timestamp(event.starts),
                "known": pd.Timestamp(event.known),
                "state": event.region,
                "title": event.title,
                "status": replaced.get(key, ""),
                "type": event.category.capitalize(),
                "source": event.reports[0].publisher,
                "link": event.reports[0].url,
                "story": member_of.get(key, []),
            }
            for key, event in single.items()
        ],
        columns=["began", "known", "state", "title", "status", "type", "source", "link", "story"],
    )
    links = {report.url.rstrip("/") for event in single.values() for report in event.reports}
    published = pd.DataFrame(
        [
            {
                "began": pd.Timestamp(rule.starts),
                "known": pd.Timestamp(rule.published),
                "state": ALL_STATES,
                "title": f"{RULE_KINDS[rule.kind]}: {rule.title}",
                "status": "",
                "type": "Benefit rules",
                "source": "Federal Register",
                "link": rule.link,
                "story": [],
            }
            for rule in federal
            if not any(rule.id in link for link in links)
        ]
    )
    incidents: dict[str, list[str]] = {}
    for story in stories:
        for incident in story.fema_incidents:
            incidents.setdefault(incident, []).append(story.title)
    disasters = declarations.assign(
        known=declarations["declared"],
        type=DISASTERS.capitalize(),
        status="",
        source="FEMA",
        link=FEMA_PAGE,
        story=[incidents.get(incident, []) for incident in declarations["incident"]],
        title=[
            title if kind.lower() in title.lower() else f"{title} ({kind.lower()})"
            for title, kind in zip(declarations["title"], declarations["type"], strict=True)
        ],
    ).drop(columns=["declared", "incident"])
    both = [part for part in (dated, published, disasters) if len(part)]
    ledger = pd.concat(both, ignore_index=True) if both else dated
    return ledger.sort_values("began", ascending=False, kind="stable", ignore_index=True)


def to_come(events: pd.DataFrame, now: pd.Timestamp) -> pd.DataFrame:
    """Return the events that have not begun, soonest first, without those that were replaced."""
    ahead = events[(events["began"] > now) & (events["status"] == "")]
    return ahead.sort_values("began", kind="stable")


def events_by_period(
    events: pd.DataFrame, index: pd.DatetimeIndex, period: str, shown: int = 3
) -> pd.DataFrame:
    """Return ``start`` and a hover ``label`` for each charted period in which events began."""
    if period == "week":
        start = events["began"] - pd.to_timedelta(events["began"].dt.day_of_week, unit="D")
    else:
        start = events["began"].dt.to_period("M").dt.start_time
    rows = []
    for when, group in events[start.isin(index)].groupby(start):
        names = [
            f"{state}: {title}" for state, title in zip(group["state"], group["title"], strict=True)
        ]
        if len(names) > shown:
            names = [*names[:shown], f"and {len(names) - shown} more"]
        rows.append((when, "<br>".join(names)))
    return pd.DataFrame(rows, columns=["start", "label"])
