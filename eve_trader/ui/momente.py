"""BEWEGTE MOMENTE (emm1717): Start, Markt-Scan, Plan fertig.

NUTZER 27.12.2026 auf fuenf Vorschlaege: "ja ich finde alle Ideen gut, die
kann man bauen". Dazu frueher: Bewegung nur links und rechts, nie in der
Liste in der Mitte. Eine Ausnahme hat er selbst bestellt: der Holo-Scan beim
Laden (`holo.py`, emm1721).

Nur AUSSEHEN - hier wird nichts gerechnet und nichts gespeichert:
  * `Schimmer`  - Licht auf den Waben der Seitenleisten: eine Welle aus der
                  Mitte (Start) oder ein Radarstrahl (Markt-Scan);
  * `Schleier`  - die Karten rechts erscheinen beim Start nacheinander;
  * `PlanGeist` - das Bild einer Plan-Karte: gruener Rahmen bei "Done",
                  Gleiten ins Archiv bei "Archive";
  * `Flug`      - Zeilen einer Liste werden in einen Knopf der linken Leiste
                  gesogen, der dann aufblinkt (emm1731).

Steht das Aussehen auf "Classic", passiert nichts davon. Alles raeumt sich
selbst weg; das Fenster bleibt die ganze Zeit bedienbar.
"""

import math
import time

from PySide6.QtCore import (QModelIndex, QObject, QPersistentModelIndex,
                            QPoint, QPointF, QRect, QRectF, Qt, QTimer)
from PySide6.QtGui import (QColor, QConicalGradient, QLinearGradient, QPainter, QPen, QPixmap,
                           QRadialGradient)
from PySide6.QtWidgets import QWidget

from . import cockpit, theme

SCHWEIF = 0.22                      # Laenge des Strahls als Teil des Kreises
UMLAUF_S = 5.0                      # eine Runde des Strahls
WELLE_S = 1.5                       # die Welle beim Start


SPRUNG_S = 0.1                      # laenger war das Fenster beschaeftigt


def schritt(jetzt, zuletzt):
    """Um wie viel eine Bewegung weitergeht (emm1718). War das Fenster
    beschaeftigt, geht sie dort WEITER, wo sie stand - NUTZER 27.12.2026:
    die Karten "sind dann ploetzlich da"."""
    return max(0.0, min(SPRUNG_S, jetzt - zuletzt))


