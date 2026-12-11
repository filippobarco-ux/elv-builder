"""
ELV Builder — Easy Lyric Video Builder
Sottotitoli karaoke e lyric video da una canzone: riconoscimento testo-audio con Whisper,
montaggio con ffmpeg.

Copyright (C) 2026 Ing. Filippo Barco

Questo programma è software libero: puoi ridistribuirlo e/o modificarlo secondo i
termini della GNU General Public License come pubblicata dalla Free Software
Foundation, versione 3 della Licenza.
Questo programma è distribuito nella speranza che sia utile, ma SENZA ALCUNA
GARANZIA; senza neppure la garanzia implicita di COMMERCIABILITÀ o IDONEITÀ PER
UN PARTICOLARE SCOPO. Vedi il file LICENSE per il testo completo.

Avvio: doppio clic su questo file (dopo aver lanciato una volta installa_e_avvia.bat).
"""

import json
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

try:
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox, colorchooser, font as tkfont
except ImportError:  # consente di importare il modulo senza interfaccia (test)
    tk = None

APP_NOME = "ELV Builder"
APP_NOME_ESTESO = "Easy Lyric Video Builder"
APP_VERSIONE = "1.0"
APP_AUTORE = "Ing. Filippo Barco"
APP_ANNO = "2026"
LINK_DONAZIONI = "https://ko-fi.com/filippob"   # es. "https://ko-fi.com/…": se vuoto, il pulsante non compare
LINK_PROGETTO = "https://github.com/filippobarco-ux/elv-builder"    # pagina del progetto: se vuoto, non compare

CREDITS = [
    ("Whisper (OpenAI)", "riconoscimento vocale", "MIT"),
    ("stable-ts", "allineamento testo-audio", "MIT"),
    ("Demucs (Meta)", "separazione della voce", "MIT"),
    ("FFmpeg / libass", "montaggio video e sottotitoli", "LGPL/GPL"),
    ("Pillow", "immagini nell'anteprima", "MIT-CMU"),
    ("Python e Tcl/Tk", "linguaggio e interfaccia", "PSF / licenza Tcl"),
]

APP_DIR = Path(__file__).resolve().parent
SETTINGS_FILE = APP_DIR / "elv_builder_settings.json"
SETTINGS_VECCHI = [APP_DIR / "eevm_settings.json", APP_DIR / "karaoke_settings.json"]   # versioni precedenti

AUDIO_EXT = (".mp3", ".wav", ".m4a", ".flac", ".ogg")
VIDEO_EXT = (".mp4", ".mov", ".mkv", ".webm", ".avi")
IMG_EXT = (".jpg", ".jpeg", ".png", ".webp")
TXT_EXT = (".txt", ".lrc", "")

# Modalità: etichetta mostrata -> codice interno
MODI = {
    "Sottotitoli + video": "completo",
    "Solo sottotitoli (SRT e ASS)": "solo_sub",
    "Sottotitoli + video senza testo": "sub_e_nudo",
    "Video da sottotitoli già pronti": "video_da_sub",
    "Video senza testo (audio + immagini)": "video_nudo",
    "Sottotitoli su un video esistente": "su_video",
}
DESCRIZIONI = {
    "completo": "Riconosce il testo sull'audio, crea SRT e ASS e monta il video con immagini e karaoke.\n"
                "Servono: Titolo.mp3, Titolo-lyrics.txt, Titolo-cover.jpg",
    "solo_sub": "Riconosce il testo sull'audio e crea solo Titolo.srt e Titolo-karaoke.ass.\n"
                "Servono: Titolo.mp3 (o un video Titolo.mp4), Titolo-lyrics.txt",
    "sub_e_nudo": "Crea SRT e ASS e monta il video SENZA testo: due versioni in un passaggio, oppure\n"
                  "correggi i sottotitoli (es. xxx) e poi usa 'Video da sottotitoli già pronti'.\n"
                  "Servono: Titolo.mp3, Titolo-lyrics.txt, Titolo-cover.jpg",
    "video_da_sub": "Monta il video usando sottotitoli già fatti, senza riconoscimento.\n"
                    "Servono: Titolo.mp3, Titolo-cover.jpg e Titolo-karaoke.ass / Titolo.ass / Titolo.srt",
    "video_nudo": "Monta audio e immagini, senza testo e senza riconoscimento.\n"
                  "Servono: Titolo.mp3, Titolo-cover.jpg",
    "su_video": "Aggiunge i sottotitoli a un video che hai già. Se non ci sono sottotitoli pronti,\n"
                "li crea dall'audio. Servono: Titolo.mp4 (o Titolo-video.mp4) e Titolo-lyrics.txt",
}

RISOLUZIONI = {
    "1920x1080 (YouTube 16:9)": (1920, 1080),
    "1280x720 (16:9, file più leggero)": (1280, 720),
    "1080x1920 (verticale, Shorts/Reels)": (1080, 1920),
}
QUALITA = {  # preset x264, CRF (più basso = migliore)
    "Bozza (veloce)": ("veryfast", 28),
    "Normale": ("veryfast", 21),
    "Alta (lenta)": ("medium", 17),
}
MODELLI = {
    "small (veloce)": "small",
    "medium (consigliato)": "medium",
    "large-v3 (più preciso, lento)": "large-v3",
}
STILI = {
    "Parola evidenziata": False,
    "Riempimento progressivo": True,
}

DEFAULT = {
    "cartella": str(APP_DIR),
    "modalita": "Sottotitoli + video",
    "modello": "medium (consigliato)",
    "lingua": "it",
    "separa_voce": True,
    "riusa_sub": True,
    "traccia_separata": False,
    "risoluzione": "1920x1080 (YouTube 16:9)",
    "qualita": "Normale",
    "dissolvenza": 1.5,
    "font": "Arial",
    "font_size": 64,
    "margine": 70,
    "colore_testo": "#FFFFFF",
    "colore_evid": "#FFD400",
    "stile": "Parola evidenziata",
    "lingua_ui": "",
}

ISTRUZIONI = """COME NOMINARE I FILE

Nella cartella scelta, per ogni canzone usa lo stesso "Titolo":

  Titolo.mp3             l'audio (anche .wav .m4a .flac .ogg)
  Titolo-lyrics.txt      il testo, un verso per riga
                         (i tag tipo [Verse] e [Chorus] vengono ignorati)
  Titolo-cover.jpg       l'immagine (anche .png .webp)
  Titolo-cover2.jpg …    altre immagini, in dissolvenza in quest'ordine

Sottotitoli già pronti (modalità "Video da sottotitoli già pronti"
e "Sottotitoli su un video esistente"), in ordine di preferenza:
  Titolo-karaoke.ass   Titolo.ass   Titolo.srt

Video esistente (modalità "Sottotitoli su un video esistente"):
  Titolo.mp4  oppure  Titolo-video.mp4   (anche .mov .mkv .webm .avi)
  Così puoi prima fare il "Video senza testo" e poi aggiungergli
  i sottotitoli.

"Titolo" deve essere identico nei file: maiuscole, spazi e parentesi
compresi. È lo schema con cui Suno nomina i download.

FILE CREATI
  Titolo.srt                sottotitoli, un verso per riga
  Titolo-karaoke.ass        karaoke con evidenziazione
  Titolo-video.mp4          video con immagini (con o senza testo)
  Titolo-sottotitolato.mp4  video esistente con i sottotitoli

Rielaborare SOVRASCRIVE i file creati.
La cartella "_separazione" (voce isolata) si può cancellare dopo."""

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

# ============================== LINGUE ==============================
# Le chiavi sono i testi italiani; ogni lingua dà la sua traduzione.
# Un testo senza traduzione resta in italiano.

LINGUE = {"it": "Italiano", "en": "English", "de": "Deutsch"}

