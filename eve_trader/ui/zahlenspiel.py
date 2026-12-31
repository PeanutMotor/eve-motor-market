"""KLEINE BEWEGUNGEN BEI EINEM KLICK (emm1823).

NUTZER 28.12.2026: "Wenn man bsp auf shopping List auf suggestet quantity
drueckt, dass ... die zahlen so bisschen nach vorne kommen, sich aendern und
wieder zurueck in ihr kaestchen gehen als geaenderte Zahl". Aus sechs
gezeigten Entwuerfen gewaehlt: 1 Mengen, 2 geaenderte Preise, 3 Copy
multibuy, 4 Fill up freighter, 6 Auto build plan (dessen Haken malt
`SciReiter.haken_reihe`). Das Eis beim Einfrieren (5) wollte er nicht.

Nur AUSSEHEN: der neue Wert steht schon in der Tabelle, bevor sich etwas
bewegt; hier wird nur darueber gemalt. Klicks gehen durch, ein Klick oder
Rollen beendet es sofort. Bei "Classic" passiert nichts davon.
"""

import time

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import (QColor, QFontMetricsF, QGuiApplication,
                           QLinearGradient, QPainter, QPen, QPixmap)
from PySide6.QtWidgets import QWidget

from ..sprache import t
from . import cockpit, momente, theme
from .bewegung import erste_zahl, zwischenstand
from .cockpit import _farbe

TANZ_S = 1.0                        # eine Zahl: vor, drehen, zurueck
BLITZ_S = 1.1                       # eine Zeile mit neuem Preis
VERSATZ_S = 0.07                    # von Zeile zu Zeile
VERSATZ_SUMME_S = 1.4               # ... zusammen hoechstens
GROSS = 0.55                        # so viel groesser steht sie vorn
STRAHL_S = 0.75                     # der Strahl beim Kopieren
FUNKEN = 10                         # hoechstens so viele Lichtstreifen
SCHILD_S = 1.6
FRACHT_S = 2.6
FELDER = (15, 4)                    # der Frachtraum in Bloecken


