"""KNOEPFE UND REITER IM SCI-FI-STIL (emm1694).

NUTZER 26.12.2026 zum Entwurf des Bauplan-Fensters: "schoen die buttons geil
machen usw" und "und geile animated buttons wenn man auf die verschiedenen
Tabs auch klickt und so". Schraege Ecken, Leuchtkanten, unter der Maus faehrt
ein Licht durch, ein Klick schlaegt eine Welle.

`SciHaut` legt sich als Filter UEBER einen vorhandenen Knopf und malt ihn -
Text, Symbol, Tooltip, Klick, Haken und Sperre bleiben die des Knopfes.
"Classic" malt nichts davon, "ohne Bewegung" laesst alles stillstehen
(`cockpit.BEWEGUNG`). Farben nur aus `theme`.
"""

import math
import re
from functools import lru_cache

from PySide6.QtCore import (QEvent, QObject, QPointF, QRect, QRectF, QSize,
                            Qt, QTimer)
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QLinearGradient,
                           QPainter, QPainterPath, QPen, QPixmap,
                           QRadialGradient)
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QLabel, QMessageBox,
                               QPushButton, QTabBar, QToolBar)

from . import cockpit, icons, theme
from .cockpit import _farbe
from .tooltips import ohne_regel


def schraeg(r, k):
    """Rechteck mit zwei schraegen Ecken (links oben, rechts unten)."""
    pf = QPainterPath()
    pf.moveTo(r.left() + k, r.top())
    pf.lineTo(r.right(), r.top())
    pf.lineTo(r.right(), r.bottom() - k)
    pf.lineTo(r.right() - k, r.bottom())
    pf.lineTo(r.left(), r.bottom())
    pf.lineTo(r.left(), r.top() + k)
    pf.closeSubpath()
    return pf


def symbol(icon, ton, dpr, g=18):
    """Das Symbol in EINER Farbe."""
    pm = icon.pixmap(QSize(g, g), dpr)
    if pm.isNull():
        return pm
    aus = QPixmap(pm.size())
    aus.setDevicePixelRatio(pm.devicePixelRatio())
    aus.fill(Qt.transparent)
    p = QPainter(aus)
    p.drawPixmap(0, 0, pm)
    p.setCompositionMode(QPainter.CompositionMode_SourceIn)
    p.fillRect(QRect(0, 0, pm.width(), pm.height()), QColor(ton))
    p.end()
    return aus


def flaeche_malen(p, r, ton, voll=False, an=0.0, nah=0.0, k=9):
    """Grund und Kanten. `an` 0..1 = eingeschaltet, `nah` 0..1 = Maus da."""
    pf = schraeg(r, k)
    g = QLinearGradient(r.topLeft(), r.bottomRight() if voll else r.topRight())
    if voll:
        g.setColorAt(0, _farbe(QColor(ton).lighter(100 + int(14 * nah))))
        g.setColorAt(1, _farbe(QColor(ton).darker(135 - int(18 * nah))))
    else:
        g.setColorAt(0, _farbe(ton, 52 + 68 * an + 30 * nah))
        g.setColorAt(0.55, _farbe(ton, 14 + 42 * an + 18 * nah))
        g.setColorAt(1, _farbe(ton, 6 + 20 * an + 12 * nah))
    p.fillPath(pf, g)
    schein = max(an, nah, 1.0 if voll else 0.0)
    if schein > 0:
        for dick, al in ((5, 26), (3, 46)):
            p.setPen(QPen(_farbe(ton, al * schein), dick))
            p.drawPath(pf)
    p.setPen(QPen(_farbe(QColor(ton).lighter(125) if voll else ton,
                         130 + 125 * schein), 1.2))
    p.drawPath(pf)
    if not voll:                                # Leuchtkanten
        lang = min(18 + 22 * nah + 6 * an, r.width() / 2 - k)
        p.setPen(QPen(_farbe(ton), 2.4))
        p.drawLine(QPointF(r.left() + k, r.top()),
                   QPointF(r.left() + k + lang, r.top()))
        p.drawLine(QPointF(r.right() - k, r.bottom()),
                   QPointF(r.right() - k - lang, r.bottom()))
    return pf


def welle_malen(p, pf, r, ort, lauf, ton):
    """Der Lichtimpuls eines Klicks: ein Ring laeuft vom Mauspunkt weg."""
    if not 0.0 < lauf < 1.0:
        return
    p.save()
    p.setClipPath(pf)
    weit = max(24.0, r.width() * 0.75 * lauf)
    g = QRadialGradient(ort, weit)
    g.setColorAt(0, _farbe(ton, 0))
    g.setColorAt(0.72, _farbe(ton, 20 * (1 - lauf)))
    g.setColorAt(0.9, _farbe(ton, 190 * (1 - lauf)))
    g.setColorAt(1, _farbe(ton, 0))
    p.fillRect(r, g)
    p.restore()


