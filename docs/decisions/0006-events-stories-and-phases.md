# 6. Group events into stories with phases

**Status:** Proposed, December 2026

## Context

Some changes come from long-running situations, such as a pandemic or a war, that no single event describes. The current `Event` has one start date and one severity, so it cannot say that a situation eased and then worsened.

News volume is a poor substitute. COVID had almost left the news by 2023 while SNAP households were still well above their earlier level. An AI model is also a poor judge of past events, because it already knows how they ended.

## Decision

- Keep reports, events and stories apart. Many reports can describe one event, and an event can belong to several stories.
- Give each story one phase at a time in each place: emerging, escalating, sustained, easing or dormant. Phases can repeat.
- Set phases by fixed rules from dated events, not from the volume of news.
- Keep each phase as it was known at the time, and any later correction separately. Forecasts and backtests read only the first.
- Tie impact to a pairing of story and data series, through named channels with a direction and lag written down before testing.
- Record an owner on every event, story and pairing, so uploaded data can use the same format without being shared.
- Build the first stories by hand and test them on SNAP before collecting news.

## Consequences

- Stories can explain a chart even if they do not improve a forecast.
- Building by hand is slow and covers few stories, but it avoids paying for a news pipeline that may not help.
- Few stories have three comparable past cases, so most effects will be labelled assumptions, not measurements.
- Effects already carried by another series, such as job losses in claims, must not be counted twice.
