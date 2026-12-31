"""Die Karten auf "My build plans" (emm1754).

Nutzer 27.12.2026: "My blueprints die mittel Spalte wo die Bauplaene zu sehen
sind sieht fuer mich etwas veraltet aus", dann aus zwei Entwuerfen "A, Karten":
derselbe Rahmen wie im Bauplan, Titelzeile, Gewinn / Marge / Bauzeit als
Spalten, die Knoepfe in einer eigenen Reihe darunter. Nur umgeordnet - jede
Angabe und jeder Knopf war schon da."""
import re

from PySide6.QtCore import (QEvent, QPoint, QPointF, QRect, QRectF, QSize,
                            Qt)
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QLinearGradient,
                           QPainter, QPainterPath, QPen, QPixmap,
                           QPolygonF)
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel,
                               QProgressBar, QScrollArea, QSplitter, QWidget)

from . import cockpit, icons, theme
from .cockpit import HoloKarte, _farbe
from .layout_schutz import widget_an
from .sci_knopf import breit_genug, sci
from .tooltips import ohne_regel

_ANGABE = re.compile(r"(background|border)\s*:\s*[^;}]*?"
                     r"(rgba?\([^)]*\)|#[0-9A-Fa-f]{6})")
_SCHLICHT = "/* plain */"
_WERT = re.compile(r"\s*(\u2248\s*)?[+\-\u2212]?\d")


def css_farbe(text):
    """"#RRGGBB" oder "rgba(r,g,b,a)" (a als Bruch) -> QColor."""
    if text.startswith("#"):
        return QColor(text)
    z = [float(x) for x in text[text.index("(") + 1:-1].split(",")]
    c = QColor(int(z[0]), int(z[1]), int(z[2]))
    if len(z) > 3:
        c.setAlphaF(max(0.0, min(1.0, z[3])))
    return c


def karten_ton(css):
    """(Grund oder None, Farbe von Rand und Winkeln) aus dem Stylesheet, das
    `_plan_farb_stil` der Karte gibt - EINE Quelle fuer die Farbe."""
    f = {k: css_farbe(v) for k, v in _ANGABE.findall(ohne_regel(css or ""))}
    rand = None if _SCHLICHT in (css or "") else f.get("border")
    rand = QColor(theme.CYAN) if rand is None else QColor(rand.rgb())
    return f.get("background"), rand


