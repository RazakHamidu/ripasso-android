"""Notifiche dei ripassi: impostazioni, scelta dei mazzi e consegna.

- Ripasso su Android: Android stesso, anche ad app chiusa (KiokuReminders.java).
- Windows: anche con Anki chiuso, se richiesto (windows.py); altrimenti come sotto.
- Altri computer: con Anki aperto, anche ridotto a icona.
"""
import os
import time
from datetime import datetime, timedelta

from aqt import gui_hooks, mw
from aqt.qt import (QAction, QApplication, QCheckBox, QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QListWidget,
                    QListWidgetItem, QPushButton, QSystemTrayIcon, Qt, QTime, QTimeEdit, QTimer, QVBoxLayout)
from aqt.utils import showWarning, tooltip

from . import avvisi, windows

ADDON = __name__.split(".")[0]
DATI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "user_files")
RITARDO = 1500  # ms: dopo più cambiamenti di fila si ricalcola una volta sola

programma = []   # gli ultimi avvisi calcolati
_icona = None
_ultimo = 0      # l'ultimo mostrato con Anki aperto


def _telefono():
    try:
        import kioku_platform
    except ImportError:
        return None
    return kioku_platform if hasattr(kioku_platform, "set_reminders") else None


def _cfg():
    return mw.addonManager.getConfig(ADDON)


def _impostazioni():
    return avvisi.impostazioni(_cfg())


def _con_attivita(imp):
    return bool(imp["attive"] and imp["anche_chiuso"] and windows.disponibile() and not _telefono())


# ------------------------------------------------------------------ calcolo e consegna

def aggiorna():
    """Ricalcola gli avvisi e li affida a chi li mostrerà."""
    global programma
    _attesa.stop()
    if not mw.col:
        return
    try:
        telefono = _telefono()
        # sul computer resta anche l'avviso appena scaduto: chi lo mostra può partire qualche secondo dopo
        margine = timedelta(0) if telefono else timedelta(minutes=5)
        programma = avvisi.prossimi(mw.col, _cfg(), datetime.now() - margine)
        if telefono:
            telefono.set_reminders([{"at": a["quando"] * 1000, "title": a["titolo"], "text": a["testo"]}
                                    for a in programma])
        elif windows.disponibile():
            os.makedirs(DATI, exist_ok=True)
            avvisi.scrivi(os.path.join(DATI, "avvisi.json"), programma)
    except Exception as e:
        print("Ripasso programmato, notifiche:", repr(e))


def _mostra(titolo, testo):
    """Un avviso del computer, con Anki aperto."""
    global _icona
    if _icona is None:
        _icona = QSystemTrayIcon(mw.windowIcon(), mw)
        _icona.messageClicked.connect(lambda: (mw.showNormal(), mw.activateWindow()))
    _icona.show()
    _icona.showMessage(titolo, testo, mw.windowIcon(), 15000)
    QTimer.singleShot(60000, _icona.hide)


def _controlla():
    global _ultimo
    if _telefono() or not programma or _con_attivita(_impostazioni()):
        return
    adesso = time.time()
    scaduti = [a for a in programma if _ultimo < a["quando"] <= adesso]
    if scaduti:
        _ultimo = scaduti[-1]["quando"]
        if adesso - _ultimo < 20 * 3600:
            _mostra(scaduti[-1]["titolo"], scaduti[-1]["testo"])
        aggiorna()


def prova():
    telefono = _telefono()
    if telefono:
        telefono.test_reminder("Notifiche attive", "Gli avvisi dei ripassi arriveranno qui.")
    elif windows.disponibile():
        windows.prova()
    else:
        _mostra("Notifiche attive", "Gli avvisi dei ripassi arriveranno qui.")


def salva(imp):
    """Salva le impostazioni e le applica."""
    global _ultimo
    _ultimo = time.time()  # un'ora appena passata vale da domani
    cfg = _cfg()
    cfg["notifiche"] = imp
    mw.addonManager.writeConfig(ADDON, cfg)
    telefono = _telefono()
    if telefono:
        if imp["attive"]:
            telefono.request_reminders()
    elif windows.disponibile():
        os.makedirs(DATI, exist_ok=True)
        with open(os.path.join(DATI, "ultimo.txt"), "w") as f:
            f.write(str(int(_ultimo)))
        if not _con_attivita(imp):
            windows.togli()
        elif not windows.pianifica(avvisi.ora_di(imp)):
            imp["anche_chiuso"] = False
            mw.addonManager.writeConfig(ADDON, cfg)
            showWarning("Windows non ha permesso di creare l'attività pianificata.\n"
                        "Le notifiche arriveranno solo con Anki aperto.")
    aggiorna()


# ------------------------------------------------------------------ finestra