TRAD = {
"en": {
    # modalità
    "Sottotitoli + video": "Subtitles + video",
    "Solo sottotitoli (SRT e ASS)": "Subtitles only (SRT and ASS)",
    "Sottotitoli + video senza testo": "Subtitles + video without text",
    "Video da sottotitoli già pronti": "Video from existing subtitles",
    "Video senza testo (audio + immagini)": "Video without text (audio + images)",
    "Sottotitoli su un video esistente": "Subtitles on an existing video",
    "Riconosce il testo sull'audio, crea SRT e ASS e monta il video con immagini e karaoke.\nServono: Titolo.mp3, Titolo-lyrics.txt, Titolo-cover.jpg":
        "Aligns the lyrics to the audio, creates SRT and ASS and builds the video with images and karaoke.\nNeeds: Title.mp3, Title-lyrics.txt, Title-cover.jpg",
    "Riconosce il testo sull'audio e crea solo Titolo.srt e Titolo-karaoke.ass.\nServono: Titolo.mp3 (o un video Titolo.mp4), Titolo-lyrics.txt":
        "Aligns the lyrics to the audio and creates only Title.srt and Title-karaoke.ass.\nNeeds: Title.mp3 (or a video Title.mp4), Title-lyrics.txt",
    "Crea SRT e ASS e monta il video SENZA testo: due versioni in un passaggio, oppure\ncorreggi i sottotitoli (es. xxx) e poi usa 'Video da sottotitoli già pronti'.\nServono: Titolo.mp3, Titolo-lyrics.txt, Titolo-cover.jpg":
        "Creates SRT and ASS and builds the video WITHOUT text: two versions in one pass, or\nfix the subtitles (e.g. xxx) and then use 'Video from existing subtitles'.\nNeeds: Title.mp3, Title-lyrics.txt, Title-cover.jpg",
    "Monta il video usando sottotitoli già fatti, senza riconoscimento.\nServono: Titolo.mp3, Titolo-cover.jpg e Titolo-karaoke.ass / Titolo.ass / Titolo.srt":
        "Builds the video from subtitles you already have, without recognition.\nNeeds: Title.mp3, Title-cover.jpg and Title-karaoke.ass / Title.ass / Title.srt",
    "Monta audio e immagini, senza testo e senza riconoscimento.\nServono: Titolo.mp3, Titolo-cover.jpg":
        "Puts audio and images together, without text and without recognition.\nNeeds: Title.mp3, Title-cover.jpg",
    "Aggiunge i sottotitoli a un video che hai già. Se non ci sono sottotitoli pronti,\nli crea dall'audio. Servono: Titolo.mp4 (o Titolo-video.mp4) e Titolo-lyrics.txt":
        "Adds subtitles to a video you already have. If there are no subtitles yet,\nit creates them from the audio. Needs: Title.mp4 (or Title-video.mp4) and Title-lyrics.txt",
    # elenchi
    "1920x1080 (YouTube 16:9)": "1920x1080 (YouTube 16:9)",
    "1280x720 (16:9, file più leggero)": "1280x720 (16:9, smaller file)",
    "1080x1920 (verticale, Shorts/Reels)": "1080x1920 (vertical, Shorts/Reels)",
    "Bozza (veloce)": "Draft (fast)", "Normale": "Normal", "Alta (lenta)": "High (slow)",
    "small (veloce)": "small (fast)", "medium (consigliato)": "medium (recommended)",
    "large-v3 (più preciso, lento)": "large-v3 (most accurate, slow)",
    "Parola evidenziata": "Highlighted word", "Riempimento progressivo": "Progressive fill",
    # credits
    "riconoscimento vocale": "speech recognition", "allineamento testo-audio": "lyrics-to-audio alignment",
    "separazione della voce": "vocal separation", "montaggio video e sottotitoli": "video and subtitle rendering",
    "immagini nell'anteprima": "images in the preview", "linguaggio e interfaccia": "language and interface",
    "Python e Tcl/Tk": "Python and Tcl/Tk", "PSF / licenza Tcl": "PSF / Tcl license",
    # finestra principale
    "{nome} — {esteso} · di {autore}": "{nome} — {esteso} · by {autore}",
    "realizzato dall'{autore}": "made by {autore}",
    "software libero, licenza GNU GPL-3.0": "free software, GNU GPL-3.0 license",
    "Informazioni": "About", "Lingua": "Language",
    "Cartella delle canzoni": "Song folder", "Sfoglia…": "Browse…", "Aggiorna": "Refresh",
    "Come nominare i file": "How to name the files", "Cosa vuoi fare": "What do you want to do",
    "Riconoscimento": "Recognition", "Modello": "Model", "Lingua del brano": "Song language",
    "Isola la voce prima (più preciso)": "Isolate the vocals first (more accurate)",
    "Video": "Video", "Formato": "Format", "Qualità": "Quality", "Dissolvenza (s)": "Crossfade (s)",
    "Video esistente": "Existing video",
    "Se ci sono già sottotitoli pronti, usali (salta il riconoscimento)":
        "If subtitles already exist, use them (skip recognition)",
    "Traccia separata attivabile, senza ricodifica (niente karaoke né colori)":
        "Separate switchable track, no re-encoding (no karaoke, no colours)",
    "Testo a schermo": "On-screen text", "Font": "Font", "Dimensione": "Size",
    "Distanza dal basso": "Distance from bottom", "Stile": "Style",
    "Colore testo": "Text colour", "Colore evidenziato": "Highlight colour",
    "▶  Avvia": "▶  Start", "Apri cartella": "Open folder", "Anteprima testo…": "Text preview…",
    "Cartella non trovata.": "Folder not found.",
    "{n} canzoni trovate.": "{n} songs found.", "1 canzone trovata.": "1 song found.",
    "Nessuna canzone trovata: vedi 'Come nominare i file'.": "No songs found: see 'How to name the files'.",
    "audio": "audio", "video: {nome}": "video: {nome}", "testo": "lyrics",
    "sottotitoli {tipo}": "{tipo} subtitles", "1 immagine": "1 image", "{n} immagini": "{n} images",
    "Chiudi": "Close",
    "Seleziona almeno una canzone.": "Select at least one song.",
    "Controlla i valori numerici.": "Check the numeric values.",
    "Alcune canzoni hanno dato errore: vedi il riquadro in basso.": "Some songs failed: see the box at the bottom.",
    "Elaborazione completata.": "Processing completed.",
    "Fatto.": "Done.", "Finito con errori su: {nomi}": "Finished with errors on: {nomi}",
    "!! ERRORE su '{nome}': {errore}": "!! ERROR on '{nome}': {errore}",
    # informazioni
    "Informazioni su {nome}": "About {nome}",
    "{esteso} · versione {versione}": "{esteso} · version {versione}",
    "Ideato e realizzato dall'{autore}": "Designed and made by {autore}",
    "INFO_TESTO": ("© {anno} {autore}. Free software released under the GNU GPL-3.0 license: you may use, study, "
                   "modify and redistribute it, provided that redistributed versions stay under the same license "
                   "and keep the author's credit. Full text in the LICENSE file.\n\n"
                   "Provided as is, without any warranty. The author is not liable for any damage arising "
                   "from the use of the program.\n\n"
                   "Privacy: everything happens on your computer. Audio, lyrics, images and videos are not sent "
                   "to any external service; only the libraries and recognition models are downloaded from the "
                   "internet, on first use.\n\n"
                   "The program does not check or filter content: whoever processes and publishes videos is solely responsible "
                   "for them, including the rights to music, lyrics and images and the lawfulness of the content. "
                   "Always check subtitles before publishing. Full disclaimer in AVVERTENZE.md."),
    "Realizzato con": "Built with", "Pagina del progetto": "Project page",
    "♥  Sostieni il progetto": "♥  Support the project", "Licenza": "License",
    # anteprima
    "Anteprima testo": "Text preview", "Canzone": "Song", "Testo di prova": "Sample text",
    "Mostra": "Show", "Colore base": "Base colour", "Evidenziato": "Highlighted", "Animazione": "Animation",
    "Anteprima esatta (come nel video)": "Exact preview (as in the video)",
    "Sto creando il fotogramma…": "Creating the frame…",
    "Vista indicativa: si aggiorna mentre cambi le impostazioni nella finestra principale.\n\"Anteprima esatta\" crea un fotogramma vero con lo stesso motore del video.":
        "Approximate view: it updates while you change the settings in the main window.\n\"Exact preview\" renders a real frame with the same engine as the video.",
    "Per vedere le immagini serve Pillow:\nrilancia installa_e_avvia.bat": "Pillow is needed to show images:\nrun installa_e_avvia.bat again",
    "fotogramma {i}/{n}": "frame {i}/{n}", "immagine {i}/{n}": "image {i}/{n}", "nessuna immagine": "no image",
    "Anteprima esatta — fotogramma {w}x{h}": "Exact preview — {w}x{h} frame",
    "Ridotto per stare nello schermo.": "Scaled down to fit the screen.", "Dimensione reale.": "Actual size.",
    # elaborazione
    "Comando fallito ({cmd}).": "Command failed ({cmd}).",
    "ffmpeg non trovato. Lancia installa_e_avvia.bat.": "ffmpeg not found. Run installa_e_avvia.bat.",
    "Il video '{nome}' non ha una traccia audio.": "The video '{nome}' has no audio track.",
    ">> Estraggo l'audio da {nome}…": ">> Extracting audio from {nome}…",
    "ffmpeg ha dato errore:": "ffmpeg reported an error:",
    ">> Separazione della voce (demucs)…": ">> Separating the vocals (demucs)…",
    "demucs non ha prodotto vocals.wav": "demucs did not produce vocals.wav",
    ">> Caricamento modello Whisper '{nome}' (la prima volta lo scarica)…": ">> Loading Whisper model '{nome}' (downloaded the first time)…",
    ">> Allineamento testo-audio…": ">> Aligning lyrics to audio…",
    "Manca '{nome}-lyrics.txt' per il riconoscimento.": "'{nome}-lyrics.txt' is missing for recognition.",
    ">> Testo: {n} versi": ">> Lyrics: {n} lines",
    ">> Creati: {a}, {b}": ">> Created: {a}, {b}",
    "Conversione SRT non riuscita:": "SRT conversion failed:",
    ">> Rendering video {w}x{h}, {immagini}, con testo, durata {d} s…": ">> Rendering video {w}x{h}, {immagini}, with text, length {d} s…",
    ">> Rendering video {w}x{h}, {immagini}, senza testo, durata {d} s…": ">> Rendering video {w}x{h}, {immagini}, without text, length {d} s…",
    ">> Aggiungo i sottotitoli come traccia separata (senza ricodificare il video)…": ">> Adding subtitles as a separate track (no video re-encoding)…",
    ">> Imprimo i sottotitoli sul video {w}x{h}, durata {d} s…": ">> Burning subtitles into the {w}x{h} video, length {d} s…",
    "Anteprima non riuscita:": "Preview failed:",
    "Per il video serve l'audio '{nome}.mp3'.": "The video needs the audio '{nome}.mp3'.",
    "Manca l'immagine '{nome}-cover.jpg'.": "The image '{nome}-cover.jpg' is missing.",
    "Manca l'audio '{nome}.mp3' (o un video '{nome}.mp4').": "The audio '{nome}.mp3' (or a video '{nome}.mp4') is missing.",
    "Manca l'audio '{nome}.mp3'.": "The audio '{nome}.mp3' is missing.",
    ">> Creato: {nome}": ">> Created: {nome}",
    "Nessun sottotitolo pronto ('{nome}-karaoke.ass', '{nome}.ass' o '{nome}.srt').": "No existing subtitles ('{nome}-karaoke.ass', '{nome}.ass' or '{nome}.srt').",
    ">> Uso i sottotitoli esistenti: {nome}": ">> Using existing subtitles: {nome}",
    "Manca il video '{nome}.mp4' (o '{nome}-video.mp4').": "The video '{nome}.mp4' (or '{nome}-video.mp4') is missing.",
    "Nessun sottotitolo pronto e manca '{nome}-lyrics.txt' per crearli.": "No existing subtitles, and '{nome}-lyrics.txt' is missing to create them.",
    "ISTRUZIONI": """HOW TO NAME THE FILES

In the chosen folder, use the same "Title" for every file of a song:

  Title.mp3             the audio (also .wav .m4a .flac .ogg)
  Title-lyrics.txt      the lyrics, one line per row
                        (tags like [Verse] and [Chorus] are ignored)
  Title-cover.jpg       the image (also .png .webp)
  Title-cover2.jpg …    more images, crossfading in this order

Existing subtitles (modes "Video from existing subtitles" and
"Subtitles on an existing video"), in order of preference:
  Title-karaoke.ass   Title.ass   Title.srt

Existing video (mode "Subtitles on an existing video"):
  Title.mp4  or  Title-video.mp4   (also .mov .mkv .webm .avi)
  So you can first make the "Video without text" and then add the
  subtitles to it.

"Title" must be identical in every file: capital letters, spaces and
brackets included. It is the same scheme Suno uses for its downloads.

FILES CREATED
  Title.srt                subtitles, one line per row
  Title-karaoke.ass        karaoke with highlighting
  Title-video.mp4          video with images (with or without text)
  Title-sottotitolato.mp4  existing video with subtitles

Processing again OVERWRITES the files created.
The "_separazione" folder (isolated vocals) can be deleted afterwards.""",
},
"de": {
    "Sottotitoli + video": "Untertitel + Video",
    "Solo sottotitoli (SRT e ASS)": "Nur Untertitel (SRT und ASS)",
    "Sottotitoli + video senza testo": "Untertitel + Video ohne Text",
    "Video da sottotitoli già pronti": "Video aus vorhandenen Untertiteln",
    "Video senza testo (audio + immagini)": "Video ohne Text (Audio + Bilder)",
    "Sottotitoli su un video esistente": "Untertitel auf ein vorhandenes Video",
    "Riconosce il testo sull'audio, crea SRT e ASS e monta il video con immagini e karaoke.\nServono: Titolo.mp3, Titolo-lyrics.txt, Titolo-cover.jpg":
        "Richtet den Songtext am Audio aus, erstellt SRT und ASS und baut das Video mit Bildern und Karaoke.\nBenötigt: Titel.mp3, Titel-lyrics.txt, Titel-cover.jpg",
    "Riconosce il testo sull'audio e crea solo Titolo.srt e Titolo-karaoke.ass.\nServono: Titolo.mp3 (o un video Titolo.mp4), Titolo-lyrics.txt":
        "Richtet den Songtext am Audio aus und erstellt nur Titel.srt und Titel-karaoke.ass.\nBenötigt: Titel.mp3 (oder ein Video Titel.mp4), Titel-lyrics.txt",
    "Crea SRT e ASS e monta il video SENZA testo: due versioni in un passaggio, oppure\ncorreggi i sottotitoli (es. xxx) e poi usa 'Video da sottotitoli già pronti'.\nServono: Titolo.mp3, Titolo-lyrics.txt, Titolo-cover.jpg":
        "Erstellt SRT und ASS und baut das Video OHNE Text: zwei Versionen in einem Durchgang, oder\nkorrigiere die Untertitel (z. B. xxx) und nutze dann 'Video aus vorhandenen Untertiteln'.\nBenötigt: Titel.mp3, Titel-lyrics.txt, Titel-cover.jpg",
    "Monta il video usando sottotitoli già fatti, senza riconoscimento.\nServono: Titolo.mp3, Titolo-cover.jpg e Titolo-karaoke.ass / Titolo.ass / Titolo.srt":
        "Baut das Video aus vorhandenen Untertiteln, ohne Erkennung.\nBenötigt: Titel.mp3, Titel-cover.jpg und Titel-karaoke.ass / Titel.ass / Titel.srt",
    "Monta audio e immagini, senza testo e senza riconoscimento.\nServono: Titolo.mp3, Titolo-cover.jpg":
        "Fügt Audio und Bilder zusammen, ohne Text und ohne Erkennung.\nBenötigt: Titel.mp3, Titel-cover.jpg",
    "Aggiunge i sottotitoli a un video che hai già. Se non ci sono sottotitoli pronti,\nli crea dall'audio. Servono: Titolo.mp4 (o Titolo-video.mp4) e Titolo-lyrics.txt":
        "Fügt einem vorhandenen Video Untertitel hinzu. Gibt es noch keine Untertitel,\nwerden sie aus dem Audio erstellt. Benötigt: Titel.mp4 (oder Titel-video.mp4) und Titel-lyrics.txt",
    "1920x1080 (YouTube 16:9)": "1920x1080 (YouTube 16:9)",
    "1280x720 (16:9, file più leggero)": "1280x720 (16:9, kleinere Datei)",
    "1080x1920 (verticale, Shorts/Reels)": "1080x1920 (hochkant, Shorts/Reels)",
    "Bozza (veloce)": "Entwurf (schnell)", "Normale": "Normal", "Alta (lenta)": "Hoch (langsam)",
    "small (veloce)": "small (schnell)", "medium (consigliato)": "medium (empfohlen)",
    "large-v3 (più preciso, lento)": "large-v3 (am genauesten, langsam)",
    "Parola evidenziata": "Hervorgehobenes Wort", "Riempimento progressivo": "Fortlaufende Füllung",
    "riconoscimento vocale": "Spracherkennung", "allineamento testo-audio": "Text-Audio-Ausrichtung",
    "separazione della voce": "Gesangstrennung", "montaggio video e sottotitoli": "Video- und Untertitel-Rendering",
    "immagini nell'anteprima": "Bilder in der Vorschau", "linguaggio e interfaccia": "Sprache und Oberfläche",
    "Python e Tcl/Tk": "Python und Tcl/Tk", "PSF / licenza Tcl": "PSF / Tcl-Lizenz",
    "{nome} — {esteso} · di {autore}": "{nome} — {esteso} · von {autore}",
    "realizzato dall'{autore}": "entwickelt von {autore}",
    "software libero, licenza GNU GPL-3.0": "freie Software, Lizenz GNU GPL-3.0",
    "Informazioni": "Info", "Lingua": "Sprache",
    "Cartella delle canzoni": "Song-Ordner", "Sfoglia…": "Durchsuchen…", "Aggiorna": "Aktualisieren",
    "Come nominare i file": "Dateien richtig benennen", "Cosa vuoi fare": "Was möchtest du tun",
    "Riconoscimento": "Erkennung", "Modello": "Modell", "Lingua del brano": "Sprache des Songs",
    "Isola la voce prima (più preciso)": "Gesang vorher isolieren (genauer)",
    "Video": "Video", "Formato": "Format", "Qualità": "Qualität", "Dissolvenza (s)": "Überblendung (s)",
    "Video esistente": "Vorhandenes Video",
    "Se ci sono già sottotitoli pronti, usali (salta il riconoscimento)":
        "Vorhandene Untertitel verwenden (Erkennung überspringen)",
    "Traccia separata attivabile, senza ricodifica (niente karaoke né colori)":
        "Separate zuschaltbare Spur, ohne Neukodierung (kein Karaoke, keine Farben)",
    "Testo a schermo": "Text im Bild", "Font": "Schrift", "Dimensione": "Größe",
    "Distanza dal basso": "Abstand von unten", "Stile": "Stil",
    "Colore testo": "Textfarbe", "Colore evidenziato": "Hervorhebungsfarbe",
    "▶  Avvia": "▶  Starten", "Apri cartella": "Ordner öffnen", "Anteprima testo…": "Textvorschau…",
    "Cartella non trovata.": "Ordner nicht gefunden.",
    "{n} canzoni trovate.": "{n} Songs gefunden.", "1 canzone trovata.": "1 Song gefunden.",
    "Nessuna canzone trovata: vedi 'Come nominare i file'.": "Keine Songs gefunden: siehe 'Dateien richtig benennen'.",
    "audio": "Audio", "video: {nome}": "Video: {nome}", "testo": "Songtext",
    "sottotitoli {tipo}": "{tipo}-Untertitel", "1 immagine": "1 Bild", "{n} immagini": "{n} Bilder",
    "Chiudi": "Schließen",
    "Seleziona almeno una canzone.": "Wähle mindestens einen Song aus.",
    "Controlla i valori numerici.": "Bitte die Zahlenwerte prüfen.",
    "Alcune canzoni hanno dato errore: vedi il riquadro in basso.": "Bei einigen Songs gab es Fehler: siehe Feld unten.",
    "Elaborazione completata.": "Verarbeitung abgeschlossen.",
    "Fatto.": "Fertig.", "Finito con errori su: {nomi}": "Mit Fehlern beendet bei: {nomi}",
    "!! ERRORE su '{nome}': {errore}": "!! FEHLER bei '{nome}': {errore}",
    "Informazioni su {nome}": "Über {nome}",
    "{esteso} · versione {versione}": "{esteso} · Version {versione}",
    "Ideato e realizzato dall'{autore}": "Konzipiert und entwickelt von {autore}",
    "INFO_TESTO": ("© {anno} {autore}. Freie Software unter der Lizenz GNU GPL-3.0: Du darfst sie nutzen, "
                   "untersuchen, verändern und weitergeben, sofern weitergegebene Versionen unter derselben Lizenz "
                   "bleiben und den Hinweis auf den Autor behalten. Vollständiger Text in der Datei LICENSE.\n\n"
                   "Bereitgestellt wie besehen, ohne jede Gewährleistung. Der Autor haftet nicht für Schäden, "
                   "die aus der Nutzung des Programms entstehen.\n\n"
                   "Datenschutz: Alles passiert auf deinem Computer. Audio, Texte, Bilder und Videos werden an "
                   "keinen externen Dienst gesendet; aus dem Internet werden nur beim ersten Start die "
                   "Bibliotheken und Erkennungsmodelle geladen.\n\n"
                   "Das Programm prüft oder filtert keine Inhalte: Wer Videos verarbeitet und veröffentlicht, trägt dafür allein "
                   "die Verantwortung, einschließlich der Rechte an Musik, Texten und Bildern und der Rechtmäßigkeit "
                   "der Inhalte. Untertitel vor der Veröffentlichung immer prüfen. Vollständiger Haftungsausschluss in AVVERTENZE.md."),
    "Realizzato con": "Erstellt mit", "Pagina del progetto": "Projektseite",
    "♥  Sostieni il progetto": "♥  Projekt unterstützen", "Licenza": "Lizenz",
    "Anteprima testo": "Textvorschau", "Canzone": "Song", "Testo di prova": "Beispieltext",
    "Mostra": "Anzeigen", "Colore base": "Grundfarbe", "Evidenziato": "Hervorgehoben", "Animazione": "Animation",
    "Anteprima esatta (come nel video)": "Exakte Vorschau (wie im Video)",
    "Sto creando il fotogramma…": "Einzelbild wird erstellt…",
    "Vista indicativa: si aggiorna mentre cambi le impostazioni nella finestra principale.\n\"Anteprima esatta\" crea un fotogramma vero con lo stesso motore del video.":
        "Ungefähre Ansicht: Sie aktualisiert sich, während du die Einstellungen im Hauptfenster änderst.\n\"Exakte Vorschau\" erzeugt ein echtes Einzelbild mit derselben Engine wie das Video.",
    "Per vedere le immagini serve Pillow:\nrilancia installa_e_avvia.bat": "Für Bilder wird Pillow benötigt:\ninstalla_e_avvia.bat erneut starten",
    "fotogramma {i}/{n}": "Einzelbild {i}/{n}", "immagine {i}/{n}": "Bild {i}/{n}", "nessuna immagine": "kein Bild",
    "Anteprima esatta — fotogramma {w}x{h}": "Exakte Vorschau — Einzelbild {w}x{h}",
    "Ridotto per stare nello schermo.": "Verkleinert, um auf den Bildschirm zu passen.", "Dimensione reale.": "Originalgröße.",
    "Comando fallito ({cmd}).": "Befehl fehlgeschlagen ({cmd}).",
    "ffmpeg non trovato. Lancia installa_e_avvia.bat.": "ffmpeg nicht gefunden. Starte installa_e_avvia.bat.",
    "Il video '{nome}' non ha una traccia audio.": "Das Video '{nome}' hat keine Tonspur.",
    ">> Estraggo l'audio da {nome}…": ">> Audio wird aus {nome} extrahiert…",
    "ffmpeg ha dato errore:": "ffmpeg meldet einen Fehler:",
    ">> Separazione della voce (demucs)…": ">> Gesang wird getrennt (demucs)…",
    "demucs non ha prodotto vocals.wav": "demucs hat keine vocals.wav erzeugt",
    ">> Caricamento modello Whisper '{nome}' (la prima volta lo scarica)…": ">> Whisper-Modell '{nome}' wird geladen (beim ersten Mal heruntergeladen)…",
    ">> Allineamento testo-audio…": ">> Text wird am Audio ausgerichtet…",
    "Manca '{nome}-lyrics.txt' per il riconoscimento.": "Für die Erkennung fehlt '{nome}-lyrics.txt'.",
    ">> Testo: {n} versi": ">> Songtext: {n} Zeilen",
    ">> Creati: {a}, {b}": ">> Erstellt: {a}, {b}",
    "Conversione SRT non riuscita:": "SRT-Konvertierung fehlgeschlagen:",
    ">> Rendering video {w}x{h}, {immagini}, con testo, durata {d} s…": ">> Video wird gerendert {w}x{h}, {immagini}, mit Text, Länge {d} s…",
    ">> Rendering video {w}x{h}, {immagini}, senza testo, durata {d} s…": ">> Video wird gerendert {w}x{h}, {immagini}, ohne Text, Länge {d} s…",
    ">> Aggiungo i sottotitoli come traccia separata (senza ricodificare il video)…": ">> Untertitel werden als separate Spur hinzugefügt (ohne Neukodierung)…",
    ">> Imprimo i sottotitoli sul video {w}x{h}, durata {d} s…": ">> Untertitel werden ins Video {w}x{h} eingebrannt, Länge {d} s…",
    "Anteprima non riuscita:": "Vorschau fehlgeschlagen:",
    "Per il video serve l'audio '{nome}.mp3'.": "Für das Video wird das Audio '{nome}.mp3' benötigt.",
    "Manca l'immagine '{nome}-cover.jpg'.": "Das Bild '{nome}-cover.jpg' fehlt.",
    "Manca l'audio '{nome}.mp3' (o un video '{nome}.mp4').": "Das Audio '{nome}.mp3' (oder ein Video '{nome}.mp4') fehlt.",
    "Manca l'audio '{nome}.mp3'.": "Das Audio '{nome}.mp3' fehlt.",
    ">> Creato: {nome}": ">> Erstellt: {nome}",
    "Nessun sottotitolo pronto ('{nome}-karaoke.ass', '{nome}.ass' o '{nome}.srt').": "Keine vorhandenen Untertitel ('{nome}-karaoke.ass', '{nome}.ass' oder '{nome}.srt').",
    ">> Uso i sottotitoli esistenti: {nome}": ">> Vorhandene Untertitel werden verwendet: {nome}",
    "Manca il video '{nome}.mp4' (o '{nome}-video.mp4').": "Das Video '{nome}.mp4' (oder '{nome}-video.mp4') fehlt.",
    "Nessun sottotitolo pronto e manca '{nome}-lyrics.txt' per crearli.": "Keine vorhandenen Untertitel, und zum Erstellen fehlt '{nome}-lyrics.txt'.",
    "ISTRUZIONI": """DATEIEN RICHTIG BENENNEN

Verwende im gewählten Ordner für alle Dateien eines Songs denselben "Titel":

  Titel.mp3             das Audio (auch .wav .m4a .flac .ogg)
  Titel-lyrics.txt      der Songtext, eine Zeile pro Zeile
                        (Tags wie [Verse] und [Chorus] werden ignoriert)
  Titel-cover.jpg       das Bild (auch .png .webp)
  Titel-cover2.jpg …    weitere Bilder, in dieser Reihenfolge überblendet

Vorhandene Untertitel (Modi "Video aus vorhandenen Untertiteln" und
"Untertitel auf ein vorhandenes Video"), in dieser Rangfolge:
  Titel-karaoke.ass   Titel.ass   Titel.srt

Vorhandenes Video (Modus "Untertitel auf ein vorhandenes Video"):
  Titel.mp4  oder  Titel-video.mp4   (auch .mov .mkv .webm .avi)
  So kannst du zuerst das "Video ohne Text" erstellen und ihm dann
  die Untertitel hinzufügen.

"Titel" muss in allen Dateien identisch sein: Groß- und Kleinschreibung,
Leerzeichen und Klammern eingeschlossen. Es ist dasselbe Schema, mit dem
Suno seine Downloads benennt.

ERSTELLTE DATEIEN
  Titel.srt                Untertitel, eine Zeile pro Zeile
  Titel-karaoke.ass        Karaoke mit Hervorhebung
  Titel-video.mp4          Video mit Bildern (mit oder ohne Text)
  Titel-sottotitolato.mp4  vorhandenes Video mit Untertiteln

Eine erneute Verarbeitung ÜBERSCHREIBT die erstellten Dateien.
Der Ordner "_separazione" (isolierter Gesang) kann danach gelöscht werden.""",
},
}