class PopRahmen(QWidget):
    """DIE KARTE KOMMT UNTER DER MAUS HERVOR (emm1764, Nutzer 27.12.2026: "in
    my buildplans haette ich gerne wenn ich mit der maus ueber die Bauplaene
    hovere, das die so hervorpoppen ein bisschen"). Die Karte selbst bleibt
    stehen: ruecken Knoepfe unter der Maus weg, klickt man daneben, und am
    Rand wuerde sie zittern. Gemalt wird NUR AUSSEN HERUM - ein breiterer
    Rand, die Winkel weiter draussen, Schatten und Schein. Er liegt auf der
    SEITE, denn links und rechts endet die Rollflaeche genau an der Karte."""

    WEIT = 5                    # so viel groesser wirkt die Karte je Seite
    LUFT = 16                   # Platz fuer den Schatten

    @staticmethod
    def seite_von(karte):
        """(Seite, Rollflaeche) - oder (None, None): dort wird nicht gepoppt."""
        roll = seite = None
        w = karte.parentWidget()
        while w is not None:
            if roll is None and isinstance(w, QScrollArea):
                roll, seite = w, w.parentWidget()
            if roll is not None and isinstance(w, QSplitter):
                seite = w.parentWidget()
                break
            w = w.parentWidget()
        return (seite, roll) if seite is not None else (None, None)

    def __init__(self, karte, seite, roll):
        super().__init__(seite)
        self._karte, self._roll = karte, roll
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        roll.verticalScrollBar().valueChanged.connect(self.stellen)
        # (emm1769) beim Ziehen und Sortieren wandert die HUELLE der Karte,
        # nicht die Karte in ihr - der Rahmen blieb am alten Platz stehen
        karte.parentWidget().installEventFilter(self)
        self.stellen()
        self.show()
        self.raise_()

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.Move:
            try:
                self.stellen()
            except (RuntimeError, AttributeError):
                pass                 # die Karte wird gerade abgebaut
        return False

    def stellen(self, *_):
        o = self._karte.mapTo(self.parentWidget(), QPoint(0, 0))
        self.setGeometry(QRect(o, self._karte.size()).adjusted(
            -self.LUFT, -self.LUFT, self.LUFT, self.LUFT))
        self.update()

    def paintEvent(self, ev):
        k, v = self._karte, self._karte._nah
        if v <= 0:
            return
        p = QPainter(self)
        # weggerollte Teile der Karte bekommen keinen Rahmen
        vp = self._roll.viewport()
        oben = self.mapFromGlobal(vp.mapToGlobal(QPoint(0, 0))).y()
        band = QRect(0, oben - self.LUFT, self.width(),
                     vp.height() + 2 * self.LUFT)
        karte = QRectF(self.rect()).adjusted(self.LUFT, self.LUFT,
                                             -self.LUFT, -self.LUFT)
        if karte.top() < oben - 1:
            band.setTop(oben)
        if karte.bottom() > oben + vp.height() + 1:
            band.setBottom(oben + vp.height())
        aussen = QPainterPath()
        aussen.addRect(QRectF(band))
        innen = QPainterPath()
        innen.addRect(karte.adjusted(1, 1, -1, -1))
        p.setClipPath(aussen.subtracted(innen))
        g = self.WEIT * v
        r = karte.adjusted(1 - g, 1 - g, g - 1, g - 1)
        ton = k.ton()
        p.setRenderHint(QPainter.Antialiasing)
        p.setBrush(Qt.NoBrush)
        for i in range(10, 0, -1):              # Schatten, dann der Schein
            p.setPen(QPen(_farbe(Qt.black, 105 * v * (1 - i / 11) ** 1.5), 2))
            p.drawRoundedRect(r.adjusted(-i, -i + 2, i, i + 2), i, i)
        for i in range(4, 0, -1):
            p.setPen(QPen(_farbe(ton, 80 * v * (1 - i / 5)), 1.5))
            p.drawRoundedRect(r.adjusted(-i, -i, i, i), i, i)
        p.setRenderHint(QPainter.Antialiasing, False)
        k.grund_malen(p, r)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(_farbe(ton, 170), 1))
        p.drawRect(r.adjusted(0.5, 0.5, -0.5, -0.5))
        cockpit._winkel(p, r.adjusted(1, 1, -1, -1), 9 + v * 16, ton, 2.0)
        p.end()


def schrift_auf(grund):
    """Dunkle oder helle Schrift - was sich vom Grund besser abhebt."""
    def hell(c):
        return 0.299 * c.red() + 0.587 * c.green() + 0.114 * c.blue()
    return max((QColor(theme.BG), QColor(theme.TEXT)),
               key=lambda c: abs(hell(c) - hell(grund)))


class TitelLabel(QLabel):
    """Der Titel eines Bauplans als PLAKETTE in der Farbe der Karte, rechts
    schraeg mit zwei Streifen (emm1765, Nutzer 28.12.2026: "B"). Der schwarze
    Rand um die Schrift davor (emm1764) sah aus "so comic style ... und nicht
    nach Scifi". Zu lang -> "...", `text()` bleibt."""

    PX = 15
    LINKS, RECHTS, SCHRAEG, STREIFEN = 10, 20, 10, 19

    def _mehr(self, g, breit):
        return QSize(breit, max(g.height(), self.fontMetrics().height() + 4))

    def sizeHint(self):
        g = super().sizeHint()
        return self._mehr(g, g.width() + self.LINKS + self.RECHTS
                          + self.STREIFEN)

    def minimumSizeHint(self):
        return self._mehr(super().minimumSizeHint(), 0)

    def paintEvent(self, ev):
        fm, h = self.fontMetrics(), self.height()
        rand = self.LINKS + self.RECHTS
        frei = self.width() - rand - self.STREIFEN
        if frei <= 0:
            return
        tx = fm.elidedText(self.text(), Qt.ElideRight, frei)
        ton = self.palette().color(self.foregroundRole())
        b = min(fm.horizontalAdvance(tx) + rand, self.width() - self.STREIFEN)

        def streifen(x0, x1, farbe):
            p.setBrush(farbe)
            p.drawPolygon(QPolygonF([
                QPointF(x0 + self.SCHRAEG, 1), QPointF(x1 + self.SCHRAEG, 1),
                QPointF(x1, h - 1), QPointF(x0, h - 1)]))
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        g = QLinearGradient(0, 0, b, 0)
        g.setColorAt(0, ton)
        g.setColorAt(1, _farbe(ton, 170))
        p.setBrush(g)
        p.drawPolygon(QPolygonF([
            QPointF(0, 1), QPointF(b, 1), QPointF(b - self.SCHRAEG, h - 1),
            QPointF(0, h - 1)]))
        streifen(b - 6, b - 1, _farbe(ton, 150))
        streifen(b + 3, b + 8, _farbe(ton, 70))
        p.setPen(schrift_auf(ton))
        p.drawText(self.rect().adjusted(self.LINKS, 0, 0, 0),
                   int(Qt.AlignLeft | Qt.AlignVCenter | Qt.TextSingleLine), tx)
        p.end()


