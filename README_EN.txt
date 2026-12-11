ELV BUILDER - EASY LYRIC VIDEO BUILDER - INSTRUCTIONS
=====================================================

Designed and made by Ing. Filippo Barco.
© 2026 Ing. Filippo Barco - free software, GNU GPL-3.0 license
(full text in the LICENSE file). Provided as is, without warranty.

Creates karaoke subtitles and lyric videos from a song (e.g. downloaded
from Suno). Works on Windows 10 and 11.
Interface language: Italian, English, German - menu 🌐 at the bottom of
the window (on first start it follows the Windows language).


FOLDER CONTENTS
---------------
  elv_builder.pyw             the program
  installa_e_avvia.bat        installation and first start
  README_EN.txt               this file (LEGGIMI.txt Italian, LIESMICH_DE.txt German)
  AVVERTENZE.md               disclaimer (please read)
  LICENSE                     GNU GPL-3.0 license text
  elv_logo.png                program logo
  elv_builder.ico             icon, for the desktop shortcut
  elv_builder_settings.json   (appears after first use) your settings


1. INSTALL PYTHON (once per PC)
-------------------------------
If Python is already installed, skip to step 2.

  1. Go to  https://www.python.org/downloads/
  2. Click the yellow "Download Python 3.x.x" button
  3. Open the downloaded file
  4. IMPORTANT: on the first screen, tick at the bottom
        [x] Add python.exe to PATH
     If you don't, the program will not find Python.
  5. Click "Install Now" and wait until it finishes
  6. If "Disable path length limit" appears at the end, click it

To check: open the Command Prompt (Windows key, type "cmd", Enter) and
type:  python --version
The version must appear, e.g. "Python 3.13.1".

If Python was already installed without PATH: run the installer again,
choose "Modify", then "Next", and tick "Add Python to environment variables".


2. FIRST INSTALLATION OF THE PROGRAM (once per PC)
--------------------------------------------------
  1. Extract the zip into any folder (don't run it from inside the zip:
     right click > "Extract All")
  2. Double-click  installa_e_avvia.bat
  3. If ffmpeg is missing, it is installed automatically: at the end
     close the window and run installa_e_avvia.bat again
  4. The libraries are installed (a few minutes), then the program opens

If Windows shows "Windows protected your PC": click "More info" and then
"Run anyway".

From then on, just double-click  elv_builder.pyw
(tip: right click on elv_builder.pyw > "Show more options" > "Create
shortcut", move the shortcut to the desktop, then right click >
Properties > "Change Icon" and choose elv_builder.ico)
(installa_e_avvia.bat is only needed the first time, or to update the
libraries).


3. WHAT IT CAN DO (menu "What do you want to do")
-------------------------------------------------
  Subtitles + video
      Aligns the lyrics to the audio, creates SRT and ASS and builds the
      video with images and karaoke.
      Needs: Title.mp3, Title-lyrics.txt, Title-cover.jpg

  Subtitles only (SRT and ASS)
      Recognition only, no video.
      Needs: Title.mp3 (or a video Title.mp4), Title-lyrics.txt

  Subtitles + video without text
      Creates SRT and ASS and, in the same pass, the video without text.
      Useful to get two versions, or to fix the subtitles before the
      final video (e.g. xxx instead of swear words) and then use
      "Video from existing subtitles".
      Needs: Title.mp3, Title-lyrics.txt, Title-cover.jpg

  Video from existing subtitles
      Builds the video from subtitles you already have (made earlier or
      edited by hand), without recognition: a few minutes.
      Needs: Title.mp3, Title-cover.jpg and one of
      Title-karaoke.ass, Title.ass, Title.srt (preferred in this order)

  Video without text (audio + images)
      Just crossfading images with the song underneath.
      Needs: Title.mp3, Title-cover.jpg

  Subtitles on an existing video
      Adds subtitles to a video you already have (vertical too, or shot
      with a phone). Uses existing subtitles if there are any, otherwise
      creates them from the audio.
      Needs: Title.mp4 (or Title-video.mp4) and, if there are no
      subtitles, Title-lyrics.txt
      Two options:
        - burned into the video (default): karaoke and colours included,
          visible everywhere, but the video is re-encoded
        - "Separate track": instant, switchable in the player, but plain
          text only, and many social networks ignore it

The program enables only the options needed by the chosen mode.


