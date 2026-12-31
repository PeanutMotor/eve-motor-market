"""BEWEGUNG UNTER DER MAUS UND HOCHZAEHLEN (emm1685).

NUTZER 26.12.2026: "ich finds richtig geil dass wenn man auf sellliste
klickt die ISK so hochzaehlen mit animations ... suche mal wo man sowas
noch ueberall einbringen kann", "ueberall wo man mit der Maus drueber
faehrt bewegt sich der Text ... an mehreren sinnvollen Stellen, nur nicht
in der Liste (Mitte), da ist arbeiten, da soll es ruhig zu gehen".

DIE REGEL: Rahmen, Karten, Knoepfe und Kacheln duerfen sich bewegen - eine
Tabelle oder ein Baum NIE. Alles haengt am Schalter "Look" (`cockpit`):
"Classic" steht still.

ZAHLEN DREHEN NUR BEIM OEFFNEN (emm1699, Nutzer 26.12.2026: "wenn man mit
der Maus ueber Total Profit die ISK zahl hover, dreht die Zahl so hoch ganz
schnell.. das mag ich nicht. Cool finde ich wenn die Zahlen hochdrehen wenn
man den Tab oder das Fenster oeffnet"). Unter der Maus bewegen sich nur noch
Winkel, Licht und Knopf-Text.

`text()` liefert immer sofort den echten Wert, nur GEMALT wird unterwegs.
"""

import re

from PySide6.QtCore import QEvent, QObject, QRectF, Qt
from PySide6.QtGui import (QAbstractTextDocumentLayout, QFontMetricsF,
                           QLinearGradient, QPainter, QPalette,
                           QTextDocument)
from PySide6.QtWidgets import QLabel, QPushButton, QWidget

from . import cockpit, theme

_TEILE = re.compile(r"<[^>]*>|([+\-\u2212]?)(\d[\d']*)(\.\d+)?")
# "5h 12m", "3 d", "14:05": eine Dauer zaehlt man nicht hoch
_DAUER = re.compile(r"\s?[hdms](?![a-zA-Z])|:")


def erste_zahl(text):
    """Die erste Zahl eines (auch HTML-)Textes -> (Wert, Treffer) oder None."""
    text = str(text or "")
    for m in _TEILE.finditer(text):
        if m.group(2) is None:
            continue                        # ein HTML-Zeichen, kein Inhalt
        if _DAUER.match(text, m.end()):
            return None
        n = float(m.group(2).replace("'", "") + (m.group(3) or ""))
        return (-n if m.group(1) in ("-", "\u2212") else n), m
    return None


def zwischenstand(text, von, anteil):
    """`text`, aber seine erste Zahl erst `anteil` (0-1) weit unterwegs."""
    z = erste_zahl(text)
    if z is None:
        return text
    ziel, m = z
    stellen = len(m.group(3) or ".") - 1
    n = von + (ziel - von) * anteil
    zahl = f"{abs(n):,.{stellen}f}".replace(",", "'")
    # das Vorzeichen des Ziels, auch unterwegs: kein "-0" und kein Wechsel
    vor = m.group(1) if (n < 0) == (ziel < 0) else ("-" if n < 0 else "")
    return text[:m.start()] + vor + zahl + text[m.end():]


def weggeblaettert(w, ev):
    """Ging der Tab (oder das Fenster) zu? Blendet nur eine Neurechnung das
    Label selbst aus und wieder ein, soll es NICHT noch einmal drehen."""
    return not ev.spontaneous() and not w.isHidden()


