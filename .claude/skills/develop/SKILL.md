---
description: Read before starting any development task in this repository, including features, bug fixes, refactors, data, model, app or pipeline changes. Points to the technical docs and other skills, and says what to update when done.
---

# Develop

## Before writing code

1. Read [`docs/agents/context.md`](../../../docs/agents/context.md): the code map, invariants and traps.
2. Read the pages it lists under "Read next" for your kind of task.
3. Check the other skills and use any that fit:
   - `add-data-source` for a new event, outcome or market source
   - `check-backtest` for any change that could move forecast accuracy
   - `record-decision` for a choice that is costly to reverse
   - `executive-writing` for any words a person will read, including app text and pull requests
   - `research-assumption` to look for sourced answers, when a person asks
4. Read the issue, and the [project page](../../../docs/projects/README.md) it belongs to. If
   there is no issue, say what "done" means before starting.

## While working

- Work on a branch. Do not push to `main` or merge.
- Keep the rules in `CLAUDE.md`.
- If the docs disagree with the code, trust the code and fix the docs.

## Before opening the pull request

1. Run `ruff check . && ruff format --check .` and `pytest`.
2. Update the docs that describe what you changed, including the agent context.
3. If the way a forecast is made, tested or fed changed, update `app/how_it_works.py`. Its
   readers are not technical, so use plain words and check the diagrams on a phone width too.
   Move a part from "Planned" to "Working today" only when it is in `main` with this change.
4. If you changed a page that the tour stops on (`STOPS` in `app/tour.py`), reread the stop and
   look at it in the app. A test checks that what it points at is still there, not that its words
   are still true. A new page needs a stop or an entry in `SKIPPED`. After changing a stop, run
   `python app/export_tour.py`.
5. If this finishes a milestone or a major feature, update its project page and the status table
   in `docs/projects/README.md`. Say what was done, why, what happened and where it stands.
   Small fixes and routine commits do not need an entry.
6. Fill in the pull request template and name the issue.