class Schimmer(QObject):
    """Haengt am Hauptfenster (`fenster._schimmer`). Gemalt wird in den
    Leisten und Karten selbst (`malen`, gerufen aus `cockpit`), damit Text
    und Knoepfe immer darueber liegen."""

    def __init__(self, fenster):
        super().__init__(fenster)
        self._f = fenster
        self.art = ""               # "" / "welle" / "strahl"
        self.stand = 0.0            # Welle 0..1, Strahl: Runde 0..1
        self._t0 = 0.0              # der letzte Schritt
        self._weg = 0.0             # gelaufene Sekunden
        self._laeuft = None         # Frage: laeuft der Scan noch?
        self._hell = {}
        self._gemerkt = None        # (Zeit, Leisten des Fensters)
        self._takt = QTimer(self)
        self._takt.timeout.connect(self._weiter)

    def welle(self):
        """Einmal von der Mitte nach aussen."""
        return self._los("welle", 25)

    def strahl(self, laeuft):
        """Drehen, solange `laeuft()` wahr ist."""
        self._laeuft = laeuft
        if self.art == "welle":     # Scan beim Start: erst die Welle fertig
            return True
        return self._los("strahl", 70)

    def _los(self, art, takt):
        if not cockpit.BEWEGUNG or not self._f.isVisible():
            return False
        self._gemerkt = None
        if self.art != art:
            self.art, self._weg, self.stand = art, 0.0, 0.0
            self._t0 = time.monotonic()
        self._takt.start(takt)
        return True

    def _weiter(self):
        jetzt = time.monotonic()
        self._weg += schritt(jetzt, self._t0)
        self._t0, weg = jetzt, self._weg
        fertig = not cockpit.BEWEGUNG
        if self.art == "welle":
            self.stand = weg / WELLE_S
            fertig = fertig or self.stand >= 1.0
        else:
            self.stand = (weg / UMLAUF_S) % 1.0
            fertig = fertig or not self._laeuft()
        if fertig and self.art == "welle" and self._laeuft and self._laeuft():
            self.art = ""
            if self._los("strahl", 70):
                return
        if fertig:
            self.art, self._laeuft = "", None
            self._takt.stop()
            self._hell.clear()
        elif self._f.isMinimized():
            return
        for w in self.flaechen():
            if fertig or self._trifft(w):
                w.update()

    def flaechen(self):
        """Was gerade links und rechts zu sehen ist."""
        if self._gemerkt is None or time.monotonic() - self._gemerkt[0] > 1:
            # das Suchen im ganzen Fenster kostet 4 ms - einmal je Sekunde
            self._gemerkt = (time.monotonic(),
                             self._f.findChildren(cockpit.WabenRahmen))
        try:
            aus = [w for w in self._gemerkt[1]
                   if w._ort == "mitte" and w.isVisible()
                   and w.height() > 200]
        except RuntimeError:                    # gibt es nicht mehr
            self._gemerkt, aus = None, []
        schirm = getattr(self._f, "_overlay", None)
        if (schirm is not None and schirm.isVisible()
                and getattr(schirm, "loch", None) is None):
            return [schirm]         # liegt ueber allem
        return aus

    def _mitte(self, w):
        """Die Fenstermitte in den Koordinaten von `w`."""
        o = w.mapTo(self._f, QPoint(0, 0))
        return QPointF(self._f.width() / 2 - o.x(),
                       self._f.height() / 2 - o.y())

    def _trifft(self, w):
        """Ist vom Strahl hier etwas zu sehen? Sonst waere jedes Neumalen
        umsonst."""
        if self.art != "strahl":
            return True
        m = self._mitte(w)
        if 0 <= m.x() <= w.width():
            return True
        seite = 180.0 if m.x() > w.width() else 0.0
        nah = min(abs(m.x()), abs(m.x() - w.width())) or 1.0
        halb = math.degrees(math.atan2(max(abs(m.y()),
                                           abs(w.height() - m.y())), nah))
        # Winkel des Strahls, im Uhrzeigersinn ab rechts
        d = (self.stand * 360.0 - seite + 540.0) % 360.0 - 180.0
        return -halb - 14 <= d <= halb + SCHWEIF * 360.0 + 14

    def _kachel(self, dpr):
        """Das Wabenmuster, kraeftig (die Leisten tragen es blass)."""
        schluessel = (theme.CYAN, dpr)
        pm = self._hell.get(schluessel)
        if pm is None:
            blass = cockpit._kachel(dpr)
            pm = QPixmap(blass.size())
            pm.setDevicePixelRatio(blass.devicePixelRatio())
            pm.fill(Qt.transparent)
            p = QPainter(pm)
            for _i in range(14):
                p.drawPixmap(0, 0, blass)
            p.end()
            self._hell = {schluessel: pm}
        return pm

    def malen(self, p, w, staerke=1.0, feld=None):
        """Das Licht auf die Flaeche `w` legen (oder nur auf `feld`)."""
        r = QRect(feld) if feld is not None else w.rect()
        if not self.art or cockpit.KLASSISCH or r.isEmpty():
            return
        d = w.devicePixelRatioF()
        ganz = QRectF(0, 0, r.width(), r.height())
        lage = cockpit.waben_lage(w) + QPointF(r.topLeft())
        bild = QPixmap(int(r.width() * d), int(r.height() * d))
        bild.setDevicePixelRatio(d)
        bild.fill(Qt.transparent)
        q = QPainter(bild)
        q.drawTiledPixmap(ganz, self._kachel(d), lage)
        q.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        q.fillRect(ganz, self._maske(self._mitte(w) - QPointF(r.topLeft())))
        q.end()
        p.save()
        p.setOpacity(p.opacity() * staerke)
        p.drawPixmap(r.topLeft(), bild)
        p.restore()

    def _maske(self, m):
        weiss, leer = QColor(255, 255, 255), QColor(255, 255, 255, 0)
        if self.art == "strahl":
            g = QConicalGradient(m, -self.stand * 360.0)
            g.setColorAt(0.0, weiss)
            g.setColorAt(SCHWEIF * 0.4, QColor(255, 255, 255, 95))
            g.setColorAt(SCHWEIF, leer)
            g.setColorAt(0.985, leer)
            g.setColorAt(1.0, weiss)
            return g
        weit = math.hypot(self._f.width(), self._f.height()) / 2.0 + 240.0
        g = QRadialGradient(m, weit)
        x = self.stand * 1.12
        blass = QColor(255, 255, 255, int(235 * min(1.0, (1.02 - self.stand)
                                                    * 3.0)) if self.stand < 1
                       else 0)
        for ort, ton in ((x - 0.20, leer), (x - 0.03, blass), (x + 0.015, leer)):
            if 0.0 < ort < 1.0:
                g.setColorAt(ort, ton)
        g.setColorAt(0.0, leer)
        g.setColorAt(1.0, leer)
        return g


