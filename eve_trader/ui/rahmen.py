"""DER FENSTERRAHMEN (emm1719): eigene Kopfzeile statt der von Windows.

NUTZER 27.12.2026: "cool waere wenn MoMas Fenster nicht so wie Windows-Fenster
aussehen, so ein cooler Rahmen waere nett, aber nicht zu stark leuchtend, es
soll nicht ablenken und schmerzen in den Augen ... eigene SciFi-Buttons,
schliessen wie X und in die Taskleiste ziehen via _". Aus drei Entwuerfen:
"ich mag C" - nur Ecken und Kopfzeile.

SO BLEIBT WINDOWS DARUNTER HEIL: das Fenster behaelt seine echten
Windows-Eigenschaften (ziehen, an den Rand schieben, Doppelklick zum
Vergroessern, Taskleiste, Schatten) - es sagt Windows nur zwei Dinge:
  * WM_NCCALCSIZE: "mein Inhalt fuellt das ganze Fenster" (kein Rahmen);
  * WM_NCHITTEST:  "hier ist die Titelzeile / hier der Rand zum Groesser-
                    ziehen".
Die Kopfzeile sitzt am Platz der Menueleiste (`setMenuWidget` /
`QLayout.setMenuBar`): ueber dem Inhalt, ohne ihn anzufassen.

Steht das Aussehen auf "Classic", ist es nicht Windows oder geht etwas
schief, bleibt der Rahmen von Windows. Nur Aussehen, gerechnet wird nichts.
"""

import struct
import sys

from PySide6.QtCore import (QAbstractNativeEventFilter, QEvent, QObject,
                            QPointF, QRectF, QSize, Qt, QTimer)
from PySide6.QtGui import (QColor, QFont, QGuiApplication, QLinearGradient,
                           QPainter, QPen, QPolygonF)
from PySide6.QtWidgets import (QAbstractButton, QHBoxLayout, QLabel,
                               QMainWindow, QMessageBox, QProgressBar,
                               QProgressDialog, QSizePolicy, QVBoxLayout,
                               QWidget)

from ..sprache import t
from . import cockpit, fenster_tanz, theme

HOCH = 34                           # Hoehe der Kopfzeile
ECKE = 12                           # so weit sind die Ecken abgeschraegt
ARM = 30                            # Laenge der Winkel in den Ecken
GREIFEN = 6                         # Rand zum Groesserziehen
LEUCHTEN = 0.43                     # Nutzer: "nicht zu stark leuchtend"
_KEINE_GRENZE = 16777215            # QWIDGETSIZE_MAX

_NACH_HWND = {}                     # Fensternummer -> Rahmen


def _grund(anteil):
    """Dieselben Toene wie Kopf- und Statuszeile (`cockpit.rahmen_malen`)."""
    a, b = (0.0, 0.05) if theme.THEME_HELL else (0.44, 0.58)
    return cockpit._abgedunkelt(theme.PANEL2, a + (b - a) * anteil)


