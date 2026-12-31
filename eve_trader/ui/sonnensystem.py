"""DAS SONNENSYSTEM IM COCKPIT (emm1725): mehrere Ringe auf einer Bahn.

NUTZER 27.12.2026: "koennte man das Cockpit so machen dass da so wie ein 3D
Sonnensystem mehrere von diesen Kreis ISK Anzeigen sind die man per Maus
drag'n'drop drehen kann? ... und dann einfach dahin 3D drehen kann was man
gerade ansehen will? im Portfolio und Profits Tab". Von zwei beweglichen
Entwuerfen waehlte er diesen: "Sonnensystem ist geil voll animiert alles".

WAS ES IST: `SystemMixin` haengt an den Ring aus `cockpit.RingMixin` weitere
WELTEN an - kleine Ringe, die auf einer schraeg gesehenen Bahn schweben.
Welt 0 ist immer die Leitzahl der Seite (`text()`, `teile_setzen`), sie
aendert sich dadurch nicht. Ziehen dreht die Bahn, senkrecht ziehen kippt
sie, ein Klick auf einen kleinen Ring holt ihn nach vorne.

DIE ZAHLEN rechnet dieses Modul nicht: `welten_setzen` bekommt sie fertig
(`MainWindow._gewinn_welten`). Verdecktes bleibt verdeckt - jede Welt nennt
die Augen (`augen`), von denen eines genuegt, um sie zu verstecken.

RUHE IN DER MASCHINE: solange sich nichts dreht, liegen Bahn, vorderer Ring
und kleine Ringe als fertige Bilder bereit; 20-mal je Sekunde wandern nur
Lichtpunkte und das leichte Schweben. "Classic" zeigt nur Welt 0.
"""

import math

from PySide6.QtCore import QEasingCurve, QEvent, QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFontMetricsF, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QToolTip

from . import cockpit, theme
from .cockpit import RingMixin, _farbe, _lauf, _los, _wert
from .mw_basis import isk, isk_kurz

WEG_JE_WELT = 110.0             # Pixel Ziehen fuer eine Welt weiter
DREH_MS = 900


def _knapp(v):
    """Drei Ziffern fuer den kleinen Ring: 441.96m -> 442m, 6.57B -> 6.6B."""
    for teiler, zeichen in ((1e12, "T"), (1e9, "B"), (1e6, "m"), (1e3, "k")):
        if abs(v) >= teiler * 0.9995:
            x = v / teiler
            return (f"{x:.0f}" if abs(x) >= 99.95 else
                    f"{x:.1f}".removesuffix(".0")) + zeichen
    return f"{v:.0f}"


def _weich(x, von, bis):
    """0 bei `von`, 1 bei `bis`, dazwischen weich."""
    x = min(1.0, max(0.0, (x - von) / (bis - von)))
    return x * x * (3 - 2 * x)


def welt(name, kurz, wert, unten="", teile=(), balken=(), zeilen=(),
         augen=(), tip="", titel=None, start=False):
    """Eine Welt der Bahn.

    `name` steht im Ring, wenn er vorne ist, `kurz` unter dem kleinen Ring.
    `teile` [(Name, Wert, "CYAN")] oder `balken` [(Tag, Wert)] fuellen den
    Ring, `zeilen` [(Farbname, Name, Text)] stehen darunter. `start` = der
    Ring "seit dem letzten Start", den der Moment nach vorne holt."""
    return {"start": bool(start),
            "name": str(titel or name), "kurz": str(kurz),
            "wert": None if wert is None else float(wert),
            "unten": str(unten),
            "teile": [(str(n), float(w), f) for n, w, f in teile
                      if w and w > 0],
            "balken": [(str(d), float(w)) for d, w in balken],
            "zeilen": list(zeilen), "augen": set(augen), "tip": str(tip)}


