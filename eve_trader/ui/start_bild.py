"""DAS STARTBILD (emm1825): das Logo steht sofort da und bewegt sich,
waehrend Eve MoMa noch baut.

NUTZER 28.12.2026: "ich moechte einen smoothen start mit den animations" und,
nachdem nur das Rechnen im offenen Fenster geglaettet war: "also ich fand den
start jetzt gar nicht smooth". GEMESSEN: vom Doppelklick bis zum Fenster
vergehen 7 bis 20 s ohne jedes Bild, und direkt danach steht der Faden der
Oberflaeche noch einmal rund 0,8 s, mitten in den Start-Bewegungen.

Qt kann in dieser Zeit nichts bewegen: sein Faden baut die Seiten. Deshalb
malt hier ein EIGENER Faden in ein eigenes Windows-Fenster (durchsichtig,
nimmt keine Klicks an). Gemalt wird mit `QImage`, das ist ausserhalb des
Hauptfadens erlaubt - Widgets und `QPixmap` sind es nicht. Das Bild ist
dasselbe Logo wie in der Seitenleiste.

Nur AUSSEHEN: geht irgendetwas schief, gibt es kein Startbild, und der Start
laeuft wie vorher. Kein Bild unter "Classic" und ausserhalb von Windows.
"""
import ctypes
import json
import math
import os
import sys
import threading
import time
import types

KANTE = 380                          # Kantenlaenge bei 100 %
BILD_S = 1 / 45.0
RUNDE_S = 2.4                        # so lang ist die Schleife
AUF_S, AB_S = 0.35, 0.40             # ein- und ausblenden
LAENGSTENS_S = 180.0                 # dann geht es von selbst
DATEI = "start_bild.json"

T0 = time.monotonic()                # Programmstart (main.py laedt es zuerst)
_bild = None                         # das laufende Startbild
_danach = []                         # wer auf sein Ende wartet


def laeuft():
    return _bild is not None and _bild.is_alive()


def wenn_weg(fn):
    """`fn` laeuft, sobald das Startbild geht - ohne Startbild sofort."""
    if laeuft():
        _danach.append(fn)
    else:
        fn()


def _pfad():
    from .. import config
    return os.path.join(config.app_data_dir(), DATEI)


