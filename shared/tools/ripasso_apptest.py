#!/usr/bin/env python3
"""Run Ripasso's in-app tests (shared/tests/app/ripasso.py) in the app on an
Android device or phone, a development build (KIOKU_DEV_BUILD=1) with an
empty profile:

    KIOKU_FLAVOR=ripasso python3 shared/tools/ripasso_apptest.py [first|update]

Built on apptest.py, which sends code to the running app. The exit status is 1
when a test fails, 2 when the app can't be reached."""

from __future__ import annotations

import os
import sys
import tempfile

TOOLS = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(os.path.dirname(TOOLS), "tests", "app")


def body() -> str:
    """suite.py with ripasso.py in place of its list of tests."""
    with open(os.path.join(APP, "suite.py"), encoding="utf8") as f:
        whole = f.read()
    with open(os.path.join(APP, "ripasso.py"), encoding="utf8") as f:
        tests = f.read()
    head, rest = whole.split("\nTESTS = [", 1)
    return head + "\n" + tests + "\n# --- runner" + rest.split("\n# --- runner", 1)[1]


def suite(phase: str, version: str, runtime: dict) -> str:
    return (f"EXPECTED_VERSION = {version!r}\nEXPECTED_RUNTIME = {runtime!r}\nONLY = []\nNETWORK = False\n"
            f"PHASE = {phase!r}\n" + body())


def main() -> int:
    sys.path.insert(0, TOOLS)
    import apptest

    phase = sys.argv[1] if len(sys.argv) > 1 else "first"
    apptest.APP_ID = "io.github.razakhamidu.ripasso"
    # the first start asks for the language: Italian, as Ripasso's users
    assert "            w.accept()\nQTimer" in apptest.FIRST_RUN
    apptest.FIRST_RUN = apptest.FIRST_RUN.replace("            w.accept()\nQTimer", """\
            from aqt.qt import QListWidget, Qt
            for names in w.findChildren(QListWidget):
                for item in names.findItems('Italiano', Qt.MatchFlag.MatchExactly):
                    names.setCurrentItem(item)
            w.accept()
QTimer""")
    target = apptest.Android(os.environ.get("ANDROID_SERIAL"))
    target.launch()
    if not apptest.wait_ready(target, float(os.environ.get("READY_TIMEOUT", "300"))):
        print("!! the app does not answer")
        return 2
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf8") as f:
        f.write(f"PHASE = {phase!r}\n" + body())
    apptest.SUITE = f.name
    results, error = apptest.run_suite(target, apptest.versions()["ANKI_TAG"], [], False, 900)
    if error:
        print(f"!! {error}")
    failed = [r for r in results if r["status"] == "fail"]
    print(f"== {phase}: {len(results) - len(failed)} passed, {len(failed)} failed")
    return 1 if failed or error or not results else 0


if __name__ == "__main__":
    sys.exit(main())
