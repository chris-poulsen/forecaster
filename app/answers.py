"""What people have decided so far, read once and kept until someone decides again.

Every page that saves a decision calls ``clear``, so that Home and the forecasts show it at once.
"""

import logging
from concurrent.futures import ThreadPoolExecutor

import streamlit as st

from forecaster.assumptions import listed as every_assumption


@st.cache_data(ttl=600, show_spinner=False)
def scenarios(_store) -> list:
    return _store.answers()


@st.cache_data(ttl=600, show_spinner=False)
def assumptions(_store) -> tuple[list, list]:
    """Return the answers people added, and their decisions."""
    return _store.answers(), _store.decisions()


@st.cache_data(ttl=600, show_spinner=False)
def listed(_store) -> list:
    """Return every assumption, with those that people proposed."""
    return every_assumption(_store)


@st.cache_data(ttl=600, show_spinner=False)
def _together(_stores: dict) -> dict:
    """Read every kind of decision at once. One that fails is left out."""
    readers = {
        "scenarios": lambda: _stores["scenarios"].answers(),
        "assumptions": lambda: (
            _stores["assumptions"].answers(),
            _stores["assumptions"].decisions(),
        ),
        "proposals": lambda: every_assumption(_stores["assumptions"]),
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


def complete(found: dict, stores: dict) -> bool:
    """Whether every kind of decision was read, and the proposals that go with them."""
    return {*stores, "proposals"} <= set(found)


def everything(stores: dict) -> dict:
    found = _together(stores)
    if not complete(found, stores):
        # Try again on the next visit, rather than keep a list with a part missing.
        _together.clear()
    return found


def clear() -> None:
    for read in (scenarios, assumptions, listed, _together):
        read.clear()