class RahmenKnopf(QAbstractButton):
    """Minimieren, Vergroessern, Schliessen - schraeg geschnitten, das Licht
    kommt erst unter der Maus."""

    def __init__(self, art, eltern):
        super().__init__(eltern)
        self.art = art
        self._nah, self._ziel = 0.0, 0.0
        self.setFixedSize(38, HOCH)
        self.setFocusPolicy(Qt.NoFocus)         # Enter und Tab gehen vorbei
        self.setCursor(Qt.PointingHandCursor)
        self._uhr = cockpit._lauf(self, self._naeher, 160)

    def _naeher(self, v):
        start = 1.0 - self._ziel
        self._nah = start + (self._ziel - start) * float(v)
        self.update()

    def enterEvent(self, ev):
        self._ziel = 1.0
        cockpit._los(self._uhr)
        super().enterEvent(ev)

    def leaveEvent(self, ev):
        self._ziel = 0.0
        cockpit._los(self._uhr)
        super().leaveEvent(ev)

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(3, 6, self.width() - 5, HOCH - 13)
        form = QPolygonF([QPointF(r.left() + 6, r.top()), r.topRight(),
                          QPointF(r.right() - 6, r.bottom()), r.bottomLeft()])
        ton = theme.RED if self.art == "zu" else theme.CYAN
        nah = 1.0 if self.isDown() else self._nah
        p.setPen(Qt.NoPen)
        p.setBrush(_grund(0.0))
        p.drawPolygon(form)
        p.setBrush(cockpit._farbe(ton, 80 * nah + (40 if self.isDown() else 0)))
        p.setPen(QPen(cockpit._farbe(theme.BORDER, 255 - 255 * nah), 1))
        p.drawPolygon(form)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(cockpit._farbe(ton, 230 * nah), 1))
        p.drawPolygon(form)
        p.setPen(QPen(cockpit._farbe(theme.MUTED, 255 - 255 * nah), 1.6))
        self._zeichen(p, r.center())
        p.setPen(QPen(cockpit._farbe(theme.TEXT, 255 * nah), 1.6))
        self._zeichen(p, r.center())
        p.end()

    def _zeichen(self, p, m):
        if self.art == "klein":
            p.drawLine(m + QPointF(-6, 4), m + QPointF(6, 4))
        elif self.art == "zu":
            p.drawLine(m + QPointF(-5, -5), m + QPointF(5, 5))
            p.drawLine(m + QPointF(-5, 5), m + QPointF(5, -5))
        elif self.window().isMaximized():
            p.drawRect(QRectF(m.x() - 5, m.y() - 2, 8, 7))
            p.drawPolyline([m + QPointF(-2, -2), m + QPointF(-2, -5),
                            m + QPointF(6, -5), m + QPointF(6, 2),
                            m + QPointF(3, 2)])
        else:
            p.drawRect(QRectF(m.x() - 5, m.y() - 4, 10, 8))


class Kopfzeile(QWidget):
    """Die Titelzeile: Kerzen, Name, Kerbe in der Mitte, Knoepfe rechts."""

    def __init__(self, fenster, arten):
        super().__init__(fenster)
        self.setObjectName("EmmKopfzeile")
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFixedHeight(HOCH)
        zeile = QHBoxLayout(self)
        zeile.setContentsMargins(0, 0, 12, 0)
        zeile.setSpacing(0)
        zeile.addStretch(1)
        self.knoepfe = {}
        for art in arten:
            k = RahmenKnopf(art, self)
            k.clicked.connect(lambda _=False, a=art: self._tun(a))
            zeile.addWidget(k)
            self.knoepfe[art] = k
        self.beschriften()

    def beschriften(self):
        gross = self.window().isMaximized()
        for art, k in self.knoepfe.items():
            text = {"klein": t("Minimize"), "zu": t("Close"),
                    "gross": t("Restore size") if gross
                    else t("Maximize")}[art]
            k.setToolTip(text)
            k.setAccessibleName(text)

    def _tun(self, art):
        w = self.window()
        if art == "klein":
            w.showMinimized()
        elif art == "zu":
            w.close()
        elif w.isMaximized():
            w.showNormal()
        else:
            w.showMaximized()

    def sizeHint(self):
        return QSize(260, HOCH)

    def mouseDoubleClickEvent(self, ev):
        # nur wo Windows die Zeile nicht selbst fuehrt
        if "gross" in self.knoepfe:
            self._tun("gross")

    def paintEvent(self, ev):
        b, h = self.width(), self.height()
        w = self.window()
        wach = w.isActiveWindow()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        g = QLinearGradient(0, 0, 0, h)
        g.setColorAt(0, _grund(1.0))
        g.setColorAt(1, _grund(0.0))
        p.fillRect(self.rect(), g)
        # Kerbe in der Mitte
        m = b / 2.0
        weit = min(110.0, max(0.0, m - 190))
        if weit > 40:
            p.setPen(QPen(cockpit._farbe(theme.BORDER, 200), 1))
            p.setBrush(QColor(theme.PANEL2))
            p.drawPolygon(QPolygonF([
                QPointF(m - weit - 9, 0.5), QPointF(m - weit, 7),
                QPointF(m + weit, 7), QPointF(m + weit + 9, 0.5)]))
        # die Leuchtlinie unten, zur Mitte hin heller
        p.fillRect(QRectF(0, h - 1, b, 1), cockpit._farbe(theme.BORDER, 130))
        licht = QLinearGradient(0, 0, b, 0)
        kraft = 255 * LEUCHTEN * (1.0 if wach else 0.35)
        for ort, x in ((0.0, 0.1), (0.5, 1.0), (1.0, 0.1)):
            licht.setColorAt(ort, cockpit._farbe(theme.CYAN_RUN, kraft * x))
        p.fillRect(QRectF(0, h - 2, b, 2), licht)
        # drei Kerzen wie im Logo
        for i, (hoch, name) in enumerate(((9, "GREEN"), (15, "CYAN_RUN"),
                                          (11, "GREEN"))):
            p.fillRect(QRectF(16 + i * 5, 24 - hoch, 3, hoch),
                       cockpit._farbe(getattr(theme, name),
                                      210 if wach else 110))
        f = QFont()
        f.setFamilies(cockpit._schriften())
        f.setPixelSize(13)
        p.setFont(f)
        p.setPen(QColor(theme.TEXT if wach else theme.MUTED))
        frei = QRectF(38, 0, max(0.0, (m - weit - 16 if weit > 40 else
                                      b - 60 - 38 * len(self.knoepfe)) - 38),
                      h - 2)
        p.drawText(frei, Qt.AlignVCenter | Qt.AlignLeft,
                   p.fontMetrics().elidedText(w.windowTitle(), Qt.ElideRight,
                                              int(frei.width())))
        if not w.isMaximized():
            _ecke_malen(p, 0, 0, 1, 1, wach)
            _ecke_malen(p, b, 0, -1, 1, wach)
        p.end()


