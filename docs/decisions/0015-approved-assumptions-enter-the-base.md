# 15. Approved assumptions can change the base forecast

**Status:** Accepted, December 2026. Replaces one part of [decision 8](0008-past-figures-size-scenarios.md): that the base case never includes a scenario.

## Context

The base case assumes that nothing new happens. That is wrong when a signed law is about to take effect, and a series that depends on another cannot learn of the law from a flat forecast.

## Decision

- Every weekly, monthly and quarterly series with enough history gets a base forecast. "No change" is used when nothing does better.
- An approved assumption changes the base if the event is under way or has a set start date. An event that may not happen stays a scenario.
- Each version also saves the forecast without assumptions.
- Tested links between series pass changes on, without loops and in at most three steps.
- Anyone who can open the app can approve for now, under the name they type.

## Consequences

- One approval can move many forecasts, so mistakes spread too. The view without assumptions, review dates and saved versions limit this.
- We can measure whether approved assumptions helped.
- Sign-in and roles are needed before the app is shared publicly.

Full design: [base forecasts, events and assumptions](../forecast-ecosystem.md).