class PlanKarte(HoloKarte):
    """Rahmen einer Zeilen-Karte. Heisst weiter "Card" - Farbwahl, Filter und
    Sortieren finden sie wie bisher. `kopf`: Hoehe der Titelzeile. `pop`:
    kommt unter der Maus hervor (emm1764)."""

    def __init__(self, kopf=0, pop=False):
        self._pop, self._pop_r, self._nah_von = pop, None, 0.0
        super().__init__("")
        self.setObjectName("Card")
        self.setStyleSheet("")
        self._kopf = kopf
        self.rand()

    def rand(self, seite=12):
        """Luft links und rechts - im sehr schmalen Fenster weniger."""
        self.inhalt.setContentsMargins(seite, 7, seite, 10)

    def setStyleSheet(self, css):
        """Auch ohne eigene Farbe 1 px Rand - sonst waere diese Karte zwei
        Pixel hoeher als eine farbige."""
        if "border:" not in ohne_regel(css or ""):
            css = (f"QFrame#Card {{ border: 1px solid {theme.BORDER}; }} "
                   f"{_SCHLICHT} {css or ''}")
        super().setStyleSheet(css)

    def ton(self):
        return karten_ton(self.styleSheet())[1]

    def grund_malen(self, p, r):
        grund = karten_ton(self.styleSheet())[0]
        p.fillRect(r, cockpit.karten_farbe())
        if grund is not None and grund.alpha() < 255:
            p.fillRect(r, grund)                # der Hauch der Plan-Farbe
        if self._pop and self._nah > 0:
            p.fillRect(r, _farbe(self.ton(), 20 * self._nah))

    def _nah_setzen(self, an):
        self._nah_von = self._nah       # mitten in der Bewegung: von dort aus
        super()._nah_setzen(an)

    def _naeher(self, v):
        if not self._pop:
            super()._naeher(v)
            return
        self._nah = self._nah_von + (self._nah_ziel - self._nah_von) * float(v)
        if self._nah <= 0 or not self.isVisible() or not cockpit.BEWEGUNG:
            self._pop_weg()
        elif self._pop_r is None:
            seite, roll = PopRahmen.seite_von(self)
            if seite is not None:
                self._pop_r = PopRahmen(self, seite, roll)
        else:
            self._pop_r.update()
        self.update()

    def _pop_weg(self):
        r, self._pop_r = self._pop_r, None
        if r is not None:
            r.hide()
            r.deleteLater()

    def hideEvent(self, ev):
        self._pop_weg()
        self._nah = self._nah_von = self._nah_ziel = 0.0
        super().hideEvent(ev)

    def moveEvent(self, ev):
        super().moveEvent(ev)
        if self._pop_r is not None:
            self._pop_r.stellen()

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        if self._pop_r is not None:
            self._pop_r.stellen()

    def paintEvent(self, ev):
        if cockpit.KLASSISCH:
            QFrame.paintEvent(self, ev)
            return
        ton = self.ton()
        w, h = self.width(), self.height()
        p = QPainter(self)
        r = QRectF(1, 1, w - 2, h - 2)
        self.grund_malen(p, r)
        if self._pop_r is None:                 # sonst malt ihn der Rahmen
            p.setPen(QPen(_farbe(theme.BORDER), 1))
            p.drawRect(QRectF(1.5, 1.5, w - 3, h - 3))
        if self._kopf:
            g = QLinearGradient(12, 0, w - 12, 0)
            g.setColorAt(0, _farbe(ton, 150))
            g.setColorAt(1, _farbe(ton, 25))
            p.fillRect(QRectF(12, self._kopf, w - 24, 1.4), g)
        if self._pop_r is None:
            p.setRenderHint(QPainter.Antialiasing)
            k = 9 * (0.2 + 0.8 * self._offen)
            cockpit._winkel(p, QRectF(2, 2, w - 4, h - 4),
                            k + self._nah * 16, ton, 2.0)
        p.end()


