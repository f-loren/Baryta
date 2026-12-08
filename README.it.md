# Baryta

<img src="media/icons/icon.svg" width="96" height="96" alt="Logo di Baryta">

**Negativi su pellicola, stampati in modo semplice.** Gratis per macOS, Windows e Linux.

**[Scarica Baryta](https://github.com/f-loren/Baryta/releases/latest)** · [Sito](https://f-loren.github.io/Baryta/) · **[English](README.md) · Italiano**

<img src="docs/media/readme-banner.webp" width="100%" alt="Il sito di Baryta: il titolo sopra un provino a contatto di un rullino, con fotogrammi cerchiati in rosso">

Baryta trasforma le scansioni di negativi e diapositive in immagini finite. È un fork di [NegPy](https://github.com/marcinz606/NegPy) di [marcinz606](https://github.com/marcinz606) e dei contributori di NegPy. Baryta tiene il motore di NegPy e gli dà un'interfaccia più semplice per chi scansiona la propria pellicola con uno scanner o una fotocamera.

Lo scopo è la stessa qualità con meno passaggi. Ogni conversione, ogni controllo e ogni esportazione di NegPy sono in Baryta, e una foto modificata con le stesse impostazioni dà gli stessi pixel.

Scarica l'installatore per macOS (Apple Silicon o Intel), Windows o Linux (AppImage) dall'[ultima versione](https://github.com/f-loren/Baryta/releases/latest), oppure avvia Baryta dal codice sorgente (vedi **Avviare Baryta** sotto).

La versione per Mac non ha la firma Apple. Se macOS blocca Baryta al primo avvio o dopo un aggiornamento, apri **Impostazioni di Sistema > Privacy e sicurezza** e fai clic su **Apri comunque**.

## Cosa cambia Baryta

Baryta cambia solo l'interfaccia. L'elaborazione delle immagini, i formati dei file e il supporto degli scanner sono quelli di NegPy.

* **Quattro passi**: Libreria, Scegli, Sviluppa ed Esporta stanno in una barra in alto. Scegli mostra il rullino sul Tavolo luminoso, Sviluppa mostra un fotogramma.
* **Sviluppa in tre passi**: Tono, Colore e Finitura. Ogni passo si apre con il titolo, una riga di aiuto e la sua striscia di prova, poi i controlli principali. Le impostazioni meno comuni stanno dietro una sola piega Più regolazioni.
* **Nomi semplici**: i controlli hanno nomi di tutti i giorni, per esempio Luminosità per Densità di stampa.
* **Un rullino nuovo si apre convertito**: un rullino importato si apre sul Tavolo luminoso con ogni fotogramma convertito. Il primo fotogramma che apri mostra la Striscia di prova, così cominci scegliendo una versione a occhio.
* **Strumenti accanto alla foto**: Ritaglio, Polvere, Clona e Schermatura stanno in una colonna a sinistra della foto. Uno strumento prende il pannello per le sue impostazioni finché non fai clic su Fatto.
* **Notte e Giorno**: un aspetto Notte ardesia e un aspetto Giorno grigio più chiaro, entrambi scuri, da scegliere nelle Preferenze. Dietro i pannelli si vede un vetro grigio della foto, e su macOS la barra del titolo prende il colore dei pannelli.
* **Testi e pulsanti più grandi**: quattro corpi di testo, pulsanti da 36 px e icone con il nome sotto.
* **Laboratorio**: i riquadri completi di NegPy restano disponibili. Attiva Preferenze > Mostra Laboratorio.
* **Aggiornamenti da soli**: una nuova versione si scarica in background e si installa quando chiudi Baryta. Si spegne nelle Preferenze.

Ogni nuova versione di NegPy entra in Baryta da sola quando i test passano ([NegPy Sync](.github/workflows/upstream-sync.yml)). Un'unione che ha bisogno di una persona apre una issue. I file di NegPy tengono il loro testo, così le unioni restano pulite: il nome Baryta e i nomi semplici sostituiscono quelli di NegPy solo a schermo.

## Cosa fa Baryta

Baryta ha tutte le funzioni di NegPy:

* **Conversione**: negativi a colori (C-41), negativi in bianco e nero e diapositive (E-6), con modelli della pellicola e della carta fotografica.
* **Rullini**: regolazioni per tutto il rullino, con modifiche per ogni fotogramma, e scelta delle foto da tenere o scartare.
* **Acquisizione**: scanner per pellicola e scansione con fotocamera collegata, direttamente in un rullino.
* **Modifica**: tono e colore, schermature e bruciature, rimozione di polvere e graffi, strisce di prova da camera oscura, lith, cianotipia e viraggi.
* **Uscita**: esportazione in JPEG, TIFF, PNG, WebP e JPEG XL con gestione del colore ICC, bordi e provini a contatto.

La [Guida utente](negpy/translations/USER_GUIDE.it.md) spiega ogni pannello e controllo. La ⓘ di ogni pannello apre la sua parte della guida dentro l'app. [PIPELINE.md](docs/it/PIPELINE.md) spiega la matematica di ogni passaggio.

L'interfaccia è in inglese, cinese semplificato, giapponese, coreano, tedesco, vietnamita, norvegese bokmål e italiano. Scegli la lingua in **Preferences → Interface → Language**, poi riavvia Baryta.

## Avviare Baryta

Servono [uv](https://docs.astral.sh/uv/) e [rustup](https://rustup.rs/). I passaggi completi per ogni sistema operativo sono in [CONTRIBUTING.md](docs/it/CONTRIBUTING.md).

```bash
git clone https://github.com/f-loren/baryta.git
cd baryta
make install   # installa le dipendenze e compila il nucleo in Rust
make run       # avvia Baryta
```

Baryta tiene i suoi dati in `Documenti/Baryta`. Non condivide modifiche o impostazioni con un NegPy installato. La variabile d'ambiente `NEGPY_USER_DIR` imposta un'altra cartella.

## Segnalare un problema

Segnala i problemi di Baryta nelle [issue di Baryta](https://github.com/f-loren/baryta/issues), non in quelle di NegPy. Se lo stesso problema c'è anche in NegPy, segnalalo anche a NegPy.

## Crediti e licenza

Baryta è una versione modificata di NegPy. Le modifiche cominciano a novembre 2026 e sono nella storia di questo repository.

* NegPy, il suo motore, la sua documentazione e le sue traduzioni sono opera di marcinz606 e dei [contributori di NegPy](https://github.com/marcinz606/NegPy/graphs/contributors).
* Baryta e NegPy sono software libero con [licenza GNU GPL versione 3](LICENSE). Puoi condividerli e modificarli secondo i termini di quella licenza. Sono senza alcuna garanzia.
* Il sorgente completo di Baryta è in questo repository. Ogni versione di Baryta conterrà il sorgente di quella versione.
* Il codice e i dati di terze parti e le loro licenze sono in [NOTICE.md](NOTICE.md).
* La finestra Informazioni dell'app cita NegPy e la GPL.

Le foto di esempio nell'immagine in alto sono di Kojotisko, dedicate al pubblico dominio (CC0 1.0); fonti in [site/media/CREDITS.md](site/media/CREDITS.md).

Se Baryta ti è utile, sostieni l'autore di NegPy: [offri a marcinz606 un rullino](https://ko-fi.com/marcinzawalski).

Il [README originale di NegPy](NEGPY_README.it.md) è in questo repository, senza modifiche ([versione inglese](NEGPY_README.md)). Contiene l'elenco completo delle funzioni, i requisiti per gli scanner e le impostazioni di `override.toml` per i problemi con la GPU. I link per scaricare e per il sostegno sono quelli di NegPy.
