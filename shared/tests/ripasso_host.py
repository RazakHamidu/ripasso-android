"""Desktop Anki with Ripasso's add-ons at a phone's width, running the in-app
tests (shared/tests/app/ripasso.py). Started by test_ripasso_app.py in a
process of its own: ripasso_host.py <folder> <add-ons> <first|update> [width]"""

from __future__ import annotations

import json
import os
import sys
import types

folder, addons, phase = sys.argv[1:4]
width = int(sys.argv[4]) if len(sys.argv) > 4 else 360
HERE = os.path.dirname(os.path.abspath(__file__))
SHARED = os.path.dirname(HERE)
sys.path.append(os.path.join(SHARED, "python"))
sys.path.append(os.path.join(SHARED, "tools"))
base = os.path.join(folder, "Anki2")
os.environ["ANKI_BASE"] = base
os.environ["ANKI_SINGLE_INSTANCE_KEY"] = "ripasso-test-" + os.path.basename(folder) + str(os.getpid())
os.environ.setdefault("QTWEBENGINE_DISABLE_SANDBOX", "1")

platform = types.ModuleType("kioku_platform")
platform.documents_dir = lambda: folder  # type: ignore[attr-defined]
platform.config_dir = lambda: os.path.join(folder, "config")  # type: ignore[attr-defined]
# the phone's reminders; without them the add-on would use this computer's
platform.reminders = []  # type: ignore[attr-defined]
platform.set_reminders = lambda items: platform.reminders.__setitem__(slice(None), items)  # type: ignore[attr-defined]
platform.reminders_allowed = lambda: True  # type: ignore[attr-defined]
platform.request_reminders = lambda: None  # type: ignore[attr-defined]
platform.test_reminder = lambda title, text: None  # type: ignore[attr-defined]
sys.modules["kioku_platform"] = platform
flavor = types.ModuleType("kioku_flavor")
flavor.SCHEME = "ripasso"  # type: ignore[attr-defined]
flavor.SOURCE = "https://github.com/RazakHamidu/ripasso-android"  # type: ignore[attr-defined]
flavor.VERSION = "1.0.0"  # type: ignore[attr-defined]
sys.modules["kioku_flavor"] = flavor

from kioku import about, bundledaddons, patches, webscripts
from ripasso_apptest import suite

os.makedirs(base, exist_ok=True)
bundledaddons.install(base, platform.config_dir(), addons)

import aqt
from aqt.profiles import ProfileManager
from aqt.qt import QApplication, QTimer

if phase == "first":
    # what a new user answers: the language, then Anki makes the profile
    pm = ProfileManager(ProfileManager.get_created_base_folder(None))
    pm.setupMeta()
    pm.meta["firstRun"] = False
    pm.create("Utente 1")
    pm.setLang("it_IT")
    pm.db.close()

about.install()
# as in the app: which window is in front, without a window system
import aqt.utils

aqt.utils.current_window.__code__ = patches._current_window.__code__
patches._patch_main_view_width()


def phone(content, context) -> None:  # type: ignore[no-untyped-def]
    content.head += f'<style id="{webscripts.PHONE_CSS_ID}">{webscripts.PHONE_CSS}</style>'


aqt.gui_hooks.webview_will_set_content.append(phone)
results = os.path.join(folder, ".kioku-test", "results.jsonl")


def start() -> None:
    aqt.mw.setFixedSize(width, 740)
    exec(compile(suite(phase, aqt.appVersion, {}), "ripasso.py", "exec"), {"__name__": "ripasso_suite"})


def poll() -> None:
    if os.path.exists(results):
        with open(results, encoding="utf8") as f:
            lines = [json.loads(line) for line in f if line.strip()]
        if lines and lines[-1].get("done"):
            sys.stdout.flush()
            if aqt.mw.col:
                aqt.mw.unloadProfile(lambda: os._exit(0))
            else:
                os._exit(0)
            timer.stop()


if os.path.exists(results):
    os.remove(results)
timer = QTimer()
timer.timeout.connect(poll)
started = []


def opened() -> None:
    if not started:
        started.append(True)
        QTimer.singleShot(1500, start)
        timer.start(300)


aqt.gui_hooks.profile_did_open.append(opened)
aqt._run(["anki", "-b", base, "-p", "Utente 1"], exec=False)
print("window", aqt.mw.width())
QApplication.instance().exec()
