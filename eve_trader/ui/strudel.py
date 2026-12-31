"""DAS SCHWARZE LOCH (emm1738): eine Liste wird geleert.

NUTZER 27.12.2026: "wenn ich clear list druecke egal wo, waere es toll wenn
die Items nicht einfach verschwinden auf einen schlag ... falls es moeglich
ist, die liste in eine art Strudel drehen lassen immer kleiner bis sie in
einem schwarzen Loch verschwinden".

Nur AUSSEHEN: vor dem Leeren wird ein Bild der sichtbaren Zeilen gemacht, die
Liste ist danach sofort leer, und das Bild dreht sich in Stuecken darueber
weg. Klicks gehen durch. Bei "Classic" passiert nichts davon.
"""

import math
import time

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import QWidget

from . import cockpit, theme
from .cockpit import _farbe
from .momente import schritt

DAUER_S = 1.9
STUECKE = 320                       # hoechstens so viele Teile
LOCH = 44                           # Radius in Bildpunkten


def lage(fern, x):
    """Ein Teil im Sog -> (Abstand 1..0, Drehung in rad, Groesse 1..0.06).
    `fern` 0..1: wie weit es vom Loch weg lag. Was nah liegt, geht zuerst;
    bei x = 1 ist alles weg."""
    start = 0.08 + 0.30 * fern
    u = max(0.0, min(1.0, (x - start) / (0.92 - start)))
    return (1.0 - u ** 1.7, 4.4 * u ** 1.5 * (1.25 - 0.5 * fern),
            1.0 - 0.94 * u ** 1.4)


class Strudel(QWidget):
    def __init__(self, tabelle, bild, hoch):
        super().__init__(tabelle)
        alt = getattr(tabelle, "_strudel", None)
        if alt is not None:
            alt.weg()
        tabelle._strudel = self
        getattr(tabelle, "_leerhinweis_stellen", lambda: None)()  # emm1761
        self._tab, self._bild = tabelle, bild
        self.lauf, self._zeilen = 0.0, None
        self._t0 = time.monotonic()
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.NoFocus)
        g = tabelle.viewport().geometry()
        self._los(g, QPointF(g.width() / 2, g.height() / 2), hoch)

    def _los(self, g, mitte, hoch, bild_r=None):
        """`bild_r`: wo das Bild in `g` liegt (sonst oben, ganze Breite)."""
        self.setGeometry(g)
        self._mitte = mitte
        links, oben, breit = ((bild_r.x(), bild_r.y(), bild_r.width())
                              if bild_r is not None else (0, 0, g.width()))
        k = max(30, math.ceil(math.sqrt(breit * hoch / STUECKE)))
        weit = (max(1.0, math.hypot(self._mitte.x(), self._mitte.y()))
                if bild_r is None else math.hypot(breit / 2, hoch / 2))
        self._teile = []
        for y in range(0, hoch, k):
            for x in range(0, breit, k):
                b, h = min(k, breit - x), min(k, hoch - y)
                dx = links + x + b / 2 - self._mitte.x()
                dy = oben + y + h / 2 - self._mitte.y()
                r = math.hypot(dx, dy)
                self._teile.append((x, y, b, h, r, math.atan2(dy, dx),
                                    r / weit))
        # aussen zuerst malen: was nah am Loch ist, liegt oben
        self._teile.sort(key=lambda z: -z[4])
        self.show()
        self.raise_()
        self._takt = QTimer(self)
        self._takt.setTimerType(Qt.PreciseTimer)
        self._takt.timeout.connect(self._weiter)
        self._takt.start(16)

    def _gefuellt(self):
        """Stehen schon wieder neue Zeilen da?"""
        n = self._tab.rowCount()
        if self._zeilen is None:
            self._zeilen = n
        return n > self._zeilen

    def weg(self):
        self._takt.stop()
        if getattr(self._tab, "_strudel", None) is self:
            self._tab._strudel = None
            getattr(self._tab, "_leerhinweis_stellen", lambda: None)()
        self.hide()
        self.deleteLater()

    def _weiter(self):
        jetzt = time.monotonic()
        dt, self._t0 = schritt(jetzt, self._t0), jetzt
        self.lauf += dt / DAUER_S
        # schon wieder gefuellt: die neuen Zeilen gehen vor
        if (self.lauf >= 1.0 or self._gefuellt() or not self.isVisible()
                or not cockpit.BEWEGUNG):
            return self.weg()
        self.update()

    def paintEvent(self, ev):
        x, m = min(1.0, self.lauf), self._mitte
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        d = self._bild.devicePixelRatio()
        auf = min(1.0, x / 0.16)
        zu = 1.0 if x < 0.88 else max(0.0, (1.0 - x) / 0.12)
        r = LOCH * (1 - (1 - auf) ** 3) * zu
        if r > 1:                               # Schein, drehende Scheibe
            g = QRadialGradient(m, r * 3.4)
            for wo, ton, a in ((0.0, theme.CYAN, 0), (0.29, theme.AMBER, 150),
                               (0.42, theme.CYAN, 80), (1.0, theme.CYAN, 0)):
                g.setColorAt(wo, _farbe(ton, a))
            p.setPen(Qt.NoPen)
            p.setBrush(g)
            p.drawEllipse(m, r * 3.4, r * 3.4)
        for a, b, w, h, weit, phi, fern in self._teile:
            ab, dreh, k = lage(fern, x)
            if ab <= 0.0:
                continue
            p.save()
            p.setOpacity(min(1.0, 0.25 + ab))
            p.translate(m.x() + weit * ab * math.cos(phi + dreh),
                        m.y() + weit * ab * math.sin(phi + dreh))
            p.rotate(math.degrees(dreh))
            p.scale(k, k)
            p.drawPixmap(QRectF(-w / 2, -h / 2, w, h), self._bild,
                         QRectF(a * d, b * d, w * d, h * d))
            p.restore()
        if r > 1:
            p.setBrush(_farbe(Qt.black))
            p.setPen(Qt.NoPen)
            p.drawEllipse(m, r, r)
            p.setBrush(Qt.NoBrush)
            f = QRectF(m.x() - r, m.y() - r, 2 * r, 2 * r)
            for ton, dick, ab, lang in ((theme.AMBER, 3.0, 0, 130),
                                        (theme.CYAN, 2.0, 180, 110)):
                p.setPen(QPen(_farbe(ton, 235), dick, Qt.SolidLine,
                              Qt.RoundCap))
                p.drawArc(f, int((ab - x * 1100) * 16), lang * 16)
        p.end()


