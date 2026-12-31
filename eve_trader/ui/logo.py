"""DAS LOGO IN DER SEITENLEISTE (emm1717): gezeichnet und in Bewegung.

NUTZER 27.12.2026: "du siehst ja das MoMa Logo, es ist ein Kreis, in der
Mitte steht EVE MoMa und links und rechts so blaue Kerzen-Symbole, das waere
geil wenn diese animiert werden beim Starten, wie so Marktkerzen" und "du
kannst das Logo auch gerne etwas modernisieren, SciFi anpassen".

Der Schriftzug kommt weiter aus seiner Vorlage `assets/logo.png`, Kreis und
Kerzen werden gezeichnet. Fehlt die Datei oder steht das Aussehen auf
"Classic", steht hier das Bild wie bisher. Taskleiste und EXE behalten das
Bild (`icons.logo_icon`).

Beim Start zappeln die Kerzen wie ein Kurs (steigt = gruen, faellt = rot)
und rasten in der Form des Logos ein. Solange der Markt-Scan laeuft, tun sie
dasselbe - gerechnet wird hier nichts.
"""

import math
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (QColor, QImage, QLinearGradient, QPainter,
                           QPainterPath, QPen, QPixmap, QPolygonF,
                           QRadialGradient)
from PySide6.QtWidgets import QLabel

from . import cockpit, theme

# Alle Masse in 1000steln der Kantenlaenge, linke Seite; rechts gespiegelt.
UNTEN = 686
KERZEN = (
    (((60, 470), (103, 430), (103, UNTEN), (60, UNTEN)), "LOGO_TIEF"),
    (((109, 223), (165, 258), (165, UNTEN), (109, UNTEN)), "LOGO_HELL"),
    (((178, 267), (232, 310), (232, UNTEN), (213, UNTEN), (213, 366),
      (178, 325)), "LOGO_HELL"),
    (((238, 313), (252, 324), (252, UNTEN), (238, UNTEN)), "LOGO_HELL"),
)
SCHRIFTZUG = (262, 268, 476, 380)           # im Bild: x, y, breit, hoch
TAKT_MS = 33
START_S = 2.6                               # so lange laeuft der Start


def kurs(nr, t):
    """(Hoehe 0..1, Richtung -1..1) der Kerze `nr` zur Zeit `t`. Jede hat
    ihren eigenen Lauf, sonst wippten alle im Gleichschritt."""
    a, b, p = 3.1 + 0.83 * (nr % 5), 7.3 + 1.21 * (nr % 3), nr * 1.9
    w = 0.62 * math.sin(a * t + p) + 0.38 * math.sin(b * t + 2.3 * p)
    v = 0.62 * a * math.cos(a * t + p) + 0.38 * b * math.cos(b * t + 2.3 * p)
    return 0.5 + 0.5 * w, max(-1.0, min(1.0, v / 2.2))


def _misch(a, b, anteil):
    a, b = QColor(a), QColor(b)
    return QColor(*(int(x + (y - x) * anteil) for x, y in zip(
        (a.red(), a.green(), a.blue()), (b.red(), b.green(), b.blue()))))


def schriftzug():
    """Der Schriftzug aus der Bilddatei; None = Datei fehlt."""
    bild = QImage(theme.asset_pfad("logo.png"))
    if bild.isNull():
        return None
    k = bild.width() / 1000.0
    x, y, b, h = SCHRIFTZUG
    return bild.copy(int(x * k), int(y * k), int(b * k), int(h * k))


