# Installare Ripasso

Serve un telefono o tablet con **Android 9 o successivo** e processore **arm64** (quasi tutti quelli
venduti dal 2017 in poi).

1. Dal telefono, scarica il file `Ripasso-Android-…-arm64.apk` dalla pagina della release.
2. Aprilo. Se Android chiede di consentire l'installazione da questa origine (browser o File),
   consenti, torna indietro e premi **Installa**. Dopo puoi togliere il permesso.
3. Se Play Protect avvisa che l'app non è conosciuta: è normale per un'app fuori dal Play Store.
   Installa solo file presi dalla pagina ufficiale delle release.
4. Apri Ripasso e scegli la lingua. Il primo avvio dura di più, perché l'app prepara i suoi file.

## Primi passi

1. **Importa un mazzo**: File › Importa, e scegli il file `.apkg`.
2. **Attiva i ripassi**: tocca l'ingranaggio accanto al mazzo, poi «Ripasso programmato: attiva su
   questo mazzo…», e conferma il giorno di studio. R1 cade quel giorno, R2 dopo 1 giorno, R3 dopo 4,
   R4 dopo 11, R5 dopo 41.
3. **Studia**: rispondi con ✗ Sbagliata o ✓ Giusta. Con ◀ e ▶ cambi carta senza rispondere.

## Notifiche

Strumenti › **Notifiche dei ripassi…**: attivale, scegli l'ora e tocca i mazzi da cui vuoi riceverle.
Con «Invia una prova» controlli subito che funzionino. Dall'ingranaggio di un mazzo puoi attivarle o
toglierle solo per quel mazzo. Arrivano anche ad app chiusa, a volte con qualche minuto di ritardo.

Se non arrivano, controlla in Impostazioni › App › Ripasso che le notifiche siano consentite e che il
risparmio energetico non blocchi l'app. Dopo un «Arresto forzato» riprendono quando riapri Ripasso.

**Su Anki per computer**: scarica `Ripasso_programmato.ankiaddon` dalla stessa release, aprilo con Anki
e riavvia Anki. Mazzi e date già impostati restano. Su Windows, con «Anche con Anki chiuso», gli avvisi
arrivano tramite un'attività pianificata, che si toglie disattivando la stessa voce.

## Aggiornare

Installa il nuovo APK **sopra** quello presente. Non disinstallare: cancelleresti le carte. Prima di
un aggiornamento importante, fai una copia con File › Esporta.

## Controllare il file (facoltativo)

`SHA256SUMS.txt` contiene l'impronta dell'APK. Il certificato di firma ha SHA-256
`a9267b97d87ebf5f0aac0b8b323c7a0d5a929ea37b322e1a8b30759790632e56`.
