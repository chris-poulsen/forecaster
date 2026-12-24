# 1. Foundation

**Status:** Done

## What

A Python package with shared formats, a baseline, an impact estimate, a backtest and synthetic
data with a known answer. Alongside it: automatic checks, docs, issue templates and agent skills.

## Why

To settle how the parts fit, and to prove the machinery against a known answer, before spending
effort on real data. Likelihood and impact are modelled separately
([decision 1](../decisions/0001-separate-likelihood-and-impact.md)).

## What happened

- **24 December 2026, [#1](https://github.com/chris-poulsen/forecaster/pull/1):** package and
  synthetic backtest. Average error fell from 11.7% with the baseline to 7.0% with similar
  events. The range held the actual result 71% of the time, short of the 80% aimed for
  ([#7](https://github.com/chris-poulsen/forecaster/issues/7)). The effect was built into the
  data, so this shows only that the code works.
- **24 December 2026, [#2](https://github.com/chris-poulsen/forecaster/pull/2):** docs, decisions,
  skills and issue templates, all kept in the repository.

## Where it stands

Complete. Documentation is maintained as part of each later project.