def sanft(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def lage(u):
    """Eine Zahl waehrend ihres Tanzes, `u` 0..1 -> (wie weit vorn 0..1,
    wie weit auf dem neuen Wert 0..1). Erst vor, dann drehen, dann zurueck."""
    return (min(sanft(u / 0.25), sanft((1.0 - u) / 0.25)),
            sanft((u - 0.2) / 0.5))


def stand(tabelle, spalte, schluessel):
    """{Zeile (ueber `schluessel(tabelle, r)`): Text der Spalte} - VOR dem
    Neuzeichnen. None, wenn sich danach nichts bewegen soll. Steht derselbe
    Schluessel zweimal da, ist er keiner."""
    if not cockpit.BEWEGUNG or not tabelle.isVisible():
        return None
    aus, doppelt = {}, set()
    for r in range(tabelle.rowCount()):
        it = tabelle.item(r, spalte)
        k = schluessel(tabelle, r)
        if it is None or k is None:
            continue
        if k in aus:
            doppelt.add(k)
        aus[k] = it.text()
    return {k: v for k, v in aus.items() if k not in doppelt}


def geaendert(tabelle, spalte, schluessel, vorher):
    """[(Zeile, alter Text, neuer Text)] der SICHTBAREN Zeilen, deren Zahl
    jetzt eine andere ist. Wo vorher oder nachher keine Zahl stand ("\u2013"),
    gibt es nichts zu drehen."""
    aus, hoch = [], tabelle.viewport().height()
    for r in range(tabelle.rowCount()):
        y = tabelle.rowViewportPosition(r)
        if tabelle.isRowHidden(r) or y + tabelle.rowHeight(r) <= 0 or y >= hoch:
            continue
        it, alt = tabelle.item(r, spalte), vorher.get(schluessel(tabelle, r))
        if it is None or alt is None:
            continue
        a, b = erste_zahl(alt), erste_zahl(it.text())
        if a is None or b is None or a[0] == b[0]:
            continue
        aus.append((r, alt, it.text()))
    return aus


class ZahlenTanz(QWidget):
    """Liegt ueber der Tabelle. `art` "qty": Zeile fuer Zeile kommt die
    Zahl nach vorn, dreht golden auf den neuen Wert und geht zurueck.
    "price": die Zeile blitzt, gruen = gestiegen, rot = gefallen."""

    def __init__(self, tabelle, spalte, zeilen, art="qty"):
        super().__init__(tabelle)
        alt = getattr(tabelle, "_tanz", None)
        if alt is not None:
            alt.weg()
        tabelle._tanz = self
        self._tab, self._sp, self.zeilen, self.art = tabelle, spalte, zeilen, art
        self._je = TANZ_S if art == "qty" else BLITZ_S
        self._ab = min(VERSATZ_S if art == "qty" else 0.03,
                       VERSATZ_SUMME_S / max(1, len(zeilen)))
        self.uhr = 0.0                  # Sekunden
        self.dauer = self._je + self._ab * (len(zeilen) - 1)
        self._roll = tabelle.verticalScrollBar().value()
        self._quer = tabelle.horizontalScrollBar().value()
        self._grund = None
        self._t0 = time.monotonic()
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.NoFocus)
        self.setGeometry(tabelle.viewport().geometry())
        self._takt = QTimer(self)
        self._takt.setTimerType(Qt.PreciseTimer)
        self._takt.timeout.connect(self._weiter)
        self._takt.start(16)
        if getattr(tabelle, "_holo", None) is None:
            self._los()

    def _los(self):
        """Die Zellen bekommen ihren eigenen Grund (Auswahl, Toenung)."""
        d = self._tab.viewport().grab()
        bild, f = d.toImage(), d.devicePixelRatio()
        self._grund = []
        for r, _a, _b in self.zeilen:
            z = self._feld(r)
            x, y = int((z.x() + 2) * f), int((z.y() + 2) * f)
            self._grund.append(bild.pixelColor(x, y) if bild.valid(x, y)
                               else QColor(theme.PANEL))
        self._t0 = time.monotonic()
        self.show()
        self.raise_()

    def _feld(self, r):
        t_ = self._tab
        return QRect(t_.columnViewportPosition(self._sp),
                     t_.rowViewportPosition(r),
                     t_.columnWidth(self._sp), t_.rowHeight(r))

    def weg(self):
        self._takt.stop()
        if getattr(self._tab, "_tanz", None) is self:
            self._tab._tanz = None
        self.hide()
        self.deleteLater()

    def _gilt(self):
        """Steht noch da, worueber gemalt wird?"""
        t_ = self._tab
        if (not cockpit.BEWEGUNG or not t_.isVisible()
                or QGuiApplication.mouseButtons() != Qt.NoButton
                or t_.verticalScrollBar().value() != self._roll
                or t_.horizontalScrollBar().value() != self._quer
                or t_.viewport().geometry() != self.geometry()):
            return False
        for r, _a, neu in self.zeilen:
            it = t_.item(r, self._sp)
            if it is None or it.text() != neu:
                return False
        return True

    def _weiter(self):
        jetzt = time.monotonic()
        if self._grund is None:                 # der Holo-Scan laeuft noch
            if getattr(self._tab, "_holo", None) is None:
                if not self._gilt():
                    return self.weg()
                self._los()
            return
        self.uhr += momente.schritt(jetzt, self._t0)
        self._t0 = jetzt
        if self.uhr >= self.dauer or not self._gilt():
            return self.weg()
        self.update()

    def paintEvent(self, ev):
        if self._grund is None:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        vorn = []
        for i, (r, alt, neu) in enumerate(self.zeilen):
            u = (self.uhr - i * self._ab) / self._je
            if u >= 1.0:
                continue                        # die echte Zelle
            z = self._feld(r)
            p.fillRect(z.adjusted(0, 0, 0, -1), self._grund[i])
            if u <= 0.0:
                self._zahl(p, z, r, alt, 0.0)
            elif self.art == "qty":
                vorn.append((z, r, alt, neu, u))
            else:
                self._blitz(p, z, r, alt, neu, u)
        for z, r, alt, neu, u in vorn:          # ueber allen anderen Zeilen
            hoch, dreh = lage(u)
            self._zahl(p, z, r, zwischenstand(
                neu, erste_zahl(alt)[0], dreh), hoch)
        p.end()

    def _farbe_von(self, r):
        it = self._tab.item(r, self._sp)
        b = it.foreground()
        return b.color() if b.style() != Qt.NoBrush else QColor(theme.TEXT)

    def _zahl(self, p, z, r, text, hoch, ton=None):
        """`hoch` 0..1: wie weit die Zahl vor der Tabelle steht."""
        f = self._tab.item(r, self._sp).font()
        if not self._tab.item(r, self._sp).data(Qt.FontRole):
            f = self._tab.font()
        breit = QFontMetricsF(f).horizontalAdvance(text)
        k = 1.0 + GROSS * hoch
        rechts, mitte = z.right() - 8.0, z.center().y() + 0.5
        p.save()
        p.setFont(f)
        if hoch > 0:
            h = z.height() * (0.7 + 0.45 * hoch)
            karte = QRectF(rechts - breit * k - 8, mitte - h / 2,
                           breit * k + 16, h)
            p.fillRect(karte.translated(3 * hoch, 5 * hoch),
                       _farbe(Qt.black, 110 * hoch))
            p.fillRect(karte, _farbe(theme.PANEL2, 255 * hoch))
            p.setPen(QPen(_farbe(theme.AMBER, 230 * hoch), 1.4))
            p.drawRect(karte)
        a, b = QColor(ton) if ton else self._farbe_von(r), QColor(theme.AMBER)
        p.setPen(QColor(*(int(x + (y - x) * hoch) for x, y in zip(
            a.getRgb()[:3], b.getRgb()[:3]))))
        p.translate(rechts, mitte)
        p.scale(k, k)
        p.drawText(QRectF(-breit - 4, -z.height() / 2.0, breit + 4,
                          z.height()), int(Qt.AlignRight | Qt.AlignVCenter),
                   text)
        p.restore()

    def _blitz(self, p, z, r, alt, neu, u):
        a, b = erste_zahl(alt)[0], erste_zahl(neu)[0]
        ton = theme.GREEN if b > a else theme.RED
        kraft = min(sanft(u / 0.15), sanft((1.0 - u) / 0.6))
        p.fillRect(QRect(0, z.y(), self.width(), z.height() - 1),
                   _farbe(ton, 60 * kraft))
        p.fillRect(QRect(0, z.y(), 3, z.height() - 1), _farbe(ton, 255 * kraft))
        self._zahl(p, z, r, zwischenstand(neu, a, sanft(u / 0.6)), 0.0, ton)
        if kraft > 0.05:                        # der Pfeil links in der Zelle
            x, y, s = z.x() + 10.0, z.center().y() + 0.5, 4.5
            d = -s if b > a else s
            p.setPen(Qt.NoPen)
            p.setBrush(_farbe(ton, 255 * kraft))
            p.drawPolygon([QPointF(x - s, y - d * 0.7),
                           QPointF(x + s, y - d * 0.7),
                           QPointF(x, y + d * 0.9)])
            p.setBrush(Qt.NoBrush)


