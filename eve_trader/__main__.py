"""Entry point: python -m eve_trader  (or the built .exe)."""
import datetime as dt
import os
import sys
import traceback

from PySide6.QtCore import QLocale, QObject, QEvent, Qt
from PySide6.QtWidgets import QApplication, QMessageBox, QDialog, QPushButton

from .ui.main_window import MainWindow
from .ui import start_bild, theme
from . import config


class _HandCursor(QObject):
    """Gibt JEDEM Button beim Überfahren einen Zeigefinger-Cursor – app-weit,
    auch für dynamisch erzeugte Buttons (Zellen-Buttons, Dialoge). So muss das
    nicht an jedem Button einzeln gesetzt werden."""
    def eventFilter(self, obj, event):
        try:
            if event.type() == QEvent.Enter and isinstance(obj, QPushButton):
                if obj.isEnabled() and obj.cursor().shape() != Qt.PointingHandCursor:
                    obj.setCursor(Qt.PointingHandCursor)
        except Exception:
            pass
        return False


class _DialogClamp(QObject):
    """Keeps every dialog fully inside the visible screen. Fixes dialogs that
    would otherwise open partly/entirely off-screen on some setups (they look
    like they 'disappeared')."""
    def eventFilter(self, obj, event):
        try:
            if (event.type() in (QEvent.Polish, QEvent.WinIdChange)
                    and isinstance(obj, QDialog)):
                from .ui import rahmen                      # emm1719
                # (emm1768) NOCH IM BAU: QInputDialog und QFileDialog melden
                # sich schon, waehrend Qt sie baut - mit einer Python-Huelle,
                # die gleich wegfaellt, und der Rahmen haengt an ihr. Dann
                # erst, wenn das Fenster entsteht (noch vor dem Zeigen).
                if (event.type() == QEvent.WinIdChange
                        or rahmen.von_python(obj)):
                    rahmen.anlegen(obj)
            if event.type() == QEvent.Show and isinstance(obj, QDialog):
                from .ui.sci_knopf import dialog_haut
                dialog_haut(obj)                            # emm1703
                self._clamp(obj)
        except Exception:
            pass
        return False

    @staticmethod
    def _clamp(dlg):
        from PySide6.QtGui import QGuiApplication
        scr = dlg.screen() or QGuiApplication.primaryScreen()
        if not scr:
            return
        avail = scr.availableGeometry()
        g = dlg.frameGeometry()
        x, y, moved = g.left(), g.top(), False
        if g.width() <= avail.width() and g.right() > avail.right():
            x = avail.right() - g.width(); moved = True
        if g.height() <= avail.height() and g.bottom() > avail.bottom():
            y = avail.bottom() - g.height(); moved = True
        if x < avail.left():
            x = avail.left(); moved = True
        if y < avail.top():
            y = avail.top(); moved = True
        if moved:
            dlg.move(x, y)


class _ProgrammWache(_DialogClamp):
    """Beide Waechter in EINEM Filter (emm1825). Qt fragt einen Filter am
    Programm bei JEDEM Ereignis jedes Elements; GEMESSEN 28.12.2026: zwei
    davon kosteten beim Fensterbau rund 40 % der Zeit."""
    _HAND = _HandCursor()

    def eventFilter(self, obj, event):
        art = event.type()
        if art == QEvent.Enter:
            return self._HAND.eventFilter(obj, event)
        if art in _DIALOG_ARTEN:
            return super().eventFilter(obj, event)
        return False


_DIALOG_ARTEN = frozenset((QEvent.Polish, QEvent.WinIdChange, QEvent.Show))


def _crash_log_path():
    try:
        d = config.app_data_dir()
    except Exception:
        d = os.path.expanduser("~")
    return os.path.join(d, "motor_market_crash.log")


ABSTURZ_MAX = 200_000
_absturz_datei = None


