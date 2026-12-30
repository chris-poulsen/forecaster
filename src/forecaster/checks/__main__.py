"""Score every link on the figures saved locally.

Run ``python -m forecaster.pull`` first, then ``python -m forecaster.checks``.
"""

from pathlib import Path

import pandas as pd

from forecaster import method, targets
from forecaster.backtest.any_series import READERS
from forecaster.checks.cases import find
from forecaster.checks.link import load_all
from forecaster.checks.score import CHECKS, Scorecard, run
from forecaster.events import fema
from forecaster.pull import DATA
from forecaster.series import CATALOGUE
from forecaster.targets import ALL_STATES, TARGETS


def score_all(observations: pd.DataFrame, declarations: pd.DataFrame) -> list[Scorecard]:
    """Return a scorecard for every link whose series has figures."""
    cases, cards = find(declarations), []
    for link in load_all():
        target, series = TARGETS[link.series], CATALOGUE[link.series]
        outcomes = targets.history(observations, target)
        if outcomes.empty:
            continue
        mine = [case for case in cases if case.kind == link.events]
        if link.states or any(case.states for case in mine):
            table = outcomes.rename(columns={"month": "period"})
            history = method.prepare(table, series.frequency)
        else:
            history = targets.actual(outcomes, target, ALL_STATES).to_frame(ALL_STATES)
            history = history.asfreq(method.season.STEP[series.frequency])
        cards.append(run(link, history, series.frequency, cases, series.lag_days))
    return cards


def read(folder: Path = DATA) -> tuple[pd.DataFrame, pd.DataFrame]:
    found = [load(folder / name) for name, load in READERS.items() if (folder / name).exists()]
    path = folder / "fema_declarations.csv"
    return pd.concat(found, ignore_index=True), pd.read_csv(path, dtype=str, usecols=fema.COLUMNS)


if __name__ == "__main__":
    for card in score_all(*read()):
        print(f"\n{card.link.title}: {card.verdict}. Left out: {card.left_out or 'none'}")
        for check in card.checks:
            mark = {True: "pass", False: "FAIL", None: "-"}[check.passed]
            print(f"  {mark:5}{CHECKS[check.id][0]:20}{check.detail}")
