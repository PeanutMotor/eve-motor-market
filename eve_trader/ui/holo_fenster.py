"""HOLOGRAMM (emm1777): eine Karte entfaltet sich ueber einem Fenster.

NUTZER 28.12.2026: "beim draufklicken das ganze aber geil aussehen ein
animatet effekt scifi Raumschiff space" - aus drei Entwuerfen "1 und A": ein
Lichtstrich zieht auf, daraus klappt die Karte nach oben und unten auf, ein
Strahl faehrt einmal hindurch und die Zeilen fliegen nacheinander ein. Zu geht
sie denselben Weg zurueck.

Hier steht NUR die Huelle: Karte und Tabelle kommen fertig herein. Bewegt
werden Bilder davon; am Ende steht die echte Karte da (rollen, sortieren,
kopieren). In "Classic" geht sie ohne Bewegung auf.
"""

import time

from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QLinearGradient, QPainter
from PySide6.QtWidgets import QWidget

from . import cockpit, theme
from .cockpit import _farbe
from .momente import schritt

STRICH_S = 0.26                     # der Lichtstrich zieht auf
AUF_S = 0.75                        # die Karte ist ganz offen
STRAHL_S = 1.45                     # der Strahl ist unten angekommen
ZEILE_AB, ZEILE_S = 0.55, 0.35      # erste Zeile, Flug einer Zeile
ZEILEN_S = 0.9                      # so lange starten alle zusammen
ZU_S = 0.24
RAND = 20                           # Luft zum Fensterrand


def _weich(x):
    x = max(0.0, min(1.0, x))
    return 1.0 - (1.0 - x) ** 3


def kanten_malen(p, r, halb, lang, ton):
    """Die zwei Lichtkanten um die Mitte von `r`: `halb` Pixel darueber und
    darunter, `lang` 0..1 der Breite. Auch fuer ganze Fenster (emm1844)."""
    b, m = r.width() * lang, r.center()
    for y in (m.y() - halb, m.y() + halb):
        g = QLinearGradient(QPointF(m.x() - b / 2, 0),
                            QPointF(m.x() + b / 2, 0))
        g.setColorAt(0, _farbe(ton, 0))
        g.setColorAt(0.5, _farbe(ton, int(235 * lang)))
        g.setColorAt(1, _farbe(ton, 0))
        p.fillRect(QRectF(m.x() - b / 2, y - 1, b, 2.4), g)


