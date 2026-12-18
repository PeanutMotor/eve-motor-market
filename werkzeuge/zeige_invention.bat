@echo off
rem UTF-8 fuer Berichte (emm511): die .bat selbst bleibt rein ASCII.
chcp 65001 >nul
set "PYTHONIOENCODING=utf-8"
rem Listet alle Invention-Jobs aus ESI seit dem Einfrieren der Bauplaene:
rem Versuche, Erfolge und Charakter je T2-Blaupause (Fassung 1, 12.12.2026).
rem Schreibt berichte\invention_bericht.txt. Liest nur, aendert nichts.
cd /d "%~dp0.."
if exist ".venv\Scripts\python.exe" (
    call .venv\Scripts\activate.bat
)
if not exist "berichte" mkdir "berichte"
python werkzeuge\zeige_invention.py
pause