class WertLabel(QLabel):
    """"Margin +66.6 %" als kleine Ueberschrift und Wert darunter. Der Text
    selbst bleibt, wie ihn die Stellen setzen, die ihn fuellen."""

    HOCH = 40

    def __init__(self, text=""):
        super().__init__(text)
        self.setFixedHeight(self.HOCH)

    def teile(self):
        """(Ueberschrift, Wert); ohne Zahl ("not estimable") nur der Wert."""
        text = self.text().strip()
        m = _WERT.search(text)
        if m is None or m.start() == 0:
            return "", text
        return text[:m.start()].strip().upper(), text[m.start():].strip()

    def _schriften(self):
        klein, gross = QFont(self.font()), QFont(self.font())
        klein.setPixelSize(11)
        klein.setBold(True)
        klein.setLetterSpacing(QFont.AbsoluteSpacing, 1)
        gross.setPixelSize(15)
        gross.setBold(True)
        return klein, gross

    def sizeHint(self):
        kopf, wert = self.teile()
        klein, gross = self._schriften()
        return QSize(int(max(QFontMetricsF(klein).horizontalAdvance(kopf),
                             QFontMetricsF(gross).horizontalAdvance(wert)))
                     + 8, self.HOCH)

    minimumSizeHint = sizeHint

    def paintEvent(self, ev):
        kopf, wert = self.teile()
        klein, gross = self._schriften()
        p = QPainter(self)
        r = QRectF(self.contentsRect())
        if kopf:
            p.setFont(klein)
            p.setPen(QColor(theme.MUTED))
            p.drawText(QRectF(r.left(), r.top() + 1, r.width(), 15),
                       int(Qt.AlignLeft | Qt.AlignVCenter), kopf)
            r.setTop(r.top() + 16)
        p.setFont(gross)
        p.setPen(self.palette().color(self.foregroundRole()))
        p.drawText(r, int(Qt.AlignLeft | Qt.AlignVCenter), wert)
        p.end()


class PlanBalken(QProgressBar):
    """Duenner Fortschrittsbalken; sein Text steht im `label` der Titelzeile."""

    def __init__(self, label):
        super().__init__()
        self.text_label = label
        self.setTextVisible(False)
        self.setFixedHeight(8)
        self.setMinimumWidth(40)

    def setFormat(self, text):
        super().setFormat(text)
        self.text_label.setText(text)

    def setToolTip(self, text):
        super().setToolTip(text)
        self.text_label.setToolTip(text)


class ZeilenKarte(PlanKarte):
    """Karte auf den uebrigen Industry-Seiten (emm1759, Nutzer 27.12.2026:
    "Ansichten die noch altes Design haben?", "Ja, alle fuenf"): derselbe
    Rahmen wie auf "My build plans", `kopfzeile` = Titel links, Rest rechts."""

    KOPFZEILE = 34

    def __init__(self, ton=None):
        super().__init__(kopf=self.KOPFZEILE)
        self._eigen = ton
        self.inhalt.setSpacing(6)
        self.kopfzeile = QHBoxLayout()
        self.kopfzeile.setContentsMargins(0, 0, 0, 0)
        self.kopfzeile.setSpacing(8)
        halter = QWidget()
        halter.setFixedHeight(self.KOPFZEILE - 9)
        halter.setLayout(self.kopfzeile)
        self.inhalt.addWidget(halter)
        self.inhalt.addSpacing(2)

    def showEvent(self, ev):
        """Abzeichen in ihrer eigenen Hoehe, mittig in der Titelzeile."""
        for i in range(self.kopfzeile.count()):
            w = widget_an(self.kopfzeile, i)
            if w is not None:
                self.kopfzeile.setAlignment(w, Qt.AlignVCenter)
        super().showEvent(ev)

    def ton(self):
        return QColor(self._eigen) if self._eigen else super().ton()


