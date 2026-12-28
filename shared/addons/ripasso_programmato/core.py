"""Ripasso programmato R1-R5 (logica, senza interfaccia).

Calendario fisso dalla data di studio: R1 = giorno 0, R2 = +1, R3 = +4, R4 = +11, R5 = +41
(oppure qualche giorno prima della verifica). Ogni carta ha i tag ripasso::Rn dei ripassi in cui
compare (R5 vale per tutte). Il componente non sospende nulla: assegna a ogni carta la data del suo
prossimo ripasso (sincronizzata anche sul telefono). Gli esercizi scelgono la variante dal campo
Calendario, che il componente tiene aggiornato.
"""
from datetime import date, timedelta

RIPASSI = ["R1", "R2", "R3", "R4", "R5"]
TAG_R = "ripasso::"
MARCA_VECCHIA = "ripasso::sospesa_auto"
PRESET = "Ripasso programmato"
CAMPO_CAL = "Calendario"
CAMPO_VARIANTE = "VarianteA"
IVL_MINIMO = 30  # dopo «Giusta» sul telefono la carta non torna prima del ripasso previsto


def _d(s):
    return date.fromisoformat(s) if s else None


def _q(nome):
    return nome.replace("\\", "\\\\").replace('"', '\\"')


def cerca_mazzo(nome):
    return f'"deck:{_q(nome)}"'


def stato_mazzo(cfg, nome):
    st = cfg.setdefault("mazzi", {}).setdefault(nome, {})
    st.setdefault("data_studio", date.today().isoformat())
    st.setdefault("data_verifica", "")
    for k in ("fatti", "in_corso"):  # chiavi della versione precedente
        st.pop(k, None)
    return st


def date_ripassi(cfg, st):
    """{R1: data, …, R5: data}: calendario fisso dalla data di studio."""
    gap = cfg.get("giorni_dopo_il_precedente", [0, 1, 3, 7, 30])
    giorno = _d(st["data_studio"])
    out = {}
    for i, r in enumerate(RIPASSI):
        giorno = giorno + timedelta(days=gap[i])
        out[r] = giorno
    if st.get("data_verifica"):
        prima = _d(st["data_verifica"]) - timedelta(days=cfg.get("giorni_prima_della_verifica", 2))
        out["R5"] = max(min(out["R5"], prima), out["R4"])
    return out


def ripassi_della_nota(note):
    rr = sorted({t.split("::", 1)[1] for t in note.tags if t.lower().startswith(TAG_R) and t.split("::", 1)[1] in RIPASSI[:4]})
    return rr + ["R5"]


# ---------------------------------------------------------------- impostazioni

def imposta_preset(col, did):
    conf = next((c for c in col.decks.all_config() if c["name"] == PRESET), None)
    if conf is None:
        conf = col.decks.get_config(col.decks.add_config_returning_id(PRESET))
    voluti = ((("new", "perDay"), 9999), (("rev", "perDay"), 9999), (("new", "bury"), False),
              (("rev", "bury"), False), (("new", "delays"), [1.0]), (("lapse", "delays"), [1.0]))
    if any(conf[a].get(b) != v for (a, b), v in voluti):
        for (a, b), v in voluti:
            conf[a][b] = v
        col.decks.update_config(conf)
    for d in [did] + [i for _, i in col.decks.children(did)]:
        mazzo = col.decks.get(d)
        if not mazzo.get("dyn") and mazzo.get("conf") != conf["id"]:
            mazzo["conf"] = conf["id"]
            col.decks.save(mazzo)


def assegna_tag_mancanti(col, nome):
    """Note senza ripasso::R1-R4: flashcard → un ripasso tra R1-R4 (bilanciato);
    esercizi con varianti → R1+R3 oppure R2+R4 (bilanciato)."""
    base = cerca_mazzo(nome)
    senza = col.find_notes(f"{base} -tag:{TAG_R}R1 -tag:{TAG_R}R2 -tag:{TAG_R}R3 -tag:{TAG_R}R4")
    conteggi = {}
    for nid in sorted(senza):
        note = col.get_note(nid)
        sotto = col.decks.name(note.cards()[0].did)
        if sotto not in conteggi:
            s = f'"deck:{_q(sotto)}" -"deck:{_q(sotto)}::*"'
            conteggi[sotto] = {r: len(col.find_notes(f"{s} tag:{TAG_R}{r}")) for r in RIPASSI[:4]}
        c = conteggi[sotto]
        if CAMPO_VARIANTE in note.keys():
            scelta = ["R1", "R3"] if c["R1"] + c["R3"] <= c["R2"] + c["R4"] else ["R2", "R4"]
        else:
            scelta = [min(RIPASSI[:4], key=lambda x: (c[x], x))]
        for r in scelta:
            c[r] += 1
            note.add_tag(f"{TAG_R}{r}")
        col.update_note(note)
    return len(senza)


def aggiorna_calendari(col, nome, date_r):
    """Scrive nel campo Calendario degli esercizi le date dei loro ripassi (per le varianti)."""
    cambiate = []
    for nid in col.find_notes(f'{cerca_mazzo(nome)} "{CAMPO_CAL}:*"'):
        note = col.get_note(nid)
        if CAMPO_CAL not in note.keys():
            continue
        valore = ",".join(date_r[r].isoformat() for r in ripassi_della_nota(note))
        if note[CAMPO_CAL] != valore:
            note[CAMPO_CAL] = valore
            cambiate.append(note)
    if cambiate:
        col.update_notes(cambiate)
    return len(cambiate)