4. FILE NAMES
-------------
In the song folder, with the SAME title:

  Title.mp3             the audio (also .wav .m4a .flac .ogg)
  Title-lyrics.txt      the lyrics, one line per row
  Title-cover.jpg       the image (also .png .webp)
  Title-cover2.jpg …    more images, crossfading in this order
  Title.mp4             an existing video (also .mov .mkv .webm .avi)

The title must be identical in every file, capital letters, spaces and
brackets included. Suno downloads already use this scheme.
The suffixes -lyrics, -cover, -karaoke, -video stay as they are.

In the lyrics:
  - tags in square brackets ([Verse], [Chorus] ...) are ignored
  - remove lines that are not sung (title, notes, credits):
    if the lyrics don't match the singing, synchronisation gets worse

Files created:
  Title.srt                subtitles, one line per row
  Title-karaoke.ass        karaoke with the highlighted word
  Title-video.mp4          video with images (with or without text)
  Title-sottotitolato.mp4  existing video with subtitles

Fixing the subtitles (e.g. censoring words):
  - edit SRT or ASS AFTER recognition, not the -lyrics file:
    if the lyrics don't match the singing, synchronisation breaks
  - they open with Notepad; in the ASS file words are preceded by codes
    in curly brackets, e.g. {\k35}word or {\1c&H00D4FF&}word:
    change only the word, leave the codes
  - then "Video from existing subtitles" (it uses Title-karaoke.ass first)

Useful example: first make "Video without text", check the result, then
"Subtitles on an existing video" on the same title: the program takes
Title-video.mp4 and creates Title-sottotitolato.mp4.


5. USING THE PROGRAM
--------------------
  1. "Browse..." and choose the song folder
  2. The list shows the titles found and what each has (audio, video,
     lyrics, subtitles, images): select the ones to process
  3. Choose the mode in "What do you want to do"
  4. Adjust the active options:
       Model          small = fast, medium = recommended,
                      large-v3 = most accurate but slow
       Song language  language of the lyrics (it, en, de, es, fr …)
       Isolate vocals improves synchronisation (recommended)
       Format         1920x1080 for YouTube, 1080x1920 for Shorts/Reels
                      (existing videos keep their original format)
       Quality        Draft to try, Normal or High to publish
       Text           font, size, distance from bottom, colours,
                      karaoke style
  5. "Start" and follow the progress in the box at the bottom

Settings are saved for the next time.

TEXT PREVIEW
  "Text preview..." opens a window that shows the text on the background
  as in the video, and updates while you change font, size, colours,
  distance from bottom, style and format.
    - arrows < >: browse the song's images (in the "existing video" mode,
      a few frames of the video)
    - "Sample text": by default the first line of the -lyrics file,
      editable
    - Show: Base colour / Highlighted / Animation (the highlighted word
      moves along)
    - "Exact preview": renders a real frame with the same engine as the
      video. The normal view is very close but approximate: for the final
      choice, trust the exact one.


TIME AND SPACE
--------------
  - On the FIRST processing with recognition on each PC, the models are
    downloaded (about 1.5 GB with "medium"): you need a decent
    connection. Modes without recognition download nothing.
  - On a PC without an NVIDIA graphics card, recognising a 4-7 minute
    song takes roughly 10-25 minutes. Video rendering alone takes a few
    minutes.
  - The "_separazione" folder (isolated vocals) can be deleted after
    processing.


WARNINGS
--------
  - Processing again OVERWRITES the files created.
    If you edited the srt or ass by hand, save it under another name
    first, or use a mode that doesn't redo the recognition.
  - "Subtitles on an existing video" on a Title-video.mp4 that already
    has burned-in text produces a video with the text twice.
  - The program must stay open until the message
    "Processing completed".


COMMON PROBLEMS
---------------
  "python is not recognized..."
      Python is not installed or PATH is missing: see step 1.

  Double-click on elv_builder.pyw and nothing happens
      Run installa_e_avvia.bat: the libraries are probably missing.

  "No songs found"
      Check the file names (step 4).

  Error "... is missing"
      The message says exactly which file the chosen mode needs.

  Lyrics out of sync
      Check that the lyrics match the singing, keep "Isolate the vocals"
      on and try the large-v3 model.


LICENSE AND CREDITS
-------------------
ELV Builder - © 2026 Ing. Filippo Barco - GNU GPL-3.0.
Anyone who modifies or redistributes the program must keep the author's
credit and the same license.

Built with: Whisper (OpenAI, MIT), stable-ts (MIT), Demucs (Meta, MIT),
FFmpeg/libass (LGPL/GPL), Pillow (MIT-CMU), Python and Tcl/Tk.
The libraries are downloaded from the official sources and are not
included in the package.
