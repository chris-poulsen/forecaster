# forecaster

Estimates what upcoming public events would mean for an organization's demand.

**Before any development task, use the `develop` skill** (`.claude/skills/develop/SKILL.md`). It starts from `docs/agents/context.md` and points to the other docs and skills.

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

- Use the `executive-writing` skill for any words a person will read: app text, chart labels, docs,
  pull requests and messages to the owner.
- Write app text for someone who starts on that page. A title has to make sense alone: name the figure or
  event, and do not use a word the page has not explained.
- Work on a branch and open a pull request that names its issue, such as `Closes #12`. Do not push to `main` or merge.
- Update `docs/` in the same pull request when behavior, data sources or design change, including `docs/agents/context.md`.
- When the way a forecast is made, tested or fed changes, update the app's **How it works** page (`app/how_it_works.py`) in the same pull request. Keep it readable for someone non-technical, and mark what works today and what is planned.
- When you change a page that the guided tour stops on, reread its stop in `app/tour.py` and look at it, then run `python app/export_tour.py` if the words changed.
- When a milestone or major feature lands, update its page in `docs/projects/`. Routine commits do not need an entry.
- Skills for recurring tasks are in `.claude/skills/`.
