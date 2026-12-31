"""DER AUFBAU DES BAUPLAN-FENSTERS (emm1694).

NUTZER 26.12.2026, nach vier gezeichneten Entwuerfen: "alles gleich aussieht
und uebersichtlich aber es soll auch cool und scifi aussehen", "aussenrum auch
wieder dunkel so wie im Main MoMa", "vielleicht verteilen wir doch noch paar
karten oben druch um auf der Rechten seite etwas platz zu sparen ... etwas zur
uebersicht was man nicht staendig klicken muss", "achte darauf das die Trasport
karte genau die ecken trifft der darunterliegenden karte":

    oben    was man LIEST: Kosten, Gewinn, Marge, Bauzeit, Checkliste, Transport
    links   Reiter und Liste, darunter Bestandszeile und "Details"
    rechts  was man BEDIENT: Speichern ... immer sichtbar, darunter die
            Karten des offenen Reiters (rollen)

ES ENTSTEHT NICHTS NEUES. `open_build_detail` baut jedes Teil wie bisher (samt
Rechnung, Sperren, Tooltips); hier wird es nur UMGEHAENGT. Die Breite der
rechten Spalte steht an EINER Stelle (`BauplanSeite.breite_setzen`) und gilt
fuer die Transport-Karte und alles darunter - deshalb liegen die Ecken genau
uebereinander.
"""

from PySide6.QtCore import QEvent, QObject, QSize, Qt, QTimer
from PySide6.QtGui import QFontMetricsF
from PySide6.QtWidgets import (QAbstractSpinBox, QFrame,
                               QGridLayout, QHBoxLayout, QLabel, QPushButton,
                               QScrollArea, QSizePolicy, QStackedWidget,
                               QVBoxLayout, QWidget)

from . import theme
from .cockpit import HoloKarte, WabenRahmen
from .layout_schutz import inhalt
from .sci_knopf import SciHaut, in_liste, sci
from .tooltips import ohne_regel

MAX = 16777215


class PlanGrund(WabenRahmen):
    """Der dunkle Waben-Grund unter dem ganzen Fenster. Er belebt NICHT
    jeden Knopf darauf: in der Mitte wird gearbeitet, dort bleibt es ruhig."""

    def enterEvent(self, ev):
        QFrame.enterEvent(self, ev)


class TitelKarte(HoloKarte):
    """Eine Karte, deren Titel ein vorhandenes Label vorgibt. Zu lang ->
    mit Auslassung; der volle Titel steht im Tooltip des Inhalts."""

    def __init__(self, titel_von, amber=False, mindest=0):
        self._titel_von = titel_von
        super().__init__(titel_von() or "-", amber=amber)
        self.setMinimumWidth(mindest)
        self._titel_neu()

    titel_max = 300                     # breiter wird keine Karte deswegen

    def minimumSizeHint(self):
        """Der Titel gehoert ganz auf die Karte."""
        g = super().minimumSizeHint()
        fm = QFontMetricsF(self._schrift())
        w = int(fm.horizontalAdvance(str(self._titel_von() or "").upper())) + 64
        return QSize(max(g.width(), min(w, self.titel_max)), g.height())

    def sizeHint(self):
        return super().sizeHint().expandedTo(self.minimumSizeHint())

    def _titel_neu(self):
        voll = str(self._titel_von() or "").upper()
        fm = QFontMetricsF(self._schrift())
        kurz = fm.elidedText(voll, Qt.ElideRight, max(20, self.width() - 60))
        if kurz != self.titel:
            self.titel = kurz
            self._grund = None
            self.updateGeometry()
            return True
        return False

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._titel_neu()

    def paintEvent(self, ev):
        if self._titel_neu():
            self.update()               # ganz, nicht nur das Stueck von eben
        super().paintEvent(ev)


def _eigen(css):
    """Hat der Knopf einen eigenen Stil mit Farbe, Grund oder Rahmen?"""
    return any(w in css for w in ("color", "background", "border"))


class RollRand(QObject):
    """Haelt rechts neben den Karten den Platz der Bildlaufleiste frei - ob
    sie da ist oder nicht. Sonst sprangen die Karten um ihre Breite, und ihre
    Kante laege nicht mehr unter der Transport-Karte."""

    def __init__(self, roll, platz):
        super().__init__(roll)
        self._roll, self._platz = roll, platz
        roll.viewport().installEventFilter(self)
        self.legen()

    def legen(self):
        innen = self._roll.widget()
        lay = innen.layout() if innen is not None else None
        if lay is None:
            return
        leiste = max(0, self._roll.width() - self._roll.viewport().width())
        m = lay.contentsMargins()
        rand = max(0, self._platz - leiste)
        if m.right() != rand or m.left():
            lay.setContentsMargins(0, m.top(), rand, m.bottom())

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.Resize:
            self.legen()
        return False


def rollen_stil():
    """Stil der Rollflaechen rechts - fuer alle Reiter derselbe."""
    return ("QScrollArea, QScrollArea>QWidget>QWidget"
            "{background:transparent;} "
            f"QScrollBar:vertical{{width:{BauplanSeite.LEISTE}px;}}")


