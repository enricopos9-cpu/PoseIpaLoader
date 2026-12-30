# Pose's Ipa Loader

Prima versione sperimentale per Windows x64. Il collegamento sul desktop avvia window/PoseDesktop.exe con Microsoft Edge WebView2. Il server ascolta solo in locale. La finestra Windows lo mantiene attivo anche quando è ridotta nell’area di notifica. Per riaprirla fai doppio clic sull’icona. Chiudi la finestra quando hai finito.

## Prima installazione

1. Collega l’iPhone sbloccato via USB, autorizza il computer e attendi il rilevamento automatico. Il pulsante ↻ in alto a destra forza una nuova lettura. Il programma usa Apple Mobile Device Service. Le connessioni di rete sono disponibili solo se già esposte dal servizio Apple.
2. Per PoseStore accedi in Account, poi premi **Installa PoseStore** in Dispositivo. La versione 0.8.2 viene recuperata da GitHub appena pubblicata e richiede iOS 17 o successivo. Per le altre app scegli un’IPA di provenienza affidabile. I controlli di integrità non certificano la sicurezza del contenuto.
3. Per un’IPA già firmata per il dispositivo disattiva “Firma con Apple”. Altrimenti apri Account e segui le istruzioni nell’app. Se la sessione è salvata puoi procedere direttamente alla firma. Il motore esterno isidecli usa il servizio Anisette remoto ani.iloader.app e salva la sessione tramite il portachiavi di sistema. La password viene passata al processo di accesso tramite ambiente. Evita di accettare revoche di certificati se non ne conosci le conseguenze.
4. Premi Installa e verifica sul dispositivo che l’app si apra. Per app di sviluppo potrebbe servire la modalità sviluppatore.

## Rinnovi

Attiva il selettore prima di installare con firma Apple. Dopo un’installazione riuscita, il programma registra PoseIpaLoaderRefresh nella chiave Run dell’utente Windows e avvia worker.py. Controlla le scadenze locali ogni minuto, tenta dopo 72 ore e riprova dopo un’ora se fallisce. Quando il dispositivo è assente, ricontrolla ogni minuto. I messaggi di Windows dipendono dalle impostazioni delle notifiche. “Controlla ora” elabora solo le scadenze raggiunte. Le date indicano i tentativi previsti, non la scadenza effettiva del profilo.

Mantieni il file originale, lo stesso account, la sessione Windows aperta e il telefono raggiungibile. Non cambiare account tramite altri strumenti che condividono la sessione isidecli. Le richieste interattive, le sessioni scadute e i limiti Apple possono bloccare il rinnovo. In caso di sessione scaduta usa Account → Rinnova accesso con lo stesso ID. Per cambiare account disattiva prima i rinnovi. “Disattiva tutti” elimina la coda e l’avvio automatico. Il processo termina al controllo successivo. Nessuna app viene rimossa dal telefono.

## Sviluppo

Python 3.14 x64, ambiente .venv e dipendenze in requirements.txt. Il motore isidecli.exe proviene dalla build Windows di nab138/isideload, commit 53968d3052fca3ea4696ac99227e2c88daccea6f. Licenza separata in LICENSE-isidecli.txt. Per eseguire i test usa `.venv\Scripts\python -m unittest`. Per i comandi usa `.\pose.cmd --help`.

Il rilevamento, la batteria, lo spazio e la lettura delle app sono stati provati su iPhone 17. Firma, rinnovo e Wi-Fi richiedono ulteriori prove.


## Profilo e dispositivo

La scheda Account permette di scegliere una foto locale o rimuoverla. Il motore Apple non fornisce la foto del profilo. Le immagini restano in %LOCALAPPDATA%\PoseIpaLoader\Photos anche dopo la disconnessione e vengono riutilizzate per lo stesso account. Rimuovi la foto prima di uscire se preferisci eliminarla.

Il riquadro del dispositivo mostra modello, nome e versione del sistema quando il servizio Apple li rende disponibili. Il disegno è illustrativo.

La finestra viene compilata da Window.cs con il compilatore .NET Framework x64, icona pose.ico e riferimenti Core e WinForms del pacchetto Microsoft.Web.WebView2 1.0.4402.50. Le relative licenze sono in window.


## Pose V 1.1

- In Dispositivo usa Wi-Fi e diagnosi dopo aver autorizzato il PC via USB. Premi Attiva Wi-Fi e attendi la conferma prima di staccare il cavo. Il collegamento funziona quando entrambi sono sulla stessa rete e il servizio Apple rende il dispositivo visibile. Il programma reagisce agli eventi di Windows e ricontrolla la lista ogni due secondi.
- La scheda Le mie app legge le applicazioni utente, quando possibile le icone e le scadenze dei profili corrispondenti. In caso di date ambigue non viene mostrata una scadenza. La stima degli slot considera soltanto i profili locali di sviluppo identificabili. Il simbolo — indica che mancano dati. Il comando Rinnova è disponibile per app riconducibili a IPA firmate con Pose. Non consente di ricostruire un’IPA da un’app già installata.
- La libreria conserva i riferimenti ai file selezionati dal PC. Le IPA trascinate vengono invece copiate in %LOCALAPPDATA%\PoseIpaLoader\Imports. Conserva i file per poter rinnovare le app. Il catalogo SQLite locale conserva metadati, percorsi e cronologia. Le icone mancanti, ad esempio in Assets.car, vengono rappresentate dall’iniziale.
- In Account, Verifica sessione interroga Apple tramite isidecli in sola lettura. Il risultato positivo resta indicato per dieci minuti o fino a un errore di firma. La sola presenza del nome utente non prova che la sessione sia valida.
- In Impostazioni puoi selezionare il tema automatico, chiaro o scuro. La lingua e il tema vengono conservati sul PC.

## Avvisi di aggiornamento

V 1.1 in basso a destra avvia il controllo manuale. Pose controlla anche all’avvio e ogni ora. Per le prove locali usa un file update.json in %LOCALAPPDATA%\PoseIpaLoader con i campi version (per esempio "1.2") e notes (testo). Per il futuro canale remoto inserisci un solo URL HTTPS del documento JSON in update-source.txt nella stessa cartella. Ha precedenza sul file locale. Nessun indirizzo di distribuzione è preconfigurato. Il popup segnala una nuova versione una volta per sessione e non installa software.