LINGUA_UI = "it"


def _(testo: str, **valori) -> str:
    """Traduce un testo italiano nella lingua dell'interfaccia e inserisce i valori."""
    t = TRAD.get(LINGUA_UI, {}).get(testo, testo)
    return t.format(**valori) if valori else t


def lingua_di_sistema() -> str:
    """'it', 'de' o 'en' secondo la lingua di Windows (o del sistema)."""
    nome = ""
    try:
        if os.name == "nt":
            import ctypes
            import locale
            lcid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
            nome = locale.windows_locale.get(lcid, "")
        if not nome:
            import locale
            nome = (locale.getlocale()[0] or os.environ.get("LANG", ""))
    except Exception:
        nome = os.environ.get("LANG", "")
    nome = nome.lower()
    if nome.startswith(("it", "italian")):
        return "it"
    if nome.startswith(("de", "german")):
        return "de"
    return "en"

TRAD["it"] = {
    "ISTRUZIONI": ISTRUZIONI,
    "INFO_TESTO": ("© {anno} {autore}. Software libero distribuito con licenza GNU GPL-3.0: "
                   "puoi usarlo, studiarlo, modificarlo e ridistribuirlo, a condizione che le versioni "
                   "ridistribuite restino sotto la stessa licenza e mantengano l'indicazione dell'autore. "
                   "Testo completo nel file LICENSE.\n\n"
                   "Fornito così com'è, senza alcuna garanzia. L'autore non risponde di danni derivanti "
                   "dall'uso del programma.\n\n"
                   "Privacy: tutto avviene sul tuo computer. Audio, testi, immagini e video non vengono "
                   "inviati a nessun servizio esterno; da internet si scaricano solo, al primo uso, "
                   "le librerie e i modelli di riconoscimento.\n\n"
                   "Il programma non controlla né filtra i contenuti: chi elabora e pubblica i video ne è l'unico "
                   "responsabile, compresi i diritti su musica, testi e immagini e la liceità dei contenuti. "
                   "Controlla sempre i sottotitoli prima di pubblicare. Avvertenze complete nel file AVVERTENZE.md."),
}