def grund_bild(kante, schrift=None):
    """Scheibe, Waben, Skala und Schriftzug - alles, was steht - als `QImage`
    mit `kante` Bildpunkten. Darf auch ausserhalb des Hauptfadens laufen
    (`start_bild`, emm1825)."""
    schrift = schriftzug() if schrift is None else schrift
    bild = QImage(int(kante), int(kante), QImage.Format_ARGB32_Premultiplied)
    bild.fill(0)
    p = QPainter(bild)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.scale(kante / 1000.0, kante / 1000.0)
    mitte = QPointF(500, 500)
    hell, tief = QColor(theme.LOGO_HELL), QColor(theme.LOGO_TIEF)
    # Scheibe: am Rand heller, die Mitte bleibt dunkel fuer die Schrift
    gr = QRadialGradient(mitte, 480)
    gr.setColorAt(0, QColor(theme.LOGO_GRUND))
    gr.setColorAt(0.62, QColor(theme.LOGO_GRUND))
    gr.setColorAt(1, _misch(theme.LOGO_GRUND, tief, 0.42))
    p.setPen(Qt.NoPen)
    p.setBrush(gr)
    p.drawEllipse(mitte, 478, 478)
    # Waben, nur oben und unten und zum Rand hin
    rund = QPainterPath()
    rund.addEllipse(mitte, 470, 470)
    p.save()
    p.setClipPath(rund)
    p.setBrush(Qt.NoBrush)
    r = 46
    for j in range(-1, 15):
        for i in range(-1, 14):
            x = i * r * 1.732 + (r * 0.866 if j % 2 else 0)
            y = j * r * 1.5
            nah = abs(y - 500) / 470.0
            if nah < 0.42:
                continue
            p.setPen(QPen(cockpit._farbe(hell, 70 * (nah - 0.40) / 0.6),
                          3))
            p.drawPolygon(QPolygonF([QPointF(
                x + r * math.sin(math.radians(60 * n)),
                y + r * math.cos(math.radians(60 * n)))
                for n in range(6)]))
    p.restore()
    # Skala innen am Ring
    for n in range(72):
        a = math.radians(n * 5)
        lang = 20 if n % 6 == 0 else 10
        p.setPen(QPen(cockpit._farbe(hell, 200 if n % 6 == 0 else 95), 4))
        p.drawLine(QPointF(500 + math.sin(a) * 458,
                           500 - math.cos(a) * 458),
                   QPointF(500 + math.sin(a) * (458 - lang),
                           500 - math.cos(a) * (458 - lang)))
    # der Ring: Schein, Grundkreis, vier helle Boegen
    ring = QRectF(500 - 482, 500 - 482, 964, 964)
    p.setBrush(Qt.NoBrush)
    for breit, alpha in ((30, 26), (18, 48)):
        p.setPen(QPen(cockpit._farbe(hell, alpha), breit))
        p.drawEllipse(ring)
    p.setPen(QPen(tief, 9))
    p.drawEllipse(ring)
    for start, lang in ((58, 64), (238, 64), (-14, 28), (166, 28)):
        p.setPen(QPen(hell, 13, Qt.SolidLine, Qt.FlatCap))
        p.drawArc(ring, start * 16, lang * 16)
    # Der Schriftzug: "Lighten" nimmt nur, was heller ist als die
    # Scheibe - so bleibt um die Buchstaben kein Kasten stehen.
    p.setCompositionMode(QPainter.CompositionMode_Lighten)
    # Erst glatt auf die Zielgroesse, dann 1:1 - sonst wird die kleine
    # Zeile "MOTOR MARKET" unleserlich.
    x, y, b, h = SCHRIFTZUG
    k = kante / 1000.0
    p.resetTransform()
    s = schrift.scaled(int(round(b * k)), int(round(h * k)),
                               Qt.IgnoreAspectRatio,
                               Qt.SmoothTransformation)
    p.drawImage(int(round(x * k)), int(round(y * k)), s)
    p.end()
    return bild


