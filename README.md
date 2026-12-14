# ANTLOOK · Android

[Scarica ANTLOOK 1.1.1 per Android](https://github.com/antonionovelli92/ANTLOOK-downloads/releases/download/v1.1.1/ANTLOOK-1.1.1.apk)

L’APK aggiorna 1.0.0 o 1.1.0 mantenendo la stessa firma. Per Hotmail e Outlook inserisci l’indirizzo completo, tocca Successivo e poi Accedi. Completa il login sulla pagina Microsoft. Controlla che l’accesso IMAP sia attivo in [Outlook.com](https://support.microsoft.com/it-it/outlook/pop-imap-and-smtp-settings-for-outlook-com).

## 1.1.1 · Sicurezza e interfaccia

- Su Android le autorizzazioni OAuth e le password dei server di posta vengono protette con AES-GCM e una chiave in Android Keystore. Al primo avvio ANTLOOK aggiorna i dati già presenti in una transazione. Se la chiave è indisponibile durante la conversione, conserva lo stato precedente e riprova al caricamento successivo.
- Le email, gli allegati e gli indirizzi restano nello spazio privato dell’app. La cifratura aggiuntiva riguarda le credenziali. Il backup automatico e la copia diretta dei dati dell’app su un altro telefono sono esclusi. Se cambi dispositivo o perdi la chiave può essere necessario accedere di nuovo. Verifica che le bozze e la posta importanti siano sincronizzate prima di cambiare telefono o rimuovere l’app.
- Le connessioni gestite dalla configurazione di rete Android richiedono HTTPS e certificati di sistema. Alcune immagini esterne HTTP potrebbero non comparire. Le immagini remote HTTPS possono segnalare l’apertura. Puoi disabilitarle nelle impostazioni dell’account.
- Il pulsante con i tre puntini orizzontali è centrato e reagisce alla pressione. Le impostazioni usano icone allineate, righe con angoli arrotondati e divisori più tenui.

## Scrittura e notifiche

- Su uno schermo largo almeno 600 dp il messaggio si apre accanto all’elenco per impostazione predefinita. Con il Fold in verticale trovi i comandi in basso. Ruotandolo in orizzontale, se c’è spazio, li trovi a destra.
- Tocca la freccia di risposta per scegliere Rispondi, Rispondi a tutti quando disponibile o Inoltra. Su uno schermo ampio scrivi in una scheda centrata. Puoi chiudere una risposta vuota senza avvisi.
- Per nascondere la notifica di servizio tocca **⋮ → Notifiche → Nascondi avviso di servizio**. Nelle impostazioni di Android disattiva solo **Avviso di servizio**. Lascia attive le notifiche dei messaggi e la ricezione immediata.
- Tieni premuta l’icona di ANTLOOK nella schermata Home e scegli **Non lette**. Le anteprime delle notifiche attive dipendono dal launcher e dalle impostazioni di privacy.

## Lettura e comandi

- Le mail lette hanno mittente e oggetto più tenui. Il pallino blu e il grassetto indicano quelle da leggere.
- Scorri una riga verso destra o sinistra per alternare letto e non letto. Per scegliere azioni diverse cerca **Azioni di scorrimento** nelle impostazioni generali. L'aggiornamento sostituisce la coppia predefinita Archivia e Letto.
- Quando apri un messaggio parziale, ANTLOOK richiede il contenuto completo. Un download può includere allegati e consumare dati mobili. Se fallisce, tocca la freccia di download per riprovare.
- Le immagini esterne possono segnalare l’apertura al mittente. Per i nuovi account e le caselle personali Hotmail, Live e Outlook aggiornate dalla precedente impostazione **No**, il caricamento è automatico. Puoi cambiarlo da **Mostra sempre le immagini** nelle impostazioni dell’account. Le immagini esterne nello spam restano bloccate fino a una richiesta esplicita.
- Il filtro rimane accanto a **Cerca**. Il menu con i tre puntini usa lo stesso stile. Nella vista a due colonne la barra laterale si sovrappone al messaggio, che conserva l'intera larghezza. Puoi scorrere oltre la barra per leggere anche l'ultima riga.
- Le notifiche singole propongono **Segna come letto**, **Contrassegna** e **Rispondi**. Se hai personalizzato l’ordine, mantieni le tue preferenze. Il sistema può mostrare solo alcune azioni.

## Posta e categorie

- Tocca **Tutte** per trovare tutti i messaggi della cartella. Le altre icone
  mostrano Principale, Transazioni, Aggiornamenti e Promozioni. Il criterio è locale,
  basato su oggetto e mittente. Se una categoria è imprecisa, il messaggio rimane in Tutte.
- Tocca il simbolo del filtro accanto a **Cerca**. Puoi mostrare solo le email
  non lette, lette, contrassegnate o con allegati nella categoria attiva.
  Per togliere il filtro scegli Tutte nel menu. La ricerca testuale usa l'intera
  cartella. I filtri si applicano ai messaggi già caricati sul telefono.
- Con la finestra ampia la riga della conversazione aperta diventa blu.
  In lettura trovi i comandi elimina, sposta, rispondi e scrivi.
- Apri **⋮ → Notifiche** nella lista per verificare la ricezione immediata IMAP
  e i permessi di Android. Il controllo periodico resta disponibile come riserva.
  L'interruttore indica la configurazione della cartella. La consegna dipende anche
  dal server, dalla rete e dalla gestione della batteria.
- La posta indesiderata è gestita dal provider. Le categorie sono solo viste locali
  e non inviano il contenuto a servizi di classificazione esterni.

Da Android 12 con accelerazione hardware la sfocatura dietro la barra di ricerca segue lo scorrimento. La barra del lettore è traslucida per evitare di ridisegnare la mail due volte. Se Android disabilita la sfocatura tra finestre, i menu usano uno sfondo più coprente.

Accesso e lettura confermati su Hotmail nella versione precedente. La consegna a schermo spento e l’invio vanno verificati sul dispositivo. L’accesso Google resta da configurare.

[APK, checksum e archivio completo dei sorgenti](https://github.com/antonionovelli92/ANTLOOK-downloads/releases/tag/v1.1.1)

Basato su Thunderbird Android e K-9 Mail. Le licenze sono incluse nel file ANTLOOK-1.1.1-sorgenti.zip.