class Notifiche(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle("Notifiche dei ripassi")
        self.resize(min(340, parent.width()), 520)
        cfg, imp = _cfg(), _impostazioni()
        self.attive = QCheckBox("Attiva le notifiche")
        self.attive.setChecked(imp["attive"])
        self.ora = QTimeEdit(QTime(avvisi.ora_di(imp).hour, avvisi.ora_di(imp).minute))
        self.ora.setDisplayFormat("HH:mm")
        riga = QHBoxLayout()
        riga.addWidget(QLabel("Alle ore"))
        riga.addWidget(self.ora, 1)
        self.mazzi = QListWidget()
        self.mazzi.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)  # nomi lunghi: «…»
        self.mazzi.setStyleSheet("QListWidget::item { padding: 8px 2px; }")  # righe comode per un dito
        scelti = set(avvisi.mazzi_scelti(mw.col, cfg))
        for d in sorted(mw.col.decks.all_names_and_ids(skip_empty_default=True, include_filtered=False),
                        key=lambda d: d.name.lower().split("::")):
            foglia, livello = d.name.split("::")[-1], d.name.count("::")
            voce = QListWidgetItem("    " * livello + foglia)
            voce.setToolTip(d.name)
            voce.setData(Qt.ItemDataRole.UserRole, d.id)
            # si tocca tutta la riga, non solo il quadratino
            voce.setFlags(Qt.ItemFlag.ItemIsEnabled)
            voce.setCheckState(Qt.CheckState.Checked if d.id in scelti else Qt.CheckState.Unchecked)
            self.mazzi.addItem(voce)
        self.mazzi.itemClicked.connect(self._cambia)
        self.chiuso = QCheckBox("Anche con Anki chiuso")
        self.chiuso.setToolTip("Aggiunge un'attività all'Utilità di pianificazione di Windows")
        self.chiuso.setChecked(imp["anche_chiuso"])
        self.chiuso.setVisible(windows.disponibile() and not _telefono())
        nota = QLabel()
        nota.setWordWrap(True)
        telefono = _telefono()
        if telefono:
            nota.setText("Arrivano anche ad app chiusa. Android può ritardarle di qualche minuto.")
            if imp["attive"] and not telefono.reminders_allowed():
                nota.setText("<b>Android sta bloccando le notifiche</b>: consentile in Impostazioni › App › "
                             "Ripasso › Notifiche.")
        elif not windows.disponibile():
            nota.setText("Arrivano con Anki aperto, anche ridotto a icona.")
        nota.setVisible(bool(nota.text()))
        tasto = QPushButton("Invia una prova")
        tasto.setAutoDefault(False)
        tasto.clicked.connect(self._prova)
        pulsanti = QDialogButtonBox()
        pulsanti.addButton("Salva", QDialogButtonBox.ButtonRole.AcceptRole)
        pulsanti.addButton("Annulla", QDialogButtonBox.ButtonRole.RejectRole)
        pulsanti.accepted.connect(self.accept)
        pulsanti.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addWidget(self.attive)
        layout.addLayout(riga)
        layout.addWidget(QLabel("Mazzi:"))
        layout.addWidget(self.mazzi)
        layout.addWidget(self.chiuso)
        layout.addWidget(nota)
        layout.addWidget(tasto)
        layout.addWidget(pulsanti)

    def _cambia(self, voce):
        acceso = voce.checkState() == Qt.CheckState.Checked
        voce.setCheckState(Qt.CheckState.Unchecked if acceso else Qt.CheckState.Checked)

    def _prova(self):
        telefono = _telefono()
        if telefono and not telefono.reminders_allowed():
            telefono.request_reminders()
            tooltip("Consenti le notifiche, poi riprova.", parent=self)
            return
        prova()

    def scelti(self):
        voci = [self.mazzi.item(i) for i in range(self.mazzi.count())]
        return [v.data(Qt.ItemDataRole.UserRole) for v in voci if v.checkState() == Qt.CheckState.Checked]

    def accept(self):
        if self.attive.isChecked() and not self.scelti():
            tooltip("Scegli almeno un mazzo.", parent=self)
            return
        salva({"attive": self.attive.isChecked(), "ora": self.ora.time().toString("HH:mm"),
               "mazzi": self.scelti(), "anche_chiuso": self.chiuso.isChecked()})
        super().accept()


def apri():
    if mw.col:
        Notifiche(mw).open()


def cambia_mazzo(did):
    """Dall'ingranaggio: questo mazzo sì o no."""
    cfg, imp = _cfg(), _impostazioni()
    scelti = avvisi.mazzi_scelti(mw.col, cfg)
    nome = mw.col.decks.name(did).split("::")[-1]
    if imp["attive"] and did in scelti:
        imp["mazzi"] = [d for d in scelti if d != did]
        messaggio = f"Niente più notifiche per «{nome}»."
    else:
        # se erano spente si riparte da questo mazzo solo
        imp["mazzi"] = ([d for d in scelti if d != did] if imp["attive"] else []) + [did]
        imp["attive"] = True
        messaggio = f"Notifiche attive per «{nome}», ogni giorno alle {imp['ora']}."
    salva(imp)
    tooltip(messaggio)


def menu_ingranaggio(menu, did):
    if mw.col.decks.get(did).get("dyn"):
        return
    attivo = _impostazioni()["attive"] and did in avvisi.mazzi_scelti(mw.col, _cfg())
    menu.addAction("Notifiche: disattiva per questo mazzo" if attivo else "Notifiche: attiva per questo mazzo",
                   lambda: cambia_mazzo(did))


# ------------------------------------------------------------------ quando ricalcolare

_attesa = QTimer(mw)
_attesa.setSingleShot(True)
_attesa.timeout.connect(aggiorna)
_orologio = QTimer(mw)
_orologio.timeout.connect(_controlla)


def _presto(*_):
    _attesa.start(RITARDO)


def _stato_app(stato):
    # l'app passa in secondo piano: Android può chiuderla, si calcola subito
    if stato != Qt.ApplicationState.ApplicationActive and _attesa.isActive():
        aggiorna()


def _eliminazione(_finestra, moduli):
    if ADDON in moduli and windows.disponibile():
        windows.togli()


def avvia():
    azione = QAction("Notifiche dei ripassi…", mw)
    azione.triggered.connect(apri)
    mw.form.menuTools.addAction(azione)
    gui_hooks.profile_did_open.append(_presto)
    gui_hooks.operation_did_execute.append(_presto)
    gui_hooks.sync_did_finish.append(_presto)
    gui_hooks.profile_will_close.append(aggiorna)
    gui_hooks.addons_dialog_will_delete_addons.append(_eliminazione)
    QApplication.instance().applicationStateChanged.connect(_stato_app)
    _orologio.start(20000)
