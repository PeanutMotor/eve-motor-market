"""DAS COCKPIT (emm1681): Karten und Zahlen im Hologramm-Stil.

NUTZER 26.12.2026: "warum heisst es Key Figures? haben wir dafuer nicht
einen cooleren Namen?", "Eyecatcher, das soll richtig geil sein wenn man
sein vieles ISK sieht". Aus drei gezeichneten Vorschlaegen: "2 Hologramm
gefaellt mir, sowas im Portfolio und Profits Tab waere geil, generell das
Design und die action hinter dem gefaellt mir".

Nur AUSSEHEN, gerechnet wird hier nichts:
  * `HoloKarte` - der Rahmen aller Karten der rechten Spalte: Winkel in den
                  Ecken; `stark` (das Cockpit) mit Schein;
  * `WabenRahmen` - Seitenleiste mit EINEM Wabenmuster, das durch die
                  Karten darauf hindurchlaeuft (emm1682);
  * `WabenLeiste`, `WabenFuss` - dasselbe fuer die Zeile ganz oben und die
                  Statuszeile (emm1684): ein dunkler Rahmen um die Mitte;
  * `LeitMixin` - die grosse Zahl: zaehlt hoch, Lichtstreifen;
  * `RingMixin` - die grosse Zahl in der Mitte eines Rings, der zeigt,
                  woraus sie besteht. Maus auf ein Stueck: sein Wert.

`text()` liefert IMMER sofort den echten Wert, nur gemalt wird unterwegs -
und das Verdecken fuer den Stream (`KpiLabel`) gilt weiter: verdeckt gibt es
weder Anteile noch Werte, aus denen man zurueckrechnen koennte.
"""

import math
import re

from PySide6.QtCore import (QEasingCurve, QEvent, QObject, QPoint, QPointF,
                            QRect, QRectF, QSize, Qt, QTimer, QVariantAnimation)
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QLinearGradient,
                           QPainter, QPainterPath, QPen, QPixmap,
                           QRadialGradient, QRegion)
from PySide6.QtWidgets import (QFrame, QLabel, QPushButton, QSizePolicy,
                               QStatusBar, QStyle, QStyleOptionButton,
                               QStylePainter, QToolBar, QVBoxLayout, QWidget)

from . import icons, theme
from .mw_basis import isk, isk_kurz

_ZAHL = re.compile(r"^([+\-\u2212]?)(\d[\d']*)(.*)$", re.S)


# Schalter "Look" in den Einstellungen (`config` "ui_stil").
BEWEGUNG = True
KLASSISCH = False


def stil_setzen(name):
    """"holo" oder "klassisch" (wie frueher, ohne Bewegung).

    "ruhig" (neuer Look ohne Bewegung) gibt es seit emm1714 nicht mehr:
    der Nutzer hatte es versehentlich gewaehlt und vermisste danach die
    hochdrehenden Zahlen ("den button brauchts nicht in einstellungen",
    27.12.2026). Ein gespeichertes "ruhig" zaehlt deshalb als "holo"."""
    global BEWEGUNG, KLASSISCH
    KLASSISCH = name == "klassisch"
    BEWEGUNG = not KLASSISCH


def neu_zeichnen(fenster):
    """Nach einem Wechsel des Aussehens."""
    from .bewegung import _Schein
    for w in fenster.findChildren(QWidget):
        if isinstance(w, RingMixin):
            w._hoehe()
        elif hasattr(w, "stil_neu"):            # Reiter-Knoepfe (emm1694)
            w.stil_neu()
        elif isinstance(w, (HoloKarte, WabenRahmen, WabenLeiste, WabenFuss,
                            NavKnopf, _Ecke, LeitMixin, _Schein)):
            w.update()


def _los(uhr):
    """Eine Bewegung starten - oder gleich an ihr Ende springen."""
    uhr.stop()
    if BEWEGUNG:
        uhr.start()
    else:
        uhr.valueChanged.emit(1.0)


def _farbe(c, alpha=255):
    f = QColor(c)
    f.setAlpha(max(0, min(255, int(alpha))))
    return f


def _schriften():
    """Dieselben Schriften wie ueberall (auch die gewaehlte)."""
    return [n.strip().strip('"') for n in theme.FONT.split(",")]


def _wert(text):
    """'1'234 ISK' -> 1234; ohne Zahl None."""
    m = _ZAHL.match(str(text or ""))
    if not m:
        return None
    n = int(m.group(2).replace("'", ""))
    return -n if m.group(1) in ("-", "\u2212") else n


# ---- DAS WABENMUSTER (emm1682) ---------------------------------------------
# NUTZER 26.12.2026: "laesst sich der ueber ganz MoMa ziehen so dass es ein
# Bienenwabenhintergrund ist, der nur linke und rechte Sidebar betrifft, in
# der Mitte ... will ich das nicht ... einheitlich eben und nicht jede Karte
# fuer sich selbst einen Hintergrund. Sondern so dass ein Hintergrund ueber
# die Karten faehrt". Deshalb rechnet jede Flaeche ihre Lage zum GRUND
# (Leiste bzw. Spalte) um: die Waben laufen ohne Bruch durch die Karten.
KACHEL_B, KACHEL_H = 28, 48
_KACHEL = {}


def _kachel(dpr):
    """Ein Stueck Muster, das sich nahtlos wiederholt."""
    schluessel = (theme.CYAN, theme.THEME_HELL, dpr)
    pm = _KACHEL.get(schluessel)
    if pm is None:
        b, h = KACHEL_B, KACHEL_H
        pm = QPixmap(int(round(b * dpr)), int(round(h * dpr)))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(_farbe(theme.CYAN, 38 if theme.THEME_HELL else 22), 1))
        s = h / 3.0
        # jede Kante genau einmal - doppelt gemalt waere sie heller
        for x0, y0, x1, y1 in (
                (0, s / 2, b / 2, 0), (b / 2, 0, b, s / 2),
                (0, s / 2, 0, s * 1.5), (b, s / 2, b, s * 1.5),
                (0, s * 1.5, b / 2, s * 2), (b / 2, s * 2, b, s * 1.5),
                (b / 2, s * 2, b / 2, s * 3)):
            p.drawLine(QPointF(x0, y0), QPointF(x1, y1))
        p.end()
        _KACHEL.clear()
        _KACHEL[schluessel] = pm
    return pm


def karten_farbe(name="PANEL"):
    """Der Grund einer Karte: 15 % dunkler als die Farbe des Themes
    (emm1702, Nutzer 26.12.2026: "die karten selbst auch dunkler",
    "ueberall in ganz moma", "15% dunkler"). Helles Theme und "Classic"
    bleiben, wie sie sind."""
    farbe = getattr(theme, name)
    return QColor(farbe if KLASSISCH else theme.karte(farbe))


def waben_grund(w):
    """Die Flaeche, zu der `w` gehoert (sie selbst oder ein Vorfahre)."""
    while w is not None and not isinstance(w, WabenRahmen):
        w = w.parentWidget()
    return w


