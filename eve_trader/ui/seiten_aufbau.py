"""DER GEMEINSAME AUFBAU DER LISTEN-SEITEN (emm1679).

NUTZER 26.12.2026 (fuenf Bilder: Portfolio, Profits, Shopping list, Sell
list, Order update): "ordne doch alle Buttons schoen an gerne auch
untereinander ... Itemliste darf schon 75-80% des Fensters einnehmen ...
man verliert den ueberblick wo man schauen muss und wo nicht weil alles
gleich assieht". Aus drei gezeichneten Vorschlaegen waehlte er B:

    oben    EINE schmale Zeile: welche Liste, laden, Suche
    links   nur die Items
    rechts  eine Spalte mit Karten: Kennzahlen, Aktionen, Ansicht ...

EINE Stelle fuer alle Seiten - wer eine neue Seite so aufbaut, ruft
`seite_aufbauen` und fuellt links und die Karten rechts. Die Spalte laesst
sich breiter ziehen und einklappen. Eingeklappt merkt sich jede Seite selbst
(`settings["seiten_spalte"][<Seite>] = {"zu": bool}`), die BREITE gilt fuer
alle (`["all"] = {"b": Breite}`, emm1680: "Teilweise starten nicht alle
Karten in der selben Ecke auf den Pixel genau").
"""

from PySide6.QtCore import QEvent, QObject, QPoint, QSize, Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QComboBox, QFrame, QGridLayout, QHBoxLayout,
                               QHeaderView, QLabel, QPushButton, QScrollArea,
                               QSizePolicy, QSplitter, QVBoxLayout, QWidget)

from ..sprache import t
from . import icons, theme
from .cockpit import HoloKarte, WabenRahmen

SPALTE_BREIT = 300          # Vorgabe der rechten Spalte
SPALTE_MIN = 270            # schmaler wuerden Knoepfe abgeschnitten
SPALTE_MAX = 900
LISTE_BREIT = 1400          # die Sell list braucht gemessen 1350 (emm1860)
SUCHE_BREIT = 200           # auf jeder Seite gleich breit, gleicher Platz


class HinweisZeile(QLabel):
    """Ein Satz ueber der Liste. Leer = keine Zeile (kein leerer Platz)."""

    def __init__(self, farbe=None):
        super().__init__("")
        self.setWordWrap(True)
        self.setStyleSheet(f"color:{farbe or theme.MUTED};")
        self.hide()

    def setText(self, text):
        super().setText(text)
        # ohne Elternteil waere ein sichtbares Label ein eigenes Fenster
        self.setVisible(bool(text) and self.parentWidget() is not None)


