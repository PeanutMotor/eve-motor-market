@echo off
rem UTF-8 fuer den Bericht (emm511). Die .bat selbst bleibt rein ASCII.
chcp 65001 >nul
set "PYTHONIOENCODING=utf-8"
rem Probelauf mit echten Daten (Fassung 1, 21.12.2026, emm1515).
rem Startet Eve MoMa unsichtbar auf einer KOPIE deiner Daten - ohne Netz,
rem ohne Tokens - geht alle Reiter und die juengsten Bauplaene durch und
rem schreibt jeden Absturz in den Bericht. Deine echten Daten bleiben
rem unberuehrt. Dauert einige Minuten.
rem Bericht: berichte\probe_echte_daten_bericht.txt
cd /d "%~dp0.."
if exist ".venv\Scripts\activate.bat" call ".venv\Scripts\activate.bat"
echo Probelauf mit echten Daten laeuft - das dauert einige Minuten ...
python werkzeuge\probe_echte_daten.py
echo.
echo Bericht: berichte\probe_echte_daten_bericht.txt
pause