def waben_lage(w):
    """Wo im Muster die linke obere Ecke von `w` liegt."""
    grund = waben_grund(w)
    if grund is None or grund is w:
        return QPointF(0, 0)
    pt = w.mapTo(grund, QPoint(0, 0))
    # die ECHTE Groesse der Kachel: bei 110 oder 125 % sind es wegen der
    # ganzen Bildpunkte nicht genau 28 x 48, und die Waben braechen am
    # Rand jeder Karte.
    g = _kachel(w.devicePixelRatioF()).deviceIndependentSize()
    return QPointF(pt.x() % g.width(), pt.y() % g.height())


# DIE WABEN LAUFEN AUS (emm1695). NUTZER 26.12.2026: "so einen leichten
# gradient effekt geben damit die bienenwaben nicht so fest stoeren die sind
# mir noch etwas zu stark, sieht aus wie ein Gartenzaun". Gleich starke Linien
# ueber die ganze Hoehe lesen sich als Zaun. Jetzt oben am staerksten, nach
# unten weich weg - von oben nach unten, links wie rechts (Wunsch emm1684).
WABEN_OBEN, WABEN_ENDE = 0.6, 0.9
# Durch eine Karte scheinen sie noch schwaecher (emm1698, Nutzer 26.12.2026:
# "die ganzen karten etwas weniger durchsichtig ... im Bauplan und ueberall").
KARTE_DURCH = 0.5


def waben_staerke(anteil):
    """Wie deckend die Waben sind, bei `anteil` der Hoehe (0 = oben)."""
    x = min(1.0, max(0.0, anteil / WABEN_ENDE))
    return WABEN_OBEN * (1 - x * x * (3 - 2 * x))


def waben_ort(w):
    """(Abstand von oben, Hoehe) im Grund, zu dem `w` gehoert."""
    grund = waben_grund(w)
    if grund is None:
        return 0, 0
    return (0 if grund is w else w.mapTo(grund, QPoint(0, 0)).y(),
            max(1, grund.height()))