class SeitenSpalte(QScrollArea):
    """Die rechte Spalte: Karten untereinander. Reicht die Hoehe nicht,
    rollt die Spalte - die Liste links behaelt ihre Hoehe immer."""

    def __init__(self, win, rand=0):
        super().__init__()
        self._win = win
        if not isinstance(getattr(win, "_seiten_spalten", None), list):
            win._seiten_spalten = []
        win._seiten_spalten.append(self)
        self._rand = rand               # freier Streifen rechts der Karten
        self._oben, self._reiter = 0, None          # s. `unter_reitern`
        self._fest = None                           # s. `oben_fest`
        self._unten = None              # Platz unter der Liste
        self._wichtig = []              # (Widget, Layout seiner Karte)
        self.setFrameShape(QFrame.NoFrame)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setObjectName("SeitenSpalte")
        self.setStyleSheet(
            "QScrollArea#SeitenSpalte{background:transparent;}"
            "QFrame#SeitenSpalteInnen{background:transparent; border:none;}")
        innen = WabenRahmen()
        innen.setObjectName("SeitenSpalteInnen")
        self._v = QVBoxLayout(innen)
        self._v.setContentsMargins(0, 0, rand, 0)
        self._v.setSpacing(7)
        self._v.addStretch(1)
        self.setWidget(innen)
        innen.installEventFilter(self)
        self.setMinimumWidth(SPALTE_MIN + rand)
        # (emm1680, Nutzer 26.12.2026: "Teilweise starten nicht alle Karten
        # in der selben Ecke auf den Pixel genau") Der Rollbalken liegt im
        # Seitenrand: die Karten sind mit und ohne Balken gleich breit.
        balken = self.verticalScrollBar()
        balken.rangeChanged.connect(
            lambda _a, _b: self._v.setContentsMargins(
                0, self._oben, max(0, rand - balken.sizeHint().width())
                if _b > 0 else rand, 0))

    def eventFilter(self, obj, ev):
        # DIE SPALTE IST NIE SCHMALER ALS IHR INHALT + Rollbalken - mit
        # deutschen Texten oder groesserer Schrift wuerden sonst Knoepfe
        # abgeschnitten.
        if ev.type() == QEvent.LayoutRequest and obj in (self.widget(),
                                                         self._fest):
            self._fest_stellen()
            self.angleichen()
        elif obj is self._reiter and ev.type() in (
                QEvent.Resize, QEvent.Show, QEvent.LayoutRequest):
            QTimer.singleShot(0, self, self._hoehe_der_liste)
        return super().eventFilter(obj, ev)

    def showEvent(self, ev):
        super().showEvent(ev)
        self._fest_stellen()
        self.angleichen(True)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._fest_stellen()

    def oben_fest(self):
        """DER KOPF DER SPALTE (emm1689, Nutzer 26.12.2026: "der button load
        deal muss eine karte bekommen und erkenntlich sein und immer ganz
        oben"): er rollt nicht mit. -> sein Layout"""
        if self._fest is None:
            f = self._fest = WabenRahmen(ort="oben")
            f.setObjectName("SeitenSpalteInnen")
            f.setParent(self)
            v = QVBoxLayout(f)
            v.setContentsMargins(0, 0, self._rand, 7)
            v.setSpacing(7)
            f.installEventFilter(self)
            f.show()
        return self._fest.layout()

    def _fest_stellen(self):
        f = self._fest
        if f is None:
            return
        b = self.verticalScrollBar()
        # der Rollbalken liegt im Seitenrand und bleibt frei
        w = self.width() - (b.sizeHint().width() if b.maximum() > 0 else 0)
        f.layout().setContentsMargins(
            0, 0, max(0, self._rand - (self.width() - w)), 7)
        h = f.layout().totalHeightForWidth(w)
        if h <= 0:
            h = f.sizeHint().height()
        if self.viewportMargins().top() != h:
            self.setViewportMargins(0, h, 0, 0)
        if f.geometry().getRect() != (0, 0, w, h):
            f.setGeometry(0, 0, w, h)

    def unter_reitern(self, reiter):
        """AUF HOEHE DER LISTE (emm1686, Nutzer 26.12.2026: "in der shopping
        List sind die karten der mitteListe und rechte karten nicht auf
        selber höhe. wegen den Tabs"). Steht ueber der Liste eine Reiter-
        Zeile, beginnen die Karten so tief wie die Liste darunter. Gemessen,
        nicht geraten: mit groesserer Schrift ist die Reiter-Zeile hoeher."""
        self._reiter = reiter
        reiter.installEventFilter(self)
        self._hoehe_der_liste()

    def _hoehe_der_liste(self):
        seite = self._reiter.currentWidget()
        links = self.parentWidget() and self.parentWidget().widget(0)
        if seite is None or links is None or not self._reiter.isVisible():
            return
        oben = (seite.mapTo(links, QPoint(0, 0)).y()
                + seite.layout().contentsMargins().top())
        if oben != self._oben:
            self._oben = oben
            _l, _o, _r, _u = self._v.getContentsMargins()
            self._v.setContentsMargins(_l, oben, _r, _u)

    def _brauch(self):
        fest = 0
        if self._fest is not None:
            v = self._fest.layout()
            fest = v.minimumSize().width() - v.contentsMargins().right()
        return max(SPALTE_MIN, fest, self._v.minimumSize().width()
                   - self._v.contentsMargins().right())

    def angleichen(self, breite=False):
        """ALLE SPALTEN SIND GLEICH BREIT (emm1680): so breit, wie die
        breiteste es braucht. Mit grosser Schrift war sonst jede Seite
        anders geteilt. `breite`: auch die gezogene Breite uebernehmen."""
        br = self._rand + max(s._brauch() for s in self._win._seiten_spalten)
        if br != self.minimumWidth():
            for s in self._win._seiten_spalten:
                s.setMinimumWidth(br)
            breite = True
        split = self.parentWidget()
        if breite and isinstance(split, QSplitter):
            _b = max(br, self._rand + _breite(self._win))
            if split.sizes()[1] != _b:
                split.setSizes([10000, _b])

    def karte(self, titel="", hervor=False, dehnen=0):
        """Eine Karte unten anfuegen -> (Karte, ihr Layout). `hervor` =
        in Amber, `dehnen` = nimmt den Rest der Hoehe. Seit emm1681 im
        Hologramm-Stil (`cockpit.HoloKarte`)."""
        k = HoloKarte(titel, amber=hervor)
        self.einfuegen(k, dehnen)
        return k, k.inhalt

    def klapp_karte(self, titel, merk, offen=True):
        """Eine Karte, die sich mit einem Klick auf den Titel zuklappen
        laesst (emm1683). Gemerkt unter `merk`. -> (Karte, ihr Layout)"""
        k = HoloKarte(titel)
        gemerkt = _stand(self._win, "karten").get(merk)
        v = k.klappbar(offen if gemerkt is None else bool(gemerkt),
                       lambda an: _merken(self._win, "karten", **{merk: an}))
        self.einfuegen(k)
        return k, v

    def stand(self, *zeilen):
        """Der STAND DER SEITE ("as of 16:14", "63 blueprints ...") steht
        auf jeder Industry-Seite am selben Ort: unter der Liste."""
        for z in zeilen:
            self._unten.addWidget(z)

    def cockpit(self):
        """DAS COCKPIT (emm1681, vorher "Key figures"): die wichtigsten
        Zahlen der Seite, auf jeder Seite die oberste Karte."""
        k = HoloKarte(t("Cockpit"), stark=True)
        k.inhalt.setSpacing(4)
        self.einfuegen(k)
        return k.inhalt

    def wichtig(self, layout, *widgets):
        """Summen und Hinweise einer Karte, die auch bei EINGEKLAPPTER
        Spalte zu sehen sein muessen: dann stehen sie unter der Liste."""
        for w in widgets:
            layout.addWidget(w)
            self._wichtig.append((w, layout))
        self._umhaengen(self.knopf.isChecked())

    def _umhaengen(self, offen):
        for w, layout in self._wichtig:
            (layout if offen else self._unten).addWidget(w)

    def einfuegen(self, widget, dehnen=0):
        """Ein fertiges Widget als naechste Karte."""
        self._v.insertWidget(self._v.count() - 1, widget, dehnen)
        if dehnen:                       # der leere Rest unten braucht nichts
            self._v.setStretch(self._v.count() - 1, 0)


