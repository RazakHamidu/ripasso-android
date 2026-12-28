<p align="center"><img src="shared/icon/ripasso.svg" width="120" alt="Icona di Ripasso"></p>
<h1 align="center">Ripasso</h1>
<p align="center">Anki per computer sul telefono Android, con il ripasso programmato R1-R5 già installato.</p>

Ripasso è una versione modificata di [Kioku](https://github.com/krmanik/kioku), che fa girare
su Android l'app Anki per computer (`aqt`, Qt 6 e il motore in Rust) senza modificarla. In più:

- **Ripasso programmato R1-R5**: calendario fisso di cinque ripassi dal giorno di studio, con
  R5 anticipato se c'è una verifica. Si attiva dall'ingranaggio accanto al mazzo.
- **Avanti e indietro**: i pulsanti ◀ ▶ per scorrere le carte senza rispondere.

Sono due normali estensioni di Anki: da Strumenti › Componenti aggiuntivi si possono
disattivare o eliminare, e se ne possono installare altre da AnkiWeb.

**Requisiti:** Android 9 o successivo, processore arm64.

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

Test: `shared/tests/run.sh`. Il resto del codice è quello di Kioku, documentato in
[`docs/`](docs/).

## Licenza e riconoscimenti

Ripasso è distribuito con licenza [GNU AGPL v3.0 o successiva](LICENSE), la stessa di Anki e di
Kioku. Chi distribuisce l'app deve offrire anche questo codice sorgente.

Kioku è opera di [krmanik](https://github.com/krmanik) e di chi vi ha contribuito. «Anki» è un
marchio di Ankitects. Ripasso è un progetto indipendente, non affiliato ad Ankitects né a Kioku
e non approvato da loro. Informativa: [PRIVACY.md](PRIVACY.md).
