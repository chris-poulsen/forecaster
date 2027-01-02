"""Collects observations from every source, so that one failing does not stop the others."""

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from forecaster import suggestions
from forecaster.outcomes import claims, snap
from forecaster.series import bea, bls, medicaid, saipe, waivers
from forecaster.series.observations import COLUMNS, from_outcomes
from forecaster.suggestions.suggestion import fetch as fetch_suggested


def read_claims(folder: Path) -> pd.DataFrame:
    return from_outcomes("initial_claims", claims.load(folder / "eta539.csv"), "week")


def read_snap(folder: Path) -> pd.DataFrame:
    return from_outcomes("snap_households", snap.load(folder / "snap.zip"), "month")


def read_bls(folder: Path) -> pd.DataFrame:
    return bls.load(bls.fetch(folder / "bls.json"))


def read_bea(folder: Path) -> pd.DataFrame:
    return bea.load(bea.fetch(folder))


def read_medicaid(folder: Path) -> pd.DataFrame:
    return medicaid.load(medicaid.fetch(folder / "medicaid.csv"))


def read_waivers(folder: Path) -> pd.DataFrame:
    return waivers.load(waivers.fetch(folder / "waivers"))


def read_poverty(folder: Path) -> pd.DataFrame:
    return saipe.load(saipe.fetch(folder))


SOURCES: dict[str, Callable[[Path], pd.DataFrame]] = {
    "Unemployment claims": read_claims,
    "SNAP households": read_snap,
    "BLS": read_bls,
    "BEA": read_bea,
    "Medicaid": read_medicaid,
    "SNAP waivers": read_waivers,
    "Poverty": read_poverty,
}
"""Each returns observations. Claims and SNAP read files that were downloaded earlier."""


def approved_sources(found: list) -> dict[str, Callable[[Path], pd.DataFrame]]:
    """Return a reader for each approved suggestion. Pass only approved ones."""

    def reader(suggestion) -> Callable[[Path], pd.DataFrame]:
        return lambda folder: suggestions.parse(suggestion, fetch_suggested(suggestion, folder))

    return {suggestion.series.name: reader(suggestion) for suggestion in found}


@dataclass
class Collected:
    observations: pd.DataFrame
    skipped: dict[str, str] = field(default_factory=dict)
    """Sources that are not set up, with the reason."""
    failed: dict[str, str] = field(default_factory=dict)


def collect(folder: Path, sources: dict | None = None) -> Collected:
    """Read every source and return what arrived, and what did not."""
    frames, skipped, failed = [], {}, {}
    for name, read in (SOURCES if sources is None else sources).items():
        try:
            frames.append(read(folder))
        except bls.MissingKey as reason:
            skipped[name] = str(reason)
        except Exception as error:  # Any fault in one source must leave the rest unaffected.
            failed[name] = f"{type(error).__name__}: {error}"
    table = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=COLUMNS)
    return Collected(table, skipped, failed)