def _ecke_malen(p, x, y, dx, dy, wach):
    """Eine abgeschraegte Ecke mit ihrem Winkel. (x, y) = die Ecke, dx/dy
    zeigen ins Fenster."""
    p.setPen(Qt.NoPen)
    p.setBrush(cockpit._abgedunkelt(theme.BG, 0.0 if theme.THEME_HELL
                                    else 0.75))
    p.drawPolygon(QPolygonF([QPointF(x, y), QPointF(x + dx * ECKE, y),
                             QPointF(x, y + dy * ECKE)]))
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(cockpit._farbe(theme.CYAN, 255 * (0.8 if wach else 0.4)), 2))
    p.drawPolyline([QPointF(x + dx, y + dy * ARM), QPointF(x + dx, y + dy * ECKE),
                    QPointF(x + dx * ECKE, y + dy), QPointF(x + dx * ARM, y + dy)])


class Kante(QWidget):
    """Ein schmaler Streifen am Rand (links, rechts, unten) oder eine untere
    Ecke. Klicks gehen durch. Eigene kleine Flaechen statt einer grossen
    ueber allem - die muesste bei jedem Rollen einer Liste mitmalen."""

    def __init__(self, fenster, ort):
        super().__init__(fenster)
        self.ort = ort
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)

    def legen(self, b, h):
        self.setGeometry(*{
            "links": (0, HOCH, 2, max(0, h - HOCH)),
            "rechts": (b - 2, HOCH, 2, max(0, h - HOCH)),
            "unten": (0, h - 2, b, 2),
            "ecke_l": (0, h - ECKE, ECKE, ECKE),
            "ecke_r": (b - ECKE, h - ECKE, ECKE, ECKE)}[self.ort])

    def paintEvent(self, ev):
        b, h = self.width(), self.height()
        wach = self.window().isActiveWindow()
        p = QPainter(self)
        if self.ort.startswith("ecke"):
            p.setRenderHint(QPainter.Antialiasing)
            links = self.ort == "ecke_l"
            _ecke_malen(p, 0 if links else b, h, 1 if links else -1, -1, wach)
        else:
            p.fillRect(self.rect(), cockpit._farbe(theme.BORDER, 255))
            hell = cockpit._farbe(theme.CYAN, 255 * (0.8 if wach else 0.4))
            if self.ort == "unten":
                p.fillRect(0, 0, ARM, h, hell)
                p.fillRect(b - ARM, 0, ARM, h, hell)
            else:
                p.fillRect(0, h - ARM, b, ARM, hell)
        p.end()


