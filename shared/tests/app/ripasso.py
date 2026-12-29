# In-app tests of Ripasso (shared/ripasso.env): the two add-ons that come with
# the app, on real decks, through the screens a user touches. They use the
# helpers and the runner of suite.py: shared/tools/ripasso_apptest.py puts this
# file in place of its tests and sends both to the running app, and
# shared/tests/test_ripasso_app.py runs them in desktop Anki.
#
# Unlike suite.py they need a profile of their own: they import decks and leave
# them there, for the check after an app update (PHASE = "update").

import datetime

PHASE = globals().get("PHASE", "first")
MARKS = os.path.join(kioku_platform.documents_dir(), "ripasso-marks.json")
GIVEN = os.path.join(kioku_platform.documents_dir(), "ripasso-mazzi")  # real .apkg files, optional
DECKS = {"Numeri_naturali_e_interi": "Numeri naturali e interi",
         "Proprieta_divisibilita_interi": "Proprietà divisibilità interi"}
OFFSETS = {"R1": 0, "R2": 1, "R3": 4, "R4": 11, "R5": 41}
FOUR = "Ripasso test quattro pulsanti"
ADDONS = ("avanti_indietro", "ripasso_programmato")
imported = {}  # file name -> deck name in the collection


def addon():
    return sys.modules["ripasso_programmato"]


def today():
    return datetime.date.today()


def tagged(note) -> list[str]:
    return sorted(t.split("::")[1] for t in note.tags if t.startswith("ripasso::"))


def due_in(card) -> int:
    return card.due - col().sched.today


def save_marks(**new) -> None:
    marks = load_marks()
    marks.update(new)
    with open(MARKS, "w", encoding="utf8") as f:
        json.dump(marks, f)


def load_marks() -> dict:
    try:
        with open(MARKS, encoding="utf8") as f:
            return json.load(f)
    except OSError:
        return {}


def make_package(path: str, deck: str) -> None:
    """A deck like the user's: flashcards, and exercises with the fields the
    add-on knows (VarianteA, Calendario)."""
    from anki.collection import Collection, DeckIdLimit, ExportAnkiPackageOptions

    source = path + ".anki2"
    for old in (path, source):
        if os.path.exists(old):
            os.remove(old)
    c = Collection(source)
    try:
        did = c.decks.id(deck)
        basic = c.models.by_name("Basic") or c.models.all()[0]
        exercise = c.models.copy(basic, add=False)
        exercise["name"] = "Ripasso esercizio"
        for name in ("VarianteA", "Calendario"):
            c.models.add_field(exercise, c.models.new_field(name))
        c.models.add(exercise)
        exercise = c.models.by_name("Ripasso esercizio")
        for i in range(12):
            note = c.new_note(exercise if i >= 8 else basic)
            note.fields[0], note.fields[1] = f"{deck} domanda {i}", f"risposta {i}"
            if i >= 8:
                note["VarianteA"] = "variante"
            c.add_note(note, did)
        c.export_anki_package(
            out_path=path, limit=DeckIdLimit(did),
            options=ExportAnkiPackageOptions(with_scheduling=False, with_deck_configs=False,
                                             with_media=True, legacy=True))
    finally:
        c.close()


def answer_input(text: str) -> None:
    """Fill the add-on's question and press OK, once it is on the screen."""
    from aqt.qt import QInputDialog

    def look(tries: int = 40) -> None:
        for w in QApplication.topLevelWidgets():
            if isinstance(w, QInputDialog) and w.isVisible():
                w.setTextValue(text)
                w.accept()
                return
        if tries:
            QTimer.singleShot(250, lambda: look(tries - 1))

    QTimer.singleShot(250, look)


def gear_menu(did: int) -> dict:
    """{text: action} of the menu behind the deck's gear."""
    from aqt import gui_hooks
    from aqt.qt import QMenu

    gear_menu.menu = QMenu(mw)
    gui_hooks.deck_browser_will_show_options_menu(gear_menu.menu, did)
    return {a.text(): a for a in gear_menu.menu.actions() if a.text()}


