"""HOLO-SCAN (emm1721): die Ladeanimation IN der Liste.

NUTZER 27.12.2026: "koennen wir da in der mitte auch eine geile scifi
LAdeanimation mache anstatt langweiligen laoading your portfolio Text? und
wenns fertig ist eine coole animation in die Item Liste" - Entwurf B: "B
gefaellt mir, dasselbe auch bei den Tradetabs wenn wir load deals klicken
oder market Scann". Nach dem ersten Mal: "etwas penetrant weil er zu schnell
ablaeuft, die farben etwas grell" und "ruckelt teilweise" - seit emm1722 zieht
ein weicher Schein langsam durch, ohne hellen Balken und ohne Amber.

Beim Laden faehrt ein Lichtstrahl ueber leere Zeilen, in den echten Spalten
der Tabelle. Sind neue Zeilen da, laeuft er einmal von oben nach unten und
"entschluesselt" sie. Kam nichts Neues, wird die Flaeche nur durchsichtig.

Nur AUSSEHEN: gelesen wird der Text der Zellen, geschrieben nichts. Die
Flaeche liegt ueber der Tabelle und laesst jeden Klick durch. Steht das
Aussehen auf "Classic", gibt es sie nicht.
"""

import time

from PySide6.QtCore import QPoint, QRect, Qt, QTimer
from PySide6.QtGui import (QFont, QGuiApplication, QLinearGradient, QPainter,
                           QPen, QPixmap)
from PySide6.QtWidgets import QWidget

from . import cockpit, theme
from .cockpit import _farbe
from .momente import schritt

UMLAUF_S = 6.5                      # einmal ueber die Liste
AUF_S = 1.9                         # das Entschluesseln am Ende
WEG_S = 0.3                         # Ausblenden ohne neue Zeilen
BAND = 150                          # so weit leuchtet der Strahl nach
ZEICHEN = "01X/#<>=+*"
PLATTE = (460, 112)


def platte(p, r):
    """Der dunkle Kasten, auf dem der Text steht."""
    p.fillRect(r, _farbe(theme.BG if not theme.THEME_HELL else theme.PANEL,
                         226))
    p.setPen(QPen(_farbe(theme.CYAN, 90), 1))
    p.drawRect(r.adjusted(0, 0, -1, -1))
    p.setPen(QPen(_farbe(theme.CYAN, 230), 2))
    for x, y, dx, dy in ((r.left(), r.top(), 1, 1), (r.right(), r.top(), -1, 1),
                         (r.left(), r.bottom(), 1, -1),
                         (r.right(), r.bottom(), -1, -1)):
        p.drawLine(x, y, x + 16 * dx, y)
        p.drawLine(x, y, x, y + 16 * dy)


def verschluesselt(text, anteil, lauf):
    """Die ersten Zeichen stehen schon, der Rest flimmert noch."""
    n = int(len(text) * max(0.0, min(1.0, anteil)))
    return text[:n] + "".join(
        z if z.isspace() else ZEICHEN[(i * 7 + len(text) + lauf) % len(ZEICHEN)]
        for i, z in enumerate(text[n:]))