class Fensterrahmen(QObject):
    """Haengt an EINEM Fenster (`fenster._emm_rahmen`)."""

    def __init__(self, fenster):
        super().__init__(fenster)
        self._f = fenster
        self._flaggen = fenster.windowFlags()
        self.hwnd = 0
        self.tanz = fenster_tanz.Tanz()     # emm1844: auf und zu
        self.normal = None              # Lage, solange nicht vergroessert
        # Windows vergibt Fensternummern neu: mit dem Fenster muss auch sein
        # Eintrag weg, sonst verloere ein fremdes Fenster seinen Rahmen.
        self._nr = [0]
        self.destroyed.connect(lambda _=None, n=self._nr: _vergessen(n[0]))
        fl = self._flaggen
        self.fest = (fenster.minimumSize() == fenster.maximumSize()
                     or isinstance(fenster, QMessageBox))
        arten = []
        if fl & Qt.WindowMinimizeButtonHint:
            arten.append("klein")
        if fl & Qt.WindowMaximizeButtonHint and not self.fest:
            arten.append("gross")
        if fl & Qt.WindowCloseButtonHint:
            arten.append("zu")
        self.kopf = Kopfzeile(fenster, arten)
        self.kanten = [Kante(fenster, o) for o in (
            "links", "rechts", "unten", "ecke_l", "ecke_r")]
        if isinstance(fenster, QMainWindow):
            fenster.setMenuWidget(self.kopf)
        else:
            fenster.layout().setMenuBar(self.kopf)
            self._platz_schaffen()
        self.kopf.show()
        fenster.installEventFilter(self)
        self.legen()

    def _platz_schaffen(self):
        """Der Inhalt behaelt seine Hoehe, die Kopfzeile kommt dazu. Eine
        geladene Groesse (`_restore_ui_state`) enthaelt sie schon."""
        f = self._f
        if isinstance(f, QMessageBox):          # misst sich beim Zeigen selbst
            return
        if self.fest:
            f.setFixedSize(f.width(), f.height() + HOCH)
            return
        if f.maximumHeight() < _KEINE_GRENZE:
            f.setMaximumHeight(f.maximumHeight() + HOCH)
        if f.testAttribute(Qt.WA_Resized) and not f.property("emm_geom_geladen"):
            f.resize(f.width(), f.height() + HOCH)

    def legen(self):
        frei = not self._f.isMaximized() and not self.kopf.isHidden()
        for k in self.kanten:
            k.setVisible(frei)
            if frei:
                k.legen(self._f.width(), self._f.height())
                k.raise_()

    def eventFilter(self, obj, ev):
        art = ev.type()
        # (emm1769) die Python-Huelle kann schon weg sein (Muellabfuhr)
        if obj is self.__dict__.get("_f"):
            if art == QEvent.Show and self.tanz.zeigen(obj):    # emm1844
                return True
            if art in (QEvent.Close, QEvent.KeyPress) \
                    and fenster_tanz.schluss(ev):
                self.tanz.merken(obj)
            if art in (QEvent.Resize, QEvent.Move):
                if art == QEvent.Resize:
                    self.legen()
                # Windows fragen: Qt meldet die neue Groesse VOR dem Zustand
                if self.hwnd and not (_api()[2].IsZoomed(self.hwnd)
                                      or _api()[2].IsIconic(self.hwnd)):
                    self.normal = self._f.geometry()
            elif art == QEvent.WindowStateChange:
                self.legen()
                self.kopf.beschriften()
                self.kopf.update()
            elif art in (QEvent.WindowActivate, QEvent.WindowDeactivate,
                         QEvent.WindowTitleChange, QEvent.StyleChange):
                self.kopf.update()
                for k in self.kanten:
                    k.update()
            elif art == QEvent.Show:
                # (emm1769) SOLANGE DAS FENSTER OFFEN IST, LEBT DER RAHMEN -
                # auch wenn der Code es nach `show()` nirgends festhaelt.
                _HALTEN[id(self)] = self
                if not cockpit.KLASSISCH:
                    self.windows_an()
            elif art == QEvent.Hide:
                _filter(self.hwnd, False)
                # minimiert ist nicht zu
                if not obj.isVisible() and not ev.spontaneous():
                    self.tanz.verstecken(obj)                   # emm1844
                if not obj.isVisible() and von_python(obj):
                    _HALTEN.pop(id(self), None)
        return False

    # -- Windows
    def windows_an(self):
        """Den Rahmen von Windows weglassen. Geht das nicht, kommt unsere
        Kopfzeile weg - nie beide, nie keine."""
        if not _echt_windows():
            return
        griff = self._f.windowHandle()
        if griff is None:
            return
        try:
            self._flaggen = self._f.windowFlags()
            wo, norm = self._f.pos(), None
            if self._f.isMaximized() and not self.hwnd:
                # GLEICH VERGROESSERT GESTARTET (so gemerkt): Qt rechnet dann
                # die normale Groesse noch mit dem alten Rand und verliert sie
                # - "Wieder verkleinern" bliebe bildschirmgross. Deshalb erst
                # normal hinstellen, dann vergroessern.
                norm = self._f.normalGeometry()
                self._f.setWindowState(self._f.windowState()
                                       & ~Qt.WindowMaximized)
                QTimer.singleShot(0, self._f, self._f.showMaximized)
            griff.setFlags(self._flaggen | Qt.FramelessWindowHint)
            if norm is None and self._f.pos() != wo and not self._f.isMaximized():
                # Qt hatte die Titelzeile von Windows schon eingerechnet: ohne
                # das ruecke das Fenster bei jedem Oeffnen ein Stueck tiefer.
                self._f.move(wo)
            hwnd = int(self._f.winId())
            _api()
            if hwnd != self.hwnd:
                _vergessen(self.hwnd)
            self.hwnd = self._nr[0] = hwnd
            _NACH_HWND[hwnd] = self
            if not hasattr(self._f, "rahmen_nachricht"):
                _filter(hwnd, True)
            if not isinstance(self._f, QMainWindow):
                ohne_windows_bewegung(hwnd)                     # emm1844
            _windows_stil(hwnd, "klein" in self.kopf.knoepfe,
                          "gross" in self.kopf.knoepfe, not self.fest)
            if norm is not None:        # erst jetzt ist der alte Rand weg
                self._f.setGeometry(norm)
                self.normal = norm
        except Exception:
            self.windows_aus()

    def windows_aus(self):
        """Zurueck zum Rahmen von Windows ("Classic" oder ein Fehler)."""
        _vergessen(self.hwnd)
        self.hwnd = 0
        self.kopf.hide()
        self.legen()
        griff = self._f.windowHandle()
        if griff is not None and _echt_windows():
            griff.setFlags(self._flaggen)
            _neu_messen(int(self._f.winId()))

    def nachricht(self, zeiger):
        return nachricht(zeiger)

    def stil_neu(self):
        if cockpit.KLASSISCH:
            self.windows_aus()
        else:
            self.kopf.show()
            self.legen()
            if self._f.isVisible():
                self.windows_an()

    def treffer(self, x, y, b, h, dpr, gross):
        """Was liegt an (x, y)? Alles in echten Bildpunkten, ab der linken
        oberen Fensterecke. -> Code fuer WM_NCHITTEST."""
        rand = 0 if (self.fest or gross) else GREIFEN * dpr
        oben = 0 if (self.fest or gross) else 4 * dpr
        li, re = x < rand, x >= b - rand
        ob, un = y < oben, y >= h - rand
        if ob or un:
            return ((13 if li else 14 if re else 12) if ob
                    else (16 if li else 17 if re else 15))
        if li or re:
            return 10 if li else 11
        ort = QPointF(x / dpr, y / dpr).toPoint()
        if (not self.kopf.isHidden() and ort.y() < self.kopf.height()
                and self.kopf.childAt(ort) is None):
            return 2                            # HTCAPTION
        return 1                                # HTCLIENT