def absturz_aufzeichnen(ordner=None):
    """Bricht Qt das Programm hart ab, schreibt Python noch hin, in welcher
    Zeile von Eve MoMa das war (emm1845). Der Absturz vom 29.12.2026 liess
    nur ein Speicherabbild zurueck - darin steht Qt, aber nicht unsere Zeile.

    NUR DER EIGENE FADEN (`all_threads=False`): Windows ruft auch bei
    harmlosen, abgefangenen Meldungen an, und die anderen Faeden zu lesen,
    waehrend sie laufen, waere selbst ein Absturz. Wird die Datei zu gross,
    beginnt sie beim Start von vorn."""
    global _absturz_datei
    try:
        import faulthandler
        from . import __version__
        pfad = os.path.join(ordner or config.app_data_dir(),
                            "motor_market_hard_crash.log")
        neu = (not os.path.exists(pfad)
               or os.path.getsize(pfad) > ABSTURZ_MAX)
        datei = open(pfad, "w" if neu else "a", encoding="utf-8")
        datei.write(f"===== start {dt.datetime.now():%Y-%m-%d %H:%M:%S} "
                    f"{__version__} pid {os.getpid()}\n")
        datei.flush()
        faulthandler.enable(datei, all_threads=False)
        _absturz_datei = datei               # muss offen bleiben
        return pfad
    except Exception:
        return None                          # der Start geht immer vor


def _install_excepthook(app):
    """Log any unhandled exception to a file and show it, instead of silently
    closing the window."""
    def hook(exc_type, exc, tb):
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        path = _crash_log_path()
        try:
            with open(path, "a", encoding="utf-8") as f:
                f.write(f"\n===== {dt.datetime.now():%Y-%m-%d %H:%M:%S} =====\n")
                f.write(text)
        except Exception:
            pass
        try:
            # UEBERSETZT (Sitzung 16, Nutzer: "jedes noch so einzelne deutsche
            # Wort, das sichtbar ist"). Der Import steht HIER und nicht am
            # Dateikopf: der Hook laeuft auch dann, wenn beim Start selbst
            # etwas schiefging - dann soll ein kaputtes sprache-Modul den
            # Fehlerdialog nicht gleich mit reissen. Faellt der Import, bleibt
            # der englische Text.
            try:
                from .sprache import t as _t
            except Exception:
                def _t(x):
                    return x
            box = QMessageBox()
            box.setIcon(QMessageBox.Critical)
            box.setWindowTitle(_t("Error"))
            box.setText(_t("An error occurred \u2013 the app keeps running.\n\n"
                           "Details were saved to:").rstrip() + f"\n{path}")
            box.setDetailedText(text)
            box.exec()
        except Exception:
            pass
    sys.excepthook = hook


TAKT_RUHE_S = 0.001
TAKT_ARBEIT_S = 0.0009               # unter 1 ms = Windows wartet gar nicht


def _fenster_arbeitet():
    sys.setswitchinterval(TAKT_ARBEIT_S)


def _fenster_ruht():
    sys.setswitchinterval(TAKT_RUHE_S)


def fenster_vorrang():
    """Das Fenster kommt schneller wieder dran, waehrend im Hintergrund
    gerechnet wird (emm1718). Python wechselt nach 5 ms den Faden, Windows
    rundet diese Wartezeit aber auf seinen groben Takt auf - GEMESSEN 16 ms
    je Wechsel. Mit feinem Takt und 1 ms: 4-mal so viele Bilder in der
    Bewegung neben einem rechnenden Faden, das Rechnen selbst verliert dabei
    hoechstens ein Zehntel.

    WAEHREND DAS FENSTER ARBEITET, KOMMT ES SOFORT DRAN (emm1780). Nutzer
    28.12.2026: "Ja, Haenger zuerst" (32 Haenger ab 3 s in drei Tagen, auch
    ohne Last von aussen). GEMESSEN: jeder Qt- oder Datenbank-Aufruf gibt den
    Python-Schluessel ab, und neben drei Rechnungen im Hintergrund kam das
    Fenster erst nach 9 ms wieder dran, neben acht nach 59 ms - je Aufruf,
    und ein Seitenaufbau hat Tausende. Windows kennt fuer diese Wartezeit nur
    ganze Millisekunden: unter 1 ms heisst "gar nicht warten" (0,06 und
    0,5 ms). DAUERND geht das nicht - dann drehen auch die wartenden
    Hintergrund-Faeden leer (5 Kerne statt 1, halbes Tempo). Darum nur
    zwischen "Qt wacht auf" und "Qt legt sich schlafen". BEIM FENSTERBAU
    (emm1825) gilt der schnelle Takt auch: neben ihm malt das Startbild."""
    _fenster_arbeitet()
    try:
        from PySide6.QtCore import QAbstractEventDispatcher
        _schleife = QAbstractEventDispatcher.instance()
        if _schleife is not None:
            _schleife.awake.connect(_fenster_arbeitet)
            _schleife.aboutToBlock.connect(_fenster_ruht)
    except Exception:
        pass                         # dann eben wie frueher
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.winmm.timeBeginPeriod(1)
        except Exception:
            pass