def beschriften(p, r, text, icon, ton_text, ton_icon, font, dpr, links=False,
                schub=0.0, platz=28):
    """Symbol und Text, mittig (oder links). Zu lang -> kleiner, nie
    abgeschnitten."""
    fm = QFontMetricsF(font)
    g = 0 if icon is None or icon.isNull() else 18
    breit = fm.horizontalAdvance(text)
    frei = max(10.0, r.width() - platz - (g + 8 if g else 0))
    if breit > frei:
        font = QFont(font)
        font.setPixelSize(max(9, int(font.pixelSize() * frei / breit)))
        fm = QFontMetricsF(font)
        breit = fm.horizontalAdvance(text)
    ganz = breit + (g + (8 if text else 0) if g else 0)
    x = r.left() + 14 if links else r.center().x() - ganz / 2
    x += schub
    if g:
        p.drawPixmap(QPointF(x, r.center().y() - g / 2),
                     symbol(icon, ton_icon, dpr, g))
        x += g + 8
    p.setFont(font)
    p.setPen(QColor(ton_text))
    p.drawText(QRectF(x, r.top(), breit + 4, r.height()),
               Qt.AlignVCenter | Qt.AlignLeft, text)
    return ganz


def _schrift(w, mehr=0):
    f = QFont(w.font())
    px = f.pixelSize()
    if px <= 0:
        px = int(round(QFontMetricsF(f).height() / 1.33))
    f.setPixelSize(px + mehr)
    f.setBold(True)
    return f