BAR = """(() => JSON.stringify({width: document.documentElement.clientWidth,
  buttons: [...document.querySelectorAll('button')].map(b => {
    const r = b.getBoundingClientRect();
    return {text: b.innerText.trim().split('\\n')[0], title: b.title, ease: b.dataset.ease || '',
            arrow: !!b.closest('.avanti-indietro'), left: r.left, right: r.right, top: r.top, bottom: r.bottom};
  }).filter(b => b.right > b.left)}))()"""


def bar(what: str, count: int):
    """The review bar's visible buttons: `count` between the two arrows, none
    outside the screen, none over another."""
    web = mw.bottomWeb
    problem, page = "no answer", {}
    for _ in range(40):
        page = json.loads((yield Js(web, BAR)) or "{}")
        buttons = page.get("buttons", [])
        arrows = [b for b in buttons if b["arrow"]]
        middle = [b for b in buttons if b["ease"]] or [b for b in buttons if not b["arrow"] and b["title"]]
        problem = ""
        if len(arrows) != 2:
            problem = f"{len(arrows)} arrows"
        elif len([b for b in buttons if b["ease"]]) != (count if count > 1 else 0):
            problem = f"{len([b for b in buttons if b['ease']])} answer buttons, not {count}"
        for b in arrows + middle:
            if b["left"] < 0 or b["right"] > page["width"] + 0.5 or b["bottom"] > web.height() + 0.5:
                problem = f"{b['text']!r} {b['left']:.0f}-{b['right']:.0f}, bottom {b['bottom']:.0f}"
            if b["right"] - b["left"] < 30 or b["bottom"] - b["top"] < 20:
                problem = f"{b['text']!r} is too small"
        row = sorted(arrows + [b for b in buttons if b["ease"]], key=lambda b: b["left"])
        for a, b in zip(row, row[1:]):
            if a["right"] > b["left"] + 0.5:
                problem = f"{a['text']!r} covers {b['text']!r}"
        if not problem:
            break
        yield 0.25
    check(not problem, f"{what}: {problem} in a {page.get('width')}x{web.height()} bar")
    return page


def tap(arrow: str) -> Js:
    side = "Carta precedente" if arrow == "back" else "Carta successiva"
    return Js(mw.bottomWeb, f"document.querySelector('button[title^=\"{side}\"]').click(); 1")


def key(name: str) -> None:
    from aqt.qt import QKeySequence

    found = [s for s in mw.stateShortcuts if s.key() == QKeySequence(name)]
    check(len(found) == 1, f"{len(found)} shortcuts for {name}")
    found[0].activated.emit()


def open_deck(name: str):
    close_extra_windows()
    mw.moveToState("deckBrowser")
    yield Until(lambda: mw.state == "deckBrowser", 10, "deck list")
    yield 1  # its page has loaded, as when a finger opens the deck
    col().decks.select(col().decks.id_for_name(name))
    mw.moveToState("review")
    yield Until(lambda: mw.state == "review" and mw.reviewer.card and question_ready(), 20, "a question")


def show_answer():
    yield Until(question_ready, 15, "question shown")
    mw.reviewer._showAnswer()
    yield Until(answer_ready, 15, "answer shown")
    yield 0.4


# --- first start -------------------------------------------------------------


def t_installed():
    manager = mw.addonManager
    for name in ADDONS:
        check(name in manager.allAddons(), f"{name} is not installed")
        check(manager.isEnabled(name), f"{name} is off")
        check(name in sys.modules, f"{name} did not load")
    config = manager.getConfig("ripasso_programmato")
    check(config["mazzi"] == {}, f"decks in a new user's settings: {config['mazzi']}")
    check(config["giorni_dopo_il_precedente"] == [0, 1, 3, 7, 30], "other intervals than R1-R5's")
    yield 0
    return "both add-ons on, no decks in the settings"