def schimmer(fenster):
    s = getattr(fenster, "_schimmer", None)
    if s is None:
        s = fenster._schimmer = Schimmer(fenster)
    return s


class Schleier(QWidget):
    """Deckt eine Karte zu und wird durchsichtig. Klicks gehen durch."""

    DAUER = 420

    def __init__(self, karte, warten):
        super().__init__(karte)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self._warten, self._dicht, self._weg = warten / 1000.0, 1.0, 0.0
        self._t0 = time.monotonic()
        self.setGeometry(karte.rect())
        self.raise_()
        self.show()
        self._takt = QTimer(self)
        self._takt.timeout.connect(self._schritt)
        self._takt.start(25)

    def _schritt(self):
        jetzt = time.monotonic()
        self._weg += schritt(jetzt, self._t0)
        self._t0 = jetzt
        x = (self._weg - self._warten) * 1000.0 / self.DAUER
        if x >= 1.0 or not cockpit.BEWEGUNG:
            self._takt.stop()
            self.hide()
            self.deleteLater()
            return
        if self.size() != self.parentWidget().size():
            self.setGeometry(self.parentWidget().rect())
        if x > 0:                           # vorher aendert sich nichts
            self._dicht = 1.0 - x
            self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        ton = QColor(cockpit._abgedunkelt(
            theme.PANEL2, 0.05 if theme.THEME_HELL else 0.5))
        ton.setAlpha(int(255 * self._dicht))
        p.fillRect(self.rect(), ton)
        p.end()


def start(fenster):
    """Die Startsequenz: Welle durch die Waben, Karten nacheinander. Das
    Logo faengt selbst an (`logo.LogoSchild`)."""
    if not cockpit.BEWEGUNG or not fenster.isVisible():
        return 0
    schimmer(fenster).welle()
    seite = fenster.tabs.currentWidget()
    karten = [k for k in seite.findChildren(cockpit.HoloKarte)
              if k.isVisible()]
    karten.sort(key=lambda k: (k.mapTo(fenster, QPoint(0, 0)).y()))
    for i, k in enumerate(karten):
        Schleier(k, 260 + 130 * i)
    return len(karten)