class SystemMixin(RingMixin):
    """Der Ring mit seinen Welten - VOR der Label-Klasse erben."""

    RING = 296                      # Platz fuer die Bahn dahinter
    HINTEN, KIPP = 23.0, 154.0      # kleinster Ring; Tiefe der Bahn

    def ring_einrichten(self, titel, kurz=""):
        self._kurz = str(kurz or titel)
        self._welten, self._aus = [], set()
        self._vorn, self._winkel = 0, 0.0   # Winkel in Welten
        self._neig = 1.0                    # 1 = Bahn wie eingestellt
        self._von_w, self._nach_w, self._von_n = 0.0, 0.0, 1.0
        self._griff, self._weit, self._schwung = None, 0.0, 0.0
        self._flug = True                   # beim Oeffnen fliegen sie heraus
        self._dreht, self._zeit, self._klein = False, 0.0, {}
        self._mom_welt = None               # Ring, den der Moment zeigt
        self._uhr_dreh = _lauf(self, self._dreh_schritt, DREH_MS)
        self._uhr_dreh.setEasingCurve(QEasingCurve.OutCubic)
        super().ring_einrichten(titel)
        self._uhr_mom.finished.connect(self._mom_zurueck)
        self.setFocusPolicy(Qt.ClickFocus)

    # ---- Inhalt ---------------------------------------------------------
    def welten_setzen(self, welten):
        """Die Ringe HINTER der Leitzahl (Liste aus `welt`)."""
        self._welten = list(welten or [])
        if self._vorn > len(self._welten):
            self._vorn, self._winkel = 0, 0.0
        self._hoehe()
        self._zeiger()

    def augen_setzen(self, aus):
        """`aus` = die Schluessel der verdeckten Kennzahlen."""
        self._aus = set(aus or ())
        self._auf = None
        self._hoehe()

    def anzahl(self):
        """Wie viele Ringe auf der Bahn sind (mit der Leitzahl)."""
        return 1 if cockpit.KLASSISCH else 1 + len(self._welten)

    def _w(self, i=None):
        """Die Welt `i` (sonst die vordere); None = die Leitzahl."""
        i = self._vorn if i is None else i
        return self._welten[i - 1] if 0 < i < self.anzahl() else None

    def verdeckt(self, i=None):
        w = self._w(i)
        if w is None:
            return self._weg or self.ist_zensiert()
        return bool(w["augen"] & self._aus)

    def zu_sehen(self):
        w = self._w()
        if w is None:
            return super().zu_sehen()
        return self._teile_von(self._vorn)

    def _teile_von(self, i):
        if self.verdeckt(i):
            return []
        w = self._w(i)
        return [(n, x, getattr(theme, f))
                for n, x, f in (self._teile if w is None else w["teile"])]

    def _balken_von(self, i):
        w = self._w(i)
        return [] if w is None or self.verdeckt(i) else w["balken"]

    def _zeilen_von(self, i):
        """[(Farbe, Name, Text)] unter dem Ring."""
        w = self._w(i)
        if w is None or w["teile"]:
            teile = self._teile_von(i)
            return [(f, n, f"{p} %" if p else "<1 %") for (n, _x, f), p in zip(
                teile, self._prozente(teile))]
        if self.verdeckt(i):
            return []
        return [(getattr(theme, f), n, x) for f, n, x in w["zeilen"]]

    @staticmethod
    def _prozente(teile):
        s = sum(x for _n, x, _f in teile)
        if not s:
            return []
        roh = [x * 100.0 / s for _n, x, _f in teile]
        ganz = [int(x) for x in roh]
        for i in sorted(range(len(roh)), key=lambda i: ganz[i] - roh[i])[
                :100 - sum(ganz)]:
            ganz[i] += 1
        return ganz

    def anteile(self):
        return self._prozente(self.zu_sehen())

    def _hoehe(self):
        """Der groesste Ring bestimmt die Hoehe: beim Drehen darf die Karte
        darunter nicht huepfen."""
        n = max(len(self._zeilen_von(i)) for i in range(self.anzahl()))
        self.HOCH = (58 if cockpit.KLASSISCH else
                     self.RING + ((n + 1) // 2) * self.ZEILE + (4 if n else 0))
        self.setFixedHeight(self.HOCH)
        self._bild, self._klein = None, {}
        self.updateGeometry()
        self.update()

    def sizeHint(self):
        return QSize(120, self.HOCH)

    # ---- die Zahl des vorderen Rings -------------------------------------
    def _jetzt(self):
        w = self._w()
        if w is None:
            return super()._jetzt()
        if self.verdeckt() or w["wert"] is None:
            return None
        if self._lauf >= 1.0 or self._von:  # `_von` gehoert der Leitzahl
            return w["wert"]
        return w["wert"] * QEasingCurve(
            QEasingCurve.OutCubic).valueForProgress(self._lauf)

    def setText(self, text):
        """Eine neue Leitzahl zaehlt nur hoch, wenn sie vorne steht."""
        if self._w() is None:
            return super().setText(text)
        super(cockpit.LeitMixin, self).setText(text)
        self._klein.pop(0, None)

    def _mitte_von(self, i):
        """(oben, gross, unten) der Welt `i`."""
        w = self._w(i)
        if w is None:
            n = _wert(self.text())
            return (self._titel, self.text() if n is None else isk_kurz(n),
                    "" if n is None else self.text())
        if self.verdeckt(i):
            return w["name"], self._MASKE, ""
        if w["wert"] is None:
            return w["name"], "\u2014", w["unten"]
        return w["name"], isk_kurz(w["wert"]), w["unten"] or isk(w["wert"])

    def mitte(self):
        w = self._w()
        if w is None:
            return super().mitte()
        oben, gross, unten = self._mitte_von(self._vorn)
        n = self._jetzt()
        if n is None:
            return oben, gross, unten
        if self._auf is not None:
            balken = self._balken_von(self._vorn)
            if balken:
                if self._auf < len(balken):
                    tag, x = balken[self._auf]
                    return tag, isk_kurz(x), isk(x)
            elif self._auf < len(self.zu_sehen()):
                name, x, _f = self.zu_sehen()[self._auf]
                return name, isk_kurz(x), isk(x)
        return oben, isk_kurz(n), unten if self._lauf >= 1.0 else isk(n)

    def _ton(self):
        w = self._w()
        if w is None or w["wert"] is None or self.verdeckt():
            return super()._ton()
        return QColor(theme.GREEN if w["wert"] >= 0 else theme.RED)

    # GEWINN SEIT DEM LETZTEN START (emm1729, Nutzer 27.12.2026: "oder lass
    # profit since last start anzeigen fuer 7 Sekunden, danach dreht sich das
    # Sonnensystem selbst zu Assets"). Fasst er das Cockpit vorher an, bleibt
    # stehen, was er gewaehlt hat. Ohne diesen Ring (verdeckt, gefiltert)
    # zeigt die Mitte den Betrag wie bisher.
    def _mom_los(self):
        if self._vorn or self._bewegt():    # sonst beim naechsten Oeffnen
            return
        super()._mom_los()
        if self._mom >= 1.0:
            return                          # nichts gestartet
        i = next((j + 1 for j, w in enumerate(self._welten)
                  if w.get("start") and (w["wert"] or 0) > 0), 0)
        if 0 < i < self.anzahl() and not self.verdeckt(i):
            self._mom_welt = i
            self.drehen_zu(i)

    def _mom_zurueck(self):
        i, self._mom_welt = self._mom_welt, None
        if i and self._vorn == i:
            self.drehen_zu(0)

    def _mom_loslassen(self):
        """Der Nutzer dreht selbst: nichts dreht mehr von allein zurueck."""
        if self._mom_welt:
            self._mom_welt = None
            self._uhr_mom.stop()
            self._mom = 1.0

    def _mom_glanz(self):
        return (super()._mom_glanz()
                if self._vorn == (self._mom_welt or 0) else 0.0)

    def _schritt(self, v):
        super()._schritt(v)
        if v >= 1.0:
            self._flug = False

    def showEvent(self, ev):
        self._flug = self._flug or not self._gezeigt
        super().showEvent(ev)

    # ---- die Bahn ---------------------------------------------------------
    def _mitte_y(self):
        return self.RING - self._radius() - 21

    def _masse(self):
        """(kleinster Ring, Wachstum nach vorne, halbe Breite der Bahn) - so,
        dass auch auf einer schmalen Karte kein Ring abgeschnitten ist."""
        t = min(1.0, max(0.0, (self.width() - 276) / 150.0))
        r, hoch = self.HINTEN + 5 * t, 6.0 - 2.4 * t
        seite = r + (self._radius() - r) * 0.655 ** hoch
        return r, hoch, max(20.0, self.width() / 2 - seite - 14)

    def _ort(self, a):
        """(x, y) zum Winkel `a` (0 = vorne). Kein reiner Kreis: die Ringe
        neben dem vorderen steigen schneller, sonst verdeckt er sie."""
        auf = self._aufgang()
        return (self.width() / 2 + math.sin(a) * self._masse()[2] * auf,
                self._mitte_y() - abs(math.sin(a / 2)) * self.KIPP
                * self._neig * auf)

    def _platz(self, i, winkel=None):
        """(x, y, Radius, Naehe 0..1) der Welt `i` auf der Bahn."""
        n = self.anzahl()
        a = 2 * math.pi * (i - (self._winkel if winkel is None else winkel)) / n
        a += (1.0 - self._aufgang()) * 1.6      # beim Oeffnen fliegen sie ein
        nah = (math.cos(a) + 1) / 2
        hinten, hoch, _halb = self._masse()
        x, y = self._ort(a)
        return x, y, hinten + (self._radius() - hinten) * nah ** hoch, nah

    def _aufgang(self):
        """0..1 beim Oeffnen der Seite (nicht beim Nach-vorne-Holen)."""
        if not self._flug or self._lauf >= 1.0 or self._von:
            return 1.0
        return QEasingCurve(QEasingCurve.OutCubic).valueForProgress(
            min(1.0, self._lauf * 1.15))

    def _bewegt(self):
        return self._dreht or self._griff is not None

    def drehen_zu(self, i, kurz=True):
        """Die Welt `i` nach vorne holen."""
        n = self.anzahl()
        i %= n
        ziel = float(i)
        if kurz:                        # der kuerzere Weg um die Bahn
            ziel += n * round((self._winkel - ziel) / n)
        neu, self._vorn = i != self._vorn, i
        self._auf = None
        self._von_w, self._nach_w, self._von_n = (self._winkel, ziel,
                                                  self._neig)
        self._bild = None
        self._dreht, self._flug = True, False
        if neu:
            self._starten(0, 1300)      # seine Zahl dreht hoch
        _los(self._uhr_dreh)
        if not cockpit.BEWEGUNG:
            self._dreh_schritt(1.0)

    def _dreh_schritt(self, v):
        v = float(v)
        self._winkel = self._von_w + (self._nach_w - self._von_w) * v
        self._neig = self._von_n + (1.0 - self._von_n) * v
        if v >= 1.0:
            self._winkel = float(self._vorn)
            self._neig, self._dreht = 1.0, False
            self._bild = None
        self.update()

    def _weiter(self):
        if not cockpit.BEWEGUNG or not self.window().isActiveWindow():
            return
        self._zeit += self._takt.interval() / 1000.0
        super()._weiter()

    def hideEvent(self, ev):
        super().hideEvent(ev)
        self._uhr_dreh.stop()
        if self._mom_welt:              # beim Wiederkommen steht die Leitzahl
            self._mom_welt, self._vorn, self._bild = None, 0, None
        self._griff = None
        self._dreht, self._winkel, self._neig = False, float(self._vorn), 1.0

    # ---- Maus ---------------------------------------------------------------
    def _zeiger(self):
        self.setCursor(Qt.ArrowCursor if self.anzahl() < 2 else
                       Qt.ClosedHandCursor if self._griff is not None
                       else Qt.OpenHandCursor)

    def welt_bei(self, pos):
        """Welche Welt liegt unter der Maus? Die naechste zuerst."""
        orte = sorted(((self._platz(i), i) for i in range(self.anzahl())),
                      key=lambda o: -o[0][3])
        for (x, y, r, nah), i in orte:
            unten = 0 if nah > 0.9 else 16          # der Name gehoert dazu
            dx, dy = pos.x() - x, pos.y() - y
            if (math.hypot(dx, dy) <= r + 8
                    or (abs(dx) <= r and 0 <= dy <= r + unten)):
                return i
        return None

    def _teil_bei(self, pos):
        if self._bewegt():
            return None
        balken = self._balken_von(self._vorn)
        if not balken or cockpit.KLASSISCH:
            return super()._teil_bei(pos)
        dx, dy = pos.x() - self.width() / 2, pos.y() - self._mitte_y()
        r = self._radius()
        if not r - 14 <= math.hypot(dx, dy) <= r + 14:
            return None
        grad = (math.degrees(math.atan2(dx, -dy)) + 360) % 360
        return min(len(balken) - 1, int(grad / 360 * len(balken)))

    def mousePressEvent(self, ev):
        if (ev.button() == Qt.LeftButton and self.anzahl() > 1
                and ev.position().y() < self.RING):
            self._uhr_dreh.stop()
            self._mom_loslassen()
            self._flug = False
            self._griff = (ev.position(), self._winkel, self._neig)
            self._weit = self._schwung = 0.0
            self._auf, self._bild = None, None
            self._zeiger()
            ev.accept()
            return
        super().mousePressEvent(ev)

    def mouseMoveEvent(self, ev):
        if self._griff is None:
            super().mouseMoveEvent(ev)
            return
        start, winkel, neig = self._griff
        d = ev.position() - start
        self._weit = max(self._weit, math.hypot(d.x(), d.y()))
        neu = winkel - d.x() / WEG_JE_WELT
        self._schwung = 0.6 * self._schwung + 0.4 * (neu - self._winkel)
        self._winkel = neu
        self._neig = min(1.0, max(0.35, neig + d.y() / 160.0))
        self.update()
        ev.accept()

    def mouseReleaseEvent(self, ev):
        if self._griff is None or ev.button() != Qt.LeftButton:
            super().mouseReleaseEvent(ev)
            return
        self._griff = None
        if self._weit < 5:                      # nur geklickt
            self._winkel = float(round(self._winkel))
            i = self.welt_bei(ev.position())
            self.drehen_zu(self._vorn if i is None else i)
        else:
            ziel = round(self._winkel + self._schwung * 3)
            if abs(ziel - self._winkel) > 1.5:  # hoechstens eine Welt Schwung
                ziel = round(self._winkel + math.copysign(1, self._schwung))
            self.drehen_zu(int(ziel))
        self._zeiger()
        ev.accept()

    def keyPressEvent(self, ev):
        schritt = {Qt.Key_Left: -1, Qt.Key_Right: 1}.get(ev.key())
        if schritt and self.anzahl() > 1:
            self._mom_loslassen()
            self.drehen_zu(self._vorn + schritt)
            return
        super().keyPressEvent(ev)

    def event(self, ev):
        """Jede Welt hat ihren eigenen Tooltip."""
        if ev.type() == QEvent.ToolTip and self.anzahl() > 1:
            i = self.welt_bei(QPointF(ev.pos()))
            w = self._w(self._vorn if i is None else i)
            if w is not None:
                from .tooltips import _einheitlich
                QToolTip.showText(ev.globalPos(),
                                  _einheitlich(w["tip"] or w["name"]), self)
                return True
        return super().event(ev)

    def changeEvent(self, ev):
        super().changeEvent(ev)
        if ev.type() in (QEvent.StyleChange, QEvent.PaletteChange):
            self._klein = {}

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._klein = {}

    # ---- Malen --------------------------------------------------------------
    def _ring_malen(self, p, i, x, y, r, nah, wuchs=1.0, vorne=False,
                    ort=None):
        """Ein Ring samt Beschriftung. `vorne` = ohne Zahl (die malt
        `paintEvent` lebendig darueber); `ort` = wo er auf der Seite liegt,
        wenn er in ein eigenes Bild gemalt wird."""
        k = r / self._radius()
        deck = 0.5 + 0.5 * nah
        p.save()
        # Scheibe: was dahinter liegt, scheint nicht durch
        p.setPen(Qt.NoPen)
        grund = QColor(cockpit.karten_farbe("PANEL2"))
        grund.setAlpha(255)
        p.setBrush(grund)
        if self.anzahl() > 1:
            p.drawEllipse(QPointF(x, y), r + 5 * k, r + 5 * k)
        p.setBrush(Qt.NoBrush)
        p.setOpacity(p.opacity() * deck)
        striche = 72 if r > 50 else 36
        for j in range(striche):
            a = 2 * math.pi * j / striche
            stark = j % 6 == 0
            lang = (9 if stark else 4) * max(0.5, k)
            von = r + 9 * max(0.45, k)
            p.setPen(QPen(_farbe(theme.CYAN, 190 if stark else 95),
                          max(0.8, 1.2 * k)))
            p.drawLine(QPointF(x + math.cos(a) * von, y + math.sin(a) * von),
                       QPointF(x + math.cos(a) * (von + lang),
                               y + math.sin(a) * (von + lang)))
        kreis = QRectF(x - r, y - r, 2 * r, 2 * r)
        dick = 9 * max(0.5, k)
        balken, teile = self._balken_von(i), self._teile_von(i)
        auf = self._auf if i == self._vorn else None
        if balken:
            self._balken_malen(p, balken, x, y, r, k, wuchs, auf)
        elif teile:
            s, start = sum(t[1] for t in teile), 90.0
            spalt = 4.0 if len(teile) > 1 else 0.0
            for j, (_n, w, farbe) in enumerate(teile):
                g = 360.0 * wuchs * w / s
                b = max(1.0, g - spalt)
                an = auf == j
                leise = 90 if auf is not None and not an else 255
                for breit, alpha in (((22, 34), (16, 60)) if an else
                                     ((18, 24), (14, 40))) + (
                                         (12 if an else 9, leise),):
                    if theme.THEME_HELL and alpha < 90:
                        continue
                    p.setPen(QPen(_farbe(farbe, alpha),
                                  breit * max(0.5, k), Qt.SolidLine,
                                  Qt.FlatCap))
                    p.drawArc(kreis, int((start - spalt / 2) * 16),
                              int(-b * 16))
                start -= g
        else:
            p.setPen(QPen(_farbe(theme.CYAN, 60), dick))
            p.drawEllipse(kreis)
        p.setPen(QPen(_farbe(theme.CYAN, 60), 1))
        innen = r - 12 * max(0.45, k)
        if k > 0.45:                    # klein: Platz fuer die Zahl
            p.drawEllipse(QPointF(x, y), innen, innen)
        else:
            innen = r - 3
        if not vorne:
            self._text_malen(p, i, x, y, r, innen, nah, ort)
        p.restore()

    def _balken_malen(self, p, balken, x, y, r, k, wuchs, auf):
        """Ein Balken je Tag rund um den Ring, der letzte ist heute."""
        n = len(balken)
        hoch = max(abs(w) for _t, w in balken) or 1.0
        breit = 360.0 / n
        luft = min(3.0, breit * 0.22)
        for j, (_t, w) in enumerate(balken):
            farbe = (theme.RED if w < 0 else theme.GREEN if w > 0
                     else theme.BORDER)
            # der Reihe nach, wie ein Zeiger, der einmal herumlaeuft
            an = min(1.0, max(0.0, wuchs * 1.6 - 0.6 * j / n))
            d = (2.5 + 17.5 * abs(w) / hoch * an) * max(0.5, k)
            innen = r - 7 * max(0.5, k)
            m = innen + d / 2
            alpha = 90 if auf is not None and auf != j else 255
            p.setPen(QPen(_farbe(farbe, alpha), d, Qt.SolidLine, Qt.FlatCap))
            p.drawArc(QRectF(x - m, y - m, 2 * m, 2 * m),
                      int((90 - j * breit - luft / 2) * 16),
                      int(-(breit - luft) * 16))

    def _text_malen(self, p, i, x, y, r, innen, nah, ort=None):
        oben, gross, unten = (self.mitte() if i == self._vorn
                              else self._mitte_von(i))
        w = self._w(i)
        ton = QColor(theme.CYAN)
        if w is None:
            ton = super()._ton()
        elif w["wert"] is not None and not self.verdeckt(i):
            ton = QColor(theme.GREEN if w["wert"] >= 0 else theme.RED)
        if r < 60 and not self.verdeckt(i):     # kurz und dafuer lesbar
            n = _wert(self.text()) if w is None else w["wert"]
            gross = gross if n is None else _knapp(n)
        platz = 2 * innen - 6 - 12 * _weich(nah, 0.7, 1.0)
        px = self._passend(gross, platz, int(12 + 26 * _weich(nah, 0.6, 1.0)))
        f = self._schrift(px)
        fm = QFontMetricsF(f)
        self._leuchten(p, x - fm.horizontalAdvance(gross) / 2,
                       y + fm.capHeight() / 2, f, gross, ton, hell=True)
        drin = _weich(nah, 0.80, 0.98)
        alt = p.opacity()
        if drin > 0:
            breit = 2 * innen - 20
            p.setOpacity(alt * drin)
            p.setFont(self._schrift(self._passend(oben, breit, 12), False))
            p.setPen(QColor(theme.MUTED))
            p.drawText(QRectF(x - r, y - 46, 2 * r, 16), Qt.AlignCenter, oben)
            p.setFont(self._schrift(self._passend(unten, breit, 12)))
            p.setPen(ton)
            p.drawText(QRectF(x - r, y + 28, 2 * r, 16), Qt.AlignCenter,
                       unten)
        if drin < 1:                    # der kleine Ring traegt ihn darunter
            p.setOpacity(alt * (1 - drin))
            name = w["kurz"] if w is not None else self._kurz
            f = self._schrift(11, False)
            p.setFont(f)
            p.setPen(QColor(theme.TEXT))
            # neben dem vorderen Ring rueckt der Name nach aussen, ganz
            # hinten nach innen - sonst liegt er unter dem Nachbar-Ring
            zb = QFontMetricsF(f).horizontalAdvance(name)
            mitte = (x if ort is None else ort) - self.width() / 2
            rand = max(0.0, self.width() / 2 - zb / 2 - 1)
            fern = 1 - _weich(nah, 0.15, 0.45)
            soll = min(rand, max(0.0, abs(mitte) - fern * min(abs(mitte), zb / 2)
                                 + (1 - fern) * 12 * _weich(abs(mitte), 40, 90)))
            x += math.copysign(soll, mitte) - mitte
            p.drawText(QRectF(x - 70, y + r + 9 * max(0.5, r / 84) + 2, 140, 14),
                       Qt.AlignHCenter | Qt.AlignTop, name)
        p.setOpacity(alt)

    def _bahn_malen(self, p):
        if self.anzahl() < 2:
            return
        p.setBrush(Qt.NoBrush)
        cx, cy = self.width() / 2, self._mitte_y() - self.KIPP * 0.55 * self._neig
        for f, alpha in ((1.0, 120), (0.8, 50), (0.6, 30)):
            p.setPen(QPen(_farbe(theme.CYAN, alpha), 1))
            p.drawPolygon([QPointF(cx + (x - cx) * f, cy + (y - cy) * f)
                           for x, y in (self._ort(j * math.pi / 45)
                                        for j in range(90))])

    def _hinten(self):
        """Alle Welten ausser der vorderen, die fernste zuerst."""
        orte = [(self._platz(i), i) for i in range(self.anzahl())
                if i != self._vorn or self._bewegt()]
        return sorted(orte, key=lambda o: o[0][3])

    def _klein_bild(self, i, x, r, nah):
        """Der kleine Ring als fertiges Bild (nur in Ruhe)."""
        d = self.devicePixelRatioF()
        da = self._klein.get(i)
        art = (d, round(x, 1), round(r, 2))
        if da is None or da[0] != art:
            b, h = max(150.0, 2 * r + 30), 2 * r + 44
            pm = QPixmap(QSize(int(b), int(h)) * d)
            pm.setDevicePixelRatio(d)
            pm.fill(Qt.transparent)
            p = QPainter(pm)
            p.setRenderHint(QPainter.Antialiasing)
            self._ring_malen(p, i, int(b) / 2, r + 15, r, nah, ort=x)
            p.end()
            da = self._klein[i] = (art, pm)
        return da[1]

    def _grund_malen(self):
        """Die ruhenden Teile: Bahn, vorderer Ring und seine Zeilen."""
        d = self.devicePixelRatioF()
        pm = QPixmap(self.size() * d)
        pm.setDevicePixelRatio(d)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        self._zeilen_malen(p)
        x, y, r = self.width() / 2, self._mitte_y(), self._radius()
        self._ring_malen(p, self._vorn, x, y, r, 1.0, self._wuchs(), True)
        p.end()
        self._bild = (d, pm)

    def _wuchs(self):
        if self._von != 0 or self._lauf >= 1.0:
            return 1.0
        return QEasingCurve(QEasingCurve.OutCubic).valueForProgress(self._lauf)

    def _zeilen_malen(self, p):
        f = self._schrift(11, fett=False)
        p.setFont(f)
        fm = p.fontMetrics()
        halb = self.width() / 2
        teile = bool(self.zu_sehen())
        for i, (farbe, name, zahl) in enumerate(self._zeilen_von(self._vorn)):
            x = (i % 2) * (halb + 6)
            y = self.RING + 2 + (i // 2) * self.ZEILE
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(farbe))
            p.drawRect(QRectF(x, y + 5, 7, 7))
            zb = fm.horizontalAdvance(zahl) + 2
            platz = halb - 6 - 12 - zb - 4
            p.setPen(QColor(theme.TEXT if teile and self._auf == i
                            else theme.MUTED))
            p.drawText(QRectF(x + 12, y, platz, self.ZEILE),
                       Qt.AlignLeft | Qt.AlignVCenter,
                       fm.elidedText(name, Qt.ElideRight, int(platz)))
            p.setPen(QColor(theme.TEXT))
            p.drawText(QRectF(x + halb - 6 - zb, y, zb, self.ZEILE),
                       Qt.AlignRight | Qt.AlignVCenter, zahl)

    def _funken_malen(self, p, orte):
        """Drei Lichtpunkte ziehen auf der Bahn ihre Runden."""
        n = self.anzahl()
        p.setPen(Qt.NoPen)
        for j in range(3):
            a0 = self._zeit * 0.32 + j * 2 * math.pi / 3 - (
                2 * math.pi * self._winkel / n)
            for s in range(5):              # der Schweif
                a = a0 - s * 0.045
                x, y = self._ort(a)
                if any(math.hypot(x - o[0], y - o[1]) < o[2] + 12
                       for o, _i in orte):
                    continue
                p.setBrush(_farbe(theme.CYAN, (200 - s * 38)
                                  * (0.55 + 0.45 * (math.cos(a) + 1) / 2)))
                g = 2.2 - s * 0.3
                p.drawEllipse(QPointF(x, y), g, g)

    def paintEvent(self, ev):
        if cockpit.KLASSISCH or self.anzahl() < 2:
            return self._einzeln_malen()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        self._bahn_malen(p)
        hinten = self._hinten()
        vorn = self._platz(self._vorn)
        self._funken_malen(p, hinten + [(vorn, self._vorn)])
        if self._bewegt():
            self._zeilen_malen(p)
            for (x, y, r, nah), i in hinten:
                self._ring_malen(p, i, x, y, r, nah,
                                 self._wuchs() if i == self._vorn else 1.0)
            p.end()
            return
        auf = self._aufgang()
        for (x, y, r, nah), i in hinten:
            pm = self._klein_bild(i, x, r, nah) if auf >= 1.0 else None
            if pm is None:                  # sie fliegen gerade heraus
                p.setOpacity(auf)
                self._ring_malen(p, i, x, y, r, nah)
                p.setOpacity(1.0)
                continue
            y += 2.2 * math.sin(self._zeit * 1.1 + i * 1.9)     # schweben
            g = pm.deviceIndependentSize()
            p.drawPixmap(QPointF(x - g.width() / 2, y - r - 15), pm)
            bogen = QRectF(x - r - 4, y - r - 4, 2 * r + 8, 2 * r + 8)
            for s in range(4):
                p.setPen(QPen(_farbe(theme.CYAN, 170 - s * 40), 1.6,
                              Qt.SolidLine, Qt.FlatCap))
                p.drawArc(bogen, int((self._punkt * 1.7 + i * 97 - s * 9)
                                     * 16), 9 * 16)
        p.end()
        self._einzeln_malen()

    def _einzeln_malen(self):
        """Der vordere Ring mit Lichtpunkt, Moment und lebender Zahl."""
        RingMixin.paintEvent(self, None)

