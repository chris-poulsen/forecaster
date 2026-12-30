# 16. Events reach a forecast by one of two routes

**Status:** Accepted, December 2026

## Context

With enough events, every spike in a series has one nearby. Strict checks prevent false links, but rare events such as COVID-19 or a new law can never pass them, and may matter most.

## Decision

- **Route 1, events that repeat:** eight checks, all of which must pass. AI judges whether the link makes sense before seeing results, and Python does the rest.
- **Route 2, rare events:** a labeled assumption with a strong reason, a size from something concrete, a wide range, a review date and a person's approval.
- A match that passes the numbers but has no sensible reason is listed and not used.
- Every event shows its scorecard, and the rules and their error rates are public.

## Consequences

- Few events will pass Route 1, and real links will be missed.
- Route 2 depends on judgment, so it is always labeled and never called proven.
- The cutoffs are guesses until they are tested on made-up histories.

Full design: [checks for events](../forecast-ecosystem.md#2-checks-for-events).