class PlanGeist(QWidget):
    """Das Bild einer Plan-Karte ueber dem Fenster. Die Karte selbst wird
    sofort umgebaut - der Geist zeigt nur, was mit ihr geschah. Er faengt
    Klicks ab: sonst traefe ein schneller Klick die Karte, die darunter
    nachgerueckt ist."""

    RING_MS, WEG_MS = 850, 480

    def __init__(self, fenster, karte, sicht):
        super().__init__(fenster)
        self._bild = karte.grab()
        ort = karte.mapTo(fenster, QPoint(0, 0))
        self._karte = QRect(ort, karte.size())
        rahmen = (QRect(sicht.mapTo(fenster, QPoint(0, 0)), sicht.size())
                  if sicht is not None else fenster.rect())
        self._rahmen = rahmen
        self._ziel, self._nach = None, None
        self._ring, self._weg = 0.0, 0.0
        self._mit_ring = False
        self._uhr = None
        self.setGeometry(self._karte.intersected(rahmen))

    def fertig(self, ziel):
        """"Done": der Rahmen schliesst sich, dann geht der Geist zu seiner
        Karte (`ziel()` -> Widget oder None)."""
        self._mit_ring, self._ziel = True, ziel
        self._anfangen(self.RING_MS + self.WEG_MS)

    def _anfangen(self, ms):
        self._ganz = ms
        self.raise_()
        self.show()
        self._uhr = cockpit._lauf(self, self._schritt, ms)
        self._uhr.setEasingCurve(cockpit.QEasingCurve.Linear)
        self._uhr.finished.connect(self.deleteLater)
        self._uhr.start()

    def _schritt(self, v):
        t = float(v) * self._ganz
        ring = self.RING_MS if self._mit_ring else 0
        self._ring = min(1.0, t / ring) if ring else 0.0
        x = max(0.0, (t - ring) / self.WEG_MS)
        if x > 0:
            if self._nach is None:
                self._nach = self._wohin()
            self._weg = x * x * (3 - 2 * x)
            a, b = self._karte, self._nach
            w = self._weg
            self.setGeometry(QRect(
                int(a.x() + (b.x() - a.x()) * w),
                int(a.y() + (b.y() - a.y()) * w),
                max(8, int(a.width() + (b.width() - a.width()) * w)),
                max(8, int(a.height() + (b.height() - a.height()) * w))))
        self.update()

    def _wohin(self):
        try:
            z = self._ziel() if self._ziel is not None else None
            if z is None:
                return self._karte
            r = QRect(z.mapTo(self.parentWidget(), QPoint(0, 0)), z.size())
        except RuntimeError:                # die Karte gibt es nicht mehr
            return self._karte
        if self._mit_ring:                  # nicht ueber die Liste hinaus
            r.moveTop(max(self._rahmen.top(),
                          min(r.top(), self._rahmen.bottom() - 24)))
        return r

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.setOpacity(1.0 - 0.9 * self._weg)
        if self._weg > 0:
            p.drawPixmap(QRectF(self.rect()), self._bild,
                         QRectF(self._bild.rect()))
            r = QRectF(self.rect())
        else:                               # nur der sichtbare Teil
            ab = self._karte.topLeft() - self.pos()
            p.drawPixmap(ab, self._bild)
            r = QRectF(QPointF(ab), QRectF(self._karte).size())
        r = r.adjusted(3, 3, -3, -3)
        gruen = theme.GREEN_BRIGHT
        if self._mit_ring:
            um = 2 * (r.width() + r.height())
            x = 1 - (1 - self._ring) ** 2
            for breit, alpha in ((11, 34), (6, 80), (2.6, 255)):
                s = QPen(cockpit._farbe(gruen, alpha), breit)
                s.setCapStyle(Qt.FlatCap)
                s.setDashPattern([max(0.01, um * x / breit), um / breit])
                p.setPen(s)
                p.drawRect(r)
        else:
            p.setPen(QPen(cockpit._farbe(theme.AMBER, 230), 2))
            p.drawRect(r)
        p.end()


def plan_geist(fenster, karte, sicht=None):
    """Der Geist einer Karte - None, wenn es nichts zu zeigen gibt."""
    try:
        if (not cockpit.BEWEGUNG or karte is None or not karte.isVisible()
                or not fenster.isVisible()
                or karte.visibleRegion().isEmpty()):
            return None
        return PlanGeist(fenster, karte, sicht)
    except RuntimeError:
        return None