def tanzen(tabelle, spalte, schluessel, vorher, art="qty"):
    """Nach dem Neuzeichnen: was sich gegen `vorher` (`stand`) geaendert hat,
    bewegt sich. -> das Fenster darueber oder None."""
    try:
        if not vorher or not cockpit.BEWEGUNG or not tabelle.isVisible():
            return None
        zeilen = geaendert(tabelle, spalte, schluessel, vorher)
        return ZahlenTanz(tabelle, spalte, zeilen, art) if zeilen else None
    except RuntimeError:                        # Seite gibt es nicht mehr
        return None


# ---- Copy multibuy ---------------------------------------------------------
class KopiertSchild(QWidget):
    """Der Knopf sagt kurz, dass es geklappt hat."""

    def __init__(self, knopf):
        super().__init__(knopf)
        for w in knopf.findChildren(KopiertSchild):
            if w is not self:
                w.hide()
                w.deleteLater()
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setGeometry(knopf.rect())
        self.text, self._x = t("Copied \u2713"), 0.0
        self._uhr = cockpit._lauf(self, self._schritt, int(SCHILD_S * 1000))
        self._uhr.setEasingCurve(cockpit.QEasingCurve.Linear)
        self._uhr.finished.connect(self.deleteLater)
        self.show()
        self._uhr.start()

    def _schritt(self, v):
        self._x = float(v)
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setOpacity(min(sanft(self._x / 0.08), sanft((1 - self._x) / 0.2)))
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        p.fillRect(r, _farbe(theme.PANEL))
        p.fillRect(r, _farbe(theme.GREEN, 70))
        p.setPen(QPen(QColor(theme.GREEN), 1.6))
        p.drawRect(r)
        f = self.parentWidget().font()
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(theme.TEXT))
        p.drawText(r, Qt.AlignCenter, self.text)
        p.end()