class SciHaut(QObject):
    """Malt einen vorhandenen QPushButton neu.

    `ton`: Name einer Farbe aus `theme` oder Funktion(knopf) -> Name.
    `rang`: "haupt" (gefuellt, der EINE wichtige Knopf), "normal", "klein"
    (Hoehe unangetastet), "auswahl" (Automatik-Dropdown: was es ist, was
    gewaehlt ist, voller Pfeil-Block). `nur_ohne_css`: sobald jemand dem Knopf ein
    anderes Stylesheet gibt (Blinken), malt wieder Qt.
    `aus_css` (emm1703, die Seiten des Hauptfensters): Farbe und Fuellung
    kommen bei JEDEM Malen aus dem Stylesheet, das der Knopf gerade traegt.
    Blinken, Warnfarbe und Loeschen-Rot wirken so unveraendert weiter."""

    HOCH = {"haupt": 40, "normal": 34, "auswahl": 46}

    def __init__(self, knopf, ton="CYAN", rang="normal", nur_ohne_css=False,
                 aus_css=False):
        super().__init__(knopf)
        self._aus_css = aus_css
        self._k, self._ton, self.rang = knopf, ton, rang
        self._css = (ohne_regel(knopf.styleSheet()) if nur_ohne_css
                     else None)
        self._nah, self._ziel, self._licht, self._welle = 0.0, 0.0, 1.0, 1.0
        self._ort = QPointF(0, 0)
        self._uhr_nah = cockpit._lauf(self, self._naeher, 170)
        self._uhr_licht = cockpit._lauf(self, self._fahren, 550)
        self._uhr_welle = cockpit._lauf(self, self._schlagen, 520)
        knopf._regung = self            # keine zweite Bewegung (bewegung.py)
        if rang in self.HOCH:
            knopf.setMinimumHeight(self.HOCH[rang])
        knopf.setCursor(Qt.PointingHandCursor)
        knopf.installEventFilter(self)

    # -- Bewegung
    def _naeher(self, v):
        start = 1.0 - self._ziel
        self._nah = start + (self._ziel - start) * float(v)
        self._k.update()

    def _fahren(self, v):
        self._licht = float(v)
        self._k.update()

    def _schlagen(self, v):
        self._welle = float(v)
        self._k.update()

    def laeuft(self):
        return False                    # `NavKnopf` fragt das

    def malt(self):
        """Ist gerade diese Haut zu sehen (und nicht Qt)?"""
        return not cockpit.KLASSISCH and (
            self._css is None
            or ohne_regel(self._k.styleSheet()) == self._css)

    def eventFilter(self, obj, ev):
        art = ev.type()
        if art == QEvent.Paint:
            pfeil = getattr(self._k, "_dropdown_pfeil1071", None)
            if pfeil is not None and pfeil.isHidden() != self.malt():
                # die Haut malt den Pfeil selbst - sonst laegen zwei da
                QTimer.singleShot(0, pfeil,
                                  lambda: pfeil.setHidden(self.malt()))
            if self.malt():
                self._malen()
                return True
        elif art == QEvent.Enter and self._k.isEnabled():
            self._ziel = 1.0
            cockpit._los(self._uhr_nah)
            self._licht = 0.0
            cockpit._los(self._uhr_licht)
        elif art == QEvent.Leave and (self._ziel or self._nah):
            self._ziel = 0.0
            cockpit._los(self._uhr_nah)
        elif art == QEvent.MouseButtonPress and self._k.isEnabled():
            self._ort = QPointF(ev.position())
            self._welle = 0.0
            cockpit._los(self._uhr_welle)
        return False

    def ton(self):
        name = self._ton(self._k) if callable(self._ton) else self._ton
        if self._aus_css:
            name = (_NAME_TON.get(self._k.objectName())
                    or css_ton(self._k.styleSheet(), theme.AMBER)[0] or name)
        return getattr(theme, name)

    def gefuellt(self):
        """Volle Flaeche: der EINE wichtige Knopf, oder er blinkt gerade."""
        return self.rang == "haupt" or (self._aus_css and (
            # im Aus-Takt des Blinkens (`_blink_rahmen`) nicht - ein immer
            # goldener Knopf koennte sonst nicht blinken (emm1711)
            self._k.objectName() == "Primary"
            and "border:2px solid transparent" not in self._k.styleSheet()
            or css_ton(self._k.styleSheet(), theme.AMBER)[1]))

    def _malen(self):
        k = self._k
        frei = k.isEnabled()
        ton = self.ton() if frei else theme.MUTED
        voll = self.gefuellt() and frei
        wahl = isinstance(k, QComboBox)         # Auswahl statt Knopf
        an = 1.0 if (not wahl and k.isCheckable() and k.isChecked()
                     or getattr(k, "_aktiv", False)) else 0.0
        r = QRectF(k.rect()).adjusted(1.5, 1.5, -1.5, -1.5)
        p = QPainter(k)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        if not wahl and k.isDown():
            r = r.adjusted(1, 1, -1, -1)
        if self.rang == "auswahl" and wahl:
            an = 0.55
        pf = flaeche_malen(p, r, ton, voll, an if frei else 0.0,
                           self._nah if frei else 0.0,
                           6 if r.height() < 30 else 9)
        if 0.0 < self._licht < 1.0:
            from .bewegung import lichtstreifen
            p.save()
            p.setClipPath(pf)
            lichtstreifen(p, r, self._licht)
            p.restore()
        welle_malen(p, pf, r, self._ort, self._welle,
                    theme.BG if voll else ton)
        if self.rang == "auswahl" and wahl:
            self._auswahl_malen(p, pf, r, ton, frei)
            p.end()
            return
        text = (k.text() if not wahl
                else k.currentText() or k.placeholderText())
        text = text.replace("&&", "\0").replace("&", "").replace("\0", "&")
        text = text.replace("\u22ef", "").strip()
        if not wahl and not k.icon().isNull():  # Symbol nicht doppelt
            text = text.lstrip("\u21bb\u2b07 ")
        menue = wahl or k.menu() is not None
        bild = k.itemIcon(k.currentIndex()) if wahl else k.icon()
        farbe = theme.BG if voll else (theme.TEXT if frei else theme.MUTED)
        ganz = beschriften(p, r, text, bild, farbe,
                           theme.BG if voll else ton,
                           _schrift(k, 2 if self.rang == "haupt" and frei
                                    else 0),
                           k.devicePixelRatioF(),
                           schub=3 * self._nah if frei else 0.0,
                           platz=46 if menue else _platz(k.width()))
        if menue:                               # kleines Dreieck
            x, y = r.right() - 18, r.center().y() - 2
            d = QPainterPath()
            d.moveTo(x, y)
            d.lineTo(x + 9, y)
            d.lineTo(x + 4.5, y + 5.5)
            d.closeSubpath()
            p.fillPath(d, _farbe(ton))
        if voll and r.width() - ganz > 120:
            cockpit._streifen(p, r.right() - 46, r.center().y() - 4.5,
                              theme.BG)
        if k.hasFocus() and k.focusPolicy() != Qt.NoFocus:
            p.setPen(QPen(_farbe(theme.BG if voll else theme.TEXT, 150), 1,
                          Qt.DotLine))
            p.drawPath(schraeg(r.adjusted(4, 4, -4, -4), 6))
        p.end()


    PFEIL = 42                          # Breite des Pfeil-Blocks

    def _auswahl_malen(self, p, pf, r, ton, frei):
        """Automatik-Dropdown (emm1706): links Symbol, klein WAS es ist und
        gross, was gewaehlt ist; rechts ein voller Block mit Pfeil."""
        k = self._k
        x = r.right() - self.PFEIL
        p.save()
        p.setClipPath(pf)
        p.fillRect(QRectF(x, r.top(), self.PFEIL, r.height()),
                   _farbe(QColor(ton).lighter(100 + int(14 * self._nah))))
        p.restore()
        p.setPen(QPen(QColor(theme.BG), 2.6, Qt.SolidLine, Qt.RoundCap,
                      Qt.RoundJoin))
        mx, my = x + self.PFEIL / 2, r.center().y()
        p.drawPolyline([QPointF(mx - 7, my - 3), QPointF(mx, my + 4),
                        QPointF(mx + 7, my - 3)])
        bild = k.itemIcon(k.currentIndex())
        if bild.isNull() and k.count():
            bild = k.itemIcon(0)
        g = 20
        pm = symbol(bild, ton, k.devicePixelRatioF(), g)
        if not pm.isNull():
            s = pm.deviceIndependentSize()
            p.drawPixmap(QPointF(r.left() + 14 + (g - s.width()) / 2,
                                 my - s.height() / 2), pm)
        text = k.currentText() or k.placeholderText()
        kopf, _d, wert = text.partition(": ")
        links = r.left() + 14 + g + 12 + 3 * self._nah
        frei_b = x - links - 10
        f = _schrift(k)
        f.setPixelSize(15)
        gross = wert[:1].upper() + wert[1:] if wert else kopf
        breit = QFontMetricsF(f).horizontalAdvance(gross)
        if breit > frei_b:
            f.setPixelSize(max(11, int(15 * frei_b / breit)))
        feld = QRectF(links, r.top(), frei_b, r.height())
        if wert:
            fk = QFont(f)
            fk.setPixelSize(11)
            fk.setLetterSpacing(QFont.AbsoluteSpacing, 1.5)
            p.setFont(fk)
            p.setPen(QColor(ton))
            p.drawText(feld.adjusted(0, 5, 0, -r.height() / 2 + 1),
                       Qt.AlignVCenter | Qt.AlignLeft, kopf.upper())
            feld = feld.adjusted(0, r.height() / 2 - 4, 0, -3)
        p.setFont(f)
        p.setPen(QColor(theme.TEXT if frei else theme.MUTED))
        p.drawText(feld, Qt.AlignVCenter | Qt.AlignLeft, gross)