def seiten_kopf(titel, tipp, hilfe=None, laden=None):
    """DIE OBERSTE ZEILE (Transactions, Price history, Market stats,
    Characters; die Industry-Seiten haben seit emm1770 die Lade-Karte
    rechts wie die Handels-Reiter) - (emm1683, Nutzer 26.12.2026:
    "Achte eifach einheitlichkei das alles am selben Ort ist"): Titel, "?",
    Laden. Der Titel ist ueberall gleich breit, damit "?" und Laden beim
    Seitenwechsel nicht springen."""
    stil = (f"color:{theme.AMBER}; font-size:15px; font-weight:800; "
            f"letter-spacing:1px;")
    breit = 0
    for tx in (t("SCANNER"), t("MY BLUEPRINTS"), t("BUILD FROM STOCK (BETA)"),
               t("MY BUILD PLANS"), t("DOCTRINES"), t("INDUSTRY JOBS"),
               t("ASSETS"), t("STOCK LOCATIONS"), t("MY STRUCTURES")):
        lb = QLabel(tx)
        lb.setStyleSheet(stil)
        lb.ensurePolished()
        breit = max(breit, lb.sizeHint().width())
    z = QHBoxLayout()
    z.setSpacing(10)
    lb = QLabel(titel)
    lb.setStyleSheet(stil)
    lb.setFixedWidth(breit + 4)
    lb.setMinimumHeight(32)
    if tipp:
        lb.setToolTip(tipp)
    z.addWidget(lb)
    if hilfe is not None:
        z.addWidget(hilfe)
    if laden is not None:
        laden.setMinimumWidth(150)
        laden.setFixedHeight(32)
        z.addWidget(laden)
    return z


def paar(layout, links, rechts):
    """Zwei kurze Haken nebeneinander, beide auf derselben Spalte."""
    z = QHBoxLayout()
    z.setSpacing(8)
    for w in (links, rechts):
        w.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        z.addWidget(w, 1)
    layout.addLayout(z)


def felder(layout, *zeilen, umbruch=False):
    """Felder einer Karte: Name darueber, volle Breite. Eine Zeile ist
    `(Name, Widget)` oder eine Liste von zweien nebeneinander. `umbruch`:
    lange Namen brechen um, statt abgeschnitten zu werden (emm1687).
    -> {Widget: Beschriftung}"""
    aus = {}
    g = QGridLayout()
    g.setContentsMargins(0, 0, 0, 0)
    g.setHorizontalSpacing(8)
    g.setVerticalSpacing(2)
    g.setColumnStretch(0, 1)
    g.setColumnStretch(1, 1)
    r = 0
    for z in zeilen:
        paare = z if isinstance(z, list) else [z]
        for c, (name, w) in enumerate(paare):
            lb = QLabel(name)
            lb.setObjectName("Muted")
            lb.setIndent(0)
            lb.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            if umbruch:
                lb.setWordWrap(True)
                lb.setAlignment(Qt.AlignLeft | Qt.AlignBottom)
                lb.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Minimum)
            w.setMinimumWidth(60)
            w.setMaximumWidth(16777215)
            w.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            if isinstance(w, QComboBox):
                w.setSizeAdjustPolicy(
                    QComboBox.AdjustToMinimumContentsLengthWithIcon)
                w.setMinimumContentsLength(4)
            if not name:
                lb.hide()
            br = 2 if len(paare) == 1 else 1
            g.addWidget(lb, r, c, 1, br)
            g.addWidget(w, r + 1, c, 1, br)
            aus[w] = lb
        g.setRowMinimumHeight(r + 2, 5)
        r += 3
    layout.addLayout(g)
    return aus


