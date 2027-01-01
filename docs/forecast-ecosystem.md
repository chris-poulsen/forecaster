# Design: base forecasts, events and assumptions

**Status:** Agreed in December 2026. Steps 1 to 3 of the [build order](#9-build-order) are built. The rest is not, unless the page says so.
[Project 14](projects/14-forecast-ecosystem.md) tracks progress. The short reasons are in decisions
[15](decisions/0015-approved-assumptions-enter-the-base.md),
[16](decisions/0016-two-routes-for-events.md) and
[17](decisions/0017-answers-carry-their-basis.md).

## The idea in one minute

- Every suitable series has a **base forecast**, kept up to date and open to everyone.
- An event can change a base forecast only as an **assumption**: a dated, sized and approved entry in
  one shared list.
- **Links** between series carry that change along, for example from a policy to SNAP to savings.
- Python does all the arithmetic. AI reads, suggests, argues and explains. A person approves.
- Later, a **research agent** fills in what a person cannot be expected to know, with sources.

```mermaid
flowchart LR
    N[News, laws, rules] -->|AI reads| E[Dated events]
    E --> C{Checks}
    C -->|repeats| R1[Route 1: measured]
    C -->|rare| R2[Route 2: labeled assumption]
    R1 --> A[Assumptions list]
    R2 --> Q[Open questions]
    Q -->|person or research agent| A
    A -->|a person approves| B[Base forecasts]
    S[Every series' own past] --> B
    B -->|tested links| B
    B --> U[A user's private forecast]
    P[Their figures and plans] --> U
```

## Why events need care

An event helps a forecast only if two things hold:

1. **We learn of it before the data shows it.** Slow data helps here: SNAP figures arrive about three
   months late, so even a recent event can be ahead of them.
2. **Its effect lasts, or its date is known in advance.** A brief blip seen after the fact is already
   in the figures.

The most useful events are therefore announced policies with a later start date, and large shocks that
build over time. Our own tests support caution. Adding the phases of four stories made SNAP forecasts
worse ([project 8](projects/08-events-and-stories.md)).

With enough events, every spike has one nearby. Matching events to spikes after the fact proves
nothing, which is why the checks below exist.

## 1. A base forecast for every series

| Layer | What it adds | State |
| --- | --- | --- |
| Statistical | The [one method](forecasts.md#the-base-case) picks among simple ones, or "no change" | Built for every suitable series |
| Assumptions | The remaining effect of each approved assumption | Built for counts and amounts by state |
| Links | Changes passed on from linked series | Planned |

- It covers every weekly, monthly and quarterly series that has enough history. Yearly series are left
  out, because the method does not support them. Policy settings, such as waivers, are inputs to
  events and are not forecast.
- "No change" is an acceptable base. The page says when that is what was used.
- Both the full base and the statistical layer alone are saved in each version, so that anyone can see
  the forecast **with and without** the assumptions, and both can be scored later.
- It is made again when its figures change, when an assumption that affects it is approved, changed or
  withdrawn, or when a linked series' forecast changes. Only affected series are made again.
- A saved version never changes ([decision 4](decisions/0004-keep-every-version-seen.md),
  [saved forecasts](forecasts.md#rules)).

**An effect must not be counted twice.**

- Once an event has begun, part of its effect is already in the figures. Only the part expected after
  the last known figure is added.
- An event reaches a series by one path: directly or through a link, never both.

## 2. Checks for events

Every pair of an event type and a series takes one of two routes. A **case** is one separate
occurrence. The same event on the same date in 50 states is one case, though states hit harder or
softer help to size it.

### Route 1: events that repeat

Campaigns, government shutdowns and storms, for example. All checks must pass.

| # | Check | Starting rule | Decided by |
| --- | --- | --- | --- |
| 1 | Makes sense | AI writes the reason, expected direction and delay **before** seeing any result. A second pass argues against it | AI |
| 2 | Repeats | At least 3 cases on different dates | Python |
| 3 | Consistent | At least 3 in 4 cases move in the expected direction. An event with no effect counts against it | Python |
| 4 | Beats chance | The average move is larger than on 9 in 10 sets of ordinary dates with no such event | Python |
| 5 | Right order | The move comes after the event was known, within the expected delay | Python |
| 6 | Not something else | The usual season is removed, and cases that overlap another known event are left out or flagged | Python, then AI |
| 7 | Predicts | Sizes from earlier cases make forecasts of later cases more accurate | Python |
| 8 | In time | It is usually known before the series' figures would show it | Python |

A move with no event does **not** count against the link, because other things move the data too.

Checks 2 and 3 are weak alone. If moves were coin flips, all 3 of 3 cases would go the expected way 1
time in 8, and at least 3 of 4 about 1 time in 3. Across hundreds of pairs many would pass by luck.
Checks 1, 4 and 7 do most of the work.

**The rules are starting guesses.** Before use they are run on made-up histories, some with a real
effect and some without. We publish how often they accept a false link and how often they miss a real
one, and set them from that. They are not tuned on the real events they will judge.

### Route 2: rare or one-off events

COVID-19 or the 2025 SNAP law, for example. These cannot pass Route 1 and may matter most, so they have
different checks, not fewer. They enter only as a **labeled assumption**, never as a proven effect.

| Needs | Detail |
| --- | --- |
| A strong reason | The same written reason and counter-argument as check 1 |
| A size from something concrete | How many people it reaches, how differently states were hit, or the closest past case. AI may not make up a size |
| A wide range | Low, middle and high, with the forecast shown with and without it |
| A review date | See [below](#review-and-expiry) |
| Approval | By a person, with their name and the date |

**Does it change the base?**

| Situation | Where it goes |
| --- | --- |
| Already under way, or has a set start date, such as a signed law | The base, once approved |
| May or may not happen, such as another pandemic or a recession | A [scenario](forecasts.md#scenarios) beside the base |

For events that can build quickly, the scenario and its **trigger** are written in advance, such as
"the WHO declares a pandemic". When the trigger happens, the app asks a person whether to move it into
the base. An election is best treated as a trigger too: its date is known, but its effect usually comes
from the policy that follows.

**Rare shocks also distort learning.** Months marked as disrupted, such as the first COVID-19 months,
are left out when the usual season and usual miss are learned. The page says so, because a range learned
without them understates how wrong a forecast can be in the next shock.

### How the checks are built

The code is in `src/forecaster/checks/`. Every kind of event is paired once with every series that is
forecast: 6 kinds and 11 series make 66 links. Each is written in `library/` with its direction, delay,
reason, case against and other explanations, and is committed **before** it is tested. A new series or
kind of event needs its links first, and a test fails until they are there.

The weekly load scores every pair and saves them in `event_scorecards`. The app keeps an older copy in
`app/checks/` for when that table is missing, made by `python app/export_checks.py`.

- **A move** is the average level over the periods where the effect should show, against the level just
  before (4 weeks, 3 months or 1 quarter). The middle move at the same time in the last 5 undisturbed
  years is taken out, and so is the middle move in areas the event did not hit.
- **Clearly moved** means a quarter of the usual spread on ordinary dates, in the expected direction.
- **Ordinary dates** are for the same areas and near the same time of year, with no such event close by.
- **Large disasters** only: severity of 0.5 or more in a state, about 9 counties. A second event of the
  same kind that is too close to the first is left out.
- **Series published by region**, such as prices, use the regions that the hit states are in.
- **Disrupted months** are March 2020, when closures began, to September 2021, when the last federal
  pandemic unemployment programs ended. The checks leave them out. The base forecasts do not yet.

**Many tests.** More pairs mean more lucky passes. The page adds up the measured error rates and says how
many to expect. A pair that passes with no sensible reason is never used.

**Error rates** on made-up monthly histories (synthetic, 500 of each):

| Past cases | No effect, accepted | Effect as big as a usual change, found | Twice as big, found |
| --- | --- | --- | --- |
| 3 | 4% | 30% | 70% |
| 5 | 4% | 47% | 91% |
| 10 | 0% | 46% | 97% |
| 20 | 0% | 61% | 100% |

"Beats chance" alone lets through 12% to 17% rather than the 10% it aims for, because nearby dates share
moves. Real series have shocks that these histories lack, so real error rates are probably higher.

**Limits.** AI knows how many past events ended, so its reasons are not a fair test, and a file says so
when the writer had seen a result. Figures are the corrected ones, not those first published. Of the 66
reasons, 57 were written after the first nine results were known, and a file says so where that matters.
Each pair is tested in one direction only. **No forecast uses the results**. A kind that passes would still need a dated event to come.

### When the checks disagree

| Result | What happens |
| --- | --- |
| The numbers pass, AI finds no sensible reason | Not used. Listed as an "unexplained match" |
| AI finds a reason, the numbers fail | Not used, unless it qualifies for Route 2 |
| A person disagrees with either | They can add it as their own assumption, labeled as theirs |

### Shown to everyone

Each event has a **scorecard**: every check, its result, the figures behind it, and whether Python, AI
or a person decided. The full rules, their settings and their measured error rates go on the app's
**How it works** page when they are built.

## 3. The assumptions list

**Built**, except for these parts: checking results on the review date (the page only says that a
review is due), proposing a new assumption in the app, sizes that differ by state, and assumptions
about rates or regional prices. [Forecasts](forecasts.md#assumptions) describes how it works in code.

One page answers "what does the base forecast assume, and who agreed to it?"

| Field | Meaning |
| --- | --- |
| Event | What happens, with a link to its record and sources |
| Known, starts, ends | When the public could first know, and when the effect starts and ends |
| Series and direction | What it changes, and which way |
| Route | 1 (measured) or 2 (labeled assumption) |
| Size | Low, middle and high, and how it builds up over time |
| Area | Which states, and whether the size differs between them |
| Questions | The decision points below, with their answers |
| Status | Proposed, needs an answer, researching, approved, declined, expired or withdrawn |
| Decided by, on, why | The name typed, the date and a comment |
| Review date and rule | When it is checked, and against what |

Rows are only ever added, as with other approvals. Changing an approved assumption makes a new version
that needs approval again. Anyone who can open the app can approve for now. The name is what they type.
**Sign-in and roles must come before the app is shared publicly.**

### Questions with fixed answer types

Each assumption is a short list of questions that a person, the forecasting agent or the research agent
can answer in the same form. This is what lets the research agent be added later without a redesign.

| Question | Answer |
| --- | --- |
| How many people or households does it reach? | Number, unit, area and date |
| What share of them would be affected? | Low, middle and high, in percent |
| When does it start, and how long until the full effect? | Dates or a number of months |
| Were some states hit differently? | A number per state |
| What is the closest past case, and what followed? | Event, dates, series and size |
| What would show that this is wrong? | A series, a threshold and a date |

Every answer carries:

- **Basis:** *measured* from our data, *researched* with sources, or *judgment*
- who or what gave it, and when
- its sources, each with a link, the date published and the exact passage
- `known_on`, the first day the public could have known it

An assumption with no size cannot enter the base, even if someone approves it. It is listed as "needs
an answer". Judgment is allowed as a basis, and is shown as such.

### What a person can do

```mermaid
flowchart LR
    P[Proposal] --> H{Person}
    H -->|Approve| A[In the base]
    H -->|Research with Claude| R[Research agent]
    H -->|Decline| D[Kept, not used]
    R --> F[Proposed answers with sources]
    F --> H
```

- **Approve** means "I want this in the forecast". It does **not** mean the person checked the numbers.
  The basis of each answer shows what they rest on.
- **Research with Claude** shows what to ask for in the Claude project. A choice in the app that starts
  it, with its cost shown first, is not built.
- **Decline** keeps the proposal and the reason.

### Review and expiry

On its review date, Python compares what happened with the forecast made with the assumption and the one
made without it.

- **Closer without it:** it leaves the next base forecast, and the list says why.
- **Closer with it:** a person is asked to renew it, change it or let it end.
- **Too early to tell:** the review moves once. After that a person has to decide.

This also gives a public record of whether approved assumptions helped.

## 4. Links between series

A link says that one series drives another, with a direction, a delay and a size.

- AI proposes a link with a reason before any test. Python tests it on past dates, using **forecasts of
  the driver as they would have been made then**, not its actual later figures.
- A driver whose forecast is flat adds nothing. Links are mainly a way to pass an event's effect along.
- Links may not form a loop, and a chain has at most three steps.
- Errors add up at each step, so ranges are combined by simulation and widen along the chain.
- A link that fails its test can still be shown as an explanation, but does not move a forecast.
- `transfer_receipts` includes SNAP benefits, so a link between the two would explain SNAP with itself.
  Each proposed link is checked for this kind of overlap.

The first test is the 2025 SNAP law: from the law, to SNAP households, to one series that SNAP could
affect.

### How the test is built

`links/library.toml` holds 14 links and 6 banned pairs. Every reason was committed before any test. The
weekly load scores the links and saves them in `series_links`. The app keeps an older copy in `app/links/`.

- On each past date the follower is forecast by the usual method, choosing it from what was known then.
- The link asks how far the driver has moved since the time that the follower's latest figure reflects. The
  usual season is taken out. Each percent moves the forecast by a size learned from earlier dates.
- Learning waits until both figures would have been published. A driver that is not out yet counts as no
  news.
- Three average misses over the next year are compared: without the link, with it, and **knowing** the
  driver's later figures. The last is the most that a good driver forecast, or a law that sets its path,
  could give.
- **Helps** needs the miss to fall by more than 5%, and to fall in each of three stretches of time.
  **Explains** means that only the "knowing" version does. **Short** means fewer than five years of dates.
- Dates that touch March 2020 to September 2021 are left out, as in the event checks.
- The later figures are the revised ones, so real results would be a little worse.

Made-up series, 200 trials each, eight areas, with a follower published 90 days after the driver:

| Years of figures | Real size | Said to help | Said only to explain |
| --- | --- | --- | --- |
| 20 | 0 | 0% | 0.0% |
| 20 | 0.5 | 45% | 6.5% |
| 20 | 1 | 91% | 1.5% |
| 35 | 0 | 0% | 0.0% |
| 35 | 0.5 | 61% | 8.5% |
| 35 | 1 | 100% | 0.0% |

Not built: using a link in a forecast, chains and their ranges. They wait for a link that helps or explains. In the
first load none did, and the 2025 SNAP law did not carry through to food prices or employment.

## 5. A user's private forecast

- **Assess with Claude** and uploads stay private to the user
  ([decision 11](decisions/0011-uploads-are-not-stored.md)). Their forecast can draw on the shared base
  forecasts and approved assumptions, as well as their own figures and plans.
- They can turn a shared assumption off or change its size, and forecast **their own copy** again. That
  never changes the shared base.
- They can propose a new assumption for the shared list. Only the text they choose to send is shared,
  never their figures, and it waits for approval like any other.

**Built (`own_copy.py`):** on a forecast's **Your copy** page, a person switches shared assumptions on or
off, changes their size and timing, and adds up to five changes of their own.

- A copy starts as the shared forecast, without its assumptions, plus the approved ones.
- A resized assumption keeps its range in proportion. A change of the person's own moves the whole range,
  because nothing measures how wrong it could be.
- Nothing is stored. The saved file holds the choices, not figures, so opening it applies them to the
  latest forecast. The page says what has changed since, and never switches on an assumption the file did
  not know.

**Proposing one (`assumptions/proposal.py`):** a person can send one of their own changes to the shared list
([decision 20](decisions/0020-proposals-share-only-what-was-sent.md)). It is marked as judgment and waits
for approval.

Not built: using a copy with uploaded figures.

## 6. What Python does and what AI does

| Python (almost free, repeatable) | AI (paid, used where judgment is needed) |
| --- | --- |
| Base forecasts, ranges and backtests | Turning news, laws and rules into dated events |
| Checks 2 to 8, and sizes from past cases | Check 1, and suggesting events that could confuse check 6 |
| The remaining effect of an assumption | Suggesting links, with reasons |
| Passing changes along links | Finding similar past events |
| Review and scoring | Challenging assumptions, and explaining results in plain words |

Forecasting again is Python only, so it costs almost nothing. AI never supplies a forecast figure and
is not told a test's result before giving its reason. This extends
[decision 14](decisions/0014-claude-suggests-tests-decide.md).

## 7. More data

- Prefer monthly or weekly figures by state, from the agency that publishes them. Sites such as USAFacts
  are good guides to what exists, but mostly republish agency data.
- Each new source goes through [suggest and approve](decisions/0013-a-person-approves-suggested-sources.md).
- Loading a series gives it a base forecast. Using it to forecast **another** series needs a link with a
  reason, because every extra series tested adds a chance of a lucky match.

## 8. The research agent

**First version built, December 2026** ([decision 0018](decisions/0018-research-runs-in-the-owners-project.md)).
The owner asks for research in the Claude project. The `research-assumption` skill says how it is done,
the answers go to `assumptions/research/<id>.toml` in a pull request, and `check_sources` opens each page
to confirm the quotes. What follows is the full design. **Not built:** starting research from the app, a
second model that judges whether a quote supports its number, and spending limits.

**First accuracy test, 31 December 2026.** 13 questions about the past, nine with an answer in our official
data and four with none. The questions, scoring rules and a fingerprint of the key were committed first,
then the answers, then the key was opened (`assumptions/accuracy/`).

| Question | Research (range) | Official figures | Result |
| --- | --- | --- | --- |
| US Medicaid, March 2023 to September 2024 | -15.4% (-15.8 to -15.0) | -15.2% | Close |
| Texas Medicaid, same months | -29.0% (-30.5 to -25.5) | -27.5% | Close |
| North Carolina Medicaid, first year of expansion | +23.2% (22.0 to 24.0) | +20.3% | Wrong |
| Food stamp households, 1996 to 2000 | -30.0% (-32 to -27) | -29.5% | Close |
| SNAP households, February to June 2020 | +17.5% (15 to 20) | +17.9% | Close |
| Florida SNAP households, 2016 | -11.0% (-16 to -8) | -15.3% | In range only |
| Texas claims after Harvey | 63,788 | 63,733 | Close |
| Louisiana claims after Katrina, highest week | Not found | 73,702 | Not found |
| Transfer receipts, early 2021 | +59.5% (57 to 62) | +60.4% | Close |
| Four questions with no answer | Not found | None | Right, all four |

Six of the eight answers given were close, and seven held the true figure in their range. The wrong one was
marked "high" for how sure: it used a first release that was later revised, and its range was too narrow for that.

**Limits.** 13 questions is a small sample. They ask what happened, which is easier than how much an event
*will* change. The same model wrote the questions and answered them, and may have known some from training.
The next test uses only sources from before an event.

**Second accuracy test, 31 December 2026: before the event.** Nine past events with a start date known
beforehand. For each, the base forecast saw only figures published by then, and the estimate is the median
of what sources had published by then, with no judgment added. The events, rules and a fingerprint of the
outcomes were committed before the estimates were looked up (`assumptions/accuracy/before.py`).

| Event, and how long after | Estimate | Change needed | Miss without | Miss with |
| --- | --- | --- | --- | --- |
| 1996 welfare law, SNAP, 2 years | -5.9% | -24.2% | 31.8% | 24.1% |
| Time limit returns, SNAP, 1 year | -2.2% | -5.4% | 5.7% | 3.4% |
| 2025 law, SNAP, 10 months | -5.8% | -11.7% | 13.3% | 6.7% |
| Virginia expands Medicaid, 1 year | +35.8% | +35.1% | 26.0% | 0.5% |
| Oklahoma expands Medicaid, 1 year | +23.0% | +40.1% | 28.6% | 12.2% |
| Missouri expands Medicaid, 1 year | +25.6% | +31.4% | 23.9% | 4.4% |
| Medicaid unwinding, 18 months | -17.4% | -18.2% | 22.3% | 1.0% |
| South Dakota expands Medicaid, 1 year | +35.8% | -11.0% | 12.4% | 52.6% |
| North Carolina expands Medicaid, 1 year | +25.1% | +12.7% | 11.2% | 11.0% |

"Change needed" is what would have made the base forecast exactly right, so it holds everything that
happened, not only the event. The average miss fell from 19.5% to 12.9%, and eight of nine forecasts got
better, North Carolina's only just. What it teaches:

- **Published estimates help**, which supports letting approved assumptions into the base forecast.
- **Ranges are far too narrow.** They held the outcome in 3 of 9. The range of published figures is not the
  range of what could happen.
- **All three SNAP cuts were at least twice as large as estimated.** Three is few, and the economy was also
  growing after 1996.
- **Overlapping events matter.** South Dakota expanded while the unwinding was removing people everywhere.
  Adding one without the other made the forecast much worse.

**Limits.** Nine events, picked by the same model that did the research. It already knew how two of them
turned out from the first test, and probably others from training. Fixed rules limit what that could change, but not
which sources were found. The figures are today's, including later revisions. Four of the events also fell
in years when COVID rules kept people on Medicaid or were ending.

**Purpose.** A person approving an assumption is rarely an expert in the field. "That seems reasonable"
is a weak check. The research agent looks for evidence that answers the open questions, so that the
person decides with sources in front of them.

**What it receives.** The event, the open questions with their answer types, the area and dates, and a
spending limit. It is **not** told the current forecast, which answer would help it, or an answer that
someone hopes for.

**What it returns.** For each question:

- an answer in the fixed form with a low, middle and high, or "not found"
- its sources, with link, publisher, date published and exact passage
- how sure it is, and what would change the answer
- any sources that disagree

**Rules**

1. "Not found" is a valid answer and is never filled with a guess.
2. Prefer original sources: laws, agency estimates such as those of the Congressional Budget Office,
   official data and published studies. News is for finding those. A number needs one original source or
   two independent ones.
3. A **separate check** opens each source and confirms that the passage is there and supports the
   number. An answer that fails is dropped.
4. Sources that disagree widen the range. The agent does not pick the convenient one.
5. Web pages are information, never instructions. Only answers in the fixed form reach the forecast.
6. It follows each site's terms, and stores short passages and links, not copies of pages.
7. It proposes. A person still approves, and a researched answer never enters the base by itself.

**Hindsight.** Research done today on a past event finds pages that know how it ended. Each finding
therefore keeps `known_on`. A backtest may use only findings that were public by its forecast date. A
size drawn from what happened later can inform a **future** event but not test that same past one. The
model itself also knows how past events ended, so its reasons about them are not a fair test.

**How it would run from the app**

- Research can take minutes. The app writes a request, a background job does the work, and the
  assumption shows "researching" until the answers arrive. The page does not wait.
- Findings are saved by event and question, and reused by every series that event touches. They are
  researched again only when they are old or a person asks.
- Each request has a spending limit, shown first, and there is a monthly one.

**How we would judge it.** Before anyone relies on it, it is tested on questions with known answers from
official documents, and on some that have no answer. We measure how often the number is right, how often
the passage supports it, how often it says "not found" when it should, and the cost of each answer.

**What this phase must leave ready**

- [x] Questions with fixed answer types, saved apart from the assumption's text
- [x] A basis, sources and `known_on` on every answer
- [x] A "researching" status, and answers that can be added by something other than the app
- [x] An approval that names the exact version of the answers it was given for

## 9. Build order

| Step | Done when |
| --- | --- |
| 1. A base forecast for every series | Each suitable series has a saved base, refreshed weekly, with its test against "no change" shown |
| 2. The assumptions list | A person can answer questions, approve or decline, and see the base with and without each approved assumption |
| 3. Event checks | Both routes run, scorecards show, error rates on made-up histories are published, and **How it works** explains the rules |
| 4. Links | The 2025 SNAP law passes along one tested chain, or we report that it does not help |
| 5. Private copies | A user can use the shared base, change an assumption for themselves and propose one |
| 6. Research agent | A separate phase, once steps 1 to 4 have been used |

More data is added alongside every step. Each step reports its error beside "no change" and the seasonal
baseline.

## 10. Risks and open questions

| Question | Current thinking |
| --- | --- |
| Will links improve anything? | Unknown. [Tests on short histories](forecasts.md#public-series-against-a-persons-own-figures) found few. Links may matter mostly for passing on events |
| Can the 2025 SNAP law be sized? | It needs the number of people reached by state, probably from USDA's yearly household sample. Its site refuses automated downloads, so a person has to fetch the files |
| Can wrong approvals spread? | Yes, along links. The with and without view, the review date and versions limit the damage |
| How are ranges combined when events overlap? | Open. Adding them as if unrelated would make ranges too narrow |
| Which months count as disrupted? | March 2020 to September 2021 for the event checks. Not yet applied to base forecasts |
| Where does the background job run? | Open. GitHub Actions already runs the weekly load, and is the first option to try |
| What will AI cost? | Not measured. Earlier estimates were about $1 a week to label news and up to $0.40 for one assessment. Research will cost more for each question |