def kopiert(knopf):
    """-> das Schild auf dem Knopf oder None."""
    try:
        if knopf is None or not cockpit.BEWEGUNG or not knopf.isVisible():
            return None
        return KopiertSchild(knopf)
    except RuntimeError:
        return None


class Funke(momente.Flug):
    """Ein Lichtstreifen von einer Zeile in den Knopf."""

    def _angekommen(self):
        self._da = True
        self.hide()
        self.deleteLater()
        if not momente.unterwegs(self.parentWidget(), self._knopf):
            kopiert(self._knopf)

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.drawPixmap(QRectF(self.rect()), self._bild,
                     QRectF(self._bild.rect()))
        p.end()


def _streifen(ton):
    pm = QPixmap(110, 8)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    for hoch, a in ((8, 60), (2, 255)):
        g = QLinearGradient(0, 0, 110, 0)
        g.setColorAt(0, _farbe(ton, 0))
        g.setColorAt(0.75, _farbe(ton, a))
        g.setColorAt(1, _farbe(ton, 0))
        p.fillRect(QRectF(0, 4 - hoch / 2, 110, hoch), g)
    p.end()
    return pm


class KopierStrahl(QWidget):
    """Der Strahl laeuft einmal ueber die Zeilen, die kopiert wurden."""

    def __init__(self, tabelle, zeilen):
        super().__init__(tabelle)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setGeometry(tabelle.viewport().geometry())
        self._tab, self.zeilen, self._x = tabelle, zeilen, 0.0
        self._roll = tabelle.verticalScrollBar().value()
        self._oben = min(y for y, _h in zeilen)
        self._unten = max(y + h for y, h in zeilen)
        self._uhr = cockpit._lauf(self, self._schritt, int(STRAHL_S * 1600))
        self._uhr.setEasingCurve(cockpit.QEasingCurve.Linear)
        self._uhr.finished.connect(self.deleteLater)
        self.show()
        self.raise_()
        self._uhr.start()

    def _schritt(self, v):
        self._x = float(v) * 1.6                # 1.0 = unten angekommen
        if self._tab.verticalScrollBar().value() != self._roll:
            self.hide()
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        y = self._oben + (self._unten - self._oben) * self._x
        for o, h in self.zeilen:
            nach = (y - (o + h / 2)) / max(1.0, self._unten - self._oben)
            if nach >= 0:
                p.fillRect(QRectF(0, o, self.width(), h - 1),
                           _farbe(theme.CYAN, 60 * max(0.0, 1 - nach / 0.6)))
        if self._x <= 1.0:
            g = QLinearGradient(0, y - 46, 0, y)
            g.setColorAt(0, _farbe(theme.CYAN, 0))
            g.setColorAt(1, _farbe(theme.CYAN, 80))
            p.fillRect(QRectF(0, y - 46, self.width(), 46), g)
            p.fillRect(QRectF(0, y - 1, self.width(), 2),
                       _farbe(theme.CYAN, 220))
        p.end()


