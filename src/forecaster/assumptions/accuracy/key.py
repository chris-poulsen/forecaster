"""Work out the answers from official data already downloaded to ``data/``.

Run ``python -m forecaster.assumptions.accuracy.key PATH``. It writes the key without showing it, and
prints a fingerprint to save before the research starts. A later change to the key would then show.
"""

import hashlib
import json
import sys
from collections.abc import Callable
from pathlib import Path

import pandas as pd

from forecaster.assumptions.accuracy.score import Question, load_questions
from forecaster.series import sources

READERS: dict[str, Callable[[Path], pd.DataFrame]] = {
    "initial_claims": sources.read_claims,
    "medicaid_enrollment": sources.read_medicaid,
    "snap_households": sources.read_snap,
    "transfer_receipts": sources.read_bea,
}


def truth(question: Question, table: pd.DataFrame) -> float:
    """Return the size in the official figures. Raises ValueError if a state has a gap."""
    rows = table[table["series"] == question.series]
    if question.state:
        rows = rows[rows["region"] == question.state]
    start, end = pd.Timestamp(question.start), pd.Timestamp(question.end)
    if question.unit == "count":
        return float(rows[rows["period"].between(start, end)]["value"].max())
    first, last = (
        rows[rows["period"] == when].set_index("region")["value"] for when in (start, end)
    )
    if first.empty or set(first.index) != set(last.index):
        raise ValueError(f"{question.id}: the same states are not in both periods")
    return float((last.sum() / first.sum() - 1) * 100)


def main() -> None:
    questions = [one for one in load_questions() if one.answerable]
    tables = {name: READERS[name](Path("data")) for name in {one.series for one in questions}}
    key = {one.id: round(truth(one, tables[one.series]), 3) for one in questions}
    text = json.dumps(key, indent=2) + "\n"
    Path(sys.argv[1]).write_text(text)
    print(f"{len(key)} answers. Fingerprint {hashlib.sha256(text.encode()).hexdigest()}")


if __name__ == "__main__":
    main()
