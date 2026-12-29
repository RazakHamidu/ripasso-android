<p align="center"><img src="shared/icon/ripasso.svg" width="120" alt="Icona di Ripasso"></p>
<h1 align="center">Ripasso</h1>
<p align="center">Anki per computer sul telefono Android, con il ripasso programmato R1-R5 già installato.</p>

Ripasso è una versione modificata di [Kioku](https://github.com/krmanik/kioku), che fa girare
su Android l'app Anki per computer (`aqt`, Qt 6 e il motore in Rust). In più:

- **Ripasso programmato R1-R5**: calendario fisso di cinque ripassi dal giorno di studio, con
  R5 anticipato se c'è una verifica. Si attiva dall'ingranaggio accanto al mazzo.
- **Notifiche dei ripassi** (dalla 1.1.0): un avviso al giorno, anche ad app chiusa, solo per i mazzi scelti.
  La stessa estensione funziona in Anki per computer.
- **Avanti e indietro**: i pulsanti ◀ ▶ per scorrere le carte senza rispondere.

Sono due normali estensioni di Anki: da Strumenti › Componenti aggiuntivi si possono
disattivare o eliminare, e se ne possono installare altre da AnkiWeb.

**Requisiti:** Android 9 o successivo, processore arm64.

## Installare

Scarica l'APK dalle [Releases](https://github.com/RazakHamidu/ripasso-android/releases) e segui le
[istruzioni di installazione](docs/ripasso/installazione.md). Gli aggiornamenti si installano sopra
la versione presente: carte, impostazioni ed estensioni restano.

## Compilare

GitHub Actions compila l'APK a ogni modifica su `main` (Actions › Android APK) e a ogni tag
`v*`, che prepara anche una bozza di release. In locale, con Android SDK e NDK:

```sh
cd android && KIOKU_FLAVOR=ripasso tools/build.sh
```

| File | Contenuto |
| --- | --- |
| [`shared/ripasso.env`](shared/ripasso.env) | nome, identificativo ed estensioni incluse |
| [`shared/addons/`](shared/addons/) | il codice delle due estensioni |
| [`shared/python/kioku/bundledaddons.py`](shared/python/kioku/bundledaddons.py) | le installa e le aggiorna |
| [`.github/workflows/android.yml`](.github/workflows/android.yml) | compilazione e chiave di firma |
| [`shared/python/kioku/about.py`](shared/python/kioku/about.py) | «Informazioni su Ripasso»: licenza, crediti e codice sorgente |

Test: `shared/tests/run.sh` sul computer (Linux o macOS); a ogni compilazione
[`device.yml`](.github/workflows/device.yml) prova anche l'app su Android, con processore arm64. Per usare
i propri mazzi nelle prove: `RIPASSO_MAZZI=/cartella/con/gli/apkg`. Il resto del codice è quello di
Kioku, documentato in [`docs/`](docs/).

**Nuova versione:** scrivi `docs/ripasso/novita-X.Y.Z.md`, poi carica il tag `vX.Y.Z`. Actions compila,
firma e prepara una release in bozza, da pubblicare a mano. **Aggiornare Kioku:** `git fetch kioku`,
poi `git merge kioku/main`.

## Licenza e riconoscimenti

Ripasso è distribuito con licenza [GNU AGPL-3.0](LICENSE), la stessa di Kioku. Chi distribuisce l'app
deve offrire anche questo codice sorgente.

**È una versione modificata di Kioku**, a partire da dicembre 2026 (commit
[`953943b`](https://github.com/krmanik/kioku/commit/953943b)): cambiano nome, icona e identificativo,
ci sono due estensioni incluse e qualche adattamento per gli schermi stretti. L'elenco completo è
nella storia di Git.

- [Kioku](https://github.com/krmanik/kioku), di krmanik e collaboratori: AGPL-3.0
- [Anki](https://github.com/ankitects/anki), di Ankitects Pty Ltd e collaboratori: AGPL-3.0 o successiva
- [Qt](https://www.qt.io/licensing/), di The Qt Company e collaboratori: LGPL-3.0
- [PyQt6](https://www.riverbankcomputing.com/software/pyqt/), di Riverbank Computing: GPL-3.0

«Anki» è un marchio di Ankitects. **Ripasso è un progetto indipendente: non è affiliato ad Anki né a
Kioku e non è approvato da chi li sviluppa.** Informativa: [PRIVACY.md](PRIVACY.md).