def sci(knopf, ton="CYAN", rang="normal", **kw):
    """Einem Knopf die Haut geben (hoechstens eine)."""
    alt = getattr(knopf, "_sci", None)
    if alt is not None:
        return alt
    knopf._sci = SciHaut(knopf, ton, rang, **kw)
    return knopf._sci


# ---- Das Hauptfenster (emm1703) -------------------------------------------
# Nutzer 26.12.2026 am Vorher/Nachher-Bild von My build plans und Shopping
# list ("Soll ich die Knoepfe so in ganz Eve MoMa einbauen?"): "Ja,
# einbauen". Listen bleiben, wie sie sind.
_NAME_TON = {"NavTab": "AMBER", "Primary": "AMBER", "Danger": "RED"}
_REGEL = re.compile(r"([^{}]*)\{([^{}]*)\}")
_HEX = re.compile(r"#[0-9A-Fa-f]{6}\b")


def _grund(css):
    """Die Angaben in RUHE - ohne `:hover`, `:checked`, `:disabled`."""
    css = ohne_regel(css)                       # emm1741
    if "{" not in css:
        return css
    return ";".join(b for s, b in _REGEL.findall(css) if ":" not in s)


@lru_cache(maxsize=512)
def css_ton(css, _thema=None):
    """(Name der Farbe oder None, gefuellt?) eines Stylesheets."""
    rahmen, flaeche, schrift = "", "", ""
    for teil in _grund(css).split(";"):
        name, _d, wert = teil.partition(":")
        name = name.strip()
        if name.startswith("border") and "radius" not in name:
            rahmen = wert if _HEX.search(wert) else rahmen
        elif name.startswith("background"):
            flaeche = wert
        elif name == "color":
            schrift = wert
    farben = {getattr(theme, n).lower(): n for n in
              ("AMBER", "RED", "GREEN", "VIOLET", "BLUE")}
    farben[theme.AMBER_DIM.lower()] = "AMBER"
    voll = False
    for wo in (flaeche, rahmen, schrift):
        m = _HEX.search(wo)
        n = farben.get(m.group(0).lower()) if m else None
        if n:
            voll = wo is flaeche
            return n, voll
    return None, voll


class ListenHaut(QObject):
    """Dieselbe Haut fuer die kleinen Knoepfe IN den Listen (emm1760, Nutzer
    27.12.2026 am Vorher/Nachher-Bild: "Ja, einbauen").

    EINE Haut fuer alle, ohne Bewegung, jedes Aussehen wird einmal gemalt und
    danach nur noch hingelegt. Mit `SciHaut` je Knopf brauchte ein Rollschritt
    bei 250 Zeilen 92 statt 39 ms (gemessen). Farbe und Fuellung kommen wie
    dort aus dem Stylesheet, "Classic" malt weiter Qt."""

    def __init__(self):
        super().__init__()
        self._bilder = {}

    @staticmethod
    def farbe(k):
        """(Name der Farbe, gefuellt?). Der EINE goldene Knopf in einer
        leeren Liste ist gefuellt, im Aus-Takt des Blinkens nur Umriss."""
        name, voll = css_ton(k.styleSheet(), theme.AMBER)
        name = _NAME_TON.get(k.objectName()) or name or "CYAN"
        if k.objectName() == "Primary":
            voll = not getattr(k, "_takt_aus", False)
        return name, voll and k.isEnabled()

    def bild(self, k, nah=None):
        """Das fertige Bild des Knopfs, wie er gerade dasteht."""
        frei, unten, dpr = k.isEnabled(), k.isDown(), k.devicePixelRatioF()
        nah = frei and (k.underMouse() if nah is None else nah)
        name, voll = self.farbe(k)
        icon, f = k.icon(), k.font()
        merk = getattr(k, "_symbol1760", None)
        if merk is None or merk[0] != icon.cacheKey():
            merk = k._symbol1760 = (icon.cacheKey(), 0 if icon.isNull() else
                                    icon.pixmap(QSize(18, 18), dpr).cacheKey())
        key = (getattr(theme, name), voll, k.text(), merk[1], k.width(), k.height(), frei, unten,
               nah, dpr, f.pixelSize(), f.pointSizeF(), theme.BG, theme.TEXT)
        pm = self._bilder.get(key)
        if pm is not None:
            return pm
        if len(self._bilder) > 500:
            self._bilder.clear()
        ton = getattr(theme, name) if frei else theme.MUTED
        pm = QPixmap(k.size() * dpr)
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        r = QRectF(k.rect()).adjusted(1.5, 1.5, -1.5, -1.5)
        if unten:
            r = r.adjusted(1, 1, -1, -1)
        flaeche_malen(p, r, ton, voll, 0.0, 1.0 if nah else 0.0, 6)
        beschriften(p, r, k.text().replace("&", "").strip(), icon,
                    theme.BG if voll else theme.TEXT if frei else theme.MUTED,
                    theme.BG if voll else ton, _schrift(k), dpr,
                    platz=_platz(k.width()))
        p.end()
        self._bilder[key] = pm
        return pm

    def eventFilter(self, k, ev):
        if ev.type() != QEvent.Paint or cockpit.KLASSISCH:
            return False
        p = QPainter(k)
        p.drawPixmap(0, 0, self.bild(k))
        p.end()
        return True