def beenden(rc):
    """Nach dem letzten Fenster (emm1734): der Prozess endet sofort und ohne
    Qts Aufraeumen. Laeuft noch ein Job, der nicht anhalten kann (ein Abruf
    bei EVE), wuerde es den laufenden Faden zerstoeren und abstuerzen. Seit
    emm1896 auch ohne laufenden Job: beim Aufraeumen der vielen tausend
    Fensterteile stuerzte Eve MoMa am 30.12.2026 um 18:39 ab, und niemand
    braucht es - gespeichert ist zu diesem Zeitpunkt alles (`closeEvent`)."""
    from . import config, ladezeit, workers
    start_bild.schliessen()                                  # emm1825
    workers.alle_beenden()
    try:
        config.flush_settings()      # ein Job kann eben noch gespeichert haben
    except Exception:
        pass
    if ladezeit.AN:
        ladezeit._beim_beenden()
    for strom in (sys.stdout, sys.stderr):
        try:
            strom.flush()
        except Exception:
            pass                     # die EXE hat keine Konsole
    _sofort_ende(rc)


def _sofort_ende(rc):
    """Der Prozess ist weg, ohne dass noch etwas aufraeumt (emm1824).

    `os._exit` genuegt unter Windows NICHT: `ExitProcess` ruft noch die
    Aufraeumer der DLLs, und der von Shiboken zerstoert dabei alle Fenster,
    waehrend Python schon steht. GEMESSEN im Speicherabbild vom 28.12.2026
    21:33 (Schliessen mit laufendem EVE-Abruf): Zugriffsverletzung in
    pyside6.abi3.dll, darunter `_execute_onexit_table`, nur noch ein Faden."""
    if sys.platform == "win32":
        try:
            import ctypes
            _k = ctypes.windll.kernel32
            _k.GetCurrentProcess.restype = ctypes.c_void_p
            _k.TerminateProcess(ctypes.c_void_p(_k.GetCurrentProcess()),
                                int(rc) & 0xFFFFFFFF)
        except Exception:
            pass
    os._exit(rc)


