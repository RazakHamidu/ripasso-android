#!/usr/bin/env python3
"""Compare the app's folder before and after an update of the app
(ripasso_emulator.sh): cards, reviews, decks, settings, add-ons.
    ripasso_kept.py <before> <after>"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path


def state(root: Path) -> dict:
    found = list(root.rglob("collection.anki2"))
    if not found:
        sys.exit(f"!! no collection in {root}")
    db = sqlite3.connect(found[0])
    out = {
        "cards": db.execute("select id, nid, did, due, ivl, reps, queue from cards order by id").fetchall(),
        "notes": db.execute("select id, tags, flds from notes order by id").fetchall(),
        "reviews": db.execute("select id, cid, ease from revlog order by id").fetchall(),
    }
    db.close()
    for path in sorted(root.rglob("addons21/*/meta.json")):
        meta = json.loads(path.read_text("utf8"))
        # the day of the last check, which the add-on writes at each start
        meta.get("config", {}).pop("ultimo_controllo", None)
        out[f"settings of {path.parent.name}"] = meta
    out["add-ons"] = sorted(p.parent.name for p in root.rglob("addons21/*/__init__.py"))
    out["add-on files"] = [p.read_text("utf8") for p in sorted(root.rglob("addons21/*/user_files/dati.txt"))]
    return out


before, after = (state(Path(p)) for p in sys.argv[1:3])
bad = [name for name in before if before[name] != after.get(name)]
for name, value in before.items():
    size = f"{len(value)}" if name in ("cards", "notes", "reviews") else value
    print(f"  {'CHANGED' if name in bad else 'same'}  {name}: {size}")
if not before["reviews"] or "mia_estensione" not in before["add-ons"]:
    sys.exit("!! the first phase left nothing to compare")
sys.exit(f"!! changed by the update: {', '.join(bad)}" if bad else 0)