_LISTEN_HAUT = None


def listen_haut(knopf):
    """Einem Knopf in einer Listenzeile die ruhige Haut geben."""
    global _LISTEN_HAUT
    if _LISTEN_HAUT is None:
        _LISTEN_HAUT = ListenHaut()
    if getattr(knopf, "_sci", None) is None:
        knopf._sci = _LISTEN_HAUT
        knopf.installEventFilter(_LISTEN_HAUT)
        breit_genug(knopf, immer=True)
    return _LISTEN_HAUT


def _platz(breit):
    """Luft neben der Schrift. Kleine Knoepfe bekommen weniger, sonst wuerde
    dort die Schrift kleiner ("Add")."""
    return 24 if breit >= 110 else 14


def in_liste(w):
    """Steckt `w` in einer Tabelle oder einem Baum? Dort bleibt es ruhig."""
    while w is not None:
        if isinstance(w, QAbstractItemView):
            return True
        w = w.parentWidget()
    return False


def _in_karte(w):
    while w is not None:
        if w.objectName() in ("Card", "MsDocCard"):
            return True
        w = w.parentWidget()
    return False


def passt(b, ohne=None):
    """Ist das ein gewoehnlicher Knopf mit Beschriftung? Nicht: Knoepfe in
    Listen und in den Zeilen-Karten von `ohne` (dem Industry-Stapel: Plaene,
    Strukturen, Doctrines), die leisen Knoepfe oben rechts, Links ohne
    Rahmen, die Marken der Legende und die kleinen On/Off-Schalter."""
    if (type(b) is not QPushButton or getattr(b, "_sci", None) is not None
            or getattr(b, "_regung", None) is False or b.isFlat()
            or sum(z.isalpha() for z in b.text()) < 2
            or b.maximumHeight() < 24):
        return False
    css = ohne_regel(b.styleSheet())            # emm1741
    ruhe = _grund(css).replace(" ", "")
    ohne_grund = not css_ton(css, theme.AMBER)[1] and not any(
        f in ruhe for f in ("background:#", "background-color:#"))
    if (css == theme.leiser_knopf() or "font-size:11px" in ruhe
            or ("border:none" in ruhe and ohne_grund)
            # Ueberschriften zum Aufklappen - aber nicht die Auswahl oben
            or ("text-align:left" in ruhe and "\u25be" not in b.text())):
        return False
    if in_liste(b):
        return False
    return not (ohne is not None and ohne.isAncestorOf(b) and _in_karte(b))


def knoepfe_sci(grund, ohne=None):
    """Jedem gewoehnlichen Knopf unter `grund` die Haut geben. Darf beliebig
    oft laufen - wer sie schon hat, wird uebergangen."""
    for b in grund.findChildren(QPushButton):
        if not passt(b, ohne):
            continue
        haupt = b.objectName() == "Primary" and _in_holokarte(b)
        sci(b, "CYAN", "haupt" if haupt else "klein", aus_css=True)
        breit_genug(b)


_MELDUNG = {QMessageBox.Question: ("help", "CYAN"),
            QMessageBox.Information: ("info", "CYAN"),
            QMessageBox.Warning: ("warning", "AMBER"),
            QMessageBox.Critical: ("ban", "RED")}


def meldung_symbol(box):
    """Das Symbol einer Meldung aus dem Satz von Eve MoMa statt des bunten
    von Windows (emm1767). "Classic" behaelt das alte."""
    was = _MELDUNG.get(box.icon())
    if was is None or cockpit.KLASSISCH:
        return
    # nur das Bild tauschen: `setIconPixmap` misst das Fenster beim Zeigen
    # neu, OHNE unsere Kopfzeile - sie lag dann ueber dem Text
    feld = box.findChild(QLabel, "qt_msgboxex_icon_label")
    if feld is not None and not feld.pixmap().isNull():
        feld.setPixmap(icons.pixmap(
            was[0], getattr(theme, was[1]),
            round(feld.pixmap().deviceIndependentSize().height())))


def dialog_haut(dlg):
    """Dieselben Knoepfe in jedem kleinen Fenster (gerufen, sobald es
    erscheint). Der Bauplan macht das selbst (`bauplan_seite`)."""
    if isinstance(dlg, QMessageBox):
        meldung_symbol(dlg)
    if getattr(dlg, "_seite1694", None) is None:
        knoepfe_sci(dlg)


def _in_holokarte(w):
    return isinstance(w.parentWidget(), cockpit.HoloKarte)


def breit_genug(b, immer=False):
    """Mindestbreite, bei der die Schrift ihre Groesse behaelt. Nicht in der
    Kopfleiste (sie quetscht nie, sie legt hinter "»" ab - und legte im noch
    nicht gezeigten Fenster dadurch den Hub ab) und nicht in der rechten
    Spalte: dort duerfen Knoepfe schrumpfen (emm501), die Karte gibt die
    Breite vor."""
    p = b.parentWidget()
    while p is not None and not p.isWindow() and not immer:
        if isinstance(p, (QToolBar, cockpit.HoloKarte)):
            return
        p = p.parentWidget()
    fm = QFontMetricsF(_schrift(b))
    text = b.text().replace("&", "").strip()
    soll = fm.horizontalAdvance(text) + (0 if b.icon().isNull() else 26)
    soll += 46 if b.menu() is not None else _platz(soll + 24)
    soll = int(soll) + 6
    if b.minimumWidth() < soll <= b.maximumWidth():
        b.setMinimumWidth(soll)


