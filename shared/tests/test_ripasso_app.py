"""Ripasso's add-ons in a real Anki window as narrow as a phone: first start,
both decks imported, Giusta/Sbagliata, the arrows, the dates of R1-R5, and an
update of the app that keeps everything (shared/tests/app/ripasso.py). The same
tests run in the app on Android (shared/tools/ripasso_apptest.py)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SHARED = Path(__file__).resolve().parents[1]


def run(folder: Path, addons: Path, phase: str, width: int = 360) -> list[dict]:
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", QTWEBENGINE_CHROMIUM_FLAGS="--disable-gpu")
    # the wheels' protobuf, not the pure Python one other tests ask for
    env.pop("PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION", None)
    p = subprocess.run(
        [sys.executable, str(SHARED / "tests/ripasso_host.py"), str(folder), str(addons), phase, str(width)],
        env=env, capture_output=True, text=True, encoding="utf8", errors="replace", timeout=240)
    results = folder / ".kioku-test/results.jsonl"
    lines = [json.loads(line) for line in results.read_text("utf8").splitlines()] if results.exists() else []
    assert lines and lines[-1].get("done"), f"no results\n{p.stdout[-3000:]}\n{p.stderr[-3000:]}"
    return lines[:-1]


def failures(results: list[dict]) -> list[str]:
    return [f"{r['test']}: {r['detail']}\n{r.get('traceback', '')}" for r in results if r["status"] != "pass"]


@pytest.mark.parametrize("width", [320, 360, 412])
def test_first_start_study_and_update(tmp_path, width) -> None:  # type: ignore[no-untyped-def]
    addons = tmp_path / "in the app"
    shutil.copytree(SHARED / "addons", addons)
    data = tmp_path / "data"
    data.mkdir()
    # real decks, when the machine has them (never in the repository)
    if os.environ.get("RIPASSO_MAZZI"):
        shutil.copytree(os.environ["RIPASSO_MAZZI"], data / "ripasso-mazzi")
    results = run(data, addons, "first", width)
    assert not failures(results)
    assert len(results) == 13
    # the next version of the app brings new code for both add-ons
    for name in ("avanti_indietro", "ripasso_programmato"):
        with open(addons / name / "__init__.py", "a", encoding="utf8") as f:
            f.write("\nNUOVA_VERSIONE = True\n")
    results = run(data, addons, "update", width)
    assert not failures(results)
    installed = data / "Anki2/addons21/avanti_indietro/__init__.py"
    assert "NUOVA_VERSIONE" in installed.read_text("utf8")
