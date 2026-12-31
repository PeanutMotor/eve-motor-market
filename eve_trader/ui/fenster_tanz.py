"""FENSTER GEHEN ALS HOLOGRAMM AUF UND ZU (emm1844).

NUTZER 29.12.2026: "im Bauplan wenn man auf Buildcosts klickt geht ein Fenster
auf mit Animation. koennen wir dieses Oeffnen von Fenstern mit Animation
ueberall machen wo ein Fenster aufgehen kann? also auch den Bauplan mit so
einer Animation oeffnen und ihn auch rueckwaerts wieder schliessen?"

Dort liegt die Karte IN einem Fenster (`holo_fenster`). Hier ist es das
Fenster selbst: ein durchsichtiges Geisterfenster zeigt genau an seiner Stelle
ein Bild davon, das aus einem Lichtstrich aufklappt - und beim Schliessen
wieder in ihn zurueckfaehrt. Das echte Fenster bleibt unberuehrt; es kommt erst
hervor, wenn sein Bild steht, und ist schon weg, wenn es zufaehrt.

DIE BEWEGUNG LAEUFT AM STUECK (hoechstens AUF_S / ZU_S), nicht ueber einen
Zeitgeber: gleich nach dem Oeffnen rechnet das Programm oft weiter, und ein
halb offenes Bild bliebe so lange stehen. Bewegt wird nur, waehrend Eve MoMa
vorne ist - ueber dem Spiel hat ein Geisterfenster nichts zu suchen. In
"Classic" und ausserhalb von Windows gehen Fenster auf wie immer.
"""

import ctypes
import time

from PySide6.QtCore import QCoreApplication, QEvent, QRectF, Qt, QTimer
from PySide6.QtGui import QGuiApplication, QImage, QPainter, QShowEvent
from PySide6.QtWidgets import QDialog, QMainWindow, QProgressDialog

from . import cockpit, theme
from .cockpit import _farbe
from .holo_fenster import _weich, kanten_malen

AUF_S, ZU_S = 0.42, 0.26
STRICH = 0.22                       # Anteil, in dem nur der Strich aufzieht
NACH_MS = 70                        # so lange deckt das Bild das echte Fenster
BILD_ALT_S = 1.0                    # laenger gilt das Bild vor dem Schliessen nicht

BILD_S = 1 / 60.0

AUS = False                         # Eve MoMa wird gerade beendet
_decke = []                         # das Bild ueber einem eben geoeffneten


def _malen(p, r, bild, auf, lang):
    """Ein Bild der Bewegung in `r`: `auf` 0..1 der Hoehe, `lang` 0..1 der
    Kanten."""
    halb = max(1.0, r.height() / 2 * auf)
    if auf > 0.0:
        p.save()
        p.setClipRect(QRectF(r.left(), r.center().y() - halb, r.width(),
                             2 * halb))
        p.drawImage(r, bild)
        if auf < 1.0:                           # ein Schimmer, der vergeht
            p.fillRect(r, _farbe(theme.CYAN, int(46 * (1.0 - auf))))
        p.restore()
    if auf < 1.0:
        kanten_malen(p, r, halb, lang, theme.CYAN)


def _stand(v, zu):
    """Wie weit ist es nach dem Anteil `v` der Zeit? -> (auf, lang)"""
    if zu:
        return 1.0 - _weich(v / 0.75), 1.0 - _weich((v - 0.6) / 0.4)
    return _weich((v - STRICH) / (1.0 - STRICH)), _weich(v / STRICH)


