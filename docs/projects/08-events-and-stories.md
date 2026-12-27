# 8. Events and stories

**Status:** In progress. Four stories drafted, ready to review in the app
([milestone 3](https://github.com/chris-poulsen/forecaster/milestone/3))

## What

Turn news and official records into dated events, group related events into stories with phases,
and find out whether those stories improve a forecast.

- **Report:** one article or official record.
- **Event:** one thing that happened. Many reports can describe it.
- **Story:** related events over time, such as COVID-19. It moves through phases: emerging,
  escalating, sustained, easing and dormant. A phase can come back.
- **Channel:** how a story reaches a data series, with a direction and a lag, such as job losses
  raising SNAP.

## Why

SNAP households rose 18% from February to June 2020, and no model in
[project 7](07-forecast-snap.md) coped with those years. Stories could explain such changes to a
reader, and may help a forecast. The same format should later work for series and events that
users upload.

## What happened

**26 December 2026, design and a first look at the data
([#36](https://github.com/chris-poulsen/forecaster/issues/36)).** News sources and their terms
were checked ([data sources](../data-sources.md#news)), and the structure was set in
[decision 6](../decisions/0006-events-stories-and-phases.md). A sample of GDELT, a free news
index, showed that:

- **News attention is not impact.** COVID was in 49% of sampled articles in April 2020 and 0.4% in
  December 2023, when SNAP households were still 16% above February 2020. This does not show that
  COVID alone kept them high, because benefit rules and prices changed too.
- **Coverage shows that something changed, not what.** On sampled days, Iran's share of recorded
  events rose from 0.7% in December 2025 to 8% in March 2026. The share of those events that GDELT
  marks as conflict barely moved, so it cannot set a phase by itself.
- **Headlines start in late September 2019.** Earlier files have topics and links only.

The COVID figures come from 208 files, two every 14 days, and the Iran figures from one day every
14 days. They are samples, not full counts.

**26 December 2026, approvals agreed.** AI drafts stories, because reading everything by hand would
be too much for one person. There are two approvals, both in the app: a reviewer confirms that a
story is logical, and later each user confirms which stories and types of event their own forecast
uses. Users can also add events they expect in the future.

**26 December 2026, single events.** FEMA declarations will count as events like any other. There are
994 since 2019, counting each state separately. One incident, COVID-19, accounts for 56 of them and
belongs in that story. Most of the rest, including 423 fires, need no story.

**26 December 2026, format and first draft
([#37](https://github.com/chris-poulsen/forecaster/issues/37)).** Stories now have a format, fixed
rules for phases and a page in the app. AI drafted COVID-19 from official records: 36 events and 13
phases, from January 2020 to May 2023.

- **Phases do not use the future.** A test rebuilds them for every day from 2020 to August 2023
  and rewrites everything that was not yet public. Nothing changes.
- **Hindsight remains in the choice.** The story and its events were picked in 2026, by an AI that
  knows how it ended. The waiting times in the rules (60 days to confirm or settle, a year to fade)
  were guessed while drafting this one story. The next stories will show whether they hold.
- **A phase says that things changed, not by how much.** Case counts are figures, so they are not
  events, and none are loaded.

**26 December 2026, three more drafts
([#38](https://github.com/chris-poulsen/forecaster/issues/38)).** AI drafted the 2025 SNAP law,
inflation since 2021 and government shutdowns, using the phase rules unchanged. The Stories page now
shows every story under one SNAP chart. What we learned about the rules:

- **They fit shutdowns well**, which start and end on known days. They cannot tell a lapse that
  stops SNAP from one that does not.
- **They follow decisions, not effects.** The SNAP law reads as easing from February to September
  2026, while SNAP households kept falling. For laws, the dates that rules start may be the better
  input to a forecast.
- **They run late for inflation**, because price figures are data and only the Federal Reserve's
  decisions count as events.
- **One clarification.** Court orders that are temporary or cover part of a policy are not binding,
  so one alone does not change a phase. This changes nothing in COVID-19.

Two entries were added to the SNAP rule list: waivers restored in February 2026, and the farm law
signed on 23 December 2026, which moves the state share of benefits from October 2027 to October
2029.

**26 December 2026, approvals in the app
([#43](https://github.com/chris-poulsen/forecaster/issues/43)).** The Stories page lists what is
waiting, with stories still under way first. A reviewer can approve several at once with a name and
a comment, and undo any approval. Each decision is a new row, so nothing is overwritten. A change
of phase asks for a new review.

## Where it stands

AI drafts the first four stories from official records, so that we learn whether stories help before
collecting news.

| Task | State |
| --- | --- |
| [#36](https://github.com/chris-poulsen/forecaster/issues/36) Agree the design | Done |
| [#37](https://github.com/chris-poulsen/forecaster/issues/37) Format for events, stories and phases | Done |
| [#38](https://github.com/chris-poulsen/forecaster/issues/38) First stories, drafted by AI and approved in the app | All four drafted, waiting for approval |
| [#43](https://github.com/chris-poulsen/forecaster/issues/43) Review stories in the app | Built. The deployed app needs write access to one table |
| [#39](https://github.com/chris-poulsen/forecaster/issues/39) Test on the SNAP forecast | Not started |
| [#40](https://github.com/chris-poulsen/forecaster/issues/40) Try GDELT on one week of news | Not started |

Stories in the app, daily updates and uploaded events come later, and depend on those results.