def kopieren(fenster, tabelle, trifft, knopf):
    """Strahl ueber die kopierten, sichtbaren Zeilen (`trifft(zeile)`),
    Lichtstreifen in den Knopf, dann das Schild. -> Zahl der Streifen."""
    try:
        if (not cockpit.BEWEGUNG or not fenster.isVisible()
                or fenster.isMinimized() or not knopf.isVisible()):
            return 0
        v, zeilen = tabelle.viewport(), []
        if tabelle.isVisible():
            for r in range(tabelle.rowCount()):
                y, h = tabelle.rowViewportPosition(r), tabelle.rowHeight(r)
                if (not tabelle.isRowHidden(r) and 0 <= y < v.height()
                        and trifft(r)):
                    zeilen.append((y, h))
        if not zeilen:
            kopiert(knopf)
            return 0
        KopierStrahl(tabelle, zeilen)
        weite = max(1, zeilen[-1][0] + zeilen[-1][1] - zeilen[0][0])
        nimm = zeilen[::max(1, -(-len(zeilen) // FUNKEN))]
        bild = _streifen(theme.CYAN)
        for y, h in nimm:
            Funke(fenster, bild, v.mapTo(fenster, QPoint(
                int(v.width() * 0.7), int(y + h / 2 - 4))), knopf, theme.CYAN,
                int(STRAHL_S * 1000 * (y - zeilen[0][0]) / weite))
        return len(nimm)
    except RuntimeError:
        return 0


# ---- Fill up freighter -----------------------------------------------------
class Frachtraum(QWidget):
    """Der Laderaum ueber der Transport-Karte: was schon da war, steht; der
    Rest faellt in goldenen Bloecken von oben hinein. `von`, `bis` 0..1 =
    Fuellung der LETZTEN Fahrt."""

    def __init__(self, karte, von, bis):
        super().__init__(karte)
        for w in karte.findChildren(Frachtraum):
            if w is not self:
                w.weg()
        self.von = max(0.0, min(1.0, float(von)))
        self.bis = max(0.0, min(1.0, float(bis)))
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setGeometry(karte.rect().adjusted(2, 2, -2, -2))
        self.uhr, self._t0 = 0.0, time.monotonic()
        self._takt = QTimer(self)
        self._takt.setTimerType(Qt.PreciseTimer)
        self._takt.timeout.connect(self._weiter)
        self._takt.start(16)
        self.show()
        self.raise_()

    def weg(self):
        self._takt.stop()
        self.hide()
        self.deleteLater()

    def _weiter(self):
        jetzt = time.monotonic()
        self.uhr += momente.schritt(jetzt, self._t0)
        self._t0 = jetzt
        if (self.uhr >= FRACHT_S or not self.isVisible()
                or not cockpit.BEWEGUNG
                or QGuiApplication.mouseButtons() != Qt.NoButton):
            return self.weg()
        self.update()

    def anteil(self):
        """Die Zahl, die gerade dasteht (0..1)."""
        return self.von + (self.bis - self.von) * sanft(self.uhr / 1.7)

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setOpacity(min(sanft(self.uhr / 0.2),
                         sanft((FRACHT_S - self.uhr) / 0.4)))
        p.fillRect(self.rect(), _farbe(
            theme.PANEL if theme.THEME_HELL else theme.BG, 245))
        f = self.font()
        f.setPixelSize(15)
        f.setBold(True)
        p.setFont(f)
        voll = self.bis >= 0.95 and self.uhr > 1.7
        p.setPen(QColor(theme.GREEN if voll else theme.AMBER))
        p.drawText(QRect(14, 8, self.width() - 28, 24),
                   int(Qt.AlignLeft | Qt.AlignVCenter),
                   t("Last trip: {n} % full").format(
                       n=int(self.anteil() * 100 + 1e-6)))
        raum = QRectF(14, 38, self.width() - 28, self.height() - 52)
        p.setPen(QPen(_farbe(theme.CYAN, 170), 1.6))
        p.drawPolyline([raum.topLeft(), raum.bottomLeft(),
                        raum.bottomRight(), raum.topRight()])
        nx, ny = FELDER
        b, h = (raum.width() - 8) / nx, (raum.height() - 6) / ny
        alle = nx * ny
        alt, neu = round(self.von * alle), round(self.bis * alle)
        p.setClipRect(raum.adjusted(0, -8, 0, 0))
        for n in range(max(alt, neu)):
            x = raum.left() + 4 + (n % nx) * b
            y = raum.bottom() - 3 - (n // nx + 1) * h
            ton, a = theme.CYAN, 120
            if n >= alt:                        # kommt dazu
                u = (self.uhr - 0.25 - 1.0 * (n - alt) / max(1, neu - alt)) \
                    / 0.35
                if u <= 0:
                    continue
                y -= (y + h - raum.top() + 8) * (1 - sanft(u))
                ton, a = theme.AMBER, 235
            elif n >= neu:                      # weniger geladen als vorher
                a = 120 * (1 - sanft(self.uhr / 1.2))
            p.fillRect(QRectF(x + 1, y + 1, b - 2, h - 2), _farbe(ton, a))
        p.end()


def fracht_fuellen(karte, von, bis):
    """-> der Laderaum ueber der Transport-Karte oder None."""
    try:
        if (karte is None or not cockpit.BEWEGUNG or not karte.isVisible()
                or karte.width() < 160 or karte.height() < 90):
            return None
        return Frachtraum(karte, von, bis)
    except RuntimeError:
        return None