class Geist:
    """Das Fenster, in dem sich das Bild bewegt: direkt bei Windows bestellt
    wie das Startbild. Eines von Qt malt erst, wenn der Faden wieder frei ist
    - GEMESSEN: von 79 Bildern kam keines auf den Schirm."""

    def __init__(self, x, y, b, h):
        from .start_bild import _dll
        u, g = _dll("user32"), _dll("gdi32")
        P, I, D = ctypes.c_void_p, ctypes.c_int, ctypes.c_uint32
        self.hwnd = self.dc = self.bmp = None
        self.u, self.g, self.mass = u, g, (x, y, b, h)
        u.CreateWindowExW.restype = P
        u.CreateWindowExW.argtypes = [D, ctypes.c_wchar_p, ctypes.c_wchar_p,
                                      D, I, I, I, I, P, P, P, P]
        u.UpdateLayeredWindow.argtypes = [P, P, P, P, P, P, D, P, D]
        u.ShowWindow.argtypes = [P, I]
        u.DestroyWindow.argtypes = [P]
        g.CreateCompatibleDC.restype = g.CreateDIBSection.restype = P
        g.SelectObject.restype = P
        g.CreateCompatibleDC.argtypes = [P]
        g.CreateDIBSection.argtypes = [P, P, D, P, P, D]
        g.SelectObject.argtypes = [P, P]
        g.DeleteObject.argtypes = g.DeleteDC.argtypes = [P]
        kopf = (D * 10)(40, b, (-h) & 0xFFFFFFFF, 1 | 32 << 16, 0, 0, 0, 0,
                        0, 0)
        self.dc = g.CreateCompatibleDC(None)
        ziel = P()
        self.bmp = g.CreateDIBSection(self.dc, kopf, 0, ctypes.byref(ziel),
                                      None, 0)
        if not self.bmp or not ziel.value:
            self.weg()
            raise OSError("no picture")
        self._alt = g.SelectObject(self.dc, self.bmp)
        self._speicher = (ctypes.c_ubyte * (b * h * 4)).from_address(ziel.value)
        self.flaeche = QImage(self._speicher, b, h, b * 4,
                              QImage.Format_ARGB32_Premultiplied)
        # geschichtet, klick-durchlaessig, ohne Taskleiste, ohne Fokus, oben
        self.hwnd = u.CreateWindowExW(
            0x80000 | 0x20 | 0x80 | 0x08000000 | 0x8, "STATIC", "",
            0x80000000, x, y, b, h, None, None, None, None)
        if not self.hwnd:
            self.weg()
            raise OSError("no window")
        self._gezeigt = False

    def bild(self, bild, auf, lang):
        x, y, b, h = self.mass
        self.flaeche.fill(0)
        p = QPainter(self.flaeche)
        try:
            _malen(p, QRectF(0, 0, b, h), bild, auf, lang)
        finally:
            p.end()
        L = ctypes.c_long
        self.u.UpdateLayeredWindow(
            self.hwnd, None, (L * 2)(x, y), (L * 2)(b, h), self.dc,
            (L * 2)(0, 0), 0, (ctypes.c_ubyte * 4)(0, 0, 255, 1), 2)
        if not self._gezeigt:
            self._gezeigt = True
            self.u.ShowWindow(self.hwnd, 8)             # zeigen ohne Fokus

    def weg(self):
        """Alles zurueck an Windows. Mehrmals rufen schadet nicht."""
        hwnd, dc, bmp = self.hwnd, self.dc, self.bmp
        self.hwnd = self.dc = self.bmp = self.flaeche = None
        if hwnd:
            self.u.DestroyWindow(hwnd)
        if dc:
            self.g.DeleteDC(dc)
        if bmp:
            self.g.DeleteObject(bmp)


def bewegen(geist, bild, zu, uhr=time.monotonic, schlafen=time.sleep):
    """Einmal auf oder zu, am Stueck. -> gezeigte Bilder"""
    dauer, t0, n = (ZU_S if zu else AUF_S), uhr(), 0
    while True:
        jetzt = uhr()
        v = min(1.0, (jetzt - t0) / dauer)
        geist.bild(bild, *_stand(v, zu))
        n += 1
        if v >= 1.0:
            return n
        schlafen(max(0.001, BILD_S - (uhr() - jetzt)))


