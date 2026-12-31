"""What people have decided so far, read once and kept until someone decides again.

Every page that saves a decision calls ``clear``, so that Home and the forecasts show it at once.
"""

import logging
from concurrent.futures import ThreadPoolExecutor

import streamlit as st


@st.cache_data(ttl=600, show_spinner=False)
def scenarios(_store) -> list:
    return _store.answers()


@st.cache_data(ttl=600, show_spinner=False)
def assumptions(_store) -> tuple[list, list]:
    """Return the answers people added, and their decisions."""
    return _store.answers(), _store.decisions()


@st.cache_data(ttl=600, show_spinner=False)
def _together(_stores: dict) -> dict:
    """Read every kind of decision at once. One that fails is left out."""
    readers = {
        "scenarios": lambda: _stores["scenarios"].answers(),
        "assumptions": lambda: (
            _stores["assumptions"].answers(),
            _stores["assumptions"].decisions(),
        ),
        "sources": lambda: _stores["sources"].read(),
        "stories": lambda: _stores["stories"].read(),
    }
    found = {}
    with ThreadPoolExecutor(len(readers)) as pool:
        waiting = {name: pool.submit(read) for name, read in readers.items()}
        for name, one in waiting.items():
            try:
                found[name] = one.result()
            except Exception:
                logging.exception("Could not read the answers about %s", name)
    return found


def everything(stores: dict) -> dict:
    found = _together(stores)
    if len(found) < len(stores):
        # Try again on the next visit, rather than keep a list with a part missing.
        _together.clear()
    return found


def clear() -> None:
    for read in (scenarios, assumptions, _together):
        read.clear()
