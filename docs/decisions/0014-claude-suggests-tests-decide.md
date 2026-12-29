# 14. Claude suggests, tests decide

**Status:** Accepted, December 2026

## Context

People should get help from AI with figures they upload: spotting errors, reading plans from a flyer
and choosing public series worth testing. An AI can explain almost any match after the fact, it can
be wrong, and an upload is private.

## Decision

- Claude is asked only when the person presses a button that says what is sent and to whom. The
  forecast works without it.
- It suggests at most three public series with reasons, and is not told any test result. The
  [test on past figures](../forecasts.md#public-series-against-a-persons-own-figures) decides.
- It gives no forecast figures. Plans it reads in a document are added only after the person
  confirms them.
- Its answer has a fixed shape. Every part is checked, and formatting, links and contact details are
  taken out, because a document could hold instructions.
- It uses Claude Opus 5.6 through the API with prepaid credits. One visit gets 3 requests and the
  whole app 10 a day.

## Consequences

- Anthropic keeps what is sent for 30 days, which this model requires, or for up to two years if its
  safety checks flag it ([its rules](https://platform.claude.com/docs/en/manage-claude/api-and-data-retention)).
- A restart of the app clears the daily count, and a visitor can start a new visit. The prepaid
  credits, with automatic top-up off, are the real limit on cost.
- A cheaper model may do as well. That needs a set of real examples to compare them on.
