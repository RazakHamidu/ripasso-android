"""Add-ons that come with the app (shared/addons/, KIOKU_BUNDLED_ADDONS):
copied into Anki's add-on folder before Anki loads its add-ons.

- They are ordinary add-ons there: Tools › Add-ons turns them off, configures
  or deletes them. One the user deleted stays deleted.
- A new version in an app update replaces the add-on's code and keeps its
  settings (meta.json) and user_files.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import shutil
import sys

logger = logging.getLogger("kioku.bundledaddons")

SOURCE = "kioku_addons"  # in site-packages (shared/tools/prepare_site.sh)
STATE_FILE = "bundled-addons.json"
KEPT = ("meta.json", "user_files")


def _source() -> str | None:
    for path in sys.path:
        folder = os.path.join(path, SOURCE)
        if os.path.isdir(folder):
            return folder
    return None


def _digest(folder: str) -> str:
    digest = hashlib.sha256()
    for base, dirs, files in os.walk(folder):
        dirs[:] = sorted(d for d in dirs if d != "__pycache__")
        for name in sorted(files):
            path = os.path.join(base, name)
            digest.update(os.path.relpath(path, folder).encode() + b"\0")
            with open(path, "rb") as f:
                digest.update(hashlib.sha256(f.read()).digest())
    return digest.hexdigest()


def _load(path: str) -> dict[str, str]:
    try:
        with open(path, encoding="utf-8") as f:
            state = json.load(f)
        return state if isinstance(state, dict) else {}
    except (OSError, ValueError):
        return {}


def _copy(source: str, dest: str, work: str) -> None:
    """Replace dest in one step: an app closed halfway leaves the old
    version (or none) and the next start does it again."""
    new, old = os.path.join(work, "new"), os.path.join(work, "old")
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    shutil.copytree(source, new, ignore=shutil.ignore_patterns("__pycache__"))
    if os.path.isdir(dest):
        for name in KEPT:
            kept = os.path.join(dest, name)
            if os.path.isdir(kept):
                shutil.copytree(kept, os.path.join(new, name), dirs_exist_ok=True)
            elif os.path.exists(kept):
                shutil.copy2(kept, os.path.join(new, name))
        os.rename(dest, old)
    if not os.path.exists(os.path.join(new, "meta.json")):
        with open(os.path.join(source, "manifest.json"), encoding="utf-8") as f:
            name = json.load(f)["name"]
        with open(os.path.join(new, "meta.json"), "w", encoding="utf-8") as f:
            json.dump({"name": name}, f)
    try:
        os.rename(new, dest)
    except OSError:
        if os.path.isdir(old) and not os.path.exists(dest):
            os.rename(old, dest)
        raise
    shutil.rmtree(work, ignore_errors=True)


def install(base: str, config_dir: str, source: str | None = None) -> None:
    """base: Anki's folder (…/Anki2)."""
    source = source or _source()
    if not source:
        return
    addons = os.path.join(base, "addons21")
    work = os.path.join(base, ".bundled-addons")
    state_path = os.path.join(config_dir, STATE_FILE)
    state = _load(state_path)
    for name in sorted(os.listdir(source)):
        folder, dest = os.path.join(source, name), os.path.join(addons, name)
        if not os.path.isfile(os.path.join(folder, "manifest.json")):
            continue
        # a copy that stopped between its two renames: the add-on is still
        # in work, and must not be taken for one the user deleted
        interrupted = os.path.isdir(os.path.join(work, "old")) and state.get(".copying") == name
        if interrupted and not os.path.exists(dest):
            os.rename(os.path.join(work, "old"), dest)
        digest = _digest(folder)
        if name in state and not os.path.exists(dest):
            continue
        if state.get(name) == digest:
            continue
        try:
            os.makedirs(addons, exist_ok=True)
            state[".copying"] = name
            _save(state_path, state)
            _copy(folder, dest, work)
            state[name] = digest
        except Exception:
            logger.exception("installing %s", name)
        state.pop(".copying", None)
        _save(state_path, state)


def _save(path: str, state: dict[str, str]) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(state, f)
    os.replace(path + ".tmp", path)
