@echo off
rem UTF-8 fuer Berichte (emm511): Windows-Werkzeuge schreiben sonst in
rem der Konsolen-Codepage, dann laesst sich der Bericht nicht lesen.
rem Die .bat selbst MUSS dafuer rein ASCII bleiben.
chcp 65001 >nul
set "PYTHONIOENCODING=utf-8"
rem Sucht ein Item UEBERALL - auch in Schiffen, Lieferungen, Asset Safety,
rem Vertraegen und im Corp-Hangar (Fassung 2). Dazu die Jobs, die es gebaut
rem oder verbraucht haben, mit Ausgabe-Ort.
rem Schreibt berichte\suche_item_bericht.txt. Liest nur, aendert nichts.
rem NAMEN als Argument, mehrere mit Komma:  suche_item.bat Heat Sink I, Heat Sink II Blueprint
rem Ohne Argument gilt die Vorgabe im Werkzeug.
if not "%~1"=="" set "ITEM_SUCHE=%*"
cd /d "%~dp0.."
if exist ".venv\Scripts\python.exe" (
    call .venv\Scripts\activate.bat
)
if not exist "berichte" mkdir "berichte"
python werkzeuge\suche_item.py
pause
