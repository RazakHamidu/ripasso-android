"""Ripasso programmato R1-R5 con esercizi a varianti."""
from datetime import date

from aqt import gui_hooks, mw
from aqt.qt import QAction, QInputDialog
from aqt.utils import askUser, showInfo, tooltip

from . import core, notifiche

ADDON = __name__


def _cfg():
    return mw.addonManager.getConfig(ADDON)


def _salva(cfg):
    mw.addonManager.writeConfig(ADDON, cfg)


def sincronizza(mostra=False):
    if not mw.col:
        return
    cfg = _cfg()
    try:
        core.rimuovi_vecchio_filtrato(mw.col)
        msg = core.sincronizza(mw.col, cfg)
    except Exception as e:
        showInfo(f"Ripasso programmato: errore durante l'aggiornamento\n{e}")
        return
    _salva(cfg)
    if mostra and msg:
        tooltip("<br>".join(f"<b>{k.split('::')[-1]}</b>: {v}" for k, v in msg.items()), period=7000)
    mw.reset()


# ------------------------------------------------------------------ schermate

def _tabella(cfg, nome):
    st = core.stato_mazzo(cfg, nome)
    oggi = date.today()
    righe = []
    for r, giorno in core.date_ripassi(cfg, st).items():
        if giorno < oggi:
            stato, colore = "passato", "#888"
        elif giorno == oggi:
            stato, colore = "▶ oggi", "#1565c0"
        else:
            stato, colore = "in programma", "#888"
        righe.append(f"<tr><td style='padding:2px 10px'><b>{r}</b></td><td style='padding:2px 10px'>{giorno:%d/%m/%Y}</td>"
                     f"<td style='padding:2px 10px;color:{colore}'>{stato}</td></tr>")
    return (f"<div style='margin:14px auto;display:inline-block;text-align:left'>"
            f"<div style='font-weight:bold;margin-bottom:4px'>Ripasso programmato · {nome.split('::')[-1]}</div>"
            f"<table>{''.join(righe)}</table></div>")


def overview_html(overview, content):
    cfg = _cfg()
    nome = core.mazzo_gestito(mw.col, cfg, mw.col.decks.get_current_id())
    if nome:
        content.table += _tabella(cfg, nome)


def deckbrowser_html(browser, content):
    cfg = _cfg()
    cambiato = core.risolvi(mw.col, cfg)
    if cfg.get("ultimo_controllo") != date.today().isoformat():
        try:
            core.sincronizza(mw.col, cfg)
            cambiato = True
        except Exception:
            pass
    if cambiato:
        _salva(cfg)
    voci = [f"<div>{n.split('::')[-1]}: {core.riepilogo(cfg, n)}</div>" for n in cfg.get("mazzi", {})]
    if voci:
        content.stats += "<div style='margin-top:14px'><b>Ripasso programmato</b>" + "".join(voci) + "</div>"


# ------------------------------------------------------------------ menu

def _chiedi_data(titolo, testo, predefinita):
    data, ok = QInputDialog.getText(mw, titolo, testo, text=predefinita)
    if not ok:
        return None
    data = data.strip()
    if data:
        try:
            date.fromisoformat(data)
        except ValueError:
            showInfo("Data non valida. Usa il formato AAAA-MM-GG, per esempio 2026-12-13.")
            return None
    return data


def attiva(did):
    nome = mw.col.decks.name(did)
    data = _chiedi_data("Ripasso programmato",
                        f"Giorno in cui hai studiato «{nome.split('::')[-1]}» (AAAA-MM-GG).\nR1 cade lo stesso giorno.",
                        date.today().isoformat())
    if not data:
        return
    cfg = _cfg()
    core.stato_mazzo(cfg, nome).update({"id": did, "data_studio": data})
    _salva(cfg)
    sincronizza(mostra=True)