def _vergessen(nr):
    _NACH_HWND.pop(nr, None)
    _filter(nr, False)


def _echt_windows():
    return (sys.platform == "win32"
            and QGuiApplication.platformName() == "windows")


def _winapi():
    import ctypes
    from ctypes import wintypes as wt
    u = ctypes.WinDLL("user32")
    u.GetWindowLongPtrW.argtypes = [wt.HWND, ctypes.c_int]
    u.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    u.SetWindowLongPtrW.argtypes = [wt.HWND, ctypes.c_int, ctypes.c_ssize_t]
    u.SetWindowLongPtrW.restype = ctypes.c_ssize_t
    u.SetWindowPos.argtypes = [wt.HWND, wt.HWND] + [ctypes.c_int] * 4 + [wt.UINT]
    u.GetWindowRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
    u.IsZoomed.argtypes = [wt.HWND]
    u.IsIconic.argtypes = [wt.HWND]
    u.GetDpiForWindow.argtypes = [wt.HWND]
    u.MonitorFromWindow.argtypes = [wt.HWND, wt.DWORD]
    u.MonitorFromWindow.restype = wt.HANDLE
    u.GetMonitorInfoW.argtypes = [wt.HANDLE, ctypes.c_void_p]
    return ctypes, wt, u


_API = [None]


def _api():
    if _API[0] is None:
        _API[0] = _winapi()
    return _API[0]