def migra_versione_precedente(col, nome):
    cids = col.find_cards(f"{cerca_mazzo(nome)} tag:{MARCA_VECCHIA}")
    if cids:
        col.sched.unsuspend_cards(cids)
    nids = col.find_notes(f"{cerca_mazzo(nome)} tag:{MARCA_VECCHIA}")
    if nids:
        col.tags.bulk_remove(nids, MARCA_VECCHIA)


# ---------------------------------------------------------------- date delle carte

def _inizio_giorno(col, giorno, oggi):
    """Timestamp (s) dell'inizio del giorno Anki corrispondente a `giorno`."""
    return col.sched.day_cutoff - 86400 + (giorno - oggi).days * 86400


def _risposto_dal(col, cid, ts):
    return bool(col.db.scalar(
        "select 1 from revlog where cid=? and id>=? and type in (0,1,2,3) and ease>0 limit 1", cid, ts * 1000))


def programma_carte(col, nome, date_r, oggi, cids=None):
    """Porta ogni carta alla data del suo prossimo ripasso. Restituisce {giorni: n_carte}."""
    gruppi = {}
    oggi_num = col.sched.today
    for cid in (cids if cids is not None else col.find_cards(f"{cerca_mazzo(nome)} -is:suspended -is:buried")):
        card = col.get_card(cid)
        if card.queue in (1, 3):  # in apprendimento: lascia finire
            continue
        piano = sorted(date_r[r] for r in ripassi_della_nota(card.note()))
        prossima = next((g for g in piano if not _risposto_dal(col, cid, _inizio_giorno(col, g, oggi))), None)
        if prossima is None:
            continue  # tutti i ripassi fatti: lungo termine, decide Anki
        giorni = max((prossima - oggi).days, 0)
        if card.type == 2 and card.queue == 2 and card.due == oggi_num + giorni:
            continue
        gruppi.setdefault(giorni, []).append(cid)
    for giorni, cids in gruppi.items():
        col.sched.set_due_date(cids, str(giorni))
        carte = [col.get_card(c) for c in cids]
        for c in carte:
            c.ivl = max(c.ivl, IVL_MINIMO)
        col.update_cards(carte)
    return {g: len(c) for g, c in gruppi.items()}


# ---------------------------------------------------------------- mazzi

def risolvi(col, cfg):
    mazzi = cfg.get("mazzi", {})
    cambiato = False
    for nome in list(mazzi):
        st = mazzi[nome]
        did = st.get("id")
        if not (did and col.decks.get(did, default=False)):
            did = col.decks.id_for_name(nome)
        if not did:
            foglia = nome.split("::")[-1]
            simili = [d.id for d in col.decks.all_names_and_ids()
                      if d.name.split("::")[-1] == foglia and not col.decks.get(d.id).get("dyn")]
            did = simili[0] if len(simili) == 1 else None
        if not did:
            continue
        if st.get("id") != did:
            st["id"] = did
            cambiato = True
        nuovo = col.decks.name(did)
        if nuovo != nome:
            mazzi[nuovo] = mazzi.pop(nome)
            cambiato = True
    return cambiato


def antenato_di_gestito(col, cfg, did):
    nome = col.decks.name(did)
    return any(m.startswith(nome + "::") for m in cfg.get("mazzi", {}))


def mazzo_gestito(col, cfg, did):
    nome = col.decks.name(did)
    for m in cfg.get("mazzi", {}):
        if nome == m or nome.startswith(m + "::"):
            return m
    return None


def riepilogo(cfg, nome, oggi=None):
    oggi = oggi or date.today()
    dr = date_ripassi(cfg, stato_mazzo(cfg, nome))
    di_oggi = [r for r in RIPASSI if dr[r] == oggi]
    if di_oggi:
        return f"oggi {', '.join(di_oggi)}"
    futuri = [(dr[r], r) for r in RIPASSI if dr[r] > oggi]
    if futuri:
        g, r = min(futuri)
        return f"prossimo {r} il {g:%d/%m}"
    return "ripassi R1-R5 conclusi: ora studio a lungo termine"


def sincronizza(col, cfg, oggi=None):
    oggi = oggi or date.today()
    risolvi(col, cfg)
    messaggi = {}
    for nome in list(cfg.get("mazzi", {})):
        did = col.decks.id_for_name(nome)
        if not did:
            messaggi[nome] = "mazzo non trovato"
            continue
        st = stato_mazzo(cfg, nome)
        dr = date_ripassi(cfg, st)
        migra_versione_precedente(col, nome)
        imposta_preset(col, did)
        assegna_tag_mancanti(col, nome)
        aggiorna_calendari(col, nome, dr)
        programma_carte(col, nome, dr, oggi)
        messaggi[nome] = riepilogo(cfg, nome, oggi)
    cfg["ultimo_controllo"] = oggi.isoformat()
    return messaggi


def rimuovi_vecchio_filtrato(col, nome="Ripasso di oggi"):
    did = col.decks.id_for_name(nome)
    if did and col.decks.get(did).get("dyn"):
        col.decks.remove([did])