def main():
    # Consistent High-DPI behaviour BEFORE the QApplication exists. Without this,
    # Qt can suddenly re-round the scale factor on DPI events (e.g. when a window
    # is moved or a screen changes), which shows up as "everything suddenly tiny"
    # or huge. PassThrough keeps the OS scale factor as-is (crisp at 100 %).
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QGuiApplication
    try:
        QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
            Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    except Exception:
        pass
    # OBERFLAECHEN-SKALIERUNG (emm835). Discord-Meldung eines Nutzers mit
    # 4K-Monitor: die Schrift ist ihm zu klein. GEMESSEN: im Code stecken
    # 1267 feste Masse (281 Schriftgroessen, 239 Abstaende, 237 Raender,
    # 138 Mindestbreiten ...). Die einzeln umzustellen waere Wochenarbeit
    # mit hohem Risiko - Qt kann es in einer Zeile: QT_SCALE_FACTOR
    # vergroessert Schrift, Tabellen, Spaltenbreiten und Zeilenhoehen
    # gemeinsam (nachgemessen an einem echten Fenster: 380x230 bei 100 %,
    # 570x345 bei 150 %, auch krumme Faktoren rendern sauber).
    # MUSS VOR DER QApplication STEHEN - danach liest Qt die Variable nicht
    # mehr. Deshalb aendert die Einstellung erst nach einem Neustart etwas,
    # und genau das sagt die Oberflaeche dort auch.
    # DER FAKTOR KOMMT ZUR SYSTEM-SKALIERUNG HINZU, er ersetzt sie nicht:
    # wer in Windows schon 150 % hat und hier 150 % waehlt, landet bei
    # 225 %. Steht so im Tooltip.
    # Eine von Hand gesetzte Umgebungsvariable gewinnt (Sonderfall/Diagnose).
    if not os.environ.get("QT_SCALE_FACTOR"):
        try:
            from . import config as _cfg_skal
            _skal = float((_cfg_skal.load_settings() or {}).get("ui_scale", 1.0))
            if 1.0 < _skal <= 3.0:
                os.environ["QT_SCALE_FACTOR"] = f"{_skal:g}"
        except Exception:
            pass          # eine kaputte Einstellung darf den Start nie kosten
    app = QApplication(sys.argv)
    _install_excepthook(app)
    absturz_aufzeichnen()                                    # emm1845
    try:                                                     # emm1854
        from . import esi_merker
        esi_merker.einschalten(os.path.join(config.app_data_dir(),
                                            esi_merker.DATEI))
    except Exception:
        pass          # ohne Merker fragt Eve MoMa EVE wie bisher
    fenster_vorrang()
    # SPRACHE VOR DEM FENSTERBAU SETZEN (Sitzung 12). Die Beschriftungen
    # entstehen beim Erzeugen der Widgets - wer die Sprache erst danach
    # setzt, sieht sie erst beim naechsten Start. Standard ist ENGLISCH:
    # das Spiel ist es, die Item-Namen sind es, und ein fremder Nutzer
    # kann mit einer deutschen Oberflaeche nichts anfangen.
    try:
        from . import config as _cfg_sprache, sprache as _sprache
        _sprache.sprache_setzen(
            (_cfg_sprache.load_settings() or {}).get("sprache", "en"))
    except Exception:
        pass          # ohne Einstellung bleibt es bei Englisch
    # Swiss German uses the apostrophe as thousands separator (12'234), which
    # reads much clearer than a dot. Applies to all spin boxes / number inputs.
    swiss = QLocale(QLocale.German, QLocale.Switzerland)
    QLocale.setDefault(swiss)
    # Eigene Schriften aus assets/fonts registrieren (falls vorhanden) -
    # MUSS vor setStyleSheet laufen, weil der Loader die Schrift-Kette im
    # QSS anpasst. Ohne eigene Dateien bleibt es bei Bahnschrift.
    try:
        theme.load_custom_fonts()
    except Exception:
        pass          # eine kaputte Schriftdatei darf den Start nicht killen
    # ORT 3: anwendungsweites Symbol - greift auch fuer Fenster, die VOR
    # dem Hauptfenster erscheinen (Einrichtungs-Assistent, Fehlerdialoge).
    try:
        from eve_trader.ui import icons as _ic
        app.setWindowIcon(_ic.logo_icon())
    except Exception:
        pass
    # ORT 4: TASKLEISTE (Nutzer 18.09.2026: "ich glaube das Logo erscheint
    # nicht in der Taskleiste"). Windows gruppiert Fenster nach der
    # AppUserModelID des PROZESSES - bei `python main.py` ist das python.exe,
    # und die Taskleiste zeigt dann das Python-Symbol, egal was Qt am
    # Fenster setzt. Eine eigene ID vor dem ersten Fenster loest das; fuer
    # die EXE ist sie zusaetzlich die Klammer fuer angeheftete Verknuepfungen.
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "PeanutMotor.EVEMotorMarket")
        except Exception:
            pass
        # KEIN "KEINE RUECKMELDUNG" (emm1197, Nutzer 02.12.2026, Bild: das
        # Ladefenster von "Auto build plan" stand als "(Keine Rueckmeldung)"
        # da, darueber "Python reagiert nicht - Programm schliessen"). Nach
        # 5 s ohne Nachrichtenverarbeitung ersetzt Windows ein Fenster durch
        # ein eingetruebtes Abbild - damit verschwand auch die Schritt-Zeile,
        # die das Ladefenster gerade erst malt. Der Aufruf schaltet dieses
        # Abbild fuer den ganzen Prozess ab. PREIS: auch ein ECHTER Haenger
        # zeigt dann keinen Titel-Zusatz mehr; er steht weiter in fehler.log
        # (UI-Wache "still blocked after ...").
        try:
            ctypes.windll.user32.DisableProcessWindowsGhosting()
        except Exception:
            pass
    app.setStyleSheet(theme.QSS)
    # ALLE TOOLTIPS GLEICH (Sitzung 20) - vor dem Hauptfenster, damit jeder
    # setToolTip im Aufbau schon durch die eine Stelle laeuft.
    from eve_trader.ui import tooltips as _tt
    _tt.aktivieren()
    from . import ladezeit as _lz
    _lz.ui_zwischenzeit("Qt, language, fonts, style ready")
    start_bild.dialog_wache(app)                             # emm1825
    win = MainWindow()
    _lz.ui_zwischenzeit("main window built")
    # ERST JETZT (emm1825): beim Bau ist nichts zu sehen, kein Dialog kann
    # aufgehen und keine Maus ueber einem Knopf stehen.
    app._programm_wache = _ProgrammWache()  # keep a reference so it isn't GC'd
    app.installEventFilter(app._programm_wache)
    try:
        from .ui import rahmen as _ra1719
        _ra1719.anlegen(win)
    except Exception:
        pass          # dann bleibt der Rahmen von Windows
    # (emm1578) SYMBOL IN DER TASKLEISTE beim Start aus dem Quelltext - VOR
    # dem Zeigen, damit der erste Eintrag schon stimmt.
    try:
        from .ui import taskleiste as _tl1578
        from . import APP_NAME as _an1578
        _tl1578.symbol_setzen(int(win.winId()), _an1578)
    except Exception:
        pass          # ein Symbol darf den Start nie kosten
    win.show()
    _lz.ui_zwischenzeit("window shown")
    # DIAGNOSE-AUFTRAEGE (emm643, Nutzer 24.10.2026: "kannst du nicht
    # selber bats laufen lassen?"). Sieht im Takt nach, ob in
    # `werkzeuge/_auftrag.txt` ein Diagnose-Werkzeug bestellt ist, und
    # fuehrt GENAU DIESES aus - nichts sonst (die Regeln stehen in
    # auftrag.py). Abschaltbar: settings["diagnose_auftraege"] = False.
    try:
        from . import auftrag as _auf
        win._auftrag_wache = _auf.starte_wachen(
            win, getattr(win, "settings", None))
    except Exception:
        pass            # Diagnose darf den Start nie verhindern
    if _lz.AN and _lz.ui_laeuft():
        # STARTMESSUNG ENDET, wenn das Fenster zum ersten Mal gezeichnet ist
        # und die Ereignisschleife laeuft - das ist die Wartezeit, die der
        # Nutzer beim Oeffnen spuert. Was danach im Hintergrund nachlaedt,
        # messen die Job-Berichte einzeln.
        from PySide6.QtCore import QTimer as _QT_lz

        def _start_fertig():
            _lz.ui_zwischenzeit("first screen drawn")
            _lz.ui_stop()
        _QT_lz.singleShot(0, _start_fertig)
    # KEIN BILDSCHIRM IST KEIN ABSTURZ (emm1734)
    try:
        from .ui import bildschirm as _bs1734
        app._schirm_wache = _bs1734.Wache(
            app, lambda _x: win._log_step(f"screens: {_x}"))
    except Exception:
        pass
    # (emm1825) DAS STARTBILD GEHT, wenn alles erledigt ist, was der Aufbau
    # fuer "gleich danach" angemeldet hat - diese Reihe laeuft in
    # Anmelde-Folge, der letzte Eintrag also als letzter.
    from PySide6.QtCore import QTimer as _QT1825
    _QT1825.singleShot(0, lambda: start_bild.ende_wenn_ruhig(app))
    start_bild.wenn_weg(lambda: start_bild.messen(win._log_step, app))
    beenden(app.exec())


if __name__ == "__main__":
    main()