def t_import():
    """Both decks, through the import screen."""
    from aqt.import_export import importing

    os.makedirs(WORK, exist_ok=True)
    kinds = []
    for file, deck in DECKS.items():
        path = os.path.join(GIVEN, file + ".apkg")
        real = os.path.exists(path)
        if not real:
            path = os.path.join(WORK, file + ".apkg")
            make_package(path, deck)
        kinds.append("real" if real else "sample")
        cards = col().card_count()
        names = {d.name for d in col().decks.all_names_and_ids()}
        importing.import_file(mw, path)
        yield Until(lambda: windows_of("ImportDialog"), 20, "import screen")
        web = web_in(windows_of("ImportDialog")[0])
        pressed = False
        for _ in range(60):
            pressed = yield Js(web, deep_js(
                "const b = deep('button').find(b => /^import/i.test(b.innerText.trim()));"
                " if (b) b.click(); return !!b;"))
            if pressed:
                break
            yield 0.5
        check(bool(pressed), "no Import button")
        yield Until(lambda: col().card_count() > cards, 60, f"cards of {file}")
        yield 1
        close_extra_windows()
        new = sorted({d.name for d in col().decks.all_names_and_ids()} - names, key=len)
        check(bool(new), f"{file}: no new deck")
        imported[file] = new[0].split("::")[0]
        check(real or col().card_count() == cards + 12, f"{col().card_count() - cards} cards of 12")
    save_marks(imported=imported)
    return ", ".join(f"{n} ({k})" for n, k in zip(imported.values(), kinds))


t_import.timeout = 240


def t_four_buttons():
    """A deck the add-on doesn't manage keeps Anki's four buttons, with the
    arrows next to them."""
    did = col().decks.id(FOUR)
    for i in range(3):
        note = col().new_note(col().models.all()[0])
        note.fields[0] = f"quattro {i}"
        note.fields[1] = "x"
        col().add_note(note, did)
    yield from open_deck(FOUR)
    yield from bar("question", 1)
    yield from show_answer()
    page = yield from bar("answer", 4)
    return f"4 answer buttons and both arrows in {page['width']}px"


def t_activate():
    """The gear's menu turns the review plan on; every card gets the day of its
    first review."""
    for name in imported.values():
        did = col().decks.id_for_name(name)
        actions = gear_menu(did)
        text = "Ripasso programmato: attiva su questo mazzo…"
        check(text in actions, f"gear menu: {list(actions)}")
        answer_input(today().isoformat())
        actions[text].trigger()
        yield Until(lambda: name in mw.addonManager.getConfig("ripasso_programmato")["mazzi"], 20, "the plan")
        yield 0.5
        cids = col().find_cards(f'"deck:{name}"')
        for cid in cids:
            card = col().get_card(cid)
            plan = [r for r in tagged(card.note()) if r in OFFSETS] + ["R5"]
            check(len(plan) > 1, f"a note without its review: {card.note().tags}")
            want = min(OFFSETS[r] for r in plan)
            check(card.type == 2 and due_in(card) == want,
                  f"{plan}: due in {due_in(card)} days, not {want}")
    return "every card is due on its first review's day"


def t_dates():
    """R1-R5 on +0, +1, +4, +11, +41, and R5 before a test."""
    a, name = addon(), next(iter(imported.values()))
    cfg = a._cfg()
    dates = a.core.date_ripassi(cfg, a.core.stato_mazzo(cfg, name))
    got = {r: (d - today()).days for r, d in dates.items()}
    check(got == OFFSETS, f"{got}")
    col().decks.select(col().decks.id_for_name(name))
    mw.moveToState("overview")
    text = ""
    for _ in range(30):
        text = (yield body_text(mw.web)) or ""
        if "R5" in text:
            break
        yield 0.3
    for r, days in OFFSETS.items():
        shown = f"{today() + datetime.timedelta(days=days):%d/%m/%Y}"
        check(r in text and shown in text, f"overview doesn't show {r} {shown}")
    text = "Ripasso programmato: data della verifica…"
    answer_input((today() + datetime.timedelta(days=30)).isoformat())
    gear_menu(col().decks.id_for_name(name))[text].trigger()
    yield 1
    cfg = a._cfg()
    dates = a.core.date_ripassi(cfg, a.core.stato_mazzo(cfg, name))
    check((dates["R5"] - today()).days == 28, f"R5 with a test in 30 days: {dates['R5']}")
    answer_input("")
    gear_menu(col().decks.id_for_name(name))[text].trigger()
    yield 1
    cfg = a._cfg()
    dates = a.core.date_ripassi(cfg, a.core.stato_mazzo(cfg, name))
    check((dates["R5"] - today()).days == 41, "R5 without the test")
    return "+0 +1 +4 +11 +41 days; two days before a test"


