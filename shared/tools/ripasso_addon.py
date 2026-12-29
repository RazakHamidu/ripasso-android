#!/usr/bin/env python3
"""Pack Ripasso programmato for Anki on a computer:
ripasso_addon.py <folder> writes Ripasso_programmato.ankiaddon there."""

import sys
import zipfile
from pathlib import Path

source = Path(__file__).resolve().parents[1] / "addons" / "ripasso_programmato"
target = Path(sys.argv[1]) / "Ripasso_programmato.ankiaddon"
with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
    for path in sorted(p for p in source.iterdir() if p.is_file() and p.name != "meta.json"):
        z.write(path, path.name)
print(target)
