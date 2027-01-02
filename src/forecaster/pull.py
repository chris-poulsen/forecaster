"""Download the public sources and report what they contain.

Run with ``python -m forecaster.pull``. Files are saved in ``data/``, which Git ignores.
"""

from pathlib import Path

import pandas as pd

from forecaster import suggestions
from forecaster.events import fema, rules
from forecaster.outcomes import claims, snap
from forecaster.series import bea, bls, local, medicaid, saipe, waivers
from forecaster.series.sources import collect
from forecaster.suggestions.suggestion import fetch

DATA = Path("data")


def main() -> None:
    events = fema.load(fema.fetch(DATA / "fema_declarations.csv"))
    print(f"FEMA: {len(events):,} events, {events[0].start} to {events[-1].start}")

    found = rules.load(rules.fetch(DATA / "federal_rules.json"))
    print(f"Federal nutrition rules: {len(found):,}, {found[0].published} to {found[-1].published}")

    outcomes = claims.load(claims.fetch(DATA / "eta539.csv"))
    weeks = outcomes["week"]
    print(
        f"Claims: {len(outcomes):,} state weeks, {weeks.min():%Y-%m-%d} to {weeks.max():%Y-%m-%d}"
    )

    households = snap.load(snap.fetch(DATA / "snap.zip"))
    months = households["month"]
    print(f"SNAP: {len(households):,} state months, {months.min():%Y-%m} to {months.max():%Y-%m}")

    try:
        monthly = bls.load(bls.fetch(DATA / "bls.json"))
    except bls.MissingKey as reason:
        print(f"BLS: skipped, {reason}")
    else:
        months = monthly["period"]
        print(f"BLS: {len(monthly):,} values, {months.min():%Y-%m} to {months.max():%Y-%m}")

    slow = bea.load(bea.fetch(DATA))
    print(f"BEA: {len(slow):,} values for {', '.join(sorted(set(slow['series'])))}")

    enrolled = medicaid.load(medicaid.fetch(DATA / "medicaid.csv"))
    print(f"Medicaid: {len(enrolled):,} state months to {enrolled['period'].max():%Y-%m}")

    waived = waivers.load(waivers.fetch(DATA / "waivers"))
    print(f"SNAP waivers: {len(waived):,} state quarters to {waived['period'].max():%Y-%m}")

    poor = saipe.load(saipe.fetch(DATA))
    print(f"Poverty: {len(poor):,} state values to {poor['period'].max():%Y}")

    counties = fema.by_county(pd.read_csv(DATA / "fema_declarations.csv", dtype=str))
    print(f"County disasters: {len(counties):,} events in counties")
    found = collect(DATA, local.SOURCES)
    for name, reason in (found.skipped | found.failed).items():
        print(f"{name}: skipped, {reason}")
    if not found.observations.empty:
        found.observations.to_csv(DATA / "local_observations.csv", index=False)
        for series, rows in found.observations.groupby("series"):
            areas = rows["region"].nunique()
            print(f"County {series}: {len(rows):,} values for {areas:,} counties")

    decided = suggestions.FileStore(DATA / "source_approvals.csv").read()
    for suggestion in suggestions.approved(suggestions.load_all(), decided):
        rows = suggestions.parse(suggestion, fetch(suggestion, DATA))
        print(f"{suggestion.series.name}: {len(rows):,} values to {rows['period'].max():%Y-%m-%d}")


if __name__ == "__main__":
    main()
