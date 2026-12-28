"""Quale carta mostrare (logica pura, senza Anki).

`da_fare` è la coda di oggi, nell'ordine di Anki; `in_attesa` sono le carte sbagliate da poco,
il cui minuto non è ancora passato: si mostrano solo se non resta altro.
"""


class Percorso:
    def __init__(self):
        self.azzera()

    def azzera(self):
        self.indietro = []     # carte viste prima di quella corrente
        self.avanti = []       # carte lasciate tornando indietro (l'ultima è la più vicina)
        self.saltate = set()   # carte rimandate in questo giro
        self.nuovo_giro = False

    def _scegli(self, da_fare, in_attesa, corrente=None):
        self.nuovo_giro = False
        presenti = set(da_fare) | set(in_attesa)
        while self.avanti:
            cid = self.avanti.pop()
            if cid in presenti and cid != corrente:
                return cid
        altre = [c for c in da_fare if c != corrente]
        for cid in altre:
            if cid not in self.saltate:
                return cid
        if altre:  # restano solo carte rimandate: si ricomincia il giro
            self.saltate.clear()
            self.nuovo_giro = True
            return altre[0]
        return next((c for c in in_attesa if c != corrente), None)

    def prossima(self, da_fare, in_attesa):
        """Dopo una risposta, o all'apertura del mazzo."""
        return self._scegli(da_fare, in_attesa)

    def vai_avanti(self, corrente, da_fare, in_attesa):
        """Rimanda la carta corrente. None se è l'unica rimasta."""
        if not self.avanti:
            self.saltate.add(corrente)
        cid = self._scegli(da_fare, in_attesa, corrente)
        if cid is not None:
            self.indietro.append(corrente)
        return cid

    def vai_indietro(self, corrente, da_fare, in_attesa):
        """Torna all'ultima carta vista ancora da fare. None se non ce ne sono."""
        presenti = set(da_fare) | set(in_attesa)
        while self.indietro:
            cid = self.indietro.pop()
            if cid in presenti and cid != corrente:
                self.avanti.append(corrente)
                return cid
        return None

    def risposta(self, cid):
        self.saltate.discard(cid)
        self.indietro = [c for c in self.indietro if c != cid]
        self.avanti = [c for c in self.avanti if c != cid]
