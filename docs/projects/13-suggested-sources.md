# 13. Suggested data sources

## What

An AI agent suggests public data worth adding, and a person approves each source before it loads.

## Why

A better forecast needs more information, and nobody has time to search for all of it. The person
who runs the tool should still decide what goes into it.

## What happened

**29 December 2026, first three suggestions**
([#75](https://github.com/chris-poulsen/forecaster/issues/75)). A new Data suggestions page lists
each with its four checks ([decision 13](../decisions/0013-a-person-approves-suggested-sources.md)).
All three come from Department of Labor files: people still claiming benefits, people who used them
up, and first payments. The reader was tried on the real files.

Looking at the real file mattered: continued claims refer to the week before the report date, so
dating them by the report date would have been a week out.

## Where it stands

| Step | State |
| --- | --- |
| Suggestions, approval page and load after approval | Built, not yet run on Databricks |
| Test whether an approved source improves a forecast | Not started |
| Suggestions from sources other than the Department of Labor | Not started |
| Suggestions that arrive on a schedule | Not started, needs a paid Claude API key |