def holo_aus_klappe(klappe, eltern=None):
    """Eine Karte aus `_collapsible` in eine HoloKarte setzen. IHR Kopf-Knopf
    bleibt der Schalter (Tour, Checkliste und Tests finden ihn weiter am
    Text), er liegt jetzt unsichtbar ueber dem gemalten Titel."""
    kopf = klappe._klapp_kopf
    karte = HoloKarte(klappe._klapp_titel.strip())
    if eltern is not None:               # s. `BauplanSeite._bauen`
        karte.setParent(eltern)
    klappe.layout().removeWidget(kopf)
    kopf.setParent(karte)
    # der Text bleibt am Knopf, gemalt wird er von der Karte
    kopf.setStyleSheet("QPushButton{background:transparent; border:none; "
                       "padding:0; color:transparent;}")
    kopf.setIconSize(QSize(0, 0))
    kopf.setFocusPolicy(Qt.NoFocus)
    kopf._regung = False                 # nicht beleben, da ist nichts zu sehen
    karte._klapp = kopf
    karte._nur_zeigen = False
    karte.koerper = klappe
    karte.inhalt.addWidget(klappe)

    def stellen(an):
        karte.inhalt.setContentsMargins(12, karte.KOPF + 3, 12, 12 if an else 0)
        karte._grund = None
        karte.update()
    kopf.toggled.connect(stellen)
    stellen(kopf.isChecked())
    kopf.show()
    return karte


