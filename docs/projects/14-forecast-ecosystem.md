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

## Where it stands

| Step | State |
| --- | --- |
| Design | Agreed |
| A base forecast for every series | Next. Four series have one |
| The assumptions list | Not started |
| Event checks and scorecards | Not started |
| Links between series | Not started |
| Private copies for users | Not started |
| Research agent | Later phase |
