"""Score every event link and save what the Event checks page shows.

Run ``python -m forecaster.pull`` first, then ``python app/export_checks.py``. Add ``--rates`` to
measure the error rates again, which takes a few minutes and is needed only when a check changes.
"""

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from forecaster.checks import made_up  # noqa: E402
from forecaster.checks.__main__ import read, score_all  # noqa: E402
from forecaster.checks.score import Scorecard  # noqa: E402

OUT = ROOT / "app" / "checks"


def as_dict(card: Scorecard) -> dict:
    moves = card.moves[["case", "start", "areas", "move"]]
    return {
        "link": card.link.id,
        "verdict": card.verdict,
        "size": card.size,
        "data_to": str(card.data_to),
        "left_out": card.left_out,
        "checks": [
            {"id": check.id, "passed": check.passed, "detail": check.detail}
            for check in card.checks
        ],
        "cases": [
            {**row, "start": str(row["start"]), "move": round(row["move"], 4)}
            for row in moves.to_dict("records")
        ],
    }


def main(rates: bool = False) -> None:
    OUT.mkdir(exist_ok=True)
    cards = [as_dict(card) for card in score_all(*read())]
    saved = {"run": str(datetime.now(UTC).date()), "cards": cards}
    (OUT / "scorecards.json").write_text(json.dumps(saved, indent=1) + "\n", encoding="utf-8")
    if rates:
        made_up.rates().round(3).to_csv(OUT / "error_rates.csv", index=False)


if __name__ == "__main__":
    main("--rates" in sys.argv)
