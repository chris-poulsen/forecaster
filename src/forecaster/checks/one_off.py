"""What a rare or one-off event needs before a person can approve it, read from its answers.

These events cannot be tested on past cases, so they never count as proven. They enter a forecast
only as an assumption.
"""

from collections.abc import Mapping

from forecaster.assumptions import Answer, Assumption
from forecaster.checks.score import AI, PYTHON, Check

PERSON = "a person"
NAMES = {
    "both_sides": ("Has a reason, and a case against", AI),
    "size": ("Has a size from something concrete", PYTHON),
    "range": ("Has a wide range", PYTHON),
    "review": ("Has a review date", PYTHON),
    "approved": ("Is approved", PERSON),
}


def needs(
    assumption: Assumption, answers: Mapping[str, Answer], approved_by: str | None
) -> list[Check]:
    """Return each need and whether it is met. ``None`` means that nobody has decided yet."""
    sizes = [answers[name] for name in ("reach", "share") if name in answers]
    if len(sizes) < 2:
        sizes = [answers["past_case"]] if "past_case" in answers else []
    concrete = bool(sizes) and all(answer.basis != "judgment" for answer in sizes)
    wide = any(answer.limits[0] < answer.limits[1] for answer in sizes)
    review = answers.get("wrong_if")
    bases = " and ".join(sorted({answer.basis for answer in sizes}))
    return [
        Check("both_sides", bool(assumption.reason and assumption.against), "Both are written."),
        Check(
            "size",
            concrete,
            f"The size is {bases}." if concrete else "The size is missing or only a judgment.",
        ),
        Check(
            "range", wide, "It has a low, middle and high." if wide else "It has no low and high."
        ),
        Check(
            "review",
            review is not None,
            f"Review on {review.day:%-d %B %Y}." if review else "No date is set.",
        ),
        Check(
            "approved",
            True if approved_by else None,
            f"Approved by {approved_by}." if approved_by else "Waiting for a decision.",
        ),
    ]