class HoloScan(QWidget):
    """`stand()` -> None: laedt noch; True: neue Zeilen, entschluesseln;
    False: ausblenden. `text()` -> (Zeile, Unterzeile, Stufe, Stufen) oder
    None ohne Kasten (dann steht der Text auf dem Ladeschirm). `alt` = der
    letzte Stand (`alter_stand.holen`): er steht gedimmt statt der leeren
    Zeilen da, das Mausrad blaettert ihn (emm1879)."""

    def __init__(self, tabelle, stand, text=None, fertig=None, alt=None,
                 bild_zu=None):
        super().__init__(tabelle)
        davor = getattr(tabelle, "_holo", None)
        if davor is not None:
            davor.weg()
        tabelle._holo = self
        self._tab, self._stand, self._text = tabelle, stand, text
        self._fertig = fertig
        self._alt, self._bild_zu, self._ab = alt, bild_zu, 0
        self.art = "load"              # load / auf / aus
        self.lauf = 0.0                 # 0..1 innerhalb der Art
        self._t0 = time.monotonic()
        self._bild = None               # (Schluessel, leere Zeilen, Schein)
        self._roll = tabelle.verticalScrollBar().value()
        self.setAttribute(Qt.WA_TransparentForMouseEvents, alt is None)
        self.setFocusPolicy(Qt.NoFocus)
        self._legen()
        self.show()
        self.raise_()
        self._takt = QTimer(self)
        self._takt.setTimerType(Qt.PreciseTimer)
        self._takt.timeout.connect(self._weiter)
        self._takt.start(16)

    def weg(self):
        """Sofort verschwinden."""
        self._takt.stop()
        if getattr(self._tab, "_holo", None) is self:
            self._tab._holo = None
        self.hide()
        self.deleteLater()
        if self._fertig is not None:
            fn, self._fertig = self._fertig, None
            fn()

    def _legen(self):
        g = self._tab.viewport().geometry()
        if g != self.geometry():
            self.setGeometry(g)

    def _strahl_y(self):
        return int(self.lauf * (self.height() + BAND))

    def _weiter(self):
        jetzt = time.monotonic()
        dt, self._t0 = schritt(jetzt, self._t0), jetzt
        if not cockpit.BEWEGUNG:
            return self.weg()
        if self.art == "load":
            s = self._stand()
            if s is not None:
                if not self.isVisible():
                    return self.weg()       # niemand sieht zu
                self.art, self.lauf = ("auf" if s else "aus"), 0.0
                self.setAttribute(Qt.WA_TransparentForMouseEvents)
                self._legen()
                return self.update()
        if not self.isVisible():
            # (emm1769) die Daten sind da und niemand sieht zu - fertig,
            # sonst lief der 16-ms-Takt auf der versteckten Seite weiter
            return self.weg() if self.art != "load" else None
        if self.art == "auf" and (
                QGuiApplication.mouseButtons() != Qt.NoButton
                or self._tab.verticalScrollBar().value() != self._roll):
            return self.weg()               # er arbeitet schon mit der Liste
        self._legen()
        alt = self._strahl_y()
        self.lauf += dt / {"load": UMLAUF_S, "auf": AUF_S}.get(self.art, WEG_S)
        if self.art != "load" and self.lauf >= 1.0:
            return self.weg()
        if self.art == "aus" or self.lauf >= 1.0:
            self.lauf %= 1.0
            return self.update()
        neu = self._strahl_y()
        self.update(0, alt - BAND - 2, self.width(), neu - alt + BAND + 6)
        if self._text is not None:
            self.update(self._kasten())

    def _kasten(self):
        b, h = min(PLATTE[0], self.width() - 8), PLATTE[1]
        # (emm1905) IMMER MITTIG, auch ueber dem letzten Stand. NUTZER
        # 31.12.2026: "soll das ladefenster ganz unten sein ?" - "nein mittig"
        return QRect((self.width() - b) // 2, (self.height() - h) // 2, b, h)

    def _zeilenhoehe(self):
        return max(22, self._tab.verticalHeader().defaultSectionSize())

    def wheelEvent(self, ev):
        """Den letzten Stand blaettern - nie weiter als bis zur letzten
        Zeile."""
        if not self._alt or self.art != "load":
            return ev.ignore()
        passt = max(1, (self.height() - PLATTE[1] - 28) // self._zeilenhoehe())
        ab = self._ab - 3 * ((ev.angleDelta().y() > 0)
                             - (ev.angleDelta().y() < 0))
        ab = max(0, min(ab, len(self._alt["rows"]) - passt))
        if ab != self._ab:
            self._ab = ab
            self.update()
        ev.accept()

    # ---- malen --------------------------------------------------------------
    def _spalten(self):
        k = self._tab.horizontalHeader()
        return [(c, k.sectionViewportPosition(c), k.sectionSize(c))
                for c in range(k.count())
                if not k.isSectionHidden(c)
                and k.sectionViewportPosition(c) < self.width()
                and k.sectionViewportPosition(c) + k.sectionSize(c) > 0]

    def _bilder(self):
        """Die leeren Zeilen und der Lichtschein - einmal gemalt, danach nur
        noch kopiert: je Bild so wenig Arbeit wie moeglich, sonst ruckelt es,
        solange nebenher gerechnet wird (emm1722)."""
        sp, d = self._spalten(), self.devicePixelRatioF()
        rh = self._zeilenhoehe()
        key = (self.size().toTuple(), d, tuple(sp), rh, theme.PANEL, self._ab)
        if self._bild is None or self._bild[0] != key:
            aus = []
            for hoch in (self.height(), BAND):
                pm = QPixmap(int(self.width() * d), int(hoch * d))
                pm.setDevicePixelRatio(d)
                pm.fill(_farbe(theme.PANEL) if not aus else Qt.transparent)
                p = QPainter(pm)
                if aus:
                    g = QLinearGradient(0, 0, 0, BAND)
                    for wo, a in ((0.0, 0), (0.55, 9), (1.0, 34)):
                        g.setColorAt(wo, _farbe(theme.CYAN, a))
                    p.fillRect(0, 0, self.width(), BAND, g)
                    p.fillRect(0, BAND - 1, self.width(), 1,
                               _farbe(theme.CYAN, 80))
                elif self._alt:
                    self._alt_malen(p, sp, rh)
                else:
                    for z in range(hoch // rh + 1):
                        for i, (c, x, b) in enumerate(sp):
                            lang = int(min(b - 20, 260) * (
                                0.42 + ((z * 37 + c * 53) % 47) / 100))
                            if lang > 6:
                                ab = 12 if i == 0 else (b - lang) // 2
                                p.fillRect(x + ab, z * rh + rh // 2 - 5, lang,
                                           10, _farbe(theme.BORDER, 56))
                p.end()
                aus.append(pm)
            self._bild = (key, *aus)
        return self._bild[1], self._bild[2]

    def _alt_malen(self, p, sp, rh):
        """Der letzte Stand, gedimmt - einmal ins Bild gemalt (emm1879)."""
        p.setOpacity(0.55)
        p.setFont(self._tab.font())
        fm, g = p.fontMetrics(), self._tab.iconSize().width()
        for z, zeile in enumerate(self._alt["rows"][
                self._ab:self._ab + self.height() // rh + 1]):
            for c, x, b in sp:
                if c + 1 >= len(zeile):
                    continue
                s, ton, lage = zeile[c + 1]
                r = QRect(x + 8, z * rh, b - 16, rh)
                if c == 0:
                    pm = self._bild_zu(zeile[0]) if self._bild_zu else None
                    if pm is not None:
                        k = min(g, rh - 4)
                        p.drawPixmap(QRect(r.x() + (g - k) // 2,
                                           r.y() + (rh - k) // 2, k, k), pm)
                    r.setLeft(r.left() + g + 6)
                p.setPen(_farbe(ton or theme.TEXT))
                p.drawText(r, lage or int(Qt.AlignLeft | Qt.AlignVCenter),
                           fm.elidedText(s, Qt.ElideRight, r.width()))

    def paintEvent(self, ev):
        p = QPainter(self)
        y, b, h = self._strahl_y(), self.width(), self.height()
        d = self.devicePixelRatioF()
        if self.art == "aus":
            p.setOpacity(max(0.0, 1.0 - self.lauf))
        leer, schein = self._bilder()
        r = ev.rect()
        if self.art == "auf":
            r = r.intersected(QRect(0, y, b, max(0, h - y)))
        if not r.isEmpty():
            p.drawPixmap(r.topLeft(), leer, QRect(
                int(r.x() * d), int(r.y() * d), int(r.width() * d),
                int(r.height() * d)))
        if self.art == "auf":
            self._zeilen_malen(p, y, _farbe(theme.PANEL))
        if self.art != "aus":
            p.drawPixmap(QPoint(0, y - BAND), schein)
        if self._text is not None and self.art != "auf":
            self._kasten_malen(p)
        p.end()

    def _zeilen_malen(self, p, y, grund):
        """Die echten Zeilen dicht hinter dem Strahl: erst Zeichensalat,
        nach und nach der Text."""
        t, sp = self._tab, self._spalten()
        z = t.rowAt(max(0, y - BAND))
        if z < 0:
            return
        p.save()
        p.setClipRect(0, 0, self.width(), max(0, y))
        p.setFont(t.font())
        lauf = int(self.lauf * AUF_S * 9)   # neun Wechsel je Sekunde
        while z < t.rowCount() and t.rowViewportPosition(z) < y:
            if not t.isRowHidden(z):
                o, hoch = t.rowViewportPosition(z), t.rowHeight(z)
                q = (y - o - hoch / 2) / BAND
                if q < 1.0:
                    p.fillRect(0, o, self.width(), hoch, grund)
                    p.setPen(_farbe(theme.CYAN, 175))
                    for c, x, b in sp:
                        it = t.item(z, c)
                        s = it.text().split("\n")[0][:60] if it else ""
                        if s:
                            p.drawText(QRect(x + 8, o, b - 16, hoch),
                                       int(it.textAlignment())
                                       or int(Qt.AlignLeft | Qt.AlignVCenter),
                                       verschluesselt(s, q, lauf + z * 3))
            z += 1
        p.restore()

    def _kasten_malen(self, p):
        zeile, unter, stufe, stufen = self._text()
        r = self._kasten()
        platte(p, r)
        f = QFont(self.font())
        f.setPixelSize(15)
        f.setBold(True)
        p.setFont(f)
        p.setPen(_farbe(theme.TEXT))
        p.drawText(r.adjusted(12, 16, -12, -66), Qt.AlignCenter,
                   p.fontMetrics().elidedText(zeile, Qt.ElideRight,
                                              r.width() - 24))
        f.setPixelSize(13)
        f.setBold(False)
        p.setFont(f)
        p.setPen(_farbe(theme.CYAN))
        p.drawText(r.adjusted(12, 46, -12, -38), Qt.AlignCenter,
                   p.fontMetrics().elidedText(unter, Qt.ElideRight,
                                              r.width() - 24))
        if stufen:
            b = (r.width() - 48 - 6 * (stufen - 1)) / stufen
            puls = 110 + int(80 * abs(((time.monotonic() * 0.8) % 2) - 1))
            for i in range(stufen):
                p.fillRect(int(r.left() + 24 + i * (b + 6)), r.bottom() - 24,
                           int(b), 6,
                           _farbe(theme.CYAN, 170) if i < stufe
                           else _farbe(theme.AMBER, puls) if i == stufe
                           else _farbe(theme.BORDER, 150))


def aufdecken(tabelle):
    """Die Zeilen sind DA: einmal von oben nach unten aufbauen (emm1740,
    Nutzer 27.12.2026: "Gerne auch da animated die Liste befuellen von oben
    nach unten"). Laeuft der Holo-Scan dort schon, macht er es selbst."""
    if (getattr(tabelle, "_holo", None) is not None
            or not tabelle.isVisible() or not tabelle.rowCount()):
        return None
    return zeigen(tabelle, lambda: True)


class HinweisKasten(QWidget):
    """Grund der Leer-Hinweise mit Knopf: derselbe Kasten wie `LeerSchild`
    (emm1760)."""

    def paintEvent(self, ev):
        p = QPainter(self)
        platte(p, self.rect())
        p.end()


class LeerSchild(QWidget):
    """Kasten mitten in einer LEEREN Liste: was zu tun ist (emm1739).
    `sagen(zeile, unter)`; leere Zeile = weg. Stehen Zeilen da, malt er
    nichts. Klicks gehen durch."""

    def __init__(self, tabelle):
        super().__init__(tabelle)
        self._tab, self.texte = tabelle, ("", "")
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.hide()

    def sagen(self, zeile, unter=""):
        self.texte = (zeile, unter)
        if not zeile or self._tab.rowCount():
            return self.hide()
        g = self._tab.viewport().geometry()
        if g != self.geometry():
            self.setGeometry(g)
        self.show()
        self.raise_()
        self.update()

    def paintEvent(self, ev):
        if self._tab.rowCount():
            return
        p = QPainter(self)
        b, h = min(PLATTE[0], self.width() - 8), 88
        r = QRect((self.width() - b) // 2, (self.height() - h) // 2, b, h)
        platte(p, r)
        f = QFont(self.font())
        for text, px, ton, y in ((self.texte[0], 15, theme.TEXT, 16),
                                 (self.texte[1], 13, theme.AMBER, 46)):
            f.setPixelSize(px)
            f.setBold(px == 15)
            p.setFont(f)
            p.setPen(_farbe(ton))
            p.drawText(QRect(r.left() + 12, r.top() + y, b - 24, 26),
                       Qt.AlignCenter, p.fontMetrics().elidedText(
                           text, Qt.ElideRight, b - 24))
        p.end()


def zeigen(tabelle, stand, text=None, fertig=None, alt=None, bild_zu=None):
    """Die Animation in `tabelle` starten - None, wenn das Aussehen auf
    "Classic" steht oder zu wenig Platz ist."""
    v = tabelle.viewport()
    if not cockpit.BEWEGUNG or v.width() < 300 or v.height() < 160:
        return None
    return HoloScan(tabelle, stand, text, fertig, alt, bild_zu)