def t_arrows():
    """The arrows and the arrow keys change card and answer nothing."""
    name = next(iter(imported.values()))
    yield from open_deck(name)
    yield from bar("question", 1)
    reviews = col().db.scalar("select count() from revlog")
    before = col().db.all("select id, due, ivl, queue, reps from cards order by id")
    first = mw.reviewer.card.id
    yield tap("next")
    yield Until(lambda: mw.reviewer.card.id != first and question_ready(), 10, "the next card")
    second = mw.reviewer.card.id
    yield from bar("question after the arrow", 1)
    yield tap("back")
    yield Until(lambda: mw.reviewer.card.id == first and question_ready(), 10, "the first card again")
    key("Right")
    yield Until(lambda: mw.reviewer.card.id == second and question_ready(), 10, "the next card (key)")
    yield from show_answer()  # from the answer too
    yield tap("back")
    yield Until(lambda: mw.reviewer.card.id == first and question_ready(), 10, "back from an answer")
    key("Right")
    yield Until(lambda: mw.reviewer.card.id == second, 10, "the next card (key)")
    key("Left")
    yield Until(lambda: mw.reviewer.card.id == first, 10, "the first card (key)")
    check(col().db.scalar("select count() from revlog") == reviews, "an arrow answered a card")
    check(col().db.all("select id, due, ivl, queue, reps from cards order by id") == before,
          "an arrow changed a card")
    return "next, back, both keys; no review logged, no card changed"


def answers(cid: int) -> list:
    """The answers given to a card. The add-on moves the card's date right after
    Giusta, and Anki logs that as well, with ease 0."""
    return col().db.list("select ease from revlog where cid = ? and ease > 0 order by id", cid)


def t_right():
    """Giusta: the card moves to the next review of its plan."""
    name = next(iter(imported.values()))
    yield from open_deck(name)
    yield tap("next")  # not the first of Anki's queue
    yield 1
    yield from show_answer()
    page = yield from bar("answer", 2)
    texts = [b["text"] for b in page["buttons"] if b["ease"]]
    check(texts == ["✗ Sbagliata", "✓ Giusta"], f"answer buttons: {texts}")
    card = mw.reviewer.card
    plan = sorted(OFFSETS[r] for r in tagged(card.note()) + ["R5"] if r in OFFSETS)
    given = answers(card.id)
    total = col().db.scalar("select count() from revlog where ease > 0")
    yield Js(mw.bottomWeb, "document.querySelector('[data-ease=\"3\"]').click(); 1")
    yield Until(lambda: len(answers(card.id)) > len(given), 10, "the review logged")
    yield 1
    check(answers(card.id) == given + [3], f"answers logged: {answers(card.id)}")
    check(col().db.scalar("select count() from revlog where ease > 0") == total + 1, "another card was answered too")
    after = col().get_card(card.id)
    want = next(d for d in plan if d > 0)
    check(due_in(after) == want, f"due in {due_in(after)} days, not {want} (plan {plan})")
    save_marks(right=[card.id, after.due])
    return f"next review in {want} days"


