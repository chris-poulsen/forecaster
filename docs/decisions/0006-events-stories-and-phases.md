# 6. Group events into stories with phases

**Status:** Accepted, December 2026

## Context

Some changes come from long-running situations, such as a pandemic or a war, that no single event describes. The current `Event` has one start date and one severity, so it cannot say that a situation eased and then worsened.

News volume is a poor substitute. COVID had almost left the news by 2023 while SNAP households were still well above their earlier level. An AI model is also a poor judge of past events, because it already knows how they ended.

## Decision

- Keep reports, events and stories apart. Many reports can describe one event, and an event can belong to several stories. Any source of single events fits, including FEMA declarations, and an event does not need a story.
- Give each story one phase at a time in each place: emerging, escalating, sustained, easing or dormant. Phases can repeat.
- Set phases by fixed rules from dated events, not from the volume of news.
- Keep each phase as it was known at the time, and any later correction separately. Forecasts and backtests read only the first.
- Tie impact to a pairing of story and data series, through named channels with a direction and lag written down before testing.
- Record an owner on every event, story and pairing, so uploaded data can use the same format without being shared.
- Let AI draft stories. A reviewer approves each new story and each change of phase in the app before any forecast uses it. Reviewing is open to every user for now, because there are few.
- Let the person asking for a forecast approve, separately, which stories and types of event it uses. That choice affects only their forecast. They can add assumed future events, each with a date, a likelihood, an expected effect and a comment.
- Keep every approval with its reviewer and date, and never overwrite one, so that any can be undone. Approval does not replace the test against past data. A story that is untested, or did not help, may be used only as a labelled assumption.
- Keep a number in one place. A published figure, such as an interest rate or a stock index, is a data series. A decision, such as the Federal Reserve changing its rate, is an event linked to that series. News that only repeats a figure is neither. AI sorts these, and unclear cases go to review.
- Use a linked event in a forecast only if it improves on the series alone.
- Draft the first stories from official records and test them on SNAP before collecting news.

## Consequences

- Stories can explain a chart even if they do not improve a forecast.
- Starting with a few stories covers little, but it avoids paying for a news pipeline that may not help.
- There may be 100 stories or more since 2019. The review list puts those most likely to matter first and lets several be approved together.
- The app has no sign-in, so a reviewer's name is only what they type, and the app needs write access to one table of approvals.
- Someone who picks a story because it matches a past rise makes a backtest look better than it should. The approval dates show which results came after the choice.
- Few stories have three comparable past cases, so most effects will be labelled assumptions, not measurements.
- Effects already carried by another series, such as job losses in claims, must not be counted twice.