def waben_malen(p, w, ort="mitte"):
    """`ort`: die Zeile oben traegt den Anfang, die Statuszeile das Ende."""
    if KLASSISCH:
        return
    kachel, lage = _kachel(w.devicePixelRatioF()), waben_lage(w)
    oben, hoehe = waben_ort(w)
    fest = (waben_staerke(1.0) if ort == "unten" else waben_staerke(0.0)
            if ort == "oben" or not hoehe else None)
    schritt = w.height() if fest is not None else max(8, hoehe // 40)
    alt, y = p.opacity(), 0
    while y < w.height():
        # die Streifen haengen am GRUND, nicht an der Karte - sonst saehe man
        # an ihrem Rand eine Stufe
        h = min(schritt - (0 if fest is not None else (oben + y) % schritt),
                w.height() - y)
        stark = (waben_staerke(((oben + y) // schritt + 0.5) * schritt / hoehe)
                 if fest is None else fest)
        if isinstance(w, HoloKarte):
            stark *= KARTE_DURCH
        if stark > 0.02:
            p.setOpacity(alt * stark)
            p.drawTiledPixmap(QRectF(0, y, w.width(), h), kachel,
                              QPointF(lage.x(), lage.y() + y))
        y += h
    p.setOpacity(alt)


def _schimmern(p, w, staerke=1.0):
    """Welle oder Radarstrahl auf die Waben (`momente.Schimmer`)."""
    s = getattr(w.window(), "_schimmer", None)
    if s is not None and s.art:
        s.malen(p, w, staerke)


def _abgedunkelt(c, anteil):
    f = QColor(c)
    return QColor(*(int(a * (1 - anteil) + b * anteil) for a, b in zip(
        (f.red(), f.green(), f.blue()), (0, 4, 12))))


def rahmen_malen(p, w, frei=(0, 0, 0, 0), ort="mitte"):
    """Der dunkle Grund mit Waben, der die Mitte einrahmt (emm1684).

    NUTZER 26.12.2026: "links und rechts etwas dunklerer Hintergrund, damit
    sich das von der Liste in der Mitte etwas abhebt", "und oben im Programm
    selbst auch" - von zwei gezeigten Staerken: "das deutlich dunklere
    gefaellt mir". Dazu: "links und rechts nicht gleich ... ich haette ihn
    gerne von oben nach unten und nicht so stark" - deshalb malt JEDE Leiste
    denselben senkrechten Verlauf selbst, statt ihre eigene Flaeche
    abzudunkeln. Die Zeile oben traegt seinen Anfang (`ort` "oben"), die
    Statuszeile sein Ende ("unten").

    Im hellen Schema fast nichts: dort ist die Liste weiss und hebt sich
    schon ab, und abgedunkelt verloere die Schrift ihren Kontrast.
    `frei`: Pixel links, oben, rechts, unten fuer die Trennlinie."""
    if KLASSISCH:
        return
    a, b = (0.0, 0.05) if theme.THEME_HELL else (0.44, 0.58)
    oben, unten = (_abgedunkelt(theme.PANEL2, x) for x in (a, b))
    r = w.rect().adjusted(frei[0], frei[1], -frei[2], -frei[3])
    g = QLinearGradient(0, 0, 0, max(1, w.height()))
    g.setColorAt(0, unten if ort == "unten" else oben)
    g.setColorAt(1, oben if ort == "oben" else unten)
    p.fillRect(r, g)
    waben_malen(p, w, ort)


def knopf_malen(knopf, schub, licht):
    """Ein Knopf wie immer, nur sein Text um `schub` Pixel gerueckt und mit
    einem Lichtstreifen (emm1685). Grund und Text malt weiter Qt."""
    from .bewegung import lichtstreifen
    o = QStyleOptionButton()
    knopf.initStyleOption(o)
    p = QStylePainter(knopf)
    p.drawControl(QStyle.CE_PushButtonBevel, o)
    lichtstreifen(p, QRectF(knopf.rect()).adjusted(1, 1, -1, -1), licht)
    # den Platz des Textes INNERHALB des Innenabstands, sonst springt ein
    # linksbuendiger Text an den Rand
    # (emm1844) den Stil vom Maler, s. `mw_basis.stil_von`
    o.rect = p.style().subElementRect(QStyle.SE_PushButtonContents, o, knopf)
    p.translate(schub, 0)
    p.drawControl(QStyle.CE_PushButtonLabel, o)
    p.end()


class _Belebt:
    """Eine Leiste, deren Knoepfe sich unter der Maus regen (emm1685)."""

    def enterEvent(self, ev):
        super().enterEvent(ev)
        from .bewegung import knoepfe_beleben
        knoepfe_beleben(self)


class WabenLeiste(_Belebt, QToolBar):
    """Die Zeile ganz oben im selben Rahmen."""

    def paintEvent(self, ev):
        super().paintEvent(ev)
        p = QPainter(self)
        rahmen_malen(p, self, (0, 0, 0, 1), "oben")
        p.end()


class WabenFuss(QStatusBar):
    """Die Statuszeile im selben Rahmen. Qt malt Grund UND Text in einem
    Zug - der Grund kommt deshalb vorher, sonst laege er ueber dem Text."""

    def __init__(self):
        super().__init__()
        # (emm1754) ohne die zweite Regel malt Windows um die leere
        # Lade-Anzeige ein kleines helles Kaestchen
        self.setStyleSheet("QStatusBar{background:transparent;}"
                           "QStatusBar::item{border:none;}")

    def paintEvent(self, ev):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(theme.PANEL2))
        rahmen_malen(p, self, ort="unten")
        p.end()
        super().paintEvent(ev)


class WabenRahmen(_Belebt, QFrame):
    """Eine Seitenleiste mit dem Wabenmuster als Grund. `kante` =
    "rechts"/"links": dort eine Leuchtlinie, "unten": Platz fuer die
    Trennlinie. `ort`: s. `rahmen_malen`."""

    def __init__(self, kante="", ort=""):
        super().__init__()
        self._kante = kante
        self._ort = ort or ("oben" if kante == "unten" else "mitte")

    def paintEvent(self, ev):
        super().paintEvent(ev)
        p = QPainter(self)
        rahmen_malen(p, self, {"rechts": (0, 0, 1, 0), "links": (1, 1, 1, 1),
                               "unten": (0, 0, 0, 1)}.get(self._kante,
                                                          (0, 0, 0, 0)),
                     self._ort)
        if self._ort == "mitte":
            _schimmern(p, self)
        if self._kante in ("rechts", "links") and not KLASSISCH:
            x = self.width() - 2 if self._kante == "rechts" else 0
            g = QLinearGradient(0, 0, 0, self.height())
            g.setColorAt(0, _farbe(theme.CYAN, 0))
            g.setColorAt(0.5, _farbe(theme.CYAN, 200))
            g.setColorAt(1, _farbe(theme.CYAN, 0))
            p.fillRect(QRectF(x, 0, 2, self.height()), g)
        p.end()


def _streifen(p, x, y, ton, n=3):
    """Die schraegen Balken: das Zeichen des Cockpits."""
    for i in range(n):
        pf = QPainterPath()
        pf.moveTo(x + 4, y)
        pf.lineTo(x + 9, y)
        pf.lineTo(x + 5, y + 9)
        pf.lineTo(x, y + 9)
        pf.closeSubpath()
        p.fillPath(pf, _farbe(ton, 235 - i * (180 / max(1, n - 1))))
        x += 9


def _winkel(p, r, k, ton, breite=2.0):
    """Winkel in den vier Ecken von `r`, je `k` lang."""
    p.setPen(QPen(_farbe(ton), breite, Qt.SolidLine, Qt.SquareCap))
    for ex, ey, dx, dy in (
            (r.left(), r.top(), 1, 1), (r.right(), r.top(), -1, 1),
            (r.left(), r.bottom(), 1, -1), (r.right(), r.bottom(), -1, -1)):
        p.drawLine(QPointF(ex, ey), QPointF(ex + dx * k, ey))
        p.drawLine(QPointF(ex, ey), QPointF(ex, ey + dy * k))


def _lauf(objekt, ziel, dauer):
    """Eine Bewegung von 0 nach 1, die von selbst endet."""
    u = QVariantAnimation(objekt)
    u.setStartValue(0.0)
    u.setEndValue(1.0)
    u.setDuration(dauer)
    u.setEasingCurve(QEasingCurve.OutCubic)
    u.valueChanged.connect(ziel)
    return u


class NavKnopf(QPushButton):
    """Knopf einer Seitenleiste. Der aktive leuchtet, traegt Winkel und
    Streifen; beim Wechsel faehrt das Licht von links hinein."""

    def __init__(self, text, ton="CYAN", hoch=0):
        super().__init__(text)
        self._hoch = hoch
        self._ton_name, self._aktiv, self._weit = ton, False, 1.0
        self._regung = None
        self._uhr = _lauf(self, self._fahren, 380)
        self._puls, self._puls_ton = 0.0, theme.AMBER
        self._uhr_puls = _lauf(self, self._pulsen, 760)     # emm1731
        self._uhr_puls.setEasingCurve(QEasingCurve.Linear)
        self.toggled.connect(lambda an: self.aktiv_setzen(an))

    def sizeHint(self):
        # (emm1683) die Hoehe kommt von hier statt aus dem Innenabstand:
        # wird das Fenster klein, schrumpft der Rand und nie die Schrift
        s = super().sizeHint()
        return QSize(s.width(), max(s.height(), self._hoch))

    def aktiv_setzen(self, an):
        an = bool(an)
        if an and not self._aktiv and self.isVisible():
            _los(self._uhr)
        self._aktiv = an
        self.update()

    def checkStateSet(self):
        # auch wenn die Signale gerade gesperrt sind (`_go_tab`)
        super().checkStateSet()
        self.aktiv_setzen(self.isChecked())

    def _fahren(self, v):
        self._weit = float(v)
        self.update()

    def blinken(self, ton):
        """Zweimal aufleuchten: hier ist etwas angekommen (emm1731)."""
        self._puls_ton = str(ton)
        _los(self._uhr_puls)

    def _pulsen(self, v):
        self._puls = math.sin(2 * math.pi * float(v)) ** 2 if v < 1 else 0.0
        self.update()

    def paintEvent(self, ev):
        r = self._regung                # (emm1685) Text rueckt, Licht faehrt
        if r is not None and r.laeuft():
            knopf_malen(self, r.schub(), r._licht)
        else:
            super().paintEvent(ev)
        if self._puls > 0 and not KLASSISCH:
            p = QPainter(self)
            r = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5)
            p.fillRect(r, _farbe(self._puls_ton, 120 * self._puls))
            p.setPen(QPen(_farbe(self._puls_ton, 255 * self._puls), 2))
            p.drawRect(r)
            p.end()
        if not self._aktiv or KLASSISCH:
            return
        ton = getattr(theme, self._ton_name)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5)
        weit = max(1.0, r.width() * self._weit)
        g = QLinearGradient(r.left(), 0, r.left() + weit, 0)
        g.setColorAt(0, _farbe(ton, 66))
        g.setColorAt(1, _farbe(ton, 0))
        p.fillRect(QRectF(r.left(), r.top(), weit, r.height()), g)
        if self._weit < 1.0:
            x = r.left() + weit
            g = QLinearGradient(x - 46, 0, x, 0)
            g.setColorAt(0, _farbe(ton, 0))
            g.setColorAt(1, _farbe(ton, 150 * (1 - self._weit) + 40))
            p.fillRect(QRectF(max(r.left(), x - 46), r.top(),
                              min(46, weit), r.height()), g)
        _winkel(p, r, 3 + 6 * self._weit, ton)
        breite = QFontMetricsF(self.font()).horizontalAdvance(self.text())
        if r.width() - breite > 92:         # nie ueber den Text
            _streifen(p, r.right() - 36, r.center().y() - 4.5, ton)
        p.end()


class _Ecke(QWidget):
    G = 18

    def __init__(self, eltern, wo):
        super().__init__(eltern)
        self._wo = wo
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setFixedSize(self.G, self.G)

    def paintEvent(self, ev):
        if KLASSISCH:
            return
        p = QPainter(self)
        p.setPen(QPen(_farbe(theme.CYAN), 2.4, Qt.SolidLine, Qt.SquareCap))
        g = self.G - 1.2
        x = 1.2 if self._wo[0] == 0 else g
        y = 1.2 if self._wo[1] == 0 else g
        p.drawLine(QPointF(0, y), QPointF(self.G, y))
        p.drawLine(QPointF(x, 0), QPointF(x, self.G))
        p.end()


