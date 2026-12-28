"""Avanti e indietro tra le flashcard, senza dover rispondere.

Scorrere non modifica le carte: quelle rimandate restano da fare oggi, con la stessa data.
"""
import json
import time

from anki.cards import Card
from anki.scheduler.v3 import QueuedCards
from aqt import gui_hooks, mw
from aqt.reviewer import Reviewer, ReviewerBottomBar, V3CardInfo
from aqt.utils import tooltip, tr

from .percorso import Percorso

ADDON = __name__
TUTTE = 9999

percorso = Percorso()
_mostra = None       # carta scelta da Avanti/Indietro o da Annulla
_risposto = False    # la prossima carta arriva dopo una risposta
_risposte = []       # (id, numero di risposte prima): per ritrovare la carta dopo Annulla
_passo_annulla = None


def _coda():
    """(coda di Anki, {id: carta in coda}, da fare, in attesa)"""
    coda = mw.col.sched.get_queued_cards(fetch_limit=TUTTE)
    adesso = time.time()
    per_id, da_fare, in_attesa = {}, [], []
    for q in coda.cards:
        per_id[q.card.id] = q
        attesa = q.queue == QueuedCards.LEARNING and q.card.due > adesso
        (in_attesa if attesa else da_fare).append(q.card.id)
    return coda, per_id, da_fare, in_attesa


# ------------------------------------------------------------------ scelta della carta

def _prendi_carta(self):
    """Sostituisce Reviewer._get_next_v3_card."""
    global _mostra, _risposto
    coda, per_id, da_fare, in_attesa = _coda()
    scelta, _mostra = _mostra, None
    dopo_risposta, _risposto = _risposto, False
    if not per_id:
        return
    if scelta not in per_id:
        # se Anki ricarica la schermata si resta sulla carta che si stava guardando
        corrente = self.previous_card.id if self.previous_card else None
        if corrente in per_id and not dopo_risposta:
            scelta = corrente
        else:
            scelta = percorso.prossima(da_fare, in_attesa)
            if percorso.nuovo_giro:
                tooltip("Ora tornano le carte che avevi rimandato.")
    una = QueuedCards(cards=[per_id[scelta]], new_count=coda.new_count,
                      learning_count=coda.learning_count, review_count=coda.review_count)
    self._v3 = V3CardInfo.from_queue(una)
    self.card = Card(self.mw.col, backend_card=self._v3.top_card().card)
    self.card.start_timer()


def _vai(direzione):
    global _mostra
    rev = mw.reviewer
    if mw.state != "review" or not rev.card or rev.state not in ("question", "answer"):
        return
    _, _, da_fare, in_attesa = _coda()
    if direzione == "avanti":
        cid = percorso.vai_avanti(rev.card.id, da_fare, in_attesa)
        if cid is None:
            tooltip("È l'unica carta rimasta per oggi.")
            return
        if percorso.nuovo_giro:
            tooltip("Hai visto tutte le carte: si ricomincia da quelle rimandate.")
    else:
        cid = percorso.vai_indietro(rev.card.id, da_fare, in_attesa)
        if cid is None:
            tooltip("Non ci sono carte precedenti ancora da fare.<br>"
                    "Per rifare l'ultima risposta premi Ctrl+Z.")
            return
    _mostra = cid
    rev.nextCard()


# ------------------------------------------------------------------ risposta e Annulla

def _prima_della_risposta(esito, reviewer, card):
    """Anki accetta risposte solo per la prima carta della coda. Riscrivere la carta così com'è
    gli fa ricostruire la coda, e la risposta vale per qualsiasi carta. Tutto finisce in un'unica
    voce di Annulla."""
    global _passo_annulla
    if esito[0]:
        _passo_annulla = mw.col.add_custom_undo_entry(tr.actions_answer_card())
        mw.col.update_card(mw.col.get_card(card.id))
        _risposte.append((card.id, card.reps))
    return esito


def _dopo_la_risposta(reviewer, card, ease):
    global _risposto
    _risposto = True
    percorso.risposta(card.id)


def _prossima_carta(self):
    """Avvolge Reviewer.nextCard: qui tutti i componenti hanno già finito con la risposta."""
    global _passo_annulla
    if _risposto and _passo_annulla is not None:
        try:
            mw.col.merge_undo_entries(_passo_annulla)
        except Exception:
            pass  # voce non più disponibile: la risposta è comunque salvata
        _passo_annulla = None
    _next_card_originale(self)


