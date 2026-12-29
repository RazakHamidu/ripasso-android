#!/usr/bin/env python3
"""Run Ripasso's in-app tests (shared/tests/app/ripasso.py) in the app on an
Android device or phone, a development build (KIOKU_DEV_BUILD=1) with an
empty profile:

    KIOKU_FLAVOR=ripasso python3 shared/tools/ripasso_apptest.py [first|update]

Built on apptest.py, which sends code to the running app. The exit status is 1
when a test fails, 2 when the app can't be reached."""

from __future__ import annotations

import os
import re
import sys
import tempfile
import time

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


# The first start asks for the language: pick Italian, as Ripasso's users do.
# Anki then asks to confirm it in Android's own dialog, whose button is tapped
# (tap_yes): a click sent to it from Python would not be what a user does.
LANGUAGE = """
from aqt.qt import QApplication, QDialog, QListWidget, QMessageBox, Qt, QTimer
def _pick():
    for w in QApplication.topLevelWidgets():
        if w.isVisible() and isinstance(w, QDialog) and not isinstance(w, QMessageBox):
            for names in w.findChildren(QListWidget):
                for item in names.findItems('Italiano', Qt.MatchFlag.MatchExactly):
                    names.setCurrentItem(item)
                    w.accept()
if not any(isinstance(w, QMessageBox) and w.isVisible() for w in QApplication.topLevelWidgets()):
    QTimer.singleShot(0, _pick)
print('READY', aqt.mw is not None and aqt.mw.col is not None)
"""


def tap_yes(target) -> bool:  # type: ignore[no-untyped-def]
    """Tap Yes in an Android dialog on the screen."""
    target.sh("uiautomator", "dump", "/sdcard/ui.xml")
    page = target.sh("cat", "/sdcard/ui.xml").stdout
    m = re.search(r'text="(?:Yes|YES|Sì|SÌ)"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', page)
    if not m:
        return False
    x0, y0, x1, y1 = map(int, m.groups())
    target.sh("input", "tap", str((x0 + x1) // 2), str((y0 + y1) // 2))
    print("   tapped Yes", flush=True)
    return True


def device(apptest):  # type: ignore[no-untyped-def]
    """The Android target, on a system where adb is root (device.yml's): what
    adb puts in the app's folder is handed to the app. Some of those systems
    lack the layer that does it on a phone, and the app could not read it."""

    class Device(apptest.Android):  # type: ignore[misc]
        def own(self) -> None:
            app = f"/data/media/0/Android/data/{apptest.APP_ID}"
            self.sh(f"chown -R $(stat -c %u /data/data/{apptest.APP_ID}) {app}; chmod -R a+rwX {app}")

        def launch(self) -> None:
            self.sh(f"mkdir -p {self.docs}")
            self.own()
            super().launch()
            self.own()

        def put(self, local: str, rel: str) -> bool:
            ok = super().put(local, rel)
            self.own()
            return ok

    return Device


def first_start(apptest, target, timeout: float) -> bool:  # type: ignore[no-untyped-def]
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        out = apptest.command(target, LANGUAGE, 10)
        if out and "READY True" in out:
            return True
        tap_yes(target)
        time.sleep(1)
    return False


def main() -> int:
    sys.path.insert(0, TOOLS)
    import apptest

    phase = sys.argv[1] if len(sys.argv) > 1 else "first"
    apptest.APP_ID = "io.github.razakhamidu.ripasso"
    target = device(apptest)(os.environ.get("ANDROID_SERIAL"))
    target.launch()
    if not first_start(apptest, target, float(os.environ.get("READY_TIMEOUT", "300"))):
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