def karten_titel(text):
    """Die Ueberschrift einer Karte - ueberall gleich."""
    lb = QLabel(str(text).upper())
    lb.setStyleSheet(f"font-size:{theme.FS_BASE}; font-weight:800; letter-spacing:1px; "
                     f"color:{theme.AMBER}; padding-top:2px;")
    lb.setIndent(0)         # sonst 3 px weiter rechts als der Karteninhalt
    lb.setMinimumHeight(lb.sizeHint().height() + 2)   # Punkte auf dem Ü
    return lb


def voll_breit(*knoepfe):
    """Knoepfe einer Karte: volle Breite, gleiche Hoehe."""
    for b in knoepfe:
        b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        b.setFixedHeight(32)


def _stand(win, seite):
    alle = win.settings.get("seiten_spalte")
    e = alle.get(seite) if isinstance(alle, dict) else None
    return e if isinstance(e, dict) else {}


def _breite(win):
    try:
        breit = int(_stand(win, "all").get("b") or SPALTE_BREIT)
    except (TypeError, ValueError):
        breit = SPALTE_BREIT
    return max(SPALTE_MIN, min(SPALTE_MAX, breit))


def _merken(win, seite, **neu):
    from .. import config
    alle = win.settings.get("seiten_spalte")
    alle = dict(alle) if isinstance(alle, dict) else {}
    alle[seite] = {**_stand(win, seite), **neu}
    win.settings["seiten_spalte"] = alle
    config.save_settings_async(win.settings)


def _spalten_dazu(zeile, spalten):
    """Das kleine Dropdown "welche Spalten zeigt die Liste" neben der Suche
    (emm1710 Handels-Reiter, emm1715 Portfolio und My blueprints)."""
    if spalten is None:
        return
    # nur Symbol und Pfeil: in der schmalen Spalte (300 px) bliebe vom
    # Suchfeld sonst nur "Sear..." - der Name steht im Tooltip
    from .sci_knopf import sci
    spalten.setAccessibleName(spalten.text())
    spalten.setToolTip(spalten.text() + "\n" + spalten.toolTip())
    spalten.setText("")
    spalten.setFixedSize(58, 32)
    spalten.setCursor(Qt.PointingHandCursor)
    sci(spalten, "CYAN", "klein")
    zeile.addWidget(spalten)


def mittig_rollen(paket, breit):
    """Rollflaeche, in der `paket` MITTIG steht und nie breiter als `breit`
    wird (emm1850). Nutzer 29.12.2026: "Diese Karten die fix sein koennen so
    machen das sie mittig angeordnet sind in MoMa ... aber die karte wird
    nicht breiter als noetig. kleiner kann sie werden ... Structures Tab ist
    da das richtige Beispiel". EINE Stelle fuer Structures, Characters und
    My build plans."""
    roll = QScrollArea()
    roll.setWidgetResizable(True)
    roll.setFrameShape(QScrollArea.NoFrame)
    roll.setWidget(mittig(paket, breit))
    return roll


def mittig(paket, breit):
    """`paket` mittig und hoechstens `breit` breit (ohne Rollflaeche)."""
    paket.setMaximumWidth(breit)
    innen = QWidget()
    mitte = QHBoxLayout(innen)
    mitte.setContentsMargins(0, 0, 0, 0)
    mitte.addStretch(1)
    mitte.addWidget(paket, 1000)
    mitte.addStretch(1)
    return innen


