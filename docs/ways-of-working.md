# Ways of working

## Where things live

| Looking for | Go to |
| --- | --- |
| Tasks and bugs | [Issues](https://github.com/chris-poulsen/forecaster/issues) |
| Larger goals | [Milestones](https://github.com/chris-poulsen/forecaster/milestones) |
| Technical docs | [This folder](README.md) |
| What was done, why and where it stands | [Projects](projects/README.md) |
| Reasons behind choices | [Decisions](decisions/) |
| Instructions for AI agents | [`CLAUDE.md`](../CLAUDE.md) and [`.claude/skills/`](../.claude/skills/) |

## Making a change

1. Pick an issue, or open one that says what "done" means.
2. Create a branch from `main`, such as `add-fema-events`.
3. Make the change with its tests and docs, then run the checks below. If it finishes a major
   piece of work, update its [project page](projects/README.md).
4. Open a pull request with `Closes #12` in the description. Merging it closes that issue.
5. Merge once the checks pass and you have read the changes.

```bash
ruff check .
ruff format .
pytest
```

## Agent skills

A skill is a set of instructions an AI agent follows for a recurring task. In Claude Code, type its name or describe the task.

| Skill | Use it to |
| --- | --- |
| `/develop` | Start any development task with the right docs and skills |
| `/add-data-source` | Add an event, outcome or market source |
| `/suggest-data-source` | Suggest a source that a person approves before it loads |
| `/check-backtest` | Check whether a modelling change is a real improvement |
| `/record-decision` | Write down a choice and the reasons for it |

To add one, create `.claude/skills/<name>/SKILL.md` and list it here. Skills are public, so leave out anything private.