class ZaehlMixin:
    """Ein Label, dessen Zahl hochzaehlt: jedes Mal, wenn sein Tab oder
    Fenster aufgeht, und bei einem neuen Wert - nie unter der Maus
    (emm1699). VOR der Label-Klasse erben."""

    _za_uhr = None
    _za_lauf, _za_von, _za_gezeigt = 1.0, 0.0, False

    def _zaehlen_ab(self, von, dauer):
        if self._za_uhr is None:
            self._za_uhr = cockpit._lauf(self, self._za_schritt, dauer)
        self._za_uhr.stop()
        self._za_uhr.setDuration(dauer)
        self._za_von, self._za_lauf = von, 0.0
        cockpit._los(self._za_uhr)

    def drehen_ab(self, von, dauer=1100):
        """Die Zahl noch einmal von `von` her drehen lassen (emm1823)."""
        self._za_gezeigt = True
        self._zaehlen_ab(float(von), dauer)

    def _za_schritt(self, v):
        self._za_lauf = float(v)
        self.update()

    def setText(self, text):
        alt = erste_zahl(self.text())
        super().setText(text)
        neu = erste_zahl(self.text())
        if neu is None or not self.isVisible():
            return
        if alt is None or alt[0] != neu[0]:
            self._za_gezeigt = True
            self._zaehlen_ab(alt[0] if alt else 0.0, 700)

    def showEvent(self, ev):
        super().showEvent(ev)
        if (not self._za_gezeigt and not ev.spontaneous()
                and erste_zahl(self.text()) is not None):
            self._za_gezeigt = True
            self._zaehlen_ab(0.0, 1000)

    def hideEvent(self, ev):
        super().hideEvent(ev)
        self._za_gezeigt = self._za_gezeigt and not weggeblaettert(self, ev)

    def paintEvent(self, ev):
        text = self.text()
        if self._za_lauf >= 1.0 or erste_zahl(text) is None:
            super().paintEvent(ev)
            return
        text = zwischenstand(text, self._za_von, self._za_lauf)
        r = QRectF(self.contentsRect())
        p = QPainter(self)
        ton = self.palette().color(self.foregroundRole())
        if self.textFormat() == Qt.RichText or "</" in text:
            d = QTextDocument()
            d.setDocumentMargin(0)
            d.setDefaultFont(self.font())
            d.setHtml(text)
            d.setTextWidth(r.width())
            p.translate(r.left(), r.top()
                        + max(0.0, (r.height() - d.size().height()) / 2))
            k = QAbstractTextDocumentLayout.PaintContext()
            k.palette.setColor(QPalette.Text, ton)
            d.documentLayout().draw(p, k)
        else:
            p.setPen(ton)
            # am ENDWERT gemessen: die Schrift soll unterwegs nicht springen
            breit = QFontMetricsF(self.font()).horizontalAdvance(self.text())
            if breit > r.width() > 0:       # wie `KpiLabel`: lieber kleiner
                f = r.width() / breit
                p.translate(r.left(), r.center().y())
                p.scale(f, f)
                r = QRectF(0, -r.height() / f / 2, breit + 2, r.height() / f)
            p.drawText(r, int(self.alignment()), text)
        p.end()


class Zahl(ZaehlMixin, QLabel):
    """Ein gewoehnliches Label, dessen Zahl hochzaehlt."""


class FuellMixin:
    """Ein gemalter Balken, der sich beim Oeffnen von links fuellt.
    `_voll` (0-1) sagt, wie viel der Fuellung schon zu sehen ist."""

    _voll, _voll_uhr = 1.0, None

    def fuellen(self):
        if self._voll < 1.0:
            return
        if self._voll_uhr is None:
            self._voll_uhr = cockpit._lauf(self, self._voll_schritt, 700)
        self._voll = 0.0            # sofort, nicht erst beim ersten Takt
        cockpit._los(self._voll_uhr)

    def showEvent(self, ev):
        super().showEvent(ev)
        if not ev.spontaneous():
            self.fuellen()

    def _voll_schritt(self, v):
        self._voll = float(v)
        self.update()


