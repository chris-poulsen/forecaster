# 3. Load Databricks from GitHub Actions

**Status:** Accepted, December 2026

## Context

The data should live in Databricks Free Edition, which only allows outbound internet access to a limited set of domains and is for non-commercial use.

## Decision

GitHub Actions downloads the sources weekly and pushes them into Databricks tables. Each run rebuilds the tables from the full files.

## Consequences

- No server to run, and the schedule is kept with the code.
- A personal access token is stored as a GitHub secret and has to be renewed.
- Earlier versions of revised figures are not kept as data, so backtests use the latest revisions.
- Commercial use would need a paid Databricks workspace.