class Blinken(QWidget):
    """Zweimaliges Aufleuchten ueber einem gewoehnlichen Knopf (emm1775) -
    dasselbe wie `NavKnopf.blinken`."""

    def __init__(self, knopf, ton):
        super().__init__(knopf)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setGeometry(knopf.rect())
        self._ton, self._puls = ton, 0.0
        self._uhr = cockpit._lauf(self, self._schritt, 900)
        self._uhr.setEasingCurve(cockpit.QEasingCurve.Linear)
        self._uhr.finished.connect(self.deleteLater)
        self.show()
        self._uhr.start()

    def _schritt(self, v):
        self._puls = math.sin(2 * math.pi * float(v)) ** 2
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        r = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5)
        p.fillRect(r, cockpit._farbe(self._ton, 120 * self._puls))
        p.setPen(QPen(cockpit._farbe(self._ton, 255 * self._puls), 2))
        p.drawRect(r)
        p.end()


def blinken(knopf, ton):
    if hasattr(knopf, "blinken"):
        knopf.blinken(ton)
    elif knopf.isVisible():
        Blinken(knopf, ton)


class Flug(QWidget):
    """Das Bild einer Zeile, das in den Knopf gesogen wird. NUTZER
    27.12.2026: "koennen wir die items animated links in die shoppingliste
    saugen lassen und die shopping List ein-zweimal blinken lassen, damit das
    ganze etwas leben bekommt". Klicks gehen durch.

    ERST DAS LETZTE ITEM LAESST DEN KNOPF BLINKEN (emm1735, Nutzer
    27.12.2026: "die Sell Liste oder shopping Liste soll erst blinken wenn
    das letzte item hineingesaugt wurde, ansonsten sieht man den effekt
    nicht"). Vorher war es das erste - die naechsten flogen ins Blinken."""

    WEG_MS, ABSTAND_MS = 620, 70

    def __init__(self, fenster, bild, ort, knopf, ton, warten=0):
        super().__init__(fenster)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self._bild, self._ton, self._warten = bild, ton, warten
        self._knopf, self._da = knopf, False
        self._gross = bild.deviceIndependentSize()
        self._von = QPointF(ort)
        z = knopf.mapTo(fenster, QPoint(0, 0))
        self._nach = QPointF(z.x() + min(40, knopf.width() / 2),
                             z.y() + knopf.height() / 2)
        self._x = 0.0
        self._legen()
        self._uhr = cockpit._lauf(self, self._schritt, warten + self.WEG_MS)
        self._uhr.setEasingCurve(cockpit.QEasingCurve.Linear)
        self._uhr.finished.connect(self._angekommen)
        self._uhr.start()

    def _legen(self):
        x = self._x ** 2.2                      # erst zoegernd, dann Sog
        k = 1.0 - 0.8 * x
        w, h = self._gross.width() * k, max(5.0, self._gross.height() * k)
        a = QPointF(self._von.x() + self._gross.width() / 2,
                    self._von.y() + self._gross.height() / 2)
        b = self._nach                          # im Bogen von oben hinein
        m = QPointF((a.x() + b.x()) / 2, min(a.y(), b.y()) - 40)
        cx = (1 - x) ** 2 * a.x() + 2 * x * (1 - x) * m.x() + x * x * b.x()
        cy = (1 - x) ** 2 * a.y() + 2 * x * (1 - x) * m.y() + x * x * b.y()
        self.setGeometry(int(cx - w / 2), int(cy - h / 2),
                         max(6, int(w)), max(5, int(h)))

    def _schritt(self, v):
        t = float(v) * (self._warten + self.WEG_MS) - self._warten
        self._x = min(1.0, max(0.0, t / self.WEG_MS))
        if t > 0:
            if not self.isVisible():
                self.show()
                self.raise_()
            self._legen()
            self.update()

    def _angekommen(self):
        self._da = True
        self.hide()
        self.deleteLater()
        if not unterwegs(self.parentWidget(), self._knopf):
            blinken(self._knopf, self._ton)

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.setOpacity(1.0 - 0.6 * self._x)
        r = QRectF(self.rect())
        p.drawPixmap(r, self._bild, QRectF(self._bild.rect()))
        p.fillRect(r, cockpit._farbe(self._ton, 26 + 60 * self._x))
        p.setPen(QPen(cockpit._farbe(self._ton, 235), 1.6))
        p.drawRect(r.adjusted(1, 1, -1, -1))
        p.end()


