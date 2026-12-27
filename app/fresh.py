"""Reload the project's own code when its files change under a running app.

Streamlit runs the main script again on every visit, but Python keeps the modules it imports in
memory. When the hosted app updates while nobody has it open, Streamlit does not notice, and the
new main script then meets old modules. The result is an error until the app is restarted.
"""

import sys
from pathlib import Path

_seen: dict[Path, tuple[int, int]] = {}


def _files(folders: list[Path]) -> dict[Path, tuple[int, int]]:
    found = {}
    for folder in folders:
        for path in folder.rglob("*.py"):
            details = path.stat()
            found[path] = (details.st_mtime_ns, details.st_size)
    return found


def forget_changed_code(folders: list[Path]) -> bool:
    """Drop every module loaded from ``folders`` if any file there changed since the last call.

    All of them go together, because modules hold on to parts of each other. Returns whether
    anything was dropped. The caller imports them again afterwards.
    """
    global _seen
    files = _files(folders)
    changed = bool(_seen) and files != _seen
    _seen = files
    if changed:
        for name, module in list(sys.modules.items()):
            source = getattr(module, "__file__", None)
            if name not in ("__main__", __name__) and source and Path(source) in files:
                del sys.modules[name]
    return changed
