# 8. Events and stories

**Status:** In progress. Four stories approved. A first test found that
their phases do not improve the SNAP forecast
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

**27 December 2026, tested on the SNAP forecast
([#39](https://github.com/chris-poulsen/forecaster/issues/39)).** All four stories were approved
in the app, and then tested. **They made the forecasts worse.** Average percentage error, where lower
is better:

| Forecasts made | No change | No change, with stories | Seasonal baseline | Past growth | Past growth, with stories | Claims | Claims, with stories |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2020 | 8.4 | 8.4 | 11.3 | 10.0 | 10.0 | 17.7 | 17.6 |
| 2021 to 2022 | 5.9 | 9.3 | 10.3 | 8.5 | 14.9 | 11.5 | 16.2 |
| 2023 to June 2025 | 3.7 | 5.1 | 6.2 | 5.1 | 6.8 | 5.3 | 8.1 |
| July 2025 on | 8.6 | 7.5 | 9.6 | 11.0 | 9.5 | 10.8 | 9.4 |
| **2021 on** | **5.4** | 7.1 | 8.3 | 7.4 | 10.2 | 8.6 | 11.2 |

The rules were committed before any result was seen: from 2021, stories had to lower the error, beat
"no change", and gain more than at least 90% of the same stories placed at the wrong dates. They
failed all three, for every model. Adding them at the right dates was worse than at 93% or more of
the 28 wrong dates.

These explanations come from looking at the results afterwards:

- **COVID-19 caused most of the harm.** SNAP jumped once, in spring 2020. By January 2021 the model
  had learned to add about 10% whenever the story was active, and kept doing so while SNAP
  was flat. A phase says that a situation is serious, not that its effect will repeat.
- **The gain since July 2025 is not evidence that stories work.** It came from the shutdown story,
  whose effect was learned from a single month, January 2019. The later shutdowns happened
  while the 2025 SNAP law was also reducing SNAP. The law's own story could barely be used, because almost
  nothing had been published after it began.
- **Double counting could not be settled.** Stories raised the error by a similar amount with claims
  (2.7 points) and without (2.8), so there was no benefit to count twice.

Limits: the stories are national, there are only four, and they were chosen in December 2026 with
hindsight. This tests one simple use of phases, not every use of events.

**29 December 2026, one ledger for every event
([#70](https://github.com/chris-poulsen/forecaster/issues/70)).** The Events page listed only
disasters. It now also lists the 94 events from stories and the SNAP rule list, with their source
and story. Combining them showed that a cancelled date, the state share of benefits in October
2027, still looked as if it was coming. The rule list now records what replaced it.

**29 December 2026, rules from the Federal Register
([#71](https://github.com/chris-poulsen/forecaster/issues/71)).** The ledger adds 354 nutrition
rules and proposals since 1998, loaded weekly. What we learned:

- **It misses most of what changed lately.** The 2025 changes came through a law, memos and court
  orders. Only published rules are here.
- **A start date is a plan.** One work rule due in April 2020 never took effect.
- **Few would move SNAP.** Many are about school meals or record keeping. Finding the ones that
  matter, and how many people they reach, is still a person's or an AI's job.

**29 December 2026, one week of news
([#40](https://github.com/chris-poulsen/forecaster/issues/40)).** We filtered GDELT headlines from
21 to 27 December 2026.

| Step | Count |
| --- | --- |
| Articles in the week's files | 518,867 |
| Mention a place in the US | 201,062 |
| Headline matches words about benefits, jobs or prices | 3,819 |
| After removing sports and similar false matches | 3,219 |
| Groups of similar headlines | 727 |

In a random sample of 100 groups, AI marked 35 as events that matter here. They covered 15 separate
events. **No person has checked these labels yet**, so the 8 in 10 target is untested.

- **News found events that official sources missed.** The biggest was a wave of cyberattacks on
  state unemployment systems. Others were Virginia and Georgia delaying Medicaid work rules.
- **It explains a fault in our own data.** Claims for some states repeat or are missing in December
  2026 ([data sources](../data-sources.md#unemployment-claims-in-december-2026)).
- **It found both ledger events dated that week:** the farm law and the executive order on SNAP.
- **Matching words is not enough to group headlines.** One law was split across 17 of the 100
  groups. AI has to do the grouping.
- **It is cheap to filter.** The week's 2.2 GB took under a minute. We estimate that AI grouping and
  labels would cost about $1 a week or less at December 2026 prices. We have not measured it.

Limits: a holiday week is not typical, the word list decides what can be found, and only headlines
were read. The files came from GDELT's own storage, and nothing was added to the app.

## Where it stands

Stories explain the past on the Stories page, and no forecast uses them. The better lead is the date
each rule starts and how many people it reaches in each state, which is the next step in
[project 7](07-forecast-snap.md). The news trial shows that a weekly feed could
fill gaps in the ledger. That is a reason to explain the past better, not evidence that it would
improve a forecast.

| Task | State |
| --- | --- |
| [#36](https://github.com/chris-poulsen/forecaster/issues/36) Agree the design | Done |
| [#37](https://github.com/chris-poulsen/forecaster/issues/37) Format for events, stories and phases | Done |
| [#38](https://github.com/chris-poulsen/forecaster/issues/38) First stories, drafted by AI and approved in the app | Done. All four approved |
| [#43](https://github.com/chris-poulsen/forecaster/issues/43) Review stories in the app | Done |
| [#39](https://github.com/chris-poulsen/forecaster/issues/39) Test on the SNAP forecast | Done. Phases made it worse |
| [#70](https://github.com/chris-poulsen/forecaster/issues/70) Every kind of event in the ledger | Done |
| [#71](https://github.com/chris-poulsen/forecaster/issues/71) Rules from the Federal Register | Done |
| [#40](https://github.com/chris-poulsen/forecaster/issues/40) Try GDELT on one week of news | Run. A person still has to check 100 labels |

Stories in the app, daily updates and uploaded events come later, and depend on those results.