def ort_merken(hwnd):
    """Beim Schliessen: wo auf dem Schreibtisch die Mitte des Fensters lag."""
    if sys.platform != "win32":
        return
    r = (ctypes.c_long * 4)()
    if not _dll("user32").GetWindowRect(ctypes.c_void_p(int(hwnd)), r):
        return
    if r[2] - r[0] < 300 or r[0] <= -32000:
        return                       # verkleinert: der alte Ort gilt weiter
    with open(_pfad(), "w", encoding="utf-8") as f:
        json.dump({"x": (r[0] + r[2]) // 2, "y": (r[1] + r[3]) // 2}, f)


def _ort_lesen(settings=None):
    try:
        with open(_pfad(), encoding="utf-8") as f:
            d = json.load(f)
        return int(d["x"]), int(d["y"])
    except Exception:
        pass
    # Noch nie geschlossen, seit es das Bild gibt: die gemerkte Fenster-Lage
    # von Qt (Kopf 8 Bytes, dann links, oben, rechts, unten).
    try:
        import base64
        import struct
        l, o, r, u = struct.unpack(">4i", base64.b64decode(
            settings["ui_geom_main"])[8:24])
        return (l + r) // 2, (o + u) // 2
    except Exception:
        return None


def zeigen():
    """So frueh wie moeglich rufen, noch vor der `QApplication`."""
    global _bild
    if sys.platform != "win32" or laeuft():
        return False
    try:
        from .. import config
        einst = config.load_settings() or {}
        if einst.get("ui_stil") == "klassisch":
            return False
        # KEINE SPEICHERBEREINIGUNG IN DIESEM FADEN: sie koennte Widgets
        # abraeumen, die der Hauptfaden gerade baut. `gc_wache` (emm1084)
        # schaltet sie spaeter ohnehin ab und uebernimmt.
        import gc
        gc.disable()
        # HIER laden, nicht im Faden: zwei Faeden, die gleichzeitig Module
        # laden, koennen sich halb fertige Module geben.
        from . import cockpit, logo                         # noqa: F401
        if logo.schriftzug() is None:
            return False
        _bild = _Bild(_ort_lesen(einst))
        # GEMESSEN: neben reinem Python-Rechnen 10 Bilder je Sekunde mit
        # Pythons ueblichem Takt, 44 mit diesem (Gruende: `__main__.
        # fenster_vorrang`, das ihn nach dem Start weiterfuehrt).
        sys.setswitchinterval(0.0009)
        _bild.start()
        return True
    except Exception:
        _bild = None
        return False


def ende():
    """Das Fenster steht: ausblenden, und los mit den Start-Bewegungen."""
    if _bild is not None:
        _bild.schluss.set()
    offen, _danach[:] = list(_danach), []
    for fn in offen:
        try:
            fn()
        except Exception:
            pass                     # nur Bewegung


def schliessen():
    """Beim Beenden: der Faden des Bildes darf nicht mehr malen."""
    _danach.clear()
    if laeuft():
        _bild.schluss.set()
        _bild.join(1.5)


RUHE_AB_S = 0.5                      # vorher faengt das Laden noch an
RUHE_TAKT_MS, RUHE_ZAHL = 30, 4
RUHE_LAENGSTENS_S = 5.0


def ende_wenn_ruhig(parent=None):
    """Das Startbild deckt das Fenster, bis es fluessig laeuft: `ende`, sobald
    der Zeitgeber viermal hintereinander puenktlich kommt."""
    if not laeuft():
        ende()
        return None
    from PySide6.QtCore import Qt, QTimer
    uhr = QTimer(parent)
    uhr.setTimerType(Qt.PreciseTimer)
    t0 = time.monotonic()
    stand = {"last": t0, "good": 0}

    def takt():
        jetzt = time.monotonic()
        spaet = jetzt - stand["last"] > RUHE_TAKT_MS / 1000.0 + 0.03
        stand["last"] = jetzt
        stand["good"] = 0 if spaet else stand["good"] + 1
        if ((jetzt - t0 >= RUHE_AB_S and stand["good"] >= RUHE_ZAHL)
                or jetzt - t0 >= RUHE_LAENGSTENS_S):
            uhr.stop()
            uhr.deleteLater()
            ende()
    uhr.timeout.connect(takt)
    uhr.start(RUHE_TAKT_MS)
    return uhr


def dialog_wache(app):
    """Fragt Eve MoMa schon beim Start etwas, geht das Bild sofort - es laege
    sonst ueber der Frage."""
    from PySide6.QtCore import QTimer
    uhr = QTimer(app)

    def takt():
        if not laeuft():
            uhr.stop()
        elif app.activeModalWidget() is not None:
            ende()
    uhr.timeout.connect(takt)
    uhr.start(100)
    return uhr


def messen(log, parent=None):
    """Ab jetzt sieht der Nutzer das Fenster: zwei Minuten lang Aussetzer
    zaehlen (`ui_wache.Ruckler`)."""
    from PySide6.QtCore import Qt, QTimer
    from ..ui_wache import Ruckler
    kopf = f"window ready after {time.monotonic() - T0:.1f} s, "
    if _bild is not None and _bild.bilder:
        kopf += (f"picture {len(_bild.bilder)} frames, longest "
                 f"{max(_bild.bilder) * 1000:.0f} ms, ")
    m = Ruckler(log, kopf)
    uhr = QTimer(parent)
    uhr.setTimerType(Qt.PreciseTimer)
    uhr.timeout.connect(lambda: None if m.schlag() else uhr.stop())
    uhr.start(10)
    return m


def _dll(name):
    # EIGENE Kopie: `ctypes.windll` teilt sich das ganze Programm, dort
    # gesetzte Argument-Arten gaelten ueberall
    return ctypes.WinDLL(name)


class _Bild(threading.Thread):
    def __init__(self, ort):
        super().__init__(name="start-picture", daemon=True)
        self.schluss = threading.Event()
        self._ort = ort
        self.bilder = []             # Abstaende, fuer die Messung

    # -- Windows
    def _fenster(self):
        u, g = _dll("user32"), _dll("gdi32")
        P, L, I, D = (ctypes.c_void_p, ctypes.c_long, ctypes.c_int,
                      ctypes.c_uint32)
        # Nur DIESER Faden rechnet in echten Bildpunkten; was fuer das
        # Programm gilt, legt Qt selbst fest.
        try:
            u.SetThreadDpiAwarenessContext.argtypes = [P]
            u.SetThreadDpiAwarenessContext.restype = P
            u.SetThreadDpiAwarenessContext(P(-4))
        except Exception:
            pass
        u.MonitorFromPoint.restype = P
        u.MonitorFromPoint.argtypes = [ctypes.c_longlong, D]
        x, y = self._ort or (0, 0)
        mon = u.MonitorFromPoint(
            ctypes.c_longlong((y & 0xFFFFFFFF) << 32 | (x & 0xFFFFFFFF)), 2)
        info = (L * 10)(40)          # Groesse, Bildschirm, Arbeitsflaeche
        u.GetMonitorInfoW.argtypes = [P, P]
        u.GetMonitorInfoW(mon, info)
        l, o, r, n = info[5], info[6], info[7], info[8]
        mass = 1.0
        try:
            dx, dy = D(96), D(96)
            sh = _dll("shcore")
            sh.GetDpiForMonitor.argtypes = [P, I, P, P]
            sh.GetDpiForMonitor(mon, 0, ctypes.byref(dx), ctypes.byref(dy))
            mass = max(1.0, dx.value / 96.0)
        except Exception:
            pass
        k = self.k = int(KANTE * mass)
        if self._ort is None:
            x, y = (l + r) // 2, (o + n) // 2
        self.x = max(l, min(r - k, x - k // 2))
        self.y = max(o, min(n - k, y - k // 2))
        u.CreateWindowExW.restype = P
        u.CreateWindowExW.argtypes = [D, ctypes.c_wchar_p, ctypes.c_wchar_p,
                                      D, I, I, I, I, P, P, P, P]
        # geschichtet, klick-durchlaessig, ohne Taskleiste, ohne Fokus, oben
        self.hwnd = u.CreateWindowExW(
            0x80000 | 0x20 | 0x80 | 0x08000000 | 0x8, "STATIC", "",
            0x80000000, self.x, self.y, k, k, None, None, None, None)
        if not self.hwnd:
            raise OSError("no window")
        kopf = (D * 10)(40, k, (-k) & 0xFFFFFFFF, 1 | 32 << 16, 0, 0, 0, 0,
                        0, 0)
        g.CreateCompatibleDC.restype = P
        g.CreateCompatibleDC.argtypes = [P]
        g.CreateDIBSection.restype = P
        g.CreateDIBSection.argtypes = [P, P, D, P, P, D]
        g.SelectObject.restype = P
        g.SelectObject.argtypes = [P, P]
        self.dc = g.CreateCompatibleDC(None)
        ziel = P()
        self.bmp = g.CreateDIBSection(self.dc, kopf, 0, ctypes.byref(ziel),
                                      None, 0)
        if not self.bmp or not ziel.value:
            raise OSError("no picture")
        self._alt = g.SelectObject(self.dc, self.bmp)
        u.UpdateLayeredWindow.argtypes = [P, P, P, P, P, P, D, P, D]
        u.ShowWindow.argtypes = [P, I]
        u.DestroyWindow.argtypes = [P]
        u.PeekMessageW.argtypes = [P, P, D, D, D]
        u.DispatchMessageW.argtypes = [P]
        g.DeleteObject.argtypes = g.DeleteDC.argtypes = [P]
        self.u, self.g = u, g
        self._post = ctypes.create_string_buffer(64)
        return (ctypes.c_ubyte * (k * k * 4)).from_address(ziel.value)

    def _hin(self, deckung):
        """Das gemalte Bild auf den Schirm; dazu die Post von Windows."""
        L = ctypes.c_long
        self.u.UpdateLayeredWindow(
            self.hwnd, None, (L * 2)(self.x, self.y), (L * 2)(self.k, self.k),
            self.dc, (L * 2)(0, 0), 0,
            (ctypes.c_ubyte * 4)(0, 0, int(255 * deckung), 1), 2)
        while self.u.PeekMessageW(self._post, None, 0, 0, 1):
            self.u.DispatchMessageW(self._post)

    # -- der Faden
    def run(self):
        try:
            speicher = self._fenster()
        except Exception:
            return
        try:
            self._laufen(speicher)
        except Exception:
            pass
        finally:
            try:
                self.g.SelectObject(self.dc, self._alt)
                self.g.DeleteObject(self.bmp)
                self.g.DeleteDC(self.dc)
                self.u.DestroyWindow(self.hwnd)
            except Exception:
                pass

    def _laufen(self, speicher):
        from PySide6.QtGui import QImage
        bild = QImage(speicher, self.k, self.k, self.k * 4,
                      QImage.Format_ARGB32_Premultiplied)
        maler = Maler(self.k)
        # EINMAL GEMALT, DANN ABGESPIELT: jedes Bild neu zu malen kostete den
        # Hauptfaden ein Fuenftel seiner Zeit (GEMESSEN 6,8 -> 8,3 s).
        zahl = int(round(RUNDE_S / BILD_S))
        fertig = [None] * zahl
        lauf = 0.0
        t0 = vor = time.monotonic()
        weg = None
        gezeigt = False
        while True:
            jetzt = time.monotonic()
            # (wie `momente.schritt`) nach einer Luecke weiter, nicht springen
            lauf += min(0.05, jetzt - vor)
            self.bilder.append(jetzt - vor)
            vor = jetzt
            if weg is None and (self.schluss.is_set()
                                or jetzt - t0 > LAENGSTENS_S):
                weg = jetzt
            deckung = min(1.0, (jetzt - t0) / AUF_S)
            if weg is not None:
                deckung *= max(0.0, 1.0 - (jetzt - weg) / AB_S)
                if deckung <= 0.0:
                    return
            nr = int(lauf / BILD_S) % zahl
            if fertig[nr] is None:
                maler.malen(bild, nr / zahl)
                fertig[nr] = bytes(speicher)
            else:
                ctypes.memmove(speicher, fertig[nr], len(speicher))
            self._hin(deckung)
            if not gezeigt:
                gezeigt = True
                self.u.ShowWindow(self.hwnd, 8)      # zeigen ohne Fokus
            time.sleep(max(0.001, BILD_S - (time.monotonic() - jetzt)))


class Maler:
    """Malt das Logo in ein `QImage`: Kerzen wie ein Kurs, ein Lichtbogen
    laeuft um den Ring. `teil` (0..1) ist die Stelle in der Schleife; Anfang
    und Ende passen aneinander."""

    RAND = 40                        # Platz fuer den Schein, in 1000steln

    def __init__(self, kante):
        from . import logo
        self.k = kante
        self._grund = logo.grund_bild(kante * 1000.0 / (1000 + 2 * self.RAND))

    def malen(self, bild, teil):
        from PySide6.QtCore import QPointF, QRectF, Qt
        from PySide6.QtGui import QPainter, QPen
        from . import cockpit, logo, theme
        bild.fill(0)
        p = QPainter(bild)
        try:
            p.setRenderHint(QPainter.Antialiasing)
            m = self.k / (1000.0 + 2 * self.RAND)
            p.drawImage(QPointF(self.RAND * m, self.RAND * m), self._grund)
            p.scale(m, m)
            p.translate(self.RAND, self.RAND)
            # der Lichtbogen: ein Schweif aus kurzen Stuecken
            ring = QRectF(500 - 482, 500 - 482, 964, 964)
            spitze = -360.0 * teil
            for i in range(24):
                kraft = (1.0 - i / 24.0) ** 1.6
                p.setPen(QPen(cockpit._farbe(theme.LOGO_KERN_WEISS,
                                             215 * kraft),
                              14, Qt.SolidLine, Qt.FlatCap))
                p.drawArc(ring, int((spitze + i * 4) * 16), 5 * 16)
            p.setPen(Qt.NoPen)
            a = math.radians(spitze)
            kopf = QPointF(500 + 482 * math.cos(a), 500 - 482 * math.sin(a))
            for groesse, stark in ((34, 40), (24, 80), (14, 255)):
                p.setBrush(cockpit._farbe(theme.LOGO_KERN_WEISS, stark))
                p.drawEllipse(kopf, groesse, groesse)
            # der Kurs laeuft hin und weich wieder zurueck
            kerze = types.SimpleNamespace(
                _wild=0.85, _zeit=0.8 - 0.8 * math.cos(2 * math.pi * teil))
            for nr, (punkte, name) in enumerate(logo.KERZEN):
                for seite in (False, True):
                    logo.LogoSchild._kerze(kerze, p, punkte, name,
                                           nr + (4 if seite else 0), seite)
        finally:
            p.end()
