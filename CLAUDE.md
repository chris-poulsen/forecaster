# forecaster

Estimates what upcoming public events would mean for an organization's demand. Start with `docs/architecture.md`.

## Commands

```bash
pip install -e ".[dev]"
ruff check . && ruff format --check .
pytest
python -m forecaster.demo
```

## Rules

- **No future data.** A forecast may use only what was published by its `as_of` date. Filter outcomes with `known_as_of`, and add a test that changes future values and expects the same forecast.
- **Baseline first.** Report the seasonal baseline's error beside any model's error.
- **Label synthetic results** as synthetic wherever they appear.
- **This repository is public.** Never commit credentials, records about people, an organization's private data, or data whose terms forbid sharing it.
- **Check terms before using a source.** Do not build Kalshi or Polymarket connectors until `docs/data-sources.md` records written permission.
- Tests must not call the network. Use small sample files or synthetic data.

## Working

- Work on a branch and open a pull request that names its issue, such as `Closes #12`. Do not push to `main` or merge.
- Update `docs/` in the same pull request when behavior, data sources or design change.
- Skills for recurring tasks are in `.claude/skills/`.