class StufenLicht(QWidget):
    """ETAPPE FERTIG (emm1874, Nutzer 30.12.2026 am Entwurf: "5 etappe fertig
    im Bauplan gefaellt mir"): die fertige Stufe des Run planners fuellt sich
    gruen, ein Licht laeuft hinunter zur naechsten offenen, die leuchtet
    zweimal in ihrer Farbe - "hier geht es weiter".

    Nur ein BILD ueber dem Baum, Klicks gehen durch. Die Orte werden bei
    jedem Bild neu gelesen (Rollen, Klappen); baut sich der Baum neu auf,
    ist es sofort zu Ende."""

    DAUER_MS = 2200
    LOS, DA = 0.28, 0.58                # Licht faehrt ab / kommt an

    def __init__(self, baum, start, ziel, ton):
        v = baum.viewport()
        super().__init__(v)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setGeometry(v.rect())
        self._baum, self._ton, self.x = baum, ton, 0.0
        self._a = QPersistentModelIndex(start)
        self._b = QPersistentModelIndex(ziel) if ziel is not None else None
        self._uhr = cockpit._lauf(self, self._schritt, self.DAUER_MS)
        self._uhr.setEasingCurve(cockpit.QEasingCurve.Linear)
        self._uhr.finished.connect(self.deleteLater)
        self.show()
        self.raise_()
        self._uhr.start()

    def _schritt(self, v):
        if not self._a.isValid() or (self._b and not self._b.isValid()):
            self._uhr.stop()
            self.hide()
            self.deleteLater()
            return
        self.x = float(v)
        self.setGeometry(self._baum.viewport().rect())
        self.update()

    def _zeile(self, i):
        r = self._baum.visualRect(QModelIndex(i))
        return QRectF(0, r.top(), self.width(), r.height())

    def _fuellen(self, p, r, ton, staerke):
        p.fillRect(r, cockpit._farbe(ton, 105 * staerke))
        p.setPen(QPen(cockpit._farbe(ton, 255 * staerke), 2))
        p.drawRect(r.adjusted(1, 1, -1, -1))

    def paintEvent(self, ev):
        if not self._a.isValid() or (self._b and not self._b.isValid()):
            return
        p = QPainter(self)
        a, x = self._zeile(self._a), self.x
        if x < self.DA:                          # 1: die fertige Stufe
            k = min(1.0, x / self.LOS)
            hell = 1.0 - max(0.0, (x - self.LOS) / (self.DA - self.LOS))
            r = QRectF(a.x(), a.y(), a.width() * k, a.height())
            self._fuellen(p, r, theme.GREEN, hell)
        if self._b is None:
            if x >= self.DA:                     # alles gebaut
                self._fuellen(p, a, theme.GREEN, math.sin(
                    2 * math.pi * (x - self.DA) / (1 - self.DA)) ** 2)
            p.end()
            return
        b = self._zeile(self._b)
        if self.LOS <= x < self.DA:              # 2: das Licht
            k = (x - self.LOS) / (self.DA - self.LOS)
            k = k * k * (3 - 2 * k)
            y = a.center().y() + (b.center().y() - a.center().y()) * k
            hoch = min(70.0, abs(y - a.center().y()))
            hin = 1 if b.y() >= a.y() else -1
            g = QLinearGradient(0, y - hin * hoch, 0, y)
            g.setColorAt(0, cockpit._farbe(self._ton, 0))
            g.setColorAt(1, cockpit._farbe(self._ton, 120))
            p.fillRect(QRectF(0, min(y, y - hin * hoch), self.width(), hoch), g)
            p.fillRect(QRectF(0, y - 1.5, self.width(), 3),
                       cockpit._farbe(self._ton, 255))
        elif x >= self.DA:                       # 3: hier geht es weiter
            self._fuellen(p, b, self._ton, math.sin(
                2 * math.pi * (x - self.DA) / (1 - self.DA)) ** 2)
        p.end()