# ============================== FILE ==============================

def _natural_key(p: Path):
    """Ordine naturale sul nome senza estensione: cover, cover2, cover3 … cover10."""
    return ([int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", p.stem)], p.suffix.lower())


def trova(cartella: Path, nome: str, estensioni) -> Path | None:
    for ext in estensioni:
        p = cartella / f"{nome}{ext}"
        if p.is_file():
            return p
    return None


def audio_file(cartella, nome):
    return trova(cartella, nome, AUDIO_EXT)


def testo_file(cartella, nome):
    return trova(cartella, f"{nome}-lyrics", TXT_EXT)


def video_sorgente(cartella, nome):
    return trova(cartella, nome, VIDEO_EXT) or trova(cartella, f"{nome}-video", VIDEO_EXT)


def sottotitoli(cartella: Path, nome: str) -> Path | None:
    """Sottotitoli già pronti: preferisce il karaoke ASS, poi ASS, poi SRT."""
    for cand in (f"{nome}-karaoke.ass", f"{nome}.ass", f"{nome}.srt"):
        p = cartella / cand
        if p.is_file():
            return p
    return None


def immagini(cartella: Path, nome: str) -> list[Path]:
    pref = f"{nome}-cover".lower()
    imgs = [f for f in cartella.iterdir()
            if f.is_file() and f.suffix.lower() in IMG_EXT and f.stem.lower().startswith(pref)]
    return sorted(imgs, key=_natural_key)


def canzoni(cartella: Path) -> list[str]:
    """Titoli che hanno almeno un audio o un video di partenza."""
    titoli = set()
    for f in cartella.iterdir():
        if not f.is_file():
            continue
        ext, stem = f.suffix.lower(), f.stem
        if ext in AUDIO_EXT and not stem.startswith("_"):
            titoli.add(stem)
        elif ext in VIDEO_EXT:
            if stem.lower().endswith("-sottotitolato"):
                continue
            if stem.lower().endswith("-video"):
                stem = stem[:-len("-video")]
            titoli.add(stem)
    return sorted(titoli, key=lambda t: _natural_key(Path(t + ".x")))


def descrivi(cartella: Path, nome: str) -> str:
    parti = []
    if audio_file(cartella, nome):
        parti.append(_("audio"))
    v = video_sorgente(cartella, nome)
    if v:
        parti.append(_("video: {nome}", nome=v.name))
    if testo_file(cartella, nome):
        parti.append(_("testo"))
    s = sottotitoli(cartella, nome)
    if s:
        parti.append(_("sottotitoli {tipo}", tipo=s.suffix[1:].upper()))
    n = len(immagini(cartella, nome))
    parti.append(_("1 immagine") if n == 1 else _("{n} immagini", n=n))
    return ", ".join(parti)


def pulisci_testo(raw: str) -> str:
    righe = []
    for r in raw.splitlines():
        r = re.sub(r"\[.*?\]", "", r).strip()   # tag di sezione e timestamp LRC
        r = re.sub(r"\(.*?\)", "", r).strip()   # indicazioni tra parentesi tonde
        if r:
            righe.append(r)
    return "\n".join(righe)


# ============================== UTILITÀ ==============================

def hex_to_ass(colore: str) -> str:
    """'#RRGGBB' -> '&H00BBGGRR' (formato colore ASS)."""
    c = colore.lstrip("#")
    return f"&H00{c[4:6]}{c[2:4]}{c[0:2]}".upper()


def hex_to_bgr(colore: str) -> str:
    c = colore.lstrip("#")
    return f"{c[4:6]}{c[2:4]}{c[0:2]}".upper()


def python_console() -> str:
    """Interprete con console (python.exe) anche se l'app gira con pythonw.exe."""
    exe = Path(sys.executable)
    if exe.name.lower() == "pythonw.exe":
        alt = exe.with_name("python.exe")
        if alt.is_file():
            return str(alt)
    return str(exe)


def esegui(cmd, log, cwd=None):
    """Esegue un comando mostrando l'output nel log (righe di avanzamento diradate)."""
    p = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
    ultimo = 0.0
    coda = []
    for riga in p.stdout:
        riga = riga.rstrip()
        if not riga:
            continue
        coda = (coda + [riga])[-20:]
        if "%|" in riga:  # barra di avanzamento: al massimo una riga ogni 3 s
            if time.time() - ultimo < 3:
                continue
            ultimo = time.time()
        log(riga)
    if p.wait() != 0:
        raise RuntimeError(_("Comando fallito ({cmd}).", cmd=Path(cmd[0]).name) + "\n" + "\n".join(coda[-8:]))


def controlla_ffmpeg():
    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        raise RuntimeError(_("ffmpeg non trovato. Lancia installa_e_avvia.bat."))


def durata(media: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", str(media)],
                         capture_output=True, text=True, creationflags=NO_WINDOW)
    return float(out.stdout.strip())


def dimensioni_video(video: Path) -> tuple[int, int]:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0",
                          "-show_entries", "stream=width,height:stream_side_data=rotation",
                          "-of", "json", str(video)],
                         capture_output=True, text=True, creationflags=NO_WINDOW)
    st = json.loads(out.stdout)["streams"][0]
    W, H = int(st["width"]), int(st["height"])
    rot = 0
    for sd in st.get("side_data_list", []) or []:
        if "rotation" in sd:
            rot = abs(int(float(sd["rotation"])))
    if rot in (90, 270):   # video del telefono registrati in verticale
        W, H = H, W
    return W, H


def ha_audio(video: Path) -> bool:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries",
                          "stream=index", "-of", "csv=p=0", str(video)],
                         capture_output=True, text=True, creationflags=NO_WINDOW)
    return bool(out.stdout.strip())


def estrai_audio(video: Path, log) -> Path:
    if not ha_audio(video):
        raise RuntimeError(_("Il video '{nome}' non ha una traccia audio.", nome=video.name))
    out = video.parent / f"_audio_{video.stem}.wav"
    log(_(">> Estraggo l'audio da {nome}…", nome=video.name))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(video), "-vn",
                    "-ac", "2", "-ar", "44100", str(out)],
                   check=True, creationflags=NO_WINDOW)
    return out


def ffmpeg_con_progresso(cmd, cwd, dur, log):
    p = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         text=True, encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
    soglia = 10
    for riga in p.stdout:
        if riga.startswith("out_time_us=") or riga.startswith("out_time_ms="):
            try:
                pct = int(riga.split("=")[1]) / 1e6 / dur * 100
            except (ValueError, ZeroDivisionError):
                continue
            if pct >= soglia:
                log(f"   video: {min(int(pct), 100)}%")
                soglia += 10
    err = p.stderr.read()
    if p.wait() != 0:
        raise RuntimeError(_("ffmpeg ha dato errore:") + "\n" + err[-1500:])


# ============================== SOTTOTITOLI ==============================

def separa_voce(audio: Path, cartella: Path, log) -> Path:
    log(_(">> Separazione della voce (demucs)…"))
    out = cartella / "_separazione"
    esegui([python_console(), "-m", "demucs", "--two-stems=vocals", "-o", str(out), str(audio)], log)
    atteso = out / "htdemucs" / audio.stem / "vocals.wav"
    if atteso.is_file():
        return atteso
    trovato = next(out.rglob(f"{audio.stem}/vocals.wav"), None) or next(out.rglob("vocals.wav"), None)
    if trovato is None:
        raise RuntimeError(_("demucs non ha prodotto vocals.wav"))
    return trovato


_modello_cache = {}


def allinea(audio: Path, testo: str, cfg: dict, log):
    nome_modello = MODELLI[cfg["modello"]]
    import stable_whisper
    if nome_modello not in _modello_cache:
        log(_(">> Caricamento modello Whisper '{nome}' (la prima volta lo scarica)…", nome=nome_modello))
        _modello_cache[nome_modello] = stable_whisper.load_model(nome_modello)
    model = _modello_cache[nome_modello]
    log(_(">> Allineamento testo-audio…"))
    try:
        return model.align(str(audio), testo, language=cfg["lingua"], original_split=True)
    except TypeError:
        return model.align(str(audio), testo, language=cfg["lingua"])


def esporta_ass(result, ass: Path, cfg: dict):
    tentativi = [
        dict(font=cfg["font"], font_size=int(cfg["font_size"]),
             highlight_color=hex_to_bgr(cfg["colore_evid"]), karaoke=STILI[cfg["stile"]]),
        dict(highlight_color=hex_to_bgr(cfg["colore_evid"])),
        dict(),
    ]
    for kw in tentativi:
        try:
            result.to_ass(str(ass), **kw)
            return
        except TypeError:
            continue


def crea_sottotitoli(cartella: Path, nome: str, sorgente_audio: Path, cfg: dict, log) -> Path:
    """Riconoscimento: crea Titolo.srt e Titolo-karaoke.ass, restituisce l'ASS."""
    tf = testo_file(cartella, nome)
    if tf is None:
        raise RuntimeError(_("Manca '{nome}-lyrics.txt' per il riconoscimento.", nome=nome))
    testo = pulisci_testo(tf.read_text(encoding="utf-8", errors="ignore"))
    log(_(">> Testo: {n} versi", n=len(testo.splitlines())))

    audio_align = separa_voce(sorgente_audio, cartella, log) if cfg["separa_voce"] else sorgente_audio
    result = allinea(audio_align, testo, cfg, log)

    srt = cartella / f"{nome}.srt"
    ass = cartella / f"{nome}-karaoke.ass"
    result.to_srt_vtt(str(srt), word_level=False)
    esporta_ass(result, ass, cfg)
    log(_(">> Creati: {a}, {b}", a=srt.name, b=ass.name))
    return ass


def prepara_ass(sub: Path, cartella: Path, W: int, H: int) -> Path:
    """Copia temporanea in ASS (converte da SRT se serve) con la risoluzione del video."""
    tmp = cartella / "_karaoke_tmp.ass"
    if sub.suffix.lower() == ".srt":
        conv = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(sub), str(tmp)],
                              capture_output=True, text=True, creationflags=NO_WINDOW)
        if conv.returncode != 0:
            raise RuntimeError(_("Conversione SRT non riuscita:") + "\n" + conv.stderr[-800:])
    else:
        shutil.copy(sub, tmp)
    txt = tmp.read_text(encoding="utf-8")
    txt = re.sub(r"(?m)^PlayRes[XY]:.*\n?", "", txt)
    txt = txt.replace("[Script Info]", f"[Script Info]\nPlayResX: {W}\nPlayResY: {H}", 1)
    tmp.write_text(txt, encoding="utf-8")
    return tmp