class LogoSchild(QLabel):
    """Ein `QLabel` mit dem Logo-Bild darin (Groesse, Tooltip und Rueckfall
    wie bisher), das im neuen Look selbst malt."""

    def __init__(self):
        super().__init__()
        self._wild = 0.0                    # 1 = Kurs, 0 = Logo in Ruhe
        self._zeit = 0.0
        self._t0 = self._zuletzt = None
        self._scan = False
        self._grund = self._schrift = None
        self._schon = False
        self._takt = QTimer(self)
        self._takt.setInterval(TAKT_MS)
        self._takt.timeout.connect(self._weiter)

    # -- Bewegung
    def start(self):
        """Die Kerzen beim Oeffnen von Eve MoMa."""
        if not cockpit.BEWEGUNG or not self._vorlage():
            return False
        self._t0 = time.monotonic()
        self._wild = 1.0
        self._takt.start()
        return True

    def scan(self, an):
        """Der Markt-Scan laeuft (oder ist fertig)."""
        self._scan = bool(an) and cockpit.BEWEGUNG
        if self._scan and not self._takt.isActive():
            self._zuletzt = None
            self._takt.start()

    def _weiter(self):
        jetzt = time.monotonic()
        dt = min(0.1, jetzt - (self._zuletzt or jetzt))
        self._zuletzt = jetzt
        self._zeit += dt
        if self._t0 is not None:
            rest = 1.0 - (jetzt - self._t0) / START_S
            if rest <= 0:
                self._t0 = None
            ziel = 1.0 if rest > 0.35 else 0.0
        else:
            ziel = 0.6 if self._scan else 0.0
        self._wild += (ziel - self._wild) * min(1.0, dt * 5.0)
        if ziel == 0.0 and self._wild < 0.006 and self._t0 is None:
            self._wild = 0.0
            self._takt.stop()
        if self.isVisible():
            self.update()

    def showEvent(self, ev):
        super().showEvent(ev)
        if not self._schon:
            self._schon = True
            from . import start_bild                        # emm1825
            start_bild.wenn_weg(self.start)

    def stil_neu(self):
        """Das Aussehen wurde umgestellt (`cockpit.neu_zeichnen`)."""
        self._takt.stop()
        self._wild, self._t0, self._scan = 0.0, None, False
        self._grund = None
        self.update()

    # -- Malen
    def _vorlage(self):
        """Der Schriftzug aus der Bilddatei; None = Datei fehlt."""
        if self._schrift is None:
            self._schrift = schriftzug()
        return self._schrift

    def _feld(self):
        g = min(self.width(), self.height(), self.pixmap().width() or 9999)
        return QRectF((self.width() - g) / 2, (self.height() - g) / 2, g, g)

    def _grund_malen(self, g):
        d = self.devicePixelRatioF()
        pm = QPixmap.fromImage(grund_bild(g * d, self._vorlage()))
        pm.setDevicePixelRatio(d)
        self._grund = (g, d, pm)

    def _kerze(self, p, punkte, name, nr, spiegeln):
        wild = self._wild
        hoch, richtung = kurs(nr, self._zeit)
        oben = min(y for _x, y in punkte)
        ganz = UNTEN - oben
        ab = wild * (1.0 - hoch) * 0.62 * ganz          # Spitze sinkt
        auf = wild * (0.10 + 0.22 * kurs(nr + 11, self._zeit)[0]) * ganz
        pts = [(1000 - x if spiegeln else x,
                y + ab if y < 600 else y - auf) for x, y in punkte]
        kurven = theme.GREEN if richtung >= 0 else theme.RED
        ton = _misch(getattr(theme, name), kurven,
                     wild * min(1.0, abs(richtung) * 1.8) * 0.92)
        # der Docht: in Ruhe kurz, im Kurs lang
        xm = sum(pts[i][0] for i in (0, 1)) / 2.0
        breit = abs(pts[0][0] - pts[1][0])
        spitze = min(y for _x, y in pts)
        fuss = max(y for _x, y in pts)
        p.setPen(QPen(cockpit._farbe(ton, 235), 7, Qt.SolidLine, Qt.FlatCap))
        if breit > 30:
            p.drawLine(QPointF(xm, spitze + 40),
                       QPointF(xm, spitze - 14 - wild * 46))
        xu = (pts[2][0] + pts[3][0]) / 2.0
        p.drawLine(QPointF(xu, fuss - 4), QPointF(xu, fuss + 26 + wild * 34))
        weg = QPainterPath()
        weg.addPolygon(QPolygonF([QPointF(x, y) for x, y in pts]))
        weg.closeSubpath()
        for b, alpha in ((26, 26), (13, 46)):
            p.strokePath(weg, QPen(cockpit._farbe(ton, alpha), b,
                                   Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        g = QLinearGradient(0, spitze, 0, fuss)
        g.setColorAt(0, _misch(ton, theme.LOGO_KERN_WEISS, 0.24))
        g.setColorAt(0.35, ton)
        g.setColorAt(1, _misch(ton, theme.LOGO_GRUND, 0.55))
        p.fillPath(weg, g)

    def paintEvent(self, ev):
        if cockpit.KLASSISCH or self._vorlage() is None:
            super().paintEvent(ev)
            return
        r = self._feld()
        if self._grund is None or self._grund[:2] != (
                r.width(), self.devicePixelRatioF()):
            self._grund_malen(r.width())
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.drawPixmap(r.topLeft(), self._grund[2])
        p.translate(r.topLeft())
        p.scale(r.width() / 1000.0, r.width() / 1000.0)
        for nr, (punkte, name) in enumerate(KERZEN):
            for seite in (False, True):
                self._kerze(p, punkte, name, nr + (4 if seite else 0), seite)
        p.end()