class _ListeMittig(QObject):
    """Haelt die Liste einer Seite schmal genug und mittig (emm1860). Nutzer
    29.12.2026: "danach ist es unnoetig die buttons weiter auseinander zu
    ziehen lassen ... mittig angeordnet ... kleiner kann sie werden". Die
    Zeile darueber beginnt immer an der linken Kante der Liste."""

    def __init__(self, links, aussen, zeile, breit, rand):
        super().__init__(links)
        self._teile = (links, aussen, zeile, breit, rand)
        self._zu = 0
        links.installEventFilter(self)

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.Resize:
            self.stellen()
        return False

    def stellen(self, zu=None):
        links, aussen, zeile, breit, rand = self._teile
        if zu is not None:
            self._zu = zu
        frei = max(0, links.width() - self._zu - breit)
        aussen.setContentsMargins(frei // 2, 0, self._zu + frei - frei // 2, 0)
        zeile.setContentsMargins(frei // 2, 0, rand, 0)


def seite_aufbauen(win, root, seite, zeile, suche=None, hilfe=None,
                   spalten=None, breit=None):
    """Eine Listen-Seite zweiteilen.

    `zeile` ist die oberste Zeile (Auswahl, "?", Laden); hier kommen rechts
    die Suche und der Knopf fuer die Spalte dazu. -> (Layout links,
    SeitenSpalte, Splitter)

    ZWISCHEN DIESER ZEILE UND DER LISTE STEHT NICHTS (emm1680): jeder Satz
    dort schob Liste und Karten nach unten, und beim Seitenwechsel sprang
    alles. Hinweise und Summen gehoeren in die erste Karte
    (`SeitenSpalte.wichtig`).

    `zeile=None` (Handels-Reiter, emm1689; alle Industry-
    Seiten, emm1770): links steht NUR die Liste, sie
    beginnt ganz oben. Suche, `spalten` (welche Spalten die Liste zeigt),
    `hilfe` und der Knopf fuer die Spalte stehen ueber den Karten (emm1710,
    Nutzer 27.12.2026: "Suchleiste bisschen kleiner machen und dazwischen son
    kleines Dropdown für die Columen auswahl"). Eingeklappt bleibt rechts ein
    schmaler Streifen mit dem Knopf.

    `breit` (emm1860): die Liste wird nie breiter und steht dann mittig.
    """
    rechts = zeile is None
    if rechts:
        zeile = QHBoxLayout()
        zeile.setSpacing(8)
        if suche is None:                # Scanner (emm1770)
            zeile.addStretch(1)
        else:
            suche.setMinimumWidth(80)
            suche.setMaximumWidth(16777215)
            zeile.addWidget(suche, 1)
        _spalten_dazu(zeile, spalten)
        if hilfe is not None:            # Characters hat keine Tour
            zeile.addWidget(hilfe)
    else:
        zeile.addStretch(1)
        if suche is not None:            # Seiten ohne Suche (emm1683)
            # im kleinen Fenster gibt sie zuerst nach - sonst lag das "?"
            # halb auf der Auswahl daneben (gemessen bei 1100 px)
            suche.setMinimumWidth(100)
            suche.setMaximumWidth(SUCHE_BREIT)
            zeile.addWidget(suche, 1000)
        _spalten_dazu(zeile, spalten)
    auf = QPushButton()
    auf.setIcon(icons.icon("panel"))
    auf.setIconSize(QSize(18, 18))
    auf.setFixedSize(34, 32)
    auf.setCheckable(True)
    auf.setCursor(Qt.PointingHandCursor)
    auf.setToolTip(t("Shows or hides the column on the right. Hidden, the "
                     "list uses the whole width."))
    auf.setStyleSheet(
        f"QPushButton{{padding:0; border:1px solid {theme.BORDER}; "
        f"border-radius:{theme.RAD}; background:transparent;}}"
        f"QPushButton:hover{{border-color:{theme.CYAN};}}"
        f"QPushButton:checked{{background:{theme.PANEL};}}")
    zeile.addWidget(auf)
    # Der rechte Seitenrand gehoert der Spalte (dort liegt ihr Rollbalken).
    _l, _o, rand, _u = root.getContentsMargins()
    root.setContentsMargins(_l, _o, 0, _u)
    if not rechts:
        zeile.setContentsMargins(0, 0, rand, 0)
        root.addLayout(zeile)

    links = QWidget()
    # Die Spalte steht auf JEDER Seite an derselben Stelle: ohne diese Grenze
    # schoben breite Kacheln sie bei kleinem Fenster nach rechts (emm1683).
    links.setMinimumWidth(360)
    aussen = QVBoxLayout(links)
    aussen.setContentsMargins(0, 0, 0, 0)
    aussen.setSpacing(7)
    lv = QVBoxLayout()
    lv.setSpacing(7)
    aussen.addLayout(lv, 1)
    unten = QVBoxLayout()
    unten.setSpacing(3)
    aussen.addLayout(unten)
    spalte = SeitenSpalte(win, rand)
    spalte._unten = unten
    split = QSplitter(Qt.Horizontal)
    split.setChildrenCollapsible(False)
    split.setHandleWidth(8)
    split.addWidget(links)
    split.addWidget(spalte)
    # Wird das Fenster breiter, gewinnt die Liste.
    split.setStretchFactor(0, 1)
    split.setStretchFactor(1, 0)
    split.setSizes([10000, rand + _breite(win)])
    streifen = None
    if rechts:
        spalte.oben_fest().addLayout(zeile)
        streifen = QWidget()
        sv = QVBoxLayout(streifen)
        sv.setContentsMargins(8, 0, rand, 0)
        sv.addStretch(1)
        reihe = QHBoxLayout()
        reihe.setSpacing(0)
        reihe.addWidget(split, 1)
        reihe.addWidget(streifen)
        root.addLayout(reihe, 1)
    else:
        root.addWidget(split, 1)

    mitte1860 = (_ListeMittig(links, aussen, zeile, breit, rand)
              if breit and not rechts else None)
    offen = not bool(_stand(win, seite).get("zu"))
    auf.setChecked(offen)

    def _zeigen(an):
        spalte.setVisible(an)
        if rechts:
            streifen.setVisible(not an)
            (zeile.addWidget if an else
             lambda w: streifen.layout().insertWidget(0, w))(auf)
        elif mitte1860 is not None:
            mitte1860.stellen(0 if an else rand)
        else:
            aussen.setContentsMargins(0, 0, 0 if an else rand, 0)
        spalte._umhaengen(an)

    def _klappen(an):
        _zeigen(an)
        _merken(win, seite, zu=not an)
    auf.toggled.connect(_klappen)
    spalte.knopf = auf
    _zeigen(offen)

    # Beim Ziehen kommen viele Meldungen - gespeichert wird einmal danach.
    uhr = QTimer(split)
    uhr.setSingleShot(True)
    uhr.setInterval(600)
    uhr.timeout.connect(lambda: _merken(win, "all", b=spalte.width() - rand))
    split.splitterMoved.connect(lambda *_a: uhr.start())
    return lv, spalte, split


def zahl_zeile(titel):
    """Kennzahl in EINER Zeile: Titel links, Zahl rechts -> (Zeile, Zahl)."""
    w = QWidget()
    h = QHBoxLayout(w)
    h.setContentsMargins(0, 0, 0, 0)
    lb = QLabel(titel)
    lb.setObjectName("Muted")
    h.addWidget(lb, 1)
    from .bewegung import Zahl
    z = Zahl("\u2013")
    z.setStyleSheet(f"font-size:{theme.FS_KPI}; font-weight:800;")
    h.addWidget(z)
    return w, z


class _NameHalter(QObject):
    """Siehe `name_breite_halten`."""

    KLEINSTE = 60            # Bild und ein paar Buchstaben bleiben immer

    def __init__(self, tabelle, spalte, mindest):
        super().__init__(tabelle)
        self._t, self._s, self._m = tabelle, spalte, mindest
        self._laeuft = self._zieht = False
        # selbst gezogene Breite, 0 = keine (gemerkt in `ui_name_breite`)
        self.wunsch = 0
        kopf = tabelle.horizontalHeader()
        # gemerkt, nicht gefragt: beim Schliessen kommen noch Ereignisse der
        # Kopfzeile, wenn die Tabelle schon weg ist (von b162 gefangen)
        self._flaeche = tabelle.viewport()
        self._flaeche.installEventFilter(self)
        kopf.viewport().installEventFilter(self)
        kopf.sectionResized.connect(self._geaendert)

    def eventFilter(self, obj, ev):
        art = ev.type()
        if obj is self._flaeche:
            if art == QEvent.Resize:
                self.pruefen()
        elif art in (QEvent.MouseButtonPress, QEvent.MouseButtonDblClick):
            self._zieht = True
        elif art == QEvent.MouseButtonRelease:
            self._zieht = False
            QTimer.singleShot(0, self, self.pruefen)
        return False

    def _geaendert(self, i, _alt, neu):
        if self._laeuft:
            return
        if i != self._s:
            if not self._zieht:             # sonst erst beim Loslassen
                self.pruefen()
        elif self._zieht:
            # VON HAND GEZOGEN (oder Doppelklick auf die Trennlinie = so
            # breit wie der laengste Name): das gilt ab jetzt.
            self.wunsch = int(neu)

    def pruefen(self):
        if self._laeuft or self._zieht:
            return
        self._laeuft = True
        try:
            h = self._t.horizontalHeader()
            rest = self._t.viewport().width() - sum(
                h.sectionSize(i) for i in range(h.count())
                if i != self._s and not h.isSectionHidden(i))
            if h.sectionResizeMode(self._s) != QHeaderView.Interactive:
                h.setSectionResizeMode(self._s, QHeaderView.Interactive)
            soll = max(self.KLEINSTE, self.wunsch) if self.wunsch \
                else max(self._m, rest)
            if h.sectionSize(self._s) != soll:
                h.resizeSection(self._s, soll)
        finally:
            self._laeuft = False


def name_breite_halten(tabelle, spalte=0, mindest=170):
    """Die Namens-Spalte fuellt den freien Platz und wird NIE schmaler als
    `mindest`: reicht der Platz nicht, rollt die Tabelle seitwaerts. Eine
    Liste ohne Item-Namen ist keine Liste (gemessen bei 1366x768: der Name
    hatte 18 px).

    SIE LAESST SICH BREITER ZIEHEN (emm1724). NUTZER 27.12.2026 zu Regional
    Trading: "ausserdem laesst sich die Item spalte nicht breiter ziehen,
    somit sehe ich nicht die vollen Item Namen". Vorher stand sie auf Fixed
    (kein Platz) oder Stretch (Platz) - beides laesst Qt nicht ziehen.
    WER ZIEHT, GEWINNT, auch schmaler (emm1727, Nutzer: "in keinen fenstern
    kann ich die Item Column groesser oder kleiner ziehen"); ohne eigene
    Breite gilt wie bisher das Groessere von `mindest` und freiem Platz."""
    halter = _NameHalter(tabelle, spalte, mindest)
    tabelle._name_halter = halter
    halter.pruefen()
    return halter


def spalte_von(widget):
    """Die `SeitenSpalte`, in der `widget` steckt, sonst None."""
    p = widget.parentWidget()
    while p is not None and not isinstance(p, SeitenSpalte):
        p = p.parentWidget()
    return p


def in_spalte_zeigen(widget):
    """Steckt `widget` in einer `SeitenSpalte`: aufklappen und hinrollen
    (Hilfe-Tour - sie zeigte sonst auf etwas Unsichtbares)."""
    p = spalte_von(widget)
    if p is None:
        # (emm1694) die rechte Spalte des Bauplan-Fensters
        p = widget.parentWidget()
        while p is not None and not hasattr(p, "_rand"):
            p = p.parentWidget()
        if p is None:
            return False
    elif p.isHidden():
        p.knopf.setChecked(True)
    k = widget                           # zugeklappte Karte (emm1683)
    while k is not None and k is not p:
        if isinstance(k, HoloKarte):
            k.aufklappen()
        k = k.parentWidget()
    p.ensureWidgetVisible(widget, 0, 20)
    if widget.height() > p.viewport().height() and p.widget() is not None:
        # HOEHER ALS DER SICHTBARE TEIL (emm1697, gemessen im 1000er
        # Bauplan-Fenster: "Build or buy?" 803 px in 148 px - die Karte war
        # danach ganz weg): dann beginnt die Ansicht an ihrem Titel.
        p.verticalScrollBar().setValue(
            widget.mapTo(p.widget(), QPoint(0, 0)).y())
    return True


class DealZeile(QPushButton):
    """Eine Zeile der Karte "Best deals per day": links das Item, rechts die
    Zahl (sie zaehlt hoch). Ein Klick fuehrt zum Deal in der Liste."""

    def __init__(self):
        super().__init__()
        from .bewegung import Zahl
        self._name = ""
        self.ziel = None
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(42)
        self.setStyleSheet(
            f"QPushButton{{border:1px solid transparent; background:transparent;"
            f" border-radius:{theme.RAD_GROSS}; padding:0;}}"
            f"QPushButton:hover{{border-color:{theme.CYAN};"
            f" background:{theme.CYAN_FILL};}}")
        h = QHBoxLayout(self)
        h.setContentsMargins(4, 0, 4, 0)
        h.setSpacing(8)
        self.name_lb, self.zahl_lb = QLabel(""), Zahl("")
        self.name_lb.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.zahl_lb.setStyleSheet(f"color:{theme.GREEN}; font-weight:700;")
        # WARUM DIESER DEAL (emm1691): Handelbarkeit, Volumen und Marge
        # stehen klein unter dem Namen - die Zahl allein sagt es nicht.
        self._info, self.info_lb = "", QLabel("")
        self.info_lb.setObjectName("Muted")
        self.info_lb.setStyleSheet(f"font-size:{theme.FS_SMALL};")
        self.info_lb.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        for lb in (self.name_lb, self.zahl_lb, self.info_lb):
            lb.setAttribute(Qt.WA_TransparentForMouseEvents)
        links = QVBoxLayout()
        links.setContentsMargins(0, 2, 0, 2)
        links.setSpacing(0)
        links.addWidget(self.name_lb)
        links.addWidget(self.info_lb)
        h.addLayout(links, 1)
        h.addWidget(self.zahl_lb)

    def zeigen(self, name, zahl, ziel, info=""):
        self._name, self.ziel, self._info = str(name), ziel, info
        self.zahl_lb.setText(zahl)
        self.setAccessibleName(f"{name} {zahl} {info}")
        self.setToolTip(t("{name}\nClick: shows this deal in the list.")
                        .format(name=name) + ("\n" + info if info else ""))
        self._kuerzen()

    def _kuerzen(self):
        for lb, text in ((self.name_lb, self._name),
                         (self.info_lb, self._info)):
            lb.setText(lb.fontMetrics().elidedText(
                text, Qt.ElideRight, max(10, lb.width())))

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        QTimer.singleShot(0, self, self._kuerzen)


class AufklappZeile(QFrame):
    """Eine Zeile, die sich mit einem Klick (irgendwo auf der Zeile) oeffnet
    (emm1736, Market stats). `reihe` nimmt den Inhalt der Zeile, danach
    `fertig()`. `bauen()` -> Widgets fuer darunter, erst beim ersten
    Aufklappen gerufen. `gemerkt(offen)` nach jedem Klick."""

    def __init__(self, bauen, gemerkt=None):
        super().__init__()
        self.setObjectName("AufklappZeile")
        self.setStyleSheet(
            f"QFrame#AufklappZeile{{background:{theme.PANEL}; border:none; "
            f"border-bottom:1px solid {theme.BORDER};}}")
        self._bauen, self._gemerkt = bauen, None
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        k = self.kopf = QPushButton()
        k.setCheckable(True)
        k.setCursor(Qt.PointingHandCursor)
        k.setFixedHeight(40)
        k.setStyleSheet(
            f"QPushButton{{background:transparent; border:none; padding:0;}}"
            f"QPushButton:hover{{background:{theme.CYAN_FILL};}}")
        self.reihe = QHBoxLayout(k)
        self.reihe.setContentsMargins(12, 0, 14, 0)
        self.reihe.setSpacing(12)
        self._pfeil = QLabel()
        self._pfeil.setFixedWidth(16)
        self.reihe.addWidget(self._pfeil)
        self.koerper = QWidget()
        self._kv = QVBoxLayout(self.koerper)
        self._kv.setContentsMargins(50, 2, 14, 10)
        self._kv.setSpacing(4)
        self.koerper.hide()
        v.addWidget(k)
        v.addWidget(self.koerper)
        self._zeigen(False)
        self._gemerkt = gemerkt         # erst ab jetzt: sonst hiesse schon
        k.toggled.connect(self._zeigen)  # das Bauen "zugeklappt"

    def fertig(self, name):
        self.kopf.setAccessibleName(name)
        # ein Knopf fragt sein Layout nicht nach dem Platz
        self.kopf.setMinimumWidth(self.reihe.minimumSize().width())

    def _zeigen(self, an):
        self._pfeil.setPixmap(icons.klapp_pixmap(an))
        if an and self._bauen is not None:
            bauen, self._bauen = self._bauen, None
            for w in bauen():
                self._kv.addWidget(w)
        self.koerper.setVisible(an)
        if self._gemerkt is not None:
            self._gemerkt(an)


def zeile_blinken(tabelle, zeile_von, mal=4):
    """Eine Zeile blinkt kurz in Amber. Ein Rahmen UEBER der Liste, der jeden
    Klick durchlaesst - die Zellen selbst bleiben unberuehrt. `zeile_von()`
    sagt bei jedem Takt neu, wo die Zeile steht (Sortieren, Rollen)."""
    for alt in tabelle.viewport().findChildren(QFrame, "ZeilenBlink"):
        alt.hide()
        alt.deleteLater()
    f = QFrame(tabelle.viewport())
    f.setObjectName("ZeilenBlink")
    f.setAttribute(Qt.WA_TransparentForMouseEvents)
    c = QColor(theme.AMBER)
    f.setStyleSheet(f"QFrame#ZeilenBlink{{border:2px solid {theme.AMBER}; "
                    f"background:rgba({c.red()},{c.green()},{c.blue()},70);}}")
    stand = {"n": 0}
    uhr = QTimer(f)

    def takt():
        r = zeile_von()
        if r is None or stand["n"] >= 2 * mal:
            uhr.stop()
            f.hide()
            f.deleteLater()
            return
        q = tabelle.visualRect(tabelle.model().index(r, 0))
        f.setGeometry(0, q.y(), tabelle.viewport().width(), q.height())
        f.setVisible(stand["n"] % 2 == 0)
        f.raise_()
        stand["n"] += 1
    uhr.timeout.connect(takt)
    takt()
    uhr.start(200)
    return f