def cambia_studio(nome):
    cfg = _cfg()
    st = core.stato_mazzo(cfg, nome)
    data = _chiedi_data("Ripasso programmato", "Nuovo giorno di studio (AAAA-MM-GG). R1 cade lo stesso giorno.", st["data_studio"])
    if data:
        st["data_studio"] = data
        _salva(cfg)
        sincronizza(mostra=True)


def imposta_verifica(nome):
    cfg = _cfg()
    st = core.stato_mazzo(cfg, nome)
    data = _chiedi_data("Ripasso programmato",
                        "Data della verifica (AAAA-MM-GG). Lascia vuoto per toglierla.\nR5 verrà anticipato a qualche giorno prima.",
                        st.get("data_verifica", ""))
    if data is None:
        return
    st["data_verifica"] = data
    _salva(cfg)
    sincronizza(mostra=True)


def disattiva(nome):
    if askUser(f"Disattivare il ripasso programmato per «{nome.split('::')[-1]}»?\n"
               "Le carte restano dove sono; da ora in poi le programma Anki."):
        cfg = _cfg()
        cfg.get("mazzi", {}).pop(nome, None)
        _salva(cfg)
        mw.reset()


def menu_ingranaggio(menu, did):
    cfg = _cfg()
    nome = core.mazzo_gestito(mw.col, cfg, did)
    menu.addSeparator()
    if nome:
        menu.addAction("Ripasso programmato: data della verifica…", lambda: imposta_verifica(nome))
        menu.addAction("Ripasso programmato: cambia giorno di studio…", lambda: cambia_studio(nome))
        menu.addAction("Ripasso programmato: disattiva", lambda: disattiva(nome))
    elif not core.antenato_di_gestito(mw.col, cfg, did):
        menu.addAction("Ripasso programmato: attiva su questo mazzo…", lambda: attiva(did))
    notifiche.menu_ingranaggio(menu, did)


# ------------------------------------------------------------------ Giusta / Sbagliata

def _gestita(card):
    return bool(card) and bool(core.mazzo_gestito(mw.col, _cfg(), card.odid or card.did))


def pulsanti(buttons, reviewer, card):
    return ((1, "✗ Sbagliata"), (3, "✓ Giusta")) if _gestita(card) else buttons


def risposta(ease_tuple, reviewer, card):
    procedi, ease = ease_tuple
    if _gestita(card):
        ease = 1 if ease <= 2 else 3
    return procedi, ease


def dopo_risposta(reviewer, card, ease):
    # la carta passa subito al suo prossimo ripasso del calendario
    cfg = _cfg()
    nome = core.mazzo_gestito(mw.col, cfg, card.odid or card.did)
    if nome and ease >= 3:
        try:
            dr = core.date_ripassi(cfg, core.stato_mazzo(cfg, nome))
            core.programma_carte(mw.col, nome, dr, date.today(), [card.id])
        except Exception:
            pass


def _patch_tempi():
    from aqt.reviewer import Reviewer
    originale = Reviewer._buttonTime

    def _buttonTime(self, i, v3_labels):
        return "" if _gestita(self.card) else originale(self, i, v3_labels)

    Reviewer._buttonTime = _buttonTime


_patch_tempi()
azione = QAction("Ripasso programmato: aggiorna adesso", mw)
azione.triggered.connect(lambda: sincronizza(mostra=True))
mw.form.menuTools.addAction(azione)
notifiche.avvia()

gui_hooks.profile_did_open.append(lambda: sincronizza(mostra=True))
gui_hooks.sync_did_finish.append(lambda: sincronizza(mostra=False))
gui_hooks.reviewer_will_init_answer_buttons.append(pulsanti)
gui_hooks.reviewer_will_answer_card.append(risposta)
gui_hooks.reviewer_did_answer_card.append(dopo_risposta)
gui_hooks.overview_will_render_content.append(overview_html)
gui_hooks.deck_browser_will_render_content.append(deckbrowser_html)
gui_hooks.deck_browser_will_show_options_menu.append(menu_ingranaggio)
