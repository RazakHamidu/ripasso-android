"""Add-ons that come with an app (kioku/bundledaddons.py, shared/ripasso.env)."""

from __future__ import annotations

import ast
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from kioku import bundledaddons

SHARED = Path(__file__).resolve().parents[1]


@pytest.fixture
def app(tmp_path):
    source = tmp_path / "kioku_addons"
    addon = source / "uno"
    addon.mkdir(parents=True)
    (addon / "__init__.py").write_text("V = 1\n")
    (addon / "manifest.json").write_text('{"package": "uno", "name": "Uno"}')
    base = tmp_path / "Anki2"

    def install() -> None:
        bundledaddons.install(str(base), str(tmp_path / "config"), str(source))

    return addon, base / "addons21" / "uno", install


def test_first_start(app) -> None:
    _, dest, install = app
    install()
    assert (dest / "__init__.py").read_text() == "V = 1\n"
    assert json.loads((dest / "meta.json").read_text()) == {"name": "Uno"}
    assert not (dest.parent.parent / ".bundled-addons").exists()


def test_update_keeps_settings_and_user_files(app) -> None:
    source, dest, install = app
    install()
    (dest / "meta.json").write_text('{"name": "Uno", "disabled": true, "config": {"a": 1}}')
    (dest / "user_files").mkdir()
    (dest / "user_files" / "x").write_text("mine")
    (dest / "old.py").write_text("")
    (source / "__init__.py").write_text("V = 2\n")
    install()
    assert (dest / "__init__.py").read_text() == "V = 2\n"
    assert not (dest / "old.py").exists()
    assert json.loads((dest / "meta.json").read_text())["config"] == {"a": 1}
    assert (dest / "user_files" / "x").read_text() == "mine"


def test_same_version_is_left_alone(app) -> None:
    _, dest, install = app
    install()
    (dest / "__init__.py").write_text("V = 'edited'\n")
    install()
    assert "edited" in (dest / "__init__.py").read_text()


def test_deleted_addon_stays_deleted(app) -> None:
    source, dest, install = app
    install()
    shutil.rmtree(dest)
    install()
    (source / "__init__.py").write_text("V = 2\n")
    install()
    assert not dest.exists()


def test_interrupted_update_recovers(app, monkeypatch) -> None:
    source, dest, install = app
    install()
    (dest / "meta.json").write_text('{"name": "Uno", "config": {"a": 1}}')
    (source / "__init__.py").write_text("V = 2\n")
    rename = os.rename

    def killed(src, dst):  # type: ignore[no-untyped-def]
        if src.endswith("new"):
            raise KeyboardInterrupt
        rename(src, dst)

    monkeypatch.setattr(bundledaddons.os, "rename", killed)
    with pytest.raises(KeyboardInterrupt):
        install()
    assert not dest.exists()
    monkeypatch.setattr(bundledaddons.os, "rename", rename)
    install()
    assert (dest / "__init__.py").read_text() == "V = 2\n"
    assert json.loads((dest / "meta.json").read_text())["config"] == {"a": 1}


def test_ripasso_addons_reach_the_app(tmp_path) -> None:
    script = (SHARED / "tools/prepare_site.sh").read_text()
    step = re.search(r"^for addon in .*?^done\n", script, re.M | re.S)[0]
    subprocess.run(
        ["bash", "-euc", f"source '{SHARED}/versions.env'\n{step}"],
        env={"PATH": os.environ["PATH"], "KIOKU_FLAVOR": "ripasso", "SHARED": str(SHARED), "SITE": str(tmp_path)},
        check=True,
    )
    bundledaddons.install(str(tmp_path / "Anki2"), str(tmp_path / "config"), str(tmp_path / "kioku_addons"))
    assert sorted(os.listdir(tmp_path / "Anki2/addons21")) == ["avanti_indietro", "ripasso_programmato"]


def test_no_personal_decks_in_the_defaults() -> None:
    config = json.loads((SHARED / "addons/ripasso_programmato/config.json").read_text())
    assert config["mazzi"] == {}


def test_renamed_code_still_parses() -> None:
    """android/tools/pack_python.sh writes the app's name into the messages."""
    root = SHARED.parent
    for folder in ("shared/python/kioku", "android/python/kioku_platform"):
        for path in (root / folder).glob("*.py"):
            before = ast.parse(path.read_text())
            after = ast.parse(re.sub(r"\bKioku\b", "Ripasso", path.read_text()))

            def names(tree):  # type: ignore[no-untyped-def]
                return [n.id for n in ast.walk(tree) if isinstance(n, ast.Name)]

            assert names(before) == names(after), path
