import importlib
import sys
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[1] / "app"


@pytest.fixture
def fresh(monkeypatch):
    monkeypatch.syspath_prepend(str(APP))
    sys.modules.pop("fresh", None)
    yield importlib.import_module("fresh")
    sys.modules.pop("fresh", None)


def test_changed_code_is_loaded_again_and_nothing_else_is(fresh, tmp_path, monkeypatch):
    (tmp_path / "made_up_part.py").write_text("NAME = 'old'\n")
    (tmp_path / "made_up_page.py").write_text("from made_up_part import NAME\n")
    monkeypatch.syspath_prepend(str(tmp_path))
    page = importlib.import_module("made_up_page")

    assert not fresh.forget_changed_code([tmp_path])
    assert not fresh.forget_changed_code([tmp_path])
    assert sys.modules["made_up_page"] is page

    (tmp_path / "made_up_part.py").write_text("NAME = 'changed'\n")
    importlib.invalidate_caches()

    assert fresh.forget_changed_code([tmp_path])
    assert importlib.import_module("made_up_page").NAME == "changed"
    assert "pytest" in sys.modules
    for name in ("made_up_page", "made_up_part"):
        sys.modules.pop(name)
