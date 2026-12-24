# 4. Test the idea on real events

**Status:** In progress
([milestone 1](https://github.com/chris-poulsen/forecaster/milestone/1))

## What

Find out whether similar past events predict impact better than a seasonal baseline.

## Why

Everything later depends on the answer. A scenario app built on a method that does not beat the
baseline would mislead the people using it.

## What happened

- **24 December 2026:** FEMA events ([#3](https://github.com/chris-poulsen/forecaster/issues/3))
  and weekly claims ([#4](https://github.com/chris-poulsen/forecaster/issues/4)) were loaded.

No backtest on real events has been run, so there is no result yet.

## Where it stands

| Task | State |
| --- | --- |
| [#5](https://github.com/chris-poulsen/forecaster/issues/5) Backtest disasters against the baseline | Not started |
| [#6](https://github.com/chris-poulsen/forecaster/issues/6) Handle overlapping events | Not started |
| [#7](https://github.com/chris-poulsen/forecaster/issues/7) Improve the forecast range | Not started |

Points to settle for #5:

- Event category and severity must reflect only what was declared by the forecast date. The
  current backtest does not enforce this.
- Claims are revised after publication, so results will look somewhat better than live forecasts.
- The pandemic years distort baselines.