class AnteilsBalken(FuellMixin, QWidget):
    """Ein Anteil (0-1) als Reihe kleiner Felder (emm1736, Market stats).
    Fuellt sich beim Oeffnen; `still` = beim ersten Zeigen schon voll (die
    Seite wurde nur neu gezeichnet)."""

    def __init__(self, anteil, ton="CYAN", still=False):
        super().__init__()
        self.anteil, self._ton, self._still = float(anteil), ton, still
        self.setFixedHeight(12)
        self.setMinimumWidth(60)

    def showEvent(self, ev):
        if self._still:
            self._still = False
            QWidget.showEvent(self, ev)
            return
        super().showEvent(ev)

    def felder(self):
        """(alle Felder, volle Felder) - auch der kleinste Anteil zeigt
        noch eines."""
        n = max(1, self.width() // 9)
        return n, max(1, round(n * min(1.0, self.anteil) * self._voll))

    def paintEvent(self, ev):
        n, voll = self.felder()
        p = QPainter(self)
        for i in range(n):
            p.fillRect(QRectF(i * 9, 0, 6.5, self.height()),
                       cockpit._farbe(getattr(theme, self._ton),
                                      120 + 135 * i / voll)
                       if i < voll else cockpit._farbe(theme.BORDER, 70))
        p.end()


class _Schein(QWidget):
    """Winkel und Lichtstreifen ueber einer Kachel; laesst jeden Klick
    durch."""

    def __init__(self, flaeche):
        super().__init__(flaeche)
        self._nah, self._licht = 0.0, 1.0
        self._ziel = 0.0
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self._uhr_nah = cockpit._lauf(self, self._naeher, 180)
        self._uhr_licht = cockpit._lauf(self, self._fahren, 650)
        self.setGeometry(flaeche.rect())
        flaeche.installEventFilter(self)

    def eventFilter(self, obj, ev):
        art = ev.type()
        if art == QEvent.Resize:
            self.setGeometry(obj.rect())
            self.raise_()
        elif art == QEvent.Enter and cockpit.BEWEGUNG:
            self._ziel = 1.0
            cockpit._los(self._uhr_nah)
            self._licht = 0.0
            cockpit._los(self._uhr_licht)
        elif art == QEvent.Leave and (self._ziel or self._nah):
            self._ziel = 0.0
            cockpit._los(self._uhr_nah)
        return False

    def _naeher(self, v):
        start = 1.0 - self._ziel
        self._nah = start + (self._ziel - start) * float(v)
        self.update()

    def _fahren(self, v):
        self._licht = float(v)
        self.update()

    def paintEvent(self, ev):
        if cockpit.KLASSISCH:
            return
        p = QPainter(self)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        lichtstreifen(p, r, self._licht)
        p.setRenderHint(QPainter.Antialiasing)
        cockpit._winkel(p, r, 7 + 16 * self._nah, theme.CYAN)
        p.end()


def kachel_beleben(flaeche):
    """Eine Kachel bekommt Winkel; unter der Maus wachsen sie und ein Licht
    faehrt durch."""
    flaeche._schein = _Schein(flaeche)
    return flaeche._schein


def lichtstreifen(p, r, lauf):
    """Ein heller Streifen, der von links nach rechts durch `r` faehrt."""
    if not 0.0 < lauf < 1.0:
        return
    b = 46
    x = r.left() - b + (r.width() + b) * lauf
    g = QLinearGradient(x, 0, x + b, 0)
    hell = cockpit._farbe(theme.CYAN if theme.THEME_HELL else theme.TEXT, 0)
    voll = cockpit._farbe(hell, 48 * (1.0 - lauf) + 10)
    g.setColorAt(0, hell)
    g.setColorAt(0.6, voll)
    g.setColorAt(1, hell)
    p.fillRect(QRectF(x, r.top(), b, r.height()) & r, g)


class Regung(QObject):
    """Ein Knopf unter der Maus: der Text rueckt ein Stueck, ein Licht
    faehrt durch. Als Filter, damit jeder Knopf seine Klasse und sein
    Stylesheet behaelt; gemalt wird nur, solange sich etwas bewegt."""

    WEIT = 5

    def __init__(self, knopf):
        super().__init__(knopf)
        self._k = knopf
        self._nah, self._ziel, self._licht = 0.0, 0.0, 1.0
        # Wer selbst malt (`NavKnopf`), fragt `schub()` in seinem eigenen
        # paintEvent - hier darf ihm nichts verschluckt werden.
        self._malt = type(knopf).paintEvent is QPushButton.paintEvent
        self._uhr_nah = cockpit._lauf(self, self._naeher, 170)
        self._uhr_licht = cockpit._lauf(self, self._fahren, 550)
        knopf.installEventFilter(self)

    def _naeher(self, v):
        start = 1.0 - self._ziel
        self._nah = start + (self._ziel - start) * float(v)
        self._k.update()

    def _fahren(self, v):
        self._licht = float(v)
        self._k.update()

    def rein(self):
        if cockpit.BEWEGUNG and self._k.isEnabled():
            self._ziel = 1.0
            cockpit._los(self._uhr_nah)
            self._licht = 0.0
            cockpit._los(self._uhr_licht)

    def raus(self):
        if self._ziel or self._nah:
            self._ziel = 0.0
            cockpit._los(self._uhr_nah)

    def eventFilter(self, obj, ev):
        art = ev.type()
        if art == QEvent.Enter:
            self.rein()
        elif art == QEvent.Leave:
            self.raus()
        elif art == QEvent.Paint and self._malt and self.laeuft():
            cockpit.knopf_malen(self._k, self.schub(), self._licht)
            return True
        return False

    def laeuft(self):
        return not cockpit.KLASSISCH and (self._nah > 0.0
                                          or self._licht < 1.0)

    def schub(self):
        """Wie weit der Text rueckt - nie weiter, als rechts Platz ist."""
        frei = self._k.width() - self._k.sizeHint().width()
        return self._nah * max(0, min(self.WEIT, frei))


def knoepfe_beleben(flaeche):
    """Jedem Knopf auf dieser Leiste oder Spalte seine Bewegung geben.
    Gerufen, wenn die Maus sie betritt - so sind auch Knoepfe dabei, die
    erst spaeter entstanden sind."""
    if not cockpit.BEWEGUNG:
        return
    for k in flaeche.findChildren(QPushButton):
        if k.text() and getattr(k, "_regung", None) is None:
            k._regung = Regung(k)