class HoloFenster(QWidget):
    """Schleier ueber `fenster`, darauf `karte`. Zu: Klick daneben, Esc oder
    `zu()`."""

    def __init__(self, fenster, karte, tabelle, breit, hoch):
        super().__init__(fenster)
        self._f, self.karte, self.tabelle = fenster, karte, tabelle
        self._soll = (int(breit), int(hoch))
        self._t, self._zu, self._ende = 0.0, None, 0.0
        self._bild = self._leer = None
        self._zeilen = []
        self.setFocusPolicy(Qt.StrongFocus)
        karte.setParent(self)
        karte.hide()
        self._uhr = QTimer(self)
        self._uhr.setInterval(16)
        self._uhr.timeout.connect(self._weiter)
        fenster.installEventFilter(self)
        self.legen()
        self.show()
        self.raise_()
        self.setFocus()
        if cockpit.BEWEGUNG and fenster.isVisible():
            self._aufnehmen()
            self._zuletzt = time.monotonic()
            self._uhr.start()
        else:
            self._offen()

    # ---- Lage ---------------------------------------------------------
    def legen(self):
        """Ueber dem ganzen Fenster, die Titelleiste bleibt frei. Die Karte
        ist nie groesser als das Fenster - dann rollt die Tabelle."""
        lay = self._f.layout()
        kopf = lay.menuBar() if lay is not None else None
        oben = kopf.height() if kopf is not None and kopf.isVisible() else 0
        self.setGeometry(0, oben, self._f.width(),
                         max(1, self._f.height() - oben))
        b = max(200, min(self._soll[0], self.width() - 2 * RAND))
        h = max(120, min(self._soll[1], self.height() - 2 * RAND))
        self.karte.setGeometry((self.width() - b) // 2,
                               (self.height() - h) // 2, b, h)

    def groesse(self, breit, hoch):
        if self._zu is not None:
            return
        if self._uhr.isActive():
            self._offen()                   # neue Zahlen: ohne den Rest
        self._soll = (int(breit), int(hoch))
        self.legen()

    def eventFilter(self, obj, ev):
        if obj is self.__dict__.get("_f") and ev.type() == QEvent.Resize:
            if self._uhr.isActive() and self._zu is None:
                self._offen()               # die Bilder passen nicht mehr
            self.legen()
        return False

    # ---- Ablauf -------------------------------------------------------
    def _aufnehmen(self):
        """Zwei Bilder: die Karte mit Zeilen und ohne."""
        k, v = self.karte, self.tabelle.viewport()
        k.ensurePolished()
        if k.layout() is not None:
            k.layout().activate()
        k._offen = 1.0                      # die Winkel stehen schon
        self._bild = k.grab()
        ort = v.mapTo(k, QPoint(0, 0))
        self._feld = QRect(ort, v.size())
        self._zeilen = []
        for r in range(self.tabelle.rowCount()):
            y, h = self.tabelle.rowViewportPosition(r), self.tabelle.rowHeight(r)
            if y >= v.height():
                break
            self._zeilen.append(QRect(ort.x(), ort.y() + y, v.width(),
                                      min(h, v.height() - y)))
        v.hide()
        self._leer = k.grab()
        v.show()

    def _start(self, i):
        """Wann Zeile `i` losfliegt: hoechstens 0,14 s Abstand, viele Zeilen
        dichter - lang wird es nie."""
        return ZEILE_AB + i * min(0.14, ZEILEN_S / max(1, len(self._zeilen)))

    def _dauer(self):
        return max(STRAHL_S, self._start(max(0, len(self._zeilen) - 1))
                   + ZEILE_S)

    def _weiter(self):
        jetzt = time.monotonic()
        d = schritt(jetzt, self._zuletzt)
        self._zuletzt = jetzt
        if self._zu is not None:
            self._zu += d
            if self._zu >= ZU_S:
                return self._weg()
        else:
            self._t += d
            if self._t >= self._dauer():
                return self._offen()
        self.update()

    def _offen(self):
        """Fertig: ab jetzt steht die echte Karte da."""
        self._uhr.stop()
        self._t, self._bild, self._leer = 99.0, None, None
        self.karte.show()
        uhr = getattr(self.karte, "_uhr", None)
        if uhr is not None:                 # die Winkel nicht noch einmal
            uhr.stop()
            self.karte._offen = 1.0
        self.update()

    def zu(self):
        if self._zu is not None:
            return
        if not cockpit.BEWEGUNG or not self.isVisible():
            return self._weg()
        self._zu = 0.0
        if self.karte.isVisible() or self._bild is None:
            self._bild = self.karte.grab()
            self.karte.hide()
        self._zuletzt = time.monotonic()
        self._uhr.start()
        self.update()

    def _weg(self):
        self._zu = 1.0
        self._uhr.stop()
        self._f.removeEventFilter(self)
        self.hide()
        self.deleteLater()

    # ---- Bedienung ----------------------------------------------------
    def mousePressEvent(self, ev):
        ev.accept()
        if not self.karte.geometry().contains(ev.position().toPoint()):
            self.zu()

    def wheelEvent(self, ev):
        ev.accept()                         # nichts darunter rollt mit

    def keyPressEvent(self, ev):
        if ev.key() == Qt.Key_Escape:       # nur die Karte, nicht das Fenster
            ev.accept()
            return self.zu()
        super().keyPressEvent(ev)

    # ---- Bild ---------------------------------------------------------
    def paintEvent(self, ev):
        p = QPainter(self)
        da = (_weich(self._t / STRICH_S) if self._zu is None
              else 1.0 - min(1.0, self._zu / ZU_S))
        p.fillRect(self.rect(), _farbe(theme.BG, int(170 * da)))
        if self._bild is not None:
            self._karte_malen(p)
        p.end()

    def _karte_malen(self, p):
        r = QRectF(self.karte.geometry())
        ton = theme.AMBER if getattr(self.karte, "_amber", False) else theme.CYAN
        my = r.center().y()
        if self._zu is not None:            # zurueck in den Strich
            v = min(1.0, self._zu / ZU_S)
            auf, lang = 1.0 - _weich(v / 0.7), 1.0 - _weich((v - 0.6) / 0.4)
        else:
            auf = _weich((self._t - STRICH_S) / (AUF_S - STRICH_S))
            lang = _weich(self._t / STRICH_S)
        halb = max(1.0, r.height() / 2 * auf)
        frei = QRectF(r.left(), my - halb, r.width(), 2 * halb)
        p.save()
        p.setClipRect(frei)
        if auf > 0.0:
            p.drawPixmap(r.topLeft(), self._bild if self._zu is not None
                         else self._leer)
            if self._zu is None:
                self._zeilen_malen(p, r)
                self._strahl_malen(p, r, ton)
        p.restore()
        # die Kanten, zwischen denen sie aufgeht - am Anfang EIN Strich
        if auf < 1.0:
            kanten_malen(p, r, halb, lang, ton)

    def _zeilen_malen(self, p, r):
        """Jede Zeile kommt von links herein und wird dabei fest."""
        d = self._bild.devicePixelRatio()
        p.save()
        p.setClipRect(QRectF(self._feld).translated(r.topLeft()),
                      Qt.IntersectClip)
        for i, z in enumerate(self._zeilen):
            v = _weich((self._t - self._start(i)) / ZEILE_S)
            if v <= 0.0:
                break
            p.setOpacity(v)
            p.drawPixmap(QPointF(r.left() + z.x() - 42 * (1 - v),
                                 r.top() + z.y()), self._bild,
                         QRectF(z.x() * d, z.y() * d, z.width() * d,
                                z.height() * d))
        p.restore()

    def _strahl_malen(self, p, r, ton):
        """Der Strahl faehrt einmal von oben nach unten, dazu das feine
        Zeilenmuster eines Hologramms, das verblasst."""
        v = (self._t - STRICH_S) / (STRAHL_S - STRICH_S)
        if not 0.0 <= v <= 1.0:
            return
        rest = 1.0 - v
        muster = _farbe(ton, int(26 * rest))
        y = r.top()
        while y < r.bottom():
            p.fillRect(QRectF(r.left(), y, r.width(), 1), muster)
            y += 4
        y = r.top() + r.height() * v
        g = QLinearGradient(0, y - 70, 0, y)
        g.setColorAt(0, _farbe(ton, 0))
        g.setColorAt(1, _farbe(ton, int(64 * min(1.0, rest * 3))))
        p.fillRect(QRectF(r.left(), y - 70, r.width(), 70), g)
        p.fillRect(QRectF(r.left(), y, r.width(), 1.6),
                   _farbe(ton, int(200 * min(1.0, rest * 3))))
