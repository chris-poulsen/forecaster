"""Impact: what does an event do to demand if it happens?"""

from forecaster.impact.baseline import NotEnoughHistory, seasonal_baseline
from forecaster.impact.estimate import estimate_impact, observed_lift
from forecaster.impact.scenario import Scenario

__all__ = [
    "NotEnoughHistory",
    "Scenario",
    "estimate_impact",
    "observed_lift",
    "seasonal_baseline",
]
