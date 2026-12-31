"""Basis-Bausteine der Oberflaeche: ISK-Formatierung, sortierende
Tabellenzelle und die beiden ISK-Eingabefelder.

Ausgelagert in Sitzung 8, damit `mw_bauplan_tabs.py` sie nutzen kann, ohne
`main_window` zu importieren (das waere ein Zirkel-Import - main_window
importiert die Mixins ja selbst).

Die Ruempfe sind WOERTLICH aus main_window.py verschoben, kein Zeichen
geaendert. ACHTUNG beim Aufraeumen: `__lt__`, `textFromValue`,
`valueFromText` und `validate` sehen "nie aufgerufen" aus - sie sind
Qt-Overrides und werden vom Framework gerufen. Nicht loeschen.
"""
from PySide6.QtCore import QEvent, QObject, Qt, QTimer
from PySide6.QtGui import QColor, QFontMetrics, QImage, QPalette
from PySide6.QtWidgets import (QAbstractButton, QAbstractScrollArea,
                               QAbstractSpinBox, QApplication, QComboBox, QDialog,
                               QDoubleSpinBox, QLineEdit, QSlider, QSpinBox, QStyle,
                               QStyleOptionViewItem, QStylePainter, QTableWidgetItem,
                               QTreeWidgetItem, QFrame, QVBoxLayout, QWidget)

from ..config import KEIN_DECRYPTOR
from ..sprache import t
from . import icons, layout_schutz, theme


def stil_von(widget):
    """Der Stil, mit dem `widget` gezeichnet wird - OHNE `widget.style()`
    (emm1844): PySide haengt Qts Stil sonst als Verweis an die Huelle des
    Widgets, und der ueberlebt den Stil. Stirbt danach das Widget, folgt
    PySide dem toten Verweis - so sieht der Absturz vom 29.12.2026 im
    Speicherabbild aus (nicht nachgestellt). Der Maler nennt denselben Stil,
    mit den Regeln dieses Widgets (`QApplication.style()` kennt sie nicht:
    Text sprang um bis zu 9 px)."""
    if widget is None:
        return QApplication.style()
    global _stil_flaeche
    if _stil_flaeche is None:
        _stil_flaeche = QImage(1, 1, QImage.Format_ARGB32_Premultiplied)
    maler = QStylePainter()
    maler.begin(_stil_flaeche, widget)
    try:
        return maler.style()
    finally:
        maler.end()


_stil_flaeche = None

# (emm1658) Vor dem ersten Fenster: PySide-Fehler mit toten Verweisen in
# eingehaengten Layouts abfangen (Absturz ohne Meldung).
layout_schutz.aktivieren()

# KEIN_DECRYPTOR steht in config.py, wo die uebrigen gespeicherten Werte
# liegen - EINE Wahrheit. Hier nur weitergereicht, damit die UI-Module ihn
# zusammen mit `dec_anzeige` aus derselben Datei holen.
__all__ = ["KEIN_DECRYPTOR", "dec_anzeige", "isk", "tab_icon", "tab_icon_at",
           "NumericItem", "IskMillionSpin", "IskGroupedSpin",
           "MinimizableDialog", "ohne_mausrad", "combos_ohne_mausrad",
           "kopier_menue", "kontext_menue", "kopier_wert", "zellen_text",
           "ZahlVorneSpin"]


def dec_anzeige(nm):
    """Decryptor-Name fuer die ANZEIGE. Der gespeicherte Schluessel bleibt
    deutsch (s. KEIN_DECRYPTOR), die Beschriftung nicht - sonst stand
    "Kein Decryptor" mitten in der englischen Oberflaeche. Echte
    Decryptor-Namen sind EVE-Eigennamen und bleiben, wie sie sind."""
    return t("No decryptor") if nm == KEIN_DECRYPTOR else nm


def tab_icon(tabs, widget, text, name):
    """Reiter mit GEZEICHNETEM Symbol statt Emoji im Reitertext.

    Gleiche Bauweise wie `_btn_icon` (Sitzung 9, Knoepfe) und
    `_combo_item` (Auswahllisten): der TEXT bleibt sauber lesbar - wichtig
    fuer Suche, Screenreader und die Prueftexte -, das Symbol kommt aus dem
    eigenen Set und sieht damit auf jedem Betriebssystem gleich aus statt
    je nach Emoji-Font zu variieren.

    Faellt das Symbol aus, bleibt der Reiter voll bedienbar und beschriftet -
    er hat dann eben keins. Der Reiter darf NIE an einem fehlenden Bild
    haengen, deshalb wird er ZUERST angelegt und das Symbol danach gesetzt.

    Gibt den Index des neuen Reiters zurueck.
    """
    _i = tabs.addTab(widget, text)
    try:
        tabs.setTabIcon(_i, icons.icon(name))
    except Exception:
        pass
    return _i


def tab_icon_at(tabs, pos, widget, text, name):
    """Wie `tab_icon`, nur an einer festen POSITION eingefuegt.

    Drei Bauplan-Reiter werden nachtraeglich einsortiert (Blueprints vor
    Materialien vor Runplaner) und liefen deshalb ueber `insertTab` mit
    Emoji im Text. Emojis sehen je nach Betriebssystem-Font anders aus -
    genau dafuer gibt es das eigene Symbol-Set (Sitzung 9).

    Auch hier: Reiter ZUERST anlegen, Symbol danach. Faellt es aus, bleibt
    der Reiter voll bedienbar und beschriftet.
    """
    tabs.insertTab(pos, widget, text)
    try:
        tabs.setTabIcon(pos, icons.icon(name))
    except Exception:
        pass
    return pos


# ---- KOPIERBARE NAMEN IN EINER BAUM-SPALTE --------------------------------
# NUTZER, 15.09.2026 (Runplaner): "im Runplaner steht Silicon Diborite - klickt
# man drauf, bekommt man Silicon Diborite Reaction Formula ins Clipboard", und
# der Name soll einen kleinen Rahmen tragen wie die Run-Zahlen daneben.
#
# OHNE JEDE HERVORHEBUNG (Nutzer, 15.09.2026, nach dem Ausprobieren: "ich
# moechte, dass die Items also Tungsten Carbide wieder normal aussehen, also
# ohne Amber-Rahmen und einfach wieder weiss - oder blau, wenn in Bau").
# Ein Rahmen und ein Chip waren beide zu laut. Die Zeile sieht jetzt wieder
# genau so aus wie vorher; klickbar ist sie trotzdem.
#
# WAS BLEIBT, ist die Trefferflaeche: `kopier_text_rect` sagt, wo der TEXT
# steht. Nur dort kopiert ein Klick - das Kaestchen daneben bleibt frei,
# sonst ueberschriebe jeder Haken still die Zwischenablage.
ROLLE_KOPIERNAME = Qt.UserRole + 8
# Je Runplaner-Zeile die Klick-Werte [(tid, Runs je Kopie, reaktion)] -
# jede Namens-Kopie merkt damit die Job-Zuordnung mit (emm402).
ROLLE_KLICKWERTE = Qt.UserRole + 9
# DER NAME IST DER KNOPF (emm1304, Nutzer 07.12.2026: "jeder Blueprint, ERZ
# Reaction name soll der Amber knopf sein. beim draufklicken auf den namen
# wird schon kopiert" / "dass man direkt auf MultispectrumSHield Hardener
# klicken kann"). ERSETZT beide Entscheide darueber: "ohne Amber-Rahmen"
# (15.09.2026) und "kein Kopieren per Linksklick" (emm401 - der Klick merkte
# die Job-Zuordnung damals nicht; seit emm402 tut er es).
# Wert der Rolle an Spalte 0: "an" = amber, Klick kopiert; "grau" = grau,
# Klick kopiert (gedeckte Erz-Zeile); "aus" = grau, KEIN Klick (emm1244:
# gedeckte Bau-Zeile). Ohne Wert ist der Name gewoehnlicher Text.
ROLLE_NAMENSKNOPF = Qt.UserRole + 13


def kopier_text_rect(option_oder_view, index, item_rect=None):
    """Das Rechteck, in dem der TEXT dieser Zelle steht.

    Dieselbe Rechnung fuer das Zeichnen und fuer den Klick - sonst sitzt der
    Rahmen woanders als die Trefferflaeche, und der Nutzer klickt ins Leere.
    Faellt die Style-Rechnung aus, bleibt ein ehrlicher Rueckfall: alles
    rechts vom Kaestchen.
    """
    try:
        if isinstance(option_oder_view, QStyleOptionViewItem):
            opt, widget = option_oder_view, option_oder_view.widget
        else:
            widget = option_oder_view
            opt = QStyleOptionViewItem()
            opt.initFrom(widget)
            opt.rect = item_rect
            opt.features |= QStyleOptionViewItem.HasCheckIndicator
            opt.text = str(index.data(Qt.DisplayRole) or "")
        style = stil_von(widget)                        # emm1844
        r = style.subElementRect(QStyle.SE_ItemViewItemText, opt, widget)
        # DER TEXT KOMMT AUS DEM MODELL, nicht aus opt.text: der Delegate
        # leert opt.text, weil er die Beschriftung selbst auf den Chip malt.
        # Wuerde die Breite aus opt.text kommen, waere der Chip 0 px breit.
        _txt = str(index.data(Qt.DisplayRole) or "") if index is not None else ""
        # AM TEXT KLEBEN, NICHT AN DER SPALTE: ein Chip ueber die ganze
        # Spaltenbreite saehe aus wie ein Eingabefeld.
        breite = QFontMetrics(opt.font).horizontalAdvance(_txt) + 8
        if breite > 0:
            r.setWidth(min(r.width(), breite))
        return r
    except Exception:
        _r = (option_oder_view.rect
              if isinstance(option_oder_view, QStyleOptionViewItem)
              else item_rect)
        return _r.adjusted(24, 0, 0, 0) if _r is not None else None


from PySide6.QtWidgets import QStyledItemDelegate as _QSID1304   # noqa: E402


class NamensKnopf(_QSID1304):
    """Zeichnet den NAMEN in Spalte 0 eines Baums als Knopf und meldet den
    Klick darauf (emm1304) - fuer jede Zeile, die `ROLLE_NAMENSKNOPF` traegt.

    ZEICHNEN: die Zeile wie immer (Kaestchen, Symbol, Text), darum ein
    abgerundeter Rahmen wie bei den Run-Knoepfen daneben: amber bei "an",
    grau bei "grau". "aus" (erledigte Zeile) bekommt KEINEN Rahmen mehr
    (emm1306, Nutzer 08.12.2026 mit Bild: "das sieht mir mehr wie eine
    Warnung aus bei ESI Done" - ein Rahmen um einen Namen, den man nicht
    mehr anklicken kann, las sich wie ein Hinweis; die Zeile sieht jetzt
    aus wie jede andere erledigte Zeile). Bei "an" wird auch der Text
    amber - aber nur,
    wenn die Zeile keine eigene Farbe traegt (gruen abgehakt, violett im
    Bau bleiben lesbar, wie sie sind).
    KLICKEN: genau das gezeichnete Rechteck ist die Trefferflaeche (es wird
    beim Zeichnen gemerkt - dieselbe Rechnung fuer beides, sonst klickt man
    ins Leere). Das Kaestchen links davon bleibt frei: ein Haken darf nie
    still die Zwischenablage ueberschreiben. Gemeldet wird beim LOSLASSEN
    der linken Taste, wenn auch das Druecken auf demselben Knopf lag.
    `bei_klick(item)` bekommt die Zeile."""

    def __init__(self, baum, bei_klick):
        super().__init__(baum)
        self._baum = baum
        self._bei_klick = bei_klick
        self._rects = {}
        self._gedrueckt = None
        baum.setItemDelegateForColumn(0, self)
        baum.viewport().setMouseTracking(True)
        baum.viewport().installEventFilter(self)
        # (emm1305) wird der Baum geleert, sind alle gemerkten Rechtecke
        # alt - hier wegwerfen, nie mitten im Zeichnen.
        try:
            baum.model().modelReset.connect(lambda: self._rects.clear())
        except (RuntimeError, AttributeError):
            pass

    def knopf_rect(self, opt):
        """Rechteck des Knopfs zu einer FERTIG gefuellten Option: der Platz
        des Textes, so breit wie der Text selbst (nicht wie die Spalte)."""
        from PySide6.QtCore import QRect
        widget = opt.widget
        style = stil_von(widget)                        # emm1844
        r = QRect(style.subElementRect(QStyle.SE_ItemViewItemText, opt, widget))
        breite = QFontMetrics(opt.font).horizontalAdvance(opt.text) + 14
        r.setWidth(max(0, min(r.width(), breite)))
        # Der Rahmen liegt UM den Text (gemessen: mit dem Zeilen-Innenabstand
        # des Run planners ist der Textplatz nur 14 px hoch - ein Rahmen
        # innerhalb davon schnitte in die Schrift), bleibt aber in der Zelle.
        return r.adjusted(-3, -3, 3, 3).intersected(
            QRect(opt.rect).adjusted(0, 1, 0, -1))

    def paint(self, painter, option, index):
        art = index.data(ROLLE_NAMENSKNOPF)
        if art not in ("an", "grau"):
            if art == "aus":            # emm1306: kein Rahmen, kein Rechteck
                self._rects.pop(index.internalId(), None)
            super().paint(painter, option, index)
            return
        from PySide6.QtCore import QRect, QRectF
        from PySide6.QtGui import QBrush, QColor, QPainter, QPalette, QPen
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        if art == "an":
            _fg = index.data(Qt.ForegroundRole)
            _c = _fg.color() if isinstance(_fg, QBrush) else None
            if _c is None or _c == QColor(theme.TEXT):
                _pal = QPalette(opt.palette)
                for _rolle in (QPalette.Text, QPalette.HighlightedText):
                    _pal.setColor(_rolle, QColor(theme.AMBER))
                opt.palette = _pal
        widget = opt.widget
        style = stil_von(widget)                        # emm1844
        style.drawControl(QStyle.CE_ItemViewItem, opt, painter, widget)
        r = self.knopf_rect(opt)
        self._rects[index.internalId()] = QRect(r)
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setPen(QPen(QColor(theme.AMBER_DIM if art == "an"
                                   else theme.MUTED), 1))
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(QRectF(r).adjusted(0.5, 0.5, -0.5, -0.5), 4, 4)
        painter.restore()

    def rect_von(self, item):
        """Das zuletzt GEZEICHNETE Knopf-Rechteck dieser Zeile (Koordinaten
        des Viewports) oder None - fuer den Klick und fuer Pruefungen."""
        try:
            return self._rects.get(
                self._baum.indexFromItem(item, 0).internalId())
        except Exception:
            return None

    def _treffer(self, pos):
        idx = self._baum.indexAt(pos)
        if not idx.isValid() or idx.column() != 0:
            return None
        if idx.data(ROLLE_NAMENSKNOPF) not in ("an", "grau"):
            return None
        _zeile = self._baum.visualRect(idx).adjusted(-6, -6, 6, 6)
        r = self._rects.get(idx.internalId())
        if r is None or not _zeile.contains(r.center()):
            # KEIN oder ein ALTES Rechteck (emm1305, Befund der Durchsicht:
            # nach einem Neuaufbau oder Rollen kann das gemerkte Rechteck
            # fehlen oder woanders liegen, bis die Zeile neu gezeichnet ist
            # - der Klick ginge ins Leere). Dann JETZT zeichnen und noch
            # einmal nachsehen.
            self._baum.viewport().repaint()
            r = self._rects.get(idx.internalId())
            if r is None or not _zeile.contains(r.center()):
                return None
        return idx if r.contains(pos) else None

    def eventFilter(self, obj, ev):
        try:
            _typ = ev.type()
            if _typ == QEvent.MouseButtonPress and ev.button() == Qt.LeftButton:
                _idx = self._treffer(ev.position().toPoint())
                self._gedrueckt = (_idx.internalId() if _idx is not None
                                   else None)
            elif (_typ == QEvent.MouseButtonRelease
                  and ev.button() == Qt.LeftButton):
                _idx = self._treffer(ev.position().toPoint())
                _g, self._gedrueckt = self._gedrueckt, None
                if _idx is not None and _idx.internalId() == _g:
                    self._bei_klick(self._baum.itemFromIndex(_idx))
            elif _typ == QEvent.MouseMove:
                if self._treffer(ev.position().toPoint()) is not None:
                    self._baum.viewport().setCursor(Qt.PointingHandCursor)
                else:
                    self._baum.viewport().unsetCursor()
        except RuntimeError:
            pass                      # Baum schon abgeraeumt
        return False


