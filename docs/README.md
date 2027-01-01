# Documentation

## For people

| Page | Read it to |
| --- | --- |
| [User guide](user-guide.md) | Run the project and understand what its results mean |
| [Architecture](architecture.md) | See how the parts fit together and what each one guarantees |
| [Saved forecasts](forecasts.md) | Understand forecast IDs, scenarios and where they are stored |
| [Design: base forecasts, events and assumptions](forecast-ecosystem.md) | See what we plan to build next, and the future research agent |
| [The tour](tour.md) | Read what the app does, stop by stop, without opening it |
| [Design: guided tour](guided-tour.md) | See why the tour works this way and how it stays current |
| [Operations](operations.md) | Keep the weekly data load and the app running |
| [Data sources](data-sources.md) | Check what data we use or plan to use, and what its terms allow |
| [Projects](projects/README.md) | Learn what has been done, why, how it went and what is next |
| [Ways of working](ways-of-working.md) | Pick up a task, make a change and get it merged |
| [Decisions](decisions/README.md) | Find out why something was built the way it was |

## For agents

[Agent context](agents/context.md) is a condensed map of the code, its contracts and its traps.
The [`develop`](../.claude/skills/develop/SKILL.md) skill tells an agent to read it before
starting work.

## Keeping it current

| When you | Update |
| --- | --- |
| Change behavior, data or design | The pages above that describe it, and the agent context, in the same pull request |
| Finish a major piece of work | The matching [project page](projects/README.md) |
| Make a choice that is costly to reverse | [Decisions](decisions/README.md) |

Individual tasks and bugs are tracked in
[Issues](https://github.com/chris-poulsen/forecaster/issues). The project pages tell the longer
story that issues do not.
