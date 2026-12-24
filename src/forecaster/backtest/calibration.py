"""Score market probabilities separately from impact estimates."""

from collections.abc import Sequence

import numpy as np


def brier_score(probabilities: Sequence[float], happened: Sequence[bool]) -> float:
    """Return the mean squared error of the probabilities: 0 is perfect, lower is better.

    Always answering 50% scores 0.25.
    """
    if len(probabilities) != len(happened) or not probabilities:
        raise ValueError("need one outcome for each probability, and at least one of each")
    return float(np.mean((np.asarray(probabilities) - np.asarray(happened, dtype=float)) ** 2))
