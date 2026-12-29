"""Notifiche dei ripassi (logica, senza interfaccia): quali avvisi, quando e con quale testo.

Gli avvisi dei prossimi giorni si calcolano in anticipo, perché devono arrivare anche ad app chiusa.
Si rifanno a ogni cambiamento: se le carte di oggi sono finite, l'avviso di oggi sparisce.
"""
import json
import math
from datetime import date, datetime, time, timedelta

from . import core

GIORNI = 60
PREDEFINITE = {"attive": False, "ora": "18:00", "mazzi": None, "anche_chiuso": True}


def impostazioni(cfg):
    """mazzi: gli id scelti; None = tutti quelli con il ripasso programmato."""
    return {**PREDEFINITE, **(cfg.get("notifiche") or {})}


def ora_di(imp):
    try:
        ore, minuti = str(imp["ora"]).split(":")
        return time(int(ore), int(minuti))
    except ValueError:
        return time(18, 0)


def mazzi_scelti(col, cfg):
    """Gli id scelti che esistono ancora."""
    ids = impostazioni(cfg)["mazzi"]
    if ids is None:
        ids = [col.decks.id_for_name(n) for n in cfg.get("mazzi", {})]
    return [d for d in ids if d and col.decks.get(d, default=False)]


def _senza_doppioni(col, ids):
    """Un sottomazzo è già contato nel suo mazzo, se sono scelti entrambi."""
    nomi = {d: col.decks.name(d) for d in ids}
    return [d for d in ids if not any(nomi[d].startswith(n + "::") for n in nomi.values())]


def _carte_per_giorno(col, did):
    """[(giorno di Anki, carte)] delle carte da ripassare; quelle in apprendimento sono di oggi."""
    ids = ",".join(str(d) for d in [did] + [i for _, i in col.decks.children(did)])
    return col.db.all(
        f"select case when queue = 1 then {col.sched.today} when odid then odue else due end as g, count() "
        f"from cards where queue in (1, 2, 3) and (case when odid then odid else did end) in ({ids}) group by g")


def _massimo(col, did):
    if col.decks.get(did).get("dyn"):
        return 9999
    return col.decks.config_dict_for_deck_id(did)["rev"]["perDay"]


def _carte(n):
    return "1 carta" if n == 1 else f"{n} carte"


def _nome_breve(nome):
    return nome.split("::")[-1]


def prossimi(col, cfg, adesso=None, giorni=GIORNI):
    """[{quando: secondi, titolo, testo}] in ordine: uno al giorno, se c'è qualcosa da ripassare."""
    imp = impostazioni(cfg)
    if not imp["attive"]:
        return []
    adesso = adesso or datetime.now()
    inizio_oggi = col.sched.day_cutoff - 86400
    mazzi = []
    for did in _senza_doppioni(col, mazzi_scelti(col, cfg)):
        nome = col.decks.name(did)
        nodo = col.sched.deck_due_tree(did)
        gestito = nome if nome in cfg.get("mazzi", {}) else None
        mazzi.append({
            "nome": _nome_breve(nome),
            "oggi": nodo.learn_count + nodo.review_count if nodo else 0,
            "giorni": _carte_per_giorno(col, did),
            "massimo": _massimo(col, did),
            "ripassi": core.date_ripassi(cfg, core.stato_mazzo(cfg, gestito)) if gestito else {},
        })
    avvisi = []
    for k in range(giorni):
        quando = datetime.combine(adesso.date() + timedelta(days=k), ora_di(imp))
        if quando <= adesso:
            continue
        # il giorno di Anki cambia alle 4 di notte (o all'ora scelta), non a mezzanotte
        salto = math.floor((quando.timestamp() - inizio_oggi) / 86400)
        giorno = date.fromtimestamp(inizio_oggi) + timedelta(days=salto)
        righe, totale = [], 0
        for m in mazzi:
            n = m["oggi"] if salto <= 0 else min(
                sum(c for g, c in m["giorni"] if g <= col.sched.today + salto), m["massimo"])
            if n:
                totale += n
                di_oggi = [r for r, d in m["ripassi"].items() if d == giorno]
                righe.append(f"{m['nome']}: {_carte(n)}" + (f" ({', '.join(di_oggi)})" if di_oggi else ""))
        if totale:
            avvisi.append({"quando": int(quando.timestamp()),
                           "titolo": f"Hai {_carte(totale)} da ripassare", "testo": "\n".join(righe)})
    return avvisi


def scrivi(percorso, avvisi):
    """Per promemoria.ps1. Restituisce False se era già così."""
    testo = json.dumps({"avvisi": avvisi}, ensure_ascii=False)
    try:
        with open(percorso, encoding="utf8") as f:
            if f.read() == testo:
                return False
    except OSError:
        pass
    with open(percorso, "w", encoding="utf8") as f:
        f.write(testo)
    return True