def rahmen_bild(pm, groesse, symbol="factory"):
    """Bild einer Struktur: runde Ecken, duenner Rand (emm1763). `pm` darf
    None sein - dann steht `symbol` darin, nie ein falsches Bild."""
    aus = QPixmap(groesse, groesse)
    aus.fill(Qt.transparent)
    p = QPainter(aus)
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    weg = QPainterPath()
    weg.addRoundedRect(QRectF(1, 1, groesse - 2, groesse - 2), 6, 6)
    p.setClipPath(weg)
    if pm is not None and not pm.isNull():
        p.drawPixmap(0, 0, groesse, groesse, pm)
    else:
        p.fillPath(weg, QColor(theme.PANEL2))
        g = groesse // 2
        icons.icon(symbol, theme.MUTED).paint(
            p, (groesse - g) // 2, (groesse - g) // 2, g, g)
    p.setClipping(False)
    p.setPen(QPen(QColor(theme.BORDER), 1.4))
    p.drawPath(weg)
    p.end()
    return aus


class UmbruchZeile(QWidget):
    """Knoepfe und dahinter EIN breiter Schalter, der in die zweite Zeile
    rutscht, wenn es eng wird (emm1759: auf Deutsch ragten die Karten der
    Doctrines sonst seitlich aus der Seite)."""

    def __init__(self, knoepfe, dahinter):
        super().__init__()
        self.dahinter = dahinter
        self.zwei = False
        self.vorne = QHBoxLayout()
        self.vorne.setSpacing(4)
        for k in knoepfe:
            self.vorne.addWidget(k)
        self.vorne.addStretch(1)
        self.gitter = QGridLayout(self)
        self.gitter.setContentsMargins(0, 0, 0, 0)
        self.gitter.setSpacing(4)
        self.gitter.setColumnStretch(1, 1)
        self.gitter.addLayout(self.vorne, 0, 0)
        self.gitter.addWidget(dahinter, 0, 1)

    def bedarf(self):
        return (self.vorne.sizeHint().width() + 4
                + self.dahinter.sizeHint().width())

    def minimumSizeHint(self):
        return QSize(max(self.vorne.sizeHint().width(),
                         self.dahinter.sizeHint().width()),
                     super().minimumSizeHint().height())

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        # 16 px Luft zurueck: sonst koennte ein kommender und gehender
        # Rollbalken die Zeile hin und her springen lassen
        zwei = ev.size().width() < self.bedarf() + 16 * self.zwei
        if zwei != self.zwei:
            self.zwei = zwei
            self.gitter.removeWidget(self.dahinter)
            self.gitter.addWidget(self.dahinter, *((1, 0, 1, 2) if zwei
                                                   else (0, 1)))


HOCH = 30                               # Hoehe der Knopfreihe


def knopf_haut(knopf, ton=None, voll=False):
    """Die Haut eines Knopfs in der Reihe. Ohne `ton` folgt sie seinem
    Stylesheet (Schloss: voll amber, solange reserviert ist)."""
    knopf.setFixedHeight(HOCH)
    if "font-size:11px" in knopf.styleSheet():      # in einer Reihe: eine Schrift
        knopf.setStyleSheet(knopf.styleSheet().replace("font-size:11px",
                                                       "font-size:13px"))
    haut = (sci(knopf, "CYAN", "klein", aus_css=True) if ton is None
            else sci(knopf, ton, "klein"))
    if voll:
        haut.rang = "haupt"
    knopf_breite(knopf)
    return haut


def knopf_breite(knopf):
    """Breit genug fuer die Schrift der Haut."""
    if getattr(knopf, "_sci", None) is not None and knopf.text():
        breit_genug(knopf, immer=True)


def titel_stil(label, ton=None, px=13):
    """Titelzeile: wie der Titel jeder Karte, aber in der Schreibweise des
    Nutzers gemerkt (`text()` bleibt, nur gezeigt wird gross)."""
    f = QFont(label.font())
    f.setPixelSize(px)
    f.setWeight(QFont.ExtraBold)
    f.setLetterSpacing(QFont.AbsoluteSpacing, 1.6)
    f.setCapitalization(QFont.AllUppercase)
    label.setFont(f)
    if ton is not None:
        label.setStyleSheet(f"color:{ton.name()};")
