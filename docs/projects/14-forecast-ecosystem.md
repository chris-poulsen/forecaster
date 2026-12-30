# 14. Base forecasts, events and assumptions

## What

Keep a base forecast for every suitable series, let approved and sized events change it, and pass those
changes between linked series. The [full design](../forecast-ecosystem.md) has the detail.

## Why

Public events are collected and sorted, but no forecast uses them. An event helps when it is known before
the data shows it, such as a law with a later start date. A forecast for a food bank should be able to
draw on what such a law does to SNAP.

## What happened

**30 December 2026, design agreed ([#83](https://github.com/chris-poulsen/forecaster/issues/83)).**
Two choices shaped it. Rare events get their own checks, because they can never pass the ones for events
that repeat. And approving an assumption is kept apart from the evidence behind it, so that a research
agent can supply evidence later.

**30 December 2026, a base forecast for every series.** The list is now read from the catalogue, so
a new series gets a forecast without more code. On local figures the method beat "no change" for
claims, personal income and, a little, government benefits. It matched it for SNAP and Medicaid
benefits, and did worse for Medicaid enrollment, which has few years.

**30 December 2026, the assumptions list.** An approval changes the base case and keeps the exact
answers it was given for. The first two proposals show both ways to size one. The Medicaid work rule
uses the number of people reached and the share affected, from published estimates. The SNAP fall uses an
official projection and what followed the 1996 law. Both have wide ranges, and neither has been tested.

**30 December 2026, checks for events that repeat
([#89](https://github.com/chris-poulsen/forecaster/issues/89)).** Nine links were written with their
reasons and committed before any was tested. One passed: government shutdowns raise unemployment claims
in DC, Maryland and Virginia by about 31% over the next few weeks, from only four cases. Large
hurricanes raise claims (about 9%) and SNAP (about 2%) more than chance would, but too unevenly to
predict the next one. The likely reason is that the kind is too broad: a storm that closes a city and
one that wets nine counties count the same. The two links that AI rejected also failed on the numbers.

**30 December 2026, every event against every series
([#91](https://github.com/chris-poulsen/forecaster/issues/91)).** Nine pairs could not
say whether an event is useful, because a storm may move one series and not another. All 66 pairs now
have a reason, and the weekly load tests them. Of the 36 that could be tested locally, still only
shutdowns and claims passed. Tornadoes and claims came closest, failing only on consistency. The 30 pairs
for jobs and prices wait for the first load.

## Where it stands

| Step | State |
| --- | --- |
| Design | Agreed |
| A base forecast for every series | Built. Prices and employment are first tested by the weekly load |
| The assumptions list | Built, with two proposals waiting for a decision |
| Event checks and scorecards | Built. No forecast uses a result yet |
| Links between series | Next |
| Private copies for users | Not started |
| Research agent | Later phase |