class BauplanSeite(QObject):
    """Haelt das Geruest eines offenen Bauplan-Fensters zusammen."""

    BREIT = 510                         # rechte Spalte (Multi-Hub braucht das)
    BASIS = 440                         # ... im mittleren Fenster
    BASIS_SCHMAL = 380                  # ... im kleinen Fenster
    SCHMAL_UNTER = 1300
    GLEICH_AB = 1500                    # ab hier auf allen Reitern gleich breit
    LEISTE = 10                         # Platz der Bildlaufleiste
    LUECKE = 8
    # (emm1704, Nutzer 26.12.2026 mit Bild: "abstand zwischen Build Cost
    # karten und Tabs bitte oben und unten gleich machen") - der gemalte Tab
    # laesst in seinem Feld oben 1,5 px frei und unten 6,5; mit 5 px darueber
    # sind es auf beiden Seiten 6,5. Die Seiten selbst beginnen ohne Rand.
    UEBER_TABS = 5
    HOECHSTENS = 720                    # wie SCHED_SEITE_MAX

    def __init__(self, mw, dlg, teile):
        super().__init__(dlg)
        self.mw, self.dlg, self.t = mw, dlg, teile
        self._lage = None
        self._soll = self.BASIS
        self.seiten = {}                # Reiter-Widget -> Seite rechts
        self.rollen = {}                # Seite -> ihr Rollbereich
        self._bauen()
        dlg.installEventFilter(self)
        self.tabs.currentChanged.connect(lambda _i: self._reiter())
        self._reiter()

    # ---- Bau ----------------------------------------------------------
    def _bauen(self):
        """JEDES TEIL WIRD HOECHSTENS EINMAL UMGEHAENGT (emm1780). Wechselt
        ein Element seine Eltern, rechnet Qt den Stil fuer ALLES darin neu.
        GEMESSEN an seinem Plan: 3,2 von 8,5 s beim Oeffnen, die Haelfte
        davon allein, weil die Reiter samt Inhalt in ein Zwischen-Element
        `links` umzogen. Darum ist die linke Haelfte jetzt eine blosse
        Anordnung im Fenster, und rechts entsteht jedes Element schon dort,
        wo es bleibt."""
        t, v = self.t, self.t["v"]
        self.tabs = t["tabs"]
        v.setContentsMargins(14, 8, 14 - self.LEISTE, 8)
        v.setSpacing(self.LUECKE)
        self._kopf_bauen()
        self._rechts_bauen()
        body = t["body"]
        body.setSpacing(self.LUECKE)
        body.removeWidget(self.tabs)
        self._links_v = QVBoxLayout()
        body.addLayout(self._links_v, 1)
        self._links_bauen()
        body.addWidget(self.rechts)
        self._links_v.insertWidget(2, self.tabs, 1)
        self._altes_weg()
        v.insertWidget(0, self.kopf)
        # "Details" unter der LISTE, nicht unter dem ganzen Fenster (emm1697,
        # Nutzer 26.12.2026 mit Bild: "multi hub ist deswegen abgeschnitten
        # wenn details offen ist"): die rechte Spalte behaelt ihre Hoehe.
        self._details_links = None
        self._details_legen(True)
        self.mw._bd_details_toggle.toggled.connect(lambda _an: self.legen())
        self._knoepfe()
        self._nachlegen = QTimer(self, singleShot=True, interval=0)
        self._nachlegen.timeout.connect(self.legen)
        self.zahlen.installEventFilter(self)

    def _altes_weg(self):
        """Die leeren Rahmen von frueher. Versteckt statt geloescht: in ihnen
        liegen Labels, die `rebuild()` weiter beschriftet."""
        v = self.t["v"]
        for w in (self.t["endp_card"], self.t["hdr_w"],
                  getattr(self.mw, "_bd_ende_karte_einzel", None),
                  self._alte_multi):
            if w is not None:
                v.removeWidget(w)
                w.setParent(self.dlg)
                w.hide()
        self.mw._bd_ende_karte_einzel = None

    def _zahl_karte(self, val, amber=False):
        """Aus einer Kennzahl-Box eine Karte - die Box bleibt drin (Tooltips
        und Klick haengen an ihr), nur Rahmen und Titel malt die Karte."""
        chip = val.chip
        k = TitelKarte(lambda: val.cap_lbl.text(), amber=amber)
        chip.setStyleSheet("QFrame{background:transparent; border:none;}")
        chip.setMinimumWidth(0)
        chip.layout().setContentsMargins(0, 0, 0, 0)
        chip._schein.hide()                       # die Karte hat Winkel
        val.cap_lbl.hide()
        k.inhalt.setContentsMargins(12, k.KOPF + 2, 12, 8)
        k.inhalt.addStretch(1)
        k.inhalt.addWidget(chip)
        k.inhalt.addStretch(1)
        val.karte = k
        chip.show()
        return k

    def _kopf_bauen(self):
        """Zwei Plaetze fuer die Uebersicht: `kopf_links` ueber der Liste
        (breites Fenster) und `kopf` ueber die ganze Breite (kleines Fenster,
        dort nur die Zahlen). Die Transport-Karte steht seit emm1697 oben in
        der rechten Spalte: sie traegt jetzt die Frachtfelder und ist hoeher
        als die Zahlen links."""
        t, mw = self.t, self.mw
        self.kopf = QWidget()
        self._kopf_h = QHBoxLayout(self.kopf)
        self._kopf_h.setContentsMargins(0, 0, self.LEISTE, 0)
        self.kopf_links = QWidget()
        self._kopf_g = QGridLayout(self.kopf_links)
        self._kopf_g.setContentsMargins(0, 0, 0, self.UEBER_TABS)
        self._kopf_g.setSpacing(self.LUECKE)
        self.zahlen = QWidget()
        # lieber eine Karte enger als die Spalten verschoben
        self.zahlen.setMinimumWidth(1)
        h = QHBoxLayout(self.zahlen)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(self.LUECKE)
        kosten, gewinn, marge, zeit = t["karten"]
        for val, dehnen in ((kosten, 5), (gewinn, 5), (marge, 2), (zeit, 3)):
            h.addWidget(self._zahl_karte(val, amber=val is gewinn), dehnen)
        # Sell | Buy UNTER die Kosten statt neben den Titel
        pille = mw._bd_buy_btns[0].parentWidget()
        kosten.cap_row.removeWidget(pille)
        reihe = QHBoxLayout()
        reihe.setContentsMargins(0, 3, 0, 0)
        reihe.addWidget(pille)
        reihe.addStretch(1)
        kosten.chip.layout().addLayout(reihe)
        # "BUILD TIME" IST EIN KNOPF: Klick auf die GANZE Karte, und unter
        # der Maus wird sie amber. KOSTEN UND GEWINN AUCH (emm1777, Nutzer
        # 28.12.2026: "Ich haette gerne dass man da draufklicken kann dann
        # kommt ein Fenster wo man die Baupreise der Einzelnen Endprodukte
        # sieht ... Dasselbe fuer den Profit Button").
        for val, tun in ((zeit, lambda: mw._bd_bauzeit_fenster()),
                         (kosten, lambda: mw._bd_je_stueck_fenster("cost")),
                         (gewinn, lambda: mw._bd_je_stueck_fenster("profit"))):
            zk = val.karte
            zk.setCursor(Qt.PointingHandCursor)
            zk.mousePressEvent = (
                lambda ev, f=tun: f() if ev.button() == Qt.LeftButton else None)
            zk._knopf = _AmberUnterMaus(zk)
        pille.setCursor(Qt.ArrowCursor)
        pille.mousePressEvent = lambda ev: ev.accept()   # knapp daneben
        kosten.karte.setToolTip(t["tip_kosten"])
        gewinn.karte.setToolTip(t["tip_gewinn"])
        # Checkliste: dieselbe Karte, der Rahmen kommt von der HoloKarte
        cl = mw._bd_cl_karte
        cl.setStyleSheet("QFrame#ChecklistCard{background:transparent; "
                         "border:none;}")
        zaehl = mw._bd_cl_zaehl
        kopf = inhalt(zaehl.parentWidget().layout())[0][1]
        titel = inhalt(kopf)[0][0]
        titel.hide()
        zaehl.hide()
        cl.layout().setContentsMargins(0, 0, 0, 0)
        # amber: der Weg durch die Reiter (emm1753)
        self.liste = TitelKarte(lambda: f"{titel.text()}  {zaehl.text()}",
                                amber=True)
        self.liste.setMinimumWidth(1)             # sie gibt nach, s. zahlen
        self.liste.inhalt.setContentsMargins(8, self.liste.KOPF + 1, 8, 6)
        self.liste.inhalt.addWidget(cl)
        self.liste.inhalt.addStretch(1)
        self._cl_gitter = inhalt(cl.layout())[1][1]
        self._cl_gitter.setHorizontalSpacing(8)
        cl.show()
        # TRANSPORT MIT DEN FRACHTKOSTEN (emm1697, Nutzer 26.12.2026: "nimm
        # doch die Frachtkosten wirklich oben rechts rein, dann muss der
        # knopf nicht extra details Tab aufklappen dafuer"). Kein Knopf und
        # keine Klappe mehr: die Felder stehen da.
        self.fracht = HoloKarte(t["titel_transport"])
        self.fracht.setMinimumWidth(0)
        self.fracht.inhalt.setContentsMargins(12, self.fracht.KOPF + 1, 12, 8)
        self.fracht.inhalt.setSpacing(6)
        tr = t["transport"]
        tr.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        tr.setMinimumWidth(0)
        tr.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.fracht.inhalt.addWidget(tr)
        self.fracht.inhalt.addWidget(t["fracht_felder"])
        self._fracht_halter = QWidget()
        q = QHBoxLayout(self._fracht_halter)
        q.setContentsMargins(0, 0, self.LEISTE, 0)
        q.addWidget(self.fracht)

    def _rechts_bauen(self):
        t = self.t
        # (emm1821) gleich im Waben-Grund, der die Anordnung traegt - aus dem
        # Fenster dorthin zog die fertige Haelfte noch einmal um (0,2 s)
        self.rechts = QWidget(t["v"].parentWidget() or self.dlg)
        rv = QVBoxLayout(self.rechts)
        rv.setContentsMargins(0, 0, 0, 0)
        rv.setSpacing(self.LUECKE)
        halter = QWidget()
        q = QHBoxLayout(halter)
        q.setContentsMargins(0, 0, self.LEISTE, 0)
        self.fest = HoloKarte(t["titel"], amber=True)
        self.fest.setMinimumWidth(0)
        q.addWidget(self.fest)
        rv.addWidget(halter)
        # erst Speichern, Reset & Co., dann Transport (emm1700, Nutzer: "das
        # gehoert fuer mich in die uebersicht abteilung")
        rv.addWidget(self._fracht_halter)
        self._fest_fuellen(self.fest.inhalt)
        self.stapel = QStackedWidget(self.rechts)
        rv.addWidget(self.stapel, 1)
        self.leer = QWidget()
        self.stapel.addWidget(self.leer)
        stil = rollen_stil()
        for reiter, seite, roll, spalte in t["seiten"]:
            spalte.setSpacing(self.LUECKE)
            self._karten_holo(spalte)
            # links wie rechts: der Reiter-Inhalt beginnt und endet genau
            # unter der Reiterleiste
            _buendig(reiter.layout())
            seite.setMinimumWidth(0)
            seite.setMaximumWidth(MAX)
            if roll is None:                      # hatte noch keine Leiste
                roll = QScrollArea(self.stapel)
                roll.setWidgetResizable(True)
                roll.setFrameShape(QFrame.NoFrame)
                roll.setStyleSheet(stil)
                roll.setWidget(seite)
                seite = roll
            elif seite is not roll and seite.layout() is not None:
                seite.layout().setContentsMargins(0, 0, 0, 0)
            roll.widget().layout().setContentsMargins(0, 0, 0, 0)
            roll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            roll.setMinimumHeight(120)
            roll.widget().setMinimumWidth(0)
            roll.widget().setMaximumWidth(MAX)
            # Die Leiste genau so breit wie der freigehaltene Platz - sonst
            # ruecken die Karten nach links, sobald sie erscheint (4 px)
            if roll.styleSheet() != stil:
                roll.setStyleSheet(stil)
            roll._rand = RollRand(roll, self.LEISTE)
            # `hide()` von frueher aufheben - WELCHE Seite zu sehen ist,
            # entscheidet der Stapel (ein `show()` hier legte alle fuenf
            # uebereinander)
            seite.setVisible(False)
            self.stapel.addWidget(seite)
            self.seiten[reiter] = seite
            self.rollen[seite] = roll

    def _karten_holo(self, spalte):
        for w, _lay in inhalt(spalte):
            if w is None or w.isHidden() or not hasattr(w, "_klapp_kopf"):
                continue
            namen = [n for n, x in self.mw.__dict__.items()
                     if x is w and n.startswith("_bd_karte_")]
            platz = spalte.indexOf(w)
            dehnung = spalte.stretch(platz)
            spalte.removeWidget(w)
            karte = holo_aus_klappe(w, w.parentWidget())
            # auf- oder zugeklappt braucht die Seite eine andere Breite
            karte._klapp.toggled.connect(
                lambda _an: QTimer.singleShot(0, self.legen))
            spalte.insertWidget(platz, karte, dehnung)
            for n in namen:                       # Tour und Checkliste
                setattr(self.mw, n, karte)

    def _reihe(self, lay, *teile):
        h = QHBoxLayout()
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(8)
        for w in teile:
            fest = isinstance(w, tuple)
            if fest:
                w = w[0]
            else:
                w.setMinimumWidth(0)
                w.setMaximumWidth(MAX)
                w.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            h.addWidget(w, 0 if fest else 1)
        lay.addLayout(h)
        return h

    def _strich(self, v):
        """Feine Linie zwischen zwei Gruppen von Knoepfen."""
        f = QFrame()
        f.setFixedHeight(1)
        f.setStyleSheet(f"background:{theme.BORDER}; border:none;")
        v.addSpacing(3)
        v.addWidget(f)
        v.addSpacing(3)

    def _fest_fuellen(self, v):
        """Alles aus der alten Leiste oben - in fester Reihenfolge. Was hier
        nicht mit Namen steht (Menge, Runs, ME/TE je nach Produkt), kommt in
        der Reihenfolge der Leiste in die Mengen-Zeilen: kein Bedienelement
        kann beim Umbau verlorengehen."""
        t, mw = self.t, self.mw
        ctrl = t["ctrl"]
        alle = [w for w, _lay in inhalt(ctrl) if w is not None]
        save, frost, reset, tools = (mw._bd_save_btn, mw._bd_frozen_btn,
                                     t["reset"], t["tools"])
        auto, ct = mw._bd_auto_plan_cb, t["ct"]
        ende = mw._bd_ende_btn
        bekannt = {save, frost, reset, tools, auto, ct}
        rest = [w for w in alle if w not in bekannt]
        v.setSpacing(6)
        self._nur_rezept = []                     # s. `je_tab`

        def kasten():
            """Ein Teil der Karte, den nur "Recipe structure" zeigt."""
            w = QWidget()
            k = QVBoxLayout(w)
            k.setContentsMargins(0, 0, 0, 0)
            k.setSpacing(6)
            self._nur_rezept.append(w)
            return w, k
        if t["held"] is not None:                 # Einzelplan: Bild und Name
            v.addWidget(t["held"])
            t["held"].setWordWrap(True)
            t["held"].show()
        me = [w for w in rest if w.property("bd_role") == "endproduct_me_te"]
        lauf = [w for w in rest if w.property("bd_role") == "runs_hint"]
        menge = [w for w in rest if w not in me and w not in lauf]

        def zeile(ws):
            return [(w,) if isinstance(w, QLabel) else w for w in ws]
        # EIN RASTER (emm1700, Nutzer 26.12.2026: "die ganzen buttons nicht
        # schoener angeordnet dass die untereinander und nebeneinander
        # gleichermassen sitzen?", dann aus drei Bildern "Knoepfe B"): jede
        # Zeile ist ganz breit oder genau halb und halb.
        self._reihe(v, save)
        self._reihe(v, frost, reset)
        self._reihe(v, ct)
        oben, ov = kasten()
        self._strich(ov)
        self._reihe(ov, auto)
        if me:
            self._reihe(ov, *zeile(me))
        v.addWidget(oben)
        self._zeile_bauen(menge + lauf, ende, tools)
        self._alte_multi = getattr(mw, "_bd_multi_karte", None)

    def _zeile_bauen(self, menge, ende, tools):
        """DIE KNOPFZEILE UNTER DER CHECKLISTE (emm1758, Nutzer 27.12.2026
        mit Bild: "den button Focus will ich nicht mehr", "Das '?' Icon kann
        auch links nebend End Products hin", "Tools haette da auch noch
        platz", "Bundle und Add Buildplan knopf auch dahin schoen sinnvoll
        nebeneinander") - die rechte Spalte beginnt dadurch auf der Hoehe der
        Checkliste, die Plan-Karte wird kleiner.

        SEINE ANORDNUNG (emm1783, Nutzer 28.12.2026 mit Bild: "expand
        endproducts button bitte ganz nach links auf die selbe linie wie
        expand all knopf / dann +Add endproduct button nach rechts neben
        Tools dropdown schieben. / Das Bundle eingabefeld da weg und in die
        karte nehmen wenn Endproducts aufgeklappt ist"): links "End products"
        (auf jedem Tab, emm1751), beim Einzelplan dahinter die Menge; rechts
        "Add build plan" (nur in "Recipe structure", emm1705), Tools und "?",
        buendig mit "Details" ganz unten. Beim Buendel steht die Menge in der
        Karte "End products of this bundle" (`_links_bauen`). Passt nicht
        alles nebeneinander, liegt es untereinander (`_zeile_legen`)."""
        mw = self.mw
        self.zeile = QWidget()
        self._zeile_g = QGridLayout(self.zeile)
        self._zeile_g.setContentsMargins(0, 0, 0, 0)
        self._zeile_g.setSpacing(self.LUECKE)
        self._zeile_g.setColumnStretch(1, 1)      # Mitte: Bestands-Stand

        def block(ws):
            w = QWidget()
            h = QHBoxLayout(w)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(8)
            for x in ws:
                h.addWidget(x)
            return w
        self._z_menge = block(menge)
        self._z_ende = block([ende])
        in_karte = self.t["buendel"]              # emm1783
        self._z_links = block([mw._bd_multi_klapp]
                              + ([] if in_karte else [self._z_menge]))
        self._z_immer = block([self._z_ende, tools, mw._bd_hilfe_btn])
        # (emm1789, Nutzer 28.12.2026: "nutze im Bauplan den Platz zwischen
        # Endproducts button und Tools button fuer die Anzeige des letzten
        # ESI Abrufs") - vorher ganz unten neben "Details".
        self._z_stand = mw._bd_esi_stand_lbl
        self._z_stand.setWordWrap(False)
        self._z_breit = None
        mw._bd_hilfe_btn.setFixedSize(34, 34)     # so hoch wie die Knoepfe
        self._nur_rezept += [self._z_ende] + (
            [] if in_karte else [self._z_menge])
        self._kopf_g.addWidget(self.zeile, 2, 0, 1, 2)
        self._z_eng = None
        self._zeile_legen(MAX)

    def _zeile_legen(self, breit):
        """Neben- oder untereinander, je nach Platz. -> untereinander?
        Passt nur der Bestands-Stand nicht dazwischen, steht er darunter."""
        self._z_breit = breit
        eng = (self._z_links.sizeHint().width() + self.LUECKE
               + self._z_immer.sizeHint().width()) > breit
        mitte = not eng and (
            self._z_links.sizeHint().width() + self._z_immer.sizeHint().width()
            + self._z_stand.sizeHint().width() + 4 * self.LUECKE) <= breit
        if (eng, mitte) != self._z_eng:
            self._z_eng = (eng, mitte)
            g = self._zeile_g
            for w in (self._z_links, self._z_stand, self._z_immer):
                g.removeWidget(w)
            g.addWidget(self._z_stand, *((0, 1) if mitte else (2, 0, 1, 3)),
                        Qt.AlignCenter if mitte else Qt.AlignLeft)
            g.addWidget(self._z_links, 0, 0, Qt.AlignLeft)
            g.addWidget(self._z_immer, 1 if eng else 0, 0 if eng else 2,
                        Qt.AlignRight)
        return eng

    def _links_bauen(self):
        t, mw = self.t, self.mw
        lv = self._links_v
        # die Liste gibt nach, nie die rechte Spalte: sonst schoebe ein
        # breiter Reiter sie aus dem Fenster und unter der Transport-Karte weg
        self.tabs.setMinimumWidth(1)
        self.kopf_links.setMinimumWidth(1)
        lv.setContentsMargins(0, 0, 0, 0)
        lv.setSpacing(0)
        lv.addWidget(self.kopf_links)
        # Endprodukte des Buendels: der Schalter sitzt rechts oben, die Liste
        # braucht die Breite und klappt deshalb HIER auf.
        self.enden = QWidget()
        self.enden.setMinimumWidth(1)
        ev = QVBoxLayout(self.enden)
        ev.setContentsMargins(0, 0, 0, 0)
        ev.setSpacing(0)
        if getattr(mw, "_bd_multi_body", None) is not None:
            karte = HoloKarte(t["titel_enden"], amber=True)
            karte.setMinimumWidth(0)
            if t["buendel"]:                      # emm1783
                reihe = QHBoxLayout()
                reihe.setContentsMargins(0, 0, 0, 0)
                reihe.addWidget(self._z_menge)
                reihe.addStretch(1)
                karte.inhalt.addLayout(reihe)
            karte.inhalt.addWidget(mw._bd_multi_body)
            luft = QWidget()
            luft_v = QVBoxLayout(luft)
            luft_v.setContentsMargins(0, 0, 0, self.UEBER_TABS)
            luft_v.addWidget(karte)
            ev.addWidget(luft)
            klapp = mw._bd_multi_klapp
            klapp.toggled.connect(luft.setVisible)
            luft.setVisible(klapp.isChecked())
            if t["buendel"]:
                mw._bd_multi_karte = self.enden
        lv.addWidget(self.enden)
        # auch die Fusszeile gibt nach (b1694 bei 820 px)
        fuss_w = QWidget(self.dlg)
        fuss_w.setMinimumWidth(1)
        fuss_v = QVBoxLayout(fuss_w)
        fuss_v.setContentsMargins(0, 0, 0, 0)
        fuss = QHBoxLayout()
        fuss.setContentsMargins(0, 6, 0, 0)
        fuss.setSpacing(8)
        det = mw._bd_details_toggle
        det.setMinimumSize(130, 0)
        det.setMaximumSize(MAX, MAX)
        fuss.addStretch(1)
        fuss.addWidget(det)
        fuss_v.addLayout(fuss)
        lv.addWidget(fuss_w)

    def _knoepfe(self):
        """Die Haut der Knoepfe. Ein eigener Stil am Knopf (Blinken) bleibt
        sichtbar, sobald er sich aendert - s. `SciHaut.nur_ohne_css`."""
        mw, t = self.mw, self.t
        sci(mw._bd_save_btn, "AMBER", "haupt")
        for b in mw._bd_cl_oks.values():          # emm1753
            sci(b, "AMBER", "klein")
            b.setFixedWidth(b.sizeHint().width() + 8)
        sci(mw._bd_cl_weiter, "AMBER", "haupt")
        mw._bd_cl_weiter.setFixedWidth(
            max(96, mw._bd_cl_weiter.sizeHint().width() + 16))
        # eingefroren leuchtet er (Zustand), sonst fordert Amber dazu auf
        sci(mw._bd_frozen_btn,
            lambda b: "CYAN" if b.isChecked() else "AMBER")
        for b in (t["reset"], t["tools"], mw._bd_ende_btn,
                  mw._bd_details_toggle):
            sci(b)
        kl, det = mw._bd_multi_klapp, mw._bd_details_toggle
        sci(kl)                                   # so gross wie "Details"
        for b in (kl, det):
            b.setMinimumSize(0, 0)
            b.setMaximumSize(MAX, MAX)
        b = max(130, kl.sizeHint().width() + 12)
        kl.setFixedSize(b, 34)
        det.setFixedSize(b, 34)
        for b in (frei for frei in self.fest.findChildren(QPushButton)
                  + [t["tools"], mw._bd_ende_btn]
                  if getattr(frei, "_sci", None) is not None):
            b.setFixedHeight(SciHaut.HOCH.get(b._sci.rang, 34))
        for b in (t["tools"], mw._bd_ende_btn):    # Platz fuer die Schraegen
            b.setMinimumWidth(max(130, b.sizeHint().width() + 12))
        for w in (self.fest.findChildren(QAbstractSpinBox)
                  + self.zeile.findChildren(QAbstractSpinBox)
                  + self._z_menge.findChildren(QAbstractSpinBox)):
            w.setFixedHeight(34)
        # (emm1701) die amberfarbenen Automatik-Knoepfe und -Auswahlen
        w = getattr(mw, "_bd_inv_auto_btn", None)
        if w is not None and self.dlg.isAncestorOf(w):
            sci(w, "AMBER", "klein", nur_ohne_css=True)
        # (emm1706, Nutzer 26.12.2026: "Autobuildplan noch erkenntlicher
        # machen das Dropdown/Button") beide Automatik-Auswahlen gleich
        for name in ("_bd_auto_plan_cb", "_bd_inv_auto_cb"):
            w = getattr(mw, name, None)
            if w is not None and self.dlg.isAncestorOf(w):
                sci(w, "AMBER", "auswahl", nur_ohne_css=True)
                w.setFixedHeight(SciHaut.HOCH["auswahl"])
        self.knoepfe_neu()

    def knoepfe_neu(self):
        """Jeder gewoehnliche Knopf des Fensters bekommt die Haut - auch die,
        die erst spaeter entstehen (Invention, Run planner). Eigener Stil mit
        Farbe oder Rahmen bleibt, reine Abstaende nicht (emm1701, Nutzer
        26.12.2026 auf "die alten Knoepfe angleichen": "und los")."""
        amber = theme.amber_rahmen_knopf()
        neben = self.t["stil_neben"]
        for grund in ([self.fest, self.zeile, self.tabs, self.enden]
                      + list(self.seiten.values())):
            for b in grund.findChildren(QPushButton):
                css = ohne_regel(b.styleSheet())    # emm1741
                if (type(b) is not QPushButton or not b.text().strip()
                        or getattr(b, "_sci", None) is not None
                        or getattr(b, "_regung", None) is False
                        or (css not in (amber, neben) and _eigen(css))
                        or b.isFlat() or in_liste(b)):
                    continue
                sci(b, "AMBER" if css == amber or b.objectName() == "Primary"
                    else "CYAN", "klein", nur_ohne_css=True)
                if b.minimumWidth() < b.maximumWidth():
                    # Platz fuer die Schraegen, sonst wird die Schrift kleiner
                    b.setMinimumWidth(b.sizeHint().width() + 12)

    # ---- Lage ---------------------------------------------------------
    def je_tab(self):
        """JEDER TAB ZEIGT NUR, WAS ER BRAUCHT (emm1705, Nutzer 26.12.2026:
        "im invention Tab muessen nur invention karten gezeigt werden,
        Transport braucht es nicht mehr" und "zeige nur was es pro Tab
        braucht"):
        * immer: Speichern, Einfrieren, Reset, Tools, "?" und die Karten
        * "Recipe structure": dazu "Auto build plan", "Add build plan" und
          beim Einzelplan die Menge (Buendel: in seiner Karte, emm1783)
        * die Liste der Endprodukte: ueberall, der Schalter unter der
          Checkliste klappt sie zu (emm1751)
        * Transport: "Recipe structure" (die Fracht entscheidet mit, ob
          gekauft oder gebaut wird) und "Materials" (dort wird gekauft)
        Nur die Anzeige - die Felder behalten ihre Werte und rechnen, wie sie
        in "Recipe structure" zu sehen sind."""
        jetzt = self.tabs.currentWidget()
        rezept = jetzt is self.t["seiten"][0][0]
        for w in self._nur_rezept:
            w.setVisible(rezept)
        self.enden.setVisible(True)
        self._fracht_halter.setVisible(rezept or jetzt is self.t["hubs"])

    def _reiter(self):
        s = self.seiten.get(self.tabs.currentWidget(), self.leer)
        self.stapel.setCurrentWidget(s)
        self.mw._cl_refresh()                     # emm1753: seine Fragen
        self.je_tab()
        self.knoepfe_neu()
        self.legen()

    def breite_setzen(self, soll=None):
        """`soll` = was die Charakter-Tafel des Run planners braucht."""
        if soll is not None:
            self._soll = int(soll)
            self.knoepfe_neu()                    # die Tafel ist neu gebaut
        self.legen()

    def _braucht(self, seite):
        """So breit muss die Spalte fuer den Inhalt dieser Seite sein.
        GEMESSEN, weil jede Schrift und Skalierung anders ausfaellt: ist sie
        schmaler, stehen die Karten ueber die Kante der Transport-Karte
        hinaus (b1694)."""
        roll = self.rollen.get(seite)
        innen = roll.widget() if roll is not None else None
        lay = innen.layout() if innen is not None else None
        if lay is None:
            return 0
        return (lay.minimumSize().width() - lay.contentsMargins().right()
                + self.LEISTE)

    def spalte(self):
        b = self.dlg.width()
        jetzt = self.stapel.currentWidget()
        if b >= self.GLEICH_AB:
            wert = max([self.BREIT, self._soll]
                       + [self._braucht(s) for s in self.seiten.values()])
        elif jetzt is self.seiten.get(self.t["hubs"]):
            wert = self.BREIT if b >= self.SCHMAL_UNTER else self.BASIS
        elif jetzt is self.seiten.get(self.t["lauf"]):
            wert = max(self.BASIS_SCHMAL, self._soll)
        else:
            wert = (self.BASIS if b >= self.SCHMAL_UNTER
                    else self.BASIS_SCHMAL)
        return min(self.HOECHSTENS,
                   max(wert, self._braucht(jetzt),
                       self.fest.minimumSizeHint().width() + self.LEISTE,
                       self.fracht.minimumSizeHint().width() + self.LEISTE))

    def legen(self):
        """Breiten und Reihen passend zum Fenster. Die Spalte und die
        Transport-Karte bekommen IMMER denselben Wert."""
        try:
            sp = self.spalte()
            if self.rechts.minimumWidth() != sp \
                    or self.rechts.maximumWidth() != sp:
                self.rechts.setFixedWidth(sp)
            gesamt = self.dlg.width() - 14 - (14 - self.LEISTE)
            for w in self.t["karten"]:            # kleines Fenster: kuerzen
                w.karte.titel_max = 300 if gesamt >= 1000 else 160
            # der lange Titel der Kosten-Karte gibt nach, nie eine Zahl
            # (emm1758: "5'687'928'217 ISK" war sonst rechts angeschnitten)
            self.t["karten"][0].karte.titel_max = min(
                226, self.t["karten"][0].karte.titel_max)
            z = self.zahlen.layout().minimumSize().width()
            # (emm1753) die Checkliste zeigt je Reiter andere Fragen: Platz
            # fuer die breiteste, sonst springt die Karte beim Wechsel
            oks = self.mw._bd_cl_oks
            je = (max(b.sizeHint().width()
                      + (oks[k].width() if k in oks else 0)
                      for k, b in self.mw._bd_cl_btns.items())
                  + self.mw._bd_cl_weiter.width() + 24)
            je = self._cl_breit = max(self._cl_breit, je)
            links = gesamt - sp - self.LUECKE
            self._zeile_legen(links)
            frei = links - z - self.LUECKE - 20
            # Zahlen und Checkliste nebeneinander / untereinander / die
            # Zahlen ueber die ganze Breite (kleines Fenster)
            stufe = ("breit" if frei >= je else
                     "mitte" if z <= links else "klein")
            lage = (stufe, je)
            if lage != self._lage:
                self._lage = lage
                self._umlegen(stufe)
                # die Antworten ganz zeigen, nicht "Defa"
                self.liste.setMinimumWidth(je + 20 if stufe == "breit" else 0)
            self._details_legen(self.t["details"].minimumSizeHint().width()
                                <= gesamt - sp - self.LUECKE)
        except RuntimeError:                      # Fenster schon zu
            pass

    _cl_breit = 0

    def _umlegen(self, stufe):
        g = self._kopf_g
        self._klein = stufe == "klein"
        self._kopf_h.removeWidget(self.zahlen)
        for w in (self.zahlen, self.liste):
            g.removeWidget(w)
        if self._klein:
            self._kopf_h.addWidget(self.zahlen)
            g.addWidget(self.liste, 0, 0, 1, 2)
        elif stufe == "mitte":
            g.addWidget(self.zahlen, 0, 0, 1, 2)
            g.addWidget(self.liste, 1, 0, 1, 2)
        else:
            g.addWidget(self.zahlen, 0, 0)
            g.addWidget(self.liste, 0, 1)
        g.setColumnStretch(0, 3)
        g.setColumnStretch(1, 2)
        self.kopf.setVisible(self._klein)   # leer nimmt er keinen Platz

    def _details_legen(self, links):
        """"Details" unter die Liste - passt es dort nicht hin (kleines
        Fenster), unter Liste UND Spalte wie frueher."""
        if links == self._details_links:
            return
        self._details_links = links
        det, v = self.t["details"], self.t["v"]
        (v if links else self._links_v).removeWidget(det)
        # links - nicht breiter als noetig ("ich bin kein Chamaeleon")
        (self._links_v if links else v).addWidget(det, 0, Qt.AlignLeft)

    def eventFilter(self, obj, ev):
        if obj is self.dlg and ev.type() in (QEvent.Resize, QEvent.Show):
            self.legen()
        elif obj is self.zahlen and ev.type() == QEvent.LayoutRequest:
            self._nachlegen.start()       # laengere Zahl: neu einteilen
        return False


class _AmberUnterMaus(QObject):
    """Eine Karte, die ein Knopf ist: unter der Maus wird ihr Rahmen amber
    und ihr Grund heller (emm1376: "lass ihn herauspoppen ein wenig"). Der
    hellere Grund ist fuer "Total profit" (emm1777): die ist immer amber."""

    def __init__(self, karte):
        super().__init__(karte)
        self._ruhe = karte._amber
        karte.installEventFilter(self)

    def eventFilter(self, obj, ev):
        if ev.type() in (QEvent.Enter, QEvent.Leave):
            obj._hell = ev.type() == QEvent.Enter
            obj._amber = obj._hell or self._ruhe
            obj._grund = None
            obj.update()
        return False


def _buendig(lay):
    """Seitenraender weg - auch in den einfachen Kaesten darin."""
    m = lay.contentsMargins()
    lay.setContentsMargins(0, m.top(), 0, m.bottom())
    for w, innen in inhalt(lay):
        if innen is None and type(w) is QWidget:
            innen = w.layout()
        if innen is not None:
            _buendig(innen)