# ---- KARTEN VON HAND ANORDNEN ---------------------------------------------
# NUTZER, 15.09.2026: "koennen wir einen Button einfuehren 'Baupläne selber
# anordnen' und dann kann man die per Drag and Drop so ziehen wie man will.
# Linksklick halten und ziehen, aber scrollen muss auch gehen." Die eigene
# Reihenfolge soll das Schliessen UND ein Update ueberleben.
#
# WARUM KEIN Qt-DRAG-AND-DROP: die Karten haengen in einem QVBoxLayout, nicht
# in einer Liste. Echtes QDrag braeuchte ein Modell, eine MIME-Kodierung und
# eine Drop-Zone - fuer "Widget im Layout verschieben" ist das Verschieben im
# Layout selbst der kuerzere und ruhigere Weg: die Karte folgt der Maus in
# Sprüngen von Platz zu Platz, es gibt kein zweites schwebendes Bild.
#
# MAUSRAD BLEIBT MAUSRAD: gefiltert werden nur Druecken/Bewegen/Loslassen der
# LINKEN Taste. Wheel-Ereignisse laufen unangetastet an die Bildlaufleiste -
# ausdrueckliche Nutzer-Bedingung ("scrollen muss auch gehen").
class BaumGruppe(QWidget):
    """Eine Kopf-Karte und darunter eingerueckte Karten, links mit einer
    Baum-Linie verbunden (emm1100, Nutzer 28.11.2026: "man soll sehen das
    sie mit einer zusammenfuehrenden Linie auf der linken seite der karten
    miteinander verbunden sind wie ein Baum ganz links also am Anfang vom
    Baum eine neue Karte da steht Parallel Buildplans").

    Die Linie wird GEZEICHNET, nicht aus Rahmen zusammengesetzt: sie
    folgt den Karten, egal wie hoch eine wird (ein aufgeklapptes Buendel).
    `linien()` liefert dieselben Strecken, die `paintEvent` zieht - damit
    eine Pruefung messen kann, was gezeichnet wird."""
    EINZUG = 34          # wie die Kinder eines Buendels
    AST_HOEHE = 42       # Mitte einer Plan-Karte (84 px)

    def __init__(self, kopf, farbe, parent=None):
        super().__init__(parent)
        self._farbe = farbe
        self._kopf = kopf
        self._kinder = []
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(7)
        v.addWidget(kopf)
        self._box = QWidget(self)
        self._bv = QVBoxLayout(self._box)
        self._bv.setContentsMargins(self.EINZUG, 0, 0, 0)
        self._bv.setSpacing(7)
        v.addWidget(self._box)

    def kind(self, w):
        self._bv.addWidget(w)
        self._kinder.append(w)

    def kinder(self):
        return list(self._kinder)

    def linien(self):
        """[(x1, y1, x2, y2)]: der Stamm vom Kopf bis zum letzten Kind,
        dann je Kind ein Ast nach rechts bis kurz vor die Karte."""
        # BIS AN DIE KARTE (emm1105, Nutzer-Bild 28.11.2026: "die Striche
        # duerfen gerne bis hin zu den karten gehen und nicht so weit weg
        # driften"): der Ast endet an der linken Kante der KARTE, nicht an
        # einem festen Mass - die Karte kann in ihrer Huelle mittig stehen.
        from PySide6.QtCore import QPoint
        x = self.EINZUG // 2
        aeste = []
        for k in self._kinder:
            if k.isHidden():
                continue
            # de_scan6: aus - Objektname der Plan-Karte, kein Anzeigetext
            karte = k.findChild(QFrame, "Card") or k
            # de_scan6: an
            p = karte.mapTo(self, QPoint(0, 0))
            aeste.append((p.y() + min(karte.height() // 2, self.AST_HOEHE),
                          max(x + 4, p.x())))
        if not aeste:
            return []
        oben = self._kopf.y() + self._kopf.height()
        return ([(x, oben, x, aeste[-1][0])]
                + [(x, y, xe, y) for y, xe in aeste])

    def paintEvent(self, ev):
        super().paintEvent(ev)
        from PySide6.QtGui import QColor, QPainter, QPen
        p = QPainter(self)
        stift = QPen(QColor(self._farbe))
        stift.setWidth(2)
        p.setPen(stift)
        for x1, y1, x2, y2 in self.linien():
            p.drawLine(x1, y1, x2, y2)
        p.end()


class KartenSortierer(QObject):
    """Macht Widgets in einem QVBoxLayout mit der Maus verschiebbar.

    Nur aktiv, solange `aktiv` True ist - im Ruhezustand sieht und aendert
    diese Klasse nichts. Das ist Absicht: die Karten tragen Knoepfe, und ein
    dauerhaft lauernder Filter waere ein Risiko fuer jeden Klick darauf.

    `beim_ablegen` wird nach dem Loslassen mit der neuen Reihenfolge der
    Nutzdaten (was `schluessel_von` je Widget liefert) aufgerufen.
    """
    # DIE DREI ZUSTAENDE EINER KARTE IM ANORDNEN-MODUS (Nutzer, 15.09.2026:
    # "wenn ich mit der Maus ueber einen Bauplan fahre, moechte ich dass er
    # leicht hervorgehoben wird, und wenn ich ihn dann drag and droppe, damit
    # man erkennt: ja okay, ich bewege etwas").
    # Ruhig -> nichts. Darunter -> zarter Rahmen. In der Hand -> kraeftiger
    # Rahmen und Flaeche. Alle drei tragen 1 px Rahmen, damit die Karte beim
    # Wechsel nicht springt.
    # NUR DIE KARTE SELBST, NICHT IHRE KINDER (Nutzer, 15.09.2026: "wirklich
    # nur den Gesamtrahmen vom Bauplan, nicht 'Profit' und so auch nochmal
    # umrahmt"). Ein Stylesheet OHNE Selektor vererbt sich an jedes Label und
    # jeden Knopf darin - genau das sah man. Mit `#Name` gilt es fuer das eine
    # Widget, das diesen Objektnamen traegt.
    OBJEKTNAME = "SortierKarte"
    # KEINE f-Strings: _CSS_HOVER/_CSS_ZIEHT sind format()-Vorlagen,
    # dort waere {theme.RAD_GROSS} ein Feldname und floege als KeyError
    # auf. Die Rundung wird deshalb angesetzt, nicht eingesetzt (emm885).
    _CSS_RUHE = ("#" + OBJEKTNAME + "{border:1px solid transparent; "
                 "border-radius:" + theme.RAD_GROSS + ";}")
    _CSS_HOVER = ("#" + OBJEKTNAME + "{{border:1px solid {a}; "
                  "border-radius:" + theme.RAD_GROSS + ";}}")
    _CSS_ZIEHT = ("#" + OBJEKTNAME + "{{border:1px solid {a}; "
                  "border-radius:" + theme.RAD_GROSS + "; background:{f};}}")

    def __init__(self, layout, scrollbereich, schluessel_von, beim_ablegen,
                 akzent=None, flaeche=None, parent=None):
        super().__init__(parent)
        self._lay = layout
        self._scroll = scrollbereich
        self._key = schluessel_von
        self._fertig = beim_ablegen
        # ALLE FARBEN AUS theme.py (aa170: keine Hex-Werte am Theme vorbei).
        self._akzent = akzent or theme.CYAN
        self._flaeche = flaeche or theme.CYAN_FILL
        self.aktiv = False
        self._widget = None
        self._start = None
        self._zieht = False
        self._unter_maus = None
        self._roll = QTimer(self)
        self._roll.setInterval(40)
        self._roll.timeout.connect(self._rollen)
        self._roll_richtung = 0

    # -- an- und abmelden ---------------------------------------------------
    def ueberwache(self, widget):
        """Dieses Widget und ALLE seine Kinder beobachten.

        Auch die Kinder: sonst liesse sich die Karte nur an ihrem schmalen
        Rand greifen - ueberall sonst faengt ein Label den Klick ab, bevor
        der Rahmen ihn sieht.

        DIE KNOEPFE BLEIBEN TROTZDEM BEDIENBAR (Nutzer, 15.09.2026):
        *"was bringt der Arrange-Modus, wenn er aktiviert ist und ich nichts
        druecken kann?"* - der Modus ist zum Anlassen gedacht. Frueher stand
        hier "Nutzer-Bedingung": das war ein LESEFEHLER meinerseits, seine
        Zeile *"Open, Done, Delete geht nicht"* war eine Meldung, keine
        Anforderung. `_ist_bedienelement` laesst diese Klicks jetzt durch.
        """
        widget.installEventFilter(self)
        widget.setAttribute(Qt.WA_Hover, True)
        # Der Objektname ist der Selektor, mit dem die Hervorhebung NUR
        # dieses Widget trifft (s. OBJEKTNAME oben).
        widget.setObjectName(self.OBJEKTNAME)
        for kind in widget.findChildren(QWidget):
            kind.installEventFilter(self)

    def _zeige(self, widget, zustand):
        """Karte in einen der drei Zustaende versetzen."""
        if widget is None:
            return
        try:
            if zustand == "zieht":
                widget.setStyleSheet(self._CSS_ZIEHT.format(
                    a=self._akzent, f=self._flaeche))
            elif zustand == "hover":
                widget.setStyleSheet(self._CSS_HOVER.format(a=self._akzent))
            else:
                widget.setStyleSheet(self._CSS_RUHE)
        except Exception:
            pass

    def alles_zuruecksetzen(self):
        """Jede Karte in den Ruhezustand - beim Ausschalten des Modus."""
        for i in range(self._lay.count()):
            _w = layout_schutz.widget_an(self._lay, i)
            if _w is not None:
                try:
                    _w.setStyleSheet("")
                except Exception:
                    pass
        self._unter_maus = None

    def _ist_bedienelement(self, obj):
        """Sitzt dieser Klick auf einem Knopf (oder einem anderen
        Bedienelement) INNERHALB der Karte?

        Dann gehoert er dem Knopf, nicht dem Sortierer: gezogen wird an
        Name, Zahlen und freier Flaeche, gedrueckt wird auf "Open", "Done",
        "Delete" und das Schloss. Ohne diese Unterscheidung war der
        Anordnen-Modus ein Modus, in dem man nichts mehr tun kann - und
        genau deshalb nicht dauerhaft nutzbar.

        Gesucht wird nach OBEN bis zur Karte: der Klick kommt oft auf einem
        Kind des Knopfes an (Beschriftung, Symbol), nicht auf dem Knopf
        selbst. Ueber die Karte hinaus wird nicht gesucht - sonst zaehlte
        irgendein Knopf weiter oben im Fenster mit.
        """
        w = obj if isinstance(obj, QWidget) else None
        while w is not None:
            if isinstance(w, (QAbstractButton, QAbstractSpinBox, QComboBox,
                              QLineEdit)):
                return True
            if self._lay.indexOf(w) >= 0:
                return False        # bei der Karte angekommen: kein Knopf
            w = w.parentWidget()
        return False

    def _karte_zu(self, obj):
        """Zu welchem der verwalteten Widgets gehoert dieses Objekt?"""
        w = obj if isinstance(obj, QWidget) else None
        while w is not None:
            if self._lay.indexOf(w) >= 0:
                return w
            w = w.parentWidget()
        return None

    # -- der eigentliche Griff ---------------------------------------------
    def eventFilter(self, obj, ev):
        if not self.aktiv:
            return False
        try:
            typ = ev.type()
            if typ in (QEvent.Enter, QEvent.HoverEnter, QEvent.HoverMove):
                _k = self._karte_zu(obj)
                if _k is not None and _k is not self._unter_maus \
                        and not self._zieht:
                    self._zeige(self._unter_maus, "ruhe")
                    self._unter_maus = _k
                    self._zeige(_k, "hover")
                return False        # Hover NUR anzeigen, nie schlucken
            if typ in (QEvent.Leave, QEvent.HoverLeave):
                if not self._zieht and self._unter_maus is not None \
                        and self._karte_zu(obj) is self._unter_maus:
                    self._zeige(self._unter_maus, "ruhe")
                    self._unter_maus = None
                return False
            if typ == QEvent.MouseButtonPress and ev.button() == Qt.LeftButton:
                # KNOEPFE GEHOEREN DEM KNOPF (Nutzer, 15.09.2026). Nichts
                # merken und nichts schlucken - sonst haengt der Sortierer
                # an einem Klick, den er gar nicht bekommen hat, und die
                # naechste Mausbewegung zoege die Karte hinter dem
                # geoeffneten Plan her.
                if self._ist_bedienelement(obj):
                    self._widget = None
                    self._start = None
                    self._zieht = False
                    return False
                self._widget = self._karte_zu(obj)
                self._start = ev.globalPosition().toPoint()
                self._zieht = False
                # SCHLUCKEN, damit der Klick auf der freien Kartenflaeche
                # nicht zusaetzlich als Auswahl o.ae. durchgeht.
                return self._widget is not None
            if typ == QEvent.MouseMove and self._widget is not None:
                pos = ev.globalPosition().toPoint()
                if not self._zieht:
                    if (pos - self._start).manhattanLength() < \
                            QApplication.startDragDistance():
                        return True
                    self._zieht = True
                    # JETZT SIEHT MAN, DASS ETWAS IN DER HAND IST.
                    self._zeige(self._widget, "zieht")
                self._einsortieren(pos)
                self._rollen_pruefen(pos)
                return True
            if typ == QEvent.MouseButtonRelease and self._widget is not None:
                self._roll.stop()
                self._roll_richtung = 0
                _hat_gezogen = self._zieht
                # Zurueck in den Hover-Zustand: die Maus steht ja noch darauf.
                self._zeige(self._widget, "hover")
                self._unter_maus = self._widget
                self._widget = None
                self._start = None
                self._zieht = False
                if _hat_gezogen and self._fertig is not None:
                    self._fertig(self.reihenfolge())
                return True
        except Exception:
            # Eine Bequemlichkeit darf die Seite nie kosten. Beim kleinsten
            # Zweifel: Griff loslassen und Qt weitermachen lassen.
            self._widget = None
            self._zieht = False
            self._roll.stop()
        return False

    def _einsortieren(self, global_pos):
        """Die gegriffene Karte an die Stelle setzen, ueber der die Maus steht."""
        eltern = self._widget.parentWidget()
        if eltern is None:
            return
        y = eltern.mapFromGlobal(global_pos).y()
        alt = self._lay.indexOf(self._widget)
        neu = alt
        for i in range(self._lay.count()):
            _w = layout_schutz.widget_an(self._lay, i)
            if _w is None or _w is self._widget:
                continue
            _m = _w.y() + _w.height() // 2
            if y < _m:
                neu = min(neu, i)
                break
            neu = max(neu, i)
        if neu != alt:
            self._lay.removeWidget(self._widget)
            self._lay.insertWidget(neu, self._widget)

    def _rollen_pruefen(self, global_pos):
        """Am oberen/unteren Rand mitscrollen, solange gezogen wird.

        Ohne das laesst sich eine Karte nicht ueber den sichtbaren Bereich
        hinaus verschieben - bei zehn Plaenen waere Ziehen nutzlos.
        """
        if self._scroll is None:
            self._roll.stop()
            return
        vp = self._scroll.viewport()
        y = vp.mapFromGlobal(global_pos).y()
        rand = 28
        if y < rand:
            self._roll_richtung = -1
        elif y > vp.height() - rand:
            self._roll_richtung = 1
        else:
            self._roll_richtung = 0
        if self._roll_richtung and not self._roll.isActive():
            self._roll.start()
        elif not self._roll_richtung:
            self._roll.stop()

    def _rollen(self):
        try:
            bar = self._scroll.verticalScrollBar()
            bar.setValue(bar.value() + self._roll_richtung * 14)
        except Exception:
            self._roll.stop()

    def reihenfolge(self):
        """Die Nutzdaten der Karten in der jetzigen Layout-Reihenfolge."""
        raus = []
        for i in range(self._lay.count()):
            _w = layout_schutz.widget_an(self._lay, i)
            if _w is None:
                continue
            _k = self._key(_w)
            if _k is not None:
                raus.append(_k)
        return raus


class RasterSortierer(KartenSortierer):
    """Dasselbe Ziehen, aber in SPALTEN statt in einer Liste (emm775).

    Nutzer 30.10.2026: "Eigentlich könnten wir die karten auch selber
    anordnen wie wir es schon in my blueprints machen. Einfach einen
    button einfügen ''Arrangement'' ... Bis maximal 5 Rows und die
    tiefe darf natürlich quasi unendlich laufen."

    ERBT ALLES, WAS SCHON DA IST (Regel 9): Hover-Hervorhebung, den
    Schutz der Knoepfe auf der Karte (`_ist_bedienelement`), das
    Mitscrollen am Rand, die drei Zustaende. Ueberschrieben wird nur,
    WOHIN eine Karte beim Ziehen wandert - denn hier gibt es nicht
    eine Reihenfolge, sondern Spalten mit je eigener Reihenfolge.

    Gearbeitet wird auf dem `KartenRaster` selbst (es kennt seine
    Spalten), nicht auf einem QVBoxLayout. `beim_ablegen` bekommt
    deshalb eine LISTE VON LISTEN: je Spalte die Schluessel.
    """

    def __init__(self, raster, scrollbereich, schluessel_von, beim_ablegen,
                 akzent=None, flaeche=None, parent=None):
        super().__init__(raster.layout(), scrollbereich, schluessel_von,
                         beim_ablegen, akzent, flaeche, parent)
        self._raster = raster

    def ueberwache(self, widget):
        """Wie in der Basis, ABER OHNE den Objektnamen zu ueberschreiben
        (emm776).

        Nutzer 31.10.2026 mit Bildschirmfoto: "die karten sind weg" -
        sie waren nicht weg, sie hatten ihren RAHMEN verloren. Die
        Basis setzt `setObjectName("SortierKarte")`, damit ihr
        Hervorhebungs-CSS nur die Karte trifft. Die Job-Karten heissen
        aber "Card", und genau an diesem Namen haengt im globalen
        Stylesheet ihr Rahmen samt Flaeche - umbenannt sahen sie nackt
        aus. Hier wird der vorhandene Name GEMERKT und spaeter als
        Selektor benutzt; ein Widget-Stylesheet mit `#Card{...}` gilt
        ohnehin nur fuer dieses eine Widget, Kinder heissen anders.
        """
        widget.installEventFilter(self)
        widget.setAttribute(Qt.WA_Hover, True)
        if not widget.objectName():
            widget.setObjectName(self.OBJEKTNAME)
        for kind in widget.findChildren(QWidget):
            kind.installEventFilter(self)

    def _zeige(self, widget, zustand):
        """Drei Zustaende wie in der Basis, aber auf dem EIGENEN
        Objektnamen der Karte - und im Ruhezustand gar kein eigenes
        Stylesheet, damit wieder das globale `#Card` greift (sonst
        bliebe ein transparenter Rahmen statt des echten)."""
        if widget is None:
            return
        try:
            if zustand == "ruhe":
                widget.setStyleSheet("")
                return
            _n = widget.objectName() or self.OBJEKTNAME
            if zustand == "zieht":
                widget.setStyleSheet(
                    "#" + _n + "{border:1px solid " + self._akzent
                    + "; border-radius:" + theme.RAD_GROSS
                    + "; background:" + self._flaeche + ";}")
            else:
                widget.setStyleSheet(
                    "#" + _n + "{border:1px solid " + self._akzent
                    + "; border-radius:" + theme.RAD_GROSS + ";}")
        except Exception:
            pass

    def _karte_zu(self, obj):
        """Wie in der Basis, aber gegen die Karten des Rasters geprueft -
        `layout().indexOf` taugt hier nicht, weil im Gitter auch leere
        Zellen und Platzhalter liegen koennen."""
        w = obj if isinstance(obj, QWidget) else None
        _karten = set(getattr(self._raster, "_karten", None) or ())
        while w is not None:
            if w in _karten:
                return w
            w = w.parentWidget()
        return None

    def _ist_bedienelement(self, obj):
        w = obj if isinstance(obj, QWidget) else None
        _karten = set(getattr(self._raster, "_karten", None) or ())
        while w is not None:
            if isinstance(w, (QAbstractButton, QAbstractSpinBox, QComboBox,
                              QLineEdit)):
                return True
            if w in _karten:
                return False        # bei der Karte angekommen
            w = w.parentWidget()
        return False

    def alles_zuruecksetzen(self):
        for _w in (getattr(self._raster, "_karten", None) or []):
            try:
                _w.setStyleSheet("")
            except Exception:
                pass
        self._unter_maus = None

    def _einsortieren(self, global_pos):
        """Die gegriffene Karte in die Spalte und an die Stelle setzen,
        ueber der die Maus steht.

        SPALTE nach der X-Mitte der vorhandenen Spalten, PLATZ in der
        Spalte nach der Y-Mitte ihrer Karten - dieselbe Logik wie in der
        Basis, nur zweidimensional. Eine leer gewordene Spalte faellt
        weg; so kann man eine Spalte aufloesen, indem man ihre letzte
        Karte woanders hinzieht."""
        gruppen = [list(g) for g in (getattr(self._raster, "_gruppen", None)
                                     or [])]
        if not gruppen:
            return
        pos = self._raster.mapFromGlobal(global_pos)
        # Aus welcher Spalte kommt die Karte, und wo steht sie dort?
        alt_s = alt_i = None
        for _si, _g in enumerate(gruppen):
            if self._widget in _g:
                alt_s, alt_i = _si, _g.index(self._widget)
                break
        if alt_s is None:
            return
        # ZIEL-SPALTE: die, deren Mitte dem Mauszeiger am naechsten ist.
        # OHNE isVisible()-Filter: die Lage im Layout steht auch fuer
        # ein noch nicht gezeigtes Widget fest, und eine weggescrollte
        # Karte waere sonst "unsichtbar" und ihre Spalte landete bei
        # x=0 - dann zoege jede Karte in die erste Spalte. Gefunden hat
        # das der Zieh-Test b775, nicht das Auge.
        mitten = []
        for _g in gruppen:
            _xs = [k.x() + k.width() / 2 for k in _g]
            mitten.append(sum(_xs) / len(_xs) if _xs else 0.0)
        neu_s = min(range(len(gruppen)), key=lambda i: abs(mitten[i] - pos.x()))
        # ZIEL-PLATZ in dieser Spalte nach der Y-Mitte.
        ziel = gruppen[neu_s]
        neu_i = len(ziel)
        for _i, k in enumerate(ziel):
            if k is self._widget:
                continue
            if pos.y() < k.y() + k.height() / 2:
                neu_i = _i
                break
        if neu_s == alt_s:
            if neu_i > alt_i:
                neu_i -= 1
            if neu_i == alt_i:
                return
        gruppen[alt_s].pop(alt_i)
        gruppen[neu_s].insert(min(neu_i, len(gruppen[neu_s])), self._widget)
        # KEIN eigenes Leerfiltern hier: `ordne_gruppen` wirft leere
        # Spalten ohnehin weg. Ein zweiter Filter waere eine Leiche -
        # er liesse sich nicht einmal mehr pruefen (eine Rotprobe, die
        # ihn entfernte, blieb gruen, weil der andere greift).
        self._raster.ordne_gruppen(gruppen)

    def reihenfolge(self):
        """[[Schluessel, ...], ...] - je Spalte eine Liste."""
        raus = []
        for _g in (getattr(self._raster, "_gruppen", None) or []):
            _sp = []
            for _w in _g:
                _k = self._key(_w)
                if _k is not None:
                    _sp.append(_k)
            if _sp:
                raus.append(_sp)
        return raus


# MAUSRAD GEHOERT DER BILDLAUFLEISTE (Nutzer 26.09.2026, Invention-Reiter:
# "wenn man scrollen will und mit der Maus per Zufall auf einem Decryptor-
# Dropdown ist, scrollt das Dropdown und dann faengt der Plan automatisch an
# zu rechnen und alles laggt. Dropdowns nur ueber Klicken bedienen"). Ein
# QComboBox/QSpinBox/QSlider nimmt das Rad von Haus aus als Wertaenderung -
# in einem langen, scrollbaren Reiter ist das eine Falle: jede Aenderung
# loest die Rechnung aus. Der Filter schluckt das Rad am Bedienelement und
# gibt es der naechsten umgebenden Bildlaufflaeche (QAbstractScrollArea,
# ueber ihren Viewport). NICHT einfach an den Eltern-Widget schicken: ein
# per sendEvent erzeugtes Rad-Ereignis wandert in Qt nicht mehr die
# Eltern-Kette hoch (nur spontane tun das) - gemessen, es kam nie an.
# Bedienen: Klick/Tastatur.
class _RadSperre(QObject):
    def eventFilter(self, obj, ev):
        try:
            if ev.type() == QEvent.Wheel:
                _w = obj.parentWidget() if isinstance(obj, QWidget) else None
                while _w is not None and not isinstance(_w, QAbstractScrollArea):
                    _w = _w.parentWidget()
                if _w is not None:
                    QApplication.sendEvent(_w.viewport(), ev)
                return True
        except Exception:
            pass
        return False


class _FensterComboRadSperre(QObject):
    """ANWENDUNGSWEIT, aber nur in Fenstern mit der Eigenschaft
    "combo_ohne_mausrad" (Nutzer 27.09.2026, Bauplan-Seitenleiste:
    "wenn ich aus Versehen mit der Maus bei Reprocessing stehe und das
    Scrollrad nutze, scrollt das Dropdown und nicht die rechte Sidebar -
    Dropdown bitte nur klickbar machen"; gleich danach: "dasselbe in den
    Invention-Settings, 75 % laesst sich scrollen" - also auch Zahlenfelder
    und Regler). Als App-Filter erfasst er auch Bedienelemente, die erst
    spaeter entstehen (Runplaner-Zeilen, Karten nach einem Neuaufbau) -
    ohne dass jede Stelle daran denken muss. Das Rad geht an die naechste
    Bildlaufflaeche, wie bei `ohne_mausrad`; die offene Liste eines
    Dropdowns (eigenes Popup) rollt weiter normal."""
    def eventFilter(self, obj, ev):
        try:
            if ev.type() == QEvent.Wheel and isinstance(
                    obj, (QComboBox, QAbstractSpinBox, QSlider)):
                _fen = obj.window()
                if _fen is not None and _fen.property("combo_ohne_mausrad"):
                    return _RadSperre().eventFilter(obj, ev) or True
        except Exception:
            pass
        return False


_FENSTER_RAD_SPERRE = []
_RAD_RUHE = [0]


def ohne_rad_sperre(methode):
    """Waehrend dieser Fenster-Methode ruht die Rad-Sperre (emm1780). Sie
    haengt am ganzen Programm: Qt fragt sie bei JEDEM Ereignis jedes Elements,
    beim Aufbau eines Bauplans rund 90'000-mal (GEMESSEN 0,8 von 8,5 s).
    Solange eine Methode rechnet, kann kein Mausrad ankommen."""
    import functools

    @functools.wraps(methode)
    def _huelle(self, *a, **k):
        app = QApplication.instance()
        _RAD_RUHE[0] += 1
        if _RAD_RUHE[0] == 1:
            for f in _FENSTER_RAD_SPERRE:
                app.removeEventFilter(f)
        try:
            return methode(self, *a, **k)
        finally:
            _RAD_RUHE[0] -= 1
            if not _RAD_RUHE[0]:
                for f in _FENSTER_RAD_SPERRE:
                    app.installEventFilter(f)
    return _huelle


def combos_ohne_mausrad(fenster):
    """Alle Dropdowns, Zahlenfelder und Regler in `fenster` (auch spaeter
    entstehende) nur per Klick/Tastatur - das Mausrad scrollt die Seite."""
    from PySide6.QtWidgets import QApplication as _QA
    fenster.setProperty("combo_ohne_mausrad", True)
    _app = _QA.instance()
    if _app is not None and not _FENSTER_RAD_SPERRE:
        _f = _FensterComboRadSperre(_app)
        if not _RAD_RUHE[0]:                 # sonst nach dem Aufbau
            _app.installEventFilter(_f)
        _FENSTER_RAD_SPERRE.append(_f)
    return fenster


def zerstoert(w):
    """True, wenn das C++-Objekt hinter `w` schon weg ist (emm480).

    Qt-Objekte haben zwei Leben: den Python-Zeiger und das C++-Objekt. Nach
    `deleteLater`/Fenster-Schliessen bleibt der Zeiger, das Objekt nicht -
    `hasattr`/`getattr`/`is not None` sehen das NICHT, und der erste
    Methodenaufruf wirft RuntimeError. In einem Slot frisst Qt die Ausnahme
    still; gesehen hat sie nur b162 (Update-Check 02.10. und 09.10.2026,
    Spinner 09.10.2026) - beide Male feuerte ein Timer eines Fensters, das
    es nicht mehr gab. EINE Frage dafuer (Regel 9), statt an jeder Stelle
    ein eigenes try."""
    if w is None:
        return True
    try:
        w.objectName()
        return False
    except RuntimeError:
        return True


# ---------------------------------------------------------------------------
# TIPPEN IM DROPDOWN TROTZ STERN (emm1127). Nutzer 29.11.2026: "In den
# Dropdowns gibts stationen mit einem Stern vornedran ... ausserdem kann ich so
# kein buchstabe auf tastatur eingeben und die station laesst sich finden,
# weil ein stern da am anfang ist und kein buchstabe".
# Der Stern markiert eine SPIELERSTRUKTUR (die fuenf festen Hubs und
# zusaetzliche NPC-Stationen haben keinen). Qt sucht beim Tippen nach dem
# TEXTANFANG - der war dort immer der Stern. Der Text bleibt, wie er ist
# (andere Stellen lesen ihn); gesucht wird am Namen dahinter.
# ---------------------------------------------------------------------------
def tipp_text(text) -> str:
    """Der Name eines Dropdown-Eintrags, wie man ihn tippt: ohne fuehrende
    Markierungen (Stern, Symbol, Leerzeichen), klein. Rein."""
    s = str(text or "")
    i = 0
    while i < len(s) and not s[i].isalnum():
        i += 1
    return s[i:].lower()


def tipp_treffer(texte, puffer, start=-1):
    """Index des naechsten Eintrags, dessen Name mit `puffer` beginnt - oder
    None. EIN Buchstabe geht vom Eintrag NACH `start` reihum weiter (derselbe
    Buchstabe noch einmal = der naechste Treffer); mehrere Buchstaben suchen
    ab `start` selbst. Rein."""
    p = str(puffer or "").lower()
    n = len(texte or ())
    if not p or not n:
        return None
    ab = (int(start) + 1) if len(p) == 1 else max(0, int(start))
    for k in range(n):
        i = (ab + k) % n
        if tipp_text(texte[i]).startswith(p):
            return i
    return None


class _TippSuche(QObject):
    """Ereignisfilter fuer `tippen_ohne_stern`."""
    PAUSE_S = 1.0

    def __init__(self, cb):
        super().__init__(cb)
        self._cb = cb
        self._puffer = ""
        self._zeit = 0.0

    def eventFilter(self, obj, ev):
        if ev.type() != QEvent.KeyPress:
            return False
        try:
            tx = ev.text()
            if (not tx or len(tx) != 1 or not tx.isprintable() or tx == " "
                    or ev.modifiers() & (Qt.ControlModifier | Qt.AltModifier
                                         | Qt.MetaModifier)):
                return False
            import time as _t
            jetzt = _t.monotonic()
            if jetzt - self._zeit > self.PAUSE_S:
                self._puffer = ""
            self._zeit = jetzt
            cb = self._cb
            texte = [cb.itemText(i) for i in range(cb.count())]
            offen = cb.view().isVisible()
            start = (cb.view().currentIndex().row() if offen
                     else cb.currentIndex())
            # Derselbe Buchstabe noch einmal = weiterblaettern.
            if self._puffer == tx.lower():
                puffer = self._puffer
            else:
                puffer = self._puffer + tx.lower()
            i = tipp_treffer(texte, puffer, start)
            if i is None and len(puffer) > 1:
                puffer = tx.lower()
                i = tipp_treffer(texte, puffer, start)
            self._puffer = puffer
            if i is not None:
                if offen:
                    cb.view().setCurrentIndex(cb.model().index(i, 0))
                else:
                    cb.setCurrentIndex(i)
            return True
        except RuntimeError:
            return False


def combo_index_von(cb, wert):
    """Index des Eintrags, dessen Daten `wert` sind - oder -1.

    WARUM NICHT `findData` (emm1212, Nutzer 03.12.2026: "multi hub wurde
    schon wieder nicht gespeichert"): die Hub-Dropdowns tragen fuer eine
    Spielerstruktur das Tupel ("struct", id). `QComboBox.findData` findet
    ein Tupel NIE (gemessen: -1, auch fuer dasselbe Tupel), nur einfache
    Werte wie "jita". Dazu kommt die gespeicherte Form: aus dem Tupel wird
    in der settings.json eine LISTE. Beim Oeffnen eines Plans fiel deshalb
    jede Struktur auf den ersten Eintrag zurueck, und die Zeile danach
    (`... = cb.currentData()`) ueberschrieb die geladene Wahl. Hier wird
    selbst verglichen, Liste und Tupel gelten als dasselbe."""
    def _norm(d):
        return tuple(d) if isinstance(d, (list, tuple)) else d
    _w = _norm(wert)
    for _i in range(cb.count()):
        if _norm(cb.itemData(_i)) == _w:
            return _i
    return -1


def tippen_ohne_stern(cb):
    """Ein Dropdown, dessen Eintraege mit einer Markierung beginnen koennen,
    per Tastatur durchsuchbar machen (s. oben). -> cb"""
    f = _TippSuche(cb)
    cb.installEventFilter(f)
    cb.view().installEventFilter(f)
    cb._tipp_suche = f
    return cb


def ohne_mausrad(w):
    """Bedienelement nur per Klick/Tastatur: das Mausrad scrollt die Seite."""
    w.installEventFilter(_RadSperre(w))
    # WheelFocus (Vorgabe bei Combo/Spin) wuerde beim Rad zusaetzlich den
    # Fokus holen; StrongFocus reicht fuer Klick und Tab.
    w.setFocusPolicy(Qt.StrongFocus)
    return w


# ---- RECHTSKLICK "COPY" IN JEDER TABELLE (Nutzer 29.09.2026) --------------
# "per Rechtsklick dann 'Copy' klicken, dann kopiert es Item Name oder Zahlen
# die da stehen je nach Column, und zwar ueberall im ganzen Tool ... An
# gewissen Orten gibt es schon Rechtsklick-Informationen, dann fuegen wir
# 'Copy' einfach auch dazu." Und ausdruecklich: NICHT per Linksklick.
#
# EIN MECHANISMUS fuer alle Tabellen: `kopier_menue(view, handler)` haengt
# statt des alten Menue-Handlers einen Verteiler an. Er merkt sich Tabelle +
# Klickpunkt, ruft den alten Handler, und jedes Menue, das dieser ueber
# `kontext_menue()` baut, bekommt "Copy" als ersten Eintrag. Baut der
# Handler GAR KEIN Menue (leere Zeile, keine Type-ID ...), zeigt der
# Verteiler selbst eines mit nur "Copy" - sonst gaebe es genau dort, wo der
# alte Handler frueh aussteigt, kein Kopieren.
KOPIER_ZIELE = []           # Stapel [view, pos, verbraucht]


def kopier_wert(text):
    """Was "Copy" in die Zwischenablage legt.

    Namen und Texte wie angezeigt. Eine reine ZAHL ohne Tausender-
    Trennzeichen und ohne " ISK" - so nimmt sie das Preisfeld im Spiel an
    ("1'234'567 ISK" -> "1234567"). Prozent, m³ usw. bleiben Text, weil
    dort die Einheit zur Zahl gehoert.
    """
    s = str(text or "").strip()
    if not s:
        return ""
    roh = s[:-4].strip() if s.endswith(" ISK") else s
    zahl = (roh.replace("'", "").replace("’", "").replace(" ", "")
            .replace(" ", "").replace(" ", ""))
    try:
        float(zahl)
    except ValueError:
        return s
    return zahl if zahl not in ("nan", "inf", "-inf") else s


def zellen_text(view, pos):
    """Angezeigter Text der Zelle unter `pos` (Viewport-Koordinaten) oder
    None. Zelle ohne Text, aber mit Zell-Widget: der Text seiner Labels
    (ein Knopf ist eine Handlung, keine Angabe - der zaehlt nicht)."""
    try:
        idx = view.indexAt(pos)
    except RuntimeError:
        return None
    if not idx.isValid():
        return None
    txt = str(idx.data(Qt.DisplayRole) or "").strip()
    if txt:
        return txt
    try:
        w = view.indexWidget(idx)
    except RuntimeError:
        w = None
    if w is None:
        return None
    _eigen = w.property("kopier_text")
    if _eigen:
        return str(_eigen)
    from PySide6.QtGui import QTextDocument
    from PySide6.QtWidgets import QLabel
    teile = []
    for lb in ([w] if isinstance(w, QLabel) else []) + w.findChildren(QLabel):
        _t = lb.text() or ""
        if "<" in _t:
            _d = QTextDocument(); _d.setHtml(_t); _t = _d.toPlainText()
        _t = _t.strip()
        if _t:
            teile.append(_t)
    return " ".join(teile) or None


def _kopieren_ausfuehren(view, text):
    wert = kopier_wert(text)
    QApplication.clipboard().setText(wert)
    try:
        fen = view.window()
        _pop = getattr(fen, "_flash_tip", None)
        if callable(_pop):
            _pop(t("copied: {name}").format(name=wert))
    except RuntimeError:
        pass


def kopier_aktion(menu, view, pos):
    """"Copy" als ERSTEN Eintrag in `menu`, danach ein Trennstrich. Ohne
    Text in der Zelle steht der Eintrag ausgegraut da (nicht weg - sonst
    wirkt das Menue an manchen Stellen anders als an anderen)."""
    text = zellen_text(view, pos)
    erste = menu.actions()[0] if menu.actions() else None
    from PySide6.QtGui import QAction
    a = QAction(icons.icon("copy"), t("Copy"), menu)
    a.setEnabled(bool(text))
    if text:
        a.setToolTip(kopier_wert(text))
        a.triggered.connect(lambda *_a, v=view, x=text: _kopieren_ausfuehren(v, x))
    menu.insertAction(erste, a)
    if erste is not None:
        menu.insertSeparator(erste)
    a.setProperty("ist_kopieren", True)
    return a


def kontext_menue(parent=None):
    """Statt `QMenu(parent)` in jedem Rechtsklick-Handler einer Tabelle:
    dasselbe Menue, das beim Oeffnen "Copy" oben einfuegt.

    KEIN QMenu-UNTERKLASSE MIT exec(): `super().exec()` aus einer
    Python-Unterklasse stuerzt PySide6 ab (Segfault, nachgestellt
    29.09.2026). Deshalb ein normales QMenu, und "Copy" kommt ueber
    `aboutToShow` hinein - dann stehen die Eintraege des Handlers schon."""
    from PySide6.QtWidgets import QMenu
    m = QMenu(parent)
    if KOPIER_ZIELE and not KOPIER_ZIELE[-1][2]:
        _z = KOPIER_ZIELE[-1]
        _z[2] = True
        _getan = []

        def _vor_dem_zeigen(menu=m, v=_z[0], pos=_z[1]):
            if not _getan:
                _getan.append(True)
                kopier_aktion(menu, v, pos)
        m.aboutToShow.connect(_vor_dem_zeigen)
    return m


def kopier_menue(view, handler=None):
    """Rechtsklick auf `view` bekommt "Copy". `handler(pos)` ist der
    bisherige Menue-Handler (oder None: dann NUR "Copy")."""
    view.setContextMenuPolicy(Qt.CustomContextMenu)

    def _verteiler(pos, v=view, h=handler):
        ziel = [v, pos, False]
        KOPIER_ZIELE.append(ziel)
        try:
            if h is not None:
                h(pos)
        finally:
            KOPIER_ZIELE.pop()
        if not ziel[2]:
            # der alte Handler hat kein Menue gebaut -> eines mit nur "Copy"
            m = kontext_menue(v)
            kopier_aktion(m, v, pos)
            m.exec(v.viewport().mapToGlobal(pos))
    view.customContextMenuRequested.connect(_verteiler)
    view.setProperty("kopier_menue", True)
    return view


def isk(n, suffix=True):
    if n is None:
        return "—"
    s = f"{round(n):,}".replace(",", "'")
    return s + " ISK" if suffix else s



class NumericItem(QTableWidgetItem):
    """Table cell that sorts by a numeric value but displays formatted text."""
    def __init__(self, text, value):
        super().__init__(text)
        self._value = value if value is not None else float("-inf")

    def __lt__(self, other):
        other_val = getattr(other, "_value", None)
        if other_val is not None:
            return self._value < other_val
        # Zellentyp-Mismatch (z.B. eine normale QTableWidgetItem in derselben
        # Spalte) - NIE super().__lt__() aufrufen: das kann in PySide6 bei
        # gemischten Zelltypen in einer sortierten Spalte unbegrenzt rekursiv
        # zurück in genau dieses __lt__ springen -> Stack overflow/Absturz.
        # Text-Vergleich ist immer sicher (keine Rekursion möglich).
        return self.text() < other.text()


class WertKnoten(QTreeWidgetItem):
    """Zeile eines Baums, die nach WERTEN sortiert statt nach dem Text der
    Zelle (emm1794). GEMESSEN am Reiter "Materials": "Required" absteigend
    ergab 60, 312, 104, und "Status" sortierte gar nicht - der Umbau von der
    Tabelle auf den Baum hatte nur die Texte der `NumericItem` uebernommen.
    `werte` = {Spalte: Zahl}; Spalten ohne Wert vergleichen den Text."""
    def __init__(self, eltern, werte=None):
        super().__init__(eltern)
        self._werte = dict(werte or {})

    def __lt__(self, other):
        # NIE super().__lt__() - siehe NumericItem.
        baum = self.treeWidget()
        sp = baum.sortColumn() if baum is not None else 0
        a = self._werte.get(sp)
        b = (getattr(other, "_werte", None) or {}).get(sp)
        if a is not None and b is not None:
            return a < b
        return self.text(sp).lower() < other.text(sp).lower()


class IskMillionSpin(QDoubleSpinBox):
    """Value is held in MILLIONS of ISK, but displayed human-readably:
    850 → '850M', 1000 → '1B', 1150 → '1,15B'. Accepts typing with M/B too."""
    def textFromValue(self, v):
        if v >= 1000:
            s = f"{v / 1000:.2f}".rstrip("0").rstrip(".").replace(".", ",")
            return f"{s}B"
        return f"{v:.0f}M"

    def valueFromText(self, text):
        t = text.strip().upper().replace(" ", "").replace(",", ".")
        try:
            if t.endswith("B"):
                return float(t[:-1]) * 1000.0
            if t.endswith("M"):
                return float(t[:-1])
            return float(t)
        except ValueError:
            return self.value()

    def validate(self, text, pos):
        from PySide6.QtGui import QValidator
        return (QValidator.Acceptable, text, pos)


class IskKompaktEdit(QLineEdit):
    """ISK-Eingabefeld fuer ein Zielbudget (emm613): man tippt die Zahl VOLL
    AUSGESCHRIEBEN ein (z.B. "5000000000"), beim Verlassen des Feldes
    wechselt die Anzeige auf die Kurzform ("5B"; 20000000 -> "20m") - Nutzer
    woertlich: "eine Eingabe moeglichkeit fuer wieviel ISK ich etwa
    einkaufen moechte, dass ich da zbsp 5B eingeben kann ausgeschrieben in
    Zahlen also 5000000000 ISK und dann wechselt die Anzeige auf '5B' zur
    besseren Uebersicht. bei 20000000 sollte es zu 20m werden".
    Anders als `IskMillionSpin`: hier wird die VOLLE ISK-Zahl getippt, nicht
    eine in Millionen gedachte Kurzzahl. Kuerzel (k/m/b, Gross-/Kleinschreibung
    egal) werden beim Tippen ebenfalls akzeptiert, damit "5b" genauso
    funktioniert wie "5000000000". Beim Reinklicken (Fokus) erscheint wieder
    die volle Zahl, sonst muesste man die Kurzform erst loeschen, um z.B. aus
    "5B" ein "5,5B" zu machen."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._wert = 0.0
        self.editingFinished.connect(self._kompakt_anzeigen)

    def value(self):
        return self._wert

    def value_aktuell(self):
        """Wie `value()`, liest aber zuerst den GERADE im Feld stehenden
        Text neu ein (emm615, Nutzer: "habe 20B als max isk angegeben und
        wenn ich suggested quantity druecke aendert sich nichts"). URSACHE:
        das Feld steckt als `QWidgetAction` im Tools-Menue; ein Klick direkt
        vom Textfeld auf eine ANDERE Menue-Aktion (hier "Suggested
        quantity") loest `editingFinished` nicht zuverlaessig VOR dem
        Klick-Handler der anderen Aktion aus - `value()` las dadurch noch
        `self._wert = 0.0` (nie uebernommen), die Budget-Deckelung blieb
        also unbemerkt aus, selbst mit eingetipptem Betrag. Aufrufer, die
        den Wert fuer eine AKTION brauchen (statt nur anzuzeigen), rufen ab
        jetzt diese Methode statt `value()` - sie verhaelt sich wie ein
        erzwungenes `editingFinished` direkt vor dem Lesen."""
        self._kompakt_anzeigen()
        return self._wert

    def setValue(self, n):
        self._wert = max(0.0, float(n or 0))
        self._kompakt_anzeigen()

    def _kompakt_anzeigen(self):
        self._wert = self._parse(self.text())
        self.setText(self._text_aus(self._wert) if self._wert > 0 else "")

    def focusInEvent(self, ev):
        if self._wert > 0:
            self.setText(f"{self._wert:.0f}")
        super().focusInEvent(ev)

    @staticmethod
    def _parse(text):
        s = (text or "").strip().replace("'", "").replace(" ", "")
        if not s:
            return 0.0
        suf = s[-1].lower()
        mult = 1.0
        if suf in ("k", "m", "b"):
            mult = {"k": 1e3, "m": 1e6, "b": 1e9}[suf]
            s = s[:-1]
        s = s.replace(",", ".")
        try:
            return max(0.0, float(s) * mult)
        except ValueError:
            return 0.0

    @staticmethod
    def _text_aus(v):
        return isk_kurz(v)


class MenueZeile(QWidget):
    """Eine Zeile mit mehreren Bedienelementen in einem Menue (emm1666). Ein
    Klick DANEBEN (Text, Luecke) wuerde sonst bis zum Menue durchgereicht
    und es schliessen."""
    def mousePressEvent(self, e):
        e.accept()

    def mouseReleaseEvent(self, e):
        e.accept()


def isk_kurz(v):
    """1234567 -> '1.23m', 7641716080 -> '7.64B' - die EVE-uebliche
    Kurzschreibweise. EINE Stelle (emm860, Nutzer: "Kompakte
    ISK-Notation ... 44.3m statt 44,330,701"); vorher lebte die Logik
    nur als _text_aus der ISK-Spinner, jetzt nutzen auch die
    Market-Stocks-Anzeigen sie. Exakte Zahlen gehoeren in den Tooltip,
    nicht in die Zelle."""
    av = abs(v)
    # BILLIONEN AUCH KURZ (emm895). Vorher hoerte die Skala bei B auf,
    # und die Marktstatistik zeigte "28432.89B" - genauso unlesbar wie
    # die 14-stellige Zahl davor (Nutzer 10.11.2026: "weniger zahlen").
    # Ueber eine Region summieren sich 90 Tage Handel muehelos in die
    # Billionen; T ist in EVE die uebliche naechste Stufe.
    if av >= 1e12:
        s = f"{v / 1e12:.2f}".rstrip("0").rstrip(".")
        return f"{s}T"
    if av >= 1e9:
        s = f"{v / 1e9:.2f}".rstrip("0").rstrip(".")
        return f"{s}B"
    if av >= 1e6:
        s = f"{v / 1e6:.2f}".rstrip("0").rstrip(".")
        return f"{s}m"
    if av >= 1e3:
        s = f"{v / 1e3:.2f}".rstrip("0").rstrip(".")
        return f"{s}k"
    return f"{v:.0f}"


class IskGroupedSpin(QSpinBox):
    """Plain-ISK integer spin box with apostrophe thousand separators
    (50000 -> '50'000'), so it stays readable without switching to M/B."""
    def textFromValue(self, v):
        return f"{v:,}".replace(",", "'")

    def _plain(self, text):
        """Angezeigten Text -> reine Ziffernfolge. Muss Prefix UND Suffix
        abraeumen: im Eingabefeld steht immer die volle Anzeige (z.B.
        "445 ISK/m3"), nicht nur die Zahl."""
        t = text or ""
        _p, _s = self.prefix(), self.suffix()
        if _p and t.startswith(_p):
            t = t[len(_p):]
        if _s and t.endswith(_s):
            t = t[:-len(_s)]
        return t.strip().replace("'", "").replace("\u2019", "").replace(" ", "")

    def validate(self, text, pos):
        """MUSSTE ueberschrieben werden (Nutzer: "kann bei Frachtdienst nicht
        mehr als 10 ISK eingeben, springt nach Enter zurueck"). Die Klasse
        SCHREIBT Werte mit Tausender-Apostroph (textFromValue), der geerbte
        Pruefer von QSpinBox kennt dieses Trennzeichen aber nicht und wies
        genau das Format als ungueltig zurueck, das die Box selbst anzeigt -
        eine Zahl ab 1'000 liess sich dadurch gar nicht mehr bearbeiten.
        Zusammen mit dem Suffix im Feld landete jede Eingabe im
        Rueckfall "alten Wert behalten"."""
        from PySide6.QtGui import QValidator
        raw = self._plain(text)
        if raw in ("", "+", "-"):
            return (QValidator.Intermediate, text, pos)   # noch am Tippen
        if not raw.lstrip("+-").isdigit():
            return (QValidator.Invalid, text, pos)
        return ((QValidator.Acceptable
                 if self.minimum() <= int(raw) <= self.maximum()
                 else QValidator.Intermediate), text, pos)

    def valueFromText(self, text):
        try:
            return int(round(float(self._plain(text))))
        except ValueError:
            return self.value()


class ZahlVorneSpin(IskGroupedSpin):
    """ISK-Feld, das die Zahl VORNE nimmt und den Rest ignoriert.

    Nutzer 29.09.2026 tippte "335isk/m3" ins Fracht-Feld. Die geerbte
    Pruefung weist jeden Buchstaben einzeln ab - die "3" aus "m3" aber
    nicht: heraus kam 3'353 statt 335 (nachgestellt). Hier zaehlt nur die
    fuehrende Ziffernfolge; was danach kommt ("isk/m3", " ISK"), faellt weg.
    """
    def _vorne(self, text):
        import re
        m = re.match(r"\s*\+?(\d+)", self._plain(text))
        return int(m.group(1)) if m else None

    def validate(self, text, pos):
        from PySide6.QtGui import QValidator
        raw = self._plain(text)
        if raw in ("", "+"):
            return (QValidator.Intermediate, text, pos)
        z = self._vorne(text)
        if z is None:
            return (QValidator.Invalid, text, pos)
        return ((QValidator.Acceptable if self.minimum() <= z <= self.maximum()
                 else QValidator.Intermediate), text, pos)

    def valueFromText(self, text):
        z = self._vorne(text)
        return z if z is not None else self.value()


def vorne_halten_entscheid(sichtbar, minimiert, cursor_im_haupt):
    """Soll das Bauplan-Fenster nach einer Aktivierung des HAUPTfensters
    wieder nach vorn? (emm416, Nutzer: "waehrend er laedt rutscht er
    einfach nach hinten, und ich muss ihn ueber die Taskleiste
    hervorholen".) Rein und testbar.

    JA nur, wenn das Fenster sichtbar und NICHT minimiert ist und der
    Mauszeiger NICHT ueber dem Hauptfenster steht - steht er darueber,
    hat der Nutzer selbst geklickt, und sein Klick gewinnt IMMER."""
    return bool(sichtbar) and not bool(minimiert) and not bool(cursor_im_haupt)


class FensterVorneHalter(QObject):
    """Haelt ein parentloses Werkzeug-Fenster (Bauplan) waehrend seiner
    LADEPHASE vor dem Hauptfenster (emm416). Ursache der Meldung war hier
    nicht nachstellbar (offscreen ohne Fenster-Manager, Regel 5) - deshalb
    kein Blindschuss auf einen einzelnen Ausloeser, sondern ein Waechter:
    aktiviert IRGENDETWAS das Hauptfenster, waehrend der Bauplan laedt,
    kommt der Bauplan wieder nach vorn. Zeitlich begrenzt (Vorgabe 20 s),
    damit ein bewusster Wechsel zum Hauptfenster danach nie bekaempft
    wird; ein Klick AUFS Hauptfenster gewinnt auch innerhalb der Frist
    (Cursor-Pruefung in vorne_halten_entscheid)."""

    def __init__(self, dlg, haupt, dauer_ms=20000):
        super().__init__(haupt)
        self._dlg = dlg
        self._haupt = haupt
        haupt.installEventFilter(self)
        QTimer.singleShot(max(1000, int(dauer_ms)), self.abschalten)
        try:
            dlg.finished.connect(lambda *_a: self.abschalten())
        except Exception:
            pass

    def abschalten(self):
        try:
            self._haupt.removeEventFilter(self)
        except Exception:
            pass
        self._dlg = None

    def eventFilter(self, obj, ev):
        if (self._dlg is not None and obj is self._haupt
                and ev.type() == QEvent.WindowActivate):
            d = self._dlg
            try:
                from PySide6.QtGui import QCursor
                # "Cursor ueberm Hauptfenster" heisst: ueber dem Haupt-
                # fenster UND NICHT ueber dem Bauplan (emm419, Nutzer:
                # "verschwindet immernoch"). Der Bauplan liegt beim
                # Oeffnen MITTEN AUF dem Hauptfenster - rein geometrisch
                # war der Cursor damit fast immer "im Haupt", die erste
                # Fassung hielt das fuer einen Nutzer-Klick und hob nie.
                _pos = QCursor.pos()
                _im_haupt = (self._haupt.frameGeometry().contains(_pos)
                             and not d.frameGeometry().contains(_pos))
                if vorne_halten_entscheid(
                        d.isVisible(),
                        bool(d.windowState() & Qt.WindowMinimized),
                        _im_haupt):
                    QTimer.singleShot(0, lambda: d.raise_()
                                      or d.activateWindow())
            except Exception:
                pass          # Nach-vorn-Halten ist Komfort, nie kritisch
        return False


class MinimizableDialog(QDialog):
    """Plain QDialog zeigt standardmäßig NUR einen Schließen-Button in der
    Titelleiste, kein Minimieren - man kann so ein offenes Bauplan-/Optimierer-/
    Kalender-Fenster nicht kurz wegklicken, ohne es zu schließen. Diese
    Basisklasse erzwingt den Minimieren-Button für ALLE Werkzeug-Dialoge im
    Tool, damit man z.B. kurz ins Spiel wechseln kann, ohne den Bauplan-Dialog
    zu verlieren."""
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        # WICHTIG: KEIN Qt.CustomizeWindowHint (siehe vorheriger Versuch - das
        # hat auf manchen Windows-Systemen zu einem KOMPLETT rahmenlosen
        # Fenster geführt). Aber auch nur Qt.WindowMinimizeButtonHint auf die
        # bestehenden Flags draufzupacken reichte NICHT: der Fenstertyp bleibt
        # dabei Qt.Dialog, und Qt.Dialog-Fenster unterstützen unter Windows
        # das Minimieren strukturell oft gar nicht zuverlässig, egal welche
        # Zusatz-Hints gesetzt sind. Deshalb jetzt der Fenstertyp selbst
        # explizit auf Qt.Window umgestellt (normales Top-Level-Fenster,
        # kein Dialog-Typ mehr) - dafür sind Minimieren/Maximieren/Verschieben
        # von Haus aus vorgesehen.
        flags = self.windowFlags()
        flags &= ~Qt.WindowType_Mask
        flags |= Qt.Window
        flags |= Qt.WindowMinimizeButtonHint | Qt.WindowCloseButtonHint
        self.setWindowFlags(flags)

    # ENTER DRUECKT KEINEN KNOPF (emm312, Nutzer 01.10.2026: "nur bei einem
    # Endprodukt die Anzahl geaendert und Enter gedrueckt" -> Reset-Frage).
    # Ein Zahlenfeld reicht Enter an das Fenster weiter, und ein QDialog
    # drueckt dann seinen ersten Knopf - im Bauplan ist das "Reset". Wer das
    # will, setzt `enter_ohne_knopf = True` (der Bauplan tut es); das Feld
    # selbst hat den Wert dann schon uebernommen.
    enter_ohne_knopf = False
    def keyPressEvent(self, event):
        if (self.enter_ohne_knopf
                and event.key() in (Qt.Key_Return, Qt.Key_Enter)):
            event.accept()
            return
        super().keyPressEvent(event)


def tipp_html(text, width=460):
    """Einen Tooltip-Text als Rich-Text mit fester Maximalbreite (emm1062,
    Nutzer 27.11.2026: "alle Tooltipps sollen eine maximale laenge der
    Textbox haben, lieber mehr zeilen wenn der Text lang ist als nur eine
    Zeile und viel zu lange"). Dasselbe Format wie
    `MainWindow._wrap_tooltips`; schon formatierter Text (beginnt mit "<")
    bleibt, leerer Text bleibt leer. Rein -> str."""
    import html as _html
    from . import theme as _theme
    txt = str(text or "")
    if not txt.strip() or txt.lstrip().startswith("<"):
        return txt
    body = _html.escape(txt).replace("\n", "<br>")
    # de_scan3: aus  (CSS im Rich-Text-Tooltip, kein Anzeigetext)
    return (f"<div style='max-width:{int(width)}px; white-space:normal; "
            f"font-size:13px; font-weight:400; color:{_theme.TEXT};'>"
            f"{body}</div>")
    # de_scan3: an


class _ListenTipp(QObject):
    """Tooltips der EINTRAEGE eines Dropdowns (emm1062). Qt zeigt sie als
    EINE Zeile am Mauszeiger - quer ueber das Fenster und mitten auf der
    aufgeklappten Liste (Nutzer, Screenshot: "tooltipps ueber
    Autodecryptors verdecken den button/Dropdown"). `_wrap_tooltips`
    erreicht sie nicht: es sind Eintrags-Daten (ToolTipRole), keine
    Widget-Tooltips. Dieser Filter sitzt am Viewport der Liste, bricht den
    Text um (`tipp_html`) und zeigt ihn UNTER der aufgeklappten Liste."""

    def __init__(self, combo, width=460):
        super().__init__(combo)
        self._combo = combo
        self._width = int(width)

    def tipp_fuer(self, index):
        """Umgebrochener Tooltip des Eintrags (leer = keiner)."""
        try:
            return tipp_html(index.data(Qt.ToolTipRole) if index.isValid()
                             else "", self._width)
        except RuntimeError:
            return ""

    def ort(self):
        """Wo der Tooltip erscheint: linke untere Ecke der aufgeklappten
        Liste (Bildschirm-Koordinaten) - er verdeckt keinen Eintrag."""
        fenster = self._combo.view().window()
        return fenster.mapToGlobal(fenster.rect().bottomLeft())

    def eventFilter(self, obj, event):
        try:
            if event.type() == QEvent.ToolTip:
                from PySide6.QtWidgets import QToolTip
                view = self._combo.view()
                txt = self.tipp_fuer(view.indexAt(event.pos()))
                if txt:
                    QToolTip.showText(self.ort(), txt, view)
                else:
                    QToolTip.hideText()
                return True
        except RuntimeError:
            pass
        return False


def listen_tipps(combo, width=460):
    """Die Eintrags-Tooltips EINES Dropdowns umbrechen und unter die Liste
    setzen (emm1062). Mehrfach-Aufruf ist harmlos (ein Filter je Dropdown).
    -> der Filter."""
    alt = getattr(combo, "_listen_tipp1062", None)
    if alt is not None:
        return alt
    f = _ListenTipp(combo, width)
    combo.view().viewport().installEventFilter(f)
    combo._listen_tipp1062 = f
    return f


class ZweiTabellen(QObject):
    """ZWEI KARTEN NEBENEINANDER, EINE LISTE (emm1070, Nutzer 27.11.2026:
    "mach das skills fenster so dass man die charaktere scrollen kann ohne
    das die Skills verschwinden, also skills und charaktere in 2 karten
    legen"). Links die festen Spalten (so breit wie ihr Inhalt), rechts der
    Rest mit eigenem Querbalken. Beide rollen SENKRECHT gemeinsam, die
    Auswahl einer Zeile gilt in beiden, und sortiert wird die GEMEINSAME
    Zeilenliste - ein Klick auf einen Spaltenkopf egal welcher Karte ordnet
    beide (zwei getrennt sortierte Tabellen liefen sofort auseinander).

    `zeilen` = [(zellen_links, zellen_rechts)], Zelle = dict mit
    "t" Text, "v" Sortierwert (Zahl; fehlt er, sortiert der Text),
    "farbe", "fett", "mitte", "rolle" (-> Qt.UserRole)."""

    def __init__(self, kopf_links, kopf_rechts, zeilen, sortierbar=False,
                 parent=None):
        super().__init__(parent)
        from PySide6.QtWidgets import QHBoxLayout, QWidget
        self.zeilen = list(zeilen)
        self.sortierbar = bool(sortierbar)
        self.sortiert = None                 # (seite, spalte, absteigend)
        self._sync = False
        self.links = self._tabelle(kopf_links, 0)
        self.rechts = self._tabelle(kopf_rechts, 1)
        self.links.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        _vl, _vr = self.links.verticalScrollBar(), self.rechts.verticalScrollBar()
        _vr.valueChanged.connect(lambda v: self._rollen(_vl, v))
        _vl.valueChanged.connect(lambda v: self._rollen(_vr, v))
        self.links.itemSelectionChanged.connect(lambda: self._wahl(0))
        self.rechts.itemSelectionChanged.connect(lambda: self._wahl(1))
        self.widget = QWidget(parent)
        lay = QHBoxLayout(self.widget)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        lay.addWidget(self.links)
        lay.addWidget(self.rechts, 1)
        self.fuellen()

    def _tabelle(self, kopf, seite):
        from PySide6.QtWidgets import (QAbstractItemView, QHeaderView,
                                       QTableWidget)
        tb = QTableWidget(0, len(kopf))
        tb.setHorizontalHeaderLabels(list(kopf))
        tb.verticalHeader().setVisible(False)
        tb.setEditTriggers(QAbstractItemView.NoEditTriggers)
        tb.setSelectionBehavior(QAbstractItemView.SelectRows)
        tb.setSelectionMode(QAbstractItemView.SingleSelection)
        tb.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        tb.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        # BEIDE mit Querbalken-Platz: nur dann sind die zwei Sichtfenster
        # gleich hoch und das gemeinsame Rollen stimmt bis zur letzten Zeile.
        tb.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOn)
        hh = tb.horizontalHeader()
        for c in range(len(kopf)):
            hh.setSectionResizeMode(c, QHeaderView.ResizeToContents)
        if self.sortierbar:
            hh.setSectionsClickable(True)
            hh.sectionClicked.connect(lambda c, _s=seite: self.sortieren(_s, c))
        kopier_menue(tb)
        return tb

    def _rollen(self, balken, wert):
        if balken.value() != wert:
            balken.setValue(wert)

    def _wahl(self, seite):
        if self._sync:
            return
        quelle, ziel = ((self.links, self.rechts) if seite == 0
                        else (self.rechts, self.links))
        self._sync = True
        try:
            r = quelle.currentRow()
            if r >= 0 and quelle.selectedItems():
                ziel.selectRow(r)
            else:
                ziel.clearSelection()
        finally:
            self._sync = False

    @staticmethod
    def _zelle(z):
        from PySide6.QtGui import QColor
        it = QTableWidgetItem(str(z.get("t", "")))
        if z.get("mitte"):
            it.setTextAlignment(Qt.AlignCenter)
        if z.get("farbe"):
            it.setForeground(QColor(z["farbe"]))
        if z.get("fett"):
            f = it.font()
            f.setBold(True)
            it.setFont(f)
        if z.get("rolle") is not None:
            it.setData(Qt.UserRole, z["rolle"])
        return it

    def fuellen(self):
        """Beide Karten aus `zeilen` neu fuellen (nach dem Sortieren)."""
        for seite, tb in ((0, self.links), (1, self.rechts)):
            tb.setRowCount(len(self.zeilen))
            for r, z in enumerate(self.zeilen):
                for c, zelle in enumerate(z[seite]):
                    if c < tb.columnCount():
                        tb.setItem(r, c, self._zelle(zelle))
        self.links.resizeColumnsToContents()
        self.rechts.resizeColumnsToContents()
        for r in range(len(self.zeilen)):
            h = max(self.links.rowHeight(r), self.rechts.rowHeight(r))
            self.links.setRowHeight(r, h)
            self.rechts.setRowHeight(r, h)
        # Die linke Karte ist so breit wie ihre Spalten - nie breiter, nie
        # mit eigenem Querbalken.
        self.links.setFixedWidth(
            sum(self.links.columnWidth(c)
                for c in range(self.links.columnCount()))
            + 2 * self.links.frameWidth() + 2)

    @staticmethod
    def _schluessel(zelle):
        v = zelle.get("v")
        if isinstance(v, (int, float)):
            return (0, float(v), "")
        return (1, 0.0, str(zelle.get("t", "")).lower())

    def sortieren(self, seite, spalte, absteigend=None):
        """Die GEMEINSAME Zeilenliste nach einer Spalte ordnen. Derselbe
        Kopf noch einmal: Richtung wechselt. -> (seite, spalte, absteigend)"""
        if not self.sortierbar:
            return None
        if absteigend is None:
            alt = self.sortiert
            absteigend = bool(alt and alt[0] == seite and alt[1] == spalte
                              and not alt[2])
        self.zeilen.sort(key=lambda z: self._schluessel(z[seite][spalte]),
                         reverse=bool(absteigend))
        self.sortiert = (seite, spalte, bool(absteigend))
        self.fuellen()
        for s, tb in ((0, self.links), (1, self.rechts)):
            hh = tb.horizontalHeader()
            hh.setSortIndicatorShown(s == seite)
            if s == seite:
                hh.setSortIndicator(spalte, Qt.DescendingOrder if absteigend
                                    else Qt.AscendingOrder)
        return self.sortiert


def dropdown_pfeil(combo, farbe=None, groesse=18):
    """EIN PFEIL RECHTS IM DROPDOWN (emm1071, Nutzer 27.11.2026, Screenshot:
    "auto decryptor und auto Build plan ist nicht erkenntlich genug dass es
    ein Dropdown menu ist, zeige einen pfeil oder sowas als symbol noch
    zusaetzlich"). Das Thema zeichnet Dropdowns bewusst ohne Pfeil - bei den
    amber AUSLOESERN sieht das aus wie ein Knopf. Der Pfeil ist ein
    gezeichnetes Symbol (icons "chevron") in einem Kind-Label am rechten
    Rand; Klicks gehen durch ihn hindurch an das Dropdown. KEINE Bilddatei.
    Mehrfach-Aufruf harmlos. -> das Label."""
    alt = getattr(combo, "_dropdown_pfeil1071", None)
    if alt is not None:
        return alt
    from PySide6.QtWidgets import QHBoxLayout, QLabel
    lbl = QLabel(combo)
    lbl.setPixmap(icons.pixmap("chevron", farbe, groesse, 2.4))
    lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
    lbl.setStyleSheet("background:transparent; border:none; padding:0px;")
    lay = QHBoxLayout(combo)
    lay.setContentsMargins(0, 0, 9, 0)
    lay.addStretch(1)
    lay.addWidget(lbl)
    combo._dropdown_pfeil1071 = lbl
    return lbl


class _BeiGroesse(QObject):
    """Ruft `fn`, kurz nachdem ein Widget seine GROESSE geaendert hat
    (entprellt - waehrend des Ziehens am Fensterrand kommen Dutzende
    Ereignisse). emm1081."""

    def __init__(self, widget, fn, ms=120):
        super().__init__(widget)
        self._fn = fn
        self._tm = QTimer(self)
        self._tm.setSingleShot(True)
        self._tm.setInterval(int(ms))
        self._tm.timeout.connect(self._los)
        widget.installEventFilter(self)

    def _los(self):
        try:
            self._fn()
        except RuntimeError:
            pass                      # Fenster inzwischen geschlossen

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Resize:
            self._tm.start()
        return False


# ---------------------------------------------------------------------------
# NAMENS-SUCHE: NUR NAMEN, DIE MIT DEM GETIPPTEN BEGINNEN (emm1297, ersetzt
# emm1296 vom selben Tag). Nutzer 06.12.2026, Bild "New build plan": "Rhea"
# getippt - die Liste zeigte "Medium Warhead Flare Catalyst II", "Medium
# Warhead Rigor Catalyst I", ..., "Rhea" erst in der Mitte ("Warhead"
# enthaelt die Buchstaben "rhea"). emm1296 stellte "Rhea" nur nach OBEN und
# liess die "Warhead"-Treffer darunter stehen. Er dazu: "nein rhea soll
# kommen aber nicht das andere was rhea im namen hat" und "also nur von
# beginn am im namen nicht mittendrin".
def such_treffer(namen, text):
    """Die Namen, die das Vorschlagsfenster fuer `text` zeigen soll - in
    dieser Reihenfolge. Gross/Klein egal; Leerzeichen zaehlen wie getippt.

    STUFEN, die erste mit Treffern gewinnt ALLEIN:
      1. der Name BEGINNT mit dem Text (der genaue Name zuerst, sonst nach
         dem Alphabet) - "Rhea" -> "Rhea", "Rhea Blueprint"; kein "Warhead";
      2. sonst: ein WORT im Namen beginnt damit ("Locus" -> "Large Energy
         Locus Coordinator II");
      3. sonst: der Text steht irgendwo im Namen.
    Stufe 2 und 3 sind MEINE Ergaenzung (nicht sein Wort): ohne sie bliebe
    die Liste leer, sobald kein Name so anfaengt - gezeigt wird "mittendrin"
    also nur, wenn es vorn nichts gibt. Ohne Text: alle Namen nach dem
    Alphabet (wie bisher). Rein."""
    import re
    liste = [str(n) for n in (namen or [])]
    # NICHT STUTZEN (emm1305, Befund der Durchsicht, gemessen): Qt filtert
    # die Vorschlaege mit GENAU dem getippten Text, samt Leerzeichen - ein
    # gestutzter Text hier ergab bei "rhea " eine andere Liste als Qt danach
    # zeigte (der genaue Name "Rhea" fiel weg). Jetzt rechnen beide mit
    # demselben Text; nur eine Eingabe aus lauter Leerzeichen gilt als leer.
    q = str(text or "").lower()
    if not q.strip():
        return sorted(liste, key=str.lower)
    wort = re.compile(r"(?<![a-z0-9])" + re.escape(q))

    def _rang(n):
        _l = n.lower()
        if _l == q:
            return 0
        if _l.startswith(q):
            return 1
        if wort.search(_l):
            return 2
        return 3 if q in _l else 4
    _mit = [(_rang(n), n.lower(), n) for n in liste]
    for _stufen in ((0, 1), (2,), (3,)):
        _t = [_x[2] for _x in sorted(_y for _y in _mit if _y[0] in _stufen)]
        if _t:
            return _t
    return []


from PySide6.QtWidgets import QCompleter as _QCompleter1296      # noqa: E402
from PySide6.QtCore import QStringListModel as _QSLM1296         # noqa: E402


class RangCompleter(_QCompleter1296):
    """QCompleter, der nur die Namen aus `such_treffer` anbietet (emm1297).

    ZWEI Modelle: die QUELLE (alle Namen - das QStringListModel, das der
    Aufrufer uebergibt und spaeter selbst neu fuellt) und die SICHT (was
    Qt zu sehen bekommt). Die Sicht wird bei JEDER Eingabe neu aus der
    Quelle gebaut - in `splitPath`, das Qt genau dann ruft, wenn es den
    getippten Text uebernimmt, also VOR seinem eigenen Filtern - und wenn
    die Quelle neu gefuellt wird. Qts Teilwort-Filter laeuft weiter, laesst
    aber alles durch, was die Sicht enthaelt. emm1296 ordnete noch das eine
    Modell um; ausblenden geht so nicht, ohne Namen zu verlieren."""

    def __init__(self, *args):
        _modell = None
        if args and isinstance(args[0], _QSLM1296):
            _modell, args = args[0], args[1:]
        super().__init__(*args)
        self._quelle = None
        self._sicht = _QSLM1296(self)
        super().setModel(self._sicht)
        if _modell is not None:
            self.setModel(_modell)

    def setModel(self, modell):
        if not isinstance(modell, _QSLM1296):
            self._quelle = None
            super().setModel(modell)
            return
        self._quelle = modell
        modell.modelReset.connect(lambda: self._nachziehen(frisch=True))
        self._nachziehen()

    def quelle(self):
        """Das Modell mit ALLEN Namen (das der Aufrufer fuellt)."""
        return self._quelle

    def _nachziehen(self, text=None, frisch=False):
        try:
            if self._quelle is None:
                return
            # (emm1822) derselbe Text, dieselben Namen: Qt fragt mehrmals
            _t = self.completionPrefix() if text is None else text
            if not frisch and _t == getattr(self, "_zuletzt1822", None):
                return
            self._zuletzt1822 = _t
            _neu = such_treffer(self._quelle.stringList(), _t)
            if _neu != self._sicht.stringList():
                self._sicht.setStringList(_neu)
        except RuntimeError:
            pass                       # Modell schon abgeraeumt (Fenster zu)

    def splitPath(self, path):
        self._nachziehen(path)
        return super().splitPath(path)


def namens_completer(namen, parent, sichtbar=12):
    """Fertig eingestellter `RangCompleter` ueber eine Namensliste: Popup,
    Namen ab Beginn (`such_treffer`), Gross/Klein egal - fuer die Auswahlfenster
    "New build plan" und "Add end product"."""
    comp = RangCompleter(parent)
    comp.setModel(_QSLM1296(sorted((str(n) for n in (namen or [])),
                                   key=str.lower), comp))
    comp.setCompletionMode(_QCompleter1296.PopupCompletion)
    comp.setFilterMode(Qt.MatchContains)
    comp.setCaseSensitivity(Qt.CaseInsensitive)
    comp.setMaxVisibleItems(int(sichtbar))
    return comp


def wort_treffer(texte, such):
    """Alle Eintraege, in denen JEDES getippte Wort vorkommt - Reihenfolge der
    Woerter und Gross/Klein egal, Reihenfolge der Liste bleibt (emm1796). Ohne
    Text: alle. "ship ii" findet "Standup XL-Set Ship Manufacturing
    Efficiency II". Rein."""
    worte = str(such or "").lower().split()
    return [x for x in (texte or []) if all(w in str(x).lower()
                                            for w in worte)]


class WortCompleter(_QCompleter1296):
    """Vorschlaege aus `wort_treffer` ueber `quelle()` - die Liste wird bei
    jeder Eingabe frisch gelesen (wie `RangCompleter`, in `splitPath`)."""

    def __init__(self, quelle, parent=None):
        super().__init__(parent)
        self._quelle = quelle
        self._sicht = _QSLM1296(self)
        self.setModel(self._sicht)
        self.setCompletionMode(_QCompleter1296.PopupCompletion)
        self.setCaseSensitivity(Qt.CaseInsensitive)
        self.setMaxVisibleItems(16)
        self.nachziehen("")

    def nachziehen(self, text):
        try:
            neu = wort_treffer(self._quelle(), text)
            if neu != self._sicht.stringList():
                self._sicht.setStringList(neu)
        except RuntimeError:
            pass                       # Feld schon abgeraeumt (Fenster zu)

    def treffer(self):
        return self._sicht.stringList()

    def splitPath(self, path):
        self.nachziehen(path)
        return [""]                    # gefiltert ist schon, Qt laesst alles


class FilterWahl(QComboBox):
    """DROPDOWN, DAS BEIM TIPPEN FILTERT (emm1796, Nutzer 28.12.2026: "die
    meisten Rigs fangen mit den selben Buchstaben an, gerade bei der Sotiyo
    ist es sehr muehsam"). Klick ins Feld oder auf den Pfeil zeigt die ganze
    Liste, Tippen laesst nur stehen, was alle Woerter enthaelt; Enter nimmt
    den ersten Treffer.

    GEWAEHLT IST NUR, WAS IN DER LISTE STEHT: wer halb tippt und weitergeht,
    behaelt die alte Wahl - Feld und gerechneter Rig zeigen nie zweierlei."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setEditable(True)
        self.setInsertPolicy(QComboBox.NoInsert)
        feld = self.lineEdit()
        self._vorschlag = WortCompleter(
            lambda: [self.itemText(i) for i in range(self.count())], self)
        # am FELD, nicht an der Combo: deren eigener Weg uebersetzt die Zeile
        # des Vorschlags in eine Zeile der Liste und trifft die falsche
        feld.setCompleter(self._vorschlag)
        self._vorschlag.activated[str].connect(
            lambda text: self.waehle_text(text))
        feld.installEventFilter(self)
        self._vorschlag.popup().installEventFilter(self)
        # eigener Grund: ein Vorschlagsfenster erbt sonst "durchsichtig"
        self._vorschlag.popup().setStyleSheet(
            f"QListView{{background:{theme.PANEL}; color:{theme.TEXT}; "
            f"border:1px solid {theme.CYAN}; outline:0; padding:2px;}}"
            f"QListView::item{{padding:3px 6px;}}"
            f"QListView::item:selected{{background:{theme.CYAN}; "
            f"color:{theme.BG};}}")
        self.currentIndexChanged.connect(
            lambda *_a: self.lineEdit().setCursorPosition(0))

    def waehle_text(self, text):
        """Den Eintrag mit genau diesem Text nehmen. -> gefunden?"""
        i = next((k for k in range(self.count())
                  if self.itemText(k) == text), -1)
        if i >= 0:
            self.setCurrentIndex(i)
        self.zeige_wahl()
        return i >= 0

    def zeige_wahl(self):
        """Das Feld zeigt wieder, was wirklich gewaehlt ist."""
        feld = self.lineEdit()
        text = self.itemText(self.currentIndex())
        if feld.text() != text:
            feld.setText(text)
        feld.setCursorPosition(0)

    def nimm_ersten(self):
        """Enter: der markierte, sonst der erste Treffer."""
        liste = self._vorschlag.popup()
        ix = liste.currentIndex()
        text = (ix.data() if liste.isVisible() and ix.isValid() else
                next(iter(self._vorschlag.treffer()), None))
        liste.hide()
        if text is None or not self.waehle_text(text):
            self.zeige_wahl()
        self.lineEdit().selectAll()

    def showPopup(self):
        """Ganze Liste, auch ueber den Pfeil - Qts eigene Liste kennt nur das
        Springen nach dem ersten Buchstaben."""
        self.lineEdit().setFocus()
        self.lineEdit().selectAll()
        v = self._vorschlag
        v.setCompletionPrefix("")
        v.nachziehen("")
        liste = v.popup()
        fm = liste.fontMetrics()
        liste.setMinimumWidth(max([self.width()] + [
            fm.horizontalAdvance(x) + 44 for x in v.treffer()]))
        v.complete()
        i = self.currentIndex()
        if i >= 0:
            # still: sonst schreibt Qt den markierten Namen ins Feld, die
            # Markierung dort ist weg, und Getipptes haengt sich hinten an
            v.blockSignals(True)
            liste.setCurrentIndex(v.completionModel().index(i, 0))
            v.blockSignals(False)
            liste.scrollTo(liste.currentIndex())

    def hidePopup(self):
        self._vorschlag.popup().hide()
        super().hidePopup()

    def eventFilter(self, obj, ev):
        try:
            art = ev.type()
            if (art == QEvent.KeyPress
                    and ev.key() in (Qt.Key_Return, Qt.Key_Enter)):
                offen = self._vorschlag.popup().isVisible()
                getippt = self.lineEdit().text() != self.itemText(
                    self.currentIndex())
                if offen or getippt:
                    self.nimm_ersten()
                    return True        # sonst drueckt Enter auf "Save"
            elif obj is self.lineEdit():
                if art == QEvent.MouseButtonRelease:
                    if not self._vorschlag.popup().isVisible():
                        self.showPopup()
                elif (art == QEvent.FocusOut
                        and ev.reason() != Qt.PopupFocusReason):
                    self.zeige_wahl()
        except RuntimeError:
            return False
        return super().eventFilter(obj, ev)


def picker_treffer(paare, text):
    """(Name, Type-ID) zum getippten Namen, Gross/Klein egal - oder None.

    EINE Suche fuer "New build plan" und "Add end product" (emm1790). Die
    Nummer kommt aus der LISTE, nie aus dem Auswahlfeld: seit emm1769 kennt
    das Feld nur noch die Namen, "Open" suchte die Nummer aber dort - und tat
    still gar nichts."""
    such = str(text or "").strip().lower()
    return next(((n, int(i)) for n, i in (paare or [])
                 if such and str(n).lower() == such), None)


def picker_hinweis(paare):
    """Was im Auswahlfenster steht, wenn der Name nicht passt."""
    return t("No item with this exact name \u2013 pick one from the list."
             if paare else
             "The item list is still loading \u2013 try again in a moment.")


from PySide6.QtWidgets import (QFrame as _QFrame1141,          # noqa: E402
                               QScrollArea as _QScroll1141,
                               QWidget as _QWidget1141)


class FensterRoller(_QScroll1141):
    """DER GANZE FENSTERINHALT ROLLT, STATT GEQUETSCHT ZU WERDEN (emm1141).

    Nutzer 30.11.2026 (fuenfte Meldung zum Bauplan-Fenster): "wenn ich
    zusaetzlich noch den Details Tab oeffne werden alle Textboxen ebenfalls
    zusammengedrueckt" - auf die Rueckfrage "Ja, Bildlaufleiste".
    Das Fenster hat eine feste Mindestgroesse (820 x 420), sein Inhalt
    braucht aber oft mehr; Qt drueckte dann ALLES unter die Mindesthoehe
    (Zeilen uebereinander). Gemessen: den Reitern unten weniger Hoehe zu
    geben hilft nur auf zwei von fuenf Reitern und quetscht "Materials".

    REGEL, GENAU EINE: der Inhalt ist so hoch wie das Fenster - ausser er
    braucht MINDESTENS mehr, dann bekommt er genau diese Hoehe und rechts
    erscheint die Bildlaufleiste. "Mindestens" wird mit dem Umbruch bei der
    echten Breite gemessen (`totalMinimumHeightForWidth`, emm1140). Solange
    alles passt, verhaelt sich das Fenster wie vorher.
    Bewusst NICHT `setWidgetResizable(True)`: Qt nimmt dort bei Layouts mit
    Hoehe-fuer-Breite die WUNSCH-Hoehe, die Leiste kaeme dann auch, wenn
    alles noch passt."""

    def __init__(self, parent=None, innen=None):
        super().__init__(parent)
        self.setWidgetResizable(False)
        self.setFrameShape(_QFrame1141.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._innen = innen if innen is not None else _QWidget1141()
        self.setWidget(self._innen)
        self._laeuft = False

    def inhalt(self):
        return self._innen

    def noetig(self, breite) -> int:
        """Mindesthoehe des Inhalts bei dieser Breite (0 ohne Layout)."""
        lay = self._innen.layout()
        if lay is None:
            return 0
        if lay.hasHeightForWidth():
            return int(lay.totalMinimumHeightForWidth(int(breite)))
        return int(lay.minimumSize().height())

    def anpassen(self):
        """Inhalt auf Fenstergroesse - oder auf seine Mindesthoehe, wenn die
        groesser ist (dann mit Leiste). -> True, wenn gerollt wird."""
        if self._laeuft:
            return False
        self._laeuft = True
        try:
            b, h = int(self.width()), int(self.height())
            if b <= 0 or h <= 0:
                return False
            if self.noetig(b) <= h:
                if self.verticalScrollBarPolicy() != Qt.ScrollBarAlwaysOff:
                    self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
                if self._innen.size().width() != b or self._innen.size().height() != h:
                    self._innen.resize(b, h)
                return False
            if self.verticalScrollBarPolicy() != Qt.ScrollBarAlwaysOn:
                self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn)
            b2 = max(1, b - int(self.verticalScrollBar().sizeHint().width()))
            n2 = self.noetig(b2)
            if n2 <= h:
                # Schmaler braucht nie WENIGER Hoehe - passt es bei der
                # schmaleren Breite, war der Wert fuer die volle Breite
                # veraltet (gemessen in b1141: Leiste stand, obwohl der
                # Inhalt genau so hoch war wie das Fenster). Also: passt.
                self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
                if self._innen.size().width() != b or self._innen.size().height() != h:
                    self._innen.resize(b, h)
                return False
            h2 = max(h, n2)
            if self._innen.size().width() != b2 or self._innen.size().height() != h2:
                self._innen.resize(b2, h2)
            return True
        except RuntimeError:                 # Qt-Objekt schon geloescht
            return False
        finally:
            self._laeuft = False

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self.anpassen()

    def showEvent(self, ev):
        super().showEvent(ev)
        self.anpassen()

    def eventFilter(self, obj, ev):
        # QScrollArea haengt sich selbst als Filter an sein Widget - hier
        # kommt also jede Layout-Anfrage des Inhalts vorbei.
        aus = super().eventFilter(obj, ev)
        try:
            if obj is self._innen and ev.type() == QEvent.LayoutRequest:
                self.anpassen()
        except RuntimeError:
            pass
        return aus


def bei_groesse(widget, fn, ms=120):
    """`fn` nach jeder Groessenaenderung von `widget` rufen (einmal je
    Widget - ein zweiter Aufruf gibt den vorhandenen Filter zurueck)."""
    alt = getattr(widget, "_bei_groesse1081", None)
    if alt is not None:
        return alt
    f = _BeiGroesse(widget, fn, ms)
    widget._bei_groesse1081 = f
    return f


# ---------------------------------------------------------------------------
# RESTZEIT IM RUN PLANNER (emm1313, Nutzer 08.12.2026: "Koennen wir im
# Runplaner so wie in Industry Jobs anzeigen lassen wenn etwas 'building'
# status also blue Dot hat, wie lange es noch dauert? mit auch so
# fortschrittsbalken der runter laeuft? keine sekunden anzeige aber bis minute
# genau reicht. Plus im uebertitel wie 'Copying, invention, Component usw..
# anzeigen wie lange es noch dauert bis die komplette Gruppe ferrtig ist? ...
# zeigt halt einfach verifacht gesagt den am laengsten dauernden Job an" und
# "Diese Anzeige darf rechts neben Time stehen").
#
# Die Zeile traegt in Spalte 3 (Time) die Rolle `ROLLE_REST` = (start, ende)
# in Epochensekunden; der Stufen-Kopf traegt seit emm1315 dasselbe Paar des
# Jobs, der in der Stufe zuletzt fertig wird (vorher (None, ende) ohne
# Balken - Nutzer 08.12.2026 mit Bild des Stufen-Kopfs: "das ist kein
# Fortschritsbalken wie in Industry Jobs, das ist einfach eine Zahl").
# GEZEICHNET wird rechts in derselben Zelle, die Restzeit wird
# BEIM ZEICHNEN aus der Uhr gerechnet: ein Takt im Fenster stoesst nur das
# Neuzeichnen an, es gibt keine Liste von Zeilen, die veralten koennte.
# BEWUSST KEINE NEUE SPALTE: viele Stellen (und ein gemerkter Kopf-Zustand
# des Nutzers) rechnen mit den sechs Spalten des Run planners.
ROLLE_REST = Qt.UserRole + 14
# WAS EINE ZEILE NOCH ZU SAGEN HAT ("7/21 runs \u00b7 14 open", emm1838), auch
# in der Spalte "Time". Der Satz stand in der Spalte "Stage", und die ist seit
# emm1067 ausgeblendet: er war NIE zu sehen (Nutzer 29.12.2026: "heute morgen
# will der Buildplan wieder mehr,.. warum, was ist passiert?").
ROLLE_HINWEIS = Qt.UserRole + 31
ROLLE_HINWEIS_GUT = Qt.UserRole + 32     # gruen statt amber: nichts zu tun
# Run planner, Stufen-Kopf (emm1757): gibt es hier noch etwas zu tun?
ROLLE_ZU_TUN = Qt.UserRole + 30


def rest_von_jobs(jobs, ts, mit_bereit=False):
    """(start, ende) des LAUFENDEN Jobs, der zuletzt fertig wird - dann ist
    die ganze Zeile durch. `ts` macht aus einem ESI-Zeitstempel
    Epochensekunden (None = unlesbar). Abholbereite und pausierte Jobs
    zaehlen nicht (die laufen nicht mehr bzw. gerade nicht). Ohne laufenden
    Job mit lesbarem Ende: None. Rein.

    `mit_bereit` (emm1317): auch ABHOLBEREITE Jobs zaehlen - fuer die Zeile,
    an der nur noch abzuliefern ist; ihr Ende liegt in der Vergangenheit,
    der Zeichner schreibt dann "Ready"."""
    best = None
    _ok = (None, "active", "ready") if mit_bereit else (None, "active")
    for j in jobs or ():
        if j.get("status") not in _ok:
            continue
        e = ts(j.get("end_date"))
        if e is None:
            continue
        if best is None or e > best[1]:
            best = (ts(j.get("start_date")), e)
    return best


def rest_fuer_zeile(jobs_item, cname, runs, benutzt, ts):
    """((start, ende) | None, [job_ids]) - die Restzeit fuer eine Zeile, die
    laut ESI-Budget LAEUFT, der aber kein eigener Job zugeordnet ist
    (emm1317, Nutzer 08.12.2026 mit Bild einer Zeile mit blauem Punkt ohne
    Balken: "Wenn ich eine charakter Job aufmache so wie bei Leziris Gotflow
    round 3 moecht ich ebenfalls sehen wie lange genau dieser job noch
    geht"). Der blaue Punkt kommt aus dem Budget des ITEMS, die Jobs einer
    Zeile werden aber ueber den CHARAKTER zugeordnet - laeuft der Job bei
    einem anderen Charakter als geplant, hatte die Zeile keinen.

    Genommen werden die laufenden Jobs des Items (`jobs_item`), frueh
    fertige zuerst: die noch von KEINER Zeile benutzten (`benutzt` =
    job_ids), davon zuerst die des Charakters der Zeile; so viele, bis ihre
    Runs die Zeile (`runs`) decken. Sind alle benutzt, gelten wieder alle
    (dann steht eben dieselbe Zeit an zwei Zeilen - besser als keine).
    Laeuft keiner mehr, zaehlen die abholbereiten ("Ready"). Rein."""
    def _lesbar(st):
        out = []
        for j in jobs_item or ():
            if j.get("status") not in st:
                continue
            e = ts(j.get("end_date"))
            if e is not None:
                out.append((e, j))
        out.sort(key=lambda p: p[0])
        return [j for _e, j in out]
    kand = _lesbar((None, "active"))
    bereit = False
    if not kand:
        kand, bereit = _lesbar(("ready",)), True
    if not kand:
        return None, []
    _ben = set(benutzt or ())
    frei = [j for j in kand if j.get("job_id") not in _ben] or kand
    eigene = [j for j in frei if cname and str(j.get("char") or "") == str(cname)]
    pool = eigene or frei
    nimm, summe = [], 0
    for j in pool:
        nimm.append(j)
        try:
            summe += max(0, int(j.get("runs") or 0))
        except (TypeError, ValueError):
            pass
        if summe >= int(runs or 0):
            break
    return (rest_von_jobs(nimm, ts, mit_bereit=bereit),
            [j.get("job_id") for j in nimm if j.get("job_id") is not None])


def rest_anzeige(start, ende, jetzt):
    """(rest_sekunden, anteil) fuer die Restzeit-Anzeige: Rest nie negativ;
    `anteil` 0..1 = wie weit der Job ist, None ohne Start (Stufen-Kopf).
    Rein."""
    rest = max(0, int(float(ende) - float(jetzt)))
    anteil = None
    try:
        if start is not None and float(ende) > float(start):
            anteil = max(0.0, min(1.0, (float(jetzt) - float(start))
                                  / (float(ende) - float(start))))
    except (TypeError, ValueError):
        anteil = None
    return rest, anteil


def rest_text(sek):
    """Restzeit MIT MINUTEN, auch ueber einem Tag ("1 d 1 h 12 m") - damit
    man sie laufen sieht (emm1314, Nutzer 08.12.2026: "Es soll ein live timer
    werden"; die Kurzform der Job-Karten zeigt ab einem Tag nur Tage und
    Stunden und stand im Run planner eine Stunde lang still). Keine Sekunden
    (sein Wort: "bis minute genau reicht"). Rein."""
    s = max(0, int(sek or 0))
    d, s = divmod(s, 86400)
    h, s = divmod(s, 3600)
    m = s // 60
    if d:
        return f"{d} " + t("d") + f" {h} h {m} m"
    if h:
        return f"{h} h {m} m"
    return f"{m} m" if m else "< 1 m"


class RestZeichner(_QSID1304):
    """Zeichnet in Spalte 3 (Time) des Run planners rechts die Restzeit
    eines laufenden Jobs als BALKEN WIE IN INDUSTRY JOBS (emm1315): eine
    Flaeche, die sich mit dem Fortschritt fuellt, die Restzeit steht darin
    (`JobZeile` fuellt genauso ihren Hintergrund). Links bleibt der Text der
    Zelle, wie er war. Ist das Ende schon vorbei, steht "ready" in Gruen da
    (ESI liefert den Stand der Jobs mit Verzug). Ohne Start (kein Anteil)
    bleibt die Flaeche leer, die Zeit steht trotzdem da."""

    BALKEN = 190        # emm1317: "Building 1 d 23 h 52 m" braucht Platz
    RAND = 6            # Abstand zum rechten Zellenrand
    FUELLUNG = 110      # Deckkraft der Fuellung (0..255)

    def __init__(self, baum):
        super().__init__(baum)
        self._baum = baum
        baum.setItemDelegateForColumn(3, self)

    @staticmethod
    def balken_platz(links_x, rechts_x, textbreite, breite=150, rand=6):
        """(x, w) der Balken-Flaeche in der Zelle oder None, wenn neben dem
        Zellentext (endet bei `links_x`) kein Platz fuer die Zeit ist. Die
        Flaeche sitzt rechts und wird schmaler, wenn es eng wird - nie
        schmaler als die Zeit darin. Rein."""
        w = min(int(breite), int(rechts_x) - int(rand) - int(links_x))
        if w < int(textbreite) + 16:
            return None
        return (int(rechts_x) - int(rand) - w, w)

    _ohne_zeit = False          # nur waehrend `paint` (emm1654)

    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        _hw = index.data(ROLLE_HINWEIS)
        if _hw:                 # emm1838: statt der geplanten Zeit
            option.text = str(_hw)
            option.font.setStrikeOut(False)
            _f1838 = QColor(theme.GREEN if index.data(ROLLE_HINWEIS_GUT)
                            else theme.AMBER)
            for _r1838 in (QPalette.Text, QPalette.HighlightedText):
                option.palette.setColor(_r1838, _f1838)
        elif self._ohne_zeit:
            option.text = ""

    def zeit_weicht(self, option, index):
        """(emm1654) NEBEN DEM BALKEN KEINE DURCHGESTRICHENE ZEIT. Nutzer
        25.12.2026: "warum sind bei reactions teilweise die Bauzeit
        durchgestrichen und der bauschleife vorne hin gesetzt?" - die
        geplante Zeit einer ABGEHAKTEN Zeile sagt neben der echten Restzeit
        nichts mehr und schob den Balken nach links. True = Text weglassen.
        Zeilen ohne Haken behalten sie, und passt der Balken nicht in die
        Zelle, bleibt der Text (lieber eine Zeit als keine)."""
        d = index.data(ROLLE_REST)
        f = index.data(Qt.FontRole)
        if index.data(ROLLE_HINWEIS):
            return False                    # emm1838: der Hinweis bleibt
        if not d or f is None or not f.strikeOut():
            return False
        import time as _time
        try:
            rest = rest_anzeige(d[0], float(d[1]), _time.time())[0]
        except (TypeError, ValueError, IndexError):
            return False
        text = (t("Ready") if rest <= 0
                else t("Building {zeit}").format(zeit=rest_text(rest)))
        return (option.rect.width() - self.RAND - 14
                >= option.fontMetrics.horizontalAdvance(text) + 16)

    def paint(self, painter, option, index):
        _weg1654 = self.zeit_weicht(option, index)
        self._ohne_zeit = _weg1654
        try:
            super().paint(painter, option, index)
        finally:
            self._ohne_zeit = False
        d = index.data(ROLLE_REST)
        if not d:
            return
        try:
            start, ende = d[0], float(d[1])
        except (TypeError, ValueError, IndexError):
            return
        import time as _time
        from PySide6.QtCore import QRect, QRectF
        from PySide6.QtGui import QColor, QPainter
        rest, anteil = rest_anzeige(start, ende, _time.time())
        # WAS DER BALKEN SAGT (emm1317, Nutzer 08.12.2026: "koennen wir in
        # den Fortschrittsladebalken 'Building' hineinschreiben, damit man
        # auch sieht um was es geht?" und fuer den fertigen Job: "oder
        # besser, 'Ready'").
        if rest <= 0:
            text, farbe = t("Ready"), QColor(theme.GREEN)
            anteil = 1.0 if anteil is not None else None
        else:
            text = t("Building {zeit}").format(zeit=rest_text(rest))
            farbe = QColor(theme.CYAN_RUN)
        fm = option.fontMetrics
        r = QRect(option.rect)
        tw = fm.horizontalAdvance(text)
        _zw = (0 if _weg1654 else
               fm.horizontalAdvance(str(index.data(ROLLE_HINWEIS)
                                        or index.data(Qt.DisplayRole) or "")))
        # RECHTSBUENDIGER ZELLENTEXT (die geplante Zeit der Job-Zeilen steht
        # rechts): der Balken sitzt dann LINKS davon, nicht darauf.
        _al = index.data(Qt.TextAlignmentRole)
        try:
            _alv = int(getattr(_al, "value", _al) or 0)
        except (TypeError, ValueError):
            _alv = 0
        # DER BALKEN WAECHST MIT DEM TEXT (groessere Schrift, lange Zeit):
        # nie schmaler als der Text darin, solange die Zelle Platz hat.
        _bb = max(self.BALKEN, tw + 20)
        if _alv & 0x0002:                             # Qt.AlignRight
            platz = self.balken_platz(r.left() + 4,
                                      r.right() - ((_zw + 10) if _zw else 0),
                                      tw, _bb, self.RAND)
        else:
            platz = self.balken_platz(r.left() + _zw + 14, r.right(), tw,
                                      _bb, self.RAND)
        self.letzte_flaeche = None        # fuer die Bildpunkt-Pruefung (b1315)
        if platz is None:
            return                        # kein Platz neben dem Zellentext
        bx, bw = platz
        bh = max(12, min(22, r.height() - 8))
        by = r.center().y() - bh / 2.0 + 0.5
        self.letzte_flaeche = (bx, by, bw, bh)
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        # die Bahn: dunkle Flaeche mit feinem Rand (der Baum ist selbst
        # dunkel - ohne Rand saehe man die leere Bahn nicht)
        painter.setPen(QColor(theme.BORDER))
        painter.setBrush(QColor(theme.PANEL2))
        painter.drawRoundedRect(QRectF(bx + 0.5, by, bw - 1, bh), 4, 4)
        if anteil is not None and anteil > 0:
            _c = QColor(farbe)
            _c.setAlpha(self.FUELLUNG)
            painter.setPen(Qt.NoPen)
            painter.setBrush(_c)
            painter.drawRoundedRect(
                QRectF(bx + 1, by + 0.5, max(4.0, (bw - 2) * anteil), bh - 1),
                4, 4)
        painter.setPen(QColor(theme.GREEN) if rest <= 0 else QColor(theme.TEXT))
        painter.drawText(QRect(bx, r.top(), bw, r.height()),
                         Qt.AlignVCenter | Qt.AlignHCenter, text)
        painter.restore()