class ListenEcken(QObject):
    """Dieselben Winkel an einer Liste oder Tabelle. Vier kleine Flaechen
    statt einer grossen darueber: das Rollen bleibt so schnell wie vorher,
    und jeder Klick geht an die Liste."""

    def __init__(self, liste):
        super().__init__(liste)
        self._liste = liste
        self._ecken = [_Ecke(liste, wo) for wo in
                       ((0, 0), (1, 0), (0, 1), (1, 1))]
        liste.installEventFilter(self)
        self._legen()

    def _legen(self):
        w, h = self._liste.width(), self._liste.height()
        for e in self._ecken:
            e.move(e._wo[0] * (w - e.G), e._wo[1] * (h - e.G))
            e.setVisible(w > 260 and h > 120)
            e.raise_()

    def eventFilter(self, obj, ev):
        if ev.type() in (QEvent.Resize, QEvent.Show):
            self._legen()
        return False


class Ladeschirm(QFrame):
    """Der Vorhang waehrend grosser Arbeiten. Laeuft der Markt-Scan, zieht
    der Radarstrahl links und rechts darueber (emm1717)."""

    RAND = 330                          # so breit wie die rechte Spalte
    LISTE_BREIT = 780                   # so viel braucht der Text (Tipp 760)

    def __init__(self, *a):
        super().__init__(*a)
        self.loch = None        # (emm1721) hier laeuft der Holo-Scan

    def liste_frei(self, feld):
        """Ueber der Liste `feld` bleibt der Vorhang offen, der Text sitzt in
        ihrer Mitte (emm1721). None: der Vorhang deckt wieder alles."""
        if (feld is None) != (self.loch is None):
            # das Stylesheet malt seinen Grund VOR `paintEvent` - ueber der
            # offenen Liste muss er weg
            if feld is not None:
                self._stil = self.styleSheet()
                self._rand = self.layout().getContentsMargins()
                self.setStyleSheet("QFrame#Ladeschirm{background:transparent;}")
            else:
                self.setStyleSheet(self._stil)
        self.loch = QRect(feld) if feld is not None else None
        r = self.loch
        self.layout().setContentsMargins(*(
            getattr(self, "_rand", self.layout().getContentsMargins())
            if r is None else
            (r.left(), r.top(), max(0, self.width() - r.right() - 1),
             max(0, self.height() - r.bottom() - 1))))
        self.update()

    def _listen_grund(self, feld):
        """`feld`: nur dieser Teil wird neu gemalt - bei jedem Bild des
        Holo-Scans, also so wenig wie moeglich (emm1722)."""
        from .holo import platte
        from .theme import vorhang_farbe
        p = QPainter(self)
        for r in QRegion(feld).subtracted(QRegion(self.loch)):
            p.fillRect(r, vorhang_farbe(0.6))
        k = QRect()
        for w in self.findChildren(QWidget, options=Qt.FindDirectChildrenOnly):
            if w.isVisible():
                k = k.united(w.geometry())
        if not k.isEmpty():
            platte(p, k.adjusted(-8, -22, 8, 22).intersected(self.loch))
        p.end()

    def paintEvent(self, ev):
        if self.loch is not None:
            return self._listen_grund(ev.rect())
        super().paintEvent(ev)
        s = getattr(self.window(), "_schimmer", None)
        if s is None or not s.art or KLASSISCH:
            return
        p = QPainter(self)
        for x in (0, self.width() - self.RAND):
            s.malen(p, self, 0.8, QRect(x, 0, self.RAND, self.height()))
        p.end()


class LadeRing(QLabel):
    """Die Anzeige auf dem Ladeschirm: zwei Ringe, die gegeneinander
    laufen. Bewegt sich nur, solange sie zu sehen ist. Die Zeichen von
    frueher zeigt nur noch "Classic" (emm1709)."""

    G = 190

    def __init__(self, text=""):
        super().__init__(text)
        self.setFixedSize(self.G, self.G)
        self._w = 0.0
        self._takt = QTimer(self)
        self._takt.setInterval(33)
        self._takt.timeout.connect(self._weiter)

    def _weiter(self):
        if KLASSISCH:
            return
        self._w = (self._w + 3.0) % 360
        self.update()

    def showEvent(self, ev):
        super().showEvent(ev)
        self._takt.start()

    def hideEvent(self, ev):
        super().hideEvent(ev)
        self._takt.stop()                   # Ladeschirm zu

    def paintEvent(self, ev):
        if KLASSISCH:                       # die Zeichen von frueher
            return super().paintEvent(ev)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = self.G / 2
        p.translate(c, c)
        for i in range(72):
            lang = 8 if i % 6 == 0 else 4
            nah = ((i * 5 - self._w) % 360) / 360     # Licht laeuft mit
            p.setPen(QPen(_farbe(theme.auf_vorhang('CYAN'), 60 + 180 * nah ** 6), 1.4))
            a = math.radians(i * 5)
            p.drawLine(QPointF(math.cos(a) * 82, math.sin(a) * 82),
                       QPointF(math.cos(a) * (82 + lang),
                               math.sin(a) * (82 + lang)))

        def bogen(r, start, weit, ton, dick):
            q = QRectF(-r, -r, 2 * r, 2 * r)
            for extra, alpha in ((11, 22), (5, 46), (0, 255)):
                p.setPen(QPen(_farbe(ton, alpha), dick + extra, Qt.SolidLine,
                              Qt.FlatCap))
                p.drawArc(q, int(start * 16), int(weit * 16))

        for i in range(3):
            bogen(70, -self._w + i * 120, 78, theme.auf_vorhang('CYAN'), 6)
        for i in range(2):
            bogen(54, self._w * 1.7 + i * 180, 110, theme.auf_vorhang('AMBER'), 4)
        # die Wabe in der Mitte atmet
        puls = 0.5 + 0.5 * math.sin(math.radians(self._w * 2))
        pf = QPainterPath()
        for i in range(7):
            a = math.radians(60 * i - 90)
            pt = QPointF(math.cos(a) * 28, math.sin(a) * 28)
            if i:
                pf.lineTo(pt)
            else:
                pf.moveTo(pt)
        p.setPen(QPen(_farbe(theme.auf_vorhang('CYAN'), 130 + 125 * puls), 2))
        p.setBrush(_farbe(theme.auf_vorhang('CYAN'), 18 + 60 * puls))
        p.drawPath(pf)
        p.end()


