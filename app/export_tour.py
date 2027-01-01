"""Write the guided tour to ``docs/tour.md``, for anyone who cannot open the app.

Run ``python app/export_tour.py`` after changing ``STOPS`` in ``app/tour.py``.
"""

from pathlib import Path

import tour

OUT = Path(__file__).resolve().parents[1] / "docs" / "tour.md"


def written() -> str:
    parts = [
        "# The tour\n",
        "<!-- Written by app/export_tour.py from app/tour.py. Do not edit by hand. -->\n",
        "The app's **Take a tour** button walks through these stops. To open one, add its address "
        "to the app's address. This page says the same for anyone, such as an agent, who cannot "
        "open the app. To run it, see the [user guide](user-guide.md).\n",
    ]
    for number, stop in enumerate(tour.STOPS, 1):
        address = (
            stop.page
            + "?"
            + "&".join(
                f"{name}={value}"
                for name, value in (stop.params | {tour.PARAMETER: stop.name}).items()
            )
        )
        parts.append(f"## {number}. {stop.title}\n")
        parts.append(f"{stop.text}\n")
        if stop.try_it:
            parts.append(f"**Try it:** {stop.try_it}\n")
        parts.append(f"Address: `{address}`. Drawn by [`{stop.code}`](../{stop.code}).\n")
    return "\n".join(parts)


if __name__ == "__main__":
    OUT.write_text(written(), encoding="utf-8")