def _neu_messen(hwnd):
    _c, _wt, u = _api()
    u.SetWindowPos(hwnd, None, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0004
                   | 0x0010 | 0x0020)           # nur FRAMECHANGED


def _windows_stil(hwnd, klein, gross, ziehbar):
    c, wt, u = _api()
    stil = u.GetWindowLongPtrW(hwnd, -16)
    stil |= 0x00C00000 | 0x00080000             # WS_CAPTION, WS_SYSMENU
    for an, bit in ((klein, 0x00020000), (gross, 0x00010000),
                    (ziehbar, 0x00040000)):
        stil = stil | bit if an else stil & ~bit
    u.SetWindowLongPtrW(hwnd, -16, stil)
    try:                                        # Schatten, Randfarbe
        d = c.WinDLL("dwmapi")
        rand = (c.c_int * 4)(0, 0, 0, 1)        # genuegt fuer den Schatten
        d.DwmExtendFrameIntoClientArea(wt.HWND(hwnd), rand)
        f = QColor(theme.BORDER)
        farbe = c.c_uint(f.red() | f.green() << 8 | f.blue() << 16)
        eckig = c.c_uint(1)                     # Windows 11 rundet sonst ab
        d.DwmSetWindowAttribute(wt.HWND(hwnd), 33, c.byref(eckig), 4)
        d.DwmSetWindowAttribute(wt.HWND(hwnd), 34, c.byref(farbe), 4)
    except Exception:
        pass
    _neu_messen(hwnd)


def ohne_windows_bewegung(hwnd):
    """Windows blendet dieses Fenster nicht selbst ein und aus - sonst laege
    seine Bewegung unter unserer (emm1844)."""
    try:
        c, wt, _u = _api()
        ja = c.c_int(1)                 # DWMWA_TRANSITIONS_FORCEDISABLED
        c.WinDLL("dwmapi").DwmSetWindowAttribute(wt.HWND(hwnd), 3,
                                                 c.byref(ja), 4)
    except Exception:
        pass


def nachricht(zeiger):
    """Eine Windows-Nachricht: -> Antwort, oder None (geht uns nichts an)."""
    try:
        c, wt, u = _API[0]
        ort = int(zeiger)
        nr = c.c_uint.from_address(ort + 8).value
        if nr != 0x0083 and nr != 0x0084:
            return None
        m = wt.MSG.from_address(ort)
        r = _NACH_HWND.get(m.hWnd)
        if r is None:
            return None
        if nr == 0x0083:                        # WM_NCCALCSIZE
            if u.IsZoomed(m.hWnd):
                _maximiert_einpassen(c, wt, u, m)
            return 0
        k = wt.RECT()                           # WM_NCHITTEST
        u.GetWindowRect(m.hWnd, c.byref(k))
        x = c.c_short(m.lParam & 0xFFFF).value - k.left
        y = c.c_short((m.lParam >> 16) & 0xFFFF).value - k.top
        gross = bool(u.IsZoomed(m.hWnd))
        if gross:                               # der Rand liegt ausserhalb
            d = _randbreite(u, m.hWnd)
            x, y = x - d, y - d
        return r.treffer(x, y, k.right - k.left, k.bottom - k.top,
                         r._f.devicePixelRatioF(), gross)
    except Exception:
        return None


class _Nachrichten(QAbstractNativeEventFilter):
    """Reicht die Nachrichten der kleinen Fenster weiter - und haengt nur an
    MoMa, solange eines offen ist. GEMESSEN: sieht Python staendig JEDE
    Nachricht, laufen die Bewegungen neben rechnenden Jobs 15 % langsamer.
    Das Hauptfenster schaut in seine eigenen ohnehin (`nativeEvent`)."""

    def nativeEventFilter(self, art, zeiger):
        antwort = nachricht(zeiger)
        return (False, 0) if antwort is None else (True, antwort)


def _randbreite(u, hwnd):
    dpi = u.GetDpiForWindow(hwnd) or 96
    return u.GetSystemMetricsForDpi(32, dpi) + u.GetSystemMetricsForDpi(92, dpi)