def t_wrong():
    """Sbagliata: the card comes back today; Undo takes the answer back."""
    name = next(iter(imported.values()))
    yield from open_deck(name)
    for undo in (True, False):
        yield from show_answer()
        card = mw.reviewer.card
        reviews = revlog_count(card.id)
        yield Js(mw.bottomWeb, "document.querySelector('[data-ease=\"1\"]').click(); 1")
        yield Until(lambda: revlog_count(card.id) == reviews + 1, 10, "the review logged")
        yield 1
        ease = col().db.scalar("select ease from revlog where cid = ? order by id desc limit 1", card.id)
        check(ease == 1, f"logged as {ease}")
        check(col().get_card(card.id).queue == 1, "not due again today")
        if undo:
            mw.undo()
            yield Until(lambda: revlog_count(card.id) == reviews, 10, "the answer undone")
            yield Until(lambda: mw.reviewer.card.id == card.id and question_ready(), 10, "the same card")
    return "back today; undo brings the card back"


def t_width():
    """The deck list and a deck's page fit the screen."""
    wide = []
    js = ("JSON.stringify([document.documentElement.scrollWidth, document.documentElement.clientWidth,"
          " Math.max(0, ...[...document.querySelectorAll('button, #study, td.decktd, td.opts')]"
          ".map(b => b.getBoundingClientRect().right))])")
    for state in ("deckBrowser", "overview"):
        mw.moveToState(state)
        yield 2
        scroll, width, right = json.loads((yield Js(mw.web, js)))
        if max(scroll, right) > width + 1:
            wide.append(f"{state}: {max(scroll, right):.0f}px in {width}px")
    check(not wide, "; ".join(wide))
    return f"fits {width}px"


def t_about():
    from aqt.qt import QDialog

    actions = [a for a in mw.form.menuHelp.actions() if a.text() == "Informazioni su Ripasso"]
    check(len(actions) == 1, "no Informazioni su Ripasso in the Help menu")
    check(not mw.pm.check_for_updates(), "Anki's update check (it sends an ID) is on by default")
    actions[0].trigger()
    yield Until(lambda: [w for w in windows_of("About") if isinstance(w, QDialog)], 10, "the window")
    text = windows_of("About")[0].text
    for word in ("AGPL", "Kioku", "versione modificata", "non è affiliato",
                 "https://github.com/RazakHamidu/ripasso-android"):
        check(word in text, f"{word!r} is missing")
    yield 1  # as a finger: closing a window while Android first draws it can hang (NOTE.md)
    close_extra_windows()
    return "licence, credits, source link"


def t_reminders():
    """Reminders: off for a new user, chosen by deck from the gear or the window."""
    from aqt.qt import Qt, QTime
    import kioku_platform

    module = sys.modules["ripasso_programmato.notifiche"]
    check(module.programma == [], "reminders without being asked")
    first, second = list(imported.values())[:2]
    actions = gear_menu(col().decks.id_for_name(first))
    actions["Notifiche: attiva per questo mazzo"].trigger()
    yield Until(lambda: module.programma, 10, "the reminders")
    texts = "".join(a["testo"] for a in module.programma)
    check(first in texts and second not in texts, f"reminders of other decks: {texts[:200]}")
    check("(R3)" in texts and "(R5)" in texts, "the plan's reviews are not named")
    check("Notifiche: disattiva per questo mazzo" in gear_menu(col().decks.id_for_name(first)), "gear menu")
    [a for a in mw.form.menuTools.actions() if a.text().startswith("Notifiche dei ripassi")][0].trigger()
    yield Until(lambda: windows_of("Notifiche"), 10, "the window")
    yield 1
    w = windows_of("Notifiche")[0]
    if os.path.isdir(WORK):
        w.grab().save(os.path.join(WORK, "notifiche.png"))
    check(w.width() <= mw.width() and w.minimumSizeHint().width() <= mw.width(),
          f"the window needs {w.minimumSizeHint().width()}px of {mw.width()}")
    rows = {w.mazzi.item(i).text().strip(): w.mazzi.item(i) for i in range(w.mazzi.count())}
    on = [n for n, r in rows.items() if r.checkState() == Qt.CheckState.Checked]
    check(on == [first] and {second, FOUR} <= set(rows), f"on: {on} of {list(rows)}")
    w.mazzi.itemClicked.emit(rows[second])  # a tap on its row
    w.ora.setTime(QTime(7, 30))
    w.accept()
    yield Until(lambda: second in "".join(a["testo"] for a in module.programma), 10, "the second deck")
    hours = {datetime.datetime.fromtimestamp(a["quando"]).strftime("%H:%M") for a in module.programma}
    check(hours == {"07:30"}, f"at {hours}")
    check(FOUR not in "".join(a["testo"] for a in module.programma), "a deck nobody chose")
    check(kioku_platform.reminders_allowed(), "Android blocks the reminders")
    return f"{len(module.programma)} days ahead, two decks of {len(rows)}"


