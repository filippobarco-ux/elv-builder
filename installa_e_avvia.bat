@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo === ELV Builder - installazione / installation / Installation ===
echo.
where python >nul 2>nul
if errorlevel 1 (
    echo [IT] Python non trovato. Installalo da https://www.python.org/downloads/
    echo      spuntando "Add python.exe to PATH". Istruzioni in LEGGIMI.txt
    echo [EN] Python not found. Install it from https://www.python.org/downloads/
    echo      ticking "Add python.exe to PATH". Instructions in README_EN.txt
    echo [DE] Python nicht gefunden. Installiere es von https://www.python.org/downloads/
    echo      mit Haekchen bei "Add python.exe to PATH". Anleitung in LIESMICH_DE.txt
    pause
    exit /b 1
)

where ffmpeg >nul 2>nul
if errorlevel 1 (
    echo ffmpeg: installazione / installing / wird installiert ...
    winget install -e --id Gyan.FFmpeg --accept-source-agreements --accept-package-agreements
    echo.
    echo [IT] ffmpeg installato. CHIUDI questa finestra e rilancia installa_e_avvia.bat
    echo [EN] ffmpeg installed. CLOSE this window and run installa_e_avvia.bat again
    echo [DE] ffmpeg installiert. Dieses Fenster SCHLIESSEN und installa_e_avvia.bat erneut starten
    pause
    exit /b 0
)

echo Librerie / Libraries / Bibliotheken (prima volta: qualche minuto / first time: a few minutes / beim ersten Mal: einige Minuten)
python -m pip install --upgrade stable-ts demucs pillow
if errorlevel 1 (
    echo [IT] Installazione librerie non riuscita: controlla i messaggi sopra.
    echo [EN] Library installation failed: check the messages above.
    echo [DE] Installation der Bibliotheken fehlgeschlagen: siehe Meldungen oben.
    pause
    exit /b 1
)

start "" pythonw "%~dp0elv_builder.pyw"
echo.
echo [IT] Fatto. Dalle prossime volte apri direttamente elv_builder.pyw
echo [EN] Done. From now on just open elv_builder.pyw
echo [DE] Fertig. Ab jetzt einfach elv_builder.pyw oeffnen
timeout /t 6 >nul
