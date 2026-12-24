---
description: Check whether a modelling change really improves forecasts. Use when changing the baseline, similarity, impact estimate or features, or when asked if a model is better or results look right.
---

# Check a backtest

1. **Run it before and after the change** on the same events and the same `test_from` date.
2. **Report these together:** number of events, number skipped, baseline error, model error and coverage of the range. Never report the model error alone.
3. **Look for leaked future data.** Multiply all outcomes after a cutoff by 5 and confirm that forecasts made before it do not change. Check that `lag_days` matches the source.
4. **Look beyond the average.** Compare event by event. Say if a few events or one region account for the gain.
5. **Check the size of the gain.** With few events, a small difference may be chance. Say so plainly.
6. **Protect the final test period.** Choose settings on earlier events. Use the most recent period once, at the end, and say when it has been used.
7. **Conclude in one sentence:** better, worse or not enough evidence. A result that does not beat the baseline is worth recording too.

Results on synthetic data show only that the code works. Never present them as evidence about real events.
