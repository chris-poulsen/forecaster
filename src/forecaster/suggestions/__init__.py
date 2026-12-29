"""Data sources an agent suggests, which load only after a person approves them.

Each suggestion is one TOML file in ``library``. It describes the series, the file to read and the
answer to four questions: is it public, may it be reused, is it free of personal data, and why
would it help a forecast. Only the state, date and one figure are read from the file.
"""

from forecaster.suggestions.decisions import (
    Decision,
    FileStore,
    TableStore,
    approved,
    latest,
)
from forecaster.suggestions.suggestion import Suggestion, hidden, load, load_all, parse

__all__ = [
    "Decision",
    "FileStore",
    "Suggestion",
    "TableStore",
    "approved",
    "hidden",
    "latest",
    "load",
    "load_all",
    "parse",
]
