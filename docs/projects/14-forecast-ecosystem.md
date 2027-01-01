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

**30 December 2026, links between series
([#93](https://github.com/chris-poulsen/forecaster/issues/93)).** Fourteen links were written with their
reasons before any was tested. Local figures allow four. None improved a forecast, and none did even when
the driver's future was known. SNAP and Medicaid enrollment have too few years together. Claims cut
the miss for SNAP a little on dates up to 2019 (5.00% to 4.94%) and raised it since. An
[earlier backtest](07-forecast-snap.md) also found that claims helped until 2019 and not after. Whether
the 2025 SNAP law reaches food prices or employment waited for the weekly load, which has those figures.

**30 December 2026, the first load of all 14 links.** None improved a forecast. The 2025 SNAP law does not
carry through to anything we hold: knowing how far SNAP would fall left the misses for food prices (1.59%)
and employment (0.94%) as they were, over about 130 dates. For Medicaid enrollment there are too few years.
The closest was energy prices and food prices, which cut the miss from 1.62% to 1.59%. Two links from
regional prices to state series had no dates, because their areas did not match
([#95](https://github.com/chris-poulsen/forecaster/issues/95)). That is fixed, and the next load tests them.

While building it, two faults were fixed before the affected links had been scored: a slow driver could
have taught the link from figures not yet out, and one slower than the link's delay was skipped.

**31 December 2026, research brought forward.** Events and links added little, so approved assumptions
matter most, and their weak point is size. Research now runs in the owner's Claude project, and a check
with no AI opens each source. The first run covered the Medicaid work rule. The middle size barely moved
(27% to 28%), but now rests on four estimates, not two. 31 states have delayed enforcement, and the first
draft said 23 and DC.

**31 December 2026, SNAP assumption researched.** The size went from 9.3% (4.6% to 14.1%) to 7.2% (0% to
14.1%), over 20 months instead of 24. On the budget office's figures the fall is already over, and
Washington State expects a slower one, so the range now starts at zero. A separate rule proposed in
November 2026 could remove 16.9% of households by fiscal 2029. It is not final, so it is left out and would
need an assumption of its own.

**January 2027, private copies.** Each forecast has a **Your copy** page. Changes there are seen only by
the person who makes them, and are saved only to their own file. They can
propose one of their own changes for the shared list, where it waits for approval.

## Where it stands

| Step | State |
| --- | --- |
| Design | Agreed |
| A base forecast for every series | Built. Prices and employment are first tested by the weekly load |
| The assumptions list | Built, with two proposals waiting for a decision |
| Event checks and scorecards | Built. No forecast uses a result yet |
| Links between series | Tested. None helped, so none is used, and the SNAP law reaches no other series that we hold |
| Private copies for users | Built. A person can change assumptions, add their own, save them to a file and propose one for the shared list |
| Research agent | First version built. It runs when the owner asks, and got 6 of 8 past sizes close in a first test. Estimates published before nine past events cut the average miss from 19.5% to 12.9% |
