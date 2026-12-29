# Ripasso: stato del lavoro (29 dicembre 2026)

Base: [krmanik/kioku](https://github.com/krmanik/kioku), commit `953943b` (26/12/2026, dopo la
0.2.15), con Anki 26.11. Le modifiche sono nel ramo `main`, in cima alla storia di Kioku.
Identificativo dell'app: `io.github.razakhamidu.ripasso` (definitivo dopo la prima pubblicazione).

## Com'è fatta

- Variante `KIOKU_FLAVOR=ripasso` (`shared/ripasso.env`): nome, identificativo, icona, schema
  dei link e indirizzo degli aggiornamenti propri. Nei messaggi «Kioku» diventa «Ripasso»
  durante la compilazione (`android/tools/build.sh`, `pack_python.sh`).
- Estensioni in `shared/addons/`, installate e aggiornate da
  `shared/python/kioku/bundledaddons.py`: mantiene impostazioni e `user_files`, e non
  reinstalla quelle eliminate dall'utente. La configurazione inclusa non contiene mazzi personali.
- `shared/python/kioku/about.py`: Aiuto › Informazioni su Ripasso (licenza, crediti, codice
  sorgente). Tiene spento il controllo aggiornamenti di Anki, che invia un codice dell'installazione.
- `shared/python/kioku/webscripts.py`: l'elenco dei mazzi e la pagina del mazzo stanno nello
  schermo in italiano.

## Prove

- `shared/tests/run.sh`: i test di Kioku e quelli di Ripasso (`test_ripasso_app.py`, in Anki per
  computer a 320, 360 e 412 px). Workflow `tests.yml`.
- `shared/tests/app/ripasso.py`, dentro l'app su Android 9, 11, 12 e 14 con processore arm64
  (contenitori redroid): primo avvio, importazione, Giusta/Sbagliata, frecce, date R1-R5, poi
  l'APK della release installato sopra senza perdite. Workflow `device.yml`; si può avviare a mano
  su un APK già compilato, con il numero della sua esecuzione.
- I mazzi delle prove sono generati. Per usare quelli veri: `RIPASSO_MAZZI=<cartella>`.
- L'emulatore di Google (x86_64) non serve: anche Kioku originale si chiude, perché la sua
  traduzione di arm64 non regge Qt.
- Android 12 in redroid si blocca se una finestra viene chiusa mentre Android la disegna per la
  prima volta: due thread si aspettano nel driver grafico simulato (ANGLE). Succede con qualsiasi
  finestra, non dopo un secondo. Su un telefono non è stato né visto né escluso.
- Provata su un telefono vero dall'autore il 29 dicembre 2026 (1.0.0 e 1.1.0), senza problemi.

## Pubblicare una versione

1. Scrivi `docs/ripasso/novita-X.Y.Z.md`.
2. `git tag vX.Y.Z && git push origin vX.Y.Z` (solo quel tag: gli altri tag locali sono di Kioku).
3. `android.yml` compila, controlla il certificato di firma e crea la release **in bozza**.

La chiave di firma è fuori dal repository; nei secret ci sono `KIOKU_KEYSTORE_BASE64`,
`KIOKU_KEYSTORE_PASSWORD`, `KIOKU_KEY_ALIAS` e `KIOKU_KEY_PASSWORD`. Senza la chiave non si
possono pubblicare aggiornamenti.

## Manca

1. Per il Play Store, che non è stato preparato: serve un file `.aab`, e il permesso
   `MANAGE_EXTERNAL_STORAGE` (cartella di AnkiDroid) va giustificato o tolto.

I messaggi delle estensioni sono solo in italiano; quelli aggiunti da Kioku solo in inglese.
I file extra per le estensioni si scaricano ancora dal repository di Kioku (`packs.json`).
La cartella `termux/third_party/termux-x11` è vuota: è un sottomodulo che Android non usa.

## Notifiche (1.1.0)

- Lo stesso blocco di ANGLE su Android 12 può capitare anche uscendo dall'app («Activity stop
  timeout» nel log): Qt distrugge una finestra mentre Android rilascia la sua superficie
  (`SurfaceTexture.release` aspetta in `EGL_GetError`). Per questo gli avvisi girano nel processo
  `:reminders`: arrivano anche se quello dell'app è fermo. Non visto su Android 9, 11 e 14; non si può
  escludere su telefoni che usano ANGLE.
- Una volta redroid 9 si è fermato caricando l'app, prima del nostro codice (`SuspendAll` in ART).