def _maximiert_einpassen(c, wt, u, m):
    """Vergroessert ragt ein Fenster um seinen Rand ueber den Bildschirm -
    der Inhalt nicht. Hat der Bildschirm keine feste Taskleiste (sie blendet
    sich aus, oder zweiter Bildschirm), bleiben unten zwei Pixel frei: sonst
    kaeme sie nicht mehr hervor, und Qt hielte das Fenster fuer Vollbild."""
    r = wt.RECT.from_address(m.lParam)
    d = _randbreite(u, m.hWnd)
    r.left, r.top, r.right, r.bottom = (r.left + d, r.top + d,
                                        r.right - d, r.bottom - d)
    mi = (c.c_long * 10)(40)                    # MONITORINFO
    if u.GetMonitorInfoW(u.MonitorFromWindow(m.hWnd, 2), c.byref(mi)) \
            and r.bottom >= mi[4]:
        r.bottom = mi[4] - 2


_FILTER = [None]
_OFFEN = set()                      # Nummern der offenen kleinen Fenster


def _filter(nr, an):
    """Den Mithoerer an- oder abmelden, je nachdem ob noch einer gebraucht
    wird."""
    vorher = bool(_OFFEN)
    (_OFFEN.add if an else _OFFEN.discard)(nr)
    if bool(_OFFEN) == vorher:
        return
    app = QGuiApplication.instance()
    if app is None:
        return
    if _FILTER[0] is None:
        _FILTER[0] = _Nachrichten()
    (app.installNativeEventFilter if an
     else app.removeNativeEventFilter)(_FILTER[0])


class LadeFenster(QProgressDialog):
    """`QProgressDialog` legt Text und Balken selbst aus und kennt kein
    Layout - die Kopfzeile laege darueber. Hier ordnet ein Layout an."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 16)
        for art in (QLabel, QProgressBar):
            for w in self.findChildren(art):
                lay.addWidget(w)

    def _ordnen(self):
        lay = self.layout()
        if lay is not None:
            lay.invalidate()
            lay.setGeometry(self.rect())

    def sizeHint(self):
        lay = self.layout()
        return super().sizeHint() if lay is None else lay.totalSizeHint()

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._ordnen()

    def showEvent(self, ev):
        super().showEvent(ev)
        self._ordnen()


def anlegen(fenster):
    """Dem Fenster den eigenen Rahmen geben (einmal, vor dem Zeigen).
    -> Fensterrahmen, oder None: dann bleibt der von Windows."""
    da = getattr(fenster, "_emm_rahmen", None)
    if da is not None:
        return da
    if cockpit.KLASSISCH or sys.platform != "win32":
        return None
    if fenster.windowFlags() & Qt.FramelessWindowHint:
        return None                             # Tutorial, Hinweis-Fenster
    if not isinstance(fenster, QMainWindow) and fenster.layout() is None:
        return None
    fenster._emm_rahmen = r = Fensterrahmen(fenster)
    if not von_python(fenster):
        # (emm1768) `QMessageBox.question(...)` baut Qt selbst: die Python-
        # Huelle dieses Fensters haelt niemand fest. Raeumte die Muellabfuhr
        # auf, waehrend die Frage offen stand, war der Rahmen tot (nachgestellt:
        # "'Fensterrahmen' object has no attribute '_f'").
        _HALTEN[id(r)] = r
    fenster.destroyed.connect(lambda _=None, n=id(r): _HALTEN.pop(n, None))
    return r


_HALTEN = {}


def von_python(fenster):
    """Hat unser Code dieses Fenster gebaut - oder Qt selbst?"""
    import shiboken6
    return shiboken6.createdByPython(fenster)


def geometrie(fenster):
    """`saveGeometry` mit der RICHTIGEN normalen Groesse. Vergroessert zieht
    Qt von ihr einen Rand ab, den es nicht mehr gibt - das Fenster kaeme nach
    jedem Beenden ein Stueck kleiner zurueck."""
    bild = bytes(fenster.saveGeometry())
    r = getattr(fenster, "_emm_rahmen", None)
    n = r.normal if r is not None and r.hwnd else None
    if n is None or not fenster.isMaximized() or len(bild) < 40:
        return bild
    # Kennzahl 4, Fassung 2+2, Rahmen 16, dann die normale Lage: 4 x int32
    return bild[:24] + struct.pack(
        ">4i", n.left(), n.top(), n.right(), n.bottom()) + bild[40:]


def stil_neu():
    """Das Aussehen wurde umgestellt: alle offenen Fenster."""
    from PySide6.QtWidgets import QApplication
    for w in QApplication.topLevelWidgets():
        r = getattr(w, "_emm_rahmen", None)
        if r is not None:
            r.stil_neu()