class HoloKarte(QFrame):
    """Rahmen und Grund. Der Grund liegt als Bild bereit (je Groesse), damit
    die Bewegung darueber nichts kostet."""

    KOPF = 32
    _hell = False                       # Karte als Knopf, Maus darauf

    def __init__(self, titel="", stark=False, amber=False):
        super().__init__()
        self.setObjectName("HoloKarte")
        self.titel, self._stark, self._amber = str(titel), stark, amber
        self._grund = None
        self._klapp = None                  # Knopf ueber dem Titel (emm1683)
        # Winkel fahren beim Oeffnen aus und werden unter der Maus laenger
        self._offen, self._nah = 1.0, 0.0
        self._uhr = _lauf(self, self._oeffnen, 700 if stark else 420)
        self._uhr_nah = _lauf(self, self._naeher, 170)
        self._nah_ziel = 0.0
        self.inhalt = QVBoxLayout(self)
        self.inhalt.setContentsMargins(12, self.KOPF + 3 if titel else 11,
                                       12, 12)
        self.inhalt.setSpacing(7)
        if titel:
            fm = QFontMetricsF(self._schrift())
            self.setMinimumWidth(int(fm.horizontalAdvance(
                self.titel.upper())) + 70)

    def klappbar(self, offen, gemerkt=None):
        """Ein Klick auf den Titel klappt die Karte zu und auf (emm1683).
        `gemerkt(offen)` nach jedem Klick -> Layout fuer den Inhalt."""
        self.koerper = QWidget()
        self.koerper.setObjectName("HoloKoerper")
        v = QVBoxLayout(self.koerper)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(self.inhalt.spacing())
        self.inhalt.addWidget(self.koerper)
        self._nur_zeigen = False
        b = self._klapp = QPushButton(self)
        b.setCheckable(True)
        b.setChecked(bool(offen))
        b.setCursor(Qt.PointingHandCursor)
        b.setFocusPolicy(Qt.NoFocus)
        b.setAccessibleName(self.titel)
        b.setStyleSheet("QPushButton{background:transparent; border:none; "
                        "padding:0;}")

        def stellen(an):
            self.koerper.setVisible(an)
            self.inhalt.setContentsMargins(12, self.KOPF + 3, 12,
                                           12 if an else 0)
            self._grund = None
            self.update()
        b.toggled.connect(stellen)
        if gemerkt is not None:
            b.toggled.connect(
                lambda an: None if self._nur_zeigen else gemerkt(an))
        stellen(bool(offen))
        return v

    def aufklappen(self):
        """Fuer die Hilfe-Tour: nur zeigen, NICHT merken. Sonst stuenden die
        Feinfilter nach einem Klick auf "?" fuer immer offen (emm1687)."""
        if self._klapp is not None:
            self._nur_zeigen = True
            try:
                self._klapp.setChecked(True)
            finally:
                self._nur_zeigen = False

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        if self._klapp is not None:
            self._klapp.setGeometry(3, 3, self.width() - 6, self.KOPF - 5)

    def _pfeil(self, p, w):
        p.drawPixmap(QPointF(w - 28, 9),
                     icons.klapp_pixmap(self._klapp.isChecked()))

    def _schrift(self):
        f = QFont(self.font())
        f.setFamilies(_schriften())
        f.setPixelSize(13)
        f.setWeight(QFont.ExtraBold)
        f.setLetterSpacing(QFont.AbsoluteSpacing, 3 if self._stark else 1.6)
        return f

    def changeEvent(self, ev):
        if ev.type() in (QEvent.StyleChange, QEvent.PaletteChange):
            self._grund = None              # anderes Farbschema
        super().changeEvent(ev)

    def _malen(self):
        d = self.devicePixelRatioF()
        pm = QPixmap(self.size() * d)
        pm.setDevicePixelRatio(d)
        pm.fill(Qt.transparent)
        w, h = self.width(), self.height()
        ton = theme.AMBER if self._amber else theme.CYAN
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        flaeche = QRectF(1, 1, w - 2, h - 2)
        if KLASSISCH:
            p.setPen(QPen(_farbe(theme.AMBER if self._amber
                                 else theme.BORDER), 1.5))
            p.setBrush(_farbe(theme.PANEL))
            p.drawRoundedRect(flaeche, 3, 3)
            if self.titel:
                p.setFont(self._schrift())
                p.setPen(_farbe(theme.AMBER))
                p.drawText(QRectF(12, 8, w - 24, 20),
                           Qt.AlignLeft | Qt.AlignVCenter,
                           self.titel.upper())
            if self._klapp is not None:
                self._pfeil(p, w)
            p.end()
            self._grund = (self._stand(), pm)
            return
        if self._stark:
            g = QLinearGradient(0, 0, 0, h)
            g.setColorAt(0, karten_farbe("PANEL_HELL"))
            g.setColorAt(0.55, karten_farbe())
            g.setColorAt(1, karten_farbe("PANEL2"))
            p.fillRect(flaeche, g)
            r = QRadialGradient(w * 0.5, min(130, h * 0.5), w * 0.62)
            r.setColorAt(0, _farbe(ton, 30))
            r.setColorAt(1, _farbe(ton, 0))
            p.fillRect(flaeche, r)
        else:
            p.fillRect(flaeche, karten_farbe())
            tief = h if self._hell else 54      # emm1777
            g = QLinearGradient(0, 0, 0, tief)
            g.setColorAt(0, _farbe(ton, 64 if self._hell else 20))
            g.setColorAt(1, _farbe(ton, 0))
            p.fillRect(QRectF(1, 1, w - 2, min(tief, h - 2)), g)
        waben_malen(p, self)
        p.setPen(QPen(_farbe(theme.BORDER), 1))
        p.drawRect(QRectF(1.5, 1.5, w - 3, h - 3))
        if self.titel:
            p.setFont(self._schrift())
            p.setPen(_farbe(ton))
            p.drawText(QRectF(12, 7, w - 60, 20),
                       Qt.AlignLeft | Qt.AlignVCenter, self.titel.upper())
            if self._klapp is not None:
                self._pfeil(p, w)
            else:
                _streifen(p, w - (48 if self._stark else 30), 12, ton,
                          4 if self._stark else 2)
            g = QLinearGradient(12, 0, w - 12, 0)
            g.setColorAt(0, _farbe(ton, 210 if self._stark else 120))
            g.setColorAt(1, _farbe(ton, 0))
            p.fillRect(QRectF(12, 28, w - 24, 1.4), g)
        p.end()
        self._grund = (self._stand(), pm)

    def _stand(self):
        """Wovon das Bild abhaengt - auch von der Lage: rueckt die Karte,
        muessen die Waben an ihrem Platz bleiben."""
        return (self.size(), self.devicePixelRatioF(), waben_lage(self),
                waben_ort(self), KLASSISCH)

    def paintEvent(self, ev):
        if self._grund is None or self._grund[0] != self._stand():
            self._malen()
        p = QPainter(self)
        p.drawPixmap(0, 0, self._grund[1])
        if KLASSISCH:
            p.end()
            return
        _schimmern(p, self, 0.45)               # emm1717
        ton = theme.AMBER if self._amber else theme.CYAN
        w, h = self.width(), self.height()
        if self._stark and self._offen < 1.0:   # Licht faehrt einmal durch
            y = h * self._offen
            g = QLinearGradient(0, y - 60, 0, y)
            g.setColorAt(0, _farbe(ton, 0))
            g.setColorAt(1, _farbe(ton, 90 * (1 - self._offen) + 10))
            p.fillRect(QRectF(2, max(2, y - 60), w - 4, min(60, y)), g)
        p.setRenderHint(QPainter.Antialiasing)
        k = (13 if self._stark else 9) * (0.2 + 0.8 * self._offen)
        _winkel(p, QRectF(2, 2, w - 4, h - 4),
                k + self._nah * 16, ton, 2.4 if self._stark else 2.0)
        p.end()

    def _oeffnen(self, v):
        self._offen = float(v)
        self.update() if self._stark else self._ecken_neu()

    def _naeher(self, v):
        start = 1.0 - self._nah_ziel
        self._nah = start + (self._nah_ziel - start) * float(v)
        self._ecken_neu()

    def _ecken_neu(self):
        """Nur die vier Ecken neu malen, nicht die ganze Karte."""
        w, h, g = self.width(), self.height(), 34
        for x in (0, w - g):
            for y in (0, h - g):
                self.update(x, y, g, g)

    def _nah_setzen(self, an):
        self._nah_ziel = 1.0 if an else 0.0
        _los(self._uhr_nah)

    def enterEvent(self, ev):
        super().enterEvent(ev)
        self._nah_setzen(True)

    def leaveEvent(self, ev):
        super().leaveEvent(ev)
        self._nah_setzen(False)

    def showEvent(self, ev):
        super().showEvent(ev)
        self._offen = 0.0
        _los(self._uhr)


