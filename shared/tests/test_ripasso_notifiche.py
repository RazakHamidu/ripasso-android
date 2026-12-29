"""The reminders of shared/addons/ripasso_programmato: which, when, saying what
(avvisi.py), and Windows' scheduled task (windows.py). The window and the
delivery on Android are tested in the app (app/ripasso.py, ripasso_device.sh)."""

from __future__ import annotations

import importlib
import json
import sys
import types
import xml.dom.minidom
from datetime import date, datetime, time, timedelta
from pathlib import Path

import pytest

anki_collection = pytest.importorskip("anki.collection")
FOLDER = Path(__file__).parents[1] / "addons" / "ripasso_programmato"


@pytest.fixture(scope="module")
def addon():  # type: ignore[no-untyped-def]
    # the package without its __init__.py, which needs a running Anki
    package = types.ModuleType("ripasso_logica")
    package.__path__ = [str(FOLDER)]  # type: ignore[attr-defined]
    sys.modules["ripasso_logica"] = package
    return types.SimpleNamespace(**{n: importlib.import_module(f"ripasso_logica.{n}")
                                    for n in ("core", "avvisi", "windows")})


@pytest.fixture
def col(tmp_path):  # type: ignore[no-untyped-def]
    c = anki_collection.Collection(str(tmp_path / "collection.anki2"))
    yield c
    c.close()


def cards(col, deck: str, days: list[int]) -> int:  # type: ignore[no-untyped-def]
    did = col.decks.id(deck)
    for i, day in enumerate(days):
        note = col.new_note(col.models.by_name("Basic") or col.models.all()[0])
        note.fields[0] = f"{deck} {i}"
        col.add_note(note, did)
        col.sched.set_due_date([note.cards()[0].id], str(day))
    return did


def noon() -> datetime:
    return datetime.combine(date.today(), time(12))


def settings(**changes) -> dict:  # type: ignore[no-untyped-def]
    return {"attive": True, "ora": "18:00", "mazzi": None, "anche_chiuso": True, **changes}


def test_off_by_default(addon, col) -> None:  # type: ignore[no-untyped-def]
    cards(col, "A", [0])
    config = json.loads((FOLDER / "config.json").read_text("utf8"))
    assert config["notifiche"]["attive"] is False
    assert addon.avvisi.prossimi(col, config, noon()) == []
    assert addon.avvisi.prossimi(col, {}, noon()) == []  # settings of 1.0.0


def test_only_the_chosen_decks(addon, col) -> None:  # type: ignore[no-untyped-def]
    a = cards(col, "A", [0, 0, 2])
    b = cards(col, "B", [0])
    cards(col, "C", [0])
    got = addon.avvisi.prossimi(col, {"notifiche": settings(mazzi=[a, b, 999])}, noon())
    assert got[0]["titolo"] == "Hai 3 carte da ripassare"
    assert got[0]["testo"] == "A: 2 carte\nB: 1 carta"
    assert [datetime.fromtimestamp(x["quando"]) for x in got[:3]] == [
        datetime.combine(date.today() + timedelta(days=k), time(18)) for k in range(3)]
    # what is not studied stays due; the third card comes on its day
    assert got[1]["testo"].startswith("A: 2 carte")
    assert got[2]["testo"].startswith("A: 3 carte")
    assert len(got) == addon.avvisi.GIORNI
    only_b = addon.avvisi.prossimi(col, {"notifiche": settings(mazzi=[b])}, noon())
    assert {x["testo"] for x in only_b} == {"B: 1 carta"}
    assert addon.avvisi.prossimi(col, {"notifiche": settings(mazzi=[])}, noon()) == []


def test_no_reminder_without_cards_or_after_its_time(addon, col) -> None:  # type: ignore[no-untyped-def]
    a = cards(col, "A", [3])
    cfg = {"notifiche": settings(mazzi=[a])}
    first = addon.avvisi.prossimi(col, cfg, noon())[0]
    assert datetime.fromtimestamp(first["quando"]).date() == date.today() + timedelta(days=3)
    b = cards(col, "B", [0])
    late = addon.avvisi.prossimi(col, {"notifiche": settings(mazzi=[b])}, noon() + timedelta(hours=7))
    assert datetime.fromtimestamp(late[0]["quando"]).date() == date.today() + timedelta(days=1)


def test_a_subdeck_counts_once(addon, col) -> None:  # type: ignore[no-untyped-def]
    sub = cards(col, "A::Sub", [0])
    a = cards(col, "A", [0])
    got = addon.avvisi.prossimi(col, {"notifiche": settings(mazzi=[a, sub])}, noon())
    assert got[0]["testo"] == "A: 2 carte"
    got = addon.avvisi.prossimi(col, {"notifiche": settings(mazzi=[sub])}, noon())
    assert got[0]["testo"] == "Sub: 1 carta"


def test_the_decks_daily_limit(addon, col) -> None:  # type: ignore[no-untyped-def]
    a = cards(col, "A", [0] * 5)
    conf = col.decks.config_dict_for_deck_id(a)
    conf["rev"]["perDay"] = 3
    col.decks.update_config(conf)
    got = addon.avvisi.prossimi(col, {"notifiche": settings(mazzi=[a])}, noon())
    assert [x["testo"] for x in got[:2]] == ["A: 3 carte"] * 2


def test_reviews_of_the_plan(addon, col) -> None:  # type: ignore[no-untyped-def]
    """Without a choice, the decks with a review plan; R1-R5 on their days."""
    cards(col, "Numeri", [0] * 8)
    cards(col, "Altro", [0])
    cfg = {"mazzi": {"Numeri": {"data_studio": date.today().isoformat()}}, "notifiche": settings()}
    addon.core.sincronizza(col, cfg)
    got = {(datetime.fromtimestamp(x["quando"]).date() - date.today()).days: x["testo"]
           for x in addon.avvisi.prossimi(col, cfg, noon())}
    assert [k for k, text in got.items() if "(R" in text] == [0, 1, 4, 11, 41]
    assert got[4].endswith("(R3)") and got[41] == "Numeri: 8 carte (R5)"
    assert "Altro" not in "".join(got.values())


def test_before_the_day_changes(addon, col) -> None:  # type: ignore[no-untyped-def]
    """Anki's day starts at 4: at 1 in the night tomorrow's cards aren't due."""
    a = cards(col, "A", [1])
    got = addon.avvisi.prossimi(col, {"notifiche": settings(mazzi=[a], ora="01:00")}, noon())
    assert datetime.fromtimestamp(got[0]["quando"]).date() == date.today() + timedelta(days=2)


def test_windows_task(addon) -> None:  # type: ignore[no-untyped-def]
    text = addon.windows.xml(time(7, 5), "C:\\Rossi & figli\\ripasso")
    task = xml.dom.minidom.parseString(text.replace('encoding="UTF-16"', ""))
    value = lambda tag: task.getElementsByTagName(tag)[0].firstChild.data  # noqa: E731
    assert value("StartBoundary").endswith("T07:05:00")
    assert '"C:\\Rossi & figli\\ripasso\\promemoria.ps1"' in value("Arguments").replace("/", "\\")
    assert value("RunLevel") == "LeastPrivilege"
    # Windows PowerShell reads a script without a mark as the local code page
    (FOLDER / "promemoria.ps1").read_text("ascii")
