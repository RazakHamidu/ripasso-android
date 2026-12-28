# Ripasso: stato del lavoro (28 dicembre 2026)

Base: [krmanik/kioku](https://github.com/krmanik/kioku), commit `953943b` (26/12/2026, dopo la
0.2.15), con Anki 26.11. Le modifiche sono nel ramo `main`, in cima alla storia di Kioku.
Identificativo dell'app: `io.github.razakhamidu.ripasso` (definitivo dopo la prima pubblicazione).

## Fatto

- Variante `KIOKU_FLAVOR=ripasso` (`shared/ripasso.env`): nome, identificativo, icona, schema
  dei link e indirizzo degli aggiornamenti propri. Nei messaggi «Kioku» diventa «Ripasso»
  durante la compilazione (`android/tools/build.sh`, `pack_python.sh`).
- Estensioni in `shared/addons/`, installate e aggiornate da
  `shared/python/kioku/bundledaddons.py`: mantiene impostazioni e `user_files`, e non
  reinstalla quelle eliminate dall'utente. La configurazione inclusa non contiene mazzi personali.
- «Avanti e indietro»: Anki nascondeva i due pulsanti sotto i 583 px. Ora restano come ◀ ▶.
- Workflow GitHub: `android.yml` (APK a ogni push su `main`, bozza di release a ogni tag `v*`)
  e `tests.yml`. Rimossi quelli di iOS, Termux, Docker, manuale e release di Kioku.
- `README.md` e `PRIVACY.md` in italiano, licenza AGPL-3.0 invariata.

## Verificato

- `shared/tests/run.sh` su Linux: 465 test superati, 2 saltati, 1 escluso
  (`test_ios_menu_bar_rows_and_key_commands`, che richiede macOS).
- Prova in Anki 26.11 per computer, finestra di 360 px: estensioni caricate, due mazzi importati,
  attivazione di R1-R5, Avanti/Indietro, risposta, Annulla, quattro pulsanti dentro lo schermo.

## Non verificato

- **L'APK non è mai stato compilato e l'app non è mai stata avviata su Android.**
- I due workflow non sono mai stati eseguiti.
- In quella prova, a 360 px e in italiano, «Studia adesso» nella pagina del mazzo e l'ultima
  colonna dell'elenco mazzi uscivano dal bordo. Era il motore web del computer, con solo una parte
  degli adattamenti di Kioku: da controllare sul telefono.

## Manca

1. Creare il repository `RazakHamidu/ripasso-android` e caricare il codice
   (l'indirizzo è già in `shared/ripasso.env`, `README.md` e `PRIVACY.md`).
2. Compilare l'APK con Actions › Android APK e provarlo su un telefono arm64 con Android 9+.
3. Creare una chiave di firma, conservarne una copia sicura e inserirla nei secret
   `KIOKU_KEYSTORE_BASE64`, `KIOKU_KEYSTORE_PASSWORD`, `KIOKU_KEY_ALIAS`, `KIOKU_KEY_PASSWORD`.
   Senza secret le compilazioni usano una chiave di prova e le release si fermano. Non mettere
   mai la chiave nel repository.
4. Rendere disponibile il codice sorgente a chi riceve l'app (AGPL-3.0).
5. Per il Play Store, che non è stato preparato: serve un file `.aab`, e il permesso
   `MANAGE_EXTERNAL_STORAGE` (cartella di AnkiDroid) va giustificato o tolto.

I messaggi delle estensioni sono solo in italiano; quelli aggiunti da Kioku solo in inglese.
I file extra per le estensioni si scaricano ancora dal repository di Kioku (`packs.json`).
La cartella `termux/third_party/termux-x11` è vuota: è un sottomodulo che Android non usa.
