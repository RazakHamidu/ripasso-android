"""Help › Informazioni su Ripasso: what an app built from Kioku has to say about
itself (AGPL-3.0: a modified version, its licence, where its source is) next to
Anki's own About. Only in an app whose flavor names its source
(KIOKU_SOURCE_URL, shared/ripasso.env); Kioku has none.

Such an app also starts with Anki's own update check off: it sends Ankitects an
ID of the installation at every start, and the Anki it offers can't be installed
here. Preferences turns it on."""

from __future__ import annotations

import html

from aqt.qt import QAction, QDialog, QDialogButtonBox, Qt, QTextBrowser, QVBoxLayout, qconnect

from . import flavor

BASE_URL = "https://github.com/krmanik/" + "kioku"  # whole: the build renames the word


def source_url() -> str:
    """The source of this very version, if it is a released one."""
    version = flavor.VERSION
    released = version and not version.startswith("0.0.0")
    return f"{flavor.SOURCE}/tree/v{version}" if released else flavor.SOURCE


def text() -> str:
    def link(url: str) -> str:
        return f'<a href="{html.escape(url)}">{html.escape(url)}</a>'

    # {base}: the original's name, which the build's renaming must not reach
    base = "Kio" + "ku"
    return f"""<h2>Ripasso {html.escape(flavor.VERSION)}</h2>
<p>Ripasso è una <b>versione modificata</b> di {base}, l'app che fa girare Anki per computer sul
telefono, con due estensioni già installate.</p>
<p>È un progetto indipendente: <b>non è affiliato</b> ad Anki né a {base}, e chi li sviluppa non lo ha
approvato.</p>
<p><b>Codice sorgente di questa versione</b><br>{link(source_url())}</p>
<p><b>Licenza</b><br>GNU AGPL, versione 3 (AGPL-3.0). Puoi usare, modificare e ridistribuire l'app alle
stesse condizioni. Nessuna garanzia.<br>{link(flavor.SOURCE + "/blob/main/LICENSE")}</p>
<p><b>Privacy</b><br>Nessuna pubblicità, nessun tracciamento.<br>{link(flavor.SOURCE + "/blob/main/PRIVACY.md")}</p>
<p><b>Riconoscimenti</b><br>{base}, di krmanik e collaboratori (AGPL-3.0): {link(BASE_URL)}<br>
Anki, di Ankitects Pty Ltd e collaboratori (AGPL-3.0): {link("https://github.com/ankitects/anki")}<br>
Qt, di The Qt Company e collaboratori (LGPL-3.0): {link("https://www.qt.io/licensing/")}<br>
PyQt6, di Riverbank Computing (GPL-3.0): {link("https://www.riverbankcomputing.com/software/pyqt/")}</p>"""


class About(QDialog):
    def __init__(self, parent) -> None:  # type: ignore[no-untyped-def]
        from aqt.utils import openLink

        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle("Informazioni su Ripasso")
        self.resize(340, 520)
        self.text = text()
        view = QTextBrowser(self)
        view.setOpenLinks(False)
        view.setHtml(self.text)
        qconnect(view.anchorClicked, openLink)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, self)
        qconnect(buttons.rejected, self.reject)
        layout = QVBoxLayout(self)
        layout.addWidget(view)
        layout.addWidget(buttons)


def install() -> None:
    if not flavor.SOURCE:
        return
    from aqt import gui_hooks
    from aqt.profiles import ProfileManager

    ProfileManager.check_for_updates = lambda self: self.meta.get("check_for_updates", False)  # type: ignore[method-assign]

    def setup() -> None:
        import aqt

        action = QAction("Informazioni su Ripasso", aqt.mw)
        qconnect(action.triggered, lambda: About(aqt.mw).open())
        aqt.mw.form.menuHelp.addAction(action)

    gui_hooks.main_window_did_init.append(setup)
