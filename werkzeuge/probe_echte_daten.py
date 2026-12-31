# -*- coding: utf-8 -*-
"""PROBELAUF MIT ECHTEN DATEN (Fassung 1, emm1515, 21.12.2026).

Warum es das gibt: am 21.12.2026 zerriss die neue Doctrine-Liste beim Start
(gemerkte Tabellen-Sortierung aus den Einstellungen des Nutzers). Beide
Suiten waren gruen - sie kennen seine Einstellungen nicht. Gefunden wurde es
nur, weil an einer KOPIE seiner Daten gemessen wurde. Dieses Werkzeug macht
genau das als festen Schritt vor einem Release.

Was es tut:
  1. kopiert settings.json, industry.db, market_prices_last.json und
     ledger.db (ueber die SQLite-Sicherung, nur lesend) aus
     %APPDATA%\\EVE Motor Market in einen frischen Temp-Ordner,
  2. startet Eve MoMa unsichtbar AUF DER KOPIE - ohne Netz, ohne Tokens
     (kein ESI-Abruf, kein Token wird gelesen oder erneuert),
  3. geht alle Reiter und Industry-Seiten durch und oeffnet die juengsten
     gespeicherten Bauplaene samt ihren Reitern,
  4. schreibt jeden Absturz (Traceback), jeden Eintrag in fehler.log und
     jedes Meldungsfenster nach berichte\\probe_echte_daten_bericht.txt.

Die echten Daten werden NICHT veraendert. Netz-/Token-Fehler sind hier
gewollt und zaehlen nicht als Befund.

Aufruf:  python werkzeuge\\probe_echte_daten.py [--plaene N] [--behalten]
"""
import io
import os
import shutil
import sqlite3
import sys
import tempfile
import time
import traceback

FASSUNG = 1
WURZEL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BERICHT = os.path.join(WURZEL, "berichte", "probe_echte_daten_bericht.txt")
# Was im Protokoll steht, aber kein Befund ist (die Probe laeuft ohne Netz).
HARMLOS = ("ohne Netz (Probe)", "No token for character", "ConnectionError",
           "ESI not answering", "market prices: request failed",
           "Max retries exceeded", "NameResolutionError")


def _arg(name, vorgabe):
    if name in sys.argv:
        try:
            return int(sys.argv[sys.argv.index(name) + 1])
        except (IndexError, ValueError):
            pass
    return vorgabe


def daten_kopieren(ziel):
    """Kopie der Nutzerdaten nach `ziel`\\EVE Motor Market. -> Liste der Dateien."""
    quelle = os.path.join(os.environ.get("APPDATA", ""), "EVE Motor Market")
    app = os.path.join(ziel, "EVE Motor Market")
    os.makedirs(app, exist_ok=True)
    da = []
    for name in ("settings.json", "industry.db", "market_prices_last.json"):
        p = os.path.join(quelle, name)
        if os.path.exists(p):
            shutil.copy2(p, os.path.join(app, name))
            da.append(name)
    led = os.path.join(quelle, "ledger.db")
    if os.path.exists(led):
        a = sqlite3.connect("file:" + led.replace("\\", "/") + "?mode=ro", uri=True)
        b = sqlite3.connect(os.path.join(app, "ledger.db"))
        try:
            a.backup(b, pages=20000)
        finally:
            b.close()
            a.close()
        da.append("ledger.db")
    return da