class SciReiter(QTabBar):
    """Die Reiter eines `QTabWidget` als breite Sci-Fi-Knoepfe. Beim Wechsel
    faehrt das Licht von links in den neuen Reiter, und eine Leuchtlinie
    gleitet vom alten hinueber. VOR dem ersten Reiter einsetzen.

    SCHRITTE (emm1700, Nutzer 26.12.2026: "Die Tabs im Bauplan gerne etwas
    hervorheben damit man sieht dass man die abarbeiten muss", aus drei
    Bildern "Tabs 2"): Amber, jeder mit seiner Nummer, der offene gefuellt.
    Gezaehlt werden nur sichtbare Reiter."""

    HOCH = 48
    NUMMER = 22                         # Durchmesser des Kreises
    TON = "AMBER"
    LUFT = 3                            # halbe Luecke zwischen zwei Reitern

    def wheelEvent(self, ev):
        """DAS MAUSRAD WECHSELT KEINEN REITER (emm1904). NUTZER 31.12.2026:
        "shopping List hat sich gerade von alleine geleert?" - Qt blaettert
        beim Rollen ueber den Reitern weiter, er stand auf den leeren
        Favourites. Das Rad gehoert der Bildlaufleiste."""
        ev.ignore()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setExpanding(True)
        self.setDrawBase(False)
        self.setMouseTracking(True)
        self.setUsesScrollButtons(True)
        self.setElideMode(Qt.ElideNone)
        self.setCursor(Qt.PointingHandCursor)
        self._maus, self._nah, self._ziel = -1, 0.0, 0.0
        self._weit, self._welle, self._ort = 1.0, 1.0, QPointF(0, 0)
        self._von = QRectF()
        self._zuletzt = -1
        self._uhr_nah = cockpit._lauf(self, self._naeher, 170)
        self._uhr = cockpit._lauf(self, self._fahren, 420)
        self._uhr_welle = cockpit._lauf(self, self._schlagen, 560)
        self.currentChanged.connect(lambda i: self._gewechselt(i))
        # emm1717: fertige Schritte und das Licht zum naechsten
        self._fertig, self._seit = {}, None
        self._impuls, self._imp_von, self._imp_nach = 1.0, -1, -1
        self._uhr_impuls = cockpit._lauf(self, self._impuls_schritt, 1500)
        self._uhr_impuls.setEasingCurve(cockpit.QEasingCurve.Linear)
        # emm1823: Haken springen nacheinander herein
        self._reihe, self._reihe_ms = {}, 0.0
        self._uhr_reihe = cockpit._lauf(self, self._reihe_schritt, 1000)
        self._uhr_reihe.setEasingCurve(cockpit.QEasingCurve.Linear)

    # -- fertige Schritte (emm1717)
    # NUTZER 27.12.2026: "besonders der Fertig-Moment, dass auch ein gruener
    # Haken im Tab selbst erscheint, nicht nur in der Checkliste".
    RUHE_S = 12.0                       # so lange kein Licht nach dem Oeffnen

    def fertig_setzen(self, je):
        """`je` = {Index: True / False / None}. Wird ein Schritt fertig,
        waehrend man zusieht, laeuft ein Licht zum naechsten offenen.
        NICHT beim Oeffnen: dann kommen Jobs und Blaupausen erst herein, und
        ein laengst fertiger Schritt saehe aus wie eben erledigt."""
        import time
        jetzt = time.monotonic()
        if self._seit is None:
            self._seit = jetzt
        if je == self._fertig:
            return None
        neu = [i for i, ja in sorted(je.items())
               if ja and self._fertig.get(i) is False]
        self._fertig = dict(je)
        self.update()
        if (not neu or not self.isVisible() or cockpit.KLASSISCH
                or jetzt - self._seit < self.RUHE_S):
            return None
        von = neu[-1]
        offen = [i for i in range(self.count())
                 if self.isTabVisible(i) and not je.get(i)]
        nach = next((i for i in offen if i > von), von)
        self._imp_von, self._imp_nach, self._impuls = von, nach, 0.0
        cockpit._los(self._uhr_impuls)
        return von, nach

    def _impuls_schritt(self, v):
        self._impuls = float(v)
        self.update()

    # -- nach "Auto build plan" (emm1823, Nutzer 28.12.2026: Entwurf 6)
    HAKEN_ABSTAND, HAKEN_MS = 260, 560

    def haken_reihe(self):
        """Jeder schon fertige Reiter bekommt seinen Haken noch einmal, einer
        nach dem anderen. -> wie viele."""
        fertig = [i for i in range(self.count())
                  if self.isTabVisible(i) and self._fertig.get(i)]
        if (not fertig or not self.isVisible() or not cockpit.BEWEGUNG
                or not self.NUMMER):
            return 0
        self._reihe = {i: n * self.HAKEN_ABSTAND for n, i in enumerate(fertig)}
        dauer = (len(fertig) - 1) * self.HAKEN_ABSTAND + self.HAKEN_MS
        self._reihe_ms = 0.0
        self._uhr_reihe.stop()
        self._uhr_reihe.setDuration(dauer)
        cockpit._los(self._uhr_reihe)
        return len(fertig)

    def _reihe_schritt(self, v):
        self._reihe_ms = float(v) * self._uhr_reihe.duration()
        if float(v) >= 1.0:
            self._reihe = {}
        self.update()

    def haken_stand(self, i):
        """None: noch die Nummer; sonst 0..1 im Sprung, 1 = er steht."""
        if i not in self._reihe:
            return 1.0
        u = (self._reihe_ms - self._reihe[i]) / self.HAKEN_MS
        return None if u < 0 else min(1.0, u)

    def _haken_malen(self, p, kreis, i):
        u = self.haken_stand(i)
        if u < 1.0:
            d = kreis.width() * 0.45 * math.sin(math.pi * u)
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(_farbe(theme.GREEN_BRIGHT, 230 * (1 - u)), 2.2))
            r = kreis.width() * (0.5 + 0.75 * u)
            p.drawEllipse(kreis.center(), r, r)
            kreis = kreis.adjusted(-d / 2, -d / 2, d / 2, d / 2)
        self._haken(p, kreis, theme.BG)

    def _impuls_malen(self, p):
        """Erst das Licht vom fertigen Reiter zum naechsten, dann leuchtet
        dort einmal der Rahmen auf."""
        x = self._impuls
        if x >= 1.0 or max(self._imp_von, self._imp_nach) >= self.count():
            return
        a, b = self.feld(self._imp_von), self.feld(self._imp_nach)
        gruen = theme.GREEN_BRIGHT
        if x < 0.6:
            w = x / 0.6
            w = w * w * (3 - 2 * w)
            mitte = (a.center().x()
                     + (b.center().x() - a.center().x()) * w)
            g = QLinearGradient(mitte - 110, 0, mitte + 70, 0)
            g.setColorAt(0, _farbe(gruen, 0))
            g.setColorAt(0.62, _farbe(gruen, 190))
            g.setColorAt(1, _farbe(gruen, 0))
            for i in range(self.count()):
                if self.isTabVisible(i):
                    p.fillRect(self.feld(i) & QRectF(mitte - 110, 0, 180,
                                                     self.height()), g)
            return
        w = (x - 0.6) / 0.4
        p.setBrush(Qt.NoBrush)
        for breit, alpha in ((9, 60), (5, 110), (2.4, 255)):
            p.setPen(QPen(_farbe(gruen, alpha * (1 - w)), breit))
            p.drawRect(b.adjusted(2 + 3 * w, 2 + 3 * w, -2 - 3 * w,
                                  -2 - 3 * w))

    @staticmethod
    def _haken(p, kreis, ton):
        """Der gruene Kreis mit Haken statt der Nummer."""
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.GREEN))
        p.drawEllipse(kreis)
        s = QPen(QColor(ton), max(1.6, kreis.width() * 0.13))
        s.setCapStyle(Qt.RoundCap)
        s.setJoinStyle(Qt.RoundJoin)
        p.setPen(s)
        d, x, y = kreis.width(), kreis.left(), kreis.top()
        p.drawPolyline([QPointF(x + d * 0.27, y + d * 0.53),
                        QPointF(x + d * 0.44, y + d * 0.70),
                        QPointF(x + d * 0.74, y + d * 0.34)])
        p.setBrush(Qt.NoBrush)

    def stil_neu(self):
        """Das Aussehen wurde umgestellt: Groessen neu rechnen lassen."""
        if self.count():
            self.setTabText(0, self.tabText(0))
        self.update()

    # -- Groesse
    def _text_breite(self, i):
        fm = QFontMetricsF(_schrift(self, 1))
        return int(fm.horizontalAdvance(self.tabText(i))) + 66 + self.NUMMER

    def tabSizeHint(self, i):
        if cockpit.KLASSISCH:
            return super().tabSizeHint(i)
        return QSize(self._text_breite(i), self.HOCH)

    def minimumTabSizeHint(self, i):
        if cockpit.KLASSISCH:
            return super().minimumTabSizeHint(i)
        return QSize(min(64, self._text_breite(i)), self.HOCH)

    def feld(self, i):
        """Der gemalte Knopf von Reiter `i`."""
        r = QRectF(self.tabRect(i))
        n = self.count()
        return r.adjusted(self.LUFT if i > 0 else 0.5, 1.5,
                          -self.LUFT if i < n - 1 else -0.5, -6.5)

    # -- Bewegung
    def _naeher(self, v):
        start = 1.0 - self._ziel
        self._nah = start + (self._ziel - start) * float(v)
        self.update()

    def _fahren(self, v):
        self._weit = float(v)
        self.update()

    def _schlagen(self, v):
        self._welle = float(v)
        self.update()

    def _gewechselt(self, i):
        alt = self._zuletzt
        self._zuletzt = i
        if 0 <= alt < self.count() and alt != i and self.isVisible():
            self._von = self.feld(alt)
            self._weit = 0.0
            cockpit._los(self._uhr)

    def _maus_auf(self, i):
        if i == self._maus:
            return
        if i >= 0:
            self._maus, self._ziel, self._nah = i, 1.0, 0.0
        else:
            self._ziel = 0.0
        cockpit._los(self._uhr_nah)
        if i < 0:
            self._maus = -1
        self.update()

    def mouseMoveEvent(self, ev):
        super().mouseMoveEvent(ev)
        self._maus_auf(self.tabAt(ev.position().toPoint()))

    def leaveEvent(self, ev):
        super().leaveEvent(ev)
        self._maus_auf(-1)

    def mousePressEvent(self, ev):
        self._ort = QPointF(ev.position())
        self._welle = 0.0
        cockpit._los(self._uhr_welle)
        super().mousePressEvent(ev)

    # -- Malen
    def paintEvent(self, ev):
        if cockpit.KLASSISCH:
            super().paintEvent(ev)
            return
        from .bewegung import lichtstreifen
        ton = getattr(theme, self.TON)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        jetzt = self.currentIndex()
        f = _schrift(self, 1)
        nr = 0
        for i in range(self.count()):
            if not self.isTabVisible(i):
                continue
            nr += 1
            r = self.feld(i)
            offen = i == jetzt
            nah = self._nah if i == self._maus else 0.0
            pf = flaeche_malen(p, r, ton, offen, 0.35,
                               nah if offen else 0.35 + 0.65 * nah)
            p.save()
            p.setClipPath(pf)
            if offen and self._weit < 1.0:      # das Licht faehrt hinein
                x = r.left() + r.width() * self._weit
                g = QLinearGradient(x - 90, 0, x, 0)
                g.setColorAt(0, _farbe(theme.TEXT, 0))
                g.setColorAt(1, _farbe(theme.TEXT, 170 * (1 - self._weit)))
                p.fillRect(QRectF(x - 90, r.top(), 90, r.height()) & r, g)
            elif nah > 0 and self._ziel and not offen:
                lichtstreifen(p, r, self._nah)
            p.restore()
            if offen:
                welle_malen(p, pf, r, self._ort, self._welle, theme.BG)
            tf = theme.BG if offen else theme.TEXT
            bild = theme.BG if offen else ton
            if r.width() < self._text_breite(i) - 22:
                # kleines Fenster: Symbol oben, Name darunter
                self._gestapelt(p, r, i, nr, tf, bild)
                continue
            d = self.NUMMER
            if d:
                kreis = QRectF(r.left() + 12, r.center().y() - d / 2, d, d)
                if self._fertig.get(i) and self.haken_stand(i) is not None:
                    self._haken_malen(p, kreis, i)
                else:
                    p.setBrush(Qt.NoBrush)
                    p.setPen(QPen(QColor(bild), 1.6))
                    p.drawEllipse(kreis)
                    p.setFont(_schrift(self))
                    p.drawText(kreis, Qt.AlignCenter, str(nr))
            beschriften(p, r.adjusted(d, 0, 0, 0), self.tabText(i),
                        self.tabIcon(i), tf, bild, f,
                        self.devicePixelRatioF(), schub=3 * nah, platz=24)
        if jetzt >= 0:                          # die gleitende Leuchtlinie
            nach = self.feld(jetzt)
            von = self._von if self._weit < 1.0 else nach
            x = von.left() + (nach.left() - von.left()) * self._weit
            b = von.width() + (nach.width() - von.width()) * self._weit
            g = QLinearGradient(x, 0, x + b, 0)
            g.setColorAt(0, _farbe(ton, 0))
            g.setColorAt(0.5, _farbe(ton))
            g.setColorAt(1, _farbe(ton, 0))
            p.fillRect(QRectF(x, nach.bottom() + 2, b, 2.4), g)
        self._impuls_malen(p)
        p.end()

    def _gestapelt(self, p, r, i, nr, ton_text, ton):
        g = 15
        p.setFont(_schrift(self))
        p.setPen(QColor(ton))
        if (self.NUMMER and self._fertig.get(i)
                and self.haken_stand(i) is not None):
            self._haken_malen(p, QRectF(r.center().x() - 20, r.top() + 4, 15,
                                        15), i)
        elif self.NUMMER:
            p.drawText(QRectF(r.center().x() - 20, r.top() + 3, 16, g + 2),
                       Qt.AlignCenter, str(nr))
        p.drawPixmap(QPointF(r.center().x() + (2 if self.NUMMER else -g / 2),
                             r.top() + 4),
                     symbol(self.tabIcon(i), ton, self.devicePixelRatioF(), g))
        f = _schrift(self)
        f.setPixelSize(11)
        breit = QFontMetricsF(f).horizontalAdvance(self.tabText(i))
        if breit > r.width() - 8:
            f.setPixelSize(max(8, int(11 * (r.width() - 8) / breit)))
        p.setFont(f)
        p.setPen(QColor(ton_text))
        p.drawText(QRectF(r.left(), r.top() + 20, r.width(), r.height() - 21),
                   Qt.AlignCenter, self.tabText(i))


class KleineReiter(SciReiter):
    """Dieselben Reiter ueber einer Liste (Shopping list / Favourites, Buy /
    Sell orders, emm1708): keine Schritte, also ohne Nummer, in Tuerkis und
    nur so breit wie ihr Text."""

    HOCH = 44
    NUMMER = 0
    TON = "CYAN"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setExpanding(False)


def kleine_reiter():
    return KleineReiter()