def _erlaubt(fenster):
    """Darf sich dieses Fenster bewegen?"""
    return not (AUS or cockpit.KLASSISCH or not cockpit.BEWEGUNG
                or isinstance(fenster, (QMainWindow, QProgressDialog))
                or fenster.testAttribute(Qt.WA_DontShowOnScreen)
                or fenster.isMaximized() or fenster.isMinimized()
                or not _vorne())


def _vorne():
    """Echtes Windows, und Eve MoMa ist das Programm, das der Nutzer gerade
    vor sich hat."""
    from .rahmen import _echt_windows
    return (_echt_windows()
            and QGuiApplication.applicationState() == Qt.ApplicationActive)


def _lage(f):
    """Wo das Fenster auf dem Schreibtisch liegt, in echten Bildpunkten. Qt
    gefragt statt Windows: dort zaehlt vor dem ersten Zeigen noch der alte
    Rand mit (GEMESSEN 8 px je Seite), das Bild waere gestreckt."""
    g, s = f.geometry(), f.screen().geometry()
    d = f.devicePixelRatioF()
    return (int(round(s.x() + (g.x() - s.x()) * d)),
            int(round(s.y() + (g.y() - s.y()) * d)),
            int(round(g.width() * d)), int(round(g.height() * d)))


def _laufen(bild, f, zu):
    lage = _lage(f)
    if bild is None or bild.isNull() or min(lage[2:]) < 40:
        return 0
    _decke_weg()
    geist = Geist(*lage)
    try:
        n = bewegen(geist, bild, zu)
    except Exception:
        geist.weg()
        raise
    if zu:
        geist.weg()
    else:
        # das echte Fenster malt sich gleich zum ersten Mal: so lange bleibt
        # sein Bild darueber liegen
        _decke[:] = [geist]
        QTimer.singleShot(NACH_MS, _decke_weg)
    return n


def _decke_weg():
    while _decke:
        _decke.pop().weg()


class Tanz:
    """Haengt an EINEM Fensterrahmen (`rahmen.Fensterrahmen.tanz`)."""

    def __init__(self):
        self._innen = False                     # das weitergereichte Show
        self._bild = self._seit = None

    def zeigen(self, f):
        """Das Fenster soll erscheinen (Windows zeigt es noch nicht). Erst
        darf es selbst alles tun - ein Dialog rueckt sich dabei in die Mitte -,
        dann klappt sein Bild auf. -> True: Show ist schon erledigt."""
        if self._innen or not _erlaubt(f):
            return False
        self._innen = True
        try:
            QCoreApplication.sendEvent(f, QShowEvent())
        finally:
            self._innen = False
        try:
            _laufen(f.grab().toImage(), f, False)
        except Exception:
            pass                                # nur Bewegung
        return True

    def merken(self, f):
        """Gleich geht es vielleicht zu (X oder Esc): das Bild jetzt holen,
        solange das Fenster noch steht - danach waere es einen Augenblick
        lang weg."""
        self._bild = None
        if f.isVisible() and _erlaubt(f):
            self._bild, self._seit = f.grab().toImage(), time.monotonic()

    def verstecken(self, f):
        """Windows hat es eben weggenommen: rueckwaerts zufahren."""
        bild, self._bild = self._bild, None
        # Wird es gerade ABGEBAUT statt geschlossen, ist es fuer Qt schon kein
        # Dialog mehr - dann nichts mehr davon malen.
        if (not f.metaObject().inherits(QDialog.staticMetaObject)
                or not _erlaubt(f)):
            return
        try:
            if bild is None or time.monotonic() - self._seit > BILD_ALT_S:
                bild = f.grab().toImage()
            _laufen(bild, f, True)
        except Exception:
            pass


def schluss(ev):
    """Will dieses Ereignis das Fenster schliessen?"""
    return (ev.type() == QEvent.Close
            or (ev.type() == QEvent.KeyPress and ev.key() == Qt.Key_Escape))
