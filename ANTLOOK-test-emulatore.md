# ANTLOOK alpha02 — collaudo APK su Android 36

12 dicembre 2026, 12:35 Europe/Rome. Aggiornamento successivo al rapporto dei test host.

**Esito: quattro scenari superati sull'APK release firmato.**

[Esecuzione GitHub Actions e registri](https://github.com/antonionovelli92/ANTLOOK-downloads/actions/runs/48969041996)

Il blocco dell'emulatore sul PC Windows è stato superato usando un runner Linux
con accelerazione KVM, immagine Android 36 Google APIs x86_64 e profilo Pixel 7 Pro.
Il test scarica l'APK pubblico, verifica il checksum, lo installa e avvia l'intento
MAIN/LAUNCHER, come il tocco sull'icona. Animazioni abilitate.

| Finestra simulata, pixel | Tema | Avvio e schermata account |
| --- | --- | --- |
| 1080 x 2340, densità 420 | Chiaro | Superati |
| 2340 x 1080, densità 420 | Chiaro | Superati, con scorrimento della pagina iniziale |
| 2160 x 1856, densità 420 | Scuro | Superati |
| 1856 x 2160, densità 420 | Scuro | Superati |

Per ogni scenario il test verifica l'attività in primo piano e l'assenza di crash,
trova il pulsante Inizia nella gerarchia UI, scorre se necessario, lo preme e
verifica la schermata AccountAutoDiscoveryContent. Salva schermate, gerarchia UI,
stato delle attività e registro crash. Tutti i registri crash finali sono vuoti.

I primi tre tentativi hanno richiesto correzioni dello script di collaudo:
intento esplicito conforme al filtro Android 36, formato del campo ResumedActivity
e scorrimento per raggiungere il pulsante in orizzontale. L'APK non è cambiato.
L'esecuzione finale è riuscita; non sono stati nascosti o ignorati crash applicativi.

APK: ANTLOOK-0.1.0-alpha02.apk, 35.829.624 byte. SHA-256:

```text
21E62CF206A86A6EEE79B762A5DAF913E2759695FF0BCEC85927DD1D1EFA5DD9
```

Download anonimo verificato: HTTP 200, file completo e checksum identico.

## Limiti

Questo è un collaudo del percorso iniziale, non di tutta l'app. Le dimensioni larghe
non riproducono Samsung One UI, la cerniera o il Galaxy Watch. Non sono stati verificati
login, invio, ricezione, notifiche push, allegati o tutte le transizioni di rotazione.
Microsoft e Google OAuth non sono configurati: la build resta di sviluppo e non
è ancora pronta per la casella Hotmail principale. Restano validi i 112 test host
superati e i limiti descritti nel rapporto precedente.

Automazione e correzioni sviluppate con assistenza di Codex.