def t_leave():
    """What an update of the app must not touch."""
    manager = mw.addonManager
    mine = os.path.join(manager.addonsFolder(), "mia_estensione")
    os.makedirs(os.path.join(mine, "user_files"), exist_ok=True)
    with open(os.path.join(mine, "__init__.py"), "w", encoding="utf8") as f:
        f.write("ATTIVA = True\n")
    with open(os.path.join(mine, "user_files", "dati.txt"), "w", encoding="utf8") as f:
        f.write("miei")
    config = manager.getConfig("avanti_indietro")
    config["tasto_avanti"] = "PgDown"
    manager.writeConfig("avanti_indietro", config)
    mw.moveToState("deckBrowser")
    yield 1
    save_marks(cards=col().card_count(), notes=col().note_count(),
               reviews=col().db.scalar("select count() from revlog"),
               decks=sorted(manager.getConfig("ripasso_programmato")["mazzi"]))
    box = {}
    QTimer.singleShot(0, lambda: mw.unloadProfile(lambda: box.update(done=True)))
    yield Until(lambda: box, 60, "the profile closed")
    # ripasso_device.sh waits for the first of these with the app in the
    # background, then closes it and waits for the second
    import kioku_platform

    now = int(time.time() * 1000)
    kioku_platform.set_reminders([{"at": now + s * 1000, "title": t, "text": "Numeri: 3 carte (R2)"}
                                  for s, t in ((25, "Prova in secondo piano"), (150, "Prova ad app chiusa"),
                                               (172800, "Dopodomani"))])
    return "a third add-on, a changed setting; profile closed"


# --- after an update of the app ----------------------------------------------


def t_kept():
    marks, manager = load_marks(), mw.addonManager
    check(bool(marks), "no marks: the first phase did not end")
    check(col().card_count() == marks["cards"], f"{col().card_count()} cards, were {marks['cards']}")
    check(col().note_count() == marks["notes"], f"{col().note_count()} notes, were {marks['notes']}")
    reviews = col().db.scalar("select count() from revlog where ease > 0")
    check(reviews >= 2, f"{reviews} reviews left")
    cid, due = marks["right"]
    check(col().get_card(cid).due == due, "the answered card moved")
    check(sorted(manager.getConfig("ripasso_programmato")["mazzi"]) == marks["decks"], "the review plans changed")
    check(manager.getConfig("avanti_indietro")["tasto_avanti"] == "PgDown", "a setting was reset")
    check(sys.modules["mia_estensione"].ATTIVA, "the user's own add-on is gone")
    with open(os.path.join(manager.addonsFolder(), "mia_estensione", "user_files", "dati.txt"), encoding="utf8") as f:
        check(f.read() == "miei", "the add-on's files changed")
    yield 0
    return f"{marks['cards']} cards, plans, settings and add-ons as before"


FIRST = [
    ("version", t_version),
    ("installed", t_installed),
    ("import", t_import),
    ("four-buttons", t_four_buttons),
    ("activate", t_activate),
    ("dates", t_dates),
    ("arrows", t_arrows),
    ("right", t_right),
    ("wrong", t_wrong),
    ("width", t_width),
    ("about", t_about),
    ("reminders", t_reminders),
    ("leave", t_leave),
]
TESTS = FIRST if PHASE == "first" else [("version", t_version), ("kept", t_kept)]
ALWAYS = set()
NEEDS = {}