class LeitMixin:
    """Die grosse Zahl einer Seite. VOR `KpiLabel` erben
    (`main_window.LeitZahl`). Die Farbe setzt wie bisher der Aufrufer:
    Gewinn gruen, Verlust und Kosten rot."""

    GROSS, KLEIN, HOCH = 31, 12, 44

    def leit_einrichten(self):
        self._von, self._lauf, self._gezeigt = 0, 1.0, False
        self._uhr = QVariantAnimation(self)
        self._uhr.setStartValue(0.0)
        self._uhr.setEndValue(1.0)
        self._uhr.valueChanged.connect(self._schritt)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFixedHeight(self.HOCH)

    def _schritt(self, v):
        self._lauf = float(v)
        self.update()

    def _starten(self, von, dauer):
        self._von = von
        self._uhr.stop()
        self._uhr.setDuration(dauer)
        self._lauf = 0.0
        _los(self._uhr)

    def setText(self, text):
        alt = _wert(self._echt)
        super().setText(text)
        neu = _wert(text)
        if neu is not None and neu != alt and self.isVisible():
            self._gezeigt = True
            self._starten(alt or 0, 900)

    def showEvent(self, ev):
        super().showEvent(ev)
        n = _wert(self._echt)
        if n is None:
            return
        # (emm1699) jedes Mal, wenn der Tab oder das Fenster aufgeht, von
        # null hoch - unter der Maus nie. Sonst nur der Lichtstreifen.
        erst, self._gezeigt = not self._gezeigt, True
        self._starten(0 if erst else n, 1300 if erst else 900)

    def hideEvent(self, ev):
        super().hideEvent(ev)
        from .bewegung import weggeblaettert
        self._gezeigt = self._gezeigt and not weggeblaettert(self, ev)

    def _jetzt(self):
        """Der Wert, der gerade zu sehen ist (unterwegs ein Zwischenwert);
        None = keine Zahl oder verdeckt."""
        ziel = _wert(self.text())
        if ziel is None or self._lauf >= 1.0:
            return ziel
        f = QEasingCurve(QEasingCurve.OutCubic).valueForProgress(self._lauf)
        return round(self._von + (ziel - self._von) * f)

    def gemalter_text(self):
        text, n = self.text(), self._jetzt()
        if n is None or n == _wert(text):
            return text
        m = _ZAHL.match(text)
        vor = "-" if n < 0 else ("+" if m.group(1) == "+" else "")
        return vor + isk(abs(n), suffix=False) + m.group(3)

    def _schrift(self, px, fett=True):
        f = QFont(self.font())
        f.setFamilies(_schriften())
        f.setPixelSize(px)
        f.setWeight(QFont.Bold if fett else QFont.Normal)
        return f

    def _ton(self):
        return self.palette().color(self.foregroundRole())

    def sizeHint(self):
        return QSize(120, self.HOCH)

    def minimumSizeHint(self):
        return QSize(0, self.HOCH)

    def _leuchten(self, p, x, grund, f, text, ton, hell=False):
        """Text mit Schein und (unterwegs) Lichtstreifen."""
        fm = QFontMetricsF(f)
        pfad = QPainterPath()
        # (ohne das hat die 4 ein Loch: ihre Striche ueberlappen sich)
        pfad.setFillRule(Qt.WindingFill)
        pfad.addText(QPointF(x, grund), f, text)
        if not (theme.THEME_HELL or KLASSISCH):
            blitz = 1.0 + (1.0 - self._lauf) * 0.9
            for breit, alpha in ((12, 13), (7, 24), (3.5, 38)):
                p.strokePath(pfad, QPen(_farbe(ton, alpha * blitz), breit,
                                        Qt.SolidLine, Qt.RoundCap,
                                        Qt.RoundJoin))
        vorne = QColor(ton)
        if hell and not theme.THEME_HELL:       # fast weiss, der Schein traegt
            vorne = QColor(*(int(c * 0.22 + 255 * 0.78) for c in (
                vorne.red(), vorne.green(), vorne.blue())))
        p.fillPath(pfad, vorne)
        if 0.0 < self._lauf < 1.0:
            zb = fm.horizontalAdvance(text)
            sx = x - 50 + (zb + 100) * self._lauf
            oben = grund - fm.capHeight()
            s = QLinearGradient(sx - 34, oben, sx + 34, grund)
            s.setColorAt(0, QColor(255, 255, 255, 0))
            s.setColorAt(0.5, QColor(255, 255, 255, 210))
            s.setColorAt(1, QColor(255, 255, 255, 0))
            p.fillPath(pfad, s)

    def paintEvent(self, ev):
        text = self.gemalter_text()
        m, e = _ZAHL.match(text), _ZAHL.match(self.text())
        zahl, rest = ((m.group(1) + m.group(2), m.group(3).strip()) if m
                      else (text, ""))
        # DIE GROESSE RICHTET SICH NACH DER ENDZAHL: beim Hochzaehlen darf
        # die Schrift nicht springen. Nie abgeschnitten, lieber kleiner.
        ende = (e.group(1) + e.group(2)) if e else self.text()
        rb = (QFontMetricsF(self._schrift(self.KLEIN)).horizontalAdvance(rest)
              + 6 if rest else 0)
        px = self._passend(ende, self.width() - rb - 4, self.GROSS)
        f = self._schrift(px)
        grund = (self.height() + QFontMetricsF(f).capHeight()) / 2
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        ton = self._ton()
        self._leuchten(p, 1, grund, f, zahl, ton)
        if rest:
            p.setFont(self._schrift(self.KLEIN))
            p.setPen(_farbe(ton, 200))
            p.drawText(QPointF(1 + QFontMetricsF(f).horizontalAdvance(zahl)
                               + 6, grund), rest)
        p.end()

    def _passend(self, text, platz, px):
        """Groesste Schrift bis `px`, mit der `text` in `platz` passt."""
        b = QFontMetricsF(self._schrift(px)).horizontalAdvance(text)
        return px if b <= platz or not b else max(8, int(px * platz / b))