def _dopo_annulla(_cambi):
    """Con Ctrl+Z si torna sulla carta a cui si era risposto."""
    global _mostra
    if _risposte:
        cid, reps = _risposte[-1]
        try:
            annullata = mw.col.get_card(cid).reps == reps
        except Exception:
            annullata = False
        if annullata:
            _risposte.pop()
            _mostra = cid


def _fine():
    global _mostra, _risposto, _passo_annulla
    percorso.azzera()
    _risposte.clear()
    _mostra, _risposto, _passo_annulla = None, False, None


# ------------------------------------------------------------------ pulsanti e tasti

def _tasti():
    cfg = mw.addonManager.getConfig(ADDON) or {}
    return cfg.get("tasto_indietro", "Left"), cfg.get("tasto_avanti", "Right")


# in basso sulle domande e sulle risposte: allineati ai pulsanti di Anki, che hanno
# sopra una riga con i tempi o i conteggi; su uno schermo stretto restano solo le frecce
STILE = """<style>
.avanti-indietro { width: 1%; white-space: nowrap; vertical-align: bottom; }
@media (max-width: 583px) {
  .avanti-indietro span { display: none; }
  .avanti-indietro button { min-width: 44px; padding-left: 0; padding-right: 0; }
  /* con i quattro pulsanti di Anki (Ripeti … Facile) si stringe tutto, o Facile esce dallo schermo */
  .ai-stretti #middle td { padding-left: 0; padding-right: 0; }
  .ai-stretti #middle button { min-width: 0 !important; margin-left: 1px !important; margin-right: 1px !important;
    padding-left: 5px !important; padding-right: 5px !important; }
  .ai-stretti .avanti-indietro button { min-width: 38px; margin-left: 0 !important; margin-right: 0 !important; }
}
</style>"""


def _pulsanti(web_content, context):
    if not isinstance(context, ReviewerBottomBar):
        return
    nomi = {"Left": "←", "Right": "→"}
    ind, ava = (f" ({nomi.get(t, t)})" if t else "" for t in _tasti())

    # non la classe «stat» di Anki: sotto i 583 px (telefono) Anki nasconde quelle celle
    def cella(comando, testo, titolo):
        return ("<td align=center class=avanti-indietro>"
                f"<button title='{titolo}' aria-label='{titolo}' onclick=\"pycmd('{comando}');\">{testo}</button></td>")

    prima = cella("avanti_indietro:indietro", "◀<span> Indietro</span>", f"Carta precedente{ind}")
    dopo = cella("avanti_indietro:avanti", "<span>Avanti </span>▶", f"Carta successiva, senza rispondere{ava}")
    web_content.head += STILE
    web_content.body += f"""
<script>
(() => {{
  const m = document.getElementById("middle");
  m.insertAdjacentHTML("beforebegin", {json.dumps(prima)});
  m.insertAdjacentHTML("afterend", {json.dumps(dopo)});
  // una classe e non :has(), che le WebView di Android più vecchie non conoscono
  const conta = () => document.body.classList.toggle("ai-stretti", m.querySelectorAll("button").length > 2);
  new MutationObserver(conta).observe(m, {{childList: true, subtree: true}});
  conta();
}})();
</script>"""


def _messaggio(gestito, messaggio, context):
    if messaggio.startswith("avanti_indietro:"):
        _vai(messaggio.split(":", 1)[1])
        return True, None
    return gestito


def _scorciatoie(stato, scorciatoie):
    if stato == "review":
        ind, ava = _tasti()
        if ind:
            scorciatoie.append((ind, lambda: _vai("indietro")))
        if ava:
            scorciatoie.append((ava, lambda: _vai("avanti")))


_next_card_originale = Reviewer.nextCard
Reviewer.nextCard = _prossima_carta
Reviewer._get_next_v3_card = _prendi_carta

gui_hooks.reviewer_will_answer_card.append(_prima_della_risposta)
gui_hooks.reviewer_did_answer_card.append(_dopo_la_risposta)
gui_hooks.reviewer_will_end.append(_fine)
gui_hooks.state_did_undo.append(_dopo_annulla)
gui_hooks.state_shortcuts_will_change.append(_scorciatoie)
gui_hooks.webview_will_set_content.append(_pulsanti)
gui_hooks.webview_did_receive_js_message.append(_messaggio)