def filtro_sottotitoli(cfg: dict, scala: float = 1.0) -> str:
    """Filtro ffmpeg che imprime _karaoke_tmp.ass con lo stile scelto nella finestra."""
    if STILI[cfg["stile"]]:   # con \k il testo passa dal colore secondario al primario
        colori = (f"PrimaryColour={hex_to_ass(cfg['colore_evid'])},"
                  f"SecondaryColour={hex_to_ass(cfg['colore_testo'])}")
    else:
        colori = (f"PrimaryColour={hex_to_ass(cfg['colore_testo'])},"
                  f"SecondaryColour={hex_to_ass(cfg['colore_testo'])}")
    stile = (f"FontName={cfg['font']},FontSize={max(8, round(int(cfg['font_size']) * scala))},{colori},"
             f"Alignment=2,MarginV={round(int(cfg['margine']) * scala)},Outline=3,Shadow=1,BorderStyle=1")
    return f"subtitles=_karaoke_tmp.ass:force_style='{stile}'"


# ============================== VIDEO ==============================

def crea_slideshow(audio: Path, imgs: list[Path], sub: Path | None, out_mp4: Path, cfg: dict, log):
    """Immagini in dissolvenza + audio, con sottotitoli impressi se sub non è None."""
    controlla_ffmpeg()
    cartella = out_mp4.parent
    W, H = RISOLUZIONI[cfg["risoluzione"]]
    preset, crf = QUALITA[cfg["qualita"]]
    dur = durata(audio)
    N = len(imgs)
    F = float(cfg["dissolvenza"]) if N > 1 else 0.0
    L = (dur + (N - 1) * F) / N            # durata di ogni immagine, sovrapposizioni comprese
    if N > 1 and F > L / 3:                # dissolvenza troppo lunga per tante immagini
        F = round(L / 3, 2)
        L = (dur + (N - 1) * F) / N

    tmp_ass = prepara_ass(sub, cartella, W, H) if sub else None
    # font e margine sono pensati per 1080 righe: si scalano per il 720p
    scala = min(W, H) / 1080

    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-nostats", "-progress", "pipe:1"]
    parti = []
    for i, img in enumerate(imgs):
        cmd += ["-loop", "1", "-framerate", "25", "-t", f"{L + 0.5:.3f}", "-i", str(img)]
        parti.append(
            f"[{i}:v]split=2[a{i}][b{i}];"
            f"[a{i}]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=25:5[bg{i}];"
            f"[b{i}]scale={W}:{H}:force_original_aspect_ratio=decrease[fg{i}];"
            f"[bg{i}][fg{i}]overlay=(W-w)/2:(H-h)/2,setsar=1,fps=25,format=yuv420p[v{i}]"
        )
    ultimo = "v0"
    for k in range(1, N):
        parti.append(f"[{ultimo}][v{k}]xfade=transition=fade:duration={F}:offset={k * (L - F):.3f}[x{k}]")
        ultimo = f"x{k}"
    testo = f"{filtro_sottotitoli(cfg, scala)}," if tmp_ass else ""
    parti.append(f"[{ultimo}]{testo}format=yuv420p[v]")

    cmd += ["-i", str(audio), "-filter_complex", ";".join(parti),
            "-map", "[v]", "-map", f"{N}:a",
            "-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-tune", "stillimage", "-r", "25",
            "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out_mp4.name]

    imm = _("1 immagine") if N == 1 else _("{n} immagini", n=N)
    modello_log = (">> Rendering video {w}x{h}, {immagini}, con testo, durata {d} s…" if tmp_ass
                   else ">> Rendering video {w}x{h}, {immagini}, senza testo, durata {d} s…")
    log(_(modello_log, w=W, h=H, immagini=imm, d=f"{dur:.0f}"))
    try:
        ffmpeg_con_progresso(cmd, cartella, dur, log)
    finally:
        if tmp_ass:
            tmp_ass.unlink(missing_ok=True)


def sottotitoli_su_video(video: Path, sub: Path, out_mp4: Path, cfg: dict, log):
    controlla_ffmpeg()
    cartella = out_mp4.parent
    dur = durata(video)

    if cfg["traccia_separata"]:
        srt_tmp = cartella / "_sub_tmp.srt"
        if sub.suffix.lower() == ".srt":
            shutil.copy(sub, srt_tmp)
        else:   # la traccia MP4 supporta solo testo semplice: ASS -> SRT
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(sub), str(srt_tmp)],
                           check=True, creationflags=NO_WINDOW)
        lingua = {"it": "ita", "en": "eng", "de": "ger", "es": "spa", "fr": "fre"}.get(cfg["lingua"], cfg["lingua"])
        log(_(">> Aggiungo i sottotitoli come traccia separata (senza ricodificare il video)…"))
        cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-nostats", "-progress", "pipe:1",
               "-i", str(video), "-i", srt_tmp.name,
               "-map", "0:v:0", "-map", "0:a?", "-map", "1:0",
               "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-c:s", "mov_text",
               "-metadata:s:s:0", f"language={lingua}", "-disposition:s:0", "default",
               "-movflags", "+faststart", out_mp4.name]
        try:
            ffmpeg_con_progresso(cmd, cartella, dur, log)
        finally:
            srt_tmp.unlink(missing_ok=True)
        return

    W, H = dimensioni_video(video)
    preset, crf = QUALITA[cfg["qualita"]]
    tmp_ass = prepara_ass(sub, cartella, W, H)
    scala = min(W, H) / 1080
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-nostats", "-progress", "pipe:1",
           "-i", str(video),
           "-vf", f"{filtro_sottotitoli(cfg, scala)},format=yuv420p",
           "-map", "0:v:0", "-map", "0:a?",
           "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
           "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out_mp4.name]
    log(_(">> Imprimo i sottotitoli sul video {w}x{h}, durata {d} s…", w=W, h=H, d=f"{dur:.0f}"))
    try:
        ffmpeg_con_progresso(cmd, cartella, dur, log)
    finally:
        tmp_ass.unlink(missing_ok=True)


# ============================== ANTEPRIMA ==============================

ANTEPRIMA_DIR = Path(tempfile.gettempdir()) / "elv_builder_anteprima"


def fotogrammi_video(video: Path, quanti: int = 3) -> list[Path]:
    """Estrae alcuni fotogrammi (a 20/50/80% circa) da usare come sfondo dell'anteprima."""
    ANTEPRIMA_DIR.mkdir(exist_ok=True)
    dur = durata(video)
    out = []
    for i in range(quanti):
        t = dur * (i + 1) / (quanti + 1)
        png = ANTEPRIMA_DIR / f"frame_{abs(hash(str(video))) % 10**8}_{i}.png"
        if not png.is_file():
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", str(video),
                            "-frames:v", "1", str(png)], creationflags=NO_WINDOW)
        if png.is_file():
            out.append(png)
    return out


def ass_prova(testo: str, k: int, vista: str, cfg: dict, W: int, H: int) -> tuple[str, float]:
    """ASS con una riga di prova e l'istante in cui fotografarla."""
    parole = testo.split() or ["Testo"]
    k = max(0, min(k, len(parole) - 1))
    if STILI[cfg["stile"]]:   # riempimento progressivo: \k, 0,5 s a parola dopo 0,5 s di attesa
        riga = "{\\k50}" + " ".join("{\\k50}" + w for w in parole)
        t = 0.2 if vista == "base" else 0.5 + 0.5 * k + 0.25
    else:                      # parola evidenziata: colore in linea sulla parola k
        evid = hex_to_ass(cfg["colore_evid"]).replace("&H00", "&H")
        if vista == "base":
            riga = " ".join(parole)
        else:
            riga = " ".join(("{\\1c" + evid + "&}" + w + "{\\r}") if i == k else w
                            for i, w in enumerate(parole))
        t = 0.5
    ass = ("[Script Info]\nScriptType: v4.00+\nWrapStyle: 0\n"
           f"PlayResX: {W}\nPlayResY: {H}\n\n"
           "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, "
           "BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, "
           "Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
           "Style: Default,Arial,48,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,3,1,2,"
           "10,10,10,1\n\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, "
           f"Effect, Text\nDialogue: 0,0:00:00.00,0:01:00.00,Default,,0,0,0,,{riga}\n")
    return ass, t


def anteprima_esatta(sfondo: Path | None, testo: str, k: int, vista: str, cfg: dict,
                     W: int, H: int, su_video: bool) -> Path:
    """Fotogramma reale, con lo stesso motore (ffmpeg + libass) usato per il video."""
    controlla_ffmpeg()
    ANTEPRIMA_DIR.mkdir(exist_ok=True)
    ass, t = ass_prova(testo, k, vista, cfg, W, H)
    (ANTEPRIMA_DIR / "_karaoke_tmp.ass").write_text(ass, encoding="utf-8")
    out = ANTEPRIMA_DIR / "anteprima_esatta.png"
    if sfondo is None:
        ingresso = ["-f", "lavfi", "-i", f"color=c=0x282828:s={W}x{H}:r=25"]
        comp = "[0:v]setsar=1[c]"
    elif su_video:
        ingresso = ["-loop", "1", "-framerate", "25", "-i", str(Path(sfondo).resolve())]
        comp = f"[0:v]scale={W}:{H},setsar=1[c]"
    else:
        ingresso = ["-loop", "1", "-framerate", "25", "-i", str(Path(sfondo).resolve())]
        comp = (f"[0:v]split=2[a][b];"
                f"[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=25:5[bg];"
                f"[b]scale={W}:{H}:force_original_aspect_ratio=decrease[fg];"
                f"[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1[c]")
    scala = min(W, H) / 1080
    filtro = f"{comp};[c]{filtro_sottotitoli(cfg, scala)}[v]"
    cmd = (["ffmpeg", "-y", "-loglevel", "error"] + ingresso +
           ["-t", f"{t + 1:.2f}", "-filter_complex", filtro, "-map", "[v]",
            "-ss", f"{t:.2f}", "-frames:v", "1", str(out)])
    r = subprocess.run(cmd, cwd=ANTEPRIMA_DIR, capture_output=True, text=True, creationflags=NO_WINDOW)
    if r.returncode != 0 or not out.is_file():
        raise RuntimeError(_("Anteprima non riuscita:") + "\n" + r.stderr[-800:])
    return out


# ============================== MODALITÀ ==============================

def serve(cond, messaggio):
    if not cond:
        raise RuntimeError(messaggio)