class RingMixin(LeitMixin):
    """Die grosse Zahl in der Mitte, darum herum ihre Teile.

    Der Lichtpunkt auf der Skala laeuft nur, solange die Seite zu sehen und
    das Fenster vorne ist."""

    RING, ZEILE = 208, 17
    # NUTZER 27.12.2026 (emm1729): "aktuell sieht man es nur etwa 2 Sekunden,
    # es darf ruhig 6-7 Sekunden da stehen" - kommen, stehen, gehen in ms.
    MOMENT_TEILE = (400, 7000, 900)
    MOMENT_MS = sum(MOMENT_TEILE)

    # ---- Neuer Gewinn (emm1717) -----------------------------------------
    # NUTZER 27.12.2026: "Punkt 2 ja, aber auch in Gewinn und Portfolio
    # Cockpit zeigen". Der Ring leuchtet gruen, in der Mitte steht kurz,
    # was seit dem letzten Start dazukam. `text()` bleibt die echte Zahl.
    def moment(self, wert, oben, unten):
        """`wert` ISK kurz in der Mitte zeigen - sofort, oder sobald die
        Seite aufgeht. Verdeckte Zahlen zeigen nichts."""
        if not BEWEGUNG or not wert or wert <= 0:
            return False
        self._mom_wert, self._mom_text = float(wert), (str(oben), str(unten))
        self._mom_offen = True
        if self.isVisible():
            self._mom_starten()
        return True

    def _mom_starten(self):
        # erst dreht die Zahl fertig hoch, dann kommt der Moment
        QTimer.singleShot(1500, self, self._mom_los)

    def _mom_los(self):
        if (self._mom_offen and self.isVisible() and not self._weg
                and not self.ist_zensiert()):
            self._mom_offen = False
            self._mom = 0.0
            self._uhr_mom.start()

    def _mom_schritt(self, v):
        self._mom = float(v)
        self.update()

    def _mom_glanz(self):
        """0..1: schnell da, langsam weg."""
        if self._mom >= 1.0 or self._weg or self.ist_zensiert():
            return 0.0
        _ms = self._mom * self.MOMENT_MS
        return min(1.0, _ms / self.MOMENT_TEILE[0],
                   (self.MOMENT_MS - _ms) / self.MOMENT_TEILE[2])

    def ring_einrichten(self, titel):
        self._titel = str(titel)
        self._teile, self._weg, self._auf = [], False, None
        self._bild, self._punkt = None, 0.0
        self._mom, self._mom_wert, self._mom_offen = 1.0, 0.0, False
        self._mom_text = ("", "")
        self._uhr_mom = _lauf(self, self._mom_schritt, self.MOMENT_MS)
        self._uhr_mom.setEasingCurve(QEasingCurve.Linear)
        self.leit_einrichten()
        self.setMouseTracking(True)
        self._takt = QTimer(self)
        self._takt.setInterval(50)
        self._takt.timeout.connect(self._weiter)
        self._hoehe()

    # ---- Inhalt ---------------------------------------------------------
    def teile_setzen(self, teile):
        """[(Name, Wert, "CYAN")] - was null oder kleiner ist, faellt weg.
        Die Farbe als NAME aus `theme`: nach einem Farbwechsel stimmt sie
        sofort wieder."""
        self._teile = [(str(n), float(w), f) for n, w, f in teile
                       if w and w > 0]
        self._auf = None
        self._hoehe()

    def verdecken(self, an):
        """Eine der Zahlen ist verdeckt: keine Anteile mehr zeigen."""
        self._weg = bool(an)
        self._auf = None
        self._hoehe()

    def zu_sehen(self):
        """Die Teile, die gezeigt werden duerfen."""
        if self._weg or self.ist_zensiert():
            return []
        return [(n, w, getattr(theme, f)) for n, w, f in self._teile]

    def zensur_setzen(self, an):
        super().zensur_setzen(an)
        self._auf = None
        self._hoehe()

    def anteile(self):
        """Ganze Prozent je Teil, zusammen immer 100."""
        teile = self.zu_sehen()
        s = sum(w for _n, w, _f in teile)
        if not s:
            return []
        roh = [w * 100.0 / s for _n, w, _f in teile]
        ganz = [int(x) for x in roh]
        for i in sorted(range(len(roh)), key=lambda i: ganz[i] - roh[i])[
                :100 - sum(ganz)]:
            ganz[i] += 1
        return ganz

    def _hoehe(self):
        n = len(self.zu_sehen())
        self.HOCH = 58 if KLASSISCH else self.RING + ((n + 1) // 2) * self.ZEILE + (4 if n else 0)
        self.setFixedHeight(self.HOCH)
        self._bild = None
        self.updateGeometry()
        self.update()

    def changeEvent(self, ev):
        super().changeEvent(ev)
        if ev.type() in (QEvent.StyleChange, QEvent.PaletteChange):
            self._bild = None               # anderes Farbschema

    # ---- Bewegung -------------------------------------------------------
    def _schritt(self, v):
        self._bild = None                   # der Ring waechst mit
        super()._schritt(v)

    def showEvent(self, ev):
        super().showEvent(ev)
        self._takt.start()
        if self._mom_offen:
            self._mom_starten()

    def hideEvent(self, ev):
        super().hideEvent(ev)
        self._takt.stop()
        self._uhr_mom.stop()
        self._mom = 1.0

    def _weiter(self):
        if not BEWEGUNG or not self.window().isActiveWindow():
            return
        self._punkt = (self._punkt + 1.5) % 360
        self.update(0, 0, self.width(), self.RING)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._bild = None

    # ---- Maus -----------------------------------------------------------
    def _teil_bei(self, pos):
        teile = self.zu_sehen()
        if not teile or KLASSISCH:
            return None
        x, y = pos.x(), pos.y()
        if y >= self.RING:                  # in der Liste darunter
            i = (int(y - self.RING) // self.ZEILE) * 2 + (
                1 if x >= self.width() / 2 else 0)
            return i if 0 <= i < len(teile) else None
        dx, dy = x - self.width() / 2, y - self._mitte_y()
        if not self._radius() - 14 <= math.hypot(dx, dy) <= self._radius() + 14:
            return None
        grad = (math.degrees(math.atan2(dx, -dy)) + 360) % 360
        ende = 0.0
        s = sum(w for _n, w, _f in teile)
        for i, (_n, w, _f) in enumerate(teile):
            ende += 360 * w / s
            if grad <= ende:
                return i
        return None

    def mouseMoveEvent(self, ev):
        i = self._teil_bei(ev.position())
        if i != self._auf:
            self._auf, self._bild = i, None
            self.update()
        super().mouseMoveEvent(ev)

    def leaveEvent(self, ev):
        if self._auf is not None:
            self._auf, self._bild = None, None
            self.update()
        super().leaveEvent(ev)

    # ---- Malen ----------------------------------------------------------
    @staticmethod
    def _radius():
        return 84

    def _mitte_y(self):
        return self.RING / 2 - 1

    def _grund_malen(self):
        """Skala, Ringstuecke und Namen - aendern sich nur beim Wachsen."""
        d = self.devicePixelRatioF()
        pm = QPixmap(self.size() * d)
        pm.setDevicePixelRatio(d)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        cx, cy, r = self.width() / 2, self._mitte_y(), self._radius()
        for i in range(72):
            a = math.radians(i * 5)
            lang = 9 if i % 6 == 0 else 4
            p.setPen(QPen(_farbe(theme.CYAN, 190 if i % 6 == 0 else 95), 1.2))
            p.drawLine(QPointF(cx + math.cos(a) * (r + 9),
                               cy + math.sin(a) * (r + 9)),
                       QPointF(cx + math.cos(a) * (r + 9 + lang),
                               cy + math.sin(a) * (r + 9 + lang)))
        kreis = QRectF(cx - r, cy - r, 2 * r, 2 * r)
        teile = self.zu_sehen()
        if not teile:
            p.setPen(QPen(_farbe(theme.CYAN, 60), 9))
            p.drawEllipse(kreis)
        auf = QEasingCurve(QEasingCurve.OutCubic).valueForProgress(self._lauf)
        voll = 360.0 * (auf if self._von == 0 else 1.0)
        s = sum(w for _n, w, _f in teile) or 1
        spalt = 4.0 if len(teile) > 1 else 0.0
        start = 90.0
        for i, (_n, w, farbe) in enumerate(teile):
            g = voll * w / s
            b = max(1.0, g - spalt)
            an = self._auf == i
            leise = 90 if self._auf is not None and not an else 255
            for breit, alpha in (((22, 34), (16, 60)) if an
                                 else ((18, 24), (14, 40))) + (
                                     (12 if an else 9, leise),):
                if theme.THEME_HELL and alpha < 90:
                    continue
                p.setPen(QPen(_farbe(farbe, alpha), breit, Qt.SolidLine,
                              Qt.FlatCap))
                p.drawArc(kreis, int((start - spalt / 2) * 16), int(-b * 16))
            start -= g
        p.setPen(QPen(_farbe(theme.CYAN, 60), 1))
        p.drawEllipse(kreis.adjusted(12, 12, -12, -12))
        # die Teile mit Namen und Anteil
        f = self._schrift(11, fett=False)
        p.setFont(f)
        fm = p.fontMetrics()
        halb = self.width() / 2
        for i, ((name, _w, farbe), proz) in enumerate(
                zip(teile, self.anteile())):
            x = (i % 2) * (halb + 6)
            y = self.RING + 2 + (i // 2) * self.ZEILE
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(farbe))
            p.drawRect(QRectF(x, y + 5, 7, 7))
            zahl = f"{proz} %" if proz else "<1 %"
            zb = fm.horizontalAdvance(zahl) + 2
            platz = halb - 6 - 12 - zb - 4
            p.setPen(QColor(theme.TEXT if self._auf == i else theme.MUTED))
            p.drawText(QRectF(x + 12, y, platz, self.ZEILE),
                       Qt.AlignLeft | Qt.AlignVCenter,
                       fm.elidedText(name, Qt.ElideRight, int(platz)))
            p.setPen(QColor(theme.TEXT))
            p.drawText(QRectF(x + halb - 6 - zb, y, zb, self.ZEILE),
                       Qt.AlignRight | Qt.AlignVCenter, zahl)
        p.end()
        self._bild = (d, pm)

    def mitte(self):
        """(oben, gross, unten) - was in der Mitte steht."""
        teile = self.zu_sehen()
        if self._auf is not None and self._auf < len(teile):
            name, w, _f = teile[self._auf]
            return name, isk_kurz(w), isk(w)
        if self._mom_glanz() > 0.35:            # neuer Gewinn (emm1717)
            f = QEasingCurve(QEasingCurve.OutCubic).valueForProgress(
                min(1.0, self._mom * self.MOMENT_MS / 1260.0))
            return (self._mom_text[0], "+" + isk_kurz(self._mom_wert * f),
                    self._mom_text[1])
        n = self._jetzt()
        if n is None:                       # verdeckt oder noch keine Zahl
            return self._titel, self.text(), ""
        return self._titel, isk_kurz(n), self.gemalter_text()

    def _klassisch_malen(self):
        """Titel oben, Zahl darunter - wie die Karte bis 1.1.9."""
        p = QPainter(self)
        p.setFont(self._schrift(13, fett=False))
        p.setPen(QColor(theme.MUTED))
        p.drawText(QRectF(0, 0, self.width(), 18),
                   Qt.AlignLeft | Qt.AlignVCenter, self._titel)
        text = self.text()
        f = self._schrift(self._passend(text, self.width() - 4, 26))
        ton = self._ton()
        p.setPen(QColor(theme.TEXT) if ton == QColor(theme.CYAN) else ton)
        p.setFont(f)
        p.drawText(QRectF(0, 20, self.width(), 36),
                   Qt.AlignLeft | Qt.AlignVCenter, text)
        p.end()

    def paintEvent(self, ev):
        if KLASSISCH:
            return self._klassisch_malen()
        if self._bild is None or self._bild[0] != self.devicePixelRatioF():
            self._grund_malen()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.drawPixmap(0, 0, self._bild[1])
        cx, cy, r = self.width() / 2, self._mitte_y(), self._radius()
        # der Lichtpunkt mit seinem Schweif
        aussen = QRectF(cx - r - 11, cy - r - 11, 2 * r + 22, 2 * r + 22)
        for i in range(6):
            p.setPen(QPen(_farbe(theme.CYAN, 200 - i * 34), 3, Qt.SolidLine,
                          Qt.FlatCap))
            p.drawArc(aussen, int((90 - self._punkt + i * 5) * 16), 5 * 16)
        glanz = self._mom_glanz()
        if glanz > 0:                           # der Ring wird gruen
            kreis = QRectF(cx - r, cy - r, 2 * r, 2 * r)
            p.setBrush(Qt.NoBrush)
            for breit, alpha in ((26, 30), (18, 62), (10, 235)):
                p.setPen(QPen(_farbe(theme.GREEN_BRIGHT, alpha * glanz),
                              breit))
                p.drawEllipse(kreis)
        oben, gross, unten = self.mitte()
        platz = 2 * r - 34
        ton = QColor(theme.GREEN_BRIGHT) if glanz > 0.35 else self._ton()
        px = self._passend(gross, platz, 38)
        f = self._schrift(px)
        fm = QFontMetricsF(f)
        self._leuchten(p, cx - fm.horizontalAdvance(gross) / 2,
                       cy + fm.capHeight() / 2, f, gross, ton, hell=True)
        breit = 2 * r - 44
        p.setFont(self._schrift(self._passend(oben, breit, 12), fett=False))
        p.setPen(QColor(theme.MUTED))
        p.drawText(QRectF(cx - r, cy - 46, 2 * r, 16), Qt.AlignCenter, oben)
        p.setFont(self._schrift(self._passend(unten, breit, 12)))
        p.setPen(_farbe(ton))
        p.drawText(QRectF(cx - r, cy + 28, 2 * r, 16), Qt.AlignCenter, unten)
        p.end()
