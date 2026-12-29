"""Download the public sources and report what they contain.

Run with ``python -m forecaster.pull``. Files are saved in ``data/``, which Git ignores.
"""

from pathlib import Path

from forecaster.events import fema, rules
from forecaster.outcomes import claims, snap
from forecaster.series import bea, bls, medicaid, waivers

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


if __name__ == "__main__":
    main()