def leeren(tabelle, tun):
    """`tun()` leert die Liste; das Bild der alten Zeilen faellt ins Loch.
    Das Leeren selbst geschieht immer und sofort."""
    bild, hoch = None, 0
    try:
        v = tabelle.viewport()
        n = tabelle.rowCount()
        if (cockpit.BEWEGUNG and n and tabelle.isVisible()
                and v.width() >= 200 and v.height() >= 120):
            unten = tabelle.rowViewportPosition(n - 1) + tabelle.rowHeight(
                n - 1)
            hoch = min(v.height(), max(0, unten))
            bild = v.grab() if hoch >= 10 else None
    finally:
        aus = tun()
    if bild is not None and tabelle.rowCount() < n:
        Strudel(tabelle, bild, hoch)
    return aus


class KartenStrudel(Strudel):
    """Eine einzelne Karte faellt in ihr eigenes Loch (emm1775, Nutzer
    28.12.2026: "loesche ich Baupläne soll das animatet schwarze Loch wieder
    den Bauplan aufsaugen"). Die Liste darunter ist sofort nachgerueckt."""

    def __init__(self, auf, bild, r, rahmen):
        QWidget.__init__(self, auf)
        self._tab, self._bild = auf, bild
        self.lauf, self._t0 = 0.0, time.monotonic()
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.NoFocus)
        # ueber die ganze Liste: eine breite Karte dreht sich weit aus
        b = r.translated(-rahmen.topLeft())
        self._los(rahmen, QPointF(b.x() + b.width() / 2,
                                  b.y() + b.height() / 2), b.height(), b)

    def _gefuellt(self):
        return False


def karte(sicht, karte_w, auf):
    """Vor dem Loeschen rufen. -> der Strudel oder None (nichts zu sehen).
    `sicht` ist der Ausschnitt der Liste (darueber hinaus wird nicht gemalt),
    `auf` das Fenster, das die Liste UEBERLEBT: beim Loeschen wird die ganze
    Liste neu gebaut - ein Loch darin verschwaende sofort mit ihr."""
    try:
        if (not cockpit.BEWEGUNG or sicht is None or karte_w is None
                or auf is None or not karte_w.isVisible()):
            return None
        r = karte_w.visibleRegion().boundingRect()
        if r.width() < 100 or r.height() < 20:
            return None
        return KartenStrudel(
            auf, karte_w.grab(r),
            r.translated(karte_w.mapTo(auf, QPoint(0, 0))),
            QRect(sicht.mapTo(auf, QPoint(0, 0)), sicht.size()))
    except RuntimeError:                    # die Karte gibt es nicht mehr
        return None
