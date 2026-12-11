<p align="center"><img src="elv_logo.png" alt="ELV Builder" width="160"></p>

# ELV Builder – Easy Lyric Video Builder

**Italiano** · [English](#english) · [Deutsch](#deutsch)

Crea sottotitoli karaoke e lyric video da una canzone, ad esempio un brano scaricato da Suno. Riconosce il testo cantato con Whisper, lo sincronizza parola per parola e monta il video con FFmpeg.

Ideato e realizzato da **Ing. Filippo Barco** · software libero, licenza [GNU GPL-3.0](LICENSE) · interfaccia in italiano, inglese e tedesco.

> ⚠️ **Prima di usarlo leggi le [Avvertenze](AVVERTENZE.md).** Il programma è gratuito e fornito senza garanzia. Chi elabora e pubblica i contenuti (musica, testi, immagini, video) ne è l'unico responsabile, diritti compresi.

## Cosa fa

| Modalità | Risultato |
| --- | --- |
| Sottotitoli + video | Riconosce il testo, crea SRT e ASS karaoke e monta il video con immagini |
| Solo sottotitoli | Crea SRT e ASS karaoke, senza video |
| Sottotitoli + video senza testo | SRT, ASS e video senza testo in un solo passaggio |
| Video da sottotitoli già pronti | Monta il video con sottotitoli già fatti o corretti a mano |
| Video senza testo | Immagini in dissolvenza con la canzone |
| Sottotitoli su un video esistente | Aggiunge i sottotitoli a un tuo video, anche verticale |

Formati 16:9 (YouTube) e 9:16 (Shorts, Reels), anteprima del testo con font, colori e stile karaoke.

## Requisiti

| Voce | Dettaglio |
| --- | --- |
| Sistema | Windows 10 o 11, 64 bit |
| Da installare | Python 3 (con "Add python.exe to PATH"). FFmpeg e le librerie si installano da soli con `installa_e_avvia.bat` |
| Internet | Solo al primo uso, per scaricare librerie e modelli di riconoscimento |
| Spazio su disco | Circa 1,5 GB per il modello "medium", più le librerie |
| Scheda video | Non necessaria. Senza scheda NVIDIA il riconoscimento di un brano di 4-7 minuti richiede indicativamente 10-25 minuti |
| Dati | Tutto resta sul tuo computer: nessun contenuto viene inviato a servizi esterni |

## Download e installazione

1. Scarica lo zip dalla pagina [Releases](../../releases/latest).
2. Estrai lo zip in una cartella (tasto destro > "Estrai tutto").
3. Installa Python da [python.org](https://www.python.org/downloads/), spuntando **Add python.exe to PATH**.
4. Doppio clic su `installa_e_avvia.bat`. Se installa FFmpeg, alla fine chiudi la finestra e rilancialo.
5. Le volte successive basta il doppio clic su `elv_builder.pyw`.

Istruzioni complete, nomi dei file e soluzione dei problemi comuni: [LEGGIMI.txt](LEGGIMI.txt).

Se Windows mostra "PC protetto da Windows": "Ulteriori informazioni" > "Esegui comunque". Il programma non è firmato digitalmente.

## Segnalazioni

Errori e suggerimenti: apri una segnalazione nella scheda [Issues](../../issues). Il programma è mantenuto nel tempo libero, senza obbligo di assistenza.

## Sostieni il progetto

Se ELV Builder ti è utile puoi offrirmi un caffè su [Ko-fi](https://ko-fi.com/filippob). La donazione è facoltativa e non è il pagamento del programma, che resta gratuito.

## Licenza e credits

© 2026 Ing. Filippo Barco – [GNU GPL-3.0](LICENSE). Chi modifica o ridistribuisce il programma deve mantenere l'indicazione dell'autore e la stessa licenza.

Realizzato con: [Whisper](https://github.com/openai/whisper) (OpenAI, MIT), [stable-ts](https://github.com/jianfch/stable-ts) (MIT), [Demucs](https://github.com/facebookresearch/demucs) (Meta, MIT), [FFmpeg](https://ffmpeg.org/) / libass (LGPL/GPL), [Pillow](https://python-pillow.org/) (MIT-CMU), Python e Tcl/Tk. Le librerie vengono scaricate dalle fonti ufficiali e non sono incluse nel pacchetto.

ELV Builder non è affiliato a OpenAI, Meta, Suno o YouTube.

---

## English

Creates karaoke subtitles and lyric videos from a song (e.g. a track downloaded from Suno): Whisper recognises the sung lyrics, aligns them word by word, and FFmpeg builds the video. Interface in Italian, English and German.

> ⚠️ **Read the [Disclaimer](AVVERTENZE.md#disclaimer--english) before use.** Free software, provided without warranty. Whoever processes and publishes content (music, lyrics, images, videos) is solely responsible for it, including the rights.

**Requirements:** Windows 10/11 64-bit · Python 3 with "Add python.exe to PATH" · internet on first use only · about 1.5 GB for the "medium" model · no GPU needed (without an NVIDIA card a 4-7 minute song takes roughly 10-25 minutes) · all processing stays on your computer.

**Install:** download the zip from [Releases](../../releases/latest), extract it, install Python, double-click `installa_e_avvia.bat`. Full instructions in [README_EN.txt](README_EN.txt).

**Support:** [Ko-fi](https://ko-fi.com/filippob) (voluntary, not a payment). **Bugs:** [Issues](../../issues). **License:** GNU GPL-3.0, © 2026 Ing. Filippo Barco.

## Deutsch

Erstellt Karaoke-Untertitel und Lyric-Videos aus einem Song (z. B. von Suno): Whisper erkennt den gesungenen Text, synchronisiert ihn Wort für Wort, FFmpeg erstellt das Video. Oberfläche auf Italienisch, Englisch und Deutsch.

> ⚠️ **Vor der Nutzung den [Haftungsausschluss](AVVERTENZE.md#haftungsausschluss--deutsch) lesen.** Freie Software ohne Gewährleistung. Wer Inhalte (Musik, Texte, Bilder, Videos) verarbeitet und veröffentlicht, trägt dafür allein die Verantwortung, einschließlich der Rechte.

**Voraussetzungen:** Windows 10/11 64-bit · Python 3 mit „Add python.exe to PATH“ · Internet nur beim ersten Mal · ca. 1,5 GB für das Modell „medium“ · keine Grafikkarte nötig (ohne NVIDIA-Karte dauert ein Song von 4-7 Minuten etwa 10-25 Minuten) · alle Daten bleiben auf deinem Computer.

**Installation:** Zip unter [Releases](../../releases/latest) herunterladen, entpacken, Python installieren, Doppelklick auf `installa_e_avvia.bat`. Vollständige Anleitung in [LIESMICH_DE.txt](LIESMICH_DE.txt).

**Unterstützen:** [Ko-fi](https://ko-fi.com/filippob) (freiwillig, keine Bezahlung). **Fehler melden:** [Issues](../../issues). **Lizenz:** GNU GPL-3.0, © 2026 Ing. Filippo Barco.
