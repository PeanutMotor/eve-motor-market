"""Die vier grossen Fuell-Funktionen der Bauplan-Tabs - als Mixin
ausgelagert (Sitzung 8, Nutzer: "wir haben zu viel Code, es ist zu
unuebersichtlich").

REGELN FUER DIESES MODUL (wie mw_helpers.py):
* Die Methodenruempfe sind WOERTLICH aus main_window.py verschoben - kein
  Zeichen geaendert. Verhalten ist damit identisch.
* Es gibt hier KEINE `MainWindow.`-Selbstbezuege (vor dem Schnitt per AST
  geprueft: null Treffer). Falls jemand welche ergaenzt: sie muessten
  `BauplanTabs.` heissen, sonst Zirkel-Import.
* `isk`/`NumericItem` kommen aus `mw_basis.py`, NICHT aus main_window -
  genau dafuer wurde mw_basis angelegt.
* Die aa-Suite liest alle Dateien in eve_trader/ui/ zusammengehaengt
  (`_ui_dateien8` in test_bestand_herkunft.py), Text- und AST-Pruefungen
  sehen diese Datei also mit.
"""
import os

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QBrush, QColor, QIcon
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDoubleSpinBox, QFrame, QGridLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QSizePolicy, QSlider, QSpinBox,
    QStackedWidget,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from .. import config, esi, hubs, industry, reprocess, store
from ..workers import Worker
from . import icons, theme
from ..sprache import t
from .mw_basis import (tippen_ohne_stern, KEIN_DECRYPTOR, ROLLE_KOPIERNAME, NumericItem,
                       dec_anzeige, isk, kopier_menue, ohne_mausrad)
from .mw_basis import ROLLE_NAMENSKNOPF
from .mw_basis import ROLLE_REST, rest_von_jobs as _rest_jobs1313
from .mw_basis import rest_fuer_zeile as _rest_zeile1317


from .mw_helpers import run_zustand as _mwh_run_zustand
from .mw_helpers import nachlauf_runs as _mwh_nachlauf_runs
from .mw_helpers import offener_bedarf as _mwh_offener_bedarf
from .mw_helpers import zusammenlegen_noetig as _mwh_zusammenlegen
from .mw_helpers import start_blocker as _mwh_start_blocker
from .mw_helpers import haken_pruefen as _mwh_haken_pruefen
from .mw_helpers import haken_wirksam as _mwh_haken_wirksam
from .mw_helpers import bp_stand_packen as _mwh_bp_stand_packen
from .mw_helpers import bp_stand_lesen as _mwh_bp_stand_lesen

class SlotKaestchen(QWidget):
    """Job-Slots als Kaestchen (emm330): fertig gruen, laufend in der Farbe
    der Aktivitaet, frei nur umrandet. Ohne bekanntes Maximum nur die belegten."""
    GROESSE, ABSTAND = 11, 3

    def __init__(self, laufend, fertig, maximum, farbe, parent=None, breite=None,
                 abstand=None):
        super().__init__(parent)
        if abstand is not None:
            self.ABSTAND = int(abstand)
        self.laufend, self.fertig = int(laufend or 0), int(fertig or 0)
        self.maximum = None if maximum is None else int(maximum)
        self.farbe = farbe
        n = self.anzahl()
        # emm334: drei Slot-Arten NEBENEINANDER - die Kaestchen passen sich
        # der gegebenen Breite an (mindestens 4 px), statt je 11 px zu nehmen.
        self._g = self.GROESSE
        if breite:
            self._g = max(4, min(self.GROESSE, int(breite) // max(1, n) - self.ABSTAND))
        self.setFixedSize(max(1, n) * (self._g + self.ABSTAND), self._g + 2)

    def anzahl(self):
        belegt = self.laufend + self.fertig
        return max(belegt, self.maximum) if self.maximum is not None else belegt

    def paintEvent(self, _ev):
        from PySide6.QtGui import QPainter, QPen
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        g = self._g
        for i in range(self.anzahl()):
            x = i * (g + self.ABSTAND)
            if i < self.fertig:
                p.setPen(Qt.NoPen); p.setBrush(QColor(theme.GREEN))
            elif i < self.fertig + self.laufend:
                p.setPen(Qt.NoPen); p.setBrush(QColor(self.farbe))
            else:
                p.setPen(QPen(QColor(theme.BORDER), 1)); p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(x + 0.5, 1.5, g - 1, g - 1, 2, 2)
        p.end()


class KapazitaetsBalken(QWidget):
    """Ein Balken ueber ALLE Slots einer Art (emm346): fertig gruen, laufend
    in der Farbe der Aktivitaet, der Rest frei (dunkel mit Rand)."""

    def __init__(self, farbe, parent=None):
        super().__init__(parent)
        self.farbe = farbe
        self.laufend = self.fertig = self.maximum = 0
        self.setFixedHeight(10)
        self.setMinimumWidth(60)

    def setze(self, laufend, fertig, maximum):
        self.laufend, self.fertig = int(laufend or 0), int(fertig or 0)
        self.maximum = int(maximum or 0)
        self.update()

    def paintEvent(self, _ev):
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QPainter, QPen
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(QColor(theme.BORDER), 1)); p.setBrush(QColor(theme.BG))
        p.drawRoundedRect(r, 4, 4)
        gesamt = max(self.maximum, self.laufend + self.fertig, 1)
        x = r.left()
        p.setPen(Qt.NoPen)
        for n, farbe in ((self.fertig, theme.GREEN), (self.laufend, self.farbe)):
            if n <= 0:
                continue
            w = r.width() * n / gesamt
            p.setBrush(QColor(farbe))
            p.drawRoundedRect(QRectF(x, r.top(), w, r.height()), 4, 4)
            x += w
        p.end()


class KurzLabel(QLabel):
    """Einzeiliger Text, der bei Platzmangel mit "..." gekuerzt wird statt
    abgeschnitten (emm334: "Plasma Pulse Generator Blueprint \u00b7 TE rese").
    Der volle Text steht im Tooltip und in `voller_text()`."""

    def __init__(self, text, parent=None):
        super().__init__(parent)
        self._voll = str(text)
        self.setToolTip(self._voll)
        self.setMinimumWidth(30)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        QLabel.setText(self, self._voll)

    def voller_text(self):
        return self._voll

    def setText(self, text):
        # Neuer Text: voll merken, Tooltip nachziehen, sofort gekuerzt zeigen.
        self._voll = str(text)
        self.setToolTip(self._voll)
        QLabel.setText(self, self.fontMetrics().elidedText(
            self._voll, Qt.ElideRight, max(10, self.width())))

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        QLabel.setText(self, self.fontMetrics().elidedText(
            self._voll, Qt.ElideRight, max(10, self.width())))


class JobZeile(QFrame):
    """Eine Job-Gruppe in EINER Zeile (emm334, Nutzer: "immer noch nicht
    uebersichtlich genug"): Kuerzel der Aktivitaet, "9x Name", Restzeit. Der
    Fortschritt fuellt den Hintergrund der Zeile in der Farbe der Art - keine
    eigene Balken-Zeile mehr. value()/setValue() 0..1000 wie ein Balken."""

    def __init__(self, kuerzel, text, rest, farbe, parent=None, corp=False,
                 wer=None, plan=None):
        super().__init__(parent)
        self._farbe = QColor(farbe)
        self._wert = 0
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 3, 8, 3)
        h.setSpacing(6)
        self.tag = QLabel(kuerzel)
        self.tag.setAlignment(Qt.AlignCenter)
        self.tag.setMinimumWidth(40)
        self.tag.setStyleSheet(
            f"color:{farbe}; border:1px solid {farbe}; border-radius:{theme.RAD_KLEIN}; "
            f"padding:0px 3px; font-size:{theme.FS_SMALL}; font-weight:700; "
            f"background:transparent;")
        h.addWidget(self.tag)
        # CORP-ABZEICHEN (emm396, Nutzer: "fehlt mir an Uebersicht zwischen
        # Corp und nicht Corp jobs"): amber Abzeichen statt des frueheren
        # " · Corp"-Textanhangs - faellt zwischen den Zeilen sofort auf.
        self.corp_tag = None
        if corp:
            self.corp_tag = QLabel(t("Corp"))
            self.corp_tag.setAlignment(Qt.AlignCenter)
            self.corp_tag.setStyleSheet(
                f"color:{theme.AMBER}; border:1px solid {theme.AMBER}; "
                f"border-radius:{theme.RAD_KLEIN}; padding:0px 3px; "
                f"font-size:{theme.FS_SMALL}; font-weight:700; "
                f"background:transparent;")
            h.addWidget(self.corp_tag)
        self.name = KurzLabel(text)
        self.name.setStyleSheet("font-weight:700; background:transparent;")
        h.addWidget(self.name, 1)
        # ZU WELCHEM BAUPLAN DER JOB GEHOERT (emm1306): nur in der Jobliste
        # hinter einer Kachel und nur, wenn die Job-Zuordnung es weiss.
        # Gedaempft und gekuerzt - der volle Name steht im Tooltip.
        self.plan = None
        if plan:
            self.plan = QLabel()
            self.plan.setText(self.plan.fontMetrics().elidedText(
                str(plan), Qt.ElideRight, 240))
            self.plan.setToolTip(str(plan))
            self.plan.setStyleSheet(f"color:{theme.MUTED}; "
                                    f"background:transparent;")
            h.addWidget(self.plan)
        # WER DEN JOB FAEHRT (emm1299): nur in der Jobliste hinter einer
        # Kachel - auf der Charakter-Karte steht der Name schon im Kopf.
        self.wer = None
        if wer:
            self.wer = QLabel(str(wer))
            self.wer.setStyleSheet(f"color:{theme.AMBER}; font-weight:700; "
                                   f"background:transparent;")
            h.addWidget(self.wer)
        self.rest = QLabel(rest)
        self.rest.setStyleSheet(f"font-family:{theme.MONO}; background:transparent;")
        h.addWidget(self.rest)

    def setValue(self, v):
        self._wert = max(0, min(1000, int(v or 0)))
        self.update()

    def value(self):
        return self._wert

    def paintEvent(self, ev):
        from PySide6.QtGui import QPainter
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.PANEL2))
        p.drawRoundedRect(self.rect(), 4, 4)
        if self._wert > 0:
            _c = QColor(self._farbe)
            _c.setAlpha(70)
            p.setBrush(_c)
            _r = self.rect()
            _r.setWidth(int(_r.width() * self._wert / 1000))
            p.drawRoundedRect(_r, 4, 4)
        p.end()
        super().paintEvent(ev)


from PySide6.QtCore import Signal as _Signal1299            # noqa: E402


class KlickKachel(QFrame):
    """Kachel, die man anklicken kann (emm1299): meldet `geklickt`, wenn die
    linke Maustaste AUF der Kachel losgelassen wird. Die Labels darin
    nehmen keine Mausklicks an - der Klick kommt also immer hier an."""

    geklickt = _Signal1299()

    def mouseReleaseEvent(self, ev):
        if (ev.button() == Qt.LeftButton
                and self.rect().contains(ev.position().toPoint())):
            self.geklickt.emit()
        super().mouseReleaseEvent(ev)


class KartenRaster(QWidget):
    """Kacheln nebeneinander, so viele Spalten wie in die Breite passen
    (emm330: "Charaktere nebeneinander, nicht untereinander").

    emm398 (Nutzer: "so sehen die Karten nicht schoen angeordnet aus" ->
    "Buendige Reihen"): GITTER statt freier Spalten - alle Karten einer
    Reihe beginnen auf derselben Hoehe (AlignTop), die Reihe ist so hoch
    wie ihre hoechste Karte. Die emm342-Zusage bleibt dabei erfuellt:
    waechst eine Karte (Dropdown auf), bleiben die Nachbarn IHRER Reihe
    oben stehen, nur die Reihen darunter rutschen nach unten."""

    def __init__(self, breite=340, parent=None):
        super().__init__(parent)
        self._breite = int(breite)
        self._karten = []
        self._gruppen = []          # emm772: Spalten-Form (leer = zeilenweise)
        self._spalten = 0
        self._gitter = QGridLayout(self)
        self._gitter.setContentsMargins(0, 0, 0, 0)
        self._gitter.setHorizontalSpacing(12)
        self._gitter.setVerticalSpacing(12)

    def spalten(self):
        return max(1, (self.width() + 12) // (self._breite + 12))

    def _abhaengen(self):
        for k in self._karten:
            self._gitter.removeWidget(k)

    def setze(self, karten):
        self._abhaengen()
        for k in self._karten:
            # ERST ABHAENGEN, dann loeschen (emm461): `deleteLater` wirkt erst
            # in der naechsten Runde der Ereignisschleife - bis dahin blieben
            # die alten Karten SICHTBAR und lagen ueber den neuen (beim
            # Rendern gesehen). `setParent(None)` nimmt sie sofort vom Schirm.
            k.setParent(None)
            k.deleteLater()
        self._karten = list(karten)
        self._gruppen = []          # emm772: zeilenweise, keine Spalten
        self._anordnen(neu=True)

    def lage(self):
        """[(Reihe, Spalte)] je Karte, aus dem echten Layout."""
        out = []
        for k in self._karten:
            i = self._gitter.indexOf(k)
            if i >= 0:
                r, c, _rs, _cs = self._gitter.getItemPosition(i)
                out.append((r, c))
            else:
                out.append(None)
        return out

    def setze_spalten(self, spalten):
        """Karten SPALTENWEISE setzen (emm772): `spalten` ist eine Liste
        von Listen, jede innere Liste wird eine Spalte untereinander.

        Nutzer 30.10.2026: "alle charaktere von Account 1 sitzen links
        untereinander ... nicht mehr als 4 Accounts neben einander".
        Das normale `setze` fuellt zeilenweise und kann das nicht; die
        Breiten-Logik (`spalten()`) bleibt daneben unangetastet, sie
        gilt weiter fuer alle anderen Raster.
        """
        self._abhaengen()
        for k in self._karten:
            k.setParent(None)
            k.deleteLater()
        self._gruppen = [list(g or []) for g in (spalten or []) if g]
        self._karten = [k for g in self._gruppen for k in g]
        self._anordnen(neu=True)

    def ordne_gruppen(self, gruppen):
        """Nur UMHAENGEN, ohne die Karten neu zu bauen (emm775) - beim
        Ziehen muss das in jedem Mausschritt passieren, ein Neuaufbau
        waere dort viel zu teuer (und die gegriffene Karte waere weg)."""
        # `if g` wirft leere Spalten weg - DIE eine Stelle dafuer
        # (emm775): zieht man die letzte Karte aus einer Spalte, soll
        # sie verschwinden statt als Luecke stehen zu bleiben.
        self._gruppen = [list(g) for g in (gruppen or []) if g]
        self._karten = [k for g in self._gruppen for k in g]
        self._anordnen_gruppen()

    def _anordnen_gruppen(self):
        """Spalten nebeneinander, Karten darin untereinander. Passen
        nicht alle Spalten in die Breite, rutscht der Rest als neuer
        Block darunter - genau das vom Nutzer gewuenschte Verhalten
        ("wer mehr Accounts hat rutscht dann Account 5 ... nach
        unten"), nur dass hier zusaetzlich die FENSTERBREITE mitredet:
        eine Spalte, die nicht mehr passt, waere sonst abgeschnitten."""
        pro_block = max(1, min(self.spalten(), len(self._gruppen)))
        self._spalten = pro_block
        self._abhaengen()
        reihe0 = 0
        for _i in range(0, len(self._gruppen), pro_block):
            block = self._gruppen[_i:_i + pro_block]
            for _c, gruppe in enumerate(block):
                for _r, k in enumerate(gruppe):
                    self._gitter.addWidget(k, reihe0 + _r, _c, Qt.AlignTop)
            reihe0 += max((len(g) for g in block), default=0)
        for r in range(max(self._gitter.rowCount(), reihe0 + 1)):
            self._gitter.setRowStretch(r, 1 if r == reihe0 else 0)
        for c in range(max(self._gitter.columnCount(), pro_block)):
            self._gitter.setColumnStretch(c, 1 if c < pro_block else 0)

    def _anordnen(self, neu=False):
        if getattr(self, "_gruppen", None):
            n = max(1, min(self.spalten(), len(self._gruppen)))
            if n == self._spalten and not neu:
                return
            self._anordnen_gruppen()
            return
        n = self.spalten()
        if n == self._spalten and not neu:
            return
        self._spalten = n
        self._abhaengen()
        for i, k in enumerate(self._karten):
            self._gitter.addWidget(k, i // n, i % n, Qt.AlignTop)
        # Unter der letzten Reihe faengt eine Stretch-Reihe den Rest ab,
        # rechts von der letzten Spalte nichts (aktive Spalten teilen sich
        # die Breite gleichmaessig).
        reihen = (len(self._karten) + n - 1) // n
        for r in range(max(self._gitter.rowCount(), reihen + 1)):
            self._gitter.setRowStretch(r, 1 if r == reihen else 0)
        for c in range(max(self._gitter.columnCount(), n)):
            self._gitter.setColumnStretch(c, 1 if c < n else 0)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._anordnen()


class BauplanTabs:
    # STOCK LOCATIONS NACH SORTEN, NICHT NACH MENGE (emm912, Nutzer
    # 14.11.2026). Ein Ort mit 50+ verschiedenen Items ist ein echtes
    # Lager und startet beim ersten Auftauchen AN; darunter AUS (wie seit
    # emm905). Ein Ort mit weniger als 2 Sorten ist ein "Kruemel" (ein
    # Schiff, ein Vertrag) - der Knopf "Switch off crumb locations"
    # schaltet solche Orte auf Wunsch ab. Klassenkonstanten, damit die
    # Pruefung dieselbe Zahl liest wie der Code.
    LAGER_ARTEN_AN = 50
    LAGER_ARTEN_MINI = 2

    # DER ABLAUF IM RUNPLANER - EIN Text fuer Positions- und Charakterzeile
    # (emm1026). Englischer Schluessel, t() erst beim Anzeigen.
    # de_scan3: aus - ENGLISCHER SCHLUESSEL, uebersetzt beim ANZEIGEN
    RUNPLAN_ABLAUF_TIP = (
        "1. Tick = you started the job in game (only for your overview).\n"
        "2. Blue dot = ESI has detected the job.\n"
        "3. Green dot = ESI confirms the job is finished.")
    # de_scan3: an

    def _skills_fenster(self):
        """Fenster "My skills" (emm1059): alle Bau-, Reaktions-, Science-,
        Invention- und Reprocessing-Skills je Charakter als normale Tabelle,
        Stufen gefaerbt (4-5 gruen, 2-3 gelb, 0-1 rot), oben der Durchschnitt
        je Charakter. Quelle: `bau_char_skills` (Knopf "Load skills") - KEIN
        Netz. Ein Charakter ohne geladene Skills zeigt "-", nicht 0."""
        from PySide6.QtWidgets import (QDialog, QVBoxLayout, QLabel,
                                       QTableWidget, QTableWidgetItem,
                                       QHeaderView)
        from .mw_helpers import SKILL_GRUPPEN, skill_tabelle, skill_note
        gruppen = [(t(_g), list(_ids)) for _g, _ids in SKILL_GRUPPEN]
        try:
            _im = industry.bp_invention_skills_map() or {}
        except Exception as _ie:
            self._log_exception("Skill-Fenster: Invention-Skills", str(_ie))
            _im = {}
        _enc = sorted({int(v["encryption"]) for v in _im.values()
                       if isinstance(v, dict) and v.get("encryption")})
        _sci = sorted({int(x) for v in _im.values() if isinstance(v, dict)
                       for x in (v.get("science") or [])} - set(_enc))
        if _enc:
            gruppen.append((t("Invention: encryption"), _enc))
        if _sci:
            gruppen.append((t("Invention: datacore skills"), _sci))
        try:
            _chars = [(int(c["character_id"]),
                       str(c.get("character_name") or c["character_id"]))
                      for c in (store.list_characters() or [])]
        except Exception as _ce:
            self._log_exception("Skill-Fenster: Charaktere", str(_ce))
            _chars = []
        zeilen, schnitt = skill_tabelle(
            [c for c, _n in _chars], self.settings.get("bau_char_skills") or {},
            gruppen)
        _ids = [z[1] for z in zeilen if z[0] == "skill"]
        try:
            namen = store.cached_names(_ids) or {}
        except Exception:
            namen = {}
        # de_scan4: aus - interne Schluessel aus skill_note, nie sichtbar
        farbe = {"gut": theme.GREEN, "mittel": theme.AMBER, "schlecht": theme.RED}
        # de_scan4: an
        dlg = QDialog(self._tool_parent())
        dlg.setWindowTitle(t("My skills"))
        dlg.resize(1180, 760)
        lay = QVBoxLayout(dlg)
        info = QLabel(t("Skill levels as last loaded with \u201eLoad skills\u201c. "
                        "Green = 4\u20135, yellow = 2\u20133, red = 0\u20131. "
                        "\u201e\u2013\u201c = no skills loaded for this character."))
        info.setWordWrap(True)
        info.setObjectName("Muted")
        lay.addWidget(info)
        # ZWEI KARTEN (emm1070, Nutzer 27.11.2026: "charaktere scrollen ohne
        # das die Skills verschwinden, also skills und charaktere in 2 karten
        # legen"): links die Skill-Namen, rechts die Charaktere.
        from .mw_basis import ZweiTabellen

        def _zelle(text, note=None, fett=False):
            return {"t": text, "mitte": True, "fett": fett,
                    "farbe": (farbe.get(note) if note in farbe
                              else (theme.MUTED if text == "\u2013" else None))}
        # Zeile 0: Durchschnitt je Charakter - DAS faerbt den Charakter ein.
        _reihen = [([{"t": t("Average of all skills below"), "fett": True}],
                    [_zelle("\u2013" if _s is None else f"{_s:.1f}",
                            skill_note(_s), fett=True) for _s in schnitt])]
        for z in zeilen:
            if z[0] == "gruppe":
                _reihen.append(([{"t": str(z[1]), "fett": True,
                                  "farbe": theme.CYAN}],
                                [{"t": ""} for _c in _chars]))
                continue
            _sid, _werte = z[1], z[2]
            _reihen.append((
                [{"t": str(namen.get(_sid) or f"#{_sid}"), "rolle": int(_sid)}],
                [_zelle("\u2013" if _lv is None else str(_lv), skill_note(_lv))
                 for _lv in _werte]))
        zt = ZweiTabellen([t("Skill")], [n for _c, n in _chars], _reihen,
                          sortierbar=False, parent=dlg)
        lay.addWidget(zt.widget, 1)
        self._skills_dlg = dlg                  # fuer die b-Suite
        self._skills_zt = zt
        self._skills_tbl_links = zt.links
        self._skills_tbl = zt.rechts
        dlg.show()
        return dlg

    def _inv_slots_gesamt(self):
        """(Science-Slots, Anzahl Charaktere) aller Charaktere mit Inv-Haken
        im Runplaner - dieselbe Quelle wie `_science_block` (`_chars`).
        Ohne Haken: (freie Slots aus dem Feld oben, 0)."""
        _max = self.settings.get("bau_char_slots") or {}
        s = n = 0
        for c in (self.settings.get("bau_invention_chars") or []):
            try:
                _m = (_max.get(str(c)) or [0, 0, 0])
                _k = int(_m[2]) if len(_m) > 2 else 0
            except (TypeError, ValueError):
                continue
            if _k > 0:
                s += _k
                n += 1
        if n:
            return s, n
        return max(1, int(getattr(self, "_bd_inv_slots", 10) or 10)), 0

    def _zusatz_aktiv(self):
        """{tid: Vorschlag} - die Zusatzkopien, mit denen der OFFENE Plan
        gerade rechnet (leer ohne Haken)."""
        if not self.settings.get("bau_t1_zusatzkopien"):
            return {}
        return dict(getattr(self, "_bd_zusatz", None) or {})

    def _zusatz_schalten(self, an):
        """Haken "Extra T1 copies for building" (emm1123)."""
        if self._inv_gesperrt():                         # emm1181
            return
        self.settings["bau_t1_zusatzkopien"] = bool(an)
        config.save_settings_async(self.settings)
        self._bd_zusatz = {}
        self._bd_zusatz_laeufe = 0
        _rb = getattr(self, "_bd_full_rebuild", None)
        if _rb:
            _rb()

    def _auto_zusatz(self):
        """"Auto build plan: fastest that still pays" darf den Haken "Extra
        T1 copies for building" SETZEN, wenn es Sinn macht (emm1124, Nutzer
        29.11.2026: "wenn wir autobuildplan fastest that stills pays
        auswaehlen und es sinn macht soll dieser button extra t1 for
        building anhacken duerfen"). Der Haken wird probeweise gesetzt und
        der Plan neu gerechnet; gibt es keinen Vorschlag, geht er wieder
        AUS. -> Anzahl Items mit Zusatzkopien."""
        _rb = getattr(self, "_bd_full_rebuild", None)
        if _rb is None:
            return 0
        self.settings["bau_t1_zusatzkopien"] = True
        self._bd_zusatz, self._bd_zusatz_laeufe = {}, 0
        _rb()                       # -> _zusatz_pruefen rechnet den Vorschlag
        n = len(getattr(self, "_bd_zusatz", None) or {})
        if n:
            _rb()                   # ... und der Run planner wendet ihn an
        else:
            self.settings["bau_t1_zusatzkopien"] = False
            self._zusatz_text({})
        cb = getattr(self, "_bd_zusatz_cb", None)
        try:
            if cb is not None:
                cb.blockSignals(True)
                cb.setChecked(bool(n))
                cb.blockSignals(False)
        except RuntimeError:
            pass
        config.save_settings_async(self.settings)
        return n

    def _zusatz_kandidaten(self):
        """[(tid, t1, Kopier-Sekunden je Run)]: T1-Bauteile des Plans (keine
        Endprodukte), deren Original der Plan fuer die Invention kopiert."""
        needs = getattr(self, "_bd_invention_needs", None) or {}
        cps = {}
        for info in needs.values():
            try:
                _t1 = int((info or {}).get("t1") or 0)
                _c = float((info or {}).get("cpr") or 0)
            except (TypeError, ValueError):
                continue
            if _t1 > 0 and _c > 0:
                cps.setdefault(_t1, _c)
        p2b = getattr(getattr(self, "_bd_recipes", None), "product_to_bp", None) or {}
        aus = []
        for j in ((getattr(self, "_bd_planer_eingabe", None) or {}).get("jobs") or []):
            if j.get("is_end"):
                continue
            bp = p2b.get(int(j["tid"]))
            if bp and int(bp[0]) in cps:
                aus.append((int(j["tid"]), int(bp[0]), cps[int(bp[0])]))
        return aus

    def _zusatz_pruefen(self):
        """Nach Run planner UND Science-Block: den Vorschlag neu rechnen. Hat
        er sich geaendert, wird EINMAL neu aufgebaut (hoechstens zweimal
        hintereinander - sonst bleibt der letzte Stand)."""
        from .mw_helpers import zusatzkopien_vorschlag
        neu = {}
        if self.settings.get("bau_t1_zusatzkopien"):
            try:
                neu = zusatzkopien_vorschlag(
                    getattr(self, "_bd_planer_eingabe", None),
                    getattr(self, "_bd_forschung_eingabe", None),
                    self._zusatz_kandidaten())
            except Exception as _zk_e:
                self._log_exception("Extra T1 copies", str(_zk_e))
                neu = {}
        alt = getattr(self, "_bd_zusatz", None) or {}
        kurz = lambda d: {int(a): (int(b["k"]), int(b["runs"])) for a, b in d.items()}
        self._zusatz_text(neu)
        if kurz(neu) == kurz(alt):
            self._bd_zusatz_laeufe = 0
            return False
        if int(getattr(self, "_bd_zusatz_laeufe", 0) or 0) >= 2:
            return False
        self._bd_zusatz_laeufe = int(getattr(self, "_bd_zusatz_laeufe", 0) or 0) + 1
        self._bd_zusatz = neu
        _rb = getattr(self, "_bd_full_rebuild", None)
        if _rb:
            QTimer.singleShot(0, lambda: _rb())
        return True

    def _zusatz_text(self, zus):
        """Zeile unter dem Haken: was geplant ist - oder dass nichts lohnt."""
        lbl = getattr(self, "_bd_zusatz_lbl", None)
        if lbl is None:
            return
        try:
            if not self.settings.get("bau_t1_zusatzkopien"):
                lbl.hide()
                return
            if not zus:
                lbl.setText(t("No extra copies: they would not shorten this "
                              "plan."))
            else:
                _v = max(float(z["vorher"]) for z in zus.values())
                _n = min(float(z["nachher"]) for z in zus.values())
                lbl.setText(t("{n} item(s) get extra copies \u2013 plan "
                              "{vor} \u2192 {nach}. See \u201eCopying\u201c in "
                              "the Run planner.").format(
                                  n=len(zus), vor=self._fmt_dur(_v),
                                  nach=self._fmt_dur(_n)))
            lbl.show()
        except RuntimeError:
            pass

    def _inv_feld_auf(self, slots):
        """Das Feld "Free science slots" auf die Science-Slots der
        Charaktere ANHEBEN (emm1122, Nutzer 29.11.2026: "macht der Bauplan
        bitte so dass ich im invention moeglichst schnell und moeglichst
        gleichzeitig mit allen fertig bin, also maximale Slot ausbeute").
        Das Feld (Vorgabe 10) ist das rechte Ende JEDES Reglers - es
        deckelte "Auto-distribute" bei 10 Jobs je Blaupause, auch wenn
        die Charaktere mit Inv-Haken zusammen 60 Slots haben. Gesenkt wird
        es nie. -> True, wenn angehoben."""
        try:
            slots = int(slots or 0)
        except (TypeError, ValueError):
            return False
        if slots <= int(getattr(self, "_bd_inv_slots", 10) or 10):
            return False
        self._bd_inv_slots = slots
        sp = getattr(self, "_inv_slots", None)
        try:
            if sp is not None:
                if sp.maximum() < slots:
                    sp.setMaximum(slots)
                sp.setValue(slots)             # -> _slots_neu (Regler-Enden)
        except RuntimeError:                   # Feld eines alten Fensters
            pass
        return True

    def _inv_auto_verteilen(self):
        """Knopf "Auto-distribute invention jobs" (emm1055): stellt die
        Regler ALLER Invention-Karten so, dass die Science-Slots der
        Charaktere mit Inv-Haken sinnvoll verteilt sind
        (`mw_helpers.inv_jobs_verteilen`). Aendert NUR die Regler (wie
        kopiert/erfunden wird) - keine Mengen, keine Kosten.
        -> {bp: Jobs gleichzeitig}."""
        # (emm1191) im eingefrorenen Plan wieder erlaubt: verteilt nur Jobs.
        from .mw_helpers import inv_jobs_verteilen
        needs = getattr(self, "_bd_invention_needs", None) or {}
        sw = getattr(self, "_bd_inv_split_w", None) or {}
        # ERST DIE SLOTS, DANN DIE REGLER-ENDEN (emm1122): die Slots der
        # Charaktere mit Inv-Haken duerfen nicht am Feld oben haengen
        # bleiben - jeder Regler reicht bis min(Slots, Versuche).
        slots, n_chars = self._inv_slots_gesamt()
        if n_chars:
            self._inv_feld_auf(slots)
        auftr = []
        for bp, w in sw.items():
            info = needs.get(int(bp)) or {}
            att = int(info.get("attempts") or 0)
            if att <= 0 or not w.get("slider"):
                continue
            _ende1122 = max(1, min(int(slots or 1), att))
            if w["slider"].maximum() < _ende1122:
                w["slider"].blockSignals(True)
                w["slider"].setMaximum(_ende1122)
                w["slider"].blockSignals(False)
            auftr.append((int(bp), att, float(info.get("ipa") or 0),
                          int(w["slider"].maximum())))
        # NACH FRIST FUER COPYING + INVENTION ZUSAMMEN (emm1232, ersetzt die
        # Regel je Blaupause aus emm1193): beide Stufen teilen sich die
        # Science-Slots - zusammen muessen sie 12 h fertig sein, bevor die
        # Endprodukte starten koennen. So wenige Jobs wie moeglich, nie mehr
        # als es Slots gibt; reicht es nicht, so nah wie moeglich. Die Dauer
        # rechnet der RUN PLANNER selbst (sein Science-Block mit der
        # jeweiligen Verteilung) - keine zweite Rechnung. Ohne Frist (Run
        # planner noch nicht gerechnet): wie bisher so schnell wie moeglich.
        from .mw_helpers import (inv_jobs_frist_gesamt as _ijg1232,
                                 SCIENCE_VORLAUF_S as _vor1232)

        def _dauer1232(_p):
            _alt = dict(getattr(self, "_bd_inv_split", None) or {})
            _neu1232 = dict(_alt)
            _neu1232.update({int(_b): int(_k) for _b, _k in _p.items()})
            self._bd_inv_split = _neu1232
            try:
                self._bd_science_dauer = {}
                self._science_block_auffrischen()
                _d = getattr(self, "_bd_science_dauer", None) or {}
                if not _d.get("inv"):
                    return None          # kein Science-Block (Run planner zu)
                return float(_d.get("copy") or 0) + float(_d.get("inv") or 0)
            finally:
                self._bd_inv_split = _alt
        _frist1193 = float(getattr(self, "_bd_vor_enden_s", 0) or 0)
        _ziel1232 = _frist1193 - float(_vor1232)
        _erreicht1232, _sek1232 = False, None
        plan = None
        if _frist1193 > 0 and _ziel1232 > 0:
            try:
                plan, _erreicht1232, _sek1232 = _ijg1232(
                    auftr, slots, _ziel1232, _dauer1232)
            except Exception as _e1232:
                self._log_exception("Invention: distribute by deadline",
                                    str(_e1232))
                plan = None
        _nach_frist1193 = plan is not None
        if plan is None:
            plan = inv_jobs_verteilen(auftr, slots)
        self._bd_inv_frist_stand = {"frist": _frist1193, "ziel": _ziel1232,
                                    "nach_frist": _nach_frist1193,
                                    "erreicht": bool(_erreicht1232),
                                    "sek": _sek1232}                # b-Suite
        for bp, k in plan.items():
            _s = sw[bp]["slider"]
            if _s.value() != int(k):
                _s.setValue(int(k))            # -> _regler_zieht (merkt, fuellt)
        if _nach_frist1193:
            # Die Suche hat den Science-Block mit Probe-Verteilungen
            # gezeichnet - jetzt mit der gewaehlten (emm1232).
            try:
                for bp, k in plan.items():
                    self._bd_inv_split[int(bp)] = int(k)
                self._science_block_auffrischen()
            except Exception as _e1232b:
                self._log_exception("Invention: science block after "
                                    "distribute", str(_e1232b))
        lbl = getattr(self, "_bd_inv_alle_lbl", None)
        if lbl is not None:
            try:
                # NUTZER (27.11.2026): "vielleicht sollte erwaehnt werden: hast
                # du alle Copy chars eingestellt im Runplaner?"
                if n_chars:
                    lbl.setText(t(
                        "{j} invention job(s) spread over {s} science slots of "
                        "{c} character(s). Only characters with the Inv tick in "
                        "the Run planner count \u2013 have you ticked Inv and "
                        "Copy for all of them there?").format(
                            j=sum((sw[b]["slider"].value() for b in plan)),
                            s=slots, c=n_chars))
                else:
                    lbl.setText(t(
                        "No character has the Inv tick in the Run planner \u2013 "
                        "spread over the {s} free science slots from the field "
                        "above. Tick Inv and Copy for your characters in the "
                        "Run planner, then press again.").format(s=slots))
                # (emm1232) WONACH VERTEILT WURDE - eine Zeile dazu.
                if _nach_frist1193 and _erreicht1232:
                    lbl.setText(lbl.text() + "\n" + t(
                        "As few jobs as possible: copying + invention "
                        "together take {ci} and are done at least 12 h "
                        "before the end products can start (in {d}).").format(
                            ci=self._fmt_dur(int(_sek1232 or 0)),
                            d=self._fmt_dur(int(_frist1193))))
                elif _nach_frist1193:
                    lbl.setText(lbl.text() + "\n" + t(
                        "Not enough science slots: copying + invention "
                        "together take {ci}, the end products could start "
                        "in {d} \u2013 spread as close to that as your slots "
                        "allow.").format(
                            ci=self._fmt_dur(int(_sek1232 or 0)),
                            d=self._fmt_dur(int(_frist1193))))
                lbl.show()
            except RuntimeError:
                pass
        return plan

    def _auto_bauplan_waehlen(self, index):
        """Auswahl im Dropdown "Auto build plan" (emm1061): das Ziel des
        Eintrags ausfuehren und das Dropdown zuruecksetzen - es zeigt keinen
        Zustand, es loest aus (wie das Auto-Decryptor-Dropdown)."""
        wahl = getattr(self, "_bd_auto_plan_cb", None)
        ziel = None
        try:
            ziel = wahl.itemData(int(index)) if wahl is not None else None
        except (RuntimeError, TypeError, ValueError):
            ziel = None
        if not ziel:
            return None
        # DIE AUSWAHL BLEIBT STEHEN (emm1065, Nutzer 27.11.2026: "lass dann
        # im auto build dropdown anzeigen welches man gewaehlt hat, ebenso im
        # auto decryptor dropdown") - ERSETZT das Zurueckspringen aus
        # emm1060/1061. Gemerkt am Plan (`auto_wahl`), wie die Checkliste.
        # Eingefroren (None) aendert nichts -> die alte Anzeige kommt zurueck.
        # LADEFENSTER (emm1196, Nutzer 02.12.2026: "ich wuensche mir ein
        # kleines popup ladefenster wenn ich Auto-Buildplan druecke"). Der
        # Lauf rechnet den Plan viele Male durch und blockiert das Fenster -
        # ohne Hinweis stand im Titel nur "Keine Rueckmeldung".
        self._auto_lade_auf()
        try:
            erg = self._auto_bauplan(str(ziel))
        finally:
            self._auto_lade_zu()
        if erg is not None:
            self._auto_wahl_merken("plan", str(ziel))
            self._auto_wahl_merken("dec", str(erg.get("dec_ziel") or "profit"))
        self._auto_wahl_zeigen()
        return erg

    # ------------------------------------------------------------------
    # LADEFENSTER FUER "AUTO BUILD PLAN" (emm1196). Der Lauf bleibt im
    # Hauptfaden (er schaltet echte Haken um) - deshalb wird das Fenster
    # EINMAL gezeichnet und danach je Schritt nur neu GEMALT (`repaint`),
    # ohne die Ereignisschleife laufen zu lassen: ein dazwischenfunkender
    # ESI-Takt wuerde den Plan mitten im Umschalten neu aufbauen.
    def _auto_lade_auf(self):
        from PySide6.QtCore import QEventLoop
        from PySide6.QtWidgets import QApplication, QDialog
        self._auto_lade_zu()
        try:
            dlg = QDialog(getattr(self, "_bd_dialog", None) or self)
            dlg.setWindowTitle(t("Auto build plan"))
            dlg.setWindowFlags(Qt.Dialog | Qt.CustomizeWindowHint
                               | Qt.WindowTitleHint)
            dlg.setModal(True)
            lay = QVBoxLayout(dlg)
            lay.setContentsMargins(22, 18, 22, 18)
            lay.setSpacing(8)
            kopf = QLabel(t("Auto build plan is calculating \u2026"))
            kopf.setStyleSheet(f"color:{theme.AMBER}; font-weight:700; "
                               f"font-size:{theme.FS_BASE}px;")
            lbl = QLabel(t("This can take a minute. The window does not "
                           "respond until it is done."))
            lbl.setWordWrap(True)
            schritt = QLabel("")
            schritt.setStyleSheet(f"color:{theme.MUTED};")
            for _w in (kopf, lbl, schritt):
                lay.addWidget(_w)
            dlg.setMinimumWidth(380)
            self._bd_auto_lade = {"dlg": dlg, "schritt": schritt, "texte": []}
            dlg.show()
            QApplication.processEvents(QEventLoop.ExcludeUserInputEvents)
            dlg.repaint()
        except Exception as _e1196:
            self._bd_auto_lade = None
            self._log_exception("Auto build plan: loading window", str(_e1196))

    def _auto_lade_schritt(self, text):
        """Schritt-Zeile setzen und SOFORT malen (keine Ereignisschleife)."""
        st = getattr(self, "_bd_auto_lade", None)
        if not st:
            return
        try:
            st["texte"].append(str(text))
            st["schritt"].setText(str(text))
            st["schritt"].repaint()
            st["dlg"].repaint()
        except RuntimeError:
            pass

    def _auto_lade_ausklang(self):
        """AUFGESTAUTE ARBEIT LAEUFT UNTER DEM LADEFENSTER, NICHT IM
        ERGEBNISFENSTER (emm1206, Nutzer 03.12.2026, Bildschirmfoto: das
        Ergebnisfenster stand WEISS da, das Hauptfenster zeigte noch die
        Zahlen von vor dem Lauf).

        GEMESSEN an seinem Schrittprotokoll ("All 4 Mainfaction Ships",
        most profit): der Lauf blockiert die Ereignisschleife
        gut 2 Minuten; danach liefen noch sieben Neuberechnungen (je 7-14 s)
        und ein ESI-Abruf. Ein frisch gezeigtes Fenster wird erst gemalt,
        wenn die Schleife bei seinem ersten Malauftrag ankommt - alles, was
        sich waehrenddessen angestaut hat (abgelaufene Zeitgeber, der
        5-Minuten-Takt), ist vorher dran. So lange war es weiss.
        NICHT NACHGESTELLT: im Testplan staut sich nichts an (0
        Neuberechnungen in 3 s offener Schleife) - WER bei ihm die sieben
        Laeufe ausloest, sagt ab jetzt die Protokollzeile "plan rebuild
        #n ... by <Ausloeser>".

        Deshalb: letzte Zeile ins (schon gemalte) Ladefenster, die Schleife
        EINMAL leerlaufen lassen (ohne Eingaben), Ladefenster zu - erst dann
        oeffnet das Ergebnis. Die Schalter des Laufs sind hier alle gesetzt
        und der Plan gespeichert; ein dazwischenfunkender ESI-Takt kann
        nichts mehr mitten im Umschalten treffen (der Grund, warum der Lauf
        selbst die Schleife nicht dreht, emm1196). -> True, wenn geleert."""
        if not getattr(self, "_bd_auto_lade", None):
            return False                  # ohne Ladefenster (direkter Aufruf)
        from PySide6.QtCore import QEventLoop
        from PySide6.QtWidgets import QApplication
        self._auto_lade_schritt(t("Finishing up \u2026"))
        self._log_step("auto build plan: switches done, draining queued work")
        try:
            QApplication.processEvents(QEventLoop.ExcludeUserInputEvents)
        except Exception as _e1206:
            self._log_exception("Auto build plan: finishing up", str(_e1206))
        self._log_step("auto build plan: opening the result window")
        self._auto_lade_zu()
        return True

    def _auto_lade_zu(self):
        st = getattr(self, "_bd_auto_lade", None)
        self._bd_auto_lade = None
        if not st:
            return
        self._bd_auto_lade_zuletzt = list(st.get("texte") or [])     # b-Suite
        try:
            st["dlg"].close()
            st["dlg"].deleteLater()
        except RuntimeError:
            pass

    def _auto_wahl_merken(self, art, ziel):
        """Welches Ziel zuletzt gewaehlt wurde ("plan" = Auto build plan,
        "dec" = Auto-Decryptor) - NUR am offenen Fenster.

        (emm1085, Nutzer 27.11.2026: "nach Wiederoeffnen des Plans ist die
        Warnung wieder da"). Bis dahin schrieb diese Stelle die Auswahl
        SOFORT in den gespeicherten Plan - die Decryptoren und die
        Fertigungstiefe, die dazu gehoeren, aber erst "Save build plan".
        Nachgestellt: ohne Speichern stand nach dem Wiederoeffnen "fastest
        that still pays" im Dropdown, waehrend der Plan wieder der alte
        war. Jetzt geht die Auswahl nur noch MIT dem Plan auf die Platte
        (`_save_plan` schreibt `auto_wahl`), und Auto build plan speichert
        einen schon gespeicherten Plan selbst (`_auto_plan_sichern`)."""
        w = dict(getattr(self, "_bd_auto_wahl", None) or {})
        if w.get(art) == ziel:
            return
        w[art] = ziel
        self._bd_auto_wahl = w

    def _auto_plan_sichern(self):
        """Nach Auto build plan: ein SCHON gespeicherter, nicht
        eingefrorener Plan wird ohne Rueckfrage in sich selbst
        zurueckgeschrieben (Nutzer-Entscheid 27.11.2026: "Ja, selbst
        speichern"). Ein neuer, nie gespeicherter Plan bleibt ungespeichert
        - dort gibt es nichts, das beim Wiederoeffnen zurueckspringen
        koennte. -> True, wenn gespeichert wurde."""
        if getattr(self, "_bd_open_plan_id", None) is None:
            return False
        if getattr(self, "_bd_frozen", None):
            return False
        fn = getattr(self, "_bd_plan_still_speichern", None)
        if fn is None:
            return False
        try:
            return bool(fn())
        except Exception as e:
            self._log_exception("Auto build plan: save", str(e))
            return False

    def _hub_wahl_sichern(self):
        """HUB-WAHL GEHOERT SOFORT IN DEN PLAN (emm1131, Nutzer 29.11.2026:
        "multihubs und die ausgewaehlten hubs werden bei schliessen des
        Plans nicht mitgespeichert, ich muss es immer wieder auswaehlen").
        Gemessen: sein Plan trug `buy_hub_a` None - gespeichert wurde nur
        beim Knopf "Save build plan". Jetzt schreibt jede Aenderung an
        "Sell in", "Buy from" A/B/C und am Multi-Hub-Haken einen SCHON
        gespeicherten, nicht eingefrorenen Plan still in sich selbst
        zurueck - derselbe Weg wie nach Auto build plan. -> bool

        EINGEFRORENER PLAN (emm1300, Nutzer 07.12.2026, Bild eines
        eingefrorenen Buendels "Plan frozen ... profit live": "in einem
        Bauplan wird der Sell Ort unter Details nicht gespeichert nach
        schliessen des Plans, bitte anpassen"). Der stille Speicherweg
        fasst einen eingefrorenen Plan bewusst nicht an (er schriebe den
        ganzen Plan neu) - damit ging dort auch "Sell in" verloren. Der
        Verkauf eines eingefrorenen Plans ist aber LIVE; sein Verkaufsort
        wird deshalb gezielt gemerkt (`_verkaufsort_sichern`), der
        Schnappschuss bleibt unberuehrt."""
        if getattr(self, "_bd_frozen", None):
            return self._verkaufsort_sichern()
        return self._auto_plan_sichern()

    def _verkaufsort_sichern(self):
        """NUR den Verkaufsort ("Sell in") in den GEOEFFNETEN gespeicherten
        Plan schreiben (emm1300) - fuer eingefrorene Plaene. Geschrieben
        werden genau zwei Felder: `sell_hub` und `sell_hub_price` (der Preis
        gehoert zum Ort; nach einem Wechsel ist er leer und wird beim
        Oeffnen neu geholt). Alles andere am Plan - Schnappschuss,
        Einkauf, Verkaufscharakter - bleibt, wie es ist.
        -> True, wenn etwas geschrieben wurde."""
        _pid = getattr(self, "_bd_open_plan_id", None)
        if _pid is None:
            return False
        for _p in (self.settings.get("bau_saved_plans") or []):
            if _p.get("id") != _pid:
                continue
            _neu = {"sell_hub": getattr(self, "_bd_sell_hub", None),
                    "sell_hub_price": getattr(self, "_bd_hub_sell_price", None)}
            if all(_p.get(_k) == _v for _k, _v in _neu.items()):
                return False
            _p.update(_neu)
            config.save_settings_async(self.settings)
            return True
        return False

    def _verkaufspreis_nachladen(self, dlg, type_id):
        """BEIM OEFFNEN DEN PREIS AM VERKAUFSORT HOLEN (emm1305, Befund der
        Durchsicht 07.12.2026, im Code nachgelesen): der Verkaufsort wird
        mit dem Plan gemerkt, sein PREIS aber nur beim Umschalten geholt -
        `_fetch_hub_sell_price` hatte genau EINEN Aufrufer, das Dropdown.
        Ein wieder geoeffneter Plan zeigte "Sell in: <anderer Ort>",
        rechnete den Verkauf aber mit dem Preis des GESCANNTEN Hubs und den
        Gebuehren des anderen Orts (beim Buendel immer, beim Einzelplan mit
        dem alten gespeicherten Preis). Jetzt holt jedes Oeffnen den Preis,
        wenn der Verkaufsort ein anderer als der gescannte Hub ist - derselbe
        Abruf wie beim Umschalten. Ist es der gescannte Hub, passiert
        nichts (`nur_fremd`). -> True, wenn ein Abruf gestartet wurde."""
        if getattr(self, "_bd_dialog", None) is not dlg:
            return False                 # das Fenster ist schon ein anderes
        try:
            return self._fetch_hub_sell_price(type_id, nur_fremd=True) is not False
        except Exception as _e1305:
            self._log_exception("Sell price at the chosen hub (on open)",
                                str(_e1305))
            return False

    def _sched_namen_kopieren(self, item):
        """KLICK AUF DEN NAMEN einer Run-planner-Zeile (emm1304): der an der
        Zeile hinterlegte Name (`ROLLE_KOPIERNAME` - Blaupause, Reaction
        Formula oder Erz) geht in die Zwischenablage, und die Job-Zuordnung
        wird gemerkt wie bei jedem anderen Kopierweg (emm402 - genau das
        fehlte dem alten Namens-Klick, deshalb flog er in emm401 raus).
        -> True, wenn kopiert wurde."""
        try:
            _nm = item.data(0, ROLLE_KOPIERNAME) if item is not None else None
        except RuntimeError:
            return False
        if not _nm:
            return False
        self._copy_bp_name_value(str(_nm))
        self._runplan_klick_bei_kopie([item])
        return True

    def _sched_rest_breite(self, tbl):
        """Die Spalte "Time" des Run planners so breit, dass neben der Zeit
        die Restzeit samt Balken Platz hat (emm1313) - nur wenn dort
        wirklich eine Restzeit steht."""
        try:
            if tbl.columnCount() > 3 and tbl.columnWidth(3) < 330:
                tbl.setColumnWidth(3, 330)
        except RuntimeError:
            pass

    def _baum_zweig_klappen(self, item, auf):
        """EINE Zeile eines Baums mit ALLEM darunter auf- oder zuklappen
        (emm1302, Nutzer 07.12.2026, Run planner: "per rechtsklick auf ein
        uebertitel im Runplaner wie 'End Products' moechte ich gerne die
        auswahl bekommen 'ausklappen' es gibt bereits den button expand all,
        aber mit rechtsklick moechte ich bestimmte kategorien aufklappen
        koennen"). Die Zeile zuerst, dann ihre Unterzeilen - der Baum meldet
        jedes Auf-/Zuklappen selbst weiter (Klapp-Gedaechtnis des Run
        planners). Zeilen ohne Unterzeilen bleiben, wie sie sind.

        BEIM AUFKLAPPEN BLEIBEN DIE JOB-ZEILEN ZU (emm1306, Nutzer
        08.12.2026 mit zwei Bildern: "Wenn ich rechtsklick expand mache im
        runplaner will ich dass es wie Bild 1 aussieht nicht wie Bild 2 das
        ist mir dann zuviel ausgeklappt" - Bild 2 zeigte unter jedem Job
        seine Materialien). Aufgeklappt werden Stufe und Charaktere; eine
        Job-Zeile (sie traegt `ROLLE_KOPIERNAME`) bleibt, wie sie ist. Wer
        die Materialien EINES Jobs sehen will, klappt ihn selbst auf - oder
        waehlt "Expand" direkt auf dieser Zeile. "Collapse" klappt weiter
        alles zu (datiert: ersetzt "mit ALLEM darunter" aus emm1302)."""
        if item is None:
            return
        try:
            _stapel = [item]
            while _stapel:
                _x = _stapel.pop()
                if _x.childCount() < 1:
                    continue
                if (auf and _x is not item
                        and _x.data(0, ROLLE_KOPIERNAME) is not None):
                    continue
                _x.setExpanded(bool(auf))
                for _i in range(_x.childCount()):
                    _stapel.append(_x.child(_i))
        except RuntimeError:
            # (emm1305) der Run planner wurde neu aufgebaut, waehrend das
            # Rechtsklick-Menue offen war - die Zeile gibt es nicht mehr.
            pass

    def _auto_wahl_zeigen(self):
        """Beide Auto-Dropdowns auf die gemerkte Auswahl stellen (ohne
        Auswahl: Platzhalter). Loest nichts aus - `activated` kommt nur vom
        Nutzer."""
        w = getattr(self, "_bd_auto_wahl", None) or {}
        for art, attr in (("plan", "_bd_auto_plan_cb"), ("dec", "_bd_inv_auto_cb")):
            cb = getattr(self, attr, None)
            if cb is None:
                continue
            try:
                cb.setCurrentIndex(cb.findData(w.get(art)) if w.get(art) else -1)
            except RuntimeError:
                pass                      # Fenster/Seitenleiste schon weg

    def _auto_bauplan_melden(self, text, erg=None):
        """Das Ergebnis von "Auto build plan" zeigen (eigene Methode, damit
        die b-Suite kein modales Fenster bekommt). Mit `erg` das geordnete
        Ergebnisfenster (emm1063), ohne (eingefroren) eine kurze Meldung."""
        if erg:
            self._auto_bauplan_fenster(erg).exec()
            return
        from PySide6.QtWidgets import QMessageBox
        QMessageBox.information(getattr(self, "_bd_dialog", None) or self,
                                t("Auto build plan"), text)

    def _auto_bauplan_fenster(self, erg):
        """ERGEBNISFENSTER von "Auto build plan" (emm1063, Nutzer 27.11.2026,
        Screenshot der Textmeldung: "ich finde es gut das es kommt aber es ist
        nicht uebersichtlich genug, arbeite auch mit farben und ordne alles
        schoener an"). Von oben nach unten: Ziel, gewaehlte Stufe, TABELLE
        aller Stufen (normale Tabelle wie der Rest von MoMa; die gewaehlte
        Zeile amber mit Haken, Gewinn gruen/rot, Marge gruen ab der
        Ziel-Marge, sonst amber), was umgeschaltet wurde (gruene Haken), drei
        Kacheln "jetzt", Fusszeile "nicht angefasst". Farben als TEXTFARBE
        (setBackground wirkt in MoMas Tabellen nicht). -> QDialog (nicht
        gezeigt - `_auto_bauplan_melden` ruft exec)."""
        from PySide6.QtWidgets import QDialog as _QD, QHeaderView as _QHV
        from PySide6.QtWidgets import QAbstractItemView as _QAV
        from PySide6.QtGui import QFont as _QF
        schnell = (erg.get("ziel") == "zeit")
        grenze = float(erg.get("grenze") or 0)
        tiefe = erg.get("tiefe")
        _namen = {k: t(l) for k, l, _k, _tp in self._DEPTH_LEVELS}
        dlg = _QD(getattr(self, "_bd_dialog", None) or self)
        dlg.setWindowTitle(t("Auto build plan"))
        dlg.setMinimumWidth(820)        # emm1231: fuenfte Spalte, vierte Kachel
        v = QVBoxLayout(dlg)
        v.setContentsMargins(18, 16, 18, 14)
        v.setSpacing(10)
        kopf = QLabel((t("Fastest way that still pays (margin at least {g} %)")
                       .format(g=f"{grenze:g}")) if schnell else t("Most profit"))
        kopf.setStyleSheet(f"color:{theme.AMBER}; font-size:19px; font-weight:700;")
        v.addWidget(kopf)
        if tiefe is None:
            _st = t("No sell price \u2013 the production depth was not changed.")
            _stf = theme.AMBER
        else:
            _st = t("Production depth set to: {name}").format(
                name=_namen.get(tiefe, tiefe))
            _stf = theme.TEXT
        stufe = QLabel(_st)
        stufe.setStyleSheet(f"color:{_stf}; font-size:15px; font-weight:600;")
        v.addWidget(stufe)
        if schnell and erg.get("grund") == "none" and tiefe is not None:
            warn = QLabel("\u26a0 " + t(
                "No depth reaches your target margin of {g} % \u2013 the most "
                "profitable one was taken.").format(g=f"{grenze:g}"))
            warn.setWordWrap(True)
            warn.setStyleSheet(f"color:{theme.AMBER};")
            v.addWidget(warn)
        # ---- Tabelle aller Stufen ----
        lagen = list(erg.get("lagen") or [])
        # FUENFTE SPALTE ISK/h (emm1231): Gewinn je Stunde Bauzeit - was
        # "most profit" und "fastest" wirklich unterscheidet.
        from .mw_helpers import isk_je_stunde as _ijs1231
        tbl = QTableWidget(len(lagen), 5)
        tbl.setHorizontalHeaderLabels([t("Production depth"), t("Profit"),
                                       t("Margin"), t("Build time"),
                                       t("ISK/h")])
        tbl.verticalHeader().setVisible(False)
        tbl.setEditTriggers(_QAV.NoEditTriggers)
        tbl.setSelectionMode(_QAV.NoSelection)
        tbl.setFocusPolicy(Qt.NoFocus)
        _fett = _QF(tbl.font())
        _fett.setBold(True)
        for r, (key, gew, mar, sek) in enumerate(lagen):
            gewaehlt = (key == tiefe)
            _std1231 = _ijs1231(gew, sek)
            _std_zelle1231 = (("\u2013", theme.MUTED) if _std1231 is None else
                              (isk(_std1231),
                               theme.GREEN if _std1231 > 0 else theme.RED))
            if gew is None or mar is None:
                zellen = [(_namen.get(key, key), None), ("\u2013", theme.MUTED),
                          ("\u2013", theme.MUTED),
                          (self._fmt_dur(sek), None), _std_zelle1231]
            else:
                zellen = [
                    (_namen.get(key, key), None),
                    (isk(gew), theme.GREEN if float(gew) > 0 else theme.RED),
                    (f"{float(mar):.1f} %",
                     theme.RED if float(mar) < 0 else
                     (theme.GREEN if float(mar) >= grenze else theme.AMBER)),
                    (self._fmt_dur(sek), None), _std_zelle1231]
            for c, (txt, farbe) in enumerate(zellen):
                if c == 0 and gewaehlt:
                    txt = "\u2713 " + txt
                    farbe = theme.AMBER
                it = QTableWidgetItem(txt)
                if c:
                    it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                if farbe:
                    it.setForeground(QColor(farbe))
                if gewaehlt:
                    it.setFont(_fett)
                tbl.setItem(r, c, it)
        hh = tbl.horizontalHeader()
        hh.setSectionResizeMode(0, _QHV.Stretch)
        for c in (1, 2, 3, 4):
            hh.setSectionResizeMode(c, _QHV.ResizeToContents)
        tbl.resizeRowsToContents()
        tbl.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        tbl.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        tbl.setFixedHeight(hh.sizeHint().height() + 4
                           + sum(tbl.rowHeight(r) for r in range(len(lagen))))
        kopier_menue(tbl)
        v.addWidget(tbl)
        # ---- was umgeschaltet wurde ----
        _haken = f"<span style='color:{theme.GREEN}; font-weight:700;'>\u2713</span>&nbsp; "
        _zeilen = [
            t("Compressed ore: on \u00b7 Unrefined reactions: off"),
            self._auto_dec_text(schnell, erg.get("dec_ziel") or "profit"),
            t("Invention jobs: spread over your science slots")]
        import html as _html
        schalter = QLabel("<br>".join(_haken + _html.escape(z) for z in _zeilen))
        schalter.setTextFormat(Qt.RichText)
        schalter.setWordWrap(True)
        v.addWidget(schalter)
        # ---- jetzt: drei Kacheln ----
        jetzt = erg.get("now") or (None, None, None, 0)
        kacheln = QHBoxLayout()
        kacheln.setSpacing(10)
        werte = {}
        for kn, titel, wert, farbe in (
                ("gewinn", t("Profit"),
                 isk(jetzt[1]) if jetzt[1] is not None else "\u2013",
                 theme.MUTED if jetzt[1] is None else
                 (theme.GREEN if float(jetzt[1]) > 0 else theme.RED)),
                ("marge", t("Margin"),
                 f"{float(jetzt[2]):.1f} %" if jetzt[2] is not None else "\u2013",
                 theme.MUTED if jetzt[2] is None else
                 (theme.RED if float(jetzt[2]) < 0 else
                  (theme.GREEN if float(jetzt[2]) >= grenze else theme.AMBER))),
                ("zeit", t("Build time"), self._fmt_dur(jetzt[3]), theme.CYAN),
                ("stunde", t("ISK/h"),
                 isk(_ijs1231(jetzt[1], jetzt[3]))
                 if _ijs1231(jetzt[1], jetzt[3]) is not None else "\u2013",
                 theme.MUTED if _ijs1231(jetzt[1], jetzt[3]) is None else
                 (theme.GREEN if _ijs1231(jetzt[1], jetzt[3]) > 0
                  else theme.RED))):
            box = QFrame()
            box.setStyleSheet(
                f"QFrame{{border:1px solid {theme.BORDER}; "
                f"border-radius:{theme.RAD}; background:{theme.PANEL2};}}"
                "QLabel{border:none; background:transparent;}")
            bv = QVBoxLayout(box)
            bv.setContentsMargins(12, 8, 12, 8)
            bv.setSpacing(2)
            tl = QLabel(titel)
            tl.setStyleSheet(f"color:{theme.MUTED};")
            wl = QLabel(wert)
            wl.setStyleSheet(f"color:{farbe}; font-size:19px; font-weight:700;")
            bv.addWidget(tl)
            bv.addWidget(wl)
            kacheln.addWidget(box, 1)
            werte[kn] = wl
        v.addLayout(kacheln)
        fuss = QLabel(t("Not touched: characters and their ticks, quantities, "
                        "structures, freight."))
        fuss.setWordWrap(True)
        fuss.setStyleSheet(f"color:{theme.MUTED};")
        v.addWidget(fuss)
        if (erg or {}).get("gesichert"):
            sich = QLabel("\u2713  " + t("Saved into this build plan."))
            sich.setStyleSheet(f"color:{theme.GREEN};")
            v.addWidget(sich)
            self._bd_auto_plan_sich_lbl = sich
        knopf_zeile = QHBoxLayout()
        knopf_zeile.addStretch(1)
        zu = QPushButton(t("OK"))
        zu.setMinimumHeight(32)
        zu.setMinimumWidth(90)
        zu.setDefault(True)
        zu.clicked.connect(lambda: dlg.accept())
        knopf_zeile.addWidget(zu)
        v.addLayout(knopf_zeile)
        self._bd_auto_plan_dlg = dlg                 # b-Suite
        self._bd_auto_plan_tbl = tbl
        self._bd_auto_plan_werte = werte
        return dlg

    @staticmethod
    def _auto_dec_text(schnell, dec_ziel):
        """EINE Stelle fuer die Zeile "Decryptors: ..." (Meldungstext und
        Ergebnisfenster): welches Auto-Decryptor-Ziel am Ende gilt."""
        if not schnell:
            return t("Decryptors: most profit")
        if dec_ziel == "zeit":
            return t("Decryptors: fastest build")
        if dec_ziel == "runs":
            return t("Decryptors: fewest build slots (about as fast, far fewer "
                     "rounds to restart)")
        return t("Decryptors: most profit (the faster ones were not faster or "
                 "dropped the margin below your target)")

    def _auto_bauplan_lage(self, key):
        """Was der Bauplan JETZT zeigt: (Stufe, Gewinn, Marge %, Bauzeit s).
        Ohne Verkaufspreis gibt es weder Gewinn noch Marge (None)."""
        marge = getattr(self, "_bd_marge_stand", None)
        gewinn = None
        if marge is not None:
            gewinn = (getattr(self, "_bd_rechnung_stand", None) or {}).get("profit")
        # (emm1082) die Gesamtzeit MIT Wartezeit auf die T2-Kopien, wenn sie
        # bekannt ist - sonst die reine Bauzeit.
        return (key, gewinn, marge,
                float(getattr(self, "_bd_gesamtzeit_s", None)
                      or getattr(self, "_bd_last_sched_seconds", 0) or 0))

    def _auto_lage_verteilt(self, key):
        """Die Lage ABLESEN, nachdem die Invention-Jobs verteilt sind
        (emm1295). Nutzer 06.12.2026 zum Fenster von "Auto build plan"
        (Rhea x10: viermal 255 d 14 h 42 m in der Tabelle, 173 d im Plan):
        "auf dem popup hatte ich viel mehr Bauzeit angezeigt als dass sie
        effektiv nacher war im Bauplan selbst".

        GEMESSEN an der Datenkopie: die Gesamtzeit ist max(alles vor dem
        Endprodukt, Copying + Invention) + Endprodukt (`plan_gesamtzeit`).
        Unverteilt lief die Invention auf einem Slot (108 d) und deckte jede
        Stufe zu - verteilt wurde erst in Schritt 4, NACH dem Vergleich. Die
        Tabelle zeigte deshalb Zeiten, die es im Plan nie gibt, und der
        Vergleich der Decryptoren kippte (unverteilt gewann "fewest build
        slots" mit 241 d gegen 255 d; verteilt war es mit 160 d gegen 154 d
        die langsamste Wahl). Jetzt gilt fuer JEDE Ablesung in Schritt 2 und
        3: erst verteilen (`_inv_auto_verteilen`, der Knopf im
        Invention-Reiter), dann lesen. Ein Fehler beim Verteilen bricht den
        Lauf nicht ab - dann wird gelesen, was da ist."""
        try:
            self._inv_auto_verteilen()
        except Exception as _e1295:
            self._log_exception("Auto build plan: spread invention jobs",
                                str(_e1295))
        # Ohne Frist (z. B. "End product only": nichts laeuft vor den
        # Endprodukten) stellt das Verteilen nur die Regler - der
        # Science-Block wird 150 ms SPAETER neu gezeichnet. Hier dreht keine
        # Ereignisschleife: JETZT zeichnen (`_science_jetzt`, emm1230), sonst
        # liest die Ablesung die unverteilte Zeit (gemessen: 255 d statt
        # 154 d).
        self._science_jetzt()
        return self._auto_bauplan_lage(key)

    def _auto_dec_stand(self):
        """Welche Decryptoren (und T3-Relics) GERADE gewaehlt sind - als
        vergleichbarer Stand (emm1298). `_auto_bauplan` merkt ihn sich vor
        dem Stufenvergleich und sieht nach der Decryptor-Wahl nach, ob die
        Tabelle noch zu dem passt, was eingestellt ist."""
        return (dict(getattr(self, "_bd_decryptor_map", None) or {}),
                dict(getattr(self, "_bd_relic_map", None) or {}))

    def _auto_bauplan_runden(self):
        """Wie viele RUNDEN hat der Runplaner gerade hoechstens (je
        Charakter und Stufe)? Aus `_bd_last_waves`, derselben Quelle, aus
        der die Zeilen "round 2, round 3 ..." entstehen. 0 = unbekannt."""
        try:
            return max((len(_v or ()) for _v in
                        (getattr(self, "_bd_last_waves", None) or {}).values()),
                       default=0)
        except (TypeError, AttributeError):
            return 0

    def _auto_bauplan(self, ziel="profit"):
        """"AUTO BUILD PLAN" (emm1061, Nutzer 27.11.2026): stellt den ganzen
        Plan in einem Zug ein - mit den Schaltern, die es schon gibt, in
        dieser Reihenfolge:
          1. Reprocessing: Compressed ore AN ("vergiss nicht auch compressed
             Ores mit hinein zu nehmen"); Unrefined reactions AN bei "most
             profit", AUS bei "fastest" (sie laufen doppelt so lange).
          2. Fertigungstiefe: JEDE Stufe einmal wirklich umschalten und
             ablesen (Gewinn, Marge, Bauzeit des Runplaners - seit emm1295
             MIT verteilten Invention-Jobs, `_auto_lage_verteilt`), dann
             `mw_helpers.auto_plan_tiefe` waehlen lassen.
          3. Auto-Decryptor ("profit" bzw. "zeit"); faellt die Marge mit den
             schnellen Decryptoren unter die Grenze, zurueck auf "profit".
             Haben sich die Decryptoren dabei GEAENDERT, werden alle Stufen
             damit NEU abgelesen und die Stufe neu gewaehlt (emm1298) - die
             Tabelle im Ergebnisfenster gilt fuer das, was eingestellt ist.
          4. Invention-Jobs verteilen.
        NICHT ANGEFASST (Nutzer woertlich: "ich will nicht das der Plan im
        Runplaner die chars selber verteilt welcher was macht"): Charaktere
        und ihre Haken, Mengen, Strukturen, Fracht, Speichern/Einfrieren.
        -> {"tiefe", "grund", "lagen", "text"} oder None (eingefroren)."""
        from PySide6.QtWidgets import QApplication as _QA
        from .mw_helpers import auto_plan_tiefe
        from .mw_helpers import auto_dec_schnell as mw_auto_dec_schnell
        if getattr(self, "_bd_frozen", None):
            self._auto_bauplan_melden(t(
                "Plan frozen \u2013 unfreeze it first, then Auto build plan can "
                "set it up."))
            return None
        if getattr(self, "_bd_full_rebuild", None) is None:
            return None
        try:
            grenze = float(self.settings.get("target_margin", 0) or 0)
        except (TypeError, ValueError):
            grenze = 0.0
        schnell = (ziel == "zeit")
        lagen = []
        dec_zurueck = False
        dec_ziel = "profit"
        _QA.setOverrideCursor(Qt.WaitCursor)
        try:
            self._auto_lade_schritt(t("Step 1 of 5: reprocessing"))
            # 1) Reprocessing - ueber die echten Haken (click = ihr Weg).
            for _cb, _soll in ((getattr(self, "_bd_reprocess_cb", None), True),
                               # (emm1079, Nutzer 27.11.2026: "auto build
                               # plan soll bitte nicht unrefined reactions
                               # waehlen") - in BEIDEN Zielen AUS.
                               (getattr(self, "_bd_unrefined_cb", None),
                                False)):
                try:
                    if (_cb is not None and _cb.isEnabled()
                            and bool(_cb.isChecked()) != bool(_soll)):
                        _cb.click()
                except RuntimeError:
                    pass
            # FESTE AUSGANGSLAGE (emm1083, Nutzer 27.11.2026: "jedesmal wenn
            # ich auto build druecke veraendert sich der totalprofit ins
            # negative immer ein wenig mehr"). GEMESSEN an der Datenkopie:
            # der 1. Druck auf "fastest" waehlte "From components"
            # (6,33 Mrd), der 2. "End product only" (5,61 Mrd) - die Stufen
            # wurden mit den Decryptoren bewertet, die GERADE eingestellt
            # waren (beim 2. Mal die des 1. Laufs). Jetzt beginnt jeder Lauf
            # gleich: tiefste Stufe, gewinnstaerkste Decryptoren - erst dann
            # werden die Stufen verglichen. Derselbe Plan ergibt damit immer
            # dasselbe Ergebnis, egal wie oft man drueckt.
            self._apply_depth(self._DEPTH_LEVELS[-1][0])
            self._inv_alle_besten("profit")
            _dec_tab1298 = self._auto_dec_stand()     # damit liest Schritt 2
            self._auto_lade_schritt(t("Step 2 of 5: production depth"))
            # 2) Fertigungstiefe - jede Stufe wirklich rechnen lassen.
            for _key, _lbl, _keys, _tip in self._DEPTH_LEVELS:
                self._apply_depth(_key)
                lagen.append(self._auto_lage_verteilt(_key))
            tiefe, grund = auto_plan_tiefe(lagen, ziel, grenze)
            if tiefe is not None and tiefe != lagen[-1][0]:
                self._apply_depth(tiefe)
            self._sync_depth_panel()
            self._auto_lade_schritt(t("Step 3 of 5: decryptors"))
            # 3) Decryptoren. Im Schnell-Modus BEIDE Ziele wirklich rechnen
            # und vergleichen (gemessen an der Kopie des Amarr-Plans: mit den
            # "schnellsten" Decryptoren stieg die Bauzeit von 4 d auf 8 d -
            # weniger Runs je Kopie heisst mehr Jobs). Die schnellen bleiben
            # nur, wenn sie WIRKLICH schneller sind und die Marge haelt.
            # (emm1076, Nutzer 27.11.2026 nach dem ersten echten Lauf:
            # "fastest build ist nicht unbedingt am schnellsten ... weil ich so
            # viele chars habe ist der autodecryptor 'fewest build slots'
            # schneller, weil ich somit mehrere Bauslots gleichzeitig belegen
            # kann und weniger Bau-Runden habe"). Deshalb wird nicht mehr EIN
            # Ziel angenommen: "zeit" UND "runs" werden wirklich gerechnet, und
            # es bleibt, was mit SEINEN Charakteren die kuerzeste Bauzeit gibt
            # und die Marge haelt - sonst die gewinnstaerksten.
            self._inv_alle_besten("profit")
            dec_ziel = "profit"
            if schnell:
                _bestes = self._auto_lage_verteilt(tiefe)
                # (emm1078) auch die RUNDEN zaehlen: bei etwa gleicher
                # Bauzeit gewinnt, wer weniger Neustarts von Hand braucht.
                _r_bestes = self._auto_bauplan_runden()
                _zuletzt = "profit"
                for _dz in ("zeit", "runs"):
                    self._inv_alle_besten(_dz)
                    _zuletzt = _dz
                    _lage = self._auto_lage_verteilt(tiefe)
                    _r_lage = self._auto_bauplan_runden()
                    if mw_auto_dec_schnell(_bestes, _lage, grenze,
                                           _r_bestes, _r_lage):
                        _bestes, _r_bestes, dec_ziel = _lage, _r_lage, _dz
                if _zuletzt != dec_ziel:
                    self._inv_alle_besten(dec_ziel)
                dec_zurueck = (dec_ziel == "profit")
            # DIE TABELLE GILT FUER DIE DECRYPTOREN, DIE AM ENDE EINGESTELLT
            # SIND (emm1298, Nutzer 06.12.2026, Rhea x10: Tabelle viermal
            # 153 d 22 h 21 m, Kachel darunter und Plan 140 d 1 h 7 m:
            # "Bauzeit stimmt immernoch nicht ueberein wie im Popup Fenster
            # und hinten Buildtime 140 zu 153 Tage"). GEMESSEN an der
            # Datenkopie, dieselben Zahlen: Schritt 2 las die Stufen mit den
            # gewinnstaerksten Decryptoren (153 d 22 h 21 m), Schritt 3
            # stellte danach die schnellen ein (140 d 1 h 7 m) - die Tabelle
            # zeigte also eine Einstellung, die es am Ende nicht mehr gab.
            # Jetzt: hat Schritt 3 die Decryptoren geaendert, werden ALLE
            # Stufen damit neu abgelesen (die gewaehlte zuletzt - dann steht
            # sie schon) und die Stufe mit DERSELBEN Regel neu gewaehlt. Die
            # Decryptoren bleiben dabei, wie sie sind (keine zweite Runde -
            # sonst liefe Tabelle und Einstellung wieder auseinander).
            if tiefe is not None and self._auto_dec_stand() != _dec_tab1298:
                _neu1298 = {}
                for _k1298 in ([_l[0] for _l in lagen if _l[0] != tiefe]
                               + [tiefe]):
                    self._apply_depth(_k1298)
                    _neu1298[_k1298] = self._auto_lage_verteilt(_k1298)
                lagen = [_neu1298[_l[0]] for _l in lagen]
                _t1298, _g1298 = auto_plan_tiefe(lagen, ziel, grenze)
                if _t1298 is not None:
                    grund = _g1298
                    if _t1298 != tiefe:
                        tiefe = _t1298
                        self._apply_depth(tiefe)
                self._sync_depth_panel()
            self._auto_lade_schritt(t("Step 4 of 5: invention jobs"))
            # 4) Invention-Jobs verteilen
            self._inv_auto_verteilen()
            self._science_jetzt()          # emm1295: s. `_auto_lage_verteilt`
            self._auto_lade_schritt(t("Step 5 of 5: extra T1 copies"))
            # 5) Zusatzkopien fuer den T1-Bau - NUR im Schnell-Modus und nur,
            # wenn der Plan dadurch kuerzer wird (emm1124).
            _zus1124 = None
            if schnell:
                try:
                    _zus1124 = self._auto_zusatz()
                except Exception as _az_e:
                    self._log_exception("Auto build plan: extra copies",
                                        str(_az_e))
        finally:
            _QA.restoreOverrideCursor()
        for _punkt in ("repro", "tiefe"):
            self._cl_merken(_punkt)
        _namen = {k: t(l) for k, l, _k, _tp in self._DEPTH_LEVELS}
        _jetzt = self._auto_bauplan_lage(tiefe)
        # (emm1298) die Zeile der GEWAEHLTEN Stufe ist der Endstand - nach
        # Schritt 4 und 5 (Zusatzkopien koennen den Plan noch kuerzen). So
        # steht in der Tabelle dieselbe Zahl wie in den Kacheln darunter und
        # in "Build time" des Plans.
        if tiefe is not None:
            lagen = [(_jetzt if _l[0] == tiefe else _l) for _l in lagen]
        _zeilen = []
        for _key, _gew, _mar, _sek in lagen:
            if _gew is None or _mar is None:
                _zeilen.append(t("{name}: no sell price \u2013 not rated").format(
                    name=_namen.get(_key, _key)))
            else:
                _zeilen.append(t(
                    "{name}: profit {p} \u00b7 margin {m} % \u00b7 build time {z}"
                ).format(name=_namen.get(_key, _key), p=isk(_gew),
                         m=f"{float(_mar):.1f}", z=self._fmt_dur(_sek)))
        _kopf = (t("Fastest way that still pays (margin at least {g} %)").format(
                     g=f"{grenze:g}") if schnell else t("Most profit"))
        _teile = [_kopf, ""]
        if tiefe is None:
            _teile.append(t("No sell price \u2013 the production depth was not "
                            "changed."))
        else:
            _teile.append(t("Production depth set to: {name}").format(
                name=_namen.get(tiefe, tiefe)))
        if schnell and grund == "none" and tiefe is not None:
            _teile.append(t(
                "No depth reaches your target margin of {g} % \u2013 the most "
                "profitable one was taken.").format(g=f"{grenze:g}"))
        _teile += [""] + _zeilen + [""]
        _teile.append(t("Compressed ore: on \u00b7 Unrefined reactions: off"))
        _teile.append(self._auto_dec_text(schnell, dec_ziel))
        _teile.append(t("Invention jobs: spread over your science slots"))
        if schnell and _zus1124 is not None:
            _teile.append(t("Extra T1 copies for building: on ({n} item(s))"
                            ).format(n=_zus1124) if _zus1124 else t(
                "Extra T1 copies for building: off (would not shorten "
                "the plan)"))
        if _jetzt[1] is not None and _jetzt[2] is not None:
            _teile += ["", t("Now: profit {p} \u00b7 margin {m} % \u00b7 build "
                             "time {z}").format(
                p=isk(_jetzt[1]), m=f"{float(_jetzt[2]):.1f}",
                z=self._fmt_dur(_jetzt[3]))]
        _teile += ["", t("Not touched: characters and their ticks, quantities, "
                         "structures, freight.")]
        # (emm1085) erst die Auswahl merken, dann speichern - `_save_plan`
        # schreibt `auto_wahl` mit.
        self._auto_wahl_merken("plan", str(ziel))
        self._auto_wahl_merken("dec", str(dec_ziel or "profit"))
        gesichert = self._auto_plan_sichern()
        if gesichert:
            _teile.append(t("Saved into this build plan."))
        text = "\n".join(_teile)
        erg = {"tiefe": tiefe, "grund": grund, "lagen": lagen, "text": text,
               "dec_zurueck": dec_zurueck, "dec_ziel": dec_ziel,
               "ziel": ziel, "grenze": grenze,
               "now": _jetzt, "gesichert": gesichert}
        self._bd_auto_plan_erg = erg
        # (emm1206) erst die aufgestaute Arbeit, dann das Ergebnisfenster.
        self._auto_lade_ausklang()
        self._auto_bauplan_melden(text, erg)
        return erg

    def _inv_auto_dec_waehlen(self, index):
        """Auswahl im Auto-Decryptor-Dropdown (emm1060): das Ziel des Eintrags
        ausfuehren (`_inv_alle_besten`). Seit emm1065 BLEIBT die Auswahl im
        Dropdown stehen (Nutzer: "anzeigen ... was gewaehlt wurde") und wird
        am Plan gemerkt. -> Anzahl geaenderter Karten."""
        cb = getattr(self, "_bd_inv_auto_cb", None)
        ziel = None
        try:
            ziel = cb.itemData(int(index)) if cb is not None else None
        except (RuntimeError, TypeError, ValueError):
            ziel = None
        if not ziel:
            return 0
        try:
            return self._inv_alle_besten(str(ziel))
        finally:
            self._auto_wahl_merken("dec", str(ziel))
            self._auto_wahl_zeigen()

    def _inv_alle_besten(self, ziel="profit"):
        """"Best Decryptor for all Blueprints" (Nutzer 26.09.2026).

        `ziel` (emm988): "profit" (niedrigste Gesamtkosten, wie bisher),
        "runs" (meiste Runs je erfundener Kopie = wenigste Bauslots) oder
        "zeit" (kuerzeste Bauzeit) - die Auswahl trifft
        `mw_helpers.decryptor_nach_ziel` aus DERSELBEN Rangliste.

        NACHEINANDER, nicht gleichzeitig: die Rangliste jeder Karte rechnet den
        GANZEN Plan (Materialkosten haengen an der ME aller erfundenen Teile).
        Nach jeder Wahl stehen deshalb die neuen Decryptoren schon in
        `_bd_opts`, die naechste Karte rechnet damit weiter. Am Ende EIN
        Neuaufbau statt einer je Karte (jede Combo-Aenderung loeste sonst
        einen eigenen aus - bei 5 Karten 5 volle Rechnungen)."""
        if self._inv_gesperrt():                         # emm1181
            return
        from PySide6.QtWidgets import QApplication as _QA
        _rang = dict(getattr(self, "_bd_inv_rang", None) or {})
        _alle = len(getattr(self, "_bd_inv_combos", None) or {})
        _lbl = getattr(self, "_bd_inv_alle_lbl", None)
        _geaendert = 0
        _QA.setOverrideCursor(Qt.WaitCursor)
        try:
            for _bp, (_fn, _dl) in _rang.items():
                try:
                    _ranked = _fn()
                except Exception as _e:
                    self._log_exception("Best Decryptor for all", str(_e))
                    continue
                if not _ranked:
                    continue
                from .mw_helpers import decryptor_nach_ziel as _dnz988
                _sieger = _dnz988(_ranked, dict(_dl), ziel)
                _name = _sieger["name"]
                _dv = next((v for n, v in _dl if n == _name), None)
                if _dv is None:
                    continue
                # T3 (emm827): der Gewinner traegt ggf. auch die beste
                # Relic-Qualitaet (die Rangliste rechnet Quelle x Decryptor).
                _rel = _sieger.get("relic")
                if (self._bd_decryptor_map.get(_bp) != _name
                        or (_rel is not None
                            and (getattr(self, "_bd_relic_map", None) or {})
                            .get(int(_bp)) != int(_rel))):
                    _geaendert += 1
                self._bd_dec_bestaetigt = set(getattr(self, "_bd_dec_bestaetigt", None) or ())
                self._bd_dec_bestaetigt.add(int(_bp))
                self._bd_decryptor_map[_bp] = _name
                self._bd_opts.setdefault("inv_decryptor_map", {})[_bp] = _dv
                if _rel is not None:
                    self._bd_relic_map = getattr(self, "_bd_relic_map", None) or {}
                    self._bd_relic_map[int(_bp)] = int(_rel)
                    self._bd_opts.setdefault("inv_relic_map", {})[int(_bp)] = int(_rel)
                    # Per Knopf gewaehlt -> gilt als bestaetigt (emm830).
                    self._bd_relic_bestaetigt = set(
                        getattr(self, "_bd_relic_bestaetigt", None) or ())
                    self._bd_relic_bestaetigt.add(int(_bp))
        finally:
            _QA.restoreOverrideCursor()
        _cb = getattr(self, "_bd_full_rebuild", None)
        if _cb is not None:
            _cb()
        # RUECKMELDUNG (Nutzer 26.09.2026: "der Knopf macht nichts"). Bei ihm
        # stand die einzige erfundene Karte schon auf ihrem besten Decryptor,
        # die andere hatte "Own BPC" - also aenderte sich sichtbar nichts. Jetzt
        # sagt die Seitenleiste, was geschah: gewechselt / schon beste /
        # uebersprungen. Jede Blaupause bekommt IHREN besten Decryptor.
        if _lbl is not None:
            try:
                _lbl.setText((t(
                    "Checked {n} blueprint(s): {chg} changed, {same} already on "
                    "their best decryptor, {skip} skipped (Own BPC).")
                    if ziel not in ("runs", "zeit", "chance") else t(
                    "Checked {n} blueprint(s): {chg} changed, {same} "
                    "unchanged, {skip} skipped (Own BPC).")).format(
                        n=len(_rang), chg=_geaendert,
                        same=len(_rang) - _geaendert,
                        skip=max(0, _alle - len(_rang))))
                _lbl.show()
            except RuntimeError:
                pass
        return _geaendert

    # REIHENFOLGE DER BAU-STUFEN in der Blaupausen-Warnzeile - dieselbe wie
    # `_stage_order` im Blaupausen-Reiter (main_window). Die Werte sind die
    # SCHLUESSEL, die dort vergeben werden; angezeigt wird uebersetzt.
    # de_scan4: aus - Stufen-SCHLUESSEL, Anzeige via _kategorie_anzeige
    # de_scan2: aus
    _BP_STUFEN_FOLGE = ("Endprodukt", "Komponente", "H\u00fcllen", "Fuel", "Tools",
                        "Reaktion \u00b7 Stufe 1", "Reaktion \u00b7 Stufe 2",
                        "Reaktion")
    # de_scan2: an
    # de_scan4: an

    @classmethod
    def _bp_stufen_liste(cls, by_stage):
        """Aufschluesselung "Stufe Anzahl" fuer die Blaupausen-Warnzeile.

        SITZUNG 17 (Nutzer: "warum sollte man sie nicht korrigieren?"): die
        alte Fassung kannte nur "Endprodukt"/"Komponente"/"Reaktion". Die
        Stufen heissen laengst "Reaktion \u00b7 Stufe 1/2", "H\u00fcllen", "Fuel",
        "Tools" - die fielen STILL heraus. Nachgestellt: 7 fehlende
        Blaupausen, angezeigt wurde "Components 3".

        Unbekannte Stufen werden HINTEN ANGEHAENGT statt weggelassen (Regel 3:
        lieber ein Eintrag zu viel als ein verschwiegener) - kommt je eine neue
        Stufe dazu, steht sie da, auch bevor jemand die Reihenfolge pflegt.
        """
        folge = [s for s in cls._BP_STUFEN_FOLGE if (by_stage or {}).get(s)]
        folge += sorted(s for s in (by_stage or {})
                        if by_stage.get(s) and s not in cls._BP_STUFEN_FOLGE)
        # Doppelpunkt: "Reaktion \u00b7 Stufe 1: 2" - ohne ihn las sich die Stufe
        # und die Anzahl wie eine Zahl ("Stufe 1 2").
        return [f"{cls._kategorie_anzeige(s)}: {by_stage[s]}" for s in folge]

    def _ist_fuel_block(self, tid, groups, reaction_products):
        """Ist dieses Item ein Fuel Block? EINE Wahrheit (Arbeitsregel 9):
        derselbe Klassifizierer wie im Materialien-Baum und im Blueprints-Tab
        (`_category_key` -> "fuel_blocks"), nicht ein zweiter Gruppennamen-
        Vergleich, der davon abdriften kann.

        Gebraucht fuer die eigene Runplaner-Stufe VOR den Reaktionen: Fuel
        Blocks sind FERTIGUNGS-Jobs und landeten deshalb bei den Komponenten -
        also hinter den Reaktionen, die sie verbrauchen (Nutzer, Sitzung 8:
        "Oxygen Fuel Block müsste ich vor Reactions bauen").
        """
        if tid in (reaction_products or set()):
            return False
        try:
            return self._category_key(
                tid, (groups or {}).get(tid, ""), False) == "fuel_blocks"
        except Exception as _err:
            self._log_exception("Runplaner: Fuel-Erkennung", str(_err))
            return False
    # REGLER "INVENTION JOBS AT ONCE" BLEIBT STEHEN (emm328, Nutzer 02.10.2026:
    # "Regler nach rechts geschoben, Plan zugemacht und wieder aufgemacht, dann
    # waren die Regler wieder ganz links - es soll speichern wo es war. Ein
    # neuer Plan startet aber immer ganz links"). Gemerkt je Blaupause im
    # gespeicherten Plan ("inv_split"), SOFORT beim Ziehen - wie die Felder je
    # Ende (`_multi_je_ende_merken`): beim eingefrorenen Plan drueckt man
    # "Save" nicht. Der Regler aendert nur die Aufteilung der Kopien, nie die
    # Einkaufsliste - darum darf er auch am eingefrorenen Plan geschrieben werden.
    @staticmethod
    def _inv_split_aus_plan(p):
        out = {}
        for k, v in ((p or {}).get("inv_split") or {}).items():
            try:
                if int(v) >= 1:
                    out[int(k)] = int(v)
            except (TypeError, ValueError):
                continue
        return out

    def _inv_split_fuer_plan(self):
        """Regler-Stand als speicherbares {"bp_id": Kopien}."""
        d = getattr(self, "_bd_inv_split", None)
        return {str(int(k)): int(v) for k, v in
                (d if isinstance(d, dict) else {}).items()}

    # ------------------------------------------------------------------
    # CHECKLISTE IM BAUPLAN (emm1044, Nutzer 26.11.2026: "Ich moechte gerne
    # eine Checklist einfuehren die sich selbst aktualisiert ... man soll auf
    # die Fragen klicken koennen und wenn man das tut fuehrt der Bauplan
    # einem dahin wo der jeweilige Punkt ist und laesst die region oder den
    # knopf blinken ... standardmaessig ist sie an - schaltet man sie jedoch
    # einmal aus, bleibt sie ausgeschaltet ... Es soll sehr offensichtlich
    # sein CHECKLIST"). NUR ANZEIGE: die Fragen lesen den Zustand, sie
    # stellen nichts ein. Die Regeln stehen in `mw_helpers.checkliste_stand`.
    # de_scan3: aus  (englische Schluessel, t() erst beim Anzeigen)
    _CL_FRAGEN = {
        "tiefe": ("Production depth set?",
                  "Not clicked in this plan yet - the pre-selected stage "
                  "under Production depth applies."),
        "repro": ("Reprocessing set?",
                  "Default: minerals are bought - no compressed ore, no "
                  "unrefined reactions."),
        "fracht": ("Freight cost set?",
                   "Default: no freight cost is calculated."),
        "decryptor": ("Decryptor chosen?",
                      "Default: no decryptor."),
        "invzeit": ("Invention time set?",
                    "Default: 1 invention job at a time (long invention "
                    "time)."),
        "einkauf": ("Materials bought?",
                    "Detected when you click Create shopping list or "
                    "freeze the plan."),
        "frost": ("Plan frozen?",
                  "Freeze the plan once the purchase is done - then its "
                  "numbers stay fixed."),
        "gespeichert": ("Plan saved?",
                        "Not saved yet - without saving the plan is gone "
                        "when you close it."),
    }
    # de_scan3: an
    CL_TAKT_MS = 1000
    # PUNKTE MIT VOREINSTELLUNG (emm1045, Nutzer 26.11.2026: "zeige bei
    # dingen die Voreingestellt sind, also nicht mit strikt NEIN beantwortet
    # werden koennen, -standard-"). Dort ist "nicht angefasst" kein Nein -
    # es gilt eine Vorgabe. Einkauf, Einfrieren und Speichern haben keine.
    CL_MIT_STANDARD = ("tiefe", "repro", "fracht", "decryptor", "invzeit")

    def _cl_fakten(self):
        """Der Zustand des offenen Plans fuer `checkliste_stand`."""
        from .. import config as _cfg
        s = self.settings
        inv = False
        tabs = getattr(self, "_bd_tabs_w", None)
        try:
            inv = tabs is not None and any(
                "Invention" in tabs.tabText(_i) for _i in range(tabs.count()))
        except RuntimeError:
            inv = False
        combos = dict(getattr(self, "_bd_inv_combos", None) or {})
        best = set(getattr(self, "_bd_dec_bestaetigt", None) or ())
        dmap = dict(getattr(self, "_bd_decryptor_map", None) or {})
        dec = bool(combos) and all(
            (b in best) or (dmap.get(b) not in (None, "", _cfg.KEIN_DECRYPTOR))
            for b in combos)
        try:
            fracht = (float(s.get("bau_transport_rate", 0) or 0)
                      + float(s.get("bau_transport_trip_cost", 0) or 0))
        except (TypeError, ValueError):
            fracht = 0.0
        return {"hand": dict(getattr(self, "_bd_cl_hand", None) or {}),
                "beruehrt": set(getattr(self, "_bd_cl", None) or ()),
                "repro_an": bool(s.get("bau_reprocess_on"))
                or bool(s.get("bau_unrefined_on")),
                "fracht": fracht,
                "invention": inv,
                "decryptor_alle": dec,
                "inv_split": bool(getattr(self, "_bd_inv_split", None)),
                "frost": bool(getattr(self, "_bd_frozen", None)),
                "gespeichert": getattr(self, "_bd_open_plan_id", None) is not None}

    def _cl_bauen(self):
        """Die Karte CHECKLIST. Bauen ja, anzeigen entscheidet der Aufrufer
        (erst NACH dem Einhaengen verstecken - b8-Falle)."""
        from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout,
                                       QLabel, QPushButton, QVBoxLayout)
        from PySide6.QtCore import Qt
        from .mw_helpers import CHECKLISTE
        karte = QFrame()
        karte.setObjectName("ChecklistCard")
        karte.setStyleSheet(
            f"QFrame#ChecklistCard{{background:{theme.PANEL2}; "
            f"border:2px solid {theme.AMBER}; border-radius:{theme.RAD};}}")
        v = QVBoxLayout(karte)
        v.setContentsMargins(10, 5, 8, 6); v.setSpacing(2)
        kopf = QHBoxLayout(); kopf.setContentsMargins(0, 0, 0, 0); kopf.setSpacing(8)
        titel = QLabel(t("CHECKLIST"))
        titel.setStyleSheet(
            f"color:{theme.AMBER}; font-size:15px; font-weight:800; "
            f"letter-spacing:2px; border:none; background:transparent;")
        kopf.addWidget(titel)
        zaehl = QLabel("")
        zaehl.setStyleSheet(
            f"color:{theme.TEXT}; font-size:13px; font-weight:700; "
            f"border:none; background:transparent;")
        kopf.addWidget(zaehl)
        kopf.addStretch()
        zu = QPushButton()
        zu.setIcon(icons.icon("close"))
        zu.setFixedSize(22, 22)
        zu.setCursor(Qt.PointingHandCursor)
        zu.setStyleSheet("QPushButton{border:none; background:transparent; padding:0;}")
        zu.setToolTip(t(
            "Hide the checklist - it stays hidden for every build plan. "
            "Bring it back under Tools - Checklist."))
        zu.clicked.connect(lambda *_a: self._cl_schalten(False))
        kopf.addWidget(zu)
        v.addLayout(kopf)
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(16); grid.setVerticalSpacing(0)
        btns = {}

        class _ClKnopf(QPushButton):
            """Frage der Checkliste: Linksklick fuehrt hin, RECHTSKLICK
            schaltet die Antwort von Hand um (emm1046). Kein Kontextmenue -
            der Rechtsklick IST die Handlung."""
            rechts = None

            def mouseReleaseEvent(self, e):
                if e.button() == Qt.RightButton and self.rechts is not None:
                    self.rechts()
                    e.accept()
                    return
                super().mouseReleaseEvent(e)
        for _i, _key in enumerate(CHECKLISTE):
            b = _ClKnopf()
            b.setCursor(Qt.PointingHandCursor)
            b.setFlat(True)
            b.clicked.connect(lambda _c=False, _k=_key: self._cl_gehe(_k))
            # RECHTSKLICK = von Hand umschalten (emm1046)
            b.rechts = (lambda _k=_key: self._cl_hand(_k))
            grid.addWidget(b, _i % 4, _i // 4)
            btns[_key] = b
        v.addLayout(grid)
        self._bd_cl_btns = btns
        self._bd_cl_zaehl = zaehl
        self._bd_cl_zu = zu
        # SIE AKTUALISIERT SICH SELBST: ein Sekundentakt, der an der Karte
        # haengt und mit ihr stirbt. Acht Texte setzen kostet nichts, und so
        # braucht nicht jede der ~15 Stellen, die einen Zustand aendern,
        # einen eigenen Aufruf (eine vergessene waere eine stehengebliebene
        # Antwort).
        tm = QTimer(karte)
        tm.setInterval(self.CL_TAKT_MS)
        tm.timeout.connect(lambda: self._cl_refresh())
        tm.start()
        self._bd_cl_takt = tm
        self._cl_refresh()
        return karte

    def _cl_refresh(self):
        """Antworten neu lesen und anzeigen. Liefert {punkt: ja}."""
        from .mw_helpers import checkliste_stand
        btns = getattr(self, "_bd_cl_btns", None) or {}
        try:
            stand = dict(checkliste_stand(self._cl_fakten()))
        except Exception:
            return {}
        _hand = dict(getattr(self, "_bd_cl_hand", None) or {})
        try:
            for _key, b in btns.items():
                if _key not in stand:
                    b.hide()
                    continue
                ja = bool(stand[_key])
                frage, nein_tip = self._CL_FRAGEN[_key]
                if b.isHidden():
                    b.show()
                _vonhand = _key in _hand
                _zust = f"{int(ja)}{int(_vonhand)}"
                if b.property("cl_zustand") == _zust and b.text():
                    continue                     # nichts geaendert
                b.setProperty("cl_zustand", _zust)
                # eine Hand-Antwort ist ein klares Ja/Nein, nie "Standard"
                _std = ((not ja) and _key in self.CL_MIT_STANDARD
                        and not _vonhand)
                b.setText(t(frage) + "  " + (
                    t("Yes") if ja else t("Default") if _std else t("No")))
                _farbe = (theme.GREEN if ja else theme.TEXT if _std
                          else theme.AMBER)
                b.setIcon(icons.icon(
                    "check" if ja else "minus" if _std else "close",
                    farbe=_farbe))
                b.setStyleSheet(
                    f"QPushButton{{text-align:left; border:none; "
                    f"background:transparent; padding:1px 4px; font-size:13px; "
                    f"font-weight:{'500' if ja else '700'}; color:{_farbe};}}"
                    f"QPushButton:hover{{color:{theme.CYAN};}}")
                b.setToolTip(
                    (t("Set by hand.") + "\n" if _vonhand
                     else "" if ja else t(nein_tip) + "\n")
                    + t("Click: shows you where this is set.") + "\n"
                    + t("Right-click: switch the answer by hand."))
            _z = getattr(self, "_bd_cl_zaehl", None)
            if _z is not None:
                _z.setText(f"{sum(1 for x in stand.values() if x)} / {len(stand)}")
        except RuntimeError:
            pass
        return stand

    def _cl_merken(self, punkt):
        """Der Nutzer hat einen Punkt selbst angefasst. Steht am Plan
        (`checkliste`), bei einem gespeicherten Plan sofort."""
        cl = set(getattr(self, "_bd_cl", None) or ())
        if punkt in cl:
            return
        cl.add(punkt)
        self._bd_cl = cl
        pid = getattr(self, "_bd_open_plan_id", None)
        if pid is not None:
            for p in (self.settings.get("bau_saved_plans", []) or []):
                if p.get("id") == pid:
                    p["checkliste"] = sorted(cl)
                    from .. import config as _cfg
                    _cfg.save_settings_async(self.settings)
                    break
        self._cl_refresh()

    def _cl_hand(self, punkt):
        """Rechtsklick: die Antwort von Hand umdrehen (Regel in
        `mw_helpers.checkliste_hand_umschalten`). Gehoert zum Plan
        (`checkliste_hand`), bei einem gespeicherten Plan sofort."""
        from .mw_helpers import checkliste_hand_umschalten
        hand = checkliste_hand_umschalten(self._cl_fakten(), punkt)
        self._bd_cl_hand = hand
        pid = getattr(self, "_bd_open_plan_id", None)
        if pid is not None:
            for p in (self.settings.get("bau_saved_plans", []) or []):
                if p.get("id") == pid:
                    p["checkliste_hand"] = dict(hand)
                    from .. import config as _cfg
                    _cfg.save_settings_async(self.settings)
                    break
        return self._cl_refresh()

    def _cl_schalten(self, an):
        """Checkliste zeigen/verstecken - gemerkt fuer ALLE Plaene."""
        an = bool(an)
        self.settings["bau_checkliste_an"] = an
        from .. import config as _cfg
        _cfg.save_settings_async(self.settings)
        try:
            k = getattr(self, "_bd_cl_karte", None)
            if k is not None:
                k.setVisible(an)
            a = getattr(self, "_bd_cl_act", None)
            if a is not None and a.isChecked() != an:
                a.setChecked(an)
        except RuntimeError:
            pass

    def _cl_karte_mit_titel(self, titel):
        """Die Klapp-Karte mit diesem (uebersetzten) Titel im offenen
        Bauplan; klappt sie auf. None, wenn es sie nicht gibt."""
        from PySide6.QtWidgets import QFrame, QPushButton
        dlg = getattr(self, "_bd_dialog", None)
        if dlg is None:
            return None
        for b in dlg.findChildren(QPushButton):
            if b.isCheckable() and (b.text() or "").strip().endswith(titel):
                if not b.isChecked():
                    b.click()
                # Die Karte ist der QFrame um den Kopf. Bei einem schmalen
                # Kopf (compact_header, z. B. "Freight cost") sitzt der Knopf
                # in einem Halter ueber die ganze Breite - dann blinkt der
                # Knopf selbst, nicht der leere Streifen daneben.
                _p = b.parentWidget()
                return _p if isinstance(_p, QFrame) else b
        return None

    def _cl_gehe(self, punkt):
        """Klick auf eine Frage: zum Ort fuehren und ihn blinken lassen."""
        tabs = getattr(self, "_bd_tabs_w", None)

        def _reiter(name):
            try:
                for _i in range(tabs.count()):
                    if name in tabs.tabText(_i):
                        tabs.setCurrentIndex(_i)
                        return True
            except (RuntimeError, AttributeError):
                pass
            return False
        w = None
        try:
            if punkt == "tiefe":
                _reiter(t("Recipe structure"))
                w = self._cl_karte_mit_titel(t("Production depth")) \
                    or getattr(self, "_bd_karte_tiefe", None)
            elif punkt == "repro":
                _reiter(t("Recipe structure"))
                w = self._cl_karte_mit_titel(t("Reprocessing"))
            elif punkt == "fracht":
                _tg = getattr(self, "_bd_details_toggle", None)
                if _tg is not None and not _tg.isChecked():
                    _tg.setChecked(True)
                w = self._cl_karte_mit_titel(t("Freight cost"))
            elif punkt == "decryptor":
                _reiter("Invention")
                # DIE GANZE GRUPPE (emm1047, Nutzer 26.11.2026: "lass bei
                # Decryptor nicht nur auto decryptor most profit blinken
                # sondern die ganze karte Buy or not mit allen Auto
                # Decryptoren drin"): Karte + alle Auto-Decryptor-Knoepfe,
                # `_cl_blinken` legt EINEN Rahmen um alle.
                w = [x for x in (
                    [self._cl_karte_mit_titel(t("Buy or not?"))]
                    + list((getattr(self, "_bd_inv_ziel_btns", None)
                            or {}).values())) if x is not None] or None
            elif punkt == "invzeit":
                _reiter("Invention")
                for _bp, _d in (getattr(self, "_bd_inv_split_w", None) or {}).items():
                    w = (_d or {}).get("slider")
                    if w is not None:
                        break
            elif punkt == "einkauf":
                _reiter(t("Materials"))
                w = getattr(self, "_bd_mat_copy_btn", None)
            elif punkt == "frost":
                w = getattr(self, "_bd_frozen_btn", None)
            elif punkt == "gespeichert":
                w = getattr(self, "_bd_save_btn", None)
        except RuntimeError:
            w = None
        self._bd_cl_ziel = (punkt, w)                    # b-Suite
        if w is not None:
            # erst blinken, wenn Reiter/Karte umgeschaltet und gelegt sind
            QTimer.singleShot(150, lambda: self._cl_blinken(w))
        return w

    CL_BLINK_MS = 280
    CL_BLINK_SCHLAEGE = 10
    FRACHT_BLINK_SCHLAEGE = 4      # an-aus-an-aus = zweimal blinken

    def _fracht_einrichten(self):
        """Knopf neben der Fracht-Warnung (emm1090): Details aufklappen,
        die Karte \"Freight cost\" oeffnen und ZWEIMAL blinken lassen.
        Geblinkt wird nur auf diesem Weg - wer Details selbst oeffnet,
        sieht kein Blinken. -> die Karte (None, wenn es sie nicht gibt)."""
        try:
            _tg = getattr(self, "_bd_details_toggle", None)
            if _tg is not None and not _tg.isChecked():
                _tg.setChecked(True)
            w = self._cl_karte_mit_titel(t("Freight cost"))
            # DIE GANZE KARTE, nicht nur ihr Kopf-Knopf (Nutzer 28.11.2026:
            # "blinkt danach nur freight Costs der button und nicht die
            # ganze karte"). Bei schmalem Kopf liefert der Helfer den Knopf
            # (fuer die Checkliste so gewollt); hier geht es zwei Ebenen
            # hoch zum Rahmen, der Kopf UND Felder enthaelt.
            from PySide6.QtWidgets import QFrame as _QF1090
            _p = w
            for _i in range(3):
                if _p is None or isinstance(_p, _QF1090):
                    break
                _p = _p.parentWidget()
            if isinstance(_p, _QF1090):
                w = _p
        except RuntimeError:
            w = None
        self._bd_fracht_ziel = w                        # b-Suite
        if w is not None:
            QTimer.singleShot(150, lambda: self._cl_blinken(
                w, schlaege=self.FRACHT_BLINK_SCHLAEGE))
        return w

    def _cl_blinken(self, w, schlaege=None):
        """Einen amberfarbenen Rahmen UEBER das Ziel legen und blinken
        lassen (wie das Tutorial: ein eigener Rahmen, das Ziel selbst wird
        nicht umgestylt - nichts verschiebt sich)."""
        from PySide6.QtWidgets import QFrame, QScrollArea
        from PySide6.QtCore import Qt, QPoint, QRect
        dlg = getattr(self, "_bd_dialog", None)
        try:
            if dlg is None or w is None:
                return None
            # mehrere Ziele -> EIN Rahmen um alle (emm1047)
            ziele = [x for x in (w if isinstance(w, (list, tuple)) else [w])
                     if x is not None]
            if not ziele:
                return None
            w = ziele[0]
            p = w.parentWidget()
            while p is not None:
                if isinstance(p, QScrollArea):
                    p.ensureWidgetVisible(w)
                    break
                p = p.parentWidget()
            alt = getattr(self, "_bd_cl_rahmen", None)
            if alt is not None:
                try:
                    alt.deleteLater()
                except RuntimeError:
                    pass
            r = QFrame(dlg)
            r.setAttribute(Qt.WA_TransparentForMouseEvents, True)
            _rect = QRect()
            for _z in ziele:
                _rect = _rect.united(
                    QRect(_z.mapTo(dlg, QPoint(0, 0)), _z.size()))
            r.setGeometry(_rect.adjusted(-3, -3, 3, 3))
            zaehler = {"n": 0}
            tm = QTimer(r)
            tm.setInterval(self.CL_BLINK_MS)

            def _schlag():
                zaehler["n"] += 1
                try:
                    if zaehler["n"] > int(schlaege or self.CL_BLINK_SCHLAEGE):
                        tm.stop()
                        r.deleteLater()
                        if getattr(self, "_bd_cl_rahmen", None) is r:
                            self._bd_cl_rahmen = None
                        return
                    _f = theme.AMBER if zaehler["n"] % 2 else "transparent"
                    r.setStyleSheet(
                        f"background:transparent; border:3px solid {_f}; "
                        f"border-radius:{theme.RAD};")
                    r.raise_()
                except RuntimeError:
                    tm.stop()
            tm.timeout.connect(_schlag)
            _schlag()
            r.show()
            r.raise_()
            tm.start()
            self._bd_cl_rahmen = r
            return r
        except RuntimeError:
            return None

    # ENTPRELLT (emm330, Nutzer 02.10.2026: "der Regler laeuft nicht mehr
    # fluessig, fuehlt sich laggy an"). emm328 schrieb bei JEDEM Reglerschritt
    # die ganze settings.json: `save_settings_async` erzeugt den JSON-Text im
    # UI-Faden (json.dumps mit indent ohne C-Beschleuniger, emm239 gemessen
    # 4 x 0,77 s). Jetzt: Stand sofort im Speicher, geschrieben erst 800 ms
    # nach der letzten Bewegung - einmal je Zug statt je Schritt.
    INV_SPLIT_MERK_MS = 800

    def _inv_split_merken_spaeter(self):
        tm = getattr(self, "_inv_split_timer", None)
        if tm is None:
            tm = QTimer(self)
            tm.setSingleShot(True)
            tm.timeout.connect(lambda: self._inv_split_merken())
            self._inv_split_timer = tm
        tm.start(self.INV_SPLIT_MERK_MS)

    def _inv_split_merken(self):
        """Regler-Stand in den gespeicherten Plan schreiben. Ungespeichert ->
        nichts (kommt mit "Save build plan"). True = geschrieben."""
        pid = getattr(self, "_bd_open_plan_id", None)
        if pid is None:
            return False
        stand = self._inv_split_fuer_plan()
        for p in (self.settings.get("bau_saved_plans", []) or []):
            if p.get("id") != pid:
                continue
            if p.get("inv_split") != stand:
                p["inv_split"] = stand
                from .. import config as _cfg
                _cfg.save_settings_async(self.settings)
            return True
        return False

    # ------------------------------------------------------------------
    # INDUSTRY JOBS (emm327, Discord-Wunsch ueber den Nutzer 01.10.2026:
    # "wo man sieht welcher Charakter was baut ... welche Slots belegt hat mit
    # was und wie lange"; Ort laut Nutzer: neuer Knopf in der Leiste unter
    # PRODUCTION). Nur Anzeige - liest ESI, schreibt nichts in die Settings.
    # ------------------------------------------------------------------
    # ------------------------------------------------------------------
    # BUILD FROM STOCK (emm436, Discord HashtagMoDSucks "Runs from stock";
    # Nutzer-Entscheide: eigene Seite in der PRODUCTION-Leiste, Vorstufen
    # duerfen aus dem Hangar gebaut werden, Material gesperrter Plaene
    # zaehlt NICHT). Je eigener Blaupause: wie viele Runs gibt der Hangar
    # her. Die Rechnung ist rein (`aus_bestand`), hier nur Abruf + Anzeige.
    # ------------------------------------------------------------------
    # + "vs. 90d avg" (emm499): Sell-Preis gegen den 90-Tage-Schnitt der
    # Markthistorie - NEUTRAL (Scam-Warnlampe), nie gefaerbt.
    BFS_SPALTEN = ("Item", "Runs", "Units", "Limited by", "Builds sub-steps",
                   "Profit/unit", "Profit total", "vs. 90d avg")

    def _bfs_seite_bauen(self):
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(14, 10, 14, 10)
        v.setSpacing(8)
        kopf = QHBoxLayout(); kopf.setSpacing(10)
        titel = QLabel(t("BUILD FROM STOCK (BETA)"))
        titel.setStyleSheet(f"font-size:13px; letter-spacing:2px; font-weight:800; "
                            f"color:{theme.GREEN};")
        # Erklaerung NUR als Tooltip (Nutzer: Texte "nerven", emm391/emm404).
        titel.setToolTip(t(
            "How many runs of each of your own blueprints the material in your "
            "hangar allows - the same stock rules as the build plan (structures, "
            "characters, corp hangar). Material reserved by locked build plans "
            "does not count. Missing components may be built from stock too, if "
            "you own their blueprint. Rounded up per run, only your blueprint "
            "ME - never more runs than really work."))
        kopf.addWidget(titel)
        kopf.addStretch()
        self._bfs_nur_cb = QCheckBox(t("Only buildable"))
        self._bfs_nur_cb.setChecked(bool(self.settings.get("bfs_nur_baubar", True)))
        self._bfs_nur_cb.setIcon(icons.icon("hammer"))   # b55: Bedienelemente tragen ein Symbol
        self._bfs_nur_cb.toggled.connect(lambda _on: self._bfs_filter_umschalten())
        kopf.addWidget(self._bfs_nur_cb)
        self._bfs_refresh_btn = QPushButton(t("Refresh"))
        self._bfs_refresh_btn.setIcon(icons.icon("refresh"))
        self._bfs_refresh_btn.setStyleSheet(theme.amber_rahmen_knopf())
        self._bfs_refresh_btn.clicked.connect(lambda: self._bfs_laden())
        kopf.addWidget(self._bfs_refresh_btn)
        # (emm1368) "?" - Rundgang durch diese Seite.
        self._bfs_hilfe_btn = self._hilfe_knopf("bfs")
        kopf.addWidget(self._bfs_hilfe_btn)
        v.addLayout(kopf)
        # FILTERLEISTE WIE MY BLUEPRINTS (emm489, Nutzer: "die selben Filter
        # und Dropdown Einstellungen wie My Blueprints Tab"). Gefiltert wird
        # ueber DIESELBEN reinen Helfer (industry.bp_kategorie_passt,
        # RACE_NAMES, Tech-Mengen wie bp_myb_tech) - kein Nachbau. Bewusst
        # NICHT uebernommen: BPO/BPC, Show missing und Inventable T2 (diese
        # Seite kennt weder fehlende noch erfindbare Zeilen, Kopien sind je
        # Item zusammengefasst) und der Charakter-Filter (der Hangar ist
        # gemeinsam, jede Zeile rechnet ueber alle Charaktere).
        f1 = QHBoxLayout(); f1.setSpacing(10)
        _sl = QLabel(t("Show:"))
        _sl.setStyleSheet(f"color:{theme.MUTED}; font-weight:700;")
        f1.addWidget(_sl)
        self._bfs_cb_end = QCheckBox(t("End products"))
        self._bfs_cb_end.setIcon(icons.icon("target"))
        self._bfs_cb_comp = QCheckBox(t("Components"))
        self._bfs_cb_comp.setIcon(icons.icon("wrench"))
        self._bfs_cb_react = QCheckBox(t("Reactions"))
        self._bfs_cb_react.setIcon(icons.icon("flask"))
        self._bfs_cb_profit = QCheckBox(t("profitable only"))
        self._bfs_cb_profit.setIcon(icons.icon("coins"))
        for _cb in (self._bfs_cb_end, self._bfs_cb_comp, self._bfs_cb_react):
            _cb.setChecked(True)
        self._bfs_cb_profit.setChecked(False)
        for _cb in (self._bfs_cb_end, self._bfs_cb_comp,
                    self._bfs_cb_react, self._bfs_cb_profit):
            _cb.toggled.connect(lambda _on: self._bfs_zeichnen())
            f1.addWidget(_cb)
        f1.addStretch()
        _su = QLabel(t("Search:"))
        _su.setStyleSheet(f"color:{theme.MUTED}; font-weight:700;")
        f1.addWidget(_su)
        self._bfs_suche = QLineEdit()
        self._bfs_suche.setPlaceholderText(t("Item name …"))
        # DARF SCHRUMPFEN (emm500, b66 auf seinem Windows rot: Seite 1180 px,
        # weil die Texte dort ~1,4-1,6x breiter messen und das feste
        # 220-px-Feld obendrauf kam). Breit, wenn Platz ist; unter Druck
        # gibt das Feld nach, nie die Filter-Haken (deren Text ist fest).
        self._bfs_suche.setMinimumWidth(120)
        self._bfs_suche.setMaximumWidth(220)
        self._bfs_suche.setClearButtonEnabled(True)
        self._bfs_suche.textChanged.connect(lambda _tx: self._bfs_zeichnen())
        f1.addWidget(self._bfs_suche)
        v.addLayout(f1)
        f2 = QHBoxLayout(); f2.setSpacing(10)
        _cl = QLabel(t("Category:"))
        _cl.setStyleSheet(f"color:{theme.MUTED}; font-weight:700;")
        f2.addWidget(_cl)
        self._bfs_cat = QComboBox(); self._bfs_cat.setMinimumWidth(160)
        self._bfs_cat.addItem(t("All categories"), None)
        self._bfs_cat.currentIndexChanged.connect(
            lambda _i: self._bfs_zeichnen())
        f2.addWidget(self._bfs_cat)
        self._bfs_tech = QComboBox(); self._bfs_tech.setMinimumWidth(120)
        for _lab, _mset in [(t("All tech levels"), None), ("Tech I", {0, 1}),
                            ("Tech II", {2}), ("Tech III", {14})]:
            self._bfs_tech.addItem(_lab, _mset)
        self._bfs_tech.currentIndexChanged.connect(
            lambda _i: self._bfs_zeichnen())
        f2.addWidget(self._bfs_tech)
        self._bfs_race = QComboBox(); self._bfs_race.setMinimumWidth(110)
        self._bfs_race.addItem(t("All races"), None)
        for _rid, _rname in sorted(industry.RACE_NAMES.items(),
                                   key=lambda x: x[1]):
            self._bfs_race.addItem(_rname, _rid)
        self._bfs_race.currentIndexChanged.connect(
            lambda _i: self._bfs_zeichnen())
        f2.addWidget(self._bfs_race)
        f2.addStretch()
        v.addLayout(f2)
        self._bfs_stand_lbl = QLabel("")
        self._bfs_stand_lbl.setObjectName("Muted")
        self._bfs_stand_lbl.setWordWrap(True)
        v.addWidget(self._bfs_stand_lbl)
        self._bfs_warn_lbl = QLabel("")
        self._bfs_warn_lbl.setWordWrap(True)
        self._bfs_warn_lbl.setStyleSheet(f"color:{theme.AMBER};")
        self._bfs_warn_lbl.hide()
        v.addWidget(self._bfs_warn_lbl)
        tbl = QTableWidget(0, len(self.BFS_SPALTEN))
        tbl.setHorizontalHeaderLabels([t(s) for s in self.BFS_SPALTEN])
        tbl.verticalHeader().setVisible(False)
        tbl.setEditTriggers(QTableWidget.NoEditTriggers)
        tbl.setSelectionBehavior(QTableWidget.SelectRows)
        tbl.setAlternatingRowColors(True)
        from PySide6.QtWidgets import QHeaderView
        tbl.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        tbl.horizontalHeader().setStretchLastSection(True)
        # "vs. 90d avg" steht VISUELL vor Profit total (emm500, Nutzer:
        # "die ist ca 60% zu breit"): stretchLastSection dehnt die letzte
        # SICHTBARE Spalte - seit emm499 war das die schmale Trend-Spalte,
        # die damit allen Restplatz bekam. Jetzt dehnt wieder Profit total
        # (letzte visuelle Spalte), die Trend-Spalte behaelt ihre
        # Inhaltsbreite. Logische Indizes unveraendert (Spalte 7 = Trend).
        _hb500 = tbl.horizontalHeader()
        _hb500.moveSection(_hb500.visualIndex(7), _hb500.visualIndex(6))
        tbl.horizontalHeaderItem(5).setToolTip(t(
            "From My Blueprints (materials valued at market price). Load My "
            "Blueprints once to see it."))
        tbl.horizontalHeaderItem(7).setToolTip(t(
            "Current sell price vs. the 90-day average of the market "
            "history. Deliberately NOT colored: a price far above the "
            "average can mean market manipulation (scam) rather than "
            "profit. ? = history not loaded yet."))
        kopier_menue(tbl, lambda pos: self._bfs_menue(pos))
        self._bfs_table = tbl
        v.addWidget(tbl, 1)
        self._bfs_daten = None
        self._bfs_stand_ts = 0.0
        self._bfs_laeuft = False
        # LEER-HINWEIS IN DER TABELLE (emm493, Nutzer: "genau am selben Ort
        # wie bei My blueprints den Knopf machen, auch blinken wenn nicht
        # geladen"): dieselbe Infrastruktur (_leerhinweis) und derselbe Look
        # (_bp_leer_stil) wie der Knopf in der leeren bp_table. Was der
        # Hinweis sagt, entscheidet _bfs_leer_zustand bei jedem Einblenden.
        try:
            _box = self._leerhinweis(
                tbl, t("Loading blueprints and stock …"),
                knopf_text=t("Load blueprints"),
                aktion=self._bfs_mb_laden,
                symbol=icons.icon("blueprint"),
                zustand=self._bfs_leer_zustand)
            self._bfs_leer_box = _box
            self._bfs_leer_knopf = getattr(_box, "_knopf", None)
            if self._bfs_leer_knopf is not None:
                self._bfs_leer_an = False
                self._bp_leer_stil(self._bfs_leer_knopf, False)
                _btmr = QTimer(self)
                _btmr.setInterval(700)
                _btmr.timeout.connect(lambda: self._bfs_leer_blink_schritt())
                _btmr.start()
                self._bfs_leer_timer = _btmr
        except Exception as _lh:               # pragma: no cover
            self._log_exception("Leerhinweis Build from stock", str(_lh))
        return page

    def _bfs_seite_gezeigt(self):
        """Aus _bau_nav(5): beim ersten Zeigen und ab 10 min Alter laden."""
        import time as _t
        if self._bfs_daten is None or _t.time() - self._bfs_stand_ts > 600:
            self._bfs_laden()

    def _bfs_leer_zustand(self):
        """Was der Leer-Hinweis der BFS-Tabelle sagt (emm493) ->
        (titel, knopf_text, symbolname, aktion). Der Knopf kommt IMMER,
        solange My Blueprints nicht geladen sind (Nutzer-Screenshot
        emm494, Tech-II-Filter + "profitable only" AUS: "da ist kein load
        blueprints button") - nicht nur, wenn der Gewinn-Filter der Grund
        der Leere ist."""
        if getattr(self, "_bfs_laeuft", False) or \
                getattr(self, "_bfs_daten", None) is None:
            return (t("Loading blueprints and stock …"), None, None, None)
        econ = (getattr(self, "_bp_econ_stand", None) or {}).get("profit_by_bp")
        if econ is None:
            return (t("Profit unknown - load My Blueprints first."),
                    t("Load blueprints"), "blueprint", self._bfs_mb_laden)
        return (t("Nothing matches the filters."), None, None, None)

    def _bfs_mb_laden(self):
        """My Blueprints nachladen (emm371-Mechanik: Rueckruf ueber
        `_bp_geladen_rueckrufe`), danach neu zeichnen - der Gewinn und die
        90d-Spalte sehen dann Zahlen. Kommt vom Leer-Hinweis-Knopf UND von
        selbst aus `_bfs_auto_nachladen` (emm805) - deshalb der Schutz
        gegen Doppelstart."""
        if getattr(self, "_bfs_mb_laeuft", False):
            return
        self._bfs_mb_laeuft = True

        def _fertig(_ok, _msg=""):
            self._bfs_mb_laeuft = False
            try:
                self._bfs_zeichnen()
            except Exception as _e:
                self._log_exception("Build from stock: Rueckruf", str(_e))
        self._bp_geladen_rueckrufe = (
            list(getattr(self, "_bp_geladen_rueckrufe", None) or []) + [_fertig])
        self._reload_my_blueprints(overlay=False)

    def _bfs_auto_nachladen(self, res):
        """Gewinn- und 90d-Spalte besorgen sich ihre Daten SELBST (emm805).
        Nutzer 01.11.2026 (Screenshot, alles "\u2014"/"?"): "Build from
        Stock zeigt kein Profit ... und auch kein 90 tage avg" - der
        Hinweis "load My Blueprints first" stand nur klein in der
        Statuszeile, den liest niemand.
        (1) Fehlt die Blaupausen-Wirtschaft, laedt sie hier im Hintergrund
            nach (ein Lauf gleichzeitig, Rueckruf zeichnet neu).
        (2) Fehlende Markt-Historien holt dieselbe Nachlade-Mechanik wie
            Sold/day (_absatz_nachladen: max 400 je Lauf, je Typ einmal je
            Sitzung) - danach wird NUR der Trend neu gerechnet."""
        _econ805 = (getattr(self, "_bp_econ_stand", None)
                    or {}).get("profit_by_bp")
        if _econ805 is None:
            self._bfs_mb_laden()
        try:
            _ohne805 = [int(z["produkt"]) for z in (res.get("zeilen") or [])
                        if (res.get("trend") or {}).get(int(z["produkt"]))
                        is None]
            if _ohne805:
                self._absatz_nachladen(_ohne805, fertig=self._bfs_trend_neu)
        except Exception as _e805:
            self._log_exception("BFS: Historien nachladen", str(_e805))

    def _bfs_trend_neu(self):
        """Nach dem Historien-Nachladen (emm805): NUR den Trend aus der
        lokalen Historie neu rechnen und zeichnen - Bestand und Blaupausen
        bleiben stehen, kein neuer ESI-Vollabruf."""
        res = self._bfs_daten
        if not res:
            return
        try:
            res["trend"] = self._preis_trend_je_typ(
                [int(z["produkt"]) for z in (res.get("zeilen") or [])])
        except Exception as _e805b:
            self._log_exception("BFS: Trend neu rechnen", str(_e805b))
            return
        self._bfs_zeichnen()

    def _bfs_leer_blink_schritt(self):
        """Blinkt den Leer-Knopf, solange er der naechste Handgriff ist.
        BEWUSST NICHT ueber isVisible (in nie gezeigten Fenstern immer False,
        CLAUDE.md-Falle): leer UND der Zustand will einen Knopf = blinken.
        Stil ueber die EINE Stelle `_bp_leer_stil` - exakt der Look des
        My-Blueprints-Knopfs."""
        btn = getattr(self, "_bfs_leer_knopf", None)
        tbl = getattr(self, "_bfs_table", None)
        if btn is None or tbl is None:
            return
        try:
            if tbl.rowCount() == 0 and bool(self._bfs_leer_zustand()[1]):
                self._bfs_leer_an = not getattr(self, "_bfs_leer_an", False)
            else:
                self._bfs_leer_an = False
            self._bp_leer_stil(btn, self._bfs_leer_an)
        except RuntimeError:                   # Knopf schon geloescht
            pass

    def _bfs_bestand_holen(self, client_id, chars):
        """Freier Hangar-Bestand nach den REGELN DES BAUPLANS (Strukturen /
        Scope, Rollen-Pool, Hangar der Corp) - ohne Pipeline (fertige, nicht
        abgeholte Jobs zaehlen nicht: lieber zu wenig Runs, Regel 3).
        -> (bestand, kein_ort, failed)."""
        s = self.settings
        scope = s.get("bau_stock_scope") or "structures"   # "plan" = wie Strukturen
        # EINE Stelle fuer "welche Struktur ist verlinkt" (emm490) - dieselbe
        # Liste laesst den Strukturen-Knopf in der Leiste blinken.
        from .mw_helpers import verlinkte_struktur_ids
        locs = verlinkte_struktur_ids(s)
        if scope != "all" and not locs:
            return {}, True, []
        ids = self._runplan_pool_char_ids(s)
        pool = [c for c in chars if c["character_id"] in ids] if ids else list(chars)
        agg, failed = {}, []
        for ch in pool:
            cid = ch["character_id"]
            try:
                if scope == "all":
                    # emm1243: Laderaum der Frachter an den Bau-Orten dazu.
                    a = esi.fetch_assets(client_id, cid, frachter_orte=locs)
                else:
                    a = esi.assets_at_locations(client_id, cid, locs)
                for tid, q in (a or {}).items():
                    agg[int(tid)] = agg.get(int(tid), 0) + int(q)
            except Exception:
                failed.append(ch.get("character_name") or str(cid))
        try:
            _c = self._corp_bau_daten(client_id, chars,
                                      None if scope == "all" else locs)
            for tid, q in (_c.get("summe") or {}).items():
                agg[int(tid)] = agg.get(int(tid), 0) + int(q)
            failed.extend(_c.get("failed") or [])
        except Exception:
            failed.append("Corp")
        return agg, False, failed

    def _bfs_plan_rechnung(self, owned, rec):
        """Die Rechen-Zutaten des Bauplans fuer "Build from stock"
        (emm1227) -> (me_plan {bp: %}, me_reaktion {bp: %}, regel | None).

        ME: je eigener Blaupause ihre beste ME, dazu Rig und Rollenbonus
        der Struktur ihrer Stufe - `_bau_me_maps`, dieselbe Funktion wie im
        Bauplan (ueber die Leih-Sicht: die Seite rechnet im Hintergrund und
        schreibt dem offenen Plan nichts hinein). Mengenregel:
        `je_job_regel` + `je_job_caps`, dieselben wie `_je_job_standard`;
        ohne einen einzigen Bau-Charakter None (alte Rundung je Run)."""
        from .. import aus_bestand
        from .mw_helpers import Leihsicht, je_job_caps, je_job_regel
        me_bp, cap = aus_bestand.blaupausen_lage(owned)
        prod = aus_bestand.produkte_der_blaupausen(cap, rec.product_to_bp)
        basis = {int(p): float(me_bp.get(bp, 0) or 0) for bp, p in prod.items()}
        ids = sorted(basis)
        groups = industry.group_names(ids) if ids else {}
        me_map, me_rea_map = Leihsicht(self)._bau_me_maps(
            ids, groups or {}, rec.reaction_products, basis, None,
            use_dialog_me=False, recipes=rec)[:2]
        me_plan = {int(bp): float(me_map[p]) for bp, p in prod.items()
                   if p in me_map}
        me_rea = {int(bp): float(me_rea_map[p]) for bp, p in prod.items()
                  if p in me_rea_map}
        regel = je_job_regel(self.settings,
                             je_job_caps(owned, rec.product_to_bp) or None)
        if not any(int(v or 0) > 0 for v in (regel.get("jobs") or {}).values()):
            regel = None
        return me_plan, me_rea, regel

    def _bfs_laden(self):
        if getattr(self, "_bfs_laeuft", False):
            return
        client_id = self.settings.get("client_id")
        chars = store.list_characters()
        if not client_id or not chars:
            self._bfs_stand_lbl.setText(t("No characters linked."))
            return

        def job():
            from .. import aus_bestand
            import time as _t
            owned = self._bd_fetch_all_owned_blueprints(force=True, merken=False) or []
            rec = industry.recipes_cached()
            bestand, kein_ort, failed = self._bfs_bestand_holen(client_id, chars)
            try:
                reserv = self._reserved_by_other_plans(self.settings, None)[0] or {}
            except Exception:
                reserv = {}
            frei = {}
            for tid, q in bestand.items():
                r = int(q) - int(reserv.get(int(tid), 0) or 0)
                if r > 0:
                    frei[int(tid)] = r
            # (emm1227) DIESELBE RECHNUNG WIE DER BAUPLAN: Menge je Job +
            # Reserve, ME mit Rig und Rollenbonus der Strukturen. Scheitert
            # das Zusammenstellen, rechnet die Seite wie vorher (eher zu
            # wenige Runs - die sichere Seite).
            try:
                _mp1227, _mr1227, _rg1227 = self._bfs_plan_rechnung(owned, rec)
            except Exception as _e1227:
                self._log_exception("Build from stock: plan rule", str(_e1227))
                _mp1227 = _mr1227 = _rg1227 = None
            zeilen = aus_bestand.bestand_liste(owned, rec.product_to_bp,
                                               rec.bp_materials, frei,
                                               regel=_rg1227, me_plan=_mp1227,
                                               me_reaktion=_mr1227)
            # FILTER-METADATEN je Zeile (emm489): Kategorie/Gruppe/Tech aus
            # derselben Quelle wie My Blueprints (item_category_map), Rasse
            # aus item_race_map, die Show-Einteilung mit DERSELBEN Regel wie
            # dort (classify: Reaktion -> Gruppenname "Component"/
            # "Construction" -> sonst Endprodukt).
            catmap = industry.item_category_map() or {}
            rmap = industry.item_race_map() or {}
            try:
                rig_ids = set(industry.rig_gruppen() or ())
            except Exception:
                rig_ids = set()
            try:
                gnamen = industry.group_names(
                    [z["produkt"] for z in zeilen]) or {}
            except Exception:
                gnamen = {}
            for z in zeilen:
                _tid = int(z["produkt"])
                _cgm = catmap.get(_tid) or (None, None, None)
                z["cat"], z["grp"], z["meta"] = _cgm[0], _cgm[1], _cgm[2]
                z["race"] = rmap.get(_tid)
                if _tid in (getattr(rec, "reaction_products", None)
                            or set()):
                    z["art"] = "reaction"
                else:
                    _gn = str(gnamen.get(_tid) or "")
                    z["art"] = ("component"
                                if ("Component" in _gn or "Construction" in _gn)
                                else "end")
            tids = set()
            for z in zeilen:
                tids.add(z["produkt"])
                if z["grenze"]:
                    tids.add(int(z["grenze"]))
                tids.update(z["baut"])
            namen = dict(store.cached_names(list(tids)) or {}) if tids else {}
            fehlt = [x for x in tids if x not in namen]
            if fehlt:
                try:
                    namen.update(esi.resolve_names(fehlt) or {})
                except Exception:
                    pass
            n_res = sum(1 for tid in bestand if int(reserv.get(int(tid), 0) or 0) > 0)
            # PREIS-TREND (emm499): dieselbe lokale Historie wie Sold/day.
            try:
                trend = self._preis_trend_je_typ(
                    [int(z["produkt"]) for z in zeilen])
            except Exception:
                trend = {}
            return {"zeilen": zeilen, "namen": namen, "kein_ort": kein_ort,
                    "failed": failed, "n_res": n_res, "rig_ids": rig_ids,
                    "trend": trend, "ts": _t.time()}

        def done(res):
            self._bfs_laeuft = False
            self._bfs_daten = res
            self._bfs_stand_ts = res.get("ts") or 0.0
            self._bfs_cat_fuellen()
            self._bfs_zeichnen()
            self._bfs_auto_nachladen(res)       # Gewinn + 90d selbst holen (emm805)

        def fail(_err):
            self._bfs_laeuft = False
            self._bfs_stand_lbl.setText(t("Loading failed."))

        self._bfs_laeuft = True
        self._bfs_stand_lbl.setText(t("Loading blueprints and stock …"))
        self._run(Worker(job), done, fail, overlay=False)

    def _bfs_filter_umschalten(self):
        self.settings["bfs_nur_baubar"] = bool(self._bfs_nur_cb.isChecked())
        try:
            config.save_settings_async(self.settings)
        except Exception:
            pass
        self._bfs_zeichnen()

    def _bfs_cat_fuellen(self):
        """Kategorie-Dropdown aus den eigenen Zeilen - dieselbe Regel wie
        My Blueprints (`industry.bp_kategorien_zeigen`, emm489)."""
        cb = getattr(self, "_bfs_cat", None)
        if cb is None:
            return
        zeilen = [(z.get("cat"), z.get("grp"))
                  for z in ((self._bfs_daten or {}).get("zeilen") or [])]
        try:
            opts = industry.bp_kategorien_zeigen(
                industry.category_options(), zeilen or None,
                (self._bfs_daten or {}).get("rig_ids"), t("Rigs"))
        except Exception:
            opts = []
        alt = cb.currentData()
        cb.blockSignals(True)
        cb.clear()
        cb.addItem(t("All categories"), None)
        for _cid, _nm in opts:
            cb.addItem(str(_nm), _cid)
        ix = cb.findData(alt) if alt is not None else 0
        cb.setCurrentIndex(ix if ix >= 0 else 0)
        cb.blockSignals(False)

    def _bfs_breiten_setzen(self):
        """Spaltenbreiten EINMAL beim ersten Fuellen (danach bleiben vom
        Nutzer gezogene Breiten stehen).

        BUILDS SUB-STEPS IST GEDECKELT (emm490, Nutzer: "Build substeps ist
        viel zu breit, man sieht die anderen Columns nicht" und, nach dem
        ersten Wurf, "immer noch 50% zu breit"): ein blosses
        `resizeColumnsToContents()` gab der Spalte die Breite ihrer
        LAENGSTEN Zeile ("2x Hydrogen Fuel Block, 5x Oxygen Fuel Block,
        12x Silicon Diborite, 12x Vanadium Hafnite") - Profit/unit und
        Profit total standen damit rechts ausserhalb des Bildes.

        Der Deckel ist KEINE Pixelzahl (die waere auf seinem Windows
        falsch - dieselben Widgets sind dort rund 1,6x breiter, b66),
        sondern ein ANTEIL der Tabelle: hoechstens EIN DRITTEL. Die
        Unterschritte sind Nebeninfo; was uebrig bleibt, bekommt die
        Spalte ITEM (dort stehen die langen Namen). Qt kuerzt den
        Zelltext dann mit "…", die volle Liste steht im Tooltip."""
        tbl = self._bfs_table
        tbl.resizeColumnsToContents()
        fm = tbl.fontMetrics()
        sub_spalte, name_spalte = 4, 0
        breit = tbl.viewport().width()

        def _kopf_w(i):
            kopf = tbl.horizontalHeaderItem(i)
            return (fm.horizontalAdvance(kopf.text()) + 34) if kopf else 0
        for i in range(tbl.columnCount()):
            tbl.setColumnWidth(i, max(tbl.columnWidth(i) + 22, _kopf_w(i), 70))
        tbl.setColumnWidth(sub_spalte,
                           max(_kopf_w(sub_spalte),
                               min(tbl.columnWidth(sub_spalte), breit // 3)))
        belegt = sum(tbl.columnWidth(i) for i in range(tbl.columnCount())
                     if i != name_spalte)
        tbl.setColumnWidth(name_spalte,
                           max(tbl.columnWidth(name_spalte), breit - belegt))

    def _bfs_zeichnen(self):
        res = self._bfs_daten or {}
        tbl = self._bfs_table
        namen = res.get("namen") or {}
        nur = self._bfs_nur_cb.isChecked()
        econ = (getattr(self, "_bp_econ_stand", None) or {}).get("profit_by_bp")
        # GEWINNE VOM ALTEN HUB WERDEN NICHT GEZEIGT (emm985): Striche und
        # ein Hinweis statt Zahlen unter dem falschen Hub-Namen.
        _alt985 = bool(econ is not None and self._econ_veraltet())
        if _alt985:
            econ = None
        zeilen = list(res.get("zeilen") or [])
        baubar = [z for z in zeilen if z["runs"] > 0]
        zeigen = baubar if nur else zeilen

        def _name(tid):
            return namen.get(int(tid)) or f"#{tid}"

        # FILTER WIE MY BLUEPRINTS (emm489) - dieselben Helfer, dieselbe
        # Bedeutung. `art` / `cat` / `meta` / `race` haengen an der Zeile
        # (im Lade-Job gerechnet).
        show489 = {"end": self._bfs_cb_end.isChecked(),
                   "component": self._bfs_cb_comp.isChecked(),
                   "reaction": self._bfs_cb_react.isChecked()}
        only_profit489 = self._bfs_cb_profit.isChecked()
        want_cat489 = self._bfs_cat.currentData()
        want_meta489 = self._bfs_tech.currentData()
        want_race489 = self._bfs_race.currentData()
        such489 = self._bfs_suche.text().strip().lower()
        rig_ids489 = res.get("rig_ids") or set()

        def _passt489(z):
            if not show489.get(z.get("art") or "end", True):
                return False
            if only_profit489:
                _e = (econ or {}).get(z["bp"]) or {}
                if not ((_e.get("profit") or 0) > 0):
                    return False
            if not industry.bp_kategorie_passt(want_cat489, z.get("cat"),
                                               z.get("grp"), rig_ids489):
                return False
            if want_meta489 is not None and \
                    int(z.get("meta") or 0) not in want_meta489:
                return False
            if want_race489 is not None and z.get("race") != want_race489:
                return False
            if such489 and such489 not in _name(z["produkt"]).lower():
                return False
            return True
        zeigen = [z for z in zeigen if _passt489(z)]

        tbl.setSortingEnabled(False)
        tbl.setRowCount(len(zeigen))
        for r, z in enumerate(zeigen):
            nm = _name(z["produkt"])
            it = QTableWidgetItem(nm)
            it.setData(Qt.UserRole, (z["produkt"], z["units"], nm))
            tbl.setItem(r, 0, it)
            tbl.setItem(r, 1, NumericItem(f"{z['runs']:,}".replace(",", "'"), z["runs"]))
            tbl.setItem(r, 2, NumericItem(f"{z['units']:,}".replace(",", "'"), z["units"]))
            g = z.get("grenze")
            if g is None:
                gt = "—"
            elif int(g) == int(z["produkt"]):
                gt = t("blueprint copy runs")
            else:
                gt = _name(g)
            tbl.setItem(r, 3, QTableWidgetItem(gt))
            baut = ", ".join(f"{n}× {_name(tid)}"
                             for tid, n in sorted(z["baut"].items(),
                                                  key=lambda kv: _name(kv[0])))
            bi = QTableWidgetItem(baut or "—")
            if baut:
                # VOLLE LISTE IN DEN TOOLTIP (emm490): die Spalte ist
                # gedeckelt, lange Listen kuerzt Qt mit "…" - ohne den
                # Tooltip waere der Rest nicht mehr lesbar.
                bi.setToolTip(baut + "\n" + t(
                    "Runs of these components are built from stock first."))
            tbl.setItem(r, 4, bi)
            e = (econ or {}).get(z["bp"]) or {}
            pu = e.get("profit")
            if pu is None:
                tbl.setItem(r, 5, NumericItem("—", None))
                tbl.setItem(r, 6, NumericItem("—", None))
            else:
                ges = float(pu) * z["units"]
                for c, w in ((5, float(pu)), (6, ges)):
                    ni = NumericItem(isk(w, suffix=False), w)
                    ni.setForeground(QBrush(QColor(theme.GREEN if w >= 0 else theme.RED)))
                    tbl.setItem(r, c, ni)
            # vs. 90d avg (emm499): Sell gegen den 90-Tage-Schnitt - NEUTRAL
            # weiss, bewusst NICHT gefaerbt (Scam-Warnlampe). b186/b198-
            # Fixtures setzen _bfs_daten ohne "trend" -> res.get tolerieren.
            from .mw_helpers import preis_abweichung as _pabw499
            _tr499 = (res.get("trend") or {}).get(int(z["produkt"]))
            _txt499, _val499 = self._trend_pct_zelle(
                _pabw499(e.get("sell"), (_tr499 or {}).get("o90")), True)
            _ti499 = NumericItem(_txt499, _val499)
            if _tr499:
                def _tt499(w):
                    return (f"{w:+,.0f} %".replace(",", "'")
                            if w is not None else "?")
                def _ts499(w):
                    return isk(w, suffix=False) if w is not None else "?"
                _ti499.setToolTip(t(
                    "Current sell price vs. the 90-day average "
                    "of the market history.\n"
                    "Ø 7d: {o7} · Ø 30d: {o30} "
                    "· Ø 90d: {o90}\n"
                    "Change: 7d {d7} · 30d {d30} "
                    "· 90d {d90}").format(
                    o7=_ts499(_tr499.get("o7")),
                    o30=_ts499(_tr499.get("o30")),
                    o90=_ts499(_tr499.get("o90")),
                    d7=_tt499(_tr499.get("d7")),
                    d30=_tt499(_tr499.get("d30")),
                    d90=_tt499(_tr499.get("d90"))))
            tbl.setItem(r, 7, _ti499)
            for c in (1, 2, 5, 6, 7):
                tbl.item(r, c).setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
        tbl.setSortingEnabled(True)
        if not getattr(self, "_bfs_sortiert", False):
            tbl.sortItems(2, Qt.DescendingOrder)
            self._bfs_sortiert = True
        if not getattr(self, "_bfs_breiten_gesetzt", False) and zeigen:
            self._bfs_breiten_setzen()
            self._bfs_breiten_gesetzt = True
        txt = t("{n} blueprints · {k} buildable from stock").format(
            n=len(zeilen), k=len(baubar)) \
            + "  ·  " + t("{n} shown").format(n=len(zeigen))
        if res.get("n_res"):
            txt += " · " + t("{n} item types partly reserved by locked plans "
                             "(not counted)").format(n=res["n_res"])
        if _alt985:
            txt += " · " + t("profit: prices were from another hub \u2013 "
                             "recalculating \u2026")
        elif econ is None:
            txt += " · " + (t("profit: loading My Blueprints \u2026")
                            if getattr(self, "_bfs_mb_laeuft", False)
                            else t("profit: load My Blueprints first"))
        elif (getattr(self, "_bp_econ_stand", None) or {}).get("eingang") is None:
            # Blaupausen sind da, aber ohne Markt-Scan gibt es keine Preise
            # (econ_ready=False) - sagen, was fehlt, statt stummer Striche.
            txt += " · " + t("profit: load recipes + run a market scan first")
            try:
                # HUB OBEN != SCAN (emm986): beim Namen nennen.
                _sl986 = self._short_hub_label(store.get_scan_label() or "")
                _hl986 = self._short_hub_label(self._active_hub_label())
                if _sl986 and _sl986 != _hl986:
                    txt += " " + t("(the last scan is from {scan}, the hub "
                                   "above is {hub})").format(scan=_sl986,
                                                             hub=_hl986)
            except Exception:
                pass
        self._bfs_stand_lbl.setText(txt)
        warn = []
        if res.get("kein_ort"):
            warn.append(t("⚠ No build structure linked - no stock counted. Link "
                          "one under Structures or set stock to Everywhere."))
        if res.get("failed"):
            warn.append(t("⚠ Could not read: {names}").format(
                names=", ".join(res["failed"])))
        self._bfs_warn_lbl.setText("\n".join(warn))
        self._bfs_warn_lbl.setVisible(bool(warn))
        # LEER-HINWEIS NACHSTELLEN (emm493): bleibt die Tabelle bei 0 Zeilen,
        # feuern die Model-Signale nicht - ein umgelegter Filter aendert aber
        # den Zustand (Knopf rein/raus). Deshalb hier ausdruecklich.
        _st493 = getattr(tbl, "_leerhinweis_stellen", None)
        if _st493 is not None:
            _st493()

    def _bfs_menue(self, pos):
        from .mw_basis import kontext_menue
        tbl = self._bfs_table
        it = tbl.itemAt(pos)
        if it is None:
            return
        z = tbl.item(it.row(), 0)
        d = z.data(Qt.UserRole) if z is not None else None
        if not d:
            return
        prod, units, nm = d
        m = kontext_menue(tbl)
        if units > 0:
            a = m.addAction(t("Open build plan with {n} units").format(
                n=f"{units:,}".replace(",", "'")))
        else:
            a = m.addAction(t("Open build plan"))
        a.triggered.connect(lambda _c=False, p=prod, u=units, n=nm:
                            self._bfs_plan_oeffnen(p, u, n))
        m.exec(tbl.viewport().mapToGlobal(pos))

    def _bfs_plan_oeffnen(self, produkt, units, name):
        """Neuer Bauplan mit der Menge aus dem Bestand (`_bd_qty_pending`
        wird im Neu-Zweig von open_build_detail verbraucht)."""
        self._bd_qty_pending = max(1, int(units or 1))
        self.open_build_detail(int(produkt), name, fresh=True)

    # ------------------------------------------------------------------
    # MY BLUEPRINTS vs BAUPLAN (emm437, Discord elglebo: Golem in My
    # Blueprints +64.8M Gewinn, im Bauplan -7.3M; Nutzer: "woher kommt diese
    # Abweichung? koennen wir das testen?" -> "nicht noch mehr Tools im
    # Bauplan, das Tool will ich als bat"). NUR mit EMM_MB_VERGLEICH=1
    # (gesetzt von werkzeuge\vergleiche_mb.bat): nach jeder Bauplan-Rechnung
    # geht `kosten_zerlegen` vom GEMERKTEN Eingang der My-Blueprints-Zeile
    # Schritt fuer Schritt zum Bauplan und haengt das Ergebnis an
    # berichte\mb_vergleich_bericht.txt. Keine Oberflaeche, aendert nichts.
    # ------------------------------------------------------------------
    MB_VERGLEICH_AN = os.environ.get("EMM_MB_VERGLEICH") == "1"

    def _mb_vergleich_pfad(self):
        return os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__)))), "berichte", "mb_vergleich_bericht.txt")

    def _mb_vergleich_notiz(self, text):
        """Eine Zeile in den Vergleichsbericht (emm449, Nutzer: "es entsteht
        irgendwie kein Bericht") - nur mit EMM_MB_VERGLEICH=1. So zeigt der
        Bericht auch, WAS passiert ist, wenn kein Vergleich entsteht."""
        if not self.MB_VERGLEICH_AN:
            return
        try:
            pfad = self._mb_vergleich_pfad()
            os.makedirs(os.path.dirname(pfad), exist_ok=True)
            with open(pfad, "a", encoding="utf-8") as f:
                f.write(text.rstrip("\n") + "\n")
        except Exception:
            pass

    def _mb_vergleich_nachziehen(self):
        """Aus rebuild(): je Item und Menge EINMAL (sonst schriebe jedes
        Umschalten einen Abschnitt)."""
        if not self.MB_VERGLEICH_AN:
            return
        z = getattr(self, "_bd_rechen_eingang", None)
        if not z:
            self._mb_vergleich_notiz("Build plan: no calculation input yet")
            return
        k = (int(z["type_id"]), int(z["qty"]))
        fertig = getattr(self, "_mb_vergleich_fertig", None)
        if fertig is None:
            fertig = self._mb_vergleich_fertig = set()
        if k in fertig:
            return
        fertig.add(k)
        try:
            self._mb_vergleich_bericht()
        except Exception as _ex:
            self._mb_vergleich_notiz("ERROR (build plan side): %s: %s"
                                     % (type(_ex).__name__, str(_ex)[:300]))

    def _mb_vergleich_bericht(self):
        from .mw_helpers import kosten_zerlegen
        stand = getattr(self, "_bp_econ_stand", None) or {}
        mb = stand.get("eingang")
        ziel = getattr(self, "_bd_rechen_eingang", None)
        pfad = self._mb_vergleich_pfad()
        if not ziel:
            return
        tid = int(ziel["type_id"])
        name = (stand.get("names") or {}).get(tid) or str(tid)

        def _schreiben(text):
            try:
                os.makedirs(os.path.dirname(pfad), exist_ok=True)
                with open(pfad, "a", encoding="utf-8") as f:
                    f.write(text)
            except Exception:
                pass

        _bpi = (mb["recipes"].product_to_bp or {}).get(tid) if mb else None
        e = (stand.get("profit_by_bp") or {}).get(int(_bpi[0])) if _bpi else None
        if not mb or not e or e.get("cost_unit") is None:
            _schreiben(f"\n=== {name} (type {tid}) ===\nNO COMPARISON: My Blueprints "
                       "not loaded, or no profit row for this item.\n")
            return
        # SOFORT eine Zeile (Nutzer 06.10.2026: "nix da" - der Bericht entstand
        # erst am Ende des Hintergrund-Jobs; wer vorher schloss, bekam nichts).
        _schreiben(f"\n=== {name} (type {tid}) === started, wait for "
                   "'Report written' before closing\n")
        try:
            self.statusBar().showMessage(t("Comparison running \u2026"), 60000)
        except Exception:
            pass
        bp = int(_bpi[0])
        o0 = dict(mb["opts"])
        if mb.get("jc_fuer"):
            o0["jobcost_by_tid"] = mb["jc_fuer"](tid)   # Stufen dieser Zeile
        if mb.get("me_fuer"):
            o0.update(mb["me_fuer"](tid))              # Struktur-ME (emm445)
        if e.get("mb_dv") is not None:
            o0["inv_decryptor_map"] = {bp: e["mb_dv"]}
        start = {"qty": int(e.get("mb_qty") or 1), "pfn": mb["pm"].get,
                 "recipes": mb["recipes"], "opts": o0}

        _namen = dict(stand.get("names") or {})
        _namen.update(getattr(self, "_bd_names_ref", None) or {})

        def job():
            from .mw_helpers import me_vergleich
            schritte = kosten_zerlegen(
                lambda q, pf, rc, op: industry.production_plan(tid, q, pf, rc, op),
                start, ziel)
            # JE ITEM: wer macht den ME-Unterschied (emm446)? Nur gebaute
            # Fertigungs-Items des Bauplans.
            try:
                _pl = industry.production_plan(tid, ziel["qty"], ziel["pfn"],
                                               ziel["recipes"], dict(ziel["opts"]))
                _rc = ziel["recipes"]
                _fert = [x for x in ((_pl or {}).get("build_runs") or {})
                         if x not in (getattr(_rc, "reaction_products", None)
                                      or set())]
                me_zeilen = me_vergleich(_fert, start["opts"], ziel["opts"])
            except Exception as _mx:
                me_zeilen = [("ERROR", str(_mx)[:120], None)]
            return schritte, me_zeilen

        def done(erg):
            schritte, me_zeilen = erg
            self._mb_vergleich_ergebnis = schritte

            def _z(v):
                return "-" if v is None else f"{v:,.0f}".replace(",", "'")
            zl = [f"\n=== {name} (type {tid}) ===",
                  f"My Blueprints: cost/unit {_z(e.get('cost_unit'))}, sell "
                  f"{_z(e.get('sell'))}, profit/unit {_z(e.get('profit'))}, decryptor "
                  f"{e.get('decryptor') or '-'}, quantity {start['qty']}",
                  f"Build plan: quantity {ziel['qty']}",
                  "step | cost/unit | delta | material | job | invention | stock"]
            for s in schritte:
                tl = s.get("teile") or {}
                zl.append(" | ".join([s["schritt"], _z(s.get("je_stk")),
                                      _z(s.get("delta")), _z(tl.get("mat")),
                                      _z(tl.get("job")), _z(tl.get("inv")),
                                      _z(tl.get("stock"))])
                          + (f" | ERROR {s['fehler']}" if s.get("fehler") else ""))
            zl.append("(order matters: interactions land on the later step. "
                      "Last row = build plan.)")
            if me_zeilen:
                zl.append("ME per item (blueprint ME / rig / role, in %) - "
                          "My Blueprints vs build plan:")
                for _t, _a, _b in me_zeilen:
                    if _t == "ERROR":
                        zl.append("  ERROR " + str(_a))
                        continue
                    zl.append("  %s: %s / %s / %s  vs  %s / %s / %s" % (
                        _namen.get(_t) or _t, _a[0], _a[1], _a[2],
                        _b[0], _b[1], _b[2]))
            zl.append("")
            _schreiben("\n".join(zl))
            try:
                self.statusBar().showMessage(t("Report written: {datei}").format(
                    datei=os.path.basename(pfad)), 8000)
            except Exception:
                pass

        def fail(err):
            _schreiben(f"ERROR: {str(err)[:300]}\n")

        self._run(Worker(job), done, fail, overlay=False)

    def _jobs_art_name(self, activity_id):
        return {1: t("Manufacturing"), 3: t("TE research"), 4: t("ME research"),
                5: t("Copying"), 7: t("Reverse engineering"), 8: t("Invention"),
                9: t("Reaction"), 11: t("Reaction")}.get(
                    int(activity_id or 0), f"#{activity_id}")

    # KARTEN STATT TABELLE (emm330, Nutzer 02.10.2026: "kein Excel-Tabellen-
    # Simulator bitte, mehr Uebersicht, mit wenigen Blicken verstaendlich, mit
    # Farben arbeiten, Charaktere nebeneinander" -> Vorschlag "Karten
    # nebeneinander" gewaehlt). Je Charakter eine Kachel: drei Slot-Leisten
    # (Fertigung cyan, Reaktion violett, Science amber; fertig gruen), darunter
    # gleiche Jobs zusammengefasst mit Fortschrittsbalken.
    _JOB_FARBE = {"mfg": "CYAN", "react": "VIOLET", "sci": "AMBER"}

    def _jobs_farbe(self, art):
        return getattr(theme, self._JOB_FARBE.get(art, "CYAN"))

    # ------------------------------------------------------------------
    # STOCK LOCATIONS (emm458, Nutzer 07.10.2026: "wo die Materialien der
    # Bauplaene rumliegen, bei welchem Charakter was liegt ... Strukturen,
    # Container, Frachtcontainer ... Suchspalte ... neuer Tab wie Industry
    # Jobs"; Rueckfrage: Name "Stock locations", Item zuerst, Material der
    # gespeicherten + eingefrorenen Plaene, Bedarf daneben).
    # Logik rein in eve_trader/lagerorte.py; hier nur Abruf + Anzeige.
    # ------------------------------------------------------------------

    def _lager_seite_bauen(self):
        """STOCK LOCATIONS als KARTEN je Ort (emm461, Nutzer: "hier erkenne
        ich gar nichts, weder Charaktere noch Karten ... ich haette lieber
        die Locations als Karten, meistens hat man nur 4-5 Baustrukturen,
        vielleicht eine Legende rechts, wo man waehlen kann, auf welchen
        Strukturen / NPC-Stationen Materialien ueberhaupt getrackt werden
        sollen ... generell etwas aehnlich wie der Industry-Jobs-Tab").
        ERSETZT den einen grossen Baum aus emm458."""
        from PySide6.QtWidgets import QPlainTextEdit, QScrollArea
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(14, 10, 14, 10)
        v.setSpacing(8)
        kopf = QHBoxLayout(); kopf.setSpacing(10)
        titel = QLabel(t("STOCK LOCATIONS"))
        # AMBER WIE JEDE ANDERE UEBERSCHRIFT (emm918, Nutzer 14.11.2026).
        titel.setStyleSheet(f"font-size:13px; letter-spacing:2px; font-weight:800; "
                            f"color:{theme.AMBER};")
        titel.setToolTip(t(
            "Where the material of your saved, frozen build plans is lying: "
            "one card per station or structure, per item the character (or "
            "corp hangar) and the container, nested containers included. The "
            "game only takes material from the hangar of the character who "
            "starts the job - this page shows who has to move what. Counted "
            "as needed is only what the runs you have NOT built yet still "
            "take. Ship cargo and fittings do not count, like everywhere in "
            "Eve MoMa."))
        kopf.addWidget(titel)
        kopf.addStretch()
        self._lager_plan_cb = QComboBox()
        self._lager_plan_cb.setMinimumWidth(220)
        self._lager_plan_cb.setToolTip(t(
            "Which plans' material to list. Saved, frozen plans that are not "
            "completed. The search below finds any item regardless."))
        self._lager_plan_cb.currentIndexChanged.connect(lambda _i: self._lager_zeichnen())
        ohne_mausrad(self._lager_plan_cb)
        kopf.addWidget(self._lager_plan_cb)
        self._lager_kauf_btn = QPushButton(t("Copy shopping list"))
        self._lager_kauf_btn.setIcon(icons.icon("cart"))
        self._lager_kauf_btn.setStyleSheet(theme.amber_rahmen_knopf())
        self._lager_kauf_btn.setToolTip(t(
            "Everything that is really missing across ALL listed plans, as "
            "Name<TAB>quantity for EVE's multibuy. Only material your plans "
            "BUY - anything they build themselves stays out, so you never buy "
            "what you are about to produce. Your saved shopping list is not "
            "touched."))
        self._lager_kauf_btn.clicked.connect(lambda: self._lager_kaufliste_kopieren())
        # DIE KOPF-KNOEPFE DUERFEN SCHRUMPFEN (emm500, b66 auf seinem
        # Windows rot: Seite 1281 px - dort messen dieselben Texte
        # ~1,4-1,6x breiter, Lehre vom 19.09.2026, drei Kopfzeilen-Knoepfe
        # in Meine Bauplaene). Volle Breite, solange Platz ist.
        self._lager_kauf_btn.setMinimumWidth(40)
        kopf.addWidget(self._lager_kauf_btn)
        self._lager_auf_btn = QPushButton(t("Expand all"))
        self._lager_auf_btn.setIcon(icons.icon("plus"))   # b55: Bedienelemente tragen ein Symbol
        self._lager_auf_btn.clicked.connect(lambda: self._lager_aufklappen())
        self._lager_auf_btn.setMinimumWidth(40)
        kopf.addWidget(self._lager_auf_btn)
        self._lager_refresh_btn = QPushButton(t("Refresh"))
        self._lager_refresh_btn.setIcon(icons.icon("refresh"))
        self._lager_refresh_btn.setStyleSheet(theme.amber_rahmen_knopf())
        self._lager_refresh_btn.clicked.connect(lambda: self._lager_laden())
        self._lager_refresh_btn.setMinimumWidth(40)
        kopf.addWidget(self._lager_refresh_btn)
        # (emm1364) "?" - Rundgang durch diese Seite.
        self._lager_hilfe_btn = self._hilfe_knopf("stock")
        kopf.addWidget(self._lager_hilfe_btn)
        v.addLayout(kopf)
        # DIE GRAUE STATUSZEILE STEHT IN IHRER EIGENEN ZEILE (emm540,
        # Nutzer 12.10.2026: "Stocklocations wegen der unnoetigen anzeige
        # in grau haben die buttons wie Copy shoppingslist usw in Gold,
        # kaum Platz und werden zusammengedrueckt" - seine Knoepfe hiessen
        # nur noch "sh<", "Expa", "Re<"). Sie ist seit emm476/478/528 lang
        # geworden (Stand, Datenalter, Job-Warnungen, abgeschaltete Orte)
        # und drueckte die drei Knoepfe daneben zusammen. KurzLabel statt
        # QLabel (Muster emm362/334): bei Platzmangel "..." statt
        # abgeschnitten, der volle Text im Tooltip und in voller_text() -
        # ein nicht kuerzbares Label wuerde die Seitenbreite sprengen
        # (b66-Ratsche: Seiten 5 und 6 bleiben unter 820 px).
        self._lager_stand_lbl = KurzLabel("")
        self._lager_stand_lbl.setObjectName("Muted")
        v.addWidget(self._lager_stand_lbl)
        # UNVOLLSTAENDIGE DATEN SIND KEINE EINKAUFSLISTE (emm476, Nutzer:
        # "jetzt ist es noch schlimmer geworden"): scheitert ein Asset- oder
        # Job-Abruf, fehlt Bestand bzw. Fortschritt - die roten Fehlbetraege
        # sind dann ZU HOCH, und genau daraus entsteht ein unnoetiger
        # Nachkauf. Die Zeile stand bisher nur hinten in der Statuszeile und
        # wurde dort abgeschnitten. Jetzt steht sie rot und breit oben, und
        # "Copy shopping list" ist in dem Fall gesperrt.
        self._lager_warn_lbl = QLabel("")
        self._lager_warn_lbl.setWordWrap(True)
        self._lager_warn_lbl.setStyleSheet(
            f"background:#3A1A18; color:{theme.RED}; "
            f"border:1px solid {theme.RED}; border-radius:{theme.RAD}; "
            f"padding:6px 10px; font-weight:700;")
        self._lager_warn_lbl.hide()
        v.addWidget(self._lager_warn_lbl)
        # SUCHFELD - mehrzeilig, damit eine Hangar-Kopie (Name<TAB>Menge je
        # Zeile) oder eine Einkaufsliste direkt eingefuegt werden kann.
        self._lager_suche = QPlainTextEdit()
        self._lager_suche.setPlaceholderText(t(
            "Type or paste item names - one per line (a hangar copy with "
            "quantities works too)"))
        self._lager_suche.setFixedHeight(52)
        self._lager_suche.setTabChangesFocus(True)
        self._lager_suche_timer = QTimer(page)
        self._lager_suche_timer.setSingleShot(True)
        self._lager_suche_timer.timeout.connect(lambda: self._lager_zeichnen())
        # SICHTBARER WEG ZURUECK (emm487, Nutzer nach Rechtsklick "Search
        # for this item": "jetzt komme ich nicht mehr zurueck, die Karte von
        # Dockside ist klein geworden") - die Suche filtert die Karten,
        # solange Text im Feld steht, aber das sah man nirgends. Der Knopf
        # erscheint nur bei aktiver Suche und leert sie mit einem Klick.
        self._lager_suche_leeren = QPushButton(t("Clear search"))
        self._lager_suche_leeren.setIcon(icons.icon("close"))
        self._lager_suche_leeren.setStyleSheet(theme.amber_rahmen_knopf())
        self._lager_suche_leeren.setToolTip(t(
            "Back to all items – the search filters the cards as long "
            "as text is in the box."))
        self._lager_suche_leeren.setVisible(False)
        self._lager_suche_leeren.clicked.connect(
            lambda: (self._lager_suche.setPlainText(""),
                     self._lager_suche_timer.stop(),
                     self._lager_zeichnen()))
        self._lager_suche.textChanged.connect(
            lambda: (self._lager_suche_leeren.setVisible(
                bool(self._lager_suche.toPlainText().strip())),
                self._lager_suche_timer.start(250)))
        _s_reihe = QHBoxLayout()
        _s_reihe.setContentsMargins(0, 0, 0, 0)
        _s_reihe.setSpacing(8)
        _s_reihe.addWidget(self._lager_suche, 1)
        _s_reihe.addWidget(self._lager_suche_leeren, 0,
                           Qt.AlignTop)
        v.addLayout(_s_reihe)
        # GESAMT-LEISTE wie bei Industry Jobs (emm346/emm461): getrackte
        # Orte, Items, Fehlbetraege - auf einen Blick, bevor man die Karten
        # liest.
        self._lager_summe_box = QWidget()
        _sb = QHBoxLayout(self._lager_summe_box)
        _sb.setContentsMargins(0, 0, 0, 0); _sb.setSpacing(10)
        self._lager_kacheln = {}
        for _schl, _titel, _farbe in (("locs", t("LOCATIONS"), theme.CYAN),
                                      ("items", t("ITEMS"), theme.GREEN),
                                      ("short", t("MISSING"), theme.RED)):
            _k, _zl, _ul = self._industrie_kachel(_titel, _farbe)
            _sb.addWidget(_k, 1)
            self._lager_kacheln[_schl] = {"rahmen": _k, "zahl": _zl, "unter": _ul}
        v.addWidget(self._lager_summe_box)
        body = QHBoxLayout(); body.setSpacing(12)
        self._lager_raster = KartenRaster(breite=440)
        _sc = QScrollArea(); _sc.setWidgetResizable(True)
        _sc.setFrameShape(QScrollArea.NoFrame)
        _sc.setWidget(self._lager_raster)
        body.addWidget(_sc, 1)
        # Der Sortierer haengt am Raster (emm775) - er erbt Hover,
        # Knopf-Schutz und Mitscrollen von `KartenSortierer`.
        from .mw_basis import RasterSortierer as _RS775
        self._jobs_sortierer = _RS775(
            self._jobs_raster, _sc,
            lambda w: getattr(w, "_jobs_cid", None),
            self._jobs_anordnung_merken, parent=page)
        self._jobs_sortierer.aktiv = bool(
            self.settings.get("jobs_karten_manuell"))
        # ORTE AN/AUS (Nutzer: "eine Legende rechts, wo man waehlen kann,
        # auf welchen Strukturen / NPC-Stationen Materialien ueberhaupt
        # getrackt werden sollen"). Gemerkt in settings["lager_orte_aus"]
        # (die AUSgeschalteten) - ein neuer Ort ist damit von selbst an.
        panel = QFrame(); panel.setObjectName("Card")
        panel.setFixedWidth(240)
        self._lager_panel = panel                     # emm1364: Hilfe-Tour
        pv = QVBoxLayout(panel)
        pv.setContentsMargins(10, 10, 10, 10); pv.setSpacing(6)
        _pt = QLabel(t("LOCATIONS"))
        _pt.setStyleSheet(f"font-size:13px; letter-spacing:2px; font-weight:800; "
                          f"color:{theme.AMBER};")
        pv.addWidget(_pt)
        _ph = QLabel(t("Material at a location you switch off counts nowhere - "
                       "not in the shortfall either."))
        _ph.setObjectName("Muted"); _ph.setWordWrap(True)
        _ph.setStyleSheet(f"font-size:{theme.FS_SMALL};")
        pv.addWidget(_ph)
        self._lager_schalter_box = QVBoxLayout(); self._lager_schalter_box.setSpacing(4)
        pv.addLayout(self._lager_schalter_box)
        self._lager_alle_btn = QPushButton(t("All on"))
        self._lager_alle_btn.setIcon(icons.icon("check"))   # b55: Bedienelemente mit Symbol
        self._lager_alle_btn.setToolTip(t(
            "Switch every location on - or, when all are on, off at once."))
        self._lager_alle_btn.clicked.connect(lambda: self._lager_alle_umschalten())
        pv.addWidget(self._lager_alle_btn)
        # NUR BAU-STRUKTUREN - WIE DER BAUPLAN (emm632, Nutzer 23.10.2026:
        # "wenn ich im Bauplan eingestellt habe dass nur materials von den
        # Baustrukturen die ich angegeben habe zaehlen soll, dann soll das
        # Stock Locations doch genauso machen, ... muesste man die selbe
        # Einstellung machen koennen"). Stock Locations zaehlte bisher IMMER
        # global (eigene Orte-Liste `lager_orte_aus`, unabhaengig von den an
        # Baupläne verlinkten Strukturen `bau_stock_scope`/
        # `verlinkte_struktur_ids`) - waehrend "Already on hand" im Bauplan-
        # Fenster nur die Strukturen zaehlt, die DORT verlinkt sind. Lag
        # Material an einem global eingeschalteten, aber nicht verlinkten
        # Ort, zeigten beide Seiten unterschiedliche Fehlbetraege fuer
        # DIESELBEN Materialien. Dieser Knopf schaltet die Orte-Liste mit
        # EINEM Klick auf exakt dieselbe Menge um, die der Bauplan auch
        # zaehlt - keine automatische Aenderung, der Nutzer entscheidet.
        self._lager_struct_btn = QPushButton(t("Only build structures (like plan)"))
        self._lager_struct_btn.setIcon(icons.icon("factory"))
        self._lager_struct_btn.setToolTip(t(
            "Switches on exactly the structures linked under Settings → "
            "Structures (the same set the build plan's own „Already on "
            "hand“ uses when its stock scope is not „everywhere“) - "
            "every other location goes off, so both pages agree."))
        self._lager_struct_btn.clicked.connect(
            lambda: self._lager_nur_strukturen())
        pv.addWidget(self._lager_struct_btn)
        # KRUEMEL-ORTE AUS (emm912): ein Knopf, nie automatisch.
        self._lager_kruemel_btn = QPushButton(t("Switch off crumb locations"))
        self._lager_kruemel_btn.setIcon(icons.icon("close"))
        self._lager_kruemel_btn.setToolTip(t(
            "Switches off every location that is on but holds fewer than "
            "{k} different items - a single ship, one contract. Your other "
            "switches stay as they are.").format(k=self.LAGER_ARTEN_MINI))
        self._lager_kruemel_btn.clicked.connect(
            lambda: self._lager_kruemel_knopf())
        pv.addWidget(self._lager_kruemel_btn)
        pv.addStretch()
        body.addWidget(panel)
        v.addLayout(body, 1)
        self._lager_daten = None
        self._lager_stand_ts = 0.0
        self._lager_laeuft = False
        self._lager_karten = {}          # {ort_id: Karte} - b-Suite
        self._lager_schalter = {}        # {ort_id: Knopf} - b-Suite
        self._lager_schalter_orte = None
        # ALLE 5 MIN NEU PRUEFEN, WAEHREND DIE SEITE OFFEN IST (emm629,
        # Nutzer 23.10.2026: "ESI checks haben einen zu hohen Zeit
        # Intervall, ich moechte das Stocklocations und Bauplan mind alle
        # 5 min ESI checken ob sich meine Personal Assets also meine
        # materials veraendert haben"). Vorher lief die Nachlade-Pruefung
        # nur beim NAVIGIEREN hierher (_bau_nav(6)) und erst ab 10 Min.
        # Alter - wer auf der Seite blieb, sah veraltete Zahlen nicht von
        # selbst neu. Jetzt zusaetzlich ein Taktgeber: alle 5 Min. dieselbe
        # Pruefung wie beim Betreten (_lager_seite_gezeigt, Schwelle
        # ebenfalls auf 5 statt 10 Min. gesenkt) - aber NUR solange die
        # Lagerorte-Seite auch wirklich zu sehen ist (b_stack-Index 6),
        # sonst wuerde ein ganz anderer offener Reiter stundenlang stille
        # ESI-Abrufe ausloesen, die niemand sieht.
        self._lager_poll_uhr = QTimer(page)
        self._lager_poll_uhr.setInterval(300_000)
        self._lager_poll_uhr.timeout.connect(self._lager_poll_tick)
        self._lager_poll_uhr.start()
        return page

    def _lager_poll_tick(self):
        """Taktgeber-Ziel fuer `self._lager_poll_uhr` (emm629) - stoesst die
        normale Nachlade-Pruefung nur an, waehrend die Lagerorte-Seite auch
        wirklich offen ist."""
        try:
            if getattr(self, "b_stack", None) is not None and \
                    self.b_stack.currentIndex() == 6:
                self._lager_seite_gezeigt()
        except Exception as _e629:
            self._log_exception("Lagerorte 5-Min-Takt", str(_e629))

    def _lager_seite_gezeigt(self):
        """Aus _bau_nav(6): beim ersten Zeigen und ab 5 min Alter laden
        (emm629 - vorher 10 min; der Nutzer will Aenderungen an seinen
        Assets spaetestens nach 5 Min. sehen. ESI selbst cacht /assets/
        serverseitig weiterhin bis zu einer Stunde - das kann kein
        Client-Takt umgehen, s. `esi._assets_meta`)."""
        import time as _t
        self._lager_plaene_fuellen()
        # SUCHE BEIM BETRETEN LEEREN (emm488, Nutzer: "wenn ich die Tabs
        # wechsle ... und wieder zurueck soll das Suchfeld leer sein").
        # Signale geblockt, sonst zeichnete der 250-ms-Timer doppelt;
        # folgt kein Laden, zeichnet die Seite einmal selbst neu.
        # "Where is it?" (emm459) setzt seinen Suchtext NACH diesem Aufruf
        # und bleibt damit erhalten.
        _suche_war = bool(self._lager_suche.toPlainText())
        if _suche_war:
            self._lager_suche.blockSignals(True)
            self._lager_suche.setPlainText("")
            self._lager_suche.blockSignals(False)
            self._lager_suche_timer.stop()
            self._lager_suche_leeren.setVisible(False)
        if self._lager_daten is None or _t.time() - self._lager_stand_ts > 300:
            self._lager_laden()
        elif _suche_war:
            self._lager_zeichnen()

    def _lager_plaene_fuellen(self):
        from .. import lagerorte
        cb = self._lager_plan_cb
        alt = cb.currentData()
        cb.blockSignals(True)
        cb.clear()
        cb.addItem(t("All frozen plans"), None)
        for p in lagerorte.plaene_fuer_lagerorte(self.settings):
            cb.addItem(str(p.get("label") or p.get("item_name") or p.get("id")),
                       p.get("id"))
        ix = cb.findData(alt) if alt is not None else 0
        cb.setCurrentIndex(ix if ix >= 0 else 0)
        cb.blockSignals(False)

    def _lager_ort_namen(self, orte, char_fuer_ort):
        """{ort_id: Name} aus den bekannten Quellen - Bau-Strukturen, Hubs/
        Favoriten, FRUEHER AUFGELOESTE Namen, NPC-Stationen (oeffentlich);
        unbekannte STRUKTUREN ueber die Charaktere, die dort Assets haben.

        emm462 (Nutzer-Screenshot: zwei Orte standen als "#1045682518989"):
        (1) es wird JEDER Charakter mit Assets an diesem Ort probiert, nicht
        nur der erste - Andockrecht hat oft nur einer (Muster aus
        `_reload_locations`); (2) ein 420 (ESI-Fehlerbudget erschoepft)
        bricht sofort ab, danach bringt Weiterprobieren nur noch mehr 420er;
        (3) ein einmal aufgeloester Name wird in `lager_ort_namen` gemerkt
        und beim naechsten Laden ohne Abruf benutzt - so bleibt er auch da,
        wenn das Fehlerbudget gerade knapp ist."""
        namen = {}
        for bs in (self.settings.get("bau_structures") or []):
            sid = bs.get("link_structure_id")
            if sid and bs.get("name"):
                namen[int(sid)] = str(bs["name"])
        try:
            for o in self._link_orte():
                if o.get("structure_id") and o.get("name"):
                    namen.setdefault(int(o["structure_id"]), str(o["name"]))
        except Exception:
            pass
        _gemerkt = dict(self.settings.get("lager_ort_namen") or {})
        for k, v in _gemerkt.items():
            try:
                if v:
                    namen.setdefault(int(k), str(v))
            except (TypeError, ValueError):
                continue
        offen = [o for o in orte if o not in namen]
        stationen = [o for o in offen if 0 < o < 2 ** 31]
        if stationen:
            try:
                namen.update(esi.orts_namen(stationen) or {})
            except Exception:
                pass
        client_id = self.settings.get("client_id")
        fehl = 0
        budget_weg = False
        neu = {}
        for o in offen:
            if o in namen or o < 2 ** 31 or fehl >= 8 or budget_weg:
                continue
            _cands = char_fuer_ort.get(o) or []
            if not isinstance(_cands, (list, tuple)):
                _cands = [_cands]
            for cid in _cands:
                if not cid or not client_id:
                    continue
                try:
                    info = esi.resolve_structure(client_id, int(cid), int(o)) or {}
                except Exception as _se:
                    _code = getattr(getattr(_se, "response", None),
                                    "status_code", None)
                    if _code == 420:
                        budget_weg = True
                        break
                    continue
                if info.get("name"):
                    namen[o] = str(info["name"])
                    neu[str(o)] = str(info["name"])
                    break
            if o not in namen:
                fehl += 1
        # Bleibt eine Struktur namenlos, sagt die Liste WARUM - eine nackte
        # Nummer sieht aus wie ein Fehler (Nutzer: "in der Locations-Legende
        # gibts noch 2 Strukturen ohne Namen, nur Zahlen mit #"). Den Namen
        # einer Struktur gibt EVE nur Charakteren mit Andockrecht.
        for o in orte:
            if o not in namen and o >= 2 ** 31:
                namen[o] = t("Structure (no docking access) \u00b7 #{id}").format(id=o)
        if neu:
            _gemerkt.update(neu)
            self.settings["lager_ort_namen"] = _gemerkt
            config.save_settings_async(self.settings)
        return namen

    def _lager_laden(self):
        if getattr(self, "_lager_laeuft", False):
            return
        client_id = self.settings.get("client_id")
        chars = store.list_characters()
        if not client_id or not chars:
            self._lager_stand_lbl.setText(t("No characters linked."))
            return
        settings = self.settings

        def job():
            from .. import lagerorte
            import time as _t
            ctypes = esi.container_type_ids_safe()
            # LADERAUM DER FRACHTSCHIFFE ZAEHLT MIT (emm1316) - am Ort des
            # Schiffs, wie alles andere dort ein- und ausschaltbar.
            _ft1316 = esi.frachter_type_ids_safe()
            zeilen, failed = [], []
            # WIE VIEL hat ESI je Charakter/Corp geliefert (emm477)? Nur so
            # faellt ein STILL zu kleiner Abruf auf - er macht den
            # Fehlbetrag zu hoch, und genau daraus wurde ein Nachkauf.
            asset_n = {}
            _asset_alter = []        # Sekunden, je Charakter (emm528)
            # DASSELBE ALTER, ABER JE NAME (emm745). Nutzer 28.10.2026:
            # "ich schiebe die Items oft ueber den Stationshandel rueber,
            # das ist ein Handelsfenster zwischen zwei charakteren". Jeder
            # Charakter hat seinen EIGENEN /assets/-Cache mit eigenem
            # Ablauf - nach einer Uebergabe gibt es also ein Fenster von
            # bis zu einer Stunde, in dem der Absender schon frisch
            # gelesen ist (Ware weg) und der Empfaenger noch alt (Ware
            # noch nicht da). Dann liegt das Material in KEINER Antwort,
            # ohne dass irgendetwas kaputt waere. Die Schrumpf-Warnung
            # kann das nur sagen, wenn sie das Alter der ANDEREN kennt.
            _alter_je_name = {}
            besitzer_namen = {}
            beh_namen = {}
            char_fuer_ort = {}      # {ort: [cid, ...]} - ALLE, die dort Assets haben
            for ch in chars:
                cid = int(ch["character_id"])
                name = ch.get("character_name") or ch.get("name") or str(cid)
                besitzer_namen[("char", cid)] = name
                try:
                    assets = esi._fetch_all_assets(client_id, cid)
                except Exception as _ae:
                    self._log_exception(f"Stock locations: assets {name}", str(_ae))
                    failed.append(name)
                    continue
                z = lagerorte.zeilen_aus_assets(assets, ctypes, cid, "char",
                                                frachter_typen=_ft1316)
                # DIE SCHRUMPF-WARNUNG ZAEHLT DEN LADERAUM NICHT MIT (emm1318,
                # Fund der Durchsicht vor 1.1.8): ein beladener Frachter, der
                # abdockt, ist kein zu kleiner ESI-Abruf - mit seinen Zeilen
                # im Zaehler haette die Seite bis zu zwei Stunden "n instead
                # of m stacks" gewarnt. Gezaehlt wird wie vor emm1316.
                asset_n[name] = sum(1 for _r in z if "schiff" not in _r)
                # WIE ALT IST DIESER BESTAND? (emm528) CCP cacht /assets/
                # rund eine Stunde - frisch Gekauftes oder gerade
                # Abgeliefertes steht noch nicht drin. Das aelteste Alter
                # ueber alle Charaktere kommt in die Kopfzeile.
                try:
                    _ag = esi.assets_age_seconds(cid)
                    if _ag is not None:
                        _asset_alter.append(float(_ag))
                        _alter_je_name[name] = float(_ag)    # emm745
                except Exception:
                    pass
                for r in z:
                    _l = char_fuer_ort.setdefault(r["ort"], [])
                    if cid not in _l:
                        _l.append(cid)
                ids = lagerorte.behaelter_ids(z)
                if ids:
                    try:
                        for k, nm in (esi.fetch_asset_names(client_id, cid, sorted(ids))
                                      or {}).items():
                            if nm:
                                beh_namen[k] = nm
                    except Exception:
                        pass
                zeilen.extend(z)
            # CORP-HANGARS (nur mit dem Corp-Schalter, EIN Abruf je Corp wie
            # ueberall - corp.abrufplan ueber _corp_rollen).
            _corp_jobs_plan = {}      # {corp_id: via_cid} fuer den Job-Abruf
            if settings.get("use_corp"):
                from .. import corp as _corp
                _co = {"ohne_rolle": [], "relink": [], "failed": [],
                       "keine_division": False, "aktiv": True, "bp_ok": True}
                try:
                    _, plan, _pj = self._corp_rollen(client_id, chars, _co)
                    _corp_jobs_plan = dict(_pj or {})
                except Exception:
                    plan = {}
                    # Rollen unbekannt -> Corp-Jobs unbekannt. None heisst
                    # unten "ehrlich als Fehler melden", nicht "keine Corp".
                    _corp_jobs_plan = None
                divs = _corp.divisions_bereinigt(settings.get("corp_divisions"))
                for corp_id, via in sorted((plan or {}).items()):
                    try:
                        cname = esi.fetch_corporation_name(corp_id)
                    except Exception:
                        cname = f"#{corp_id}"
                    besitzer_namen[("corp", int(corp_id))] = t("Corp: {name}").format(name=cname)
                    try:
                        ca = esi.fetch_corporation_assets(client_id, via, corp_id)
                    except Exception as _ce:
                        self._log_exception(f"Stock locations: corp assets {cname}", str(_ce))
                        failed.append(t("Corp: {name}").format(name=cname))
                        continue
                    zc = lagerorte.zeilen_aus_assets(ca, ctypes, int(corp_id), "corp",
                                                     divisions=divs,
                                                     frachter_typen=_ft1316)
                    asset_n[t("Corp: {name}").format(name=cname)] = sum(
                        1 for _r in zc if "schiff" not in _r)       # emm1318
                    for r in zc:
                        _l = char_fuer_ort.setdefault(r["ort"], [])
                        if via not in _l:
                            _l.append(via)
                    zeilen.extend(zc)
            # MATERIAL IN OFFENEN VERTRAEGEN (emm760; Rechnung emm745,
            # Nutzer 28.10.2026: 18'240'750 Pyerite "ploetzlich fehlend",
            # Aufloesung "ich habe alles von Peanut Motor zu Leziris
            # Lezflow getauscht" - ein nicht angenommener Vertrag haelt
            # die Ware fest, ESI meldet sie bei KEINEM Beteiligten unter
            # /assets/). Die Posten kommen als normale Zeilen mit dem
            # synthetischen Behaelter "Offener Vertrag" dazu: sie zaehlen
            # im Fehlbetrag mit ("liegt in einem offenen Vertrag" statt
            # "fehlt") und sind am Ort des Vertrags sichtbar. Gezaehlt
            # werden NUR Vertraege EIGENER Aussteller: die Ware hat
            # UNSEREN Hangar verlassen und gehoert bis zur Annahme noch
            # uns; was ein Fremder uns anbietet, gehoert uns erst nach
            # der Annahme (dann steht es regulaer in /assets/). Scope je
            # Charakter vorab aus dem Token geprueft (granted_scopes,
            # lokal) - vor dem Re-link wuerde sonst jeder Aufbau je
            # Charakter ein 403 ins Log schreiben.
            from .. import vertraege as _vt760
            _v_scope_fehlt, _v_fehler, _v_listen = [], [], []
            for ch in chars:
                cid = int(ch["character_id"])
                _nm760 = ch.get("character_name") or str(cid)
                try:
                    _sc760 = esi.granted_scopes(client_id, cid) or set()
                except Exception:
                    _sc760 = set()
                if config.CONTRACTS_SCOPE not in _sc760:
                    _v_scope_fehlt.append(_nm760)
                    continue
                try:
                    _v_listen.append(
                        esi.fetch_character_contracts(client_id, cid) or [])
                except Exception as _ve760:
                    _v_fehler.append(_nm760)
                    self._log_exception(
                        f"Stock locations: contracts {_nm760}", str(_ve760))
            _eigene760 = [int(c["character_id"]) for c in chars]
            _v_offen = {k: v for k, v
                        in _vt760.offene_vertraege(_v_listen).items()
                        if _vt760.beteiligte(v, _eigene760) == "aussteller"}
            _v_items = {}
            for _vid760, _v760 in sorted(_v_offen.items()):
                try:
                    _v_items[_vid760] = esi.fetch_character_contract_items(
                        client_id, int(_v760.get("issuer_id") or 0), _vid760)
                except Exception as _ie760:
                    _v_items[_vid760] = None
                    self._log_exception(
                        f"Stock locations: contract items #{_vid760}",
                        str(_ie760))
            _v_fehlend = _vt760.fehlende_items(_v_offen, _v_items)
            _vz760, _v_benutzt = _vt760.lager_zeilen(_v_offen, _v_items)
            for _vid760, _v760 in _v_benutzt.items():
                # Anzeigename des synthetischen Behaelters: wohin geht es?
                _emp760 = besitzer_namen.get(
                    ("char", int(_v760.get("assignee_id") or 0)))
                if str(_v760.get("type") or "") == "courier":
                    _lbl760 = t("Courier contract (in transit)")
                elif _emp760:
                    _lbl760 = t("Open contract to {name}").format(
                        name=_emp760)
                else:
                    _lbl760 = t("Open contract")
                beh_namen[-int(_vid760)] = _lbl760
                _o760 = int(_v760.get("start_location_id") or 0)
                _iss760 = int(_v760.get("issuer_id") or 0)
                if _o760 and _iss760:
                    _l = char_fuer_ort.setdefault(_o760, [])
                    if _iss760 not in _l:
                        _l.append(_iss760)
            zeilen.extend(_vz760)
            plaene = lagerorte.plaene_fuer_lagerorte(settings)
            # NOCH OFFENER Bedarf (emm463): die lokale Job-Zuordnung sagt,
            # welche Runs dieser Plan schon gebaut hat - kein ESI-Abruf.
            try:
                _zuord = store.job_zuordnung_details()
            except Exception as _ze:
                self._log_exception("Stock locations: job assignments", str(_ze))
                _zuord = {}
            # NOCH NICHT ZUGEORDNETE JOBS (emm475, Nutzer: "jetzt habe ich
            # schon nachgekauft, das darf auf keinen Fall jemals wieder
            # passieren"): die Job-Zuordnung laeuft nur beim Aufbau des
            # Runplaners eines Plans. Wer einen Job startet und den Plan
            # danach nicht oeffnet, hat sein Material im Spiel weg, waehrend
            # die Seite den Bedarf noch voll zeigt - genau so entstand der
            # unnoetige Nachkauf. Jobs, die GENAU EIN Plan gebaut haben
            # kann, zaehlen deshalb hier mit; mehrdeutige kommen als
            # sichtbare Warnung (`job_offen`), nie still.
            _jobs_alle, _job_fehler = [], False
            for ch in chars:
                try:
                    _jobs_alle += esi.fetch_active_jobs(
                        client_id, int(ch["character_id"]),
                        include_delivered=True) or []
                except Exception as _je:
                    _job_fehler = True
                    self._log_exception(
                        f"Stock locations: jobs {ch.get('character_name')}",
                        str(_je))
            # CORP-JOBS ZAEHLEN WIE CHARAKTER-JOBS (emm482, Nutzer 09.10.2026:
            # "Corp Jobs funktionieren exakt gleich wie normale Jobs?" - hier
            # NICHT: die Seite holte nur Charakter-Jobs. Ein Corp-Job wurde
            # weder festgeschrieben noch mitgezaehlt, sein Material war im
            # Spiel weg, der Fehlbetrag blieb zu hoch - dieselbe Luecke wie
            # emm475, nur fuer Corp-Bauer). Ein Abruf je Corp (corp.abrufplan,
            # Rolle Factory_Manager); scheitert er oder sind die Rollen
            # unbekannt, gilt dieselbe Regel wie bei den Charakteren: nichts
            # festschreiben, rote Zeile (emm476). Doppelte job_ids filtert
            # zuteilbare_jobs; /characters/.../industry/jobs enthaelt keine
            # Corp-Jobs (geprueft, emm389).
            if _corp_jobs_plan is None:
                _job_fehler = True
            else:
                for _c482, _v482 in sorted(_corp_jobs_plan.items()):
                    try:
                        _jobs_alle += esi.fetch_corporation_jobs(
                            client_id, int(_v482), int(_c482),
                            include_delivered=True) or []
                    except Exception as _je:
                        _job_fehler = True
                        self._log_exception(
                            f"Stock locations: corp jobs #{_c482}", str(_je))
            try:
                _vergeben = store.job_zuordnung_alle() or {}
            except Exception as _ve:
                self._log_exception("Stock locations: job assignments 2", str(_ve))
                _vergeben = {}
                _job_fehler = True
            # Items, die NOCH ANDERE offene Plaene bauen (auch nicht
            # eingefrorene) - damit ist ein Job nicht mehr eindeutig.
            from .mw_helpers import MainWindowHelpers as _MH475
            _ids = {str(p.get("id")) for p in plaene}
            _fremd = set()
            for _p in (settings.get("bau_saved_plans") or []):
                if not isinstance(_p, dict) or _p.get("done_manual"):
                    continue
                if str(_p.get("id")) in _ids:
                    continue
                _fremd |= set(_MH475.plan_baut_items(_p))
            _extra, _job_offen, _fest = ({}, [], 0)
            if not _job_fehler:
                _tr, _job_offen = lagerorte.zuteilbare_jobs(
                    _jobs_alle, plaene, _vergeben, _fremd)
                # FESTSCHREIBEN (emm478, Nutzer-Entscheid "still
                # festschreiben"): bisher lief die Zuordnung NUR beim Aufbau
                # des Runplaners eines Plans - wer 30 Jobs startet und den
                # Plan nicht oeffnet, hatte sie nirgends. Eindeutig heisst:
                # GENAU EIN offener Plan baut das Item, der Job startete
                # nach dessen Einfrieren. Die erste Entscheidung gewinnt
                # (INSERT OR IGNORE); korrigieren kann der Nutzer sie im
                # Runplaner unter "Job assignments".
                for _jid, _pid, _tid, _runs, _akt in _tr:
                    _e = _extra.setdefault(_pid, {})
                    _e[_tid] = _e.get(_tid, 0) + _runs
                    try:
                        if store.job_zuordnung_setzen(
                                _jid, _pid, _tid, _runs, "eindeutig"):
                            _fest += 1
                    except Exception as _fe:
                        self._log_exception(
                            "Stock locations: assign job", str(_fe))
                # STUFEN RUN-ZAHL + BAU-PRIORITAET (emm484, Nutzer: "ja
                # unbedingt genau so bauen!"): bauen ZWEI Plaene dasselbe
                # Item, blieb der Job bisher eine Warnung, bis man einen
                # Plan im Runplaner oeffnete - nur dort liefen die Stufen
                # aus emm430. Jetzt laufen DIESELBEN Helfer auch hier.
                _job_offen, _fest2 = self._lager_stufen_zuordnen(
                    _job_offen, _extra, _vergeben)
                _fest += _fest2
            # Nur noch fuer die ANZEIGE: Items, die ein Plan selbst baut,
            # bleiben mit Menge und Ort sichtbar (emm527) - ihren Bedarf
            # meldet dieser Plan nicht mehr.
            gebaut_tids = lagerorte.gebaute_tids(plaene)
            # ESI-VERZUG (emm620, Nutzer: "Moma sagt ich haette genuegend
            # Material aber ingame kan ich die letzten 2 Runs von Tungsten
            # Carbide wiedermal nicht machen"): 3 von 5 Blaupausenkopien
            # liefen schon, ihr Material war im Hangar weg - /assets/ ist bis
            # zu 1 h gecacht und zeigte den Hangar noch VOLL. `short` verglich
            # also gegen zu viel "verfuegbares" Material. Dieselbe Rechnung
            # wie beim Bauplan-Materials-Reiter (emm424, `lag_verbrauch`),
            # hier zum ersten Mal auch auf dieser Seite: Jobs NACH dem
            # aeltesten Asset-Stand ueber alle Charaktere (konservativ -
            # Regel 3, lieber zu viel abgezogen als zu wenig) zaehlen mit
            # ihrer Basismenge (ohne ME) als "im Spiel schon verbraucht".
            _lag = {}
            try:
                from .mw_helpers import lag_verbrauch
                _jobs_by_tid620 = {}
                for _j620 in _jobs_alle:
                    _pid620 = _j620.get("product_type_id")
                    if _pid620:
                        _jobs_by_tid620.setdefault(int(_pid620), []).append(_j620)
                _esi_stock_ts620 = (_t.time() - max(_asset_alter)) \
                    if _asset_alter else None

                def _mats_620(pid, act):
                    if act not in (1, 9, 11):
                        return None
                    try:
                        _rec620 = industry.recipes_cached()
                    except Exception:
                        return None
                    _bp620 = (getattr(_rec620, "product_to_bp", None)
                              or {}).get(int(pid))
                    if not _bp620:
                        return None
                    return (getattr(_rec620, "bp_materials", None)
                            or {}).get((_bp620[0], _bp620[1]))
                _lag = lag_verbrauch(_jobs_by_tid620, _esi_stock_ts620, _mats_620)
            except Exception as _lg620:
                self._log_exception("Stock locations: ESI-Verzug", str(_lg620))
                _lag = {}
            # emm626: dieselbe DRITTE Quelle wie der Bauplan selbst
            # (gedeckelt-und-strittig-sichere ESI-Ablieferung seit dem
            # Einfrieren) - EINMAL global berechnet, damit die Einzelplan-
            # Aufrufe (Liste mit nur [p]) nicht faelschlich annehmen, es
            # gaebe nur diesen einen Plan, wenn es um "umstritten" geht.
            try:
                _rec626 = industry.recipes_cached()
            except Exception:
                _rec626 = None
            _umstritten626 = lagerorte.umstrittene_tids(plaene)
            bedarf = lagerorte.bedarf_aus_plaenen(
                plaene, _zuord, _extra, delivered_jobs=_jobs_alle,
                recipes=_rec626, umstritten=_umstritten626)
            bedarf_je_plan = {p.get("id"): lagerorte.bedarf_aus_plaenen(
                [p], _zuord, _extra, delivered_jobs=_jobs_alle,
                recipes=_rec626, umstritten=_umstritten626) for p in plaene}
            tids = {r["tid"] for r in zeilen} | set(bedarf)
            # Behaelter ohne eigenen Namen heissen nach ihrem Typ.
            beh_typ = lagerorte.behaelter_typen(zeilen)
            tids |= set(beh_typ.values())
            namen = dict(store.cached_names(sorted(tids)) or {}) if tids else {}
            fehlt = [x for x in tids if x not in namen]
            if fehlt:
                try:
                    namen.update(esi.resolve_names(fehlt) or {})
                except Exception:
                    pass
            for i, tid in beh_typ.items():
                if not beh_namen.get(i):
                    beh_namen[i] = namen.get(tid) or f"#{tid}"
            orte = {r["ort"] for r in zeilen}
            ort_namen = self._lager_ort_namen(orte, char_fuer_ort)
            # Ein Vertrag ohne start_location_id landet auf dem Pseudo-Ort
            # 0 (emm760) - der braucht einen Namen statt "#0".
            if 0 in orte:
                ort_namen[0] = t("Contract (location unknown)")
            # STILL ZU KLEINER ABRUF (emm477): zweimal gemessen am
            # 08.10.2026 - 3'886 -> 2'501 Asset-Zeilen, 38 Mio Stueck weg,
            # ohne einen einzigen ESI-Fehler. Sinkt die Zeilenzahl eines
            # Charakters deutlich, ist der Fehlbetrag zu hoch.
            _schrumpf = []
            try:
                _schrumpf, _stand_neu = lagerorte.bestand_schrumpf(
                    asset_n, settings.get("lager_asset_stand") or {})
                settings["lager_asset_stand"] = _stand_neu
                config.save_settings_async(settings)
            except Exception as _se:
                self._log_exception("Stock locations: asset count", str(_se))
            return {"zeilen": zeilen, "namen": namen, "ort_namen": ort_namen,
                    "besitzer_namen": besitzer_namen, "beh_namen": beh_namen,
                    "bedarf": bedarf, "bedarf_je_plan": bedarf_je_plan,
                    "lag": _lag,
                    "built": gebaut_tids,
                    "asset_alter": (max(_asset_alter) if _asset_alter else None),
                    "asset_alter_je_char": _alter_je_name,       # emm745
                    "job_extra": _extra, "job_offen": _job_offen,
                    "job_fehler": _job_fehler, "schrumpf": _schrumpf,
                    "job_fest": _fest,
                    # OFFENE VERTRAEGE (emm760): wie viele zaehlen mit,
                    # und was davon NICHT lesbar war - unlesbar heisst
                    # "die Mengen sind unvollstaendig", nie still.
                    "vertrag_n": len(_v_benutzt),
                    "vertrag_fehler": _v_fehler,
                    "vertrag_fehlend": len(_v_fehlend),
                    "vertrag_scope_fehlt": _v_scope_fehlt,
                    # ESI-FEHLERBUDGET (emm480): ein 420 waehrend des Abrufs
                    # beantwortet GAR NICHTS mehr - dann sind diese Zahlen
                    # unvollstaendig, auch wenn kein einzelner Abruf geworfen
                    # hat (die Lage vom 09.10.2026, fehler.log 13:33).
                    "budget_420": esi.budget_erschoepft(),
                    "failed": failed, "ts": _t.time()}

        def done(res):
            self._lager_laeuft = False
            self._lager_daten = res
            self._lager_stand_ts = res.get("ts") or 0.0
            self._lager_plaene_fuellen()
            self._lager_zeichnen()

        def fail(_err):
            self._lager_laeuft = False
            self._lager_stand_lbl.setText(t("Loading failed."))

        self._lager_laeuft = True
        self._lager_stand_lbl.setText(t("Loading assets of all characters \u2026"))
        self._run(Worker(job), done, fail, overlay=False)

    def _lager_aus(self):
        """Die AUSgeschalteten Orte (Strings).

        SEIT emm905 STARTET EIN NEUER ORT AUS, nicht an - siehe
        `_lager_neue_orte_aus`.
        """
        return {str(x) for x in (self.settings.get("lager_orte_aus") or [])}

    def _lager_neue_orte_aus(self, orte, arten=None):
        """EIN NEU AUFGETAUCHTER ORT: AN ODER AUS NACH SORTEN (emm905/912).

        emm905 (Nutzer 13.11.2026, "Stock Locations sind einfach neu
        voellig zufaellig Stationen hinzugefuegt worden. das will ich so
        nicht"): bis dahin war jeder neue Ort sofort AN und rechnete mit;
        ein Kurier-Vertrag brachte Stationen herein, in denen nie etwas
        gelagert wurde. Seitdem startete JEDER neue Ort AUS.

        emm912 (Nutzer 14.11.2026): entschieden wird nach der Anzahl
        VERSCHIEDENER Items (`lagerorte.arten_je_ort`), nicht nach der
        Menge - 1 Mio Tritanium in einem Vertrag ist kein Lager, 60
        Sorten in einer Station sind eines. Ab `LAGER_ARTEN_AN` Sorten
        startet ein ERSTMALIG gesehener Ort AN, sonst AUS.

        DIE ERSTE BEGEGNUNG IST DER HEIKLE FALL: wer MoMa schon benutzt,
        darf nicht beim naechsten Start alles umgeschaltet vorfinden.
        Darum wird beim allerersten Mal (Schluessel `lager_orte_bekannt`
        fehlt) der IST-Zustand nur GEMERKT und nichts geschaltet.
        Bekannte Orte - also alles, was der Nutzer selbst geschaltet hat -
        werden NIE angefasst.

        Rueckgabe: ([Namen neu AUS], [Namen neu AN]). Die Seite MELDET
        beides; ein stilles Schalten waere derselbe Fehler wie vorher.
        """
        _arten = arten or {}
        _ids = [str(o) for o, _n, _m in orte]
        _roh = self.settings.get("lager_orte_bekannt")
        if _roh is None:
            # ERSTE BEGEGNUNG: nur merken, nichts schalten.
            self.settings["lager_orte_bekannt"] = sorted(_ids)
            config.save_settings_async(self.settings)
            return [], []
        _bekannt = {str(x) for x in (_roh or [])}
        _neu = [(o, n) for o, n, _m in orte if str(o) not in _bekannt]
        if not _neu:
            return [], []
        _aus = self._lager_aus()
        _neu_aus, _neu_an = [], []
        for o, n in _neu:
            if int(_arten.get(int(o), 0) or 0) >= self.LAGER_ARTEN_AN:
                _aus.discard(str(o))
                _neu_an.append(n)
            else:
                _aus.add(str(o))
                _neu_aus.append(n)
        self.settings["lager_orte_aus"] = sorted(_aus)
        self.settings["lager_orte_bekannt"] = sorted(_bekannt | set(_ids))
        config.save_settings_async(self.settings)
        return _neu_aus, _neu_an

    def _lager_kruemel_aus(self, orte, arten):
        """KRUEMEL-ORTE AUS (emm912): schaltet jeden EINGESCHALTETEN Ort mit
        weniger als `LAGER_ARTEN_MINI` verschiedenen Items aus. Nur auf
        Knopfdruck - nie beim Zeichnen, sonst ueberschriebe MoMa die
        Schalter des Nutzers. Rueckgabe: Namen der abgeschalteten Orte."""
        _arten = arten or {}
        _aus = self._lager_aus()
        _weg = [(o, n) for o, n, _m in orte
                if str(o) not in _aus
                and int(_arten.get(int(o), 0) or 0) < self.LAGER_ARTEN_MINI]
        if not _weg:
            return []
        self.settings["lager_orte_aus"] = sorted(
            _aus | {str(o) for o, _n in _weg})
        config.save_settings_async(self.settings)
        return [n for _o, n in _weg]

    def _lager_kruemel_knopf(self):
        """Knopf "Switch off crumb locations" (emm912)."""
        from .. import lagerorte
        res = self._lager_daten or {}
        zeilen = res.get("zeilen") or []
        orte = lagerorte.orte_mit_bestand(zeilen, res.get("ort_namen") or {})
        if not orte:
            self._flash_tip(t(
                "No locations loaded yet - open Stock locations first."))
            return
        _weg = self._lager_kruemel_aus(orte, lagerorte.arten_je_ort(zeilen))
        _aus = self._lager_aus()
        for _ort, _b in (getattr(self, "_lager_schalter", None) or {}).items():
            _an = str(_ort) not in _aus
            _b.blockSignals(True)
            _b.setChecked(_an)
            _b.blockSignals(False)
            self._jobs_schalter_stil(_b, _an)
        self._lager_alle_btn_stand()
        self._lager_zeichnen()
        self._flash_tip(t(
            "{n} location(s) with fewer than {k} different items switched "
            "off.").format(n=len(_weg), k=self.LAGER_ARTEN_MINI))

    def _lager_ort_schalten(self, ort, an):
        aus = self._lager_aus()
        if an:
            aus.discard(str(ort))
        else:
            aus.add(str(ort))
        self.settings["lager_orte_aus"] = sorted(aus)
        config.save_settings_async(self.settings)
        _b = (getattr(self, "_lager_schalter", None) or {}).get(int(ort))
        if _b is not None:
            self._jobs_schalter_stil(_b, an)
        self._lager_alle_btn_stand()
        self._lager_zeichnen()

    # -- ENTFERNTE ORTE (emm1151) ------------------------------------------
    def _lager_weg(self):
        """{str(ort): war_verlinkt} der per Rechtsklick entfernten Orte."""
        w = self.settings.get("lager_orte_weg")
        return dict(w) if isinstance(w, dict) else {}

    def _lager_weg_abgleichen(self, zeichnen=False):
        """Entfernte Orte gegen die verlinkten Strukturen halten: ein neu
        verlinkter Ort kommt zurueck (und ist AN). -> zurueckgeholte Orte."""
        from .mw_helpers import lager_weg_abgleich, verlinkte_struktur_ids
        alt = self._lager_weg()
        if not alt:
            return []
        bleibt, zurueck = lager_weg_abgleich(
            alt, verlinkte_struktur_ids(self.settings))
        if bleibt == alt and not zurueck:
            return []
        self.settings["lager_orte_weg"] = bleibt
        if zurueck:
            self.settings["lager_orte_aus"] = sorted(
                self._lager_aus() - set(zurueck))
        config.save_settings_async(self.settings)
        if zurueck:
            self._lager_schalter_orte = None      # Liste neu bauen
            self._flash_tip(t(
                "{n} removed location(s) are back in Stock locations "
                "(linked again).").format(n=len(zurueck)))
            if zeichnen and getattr(self, "_lager_daten", None):
                try:
                    self._lager_zeichnen()
                except Exception as _e1151:
                    self._log_exception("Stock Locations: Ort zurueck",
                                        str(_e1151))
        return zurueck

    def _lager_ort_entfernen(self, ort, name=""):
        """Rechtsklick "Remove from this list": der Ort verschwindet aus der
        Liste und zaehlt nirgends, bis seine Struktur neu verlinkt wird."""
        from .mw_helpers import verlinkte_struktur_ids
        try:
            ort = int(ort)
        except (TypeError, ValueError):
            return False
        _ver = ort in {int(x) for x in verlinkte_struktur_ids(self.settings)}
        weg = self._lager_weg()
        weg[str(ort)] = bool(_ver)
        self.settings["lager_orte_weg"] = weg
        config.save_settings_async(self.settings)
        self._lager_schalter_orte = None          # Liste neu bauen
        self._lager_zeichnen()
        self._flash_tip((t(
            "{name} removed. To bring it back, unlink its structure under "
            "Structures and link it again.") if _ver else t(
            "{name} removed. Link it as a structure under Structures to "
            "bring it back.")).format(name=str(name or ort)))
        return True

    def _lager_alle_umschalten(self):
        """EIN Knopf fuer beides (emm462, Nutzer: "ausserdem man einen
        All On/Off toggle"): sind alle Orte an, schaltet er alle aus - sonst
        alle an. Der Knopftext sagt immer, was der naechste Klick tut."""
        orte = [int(o) for o in (self._lager_schalter_orte or [])]
        alle_an = not (self._lager_aus() & {str(o) for o in orte})
        self.settings["lager_orte_aus"] = sorted(str(o) for o in orte) if alle_an else []
        config.save_settings_async(self.settings)
        for _b in (getattr(self, "_lager_schalter", None) or {}).values():
            _b.blockSignals(True)
            _b.setChecked(not alle_an)
            _b.blockSignals(False)
            self._jobs_schalter_stil(_b, not alle_an)
        self._lager_alle_btn_stand()
        self._lager_zeichnen()

    def _lager_nur_strukturen(self):
        """Knopf "Only build structures (like plan)" (emm632): schaltet
        Stock Locations auf GENAU die Orte, die auch der Bauplan zaehlt
        (`verlinkte_struktur_ids` - dieselbe Liste wie `_bfs_bestand_holen`
        und `_toggle_assets`s Struktur-Scope). Orte ohne Verlinkung (z.B.
        eine NPC-Station, an der nur privat Material liegt) gehen aus - wer
        sie trotzdem zaehlen will, schaltet sie danach von Hand wieder an;
        der Knopf ist ein Vorschlag, keine Sperre."""
        from .mw_helpers import verlinkte_struktur_ids
        _verlinkt = {int(s) for s in verlinkte_struktur_ids(self.settings)}
        orte = [int(o) for o in (self._lager_schalter_orte or [])]
        if not orte:
            self._flash_tip(t(
                "No locations loaded yet - open Stock locations first."))
            return
        if not _verlinkt:
            self._flash_tip(t(
                "No build structures linked yet - set them under Settings "
                "→ Structures first."))
            return
        self.settings["lager_orte_aus"] = sorted(
            str(o) for o in orte if o not in _verlinkt)
        config.save_settings_async(self.settings)
        for _ort, _b in (getattr(self, "_lager_schalter", None) or {}).items():
            _an = _ort in _verlinkt
            _b.blockSignals(True)
            _b.setChecked(_an)
            _b.blockSignals(False)
            self._jobs_schalter_stil(_b, _an)
        self._lager_alle_btn_stand()
        self._lager_zeichnen()
        self._flash_tip(t(
            "{n} build structure(s) switched on, everything else off – "
            "same set the build plan uses.").format(n=len(_verlinkt & set(orte))))

    def _lager_alle_btn_stand(self):
        """Beschriftung des Toggles: "All off", solange alle an sind."""
        btn = getattr(self, "_lager_alle_btn", None)
        if btn is None:
            return
        orte = [int(o) for o in (self._lager_schalter_orte or [])]
        alle_an = bool(orte) and not (self._lager_aus() & {str(o) for o in orte})
        btn.setText(t("All off") if alle_an else t("All on"))
        btn.setIcon(icons.icon("close" if alle_an else "check"))

    def _lager_schalter_bauen(self, orte):
        """Eine Zeile je Ort: Name + An/Aus-Knopf (wie die Charaktere bei
        Industry Jobs - dieselbe Knopf-Stelle `_jobs_schalter_stil`)."""
        box = self._lager_schalter_box
        while box.count():
            it = box.takeAt(0)
            _w = it.widget()
            if _w is not None:
                _w.deleteLater()
            elif it.layout() is not None:
                while it.layout().count():
                    _x = it.layout().takeAt(0).widget()
                    if _x is not None:
                        _x.deleteLater()
        self._lager_schalter = {}
        self._lager_schalter_namen = {}           # emm1151, b-Suite
        aus = self._lager_aus()
        for ort, name, menge in orte:
            row = QHBoxLayout(); row.setSpacing(6)
            nl = KurzLabel(str(name))
            nl.setToolTip(t("{name} \u00b7 {n} units").format(
                name=name, n=f"{int(menge):,}".replace(",", "'")))
            # (emm1151) Rechtsklick auf den Namen: Ort aus der Liste nehmen.
            # Als AKTION am Label (Qt zeigt das Menue selbst) - kein
            # eigenes Tabellen-Menue am Kopier-Mechanismus vorbei (aa441).
            from PySide6.QtGui import QAction
            _akt1151 = QAction(icons.icon("close"),
                               t("Remove from this list"), nl)
            _akt1151.triggered.connect(
                lambda _c=False, _o=ort, _n=name:
                self._lager_ort_entfernen(_o, _n))
            nl.addAction(_akt1151)
            nl.setContextMenuPolicy(Qt.ActionsContextMenu)
            self._lager_schalter_namen[int(ort)] = nl
            row.addWidget(nl, 1)
            btn = QPushButton()
            btn.setCheckable(True)
            btn.setFixedWidth(52)
            _an = str(ort) not in aus
            btn.setChecked(_an)
            self._jobs_schalter_stil(btn, _an)
            btn.toggled.connect(lambda an, _o=ort: self._lager_ort_schalten(_o, an))
            row.addWidget(btn)
            box.addLayout(row)
            self._lager_schalter[int(ort)] = btn
        self._lager_schalter_orte = [int(o) for o, _n, _m in orte]
        self._lager_alle_btn_stand()

    def _lager_baum_hoehe(self, baum):
        """Hoehe aus den SICHTBAREN Zeilen - die Karte waechst beim
        Aufklappen, statt eine eigene Bildlaufleiste zu bekommen."""
        n = 0

        def _zaehl(it):
            nonlocal n
            for i in range(it.childCount()):
                n += 1
                c = it.child(i)
                if c.isExpanded():
                    _zaehl(c)
        for i in range(baum.topLevelItemCount()):
            n += 1
            _t = baum.topLevelItem(i)
            if _t.isExpanded():
                _zaehl(_t)
        zh = baum.sizeHintForRow(0) if baum.topLevelItemCount() else 20
        return max(26, n * max(18, zh) + 8)

    def _lager_hoehe_nachziehen(self, baum):
        baum.setFixedHeight(self._lager_baum_hoehe(baum))

    def _lager_karte(self, k, fehlt=False):
        """Eine Karte je Ort (emm461): Kopf = Ort, darunter je Item eine
        aufklappbare Zeile (Charakter -> Container). `fehlt` = die Karte der
        Items, die an keinem eingeschalteten Ort liegen."""
        from PySide6.QtWidgets import QTreeWidget, QTreeWidgetItem
        _gebaut_l = (getattr(self, "_lager_daten", None) or {}).get("built") or set()
        card = QFrame(); card.setObjectName("Card")
        card.setMinimumWidth(420)
        v = QVBoxLayout(card)
        v.setContentsMargins(12, 10, 12, 10); v.setSpacing(5)
        kopf = QHBoxLayout(); kopf.setSpacing(8)
        name = QLabel(str(k["name"]))
        # ORTSNAME IN TEXTFARBE statt Cyan (emm918, Nutzer 14.11.2026:
        # "Cyan blau tut mir ueberall in den Augen weh"). Rot bleibt fuer
        # die Fehlt-Karte.
        name.setStyleSheet(f"color:{theme.RED if fehlt else theme.TEXT}; "
                           f"font-weight:800; font-size:{theme.FS_H2};")
        name.setToolTip(str(k["name"]))
        kopf.addWidget(name, 1)
        if k["short"]:
            _b = QLabel(t("{n} items missing").format(n=k["short"]))
            _b.setStyleSheet(f"background:{theme.RED}; color:{theme.BG}; "
                             f"font-weight:800; border-radius:{theme.RAD_KLEIN}; padding:1px 7px;")
            kopf.addWidget(_b)
        v.addLayout(kopf)
        unter = QLabel(t("{i} item(s) \u00b7 {n} units").format(
            i=len(k["items"]), n=f"{int(k['menge']):,}".replace(",", "'")))
        unter.setObjectName("Muted")
        unter.setStyleSheet(f"font-size:{theme.FS_SMALL};")
        v.addWidget(unter)
        if not k["items"] and not fehlt:
            # Eingeschalteter Ort, an dem nichts Gesuchtes liegt.
            _leer = QLabel(t("Nothing your plans still need lies here."))
            _leer.setObjectName("Muted")
            _leer.setStyleSheet(f"font-size:{theme.FS_SMALL};")
            _leer.setWordWrap(True)
            v.addWidget(_leer)
            card._lager_baum = None      # b-Suite
            card._lager_ort = k["ort"]
            return card
        baum = QTreeWidget()
        baum.setColumnCount(3)
        baum.setHeaderHidden(True)
        baum.setRootIsDecorated(True)
        baum.setIndentation(14)
        baum.setUniformRowHeights(True)
        baum.setFrameShape(QFrame.NoFrame)
        baum.setSelectionMode(QTreeWidget.ExtendedSelection)
        baum.setStyleSheet("QTreeWidget{background:transparent;}")
        baum.setColumnWidth(0, 230)
        baum.setColumnWidth(1, 120)
        kopier_menue(baum, lambda pos, _b=baum: self._lager_karte_menue(_b, pos))
        _amber = QBrush(QColor(theme.AMBER))
        _rot = QBrush(QColor(theme.RED))
        _mut = QBrush(QColor(theme.MUTED))

        def _z(n):
            return f"{int(n):,}".replace(",", "'")
        for it in k["items"]:
            # HABEN/BRAUCHEN IN EINEM BLICK (emm621, Nutzer: "in Stock
            # locations waere cool wenn man sieht wieviel man hat und
            # wieviel man braucht von allen Materialien"): vorher stand der
            # Bedarf nur im Hover-Tooltip von Spalte 2 - jetzt steht er
            # direkt in Spalte 1 neben dem Bestand ("haben / brauchen"),
            # fuer JEDES Item mit Bedarf, nicht nur die fehlenden.
            _ges_b = sum(q for _, q in (it.get("bedarf") or []))
            _menge_txt = (f"{_z(it['menge'])} / {_z(_ges_b)}" if it.get("bedarf")
                         else _z(it["menge"]))
            top = QTreeWidgetItem([it["name"], _menge_txt, ""])
            top.setData(0, Qt.UserRole, it["tid"])
            top.setData(0, ROLLE_KOPIERNAME, it["name"])
            top.setTextAlignment(1, Qt.AlignRight | Qt.AlignVCenter)
            f = top.font(0); f.setBold(True); top.setFont(0, f)
            _bd = " \u00b7 ".join(f"{_z(q)} {pl}" for pl, q in it["bedarf"])
            if it["short"] > 0:
                _st = t("missing {n}").format(n=_z(it["short"]))
                top.setText(2, _st)
                top.setForeground(2, _rot)
                # WELCHER BAUPLAN BRAUCHT ES (emm622, Nutzer: "missing
                # Items ich moechte gerne angezeigt bekommen fuer welchen
                # Bauplan sie fehlen"): stand bisher nur im Hover-Tooltip
                # von Spalte 2 (`_bd`) - jetzt als eigene Kind-Zeile je
                # Bauplan, direkt sichtbar, noch VOR der Orts-/Besitzer-
                # Aufschluesselung (zuerst "wofuer", dann "wo liegt was").
                for _pl622, _q622 in (it.get("bedarf") or []):
                    _pi622 = QTreeWidgetItem(
                        [t("needed by: {plan}").format(plan=_pl622),
                         _z(_q622), ""])
                    _pi622.setTextAlignment(1, Qt.AlignRight | Qt.AlignVCenter)
                    _pi622.setForeground(0, _rot)
                    top.addChild(_pi622)
            elif it["bedarf"] or int(it["tid"]) in _gebaut_l:
                # Ohne Bedarf, aber selbst gebaut (emm527): nichts zu tun -
                # dasselbe Haekchen wie bei gedecktem Bedarf.
                top.setText(2, "\u2713")
            # NICHT LOSE IM HANGAR (emm770). Nutzer 30.10.2026: "mir fehlt
            # Tritanium obwohl Bauplan und Stocklocations sagt, ich habe
            # alles" - gemessen war die Differenz zum Spiel AUF DIE
            # EINHEIT der Inhalt eines Containers. Ein Job zieht nur aus
            # dem Item-Hangar. Die Menge bleibt richtig, sie bekommt die
            # Fussnote; amber statt rot, denn es fehlt ja nichts - es
            # liegt nur falsch.
            _vp770 = int(it.get("verpackt", 0) or 0)
            if _vp770 > 0:
                _pi770 = QTreeWidgetItem(
                    [t("of which in containers/contracts - unpack first"),
                     _z(_vp770), ""])
                _pi770.setTextAlignment(1, Qt.AlignRight | Qt.AlignVCenter)
                _pi770.setForeground(0, _amber)
                _pi770.setForeground(1, _amber)
                _pi770.setToolTip(
                    0, t("An industry job can only take material that lies "
                         "LOOSE in the item hangar. What is in a container "
                         "(or still in an open contract) has to be unpacked "
                         "first - the game does not see it when you start "
                         "the job."))
                top.addChild(_pi770)
            if _bd:
                top.setToolTip(2, t("Still needed by plans: {b}").format(b=_bd)
                               + "\n" + t("{n} across all tracked locations").format(
                                   n=_z(it["gesamt"])))
            baum.addTopLevelItem(top)
            for bes in it.get("besitzer") or []:
                bi = QTreeWidgetItem([bes["name"], _z(bes["menge"]), ""])
                bi.setTextAlignment(1, Qt.AlignRight | Qt.AlignVCenter)
                bi.setForeground(0, _amber if bes["art"] == "corp" else _mut)
                top.addChild(bi)
                for pfad, q in bes["pfade"]:
                    txt = " \u203a ".join(pfad) if pfad else t("in hangar (no container)")
                    pi = QTreeWidgetItem([txt, _z(q), ""])
                    pi.setTextAlignment(1, Qt.AlignRight | Qt.AlignVCenter)
                    pi.setForeground(0, _mut)
                    if pfad:
                        pi.setIcon(0, icons.icon("package"))
                    bi.addChild(pi)
        # SPALTE 2 ("missing N'NNN") NIE ABSCHNEIDEN (emm628, Nutzer: "die
        # zahlen nicht ganz fertig das missing ist abgeschnitten, manchmal
        # je nach dem wie breit man das MoMa Fenster zieht"): ohne eigene
        # Breite ueberliess die Spalte Qt's Standard "letzte Spalte dehnt
        # sich" (stretchLastSection) - bei einem schmalen Fenster blieb ihr
        # dann weniger als der Text braucht, und "missing 21'252" wurde
        # hart abgeschnitten statt zu stehen. Feste Breite nach Inhalt UND
        # Stretch aus, damit kein spaeterer Resize sie wieder zuquetscht.
        baum.header().setStretchLastSection(False)
        baum.resizeColumnToContents(2)
        baum.expanded.connect(lambda _i, _b=baum: (
            self._lager_hoehe_nachziehen(_b), self._lager_auf_btn_stand()))
        baum.collapsed.connect(lambda _i, _b=baum: (
            self._lager_hoehe_nachziehen(_b), self._lager_auf_btn_stand()))
        v.addWidget(baum)
        self._lager_hoehe_nachziehen(baum)
        card._lager_baum = baum          # b-Suite
        card._lager_ort = k["ort"]
        return card

    def _lager_karte_menue(self, baum, pos):
        """Rechtsklick in einer Orts-Karte: "Copy" kommt vom Verteiler,
        dazu "Where is it?" (springt auf dieses Item in der Suche)."""
        from .mw_basis import kontext_menue
        it = baum.itemAt(pos)
        if it is None:
            return
        top = it
        while top.parent() is not None:
            top = top.parent()
        tid = top.data(0, Qt.UserRole)
        if not tid:
            return
        m = kontext_menue(baum)
        a = m.addAction(icons.icon("search"), t("Search for this item"))
        a.triggered.connect(lambda _c=False, _n=top.text(0): (
            self._lager_suche.setPlainText(_n), self._lager_zeichnen()))
        m.exec(baum.viewport().mapToGlobal(pos))

    def _lager_zeichnen(self):
        from .. import lagerorte
        res = self._lager_daten
        if not res:
            self._lager_raster.setze([])
            return
        zeilen = res.get("zeilen") or []
        namen = res.get("namen") or {}
        ort_namen = res.get("ort_namen") or {}
        orte = lagerorte.orte_mit_bestand(zeilen, ort_namen)
        # ENTFERNTE ORTE (emm1151) stehen nicht in der Liste und zaehlen
        # nirgends - sie fehlen damit auch in `aktiv` weiter unten.
        self._lager_weg_abgleichen()
        from .mw_helpers import lager_orte_ohne_weg
        orte = lager_orte_ohne_weg(orte, self._lager_weg())
        # NEUE ORTE ZUERST AUSSCHALTEN (emm905) - VOR dem Bauen der
        # Schalter, sonst stuenden sie beim ersten Zeichnen noch auf AN
        # und haetten einmal mitgerechnet.
        # SEIT emm912 NACH SORTEN: ab LAGER_ARTEN_AN verschiedenen Items
        # startet ein neuer Ort AN, sonst AUS - beides wird gemeldet.
        _neu905, _an912 = self._lager_neue_orte_aus(
            orte, lagerorte.arten_je_ort(zeilen))
        _meld912 = []
        if _neu905:
            _meld912.append(t(
                "{n} new location(s) found and switched OFF: {namen}. "
                "Switch them on in the list on the right if you want them "
                "counted.").format(n=len(_neu905),
                                   namen=", ".join(_neu905[:4])
                                   + (" …" if len(_neu905) > 4 else "")))
        if _an912:
            _meld912.append(t(
                "{n} new location(s) with at least {k} different items "
                "found and switched ON: {namen}.").format(
                    n=len(_an912), k=self.LAGER_ARTEN_AN,
                    namen=", ".join(_an912[:4])
                    + (" …" if len(_an912) > 4 else "")))
        if _meld912:
            self._lager_stand_lbl.setText(" ".join(_meld912))
        if [o for o, _n, _m in orte] != (self._lager_schalter_orte or None):
            self._lager_schalter_bauen(orte)
        aus = self._lager_aus()
        aktiv = [o for o, _n, _m in orte if str(o) not in aus]
        begriffe = lagerorte.suchbegriffe(self._lager_suche.toPlainText())
        pid = self._lager_plan_cb.currentData()
        bedarf = (res.get("bedarf_je_plan") or {}).get(pid) if pid is not None \
            else res.get("bedarf")
        bedarf = bedarf or {}
        # SELBSTGEBAUTES BLEIBT SICHTBAR (emm527): sein Bedarf steht seit
        # dem Umbau nicht mehr drin (wer ein Teil selbst baut, meldet es
        # nicht), aber die Seite heisst "wo liegt mein Material" - die
        # Zeile gehoert zum Nachsehen weiter her, nur eben ohne Fehlbetrag.
        nur = None if begriffe else (set(bedarf)
                                     | (res.get("built") or set()))
        # FREMDE ANSPRUECHE AUCH HIER (emm789, Audit 31.10.2026, K1/M1):
        # Einzelplan-Ansicht: dieselben Regeln wie der offene Bauplan -
        # die Ansprueche der ANDEREN reservierten Plaene mindern das
        # Verfuegbare, der eigene Anspruch schuetzt (Rang-Plaene ohne
        # Eigenschutz, wie in _recompute_bd_stock). Alle-Plaene-Ansicht:
        # reservierte, NIE eingefrorene Plaene stehen nicht in der
        # Bedarfs-Summe - ihr Anspruch wird abgezogen, sonst deckt ihr
        # reserviertes Hangar-Material rechnerisch fremde Fehlmengen.
        _fremd789, _eigen789 = {}, {}
        try:
            if pid is not None:
                _fremd789, _ = self._reserved_by_other_plans(
                    self.settings, pid)
                _eigen789 = self._reserved_by_this_plan(self.settings, pid)
                if str(pid) in self.plan_rang(self.settings):
                    _eigen789 = {}
            else:
                _in_ansicht789 = {str(_p) for _p in
                                  (res.get("bedarf_je_plan") or {})}
                _mitgl789 = set(self.buendel_mitglieder(self.settings))
                for _p789 in (self.settings.get("bau_saved_plans") or []):
                    if (not _p789.get("reserve") or _p789.get("done_manual")
                            or str(_p789.get("id")) in _in_ansicht789
                            or str(_p789.get("id")) in _mitgl789):
                        continue
                    for _t789, _q789 in (self.plan_anspruch_mitlaufend(
                            _p789) or {}).items():
                        _fremd789[int(_t789)] = (_fremd789.get(int(_t789), 0)
                                                 + int(_q789 or 0))
        except Exception as _e789:
            _fremd789, _eigen789 = {}, {}
            self._log_exception("Stock Locations: Ansprueche", str(_e789))
        karten, fehlt = lagerorte.karten(
            zeilen, namen, ort_namen, res.get("besitzer_namen") or {},
            res.get("beh_namen") or {}, bedarf=bedarf, nur_tids=nur,
            begriffe=begriffe, nur_orte=aktiv, lag=res.get("lag"),
            fremd_abzug=_fremd789, eigen_schutz=_eigen789)
        # Der Einkaufslisten-Knopf nimmt GENAU das, was hier steht - je Item
        # einmal (ein Item liegt oft an mehreren Orten).
        _fehl_items = {}
        for _k in karten:
            for _i in _k["items"]:
                _fehl_items.setdefault(int(_i["tid"]), _i)
        for _i in fehlt:
            _fehl_items.setdefault(int(_i["tid"]), _i)
        self._lager_fehl_items = list(_fehl_items.values())
        self._lager_karten = {}
        widgets = []
        if fehlt:
            # Bedarf, der an keinem eingeschalteten Ort liegt - eigene Karte
            # ganz vorn (Handlungsbedarf zuerst, wie die Job-Karten).
            _k = {"ort": 0, "name": t("Not at any tracked location"),
                  "menge": 0, "short": len(fehlt),
                  "items": [{"tid": x["tid"], "name": x["name"], "menge": 0,
                             "gesamt": 0, "bedarf": x["bedarf"],
                             "short": x["short"], "besitzer": []} for x in fehlt]}
            widgets.append(self._lager_karte(_k, fehlt=True))
        for k in karten:
            w = self._lager_karte(k)
            self._lager_karten[int(k["ort"])] = w
            widgets.append(w)
        self._lager_raster.setze(widgets)
        # KACHELN
        _n_items = len({i["tid"] for k in karten for i in k["items"]}) + len(fehlt)
        _n_short = len({i["tid"] for k in karten for i in k["items"]
                        if i["short"] > 0}) + len(fehlt)
        kc = self._lager_kacheln
        kc["locs"]["zahl"].setText(
            f'<span style="color:{theme.CYAN};">{len(aktiv)}</span>'
            f'<span style="color:{theme.MUTED}; font-size:{theme.FS_BASE}; '
            f'font-weight:400;"> / {len(orte)}</span>')
        kc["locs"]["unter"].setText(t("tracked"))
        kc["items"]["zahl"].setText(
            f'<span style="color:{theme.GREEN};">{_n_items}</span>')
        kc["items"]["unter"].setText(
            t("searched") if begriffe else t("still needed by your plans"))
        kc["short"]["zahl"].setText(
            f'<span style="color:{theme.RED if _n_short else theme.MUTED};">'
            f'{_n_short}</span>')
        kc["short"]["unter"].setText(t("not enough across all characters"))
        # WAS DIESE ZAHL NICHT ZAEHLT, GEHOERT DAZUGESAGT (emm677, Nutzer
        # 24.10.2026: "Stock Locations findet auch nichts was fehlt um
        # diese zu bauen" - und spaeter "Stock Locations sagt ich habe
        # alles"). Diese Seite meldet AUSDRUECKLICH keinen Bedarf fuer
        # Posten, die ein Plan SELBST BAUT (emm527b): ihre Erledigt-Karte
        # ist duenner als die des Bauplans, und eine anteilige Gutschrift
        # erzeugte hier nachweislich Fantasiezahlen (133'254 Rolled
        # Tungsten Alloy). Die Entscheidung ist richtig - aber sie stand
        # nirgends auf dem Bildschirm, und genau daran hat er heute
        # Stunden verloren. Die RECHNUNG bleibt, die AUSKUNFT kommt dazu.
        _tip_short = t(
            "Only items one of your plans BUYS. What a plan builds itself "
            "is deliberately not counted here - this page knows the build "
            "progress less well than the plan does, and guessing it "
            "produced wrong numbers before. For self-built items the run "
            "planner of that plan is the answer.")
        for _teil in ("zahl", "unter"):
            try:
                kc["short"][_teil].setToolTip(_tip_short)
            except Exception:
                pass
        # STAND
        from datetime import datetime as _dt
        teile = []
        if self._lager_stand_ts:
            teile.append(t("as of {zeit}").format(
                zeit=_dt.fromtimestamp(self._lager_stand_ts).strftime("%H:%M")))
        # DAS ECHTE ALTER DER BESTANDSDATEN (emm528, Nutzer: "ich habs da"
        # zu 5 R.A.M.- Robotics, die Stock locations als fehlend meldete -
        # "hat ESI evtl. noch nicht getrackt? ich habe es seit ca. 10
        # Minuten"). Die Uhrzeit oben ist der ABRUF; CCP cacht /assets/
        # rund eine Stunde. Was in dieser Zeit dazukam, fehlt hier noch.
        # Formatstelle und Schwelle (5 min) seit emm560 an EINER Stelle,
        # gemeinsam mit dem Bauplan-Kopf: `bestand_alter_text`.
        _alt_txt = self.bestand_alter_text(res.get("asset_alter"))
        if _alt_txt:
            teile.append(_alt_txt)
        # WARNUNGEN ZUERST (emm476): die Statuszeile wird rechts
        # abgeschnitten - was wichtig ist, steht vorn.
        # NIE STILL (emm475): ein Job, dessen Material im Spiel schon weg
        # ist, senkt den Bedarf nur, wenn er EINDEUTIG einem Plan gehoert.
        # Alles andere steht hier - sonst kauft der Nutzer nach, was er
        # gerade verbaut (genau der Schaden vom 08.10.2026).
        _n_of = len(res.get("job_offen") or [])
        if _n_of:
            teile.append(t("\u26a0 {n} job(s) belong to no plan - assign them")
                         .format(n=_n_of))
        _ex = res.get("job_extra") or {}
        _n_ex = sum(len(v or {}) for v in _ex.values())
        if _n_ex:
            # Gezaehlt werden ITEMS, nicht Jobs (emm478 - der alte Text sagte
            # "2 job(s)", gemeint waren 2 Materialien aus 33 Jobs).
            teile.append(t("{n} item(s) covered by jobs not yet assigned")
                         .format(n=_n_ex))
        if res.get("job_fest"):
            teile.append(t("{n} job(s) assigned automatically").format(
                n=res["job_fest"]))
        # emm620: ESI-Verzug sichtbar machen - sonst sieht die Korrektur aus
        # wie ein unerklaerter Sprung in "MISSING" (Regel 8).
        _n_lag = len(res.get("lag") or {})
        if _n_lag:
            teile.append(t("{n} item(s) corrected for jobs that already "
                           "consumed material ESI hasn't shown yet")
                         .format(n=_n_lag))
        # OFFENE VERTRAEGE (emm760): was mitzaehlt, steht dran; was NICHT
        # lesbar war, ist eine Warnung (Regel: gerechnet oder gemeldet,
        # nie still - dieselbe Linie wie emm475/480).
        if res.get("vertrag_n"):
            teile.append(t("{n} open contract(s) counted as stock").format(
                n=res["vertrag_n"]))
        _vf760 = res.get("vertrag_fehler") or []
        if _vf760:
            teile.append(t("⚠ contracts of {names} not readable - "
                           "stock incomplete").format(
                               names=", ".join(_vf760)))
        if res.get("vertrag_fehlend"):
            teile.append(t("⚠ {n} contract(s) without item list - "
                           "stock incomplete").format(
                               n=res["vertrag_fehlend"]))
        _vs760 = res.get("vertrag_scope_fehlt") or []
        if _vs760:
            teile.append(t("⚠ {n} character(s) can't share contracts "
                           "yet - re-link to count material in contracts")
                         .format(n=len(_vs760)))
        if len(aktiv) < len(orte):
            teile.append(t("{n} location(s) switched off").format(
                n=len(orte) - len(aktiv)))
        self._lager_stand_lbl.setText("  \u00b7  ".join(teile))
        self._lager_unvollstaendig_zeigen(res)
        self._lager_auf_btn_stand()

    def _lager_stufen_zuordnen(self, offen, extra, vergeben):
        """RUN-ZAHL und BAU-PRIORITAET auch beim stillen Festschreiben der
        Stock-locations-Seite (emm484, Nutzer: "ja unbedingt genau so
        bauen!").

        DIESELBEN Helfer wie der Runplaner (Regel 9 - kein Nachbau):
        `signatur_zuteilen` (genau EIN Plan hat exakt so viele offene Runs
        wie der Job -> ihm, Quelle "signatur"; ZWEI exakte Treffer ->
        mehrdeutig, die Prioritaet laesst sie liegen, emm430) und
        `prio_jobs_zuteilen` (Plan #1 der Bau-Reihenfolge, in den der Job
        GANZ passt, Quelle "prioritaet" - still seit emm430). Die Plaene
        kommen aus `_prio_plaene()` - exakt die Liste des Runplaners, samt
        schon belegter Runs aus der Zuordnungs-Tabelle. Was keine Stufe
        nimmt, bleibt die sichtbare Warnung (emm475: gerechnet oder
        gemeldet, nie still). Korrigierbar wie immer ueber "Job
        assignments" im Runplaner.

        Gezaehlt (in `extra`, je Plan) wird NUR, was wirklich geschrieben
        wurde: kam ein anderer dazwischen (INSERT OR IGNORE -> False),
        koennte der Job einem anderen Plan gehoeren - dann lieber eine
        Warnung fuer einen Ladevorgang als ein falscher Abzug (Regel 3).
        -> (offene Jobs ohne die zugeteilten, Anzahl festgeschrieben)."""
        from .mw_helpers import (MainWindowHelpers as _MH,
                                 prio_jobs_zuteilen, signatur_zuteilen)
        if not offen:
            return offen, 0
        try:
            _rx = set(industry.recipes_cached().reaction_products or ())
        except Exception as _re:
            # Ohne Rezeptdaten keine Aktivitaets-Pruefung - dann lieber
            # NICHT zuteilen (Regel 3); die Jobs bleiben sichtbare Warnung.
            self._log_exception("Stock locations: recipes for stages",
                                str(_re))
            return offen, 0

        def _ir(_t):
            return int(_t) in _rx

        def _ts(j):
            # Geliefert zaehlt ab dem ABLIEFERN, laufend ab dem START -
            # dieselbe Lesart wie der Runplaner (emm263/268).
            if (j or {}).get("status") == "delivered":
                return _MH._iso_job_ts(j.get("completed_date"))
            return _MH._iso_job_ts(j.get("start_date"))

        _js = []
        for j in offen:
            _t = _ts(j)
            if _t is None or j.get("job_id") is None:
                continue
            _js.append(dict(j, _ts=_t))
        if not _js:
            return offen, 0
        _verg = set()
        for _k in (vergeben or {}):
            try:
                _verg.add(int(_k))
            except (TypeError, ValueError):
                continue
        fest, zugeteilt = 0, {}
        _nach = {int(j["job_id"]): j for j in _js}
        _plaene = self._prio_plaene()
        _mehr = set()
        if _plaene:
            _vert, _mehr = signatur_zuteilen(_js, _plaene, _verg, _ir)
            for _jid, _pid in _vert.items():
                _j = _nach.get(int(_jid)) or {}
                try:
                    if store.job_zuordnung_setzen(
                            int(_jid), _pid, _j.get("product_type_id"),
                            _j.get("runs"), "signatur"):
                        fest += 1
                        zugeteilt[int(_jid)] = (_pid, _j)
                except Exception as _fe:
                    self._log_exception(
                        "Stock locations: assign job (run count)", str(_fe))
            _rest_js = [j for j in _js
                        if int(j["job_id"]) not in zugeteilt
                        and int(j["job_id"]) not in _mehr]
            if _rest_js:
                # Frisch gerechnet: `belegt` enthaelt jetzt auch die
                # Signatur-Treffer von eben (dieselbe Reihenfolge wie
                # _job_zuordnung_nachfuehren im Runplaner).
                _plaene2 = self._prio_plaene()
                _, _vert2 = prio_jobs_zuteilen(
                    _rest_js, _plaene2, _verg | set(zugeteilt), _ir)
                for _jid, _pid in _vert2.items():
                    _j = _nach.get(int(_jid)) or {}
                    try:
                        if store.job_zuordnung_setzen(
                                int(_jid), _pid, _j.get("product_type_id"),
                                _j.get("runs"), "prioritaet"):
                            fest += 1
                            zugeteilt[int(_jid)] = (_pid, _j)
                    except Exception as _fe:
                        self._log_exception(
                            "Stock locations: assign job (priority)",
                            str(_fe))
        for _jid, (_pid, _j) in zugeteilt.items():
            try:
                _t = int(_j.get("product_type_id") or 0)
                _r = int(_j.get("runs") or 0)
            except (TypeError, ValueError):
                continue
            if _t > 0 and _r > 0:
                _e = extra.setdefault(str(_pid), {})
                _e[_t] = _e.get(_t, 0) + _r
        rest = []
        for j in offen:
            try:
                if int(j.get("job_id")) in zugeteilt:
                    continue
            except (TypeError, ValueError):
                pass
            rest.append(j)
        return rest, fest

    def _lager_unvollstaendig_grund(self, res, nur_sperrend=False):
        """Warum die Zahlen dieser Seite ZU HOCH sein koennen - oder "".

        emm476 (Nutzer: "jetzt ist es noch schlimmer geworden"): scheitert
        ein Asset-Abruf, fehlt der Bestand dieses Charakters komplett;
        scheitert die Job-Liste, fehlt der Fortschritt. In beiden Faellen
        zeigt die Seite einen zu grossen Fehlbetrag, und genau daraus wurde
        am 08.10.2026 ein unnoetiger Nachkauf. EINE Stelle fuer die rote
        Zeile UND die Sperre des Einkaufs-Knopfs (Regel 9).

        `nur_sperrend` (emm767): NICHT jeder Grund sperrt noch. Der
        SCHRUMPF (ein Charakter liefert weniger Zeilen als zuletzt
        bestaetigt) ist seit heute reine WARNUNG - Nutzer 30.10.2026:
        "punkt 4 möchte ich nur eine warnung, keine kauf sperre".
        GRUND, von ihm gemessen und mehrfach belegt: er schiebt staendig
        Material zwischen Charakteren, jedes Schieben sieht fuer ESI aus
        wie ein gekuerzter Abruf, und die Sperre stand dadurch
        praktisch dauerhaft ("die geht nicht weg, die bleibt immer da ->
        Folge, ich kann nie eine einkaufsliste kopieren"). Die drei
        anderen Gruende sperren weiter: dort ist etwas WIRKLICH
        gescheitert (Abruf, Job-Liste, ESI-Budget), waehrend der Schrumpf
        nur ein VERDACHT ist, den der Nutzer selbst am besten beurteilt -
        er weiss, ob er gerade geschoben hat.
        """
        from ..sprache import t as _txt
        teile = []
        # ESI-FEHLERBUDGET ERSCHOEPFT (emm480, gemessen in seiner fehler.log
        # vom 09.10.2026 13:33): bei 420 antwortet CCP auf NICHTS mehr - weder
        # Assets noch Jobs noch Blaupausen. Das steht VOR allem anderen, weil
        # es die Ursache der uebrigen Meldungen ist.
        if (res or {}).get("budget_420") or esi.budget_erschoepft():
            teile.append(_txt(
                "ESI error budget used up (420) - CCP is answering nothing "
                "right now. Wait a minute, then press Refresh."))
        if (res or {}).get("failed"):
            teile.append(_txt(
                "Stock not loaded for: {names} - what is lying there is "
                "missing here.").format(names=", ".join(res["failed"])))
        if (res or {}).get("job_fehler"):
            teile.append(_txt(
                "Industry jobs not loaded - runs you have already built are "
                "missing here."))
        # WAS WAHRSCHEINLICH PASSIERT IST, STATT NUR "ESI LIEFERTE WENIGER"
        # (emm745). Der alte Satz klang nach Stoerung und schickte den
        # Nutzer auf "Refresh" - beim haeufigsten Grund hilft das nicht:
        # er hat die Sachen gerade einem anderen Charakter uebergeben
        # (Handelsfenster oder Vertrag), und dessen Bestand ist bei ESI
        # noch alt. Dann liegt das Material in KEINER Antwort, bis der
        # Cache des Empfaengers ablaeuft. Das Alter der ANDEREN Charaktere
        # steht daneben, damit man sieht, wie lange das noch dauert.
        _alt745 = (res or {}).get("asset_alter_je_char") or {}
        for _nm, _vor, _jetzt in (() if nur_sperrend
                                  else ((res or {}).get("schrumpf") or [])):
            _fremd745 = [v for k, v in _alt745.items()
                         if k != _nm and v is not None]
            _satz745 = _txt(
                "{name}: {jetzt} instead of {vor} stacks – did you just "
                "hand items to another character? Then they are in no "
                "answer at all until ESI re-reads the receiver.").format(
                    name=_nm, jetzt=_jetzt, vor=_vor)
            if _fremd745:
                _satz745 += " " + _txt(
                    "Stock data of the others is up to {min} min old."
                ).format(min=int(max(_fremd745) // 60))
            teile.append(_satz745)
        if not teile:
            return ""
        # ZWEI KOEPFE, WEIL ES ZWEI LAGEN SIND (emm767). "Do not buy from
        # this list" gehoert zu einem WIRKLICH gescheiterten Abruf - dort
        # ist der Knopf auch gesperrt. Steht nur der Schrumpf-Verdacht da,
        # ist der Knopf seit emm767 frei; derselbe harte Satz waere dann
        # ein Widerspruch zum klickbaren Knopf. Er sagt jetzt, was zu tun
        # ist: pruefen statt blind kaufen.
        _hart = True if nur_sperrend else bool(
            self._lager_unvollstaendig_grund(res, nur_sperrend=True))
        _kopf = (_txt("⚠ INCOMPLETE DATA - do not buy from this list!")
                 if _hart else
                 _txt("⚠ Stock may be incomplete - check before you buy."))
        return _kopf + "  " + "  ".join(teile)

    def _lager_unvollstaendig_zeigen(self, res):
        """Rote Zeile oben + Einkaufs-Knopf sperren (emm476).

        Seit emm767 sind das ZWEI Fragen: die rote Zeile zeigt ALLES
        (auch den Schrumpf), gesperrt wird nur noch bei wirklich
        gescheiterten Abrufen."""
        from ..sprache import t as _txt
        grund = self._lager_unvollstaendig_grund(res)
        _sperr = self._lager_unvollstaendig_grund(res, nur_sperrend=True)
        lbl = getattr(self, "_lager_warn_lbl", None)
        if lbl is not None:
            lbl.setText(grund)
            lbl.setVisible(bool(grund))
        btn = getattr(self, "_lager_kauf_btn", None)
        if btn is not None:
            btn.setEnabled(not _sperr)
            if _sperr:
                btn.setToolTip(_sperr)
            else:
                btn.setToolTip(_txt(
                    "Everything that is really missing across ALL listed "
                    "plans, as Name<TAB>quantity for EVE's multibuy. Only "
                    "material your plans BUY - anything they build "
                    "themselves stays out, so you never buy what you are "
                    "about to produce. Your saved shopping list is not "
                    "touched."))

    def _lager_kaufliste_kopieren(self):
        """"Giant Shopping List" (emm464, Nutzer: "ueber alle Baupläne hinweg
        sehen, was fehlt, und eine Giant Shopping List erstellen"): alles mit
        Fehlbetrag ausser dem, was die Plaene selbst bauen - als Multibuy-Text
        in die Zwischenablage. Die gespeicherte Einkaufsliste bleibt
        unberuehrt (Nutzer-Entscheid: "in die Zwischenablage").

        Ein ABGESCHALTETER Ort senkt den Einkauf NICHT (emm467, Nutzer:
        "nein da wird nix verschoben, sonst wuerde ich ja zbsp Jita
        einschalten wenn ich von da material nehmen wollte")."""
        from .. import lagerorte
        from PySide6.QtWidgets import QApplication
        # KEINE EINKAUFSLISTE AUS UNVOLLSTAENDIGEN DATEN (emm476): fehlt der
        # Bestand eines Charakters oder die Job-Liste, sind die Fehlbetraege
        # zu hoch - der Nutzer wuerde kaufen, was er schon hat.
        _grund = self._lager_unvollstaendig_grund(self._lager_daten or {},
                                                  nur_sperrend=True)
        if _grund:
            self._flash_tip(_grund)
            return
        posten = lagerorte.einkaufsliste(
            getattr(self, "_lager_fehl_items", None) or [])
        if not posten:
            self._flash_tip(t("Nothing is missing \u2013 nothing to buy."))
            return
        # DERSELBE PUFFER WIE UEBERALL (emm796, Audit 31.10.2026, G2):
        # `bau_buy_surplus` wirkte auf Einkaufswagen und Kopierknoepfen,
        # nur diese Liste kam ohne die versprochene Sicherheitsmarge -
        # dieselbe EINE Stelle (_buy_surplus_qty), kein zweiter Rechner.
        posten = [(_n796, self._buy_surplus_qty(_q796))
                  for _n796, _q796 in posten]
        QApplication.clipboard().setText(lagerorte.multibuy_text(posten))
        self._flash_tip(t("{n} materials copied for EVE's multibuy.").format(
            n=len(posten)))

    def _lager_aufklappen(self):
        """Ein Knopf, zwei Richtungen (Nutzer: "der Expand all Knopf soll auch
        Toggle sein und wieder alles zusammenziehen")."""
        _auf = not self._lager_alles_offen()
        for w in (getattr(self, "_lager_karten", None) or {}).values():
            _b = getattr(w, "_lager_baum", None)
            if _b is not None:
                _b.expandAll() if _auf else _b.collapseAll()
                self._lager_hoehe_nachziehen(_b)
        self._lager_auf_btn_stand()

    def _lager_alles_offen(self):
        """Ist JEDE Item-Zeile aufgeklappt? GEMESSEN, nicht gemerkt - nach
        einem Neuzeichnen sind die Karten wieder zu, und zugeklappt wird auch
        von Hand."""
        n = 0
        for w in (getattr(self, "_lager_karten", None) or {}).values():
            _b = getattr(w, "_lager_baum", None)
            if _b is None:
                continue
            for i in range(_b.topLevelItemCount()):
                n += 1
                if not _b.topLevelItem(i).isExpanded():
                    return False
        return n > 0

    def _lager_auf_btn_stand(self):
        """Der Knopf sagt immer, was der NAECHSTE Klick tut (wie 'All on/off')."""
        _b = getattr(self, "_lager_auf_btn", None)
        if _b is None:
            return
        _auf = self._lager_alles_offen()
        _b.setText(t("Collapse all") if _auf else t("Expand all"))
        _b.setIcon(icons.icon("minus" if _auf else "plus"))

    def _lager_zeigen(self, tid, name=None, plan_id=None):
        """Aus einem Bauplan-Fenster heraus: Stock locations mit DIESEM Item
        im Suchfeld und dem Plan im Dropdown oeffnen (emm459, Rechtsklick
        "Where is it?" im Runplaner und im Materialien-Reiter)."""
        if not hasattr(self, "_lager_suche"):
            return
        # Der Vorne-Halter des Bauplan-Fensters (emm416) wuerde das
        # Hauptfenster sonst in den ersten 20 s wieder nach hinten draengen.
        _vh = getattr(self, "_bd_vorne_halter", None)
        if _vh is not None:
            try:
                _vh.abschalten()
            except Exception:
                pass
        try:
            self._go_tab("build")
        except Exception:
            pass
        self._bau_nav(6)
        cb = self._lager_plan_cb
        ix = cb.findData(plan_id) if plan_id is not None else -1
        cb.blockSignals(True)
        cb.setCurrentIndex(ix if ix >= 0 else 0)
        cb.blockSignals(False)
        _nm = str(name or "").strip()
        if not _nm or _nm.startswith("#"):
            _nm = ((self._lager_daten or {}).get("namen") or {}).get(int(tid)) \
                or _nm or f"#{int(tid)}"
        self._lager_suche.setPlainText(_nm)
        self._lager_zeichnen()
        try:
            self.raise_()
            self.activateWindow()
        except Exception:
            pass

    def _wo_liegt_aktion(self, menu, tid, name):
        """Menue-Eintrag "Where is it?" (emm459) - EINE Stelle fuer Runplaner
        und Materialien-Reiter."""
        a = menu.addAction(icons.icon("map"), t("Where is it? (Stock locations)"))
        _pid = getattr(self, "_bd_open_plan_id", None)
        a.triggered.connect(lambda _c=False, _t=int(tid), _n=name, _p=_pid:
                            self._lager_zeigen(_t, _n, _p))
        return a

    def _wo_liegt_bp_aktion(self, menu, bp_name):
        """Menue-Eintrag "Where is the blueprint?" (emm1150, Nutzer
        01.12.2026: "ich moechte auch im runplaner rechtsklick where is it
        machen auf die blueprints und auch im Blueprints Tab im Bauplan").
        Oeffnet Stock locations mit dem BLAUPAUSEN-NAMEN im Suchfeld - mit
        Suchtext zeigt die Seite alles, was so heisst, nicht nur das
        Material des Plans. EINE Stelle fuer Run planner und
        Blueprints-Reiter. Eine Blaupause, die gerade in einem Job steckt,
        liegt in keinem Hangar und wird dort nicht gefunden."""
        _n = str(bp_name or "").strip()
        if not _n:
            return None
        a = menu.addAction(icons.icon("map"),
                           t("Where is the blueprint? (Stock locations)"))
        _pid = getattr(self, "_bd_open_plan_id", None)
        a.triggered.connect(lambda _c=False, _nm=_n, _p=_pid:
                            self._lager_zeigen(0, _nm, _p))
        return a

    def _skill_erlaubt(self, jobs, sched_chars):
        """{tid: {char_id}} fuer `schedule_build(per_item_chars=...)`
        (emm1068): je Job die Charaktere, die laut GELADENEN Skills die
        Pflicht-Skills seiner Blaupause haben. Nur Items, bei denen
        mindestens ein Charakter ausfaellt - alle anderen bleiben
        uneingeschraenkt. Ohne SDE-Daten (`bp_job_skills_map` leer) oder ohne
        geladene Skills: leer = bisheriges Verhalten."""
        try:
            req_map = industry.bp_job_skills_map() or {}
        except Exception as _e:
            self._log_exception("Runplaner: Pflicht-Skills", str(_e))
            req_map = {}
        self._bd_skill_req = req_map
        if not req_map:
            return {}
        p2b = getattr(getattr(self, "_bd_recipes", None), "product_to_bp",
                      None) or {}
        out = {}
        for j in (jobs or []):
            bp = j.get("bp_id") or ((p2b.get(j.get("tid")) or (None,))[0])
            req = req_map.get((bp, j.get("activity")))
            if not req:
                continue
            darf = {c["id"] for c in sched_chars
                    if not industry.skills_fehlen(req, c.get("all_skills"))}
            if len(darf) < len(sched_chars):
                out[j["tid"]] = darf
        return out

    def _plan_skill_bps(self):
        """[(blueprint_id, activity_id)] - jede Blaupause, die der OFFENE
        Plan faehrt: alles, was er baut/reagiert, dazu Invention und Kopieren
        der T1-Originale (aus dem Invention-Reiter)."""
        plan = (getattr(self, "_bd_plan_ref", None) or {}).get("plan") or {}
        p2b = getattr(getattr(self, "_bd_recipes", None), "product_to_bp",
                      None) or {}
        bps = set()
        for tid, runs in (plan.get("build_runs") or {}).items():
            try:
                if int(runs or 0) < 1 or int(tid) <= 0:
                    continue
            except (TypeError, ValueError):
                continue
            bp = p2b.get(tid)
            if bp and int(bp[0]) > 0:
                bps.add((int(bp[0]), int(bp[1])))
        for _e in (getattr(self, "_bd_invention_needs", None) or {}).values():
            try:
                t1 = int((_e or {}).get("t1") or 0)
                att = int((_e or {}).get("attempts") or 0)
            except (TypeError, ValueError):
                continue
            if t1 > 0 and att > 0:
                bps.add((t1, industry.INVENTION))
                bps.add((t1, industry.COPYING))
        return sorted(bps)

    def _plan_skills_fenster(self):
        """Tools -> "Skills" (emm1068, Nutzer 27.11.2026: "alle noetigen
        skills (mindestanforderungen) fuer diesen Bauplan aufgelistet und
        daneben alle charaktere, mit roter farbe wird markiert bei welchem
        charakter noch lvl 0 ist ... ausserdem soll man alle columns
        sortieren koennen"). Normale Tabelle, JEDE Spalte sortierbar:
        Skill | Needed | Used for | je Charakter die Stufe - rot = 0,
        amber = unter der Mindeststufe, gruen = reicht, "-" = Skills nie
        geladen. Kein Netz. -> QDialog (gezeigt)."""
        from PySide6.QtWidgets import (QDialog, QVBoxLayout, QLabel,
                                       QTableWidget, QTableWidgetItem,
                                       QHeaderView)
        from .mw_helpers import plan_skill_bedarf, skill_zelle
        try:
            req_map = industry.bp_job_skills_map() or {}
        except Exception as _e:
            self._log_exception("Skills-Fenster: Pflicht-Skills", str(_e))
            req_map = {}
        bedarf = plan_skill_bedarf(self._plan_skill_bps(), req_map)
        try:
            chars = [(int(c["character_id"]),
                      str(c.get("character_name") or c["character_id"]))
                     for c in (store.list_characters() or [])]
        except Exception as _ce:
            self._log_exception("Skills-Fenster: Charaktere", str(_ce))
            chars = []
        sk_alle = self.settings.get("bau_char_skills") or {}

        def _stufe(cid, sid):
            m = sk_alle.get(str(cid)) or sk_alle.get(cid)
            if not m:
                return None                 # nie geladen
            v = m.get(str(sid), m.get(sid))
            try:
                return int(v or 0)
            except (TypeError, ValueError):
                return 0
        try:
            namen = store.cached_names(list(bedarf)) or {}
        except Exception:
            namen = {}
        _akt_txt = {industry.MANUFACTURING: t("Manufacturing"),
                    industry.REACTION: t("Reaction"),
                    industry.INVENTION: t("Invention"),
                    industry.COPYING: t("Copying")}
        # de_scan4: aus - interne Schluessel aus skill_zelle, nie sichtbar
        farbe = {"null": theme.RED, "wenig": theme.AMBER, "ok": theme.GREEN}
        # de_scan4: an
        dlg = QDialog(self._tool_parent())
        dlg.setWindowTitle(t("Skills for this build plan"))
        dlg.resize(1180, 720)
        lay = QVBoxLayout(dlg)
        if not req_map:
            _it = t("No skill requirements in the recipe data yet \u2013 press "
                    "\u201eLoad recipes\u201c once, then open this window "
                    "again.")
        elif not bedarf:
            _it = t("This plan needs no skills beyond the basics.")
        else:
            _it = t("Minimum skills to START the jobs of this plan. Red = "
                    "level 0, yellow = below the minimum, green = enough, "
                    "\u201e\u2013\u201c = no skills loaded for this character. "
                    "Click a column header to sort.")
        info = QLabel(_it)
        info.setWordWrap(True)
        info.setObjectName("Muted")
        if not req_map:
            info.setObjectName("")
            info.setStyleSheet(f"color:{theme.AMBER};")
        lay.addWidget(info)
        reihen = sorted(bedarf.items(),
                        key=lambda kv: str(namen.get(kv[0]) or kv[0]).lower())
        # ZWEI KARTEN (emm1070): links Skill / Needed / Used for, rechts die
        # Charaktere mit eigenem Querbalken - beim Blaettern durch die
        # Charaktere bleiben die Skills stehen. Sortiert wird die gemeinsame
        # Liste (Klick auf einen Spaltenkopf, egal in welcher Karte).
        from .mw_basis import ZweiTabellen
        _zeilen = []
        for sid, e in reihen:
            _l = [{"t": str(namen.get(sid) or f"#{sid}"), "rolle": int(sid)},
                  {"t": str(e["level"]), "v": float(e["level"]), "mitte": True},
                  {"t": ", ".join(_akt_txt.get(a, str(a))
                                  for a in sorted(e["akt"]))}]
            _r = []
            for cid, _nm in chars:
                v = _stufe(cid, sid)
                urteil = skill_zelle(v, e["level"])
                _r.append({"t": "\u2013" if v is None else str(v),
                           "v": -1.0 if v is None else float(v),
                           "mitte": True, "fett": urteil == "null",
                           "farbe": farbe.get(urteil, theme.MUTED)})
            _zeilen.append((_l, _r))
        # DIE SLOT-SKILLS STEHEN MIT DRIN (emm1125) - ohne Mindeststufe
        # ("–"), mit dem Zweck "Job slots: ..."; gefaerbt wie die anderen
        # (0 rot, unter 4 gelb, sonst gruen).
        from .mw_helpers import SLOT_SKILLS, SLOT_SKILL_GUT
        _zweck1125 = {"mfg": t("Job slots: manufacturing"),
                      "sci": t("Job slots: science"),
                      "react": t("Job slots: reactions")}
        try:
            _nm1125 = store.cached_names([s for s, _n, _a in SLOT_SKILLS]) or {}
        except Exception:
            _nm1125 = {}
        for sid, _sname, _art in (SLOT_SKILLS if req_map else ()):
            if int(sid) in bedarf:
                continue                    # steht schon als Pflicht-Skill da
            _l = [{"t": str(_nm1125.get(sid) or _sname), "rolle": int(sid)},
                  {"t": "–", "v": 0.0, "mitte": True},
                  {"t": _zweck1125[_art]}]
            _r = []
            for cid, _nm in chars:
                v = _stufe(cid, sid)
                urteil = skill_zelle(v, SLOT_SKILL_GUT)
                _r.append({"t": "–" if v is None else str(v),
                           "v": -1.0 if v is None else float(v),
                           "mitte": True, "fett": urteil == "null",
                           "farbe": farbe.get(urteil, theme.MUTED)})
            _zeilen.append((_l, _r))
        zt = ZweiTabellen([t("Skill"), t("Needed"), t("Used for")],
                          [n for _c, n in chars], _zeilen,
                          sortierbar=True, parent=dlg)   # JEDE Spalte, per Klick
        lay.addWidget(zt.widget, 1)
        self._plan_skills_dlg = dlg
        self._plan_skills_zt = zt
        self._plan_skills_tbl_links = zt.links
        self._plan_skills_tbl = zt.rechts
        self._plan_skills_info = info
        dlg.show()
        return dlg

    SCHED_SEITE_MIN = 380          # wie alle Bauplan-Seitenleisten (aa76)
    SCHED_SEITE_MAX = 720

    def _sched_seite_breite(self):
        """Die Seitenleiste des Runplaners ("Build characters") so breit
        machen, wie ihr Inhalt braucht (emm1066, Nutzer 27.11.2026,
        Screenshot: "build characters karte ist nicht breit genug" - Namen
        links und die Knopfzeile rechts waren abgeschnitten, unten lag ein
        Querbalken). GEMESSEN statt geraten (sizeHint des Inhalts - unter
        Windows sind dieselben Widgets rund 1,85x breiter als offscreen):
        mindestens 380 wie die anderen Seitenleisten, hoechstens 720, damit
        der Runplaner selbst Platz behaelt. -> gesetzte Breite (0 = kein
        Fenster)."""
        w = getattr(self, "_bd_sched_side_w", None)
        innen = getattr(self, "_bd_sched_side_inner", None)
        if w is None or innen is None:
            return 0
        try:
            # MINDESTbreite, nicht sizeHint: die umbrechende Hinweiszeile
            # ("... have no role at all") meldet als Wunschbreite ihre ganze
            # Laenge in EINER Zeile - damit stand die Leiste immer am Deckel.
            brauch = max(innen.minimumSizeHint().width(),
                         innen.minimumWidth()) + 24              # Rand + Leiste
            soll = max(self.SCHED_SEITE_MIN, min(self.SCHED_SEITE_MAX, int(brauch)))
            if w.maximumWidth() != soll or w.minimumWidth() != soll:
                w.setFixedWidth(soll)
            return soll
        except RuntimeError:              # Fenster inzwischen geschlossen
            return 0

    def _markt_aktion(self, menu, tid):
        """Menue-Eintrag "Open market in game" (emm1064, Nutzer 27.11.2026:
        "im Bauplan Rechtsklick auf ein Produkt soll ebenfalls die options ->
        open market ingame mit sich bringen") - EINE Stelle fuer die
        Endprodukte-Karte, den Materialien-Reiter und den Runplaner (der
        Rezeptbaum hatte den Eintrag schon). Derselbe Weg wie ueberall:
        `open_ingame_market`."""
        a = menu.addAction(icons.icon("trend_up"), t("Open market in game"))
        a.triggered.connect(lambda _c=False, _t=int(tid):
                            self.open_ingame_market(_t))
        return a

    def _mat_tab_menue(self, pos):
        """Rechtsklick im Materialien-Reiter (emm459): "Copy" kommt vom
        Verteiler, dazu "Where is it?" fuer Zeilen mit type_id."""
        from .mw_basis import kontext_menue
        tbl = getattr(self, "_bd_mat_tab_tbl", None)
        if tbl is None:
            return
        it = tbl.itemAt(pos)
        if it is None:
            return
        tid = it.data(0, Qt.UserRole)
        if not tid:
            return
        m = kontext_menue(tbl)
        self._markt_aktion(m, int(tid))                  # emm1064
        self._wo_liegt_aktion(m, int(tid), it.text(0))
        # "-> Shopping list" (emm957, Discord Spaceballs 2: "would be cool
        # if I could just rightclick the item and add to shopping list - the
        # same way like in Portfolio"). Menge = was laut Zeile FEHLT, sonst 1.
        from ..sprache import t as _txt
        _menge957 = self._mat_tab_fehlmenge(it)
        _a957 = m.addAction(_txt("\u2192 Shopping list"))
        _a957.triggered.connect(
            lambda _c=False, _t=int(tid), _n=it.text(0), _q=_menge957:
                self._mat_tab_in_den_wagen(_t, _n, _q))
        self._fav_aktion(m, int(tid), it.text(0))        # emm962
        m.exec(tbl.viewport().mapToGlobal(pos))

    def _mat_tab_in_den_wagen(self, tid, name, menge):
        """Rechtsklick "-> Shopping list" im Materialien-Reiter: auf die
        Liste (`_shopping_dazu`). Die Liste steht im Industry-Reiter seit
        emm1253 ohnehin fest links (vorher blendete dieser Klick sie ein,
        emm958)."""
        self._shopping_dazu(tid, name, menge)

    @staticmethod
    def _mat_tab_fehlmenge(it):
        """Die Zahl aus der Spalte "Missing" einer Materialien-Zeile; steht
        dort keine (nichts fehlt), dann 1."""
        # (emm1211, 03.12.2026) DIE EXAKTE ZAHL HAENGT AN DER ZEILE. Die
        # Spalte zeigt seit der Kurzschreibweise "40.6k" - aus dem TEXT
        # gelesen wurden daraus 406 (Nutzer: Oxygen fehlt 40'593, auf der
        # Einkaufsliste standen 406). Der Text gilt nur noch als Rueckfall
        # und nur, wenn er eine AUSGESCHRIEBENE ganze Zahl ist.
        try:
            _d1211 = it.data(5, Qt.UserRole)
            if _d1211 is not None and int(_d1211) > 0:
                return int(_d1211)
        except (TypeError, ValueError):
            pass
        import re as _re
        _m = _re.fullmatch(r"\s*(\d[\d'\u2019\u00a0 ]*)\s*", it.text(5) or "")
        _z = _re.sub(r"\D", "", _m.group(1)) if _m else ""
        return max(1, int(_z)) if _z else 1

    def _industrie_kachel(self, titel, farbe, balken=None, klickbar=False):
        """Kachel der Industrie-Seiten: Titel, grosse Zahl, optionaler
        Balken, Unterzeile. EINE Stelle fuer "Industry jobs" (emm346) und
        "Stock locations" (emm461) - zwei Kopien desselben Stils waeren
        zwei Wahrheiten darueber, wie eine Kachel aussieht.
        -> (Rahmen, Zahl-Label, Unter-Label). `klickbar` (emm1299): die
        Kachel ist eine `KlickKachel` mit Hand-Zeiger und einem Klapp-Pfeil
        vor dem Titel (`_pfeil` am Rahmen)."""
        k = KlickKachel() if klickbar else QFrame()
        k.setObjectName("Card")
        k.setStyleSheet(f"QFrame#Card{{background:{theme.PANEL2}; "
                        f"border:1px solid {theme.BORDER}; border-radius:{theme.RAD};}}")
        kv = QVBoxLayout(k)
        kv.setContentsMargins(12, 8, 12, 8); kv.setSpacing(3)
        tl = QLabel(titel)
        tl.setStyleSheet(f"color:{farbe}; font-size:{theme.FS_SMALL}; "
                         f"font-weight:800; letter-spacing:1px; background:transparent;")
        k._pfeil = None
        if klickbar:
            k.setCursor(Qt.PointingHandCursor)
            k.setAttribute(Qt.WA_Hover, True)
            _tz = QHBoxLayout(); _tz.setSpacing(6)
            k._pfeil = QLabel()
            k._pfeil.setPixmap(icons.klapp_pixmap(False))
            k._pfeil.setStyleSheet("background:transparent;")
            _tz.addWidget(k._pfeil)
            _tz.addWidget(tl)
            _tz.addStretch()
            kv.addLayout(_tz)
        else:
            kv.addWidget(tl)
        zl = QLabel("\u2013")
        zl.setTextFormat(Qt.RichText)
        zl.setWordWrap(True)              # "n free slots" bricht um statt zu draengen
        zl.setStyleSheet(f"font-size:{theme.FS_KPI}; font-weight:800; "
                         f"background:transparent;")
        kv.addWidget(zl)
        if balken is not None:
            kv.addWidget(balken)
        # Unterzeile gekuerzt mit "..." (sie traegt Item- und Ortsnamen
        # beliebiger Laenge - sie darf die Seite nie verbreitern).
        ul = KurzLabel("")
        ul.setObjectName("Muted")
        ul.setStyleSheet(f"font-size:{theme.FS_SMALL}; background:transparent;")
        kv.addWidget(ul)
        return k, zl, ul

    def _jobs_seite_bauen(self):
        from PySide6.QtWidgets import QScrollArea
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(14, 10, 14, 10)
        v.setSpacing(8)
        kopf = QHBoxLayout(); kopf.setSpacing(10)
        titel = QLabel(t("INDUSTRY JOBS"))
        titel.setStyleSheet(f"font-size:13px; letter-spacing:2px; font-weight:800; "
                            f"color:{theme.GREEN};")
        kopf.addWidget(titel)
        # Legende in EIGENER Zeile (pruefe.py 02.10.2026, Windows: Titel +
        # Legende + Knopf in einer Zeile machten die Seite 1'306 px breit,
        # b66 rot - Texte sind dort ~1,6x breiter als offscreen hier).
        legende = QHBoxLayout(); legende.setSpacing(10)
        # Legende: dieselben Farben wie in den Karten.
        for _art, _txt_l in (("mfg", t("Manufacturing")), ("react", t("Reaction")),
                             ("sci", t("Science"))):
            _lg = QLabel(f'<span style="color:{self._jobs_farbe(_art)};">\u25a0</span> {_txt_l}')
            _lg.setStyleSheet(f"color:{theme.MUTED}; font-size:{theme.FS_SMALL};")
            legende.addWidget(_lg)
        _lgf = QLabel(f'<span style="color:{theme.GREEN};">\u25a0</span> '
                      + t("ready to deliver \u2713"))
        _lgf.setStyleSheet(f"color:{theme.MUTED}; font-size:{theme.FS_SMALL};")
        legende.addWidget(_lgf)
        legende.addStretch()
        kopf.addStretch()
        self._jobs_stand_lbl = QLabel("")
        self._jobs_stand_lbl.setObjectName("Muted")
        kopf.addWidget(self._jobs_stand_lbl)
        # SELBER ANORDNEN (emm775, Nutzer 30.10.2026: "Einfach einen
        # button einfügen ''Arrangement'' oder so und dannn können wie
        # die karten selber anordnen wie wir wollen"). Umschalter zum
        # ANLASSEN, genau wie in "Meine Baupläne" (emm-Reihe 15.09.):
        # solange er gedrueckt ist, laesst sich jede Karte ziehen, die
        # Knoepfe darauf bleiben bedienbar.
        self._jobs_order_btn = QPushButton(" " + t("Arrange yourself"))
        self._jobs_order_btn.setIcon(icons.icon("menu"))
        self._jobs_order_btn.setCheckable(True)
        self._jobs_order_btn.setChecked(
            bool(self.settings.get("jobs_karten_manuell")))
        self._jobs_order_btn.setToolTip(t(
            "Drag the cards where you want them with the left mouse button "
            "held down \u2013 into another column or to another place in "
            "the same one. Up to 5 columns, as deep as you like. Your "
            "arrangement is kept, also after restarting. The buttons on the "
            "cards keep working."))
        self._jobs_order_btn.toggled.connect(
            self._jobs_handsortierung_umschalten)
        kopf.addWidget(self._jobs_order_btn)
        self._jobs_refresh_btn = QPushButton(t("Refresh"))
        self._jobs_refresh_btn.setIcon(icons.icon("refresh"))
        self._jobs_refresh_btn.setStyleSheet(theme.amber_rahmen_knopf())
        self._jobs_refresh_btn.clicked.connect(lambda: self._jobs_laden())
        kopf.addWidget(self._jobs_refresh_btn)
        # (emm1364) "?" - Rundgang durch diese Seite.
        self._jobs_hilfe_btn = self._hilfe_knopf("jobs")
        kopf.addWidget(self._jobs_hilfe_btn)
        v.addLayout(kopf)
        v.addLayout(legende)
        hinweis = QLabel(t("All linked characters: busy and free job slots, and every "
                           "running job with what it builds and how long it still "
                           "takes. A finished job keeps its slot until you deliver it."))
        hinweis.setObjectName("Muted"); hinweis.setWordWrap(True)
        v.addWidget(hinweis)
        # OFFENE VERTRAEGE GANZ OBEN (emm765/emm768). Erst stand das als
        # eigene Karte IM Raster (emm764) - Nutzer 29.10.2026 mit
        # Screenshot: "nee das sieht zu verwirrend aus die contracts karte
        # mitten in den Jobs karetn". Er hat recht: das Raster zeigt EINE
        # KARTE JE CHARAKTER (Slots, laufende Jobs), die Vertrags-Karte sah
        # genauso aus, war aber etwas voellig anderes und landete zwischen
        # den Charakteren. Auf seine Wahl ("Breite Zeile unter den
        # Kacheln") kam sie zwischen Kennzahlen und Karten; mit emm768
        # steht sie ganz oben, noch vor den Kennzahl-Kacheln ("bitte
        # dann Open Contracts KArte ganz oben anfügen"). Volle Breite,
        # zuklappbar, Raster bleibt rein fuer Charaktere.
        self._jobs_vertrag_box = QFrame()
        self._jobs_vertrag_box.setObjectName("Card")
        self._jobs_vertrag_lay = QVBoxLayout(self._jobs_vertrag_box)
        self._jobs_vertrag_lay.setContentsMargins(12, 8, 12, 8)
        self._jobs_vertrag_lay.setSpacing(4)
        self._jobs_vertrag_box.hide()
        v.addWidget(self._jobs_vertrag_box)
        # GESAMT-LEISTE (emm334): fertige Jobs, freie Slots, naechster Job -
        # ueber alle EINGESCHALTETEN Charaktere, auf einen Blick. emm346
        # (Nutzer: "den Text mehr in eine Grafik umwandeln, damit man schoen
        # sieht, wie viele Slots frei sind"): KACHELN - fertig, je Slot-Art
        # die freie Zahl gross mit Balken ueber alle Slots, naechster Job.
        self._jobs_summe_box = QWidget()
        _sb = QHBoxLayout(self._jobs_summe_box)
        _sb.setContentsMargins(0, 0, 0, 0); _sb.setSpacing(10)
        self._jobs_kacheln = {}
        for _schl, _titel, _farbe in (("ready", t("READY"), theme.GREEN),
                                      ("mfg", t("MANUFACTURING"), self._jobs_farbe("mfg")),
                                      ("react", t("REACTIONS"), self._jobs_farbe("react")),
                                      ("sci", t("SCIENCE"), self._jobs_farbe("sci")),
                                      ("next", t("NEXT DONE"), theme.CYAN)):
            _bal = KapazitaetsBalken(_farbe) if _schl in ("mfg", "react", "sci") else None
            # KACHELN ZUM AUFKLAPPEN (emm1299, Nutzer 06.12.2026: "ich
            # haette gerne dass die Hauptkarten Ready, Manufacturing /
            # Reactons / Science ebenfalls zu grossen Dropdowns werde ...
            # Es geht halt darum dass ich ungefaer weiss wann ich ...
            # fertig bin mit allen Manufacturing slots, oder allen Reactons
            # Jobs"). Ein Klick klappt die Jobliste dieser Kachel unter der
            # Kachel-Reihe auf (`_jobs_kachel_klick`); WANN ALLES FERTIG IST
            # steht auf der Kachel selbst (`done`) - ohne Klick. "NEXT
            # DONE" bleibt eine reine Anzeige.
            _klick1299 = _schl in ("ready", "mfg", "react", "sci")
            _k, _zl, _ul = self._industrie_kachel(_titel, _farbe, balken=_bal,
                                                  klickbar=_klick1299)
            _fl1299 = None
            if _schl in ("mfg", "react", "sci"):
                _fl1299 = QLabel("")
                _fl1299.setWordWrap(True)      # bricht um, verbreitert nie
                _fl1299.setStyleSheet(
                    f"color:{theme.TEXT}; font-size:{theme.FS_SMALL}; "
                    f"font-weight:700; background:transparent;")
                _k.layout().addWidget(_fl1299)
            if _klick1299:
                _k.setToolTip(t("Click to show or hide the list of these jobs"))
                _k.geklickt.connect(
                    lambda _s=_schl: self._jobs_kachel_klick(_s))
            _sb.addWidget(_k, 1)
            self._jobs_kacheln[_schl] = {"rahmen": _k, "zahl": _zl, "balken": _bal,
                                         "unter": _ul, "done": _fl1299,
                                         "pfeil": getattr(_k, "_pfeil", None),
                                         "titel": _titel, "farbe": _farbe}
        v.addWidget(self._jobs_summe_box)
        self._jobs_summe_lbl = QLabel("")
        self._jobs_summe_lbl.setTextFormat(Qt.RichText)
        self._jobs_summe_lbl.setWordWrap(True)
        self._jobs_summe_lbl.setStyleSheet(f"font-size:{theme.FS_SMALL};")
        v.addWidget(self._jobs_summe_lbl)
        # DIE JOBLISTE DER OFFENEN KACHEL (emm1299): volle Breite, direkt
        # unter den Kacheln, hoechstens `_JOBS_LISTE_SICHTBAR` Zeilen hoch -
        # darueber rollt sie. Dieselben Zeilen wie auf den Charakter-Karten
        # (`JobZeile`), dazu der Charakter. Welche Kachel offen ist, wird
        # gemerkt (`jobs_kachel_offen`, leer = keine).
        self._jobs_liste_box = QFrame()
        self._jobs_liste_box.setObjectName("Card")
        _lv1299 = QVBoxLayout(self._jobs_liste_box)
        _lv1299.setContentsMargins(12, 8, 12, 10); _lv1299.setSpacing(6)
        self._jobs_liste_kopf = QLabel("")
        self._jobs_liste_kopf.setTextFormat(Qt.RichText)
        self._jobs_liste_kopf.setWordWrap(True)
        _lv1299.addWidget(self._jobs_liste_kopf)
        self._jobs_liste_roll = QScrollArea()
        self._jobs_liste_roll.setWidgetResizable(True)
        self._jobs_liste_roll.setFrameShape(QScrollArea.NoFrame)
        self._jobs_liste_roll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._jobs_liste_roll.setStyleSheet(
            "QScrollArea{background:transparent; border:none;}")
        self._jobs_liste_roll.viewport().setAutoFillBackground(False)
        _li1299 = QWidget()
        _li1299.setObjectName("JobsListeInnen")
        _li1299.setStyleSheet("QWidget#JobsListeInnen{background:transparent;}")
        self._jobs_liste_lay = QVBoxLayout(_li1299)
        self._jobs_liste_lay.setContentsMargins(0, 0, 0, 0)
        self._jobs_liste_lay.setSpacing(4)
        self._jobs_liste_roll.setWidget(_li1299)
        _lv1299.addWidget(self._jobs_liste_roll)
        self._jobs_liste_box.hide()
        v.addWidget(self._jobs_liste_box)
        self._jobs_kachel_offen = (
            str(self.settings.get("jobs_kachel_offen") or "") or None)
        self._jobs_listen = {}           # {art: jobs_liste(...)}
        self._jobs_liste_zeilen = []     # [(Gruppe, JobZeile)] - b-Suite
        self._jobs_liste_uhr_teile = []  # wie _jobs_uhr_teile, fuer die Liste
        body = QHBoxLayout(); body.setSpacing(12)
        self._jobs_raster = KartenRaster(breite=380)
        _sc = QScrollArea(); _sc.setWidgetResizable(True)
        _sc.setFrameShape(QScrollArea.NoFrame)
        _sc.setWidget(self._jobs_raster)
        body.addWidget(_sc, 1)
        # CHARAKTERE AN/AUS (emm334, Nutzer: "verlinkte Charaktere, die man
        # nicht sehen moechte, ausblenden ... rechts eine Charakter-Uebersicht
        # mit On/Off, standardmaessig alle On"). Gemerkt in
        # settings["jobs_chars_aus"] (die AUSgeschalteten) - neue Charaktere
        # sind damit von selbst an.
        panel = QFrame(); panel.setObjectName("Card")
        panel.setFixedWidth(230)
        self._jobs_panel = panel                      # emm1364: Hilfe-Tour
        pv = QVBoxLayout(panel)
        pv.setContentsMargins(10, 10, 10, 10); pv.setSpacing(6)
        _pt = QLabel(t("CHARACTERS"))
        _pt.setStyleSheet(f"font-size:13px; letter-spacing:2px; font-weight:800; "
                          f"color:{theme.AMBER};")
        pv.addWidget(_pt)
        self._jobs_schalter_box = QVBoxLayout(); self._jobs_schalter_box.setSpacing(4)
        pv.addLayout(self._jobs_schalter_box)
        self._jobs_alle_btn = QPushButton(t("All on"))
        self._jobs_alle_btn.clicked.connect(lambda: self._jobs_alle_an())
        pv.addWidget(self._jobs_alle_btn)
        pv.addStretch()
        body.addWidget(panel)
        v.addLayout(body, 1)
        self._jobs_daten = None          # {"chars": {...}} nach dem ersten Laden
        self._jobs_stand_ts = 0.0
        self._jobs_laeuft = False
        self._jobs_karten = {}           # {cid: Karte} - b-Suite
        self._jobs_schalter = {}         # {cid: Knopf} - b-Suite
        self._jobs_uhr_teile = []        # [(Gruppe, Restzeit-Label, JobZeile)]
        # DIE RESTZEIT LAEUFT MIT, OHNE NEUEN ABRUF: einmal je Minute werden
        # Restzeit und Balken aus dem gemerkten Ende neu gerechnet.
        self._jobs_uhr = QTimer(page)
        self._jobs_uhr.setInterval(60_000)
        self._jobs_uhr.timeout.connect(lambda: self._jobs_rest_auffrischen())
        self._jobs_uhr.start()
        return page

    def _jobs_seite_gezeigt(self):
        """Aus _bau_nav(4): beim ersten Zeigen und wenn der Stand aelter als
        5 min ist, im Hintergrund neu laden (ESI cacht Jobs ohnehin ~5 min)."""
        import time as _t
        if self._jobs_daten is None or _t.time() - self._jobs_stand_ts > 300:
            self._jobs_laden()

    def _jobs_laden(self):
        if getattr(self, "_jobs_laeuft", False):
            return
        client_id = self.settings.get("client_id")
        chars = store.list_characters()
        if not client_id or not chars:
            self._jobs_stand_lbl.setText(t("No characters linked."))
            return
        slots_alt = dict(self.settings.get("bau_char_slots") or {})

        def job():
            from .mw_helpers import jobs_uebersicht, corp_jobs_verteilen
            import time as _t
            out, tids = {}, set()
            jetzt = _t.time()
            roh, mx_je = {}, {}
            for ch in chars:
                cid = int(ch["character_id"])
                e = {"name": ch.get("character_name") or ch.get("name") or str(cid),
                     "fehler": None, "ueb": None}
                mx = None
                try:
                    mx = industry.job_slots(esi.fetch_skills(client_id, cid))
                except Exception:
                    mx = slots_alt.get(str(cid))   # zuletzt geladene Slots
                try:
                    jobs = esi.fetch_active_jobs(client_id, cid)
                except Exception as ex:
                    e["fehler"] = str(ex)[:120]
                    jobs = []
                roh[cid], mx_je[cid] = jobs, mx
                out[cid] = e
            # CORP-JOBS (emm389, Discord HerrLades: "it only shows private
            # jobs?"): mit dem Corp-Schalter und Factory_Manager kommen die
            # Corp-Jobs dazu - sie laufen auf den SLOTS des startenden
            # Charakters (installer_id), zaehlen also in DESSEN Karte mit;
            # dazu je Corp eine eigene Karte mit ALLEN Corp-Jobs.
            if self.settings.get("use_corp"):
                _co = {"ohne_rolle": [], "relink": [], "failed": [],
                       "keine_division": False, "aktiv": True, "bp_ok": True}
                try:
                    _, _, plan_jobs = self._corp_rollen(client_id, chars, _co)
                except Exception:
                    plan_jobs = {}
                _bekannt = {j.get("job_id") for js in roh.values() for j in js}
                for corp_id, via_cid in sorted((plan_jobs or {}).items()):
                    ec = {"name": "", "fehler": None, "ueb": None, "ist_corp": True}
                    try:
                        cjobs = esi.fetch_corporation_jobs(client_id, via_cid, corp_id)
                    except Exception as ex:
                        ec["fehler"] = str(ex)[:120]
                        cjobs = []
                    try:
                        ec["name"] = t("Corp: {name}").format(
                            name=esi.fetch_corporation_name(corp_id))
                    except Exception:
                        ec["name"] = t("Corp: {name}").format(name=f"#{corp_id}")
                    je_cid, _rest = corp_jobs_verteilen(cjobs, list(roh), _bekannt)
                    for _c, _js in je_cid.items():
                        roh[_c] = list(roh[_c]) + _js
                    # NUR die uebrigen Jobs (fremde Installer) auf die
                    # Corp-Karte (emm396, Nutzer: "es sind die selben Jobs
                    # Lezaar und corp" - vorher standen ALLE Corp-Jobs dort,
                    # der Job eines verknuepften Installers damit doppelt).
                    # Ohne uebrige Jobs und ohne Fehler faellt die Karte weg
                    # (eine leere "no running jobs"-Corp-Karte wuerde luegen,
                    # die Jobs laufen ja - auf den Charakter-Karten).
                    ec["ueb"] = jobs_uebersicht(_rest, None, jetzt)
                    if _rest or ec["fehler"]:
                        out[-int(corp_id)] = ec
            for cid in roh:
                out[cid]["ueb"] = jobs_uebersicht(roh[cid], mx_je[cid], jetzt)
            for e in out.values():
                tids.update(z["tid"] for z in (e["ueb"] or {}).get("zeilen", ())
                            if z["tid"])
            try:
                namen = esi.resolve_names(list(tids)) if tids else {}
            except Exception:
                namen = store.cached_names(list(tids)) if tids else {}
            # OFFENE VERTRAEGE JE CHARAKTER (emm764, Nutzer 29.10.2026:
            # "können wir bitte in Industry Jobs exta karte haben für
            # Contracts und welcher charakter wie viele offen hat? für
            # noch mehr übersicht"). Derselbe Abruf und dieselbe Rechnung
            # wie in Stock locations (emm760/763, Regel 9) - hier nur
            # anders gezeigt: nicht als Bestand, sondern als Uebersicht
            # "wer hat was offen". Die POSITIONEN werden hier NICHT
            # geholt: das waere ein Abruf je Vertrag, und fuer "wie viele
            # offen" braucht es sie nicht (die Stueckzahl steht auf der
            # Stock-locations-Seite).
            from .. import vertraege as _vt764
            _v_listen764, _v_fehler764, _v_scope764 = [], [], []
            for ch in chars:
                _cid764 = int(ch["character_id"])
                _nm764 = ch.get("character_name") or str(_cid764)
                try:
                    _sc764 = esi.granted_scopes(client_id, _cid764) or set()
                except Exception:
                    _sc764 = set()
                if config.CONTRACTS_SCOPE not in _sc764:
                    _v_scope764.append(_nm764)
                    continue
                try:
                    _v_listen764.append(esi.fetch_character_contracts(
                        client_id, _cid764) or [])
                except Exception as _ve764:
                    _v_fehler764.append(_nm764)
                    self._log_exception(
                        f"Industry jobs: contracts {_nm764}", str(_ve764))
            _offen764 = _vt764.offene_vertraege(_v_listen764)
            # NUR WAS DU ANNEHMEN MUSST (emm771, Nutzer 30.10.2026:
            # "zeige in den Contract Liste bitte nur ausstehende
            # Contracts an und nur solche die ich annehmen muss").
            # `offene_vertraege` bleibt die Grundlage - die BESTANDS-
            # Frage in Stock locations braucht weiter beide Seiten und
            # beide Status; hier wird nur enger gezeigt.
            _je764 = _vt764.anzunehmen(
                _offen764, [int(c["character_id"]) for c in chars])
            return {"chars": out, "namen": namen, "ts": jetzt,
                    "vertraege": _je764,
                    # Die Zahl im Kopf zaehlt dasselbe wie die Zeilen -
                    # eine Gesamtzahl ueber ALLE offenen Vertraege waere
                    # groesser als die Summe darunter und sofort ein
                    # Widerspruch.
                    "vertraege_n": sum(int(v.get("rein") or 0)
                                       for v in _je764.values()),
                    "vertraege_fehler": _v_fehler764,
                    "vertraege_scope": _v_scope764}

        def done(res):
            self._jobs_laeuft = False
            self._jobs_daten = res
            self._jobs_stand_ts = res.get("ts") or 0.0
            self._jobs_zeichnen()

        def fail(_err):
            self._jobs_laeuft = False
            self._jobs_stand_lbl.setText(t("Loading jobs failed."))

        self._jobs_laeuft = True
        self._jobs_stand_lbl.setText(t("Loading jobs …"))
        self._run(Worker(job), done, fail, overlay=False)

    def _jobs_ende_text(self, ende):
        if not ende:
            return "—"
        from datetime import datetime as _dt
        return _dt.fromtimestamp(ende).strftime("%d.%m. %H:%M")

    def _jobs_rest_text(self, g):
        from .mw_helpers import jobs_dauer_kurz
        if g.get("ready"):
            return t("ready to deliver \u2713")
        if g.get("paused"):
            return t("paused")
        if g.get("rest") is None:
            return "\u2014"
        return jobs_dauer_kurz(g["rest"])

    # Kuerzel je Aktivitaet in der Job-Zeile (emm334); der volle Name steht
    # im Tooltip.
    _JOB_KUERZEL = {1: "Mfg.", 3: "TE", 4: "ME", 5: "Copy", 7: "RE", 8: "Inv",
                    9: "React.", 11: "React."}

    def _jobs_slot_gruppe(self, label, art, belegt, fertig, maximum):
        box = QVBoxLayout(); box.setSpacing(2)
        zahl = f"{belegt}/{maximum}" if maximum is not None else str(belegt)
        _frei = (maximum is not None and belegt < maximum)
        lb = QLabel(f'{label} <span style="font-family:{theme.MONO}; color:'
                    f'{theme.GREEN if _frei else theme.MUTED};">{zahl}</span>')
        lb.setTextFormat(Qt.RichText)
        lb.setStyleSheet(f"color:{theme.MUTED}; font-size:13px;")
        box.addWidget(lb)
        # GROESSER (emm338, Nutzer: "dafuer etwas groesser und sichtbarer"):
        # Kaestchen bis 10 px bei 2 px Abstand, Zahl in normaler Groesse.
        sk = SlotKaestchen(belegt - fertig, fertig, maximum, self._jobs_farbe(art),
                           breite=104, abstand=2)
        box.addWidget(sk)
        return box, sk

    def _jobs_karte(self, cid, e, namen, jetzt):
        from .mw_helpers import jobs_einzeln, job_anzeigename
        card = QFrame(); card.setObjectName("Card")
        card.setMinimumWidth(360)
        v = QVBoxLayout(card)
        v.setContentsMargins(12, 10, 12, 10); v.setSpacing(5)
        u = e["ueb"]
        gr = jobs_einzeln(u["zeilen"], jetzt)
        card._gruppen = gr
        kopf = QHBoxLayout(); kopf.setSpacing(8)
        name = QLabel(str(e["name"]))
        name.setStyleSheet(f"color:{theme.AMBER}; font-weight:800; font-size:{theme.FS_H2};")
        kopf.addWidget(name)
        kopf.addStretch()
        _n_fertig = sum(g["n"] for g in gr["ready"])
        # CORP-ABZEICHEN IM KOPF (emm398, Nutzer: "wenn zugeklappt sieht man
        # nicht dass ein Corpjob laeuft"): laufende + fertige Corp-Jobs
        # dieser Karte, sichtbar auch bei zugeklappter Job-Liste. Nicht auf
        # der Corp-Karte selbst (dort ist alles Corp, der Kopf ist amber).
        card._corp_badge = None
        _n_corp = (sum(g["n"] for g in gr["laufend"] if g.get("corp"))
                   + sum(g["n"] for g in gr["ready"] if g.get("corp")))
        if _n_corp and not e.get("ist_corp"):
            _cb = QLabel(t("Corp") if _n_corp == 1 else f"{t('Corp')} {_n_corp}")
            _cb.setToolTip(t("{n} corp job(s) \u2013 they run on this "
                             "character's job slots.").format(n=_n_corp))
            _cb.setStyleSheet(f"color:{theme.AMBER}; border:1px solid {theme.AMBER}; "
                              f"border-radius:{theme.RAD_KLEIN}; padding:1px 7px; "
                              f"font-size:{theme.FS_SMALL}; font-weight:800; "
                              f"background:transparent;")
            kopf.addWidget(_cb)
            card._corp_badge = _cb
        if _n_fertig:
            # ABHOLBEREIT MUSS INS AUGE SPRINGEN (emm809, Nutzer 01.11.2026:
            # "in Industry Tab, sieht man meiner meinung nach zu wenig gut
            # was abhole bereit ist"): die ganze Karte bekommt einen
            # gruenen Rahmen - das Haekchen-Abzeichen allein ging zwischen
            # vielen Karten unter. Gleiche Flaeche/Radius wie QFrame#Card
            # im Theme, nur der Rahmen wird gruen und dicker.
            card.setStyleSheet(
                f"QFrame#Card{{background:{theme.PANEL}; "
                f"border:2px solid {theme.GREEN}; border-radius:{theme.RAD_GROSS};}}")
            _badge = QLabel(f"\u2713 {_n_fertig}")
            _badge.setToolTip(t("\u2713 {n} ready to deliver").format(n=_n_fertig))
            _badge.setStyleSheet(f"background:{theme.GREEN}; color:{theme.BG}; "
                                 f"font-weight:800; border-radius:{theme.RAD_KLEIN}; padding:1px 7px;")
            kopf.addWidget(_badge)
        v.addLayout(kopf)
        _fertig_je = {"mfg": 0, "react": 0, "sci": 0}
        for z in u["zeilen"]:
            if z["ready"]:
                _fertig_je[z["art"]] += 1
        card._slots = {}
        if e.get("ist_corp"):
            # CORP-KARTE (emm389): die Corp hat keine eigenen Slots - ihre
            # Jobs belegen die Slots des startenden Charakters und zaehlen
            # DORT. Deshalb hier keine Slot-Zeile, nur der Hinweis.
            _ch = QLabel(t("Corp jobs run on the installer's job slots – "
                           "they count on that character's card."))
            _ch.setObjectName("Muted"); _ch.setWordWrap(True)
            v.addWidget(_ch)
            name.setStyleSheet(f"color:{theme.AMBER}; font-weight:800; "
                               f"font-size:{theme.FS_H2};")
        else:
            slots = QHBoxLayout(); slots.setSpacing(12)
            for art, lab in (("mfg", t("Mfg.")), ("react", t("React.")), ("sci", t("Science"))):
                _mx = (u["max"] or {}).get(art) if u["max"] else None
                box, sk = self._jobs_slot_gruppe(lab, art, u["belegt"][art],
                                                 _fertig_je[art], _mx)
                card._slots[art] = sk
                slots.addLayout(box)
            slots.addStretch()
            v.addLayout(slots)
        if e["fehler"]:
            fz = QLabel(t("ESI error: {e}").format(e=e["fehler"]))
            fz.setWordWrap(True)
            fz.setStyleSheet(f"color:{theme.RED};")
            v.addWidget(fz)
        # DER FERTIG-BLOCK IST IMMER DA, AUCH LEER (emm767). Nutzer
        # 29.10.2026 mit Screenshot: "ich hätte gerne das die
        # standardgrösse von den karten geilch gross ist wenn sie leer
        # ist als wie wenn Items ready to deliver sind" - Peanut Motor
        # stand mit "1 ready to deliver" plus Item-Zeile zwei Zeilen
        # hoeher als seine Nachbarn, das Gitter sah ungleich aus. Statt
        # die Zeilen wegzulassen, bekommen sie LEEREN TEXT: gleiche
        # Schrift, gleiche Abstaende, also exakt dieselbe Hoehe - ein
        # mit Pixeln gesetztes Mindestmass waere bei anderer
        # Schriftgroesse wieder falsch. Hat ein Charakter MEHRERE
        # fertige Posten, waechst die Karte weiterhin; das ist echter
        # Inhalt und kein Ungleichgewicht (und die Reihen-Ausrichtung
        # des Rasters faengt es ab, emm398).
        if True:
            rk = QLabel(t("\u2713 {n} ready to deliver").format(n=_n_fertig)
                        if gr["ready"] else "")
            rk.setStyleSheet(f"color:{theme.GREEN}; font-weight:700; padding-top:4px;")
            v.addWidget(rk)
            # Fertig-Zeile mit Corp-Marke (emm397, Nutzer "ja"): ein fertiger
            # Corp-Job traegt sein amber "Corp" auch hier - Rich-Text, weil
            # die Zeile EIN Label ist (Namen escaped, Marke als Span).
            from html import escape as _esc
            _rt = []
            for g in gr["ready"] or ():
                _s = f"{g['n']}\u00d7 " + _esc(
                    str(namen.get(g["tid"]) or "#" + str(g["tid"])))
                if g.get("corp"):
                    _s += (f" <span style=\"color:{theme.AMBER}; "
                           f"font-weight:700;\">" + _esc(t("Corp")) + "</span>")
                _rt.append(_s)
            rl = QLabel(" \u00b7 ".join(_rt))
            rl.setTextFormat(Qt.RichText)
            rl.setWordWrap(True)
            rl.setStyleSheet(f"color:{theme.GREEN}; font-size:{theme.FS_SMALL}; "
                             f"padding-left:14px;")
            v.addWidget(rl)
            card._ready_lbl = rl
        # JOBS ZUM AUSKLAPPEN (emm338, Nutzer: "die Fortschrittsbalken als
        # Dropdown zum Ausklappen, damit man standardmaessig nur die Compact-
        # Ansicht von jedem Char hat"). Zustand je Charakter gemerkt
        # (`jobs_karten_offen`, die AUFgeklappten) - Standard zu.
        card._jobs_body = None
        card._jobs_pfeil = None
        if gr["laufend"]:
            _offen = str(cid) in {str(x) for x in
                                  (self.settings.get("jobs_karten_offen") or [])}
            pf = QPushButton()
            pf.setCheckable(True)
            pf.setChecked(_offen)
            # KLICKBAR ERKENNEN (emm347, Nutzer: "beim Mouseover soll man
            # erkennen, dass es etwas zum Anklicken ist"): Hand-Cursor, beim
            # Darueberfahren cyan Rand + hellere Flaeche, Tooltip.
            pf.setCursor(Qt.PointingHandCursor)
            pf.setToolTip(t("Click to show or hide the running jobs"))
            pf.setStyleSheet(
                f"QPushButton{{text-align:left; background:{theme.PANEL2}; "
                f"color:{theme.TEXT}; border:1px solid {theme.BORDER}; "
                f"border-radius:{theme.RAD_KLEIN}; padding:3px 8px; font-weight:700;}}"
                f"QPushButton:hover{{background:{theme.CYAN_FILL}; "
                f"border:1px solid {theme.CYAN}; color:{theme.CYAN};}}"
                f"QPushButton:checked{{border:1px solid {theme.CYAN};}}"
                f"QPushButton:checked:hover{{background:{theme.CYAN_FILL_HOVER};}}")
            _n_lauf = len(gr["laufend"])

            def _pfeil_text(on, _n=_n_lauf, _b=pf):
                icons.klapp_setzen(
                    _b, on, t("{n} running job(s)").format(n=_n))
            _pfeil_text(_offen)
            v.addWidget(pf)
            body = QWidget()
            bv = QVBoxLayout(body)
            bv.setContentsMargins(0, 2, 0, 0); bv.setSpacing(4)
            for g in gr["laufend"]:
                farbe = self._jobs_farbe(g["art"])
                nm = job_anzeigename(namen.get(g["tid"]) or f"#{g['tid']}", g["activity_id"])
                zeile = JobZeile(t(self._JOB_KUERZEL.get(int(g["activity_id"] or 0), "?")),
                                 t("{name} ({n} runs)").format(name=nm, n=g["runs"]),
                                 self._jobs_rest_text(g), farbe,
                                 corp=bool(g.get("corp")))   # emm396: amber Corp-Abzeichen
                zeile.setMinimumHeight(26)
                _tip = [str(namen.get(g["tid"]) or g["tid"]),
                        self._jobs_art_name(g["activity_id"]),
                        t("{n} job(s) \u00b7 {r} runs").format(n=g["n"], r=g["runs"])]
                _tip += [self._jobs_ende_text(_e) for _e in g["enden"]]
                zeile.setToolTip("\n".join(_tip))
                zeile.name.setToolTip("\n".join(_tip))
                if g["paused"]:
                    zeile.rest.setStyleSheet(f"font-family:{theme.MONO}; color:{theme.AMBER}; "
                                             f"background:transparent;")
                zeile.setValue(int(round((g.get("fortschritt") or 0.0) * 1000)))
                bv.addWidget(zeile)
                self._jobs_uhr_teile.append((g, zeile.rest, zeile))
            v.addWidget(body)
            body.setVisible(_offen)          # erst im Layout, dann schalten (b8)
            pf.toggled.connect(lambda on, _c=cid, _bd=body, _f=_pfeil_text:
                               self._jobs_karte_klappen(_c, on, _bd, _f))
            card._jobs_body = body
            card._jobs_pfeil = pf
        if not gr["ready"] and not gr["laufend"] and not e["fehler"]:
            lz = QLabel(t("no running jobs"))
            lz.setStyleSheet(f"color:{theme.MUTED};")
            v.addWidget(lz)
        v.addStretch()
        return card

    def _jobs_karte_klappen(self, cid, on, body, pfeil_text):
        body.setVisible(bool(on))
        pfeil_text(bool(on))
        offen = {str(x) for x in (self.settings.get("jobs_karten_offen") or [])}
        if on:
            offen.add(str(cid))
        else:
            offen.discard(str(cid))
        self.settings["jobs_karten_offen"] = sorted(offen)
        config.save_settings_async(self.settings)

    def _jobs_vertrag_klappen(self, on, rumpf, pfeil_text):
        """Vertrags-Zeile auf/zu - und der Zustand ueberlebt den Neustart
        (emm766). Dasselbe Muster wie `_jobs_karte_klappen`, nur merkt
        dieser Schluessel das ZUGEKLAPPT-Sein: die Zeile ist standard
        OFFEN (Nutzer: "ist standard aufgeklappt"), und ein fehlender
        Schluessel muss deshalb "offen" bedeuten."""
        rumpf.setVisible(bool(on))
        pfeil_text(bool(on))
        self.settings["jobs_vertraege_zu"] = not bool(on)
        config.save_settings_async(self.settings)

    def _jobs_aus(self):
        return {str(x) for x in (self.settings.get("jobs_chars_aus") or [])}

    def _jobs_schalter_stil(self, btn, an):
        btn.setText(t("On") if an else t("Off"))
        btn.setStyleSheet(
            f"QPushButton{{background:{theme.GREEN}; color:{theme.BG}; font-weight:800; "
            f"border:1px solid {theme.GREEN}; border-radius:{theme.RAD_KLEIN}; padding:2px 6px;}}"
            if an else
            f"QPushButton{{background:transparent; color:{theme.MUTED}; "
            f"border:1px solid {theme.BORDER}; border-radius:{theme.RAD_KLEIN}; padding:2px 6px;}}")

    def _jobs_schalter_bauen(self, chars):
        """Eine Zeile je verlinktem Charakter: Name + An/Aus-Knopf."""
        box = self._jobs_schalter_box
        while box.count():
            it = box.takeAt(0)
            _w = it.widget()
            if _w is not None:
                _w.deleteLater()
            elif it.layout() is not None:
                while it.layout().count():
                    _x = it.layout().takeAt(0).widget()
                    if _x is not None:
                        _x.deleteLater()
        self._jobs_schalter = {}
        aus = self._jobs_aus()
        for cid, e in sorted((chars or {}).items(),
                             key=lambda kv: str(kv[1].get("name") or "").lower()):
            row = QHBoxLayout(); row.setSpacing(6)
            nl = KurzLabel(str(e.get("name") or cid))
            row.addWidget(nl, 1)
            # KEIN ACCOUNT-FELD MEHR (emm775 loest emm772/773/774 ab):
            # die Karten werden jetzt mit der Maus angeordnet, und zwei
            # Mechanismen fuer dieselbe Sache waeren einer zu viel
            # (Nutzer-Entscheid "Ersetzen"). Das Panel bleibt damit
            # schmal genug fuer Name und An/Aus.
            btn = QPushButton()
            btn.setCheckable(True)
            btn.setFixedWidth(52)
            _an = str(cid) not in aus
            btn.setChecked(_an)
            self._jobs_schalter_stil(btn, _an)
            btn.toggled.connect(lambda an, _c=cid: self._jobs_char_schalten(_c, an))
            row.addWidget(btn)
            box.addLayout(row)
            self._jobs_schalter[int(cid)] = btn
        self._jobs_schalter_cids = set(int(c) for c in (chars or {}))

    def _jobs_handsortierung_umschalten(self, an):
        """Anordnen-Modus an/aus (emm775). Der Modus ist zum ANLASSEN
        gedacht; ausschalten beendet nur das Ziehen, die Anordnung
        bleibt - dieselbe Zusage wie in "Meine Baupläne"."""
        self.settings["jobs_karten_manuell"] = bool(an)
        config.save_settings_async(self.settings)
        _s = getattr(self, "_jobs_sortierer", None)
        if _s is not None:
            _s.aktiv = bool(an)
            if not an:
                _s.alles_zuruecksetzen()
        _b = getattr(self, "_jobs_order_btn", None)
        if _b is not None:
            _b.setStyleSheet(theme.amber_rahmen_knopf() if an else "")

    def _jobs_anordnung_merken(self, spalten):
        """Nach dem Ablegen: die neue Spalten-Anordnung sichern
        (emm775). `spalten` ist [[cid, ...], ...] - genau die Form, die
        `jobs_hand_spalten` wieder einliest."""
        _sp = []
        for _g in (spalten or []):
            _l = [int(c) for c in (_g or []) if c is not None]
            if _l:
                _sp.append(_l)
        self.settings["jobs_karten_anordnung"] = _sp
        config.save_settings_async(self.settings)

    def _jobs_char_schalten(self, cid, an):
        aus = self._jobs_aus()
        if an:
            aus.discard(str(cid))
        else:
            aus.add(str(cid))
        self.settings["jobs_chars_aus"] = sorted(aus)
        config.save_settings_async(self.settings)
        _b = (getattr(self, "_jobs_schalter", None) or {}).get(int(cid))
        if _b is not None:
            self._jobs_schalter_stil(_b, an)
        self._jobs_karten_zeichnen()

    def _jobs_alle_an(self):
        self.settings["jobs_chars_aus"] = []
        config.save_settings_async(self.settings)
        for _b in (getattr(self, "_jobs_schalter", None) or {}).values():
            _b.blockSignals(True)
            _b.setChecked(True)
            _b.blockSignals(False)
            self._jobs_schalter_stil(_b, True)
        self._jobs_karten_zeichnen()

    def _jobs_zeichnen(self):
        d = self._jobs_daten or {}
        _chars = d.get("chars") or {}
        if set(int(c) for c in _chars) != getattr(self, "_jobs_schalter_cids", None):
            self._jobs_schalter_bauen(_chars)
        self._jobs_karten_zeichnen()
        if not _chars:
            self._jobs_stand_lbl.setText(t("No characters linked."))
            return
        from datetime import datetime as _dt
        self._jobs_stand_lbl.setText(t("as of {zeit}").format(
            zeit=_dt.fromtimestamp(self._jobs_stand_ts or 0).strftime("%H:%M")))

    def _jobs_karten_zeichnen(self):
        import time as _t
        from .mw_helpers import jobs_karten_folge, jobs_sichtbar
        d = self._jobs_daten or {}
        namen = d.get("namen") or {}
        self._jobs_uhr_teile = []
        self._jobs_karten = {}
        jetzt = self._jobs_stand_ts or _t.time()
        alle = d.get("chars") or {}
        _chars = jobs_sichtbar(alle, self.settings.get("jobs_chars_aus"))
        # SELBST GEZOGENE SPALTEN (emm775, loest die Account-Nummern
        # aus emm772 ab - Nutzer-Entscheid "Ersetzen"). Ohne
        # gespeicherte Anordnung verteilt `jobs_hand_spalten` die
        # Karten nach der Dringlichkeits-Folge auf die Spalten.
        from .mw_helpers import jobs_hand_spalten
        _spalten = jobs_hand_spalten(
            _chars, self.settings.get("jobs_karten_anordnung"),
            max_spalten=5, folge=jobs_karten_folge(_chars))
        _karten_sp = []
        for _gruppe in _spalten:
            _sp = []
            for cid in _gruppe:
                k = self._jobs_karte(cid, _chars[cid], namen, jetzt)
                k._jobs_cid = int(cid)          # Schluessel fuer den Sortierer
                self._jobs_karten[int(cid)] = k
                _sp.append(k)
            if _sp:
                _karten_sp.append(_sp)
        self._jobs_raster.setze_spalten(_karten_sp)
        _so = getattr(self, "_jobs_sortierer", None)
        if _so is not None:
            for _k in self._jobs_karten.values():
                _so.ueberwache(_k)
            _so.aktiv = bool(self.settings.get("jobs_karten_manuell"))
        # Die Vertraege stehen NICHT im Raster (emm765, s.
        # _jobs_seite_bauen) - sie sind kein Charakter.
        self._jobs_vertrag_zeile_fuellen(d, _chars)
        self._jobs_summe_zeigen(_chars, len(alle) - len(_chars), jetzt)
        self._jobs_rest_auffrischen()

    def _jobs_vertrag_zeile_fuellen(self, d, sichtbare):
        """Breite Zeile "OPEN CONTRACTS" ueber den Job-Karten (emm765).

        Nutzer 29.10.2026: "können wir bitte in Industry Jobs exta karte
        haben für Contracts und welcher charakter wie viele offen hat?
        für noch mehr übersicht" - zuerst als Karte IM Raster gebaut
        (emm764), nach seinem Screenshot verworfen ("nee das sieht zu
        verwirrend aus die contracts karte mitten in den Jobs karetn")
        und auf seine Wahl hierher verlegt: EINE Zeile ueber die volle
        Breite zwischen den Kennzahl-Kacheln und den Karten. Das Raster
        bleibt damit, was es verspricht - eine Karte je Charakter.

        Je Charakter: "N out" (er ist AUSSTELLER, SEINE Ware haengt im
        Vertrag) und "N in" (Ware kommt zu ihm, sobald er annimmt);
        Kurier-Vertraege bekommen eine eigene Marke, weil ihre Ware
        wirklich fliegt. Alles in EINER Rich-Text-Zeile, damit die
        Hoehe konstant bleibt; bei vielen Charakteren bricht sie um.

        Die Zeile verschwindet ganz, wenn es nichts zu sagen gibt (kein
        Vertrag, kein Fehler, keine Scope-Luecke) - sie bleibt aber,
        sobald etwas schieflief (gerechnet oder gemeldet, nie still).
        """
        box = getattr(self, "_jobs_vertrag_box", None)
        if box is None:
            return
        lay = self._jobs_vertrag_lay
        while lay.count():
            _it = lay.takeAt(0)
            _w = _it.widget()
            if _w is not None:
                _w.deleteLater()
        _je = (d or {}).get("vertraege") or {}
        _fehler = (d or {}).get("vertraege_fehler") or []
        _scope = (d or {}).get("vertraege_scope") or []
        _zeilen = []
        for _cid, _e in (sichtbare or {}).items():
            if int(_cid) < 0:            # Corp-Karte, kein Charakter
                continue
            _z = _je.get(int(_cid))
            if not _z or not _z.get("rein"):
                continue
            _zeilen.append((str(_e.get("name") or _cid), _z))
        _zeilen.sort(key=lambda x: (-x[1]["rein"], x[0]))
        self._jobs_vertrag_zeilen = _zeilen            # b-Suite
        if not _zeilen and not _fehler and not _scope:
            box.hide()
            return
        from html import escape as _esc765
        kopf = QHBoxLayout(); kopf.setSpacing(8)
        # ZUKLAPPBAR, STANDARD OFFEN (emm766). Nutzer 29.10.2026 auf die
        # Frage nach 30 Charakteren - er hatte selbst gemessen: "Ab 5
        # charakteren gibt es eine 2te reihe", bei 30 waeren es rund
        # sieben, und die Zeile fraesse die Job-Karten weg. Sein
        # Auftrag: "Contracts KArte kann man zuklappen, ist standard
        # aufgeklappt, klappt man sie aber zu bleibt sie so auch bei
        # schliesssen und wieder öffnen der AP, klappt man sie auf,
        # bleibt sie so". Gemerkt wird deshalb das ZUGEKLAPPT-Sein
        # (`jobs_vertraege_zu`) - fehlt der Schluessel, ist sie offen.
        _zu766 = bool(self.settings.get("jobs_vertraege_zu"))
        _pf766 = QPushButton()
        _pf766.setCheckable(True)
        _pf766.setChecked(not _zu766)
        _pf766.setCursor(Qt.PointingHandCursor)
        _pf766.setToolTip(t("Click to show or hide the contract list"))
        # ALS KNOPF ERKENNBAR (emm768, Nutzer: "mach den ein und zu
        # klappen button erkenntlicher"). Vorher war er randlos und sah
        # aus wie eine Ueberschrift - dieselbe Lehre wie emm347 bei den
        # Job-Karten ("beim Mouseover soll man erkennen, dass es etwas
        # zum Anklicken ist"): eigene Flaeche, Rahmen, Hand-Cursor, und
        # beim Darueberfahren cyan.
        _pf766.setStyleSheet(
            f"QPushButton{{text-align:left; background:{theme.PANEL2}; "
            f"color:{theme.AMBER}; border:1px solid {theme.AMBER}; "
            f"border-radius:{theme.RAD_KLEIN}; padding:3px 10px; "
            f"font-size:13px; letter-spacing:2px; font-weight:800;}}"
            f"QPushButton:hover{{background:{theme.CYAN_FILL}; "
            f"border-color:{theme.CYAN}; color:{theme.CYAN};}}")
        _t765 = _pf766
        kopf.addWidget(_pf766)
        _ges = int((d or {}).get("vertraege_n") or 0)
        if _ges:
            _b = QLabel(str(_ges))
            _b.setToolTip(t("{n} contract(s) waiting for you to accept "
                            "\u2013 counted once each.").format(n=_ges))
            _b.setStyleSheet(f"background:{theme.AMBER}; color:{theme.BG}; "
                             f"font-weight:800; border-radius:{theme.RAD_KLEIN}; "
                             f"padding:1px 7px;")
            kopf.addWidget(_b)
        # KEIN ERKLAERTEXT IN DIE KOPFZEILE (b153): ein Label ohne
        # Umbruch neben Titel und Marke zwingt der ganzen Seite seine
        # Breite auf - genau die Falle, die oben schon die Legende in
        # eine eigene Zeile gezwungen hat (626 statt <= 600 px). Der
        # Satz steht deshalb im Tooltip des Titels.
        _t765.setToolTip(t("Only OUTSTANDING contracts addressed to you "
                           "\u2013 the ones you still have to accept. What "
                           "you issued yourself is waiting on the other "
                           "side and is not listed here; Stock locations "
                           "still counts its material as stock."))
        kopf.addStretch()
        _w = QWidget(); _w.setLayout(kopf)
        lay.addWidget(_w)
        rumpf = QWidget()
        lay2 = QVBoxLayout(rumpf)
        lay2.setContentsMargins(0, 0, 0, 0); lay2.setSpacing(4)
        lay.addWidget(rumpf)
        self._jobs_vertrag_rumpf = rumpf               # b-Suite

        def _pfeil766(on, _b=_pf766, _n=len(_zeilen)):
            icons.klapp_setzen(_b, on, t("CONTRACTS TO ACCEPT"))
        _pf766.toggled.connect(
            lambda on, _r=rumpf, _f=_pfeil766:
            self._jobs_vertrag_klappen(on, _r, _f))
        _pfeil766(not _zu766)
        rumpf.setVisible(not _zu766)
        if _zeilen:
            _teile = []
            for _nm, _z in _zeilen:
                _wert = []
                if _z.get("rein"):
                    _wert.append(f'<span style="color:{theme.CYAN}; '
                                 f'font-weight:700;">'
                                 + _esc765(t("{n} in").format(n=_z["rein"]))
                                 + "</span>")
                if _z.get("kurier"):
                    _wert.append(f'<span style="color:{theme.MUTED};">'
                                 + _esc765(t("{n} courier").format(
                                     n=_z["kurier"])) + "</span>")
                _teile.append(f'<span style="color:{theme.TEXT};">'
                              + _esc765(_nm) + "</span> "
                              + " ".join(_wert))
            _zl = QLabel(("&nbsp;&nbsp;\u00b7&nbsp;&nbsp;").join(_teile))
            _zl.setTextFormat(Qt.RichText)
            _zl.setWordWrap(True)
            _zl.setStyleSheet(f"font-size:{theme.FS_SMALL};")
            _zl.setToolTip(t("Contracts addressed to this character and "
                             "still outstanding - he has to accept them. "
                             "Already accepted courier runs are not "
                             "listed."))
            lay2.addWidget(_zl)
        for _txt765, _farbe in ((t("Contracts of {names} not readable.")
                                 .format(names=", ".join(_fehler))
                                 if _fehler else None, theme.RED),
                                (t("{n} character(s) can't share contracts "
                                   "yet \u2013 re-link them.")
                                 .format(n=len(_scope)) if _scope else None,
                                 theme.AMBER)):
            if not _txt765:
                continue
            _wz = QLabel(_txt765)
            _wz.setWordWrap(True)
            _wz.setStyleSheet(f"color:{_farbe}; font-size:{theme.FS_SMALL};")
            lay2.addWidget(_wz)
        box.show()

    def _jobs_summe_zeigen(self, chars, versteckt, jetzt):
        from .mw_helpers import jobs_summe, jobs_dauer_kurz, jobs_kapazitaet
        # OHNE die Corp-Karten (emm389): deren Jobs stecken schon in den
        # Charakter-Karten der Installer - sie doppelt zu zaehlen wuerde die
        # Kacheln verfaelschen.
        chars = {k: v for k, v in (chars or {}).items() if not v.get("ist_corp")}
        if not chars and not versteckt:
            self._jobs_summe_lbl.setText("")
            self._jobs_summe_lbl.hide()
            self._jobs_summe_box.hide()
            self._jobs_listen = {}
            self._jobs_liste_zeichnen()            # emm1299: Liste weg
            return
        su = jobs_summe(chars, jetzt)
        ka = jobs_kapazitaet(chars)
        self._jobs_summe = su                       # b-Suite
        self._jobs_kapazitaet = ka                  # b-Suite
        # (emm1299) die Joblisten hinter den Kacheln - aus DENSELBEN
        # Charakteren wie die Kachel-Zahlen (sichtbar, ohne Corp-Karten).
        self._jobs_plaene_eintragen(chars)          # emm1306
        from .mw_helpers import jobs_liste
        self._jobs_listen = {_a: jobs_liste(chars, _a, jetzt)
                             for _a in ("ready", "mfg", "react", "sci")}
        kc = self._jobs_kacheln
        _farbe_f = theme.GREEN if su["ready"] else theme.MUTED
        # KACHEL-RAHMEN ALS SIGNAL (emm809): mit Abholbereitem gruen
        # umrandet, sonst der normale Kachel-Stil aus _industrie_kachel.
        kc["ready"]["rahmen"].setStyleSheet(
            f"QFrame#Card{{background:{theme.PANEL2}; "
            f"border:2px solid {theme.GREEN}; border-radius:{theme.RAD};}}"
            if su["ready"] else
            f"QFrame#Card{{background:{theme.PANEL2}; "
            f"border:1px solid {theme.BORDER}; border-radius:{theme.RAD};}}")
        kc["ready"]["zahl"].setText(
            f'<span style="color:{_farbe_f};">\u2713 {su["ready"]}</span>')
        kc["ready"]["unter"].setText(t("ready to deliver"))
        for art in ("mfg", "react", "sci"):
            a = ka[art]
            _fa = self._jobs_farbe(art) if a["free"] else theme.MUTED
            kc[art]["zahl"].setText(
                f'<span style="color:{_fa};">{a["free"]}</span>'
                f'<span style="color:{theme.MUTED}; font-size:{theme.FS_BASE}; '
                f'font-weight:400;"> {t("free slots")}</span>')
            kc[art]["balken"].setze(a["running"], a["ready"], a["max"])
            kc[art]["unter"].setText(
                t("{r} running \u00b7 {f} ready \u00b7 {m} slots").format(
                    r=a["running"], f=a["ready"], m=a["max"]))
        if su["next"] is not None:
            kc["next"]["zahl"].setText(jobs_dauer_kurz(su["next"][0]))
            kc["next"]["unter"].setText(su["next"][1])
        else:
            kc["next"]["zahl"].setText("\u2013")
            kc["next"]["unter"].setText("")
        self._jobs_summe_box.show()
        teile = []
        if su.get("no_max"):
            teile.append(t("{n} character(s) without known slot maximum (skills not "
                           "loaded) \u2013 not counted in the slots.").format(n=su["no_max"]))
        if versteckt:
            teile.append(t("{n} character(s) hidden").format(n=versteckt))
        self._jobs_summe_lbl.setText(
            f'<span style="color:{theme.MUTED};">' + "  \u00b7  ".join(teile) + "</span>")
        self._jobs_summe_lbl.setVisible(bool(teile))
        self._jobs_kacheln_stil()                  # emm1299
        self._jobs_liste_zeichnen()

    def _jobs_plaene_eintragen(self, chars):
        """Jeder Job-Zeile ihren Bauplan mitgeben (emm1306) - aus der
        gespeicherten Job-Zuordnung und den Namen der gespeicherten Plaene;
        die Rechnung selbst steht in `mw_helpers.jobs_plaene_eintragen`.
        Scheitert das Lesen, bleiben die Zeilen ohne Bauplan (die Liste
        selbst darf daran nie haengen)."""
        from .mw_helpers import jobs_plaene_eintragen
        try:
            _zu = store.job_zuordnung_alle() or {}
        except Exception as _e:
            self._log_exception("Industry jobs: job assignments", str(_e))
            _zu = {}
        _namen = {str(_p.get("id")): str(_p.get("label")
                                         or _p.get("item_name") or "?")
                  for _p in (self.settings.get("bau_saved_plans") or [])
                  if _p.get("id") is not None}
        return jobs_plaene_eintragen(chars, _zu, _namen)

    def _jobs_rest_auffrischen(self, jetzt=None):
        """Nur Restzeit und Balken neu rechnen (Uhr, ohne ESI)."""
        import time as _t
        from .mw_helpers import job_fortschritt
        jetzt = _t.time() if jetzt is None else jetzt
        # (emm1299) auch die Zeilen der aufgeklappten Kachel laufen mit
        for g, lbl, bar in (list(getattr(self, "_jobs_uhr_teile", []) or [])
                            + list(getattr(self, "_jobs_liste_uhr_teile", [])
                                   or [])):
            try:
                if g.get("ende") is not None and not g.get("paused"):
                    g["rest"] = max(0, int(g["ende"] - jetzt))
                    if g["rest"] == 0:
                        g["ready"] = True
                        lbl.setStyleSheet(f"font-family:{theme.MONO}; color:{theme.GREEN}; "
                                          f"background:transparent;")
                    _f = job_fortschritt(g.get("start"), g["ende"], jetzt)
                    if _f is not None:
                        bar.setValue(int(round(_f * 1000)))
                lbl.setText(self._jobs_rest_text(g))
            except RuntimeError:
                pass          # Karte schon geloescht (neu gezeichnet)
        try:
            self._jobs_kachel_fertig_zeigen(jetzt)     # emm1299
            self._jobs_liste_kopf_setzen(jetzt)
        except RuntimeError:
            pass              # Seite schon abgeraeumt

    # ------------------------------------------------------------------
    # KACHELN ZUM AUFKLAPPEN (emm1299) - s. `_jobs_seite_bauen`.
    _JOBS_LISTE_SICHTBAR = 10
    # Englische Schluessel, uebersetzt erst beim Anzeigen (Regel 6).
    _WOCHENTAGE = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")

    def _jobs_wann_text(self, ende):
        """Wochentag, Datum, Uhrzeit eines Endes (Ortszeit): "Wed 09.12.
        14:30" - Nutzer: "welcher Tag welche Uhrzeit es sein wird"."""
        from datetime import datetime as _dt
        _d = _dt.fromtimestamp(ende)
        return t(self._WOCHENTAGE[_d.weekday()]) + _d.strftime(" %d.%m. %H:%M")

    def _jobs_fertig_text(self, ende, jetzt):
        """"Alles fertig in ..." fuer das spaeteste Ende einer Liste. Ohne
        laufenden Job leer; ist das Ende schon vorbei: nur noch abliefern."""
        from .mw_helpers import jobs_dauer_kurz
        if ende is None:
            return ""
        if ende <= jetzt:
            return t("All done \u2713 \u2013 ready to deliver")
        return t("All done in {dauer} \u00b7 {wann}").format(
            dauer=jobs_dauer_kurz(ende - jetzt), wann=self._jobs_wann_text(ende))

    def _jobs_kachel_fertig_zeigen(self, jetzt):
        """Die Zeile "Alles fertig in ..." auf den Kacheln Manufacturing /
        Reactions / Science - laeuft mit der Uhr mit."""
        _listen = getattr(self, "_jobs_listen", None) or {}
        for _art in ("mfg", "react", "sci"):
            _fl = (self._jobs_kacheln.get(_art) or {}).get("done")
            if _fl is None:
                continue
            _li = _listen.get(_art)
            _fl.setText("" if _li is None else self._jobs_fertig_text(
                _li.get("fertig_ende"), jetzt))

    def _jobs_kacheln_stil(self):
        """Pfeil und Rahmen der klickbaren Kacheln: die offene traegt den
        Pfeil nach unten und einen cyan Rand. Die READY-Kachel behaelt ihren
        eigenen Rahmen (gruen mit Abholbereitem, emm809) - dort zeigt nur
        der Pfeil den Zustand. Rahmenstaerke bleibt 1 px (kein Springen)."""
        _offen = getattr(self, "_jobs_kachel_offen", None)
        for _schl, _kc in (getattr(self, "_jobs_kacheln", None) or {}).items():
            _pf = _kc.get("pfeil")
            if _pf is None:
                continue
            try:
                _pf.setPixmap(icons.klapp_pixmap(_schl == _offen))
                if _schl != "ready":
                    _rand = theme.CYAN if _schl == _offen else theme.BORDER
                    _kc["rahmen"].setStyleSheet(
                        f"QFrame#Card{{background:{theme.PANEL2}; "
                        f"border:1px solid {_rand}; border-radius:{theme.RAD};}}"
                        f"QFrame#Card:hover{{border:1px solid {theme.CYAN};}}")
            except RuntimeError:
                pass

    def _jobs_kachel_klick(self, schl):
        """Klick auf eine Kachel: ihre Liste auf - oder wieder zu, wenn sie
        schon offen war. Es ist immer hoechstens EINE Liste offen."""
        self._jobs_kachel_offen = (
            None if getattr(self, "_jobs_kachel_offen", None) == schl
            else str(schl))
        self.settings["jobs_kachel_offen"] = self._jobs_kachel_offen or ""
        config.save_settings_async(self.settings)
        self._jobs_kacheln_stil()
        self._jobs_liste_zeichnen()
        self._jobs_rest_auffrischen()

    def _jobs_liste_kopf_setzen(self, jetzt):
        """Kopfzeile der offenen Liste: Titel der Kachel, Anzahl, und wann
        alles fertig ist (laeuft mit der Uhr mit)."""
        from html import escape as _esc
        _schl = getattr(self, "_jobs_kachel_offen", None)
        _li = (getattr(self, "_jobs_listen", None) or {}).get(_schl)
        if not _schl or _li is None:
            return
        _kc = self._jobs_kacheln[_schl]
        _teile = [f'<span style="color:{_kc["farbe"]}; font-weight:800; '
                  f'letter-spacing:1px;">' + _esc(str(_kc["titel"])) + '</span>']
        if _schl == "ready":
            _teile.append(_esc(t("\u2713 {n} ready to deliver").format(
                n=_li["n_ready"])))
        else:
            _teile.append(_esc(t("{n} running job(s)").format(n=_li["n"])))
            if _li["paused"]:
                _teile.append(_esc(f'{_li["paused"]} ' + t("paused")))
            _ft = self._jobs_fertig_text(_li["fertig_ende"], jetzt)
            if _ft:
                _teile.append("<b>" + _esc(_ft) + "</b>")
        _kopf = " \u00b7 ".join(_teile)
        # JE BAUPLAN EINE ZEILE (emm1306): wie viele seiner Jobs in dieser
        # Liste laufen und wann der LETZTE davon fertig ist - "wann bin ich
        # fuer diesen Bauplan mit allen Manufacturing-Slots durch". Nur
        # Jobs, die die Job-Zuordnung einem Plan zuschreibt; der Rest wird
        # als "ohne Bauplan" gezaehlt, nie einem Plan zugeschlagen.
        if _schl != "ready":
            from .mw_helpers import jobs_dauer_kurz
            for _pe in (_li.get("plans") or ()):
                if _pe["ende"] is None:
                    continue
                _wann = (t("ready to deliver") if _pe["ende"] <= jetzt else
                         t("done in {dauer} \u00b7 {wann}").format(
                             dauer=jobs_dauer_kurz(_pe["ende"] - jetzt),
                             wann=self._jobs_wann_text(_pe["ende"])))
                _kopf += (f'<br><span style="color:{theme.AMBER}; '
                          f'font-weight:700;">' + _esc(str(_pe["name"]))
                          + "</span> \u00b7 "
                          + _esc(t("{n} job(s)").format(n=_pe["n"]))
                          + " \u00b7 " + _esc(_wann))
            if _li.get("no_plan"):
                _kopf += (f'<br><span style="color:{theme.MUTED};">'
                          + _esc(t("{n} job(s) without build plan").format(
                              n=_li["no_plan"])) + "</span>")
        self._jobs_liste_kopf.setText(_kopf)

    def _jobs_liste_zeichnen(self):
        """Die Liste der offenen Kachel neu aufbauen (oder verstecken).
        Laufende Jobs: bald Fertiges oben, je Zeile Kuerzel, "8x Item (n
        runs)", Charakter, Restzeit; READY: je Charakter und Item eine
        Zeile. Gleiche Zeilenform wie auf den Charakter-Karten."""
        import time as _t
        from .mw_helpers import job_anzeigename
        box = getattr(self, "_jobs_liste_box", None)
        if box is None:
            return
        lay = self._jobs_liste_lay
        while lay.count():
            _w = lay.takeAt(0).widget()
            if _w is not None:
                _w.setParent(None)
                _w.deleteLater()
        self._jobs_liste_zeilen = []
        self._jobs_liste_uhr_teile = []
        schl = getattr(self, "_jobs_kachel_offen", None)
        li = (getattr(self, "_jobs_listen", None) or {}).get(schl)
        if not schl or li is None:
            box.hide()
            return
        namen = (self._jobs_daten or {}).get("namen") or {}
        gruppen = li["ready"] if schl == "ready" else li["laufend"]
        hoehen = []
        for g in gruppen:
            farbe = self._jobs_farbe(g["art"])
            nm = job_anzeigename(namen.get(g["tid"]) or f"#{g['tid']}",
                                 g["activity_id"])
            if schl == "ready":
                text = f"{g['n']}\u00d7 {nm}"
            else:
                text = t("{name} ({n} runs)").format(name=nm, n=g["runs"])
                if g["n"] > 1:
                    text = f"{g['n']}\u00d7 " + text
            zeile = JobZeile(t(self._JOB_KUERZEL.get(int(g["activity_id"] or 0), "?")),
                             text, self._jobs_rest_text(g), farbe,
                             corp=bool(g.get("corp")), wer=g["wer"],
                             plan=g.get("plan"))
            zeile.setMinimumHeight(26)
            _tip = [str(namen.get(g["tid"]) or g["tid"]),
                    self._jobs_art_name(g["activity_id"]), str(g["wer"]),
                    t("{n} job(s) \u00b7 {r} runs").format(
                        n=g["n"], r=(g["runs"] if schl == "ready"
                                     else g["n"] * g["runs"]))]
            if g.get("plan"):
                _tip.append(t("Build plan: {name}").format(name=g["plan"]))
            _tip += [self._jobs_wann_text(_e) for _e in g.get("enden") or ()]
            zeile.setToolTip("\n".join(_tip))
            zeile.name.setToolTip("\n".join(_tip))
            zeile.rest.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            if schl == "ready":
                zeile.rest.setStyleSheet(
                    f"font-family:{theme.MONO}; color:{theme.GREEN}; "
                    f"background:transparent;")
                zeile.setValue(1000)
            else:
                if g["paused"]:
                    zeile.rest.setStyleSheet(
                        f"font-family:{theme.MONO}; color:{theme.AMBER}; "
                        f"background:transparent;")
                zeile.setValue(int(round((g.get("fortschritt") or 0.0) * 1000)))
                self._jobs_liste_uhr_teile.append((g, zeile.rest, zeile))
            lay.addWidget(zeile)
            self._jobs_liste_zeilen.append((g, zeile))
            hoehen.append(max(26, zeile.sizeHint().height()))
        if not gruppen:
            leer = QLabel(t("nothing ready to deliver") if schl == "ready"
                          else t("no running jobs"))
            leer.setStyleSheet(f"color:{theme.MUTED}; background:transparent;")
            lay.addWidget(leer)
            hoehen.append(max(20, leer.sizeHint().height()))
        # Charakter und Restzeit als SPALTEN: ueberall gleich breit.
        _wb = max((zl.wer.sizeHint().width() for _g, zl in self._jobs_liste_zeilen
                   if zl.wer is not None), default=0)
        _rb = max((zl.rest.sizeHint().width()
                   for _g, zl in self._jobs_liste_zeilen), default=0)
        _pb1306 = max((zl.plan.sizeHint().width()
                       for _g, zl in self._jobs_liste_zeilen
                       if zl.plan is not None), default=0)
        for _g, zl in self._jobs_liste_zeilen:
            if zl.plan is not None:
                zl.plan.setMinimumWidth(_pb1306)
            if zl.wer is not None:
                zl.wer.setMinimumWidth(_wb)
            zl.rest.setMinimumWidth(_rb)
        _sicht = hoehen[:self._JOBS_LISTE_SICHTBAR]
        self._jobs_liste_roll.setFixedHeight(
            sum(_sicht) + lay.spacing() * (len(_sicht) - 1) + 2)
        self._jobs_liste_kopf_setzen(_t.time())
        box.show()

    def _build_build_tab(self):
        w = QWidget()
        outer = QHBoxLayout(w)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.b_stack = QStackedWidget()
        outer.addWidget(self._roll_mitte(self.b_stack), 1)

        # Seite „Scanner“ – die Haupt-Arbeitsansicht (Tabelle + Filter)
        scan_page = QWidget()
        # BAUPLAN-MUSTER (Nutzer: "Strategie offen, Feinfilter geschlossen,
        # rechts am Rand wie im Bauplan - dann kann die Itemliste hoeher
        # sein"): links die Liste in voller Hoehe, rechts eine schmale
        # Spalte mit den Einstell-Karten. `root` bleibt der LINKE Strang,
        # damit alle bestehenden root.addWidget-Stellen (Status, Tabelle,
        # Capital-Karte) unveraendert weiterfunktionieren; die Karten
        # wandern unten explizit in `b_side` statt in `root`.
        _sp = QHBoxLayout(scan_page)
        _sp.setContentsMargins(14, 8, 14, 8)
        _sp.setSpacing(10)
        _left = QWidget()
        root = QVBoxLayout(_left)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(7)
        _side_w = QWidget()
        # BREITE GEMESSEN, NICHT GESCHAETZT (emm703, Nutzer 25.10.2026:
        # "Finefilters im Scanner sind zusammengedrueckt ... einfach etwas
        # Breiter machen man hat ja auch mehr als genug platz"). Die 380 px
        # waren nachweislich zu schmal: die Feinfilter-Reihe braucht
        # 4 Felder x 90 px Mindestbreite (170 fuer Kategorie, 130 fuer Tech)
        # + 3 x 16 px Spalten-Abstand + 2 x 14 px Rand + 2 x 1.5 px
        # Karten-Rahmen = 559 px. Bei 380 px blieb Qt darunter und schnitt
        # die Beschriftungen ab ("All categor", "All buildab" im Screenshot).
        # 560 px deckt den gemessenen Bedarf; die Item-Liste links behaelt
        # bei jeder ueblichen Fensterbreite mehr Platz, als ihre fuenf
        # Spalten brauchen.
        _side_w.setFixedWidth(560)
        self.b_side = QVBoxLayout(_side_w)
        self.b_side.setContentsMargins(0, 0, 0, 0)
        self.b_side.setSpacing(7)
        _sp.addWidget(_left, 1)
        _sp.addWidget(_side_w, 0, Qt.AlignTop)

        # Seite „Setup“ – Profil + Bau-Setup + Blacklist (einmal einstellen)
        setup_page = QWidget()
        sroot = QVBoxLayout(setup_page)
        sroot.setContentsMargins(14, 8, 14, 8)
        sroot.setSpacing(7)

        # hub + scan live in the top toolbar now; keep objects as synced state only
        self.b_hub = QComboBox()
        for _key, _label, _region_id, _station_id in hubs.NPC_HUBS:
            self.b_hub.addItem(_label, _region_id)
        self.b_hub.currentIndexChanged.connect(self._on_hub_change_build)
        self.b_scan_btn = QPushButton(t("Market scan"))
        self.b_scan_btn.setIcon(icons.icon("satellite"))
        self.b_scan_btn.clicked.connect(self.scan_build)
        self.b_preset = QComboBox()
        self.b_preset.setMinimumWidth(230)
        for label, p in self._BUILD_PRESETS:
            # Symbol aus dem Preset (Sitzung 11) - hier fehlte es ganz.
            _sym = (p or {}).get("sym")
            if _sym:
                try:
                    # Sitzung 17: t() beim Einfuegen (Schluessel englisch)
                    self.b_preset.addItem(icons.icon(_sym), t(label), p)
                    continue
                except Exception:
                    pass
            # Der neutrale Eintrag kommt als SCHLUESSEL aus der
            # Klassen-Konstante - hier uebersetzen, nicht dort.
            self.b_preset.addItem(t(label) if p is None else label, p)
        self.b_preset.currentIndexChanged.connect(self._apply_build_preset)
        self.b_load_btn = QPushButton(t("Load recipes"))   # kept for load_sde refs
        self.b_load_btn.setIcon(icons.icon("blueprint"))
        self.b_load_btn.clicked.connect(self.load_sde)
        # GEZEICHNETES SYMBOL STATT EMOJI (Nutzer-Fund Sitzung 16, "wir machen
        # keine Emojis in dem Tool"). Das Emoji sah je nach Emoji-Schriftart
        # des Betriebssystems anders aus als der Rest; icons.icon() liefert
        # dasselbe Set wie ueberall sonst. Der TEXT bleibt sauber - daran
        # haengen Suche, Screenreader und die Prueftexte.
        self.b_compute_btn = QPushButton(t("Find blueprints"))
        self.b_compute_btn.setIcon(icons.icon("search"))
        self.b_compute_btn.clicked.connect(self.compute_build)
        # Primaer-Stil (cyan): das ist DER Ausloese-Knopf des Tabs.
        self.b_compute_btn.setStyleSheet(
            f"QPushButton{{background:{theme.CYAN_FILL}; color:{theme.CYAN}; "
            f"border:none; border-radius:{theme.RAD}; font-weight:800; "
            f"padding:6px 14px;}}"
            f"QPushButton:hover{{background:{theme.BLUE};}}")

        # ---- STRATEGIE-KARTE: Preset + Blaupausen-Suche, gleiche Optik wie bei
        # Daytrade/Swing (dort: Modus + Preset) ------------------------------
        strat = QFrame(); strat.setObjectName("StrategyCard")
        strat.setStyleSheet(
            f"#StrategyCard {{ background:{theme.PANEL2}; border:1px solid "
            f"{theme.CYAN}; border-radius:{theme.RAD_GROSS}; }}")
        sg = QGridLayout(strat)
        sg.setContentsMargins(16, 12, 16, 12)
        sg.setHorizontalSpacing(14); sg.setVerticalSpacing(8)
        b_strat_title = QLabel(t("What you want to build"))
        b_strat_title.setStyleSheet(f"color:{theme.AMBER}; font-size:13px; "
                                    f"font-weight:700; letter-spacing:1px;")
        # dito - gezeichnetes Symbol statt Emoji (Sitzung 16).
        self.b_cap_mode = QPushButton(t("Capital mode"))
        self.b_cap_mode.setIcon(icons.icon("satellite"))
        self.b_cap_mode.setCheckable(True)
        self.b_cap_mode.setToolTip(t(
            "Hides the normal result list and fine filters and shows "
              "ONLY the capital ships "
              "(carrier/dreadnought/FAX/titan/supercarrier/freighter) "
              "filling the window – since capitals have no market "
              "price, they need different filters anyway. Right-click "
              "a ship to open its build plan directly."))
        self.b_cap_mode.setStyleSheet(
            f"QPushButton{{background:{theme.PANEL2}; border:1px solid {theme.BORDER}; "
            f"border-radius:{theme.RAD}; color:{theme.MUTED}; font-weight:700; padding:6px 12px;}} "
            f"QPushButton:checked{{background:{theme.CYAN_FILL}; "
            f"color:{theme.CYAN}; "
            f"border-color:{theme.CYAN};}}")
        # BEIM START IMMER AUS (Nutzer, 15.09.2026: "die Gefahr ist gross,
        # dass man vergisst da herauszugehen, bevor man das Tool schliesst,
        # und dann ist man verwirrt, warum man keine normalen Blueprints
        # suchen kann"). Der Zustand wird deshalb BEWUSST NICHT gespeichert -
        # der Capital-Modus ist etwas fuer Fortgeschrittene und soll nie der
        # Zustand sein, in dem man das Programm unbemerkt vorfindet.
        # Ausdruecklich gesetzt statt sich auf den Qt-Standard zu verlassen:
        # so steht die Zusage im Code und kann geprueft werden (b7i).
        self.b_cap_mode.setChecked(False)
        self.b_cap_mode.toggled.connect(self._toggle_capital_mode)
        # SCHMALE SPALTE: Titel allein oben, die beiden Knoepfe als eigene
        # Zeile in voller Breite darunter (Titel + zwei Knoepfe nebeneinander
        # wuerden bei 380 px quetschen). "Blaupausen suchen" bekommt den
        # Stretch - der Primaer-Knopf darf der breiteste sein.
        title_row = QHBoxLayout(); title_row.setContentsMargins(0, 0, 0, 0)
        title_row.setSpacing(8)
        title_row.addWidget(b_strat_title, 1)
        sg.addLayout(title_row, 0, 0, 1, 2)
        btn_row = QHBoxLayout(); btn_row.setContentsMargins(0, 0, 0, 0)
        btn_row.setSpacing(8)
        btn_row.addWidget(self.b_compute_btn, 1)
        btn_row.addWidget(self.b_cap_mode)
        # (emm1366) "?" - Rundgang durch den Scanner.
        self.b_hilfe_btn = self._hilfe_knopf("scanner")
        btn_row.addWidget(self.b_hilfe_btn)
        sg.addLayout(btn_row, 3, 0, 1, 2)

        # BLAUPAUSEN-TIPPFELD + BAUPLAN-KNOPF ENTFERNT (Nutzer: "kann weg").
        # Beide Wege existieren woanders sauberer: Rechtsklick auf einen
        # Treffer oeffnet den Bauplan direkt, und "Neuer Bauplan" in der
        # rechten Leiste hat die volle Tipp-Suche. Zwei Eingaenge fuer
        # dieselbe Sache waren Redundanz, kein Komfort. Die Karte traegt
        # jetzt nur noch das Preset.
        b_plab = QLabel(t("Preset"))
        b_plab.setStyleSheet(f"color:{theme.TEXT}; font-size:15px; font-weight:600;")
        self.b_preset.setMinimumHeight(34)
        self.b_preset.setStyleSheet("font-size:15px; padding:2px 8px;")
        sg.addWidget(b_plab, 1, 0)
        sg.addWidget(self.b_preset, 2, 0)
        # DAUERTEXT ENTFERNT (Nutzer: "so textfrei und sauber wie der
        # Bauplan") - die Aussage steht als Tooltip am Element selbst.
        self.b_preset.setToolTip(t("Sets the fine filters automatically."))
        sg.setColumnStretch(0, 1)
        b_strat_card = self._collapsible(t("STRATEGY"), strat, accent=theme.CYAN)

        # ---- Profil: gesamtes Bau-Setup speichern / laden -----------------------
        prow = QHBoxLayout()
        pl = QLabel(t("Profile:")); pl.setObjectName("Muted")
        prow.addWidget(pl)
        self.bs_profile = QComboBox(); self.bs_profile.setMinimumWidth(240)
        self.bs_profile.setToolTip(t(
            "Save and load the whole build setup (system, structure, "
              "rigs, ME/TE, decryptor, surplus …) as a profile – so "
              "you do not have to set everything up again."))
        prow.addWidget(self.bs_profile)
        pload = QPushButton(t("Load")); pload.clicked.connect(self._load_bau_profile)
        pload.setIcon(icons.icon("package"))
        prow.addWidget(pload)
        psave = QPushButton(t("Save as \u2026"))
        psave.setIcon(icons.icon("check"))
        psave.clicked.connect(self._save_bau_profile)
        prow.addWidget(psave)
        pdel = QPushButton(t("Delete")); pdel.clicked.connect(self._delete_bau_profile)
        pdel.setIcon(icons.icon("trash"))
        prow.addWidget(pdel)
        prow.addStretch()
        sroot.addLayout(prow)

        # ---- 🏭 Bau-Setup: Struktur + Rigs bestimmen ME/Zeit/Job-Kosten ----------
        setup = QFrame(); setup.setObjectName("Card")
        sg = QGridLayout(setup); sg.setContentsMargins(14, 8, 14, 8)
        sg.setHorizontalSpacing(14); sg.setVerticalSpacing(6)
        stitle = QLabel(t("Manufacturing \u2014 structure & rigs determine material efficiency "
                        "(job cost & build time follow)"))
        stitle.setObjectName("Muted")
        sg.addWidget(stitle, 0, 0, 1, 4)
        self.bs_loc = QComboBox(); self.bs_loc.setMinimumWidth(220)
        tippen_ohne_stern(self.bs_loc)             # emm1127
        self._reload_bau_loc()
        self.bs_sec = QComboBox()
        for lab, v in [("Highsec (×1.0)", 1.0), ("Lowsec (×1.9)", 1.9),
                       ("Null / WH (×2.1)", 2.1)]:
            self.bs_sec.addItem(lab, v)
        self._combo_select(self.bs_sec, float(self.settings.get("bau_security", 1.0)))
        self.bs_ftax = QDoubleSpinBox(); self.bs_ftax.setRange(0, 20)
        self.bs_ftax.setDecimals(2); self.bs_ftax.setSuffix(" %")
        self.bs_ftax.setValue(float(self.settings.get("bau_facility_tax", 0.25)))
        self.bs_ftax.setToolTip(t("Facility tax charged by the structure owner "
                                  "(shown in the structure info). Goes into the job cost."))
        self.bs_bpme = QSpinBox(); self.bs_bpme.setRange(0, 10); self.bs_bpme.setSuffix(" %")
        self.bs_bpme.setValue(int(self.settings.get("bau_me", 10)))
        self.bs_bpme.setToolTip(t("Assumed blueprint material efficiency "
                                  "(fully researched BPO = 10 %)."))
        self.bs_bpte = QSpinBox(); self.bs_bpte.setRange(0, 20); self.bs_bpte.setSuffix(" %")
        self.bs_bpte.setValue(int(self.settings.get("bau_te", 0)))
        self.bs_bpte.setToolTip(t("Blueprint time efficiency (fully researched = 20 %). "
                                  "Reduces build time."))
        self.bs_react = QComboBox()
        self.bs_react.addItem(t("Build reactions yourself"), True)
        self.bs_react.addItem(t("Buy reactions"), False)
        self.bs_react.setCurrentIndex(0 if self.settings.get("bau_reactions", True) else 1)
        self.bs_inv = QComboBox()
        self.bs_inv.addItem(t("Include invention"), True)
        self.bs_inv.addItem(t("Ignore invention"), False)
        self.bs_inv.setCurrentIndex(0)       # emm385: Invention immer an
        self.bs_decry = QComboBox()
        for nm, _v in self._decryptor_list():
            # ANZEIGE uebersetzt, DATEN nicht: `_combo_select` waehlt ueber
            # itemData, und genau dieser Wert wandert in die Einstellungen.
            self.bs_decry.addItem(dec_anzeige(nm), nm)
        self._combo_select(self.bs_decry, self.settings.get("bau_decryptor", KEIN_DECRYPTOR))
        self.bs_decry.setToolTip(t(
            "Decryptor for invention (changes success chance and "
              "runs → invention cost per unit)."))
        from PySide6.QtWidgets import QCompleter
        self.bs_syspick = QComboBox(); self.bs_syspick.setEditable(True)
        self.bs_syspick.setMinimumWidth(150)
        self.bs_syspick.setInsertPolicy(QComboBox.NoInsert)
        self.bs_syspick.completer().setCompletionMode(QCompleter.PopupCompletion)
        self.bs_syspick.completer().setFilterMode(Qt.MatchContains)
        self.bs_syspick.completer().setCaseSensitivity(Qt.CaseInsensitive)
        # BEISPIEL IM TOOLTIP NEUTRAL HALTEN: hier stand "A-DDGY", das
        # Heimatsystem des Entwicklers. In einer oeffentlichen Fassung ist
        # das erstens verwirrend (kein Fremder kennt es) und zweitens eine
        # unnoetige Angabe ueber den, der das Werkzeug gebaut hat. Jita
        # kennt jeder und erklaert dieselbe Sache.
        self.bs_syspick.setToolTip(t("Search for the build system (e.g. type \u201eJita\u201c). "
                                     "Sets the cost index (live from ESI) and the security "
                                     "automatically."))
        for c, (lab, wdg) in enumerate([("System", self.bs_syspick),
                                        (t("Build location (structure)"), self.bs_loc),
                                        (t("Security"), self.bs_sec)]):
            l = QLabel(lab); l.setObjectName("Muted")
            sg.addWidget(l, 1, c); sg.addWidget(wdg, 2, c)
        for c, (lab, wdg) in enumerate([(t("Facility tax"), self.bs_ftax),
                                        (t("Blueprint ME"), self.bs_bpme),
                                        (t("Blueprint TE"), self.bs_bpte),
                                        (t("Reactions"), self.bs_react),
                                        (t("Invention"), self.bs_inv)]):
            l = QLabel(lab); l.setObjectName("Muted")
            sg.addWidget(l, 3, c); sg.addWidget(wdg, 4, c)
        ldc = QLabel(t("Decryptor")); ldc.setObjectName("Muted")
        sg.addWidget(ldc, 5, 0); sg.addWidget(self.bs_decry, 6, 0)
        self.bs_eff = QLabel("")
        self.bs_eff.setStyleSheet(f"color:{theme.AMBER}; font-weight:700; font-size:13px;")
        sg.addWidget(self.bs_eff, 7, 0, 1, 5)
        self.bs_sys = QLabel("")
        self.bs_sys.setObjectName("Muted"); self.bs_sys.setWordWrap(True)
        sg.addWidget(self.bs_sys, 8, 0, 1, 5)
        self.bs_loc.currentIndexChanged.connect(self._on_bau_loc_change)
        self.bs_syspick.activated.connect(self._on_bau_syspick)
        self.bs_syspick.lineEdit().editingFinished.connect(self._on_bau_syspick)
        self.bs_bpme.valueChanged.connect(self._save_bau_setup)
        self.bs_bpte.valueChanged.connect(self._save_bau_setup)
        self.bs_ftax.valueChanged.connect(self._save_bau_setup)
        for wdg in (self.bs_sec, self.bs_react,
                    self.bs_inv, self.bs_decry):
            wdg.currentIndexChanged.connect(self._save_bau_setup)
        self._update_bau_eff()
        self._update_bau_sys()
        # BAU-SETUP wird NICHT mehr angezeigt: System/Sicherheit/Facility-Tax kommen aus
        # der Struktur, ME/TE stellst du im Bauplan, Reaktionen/Invention sind Standard,
        # Decryptor-Wahl steckt im Invention-Tab des Bauplan-Dialogs. Das setup-Widget
        # wird nur noch für gespeicherte Werte + Profile gebaut (Referenz halten, damit
        # bs_* nicht vom Garbage Collector gelöscht werden – NICHT ins Layout gehängt).
        self._bau_setup_hidden = setup
        setup.hide()
        self._reload_bau_profiles()

        ctl = QFrame(); ctl.setObjectName("Card")
        g = QGridLayout(ctl); g.setContentsMargins(14, 6, 14, 6)
        g.setHorizontalSpacing(16); g.setVerticalSpacing(2)
        # KATEGORIE-MEHRFACHAUSWAHL (emm704, Nutzer 25.10.2026:
        # "mehrfachauswahl waere gut"). Vorher ein QComboBox mit GENAU EINER
        # Kategorie oder "alle" - wer Schiffe UND Module suchen wollte,
        # musste zweimal scannen. Jetzt derselbe Checkbox-Knopf wie in Swing
        # Trade und Regional Trading (`_filter_mehrfach_knopf`, emm611) -
        # kein neuer Baustein, nur hier bisher nicht verdrahtet. Die Liste
        # bleibt wie gehabt auf BAUBARE Kategorien beschraenkt
        # (`buildable_category_options`, s. _reload_categories) - der Scanner
        # sucht Dinge zum Bauen, Erze/SKINs gehoeren hier nicht hin.
        self.b_cat, self._b_cat_refresh, self._b_cat_selected = \
            self._filter_mehrfach_knopf(
                t("All categories"), tooltip=t(
                    "Filter by item category - all checked = no filter. "
                    "Needs „Load recipes“ once."))
        self.b_cat.setMinimumWidth(170)
        self.b_tech = QComboBox(); self.b_tech.setMinimumWidth(130)
        # WICHTIG: als String-Key speichern, NICHT als Python-Set - QComboBox.
        # findData() (in _apply_build_preset für die Presets gebraucht) vergleicht
        # über QVariant und matcht Sets zuverlässig NIE (immer -1) - das ließ
        # JEDES Preset mit Tech-Filter beim Setzen lautlos auf "Alle baubaren"
        # zurückfallen, ohne Fehlermeldung. String-Keys vergleichen korrekt.
        # "t1" deckt hier auch meta_level 0 ab (in der SDE oft unget) T1-Items).
        for label, key in [(t("All buildable (T1\u2013T3)"), "all"), ("Tech I", "t1"),
                           ("Tech II", "t2"), ("Tech III", "t3")]:
            self.b_tech.addItem(label, key)
        self.b_window = QComboBox()
        for label, days in [(t("{n} days").format(n=_d), _d)
                            for _d in (5, 14, 30, 90, 180)]:
            self.b_window.addItem(label, days)
        self.b_window.setCurrentIndex(2)
        self.b_margin = QDoubleSpinBox(); self.b_margin.setRange(0, 100000)
        self.b_margin.setValue(10); self.b_margin.setSuffix(" %")
        self.b_vol = QSpinBox(); self.b_vol.setRange(0, 10_000_000); self.b_vol.setValue(20)
        self.b_pmin = QSpinBox(); self.b_pmin.setRange(0, 2_000_000_000)
        self.b_pmin.setGroupSeparatorShown(True)
        self.b_pmax = QSpinBox(); self.b_pmax.setRange(0, 2_000_000_000)
        self.b_pmax.setGroupSeparatorShown(True)
        self.b_race = QComboBox(); self.b_race.setMinimumWidth(130)
        self.b_race.addItem(t("All races"), None)
        for rid, rname in sorted(industry.RACE_NAMES.items(), key=lambda x: x[1]):
            self.b_race.addItem(rname, rid)

        # emm704: Text folgt der Mehrfachauswahl - "this category" (Einzahl)
        # stimmte nicht mehr, sobald man mehrere Haken setzen kann. Er wird
        # hier GESETZT statt am Knopf-Aufbau oben, weil diese Zeile schon
        # vorher die Tooltips aller Feinfilter-Felder an einer Stelle
        # buendelte - das bleibt so, sonst stuenden zwei Texte an zwei
        # Orten und liefen auseinander.
        self.b_cat.setToolTip(t("Only items of the ticked categories (ships, modules, "
                                "ammo \u2026) - all ticked = no filter. Needs the SDE "
                                "\u2013 \u201eLoad recipes\u201c."))
        self.b_tech.setToolTip(t(
            "Tech level. LP/faction items are excluded on principle "
              "because their BPC cost (LP + ISK) cannot be calculated "
              "reliably."))
        self.b_margin.setToolTip(t("Minimum build margin: (sale \u2212 build cost) / "
                                   "build cost. 10 %+ counts as usable, below that it "
                                   "hardly pays."))
        self.b_vol.setToolTip(t("Minimum daily volume \u2013 so you can actually sell what you build."))
        self.b_pmin.setToolTip(t("Only items from this sale price upwards."))
        self.b_pmax.setToolTip(t("Only items up to this sale price (0 = \u221e)."))
        self.b_race.setToolTip(t("Only items of this race (mainly relevant for ships - "
                                 "modules/ammo usually have no race assigned in the SDE "
                                 "and stay visible whatever you choose)."))

        self.b_sell = self._ind_sell_combo()
        bcontrols = [
            (t("Category"), self.b_cat), ("Tech", self.b_tech),
            (t("Race/faction"), self.b_race),
            (t("Time window"), self.b_window), (t("Min build margin %"), self.b_margin),
            (t("Min \u00d8 daily volume"), self.b_vol),
            (t("Price from"), self.b_pmin), (t("Price to (0=∞)"), self.b_pmax),
            # emm998: Verkaufs-Hub (Einkauf = Hub oben).
            (t("Sell in"), self.b_sell),
        ]
        for i, (label, wdg) in enumerate(bcontrols):
            # MINDESTBREITEN NICHT PLATTMACHEN (emm703): die pauschale 90
            # ueberschrieb die weiter oben GEZIELT gesetzten Werte
            # (b_cat 170, b_tech 130) - deren lange Eintraege
            # ("All categories", "All buildable (T1-T3)") wurden dadurch
            # abgeschnitten. max() haelt den jeweils groesseren Wert.
            wdg.setMaximumWidth(190)
            wdg.setMinimumWidth(max(90, wdg.minimumWidth()))
            lab = QLabel(label); lab.setObjectName("Muted")
            # VIER STATT FUENF SPALTEN (emm703): bei fuenf Feldern je Reihe
            # haette dieselbe Reihe 170+130+90+90+90 = 570 px Felder
            # gebraucht, also 665 px Karte. Mit vier Feldern sind es 480 px
            # Felder und 559 px Karte - gleiche Zeilenzahl (8 Felder = 2
            # Reihen), aber alles lesbar statt gequetscht.
            r = (i // 4) * 2
            g.addWidget(lab, r, i % 4)
            g.addWidget(wdg, r + 1, i % 4)
            self._install_tip(wdg, lab)
            if hasattr(wdg, "valueChanged"):
                wdg.valueChanged.connect(self._build_preset_to_custom)
            elif hasattr(wdg, "currentIndexChanged"):
                wdg.currentIndexChanged.connect(self._build_preset_to_custom)
        # emm704: Der Kategorie-Knopf hat kein `currentIndexChanged` mehr
        # (die Schleife oben verknuepft nur Spin-/Combo-Felder) - wie beim
        # Vorbild in Swing Trade haengt die Preset-Markierung deshalb am
        # Schliessen des Menues, nicht an jedem einzelnen Haken.
        self.b_cat.menu().aboutToHide.connect(self._build_preset_to_custom)
        g.setColumnStretch(4, 1)   # emm703: vier Feldspalten (0-3), Rest links buendig
        # Zeigt an, wenn das Reaktions-Preset aktiv ist, damit der Schalter
        # nicht unsichtbar im Hintergrund wirkt. (only_cap gibt es nicht
        # mehr - Capital-Module laufen regulaer unter T1/T2 mit.)
        self.b_only_cap_lbl = QLabel("")
        self.b_only_cap_lbl.setStyleSheet(f"color:{theme.CYAN}; font-size:11px;")
        g.addWidget(self.b_only_cap_lbl, 4, 0, 1, 3)   # emm703: 4 Feldspalten
        self.b_refine_btn = QPushButton(" " + t("Optimal quantity"))
        self.b_refine_btn.setIcon(icons.icon("trend_up"))
        self.b_refine_btn.setToolTip(t(
            "Recomputes the exact build-plan maths for EVERY result "
              "below (batch size and rounding effects, real job costs) "
              "instead of the quick per-unit estimate – quantity = Ø "
              "daily volume (a realistic build and sell size). Takes a "
              "few seconds to a minute depending on the number of "
              "hits. Results are kept for this session only (RAM, no "
              "file) – no data litter on the disk."))
        self.b_refine_btn.clicked.connect(self._refine_all_optimal_qty)
        g.addWidget(self.b_refine_btn, 4, 3, 1, 2)   # emm703: 4 Feldspalten
        # ZUGEKLAPPT starten (Nutzer: "keine ueberladenen Layouts, ich will
        # nur 3-4 Knoepfe"). Die Feinfilter setzt normalerweise das
        # Preset - wer sie braucht, klappt sie auf. Nichts entfernt,
        # nur weggeraeumt; dasselbe Muster wie im Materialien-Tab des
        # Bauplans, unserem Vorbild.
        self.b_filter_card = self._collapsible(t("FINE FILTERS"), ctl,
                                               expanded=False)
        b_filter_card = self.b_filter_card
        # STRATEGIE (offen) + FEINFILTER (zu) rechts uebereinander -
        # gleiche Anmutung wie die "Bauen oder kaufen?"-Spalte im Bauplan.
        self.b_side.addWidget(b_strat_card)
        self.b_side.addWidget(b_filter_card)
        self.b_side.addStretch(1)

        self.build_status = QLabel(t("\u201eLoad recipes\u201c, then \u201eFind blueprints\u201c "
                                     "(after a hub scan in the Daytrade or Swing tab)."))
        self.build_status.setObjectName("Muted")
        self.build_status.setWordWrap(True)
        root.addWidget(self.build_status)

        # VIER SPALTEN STATT ELF (Nutzer: "nur die zwei Zahlen, die
        # entscheiden"). Item, Bau-Marge, Gewinn/Stk und ein Bewertungs-
        # Balken wie im Materialien-Tab des Bauplans. Alle uebrigen
        # Kennzahlen (Baukosten, Sell, Gewinn/m3, Tagesvolumen,
        # Volatilitaet, Bestandstage, Gewinn/Tag, ISK/Std) stehen im
        # Zeilen-Tooltip - nichts ist verloren, nur nicht mehr im Weg.
        # + "vs. 90d avg" (emm499): Sell-Preis gegen den 90-Tage-Schnitt der
        # Markthistorie - NEUTRAL, als Scam-Warnlampe (Nutzer: hohe Marge
        # kann Markt-Manipulation sein). Der Balken rueckt auf Spalte 4.
        self.b_table = QTableWidget(0, 5)
        self.b_table.setHorizontalHeaderLabels(
            [t("Item"), t("Build margin"), t("Profit/unit"),
             t("vs. 90d avg"), t("Rating")])
        self.b_table.horizontalHeaderItem(3).setToolTip(
            t("Current sell price vs. the 90-day average of the market "
              "history. Deliberately NOT colored: a price far above the "
              "average can mean market manipulation (scam) rather than "
              "profit. ? = history not loaded yet."))
        self._make_columns_friendly(self.b_table)
        # WENIGER DATENBLATT (Nutzer: "weniger wie ne Excel-Tabelle"): das
        # Zellen-GITTER ist der staerkste Excel-Ausloeser - weg damit; die
        # Zeilen trennt weiterhin die Selektion/Hover-Farbe. Dazu etwas
        # Luft pro Zeile, damit Icons und Bewertungs-Balken atmen.
        self.b_table.setShowGrid(False)
        # KARTEN-GEFUEHL STATT DATENZEILE (Nutzer-Liste "weniger Excel",
        # Punkt 1): grosses Icon als visueller Anker links, kraeftiger
        # Item-Name, mehr Luft je Zeile. Werte aus der Nutzer-Liste
        # (32 px Icon, ~38 px Zeile) - nicht neu erfinden.
        self.b_table.setIconSize(QSize(32, 32))
        self.b_table.verticalHeader().setDefaultSectionSize(38)
        self.b_table.setSortingEnabled(True)
        self.b_table.verticalHeader().setVisible(False)
        self.b_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.b_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.b_table.cellDoubleClicked.connect(self._build_to_chart)
        kopier_menue(self.b_table, self._build_menu)
        root.addWidget(self.b_table, 1)

        # ---- Capital-Schiffe: eigene, klar getrennte Sektion ------------------
        # Carrier/Dread/FAX/Titan/Supercarrier/Freighter haben in Jita fast nie
        # echte Marktorders (Handel läuft über Contracts, oft Allianz-intern) -
        # deshalb NICHT in die normale, nach Marge/ISK-Std sortierte b_table
        # mischen (dort bräuchte jede Zeile einen echten Verkaufspreis, sonst
        # verzerrt eine erfundene "0 ISK Gewinn"-Zeile das Ranking). Stattdessen
        # eine eigene Tabelle, NUR Baukosten (aus SDE-Materialbedarf + Jita-
        # Materialpreisen), klar als "kein Marktpreis" gekennzeichnet.
        cap_inner = QWidget()
        self.b_cap_inner = cap_inner
        cap_v = QVBoxLayout(cap_inner); cap_v.setContentsMargins(0, 4, 0, 0)
        cap_head = QHBoxLayout()
        cap_info = QLabel(t(
            "These ships are practically never traded in Jita via normal market "
            "orders, but via contracts (often alliance-internal, null/lowsec). "
            "\u201eLoad contract prices\u201c looks up public contracts as a reference - "
            "\u00d8 daily volume/volatility do not exist for them (no price history "
            "for contracts in ESI), so you get \u201eActive contracts\u201c/\u201ePrice "
            "range\u201c instead."))
        cap_info.setObjectName("Muted"); cap_info.setWordWrap(True)
        cap_head.addWidget(cap_info, 1)
        cap_srch_lbl = QLabel()
        cap_srch_lbl.setPixmap(icons.pixmap("search", groesse=16))
        cap_head.addWidget(cap_srch_lbl)
        from PySide6.QtWidgets import QCompleter as _QCompleter2
        self.b_cap_search = QComboBox(); self.b_cap_search.setEditable(True)
        self.b_cap_search.setMinimumWidth(180)
        self.b_cap_search.setInsertPolicy(QComboBox.NoInsert)
        self.b_cap_search.lineEdit().setPlaceholderText(t("Ship name \u2026"))
        self.b_cap_search.completer().setCompletionMode(_QCompleter2.PopupCompletion)
        self.b_cap_search.completer().setFilterMode(Qt.MatchContains)
        self.b_cap_search.completer().setCaseSensitivity(Qt.CaseInsensitive)
        self.b_cap_search.editTextChanged.connect(self._apply_cap_filter)
        cap_head.addWidget(self.b_cap_search)
        # dito - gezeichnetes Symbol statt Emoji (Sitzung 16). Dieser Knopf
        # sitzt in derselben Capital-Karte wie b_cap_mode; ein Emoji auf dem
        # einen und ein Symbol auf dem anderen haetten nebeneinander gestanden.
        self.b_cap_btn = QPushButton(t("Estimate capital build cost"))
        self.b_cap_btn.setIcon(icons.icon("satellite"))
        self.b_cap_btn.clicked.connect(self._compute_capital_costs)
        cap_head.addWidget(self.b_cap_btn)
        self.b_cap_contract_btn = QPushButton(
            t("Load contract prices (all of New Eden)"))
        self.b_cap_contract_btn.setIcon(icons.icon("globe"))
        self.b_cap_contract_btn.setToolTip(t(
            "Searches public contracts in ALL regions for capital "
              "sales and derives a reference value per ship type. "
              "Capitals are sold everywhere, not only in the hub – a "
              "scan over a single region yields no price at all for "
              "many types, or just one.\nTAKES LONGER (all of New Eden "
              "instead of one region, several minutes depending on "
              "time of day).\nThe MEDIAN is shown (the middle price): "
              "contract prices regularly have outliers on the high "
              "side that would skew an average. The average is in the "
              "tooltip of the cell next to it.\nPublic offers only – "
              "ESI sees alliance-internal contracts only through a "
              "character with the director or accountant role in that "
              "corp, which this scan does not cover."))
        self.b_cap_contract_btn.clicked.connect(self._load_capital_contract_prices)
        cap_head.addWidget(self.b_cap_contract_btn)
        cap_v.addLayout(cap_head)
        self.b_cap_status = QLabel("")
        self.b_cap_status.setObjectName("Muted"); self.b_cap_status.setWordWrap(True)
        cap_v.addWidget(self.b_cap_status)
        # 4-SPALTEN-SCHEMA wie die Hauptliste (Nutzer-Liste "weniger
        # Excel", Punkt 3 - vorher 11 Spalten). Der Rest steht im
        # Zeilen-Tooltip; Bewertung kommt aus derselben _bau_bewertung.
        self.b_cap_table = QTableWidget(0, 4)
        self.b_cap_table.setHorizontalHeaderLabels(
            [t("Ship"), t("Build cost"), t("Contract reference"), t("Rating")])
        self._make_columns_friendly(self.b_cap_table)
        self.b_cap_table.setShowGrid(False)   # gleiche Optik wie die Liste oben
        self.b_cap_table.setIconSize(QSize(32, 32))
        self.b_cap_table.verticalHeader().setDefaultSectionSize(38)
        self.b_cap_table.setSortingEnabled(True)
        self.b_cap_table.verticalHeader().setVisible(False)
        self.b_cap_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.b_cap_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.b_cap_table.setMinimumHeight(320)
        self.b_cap_table.setMaximumHeight(560)
        kopier_menue(self.b_cap_table, self._build_menu_cap)
        cap_v.addWidget(self.b_cap_table)
        self.b_cap_wrap = self._collapsible(
            t("CAPITAL SHIPS (BUILD COST, NO MARKET PRICE)"), cap_inner,
            expanded=False, header_attr="b_cap_header",
            tip=t("Carrier/Dreadnought/FAX/Titan/Supercarrier/Freighter - trading "
                  "runs via contracts instead of market orders, hence separate from "
                  "the normal profit table above. Does NOT run automatically with the "
                  "normal search - only when expanded or in Capital mode."))
        root.addWidget(self.b_cap_wrap)
        # Erst beim tatsächlichen Aufklappen berechnen (nicht bei jeder normalen
        # "Blaupausen suchen"-Suche mitlaufen lassen - das gehörte hier vorher
        # nicht her und ist jetzt sauber getrennt vom Capital-Modus).
        self.b_cap_header.toggled.connect(self._on_cap_header_toggled)
        # AUSSERHALB des Capital-Modus KOMPLETT unsichtbar (Nutzer: "das
        # gehoert nicht dahin"). Capitals haben ihren eigenen Modus - der
        # Umschalter sitzt oben in der Strategie-Karte; eine zweite,
        # dauerhaft sichtbare Capital-Sektion unter der normalen Liste war
        # Redundanz und Platzfresser. _toggle_capital_mode blendet die
        # Karte beim Einschalten ein.
        self.b_cap_wrap.setVisible(False)

        # Seite „Aktuelle Baupläne“ (gespeicherte Baupläne zum Abarbeiten)
        plans_page = QWidget()
        self._plans_layout = QVBoxLayout(plans_page)
        self._plans_layout.setContentsMargins(14, 8, 14, 8); self._plans_layout.setSpacing(7)
        # Struktur-Fitting-Seite enthält jetzt auch das frühere „Setup“ (Profile + Basiswerte)
        from PySide6.QtWidgets import QScrollArea
        _combined = QWidget()
        _cv = QVBoxLayout(_combined); _cv.setContentsMargins(0, 0, 0, 0); _cv.setSpacing(6)
        _cv.addWidget(setup_page)                        # Profile + BAU-SETUP (oben)
        _cv.addWidget(self._build_structures_page(), 1)  # Strukturen (darunter)
        _struct_scroll = QScrollArea(); _struct_scroll.setWidgetResizable(True)
        _struct_scroll.setFrameShape(QScrollArea.NoFrame); _struct_scroll.setWidget(_combined)
        # Seite „Meine Blueprints“ (ESI-getrackt: welche BPs besitze ich, was ist
        # baubar/profitabel). Wird per Button aktualisiert (ESI-Abruf pro Char).
        bp_page = QWidget()
        self._bp_page_layout = QVBoxLayout(bp_page)
        self._bp_page_layout.setContentsMargins(14, 8, 14, 8)
        self._bp_page_layout.setSpacing(7)
        self._build_my_blueprints_page()
        from PySide6.QtWidgets import QScrollArea
        _combined = QWidget()
        _cv = QVBoxLayout(_combined); _cv.setContentsMargins(0, 0, 0, 0); _cv.setSpacing(6)
        _cv.addWidget(setup_page)                        # Profile + BAU-SETUP (oben)
        _cv.addWidget(self._build_structures_page(), 1)  # Strukturen (darunter)
        _struct_scroll = QScrollArea(); _struct_scroll.setWidgetResizable(True)
        _struct_scroll.setFrameShape(QScrollArea.NoFrame); _struct_scroll.setWidget(_combined)
        # BAU-KALENDER VOLLSTAENDIG ENTFERNT (Nutzer: "wir werden nie einen
        # Kalender einbauen") - Seite, Knopf UND Code (Sitzung 7: 1977 Zeilen,
        # 18 Methoden). Seiten-Indizes sind nachgezogen, "Strukturen" ist 3.
        # VORSICHT bei kuenftigem Aufraeumen: `_cal_fit_top_fns` ist trotz
        # des Namens KEIN Kalender-Code, sondern ein allgemeiner Layout-Helfer.
        self.b_stack.addWidget(scan_page)       # 0 – Scanner
        # MEINE BLUEPRINTS IN EINEN EIGENEN ROLLBEREICH (Nutzer, Sitzung 20:
        # "ich muss immernoch nach rechts scrollen wenn ich die profits sehen
        # will").
        # GEMESSEN: ein QStackedWidget nimmt die MINDESTBREITE der BREITESTEN
        # Seite fuer ALLE. Die Seiten waren
        #   0 Scanner 488 · 1 Meine Blueprints 1861 · 2 Bauplaene 391 ·
        #   3 Strukturen 68
        # Die 16-spaltige Blueprints-Tabelle zwang also auch "Meine
        # Bauplaene" auf 1861 px - daher die waagerechte Bildlaufleiste,
        # obwohl auf dieser Seite viel Luft ist.
        # Ein eigener Rollbereich kappt das, GENAU WIE bei Seite 3 weiter
        # oben: die breite Seite rollt fuer sich, die anderen nicht mehr mit.
        _bp_scroll = QScrollArea(); _bp_scroll.setWidgetResizable(True)
        _bp_scroll.setFrameShape(QScrollArea.NoFrame)
        _bp_scroll.setWidget(bp_page)
        self.b_stack.addWidget(_bp_scroll)      # 1 – Meine Blueprints
        self.b_stack.addWidget(plans_page)      # 2 – Aktuelle Baupläne
        self.b_stack.addWidget(_struct_scroll)  # 3 – Struktur-Fitting (+ Setup)
        self.b_stack.addWidget(self._jobs_seite_bauen())  # 4 – Industry jobs (emm327)
        self.b_stack.addWidget(self._bfs_seite_bauen())   # 5 – Build from stock (emm436)
        self.b_stack.addWidget(self._lager_seite_bauen()) # 6 – Stock locations (emm458)
        # PLAN-KARTEN ERST BEIM ERSTEN ZEIGEN (Nutzer 27.09.2026: "ja bitte
        # mach das"; Start-Messung: der Build-Reiter kostete 1,4 s, fast
        # alles fuer die Karten aller gespeicherten Plaene - dazu starteten
        # sie zwei Hintergrund-Jobs (Schaetzung, ESI-Fertigstatus), die beim
        # Start mitrechneten). Gebaut wird, sobald Seite 2 "My build plans"
        # erscheint (Leiste und Tutorial gehen beide ueber _bau_nav).
        # Jeder andere Aufruf von _reload_saved_plans baut wie bisher sofort.
        # KEIN eigener Seiten-Waechter: _bau_nav(2) baut die Karten ohnehin
        # bei jedem Oeffnen neu, und es ist der einzige Weg auf die Seite
        # (b_stack.setCurrentIndex steht nur dort). Ein zweiter Waechter
        # haette beim ersten Oeffnen doppelt gebaut (Rotprobe fand das).
        self._plan_karten_gebaut = False
        outer.addWidget(self._build_bau_rail())
        # STRUCTURES ZUERST (emm1051, s. `BAU_STARTSEITE`). Ueber `_bau_nav`,
        # damit auch die Leiste die richtige Seite hervorhebt.
        try:
            self._bau_nav(self.BAU_STARTSEITE)
        except Exception:
            pass          # die Startseite darf den Reiter nie kosten

        self.tabs.addTab(w, t("Build"))
        from PySide6.QtCore import QTimer
        if industry.sde_ready():
            QTimer.singleShot(0, self._reload_build_picker)
        QTimer.singleShot(0, self._reload_system_picker)   # Systemnamen für die Suche

    def _fill_invention_tab(self, plan, recipes, names, cards_layout, top_type_id=None,
                            own_bpc_widgets=None):
        """Baut die Invention-Tab-Karten neu: ein Panel pro Item, das über
        Invention entsteht. Datacores sind fix (aus dem Blueprint-Rezept),
        der Decryptor ist wählbar - Erfolgschance/Runs/ME/TE aktualisieren sich
        live (industry.invention_outcome), und der Gesamtbedarf (Versuche/
        Datacores/Kosten) für die aktuelle Bauplan-Menge wird direkt gezeigt.
        Ein Decryptor-Wechsel schreibt in self._bd_opts['inv_decryptor_map']
        und löst self._bd_full_rebuild() aus, damit auch die Kopfzeile
        (Invention-Kosten, Gewinn) sofort den neuen Wert zeigt."""
        import html as _h_sum      # Kurzfassung in der Kopfzeile (Decryptor-Name)

        def _kv_rows(rows):
            """Kompakte Zwei-Spalten-Liste: Beschriftung links (gedaempft),
            Wert rechts. Ersetzt die frueheren Fliesstext-Zeilen, die mit
            Mittelpunkten getrennt ueber die volle Breite liefen und sich
            schlecht ueberfliegen liessen (Nutzer)."""
            _out = ["<table cellspacing='0' cellpadding='0' "
                    "style='font-size:11px;'>"]
            for _lbl, _val, _col in rows:
                _st = f"color:{_col};font-weight:700;" if _col else ""
                _out.append(
                    f"<tr><td style='color:{theme.MUTED}; "
                    f"padding:0 10px 1px 0;'>{_lbl}</td>"
                    f"<td style='{_st}'>{_val}</td></tr>")
            _out.append("</table>")
            return "".join(_out)

        # KOMPLETT LEEREN und danach genau EINEN Stretch ans Ende. Die alte
        # Schleife liess das LETZTE Element stehen - solange das der Stretch
        # war, ging das gut. Seit Struktur/Skills in der Seitenleiste sitzen,
        # standen die Karten aber HINTER dem Stretch (s. insert_at unten), und
        # das letzte Element war die Gesamtzeile: die blieb stehen und bekam
        # bei jedem Rebuild eine zweite dazu ("Invention gesamt" doppelt,
        # Nutzer-Screenshot) - plus eine riesige Luecke, weil der Stretch
        # oberhalb der Karten sass.
        # ZWEITE ABSICHERUNG GEGEN DEN TE-ABSTURZ: me/te/Eigene-BPC sind
        # DIESELBEN Widget-Objekte ueber alle Rebuilds hinweg (sie werden unten
        # nur neu einsortiert). Solange sie noch Kinder einer Karte sind,
        # nimmt deleteLater() der Karte sie MIT ins Grab - danach zeigt der
        # Dialog auf ein totes C++-Objekt und der naechste Klick beendet die
        # App. Bisher ging das nur gut, weil sie weiter unten rechtzeitig neu
        # eingehaengt wurden; jeder Pfad, der das nicht tut (Ausnahme mitten im
        # Aufbau, Endprodukt ohne Karte), war ein Absturz. Deshalb VORHER
        # ausklinken - `setParent(None)` loest sie aus der Karte, ohne sie zu
        # zerstoeren.
        if own_bpc_widgets is not None:
            for _shared in own_bpc_widgets:
                if _shared is not None:
                    _shared.setParent(None)
        while cards_layout.count():
            it = cards_layout.takeAt(0)
            w = it.widget()
            if w:
                w.deleteLater()
        cards_layout.addStretch()
        self._bd_inv_combos = {}          # je Blaupause die Decryptor-Wahl
        self._bd_inv_best_btns = {}       # je Blaupause der Best-Choice-Knopf
        self._bd_inv_t1_copy = {}         # je Blaupause "Copy T1 Original"
        self._bd_inv_karten = {}          # je Blaupause Pfeil/Rumpf/Kurzfassung
        self._bd_inv_own = {}             # je Buendel-Ende: Own-BPC-Haken + ME/TE
        # SEITENLEISTE EBENFALLS LEEREN. Diese Funktion laeuft bei JEDEM
        # Rebuild - ohne das stapeln sich Struktur-Zeile und Skill-Auswahl
        # bei jeder Mengenaenderung erneut untereinander.
        _side_clear = getattr(self, "_bd_inv_side_v", None)
        if _side_clear is not None:
            while _side_clear.count():
                _it = _side_clear.takeAt(0)
                _w = _it.widget()
                if _w:
                    _w.deleteLater()
        if not plan:
            return
        # "EIGENE BPC" = KEINE INVENTION MEHR ZEIGEN (emm706, Nutzer
        # 25.10.2026: "wenn man own BPC's anhackt braucht es keine invention
        # informationen mehr im invention Tab vorallem der regler wo man die
        # invention time einstellen kan und so ist ja dann echt nicht mehr
        # noetig zu sehen, das verwirrt nur").
        # Diese Liste entstand bisher REIN aus den SDE-Daten: alles mit
        # Invention-Rezept bekam eine Karte, ob der Nutzer die Kopie schon
        # besitzt oder nicht. Die RECHNUNG wusste es laengst besser -
        # `industry._inv_cost` liefert bei gesetztem `inv_manual_override`
        # 0 ISK und `_invention_me_pct` liefert None. Decryptor-Wahl,
        # Erfolgschance und Kopien-Regler in der Karte wirkten damit auf
        # KEINEN einzigen Wert des Plans: Bedienelemente ohne Wirkung, die
        # aussahen, als haetten sie welche. Jetzt faellt die Karte weg;
        # ME/TE und der Haken selbst bleiben ueber `_own_bpc_fallback_card`
        # erreichbar (sie ist genau dafuer da), sodass man jederzeit
        # zurueckschalten kann.
        # NUR IM EINZELPLAN (von der Suite gefangen, b118): im BUENDEL sitzt
        # der "Eigene BPC"-Haken je Ende IN dieser Karte (`_bd_inv_own`) -
        # faellt die Karte weg, ist der Haken unerreichbar und man kaeme nie
        # wieder zurueck. Dort greift stattdessen der laengst vorhandene,
        # engere Weg: `_sp_box.hide()` blendet die Kopieranleitung samt
        # Regler aus und laesst die Karte mit Haken und ME/TE stehen
        # (Zeile ~4812). Im Einzelplan haengen Haken und ME/TE dagegen an
        # `own_bpc_widgets`, die `_own_bpc_fallback_card` auffaengt - erst
        # dadurch ist das Entfernen der ganzen Karte hier ueberhaupt sicher.
        # NUR DER ECHTE NUTZER-HAKEN, NICHT JEDER OVERRIDE (Simulation
        # werkzeuge/sim_emm706.py, Szenarien D und E): `inv_manual_override`
        # hat VIER Quellen, und nur eine davon ist der Haken. "Load own
        # BPCs" (main_window.py:8196) setzt den Override fuer JEDES Item mit
        # eigener BPO - auch fuer KOMPONENTEN, ohne dass der Nutzer etwas
        # anhakt. Die erste Fassung fragte nur den Override ab und liess
        # damit Komponenten-Karten verschwinden, fuer die es gar keinen
        # Haken zum Zurueckschalten gibt: `_own_bpc_fallback_card` kennt
        # ausschliesslich das Endprodukt. Deshalb hier `_bd_own_bpc` (der
        # Haken selbst) UND `tid == top_type_id` - der ESI-Automatikfall
        # bleibt unveraendert wie bisher.
        _obc_an = (int(getattr(self, "_bd_type", 0) or 0) != industry.BUENDEL_ID
                   and bool(getattr(self, "_bd_own_bpc", False)))
        items = []
        _obc_weg = []          # (tid, bp_id) - fuer den Hinweis in der Karte
        for tid, runs in (plan.get("build_runs") or {}).items():
            if runs < 1:
                continue
            bp = recipes.product_to_bp.get(tid)
            if not bp:
                continue
            bp_id, activity, _oq = bp
            if activity != industry.MANUFACTURING:
                continue
            # EINE Stelle fuer die Quellen-Wahl (emm826): bei T3 zeigt die
            # Karte die GEWAEHLTE Relic-Qualitaet (Kopfzeile, Runs, Chance),
            # nicht stur die ergiebigste - sonst rechnete der Plan mit der
            # Wahl und der Reiter zeigte eine andere.
            inv = industry.invention_quelle_fuer_bp(
                bp_id, recipes, getattr(self, "_bd_opts", None) or {})
            if not inv:
                continue
            if _obc_an and tid == top_type_id:
                _obc_weg.append((tid, bp_id, runs))
                continue
            items.append((tid, bp_id, runs, inv))

        def _own_bpc_fallback_card():
            """Kleine eigenständige Karte NUR für ME/TE/Eigene-BPC, falls das
            Endprodukt selbst keine Invention braucht (reines T1/BPO) - sonst
            wären diese Felder nirgends mehr zu finden."""
            if own_bpc_widgets is None:
                return
            # KEINE KARTE FUER DAS BUENDEL SELBST (Nutzer 26.09.2026: "das
            # T1-Item soll da nicht angezeigt sein, wirklich nur, was
            # invented werden muss"): die Pseudo-Blaupause (-2) braucht
            # keine Invention, ME/TE je Ende stehen in der Karte
            # "Endprodukte". T1-Enden stehen ohnehin nicht im Tab - nur
            # Items mit Eintrag in invention_for_bpc bekommen eine Karte.
            if top_type_id == industry.BUENDEL_ID:
                return
            _me_sp, _te_sp, _obc_cb, _obc_runs_lbl, _obc_runs_sp = own_bpc_widgets
            fb_card = QFrame(); fb_card.setObjectName("Card")
            fb_v = QVBoxLayout(fb_card)
            fb_v.setContentsMargins(14, 10, 14, 10); fb_v.setSpacing(6)
            fb_title = QLabel(t("\u2699 End product ME/TE ({name})").format(name=names.get(top_type_id, "")))
            fb_title.setStyleSheet(f"color:{theme.CYAN}; font-weight:700;")
            fb_v.addWidget(fb_title)
            # ZWEI VERSCHIEDENE GRUENDE, ZWEI TEXTE (emm706): bis hierher gab
            # es nur den T1/BPO-Fall. Seit "Eigene BPC" die Invention-Karte
            # ausblendet, landet auch ein T2-Item hier - "needs no invention
            # (T1/BPO)" waere dann schlicht falsch.
            # AM HAKEN, NICHT AN DER LISTE (Simulation, Restlueckenbefund):
            # `_obc_weg` ist leer, wenn das Endprodukt gar nicht gebaut wird
            # (voll aus Bestand gedeckt) - der Haken kann trotzdem gesetzt
            # sein. Haengt der Text an der Liste, steht dort dann faelschlich
            # "needs no invention (T1/BPO)" fuer ein T2-Item.
            _obc_hier = next((_e for _e in _obc_weg if _e[0] == top_type_id), None)
            if _obc_an:
                # NEUTRAL FORMULIERT (emm710): "You ticked" war falsch - der
                # Haken setzt sich AUCH VON SELBST, sobald ESI eine eigene
                # Kopie findet (mw_bauplan_fenster.py ~2058, nur am neuen,
                # ungespeicherten Plan). Dem Nutzer zu sagen, er habe etwas
                # angehakt, was das Programm getan hat, ist dieselbe Sorte
                # Falschaussage wie die aus emm707.
                # TEXT PRAEZISIERT (emm716): die Automatik greift nur noch
                # beim Oeffnen aus My Blueprints auf eine eigene Kopie -
                # der Satz sagt jetzt genau das.
                fb_info = QLabel(t(
                    "„Own BPC“ is active for this item, so no invention is "
                    "planned - decryptor, success chance and copies have no "
                    "effect and are hidden. It is ticked automatically when "
                    "you open the plan from My Blueprints on your own copy; "
                    "untick it to plan invention again."))
            else:
                fb_info = QLabel(t("This item needs no invention (T1/BPO) - ME/TE still "
                                   "apply, e.g. if your own blueprint is already researched."))
            fb_info.setObjectName("Muted"); fb_info.setWordWrap(True)
            fb_v.addWidget(fb_info)
            # REICHEN DIE EIGENEN RUNS UEBERHAUPT? (emm706, selbst beim
            # Durchdenken gefunden und dem Nutzer vorab gesagt): die Rechnung
            # setzt die Invention bei "Eigene BPC" auf 0 - AUCH wenn die
            # Kopie fuer die geplante Menge gar nicht reicht. Das ist eine
            # bestehende, bewusste Vereinfachung; ohne Invention-Karte waere
            # hier aber der letzte sichtbare Hinweis darauf verschwunden.
            # Deshalb sagt die Karte es jetzt ausdruecklich, statt dass der
            # Nutzer es erst im Spiel vor dem leeren Hangar merkt.
            if _obc_hier is not None:
                _noetig706 = int(_obc_hier[2] or 0)
                _haben706 = int(getattr(self, "_bd_own_bpc_runs", 0) or 0)
                # (emm1344) KENNT ESI DEINE KOPIEN UND REICHEN SIE NICHT,
                # WIRD DER REST ERFUNDEN - die Zeile sagt dann das, nicht
                # mehr "0 ISK invention cost". Dieselbe Regel wie die
                # Rechnung (`industry.own_bpc_rest_runs`).
                try:
                    _eig1344 = int(self._resolve_inv_owned_runs().get(
                        _obc_hier[1], 0) or 0)
                except Exception:
                    _eig1344 = 0
                _rest1344 = industry.own_bpc_rest_runs(
                    _obc_hier[1], _noetig706,
                    {"inv_manual_override": {_obc_hier[1]: True},
                     "inv_owned_runs": {_obc_hier[1]: _eig1344}})
                if _rest1344 > 0:
                    _warn1344 = QLabel(t(
                        "\u26a0 Your copies cover {haben} run(s), the plan needs {noetig}. The other {rest} run(s) are invented \u2013 datacores and decryptors for them are on the shopping list, and the material is calculated with the weaker ME of copy and invention."
                    ).format(haben=_eig1344, noetig=_noetig706,
                             rest=_rest1344))
                    _warn1344.setStyleSheet(f"color:{theme.AMBER};")
                    _warn1344.setWordWrap(True)
                    fb_v.addWidget(_warn1344)
                elif _haben706 and _noetig706 > _haben706:
                    _warn706 = QLabel(t(
                        "⚠ Your copy covers {haben} run(s), the plan needs "
                        "{noetig}. The missing ones would have to be invented or "
                        "bought - the plan still calculates 0 ISK invention cost "
                        "for them."
                    ).format(haben=_haben706, noetig=_noetig706))
                    _warn706.setStyleSheet(f"color:{theme.AMBER};")
                    _warn706.setWordWrap(True)
                    fb_v.addWidget(_warn706)
            fb_row1 = QHBoxLayout(); fb_row1.setSpacing(6)
            _me_cap = QLabel(t("ME:")); _me_cap.setStyleSheet("font-size:11px;")
            fb_row1.addWidget(_me_cap); fb_row1.addWidget(_me_sp)
            _te_cap = QLabel(t("TE:")); _te_cap.setStyleSheet("font-size:11px;")
            fb_row1.addWidget(_te_cap); fb_row1.addWidget(_te_sp)
            fb_row1.addStretch()
            fb_v.addLayout(fb_row1)
            fb_row2 = QHBoxLayout(); fb_row2.setSpacing(6)
            fb_row2.addWidget(_obc_cb); fb_row2.addWidget(_obc_runs_lbl)
            fb_row2.addWidget(_obc_runs_sp); fb_row2.addStretch()
            fb_v.addLayout(fb_row2)
            cards_layout.insertWidget(0, fb_card)
        if not items:
            empty = QLabel(t("No item in this build plan needs invention (either "
                             "everything is T1/BPO, or invention is switched off in the "
                             "build settings)."))
            empty.setObjectName("Muted"); empty.setWordWrap(True)
            cards_layout.insertWidget(cards_layout.count() - 1, empty)
            _own_bpc_fallback_card()
            return
        need_names = set()
        for _tid, _bp_id, _runs, inv in items:
            t1_bp, _br, _pr, datacores = inv
            need_names.add(t1_bp)
            for d, _q in datacores:
                need_names.add(d)
            # ALLE Relic-Qualitaeten aufloesen (emm826) - die Auswahl-Combo
            # nennt jede Sorte namentlich, nicht nur die gerade gewaehlte.
            for _qe in (getattr(recipes, "invention_quellen", None)
                        or {}).get(_bp_id) or []:
                need_names.add(_qe[0])
        # Decryptor-Namen gleich mit auflösen - die Gesamt-Zeilen (je Karte +
        # Gesamt-Karte) nennen sie namentlich statt "#34201". WICHTIG: über
        # die METHODE self._decryptor_list(), nicht die lokale Variable
        # decryptor_list - die wird erst WEITER UNTEN in dieser Funktion
        # definiert (UnboundLocalError beim Öffnen des Bauplans, Nutzer-
        # Traceback 28.07.).
        try:
            for _nm, _dv in self._decryptor_list():
                if _dv and _dv[4]:
                    need_names.add(_dv[4])
        except Exception:
            pass
        try:
            extra_names = esi.resolve_names(list(need_names))
        except Exception:
            extra_names = {}
        # Struktur für Invention (zugewiesen oder Auto-Wahl) - Warnung, wenn
        # noch gar keine Struktur angelegt ist.
        has_structs = bool(self.settings.get("bau_structures"))
        # emm720: der Invention-Tab zeigt/rechnet fuer den OFFENEN Plan -
        # seine eigene Struktur-Wahl gilt mit (als Parameter durchgereicht).
        inv_struct = self._struct_for_activity(
            "invention",
            override=getattr(self, "_bd_struct_override", None)) \
            if has_structs else None
        assigned_map = self.settings.get("bau_activity_struct", {}) or {}
        struct_lbl = QLabel()
        if not has_structs:
            struct_lbl.setText(t("\u26a0 No structure set up - please add an "
                                 "invention-capable structure in the Structures tab."))
            struct_lbl.setStyleSheet(f"color:{theme.AMBER}; font-weight:700;")
        elif inv_struct:
            # "Auto" heisst in beiden Sprachen gleich und bleibt.
            # emm720: eine Plan-eigene Wahl heisst beim Namen, nicht "Auto".
            if (getattr(self, "_bd_struct_override", None)
                    or {}).get("invention"):
                tag = t("this plan")
            else:
                tag = t("assigned") if assigned_map.get("invention") else "Auto"
            struct_lbl.setText(t("Structure: ") + f"<b>{inv_struct.get('name','?')}</b> "
                               f"({tag})")
            struct_lbl.setStyleSheet(f"color:{theme.MUTED};")
        else:
            struct_lbl.setText(t("\u26a0 Please choose a structure for invention in the "
                                 "Structures tab."))
            struct_lbl.setStyleSheet(f"color:{theme.AMBER}; font-weight:700;")
        # IN DIE SEITENLEISTE (Nutzer). Faellt sie mal weg, landet alles wie
        # frueher oben in der Kartenspalte - kein harter Bruch.
        _side_v = getattr(self, "_bd_inv_side_v", None)
        if _side_v is not None:
            struct_lbl.setWordWrap(True)
            _side_v.addWidget(struct_lbl)
        else:
            cards_layout.insertWidget(0, struct_lbl)

        # Charakter-Wahl für den Skill-Modifier (Encryption+Datacore-Skills):
        # Standard "Bester automatisch" (wie bisher), oder gezielt EINEN der
        # "Für Invention"-markierten Charaktere fixieren - rein für die
        # Erfolgschance-Berechnung, KEINE Job-/Slot-Zuteilung. Auffälliger
        # gestaltet (auf Nutzerwunsch), da das direkt beeinflusst, was als
        # Erfolgschance angezeigt wird.
        # Kein eigener blauer Karten-Stil mehr: in der Seitenleiste sitzt das
        # in der amber Klapp-Karte wie ueberall sonst. Senkrecht statt
        # waagerecht, weil 380px fuer Label + Dropdown + Knopf nebeneinander
        # nicht reichen.
        char_row = QFrame()
        char_row_l = QVBoxLayout(char_row)
        char_row_l.setContentsMargins(0, 0, 0, 0); char_row_l.setSpacing(4)
        # SICHERHEIT DER PLANUNG - einstellbar (Nutzer), Vorgabe 75 %.
        # Sie aendert NICHT die Erfolgschance je Versuch, sondern nur, fuer
        # wieviel Pech Material eingekauft wird: 12 Cerberus bei 33,8 % sind
        # 41 Versuche bei 75 %, aber 47 bei 90 %. Je kleiner die Serie, desto
        # teurer wird jedes Prozent - bei 1 Erfolg sind es 4 gegen 6 Versuche.
        _conf_lbl = QLabel(t("Planned certainty:"))
        _conf_lbl.setObjectName("Muted"); _conf_lbl.setStyleSheet("font-size:11px;")
        char_row_l.addWidget(_conf_lbl)
        _conf_sp = QSpinBox()
        _conf_sp.setRange(50, 99)
        _conf_sp.setSuffix(" %")
        _conf_sp.setValue(int(round(self._bd_inv_confidence() * 100)))
        _conf_sp.setToolTip(t(
            "How likely the planned attempts are really enough.\n"
            "Higher = more attempts, more datacores, more certain to finish - but "
            "more expensive.\nThis does NOT change the success chance per attempt.\n"
            "Also affects \u201eAuto-Decryptor\u201c: at high certainty, "
            "decryptors with a better success chance pay off sooner.\n"
            "Applies to this build plan only; a new one starts again at {pct} %."
        ).format(pct=int(industry.DEFAULT_INVENTION_CONFIDENCE * 100)))

        def _conf_changed(_v):
            self._bd_inv_conf = float(_v) / 100.0
            _cb = getattr(self, "_bd_full_rebuild", None)
            if _cb:
                QTimer.singleShot(0, _cb)   # entprellt wie die anderen Felder
        _conf_sp.valueChanged.connect(_conf_changed)
        char_row_l.addWidget(_conf_sp)

        char_row_lbl = QLabel(t("Skills for success chance of:"))
        char_row_lbl.setObjectName("Muted")
        char_row_lbl.setStyleSheet("font-size:11px;")
        char_row_l.addWidget(char_row_lbl)
        inv_char_combo = QComboBox()
        inv_char_combo.addItem(t("\u2014 Automatic: weakest Inv character \u2014"), 0)
        inv_char_combo.setToolTip(t(
            "Automatic: the run planner spreads the invention jobs over ALL "
            "characters with the Inv tick, so the plan calculates with the "
            "weakest of them \u2013 otherwise you end up with too few T2 "
            "copies. Pick one character here if only that one invents, or "
            "untick Inv for badly skilled characters."))
        _char_names_map = {c["character_id"]: (c.get("character_name") or c.get("name")
                                                or str(c["character_id"]))
                           for c in store.list_characters()}
        for cid in (self.settings.get("bau_invention_chars", []) or []):
            icon = self._character_icon(cid, size=24)
            name = _char_names_map.get(cid, str(cid))
            if icon:
                inv_char_combo.addItem(icon, name, cid)
            else:
                inv_char_combo.addItem(name, cid)
        inv_char_combo.setMinimumWidth(240)
        inv_char_combo.setStyleSheet("font-size:13px; font-weight:700; padding:4px 8px;")
        self._combo_select(inv_char_combo, getattr(self, "_bd_invention_char", 0) or 0)

        def _on_inv_char_change(_i, combo=inv_char_combo):
            self._bd_invention_char = combo.currentData() or 0
            cb = getattr(self, "_bd_full_rebuild", None)
            if cb:
                cb()
        inv_char_combo.currentIndexChanged.connect(_on_inv_char_change)
        ohne_mausrad(inv_char_combo)
        char_row_l.addWidget(inv_char_combo)
        # Der einzelne Lade-Knopf wurde entfernt (Übersichtlichkeit) - "🛰 Alles
        # aus ESI laden" oben im Dialog deckt das jetzt mit ab. Nur der
        # Zurücksetzen-Knopf bleibt hier.
        esi_undo_btn = QPushButton("\u21ba " + t("Reset"))
        esi_undo_btn.setIcon(icons.icon("refresh"))
        esi_undo_btn.setStyleSheet("font-size:11px; padding:4px 10px;")
        esi_undo_btn.setVisible(bool(getattr(self, "_bd_owned_bpc_by_id", None)))
        char_row_l.addWidget(esi_undo_btn)
        esi_undo_btn.clicked.connect(lambda: self._undo_all_invention_bpc_esi(esi_undo_btn))
        if _side_v is not None:
            _side_v.addWidget(char_row)
        else:
            cards_layout.insertWidget(1, char_row)

        decryptor_list = self._decryptor_list()
        adj_prices = (getattr(self, "_bd_opts", None) or {}).get("adjusted_prices", {}) or {}
        total_box = QLabel(); total_box.setStyleSheet(
            f"color:{theme.AMBER}; font-weight:800; font-size:15px;")
        self._bd_inv_total_box = total_box      # b-Suite
        _card_costs = {}
        # bp_id -> {datacores:[(id,qty)], decryptor_id, decryptor_qty,
        #           relic_id, relic_qty (emm828, T3)}
        self._bd_invention_needs = {}
        # Welche Items entstehen per INVENTION? Ihre Blaupausen sind
        # erfundene BPCs - die kopiert man NICHT (Nutzer-Fund, Sitzung 8:
        # bei Rigs braucht das T2 kein T1-Modul, die Endprodukt-"Blueprints"
        # im Runplaner sind die Invention-Ergebnisse).
        self._bd_invention_targets = set()

        def _dv_label(nm, v):
            """Decryptor-Name + Boni fürs Dropdown, z.B. 'Parity (+50% success,
            +3 Runs, ME+1%, TE-2%)' - damit man die Wahl sieht, ohne extra
            nachzuschlagen. Die Boni laufen durch t(), der Name ist ein
            EVE-Eigenname und bleibt."""
            pm, rm, me, te, tid = v
            if tid is None:
                return dec_anzeige(nm)
            bits = []
            if abs(pm - 1.0) > 1e-9:
                # "% Erfolg" stand hier bis Sitzung 22 als nackter f-String und
                # KEIN Scanner sah es: de_scan folgt `addItem(_dv_label(...))`
                # nicht in den Helfer hinein, und "Erfolg" stand in keiner
                # Wortliste. Dafuer gibt es jetzt de_scan5.
                bits.append(t("{v}% success").format(
                    v=f"{'+' if pm >= 1 else ''}{(pm - 1) * 100:.0f}"))
            if rm:
                bits.append(f"{'+' if rm >= 0 else ''}{rm} Runs")
            if me:
                bits.append(f"ME{'+' if me >= 0 else ''}{me}%")
            if te:
                bits.append(f"TE{'+' if te >= 0 else ''}{te}%")
            return f"{nm}  ({', '.join(bits)})" if bits else nm

        def _update_total():
            # Die Summe enthaelt seit Sitzung 9 auch die Jobgebuehren fuer
            # Kopieren und Invention (Formel in industry.science_job_fee,
            # EVE-Ref-verifiziert). Der Klammer-Zusatz dazu ist auf
            # NUTZER-ANSAGE wieder RAUS ("die Info stoert und ist
            # selbsterklaerend") - die Zeile ist ohnehin lang. Nicht
            # erneut anbieten.
            txt = (t("Invention total (all items): ")
                   + isk(sum(_card_costs.values())))
            dc, dcy, rel, att = self._aggregate_invention_needs(
                getattr(self, "_bd_invention_needs", None))
            if att:
                stock = (getattr(self, "_bd_opts", None) or {}).get("stock") or {}
                bits = []
                # RELICS ZUERST (emm828): bei T3 ist das verbrauchte Relic
                # der groesste Posten - es fehlte in dieser Zeile ganz.
                for _grp in (rel, dc, dcy):
                    for tid, q in sorted(_grp.items(), key=lambda kv: -kv[1]):
                        have = int(stock.get(tid, 0) or 0)
                        bits.append(f"{q}\u00d7 {extra_names.get(tid, f'#{tid}')}"
                                    + (t(" ({n} in the hangar)").format(n=min(have, q))
                                       if have else ""))
                if bits:
                    txt += (t("  \u00b7  {n} attempts in total \u2192 ").format(n=att)
                            + " \u00b7 ".join(bits))
            # KOPIEN FUERS BAUEN (Nutzer, Sitzung 8): "Zusaetzlich brauche
            # ich ja noch T1-Kopien, um genuegend T1 bauen zu koennen wie im
            # Runplaner angegeben - 3 Blueprint-Copys mit jeweils 28 Runs,
            # damit alle 3 Charaktere gleichzeitig bauen koennen."
            # Eine Blaupause traegt EINEN Job: wer 9 Jobs parallel fahren
            # will, braucht 9 Blaupausen desselben Items. Der Runplaner
            # zeigte die Aufteilung, sagte aber nie, dass es KOPIEN sind.
            try:
                _zut = getattr(self, "_bd_last_assignments", None) or []
                _kop = industry.kopien_fuers_bauen(
                    _zut,
                    ohne_tids=getattr(self, "_bd_invention_targets", set()))
                if _kop:
                    _z = []
                    for _e in _kop[:6]:
                        _g = " / ".join(f"{_n}\u00d7{_r}"
                                        for _r, _n in _e["gruppen"])
                        _z.append(t("{name}: <b>{k}</b> copies ({j} jobs \u2013 {g} "
                                    "runs)").format(name=_e["name"], k=_e["kopien"],
                                                    j=_e["blaupausen"], g=_g))
                    _mehr = (t(" \u00b7 +{n} more").format(n=len(_kop) - 6)
                             if len(_kop) > 6 else "")
                    txt += (f'<br><span style="color:{theme.CYAN};">'
                            + t("Copy first for building (1 blueprint = 1 "
                                "simultaneous job, the original covers one of them): ")
                            + '</span>' + " \u00b7 ".join(_z) + _mehr)
            except Exception:
                pass          # Zusatzinfo darf den Tab nie blockieren
            total_box.setText(txt)
        # 0, nicht mehr 2: struct_lbl und char_row sitzen jetzt in der
        # Seitenleiste, die Kartenspalte beginnt also bei 0. Mit 2 landete
        # alles hinter dem Stretch.
        insert_at = 0
        self._bd_inv_rang = {}            # je Blaupause: Rang-Funktion fuer "Best Decryptor for all"
        self._bd_inv_dc = {}              # je Blaupause: Datacore-Zeilen (emm1035)
        # EINMAL OBEN STATT JE KARTE (Nutzer 26.09.2026: "Buy-Haken nur
        # einmal oben"). "Buy datacores/decryptors" sind globale Einstellungen
        # (ein Haken gilt fuer alle Karten), und die freien Science-Slots sind
        # DIESELBEN fuer jede Invention - beides stand bisher in jeder Karte.
        self._bd_inv_split_w = {}         # je Blaupause Regler/Anzeige/Fuellung
        _mem_sp = getattr(self, "_bd_inv_split", None)
        if not isinstance(_mem_sp, dict):
            # Alte Form (kopien, slots) aus einer frueheren Fassung: die
            # Slot-Zahl uebernehmen, die Kopienzahl galt fuer KEINE bestimmte
            # Karte (sie hing an der letzten) - verwerfen.
            if isinstance(_mem_sp, (tuple, list)) and len(_mem_sp) == 2:
                self._bd_inv_slots = int(_mem_sp[1] or 10)
            self._bd_inv_split = {}
        if items:
            _top = QFrame(); _top.setObjectName("Card")
            _tl = QHBoxLayout(_top)
            _tl.setContentsMargins(12, 6, 12, 6); _tl.setSpacing(12)
            # "Buy datacores/decryptors" stehen seit 26.09.2026 (Nutzer) in der
            # Seitenleiste, Karte "Buy or not?" ganz oben (mw_bauplan_fenster).
            # LINKS, NICHT RECHTS (Nutzer-Bild 28.11.2026, "wo?"): die Zeile
            # war leer - das Feld sass rechts aussen und lag hinter der
            # Seitenleiste, weil die Karten breiter sind als der sichtbare
            # Bereich. Links ist es immer zu sehen.
            _tl.addWidget(QLabel(t("Free science slots:")))
            self._inv_slots = QSpinBox()
            # BIS 100 (Nutzer 28.11.2026: "ich kann nicht ueber 10 slots hinaus
            # ... ich habe ja soviele charaktere. man sollte die moeglichen
            # Slots auf 50 erweitern koennen"). Der Regler je Karte reicht
            # bis zu DIESEM Feld (Vorgabe 10); mit vielen Charakteren sind
            # mehr als 30 Science-Slots normal.
            self._inv_slots.setRange(1, 100)
            self._inv_slots.setValue(int(getattr(self, "_bd_inv_slots", 10) or 10))
            self._inv_slots.setToolTip(t(
                "Your simultaneously usable science slots (in game at the bottom "
                "left of the industry window, e.g. \u201eScience jobs 4/10\u201c). "
                "Limits how many copies can really work in parallel."))
            ohne_mausrad(self._inv_slots)
            _tl.addWidget(self._inv_slots)
            _tl.addStretch()

            def _slots_neu(v):
                self._bd_inv_slots = int(v)
                for _sw in (getattr(self, "_bd_inv_split_w", None) or {}).values():
                    try:
                        # Den rechten Anschlag setzt die Fuellung (EINE Stelle:
                        # min(freie Slots, Versuche)).
                        if _sw.get("fill"):
                            _sw["fill"]()
                    except Exception:
                        pass       # Anzeige darf den Bauplan nie blockieren
            self._inv_slots.valueChanged.connect(_slots_neu)
            cards_layout.insertWidget(insert_at, _top)
            self._bd_inv_top = _top          # b-Suite
            insert_at += 1
        # (emm1353) ALTER EINGEFRORENER PLAN OHNE MERKER: der Skill-Faktor
        # je Blaupause wird aus den Mengen des Schnappschusses
        # zurueckgerechnet (s. `_inv_faktor_aus_schnappschuss`). Leer =
        # nicht eingefroren, Merker vorhanden oder nicht eindeutig.
        self._bd_inv_rek1353 = {}
        _fz1353 = getattr(self, "_bd_frozen", None)
        if (isinstance(_fz1353, dict) and _fz1353.get("plan_snapshot")
                and not isinstance(_fz1353.get("inv_skill_mod"), dict)):
            try:
                self._bd_inv_rek1353 = self._inv_faktor_aus_schnappschuss(
                    _fz1353, items, recipes) or {}
            except Exception as _e1353:
                self._bd_inv_rek1353 = {}
                self._log_exception("Invention: frozen attempts",
                                    str(_e1353))
        for tid, bp_id, runs_needed, inv in items:
            self._bd_invention_targets.add(tid)
            t1_bp, base_runs, base_prob_sde, datacores = inv
            # Offizielle Formel: SkillModifier = 1 + Encryption/40 +
            # (Datacore1+Datacore2)/30, VOR dem Decryptor-Modifikator auf die
            # Basis-Erfolgschance angewandt. Ohne passende Charakter-/SDE-
            # Daten bleibt der Modifier bei 1.0 (reiner SDE-Basiswert, wie
            # bisher) - kein Raten.
            _skill_mod, _skill_char = self._bau_invention_skill_modifier_with_char(t1_bp)
            # EINGEFRORENER PLAN: DER GEMERKTE FAKTOR GILT (emm1338, Nutzer
            # 10.12.2026: "ich habe ... zu wenig Symmetry Decryptoren im
            # Hangar, aber dabei hatte ich doch einst alles gekauft?").
            # GEMESSEN: die eingefrorene Einkaufsliste kaufte 487, diese
            # Karte (und mit ihr Run planner und Kopieranleitung) rechnete
            # Wochen spaeter mit den HEUTIGEN Inv-Haken 614 Versuche - der
            # Plan stand fest, seine Erfolgschance nicht. Jetzt merkt das
            # Einfrieren den Faktor je Blaupause; solange eingefroren,
            # rechnet die Karte damit. Alte Plaene ohne den Merker rechnen
            # wie bisher mit dem heutigen Stand.
            from .mw_helpers import inv_skill_mod_fest as _ismf1338
            _fest1338 = _ismf1338(getattr(self, "_bd_frozen", None), bp_id)
            if _fest1338 is None:                       # emm1353
                try:
                    _fest1338 = self._bd_inv_rek1353.get(int(bp_id))
                except (TypeError, ValueError):
                    _fest1338 = None
            if _fest1338 is not None:
                _skill_mod, _skill_char = _fest1338, t("frozen plan")
            base_prob = min(1.0, base_prob_sde * _skill_mod)
            card = QFrame(); card.setObjectName("Card")
            outer = QVBoxLayout(card); outer.setContentsMargins(14, 10, 14, 10)
            outer.setSpacing(6)
            # ZUKLAPPBARE KARTE (Nutzer 26.09.2026: "alle Eintraege der
            # verschiedenen erforschbaren T2-Copys kompakter und
            # uebersichtlicher, es verbraucht zu viel Platz"). Die Kopfzeile
            # bleibt immer stehen und traegt rechts die Kurzfassung
            # (Decryptor · Versuche · Invention-Kosten, `sum_lbl`, gefuellt
            # in _recompute); alles andere liegt in `_body` und klappt mit
            # dem Pfeil weg. Zustand je Blaupause in `bau_inv_zu` (Liste der
            # zugeklappten Blaupausen-IDs, Standard OFFEN - wie `bau_multi_zu`).
            head_row = QHBoxLayout(); head_row.setSpacing(6)
            _pf = QPushButton()
            _pf.setCheckable(True)
            _pf.setFixedWidth(26)
            _pf.setFlat(True)
            _pf.setToolTip(t("Show or hide the details of this invention"))
            head_row.addWidget(_pf)
            head = QLabel(f"{self._icon_html(t1_bp, size=22, kind='bp')}\u2699 "
                         f"{extra_names.get(t1_bp, f'#{t1_bp}')}")
            head.setStyleSheet(f"color:{theme.CYAN}; font-size:15px; font-weight:700;")
            head_row.addWidget(head)
            head_row.addStretch()
            sum_lbl = QLabel("")
            sum_lbl.setObjectName("Muted")
            sum_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
            head_row.addWidget(sum_lbl)
            outer.addLayout(head_row)
            _body = QWidget()
            body = QVBoxLayout(_body); body.setContentsMargins(0, 0, 0, 0)
            body.setSpacing(6)
            outer.addWidget(_body)
            self._bd_inv_karten = getattr(self, "_bd_inv_karten", None) or {}
            self._bd_inv_karten[int(bp_id)] = {"pfeil": _pf, "body": _body,
                                               "kurz": sum_lbl}   # b-Suite

            def _klapp(_on, _b=_body, _btn=_pf, _bp=int(bp_id)):
                _b.setVisible(bool(_on))
                icons.klapp_setzen(_btn, _on)
                try:
                    _zu = [int(x) for x in (self.settings.get("bau_inv_zu") or [])]
                except (TypeError, ValueError):
                    _zu = []
                _zu = [x for x in _zu if x != _bp]
                if not _on:
                    _zu.append(_bp)
                if _zu != list(self.settings.get("bau_inv_zu") or []):
                    self.settings["bau_inv_zu"] = _zu
                    from .. import config as _cfg_k
                    _cfg_k.save_settings(self.settings)
            _pf.toggled.connect(_klapp)
            try:
                _offen0 = int(bp_id) not in [int(x) for x in
                                             (self.settings.get("bau_inv_zu") or [])]
            except (TypeError, ValueError):
                _offen0 = True
            _pf.setChecked(_offen0)
            _klapp(_offen0)          # Symbol und Sichtbarkeit auch ohne Wechsel

            # DATACORES UND SKILL-BONUS IN EINER ZEILE (Nutzer 26.09.2026,
            # kompakter). Vorher: gruenes Band ueber die ganze Breite plus
            # zwei zweizeilige Datacore-Bloecke mit 32-px-Symbolen. Jetzt:
            # "[Symbol] Name x8 · [Symbol] Name x8 · Skills x1.392 Name".
            # Der lange Erklaertext bleibt als Tooltip erhalten.
            _via_txt = (t("pinned") if getattr(self, "_bd_invention_char", 0)
                       else t("weakest character marked \u201eFor invention\u201c "
                              "that may start this job \u2013 the jobs are "
                              "spread over them"))
            if _fest1338 is not None:
                _via_txt = t("as it was when the plan was frozen \u2013 the "
                             "purchase list was built with it")
            import html as _h_sk
            if _skill_mod > 1.0 + 1e-9:
                # DER CHARAKTERNAME IST DIE WICHTIGSTE INFORMATION (Nutzer:
                # "welcher Charakter den besten Skillbonus hat, sollte farblich
                # hervorgehoben werden") - amber und fett; `html.escape`, weil
                # EVE-Namen & enthalten duerfen.
                _skill_lbl = QLabel(
                    f'<span style="color:{theme.GREEN}; font-weight:700;">'
                    + t("Skills \u00d7{mod}").format(mod=f"{_skill_mod:.3f}")
                    + f'</span> <span style="color:{theme.AMBER}; font-weight:800;">'
                    f'{_h_sk.escape(str(_skill_char))}</span>')
                _skill_lbl.setToolTip(t(
                    "<b>Skill bonus active: \u00d7{mod}</b> on the base success "
                    "chance \u2013 skills of <span style='color:{color}; font-size:15px; "
                    "font-weight:800;'>{name}</span> ({via})"
                ).format(mod=f"{_skill_mod:.3f}", color=theme.AMBER,
                         name=_h_sk.escape(str(_skill_char)), via=_via_txt))
            else:
                _skill_lbl = QLabel(
                    f'<span style="color:{theme.AMBER}; font-weight:700;">'
                    + t("\u26A0 No skill bonus") + '</span>')
                _skill_lbl.setToolTip(t(
                    "\u26A0 <b>No skill bonus included</b> (base SDE value) - mark a "
                    "character as \u201eFor invention\u201c in the build characters tab "
                    "+ \u201eLoad job slots\u201c for the real, higher success chance.")
                    + (("<br>" + t(
                        "The weakest character with the Inv tick decides: "
                        "<b>{name}</b> has no usable invention skills for this "
                        "blueprint (or they are not loaded). Untick Inv for this "
                        "character or load the job slots.").format(
                            name=_h_sk.escape(str(_skill_char))))
                       if _skill_char and _fest1338 is None else ""))
            _skill_lbl.setStyleSheet("font-size:13px;")

            # Ingame-Layout nachgebaut: LINKS Input (Datacores + Decryptor mit
            # Icons, wie die zwei Slots + der Decryptor-Slot im Spiel), Pfeil,
            # RECHTS Outcome (Ziel-Icon + Erfolgschance/ME/TE/Runs als Balken-
            # artige Zeilen, wie das "OUTCOME"-Panel im Ingame-Fenster).
            row = QHBoxLayout(); row.setSpacing(14)
            left = QVBoxLayout(); left.setSpacing(4)
            dc_row = QHBoxLayout(); dc_row.setSpacing(6)
            dc_lbls1035 = []          # (Label, Kurzname, Menge je Versuch)
            for d, q in datacores:
                dc_row.addWidget(self._icon_label(d, size=20))
                _dc_name = extra_names.get(d, f'#{d}')
                # "Datacore - " steht im Namen jedes Datacores; das Symbol
                # sagt es schon. Voller Name im Tooltip (so heisst er im Spiel
                # und auf der Einkaufsliste).
                # de_scan6: aus  (Item-Name-Praefix aus der SDE, kein Anzeigetext)
                _dc_kurz = _dc_name[11:] if _dc_name.startswith("Datacore - ") else _dc_name
                # de_scan6: an
                dc_lbl = QLabel(f"{_dc_kurz} <b>\u00d7{q}</b>")
                dc_lbl.setStyleSheet("font-size:11px;")
                dc_lbl.setToolTip(_dc_name + " \u2013 " + t("\u00d7{n} per attempt").format(n=q)
                                  + ("\n" + t("Needed for copying the T1 original "
                                               "(one copy run per attempt).")
                                     if d in {int(_m) for _m, _ in (getattr(
                                         recipes, "invention_copy_mats", {}) or {}).get(bp_id, [])}
                                     else ""))
                dc_row.addWidget(dc_lbl)
                dc_lbls1035.append((dc_lbl, _dc_kurz, int(q)))
                self._bd_inv_dc = getattr(self, "_bd_inv_dc", None) or {}
                self._bd_inv_dc[int(bp_id)] = dc_lbls1035      # b-Suite
                _dc_sep = QLabel("\u00b7"); _dc_sep.setObjectName("Muted")
                dc_row.addWidget(_dc_sep)
            dc_row.addWidget(_skill_lbl)
            dc_row.addStretch()
            left.addLayout(dc_row)
            # RELIC-QUALITAET WAEHLBAR (emm826, Nutzer: "ja das sollten wir
            # machen"): T3-BPCs (Hulls UND Subsysteme) entstehen aus drei
            # Relic-Sorten - GEMESSEN in der SDE: Intact 20 Runs/26 %,
            # Malfunctioning 10/21 %, Wrecked 3/14 %, gleiche Datacores.
            # Standard ist die ergiebigste (invention_quellen[0]); die Wahl
            # schreibt self._bd_relic_map + opts["inv_relic_map"] und wird im
            # Plan gespeichert ("relic_map") - exakt das Decryptor-Muster.
            # Bei T2 (eine Quelle) erscheint die Zeile nicht.
            _quellen826 = (getattr(recipes, "invention_quellen", None)
                           or {}).get(int(bp_id)) or []
            if len(_quellen826) > 1:
                rel_row = QHBoxLayout(); rel_row.setSpacing(6)
                rel_combo = QComboBox()
                for _q826 in _quellen826:
                    _qt, _qr, _qp, _qm = _q826
                    rel_combo.addItem(
                        t("{name} – {runs} runs · {prob} % base chance")
                        .format(name=extra_names.get(_qt, f"#{_qt}"),
                                runs=int(_qr), prob=f"{float(_qp) * 100:.0f}"),
                        int(_qt))
                _ri = rel_combo.findData(int(t1_bp))
                if _ri >= 0:
                    rel_combo.setCurrentIndex(_ri)
                rel_combo.setToolTip(t(
                    "Relic quality for this invention. One relic is CONSUMED "
                    "per attempt and is on the shopping list. Default is the "
                    "highest-yield quality (runs × chance) – compare "
                    "relic market prices before switching."))
                ohne_mausrad(rel_combo)
                rel_row.addWidget(rel_combo, 1)
                left.addLayout(rel_row)
                self._bd_inv_relic_combos = getattr(
                    self, "_bd_inv_relic_combos", None) or {}
                self._bd_inv_relic_combos[int(bp_id)] = rel_combo   # b-Suite

                def _rel_change(_i, _bp=int(bp_id), _c=rel_combo):
                    _rt = _c.currentData()
                    if _rt is None:
                        return
                    self._bd_relic_map = getattr(self, "_bd_relic_map", None) or {}
                    self._bd_relic_map[_bp] = int(_rt)
                    self._bd_opts.setdefault("inv_relic_map", {})[_bp] = int(_rt)
                    # Selbst gewaehlt -> die Automatik (emm830) laesst sie stehen.
                    self._bd_relic_bestaetigt = set(
                        getattr(self, "_bd_relic_bestaetigt", None) or ())
                    self._bd_relic_bestaetigt.add(_bp)
                    # Voller Rebuild wie beim Decryptor-Wechsel: Runs/Chance/
                    # Kosten der Karte UND die Kopfzeile haengen an der Quelle.
                    cb = getattr(self, "_bd_full_rebuild", None)
                    if cb:
                        cb()
                rel_combo.currentIndexChanged.connect(_rel_change)
            dec_row = QHBoxLayout(); dec_row.setSpacing(6)
            dec_icon_lbl = QLabel(); dec_icon_lbl.setFixedSize(32, 32)
            dec_row.addWidget(dec_icon_lbl)
            combo = QComboBox()
            for nm, v in decryptor_list:
                combo.addItem(_dv_label(nm, v), nm)
            self._combo_select(combo, self._bd_decryptor_map.get(bp_id, KEIN_DECRYPTOR))
            # NUR PER KLICK (Nutzer 26.09.2026): das Mausrad ueber dem
            # Dropdown scrollt den Reiter, statt den Decryptor zu wechseln
            # und damit eine Rechnung auszuloesen. Gilt fuer alle Bedien-
            # elemente dieses Reiters (Combo, Spinner, Regler) - `ohne_mausrad`.
            ohne_mausrad(combo)
            dec_row.addWidget(combo, 1)
            left.addLayout(dec_row)
            # Die Zeile "Total for n attempts: ..." ist seit 26.09.2026 weg
            # (Nutzer: "diese Zusammenfassung sieht man auch so"). Die Summe
            # steht unten im Reiter ("Invention total (all items)").
            # WARNUNG OHNE DECRYPTOR (Nutzer 26.09.2026: "vielleicht irgendwo eine
            # Warnung, wenn man noch keinen Decryptor gewaehlt hat oder noch keine
            # eigene BPC ME/TE eingegeben - das ist wichtig beim Bauen von T2").
            # Gefuellt in _recompute (kennt Wahl und Own-BPC-Zustand).
            dec_warn_lbl = QLabel("")
            dec_warn_lbl.setWordWrap(True)
            dec_warn_lbl.setStyleSheet(f"color:{theme.AMBER}; font-weight:700;")
            left.addWidget(dec_warn_lbl)
            dec_warn_lbl.hide()
            # BESITZT ER DAS T1-ORIGINAL UEBERHAUPT? (emm512, Nutzer-Befund vom
            # Sitzungsanfang: "Bauplan hatte mir angezeigt ich haette blueprint
            # originale zum kopieren ... Aber im Hangar hatte ich nur T1 Copys
            # liegen keine T1 Originale"). Die Kopieranleitung sagt "Copy your
            # T1 original like this" - ohne je zu pruefen, ob es das Original
            # gibt. Gefuellt in _recompute ueber `t1_original_lage`.
            t1_warn_lbl = QLabel("")
            t1_warn_lbl.setWordWrap(True)
            left.addWidget(t1_warn_lbl)
            t1_warn_lbl.hide()
            self._bd_inv_t1_warn = getattr(self, "_bd_inv_t1_warn", None) or {}
            self._bd_inv_t1_warn[int(bp_id)] = t1_warn_lbl     # b-Suite
            # "COPY DECRYPTOR" STATT "BEST DECRYPTOR" (emm329, Nutzer 02.10.2026:
            # "der Knopf soll Copy Decryptor heissen, dieselbe Groesse wie Copy
            # T1 und den oben gewaehlten Decryptor-Namen ins Clipboard legen; ist
            # kein Decryptor gewaehlt, kann man ihn nicht druecken"). Das
            # Waehlen des besten macht jetzt nur noch "Auto-Decryptor" in der
            # Seitenleiste (`_inv_alle_besten`, rechnet weiter ueber
            # `_bd_inv_rang`). Name `best_btn`/`_bd_inv_best_btns` bleibt.
            best_btn = QPushButton(t("Copy Decryptor"))
            best_btn.setCursor(Qt.PointingHandCursor)
            # KOMPAKT, LINKS, GEFUELLT (Nutzer 26.09.2026: "der Best-Choice-
            # Knopf ist so bloed ueber das ganze Fenster gezogen, dass man ihn
            # gar nicht sieht. Kompakter links ueber dem Blueprint-Namen,
            # ersichtlicher"). Vorher: nur Rahmen, ueber die volle Breite der
            # Spalte gestreckt - ein amberner Strich mit Text in der Mitte.
            # Jetzt: amberne FLAECHE mit dunkler Schrift (wie das Reservierungs-
            # Schloss "an"), in einer Zeile mit Stretch, damit er so breit ist
            # wie sein Text; die Zeile sitzt direkt ueber dem Ergebnis-Block
            # (Blaupausen-Name), s. u. `_best_row`. Rahmen in Ruhe und Hover
            # gleich stark, sonst springt das Layout.
            # SEIT 26.09.2026 WIE "CREATE SHOPPING LIST" (Nutzer: "Best
            # Decryptor optisch anpassen - Hintergrund normale Tool-Farbe,
            # nur Umrandung und Text Amber"). Kompakt und links bleibt.
            best_btn.setMinimumHeight(24)
            best_btn.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
            best_btn.setStyleSheet(theme.kopier_knopf_stil())
            _best_row = QHBoxLayout(); _best_row.setSpacing(6)
            _best_row.addWidget(best_btn); _best_row.addStretch()
            self._bd_inv_best_btns = getattr(self, "_bd_inv_best_btns", None) or {}
            self._bd_inv_best_btns[int(bp_id)] = best_btn   # b-Suite
            # Die zwei Einkaufs-Haken stehen seit 26.09.2026 EINMAL oben im
            # Reiter (s. `_top`), nicht mehr in jeder Karte.
            # "ATTEMPTS MANUALLY" IST SEIT 26.09.2026 WEG (Nutzer: "nehmen wir
            # raus, ist nur verwirrend"). Die Versuchszahl kommt immer aus der
            # Sicherheit unter "Invention settings" (Standard 75 %); eigene
            # T2-Kopien im Hangar zieht die Rechnung selbst ab. Alte gespeicherte
            # Handwerte wirken nicht mehr (`_resolve_inv_manual_attempts`).
            # EINSPALTIG (Nutzer: "Flycatcher-Blueprint nach links nehmen,
            # unter Datacores und Decryptor-Dropdown"). Vorher lag das Ergebnis
            # RECHTS neben der Eingabe, mit einem Pfeil dazwischen - das war
            # dem Ingame-Fenster nachgebaut, passte aber nicht zu den anderen
            # Tabs, die ihren Inhalt links stapeln und rechts eine Seitenleiste
            # haben. Jetzt: Datacores -> Decryptor -> Ergebnis untereinander.
            # Der Pfeil entfaellt; die Reihenfolge von oben nach unten sagt
            # dasselbe.
            row.addLayout(left, 1)

            right = QHBoxLayout(); right.setSpacing(10)
            out_icon_lbl = self._icon_label(bp_id, size=48, kind="bp")
            right.addWidget(out_icon_lbl)
            # "COPY T1 ORIGINAL" NEBEN DEM BILD (Nutzer 01.10.2026: "einen
            # amber umrahmten Button 'Copy T1 Original' damit ich den
            # Blueprint kopieren und ingame ins Industriefenster einfuegen
            # kann um das T1 zu bearbeiten - selber Kopier-Button wie im
            # Runplaner"). Kopiert den Namen des T1-ORIGINALS (Kopf der
            # Karte), nicht den des T2-Ergebnisses daneben: kopiert und
            # erfunden wird ingame vom T1. Gleicher Rahmen und gleicher
            # Kopierweg (`_copy_bp_name_value`) wie die Runplaner-Knoepfe.
            _t1_nm = str(extra_names.get(t1_bp) or "").strip()
            if _t1_nm and not _t1_nm.startswith("#"):
                _t1_copy = QPushButton(t("Copy T1 Blueprint"))
                _t1_copy.setCursor(Qt.PointingHandCursor)
                _t1_copy.setMinimumHeight(24)
                _t1_copy.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
                _t1_copy.setToolTip(t("Click copies the blueprint name:") + f"\n{_t1_nm}")
                _t1_copy.setStyleSheet(theme.kopier_knopf_stil())
                _t1_copy.clicked.connect(
                    lambda _c=False, _nm=_t1_nm: self._copy_bp_name_value(_nm))
                right.addWidget(_t1_copy, 0, Qt.AlignVCenter)
                self._bd_inv_t1_copy = getattr(self, "_bd_inv_t1_copy", None) or {}
                self._bd_inv_t1_copy[int(bp_id)] = _t1_copy   # b-Suite
            out_col = QVBoxLayout(); out_col.setSpacing(2)
            out_name = QLabel("<b>" + t("{name} Blueprint").format(name=names.get(tid, f"#{tid}")) + "</b>")
            out_name.setStyleSheet(f"color:{theme.CYAN};")
            out_col.addWidget(out_name)
            outcome_lbl = QLabel(); outcome_lbl.setWordWrap(True)
            out_col.addWidget(outcome_lbl)
            self._bd_inv_ergebnis = getattr(self, "_bd_inv_ergebnis", None) or {}
            self._bd_inv_ergebnis[int(bp_id)] = outcome_lbl       # b-Suite
            if own_bpc_widgets is not None and tid == top_type_id:
                # Diese Karte ist die des tatsächlichen Endprodukts (nicht
                # irgendeines Zwischen-T2-Items) - hier gehören ME/TE/Eigene-BPC
                # hin, direkt neben der Erfolgschance/ME/TE-Zeile. Dieselben
                # Widget-Objekte wie vorher oben im Dialog-Header (nur der Ort
                # hat sich geändert) - ihre ganze bestehende Logik funktioniert
                # unverändert weiter.
                _me_sp, _te_sp, _obc_cb, _obc_runs_lbl, _obc_runs_sp = own_bpc_widgets
                # BUGFIX: Decryptor-Dropdown blieb bisher immer aktiv, auch wenn
                # "Eigene BPC statt Invention" angehakt ist - dabei wird die
                # ganze Invention-Rechnung für DIESES Item ignoriert, der
                # Decryptor spielt dann gar keine Rolle mehr. Jetzt ausgegraut,
                # solange die Checkbox an ist. own_bpc_cb löst beim Umschalten
                # bereits einen kompletten Rebuild aus (_bd_full_rebuild), der
                # diese ganze Funktion samt combo neu aufbaut - hier reicht also
                # der reine Ist-Zustand, KEIN zusätzliches .toggled.connect()
                # nötig (das hätte sich bei jedem Rebuild ein weiteres Mal auf
                # die alte, längst zerstörte combo verbunden -> Absturz beim
                # nächsten Umschalten, siehe Test).
                combo.setEnabled(not _obc_cb.isChecked())
                combo.setToolTip(
                    t("With \u201eOwn BPC instead of invention\u201c the invention is "
                      "skipped - the decryptor no longer matters.")
                    if _obc_cb.isChecked() else "")
                # SAGEN, WESSEN ME/TE HIER GEFRAGT SIND (Sitzung 19). Mit
                # "Eigene BPC" wird nicht mehr erfunden - die Felder darunter
                # meinen dann DEINE Kopie, nicht die erfundene. Sie starten
                # deshalb bei 0/0, und wer nichts eintraegt, rechnet mit 0/0.
                # Das ist die vorsichtige Richtung: mehr Material, laengere
                # Zeit, kein zu schoener Gewinn.
                if _obc_cb.isChecked():
                    # SAGEN, WAS GERADE GILT - nicht beide Faelle aufzaehlen
                    # (Nutzer, Sitzung 19: "also meine 3/2 zaehlt jetzt als
                    # 0/0 oder wie?"). Der alte Text erklaerte das Wenn-Dann
                    # und las sich, als seien die gefundenen Werte doch
                    # verworfen worden.
                    _obc_gefunden = self._bd_lookup_owned_bp_for_item(top_type_id)
                    if _obc_gefunden:
                        _obc_txt = t(
                            "\u26a0 Own BPC: the invention settings above do not "
                            "apply. ME {me} % / TE {te} % come from your own copy "
                            "(the worst-researched one you own) and are what is "
                            "being calculated. Change them if you want.").format(
                                me=int(_obc_gefunden.get("me", 0) or 0),
                                te=int(_obc_gefunden.get("te", 0) or 0))
                    else:
                        _obc_txt = t(
                            "\u26a0 Own BPC: the invention settings above do not "
                            "apply. No copy of your own was found via ESI, so ME/TE "
                            "stay at 0/0 and 0/0 is what is being calculated \u2013 "
                            "enter your own values.")
                    _obc_hint = QLabel(_obc_txt)
                    _obc_hint.setWordWrap(True)
                    _obc_hint.setStyleSheet(f"color:{theme.AMBER}; font-size:11px;")
                    out_col.addWidget(_obc_hint)
                _own_row1 = QHBoxLayout(); _own_row1.setSpacing(6)
                _me_cap = QLabel(t("ME:")); _me_cap.setStyleSheet("font-size:11px;")
                _own_row1.addWidget(_me_cap); _own_row1.addWidget(_me_sp)
                _te_cap = QLabel(t("TE:")); _te_cap.setStyleSheet("font-size:11px;")
                _own_row1.addWidget(_te_cap); _own_row1.addWidget(_te_sp)
                _own_row1.addStretch()
                out_col.addLayout(_own_row1)
                _own_row2 = QHBoxLayout(); _own_row2.setSpacing(6)
                _own_row2.addWidget(_obc_cb)
                _own_row2.addWidget(_obc_runs_lbl)
                _own_row2.addWidget(_obc_runs_sp)
                _own_row2.addStretch()
                out_col.addLayout(_own_row2)
            elif int(getattr(self, "_bd_type", 0) or 0) == industry.BUENDEL_ID \
                    and (getattr(self, "_bd_own_bpc_je_ende", None) or {}).get(int(tid)):
                # BUENDEL, ENDE MIT "EIGENE BPC" (26.09.2026, Invention je
                # Ende): der Haken sitzt in der Karte "Endprodukte", die
                # Rechnung laesst die Invention fuer DIESES Ende aus
                # (_multi_opts_je_ende -> inv_manual_override). Der Decryptor
                # ist dann bedeutungslos - ausgrauen und sagen, warum, sonst
                # stuende hier eine Wahl, die nichts bewegt.
                combo.setEnabled(False)
                combo.setToolTip(t(
                    "With \u201eOwn BPC instead of invention\u201c the invention is "
                    "skipped - the decryptor no longer matters."))
                _obc_hint = QLabel(t(
                    "\u26a0 Own BPC for this end product: the invention is skipped, "
                    "your ME/TE count (below or in the \u201eEnd products\u201c card)."))
                _obc_hint.setWordWrap(True)
                _obc_hint.setStyleSheet(f"color:{theme.AMBER}; font-size:11px;")
                out_col.addWidget(_obc_hint)
            # EIGENE ME/TE DIREKT IN DER INVENTION-KARTE (Nutzer 26.09.2026:
            # "eigentlich sollte man da manuell ME/TE eingeben koennen, und dann
            # sollte es oben in der Endprodukt-Anzeige automatisch auf 'Own'
            # wechseln und die eigene ME/TE uebernehmen - und auch umgekehrt").
            # EIN ZUSTAND, ZWEI GRIFFE: die Felder hier schreiben NICHT selbst in
            # den Zustand, sondern bedienen die Zeile der Endprodukte-Karte
            # (`_bd_multi_zeilen[tid]`) - deren Handler setzen Zustand, Override
            # und den entprellten Neuaufbau; der baut diese Karte aus dem
            # Zustand neu (= die Gegenrichtung). keyboardTracking aus: erst
            # Enter/Verlassen uebernimmt, sonst zerstoert der Neuaufbau das
            # Feld mitten im Tippen (Sitzung-8-Falle).
            _mz_i = (getattr(self, "_bd_multi_zeilen", None) or {}).get(int(tid))
            if int(getattr(self, "_bd_type", 0) or 0) == industry.BUENDEL_ID \
                    and _mz_i is not None:
                _own_an = bool((getattr(self, "_bd_own_bpc_je_ende", None) or {}).get(int(tid)))
                _own_row = QHBoxLayout(); _own_row.setSpacing(8)
                _own_cb = QCheckBox(t("Own BPC (your own ME/TE)"))
                _own_cb.setChecked(_own_an)
                _own_cb.setToolTip(t(
                    "Ticked = you build from your own researched copy: the invention "
                    "for this end product is skipped and your ME/TE count. Same "
                    "switch as \u201eOwn\u201c in the \u201eEnd products\u201c card."))
                _own_row.addWidget(_own_cb)
                _me_lbl_i = QLabel(t("ME:")); _own_row.addWidget(_me_lbl_i)
                _me_i = QSpinBox(); _me_i.setRange(0, 10); _me_i.setKeyboardTracking(False)
                _me_i.setValue(int((getattr(self, "_bd_me_je_ende", None) or {}).get(int(tid), 0) or 0))
                ohne_mausrad(_me_i); _own_row.addWidget(_me_i)
                _te_lbl_i = QLabel(t("TE:")); _own_row.addWidget(_te_lbl_i)
                _te_i = QSpinBox(); _te_i.setRange(0, 20); _te_i.setKeyboardTracking(False)
                _te_i.setValue(int((getattr(self, "_bd_te_je_ende", None) or {}).get(int(tid), 0) or 0))
                ohne_mausrad(_te_i); _own_row.addWidget(_te_i)
                _own_row.addStretch()
                out_col.addLayout(_own_row)
                if not _own_an:
                    # nur hide(): setVisible(True) auf Widgets ohne fertige
                    # Eltern-Kette macht Fenster daraus (b8-Falle).
                    for _w_h in (_me_lbl_i, _me_i, _te_lbl_i, _te_i):
                        _w_h.hide()
                _own_cb.toggled.connect(
                    lambda v, _z=_mz_i: _z["obpc"].setChecked(bool(v)))
                _me_i.valueChanged.connect(
                    lambda v, _z=_mz_i: _z["me"].setValue(int(v)))
                _te_i.valueChanged.connect(
                    lambda v, _z=_mz_i: _z["te"].setValue(int(v)))
                self._bd_inv_own = getattr(self, "_bd_inv_own", None) or {}
                self._bd_inv_own[int(tid)] = {"cb": _own_cb, "me": _me_i, "te": _te_i}
            self._bd_inv_combos = getattr(self, "_bd_inv_combos", None) or {}
            self._bd_inv_combos[int(bp_id)] = combo      # b-Suite / Diagnose
            right.addLayout(out_col, 1)
            body.addLayout(row)          # Eingabe (Datacores + Decryptor)
            body.addLayout(_best_row)    # "Best Decryptor" links, ueber dem Namen
            _out_w = QWidget(); _out_w.setLayout(right)
            body.addWidget(_out_w)       # Ergebnis DARUNTER, nicht daneben

            need_lbl = QLabel(); need_lbl.setWordWrap(True)
            body.addWidget(need_lbl)

            # KOPIERANLEITUNG JE KARTE (Nutzer 26.09.2026: "Alles, was ich pro
            # T2-Blueprint sehen will, ist, wie ich kopieren muss und wie viel -
            # schoen angezeigt und groesser: Copy your T1 original like this ->
            # Job Runs / Runs per Copy"; "jede Karte ihren eigenen Regler";
            # "eine Anzeige, wie lange es dauert und wie viele Science-Slots
            # belegt werden").
            # DER GRUND FUER DEN REGLER (Sitzung 8): EIN Invention-Job
            # verbraucht EINEN Run EINER Kopie, und eine Kopie traegt nur EINEN
            # Job gleichzeitig. Mehr Kopien = mehr Jobs parallel = mehr
            # belegte Science-Slots, kuerzere Wartezeit. Wie viele T2-
            # Blaupausen am Ende herauskommen, aendert der Regler NICHT (das
            # machen Menge und Decryptor).
            # FEHLER BIS 26.09.2026 (nachgestellt): Regler, Kopien-Feld und
            # Anzeige lagen auf `self._inv_*` - JEDE Karte ueberschrieb sie,
            # also bediente der Regler der ersten Karte die LETZTE. Jetzt
            # gehoert alles der Karte (`_bd_inv_split_w[bp_id]`), gemerkt wird
            # je Blaupause (`_bd_inv_split` {bp_id: Kopien}).
            _sp_box = QFrame(); _sp_box.setObjectName("Card")
            _spl = QVBoxLayout(_sp_box)
            _spl.setContentsMargins(12, 8, 12, 8); _spl.setSpacing(6)
            _cp_kopf = QLabel("\u2013")
            _cp_kopf.setTextInteractionFlags(Qt.TextSelectableByMouse)
            _spl.addWidget(_cp_kopf)
            _inv_row = QHBoxLayout(); _inv_row.setSpacing(10)
            _inv_row.addWidget(QLabel(t("Invention jobs at once:")))
            _sl = QSlider(Qt.Horizontal)
            _sl.setRange(1, max(1, int(getattr(self, "_bd_inv_slots", 10) or 10)))
            _sl.setValue(max(1, int((self._bd_inv_split or {}).get(int(bp_id), 1) or 1)))
            _sl.setMinimumWidth(140)
            _sl.setMaximumWidth(260)
            ohne_mausrad(_sl)
            # T3 (emm831): "eine T1-Kopie je Job" gilt dort nicht - es ist ein
            # Relic je Job.
            _sl.setToolTip(t(
                "How many invention jobs run at the same time \u2013 one relic "
                "each, one science slot each.\n"
                "Left = 1 job (slow, 1 slot busy),\n"
                "right = all free science slots (as fast as possible).\n"
                "It does NOT change how many blueprints you get \u2013 that "
                "depends on quantity and decryptor.")
                if int(t1_bp) in (getattr(recipes, "relic_quellen", None) or set())
                else t(
                "How many invention jobs run at the same time \u2013 one T1 copy "
                "each, one science slot each.\n"
                "Left = 1 job (slow, 1 slot busy),\n"
                "right = all free science slots (as fast as possible).\n"
                "It does NOT change how many T2 blueprints you get \u2013 that "
                "depends on quantity and decryptor."))
            _inv_row.addWidget(_sl)
            _inv_lbl = QLabel("")
            _inv_lbl.setWordWrap(True)
            _inv_row.addWidget(_inv_lbl, 1)
            _spl.addLayout(_inv_row)
            body.addWidget(_sp_box)
            # EIGENE BPC IM BUENDEL: keine Invention fuer dieses Ende, also
            # auch nichts zu kopieren - die Kopieranleitung waere irrefuehrend.
            if int(getattr(self, "_bd_type", 0) or 0) == industry.BUENDEL_ID \
                    and (getattr(self, "_bd_own_bpc_je_ende", None) or {}).get(int(tid)):
                _sp_box.hide()
            self._bd_inv_split_w[int(bp_id)] = {"slider": _sl, "kopf": _cp_kopf,
                                                "lbl": _inv_lbl, "fill": None,
                                                "att": 0}
            # ZEILE "Materialkosten / Bauzeit / Invention-Zeit" ENTFERNT
            # (Nutzer: "unnoetige Ueberlastung des UI"). Alle drei Werte sind
            # NEBENINFORMATION: die Materialkosten stehen als Gesamtsumme oben
            # in der Kopfzeile, die Bauzeit im Runplaner, und die
            # Invention-Zeit war laut eigenem Hinweis ohnehin "nur zur Info".
            # Das Label bleibt als TOOLTIP-Traeger - die drei Zahlen sind fuer
            # den Decryptor-Vergleich weiterhin abrufbar, nur nicht mehr
            # dauerhaft sichtbar.
            score_lbl = QLabel(); score_lbl.setWordWrap(True)
            score_lbl.setObjectName("Muted"); score_lbl.setStyleSheet("font-size:11px;")
            score_lbl.setVisible(False)
            body.addWidget(score_lbl)
            cards_layout.insertWidget(insert_at, card)
            insert_at += 1

            # Materialkosten EINES Bau-Runs bei 0% ME (isoliert für dieses Item,
            # Sub-Komponenten behalten ihre normale Bau-vs-Kauf-Logik) - Basis,
            # auf die die BPC-ME (vom Decryptor) angewandt wird, damit "Beste
            # Wahl für Profit" nicht nur Invention-, sondern auch Material-
            # kosten mit einrechnet. Rig-/Struktur-ME bleibt hier bewusst außen
            # vor (siehe industry.invention_decryptor_options).
            try:
                _prod_qty = (recipes.product_to_bp.get(tid) or (0, 0, 1))[2] or 1
                _opts0 = dict(getattr(self, "_bd_opts", None) or {})
                _opts0["me_map"] = dict(_opts0.get("me_map") or {})
                _opts0["me_map"][tid] = 0
                _opts0["invention"] = False
                _pm = (getattr(self, "_bd_pricemap", None) or {}).get
                mc0_per_run = (industry.build_cost(tid, _pm, recipes, _opts0) or 0.0) * _prod_qty
            except Exception:
                mc0_per_run = 0.0

            # Bauzeit EINES Runs mit aktuellen Struktur-/Skill-Boni, aber OHNE
            # Decryptor-TE (direkt aus SDE: recipes.activity_time) - Basis für
            # die Zeitgewichtung in invention_decryptor_options (Schritt 2/3).
            try:
                _te_mfg = (getattr(self, "_bd_opts", None) or {}).get(
                    "te_factor_mfg", (getattr(self, "_bd_opts", None) or {})
                    .get("te_factor", 1.0))
                build_seconds_0dec = (recipes.activity_time.get(
                    (bp_id, industry.MANUFACTURING), 0) or 0) * _te_mfg
            except Exception:
                build_seconds_0dec = 0.0

            # Invention-JOB-Zeit (nicht Bauzeit!) direkt aus der SDE
            # (recipes.activity_time für activity_id=INVENTION), mit dem
            # Zeit-Rig-Bonus der für Invention gewählten Struktur (Struktur-
            # Tab zeigte den bisher nur an, ohne ihn irgendwo zu verrechnen -
            # das war die Lücke hinter "noch nicht in Baurechnung genutzt").
            # Decryptoren wirken NICHT auf die Job-Zeit selbst (nur auf Runs/
            # ME/TE/Erfolgschance der fertigen BPC), deshalb hier fix pro Item.
            _inv_time_base = recipes.activity_time.get((t1_bp, industry.INVENTION), 0) or 0
            # ROLLE, SICHERHEIT UND SKILLS (emm325, s. industry.science_jobzeit):
            # Engineering Complex wirkt auf Science-Jobs wie auf Fertigung,
            # der Rig mal Sicherheit, Advanced Industry/Science vom
            # Invention-Charakter (gepinnt oder der mit dem besten Bonus).
            _sec_i = float((inv_struct or {}).get("security", 1.0) or 1.0)
            _inv_struct_pct = ((self._struct_extra_rig_pct(inv_struct, "invention")
                                if inv_struct else 0) or 0) * _sec_i
            # KOPIER-STRUKTUR (emm1112): eigene Zuweisung im Structures-Tab,
            # sonst die Invention-Struktur wie bisher. Rig, Sicherheit und
            # Rolle kommen von DER Struktur, in der kopiert wird.
            _cp_struct = (self._struct_for_activity(
                "copy", override=getattr(self, "_bd_struct_override", None))
                if has_structs else None) or inv_struct
            _sec_c = float((_cp_struct or {}).get("security", 1.0) or 1.0)
            _rolle_c = self._STRUCT_ROLE_TIME.get(
                (_cp_struct or {}).get("type", "npc"), {}).get("mfg", 0.0)
            _copy_rig_pct = ((self._struct_extra_rig_pct(_cp_struct, "copy")
                              if _cp_struct else 0) or 0) * _sec_c
            _rolle_i = self._STRUCT_ROLE_TIME.get(
                (inv_struct or {}).get("type", "npc"), {}).get("mfg", 0.0)
            _adv_i, _sci_i = self._inv_zeit_skills(_skill_char)
            _inv_time_per_attempt = industry.science_jobzeit(
                _inv_time_base, "invention", _rolle_i, _inv_struct_pct, _adv_i)
            _copy_time_per_run = industry.science_jobzeit(
                recipes.activity_time.get((t1_bp, industry.COPYING), 0) or 0,
                "copy", _rolle_c, _copy_rig_pct, _adv_i, _sci_i)

            def _recompute(dc_lbls1035=dc_lbls1035,
                          combo=combo, bp_id=bp_id, base_runs=base_runs,
                          base_prob=base_prob, datacores=datacores,
                          runs_needed=runs_needed, outcome_lbl=outcome_lbl,
                          need_lbl=need_lbl, dec_icon_lbl=dec_icon_lbl,
                          dec_warn_lbl=dec_warn_lbl, t1_warn_lbl=t1_warn_lbl,
                          t1_bp=t1_bp,
                          score_lbl=score_lbl, mc0_per_run=mc0_per_run,
                          build_seconds_0dec=build_seconds_0dec,
                          inv_time_per_attempt=_inv_time_per_attempt,
                          inv_struct_pct=_inv_struct_pct,
                          copy_secs_per_attempt=_copy_time_per_run,
                          zeit_skills1161=(_adv_i, _sci_i),
                          tid1361=tid):
                key = combo.currentData()
                dv = next((v for n, v in decryptor_list if n == key),
                          (1.0, 0, 0, 0, None))
                dec_icon_lbl.clear()
                if dv[4]:
                    pm = self._item_pixmap(dv[4], size=32)
                    if pm:
                        dec_icon_lbl.setPixmap(
                            pm.scaled(32, 32, Qt.KeepAspectRatio, Qt.SmoothTransformation))
                outcome = industry.invention_outcome(base_runs, base_prob, dv)
                # GROSS, WAS DIE KOPIE BEKOMMT (emm1029, Nutzer 24.11.2026:
                # "zeige offensichtlicher wie viele Runs die T2 blueprint
                # bekommt (je nach decryptor wahl) und zeige ME/TE auch
                # besser ebenso die anzahl der T2 blueprints. bisher zu
                # unerkenntlich"). Benoetigte Kopien = offene Runs (ohne
                # eigene BPC-Runs) / Runs je Kopie, aufgerundet (Regel 3).
                import math as _m1029
                _rk1029 = max(1, int(outcome["runs"] or 1))
                _offen1029 = max(0, int(runs_needed) - int(
                    self._resolve_inv_owned_runs().get(bp_id, 0) or 0))
                _kop1029 = int(_m1029.ceil(_offen1029 / float(_rk1029)))
                _z1029 = (lambda _v: f'<b style="color:{theme.AMBER}; '
                          f'font-size:{theme.FS_KPI};">{_v}</b>')
                outcome_lbl.setProperty("kopien1029", _kop1029)
                outcome_lbl.setText(
                    f'<span style="font-size:{theme.FS_H2}; color:{theme.TEXT};">'
                    + t("Invented copy: {runs} runs \u00b7 ME {me} % \u00b7 "
                        "TE {te} % \u00b7 needed: {n} copies").format(
                        runs=_z1029(outcome["runs"]),
                        me=_z1029(outcome["me_pct"]),
                        te=_z1029(outcome["te_pct"]),
                        n=_z1029(_kop1029))
                    + '</span><br>'
                    f'<span style="color:{theme.MUTED};">' + t("Success chance")
                    + f'</span> <b>{outcome["prob"]*100:.1f}%</b>')
                # PREIS WIE IN industry._inv_cost: Marktpreis, sonst der
                # Adjusted Price (emm829). Die Karte nahm NUR den Adjusted
                # Price - fuer Relics gibt es keinen, sie waren damit gratis.
                def _p829(_t):
                    _v = (getattr(self, "_bd_pricemap", None) or {}).get(_t)
                    if _v is not None and _v > 0:
                        return float(_v)
                    return float(adj_prices.get(_t, 0) or 0)
                dc_cost = sum(_p829(d) * q for d, q in datacores)
                # DAS RELIC KOSTET - UND ZWAR JE VERSUCH (emm829, Nutzer-
                # Praxislauf Confessor 05.11.2026): die Karte meldete fuer
                # Intact "4 Versuche, 1,4 Mio ISK", waehrend der Plan 83 Mio
                # mehr auswies. Sie zaehlte nur Datacores und Decryptor; das
                # verbrauchte Ancient Relic - bei T3 der groesste Posten -
                # fehlte in IHRER Rechnung, obwohl `industry._inv_cost` es
                # laengst bepreist. Zwei Rechnungen, zwei Zahlen
                # (Arbeitsregel 9): die Karte lud zur teuren Wahl ein.
                _rel_cost = (_p829(t1_bp) if int(t1_bp) in (getattr(
                    recipes, "relic_quellen", None) or set()) else 0.0)
                dcy_tid = dv[4]
                dcy_cost = (_p829(dcy_tid) if dcy_tid else 0.0)
                # Bereits per ESI geladene, eigene BPC-Runs decken einen Teil
                # ab - egal ob Endprodukt oder Komponente, für JEDES Item hier
                # mit eigenem bp_id-Eintrag (aus "Eigene BPCs für alle Items
                # laden" bzw. dem Endprodukt-spezifischen ESI-Laden im
                # "Blaupausen je Stufe"-Panel).
                _owned_runs = self._resolve_inv_owned_runs().get(bp_id, 0)
                _runs_still_needed = max(0, runs_needed - _owned_runs)
                ap = industry.invention_attempt_plan(
                    _runs_still_needed, outcome, [dc_cost, _rel_cost], dcy_cost,
                    confidence=self._bd_inv_confidence())
                # KEINE ZUSATZZEILEN (Nutzer 26.09.2026: "for runs = successes,
                # on average it would take, invention cost - die koennen weg").
                # Geblieben ist nur der Hinweis auf eigene T2-Kopien - der
                # aendert die Zahl.
                need_lbl.setText(
                    f'<span style="color:{theme.CYAN};">'
                    + t("{n} runs already on hand as own BPC \u2013 fewer "
                        "attempts needed").format(n=_owned_runs) + '</span>'
                    if _owned_runs else "")
                need_lbl.setVisible(bool(_owned_runs))
                total_cost = ap["confident_cost"]
                _inv_attempts_n = int(ap["confident_attempts"] or 0)
                # DIE GESAMTMENGE STEHT DABEI (emm1035, Nutzer 26.11.2026:
                # "links stehen nur x2 Datacores ... ich haette gerne das da
                # die gesammte menge steht die benoetigt wird fuer die Jobs").
                # Je Versuch x geplante Versuche - folgt Decryptor und
                # Planungssicherheit. Ohne Versuche (eigene BPC) nur "xN".
                from .mw_helpers import datacore_gesamt as _dcg1035
                for _dl1035, _dk1035, _dq1035 in dc_lbls1035:
                    try:
                        if _inv_attempts_n > 0:
                            _dl1035.setText(t(
                                "{name} {q} per attempt \u00b7 {n} total").format(
                                name=_dk1035, q=f"<b>\u00d7{_dq1035}</b>",
                                n="<b>" + f"{_dcg1035(_dq1035, _inv_attempts_n):,}"
                                .replace(",", "'") + "</b>"))
                        else:
                            _dl1035.setText(f"{_dk1035} <b>\u00d7{_dq1035}</b>")
                    except RuntimeError:
                        pass              # Label gehoert zu einem alten Fenster
                # WARNUNG OHNE DECRYPTOR: "No decryptor" steht, der Nutzer hat
                # ihn nie selbst gewaehlt (Combo, "Best Decryptor", "for all"
                # oder gespeicherter Plan -> `_bd_dec_bestaetigt`) und die Karte
                # rechnet wirklich mit Invention (Combo nicht gesperrt = keine
                # eigene BPC).
                _dec_offen = (key == KEIN_DECRYPTOR and combo.isEnabled()
                              and int(bp_id) not in
                              (getattr(self, "_bd_dec_bestaetigt", None) or set()))
                dec_warn_lbl.setText(t(
                    "\u26a0 No decryptor chosen yet \u2013 pick one or press "
                    "\u201eAuto-Decryptor\u201c; building from your own copy? "
                    "Tick \u201eOwn BPC\u201c and enter its ME/TE.") if _dec_offen else "")
                dec_warn_lbl.setVisible(_dec_offen)
                self._bd_inv_dec_offen = getattr(self, "_bd_inv_dec_offen", None) or {}
                self._bd_inv_dec_offen[int(bp_id)] = _dec_offen
                # HAT ER DAS T1-ORIGINAL? (emm512) Nur melden, was BELEGT ist:
                # ohne geladenen Besitz (oder mit gescheitertem Abruf) bleibt
                # die Zeile leer - eine falsche Warnung ist schlimmer als
                # keine (Regel 1). Nicht bei eigener T2-Kopie: dann wird gar
                # nicht kopiert (Combo gesperrt = Own BPC).
                from .mw_helpers import t1_original_lage as _t1lage512
                _lage512, _bpo512, _bpcr512 = _t1lage512(
                    t1_bp, getattr(self, "_bd_owned_bp_cache", None),
                    self._bd_bp_im_job_wirksam(),
                    getattr(self, "_bd_bp_fehler", None))
                if not combo.isEnabled():
                    _lage512 = "unknown"          # Own BPC: kein Kopierjob
                # T3: ES GIBT KEIN T1-ORIGINAL (emm831). Die Warnung "du
                # besitzt das T1-Original nicht" waere hier schlicht falsch -
                # man kopiert nichts, man VERBRAUCHT Relics. Ob genug Relics
                # da sind, sagt die Einkaufsliste (sie stehen als Material im
                # Plan); hier bleibt die Zeile still, statt etwas zu
                # behaupten, was es nicht gibt (Regel 1).
                if int(t1_bp) in (getattr(recipes, "relic_quellen", None) or set()):
                    _lage512 = "unknown"
                _t1txt512 = _t1farbe512 = ""
                if _lage512 == "copies_only":
                    _t1farbe512 = theme.RED
                    _t1txt512 = t(
                        "⚠ You do not own the T1 ORIGINAL – only "
                        "copies ({n} runs). You cannot copy from a copy: buy "
                        "or research the original first.").format(n=_bpcr512)
                elif _lage512 == "none":
                    _t1farbe512 = theme.RED
                    _t1txt512 = t(
                        "⚠ You do not own this T1 blueprint – buy "
                        "the original before copying.")
                elif _lage512 == "in_job":
                    _t1farbe512 = theme.AMBER
                    _t1txt512 = t(
                        "⚠ Your T1 original is in a job right now – "
                        "free again when it finishes.")
                t1_warn_lbl.setStyleSheet(
                    f"color:{_t1farbe512 or theme.MUTED}; font-weight:700;")
                t1_warn_lbl.setText(_t1txt512)
                t1_warn_lbl.setVisible(bool(_t1txt512))
                material_cost = mc0_per_run * (1 - outcome["me_pct"] / 100.0) * runs_needed
                _bz_txt = _iz_txt = _iz_tip_extra = ""
                time_txt = ""
                if build_seconds_0dec:
                    days = (build_seconds_0dec * (1 - outcome["te_pct"] / 100.0)
                           * runs_needed) / 86400.0
                    time_txt = "x"          # nur noch Bedingung
                    _bz_txt = t("\u2248{d} days").format(d=f"{days:.2f}")
                # KOPIERANLEITUNG DIESER KARTE fuellen (je Karte, s. `_sp_box`).
                # Als Funktion an der Karte gemerkt, damit Regler und Slot-
                # Feld sie ohne vollen Rebuild aufrufen koennen.
                def _fuelle_aufteilung(_att=_inv_attempts_n, _oc=outcome,
                                       _ipa=inv_time_per_attempt, _bp=int(bp_id),
                                       _cpr=copy_secs_per_attempt,
                                       # T3 (emm831): bei einer Relic-Quelle
                                       # gibt es KEIN T1-Original - der Name
                                       # des Relics statt der Kopieranleitung.
                                       _relic=(int(t1_bp) if int(t1_bp) in (
                                           getattr(recipes, "relic_quellen",
                                                   None) or set()) else None),
                                       _relic_nm=extra_names.get(t1_bp, "")):
                    _sw = (getattr(self, "_bd_inv_split_w", None) or {}).get(_bp)
                    if not _sw:
                        return
                    # Regler/Slots geaendert -> Runplaner-Science folgt (emm425).
                    self._science_spaeter()
                    # Versuchszahl fuer die Nutzstufen des Reglers merken.
                    _sw["att"] = int(_att or 0)
                    # GANZE BREITE NUTZBAR (Nutzer 26.09.2026: "warum kann ich
                    # die Regler nicht ganz bis rechts ziehen?"): der Regler
                    # reichte bis zu den freien Slots (10), aber mehr Kopien als
                    # Versuche gibt es nicht - bei 4 Versuchen blieb er bei 4/10
                    # stehen. Rechts = min(freie Slots, Versuche).
                    _max_sl = max(1, min(int(getattr(self, "_bd_inv_slots", 10) or 10),
                                         int(_att or 0) or 1))
                    if _sw["slider"].maximum() != _max_sl:
                        _sw["slider"].blockSignals(True)
                        _sw["slider"].setMaximum(_max_sl)
                        _sw["slider"].blockSignals(False)
                    _auf = industry.kopien_aufteilung(
                        _att, int(_oc.get("runs") or 1),
                        slots=int(getattr(self, "_bd_inv_slots", 10) or 10),
                        kopien=_sw["slider"].value(),
                        prob=_oc.get("prob"))
                    if not _auf["kopien"]:
                        _sw["kopf"].setText("\u2013")
                        _sw["lbl"].setText("")
                        return
                    # GROSS, WIE IM SPIEL ZU TIPPEN. "Job Runs" und "Runs per
                    # Copy" heissen im Kopierfenster so und bleiben englisch, in
                    # JEDER Sprachfassung.
                    _zahl = (f'font-size:{theme.FS_KPI}; font-weight:800; '
                             f'color:{theme.AMBER}; font-family:{theme.MONO};')
                    # T3: NICHTS ZU KOPIEREN (emm831, Nutzerfrage 05.11.2026
                    # "muss man die ueberhaupt erfinden? ... glaube nicht dass
                    # das korrekt ist"). Bei T3 gibt es kein T1-Original: das
                    # Ancient Relic IST das Verbrauchsmaterial, je Versuch
                    # eines. Die Kopieranleitung zeigte trotzdem "Job Runs 4 -
                    # Runs per Copy 12" - Zahlen fuer einen Kopierjob, den es
                    # nicht gibt, und die der Nutzer fuer die Runs der
                    # T3-Blaupause hielt. Stattdessen steht hier, was er
                    # WIRKLICH braucht: die Relics.
                    if _relic:
                        import html as _h831
                        _sw["kopf"].setText(
                            f'<div style="color:{theme.MUTED}; font-size:{theme.FS_BASE};">'
                            + t("No copying needed \u2013 get these relics \u2192")
                            + '</div>'
                            + f'<div style="font-size:15px; font-weight:700;">'
                            + t("{name}: {n}").format(
                                name=_h831.escape(str(_relic_nm or f"#{_relic}")),
                                n=f'<span style="{_zahl}">{int(_att or 0)}</span>')
                            + '</div>'
                            + f'<div style="color:{theme.MUTED}; '
                              f'font-size:{theme.FS_BASE};">'
                            + t("One relic is consumed per attempt.") + '</div>')
                    else:
                        _sw["kopf"].setText(
                        f'<div style="color:{theme.MUTED}; font-size:{theme.FS_BASE};">'
                        + t("Copy your T1 original like this \u2192") + '</div>'
                        # de_scan3: aus  (EVE-Feldnamen, bleiben in jeder Sprache englisch)
                        + f'<div style="font-size:15px; font-weight:700;">'
                        f'Job Runs: <span style="{_zahl}">{_auf["kopien"]}</span>'
                        f'</div><div style="font-size:15px; font-weight:700;">'
                        f'Runs per Copy: <span style="{_zahl}">'
                        f'{_auf["runs_je_kopie"]}</span></div>'
                        # de_scan3: an
                        # KOPIERDAUER (emm325, Nutzer: "wie lange das Kopieren
                        # dauert, koennen wir nicht anzeigen?"): EIN Job mit
                        # Kopien x Runs je Kopie Kopier-Runs.
                        + (f'<div style="font-size:15px; font-weight:700;">'
                           + t("Copy job: \u2248{d}").format(
                               d=f'<span style="{_zahl}">'
                                 f'{self._fmt_dur(_cpr * _auf["kopien"] * _auf["runs_je_kopie"])}'
                                 f'</span>') + '</div>' if _cpr else ""))
                    # DAUER UND BELEGTE SLOTS (Nutzer: "eine Anzeige, wo man
                    # sieht, wie lange es dauert und wie viele Science-Slots
                    # belegt werden"). Wandzeit = Wellen x Zeit je Versuch.
                    # WEISS UND SO GROSS WIE "Job Runs", ZAHLEN AMBER (Nutzer
                    # 26.09.2026: "zeige deutlicher, wie viele Science-Slots
                    # belegt werden ... in Weiss und gleiche Groesse wie oben
                    # Job Runs und Runs per Copy, Zahlen auch gleich gross und
                    # Amber").
                    _teile = [t("{n} science slot(s) busy").format(
                        n=f'<span style="{_zahl}">{_auf["parallel"]}</span>')]
                    if _ipa:
                        _teile.append(t("done in \u2248{d}").format(
                            d=f'<span style="{_zahl}">'
                              f'{self._fmt_dur(_ipa * _auf["wellen"])}</span>'))
                    if _auf["rest_reserve"]:
                        _teile.append(t("{n} runs in reserve").format(
                            n=_auf["rest_reserve"]))
                    # "DANACH INVENTION:" (emm324, Nutzer 01.10.2026: "das
                    # dauert ingame nur 1h20min und nicht 2T12h"): die Zeile
                    # stand direkt unter der KOPIER-Anleitung und las sich
                    # wie die Dauer des Kopierjobs - gemeint sind die
                    # Invention-Jobs danach (Wellen x Zeit je Versuch).
                    _sw["lbl"].setText(
                        f'<span style="color:{theme.TEXT}; font-size:15px; '
                        f'font-weight:700;">'
                        + t("Then invention:") + " "
                        + " \u00b7 ".join(_teile) + '</span>')
                    _sw["lbl"].setToolTip(t(
                        "{total} copy runs in total for {att} required attempts.\n"
                        "{waves} job rounds one after another (each round {par} jobs "
                        "in parallel).\n"
                        "You have to make the copies yourself first \u2013 with ONE "
                        "original, copy jobs run one after another."
                    ).format(total=_auf["versuche_gesamt"], att=_att,
                             waves=_auf["wellen"], par=_auf["parallel"]))
                _sw0 = (getattr(self, "_bd_inv_split_w", None) or {}).get(int(bp_id))
                if _sw0 is not None:
                    _sw0["fill"] = _fuelle_aufteilung
                try:
                    _fuelle_aufteilung()
                except Exception:
                    pass          # Anzeige darf den Bauplan nie blockieren

                inv_time_txt = ""
                if inv_time_per_attempt:
                    total_inv_secs = inv_time_per_attempt * _inv_attempts_n
                    inv_time_txt = "x"      # nur noch Bedingung
                    # Der Rig-Bonus ist im Wert schon DRIN - er stand vorher
                    # als Klammer daneben. Gehoert in den Tooltip, nicht in
                    # die Zeile.
                    _iz_txt = (f"\u2248{self._fmt_dur(total_inv_secs)} "
                               f"({_inv_attempts_n}\u00d7)")
                    if inv_struct_pct:
                        _iz_tip_extra = t(
                            "Invention time includes {pct}% structure rig bonus."
                        ).format(pct=f"{inv_struct_pct:.0f}")
                # Auch hier zeilenweise; die Klammer-Erklaerungen wandern in
                # den Tooltip, statt die Zeile zu verdoppeln.
                _sc_rows = [(t("Material cost ({me}% ME)").format(
                                 me=outcome["me_pct"]),
                             f"\u2248{isk(material_cost)}", None)]
                if time_txt:
                    _sc_rows.append((t("Build time"), _bz_txt, None))
                if inv_time_txt:
                    _sc_rows.append((t("Invention time"), _iz_txt, None))
                score_lbl.setText(_kv_rows(_sc_rows))
                # Unsichtbar, aber die Zahlen bleiben abrufbar: derselbe Text
                # haengt am Ergebnis-Block, wo man den Decryptor waehlt.
                _sc_plain = " \u00b7 ".join(
                    f"{_l}: {_v}" for _l, _v, _c in _sc_rows)
                outcome_lbl.setToolTip(_sc_plain)
                score_lbl.setToolTip(t(
                    "Material cost: only the base ME of this item \u2013 structure and "
                    "rig ME apply on top and are the same for all decryptors.\n"
                    "Build time is for information only \u2013 \u201eAuto-Decryptor\u201c looks "
                    "at total profit alone.\n"
                    "Invention time is sequential with 1 free science slot; faster "
                    "accordingly with more slots.")
                    + (("\n" + _iz_tip_extra) if _iz_tip_extra else ""))
                self._bd_decryptor_map[bp_id] = key
                _card_costs[bp_id] = total_cost
                _attempts_n = max(0, int(_inv_attempts_n or 0))
                # DAS RELIC GEHOERT IN DEN BEDARF (emm828): bei T3 wird je
                # Versuch eines VERBRAUCHT. Nur fuer Anzeige und Runplaner -
                # EINGEKAUFT wird es weiter ueber den normalen Material-Weg
                # (es steht als Material im Plan, `_inv_cost` meldet es in
                # mats_out). Wuerde es hier zusaetzlich in den Einkaufs-Pfad
                # wandern, stuende es zweimal auf der Liste.
                _relic_id = (int(t1_bp) if int(t1_bp) in (getattr(
                    recipes, "relic_quellen", None) or set()) else None)
                self._bd_invention_needs[bp_id] = {
                    "datacores": [(d, q * _attempts_n) for d, q in datacores],
                    "decryptor_id": dv[4], "decryptor_qty": _attempts_n if dv[4] else 0,
                    "relic_id": _relic_id,
                    "relic_qty": _attempts_n if _relic_id else 0,
                    "attempts": _attempts_n, "successes_needed": ap["successes_needed"],
                    # für die Runplaner-Gesamtzeile: Invention + Kopieren
                    # (1 x 1-Run-BPC je Versuch; Kopierzeit aus der SDE,
                    # Struktur-/Skill-Boni bewusst weggelassen -> "grob")
                    "inv_secs": int((inv_time_per_attempt or 0) * _attempts_n),
                    "copy_secs": int((copy_secs_per_attempt or 0) * _attempts_n),
                    # SCIENCE-BLOCK IM RUNPLANER (emm411): dieselben Zahlen
                    # wie die Kopieranleitung der Karte - EINE Quelle.
                    "runs_je_kopie": int(outcome.get("runs") or 1),
                    "prob": outcome.get("prob"),
                    "ipa": float(inv_time_per_attempt or 0),
                    "cpr": float(copy_secs_per_attempt or 0),
                    # (emm1161) mit WELCHEN Skills ipa/cpr gerechnet sind -
                    # der Run planner rechnet daraus die Zeit des Charakters
                    # um, dem er den Job zuteilt.
                    "zeit_skills": [int(zeit_skills1161[0] or 0),
                                    int(zeit_skills1161[1] or 0)],
                    "t1": int(t1_bp or 0),
                    # (emm1361) fuer die Liste "T2 copies needed"
                    "tid": int(tid1361 or 0),
                    "runs_noetig": int(runs_needed or 0),
                }
                # Runplaner-Science-Block folgt der Karte (emm425).
                self._science_spaeter()
                # KURZFASSUNG IN DER KOPFZEILE (zugeklappte Karte): Decryptor,
                # Versuche, Invention-Kosten - dieselben Zahlen wie unten.
                _kz = (getattr(self, "_bd_inv_karten", None) or {}).get(int(bp_id))
                if _kz and _kz.get("kurz") is not None:
                    _kz["kurz"].setText(
                        (f'<span style="color:{theme.AMBER}; font-weight:700;">\u26a0 </span>'
                         if _dec_offen else "")
                        + f"{_h_sum.escape(dec_anzeige(key))}  \u00b7  "
                        + t("{n} attempts").format(n=_attempts_n)
                        + f'  \u00b7  <span style="color:{theme.AMBER};">'
                          f'\u2248{isk(total_cost)}</span>')
                _update_total()

            def _on_change(_idx, bp_id=bp_id, combo=combo):
                key = combo.currentData()
                self._bd_decryptor_map[bp_id] = key
                # selbst gewaehlt -> keine Warnung mehr (auch "No decryptor")
                self._bd_dec_bestaetigt = set(getattr(self, "_bd_dec_bestaetigt", None) or ())
                self._bd_dec_bestaetigt.add(int(bp_id))
                dv = next((v for n, v in decryptor_list if n == key),
                          (1.0, 0, 0, 0, None))
                self._bd_opts.setdefault("inv_decryptor_map", {})[bp_id] = dv
                cb = getattr(self, "_bd_full_rebuild", None)
                if cb:
                    cb()
            combo.currentIndexChanged.connect(_on_change)

            # NUTZER-FUND (Sitzung 8): "ich kann hier gar nichts eingeben."
            # URSACHE damals: der Regler rief _bd_full_rebuild, das baute den
            # Reiter neu und ZERSTOERTE das Bedienelement unter der Maus. Der
            # Regler ruft deshalb NUR die Fuellung seiner Karte - kein Rebuild.
            # NUTZSTUFEN-SCHNAPPEN (Sitzung 9: "ich kann ihn hoeher ziehen als
            # er einen Nutzen hat"): die Wandzeit haengt an ceil(Versuche/
            # Kopien) - jede Kopienzahl, die dieselben Runs je Kopie ergibt
            # wie eine kleinere, bringt NICHTS. Der Regler schnappt auf die
            # KLEINSTE Kopienzahl derselben Zeitstufe: ceil(att / ceil(att / N)).
            _sw_k = self._bd_inv_split_w[int(bp_id)]

            def _nutzstufe(v, _sw=_sw_k):
                import math
                _att = int(_sw.get("att", 0) or 0)
                v = int(v)
                if _att <= 0 or v <= 1:
                    return v
                return math.ceil(_att / math.ceil(_att / min(v, _att)))

            # SPAETE BINDUNG (emm497, Nutzer: "aendert man bei den
            # endprodukten die anzahl, kann man den regler nurnoch bis in
            # die Mitte ziehn"): `_nutzstufe` wird in DIESER Schleife je
            # Karte neu definiert - ein nackter `_nutzstufe(v)`-Aufruf im
            # Handler zeigte zur Laufzeit IMMER auf die zuletzt definierte
            # Fassung, also auf die Versuchszahl der LETZTEN Karte. Solange
            # alle Karten gleich viele Versuche hatten, fiel das nicht auf;
            # nach einer Mengenaenderung schnappte der Regler von Karte A
            # auf das att von Karte B (gemessen: att=44, Schnapp auf 2).
            # Dieselbe Fehlerklasse wie der Multi-Knopf vom 20.09.2026 -
            # deshalb als Vorgabewert binden.
            def _regler_zieht(v, _sw=_sw_k, _bp=int(bp_id), _stufe=_nutzstufe):
                v2 = _stufe(v)
                _s = _sw["slider"]
                if _s.value() != v2:
                    _s.blockSignals(True)
                    _s.setValue(v2)
                    _s.blockSignals(False)
                self._bd_inv_split[_bp] = int(v2)
                self._inv_split_merken_spaeter()
                if _sw.get("fill"):
                    try:
                        _sw["fill"]()
                    except Exception:
                        pass
            _sw_k["slider"].valueChanged.connect(_regler_zieht)

            def _rangliste(combo=combo, base_runs=base_runs,
                           base_prob=base_prob, datacores=datacores,
                           runs_needed=runs_needed, mc0_per_run=mc0_per_run,
                           build_seconds_0dec=build_seconds_0dec, score_lbl=score_lbl,
                           bp_id=bp_id, top_type_id=top_type_id,
                           # FEST BINDEN (emm829): `t1_bp` wird je Karte neu
                           # gesetzt - ohne Default saehe die Closure beim
                           # spaeteren Aufruf das Relic der LETZTEN Karte.
                           t1_bp=t1_bp):
                """Rechnet ALLE Decryptoren (inkl. 'Kein Decryptor') mit der
                ECHTEN production_plan-Formel durch (exakt dieselbe wie die
                Kopfzeile: Material inkl. Job-Kosten-Kopplung an den
                Materialwert, Invention-Kosten) und wählt den mit dem
                niedrigsten Gesamtpreis = höchstem Gewinn - keine separate
                Näherungsformel mehr, die von der Kopfzeile abweichen könnte."""
                if top_type_id is not None:
                    ranked = industry.invention_best_decryptor_by_real_cost(
                        top_type_id, self._bd_qty, self._bd_pricemap.get,
                        self._bd_recipes, self._bd_opts, bp_id, decryptor_list)
                    # Ist gerade eine Orderbuch-Ladder aktiv (nach "Neu
                    # berechnen"), muss das Ranking dieselbe ladder-korrigierte
                    # Materialkosten-Basis nutzen wie die Kopfzeile - sonst
                    # könnte "Beste Wahl" wieder von "Gesamt" abweichen, genau
                    # wie der zuletzt gefundene Bug.
                    # Gueltigkeit NUR ueber _bd_ladder_ctx - sonst faellt das
                    # Ranking bei geaenderter Menge auf Flachpreise zurueck,
                    # waehrend die Kopfzeile schon orderbuch-genau rechnet.
                    _lctx = self._bd_ladder_ctx(self._bd_qty)
                    _obs = (_lctx or {}).get("obs")
                    if _obs is not None:
                        for _r in ranked:
                            _test_opts = dict(self._bd_opts)
                            _dm = dict(self._bd_opts.get("inv_decryptor_map") or {})
                            _dm[bp_id] = _r["decryptor"]
                            _test_opts["inv_decryptor_map"] = _dm
                            # T3 (emm827): die Zeile traegt ggf. IHRE Relic-
                            # Qualitaet - die Ladder-Neurechnung muss mit
                            # derselben rechnen, sonst verdirbt sie das
                            # Ranking genau wie damals der fehlende Bestand.
                            if _r.get("relic") is not None:
                                _rm = dict(self._bd_opts.get("inv_relic_map") or {})
                                _rm[bp_id] = int(_r["relic"])
                                _test_opts["inv_relic_map"] = _rm
                            try:
                                _tp = industry.production_plan(
                                    top_type_id, self._bd_qty, self._bd_pricemap.get,
                                    self._bd_recipes, _test_opts)
                                _mat_ladder = industry.ladder_cost_for_buy(
                                    (_tp or {}).get("buy") or {}, _obs,
                                    self._bd_pricemap.get)
                                # BESTAND NICHT VERGESSEN. Die Kopfzeile rechnet
                                # mat_ladder + job + inv + stock_cost; hier
                                # fehlte der letzte Summand. Folge: Decryptoren,
                                # die weniger KAUFEN und dafuer mehr aus dem
                                # BESTAND ziehen, sahen kuenstlich guenstig aus -
                                # "Beste Wahl" nahm Attainment (27,8 % Marge)
                                # statt Parity (30,8 %), obwohl die Kopfzeile
                                # Parity als besser auswies (Nutzer-Fund).
                                # Der ungefilterte Rang aus
                                # invention_best_decryptor_by_real_cost war
                                # richtig - erst diese Korrektur hat ihn
                                # verdorben.
                                _r["total_cost"] = (_mat_ladder
                                                    + float((_tp or {}).get("job_cost", 0.0))
                                                    + float((_tp or {}).get("inv_cost", 0.0))
                                                    + float((_tp or {}).get("stock_cost", 0.0)))
                            except Exception:
                                pass
                        ranked.sort(key=lambda r: r["total_cost"])
                else:
                    # Rueckfall ohne Top-Item: dieselbe Preisquelle und
                    # dasselbe Relic je Versuch wie in der Karte (emm829) -
                    # sonst empfiehlt dieser Zweig an den Relic-Kosten vorbei.
                    def _p829b(_t):
                        _v = (getattr(self, "_bd_pricemap", None) or {}).get(_t)
                        if _v is not None and _v > 0:
                            return float(_v)
                        return float(adj_prices.get(_t, 0) or 0)
                    dc_cost = sum(_p829b(d) * q for d, q in datacores)
                    _rel_cost_b = (_p829b(t1_bp) if int(t1_bp) in (getattr(
                        recipes, "relic_quellen", None) or set()) else 0.0)
                    ranked = industry.invention_decryptor_options(
                        base_runs, base_prob, runs_needed, decryptor_list,
                        [dc_cost, _rel_cost_b],
                        mc0_per_run, _p829b,
                        build_seconds_per_run_0decryptor=build_seconds_0dec)
                return ranked

            def _dec_name_kopieren(_checked=False, combo=combo):
                _nm = combo.currentData()
                if not _nm or _nm == KEIN_DECRYPTOR:
                    return
                _nm = str(_nm)
                # Fallback-Liste ohne SDE kennt nur "Augmentation" usw. - im
                # Spiel heisst das Item "Augmentation Decryptor".
                if not _nm.endswith("Decryptor"):
                    _nm = _nm + " Decryptor"
                self._copy_bp_name_value(_nm)

            def _dec_knopf_stand(_i=None, combo=combo, _b=best_btn):
                _an = (combo.isEnabled() and bool(combo.currentData())
                       and combo.currentData() != KEIN_DECRYPTOR)
                _b.setEnabled(_an)
                _b.setToolTip(t("Click copies the name of the decryptor chosen above "
                                "\u2013 paste it into the in-game search.") if _an else
                              t("No decryptor chosen \u2013 nothing to copy."))
            best_btn.clicked.connect(_dec_name_kopieren)
            combo.currentIndexChanged.connect(_dec_knopf_stand)
            _dec_knopf_stand()
            # "BEST DECRYPTOR FOR ALL BLUEPRINTS" (Nutzer 26.09.2026: "damit man
            # nicht jeden Blueprint separat ansteuern muss"). Nur Karten, deren
            # Decryptor-Wahl ueberhaupt gilt (bei "Own BPC" ist sie gesperrt).
            # EIGENE BPC (Combo gesperrt): keine Rangliste - "Auto-Decryptor"
            # laesst die Karte aus (Nutzer-Screenshot 26.09.2026: Sacrilege mit
            # Own BPC bekam "Parity"); "Copy Decryptor" sperrt `_dec_knopf_stand`.
            if combo.isEnabled():
                self._bd_inv_rang[int(bp_id)] = (_rangliste, decryptor_list)

            _recompute()
            # Direkt beim Aufbau auch in opts eintragen (falls schon ein
            # Decryptor gewählt war, z.B. nach einer Mengenänderung).
            _dv0 = next((v for n, v in decryptor_list
                        if n == self._bd_decryptor_map.get(bp_id, KEIN_DECRYPTOR)),
                       None)
            if _dv0 and _dv0[4] is not None:
                self._bd_opts.setdefault("inv_decryptor_map", {})[bp_id] = _dv0
        _update_total()
        cards_layout.insertWidget(insert_at, total_box)
        # DIE ZWEI EINKAUFS-HAKEN GEHOEREN HIERHER (Nutzer-Entscheid,
        # Sitzung 20). Sie standen als eigene Mini-Karte in der Seitenleiste
        # des Bauplans, danach kurz als Anhaengsel der Kategorien-Karte -
        # beides falsch am Platz: die Kategorien-Karte beantwortet "habe ich
        # die Blaupausen", diese zwei "soll das Invention-Material in die
        # Einkaufsliste". Hier stehen sie direkt unter der Rechnung, aus der
        # ihre Mengen stammen (Versuche x Datacores je Versuch).
        # (Die zwei Einkaufs-Haekchen stehen seit Sitzung 20 oben unter
        # "Best choice for profit", nicht mehr am Reiterende.)
        _top_covered = any(tid == top_type_id for tid, _bp_id, _runs, _inv in items)
        if not _top_covered:
            _own_bpc_fallback_card()

    def _knappheit_zeile(self, names):
        """Warnzeile "zu wenig am Hub" aus self._bd_ladder_shorts - oder "".
        Eine Stelle fuer den Tab-Aufbau UND das Nachziehen, sobald die
        Ladder nach dem Tab-Aufbau fertig ist (rebuild-Reihenfolge)."""
        _shorts = getattr(self, "_bd_ladder_shorts", None) or []
        if not _shorts:
            return ""
        _teile = []
        for _sh in _shorts:
            _tid_s = int(_sh.get("type_id") or 0)
            _teile.append("{name} {da} / {soll}".format(
                name=str((names or {}).get(_tid_s) or _tid_s),
                da=f"{int(_sh.get('available') or 0):,}".replace(",", "'"),
                soll=f"{int(_sh.get('needed') or 0):,}".replace(",", "'")))
        return "\u26a0 " + t("Not enough at the hub (order book, available / "
                             "needed): {liste} \u2013 the rest is priced at the "
                             "most expensive order, you may have to buy "
                             "elsewhere or wait.").format(liste=", ".join(_teile))

    def _knappheit_nachziehen(self, names):
        """Die Warnzeile im Materialien-Tab ersetzen/anhaengen, ohne den
        ganzen Tab neu zu bauen (die Ladder ist erst NACH dem Tab-Aufbau
        fertig)."""
        _il = getattr(self, "_bd_mat_tab_info", None)
        if _il is None:
            return
        _marke = "\u26a0 " + t("Not enough at the hub (order book, available / "
                               "needed): {liste} \u2013 the rest is priced at the "
                               "most expensive order, you may have to buy "
                               "elsewhere or wait.")[:24]
        _zeilen = [z for z in (_il.text() or "").split("\n")
                   if z and not z.startswith(_marke)]
        _kz = self._knappheit_zeile(names)
        if _kz:
            _zeilen.append(_kz)
        _il.setText("\n".join(_zeilen))
        _il.setVisible(bool(_zeilen))

    def _fill_material_tab(self, plan, names, tbl, status_lbl=None):
        """Füllt den 'Materialien'-Tab: jedes Rohmaterial, das laut production_plan()
        tatsächlich eingekauft werden muss (plan["buy"]) plus, was schon durch
        Bestand gedeckt ist (plan["stock_used"]) - macht zusammen den GESAMTEN
        Bedarf. Bestand kommt aus self._bd_opts["stock"] - derselben Quelle, die
        "Assets abziehen" oben schon befüllt, kein zweiter ESI-Abruf nötig.
        Genau dasselbe genug/fehlt-Muster wie im Blueprints-Tab."""
        # QTreeWidgetItem wird fuer die Kategorie-Gruppen gebraucht.
        from PySide6.QtWidgets import QTreeWidgetItem
        from PySide6.QtWidgets import QTableWidgetItem
        tbl.setSortingEnabled(False)
        stock = (getattr(self, "_bd_opts", None) or {}).get("stock") or {}
        # DIE PIPELINE STEHT BEIM EINGEFRORENEN PLAN WOANDERS (emm691,
        # dieselbe Falle wie emm679 beim Startblocker): `_bd_virt_stock`
        # ist bei einem EINGEFRORENEN Plan absichtlich leer
        # (mw_bauplan_fenster: "Beim eingefrorenen Plan ist der
        # Einfrier-Stand nicht in Lager/Pipeline zerlegbar"). Alle seine
        # Plaene sind eingefroren - der "enough ... n of them in build"-
        # Hinweis (Ferrogel-805-Vorfall, Sitzung 8) und die
        # Sofort-Start-Zusage unten haben bei ihm also NIE gegriffen:
        # Reaktor-Inhalt zaehlte als "liegt im Hangar".
        # `_bd_pipeline_live` gibt es in beiden Faellen (dieselbe Quelle,
        # die `_bestand_fuer_deckung` abzieht); `_bd_virt_stock` bleibt
        # Rueckfall.
        _virt_tab = (getattr(self, "_bd_pipeline_live", None)
                     or getattr(self, "_bd_virt_stock", None) or {})
        # GESAMTBESITZ (Portfolio, ALLE Orte) - nur fuer den Tooltip, EINMAL
        # geholt statt je Zeile. Die Spalte selbst bleibt unveraendert: sie
        # zaehlt weiter nur, was der Plan wirklich verplanen kann.
        try:
            _besitz_gesamt = self._owned_and_selling()[0]
        except Exception:
            _besitz_gesamt = {}
        # Herkunft je Item (s. _resolve_stock_sources). Fehlt sie (sehr alter
        # Zustand / noch kein Abruf), wird die effektive Zahl ehrlich als
        # „ESI" ausgewiesen statt eine Einfügung zu erfinden.
        src_map = getattr(self, "_bd_stock_src", None) or {}
        # SPALTENBESCHRIFTUNG ehrlich halten (Nutzer-Fund): bei EINGEFRORENEN
        # Plänen steht in der "ESI"-Spalte gar nicht der rohe ESI-Wert,
        # sondern max(Einfrier-Stand, live) je Item - der Einfrier-Stand hält
        # verbrauchtes Material bewusst fest. "Besitze (ESI)" wäre dort
        # schlicht falsch. Dieselbe Ehrlichkeits-Regel wie überall sonst:
        # jede angezeigte Zahl muss sagen, woher sie kommt.
        _is_frozen = bool(getattr(self, "_bd_frozen", None))
        _esi_hdr = (t("Owned ( frozen+live)") if _is_frozen
                    else t("Owned (ESI)"))
        if _is_frozen:
            _esi_hdr_tip = t(
                "FROZEN plan: this shows max(frozen state, live stock) \u2013 NOT the "
                "raw ESI value.\nThe frozen state records what you had bought on the "
                "freeze day; anything built since is credited live.\nCan therefore be "
                "higher than your real hangar. Reset: Tools \u2192 \u201eReset frozen "
                "stock\u201c.")
        else:
            _esi_hdr_tip = t(
                "Hangar stock per ESI \u2013 only the locations/characters of the "
                "chosen stock scope.\nWhat ESI does not see, you can paste on the right.")
        _hi = tbl.headerItem()
        if _hi is not None:
            _hi.setText(3, _esi_hdr)
            _hi.setToolTip(3, _esi_hdr_tip)
        _info_lbl = getattr(self, "_bd_mat_tab_info", None)
        if _info_lbl is not None:
            # NUR die Warnung, kein Dauertext mehr - und nur dann sichtbar.
            _zeilen_info = []
            if _is_frozen:
                _zeilen_info.append(
                    "\u26a0 " + t(
                        "FROZEN: the left stock column shows "
                        "max(frozen state, live)."))
            # FEHLBEDARF AUTOMATISCH (Nutzer-Wunsch Sitzung 12: "fuer den
            # Check-Shortfall-Knopf haette ich lieber eine staendige
            # automatische Loesung").
            #
            # WARUM ALS EIGENE ZEILE UND NICHT IN DER EINKAUFSLISTE: der
            # Nutzer will ausdruecklich, dass die Einkaufsliste NICHT wieder
            # waechst ("gekauft ist gekauft"). Ein real verschwundenes
            # Material darf ihn trotzdem nicht am Reaktor ueberraschen -
            # also warnen, ohne die Liste anzufassen.
            try:
                _fehl_auto = self._fehlbedarf_jetzt()
            except Exception:
                _fehl_auto = None          # Anzeige, nie kritisch
            if _fehl_auto:
                # KEIN BANNER MEHR (Nutzer 26.09.2026: "Dieser riesige
                # Informationstext ist unnoetig, den liest sowieso keiner.
                # Was fehlt, sieht man ja unten in der Liste"). Bei einem
                # Capital stand dort eine Liste von 51 Namen ueber der
                # Tabelle. Der Live-Fehlbedarf bleibt - in der ZEILE des
                # Materials (rot, "{fehlt} missing"), s. `_bd_fehl_live`.
                # FUER DIE TABELLE MERKEN: die Zeile des Materials soll den
                # Live-Fehlbedarf selbst tragen, nicht nur der Banner oben.
                self._bd_fehl_live = {int(_t): (int(_f or 0), int(_da or 0))
                                      for _t, _f, _rb, _da, *_ in _fehl_auto}
            else:
                self._bd_fehl_live = {}
            _verl_vor = getattr(self, "_bd_verlust", None) or {}
            if _verl_vor:
                _zeilen_info.append(
                    "\u26a0 " + t(
                        "{n} materials were already covered and are missing "
                        "now \u2013 check „{action}“ in the tools menu."
                    ).format(n=len(_verl_vor),
                             action=t("Buy missing again")))
            # REPROCESSING (1.0.9): hier NUR noch Warnungen. Die Schritte,
            # die Ersparnis und "warum nicht" standen als Textblock ueber der
            # Liste - Nutzer 19.09.2026: "komisch und ueberladen". Jetzt: das
            # Erz ist eine eigene Gruppe in der Liste (Status nennt Ausgang,
            # Ausbeute, Charakter), "warum nicht" steht im Tooltip des
            # Minerals, die Ersparnis in der Reprocessing-Karte.
            _rp = (plan or {}).get("reprocess")
            if _rp is not None:
                if _rp.get("grund") == "sde":
                    _zeilen_info.append(
                        "\u26a0 " + t("Reprocessing: no structure data \u2013 run "
                                      "\u201eLoad recipes\u201c once (Setup)."))
                elif _rp.get("grund") == "fehler":
                    _zeilen_info.append(
                        "\u26a0 " + t("Reprocessing could not be calculated \u2013 "
                                      "see fehler.log."))
            # AUSVERKAUFT / ZU WENIG AM HUB (nach "Neu berechnen", Orderbuch):
            # je Material "da von gebraucht". Ohne Ladder gibt es diese
            # Information nicht - dann steht hier nichts, statt etwas
            # Beruhigendes.
            _kz = self._knappheit_zeile(names)
            if _kz:
                _zeilen_info.append(_kz)
            _info_lbl.setText("\n".join(_zeilen_info))
            _info_lbl.setVisible(bool(_zeilen_info))
        # REST-BEDARF STATT GESAMT-BEDARF (Nutzer-Vorfall Sitzung 12).
        #
        # `buy` ist der Bedarf des GANZEN Plans, als finge man bei null an.
        # Wer die halbe Kette schon gebaut hat, liest dort weiter "noch 78
        # kaufen" - obwohl alles gedeckt ist. Genau das hat den Nutzer fast
        # zu unnoetigen Kaeufen gebracht.
        #
        # Die Zeilen-Mengen bleiben unveraendert (sie sind die Plan-Wahrheit),
        # aber der STATUS wird gegen den Rest-Bedarf gestellt: was fuer die
        # restlichen Runs gedeckt ist, meldet nicht mehr "kaufen".
        # `_fehlbedarf_jetzt` ist dieselbe Rechnung wie der Werkzeuge-Knopf -
        # zwei Wahrheiten waeren hier der schlimmste Ausgang.
        try:
            _rest_fehlt = {int(_r[0]): int(_r[1])
                           for _r in (self._fehlbedarf_jetzt() or [])}
            _rest_bekannt = True
        except Exception:
            _rest_fehlt, _rest_bekannt = {}, False
        # Erfindungsmaterial steht NIE im Fehlbedarf der offenen Runs (emm1035).
        from .mw_helpers import inv_material_ids as _imi1035
        from .mw_helpers import inv_kaufmenge as _ikm1035
        _inv_tids1035 = _imi1035(plan)
        # WAS DER RUNPLANER NOCH BAUT (Nutzer 26.09.2026: "ich will, dass
        # diese Runs nicht mehr einfach angezeigt werden, obwohl ich sie gar
        # nicht brauche"). Silicon Diborite stand mit "can be built - 13'019
        # units" da - Plan-Bedarf minus Bestand -, waehrend der Runplaner
        # 0 Runs offen hatte (39 geliefert, 27 laufend). Die Eigenbau-Zeile
        # zeigt jetzt die OFFENEN Runs x Stueck je Run; laufende Jobs
        # zaehlen dabei als gestartet (dieselbe Regel wie `_rest_budget` im
        # Runplaner: geliefert + laufend). Nur Anzeige - die Einkaufsliste
        # rechnet weiter ueber `_restbedarf_jetzt` / `_fehlbedarf_jetzt`.
        _rest_runs = None
        try:
            _rest_runs = self._rest_runs_jetzt()
        except Exception as _rr_e:
            self._log_exception("Materialien: offene Runs", str(_rr_e))
        _out_je_run = {}
        try:
            _rz = getattr(self, "_bd_recipes", None)
            for _t_o in (plan.get("build_runs") or {}):
                _bp_o = _rz.product_to_bp.get(_t_o) if _rz is not None else None
                if _bp_o:
                    _out_je_run[int(_t_o)] = int(_bp_o[2] or 1)
        except Exception:
            _out_je_run = {}
        # NACHLAUF-RUNS (emm646) - EINE Stelle fuer beide Reiter
        # (Materialien UND Runplaner), siehe `_nachlauf_fuer_plan`.
        # MIT DEM ECHTEN BESTAND, NICHT DEM EINFRIER-MERGE (emm1183, Nutzer
        # 02.12.2026: "laut Bauplan habe ich genug Material, es reichte aber
        # nicht"). GEMESSEN an seinem Plan: Fernite Alloy fuer 51 Runs
        # gekauft (5'096), die Knoepfe verlangten 58 (7 Nachlauf-Runs). Hier
        # ging `stock` hinein = max(Einfrier-Stand, live): mit jedem
        # gestarteten Job sank der Bedarf, der Bestand blieb bei 5'096 - die
        # Luecke (564) verschwand. DRITTES VORKOMMEN desselben Fehlers
        # (emm636, emm671 - dort fuer den Run planner behoben, dieser
        # Aufrufer gab die versteckende Zahl weiter). `None` -> die
        # Funktion holt `_bd_echter_bestand()`, wie der Run planner.
        _nachlauf, _nachkauf = self._nachlauf_fuer_plan(plan, None,
                                                        _rest_runs)
        _zusammen = self._zusammenlegen_fuer_plan(plan, _rest_runs)
        buy = plan.get("buy") or {}
        stock_used = plan.get("stock_used") or {}
        build_runs = plan.get("build_runs") or {}
        surplus = plan.get("surplus") or {}
        _root = getattr(self, "_bd_type", None)
        excluded_hit = plan.get("excluded_hit") or set()
        never_hit = plan.get("never_build_hit") or set()
        # Items ohne echte Sell-Order am Hub - der Preis ist dort nur eine
        # Schaetzung. Kommt aus dem Plan, wird NICHT hier neu abgeleitet
        # (Arbeitsregel 9: eine Wahrheit, eine Stelle).
        _nicht_kaufbar = plan.get("nicht_kaufbar") or set()
        _recipes = getattr(self, "_bd_recipes", None)
        # Gebauter Netto-Anteil je Item: Runs x Ausstoß - Überschuss. Ohne den
        # log der Tab: bei einem Item, das teils aus Bestand kommt und teils
        # GEBAUT wird, war "Benötigt" = nur der Bestandsanteil -> exakt gleich
        # "Besitze" -> fälschlich "genug ✓", während der Runplaner korrekt den
        # ungedeckten Rest als Reaktions-/Bau-Runs einplante (gemeldeter Bug:
        # "Materialien sagt alles da, Runplaner will trotzdem bauen").
        built_net = {}
        _enden_mat = self._bd_enden(_root, _recipes) if _root is not None else set()
        for tid, runs in build_runs.items():
            if tid in _enden_mat:
                continue          # das Endprodukt selbst ist kein "Material"
            out_qty = 1
            if _recipes is not None:
                bp = _recipes.product_to_bp.get(tid)
                if bp:
                    out_qty = int(bp[2]) or 1
            net = int(runs) * out_qty - int(surplus.get(tid, 0) or 0)
            if net > 0:
                built_net[tid] = net
        try:
            _stage_map = industry.reaction_stage_map(_recipes) if _recipes else {}
        except Exception:
            _stage_map = {}
        _react_products = (getattr(_recipes, "reaction_products", None) or set()) \
            if _recipes else set()
        _CAT_ORDER = ["Intermediate Reactions", "Composite Reactions",
                     # de_scan2: aus  (Kategorie-SCHLUESSEL, Anzeige via _kategorie_anzeige)
                     "Komponenten", "H\u00fcllen", "Fuel", "Tools", "PI",
                     # de_scan2: an
                     t("Datacores and decryptors"),
                     # de_scan4: aus - interner SCHLUESSEL (Kategorie/Stufe/Dict), Anzeige uebersetzt woanders
                     "Erz", "Mineralien", "Mond-Materialien", "Rohstoffe",
                     # de_scan4: an
                     # Markierung, keine Kategorie: Items, deren SDE-Gruppe
                     # (noch) fehlt. Eigener Kopf ganz unten, damit sie
                     # SICHTBAR bleiben (Arbeitsregel 6) statt faelschlich
                     # unter "Rohstoffe" zu stehen.
                     self.GRUPPE_UNBEKANNT]
        _CAT_RANK = {c: i for i, c in enumerate(_CAT_ORDER)}

        # EIGENE GRUPPEN fuer Fuel und Tools (Nutzer-Wunsch). Bisher landeten
        # Fuel Blocks und R.A.M. unter "Komponenten" - dabei sind es in der
        # Bau-Logik laengst eigene Kategorien (`_category_key` kennt
        # "fuel_blocks" und "tools"). Genau der Klassifizierer wird hier
        # wiederverwendet, statt eine zweite Einteilung zu erfinden.
        _catmap_disp = industry.item_category_map() or {}
        # Gruppen-Namen: derselbe Cache, den auch die Bau-Kategorien nutzen.
        _groups_disp = (getattr(self, "_bd_groups", None)
                        or getattr(self, "_bd_groups_cache", None) or {})

        def _category_for(tid):
            # EINE Wahrheit (Sitzung 20): die Einteilung steht seit dem Umbau
            # als `_bd_material_gruppe` an EINER Stelle - die Gruppen-Blacklist
            # im Bauplan benutzt genau dieselbe. Vorher lag sie nur hier als
            # geschachtelte Funktion; eine zweite Kopie waere ein zweiter
            # Wahrheitsstand gewesen.
            return self._bd_material_gruppe(
                tid, recipes=_recipes, groups=_groups_disp,
                stage_map=_stage_map, react_products=_react_products,
                catmap=_catmap_disp, inv_ids=_inv_ids)

        # INVENTION-MATERIAL (Datacores/Decryptoren): production_plan meldet
        # sie in EIGENEN Schluesseln, weil ihre Kosten bereits in `inv_cost`
        # stecken - sie duerfen nicht in `buy` landen, sonst zaehlt `mat_cost`
        # sie doppelt. Fuer die ANZEIGE sind sie aber ganz normales Material:
        # Bedarf, Bestand, Fehlmenge. Damit stehen sie automatisch auch im
        # Einkaufsfenster, das `self._bd_mat_rows` liest.
        _inv_buy = (plan or {}).get("inv_buy") or {}
        _inv_stock = (plan or {}).get("inv_stock_used") or {}
        _inv_ids = set(_inv_buy) | set(_inv_stock)
        # REPROCESSING (1.0.9, Weg B): Minerale, die das Erz deckt, stehen
        # weder in buy noch in build_runs - ohne diese Zeilen waeren sie aus
        # dem Reiter verschwunden (Nutzer-Befund 18.09.2026).
        _rp_deckt = {}
        # JE ERZ: was es liefert, Ausbeute, Charakter - fuer die Statusspalte
        # der Erz-Zeile (Nutzer 19.09.2026: Textblock ueber der Liste weg).
        _rp_erz_info = {}
        # JE MINERAL: das beste geprueft Erz und sein Aufpreis - Tooltip.
        _rp_warum_nicht = {}
        # ERZ, DESSEN MINERALE SCHON IM BESTAND LIEGEN (28.09.2026): nicht
        # mehr gebraucht, auch ohne Haken in Stufe 0.
        try:
            _rp_lage738 = self._erz_bestand_lage() or {}
            _rp_erz_bestand = {int(str(_k).split("|")[1])
                               for _k, _v in _rp_lage738.items()
                               if _v and int(_v[0]) == 0}
        except Exception:
            _rp_lage738 = {}
            _rp_erz_bestand = set()
        # TEILGEDECKT (emm738): je Erz (Restmenge, Gesamtmenge) ueber seine
        # Schritte - nur wenn wirklich etwas wegfaellt (0 < Rest < Gesamt).
        _rp_erz_teil = {}
        _rp_alle = (plan or {}).get("reprocess") or {}
        try:
            _cn_rp = {int(_c["character_id"]): (_c.get("character_name")
                                                or str(_c["character_id"]))
                      for _c in store.list_characters()}
        except Exception:
            _cn_rp = {}
        # GRATIS-ERZ (Blacklist = "bekomme ich"): steht nicht auf der
        # Einkaufsliste, aber der Nutzer muss sehen, WIEVIEL er bekommen
        # muss (Nutzer 19.09.2026: "wo sind denn hier die Compressed Ores?").
        _rp_gratis = {}
        for _st in (_rp_alle.get("schritte") or []):
            for _m, _q in (_st.get("deckt") or {}).items():
                _rp_deckt[int(_m)] = _rp_deckt.get(int(_m), 0) + int(_q or 0)
            if _st.get("art") == "unrefined":
                continue
            if _st.get("gratis"):
                _rp_gratis[int(_st.get("erz") or 0)] = (
                    _rp_gratis.get(int(_st.get("erz") or 0), 0) + int(_st.get("menge") or 0))
            _tlf738 = _rp_lage738.get(reprocess.schritt_key(_st))
            try:
                _rest738 = (int(_tlf738[0]) * int(_st.get("portion") or 0)
                            if _tlf738 is not None else int(_st.get("menge") or 0))
            except (TypeError, ValueError, IndexError):
                _rest738 = int(_st.get("menge") or 0)
            _e738 = int(_st.get("erz") or 0)
            _alt738 = _rp_erz_teil.get(_e738, (0, 0))
            _rp_erz_teil[_e738] = (_alt738[0] + _rest738,
                                   _alt738[1] + int(_st.get("menge") or 0))
            _rp_erz_info[int(_st.get("erz") or 0)] = (
                "\u267b \u2192 " + ", ".join(
                    f"{int(_q):,}".replace(",", "'") + " " + str((names or {}).get(_m) or _m)
                    for _m, _q in sorted((_st.get("deckt") or {}).items()))
                + f"  \u00b7  {float(_st.get('ausbeute') or 0) * 100.0:.1f} %"
                + f"  \u00b7  {_cn_rp.get(_st.get('char'), '?')}")
        for _m, _e in (_rp_alle.get("abgelehnt") or {}).items():
            if _e.get("erz") is None:
                continue
            if _e.get("markt_leer"):
                # MARKT LEER (emm491, Nutzer: "leider lassen die vorhandenen
                # market orders in Jita es nicht zu"): das Erz waere evtl.
                # sogar guenstiger - es liegt nur nicht genug am Hub. Der
                # Grund ist der Markt, nicht der Preis.
                _rp_warum_nicht[int(_m)] = t(
                    "Compressed ore checked: not enough {ore} on sell orders "
                    "at the hub - the rest stays bought as mineral.").format(
                    ore=str((names or {}).get(_e["erz"]) or _e["erz"]))
            elif _e.get("aufpreis_pct") is not None:
                _rp_warum_nicht[int(_m)] = t(
                    "Compressed ore checked: {ore} would be {pct} % more expensive "
                    "than buying the mineral.").format(
                    ore=str((names or {}).get(_e["erz"]) or _e["erz"]),
                    pct=f"{float(_e['aufpreis_pct']):+.0f}")
        all_ids = (set(buy) | set(stock_used) | set(built_net) | _inv_ids | set(_rp_deckt)
                   | set(_rp_gratis))
        rows = []
        # Die ZAHLEN dieser Funktion werden auch vom Einkaufsfenster gebraucht.
        # Sie dort aus den angezeigten Texten zurueckzulesen war ein Fehler:
        # die Tabelle kuerzt ("5.53M", "368.7k"), float() scheitert daran und
        # machte daraus 0 - im Fenster stand ueberall 0 (Nutzer-Screenshot).
        # Deshalb hier die Rohwerte hinterlegen (Arbeitsregel 9/10: dieselbe
        # Quelle, nicht die Anzeige davon).
        self._bd_mat_rows = rows
        # "WAR GEDECKT - JETZT FEHLEN X" (Nutzer-Vorfall Sitzung 12).
        # Der Nutzer hatte recht: wer einmal alles gekauft hat, KANN keinen
        # Fehlbedarf haben. Tritt trotzdem einer auf, ist es ein echter
        # Vorfall (weggeworfen, anderweitig verbaut) - und nur DANN darf die
        # Einkaufsliste ueberhaupt wieder wachsen.
        _verloren = {}
        # SPERRE BEI VERALTETEN JOB-DATEN.
        #
        # Die Verlust-Warnung ist nur so gut wie der Fortschritts-Stand. Weiss
        # die Rechnung nichts von schon gebauten Runs, haelt sie ALLE Runs fuer
        # offen - und meldet verbrauchtes Grundmaterial als "fehlt". Genau der
        # Fall, den der Nutzer beschrieben hat: "wenn ich ein Zwischenkomponent
        # gebaut habe, sind die Grundmaterialien weg, brauche sie aber nicht
        # mehr".
        #
        # Bei frischen Job-Daten stimmt die Rechnung (nachgerechnet: alle Runs
        # geliefert -> Grundmaterial wird NICHT mehr gebraucht, keine Warnung).
        # Sind die Daten alt, wird lieber GESCHWIEGEN als falsch gewarnt: ein
        # Fehlalarm sieht genauso aus wie ein echter Verlust und wuerde den
        # Nutzer zu unnoetigen Kaeufen bringen.
        import time as _t_frisch
        _jobs_ts = float(getattr(self, "_bd_jobs_ts", 0) or 0)
        _jobs_frisch = bool(_jobs_ts) and (_t_frisch.time() - _jobs_ts) < 600
        try:
            from eve_trader.ui.mw_helpers import war_gedeckt_status
            _gd_alt = set(getattr(self, "_bd_covered_once", None) or ())
            _neu_gd, _verl_roh = war_gedeckt_status(
                _rest_fehlt, _gd_alt, list(all_ids))
            if _rest_bekannt:
                self._bd_covered_once = _gd_alt | _neu_gd
            # ZWEI HUERDEN, gegen zwei verschiedene Fehlalarme:
            #  1) JOB-DATEN FRISCH? Sonst haelt die Rechnung schon gebaute
            #     Runs fuer offen und meldet VERBRAUCHTES Material als weg.
            #  2) BESTEHT DER FEHLBETRAG LANGE GENUG? CCP cacht Assets bis
            #     zu einer Stunde - frisch gekauftes Material ist in ESI noch
            #     nicht sichtbar und saehe sonst aus wie ein Verlust.
            #     Ein Fehlalarm direkt nach dem Einkauf wuerde zum
            #     Doppelkauf verleiten - genau das, was der Nutzer nicht will.
            from eve_trader.ui.mw_helpers import verlust_stabil
            _verl_stab, _seit_neu = verlust_stabil(
                _verl_roh if _jobs_frisch else {},
                getattr(self, "_bd_verlust_seit", None) or {},
                _t_frisch.time())
            self._bd_verlust_seit = _seit_neu
            _verloren = _verl_stab
        except Exception:
            _verloren = {}          # Anzeige, nie kritisch
        # Fuer den Nachkauf-Knopf merken: NUR echte Verluste, nie der
        # gewoehnliche Rest-Bedarf. Sonst waere der Knopf ein Weg, die
        # Einkaufsliste doch wieder wachsen zu lassen - genau das, was der
        # Nutzer nicht will.
        self._bd_verlust = dict(_verloren)
        # DATACORES/DECRYPTOREN, DIE GESTARTETE INVENTION-JOBS SCHON
        # VERBRAUCHT HABEN (emm431, ESI statt Haken): sie fallen aus Bedarf
        # und Einkaufsliste - so wie gebaute Runs beim Fertigungsmaterial.
        try:
            _inv_esi = self._inv_verbraucht_esi() if _inv_ids else {}
        except Exception as _ie:
            self._log_exception("Invention: ESI-Verbrauch", str(_ie))
            _inv_esi = {}
        for tid in all_ids:
            missing = (buy.get(tid, 0) or 0) + (_inv_buy.get(tid, 0) or 0)
            used = (stock_used.get(tid, 0) or 0) + (_inv_stock.get(tid, 0) or 0)
            built = built_net.get(tid, 0) or 0
            reprocessed = _rp_deckt.get(tid, 0) or 0
            gratis_q = _rp_gratis.get(tid, 0) or 0
            total = missing + used + built + reprocessed + gratis_q
            _inv_vb = 0
            if tid in _inv_ids and _inv_esi.get(tid):
                _inv_vb = min(int(_inv_esi[tid]), int(total))
                total -= _inv_vb
                missing = min(int(missing), int(total))
            if total <= 0 and not _inv_vb:
                continue
            has_recipe = False
            if _recipes is not None:
                has_recipe = (tid in _recipes.product_to_bp
                             or tid in (getattr(_recipes, "reaction_products", None) or ()))
            reason = None
            # GRUND-KENNUNG statt Emoji-Praefix (Sitzung 16): frueher stand
            # vor dem Text ein Zeichen (\U0001F6AB / \U0001F527), an dem die
            # Faerbung weiter unten haengt. Mit dem Emoji-Umbau fiel es weg
            # und die Faerbung griff ins Leere. Die Kennung ist unsichtbar
            # und uebersteht jede Uebersetzung.
            grund_art = None
            if tid in excluded_hit:
                grund_art = "blacklist"
                reason = t("On the blacklist (\u201ealready have it\u201c, recipe "
                           "structure tab) - therefore NEVER built, not even with "
                           "\u201eBuild everything yourself: ON\u201c. Untick it there to make "
                           "it buildable again.")
            elif tid in never_hit:
                grund_art = "kein_bp"
                reason = t("Blueprint category in \u201eMy blueprints\u201c (recipe "
                           "structure tab) not marked as owned - the tool assumes you do "
                           "not have the blueprint/reaction formula and therefore buys, "
                           "even with \u201eBuild everything yourself: ON\u201c (cannot build "
                           "what you do not own). If you really have it: tick the matching "
                           "category there.")
            elif not has_recipe:
                reason = t("No recipe of its own in the SDE (real raw material/commodity) "
                           "- cannot be built, MUST be bought.")
                if tid in _nicht_kaufbar:
                    # SCHLIMMSTER FALL: nicht kaufbar UND nicht baubar. Das
                    # muss der Nutzer VOR dem Einkauf sehen, nicht vor dem
                    # leeren Marktfenster.
                    reason += t("\n\u26d4 AND there is no sell order for it at the chosen "
                                "hub. The price above is an estimate (ESI average), not an "
                                "offer - you will not be able to buy it there.")
            elif tid in _nicht_kaufbar:
                # AM HUB NICHT KAUFBAR (Nutzer, Sitzung 14: "aber mit vermerk
                # dazu in Rezeptstruktur sollte etwas stehen"). Ohne den
                # Vermerk staende hier ploetzlich BAUEN, ohne erkennbaren
                # Grund - und beim naechsten Scan, wenn wieder Orders da
                # sind, waere es stillschweigend wieder KAUFEN.
                reason = t("There is NO sell order for this item at the chosen "
                           "hub. The plan therefore builds it itself instead of planning a "
                           "purchase you could not make.\nThe price in the cost is an "
                           "estimate (ESI average), not an offer. As soon as someone sells "
                           "at the hub again, the normal cost comparison decides.")
            _si = src_map.get(tid) or {}
            _used_q = stock.get(tid, 0) or 0
            rows.append({"tid": tid, "name": names.get(tid, f"#{tid}"),
                        "total": total, "owned": _used_q,
                        "missing": missing, "built": built, "reason": reason,
                        "reprocessed": reprocessed,
                        "gratis": gratis_q,
                        "grund_art": grund_art,
                        "category": _category_for(tid),
                        # Herkunfts-Bausteine: ohne src_map fällt alles auf
                        # „ESI" zurück (kein erfundener Einfüge-Wert).
                        "src": _si.get("src", "esi"),
                        "q_esi": int(_si.get("esi", _used_q) or 0),
                        "q_manual": _si.get("manual"),
                        "q_job": int(_si.get("job", 0) or 0),
                        "inv_esi": int(_inv_vb)})
        rows.sort(key=lambda r: (_CAT_RANK.get(r["category"], 99),
                                 -r["missing"], r["name"]))
        # Daten fuer die Deckungs-Balken; angehaengt wird erst nach
        # setSortingEnabled(), weil das Sortieren Zell-Widgets verwirft.
        _bar_data = {}
        # GRUPPEN nach Kategorie, in der Reihenfolge der Produktionskette.
        tbl.clear()
        tbl.setHeaderLabels([t("Material"), t("Category"), t("Required"),
                             t("Owned"), t("Pasted"), t("Missing"),
                             t("Status")])
        _groups, _gstat = {}, {}
        # WAS STECKT SCHON IN LAUFENDEN JOBS? (Nutzer 25.09.2026, Silicon
        # Diborite.) Reine Auskunft - die Rechnung bleibt unberuehrt
        # (Nutzer-Entscheid: "koennen wir 2 und 3 kombinieren?", also
        # anzeigen statt umrechnen). Quelle ist dieselbe wie beim Runplaner
        # (`_bd_active_jobs_map`), damit nicht zwei Stellen verschieden
        # zaehlen.
        try:
            from .mw_helpers import laufend_verbraucht as _mwh_lv
            _lauf_runs = {}
            for _t_l, _js_l in ((getattr(self, "_bd_active_jobs_map", None)
                                 or {}).items()):
                _n_l = sum(int(_j.get("runs") or 0) for _j in (_js_l or []))
                if _n_l > 0:
                    _lauf_runs[int(_t_l)] = _n_l
            _lauf_verbr = _mwh_lv(plan.get("build_runs") or {},
                                  plan.get("build_mats") or {}, _lauf_runs)
            # GESPEICHERTER PLAN (emm422): seine zugeordneten laufenden Jobs
            # zaehlen in der Rechnung schon als erledigt - der Satz "der Plan
            # zaehlt den Bedarf weiter, hake ab" waere dort falsch.
            if getattr(self, "_bd_open_plan_id", None):
                _lauf_verbr = {}
        except Exception as _lv_e:
            _lauf_verbr = {}
            self._log_exception("Materialien: laufend verbraucht", str(_lv_e))
        # ESI HINKT HINTERHER (emm424, Nutzer: "die Warnung finde ich gut"):
        # Jobs, die NACH dem ESI-Bestandsstand gestartet wurden, haben ihr
        # Material im Spiel schon verbraucht, der Bestand hier zeigt es noch.
        # Nur Auskunft an der Zeile, keine Zahl aendert sich.
        try:
            from .mw_helpers import lag_verbrauch as _mwh_lag
            _rec_l = getattr(self, "_bd_recipes", None)

            def _mats_l(pid, act):
                if _rec_l is None or act not in (1, 9, 11):
                    return None
                _bp_l = (getattr(_rec_l, "product_to_bp", None) or {}).get(int(pid))
                if not _bp_l:
                    return None
                return (getattr(_rec_l, "bp_materials", None) or {}).get(
                    (_bp_l[0], _bp_l[1]))
            _lag_verbr = _mwh_lag(getattr(self, "_bd_active_jobs_alle", None) or {},
                                  getattr(self, "_bd_esi_stock_ts", None), _mats_l)
        except Exception as _lg_e:
            _lag_verbr = {}
            self._log_exception("Materialien: ESI-Verzug", str(_lg_e))

        def _baubereit(tid):
            """True, wenn die Zutaten fuer die geplanten Runs dieses Items
            JETZT im Bestand liegen - dann kann der Job sofort starten.

            Nutzer-Wunsch (Sitzung 8): "wenn wir genuegend Materialien haben
            um die fehlenden Komponenten zu bauen, soll 'kann gebaut werden'
            stehen und gruen sein" - und auf Nachfrage: "es soll GENAU
            passen, ich will so guenstig wie moeglich bauen". Deshalb wird
            gegen `plan["build_mats"]` geprueft - die EXAKTEN Mengen (inkl.
            ME, je Job gerundet), mit denen der Plan selbst rechnet. EINE
            Quelle (Arbeitsregel 9), nichts nachgebaut, nichts doppelt.
            Grenze der Zusage: haengt eine Zutat SELBST am Bau (Ferrogel
            wartet auf Ferrofluid), ist das Item NICHT startbereit - gruen
            darf nichts versprechen, was erst nach einem anderen Job stimmt
            (genau die Kette des Ferrofluid-Vorfalls)."""
            mats = (plan.get("build_mats") or {}).get(tid)
            if not mats:
                return False
            # NUTZER-VORFALL (Sitzung 8, 805 Ferrogel): der Gesamtbestand
            # enthaelt den PIPELINE-Anteil (laufende/fertige, noch nicht
            # abgelieferte Jobs) - fuer die Einkaufsliste richtig ("ein
            # laufender Run ist ein Run"), fuer die SOFORT-Start-Zusage
            # falsch: der Reaktor-Inhalt liegt nicht im Hangar. Ingame stand
            # 830/1'635, das Tool sagte "genug". Die Zusage rechnet deshalb
            # NUR mit dem, was wirklich im Lager liegt.
            # ... UND BEIM EINGEFRORENEN PLAN GRIFF DER ABZUG NIE (emm691):
            # `_bd_virt_stock` ist dort absichtlich leer, abgezogen wurde
            # also null - exakt die emm679-Falle, nur hier in der
            # POSITIVEN Zusage statt im Warnhinweis. Seit Sitzung 8 war
            # dieser Fix fuer seine (durchweg eingefrorenen) Plaene
            # wirkungslos.
            # Jetzt DIESELBEN Quellen wie `_startblocker_fuer_zeile`
            # (Regel 9: Zusage und Warnung sind EINE Frage mit zwei
            # Vorzeichen - rechnen sie verschieden, koennen "kann sofort
            # starten" und "wartet auf ..." gleichzeitig dastehen):
            # echter Bestand (ohne Einfrier-Merge, nach fremden
            # Reservierungen) minus die Pipeline, die es in beiden
            # Faellen gibt.
            # LEER BLEIBT LEER (Regel 3): liefert der echte Bestand nichts,
            # gibt es keine gruene Zusage - NICHT auf den Einfrier-Merge
            # zurueckfallen, der haelt absichtlich auch Verbrauchtes fest.
            # Nur ein ABSTURZ der Rechnung faellt auf den alten Weg zurueck
            # (dann lieber die alte Unschaerfe als gar keine Anzeige).
            try:
                _lag_s = self._bd_echter_bestand() or {}
            except Exception:
                _lag_s = stock
            _virt = (getattr(self, "_bd_pipeline_live", None)
                     or getattr(self, "_bd_virt_stock", None) or {})
            for m, jq in mats:
                if build_runs.get(m):
                    return False          # Zutat haengt selbst am Bau
                _lager = (int(_lag_s.get(m, 0) or 0)
                          - int(_virt.get(m, 0) or 0))
                if _lager < jq:
                    return False
            return True

        for _c in _CAT_ORDER:
            if not any(r["category"] == _c for r in rows):
                continue
            _g = QTreeWidgetItem(tbl, [self._kategorie_anzeige(_c),
                                       self._kategorie_anzeige(_c), "", "", "", "", ""])
            # SCHLUESSEL AM KNOTEN: der Fortschrittsbalken schlug die Gruppe
            # ueber text(0) nach - seit die Anzeige uebersetzt ist, ist das
            # nicht mehr der Schluessel. Der Schluessel haengt als Daten dran.
            _g.setData(1, Qt.UserRole, _c)
            _gf = _g.font(0); _gf.setBold(True); _g.setFont(0, _gf)
            _g.setForeground(0, QColor(theme.CYAN))
            _groups[_c] = _g
            _gstat[_c] = [0, 0, 0.0, 0.0, 0]   # gedeckt, gesamt, ist, soll, im Bau
        n_missing = 0
        n_built = 0
        for i, r in enumerate(rows):
            owned = r["owned"]
            built = r.get("built", 0)
            # NOCH ZU BAUEN statt URSPRUENGLICH GEPLANT (Sitzung 13).
            # `built` stammt aus plan["build_runs"] und ist bei EINGEFRORENEN
            # Plaenen der Stand vom Einfrier-Tag. `owned` ist live. Der Reiter
            # zeigte deshalb "Rest wird gebaut 7'321", waehrend zwei Spalten
            # weiter links 3'700 besessen und 3'661 fehlend standen - zwei
            # Zahlen fuer dieselbe Sache auf EINEM Bildschirm (Nutzer-Fund
            # mit Screenshot). Gerechnet wird jetzt aus DENSELBEN Zahlen wie
            # die MISSING-Spalte, damit die Zeile in sich stimmt.
            _noch_bauen = max(0, int(r["total"]) - int(owned))
            # OFFENE RUNS statt Plan-minus-Bestand (s. `_rest_runs` oben):
            # geliefert und laufend sind abgezogen, gedeckelt auf den Plan.
            _offen_runs = None
            _lauf_runs = 0
            if _rest_runs is not None and int(r["tid"]) in _rest_runs:
                _lauf_runs = sum(
                    int(_j.get("runs") or 0) for _j in
                    ((getattr(self, "_bd_active_jobs_map", None) or {})
                     .get(int(r["tid"])) or []))
                _offen_runs = max(0, int(_rest_runs[int(r["tid"])]) - _lauf_runs)
                _noch_bauen = _offen_runs * int(_out_je_run.get(int(r["tid"]), 1))
            if not stock:
                status_txt, status_col = t("Subtract assets needed"), theme.MUTED
            elif (r.get("gratis", 0) or 0) > 0:
                # ERZ AUF DER BLACKLIST: wird gestellt, nicht gekauft - die
                # Zeile zeigt die Menge, zaehlt aber nirgends als fehlend.
                status_txt = t("on blacklist \u2013 provided, not bought")
                status_col = theme.VIOLET
            elif (r.get("reprocessed", 0) or 0) > 0 and r["missing"] <= 0 and built <= 0:
                # GEDECKT DURCH REPROCESSING (1.0.9, Weg B): nicht "genug" -
                # im Hangar liegt noch nichts, das Erz muss erst durch die
                # Anlage. Die Zeile sagt, woher es kommt.
                status_txt = t("from reprocessing \u267b \u00b7 {n} units").format(
                    n=f"{int(r['reprocessed']):,}".replace(",", "'"))
                status_col = theme.GREEN_BRIGHT
                r["reason"] = t("Covered by reprocessing compressed ore (run planner, "
                                "stage 0) \u2013 nothing to buy. Once the ore is "
                                "reprocessed and ticked there, the minerals must lie "
                                "in stock.")
            elif r["missing"] <= 0 and built <= 0:
                _virt_n = int(_virt_tab.get(r["tid"], 0) or 0)
                if _virt_n > 0:
                    # NUTZER-VORFALL (805 Ferrogel): "genug" stimmte nur
                    # inklusive Pipeline - im Hangar lagen 830 von 1'635.
                    # Ehrlich trennen: gedeckt ja, aber X davon stecken noch
                    # in laufenden/fertigen Jobs und liegen erst nach der
                    # ABLIEFERUNG im Hangar. Ausserdem landet der Output der
                    # Reaktionen in der REAKTIONS-Struktur - ggf. umziehen.
                    status_txt = t("enough \u2713 \u00b7 {n} of them in build").format(
                        n=f"{min(_virt_n, int(owned)):,}".replace(",", "'"))
                    status_col = theme.CYAN
                    r["reason"] = t("Covered \u2013 but {n} units are still in running/"
                                    "finished jobs (pipeline) and only land in the hangar "
                                    "after delivery. For the SHOPPING LIST that rightly "
                                    "counts (nothing to rebuy!); for the JOB START it has "
                                    "to be delivered first and possibly moved to the build "
                                    "structure.").format(
                        n=f"{min(_virt_n, int(owned)):,}".replace(",", "'"))
                else:
                    status_txt = t("enough \u2713")
                status_col = status_col if _virt_n > 0 else theme.GREEN
                if _virt_n <= 0:
                    status_txt, status_col = t("enough \u2713"), theme.GREEN
            elif r["missing"] <= 0:
                # nichts zu KAUFEN - aber der Rest über dem Bestand wird laut
                # Plan selbst GEBAUT (Runplaner). Vorher stand hier fälschlich
                # "genug ✓", weil der gebaute Anteil in "Benötigt" fehlte.
                # NUTZER-FUND: "Rest wird gebaut" klang so, als h\u00e4tte man
                # schon Bestand - bei owned=0 wird aber die GANZE Menge
                # gebaut, da ist kein "Rest".
                _runs_hint = ""
                if _offen_runs is not None:
                    _runs_hint = " \u00b7 " + t("{r} of {n} runs open").format(
                        r=_offen_runs,
                        n=int((plan.get("build_runs") or {}).get(int(r["tid"]), 0) or 0))
                    if _lauf_runs > 0:
                        _runs_hint += " \u00b7 " + t("{n} running").format(n=_lauf_runs)
                if _offen_runs == 0 and int(r["tid"]) in (
                        getattr(self, "_bd_vorstufen_fertig", None) or set()):
                    # NICHT MEHR GEBRAUCHT (28.09.2026): alle Verbraucher im
                    # Plan sind erledigt - die restlichen Runs braucht niemand.
                    status_txt = t("not needed any more \u2713")
                    status_col = theme.GREEN
                    r["reason"] = t("Everything in this plan that uses this item is "
                                    "already built or running - the remaining runs "
                                    "are not needed. Nothing to buy, nothing to start.")
                elif _offen_runs == 0 and _nachlauf.get(int(r["tid"])):
                    # SACKGASSE AUFGELOEST (emm646): die geplanten Runs sind
                    # aufgebraucht, das Erzeugnis ist verbaut, und die
                    # naechste Stufe braucht mehr. Frueher stand hier
                    # "nothing left to build" - und der Nutzer stand im
                    # Spiel vor dem leeren Reaktor.
                    _nn = int(_nachlauf[int(r["tid"])])
                    status_txt = t("{n} more run(s) needed").format(n=_nn)
                    status_col = theme.AMBER
                    r["reason"] = t(
                        "All planned runs of this item are done, but the next "
                        "stage has used up the output and needs more. Start "
                        "{n} more run(s) - the shopping list cannot help here, "
                        "this plan builds the item itself.").format(n=_nn)
                elif _offen_runs == 0:
                    # NICHTS MEHR ZU BAUEN: alle Runs geliefert oder gestartet.
                    # Vorher stand hier "can be built - 13'019 units" (Nutzer
                    # 26.09.2026) - eine Zahl, die vom Bauen nichts wusste.
                    status_txt = t("nothing left to build \u2713") + _runs_hint
                    status_col = theme.GREEN
                    r["reason"] = t("Every planned run of this item is delivered or "
                                    "running according to ESI (or ticked in the run "
                                    "planner). Nothing to buy, nothing to start.")
                elif _baubereit(r["tid"]):
                    # Zutaten liegen KOMPLETT im Bestand -> Job kann sofort
                    # starten. Helleres Gruen als "genug" (das hier ist eine
                    # Handlungs-Zusage, kein blosser Deckungs-Status).
                    status_txt = t("can be built \u2713 \u00b7 {n} units").format(
                        n=f"{int(_noch_bauen):,}".replace(",", "'")) + _runs_hint
                    status_col = theme.GREEN_BRIGHT
                    r["reason"] = t("All ingredients for the planned runs are in stock "
                                    "NOW \u2013 the build job can be started right away "
                                    "(see run planner). Nothing to buy.")
                elif owned > 0:
                    status_txt = t("still to build \u00b7 {n} units").format(
                        n=f"{int(_noch_bauen):,}".replace(",", "'")) + _runs_hint
                    status_col = theme.BLUE
                    r["reason"] = t("Stock covers part of it, the rest is BUILT per plan "
                                    "(see run planner) \u2013 nothing to buy here.")
                else:
                    status_txt = t("will be built \u00b7 {n} units").format(
                        n=f"{int(_noch_bauen):,}".replace(",", "'")) + _runs_hint
                    status_col = theme.BLUE
                    r["reason"] = t("Built entirely per plan (see run planner) \u2013 "
                                    "nothing to buy, no stock needed.")
                n_built += 1
            elif int(r["tid"]) in _inv_tids1035:
                # ERFINDUNGSMATERIAL (emm1035): der Fehlbedarf der offenen
                # Runs kennt es nicht - "steht dort nicht" heisst hier NICHT
                # "gedeckt". Es zaehlt die eigene Fehlmenge, dieselbe Zahl,
                # die die Einkaufsliste nimmt (`inv_kaufmenge`).
                _ik1035 = int(_ikm1035(r.get("missing", 0), r.get("total", 0),
                                       r.get("owned", 0)) or 0)
                if _ik1035 <= 0:
                    status_txt, status_col = t("enough \u2713"), theme.GREEN
                elif owned > 0:
                    status_txt = t("partly \u2013 {n} still to buy").format(
                        n=f"{_ik1035:,}".replace(",", "'"))
                    status_col = theme.AMBER
                    n_missing += 1
                else:
                    status_txt = t("missing completely \u2013 buy {n}").format(
                        n=f"{_ik1035:,}".replace(",", "'"))
                    status_col = theme.RED
                    n_missing += 1
            elif _nachlauf.get(int(r["tid"])) or _nachkauf.get(int(r["tid"])):
                # emm646: gedeckt waere hier falsch - es fehlt etwas, das
                # bisher niemand verlangt hat.
                _nn2 = int(_nachlauf.get(int(r["tid"]), 0))
                if _nn2:
                    status_txt = t("{n} more run(s) needed").format(n=_nn2)
                    r["reason"] = t(
                        "The planned runs are used up and the output is gone - "
                        "start {n} more run(s).").format(n=_nn2)
                else:
                    _nk2 = int(_nachkauf.get(int(r["tid"]), 0))
                    status_txt = t("{n} still to buy").format(
                        n=f"{_nk2:,}".replace(",", "'"))
                    r["reason"] = t(
                        "Nobody builds this item, and the remaining runs need "
                        "more than is in stock.")
                status_col = theme.AMBER
                n_missing += 1
            elif _rest_bekannt and int(r["tid"]) not in _rest_fehlt:
                # FUER DIE RESTLICHEN RUNS GEDECKT. Der Gesamt-Bedarf oben
                # sagt zwar noch "es fehlt etwas", aber das bezieht sich auf
                # Runs, die laengst gebaut oder in der Bauschleife sind.
                # Hier steht deshalb, was WIRKLICH gilt - sonst kauft der
                # Nutzer nach, was er nicht braucht.
                status_txt = t("covered for the remaining runs \u2713")
                status_col = theme.GREEN
            elif int(r["tid"]) in _verloren:
                # WAR SCHON EINMAL GEDECKT und fehlt jetzt. Das ist eine
                # andere Aussage als "noch nicht gekauft": hier ist wirklich
                # etwas passiert (weggeworfen, anderweitig verbaut). Der
                # Nutzer soll das SEHEN und nicht mit einem gewoehnlichen
                # Kauf-Posten verwechseln - nur an dieser Stelle darf die
                # Einkaufsliste ueberhaupt wieder wachsen, und auch dann nur
                # auf seinen Klick ("gekauft ist gekauft").
                status_txt = t("was covered \u2013 {n} missing now").format(
                    n=f"{int(_verloren[int(r['tid'])]):,}".replace(",", "'"))
                status_col = theme.RED
                n_missing += 1
            elif owned > 0:
                # teilweise vorhanden - ein Teil ist "gratis" (Bestand), der Rest
                # muss noch dazugekauft werden. Eigene Farbe (Orange), damit klar
                # ist: nicht bei NULL, nur eben nicht ganz genug.
                status_txt = t("partly \u2013 {n} still to buy").format(
                    n=f"{int(_rest_fehlt.get(int(r['tid']), r['missing'])):,}"
                      .replace(",", "'"))
                status_col = theme.AMBER
                n_missing += 1
            else:
                # komplett nichts davon vorhanden (oder außerhalb der verknüpften
                # Bau-/Reaktions-Struktur bzw. -Charaktere, siehe Info-Text oben).
                status_txt = t("missing completely \u2013 buy {n}").format(
                    n=f"{int(r['missing']):,}".replace(",", "'"))
                status_col = theme.RED
                n_missing += 1
            # WARUM ES "FEHLT", OBWOHL NICHTS FEHLT (Nutzer 25.09.2026):
            # steckt ein Teil davon in JETZT laufenden Jobs, ist es im Spiel
            # schon verbraucht - der Plan zaehlt seinen Bedarf aber weiter
            # mit, weil das Erzeugnis noch nicht da ist. Nur eine Auskunft,
            # die Zahlen bleiben unveraendert.
            _lv_n = int(_lauf_verbr.get(int(r["tid"]), 0) or 0)
            if _lv_n > 0 and (int(r["missing"]) > 0 or int(built or 0) > 0):
                status_txt += " · " + t("{n} in running jobs").format(
                    n=f"{_lv_n:,}".replace(",", "'"))
                r["reason"] = ((r.get("reason") or "") + "\n\n" + t(
                    "{n} units of this are already used up by jobs that are "
                    "RUNNING right now – in game the material is gone, "
                    "but their output is not in the hangar yet, so the plan "
                    "keeps counting the need. Nothing is really missing "
                    "here. The number stays as it is on purpose (better to "
                    "buy too much than too little); tick the running rows in "
                    "the run planner to take their material out of the "
                    "list.").format(n=f"{_lv_n:,}".replace(",", "'"))).strip()
            # ESI-VERZUG (emm424): nur wo Bestand gezeigt wird - genau dort
            # taeuscht ein "covered", wenn ein frischer Job es schon frass.
            _lag_n = int(_lag_verbr.get(int(r["tid"]), 0) or 0)
            if _lag_n > 0 and owned > 0:
                _lag_txt = f"{min(_lag_n, int(owned)):,}".replace(",", "'")
                status_txt += " · \u26a0 " + t(
                    "up to {n} used since the stock check").format(n=_lag_txt)
                status_col = theme.AMBER
                r["reason"] = ((r.get("reason") or "") + "\n\n" + t(
                    "ESI reports your hangar only about once an hour. Jobs "
                    "started after the last stock check have already used up "
                    "to {n} of this in game - the stock shown here may not be "
                    "there any more. Nothing is recalculated; check in game "
                    "before you rely on it.").format(n=_lag_txt)).strip()
            # ZUSAMMENLEGEN (emm648): die Summe reicht, aber kein
            # einzelner Charakter hat genug - ein EVE-Job sieht nur den
            # Hangar seines Charakters. Als ZUSATZ, nie statt einer
            # anderen Meldung: es ist ein Handgriff, kein Mangel.
            _zl = (_zusammen or {}).get(int(r["tid"]))
            if _zl:
                # de_scan4: aus - BEGRUENDUNG: `_zl['fehlt']` ist der
                # interne KARTENSCHLUESSEL aus zusammenlegen_noetig()
                # (mw_helpers); angezeigt wird die Zahl, eingebettet in
                # die t()-Texte direkt hier (emm696).
                status_txt += " · " + t(
                    "consolidate {n} from {who}").format(
                        n=f"{int(_zl['fehlt']):,}".replace(",", "'"),
                        who=str(_zl["bester"]))
                status_col = theme.AMBER
                r["reason"] = ((r.get("reason") or "") + "\n\n" + t(
                    "You have enough in total ({ges}), but spread over "
                    "several characters - the biggest holder is {who} with "
                    "{hat}. A job in EVE can only use the hangar of the "
                    "character running it, so move {n} over first. Nothing "
                    "to buy.").format(
                        ges=f"{int(_zl['gesamt']):,}".replace(",", "'"),
                        who=str(_zl["bester"]),
                        hat=f"{int(_zl['bester_menge']):,}".replace(",", "'"),
                        n=f"{int(_zl['fehlt']):,}".replace(",", "'"))).strip()
                # de_scan4: an
            if int(r.get("inv_esi") or 0) > 0:
                _ie_txt = f"{int(r['inv_esi']):,}".replace(",", "'")
                status_txt += " · " + t("{n} used by started invention jobs").format(
                    n=_ie_txt)
                r["reason"] = ((r.get("reason") or "") + "\n\n" + t(
                    "ESI shows invention jobs of this plan started after it was "
                    "frozen - they have already used {n} of this. It no longer "
                    "counts as needed and is not on the shopping list.").format(
                        n=_ie_txt)).strip()
            if r.get("grund_art") == "blacklist":
                # Blacklist ist der einzige Grund, den "Alles selbst bauen" NICHT
                # überstimmen kann - eigene, klar sichtbare Farbe statt normalem Rot.
                status_txt = t("on blacklist \u2013 never built")
                status_col = theme.VIOLET
            elif (r.get("grund_art") == "kein_bp"
                  and not (_rest_bekannt
                           and int(r["tid"]) not in _rest_fehlt)):
                # "Meine Blueprints"-Kategorie nicht als besessen markiert - auch
                # das überstimmt "Alles selbst bauen" nicht (kann ja nicht ohne
                # eigene Blaupause bauen). Eigene Farbe (Cyan), damit man's von
                # Blacklist UND von "wirklich kein Rezept" unterscheiden kann.
                #
                # NICHT MEHR UNBEDINGT (emm718, Nutzer 25.10.2026, Gallente-1-
                # Buendel: "Materials Tab zeigt wieder ich haette intermediate
                # reactions nicht, ja logisch habe ich nicht mehr es ist alles
                # verbaut bereits zu composite Reactions"). URSACHE: weil die
                # Blaupausen-Kategorie "Intermediate Reactions" hier nicht als
                # besessen markiert ist, kauft der Plan sie statt sie zu bauen
                # (`never_build_hit`, production_plan) - und die KOMPLETTE
                # Planmenge (170.5k) landet in `buy`, ohne jeden Bezug zum
                # REST-Bedarf. Die Zeile weiter oben (`elif _rest_bekannt and
                # tid not in _rest_fehlt`) hatte laengst richtig erkannt: der
                # einzige Verbraucher (Composite Reactions) ist fertig, also
                # wird nichts mehr gebraucht - aber dieser Block hier
                # ueberschrieb das UNBEDINGT mit "Blueprint not marked as
                # owned", jedesmal, ganz gleich ob gerade etwas fehlte oder
                # nicht. Jetzt gilt die Kein-BP-Meldung nur noch, wenn der
                # Rest-Bedarf (`_rest_fehlt`, dieselbe Rechnung wie die
                # Einkaufsliste) das Item WIRKLICH noch listet - ist er
                # bekannt und sagt "nicht drin", bleibt die vorher korrekt
                # gesetzte Zeile (z. B. "covered for the remaining runs ✓")
                # stehen. Ist der Rest-Bedarf NICHT bekannt (`_rest_bekannt`
                # False, z. B. kein gerechneter Plan), greift die alte
                # Meldung unveraendert - safe Richtung: lieber einmal zu viel
                # "Blueprint not marked as owned" als eine echte Luecke
                # verschweigen.
                status_txt = t("Blueprint not marked as owned")
                status_col = theme.CYAN
            # ---- Herkunft getrennt ausweisen (Nutzer-Kernwunsch) -----------
            # Bisher stand hier EINE Spalte „Besitze", in der der eingefügte
            # Wert den ESI-Wert still überschrieb. Jetzt: beide Quellen als
            # eigene Spalten, die tatsächlich benutzte fett/farbig, die
            # abgelöste gedämpft - und „Genutzt" als die Zahl, mit der der
            # Plan rechnet (inkl. Pipeline aus laufenden/fertigen Jobs).
            _is_manual = (r.get("src") == "manuell")
            _q_esi, _q_man, _q_job = r["q_esi"], r.get("q_manual"), r["q_job"]
            if not stock:
                esi_txt, man_txt = "\u23f3 \u2026", "\u23f3 \u2026"
            else:
                esi_txt = f"{int(_q_esi):,}".replace(",", "'")
                man_txt = ("\u2013" if _q_man is None
                           else f"{int(_q_man):,}".replace(",", "'"))
            _dim, _act = QColor(theme.MUTED), QColor(theme.CYAN)
            esi_col = _dim if (_is_manual or not _q_esi) else QColor(theme.TEXT)
            man_col = _act if _is_manual else _dim
            _job_hint = ""
            if _q_job:
                _job_hint = (
                    "\n\u2795 " + t("{n} units from running/finished jobs (pipeline) - "
                                     "they ALWAYS count, whichever source wins (job "
                                     "output is in no hangar).").format(
                        n=f"{int(_q_job):,}".replace(",", "'")))
            esi_tip = ((t("Frozen state, merged with the live stock (max per item).")
                        if _is_frozen else
                        t("Hangar stock per ESI in the chosen scope."))
                       + (t("\nCurrently NOT used \u2013 the pasted stock is newer.")
                          if _is_manual else t("\nThis source counts right now."))
                       + _job_hint)
            man_tip = (t("Pasted quantity (panel on the right).")
                       if _q_man is not None else
                       t("Nothing was pasted for this item."))
            if _q_man is not None:
                man_tip += (t("\nThis source counts right now.") if _is_manual else
                            t("\nSuperseded \u2013 the ESI data is fresher. Can be "
                              "forced with \u201ePermanent\u201c."))
            man_tip += _job_hint
            _src_word = (t("pasted") if _is_manual
                         else (t("frozen+live") if _is_frozen else "ESI"))
            _src_qty = int(_q_man or 0) if _is_manual else int(_q_esi)
            used_tip = (t("The plan calculates with this.\nSource: ") + _src_word
                        + " (" + f"{_src_qty:,}".replace(",", "'") + ")"
                        + _job_hint)
            # FEHLT statt GENUTZT (Nutzer: "ich will wissen, wie viele
            # Materialien mir fehlen"). "Genutzt" wiederholte im Wesentlichen
            # den Bestand; die offene Menge musste man sich aus Benoetigt
            # minus Bestand selbst ausrechnen.
            _missing_q = max(0, int(r["total"]) - int(_src_qty))
            if (r.get("gratis", 0) or 0) > 0:
                _missing_q = 0          # wird gestellt - fehlt nicht
            # EIGENBAU MIT BEKANNTEN OFFENEN RUNS: die Spalte zeigt, was der
            # Runplaner noch baut - nicht Plan minus Bestand (Nutzer
            # 26.09.2026). Der Tooltip nennt die Herkunft.
            _bau_hint = ""
            if (_offen_runs is not None and r["missing"] <= 0
                    and int(built or 0) > 0):
                _missing_q = int(_noch_bauen)
                _bau_hint = "\n" + t("Still to build for the open runs: {n} "
                                     "({r} runs open, delivered and running "
                                     "runs deducted).").format(
                    n=f"{int(_noch_bauen):,}".replace(",", "'"), r=_offen_runs)
            # FEHLT HEISST FEHLT (27.09.2026, s. mw_helpers.fehlt_spalte): die
            # Spalte zeigt mindestens, was fuer DIESEN Plan wirklich fehlt -
            # auch wenn der Hangar voll ist, weil andere Plaene reserviert haben.
            from eve_trader.ui.mw_helpers import fehlt_spalte
            _fl_sp = (getattr(self, "_bd_fehl_live", None) or {}).get(int(r["tid"]))
            _missing_q, _miss_live = fehlt_spalte(
                _missing_q, (_fl_sp[0] if _fl_sp else 0))
            miss_txt = ("\u2013" if _missing_q <= 0
                        else f"{_missing_q:,}".replace(",", "'"))
            if int(r["tid"]) in _rp_erz_bestand:
                # Nutzer 28.09.2026: "ich habe das compressed Ore zu
                # Mineralien verarbeitet" - die Minerale liegen da, das Erz
                # braucht der Plan nicht mehr (reprocess.schritte_durch_bestand).
                _missing_q, _miss_live, miss_txt = 0, False, "\u2013"
                status_txt = t("not needed \u2013 its minerals are already in stock \u2713")
                status_col = theme.GREEN
                r["reason"] = t("Every mineral this ore was planned for is already "
                                "in stock for this plan (reprocessed or bought). "
                                "The ore is no longer needed and not on the "
                                "shopping list.")
            elif (int(r["tid"]) in _rp_erz_teil
                  and 0 < _rp_erz_teil[int(r["tid"])][0]
                  < _rp_erz_teil[int(r["tid"])][1]):
                # TEILGEDECKT (emm738, Nutzer 27.10.2026: "jetzt will die
                # Shopping-Liste die wieder kaufen ... die Materialien sind
                # ja gedeckt"): ein Teil der Minerale liegt schon im Lager,
                # das Erz muss nur noch den Rest decken - volle Portionen.
                _rm738, _gm738 = _rp_erz_teil[int(r["tid"])]
                _missing_q = max(0, int(_rm738) - int(_src_qty))
                _miss_live = False
                miss_txt = ("\u2013" if _missing_q <= 0
                            else f"{_missing_q:,}".replace(",", "'"))
                status_txt = t("\u267b only {rest} of {total} still needed "
                               "\u2013 the other minerals are already in "
                               "stock").format(
                    rest=f"{int(_rm738):,}".replace(",", "'"),
                    total=f"{int(_gm738):,}".replace(",", "'"))
                status_col = theme.AMBER
                r["reason"] = t("Most of the minerals this ore was planned for "
                                "are already in stock for this plan. Only the "
                                "remainder has to be bought and reprocessed "
                                "(whole batches); the shopping list counts "
                                "only this remainder.")
            # DIE FARBE FOLGT DER AUSSAGE (Sitzung 17, Nutzer: "es sieht auf
            # den ersten Blick so aus, als haette ich nicht alles - dabei
            # habe ich es, weil ich es noch bauen werde"). Die Spalte rechnet
            # stur Benoetigt minus Bestand; was der Plan SELBST baut, stand
            # deshalb bernsteinfarben da, obwohl nichts zu kaufen ist.
            # GEDECKT = gruen, egal ob aus dem Bestand oder aus Eigenbau.
            # Bernstein/Rot bleibt dem vorbehalten, was wirklich fehlt.
            _gedeckt = status_col in (theme.GREEN, theme.GREEN_BRIGHT, theme.BLUE)
            if _missing_q <= 0:
                miss_col = theme.MUTED
            elif _gedeckt and not _miss_live:
                miss_col = theme.GREEN
            else:
                miss_col = theme.AMBER
            used_tip = (t("What still has to be procured after deducting your stock "
                          "(buy or build).\n")
                        + t("Required ") + f"{int(r['total']):,}".replace(",", "'")
                        + " \u2212 " + _src_word + " "
                        + f"{_src_qty:,}".replace(",", "'")
                        + " = " + f"{_missing_q:,}".replace(",", "'")
                        + _job_hint + _bau_hint)
            # GROSSE ZAHLEN KUERZEN (Nutzer): 21'957'687 -> 21.96M. Der
            # exakte Wert steht im Tooltip der jeweiligen Zelle, es geht also
            # keine Information verloren.
            _exact = {}

            def _sq(_v, _col):
                _exact[_col] = f"{int(_v):,}".replace(",", "'")
                return self._short_qty(_v)
            # LIVE-FEHLBEDARF IN DER ZEILE SELBST (Sitzung 16).
            # Der eingefrorene Bestand zeigt max(eingefroren, live) - das ist
            # richtig fuer den EIGENEN Verbrauch (die Einkaufsliste darf nicht
            # wieder aufreissen). Aber jeder Schwund DANACH versteckt sich
            # dahinter, egal woher er kommt: anderer Plan, anderer Charakter,
            # in einen Contract gelegt. Der Anlassfall war Letzteres - die
            # Zeile sagte "noch zu bauen 4'730", waehrend im Hangar 96 lagen,
            # und der Nutzer suchte stundenlang. Deshalb traegt die Zeile den
            # LIVE-Stand mit, wenn er den Bedarf nicht deckt - rot, nicht zu
            # ueberlesen.
            _fl = (getattr(self, "_bd_fehl_live", None) or {}).get(int(r["tid"]))
            if _fl and _fl[0] > 0:
                # DIE ZAHL HIESS "LIVE" UND WAR ES NICHT (Nutzer-Befund
                # 25.09.2026): sie kommt aus `_bd_opts["stock"]`, und das ist
                # bei einem eingefrorenen Plan max(eingefroren, live). Bei ihm
                # stand deshalb "LIVE: only 9'913 on hand", waehrend im Hangar
                # 198 lagen - er hat gesucht. Genau die Fehlerklasse aus
                # Sitzung 9: eine Zahl traegt einen Namen, der etwas anderes
                # meint. Die Rechnung bleibt (max ist gewollt, sonst reisst
                # die Einkaufsliste fuer laengst gekauftes Material wieder
                # auf) - nur der Name wird ehrlich, und der ECHTE Hangar-Stand
                # steht daneben, wenn er abweicht.
                _echt = int((getattr(self, "_bd_live_stock", None) or {})
                            .get(int(r["tid"]), _fl[1]) or 0)
                status_txt = (t("\u26a0 counted {da} \u2013 {fehlt} missing "
                                "for the remaining runs").format(
                    da=f"{_fl[1]:,}".replace(",", "'"),
                    fehlt=f"{_fl[0]:,}".replace(",", "'"))
                              + ("" if _echt >= int(_fl[1]) else
                                 "  \u00b7  " + t("really in the hangar: {n}")
                                 .format(n=f"{_echt:,}".replace(",", "'")))
                              + "  \u00b7  " + status_txt)
                status_col = theme.RED
            # WIEVIEL DAVON IST SCHON VERGEBEN? (Nutzer, Sitzung 19)
            # In der Spalte OWNED stand der ROHE Bestand, in der roten
            # LIVE-Zeile daneben der Bestand NACH Abzug der Reservierungen
            # anderer Plaene - "1'266 vorhanden" und "only 0 on hand"
            # nebeneinander. Beide Zahlen stimmen, der Widerspruch war nur
            # nicht erklaert. Reine Anzeige: an der Deckungslogik und an der
            # Einkaufsliste aendert sich NICHTS (dort gilt weiter "gekauft
            # ist gekauft"; verbaute Grundmaterialien duerfen nicht wieder
            # auf die Liste).
            _res_row = int((getattr(self, "_bd_reserved_applied", None)
                            or {}).get(int(r["tid"]), 0) or 0)
            _esi_zelle = (_sq(int(_q_esi), 3)
                          if esi_txt not in ("\u2013", "?") else esi_txt)
            if _res_row > 0 and 3 in _exact:
                # IN DEN TOOLTIP, NICHT IN DIE ZELLE (Nutzer, Sitzung 19).
                # Erst stand " (53.1k reserved)" in der Spalte - die ist zu
                # schmal, es wurde zu "53.1k (53.1k r...". Ein Emoji als
                # Kuerzel verbietet aa285 zu Recht. Der Tooltip traegt die
                # Zahl ungekuerzt, die Spalte bleibt lesbar.
                _exact[3] = _exact[3] + t(", of which {n} reserved by other "
                                          "build plans").format(
                    n=f"{_res_row:,}".replace(",", "'"))
            # UND WIEVIEL BESITZT DU INSGESAMT? (Nutzer, Sitzung 20:
            # "Tritanium 20'076'549 besitze ich - ich weiss nicht, woher
            # diese Zahlen im Tool kommen.") Die Spalte zaehlt nur, was an
            # den Strukturen DIESES Plans liegt; der Rest ist unsichtbar.
            # Dass eine Zahl kleiner ist als der eigene Besitz, muss die
            # Zeile sagen - sonst sieht es aus, als haette das Werkzeug den
            # Bestand verloren. Im Dialog gibt es die Unterscheidung
            # ("0 - not on site") laengst, hier fehlte sie.
            # WO LIEGT ES? (emm1170, Discord-Wunsch) - aus dem letzten Abruf
            # von Stock locations, einmal je Fuellen berechnet. Ist die Seite
            # noch nie geladen worden, bleibt der Tooltip, wie er war (der
            # Rechtsklick "Where is it?" laedt sie).
            if "_orte1170" not in locals():
                try:
                    from .. import lagerorte as _lo1170
                    _ld1170 = getattr(self, "_lager_daten", None) or {}
                    _orte1170 = _lo1170.orte_je_item(
                        _ld1170.get("zeilen"), _ld1170.get("ort_namen"))
                except Exception as _e1170:
                    _orte1170 = {}
                    self._log_exception("Materials: Orte", str(_e1170))
            _ol1170 = _orte1170.get(int(r["tid"])) or []
            if _ol1170 and 3 in _exact:
                _exact[3] = (_exact[3] + "\n" + t(
                    "Where it lies (Stock locations, last load):")
                    + "".join("\n  \u00b7 " + _n1170 + ": "
                              + f"{_m1170:,}".replace(",", "'")
                              for _n1170, _m1170 in _ol1170[:5])
                    + (("\n  " + t("\u2026 and {n} more location(s)").format(
                        n=len(_ol1170) - 5)) if len(_ol1170) > 5 else ""))
            _ges_row = int((_besitz_gesamt or {}).get(int(r["tid"]), 0) or 0)
            if _ges_row > int(_q_esi) and 3 in _exact:
                _exact[3] = _exact[3] + t(
                    " \u2013 you own {n} in total, the rest is not at this "
                    "plan's structures").format(
                        n=f"{_ges_row:,}".replace(",", "'"))
            # ERZ-ZEILE: Ausgang, Ausbeute, Charakter vor dem Kaufstatus;
            # MINERAL-ZEILE: "warum kein Erz" als Tooltip des Status.
            _rp_zeile = _rp_erz_info.get(int(r["tid"]))
            if _rp_zeile:
                status_txt = _rp_zeile + "  \u00b7  " + status_txt
            _rp_wn = _rp_warum_nicht.get(int(r["tid"]))
            if _rp_wn:
                r["reason"] = ((r.get("reason") + "\n") if r.get("reason") else "") + _rp_wn
            cells = [r["name"], self._kategorie_anzeige(r["category"]),
                    _sq(int(r["total"]), 2),
                    _esi_zelle,
                    man_txt,
                    _sq(_missing_q, 5) if _missing_q > 0 else miss_txt,
                    status_txt]
            # STATUS + KATEGORIE SORTIERBAR (Nutzer). Nach TEXT zu sortieren
            # waere sinnlos: "genug" kaeme vor "Rest wird gebaut", und
            # "Composite" vor "Intermediate" - die Kette stuende auf dem Kopf.
            # Deshalb NumericItem mit einem RANG.
            # Status-Reihenfolge wie gewuenscht: was fehlt zuerst, dann was
            # gebaut wird, zuletzt was gedeckt ist.
            # RANG AUS DER FARBE, NICHT AUS DEM TEXT (Sitzung 17). Vorher:
            # `"fehlt" in status_txt.lower()` - seit der Status uebersetzt ist,
            # fand das auf Englisch nichts ("partly - ... still to buy"), und
            # fehlendes Material rutschte beim Sortieren nach UNTEN. Die Farbe
            # traegt dieselbe Aussage in jeder Sprache.
            if status_col in (theme.RED, theme.AMBER, theme.VIOLET):
                _st_rank = 0          # muss beschafft werden -> nach oben
            elif status_col in (theme.BLUE, theme.GREEN_BRIGHT):
                _st_rank = 1          # laeuft ueber die eigene Produktion
            else:
                _st_rank = 2          # gedeckt -> nach unten
            _cells_out = []
            for col, text in enumerate(cells):
                if col == 1:
                    # Kategorie nach Ketten-RANG, nicht alphabetisch.
                    it = NumericItem(text, _CAT_RANK.get(r["category"], 99))
                elif col == 6:
                    # Leerer Text: der Balken traegt die Aussage, das Item
                    # nur den Sortier-Rang.
                    it = NumericItem("", _st_rank)
                    it.setData(Qt.UserRole, status_txt)
                else:
                    it = QTableWidgetItem(text)
                if col >= 2:
                    it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                if col == 1:
                    it.setForeground(QColor(theme.MUTED))
                if col == 3:
                    it.setForeground(esi_col)
                    it.setToolTip(esi_tip)
                if col == 4:
                    it.setForeground(man_col)
                    if _is_manual:
                        _f = it.font(); _f.setBold(True); it.setFont(_f)
                    it.setToolTip(man_tip)
                if col == 5:
                    it.setForeground(QColor(miss_col))
                    if _missing_q > 0:
                        _f = it.font(); _f.setBold(True); it.setFont(_f)
                    it.setToolTip(used_tip)
                if col in _exact:
                    it.setToolTip((it.toolTip() + "\n" if it.toolTip() else "")
                                  + t("Exact: ") + _exact[col])
                if col == 6:
                    it.setForeground(QColor(status_col))
                    if r.get("reason"):
                        it.setToolTip(r["reason"])
                if col == 0:
                    it.setData(Qt.UserRole, r["tid"])
                    icon = self._table_icon(r["tid"])
                    if icon:
                        it.setIcon(icon)
                _cells_out.append(it)
            # Knoten an seine Kategorie-Gruppe haengen. Ohne passende Gruppe
            # kommt er auf die oberste Ebene - so verschwindet nie eine Zeile.
            _par = _groups.get(r["category"])
            _node = QTreeWidgetItem(_par if _par is not None else tbl)
            for _ci, _src_it in enumerate(_cells_out):
                _node.setText(_ci, _src_it.text())
                _node.setTextAlignment(_ci, _src_it.textAlignment())
                _node.setForeground(_ci, _src_it.foreground())
                _node.setFont(_ci, _src_it.font())
                if _src_it.toolTip():
                    _node.setToolTip(_ci, _src_it.toolTip())
            _node.setData(0, Qt.UserRole, r["tid"])
            _node.setData(6, Qt.UserRole + 1, _st_rank)
            # (emm1211) die EXAKTE Fehlmenge fuer "-> Shopping list".
            _node.setData(5, Qt.UserRole,
                          int(_missing_q) if _missing_q and _missing_q > 0 else None)
            _ic0 = self._table_icon(r["tid"])
            if _ic0:
                _node.setIcon(0, _ic0)
            if _par is not None:
                _s = _gstat[r["category"]]
                _s[1] += 1
                # EIGENBAU ZAEHLT ALS GEDECKT (Nutzer-Entscheid 26.09.2026,
                # "Punkt 3 einfuehren"): seit MISSING bei Eigenbau-Zeilen
                # die offenen Runs zeigt, stand eine Kategorie, die man
                # komplett selbst baut, mit "0 / 11 covered" in Rot da -
                # obwohl nichts zu KAUFEN fehlt. Der Balken beantwortet
                # jetzt die Frage "muss ich noch etwas kaufen?": eine
                # Zeile, die der Plan selbst baut (_gedeckt, gruen), ist
                # gedeckt und wird getrennt als "im Bau" gezaehlt.
                _im_bau = bool(_gedeckt and _missing_q > 0)
                if not _missing_q or _im_bau:
                    _s[0] += 1
                if _im_bau:
                    _s[4] += 1
                    _s[2] += float(r["total"])
                else:
                    _s[2] += float(min(int(_src_qty), int(r["total"])))
                _s[3] += float(r["total"])
            # STATUS AN DER ZEILE MERKEN (26.09.2026): `_bd_mat_rows` traegt
            # ihn fuer Pruefungen und Nachzuege - dieselbe Zeichenkette wie
            # der Balken, keine zweite Rechnung.
            r["status"] = status_txt
            # Daten fuer den Deckungs-Balken merken - angehaengt wird er
            # ERST NACH setSortingEnabled(), s. unten.
            _bar_data[int(r["tid"])] = (
                int(min(100, max(0, round(int(_src_qty)
                                          / max(1, int(r["total"])) * 100)))),
                status_txt, status_col, used_tip)
        tbl.setSortingEnabled(True)
        # DECKUNGS-BALKEN erst JETZT anhaengen (Nutzer: "weniger wie eine
        # Excel-Tabelle, mehr wie ein Spiel"). WICHTIG: nach
        # setSortingEnabled() - das sortiert die Zeilen um und verwirft dabei
        # gesetzte Zell-Widgets. Deshalb wird die Zeile ueber die Item-Id
        # gesucht statt ueber den Schleifenindex.
        from PySide6.QtWidgets import QProgressBar as _QPB

        def _apply_bars():
            """Deckungs-Balken (neu) an die Zeilen haengen.

            MUSS nach JEDEM Sortieren erneut laufen. Qt sortiert die ITEMS um,
            laesst die ZELL-WIDGETS aber an ihrem alten Zeilenindex stehen -
            danach zeigt der Balken die Aussage einer FREMDEN Zeile. Genau das
            ist passiert, als die Status-Spalte sortierbar wurde: der Nutzer
            sah "teilweise - noch 94 kaufen" neben einer Zeile, zu der
            "Rest wird gebaut - 7'699 Stk" gehoerte.
            Die Zuordnung laeuft ueber die type_id aus Spalte 0, nie ueber den
            Schleifenindex.
            """
            _nodes = []
            for _gi in range(tbl.topLevelItemCount()):
                _g = tbl.topLevelItem(_gi)
                _nodes.append(_g)
                for _ci in range(_g.childCount()):
                    _nodes.append(_g.child(_ci))
            for _node in _nodes:
                _tid0 = _node.data(0, Qt.UserRole)
                if _tid0 is None:
                    # GRUPPENZEILE: Fortschritt der ganzen Kategorie.
                    _s = _gstat.get(_node.data(1, Qt.UserRole) or _node.text(0))
                    if not _s or not _s[1]:
                        continue
                    _pct = int(min(100, max(0, round(
                        _s[2] / max(1.0, _s[3]) * 100))))
                    _stxt = t("{a} / {b} covered").format(a=_s[0], b=_s[1])
                    _scol = (theme.GREEN if _s[0] == _s[1]
                             else theme.AMBER if _s[0] else theme.RED)
                    _stip = t("{a} of {b} materials of this category are fully "
                              "covered.").format(a=_s[0], b=_s[1])
                    if _s[4]:
                        _stxt += "  \u00b7  " + t("{n} being built").format(n=_s[4])
                        _stip += "\n" + t(
                            "{n} of them are built by this plan itself \u2013 "
                            "nothing to buy, the open runs are in the run "
                            "planner.").format(n=_s[4])
                else:
                    _d = _bar_data.get(_tid0)
                    if not _d:
                        continue
                    _pct, _stxt, _scol, _stip = _d
                _bar = _QPB()
                _bar.setRange(0, 100); _bar.setValue(_pct)
                _bar.setTextVisible(True); _bar.setFormat(_stxt)
                _bar.setFixedHeight(20)
                # Diese Balken entstehen auch NACH dem zentralen
                # Umbruch-Lauf neu (bei jedem Sortieren) - deshalb selbst
                # umbrechen, sonst zieht der Tooltip sich ueber die volle
                # Fensterbreite.
                _bar.setToolTip(t("{pct} % covered\n").format(pct=_pct) + _stip)
                self._wrap_tooltips(_bar)
                _bar.setStyleSheet(
                    f"QProgressBar{{background:{theme.schleier(0.05)}; "
                    f"border:none; border-radius:{theme.RAD_KLEIN}; color:{_scol}; "
                    # (emm1169, Discord-Wunsch 23.11.2026: Status-Schrift
                    # zu klein) dieselbe Groesse wie die anderen Spalten.
                    f"font-size:{theme.FS_BASE}; text-align:center;}}"
                    f"QProgressBar::chunk{{background:{theme.schleier(0.10)}; "
                    f"border-radius:{theme.RAD_KLEIN};}}")
                tbl.setItemWidget(_node, 6, _bar)
        _apply_bars()
        # Nach jedem Klick auf eine Spaltenueberschrift neu zuordnen.
        _hdr_mat = tbl.header()
        # Auch hier: nur die EIGENE alte Verbindung loesen (disconnect()
        # ohne Argument toetet Qts internes Sortieren, s. Capital-Fund).
        # NUR AM SELBEN KOPF LOESEN (pruefe.py beim Nutzer 27.09.2026:
        # "RuntimeWarning: libpyside: Failed to disconnect ... _alt_mat"):
        # nach einem Neuaufbau ist die Tabelle neu, der alte Slot hing am
        # ALTEN Kopf - dort gibt es nichts zu loesen, PySide warnte nur.
        _alt_mat = getattr(self, "_mat_bars_sort_slot", None)
        if (_alt_mat is not None
                and getattr(self, "_mat_bars_sort_kopf", None) is _hdr_mat):
            try:
                _hdr_mat.sortIndicatorChanged.disconnect(_alt_mat)
            except (TypeError, RuntimeError):
                pass
        # WIEDEREINTRITTS-SCHUTZ (Sitzung 16): `_apply_bars` setzt fuer jede
        # Zeile ein Widget. Laeuft waehrenddessen erneut ein Sortier-Signal
        # ein, ruft es sich selbst - im Betrieb faellt das nicht auf (der
        # Nutzer klickt nicht schnell genug), im Testlauf mit
        # `processEvents()` schon: die b-Suite blieb an genau dieser Stelle
        # haengen. Kostet nichts und kann nur helfen.
        def _sort_slot(*_a):
            if getattr(self, "_mat_bars_laeuft", False):
                return
            self._mat_bars_laeuft = True
            try:
                _apply_bars()
            finally:
                self._mat_bars_laeuft = False

        self._mat_bars_sort_slot = _sort_slot
        self._mat_bars_sort_kopf = _hdr_mat
        _hdr_mat.sortIndicatorChanged.connect(self._mat_bars_sort_slot)
        # Startzustand: nach Kategorie gruppiert. Wer nach Status sortiert,
        # bekommt weiterhin "fehlt zuerst" - ein Klick auf "Kategorie" holt
        # die Gruppierung zurueck.
        # Sortiert INNERHALB der Gruppen - die Gliederung bleibt erhalten.
        tbl.sortByColumn(1, Qt.AscendingOrder)
        # ZUGEKLAPPT starten (Nutzer: "wegen Ueberflutung von Informationen").
        # Man sieht die Kategorien mit ihrem Fortschrittsbalken und klappt
        # gezielt auf, was einen interessiert - statt 51 Zeilen auf einmal.
        # WICHTIG: der Zustand pro Gruppe bleibt ueber "Neu berechnen"
        # erhalten, sonst waere jede Aenderung ein Rueckschritt.
        _open_before = getattr(self, "_bd_mat_open_groups", None)
        for _gi2 in range(tbl.topLevelItemCount()):
            _g2 = tbl.topLevelItem(_gi2)
            _g2.setExpanded(bool(_open_before) and _g2.text(0) in _open_before)

        def _remember_open(*_a):
            self._bd_mat_open_groups = {
                tbl.topLevelItem(_i).text(0)
                for _i in range(tbl.topLevelItemCount())
                if tbl.topLevelItem(_i).isExpanded()}
        if not getattr(self, "_bd_mat_expand_connected", False):
            tbl.itemExpanded.connect(_remember_open)
            tbl.itemCollapsed.connect(_remember_open)
            self._bd_mat_expand_connected = True
        # SPALTEN NUR ZEIGEN, WENN SIE ETWAS AUSSAGEN (Nutzer-Linie).
        # MUSS nach dem Aufbau von `rows` stehen - beim ersten Versuch stand
        # es im Kopfbereich und knallte als UnboundLocalError; der
        # Aufbau-Test hat es sofort gemeldet.
        # "Kategorie" ist Kontext, kein Wert. "Eingefuegt" ist ohne
        # Einfuegung eine Spalte voller Striche.
        # KATEGORIE WIEDER SICHTBAR (Nutzer: "Materialien-Tab wirkt
        # ueberladen, kann man nach Reaktionen/Komponenten aufteilen?").
        # Sichere Zwischenloesung statt Umbau auf einen Baum: die Zeilen sind
        # ohnehin schon nach Kategorie sortiert (s. rows.sort weiter oben) -
        # mit sichtbarer Spalte stehen gleichartige Materialien erkennbar
        # beieinander, ohne dass an Sortierung, Balken oder Einfuege-Panel
        # etwas geaendert werden muss.
        tbl.setColumnHidden(1, False)
        # setColumnHidden(False) stellt die FRUEHERE Breite wieder her - und
        # die kann 0 sein, wenn die Spalte vorher versteckt war. Dann waere
        # sie zwar "sichtbar", aber null Pixel breit (Nutzer: "es sieht alles
        # aus wie vorher"). Deshalb eine Mindestbreite erzwingen.
        if tbl.columnWidth(1) < 60:
            tbl.setColumnWidth(1, 165)
        tbl.setColumnHidden(4, not any(r.get("q_manual") is not None
                                       for r in rows))
        # `_autosize_once` ist auf QTableWidget zugeschnitten (rowCount).
        # Fuer den Baum die Spalten einmalig selbst bemessen.
        _sz_key = f"mat_tree_{id(tbl)}"
        if _sz_key not in self._sized and tbl.topLevelItemCount():
            for _c in range(tbl.columnCount()):
                tbl.resizeColumnToContents(_c)
                tbl.setColumnWidth(_c, max(tbl.columnWidth(_c) + 18, 80))
            self._sized.add(_sz_key)
        # STATUS-Spalte fuellt den Rest der Breite. Sie wird sonst nach INHALT
        # bemessen - und der Fortschrittsbalken ist ein Zell-WIDGET, das dabei
        # nicht mitzaehlt. Ergebnis war eine gequetschte Spalte, in der der
        # Text abgeschnitten wurde (Nutzer zog sie jedes Mal von Hand breit).
        # Nach _autosize_once gesetzt, sonst ueberschreibt das die Vorgabe.
        from PySide6.QtWidgets import QHeaderView as _QHV
        _mh = tbl.header()
        _mh.setSectionResizeMode(6, _QHV.Stretch)
        # Kein setMinimumSectionSize - s. Blueprints-Tab: es holt versteckte
        # Spalten zurueck. Stattdessen die Ausblendung danach bestaetigen.
        tbl.setColumnHidden(4, not any(r.get("q_manual") is not None
                                       for r in rows))
        if status_lbl is not None:
            if not stock:
                status_lbl.setText(t(
                    "\u2139 No stock data yet - \u201e Subtract assets\u201c above "
                    "normally runs automatically on opening."))
            else:
                _n_man = sum(1 for r in rows if r.get("src") == "manuell")
                _txt = t("{types} material types \u00b7 {buy} to buy \u00b7 {build} "
                         "will be built \u00b7 {stock} covered from stock \u2713").format(
                    types=len(rows), buy=n_missing, build=n_built,
                    stock=len(rows) - n_missing - n_built)
                # Herkunft NICHT verschweigen: wenn eingefügte Zahlen mitspielen,
                # muss das in der Kopfzeile stehen, nicht nur in den Spalten.
                if _n_man:
                    _txt += t(" \u00b7 {n} of them from PASTED stock").format(
                        n=_n_man)
                elif getattr(self, "_bd_manual_stock", None):
                    _txt += t(" \u00b7 pasted stock present, but superseded "
                              "(ESI data is fresher)")
                status_lbl.setText(_txt)
        return n_missing

    # ZIELZEIT JE STUFE (Nutzer 24.09.2026: "wie lange moechtest du
    # Reactions fahren? -> Regler 1-24 h / Tage / Wochen"). Die Werte sind
    # STUNDEN; 0 heisst "so schnell wie moeglich" (die Stufe wird dann nur
    # gestrafft, s. industry.schedule_build). Die Auswahl deckt den Abend
    # (4-12 h), die Nacht bis zum naechsten Abend (16-24 h) und das
    # Wochenende ab - laenger als eine Woche plant niemand einen Bauabend.
    # OBERGRENZE EINE WOCHE (Nutzer 24.09.2026: "bis 1 Woche hoch"). Die
    # Untergrenze ist keine feste Zahl, sondern die GEMESSENE Mindestdauer
    # der Stufe - s. `_runplan_ziel_feld`.
    _RUNPLAN_ZIEL_MAX = 168
    # Die sechs Stufen, wie schedule_build sie nennt. Reihenfolge = Bau-
    # reihenfolge, damit die Auswahl oben genauso steht wie der Plan unten.
    _RUNPLAN_STUFEN = ("fuel", "unrefined", "reaction_1", "reaction_2",
                       "component", "end")

    def _runplan_erledigt_pflegen(self, key, an):
        """Die abgehakten RUNS je (Stufe, Item) nachfuehren.

        Der Haken-Schluessel traegt die Charakter-ID (`stufe|cid|item`).
        Wechselt der Nutzer die Bau-Charaktere und drueckt "Apply", verteilt
        der Planer neu - die alten Schluessel zeigen dann ins Leere, und die
        abgehakten Runs standen wieder als offen da (Nutzer 24.09.2026:
        "jetzt weiss ich nicht mehr, was ich bauen muss, bis die ESI
        aktualisiert"). Was der Haken WIRKLICH sagt, ist "so viele Runs
        dieses Items habe ich gestartet" - ohne Charakter. Genau das steht
        hier, und daraus werden die Haken nach einer Umverteilung wieder
        aufgebaut.
        """
        _rk = getattr(self, "_bd_runplan_runs_by_key", None) or {}
        _paar = _rk.get(key)
        if not _paar:
            return          # Charakter- und Reprocessing-Zeilen tragen keine Runs
        _tid, _runs = int(_paar[0]), int(_paar[1] or 0)
        if _runs <= 0:
            return
        _stufe = str(key).split("|")[0]
        _erl = getattr(self, "_bd_runplan_erledigt", None)
        if _erl is None:
            _erl = {}
            self._bd_runplan_erledigt = _erl
        _k = f"{_stufe}|{_tid}"
        _alt = int(_erl.get(_k, 0) or 0)
        if an:
            _erl[_k] = max(0, _alt + _runs)
        else:
            # NUTZER LOEST DEN HAKEN (emm417, "Oxygen Fuel Block wird
            # staendig angehakt obwohl ich nichts anhacke"): ein ALTER
            # Ueberhang (z. B. aus einer frueheren Verteilung mit mehr
            # Runs) trug den Haken sonst bei JEDEM Neuaufbau wieder ein -
            # der ESI-Autorefresh baut alle paar Minuten neu, Abhaken
            # senkte den Rest nur um die Zeilen-Runs, und solange Rest >=
            # Zeilen-Runs blieb, kam der Haken zurueck (haken_nachtragen).
            # Deshalb KAPPEN auf das, was WIRKLICH noch angehakt ist:
            # die Summe der Runs aller noch gehakten Zeilen dieses Items
            # dieser Stufe. Haken-Zeilen, deren Schluessel der aktuelle
            # Aufbau nicht kennt, zaehlen 0 - der Rest wird dadurch
            # hoechstens KLEINER, also wird hoechstens MEHR gekauft
            # (Regel 3, sichere Richtung).
            _chk = getattr(self, "_bd_runplan_checked", None) or set()
            _summe = 0
            for _k2 in _chk:
                if _k2 == key:
                    continue
                _p2 = _rk.get(_k2)
                if (_p2 and int(_p2[0]) == _tid
                        and str(_k2).split("|")[0] == _stufe):
                    _summe += max(0, int(_p2[1] or 0))
            _erl[_k] = min(max(0, _alt - _runs), _summe)
        # Zeitpunkt je Item mitfuehren (emm336): beim Setzen der juengste
        # Haken, ist nichts mehr erledigt, faellt er weg.
        _ets = getattr(self, "_bd_runplan_erledigt_ts", None)
        if _ets is None:
            _ets = {}
            self._bd_runplan_erledigt_ts = _ets
        if an:
            import time as _t_erl
            _ets[_k] = max(float(_ets.get(_k, 0) or 0), _t_erl.time())
        elif _erl[_k] <= 0:
            _ets.pop(_k, None)

    # ZIELZEIT GEHOERT ZUM PLAN (emm563, Nutzer 16.10.2026: "standardmaessig
    # beim Erstellen eines Bauplanes ist die Runplaner-Zeit immer auf 'so
    # schnell wie moeglich' gestellt? sollte so" - und: "lieber im 1.1.4
    # Patch schon drin"). Bis 1.1.3 stand sie GLOBAL in den Einstellungen
    # (`bau_runplan_ziel`/`_std`): wer sie in EINEM Plan auf "so lange wie
    # moeglich" stellte, hatte sie in ALLEN, auch in jedem neuen - genau so
    # kam Spaceballs 2 an den Absturz aus emm562, und er kam danach in
    # keinen Plan mehr hinein, um sie zurueckzustellen. Jetzt:
    # `_bd_runplan_ziel` = {"std": Stunden, "stufen": {stage: Stunden}} am
    # OFFENEN Plan; ein neuer Plan startet bei 0 (so schnell wie moeglich),
    # ein gespeicherter bringt seinen Wert mit (`runplan_ziel`), ein ALTER
    # gespeicherter Plan ohne Eintrag startet ebenfalls bei 0 - die alte
    # globale Einstellung rechnet nichts mehr (Regel 7a).
    _RUNPLAN_ZIEL_NEU = {"std": 0, "stufen": {}}

    @classmethod
    def runplan_ziel_aus_plan(cls, p):
        """Zielzeit eines gespeicherten Plans, bereinigt - fehlt sie (Plan
        aus 1.1.3 oder aelter) oder ist sie kaputt: die Vorgabe eines neuen
        Plans."""
        _z = (p or {}).get("runplan_ziel")
        if not isinstance(_z, dict):
            return {"std": 0, "stufen": {}}
        try:
            _std = int(_z.get("std", 0) or 0)
        except (TypeError, ValueError):
            _std = 0
        _st = {}
        for _k, _v in ((_z.get("stufen") or {}) if isinstance(
                _z.get("stufen"), dict) else {}).items():
            try:
                if int(_v or 0) != 0:
                    _st[str(_k)] = int(_v)
            except (TypeError, ValueError):
                continue
        _aus = {"std": _std, "stufen": _st}
        # (emm1171) Reglerstellung je Stufe - nur wenn eine gesetzt ist, damit
        # ein Plan ohne Regler genauso aussieht wie bisher.
        from .mw_helpers import regler_bereinigen as _rb1171
        _rg1171 = _rb1171(_z.get("regler"))
        if _rg1171:
            _aus["regler"] = _rg1171
        # (emm1180) Science-Stufen, die "schnellster zuerst" verteilt wurden.
        from .mw_helpers import science_reihe_bereinigen as _srb1180
        _sr1180z = _srb1180(_z.get("science_schnell"))
        if _sr1180z:
            _aus["science_schnell"] = _sr1180z
        return _aus

    # ------------------------------------------------------------------
    # EINKAUF UND RUN PLANNER (emm1178, Nutzer 02.12.2026: "Eine Nachricht
    # sollte aufploppen wenn man auf Copy all Materials klickt und fragen ob
    # man den Runplaner fertig eingestellt hat, weil man nach Material
    # einkauf den Runplaner nicht mehr verstellen darf ... Ja laesst einem
    # die Materialien kaufen ..., Nein fuehrt einem direkt zum Runplaner").
    def _plan_eingefroren(self):
        return bool((getattr(self, "_bd_frozen", None) or {}).get("ts"))

    def _inv_gesperrt(self):
        """EINGEFROREN = AUCH DIE INVENTION STEHT (emm1181, Nutzer
        02.12.2026: "invention wenn das die rechnung aendern koennte dann
        muessen wir mit einfrieren"). GEMESSEN (Such-Agent): im
        eingefrorenen Plan kommen die Runs aus dem Schnappschuss, Decryptor
        und Relic aber LIVE aus dem Reiter - Versuche, Datacore-Mengen,
        Einkaufsliste und der Copying/Invention-Block liefen dem
        eingekauften Plan davon. -> True + Hinweis, wenn gesperrt."""
        if not self._plan_eingefroren():
            return False
        try:
            self._flash_tip(t("Plan is frozen \u2013 unfreeze it to change "
                              "the invention."))
        except Exception:
            pass
        return True

    def _inv_sperre_setzen(self, layout):
        """Im eingefrorenen Plan sperren, was die INVENTION SELBST aendert:
        Dropdowns (Decryptor, Relic), Haken (Own BPC, Zusatzkopien) und
        Zahlenfelder (ME/TE). FREI bleiben seit emm1191 die Job-Regler und
        das Feld "Free science slots" - sie verteilen nur, wie die Jobs
        laufen, am Material aendern sie nichts. Kopier-Knoepfe bleiben
        bedienbar. -> Anzahl gesperrter Elemente."""
        if not self._plan_eingefroren() or layout is None:
            return 0
        from PySide6.QtWidgets import QAbstractSpinBox
        w = layout.parentWidget()
        if w is None:
            return 0
        n = 0
        _tip = t("Plan is frozen \u2013 unfreeze it to change the invention.")
        _frei1191 = getattr(self, "_inv_slots", None)     # "Free science slots"
        for _typ in (QComboBox, QAbstractSpinBox, QCheckBox):
            for _c in w.findChildren(_typ):
                if _c is _frei1191:
                    continue
                _c.setEnabled(False)
                _c.setToolTip(_tip)
                n += 1
        return n

    # ------------------------------------------------------------------
    # (emm1210, 03.12.2026) Das Vergleichsfenster "Menge je Job" (emm1177)
    # ist ausgebaut: der Tools-Eintrag wurde nicht gebraucht (Nutzer) und
    # stuerzte beim Oeffnen ab. Die reine Rechnung `mw_helpers.
    # je_job_vergleich` bleibt (aa1177/aa1178/aa1184 pruefen damit die
    # Rundung je Job).

    def _runplan_regler_setzen(self, stage, pct):
        """Reglerstellung einer Stufe merken (0 = links = entfernen), im
        offenen gespeicherten Plan sichern und den Run planner neu fuellen."""
        # KEINE SPERRE IM EINGEFRORENEN PLAN MEHR (emm1191, Nutzer
        # 02.12.2026: "wir nehmen runplanner frieren wieder raus und machen
        # das mit der Reserve"). Die Sperre aus emm1178 sollte den Einkauf
        # an die eingestellten Runs binden - seit emm1189 reicht das
        # gekaufte Material fuer JEDE Reglerstellung (Reserve je Job).
        from .mw_helpers import regler_bereinigen as _rb1171
        _z = self._runplan_ziel_jetzt()
        _rg = dict(_rb1171(_z.get("regler")))
        try:
            _p = max(0, min(100, int(pct or 0)))
        except (TypeError, ValueError):
            _p = 0
        if _p > 0:
            _rg[str(stage)] = _p
        else:
            _rg.pop(str(stage), None)
        _rg = _rb1171(_rg)
        if _rg:
            _z["regler"] = _rg
        else:
            _z.pop("regler", None)
        _pid = getattr(self, "_bd_open_plan_id", None)
        if _pid is not None:
            for _pl in (self.settings.get("bau_saved_plans") or []):
                if isinstance(_pl, dict) and _pl.get("id") == _pid:
                    _pl["runplan_ziel"] = self.runplan_ziel_aus_plan(
                        {"runplan_ziel": _z})
                    config.save_settings_async(self.settings)
                    break
        cb = getattr(self, "_char_roles_on_change", None)
        if cb:
            cb()
        return _rg

    def _science_reihe_merken(self, stufen):
        """Welche Science-Stufen "schnellster zuerst" verteilt sind, am
        offenen Plan merken und im gespeicherten sichern (emm1180). Zeichnet
        NICHTS neu - laeuft mitten im Fuellen des Blocks. SPEICHERT NICHT
        SELBST (b2w: ein Regler-Zug = genau EIN Speichern): der Merker steht
        im Plan und geht mit dem naechsten Speichern mit - spaetestens mit
        dem ersten Haken, und erst mit einem Haken zaehlt er."""
        from .mw_helpers import science_reihe_bereinigen as _srb1180
        _z = self._runplan_ziel_jetzt()
        _neu = _srb1180(stufen)
        if _neu:
            _z["science_schnell"] = _neu
        else:
            _z.pop("science_schnell", None)
        _pid = getattr(self, "_bd_open_plan_id", None)
        if _pid is not None:
            for _pl in (self.settings.get("bau_saved_plans") or []):
                if isinstance(_pl, dict) and _pl.get("id") == _pid:
                    _pl["runplan_ziel"] = self.runplan_ziel_aus_plan(
                        {"runplan_ziel": _z})
                    break

    def _runplan_regler_bauen(self, tbl, stage_item, stage):
        """Regler + Zieldauer in die Titelzeile der Stufe setzen."""
        from PySide6.QtWidgets import QSlider
        from .mw_basis import ohne_mausrad
        from .mw_helpers import regler_bereinigen as _rb1171
        _lo, _hi = (getattr(self, "_bd_regler_grenzen", None) or ({}, {}))
        lo = float(_lo.get(stage) or 0)
        hi = float(_hi.get(stage) or 0)
        if lo <= 0:
            return None                      # Stufe ohne Jobs: kein Regler
        fest = bool(getattr(self, "_bd_planer_fest_aktiv", False))
        raum = hi > lo * 1.001
        pct = int(_rb1171(self._runplan_ziel_jetzt().get("regler")).get(stage, 0))
        w = QWidget()
        hb = QHBoxLayout(w)
        hb.setContentsMargins(4, 1, 8, 1)
        hb.setSpacing(6)
        l_li = QLabel(t("fast"))
        sl = QSlider(Qt.Horizontal)
        sl.setRange(0, 100)
        sl.setSingleStep(5)
        sl.setPageStep(10)
        sl.setValue(pct if (raum and not fest) else 0)
        sl.setMinimumWidth(160)
        sl.setMaximumWidth(300)
        ohne_mausrad(sl)
        # DEUTLICH GEZEICHNET (emm1173, Nutzer 02.12.2026: "mir ist der Regler
        # noch etwas zu unerkenntlich, zeichne ihn etwas staerker"): dicke
        # Bahn mit Rahmen, der gezogene Teil amber gefuellt, grosser amberner
        # Griff. Gesperrt bleibt er sichtbar grau. Der Stil sitzt NUR am
        # Regler (ein Stil am Container wuerde sich an den Tooltip vererben).
        sl.setFixedHeight(22)
        sl.setStyleSheet(
            f"QSlider::groove:horizontal{{height:8px; border-radius:{theme.RAD_KLEIN}; "
            f"background:{theme.PANEL2}; border:1px solid {theme.AMBER_DIM};}}"
            f"QSlider::sub-page:horizontal{{height:8px; border-radius:{theme.RAD_KLEIN}; "
            f"background:{theme.AMBER};}}"
            f"QSlider::handle:horizontal{{width:14px; height:18px; "
            f"margin:-6px 0; border-radius:{theme.RAD_KLEIN}; background:{theme.AMBER}; "
            f"border:2px solid {theme.PANEL};}}"
            f"QSlider::handle:horizontal:hover{{background:{theme.AMBER}; "
            f"border:2px solid {theme.AMBER_DIM};}}"
            f"QSlider::groove:horizontal:disabled{{border:1px solid "
            f"{theme.MUTED};}}"
            f"QSlider::handle:horizontal:disabled{{background:{theme.MUTED};}}"
            f"QSlider::sub-page:horizontal:disabled{{background:{theme.MUTED};}}")
        l_re = QLabel(t("long jobs"))
        for _lb1173 in (l_li, l_re):
            _lb1173.setObjectName("")
            _lb1173.setStyleSheet(f"color:{theme.AMBER}; font-weight:700;")
        l_z = QLabel("")
        l_z.setMinimumWidth(96)
        # GESAMTDAUER BEIM ZIEHEN (emm1172): der Plan wird mit der Stellung
        # unter der Maus durchgerechnet (ohne zu zeichnen) - Gesamtdauer,
        # Charaktere und Jobs stehen sofort da. Kurz entprellt, damit das
        # Ziehen fluessig bleibt.
        _vt = QTimer(w)
        _vt.setSingleShot(True)
        _vt.setInterval(60)

        def _vorschau():
            from .mw_helpers import regler_vorschau as _rv1172
            _rg = dict(_rb1171(self._runplan_ziel_jetzt().get("regler")))
            _rg[str(stage)] = int(sl.value())
            _d = getattr(self, "_bd_science_dauer", None) or {}
            _fn = getattr(self, "_bd_regler_planen", None)
            _v = (_rv1172(_fn, _rg, self._bd_regler_grenzen,
                          _d.get("copy"), _d.get("inv"))
                  if _fn is not None else None)
            self._bd_regler_vorschau = _v                 # b-Suite
            if not _v:
                return
            try:
                # (emm1175, Nutzer 02.12.2026: "die laenge des Ganzenplans
                # muss ich da nicht sehen, die steht ja oben ... ich will nur
                # die Zeit je Stufe sehen pro Regler") NUR DIE STUFE - die
                # Gesamtdauer stand vorn, der Stufenwert dahinter war
                # abgeschnitten und wurde fuer die Stufe gehalten.
                l_z.setText("\u2248" + self._fmt_dur(
                    int(_v["stufen"].get(stage) or 0)))
            except RuntimeError:             # Zeile schon neu gebaut
                pass
        _vt.timeout.connect(lambda: _vorschau())

        def _zeigen(v):
            if not raum or fest:
                l_z.setText("")
            elif v <= 0 and not sl.isSliderDown():
                l_z.setText("")
            else:
                _vt.start()
        if raum and not fest and sl.value() > 0:
            _vorschau()                       # gemerkte Stellung: gleich zeigen
        if fest:
            sl.setEnabled(False)
            w.setToolTip(t("This plan is distributed with \u201eBuild in parallel\u201c \u2013 its distribution is fixed, the slider does not apply."))
        elif not raum:
            sl.setEnabled(False)
            w.setToolTip(t("No room here: this stage cannot run longer \u2013 one job already holds all runs, or the blueprint copies fix the number of jobs."))
        else:
            w.setToolTip(t("Left = as fast as possible (many jobs at once).\nRight = long jobs: the same runs on fewer slots and fewer characters, the fastest characters first \u2013 fewer starts and fewer logins.\nThe end of the slider is reached when one job holds all runs of an item or the blueprint copies allow no more."))
        sl.valueChanged.connect(lambda v: _zeigen(int(v)))

        def _fertig():
            self._runplan_regler_setzen(stage, sl.value())
        sl.sliderReleased.connect(lambda: _fertig())
        # Tastatur / Klick in die Bahn: kein sliderReleased - dann zaehlt die
        # Aenderung selbst, sobald der Griff nicht gezogen wird.
        sl.actionTriggered.connect(lambda _a: QTimer.singleShot(
            0, lambda: (None if sl.isSliderDown() else _fertig())))
        for x in (l_li, sl, l_re, l_z):
            hb.addWidget(x)
        hb.addStretch(1)
        tbl.setItemWidget(stage_item, 2, w)
        _rg = getattr(self, "_bd_regler_widgets", None)
        if _rg is None:
            _rg = {}
            self._bd_regler_widgets = _rg
        _rg[str(stage)] = sl                      # b-Suite
        return sl

    def _runplan_ziel_jetzt(self):
        """Die Zielzeit des OFFENEN Plans (nie None)."""
        _z = getattr(self, "_bd_runplan_ziel", None)
        if not isinstance(_z, dict):
            _z = {"std": 0, "stufen": {}}
            self._bd_runplan_ziel = _z
        _z.setdefault("std", 0)
        _z.setdefault("stufen", {})
        return _z

    def _runplan_ziel_stunden(self, stage):
        """Zielzeit DIESER Stufe in Stunden - 0 = so schnell wie moeglich."""
        _zp = self._runplan_ziel_jetzt()
        _z = _zp.get("stufen") or {}
        try:
            _v = int(_z.get(str(stage), 0) or 0)
        except (TypeError, ValueError):
            _v = 0
        if _v == 0:
            try:
                _v = int(_zp.get("std", 0) or 0)
            except (TypeError, ValueError):
                _v = 0
        return _v if _v >= 0 else -1

    def _runplan_ziel_sekunden(self):
        """{stage: Sekunden} fuer `schedule_build` - seit emm1040 IMMER leer,
        also "so schnell wie moeglich" (der Planer strafft dann nur noch auf
        die laengste Zeile der Stufe).

        Nutzer 26.11.2026: die Dauer-Auswahl "scheint die Nutzer des Tools
        nur zu verwirren", sie ist entfernt. REGEL 7a: ein ausgeblendetes
        Bedienelement darf nichts mehr rechnen - eine frueher gespeicherte
        Dauer (`runplan_ziel` am Plan, z. B. 23 h) wird deshalb HIER
        verworfen, an der einen Stelle, durch die jede Zielzeit zum Planer
        geht. Die gespeicherten Werte bleiben unangetastet liegen; sie
        werden nur nicht mehr gelesen.
        """
        return {}

    def _runplan_ziel_setzen(self, stage, stunden):
        """Zielzeit einer Stufe merken (stage=None -> Vorgabe fuer alle) -
        am OFFENEN Plan (emm563). Ist er gespeichert, sofort auch in seinem
        Eintrag (wie die Runplaner-Haken), sonst beim Speichern."""
        _z = self._runplan_ziel_jetzt()
        if stage is None:
            _z["std"] = int(stunden or 0)
        else:
            _st = dict(_z.get("stufen") or {})
            if int(stunden or 0) != 0:
                _st[str(stage)] = int(stunden)
            else:
                _st.pop(str(stage), None)
            _z["stufen"] = _st
        _pid = getattr(self, "_bd_open_plan_id", None)
        if _pid is None:
            return
        try:
            for _p in (self.settings.get("bau_saved_plans") or []):
                if _p.get("id") == _pid:
                    _p["runplan_ziel"] = {"std": int(_z.get("std", 0) or 0),
                                          "stufen": dict(_z.get("stufen") or {})}
                    from .. import config as _cfgz
                    _cfgz.save_settings(self.settings)
                    break
        except Exception as _zs:
            self._log_exception("Runplaner: Zielzeit speichern", str(_zs))

    # DIE ZWEI FELDER: Tage und Stunden (Nutzer 24.09.2026: "es springt von
    # 23 h auf 1 T 1 h automatisch [...] vielleicht sollten wir den Regler
    # weglassen und stattdessen 2 Dropdowns einfuegen, Tage Stunden").
    # GEMESSEN: der Regler hatte in der Spalte rund 150 px fuer 27 Rasten -
    # 5 Pixel je Stunde. Ein Auswahlfeld trifft jede Stunde, ohne Zielen.
    _RUNPLAN_TAGE_MAX = 7

    def _selbstpruefung_melden(self, wo, befunde):
        """Befunde der Selbstpruefung ins Schrittprotokoll (emm1222) - jede
        Meldung je Fenster nur EINMAL, sonst fuellt eine Neuberechnung nach
        der anderen das Protokoll. `_selbst_letzte` haelt den Stand der
        letzten Pruefung je Ort (fuer die Suiten und zum Nachsehen). Die
        Namen tragen bewusst KEIN `_bd_`: die Karten-Schaetzung ruft
        hierher ueber die Leih-Sicht, und der Merker soll am Fenster
        bleiben (emm1215)."""
        letzte = getattr(self, "_selbst_letzte", None)
        if not isinstance(letzte, dict):
            letzte = self._selbst_letzte = {}
        letzte[str(wo)] = list(befunde or [])
        gesehen = getattr(self, "_selbst_gesehen", None)
        if not isinstance(gesehen, set):
            gesehen = self._selbst_gesehen = set()
        for _code, _text in (befunde or []):
            _key = (str(wo), _code, _text)
            if _key in gesehen:
                continue
            if len(gesehen) > 500:
                gesehen.clear()
            gesehen.add(_key)
            _zahl = getattr(self, "_selbst_zaehler", None)
            if not isinstance(_zahl, dict):
                _zahl = self._selbst_zaehler = {}
            _zahl[_code] = _zahl.get(_code, 0) + 1
            self._log_step("SELF-CHECK %s (%s): %s" % (_code, wo, _text))
        return list(befunde or [])

    def _bd_ueberschuss_messen(self, plan):
        """MESSZEILE "plan surplus:" im Schrittprotokoll (emm1242): Wert
        dessen, was der Plan ueber seinen Bedarf hinaus herstellt (Hub-
        Preise des Fensters), getrennt nach Reaktionen und Fertigung, dazu
        die fuenf groessten Posten. Nur bei geaendertem Stand."""
        try:
            from .mw_helpers import ueberschuss_wert
            _u = ueberschuss_wert(
                plan, getattr(self, "_bd_pricemap", None),
                getattr(getattr(self, "_bd_recipes", None),
                        "reaction_products", None))
            _nm = store.cached_names([z[0] for z in _u["zeilen"][:5]]) or {}
            _zeile = ("plan surplus: total %.0f ISK in %d item(s) | reactions "
                      "%.0f | manufacturing %.0f | no price %d | plan total "
                      "%.0f | top: %s" % (
                          _u["gesamt"], len(_u["zeilen"]), _u["reaktion"],
                          _u["bau"], _u["ohne_preis"],
                          float((plan or {}).get("total_cost") or 0.0),
                          "; ".join("%s %.0f x = %.0f" % (
                              _nm.get(z[0]) or _nm.get(str(z[0])) or z[0],
                              z[1], z[2]) for z in _u["zeilen"][:5])
                          or "none"))
            if getattr(self, "_ueberschuss_log", None) != _zeile:
                self._ueberschuss_log = _zeile
                self._log_step(_zeile)
            return _u
        except Exception as _e1242:
            self._log_exception("Plan surplus measure", str(_e1242))
            return None

    def _bd_steuer_zeilen(self, plan):
        """DETAILS: BESITZER-STEUER JE STRUKTUR (emm1233/1234). Unter
        "Invention" steht die Summe, darunter je Struktur eine Zeile (Name,
        Satz, ISK). Die Steuer ist TEIL der Job-Kosten und (Kopieren,
        Invention) der Invention-Zeile - grau, kein zweiter Abzug (wie
        Reprocessing-Steuer und Buy-Order-Gebuehr). Ohne Angaben im Plan
        (alter eingefrorener Plan, Pauschale) bleiben die Zeilen weg.
        Liefert die gezeigten Zeilen (fuer die Pruefung)."""
        from ..sprache import t as _txt
        from .mw_helpers import steuer_je_struktur, STEUER_ZEILEN_MAX
        _vals = getattr(self, "_bd_detail_val_lbls", None) or {}
        _caps = getattr(self, "_bd_detail_caps", None) or {}
        zeilen = steuer_je_struktur(plan)
        _stil = "font-size:11px; font-weight:700; color:%s;" % theme.MUTED
        _kopf_v, _kopf_c = _vals.get("job_tax_rows"), _caps.get("job_tax_rows")
        if _kopf_v is not None:
            _kopf_v.setText(isk(sum(z[2] for z in zeilen), suffix=False)
                            if zeilen else "\u2013")
            _kopf_v.setStyleSheet(_stil)
            _kopf_v.setVisible(bool(zeilen))
        if _kopf_c is not None:
            _kopf_c.setVisible(bool(zeilen))
        for i in range(STEUER_ZEILEN_MAX):
            _v, _c = _vals.get("job_tax_row_%d" % i), _caps.get("job_tax_row_%d" % i)
            if _v is None or _c is None:
                continue
            if i >= len(zeilen):
                _v.setVisible(False)
                _c.setVisible(False)
                continue
            name, satz, betrag = zeilen[i]
            if name is None:
                voll = _txt("other structures")
            else:
                voll = name or _txt("no structure assigned")
            kurz = voll if len(voll) <= 30 else voll[:29] + "\u2026"
            if satz is not None:
                kurz += " (%s %%)" % ("%.2f" % satz)
            _c.setText("    \u21b3 " + kurz)
            _v.setText(isk(betrag, suffix=False))
            _v.setStyleSheet(_stil)
            _tip = _txt("Tax that the owner of {name} charges on your jobs "
                        "there. Part of the job cost and invention rows, not "
                        "deducted again.").format(name=voll)
            _c.setToolTip(_tip)
            _v.setToolTip(_tip)
            _c.setVisible(True)
            _v.setVisible(True)
        # MESSZEILE im Schrittprotokoll (emm1238, Nutzer 03.12.2026: "ja
        # schaue nach" - sein Fenster ist von der Sitzung aus nicht zu sehen,
        # das Protokoll schon). Nur wenn sich der Stand aendert.
        try:
            _zeile = "plan tax: total %.0f | %s" % (
                sum(z[2] for z in zeilen),
                "; ".join("%s %s %.0f" % (
                    ("other" if z[0] is None else (z[0] or "-")),
                    ("?" if z[1] is None else "%.2f%%" % z[1]), z[2])
                    for z in zeilen) or "no rows")
            if getattr(self, "_steuer_log_letzte", None) != _zeile:
                self._steuer_log_letzte = _zeile
                self._log_step(_zeile)
        except Exception:
            pass
        return zeilen

    def _bd_selbstpruefung_geld(self, plan, total, mat_buch, stock_cost,
                                multihub):
        from .mw_helpers import selbstpruefung_geld
        return self._selbstpruefung_melden("window", selbstpruefung_geld(
            plan, total, mat_buch=mat_buch, stock_cost=stock_cost,
            multihub=multihub))

    def _bd_selbstpruefung_struktur(self, ohne_kandidaten, gesamt):
        """`ohne_kandidaten` = [(Name, Stufe)] der Run-planner-Jobs ohne
        Struktur. Gemeldet wird nur, wo eine ANGELEGTE Struktur die Stufe
        kann - wer keine Refinery hat, reagiert zu Recht ohne Bonus."""
        from .mw_helpers import selbstpruefung_struktur
        structs = self.settings.get("bau_structures", []) or []
        ohne = [n for n, stufe in (ohne_kandidaten or [])
                if any(self._struct_kann(s, stufe) for s in structs)]
        return self._selbstpruefung_melden(
            "run planner", selbstpruefung_struktur(ohne, gesamt))

    def _multihub_diagnose_schreiben(self, plan, buy_surplus, vols, pfn,
                                     tinfo, names):
        """Der Einkauf des offenen Plans je Material in eine Textdatei
        (emm1213): `multihub_diagnose_an.txt` mit "Activate Multi-Hub",
        `multihub_diagnose_aus.txt` ohne - zwei Dateien, damit beide
        Staende nebeneinander liegen.

        WOZU (Nutzer 03.12.2026: "Mit multi Hub aktiv habe ich weniger
        Profit, warum?"): die Orderbuecher der Hubs liegen nur im Fenster,
        von aussen ist nicht nachzurechnen, welcher Preis ein Material
        bekommen hat. Die Datei stellt je Material nebeneinander: Menge,
        Preis des gescannten Hubs, den Preis der Rechnung (`pfn`), den
        besten Preis je gescanntem Hub und die Aufteilung ueber die
        Leitern (dieselben Bausteine wie die Karte: `multihub_leiter` /
        `multihub_split`). Reines Protokoll - rechnet nichts, aendert
        nichts. Ohne gescannte Buecher wird nichts geschrieben.
        Rueckgabe: der Pfad oder None."""
        import os as _os
        import time as _zt
        from .. import config as _cfg
        _stand = getattr(self, "_bd_mh_stand", None) or {}
        _roh = _stand.get("books") or {}
        if not _roh:
            return None
        _an = bool(getattr(self, "_bd_multi_hub_an", False))
        _pfad = _os.path.join(
            _cfg.app_data_dir(),
            "multihub_diagnose_%s.txt" % ("an" if _an else "aus"))
        _books = self._bd_multihub_books() or {}
        _fr = dict(getattr(self, "_bd_buy_hub_fracht", None) or {})
        _basis = getattr(self, "_bd_pricemap", None) or {}
        _nm = (lambda _t: str((names or {}).get(int(_t)) or _t))
        _z = (lambda _v: f"{int(round(float(_v or 0))):,}".replace(",", "'"))
        _p = (lambda _v: "-" if _v is None else f"{float(_v):,.2f}".replace(",", "'"))
        _plan = plan or {}
        _buy = {}
        for _k, _v in (_plan.get("buy") or {}).items():
            try:
                _buy[int(_k)] = int(_v or 0)
            except (TypeError, ValueError):
                continue
        _aus = []
        _a = _aus.append
        _a("=" * 78)
        _a("MULTI-HUB DIAGNOSE   (Activate Multi-Hub: %s)"
           % ("ON" if _an else "OFF"))
        _a("written: " + _zt.strftime("%Y-%m-%d %H:%M:%S"))
        _ts = _stand.get("ts")
        _a("hub scan: " + (_zt.strftime("%Y-%m-%d %H:%M:%S", _zt.localtime(_ts))
                           if _ts else "-"))
        _a("=" * 78)
        _a("ACTIVE BUY HUBS (key | name | freight ISK/m3 | order side):")
        for _k, _l in (self._bd_buy_hub_locs() or []):
            _a(f"  {_k} | {(_l or {}).get('label')} | "
               f"{_fr.get(_k, 0)} | {self._bd_hub_seite(_k)}")
        _a("scanned books: " + ", ".join(sorted(str(_k) for _k in _roh)))
        _a("books used by the price function: "
           + ", ".join(sorted(str(_k) for _k in _books)))
        _a("hubs dropped (freight minimum): " + ", ".join(sorted(
            str(_h) for _h in (getattr(self, "_bd_mh_pauschal_aus", None) or ()))))
        _a("")
        _a("PLAN TOTALS (ISK):")
        for _k in ("mat_cost", "job_cost", "inv_cost", "stock_cost",
                   "total_cost"):
            _a(f"  {_k}: {_z(_plan.get(_k))}")
        _ti = tinfo or {}
        _a("TRANSPORT: volume %s m3 | per m3 %s | minimum %s | total %s | "
           "freight inside the material price: %s"
           % (_z(_ti.get("volume")), _z(_ti.get("cost_m3")),
              _z(_ti.get("cost_min")), _z(_ti.get("cost")),
              bool(_ti.get("rate_in_price"))))
        _rp = _plan.get("reprocess") or {}
        _a("")
        _a("REPROCESSING: saving %s | steps %d"
           % (_z(_rp.get("ersparnis")), len(_rp.get("schritte") or [])))
        for _s in (_rp.get("schritte") or []):
            _deckt = ", ".join(f"{_nm(_m)} {_z(_q)}"
                               for _m, _q in (_s.get("deckt") or {}).items())
            _a(f"  {_nm(_s.get('erz'))[:34]:<34} qty {_z(_s.get('menge')):>12} "
               f"cost {_z(_s.get('kosten')):>16} replaces "
               f"{_z(_s.get('ersetzt')):>16} tax {_z(_s.get('steuer_kosten')):>12}"
               f"{'  MARKET-LIMITED' if _s.get('markt_begrenzt') else ''}"
               f"  -> {_deckt}")
        _a("")
        _hubs = sorted(str(_k) for _k in _roh)
        _a("SHOPPING LIST (plan quantity, without buffer). 'scan' = price of "
           "the scanned hub, 'calc' = price the plan calculates with, "
           "'best' = cheapest order per scanned hub (price x depth of that "
           "order), 'split' = units x raw cost per hub over the order books.")
        _a("  ITEM                                    QTY          SCAN          "
           "CALC   QTYxCALC         SPLIT RAW   REST")
        _sum_basis = _sum_calc = _sum_roh = _sum_land = 0.0
        _ohne_basis = _ohne_buch = 0
        _zeilen = []
        for _t, _q in _buy.items():
            _vol = float((vols or {}).get(_t, 0) or 0)
            _b = _basis.get(_t)
            try:
                _c = pfn(_t) if pfn is not None else None
            except Exception:
                _c = None
            _lt = industry.multihub_leiter(_books, _t, _fr, _vol)
            _sp, _rest = (industry.multihub_split(_lt, _q) if _lt
                          else ({}, _q))
            _r = sum(_x[1] for _x in _sp.values())
            _ld = sum(_x[2] for _x in _sp.values())
            _best = []
            for _h in _hubs:
                _o = ((_roh.get(_h) or {}).get(_t)
                      or (_roh.get(_h) or {}).get(str(_t)) or [])
                if _o:
                    _best.append(f"{_h}={_p(_o[0][0])}x{_z(_o[0][1])}")
            _teil = " ".join(f"{_h}:{_z(_x[0])}={_z(_x[1])}"
                             for _h, _x in sorted(_sp.items()))
            if _b is None:
                _ohne_basis += 1
            else:
                _sum_basis += _q * float(_b)
            if not _lt:
                _ohne_buch += 1
            _sum_calc += _q * float(_c or 0)
            _sum_roh += _r
            _sum_land += _ld
            _zeilen.append((_q * float(_c or 0), (
                f"  {_nm(_t)[:34]:<34} {_z(_q):>12} {_p(_b):>13} {_p(_c):>13} "
                f"{_z(_q * float(_c or 0)):>10} {_z(_r):>17} {_z(_rest):>6}"
                f"   vol {_vol:g} | best {' '.join(_best) or '-'} | "
                f"split {_teil or '-'}")))
        for _w, _zl in sorted(_zeilen, key=lambda _e: -_e[0]):
            _a(_zl)
        _a("")
        _a("SUMS (ISK): qty x scan %s (%d without scan price) | qty x calc %s"
           " | split raw %s | split incl. freight %s | %d item(s) without "
           "a book" % (_z(_sum_basis), _ohne_basis, _z(_sum_calc),
                       _z(_sum_roh), _z(_sum_land), _ohne_buch))
        _a("buffered list: %d item(s), %s units"
           % (len(buy_surplus or {}),
              _z(sum(int(_v or 0) for _v in (buy_surplus or {}).values()))))
        _a("END")
        with open(_pfad, "w", encoding="utf-8") as _fh:
            _fh.write("\n".join(_aus) + "\n")
        return _pfad

    def _planer_diagnose_schreiben(self, jobs, chars, te, res, names, type_id):
        """Die EINGABEN und das ERGEBNIS des Runplaners in eine Textdatei.

        WOZU: Fragen wie "warum nur 11 von 19 Blaupausen" oder "warum sind
        es bei 23 h Ziel nur 15 h 26 m" lassen sich ohne die echten Eingaben
        nicht nachstellen - jede Antwort waere geraten (Regel 5). Hier
        stehen sie: Jobs mit Runs und Zeit je Run, die angekreuzten
        Charaktere mit ihren Slots, alle Deckel, die Zielzeiten - und was
        der Planer daraus gemacht hat.

        NUR LESEN UND SCHREIBEN, keine Rechnung: die Datei darf nie
        beeinflussen, was der Planer tut.
        """
        import os as _os
        import time as _zt
        # `config` ist in dieser Datei NICHT importiert (nur esi, hubs,
        # industry, reprocess, store) - hier holen, nicht oben, damit der
        # Import-Kopf der Datei unveraendert bleibt.
        from .. import config as _cfg
        _z = (lambda v: f"{int(v):,}".replace(",", "'"))
        _pfad = _os.path.join(_cfg.app_data_dir(), "planer_diagnose.txt")
        _cap = self._resolve_per_item_bp_cap() or {}
        _rcap = self._resolve_per_item_runs_cap(type_id) or {}
        _ziel = self._runplan_ziel_sekunden() or {}
        _nm = (lambda t: str((names or {}).get(int(t)) or t))
        _z2 = []
        _a = _z2.append
        # de_scan4: aus - Diagnosedatei fuer die Fehlersuche (planer_diagnose.txt),
        # bewusst deutsch wie unrefined_diagnose.txt; erscheint nie auf dem Schirm.
        _a("=" * 78)
        _a(f"PLANER-DIAGNOSE  (Plan {type_id})")
        _a(f"Erstellt: {_zt.strftime('%Y-%m-%d %H:%M:%S')}")
        _a("=" * 78)
        _a(f"TE-Faktor: {te}")
        _a("")
        _a("ZIELZEITEN JE STUFE (Sekunden; inf = so lange wie noetig):")
        for _k, _v in sorted(_ziel.items()):
            _a(f"  {_k}: {_v}")
        if not _ziel:
            _a("  (keine - 'so schnell wie moeglich')")
        _a("")
        _a("CHARAKTERE (angekreuzt) - Slots:")
        for _c in (chars or []):
            _a(f"  {_c.get('name')}  mfg={_c.get('mfg_slots')} "
               f"react={_c.get('reaction_slots')} "
               f"can_mfg={_c.get('can_mfg')} can_react={_c.get('can_react')} "
               f"zeit_mfg={_c.get('mfg_time')} zeit_react={_c.get('react_time')}")
        _a("")
        _a("JOBS (Eingabe des Planers):")
        _a("  ITEM                          RUNS   ZEIT/RUN(s)  AKTIV  "
           "KOPIEN  RUNS/KOPIE  ENDE  TE-JOB")
        for _j in (jobs or []):
            _t = int(_j.get("tid") or 0)
            _a(f"  {_nm(_t)[:28]:<28} {_z(_j.get('runs') or 0):>6} "
               f"{_z(_j.get('base_time') or 0):>12} "
               f"{str(_j.get('activity')):>6} "
               f"{str(_cap.get(_t, '-')):>7} {str(_rcap.get(_t, '-')):>11}  "
               f"{'ja' if _j.get('is_end') else '  '}    "
               f"{_j.get('te_factor', te)}")
        _a("")
        _a("ERGEBNIS - Stufenzeiten (Sekunden):")
        for _k, _v in sorted((res or {}).get("stage_times", {}).items()):
            _a(f"  {_k}: {_v}")
        _a("")
        _a("ERGEBNIS - Mindestdauer je Stufe (stage_min_times):")
        for _k, _v in sorted((res or {}).get("stage_min_times", {}).items()):
            _a(f"  {_k}: {_v}")
        _a("")
        _a("ERGEBNIS - Zuteilungen (je Item/Charakter):")
        _a("  ITEM                          CHARAKTER          RUNS  JOBS  "
           "TEILE                STUFE")
        for _x in ((res or {}).get("assignments") or []):
            _a(f"  {_nm(_x.get('tid'))[:28]:<28} "
               f"{str(_x.get('char_name'))[:17]:<17} "
               f"{_z(_x.get('runs') or 0):>6} {str(_x.get('njobs') or ''):>5}  "
               f"{str(_x.get('parts') or '')[:20]:<20} {_x.get('stage')}")
        _a("")
        _a("ENDE")
        # de_scan4: an
        with open(_pfad, "w", encoding="utf-8") as _fh:
            _fh.write("\n".join(_z2) + "\n")

    def _planer_diagnose_fortschritt(self, plan, names, plan_runs, rest_budget):
        """Anhang an planer_diagnose.txt: WOHER der Rest je Item kommt.

        NUTZER 26.09.2026 (Titanium Diborite Armor Plate): "schau wieviel ich
        baue und der Runplaner will trotzdem nochmal 6'718 nachbauen ...
        genau das passiert die ganze Zeit". Vom Schirm ist das nicht
        nachrechenbar - hier stehen je Item: Plan-Runs, gelieferte und
        laufende Runs (ESI), das Rest-Budget, dazu der Bestand in seinen
        Schichten (Einfrier-Stand, Hangar live, Pipeline, Einfuegung,
        wirksam) und was der Plan davon verbraucht (stock_used). NUR
        SCHREIBEN, keine Rechnung - die Datei darf nie beeinflussen, was
        der Planer tut (wie _planer_diagnose_schreiben)."""
        import os as _os
        import time as _zt
        from .. import config as _cfg
        _z = (lambda v: f"{int(v or 0):,}".replace(",", "'"))
        _nm = (lambda t: str((names or {}).get(int(t)) or t))
        _pfad = _os.path.join(_cfg.app_data_dir(), "planer_diagnose.txt")
        _frz = getattr(self, "_bd_frozen", None) or {}
        _fz_stock = {int(k): int(v or 0) for k, v in (_frz.get("stock") or {}).items()}
        _hangar = getattr(self, "_bd_hangar_only", None) or {}
        _pipe = getattr(self, "_bd_pipeline_live", None) or {}
        _manual = getattr(self, "_bd_manual_stock", None) or {}
        _wirksam = (getattr(self, "_bd_opts", None) or {}).get("stock") or {}
        _used = (plan or {}).get("stock_used") or {}
        _gel = getattr(self, "_bd_runplan_delivered", None) or {}
        _gel_s = getattr(self, "_bd_runplan_delivered_sicher", None) or {}
        _akt = getattr(self, "_bd_active_jobs_map", None) or {}
        _dlv = getattr(self, "_bd_delivered_jobs", None) or []
        _zl = []
        _a = _zl.append
        # de_scan4: aus - Diagnosedatei (planer_diagnose.txt), nie auf dem Schirm
        # de_scan2: aus  (dieselbe Diagnosedatei, deutsch wie planer_diagnose)
        _a("")
        _a("=" * 78)
        _a(f"FORTSCHRITT UND BESTAND JE ITEM  ({_zt.strftime('%Y-%m-%d %H:%M:%S')})")
        _a(f"Plan eingefroren: "
           + (_zt.strftime('%Y-%m-%d %H:%M', _zt.localtime(float(_frz.get('ts'))))
              if _frz.get("ts") else "nein")
           + f"   Schnappschuss: {'ja' if _frz.get('plan_snapshot') else 'nein'}"
           + f"   Einfrier-Bestand: {len(_fz_stock)} Items")
        _a(f"ESI-Jobdaten von: "
           + (_zt.strftime('%Y-%m-%d %H:%M:%S',
                           _zt.localtime(float(getattr(self, '_bd_jobs_ts', 0) or 0)))
              if getattr(self, "_bd_jobs_ts", None) else "(noch kein Abruf)"))
        _a("")
        _a("RUNS:  Plan = Summe der Zuteilungen; geliefert = ESI-Jobs seit dem "
           "Einfrieren (sicher zugeordnet); laufend = aktive Jobs; "
           "erledigt = min(Plan, geliefert + laufend); Rest = Plan - erledigt "
           "(das zeigt der Runplaner)")
        _a("  ITEM                            PLAN   GELIEFERT  (unsicher)  "
           "LAUFEND  ERLEDIGT      REST")
        for _t in sorted(plan_runs, key=lambda t: -int(plan_runs.get(t) or 0)):
            _lauf = sum(int(_j.get("runs") or 0) for _j in (_akt.get(_t) or []))
            _erl = int(rest_budget.get(_t) or 0)
            _a(f"  {_nm(_t)[:30]:<30} {_z(plan_runs.get(_t)):>7} "
               f"{_z(_gel_s.get(_t)):>10} {_z(_gel.get(_t)):>11} "
               f"{_z(_lauf):>8} {_z(_erl):>9} "
               f"{_z(int(plan_runs.get(_t) or 0) - _erl):>9}")
            for _j in (_akt.get(_t) or []):
                _a(f"      laufend: {_z(_j.get('runs')):>7} Runs  {_j.get('status')}"
                   f"  {_j.get('char')}  Ende {_j.get('end_date')}")
            for _j in _dlv:
                if int(_j.get("product_type_id") or 0) != int(_t):
                    continue
                _a(f"      geliefert: {_z(_j.get('runs')):>5} Runs  Job {_j.get('job_id')}"
                   f"  Start {_j.get('start_date')}  fertig {_j.get('completed_date')}")
        _a("")
        _a("BESTAND je Item (Stueck): Einfrier-Stand | Hangar live (ESI) | "
           "Pipeline (Jobs) | Einfuegung | WIRKSAM (= max(eingefroren, "
           "Hangar+Pipeline) bei eingefrorenen Plaenen) | vom Plan verbraucht")
        _a("  ITEM                          EINGEFR.    HANGAR  PIPELINE  "
           "EINFUEG.   WIRKSAM  VERBRAUCHT")
        _alle = set(plan_runs) | set(_used)
        for _t in sorted(_alle, key=lambda t: -int(_wirksam.get(int(t), 0) or 0)):
            _t = int(_t)
            _a(f"  {_nm(_t)[:28]:<28} {_z(_fz_stock.get(_t)):>9} {_z(_hangar.get(_t)):>9} "
               f"{_z(_pipe.get(_t)):>9} {_z(_manual.get(_t)):>9} "
               f"{_z(_wirksam.get(_t)):>9} {_z(_used.get(_t)):>11}")
        # VORSTUFEN-REGEL (Nutzer 28.09.2026, Phenolic: "die 4 Runs sind
        # immer noch da"): je Bau-Item mit Verbrauchern im Plan, wer es
        # verbraucht und wie weit der ist - warum die Regel griff oder nicht.
        _vd = tuple(getattr(self, "_bd_vorstufen_diag", None) or ({}, {}, {}))
        _vd_erl = {}
        for _k, _v in (_vd[0] or {}).items():
            try:
                _vd_erl[int(_k)] = int(_v or 0)
            except (TypeError, ValueError):
                continue
        _vd_fertig = {int(_k) for _k in (_vd[1] or {})}
        _vd_bm = _vd[2] or {}
        _a("")
        _a(f"VORSTUFEN-REGEL: build_mats im Plan: {len(_vd_bm)} Items, "
           f"als nicht mehr gebraucht erkannt: {len(_vd_fertig)}")
        _a("  ITEM (Plan/erledigt)  <- VERBRAUCHER (Plan/erledigt)")
        _verbr = {}
        for _c, _ms in _vd_bm.items():
            try:
                _c = int(_c)
            except (TypeError, ValueError):
                continue
            for _m in (_ms or []):
                try:
                    _verbr.setdefault(int(_m[0]), []).append(_c)
                except (TypeError, ValueError, IndexError, KeyError):
                    continue
        for _t in sorted(plan_runs, key=lambda t: -int(plan_runs.get(t) or 0)):
            _vs = [c for c in _verbr.get(int(_t), []) if c in plan_runs and c != int(_t)]
            if not _vs:
                continue
            _a(f"  {_nm(_t)[:28]:<28} {_z(plan_runs.get(_t))}/{_z(_vd_erl.get(int(_t)))}"
               f"{'  -> NICHT MEHR GEBRAUCHT' if int(_t) in _vd_fertig else ''}")
            for _c in _vs:
                _offen = _vd_erl.get(_c, 0) < int(plan_runs.get(_c) or 0)
                _a(f"      <- {_nm(_c)[:28]:<28} {_z(plan_runs.get(_c))}/{_z(_vd_erl.get(_c))}"
                   f"{'  OFFEN' if _offen else ''}")
        # BESTAND DECKT RUNS (emm514): welche Rest-Runs der heutige Hangar-
        # Bestand des Erzeugnisses selbst deckt (z. B. zugekauft) - die Karte
        # steckt oben schon in ERLEDIGT, hier steht sie einzeln zum Pruefen.
        _bdr = getattr(self, "_bd_bestand_runs", None) or {}
        if _bdr:
            _a("")
            _a(f"BESTAND DECKT RUNS (emm514): {len(_bdr)} Item(s) - Runs, die "
               "der Bestand des Erzeugnisses deckt (im ERLEDIGT oben enthalten)")
            for _t in sorted(_bdr, key=lambda t: -int(_bdr.get(t) or 0)):
                _a(f"  {_nm(_t)[:30]:<30} {_z(_bdr.get(_t)):>7} von "
                   f"{_z(plan_runs.get(int(_t)))} Runs gedeckt")
        # BLAUPAUSEN-STAND (emm1239, Nutzer 03.12.2026: "Build time ist
        # wieder auf 42 Tage gesprungen"). GEMESSEN: Komponenten und
        # Treibstoff liefen mit 1 Blaupause je Item statt 4-16 wie im
        # gespeicherten Stand - WARUM der Deckel schrumpfte, stand nirgends.
        # Hier steht, was der Cache je gebautem Item kennt und welchen
        # Deckel der Planer daraus bekommt. Nur lesen, nichts rechnen.
        try:
            _cache9 = getattr(self, "_bd_owned_bp_cache", None)
            _imjob9 = getattr(self, "_bd_bp_im_job", None) or {}
            _p2b9 = getattr(getattr(self, "_bd_recipes", None),
                            "product_to_bp", None) or {}
            _cap9 = self._resolve_per_item_bp_cap() or {}
            _a("")
            _a("BLAUPAUSEN-STAND: Cache %s, im Job %s Typ(en), Abruf-Fehler: %s"
               % ("FEHLT" if _cache9 is None else "%d Eintraege" % len(_cache9),
                  len(_imjob9),
                  "; ".join(str(_f) for _f in
                            (getattr(self, "_bd_bp_fehler", None) or [])[:6])
                  or "keine"))
            _jc9, _jb9 = {}, {}
            for _b9 in (_cache9 or []):
                _jc9[str(_b9.get("char"))] = _jc9.get(str(_b9.get("char")), 0) + 1
                _e9 = _jb9.setdefault(_b9.get("type_id"), [0, 0])
                try:
                    _q9 = int(_b9.get("quantity", 1) or 1)
                except (TypeError, ValueError):
                    _q9 = 1
                _e9[0 if _b9.get("is_bpo") else 1] += _q9
            _a("  je Charakter: " + (", ".join(
                "%s %d" % (_k, _v) for _k, _v in sorted(_jc9.items())) or "-"))
            # IM BESTAND (emm1240, sein Bild: 11 Fusion-Thruster-Originale im
            # Container "00 Component BPO's", ESI-Blaupausenliste: 0): was
            # die BESTANDS-Daten (Hangar + alle Container, je Charakter) von
            # der Blaupause kennen - Originale und Kopien zusammen.
            _ast9 = getattr(self, "_assets_struct", None) or {}
            _best9 = {}
            for _st9 in _ast9.values():
                for _k9, _v9 in ((_st9 or {}).get("hangar") or {}).items():
                    _best9[_k9] = _best9.get(_k9, 0) + int(_v9 or 0)
                for _c9 in ((_st9 or {}).get("containers") or []):
                    for _k9, _v9 in ((_c9 or {}).get("contents") or {}).items():
                        _best9[_k9] = _best9.get(_k9, 0) + int(_v9 or 0)
            _a("  Bestands-Daten: %d Charakter(e)" % len(_ast9))
            _erg9 = getattr(self, "_bd_bp_aus_bestand", None) or {}
            _a("  Aus dem Bestand ergaenzt (emm1241): %s" % (
                ", ".join("%s +%d" % (_nm(_k9), _v9)
                          for _k9, _v9 in sorted(_erg9.items(),
                                                 key=lambda z: _nm(z[0])))
                or "nichts - die Blaupausenliste kennt alle Originale"))
            if _erg9 and getattr(self, "_bp_bestand_log", None) != _erg9:
                self._bp_bestand_log = dict(_erg9)
                self._log_step(
                    "blueprint list incomplete: %d item(s) topped up from "
                    "assets (%d originals)" % (len(_erg9), sum(_erg9.values())))
            _a(f"  {'ITEM':<30} {'ORIGINALE':>9} {'KOPIEN':>7} {'IM JOB':>7} "
               f"{'DECKEL':>7} {'IM BESTAND':>11}")
            for _t in sorted(plan_runs, key=lambda t: _nm(t)):
                _bp9 = (_p2b9.get(_t) or (None,))[0]
                _e9 = _jb9.get(_bp9) or [0, 0]
                _a(f"  {_nm(_t)[:30]:<30} {_e9[0]:>9} {_e9[1]:>7} "
                   f"{len(_imjob9.get(_bp9) or _imjob9.get(int(_bp9 or 0)) or []):>7} "
                   f"{str(_cap9.get(_t, '-')):>7} "
                   f"{str(_best9.get(_bp9, 0) if _ast9 else '?'):>11}")
        except Exception as _e9x:
            _a("BLAUPAUSEN-STAND: nicht lesbar (%s)" % _e9x)
        _a("ENDE FORTSCHRITT")
        # de_scan2: an
        # de_scan4: an
        with open(_pfad, "a", encoding="utf-8") as _fh:
            _fh.write("\n".join(_zl) + "\n")

    def _stufe_abschluss(self, tbl, kopf, status, zeilen=()):
        """Stufen-Kopf nach `stufe_status` beschriften und einfaerben
        (emm433/434, eine Stelle fuer Reprocessing und Science; die Bau-
        Stufen machen dasselbe im eigenen Block): "bereit" -> Zusatz
        "(Ready to deliver)", bleibt farbig; "erledigt" -> "(Completed)",
        Kopf und Zeilen grau, Hintergrund weg, Symbol im Disabled-Modus."""
        from ..sprache import t as _txt
        if status == "bereit":
            kopf.setText(0, kopf.text(0) + "  (" + _txt("Ready to deliver") + ")")
            kopf.setData(0, Qt.UserRole + 11, "bereit")
        elif status == "erledigt":
            kopf.setText(0, kopf.text(0) + "  (" + _txt("Completed") + ")")
            kopf.setData(0, Qt.UserRole + 11, "erledigt")
            for _c in range(tbl.columnCount()):
                kopf.setForeground(_c, QColor(theme.MUTED))
                kopf.setBackground(_c, QBrush())
            try:
                _ic = kopf.icon(0)
                if not _ic.isNull():
                    kopf.setIcon(0, QIcon(_ic.pixmap(18, QIcon.Disabled)))
            except Exception:
                pass
            for _z in (zeilen or ()):
                for _c in range(tbl.columnCount()):
                    _z.setForeground(_c, QColor(theme.MUTED))

    def _science_struktur(self, art="invention"):
        """WO werden Kopieren und Invention gemacht? EINE Quelle (Regel 9).

        emm529 (Nutzer: "im Runplanner bei Copying und Invention steht ja gar
        nicht, an welcher Station / Struktur man das machen soll, stattdessen
        steht da science slots - runs parallel to the build. Bitte aendere
        das").

        GEMESSEN, bevor etwas gebaut wurde (Regel 8a - gerufen wird die
        Funktion, nicht nachgerechnet): die Struktur-Wahl fuer Science gibt es
        laengst, sie wurde nur nirgends im Runplaner gezeigt.
        `_struct_for_activity("invention")` liefert die im Struktur-Tab
        ZUGEWIESENE Struktur (`bau_activity_struct["invention"]`) und sonst die
        Auto-Wahl unter den Strukturen, die Invention laut EVE ueberhaupt
        koennen (Refineries koennen es nicht, siehe `_STRUCT_TYPE_FIT`).
        Dieselbe Funktion rufen schon die Invention-Karte fuer ihre Zeile
        "Structure: X (Auto)" (mw_bauplan_tabs ~3801) und die Job-Zeit-Rechnung
        fuer Rig, Sicherheit und Rolle (~4551, emm325) - der Runplaner zeigt ab
        jetzt GENAU die Struktur, mit der auch gerechnet wird.

        KOPIEREN hat bewusst keinen eigenen Eintrag in `_STRUCT_ACTIVITIES`:
        die Zeitrechnung nimmt dafuer dieselbe Struktur und nur deren
        copy-Rig (`_struct_extra_rig_pct(inv_struct, "copy")`). Hier wird
        deshalb derselbe Name gezeigt - zwei Namen fuer eine Rechnung waeren
        die Fehlerklasse aus Sitzung 9.

        Rueckgabe: der Struktur-Name oder None (keine Struktur angelegt bzw.
        keine, die Science kann). None heisst UNBEKANNT - dann behauptet die
        Kopfzeile keinen Ort (Regel 1).
        """
        if not self.settings.get("bau_structures"):
            return None
        try:
            # emm720: der Runplaner zeigt den Science-Ort DIESES Plans -
            # die Plan-eigene Struktur-Wahl gilt mit.
            # emm1112: art="copy" -> die Kopier-Struktur (eigene Zuweisung,
            # sonst die Invention-Struktur).
            _s = self._struct_for_activity(
                art,
                override=getattr(self, "_bd_struct_override", None))
        except Exception:
            return None
        _n = (_s or {}).get("name")
        return _n or None

    KNOPF_H_RUNPLAN = 24

    def _knopf_hoehe_fest(self, huelle):
        """Zeilenhoehe fuer eine Knopf-Zeile im Runplaner (emm576). Die
        Kopier-Knoepfe bekommen eine FESTE Hoehe: ihre Wunschhoehe haengt an
        Schrift und Stil, und unter Windows (Schrift ~1,4x) wuchs der Knopf
        nach dem Bauen ueber die vorher gemessene Zeile hinaus - der untere
        Rand fehlte. Mit fester Hoehe ist die Zeile ausrechenbar: Knopf +
        Huellen-Rand + Zellpolster des Baums + Luft. Gibt die Hoehe zurueck,
        die der Aufrufer als sizeHint setzt."""
        from PySide6.QtWidgets import QPushButton as _QPB576
        for _b in huelle.findChildren(_QPB576):
            _b.setFixedHeight(self.KNOPF_H_RUNPLAN)
        _m = huelle.layout().contentsMargins() if huelle.layout() else None
        _rand = (_m.top() + _m.bottom()) if _m else 0
        huelle.setMinimumHeight(self.KNOPF_H_RUNPLAN + _rand)
        huelle.adjustSize()
        return max(36, self.KNOPF_H_RUNPLAN + _rand + 12)

    def _science_block(self, tbl, names, klapp_vorher):
        """Kopieren + Invention als eigene Runplaner-Bloecke (emm411, v2 emm425).

        emm425 (Nutzer: "die Job Runs und Runs/Copy stimmen nicht, nicht so
        wie ich es im Invention-Tab eingebe ... charaktere hinzuschalten wenn
        die Slots nicht reichen ... der richtig gewaehlte Decryptor als amber
        kopierbarer Knopf ... ein 4-Eck zum selber abhaken ... blauer/gruener
        Punkt sobald ESI gegenprueft"):
          * Zahlen = Invention-Karte: `_bd_invention_needs` + Regler
            (`_bd_inv_split`) + Slots; die Karte frischt den Block nach jeder
            Neuberechnung auf (`_science_block_auffrischen`) - vorher wurde er
            nur beim Runplaner-Aufbau gezeichnet und zeigte veraltete Werte.
          * Verteilung auf die Charaktere mit Haken "Copy" bzw. "Inv"
            (`bau_copy_chars` / `bau_invention_chars`) nach ihren MAXIMALEN
            Science-Slots (wie die Bau-Stufen, Entscheid Sitzung 11);
            reichen sie nicht, kommt eine zweite Auflistung ("wave 2").
          * Haken je Zeile (Schluessel "copy|cid|t1bp" / "inv|cid|t2bp",
            Charakter "char|copy|cid" / "char|inv|cid") - gespeichert wie die
            Bau-Haken, der Fehlklick-Abgleich (haken_ohne_job) prueft sie mit
            gegen ESI (Produkt-ID der Science-Jobs = Blaupause). Sie wirken
            auf KEINE Rechnung (die Schluessel stehen nicht in
            `_bd_runplan_runs_by_key`).
          * ESI-Punkt: laufender Kopier-/Invention-Job dieses Charakters =
            blauer Punkt, fertig (abholbereit) = gruener Punkt."""
        from ..sprache import t as _txt
        from PySide6.QtWidgets import QTreeWidgetItem
        from .mw_helpers import (science_verteilen, kopier_schritte,
                                 science_dauer,
                                 t1_original_lage as _t1lage512)
        self._bd_science_names = names          # fuer _science_block_auffrischen
        self._bd_science_dauer = {}             # emm1054: echte Dauer je Stufe
        # (emm1099) "nichts zu erforschen" ist eine Auskunft - leer, nicht None.
        from .mw_helpers import forschung_eingabe_schlank as _fes1099
        self._bd_forschung_eingabe = _fes1099((), {}, (), (), ())
        needs = {int(b): i for b, i in
                 (getattr(self, "_bd_invention_needs", None) or {}).items()
                 if int((i or {}).get("attempts") or 0) > 0}
        if not needs:
            return
        split = getattr(self, "_bd_inv_split", None) or {}
        slots = int(getattr(self, "_bd_inv_slots", 10) or 10)
        aktiv = getattr(self, "_bd_active_jobs_alle", None) or {}
        checked = getattr(self, "_bd_runplan_checked", None)
        if checked is None:
            checked = set()
        dec_map = getattr(self, "_bd_decryptor_map", None) or {}
        # Namen: erst die des Plans, Luecken aus dem Namens-Cache (ohne Netz),
        # was DANACH noch fehlt per ESI nachladen (emm700, Discord-Bug
        # "Robust" 18.10.2026: "#1033" statt Blaupausen-Name unter Invent T2 -
        # seltene T2-Blaupausen, die der frueheste Namens-Resolve des Plans
        # noch nicht kannte, weil _bd_invention_needs erst SPAETER entsteht
        # als jener Resolve-Lauf). DIESELBE Zwei-Stufen-Regel wie an jeder
        # anderen Namens-Stelle dieser Datei (Zeilen ~800, ~1878, ~8546) -
        # hier fehlte nur die zweite Stufe.
        _ids = set(needs) | {int(i.get("t1") or 0) for i in needs.values()}
        nm = dict(names or {})
        _fehlen = [i for i in _ids if i and not nm.get(i)]
        if _fehlen:
            try:
                nm.update(store.cached_names(_fehlen) or {})
            except Exception:
                pass
            _fehlen2 = [i for i in _fehlen if not nm.get(i)]
            if _fehlen2:
                try:
                    nm.update(esi.resolve_names(_fehlen2) or {})
                except Exception:
                    pass

        def _name(tid):
            return str(nm.get(int(tid)) or f"#{tid}")

        try:
            _cnames = {int(c["character_id"]): c.get("character_name")
                       for c in (store.list_characters() or [])}
        except Exception:
            _cnames = {}
        _max = self.settings.get("bau_char_slots") or {}

        def _chars(key):
            """[(cid, science-slots)] der Charaktere mit diesem Haken."""
            out = []
            for c in (self.settings.get(key) or []):
                try:
                    _m = (_max.get(str(c)) or [0, 0, 0])
                    out.append((int(c), int(_m[2]) if len(_m) > 2 else 0))
                except (TypeError, ValueError):
                    continue
            return out

        # JEDER LAUFENDE JOB ZAEHLT NUR EINMAL (emm519, Nutzer 11.10.2026:
        # "ich kopiere gerade eine punisher original blueprint, die erste
        # welle von peanut motor macht das genau nach job runs und
        # runs/copys. und die 2te welle ist einfach auch mit blauem punkt
        # hinten dran, obwohl es nicht die selben job runs sind ... das
        # muesste ESI und Runplaner doch erkennen, dass die 2te welle nicht
        # laufen kann"). Vorher fragte `_punkt` nur "gibt es irgendeinen Job
        # dieses Items bei diesem Charakter" - mit EINEM laufenden Kopierjob
        # bekamen damit ALLE Wellen denselben Punkt, obwohl physisch nur
        # einer laufen kann (ein Original, emm510). Jetzt wird der Pool je
        # (Item, Aktivitaet, Charakter) VERBRAUCHT: die erste Welle nimmt
        # ihre Jobs, die naechste bekommt nur, was uebrig ist. Dieselbe
        # Regel wie `budget_eigene_zuerst` bei den Bau-Stufen.
        _job_pool = {}
        # (emm1313) dieselben laufenden Jobs als OBJEKTE (fruehes Ende
        # zuerst) - fuer die Restzeit der Zeile, die sie verbraucht.
        _job_lauf1313 = {}
        _punkt_rest1313 = [None]
        _sc_rest1313 = {5: None, 8: None}      # (start, ende) des letzten Jobs je Stufe

        def _rest_setzen1313(z, act):
            _r = _punkt_rest1313[0]
            if _r:
                z.setData(3, ROLLE_REST, _r)
                if _sc_rest1313[act] is None or _r[1] > _sc_rest1313[act][1]:
                    _sc_rest1313[act] = _r                  # emm1315
                _zp1314 = z.parent()                    # emm1314
                if _zp1314 is not None:
                    _cr1314 = _zp1314.data(3, ROLLE_REST)
                    if not _cr1314 or _r[1] > _cr1314[1]:
                        _zp1314.setData(3, ROLLE_REST, _r)

        _fremd1168 = [None]          # Charaktername des zuletzt fremd erkannten Jobs
        _fremd_weg1168 = set()       # job_ids, die schon einer Zeile gehoeren

        def _punkt(tid, act, cname, brauch=1, genau=None):
            """'run' / 'done' / None je ESI-Job dieses Charakters - und
            VERBRAUCHT bis zu `brauch` Jobs aus dem Pool dieser Zeile."""
            _key = (int(tid), int(act), cname or "")
            _punkt_rest1313[0] = None
            if _key not in _job_pool:
                _lauf, _fertig = [], []
                for j in (aktiv.get(int(tid)) or []):
                    if int(j.get("activity_id") or 0) != act:
                        continue
                    if cname and j.get("char") and j.get("char") != cname:
                        continue
                    if (j.get("job_id") is not None
                            and j.get("job_id") in _fremd_weg1168):
                        continue          # gehoert schon einer fremden Zeile
                    if j.get("status") == "ready":
                        _fertig.append(j)
                    elif j.get("status") in ("active", "paused"):
                        _lauf.append(j)
                _job_pool[_key] = [len(_lauf), len(_fertig)]
                _job_lauf1313[_key] = sorted(
                    _lauf, key=lambda _q: str(_q.get("end_date") or ""))
            _n_lauf, _n_fertig = _job_pool[_key]
            _nimm = max(1, int(brauch or 1))
            _st = None
            if _n_lauf > 0:
                _st = "run"
                _gen1313 = _job_lauf1313.get(_key) or []
                _punkt_rest1313[0] = _rest_jobs1313(_gen1313[:_nimm],
                                                    self._iso_job_ts)
                del _gen1313[:_nimm]
                _n_lauf = max(0, _n_lauf - _nimm)
            elif _n_fertig > 0:
                _st = "done"
                _n_fertig = max(0, _n_fertig - _nimm)
            _job_pool[_key] = [_n_lauf, _n_fertig]
            # (emm1168) KEIN JOB BEIM CHARAKTER DER ZEILE: dann zaehlt ein
            # Job eines ANDEREN Charakters - aber nur, wenn Job-Runs und
            # Runs je Kopie exakt stimmen (`genau`).
            _fremd1168[0] = None
            if _st is None and genau and cname:
                from .mw_helpers import kopier_job_fremd as _kjf1168
                _tr1168 = _kjf1168(aktiv.get(int(tid)) or [], act, cname,
                                   genau[0], genau[1], _fremd_weg1168)
                if _tr1168:
                    _st = _tr1168[0]
                    _fremd1168[0] = _tr1168[1]
                    if _st == "run" and _tr1168[2] is not None:      # emm1313
                        _punkt_rest1313[0] = _rest_jobs1313(
                            [_q for _q in (aktiv.get(int(tid)) or [])
                             if _q.get("job_id") == _tr1168[2]],
                            self._iso_job_ts)
                    if _tr1168[2] is not None:
                        _fremd_weg1168.add(_tr1168[2])
            return _st

        # GANZ OBEN (emm434, Nutzer: "Copy und Invention wuerde ich ganz nach
        # oben setzen ueber Fuel, weil das kann man direkt ganz am Anfang
        # machen"): die Koepfe kommen an Position 0 und 1 des Baums.
        _pos_sc = [0]

        def _kopf(text, key, tip):
            it = QTreeWidgetItem([text, "", "", "", "", ""])
            _f = it.font(0); _f.setBold(True); _f.setPointSize(_f.pointSize() + 2)
            it.setFont(0, _f)
            _bg = QColor(theme.VIOLET); _bg.setAlpha(38)
            for _c in range(6):
                it.setBackground(_c, QBrush(_bg))
            it.setForeground(0, QColor(theme.VIOLET))
            it.setIcon(0, icons.icon("flask", farbe=theme.VIOLET))
            it.setToolTip(0, tip)
            it.setFlags(it.flags() & ~Qt.ItemIsUserCheckable)
            tbl.insertTopLevelItem(_pos_sc[0], it)
            _pos_sc[0] += 1
            # de_scan5: aus - interner Klapp-Schluessel, nie sichtbar
            it.setData(0, Qt.UserRole + 6, "stufe|" + key)
            # de_scan5: an
            return it

        def _struck(it):
            for c in range(tbl.columnCount()):
                f = it.font(c); f.setStrikeOut(True); it.setFont(c, f)
                if it.data(c, Qt.UserRole + 5) is None:
                    it.setData(c, Qt.UserRole + 5, it.foreground(c))
                it.setForeground(c, QColor(theme.GREEN))

        def _haken(it, key):
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setData(0, Qt.UserRole + 6, key)
            if key in checked:
                it.setCheckState(0, Qt.Checked)
                _struck(it)
            else:
                it.setCheckState(0, Qt.Unchecked)

        def _char_zeile(parent, cid, welle, jobs, cap, art):
            _wsuf = f"|w{welle}" if welle > 1 else ""
            _cn = _cnames.get(int(cid)) or (str(cid) if cid else _txt(
                "no character ticked"))
            ci = QTreeWidgetItem([
                _cn + ("  ·  " + _txt("round {n}").format(n=welle)
                       if welle > 1 else ""),
                "", _txt("{n}/{cap} slots").format(n=jobs, cap=cap), "", ""])
            ci.setForeground(0, QColor(theme.CYAN))
            if not cid:
                ci.setToolTip(0, _txt(
                    "Tick characters for „Copy“ / „Inv“ under "
                    "Build characters – then the jobs are spread over "
                    "their science slots."))
            _haken(ci, f"char|{art}|{cid}{_wsuf}")
            parent.addChild(ci)
            return ci, _wsuf, _cn

        def _knopf(text, tip, slot):
            b = QPushButton(text)
            b.setCursor(Qt.PointingHandCursor)
            b.setMinimumHeight(24)
            b.setToolTip(tip)
            b.setStyleSheet(
                f"QPushButton{{background:{theme.PANEL2}; "
                f"border:1px solid {theme.AMBER_DIM}; color:{theme.AMBER}; "
                f"border-radius:{theme.RAD_KLEIN}; padding:0px 10px; font-weight:700;}}"
                f"QPushButton:hover{{border-color:{theme.AMBER}; "
                f"background:{theme.PANEL};}}")
            b.clicked.connect(slot)
            return b

        def _knoepfe_sperren(knoepfe):
            # GEDECKT = GESPERRT UND GRAU (emm1244) - dieselbe Regel und
            # derselbe Satz wie in den Bau-Stufen (emm820).
            for _b in knoepfe:
                _b.setEnabled(False)
                _b.setStyleSheet(
                    f"QPushButton{{background:{theme.PANEL2}; "
                    f"border:1px solid {theme.MUTED}; color:{theme.MUTED}; "
                    f"border-radius:{theme.RAD_KLEIN}; padding:0px 10px; "
                    f"font-weight:700;}}")
                _b.setToolTip((_b.toolTip() or "") + "\n" + _txt(
                    "This line is already covered (delivered or in "
                    "build) - nothing left to copy or start here. "
                    "The run count stays as a record of what was "
                    "planned."))

        def _knopf_zeile(z, knoepfe, aus=False):
            _cw = QWidget(); _cl = QHBoxLayout(_cw)
            _cl.setContentsMargins(4, 2, 4, 2); _cl.setSpacing(6)
            if aus:
                _knoepfe_sperren(knoepfe)
            for _b in knoepfe:
                _cl.addWidget(_b)
            _cl.addStretch()
            # KNOPF-HOEHE FEST (emm576, Nutzer 17.10.2026: "Gelbe
            # Kopier-Buttons im Runplaner sind teilweise immernoch
            # abgeschnitten unten") - siehe _knopf_hoehe_fest.
            _h9 = self._knopf_hoehe_fest(_cw)
            z.setSizeHint(2, QSize(0, _h9))
            tbl.setItemWidget(z, 2, _cw)

        # ABGELIEFERT (emm434): ESI-Jobs dieser Aktivitaet, NACH dem
        # Einfrieren gestartet (ungespeichert/nicht eingefroren: nur Haken).
        _seit_sc = None
        _pid_sc = getattr(self, "_bd_open_plan_id", None)
        if _pid_sc is not None:
            for _p_sc in (self.settings.get("bau_saved_plans") or []):
                if str(_p_sc.get("id")) == str(_pid_sc):
                    _seit_sc = (_p_sc.get("frozen") or {}).get("ts")
                    break
        _gel_sc = getattr(self, "_bd_delivered_jobs", None) or []

        def _geliefert(tid, act):
            if _seit_sc is None:
                return False
            for _j in _gel_sc:
                try:
                    if (int(_j.get("product_type_id") or 0) != int(tid)
                            or int(_j.get("activity_id") or 0) != act):
                        continue
                except (TypeError, ValueError):
                    continue
                _ts = self._iso_job_ts(_j.get("start_date"))
                if _ts is not None and float(_ts) >= float(_seit_sc):
                    return True
            return False

        # GELIEFERT JE ZEILE (emm1264, Nutzer 05.12.2026 mit Bild: "5
        # Teilweise ausgegraut, teilweise nicht" und "Knopf sperre wenn ESI
        # einen punkt setzt"). `_geliefert` oben sagt nur "IRGENDEIN Job
        # dieser Blaupause ist geliefert" - stand eine Blaupause bei zwei
        # Charakteren (bei ihm: Small Core Defense Field Extender II,
        # Banana Motor 1 Job, Leziris Getflow 8 Jobs), bekamen BEIDE Zeilen
        # den gruenen Punkt, waehrend die Knoepfe (emm1254) aktiv blieben.
        # Jetzt EINE Entscheidung je Zeile fuer Punkt UND Sperre: gezaehlt
        # werden die gelieferten Jobs des CHARAKTERS der Zeile, und eine
        # Zeile verbraucht so viele, wie sie Jobs hat (zweite Welle
        # desselben Charakters bekommt nur, was uebrig ist). Ein gelieferter
        # Job OHNE Charakter-Angabe (alter Stand) geht an die erste Zeile,
        # die ihn braucht.
        _gel_pool1264 = {}

        def _geliefert_zeile(tid, act, cid, brauch=1, fremde=False):
            from .mw_helpers import (gelieferte_je_charakter,
                                     gelieferte_nehmen)
            if _seit_sc is None:
                return False
            _k = (int(tid), int(act))
            if _k not in _gel_pool1264:
                _gel_pool1264[_k] = gelieferte_je_charakter(
                    _gel_sc, tid, act, _seit_sc, self._iso_job_ts)
            return gelieferte_nehmen(_gel_pool1264[_k], cid, brauch, fremde)

        def _zeilen_zustand(tid, act, cname, key, punkt=None, gel=None):
            """offen / laeuft / bereit / erledigt einer Science-Zeile.

            `punkt` ist das BEREITS gezogene Ergebnis von `_punkt` derselben
            Zeile (emm519): ein zweiter Aufruf wuerde den Job-Pool ein
            zweites Mal verbrauchen und der naechsten Welle ihren Punkt
            wegnehmen."""
            _p = punkt if punkt is not None else _punkt(tid, act, cname)
            if _p == "run":
                return "laeuft"
            if _p == "done":
                return "bereit"
            # (emm1264) `gel` = die Entscheidung DIESER Zeile
            # (`_geliefert_zeile`); ohne sie der alte, grobe Blick.
            _gel1264 = gel if gel is not None else _geliefert(tid, act)
            if _gel1264 or key in checked:
                return "erledigt"
            return "offen"

        def _abschluss(kopf, zust, zeilen):
            from .mw_helpers import stufe_status as _ss
            _st = _ss(bool(zust) and all(z != "offen" for z in zust),
                      zust.count("laeuft"), zust.count("bereit"))
            self._stufe_abschluss(tbl, kopf, _st, zeilen)
            return _st

        def _setze_punkt(z, st):
            if st == "geliefert":
                z.setIcon(0, icons.gruener_punkt())
                z.setToolTip(0, _txt("ESI: this job is delivered."))
            if st == "done":
                z.setIcon(0, icons.gruener_punkt())
                z.setToolTip(0, _txt("ESI: this job is finished – ready "
                                     "to deliver."))
            elif st == "run":
                z.setIcon(0, icons.lauf_punkt())
                z.setToolTip(0, _txt("ESI: this job is running."))

        # CHARAKTERZEILEN DES SCIENCE-BLOCKS (emm1244): {id(Zeile): (Zeile,
        # [gedeckt je Position])} - am Ende hakt MoMa jede Zeile ab, deren
        # Positionen ALLE gedeckt sind (wie in den Bau-Stufen).
        _ci_zust1244 = {}
        # GEDECKT WIRD JE ZEILE ENTSCHIEDEN, NICHT JE BLAUPAUSE (emm1254,
        # Befund der Durchsicht): `_geliefert` sagt nur "IRGENDEIN Job dieser
        # Blaupause ist seit dem Einfrieren abgeliefert". Stehen ZWEI Zeilen
        # fuer dieselbe Blaupause da (zweite Runde bei mehr Jobs als Slots,
        # zusaetzliche Kopien zum Bauen), sperrte die erste Lieferung auch
        # die Knoepfe der zweiten und hakte den Charakter ab - obwohl dort
        # noch zu starten war. Deshalb sammelt der Block seine Zeilen hier
        # und entscheidet NACH den Schleifen: der eigene ESI-Punkt (laeuft /
        # bereit) oder der eigene Hand-Haken decken die Zeile immer; die
        # Lieferung nur, wenn die Zeile die EINZIGE ihrer Blaupause ist.
        _sc_zeilen1254 = []     # (tid, act, ci, knoepfe, punkt, hand)

        # ZWEITER DURCHGANG (emm1265): was die Zeile dafuer braucht - das
        # Baum-Element, ihre Stelle in der Zustandsliste, Charakter, Jobs.
        _sc_mehr1265 = []       # je Zeile (z, zustandsliste, index, cid, jobs)

        def _sc_merken1254(tid, act, ci, knoepfe, punkt, hand,
                           z=None, zust=None, cid=None, brauch=1):
            _sc_zeilen1254.append((int(tid), int(act), ci, list(knoepfe),
                                   bool(punkt), bool(hand)))
            _sc_mehr1265.append((z, zust,
                                 (len(zust) - 1) if zust is not None else -1,
                                 cid, brauch))

        def _sc_fremde1265(act):
            """Zeilen dieser Aktivitaet, die ESI noch nicht deckt, bekommen
            die UEBRIGEN gelieferten Jobs anderer Charaktere (emm1265,
            Nutzer 05.12.2026: "faehrt ein anderer charakter den job ist
            egal, hauptsache job ist erledigt, kann ausgegraut werden").
            Erst JETZT, nachdem jede Zeile ihre eigenen genommen hat."""
            for _ix, _e in enumerate(list(_sc_zeilen1254)):
                _t6, _a6, _c6, _k6, _p6, _h6 = _e
                if _a6 != act or _p6:
                    continue
                _z6, _zu6, _iz6, _cid6, _br6 = _sc_mehr1265[_ix]
                if _z6 is None:
                    continue
                if not _geliefert_zeile(_t6, _a6, _cid6, _br6, fremde=True):
                    continue
                _sc_zeilen1254[_ix] = (_t6, _a6, _c6, _k6, True, _h6)
                _setze_punkt(_z6, "geliefert")
                _z6.setToolTip(0, _txt(
                    "ESI: this job is delivered – run by another "
                    "character than planned."))
                if _zu6 is not None and 0 <= _iz6 < len(_zu6):
                    _zu6[_iz6] = "erledigt"
        _sortiert = sorted(needs.items(), key=lambda kv: _name(kv[0]).lower())
        _auf = {}
        for bp, info in _sortiert:
            _auf[bp] = industry.kopien_aufteilung(
                int(info.get("attempts") or 0),
                int(info.get("runs_je_kopie") or 1), slots=slots,
                kopien=int(split.get(int(bp)) or split.get(str(bp)) or 1),
                prob=info.get("prob"))

        # ---- Kopieren: EIN Kopierjob je T1-Original -----------------------
        # WO? (emm529) Die Stufen-Koepfe tragen den Strukturnamen im selben
        # Format wie die Bau-Stufen ("4. Components  ·  Dockside
        # Innovations"); der alte Zusatz ueber die Science-Slots steht jetzt
        # im Tooltip, wo er nicht den Ort verdeckt.
        _sc_struct = self._science_struktur()
        _sc_suffix = ("  ·  " + _sc_struct) if _sc_struct else (
            "  ·  " + _txt("no structure for science yet – set one in the "
                           "Structures tab"))
        # KOPIEREN HAT SEINEN EIGENEN ORT (emm1112).
        _cp_struct = self._science_struktur("copy")
        _cp_suffix = ("  ·  " + _cp_struct) if _cp_struct else _sc_suffix
        _sc_tip = ("\n" + _txt("Science slots – these runs go parallel to the "
                               "build.")
                   + ("\n" + _txt("Structures as assigned to invention and "
                                  "copying in the Structures tab; without "
                                  "its own choice, copying uses the "
                                  "invention structure.")
                      if _sc_struct else ""))
        # T3 GEHOERT NICHT INS KOPIEREN (emm831, Nutzer-Screenshot 05.11.2026:
        # der Runplaner plante eine Stufe "Copying" samt belegtem Science-Slot
        # fuer einen Confessor). Aus einem Ancient Relic wird NICHT kopiert -
        # es wird je Versuch verbraucht. Die Jobgebuehr dafuer ist seit emm826
        # weg, die geplante ARBEIT stand noch drin.
        # ZUERST die Auftraege, DANN der Kopf: bleibt nichts uebrig (reiner
        # T3-Plan), darf auch keine leere Stufe "Copying" dastehen.
        _copy_auftr = [(bp, 1) for bp, _i in _sortiert
                       if _auf[bp].get("kopien")
                       and not (needs.get(bp) or {}).get("relic_id")]
        # ZUSATZKOPIEN FUER DEN BAU (emm1123): eigene Kopierjobs am selben
        # T1-Original, NACH den Invention-Kopien. Schluessel = -tid (eine
        # echte Blaupause ist nie negativ). `_nk` = `needs` + diese Jobs.
        _nk = dict(needs)
        _zus1123 = {}
        if _copy_auftr:
            try:
                _zus1123 = self._zusatz_aktiv()
            except Exception:
                _zus1123 = {}
        for _zt, _zz in sorted(_zus1123.items()):
            _zk = -int(_zt)
            _nk[_zk] = {"t1": int(_zz["t1"]), "cpr": float(_zz["cps"]),
                        "zusatz": int(_zt)}
            _auf[_zk] = {"kopien": int(_zz["k"]) - 1,
                         "runs_je_kopie": int(_zz["runs"])}
            _copy_auftr.append((_zk, 1))
        _k = _kopf("⚗ " + _txt("Copying") + _cp_suffix,
                   "copying",
                   _txt("Copy your T1 originals for invention. Same numbers "
                        "as the Invention tab – the slider there sets the "
                        "parallel copies.") + _sc_tip) if _copy_auftr else None
        # DIE ZEIT STEHT AUCH HIER (emm1036) - und seit emm1054 ist es die
        # ECHTE Dauer mit den Science-Slots der angekreuzten Charaktere
        # (`science_dauer` ueber genau die Verteilung, die darunter steht),
        # nicht mehr alle Jobs nacheinander (151 Tage statt weniger Tage).
        _zeit_tip1036 = _txt("With the science slots of your ticked "
                             "characters: a job starts as soon as a slot is "
                             "free. Two copy jobs from the same original run "
                             "one after the other.")
        _k_zust, _k_zeilen = [], []
        _copy_chars = _chars("bau_copy_chars") or [(0, max(1, slots))]
        # AUS EINER KOPIE KANN MAN NICHT KOPIEREN (emm510, Nutzer: "der
        # Runplaner rechnet beim Kopieren meine blueprint copys als ob sie
        # originale waeren ... ich habe 1 originale also kann ich nur 1mal
        # kopieren ... das muesste ich in 2 schritten erledigen"): brauchen
        # MEHRERE T2-Blaupausen dasselbe T1-Original, laufen je T1
        # hoechstens so viele Kopierjobs GLEICHZEITIG, wie Originale (BPOs)
        # frei da sind - der Rest startet als spaetere WELLE, wenn das
        # Original wieder frei ist. Verteilung je Schritt, Wellen-Nummern
        # fortlaufend (dieselbe Welle-n-Anzeige wie bei vollen Slots).
        # AUS DEM CACHE, NICHT AUS DER GESPEICHERTEN ZAEHLUNG (emm536):
        # die alterte (s. _fill_blueprint_tab) - mit einer zu alten Zahl
        # teilt der Runplaner die Kopierjobs in zu viele oder zu wenige
        # Schritte. Dieselbe Rohliste wie ueberall sonst (Regel 9).
        _cache536 = getattr(self, "_bd_owned_bp_cache", None)
        _orig510 = (self.bp_besitz_zaehlen(_cache536)[0]
                    if _cache536 is not None
                    else (getattr(self, "_bd_bp_owned_counts", None) or {}))
        _t1je510 = {bp: int((needs.get(bp) or {}).get("t1") or 0)
                    for bp, _i in _sortiert}
        for _zk in [b for b in _nk if b < 0]:
            _t1je510[_zk] = int(_nk[_zk]["t1"])
        # ZEIT JE ZUGEWIESENEM CHARAKTER (emm1161): `cpr`/`ipa` der Karte
        # gelten fuer deren Charakter - hier wird auf den umgerechnet, dem
        # der Job zugeteilt ist. Ohne geladene Skills bleibt die Zahl.
        from .mw_helpers import science_skills as _ssk1161
        from .mw_helpers import science_zeit_je_char as _szc1161
        _alle1161 = self.settings.get("bau_char_skills") or {}

        def _sek1161(bp, cid, art):
            info = _nk.get(bp) or {}
            return _szc1161(info.get("cpr" if art == "copy" else "ipa"), art,
                            info.get("zeit_skills"),
                            _ssk1161(_alle1161.get(str(cid))))
        # DER SCHNELLERE BEKOMMT DEN GROESSEREN JOB (emm1162) - ausser der
        # Plan hat in dieser Stufe schon GESETZTE HAKEN: deren Schluessel
        # tragen den Charakter (`copy|cid|t1`, `inv|cid|bp`), eine neue
        # Zuteilung liesse sie ins Leere zeigen. Dann bleibt die alte Reihe.
        from .mw_helpers import science_schnell_zuerst as _ssz1162

        def _tempo1162(art):
            return lambda _c: _szc1161(1.0, art, (0, 0),
                                       _ssk1161(_alle1161.get(str(_c))))
        _fest_c1162 = any(str(_h).startswith("copy|") for _h in checked)
        _fest_i1162 = any(str(_h).startswith("inv|") for _h in checked)
        # DIE REIHE BLEIBT AUCH NACH DEM ERSTEN HAKEN (emm1180): ohne Haken
        # schnell zuerst UND gemerkt; mit Haken gilt das Gemerkte.
        from .mw_helpers import science_reihe as _sr1180
        try:
            _gem1180 = set(self._runplan_ziel_jetzt().get("science_schnell")
                           or [])
        except Exception:
            _gem1180 = set()
        _schnell_c1180 = _sr1180(_fest_c1162, "copy" in _gem1180)
        _schnell_i1180 = _sr1180(_fest_i1162, "inv" in _gem1180)
        _neu1180 = set(_gem1180)
        if not _fest_c1162:
            _neu1180.add("copy")
        if not _fest_i1162:
            _neu1180.add("inv")
        if _neu1180 != _gem1180:
            try:
                self._science_reihe_merken(_neu1180)
            except Exception as _e1180:
                self._log_exception("Science order: remember", str(_e1180))
        _cdauer1162 = lambda _b: (
            float((_nk.get(_b) or {}).get("cpr") or 0)
            * _auf[_b]["kopien"] * _auf[_b]["runs_je_kopie"])
        if _schnell_c1180:
            _, _copy_chars = _ssz1162([], _copy_chars, _cdauer1162,
                                      _tempo1162("copy"))
        _vert510 = []
        _wab510 = 0
        for _s510, _grp510 in enumerate(kopier_schritte(
                _copy_auftr, _t1je510, _orig510)):
            _wmax510 = _wab510
            if _schnell_c1180:
                _grp510, _ = _ssz1162(_grp510, [], _cdauer1162,
                                      _tempo1162("copy"))
            for cid, welle, liste in science_verteilen(_grp510, _copy_chars):
                welle += _wab510
                _wmax510 = max(_wmax510, welle)
                _vert510.append((cid, welle, liste, _s510))
            _wab510 = _wmax510
        _cp1054 = science_dauer(
            [(_c, _w, _l) for _c, _w, _l, _s in _vert510],
            lambda _b, _c: (_sek1161(_b, _c, "copy")
                            * _auf[_b]["kopien"] * _auf[_b]["runs_je_kopie"]),
            mit_char=True,
            slots=dict(_copy_chars),
            # emm1058: dasselbe T1-Original traegt nur EINEN Kopierjob zur
            # Zeit - die Folge-Welle wartet auf DIESES Original, nicht auf
            # den laengsten Job der Welle davor.
            kette=lambda _b: _t1je510.get(_b) or None)
        self._bd_science_dauer["copy"] = _cp1054
        if _k is not None and _cp1054 > 0:
            _k.setText(3, "≈" + self._fmt_dur(_cp1054))
            _k.setToolTip(3, _zeit_tip1036)
        for cid, welle, liste, _s510 in _vert510:
            _cap = dict(_copy_chars).get(cid, 0) or max(1, slots)
            ci, _wsuf, _cn = _char_zeile(_k, cid, welle,
                                         sum(n for _b, n in liste), _cap, "copy")
            for bp, _n in liste:
                info = _nk[bp]
                a = _auf[bp]
                _zb1123 = bool(info.get("zusatz"))
                _t1 = int(info.get("t1") or 0)
                _t1nm = _name(_t1)
                _basis1 = (_t1nm[:-len(" Blueprint")]
                           if _t1nm.endswith(" Blueprint") else _t1nm)
                _dauer = (_sek1161(bp, cid, "copy")
                          * a["kopien"] * a["runs_je_kopie"])
                z = QTreeWidgetItem([_t1nm, str(a["kopien"]), "",
                                     ("≈" + self._fmt_dur(_dauer)) if _dauer else "",
                                     _txt("Copy job"), ""])
                z.setTextAlignment(1, Qt.AlignCenter)
                if _zb1123:
                    z.setText(4, _txt("Copy job") + " · "
                              + _txt("extra copies for building"))
                    z.setForeground(4, QColor(theme.CYAN))
                    z.setToolTip(4, _txt(
                        "Extra copies so that the T1 item is built on "
                        "several slots at once. Start this copy job AFTER "
                        "the copies for the invention. The original "
                        "builds one share itself."))
                if _s510:
                    # emm510: Spalte "Stage" sagt WARUM dieser Job wartet.
                    _kap510 = max(1, int(_orig510.get(_t1, 0) or 0))
                    z.setText(4, _txt("Copy job") + " · "
                              + _txt("step {s} (only {n} original(s))")
                              .format(s=_s510 + 1, n=_kap510))
                    z.setForeground(4, QColor(theme.AMBER))
                    z.setToolTip(4, _txt(
                        "You cannot copy from a copy: the T1 original is "
                        "busy in the copy job before – start this one when "
                        "it is free again."))
                # BESITZT ER DAS ORIGINAL? (emm512) Dieselbe EINE Quelle wie
                # die Kopieranleitung der Karte (Regel 9) - ohne geladenen
                # Besitz bleibt die Zeile stumm.
                _lg512, _bo512, _bc512 = _t1lage512(
                    _t1, getattr(self, "_bd_owned_bp_cache", None),
                    self._bd_bp_im_job_wirksam(),
                    getattr(self, "_bd_bp_fehler", None))
                if _lg512 in ("copies_only", "none"):
                    z.setText(4, z.text(4) + " · " + (
                        _txt("you only own copies – not the original")
                        if _lg512 == "copies_only" else
                        _txt("you do not own this original")))
                    z.setForeground(4, QColor(theme.RED))
                    z.setToolTip(4, _txt(
                        "You cannot copy from a copy: buy or research the "
                        "T1 original first."))
                # Rechtsklick/Strg+C: Basis OHNE " Blueprint" - _bp_name_for
                # haengt das Suffix selbst an (sonst stuende es doppelt da).
                z.setData(0, Qt.UserRole + 8, _basis1)
                z.setData(0, Qt.UserRole + 7, 1)
                # DER NAME DER ZEILE IST DER KNOPF - AUCH BEI COPYING UND
                # INVENTION (emm1308; Nutzer 07.12.2026: "jeder Blueprint,
                # ERZ Reaction name soll der Amber knopf sein. beim
                # draufklicken auf den namen wird schon kopiert", und am
                # 08.12.2026 auf meine Frage, ob der Klick hier die
                # T1-Blaupause kopieren soll: "Ja, T1 kopieren"). Hinterlegt
                # ist jetzt der GANZE Name der T1-Blaupause - genau das, was
                # der Klick (und Strg+C) kopiert; `_bp_name_for` haengt an
                # eine Zeile mit Namens-Knopf nichts mehr an (emm1305). Der
                # eigene Knopf "Copy T1 Blueprint" ist weg.
                if _t1nm and not _t1nm.startswith("#"):
                    z.setData(0, Qt.UserRole + 8, _t1nm)
                    z.setData(0, ROLLE_NAMENSKNOPF, "an")
                # de_scan6: aus - interner Haken-Schluessel, nie sichtbar
                _hk1123 = (f"copy|{cid}|{_t1}|bau{_wsuf}" if _zb1123
                           else f"copy|{cid}|{_t1}{_wsuf}")
                # de_scan6: an
                _haken(z, _hk1123)
                ci.addChild(z)
                _pk519 = _punkt(_t1, 5, _cnames.get(int(cid)),
                                genau=(a["kopien"], a["runs_je_kopie"]))
                _setze_punkt(z, _pk519)
                _rest_setzen1313(z, 5)
                if _pk519 and _fremd1168[0]:
                    z.setToolTip(0, _txt(
                        "ESI: this exact job (same job runs and runs per copy) is with {name}, not with the character of this row.").format(name=_fremd1168[0]))
                # de_scan6: aus - interner Haken-Schluessel, nie sichtbar
                _gz1264 = (not _pk519) and _geliefert_zeile(_t1, 5, cid, 1)
                _zz = _zeilen_zustand(_t1, 5, _cnames.get(int(cid)),
                                      _hk1123, _pk519, gel=_gz1264)
                # de_scan6: an
                if _gz1264:
                    _setze_punkt(z, "geliefert")
                _k_zust.append(_zz)
                _k_zeilen += [z, ci]
                _aus1244k = False       # entschieden nach der Schleife
                # de_scan6: aus - "Job Runs"/"Runs/Copy" sind die EVE-
                # Feldnamen im Kopierfenster und bleiben in jeder
                # Sprachfassung englisch (wie in der Invention-Karte).
                _kn1254 = [
                    _knopf(f"Job Runs: {a['kopien']}",
                           _txt("Click copies {r} – paste it into the "
                                "field in game.").format(r=a["kopien"]),
                           lambda _c=False, _v=a["kopien"], _n=_t1nm:
                           self._copy_runs_value(_v, _n)),
                    _knopf(f"Runs/Copy: {a['runs_je_kopie']}",
                           _txt("Click copies {r} – paste it into the "
                                "field in game.").format(r=a["runs_je_kopie"]),
                           lambda _c=False, _v=a["runs_je_kopie"], _n=_t1nm:
                           self._copy_runs_value(_v, _n))]
                _sc_merken1254(_t1, 5, ci, _kn1254,
                               bool(_pk519) or _gz1264,
                               _hk1123 in checked,
                               z=z, zust=_k_zust, cid=cid, brauch=1)
                _knopf_zeile(z, _kn1254,
                    aus=_aus1244k)
                # de_scan6: an
            # Charakterzeilen ZU wie bei den Bau-Stufen; der Nutzer-Klapp
            # gewinnt (emm400-Gedaechtnis).
            ci.setExpanded(bool(klapp_vorher.get(f"char|copy|{cid}{_wsuf}", False)))
        _sc_fremde1265(5)              # emm1265: vor dem Stufen-Abschluss
        if _k is not None and _sc_rest1313[5] is not None:      # emm1313
            _k.setData(3, ROLLE_REST, _sc_rest1313[5])
            self._sched_rest_breite(tbl)
        if _k is not None:
            _k_st = _abschluss(_k, _k_zust, _k_zeilen)
            _k.setExpanded(bool(klapp_vorher.get("stufe|copying",
                                                 _k_st != "erledigt")))

        # ---- Invention: je Kopie ein Job, verteilt auf die Inv-Charaktere -
        # OHNE KOPIERSTUFE AUCH KEIN "nach dem Kopieren" (emm831): bei einem
        # reinen T3-Plan wird nichts kopiert, verbraucht werden Relics.
        _i = _kopf("⚗ " + _txt("Invention") + _sc_suffix,
                   "invention",
                   (_txt("Invention attempts after copying. Datacores and "
                         "decryptors are on the shopping list.") if _copy_auftr
                    else _txt("Invention attempts. Relics, datacores and "
                              "decryptors are on the shopping list \u2013 one "
                              "relic per attempt.")) + _sc_tip)
        _inv_auftr = [(bp, int(_auf[bp].get("kopien") or 0))
                      for bp, _i2 in _sortiert if _auf[bp].get("kopien")]
        _inv_chars = _chars("bau_invention_chars") or [(0, max(1, slots))]
        _i_zust, _i_zeilen = [], []
        if _schnell_i1180:
            _inv_auftr, _inv_chars = _ssz1162(
                _inv_auftr, _inv_chars,
                lambda _b: (float((needs.get(_b) or {}).get("ipa") or 0)
                            * int(_auf[_b].get("runs_je_kopie") or 1)),
                _tempo1162("inv"))
        # (emm1346) NUR WER DEN INVENTION-JOB STARTEN DARF, BEKOMMT IHN -
        # dieselbe Pflicht-Tabelle und dieselbe Regel wie die
        # Erfolgschance (emm1337, `_inv_pflicht_skills`): ohne geladene
        # Skills bleibt ein Charakter drin ("wissen wir nicht").
        _erl1346 = {}
        _sk1346 = self.settings.get("bau_char_skills") or {}
        for _bp1346, _n1346 in _inv_auftr:
            try:
                _t1_1346 = int((needs.get(_bp1346) or {}).get("t1") or 0)
            except (TypeError, ValueError):
                _t1_1346 = 0
            _rq1346 = self._inv_pflicht_skills(_t1_1346) if _t1_1346 else {}
            if not _rq1346:
                continue
            _ok1346 = {_c for _c, _s in _inv_chars
                       if not industry.skills_fehlen(
                           _rq1346, _sk1346.get(str(_c)))}
            if len(_ok1346) < len(_inv_chars):
                _erl1346[_bp1346] = _ok1346
        _vert1054 = science_verteilen(_inv_auftr, _inv_chars,
                                      erlaubt=_erl1346)
        _in1054 = science_dauer(
            _vert1054,
            lambda _b, _c: (_sek1161(_b, _c, "inv")
                            * int(_auf[_b].get("runs_je_kopie") or 1)),
            mit_char=True,
            slots=dict(_inv_chars))
        self._bd_science_dauer["inv"] = _in1054
        # DIE EINGABEN BEIDER STUFEN MERKEN (emm1099): "Build in parallel"
        # rechnet daraus die Forschungszeit mit anderen Charakteren -
        # ueber dieselben Helfer (`forschung_zeit`).
        self._bd_forschung_eingabe = _fes1099(
            [(bp, _t1je510.get(bp),
              float((needs.get(bp) or {}).get("cpr") or 0)
              * _auf[bp]["kopien"] * _auf[bp]["runs_je_kopie"])
             for bp, _n1099 in _copy_auftr if bp > 0],     # ohne Zusatzkopien
            _orig510,
            [(bp, _n1099, float((needs.get(bp) or {}).get("ipa") or 0)
              * int(_auf[bp].get("runs_je_kopie") or 1))
             for bp, _n1099 in _inv_auftr],
            _copy_chars, _inv_chars)
        if _in1054 > 0:
            _i.setText(3, "≈" + self._fmt_dur(_in1054))
            _i.setToolTip(3, _zeit_tip1036)
        for cid, welle, liste in _vert1054:
            _cap = dict(_inv_chars).get(cid, 0) or max(1, slots)
            ci, _wsuf, _cn = _char_zeile(_i, cid, welle,
                                         sum(n for _b, n in liste), _cap, "inv")
            for bp, n_jobs in liste:
                info = needs[bp]
                a = _auf[bp]
                _rpk = int(a.get("runs_je_kopie") or 1)
                _dauer = _sek1161(bp, cid, "inv") * _rpk
                _nm2 = _name(bp)
                z = QTreeWidgetItem([
                    # (emm1179, Nutzer 02.12.2026: "3x10 steht bei Runs 10
                    # aber es sind doch eigentlich 30?") GESAMT-RUNS der
                    # Zeile wie in den Bau-Stufen; je Job steht am Knopf.
                    _nm2, str(int(n_jobs) * _rpk),
                    "", ("≈" + self._fmt_dur(_dauer)) if _dauer else "",
                    _txt("{n} job(s)").format(n=n_jobs), ""])
                z.setTextAlignment(1, Qt.AlignCenter)
                z.setData(0, Qt.UserRole + 8,
                          _nm2[:-len(" Blueprint")]
                          if _nm2.endswith(" Blueprint") else _nm2)
                z.setData(0, Qt.UserRole + 7, 1)
                _haken(z, f"inv|{cid}|{bp}{_wsuf}")
                ci.addChild(z)
                _pk519i = _punkt(bp, 8, _cnames.get(int(cid)), n_jobs)
                _setze_punkt(z, _pk519i)
                _rest_setzen1313(z, 8)
                # de_scan6: aus - interner Haken-Schluessel, nie sichtbar
                _gz1264i = (not _pk519i) and _geliefert_zeile(
                    bp, 8, cid, n_jobs)
                _zz = _zeilen_zustand(bp, 8, _cnames.get(int(cid)),
                                      f"inv|{cid}|{bp}{_wsuf}", _pk519i,
                                      gel=_gz1264i)
                # de_scan6: an
                if _gz1264i:
                    _setze_punkt(z, "geliefert")
                _i_zust.append(_zz)
                _i_zeilen += [z, ci]
                # T1-BLAUPAUSE ALS KOPIER-KNOPF (emm435, Nutzer: "es gibt
                # keinen amber Copy-Knopf, um den Blueprint zu holen, den ich
                # inventen moechte"): ins Invention-Fenster kommt die T1-Kopie.
                _t1_inv = _name(int(info.get("t1") or 0)) if info.get("t1") else ""
                _kn = []
                # (emm1308) DER NAME IST DER KNOPF: die Zeile zeigt die
                # T2-Blaupause, der Klick kopiert die T1-Blaupause - die sucht
                # man im Invention-Fenster. Der Tooltip nennt sie beim Namen.
                if _t1_inv and not _t1_inv.startswith("#"):
                    z.setData(0, Qt.UserRole + 8, _t1_inv)
                    z.setData(0, ROLLE_NAMENSKNOPF, "an")
                _kn += [_knopf(f"{n_jobs}× {_rpk}",
                              _txt("{n} invention job(s) with {r} runs each "
                                   "– click copies {r}.").format(
                                       n=n_jobs, r=_rpk),
                              lambda _c=False, _v=_rpk, _n=_nm2:
                              self._copy_runs_value(_v, _n))]
                # DECRYPTOR DER KARTE als Kopier-Knopf (Nutzer emm425).
                _dec = dec_map.get(int(bp)) or dec_map.get(str(bp))
                if _dec and _dec != KEIN_DECRYPTOR:
                    _dec_nm = str(_dec)
                    # de_scan6: aus - EVE-Itemname ("Accelerant Decryptor"),
                    # in jeder Sprachfassung gleich (wie in der Karte)
                    if not _dec_nm.endswith("Decryptor"):
                        _dec_nm += " Decryptor"
                    # de_scan6: an
                    _kn.append(_knopf(
                        _dec_nm,
                        _txt("Click copies the decryptor name – the one "
                             "chosen on the Invention tab."),
                        lambda _c=False, _v=_dec_nm: self._copy_bp_name_value(_v)))
                _sc_merken1254(bp, 8, ci, _kn,
                               bool(_pk519i) or _gz1264i,
                               f"inv|{cid}|{bp}{_wsuf}" in checked,
                               z=z, zust=_i_zust, cid=cid, brauch=n_jobs)
                _knopf_zeile(z, _kn)
            ci.setExpanded(bool(klapp_vorher.get(f"char|inv|{cid}{_wsuf}", False)))
        _sc_fremde1265(8)              # emm1265: vor Sperre und Abschluss
        if _sc_rest1313[8] is not None:                         # emm1313
            _i.setData(3, ROLLE_REST, _sc_rest1313[8])
            self._sched_rest_breite(tbl)
        # (emm1254) JETZT, wo alle Zeilen des Blocks bekannt sind.
        _sc_anz1254 = {}
        for _t5, _a5, _c5, _k5, _p5, _h5 in _sc_zeilen1254:
            _sc_anz1254[(_t5, _a5)] = _sc_anz1254.get((_t5, _a5), 0) + 1
        for _ix5, (_t5, _a5, _c5, _k5, _p5, _h5) in enumerate(_sc_zeilen1254):
            # (emm1264) `_p5` traegt jetzt die ganze ESI-Entscheidung der
            # Zeile: eigener Punkt (laeuft/bereit) ODER geliefert von
            # ihrem Charakter - dieselbe, die den gruenen Punkt gesetzt hat.
            _esi5 = bool(_p5)
            if _esi5:
                _knoepfe_sperren(_k5)      # nur bei ESI-Beleg, nie beim Hand-Haken
            # (emm1308) DER NAMENS-KNOPF FOLGT DERSELBEN SPERRE: mit
            # ESI-Beleg "aus" (kein Rahmen, kein Klick - wie die Bau-Zeilen
            # seit emm1244/emm1306); sonst sagt der Tooltip, WAS der Klick
            # kopiert - bei Invention steht in der Zeile ja die T2-Blaupause.
            _z5 = (_sc_mehr1265[_ix5][0] if _ix5 < len(_sc_mehr1265) else None)
            if _z5 is not None and _z5.data(0, ROLLE_NAMENSKNOPF) is not None:
                if _esi5:
                    _z5.setData(0, ROLLE_NAMENSKNOPF, "aus")
                else:
                    _tip5 = _txt("Click copies {name} – search for it in the "
                                 "industry window.").format(
                                     name=_z5.data(0, Qt.UserRole + 8))
                    _z5.setToolTip(0, (_z5.toolTip(0) + "\n\n"
                                       if _z5.toolTip(0) else "") + _tip5)
            _ci_zust1244.setdefault(id(_c5), (_c5, []))[1].append(
                bool(_esi5 or _h5))
        for _ci1244, _zl1244 in _ci_zust1244.values():
            if (_zl1244 and all(_zl1244)
                    and _ci1244.data(0, Qt.CheckStateRole) is not None):
                _ci1244.setCheckState(0, Qt.Checked)
                # ... und als AUTOMATISCH gemerkt (Klick uebernimmt, s.
                # `_on_sched_check`).
                _ka1254 = _ci1244.data(0, Qt.UserRole + 6)
                if _ka1254 is not None and _ka1254 not in checked:
                    self._bd_char_auto_haken.add(_ka1254)
        _i_st = _abschluss(_i, _i_zust, _i_zeilen)
        _i.setExpanded(bool(klapp_vorher.get("stufe|invention",
                                             _i_st != "erledigt")))
        self._science_kopf_setzen()

    def _bauzeit_vorlaeufig(self, plan):
        """Der ERSTE Kopfzeilen-Aufruf eines Run-planner-Laufs (emm1229) -
        `_fill_bauplan_schedule` hat `_bd_bauzeit_s` davor geleert. Kommt
        der Science-Block noch, bleibt der letzte gueltige Stand DIESES
        Fensters stehen (`_bd_bauzeit_merk`), bis er den neuen setzt."""
        _vorl1229 = self._science_steht_aus(plan)
        _merk1229 = getattr(self, "_bd_bauzeit_merk", None)
        if (_vorl1229 and _merk1229 and _merk1229[1] is not None
                and _merk1229[0] is getattr(self, "_bd_dialog", None)):
            self._bd_bauzeit_s = _merk1229[1]
            self._bd_gesamtzeit_s = _merk1229[1]
        self._science_kopf_setzen(vorlaeufig=_vorl1229)

    def _science_steht_aus(self, plan=None):
        """Zeichnet der Science-Block dieses Laufs noch etwas (emm1223)?
        Dieselbe Frage wie am Anfang von `_science_block`: gibt es
        Blaupausen mit Invention-Versuchen. Der Invention-Reiter leert
        diese Liste bei jedem Aufbau und fuellt sie erst danach wieder -
        deshalb zaehlt auch ein Plan MIT Invention-Kosten (emm1229)."""
        try:
            if float((plan or {}).get("inv_cost") or 0) > 0:
                return True
        except (TypeError, ValueError):
            pass
        for _b, _i in (getattr(self, "_bd_invention_needs", None) or {}).items():
            try:
                if int((_i or {}).get("attempts") or 0) > 0:
                    return True
            except (TypeError, ValueError):
                continue
        return False

    def _science_kopf_setzen(self, vorlaeufig=False):
        """Kopfzeile des Runplaners: Bau-Durchlauf + ECHTE Dauer von Copying
        und Invention (emm1054, `_bd_science_dauer` aus `_science_block`).
        Laeuft nach jedem Zeichnen der Science-Bloecke - auch nach dem
        Regler im Invention-Reiter.

        `vorlaeufig` (emm1223, GEMESSEN an der Messzeile "plan time:" vom
        03.12.2026): der Run planner setzt die Kopfzeile ZWEIMAL je Lauf -
        erst ohne Copying/Invention (der Science-Block kommt 2'900 Zeilen
        spaeter), dann mit. Im Protokoll standen je Lauf zwei Zeilen, bei
        seinem Plan 28,3 d und 31,3 d: dazwischen trugen die Karte "Build
        time" und `bauzeit_s` im gespeicherten Plan die Zahl OHNE die
        Wartezeit. Der erste Aufruf ist deshalb vorlaeufig: steht schon
        eine Bauzeit da, bleibt sie, bis der Science-Block die richtige
        setzt. Ohne Invention ist nichts vorlaeufig."""
        from ..sprache import t as _txt
        hdr = getattr(self, "_bd_sched_hdr", None)
        basis = getattr(self, "_bd_sched_hdr_basis", None)
        if hdr is None or basis is None:
            return
        d = getattr(self, "_bd_science_dauer", None) or {}
        bits = []
        if d.get("copy"):
            bits.append(_txt("Copying \u2248{d}").format(d=self._fmt_dur(d["copy"])))
        if d.get("inv"):
            bits.append(_txt("Invention \u2248{d}").format(d=self._fmt_dur(d["inv"])))
        # GESAMTZEIT MIT COPYING/INVENTION (emm1082): sie laufen neben Fuel,
        # Reaktionen und Komponenten her; die Endprodukte starten erst, wenn
        # auch die T2-Kopien da sind (`plan_gesamtzeit`). Dieselbe Zahl geht
        # in die Zeile "Build time" der Rezeptstruktur.
        from .mw_helpers import plan_gesamtzeit
        teile = getattr(self, "_bd_sched_teile", None)
        extra = ""
        if teile:
            gesamt, warte = plan_gesamtzeit(teile["pre"], teile["end"],
                                            d.get("copy"), d.get("inv"))
            basis = _txt(
                "Total (rough): {tot}   \u00b7   Reactions {react} \u2192 "
                "Components {comp} \u2192 End product {end}").format(
                tot=self._fmt_dur(gesamt), react=self._fmt_dur(teile["react"]),
                comp=self._fmt_dur(teile["comp"]),
                end=self._fmt_dur(teile["end"])) + (
                getattr(self, "_bd_sched_hdr_zusatz", "") or "")
            self._bd_sched_hdr_basis = basis
            if vorlaeufig and getattr(self, "_bd_bauzeit_s", None) is not None:
                hdr.setText(basis)
                return
            self._bd_gesamtzeit_s = gesamt
            self._bd_science_warte_s = warte
            self._bd_bauzeit_s = gesamt
            if not vorlaeufig:            # emm1229: gueltiger Stand je Fenster
                self._bd_bauzeit_merk = (getattr(self, "_bd_dialog", None),
                                         gesamt)
            # MESSZEILE (emm1218) - nur Protokoll. Nutzer 03.12.2026: "nur
            # den Plan aufgemacht jetzt sinds ploetzlich 42 Tage, aber
            # warum" - woraus sich die Zahl zusammensetzte, stand nirgends.
            # Geschrieben wird nur, wenn sich etwas geaendert hat.
            try:
                _mz1218 = (int(gesamt or 0), int(teile["pre"] or 0),
                           int(teile["end"] or 0), int(d.get("copy") or 0),
                           int(d.get("inv") or 0), int(warte or 0))
                if _mz1218 != getattr(self, "_bd_zeit_messzeile", None):
                    self._bd_zeit_messzeile = _mz1218
                    self._log_step(
                        "plan time: total %ds | before end %ds | end %ds | "
                        "copying %ds | invention %ds | waiting for science %ds"
                        % _mz1218)
            except Exception as _e1218:
                self._log_exception("Plan time log line", str(_e1218))
            self._bd_bauzeit_zeigen()
            # EINE ZAHL FUER KARTE UND FENSTER (emm1105): bei einem
            # gleichzeitig gebauten Plan gilt ab dem Oeffnen die Zeit des
            # Fensters - s. `_parallel_zeit_aus_fenster`.
            try:
                self._merge_zeit_merken(gesamt)        # emm1116
            except Exception as _mz1116:
                self._log_exception("Merge: window time", str(_mz1116))
            try:
                self._parallel_zeit_aus_fenster(gesamt, warte)
            except Exception as _pz1105:
                self._log_exception("Build in parallel: window time",
                                    str(_pz1105))
            if bits and warte > 0:
                extra = ("   \u00b7   \u26a0 " + " + ".join(bits) + _txt(
                    " take {w} longer than everything before the end "
                    "products \u2013 the end products wait for the T2 copies "
                    "(included in the total)").format(w=self._fmt_dur(warte)))
            elif bits:
                extra = ("   \u00b7   " + " + ".join(bits) + _txt(
                    " run alongside \u2013 done before the end products "
                    "start, so they add no time"))
        elif bits:
            extra = "   \u00b7   " + " + ".join(bits)
        try:
            hdr.setText(basis + extra)
        except RuntimeError:
            pass                      # Kopfzeile schon abgeraeumt (Fenster zu)

    def _science_block_auffrischen(self):
        """Science-Bloecke im offenen Runplaner neu zeichnen (emm425), damit
        sie der Invention-Karte folgen (Decryptor, Regler, Slots) - ohne den
        ganzen Runplaner neu zu bauen. Entprellt ueber `_science_timer`."""
        tbl = getattr(self, "_sched_tree_ref", None)
        if tbl is None:
            return
        try:
            _klapp = dict(getattr(self, "_bd_sched_klapp", None) or {})
            tbl.blockSignals(True)
            try:
                for _i in reversed(range(tbl.topLevelItemCount())):
                    _it = tbl.topLevelItem(_i)
                    # de_scan5: aus - interne Klapp-Schluessel, nie sichtbar
                    if str(_it.data(0, Qt.UserRole + 6) or "") in (
                            "stufe|copying", "stufe|invention"):
                        # de_scan5: an
                        _k_alt = str(_it.data(0, Qt.UserRole + 6))
                        _klapp.setdefault(_k_alt, _it.isExpanded())
                        tbl.takeTopLevelItem(_i)
                self._science_block(tbl, getattr(self, "_bd_science_names", None)
                                    or {}, _klapp)
            finally:
                tbl.blockSignals(False)
        except RuntimeError:
            pass                      # Baum schon abgeraeumt (Fenster zu)
        except Exception as _e:
            self._log_exception("Runplaner: Science auffrischen", str(_e))

    def _science_jetzt(self):
        """Steht ein entprelltes Neuzeichnen des Science-Blocks aus? Dann
        JETZT (emm1230) - gerufen am Ende jeder Neuberechnung.

        GEMESSEN (Schrittprotokoll 03.12.2026, "Auto build plan: most
        profit"): das Ergebnisfenster zeigte 29 d 12 h 28 m, der Kopf
        dahinter 27 d 6 h 17 m. `rebuild()` fuellt erst den Run planner
        (sein Science-Block rechnet mit den Invention-Angaben des VORIGEN
        Laufs) und danach den Invention-Reiter, der die neuen Angaben
        schreibt und das Neuzeichnen 150 ms SPAETER bestellt. Auto build
        plan rechnet aber Lauf um Lauf, ohne die Ereignisschleife zu drehen
        - der Zeitgeber kam nie dran, und jede abgelesene Bauzeit stammte
        von den Decryptoren einen Schritt davor. Genau damit verglich
        "fastest that still pays" die Decryptoren."""
        _tm = getattr(self, "_science_timer", None)
        try:
            if _tm is not None and _tm.isActive():
                _tm.stop()
                self._science_block_auffrischen()
                return True
        except RuntimeError:
            pass
        return False

    def _science_spaeter(self):
        """Entprellt: die Karte rechnet beim Aufbau/Auto-Decryptor oft
        mehrmals hintereinander - der Block wird nur EINMAL neu gezeichnet."""
        _tm = getattr(self, "_science_timer", None)
        if _tm is None:
            _tm = self._science_timer = QTimer()
            _tm.setSingleShot(True)
            _tm.setInterval(150)
            _tm.timeout.connect(lambda: self._science_block_auffrischen())
        _tm.start()

    def _bestand_je_charakter(self):
        """{type_id: {Charaktername: Menge}} aus den geladenen Assets.

        emm648. Keine neue ESI-Abfrage - dieselbe Quelle wie
        `_owned_where`. Containerinhalte zaehlen zum Charakter: fuer die
        Frage "kann DIESER Slot den Job starten" ist egal, ob das Zeug
        lose liegt oder in einer Kiste daneben.
        """
        try:
            _c2n = {c["character_id"]: c.get("character_name") or str(c)
                    for c in (store.list_characters() or [])}
        except Exception:
            _c2n = {}
        aus = {}
        for _cid, _st in (getattr(self, "_assets_struct", None) or {}).items():
            _nm = _c2n.get(_cid, f"Char {_cid}")
            for _t, _q in ((_st.get("hangar") or {})).items():
                if _q:
                    aus.setdefault(int(_t), {})
                    aus[int(_t)][_nm] = aus[int(_t)].get(_nm, 0) + int(_q)
            for _c in (_st.get("containers") or []):
                for _t, _q in ((_c.get("contents") or {})).items():
                    if _q:
                        aus.setdefault(int(_t), {})
                        aus[int(_t)][_nm] = aus[int(_t)].get(_nm, 0) + int(_q)
        return aus

    def _zusammenlegen_fuer_plan(self, plan, rest_runs=None):
        """{tid: {...}} - wo reicht die Summe, aber kein einzelner Slot?

        emm648, NUTZER-FALL 24.10.2026: Ceramic Powder 26'150 insgesamt,
        davon Berry Motor 22'400 und Peanut Motor 3'750; fuer 255 Runs
        Sylramic Fibers braucht er 24'990. MoMa meldete "covered", EVE
        zeigte "3'750 / 24'939" - weil ein EVE-Job nur auf den Hangar
        SEINES Charakters zugreift. Seine Vorgabe ("charaktere sind quasi
        ein erweiterter hangar") bleibt richtig; es fehlte nur der
        Hinweis, dass man vorher zusammenlegen muss.
        """
        try:
            if rest_runs is None:
                rest_runs = self._rest_runs_jetzt()
            if rest_runs is None:
                return {}
            _br = {int(_k): int(_v or 0)
                   for _k, _v in ((plan or {}).get("build_runs") or {}).items()}
            _erl = {_t: max(0, _g - int((rest_runs or {}).get(_t, _g)))
                    for _t, _g in _br.items()}
            _bed = _mwh_offener_bedarf(_br, (plan or {}).get("build_mats") or {},
                                       _erl, (plan or {}).get("mengen_regel"))
            return _mwh_zusammenlegen(_bed, self._bestand_je_charakter())
        except Exception as _zl_e:
            self._log_exception("Zusammenlegen", str(_zl_e))
            return {}

    def _nachlauf_fuer_plan(self, plan, stock=None, rest_runs=None):
        """({tid: Runs nachziehen}, {tid: zu kaufen}) fuer DIESEN Plan.

        EINE Stelle fuer beide Reiter (emm646): der Materialien-Reiter
        zeigt den Status, der Runplaner die Zeile - zwei Rechnungen waeren
        wieder zwei Wahrheiten (Arbeitsregel 9).

        AUSBRINGUNG JE RUN AUS DEM PLAN (`build_made`/`build_runs`), NICHT
        aus der SDE: dort hat Tungsten Carbide zwei Rezepte (20 und 10'000
        je Run), und mit dem falschen rechnet man um Faktor 500 daneben.
        Ein Fehler darf nie den Reiter zerreissen (Regel 3) - dann eben
        keine Nachlauf-Zeilen.
        """
        try:
            if rest_runs is None:
                rest_runs = self._rest_runs_jetzt()
            if rest_runs is None:
                return {}, {}
            if stock is None:
                # DER ECHTE BESTAND, NICHT DER EINFRIER-MERGE (emm671,
                # Nutzer 24.10.2026: "wir haben wieder das Rolled Tungsten
                # Alloy problem ... doch kein Bauplan sagt ich soll die
                # bauen und Stock Locations findet auch nichts").
                # GEMESSEN IN SEINEM SPIEL: Tungsten Carbide verlangt
                # 3'717 Rolled Tungsten Alloy, Terahertz Metamaterials
                # 46'944 - im Hangar liegen 684. Der Nachlauf schwieg,
                # weil `_bd_opts["stock"]` bei einem eingefrorenen Plan
                # max(Einfrier-Stand, live) ist. Diese Zahl HAELT
                # verbrauchtes Material bewusst fest - fuer die
                # Einkaufsliste richtig ("gekauft ist gekauft"), fuer die
                # Frage "reicht es fuer die naechste Stufe" genau falsch.
                # DERSELBE FEHLER WIE emm636 (23.10.), an neuer Stelle:
                # ich habe emm646 heute geschrieben und ihm wieder die
                # versteckende Zahl gegeben. `_bd_echter_bestand()` ist
                # die Quelle, die es dafuer schon gibt.
                try:
                    stock = self._bd_echter_bestand() or {}
                except Exception:
                    stock = ((getattr(self, "_bd_opts", None) or {})
                             .get("stock") or {})
            _br_n = {int(_k): int(_v or 0)
                     for _k, _v in ((plan or {}).get("build_runs") or {}).items()}
            _made_n = {int(_k): int(_v or 0)
                       for _k, _v in ((plan or {}).get("build_made") or {}).items()}
            _je_n = {_t: max(1, _made_n.get(_t, 0) // _br_n[_t])
                     for _t in _br_n if _br_n[_t] > 0 and _made_n.get(_t)}
            _erl_n = {_t: max(0, _g - int((rest_runs or {}).get(_t, _g)))
                      for _t, _g in _br_n.items()}
            _ofen_n = {}
            for _t_j, _js_j in (getattr(self, "_bd_active_jobs_map", None)
                                or {}).items():
                _r_j = sum(int(_j.get("runs") or 0) for _j in (_js_j or []))
                if _r_j and _je_n.get(int(_t_j)):
                    _ofen_n[int(_t_j)] = _r_j * _je_n[int(_t_j)]
            # DER HAND-HAKEN ZAEHLT AUCH ALS OFEN (emm740, Nutzer 27.10.2026,
            # 21:35, mit Screenshot): Minuten nach dem Abhaken dreier Zeilen
            # sprang ihr Nachlauf vom Mehrbedarf auf geplante Runs plus
            # Mehrbedarf (Crystalline Carbonide Armor Plate: +242 ->
            # +183'750 = 183'508 + 242). Ursache war eine Asymmetrie: der
            # Haken zaehlte die Runs als ERLEDIGT (ueber `rest_runs`), ihr
            # Erzeugnis aber erst dann als KOMMEND, wenn ESI den laufenden
            # Job meldet (~5-min-Takt; Bestand ~1 h) - dazwischen galt der
            # Output als nie dagewesen und `nachlauf_runs` verlangte den
            # vollen Bedarf nach. emm652 haelt fest, dass der Hand-Haken an
            # den anderen tragenden Stellen GEGLAUBT wird - hier jetzt auch:
            # abgehakte Runs OHNE ESI-Beleg (weder sicher geliefert noch
            # laufend) bringen ihren Output auf die Ofen-Seite. Grenze,
            # bewusst in Kauf genommen: wer abhakt, ohne zu starten, bekommt
            # hier nur noch den Mehrbedarf gemeldet - dafuer leuchtet an der
            # Zeile die Haken-ohne-Beleg-Warnung (emm650).
            _check740 = getattr(self, "_bd_runplan_checked", None) or set()
            _by_key740 = getattr(self, "_bd_runplan_runs_by_key", None) or {}
            _hand740 = {}
            for _k7 in _check740:
                _p7 = _by_key740.get(_k7)
                if not _p7:
                    continue
                try:
                    _hand740[int(_p7[0])] = (_hand740.get(int(_p7[0]), 0)
                                             + int(_p7[1]))
                except (TypeError, ValueError, IndexError):
                    continue
            _sicher740 = (getattr(self, "_bd_runplan_delivered_sicher", None)
                          or {})
            # AUCH HIER GILT DER HAKEN NUR, BIS ESI WIDERSPRICHT (emm748).
            # emm747 hat das heute fuer `_rest_geliefert_jetzt` eingebaut -
            # und NUR dort. Regel 9 sagt: eine Ursache, eine Quelle, ALLE
            # Vorkommen. Dies ist das zweite Vorkommen, und es ist das
            # gefaehrlichere: der Block oben schreibt den Output eines
            # unbelegten Hakens auf die HABEN-Seite der Materialbilanz.
            # GEMESSEN an seiner settings.json und dem Diagnose-Export vom
            # 28.10.2026, Plan "Minmatar 1", Fernite Carbide (16673):
            #   319 Runs geplant, 319 abgehakt, je Run 10'000 Stueck.
            #   Deckt ESI die Haken nicht, ergibt der Block hier
            #   319 x 10'000 = 3'190'000 Stueck "kommt noch" - gegen einen
            #   Restbedarf von 33'600 bei 12'412 im Hangar. Die Luecke von
            #   21'188, die er im Spiel vor sich hatte, verschwand damit
            #   rechnerisch, und `nachlauf_runs` schwieg komplett.
            #   Seine Worte dazu (28.10.2026): "Und warum habe ich zu wenig
            #   Fernide Carbide, wenn der Bauplan und Stocklocations nicht
            #   erkennen das ich zu wenig habe?"
            # Mit der Kappung zaehlt nach Ablauf der Frist nur noch, was
            # ESI belegt - und das steckt ueber `_beleg7` ohnehin schon
            # drin, also faellt der Phantom-Ofen weg. INNERHALB der Frist
            # bleibt emm740 unveraendert: dort ist der Haken genau richtig,
            # weil ESI den eben gestarteten Job noch nicht sieht.
            # ZWEITER BEFUND AUS DERSELBEN MESSUNG: `_beleg7` las bisher
            # `_bd_runplan_delivered_sicher`, waehrend `haken_pruefen`
            # mit `_bd_runplan_delivered` urteilt. Zwei Karten fuer
            # dieselbe Frage - und sie gehen auseinander, sobald die
            # plan-gefilterte Karte weniger traegt als die rohe. Dann
            # gilt der Haken als BESTAETIGT (wirksam = alle Runs),
            # waehrend `_beleg7` fast nichts abzieht: der gelieferte
            # Output zaehlt ein zweites Mal als Ofen, obwohl er laengst
            # im Hangar liegt und im `stock` steckt. Aufgefallen in
            # werkzeuge/sim_emm748.py, Teil C4 (sein Stand von heute:
            # 317 geliefert, 2 Runs laufen). Jetzt kommt BEIDES aus
            # EINER Quelle - dem Haken-Stand selbst, dessen drittes Feld
            # genau diese belegte Run-Zahl ist (Arbeitsregel 9).
            _wirk748, _stand748 = {}, {}
            try:
                _hsj748 = getattr(self, "_haken_stand_jetzt", None)
                if _hsj748 is not None:
                    # OHNE `gedeckt` - wie in `_rest_geliefert_jetzt`:
                    # `_gedeckte_items` fuehrt ueber `_rest_runs_jetzt`
                    # wieder hierher. Der Irrtum geht in die sichere
                    # Richtung (eher zu viel Nachlauf als zu wenig).
                    _stand748 = _hsj748(plan) or {}
                    _wirk748, _ = _mwh_haken_wirksam(_stand748)
            except Exception as _hw748:
                # Scheitert die Kappung, gilt der Haken wie vor emm748 -
                # also exakt das bisherige Verhalten, kein Absturz.
                self._log_exception("Haken-Wirkung im Nachlauf (emm748)",
                                    str(_hw748))
                _wirk748, _stand748 = {}, {}
            for _t7, _n7 in _hand740.items():
                if not _je_n.get(_t7):
                    continue
                _lauf7 = sum(int(_j.get("runs") or 0) for _j in
                             ((getattr(self, "_bd_active_jobs_map", None)
                               or {}).get(_t7) or []))
                _beleg7 = int(_sicher740.get(_t7, 0) or 0) + _lauf7
                _n7w = int(_n7)
                # (emm1165, Regel 9 - zweites Vorkommen): ein Haken ohne
                # Item-Zaehler steht nicht im Haken-Stand; er zaehlt nur das
                # Belegte, sonst laege sein Output unbelegt "im Ofen".
                if (getattr(self, "_haken_stand_jetzt", None) is not None
                        and _t7 not in _stand748):
                    from .mw_helpers import haken_ohne_zaehler as _hoz1165
                    _n7w = _hoz1165({_t7: _n7w}, _stand748,
                                    {_t7: _beleg7}).get(_t7, 0)
                if _t7 in _wirk748:
                    _n7w = min(_n7w, int(_wirk748[_t7] or 0))
                    try:
                        # Feld 3 des Haken-Stands: geliefert + laufend,
                        # dieselbe Zahl, gegen die der Haken geprueft
                        # wurde. Nie KLEINER als die bisherige Rechnung
                        # (Regel 3 - ein zu kleiner Beleg macht den Ofen
                        # zu gross und versteckt wieder eine Luecke).
                        _beleg7 = max(_beleg7, int(_stand748[_t7][2]))
                    except (KeyError, IndexError, TypeError, ValueError):
                        pass
                # HAKEN SIND NUR NOCH ANZEIGE (emm1167). Nutzer 01.12.2026: "lol
                # dabei sollen gruene hacken nur rein optisch sein das sage ich schon
                # lange" - zuerst am 24.10. (emm652, damals zurueckgenommen, weil ein
                # frisch gestarteter Job kurz als "fehlt" erschiene). AUSLOESER: sein
                # "Merged"-Plan zaehlte 6'584 Runs Linear Shield Emitter als gebaut, nur
                # wegen eines beim Zusammenfuehren mitgenommenen Hakens vom 28.11. - das
                # Material fehlte auf der Einkaufsliste vom 29.11. Fuer die RECHNUNG
                # zaehlt ab jetzt allein ESI (geliefert + laufend). Preis, ihm gesagt:
                # nach dem Start eines Jobs steht sein Material bis ESI ihn meldet
                # (Job-Cache 5 min) wieder auf der Liste. Die Einkaufsliste kann dadurch
                # nur GROESSER werden (Regel 3).
                # ZWEITES VORKOMMEN (Regel 9): abgehakte Runs OHNE ESI-Beleg
                # legten ihren Output "in den Ofen" (emm740) - entfaellt.
                # `_n7w`/`_beleg7` bleiben fuer die Messung stehen.
                _ = (_n7w, _beleg7)
            if not _erl_n:
                return {}, {}
            # SCHLUESSEL AUF int (emm672): ein GESPEICHERTER Plan kommt
            # aus JSON, dort sind alle Map-Schluessel STRINGS. `_br_n`
            # habe ich oben umgewandelt, `build_mats` nicht - und damit
            # suchte `nachlauf_runs` mit int in einer str-Map und fand
            # NIE etwas. Deshalb hat emm646 seit heute frueh kein
            # einziges Mal gefeuert. Gemessen an seiner settings.json:
            # alle drei aktiven Plaene haben str-Schluessel.
            _bm_n = {}
            for _k_m, _v_m in ((plan or {}).get("build_mats") or {}).items():
                try:
                    _bm_n[int(_k_m)] = [(int(_m), int(_q or 0))
                                        for _m, _q in (_v_m or [])]
                except (TypeError, ValueError):
                    continue
            return _mwh_nachlauf_runs(_br_n, _bm_n,
                                      _je_n, _erl_n, stock, _ofen_n,
                                      regel=(plan or {}).get("mengen_regel"))
        except Exception as _nl_e:
            self._log_exception("Nachlauf-Runs", str(_nl_e))
            return {}, {}

    def _startblocker_fuer_zeile(self, plan, tid, R):
        """Warum kann GENAU DIESE Zeile jetzt nicht starten? [] = startbereit.

        HERAUSGELOEST (emm672): der Block stand inline in
        `_fill_bauplan_schedule` und hat beim Umbau prompt aa649 rot
        gemacht - die Pruefung liest die 1500 Zeichen VOR dem Aufruf von
        `start_blocker`, und mein `if R > 0:` rutschte hinaus. Dieselbe
        Lehre wie bei aa322 und aa651 heute: nicht das Fenster
        aufmachen, den Code dorthin legen, wo er hingehoert.

        ZWEI DINGE, DIE HIER FRUEHER FALSCH WAREN und den Hinweis
        "wartet auf ..." stumm gemacht haben, obwohl er faellig war
        (Nutzer 24.10.2026, Rolled Tungsten Alloy):
          1. SCHLUESSELTYP. Ein GESPEICHERTER Plan kommt aus JSON, dort
             sind alle Map-Schluessel STRINGS. Gesucht wurde mit int -
             `.get(16657)` auf `{"16657": ...}` gibt None, und der
             Blocker lief kein einziges Mal. An seiner settings.json
             gemessen: alle drei aktiven Plaene haben str-Schluessel.
          2. BESTANDSBEGRIFF. `_bd_opts["stock"]` ist bei einem
             eingefrorenen Plan max(Einfrier-Stand, live) und haelt
             verbrauchtes Material fest - fuer diese Frage die falsche
             Zahl (s. emm671).
        """
        try:
            _bm_src = (plan or {}).get("build_mats") or {}
            _br_src = (plan or {}).get("build_runs") or {}
            _mats = (_bm_src.get(tid) if tid in _bm_src
                     else _bm_src.get(str(tid)))
            _ges = int((_br_src.get(tid) if tid in _br_src
                        else _br_src.get(str(tid), 0)) or 0)
            if not _mats or _ges <= 0:
                return []
            _anteil = [(int(_m), -(-int(_q or 0) // _ges) * int(R))
                       for _m, _q in _mats]
            # (emm1187) rechnet der Plan je Job, braucht die Zeile, was
            # `menge_fuer_runs` sagt - sonst wartete sie auf Material, das
            # der Plan nie gekauft hat.
            _zr1187 = industry.plan_mats_fuer_runs(plan, tid, R)
            if _zr1187 is not None and (plan or {}).get("mengen_regel"):
                _anteil = [(int(_m), int(_q)) for _m, _q in _zr1187]
            _br = {}
            for _k, _v in _br_src.items():
                try:
                    _br[int(_k)] = int(_v or 0)
                except (TypeError, ValueError):
                    continue
            try:
                _lag = self._bd_echter_bestand() or {}
            except Exception:
                _lag = (getattr(self, "_bd_opts", None) or {}).get("stock") or {}
            # DIE PIPELINE MUSS ABGEZOGEN WERDEN - UND BEIM EINGEFRORENEN
            # PLAN STEHT SIE WOANDERS (emm679, Nutzer 24.10.2026: "immer
            # noch keine Meldung: warten auf Rolled Tungsten Alloy", nach
            # einem echten Neustart).
            # `start_blocker` rechnet `Lager - Pipeline`, weil der
            # Reaktor-Inhalt nicht im Hangar liegt. Ich habe dafuer
            # `_bd_virt_stock` genommen - das ist bei einem EINGEFROZENEN
            # Plan aber ABSICHTLICH LEER (mw_bauplan_fenster: "Beim
            # eingefrorenen Plan ist der Einfrier-Stand nicht in
            # Lager/Pipeline zerlegbar"). Abgezogen wurde also null:
            # 65'884 statt 684 Rolled Tungsten Alloy, und der Hinweis
            # blieb stumm. ALLE SEINE PLAENE SIND EINGEFROREN - der
            # Blocker hat bei ihm nie funktioniert.
            # `_bd_pipeline_live` ist die Pipeline, die es in beiden
            # Faellen gibt (dieselbe Quelle, die `_bestand_fuer_deckung`
            # schon abzieht). Sie kommt zuerst, `_bd_virt_stock` bleibt
            # Rueckfall.
            _pipe = (getattr(self, "_bd_pipeline_live", None)
                     or getattr(self, "_bd_virt_stock", None) or {})
            return _mwh_start_blocker(_anteil, _br, _lag, _pipe)
        except Exception as _sb_e:
            self._log_exception("Startblocker", str(_sb_e))
            return []

    def _haken_stand_jetzt(self, plan, gedeckt=None):
        """{tid: (zustand, abgehakt, belegt)} - deckt ESI die Hand-Haken?
        EINE Stelle fuer den Runplaner UND die Materialrechnung (Regel 9).

        HERAUSGELOEST (emm747): der Block stand inline in
        `_fill_bauplan_schedule` und diente dort nur der ANZEIGE. Seit
        der Haken sich korrigieren soll (s. `haken_wirksam`), braucht
        ihn auch `_rest_geliefert_jetzt` - und zwei Rechnungen waeren
        wieder zwei Wahrheiten.

        `gedeckt`: {tid}, deren Bestand den offenen Bedarf deckt
        (emm664). Der Runplaner reicht `_gedeckte_items(plan)` herein;
        `_rest_geliefert_jetzt` darf das NICHT - `_gedeckte_items` ruft
        `_rest_runs_jetzt`, das wieder hierher fuehrt (Endlosschleife).
        Ohne diese Angabe faellt ein Haken, dessen Erzeugnis im Hangar
        liegt, in "unbestaetigt" und zaehlt nur noch das Belegte - der
        Restbedarf wird also eher zu GROSS als zu klein. Das ist die
        sichere Richtung (Regel 3); die ANZEIGE urteilt weiterhin mit
        Deckung und warnt deshalb nicht.
        """
        import time as _tm_h
        _hr_h, _ht_h = {}, {}
        # max() ueber die STUFEN, nicht Summe (emm654): `_bd_runplan_erledigt`
        # addiert die Charakter-Zeilen schon beim Anhaken.
        for _k_h, _n_h in (getattr(self, "_bd_runplan_erledigt", None)
                           or {}).items():
            _s_h, _, _t_h = str(_k_h).rpartition("|")
            try:
                _hr_h[int(_t_h)] = max(_hr_h.get(int(_t_h), 0), int(_n_h or 0))
            except (TypeError, ValueError):
                continue
        for _k_h, _ts_h in (getattr(self, "_bd_runplan_erledigt_ts", None)
                            or {}).items():
            _s_h, _, _t_h = str(_k_h).rpartition("|")
            try:
                _ht_h[int(_t_h)] = max(_ht_h.get(int(_t_h), 0.0), float(_ts_h))
            except (TypeError, ValueError):
                continue
        _lauf_h = {}
        for _t_j, _js_j in (getattr(self, "_bd_active_jobs_map", None)
                            or {}).items():
            _lauf_h[int(_t_j)] = sum(int(_j.get("runs") or 0)
                                     for _j in (_js_j or []))
        return _mwh_haken_pruefen(
            _hr_h, _ht_h,
            getattr(self, "_bd_runplan_delivered", None) or {},
            _lauf_h, _tm_h.time(), gedeckt=gedeckt,
            plan_runs={int(_k): int(_v or 0) for _k, _v in
                       ((plan or {}).get("build_runs") or {}).items()})

    def _gedeckte_items(self, plan):
        """{type_id}, deren BESTAND den offenen Bedarf schon deckt.

        HERAUSGELOEST STATT INLINE (emm664): der Block stand zuerst
        mitten in `_fill_bauplan_schedule` und hat prompt aa651 rot
        gemacht - die Pruefung liest die ersten 4000 Zeichen dieser
        Methode, und der Aufruf von `haken_pruefen` rutschte hinaus.
        DIESELBE LEHRE WIE BEI aa322 HEUTE FRUEH: nicht das Fenster
        aufmachen, sondern den Code dorthin legen, wo er hingehoert.
        Hier ist das ohnehin die bessere Form - dieselbe Bauart wie
        `_nachlauf_fuer_plan`, und damit einzeln pruefbar.
        """
        try:
            _rest = self._rest_runs_jetzt() or {}
            _br = {int(_k): int(_v or 0) for _k, _v in
                   ((plan or {}).get("build_runs") or {}).items()}
            _erl = {_t: max(0, _g - int(_rest.get(_t, _g)))
                    for _t, _g in _br.items()}
            _bm_g = {}
            for _k_g, _v_g in ((plan or {}).get("build_mats") or {}).items():
                try:
                    _bm_g[int(_k_g)] = [(int(_m), int(_q or 0))
                                        for _m, _q in (_v_g or [])]
                except (TypeError, ValueError):
                    continue
            _bed = _mwh_offener_bedarf(_br, _bm_g, _erl,
                                       (plan or {}).get("mengen_regel"))
            # ECHTER BESTAND, nicht der Einfrier-Merge (emm671) - sonst
            # unterdrueckt die Deckung eine Warnung mit Material, das es
            # laengst nicht mehr gibt. Dieser Block ist von heute (emm664)
            # und hatte denselben Fehler.
            try:
                _lag = dict(self._bd_echter_bestand() or {})
            except Exception:
                _lag = dict((getattr(self, "_bd_opts", None) or {}).get(
                    "stock") or {})
            # DIE PIPELINE NICHT NOCHMAL DAZU (emm679): `_bd_live_stock`
            # ist laut eigener Beschreibung "agg - Lager UND Pipeline
            # schon zusammen", und `_bd_echter_bestand` baut darauf auf.
            # Mein urspruenglicher Block addierte `_bd_virt_stock`
            # obendrauf: bei einem nicht eingefrorenen Plan zaehlte die
            # Pipeline damit DOPPELT, und zwar in die unsichere Richtung -
            # zu viel Bestand heisst zu wenig Warnungen. (Beim
            # eingefrorenen Plan fiel es nicht auf, weil `_bd_virt_stock`
            # dort absichtlich leer ist - genau die Asymmetrie, die auch
            # den Startblocker stumm gemacht hat.)
            return {int(_t) for _t, _q in (_bed or {}).items()
                    if int(_lag.get(int(_t), 0)) >= int(_q or 0)}
        except Exception as _gd_e:
            # Regel 3: im Zweifel LIEBER WARNEN als still sein.
            self._log_exception("Gedeckte Items", str(_gd_e))
            return set()

    def _bp_stand_fuer_plan(self, plan, type_id):
        """(per_item_cap, per_item_runs_cap) fuer `schedule_build`.

        emm681, Nutzer 24.10.2026: "Aber der Plan sollte nicht staendig
        neu verteilen denn durch dass das meine ingame bauschleifen
        einfach mal mehrere Stunde oder Tage laufen, sollte ja klar sein
        was in Zukunft im Hangar landet und was nicht."

        Beim EINGEFRORENEN Plan wird der Blaupausen-Stand beim ersten
        Aufbau festgehalten und danach wiederverwendet; der offene Plan
        rechnet weiter live, denn dort WILL der Nutzer sehen, was seine
        Aenderungen bewirken. Warum die EINGABE festgehalten wird und
        nicht das Ergebnis, steht bei `bp_stand_packen` in mw_helpers.py.

        FUENF BREMSEN, damit daraus kein stiller Dauerzustand wird:
          * ohne gespeicherten Plan (`_bd_open_plan_id`) gibt es nichts
            zu merken - dann immer live;
          * ohne geladenen ESI-Blaupausen-Cache wird NICHTS festgehalten
            (emm684). Das ist die wichtigste und die einzige, die ich
            beim ersten Mal falsch gebaut habe - Begruendung unten an
            der Stelle selbst;
          * ein LEERER Live-Stand wird nie festgeschrieben. Direkt nach
            dem Start sind die ESI-Blaupausen noch nicht geladen; wer
            diesen Moment einfriert, plant fuer immer ohne Kopien-Grenze
            (Regel 3: im Zweifel nicht festschreiben);
          * ein UNVOLLSTAENDIGER Abruf wird nicht festgeschrieben. Steht
            etwas in `_bd_bp_fehler`, hat mindestens ein Charakter seine
            Blaupausen nicht geliefert - und ein gescheiterter Abruf ist
            kein "du hast sie nicht" (emm479). Sein fehler.log vom
            24.10.2026 zeigt genau das: fuenf 504er auf den Job- und
            Corp-Abrufen innerhalb von zwei Minuten. Wer einen solchen
            Moment festhaelt, macht aus einer Stoerung von Minuten einen
            Planungsfehler von Tagen;
          * Gueltigkeit haengt an Plan-Items UND Einfrier-Zeitpunkt -
            auftauen und neu einfrieren nimmt den Stand automatisch neu.
        """
        _live_cap = self._resolve_per_item_bp_cap() or {}
        _live_rcap = self._resolve_per_item_runs_cap(type_id) or {}
        self._bd_bp_stand_fest = False
        try:
            _frz = getattr(self, "_bd_frozen", None) or {}
            _ts = _frz.get("ts")
            if not _ts:
                return _live_cap, _live_rcap
            _pid = getattr(self, "_bd_open_plan_id", None)
            if _pid is None:
                return _live_cap, _live_rcap
            _eintrag = None
            for _p in (self.settings.get("bau_saved_plans", []) or []):
                if _p.get("id") == _pid:
                    _eintrag = _p
                    break
            if _eintrag is None:
                return _live_cap, _live_rcap
            _runs = (plan or {}).get("build_runs") or {}
            _cap, _rcap = _mwh_bp_stand_lesen(
                _eintrag.get("runplan_bp_stand"), _runs, _ts)
            if _cap is not None:
                self._bd_bp_stand_fest = True
                return _cap, _rcap
            # BREMSE 2, NACHGESCHAERFT (emm684). Sie lautete "ein LEERER
            # Live-Stand wird nie festgeschrieben" - und war damit zu
            # schwach. Gemessen an seinem Amarr-Buendel (24.10.2026): der
            # Stand war nicht leer, er hatte fuenf Eintraege - aber die
            # kamen ALLE aus der Buendel-Logik (`_multi_bp_cap_je_ende`,
            # die Kopien je Endprodukt: 25/17/17/9/5 = genau seine fuenf
            # Schiffe). Der ESI-Blaupausen-Cache hatte NICHTS beigesteuert,
            # weil er noch nicht geladen war. Jede Reaktion fiel damit auf
            # die pauschale Stufen-Zahl (`reaction.copies = 1`) zurueck -
            # 480 Runs Terahertz Metamaterials auf EINEM Slot, obwohl er
            # 16 Formeln besitzt. Vorher haette sich das beim naechsten
            # Laden von selbst korrigiert; festgehalten wird daraus ein
            # Dauerzustand.
            # Gefragt wird deshalb nach der QUELLE, nicht nach dem
            # Ergebnis: ohne geladenen Cache gibt es nichts festzuhalten.
            if not getattr(self, "_bd_owned_bp_cache", None):
                return _live_cap, _live_rcap
            if not _live_cap:
                return _live_cap, _live_rcap
            if getattr(self, "_bd_bp_fehler", None):
                return _live_cap, _live_rcap
            _neu = _mwh_bp_stand_packen(_live_cap, _live_rcap, _runs, _ts)
            if _eintrag.get("runplan_bp_stand") != _neu:
                _eintrag["runplan_bp_stand"] = _neu
                from .. import config as _cfg
                _cfg.save_settings_async(self.settings)
            self._bd_bp_stand_fest = True
            return _live_cap, _live_rcap
        except Exception as _bs_e:
            # Regel 3: lieber live rechnen als gar nicht - aber sichtbar.
            self._log_exception("Blaupausen-Stand", str(_bs_e))
            self._bd_bp_stand_fest = False
            return _live_cap, _live_rcap

    def _bp_stand_verwerfen(self):
        """Den festgehaltenen Blaupausen-Stand wegwerfen - der naechste
        Aufbau nimmt einen frischen (emm681).

        DAS IST DER AUSWEG, und er haengt bewusst an einer Handlung, die
        der Nutzer ohnehin kennt: "ESI-Blaupausenbesitz laden". Wer
        ausdruecklich seine Blaupausen neu einliest, meint genau das -
        rechne mit dem, was ich JETZT habe. Ihn stattdessen zum Auftauen
        zu schicken waere falsch: das Auftauen wirft auch den
        Einfrier-Bestand weg, also die Grundlage, auf der "geliefert seit
        dem Einfrieren" ueberhaupt gezaehlt wird."""
        try:
            _pid = getattr(self, "_bd_open_plan_id", None)
            if _pid is None:
                return False
            for _p in (self.settings.get("bau_saved_plans", []) or []):
                if _p.get("id") != _pid:
                    continue
                if _p.pop("runplan_bp_stand", None) is None:
                    return False
                from .. import config as _cfg
                _cfg.save_settings_async(self.settings)
                return True
        except Exception as _bv_e:
            self._log_exception("Blaupausen-Stand verwerfen", str(_bv_e))
        return False

    def _runplan_neu_verteilen(self):
        """Der Knopf "Neu verteilen" im Runplaner (emm685).

        WAS ER TUT: den festgehaltenen Blaupausen-Stand wegwerfen, die
        Blaupausen frisch aus ESI holen und den Plan neu aufbauen. Der
        Planer verteilt dann wieder so, wie der Nutzer es beschreibt -
        die laengste Reaktion zuerst auf alle verfuegbaren Kopien, damit
        die Stufe moeglichst gleichzeitig fertig wird.

        WAS ER NICHT TUT, und das ist genauso wichtig: er fasst WEDER
        die Haken NOCH den Einfrier-Bestand an. Verteilt werden die Runs
        DES PLANS; was schon geliefert oder abgehakt ist, wird danach
        wie immer von den Zeilen abgezogen. Nichts, was er gebaut hat,
        wird ihm noch einmal angeboten.
        (Eine Verteilung NUR der Restmenge waere etwas anderes - dann
        muesste `build_runs` des eingefrorenen Plans wandern, und darauf
        sitzen Einkaufsliste, Reservierungen und "geliefert seit dem
        Einfrieren" alle auf. Das ist kein Knopf, das ist ein Umbau.)"""
        from ..sprache import t as _txt
        self._bp_stand_verwerfen()
        _btn = getattr(self, "_bd_neuverteilen_btn", None)
        try:
            # Frische Blaupausen holen: ohne sie faellt der Planer auf die
            # pauschale Stufen-Zahl zurueck, und genau daraus entstand
            # emm684 (480 Runs auf EINER Blaupause, obwohl er 16 hat).
            if _btn is not None:
                _btn.setEnabled(False)
            self._bd_fetch_all_owned_blueprints(force=True)
        except Exception as _nv_e:
            self._log_exception("Neu verteilen", str(_nv_e))
        finally:
            if _btn is not None:
                _btn.setEnabled(True)
        _rb = getattr(self, "_bd_full_rebuild", None)
        if _rb:
            _rb()
        try:
            self._flash_tip(_txt("Runs redistributed ✓"))
        except Exception:
            pass
        return True

    def _bd_bauzeit_zeigen(self):
        """Die Gesamtzeit des Run planners in die Zeile ueber der
        Rezeptstruktur schreiben (emm955). Ohne gerechnete Zeit bleibt die
        Zeile leer - lieber nichts als eine Zahl von vorhin."""
        from ..sprache import t as _txt
        lbl = getattr(self, "_bd_bauzeit_lbl", None)
        s = getattr(self, "_bd_bauzeit_s", None)
        try:
            if lbl is None:
                raise RuntimeError
            _w1082 = float(getattr(self, "_bd_science_warte_s", 0) or 0)
            lbl.setText((_txt("Build time: {tot} (as set in the Run planner)").format(
                tot=self._fmt_dur(s))
                + (_txt(" \u2013 incl. {w} waiting for copying + invention").format(
                    w=self._fmt_dur(_w1082)) if _w1082 > 0 else "")) if s else "")
        except RuntimeError:
            self._bd_bauzeit_lbl = None       # Fenster schon zu
        # DIE KARTE OBEN (emm1090): nur die Zeit, die Erklaerung im Tooltip.
        karte = getattr(self, "_bd_zeit_karte", None)
        if karte is None:
            return
        try:
            _w1090 = float(getattr(self, "_bd_science_warte_s", 0) or 0)
            karte.setText(self._fmt_dur(s) if s else "\u2013")
            _tip = _txt(
                "The same total time the Run planner shows - for the "
                "characters and slots ticked there. Change them in the Run "
                "planner and this card follows.")
            if s and _w1090 > 0:
                _tip += "\n" + _txt(
                    "Includes {w} waiting for copying + invention.").format(
                        w=self._fmt_dur(_w1090))
            karte.setToolTip(_tip)
            karte.chip.setToolTip(_tip)
        except RuntimeError:
            self._bd_zeit_karte = None        # Fenster schon zu

    def _fill_bauplan_schedule(self, plan, names, type_id, qty, hdr, sub, tbl, bp_tbl=None,
                               bp_warn_lbl=None):
        from ..sprache import t as _txt   # `t` ist hier lokal belegt
        from PySide6.QtWidgets import QTableWidgetItem
        # Die Bauzeit-Zeile in "Recipe structure" (emm955) folgt DIESER
        # Rechnung: erst leeren (kein Charakter / nichts zu bauen -> keine
        # Zeit), unten mit der Gesamtzeit fuellen.
        self._bd_bauzeit_s = None
        self._bd_gesamtzeit_s = None                 # emm1082
        # (emm1099) unbekannt, bis `_science_block` gelaufen ist - nie
        # die Forschungs-Jobs eines FRUEHEREN Fensters speichern.
        self._bd_forschung_eingabe = None
        self._bd_sched_teile = None
        self._bd_bauzeit_zeigen()
        mfg_sel = set(self.settings.get("bau_build_chars", []) or [])
        end_sel = set(self.settings.get("bau_end_chars", []) or [])   # emm1128
        react_sel = set(self.settings.get("bau_reaction_chars", []) or [])
        all_sel = mfg_sel | end_sel | react_sel
        if not all_sel:
            hdr.setText(_txt("Tick characters in the setup (\u201eFor building\u201c / "
                             "\u201eFor reactions\u201c) + \u201eLoad skills\u201c, then the run "
                             "planner appears here."))
            sub.setText(""); tbl.clear()
            # Kalender-Zeit trotzdem aktuell halten (seriell, da keine Parallelität).
            self._bd_last_sched_seconds = self._serial_plan_seconds(plan, type_id)
            return
        # NACHLAUF NUR EINMAL JE ITEM ZEIGEN (emm654). Derselbe Fund wie
        # bei der ESI-Warnung, nur die andere Haelfte: `_nachlauf_rp` ist
        # nach ITEM geschluesselt, die Zeilen sind je Charakter UND Welle.
        # Ein Item auf drei Charakteren haette "+128 to run" DREIMAL
        # angezeigt - er haette 384 Runs gefahren. Die Zahl ist eine
        # Gesamtmenge, also gehoert sie an genau eine Zeile.
        _nl_gezeigt = set()
        # Dasselbe fuer die offene Haken-Differenz (emm747): auch sie
        # ist eine ITEM-Gesamtzahl und darf nur an EINER Zeile stehen.
        _hk_gezeigt = set()
        # ... und fuer die Lauf-Zahl teilgestarteter Zeilen (emm756).
        _lauf_gezeigt = set()
        recipes = getattr(self, "_bd_recipes", None)
        if not plan or not recipes:
            tbl.clear()
            self._bd_last_sched_seconds = self._serial_plan_seconds(plan, type_id)
            return
        slots_map = self.settings.get("bau_char_slots", {}) or {}
        free_map = self.settings.get("bau_char_free", {}) or {}
        skills_map = self.settings.get("bau_char_skills", {}) or {}
        cmap = {c["character_id"]: (c.get("character_name") or str(c["character_id"]))
                for c in store.list_characters()}
        # EIN NICHT (MEHR) VERKNUEPFTER CHARAKTER HEISST SO (emm1311, Nutzer
        # 08.12.2026 mit Bild: "sehe ich im Runplaner teilweise nur zahlen
        # statt charakter namne, oder habe ich ein charakter vergessen zu
        # relinken?"). GEMESSEN: die Nummer war ein Charakter, der in den
        # gemerkten Bau-Rollen stand, aber nicht mehr verknuepft war - seine
        # Jobs sieht Eve MoMa nicht mehr. Die nackte Nummer sagte das nicht.
        for _cid1311 in all_sel:
            if _cid1311 not in cmap:
                cmap[_cid1311] = _txt("{id} \u2013 not linked").format(
                    id=_cid1311)
        sched_chars = []
        for cid in all_sel:
            mx = slots_map.get(str(cid)) or [1, 1]
            fr = free_map.get(str(cid))
            # BESETZTE SLOTS WERDEN IGNORIERT (Nutzer-Entscheid Sitzung 11:
            # "die besetzten slots sollen ignoriert werden").
            #
            # Vorher wurden hier die FREIEN Slots bevorzugt - geplant wurde
            # also
            # mit den FREIEN Slots vom letzten "Skills laden". Das hatte eine
            # Folge, die niemand wollte: `elig()` in schedule_build wirft
            # jeden Charakter mit weniger als EINEM Slot komplett aus der
            # Stufe. Wer gerade baute, hatte 0 freie Fertigungs-Slots und war
            # damit im Plan nicht mehr vorhanden - je weiter der Nutzer den
            # Plan abarbeitete, desto weniger Charaktere benutzte der Planer.
            # Sein Befund: drei Bau-Charaktere angekreuzt, alle neun
            # Komponenten landeten auf EINEM (nachgerechnet: 9,4 Tage, sein
            # Bildschirm zeigte 9 T 10 h 34 m - derselbe Fall).
            #
            # Der Plan laeuft ueber TAGE; die jetzt belegten Slots sind
            # laengst wieder frei, wenn die Stufe drankommt. Deshalb jetzt
            # immer das Maximum laut Skills. Die freien Slots gehen NICHT
            # verloren, sie stehen weiter im Tooltip der Zeile (Regel 6) -
            # sie steuern nur die Planung nicht mehr.
            sl = mx
            sk = skills_map.get(str(cid), {}) or {}
            # Skill-Keys als int normalisieren (gespeichert evtl. als str) – für den
            # Science-Skill-Lookup pro Item.
            sk_int = {}
            for _k, _v in sk.items():
                try:
                    sk_int[int(_k)] = int(_v or 0)
                except (TypeError, ValueError):
                    pass
            sched_chars.append({"id": cid, "name": cmap.get(cid, str(cid)),
                                "mfg_slots": sl[0], "reaction_slots": sl[1],
                                # MAXIMUM laut Skills mitfuehren (Sitzung 9).
                                # Seit Sitzung 11 ist `sl` selbst schon das
                                # Maximum - die Felder bleiben trotzdem, weil
                                # Anzeige und Rechnung getrennt lesbar sein
                                # sollen und _transform_schedule_result sie
                                # weiterreicht.
                                "mfg_slots_max": mx[0],
                                "reaction_slots_max": mx[1],
                                # NUR FUER DIE ANZEIGE: was war beim letzten
                                # "Skills laden" frei? Steuert nichts mehr.
                                "frei_slots": tuple(fr) if fr else (),
                                "can_mfg": cid in mfg_sel, "can_react": cid in react_sel,
                                "can_end": cid in end_sel,
                                "mfg_time": (industry.skill_time_factor(sk, False)
                                            * self._char_implant_mfg_mult(cid)),
                                "react_time": industry.skill_time_factor(sk, True),
                                "all_skills": sk_int})
        # Hinweis, falls Reaktions-Chars gewählt sind, aber die gespeicherten Skills
        # den Reactions-Skill (45746) noch nicht kennen (z.B. nach einem Update mit
        # neuer Skill-ID). Dann fehlt der Reaktions-Zeitbonus -> Zeiten zu lang.
        self._bd_react_skill_missing = False
        if react_sel:
            # SCHLUESSEL-TYP IST NICHT VERLASSBAR (Nutzer-Befund Sitzung 9:
            # "ich habe auf Skills laden gedrueckt und die Warnung
            # verschwindet nicht"). Frisch von ESI geladen sind die
            # Skill-IDs INTs, nach einem Neustart aus der JSON-Datei
            # STRINGS. Die Pruefung verglich nur gegen str(45746) - direkt
            # nach "Skills laden" fand sie den Skill also NIE und die
            # Warnung blieb stehen, obwohl alles geladen war. Genau
            # deshalb normalisiert der Code ein paar Zeilen weiter oben
            # ebenfalls auf int; hier fehlte es.
            def _hat_react(_cid):
                _sk = skills_map.get(str(_cid)) or skills_map.get(_cid) or {}
                for _k in _sk:
                    try:
                        if int(_k) == 45746:
                            return True
                    except (TypeError, ValueError):
                        continue
                return False
            if not any(_hat_react(cid) for cid in react_sel):
                self._bd_react_skill_missing = True
        te = (getattr(self, "_bd_opts", None) or {}).get("te_factor", 1.0)
        _groups = getattr(self, "_bd_groups", {}) or {}
        _mfg_struct = getattr(self, "_bd_mfg_struct", None)
        _react_struct = getattr(self, "_bd_react_struct", None)
        _sci_map = industry.bp_science_skills_map()   # bp_id -> set(science_skill_id)
        # Flag: fehlen die Science-Skill-Daten ganz (alte SDE ohne die neue Tabelle)?
        # Dann fehlt der item-spezifische Zeitbonus -> Fertigungszeiten etwas zu lang.
        self._bd_science_data_missing = not _sci_map
        # Stufen-Map (1=Intermediate, 2=Composite) - jetzt schon gebraucht, um
        # jeden Reaktions-Job mit seiner Stufe zu taggen (für die zwei
        # getrennten, nacheinander laufenden Reaktions-Phasen im Scheduler).
        try:
            _stage_map_rp = industry.reaction_stage_map(self._bd_recipes)
        except Exception:
            _stage_map_rp = {}
        jobs = []
        _enden_jobs = self._bd_enden(type_id, recipes)   # Buendel: alle Enden
        # ENDE, DAS EIN ANDERES ENDE BRAUCHT (emm432): laeuft in der Stufe
        # davor; die Zeile sagt, wie viel davon Endprodukt bleibt.
        from .mw_helpers import enden_als_zutat as _eaz
        _zutat_enden = _eaz(_enden_jobs, plan.get("build_runs") or {},
                            recipes.product_to_bp,
                            getattr(recipes, "bp_materials", None) or {})
        _buendel_qty = industry.buendel_enden(recipes)
        self._bd_ende_als_zutat = {int(_zt): int(_buendel_qty.get(_zt, 0) or 0)
                                   for _zt in _zutat_enden}
        _enden_jobs = set(_enden_jobs) - _zutat_enden
        if _zutat_enden:
            # HAKEN ZIEHEN MIT (emm432): Zeilen-Haken und erledigte Runs, die
            # noch auf der alten End-Stufe stehen, gehoeren jetzt zur
            # Komponenten-Stufe.
            from .mw_helpers import haken_stufe_umziehen as _hsu
            for _hattr in ("_bd_runplan_checked", "_bd_runplan_ts",
                           "_bd_runplan_erledigt", "_bd_runplan_erledigt_ts"):
                _hval = getattr(self, _hattr, None)
                if _hval:
                    _hneu = _hsu(_hval, _zutat_enden)
                    if isinstance(_hval, set):
                        _hval.clear()
                        _hval.update(_hneu)
                    else:
                        _hval.clear()
                        _hval.update(_hneu)
        _ohne_struktur1222 = []
        for _tid, runs in plan.get("build_runs", {}).items():
            if runs < 1:
                continue
            bp = recipes.product_to_bp.get(_tid)
            if not bp:
                continue
            bp_id, activity, _oq = bp
            base_t = recipes.activity_time.get((bp_id, activity), 0) or 0
            _sci = _sci_map.get(bp_id, set())
            # STRUKTUR JE STUFE (Sitzung 9, Simurgh): vorher bekam JEDER
            # Fertigungs-Job die Komponenten-Struktur - auch das Endprodukt.
            _s_item = self._bau_struct_fuer_item(
                _tid, recipes.reaction_products, _stage_map_rp, type_id)
            _tef = self._bau_category_te_factor(
                _tid, _groups, recipes.reaction_products, type_id,
                mfg_struct=_s_item or _mfg_struct,
                react_struct=_s_item or _react_struct)
            # SELBSTPRUEFUNG (emm1222): rechnet dieser Job OHNE Struktur?
            if (_s_item or (_react_struct if activity == industry.REACTION
                            else _mfg_struct)) is None:
                _ohne_struktur1222.append((
                    names.get(_tid, f"#{_tid}"),
                    self._bau_stufe_fuer_item(
                        _tid, recipes.reaction_products, _stage_map_rp,
                        type_id)))
            # WEG A: der Job heisst nach dem, was er baut - "Unrefined Hexite",
            # nicht "Hexite" (Nutzer 19.09.2026: "erst muss man Unrefined
            # Hexite bauen, danach reprocessen"). Eigene Stufe "unrefined".
            _is_unref = _tid in (getattr(self, "_bd_unrefined", None) or {})
            jobs.append({"tid": _tid,
                         "name": self._bp_basisname(_tid, names.get(_tid, f"#{_tid}")),
                         "runs": runs,
                         "activity": activity, "base_time": base_t,
                         "is_unrefined": _is_unref,
                         "is_end": (_tid in _enden_jobs), "bp_id": bp_id,
                         "is_fuel": self._ist_fuel_block(_tid, _groups,
                                                         recipes.reaction_products),
                         "sci_skills": _sci,
                         "te_factor": _tef,
                         "reaction_tier": (_stage_map_rp.get(_tid, 2)
                                          if activity == industry.REACTION else None)})
        try:
            self._bd_selbstpruefung_struktur(_ohne_struktur1222, len(jobs))
        except Exception as _e1222:
            self._log_exception("Self-check: structures", str(_e1222))
        if bp_tbl is not None:
            try:
                # Für den Blueprints-Tab NICHT den kostenoptimierten Plan nehmen
                # (der zeigt nur, was gerade gekauft statt gebaut wird), und auch
                # NICHT production_plan(force_build=True) - das kann trotz "force"
                # noch einzelne Items als "kaufen" behandeln (z.B. wenn irgendein
                # Unter-Material weder bau- noch bepreisbar ist - eine
                # Sicherheitsbremse dort, die Vorrang vor "force" hat und dadurch
                # ganze Intermediate-Reaktionsketten aus der Liste kippen konnte).
                # Stattdessen: reiner Struktur-Durchlauf (full_build_chain), der
                # jedes Item mit eigenem Rezept bedingungslos "baut", komplett
                # unabhängig von Preisen - damit ist wirklich die KOMPLETTE
                # Rezept-Kette sichtbar. Der Runplaner selbst nutzt weiterhin die
                # echten, kostenoptimierten "jobs" oben - hier geht's nur um die
                # Übersichts-Tabelle.
                _force_opts = dict(getattr(self, "_bd_opts", None) or {})
                # Gekaufte Enden des Buendels brauchen keine Blaupause (emm951).
                # BLACKLIST-ITEMS EBENSO (emm1016): der Plan baut und kauft
                # sie nicht - `full_build_chain` kannte nur `never_build`
                # (Fertigungstiefe), nicht `excluded` (Blacklist).
                from .mw_helpers import bp_kette_ohne as _bko1016
                _force_opts["chain_ohne"] = _bko1016(
                    self._multi_gekaufte_enden(),
                    _force_opts.get("excluded"),
                    set(self._bd_enden(type_id, recipes) or ()) | {type_id})
                _bp_build_runs = industry.full_build_chain(
                    type_id, qty, recipes, _force_opts)
                # (emm1225) wo der Plan selbst baut, gelten SEINE Runs -
                # dieselbe Zahl wie im Run planner.
                from .mw_helpers import bp_runs_wie_plan as _brp1225
                _bp_build_runs = _brp1225(_bp_build_runs,
                                          (plan or {}).get("build_runs"))
                # NAMEN NACHLADEN (Nutzer: "sind noch Zahlen statt Item-
                # namen"). `names` wird nur fuer PLAN-Items aufgeloest
                # (build_runs/buy/stock_used). full_build_chain enthaelt aber
                # auch Stufen, die der Plan gar nicht anfasst - deren IDs
                # blieben als "#17769" stehen. Ein Abruf fuer alle fehlenden
                # zusammen, nicht je Zeile.
                _bp_miss = [_i for _i in _bp_build_runs if _i not in names]
                if _bp_miss:
                    try:
                        names.update(esi.resolve_names(_bp_miss))
                    except Exception as _nm_err:
                        # Nicht still schlucken - sonst sucht man die "#"-Namen
                        # spaeter wieder im Rechenweg statt im Netz.
                        self._log_exception("Blueprints-Tab: Namen", str(_nm_err))
                _bp_jobs = []
                for _tid, runs in _bp_build_runs.items():
                    if runs < 1:
                        continue
                    bp = recipes.product_to_bp.get(_tid)
                    if not bp:
                        continue
                    bp_id, activity, _oq = bp
                    base_t = recipes.activity_time.get((bp_id, activity), 0) or 0
                    _sci = _sci_map.get(bp_id, set())
                    _s_item = self._bau_struct_fuer_item(
                        _tid, recipes.reaction_products, _stage_map_rp, type_id)
                    _tef = self._bau_category_te_factor(
                        _tid, _groups, recipes.reaction_products, type_id,
                        mfg_struct=_s_item or _mfg_struct,
                        react_struct=_s_item or _react_struct)
                    _bp_jobs.append({"tid": _tid, "name": names.get(_tid, f"#{_tid}"),
                                     "runs": runs, "activity": activity,
                                     "base_time": base_t, "is_end": (_tid in _enden_jobs),
                                     "bp_id": bp_id, "sci_skills": _sci,
                                     "is_fuel": self._ist_fuel_block(
                                         _tid, _groups, recipes.reaction_products),
                                     "te_factor": _tef,
                                     "reaction_tier": (_stage_map_rp.get(_tid, 2)
                                                       if activity == industry.REACTION
                                                       else None)})
                # BLACKLIST-ITEMS SICHTBAR, ABER MARKIERT (emm1028, Nutzer
                # 24.11.2026: "Blacklistet Items will ich doch angezeigt ...
                # ueberall sonst wo es sinn macht"). Die Kette bleibt
                # beschnitten (emm1016: was nur das Blacklist-Item brauchte,
                # faellt weg); das Item selbst bekommt eine eigene Zeile
                # "on blacklist" - 0 Runs, zaehlt nie als fehlend.
                _da1028 = {int(_j["tid"]) for _j in _bp_jobs}
                _end1028 = set(self._bd_enden(type_id, recipes) or ()) | {type_id}
                for _tid in sorted(
                        {int(x) for x in (_force_opts.get("excluded") or ())}
                        & {int(x) for x in ((plan or {}).get("excluded_hit") or ())}):
                    if _tid in _da1028 or _tid in _end1028:
                        continue
                    bp = recipes.product_to_bp.get(_tid)
                    if not bp:
                        continue
                    _bp_jobs.append({
                        "tid": _tid, "name": names.get(_tid, f"#{_tid}"),
                        "runs": 0, "activity": bp[1], "base_time": 0,
                        "is_end": False, "bp_id": bp[0], "sci_skills": set(),
                        "is_fuel": self._ist_fuel_block(
                            _tid, _groups, recipes.reaction_products),
                        "te_factor": 1.0, "blacklist": True,
                        "reaction_tier": (_stage_map_rp.get(_tid, 2)
                                          if bp[1] == industry.REACTION
                                          else None)})
                (_n_missing, _n_low, _n_missing_by_stage,
                 _n_low_by_stage) = self._fill_blueprint_tab(_bp_jobs, sched_chars,
                                                             recipes, bp_tbl,
                                                             type_id=type_id)
            except Exception:
                # NICHT MEHR STUMM SCHLUCKEN. Genau dieses except hat den
                # Blueprints-Tab kaputt aussehen lassen, ohne dass irgendwo
                # etwas davon stand: die Fuell-Funktion brach mittendrin ab,
                # der Tab blieb halb leer, und der Nutzer fragte zu Recht
                # "welches Konsolenfenster?". Ab jetzt landet der Traceback
                # im Fehlerprotokoll (s. main.py) und ein Hinweis im Tab.
                import traceback as _tb
                _err = _tb.format_exc()
                try:
                    self._log_exception("Blueprints-Tab", _err)
                except Exception:
                    pass
                if bp_warn_lbl is not None:
                    bp_warn_lbl.setText(_txt(
                        "\u26a0 The Blueprints tab could not be built completely. "
                        "Details are in fehler.log next to the application."))
                    bp_warn_lbl.setStyleSheet(f"color:{theme.RED};")
                _n_missing, _n_low = 0, 0
                _n_missing_by_stage, _n_low_by_stage = {}, {}
            if bp_warn_lbl is not None:
                # Sitzung 17: ALLE Stufen, nicht nur drei (s. _bp_stufen_liste).
                _breakdown = self._bp_stufen_liste
                # Fehlt NUR das Endprodukt (keine Komponenten/Reaktionen) -> meist
                # normal, das T2-BPC wird ja meist erst NACH der Planung per
                # Invention erzeugt, nicht vorher schon besessen. Dezenter Hinweis
                # statt Alarm-Rot. Fehlen aber auch Komponenten/Reaktionen -> das
                # sind echte Engpässe, die man vor dem Bauen beheben muss -> Alarm.
                # de_scan4: aus - interner SCHLUESSEL (Kategorie/Stufe/Dict), Anzeige uebersetzt woanders
                _only_end_missing = (_n_missing and set(_n_missing_by_stage) <= {"Endprodukt"}
                # de_scan4: an
                                     and not _n_low_by_stage)
                if _n_missing and not _only_end_missing:
                    _word = (t("\u26a0 {n} item missing completely:") if _n_missing == 1
                             else t("\u26a0 {n} items missing completely:")).format(n=_n_missing)
                    _lines = _breakdown(_n_missing_by_stage)
                    # NICHT `_txt` NENNEN (Absturz-Fund Sitzung 14): das ist
                    # in dieser Funktion die UEBERSETZUNGSFUNKTION
                    # (`from ..sprache import t as _txt`, Zeile oben). Die
                    # Zuweisung machte daraus einen String - jeder spaetere
                    # `_txt(...)`-Aufruf riss den Bauplan mit
                    # "TypeError: 'str' object is not callable" ab. Der
                    # Nutzer stand mitten im Bauen davor, ausgeloest vom
                    # 10-Minuten-ESI-Lauf.
                    _warn_html = (_word + "<br>" + "<br>".join(_lines))
                    if _n_low:
                        _warn_html += ("<br>" + t("Also {n} too few: ").format(n=_n_low)
                                       + ", ".join(_breakdown(_n_low_by_stage)))
                    _warn_html += ("<br><span style='font-size:11px;'>"
                                   + t("Details in the Blueprints tab.")
                                   + "</span>")
                    bp_warn_lbl.setText(_warn_html)
                    bp_warn_lbl.setStyleSheet(
                        f"background:{theme.toenung(theme.RED, 0.12)}; color:{theme.RED}; "
                        f"border:1px solid {theme.RED}; border-radius:{theme.RAD}; "
                        f"padding:6px 10px; font-weight:600;")
                    bp_warn_lbl.setVisible(True)
                elif _only_end_missing:
                    bp_warn_lbl.setText(_txt(
                        "\u2139 End product blueprint ({n}) still missing - normal if you "
                        "create the T2 BPC via invention only AFTER planning."
                    # de_scan4: aus - interner SCHLUESSEL (Kategorie/Stufe/Dict), Anzeige uebersetzt woanders
                    ).format(n=_n_missing_by_stage.get('Endprodukt', _n_missing)))
                    # de_scan4: an
                    bp_warn_lbl.setStyleSheet(
                        f"background:{theme.toenung(theme.MUTED, 0.12)}; color:{theme.MUTED}; "
                        f"border:1px solid {theme.BORDER}; border-radius:{theme.RAD}; "
                        f"padding:6px 10px;")
                    bp_warn_lbl.setVisible(True)
                elif _n_low:
                    bp_warn_lbl.setText(
                        _txt("\u26a0 {n} item(s): your blueprint copies have too few "
                             "runs for this plan:<br>").format(n=_n_low)
                        + "<br>".join(_breakdown(_n_low_by_stage))
                        + "<br><span style='font-size:11px;'>"
                        + _txt("Details in the Blueprints tab.") + "</span>")
                    bp_warn_lbl.setStyleSheet(
                        f"background:{theme.toenung(theme.AMBER, 0.12)}; color:{theme.AMBER}; "
                        f"border:1px solid {theme.AMBER}; border-radius:{theme.RAD}; "
                        f"padding:6px 10px; font-weight:600;")
                    bp_warn_lbl.setVisible(True)
                else:
                    bp_warn_lbl.setVisible(False)
        if not jobs:
            hdr.setText(_txt("Nothing to build yourself (all bought?).")); sub.setText("")
            tbl.clear()
            return
        bpset = getattr(self, "_bd_bp", None) or {}

        def _cap(key, default=1):
            d = bpset.get(key) or {}
            return int(d.get("copies", default) or default)
        # Kapazitäts-Anzeige je Stufe (Kopien × Runs vs. größter Job) aktualisieren
        max_runs = {"end": 0, "component": 0, "reaction": 0}
        for j in jobs:
            st = ("reaction" if j["activity"] == industry.REACTION
                  else "end" if j.get("is_end") else "component")
            max_runs[st] = max(max_runs[st], int(j["runs"]))
        for key, lbl in (getattr(self, "_bd_bp_widgets", {}) or {}).items():
            d = bpset.get(key) or {}
            need = max_runs.get(key, 0)
            capw = lbl.get("cap")
            if not capw:
                continue
            if d.get("bpo"):
                capw.setText(_txt("\u221e \u00b7 largest job {need}").format(need=need))
                capw.setStyleSheet(f"color:{theme.GREEN};")
            else:
                cap = int(d.get("copies", 1)) * int(d.get("runs", 1))
                ok = cap >= need
                capw.setText(_txt("Cap. {cap} \u00b7 largest job {need}").format(cap=cap, need=need)
                             + ("" if ok else _txt(" \u26a0 not enough")))
                capw.setStyleSheet(f"color:{theme.GREEN if ok else theme.AMBER};")
        # „Selber aufteilen“: nur alle Runs je Item listen, ohne Charakter-Zuteilung.
        if bpset.get("manual"):
            self._fill_schedule_manual(jobs, recipes, names, hdr, sub, tbl, plan=plan)
            # Ohne Char-Zuteilung gibt es keine Parallelität -> serielle Zeit merken
            # (sonst behält der Kalender eine veraltete Zeit).
            self._bd_last_sched_seconds = self._serial_plan_seconds(plan, type_id)
            return
        # DER EINGEFRORENE PLAN VERTEILT NICHT MEHR NEU (emm681). Welche
        # Eingabe hier steht, entscheidet die Zuteilung; `_bp_stand_fuer_plan`
        # haelt die beiden Live-Eingaben bei einem eingefrorenen Plan fest.
        # Begruendung und Messung stehen bei `bp_stand_packen` in
        # mw_helpers.py.
        _cap_item, _rcap_item = self._bp_stand_fuer_plan(plan, type_id)
        # NUR WER DIE PFLICHT-SKILLS HAT (emm1068) - s. `_skill_erlaubt`.
        _erl1068 = self._skill_erlaubt(jobs, sched_chars)
        # (emm1287) WEM FEHLEN SKILLS? - als Warnzeichen hinter dem Namen in
        # der Karte "Build characters" (dort, wo die Rollen gesetzt werden).
        try:
            _hw1287 = getattr(self, "_char_skill_hinweise", None)
            if _hw1287 is not None:
                from .mw_helpers import skill_luecken_je_char
                _hw1287(skill_luecken_je_char(
                    jobs, sched_chars,
                    getattr(self, "_bd_skill_req", None) or {},
                    industry.skills_fehlen,
                    lambda _a1287: _a1287 == industry.REACTION,
                    getattr(getattr(self, "_bd_recipes", None),
                            "product_to_bp", None) or {}))
        except Exception as _e1287:
            self._log_exception("Runplaner: skill hints", str(_e1287))
        # GLEICHZEITIG GEBAUTE PLAENE (emm1094): erst die Eingabe mit dem
        # VOLLEN Besitz merken (daraus verteilt "Build in parallel"), dann
        # die Stueckzahlen auf die eigene Zuteilung bzw. auf den Rest
        # kuerzen, den andere Plaene nicht reserviert haben.
        try:
            from .mw_helpers import planer_eingabe_schlank as _pes1094
            self._bd_planer_eingabe = _pes1094(jobs, sched_chars, {
                "te_factor": te, "mfg_bp": _cap("component"),
                "react_bp": _cap("reaction"), "end_bp": _cap("end"),
                "fuel_ids": {j["tid"] for j in jobs if j.get("is_fuel")},
                "per_item_cap": _cap_item, "per_item_chars": _erl1068,
                "per_item_runs_cap": _rcap_item})
            _cap_item = self._parallel_cap_fuer_plan(_cap_item)
        except Exception as _pe1094:
            self._log_exception("Build in parallel: planner input", str(_pe1094))
        # FESTGESCHRIEBEN (emm1096): ein gleichzeitig gebauter Plan rechnet
        # mit den Eingaben vom "Distribute" - Skills, Slots, Blaupausen-
        # Besitz und Jobs anderer Plaene aendern seine Zuteilung nicht mehr.
        # Die Jobs (Runs, Fortschritt) bleiben die des Fensters; die Zahl
        # der T2-Kopien (`end_bp`) folgt weiter den echten Kopien.
        self._bd_planer_fest_aktiv = False
        try:
            _fest1096 = self._parallel_fest_lauf(jobs, sched_chars)
        except Exception as _pf1096:
            _fest1096 = None
            self._log_exception("Build in parallel: fixed input", str(_pf1096))
        if _fest1096 is not None:
            jobs, sched_chars, _fk1096 = _fest1096
            te = _fk1096["te_factor"]
            _cap_item = _fk1096["per_item_cap"]
            _erl1068 = _fk1096["per_item_chars"]
            _rcap_item = _fk1096["per_item_runs_cap"]
            # AUCH DIE STUFEN-VORGABEN (gemessen: mit den live gelesenen
            # zeigte das Fenster 97,2 h, gemerkt waren 106,2 h - zwei Zahlen
            # fuer denselben festen Plan). Jetzt eine Quelle.
            _stufen1096 = {"component": _fk1096["mfg_bp"],
                           "reaction": _fk1096["react_bp"],
                           "end": _fk1096["end_bp"]}
            _cap = lambda key, default=1, _d=_stufen1096: int(_d.get(key, default))
            self._bd_planer_fest_aktiv = True
        # AUCH EIN FESTGEHALTENER STAND (eingefroren, emm681 / "Distribute",
        # emm1096) traegt den alten Deckel aus den Invention-Kopien -
        # hier faellt er fuer alle drei Wege weg (emm1113).
        try:
            from .mw_helpers import runs_cap_ohne_t1 as _rc1113
            _rcap_item = _rc1113(
                _rcap_item, getattr(recipes, "product_to_bp", None),
                self._inv_t1_bps(),
                enden={j["tid"] for j in jobs if j.get("is_end")},
                activity_max_runs=getattr(recipes, "activity_max_runs", None))
        except Exception as _e1113:
            self._log_exception("Run planner: runs cap", str(_e1113))
        # ZUSATZKOPIEN (emm1123): die GRUNDLAGE des Vorschlags ist die
        # Eingabe OHNE sie (mit dem bereinigten Runs-Deckel von oben);
        # angewandt wird der Vorschlag des letzten Laufs erst danach.
        try:
            _pe1123 = getattr(self, "_bd_planer_eingabe", None)
            if isinstance(_pe1123, dict) and _fest1096 is None:
                _pe1123["per_item_runs_cap"] = {
                    str(int(a)): int(b) for a, b in (_rcap_item or {}).items()}
            for _zt, _zz in (self._zusatz_aktiv() or {}).items():
                _cap_item = dict(_cap_item or {})
                _rcap_item = dict(_rcap_item or {})
                _cap_item[int(_zt)] = int(_zz["k"])
                _rcap_item[int(_zt)] = int(_zz["runs"])
        except Exception as _e1123:
            self._log_exception("Run planner: extra copies", str(_e1123))
        res = industry.schedule_build(
            jobs, sched_chars, te_factor=te,
            mfg_bp=_cap("component"), react_bp=_cap("reaction"), end_bp=_cap("end"),
            # ZIELZEIT JE STUFE (Nutzer 24.09.2026) - siehe
            # `_runplan_ziel_sekunden`. Leeres Ergebnis = nur straffen.
            stage_ziel=self._runplan_ziel_sekunden(),
            fuel_ids={j["tid"] for j in jobs if j.get("is_fuel")},
            per_item_cap=_cap_item,
            per_item_chars=_erl1068,
            # RUNS JE JOB DECKELN (Nutzer 19.09.2026: "17 Stueck mit einem
            # Blueprint ... gibts maximal 10 runs"): BPC-Runs / SDE-Limit.
            per_item_runs_cap=_rcap_item)
        # REGLER JE STUFE (emm1171): der erste Lauf oben ist IMMER "so schnell
        # wie moeglich" und liefert die Mindest- und Hoechstdauer je Stufe.
        # Steht ein Regler rechts von links, folgt ein zweiter Lauf mit der
        # Zieldauer - der Planer fasst dann Runs auf weniger Slots zusammen
        # und fuellt die schnellsten Charaktere zuerst. Ein festgeschriebener
        # Plan ("Build in parallel -> Distribute") bleibt, wie er ist.
        self._bd_regler_grenzen = (dict(res.get("stage_min_times") or {}),
                                   dict(res.get("stage_max_times") or {}))
        # (emm1172) DIESELBE RECHNUNG FUER DIE VORSCHAU BEIM ZIEHEN: der
        # Planer mit genau den Eingaben dieses Fuellens, nur die Zieldauer
        # wechselt. Nichts wird gezeichnet.
        self._bd_regler_planen = (
            lambda _ziel, _j=jobs, _c=sched_chars, _te=te,
            _m=_cap("component"), _r=_cap("reaction"), _e=_cap("end"),
            _ci=_cap_item, _pc=_erl1068, _rc=_rcap_item:
            industry.schedule_build(
                _j, _c, te_factor=_te, mfg_bp=_m, react_bp=_r, end_bp=_e,
                stage_ziel=_ziel,
                fuel_ids={_x["tid"] for _x in _j if _x.get("is_fuel")},
                per_item_cap=_ci, per_item_runs_cap=_rc, per_item_chars=_pc))
        try:
            from .mw_helpers import regler_ziel_sekunden as _rzs1171
            _zs1171 = ({} if self._bd_planer_fest_aktiv else _rzs1171(
                self._runplan_ziel_jetzt().get("regler"),
                *self._bd_regler_grenzen))
            if _zs1171:
                res = industry.schedule_build(
                    jobs, sched_chars, te_factor=te,
                    mfg_bp=_cap("component"), react_bp=_cap("reaction"),
                    end_bp=_cap("end"), stage_ziel=_zs1171,
                    fuel_ids={j["tid"] for j in jobs if j.get("is_fuel")},
                    per_item_cap=_cap_item,
                    per_item_runs_cap=_rcap_item, per_item_chars=_erl1068)
            # REGLER LINKS = WIRKLICH DAS SCHNELLSTE (emm1192): fuer Stufen
            # OHNE Reglerstellung ein paar kleine Zieldauern probieren und
            # die kuerzeste echte Stufendauer nehmen (s.
            # `planer_schnellste`). Nie fuer einen festgeschriebenen Plan.
            self._bd_schnell_ziel = {}
            if not self._bd_planer_fest_aktiv:
                from .mw_helpers import planer_schnellste as _ps1192
                _roh1192 = self._bd_regler_planen
                res, _zv1192 = _ps1192(_roh1192, _zs1171,
                                       *self._bd_regler_grenzen, basis=res)
                self._bd_schnell_ziel = {_k: _v for _k, _v in _zv1192.items()
                                         if _k not in _zs1171}
                # Die Vorschau beim Ziehen rechnet mit DENSELBEN Proben fuer
                # die uebrigen Stufen - sonst spraenge die Gesamtdauer.
                self._bd_regler_planen = (
                    lambda _z, _r=_roh1192, _s=dict(self._bd_schnell_ziel):
                    _r({**{_k: _v for _k, _v in _s.items()
                           if _k not in (_z or {})}, **(_z or {})} or None))
        except Exception as _e1171:
            self._log_exception("Run planner: stage slider", str(_e1171))
        # PLANER-DIAGNOSE (Nutzer 25.09.2026: "ich habe 19 Blueprints und
        # nicht nur 11, as fast as possible nutzt nicht alle" und "stelle ich
        # 23 h ein, dauert die Reaktion 15 h 26 m"). Beides laesst sich von
        # aussen nicht nachstellen, solange die EINGABEN des Planers nicht
        # sichtbar sind - genau die schreibt diese Datei, roh und
        # unkommentiert. Dieselbe Bauart wie `unrefined_diagnose.txt`:
        # schreiben, nie darauf verlassen (jede Zeile in try/except).
        try:
            self._planer_diagnose_schreiben(jobs, sched_chars, te, res,
                                            names, type_id)
        except Exception as _pd:
            self._log_exception("Planer-Diagnose", str(_pd))
        # FORTSCHRITT AUS ESI-JOBS (nur eingefrorene Plaene, Nutzer-Spez
        # Punkt 2): gelieferte Runs seit dem Einfrieren je Item aufsummieren;
        # deckt die Summe die Plan-Runs, wird die Zeile automatisch abgehakt -
        # ueber DENSELBEN checked_runplan-Mechanismus wie die Hand-Haekchen
        # (EINE Wahrheit; nicht loeschen, sonst verliert man die Uebersicht,
        # was lief). _bd_runplan_auto traegt nur den Tooltip-Zusatz und wird
        # hier bei JEDEM Aufbau neu bestimmt (transient, nichts Gespeichertes).
        self._bd_runplan_auto = {}
        self._bd_char_auto_haken = set()      # emm1244, nur fuer diesen Aufbau
        self._bd_runplan_delivered = {}
        # NUR DAS SICHER ZUGEORDNETE (Befund 21.09.2026): dieselbe Zahl
        # steuerte bisher die ANZEIGE und den RESTBEDARF. Die beiden haben
        # voellig verschiedene Fehlerkosten - eine falsch eingefaerbte Zeile
        # kostet nichts, eine zu kleine Einkaufsliste kostet Material.
        # Deshalb zwei Karten: `_bd_runplan_delivered` faerbt weiter (darf
        # raten), `_bd_runplan_delivered_sicher` speist `_restbedarf_jetzt`
        # und `_fehlbedarf_jetzt` (darf NICHT raten).
        self._bd_runplan_delivered_sicher = {}
        # OFFENE ZUORDNUNGS-FRAGEN (Stufe C, Teil 2) - transient wie
        # `_bd_runplan_auto`, entsteht bei jedem Aufbau neu.
        self._bd_job_offen = []
        self._bd_job_prio = []
        self._bd_runplan_runs_by_key = {}
        # WAS IST SCHON ERLEDIGT? Kopie der gemerkten Runs je (Stufe, Item);
        # sie wird beim Bauen der Zeilen aufgebraucht (s. `_k_erl` unten).
        import time as _zeit_mod
        _rest_erl = dict(getattr(self, "_bd_runplan_erledigt", None) or {})
        # Fremde Reservierungen EINMAL je Aufbau (fuer die Job-Zuordnung).
        _fremd_res = self._fremde_reservierungen(
            self.settings, getattr(self, "_bd_open_plan_id", None))
        # Der EIGENE Anspruch: dieselbe Karte, die beim Speichern geschrieben
        # wird. Beansprucht dieser Plan das Item auch, gibt es keine Aussage -
        # dann bleibt der Lauf-Punkt stehen (Regel 3: lieber einer zu viel).
        try:
            _eigene_res = self._plan_reserve_map(
                (getattr(self, "_bd_plan_ref", None) or {}).get("plan") or {})
        except Exception:
            _eigene_res = {}
        _frz_sched = getattr(self, "_bd_frozen", None)
        if _frz_sched and _frz_sched.get("plan_snapshot") and _frz_sched.get("ts"):
            # emm791: fremd zugeordnete Jobs (anderer Plan / "keiner")
            # zaehlen nicht als eigener Fortschritt - dieselbe Quelle, die
            # auch die Zuordnungs-Fragen benutzen.
            try:
                _vergeben791 = store.job_zuordnung_alle()
            except Exception:
                _vergeben791 = None
            _auto_keys, _auto_runs = self._frozen_auto_checked(
                getattr(self, "_bd_delivered_jobs", None) or [],
                res["assignments"], float(_frz_sched["ts"]),
                vergeben=_vergeben791,
                plan_id=getattr(self, "_bd_open_plan_id", None))
            # Geliefert-Stand JE ITEM auch fuer teilweise gelieferte merken -
            # der Nutzer will sehen "ESI hat 12 von 24 Runs gesehen", nicht
            # erst beim Vollstand ein Zeichen bekommen (Sitzung 8).
            # STUFE B (21.09.2026): erst die BELEGTE Zuordnung, dann der Rest.
            #
            # Ein Job, den ein Klick dieses Plans belegt, gehoert ihm - und
            # zwar dauerhaft (`store.job_zuordnung_setzen` laesst eine
            # bestehende Zuordnung stehen). Damit wandert Fortschritt nicht
            # mehr zwischen Plaenen, die dasselbe Zwischenprodukt bauen.
            #
            # Das ERSETZT die Raterei nicht, es geht ihr VOR: was kein Klick
            # belegt, laeuft weiter durch `_frozen_auto_checked` und wird
            # fuer die Materialrechnung durch `delivered_sicher` gefiltert.
            try:
                self._job_zuordnung_nachfuehren(res["assignments"],
                                                float(_frz_sched["ts"]))
                # Nach dem Zuordnen: der Runplaner sieht nur noch die
                # laufenden Jobs DIESES Plans (Nutzer 28.09.2026).
                self._aktive_jobs_filtern()
                # NAMEN AUS DEM PARAMETER `names` (s. der Hinweis weiter
                # oben: `_bd_names` gibt es hier nicht) - im Frage-Dialog
                # soll das Item stehen, nicht seine Typ-Nummer.
                for _of in (getattr(self, "_bd_job_offen", None) or []):
                    _of["name"] = str((names or {}).get(_of["type_id"])
                                      or _of["type_id"])
                self._jobfrage_knopf_auffrischen()
            except Exception as _jz:
                # Zuordnen ist eine VERBESSERUNG, kein Muss: faellt sie aus,
                # gilt exakt das bisherige Verhalten (Regel 3).
                self._log_exception("Job-Zuordnung", str(_jz))
            self._bd_runplan_delivered = dict(_auto_runs or {})
            # Die sichere Karte: Deckel auf die Plan-Runs, und umstrittene
            # Items (ein anderer gespeicherter Plan beansprucht sie auch)
            # zaehlen gar nicht. s. mw_helpers.delivered_sicher.
            try:
                _plan_runs_s = {}
                for _a_s in (res["assignments"] or []):
                    _t_s = int(_a_s["tid"])
                    _plan_runs_s[_t_s] = (_plan_runs_s.get(_t_s, 0)
                                          + int(_a_s.get("runs") or 0))
                from .mw_helpers import delivered_sicher as _mwh_sicher
                # BELEGTE RUNS (Stufe B): Jobs, die MIR gehoeren, weil ich
                # ihre Zeile angeklickt habe - und die ESI als geliefert
                # meldet. Beides muss zusammenkommen: die Zuordnung sagt
                # "wem", ESI sagt "ob ueberhaupt". Ein im Spiel abgebrochener
                # Job faellt aus der Liste und zaehlt damit von selbst nicht
                # mehr (Skizze 2.4 - die Tabelle ist ein Adressbuch, kein
                # Fortschrittsspeicher).
                _belegt_s = {}
                try:
                    _zu_s = store.job_zuordnung_fuer_plan(
                        getattr(self, "_bd_open_plan_id", None))
                    if _zu_s:
                        for _dj in (getattr(self, "_bd_delivered_jobs",
                                            None) or []):
                            _jid_s = _dj.get("job_id")
                            if _jid_s is None or int(_jid_s) not in _zu_s:
                                continue
                            # NUR seit dem Einfrieren (dieselbe Grenze wie
                            # `_frozen_auto_checked`): ein Job aus einem
                            # FRUEHEREN Durchlauf desselben Plans ist kein
                            # Fortschritt dieses Durchlaufs - sonst schrumpfte
                            # die Einkaufsliste nach dem Neu-Einfrieren um
                            # Material, das laengst verbaut ist (Regel 3).
                            _fts_b = self._iso_job_ts(
                                _dj.get("completed_date"))
                            if _fts_b is None or _fts_b < float(
                                    _frz_sched["ts"]):
                                continue
                            _t_b = int(_dj.get("product_type_id") or 0)
                            if _t_b:
                                _belegt_s[_t_b] = (_belegt_s.get(_t_b, 0)
                                                   + int(_dj.get("runs") or 0))
                except Exception as _be:
                    _belegt_s = {}
                    self._log_exception("Belegte Runs", str(_be))
                self._bd_runplan_delivered_sicher = _mwh_sicher(
                    self._bd_runplan_delivered, _plan_runs_s,
                    self._umstrittene_items(
                        self.settings,
                        getattr(self, "_bd_open_plan_id", None)),
                    _belegt_s)
                # EINE KARTE (Stufe C, Abschluss - Nutzer 26.09.2026 "machen
                # okey"): die Anzeige liest ab jetzt DIESELBE sichere Karte
                # wie die Einkaufsliste. Bis hierher durfte sie raten
                # (Befund 21.09.2026) - seit Klick, Eindeutigkeit, Zeitregel
                # und Frage-Dialog bleibt nur noch der Job ungeraten, den
                # wirklich niemand zuordnen kann; der steht als offene Frage
                # in der Leiste statt als gruener Punkt. Zwei Karten hiessen
                # zwei Wahrheiten auf einem Bildschirm ("building 16/40"
                # neben "13'019 fehlen").
                self._bd_runplan_delivered = dict(
                    self._bd_runplan_delivered_sicher)
            except (KeyError, TypeError, ValueError) as _se:
                # Im Zweifel NICHTS abbuchen (Regel 3) - lieber eine zu
                # grosse Einkaufsliste als eine zu kleine.
                self._bd_runplan_delivered_sicher = {}
                self._log_exception("Runplaner: sichere Liefer-Karte", str(_se))
            # OFFENE RUNS FUER "REDISTRIBUTE THE REST" MERKEN (emm1099).
            try:
                self._parallel_rest_merken()
            except Exception as _pr1099:
                self._log_exception("Build in parallel: open runs",
                                    str(_pr1099))
            # NUTZER-ENTSCHEIDUNG (Sitzung 8): "nur ich darf streichen" -
            # Haekchen setzt AUSSCHLIESSLICH der Nutzer (das fruehere
            # Auto-Abhaken ist raus). ESI blendet stattdessen voll gedeckte
            # Items AUS: geliefert + in der Bauschleife laufend >= Plan-Runs
            # ("schon dass es aktiv gebaut wird soll reichen, damit der
            # Bauplan nach und nach kleiner wird"). AUSBLENDEN heisst NICHT
            # loeschen - der eingefrorene Plan bleibt intakt, und je Stufe
            # bleibt eine Zaehl-Zeile sichtbar (Regel 6). Teilweise gedeckte
            # Items bleiben stehen (ihre Rest-Runs waeren sonst unsichtbar).
            # HIER WURDE `_bd_runplan_hidden` BEFUELLT - ERSATZLOS ENTFERNT
            # (Sitzung 14). Es diente allein dem Ausblenden voll gedeckter
            # Positionen, und das ist per Nutzer-Ansage weggefallen
            # ("imprinzip wird nie etwas mehr ausgeblendet nurnoch gedimmt").
            # Die Zusage "laufende Jobs zaehlen zur Deckung, die Bauschleife
            # reicht" (Sitzung 8) gilt UNVERAENDERT weiter - sie steckt jetzt
            # in `_rest_budget` oben, das aus genau denselben Zahlen entsteht
            # (geliefert + laufend, gedeckelt auf die Plan-Runs).
            # Stehengeblieben waere es toter Code, der aussieht, als taete er
            # etwas.
        stt = res["stage_times"]; tot = res["total_seconds"]
        self._bd_last_sched_seconds = tot        # für den Bau-Kalender merken
        # (emm1193) WANN KOENNEN DIE ENDPRODUKTE STARTEN? Alles vor der
        # End-Stufe - die Frist fuer "Auto-distribute invention jobs".
        try:
            self._bd_vor_enden_s = max(
                0.0, float(tot or 0) - float((stt or {}).get("end") or 0))
        except (TypeError, ValueError):
            self._bd_vor_enden_s = 0.0
        # Frisches Ergebnis auch für "Bauplan speichern" merken, damit der
        # Kalender-Nachfüll-Plan sofort dieselben Zuteilungen zeigt wie hier
        # im Runplaner-Tab - nicht erst nach dem nächsten (zeitversetzten)
        # Hintergrund-Recompute, der zu anderen/veralteten Werten führen kann.
        # Gleiche Transformation wie der Hintergrund-Recompute (geteilte
        # Funktion), sonst passen die Feldnamen nicht zur Kalender-Anzeige.
        (self._bd_last_assignments, self._bd_last_waves,
         self._bd_last_stage_times) = self._transform_schedule_result(res, sched_chars)
        react_total = (stt.get("unrefined", 0) + stt.get("reaction_1", 0)
                       + stt.get("reaction_2", 0))
        # Nutzer-Frage "wo steht die Gesamtzeit?": Bau-Durchlauf stand hier,
        # Invention nur im anderen Tab, Kopierzeit NIRGENDS. Jetzt eine Zeile.
        # emm1054: Copying/Invention haengt `_science_kopf_setzen` an - mit
        # der ECHTEN Dauer aus der Slot-Verteilung, die erst `_science_block`
        # (weiter unten) kennt. Vorher: Summe aller Jobs nacheinander.
        self._bd_sched_hdr = hdr
        # (emm1082) Die Gesamtzeit steht erst fest, wenn Copying/Invention
        # bekannt sind (`_science_kopf_setzen`): sie laufen NEBEN allem vor
        # den Endprodukten her und zaehlen nur, wenn sie laenger dauern.
        # Deshalb merkt sich die Kopfzeile ihre TEILE statt eines fertigen
        # Satzes.
        self._bd_sched_teile = {
            "pre": max(0.0, float(tot or 0) - float(stt.get('end', 0) or 0)),
            "end": float(stt.get('end', 0) or 0),
            "react": react_total, "comp": stt.get('component', 0)}
        self._bd_sched_hdr_zusatz = ""
        self._bd_sched_hdr_basis = _txt(
            "Total (rough): {tot}   \u00b7   Reactions {react} \u2192 "
            "Components {comp} \u2192 End product {end}").format(
            tot=self._fmt_dur(tot), react=self._fmt_dur(react_total),
            comp=self._fmt_dur(stt.get('component', 0)),
            end=self._fmt_dur(stt.get('end', 0)))
        # (emm1068) Items, fuer die KEIN angekreuzter Charakter die
        # Pflicht-Skills hat: die Zeile bleibt im Plan (sonst wuerde die
        # Arbeit verschwiegen), die Kopfzeile sagt es.
        self._bd_skill_ohne = list((res or {}).get("skill_ohne") or [])
        if self._bd_skill_ohne:
            self._bd_sched_hdr_zusatz = "   \u00b7   \u26a0 " + _txt(
                "{n} item(s): no ticked character has the required skills "
                "(Tools \u2192 Skills)").format(n=len(self._bd_skill_ohne))
            self._bd_sched_hdr_basis += self._bd_sched_hdr_zusatz
        self._bd_science_dauer = {}
        # setzt auch `_bd_bauzeit_s` (emm955) - seit emm1082 MIT der
        # Wartezeit auf Copying/Invention, sobald der Science-Block sie kennt.
        # VORLAEUFIG, solange der Science-Block dieses Laufs noch kommt
        # (emm1223): sonst stand bis dahin die Zeit OHNE Copying/Invention
        # im Kopf und im gespeicherten Plan.
        # NACHGEBESSERT (emm1229): dieser Lauf hat `_bd_bauzeit_s` oben
        # GELEERT - emm1223 fragte "steht schon eine Bauzeit da?" und bekam
        # im echten Fenster immer Nein (gemessen 03.12.2026 19:01, weiter
        # zwei Messzeilen je Lauf; mein Test hatte den Wert von Hand
        # gesetzt statt den echten Weg zu gehen). Der letzte GUELTIGE Stand
        # DIESES Fensters wird deshalb gemerkt (`_bd_bauzeit_merk`) und
        # hier zurueckgelegt, bis der Science-Block den neuen setzt.
        self._bauzeit_vorlaeufig(plan)
        # WARUM DIESE ZEITEN JETZT STEHENBLEIBEN (emm681). Der Nutzer hat
        # beobachtet, dass sich die Verteilung waehrend des Bauens aendert
        # ("Aber der Plan sollte nicht staendig neu verteilen"). Beim
        # eingefrorenen Plan tut sie das nicht mehr - aber eine
        # Einschraenkung, die er nicht sehen kann, ist fuer ihn nicht von
        # einem Fehler zu unterscheiden (Merksatz aus emm677). Deshalb
        # steht sie hier, wo die Zahlen stehen, die sie stabil haelt.
        # HANDLUNG ZUERST (seine Ansage vom 24.10.2026).
        try:
            if getattr(self, "_bd_bp_stand_fest", False):
                hdr.setToolTip(_txt(
                    "Nothing to do - these times stay put now.\n\n"
                    "The frozen plan keeps the blueprint count it had when "
                    "you froze it, so the same runs stay with the same "
                    "characters while you build. Before, every used-up "
                    "blueprint copy quietly changed the split.\n\n"
                    "Want it recalculated with your blueprints as they are "
                    "today? Press „Load ESI blueprint ownership“ in "
                    "the Blueprints tab. Do NOT unfreeze for this - that "
                    "would also drop the frozen stock the „delivered "
                    "since“ count is based on."))
            else:
                hdr.setToolTip("")
        except Exception:
            pass
        # Der Header zeigt bereits die Gesamtzeiten (Reaktionen → Komponenten →
        # Endprodukt). Die frühere „Zeit je Charakter“-Detailzeile war zu überladen
        # und wurde entfernt. Der Sub-Text ist jetzt für WARNUNGEN reserviert und
        # wird nur dann sichtbar/auffällig, wenn wirklich etwas fehlt.
        # NACH der Liefer-Karte gerechnet, NICHT mehr am Aufbau-Anfang
        # (emm755, Nutzer 29.10.2026 mit Screenshot: die frische
        # emm753-Warnung nannte 17 Positionen "ohne ESI-Beleg" -
        # darunter Fernite Carbide, das laut planer_diagnose desselben
        # Aufbaus 319/319 SICHER GELIEFERT war). Ursache: dieser Block
        # stand am Anfang von `_fill_bauplan_schedule`, waehrend
        # `_bd_runplan_delivered` und die plan-gefilterte Job-Karte
        # erst WEITER UNTEN aus den frischen ESI-Jobs entstehen - der
        # Haken-Stand (und der Nachlauf, der ihn seit emm748 selbst
        # liest) hinkte damit immer einen Aufbau hinterher; direkt
        # nach dem Fensteroeffnen urteilte er ueber eine LEERE Karte
        # und erklaerte jeden alten Haken fuer unbelegt. Zwischen dem
        # alten und diesem Ort liest nichts die vier Werte (gemessen
        # vor dem Verschieben), es aendert sich also nur der Stand
        # der Karten, auf dem sie rechnen: der frische.
        # emm646: Nachlauf-Runs einmal je Aufbau - dieselbe Stelle wie
        # im Materialien-Reiter (`_nachlauf_fuer_plan`).
        _nachlauf_rp, _nachkauf_rp = self._nachlauf_fuer_plan(plan)
        # HAKEN GEGEN ESI (emm650): der Haken ist die BEHAUPTUNG des
        # Nutzers ("hab ich gefahren"), der Punkt der BELEG. Bleibt der
        # Beleg laenger als eine Stunde aus, hat er ingame vermutlich
        # nicht alle Runs gefahren - genau das will er wissen ("Kann es
        # das nicht, ist mein run nicht komplett abgeschlossen und ich
        # habe ingame einen fehler gemacht"). Bisher fiel dieses Signal
        # unter den Tisch.
        _haken_stand = {}
        _haken_offen = {}
        try:
            # WAS DER BESTAND SCHON DECKT (emm664). Nutzer-Frage:
            # "kann MoMa nicht pruefen ob ueber alle Plaene hinweg
            # gesehen genuegend Crystalline Carbonide da ist? oder
            # fehlt wirklich und tatsaechlich 1 Run?" - gute Frage,
            # und die Antwort war: es fehlt nichts. Sein Tooltip sagte
            # "973 abgehakt, ESI sieht 972" - Differenz EINS, bei
            # Millionen Stueck im Hangar. Deshalb zaehlt hier der
            # BESTAND gegen den offenen Bedarf: ist das Erzeugnis da,
            # ist ein fehlender ESI-Beleg folgenlos.
            # DIE RECHNUNG SELBST LIEGT IN `_haken_stand_jetzt` (emm747) -
            # dieselbe Stelle, die jetzt auch die Materialrechnung fragt.
            _haken_stand = self._haken_stand_jetzt(
                plan, gedeckt=self._gedeckte_items(plan))
            # DIE DIFFERENZ IST AUSFUEHRBAR (emm747, Nutzer: "ESI müsste
            # prüfen, hacken lösen und 2 Runs hinschreiben für amber mit
            # kopieren wie wirs kennen"). `_haken_offen` traegt je Item
            # die Runs, die der Haken behauptet und ESI nicht deckt.
            _, _haken_offen = _mwh_haken_wirksam(_haken_stand)
        except Exception as _hk_e:
            self._log_exception("Haken gegen ESI", str(_hk_e))
            _haken_stand = {}
            _haken_offen = {}

        warns = []
        if getattr(self, "_bd_science_data_missing", False):
            warns.append(_txt("\u26a0 Science skill data missing \u2013 press \u201eLoad "
                              "recipes\u201c once (reload SDE), otherwise the manufacturing "
                              "times are too long."))
        if getattr(self, "_bd_react_skill_missing", False):
            warns.append(_txt("\u26a0 Reaction skill not loaded \u2013 press \u201eLoad skills "
                              "\u2192 Job slots\u201c, otherwise the reaction times are too "
                              "long."))
        # ALTE HAKEN OHNE ESI-BELEG HALTEN MATERIAL FEST (emm753,
        # zugesagt in der emm750-Diskussion: "sichtbare Meldung ... dann
        # entscheidest du je Fall"). Seit emm750 gibt ein Hand-Haken in
        # der Reservierung NICHTS mehr frei - die Zutaten einer
        # abgehakten, aber von ESI nie belegten Zeile bleiben diesem Plan
        # reserviert. Beim Verklicker ist das genau richtig (sein Wunsch,
        # woertlich: "verklicke ich mich, wird material freigegeben und
        # andere Pl\u00e4ne nutzen es dann, das w\u00e4re falsch"). Hat er aber
        # WIRKLICH gebaut und nur die Job-Zuordnung fehlt, haelt der Plan
        # Material fest, das laengst verbraucht ist, und andere Plaene
        # schlagen Kaeufe vor. Diese Abwaegung kann nur ER treffen -
        # deshalb steht sie HIER, sichtbar, statt still zu passieren.
        # `_haken_offen` traegt genau die richtigen Items: Zustand
        # "unbestaetigt" = Frist um, ESI deckt nicht, Bestand deckt nicht
        # (emm747/`haken_wirksam`). GEMESSEN an seinen Plaenen (29.10.):
        # 13 solcher Haken, u.a. Particle Accelerator Unit (300 abgehakt,
        # 70 belegt, 262 h alt) und Helium Fuel Block (202/92, 436 h).
        # NUR BEI AKTIVER RESERVIERUNG (emm754, Nutzer 29.10.2026 auf
        # meine Abschlussmeldung: "hangar cleaner 1 ist aber ein alter
        # bereits abgeschlossener Bauplan"). Er hat recht doppelt: meine
        # 13er-Zaehlung nahm abgeschlossene Plaene mit (Hangar Cleaner 1
        # ist done + Schloss aus und reserviert NICHTS), und die Meldung
        # "ihre Zutaten bleiben reserviert" waere bei jedem Plan ohne
        # Schloss eine Falschaussage. Ohne Reservierung sagt der Haken
        # ohne Beleg weiterhin nur, was emm650 laengst an der Zeile
        # anzeigt - dafuer braucht es keine zweite Warnung.
        _warn_res754 = False
        try:
            _pid754 = getattr(self, "_bd_open_plan_id", None)
            if _pid754 is not None:
                for _p754 in (self.settings.get("bau_saved_plans") or []):
                    if _p754.get("id") == _pid754:
                        _warn_res754 = (bool(_p754.get("reserve"))
                                        and not _p754.get("done_manual"))
                        break
        except Exception:
            _warn_res754 = False
        if _haken_offen and _warn_res754:
            _hk_sorted = sorted(_haken_offen.items(), key=lambda x: -x[1])
            _hk_namen = ", ".join(
                self._bp_basisname(_t_w, names.get(_t_w, f"#{_t_w}"))
                for _t_w, _r_w in _hk_sorted[:3])
            if len(_hk_sorted) > 3:
                _hk_namen += " " + _txt("and {n} more").format(
                    n=len(_hk_sorted) - 3)
            warns.append(_txt(
                "\u26a0 {k} ticked position(s) without ESI proof ({items}) "
                "\u2013 their ingredients stay reserved for this plan. "
                "Misclick? Untick the line. Really built? Assign the job "
                "(Job assignments) or finish the plan with \u201eDone\u201c."
            ).format(k=len(_hk_sorted), items=_hk_namen))
        if warns:
            sub.setText("\n".join(warns))
            sub.setStyleSheet(
                f"color:{theme.AMBER}; font-weight:700; font-size:13px; padding:4px 0;")
        else:
            sub.setText("")
            sub.setStyleSheet("")
        sd = {"fuel": t("Fuel"), "unrefined": t("Unrefined reaction"),
              "reaction_1": t("Reaction"), "reaction_2": t("Reaction"),
              "component": t("Component"), "end": t("End product")}
        _cat_short = {
            "intermediate_reactions": "Intermediate", "composite_reactions": "Composite",
            "hybrid_reactions": "Hybrid Poly", "biochemical_reactions": "Biochem",
            "molecular_reactions": "Molecular", "unrefined_reactions": "Unrefined",
            "reactions": _txt("Other"),
            "advanced_components": "Advanced", "capital_components": "Capital",
            "advanced_capital_components": "Adv. Capital", "hybrid_components": "Hybrid",
            "t1_hulls": _txt("T1 hull"), "fuel_blocks": "Fuel Block", "tools": "Tool",
        }
        _catmap_fine = industry.item_category_map() or {}
        # _stage_map_rp wurde schon weiter oben (vor dem jobs-Aufbau) berechnet.

        def _stufe_label(a):
            """Feinere Stufen-Anzeige. Bei Reaktionen wird zus\u00e4tzlich die STUFE
            (1 = geht in weitere Reaktion, 2 = geht in den Bau) gezeigt, konsistent
            mit der Rezept-Struktur \u2013 plus der Materialtyp (Composite etc.), damit
            klar ist, welche \u201eMeine Blueprints\u201c-Checkbox zust\u00e4ndig ist."""
            stage = a["stage"]
            if stage == "end":
                # UEBERSETZT ANZEIGEN (emm1031, Nutzer 24.11.2026): der
                # Schluessel ging roh in die Stage-Spalte - in der englischen
                # Fassung stand dort "Endprodukt".
                # de_scan4: aus - interner SCHLUESSEL (Kategorie/Stufe/Dict), Anzeige uebersetzt woanders
                return self._kategorie_anzeige("Endprodukt")
                # de_scan4: an
            tid = a["tid"]
            is_react = stage.startswith("reaction") or stage == "unrefined"
            info = _catmap_fine.get(tid)
            cat = info[0] if info else None
            meta = info[2] if info else None
            key = self._category_key(tid, _groups.get(tid, ""), is_react, cat, meta)
            fine = _cat_short.get(key)
            base = sd.get(stage, stage)
            if is_react and stage != "unrefined":
                # Die Stufe steht jetzt schon direkt im Stage-Namen (reaction_1/2) -
                # kein erneutes Nachschlagen nötig, das war vorher pro Item einzeln.
                st = 1 if stage == "reaction_1" else 2
                base = f"{base} \u00b7 " + t("stage {n}").format(n=st)
            return f"{base} \u00b7 {fine}" if fine else base
        from PySide6.QtWidgets import QTreeWidgetItem
        from collections import defaultdict as _dd
        import math as _math
        me_pct = float((getattr(self, "_bd_opts", None) or {}).get("me", 0))
        # Nach PHASE gruppieren (nicht nach Charakter) – so steht von oben nach
        # unten exakt die Reihenfolge, in der wirklich gebaut wird: erst ALLE
        # Intermediate-Reaktionen fertig, DANN Composite-Reaktionen (die brauchen
        # die Intermediate-Produkte als Zutat!), DANN Komponenten, DANN
        # Endprodukt. Innerhalb jeder Phase steht, wer was macht.
        by_stage_char = _dd(lambda: _dd(list))
        for a in res["assignments"]:
            by_stage_char[a["stage"]][a["char_id"]].append(a)
        # Überschuss (aus production_plan()) ist eine Eigenschaft des GANZEN
        # Items, nicht pro Charakter - wenn ein Item auf mehrere Charaktere
        # aufgeteilt ist (z.B. Titanium Chromide auf Elrasier UND Peanut
        # Motor), wird der Überschuss proportional zum jeweiligen Runs-Anteil
        # aufgeteilt, statt ihn irreführend bei JEDEM Charakter voll zu zeigen.
        _surplus_all = (plan or {}).get("surplus") or {}
        _runs_by_tid = _dd(float)
        for a in res["assignments"]:
            _runs_by_tid[a["tid"]] += float(a.get("runs", 0) or 0)
        # TEILWEISE GEBAUTE POSITIONEN: REST-RUNS STATT URSPRUNGSZAHL
        # (Sitzung 13, Nutzer-Fund mit Screenshot).
        #
        # VORFALL: eingefrorener Plan vom 28.08., Quantum Microprocessor.
        # Der Runplaner verlangte 7'321 Runs, obwohl der Materialien-Reiter
        # daneben 3'700 im Bestand und nur noch 3'661 fehlend auswies. Zwei
        # Zahlen fuer dieselbe Sache auf EINEM Bildschirm. Nutzer: "erstens
        # habe ich nicht genuegend Materialien dafuer gebaut".
        #
        # URSACHE (Stand Sitzung 13): `_bd_runplan_hidden` blendete nur
        # ALLES-ODER-NICHTS aus (geliefert + laufend >= Plan-Runs). Halb
        # fertige Items blieben mit ihrer URSPRUENGLICHEN Run-Zahl stehen -
        # als haette man noch nichts gemacht. Der Kommentar dort ("Teilweise
        # gedeckte Items bleiben stehen, ihre Rest-Runs waeren sonst
        # unsichtbar") hatte die richtige Sorge, loeste sie aber nur halb:
        # die Zeile blieb, die Zahl war alt.
        # SEIT SITZUNG 14 gibt es das Ausblenden gar nicht mehr (Nutzer-
        # Ansage), `_bd_runplan_hidden` ist ersatzlos weg. Das Rest-Budget
        # unten leistet beides: jede Zeile bleibt stehen UND zeigt ihre
        # aktuelle Zahl.
        #
        # WARUM NICHT DER LAGERBESTAND ABGEZOGEN WIRD: Bestand kann gekauft,
        # gelootet oder fuer einen anderen Plan gedacht sein. Abgezogen wird
        # deshalb NUR, was ESI als abgelieferte oder gerade laufende Jobs
        # DIESES Plans gesehen hat (`_bd_runplan_delivered` +
        # `_bd_active_jobs_map`) - dieselbe Quelle, aus der auch das
        # Ausblenden gespeist wird.
        #
        # REGEL 3 GILT HIER NICHT: "lieber zu viel als zu wenig" ist eine
        # Regel fuers EINKAUFEN (Material uebrig ist harmlos). Sie ist keine
        # Erlaubnis, jemanden 7'321 Runs fahren zu lassen, wenn 3'661 offen
        # sind - dafuer fehlt ihm das Material.
        #
        # Der eingefrorene Plan bleibt UNANGETASTET; nur die Anzeige zeigt
        # den Rest, und die Ursprungszahl steht daneben (Regel 6: nichts
        # verschwindet spurlos).
        from .mw_helpers import fertig_menge as _mwh_fertig
        _rest_budget = {}
        _plan_runs_tid = {}
        for _t_r, _r_r in _runs_by_tid.items():
            _plan_runs_tid[int(_t_r)] = int(_r_r)
        # LAUFENDE JOBS NUR BEIM GESPEICHERTEN PLAN (emm715, Nutzer
        # 25.10.2026, Vagabond FRISCH erstellt: "im runplaner wird schon
        # angezeigt ich haette Fuel Reactions fertig gemacht, und
        # components auch schon, dabei sind all diese Sachen in anderen
        # Bauplaenen reserviert"). Der Kommentar direkt hierueber sagt
        # woertlich "Jobs DIESES Plans" - aber `_bd_active_jobs_map`
        # traegt beim UNGESPEICHERTEN Plan ALLE laufenden Jobs aller
        # Plaene (`_aktive_jobs_filtern` laeuft nur im Einfrier-Zweig).
        # Folge, in werkzeuge/sim_emm715.py nachgestellt: die fremden
        # Jobs fuellten das Erledigt-Budget, die Vorstufen-Regel erklaerte
        # Fuel und Intermediate-Reaktionen zu "kein Verbraucher braucht
        # sie mehr", und zwei Stufen standen als "(Completed)" da, obwohl
        # dieser Plan nie einen Job gestartet hatte - die GEFAEHRLICHE
        # Richtung: wer dem glaubt, baut zu wenig.
        # DIE REGEL kommt aus `delivered_sicher` (Befund 21.09.2026):
        # UMSTRITTENE Items - ein anderer offener Plan baut dasselbe -
        # zaehlen in einer RECHNUNG gar nicht, denn der Job laesst sich
        # nicht zuordnen; lieber zu viel bauen/kaufen als zu wenig. Die
        # Dot-Heuristik (`_job_gehoert_anderem_plan`) taugt hier NICHT:
        # sie schweigt, sobald der eigene Plan das Item auch beansprucht -
        # und ein frischer Plan beansprucht seine Items immer selbst.
        # Startet der Nutzer dagegen Jobs an einem ungespeicherten Plan,
        # dessen Items KEIN anderer Plan baut, zaehlen sie wie bisher
        # (b41: "alles in der Bauschleife" bleibt eine fertige Stufe mit
        # Lauf-Punkt). Beim GESPEICHERTEN Plan ist die Karte ueber die
        # job_zuordnung plan-gefiltert (emm268/emm422) - unveraendert.
        # GESPEICHERT HEISST NOCH NICHT GEFILTERT (emm717, Nutzer
        # 25.10.2026: "gespeichert aber noch nicht gefrohren / reserviert
        # funktioniert also nicht"): die Filterung laeuft nur im Einfrier-
        # Zweig oben (Bedingung: frozen mit plan_snapshot UND ts). Ein
        # gespeicherter, ungefrorener Plan traegt ALLE Jobs auf der Karte -
        # fuer ihn gilt darum dieselbe Umstritten-Regel wie beim frischen
        # Plan. EINE Bedingung fuer alle Leser:
        # `_jobs_karte_plan_gefiltert` (mw_helpers, Regel 9).
        _jobs_zaehlen_715 = self._jobs_karte_plan_gefiltert()
        _umstritten_715 = (set() if _jobs_zaehlen_715
                           else self._umstrittene_items(
                               self.settings,
                               getattr(self, "_bd_open_plan_id", None)))
        for _t_r, _pl_r in _plan_runs_tid.items():
            _fertig = int((getattr(self, "_bd_runplan_delivered", None)
                           or {}).get(_t_r, 0) or 0)
            if _jobs_zaehlen_715 or _t_r not in _umstritten_715:
                _fertig += sum(int(_j.get("runs") or 0) for _j in
                               ((getattr(self, "_bd_active_jobs_map", None) or {})
                                .get(_t_r) or []))
            # nie mehr abziehen als geplant war - sonst wuerde ein Item, von
            # dem man MEHR gebaut hat als der Plan vorsah, negative Runs
            # zeigen.
            _rest_budget[_t_r] = _mwh_fertig(_pl_r, _fertig, 0)
        # VORSTUFEN OHNE OFFENEN VERBRAUCHER (Nutzer 28.09.2026, Phenolic):
        # dieselbe Regel wie im Materialien-Reiter (`_rest_geliefert_jetzt`,
        # dort samt Haken) - der Runplaner zeigt ihre Rest-Runs nicht mehr.
        self._bd_vorstufen_diag = ()
        try:
            _erl_v = dict(_rest_budget)
            for _t_v, _n_v in (self._rest_geliefert_jetzt() or {}).items():
                _erl_v[int(_t_v)] = max(int(_erl_v.get(int(_t_v), 0) or 0), int(_n_v))
            from .mw_helpers import (vorstufen_erledigt as _mwh_vorstufen,
                                     vorstufen_ins_budget as _mwh_vs_budget)
            _vs_schon = set(getattr(self, "_bd_vorstufen_fertig", None) or ())
            _vs_neu = dict(_mwh_vorstufen(_plan_runs_tid, (plan or {}).get("build_mats"),
                                          _erl_v))
            for _t_v in _vs_schon:
                _vs_neu.setdefault(int(_t_v), int(_plan_runs_tid.get(int(_t_v), 0) or 0))
            # fuer planer_diagnose.txt (nur schreiben, nie rechnen)
            self._bd_vorstufen_diag = (dict(_erl_v), dict(_vs_neu),
                                       dict((plan or {}).get("build_mats") or {}))
            _rest_budget = _mwh_vs_budget(_rest_budget, _plan_runs_tid,
                                          (plan or {}).get("build_mats"), _erl_v,
                                          _vs_schon)
            # WER DAS BUDGET ANGEHOBEN HAT, MUSS SPAETER NACHFRAGBAR SEIN
            # (emm521): die Zeile unten soll keinen gruenen ESI-Punkt auf
            # eine Position setzen, zu der es gar keinen Job gibt. Genau
            # diese Items sind es - gemessen, nicht geraten.
            self._bd_vorstufen_budget = (set(_vs_neu)
                                         | {int(_x) for _x in _vs_schon})
        except Exception as _ve:
            self._bd_vorstufen_budget = set()
            self._log_exception("Runplaner: Vorstufen erledigt", str(_ve))
        # BESTAND DECKT RUNS - ANTEILIG (emm514): die Karte hat
        # `_rest_geliefert_jetzt()` im Block eben frisch gesetzt (nur beim
        # gespeicherten, EINGEFRORENEN Plan; Hangar ohne Pipeline, ohne
        # ESI-Verzug, ohne fremde Reservierungen). Sie erhoeht NUR das
        # Erledigt-Budget der Anzeige - die Job-Zuordnung (Signatur,
        # Prioritaet) rechnet weiter mit den Schnappschuss-Runs, sonst
        # matchten Jobs ploetzlich anders.
        for _t_b, _n_b in (getattr(self, "_bd_bestand_runs", None) or {}).items():
            _t_b = int(_t_b)
            if _t_b in _rest_budget:
                _rest_budget[_t_b] = min(
                    int(_plan_runs_tid.get(_t_b, 0) or 0),
                    int(_rest_budget[_t_b] or 0) + int(_n_b or 0))
        # FORTSCHRITTS-DIAGNOSE (26.09.2026, Nutzer: "der Runplaner will
        # trotzdem nochmal 6'718 nachbauen ... genau das passiert die ganze
        # Zeit"): dieselben Zahlen, aus denen das Rest-Budget eben entstand,
        # in planer_diagnose.txt anhaengen - nur schreiben, nie rechnen.
        try:
            self._planer_diagnose_fortschritt(plan, names, _plan_runs_tid,
                                              _rest_budget)
        except Exception as _pdf:
            self._log_exception("Planer-Diagnose Fortschritt", str(_pdf))
        # WAS WAR AUFGEKLAPPT? (Nutzer 24.09.2026: "dann laedt es auch keine
        # Runs".) Es lud sie sehr wohl - der Neuaufbau klappte nur jede
        # Charakterzeile wieder zu, und die Runs stehen darunter. Nach einer
        # Zielzeit-Aenderung baut sich der Baum neu, also war nach jedem Klick
        # alles zu. Hier wird der Stand gemerkt und unten wiederhergestellt.
        # Der Stand liegt am FENSTER (`_bd_sched_klapp`, gepflegt von den
        # Klapp-Signalen) - beim Neuaufbau ist der alte Baum schon leer.
        # Angewandt wird er an EINER Stelle, unten bei `_stage_citems`: dort
        # setzt die Vorgabe "fertige Stufe auf, offene zu" den Zustand
        # ohnehin, ein zweites setExpanded weiter oben wuerde sie nur wieder
        # ueberschrieben bekommen (genau daran ist die erste Fassung
        # gescheitert - gemessen, nicht vermutet).
        _klapp_vorher = dict(getattr(self, "_bd_sched_klapp", None) or {})
        tbl.blockSignals(True)
        tbl.clear()
        cslots = {c["id"]: (c["mfg_slots"], c["reaction_slots"]) for c in sched_chars}
        cmax = {c["id"]: (c.get("mfg_slots_max"), c.get("reaction_slots_max"))
                for c in sched_chars}
        # FREIE Slots vom letzten "Skills laden" - seit Sitzung 11 steuern sie
        # die Planung NICHT mehr (Nutzer: "die besetzten slots sollen ignoriert
        # werden"). Verloren gehen sie trotzdem nicht: sie stehen weiter im
        # Tooltip der Charakter-Zeile, damit man sieht, was gerade laeuft.
        cfree = {c["id"]: tuple(c.get("frei_slots") or ()) for c in sched_chars}
        stage_meta = {
            # OHNE Klammer-Zusaetze: "(Zutaten)" / "(braucht Stufe 1)" haben den
            # Strukturnamen aus der Zeile gedraengt (bei Stufe 2 stand nur noch
            # "R&..."). Die Reihenfolge steht schon in der Nummerierung, und
            # dass eine Stufe auf die vorige wartet, sagt der Tooltip der Zeile.
            # Der BAU-ORT ist die wichtigere Information - er ist die
            # Handlungsanweisung.
            # FUEL ZUERST: die Reaktionen verbrauchen es (Nutzer, Sitzung 8).
            # Vorher stand es bei den Komponenten, also HINTER seinen eigenen
            # Verbrauchern.
            # SYMBOL-NAMEN statt Emoji (Sitzung 16) - gesetzt per setIcon.
            # FARBE NUR, WO SIE ETWAS BEDEUTET (Nutzer 10.10.2026: "es sieht
            # mehr aus wie ein Regenbogen wirrwar"): ALLE Bau-Stufen 1-4 im
            # selben Blau - unterschieden werden sie durch die Nummer, nicht
            # durch die Farbe. Farbig bleiben nur Science (violett, laeuft
            # parallel), Reprocessing (gruen, Material besorgen) und das
            # Endprodukt (amber, das Ziel). ERSETZT den Entscheid aus
            # Sitzung 12 ("eigene Farbe fuer die zweite Reaktions-Stufe").
            "fuel": ("1. " + t("Fuel"), "package", "ms", theme.BLUE),
            # UNREFINED ZUERST (Nutzer 19.09.2026): eigene Stufe vor den
            # Intermediates, dahinter der Reprocessing-Block - erst dann
            # gibt es das Zwischenmaterial. Die Nummern ruecken um eins,
            # sobald die Stufe vorkommt (sonst alles wie bisher).
            "unrefined": ("2. " + t("Unrefined reactions"), "flask", "rs", theme.BLUE),
            "reaction_1": ("2. " + t("Reactions \u2013 Intermediate"),
                          "flask", "rs", theme.BLUE),
            "reaction_2": ("3. " + t("Reactions \u2013 Composite"),
                          "flask", "rs", theme.BLUE),
            "component": ("4. " + t("Components"), "wrench", "ms", theme.BLUE),
            "end": ("5. " + t("End product"), "target", "ms", theme.AMBER)}
        if by_stage_char.get("unrefined"):
            for _sk, _nr in (("reaction_1", 3), ("reaction_2", 4), ("component", 5), ("end", 6)):
                _l, _i, _s, _c = stage_meta[_sk]
                stage_meta[_sk] = (f"{_nr}. " + _l.split(". ", 1)[1], _i, _s, _c)
        # STUFE 0: REPROCESSING (1.0.9, Weg B; Nutzer: "im Runplaner als
        # aller erste Kategorie ganz oben"). Nur, wenn der Plan wirklich Erz
        # statt Mineral kauft - sonst keine Zeile. OPTIK WIE DIE ANDEREN
        # STUFEN (Nutzer 18.09.2026: "dass das Reprocessing mehr aussieht wie
        # das andere"): Stufenkopf mit Farbe und Symbol, Charakterzeile in
        # Cyan, je Erz eine Zeile mit denselben Spalten - Name (Klick
        # kopiert den Erz-Namen), Menge fett, Kopier-Knopf fuer die Menge,
        # Ergebnis in der Stufen-Spalte, Ueberschuss rechts. Haken = reprocesst.
        _rp0 = (plan or {}).get("reprocess") or {}
        _rp0_alle = _rp0.get("schritte") or []
        # Gratis-Erz (Blacklist: bekommt man, kauft man nicht) bleibt aus dem
        # Runplaner draussen (Nutzer 19.09.2026).
        _rp0_erz = [_s for _s in _rp0_alle
                    if _s.get("art") != "unrefined" and not _s.get("gratis")]
        # EINGEFROREN: Charakter mit HEUTIGEN Skills/Implantaten neu waehlen,
        # Mengen bleiben (emm361, `_repro_char_neu_waehlen`).
        if getattr(self, "_bd_frozen", None) and _rp0_erz:
            try:
                _rp0_erz = self._repro_char_neu_waehlen(_rp0_erz, _rp0.get("basis"))
            except Exception as _rce:
                self._log_exception("Runplaner: Reprocessing-Charakter", str(_rce))
        _rp0_unref = [_s for _s in _rp0_alle if _s.get("art") == "unrefined"]

        def _repro_block(_lbl0, _rp0_sch, _kopf_tip, _kopf_rechts=None, _ckey0="repro"):
            """Ein Reprocessing-Block (Kopf, Charakterzeilen, je Erz/Produkt
            eine Zeile) - fuer Stufe 0 (gekauftes Erz) und fuer die Unrefined-
            Schritte nach der Reaktionsstufe (Weg A). Gleiche Optik, gleiche
            Haken-Mechanik."""
            if not _rp0_sch:
                return
            _farbe0 = theme.GREEN
            _basis0 = _rp0.get("basis")
            _item0 = QTreeWidgetItem([
                _lbl0, "", "", "",
                (_kopf_rechts if _kopf_rechts is not None else
                 _txt("Structure base {pct} %").format(pct=f"{float(_basis0) * 100.0:.1f}")
                 if _basis0 else ""), ""])
            _item0.setIcon(0, icons.icon("package", farbe=_farbe0))
            _sf0 = _item0.font(0)
            _sf0.setBold(True); _sf0.setPointSize(_sf0.pointSize() + 2)
            _item0.setFont(0, _sf0)
            _bg0 = QColor(_farbe0); _bg0.setAlpha(38)
            for _c0 in range(5):
                _item0.setBackground(_c0, QBrush(_bg0))
            _item0.setForeground(0, QColor(_farbe0))
            _item0.setForeground(4, QColor(_farbe0))
            _item0.setToolTip(0, _kopf_tip)
            tbl.addTopLevelItem(_item0)
            _by_char0 = {}
            for _st0 in _rp0_sch:
                _by_char0.setdefault(_st0.get("char"), []).append(_st0)
            _hakt_alle0 = getattr(self, "_bd_runplan_checked", None) or set()
            _rp_zeilen0, _rp_erl0 = [], 0      # emm434: Stufen-Abschluss
            try:
                _lage0 = self._erz_bestand_lage() or {}
                _erz_bestand0 = {_k for _k, _v in _lage0.items()
                                 if _v and int(_v[0]) == 0}
            except Exception:
                _lage0 = {}
                _erz_bestand0 = set()
            for _cid0, _steps0 in sorted(_by_char0.items(),
                                         key=lambda kv: (kv[0] is None, kv[0] or 0)):
                _cname0 = cmap.get(_cid0, str(_cid0) if _cid0 is not None else "?")
                _n_bl0 = sum(int(_s.get("portionen") or 0) for _s in _steps0)
                _unref0 = all(_s.get("art") == "unrefined" for _s in _steps0)
                _citem0 = QTreeWidgetItem([
                    _cname0, "",
                    (_txt("{n} units") if _unref0 else _txt("{n} batches")).format(
                        n=f"{_n_bl0:,}".replace(",", "'")),
                    "", "", ""])
                _citem0.setForeground(0, QColor(theme.CYAN))
                _citem0.setToolTip(0, _txt(
                    "Best reprocessing character for these ores (skills x implant) "
                    "\u2013 log in with this one."))
                # HAKEN AM CHARAKTER (Nutzer 19.09.2026: "hinter dem
                # Charakternamen gibt es noch keinen Haken") - wie bei den
                # Stufen: der Haken zieht die Erz-Zeilen darunter mit
                # (_on_sched_check), gesichert unter "char|repro|<cid>".
                _f0c = _citem0.font(0); _f0c.setBold(True); _citem0.setFont(0, _f0c)
                _citem0.setFlags(_citem0.flags() | Qt.ItemIsUserCheckable)
                _ckey_c0 = f"char|{_ckey0}|{_cid0}"
                _citem0.setData(0, Qt.UserRole + 6, _ckey_c0)
                _citem0.setCheckState(0, Qt.Checked if _ckey_c0 in _hakt_alle0
                                      else Qt.Unchecked)
                if _ckey_c0 in _hakt_alle0:
                    for _c0 in range(tbl.columnCount()):
                        _fc0 = _citem0.font(_c0); _fc0.setStrikeOut(True)
                        _citem0.setFont(_c0, _fc0)
                        _citem0.setData(_c0, Qt.UserRole + 5, _citem0.foreground(_c0))
                        _citem0.setForeground(_c0, QColor(theme.GREEN))
                _item0.addChild(_citem0)
                for _st0 in _steps0:
                    _erz_nm0 = str((names or {}).get(_st0.get("erz")) or _st0.get("erz"))
                    _menge0 = int(_st0.get("menge") or 0)
                    _ausg0 = ", ".join(
                        f"{int(_q0):,}".replace(",", "'") + " "
                        + str((names or {}).get(_m0) or _m0)
                        for _m0, _q0 in sorted((_st0.get("deckt") or {}).items()))
                    _ueb0 = ", ".join(
                        "+" + f"{int(_q0):,}".replace(",", "'") + " "
                        + str((names or {}).get(_m0) or _m0)
                        for _m0, _q0 in sorted((_st0.get("ueberschuss") or {}).items()))
                    _row0 = QTreeWidgetItem([
                        _erz_nm0,
                        f"{_menge0:,}".replace(",", "'"),
                        "", "",
                        "\u2192 " + _ausg0 + "  \u00b7  "
                        + f"{float(_st0.get('ausbeute') or 0) * 100.0:.1f} %",
                        _ueb0 or "\u2013"])
                    _row0.setTextAlignment(1, Qt.AlignCenter)
                    _fr0 = _row0.font(1); _fr0.setBold(True); _row0.setFont(1, _fr0)
                    _row0.setForeground(4, QColor(theme.MUTED))
                    if _ueb0:
                        _row0.setForeground(5, QColor(theme.AMBER))
                    _ic0 = self._table_icon(_st0.get("erz"))
                    if _ic0:
                        _row0.setIcon(0, _ic0)
                    # Der Erz-Name haengt an der Zeile (Rechtsklick/Strg+C
                    # kopiert ihn); der Linksklick-Kopierweg ist raus (emm401).
                    _row0.setData(0, ROLLE_KOPIERNAME, _erz_nm0)
                    _row0.setData(0, Qt.UserRole, _st0.get("erz"))
                    if _st0.get("art") == "unrefined":
                        _row0.setToolTip(0, _txt(
                            "{n} units from the reaction stage above. Yield {pct} % "
                            "with this character: 50 % \u00d7 Scrapmetal Processing \u2013 "
                            "structure, rig and ore skills do not apply here.\nTick = "
                            "reprocessed (progress mark only).").format(
                            n=int(_st0.get("menge") or 0),
                            pct=f"{float(_st0.get('ausbeute') or 0) * 100.0:.1f}"))
                    else:
                        _row0.setToolTip(0, _txt(
                            "{n} batches of {p} units. Yield {pct} % with this "
                            "character at this structure.\nTick = reprocessed: from then "
                            "on the minerals must be in stock and the ore no longer "
                            "counts as needed.").format(
                            n=int(_st0.get("portionen") or 0), p=int(_st0.get("portion") or 0),
                            pct=f"{float(_st0.get('ausbeute') or 0) * 100.0:.1f}"))
                    _row0.setToolTip(4, _txt("What the ore yields for this plan; the "
                                             "rest is surplus (right)."))
                    # HAKEN = REPROCESST (Nutzer-Befund 18.09.2026: die
                    # Einkaufsliste kannte weder Erz noch gedeckte Minerale).
                    # Derselbe Mechanismus wie bei den Runs (_on_sched_check,
                    # _bd_runplan_checked, im Plan gesichert); der Schluessel
                    # "repro|<erz>" wird von _restbedarf_jetzt /
                    # _fehlbedarf_jetzt gelesen, sonst von niemandem.
                    _row0.setFlags(_row0.flags() | Qt.ItemIsUserCheckable)
                    _key0 = reprocess.schritt_key(_st0)
                    _row0.setData(0, Qt.UserRole + 6, _key0)
                    _hakt0 = _key0 in _hakt_alle0
                    if not _hakt0 and _key0 in _erz_bestand0:
                        # MINERALE LIEGEN SCHON DA (28.09.2026): gruen und
                        # gesagt, ohne Haken zu setzen (den setzt nur der
                        # Nutzer, Sitzung 8).
                        _row0.setText(4, _row0.text(4) + "  \u00b7  " + _txt(
                            "minerals already in stock \u2713"))
                        for _c0 in range(tbl.columnCount()):
                            _row0.setForeground(_c0, QColor(theme.GREEN))
                        # HANDLUNG ZUERST (emm674): hier ist die Handlung
                        # "nichts tun" - und genau das soll dastehen.
                        _row0.setToolTip(4, _txt(
                            "Nothing to do - you can skip this ore. Every "
                            "mineral it was planned for is already in stock "
                            "for this plan (reprocessed or bought), so it is "
                            "not on the shopping list either."))
                    _teil0 = _lage0.get(_key0)
                    if (not _hakt0 and _key0 not in _erz_bestand0
                            and _teil0 and 0 < int(_teil0[0]) < int(_teil0[1])):
                        # TEILGEDECKT (emm738): ein Teil der Minerale liegt
                        # schon im Lager - nur noch der Rest an Portionen.
                        _row0.setText(4, _row0.text(4) + "  \u00b7  " + _txt(
                            "only {n} of {m} batches still needed \u2013 the "
                            "rest of its minerals is already in stock").format(
                            n=f"{int(_teil0[0]):,}".replace(",", "'"),
                            m=f"{int(_teil0[1]):,}".replace(",", "'")))
                        _row0.setForeground(4, QColor(theme.AMBER))
                        _row0.setToolTip(4, _txt(
                            "Buy and reprocess only this many batches - the "
                            "minerals the other batches would yield are "
                            "already in stock for this plan. The shopping "
                            "list counts only this remainder."))
                    _row0.setCheckState(0, Qt.Checked if _hakt0 else Qt.Unchecked)
                    _rp_zeilen0.append(_row0)
                    if _hakt0 or _key0 in _erz_bestand0:
                        _rp_erl0 += 1
                    if _hakt0:
                        for _c0 in range(tbl.columnCount()):
                            _f0 = _row0.font(_c0); _f0.setStrikeOut(True); _row0.setFont(_c0, _f0)
                            _row0.setData(_c0, Qt.UserRole + 5, _row0.foreground(_c0))
                            _row0.setForeground(_c0, QColor(theme.GREEN))
                    _citem0.addChild(_row0)
                    # KOPIER-KNOPF FUER DIE MENGE (Nutzer: "Zahlen koennen
                    # nicht kopiert werden ... da moechte ich nur draufklicken
                    # koennen") - dieselbe Optik wie die Run-Knoepfe.
                    try:
                        _cw0 = QWidget()
                        _cl0 = QHBoxLayout(_cw0)
                        _cl0.setContentsMargins(0, 3, 0, 3)
                        _cl0.setSpacing(3)
                        _b0 = QPushButton(f"{_menge0:,}".replace(",", "'"))
                        _b0.setCursor(Qt.PointingHandCursor)
                        _b0.setMinimumHeight(24)
                        _b0.setToolTip(_txt("Click copies {r} \u2013 paste it into the "
                                            "quantity field in game (Ctrl+V).").format(
                            r=f"{_menge0:,}".replace(",", "'")))
                        # DIESELBE REGEL WIE BEI DEN BLAUPAUSEN-KNOEPFEN
                        # (emm820, Arbeitsregel 9: eine Ursache, ALLE
                        # Vorkommen). Die Erz-Zeile sagt bei gedecktem
                        # Bestand schon gruen "minerals already in stock"
                        # und im Tooltip "Nothing to do" - der
                        # Kopier-Knopf daneben leuchtete trotzdem amber
                        # weiter und lud zum Abarbeiten ein. Beim
                        # Nutzer-Haken gilt dasselbe.
                        _ged820e = bool(_hakt0 or _key0 in _erz_bestand0)
                        _rand820e = theme.MUTED if _ged820e else theme.AMBER_DIM
                        _text820e = theme.MUTED if _ged820e else theme.AMBER
                        if _ged820e:
                            _b0.setToolTip(_b0.toolTip() + "\n" + _txt(
                                "This line is already covered (delivered or "
                                "in build) - nothing left to copy or start "
                                "here. The run count stays as a record of "
                                "what was planned."))
                        _b0.setStyleSheet(
                            f"QPushButton{{background:{theme.PANEL2}; "
                            f"border:1px solid {_rand820e}; "
                            f"color:{_text820e}; border-radius:{theme.RAD_KLEIN}; "
                            f"padding:0px 10px; font-weight:700;}}"
                            f"QPushButton:hover{{border-color:"
                            f"{theme.AMBER}; background:{theme.PANEL};}}")
                        _b0.clicked.connect(
                            lambda _c=False, _v=_menge0, _n=_erz_nm0:
                            self._copy_runs_value(_v, _n))
                        # DER NAME IST DER KNOPF (emm1304, loest "Copy name"
                        # aus emm1303 vom selben Tag ab - Nutzer: "jeder
                        # Blueprint, ERZ Reaction name soll der Amber knopf
                        # sein"). Amber, solange die Zeile offen ist; grau
                        # (aber weiter klickbar, sein Entscheid 07.12.2026
                        # "Nein, grau lassen"), sobald sie gedeckt oder
                        # abgehakt ist.
                        _row0.setData(0, ROLLE_NAMENSKNOPF,
                                      "grau" if _ged820e else "an")
                        _row0.setToolTip(0, (_row0.toolTip(0) + "\n\n"
                                             if _row0.toolTip(0) else "")
                                         + _txt("Click on the name copies it."))
                        _cl0.addWidget(_b0)
                        _cl0.addStretch()
                        _h0 = self._knopf_hoehe_fest(_cw0)
                        _row0.setSizeHint(2, QSize(0, _h0))
                        _row0.setSizeHint(0, QSize(0, _h0))
                        tbl.setItemWidget(_row0, 2, _cw0)
                    except Exception:
                        pass       # Knoepfe sind Komfort, nie kritisch
                # Charakter ZU, Stufe AUF - wie bei den anderen Stufen
                # (Nutzer 19.09.2026, Screenshot); was der Nutzer selbst
                # geklappt hat, gewinnt (emm400).
                _citem0.setExpanded(bool(_klapp_vorher.get(_ckey_c0, False)))
            # ERLEDIGT OHNE ESI (emm434, Nutzer: "Komprimieren habe ich
            # theoretisch gemacht, aber dafuer gibt es keine ESI-Tracking-
            # Funktion und somit graut es nicht aus"): Reprocessing kennt
            # ESI nicht - erledigt ist die Stufe, wenn JEDE Zeile gehakt ist
            # (oder ihre Minerale schon im Bestand liegen).
            _rp_fertig0 = bool(_rp_zeilen0) and _rp_erl0 == len(_rp_zeilen0)
            if _rp_fertig0:
                self._stufe_abschluss(
                    tbl, _item0, "erledigt",
                    _rp_zeilen0 + [_item0.child(_i)
                                   for _i in range(_item0.childCount())])
            # de_scan5: aus - interner Klapp-Schluessel, nie sichtbar
            _item0.setData(0, Qt.UserRole + 6, "stufe|" + str(_ckey0))
            _item0.setExpanded(bool(_klapp_vorher.get(
                "stufe|" + str(_ckey0), not _rp_fertig0)))
            # de_scan5: an

        _lbl_st0 = "0. " + _txt("Reprocessing")
        if _rp0.get("struct"):
            _lbl_st0 += f"  \u00b7  {_rp0['struct']}"
        _repro_block(_lbl_st0, _rp0_erz, _txt(
            "Buy the compressed ore, reprocess it with the named character at "
            "this structure \u2013 then the minerals are in stock for the stages "
            "below. Ore is reprocessed in batches of 100; the number in the "
            "Runs column is the number of batches."))
        # WEG A: die Unrefined-Produkte entstehen erst in der Reaktionsstufe -
        # ihr Reprocessing-Block steht deshalb DAHINTER, nicht oben.
        _ub_nach = "unrefined" if by_stage_char.get("unrefined") else None

        def _unref_block():
            # Kein Strukturname: der Scrapmetal-Pfad ist ueberall 50 % Basis.
            _repro_block("\u21b3 " + _txt("Reprocessing of unrefined products"),
                         _rp0_unref, _txt(
                "After the reaction: reprocess the unrefined products with the "
                "named character (any station or structure) \u2013 only then is the "
                "intermediate material in stock for the next stage. The returned "
                "input (surplus, right) comes back here as well."),
                _kopf_rechts=_txt("Base 50 % \u00d7 Scrapmetal Processing"),
                _ckey0="urepro")
        if _ub_nach is None:
            _unref_block()
        for stage in ("fuel", "unrefined", "reaction_1", "reaction_2", "component", "end"):
            char_map = by_stage_char.get(stage)
            if not char_map:
                continue
            label, icon, slot_kind, stage_color = stage_meta[stage]
            # WO wird das gebaut? (Nutzer-Wunsch) Ohne den Strukturnamen ist der
            # Runplaner keine Arbeitsanweisung: bei zwei Azbels mit
            # unterschiedlichen Rigs sieht man weder, welche gemeint ist, noch
            # warum die Zeiten sich unterscheiden. Genau daran hat ein ganzer
            # Abend Fehlersuche gehangen. Nur der NAME - keine Prozent-Liste,
            # die die Zeile zumuellt; die Boni stehen weiter im Struktur-Dialog.
            # KORREKTUR Sitzung 9: pro STUFE nachschlagen. Vorher stand hier
            # fuer JEDE Fertigungsstufe die Komponenten-Struktur - "1.
            # Treibstoff", "4. Komponenten" und "5. Endprodukt" zeigten
            # zwangslaeufig denselben Namen, auch wenn die Auto-Wahl fuers
            # Endprodukt eine andere Struktur genommen hatte.
            _stufe_key = {"fuel": "components", "component": "components",
                          "end": "endproduct", "reaction_1": "reaction_1",
                          "unrefined": "reaction_1",
                          "reaction_2": "reaction_2"}.get(stage)
            _stage_struct = (getattr(self, "_bd_stage_structs", {}) or {}).get(
                _stufe_key)
            if _stage_struct is None:
                # Rueckfall auf die alten Sammelvariablen, wenn die Stufen-Karte
                # (noch) fehlt - z.B. bei eingefrorenen Alt-Plaenen.
                _stage_struct = (getattr(self, "_bd_react_struct", None)
                                 if (stage.startswith("reaction") or stage == "unrefined")
                                 else getattr(self, "_bd_mfg_struct", None))
            _sname = (_stage_struct or {}).get("name")
            if _sname:
                label = f"{label}  \u00b7  {_sname}"
            dur = res["stage_times"].get(stage, 0.0)
            stage_item = QTreeWidgetItem([label, "", "",
                                          self._fmt_dur(dur), ""])
            stage_item.setIcon(0, icons.icon(icon, farbe=stage_color))
            # WARUM DIESE STRUKTUR? (Nutzer, Sitzung 8: "theoretisch
            # muesste das Tool fuer ein Capital-Schiff den Bauort auf
            # Capslock aendern.") Die Auto-Wahl vergleicht den RIG-Nutzen
            # fuer genau die Items dieser Stufe. Der Tooltip legt die
            # Rangliste offen - so sieht man sofort, ob eine Struktur
            # gewonnen hat oder ob alle bei 0 % lagen und schlicht die
            # erste genommen wurde.
            try:
                _rang = (getattr(self, "_bd_struct_choice", {}) or {}).get(
                    _stufe_key or stage) or []
                if _rang:
                    _zeilen = "\n".join(
                        f"  {'\u2713' if i == 0 else '\u00b7'} {_n}: "
                        f"{_b:+.1f} % " + _txt("material rig")
                        for i, (_n, _b) in enumerate(_rang))
                    _gleich = (len({b for _, b in _rang}) == 1
                               and len(_rang) > 1)
                    # Die EINORDNUNG der Items dazu - daran haengt alles.
                    # Steht dort "advanced_large_ship" statt "capital_ship",
                    # ist sofort klar, warum das Capital-Rig nicht greift.
                    _dg = (getattr(self, "_bd_struct_diag", {}) or {}).get(
                        _stufe_key or stage) or []
                    _einordnung = ""
                    if _dg:
                        _einordnung = (
                            "\n\n" + t("Classification of the items (group \u2192 "
                                       "rig category):") + "\n"
                            + "\n".join(f"  {_g} \u2192 {', '.join(_d)}"
                                        for _g, _d in _dg))
                    stage_item.setToolTip(
                        0, _txt("Auto-choice by rig benefit for the items of THIS "
                                "stage:\n") + _zeilen
                        + (_txt("\n\nAll level \u2013 no rig fits this item type, so the "
                                "order decides. A capital rig, for instance, does NOT "
                                "affect freighters (they count as Large Ship).")
                           if _gleich else "")
                        + _einordnung)
            except Exception:
                pass
            # SICHTBAR statt versteckt (Nutzer, Sitzung 9: "weiss nicht wo das
            # stehen soll"). Der Tooltip oben ist ein schlechtes
            # Diagnosewerkzeug: man muss die richtige Stelle treffen, und wenn
            # die Daten fehlen, wird er still gar nicht gesetzt - Zeigen auf
            # die Zeile ergibt dann einfach nichts, ohne dass jemand erfaehrt
            # warum. Die Rig-Kategorie gehoert deshalb in die ZEILE.
            try:
                # SCHLUESSEL-FALLE (Nutzer-Screenshot, Sitzung 9: "Rig: keine
                # Einordnung" bei 4 von 5 Stufen): die Diagnose liegt unter den
                # RECHEN-Schluesseln (components/endproduct/...), diese Schleife
                # laeuft aber ueber die ANZEIGE-Schluessel (fuel/component/end).
                # Nur reaction_1/reaction_2 stimmen zufaellig ueberein - genau
                # die eine Stufe, die Daten zeigte. Deshalb hier _stufe_key.
                _dg2 = (getattr(self, "_bd_struct_diag", {}) or {}).get(
                    _stufe_key or stage) or []
                _kat = []
                for _g, _d in _dg2:
                    for _x in _d:
                        if _x not in _kat:
                            _kat.append(_x)
                # BESCHRIFTUNG KORRIGIERT (Nutzer, Sitzung 9: "Dann werden da
                # Rigs frei erfunden"): hier steht die Rig-KATEGORIE der
                # ITEMS dieser Stufe - nicht die verbauten Rigs der Struktur.
                # Mit dem Wort "Rig:" davor las sich das zwangslaeufig wie
                # eine erfundene Rig-Liste. Jetzt "Item-Art:" plus Tooltip,
                # der den Unterschied ausspricht.
                stage_item.setText(
                    4, _txt("Item type: ") + ", ".join(_kat[:3]) if _kat
                    else _txt("Item type: not classified"))
                stage_item.setToolTip(
                    4, _txt("Rig CATEGORY of the items of this stage \u2013 NOT the rigs "
                            "fitted to the structure (those are in the Structures "
                            "tab).\nA material/time rig of the chosen structure only "
                            "applies if it covers this category.\nFull ranking with "
                            "classification: hover over the stage name on the left."))
            except Exception:
                stage_item.setText(4, _txt("Item type: not classified"))
            sf = stage_item.font(0)
            sf.setBold(True); sf.setPointSize(sf.pointSize() + 2)
            stage_item.setFont(0, sf)
            f4 = stage_item.font(3); f4.setBold(True); f4.setPointSize(f4.pointSize() + 1)
            stage_item.setFont(3, f4)
            # Farbiger HINTERGRUND (nicht nur Text) über die ganze Zeile – so sieht
            # die Phase wirklich wie eine Abschnitts-Überschrift aus, statt nur eine
            # andersfarbige Tabellenzeile zu sein ("Excel-Look" vermeiden).
            bg = QColor(stage_color); bg.setAlpha(38)
            for col in range(5):
                stage_item.setBackground(col, QBrush(bg))
            stage_item.setForeground(0, QColor(stage_color))
            stage_item.setForeground(4, QColor(stage_color))
            stage_item.setToolTip(0, _txt("This phase only starts once the previous one is "
                                          "completely finished \u2013 never at the same time."))
            tbl.addTopLevelItem(stage_item)
            # DER REGLER DIESER STUFE (emm1171) - in der Titelzeile, Spalte
            # "Blueprints" (dort steht bei einer Stufe nie etwas). Der Baum
            # wird bei jedem Fuellen neu gebaut, der Regler also auch; er
            # stellt sich aus der gemerkten Stellung wieder ein. Beim ZIEHEN
            # zeigt die Zeile die Zieldauer, verteilt wird beim LOSLASSEN -
            # ein Neuaufbau unter der Maus wuerde den Griff abreissen.
            try:
                self._runplan_regler_bauen(tbl, stage_item, stage)
            except Exception as _e1171:
                self._log_exception("Run planner: slider widget", str(_e1171))
            # ZIELZEIT DIESER STUFE (Nutzer 24.09.2026). Das Feld sitzt in der
            # Runs-Spalte der Stufenzeile - dort steht bei einer Stufe nie
            # etwas, und es steht DIREKT neben der Dauer, die es beeinflusst.
            # Keine eigene Leiste, kein Dialog: die Zeile, die die Zeit zeigt,
            # ist auch die Zeile, an der man sie einstellt.
            # DIE STUFE HAENGT AN DER ZEILE (Rolle 8), nicht am Text: der
            # Kopf heisst je nach Struktur und Nummerierung anders, und die
            # Reprocessing-Bloecke daneben sind gar keine Planer-Stufen.
            # BEWUSST HIER und nicht im Feld-Aufbau: sonst verschwaende mit
            # dem Feld auch die Markierung, und eine Pruefung "genau die
            # Stufenzeilen haben ein Feld" waere tautologisch (die Rotprobe
            # hat genau das gemeldet).
            stage_item.setData(1, Qt.UserRole + 8, str(stage))
            # KLAPP-GEDAECHTNIS AUCH FUER DIE STUFE (emm400, Nutzer: der
            # ESI-Autorefresh "schliesst leider auch alle aufgeklappten job
            # runs wieder"): mit dem Schluessel landet jeder Nutzer-Klapp in
            # `_bd_sched_klapp` (dieselben Signale wie die Charakterzeilen).
            # de_scan5: aus - interner Klapp-Schluessel, nie sichtbar
            stage_item.setData(0, Qt.UserRole + 6, "stufe|" + str(stage))
            # de_scan5: an
            # KEIN ZIELZEIT-FELD MEHR IN DER STUFENZEILE (emm1040, s.
            # `_runplan_ziel_sekunden`).
            _checked_set = getattr(self, "_bd_runplan_checked", None) or set()

            def _apply_struck(titem):
                """Durchgestrichen-Optik manuell anwenden (Signale sind während
                des Baumaufbaus geblockt, also löst setCheckState hier KEIN
                itemChanged/_on_sched_check aus - beim Wiederherstellen eines
                gespeicherten Häkchens sonst nur die Box an, aber kein Strich)."""
                for c in range(tbl.columnCount()):
                    f = titem.font(c); f.setStrikeOut(True); titem.setFont(c, f)
                    if titem.data(c, Qt.UserRole + 5) is None:
                        titem.setData(c, Qt.UserRole + 5, titem.foreground(c))
                    titem.setForeground(c, QColor(theme.GREEN))
            # ZAEHLER FUER DEN STUFEN-ZUSTAND (Nutzer, Sitzung 14). Eine
            # Stufe gilt als fertig, wenn JEDE ihrer Positionen erledigt ist
            # (ESI-belegt oder vom Nutzer abgehakt). Entschieden wird NACH
            # der Charakter-Schleife - vorher kann niemand wissen, ob noch
            # eine offene Position kommt.
            _stage_citems = []
            _stage_items = 0
            _stage_erledigt = 0
            # LAUFENDE POSITIONEN SEPARAT (Nutzer, Sitzung 16): "die blauen
            # Sachen besagen ja, dass etwas im Bau ist. Aber die
            # Ueberkategorie davon zeigt gruen mit Checkhaken. Das ist
            # verwirrend - wenn noch etwas im Bau ist, sollte auch die
            # Kategorie blau sein mit (building) / (im Bau)."
            # Bis hierher zaehlte `_zustand is not None` AUCH "laeuft" als
            # erledigt - eine Stufe mit laufenden Jobs bekam den Haken.
            _stage_laeuft = 0
            _stage_rest1313 = None       # (start, ende) des Jobs, der zuletzt fertig wird
            _rest_benutzt1317 = set()    # job_ids, deren Restzeit schon an einer Zeile steht
            # FERTIG, ABER NOCH NICHT ABGELIEFERT (emm433, Nutzer: "wenn die
            # Vorstufen komplett abgeschlossen sind ... (Bereit zum
            # ausliefern)", danach "(Erledigt)" und alles grau).
            _stage_bereit = 0

            def _wellen(alist, cap):
                """[(Welle, Zuteilungen)] - ganze Kopien (`parts`) eines
                Charakters, die nicht in seine Slots passen, als ZWEITE
                Auflistung desselben Charakters (Nutzer 19.09.2026: "ich kann
                nicht 18 Blueprints laufen lassen ... wenn alle Slots voll
                sind, muss der Charakter zweimal aufgelistet werden, um den
                Rest am naechsten Tag zu bauen"). Ohne `parts` (keine ganzen
                Kopien) bleibt es bei einer Zeile mit dem Wellen-Hinweis."""
                _jobs = sum(max(1, int(a.get("jobs") or 1)) for a in alist)
                if _jobs <= cap or not all(a.get("parts") for a in alist):
                    return [(1, alist)]
                out = []
                welle, frei, akt = 1, cap, []
                for a in alist:
                    _tv = float(a.get("tv") or 0.0)
                    if not _tv and a.get("parts"):
                        _tv = float(a.get("seconds") or 0.0) / max(1, max(a["parts"]))
                    for p in sorted(a["parts"], reverse=True):
                        if frei == 0:
                            out.append((welle, akt))
                            welle, frei, akt = welle + 1, cap, []
                        if akt and akt[-1]["tid"] == a["tid"]:
                            akt[-1]["parts"].append(p)
                            akt[-1]["runs"] += p
                            akt[-1]["jobs"] += 1
                        else:
                            akt.append({**a, "parts": [p], "runs": p, "jobs": 1,
                                        "seconds": p * _tv, "welle": welle})
                        frei -= 1
                if akt:
                    out.append((welle, akt))
                return out
            _eintraege = []
            for cid, alist in char_map.items():
                ms, rs = cslots.get(cid, (1, 1))
                for _welle, _al in _wellen(alist, rs if slot_kind == "rs" else ms):
                    _eintraege.append((cid, _welle, _al))
            # VORAB JE STUFE (Nutzer 29.09.2026, Nonlinear Metamaterials bei
            # Banana UND Peanut Motor, gebaut hatte nur Peanut): laufende
            # Jobs decken ZUERST die Zeile des Charakters, der sie faehrt
            # (`budget_eigene_zuerst`), und nachgetragene Haken bekommt eine
            # Zeile erst, nachdem die wirklich gehakten Zeilen ihre Runs
            # verbraucht haben (`haken_nachtragen`). Vorher nahm sich die
            # erste Zeile der Liste beides - blauer Punkt und fremder Haken.
            from .mw_helpers import (budget_eigene_zuerst as _mwh_eigen,
                                     haken_nachtragen as _mwh_haken,
                                     lauf_jobs_je_zeile as _mwh_laufz1307,
                                     haken_ungedeckt as _mwh_hkung1307)
            _zeilen_b, _zeilen_h = [], []
            _zeilen_j1307 = []
            for _cid_v, _welle_v, _al_v in _eintraege:
                _wsuf_v = f"|w{_welle_v}" if _welle_v > 1 else ""
                _cn_v = cmap.get(_cid_v, str(_cid_v))
                for _a_v in sorted(_al_v, key=lambda x: -x["runs"]):
                    _t_v = int(_a_v["tid"])
                    _zeilen_b.append(((_cid_v, _welle_v, _t_v), _t_v,
                                      int(_a_v["runs"]), _cn_v))
                    # (emm1307) dieselbe Zeile samt ihrer Job-Aufteilung -
                    # fuer die Frage, WELCHE laufenden Jobs sie markieren.
                    _zeilen_j1307.append((
                        (_cid_v, _welle_v, _t_v), _t_v, int(_a_v["runs"]),
                        _cn_v, self._bp_teile(
                            int(_a_v["runs"]), _a_v.get("jobs"),
                            _a_v.get("max_runs"), _a_v.get("parts"))[1]))
                    _zeilen_h.append((f"{stage}|{_cid_v}|{_a_v['tid']}{_wsuf_v}",
                                      f"{stage}|{_t_v}", int(_a_v.get("runs") or 0)))
            _lauf_je_char = {}
            for _t_l, _js_l in (getattr(self, "_bd_active_jobs_map", None) or {}).items():
                for _j_l in (_js_l or []):
                    if _j_l.get("char"):
                        _m_l = _lauf_je_char.setdefault(int(_t_l), {})
                        _m_l[str(_j_l["char"])] = (_m_l.get(str(_j_l["char"]), 0)
                                                   + int(_j_l.get("runs") or 0))
            _tids_v = {z[1] for z in _zeilen_b}
            # JEDER JOB MARKIERT GENAU EINE ZEILE - UND DIESE BEKOMMT DIE
            # DECKUNG (emm1307, s. `lauf_jobs_je_zeile`): erst die Jobs auf
            # die Zeilen verteilen, dann nehmen sich genau diese Zeilen ihre
            # laufenden Runs zuerst. Haken ("DONE per ESI" / "building") und
            # Punkt stehen damit an DERSELBEN Zeile.
            _lauf_zeile1307 = _mwh_laufz1307(
                _zeilen_j1307, getattr(self, "_bd_active_jobs_map", None) or {})
            _gedeckt_v, _rest_neu_v = _mwh_eigen(
                _zeilen_b, {_tb: _rest_budget.get(_tb, 0) for _tb in _tids_v}, _lauf_je_char,
                zuerst={_sk7: sum(int(_j7.get("runs") or 0) for _j7 in _js7)
                        for _sk7, _js7 in _lauf_zeile1307.items()})
            for _t_v in _tids_v:
                _rest_budget[_t_v] = _rest_neu_v.get(_t_v, 0)
            _haken_neu = set(_mwh_haken(_zeilen_h, _checked_set, _rest_erl))
            # (emm1307) Items mit einer abgehakten Zeile, die ESI nicht
            # deckt - dort (und nicht an einer gedeckten Zeile) steht die
            # Haken-Warnung.
            _hk_ungedeckt1307 = _mwh_hkung1307(
                _zeilen_b, [_zh7[0] for _zh7 in _zeilen_h],
                set(_checked_set) | set(_haken_neu), _gedeckt_v)
            for cid, _welle, alist in _eintraege:
                ms, rs = cslots.get(cid, (1, 1))
                cap = rs if slot_kind == "rs" else ms
                # Zweite Auflistung: eigener Schluessel-Zusatz fuer die Haken.
                _wsuf = f"|w{_welle}" if _welle > 1 else ""
                _mx2 = cmax.get(cid, (None, None))
                cap_max = _mx2[1] if slot_kind == "rs" else _mx2[0]
                jobs_sum = sum(a.get("jobs", 1) for a in alist)
                # WORTWAHL (Nutzer, Sitzung 9: "wie kann Banana Motor 11
                # Reaction-Auftraege bekommen? Er hat ingame nur 10 Slots
                # frei"): die Zahl links sind die STARTS (Blaupausen-Jobs)
                # dieser Stufe insgesamt - nicht gleichzeitig laufende Jobs.
                # Ueberzaehlige startet man nach, sobald ein Slot frei wird
                # (2. Welle); der Scheduler stapelt sie zeitlich hinter die
                # laufenden Jobs desselben Slots, die Stufenzeit enthaelt
                # dieses Warten also bereits. Das alte "11/10 gleichzeitig"
                # behauptete dagegen elf PARALLELE Jobs - dieselbe
                # Fehlerklasse wie das "Rig:"-Praefix: die Beschriftung log,
                # die Rechnung nicht.
                if jobs_sum > cap:
                    slot_txt = _txt("{n} starts on {cap} slots \u00b7 rounds").format(
                        n=jobs_sum, cap=cap)
                else:
                    slot_txt = _txt("{n}/{cap} slots").format(n=jobs_sum, cap=cap)
                citem = QTreeWidgetItem([
                    cmap.get(cid, str(cid))
                    + ("  \u00b7  " + _txt("round {n}").format(n=_welle) if _welle > 1 else ""),
                    "", slot_txt, "", ""])
                if _welle > 1:
                    citem.setToolTip(0, _txt(
                        "Second listing of this character: start these copies once "
                        "the first round has freed the slots (e.g. the next day)."))
                # BESETZTE SLOTS: seit Sitzung 11 plant das Tool mit dem
                # MAXIMUM (Nutzer-Entscheid: "die besetzten slots sollen
                # ignoriert werden") - der Plan laeuft ueber Tage, die jetzt
                # laufenden Jobs sind dann laengst fertig. Die Zahl bleibt
                # aber sichtbar, damit niemand raten muss, warum ingame
                # gerade weniger geht als hier steht.
                _fr2 = cfree.get(cid) or ()
                _frei_jetzt = None
                if len(_fr2) == 2:
                    _frei_jetzt = _fr2[1] if slot_kind == "rs" else _fr2[0]
                if _frei_jetzt is not None and cap_max and _frei_jetzt < cap_max:
                    _ts9 = self.settings.get("bau_char_free_ts")
                    try:
                        from datetime import datetime as _dt9
                        _wann9 = (_dt9.fromtimestamp(float(_ts9))
                                  .strftime("%d.%m. %H:%M") if _ts9 else None)
                    except Exception:
                        _wann9 = None
                    citem.setToolTip(2, _txt(
                        "Planning uses {cap} slots (maximum per skills).\nIn game, at "
                        "the last \u201eLoad skills\u201c{when} only {free} of them were "
                        "free \u2013 the rest were busy.\nThis is DELIBERATELY ignored: "
                        "by the time this stage comes up, those jobs are done. "
                        "Previously a character with 0 free slots dropped out of the "
                        "plan entirely and all the work landed on a single one.\nWhen "
                        "opening a build plan the tool refreshes this state "
                        "automatically if it is older than 10 minutes."
                    ).format(cap=cap_max, free=_frei_jetzt,
                             when=(_txt(" on {d}").format(d=_wann9) if _wann9 else "")))
                citem.setForeground(0, QColor(theme.CYAN))  # alle Charaktere gleiche
                                                            # Farbe (Personen-Ebene),
                                                            # unterscheidet sich von
                                                            # den Phasen-Farben oben
                citem.setFlags(citem.flags() | Qt.ItemIsUserCheckable)
                _ckey_char = f"char|{stage}|{cid}{_wsuf}"
                citem.setData(0, Qt.UserRole + 6, _ckey_char)
                if _ckey_char in _checked_set:
                    citem.setCheckState(0, Qt.Checked)
                    _apply_struck(citem)
                else:
                    citem.setCheckState(0, Qt.Unchecked)
                if jobs_sum > cap:
                    citem.setForeground(2, QColor(theme.AMBER))
                    citem.setToolTip(2, _txt(
                        "More starts ({jobs}) than simultaneous slots ({cap}) \u2013 you "
                        "start the surplus ones as soon as a slot frees up (next "
                        "round). The stage time already includes this waiting."
                    ).format(jobs=jobs_sum, cap=cap)
                        + (_txt("\n({cap} = FREE slots at the last \u201eLoad skills\u201c, "
                                "maximum {max} per skills.)").format(cap=cap, max=cap_max)
                           if cap_max and cap < cap_max else ""))
                f0 = citem.font(0); f0.setBold(True); citem.setFont(0, f0)
                # ZUSTAND JE CHARAKTER-ZEILE (Nutzer, Sitzung 14: "dann
                # muessen wir die charaktere auch abhacken"). Sind ALLE
                # Positionen dieses Charakters in dieser Stufe erledigt oder
                # in Bau, soll auch seine Zeile so aussehen - sonst steht
                # ueber lauter gedimmten Punkt-Zeilen ein leeres Kaestchen,
                # das wieder nach Arbeit aussieht.
                _c_items = 0
                _c_zustand = 0
                _c_laeuft = 0
                _c_nachlauf1254 = 0      # Zeilen mit "+n to run" (emm1254)
                _nachlauf_offen1254 = False
                # (emm1164) laengster Job oben, kuerzester unten.
                from .mw_helpers import zeilen_nach_dauer as _znd1164
                for a in _znd1164(alist):
                    njobs = a.get("jobs", 1) or 1
                    R_plan = int(a["runs"])
                    # Vom Rest-Budget dieses Items abknabbern (siehe oben).
                    # Die Zuteilungen eines Items werden in fester Reihenfolge
                    # abgearbeitet, deshalb reicht ein laufender Zaehler - die
                    # Summe ueber alle Zuteilungen bleibt exakt.
                    _tid_a = int(a["tid"])
                    # verteilt VORAB (`budget_eigene_zuerst`, s. oben)
                    R = max(0, R_plan - int(_gedeckt_v.get((cid, _welle, _tid_a), 0)))
                    _weg = R_plan - R
                    # ---- ZUSTAND STATT AUSBLENDEN (Nutzer, Sitzung 14) ------
                    # WIDERRUFT DIE ANSAGE AUS SITZUNG 8 ("die ESI soll
                    # Sachen ausblenden ... damit der Bauplan nach und nach
                    # kleiner wird"). Neue Ansage, woertlich: "imprinzip wird
                    # nie etwas mehr ausgeblendet nurnoch gedimmt und
                    # eingefaerbt und mit punkten versehen. Somit kann ich
                    # immer nachsehen was und wie ich etwas gebaut habe,
                    # weiss aber gleichzeitig okey. ich muss da nicht mehr
                    # ran". Die Zeile bleibt also stehen - samt ihren
                    # Material-Unterzeilen, denn genau die wollte er
                    # nachschlagen koennen ("auch was es mal an materialien
                    # gebraucht hat").
                    #
                    # `_zustand` ist die EINE Wahrheit fuer diese Zeile:
                    #   None     - offen, normales Kaestchen
                    #   "fertig" - ESI hat die Runs geliefert -> gruener Punkt
                    #   "laeuft" - steckt in der Bauschleife -> CYAN_RUN-Punkt
                    #   "bestand" - Bestand des Erzeugnisses deckt sie (emm518)
                    #   "nicht_noetig" - kein Verbraucher mehr offen (emm521)
                    # Gedimmt werden beide erledigten Faelle.
                    _zustand = None
                    if R <= 0:
                        # Rest-Budget dieses Items ist auf: die Runs dieser
                        # Zuteilung sind gedeckt. ANZEIGE mit den PLAN-Runs,
                        # nicht mit der 0 - sonst stuende dort "0 Runs" und
                        # die Zeile waere als Rueckblick wertlos.
                        #
                        # GEDECKT HEISST NICHT GEBAUT: `mw_helpers.
                        # fertig_menge` zaehlt geliefert UND laufend
                        # zusammen. Ein pauschales "fertig" haette hier also
                        # einen gruenen Punkt auf eine Position gesetzt, die
                        # noch in der Bauschleife steckt - eine
                        # Falschaussage. Gefunden von der Rotprobe
                        # (Sitzung 14). Deshalb dieselbe Unterscheidung wie
                        # unten beim ESI-Befund, aus denselben Rohdaten.
                        _gel_r = int((getattr(self, "_bd_runplan_delivered",
                                              None) or {}).get(_tid_a, 0) or 0)
                        # NUR ECHT LAUFENDE JOBS ZAEHLEN (Nutzer-Screenshot,
                        # Sitzung 14: "da steckt aber schon lange nichts mehr
                        # in der Bauschleife"). `_bd_active_jobs_map` enthaelt
                        # ZWEI Sorten: status "active" (laeuft wirklich) und
                        # status "ready" - fertig gebaut, ingame nur noch
                        # nicht abgeholt. ESI meldet fertige Jobs sogar
                        # weiter als "active"; das Tool korrigiert sie ueber
                        # das abgelaufene end_date zu "ready" (s.
                        # esi.job_is_finished). Wer beide zusammenwirft,
                        # setzt den Lauf-Punkt auf laengst gebaute Sachen -
                        # genau das ist passiert.
                        # NUTZER-ENTSCHEID (Sitzung 14): "ready" gilt als
                        # FERTIG - gedimmt, gruener Punkt. Der Output
                        # existiert; dass er noch abgeholt werden muss, sagt
                        # weiterhin das ✅ vor dem Namen samt Tooltip aus dem
                        # bestehenden Zweig weiter unten.
                        _lauf_r = sum(
                            int(_j.get("runs") or 0) for _j in
                            ((getattr(self, "_bd_active_jobs_map", None)
                              or {}).get(_tid_a) or [])
                            if _j.get("status") != "ready")
                        # JOB-ZUORDNUNG (Nutzer, Sitzung 16): laeuft der Job
                        # fuer einen ANDEREN Plan? ESI verraet das nicht -
                        # aber Reservierungen sind plan-zugeordnet, und die
                        # Karte enthaelt auch selbst gebaute Zwischenprodukte.
                        # Reserviert genau ein fremder Plan dieses Item und
                        # dieser nicht, gehoert der Job dorthin - dann hier
                        # KEIN "laeuft" behaupten.
                        if _lauf_r > 0 and self._job_gehoert_anderem_plan(
                                _tid_a, _fremd_res, eigene=_eigene_res):
                            _lauf_r = 0
                        # AUS BESTAND GEDECKT IST NICHT GEBAUT (emm518,
                        # Nutzer 11.10.2026: "oxygen und hydrogen fuel
                        # blocks, habe ich nie gebaut aber dazu gekauft,
                        # warum zeigt ESI gruener Punkt = wurde gebaut?").
                        # emm514 hebt das Erledigt-Budget an, wenn der
                        # Bestand des Erzeugnisses offene Runs deckt - ohne
                        # diesen Zweig fiel die Zeile in "fertig" und trug
                        # den gruenen ESI-Punkt. Es gibt dort aber KEINEN
                        # Job: weder geliefert noch laufend. Eigener
                        # Zustand, eigener (gedaempfter) Punkt, eigener
                        # Tooltip - die Tooltips sagten die Wahrheit schon,
                        # der Punkt log.
                        _best_r = int((getattr(self, "_bd_bestand_runs", None)
                                       or {}).get(_tid_a, 0) or 0)
                        # FERTIG GEBAUT, NUR NICHT ABGEHOLT ("ready") ist
                        # ebenfalls ein ESI-BELEG (Nutzer-Entscheid
                        # Sitzung 14: "ready" gilt als FERTIG, der Output
                        # existiert). Er zaehlt oben nicht als "laeuft" und
                        # steht noch nicht in `_bd_runplan_delivered` -
                        # ohne diese Zahl verloere eine abholbereite Zeile
                        # mit emm521 ihren gruenen Punkt.
                        _fert_r = sum(
                            int(_j.get("runs") or 0) for _j in
                            ((getattr(self, "_bd_active_jobs_map", None)
                              or {}).get(_tid_a) or [])
                            if _j.get("status") == "ready")
                        # KEIN GRUENER PUNKT OHNE JOB (emm521, Nutzer
                        # 11.10.2026: "in einem anderen Bauplan ist jetzt
                        # Oxygen Fuelblock mit gruenem Punkt. ich glaube
                        # aber nicht dass ich das gebaut habe, ansonsten
                        # haette ich ein hacken dran gesetzt").
                        # "fertig" war bis hierher der AUFFANGZWEIG: jede
                        # Deckung ohne Job - vor allem die Vorstufen-Regel
                        # (emm259/262, "alle Verbraucher sind erledigt") -
                        # landete darin und bekam den gruenen ESI-Punkt.
                        # Gruen heisst im ganzen Werkzeug "ESI hat die Runs
                        # geliefert"; ohne gelieferten Job ist das eine
                        # Falschaussage (Fehlerklasse Sitzung 9). Jetzt
                        # fragt jeder Zweig seinen eigenen Beleg ab, und
                        # was keinen hat, heisst "nicht_noetig".
                        # emm645: DIESELBE Regel, nur an EINER pruefbaren
                        # Stelle (`mw_helpers.run_zustand`) - der Punkt ist
                        # die Sicherheit des Nutzers und muss den Umbau des
                        # Runplaners unbeschadet ueberstehen. aa645 pinnt sie.
                        _zustand = _mwh_run_zustand(_gel_r, _lauf_r, _fert_r,
                                                    _best_r, R_plan)
                        R = R_plan
                        # BEREIT ZUM ABLIEFERN (emm433): Jobs dieses Items,
                        # die ESI fertig meldet, aber noch nicht abgeholt.
                        if _zustand != "laeuft" and any(
                                _j.get("status") == "ready" for _j in
                                ((getattr(self, "_bd_active_jobs_map", None)
                                  or {}).get(_tid_a) or [])):
                            _stage_bereit += 1
                    # Aufteilung in Blaupausen-Jobs - MIT Runs-Deckel je Job
                    # (`max_runs` aus schedule_build: BPC-Runs / SDE-Limit),
                    # kein Teil groesser als eine Kopie hergibt (17 -> 10 + 7).
                    # KNOEPFE TRAGEN DEN NACHLAUF GLEICH MIT (emm740, Nutzer
                    # 27.10.2026: "ich will einfach einmal die Amber-Buttons-
                    # Anzahl Runs kopieren und diese bauen und das soll genau
                    # stimmen am Schluss"). Vorher stand der Nachlauf nur als
                    # "+n to run" NEBEN einer offenen Zeile - wer die Knoepfe
                    # kopierte, baute ihn nicht mit und musste ihn im Kopf
                    # addieren. Jetzt: die EINE Marker-Zeile des Items (gleiche
                    # Wahl wie der Marker selbst: die erste, `_nl_gezeigt`)
                    # rechnet ihn in die Aufteilung ein, solange sie noch
                    # offene eigene Runs hat; die Zeit je Zeile folgt aus den
                    # Teilen automatisch. Erledigte Zeilen behalten den
                    # "add {n} runs"-Weg von emm690.
                    _nl_knopf740 = 0
                    if R > 0 and _tid_a not in _nl_gezeigt:
                        _nl_knopf740 = int((_nachlauf_rp or {})
                                           .get(_tid_a, 0) or 0)
                    njobs, parts = self._bp_teile(R + _nl_knopf740, njobs,
                                                  a.get("max_runs"),
                                                  a.get("parts"))
                    # ZEIT FUER DIE RESTLICHEN RUNS, NICHT FUER DIE
                    # URSPRUENGLICHEN (emm664, Nutzer 24.10.2026: "der
                    # runplaner ist nicht dynamisch genug, die Zeitangabe
                    # scheint sich nicht anzupassen, 1 run Crystalline
                    # wuerde niemals 4D52h dauern" - er hat recht, bei
                    # einem einzigen Run stand die Dauer der ganzen
                    # urspruenglichen Zeile).
                    # `a["seconds"]` ist die Wanduhr-Zeit, die
                    # `schedule_build` fuer die GEPLANTE Run-Zahl gelegt
                    # hat. Sinkt R durch ESI-Fortschritt oder Haken, muss
                    # sie mitsinken, sonst behauptet die Zeile eine
                    # Wartezeit, die es nicht mehr gibt - und der
                    # Stufen-Gesamtwert oben stimmt auch nicht.
                    # GERECHNET WIRD UEBER DIE ZEIT JE RUN und den
                    # LAENGSTEN Teil-Job: die Jobs laufen parallel, also
                    # bestimmt der groesste die Wanduhr. Derselbe Weg wie
                    # in der Wellen-Aufteilung weiter oben (`_tv`).
                    _tv_z = float(a.get("tv") or 0.0)
                    if not _tv_z and a.get("parts"):
                        try:
                            _tv_z = (float(a.get("seconds") or 0.0)
                                     / max(1, max(a["parts"])))
                        except (TypeError, ValueError):
                            _tv_z = 0.0
                    # DIE LUECKE VON emm664 (emm683). Nutzer 24.10.2026:
                    # "hypersynaptic fibers 1 Run dauert nicht 2d17h
                    # unvorstellbar diese lange Zeit fuer nur 1 run / Sylramic
                    # fibers ebenso (da steht 1 Run dauert 5D 6h)". Er hat
                    # wieder recht, und emm664 hat es nur zur HAELFTE
                    # behoben: `tv` und `parts` setzt `schedule_build` NUR
                    # fuer Items mit Runs-Deckel (`_rcap_for(tid)`). Seine
                    # Reaktionen haben keinen - in seiner Planer-Diagnose
                    # ist die Spalte TEILE bei JEDER Reaktionszeile leer.
                    # Fuer sie blieb `_tv_z` null, und die Zeile fiel auf
                    # `a["seconds"]` zurueck: die Dauer der URSPRUENGLICHEN
                    # Run-Zahl. Bei Sylramic Fibers stand damit an einer
                    # Zeile mit EINEM offenen Run die Zeit fuer 319.
                    # Dass es ihm nur bei Reaktionen auffiel, ist kein
                    # Zufall, sondern genau die Trennlinie.
                    # DRITTER RUECKFALL, dieselbe Rechnung: Sekunden je Run
                    # aus der Wanduhr-Zeit der GEPLANTEN Runs. Ohne
                    # Teil-Jobs ist die Zeile ein Job ueber R Runs.
                    # ... UND `seconds` IST DIE WANDUHR, NICHT DIE SUMME
                    # (emm688, Nutzer 25.10.2026: "ausserdem dauern 187
                    # runs Tungsten Carbide wiedermal nicht nur 10h").
                    # Er hat recht - und emm683 war daran schuld.
                    # `a["seconds"]` ist die Zeit, die der CHARAKTER fuer
                    # seine Zuteilung braucht, mit allen parallelen Jobs
                    # schon eingerechnet. `seconds / runs` ist deshalb
                    # NICHT die Zeit je Run, sondern die Zeit je Run
                    # GETEILT DURCH DIE PARALLELITAET. Mit `max(parts)`
                    # multipliziert kam genau um den Faktor `jobs` zu
                    # wenig heraus.
                    # NACHGERECHNET an seiner Planer-Diagnose vom
                    # 25.10.2026, 08:18 - die alte Formel trifft alle
                    # drei Anzeigen auf die Minute:
                    #   Tungsten Carbide  480 zugeteilt, 5 Jobs -> 10h 40m
                    #                     statt 2 T 5 h 21 m (Faktor 5)
                    #   Terahertz Lezflow 480 zugeteilt, 5 Jobs -> 1 T 2 h
                    #                     statt 5 T 14 h 47 m (Faktor 5)
                    #   Terahertz Getflow 192 zugeteilt, 2 Jobs -> 2 T 19 h
                    #                     statt 5 T 14 h 47 m (Faktor 2)
                    # `runs / jobs` ist die Run-Zahl des LAENGSTEN Jobs,
                    # also ist `seconds * jobs / runs` die echte Zeit je
                    # Run. Der mit `tv` versorgte Fall (Items mit
                    # Runs-Deckel) bleibt unangetastet.
                    if not _tv_z:
                        try:
                            _r_pl_z = int(a.get("runs") or 0)
                            _j_pl_z = max(1, int(a.get("jobs") or 1))
                            if _r_pl_z > 0:
                                _tv_z = (float(a.get("seconds") or 0.0)
                                         * _j_pl_z / _r_pl_z)
                        except (TypeError, ValueError):
                            _tv_z = 0.0
                    if _tv_z and parts:
                        _sek_z = int(max(parts) * _tv_z)
                    elif _tv_z:
                        _sek_z = int(R * _tv_z)
                    else:
                        _sek_z = int(a.get("seconds", 0) or 0)
                    # Klare, schnell lesbare Blaupausen-Angabe: wie viele BPs muss
                    # ich diesem Char geben und mit wie vielen Runs je BP. Bei
                    # ungleichen Runs die Gruppen zeigen, z. B. "5×42 / 1×43 Runs".
                    if njobs == 1:
                        bp_txt = f"1 Blueprint \u00b7 {R} Runs"
                    else:
                        from collections import Counter as _Cnt
                        cnt = _Cnt(parts)
                        # nach Run-Zahl absteigend gruppieren
                        grp = " / ".join(f"{n}\u00d7{runs}"
                                         for runs, n in sorted(cnt.items(), reverse=True))
                        bp_txt = f"{njobs} Blueprints \u00b7 {grp} Runs"
                    # KEIN ZWEITER WEG ZUM ZUSTAND (Rotprobe-Fund,
                    # Sitzung 14): hier stand ein zweiter Block, der den
                    # Zustand nochmals aus `_bd_runplan_hidden` bestimmte.
                    # Er war VOLLSTAENDIG REDUNDANT - `_rest_budget` oben
                    # entsteht aus genau denselben Zahlen (geliefert +
                    # laufend, gedeckelt auf die Plan-Runs des Items). Ist
                    # `_bd_runplan_hidden[tid]` gesetzt, ist das Budget also
                    # zwangslaeufig voll und jede Zuteilung landet bei R <= 0.
                    # Aufgefallen ist es, weil eine Mutation den Block
                    # abklemmte und KEINE einzige Pruefung rot wurde: er
                    # aenderte nichts mehr. Zwei Stellen mit derselben
                    # Meinung sind zwei Wahrheiten, die auseinanderlaufen
                    # koennen - deshalb bleibt nur der Weg ueber das
                    # Rest-Budget.
                    _tid_total_runs = _runs_by_tid.get(a["tid"], 0) or 0
                    _surp_total = _surplus_all.get(a["tid"], 0) or 0
                    _surp_here = (round(_surp_total * (a["runs"] / _tid_total_runs))
                                 if _surp_total and _tid_total_runs else 0)
                    iit = QTreeWidgetItem([a["name"], f"{R:,}".replace(",", "'"),
                                           bp_txt, self._fmt_dur(_sek_z),
                                           _stufe_label(a),
                                           (f"+{_surp_here:,}".replace(",", "'")
                                            if _surp_here else "\u2013")])
                    iit.setTextAlignment(1, Qt.AlignCenter)   # Runs mittig
                    # TEILGESTARTETE ZEILE SAGT ES (emm756, Nutzer
                    # 29.10.2026, nach zweimaligem Raetseln ueber seine
                    # Electrolytic Capacitor Units - 1'376 von 1'400
                    # gestartet, die Zeile schrumpfte still auf 24:
                    # "warum gibts keinen Blauen Dot" und "trotzdem hat
                    # es nicht alle runs genommen", Antwort auf mein
                    # Angebot: "ja"). Hat das Item laufende Runs UND die
                    # Zeile noch offene, steht die Lauf-Zahl daneben -
                    # einmal je Item, an der ersten Zeile mit Rest
                    # (ITEM-Gesamtzahl, Lehre aus emm654).
                    if R > 0 and _tid_a not in _lauf_gezeigt:
                        _lauf_z756 = sum(
                            int(_j.get("runs") or 0) for _j in
                            ((getattr(self, "_bd_active_jobs_map", None)
                              or {}).get(_tid_a) or [])
                            if _j.get("status") != "ready")
                        if _lauf_z756 > 0:
                            _lauf_gezeigt.add(_tid_a)
                            iit.setText(1, _txt("{r} \u00b7 {n} running").format(
                                r=f"{R:,}".replace(",", "'"),
                                n=f"{_lauf_z756:,}".replace(",", "'")))
                            iit.setToolTip(1, _txt(
                                "{n} run(s) of this item are in build right "
                                "now (tracked via ESI) \u2013 only the {r} "
                                "shown here are still open. The blue dot "
                                "appears when nothing of the line is open "
                                "any more.").format(
                                    n=f"{_lauf_z756:,}".replace(",", "'"),
                                    r=f"{R:,}".replace(",", "'")))
                    # HAKEN OHNE BELEG (emm650): deutlich sichtbar, denn
                    # es ist ein Hinweis auf einen Fehler IM SPIEL, nicht
                    # im Werkzeug - je frueher er es sieht, desto
                    # billiger. ANGEBRACHT WIRD ER ERST WEITER UNTEN, bei
                    # `_apply_struck` - s. emm654. Hier steht nur die
                    # Entscheidung, damit sie neben den uebrigen
                    # Zeilen-Zusaetzen nachvollziehbar bleibt.
                    _hs = (_haken_stand or {}).get(_tid_a)
                    _warn_haken = bool(_hs and _hs[0] == "unbestaetigt")
                    # NICHT AN EINER ZEILE, DIE ESI GERADE DECKT (emm1307,
                    # s. `haken_ungedeckt`): gruener Punkt und "ESI does not
                    # confirm this" auf derselben Zeile widersprechen sich.
                    # Die Warnung wandert an die abgehakte Zeile, der die
                    # Deckung fehlt; gibt es keine, bleibt sie hier.
                    if (_warn_haken and _weg >= R_plan
                            and _tid_a in _hk_ungedeckt1307):
                        _warn_haken = False
                    # NACHLAUF-RUN (emm646): die geplanten Runs sind
                    # aufgebraucht, die naechste Stufe braucht aber mehr.
                    # ABSICHTLICH an derselben Zeile und in derselben Stufe
                    # (Nutzer-Wunsch: kein zweiter Reiter, nichts suchen) -
                    # nur farblich abgesetzt, damit man sieht, DASS sich
                    # etwas geaendert hat, und der Tooltip sagt warum.
                    _nl_rp = int((_nachlauf_rp or {}).get(_tid_a, 0) or 0)
                    # Merker fuer emm690 weiter unten: NUR die Zeile, die
                    # den Marker wirklich traegt, stellt ihre Spalten um.
                    _nl_marker_zeile = False
                    # Dasselbe fuer die offene Haken-Differenz (emm747):
                    # sie wird im Haken-Zweig weiter unten gesetzt und
                    # teilt sich den Knopf-Umbau mit dem Nachlauf - sonst
                    # stuende die Zahl am Namen, waehrend die Spalten
                    # weiter die laengst gebauten Runs beschreiben (genau
                    # der Fehler, den emm690 fuer den Nachlauf behoben hat).
                    _hk_off_zeile = 0
                    if _nl_rp and _tid_a not in _nl_gezeigt:
                        _nl_gezeigt.add(_tid_a)
                        _nl_marker_zeile = True
                        iit.setText(0, iit.text(0) + "  \u00b7  "
                                    + _txt("+{n} to run").format(n=_nl_rp)
                                    + (" " + _txt("(already in the copy "
                                                  "buttons)")
                                       if _nl_knopf740 > 0 else ""))
                        iit.setForeground(0, QColor(theme.AMBER))
                        # HANDLUNG ZUERST (emm674): die Aufforderung stand
                        # im dritten Satz.
                        iit.setToolTip(0, _txt(
                            "Start {n} more run(s) of this item. All planned "
                            "runs are done, but the next stage has used up "
                            "the output and needs more. The frozen plan "
                            "itself stays unchanged - this is only what you "
                            "still have to do.").format(n=_nl_rp))
                    # WARTET AUF (emm648): die Zeile sieht startbereit
                    # aus, aber eine Zutat steckt noch im Ofen. Nutzer
                    # 24.10.2026: "warum kann ich dann keine Components
                    # bauen weil mir ingame sylramic Fibers fehlt?" -
                    # Antwort: 4'236'000 davon liefen in Reaktionen bis
                    # zum 27.10. Ihm fehlte kein Material, ihm fehlte
                    # diese Zeile.
                    # SCHLUESSEL DER ZEILE - HIER, NICHT ERST UNTEN (emm682).
                    # Nutzer 24.10.2026 mit Bildschirmfoto: "waiting for
                    # Meldung da aber auf etwas was schon fertig gebaut
                    # ist". Seine Fermionic-Condensates-Zeile trug Haken
                    # UND gruenen Punkt UND "wartet auf Fluxed
                    # Condensates". Grund: der Haken wurde erst rund 120
                    # Zeilen WEITER UNTEN gesetzt (`_ckey_item in
                    # _checked_set`) - der Startblocker oben wusste noch
                    # nicht, dass die Zeile laengst erledigt ist. Eine
                    # Aufforderung zu warten auf einer Zeile, die er schon
                    # abgearbeitet hat, ist schlimmer als keine: sie laesst
                    # ihn an seiner eigenen Arbeit zweifeln.
                    # EIN Schluessel, EINE Stelle (Regel 9) - weiter unten
                    # wird genau dieser weiterverwendet, nicht neu gebaut.
                    _ckey_item = f"{stage}|{cid}|{a['tid']}{_wsuf}"
                    _schon_erledigt = (_ckey_item in _checked_set
                                       or _ckey_item in _haken_neu)
                    # Die Nachlauf-Spalten (emm689) standen frueher HIER -
                    # und damit doppelt falsch. Sie stehen jetzt hinter dem
                    # Haken-Block (emm690, Begruendung dort): dort erst ist
                    # durchgestrichen, was durchgestrichen wird.
                    if R > 0 and not _schon_erledigt:
                        # DIE RUNS DER KNOEPFE, NICHT NUR DIE DES PLANS
                        # (emm1205). Seit emm740 stehen die Nachlauf-Runs IN
                        # den Kopier-Knoepfen (`R + _nl_knopf740`); der
                        # Blocker pruefte weiter nur R. NACHGESTELLT mit den
                        # Zahlen vom 02.12.2026 (Fernite Carbide: 12 Plan-Runs
                        # offen + 7 Nachlauf = Knopf 19, Fernite Alloy 1'298
                        # im Hangar): fuer 12 Runs reicht es (1'176) - kein
                        # Hinweis; der Job mit 19 Runs brauchte 1'850 und
                        # startete nicht.
                        _R_knopf1205 = R + _nl_knopf740
                        _bl = self._startblocker_fuer_zeile(plan, _tid_a,
                                                            _R_knopf1205)
                        if _bl:
                            _b0 = max(_bl, key=lambda x: x["braucht"] - x["da"])
                            _bis = ""
                            for _j_b in ((getattr(self, "_bd_active_jobs_map",
                                                  None) or {}).get(_b0["tid"])
                                         or []):
                                _e_b = self._iso_job_ts(_j_b.get("end_date"))
                                if _e_b:
                                    import time as _tm_b
                                    _bis = max(_bis, _tm_b.strftime(
                                        "%d.%m.", _tm_b.localtime(_e_b)))
                            _nm_b = names.get(_b0["tid"], f"#{_b0['tid']}")
                            # IN SPALTE 0, NICHT 4 (emm675, Nutzer
                            # 24.10.2026: "muesste bei diesen reactions
                            # jetzt nicht stehen: warten auf ... Rolled
                            # Tungsten Alloy"). Der Hinweis WAR da - nur
                            # haengte er hinten an Spalte 4 (STAGE), also
                            # hinter "Reaction - stage 2 - Composite", und
                            # die Spalte ist in seinem Fenster
                            # abgeschnitten. Der wichtigste
                            # Handlungshinweis der Zeile stand damit
                            # ausserhalb des sichtbaren Bereichs.
                            # Alle anderen Marker ("+n to run", "ESI
                            # bestaetigt das nicht") stehen in Spalte 0
                            # beim Namen - dieser gehoert genauso dorthin.
                            # SPALTE 4, ABER VORNE (emm675). Zuerst stand
                            # der Hinweis HINTEN an Spalte 4, also hinter
                            # "Reaction - stage 2 - Composite" - und damit
                            # in einem abgeschnittenen Fenster unsichtbar.
                            # Dann habe ich ihn nach Spalte 0 geschoben:
                            # falsch, denn Spalte 0 ist der NAME, ueber den
                            # die Oberflaechen-Tests (b26, b41 und 56
                            # weitere) ihre Zeilen finden - und ueber den
                            # auch der Nutzer die Zeile wiedererkennt. Ein
                            # Hinweis darf einen Bezeichner nicht
                            # veraendern.
                            # RICHTIG: dieselbe Spalte, aber VORANGESTELLT.
                            # Dann steht er auch dann noch im Bild, wenn
                            # rechts abgeschnitten wird.
                            _warte_txt = (_txt("waiting for {w} (until {d})")
                                          .format(w=_nm_b, d=_bis) if _bis
                                          else _txt("waiting for {w}")
                                          .format(w=_nm_b))
                            # WEDER SPALTE 0 NOCH VORNE IN SPALTE 4 (emm675,
                            # zwei Fehlversuche, beide von den Tests
                            # gefangen):
                            #   * Spalte 0 ist der NAME - b26/b41 und 56
                            #     weitere finden ihre Zeilen darueber, und
                            #     der Nutzer erkennt die Zeile daran. Ein
                            #     Hinweis darf keinen Bezeichner aendern.
                            #   * Spalte 4 VORNE bricht b7w, das auf dem
                            #     Stufen-Praefix aufsetzt (`z[4].startswith`).
                            # Also: Text wie bisher HINTEN an Spalte 4 -
                            # aber der NAME wird bernsteinfarben und
                            # bekommt denselben Tooltip. Die Faerbung
                            # aendert keinen Text, faellt aber sofort auf,
                            # auch wenn Spalte 4 abgeschnitten ist.
                            iit.setText(4, iit.text(4) + "  \u00b7  \u23f8 "
                                        + _warte_txt)
                            iit.setForeground(4, QColor(theme.AMBER))
                            iit.setForeground(0, QColor(theme.AMBER))
                            # HANDLUNG ZUERST (emm674): er soll WARTEN oder
                            # die Zutat nachziehen - das gehoert nach vorn,
                            # nicht der Befund.
                            _tip_warte = _txt(
                                "Wait for {w} or make more of it first - this "
                                "row needs {n} and only {d} are in the "
                                "hangar. Running jobs do not count here: "
                                "their output is not in the hangar yet.").format(
                                    w=_nm_b,
                                    n=f"{int(_b0['braucht']):,}".replace(",", "'"),
                                    d=f"{int(_b0['da']):,}".replace(",", "'"))
                            iit.setToolTip(4, _tip_warte)
                            # SPALTE 0 BLEIBT UNANGETASTET (emm675, dritter
                            # Fehlversuch): ein `if not toolTip(0)` hier
                            # belegt den Platz, den eine spaetere, genauere
                            # Erklaerung braucht - b41 erwartet dort "does
                            # not need these runs any more". Wer sich in
                            # eine Warteschlange draengelt, verdraengt
                            # etwas Besseres. Der Hinweis steht in Spalte 4,
                            # die Faerbung in Spalte 0 macht darauf
                            # aufmerksam - das reicht.
                    if _weg:
                        # NICHTS VERSCHWINDET SPURLOS: die Zeile zeigt den
                        # REST, der Tooltip nennt Plan und bereits Gebautes.
                        iit.setForeground(1, QColor(theme.CYAN))
                        _tip_weg = _txt("{rest} of {plan} runs still open \u2013 {done} "
                                 "already delivered or currently building "
                                 "(seen via ESI). The frozen plan itself stays "
                                 "unchanged.").format(
                                     rest=f"{R:,}".replace(",", "'"),
                                     plan=f"{R_plan:,}".replace(",", "'"),
                                     done=f"{_weg:,}".replace(",", "'"))
                        # EHRLICH SAGEN, WAS DAVON BESTAND IST (emm514):
                        # "seen via ESI" allein waere fuer zugekaufte Stuecke
                        # eine Falschaussage.
                        _best_n = int((getattr(self, "_bd_bestand_runs", None)
                                       or {}).get(_tid_a, 0) or 0)
                        if _best_n:
                            _tip_weg += "\n" + _txt(
                                "{n} run(s) of it are covered by stock of the "
                                "product itself (e.g. bought in) \u2013 nothing "
                                "needs to be built for them.").format(n=_best_n)
                            # SICHTBAR, NICHT NUR IM TOOLTIP (emm758,
                            # Entscheid nach dem 24er-ECU-Fall vom
                            # 29.10.2026, emm756): die Bestandsdeckung ist
                            # eine MOMENTAUFNAHME eines geteilten Hangars -
                            # fliessen die Stuecke ab, tauchen die Runs
                            # wieder auf ("trotzdem hat es nicht alle runs
                            # genommen"). Das Verhalten bleibt (sein
                            # Fuel-Block-Fall emm514 haengt daran), aber die
                            # Zahl steht jetzt AN der Zeile, damit er beim
                            # Kopieren informiert entscheidet. ANGEHAENGT an
                            # den bestehenden Spaltentext, nicht ersetzt -
                            # emm756 schreibt dort evtl. schon die Lauf-Zahl.
                            iit.setText(1, iit.text(1) + _txt(
                                " \u00b7 {n} from stock").format(
                                    n=f"{_best_n:,}".replace(",", "'")))
                        iit.setToolTip(1, _tip_weg)
                    iit.setTextAlignment(3, Qt.AlignRight | Qt.AlignVCenter)  # Zeit rechts
                    iit.setTextAlignment(5, Qt.AlignCenter)
                    if _surp_here:
                        iit.setForeground(5, QColor(theme.AMBER))
                        iit.setToolTip(5, _txt(
                            "{n} units surplus in total for this item (reaction batch "
                            "size) - split here proportionally by runs."
                        ).format(n=int(round(_surp_total))))
                    iit.setFlags(iit.flags() | Qt.ItemIsUserCheckable)
                    # `_ckey_item` steht schon oben (emm682) - dort muss der
                    # Startblocker wissen, ob die Zeile erledigt ist. Zweimal
                    # denselben Schluessel zu bauen waeren zwei Wahrheiten,
                    # die auseinanderlaufen koennen.
                    iit.setData(0, Qt.UserRole + 6, _ckey_item)
                    # HAND-HAEKCHEN FUER DIE EINKAUFSLISTE MERKEN (Sitzung 16,
                    # Nutzer: "die Einkaufsliste zeigt absurd viele
                    # Materialien ... die ich schon hergebaut habe").
                    # `_bd_runplan_delivered` traegt NUR ESI-gelieferte Runs.
                    # Wer von Hand abhakt (weil ESI den Job nicht mehr sieht
                    # oder er ausserhalb lief), galt fuer den Restbedarf
                    # weiter als OFFEN - und das Material stand wieder auf
                    # der Liste. Diese Zuordnung Schluessel -> (Item, Runs)
                    # macht die Haken fuer `_restbedarf_jetzt` lesbar.
                    self._bd_runplan_runs_by_key[_ckey_item] = (
                        int(a["tid"]), int(a.get("runs") or 0))
                    # HAKEN UEBERLEBEN EINE UMVERTEILUNG (Nutzer 24.09.2026):
                    # kennt der Plan noch offene "erledigte Runs" dieses
                    # Items, bekommt diese Zeile den Haken zurueck, auch wenn
                    # sie jetzt einem anderen Charakter gehoert. Der
                    # Zeitstempel wandert mit - ohne ihn duerfte die
                    # mitlaufende Reservierung nichts freigeben.
                    _k_erl = f"{stage}|{int(a['tid'])}"
                    # ERST die wirklich gehakten Zeilen, dann der Rest
                    # (`haken_nachtragen`, vorab je Stufe berechnet)
                    if _ckey_item in _haken_neu and _ckey_item not in _checked_set:
                        _checked_set.add(_ckey_item)
                        _cs_alle = getattr(self, "_bd_runplan_checked", None)
                        if _cs_alle is not None:
                            _cs_alle.add(_ckey_item)
                        _tsm_e = getattr(self, "_bd_runplan_ts", None)
                        if _tsm_e is not None and _ckey_item not in _tsm_e:
                            _tsm_e[_ckey_item] = float(
                                (getattr(self, "_bd_runplan_erledigt_ts", None)
                                 or {}).get(_k_erl) or _zeit_mod.time())
                    if _ckey_item in _checked_set:
                        iit.setCheckState(0, Qt.Checked)
                        _apply_struck(iit)
                        # HAKEN OHNE BELEG - ERST HIER (emm654, Nutzer-
                        # Screenshot 24.10.2026). ZWEI FEHLER standen auf
                        # EINEM Bild, beide aus derselben Wurzel:
                        # (1) FEHLALARM. `_haken_stand` ist nach ITEM
                        #     geschluesselt (`stufe|tid`), die Zeilen sind
                        #     aber je CHARAKTER. Rolled Tungsten Alloy trug
                        #     die Warnung bei Leziris Lezflow, obwohl dort
                        #     NICHTS angehakt war - der Haken lag bei einem
                        #     anderen Charakter desselben Items. "Du hast
                        #     abgehakt" auf einer Zeile, die er nie
                        #     angefasst hat, verbrennt genau das Vertrauen,
                        #     das dieses Signal braucht. Jetzt haengt die
                        #     Warnung nur an Zeilen, die den Haken WIRKLICH
                        #     tragen. (Dieselbe Lehre wie beim zweiten Weg
                        #     zum gruenen Punkt, s. den Block darunter: ein
                        #     itemweiter Massstab darf nicht ueber eine
                        #     einzelne Zuteilung urteilen.)
                        # (2) UNLESBAR. `_apply_struck` setzt Durchstreichen
                        #     UND Gruen auf ALLE Spalten - die Warnung kam
                        #     also durchgestrichen und gruen heraus, also
                        #     optisch als "erledigt". Deshalb steht sie
                        #     jetzt NACH dem Streichen und nimmt den Strich
                        #     fuer Spalte 0 wieder heraus: der Haken bleibt
                        #     gesetzt (so versprochen es der Tooltip), aber
                        #     "fertig" behauptet die Zeile nicht mehr.
                        if _warn_haken:
                            # DIE DIFFERENZ STEHT DA, NICHT NUR DIE WARNUNG
                            # (emm747, Nutzer 28.10.2026: "ESI müsste
                            # prüfen, hacken lösen und 2 Runs hinschreiben
                            # für amber mit kopieren wie wirs kennen").
                            # Bis emm746 stand hier nur "ESI does not
                            # confirm this" samt der Zusage, dass nichts
                            # geaendert wird - und genau das war der
                            # Schaden: das Material der nie gefahrenen
                            # Runs blieb aus dem Bedarf (sein
                            # Catalyst-Fall, 3'459'456 Tritanium).
                            # NUR EINMAL JE ITEM (Lehre aus emm654):
                            # `_haken_offen` ist eine Item-Gesamtzahl,
                            # die Zeilen sind je Charakter und Welle.
                            _hk_off747 = int((_haken_offen or {}).get(
                                _tid_a, 0) or 0)
                            if _hk_off747 > 0 and _tid_a not in _hk_gezeigt:
                                _hk_gezeigt.add(_tid_a)
                                _hk_off_zeile = _hk_off747
                                iit.setText(0, iit.text(0) + "  ·  ⚠ "
                                            + _txt("{n} run(s) still open")
                                            .format(n=f"{_hk_off747:,}"
                                                    .replace(",", "'")))
                            else:
                                iit.setText(0, iit.text(0) + "  ·  ⚠ "
                                            + _txt("ESI does not confirm this"))
                            _f_hw = iit.font(0)
                            _f_hw.setStrikeOut(False)
                            iit.setFont(0, _f_hw)
                            iit.setForeground(0, QColor(theme.AMBER))
                            # HANDLUNG ZUERST (emm674). Der Satz "stays as
                            # you set it" ist seit emm747 NICHT mehr die
                            # ganze Wahrheit und durfte nicht so
                            # stehenbleiben: der Haken zaehlt nur noch so
                            # weit, wie ESI ihn deckt. Dass er OPTISCH
                            # gesetzt bleibt, steht jetzt ausdruecklich
                            # dabei - samt der Rueckrichtung (seine
                            # Nachfrage: "würde aber nach 2 oder 3 stunden
                            # ESI merken, ah ist doch da muss es
                            # korrigieren können").
                            iit.setToolTip(0, _txt(
                                "Check in game whether all these runs really "
                                "started: you ticked {n}, ESI sees only {m}. "
                                "The missing {d} run(s) count as open again, "
                                "so their material is back in the shopping "
                                "list. Your tick stays visible – if ESI "
                                "confirms them later, it counts in full "
                                "again by itself.").format(
                                    n=f"{int(_hs[1]):,}".replace(",", "'"),
                                    m=f"{int(_hs[2]):,}".replace(",", "'"),
                                    d=f"{max(0, int(_hs[1]) - int(_hs[2])):,}"
                                      .replace(",", "'")))
                        # HIER STAND EIN ZWEITER WEG ZUM GRUENEN PUNKT -
                        # ENTFERNT (Nutzer-Freigabe, Sitzung 14: "das mit dem
                        # Runplaner mach mal so").
                        #
                        # Er verglich `geliefert + laufend` (Stand des GANZEN
                        # Items) gegen `a["runs"]` (Runs NUR DIESER
                        # Zuteilung). Das ist ein anderer Massstab als der
                        # Zustands-Weg oben, der das Rest-Budget ueber alle
                        # Zuteilungen des Items verteilt. Bei einem Item, das
                        # auf MEHRERE Charaktere aufgeteilt ist, sagte der
                        # alte Weg deshalb zu frueh "fertig": sind 50 von 100
                        # Runs geliefert und je 50 auf zwei Charaktere
                        # verteilt, gilt 50 >= 50 fuer BEIDE Zeilen - beide
                        # bekamen den gruenen Punkt, obwohl nur die Haelfte
                        # gebaut ist. Mit dem Punkt verschwindet das
                        # Kaestchen, der Nutzer koennte seinen eigenen Haken
                        # auf der offenen Zeile also nicht mehr loesen.
                        # Nach Regel 3 ist das die unsichere Richtung.
                        #
                        # Dass der Fall ihn trifft, ist belegt: in seinem
                        # Vagabond-Plan steht Ferrogel bei Elrasier mit 19
                        # und bei Peanut Motor mit 4 Runs.
                        #
                        # Die Rotprobe hatte den Block unabhaengig als
                        # ueberfluessig ausgewiesen: die Mutation, die ihn
                        # abklemmt, machte KEINE einzige Pruefung rot
                        # (Fehlerliste leer) - dieselbe Signatur wie beim
                        # redundanten `_bd_runplan_hidden`-Block. Der
                        # Zustands-Weg oben setzt den Punkt ohnehin, nur mit
                        # dem richtigen Massstab.
                        # Von Hand gestrichen (NUR der Nutzer streicht,
                        # seine Entscheidung Sitzung 8): KEIN automatisches
                        # Entstreichen - ESI-Jobs erscheinen verzoegert, und
                        # der Strich ist seine Arbeitsnotiz. Der Tooltip
                        # ordnet ehrlich ein, was ESI dazu sieht.
                        if not iit.toolTip(0):
                            _del_n = (getattr(self, "_bd_runplan_delivered",
                                              None) or {}).get(a["tid"], 0)
                            # HANDLUNG ZUERST (emm674): der Text sagte nur,
                            # was ESI sieht, und liess offen, ob er etwas tun
                            # muss. Antwort in beiden Faellen: nichts - der
                            # Haken gilt. Genau das gehoert an den Anfang.
                            iit.setToolTip(0, (
                                _txt("Nothing to do - your tick counts. ")
                                + (_txt("ESI confirms {n} runs.").format(n=_del_n)
                                   if _del_n else
                                   _txt("ESI has not seen a delivered job yet; "
                                        "that is normal for up to an hour."))))
                    else:
                        iit.setCheckState(0, Qt.Unchecked)
                        # TEILFORTSCHRITT sichtbar machen: ESI hat schon
                        # geliefert, aber noch nicht alle Plan-Runs - genau
                        # das "in der Bauschleife"-Signal des Nutzers.
                        _del_n = int((getattr(
                            self, "_bd_runplan_delivered", None)
                            or {}).get(a["tid"], 0) or 0)
                        # NUR EIGENER BELEG FAERBT CYAN (emm806, Nutzer
                        # 01.11.2026 zu cyan Items in einem FRISCHEN Plan:
                        # "da kann nichts in der Bauschleife sein, ich habe
                        # andere Bauplaene wo diese Sachen evt in der
                        # Bauschlefie sein loenen ingame"). Auf der
                        # UNGEFILTERTEN Job-Karte (frischer oder noch nicht
                        # gefrorener Plan traegt ALLE laufenden Jobs aller
                        # Plaene, s. _aktive_jobs_filtern) gilt dieselbe
                        # Umstritten-Regel wie beim Erledigt-Budget
                        # (emm715/717, oben): laufende Jobs eines Items, das
                        # ein ANDERER Plan baut, sind kein "dieser Plan
                        # laeuft schon"-Signal.
                        if _jobs_zaehlen_715 or a["tid"] not in _umstritten_715:
                            _del_n += sum(
                                int(_jj.get("runs") or 0) for _jj in
                                ((getattr(self, "_bd_active_jobs_map",
                                          None) or {})
                                 .get(a["tid"]) or []))
                        if _del_n:
                            # ESI-N/M AUS DER ZEILE ENTFERNT (Nutzer,
                            # Sitzung 9: "unnoetige Info" - und berechtigt
                            # verwirrend: die Zahl ist der GLOBALE Stand des
                            # Items ueber ALLE Plaene/Jobs, nicht der Anteil
                            # dieser Zeile; bei reservierten Items in
                            # mehreren Bauplaenen zeigt jeder Plan dieselbe
                            # Zahl). Punkt + Faerbung bleiben als Signal,
                            # das Detail steht im Tooltip auf Abruf.
                            iit.setForeground(0, QColor(theme.CYAN))
                            # HANDLUNG ZUERST, BUCHHALTUNG DANACH (emm666,
                            # Nutzer 24.10.2026 vor genau diesem Tooltip:
                            # "hier auch tooltip - wie soll ich damit
                            # umgehen"). Der Text erklaerte MoMas
                            # Rechnung ("ESI sieht 64 ... Zeile braucht
                            # 319 ... wird AUSGEBLENDET") und liess ihn
                            # mit der Frage stehen, was er TUN soll.
                            # Dabei ist die Antwort die einfachste von
                            # allen: die offenen Runs fahren. Die Zahl
                            # steht in der Zeile, aber der Tooltip ist
                            # die Stelle, an der er nachfragt - also
                            # beginnt er jetzt mit der Handlung.
                            # "across ALL plans" WAR FALSCH und stand hier
                            # seit Stufe C (emm667): die Zahl ist das, was
                            # ESI DIESEM Plan sicher zuordnet
                            # (`delivered_sicher` - Deckel auf die
                            # Plan-Runs, umstrittene Items zaehlen gar
                            # nicht). An den Daten des Nutzers geprueft:
                            # Gallente 1 (16.10.) hat 64 zugeordnete
                            # Sylramic-Runs, der Tooltip zeigte 64 -
                            # global waeren es 878 gewesen. Der falsche
                            # Zusatz liess ihn an einer richtigen Zahl
                            # zweifeln, und mich auch.
                            iit.setToolTip(0, _txt(
                                "Still to run: {open}. ESI already sees {seen} of "
                                "{need} runs for THIS plan (delivered or in the "
                                "build pipeline) - at full count the row "
                                "disappears by itself; nothing is lost."
                            # ZWEI MASSSTAEBE IN EINEM SATZ (emm678,
                            # Nutzer-Tooltip 24.10.2026: "ESI already sees
                            # 1262 of 480 runs"). 1262 kann nicht von 480
                            # sein: `_del_n` ist der Stand des ITEMS im
                            # Plan (1'449 geplant, 1'262 belegt), `need`
                            # war aber die Run-Zahl DIESER ZEILE (480).
                            # Zeilen- und Item-Massstab in einem Verhaeltnis
                            # ergeben Unsinn - dieselbe Fehlerklasse wie
                            # emm654, diesmal in einem Satz statt in einer
                            # Spalte. Jetzt beide Zahlen itemweit; die
                            # Zeilen-Zahl steht ohnehin links in RUNS.
                            ).format(open=f"{max(0, R):,}".replace(",", "'"),
                                     seen=f"{int(_del_n):,}".replace(",", "'"),
                                     need=f"{int(_plan_runs_tid.get(_tid_a, 0) or 0):,}"
                                          .replace(",", "'")))
                        # LAEUFT, GEHOERT ABER NOCH KEINEM PLAN (Nutzer
                        # 28.09.2026): zaehlt nirgends als erledigt - die
                        # Zeile sagt es, damit niemand denselben Job ein
                        # zweites Mal startet.
                        _unz = ((getattr(self, "_bd_active_unzugeordnet", None)
                                 or {}).get(a["tid"]) or [])
                        if _unz:
                            iit.setText(0, iit.text(0) + " " + _txt(
                                "(running: {n} runs, not assigned to a plan yet)"
                            ).format(n=sum(int(_ju.get("runs") or 0) for _ju in _unz)))
                            # HANDLUNG ZUERST (emm674).
                            iit.setToolTip(0, _txt(
                                "Assign this job (button \u201e\u2026 not assigned "
                                "\u2013 assign\u201c) - until you do, it counts for "
                                "no plan at all. More than one plan builds "
                                "this item, so ESI cannot decide it."))
                    # DIE SPALTEN DER NACHLAUF-ZEILE - NACH DEM STRICH UND
                    # NUR AUF DER MARKER-ZEILE (emm690). Nutzer 25.10.2026:
                    # "+3 to run" stand an seiner Fernite-Carbide-Zeile,
                    # daneben unveraendert "10 blueprints 10x 29" und
                    # 4 h 4 m - die Spalten beschrieben die 290 laengst
                    # gebauten Runs statt der 3 nachzulegenden (emm689).
                    # emm689 selbst war aber doppelt falsch gebaut, einen
                    # Tag alt:
                    #   (1) Es hing an `_nl_rp > 0` - das ist die ITEM-
                    #       Karte, nicht die Zeile. Jede erledigte Zeile
                    #       desselben Items bekam "3 Runs nachlegen"; bei
                    #       zwei Charakteren haette er SECHS gebaut. Der
                    #       Marker "+n to run" steht absichtlich nur EINMAL
                    #       je Item (`_nl_gezeigt`, emm646) - die Spalten
                    #       gehoeren auf genau diese eine Zeile.
                    #   (2) Es lief VOR `_apply_struck`, und das streicht
                    #       ALLE Spalten gruen durch. Die Anweisung las
                    #       sich als erledigt - das Gegenteil ihrer
                    #       Aussage.
                    # Deshalb jetzt: nach dem Haken-Block, Spalten 2 und 3
                    # entstreichen und bernsteinfarben - dieselbe Farbe wie
                    # der Marker am Namen. NUR wenn die Zeile sonst
                    # erledigt ist: hat sie noch offene eigene Runs,
                    # beschreiben die Spalten echte Arbeit und bleiben.
                    # SO PARALLEL WIE MOEGLICH (3x1 statt 1x3): drei
                    # gleichzeitige Reaktionen brauchen die Zeit EINES
                    # Runs. Nie mehr Jobs als Runs, nie mehr als zugeteilt.
                    # Bekannte Grenze: loest er den Haken wieder, bleiben
                    # die Spalten bis zum naechsten Aufbau (<= 5 min) auf
                    # dem Nachlauf-Text stehen.
                    # DIE OFFENE HAKEN-DIFFERENZ GEHOERT IN DENSELBEN KNOPF
                    # (emm747, Nutzer: "2 Runs hinschreiben f\u00fcr amber mit
                    # kopieren wie wirs kennen"). Beide Zahlen beschreiben
                    # Arbeit, die an GENAU DIESER Zeile noch ansteht -
                    # getrennte Knoepfe waeren zwei Zahlen fuer dieselbe
                    # Handlung, und er muesste sie im Kopf addieren (die
                    # Lehre aus emm690). Treffen beide zusammen, zaehlt
                    # die Summe.
                    # ZWEI VERSCHIEDENE ZAHLEN, EIN KNOPF (emm747, Nutzer:
                    # "10 runs verschwinden (weil 8 davon liegen jetzt im
                    # Hanger) also bleiben nurnoch 2 kopierbar"):
                    #   NACHLAUF  = Runs ZUSAETZLICH zum Plan, weil die
                    #               naechste Stufe mehr braucht -> "add n".
                    #   HAKEN-REST = was von den GEPLANTEN Runs dieser
                    #               Zeile noch aussteht, weil ESI den
                    #               Haken nur teilweise deckt. Hier waere
                    #               "add 2" falsch: es kommt nichts dazu,
                    #               es bleiben 2 von 10 uebrig. Die Zeile
                    #               schrumpft also auf 2 - Runs-Spalte und
                    #               Knopf wie bei jeder offenen Zeile.
                    # Treffen beide zusammen, zaehlt die Summe und der
                    # "add"-Text gilt (dann kommt wirklich etwas dazu).
                    _nl_z747 = _nl_rp if _nl_marker_zeile else 0
                    _add747 = _nl_z747 + _hk_off_zeile
                    # (emm1254) eine gedeckte Zeile, an der noch Runs
                    # NACHZUFAHREN sind, ist nicht fertig: ihre Knoepfe
                    # bleiben bedienbar und ihr Charakter wird nicht
                    # automatisch abgehakt (Befund der Durchsicht).
                    _nachlauf_offen1254 = bool(_add747 > 0 and _schon_erledigt)
                    if _nachlauf_offen1254:
                        _c_nachlauf1254 += 1
                    if _add747 > 0 and _schon_erledigt:
                        try:
                            _nj_nl = max(1, min(int(njobs or 1), _add747))
                            _tl_nl = self._bp_teile(_add747, _nj_nl,
                                                    a.get("max_runs"),
                                                    None)[1] or [_add747]
                            if _nl_z747 > 0:
                                iit.setText(2, _txt(
                                    "add {n} runs \u00b7 {j} blueprint(s)").format(
                                        n=f"{int(_add747):,}".replace(",", "'"),
                                        j=len(_tl_nl)))
                            else:
                                # Reiner Haken-Rest: die Zeile sieht aus
                                # wie eine offene Zeile mit 2 Runs.
                                iit.setText(1, f"{int(_add747):,}"
                                            .replace(",", "'"))
                                # Dieselbe Schreibweise wie bei jeder
                                # offenen Zeile (s. `bp_txt` oben) - er
                                # soll den Knopf nicht erst deuten muessen.
                                if len(_tl_nl) <= 1:
                                    _bp747 = (f"1 Blueprint \u00b7 "
                                              f"{int(_add747)} Runs")
                                else:
                                    from collections import Counter as _C747
                                    _c747 = _C747(_tl_nl)
                                    _g747 = " / ".join(
                                        f"{_n747}\u00d7{_r747}" for _r747, _n747
                                        in sorted(_c747.items(), reverse=True))
                                    _bp747 = (f"{len(_tl_nl)} Blueprints "
                                              f"\u00b7 {_g747} Runs")
                                iit.setText(2, _bp747)
                                _f_r747 = iit.font(1)
                                _f_r747.setStrikeOut(False)
                                iit.setFont(1, _f_r747)
                                iit.setForeground(1, QColor(theme.AMBER))
                            if _tv_z:
                                iit.setText(3, self._fmt_dur(
                                    int(max(_tl_nl) * _tv_z)))
                            for _c_nl in (2, 3):
                                _f_nl = iit.font(_c_nl)
                                _f_nl.setStrikeOut(False)
                                iit.setFont(_c_nl, _f_nl)
                                iit.setForeground(_c_nl, QColor(theme.AMBER))
                        except Exception as _nl_e:
                            self._log_exception("Nachlauf-Zeile", str(_nl_e))
                    _cname_here = cmap.get(cid, str(cid))
                    # NUR die Einträge, die zu DIESEM Charakter gehören - sonst
                    # markierte ein einzelner laufender Job (z.B. bei Elrasier)
                    # fälschlich JEDE Zeile desselben Items bei ALLEN anderen
                    # Charakteren als "läuft gerade" mit, obwohl nur einer es
                    # wirklich tut.
                    # ... UND NUR DIE JOBS DIESER ZEILE (emm1307): hat der
                    # Charakter das Item in mehreren Runden, markierten seine
                    # Jobs bisher JEDE passende Zeile. Jetzt gehoert jeder Job
                    # genau einer Zeile (`lauf_jobs_je_zeile`, oben verteilt).
                    _active = list(_lauf_zeile1307.get((cid, _welle, _tid_a)) or ())
                    # DIESELBE ZUORDNUNG WIE BEIM LAUF-PUNKT (Sitzung 16):
                    # sonst sagen Punkt und "(building)" Verschiedenes - genau
                    # der Widerspruch, den der Nutzer gesehen hat.
                    if _active and self._job_gehoert_anderem_plan(
                            a["tid"], _fremd_res, eigene=_eigene_res):
                        _active = []
                    # NUR MARKIEREN, WENN DIE JOBS ZU DIESER ZEILE PASSEN
                    # (Nutzer, Sitzung 9: "Es koennte ja sein, dass das Item
                    # in der Bauschleife ist fuer einen ANDEREN Bauplan").
                    # Sein Kriterium: exakt die Menge und/oder die richtigen
                    # Runs wie im Plan. Umsetzung: die geplante Aufteilung
                    # dieser Zeile ist aus runs/jobs herleitbar (dieselbe
                    # Rechnung wie die Blaupausen-Anzeige); ein laufender
                    # Job zaehlt nur, wenn seine Run-Zahl in diese Aufteilung
                    # passt (Teilmenge mit Vielfachheit - auch teilweise
                    # gestartete Kopien-Saetze passen) ODER die Summe aller
                    # laufenden Jobs exakt der Zeilen-Menge entspricht
                    # (anders geschnitten, aber dieselbe Bestellung). Fremde
                    # Jobs (falsche Run-Zahlen) markieren NICHTS mehr - die
                    # globale Aktivitaet zeigt weiterhin die CYAN-Faerbung
                    # samt Tooltip oben.
                    if _active:
                        _pl_runs9 = int(a.get("runs") or 0)
                        # DIESELBE Aufteilung wie die Blaupausen-Anzeige
                        # (inkl. Runs-Deckel je Job) - eine Rechnung.
                        _split9 = self._bp_teile(
                            _pl_runs9, a.get("jobs"), a.get("max_runs"),
                            a.get("parts"))[1]
                        _lauf9 = [int(j.get("runs") or 0) for j in _active]
                        _rest9 = list(_split9)
                        _passt9 = True
                        for _x9 in _lauf9:
                            if _x9 in _rest9:
                                _rest9.remove(_x9)
                            else:
                                _passt9 = False
                                break
                        # TEILWEISE GESTARTET ZAEHLT AUCH (Nutzer-Befund
                        # 24.09.2026, Screenshot der Bauschleife: ingame
                        # laufen 64 Runs Titanium Carbide, die Zeile
                        # verlangt 130 - und blieb voellig unmarkiert).
                        # Die alten zwei Regeln verlangten, dass die
                        # laufenden Jobs GENAU in die geplante Aufteilung
                        # passen oder die Zeile voll decken. Seit man die
                        # Zeit je Stufe einstellen kann, schneidet der Plan
                        # aber anders als das Spiel (130 in EINEM Job gegen
                        # 5 Jobs a 13) - dann traf keine der beiden Regeln
                        # mehr zu, obwohl die Arbeit sichtbar laeuft.
                        # Weniger als die Zeile braucht ist kein Widerspruch,
                        # sondern der Normalfall eines angefangenen Satzes.
                        _teil9 = 0 < sum(_lauf9) < _pl_runs9
                        if not _passt9 and sum(_lauf9) != _pl_runs9 and not _teil9:
                            _active = []
                    if _active:
                        _ready = [j for j in _active if j.get("status") == "ready"]
                        _running = [j for j in _active if j.get("status") != "ready"]
                        # (emm1313) RESTZEIT: der laufende Job dieser Zeile,
                        # der zuletzt fertig wird - gezeichnet rechts in der
                        # Spalte "Time" (`mw_basis.RestZeichner`).
                        _rs1313 = _rest_jobs1313(_running, self._iso_job_ts)
                        if _rs1313:
                            iit.setData(3, ROLLE_REST, _rs1313)
                            _rest_benutzt1317.update(
                                _j.get("job_id") for _j in _running)
                            # AUCH AN DER CHARAKTER-ZEILE (emm1314, sein Bild:
                            # "Im Runplaner ist noch kein Fortschritssbalken"
                            # - die Charaktere standen zugeklappt, der Balken
                            # sass eine Ebene tiefer): dort der Job, der bei
                            # diesem Charakter in dieser Runde zuletzt fertig
                            # wird.
                            _cr1314 = citem.data(3, ROLLE_REST)
                            if not _cr1314 or _rs1313[1] > _cr1314[1]:
                                citem.setData(3, ROLLE_REST, _rs1313)
                            if (_stage_rest1313 is None
                                    or _rs1313[1] > _stage_rest1313[1]):
                                _stage_rest1313 = _rs1313      # emm1315
                        if _ready and not _running:
                            # (emm1317) "READY" IM BALKEN: an dieser Zeile ist
                            # nur noch abzuliefern (sein Wort: "oder besser,
                            # 'Ready'"). Nur an der Job-Zeile - Charakter und
                            # Stufe zeigen weiter den LAUFENDEN Job.
                            _rb1317 = _rest_jobs1313(_ready, self._iso_job_ts,
                                                     mit_bereit=True)
                            if _rb1317:
                                iit.setData(3, ROLLE_REST, _rb1317)
                                _rest_benutzt1317.update(
                                    _j.get("job_id") for _j in _ready)
                            # Fertig, aber noch nicht abgeliefert: grün markieren -
                            # der Output existiert schon, er muss nur ins Lager.
                            _who = ", ".join(f"{j.get('runs') or '?'} Runs"
                                             for j in _ready)
                            _rdy1307 = sum(int(j.get("runs") or 0) for j in _ready)
                            # VOLL, wenn die Jobs die Zeile decken - oder
                            # der Rest der Zeile schon geliefert ist (dann
                            # ist an ihr nichts mehr offen).
                            if _rdy1307 >= _pl_runs9 or _weg >= R_plan:
                                _green = QColor(theme.GREEN)
                                for c in range(tbl.columnCount()):
                                    iit.setForeground(c, _green)
                                iit.setToolTip(0, _txt(
                                    "\u2705 DONE per ESI at {name} ({who}) - only DELIVER in "
                                    "game now. It can then take up to 1 h until ESI updates "
                                    "the stock (CCP cache)."
                                ).format(name=_cname_here, who=_who))
                                iit.setText(0, "\u2705 " + iit.text(0))
                            else:
                                # NUR EIN TEIL DER ZEILE IST FERTIG (emm1307):
                                # kein gruener Haken auf einer Zeile, an der
                                # noch Runs zu starten sind - die Zahl sagt,
                                # wie viel abholbereit ist.
                                def _z1307(_v):
                                    return f"{int(_v):,}".replace(",", "'")
                                iit.setToolTip(0, _txt(
                                    "{n} of {m} runs of this line are DONE per "
                                    "ESI at {name} ({who}) - deliver them in "
                                    "game. The rest of the line is still open."
                                ).format(n=_z1307(_rdy1307), m=_z1307(_pl_runs9),
                                         name=_cname_here, who=_who))
                                iit.setText(0, iit.text(0) + " " + _txt(
                                    "({n}/{m} runs ready to deliver)").format(
                                        n=_z1307(_rdy1307), m=_z1307(_pl_runs9)))
                        else:
                            # "WIRD GEBAUT" (Nutzer-Wunsch Sitzung 12).
                            #
                            # Frueher: violettes Symbol vor dem Namen. Violett
                            # ist aber die Farbe der Reaktions-STUFE - ein
                            # laufender Job ist ein ZUSTAND. Zwei verschiedene
                            # Aussagen in derselben Farbe verwirren.
                            #
                            # Jetzt: eigene Farbe + Klartext hinter dem Namen.
                            # Beides verschwindet, sobald der Job fertig ist -
                            # die Zeile sieht dann wieder normal aus.
                            _lauf = QColor(theme.CYAN_RUN)
                            for c in range(tbl.columnCount()):
                                iit.setForeground(c, _lauf)
                            _who = ", ".join(
                                f"{j.get('runs') or '?'} Runs"
                                + (t(" (ready!)") if j.get("status") == "ready" else "")
                                for j in _active)
                            # HANDLUNG ZUERST (emm674).
                            iit.setToolTip(0, _txt(
                                "Do not start this again before you have "
                                "checked it: ESI already shows it running at "
                                "{who} ({what}).").format(
                                    who=_cname_here, what=_who))
                            # WIE VIEL laeuft, wenn es weniger ist als die
                            # Zeile braucht - sonst sagt "(building)" dasselbe
                            # bei 5 wie bei 130 Runs.
                            def _z9(_v):
                                return f"{int(_v):,}".replace(",", "'")
                            _lauf_n9 = sum(int(j.get("runs") or 0) for j in _active)
                            _soll_n9 = int(a.get("runs") or 0)
                            # VOLL GEDECKT (Nutzer 26.09.2026): bei 0 offenen
                            # Runs zeigt die Zeile ihre PLAN-Runs (Rueckblick),
                            # und "(building 16/40)" las sich wie "24 fehlen
                            # noch". Sind Plan-Runs = geliefert + laufend,
                            # steht jetzt die ganze Rechnung des ITEMS da.
                            _gel_i9 = int((getattr(self, "_bd_runplan_delivered",
                                                   None) or {}).get(_tid_a, 0) or 0)
                            _lauf_i9 = sum(
                                int(_j.get("runs") or 0) for _j in
                                ((getattr(self, "_bd_active_jobs_map", None)
                                  or {}).get(_tid_a) or []))
                            _plan_i9 = int(_plan_runs_tid.get(_tid_a, 0) or 0)
                            if _weg >= R_plan and _plan_i9 > 0 and \
                                    _gel_i9 + _lauf_i9 >= _plan_i9:
                                # "RUNS" DAZUSCHREIBEN UND TRENNEN (emm673,
                                # Nutzer 24.10.2026: "hier steht unit
                                # building von / von aber besser waere die
                                # umgerechnete Anzeige Runs building von /
                                # von"). Es WAREN schon Runs - aber ohne
                                # Tausendertrennung und ohne Einheit liest
                                # sich "(building 5115/10315)" wie eine
                                # Stueckzahl. Eine Zahl ohne Einheit ist
                                # eine Einladung zum Fehlschluss; bei
                                # einem Item mit 200 Stueck je Run ist der
                                # Unterschied der Faktor 200.
                                iit.setText(0, iit.text(0) + " " + _txt(
                                    "(covered \u2713 {plan}/{plan} runs: {gel} "
                                    "delivered \u00b7 {lauf} running)").format(
                                        plan=_z9(_plan_i9), gel=_z9(_gel_i9),
                                        lauf=_z9(_lauf_i9)))
                            else:
                                iit.setText(0, iit.text(0) + " " + (
                                    _txt("(building {n}/{m} runs)").format(
                                        n=_z9(_lauf_n9), m=_z9(_soll_n9))
                                    if 0 < _lauf_n9 < _soll_n9 else _txt("(building)")))
                    # Aktivität merken (für "Blueprint-Name kopieren": Reaktion vs
                    # Fertigung -> "Reaction Formula" bzw. "Blueprint").
                    iit.setData(0, Qt.UserRole + 7, a.get("activity"))
                    iit.setData(0, Qt.UserRole + 12, int(a["tid"]))   # Stock locations (emm459)
                    _ez_n = (getattr(self, "_bd_ende_als_zutat", None) or {}).get(
                        int(a.get("tid") or 0))
                    if _ez_n is not None:
                        iit.setText(0, iit.text(0) + " \u00b7 " + _txt(
                            "also end product: {n}").format(
                                n=f"{int(_ez_n):,}".replace(",", "'")))
                        iit.setToolTip(0, _txt(
                            "This end product is also an ingredient of another "
                            "end product in the bundle, so it is built in this "
                            "earlier stage. {n} of it stay as end product, the "
                            "rest goes into the other end products.").format(
                                n=f"{int(_ez_n):,}".replace(",", "'")))
                    # Der Blaupausen-Name haengt an der Zeile - fuer
                    # Rechtsklick/Strg+C (der Linksklick-Kopierweg ist seit
                    # emm401 raus: er kopierte, ohne den Run-Klick zu merken).
                    # EINE Quelle fuer den Namen: _bp_name_fuer, dieselbe
                    # Regel wie im Rechtsklick-Menue und in der BP-Spalte.
                    iit.setData(0, ROLLE_KOPIERNAME,
                                self._bp_name_fuer(
                                    self._bp_basisname(a.get("tid"), a.get("name")),
                                    a.get("activity")))
                    # KLICK-WERTE DER ZEILE (emm402): Rueckfall = volle
                    # Run-Zahl; kennt die Zeile Kopien-Teile, ueberschreibt
                    # der Knopf-Block unten mit den Werten je Kopie.
                    iit.setData(0, Qt.UserRole + 9,
                                [(int(a.get("tid") or 0), int(a.get("runs") or 0),
                                  a.get("activity") in (9, 11))])
                    # RUNS FETT (Nutzer, 15.09.2026): das ist die Zahl, nach
                    # der man ingame den Job einstellt - sie soll sich vom
                    # Rest der Zeile abheben.
                    _fr = iit.font(1)
                    _fr.setBold(True)
                    iit.setFont(1, _fr)
                    # BP-Spalte hervorheben, wenn mehr als 1 BP nötig (das ist die
                    # Info, wie viele Blueprints du aufteilen musst).
                    fb = iit.font(2)
                    fb.setBold(njobs > 1)
                    iit.setFont(2, fb)
                    if njobs > 1:
                        iit.setForeground(2, QColor(theme.AMBER))
                        iit.setToolTip(2, _txt(
                            "{name}: split {runs} runs across {n} blueprints ("
                        ).format(name=a["name"], runs=R, n=njobs)
                                       + "+".join(str(p) for p in parts)
                                       + _txt(" = {runs}). ~{n}\u00d7 faster than 1 BP."
                                              ).format(runs=R, n=njobs))
                    else:
                        iit.setForeground(2, QColor(theme.MUTED))
                    bp = recipes.product_to_bp.get(a["tid"])
                    # ZUTATEN AUS DEM PLAN, nicht nachgerechnet (Sitzung 13):
                    # die alte Rechnung hier kannte nur den globalen
                    # Fertigungs-ME und setzte Reaktionen auf 1,0 - der Baum
                    # zeigte 1'000 Vanadium, der Materialien-Reiter 980.
                    # plan_mats_pro_run liefert die Menge je Run aus
                    # build_mats; Rueckfall auf die Nachrechnung nur, wenn ein
                    # alter Schnappschuss keine build_mats hat.
                    # OFFENE Runs, nicht die Plan-Runs (Sitzung 13): steht in
                    # der Zeile "5'000 Runs offen", muss die Zutat darunter die
                    # Menge fuer 5'000 Runs nennen. Sonst widerspricht das
                    # Kind seiner eigenen Elternzeile - genau die Sorte
                    # Doppel-Wahrheit, die der Nutzer gemeldet hat.
                    _pr = industry.plan_mats_pro_run(plan, a["tid"])
                    if _pr is not None:
                        # (emm1187) aus dem Plan MIT seiner Mengenregel
                        _zut = (industry.plan_mats_fuer_runs(
                                    plan, a["tid"], int(R))
                                or [(m, pr * int(R)) for m, pr in _pr])
                    elif bp:
                        bp_id, activity, _oq = bp
                        mfac = (1 - me_pct / 100.0) if activity == industry.MANUFACTURING else 1.0
                        _zut = [(m, industry.material_menge(bq, R, mfac))
                                for m, bq in recipes.bp_materials.get((bp_id, activity), [])]
                    else:
                        _zut = []
                    for mat_id, q in _zut:
                        mit = QTreeWidgetItem([names.get(mat_id, f"#{mat_id}"),
                                               f"{int(q):,}".replace(",", "'"),
                                               "", "", ""])
                        mit.setTextAlignment(1, Qt.AlignCenter)
                        mit.setForeground(0, QColor(theme.MUTED))
                        mit.setForeground(1, QColor(theme.MUTED))
                        mit.setData(0, Qt.UserRole + 12, int(mat_id))  # Stock locations (emm459)
                        # NIE ABHAKBAR (Nutzer, 15.09.2026, mit Zoom-Bild:
                        # "dieser gruene Haken ist nicht von mir, den kann
                        # ich nicht setzen ... ich kann ihn auch nicht
                        # wegmachen"). Eine Material-Unterzeile ist eine
                        # Stueckliste, keine Entscheidung - sie hatte nie ein
                        # Kaestchen und soll auch keins bekommen.
                        #
                        # WARUM SIE TROTZDEM EINS BEKAM: QTreeWidgetItem
                        # traegt Qt.ItemIsUserCheckable BEREITS in seinen
                        # Standard-Flags (nachgemessen). Sichtbar wird ein
                        # Kaestchen zwar erst mit CheckStateRole - aber die
                        # Kinder-Kaskade in _on_sched_check ("hake ich den
                        # Charakter ab, sollen seine Positionen mit") fragte
                        # nur die Flags ab und setzte dann setCheckState.
                        # Damit malte sie den Stuecklisten-Zeilen ein
                        # Kaestchen samt Haken hin, und ein Loesen liess das
                        # LEERE Kaestchen stehen (CheckStateRole ist dann 0,
                        # nicht mehr None) - genau der Haken, der "von
                        # niemandem" kam und nicht wegging.
                        mit.setFlags(mit.flags() & ~Qt.ItemIsUserCheckable)
                        iit.addChild(mit)
                    # ---- ZUSTAND ANWENDEN: PUNKT STATT KAESTCHEN, GEDIMMT ---
                    # GANZ ZUM SCHLUSS, damit es die Faerbungen davor
                    # (CYAN_RUN, GREEN, AMBER) bewusst ueberschreibt - sonst
                    # haetten zwei Stellen eine Meinung zur selben Zeile und
                    # es entstuenden wieder zwei Wahrheiten.
                    #
                    # WARUM DAS KAESTCHEN VERSCHWINDET: "Abhacken kann ja nur
                    # ich" - ein Kaestchen ist eine offene Entscheidung. Ist
                    # die Position von ESI belegt, gibt es nichts mehr zu
                    # entscheiden, und ein Kaestchen saehe wieder nach Arbeit
                    # aus. Das war der ganze Ausgangspunkt.
                    #
                    # UNABHAENGIG VOM HAKEN (Nutzer: "das muss auch
                    # funktionieren ob ich etwas gehackt habe oder nicht"):
                    # bis Sitzung 13 hing `icons.gruener_punkt()` INNERHALB
                    # von `if _ckey_item in _checked_set:` - ohne eigenen
                    # Haken also kein Punkt. Aufgefallen ist das nie, weil
                    # voll gedeckte Zeilen ohnehin ausgeblendet wurden. Jetzt
                    # entscheidet allein der ESI-Befund.
                    if _zustand is not None:
                        # DAS KAESTCHEN BLEIBT (Nutzer-Entscheid 21.09.2026:
                        # "ist der Tool gruene Hacken da kann ich selber kein
                        # gruenen Hacken mehr setzen").
                        #
                        # WARUM DAS EIN MATERIAL-FEHLER WAR, nicht nur eine
                        # Unbequemlichkeit: der HAND-Haken ist die einzige
                        # Quelle, aus der `_reserve_map_mitlaufend` die
                        # Zutaten einer Zeile abbucht. Wurde das Kaestchen
                        # entfernt, sobald ESI die Zeile als fertig/laufend
                        # meldete, konnte fuer sie NIE ein Haken entstehen -
                        # und ihr Material blieb fuer immer reserviert.
                        # Nachgerechnet (aa384): mit Haken bleiben von
                        # 1'000 + 500 + 100 reservierten Einheiten nur die
                        # 100 des Erzeugnisses uebrig, ohne Haken alle 1'600.
                        # Je weiter ein Plan gebaut wurde, desto mehr Zeilen
                        # verloren ihr Kaestchen - ein fertiger Plan konnte
                        # sich per Bauart nicht mehr entlasten. Genau so kam
                        # ein laengst gebauter Plan dazu, 380'000 Einheiten
                        # festzuhalten und jeden Nachschub abzufangen.
                        #
                        # Der Entscheid aus Sitzung 14 bleibt gewahrt: die
                        # Zeile wird gedimmt und bekommt ihren Punkt, sie
                        # verschwindet nicht. Sie bleibt nur bedienbar.
                        if iit.data(0, Qt.CheckStateRole) is None:
                            iit.setCheckState(0, Qt.Unchecked)
                        # de_scan4: aus - interner Zustands-Schluessel
                        if _zustand == "fertig":
                            # de_scan4: an
                            iit.setIcon(0, icons.gruener_punkt())
                        # de_scan4: aus - interner Zustands-Schluessel
                        elif _zustand in ("bestand", "nicht_noetig"):
                            # de_scan4: an
                            # Kein Job - nur Bestand (emm518) bzw. kein
                            # offener Verbraucher mehr (emm521): gedaempfter
                            # Punkt, nie der gruene ESI-Punkt.
                            iit.setIcon(0, icons.bestand_punkt())
                        else:
                            iit.setIcon(0, icons.lauf_punkt())
                            # (emm1317) JEDE ZEILE MIT BLAUEM PUNKT BEKOMMT
                            # IHREN BALKEN: der Punkt kommt aus dem Budget des
                            # Items, die Jobs einer Zeile ueber den Charakter -
                            # laeuft der Job bei einem anderen, hatte die
                            # Zeile keine Restzeit (`rest_fuer_zeile`).
                            if not iit.data(3, ROLLE_REST):
                                _rs1317, _ids1317 = _rest_zeile1317(
                                    (getattr(self, "_bd_active_jobs_map", None)
                                     or {}).get(_tid_a) or [],
                                    _cname_here, int(a.get("runs") or 0),
                                    _rest_benutzt1317, self._iso_job_ts)
                                if _rs1317:
                                    _rest_benutzt1317.update(_ids1317)
                                    iit.setData(3, ROLLE_REST, _rs1317)
                                    _cr1317 = citem.data(3, ROLLE_REST)
                                    if not _cr1317 or _rs1317[1] > _cr1317[1]:
                                        citem.setData(3, ROLLE_REST, _rs1317)
                                    if (_stage_rest1313 is None
                                            or _rs1317[1] > _stage_rest1313[1]):
                                        _stage_rest1313 = _rs1317
                            # UNSICHERE ZUORDNUNG BENENNEN (Nutzer, Sitzung
                            # 16): bauen zwei Plaene dasselbe Zwischen-
                            # produkt, beansprucht es jeder - dann laesst
                            # sich der Job nicht zuordnen und der Punkt
                            # bleibt. Statt eine Zuordnung vorzutaeuschen:
                            # kurz sagen, dass sie unsicher ist.
                            _mit_anspruch = self._plan_mit_anspruch(
                                _tid_a, _fremd_res)
                            # ZUGEORDNET = NICHT MEHR UNSICHER (emm418,
                            # Nutzer: "nach save assignment sind die
                            # Fragezeichen immer noch da"). Die Marke
                            # stammt aus Sitzung 16, VOR der Job-
                            # Zuordnung. Seit emm268 stehen im
                            # _bd_active_jobs_map eines GESPEICHERTEN
                            # Plans nur Jobs, die laut job_zuordnung
                            # DIESEM Plan gehoeren (Klick, eindeutig,
                            # Prioritaet oder Nutzer-Antwort) - der
                            # Anspruch des anderen Plans ist damit
                            # beantwortet. Nur ein UNGESPEICHERTER Plan
                            # kennt keine Zuordnung; dort bleibt die
                            # Marke ehrlich stehen.
                            if (_mit_anspruch
                                    and not getattr(self, "_bd_open_plan_id",
                                                    None)):
                                iit.setText(0, iit.text(0) + "  "
                                            + _txt("\u2753 could belong to "
                                                   "another build plan"))
                                # HANDLUNG ZUERST (emm674): der Text nannte
                                # nur das Problem. Was er TUN kann, steht
                                # jetzt vorne - zuordnen oder den Job in Ruhe
                                # lassen.
                                iit.setToolTip(0, _txt(
                                    "Assign this job to a plan (button "
                                    "\u201eJob assignments\u201c), otherwise it "
                                    "counts for none: a job for this item is "
                                    "running, but \u201e{plan}\u201c claims it too, "
                                    "and ESI does not say which plan a job "
                                    "belongs to."
                                ).format(plan=_mit_anspruch))
                        # GEDIMMT, ABER LESBAR: alle Spalten auf MUTED,
                        # einschliesslich der Material-Unterzeilen (die sind
                        # ohnehin schon MUTED). Der Nutzer will nachschlagen
                        # koennen, nicht raten muessen.
                        _dim = QColor(theme.MUTED)
                        for _c_z in range(tbl.columnCount()):
                            iit.setForeground(_c_z, _dim)
                        # WOFUER DAS KAESTCHEN JETZT NOCH GUT IST, und das
                        # muss dastehen - sonst sieht es nach Arbeit aus, die
                        # laengst erledigt ist (Regel 6).
                        _frei_tip = "\n" + _txt(
                            "Tick it once you are really done: that releases "
                            "the material this line still reserves for other "
                            "build plans.")
                        if not iit.toolTip(0):
                            # BESTANDSGEDECKT heisst NICHT "ESI hat geliefert"
                            # (emm514): fuer zugekaufte Stuecke die Wahrheit
                            # sagen, nicht den ESI-Satz.
                            _best_n0 = int((getattr(self, "_bd_bestand_runs",
                                                    None) or {}).get(_tid_a, 0) or 0)
                            # de_scan4: aus - interner Zustands-Schluessel
                            if _zustand == "bestand" and _best_n0:
                                # de_scan4: an
                                _tip0 = _txt(
                                    "{n} run(s) of it are covered by stock of the "
                                    "product itself (e.g. bought in) \u2013 nothing "
                                    "needs to be built for them.").format(n=_best_n0)
                            # de_scan4: aus - interner Zustands-Schluessel
                            elif _zustand == "fertig":
                                # de_scan4: an
                                _tip0 = _txt(
                                    "Nothing left to do here \u2013 ESI has this "
                                    "covered. The line stays so you can look up "
                                    "later what was built and what it needed.")
                            # de_scan4: aus - interner Zustands-Schluessel
                            elif _zustand == "nicht_noetig":
                                # de_scan4: an
                                # Woher die Deckung kommt, steht fest - nicht
                                # raten (emm521, Regel 1).
                                _tip0 = (_txt(
                                    "No job and no stock for this \u2013 the plan "
                                    "does not need these runs any more: every "
                                    "item that would use them is done.")
                                    if _tid_a in (getattr(
                                        self, "_bd_vorstufen_budget", None) or ())
                                    else _txt(
                                    "Nothing to do here \u2013 but there is no "
                                    "delivered job and no stock for it either. "
                                    "Nothing of this was built as far as the "
                                    "tool can tell."))
                            else:
                                _tip0 = _txt(
                                    "Currently in the build queue according to "
                                    "ESI \u2013 nothing to do here.")
                            iit.setToolTip(0, _tip0 + _frei_tip)
                        else:
                            iit.setToolTip(0, iit.toolTip(0) + _frei_tip)
                    # WAS DER HAKEN IST (emm1019, Discord-Nutzer 23.11.2026:
                    # der gruene Haken war nirgends erklaert). Eine offene
                    # Zeile hatte gar keinen Tooltip. Nutzer: "kuerzer und
                    # erwaehne, dass das nur fuer deine persoenliche
                    # Uebersicht ist". Die Freigabe bleibt als Halbsatz drin -
                    # sie passiert wirklich (Regel 1).
                    if (iit.data(0, Qt.CheckStateRole) is not None
                            and not iit.toolTip(0)):
                        # DER ABLAUF IN SEINEN WORTEN (emm1026, Nutzer
                        # 24.11.2026: "immernoch verwirrend. Der Ablauf ist
                        # so: ich hacke ab wenn ich ingame den job gestartet
                        # habe (nur fuer mich zur uebersicht), dann blauer
                        # Dot, ESI hat bauauftrag erkannt, dann gruener Dot,
                        # Esi bestaetigt bauabschluss").
                        iit.setToolTip(0, _txt(self.RUNPLAN_ABLAUF_TIP))
                    citem.addChild(iit)
                    _stage_items += 1
                    _c_items += 1
                    if _zustand is not None:
                        _c_zustand += 1
                        if _zustand == "laeuft":
                            _c_laeuft += 1
                    # ERLEDIGT ist entweder ESI-belegt ODER vom Nutzer selbst
                    # abgehakt - seine Arbeitsnotiz zaehlt genauso, sonst
                    # bliebe eine von Hand durchgearbeitete Stufe fuer immer
                    # aufgeklappt.
                    if _zustand is not None or _ckey_item in _checked_set:
                        _stage_erledigt += 1
                    if _zustand == "laeuft":
                        _stage_laeuft += 1
                    # KOPIER-KNOEPFE fuer die Run-Zahlen (Nutzer, Sitzung 8):
                    # "ich moechte Buttons, in denen die Zahl steht - draufklicken
                    # kopiert sie ins Clipboard, damit ich ingame nichts tippen
                    # muss." Je VERSCHIEDENER Run-Zahl ein Knopf (bei
                    # '2x28 / 7x27' also zwei: 28 und 27), Reihenfolge wie im
                    # Text. Die Knoepfe leben in Spalte 2 NEBEN dem Text.
                    try:
                        # NUTZER (Sitzung 8): "es laesst sich nicht gut
                        # erkennen, wieviel mal ich 28 kopieren muss und
                        # wieviel mal 27 - es soll stehen 2x (28) 7x (27)."
                        # Also die ANZAHL direkt vor den Knopf, und der
                        # Knopf traegt nur noch die Zahl, die kopiert wird.
                        # Reihenfolge wie im alten Text: groesste Run-Zahl
                        # zuerst.
                        from collections import Counter as _Cnt2
                        _cnt2 = _Cnt2(parts)
                        _gruppen = sorted(_cnt2.items(), reverse=True)
                        # GEDECKTE ZEILE: KNOEPFE AUSGEGRAUT (emm820,
                        # Nutzer 01.11.2026 beim Nachrechnen seiner
                        # Eris-Produktion). Die Runs-Zahl bleibt als
                        # Rueckblick stehen (Ansage aus Sitzung 14, s.
                        # `_zustand` oben) - aber die Blaupausen-Knoepfe
                        # daneben sind eine HANDLUNGSANWEISUNG, und die
                        # las sich bei einer laengst gedeckten Zeile
                        # genauso dringlich wie bei einer offenen.
                        # SEIN FALL: Plan 50 Eris, 16 laufen, 34 offen.
                        # Daneben stand eine gedeckte Zeile mit "10" und
                        # "3 blueprints 2x4 1x2" - wer die Liste als EINE
                        # Bauliste abarbeitet (so arbeitet er), kopiert
                        # 3 BPCs zu viel und baut 10 Eris ueber Plan.
                        # Nutzer: "ja so leicht gedimmt/ausgegraut waere
                        # gut, sobald ESI die bestaetigung gegeben hat".
                        # TEILWEISE gedeckte Zeilen bleiben NORMAL - er
                        # ausdruecklich: "Habe ich nicht alle runs wie
                        # bsp Oneiros 8/12 Runs muss es natuerlich
                        # bleiben und ich baue noch 2 blueprints a 4
                        # Runs".
                        # NICHT AN R FESTMACHEN (erster Versuch, von b820
                        # gefangen): bei einer gedeckten Zeile wird R
                        # weiter oben BEWUSST wieder auf R_plan gesetzt,
                        # damit die Runs-Zahl als Rueckblick stehen
                        # bleibt - `R <= 0` ist hier also nie wahr.
                        # `_zustand` ist laut Code-Kommentar oben "die
                        # EINE Wahrheit fuer diese Zeile": None = offen,
                        # alles andere (fertig/laeuft/bestand/
                        # nicht_noetig) = nichts mehr zu tun. Genau das
                        # ist die Frage, die die Knoepfe beantworten.
                        _ged820 = (_zustand is not None
                                   and not _nachlauf_offen1254)
                        _bp_rand820 = theme.MUTED if _ged820 else theme.AMBER_DIM
                        _bp_text820 = theme.MUTED if _ged820 else theme.AMBER
                        _bp_tip820 = ("\n" + _txt(
                            "This line is already covered (delivered or in "
                            "build) - nothing left to copy or start here. "
                            "The run count stays as a record of what was "
                            "planned.")) if _ged820 else ""
                        if _gruppen:
                            _cw = QWidget()
                            _cl = QHBoxLayout(_cw)
                            _cl.setContentsMargins(0, 3, 0, 3)
                            _cl.setSpacing(3)
                            # DER BLAUPAUSEN-NAME IST JETZT ANKLICKBAR
                            # (Nutzer, Sitzung 20): "moechte ich auf
                            # Crystallite Alloy klicken und dann Crystallite
                            # Alloy Reaction Formula ins Clipboard bekommen."
                            # Die Run-Zahlen daneben tun das seit Sitzung 8;
                            # den Namen gab es nur ueber das Rechtsklick-Menue,
                            # und das findet man nicht.
                            _bp_nm = self._bp_name_fuer(
                                self._bp_basisname(a.get("tid"), a.get("name")),
                                a.get("activity"))
                            # "JOBS" UND "RUNS" STATT "BLUEPRINTS" (emm1038,
                            # Nutzer 26.11.2026: er las "10 blueprints 10x 3"
                            # als EINEN Job je Charakter; "ja benennen um auf
                            # Jobs und Runs"). Jede Blaupause hier ist ein
                            # gleichzeitiger Job.
                            # NOCH EINMAL UMBENANNT (emm1176, Nutzer
                            # 02.12.2026: "irgendwie verwirrt das immer noch
                            # nenne den button bitte (Anzahl) Copy BP") - der
                            # Knopf sagt jetzt, was er TUT: den Namen der
                            # Blaupause kopieren; die Zahl bleibt die Zahl
                            # der gleichzeitigen Jobs.
                            # DER NAME SELBST IST DER KNOPF (emm1304, Nutzer
                            # 07.12.2026: "jeder Blueprint, ERZ Reaction name
                            # soll der Amber knopf sein. beim draufklicken auf
                            # den namen wird schon kopiert, somit braucht es
                            # bei den anderen wie component endprodukte
                            # reactoions usw, gar kein Copy BP knopf mehr").
                            # Der Knopf "n Copy BP" ist weg; die Zeile traegt
                            # `ROLLE_NAMENSKNOPF`, gezeichnet und geklickt
                            # wird ueber `mw_basis.NamensKnopf`. Die Zahl der
                            # gleichzeitigen Jobs steht weiter vor jeder
                            # Run-Zahl ("10x").
                            # GEDECKT = GESPERRT (emm1244, Nutzer 04.12.2026:
                            # "Sobald ESI alle jobs getracket und zugewiesen
                            # hat gruener Dot/blauer dott darf ich die kopier
                            # Buttons nicht mehr benutzen duerfen") gilt auch
                            # fuer den Namen: "aus" = grau und ohne Klick.
                            iit.setData(0, ROLLE_NAMENSKNOPF,
                                        "aus" if _ged820 else "an")
                            # DIE NICHT VERPLANTEN KOPIEN STEHEN NUR IM
                            # TOOLTIP (emm538, Nutzer: "nur bei mouse over
                            # nicht fix irgendwo hin hauen") - wer 1 Original
                            # und 2 angefangene Kopien hat, sieht hier, warum
                            # nur ein Job geplant ist.
                            _aus538 = (getattr(self, "_bd_bp_kopien_aus", None)
                                       or {}).get(a.get("tid"))
                            # (emm1306, sein Bild 08.12.2026: derselbe
                            # Tooltip sagte "Click on the name copies ..."
                            # UND "nothing left to copy or start here") -
                            # der Klick-Satz steht nur noch an einer Zeile,
                            # deren Name wirklich klickbar ist.
                            _tip1304 = (
                                ("" if _ged820 else
                                 _txt("Click on the name copies the blueprint "
                                      "name:") + f"\n{_bp_nm}")
                                + (("\n" + _txt(
                                    "Only {b} original(s) planned - {k} started "
                                    "copy(ies) are left out: a job on a small copy "
                                    "would not start in game.").format(
                                        b=_aus538[0], k=_aus538[1]))
                                   if _aus538 else "")
                                + _bp_tip820).lstrip("\n")
                            iit.setToolTip(0, (iit.toolTip(0) + "\n\n"
                                               if iit.toolTip(0) else "")
                                           + _tip1304)
                            # AUCH DER NAMENS-KNOPF MERKT DIE ZUORDNUNG
                            # (emm402): je Kopien-Groesse ein Klick - wie
                            # die amber Runs-Knoepfe daneben.
                            iit.setData(0, Qt.UserRole + 9,
                                        [(int(a.get("tid") or 0), int(_r9),
                                          a.get("activity") in (9, 11))
                                         for _r9, _a9 in _gruppen])
                            for _r, _anz in _gruppen:
                                _mal = QLabel(f"{_anz}\u00d7")
                                _mal.setStyleSheet(
                                    f"color:{_bp_text820}; font-weight:700;")
                                _cl.addWidget(_mal)
                                _b = QPushButton(str(_r))
                                _b.setCursor(Qt.PointingHandCursor)
                                _b.setMinimumHeight(24)
                                _b.setToolTip(
                                    (_txt("{n} blueprints with {r} runs each.")
                                     if _anz != 1 else
                                     _txt("{n} blueprint with {r} runs.")).format(n=_anz, r=_r)
                                    + _txt("\nClick copies {r} \u2013 paste it into the "
                                           "\u201eRuns\u201c field in game (Ctrl+V).").format(r=_r)
                                    + _bp_tip820)
                                _b.setStyleSheet(
                                    f"QPushButton{{background:{theme.PANEL2}; "
                                    f"border:1px solid {_bp_rand820}; "
                                    f"color:{_bp_text820}; border-radius:{theme.RAD_KLEIN}; "
                                    f"padding:0px 10px; font-weight:700;}}"
                                    f"QPushButton:hover{{border-color:"
                                    f"{theme.AMBER}; background:{theme.PANEL};}}")
                                # DER KLICK WIRD GEMERKT (Stufe B, 21.09.2026).
                                # Er kopiert weiterhin nur die Zahl; zusaetzlich
                                # haelt das Tool fest, WELCHE Zeile welches
                                # Plans du gerade ins Spiel uebertraegst. Das
                                # ist die einzige Stelle, an der diese
                                # Zuordnung ueberhaupt entstehen kann - ESI
                                # liefert sie nicht.
                                # `activity` statt `stage`: die Unrefined-Stufe
                                # ist ebenfalls eine Reaktion (9/11), heisst
                                # aber nicht "reaction_x".
                                _b.clicked.connect(
                                    lambda _c=False, _v=_r, _n=a["name"],
                                    _t=a.get("tid"), _ak=a.get("activity"): (
                                        self._copy_runs_value(_v, _n),
                                        self._run_klick_merken(
                                            _t, _v, _ak in (9, 11))))
                                _b.setEnabled(not _ged820)     # emm1244
                                _cl.addWidget(_b)
                                _rl1038 = QLabel(_txt("runs each"))
                                _rl1038.setStyleSheet(f"color:{_bp_text820};")
                                _cl.addWidget(_rl1038)
                            _cl.addStretch()
                            # Der Text steckt jetzt IM Widget - die Spalte
                            # selbst leeren, sonst stuende er doppelt da.
                            iit.setText(2, "")
                            # NUTZER (zweimal gemeldet): "Knoepfe sind unten
                            # leicht abgeschnitten." Erster Versuch war eine
                            # GERATENE feste Hoehe (30 px) - zu knapp.
                            # Jetzt MESSEN statt raten: das fertige Widget
                            # nach seiner eigenen Wunschhoehe fragen und
                            # etwas Luft draufgeben. Damit passt es auch,
                            # wenn sich Schriftgroesse oder Knopf-Rahmen
                            # spaeter aendern.
                            # DRITTER ANLAUF (Nutzer, 15.09.2026: "der Rahmen
                            # ist an der Unterkante etwas abgeschnitten").
                            # Mehr Luft UND dieselbe Hoehe fuer Spalte 0 -
                            # dort sitzt seit heute der Rahmen um den
                            # Formel-Namen, und die Zeilenhoehe richtet sich
                            # nach der GROESSTEN Wunschhoehe der Zeile.
                            # VIERTER ANLAUF (emm576): feste Knopfhoehe.
                            _hoehe = self._knopf_hoehe_fest(_cw)
                            iit.setSizeHint(2, QSize(0, _hoehe))
                            iit.setSizeHint(0, QSize(0, _hoehe))
                            tbl.setItemWidget(iit, 2, _cw)
                    except Exception:
                        pass       # Knoepfe sind Komfort, nie kritisch
                # ---- CHARAKTER-ZEILE: PUNKT STATT KAESTCHEN, GEDIMMT -------
                # Dieselbe Regel wie eine Ebene tiefer, damit die Zeile nicht
                # das Gegenteil ihrer eigenen Kinder behauptet.
                # WELCHER PUNKT: laeuft auch nur EINE Position noch, ist der
                # Charakter nicht fertig - dann der Lauf-Punkt. Gruen erst,
                # wenn wirklich alles geliefert ist. Die vorsichtigere
                # Aussage gewinnt (Regel 3).
                if _c_items > 0 and _c_zustand == _c_items:
                    # KAESTCHEN BLEIBT - wie bei den Positionen darunter
                    # (Nutzer-Entscheid 21.09.2026, s. aa384). Es waere
                    # inkonsequent und in der Praxis muehsam, wenn man jede
                    # Position einzeln abhaken muesste, aber nicht mehr den
                    # ganzen Charakter auf einmal: der Sammel-Haken zieht die
                    # Positionen mit, und genau darueber gibt die
                    # Reservierung ihr Material frei.
                    # MOMA HAKT DEN CHARAKTER SELBST AB (emm1244, Nutzer
                    # 04.12.2026: "MoMa darf einen Hacken selber setzen, und
                    # zwar wenn alle Items eines Charakters in Bauschleife
                    # oder fertig sind ESI getracket hat. Dann darf MoMa die
                    # Charaktername Checkbox abhacken"). ERSETZT fuer die
                    # Charakterzeile den Entscheid vom 21.09.2026 ("leer, nie
                    # vorgehakt"). Der Haken wird bei jedem Aufbau aus dem
                    # ESI-Stand ABGELEITET, nicht gespeichert - faellt ein
                    # Job weg, ist er beim naechsten Aufbau wieder leer.
                    # (emm1254) nicht, solange an einer Position noch Runs
                    # nachzufahren sind ("+n to run").
                    if not _c_nachlauf1254:
                        if citem.checkState(0) != Qt.Checked:
                            citem.setCheckState(0, Qt.Checked)
                            _apply_struck(citem)
                            self._bd_char_auto_haken.add(_ckey_char)
                    citem.setIcon(0, icons.lauf_punkt() if _c_laeuft
                                  else icons.gruener_punkt())
                    # TOOLTIP AUF DEM PUNKT (emm697, Nutzer 25.10.2026: "ich
                    # wuensche mir ebenfalls so ein Tooltipp wenn ein gruener
                    # oder blauer Dot bei einem Charakter Namen erscheint") -
                    # dieselbe Regel wie beim Haken einer Position eine Ebene
                    # tiefer (Zeile ~10335): HANDLUNG ZUERST, nichts geraten -
                    # die Zahlen kommen aus denselben Zaehlern, die den Punkt
                    # selbst gesetzt haben (_c_items/_c_zustand/_c_laeuft).
                    _c_fertig_n = _c_zustand - _c_laeuft
                    _c_tip = _txt(
                        "Nothing to do for {name} in this stage – all "
                        "{n} position(s) are covered: {done} delivered or "
                        "ticked, {run} still in the build queue. The "
                        "checkbox above moves them all together."
                    ).format(name=cmap.get(cid, str(cid)), n=_c_items,
                             done=_c_fertig_n, run=_c_laeuft)
                    _alt_c_tip = citem.toolTip(0)
                    citem.setToolTip(0, (_alt_c_tip + "\n\n" + _c_tip)
                                     if _alt_c_tip else _c_tip)
                    _dim_c = QColor(theme.MUTED)
                    for _c_cc in range(tbl.columnCount()):
                        citem.setForeground(_c_cc, _dim_c)
                elif _c_items > 0:
                    # SPERRE GEGEN VERFRUEHTEN HAKEN (emm698, Nutzer
                    # 25.10.2026: "ein Charakter darf keinen gruenen Haken
                    # von mir erhalten koennen solange er nicht alle seine
                    # aufgefuehrten Runs mit gruenem oder blauem Dot ESI
                    # gecheckt bekommen hat" - ausgeloest durch Fredy, der in
                    # einer Stufe trotz zwei offener Positionen ohne Dot
                    # einen Haken zeigte). Das Kaestchen oben (Zeile ~9751)
                    # ist IMMER anklickbar gesetzt - das erlaubte einen
                    # Haken, den die Positionen darunter gar nicht decken.
                    # Jetzt: solange nicht JEDE Position einen Zustand hat
                    # (ESI-Dot oder eigener Haken), bleibt die Charakter-
                    # Zeile unbestaetigt UND nicht anklickbar - ein alter,
                    # gespeicherter Haken aus der Zeit vor dieser Sperre
                    # wird dabei ebenfalls zurueckgesetzt (er waere sonst
                    # eine Zusage, die die Positionen darunter nicht halten).
                    citem.setFlags(citem.flags() & ~Qt.ItemIsUserCheckable)
                    citem.setCheckState(0, Qt.Unchecked)
                    _c_offen_n = max(0, _c_items - _c_zustand)
                    citem.setToolTip(0, _txt(
                        "Open {name} with the arrow and tick the lines "
                        "below – {offen} of {n} are still open. This line "
                        "can only be ticked once all of them have a tick or "
                        "an ESI dot."
                    ).format(name=cmap.get(cid, str(cid)), offen=_c_offen_n,
                             n=_c_items) + "\n\n"
                        + _txt(self.RUNPLAN_ABLAUF_TIP))
                stage_item.addChild(citem)
                _stage_citems.append(citem)
            # ---- FERTIGE STUFE: ZUGEKLAPPT, ABER VOLLSTAENDIG -------------
            # NUTZER (Sitzung 14): "wie koennte man die darstellung schoener
            # machen fuer fertige Runs? aktuell kann ich da immernoch haken
            # setzen und es sieht aus als gaebe es noch was zu tun bei 2-4",
            # dazu "am liebsten solls weg sein. ich will wenn ich reactions
            # gemacht habe nurnoch komponents sehen" - und, wichtiger:
            # "imprinzip wird nie etwas mehr ausgeblendet nurnoch gedimmt".
            #
            # BEIDES ZUSAMMEN heisst ZUKLAPPEN, nicht wegnehmen (sein
            # Entscheid: "Zugeklappt - ein Klick holt alles zurueck"). Die
            # Charakter-Zeilen, die Item-Zeilen und ihre Material-Unterzeilen
            # bleiben also ALLE erhalten; die Stufe faltet sich nur auf ihre
            # Kopfzeile zusammen. So sieht er beim Arbeiten nur die offene
            # Stufe, kann aber jederzeit nachschlagen, was er gebaut hat und
            # was es gebraucht hat.
            #
            # WANN IST EINE STUFE FERTIG: wenn JEDE ihrer Positionen einen
            # Zustand hat - ESI-belegt (gebaut oder in der Bauschleife) oder
            # vom Nutzer selbst abgehakt. Bewusst NICHT "keine Zeilen mehr
            # da": seit dieser Sitzung wird nichts mehr ausgeblendet, es gibt
            # also immer Zeilen. Die alte Bedingung waere still nie wieder
            # wahr geworden - eine Zusage, die niemand mehr haelt.
            #
            # `_stage_items > 0` ist Absicht: eine Stufe ohne jede Position
            # ist nicht "fertig", sondern leer. Ohne die Bedingung bekaeme
            # sie faelschlich einen Haken.
            # ALLE POSITIONEN ABGEDECKT - aber "abgedeckt" heisst nicht
            # "fertig": laufende Jobs zaehlen mit, sind aber noch im Bau.
            _stufe_abgedeckt = (_stage_items > 0
                                and _stage_erledigt == _stage_items)
            # ECHT FERTIG ist die Stufe nur ohne laufende Position.
            _stufe_fertig = _stufe_abgedeckt and _stage_laeuft == 0
            # emm433: fertig + noch etwas abzuholen = "Bereit zum Ausliefern"
            # (bleibt farbig, es gibt noch zu tun); fertig + alles abgeholt
            # = "Erledigt", die ganze Stufe grau (Nutzer: "somit ist immer
            # nur das farbig, was zu erledigen gilt").
            from .mw_helpers import stufe_status
            _stufe_status = stufe_status(_stufe_abgedeckt, _stage_laeuft,
                                         _stage_bereit)
            # (emm1313) DIE GANZE STUFE: fertig, wenn ihr laengster laufender
            # Job fertig ist - der Kopf zeigt dessen Restzeit, seit emm1315
            # MIT dessen Start, also mit Balken (sein Bild vom Stufen-Kopf:
            # "das ist kein Fortschritsbalken wie in Industry Jobs, das ist
            # einfach eine Zahl").
            if _stage_rest1313 is not None:
                stage_item.setData(3, ROLLE_REST, _stage_rest1313)
                self._sched_rest_breite(tbl)
            if _stufe_abgedeckt:
                if _stufe_fertig:
                    stage_item.setText(0, f"\u2713  {label}" + (
                        "  (" + _txt("Ready to deliver") + ")"
                        if _stufe_status == "bereit" else
                        "  (" + _txt("Completed") + ")"))
                    # DER ZEIT-REGLER WEICHT DER MELDUNG: eine fertige Stufe
                    # stellt niemand mehr ein, und die Zeile soll sagen, was
                    # sie geschafft hat - nicht, was man haette einstellen
                    # koennen.
                    tbl.removeItemWidget(stage_item, 2)
                    stage_item.setText(2, _txt("finished \u00b7 {n} position(s) "
                                               "completed").format(
                                                   n=_stage_erledigt))
                else:
                    # IM BAU: derselbe Punkt und dieselbe Farbe wie bei den
                    # laufenden Kindzeilen - sonst sagt die Stufe etwas
                    # anderes als das, was darunter steht.
                    stage_item.setText(0, f"\u25cf  {label}")
                    stage_item.setText(2, _txt(
                        "in build \u00b7 {n} of {ges} position(s) running").format(
                        n=_stage_laeuft, ges=_stage_items))
                # DAUER RAUS: die Stufenzeit ist die GEPLANTE Dauer. In einer
                # fertigen Stufe liest man sie als "so lange dauert es noch" -
                # und genau das waere gelogen. Sie bleibt im Tooltip.
                stage_item.setToolTip(3, _txt("Planned duration of this stage "
                                              "was {d}.").format(
                                                  d=self._fmt_dur(dur)))
                stage_item.setText(3, "")
                stage_item.setText(4, "")     # Item-Art: hier ohne Belang
                _bg_f = QColor(stage_color); _bg_f.setAlpha(12)
                for _c_f in range(5):
                    stage_item.setBackground(_c_f, QBrush(_bg_f))
                    stage_item.setForeground(_c_f, QColor(theme.MUTED))
                # CYAN_RUN, nicht CYAN: die laufenden Kindzeilen nutzen
                # denselben Ton (icons.lauf_punkt -> theme.CYAN_RUN,
                # Nutzer-Entscheid Sitzung 14). Dieselbe Aussage, dieselbe
                # Farbe - sonst haette "laeuft" zwei Erscheinungsbilder.
                _stufe_farbe = (QColor(theme.GREEN) if _stufe_fertig
                                else QColor(theme.CYAN_RUN))
                stage_item.setForeground(0, _stufe_farbe)
                stage_item.setForeground(2, _stufe_farbe)
                # GANZ GRAU NUR BEI "ERLEDIGT" (emm752, Nutzer 29.10.2026,
                # woertlich): "ich habe mal gesagt Run Kathegorien ausgrauen
                # wenn alle runs in produktion sind also laufende
                # Bauschleifen,.. das finde ich jetzt doch doof, bitte erst
                # ausgrauen wenn alles fertig geliefert". Das nimmt emm699
                # (25.10.2026, "ja gerne") ZURUECK und stellt den
                # emm433-Stand wieder her: eine Stufe im Bau behaelt ihren
                # CYAN_RUN-Punkt und Text ("in build · n of m running"),
                # grau wird sie erst, wenn alles GELIEFERT ist ("erledigt");
                # "bereit" (gebaut, nicht abgeholt) bleibt farbig - da ist
                # noch etwas zu tun. Die UserRole+11-Markierung war von
                # emm699 nie beruehrt - b6374/b19910 pruefen die Bedeutung,
                # nicht die Farbe.
                if _stufe_status == "erledigt":
                    # ALLES GRAU: Text, Hintergrund, Symbol - keine Farbe mehr.
                    for _c_g in range(tbl.columnCount()):
                        stage_item.setForeground(_c_g, QColor(theme.MUTED))
                        stage_item.setBackground(_c_g, QBrush())
                    try:
                        _ic_g = stage_item.icon(0)
                        if not _ic_g.isNull():
                            stage_item.setIcon(0, QIcon(_ic_g.pixmap(18, QIcon.Disabled)))
                    except Exception:
                        pass
                    for _cf_g in _stage_citems:
                        for _c_g in range(tbl.columnCount()):
                            _cf_g.setForeground(_c_g, QColor(theme.MUTED))
                    stage_item.setData(0, Qt.UserRole + 11, "erledigt")
                elif _stufe_status == "bereit":
                    stage_item.setData(0, Qt.UserRole + 11, "bereit")
            # DIE ZAEHL-ZEILE IST WEG (Nutzer, Sitzung 14). Sie war das
            # Gegenstueck zum Ausblenden ("Regel 6: nichts verschwindet
            # spurlos") - sie fasste zusammen, was der Baum nicht mehr zeigte.
            # Seit nichts mehr ausgeblendet wird, steht jede Position wieder
            # selbst da, gedimmt und mit Punkt. Eine Zusammenfassung von
            # Zeilen, die daneben vollstaendig sichtbar sind, waere eine
            # zweite Wahrheit ueber dieselbe Sache.
            #
            # ZUGEKLAPPT, WENN FERTIG - offene Stufen bleiben offen.
            # AUFKLAPP-ZUSTAND DER CHARAKTER-ZEILEN (Nutzer-Screenshot,
            # Sitzung 14: "wo gibts jetzt da gruene punkte?"). Bei einer
            # OFFENEN Stufe bleiben sie zu wie bisher - dort zaehlt die
            # Uebersicht. Bei einer FERTIGEN Stufe ist es umgekehrt: sie ist
            # ohnehin zugeklappt, und wer sie aufklappt, will genau EINES
            # sehen - was gebaut wurde und was es gebraucht hat. Blieben die
            # Charakter-Zeilen dann auch noch zu, muesste er zweimal
            # aufklappen, um die Punkte ueberhaupt zu finden. Genau daran ist
            # er haengengeblieben.
            # ZUKLAPPEN HAENGT AN "ABGEDECKT", NICHT AN "FERTIG": eine Stufe
            # im Bau hat nichts zu tun und soll zu bleiben - genau so hat der
            # Nutzer sie gesehen ("die Ueberkategorie davon, wenn zugeklappt").
            # Haenge das Zuklappen an _stufe_fertig, klappte sie ploetzlich auf.
            # WAS DER NUTZER SELBST GEKLAPPT HAT, GEWINNT (`_klapp_vorher`,
            # s. oben): die Vorgabe gilt nur fuer Zeilen, die er nie
            # angefasst hat. Sonst klappte jeder Neuaufbau - und den loest
            # schon eine geaenderte Zielzeit aus - seine offene Zeile wieder
            # zu ("dann laedt es auch keine Runs").
            for _cf in _stage_citems:
                _k_cf = str(_cf.data(0, Qt.UserRole + 6) or "")
                _cf.setExpanded(bool(_klapp_vorher.get(_k_cf,
                                                       _stufe_abgedeckt)))
                # AUFGEKLAPPTE RUN-ZEILE BLEIBT AUF (emm400, Nutzer:
                # "Runplaner bei aufgeklappten Runs per character ist am
                # meisten betroffen"): gemerkt war der Klapp schon
                # (UserRole+6 -> _bd_sched_klapp), wiederhergestellt nie.
                # HIER und nicht beim addChild: setExpanded wirkt erst,
                # wenn die Zeile im Baum haengt (b102 war sonst rot).
                for _jx in range(_cf.childCount()):
                    _it_x = _cf.child(_jx)
                    _k_x = str(_it_x.data(0, Qt.UserRole + 6) or "")
                    if _k_x and _klapp_vorher.get(_k_x):
                        _it_x.setExpanded(True)
            # de_scan5: aus - interner Klapp-Schluessel, nie sichtbar
            stage_item.setExpanded(bool(_klapp_vorher.get(
                "stufe|" + str(stage), not _stufe_abgedeckt)))   # emm400
            # de_scan5: an
            if stage == _ub_nach:
                _unref_block()
        # ---- ℹ NICHT EINGEPLANT: Kauf billiger / Bestand deckt --------------
        # Nutzer-Fall Magpulse Thruster: eine baubare Komponente fehlte im
        # Runplaner und sah "vergessen" aus - in Wahrheit hatte der Plan sie
        # als KAUF eingestuft (Markt billiger als Bauen) bzw. der Bestand
        # deckte sie. Der Runplaner zeigte bisher NUR Bau-Zeilen; jetzt sagt
        # er ausdrücklich, was er bewusst NICHT einplant und warum - dieselbe
        # Ehrlichkeits-Regel wie die Swing-Trichterzeile.
        _built_tids = {a["tid"] for a in res["assignments"]}
        # Herkunft auch HIER ausweisen (Nutzer-Auftrag Punkt 2): „durch Bestand
        # gedeckt" ist eine andere Aussage, je nachdem ob die Zahl aus ESI, aus
        # einer eingefügten Liste oder aus der Job-Pipeline stammt.
        _src_map = getattr(self, "_bd_stock_src", None) or {}

        def _why_for(_tid, _kind):
            if _kind != "stock":
                return _txt("BUY \u2013 market cheaper than building "
                            "(is on the shopping list)")
            _i = _src_map.get(_tid) or {}
            if _i.get("src") == "manuell":
                return _txt("covered by PASTED stock ( Materials tab) \u2013 "
                            "nothing to do")
            if _i.get("job") and not _i.get("esi"):
                return _txt("covered by the pipeline (running/finished jobs) \u2013 "
                            "nothing to do")
            return _txt("covered by ESI stock \u2013 nothing to do")
        _info = [(_i, q, _why_for(_i, k)) for _i, q, k in
                 self._unscheduled_build_items(
                     plan, _built_tids,
                     # NICHT is_manufactured: das deckt nur MANUFACTURING ab
                     # und haette jede Reaktion aus dem "Nicht eingeplant"-
                     # Segment verschwinden lassen - obwohl der Plan sie
                     # bewusst kauft statt sie zu fahren. Genau die Zeile
                     # will der Nutzer sehen. Reaktionen sind selbst
                     # herstellbar, also gehoeren sie hier hin.
                     self._bd_producible_fn(recipes))]
        if _info:
            _ihdr = QTreeWidgetItem(
                [_txt("\u2139  Not planned \u2013 buying cheaper / stock covers ")
                 + _txt("({n} buildable items)").format(n=len(_info)), "", "", "", ""])
            _f = _ihdr.font(0); _f.setBold(True); _ihdr.setFont(0, _f)
            _mut = QColor(theme.MUTED)
            _ihdr.setForeground(0, _mut)
            _ihdr.setToolTip(0, _txt(
                "Buildable items the plan DELIBERATELY does not build: either buying "
                "at the current hub is cheaper than building (then they are on the "
                "shopping list), or your stock (incl. pipeline) covers the need. If "
                "an item you expected is missing here, THAT is the answer - not the "
                "plan forgetting it."))
            _shown = 0
            for _tid, _q, _why in _info:
                if _shown >= 40:
                    _more = QTreeWidgetItem(
                        [_txt("\u2026 and {n} more").format(n=len(_info) - _shown),
                         "", "", "", ""])
                    _more.setForeground(0, _mut)
                    _ihdr.addChild(_more)
                    break
                _iit = QTreeWidgetItem(
                    [names.get(_tid, f"#{_tid}"),
                     f"{_q:,}".replace(",", "'"), _why, "", ""])
                _iit.setTextAlignment(1, Qt.AlignCenter)
                for _c in range(3):
                    _iit.setForeground(_c, _mut)
                _ihdr.addChild(_iit)
                _shown += 1
            tbl.addTopLevelItem(_ihdr)
            # de_scan5: aus - interner Klapp-Schluessel, nie sichtbar
            _ihdr.setData(0, Qt.UserRole + 6, "stufe|info")
            _ihdr.setExpanded(bool(_klapp_vorher.get("stufe|info", False)))
            # de_scan5: an

        # --- SCIENCE-STUFEN: Kopieren + Invention (emm411, Nutzer "jaa";
        # Discord Robust: "adding the Invention into the build planner").
        # REINE ANZEIGE (v1, ohne Haken): nichts wird gespeichert, der Block
        # laesst sich rueckstandsfrei wieder ausbauen. Zahlen aus DERSELBEN
        # Quelle wie die Invention-Karte (_bd_invention_needs +
        # industry.kopien_aufteilung) - keine zweite Rechnung (Regel 9).
        # ANS ENDE gestellt (nach allen Stufen und der Info-Zeile): die
        # Stufen-Positionen (b7u: Repro = topLevelItem(0)) bleiben unberuehrt.
        try:
            self._science_block(tbl, names, _klapp_vorher)
        except Exception as _sb_e:
            self._log_exception("Runplaner: Science-Block", str(_sb_e))
        # ZUSATZKOPIEN (emm1123): jetzt stehen Planer- UND Forschungs-
        # Eingabe dieses Laufs - Vorschlag pruefen, bei Aenderung einmal
        # neu aufbauen.
        try:
            self._zusatz_pruefen()
        except Exception as _zp_e:
            self._log_exception("Runplaner: extra copies", str(_zp_e))
        tbl.blockSignals(False)