def elabora(cartella: Path, nome: str, cfg: dict, log):
    modo = MODI[cfg["modalita"]]
    log(f"\n========== {nome} — {_(cfg['modalita'])} ==========")
    audio = audio_file(cartella, nome)
    temporanei = []

    try:
        if modo in ("completo", "solo_sub", "sub_e_nudo"):
            serve(testo_file(cartella, nome), _("Manca '{nome}-lyrics.txt' per il riconoscimento.", nome=nome))
            if modo in ("completo", "sub_e_nudo"):
                serve(audio, _("Per il video serve l'audio '{nome}.mp3'.", nome=nome))
                imgs = immagini(cartella, nome)
                serve(imgs, _("Manca l'immagine '{nome}-cover.jpg'.", nome=nome))
            sorgente = audio
            if sorgente is None:
                video = video_sorgente(cartella, nome)
                serve(video, _("Manca l'audio '{nome}.mp3' (o un video '{nome}.mp4').", nome=nome))
                sorgente = estrai_audio(video, log)
                temporanei.append(sorgente)
            ass = crea_sottotitoli(cartella, nome, sorgente, cfg, log)
            if modo in ("completo", "sub_e_nudo"):
                out = cartella / f"{nome}-video.mp4"
                crea_slideshow(audio, imgs, ass if modo == "completo" else None, out, cfg, log)
                log(_(">> Creato: {nome}", nome=out.name))

        elif modo == "video_da_sub":
            serve(audio, _("Manca l'audio '{nome}.mp3'.", nome=nome))
            sub = sottotitoli(cartella, nome)
            serve(sub, _("Nessun sottotitolo pronto ('{nome}-karaoke.ass', '{nome}.ass' o '{nome}.srt').", nome=nome))
            imgs = immagini(cartella, nome)
            serve(imgs, _("Manca l'immagine '{nome}-cover.jpg'.", nome=nome))
            log(_(">> Uso i sottotitoli esistenti: {nome}", nome=sub.name))
            out = cartella / f"{nome}-video.mp4"
            crea_slideshow(audio, imgs, sub, out, cfg, log)
            log(_(">> Creato: {nome}", nome=out.name))

        elif modo == "video_nudo":
            serve(audio, _("Manca l'audio '{nome}.mp3'.", nome=nome))
            imgs = immagini(cartella, nome)
            serve(imgs, _("Manca l'immagine '{nome}-cover.jpg'.", nome=nome))
            out = cartella / f"{nome}-video.mp4"
            crea_slideshow(audio, imgs, None, out, cfg, log)
            log(_(">> Creato: {nome}", nome=out.name))

        elif modo == "su_video":
            video = video_sorgente(cartella, nome)
            serve(video, _("Manca il video '{nome}.mp4' (o '{nome}-video.mp4').", nome=nome))
            sub = sottotitoli(cartella, nome) if cfg["riusa_sub"] else None
            if sub:
                log(_(">> Uso i sottotitoli esistenti: {nome}", nome=sub.name))
            else:
                serve(testo_file(cartella, nome),
                      _("Nessun sottotitolo pronto e manca '{nome}-lyrics.txt' per crearli.", nome=nome))
                sorgente = audio
                if sorgente is None:
                    sorgente = estrai_audio(video, log)
                    temporanei.append(sorgente)
                sub = crea_sottotitoli(cartella, nome, sorgente, cfg, log)
            out = cartella / f"{nome}-sottotitolato.mp4"
            sottotitoli_su_video(video, sub, out, cfg, log)
            log(_(">> Creato: {nome}", nome=out.name))
    finally:
        for t in temporanei:
            t.unlink(missing_ok=True)


# ============================== INTERFACCIA ==============================

class _LogWriter:
    """Reindirizza stdout/stderr (anche delle librerie) nel riquadro di log."""

    def __init__(self, log):
        self.log, self.buf, self.ultimo = log, "", 0.0

    def write(self, s):
        self.buf += s
        parti = re.split(r"[\r\n]", self.buf)
        self.buf = parti.pop()
        for r in parti:
            r = r.strip()
            if not r:
                continue
            if "%|" in r:
                if time.time() - self.ultimo < 3:
                    continue
                self.ultimo = time.time()
            self.log(r)

    def flush(self):
        pass

    def isatty(self):
        return False


def carica_logo(lato: int):
    """Logo ELV Builder ridimensionato (Pillow se c'è, altrimenti Tk). None se manca il file."""
    f = APP_DIR / "elv_logo.png"
    if not f.is_file():
        return None
    try:
        from PIL import Image, ImageTk
        return ImageTk.PhotoImage(Image.open(f).resize((lato, lato), Image.LANCZOS))
    except Exception:
        try:
            img = tk.PhotoImage(file=str(f))
            fattore = max(1, round(img.width() / lato))
            return img.subsample(fattore, fattore)
        except tk.TclError:
            return None