def main():
    n_plaene = _arg("--plaene", 3)
    # EIN fester Ordner: beim Start wird die Kopie des VORIGEN Laufs
    # geloescht (am Ende haelt Windows die Datenbanken oft noch offen) - so
    # liegt nie mehr als eine Kopie (~650 MB) herum.
    temp = os.path.join(tempfile.gettempdir(), "moma_probe")
    shutil.rmtree(temp, ignore_errors=True)
    os.makedirs(temp, exist_ok=True)
    zeilen = ["PROBELAUF MIT ECHTEN DATEN - Fassung %d" % FASSUNG,
              time.strftime("%d.%m.%Y %H:%M:%S"), ""]
    befunde = []
    echtes_stderr = sys.stderr
    puffer = io.StringIO()
    try:
        da = daten_kopieren(temp)
        zeilen.append("Kopiert: " + (", ".join(da) or "NICHTS (kein Datenordner gefunden)"))
        if "settings.json" not in da:
            befunde.append("Keine settings.json gefunden - nichts zu pruefen.")
            raise SystemExit
        # --- ab hier laeuft alles auf der Kopie ---
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        os.environ["QT_QPA_FONTDIR"] = "C:/Windows/Fonts"
        for k in ("HOME", "APPDATA", "USERPROFILE", "LOCALAPPDATA"):
            os.environ[k] = temp
        os.chdir(WURZEL)
        sys.path.insert(0, WURZEL)
        # fehler.log schreibt das Programm neben argv[0] - in den Temp-Ordner.
        sys.argv[0] = os.path.join(temp, "probe.py")
        sys.stderr = puffer
        from PySide6.QtWidgets import QApplication, QMessageBox, QTabWidget
        app = QApplication.instance() or QApplication([])
        import requests.adapters as _ra
        import requests as _rq

        def _kein_netz(self, request, *a, **k):
            raise _rq.exceptions.ConnectionError("ohne Netz (Probe)")
        _ra.HTTPAdapter.send = _kein_netz
        import eve_trader
        from eve_trader import tokens
        tokens.get_token = lambda cid: None
        tokens.set_token = lambda *a, **k: None
        tokens.delete_token = lambda *a, **k: None
        zeilen.append("Programm-Version: " + str(getattr(eve_trader, "__version__", "?")))
        meldungen = []
        for _n in ("information", "warning", "critical"):
            setattr(QMessageBox, _n, staticmethod(
                lambda *a, **k: (meldungen.append(str(a[2])[:300] if len(a) > 2 else "?"),
                                 QMessageBox.Ok)[1]))
        QMessageBox.question = staticmethod(
            lambda *a, **k: (meldungen.append("FRAGE: " + (str(a[2])[:300] if len(a) > 2 else "?")),
                             QMessageBox.No)[1])
        from eve_trader.ui.main_window import MainWindow
        MainWindow._erste_einrichtung_pruefen = lambda self, *a, **k: None

        def pumpen(sek):
            ende = time.time() + sek
            while time.time() < ende:
                app.processEvents()
                time.sleep(0.02)

        def schritt(name, fn):
            vor = puffer.tell()
            t0 = time.time()
            try:
                fn()
            except Exception:
                befunde.append("%s: Absturz\n%s" % (name, traceback.format_exc()))
            pumpen(0.6)
            neu = puffer.getvalue()[vor:]
            if "Traceback (most recent call last)" in neu:
                befunde.append("%s: Fehler im Hintergrund\n%s" % (name, neu.strip()[-3000:]))
            zeilen.append("  %-52s %5.1f s" % (name, time.time() - t0))

        win = {}
        schritt("Hauptfenster aufbauen", lambda: win.setdefault("w", MainWindow()))
        w = win.get("w")
        if w is None:
            raise SystemExit
        w.resize(1700, 1000)
        w.show()
        schritt("Start: Ereignisschleife 8 s", lambda: pumpen(8))
        tabs = getattr(w, "tabs", None)
        for i in range(tabs.count() if tabs is not None else 0):
            # Die Reiterleiste ist eine eigene Klasse (TabNav): `title`, nicht
            # `tabText` - beides versuchen, damit die Probe nicht daran haengt.
            _tt = getattr(tabs, "title", None) or getattr(tabs, "tabText", None)
            schritt("Reiter %d: %s" % (i, _tt(i) if _tt else "?"),
                    lambda i=i: tabs.setCurrentIndex(i))
        bs = getattr(w, "b_stack", None)
        for i in range(bs.count() if bs is not None else 0):
            schritt("Industry-Seite %d" % i, lambda i=i: w._bau_nav(i))
        plaene = [p for p in (w.settings.get("bau_saved_plans") or [])
                  if not p.get("done_manual")]
        plaene = sorted(plaene, key=lambda p: -int(p.get("id") or 0))[:n_plaene]
        zeilen.append("Bauplaene geprueft: %d" % len(plaene))
        for p in plaene:
            titel = str(p.get("label") or p.get("item_name") or p.get("id"))[:40]

            def oeffnen(p=p):
                w._bd_dialog = None
                w._open_saved_plan(p["id"])
                ende = time.time() + 600
                while time.time() < ende and getattr(w, "_bd_dialog", None) is None:
                    app.processEvents()
                    time.sleep(0.05)
                if getattr(w, "_bd_dialog", None) is None:
                    raise RuntimeError("Bauplan-Fenster kam nach 10 Minuten nicht")
            schritt("Bauplan oeffnen: " + titel, oeffnen)
            dlg = getattr(w, "_bd_dialog", None)
            if dlg is None:
                continue
            for tw in dlg.findChildren(QTabWidget):
                for i in range(tw.count()):
                    schritt("  Reiter: %s" % tw.tabText(i), lambda tw=tw, i=i: tw.setCurrentIndex(i))
            schritt("Bauplan schliessen: " + titel, lambda dlg=dlg: dlg.close())
        schritt("Hauptfenster schliessen", lambda: w.close())
        # --- Auswertung ---
        flog = os.path.join(temp, "fehler.log")
        if os.path.exists(flog):
            bloecke = open(flog, encoding="utf-8", errors="replace").read().split("=" * 70)
            # UI-WACHE: "UI thread blocked for n s" ist eine Zeitmessung, kein
            # Absturz - gezaehlt und mit dem laengsten Wert genannt, aber
            # kein Befund (die Probe laeuft ohne Netz und rechnet alles im
            # Hauptfaden an).
            wache = [b for b in bloecke if "[UI-Wache]" in b]
            import re as _re
            laengste = max([float(x) for b in wache for x in
                            _re.findall(r"blocked for ~?([0-9.]+) s", b)] or [0.0])
            echte = [b.strip() for b in bloecke
                     if b.strip() and "[UI-Wache]" not in b
                     and not any(h in b for h in HARMLOS)]
            zeilen.append("fehler.log: %d Eintraege, davon %d ohne Netz-Bezug"
                          % (len([b for b in bloecke if b.strip()]), len(echte)))
            zeilen.append("UI-Wache: %d Meldungen, laengste Blockade %.1f s (kein Befund)"
                          % (len(wache), laengste))
            for b in echte[:20]:
                befunde.append("fehler.log:\n" + b[-2500:])
        if meldungen:
            zeilen.append("Meldungsfenster: %d" % len(meldungen))
            for m in meldungen[:15]:
                zeilen.append("   - " + m.replace("\n", " / "))
    except SystemExit:
        pass
    except Exception:
        befunde.append("Probe selbst abgestuerzt\n" + traceback.format_exc())
    finally:
        sys.stderr = echtes_stderr
        zeilen.append("")
        if befunde:
            zeilen.append("PROBE: %d BEFUND(E)" % len(befunde))
            for i, b in enumerate(befunde, 1):
                zeilen += ["", "-" * 70, "Befund %d" % i, b]
        else:
            zeilen.append("PROBE SAUBER - kein Absturz, kein Fehler ohne Netz-Bezug.")
        os.makedirs(os.path.dirname(BERICHT), exist_ok=True)
        with open(BERICHT, "w", encoding="utf-8") as fh:
            fh.write("\n".join(zeilen) + "\n")
        print(next((z for z in zeilen if z.startswith("PROBE")), "PROBE: ?"))
        print("Bericht:", BERICHT)
        if "--behalten" not in sys.argv:
            shutil.rmtree(temp, ignore_errors=True)
        else:
            print("Kopie bleibt:", temp)
    # hart beenden: Hintergrund-Faeden des Programms halten den Prozess sonst offen
    os._exit(1 if befunde else 0)


if __name__ == "__main__":
    main()