def stufen_licht(baum, start, ziel, ton):
    """`start`/`ziel` = Index der Koepfe. -> das Licht oder None."""
    if not cockpit.BEWEGUNG or not baum.isVisible() \
            or baum.window().isMinimized():
        return None
    for altes in baum.viewport().findChildren(StufenLicht):
        altes.hide()
        altes.deleteLater()
    return StufenLicht(baum, start, ziel, ton)


def unterwegs(fenster, knopf):
    """Fliegt noch etwas zu diesem Knopf - auch aus einem frueheren Klick?"""
    return any(f._knopf is knopf and not f._da
               for f in fenster.findChildren(Flug))


def zeilen_mit(liste, trifft):
    """[(Index)] der gerade SICHTBAREN Zeilen, deren `trifft(index)` wahr
    ist - Tabelle oder Baum."""
    v, aus, y = liste.viewport(), [], 1
    while y < v.height():
        i = liste.indexAt(QPoint(4, y))
        if not i.isValid():
            break
        i = i.siblingAtColumn(0)
        if trifft(i):
            aus.append(i)
        y = max(y, liste.visualRect(i).bottom()) + 2
    return aus


def saugen(fenster, knopf, quellen, ton, hoechstens=8):
    """`quellen` [(Liste, Index)] fliegen in `knopf`, danach blinkt er.
    -> Zahl der Fluege; ohne Quelle blinkt er nur."""
    try:
        if (not cockpit.BEWEGUNG or not fenster.isVisible()
                or fenster.isMinimized() or not knopf.isVisible()):
            return 0
        n = 0
        for liste, i in quellen[:hoechstens]:
            v = liste.viewport()
            r = liste.visualRect(i).intersected(v.rect())
            r.setWidth(min(r.width(), 300))
            if r.width() < 20 or r.height() < 8:
                continue
            Flug(fenster, v.grab(r), v.mapTo(fenster, r.topLeft()), knopf,
                 ton, n * Flug.ABSTAND_MS)
            n += 1
        if not n and not unterwegs(fenster, knopf):
            blinken(knopf, ton)
        return n
    except RuntimeError:                        # Seite gibt es nicht mehr
        return 0


def karte_saugen(fenster, knopf, karte, ton, bild=None, ab=None):
    """Eine ganze Karte fliegt in `knopf` (emm1772, Nutzer 28.12.2026: "nur
    Bauplan hineinsaugen animated und Sell List 2mal Blinken lassen").
    `bild`, `ab` (Widget): ist die Karte gerade nicht zu sehen (Done schiebt
    sie nach unten), fliegt ihr gemerktes Bild aus der Mitte von `ab`.
    -> True, wenn etwas fliegt; sonst blinkt nur der Knopf."""
    try:
        if (not cockpit.BEWEGUNG or not fenster.isVisible()
                or fenster.isMinimized() or not knopf.isVisible()):
            return False
        r = (karte.visibleRegion().boundingRect()
             if karte is not None and karte.isVisible() else QRect())
        if r.width() >= 20 and r.height() >= 20:
            Flug(fenster, karte.grab(r), karte.mapTo(fenster, r.topLeft()),
                 knopf, ton)
            return True
        if bild is not None and ab is not None and ab.isVisible():
            g = bild.deviceIndependentSize()
            m = ab.mapTo(fenster, ab.rect().center())
            Flug(fenster, bild, QPoint(int(m.x() - g.width() / 2),
                                       int(m.y() - g.height() / 2)),
                 knopf, ton)
            return True
        if not unterwegs(fenster, knopf):
            blinken(knopf, ton)
    except RuntimeError:                        # Seite gibt es nicht mehr
        pass
    return False