class App:
    def __init__(self, root):
        self.root = root
        self.q = queue.Queue()
        self.lavoro = None
        self.titoli = []
        cfg = dict(DEFAULT)
        try:
            fonte = next((f for f in [SETTINGS_FILE] + SETTINGS_VECCHI if f.is_file()), SETTINGS_FILE)
            salvate = json.loads(fonte.read_text(encoding="utf-8"))
            cfg.update({k: v for k, v in salvate.items() if k in DEFAULT})
        except Exception:
            pass
        if cfg["modalita"] not in MODI:
            cfg["modalita"] = DEFAULT["modalita"]
        if cfg["lingua_ui"] not in LINGUE:
            cfg["lingua_ui"] = lingua_di_sistema()
        globals()["LINGUA_UI"] = cfg["lingua_ui"]
        self.riavvia = False

        root.title(_("{nome} — {esteso} · di {autore}", nome=APP_NOME, esteso=APP_NOME_ESTESO, autore=APP_AUTORE))
        root.minsize(820, 820)
        sys.stdout = sys.stderr = _LogWriter(self.log)

        self.v = {k: (tk.BooleanVar(value=v) if isinstance(v, bool) else tk.StringVar(value=str(v)))
                  for k, v in cfg.items()}

        pad = dict(padx=8, pady=4)
        # --- Icona della finestra e della barra delle applicazioni
        self.loghi = {n: carica_logo(n) for n in (16, 32, 48, 64, 160)}
        if os.name == "nt" and (APP_DIR / "elv_builder.ico").is_file():
            try:
                root.iconbitmap(default=str(APP_DIR / "elv_builder.ico"))
            except tk.TclError:
                pass
        icone = [self.loghi[n] for n in (64, 32, 16) if self.loghi[n]]
        if icone:
            root.iconphoto(True, *icone)

        # --- Intestazione con logo, nome e autore
        testa = tk.Frame(root, background="#1f2a36", padx=14, pady=8)
        testa.pack(fill="x")
        if self.loghi[48]:
            tk.Label(testa, image=self.loghi[48], bg="#1f2a36").pack(side="left", padx=(0, 10))
        tk.Label(testa, text=APP_NOME, font=("Segoe UI", 18, "bold"), fg="#FFD400",
                 bg="#1f2a36").pack(side="left")
        tk.Label(testa, text=f"  {APP_NOME_ESTESO}", font=("Segoe UI", 11), fg="#dfe6ee",
                 bg="#1f2a36").pack(side="left", pady=(6, 0))
        tk.Label(testa, text=_("realizzato dall'{autore}", autore=APP_AUTORE), font=("Segoe UI", 10, "italic"),
                 fg="#dfe6ee", bg="#1f2a36").pack(side="right", pady=(6, 0))

        # --- Piè di pagina: copyright, licenza, informazioni
        piede = ttk.Frame(root, padding=(10, 2, 10, 6))
        piede.pack(side="bottom", fill="x")
        ttk.Label(piede, foreground="#666",
                  text=f"© {APP_ANNO} {APP_AUTORE} · {APP_NOME} {APP_VERSIONE} · "
                       + _("software libero, licenza GNU GPL-3.0")).pack(side="left")
        ttk.Button(piede, text=_("Informazioni"), command=self.informazioni).pack(side="right")
        self.v_lingua = tk.StringVar(value=LINGUE[LINGUA_UI])
        cb_l = ttk.Combobox(piede, textvariable=self.v_lingua, values=list(LINGUE.values()),
                            state="readonly", width=10)
        cb_l.pack(side="right", padx=6)
        cb_l.bind("<<ComboboxSelected>>", lambda e: self.cambia_lingua())
        ttk.Label(piede, text="🌐").pack(side="right")

        main = ttk.Frame(root, padding=10)
        main.pack(fill="both", expand=True)

        # --- Cartella e canzoni
        f = ttk.LabelFrame(main, text=_("Cartella delle canzoni"), padding=8)
        f.pack(fill="x", **pad)
        ttk.Entry(f, textvariable=self.v["cartella"]).grid(row=0, column=0, sticky="ew")
        ttk.Button(f, text=_("Sfoglia…"), command=self.sfoglia).grid(row=0, column=1, padx=4)
        ttk.Button(f, text=_("Aggiorna"), command=self.aggiorna).grid(row=0, column=2)
        ttk.Button(f, text=_("Come nominare i file"), command=self.istruzioni).grid(row=0, column=3, padx=4)
        f.columnconfigure(0, weight=1)
        self.lista = tk.Listbox(f, selectmode="multiple", height=4, exportselection=False)
        self.lista.grid(row=1, column=0, columnspan=4, sticky="ew", pady=(6, 0))
        self.info = ttk.Label(f, text="", foreground="#666")
        self.info.grid(row=2, column=0, columnspan=4, sticky="w")

        # --- Modalità
        m = ttk.LabelFrame(main, text=_("Cosa vuoi fare"), padding=8)
        m.pack(fill="x", **pad)
        cb = self._combo(m, "modalita", MODI, 42)
        cb.grid(row=0, column=0, sticky="w")
        cb.bind("<<ComboboxSelected>>", lambda e: self.aggiorna_modalita())
        self.desc = ttk.Label(m, text="", foreground="#444", justify="left")
        self.desc.grid(row=1, column=0, sticky="w", pady=(6, 0))

        opz = ttk.Frame(main)
        opz.pack(fill="x", **pad)

        # --- Riconoscimento
        self.f_ric = r = ttk.LabelFrame(opz, text=_("Riconoscimento"), padding=8)
        r.grid(row=0, column=0, sticky="nsew", padx=(0, 4))
        ttk.Label(r, text=_("Modello")).grid(row=0, column=0, sticky="w")
        self._combo(r, "modello", MODELLI,
                     width=26).grid(row=0, column=1, **pad)
        ttk.Label(r, text=_("Lingua del brano")).grid(row=1, column=0, sticky="w")
        ttk.Entry(r, textvariable=self.v["lingua"], width=6).grid(row=1, column=1, sticky="w", **pad)
        ttk.Checkbutton(r, text=_("Isola la voce prima (più preciso)"),
                        variable=self.v["separa_voce"]).grid(row=2, column=0, columnspan=2, sticky="w")

        # --- Video
        self.f_vid = vd = ttk.LabelFrame(opz, text=_("Video"), padding=8)
        vd.grid(row=0, column=1, sticky="nsew", padx=(4, 0))
        self.w_formato = [ttk.Label(vd, text=_("Formato")),
                          self._combo(vd, "risoluzione", RISOLUZIONI, 32)]
        self.w_formato[0].grid(row=0, column=0, sticky="w")
        self.w_formato[1].grid(row=0, column=1, **pad)
        self.w_qualita = [ttk.Label(vd, text=_("Qualità")),
                          self._combo(vd, "qualita", QUALITA, 32)]
        self.w_qualita[0].grid(row=1, column=0, sticky="w")
        self.w_qualita[1].grid(row=1, column=1, **pad)
        self.w_dissolv = [ttk.Label(vd, text=_("Dissolvenza (s)")),
                          ttk.Spinbox(vd, textvariable=self.v["dissolvenza"], from_=0.5, to=5,
                                      increment=0.5, width=6)]
        self.w_dissolv[0].grid(row=2, column=0, sticky="w")
        self.w_dissolv[1].grid(row=2, column=1, sticky="w", **pad)
        opz.columnconfigure(0, weight=1)
        opz.columnconfigure(1, weight=1)

        # --- Video esistente
        self.f_esist = e = ttk.LabelFrame(main, text=_("Video esistente"), padding=8)
        e.pack(fill="x", **pad)
        ttk.Checkbutton(e, text=_("Se ci sono già sottotitoli pronti, usali (salta il riconoscimento)"),
                        variable=self.v["riusa_sub"]).grid(row=0, column=0, sticky="w")
        ttk.Checkbutton(e, text=_("Traccia separata attivabile, senza ricodifica (niente karaoke né colori)"),
                        variable=self.v["traccia_separata"],
                        command=self.aggiorna_modalita).grid(row=1, column=0, sticky="w")

        # --- Testo
        self.f_txt = t = ttk.LabelFrame(main, text=_("Testo a schermo"), padding=8)
        t.pack(fill="x", **pad)
        fonts = sorted(set(tkfont.families(root)))
        ttk.Label(t, text=_("Font")).grid(row=0, column=0, sticky="w")
        self.cb_font = ttk.Combobox(t, textvariable=self.v["font"], values=fonts, width=28)
        self.cb_font.grid(row=0, column=1, **pad)
        ttk.Label(t, text=_("Dimensione")).grid(row=0, column=2, sticky="w")
        ttk.Spinbox(t, textvariable=self.v["font_size"], from_=24, to=160, width=6).grid(row=0, column=3, **pad)
        ttk.Label(t, text=_("Distanza dal basso")).grid(row=0, column=4, sticky="w")
        ttk.Spinbox(t, textvariable=self.v["margine"], from_=0, to=600, increment=10,
                    width=6).grid(row=0, column=5, **pad)
        ttk.Label(t, text=_("Stile")).grid(row=1, column=0, sticky="w")
        self._combo(t, "stile", STILI,
                     width=28).grid(row=1, column=1, **pad)
        self.b_testo = tk.Button(t, text=_("Colore testo"), width=14,
                                 command=lambda: self.scegli_colore("colore_testo"))
        self.b_testo.grid(row=1, column=2, columnspan=2, **pad)
        self.b_evid = tk.Button(t, text=_("Colore evidenziato"), width=16,
                                command=lambda: self.scegli_colore("colore_evid"))
        self.b_evid.grid(row=1, column=4, columnspan=2, **pad)
        self.aggiorna_colori()

        # --- Avvio e log
        b = ttk.Frame(main)
        b.pack(fill="x", **pad)
        self.avvia_btn = ttk.Button(b, text=_("▶  Avvia"), command=self.avvia)
        self.avvia_btn.pack(side="left")
        ttk.Button(b, text=_("Apri cartella"), command=self.apri_cartella).pack(side="left", padx=6)
        ttk.Button(b, text=_("Anteprima testo…"), command=self.apri_anteprima).pack(side="left")
        self.anteprima = None

        lf = ttk.Frame(main)
        lf.pack(fill="both", expand=True, **pad)
        self.testo_log = tk.Text(lf, height=10, wrap="word", state="disabled",
                                 font=("Consolas", 9), background="#1e1e1e", foreground="#ddd")
        sb = ttk.Scrollbar(lf, command=self.testo_log.yview)
        self.testo_log.configure(yscrollcommand=sb.set)
        self.testo_log.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        root.protocol("WM_DELETE_WINDOW", self.chiudi)
        self.aggiorna()
        self.aggiorna_modalita()
        self.root.after(100, self.svuota_log)

    # ----- lingua e menu tradotti
    def _combo(self, padre, chiave, dizionario, width):
        """Combobox che mostra le voci tradotte e salva nella variabile la chiave italiana."""
        voci = list(dizionario)
        mostra = {_(v): v for v in voci}
        dv = tk.StringVar(value=_(self.v[chiave].get()))
        dv.trace_add("write", lambda *a: self.v[chiave].set(mostra.get(dv.get(), self.v[chiave].get())))
        return ttk.Combobox(padre, textvariable=dv, values=[_(v) for v in voci],
                            state="readonly", width=width)

    def cambia_lingua(self):
        codice = next((k for k, v in LINGUE.items() if v == self.v_lingua.get()), "it")
        if codice == LINGUA_UI:
            return
        if self.lavoro and self.lavoro.is_alive():
            self.v_lingua.set(LINGUE[LINGUA_UI])
            return
        self.v["lingua_ui"].set(codice)
        self.salva()
        self.riavvia = True
        self.root.destroy()

    # ----- riquadri attivi secondo la modalità
    @staticmethod
    def _figli(frame):
        out = []
        for w in frame.winfo_children():
            out.append(w)
            out.extend(App._figli(w))
        return out

    def _attiva(self, widgets, attivo):
        for w in widgets:
            try:
                if isinstance(w, ttk.Combobox):
                    libero = w is self.cb_font
                    w.configure(state=("normal" if libero else "readonly") if attivo else "disabled")
                elif isinstance(w, ttk.Widget):
                    w.state(["!disabled"] if attivo else ["disabled"])
                else:
                    w.configure(state="normal" if attivo else "disabled")
            except tk.TclError:
                pass

    def aggiorna_modalita(self):
        modo = MODI.get(self.v["modalita"].get(), "completo")
        self.desc.configure(text=_(DESCRIZIONI[modo]))
        separata = self.v["traccia_separata"].get()

        ric = modo in ("completo", "solo_sub", "sub_e_nudo", "su_video")
        slide = modo in ("completo", "sub_e_nudo", "video_da_sub", "video_nudo")
        qualita = slide or (modo == "su_video" and not separata)
        testo = modo in ("completo", "sub_e_nudo", "video_da_sub") or (modo == "su_video" and not separata)

        self._attiva(self._figli(self.f_ric), ric)
        self._attiva(self.w_formato + self.w_dissolv, slide)
        self._attiva(self.w_qualita, qualita)
        self._attiva(self._figli(self.f_esist), modo == "su_video")
        self._attiva(self._figli(self.f_txt), testo)

    # ----- utilità
    def log(self, s):
        self.q.put(str(s))

    def svuota_log(self):
        righe = []
        while not self.q.empty():
            righe.append(self.q.get())
        if righe:
            self.testo_log.configure(state="normal")
            self.testo_log.insert("end", "\n".join(righe) + "\n")
            self.testo_log.see("end")
            self.testo_log.configure(state="disabled")
        self.root.after(150, self.svuota_log)

    def leggi_cfg(self):
        cfg = {}
        for k, var in self.v.items():
            val = var.get()
            if isinstance(DEFAULT[k], bool):
                cfg[k] = bool(val)
            elif isinstance(DEFAULT[k], int):
                cfg[k] = int(float(val))
            elif isinstance(DEFAULT[k], float):
                cfg[k] = float(val)
            else:
                cfg[k] = val
        return cfg

    def salva(self):
        try:
            SETTINGS_FILE.write_text(json.dumps(self.leggi_cfg(), indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass

    # ----- azioni
    def sfoglia(self):
        d = filedialog.askdirectory(initialdir=self.v["cartella"].get() or str(APP_DIR))
        if d:
            self.v["cartella"].set(d)
            self.aggiorna()

    def aggiorna(self):
        self.lista.delete(0, "end")
        cartella = Path(self.v["cartella"].get())
        if not cartella.is_dir():
            self.info.configure(text=_("Cartella non trovata."))
            self.titoli = []
            return
        self.titoli = canzoni(cartella)
        for tit in self.titoli:
            self.lista.insert("end", f"{tit}     ({descrivi(cartella, tit)})")
        self.lista.select_set(0, "end")
        n_t = len(self.titoli)
        self.info.configure(text=(_("1 canzone trovata.") if n_t == 1 else _("{n} canzoni trovate.", n=n_t)) if n_t
                            else _("Nessuna canzone trovata: vedi 'Come nominare i file'."))

    def istruzioni(self):
        w = tk.Toplevel(self.root)
        w.title(_("Come nominare i file"))
        txt = tk.Text(w, width=74, height=36, wrap="word", font=("Consolas", 10), padx=12, pady=12)
        txt.insert("1.0", _("ISTRUZIONI"))
        txt.configure(state="disabled")
        txt.pack(fill="both", expand=True)
        ttk.Button(w, text=_("Chiudi"), command=w.destroy).pack(pady=6)

    def scegli_colore(self, chiave):
        c = colorchooser.askcolor(color=self.v[chiave].get(), parent=self.root)[1]
        if c:
            self.v[chiave].set(c.upper())
            self.aggiorna_colori()

    def aggiorna_colori(self):
        for btn, k in ((self.b_testo, "colore_testo"), (self.b_evid, "colore_evid")):
            c = self.v[k].get()
            r, g, b = (int(c[i:i + 2], 16) for i in (1, 3, 5))
            btn.configure(background=c, foreground="#000" if r * .3 + g * .59 + b * .11 > 140 else "#fff")

    def informazioni(self):
        w = tk.Toplevel(self.root)
        w.title(_("Informazioni su {nome}", nome=APP_NOME))
        w.resizable(False, False)
        f = ttk.Frame(w, padding=18)
        f.pack(fill="both", expand=True)
        if self.loghi.get(160):
            ttk.Label(f, image=self.loghi[160]).pack(pady=(0, 8))
        ttk.Label(f, text=APP_NOME, font=("Segoe UI", 20, "bold")).pack(anchor="w")
        ttk.Label(f, text=_("{esteso} · versione {versione}", esteso=APP_NOME_ESTESO, versione=APP_VERSIONE)).pack(anchor="w")
        ttk.Label(f, text=_("Ideato e realizzato dall'{autore}", autore=APP_AUTORE),
                  font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(10, 0))
        ttk.Label(f, wraplength=520, justify="left",
                  text=_("INFO_TESTO", anno=APP_ANNO, autore=APP_AUTORE)
                  ).pack(anchor="w", pady=(8, 0))
        ttk.Label(f, text=_("Realizzato con"), font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(12, 2))
        for nome, uso, lic in CREDITS:
            ttk.Label(f, text=f"•  {_(nome)} — {_(uso)} ({_(lic)})").pack(anchor="w")
        b = ttk.Frame(f)
        b.pack(fill="x", pady=(14, 0))
        import webbrowser
        if LINK_PROGETTO:
            ttk.Button(b, text=_("Pagina del progetto"),
                       command=lambda: webbrowser.open(LINK_PROGETTO)).pack(side="left")
        if LINK_DONAZIONI:
            ttk.Button(b, text=_("♥  Sostieni il progetto"),
                       command=lambda: webbrowser.open(LINK_DONAZIONI)).pack(side="left", padx=6)
        lic = APP_DIR / "LICENSE"
        if lic.is_file() and os.name == "nt":
            ttk.Button(b, text=_("Licenza"), command=lambda: os.startfile(lic)).pack(side="left")
        ttk.Button(b, text=_("Chiudi"), command=w.destroy).pack(side="right")

    def apri_anteprima(self):
        if self.anteprima and self.anteprima.win.winfo_exists():
            self.anteprima.win.lift()
            return
        self.anteprima = Anteprima(self)

    def apri_cartella(self):
        d = self.v["cartella"].get()
        if os.name == "nt" and Path(d).is_dir():
            os.startfile(d)

    def avvia(self):
        if self.lavoro and self.lavoro.is_alive():
            return
        scelti = [self.titoli[i] for i in self.lista.curselection()]
        if not scelti:
            messagebox.showwarning(APP_NOME, _("Seleziona almeno una canzone."))
            return
        try:
            cfg = self.leggi_cfg()
        except ValueError:
            messagebox.showerror(APP_NOME, _("Controlla i valori numerici."))
            return
        self.salva()
        self.avvia_btn.configure(state="disabled")
        cartella = Path(cfg["cartella"])
        self.lavoro = threading.Thread(target=self.esegui_lavoro, args=(cartella, scelti, cfg), daemon=True)
        self.lavoro.start()

    def esegui_lavoro(self, cartella, scelti, cfg):
        errori = []
        for nome in scelti:
            try:
                elabora(cartella, nome, cfg, self.log)
            except Exception as e:
                errori.append(nome)
                self.log(_("!! ERRORE su '{nome}': {errore}", nome=nome, errore=e))
        self.log("\n" + (_("Fatto.") if not errori else _("Finito con errori su: {nomi}", nomi=", ".join(errori))))
        self.root.after(0, lambda: self.fine(errori))

    def fine(self, errori):
        self.avvia_btn.configure(state="normal")
        self.aggiorna()
        if self.anteprima and self.anteprima.win.winfo_exists():
            self.anteprima.aggiorna_titoli()
        if errori:
            messagebox.showerror(APP_NOME, _("Alcune canzoni hanno dato errore: vedi il riquadro in basso."))
        else:
            messagebox.showinfo(APP_NOME, _("Elaborazione completata."))

    def chiudi(self):
        self.salva()
        self.root.destroy()


class Anteprima:
    """Finestra di anteprima: sfondo come nel video, testo con font, colori e margini scelti."""
    MAX_W, MAX_H = 640, 400
    SEGUITE = ("font", "font_size", "margine", "colore_testo", "colore_evid", "stile",
               "risoluzione", "modalita", "cartella")

    def __init__(self, app):
        self.app = app
        self.win = w = tk.Toplevel(app.root)
        w.title(_("Anteprima testo"))
        w.resizable(False, False)
        self.sfondi, self.idx, self.k = [], 0, 0
        self._job = self._anim = None
        self._cache, self._foto, self._esatta = {}, None, None
        try:
            from PIL import Image, ImageFilter, ImageTk
            self.PIL = (Image, ImageFilter, ImageTk)
        except ImportError:
            self.PIL = None

        top = ttk.Frame(w, padding=8)
        top.pack(fill="x")
        ttk.Label(top, text=_("Canzone")).pack(side="left")
        self.v_tit = tk.StringVar()
        self.cb = ttk.Combobox(top, textvariable=self.v_tit, state="readonly", width=38)
        self.cb.pack(side="left", padx=6)
        self.cb.bind("<<ComboboxSelected>>", lambda e: self.carica())
        ttk.Button(top, text="◀", width=3, command=lambda: self.sposta(-1)).pack(side="left", padx=(12, 0))
        self.lbl_img = ttk.Label(top, text="", width=20, anchor="center")
        self.lbl_img.pack(side="left")
        ttk.Button(top, text="▶", width=3, command=lambda: self.sposta(1)).pack(side="left")

        self.canvas = tk.Canvas(w, width=self.MAX_W, height=self.MAX_H, background="#202020",
                                highlightthickness=0)
        self.canvas.pack(padx=8, pady=4)

        r = ttk.Frame(w, padding=(8, 2))
        r.pack(fill="x")
        ttk.Label(r, text=_("Testo di prova")).pack(side="left")
        self.v_txt = tk.StringVar(value="Si alzò alle cinque in punto, il corpo ancora tiepido")
        ttk.Entry(r, textvariable=self.v_txt).pack(side="left", fill="x", expand=True, padx=6)

        r2 = ttk.Frame(w, padding=8)
        r2.pack(fill="x")
        ttk.Label(r2, text=_("Mostra")).pack(side="left")
        self.v_vista = tk.StringVar(value="evid")
        for testo, val in (("Colore base", "base"), ("Evidenziato", "evid"), ("Animazione", "anim")):
            ttk.Radiobutton(r2, text=_(testo), value=val, variable=self.v_vista,
                            command=self.cambia_vista).pack(side="left", padx=6)
        self.btn_esatta = ttk.Button(r2, text=_("Anteprima esatta (come nel video)"), command=self.esatta)
        self.btn_esatta.pack(side="right")
        self.nota = ttk.Label(w, foreground="#666", padding=(8, 0, 8, 8), justify="left", text=(
            _("Vista indicativa: si aggiorna mentre cambi le impostazioni nella finestra principale.\n"
              "\"Anteprima esatta\" crea un fotogramma vero con lo stesso motore del video.")))
        self.nota.pack(anchor="w")

        self._tracce = [(k, app.v[k].trace_add("write", self.programma)) for k in self.SEGUITE]
        self.v_txt.trace_add("write", self.programma)
        w.protocol("WM_DELETE_WINDOW", self.chiudi)
        self.aggiorna_titoli()

    # ----- dati
    def _modo(self):
        return MODI.get(self.app.v["modalita"].get(), "completo")

    def _cartella(self):
        return Path(self.app.v["cartella"].get())

    def aggiorna_titoli(self):
        titoli = list(self.app.titoli)
        self.cb.configure(values=titoli)
        sel = self.app.lista.curselection()
        attuale = self.v_tit.get()
        if attuale not in titoli:
            self.v_tit.set(titoli[sel[0]] if sel and sel[0] < len(titoli) else (titoli[0] if titoli else ""))
        self.carica()

    def carica(self):
        nome, cartella = self.v_tit.get(), self._cartella()
        self.sfondi, self.idx = [], 0
        self.video_dim = None
        if nome and cartella.is_dir():
            video = video_sorgente(cartella, nome)
            if self._modo() == "su_video" and video:
                try:
                    self.sfondi = fotogrammi_video(video)
                    self.video_dim = dimensioni_video(video)
                except Exception:
                    self.sfondi = []
            else:
                self.sfondi = immagini(cartella, nome)
            tf = testo_file(cartella, nome)
            if tf:
                righe = pulisci_testo(tf.read_text(encoding="utf-8", errors="ignore")).splitlines()
                if righe:
                    self.v_txt.set(righe[0])
        self.ridisegna()

    def sposta(self, d):
        if self.sfondi:
            self.idx = (self.idx + d) % len(self.sfondi)
            self.ridisegna()

    def dimensioni(self):
        if self._modo() == "su_video" and self.video_dim:
            return self.video_dim
        return RISOLUZIONI.get(self.app.v["risoluzione"].get(), (1920, 1080))

    # ----- sfondo come nel video (con Pillow), in cache
    def sfondo(self, pw, ph):
        img = self.sfondi[self.idx] if self.sfondi else None
        chiave = (str(img), pw, ph, self._modo() == "su_video")
        if chiave in self._cache:
            return self._cache[chiave]
        if self.PIL is None:
            return None
        Image, ImageFilter, _t = self.PIL
        if img is None:
            comp = Image.new("RGB", (pw, ph), (40, 40, 40))
        else:
            src = Image.open(img).convert("RGB")
            if self._modo() == "su_video":
                comp = src.resize((pw, ph), Image.LANCZOS)
            else:
                sw, sh = src.size
                f = max(pw / sw, ph / sh)
                bg = src.resize((max(1, round(sw * f)), max(1, round(sh * f))), Image.LANCZOS)
                l, t = (bg.width - pw) // 2, (bg.height - ph) // 2
                bg = bg.crop((l, t, l + pw, t + ph)).filter(ImageFilter.GaussianBlur(max(2, 14 * pw / 1920)))
                f = min(pw / sw, ph / sh)
                fg = src.resize((max(1, round(sw * f)), max(1, round(sh * f))), Image.LANCZOS)
                bg.paste(fg, ((pw - fg.width) // 2, (ph - fg.height) // 2))
                comp = bg
        if len(self._cache) > 30:
            self._cache.clear()
        self._cache[chiave] = comp
        return comp

    # ----- disegno
    def programma(self, *_):
        if self._job:
            self.win.after_cancel(self._job)
        self._job = self.win.after(120, self._ricarica_se_serve)

    def _ricarica_se_serve(self):
        self._job = None
        if not self.win.winfo_exists():
            return
        # cambiano cartella o modalità: ricarico l'elenco e gli sfondi
        stato = (self.app.v["cartella"].get(), self._modo())
        if getattr(self, "_stato", None) != stato:
            self._stato = stato
            self.aggiorna_titoli()
        else:
            self.ridisegna()

    def cambia_vista(self):
        if self._anim:
            self.win.after_cancel(self._anim)
            self._anim = None
        self.k = 0
        if self.v_vista.get() == "anim":
            self._passo()
        else:
            self.ridisegna()

    def _passo(self):
        n = max(1, len(self.v_txt.get().split()))
        self.k = (self.k + 1) % (n + 3)   # tre "tempi" di pausa a fine riga
        self.ridisegna()
        self._anim = self.win.after(400, self._passo)

    def _colori(self, n):
        cfg = self.app.v
        base, evid = cfg["colore_testo"].get(), cfg["colore_evid"].get()
        vista = self.v_vista.get()
        if vista == "base":
            return [base] * n
        k = n // 2 if vista == "evid" else self.k
        if k >= n:   # pausa dell'animazione: riga intera nel colore finale
            return [evid if STILI.get(cfg["stile"].get()) else base] * n
        if STILI.get(cfg["stile"].get()):   # riempimento progressivo
            return [evid if i <= k else base for i in range(n)]
        return [evid if i == k else base for i in range(n)]

    def ridisegna(self):
        if not self.win.winfo_exists():
            return
        W, H = self.dimensioni()
        s = min(self.MAX_W / W, self.MAX_H / H)
        pw, ph = max(1, round(W * s)), max(1, round(H * s))
        c = self.canvas
        c.delete("all")
        c.configure(width=pw, height=ph)

        comp = self.sfondo(pw, ph)
        if comp is not None:
            _i, _f, ImageTk = self.PIL
            self._foto = ImageTk.PhotoImage(comp)
            c.create_image(0, 0, anchor="nw", image=self._foto)
        elif self.PIL is None:
            c.create_text(pw / 2, ph / 2, fill="#ccc", text=_("Per vedere le immagini serve Pillow:\n"
                          "rilancia installa_e_avvia.bat"), justify="center")
        n_sf = len(self.sfondi)
        self.lbl_img.configure(text=_("fotogramma {i}/{n}" if self._modo() == "su_video" else "immagine {i}/{n}",
                                      i=self.idx + 1, n=n_sf) if n_sf else _("nessuna immagine"))

        # testo: dimensioni come nel video, ridotte alla scala dell'anteprima
        v = self.app.v
        try:
            fs = int(float(v["font_size"].get()))
            mg = int(float(v["margine"].get()))
        except ValueError:
            return
        scala_video = min(W, H) / 1080
        px = fs * scala_video * s
        font = tkfont.Font(family=v["font"].get(), size=-max(6, round(px / 1.15)))
        parole = self.v_txt.get().split()
        if not parole:
            return
        colori = self._colori(len(parole))

        larghezza_max = pw - 2 * 10 * s * (W / 1920) - 4
        spazio = font.measure(" ")
        righe, riga, lr = [], [], 0
        for i, w_ in enumerate(parole):
            lw = font.measure(w_)
            if riga and lr + spazio + lw > larghezza_max:
                righe.append(riga)
                riga, lr = [], 0
            lr += (spazio if riga else 0) + lw
            riga.append(i)
        righe.append(riga)

        alt = font.metrics("linespace")
        bordo = max(1, round(3 * s))
        ombra = max(1, round(1 * s))
        y = ph - mg * scala_video * s
        for riga in reversed(righe):
            larg = sum(font.measure(parole[i]) for i in riga) + spazio * (len(riga) - 1)
            x = (pw - larg) / 2
            for i in riga:
                w_ = parole[i]
                c.create_text(x + ombra, y + ombra, text=w_, font=font, fill="#000", anchor="sw")
                for dx in range(-bordo, bordo + 1):
                    for dy in range(-bordo, bordo + 1):
                        if dx * dx + dy * dy <= bordo * bordo + 1 and (dx or dy):
                            c.create_text(x + dx, y + dy, text=w_, font=font, fill="#000", anchor="sw")
                c.create_text(x, y, text=w_, font=font, fill=colori[i], anchor="sw")
                x += font.measure(w_) + spazio
            y -= alt

    # ----- anteprima esatta
    def esatta(self):
        try:
            cfg = self.app.leggi_cfg()
        except ValueError:
            messagebox.showerror(APP_NOME, _("Controlla i valori numerici."), parent=self.win)
            return
        W, H = self.dimensioni()
        sfondo = self.sfondi[self.idx] if self.sfondi else None
        testo = self.v_txt.get() or "Testo"
        vista = "base" if self.v_vista.get() == "base" else "evid"
        k = len(testo.split()) // 2
        su_video = self._modo() == "su_video"
        self.btn_esatta.configure(text=_("Sto creando il fotogramma…"))
        self.btn_esatta.state(["disabled"])

        def lavoro():
            try:
                png = anteprima_esatta(sfondo, testo, k, vista, cfg, W, H, su_video)
                self.win.after(0, lambda: self._mostra_esatta(png, W, H))
            except Exception as e:
                err = str(e)
                self.win.after(0, lambda: messagebox.showerror(APP_NOME, err, parent=self.win))
            finally:
                self.win.after(0, self._ripristina_btn)

        threading.Thread(target=lavoro, daemon=True).start()

    def _ripristina_btn(self):
        if self.win.winfo_exists():
            self.btn_esatta.configure(text=_("Anteprima esatta (come nel video)"))
            self.btn_esatta.state(["!disabled"])

    def _mostra_esatta(self, png, W, H):
        top = tk.Toplevel(self.win)
        top.title(_("Anteprima esatta — fotogramma {w}x{h}", w=W, h=H))
        maxw = int(self.win.winfo_screenwidth() * 0.85)
        maxh = int(self.win.winfo_screenheight() * 0.8)
        if self.PIL:
            Image, _f, ImageTk = self.PIL
            img = Image.open(png)
            f = min(1.0, maxw / img.width, maxh / img.height)
            if f < 1:
                img = img.resize((round(img.width * f), round(img.height * f)), Image.LANCZOS)
            self._esatta = ImageTk.PhotoImage(img)
        else:
            self._esatta = tk.PhotoImage(file=str(png))
        tk.Label(top, image=self._esatta).pack()
        ttk.Label(top, padding=6, text=(_("Ridotto per stare nello schermo.") if self.PIL and f < 1
                                        else _("Dimensione reale."))).pack()

    def chiudi(self):
        for k, t in self._tracce:
            try:
                self.app.v[k].trace_remove("write", t)
            except tk.TclError:
                pass
        if self._anim:
            self.win.after_cancel(self._anim)
        self.win.destroy()


def main():
    if tk is None:
        print("tkinter non disponibile")
        sys.exit(1)
    while True:   # si riapre da sola quando cambia la lingua
        root = tk.Tk()
        try:
            ttk.Style().theme_use("vista" if os.name == "nt" else "clam")
        except tk.TclError:
            pass
        app = App(root)
        root.mainloop()
        if not app.riavvia:
            break


if __name__ == "__main__":
    main()
