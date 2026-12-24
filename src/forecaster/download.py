"""Save public source files to disk, so that parsing never needs the network."""

import shutil
import urllib.request
from pathlib import Path

TIMEOUT_SECONDS = 300


def download(url: str, path: Path) -> Path:
    """Save ``url`` to ``path``, leaving any earlier file in place if the download fails."""
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + ".part")
    with urllib.request.urlopen(url, timeout=TIMEOUT_SECONDS) as response:
        with partial.open("wb") as file:
            shutil.copyfileobj(response, file)
        expected = response.headers.get("Content-Length")
    if expected is not None and partial.stat().st_size != int(expected):
        raise OSError(f"download of {url} was cut short")
    return partial.replace(path)
