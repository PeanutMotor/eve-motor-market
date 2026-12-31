"""Das Bauplan-Fenster selbst: `_show_build_detail` (5'461 Zeilen).

Schnitt 3 der main_window-Zerlegung (Sitzung 10) und mit Abstand der
groesste Brocken - die Methode war allein rund ein Fuenftel des
Methodencodes im Hauptfenster (Messung aus Sitzung 8, `kennzahlen.py`).

Der Rumpf ist WOERTLICH aus main_window.py verschoben, kein Zeichen
geaendert. Fuer den Nutzer aendert sich dadurch NICHTS - der Dialog sieht
aus und rechnet wie vorher; der Schnitt macht nur kuenftige Aenderungen
schneller und weniger fehleranfaellig.

Die Methode greift per `self.` auf 58 weitere MainWindow-Methoden und
82 Attribute zu; das loest sich zur Laufzeit an der zusammengesetzten
Klasse auf. Direkte `MainWindow.`-Bezuege gibt es KEINE (vorher per AST
geprueft), deshalb konnte alles unveraendert umziehen.

Die Tab-Fueller des Dialogs stehen weiter in `mw_bauplan_tabs.py`
(Schnitt 1), die Werkzeug-Fenster Optimierer/Leiter in `mw_optimizer.py`
(Schnitt 2). `open_build_detail` - der RECHNENDE Vorlauf, der die Optionen
je Stufe zusammenstellt - ist bewusst in main_window.py geblieben.
"""
from PySide6.QtCore import Qt, QSize, QTimer
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFrame, QGridLayout,
                               QHBoxLayout, QLabel, QMessageBox, QPushButton,
                               QScrollArea, QSpinBox, QSplitter, QTableWidget,
                               QTabWidget, QVBoxLayout, QWidget)

from .. import config, esi, industry, reprocess, store
from ..workers import Worker
from . import icons
from ..sprache import t
from . import theme
from .cockpit import LadeRing
from .mw_basis import (tippen_ohne_stern, combo_index_von, FensterVorneHalter, IskGroupedSpin, IskMillionSpin,
                       MinimizableDialog, combos_ohne_mausrad, isk, ohne_rad_sperre,
                       tab_icon, tab_icon_at)


# CORP-ROLLEN KURZ MERKEN (Nutzer-fehler.log 30.09.2026 19:42:50: zweimal
# hintereinander "420" fuer alle neun Charaktere in derselben Sekunde).
# Beim Oeffnen eines Bauplans fragen ZWEI Hintergrund-Jobs gleichzeitig die
# Rollen ab - der Bestands-Job (`_corp_bau_daten`) und der Blaupausen-Cache
# (`_corp_blaupausen`). Ein Lock laesst den zweiten auf den ersten warten,
# danach kommt er aus diesem Speicher. Nur ERFOLGREICHE Abrufe werden
# gemerkt; Rollen aendern sich selten, 5 min sind kurz genug.
from .mw_helpers import bestand_einmal as _mwh_bestand_einmal
import threading as _threading
_ROLLEN_LOCK = _threading.Lock()
# ESI-TAKT IM OFFENEN BAUPLAN: 10 MINUTEN (emm1379, Nutzer 12.12.2026: "der
# alle 5 minuten ESI abruf im Baulan ist mir zu oft, mache bitte nur alle 10
# minute, sonst muss ich alle 5 minuten immer paar sekunde warten bis ich was
# klicken kann wieder das nervt ein wenig"). ERSETZT seinen Wunsch vom
# 23.10.2026 ("mind alle 5 min", emm629). EINE Zahl fuer BEIDE Takte des
# Fensters - Bestand/Blaupausen (`_bd_live_poll`) und Jobs (`_nach_timer`);
# sie feuern als Paar und rechnen den Plan danach neu (das ist das Warten).
BD_ESI_TAKT_MS = 600_000
_ROLLEN_STAND = {}                 # (client_id, char_id) -> (ts, rollen)
ROLLEN_GUELTIG_SEK = 300


def _ist_limit_fehler(exc):
    """420 (ESI-Fehlerbudget aufgebraucht) oder 429 (zu viele Anfragen)."""
    _rs = getattr(exc, "response", None)
    return getattr(_rs, "status_code", None) in (420, 429)


class BauplanFenster:
    """Mixin: der Bauplan-Dialog (`_show_build_detail`)."""

    # Abstand zwischen den Karten des Invention-Reiters (emm1483).
    INV_KARTEN_ABSTAND = 18

    @staticmethod
    def bd_gebuehren_hinweis(settings):
        """Warnzeile, wenn MoMa KEINE Gebuehrendaten der Charaktere hat -
        sonst "" (emm567).

        NUTZER 16.10.2026: "der Bauplan sollte lieber eine Meldung abgeben,
        dass kein Verkaufscharakter gewaehlt ist" - und: "ja moma soll den
        guenstigsten Charakter vorwaehlen, dann braucht es aber auch kein
        Nachfragen". Also: sind Daten da, waehlt MoMa still den
        guenstigsten (`_best_sell_char`), keine Zeile. Fehlen sie, kann MoMa
        gar keinen waehlen und rechnet mit den GLOBALEN Saetzen aus den
        Einstellungen (ab Werk 7,5 % + 3 %, ohne Skills) - das nennt diese
        Zeile, mit den Saetzen, die wirklich gelten. Bis 1.1.4 stand das nur
        als amberfarbenes "- global - (skills not loaded)" im kleinen Feld
        "via:" und im Tooltip.
        """
        from ..sprache import t as _txt
        s = settings or {}
        if s.get("char_fees"):
            return ""
        try:
            _tax = float(s.get("sales_tax_pct", 0) or 0)
            _br = float(s.get("broker_fee_pct", 0) or 0)
        except (TypeError, ValueError):
            _tax = _br = 0.0
        return _txt(
            "\u26a0 No sell character: character fees are not loaded, so sales "
            "tax and broker fee use the global rates from the settings "
            "({tax} % + {broker} %). With trained skills the profit shown here "
            "is likely too low. Settings \u2192 \u201eFind the best character "
            "automatically\u201c."
        ).format(tax=f"{_tax:g}", broker=f"{_br:g}")

    # ------------------------------------------------ Build in parallel (emm1094)
    def _ende_me_in_opts(self, type_id):
        """Die ME des Endprodukts (`_bd_me`) in die RECHNUNG - EINE Stelle
        (emm1462). `me_map` entsteht nur beim Oeffnen (`_bau_me_maps`);
        wer `_bd_me` danach aendert, muss sie nachziehen. Vier Stellen
        taten das je fuer sich: getippte ME und T1-Vorbelegung OHNE Rig und
        Rollenbonus der Struktur (gemessen: ME 5 mit Rig 2 % + Rolle 1 %
        rechnete mit 5,0 statt 7,83 - der Plan kaufte bis zum naechsten
        Oeffnen zu viel), die ESI-Werte der eigenen Kopie gar nicht.
        Nutzer 16.12.2026: "Ja, so bauen". Dieselbe Formel wie
        `_bau_me_maps`. -> True, wenn sich die Rechen-ME geaendert hat."""
        opts = getattr(self, "_bd_opts", None)
        if not isinstance(opts, dict):
            return False
        vorher = (opts.get("me"), (opts.get("me_map") or {}).get(type_id))
        me = float(getattr(self, "_bd_me", 0) or 0)
        opts["me"] = me                # Rueckfall: nur Blaupausen-ME
        mm = opts.get("me_map")
        if isinstance(mm, dict) and type_id in mm:
            mm[type_id] = industry.me_invented_pct(
                me, (opts.get("rig_me_map") or {}).get(type_id, 0) or 0,
                (opts.get("ec_me_map") or {}).get(type_id, 0) or 0)
        return vorher != (opts.get("me"),
                          (opts.get("me_map") or {}).get(type_id))

    def _parallel_ids(self):
        """ids der Plaene, die gerade gleichzeitig gebaut werden - nur die,
        die es noch gibt und die nicht abgeschlossen sind."""
        # (emm1096) AUFGETAUT = RAUS: ein aufgetauter Plan rechnet seine Runs
        # wieder um, seine feste Zuteilung gilt dann nicht mehr - er gibt
        # Rollen und Blaupausen frei.
        da = {str(p.get("id")) for p in (self.settings.get("bau_saved_plans") or [])
              if isinstance(p, dict) and not p.get("done_manual")
              and p.get("frozen")}
        return [x for x in (str(y) for y in (self.settings.get("bau_parallel") or []))
                if x in da]

    @staticmethod
    def _parallel_waehlbar(p):
        """Darf dieser Plan gleichzeitig gebaut werden? Nur eingekauft und
        eingefroren, nicht abgeschlossen (emm1095)."""
        return bool(isinstance(p, dict) and p.get("frozen")
                    and not p.get("done_manual"))

    def _parallel_belegt(self):
        """(Rollen, Blaupausen), die ANDERE gleichzeitig gebaute Plaene
        belegen - aus Sicht des gerade offenen Plans."""
        from .mw_helpers import parallel_belegt
        # (emm1105) OHNE die Bedingung "Fenster steht schon": die Rollen
        # werden gesetzt, BEVOR das Fenster gebaut ist.
        offen = getattr(self, "_bd_open_plan_id", None)
        return parallel_belegt(self.settings.get("bau_saved_plans") or [],
                               self._parallel_ids(), ausser=offen)

    def _parallel_cap_fuer_plan(self, cap):
        """Blaupausen-Stueckzahlen fuer den Run planner des offenen Plans:
        eigene Zuteilung, sonst Besitz minus das von anderen Reservierte."""
        from .mw_helpers import parallel_cap
        ids = self._parallel_ids()
        if not ids:
            return cap
        offen = getattr(self, "_bd_open_plan_id", None)
        eigene = None
        if offen is not None and str(offen) in ids:
            p = next((x for x in (self.settings.get("bau_saved_plans") or [])
                      if str(x.get("id")) == str(offen)), None)
            eigene = {int(a): int(b) for a, b in
                      ((p or {}).get("bp_res") or {}).items()}
        _rollen, fremde = self._parallel_belegt()
        return parallel_cap(cap, eigene, fremde)

    def _parallel_fest_lauf(self, jobs, chars):
        """(jobs, chars, kwargs) aus der festgeschriebenen Eingabe des
        offenen Plans - None, wenn er nicht gleichzeitig gebaut wird oder
        seine feste Eingabe nicht zu den Jobs passt."""
        from .mw_helpers import planer_fest_anwenden
        offen = getattr(self, "_bd_open_plan_id", None)
        if offen is None or str(offen) not in self._parallel_ids():
            return None
        p = next((x for x in (self.settings.get("bau_saved_plans") or [])
                  if str(x.get("id")) == str(offen)), None)
        return planer_fest_anwenden((p or {}).get("planer_fest"), jobs, chars)

    def _parallel_rollen_bereinigen(self):
        """Rollen, die ein anderer gleichzeitig gebauter Plan belegt, aus den
        geltenden Rollen-Listen nehmen - sonst rechnete der Run planner mit
        einem Charakter, dessen Haken ausgegraut ist. -> belegte Rollen."""
        belegt, _bp = self._parallel_belegt()
        for (cid, key) in belegt:
            liste = [int(c) for c in (self.settings.get(key) or [])]
            if cid in liste:
                self.settings[key] = [c for c in liste if c != cid]
        return belegt

    def _parallel_dialog(self):
        """Knopf "Build in parallel" in My build plans: Plaene waehlen, MoMa
        verteilt Charakter-Rollen und Blaupausen so, dass die Plaene etwa
        gleich lange brauchen."""
        from PySide6.QtWidgets import (QCheckBox, QDialog, QHBoxLayout,
                                       QLabel, QPushButton, QVBoxLayout)
        if getattr(self, "_bd_dialog", None) is not None:
            try:
                if self._bd_dialog.isVisible():
                    QMessageBox.information(self, t("Build in parallel"), t(
                        "Close the open build plan first \u2013 its character "
                        "roles would otherwise be overwritten."))
                    return None
            except RuntimeError:
                pass
        dlg = QDialog(self)
        dlg.setWindowTitle(t("Build in parallel"))
        dlg.setMinimumWidth(620)
        v = QVBoxLayout(dlg)
        kopf = QLabel(t(
            "<b>What this does:</b> MoMa takes several of your frozen build "
            "plans together and works out one split of your characters, "
            "slots and blueprints for all of them \u2013 so that you can "
            "build several plans at the same time with your characters, "
            "and they take about equally long.<br><br>"
            "<b>After \u201eDistribute\u201c nothing shifts any more:</b> "
            "each plan keeps its characters, roles and blueprints, its run "
            "planner stays as it is. A role given to one plan (e.g. "
            "\u201eBuild\u201c of a character) is greyed out in every "
            "other plan. Plans already running keep what they have; a "
            "plan you add later gets what is still free."))
        kopf.setTextFormat(Qt.RichText)
        kopf.setWordWrap(True)
        v.addWidget(kopf)
        ids = set(self._parallel_ids())
        boxen = {}
        for p in (self.settings.get("bau_saved_plans") or []):
            if not isinstance(p, dict) or p.get("done_manual"):
                continue
            cb = QCheckBox(str(p.get("label") or p.get("item_name") or "?"))
            # NUR EINGEKAUFTE, EINGEFRORENE PLAENE (emm1095, Nutzer
            # 28.11.2026: "bevor ich build parallel druecken darf muss ein
            # plan eingekauft haben und eingefroren sein ... vorher sollte
            # man sie nicht auswaehlen koennen"). Ein offener Plan rechnet
            # seine Runs noch um - eine Verteilung darauf waere nach dem
            # naechsten Oeffnen schon wieder falsch.
            fest = self._parallel_waehlbar(p)
            hat = bool(p.get("planer_eingabe")) and fest
            cb.setEnabled(hat)
            cb.setChecked(hat and str(p.get("id")) in ids)
            if not fest:
                # (emm1403) der Knopf heisst nur noch "Freeze plan".
                cb.setToolTip(t("Freeze this plan first (\u201eFreeze "
                                "plan \u2013 then buy\u201c)."))
                cb.setText(cb.text() + "  \u2013  " + t("not frozen yet"))
            elif not hat:
                cb.setToolTip(t("Open this plan and save it once \u2013 then "
                                "MoMa knows its jobs."))
                cb.setText(cb.text() + "  \u2013  " + t("open and save once"))
            v.addWidget(cb)
            boxen[str(p.get("id"))] = cb
        # WER DARF WAS? (emm1107) - dieselbe Tafel wie im Run planner: je
        # Charakter Build / React / Inv / Copy. Ohne Haken wird der
        # Charakter fuer diese Rolle nicht verteilt.
        from PySide6.QtWidgets import QGridLayout, QScrollArea, QWidget
        v.addWidget(QLabel(t(
            "<b>Characters to use:</b> untick what a character must not "
            "do for these plans \u2013 e.g. a trading character that is "
            "not at your build structures.")))
        _tafel = QWidget()
        _gl = QGridLayout(_tafel)
        _gl.setContentsMargins(4, 2, 4, 2); _gl.setHorizontalSpacing(14)
        _gl.setVerticalSpacing(2)
        for _sp, (_rk, _rl) in enumerate(self._ROSTER_ROLES):
            _kl = QLabel(t(_rl))
            _kl.setObjectName("Muted")
            _gl.addWidget(_kl, 0, _sp + 1, Qt.AlignHCenter)
        _aus_jetzt = self._parallel_aus()
        char_boxen = {}
        try:
            _alle_chars = sorted(
                store.list_characters(),
                key=lambda c: str(c.get("character_name") or "").lower())
        except Exception as _lc1107:
            _alle_chars = []
            self._log_exception("Build in parallel: characters", str(_lc1107))
        # HAKEN DIREKT NEBEN DEM NAMEN, EINE LINIE JE ZEILE, ALLE SICHTBAR
        # (emm1108, Nutzer-Bilder 28.11.2026: "Hier werden nicht alle
        # charaktere gezeigt" - "ah man kann scrollen, das ist nicht
        # erkenntlich genug" - "ich haette gerne linien sonst verliert mein
        # auge die verbindung ... sie liegen auch viel zu weit
        # auseinander"). Der freie Platz liegt jetzt RECHTS der Haken; bis
        # PAR_TAFEL_OHNE_SCROLLEN Charaktere steht die ganze Tafel da.
        self._parallel_linien = []
        for _zl, _c in enumerate(_alle_chars, start=1):
            _cid = int(_c["character_id"])
            _nl = QLabel(str(_c.get("character_name") or _cid))
            _rk_tip = t("Right-click: use only this character.")
            _nl.setToolTip(_rk_tip)
            _nl.setContextMenuPolicy(Qt.CustomContextMenu)
            _nl.customContextMenuRequested.connect(
                lambda _p, c=_cid: self._parallel_tafel_nur(c))
            _gl.addWidget(_nl, 2 * _zl, 0)
            for _sp, (_rk, _rl) in enumerate(self._ROSTER_ROLES):
                _cb = QCheckBox()
                _cb.setChecked(_cid not in _aus_jetzt.get(_rk, set()))
                _cb.toggled.connect(
                    lambda an, c=_cid, k=_rk: self._parallel_aus_setzen(c, k, an))
                _cb.setToolTip(_rk_tip)
                _cb.setContextMenuPolicy(Qt.CustomContextMenu)
                _cb.customContextMenuRequested.connect(
                    lambda _p, c=_cid: self._parallel_tafel_nur(c))
                _gl.addWidget(_cb, 2 * _zl, _sp + 1, Qt.AlignHCenter)
                char_boxen[(_cid, _rk)] = _cb
            _li = QFrame()
            _li.setFixedHeight(1)
            _li.setStyleSheet(f"background:{theme.BORDER}; border:none;")
            _gl.addWidget(_li, 2 * _zl + 1, 0, 1, len(self._ROSTER_ROLES) + 1)
            self._parallel_linien.append(_li)
        _gl.setColumnStretch(len(self._ROSTER_ROLES) + 1, 1)
        _gl.setColumnMinimumWidth(0, 180)
        _sc = QScrollArea()
        _sc.setWidgetResizable(True)
        _sc.setFrameShape(QScrollArea.NoFrame)
        _sc.setWidget(_tafel)
        PAR_TAFEL_OHNE_SCROLLEN = 24
        if len(_alle_chars) <= PAR_TAFEL_OHNE_SCROLLEN:
            _sc.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            _sc.setMinimumHeight(_tafel.sizeHint().height() + 4)
        else:
            _sc.setMinimumHeight(420)
        self._parallel_tafel_sc = _sc
        v.addWidget(_sc)
        _tz = QHBoxLayout()
        _ta = QPushButton(" " + t("Tick all"))
        _ta.setIcon(icons.icon("check"))
        _ta.clicked.connect(
            lambda _c=False: self._parallel_tafel_setzen(lambda c, k: True))
        _tn = QPushButton(" " + t("Untick all"))
        _tn.setIcon(icons.icon("close"))
        _tn.clicked.connect(
            lambda _c=False: self._parallel_tafel_setzen(lambda c, k: False))
        _tz.addWidget(_ta); _tz.addWidget(_tn); _tz.addStretch(1)
        v.addLayout(_tz)
        self._parallel_tafel_knoepfe = (_ta, _tn)
        self._parallel_char_boxen = char_boxen
        erg = QLabel("")
        erg.setWordWrap(True)
        erg.setTextFormat(Qt.RichText)
        v.addWidget(erg)

        def _zeige(text):
            # DAS FENSTER WAECHST MIT (emm1110, Nutzer-Bild 28.11.2026:
            # "die zusammenfassung verschiebt sich hinein in die
            # charakter liste solange bis ich das fenster groesser
            # ziehe").
            erg.setText(text)
            self._parallel_dialog_passen(dlg)
        if ids:
            _zeige(self._parallel_summe_text(sorted(ids)))
        zeile = QHBoxLayout()
        los = QPushButton(" " + t("Distribute"))
        los.setIcon(icons.icon("columns"))
        los.setObjectName("Primary")
        frei = QPushButton(" " + t("Dissolve parallel build"))
        frei.setIcon(icons.icon("lock_open"))
        frei.setToolTip(t("Ends building in parallel: no role and no "
                          "blueprint is reserved any more, every plan "
                          "calculates on its own again. You are asked "
                          "whether the material reservation of these plans "
                          "should be released as well."))
        zu = QPushButton(" " + t("Close"))
        zu.setIcon(icons.icon("close"))
        # DEN REST NEU VERTEILEN (emm1099, Nutzer "2 ja").
        rest_btn = QPushButton(" " + t("Redistribute the rest"))
        rest_btn.setIcon(icons.icon("refresh"))
        rest_btn.setEnabled(bool(ids))
        rest_btn.setToolTip(t(
            "For plans already being built in parallel: what is "
            "delivered, ticked or running in the game stays as it is "
            "\u2013 only the runs not started yet are spread over all "
            "characters again. Each plan knows its open runs from the "
            "last time its Run planner was open."))
        zeile.addWidget(los); zeile.addWidget(rest_btn)
        zeile.addWidget(frei)
        zeile.addStretch(1); zeile.addWidget(zu)
        v.addLayout(zeile)
        zu.clicked.connect(lambda _c=False: dlg.accept())

        def _freigeben():
            _alt = self._parallel_ids()
            # MATERIAL-RESERVIERUNG (Nutzer 28.11.2026: "ebenso muss eine
            # material reservierungsfreigabe gewaehrleistet sein"). Sie ist
            # je Plan (das Schloss auf der Karte) und schuetzt gekauftes
            # Material - darum wird GEFRAGT, nicht still geloest.
            _mat = False
            _n_res = sum(1 for _p in (self.settings.get("bau_saved_plans") or [])
                         if isinstance(_p, dict) and str(_p.get("id")) in _alt
                         and _p.get("reserve"))
            if _n_res:
                _mat = (QMessageBox.question(
                    dlg, t("Dissolve parallel build"), t(
                        "{n} of these plans hold a material reservation. "
                        "Release it as well? Then other plans may use "
                        "that material again.").format(n=_n_res),
                    QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
                    == QMessageBox.Yes)
            self._parallel_lade(dlg, t("Dissolving \u2026"))
            try:
                _geloest = self._parallel_aufloesen(material=_mat)
                self._parallel_phase(t("Refreshing the plan list \u2026"))
                if hasattr(self, "_reload_saved_plans"):
                    self._reload_saved_plans()
            finally:
                self._parallel_lade_zu()
            for cb in boxen.values():
                cb.setChecked(False)
            rest_btn.setEnabled(False)
            _zeige(t("Dissolved \u2013 no role and no blueprint is "
                          "reserved any more.")
                        + ((" " + t("Material reservation of {n} plan(s) "
                                     "released.").format(n=_geloest))
                           if _geloest else ""))
        frei.clicked.connect(lambda _c=False: _freigeben())

        def _verteilen():
            wahl = [pid for pid, cb in boxen.items() if cb.isChecked()]
            if len(wahl) < 2:
                _zeige(t("Tick two or more build plans."))
                return
            # SCHON VERTEILT? DANN FRAGEN (emm1110). Gemessen an seinen
            # Plaenen: er aenderte die Charakter-Haken und drueckte
            # "Distribute" - aber ein schon verteilter Plan bleibt, wie er
            # ist (emm1096), also aenderte sich nichts, und ein Plan baute
            # mit 2 statt 9 Charakteren (5,09 statt 2,66 Tage). Ein
            # ausdruecklicher Klick darf neu verteilen - nach Rueckfrage.
            _lauf1110 = set(self._parallel_ids())
            _pl1110 = {str(p.get("id")): p for p in
                       (self.settings.get("bau_saved_plans") or [])
                       if isinstance(p, dict)}
            _neu1110 = [w for w in wahl if w not in _lauf1110
                        or not (_pl1110.get(w) or {}).get("planer_fest")]
            _ganz1110 = False
            if not _neu1110:
                if QMessageBox.question(
                        dlg, t("Build in parallel"), t(
                            "These plans are already distributed. "
                            "Distribute them again from scratch \u2013 with "
                            "the characters ticked now? Runs already "
                            "delivered or running stay as they are."),
                        QMessageBox.Yes | QMessageBox.No,
                        QMessageBox.Yes) != QMessageBox.Yes:
                    return
                _ganz1110 = True
            los.setEnabled(False)
            _zeige(t("Calculating \u2026"))
            self._parallel_lade(dlg, t("Calculating \u2026"))
            try:
                ergebnis = self._parallel_rechnen(
                    wahl, neu_verteilen=_ganz1110)
                self._parallel_phase(t("Refreshing the plan list \u2026"))
                if hasattr(self, "_reload_saved_plans"):
                    self._reload_saved_plans()
            finally:
                self._parallel_lade_zu()
                los.setEnabled(True)
            _zeige(self._parallel_text(ergebnis))
            rest_btn.setEnabled(bool(self._parallel_ids()))
        los.clicked.connect(lambda _c=False: _verteilen())

        def _rest_verteilen():
            lauf = sorted(self._parallel_ids())
            if not lauf:
                rest_btn.setEnabled(False)
                return
            rest_btn.setEnabled(False)
            _zeige(t("Calculating \u2026"))
            self._parallel_lade(dlg, t("Calculating \u2026"))
            try:
                ergebnis = self._parallel_rechnen(lauf, neu_verteilen=True)
                self._parallel_phase(t("Refreshing the plan list \u2026"))
                if hasattr(self, "_reload_saved_plans"):
                    self._reload_saved_plans()
            finally:
                self._parallel_lade_zu()
                rest_btn.setEnabled(True)
            _zeige(self._parallel_text(ergebnis))
        rest_btn.clicked.connect(lambda _c=False: _rest_verteilen())
        self._parallel_rest_btn = rest_btn
        self._parallel_dlg = dlg
        self._parallel_boxen = boxen
        self._parallel_erg_lbl = erg
        self._parallel_los = los
        return dlg

    def _parallel_dialog_passen(self, dlg):
        """Den Dialog so hoch machen, wie sein Inhalt gerade braucht. Ein
        Text mit Zeilenumbruch meldet seine neue Hoehe nicht von selbst an
        ein schon offenes Fenster - er malte sonst ueber die Tafel darueber.
        Passt es nicht auf den Bildschirm, darf die Charakter-Tafel
        schrumpfen und bekommt ihre Bildlaufleiste. -> gesetzte Hoehe."""
        from PySide6.QtWidgets import QApplication
        lay = dlg.layout()
        if lay is None:
            return dlg.height()
        lay.activate()
        breite = max(dlg.width(), dlg.minimumWidth())
        hoehe = max(lay.totalHeightForWidth(breite) if lay.hasHeightForWidth()
                    else 0, lay.sizeHint().height())
        try:
            sch = dlg.screen() or QApplication.primaryScreen()
            grenze = int(sch.availableGeometry().height()) - 60
        except Exception:
            grenze = 0
        sc = getattr(self, "_parallel_tafel_sc", None)
        if grenze > 200 and hoehe > grenze and sc is not None:
            try:
                sc.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
                sc.setMinimumHeight(max(120, sc.minimumHeight() - (hoehe - grenze)))
                lay.activate()
                hoehe = grenze
            except RuntimeError:
                pass
        if dlg.height() < hoehe:
            dlg.resize(breite, hoehe)
        return hoehe

    def _parallel_aufloesen(self, material=False):
        """Das gleichzeitige Bauen beenden: keine Rolle, keine Blaupause
        ist mehr belegt, jeder Plan rechnet wieder fuer sich (seine feste
        Eingabe gilt nur, solange er in der Gruppe ist). `material=True`
        gibt zusaetzlich die Material-Reservierung dieser Plaene frei.
        -> Anzahl Plaene, deren Material-Reservierung geloest wurde."""
        alt = set(self._parallel_ids())
        geloest = 0
        for p in (self.settings.get("bau_saved_plans") or []):
            if not isinstance(p, dict) or str(p.get("id")) not in alt:
                continue
            p.pop("planer_fest", None)
            p.pop("bp_res", None)
            p.pop("parallel_s", None)
            for _k1099 in ("parallel_warte_s", "parallel_mit_forschung",
                           "planer_rest"):
                p.pop(_k1099, None)
            if material and p.get("reserve"):
                p["reserve"] = False
                geloest += 1
        self.settings["bau_parallel"] = []
        config.save_settings(self.settings)
        return geloest

    def _parallel_zeigen(self):
        # (emm1108) auch das Oeffnen sagt, dass etwas passiert.
        self._parallel_lade(self, t("Opening \u2026"))
        try:
            dlg = self._parallel_dialog()
        finally:
            self._parallel_lade_zu()
        if dlg is not None:
            dlg.exec()

    def _parallel_lade(self, eltern, text):
        """Kleines Ladefenster, solange gerechnet wird (emm1108, Nutzer
        28.11.2026: "bleibt MoMa lange stehen und es sieht aus als ob es
        freezed, dabei rechnet es, aber niemand weiss es ... kleines
        ladefenster einfuegen"). Ohne Abbrechen-Knopf - die Rechnung
        schreibt am Ende in die Plaene, ein halber Stand waere schlimmer
        als Warten. -> das Fenster (mit `_parallel_lade_zu` schliessen)."""
        from PySide6.QtWidgets import QApplication
        from .rahmen import LadeFenster
        d = LadeFenster(text, "", 0, 0, eltern or self)
        d.setCancelButton(None)
        d.setWindowTitle(t("Build in parallel"))
        d.setWindowModality(Qt.WindowModal)
        d.setMinimumDuration(0)
        d.setAutoClose(False)
        d.setAutoReset(False)
        d.setMinimumWidth(380)
        d.show()
        self._parallel_lade_dlg = d
        self._parallel_lade_texte = [text]
        QApplication.processEvents()
        return d

    def _parallel_phase(self, text):
        """Dem offenen Ladefenster sagen, was gerade laeuft."""
        d = getattr(self, "_parallel_lade_dlg", None)
        if d is None:
            return
        try:
            from PySide6.QtWidgets import QApplication
            d.setLabelText(text)
            self._parallel_lade_texte.append(text)
            QApplication.processEvents()
        except RuntimeError:
            self._parallel_lade_dlg = None

    def _parallel_lade_zu(self):
        d = getattr(self, "_parallel_lade_dlg", None)
        self._parallel_lade_dlg = None
        if d is not None:
            try:
                d.close()
                d.deleteLater()
            except RuntimeError:
                pass

    def _parallel_aus(self):
        """{Rollen-Schluessel: {cid}}: was ein Charakter beim gleichzeitigen
        Bauen NICHT tun darf (emm1107, Nutzer 28.11.2026: "gewisse
        charaktere komplett aus der entscheidung heraus nehmen, zbsp meinen
        jita trading charakter der eh nicht auf den Bau strukturen im
        Nullsec ist"). Gespeichert wird die ABWAHL - ein neu verknuepfter
        Charakter ist damit von selbst dabei."""
        roh = self.settings.get("bau_parallel_aus")
        aus = {}
        for k in self._ROLLEN_KEYS:
            menge = set()
            for c in ((roh or {}).get(k) or []) if isinstance(roh, dict) else []:
                try:
                    menge.add(int(c))
                except (TypeError, ValueError):
                    continue
            aus[k] = menge
        return aus

    def _parallel_aus_setzen(self, cid, key, darf):
        """Haken im Dialog: Charakter `cid` darf Rolle `key` (nicht)."""
        aus = self._parallel_aus()
        if darf:
            aus[key].discard(int(cid))
        else:
            aus[key].add(int(cid))
        self.settings["bau_parallel_aus"] = {k: sorted(v) for k, v in aus.items()}
        config.save_settings(self.settings)

    def _parallel_tafel_setzen(self, darf):
        """Die ganze Charakter-Tafel auf einmal setzen (emm1109, Nutzer
        28.11.2026: "hier die moeglichkeit alle abwaehlen, alle waehlen,
        rechtsklick nur das waehlen"). `darf(cid, key)` -> bool. EIN
        Speichern statt eines je Haken."""
        boxen = getattr(self, "_parallel_char_boxen", None) or {}
        aus = {k: set() for k in self._ROLLEN_KEYS}
        for (cid, key), cb in boxen.items():
            an = bool(darf(cid, key))
            if not an:
                aus[key].add(int(cid))
            try:
                cb.blockSignals(True)
                cb.setChecked(an)
                cb.blockSignals(False)
            except RuntimeError:
                continue
        self.settings["bau_parallel_aus"] = {k: sorted(v) for k, v in aus.items()}
        config.save_settings(self.settings)

    def _parallel_tafel_nur(self, cid):
        """Rechtsklick auf eine Zeile: NUR dieser Charakter bleibt
        angehakt (alle vier Rollen), alle anderen sind abgewaehlt."""
        self._parallel_tafel_setzen(lambda c, _k: int(c) == int(cid))

    def _parallel_besitz_frisch(self):
        """Den Blaupausen-Besitz FRISCH aus ESI holen, ohne einen offenen
        Bauplan anzufassen (emm1099). Charaktere UND Corp (derselbe Abruf
        wie der Blueprints-Reiter - Regel CORP = CHARAKTER).
        -> (freie Blaupausen, {bp: [im Job]}, [wer nicht geantwortet hat])"""
        namen = ("_bd_bp_im_job", "_bd_bp_fehler", "_bd_bp_fehler_bekannt",
                 "_bd_bp_corp_info", "_bd_bp_im_vertrag", "_bd_bp_woanders",
                 "_bd_bp_vertrag_fehler")
        _fehlt = object()
        merk = {n: getattr(self, n, _fehlt) for n in namen}
        try:
            frei = list(self._bd_fetch_all_owned_blueprints(
                force=True, merken=False) or [])
            im_job = dict(getattr(self, "_bd_bp_im_job", None) or {})
            _bekannt = set(getattr(self, "_bd_bp_fehler_bekannt", None) or [])
            fehler = [f for f in (getattr(self, "_bd_bp_fehler", None) or [])
                      if f not in _bekannt]
        except Exception as _e1099:
            self._log_exception("Build in parallel: blueprints", str(_e1099))
            frei, im_job, fehler = [], {}, ["ESI"]
        finally:
            for n, v in merk.items():
                if v is _fehlt:
                    try:
                        delattr(self, n)
                    except AttributeError:
                        pass
                else:
                    setattr(self, n, v)
        return frei, im_job, fehler

    def _parallel_zeit_aus_fenster(self, gesamt, warte):
        """Die Gesamtzeit des offenen, gleichzeitig gebauten Plans in seinen
        Eintrag schreiben (emm1105). GEMESSEN: die Baustufen sind
        festgeschrieben und stimmen auf die Sekunde, die Forschung nicht -
        wie viele Versuche eine Invention braucht, haengt an den Skills des
        ZUGETEILTEN Charakters, und das weiss erst das Fenster (Verteilung
        26,2 Tage Invention, Fenster mit dem zugeteilten Charakter 19,1).
        Statt zwei Zahlen stehen zu lassen, gilt ab dem ersten Oeffnen die
        des Fensters - auf der Plan-Karte und in der Summe. -> True, wenn
        geschrieben."""
        if not getattr(self, "_bd_planer_fest_aktiv", False):
            return False
        pid = getattr(self, "_bd_open_plan_id", None)
        if pid is None or str(pid) not in set(self._parallel_ids()):
            return False
        try:
            g, w = int(float(gesamt or 0)), int(float(warte or 0))
        except (TypeError, ValueError, OverflowError):
            return False
        if g <= 0:
            return False
        for p in (self.settings.get("bau_saved_plans") or []):
            if isinstance(p, dict) and str(p.get("id")) == str(pid):
                if (p.get("parallel_s"), p.get("parallel_warte_s"),
                        p.get("parallel_mit_forschung")) != (g, w, True):
                    p["parallel_s"], p["parallel_warte_s"] = g, w
                    p["parallel_mit_forschung"] = True
                    config.save_settings_async(self.settings)
                    # (emm1109, Nutzer-Bild: Kopf-Karte "9 d 7 h", Dialog
                    # "8 d 3 h") - die offene Seite My build plans zieht
                    # sofort nach, nicht erst beim naechsten Neuaufbau.
                    try:
                        _zl1109 = (getattr(self, "_plan_zeit_labels", None)
                                   or {}).get(p.get("id"))
                        if _zl1109 is not None:
                            _zl1109.setText(self._plan_zeit_text(p))
                        self._plan_parallel_info_setzen()
                    except RuntimeError:
                        pass
                return True
        return False

    def _parallel_rest_merken(self):
        """Die noch OFFENEN Runs des offenen, gleichzeitig gebauten Plans in
        seinen Eintrag schreiben (emm1099) - daraus rechnet "Redistribute
        the rest", ohne jeden Plan zu oeffnen. -> True, wenn gemerkt."""
        pid = getattr(self, "_bd_open_plan_id", None)
        if pid is None or str(pid) not in set(self._parallel_ids()):
            return False
        rest = self._rest_runs_jetzt()
        if rest is None:
            return False
        neu = {str(int(k)): int(v) for k, v in sorted(rest.items())}
        for p in (self.settings.get("bau_saved_plans") or []):
            if isinstance(p, dict) and str(p.get("id")) == str(pid):
                if (p.get("planer_rest") or {}).get("runs") != neu:
                    import time as _t1099
                    p["planer_rest"] = {"ts": int(_t1099.time()), "runs": neu}
                    config.save_settings_async(self.settings)
                return True
        return False

    def _parallel_rechnen(self, wahl, neu_verteilen=False):
        """Verteilung fuer die gewaehlten Plan-ids rechnen UND in die Plaene
        schreiben (Rollen, Blaupausen-Zuteilung, Zeit). -> Ergebnis.
        `neu_verteilen=True` ("Redistribute the rest", emm1099): ALLE
        gewaehlten Plaene werden neu verteilt, gerechnet mit ihren noch
        offenen Runs."""
        from .mw_helpers import (PAR_ROLLEN, PAR_FORSCHUNG, parallel_verteilen,
                                 parallel_forschung)
        plaene = {str(p.get("id")): p
                  for p in (self.settings.get("bau_saved_plans") or [])
                  if isinstance(p, dict)}
        wahl = [w for w in (str(x) for x in wahl)
                if w in plaene and plaene[w].get("planer_eingabe")
                and self._parallel_waehlbar(plaene[w])]
        # WER SCHON GLEICHZEITIG GEBAUT WIRD, BLEIBT WIE ER IST (emm1096):
        # ein spaeter dazugenommener Plan bekommt nur, was frei ist - ein
        # gestarteter Plan wird nie umverteilt. "Release all" loest alles.
        from .mw_helpers import (planer_fest_bauen, parallel_belegt,
                                 parallel_cap)
        from .mw_helpers import (parallel_cap_frisch, planer_rest_eingabe,
                                 planer_teile, forschung_zeit,
                                 parallel_forschung_zeit, plan_gesamtzeit,
                                 PAR_UNENDLICH)
        # DER BESITZ KOMMT FRISCH AUS ESI (emm1099, Nutzer "1 ja") - nicht
        # vom letzten Speichern. Antwortet ESI nicht vollstaendig, bleibt es
        # beim gespeicherten Stand, und das Ergebnis sagt es (ein
        # gescheiterter Abruf ist kein "du hast sie nicht", emm479).
        self._parallel_phase(t("Loading your blueprints from ESI \u2026"))
        _frei1099, _job1099, _bpf1099 = self._parallel_besitz_frisch()
        self._parallel_phase(t("Distributing characters and blueprints \u2026"))
        # RUNS-DECKEL OHNE INVENTION-KOPIEN (emm1113) - braucht kein ESI.
        try:
            from .mw_helpers import runs_cap_ohne_t1, eingabe_t1_bps
            _rec1113 = industry.recipes_cached()
            for w in wahl:
                _e1113 = plaene[w]["planer_eingabe"]
                _e1113["per_item_runs_cap"] = {
                    str(a): int(b) for a, b in runs_cap_ohne_t1(
                        _e1113.get("per_item_runs_cap"),
                        _rec1113.product_to_bp,
                        eingabe_t1_bps(
                            _e1113, _rec1113.product_to_bp,
                            getattr(_rec1113, "invention_for_bpc", None)),
                        enden={j["tid"] for j in (_e1113.get("jobs") or [])
                               if j.get("is_end")},
                        activity_max_runs=getattr(
                            _rec1113, "activity_max_runs", None)).items()}
        except Exception as _r1113:
            self._log_exception("Build in parallel: runs cap", str(_r1113))
        _frisch1099 = bool(_frei1099 or _job1099) and not _bpf1099
        if _frisch1099:
            try:
                _rec1099 = industry.recipes_cached()
                for w in wahl:
                    _e0 = plaene[w]["planer_eingabe"]
                    _e0["per_item_cap"] = {
                        str(a): int(b) for a, b in parallel_cap_frisch(
                            _e0, _frei1099, _job1099, _rec1099.product_to_bp,
                            getattr(_rec1099, "invention_for_bpc", None)).items()}
            except Exception as _c1099:
                _frisch1099 = False
                self._log_exception("Build in parallel: fresh ownership",
                                    str(_c1099))
        _alt_ids = self._parallel_ids()
        bleibt = [w for w in wahl if w in _alt_ids
                  and plaene[w].get("planer_fest")]
        if neu_verteilen:
            bleibt = []
        neu_wahl = [w for w in wahl if w not in bleibt]
        _bel_rollen, _bel_bp = parallel_belegt(
            [plaene[w] for w in bleibt], bleibt)
        _rk = {k: r for r, k, _f, _s in PAR_ROLLEN}
        _vergeben = {(cid, _rk[key]) for (cid, key) in _bel_rollen
                     if key in _rk}
        eingaben = {}
        _aus1107 = self._parallel_aus()
        for w in neu_wahl:
            e = dict(plaene[w]["planer_eingabe"])
            e["per_item_cap"] = {str(a): int(b) for a, b in parallel_cap(
                {int(a): int(b) for a, b in (e.get("per_item_cap") or {}).items()},
                None, _bel_bp).items()}
            if neu_verteilen:
                e = planer_rest_eingabe(
                    e, (plaene[w].get("planer_rest") or {}).get("runs"))
            # ABGEWAEHLTE ROLLEN (emm1107): der Charakter steht dafuer gar
            # nicht zur Wahl - der Verteiler sieht ihn nicht.
            e["chars"] = [
                dict(c,
                     can_mfg=bool(c.get("can_mfg"))
                     and int(c["id"]) not in _aus1107["bau_build_chars"],
                     can_react=bool(c.get("can_react"))
                     and int(c["id"]) not in _aus1107["bau_reaction_chars"])
                for c in (e.get("chars") or [])]
            eingaben[w] = e
        from PySide6.QtWidgets import QApplication
        _app = QApplication.instance()
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            erg = parallel_verteilen(
                eingaben,
                fortschritt=lambda a, b: _app.processEvents() if _app else None,
                vergeben=_vergeben)
        finally:
            QApplication.restoreOverrideCursor()
        rollen_alt = {w: (plaene[w].get("rollen") or {}) for w in neu_wahl}
        # Forschungs-Rollen der laufenden Plaene bleiben bei ihnen.
        from .mw_helpers import PAR_FORSCHUNG as _PF1096
        _f_belegt = {(cid, key) for (cid, key) in _bel_rollen if key in _PF1096}
        # FORSCHUNG NACH ZEIT (emm1099, Nutzer "3 ja"): kennt JEDER Plan
        # seine Copying-/Invention-Jobs (seit emm1099 mitgespeichert), werden
        # die Science-Charaktere nach Dauer verteilt und die Zeit zaehlt mit.
        # Fehlt sie einem Plan (vor emm1099 gespeichert), bleibt es fuer
        # alle beim alten Weg nach Koepfen - und das Ergebnis sagt es.
        _fe1099 = {w: plaene[w].get("forschung_eingabe") for w in neu_wahl}
        # (emm1107) abgewaehlte Forscher fallen aus beiden Listen.
        for w in neu_wahl:
            if isinstance(_fe1099[w], dict):
                _fe1099[w] = dict(
                    _fe1099[w],
                    copy_chars=[x for x in (_fe1099[w].get("copy_chars") or [])
                                if int(x[0]) not in _aus1107["bau_copy_chars"]],
                    inv_chars=[x for x in (_fe1099[w].get("inv_chars") or [])
                               if int(x[0]) not in _aus1107["bau_invention_chars"]])
        _f_ok1099 = bool(neu_wahl) and all(
            isinstance(_fe1099[w], dict) for w in neu_wahl)
        _f_slots1099 = {}
        if _f_ok1099:
            # (emm1106) zuerst die Charaktere, die fuer den Plan schon
            # bauen oder reagieren - ein Charakter, ein Plan.
            _heim1106 = {w: set(erg["rollen"][w]["mfg"])
                         | set(erg["rollen"][w]["react"]) for w in neu_wahl}
            forsch, _f_slots1099 = parallel_forschung_zeit(
                _fe1099, _f_belegt, heim=_heim1106)
        else:
            forsch = parallel_forschung(
                [(w, sum(int(j.get("runs") or 0) for j in eingaben[w].get("jobs") or []
                         if j.get("is_end"))) for w in neu_wahl], rollen_alt)
            for w in neu_wahl:
                for key in _PF1096:
                    forsch[w][key] = [c for c in forsch[w][key]
                                      if (int(c), key) not in _f_belegt]
        erg["stages"] = dict(erg["zeit"])
        erg["wait"] = {}
        for w in neu_wahl:
            p = plaene[w]
            neu = dict(p.get("rollen") or {})
            for rolle, key, _f, _s in PAR_ROLLEN:
                neu[key] = [int(c) for c in erg["rollen"][w][rolle]]
            for key in PAR_FORSCHUNG:
                neu[key] = [int(c) for c in forsch[w][key]]
            p["rollen"] = neu
            p["bp_res"] = {str(int(a)): int(b) for a, b in erg["bp"][w].items()}
            z = erg["zeit"][w]
            # MIT COPYING + INVENTION (emm1099): dieselbe Formel wie das
            # Fenster (`plan_gesamtzeit`) - die Endprodukte warten auf die
            # T2-Kopien, alles davor laeuft daneben.
            _warte = 0.0
            _fw = _fe1099.get(w) if _f_ok1099 else None
            if _fw and z != PAR_UNENDLICH and (_fw.get("kopie") or _fw.get("inv")):
                _capw = dict(eingaben[w].get("per_item_cap") or {})
                _capw.update({str(int(a)): int(b)
                              for a, b in erg["bp"][w].items()})
                _vor, _end = planer_teile(eingaben[w], erg["chars"][w], _capw)
                _cp, _iv = forschung_zeit(
                    _fw, _f_slots1099[w]["bau_copy_chars"],
                    _f_slots1099[w]["bau_invention_chars"])
                z, _warte = plan_gesamtzeit(_vor, _end, _cp, _iv)
                erg["zeit"][w] = z
            erg["wait"][w] = _warte
            p["parallel_s"] = None if z == float("inf") else int(z)
            p["parallel_warte_s"] = (None if _warte == float("inf")
                                     else int(_warte))
            p["parallel_mit_forschung"] = bool(_f_ok1099)
            # DIE FESTE EINGABE (emm1096) - mit ihr rechnet der Run planner
            # dieses Plans ab jetzt, bis neu verteilt oder freigegeben wird.
            # Immer mit ALLEN Jobs des Plans (auch beim Rest-Verteilen: das
            # Fenster zeigt den ganzen Plan und dimmt das Erledigte).
            p["planer_fest"] = planer_fest_bauen(
                dict(eingaben[w], jobs=p["planer_eingabe"].get("jobs") or []),
                erg["chars"][w], erg["bp"][w])
        for w in bleibt:
            erg["zeit"][w] = float(plaene[w].get("parallel_s") or 0)
            erg["stages"][w] = (erg["zeit"][w]
                                - float(plaene[w].get("parallel_warte_s") or 0))
            erg["wait"][w] = float(plaene[w].get("parallel_warte_s") or 0)
            erg["allein"][w] = None
            _r = plaene[w].get("rollen") or {}
            erg["rollen"][w] = {
                "mfg": list(_r.get("bau_build_chars") or []),
                "react": list(_r.get("bau_reaction_chars") or [])}
        self.settings["bau_parallel"] = list(wahl)
        config.save_settings(self.settings)
        erg["namen"] = {w: str(plaene[w].get("label") or "?") for w in wahl}
        erg["bp_fresh"] = _frisch1099
        erg["bp_failed"] = list(_bpf1099)
        erg["research"] = bool(_f_ok1099) or not neu_wahl
        erg["rest_mode"] = bool(neu_verteilen)
        # WER TEILT SICH EINE KNAPPE BLAUPAUSE? (Nutzer: "vielleicht auch
        # eine anzeige (warten auf Plan 1)") - nur dort warten Plaene
        # wirklich aufeinander: Rollen gehoeren immer genau EINEM Plan.
        erg["scarce_plans"] = {
            int(_t): [erg["namen"][w] for w in neu_wahl
                      if any(int(j["tid"]) == int(_t)
                             for j in eingaben[w].get("jobs") or [])]
            for _t, _n, _b, _a in (erg.get("scarce") or [])}
        self._parallel_ergebnis = erg
        return erg

    def _parallel_summe_fuer(self, ids):
        """Zeit, Gewinn und Marge der Plaene `ids` zusammen - Zeit aus der
        Verteilung (`parallel_s`), Gewinn/Kosten aus der Karten-Schaetzung."""
        from .mw_helpers import parallel_summe
        est = getattr(self, "_plan_est_res", None) or {}
        zeilen = []
        for p in (self.settings.get("bau_saved_plans") or []):
            if not isinstance(p, dict) or str(p.get("id")) not in {str(i) for i in ids}:
                continue
            e = est.get(str(p.get("id")))
            if e and e.get("profit") is not None:
                kosten = (float(e.get("cost") or 0) + float(e.get("extra") or 0)
                          + float(e.get("own_trip") or 0))
                zeilen.append((p.get("parallel_s"), float(e["profit"]), kosten))
            else:
                zeilen.append((p.get("parallel_s"), None, None))
        return parallel_summe(zeilen)

    def _parallel_summe_text(self, ids):
        """Die Summenzeile des Dialogs: bis wann alle fertig sind und was
        am Ende zusammen herauskommt."""
        from .mw_basis import isk
        s = self._parallel_summe_fuer(ids)
        if not s["zeit"] and s["gewinn"] is None:
            return ""
        teile = []
        if s["zeit"]:
            teile.append(t("All plans finished after <b>{z}</b>").format(
                z=self._fmt_dur(s["zeit"])))
        if s["gewinn"] is not None:
            _f = theme.GREEN if s["gewinn"] >= 0 else theme.RED
            teile.append(t("profit together <b style='color:{f}'>{p}</b>").format(
                f=_f, p=isk(s["gewinn"])))
            if s["marge"] is not None:
                teile.append(t("margin <b style='color:{f}'>{m} %</b>").format(
                    f=_f, m=f"{s['marge']:+.1f}"))
        text = " \u00b7 ".join(teile)
        if s["no_est"]:
            text += "<br>" + t(
                "{n} plan(s) have no profit estimate yet \u2013 they are "
                "missing in the profit and margin.").format(n=s["no_est"])
        return text

    def _parallel_text(self, erg):
        """Ergebnis der Verteilung als kurzer Text fuer den Dialog."""
        zeilen = []
        for pid, name in (erg.get("namen") or {}).items():
            z, a = erg["zeit"].get(pid), erg["allein"].get(pid)
            r = erg["rollen"].get(pid) or {}
            if z == float("inf"):
                zeilen.append(t(
                    "<b>{name}</b>: no character left for one of its stages "
                    "\u2013 tick fewer plans.").format(name=name))
                continue
            # Je Plan die BAUSTUFEN (so ist "alone" vergleichbar); das
            # Warten auf Copying + Invention steht dahinter (emm1099).
            _zs1099 = (erg.get("stages") or {}).get(pid, z)
            _w1099 = float((erg.get("wait") or {}).get(pid) or 0)
            zeilen.append(t(
                "<b>{name}</b>: {z} in parallel (alone {a}) \u00b7 "
                "{b} build / {r} reaction character(s)").format(
                    name=name, z=self._fmt_dur(_zs1099),
                    a=("\u2013" if a in (None, float("inf")) else self._fmt_dur(a)),
                    b=len(r.get("mfg") or []), r=len(r.get("react") or []))
                + ((" \u00b7 " + t("+ {w} waiting for copying + invention"
                                     ).format(w=self._fmt_dur(_w1099)))
                   if 0 < _w1099 < float("inf") else ""))
        if erg.get("scarce"):
            zeilen.append(t(
                "Too few blueprints to give every plan one: {liste} \u2013 "
                "these jobs have to take turns in the game.").format(
                    liste=", ".join(f"{n} ({b})" for _t, n, b, _a
                                    in erg["scarce"][:8])))
            # WER WARTET AUF WEN (emm1099): nur bei diesen Sorten.
            _sp1099 = erg.get("scarce_plans") or {}
            for _t, n, _b, _a in erg["scarce"][:8]:
                if len(_sp1099.get(int(_t)) or []) > 1:
                    zeilen.append(t("{name}: shared by {plans}").format(
                        name=n, plans=" / ".join(_sp1099[int(_t)])))
        _sum1097 = self._parallel_summe_text(list((erg.get("namen") or {})))
        if _sum1097:
            zeilen.append("")
            zeilen.append(_sum1097)
        if not erg.get("research", False):
            zeilen.append(t("Times are the build stages only, without waiting "
                            "for copying + invention.") + " " + t(
                "Open and save every plan once \u2013 then copying + "
                "invention are included."))
        if erg.get("rest_mode"):
            zeilen.append(t(
                "Calculated with the runs still open in each plan (as "
                "of the last time its Run planner was open)."))
        if erg.get("bp_fresh") is False:
            zeilen.append(t(
                "Blueprints: ESI did not answer completely \u2013 "
                "calculated with the blueprints known at the last save."))
        elif erg.get("bp_fresh"):
            zeilen.append(t("Blueprints loaded fresh from ESI."))
        return "<br>".join(zeilen)


    def _bd_knoepfe_angleichen(self, *knoepfe):
        """\"Details\" und \"End products\" gleich gross machen (emm1091; bis
        emm1758 gab \"Focus\" das Mass vor): derselbe Knopf-Stil (der eigene
        kleine mit 11-px-Schrift faellt weg), Breite und Hoehe vom
        groessten - gemessen, nicht geraten (auf Windows sind Knoepfe
        breiter als im Testlauf). -> (Breite, Hoehe)."""
        ziel = [b for b in knoepfe if b is not None]
        for b in ziel:
            b.setStyleSheet("")
            b.setMinimumSize(0, 0)
            b.setMaximumSize(16777215, 16777215)
        breite = max(b.sizeHint().width() for b in ziel)
        hoehe = max(b.sizeHint().height() for b in ziel)
        for b in ziel:
            b.setFixedSize(breite, hoehe)
        return breite, hoehe

    def _offener_bauplan(self):
        """Das bereits offene Bauplan-Fenster, oder None.

        Gleiche Pruefung wie in `_tool_parent`: nach einem deleteLater() lebt
        der Python-Wrapper weiter, waehrend das C++-Objekt schon weg ist -
        shiboken sagt es sicher, isVisible() nicht.
        """
        d = getattr(self, "_bd_dialog", None)
        if d is None:
            return None
        try:
            import shiboken6
            if not shiboken6.isValid(d):
                self._bd_dialog = None
                return None
        except Exception:
            pass
        try:
            return d if d.isVisible() else None
        except RuntimeError:
            self._bd_dialog = None
            return None

    # Wie lange ein Lade-Schloss hoechstens haelt (emm746). Der Nutzer hat
    # am 27.09.2026 gemessen: "das Oeffnen dauert sehr lange, Multi-
    # Bauplaene mehrere Minuten". 15 Minuten sind also reichlich - und als
    # Notbremse unverzichtbar: stuerzt ein Lauf ab, ohne `done` oder `fail`
    # zu erreichen, darf das Schloss den Bauplan nicht fuer immer zusperren.
    BD_LADE_FRIST = 900.0

    def _bd_lade_zu(self, name="", worker=None):
        """Lade-Schloss zu: ab jetzt laeuft ein Oeffnen-Vorgang."""
        import time as _t746
        self._bd_lade_ts = _t746.time()
        self._bd_lade_name = str(name or "")
        self._bd_lade_worker = worker

    def _bd_lade_frei(self):
        """Lade-Schloss auf - in `done`, `fail` und beim Abbrechen."""
        self._bd_lade_ts = None
        self._bd_lade_name = ""
        self._bd_lade_worker = None

    def _bd_laedt_gerade(self):
        """Laeuft gerade ein Oeffnen-Vorgang? (emm746)

        DER WORKER SELBST IST DER BEWEIS, nicht eine Uhr. Ein Schloss,
        das nur an einem Zeitstempel haengt, bleibt nach jedem Lauf zu,
        der weder `done` noch `fail` erreicht (Absturz im Faden,
        verworfener Worker, abgebrochener Test) - und dann laesst sich
        gar kein Bauplan mehr oeffnen. Das waere ein stiller
        Totalausfall, schlimmer als das Problem, gegen das gesperrt
        wird. Deshalb drei Bedingungen, die ALLE stimmen muessen:
          * ein Zeitstempel ist gesetzt,
          * der Worker steht noch in `self._workers` und ist nicht
            verworfen (`_discarded`, s. `_cancel_all`),
          * die Frist ist nicht abgelaufen (letzte Notbremse fuer den
            Fall, dass die Worker-Liste selbst haengt).
        Wo gar kein Worker gemerkt wurde (Aufrufer ohne `_run`, Tests
        mit Attrappe), gilt nur die Frist - dann sperrt das Schloss
        hoechstens so lange wie BD_LADE_FRIST.
        """
        import time as _t746
        _ts = getattr(self, "_bd_lade_ts", None)
        if not _ts:
            return False
        _w = getattr(self, "_bd_lade_worker", None)
        if _w is not None:
            try:
                if (_w not in (getattr(self, "_workers", None) or [])
                        or getattr(_w, "_discarded", False)):
                    self._bd_lade_frei()
                    return False
            except Exception:
                self._bd_lade_frei()
                return False
        try:
            if _t746.time() - float(_ts) > self.BD_LADE_FRIST:
                self._bd_lade_frei()
                return False
        except (TypeError, ValueError):
            self._bd_lade_frei()
            return False
        return True

    def _bauplan_sperre_meldung(self):
        """True = ein Bauplan-Fenster ist offen; Meldung gezeigt, Fenster
        nach vorn geholt. VOR dem ersten Anfassen der _bd_*-Felder aufrufen.

        emm742 (Nutzer 27.10.2026, 21:23, Screenshots): "Build plan -
        Gallente 1" zeigte Amarr-Inhalt - Punisher/Magnate/Inquisitor/
        Prophecy im Runplaner, Anathema/Vengeance/Retribution/Purifier/
        Damnation in der Invention-Warnung, 91 statt 72 Materialtypen,
        8.27 statt 7.75 Mrd Baukosten. URSACHE: die Ein-Fenster-Sperre sass
        NUR im Oeffnen-Callback (unten) - `_open_saved_plan` hatte da laengst
        `_open_saved_plan_zustand` laufen lassen und `open_build_detail` die
        Buendel-Felder gesetzt. Der Abbruch liess das offene Fenster stehen,
        aber die GETEILTEN self._bd_*-Felder trugen schon den anderen Plan -
        der naechste ESI-Refresh baute das offene Fenster mit fremden Daten
        neu ("mitten drin gibts nen ESI Check ... und schwubs"). Deshalb
        sperrt jetzt JEDER Eintrittspunkt zuerst; der Callback behaelt die
        Pruefung als Auffangnetz gegen Rennen (beide ueber DIESE eine
        Methode, Regel 9).

        ZWEITER PFAD: ES MUSS NOCH KEIN FENSTER GEBEN (emm746). emm742
        erkannte nur ein SICHTBARES Dialog-Fenster. Zwischen dem Klick und
        dem fertigen Fenster liegt aber ein Worker-Lauf, und der dauert
        bei Multi-Bauplaenen Minuten (Nutzer 27.09.2026: "das Oeffnen
        dauert sehr lange, Multi-Bauplaene mehrere Minuten"). In dieser
        Zeit ist `_bd_dialog` None, die Sperre griff also nicht, und ein
        zweiter Klick startete einen zweiten Worker. Beide schreiben aus
        ihrem Faden in dieselben geteilten Felder - `job()` in
        open_build_detail setzt 19 davon, darunter `_bd_recipes`,
        `_bd_name`, `_bd_type`, `_bd_groups`, `_bd_pricemap`,
        `_bd_reaction_stages`. Wer zuerst fertig ist, baut das Fenster
        (sein Titel kommt aus dem LOKALEN `name`-Parameter); der zweite
        wird vom Auffangnetz abgewiesen - seine Felder bleiben aber
        stehen. Genau der gemeldete Zustand: "Build plan - Gallente 1" mit
        Amarr-Inhalt. Deshalb sperrt jetzt auch ein LAUFENDER Ladevorgang,
        mit eigener Meldung (ein Hinweis auf ein Fenster, das es noch
        nicht gibt, waere sinnlos)."""
        if self._bd_laedt_gerade():
            from PySide6.QtWidgets import QMessageBox as _QMB746
            from ..sprache import t as _txt746
            _nm746 = str(getattr(self, "_bd_lade_name", "") or "")
            _QMB746.information(
                self, _txt746("A build plan is already loading"),
                _txt746("„{name}“ is still being calculated. Two "
                        "plans loading at the same time would mix their "
                        "data – the window that opens could end up with "
                        "the other plan's materials.\n\nWait until it is "
                        "open, then start the next one.").format(
                            name=_nm746 or _txt746("The build plan")))
            return True
        _offen = self._offener_bauplan()
        if _offen is None:
            return False
        from PySide6.QtWidgets import QMessageBox as _QMB
        from ..sprache import t as _txt
        _QMB.information(
            _offen, _txt("Only one build plan at a time"),
            _txt("Two build plans cannot be open at the same time \u2013 "
                 "they would share their data, and the shopping list of "
                 "one could end up with the materials of the other.\n\n"
                 "Close the open plan first, then open the next one."))
        try:
            _offen.showNormal(); _offen.raise_(); _offen.activateWindow()
        except Exception:
            pass                    # Nach-vorn-Holen ist Komfort
        return True

    def _bd_plan_fest(self):
        """Ist der PLAN eingefroren (Schnappschuss, nicht nur Alt-Preise)?"""
        _fz = getattr(self, "_bd_frozen", None) or {}
        return bool(_fz) and bool(_fz.get("plan_snapshot"))

    def _frost_widgets(self, widgets, an, tip=""):
        """ME/TE & Co. beim eingefrorenen Plan sperren (Nutzer 30.09.2026:
        "wenn mein Plan eingefroren ist, sollte es nicht mehr moeglich sein,
        ME/TE zu aendern"). Merkt sich Zustand + Tooltip VOR der Sperre und
        stellt genau den beim Auftauen wieder her - eine Invention-Sperre
        darf das Auftauen nicht aufheben."""
        for _w in widgets:
            if _w is None:
                continue
            try:
                if an:
                    if not _w.property("emm_frost"):
                        _w.setProperty("emm_frost", True)
                        _w.setProperty("emm_frost_war_an", bool(_w.isEnabled()))
                        _w.setProperty("emm_frost_tip", _w.toolTip())
                    _w.setEnabled(False)
                    _w.setToolTip(tip)
                elif _w.property("emm_frost"):
                    _w.setProperty("emm_frost", False)
                    _w.setEnabled(bool(_w.property("emm_frost_war_an")))
                    _w.setToolTip(str(_w.property("emm_frost_tip") or ""))
            except RuntimeError:
                continue          # Widget gehoert zu einem alten Fenster

    def _einfrieren_fragen(self, parent, name):
        """Beim Speichern: jetzt einfrieren? (Nutzer 29.09.2026). Vorgabe
        NEIN. (Bis emm1403 hiess es "einfrieren, wenn das Material gekauft
        ist"; seit der neuen Shopping list friert man VOR dem Einkauf ein.)"""
        from PySide6.QtWidgets import QMessageBox as _QMB
        import html as _html
        # DIE WICHTIGSTE ZEILE ZUERST UND AUFFAELLIG (Nutzer 30.09.2026:
        # "erwaehne, dass man UNBEDINGT einfrieren soll, sobald man die
        # Materialien gekauft hat - das muss man sofort erkennen").
        # UMGEDREHT 13.12.2026 (emm1403): seit die Shopping list ihre Zeilen
        # aus EINGEFRORENEN Plaenen ableitet (emm1400), friert man VOR dem
        # Einkauf ein - der Nutzer selbst: "wir jetzt zuerst einfrieren und
        # dann kaufen".
        _warn = t("IMPORTANT: freeze the plan, then buy right away \u2013 the "
                  "material prices of this moment are saved as your cost.")
        _body = t("Freeze \u201e{name}\u201c now?\n\nFreezing fixes quantities, prices "
                  "and the run planner split, and from then on your ESI jobs count as "
                  "progress. The shopping list only lists frozen plans \u2013 you can "
                  "also freeze later with \u201eFreeze plan \u2013 then buy\u201c in "
                  "the plan.").format(name=name)
        _text = (f"<p style='color:{theme.AMBER}; font-weight:800; font-size:15px;'>"
                 + _html.escape(_warn) + "</p><p>"
                 + _html.escape(_body).replace("\n", "<br>") + "</p>")
        ans = _QMB.question(parent, t("Freeze build plan?"), _text,
                            _QMB.Yes | _QMB.No, _QMB.No)
        return ans == _QMB.Yes

    def _auftau_fest_merken(self):
        """Vor dem Auftauen: was baut dieser Plan selbst, und wie viel davon
        hat er fest (gekauft)? Damit rechnet er sich aufgetaut nicht an, was
        ein Plan weiter unten gekauft hat (`_auftau_abzug`, emm1647)."""
        try:
            pid = getattr(self, "_bd_open_plan_id", None)
            p = next((x for x in (self.settings.get("bau_saved_plans") or [])
                      if pid is not None and x.get("id") == pid), None)
            if p is None or not p.get("frozen"):
                return
            jobs = [j for js in (getattr(self, "_bd_active_jobs_alle", None)
                                 or {}).values() for j in (js or [])] \
                + list(getattr(self, "_bd_delivered_jobs", None) or [])
            p["auftau_fest"] = self.auftau_fest(
                p, jobs, getattr(self, "_bd_ready_offen", None) or ())
        except Exception as _e1647:
            self._log_exception("Unfreeze: own parts", str(_e1647))

    def _kauf_hub_felder(self):
        """Die Kauf-Hub-Wahl, wie sie am Plan gespeichert wird - EINE Stelle
        fuer "Save build plan" und das stille Merken am eingefrorenen Plan
        (emm1647)."""
        return {
            # emm619: Multi-Hub-Einkauf PRO BAUPLAN. Beide leer =
            # wie bisher nur am gescannten Hub einkaufen.
            "buy_hub_a": getattr(self, "_bd_buy_hub_a", None),
            "buy_hub_b": getattr(self, "_bd_buy_hub_b", None),
            "buy_hub_c": getattr(self, "_bd_buy_hub_c", None),
            # emm722: Multi-Hub-Schalter + hub-eigene
            # Fracht (ISK/m3) je Kauf-Hub.
            "multi_hub_an": bool(getattr(
                self, "_bd_multi_hub_an", False)),
            "buy_hub_fracht": {
                str(_k): float(_v) for _k, _v in
                (getattr(self, "_bd_buy_hub_fracht", None)
                 or {}).items() if _v},
            # emm733: "Wie kaufen?" je Hub - gespeichert
            # werden nur Abweichungen ("buy").
            "buy_hub_seite": {
                str(_k): "buy" for _k, _v in
                (getattr(self, "_bd_buy_hub_seite", None)
                 or {}).items() if _v == "buy"},
            "mh_pauschal_aus": sorted(
                str(_x) for _x in
                (getattr(self, "_bd_mh_pauschal_aus", None) or ()))}

    def _reservierung_nach_einfrieren(self, plan_id):
        """Nach "Freeze plan" das Material dieses Plans SELBST reservieren
        (emm1756, Nutzer 27.12.2026: "Die frage ob man Material Reservieren
        will ist quasi ueberfluessig, wenn man einen Bauplan einfriert soll
        das einfach passieren automatisch"). ERSETZT die Frage aus emm314 /
        emm297. Gleiche Grenzen wie dort: nichts zu reservieren, schon
        reserviert oder Mitglied eines Multi-Bauplans (dort reserviert das
        Buendel) -> nichts. Aufmachen geht weiter mit dem Schloss auf der
        Karte. -> True, wenn jetzt reserviert wurde."""
        plans = self.settings.get("bau_saved_plans", []) or []
        entry = next((p for p in plans if p.get("id") == plan_id), None)
        if entry is None:
            return False
        # DIE MENGEN DIESES SCHNAPPSCHUSSES: `reserve_map` entstand bisher nur
        # beim Speichern - wer danach die Menge aendert und einfriert,
        # reservierte sonst den alten Bedarf.
        _neu = self._plan_reserve_map(
            (getattr(self, "_bd_plan_ref", None) or {}).get("plan"))
        if _neu:
            entry["reserve_map"] = _neu
            entry["reserve_map_voll"] = True
        if entry.get("reserve"):
            # (emm1769) schon reserviert, aber vielleicht mit der alten Menge:
            # die neuen Mengen gelten trotzdem
            if _neu:
                config.save_settings(self.settings)
            return False
        # (emm1769) nur ein OFFENES Buendel reserviert fuer seine Plaene - aus
        # einem abgeschlossenen reservierte sonst niemand
        if (not entry.get("reserve_map")
                or str(entry.get("id"))
                in self.buendel_mitglieder(self.settings)):
            return False
        entry["reserve"] = True
        config.save_settings(self.settings)
        if hasattr(self, "_reload_saved_plans"):
            self._reload_saved_plans()
        self._flash_tip(t("Plan frozen \u2713") + " \u00b7 " + t("material reserved"))
        return True

    def _bd_contract_knopf(self, hat_preis):
        """Contract-Knopf zeigen und blinken lassen, solange dieser Bauplan
        KEINEN Verkaufspreis hat.

        NUTZER, 15.09.2026: der Knopf soll ersichtlich sein und "im richtigen
        Moment" blinken wie der Markt-Scan-Knopf. Der richtige Moment ist
        genau der, in dem das Verkaufsfeld leer bleibt - bei Capitals, die in
        Jita keine Sell-Orders haben und deren Contract-Preise noch nicht
        geladen sind.

        DER TIMER HAENGT AM KNOPF, nicht am Hauptfenster: der Bauplan-Dialog
        wird bei jedem Oeffnen neu gebaut, ein Timer am Fenster zeigte danach
        auf einen geloeschten Knopf (in PySide6 ein harter Absturz, kein
        Python-Fehler). Als Kind des Knopfes stirbt er mit ihm.

        Eine Anzeige darf den Bauplan NIE kosten - deshalb steht alles in
        try/except, wie beim Rest der Fuell-Funktion.
        """
        btn = getattr(self, "_bd_ct_btn", None)
        if btn is None:
            return
        try:
            from PySide6.QtCore import QTimer as _QTimer
            btn.setVisible(not hat_preis)
            tmr = getattr(btn, "_ct_blink_timer", None)
            if hat_preis:
                if tmr is not None and tmr.isActive():
                    tmr.stop()
                btn.setStyleSheet(getattr(btn, "_ct_css", ""))
                btn._ct_blink_an = False
                return
            if tmr is None:
                tmr = _QTimer(btn)          # Kind des Knopfes, s. oben
                tmr.setInterval(700)        # derselbe Takt wie der Markt-Scan

                def _schritt(_b=btn):
                    try:
                        _b._ct_blink_an = not getattr(_b, "_ct_blink_an", False)
                        self._blink_rahmen(_b, _b._ct_blink_an,
                                           getattr(_b, "_ct_css", ""))
                    except Exception:
                        pass
                tmr.timeout.connect(_schritt)
                btn._ct_blink_timer = tmr
            if not tmr.isActive():
                tmr.start()
        except Exception:
            pass

    def _corp_rollen(self, client_id, chars, out):
        """Gemeinsamer Anfang JEDES Corp-Abrufs (1.1.0 aus `_corp_bau_daten`
        herausgeloest): je Charakter Corp, Scopes und Rollen, daraus
        `corp.abrufplan` fuer Director (Assets/Blaupausen) und
        Factory_Manager (Jobs). Fuellt `relink`, `failed`, `ohne_rolle` in
        `out`. Gibt (namen, plan, plan_jobs) zurueck. EINE Stelle - sonst prueften
        Bauplan und My Blueprints Scopes und Rollen auf zwei Arten."""
        from .. import corp as _corp
        import time as _time_r
        namen = {c["character_id"]: c.get("character_name", "?") for c in chars}
        corp_von, rollen_von = {}, {}
        with _ROLLEN_LOCK:
            self._corp_rollen_holen(client_id, chars, out, namen, corp_von,
                                    rollen_von, _time_r.time())
        plan, ohne = _corp.abrufplan(chars, corp_von, rollen_von, _corp.ROLLE_ASSETS)
        plan_jobs, _ = _corp.abrufplan(chars, corp_von, rollen_von, _corp.ROLLE_JOBS)
        # (emm1617) Fehlt etwas durch die Luecke? Nein, wenn die Corp des
        # Charakters bekannt ist und ein ANDERER sie abruft (24 Charaktere
        # einer Corp, einer antwortet nicht). Sonst gilt der Corp-Teil als
        # unvollstaendig: kein Haken faellt, keine Blaupause verschwindet.
        if out.get("unknown"):
            _off1617 = [c["character_id"] for c in chars
                        if rollen_von.get(c["character_id"]) is None
                        and namen.get(c["character_id"],
                                      str(c["character_id"])) not in out["relink"]]
            if any(corp_von.get(c) not in plan for c in _off1617):
                out["bp_ok"] = False
            if any(corp_von.get(c) not in plan_jobs for c in _off1617):
                out["jobs_ok"] = False
        # ALLE Directors je Corp (emm306): My Blueprints zeigt die Corp-Zeilen
        # unter JEDEM von ihnen, abgerufen wird trotzdem nur einmal.
        out["directors"] = _corp.alle_mit_rolle(chars, corp_von, rollen_von,
                                                _corp.ROLLE_ASSETS)
        for corp_id in ohne:
            # Nur melden, wenn es nicht schon am fehlenden Scope liegt -
            # sonst stehen zwei Hinweise fuer eine Ursache da.
            if all(rollen_von.get(c) is None for c in ohne[corp_id]):
                continue
            out["ohne_rolle"].append(esi.fetch_corporation_name(corp_id))
        return namen, plan, plan_jobs

    @staticmethod
    def _corp_unbekannt_merken(out, text):
        """(emm1617) Von EINEM Charakter ist die Corp oder die Rolle nicht
        bekannt: melden und Jobs/Blaupausen als unvollstaendig fuehren -
        `_corp_rollen` nimmt das zurueck, wenn ein anderer Charakter
        derselben Corp den Abruf traegt."""
        out["failed"].append(text)
        out["unknown"] = int(out.get("unknown") or 0) + 1

    def _corp_rollen_holen(self, client_id, chars, out, namen, corp_von,
                           rollen_von, jetzt):
        """Je Charakter Corp, Scopes, Rollen (Rollen aus `_ROLLEN_STAND`, wenn
        juenger als ROLLEN_GUELTIG_SEK). Nach dem ERSTEN 420/429 wird kein
        weiterer Charakter mehr gefragt - jeder weitere Fehler verlaengert
        die ESI-Sperre nur (vorher: neun Fehler je Abruf, zwei Abrufe)."""
        _gesperrt = False
        for ch in chars:
            cid = ch["character_id"]
            corp_von[cid] = esi.fetch_character_corporation(cid)
            # (emm1617) "WIR WISSEN ES NICHT" IST NICHT "GIBT ES NICHT": blieb
            # die Corp-Frage oder der Token-Abruf haengen, fehlten Hangar,
            # Jobs und Blaupausen der Corp OHNE Fehlermeldung - und der
            # Bestand galt als vollstaendig. Jetzt steht es in `failed`, und
            # Jobs/Blaupausen gelten als unvollstaendig (alter Stand bleibt).
            if not corp_von[cid]:
                rollen_von[cid] = None
                self._corp_unbekannt_merken(
                    out, t("Corporation: {name}").format(name=namen.get(cid, cid)))
                continue
            try:
                _gs = esi.granted_scopes(client_id, cid)
            except Exception as _ge:
                self._log_exception(f"Corp: Scopes {namen.get(cid, cid)}", str(_ge))
                rollen_von[cid] = None
                self._corp_unbekannt_merken(
                    out, t("Corp roles: {name}").format(name=namen.get(cid, cid)))
                continue
            if config.CORP_ROLES_SCOPE not in _gs or config.CORP_ASSETS_SCOPE not in _gs:
                # Token ohne Corp-Scope: der Charakter wurde VOR dem
                # Einschalten verknuepft. Beim Namen nennen - "0 Bestand"
                # waere die falsche Aussage.
                out["relink"].append(namen.get(cid, str(cid)))
                rollen_von[cid] = None
                continue
            _alt = _ROLLEN_STAND.get((client_id, cid))
            if _alt is not None and jetzt - _alt[0] < ROLLEN_GUELTIG_SEK:
                rollen_von[cid] = set(_alt[1])
                continue
            if _gesperrt:
                rollen_von[cid] = None
                self._corp_unbekannt_merken(
                    out, t("Corp roles: {name}").format(name=namen.get(cid, cid)))
                continue
            try:
                rollen_von[cid] = esi.fetch_character_roles(client_id, cid)
                _ROLLEN_STAND[(client_id, cid)] = (jetzt, set(rollen_von[cid]))
            except Exception as _re:
                self._log_exception(f"Corp: Rollen {namen.get(cid, cid)}", str(_re))
                rollen_von[cid] = None
                self._corp_unbekannt_merken(
                    out, t("Corp roles: {name}").format(name=namen.get(cid, cid)))
                if _ist_limit_fehler(_re):
                    _gesperrt = True

    def _corp_blaupausen(self, client_id, chars, mit_belegten=False):
        """NUR die Corp-Blaupausen (1.1.0, Discord-Wunsch: "Blueprints im
        Corp-Hangar") - ohne den teuren Asset-Abruf und UNABHAENGIG vom
        Schalter "Subtract assets". Vorher kamen Corp-Blaupausen nur ueber
        `_corp_bau_daten` im Bestands-Worker, der nur mit diesem Schalter
        laeuft; My Blueprints kannte sie gar nicht.

        Gleiche Grenzen wie der Bauplan: Schalter `use_corp`, gewaehlte
        Hangar-Divisions, je Corporation EIN Abruf (`corp.abrufplan`, sonst
        stuende dieselbe Blaupause je Charakter einmal da). Blaupausen in
        einem laufenden Corp-Job fehlen (`esi.blaupausen_in_jobs`), mit
        `mit_belegten=True` stehen sie markiert dabei (Ueberblick).
        Jede Blaupause traegt `_corp_name`."""
        from .. import corp as _corp
        out = {"blueprints": [], "corps": [], "ohne_rolle": [], "relink": [],
               "failed": [], "aktiv": False, "bp_ok": True,
               "keine_division": False, "jobs_failed": []}
        if not chars or not self.settings.get("use_corp"):
            return out
        out["aktiv"] = True
        divisions = _corp.divisions_bereinigt(self.settings.get("corp_divisions"))
        if not divisions:
            out["keine_division"] = True
            return out
        namen, plan, plan_jobs = self._corp_rollen(client_id, chars, out)
        _jobs = []
        for corp_id, cid in plan.items():
            cname = esi.fetch_corporation_name(corp_id)
            try:
                _bps = esi.fetch_corporation_blueprints(client_id, cid, corp_id,
                                                        divisions)
            except Exception as _be:
                self._log_exception(f"Corp: Blaupausen {cname}", str(_be))
                out["failed"].append(t("Corp blueprints: {name}").format(name=cname))
                out["bp_ok"] = False
                continue
            for _b in _bps:
                _b["_corp_name"] = cname
                # Unter JEDEM Director dieser Corp steht die Corp-Blaupause
                # in My Blueprints (emm306; ERSETZT emm301 "nur unter dem
                # einen, ueber den geladen wurde" - `_via_cid` ist weg).
                _b["_via_cids"] = list(out["directors"].get(corp_id) or [cid])
            out["blueprints"].extend(_bps)
            out["corps"].append({"corp_id": int(corp_id), "name": cname,
                                 "via": namen.get(cid, str(cid))})
            _jcid = plan_jobs.get(corp_id)
            if _jcid is None:
                continue
            try:
                _jobs.extend(esi.fetch_corporation_jobs(client_id, _jcid, corp_id))
            except Exception as _je:
                self._log_exception(f"Corp: Jobs {cname}", str(_je))
                out["failed"].append(t("Corp jobs: {name}").format(name=cname))
                out["jobs_failed"].append(out["failed"][-1])    # emm1870
        if _jobs and out["blueprints"]:
            _frei, _belegt = esi.blaupausen_in_jobs(out["blueprints"], _jobs)
            out["blueprints"] = _frei + _belegt if mit_belegten else _frei
        return out

    def _corp_bau_daten(self, client_id, chars, loc_ids):
        """Corp-Hangar fuers Bauen (1.0.8): Bestand, Blueprints, Jobs.

        Laeuft im Bestands-Worker, NICHT im Oberflaechen-Faden. Gibt ein
        dict zurueck, das der Worker in seinen Pool mischt:
          summe      {type_id: Menge} aus den gewaehlten Divisions
          blueprints [wie fetch_blueprints]
          jobs       {corporation_id: [Jobs]} - unter der CORP-Nummer, damit
                     der virtuelle Bestand sie wie einen Charakter behandelt
          corps      [{"name", "via", "divisions": {n: Name}, "rows": n}]
          ohne_rolle [Corp-Namen ohne Director unter den Charakteren]
          relink     [Charakter-Namen, deren Token den Corp-Scope nicht hat]
          keine_division  True, wenn der Schalter an ist, aber nichts gewaehlt
          failed     [Texte fuer die Fehlerliste]

        `loc_ids`: None = ueberall, sonst nur diese Strukturen - dieselbe
        Grenze wie beim eigenen Bestand.

        DER RIEGEL GEGEN DIE VERDREIFACHUNG steckt in corp.abrufplan: je
        Corporation genau EIN Abruf. Drei Charaktere derselben Corp liefern
        denselben Hangar; ungeprueft zaehlte er dreifach und der Plan kaufte
        ZU WENIG (CLAUDE.md, Abschnitt Corp-Assets).

        Jeder Einzelschritt ist abgefangen: ein fehlgeschlagener Corp-Abruf
        landet in `failed` und im fehler.log, er reisst nie den Bestand der
        Charaktere mit.
        """
        from .. import corp as _corp
        leer = {"summe": {}, "blueprints": [], "jobs": {}, "corps": [],
                "ohne_rolle": [], "relink": [], "keine_division": False,
                "failed": [], "aktiv": False, "bp_ok": True, "jobs_ok": True,
                "luecke": [],                                      # emm1864
                "bp_failed": [],                                   # emm1868
                # {location_id: character_id} - Orte mit Corp-Assets (unge-
                # filtert) und der Charakter, der sie aufloesen kann; fuer
                # "Find locations and link all" (Tester-Befund 19.09.2026).
                "orte": {},
                # {corp_id: Hangar-Stand} der gelungenen Abrufe (emm1647)
                "asset_ts": {}}
        if not self.settings.get("use_corp"):
            return leer
        out = dict(leer)
        out["asset_ts"] = {}
        out["luecke"] = []
        out["bp_failed"] = []
        out["aktiv"] = True
        divisions = _corp.divisions_bereinigt(self.settings.get("corp_divisions"))
        if not divisions:
            out["keine_division"] = True
            return out
        namen, plan, plan_jobs = self._corp_rollen(client_id, chars, out)
        _ctypes = esi.container_type_ids_safe()
        for corp_id, cid in plan.items():
            cname = esi.fetch_corporation_name(corp_id)
            try:
                assets = esi.fetch_corporation_assets(client_id, cid, corp_id)
                for _o in _corp.orte(assets):
                    out["orte"].setdefault(int(_o), cid)
                from .mw_helpers import verlinkte_struktur_ids as _vsi1243
                summe, je_div = _corp.corp_bestand(
                    assets, divisions, loc_ids, _ctypes,
                    frachter_typen=esi.frachter_type_ids_safe(),
                    frachter_orte=_vsi1243(self.settings))
                for _t, _q in summe.items():
                    out["summe"][int(_t)] = out["summe"].get(int(_t), 0) + int(_q)
                if esi._assets_meta.get(int(corp_id)):
                    out["asset_ts"][int(corp_id)] = float(
                        esi._assets_meta[int(corp_id)])
            except Exception as _ae:
                self._log_exception(f"Corp: Assets {cname}", str(_ae))
                out["luecke"].append(cname)
                out["failed"].append(t("Corp assets: {name}").format(name=cname))
                # (emm1617) Blaupausen sind ein EIGENER Abruf: das `continue`
                # hier ueberging sie, `bp_ok` blieb True - die Corp-
                # Blaupausen verschwanden, und der Plan deckelte zu streng.
                je_div = {}
            try:
                div_namen = _corp.division_namen(
                    esi.fetch_corporation_divisions(client_id, cid, corp_id),
                    divisions)
            except Exception as _de:
                self._log_exception(f"Corp: Divisions {cname}", str(_de))
                div_namen = _corp.division_namen(None, divisions)
            try:
                out["blueprints"].extend(
                    esi.fetch_corporation_blueprints(client_id, cid, corp_id,
                                                     divisions))
            except Exception as _be:
                self._log_exception(f"Corp: Blaupausen {cname}", str(_be))
                out["bp_failed"].append(
                    t("Corp blueprints: {name}").format(name=cname))
                out["failed"].append(out["bp_failed"][-1])
                out["bp_ok"] = False
            out["corps"].append({"corp_id": int(corp_id), "name": cname,
                                 "via": namen.get(cid, str(cid)),
                                 "divisions": div_namen,
                                 "rows": sum(je_div.values())})
        import time as _zeit1582
        from .mw_helpers import jobs_letzter_stand as _jls1582
        _gut1582 = self.__dict__.setdefault("_bd_jobs_gut", {})
        for corp_id, cid in plan_jobs.items():
            cname = esi.fetch_corporation_name(corp_id)
            try:
                out["jobs"][int(corp_id)] = esi.fetch_corporation_jobs(
                    client_id, cid, corp_id, include_delivered=True)
                _gut1582[("corp", int(corp_id))] = (
                    _zeit1582.time(), list(out["jobs"][int(corp_id)] or []))
            except Exception as _je:
                self._log_exception(f"Corp: Jobs {cname}", str(_je))
                out["failed"].append(t("Corp jobs: {name}").format(name=cname))
                # (emm1582) CORP = CHARAKTER: auch hier die letzte gute Liste
                _al1582 = _jls1582(_gut1582.get(("corp", int(corp_id))),
                                   _zeit1582.time())
                if _al1582 is not None:
                    out["jobs"][int(corp_id)] = _al1582
                out["luecke"].append(cname)     # emm1868: auch mit Ersatz
                # jobs_ok speist den Fehlklick-Abgleich (emm482): ohne die
                # Corp-Jobs darf kein Haken entfernt werden - derselbe Riegel
                # wie bei einem gescheiterten Charakter-Abruf (emm351).
                out["jobs_ok"] = False
        # Corp-Blaupausen, die gerade in einem Corp-Job stecken (Research,
        # Kopie, Fertigung), sind im Spiel nicht greifbar - wie bei den
        # persoenlichen (esi.fetch_blueprints, 26.09.2026). Ohne Job-Abruf
        # (keine Rolle / Fehler) bleibt die Liste wie sie ist.
        _alle_jobs = [j for _js in out["jobs"].values() for j in (_js or [])
                      if not j.get("alt_stand")]             # emm1582
        out["blueprints_belegt"] = []
        if _alle_jobs and out["blueprints"]:
            out["blueprints"], out["blueprints_belegt"] = esi.blaupausen_in_jobs(
                out["blueprints"], _alle_jobs)
        return out

    # ---- Reprocessing im Bauplan (1.0.9, Weg B) ----------------------------
    # Compressed Ore statt Minerale kaufen - NUR mit dem Schalter in der
    # Rezeptstruktur (Standard aus). Aus: kein Rechenpfad beruehrt. Die
    # Logik liegt in eve_trader/reprocess.py, die Ausbeute-Formel in industry
    # (gegen die Messung vom 18.09.2026 geprueft).

    def _bd_buy_order_daten(self):
        """(beste Buy-Order je Item, Broker Fee, Quelle der Gebuehr) am
        Kauf-Hub - EINE Stelle fuer die Buy-Karten UND fuer die Entscheidung
        des Plans im Buy-Modus (emm1444, Regel 9)."""
        hub = getattr(self, "_bd_buy_hub_a", None)
        bm = {}
        for s in (self._bau_plan_snapshot(hub) or []):
            try:
                _bk1473 = store.kauf_zu_schlagen(s)
                if _bk1473 > 0:
                    bm[int(s["type_id"])] = _bk1473
            except (KeyError, TypeError, ValueError):
                continue
        # (emm1272, zweite Durchsicht) DIE BROKER FEE DES EINKAUFS-HUBS: mit
        # `None` kam immer der Block der Einstellungen zurueck - der gilt am
        # Scan-Hub. Jetzt die des Gebuehren-Charakters AM Kauf-Hub (seine
        # Standings dort); ohne ihn weiter der Block.
        _tax, broker, quelle = self._fees_for_hub(
            self.settings, self.settings.get("fees_char_id"), hub or "jita")
        return bm, broker, quelle

    def _bd_buy_ansicht_material(self, plan):
        """Material der Einkaufsliste zu Buy-Order-Preisen (emm1258) ->
        Ergebnis von `buy_order_material` plus "broker"/"quelle"/"n", oder
        None, wenn der Plan nichts kauft.

        Buy-Order-Preise aus DERSELBEN Preisliste wie die Sell-Preise des
        Plans (`_bau_plan_snapshot` des Kauf-Hubs, Spalte buy_max); Tick wie
        die Shopping list (`_overbid_price`). Broker Fee: die des
        Gebuehren-Charakters der Einstellungen am Kauf-Hub
        (`_bd_buy_order_daten`), der Tooltip nennt den Satz."""
        from .mw_helpers import buy_order_material
        buy = industry.kauf_zu_bezahlen(plan)                   # emm1603
        if not buy:
            return None
        bm, broker, quelle = self._bd_buy_order_daten()
        pm = getattr(self, "_bd_pricemap", None) or {}
        erg = buy_order_material(buy, bm, pm.get, broker, self._overbid_price)
        # (emm1445) Posten, deren Buy-Order WEIT unter dem Sell-Preis liegt.
        from .mw_helpers import buy_order_weit as _bow1445
        erg["weit"] = _bow1445(buy, bm, pm.get, broker, self._overbid_price)
        erg["broker"] = float(broker or 0.0)
        erg["quelle"] = quelle
        erg["n"] = (len(erg["mit_order"]) + len(erg["sell_preis"])
                    + len(erg["ohne_preis"]))
        return erg

    def _bd_buy_pille(self, karte, neu_rechnen):
        """Die kleine Pille "Sell | Buy" in der Titelzeile der Build-cost-
        Karte (emm1258). So hoch wie die Titelschrift - sie soll nicht
        ablenken. Ein Klick stellt die Ansicht um und rechnet neu."""
        from PySide6.QtWidgets import QWidget as _QW1258
        from ..sprache import t as _txt
        box = _QW1258()
        lay = QHBoxLayout(box)
        lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(0)
        b_sell = QPushButton(_txt("Sell"))
        b_buy = QPushButton(_txt("Buy"))
        # (emm1444) etwas hoeher als die Titelschrift: die Pille ist jetzt
        # der Schalter der Einkaufsart und soll auffallen.
        _h = max(20, int(karte.cap_lbl.sizeHint().height()) + 5)
        for _b in (b_sell, b_buy):
            _b.setCheckable(True)
            _b.setCursor(Qt.PointingHandCursor)
            _b.setFocusPolicy(Qt.NoFocus)
            _b.setFixedHeight(_h)
            lay.addWidget(_b)
        self._bd_buy_btns = (b_sell, b_buy)

        def _wahl(buy):
            if (getattr(self, "_bd_frozen", None) or {}).get("plan_snapshot"):
                # (emm1447) eingefroren: der Einkauf steht fest.
                self._bd_buy_pille_stil(True)
                return
            if bool(getattr(self, "_bd_buy_ansicht", False)) != bool(buy):
                self._bd_buy_ansicht = bool(buy)
                neu_rechnen()
            else:
                # (emm1447) den Stand des Plans mitgeben - ohne ihn gab ein
                # Klick auf die aktive Seite die Pille eines eingefrorenen
                # Plans wieder frei.
                self._bd_buy_pille_stil(bool(
                    (getattr(self, "_bd_frozen", None) or {})
                    .get("plan_snapshot")))
        b_sell.clicked.connect(lambda: _wahl(False))
        b_buy.clicked.connect(lambda: _wahl(True))
        karte.cap_row.addWidget(box)
        self._bd_buy_pille_stil()
        return box

    def _bd_buy_pille_stil(self, eingefroren=False):
        """Pille, Karten-Titel und Tooltip auf den Stand der Ansicht
        (emm1258). Aktiv "Sell" = grau, aktiv "Buy" = Amber; die drei
        Karten tragen bei "Buy" den Zusatz "\u00b7 buy orders" im Titel -
        eine Zahl mit anderer Bedeutung bekommt einen anderen Namen."""
        from ..sprache import t as _txt
        btns = getattr(self, "_bd_buy_btns", None)
        if not btns:
            return
        an = bool(getattr(self, "_bd_buy_ansicht", False))
        info = getattr(self, "_bd_bo_info", None) if an else None
        # (emm1445) Mit zusaetzlichen Kauf-Hubs gibt es den Buy-Modus nicht.
        _mh1445 = (bool(getattr(self, "_bd_buy_mh_sperre", False))
                   and not eingefroren)

        def _css(aktiv, farbe, links):
            # Rundung und Schrift aus dem Thema (aa885/aa170), nichts
            # fest eingetippt.
            # (emm1444, Nutzer 14.12.2026: "mach dann aber die Symbole
            # erkenntlicher amber farben oder so") - die Pille ist jetzt
            # ein SCHALTER DER EINKAUFSART, kein Nebenbei mehr: die aktive
            # Seite ist eine amberne Flaeche, die andere amber umrandet.
            _r = (f"border-top-left-radius:{theme.RAD_PILLE}; "
                  f"border-bottom-left-radius:{theme.RAD_PILLE};"
                  if links else
                  f"border-top-right-radius:{theme.RAD_PILLE}; "
                  f"border-bottom-right-radius:{theme.RAD_PILLE};"
                  f" border-left:none;")
            _bg = farbe if aktiv else "transparent"
            _fg = theme.BG if aktiv else farbe
            return (f"QPushButton{{background:{_bg}; color:{_fg}; "
                    f"border:1px solid {farbe}; {_r} "
                    f"padding:1px 10px; font-size:{theme.FS_BASE}; "
                    f"font-weight:700;}}"
                    f"QPushButton:disabled{{color:"
                    f"{theme.BG if aktiv else theme.MUTED};}}")
        btns[0].setStyleSheet(_css(not an, theme.AMBER, True))
        btns[1].setStyleSheet(_css(an, theme.AMBER, False))
        for _b, _on in ((btns[0], not an), (btns[1], an)):
            _b.blockSignals(True)
            _b.setChecked(_on)
            _b.blockSignals(False)
            _b.setEnabled(not eingefroren and not _mh1445)
        tip = _txt(
            "How you buy the missing materials - the whole plan is "
            "calculated for it.\n"
            "Sell: you buy right away from the sell orders. Large "
            "quantities eat into the order book (market depth); where the "
            "orders get more expensive than building, the plan builds.\n"
            "Buy: you buy with your own buy orders \u2013 one tick above the "
            "best buy order, plus the broker fee. No market depth; build or "
            "buy is decided with these prices.\n"
            "Switching recalculates run planner and shopping list as well.")
        if _mh1445:
            tip += "\n\n" + _txt(
                "Not available while a buy hub is chosen under \u201eBuy "
                "from\u201c (Multi-Hub card): there each hub has its own "
                "choice of sell or buy orders.")
        if info and info.get("weit"):
            tip += "\n\n" + _txt(
                "\u26a0 {n} item(s) on this list have a best buy order far "
                "below the sell price (e.g. {wer}). An order at that price "
                "may never fill - check before you rely on it.").format(
                    n=len(info["weit"]),
                    wer=", ".join(info.get("weit_namen") or []) or "\u2013")
        if eingefroren:
            tip += "\n\n" + _txt("Frozen plan: the purchase is fixed, so "
                                 "there is nothing to switch.")
        elif info:
            tip += "\n\n" + _txt(
                "Now: {mit} of {n} items priced with a buy order, {sell} at "
                "the sell price (no buy order at the hub, or it would cost "
                "more), {ohne} without any price.\nBroker fee {pct} % "
                "({quelle}). Build cost at sell prices: {alt}; with buy "
                "orders: {neu}.").format(
                    mit=len(info["mit_order"]), n=info["n"],
                    sell=len(info["sell_preis"]),
                    ohne=len(info["ohne_preis"]),
                    pct=f"{info['broker'] * 100:.2f}",
                    quelle=info.get("quelle") or "\u2013",
                    alt=f"{float(info.get('total_sell') or 0):,.0f}".replace(",", "'"),
                    neu=f"{float(info.get('total') or 0):,.0f}".replace(",", "'"))
        for _b in btns:
            _b.setToolTip(tip)
        for _k in (getattr(self, "_bd_buy_karten", None) or ()):
            _lbl = getattr(_k, "cap_lbl", None)
            if _lbl is None:
                continue
            if an:        # (emm1446) am Modus, nicht an der Auskunft
                _lbl.setText(f"{_k.cap_text} \u00b7 " + _txt("buy orders"))
                _lbl.setStyleSheet(f"font-size:11px; color:{theme.AMBER};")
            else:
                _lbl.setText(_k.cap_text)
                _lbl.setStyleSheet("font-size:11px;")

    def _reprocess_struktur(self):
        """Die Struktur, an der reprocesst wird: die gewaehlte, sonst die
        erste Refinery der Liste, sonst eine NPC-Station (50 %)."""
        structs = self.settings.get("bau_structures", []) or []
        wahl = self.settings.get("bau_reprocess_struct")
        npc = {"type": "npc", "name": t("NPC station"), "id": "npc", "rigs": []}
        if wahl == "npc":
            return npc
        for s in structs:
            if wahl and s.get("id") == wahl:
                return s
        for s in structs:
            if (s.get("type") or "").lower() in reprocess.REFINERY_NAMEN:
                return s
        return npc

    def _reprocess_implants_wirksam(self):
        """{cid(int): {"pct", "name", "hand"}} - erkannt per ESI
        (settings["bau_char_reproc_implant"]), UEBERSCHRIEBEN von der Hand-
        Wahl (settings["bau_char_reproc_implant_hand"], {str(cid): tid},
        0 = keins). emm345 (Nutzer: Peanut Motor hat das RX-804 in einem
        Jump-Clone - ESI kennt nur den aktiven Clone - "da muesste man
        irgendwo die Option einfuegen")."""
        out = {}
        for k, v in (self.settings.get("bau_char_reproc_implant", {}) or {}).items():
            try:
                pct = float((v or {}).get("pct") or 0.0)
                if pct > 0.0:
                    out[int(k)] = {"pct": pct, "name": str((v or {}).get("name") or ""),
                                   "hand": False}
            except (TypeError, ValueError):
                continue
        hand = self.settings.get("bau_char_reproc_implant_hand", {}) or {}
        if hand:
            bekannt = industry.reprocess_implants()
            for k, tid in hand.items():
                try:
                    cid, tid = int(k), int(tid)
                except (TypeError, ValueError):
                    continue
                if tid == 0:
                    out.pop(cid, None)
                    continue
                e = bekannt.get(tid)
                if e and float(e.get("value") or 0) > 0:
                    out[cid] = {"pct": float(e["value"]), "name": str(e.get("name") or ""),
                                "hand": True}
        return out

    def _reprocess_implants_map(self):
        """{cid(int): prozent} - ESI-Erkennung plus Hand-Wahl (emm345)."""
        return {c: v["pct"] for c, v in self._reprocess_implants_wirksam().items()}

    def _reprocess_implants_text(self):
        """Eine Zeile fuer die Karte: "Peanut Motor RX-804 +4 %, ..." oder "".
        """
        m = self._reprocess_implants_wirksam()
        if not m:
            return ""
        namen = {int(c["character_id"]): (c.get("character_name") or str(c["character_id"]))
                 for c in store.list_characters()}
        teile = []
        for k, v in sorted(m.items(), key=lambda kv: namen.get(int(kv[0]), str(kv[0]))):
            # de_scan6: aus - Item-NAME aus der SDE (Praefix kuerzen), kein Anzeigetext
            kurz = str(v.get("name") or "").replace("Zainou 'Beancounter' Reprocessing ", "")
            # de_scan6: an
            teile.append(f"{namen.get(int(k), k)} {kurz} +{v['pct']:g} %"
                         + (" " + t("(by hand)") if v.get("hand") else ""))
        return ", ".join(teile)

    def _repro_char_neu_waehlen(self, schritte, basis):
        """GEFRORENER PLAN (emm361, Nutzer: "RX-804 bei Peanut von Hand
        gesetzt, trotzdem will der Runplaner einen anderen Char"): der
        Schnappschuss traegt den Charakter vom Einfrier-Tag. Die MENGEN
        bleiben (das Erz ist gekauft), aber WER reprocesst, wird mit den
        heutigen Skills und Implantaten neu bestimmt - samt seiner Ausbeute
        fuer die Anzeige. Ohne Skills/Basis: unveraendert."""
        if not schritte or basis is None:
            return schritte
        skills = self.settings.get("bau_char_skills", {}) or {}
        if not skills:
            return schritte
        imp = self._reprocess_implants_map()
        ids = industry.reprocess_skill_ids()
        erz_sk = industry.reprocess_erz_skill()
        pm = getattr(self, "_bd_pricemap", None) or {}
        cid = reprocess.ein_charakter(schritte, lambda t: pm.get(t, 0) or 0,
                                      skills, imp, ids, erz_sk)
        if cid is None:
            return schritte
        af = reprocess.ausbeute_funktion(basis, skills, imp, ids, erz_sk, fest=cid)
        out = []
        for st in schritte:
            neu = dict(st)
            try:
                a, c = af(st.get("erz"))
            except Exception:
                a, c = None, None
            if a is not None and c is not None:
                neu["char"] = int(c)
                neu["ausbeute"] = float(a)
            out.append(neu)
        return out

    def _reproc_implants_hand(self, wahl=None, fertig=None):
        """"Set by hand..." (emm345): je Charakter Auto (ESI) / keins / ein
        RX-80X. `wahl` ({str(cid): tid | 0 | None}) nur fuer die b-Suite,
        sonst fragt ein Dialog. None = Auto. -> True, wenn uebernommen."""
        bekannt = industry.reprocess_implants()
        if wahl is None:
            chars = store.list_characters()
            if not chars:
                self._flash_tip(t("No characters/client ID linked."))
                return False
            if not bekannt:
                self._flash_tip(t("No reprocessing implant data \u2013 run \u201eLoad SDE\u201c once."))
                return False
            from PySide6.QtWidgets import QDialog, QDialogButtonBox, QFormLayout
            dlg = QDialog(self._tool_parent())
            dlg.setWindowTitle(t("Reprocessing implants"))
            dv = QVBoxLayout(dlg)
            hin = QLabel(t("ESI only sees the implants of the ACTIVE clone. If you "
                           "reprocess in a jump clone, choose its implant here."))
            hin.setWordWrap(True); hin.setObjectName("Muted")
            dv.addWidget(hin)
            fl = QFormLayout()
            alt = self.settings.get("bau_char_reproc_implant_hand", {}) or {}
            boxen = {}
            for ch in sorted(chars, key=lambda c: str(c.get("character_name") or "")):
                cid = str(int(ch["character_id"]))
                cb = QComboBox()
                cb.addItem(t("Auto (ESI)"), None)
                cb.addItem(t("No implant"), 0)
                for tid, e in sorted(bekannt.items(), key=lambda kv: float(kv[1].get("value") or 0)):
                    # de_scan6: aus - Item-NAME aus der SDE
                    cb.addItem(f"{e.get('name')} (+{float(e.get('value') or 0):g} %)", int(tid))
                    # de_scan6: an
                ix = cb.findData(alt.get(cid)) if cid in alt else 0
                cb.setCurrentIndex(ix if ix >= 0 else 0)
                fl.addRow(str(ch.get("character_name") or cid), cb)
                boxen[cid] = cb
            dv.addLayout(fl)
            bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
            bb.accepted.connect(dlg.accept); bb.rejected.connect(dlg.reject)
            dv.addWidget(bb)
            if dlg.exec() != QDialog.Accepted:
                return False
            wahl = {cid: cb.currentData() for cid, cb in boxen.items()}
        neu = {}
        for k, v in (wahl or {}).items():
            if v is None:
                continue
            try:
                neu[str(int(k))] = int(v)
            except (TypeError, ValueError):
                continue
        self.settings["bau_char_reproc_implant_hand"] = neu
        config.save_settings(self.settings)
        if fertig is not None:
            try:
                fertig()
            except Exception as _fe:
                self._log_exception("Reprocessing: Implantate von Hand", str(_fe))
        return True

    def _load_reproc_implants(self, fertig=None):
        """Reprocessing-Implantate (Zainou 'Beancounter' Reprocessing RX-80X)
        aller verknuepften Charaktere per ESI erkennen und speichern
        (Nutzer 18.09.2026: "Implantate muessen erkannt werden ... direkt im
        Bauplan unter Reprocessing"). Gleicher Scope wie das Fertigungs-
        Implantat (esi-clones.read_implants.v1). Erkennung ueber die SDE-
        Tabelle reprocess_implant - keine hartkodierte ID. `fertig()` wird
        nach dem Speichern gerufen (Karte + Plan nachziehen)."""
        client_id = self.settings.get("client_id")
        chars = store.list_characters()
        if not client_id or not chars:
            self._flash_tip(t("No characters/client ID linked."))
            return
        bekannt = industry.reprocess_implants()
        if not bekannt:
            self._flash_tip(t("No reprocessing implant data – run „Load SDE“ once."))
            return

        def job():
            out, errors = {}, []
            for ch in chars:
                cid = int(ch["character_id"])
                try:
                    implants = esi.fetch_character_implants(client_id, cid)
                except Exception as fehler:
                    errors.append(f"{ch.get('character_name', cid)}: {fehler}")
                    continue
                best = None
                for tid in implants:
                    eintrag = bekannt.get(int(tid))
                    if eintrag and (best is None
                                    or float(eintrag.get("value") or 0) > best["pct"]):
                        best = {"tid": int(tid), "pct": float(eintrag.get("value") or 0),
                                "name": eintrag.get("name") or ""}
                if best:
                    out[str(cid)] = best
            return out, errors

        def done(res):
            out, errors = res
            self.settings["bau_char_reproc_implant"] = out
            config.save_settings(self.settings)
            msg = t("{n} reprocessing implant(s) detected ✓").format(n=len(out))
            if errors:
                msg += "  ·  " + t("{n} error(s) (missing scope? re-link)").format(
                    n=len(errors))
            self._flash_tip(msg)
            if fertig is not None:
                try:
                    fertig()
                except Exception as _fe:
                    self._log_exception("Reprocessing: Implantate nachziehen", str(_fe))
        self._run(Worker(job), done, label=t("Implants …"), overlay=False)

    def _reprocess_opts(self, weg_b=None, weg_a=None):
        """`weg_b`/`weg_a` (emm1594): die Schalter eines GESPEICHERTEN Plans
        (Plan-Karte); ohne Angabe gelten die des offenen Fensters.

        opts["reprocess"] fuer den Plan - oder None, wenn beide Schalter
        aus sind. "on" = Weg B (Erz statt Minerale), "unrefined" = Weg A
        (Unrefined-Reaktionen). Enthaelt die Struktur-Basis und einen
        Fingerabdruck der Skills, damit der Plan-Cache bei neuen Skills
        nicht weiterrechnet."""
        if weg_b is None:
            weg_b = bool(self.settings.get("bau_reprocess_on"))
        if weg_a is None:
            weg_a = bool(self.settings.get("bau_unrefined_on"))
        if not weg_b and not weg_a:
            return None
        s = self._reprocess_struktur()
        basis, info = reprocess.struktur_basis(s, industry.reprocess_struktur_sde())
        skills = self.settings.get("bau_char_skills", {}) or {}
        fp = repr(sorted((str(k), sorted((str(a), int(b or 0))
                                         for a, b in (v or {}).items()))
                         for k, v in skills.items()))
        imps = self._reprocess_implants_map()
        # REPROCESSING-STEUER (emm392, Nutzer 04.10.2026: "werden
        # reprocessing kosten mit einkalkuliert?" -> Feld in der Karte).
        # Prozent der Struktur auf den Wert der Ausgaenge. SEIT emm496 JE
        # STRUKTUR gemerkt (bau_reproc_steuer_map, Nutzer 09.10.2026):
        # neue Plaene uebernehmen die Steuer der gewaehlten Struktur,
        # eine Struktur ohne Eintrag rechnet mit 0 = wie bisher.
        try:
            _st = max(0.0, min(100.0, float(
                (self.settings.get("bau_reproc_steuer_map") or {}).get(
                    str(s.get("id") or "npc"), 0) or 0.0))) / 100.0
        except (TypeError, ValueError):
            _st = 0.0
        return {"on": weg_b, "unrefined": weg_a, "basis": basis, "info": info,
                "struct": s.get("name"), "sid": s.get("id"), "steuer": _st,
                "skills_fp": hash(fp), "implants": tuple(sorted(imps.items()))}

    def _bp_basisname(self, tid, name):
        """Item-Name, aus dem der Blaupausen-Name gebildet wird. Weg A: wird
        X ueber seine Unrefined-Formel gebaut, heisst die Blaupause
        "Unrefined X Reaction Formula" - der Name des Unrefined-Produkts
        ist die Basis, nicht X selbst. Sonst der uebergebene Name."""
        try:
            _uw = (getattr(self, "_bd_unrefined", None) or {}).get(int(tid))
        except (TypeError, ValueError):
            _uw = None
        if not _uw:
            return name
        _nm = (getattr(self, "_bd_names_ref", None) or {}).get(int(_uw.get("u") or 0))
        return _nm if _nm else name

    @staticmethod
    def _kredit_mit_steuer(pfn, ro):
        """Weg A (emm392): die Reprocessing-Steuer mindert den Wert des
        Ruecklaeufers - EINE Stelle fuer Wahl UND Anwenden, sonst entschiede
        eine andere Zahl, als nachher gutgeschrieben wird."""
        try:
            _st = float((ro or {}).get("steuer") or 0.0)
        except (TypeError, ValueError):
            _st = 0.0
        if _st <= 0.0 or pfn is None:
            return pfn
        return lambda tid, _f=pfn: float(_f(tid) or 0.0) * (1.0 - _st)

    def _unrefined_overlay(self, type_id, recipes_basis, price_fn, opts, kredit_pfn=None,
                           fest=None, diagnose=True):
        """Weg A: (Rezepte, Wahl). Ist der Schalter aus, fehlt die Struktur-
        Basis oder gibt es nichts zu tauschen, kommen die Basis-Rezepte
        unveraendert zurueck und die Wahl ist leer. Sonst eine Rezept-KOPIE,
        in der jedes gewaehlte Zwischenmaterial ueber seine Unrefined-Formel
        laeuft - Plan, Baum, Runplaner, Blueprint-Tab und Zeiten folgen dann
        von selbst. Merkt sich Wahl und Ablehnungen fuer die Anzeige.
        `fest` (eingefrorener Plan): die gespeicherte Wahl gilt unveraendert,
        auch wenn Schalter oder Preise inzwischen anders sind."""
        self._bd_unrefined = {}
        self._bd_unrefined_abgelehnt = {}
        if fest is not None:
            wahl = {}
            for _x, _k in (fest or {}).items():
                try:
                    if int(_k["bp"]) > 0 and int(_k["out_je_run"]) > 0:
                        wahl[int(_x)] = dict(_k)
                except (KeyError, TypeError, ValueError):
                    continue
            self._bd_unrefined = wahl
            return reprocess.rezepte_mit_unrefined(recipes_basis, wahl), wahl
        ro = (opts or {}).get("reprocess") or {}
        if not ro.get("unrefined"):
            return recipes_basis, {}
        try:
            karte = industry.reprocess_map()
            kand = reprocess.unrefined_kandidaten(recipes_basis, karte)
            if not kand:
                return recipes_basis, {}
            # SCRAPMETAL-PFAD (gemessen 19.09.2026): 50 % x Scrapmetal
            # Processing - Struktur, Rig, Implantat und Erz-Skill zaehlen
            # hier nicht, deshalb keine Struktur-Basis noetig.
            af = reprocess.scrap_ausbeute_funktion(
                self.settings.get("bau_char_skills", {}) or {},
                industry.reprocess_skill_ids())
            kand = reprocess.unrefined_ausbeute(kand, af)
            ids = set(industry.alle_items_der_kette(type_id, recipes_basis)) | {int(type_id)}
            res = reprocess.unrefined_wahl(
                kand, ids, price_fn, recipes_basis, opts,
                kredit_pfn=self._kredit_mit_steuer(kredit_pfn or price_fn, ro))
        except Exception as _ue:
            self._log_exception("Reprocessing: Unrefined-Wahl", str(_ue))
            return recipes_basis, {}
        self._bd_unrefined = dict(res.get("wahl") or {})
        self._bd_unrefined_abgelehnt = dict(res.get("abgelehnt") or {})
        # DIAGNOSE-DATEI (Nutzer-Befund 19.09.2026: Plan mit Unrefined
        # teurer als ohne): jede Zahl der Entscheidung, nachlesbar.
        if not diagnose:            # Plan-Karte (emm1594): keine Datei
            return (reprocess.rezepte_mit_unrefined(
                recipes_basis, self._bd_unrefined), self._bd_unrefined)
        try:
            import os as _os
            _pfad = _os.path.join(config.app_data_dir(), "unrefined_diagnose.txt")
            with open(_pfad, "w", encoding="utf-8") as _fh:
                _fh.write(reprocess.unrefined_diagnose_text(
                    res, getattr(self, "_bd_names_ref", None) or {},
                    # de_scan5: aus - Diagnose-Datei, nicht Oberflaeche
                    titel=f"(Plan {type_id}, Fracht in Preisen: "
                          f"{'ja' if kredit_pfn is not price_fn else 'nein'})"))
                # de_scan5: an
        except Exception as _ud:
            self._log_exception("Reprocessing: Unrefined-Diagnose", str(_ud))
        return reprocess.rezepte_mit_unrefined(recipes_basis, self._bd_unrefined), self._bd_unrefined

    def _reprocess_erz_ids(self, price_fn):
        """Kandidaten-Erze (Kategorie 25 mit Reprocessing-Ausgang und Preis)
        - fuer die Namensaufloesung, damit `kandidaten()` sie erkennt."""
        try:
            karte = industry.reprocess_map()
            cats = industry.item_category_map()
        except Exception:
            return set()
        out = set()
        for tid in karte:
            info = cats.get(tid)
            if info and info[0] == 25:
                try:
                    if float(price_fn(tid) or 0.0) > 0.0:
                        out.add(int(tid))
                except (TypeError, ValueError):
                    continue
        return out

    def _reprocess_anwenden(self, plan, price_fn, names, ro, kredit_pfn=None,
                            buecher=None, bestand=None, bezahlt=False):
        """Wendet Weg B auf einen fertigen Plan an: Erz-Kaeufe statt
        Mineral-Kaeufe, wo guenstiger. Gibt eine KOPIE zurueck; ohne
        Schalter oder ohne Struktur-Basis bleibt der Plan unveraendert (nur
        plan["reprocess"] traegt dann den Grund). total_cost/mat_cost werden
        um die Ersparnis gesenkt - dieselbe Zahl, die die Schritte nennen.
        Danach Weg A (Unrefined-Schritte + Ruecklaeufer-Gutschrift zum
        reinen Hub-Preis `kredit_pfn`), wenn dessen Schalter an ist.
        `bestand` (emm1582): der fuer diesen Plan zaehlende Bestand - Erz,
        das schon im Hangar liegt, wird zuerst eingeplant.
        `bezahlt` (emm1603): Haken "Stock counts as already paid" - das Erz
        aus dem Bestand kostet dann nichts (`buy_bezahlt`), nur die
        Reprocessing-Steuer bleibt."""
        if not plan or not ro or not (ro.get("on") or ro.get("unrefined")):
            return plan
        neu = dict(plan)
        _kp = self._kredit_mit_steuer(kredit_pfn or price_fn, ro)   # emm392
        _steuer = float(ro.get("steuer") or 0.0)
        basis = ro.get("basis")
        if basis is None:
            neu["reprocess"] = {"schritte": [], "ersparnis": 0.0, "ueberschuss": {},
                                "grund": ((ro.get("info") or {}).get("grund") or "none")
                                if ro.get("on") else None,
                                "struct": ro.get("struct")}
            # Weg A braucht keine Struktur-Basis (Scrapmetal-Pfad).
            return self._unrefined_anwenden(neu, ro, _kp)
        if not ro.get("on"):
            # Nur Weg A: leerer Weg-B-Rahmen, damit die Anzeige einen Block hat.
            neu["reprocess"] = {"schritte": [], "ersparnis": 0.0, "ueberschuss": {},
                                "abgelehnt": {}, "basis": basis, "struct": ro.get("struct"),
                                "info": ro.get("info") or {}}
            return self._unrefined_anwenden(neu, ro, _kp)
        try:
            karte = industry.reprocess_map()
            cats = industry.item_category_map()
            # BLACKLIST GILT AUCH FUER ERZ (Nutzer 19.09.2026: "wir rechnen
            # damit, es zu reprocessen, ABER es kommt weder in die Einkaufs-
            # liste noch in den Runplaner - man bekommt es z. B. von einem
            # Kollegen"). Gruppe "Compressed ore" oder ein Erz-Name im
            # Textfeld: das Erz ist GRATIS - deckt seine Minerale, wird nicht
            # gekauft, Stufe 0 zeigt es nicht.
            _erz_alle = [int(_t) for _t, _i in (cats or {}).items()
                         if _i and _i[0] == 25 and _t in karte]
            try:
                _gratis = self._bau_never_build(_erz_alle, {}, set(), names or {})
            except Exception:
                _gratis = set()
            kand = reprocess.kandidaten(karte, names or {}, cats, price_fn, gratis=_gratis)
            af = reprocess.ausbeute_funktion(
                basis, self.settings.get("bau_char_skills", {}) or {},
                self._reprocess_implants_map(),
                industry.reprocess_skill_ids(), industry.reprocess_erz_skill())
            # MARKTTIEFE (emm491): sell_qty aus dem Scan, gesetzt im
            # Oeffnen-Job neben den Preisen. None (kein Stand) = wie bisher.
            _vorrat = getattr(self, "_bd_vorrat", None)
            # (emm1577) DIE BUECHER DER ERZE: ist die billige Menge einer
            # Sorte leer, weicht die Auswahl auf die naechstguenstige aus.
            # Preise MIT demselben Aufschlag (Fracht), den `price_fn` dem
            # Erz gibt - die Buecher selbst sind roh.
            _pm1577 = getattr(self, "_bd_pricemap", None) or {}
            _bu1577 = {}
            for _e1577 in kand:
                _ob1577 = (buecher or {}).get(_e1577)
                if not _ob1577:
                    continue
                _auf1577 = max(0.0, float(price_fn(_e1577) or 0.0)
                               - float(_pm1577.get(_e1577) or 0.0))
                _bu1577[_e1577] = [(float(_p) + _auf1577, _q)
                                   for _p, _q in _ob1577]
            res = reprocess.plane_erz(plan.get("buy") or {}, price_fn, kand, af,
                                      gratis=_gratis, steuer=_steuer,
                                      vorrat=_vorrat, buecher=_bu1577,
                                      bestand=bestand)
            # EIN CHARAKTER FUER ALLES (Nutzer 19.09.2026): stehen mehrere
            # Charaktere in den Schritten (je Erz der beste), noch einmal
            # mit dem einen planen, der ueber alle Erze am meisten holt.
            _chars_rp = {_s.get("char") for _s in (res.get("schritte") or [])}
            if len(_chars_rp) > 1:
                _skills_rp = self.settings.get("bau_char_skills", {}) or {}
                _einer = reprocess.ein_charakter(
                    res.get("schritte"), price_fn, _skills_rp, self._reprocess_implants_map(),
                    industry.reprocess_skill_ids(), industry.reprocess_erz_skill())
                if _einer is not None:
                    af = reprocess.ausbeute_funktion(
                        basis, _skills_rp, self._reprocess_implants_map(),
                        industry.reprocess_skill_ids(), industry.reprocess_erz_skill(),
                        fest=_einer)
                    res = reprocess.plane_erz(plan.get("buy") or {}, price_fn,
                                              kand, af, gratis=_gratis,
                                              steuer=_steuer, vorrat=_vorrat,
                                              buecher=_bu1577, bestand=bestand)
            # welche Erz-Buecher noch fehlen - `rebuild()` holt sie nach
            res["buch_ids"] = reprocess.erz_buch_ids(
                plan.get("buy") or {}, price_fn, kand, af, steuer=_steuer,
                gratis=_gratis)
        except Exception as _re:
            self._log_exception("Reprocessing: Erz statt Mineral", str(_re))
            neu["reprocess"] = {"schritte": [], "ersparnis": 0.0, "ueberschuss": {},
                                "grund": "fehler", "struct": ro.get("struct")}
            return neu
        res["basis"] = basis
        res["struct"] = ro.get("struct")
        res["info"] = ro.get("info") or {}
        res["erz_on"] = True
        neu["reprocess"] = res
        if res["schritte"]:
            neu["buy"] = res["buy"]
            ersp = float(res.get("ersparnis") or 0.0)
            for key in ("total_cost", "mat_cost"):
                if isinstance(plan.get(key), (int, float)):
                    neu[key] = float(plan[key]) - ersp
            _bez1603 = {}
            for _s1603 in res["schritte"]:
                _e1603 = int(_s1603["erz"])
                _n1603 = min(int((bestand or {}).get(_e1603, 0) or 0),
                             int((res["buy"] or {}).get(_e1603, 0) or 0))
                if _n1603 > 0:
                    _bez1603[_e1603] = _n1603
            if _bez1603 and not bezahlt:
                # (emm1615) OHNE HAKEN: das Erz behaelt seinen Wert, wird aber
                # nicht mehr gefahren (`industry.kauf_zu_fahren`). Traegt der
                # Preis die Fracht ("freight decides too"), geht ihr Anteil
                # hier heraus - sonst steckte sie im Material, waehrend die
                # Frachtzeile sie nicht mehr nennt.
                neu["buy_liegt_da"] = _bez1603
                # Ist der Preis ohne Fracht unbekannt, bleibt alles stehen.
                _roh1615 = kredit_pfn or price_fn
                _fr1615 = sum(
                    _n * max(0.0, float(price_fn(_e) or 0.0)
                             - float(_roh1615(_e) or price_fn(_e) or 0.0))
                    for _e, _n in _bez1603.items())
                for key in ("total_cost", "mat_cost"):
                    if isinstance(neu.get(key), (int, float)):
                        neu[key] = float(neu[key]) - _fr1615
            elif _bez1603:
                neu["buy_bezahlt"] = _bez1603
                _isk1603 = sum(_n * float(price_fn(_e) or 0.0)
                               for _e, _n in _bez1603.items())
                for key in ("total_cost", "mat_cost"):
                    if isinstance(neu.get(key), (int, float)):
                        neu[key] = float(neu[key]) - _isk1603
            surplus = dict(plan.get("surplus") or {})
            for mat, q in (res.get("ueberschuss") or {}).items():
                surplus[int(mat)] = surplus.get(int(mat), 0) + int(q)
            neu["surplus"] = surplus
        return self._unrefined_anwenden(neu, ro, _kp)

    def _unrefined_anwenden(self, plan, ro, kredit_pfn):
        """Weg A auf den Plan: Schritte fuer jedes ueber die Unrefined-Formel
        gebaute X (aus self._bd_unrefined, gesetzt von _unrefined_overlay)."""
        if not ro.get("unrefined"):
            return plan
        wahl = getattr(self, "_bd_unrefined", None) or {}
        try:
            neu = reprocess.unrefined_anwenden(plan, wahl, kredit_pfn)
        except Exception as _ua:
            self._log_exception("Reprocessing: Unrefined anwenden", str(_ua))
            return plan
        if isinstance(neu.get("reprocess"), dict):
            neu["reprocess"]["unrefined_abgelehnt"] = dict(
                getattr(self, "_bd_unrefined_abgelehnt", None) or {})
            neu["reprocess"]["unrefined_on"] = True
        return neu

    def _bd_plan_kette(self, type_id, qty, _pfn, recipes, opts,
                       _mh_pfn_args, names, alt=None):
        """DIE RECHENKETTE EINES BAUPLANS AN EINER STELLE (emm1370):
        production_plan -> (Kauf-Hubs: zweiter Lauf mit dem Mengen-Preis)
        -> Reprocessing. Bis emm1370 stand sie nur in `rebuild()`. "Fill up
        freighter" braucht dieselbe Rechnung fuer ANDERE Mengen - eine
        zweite Abschrift waere frueher oder spaeter auseinandergelaufen
        (Regel 9). Unveraendert uebernommen, nur die Zutaten sind jetzt
        Parameter. -> (plan, pfn, mh_mengen). `alt` ist der Plan, der bei
        einem Rechenfehler stehen bleibt (rebuild: der bisherige)."""
        _mh_mengen = None
        _plan_ok1217 = True
        try:
            plan = industry.production_plan(type_id, qty, _pfn,
                                            recipes, opts)
        except Exception:
            plan = alt
            _plan_ok1217 = False
        # MULTI-HUB: ZWEITER LAUF MIT DEM PREIS FUER DIE GANZE MENGE
        # (emm1217). Der erste Lauf kennt je Material nur den
        # guenstigsten Einstieg der Leiter - eine Order ueber 82
        # Stueck bestimmte den Preis fuer 31'800. Aus seinen Mengen
        # (vor und nach dem Reprocessing) entsteht der
        # Durchschnittspreis je Material; damit wird neu geplant.
        # Scheitert der zweite Lauf, bleibt der erste stehen.
        if _plan_ok1217 and _mh_pfn_args is not None:
            try:
                _vor1217 = dict((plan or {}).get("buy") or {})
                _nach1217 = {}
                if opts.get("reprocess"):
                    _nach1217 = dict((self._reprocess_anwenden(
                        plan, _pfn, names, opts["reprocess"],
                        kredit_pfn=self._bd_kauf_pfn(),
                        buecher=getattr(self, "_bd_erz_buecher", None),
                        # ohne `bezahlt` (emm1603): hier zaehlen nur Mengen
                        bestand=opts.get("stock"))
                        or {}).get("buy") or {})
                _mh_mengen = industry.multihub_mengen(_vor1217,
                                                      _nach1217)
                _pfn_m1217 = industry.multihub_pfn(
                    *_mh_pfn_args, mengen=_mh_mengen)
                plan = industry.production_plan(
                    type_id, qty, _pfn_m1217, recipes, opts)
                _pfn = _pfn_m1217
            except Exception as _e1217:
                self._log_exception("Multi-Hub: Mengen-Preis",
                                    str(_e1217))
                _mh_mengen = None
        # REPROCESSING (Weg B) mit DERSELBEN Preisfunktion wie der
        # Plan - mit Frachtaufschlag, wenn er mitentscheidet: genau
        # dort zahlt sich das kleine Volumen des Erzes aus.
        if opts.get("reprocess"):
            plan = self._reprocess_anwenden(plan, _pfn, names,
                                            opts["reprocess"],
                                            kredit_pfn=self._bd_kauf_pfn(),
                                            buecher=getattr(
                                                self, "_bd_erz_buecher", None),
                                            bestand=opts.get("stock"),
                                            bezahlt=not opts.get(
                                                "stock_at_market", True))
        return plan, _pfn, _mh_mengen

    def _jobfrage_knopf_auffrischen(self):
        """Die Zeile im Runplaner: "n Jobs nicht zugeordnet - zuordnen".

        Gibt es nichts zu fragen, ist der Knopf WEG - nicht ausgegraut. Ein
        grauer Knopf sagt "hier koennte etwas sein"; hier ist aber wirklich
        nichts, und das ist der Normalfall.
        """
        from ..sprache import t as _txt   # `t` kann hier lokal belegt sein
        _jz = getattr(self, "_bd_jobzuord_btn", None)
        if _jz is not None:
            _jz.setVisible(getattr(self, "_bd_open_plan_id", None) is not None)
        _btn = getattr(self, "_bd_jobfrage_btn", None)
        if _btn is None:
            return
        _offen = getattr(self, "_bd_job_offen", None) or []
        _prio = getattr(self, "_bd_job_prio", None) or []
        if not _offen and not _prio:
            _btn.hide()
            return
        if not _offen:
            # NUR PRIORITAETS-JOBS (28.09.2026): sie zaehlen schon fuer einen
            # Plan - der Knopf bietet nur an, das zu bestaetigen/aendern.
            _btn.setText(_txt("{n} job(s) assigned by build priority – check").format(
                n=len(_prio)))
            _btn.setToolTip(_txt(
                "These jobs were built for an item that more than one plan "
                "needs. The card order (#1, #2 ...) gave them to a plan. If you "
                "built them for another plan, change it here – saving "
                "confirms them and the button goes away."))
            _btn.show()
            return
        _btn.setText(_txt("{n} job(s) not assigned – assign").format(
            n=len(_offen)))
        _btn.setToolTip(_txt(
            "ESI does not say which build plan a job belongs to. For these "
            "jobs more than one saved plan builds the same item, so the tool "
            "does not guess: they currently count for no plan at all, which "
            "makes your shopping list too big. Answer once – the answer "
            "is stored with the job and you will not be asked again."))
        _btn.show()

    def _job_frage_dialog(self, fragen=None):
        """Einmal fragen, wem diese Jobs gehoeren - und die Antwort merken.
        `fragen` (emm1861): die der Shopping list, ohne offenen Bauplan."""
        from ..sprache import t as _txt   # `t` ist hier lokal belegt
        from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout,
                                       QLabel, QPushButton, QComboBox,
                                       QTableWidget, QTableWidgetItem,
                                       QHeaderView, QAbstractItemView)
        import time as _t_jf
        from .mw_helpers import (job_fragen_gruppieren, ist_platzhalter_name,
                                 plan_offene_runs, job_vorschlag,
                                 MainWindowHelpers as _MWH_jf)
        _plaene_jf = {str(p.get("id")): p for p in
                      ((self.settings or {}).get("bau_saved_plans") or [])}
        try:
            _rang_jf = _MWH_jf.plan_rang(self.settings) or {}
        except Exception:
            _rang_jf = {}
        _vorschlaege_jf = {}       # erste job_id der Zeile -> Plan (b-Suite)
        # EINE Zeile je Item+Plan fuer Prioritaets-Jobs (emm312), s. dort.
        _offen = (job_fragen_gruppieren(fragen, None) if fragen is not None
                  else job_fragen_gruppieren(
                      getattr(self, "_bd_job_offen", None),
                      getattr(self, "_bd_job_prio", None)))
        if not _offen:
            return 0
        # NAMEN STATT NUMMERN (Nutzer 01.10.2026: "nur Zahlen, keine Item-
        # Namen"): die Fragen tragen nur type_id. Namen aus dem Plan, sonst
        # aus dem Namens-Cache - kein Netzabruf, der Dialog soll sofort da sein.
        _nm_jf = dict(getattr(self, "_bd_names_ref", None) or {})
        _fehlt_jf = sorted({_z["type_id"] for _z in _offen
                            if ist_platzhalter_name(_nm_jf.get(_z["type_id"]))})
        if _fehlt_jf:
            try:
                _nm_jf.update(store.cached_names(_fehlt_jf) or {})
            except Exception as _ne_jf:
                self._log_exception("Job-Frage: Namen", str(_ne_jf))
        d = QDialog(self._tool_parent())   # emm353: ueber dem Bauplan
        d.setWindowTitle(_txt("Which build plan do these jobs belong to?"))
        d.setMinimumWidth(720)
        v = QVBoxLayout(d)
        _erkl = QLabel(_txt(
            "More than one of your saved build plans builds these items, so "
            "the tool cannot tell whose job it was. Until you answer, they "
            "count for no plan – your shopping list stays bigger than "
            "it needs to be."))
        _erkl.setWordWrap(True)
        _erkl.setObjectName("Muted")
        v.addWidget(_erkl)
        if fragen is None and getattr(self, "_bd_job_prio", None):
            _erkl_p = QLabel(_txt(
                "Jobs with a plan already chosen were given out by the card "
                "order (build priority). Change the plan if you built them for "
                "another one – saving confirms them."))
            _erkl_p.setWordWrap(True)
            _erkl_p.setObjectName("Muted")
            v.addWidget(_erkl_p)
        tbl = QTableWidget(len(_offen), 4)
        tbl.setHorizontalHeaderLabels([_txt("Item"), _txt("Runs"),
                                       _txt("Delivered"),
                                       _txt("Belongs to")])
        tbl.verticalHeader().setVisible(False)
        tbl.setEditTriggers(QAbstractItemView.NoEditTriggers)
        tbl.setSelectionMode(QAbstractItemView.NoSelection)
        _boxen = {}
        def _zeit_jf(_ts):
            try:
                return _t_jf.strftime("%Y-%m-%d %H:%M", _t_jf.localtime(float(_ts)))
            except (TypeError, ValueError, OSError):
                return "?"
        for _r, _f in enumerate(_offen):
            _name_jf = _f.get("name")
            if ist_platzhalter_name(_name_jf):
                _name_jf = _nm_jf.get(_f["type_id"])
            if ist_platzhalter_name(_name_jf):
                _name_jf = f"#{_f['type_id']}"
            if len(_f["job_ids"]) > 1:
                _name_jf = _txt("{name}  ({n} jobs)").format(
                    name=_name_jf, n=len(_f["job_ids"]))
            tbl.setItem(_r, 0, QTableWidgetItem(str(_name_jf)))
            tbl.setItem(_r, 1, QTableWidgetItem(
                f"{int(_f['runs']):,}".replace(",", "'")))
            _wann = _zeit_jf(_f.get("ts_von"))
            if (_f.get("ts_bis") is not None
                    and _zeit_jf(_f.get("ts_bis")) != _wann):
                _wann = f"{_wann} \u2013 {_zeit_jf(_f.get('ts_bis'))}"
            if _f.get("laeuft"):
                # LAUFENDER Job (28.09.2026): noch nicht geliefert - die
                # Spalte nennt dann den Start.
                _wann = _txt("running since {t}").format(t=_wann)
            tbl.setItem(_r, 2, QTableWidgetItem(_wann))
            _cb = QComboBox()
            # VORSCHLAG NACH RUN-ZAHL (emm429): je Plan steht dabei, wie viele
            # Runs dort fuer das Item noch offen sind; hat ein Plan GENAU so
            # viele offen wie der Job, ist er vorausgewaehlt (vor der
            # Prioritaets-Vorbelegung - die Run-Zahl ist der staerkere Hinweis).
            _rest_jf = {}
            for _pid, _nm in (_f.get("kandidaten") or []):
                _pl_jf = _plaene_jf.get(str(_pid))
                _r_jf = None
                if _pl_jf is not None:
                    try:
                        _r_jf = plan_offene_runs(
                            _pl_jf, _f["type_id"],
                            store.job_zuordnung_fuer_plan(str(_pid)),
                            ausser=_f.get("job_ids") or ())
                    except Exception as _re_jf:
                        self._log_exception("Job-Frage: offene Runs", str(_re_jf))
                _rest_jf[str(_pid)] = _r_jf
                _lbl_jf = str(_nm)
                if _r_jf is not None:
                    _lbl_jf += "  \u00b7  " + _txt("{n} runs open").format(
                        n=f"{int(_r_jf):,}".replace(",", "'"))
                _cb.addItem(_lbl_jf, _pid)
            # "Keiner" ist eine vollwertige Antwort und wird genauso
            # gemerkt - sonst kaeme dieselbe Frage bei jedem Aufbau wieder.
            _cb.addItem(_txt("None of these"), None)
            _folge_jf = sorted(_rest_jf, key=lambda p: _rang_jf.get(p, 10 ** 6))
            _vors_jf = job_vorschlag(_f.get("runs"),
                                     [(p, _rest_jf[p]) for p in _folge_jf])
            _vorwahl_jf = _vors_jf if _vors_jf is not None else _f.get("prio_plan")
            if _vorwahl_jf is not None:
                for _k_c in range(_cb.count()):
                    if str(_cb.itemData(_k_c)) == str(_vorwahl_jf):
                        _cb.setCurrentIndex(_k_c)
                        break
            if _vors_jf is not None:
                _cb.setToolTip(_txt(
                    "Suggested: this plan has exactly as many runs of the item "
                    "open as the job has."))
                _vorschlaege_jf[int(_f["job_ids"][0])] = str(_vors_jf)
            tbl.setCellWidget(_r, 3, _cb)
            for _jid_g in _f["job_ids"]:
                _boxen[int(_jid_g)] = _cb     # eine Antwort fuer die Gruppe
        tbl.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        for _c in (1, 2, 3):
            tbl.resizeColumnToContents(_c)
        tbl.setColumnWidth(3, max(tbl.columnWidth(3), 220))
        v.addWidget(tbl, 1)
        _zeile = QHBoxLayout()
        _zeile.addStretch()
        _ab = QPushButton(_txt("Cancel"))
        _ab.clicked.connect(lambda: d.reject())
        _zeile.addWidget(_ab)
        _ok = QPushButton(_txt("Save assignment"))
        _ok.setDefault(True)
        _ok.clicked.connect(lambda: d.accept())
        _zeile.addWidget(_ok)
        v.addLayout(_zeile)
        self._bd_jobfrage_dialog = d       # fuer die Pruefung greifbar
        self._bd_jobfrage_vorschlag = _vorschlaege_jf
        if d.exec() != QDialog.Accepted:
            return 0
        _n = self._job_frage_antworten(
            {_jid: _cb.currentData() for _jid, _cb in _boxen.items()},
            fragen=fragen)
        self._flash_tip(_txt("{n} job(s) assigned.").format(n=_n))
        if fragen is not None and self._offener_bauplan() is None:
            return _n
        # Der Runplaner rechnet mit der neuen Zuordnung - also neu aufbauen.
        try:
            self._bd_full_rebuild()
        except Exception as _re_jf:
            self._log_exception("Job-Frage: Neuaufbau", str(_re_jf))
        return _n

    def _job_zuordnungen_dialog(self):
        """Alle Job-Zuordnungen dieses Plans ansehen und UMHAENGEN (emm427).

        Nutzer 05.10.2026: einmal bestaetigt, liess sich eine Zuordnung nie
        mehr aendern (Particle Accelerator Unit 600 Runs bei Modules 1,
        gebaut fuer Caldari - Caldari verlangte das Material ein zweites
        Mal). Gezeigt: Jobs dieses Plans + Jobs fuer Items, die er baut, bei
        anderen offenen Plaenen oder "keinem" (`zuordnung_uebersicht`).
        Gespeichert wird nur, was geaendert wurde - als Nutzer-Antwort.
        """
        from ..sprache import t as _txt   # `t` ist hier lokal belegt
        from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout,
                                       QLabel, QPushButton, QComboBox,
                                       QTableWidget, QTableWidgetItem,
                                       QHeaderView, QAbstractItemView)
        from .mw_helpers import (zuordnung_uebersicht, ist_platzhalter_name,
                                 MainWindowHelpers as _MWH)
        _pid = getattr(self, "_bd_open_plan_id", None)
        if _pid is None:
            return 0
        _plaene = list((self.settings or {}).get("bau_saved_plans") or [])
        _nach_id = {str(p.get("id")): p for p in _plaene}
        _ich = _nach_id.get(str(_pid)) or {}
        _items = set(_MWH.plan_baut_items(_ich))
        _items |= {int(t) for t in (((getattr(self, "_bd_plan_ref", None) or {})
                                     .get("plan") or {}).get("build_runs") or {})}
        _offen = [p.get("id") for p in _plaene if not p.get("done_manual")]
        _zeilen = zuordnung_uebersicht(store.job_zuordnung_details(), _pid,
                                       _items, _offen, store.PLAN_KEINER)
        _nm = dict(getattr(self, "_bd_names_ref", None) or {})
        _fehlt = sorted({int(z["type_id"]) for z in _zeilen
                         if ist_platzhalter_name(_nm.get(int(z["type_id"])))})
        if _fehlt:
            try:
                _nm.update(store.cached_names(_fehlt) or {})
            except Exception as _ne:
                self._log_exception("Job-Zuordnungen: Namen", str(_ne))
        # de_scan4: aus - interne Quellen-Schluessel aus store.JOB_QUELLEN
        _quelle_txt = {"klick": _txt("copy button"), "eindeutig": _txt("only plan"),
                       "prioritaet": _txt("build priority"), "nutzer": _txt("you"),
                       "reservierung": _txt("reservation"),
                       "signatur": _txt("run count")}
        # de_scan4: an
        d = QDialog(self._tool_parent())
        # MAUSRAD NICHT AM DROPDOWN (emm520, Nutzer 11.10.2026: "Job
        # assignments Fenster wenn ich mit der maus scrolle kann es
        # passieren, dass ich in der Belongs To -Liste auf einen Bauplan
        # komme und dann scrollt dieser durchs Dropdown! das darf nicht
        # passieren bei einem Mouseover"). Dasselbe wie im Bauplan-Fenster
        # (emm247): das Rad geht an die naechste Bildlauflaeche (hier die
        # Tabelle), die Zuordnung bleibt stehen. Eine beim Scrollen still
        # umgestellte Zuordnung waere besonders teuer - sie kostet Material.
        combos_ohne_mausrad(d)
        d.setWindowTitle(_txt("Job assignments"))
        d.setMinimumWidth(820)
        d.setMinimumHeight(420)
        v = QVBoxLayout(d)
        _erkl = QLabel(_txt(
            "Industry jobs of this plan, and jobs of its items that belong to "
            "another open plan. Pick another plan if a job was built for it – "
            "the plan that gets it counts the runs as built."))
        _erkl.setWordWrap(True)
        _erkl.setObjectName("Muted")
        v.addWidget(_erkl)
        tbl = QTableWidget(len(_zeilen), 5)
        tbl.setHorizontalHeaderLabels([_txt("Item"), _txt("Runs"), _txt("Job"),
                                       _txt("Assigned by"), _txt("Belongs to")])
        tbl.verticalHeader().setVisible(False)
        tbl.setEditTriggers(QAbstractItemView.NoEditTriggers)
        tbl.setSelectionMode(QAbstractItemView.NoSelection)
        _boxen = {}
        for _r, _z in enumerate(_zeilen):
            _t = int(_z["type_id"])
            _n = _nm.get(_t)
            if ist_platzhalter_name(_n):
                _n = f"#{_t}"
            tbl.setItem(_r, 0, QTableWidgetItem(str(_n)))
            tbl.setItem(_r, 1, QTableWidgetItem(
                f"{int(_z.get('runs') or 0):,}".replace(",", "'")))
            tbl.setItem(_r, 2, QTableWidgetItem(str(_z["job_id"])))
            tbl.setItem(_r, 3, QTableWidgetItem(
                _quelle_txt.get(str(_z.get("quelle")), str(_z.get("quelle") or "?"))))
            _cb = QComboBox()
            _kand = list(self._job_plan_kandidaten(_t))
            _jetzt = str(_z.get("plan_id"))
            if _jetzt != str(store.PLAN_KEINER) and \
                    _jetzt not in {str(k[0]) for k in _kand}:
                _pj = _nach_id.get(_jetzt) or {}
                _kand.append((_pj.get("id", _jetzt),
                              str(_pj.get("label") or _pj.get("item_name") or "?")))
            for _kid, _kn in _kand:
                _cb.addItem(str(_kn), _kid)
            _cb.addItem(_txt("None of these"), None)
            _soll = None if _jetzt == str(store.PLAN_KEINER) else _jetzt
            for _k in range(_cb.count()):
                _dat = _cb.itemData(_k)
                if (_dat is None and _soll is None) or \
                        (_dat is not None and str(_dat) == _soll):
                    _cb.setCurrentIndex(_k)
                    break
            tbl.setCellWidget(_r, 4, _cb)
            _boxen[int(_z["job_id"])] = (_cb, _soll)
        tbl.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        for _c in (1, 2, 3, 4):
            tbl.resizeColumnToContents(_c)
        tbl.setColumnWidth(4, max(tbl.columnWidth(4), 220))
        v.addWidget(tbl, 1)
        if not _zeilen:
            _leer = QLabel(_txt("No industry job is assigned to this plan yet."))
            _leer.setObjectName("Muted")
            v.addWidget(_leer)
        _zeile = QHBoxLayout()
        _zeile.addStretch()
        _ab = QPushButton(_txt("Cancel"))
        _ab.clicked.connect(lambda: d.reject())
        _zeile.addWidget(_ab)
        _ok = QPushButton(_txt("Save assignment"))
        _ok.setDefault(True)
        _ok.clicked.connect(lambda: d.accept())
        _zeile.addWidget(_ok)
        v.addLayout(_zeile)
        self._bd_jobzuord_dialog = d       # fuer die Pruefung greifbar
        if d.exec() != QDialog.Accepted:
            return 0
        _n_um = 0
        for _jid, (_cb, _soll) in _boxen.items():
            _neu = _cb.currentData()
            _neu_s = None if _neu is None else str(_neu)
            if _neu_s == _soll:
                continue
            if store.job_zuordnung_umhaengen(
                    int(_jid), store.PLAN_KEINER if _neu is None else _neu,
                    ts=self._zuordnung_ts_nutzer(_jid, _neu)):      # emm1855
                _n_um += 1
        if not _n_um:
            return 0
        self._flash_tip(_txt("{n} job(s) assigned.").format(n=_n_um))
        try:
            self._bd_full_rebuild()
        except Exception as _re:
            self._log_exception("Job-Zuordnungen: Neuaufbau", str(_re))
        return _n_um

    def _bd_frmin_felder_bauen(self, dlg, neu_rechnen):
        """Zwei Eingabefelder fuer die Mindestvolumen-Pauschale des
        Frachtdienstes (emm961): (Mindestvolumen m3, Pauschale in Mio ISK).

        Es gibt sie ZWEIMAL im Bauplan (Details-Reiter und Multi-Hub-Karte
        im Materials-Reiter) - beide Paare schreiben dieselben zwei Werte
        (`bau_transport_min_vol` / `bau_transport_min_flat`, im Plan
        `transport_min_vol` / `transport_min_flat`) und zeigen immer
        dasselbe. `neu_rechnen()` laesst den Plan nach einer Aenderung
        rechnen. -> (vol_spin, flat_spin)."""
        from ..sprache import t as _txt
        from .mw_basis import IskGroupedSpin, IskMillionSpin, ohne_mausrad
        if getattr(self, "_bd_frmin_dlg", None) is not dlg:
            self._bd_frmin_dlg = dlg
            self._bd_frmin_felder = []
        vol = IskGroupedSpin()
        vol.setRange(0, 2_000_000_000)
        vol.setSingleStep(1000)
        vol.setSuffix(" m\u00b3")
        vol.setMaximumWidth(130)
        vol.setValue(int(float(self.settings.get("bau_transport_min_vol", 0) or 0)))
        vol.setToolTip(_txt(
            "Minimum volume of your freight service. A route that carries "
            "less than this costs the flat fee next to it instead of "
            "ISK/m\u00b3. 0 = no minimum.\nWith Multi-Hub the plan checks "
            "every hub on its own and leaves out a hub whose small share "
            "would cost more in flat fee than buying there saves."))
        flat = IskMillionSpin()
        flat.setRange(0, 100_000)
        flat.setSingleStep(1)
        flat.setMaximumWidth(130)
        flat.setValue(float(self.settings.get("bau_transport_min_flat", 0) or 0)
                      / 1_000_000.0)
        flat.setToolTip(_txt(
            "Flat fee of your freight service for a route under the "
            "minimum volume, e.g. 20M. 0 = no minimum.\nOnly routes with a "
            "freight rate (ISK/m\u00b3) are charged \u2013 a hub at the build "
            "site has no freight and no flat fee."))
        for _w in (vol, flat):
            try:
                ohne_mausrad(_w)
            except Exception:
                pass

        def _geaendert():
            _v = float(vol.value())
            _f = float(flat.value()) * 1_000_000.0
            if (_v == float(self.settings.get("bau_transport_min_vol", 0) or 0)
                    and _f == float(self.settings.get("bau_transport_min_flat", 0) or 0)):
                return                     # unveraendert -> kein Rechenlauf
            self.settings["bau_transport_min_vol"] = _v
            self.settings["bau_transport_min_flat"] = _f
            self._plan_kosten_nachfuehren(transport_min_vol=_v,
                                          transport_min_flat=_f)
            config.save_settings(self.settings)
            for _vo, _fl in list(getattr(self, "_bd_frmin_felder", None) or []):
                try:
                    _vo.blockSignals(True); _fl.blockSignals(True)
                    _vo.setValue(int(_v)); _fl.setValue(_f / 1_000_000.0)
                    _vo.blockSignals(False); _fl.blockSignals(False)
                except RuntimeError:
                    pass                   # Feld eines geschlossenen Fensters
            self._bd_plan_cache = None
            neu_rechnen()
        vol.editingFinished.connect(_geaendert)
        flat.editingFinished.connect(_geaendert)
        self._bd_frmin_felder.append((vol, flat))
        return vol, flat

    def _plan_kosten_nachfuehren(self, **felder):
        """Kosten-Eingaben landen SOFORT im gespeicherten Plan (emm757).

        NUTZER 29.10.2026, woertlich: "Extrakosten oder Frachtkosten die
        ich eingebe in einem Bauplan werden nicht gespeichert wenn ic
        hden Plan schliesse, somit wird dies nicht verrechnet in My
        Blueprints profit Anzige". GEMESSEN an seiner settings.json:
        "Multibuildplan Amarr 1" stand auf rate 0 / trip 0, waehrend die
        anderen Plaene seine Werte trugen - die Eingabe schrieb nur in
        die GLOBALEN Settings (`bau_extra_cost`/`bau_transport_*`), in
        den PLAN wanderte sie erst mit "Save build plan". Schlimmer: das
        OEFFNEN eines Plans ueberschreibt die globalen Settings mit den
        Plan-Werten (main_window ~17474) - die Eingabe war damit beim
        naechsten Oeffnen auch global wieder weg, und die Karten-Anzeige
        ("My build plans") rechnete mit den alten Zahlen. Jetzt gehen
        die Felder denselben Weg wie die Runplaner-Haken: sofort in den
        gespeicherten Plan-Eintrag; gesichert wird vom Aufrufer (beide
        rufen ohnehin `config.save_settings`). Ein UNGESPEICHERTER Plan
        hat keinen Eintrag - dort bleibt alles wie bisher (die Werte
        wandern beim ersten Speichern mit, neuer Weg nicht noetig)."""
        _pid = getattr(self, "_bd_open_plan_id", None)
        # (emm1614) WAS DAS FENSTER GERECHNET HAT, AUCH OHNE EINTRAG MERKEN.
        # GEMESSEN (Sabre x20, frisch gespeichert): die Karte zeigte 119,2 Mio
        # Gewinn, das Fenster 79,0 - Rueck- und Mindestfracht fehlten im neuen
        # Eintrag, bis der Plan noch einmal geoeffnet wurde. `_save_plan`
        # nimmt sie von hier mit (auch bei "als neuen Plan speichern").
        _st1614 = self.__dict__.setdefault("_bd_kosten_stand", {})
        for _k1614 in ("own_trip_cost", "fenster_stand"):
            if _k1614 in felder:
                _st1614[_k1614] = felder[_k1614]
        if _pid is None or not felder:
            return False
        try:
            for _p in (self.settings.get("bau_saved_plans") or []):
                if _p.get("id") == _pid:
                    _p.update(felder)
                    return True
        except Exception as _pk_e:
            self._log_exception("Plan-Kosten nachfuehren", str(_pk_e))
        return False

    def _bd_fenster_stand_merken(self, prof, total, gross, fees, extra,
                                 transport, plan=None):
        """Den Stand des Fensters im gespeicherten Plan merken (emm1158/1159).
        Die Karte in "My build plans" rechnet mit AKTUELLEN Preisen selbst,
        nimmt aber den BESTAND von hier (`stock`) - nur die Items, die der
        Plan kauft, baut oder aus dem Bestand nimmt, nicht das ganze Lager.
        Gewinn/Kosten stehen zum Nachsehen dabei. Ohne Gewinn nichts."""
        if prof is None:
            return False
        from .mw_helpers import plan_sig
        import time as _t1158
        try:
            _pl = plan or {}
            # (emm1208, 03.12.2026) `stock_used` MUSS DABEI SEIN. Mit
            # "Stock counts as already paid" (emm1198) rechnet der Plan
            # keine `stock_cost_items` mehr - und alles, was GANZ aus dem
            # Hangar kommt (weder gekauft noch gebaut), fiel hier heraus.
            # GEMESSEN an "All 4 Mainfaction Ships": dem gemerkten Bestand
            # fehlten 14 Materialien, darunter 132 Mio Tritanium; die Karte
            # kaufte 109 Mio Tritanium, die das Fenster aus dem Hangar
            # nimmt (Karte 21,8 Mrd Baukosten, Fenster 19,5 Mrd).
            _noetig = (set(_pl.get("buy") or {}) | set(_pl.get("build_runs") or {})
                       | set(_pl.get("stock_cost_items") or {})
                       | set(_pl.get("stock_used") or {}))
            _st = (getattr(self, "_bd_opts", None) or {}).get("stock") or {}
            _stock = {}
            for _tid in _noetig:
                try:
                    _m = int(_st.get(_tid) or _st.get(int(_tid)) or 0)
                except (TypeError, ValueError):
                    continue
                if _m > 0:
                    _stock[str(int(_tid))] = _m
            return self._plan_kosten_nachfuehren(fenster_stand={
                "profit": float(prof), "total": float(total or 0),
                "net_sell": float(gross or 0) - float(fees or 0),
                "extra": float(extra or 0),
                "transport": float(transport or 0),
                "ts": _t1158.time(),
                "stock": _stock,
                "sig": plan_sig(getattr(self, "_bd_qty", 1),
                                getattr(self, "_bd_buendel_enden", None))})
        except Exception as _e1158:
            self._log_exception("Fenster-Stand merken", str(_e1158))
            return False

    def _haken_ohne_job_pruefen(self, result):
        """Hand-Haken, zu denen ESI 30 Minuten spaeter bei KEINEM
        verknuepften Charakter einen Job kennt, wieder entfernen (emm350).
        Nicht bei unvollstaendigem Abruf (ein Charakter scheiterte): dann
        koennte der Job genau dort liegen. -> entfernte Schluessel."""
        from .mw_helpers import haken_ohne_job
        if (result or {}).get("failed"):
            return []
        _hj = (result or {}).get("haken_jobs") or {}
        if _hj and not _hj.get("voll", True):
            return []
        cset = getattr(self, "_bd_runplan_checked", None)
        tsm = getattr(self, "_bd_runplan_ts", None) or {}
        if not cset or not tsm:
            return []
        _aktiv = set((getattr(self, "_bd_active_jobs_alle", None) or {}).keys())
        _aktiv |= set(_hj.get("aktiv") or ())
        # emm751 (Nutzer 29.10.2026, Probe/Breacher: "sie lösen sich
        # immer wieder von selbst ... ESI hat schon lange gegengechecket"):
        # die geplanten Runs je Item aus dem offenen Plan - ein Item,
        # dessen gelieferte Runs sie komplett decken, ist fertig gebaut
        # und verliert seinen Haken nicht mehr, egal wie alt die Jobs sind.
        _pr751 = {}
        try:
            for _k751, _v751 in (((getattr(self, "_bd_plan_ref", None) or {})
                                  .get("plan") or {})
                                 .get("build_runs") or {}).items():
                _pr751[int(_k751)] = int(_v751 or 0)
        except (TypeError, ValueError):
            _pr751 = {}
        # (emm1799) Einfrier-Zeit des offenen Plans - fuer Copying/Invention
        _pid1799 = getattr(self, "_bd_open_plan_id", None)
        _seit1799 = next(
            ((_p.get("frozen") or {}).get("ts")
             for _p in (self.settings.get("bau_saved_plans") or [])
             if _pid1799 is not None and str(_p.get("id")) == str(_pid1799)),
            None)
        weg = haken_ohne_job({k: v for k, v in tsm.items() if k in cset}, _aktiv,
                             list(getattr(self, "_bd_delivered_jobs", None) or [])
                             + list(_hj.get("geliefert") or []),
                             getattr(self, "_bd_jobs_ts", None),
                             plan_runs=_pr751, seit=_seit1799)
        if not weg:
            return []
        for k in weg:
            cset.discard(k)
            tsm.pop(k, None)
            # (emm1799) DER CHARAKTER DARUEBER VERLIERT SEINEN HAND-HAKEN MIT:
            # sonst stuende er abgehakt ueber einer wieder offenen Zeile.
            _tl1799 = str(k).split("|")
            _ck1799 = "|".join(["char"] + _tl1799[:2]
                               + [_x for _x in _tl1799[3:]
                                  if _x[:1] == "w" and _x[1:].isdigit()])
            cset.discard(_ck1799)
            tsm.pop(_ck1799, None)
            try:
                self._runplan_erledigt_pflegen(k, False)
            except Exception as _pe:
                self._log_exception("Haken ohne Job: erledigte Runs", str(_pe))
        _sv = getattr(self, "_bd_sched_save_now", None)
        if _sv is not None:
            _sv()
        self._bd_haken_entfernt = list(weg)          # b-Suite
        _nm = getattr(self, "_bd_names_ref", None) or {}
        _items = []
        for k in weg:
            try:
                _t = int(str(k).split("|")[2])
            except (IndexError, ValueError):
                continue
            _n = str(_nm.get(_t) or f"#{_t}")
            if _n not in _items:
                _items.append(_n)
        self._flash_tip(t("Tick removed for {items} \u2013 ESI shows no job for it on "
                          "any linked character 30 minutes after ticking.").format(
                              items=", ".join(_items)))
        return list(weg)

    def _transport_rest1651(self, vols, kapazitaet):
        """Frachtrechnung NUR fuer das, was ein EINGEFRORENER Plan jetzt noch
        kaufen muss (emm1651) - dieselben Posten wie sein Einkaufsfenster,
        ohne selbst Gebautes. None = nicht eingefroren / nicht rechenbar
        (dann gilt die Zeile des ganzen Plans wie bisher)."""
        if not getattr(self, "_bd_frozen", None):
            return None
        try:
            baut = getattr(self, "_bd_plan_builds", None) or set()
            rest = {int(t): self._buy_surplus_qty(q)
                    for t, _n, q in self._einkauf_jetzt(immer_rest=True)["posten"]
                    if q and int(t) not in baut}
            v = dict(vols or {})
            ohne = [t for t in rest if not v.get(t)]
            if ohne:
                v.update(self._item_volumes_with_esi_fix(ohne)[0])
            return industry.transport_estimate(rest, v,
                                               capacity_m3=kapazitaet)
        except Exception as e:
            self._log_exception("Transport: still to buy", str(e))
            return None

    def _einkauf_jetzt(self, immer_rest=False):
        """WAS DER KOPIER-KNOPF JETZT WIRKLICH KAUFT - EINE STELLE (Regel 9).

        Nutzer 13.10.2026: "ja aber ich brauche das Volumen des einkaufs !".
        Der Bauplan nannte in der Frachtzeile das Volumen von `plan["buy"]`,
        also den Schnappschuss des EINGEFRORENEN Plans; der Kopier-Knopf und
        der Einkaufswagen rechnen dagegen den HEUTIGEN Restbedarf. Beides ist
        richtig, aber es sind zwei Listen mit demselben Namen - bei ihm
        329'380 m3 gegen 335'499 m3 (6'119 m3 = 2'722'781 ISK bei 445/m3).

        Damit die Anzeige im Bauplan nicht wieder eine DRITTE Rechnung wird,
        liegt die Mengenfrage ab jetzt hier: `_copy_materials` (Materialien-
        Reiter) UND die Detail-Zeile "Einkauf jetzt" lesen dieselben Zahlen.

        Liefert ein Woerterbuch:
          "rest_kaufmenge"  die Funktion, die `_copy_materials` benutzt
          "kaufmenge"  die Menge je Zeile NACH Haken-Lage (Rest / Vollkauf /
                       Plan-Menge) - die eine Rechnung, die auch `_mengen`
                       und `_posten` fuellt
          "mengen"     {tid: Menge, die der Dialog als "missing" bekommt}
          "posten"     [(tid, Name, Menge)] - genau die kopierten Zeilen
                       (`mw_helpers.einkauf_posten`), Mengen OHNE Puffer
                       (den rechnet `_buy_surplus_qty`)
          "rest_modus" / "rest_da"  welcher Zweig gegolten hat
        """
        from .mw_helpers import einkauf_posten
        _rows = getattr(self, "_bd_mat_rows", None) or []
        # REST-MODUS = Haken an UND ein gerechneter Plan offen (emm457).
        # NICHT an `_rest` festmachen: ist ALLES gebaut, ist der Restbedarf
        # ein LEERES Dict - das sah aus wie "kein Plan", und der fertige
        # Plan wollte die volle Menge noch einmal kaufen.
        # Das Kaestchen ist die Vorgabe (an); gibt es keines, gilt ebenfalls
        # "an" - sonst nennte die Detail-Zeile die Vollmenge, waehrend der
        # Knopf den Rest kopiert.
        _cb = getattr(self, "_bd_rest_only_cb", None)
        _rest_modus = False
        try:
            _an = True if _cb is None else bool(_cb.isChecked())
        except Exception:
            _an = True
        if immer_rest:
            # (emm1409) die Shopping list fuehrt immer den RESTBEDARF - auch
            # wenn im Einkaufsfenster gerade der Vollkauf angehakt ist.
            _an = True
        if _an:
            try:
                _p_rm = (getattr(self, "_bd_plan_ref", None) or {}).get("plan") or {}
                _rest_modus = bool(_p_rm.get("build_runs") and _p_rm.get("build_mats"))
                self._restbedarf_jetzt()   # Probe: laeuft die Rest-Rechnung?
            except Exception:
                _rest_modus = False   # kein Plan offen -> Vollmenge
        # Dieselbe Rechnung wie "Werkzeuge -> Fehlbedarf pruefen":
        # `fehlbedarf_vorschau` rechnet gegen den ROHEN Live-Bestand und
        # zaehlt die Produktion der OFFENEN Runs mit. Wer die Liste kauft,
        # kann danach alle offenen Runs starten - das ist die Zusage, und
        # sie steht als aa275 in der Suite.
        _rest_fehlt = {}
        if _rest_modus:
            try:
                _rest_fehlt = {int(_m): int(_f)
                               for _m, _f, *_r in (self._fehlbedarf_jetzt() or [])}
            except Exception:
                _rest_fehlt = {}
            # (emm1653) ZUSATZ-RUNS: was guenstiger GEKAUFT wird, und die
            # fehlenden ZUTATEN der Runs, die guenstiger gebaut werden.
            # Nutzer 25.12.2026: "aber wenn ich etwas bauen muss brauche ich
            # auch die materialien dazu oder?" - der Run planner verlangte 8
            # Runs, die 8 Robotics dafuer standen nirgends zum Kaufen.
            if getattr(self, "_bd_frozen", None):
                _ex1653, _nk1653 = self._nachlauf_fuer_plan(_p_rm)
                _bm1653 = {int(_k): _v for _k, _v in
                           (_p_rm.get("build_mats") or {}).items()}
                _zu1653 = {int(_z[0]) for _t in _ex1653
                           for _z in (_bm1653.get(int(_t)) or ())}
                _wa1653 = getattr(self, "_bd_nachlauf_wahl", None) or {}
                for _t, _q in _nk1653.items():
                    if (_t in _zu1653
                            or (_wa1653.get(_t) or {}).get("weg") == "kauf"):
                        _rest_fehlt[_t] = max(_rest_fehlt.get(_t, 0), int(_q))
        # ERFINDUNGSMATERIAL FAELLT SONST DURCH (Sitzung 17, Nutzer:
        # "ich habe nicht genuegend Datacores in den Einkaufswagen
        # bekommen, obwohl das Materials-Tab erkennt, dass ich zu wenige
        # habe"). GEMESSEN: `_fehlbedarf_jetzt` rechnet aus
        # plan["build_runs"]/["build_mats"] - reines FERTIGUNGS-Material.
        # Datacores/Decryptoren stehen bewusst in eigenen Feldern
        # (inv_buy/inv_stock_used), damit ihre Kosten nicht doppelt
        # zaehlen. Fuer sie lieferte _rest_fehlt also 0, und alles mit 0
        # fliegt unten aus der Liste. Ergebnis: sie fehlten still.
        # Fuer diese Zeilen zaehlt ihre EIGENE Fehlmenge (r["missing"]) -
        # sie haengt nicht an den offenen Runs, denn erfunden wird vorab.
        _inv_tids = set()
        try:
            _p_inv = (getattr(self, "_bd_plan_ref", None) or {}).get("plan") or {}
            from .mw_helpers import inv_material_ids as _imi1035
            _inv_tids = _imi1035(_p_inv)
        except Exception:
            _inv_tids = set()

        def _rest_kaufmenge(r):
            """Fehlmenge dieses Materials fuer die noch OFFENEN Runs."""
            _t = int(r["tid"])
            if _t in _inv_tids:
                # Bestand zaehlt mit (27.09.2026, s. inv_kaufmenge): der
                # eingefrorene inv_buy allein kaufte vorhandene Decryptoren.
                from eve_trader.ui.mw_helpers import inv_kaufmenge
                return inv_kaufmenge(r.get("missing", 0), r.get("total", 0),
                                     r.get("owned", 0))
            return int(_rest_fehlt.get(_t, 0) or 0)

        # Nur die PROBE, ob die Rest-Rechnung laeuft - die Zahlen selbst
        # liest `_rest_kaufmenge` aus `_rest_fehlt` (EINE Wahrheit).
        try:
            for _x in (self._fehlbedarf_jetzt() or []):
                int(_x[0]), int(_x[1])
            _rest_da = True
        except Exception:
            _rest_da = False
        # HAKEN AUS HIESS BISHER NULL (emm556, Nutzer: "kriegen wir die
        # Meldung: nichts kopiert, es gibt keine missing Items"). Die Menge
        # hing an `_rest_da` - also daran, OB die Rest-Rechnung laeuft -,
        # nicht daran, ob der Haken sie ueberhaupt WILL. Ohne Haken bleibt
        # `_rest_fehlt` aber leer (es wird nur im Rest-Modus gefuellt), und
        # `_rest_kaufmenge` lieferte damit fuer JEDE Zeile 0: leere
        # Einkaufsliste, ausgeschaltete Frachtzeile, "keine missing Items".
        # Jetzt entscheidet die Haken-Lage, und zwar an EINER Stelle:
        #   Haken an + Plan + Rechnung laeuft -> Restbedarf
        #   Haken AUS                          -> Vollkauf an der
        #       Fertigungsgrenze (wie `_menge` im Kopier-Fenster): voller
        #       Bedarf, ohne die Stufen, die der Plan selbst baut, und ohne
        #       das, was Reprocessing deckt - sonst stuenden Zwischenstufe
        #       UND ihre Rohstoffe doppelt auf der Liste (aa304).
        #   Haken an, aber keine Rest-Rechnung -> Plan-Menge (Regel 3:
        #       lieber zu viel anbieten als eine Luecke verschweigen, b206).
        def _kaufmenge(r):
            if _rest_modus and _rest_da:
                return int(_rest_kaufmenge(r) or 0)
            return (max(0, int(r.get("total", 0) or 0)
                        - int(r.get("built", 0) or 0)
                        - int(r.get("reprocessed", 0) or 0)) if not _an
                    else int(r.get("missing", 0) or 0))

        _mengen, _zeilen = {}, []
        for r in _rows:
            try:
                _t = int(r["tid"])
            except (KeyError, TypeError, ValueError):
                continue
            try:
                _m = int(_kaufmenge(r) or 0)
            except Exception:
                _m = 0
            _mengen[_t] = _m
            _zeilen.append({"tid": _t, "name": r.get("name"), "missing": _m})
        _posten = einkauf_posten(
            _zeilen, "missing", getattr(self, "_bd_plan_builds", None))[0]
        return {"rest_kaufmenge": _rest_kaufmenge, "kaufmenge": _kaufmenge,
                "mengen": _mengen, "posten": _posten,
                "rest_modus": _rest_modus, "rest_da": _rest_da}

    # ------------------------------------------------------------------
    # RUECKFRACHT DER ENDPRODUKTE (emm1146) - die Zutaten fuer
    # `mw_helpers.fracht_endprodukte`. Satz 0 (Vorgabe) = keine Rueckfracht,
    # kein Plan rechnet anders, bis der Nutzer das Feld fuellt.
    # GEKAUFTE Enden ("Buy end products that are cheaper to buy") werden
    # nicht gebaut und also nicht zurueckgefahren.
    # ------------------------------------------------------------------
    def _bd_fracht_endprodukte(self, plan, type_id, qty):
        from .mw_helpers import fracht_endprodukte, frachtraum_rueck
        leer = {"volumen": 0.0, "fuhren": 0, "kosten": 0.0, "zuschlag": 0.0,
                "je_ende": {}, "vol_je_ende": {}}
        try:
            satz = float(self.settings.get("bau_transport_rate_end", 0) or 0)
        except (TypeError, ValueError):
            satz = 0.0
        if satz <= 0:
            return leer
        try:
            enden = {}
            _eb = list(getattr(self, "_bd_buendel_enden", None) or [])
            if type_id == industry.BUENDEL_ID and _eb:
                for _tid, _menge in _eb:
                    enden[int(_tid)] = (enden.get(int(_tid), 0)
                                        + int(_menge) * max(1, int(qty or 1)))
            elif type_id:
                enden[int(type_id)] = int(qty or 0)
            gebaut = {int(_tid) for _tid, _runs in
                      (((plan or {}).get("build_runs")) or {}).items() if _runs}
            if gebaut:
                enden = {_tid: _m for _tid, _m in enden.items()
                         if _tid in gebaut}
            if not enden:
                return leer
            vols, _fehlt = self._item_volumes_with_esi_fix(list(enden.keys()))
            return fracht_endprodukte(
                enden, vols, satz,
                frachtraum_rueck(self.settings),      # emm1147
                self.settings.get("bau_transport_min_vol", 0),
                self.settings.get("bau_transport_min_flat", 0))
        except Exception as _e1146:
            self._log_exception("Rueckfracht Endprodukte", str(_e1146))
            return leer

    def _bd_fracht_end_kosten(self) -> float:
        """ISK der Rueckfracht im zuletzt gerechneten Plan (0 ohne)."""
        try:
            return float((getattr(self, "_bd_fracht_end", None)
                          or {}).get("kosten") or 0.0)
        except (TypeError, ValueError):
            return 0.0

    def _bd_fracht_end_tip(self) -> str:
        _f = getattr(self, "_bd_fracht_end", None) or {}
        return t("ISK/m\u00b3 \u00d7 packaged volume of the built end products: {v} m\u00b3 in {n} trip(s). A trip below the freight minimum costs the flat fee. Bought end products do not count.").format(
            v=f"{float(_f.get('volumen') or 0):,.0f}".replace(",", "'"),
            n=int(_f.get("fuhren") or 0))
    # ------------------------------------------------------------------
    # MESSMODUS FUER DEN REZEPTBAUM (emm1145) - NUR PROTOKOLL, KEIN VERHALTEN.
    # Der Baum ist der groesste Brocken je Neurechnen (Profil 29.11.2026:
    # `add_node` 15 s ueber drei Laeufe, rund 12'000 Zeilen). Bevor er bei
    # unveraendertem Inhalt stehen bleiben darf, wird am ECHTEN Plan gemessen:
    # (a) wie lange der Baum-Aufbau je Lauf dauert ("plan rebuild #n: X s
    # (tree Y s)") und (b) ob er sich nach einem stillen Abruf ueberhaupt
    # geaendert hat ("plan tree: unchanged|CHANGED after stock|esi").
    # Nutzer 01.12.2026: "kannst du dann bitte einen vorher/nacher Test
    # machen um wirklich sicher zu gehen dass nichts kaputt gemacht wurde".
    # WARUM NUR DER BAUM und nicht das ganze Neurechnen: das Neurechnen
    # wertet Fristen gegen die Uhr aus (Haken-Frist 65 min, Verlust seit 1 h,
    # Reservierungs-Sperre am Bestands-Zeitstempel) - es bei gleichen Daten
    # zu ueberspringen liesse Einkaufsliste und Warnungen stehen. Der Baum
    # zeigt nur Plan-Entscheidungen.
    # ------------------------------------------------------------------
    def _bd_baum_bild(self):
        """(Zeilen, Pruefsumme) dessen, was der Rezeptbaum gerade ZEIGT:
        je Zeile Tiefe, alle Spaltentexte, Haken, versteckt, Farbe und
        Tooltip der ersten Spalte. Bewusst OHNE Aufklapp-Zustand (kein
        Inhalt) und ohne die eingesetzten Knoepfe. None ohne Baum."""
        tw = getattr(self, "_bd_rezept_baum", None)
        if tw is None:
            return None
        import zlib
        try:
            sp = tw.columnCount()
            n, crc = 0, 0
            stapel = [(tw.topLevelItem(i), 0)
                      for i in range(tw.topLevelItemCount() - 1, -1, -1)]
            while stapel:
                it, tiefe = stapel.pop()
                n += 1
                teil = [str(tiefe)]
                teil += [it.text(c) for c in range(sp)]
                teil += [str(it.data(0, Qt.CheckStateRole)),
                         "1" if it.isHidden() else "0",
                         it.foreground(0).color().name(), it.toolTip(0)]
                crc = zlib.crc32("\x1f".join(teil).encode("utf-8", "replace"),
                                 crc)
                for i in range(it.childCount() - 1, -1, -1):
                    stapel.append((it.child(i), tiefe + 1))
            return (n, crc)
        except RuntimeError:                 # Qt-Objekt schon geloescht
            return None

    def _bd_baum_messen(self, vor, quelle):
        """Bild VOR einem Neurechnen gegen das Bild danach halten und das
        Ergebnis ins Schrittprotokoll schreiben. -> True unveraendert,
        False geaendert, None nicht messbar."""
        nach = self._bd_baum_bild()
        if vor is None or nach is None:
            return None
        gleich = (vor == nach)
        try:
            self._log_step("plan tree: %s after %s (%d -> %d rows)"
                           % ("unchanged" if gleich else "CHANGED", quelle,
                              vor[0], nach[0]))
        except Exception:
            pass
        return gleich

    # ------------------------------------------------------------------
    # EIN NEURECHNEN STATT ZWEI (emm1143). Gemessen 30.11.2026 ("All 4
    # Mainfaction Ships"): beim Oeffnen lief rebuild() dreimal (4,7 + 5,2 +
    # 5,1 s) - einmal im Aufbau, einmal nach dem Bestands-Abruf, einmal nach
    # "Alles aus ESI". Die zwei Abrufe laufen GLEICHZEITIG, der Bestand ist
    # zuerst fertig (5 s gegen 9 s); dasselbe Paar feuert alle 5 Minuten.
    # Laeuft der ESI-Abruf noch, rechnet der Bestand deshalb NICHT selbst
    # neu, sondern merkt eine Schuld - der ESI-Abruf rechnet gleich ohnehin,
    # und zwar mit dem dann schon abgelegten Bestand. Endet der ESI-Abruf
    # OHNE Neurechnen (Fehler), wird die Schuld dort bezahlt; als Netz
    # zusaetzlich nach 30 s. An den Zahlen des Plans aendert das nichts.
    # ------------------------------------------------------------------
    # IN BEIDE RICHTUNGEN (emm1149). Gemessen 01.12.2026 am Plan "All 4
    # Mainfaction Ships": in drei von sechs 5-Minuten-Takten war der ESI-
    # Abruf VOR dem Bestands-Abruf fertig - dann rechneten doch beide (4,8 +
    # 5,2 s), weil nur der Bestand auf ESI wartete, nicht umgekehrt. Jetzt
    # wartet, wer zuerst fertig ist, auf den anderen; gerechnet wird einmal,
    # mit beiden Staenden. Der Bestands-Abruf hat keinen eigenen Fehlerweg,
    # deshalb gilt sein Laeuft-Merker hoechstens `STOCK_BUSY_MAX_S` - danach
    # (und als Netz nach 30 s) rechnet der ESI-Abruf selbst.
    STOCK_BUSY_MAX_S = 60.0

    # REZEPTBAUM ERST BEIM AUFKLAPPEN (emm1469): ab so vielen Zeilen baut ein
    # Neurechnen nur die oberste Ebene; was darunter liegt, entsteht, wenn man
    # es aufklappt. GEMESSEN ("All 4 Mainfaction Ships", 15'680 Zeilen): der
    # Baum kostete 2 bis 3 s je Neurechnen und wird zugeklappt gezeigt.
    # Kleinere Plaene bauen wie bisher alles sofort.
    BAUM_FAUL_AB = 1500

    def _bd_anderer_abruf_laeuft(self, quelle):
        """Laeuft gerade der JEWEILS ANDERE der beiden Abrufe?"""
        if quelle == "esi":
            seit = getattr(self, "_bd_stock_busy_seit", None)
            if seit is None:
                return False
            import time as _t1149
            return (_t1149.monotonic() - float(seit)) < self.STOCK_BUSY_MAX_S
        return bool(getattr(self, "_bd_esi_busy", False))

    def _bd_abruf_unterwegs(self, quelle):
        """ALLE ABRUFE DES OEFFNENS WARTEN AUFEINANDER (emm1469).

        GEMESSEN am 16.12.2026 ("All 4 Mainfaction Ships", Nutzer: "Ja,
        schneller machen"): beim Oeffnen rechnete der Plan fuenfmal komplett
        neu (7,2 + 13,4 + 7,5 + 6,7 + 8,5 s) - nach dem Aufbau, nach den
        ersten Orderbuechern, nach dem Bestand, nach zwei fehlenden
        Orderbuechern und nach dem Scan der Kauf-Hubs. Solange der
        Ladeschirm der Kauf-Hubs davor steht, sieht die Zwischenstaende
        niemand. Wer fertig ist, waehrend noch ein anderer laeuft, merkt nur
        vor; der LETZTE rechnet einmal mit allem. Die Zahlen am Ende sind
        dieselben.
        -> Name des Abrufs, der ausser `quelle` noch laeuft, sonst None."""
        import time as _t1469

        def _frisch(seit):
            return (seit is not None and _t1469.monotonic() - float(seit)
                    < self.STOCK_BUSY_MAX_S)
        if quelle != "esi" and getattr(self, "_bd_esi_busy", False):
            return "esi"
        if (quelle != "stock"
                and _frisch(getattr(self, "_bd_stock_busy_seit", None))):
            return "stock"
        if (quelle != "mh"
                and _frisch(getattr(self, "_bd_mh_scan_seit", None))):
            return "buy hubs"
        if (quelle != "buecher"
                and _frisch(getattr(self, "_bd_buecher_seit", None))):
            return "order books"
        return None

    def _bd_bestand_unterwegs(self):
        """Rechnet dieser Plan noch OHNE den frischen Bestand (emm1897)?

        NACHGESTELLT am 31.12.2026 mit seinem Plan "All 4 Mainfaction Ships":
        Plan geoeffnet und gleich zur Shopping list gewechselt - bis der Scan
        der Kauf-Hubs fertig war, stand dort die Liste ohne laufende Jobs und
        eigene Blaupausen (13 Posten, 173'988 Helium Isotopes; wirklich
        fehlte nichts). Solange der Abruf laeuft oder das Neurechnen nur
        vorgemerkt ist, sind die Zahlen des Fensters Zwischenstaende."""
        if getattr(self, "_bd_rebuild_schuld", False):
            return True
        return self._bd_abruf_unterwegs("mh") in ("esi", "stock")

    def _bd_rebuild_netz(self):
        """Sicherheitsnetz: eine vorgemerkte Rechnung, die keiner bezahlt hat."""
        if not getattr(self, "_bd_rebuild_schuld", False):
            return False
        _wer = self._bd_abruf_unterwegs("esi")    # (alle mit Hoechstdauer)
        if _wer is not None:
            QTimer.singleShot(10000, lambda: self._bd_rebuild_netz())
            return False
        return self._bd_rebuild_schuld_zahlen()

    @_mwh_bestand_einmal                     # emm1842: Plan UND Einkaufsliste
    def _bd_rebuild_oder_sammeln(self, quelle="bestand"):
        """Nach einem Hintergrund-Abruf neu rechnen - oder, wenn ein anderer
        Abruf noch laeuft, nur vormerken. -> True, wenn gerechnet wurde."""
        fn = getattr(self, "_bd_full_rebuild", None)
        if fn is None:
            return False
        _wer1469 = self._bd_abruf_unterwegs(quelle)
        if _wer1469 is not None:
            self._bd_rebuild_schuld = True
            try:
                self._log_step("plan rebuild: held after %s (%s load running)"
                               % (quelle, _wer1469))
            except Exception:
                pass
            QTimer.singleShot(30000, lambda: self._bd_rebuild_netz())
            return False
        # Die Einkaufsliste legt nur ab, wer frischen Bestand oder frische
        # Jobs mitbringt (emm1406) - selbst oder als vorgemerkte Schuld.
        _merken = (quelle not in ("mh", "buecher")
                   or bool(getattr(self, "_bd_rebuild_schuld", False)))
        self._bd_rebuild_schuld = False
        _vor1145 = self._bd_baum_bild()        # emm1145: nur Messung
        fn()
        self._bd_baum_messen(_vor1145, quelle)
        if _merken:
            self._bd_einkauf_merken()            # emm1406
        return True

    @_mwh_bestand_einmal                                            # emm1842
    def _bd_rebuild_schuld_zahlen(self):
        """Ein vorgemerktes Neurechnen nachholen. -> True, wenn gerechnet."""
        if not getattr(self, "_bd_rebuild_schuld", False):
            return False
        self._bd_rebuild_schuld = False
        fn = getattr(self, "_bd_full_rebuild", None)
        try:
            if fn is None or self._offener_bauplan() is None:
                return False
        except Exception:
            return False
        fn()
        self._bd_einkauf_merken()                # emm1406
        return True

    def _bd_bestand_orte(self):
        """WO dieser Plan Bestand zaehlt (emm1409): "all" oder die Liste
        der Stations-/Struktur-ids - derselbe Bestandsbereich
        (`bau_stock_scope`), nach dem der Bestands-Abruf des Bauplans
        fragt. Die Shopping list weiss damit, ob ein Kauf sofort zaehlt
        (dort gekauft) oder erst nach dem Transport."""
        from .mw_helpers import verlinkte_struktur_ids
        scope = self.settings.get("bau_stock_scope") or "structures"
        if scope == "all":
            return "all"
        if scope == "plan":
            aus = []
            for bs in (self._bau_plan_structs() or []):
                sid = (bs or {}).get("link_structure_id")
                if sid and int(sid) not in aus:
                    aus.append(int(sid))
            return aus
        return list(verlinkte_struktur_ids(self.settings))

    def _bd_einkauf_merken(self, frisch=True, geaendert=False):
        """DER PLAN LEGT SEINE EINKAUFSLISTE AB (emm1406/emm1409) - die
        Quelle der Plan-Zeilen in der Shopping list. Nur fuer einen
        GESPEICHERTEN, EINGEFRORENEN Plan. Zwei Wege:
          * `frisch` (Vorgabe): nach einem Neurechnen, das auf einen
            fertigen Hintergrund-Abruf folgt (Bestand UND Jobs sind dann
            frisch - beim Oeffnen und danach alle 10 Minuten);
          * `frisch=False` (emm1413): die Shopping list HOLT die Liste vom
            offenen Plan, wenn sie gebraucht wird (`_sh_plan_neu_rechnen`).
            NUTZER-BILD 13.12.2026: "die Liste bleibt leer in shopping
            list" - er hatte den offenen Plan gerade erst eingefroren; bis
            zum naechsten Abruf (bis zu 10 Minuten) gab es keine Liste, und
            die Seite sagte "Open XL Torpedos once", obwohl er offen war.
            Dabei bleibt der ZEITPUNKT eines schon abgelegten Standes
            stehen: es sind dieselben ESI-Daten wie vorher, kein neuer Abruf.
        Abgelegt wird, was das EINKAUFSFENSTER kopiert: `_einkauf_jetzt`
        (Restbedarf der offenen Runs) ohne das, was `_cart_conflict_filter`
        dort herausnimmt (`_einkauf_inv_aus`). GEMESSEN (emm1409): die
        erste Fassung nahm `missing` der Materialzeilen - beim
        eingefrorenen Plan die Kaufmenge vom Einfriertag.
        -> True, wenn abgelegt."""
        import time as _t1406
        from .mw_helpers import sh_plan_stand_bauen, sh_stand_uebernehmen
        pid = getattr(self, "_bd_open_plan_id", None)
        if pid is None or not getattr(self, "_bd_frozen", None):
            return False
        try:
            if self._offener_bauplan() is None:
                return False
        except Exception:
            return False
        p = next((_p for _p in (self.settings.get("bau_saved_plans") or [])
                  if isinstance(_p, dict) and str(_p.get("id")) == str(pid)), None)
        if p is None:
            return False
        # (emm1897) kein Zwischenstand in die Shopping list: der Abruf legt
        # gleich selbst ab, bis dahin gilt die letzte fertige Liste.
        if not frisch and not geaendert and self._bd_bestand_unterwegs():
            return False
        # (emm1864) FEHLT DER BESTAND EINES CHARAKTERS (EVE antwortete nicht),
        # waere die Liste zu lang: dann bleibt die letzte vollstaendige - siehe
        # `sh_stand_behalten`. Nicht, wenn der Nutzer gerade am Plan
        # geaendert hat (`geaendert`: speichern, einfrieren, Puffer).
        from .mw_helpers import sh_stand_behalten
        _luecke1864 = list(getattr(self, "_bd_stock_luecke", None) or [])
        if not geaendert and sh_stand_behalten(
                p.get("einkauf_stand"), _luecke1864, _t1406.time()):
            self._log_step("shopping list kept: stock of %s character(s) not "
                           "loaded" % len(_luecke1864))
            return False
        try:
            _ej1409 = self._einkauf_jetzt(immer_rest=True)
            _pl1409 = (getattr(self, "_bd_plan_ref", None) or {}).get("plan") or {}
            _baut1409 = bool(_pl1409.get("build_runs") and _pl1409.get("build_mats"))
            if _baut1409 and not (_ej1409.get("rest_modus")
                                  and _ej1409.get("rest_da")):
                # Der Plan baut, aber die Rest-Rechnung ist GESCHEITERT: die
                # alte Liste bleibt stehen (eine Liste aus einem halben
                # Stand gehoert nicht in die Shopping list).
                return False
            # Baut der Plan selbst NICHTS (er kauft alles, auch das
            # Endprodukt), gibt es keine offenen Runs und keine
            # Rest-Rechnung - dann gilt die Fehlmenge seiner Zeilen
            # (gefunden von der Pruefung ueber den echten Weg, b1409: die
            # Liste blieb sonst leer, waehrend das Einkaufsfenster kopierte).

            def _zeilen1861(ej):
                return sh_plan_stand_bauen(
                    ej["posten"], getattr(self, "_bd_mat_rows", None) or [],
                    getattr(self, "_bd_plan_builds", None),
                    self._buy_surplus_qty, ohne=self._einkauf_inv_aus(),
                    gezaehlt=self._bd_echter_bestand(),
                    bedarf=self._restbedarf_mit_nachlauf() or None)
            zeilen = _zeilen1861(_ej1409)
            # (emm1869) stammt die abgelegte Liste aus der stillen Rechnung
            # und aus denselben EVE-Antworten, muss sie gleich sein
            from .stiller_plan import stempel
            _vor1869 = p.get("einkauf_stand") or {}
            _st1869 = stempel(getattr(self, "_bd_esi_zeiten", None))
            _gleich1869 = _vor1869.get("stempel") == _st1869
            orte = self._bd_bestand_orte()
        except Exception as _e1406:
            self._log_exception("Build plan: shopping list for the sidebar",
                                str(_e1406))
            return False
        # (emm1407) mit dem Konto "gekauft, vom Plan noch nicht gezaehlt".
        # `_bd_esi_stock_ts` = von wann die Hangar-Daten sind (ESI
        # Last-Modified): damit weiss die Shopping list genau, welche Kaeufe
        # und Verkaeufe dieser Stand schon enthaelt.
        _alt1413 = p.get("einkauf_stand")
        _jetzt1413 = _t1406.time()
        if not frisch and isinstance(_alt1413, dict) and _alt1413.get("ts"):
            try:
                _jetzt1413 = float(_alt1413["ts"])
            except (TypeError, ValueError):
                pass
            # (emm1450) ... ABER NICHT AELTER ALS DIE HANGAR-DATEN, mit denen
            # der Plan JETZT rechnet. Nutzer 15.12.2026: Plan aufgetaut,
            # wieder eingefroren, zur Shopping list - dort stand "Build plan
            # list from 1366 min ago", obwohl die Liste eben neu abgelegt
            # war (GEMESSEN an seinem Stand: `ts` 1378 min, `bts` 47 min).
            # Der alte Zeitpunkt gehoerte zu einem Stand vom Vortag.
            try:
                _bts1450 = float(getattr(self, "_bd_esi_stock_ts", None) or 0)
            except (TypeError, ValueError):
                _bts1450 = 0.0
            if _bts1450 > _jetzt1413:
                _jetzt1413 = min(_t1406.time(), _bts1450)
        p["einkauf_stand"] = sh_stand_uebernehmen(
            _alt1413, zeilen, _jetzt1413, orte=orte,
            bestand_ts=getattr(self, "_bd_esi_stock_ts", None))
        p["einkauf_stand"]["absent"] = _luecke1864                  # emm1864
        p["einkauf_stand"]["stempel"] = _st1869
        if _gleich1869 and _vor1869.get("still"):
            self._listen_pruefen(
                p, _vor1869.get("zeilen"), zeilen,
                inv=self._inv_vergleichbar(True, _vor1869.get("inv_stempel")))
        elif _gleich1869:
            p["einkauf_stand"]["unterschied"] = _vor1869.get("unterschied")
        # (emm1859) JOBS OHNE PLAN MACHEN DIE LISTE ZU LANG - die Shopping
        # list sagt es (bisher nur der Run planner).
        p["einkauf_stand"]["jobs_offen"] = len(
            getattr(self, "_bd_job_offen", None) or [])
        p["einkauf_stand"]["jobs_frei"] = self._bd_jobs_frei(
            zeilen, lambda: _zeilen1861(self._einkauf_jetzt(immer_rest=True)))
        try:
            config.save_settings_async(self.settings)
        except Exception as _e1406:
            self._log_exception("Build plan: shopping list for the sidebar",
                                str(_e1406))
        if frisch and hasattr(self, "_sh_plan_daten_neu"):
            self._sh_plan_daten_neu()
        return True

    @_mwh_bestand_einmal
    def _bd_jobs_frei(self, zeilen, neu):
        """Fuer `sh_jobs_abzug`: je Teil die Jobs, die keinem Plan gehoeren,
        und um wie viel DIESE Einkaufsliste kuerzer waere, gehoerten sie
        diesem Plan - oder einem der anderen, die sie auch bauen (emm1861).

        Gefragt wird dieselbe Rechnung wie immer (`neu`), nur dass die Jobs
        solange als zugeordnet gelten (`store.zuordnung_als_ob`) - nichts
        wird gespeichert, alle Zwischenstaende des Fensters stehen danach
        wieder wie vorher. Teil fuer Teil dazu: verbraucht ein Teil ein
        anderes, wird nichts zweimal gespart. [] ohne solche Jobs oder wenn
        die Rechnung scheitert - dann bleibt die Liste wie bisher zu lang."""
        offen = list(getattr(self, "_bd_job_offen", None) or [])
        pid = getattr(self, "_bd_open_plan_id", None)
        if not offen or pid is None:
            return []
        marke = repr((str(pid), sorted((int(f["job_id"]), bool(f.get("laeuft")))
                                       for f in offen),
                      sorted((zeilen or {}).items(), key=lambda x: str(x[0]))))
        alt = self.__dict__.get("_jobs_frei_merk")
        if alt and alt[0] == marke:
            return alt[1]
        from .mw_helpers import zuordnung_ts
        plaene = {str(p.get("id")): p for p in
                  (self.settings.get("bau_saved_plans") or [])
                  if isinstance(p, dict)}
        ich = plaene.get(str(pid)) or {}
        erz = {k: ich[k] for k in ("erz_bestand_stand",) if k in ich}
        plan = (getattr(self, "_bd_plan_ref", None) or {}).get("plan") or {}
        runs = {int(t): int(r or 0)
                for t, r in (plan.get("build_runs") or {}).items()}
        je = {}
        for f in offen:
            je.setdefault(int(f["type_id"]), []).append(f)

        def _seit(k):
            return ((plaene.get(k) or {}).get("frozen") or {}).get("ts")

        def _kann(k, f):
            # ein Job von VOR dem Einfrieren (oder ein Plan ohne) scheidet aus
            ts, st = _seit(k), f.get("start_ts")
            return bool(ts) and (st is None or float(st) >= float(ts))
        kand = {t: list(dict.fromkeys([str(pid)] + [
            str(k) for f in fs for k, _n in (f.get("kandidaten") or [])
            if _kann(str(k), f)])) for t, fs in je.items()}

        def _mengen(z):
            return {int(t): int(v[1] or 0) for t, v in (z or {}).items()}
        merk = {k: v for k, v in self.__dict__.items() if k.startswith("_bd_")}

        def _zurueck():
            for k in [k for k in self.__dict__
                      if k.startswith("_bd_") and k not in merk]:
                del self.__dict__[k]
            self.__dict__.update(merk)
            ich.pop("erz_bestand_stand", None)
            ich.update(erz)

        def _platz(t):
            # wie viele Runs dem Plan davon hoechstens noch fehlen - eher zu
            # viele: zu wenige hiesse zu viel abziehen (`jobs_ersparnis`)
            laufend = sum(int(j.get("runs") or 0) for j in
                          (merk.get("_bd_active_jobs_map") or {}).get(t) or ())
            fertig = int((merk.get("_bd_runplan_delivered_sicher")
                          or {}).get(t, 0) or 0)
            return max(0, runs.get(t, 0) - laufend - fertig
                       + int(self._nachlauf_fuer_plan(plan)[0].get(t, 0)))
        aus = []
        try:
            platz = {t: _platz(t) for t in je}
            wege = {t: {} for t in je}
            for k in sorted({k for ks in kand.values() for k in ks}):
                als_ob, vorher = {}, _mengen(zeilen)
                for t in sorted(t for t in je if k in kand[t]):
                    for f in je[t]:
                        als_ob[int(f["job_id"])] = {
                            "plan_id": k, "type_id": t,
                            "runs": int(f["runs"]), "quelle": "als_ob",
                            "ts": zuordnung_ts(f.get("start_ts"),
                                               _seit(k)) or 0.0}
                    with store.zuordnung_als_ob(als_ob):
                        self._aktive_jobs_filtern()
                        for feld in (("_bd_runplan_delivered_sicher",
                                      "_bd_runplan_delivered")
                                     if k == str(pid) else ()):
                            d = dict(merk.get(feld) or {})
                            for t2 in je:
                                n = sum(int(f["runs"]) for f in je[t2]
                                        if int(f["job_id"]) in als_ob
                                        and not f.get("laeuft"))
                                if n:
                                    d[t2] = min(runs.get(t2, 0),
                                                int(d.get(t2, 0) or 0) + n)
                            setattr(self, feld, d)
                        jetzt = _mengen(neu())
                    wege[t][k] = {
                        str(m): vorher.get(m, 0) - jetzt.get(m, 0)
                        for m in sorted(set(vorher) | set(jetzt))
                        if vorher.get(m, 0) != jetzt.get(m, 0)}
                    vorher = jetzt
                    _zurueck()
            aus = [{"type": t, "name": str(je[t][0].get("name") or ""),
                    "platz": platz[t], "wege": wege[t],
                    "jobs": [[int(f["job_id"]), int(f["runs"]),
                              f.get("fertig_ts"), bool(f.get("laeuft")),
                              f.get("start_ts")] for f in je[t]],
                    "kand": [[str(k), str(n)] for k, n in
                             (je[t][0].get("kandidaten") or [])]}
                   for t in sorted(je)]
        except Exception as _e1861:
            self._log_exception("Shopping list: jobs without a plan",
                                str(_e1861))
            aus = []
        finally:
            _zurueck()
        self._jobs_frei_merk = (marke, aus)
        return aus

    def _bd_fracht_frost(self):
        """Frachtsatz und "Freight in decision" sperren, solange der
        eingefrorene Plan die Fracht schon im Preis traegt (emm1465) - eine
        Aenderung haette keine Wirkung mehr. Steckt sie nicht darin, bleibt
        der Satz frei (er wird normal abgezogen), nur der Schalter nicht."""
        felder = getattr(self, "_bd_fracht_felder", None)
        if not felder:
            return
        fz = getattr(self, "_bd_frozen", None)
        fest = isinstance(fz, dict) and "fracht_satz" in fz
        im_preis = fest and float(fz.get("fracht_satz") or 0) > 0
        tip = t("Plan frozen \u2013 the freight rate of that moment is part of "
                "the saved material prices. Unfreeze to change it.")
        try:
            self._frost_widgets([felder[0]], im_preis, tip)
            self._frost_widgets([felder[1]], fest, tip)
        except RuntimeError:
            pass                        # Felder eines alten Fensters

    def _bd_einkauf_sofort(self):
        """Die Einkaufsliste des Plans JETZT ablegen und die Shopping list
        nachziehen (emm1463) - beim Einfrieren und beim Speichern. Vorher
        kam sie erst mit dem naechsten ESI-Abruf (bis zu 10 Minuten) oder
        wenn die Shopping list bei OFFENEM Plan angesehen wurde.
        NACHGESTELLT (Nutzer 16.12.2026: "pruefe ... ob alles automatisch
        passiert"): Decryptor geaendert, eingefroren, Fenster gleich zu -
        links standen die Mengen von VOR der Aenderung, der neue Decryptor
        fehlte ganz."""
        if not self._bd_einkauf_merken(frisch=False, geaendert=True):
            return False
        if hasattr(self, "_sh_plan_daten_neu"):
            try:
                self._sh_plan_daten_neu()
            except Exception as _e1463:
                self._log_exception("Shopping list: after freezing",
                                    str(_e1463))
        return True

    @ohne_rad_sperre                             # emm1780
    def _show_build_detail(self, type_id, name, res):
        from ..sprache import t as _txt   # `t` ist hier lokal belegt
        from PySide6.QtWidgets import (QDialog, QTreeWidget, QTreeWidgetItem,
                                       QSpinBox, QHeaderView, QMenu)
        # NUR EIN BAUPLAN GLEICHZEITIG (Sitzung 13, Nutzer-Meldung:
        # "wenn ich 2 oder mehrere Bauplaene gleichzeitig offen habe, dann
        # wird irgendwas gemischt und vermischt").
        #
        # REPRODUZIERT, nicht vermutet: zwei Fenster nacheinander geoeffnet,
        # danach zeigte `self._bd_mat_rows` die Materialzeilen des ZWEITEN
        # Plans - und "Einkaufsliste erstellen" im ERSTEN Fenster liest genau
        # dieses Feld. Man klickt im Schiff-Bauplan und bekommt die Zutaten
        # des Komponenten-Plans. Auch `_bd_dialog` zeigte nur noch auf das
        # zweite Fenster, das erste war fuer alles unerreichbar, was darueber
        # laeuft.
        #
        # URSACHE: der Dialog legt seinen GESAMTEN Zustand auf der MainWindow
        # ab - 179 `self._bd_...` in main_window.py, 182 in dieser Datei, 53
        # in mw_bauplan_tabs.py. Zwei Fenster teilen sich also jedes Feld.
        #
        # WARUM SPERREN STATT TRENNEN: 414 Felder auf ein Dialog-Objekt
        # umzuhaengen ist ein Umbau quer durch drei Dateien. Die Sperre sind
        # ein paar Zeilen, wirkt sofort und macht nichts schlimmer. Der
        # saubere Umbau bleibt jederzeit moeglich (OFFENE_PUNKTE.md).
        #
        # KEIN STILLES NICHTS-PASSIERT (Regel 6): der bereits offene Plan
        # wird nach vorn geholt und der Grund benannt.
        # AUFFANGNETZ (emm742): die eigentliche Sperre sitzt jetzt an den
        # Eintrittspunkten, BEVOR die geteilten Felder angefasst werden -
        # hier faengt sie nur noch Rennen ab (zwei Oeffnen-Jobs zugleich).
        if self._bauplan_sperre_meldung():
            return
        tree = res["tree"]; names = res["names"]; sell = res["sell"]
        # Fuer Helfer ausserhalb dieses Rahmens (Blaupausen-Name bei Weg A):
        # dasselbe dict, das rebuild() nachfuellt - keine Kopie.
        self._bd_names_ref = names
        # DER BAUM MUSS MITWACHSEN (Sitzung 20). `tree` kam bisher EINMAL beim
        # Oeffnen aus res["tree"] und wurde nie wieder gerechnet - `rebuild()`
        # erneuerte nur den Plan. Deshalb als veraenderliche Referenz, genau
        # wie `plan_ref` weiter unten; rebuild() legt dort den frischen Baum ab.
        tree_ref = {"tree": tree}
        self._bd_tree_ref = tree_ref          # b-Suite (emm334)
        sell_is_contract = res.get("sell_is_contract", False)
        # IST DAS ENDPRODUKT EINE REAKTION? Dann sind mehrere Bedien-Elemente
        # rechnerisch wirkungslos und werden unten ausgeblendet: Reaktionen
        # sind in EVE nicht erforschbar (ME/TE fest 0) und werden nicht
        # erfunden (keine Invention, keine Decryptoren). Sichtbar lassen hiesse
        # dem Nutzer Stellschrauben zeigen, die nichts bewegen.
        _bd_rec = getattr(self, "_bd_recipes", None)
        _is_reaction_product = bool(
            _bd_rec and type_id in (getattr(_bd_rec, "reaction_products", None) or ()))
        # ERST DEN MUELL DES VORIGEN FENSTERS WEG (emm1034, s. _muell_abraeumen).
        self._muell_abraeumen()
        dlg = MinimizableDialog(None); dlg.setWindowTitle(_txt("Build plan \u2013 {name}").format(name=name))
        dlg.enter_ohne_knopf = True   # Enter im Zahlenfeld != "Reset" (emm312)
        # Der Bauplan-Dialog ist bewusst PARENTLOS (eigenes Top-Level-Fenster,
        # damit man ihn minimieren kann). Folge: Werkzeug-Dialoge, die an der
        # MainWindow haengen, landen in DEREN Z-Ordnung - also HINTER dem
        # Bauplan-Fenster, und beim Aktivieren rutscht der Bauplan nach hinten
        # bzw. in die Taskleiste (Nutzer-Meldung). Deshalb merken wir uns das
        # offene Fenster: _tool_parent() haengt Werkzeuge daran auf, damit sie
        # OBENDRAUF erscheinen.

        self._bd_dialog = dlg
        self._inv_angewandt1340 = None   # emm1345: Vergleichsstand je Fenster
        dlg.finished.connect(lambda *_a: setattr(self, "_bd_dialog", None))
        # ... und nach dem Schliessen, sobald die Ereignisschleife frei ist.
        from PySide6.QtCore import QTimer as _QT1034
        dlg.finished.connect(
            lambda *_a: _QT1034.singleShot(0, lambda: self._muell_abraeumen()))
        # LADEPHASE VORNE HALTEN (emm416, Nutzer: "waehrend er laedt rutscht
        # er einfach nach hinten"): aktiviert waehrend der ersten 20 s
        # irgendetwas das Hauptfenster, kommt der Bauplan wieder nach vorn;
        # ein Klick AUFS Hauptfenster (Cursor darueber) gewinnt immer.
        self._bd_vorne_halter = FensterVorneHalter(dlg, self)
        # FREIE SLOTS AUTOMATISCH NACHZIEHEN (Nutzer, Sitzung 9). Die freien
        # Slots sind ein SCHNAPPSCHUSS (max minus damals laufende Jobs) und
        # veralten still: laeuft ingame ein Job aus, sieht das Tool den
        # freien Slot erst nach erneutem "Skills laden" - genau der
        # Handgriff, den der Nutzer vor jedem Bauplan machen musste.
        # Jetzt holt der Dialog sie beim Oeffnen selbst nach, aber NUR wenn
        # der Stand aelter als 10 Minuten ist (sonst laeuft bei jedem
        # Oeffnen ein ESI-Abruf) und nur, wenn ueberhaupt schon einmal
        # Skills geladen wurden (sonst fehlen die Charakter-Rollen und der
        # Abruf ginge ins Leere). Laeuft im Hintergrund - der Dialog
        # oeffnet sofort, die Slots ziehen nach.
        try:
            _fts9 = float(self.settings.get("bau_char_free_ts") or 0)
        except Exception:
            _fts9 = 0.0
        import time as _t9auto
        if (self.settings.get("bau_char_slots")
                and (_t9auto.time() - _fts9) > 600):
            QTimer.singleShot(0, lambda: self._load_char_slots(silent=True))
        dlg.setMinimumSize(820, 420)
        dlg.resize(1400, 820)
        # DER INHALT LIEGT IN EINEM ROLL-BEREICH (emm1141): passt er nicht
        # ins Fenster, rollt das ganze Fenster, statt dass Qt alles unter die
        # Mindesthoehe drueckt. `v` bleibt das Layout, in das alles kommt.
        from .mw_basis import FensterRoller as _Roller1141
        _aussen1141 = QVBoxLayout(dlg)
        _aussen1141.setContentsMargins(0, 0, 0, 0); _aussen1141.setSpacing(0)
        # (emm1694, Nutzer 26.12.2026: "aussenrum auch wieder dunkel so wie
        # im Main MoMa") der Inhalt liegt auf demselben Waben-Grund.
        from .bauplan_seite import PlanGrund as _Grund1694
        _roller1141 = _Roller1141(dlg, _Grund1694())
        _aussen1141.addWidget(_roller1141)
        dlg._roller1141 = _roller1141
        v = QVBoxLayout(_roller1141.inhalt())
        v.setContentsMargins(18, 14, 18, 14); v.setSpacing(9)

        endp_card = QFrame(); endp_card.setObjectName("Card")
        endp_card.setStyleSheet(
            f"QFrame#Card {{ border: 1px solid {theme.toenung(theme.AMBER, 0.4)}; }}")
        endp_v = QVBoxLayout(endp_card)
        endp_v.setContentsMargins(14, 10, 14, 10); endp_v.setSpacing(6)
        # Nutzer-Vorgabe: die Zeile "ENDPRODUKT - DAS ZU BAUENDE ITEM" ist
        # weg. Das Item steht direkt darunter gross mit Bild - dass es das
        # Endprodukt ist, muss man niemandem zweimal sagen. Spart eine ganze
        # Zeile Hoehe, die der Materialliste zugutekommt.

        ctrl = QHBoxLayout()
        _qty_lbl = QLabel(_txt("Quantity:"))
        ctrl.addWidget(_qty_lbl)
        # OBERGRENZE (Nutzer, Sitzung 20): 1'000'000 war bei Reaktionen nach
        # 100 Runs zu Ende - Fernite Carbide wirft 10'000 je Run ab, da ist
        # eine Million nichts. Jetzt 100 Mio; das Feld wird dafuer breiter,
        # sonst schneidet es die Zahl ab.
        qty_spin = QSpinBox(); qty_spin.setRange(1, 100000000)
        # WAEHREND DES TIPPENS STUMM (Nutzer, Sitzung 20: "ich druecke 2, dann
        # laedt es, ich druecke 0, dann laedt es nochmal - das ist nicht gut").
        # Der Zeitschalter unten allein reicht nicht: Qt meldet mit
        # eingeschaltetem keyboardTracking JEDE Ziffer als Wertaenderung, und
        # schon das Einsammeln kostet Arbeit. Ausgeschaltet meldet das Feld den
        # Wert erst bei ENTER, beim Verlassen oder ueber die Pfeiltasten - also
        # genau dann, wenn der Nutzer fertig ist.
        qty_spin.setKeyboardTracking(False)
        qty_spin.setGroupSeparatorShown(True)
        qty_spin.setValue(int(getattr(self, "_bd_qty", 1) or 1)); qty_spin.setMaximumWidth(140)
        ctrl.addWidget(qty_spin)
        self._bd_qty_spin = qty_spin                     # emm987
        # EIN RUN IST UNTEILBAR (Nutzer-Hinweis). Reaktionen liefern 200 Stk
        # pro Run, T2-Munition 100 - "Menge 1" gibt es dort im Spiel nicht.
        # Trotzdem bleibt der Wert hier in STUECK, nicht in Runs: `_bd_qty`
        # haengt an 13 Stellen dran, darunter das Speicherformat gespeicherter
        # Bauplaene ("qty"). Eine Bedeutungsaenderung wuerde die still
        # umdeuten. Stattdessen kann die Eingabe gar nicht mehr mitten in
        # einem Run landen:
        #   Minimum + Schrittweite = Ausgabe pro Run  -> ein Klick auf Pfeil
        #                                                hoch ist genau 1 Run
        #   getippte Werte werden aufgerundet
        #   daneben steht, wie viele Runs das sind
        # Wirkung ist dieselbe wie eine Runs-Eingabe, nur ohne Umbau.
        _bp_end = (_bd_rec.product_to_bp.get(type_id) if _bd_rec else None)
        _out_per_run = int((_bp_end[2] if _bp_end else 1) or 1)
        _runs_lbl = QLabel("")
        _runs_lbl.setObjectName("Muted")
        _runs_lbl.setProperty("bd_role", "runs_hint")
        # RUNS DIREKT EINGEBEN (Discord, Commander Hibb, 16.09.2026: "eine
        # Umschaltfunktion bei den Durchlaeufen zu Menge"). NUR bei Produkten,
        # die pro Run mehr als 1 Stueck liefern (Fuel Blocks 40, Munition
        # 5000, Reaktionen 200 - 368 von 4849 Fertigungsprodukten laut SDE);
        # beim Einzelstueck waere der Schalter sinnlos und nur Laerm.
        # DIE WAHRHEIT BLEIBT `qty_spin` IN STUECK - das Runs-Feld ist eine
        # zweite Ansicht derselben Zahl, keine zweite Quelle. Gespeicherte
        # Plaene, Reservierung, Runplaner: alles liest weiter Stueck.
        runs_spin = None
        _qty_mode_btn = None
        if _out_per_run > 1:
            qty_spin.setMinimum(_out_per_run)
            qty_spin.setSingleStep(_out_per_run)
            qty_spin.setToolTip(_txt(
                "One run yields {n} units \u2013 less is not possible. Arrow up/down "
                "= one whole run more/less; typed values in between are rounded up."
            ).format(n=_out_per_run))
            runs_spin = QSpinBox()
            runs_spin.setRange(1, max(1, 100000000 // _out_per_run))
            runs_spin.setKeyboardTracking(False)
            runs_spin.setGroupSeparatorShown(True)
            runs_spin.setMaximumWidth(140)
            runs_spin.setProperty("bd_role", "runs_spin")
            runs_spin.setToolTip(_txt(
                "Number of runs. One run yields {n} units - the plan keeps "
                "calculating in units.").format(n=_out_per_run))
            ctrl.addWidget(runs_spin)
            _qty_mode_btn = QPushButton(_txt("Runs"))
            _qty_mode_btn.setIcon(icons.icon("refresh"))
            _qty_mode_btn.setCheckable(True)
            _qty_mode_btn.setProperty("bd_role", "qty_mode")
            _qty_mode_btn.setToolTip(_txt(
                "Switch the field between units and runs. Only offered for "
                "products that yield more than one unit per run."))
            ctrl.addWidget(_qty_mode_btn)
            _qty_mode = {"runs": bool(self.settings.get("bau_qty_in_runs"))}
            _sync = {"on": False}

            def _snap_qty_to_runs():
                _v = qty_spin.value()
                _snapped = -(-_v // _out_per_run) * _out_per_run
                if _snapped != _v:
                    qty_spin.setValue(_snapped)   # loest rebuild() ueber
                                                  # valueChanged mit aus

            def _show_runs(_=0):
                _r = -(-qty_spin.value() // _out_per_run)
                if _qty_mode["runs"]:
                    _runs_lbl.setText(_txt("= {q} units ({n} per run)").format(
                        q=f"{_r * _out_per_run:,}".replace(",", "'"), n=_out_per_run))
                else:
                    _runs_lbl.setText(
                        _txt("= {r} run(s) with {n} units").format(r=_r, n=_out_per_run))

            def _runs_to_qty(_=0):
                # Runs-Feld -> Stueckfeld. Der Riegel `_sync` verhindert das
                # Ping-Pong der beiden valueChanged-Signale.
                if _sync["on"]:
                    return
                _sync["on"] = True
                try:
                    qty_spin.setValue(runs_spin.value() * _out_per_run)
                finally:
                    _sync["on"] = False

            def _qty_to_runs(_=0):
                if _sync["on"]:
                    return
                _sync["on"] = True
                try:
                    runs_spin.setValue(-(-qty_spin.value() // _out_per_run))
                finally:
                    _sync["on"] = False

            def _apply_qty_mode(runs_mode, speichern=True):
                _qty_mode["runs"] = bool(runs_mode)
                qty_spin.setVisible(not _qty_mode["runs"])
                runs_spin.setVisible(_qty_mode["runs"])
                _qty_lbl.setText(_txt("Runs:") if _qty_mode["runs"]
                                 else _txt("Quantity:"))
                if _qty_mode_btn.isChecked() != _qty_mode["runs"]:
                    _qty_mode_btn.setChecked(_qty_mode["runs"])
                _show_runs()
                if speichern:
                    self.settings["bau_qty_in_runs"] = _qty_mode["runs"]
                    config.save_settings(self.settings)

            qty_spin.editingFinished.connect(_snap_qty_to_runs)
            qty_spin.valueChanged.connect(_show_runs)
            qty_spin.valueChanged.connect(_qty_to_runs)
            runs_spin.valueChanged.connect(_runs_to_qty)
            _qty_mode_btn.toggled.connect(lambda _on: _apply_qty_mode(_on))
            _snap_qty_to_runs()
            _qty_to_runs()
            _apply_qty_mode(_qty_mode["runs"], speichern=False)
            ctrl.addWidget(_runs_lbl)
        ctrl.addSpacing(14)
        # Endprodukt-ME/TE + "Eigene BPC" sitzen jetzt NICHT mehr hier oben,
        # sondern direkt im Invention-Tab neben der T2-Blaupause, für die sie
        # gelten (macht dort optisch mehr Sinn - man sieht Erfolgschance/ME/TE
        # und die eigene BPC-Option an derselben Stelle). Die Widgets selbst
        # bleiben dieselben Objekte wie vorher (nur wo sie eingefügt werden hat
        # sich geändert) - die ganze bestehende Sync-Logik unten (Invention vs.
        # Eigene BPC) funktioniert dadurch unverändert weiter.
        me_spin = QSpinBox(); me_spin.setRange(0, 10)
        me_spin.setKeyboardTracking(False)   # s. qty_spin
        me_spin.setSuffix(" %")
        me_spin.setMinimumWidth(90)
        _cm = getattr(self, "_bd_me", None)
        me_spin.setValue(int(_cm if _cm is not None else self.settings.get("bau_me", 10)))
        me_spin.setToolTip(_txt("Material efficiency of the FINAL product only (usually T2 "
                                "\u2013 often 0 % as long as the BPC from invention has not "
                                "been researched separately)."))
        te_spin = QSpinBox(); te_spin.setRange(0, 20)
        te_spin.setKeyboardTracking(False)   # s. qty_spin
        te_spin.setSuffix(" %")
        te_spin.setMinimumWidth(90)
        te_spin.setValue(int(getattr(self, "_bd_te", 0) or 0))
        te_spin.setToolTip(_txt(
            "Time efficiency of the FINAL product only – for the build "
              "time."))
        # WO GIBT MAN ME/TE EIN? (Nutzer-Frage) Haengt davon ab, WOHER sie
        # kommen:
        #   T2/T3 (erfunden)  -> aus der Invention (2 % Basis + Decryptor).
        #                        Die Felder gehoeren neben die Invention-Karte,
        #                        wo sie nur ueber "Eigene BPC" ueberschrieben
        #                        werden. Unveraendert.
        #   T1 (BPO/BPC)      -> gibt es nur als ERFORSCHTEN Wert. Ohne
        #                        Invention-Tab gaebe es kein Eingabefeld mehr -
        #                        deshalb wandern die Felder hier nach oben,
        #                        direkt neben die Menge.
        #   Reaktion          -> gar nicht. Reaktionsformeln sind in EVE nicht
        #                        erforschbar, ME/TE sind immer 0. Ein Feld
        #                        dafuer waere eine Stellschraube ohne Wirkung.
        _bp0 = (_bd_rec.product_to_bp.get(type_id) if _bd_rec else None)
        _is_invented = bool(
            _bp0 and _bd_rec
            and _bp0[0] in (getattr(_bd_rec, "invention_for_bpc", None) or {}))
        # BUENDEL (Befund 26.09.2026, Nutzer: "mir fehlt ein Invention-Tab
        # im Multibauplan"): `_bp0` ist hier die Pseudo-Blaupause des
        # Buendels (-2), die nie in invention_for_bpc steht - der Tab flog
        # damit fuer JEDES Buendel raus, auch mit lauter T2-Enden. Erfunden
        # wird, sobald EIN Ende erfindbar ist; der Tab zeigt dann je Ende
        # seinen Decryptor (mw_bauplan_tabs).
        if type_id == industry.BUENDEL_ID and _bd_rec:
            _is_invented = bool(self._multi_enden_erfindbar(
                _bd_rec, self._bd_enden(type_id, _bd_rec)))
        # MULTI-BAUPLAN (Schritt 4): ein Buendel hat MEHRERE Endprodukte, jedes
        # mit eigener ME/TE. EIN Feld oben koennte nur eines davon meinen - es
        # waere eine Stellschraube, die das Falsche verstellt. Die Werte stehen
        # stattdessen je Zeile in der Karte "Endprodukte" (_multi_enden_karte).
        _ist_buendel = (type_id == industry.BUENDEL_ID)
        _me_te_in_header = (bool(_bp0) and not _is_invented
                            and not _is_reaction_product and not _ist_buendel)
        # ME/TE DES ENDPRODUKTS AUS DER EIGENEN BLAUPAUSE (Nutzer-Fund,
        # Sitzung 20, Ametat I): fuer ZWISCHENSTUFEN holt das Werkzeug ME/TE
        # laengst per ESI aus der schlechtesten eigenen Kopie - beim
        # ENDPRODUKT nahm es das Eingabefeld, und das stand auf 0. Im Spiel
        # hatte seine BPC 10/20; die geplante Bauzeit war dadurch falsch
        # (47 m gegen 1:05:17 im Industriefenster).
        # NUR VORBELEGEN, NICHT ERZWINGEN: die Felder bleiben bedienbar, und
        # sobald der Nutzer sie einmal selbst anfasst, wird nichts mehr
        # ueberschrieben (`_bd_me_manuell`). Kennt das Werkzeug keine eigene
        # Kopie, bleibt es bei dem, was dasteht - Nichtwissen darf keine
        # guenstige Zahl erzeugen.
        # NUR BEIM NEUEN PLAN (emm454, Nutzer "ja, beheben"): ein GESPEICHERTER
        # Plan bringt seine ME/TE mit - `_bd_me_manuell` wird dort nie gesetzt,
        # die Vorbelegung ueberschrieb deshalb still die gespeicherten Werte.
        if (_me_te_in_header and not getattr(self, "_bd_me_manuell", False)
                and getattr(self, "_bd_open_plan_id", None) is None):
            try:
                _e_me, _e_te = self._bd_own_bpc_me_te(type_id)
            except Exception:
                _e_me = _e_te = 0
            if _e_me or _e_te:
                self._bd_me, self._bd_te = int(_e_me), int(_e_te)
                # (emm1616) DIE VORBELEGUNG MUSS AUCH RECHNEN. GEMESSEN an
                # 20 Thrasher mit eigenem Original 10/20: das Feld zeigte
                # ME 10, gerechnet wurde ME 0 (Einkauf 1'915'860 statt
                # 1'724'260 ISK) - die ME-Karte des Plans entsteht VOR dem
                # Fenster, und `_t1_mete_nachziehen` zieht nur bei 0/0 nach.
                for _sp1616, _w1616 in ((me_spin, _e_me), (te_spin, _e_te)):
                    _sp1616.blockSignals(True)
                    _sp1616.setValue(int(_w1616))
                    _sp1616.blockSignals(False)
                self._ende_me_in_opts(type_id)
                me_spin.setToolTip(me_spin.toolTip() + "\n\n" + _txt(
                    "Prefilled from your own blueprint (the worst-researched "
                    "copy). Change it and the tool leaves it alone."))
                te_spin.setToolTip(te_spin.toolTip() + "\n\n" + _txt(
                    "Prefilled from your own blueprint (the worst-researched "
                    "copy). Change it and the tool leaves it alone."))

        def _t1_mete_nachziehen():
            """T1-ENDPRODUKT: ME/TE NACHZIEHEN (emm453, Nutzer: "gute Idee.
            Aber trotzdem T1 Blueprints starten immer mit 0/0, sichere
            Seite"). Beim ersten Bauplan nach dem Start ist der Blaupausen-
            Cache noch leer - das Fenster startet mit 0/0. Kommt er spaeter
            (Bestands-Abruf), gilt ab dem naechsten rebuild() die schlechteste
            eigene Blaupause. Nur am UNGESPEICHERTEN, nicht eingefrorenen Plan,
            nur solange noch 0/0 steht und der Nutzer nichts eingetragen hat.
            Gilt NICHT als eigene Eingabe (`_bd_me_manuell` bleibt aus)."""
            if (not _me_te_in_header
                    or getattr(self, "_bd_me_manuell", False)
                    or getattr(self, "_bd_frozen", None)
                    or getattr(self, "_bd_open_plan_id", None) is not None
                    or int(getattr(self, "_bd_me", 0) or 0)
                    or int(getattr(self, "_bd_te", 0) or 0)):
                return False
            try:
                _n_me, _n_te = self._bd_own_bpc_me_te(type_id)
            except Exception:
                return False
            if not (_n_me or _n_te):
                return False
            self._bd_me, self._bd_te = int(_n_me), int(_n_te)
            for _sp, _w in ((me_spin, _n_me), (te_spin, _n_te)):
                _sp.blockSignals(True)
                _sp.setValue(int(_w))
                _sp.blockSignals(False)
            self._ende_me_in_opts(type_id)
            return True
        if _me_te_in_header:
            _me_cap = QLabel(_txt("ME"))
            _te_cap = QLabel(_txt("TE"))
            # Marke auch auf die SPINNER, nicht nur auf die Beschriftungen:
            # der Test prueft sonst nur, dass "ME"/"TE" dastehen - und genau das
            # war beim Rokh der Fall, waehrend die Eingabefelder fehlten.
            me_spin.setProperty("bd_role", "endproduct_me_te")
            te_spin.setProperty("bd_role", "endproduct_me_te")
            for _w in (_me_cap, _te_cap):
                _w.setObjectName("Muted")
                # Eindeutige Marke: es gibt weiter unten noch die Kategorie-
                # Chips mit ebenfalls "ME"/"TE" beschrifteten Labels. Ohne
                # das trifft jede Pruefung "steht ME oben?" auch die.
                _w.setProperty("bd_role", "endproduct_me_te")
            me_spin.setToolTip(_txt("Material efficiency of this final product's blueprint "
                                    "(T1: your research level, 0\u201310 %)."))
            te_spin.setToolTip(_txt("Time efficiency of this final product's blueprint "
                                    "(T1: your research level, 0\u201320 %)."))
            ctrl.addWidget(_me_cap); ctrl.addWidget(me_spin)
            ctrl.addSpacing(6)
            ctrl.addWidget(_te_cap); ctrl.addWidget(te_spin)
            ctrl.addSpacing(14)
        # "Eigene BPC statt Invention": falls man die BPC schon besitzt (mit
        # bekannter ME/TE aus eigener Forschung) oder plant, sie zu kaufen statt
        # zu erfinden, kann man hier die echten Werte selbst eintragen und die
        # Invention-Rechnung für DIESES Item komplett ignorieren (kein
        # Invention-Kosten-Posten mehr).
        own_bpc_cb = QCheckBox(_txt("Own T2 BPC instead of invention"))
        own_bpc_cb.setIcon(icons.icon("clipboard"))
        own_bpc_cb.setToolTip(_txt(
            "On: ME/TE are freely editable here and the invention "
              "maths above in this panel is ignored for this end "
              "product (no invention cost) – e.g. when you already own "
              "the BPC or want to buy it instead of inventing it."))
        own_bpc_cb.setChecked(bool(getattr(self, "_bd_own_bpc", False)))
        # NUR VERSTECKEN, NIE ZEIGEN (b8, 20.09.2026): `setVisible(True)` auf
        # einem Widget, das noch in KEINEM Layout haengt, macht daraus ein
        # eigenes Fenster - die b-Suite fand drei streunende QCheckBoxen.
        # Sichtbar wird es ohnehin, sobald `ctrl` es aufnimmt.
        if _ist_buendel:
            own_bpc_cb.hide()                    # s. _me_te_in_header
        own_bpc_runs_lbl = QLabel(_txt("Runs/BPC:"))
        own_bpc_runs_spin = QSpinBox(); own_bpc_runs_spin.setRange(1, 9999)
        own_bpc_runs_spin.setMinimumWidth(70)
        own_bpc_runs_spin.setValue(int(getattr(self, "_bd_own_bpc_runs", 0) or
                                       max(1, int(getattr(self, "_bd_qty", 1) or 1))))
        own_bpc_runs_spin.setToolTip(_txt(
            "How many runs does ONE of your own BPCs have (not a BPO "
              "– a blueprint copy runs out eventually)? From that the "
              "tool works out how many BPC copies you need for the "
              "quantity set above – otherwise the run planner cannot "
              "split the end product across build slots and characters."))

        def _on_own_bpc_runs_change(v):
            self._bd_own_bpc_runs = int(v)
            cb = getattr(self, "_bd_full_rebuild", None)
            if cb:
                # Aufgeschoben, gleicher Grund wie bei ME/TE: der Rebuild
                # loescht die Karte, in der dieser Spinner sitzt.
                QTimer.singleShot(0, cb)
        own_bpc_runs_spin.valueChanged.connect(_on_own_bpc_runs_change)
        if _ist_buendel or not own_bpc_cb.isChecked():
            own_bpc_runs_lbl.hide()
            own_bpc_runs_spin.hide()

        def _on_own_bpc_toggle(v):
            self._bd_own_bpc = bool(v)
            # EINMAL ANGEFASST, NIE WIEDER VON SELBST (emm712): der Merker
            # wird hier bei JEDER Aenderung gesetzt - ob die Automatik den
            # Haken setzte oder der Nutzer ihn klickte, spielt keine Rolle.
            # Beides heisst "ab jetzt entscheidet der Nutzer". Ohne das
            # haette der Nachzieher im rebuild einen bewusst entfernten
            # Haken beim naechsten Durchlauf wieder angehakt.
            self._bd_own_bpc_auto = True
            if v:
                # AUF 0/0 ZURUECK (Nutzer, Sitzung 19, woertlich: "falls ein
                # nutzer es uebersieht oder ignoriert, muss der ME/TE 0/0
                # zaehlen" und "0/0 soll auch als startwert da stehen
                # ersichtlich").
                #
                # WARUM: solange erfunden wird, stehen in den Feldern die
                # Werte der ERFUNDENEN Blaupause (2 % Basis / 4 % Basis, ggf.
                # plus Decryptor) - die schreibt der Invention-Zweig weiter
                # unten hinein und sperrt die Felder dabei. Haengt der Nutzer
                # "Eigene BPC" an, gelten diese Zahlen nicht mehr: seine
                # eigene Kopie hat die ME/TE, die SIE hat. Bleiben die 2/4
                # stehen, rechnet das Werkzeug mit fremden Werten und kauft
                # ZU WENIG - die einzige Richtung, die dem Nutzer wehtut.
                #
                # Beides setzen: die Bauzeit-Planung liest `_bd_te`/`_bd_me`
                # direkt, nicht nur das Eingabefeld (siehe Invention-Zweig).
                # Die Felder werden beim Rebuild aus genau diesen Werten neu
                # aufgebaut - deshalb steht die 0 danach auch sichtbar da.
                # ECHTE WERTE, WENN WIR SIE KENNEN (Nutzer, Sitzung 19:
                # "dann nehmen wir immer die am schlechtesten gefundene ME
                # wert per ESI"). Kennt das Werkzeug keine eigene Kopie,
                # bleibt es bei 0/0 - Nichtwissen darf keine guenstige Zahl
                # erzeugen.
                self._bd_me, self._bd_te = self._bd_own_bpc_me_te(type_id)
                # (emm1461) UND SICHTBAR IN DIE FELDER: sie leben laenger als
                # die Karte (geteilte Widgets) und werden NICHT neu gebaut -
                # im Nutzer-Bild vom 16.12.2026 stand dort 2 %/4 %, gerechnet
                # wurde mit 0/0 (Bauzeit 10 d 14 h = TE 0).
                for _sp1461, _w1461 in ((me_spin, self._bd_me),
                                        (te_spin, self._bd_te)):
                    if not _sp1461.property("emm_frost"):
                        _sp1461.blockSignals(True)
                        _sp1461.setValue(int(_w1461 or 0))
                        _sp1461.blockSignals(False)
                # UND IN DIE RECHNUNG. GEMESSEN am Testfenster: Feld und
                # `_bd_me` standen auf 0, `me_map` blieb bei 4,92 % (Invention
                # ME 2 + Rig + Rolle vom Oeffnen) - ein gespeicherter Plan
                # haette nach dem Haken ZU WENIG Material gekauft, gegen den
                # Entscheid "0/0 muss zaehlen" (Sitzung 19). Dieselbe Formel
                # wie `_bau_me_maps`.
                self._ende_me_in_opts(type_id)
            own_bpc_runs_lbl.setVisible(bool(v))
            own_bpc_runs_spin.setVisible(bool(v))
            try:
                bp0 = self._bd_recipes.product_to_bp.get(type_id)
                if bp0:
                    ov = self._bd_opts.setdefault("inv_manual_override", {})
                    if v:
                        ov[bp0[0]] = True
                    else:
                        ov.pop(bp0[0], None)
            except Exception:
                pass
            cb = getattr(self, "_bd_full_rebuild", None)
            if cb:
                # Aufgeschoben: `toggled` feuert waehrend Qt die Checkbox noch
                # selbst bearbeitet - und der Rebuild raeumt genau die Karte
                # ab, in der diese Checkbox steckt.
                QTimer.singleShot(0, cb)
        own_bpc_cb.toggled.connect(_on_own_bpc_toggle)
        # ERFUNDENE (T2) ENDPRODUKTE: "Eigene BPC" automatisch ankreuzen,
        # WENN wirklich eine eigene Kopie existiert (emm630, zwei Discord-
        # Meldungen - Hibb/Christian: "BPC hatte ME/TE 3/2, Bauplan zeigte
        # 2/4"). Die reine Invention-Rechnung (Basis 2 %/4 % + Decryptor)
        # gilt nur, SOLANGE wirklich erfunden wird - besitzt der Nutzer die
        # Blaupause schon, sind seine echten Werte genauer, aber die
        # Checkbox dafuer wurde bisher nie von selbst gesetzt: ohne sie von
        # Hand anzuhaken, blieb es stillschweigend bei den (oft falschen)
        # 2/4-Werten, UND das Feld dafuer stand nirgends im Header (s.
        # `_me_te_in_header` oben - fuer T2 immer False). `setChecked(True)`
        # loest denselben `_on_own_bpc_toggle` aus wie ein echter Klick -
        # der liest die echte ME/TE schon korrekt per ESI (s. oben), hier
        # wird nur das Ankreuzen selbst nachgeholt. NUR beim NEUEN, noch
        # nicht gespeicherten Plan (ein gespeicherter bringt seine eigene
        # Entscheidung mit) und nur, wenn der Nutzer die Checkbox hier noch
        # nicht selbst gesetzt hat.
        # HERKUNFT (emm716, Nutzer 25.10.2026: "wenn ich Vagabond ueber
        # 'new Buildplan' oeffne ... ist standard direkt own bpc angehackt -
        # das sollte nicht sein ... Ein frischer neuer Plan halt"): der
        # Auto-Haken greift NUR noch, wenn der Plan per Rechtsklick aus My
        # Blueprints auf eine eigene Kopie geoeffnet wurde
        # (`_bd_obpc_quelle_mybp`, gesetzt in `_bp_menu`, verbraucht im
        # fresh-Block von `open_build_detail`). Sidebar "New build plan" und
        # Scanner oeffnen neutral: Invention offen, Standard-ME/TE.
        if (_is_invented and not _ist_buendel
                and not own_bpc_cb.isChecked()
                and getattr(self, "_bd_open_plan_id", None) is None
                and getattr(self, "_bd_obpc_quelle_mybp", False)):
            try:
                _e_me3, _e_te3 = self._bd_own_bpc_me_te(type_id)
            except Exception:
                _e_me3 = _e_te3 = 0
            if _e_me3 or _e_te3:
                own_bpc_cb.setChecked(True)
        # "RECALCULATE" IST JETZT "RESET" (Nutzer 30.09.2026: "wie gefaehrlich
        # ist der Recalculate-Knopf? ich brauche den nie ... farblich noch
        # hervorgehoben" -> ME/TE rechnen automatisch, Orderbuch unter Tools;
        # "den Knopf an Ort und Stelle lassen und durch Reset ersetzen, der
        # alles im Bauplan auf Standard zuruecksetzt, mit Popup"). Der Name
        # `recalc` bleibt (Platz in der Leiste, Waechter); neutral gestylt,
        # hervorgehoben ist jetzt "Save build plan".
        recalc = QPushButton(_txt("Reset"))
        recalc.setIcon(icons.icon("refresh"))
        recalc.setMinimumHeight(34)
        recalc.setToolTip(_txt(
            "Resets everything in this build plan to the defaults (asks "
            "first). Your saved plan only changes when you save again."))
        ctrl.addWidget(recalc)
        # --- "🔒 Alle Materialien gekauft": friert die KOSTEN-Seite des Plans
        # auf dem Stand von JETZT ein (Materialpreise, Jobkosten-Basis,
        # Lagerbestand). Danach ändern sich Stückzahlen/Preise beim Wieder-
        # öffnen nicht mehr - nur der Verkaufspreis des Endprodukts bleibt
        # live, damit man Wochen später den echten Gewinn gegen die DAMALIGEN
        # Einkaufskosten rechnen kann. Wird pro gespeichertem Plan mitgesichert.
        import time as _time_mod
        frozen_btn = self._bd_frozen_btn = QPushButton()
        frozen_btn.setIcon(icons.icon("lock"))
        frozen_btn.setCheckable(True)
        frozen_btn.setMinimumHeight(34)

        def _frozen_btn_style(on):
            # AN = amberne Flaeche (Zustandsinfo). AUS = Amber-RAHMEN + Text
            # (Nutzer 30.09.2026: "lass bitte Freeze Plan auch noch amber
            # sein") - ERSETZT "aus = Knopf wie jeder andere". Der Rahmen ist
            # in beiden Zustaenden 2 px, sonst springt die Kopfzeile.
            if on:
                frozen_btn.setStyleSheet(
                    f"QPushButton{{background:{theme.AMBER}; color:{theme.BG}; "
                    f"border:2px solid {theme.AMBER}; border-radius:{theme.RAD}; "
                    f"padding:6px 16px; font-size:13px; font-weight:800;}}")
            else:
                frozen_btn.setStyleSheet(
                    f"QPushButton{{background:transparent; color:{theme.AMBER}; "
                    f"border:2px solid {theme.AMBER}; border-radius:{theme.RAD}; "
                    f"padding:6px 16px; font-size:13px; font-weight:700;}}"
                    f"QPushButton:hover{{background:{theme.toenung(theme.AMBER, 0.16)}; "
                    f"border-color:{theme.AMBER};}}")

        # Sichtbarkeits-Sync für den Rebase-Knopf über einen HOLDER, nicht
        # über die Closure-Variable direkt: _frozen_btn_text() läuft schon,
        # bevor der Knopf weiter unten gebaut ist (NameError, Nutzer-
        # Traceback). Der Holder existiert immer, die Funktion wird erst
        # eingehängt, wenn der Knopf da ist - reihenfolge-unabhängig.
        _refz_sync = {"fn": None}

        def _frozen_btn_text():
            fz = getattr(self, "_bd_frozen", None)
            if _refz_sync["fn"]:
                _refz_sync["fn"]()
            if fz and fz.get("ts"):
                d = _time_mod.strftime("%d.%m.%Y", _time_mod.localtime(fz["ts"]))
                if fz.get("plan_snapshot"):
                    # Nutzer-Spez Punkt 4: der Knopf sagt, was er tut.
                    # (emm1403, Nutzer 13.12.2026: "der name stimmt so
                    # nicht mehr weil wir jetzt zuerst einfrieren und dann
                    # kaufen" -> "Ja, so nennen") ohne "purchase": der Name
                    # stimmt, egal ob vor oder nach dem Einkauf eingefroren
                    # wird.
                    frozen_btn.setText(_txt("Plan frozen ")
                                       + d + _txt(" \u00b7 profit live"))
                else:
                    # Alt-Payload (nur Preise fest) ehrlich benennen.
                    frozen_btn.setText(_txt("Bought on {d} \u2013 prices frozen").format(d=d))
            else:
                # (emm1403) "... - then buy" (Nutzer: "dann sollte heisst
                # friere ein und kaufe jetzt, Materialpreise werden
                # gespeichert oder so etwas? ... es ist auch okey wenns
                # einfach gut ist").
                frozen_btn.setText(_txt("Freeze plan \u2013 then buy"))
        _frozen_btn_text()
        _frozen_btn_style(bool(getattr(self, "_bd_frozen", None)))
        frozen_btn.setChecked(bool(getattr(self, "_bd_frozen", None)))
        frozen_btn.setToolTip(_txt(
            "Saves today's material prices as your purchase cost \u2013 buy "
            "right after freezing.") + "\n\n" + _txt(
            "ON: freezes the PLAN – recipe structure, buy/build "
              "decisions, quantities and run planner are fixed from "
              "now on (along with purchase prices, the job cost basis "
              "and the PURCHASING stock as of NOW). That way you can "
              "work on the run planner for days without it "
              "recalculating behind your back. PROGRESS is ticked off "
              "automatically from your ESI jobs (runs delivered since "
              "freezing), and ONLY the sell price of the end product "
              "stays live – so weeks later you still see the real "
              "profit against the purchase costs OF THAT TIME.\nOFF: "
              "back to live prices, live stock and a live plan."))
        ctrl.addWidget(frozen_btn)
        # Nutzer-Fall 91 Lowsec-Cormorants: der Einfrier-STAND kann Fern-
        # Bestände enthalten (max(eingefroren, live) hält sie fest, egal was
        # der neue Orts-Scope live zählt). Dieser Knopf setzt NUR den
        # Bestand des Einfrier-Stands auf den aktuellen Live-Stand (im
        # gewählten Scope) neu - Einkaufspreise/Jobkosten-Basis bleiben vom
        # Einfrier-Tag (einfaches Aus/Ein-Frieren würde die verfälschen).
        refz_btn = QPushButton(_txt("Reset frozen stock"))
        refz_btn.setIcon(icons.icon("package"))
        refz_btn.setMinimumHeight(34)
        # _secondary_btn_css wird ERST WEITER UNTEN definiert - hier bewusst
        # eine eigenständige Zuweisung statt einer Vorwärts-Referenz.
        refz_btn.setStyleSheet(
            f"QPushButton{{background:transparent; color:{theme.TEXT}; "
            f"border:1px solid {theme.BORDER}; border-radius:{theme.RAD}; "
            f"padding:6px 14px; font-size:13px;}}"
            f"QPushButton:hover{{border-color:{theme.CYAN}; color:{theme.CYAN};}}")
        refz_btn.setToolTip(
            _txt(
                "Sets ONLY the frozen STOCK to the current live state "
                  "(within the chosen stock scope) – prices and the job "
                  "cost basis stay from the day of freezing. This clears "
                  "out remote storage from the frozen state that the new "
                  "build-structure scope no longer counts.\nSave the "
                  "build plan afterwards so it survives a restart."))
        refz_btn.setVisible(False)

        def _rebase_frozen_stock():
            fz = getattr(self, "_bd_frozen", None)
            if not fz:
                return
            live = getattr(self, "_bd_live_stock", None)
            if live is None:
                # An den DIALOG haengen, nicht an die MainWindow - sonst
                # erscheint die Meldung hinter dem Bauplan-Fenster und es
                # sieht aus, als passiere nichts.
                QMessageBox.information(
                    dlg, _txt("Frozen stock"),
                    _txt('The live state is not there yet – please enable „Subtract assets“ first and wait for the fetch.'))
                return
            # VORSCHAU + Bestaetigung: der Eingriff kann den halben Plan auf
            # "muss gekauft werden" kippen (der Einfrier-Stand haelt ja die
            # Kaufmengen vom Einfrier-Tag fest). Vorher gab es nur einen
            # fluechtigen Tooltip - "es aendert sich nichts" war von "hat
            # nicht ausgeloest" nicht zu unterscheiden (Nutzer-Meldung).
            _diff = self._frozen_stock_rebase_diff(fz.get("stock") or {}, live)
            if not _diff["changed"]:
                QMessageBox.information(
                    dlg, _txt("Frozen stock"),
                    _txt("The frozen stock already matches the current live state "
                         "exactly \u2013 there is nothing to change.\n\n"
                         "(That is why nothing changes in the build plan either.)"))
                return
            try:
                _nm = store.cached_names([c[0] for c in _diff["changed"][:8]])
            except Exception:
                _nm = {}
            _lines = "\n".join(
                "  \u2022 " + _nm.get(c[0], f"#{c[0]}") + ": "
                + f"{c[1]:,}".replace(",", "'") + " \u2192 "
                + f"{c[2]:,}".replace(",", "'")
                for c in _diff["changed"][:8])
            if len(_diff["changed"]) > 8:
                _lines += "\n  " + _txt("\u2026 and {n} more").format(n=len(_diff['changed']) - 8)
            _ans = QMessageBox.question(
                dlg, _txt("Reset frozen stock"),
                _txt("{n} position(s) change ({down} less, {up} more, {gone} to 0):"
                     "\n\n{lines}\n\n"
                     "Purchase prices and job-cost basis stay from the freeze day.\n"
                     "Careful: whatever drops to 0 here is planned as TO BUY again "
                     "afterwards.").format(
                    n=len(_diff['changed']), down=_diff['down'], up=_diff['up'],
                    gone=_diff['gone'], lines=_lines),
                QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel)
            if _ans != QMessageBox.Yes:
                return
            fz["stock"] = {int(k): int(v) for k, v in live.items()}
            # Der Einfrier-Stand IST ab jetzt der Live-Stand - also die neue
            # "ESI-Seite". Nicht direkt in _bd_opts["stock"] schreiben, sonst
            # läuft der Klick an der Herkunfts-Auflösung vorbei: eine
            # eingefügte Bestandsliste wäre weg und _bd_stock_src zeigte eine
            # Herkunft, die es nicht mehr gibt (gleiche Fehlerklasse wie im
            # eingefrorenen job()-Pfad).
            self._bd_esi_stock_base = dict(fz["stock"])
            self._bd_virt_stock = {}
            self._recompute_bd_stock()
            _sp_rb = getattr(self, "_bd_sync_paste_panel", None)
            if _sp_rb is not None:
                _sp_rb(refill_box=False)
            rebuild()
            self._flash_tip(_txt(
                "Frozen stock set to NOW \u2013 {n} position(s) changed. "
                "Don't forget \u201eSave build plan\u201c!").format(
                n=len(_diff['changed'])))
            # Zusaetzlich in die Bestandszeile schreiben: der Tooltip ist nach
            # 2 s weg, diese Zeile bleibt stehen.
            try:
                asset_age_lbl.setText(_txt(
                    "Frozen stock reset on {when} \u2013 {n} position(s) changed "
                    "({down} less, {up} more, {gone} to 0). Prices still from the freeze "
                    "day. Don't forget: \u201eSave build plan\u201c."
                ).format(when=_time_mod.strftime("%d.%m. %H:%M", _time_mod.localtime()),
                         n=len(_diff['changed']), down=_diff['down'], up=_diff['up'],
                         gone=_diff['gone']))
                asset_age_lbl.setStyleSheet(
                    f"font-size:11px; color:{theme.AMBER}; font-weight:700;")
                # Das Label ist normalerweise versteckt (Kleingedrucktes im
                # Tooltip) - diese Rueckmeldung MUSS er sehen.
                asset_age_lbl.setVisible(True)
            except NameError:
                pass
        # HINWEIS: hier stand der Knopf „\U0001F4CB Bestand einfügen". Er ist
        # auf Nutzer-Vorgabe ERSATZLOS aus der Kopfleiste verschwunden - die
        # Leiste war „voll mit verwirrendem, unübersichtlichem Zeug". Die
        # Funktion wandert als festes Panel nach RECHTS in den Materialien-Tab
        # (dort war die halbe Breite leer, und dort sieht man die Lücke in der
        # Spalte „Besitze" auch tatsächlich). Bewusst NICHT verdoppelt: es gibt
        # genau EINEN Aufrufpunkt.
        refz_btn.clicked.connect(_rebase_frozen_stock)
        # refz_btn haengt NICHT mehr in der Kopfleiste (s. Werkzeuge-Menue
        # weiter unten). Die Sichtbarkeits-Steuerung wandert an den
        # MENUEEINTRAG - setVisible(True) auf einem parentlosen Widget waere
        # ein frei fliegendes Fenster.
        # Die restlichen drei Kopfzeilen-Knöpfe sind bewusst dezenter als "Neu
        # berechnen" - das ist der eine klare Haupt-Klick, die anderen sind
        # optionale Zusatzfunktionen, kein Grund, gleich stark ins Auge zu
        # fallen. Einheitlicher, ruhiger Stil statt drei verschiedener,
        # kräftiger Farbrahmen.
        _secondary_btn_css = (
            f"QPushButton{{border:1px solid {theme.BORDER}; border-radius:{theme.RAD}; "
            f"padding:6px 12px; color:{theme.MUTED}; font-size:13px; "
            f"background:transparent;}}"
            f"QPushButton:hover{{border-color:{theme.CYAN}; color:{theme.TEXT};}}")
        esi_all_btn = QPushButton(_txt("Load everything from ESI"))
        esi_all_btn.setIcon(icons.icon("satellite"))
        esi_all_btn.setMinimumHeight(34)
        esi_all_btn.setStyleSheet(_secondary_btn_css)
        esi_all_btn.setToolTip(
            _txt(
                "One click instead of four: fetches your real "
                  "blueprints (BPOs/BPCs) for the end product, "
                  "components and reactions AND reduces the invention "
                  "attempts needed – all at once, instead of hunting for "
                  "the individual buttons in each tab."))
        _lhub_lbl = QLabel(f"Hub: {self._active_hub_label()}")
        _lhub_lbl.setObjectName("Muted")
        _lhub_lbl.setToolTip(_txt(
            "The buy and sell hub is chosen at the top left of the "
              "tool and applies to all tabs. The structure icon "
              "marks your market structures. With \u201eLoad order-book "
              "prices into the plan\u201c (Tools) its real sell order book "
              "is used for the material costs."))
        self._register_tool_hub_label(_lhub_lbl)
        # NICHT in die Kopfleiste haengen (Nutzer: "das was da fix
        # reingeschrieben steht kann weg"). Der EINKAUFS-Hub wird oben links
        # im Tool gewaehlt und aendert sich hier nie - als dauerhafter Text
        # war er nur Ballast. Das Objekt bleibt registriert, damit die
        # Hub-Aktualisierung weiterlaeuft; es hat einen Parent und wird
        # dadurch nicht zum eigenen Fenster.
        _lhub_lbl.setParent(dlg)
        _lhub_lbl.setVisible(False)
        optimizer_btn = QPushButton(_txt("Optimal quantity"))
        optimizer_btn.setIcon(icons.icon("trend_up"))
        optimizer_btn.setToolTip(_txt(
            "Which quantity pays off most? Shows the profit curve over "
              "quantity, including market depth on the sell side."))
        optimizer_btn.setStyleSheet(_secondary_btn_css)
        optimizer_btn.clicked.connect(self.open_optimizer)
        ladder_btn = QPushButton(_txt("Order-book exact"))
        ladder_btn.setIcon(icons.icon("chart"))
        ladder_btn.setToolTip(_txt(
            "Replaces the flat price of the shopping list with real "
              "sell order book prices – shows how expensive thin markets "
              "really are (one live request per material)."))
        ladder_btn.setStyleSheet(_secondary_btn_css)
        ladder_btn.clicked.connect(self.open_ladder_check)
        # ---- Kopfleiste entruempelt (Nutzer: "die Uebersichtlichkeit im UI
        # Layout ist schrecklich"). Vorher standen SECHS gleich grosse Knoepfe
        # nebeneinander, ohne dass irgendetwas sagte, was man staendig braucht
        # und was einmal im Monat. Sichtbar bleiben jetzt nur die HAUPTAKTION
        # ("Neu berechnen") und der ZUSTAND (Einfrieren); alles Seltene liegt
        # hinter EINEM Menue.
        # BEWUSST so gebaut: alle Knopf-Objekte bleiben bestehen und behalten
        # ihre komplette Verdrahtung (Handler, enabled-Umschaltung waehrend
        # Ladevorgaengen). Sie werden nur nicht mehr in die Leiste gehaengt -
        # das Menue loest sie per click() aus. Der Umbau ist damit rein
        # visuell und kann an der Logik nichts kaputtmachen.
        from PySide6.QtWidgets import QMenu as _QMenu
        tools_btn = QPushButton(_txt("Tools"))
        tools_btn.setIcon(icons.icon("menu"))
        tools_btn.setMinimumHeight(34)
        tools_btn.setStyleSheet(_secondary_btn_css)
        tools_btn.setToolTip(_txt(
            "Less frequently used actions: load ESI data, quantity "
              "optimiser, order-book-accurate prices – and for frozen "
              "plans „reset frozen stock“."))
        _tools_menu = _QMenu(tools_btn)
        # QMenu zeigt Tooltips per Default GAR NICHT - ein ausgegrauter
        # Eintrag stand deshalb voellig unerklaert da (Nutzer-Meldung
        # "kann ich gar nicht mehr anklicken"). Zusaetzlich steht der Grund
        # ab jetzt im Eintragstext selbst, damit man ihn ohne Hovern sieht.
        _tools_menu.setToolTipsVisible(True)
        # SYMBOLE STATT EMOJI (Nutzer, Sitzung 8): eigenes Strich-Set aus
        # icons.py - nimmt den ruhigen Stahlton an, hellt beim Hovern auf
        # und passt zur Typografie (Emoji brachten fremde Farben und
        # Groessen mit). Der Text traegt KEIN Symbol mehr, das Icon sitzt
        # links davon, wo Qt es erwartet.
        _refz_act = _tools_menu.addAction(
            icons.icon("package"), _txt("Reset frozen stock"))
        _esi_act = _tools_menu.addAction(
            icons.icon("satellite"), _txt("Load everything from ESI"))
        _tools_menu.addSeparator()
        _opt_act = _tools_menu.addAction(
            icons.icon("trend_up"), _txt("Optimal quantity"))
        # MENGEN-VORSCHLAG AUS DEM HANDELSVOLUMEN (emm987).
        _sugg_act = _tools_menu.addAction(
            icons.icon("trend_up"), _txt("Suggested quantity \u2026"))
        _sugg_act.setToolTip(_txt(
            "Asks for your share of the daily trade volume (e.g. 25 % \u2013 or "
            "300 % to fill the market for three days) and sets the quantity "
            "of every end product accordingly, for the region of the sell "
            "hub. Buy and sell orders together: EVE does not report them "
            "separately."))
        _sugg_act.triggered.connect(lambda: self._bd_menge_vorschlagen())
        # FRACHTER AUFFUELLEN (emm1370, Nutzer 11.12.2026: "wahrscheinlich
        # unter Tools --> Fill up freighter").
        _fill_act = _tools_menu.addAction(
            icons.icon("package"), _txt("Fill up freighter"))
        _fill_act.setToolTip(_txt("Raises the end product quantities until the last freight trip of the shopping list is as full as possible \u2013 in whole blueprint copies, most profit per m\u00b3 first. Shows a preview; nothing changes until you apply."))
        _fill_act.triggered.connect(lambda: self._bd_frachter_fuellen())
        _lad_act = _tools_menu.addAction(
            icons.icon("chart"), _txt("Order-book exact"))
        # ORDERBUCH-PREISE IN DEN PLAN: STAND HIER ALS EIGENER EINTRAG
        # (emm840 raus). Nutzer 06.11.2026 zum Werkzeuge-Menue: "eniges
        # Davon braeuchte es meiner meinung nach nicht". Zwei Eintraege
        # fuer dieselbe Rechnung - einer zeigt sie ("Orderbuch-genau"),
        # einer uebernimmt sie blind. Wer Preise uebernimmt, will sie
        # vorher gesehen haben; der Vorgang sitzt jetzt als Knopf IM
        # Orderbuch-Fenster, direkt unter den Zahlen.
        # Die Funktion wird dem Fenster UNTEN angehaengt, wo sie definiert
        # ist (`self._bd_ladder_refresh`) - hier oben gibt es sie noch
        # nicht, das Menue entsteht frueher.
        _tools_menu.addSeparator()
        # NUTZER-VORFAELLE (Sitzung 8: Ferrofluid 290, Ferrogel 805, Hexite):
        # der eingefrorene Plan haelt am Einfrier-Bestand fest (max-Merge,
        # bewusst) und ist blind fuer real verschwundenen Bestand. Diese
        # Vorschau sagt VORHER, was beim Abarbeiten der restlichen Runs
        # fehlen wird - statt es am Reaktor zu merken.
        # "FEHLBEDARF PRUEFEN" STAND HIER (emm840 raus): der Eintrag zeigte
        # nur an, was "Fehlendes nachkaufen" gleich danach bucht - und die
        # Zahlen stehen ohnehin rot in der Materialzeile der Einkaufsliste
        # und als Banner darueber. Vier Wege fuer eine Information waren
        # drei zu viel. "Fehlendes nachkaufen" legt sie jetzt selbst vor,
        # bevor es etwas tut.
        # NACHKAUFEN NUR AUF KLICK (Nutzer-Wunsch Sitzung 12: "gekauft ist
        # gekauft" - die Einkaufsliste darf nicht von selbst wachsen).
        # Dieser Eintrag nimmt AUSSCHLIESSLICH echte Verluste auf: Material,
        # das schon einmal gedeckt WAR und jetzt fehlt. Der gewoehnliche
        # Rest-Bedarf kommt hier nie hinein.
        _nach_act = _tools_menu.addAction(
            icons.icon("cart"), _txt("Check missing materials"))
        _nach_act.setToolTip(_txt(
            "Shows what is missing and offers to buy it back: material that "
            "was already covered and is gone now. The ordinary remaining "
            "demand is listed too, but never bought automatically "
            "(\u201ebought is bought\u201c)."))
        _nach_act.triggered.connect(self._buy_missing_again)
        # CONTRACT-PREISE (Nutzer, Sitzung 9): Capitals haben in Jita
        # praktisch keine echten Sell-Orders - der Verkaufswert kommt dann
        # sinnvoll nur aus oeffentlichen Contracts. Der Eintrag nimmt den
        # gespeicherten New-Eden-Stand des Scanners; fehlt das Item darin,
        # wird GEZIELT NUR dieses Item frisch gescannt.
        _ct_act = _tools_menu.addAction(
            _txt("Load contract prices (New Eden)"))
        _ct_act.triggered.connect(
            lambda *_a, _tid=type_id: self._bd_load_contract_prices_for(_tid))
        # MULTIPLAN-VORSCHLAG (Nutzer 30.09.2026): passende Endprodukte aus
        # deinen Blaupausen, die die Marge nicht senken.
        _vor_act = _tools_menu.addAction(icons.icon("package"),
                                         _txt("Suggest end products for this plan"))
        _vor_act.setToolTip(_txt(
            "Profitable end products of the same tech level from your blueprints "
            "whose margin is at least that of this plan \u2013 sorted by shared "
            "materials. Right-click adds them to this plan."))
        _vor_act.triggered.connect(lambda *_a: self._multi_vorschlag_fenster())
        # "SKILLS" (emm1068, Nutzer 27.11.2026: "unter Tools Dropdown ein
        # button Skills - alle noetigen skills fuer diesen Bauplan
        # aufgelistet und daneben alle charaktere").
        _skl_act = _tools_menu.addAction(icons.icon("target"), _txt("Skills"))
        _skl_act.setToolTip(_txt(
            "All skills a character needs to start the jobs of this build "
            "plan, with the level of every character \u2013 red where a "
            "character is still at level 0."))
        _skl_act.triggered.connect(lambda *_a: self._plan_skills_fenster())
        _tool_pairs = ((_refz_act, refz_btn), (_esi_act, esi_all_btn),
                       (_opt_act, optimizer_btn), (_lad_act, ladder_btn))
        for _a, _b in _tool_pairs:
            _a.setToolTip(_b.toolTip())
            _a.triggered.connect(_b.click)

        def _sync_tools_menu():
            """Menueeintraege an den Zustand der (unsichtbaren) Knoepfe
            angleichen - inkl. der enabled-Umschaltung waehrend laufender
            ESI-Abrufe."""
            for _sa, _sb in _tool_pairs:
                _sa.setEnabled(_sb.isEnabled())
            _frozen_now = bool(getattr(self, "_bd_frozen", None))
            # "Einfrier-Bestand neu setzen" gibt es nur bei eingefrorenen
            # Plaenen (vorher steuerte das die Knopf-Sichtbarkeit).
            _refz_act.setVisible(_frozen_now)
            # Nutzer-Meldung "es passiert nichts": beide Eintraege konnten
            # stumm abbrechen (Orderbuch-genau verweigert bei eingefrorenen
            # Preisen, Rebase braucht einen geladenen Live-Stand) - die
            # Begruendung kam nur als fluechtiger Tooltip am Cursor. Jetzt
            # wird der Eintrag SICHTBAR gesperrt und sagt im Tooltip, warum.
            _lad_act.setEnabled(not _frozen_now)
            _lad_act.setText(_txt("Order-book exact")
                             + (_txt("  \u2013 not with frozen prices")
                                if _frozen_now else ""))
            _lad_act.setToolTip(
                _txt("Not possible while the prices are frozen \u2013 the tool fetches LIVE order-book prices and would replace the pinned purchase prices. Unfreeze first (button \u201ePlan frozen \u2026\u201c at the top).")
                if _frozen_now else ladder_btn.toolTip())
            _has_live = getattr(self, "_bd_live_stock", None) is not None
            _refz_act.setEnabled(_has_live)
            _refz_act.setText(_txt("Reset frozen stock")
                              + ("" if _has_live
                                 else _txt("  \u2013 load assets first")))
            _refz_act.setToolTip(
                refz_btn.toolTip() if _has_live else
                _txt('The live state is not there yet – please enable „Subtract assets“ first and wait for the fetch.'))
            # CONTRACT-PREISE GIBT ES JE ITEM, NICHT JE BUENDEL (Pruefung
            # der Werkzeuge 26.09.2026): der Eintrag haette die Buendel-ID
            # (-1) in die New-Eden-Contract-Suche geschickt - minutenlang
            # nach einem Typ gesucht, den es nicht gibt, und dann "kein
            # Contract gefunden". Sichtbar gesperrt, mit Grund.
            _ist_b = (type_id == industry.BUENDEL_ID)
            _ct_act.setEnabled(not _ist_b)
            _ct_act.setText(_txt("Load contract prices (New Eden)")
                            + (_txt("  \u2013 not for bundles") if _ist_b else ""))
            _ct_act.setToolTip(_txt(
                "A bundle sells its end products one by one at their own hub "
                "prices; a contract price per end product is not supported "
                "yet. Open the single build plan of that product for it.")
                if _ist_b else "")
            # NUR BEI CAPITALS ZEIGEN (emm840). Nutzer 06.11.2026: "Load
            # Contract prices,.. fuer was? --> nur wenn Capital bauen". Er
            # hat recht, und die Begruendung stand schon immer im Code:
            # Capitals haben in Jita praktisch keine echten Sell-Orders,
            # der Verkaufswert kommt dann nur aus oeffentlichen Contracts.
            # Fuer alles andere war der Eintrag toter Platz im Menue.
            # DIESELBE ERKENNUNG WIE UEBERALL SONST (_CAP_SHIP_HINTS ueber
            # capital_ship_products) - keine zweite Definition von "ist das
            # ein Capital", die auseinanderlaufen koennte (Regel 9).
            _ist_cap = False
            try:
                _rec_ct = getattr(self, "_bd_recipes", None)
                if _rec_ct is not None and not _ist_b:
                    _ist_cap = any(
                        int(_pid) == int(type_id)
                        for _pid, _bp, _gn
                        in industry.capital_ship_products(_rec_ct))
            except Exception:
                _ist_cap = False     # im Zweifel zeigen, nicht verstecken
                _ct_act.setVisible(True)
            else:
                _ct_act.setVisible(bool(_ist_cap))
        # (emm1482, Nutzer 18.12.2026: "unter tools-> Checklist, diesen knopf
        # entfernen, wir lassen die Checklist immer anzeigen") Der Eintrag
        # "Checklist" und das Kreuz an der Karte (emm1044) sind WEG - ohne
        # den Eintrag gaebe es vom Kreuz keinen Weg zurueck.
        # (emm1210, 03.12.2026) Der Eintrag "Material-Rundung: Ersparnis"
        # (emm1177) ist WEG - Nutzer: "ausserdem braucht es diesen button
        # nicht unter Tools". Er stuerzte ohnehin ab (Zahlenzelle ohne Wert).
        _tools_menu.aboutToShow.connect(_sync_tools_menu)
        _sync_tools_menu()
        # Fuer die b-Suite: Menue und Eintraege erreichbar (b114 prueft die
        # Werkzeuge am Buendel).
        self._bd_tools_menu = _tools_menu
        self._bd_tools_actions = {"refz": _refz_act, "esi": _esi_act,
                                  "opt": _opt_act, "ladder": _lad_act,
                                  "sugg": _sugg_act,
                                  "fill": _fill_act,         # emm1370
                                  # "ladder_plan" und "fehl" sind in emm840
                                  # entfallen (siehe oben). Die Schluessel
                                  # bleiben WEG statt auf None zu zeigen -
                                  # ein None hier haette jede Pruefung
                                  # stillschweigend durchgewunken.
                                  "nach": _nach_act,
                                  "contract": _ct_act, "vorschlag": _vor_act,
                                  "skills": _skl_act}
        # Holder-Muster wie gehabt: der Einfrier-Handler ruft _refz_sync["fn"],
        # egal wann er das erste Mal laeuft.
        _refz_sync["fn"] = _sync_tools_menu
        tools_btn.setMenu(_tools_menu)
        ctrl.addWidget(tools_btn)
        # "AUTO BUILD PLAN" (emm1061, Nutzer 27.11.2026: "einen button der
        # einfach Auto Build Plan heisst und alles perfekt einstellt ...
        # 2 optionen"). EIN Amber-Dropdown wie die Auto-Decryptoren: kein
        # Eintrag vorgewaehlt, eine Auswahl LOEST AUS (`_auto_bauplan`) und
        # springt zurueck. Charaktere fasst es nie an.
        from PySide6.QtGui import QPalette as _QPal1061
        _ap_cb = QComboBox()
        for _z1061, _t1061, _i1061, _tip1061 in (
                ("profit", _txt("Auto build plan: most profit"), "trophy", _txt(
                    "Sets the whole plan for the highest profit: compressed ore "
                    "on, unrefined reactions off, the production depth with the "
                    "most profit (every depth is calculated once), the most "
                    "profitable decryptor for every blueprint, invention jobs "
                    "spread over your science slots. Your characters, "
                    "quantities, structures and freight are not touched.")),
                ("zeit", _txt("Auto build plan: fastest that still pays"),
                 "clock", _txt(
                    "Sets the whole plan for the shortest build time that still "
                    "reaches your target margin (Settings): compressed ore on, "
                    "unrefined reactions off, the fastest production depth above "
                    "that margin, the decryptors that really build fastest, jobs spread "
                    "over your science slots. If no depth reaches the margin, "
                    "the most profitable one is taken. Your characters, "
                    "quantities, structures and freight are not touched.")),
                # DRITTES ZIEL (emm1507, Nutzer 21.12.2026: "ich kann nicht
                # alle 3 stunden oder so auch nicht in der Nacht aufstehen
                # und die schleifen neu starten ... deswegen ist hier der
                # schnellere weg wenn einfach moeglichst viele Runs auf den
                # T2Copys sind").
                ("runs", _txt("Auto build plan: most profit, fewest restarts"),
                 "blueprint", _txt(
                    "Like \u201emost profit\u201c, but for players who cannot restart jobs every few hours: every blueprint gets the decryptor that needs the FEWEST T2 copies for your quantity (usually the most runs per copy; where that saves no job, the cheapest one), so one job builds as many end products as possible. The production depth with the most profit is then picked WITH these decryptors. They lower the success chance \u2013 more invention attempts and datacores, so less profit than \u201emost profit\u201c; the result window shows how much. Your characters, quantities, structures and freight are not touched."))):
            _ap_cb.addItem(icons.icon(_i1061), _t1061, _z1061)
            _ap_cb.setItemData(_ap_cb.count() - 1, _tip1061, Qt.ToolTipRole)
        _ap_cb.setPlaceholderText(_txt("Auto build plan \u2026"))
        _ap_cb.setCurrentIndex(-1)
        _ap_cb.setMinimumHeight(34)
        _ap_cb.setToolTip(_txt(
            "Sets up the whole build plan in one go \u2013 production depth, "
            "reprocessing, decryptors and invention jobs. Pick the goal. "
            "Your characters are never changed."))
        _ap_cb.setStyleSheet(
            f"QComboBox{{color:{theme.AMBER}; font-weight:700; "
            f"padding:6px 34px 6px 12px; border-radius:{theme.RAD}; "
            f"border:1.5px solid {theme.AMBER};}}")
        _pal1061 = _ap_cb.palette()
        _pal1061.setColor(_QPal1061.PlaceholderText, QColor(theme.AMBER))
        _ap_cb.setPalette(_pal1061)
        # So breit wie der laengste Eintrag (emm1065): die Auswahl bleibt
        # im Dropdown stehen und stand sonst abgeschnitten da ("...: mo").
        _ap_cb.setSizeAdjustPolicy(QComboBox.AdjustToContents)
        try:
            _ap_cb.view().setMinimumWidth(max(
                _ap_cb.fontMetrics().horizontalAdvance(_ap_cb.itemText(_i1507))
                for _i1507 in range(_ap_cb.count())) + 90)
        except Exception:
            pass
        from .mw_basis import ohne_mausrad as _om1061
        _om1061(_ap_cb)
        _ap_cb.activated.connect(lambda _ix: self._auto_bauplan_waehlen(_ix))
        from .mw_basis import listen_tipps as _lt1062a
        _lt1062a(_ap_cb)
        from .mw_basis import dropdown_pfeil as _dp1071a
        _dp1071a(_ap_cb, theme.AMBER)               # als Dropdown erkennbar
        self._bd_auto_plan_cb = _ap_cb
        self._auto_wahl_zeigen()                    # gemerkte Auswahl (emm1065)
        ctrl.addWidget(_ap_cb)
        # (emm1362) "?" RECHTS NEBEN "AUTO BUILD PLAN" (Nutzer 11.12.2026):
        # der Rundgang durch das Bauplan-Fenster.
        self._bd_hilfe_btn = self._hilfe_knopf("buildplan")
        ctrl.addWidget(self._bd_hilfe_btn)
        # "+ ENDPRODUKT" (Nutzer-Entscheid 26.09.2026: "direkt aus einem
        # Bauplan ein Multibauplan erstellen"): haengt ein weiteres Ende an
        # den offenen Plan - ein Einzelplan wird dabei zum Buendel.
        # NAME (Nutzer 26.09.2026: "'Add end product' zeigt nicht direkt, um
        # was es geht - evtl. 'Add build plan'"): der Knopf haengt einen
        # weiteren Bauplan (Item oder gespeicherten Plan) an - so heisst er.
        ende_btn = QPushButton(" " + _txt("Add build plan"))
        ende_btn.setIcon(icons.icon("plus"))
        ende_btn.setMinimumHeight(34)
        # NORMALER STIL (Nutzer 30.09.2026: "den +Add-Buildplan-Button dafuer
        # nicht so fett und normal farben") - ERSETZT den Amber-Rahmen vom
        # 27.09.; Amber traegt jetzt "Freeze plan". Lage bleibt (Karte).
        ende_btn.setStyleSheet(_secondary_btn_css)
        ende_btn.setToolTip(_txt(
            "Add another build plan (an item or a saved plan) to this one \u2013 a "
            "single plan becomes a bundle, shared intermediates are built once. "
            "A saved plan that is frozen, reserved or completed stays as it is "
            "\u2013 the addition goes into a new copy."))
        ende_btn.clicked.connect(lambda _c=False: self._multi_ende_hinzufuegen_offen())
        # LAGE (Nutzer 26.09.2026: "lieber dort, wo die Endprodukte auch
        # aufgelistet sind - direkt unter 'Bundle', in der Endprodukt-Box"):
        # beim Buendel steht der Knopf in der Kopfzeile der Karte
        # "Endprodukte" (_multi_enden_karte holt ihn sich). SEIT 27.09.2026
        # AUCH BEIM EINZELPLAN dort (Nutzer: "an derselben Position"): eine
        # schmale Karte "End product of this plan" mit demselben Kopf -
        # nicht mehr in der Leiste oben.
        self._bd_ende_btn = ende_btn         # b-Suite drueckt ihn
        # CONTRACT-PREISE SICHTBAR STATT IM MENUE (Nutzer, 15.09.2026: "der
        # Load-Contract-Prices-Knopf soll ersichtlicher werden, nicht
        # versteckt in Dropdowns"). Er erscheint GENAU DANN, wenn es keinen
        # Verkaufspreis gibt - der Capital-Fall - und blinkt dann wie der
        # Markt-Scan-Knopf. Sonst bleibt die Leiste ruhig; ein Knopf, der
        # immer da ist, faellt nicht mehr auf.
        # DER MENUEEINTRAG BLEIBT zusaetzlich bestehen: wer den Preis auch
        # ohne Not neu laden will, findet ihn dort wie bisher.
        ct_btn = QPushButton(_txt("Load contract prices"))
        ct_btn.setIcon(icons.icon("satellite"))
        ct_btn.setMinimumHeight(34)
        # 2 PX RAHMEN SCHON IM RUHEZUSTAND - sonst waechst der Knopf beim
        # Blinken um ein Pixel und schiebt die ganze Leiste (derselbe
        # Nutzer-Befund wie beim Markt-Scan-Knopf, Sitzung 20).
        _ct_btn_css = (
            f"QPushButton{{border:2px solid {theme.BORDER}; border-radius:{theme.RAD}; "
            f"padding:6px 12px; color:{theme.MUTED}; font-size:13px; "
            f"background:transparent;}}"
            # NUR DIE FARBE, nicht die ganze Rahmenregel: die Staerke bleibt
            # bei 2 px (sonst springt die Breite beim Hovern), und aa78 haelt
            # cyane Panel-Rahmen aus dem Bauplan heraus.
            f"QPushButton:hover{{border-color:{theme.CYAN}; color:{theme.TEXT};}}")
        ct_btn.setStyleSheet(_ct_btn_css)
        ct_btn._ct_css = _ct_btn_css
        ct_btn.setToolTip(_txt(
            "There is no market price for this item \u2013 capitals are hardly "
            "ever sold through sell orders. This takes the median of the "
            "public New Eden contracts. The saved scan is used first; only "
            "an item that is missing from it is fetched fresh."))
        ct_btn.setVisible(False)
        ct_btn.clicked.connect(
            lambda *_a, _tid=type_id: self._bd_load_contract_prices_for(_tid))
        self._bd_ct_btn = ct_btn
        ctrl.addWidget(ct_btn)
        # VERKAUFSCHARAKTER: bestimmt Sales Tax + Broker Fee (Accounting /
        # Broker Relations + Standings). Vorher galt EIN globaler Wert fuer
        # alle Plaene, und man sah nicht, von welchem Charakter er stammt.
        # VERKAUFS-HUB: bestimmt Broker Fee (Standings je Hub) und den
        # Verkaufspreis des Endprodukts. Der EINKAUF bleibt am gescannten Hub -
        # gekauft wird ja dort, wo der Markt-Scan herkommt.
        # KOPFZEILE ENTLASTEN (Nutzer: "damit es wenns standard zugeklappt ist
        # nicht so ueberladen wirkt"): Verkaufsort, Verkaufscharakter, Fracht
        # und Zusatzkosten wandern in den ausklappbaren Details-Bereich. Sie
        # werden hier wie bisher GEBAUT (die ganze Logik daran bleibt
        # unveraendert), aber gesammelt statt sofort in die Kopfzeile gehaengt
        # - der Details-Bereich entsteht erst weiter unten.
        _moved_ctrl = []
        _hlbl = QLabel(_txt("Sell in:")); _hlbl.setStyleSheet(f"color:{theme.MUTED};")
        _moved_ctrl.append(_hlbl)
        sellhub_cb = QComboBox()
        tippen_ohne_stern(sellhub_cb)               # emm1127
        sellhub_cb.setMinimumWidth(130); sellhub_cb.setMaximumWidth(210)
        for _lbl, _key in self._sell_hub_choices(self._market_structures()):
            sellhub_cb.addItem(_lbl, _key)
        _wanthub = getattr(self, "_bd_sell_hub", None) or "jita"
        # emm1212: nicht findData - das findet ein ("struct", id) nie.
        _hix = combo_index_von(sellhub_cb, _wanthub)
        sellhub_cb.setCurrentIndex(_hix if _hix >= 0 else 0)
        sellhub_cb.setToolTip(_txt(
            "WHERE do you sell the end product? That changes two "
              "things:\n• the BROKER FEE (depends on your standings "
              "towards the station owner – different per hub)\n• the "
              "SELL PRICE (looked up there for this one item, no full "
              "market scan needed)\nPURCHASING stays at the scanned "
              "hub – you buy where the market scan comes from.\nIn "
              "player structures the owner sets the broker fee "
              "themselves; ESI does not report it – the global value "
              "applies there."))
        self._bd_sell_hub = sellhub_cb.currentData()

        def _pick_sell_hub(_i=0):
            self._bd_sell_hub = sellhub_cb.currentData()
            self._hub_sell_leeren()             # neu holen (emm1589)
            _fn = getattr(self, "_bd_full_rebuild", None)
            if _fn is not None:
                _fn()
            self._hub_wahl_sichern()            # emm1131
            self._fetch_hub_sell_price(type_id)
        sellhub_cb.currentIndexChanged.connect(_pick_sell_hub)
        # (emm1305) BEIM OEFFNEN: der Preis am gemerkten Verkaufsort wird
        # geholt, sobald das Fenster steht (nur wenn der Ort ein anderer als
        # der gescannte Hub ist) - s. `_verkaufspreis_nachladen`. Ueber ein
        # Lambda (spaete Bindung), nach dem Aufbau des Fensters.
        QTimer.singleShot(0, lambda _d=dlg, _t=type_id:
                          self._verkaufspreis_nachladen(_d, _t))
        # GEBUEHR DER STRUKTUR (emm1006): zwei Felder DIREKT NEBEN dem
        # "Sell in"-Dropdown, in DERSELBEN Zeile (eigene Zeilen drueckten den
        # Details-Bereich auf seinem Schirm zusammen - im Bild gesehen).
        # Nur bei einer Spielerstruktur SICHTBAR; "\u2013" = nichts
        # eingetragen (dann gilt der Wert des Verkaufscharakters wie bisher).
        # Gemerkt je STRUKTUR, nicht je Plan - die Gebuehr gehoert dem Ort.
        # TIPPFELDER, GERECHNET WIRD ERST BEI ENTER (emm1012, Nutzer
        # 23.11.2026: "ich kann bei der broker und SCC eingabe nichts mit
        # Tastatur eingeben und wenn ich die pfeile benutze, dann berechnet
        # der Bauplan mit jedem mausklick alles neu ... ich will eingeben und
        # dann bei Enter solls rechnen nicht vorher"). Der erste Entwurf
        # waren Drehfelder mit Sondertext - darin liess sich nicht tippen.
        from PySide6.QtWidgets import QLineEdit as _LE1006
        from .mw_helpers import prozent_lesen as _pl1006
        _tip1006 = _txt(
            "Only for player structures: the owner sets the broker fee and "
            "the game does not report it. Read it in the game\u2019s sell "
            "window of that structure (duration NOT \u201eImmediate\u201c), type "
            "it in and press Enter \u2013 it is remembered for this structure. "
            "The fixed SCC surcharge is added by itself. Empty = not set: "
            "the fee of your sell character applies. NPC hubs are "
            "calculated from skills and standings.") + "\n" + _txt(
            "If the field shows \u201eauto\u201c, Eve MoMa has read the fee "
            "from your own wallet (broker fee bookings of orders you placed "
            "in this structure) \u2013 you only need to type a value if it "
            "is wrong.")

        def _feld1006(platzhalter):
            le = _LE1006()
            le.setPlaceholderText(platzhalter)
            le.setMinimumWidth(64); le.setMaximumWidth(84)
            le.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            le.setToolTip(_tip1006)
            return le
        brk1006 = _feld1006("%")
        _bl1006 = QLabel(_txt("Broker") + " %:")
        _bl1006.setStyleSheet(f"color:{theme.MUTED};")
        # SCC: FESTER WERT, nur noch ANGEZEIGT (emm1013) - kein Feld.
        _sl1006 = QLabel(_txt("+ SCC {pct} %").format(
            pct=f"{config.SCC_ZUSCHLAG_STRUKTUR_PCT:g}"))
        _sl1006.setStyleSheet(f"color:{theme.MUTED};")
        _sl1006.setToolTip(_tip1006)

        def _sf_struktur1006():
            _k = getattr(self, "_bd_sell_hub", None)
            if isinstance(_k, (tuple, list)) and len(_k) == 2 and _k[0] == "struct":
                return str(int(_k[1]))
            return None

        def _sf_laden1006():
            _sid = _sf_struktur1006()
            _e = ((self.settings.get("struct_fees") or {}).get(_sid) or {}) if _sid else {}
            brk1006.setEnabled(bool(_sid))
            for _w1013 in (brk1006, _bl1006, _sl1006):
                _w1013.setVisible(bool(_sid))
            _v = _e.get("broker")
            brk1006.setText(f"{float(_v):.2f}" if _v is not None else "")
            # (emm1324) LEER = AUTOMATISCH: steht nichts im Feld, gilt der
            # aus den eigenen Wallet-Buchungen abgeleitete Wert - er steht
            # als Platzhalter da (Regel 7: keine versteckte Zahl rechnet).
            _a1324 = ((self.settings.get("struct_fees_auto") or {}).get(_sid)
                      or {}) if _sid else {}
            brk1006.setPlaceholderText(
                _txt("{pct} auto").format(pct=f"{float(_a1324['broker']):.2f}")
                if _a1324.get("broker") is not None else "%")

        def _sf_uebernehmen1006():
            """ENTER (oder Feld verlassen): lesen, merken, EINMAL rechnen -
            und nur, wenn sich wirklich etwas geaendert hat."""
            _sid = _sf_struktur1006()
            if not _sid:
                return
            _alle = dict(self.settings.get("struct_fees") or {})
            _e = {}
            _b = _pl1006(brk1006.text())
            if _b is not None:
                _e["broker"] = _b
            if (_alle.get(_sid) or {}) == _e:
                _sf_laden1006()               # nur die Schreibweise glaetten
                return
            if _e:
                _alle[_sid] = _e
            else:
                _alle.pop(_sid, None)
            self.settings["struct_fees"] = _alle
            config.save_settings_async(self.settings)
            _sf_laden1006()
            _fn = getattr(self, "_bd_full_rebuild", None)
            if _fn is not None:
                _fn()
        brk1006.editingFinished.connect(lambda: _sf_uebernehmen1006())
        sellhub_cb.currentIndexChanged.connect(lambda _i=0: _sf_laden1006())
        _zeile1006 = QWidget()
        _zl1006 = QHBoxLayout(_zeile1006)
        _zl1006.setContentsMargins(0, 0, 0, 0); _zl1006.setSpacing(6)
        _zl1006.addWidget(sellhub_cb, 1)
        _zl1006.addWidget(_bl1006)
        _zl1006.addWidget(brk1006)
        _zl1006.addWidget(_sl1006)
        _sf_laden1006()
        _moved_ctrl.append(_zeile1006)
        self._bd_struct_fee_w = (brk1006, _sl1006, _sf_laden1006)   # b-Suite
        # (Das Prozent-Feld fuer "Suggested quantity" stand kurz hier in den
        # Details (emm987) - seit emm990 fragt das Werkzeug beim Klick:
        # Nutzer "die eingabemoeglichkeit haette ich lieber direkt unter
        # tools".)
        # emm619: MULTI-HUB-EINKAUF PRO BAUPLAN (OFFENE_PUNKTE.md Punkt B).
        # Zwei optionale Kauf-Hubs zusaetzlich zum gescannten Hub - leer =
        # Standardverhalten (nur am gescannten Hub einkaufen). Gesetzt, wird
        # fuer jedes Material der jeweils guenstigere der gewaehlten Hubs
        # (inkl. hub-eigener Fracht) verwendet, s. _bd_split_kauf().
        # emm722: die Kauf-Hub-Widgets sitzen NICHT mehr im "Details"-
        # Block (dort fand sie niemand, Nutzer: "button ist noch nicht im
        # Bauplan") - sie wandern in die eigene Seitenleisten-Karte
        # "Einkaufs-Hubs (dieser Bauplan)", s. unten (_buyhub_ctrl).
        _buyhub_ctrl = []
        _bhlbl = QLabel(_txt("Buy from:")); _bhlbl.setStyleSheet(f"color:{theme.MUTED};")
        _buyhub_ctrl.append(_bhlbl)
        buyhub_a_cb = QComboBox()
        tippen_ohne_stern(buyhub_a_cb)               # emm1127
        # Kein 210-px-Deckel mehr (emm722, Nutzer: "dropdfown sehr schnmall
        # teilweise kann man Hubname nicht lesen") - der stammte aus der
        # engen "Details"-Spalte (emm619); in der Karte darf der Name Platz
        # haben, die aufgeklappte Liste wird unten extra verbreitert.
        buyhub_a_cb.setMinimumWidth(170)
        buyhub_a_cb.addItem(_txt("(scanned hub only)"), None)
        for _lbl, _key in self._sell_hub_choices(self._market_structures()):
            buyhub_a_cb.addItem(_lbl, _key)
        _wantbuya = getattr(self, "_bd_buy_hub_a", None)
        _baix = (combo_index_von(buyhub_a_cb, _wantbuya)        # emm1212
                 if _wantbuya else 0)
        buyhub_a_cb.setCurrentIndex(_baix if _baix >= 0 else 0)
        buyhub_a_cb.setToolTip(_txt(
            "Additional hub A for purchasing materials for THIS plan. Empty "
            "= buy everything at the scanned hub, as before. Set it to split "
            "the shopping list between two hubs - for each material, the "
            "cheaper of the chosen hubs (including that hub's own freight "
            "cost) is used."))
        self._bd_buy_hub_a = buyhub_a_cb.currentData()

        def _pick_buy_hub_a(_i=0):
            self._bd_buy_hub_a = buyhub_a_cb.currentData()
            _fn = getattr(self, "_bd_full_rebuild", None)
            if _fn is not None:
                _fn()
            self._hub_wahl_sichern()            # emm1131
        buyhub_a_cb.currentIndexChanged.connect(_pick_buy_hub_a)
        _buyhub_ctrl.append(buyhub_a_cb)

        _bhlbl2 = QLabel(_txt("+ optional:")); _bhlbl2.setStyleSheet(f"color:{theme.MUTED};")
        _buyhub_ctrl.append(_bhlbl2)
        buyhub_b_cb = QComboBox()
        tippen_ohne_stern(buyhub_b_cb)               # emm1127
        buyhub_b_cb.setMinimumWidth(170)   # s. buyhub_a_cb (kein Deckel)
        buyhub_b_cb.addItem(_txt("(none)"), None)
        for _lbl, _key in self._sell_hub_choices(self._market_structures()):
            buyhub_b_cb.addItem(_lbl, _key)
        _wantbuyb = getattr(self, "_bd_buy_hub_b", None)
        _bbix = (combo_index_von(buyhub_b_cb, _wantbuyb)        # emm1212
                 if _wantbuyb else 0)
        buyhub_b_cb.setCurrentIndex(_bbix if _bbix >= 0 else 0)
        buyhub_b_cb.setToolTip(_txt(
            "Second additional hub B, only counts while \u201eActivate Multi-Hub\u201c is on."))
        self._bd_buy_hub_b = buyhub_b_cb.currentData()

        def _pick_buy_hub_b(_i=0):
            self._bd_buy_hub_b = buyhub_b_cb.currentData()
            _fn = getattr(self, "_bd_full_rebuild", None)
            if _fn is not None:
                _fn()
            self._hub_wahl_sichern()            # emm1131
        buyhub_b_cb.currentIndexChanged.connect(_pick_buy_hub_b)
        _buyhub_ctrl.append(buyhub_b_cb)
        # emm722: DRITTER Kauf-Hub (Nutzer 25.10.2026: "und lass 3 Hubs
        # auswaehlbar machen. Jeder hub muss aber seine eigenen
        # Frachtkosten im griff haben ... spannend wirds wenn 1 Hub keine
        # Frachtkosten hat"). Genau dieselbe Mechanik wie B - die
        # zusammengelegte Leiter (multihub_leiter) traegt beliebig viele
        # Hubs, der Landepreis-Vergleich inkl. hub-eigener Fracht regelt
        # die Abwaegung von selbst (ein Hub ohne Fracht tritt mit dem
        # rohen Orderpreis an).
        _bhlbl3 = QLabel(_txt("+ optional:"))
        _bhlbl3.setStyleSheet(f"color:{theme.MUTED};")
        _buyhub_ctrl.append(_bhlbl3)
        buyhub_c_cb = QComboBox()
        tippen_ohne_stern(buyhub_c_cb)               # emm1127
        buyhub_c_cb.setMinimumWidth(170)   # s. buyhub_a_cb (kein Deckel)
        buyhub_c_cb.addItem(_txt("(none)"), None)
        for _lbl, _key in self._sell_hub_choices(self._market_structures()):
            buyhub_c_cb.addItem(_lbl, _key)
        _wantbuyc = getattr(self, "_bd_buy_hub_c", None)
        _bcix = (combo_index_von(buyhub_c_cb, _wantbuyc)        # emm1212
                 if _wantbuyc else 0)
        buyhub_c_cb.setCurrentIndex(_bcix if _bcix >= 0 else 0)
        buyhub_c_cb.setToolTip(_txt(
            "Third additional hub C, only counts while \u201eActivate Multi-Hub\u201c is on."))
        self._bd_buy_hub_c = buyhub_c_cb.currentData()

        def _pick_buy_hub_c(_i=0):
            self._bd_buy_hub_c = buyhub_c_cb.currentData()
            _fn = getattr(self, "_bd_full_rebuild", None)
            if _fn is not None:
                _fn()
            self._hub_wahl_sichern()            # emm1131
        buyhub_c_cb.currentIndexChanged.connect(_pick_buy_hub_c)
        _buyhub_ctrl.append(buyhub_c_cb)
        _cf = self.settings.get("char_fees") or {}
        if True:
            # IMMER anzeigen, auch ohne geladene Charakterdaten - sonst ist
            # das Feld unsichtbar und niemand ahnt, dass es existiert
            # (Nutzer: "wo ist das?"). Ohne Daten steht drin, wie man sie holt.
            _sclbl = QLabel(_txt("via:")); _sclbl.setStyleSheet(f"color:{theme.MUTED};")
            _moved_ctrl.append(_sclbl)
            sellchar_cb = QComboBox()
            sellchar_cb.setMinimumWidth(130); sellchar_cb.setMaximumWidth(210)

            def _fill_sellchar():
                """Liste aus den AKTUELLEN Settings aufbauen. Als Funktion,
                weil der Nutzer die Skills typischerweise erst holt, WENN der
                Bauplan schon offen ist - vorher war die Liste dann dauerhaft
                leer und nur Schliessen/Neu-Oeffnen half."""
                _now = self.settings.get("char_fees") or {}
                _keep = sellchar_cb.currentData()
                sellchar_cb.blockSignals(True)
                sellchar_cb.clear()
                _bc = self._best_sell_char(_now)
                sellchar_cb.addItem(
                    _txt("\u2014 global \u2014") if _now
                    else _txt("\u2014 global \u2014 (skills not loaded)"), None)
                sellchar_cb.setStyleSheet(
                    "" if _now else
                    f"QComboBox{{border:1px solid {theme.AMBER}; "
                    f"color:{theme.AMBER};}}")
                for _cid, _d in sorted(
                        _now.items(),
                        key=lambda kv: float(kv[1].get("combined", 99))):
                    sellchar_cb.addItem(
                        f"{_d.get('name', _cid)}  "
                        f"{float(_d.get('combined', 0)):.2f} %"
                        + ("  \u2b50" if int(_cid) == (_bc or -1) else ""),
                        int(_cid))
                _w = _keep if _keep is not None else getattr(
                    self, "_bd_sell_char", None)
                if _w is None:
                    _w = _bc
                _i = sellchar_cb.findData(_w)
                sellchar_cb.setCurrentIndex(_i if _i >= 0 else 0)
                sellchar_cb.blockSignals(False)
                self._bd_sell_char = sellchar_cb.currentData()
                # Warnzeile mitziehen (emm567) - beim ersten Aufruf gibt es
                # sie noch nicht, sie entsteht weiter unten im Aufbau.
                _gw = getattr(self, "_bd_gebuehr_lbl", None)
                if _gw is not None:
                    try:
                        _gw.setText(self.bd_gebuehren_hinweis(self.settings))
                        _gw.setVisible(bool(_gw.text()))
                    except RuntimeError:
                        self._bd_gebuehr_lbl = None    # Dialog zu
            _fill_sellchar()
            self._bd_refill_sellchar = _fill_sellchar
            sellchar_cb.setToolTip(_txt(
                "Who sells the final product? Determines sales tax and broker fee "
                "\u2013 with thin margins the biggest lever of all.\n\u2b50 = lowest "
                "total fee, preset for NEW build plans.\n\u201e\u2014 global \u2014\u201c "
                "takes the values from the settings (behaviour as before).\nThe "
                "choice is saved with the build plan and freezes with it \u2013 "
                "otherwise the target price is off later.\nFill the list: Settings "
                "\u2192 \u201e Find best character automatically\u201c.")
                + ("" if _cf else _txt(
                   "\n\n\u26a0 NO character data loaded yet \u2013 the global fee rate "
                   "from the settings applies. Click \u201e Find best character "
                   "automatically\u201c once, then all characters with their total fee "
                   "appear here.")))

            def _pick_sell_char(_i=0):
                self._bd_sell_char = sellchar_cb.currentData()
                _fn = getattr(self, "_bd_full_rebuild", None)
                if _fn is not None:
                    _fn()
            sellchar_cb.currentIndexChanged.connect(_pick_sell_char)
            # FEHLTE: das Dropdown wurde erzeugt und verdrahtet, aber nie ins
            # Layout gehaengt - sichtbar war nur die Beschriftung "durch:".
            _moved_ctrl.append(sellchar_cb)
            self._bd_sell_char = sellchar_cb.currentData()
        ctrl.addStretch()
        from PySide6.QtWidgets import QCheckBox as _QCheckBox
        asset_cb = _QCheckBox(_txt("Subtract assets"))
        asset_cb.setIcon(icons.icon("package"))
        asset_cb.setToolTip(_txt("Subtracts what already lies on your build "
                                 "structures per ESI."))
        # Nutzer-Wunsch (91 Cormorants im Lowsec-Nirgendwo zählten als
        # Bestand): der ORT des Bestands ist jetzt wählbar und sichtbar,
        # statt bei fehlender Struktur-Verknüpfung still auf "überall"
        # zurückzufallen.
        stock_scope_cb = QComboBox()
        # NEUE VOREINSTELLUNG (Nutzer, Sitzung 19). "Only build structures"
        # meint ALLE eingetragenen Bau-Strukturen - nicht die, in der DIESER
        # Plan baut. Solange alle im selben System standen, war das dasselbe.
        # Seit der Nutzer die Produktion auf eine NPC-Station umgestellt hat,
        # zaehlte weiter sein Material in A-DDGY mit, und der Plan meldete
        # "gedeckt", obwohl am Bauort nichts liegt. In EVE muss das Material
        # dort liegen, wo der Job laeuft.
        # STANDARD WIEDER "ONLY BUILD STRUCTURES" (Nutzer-Entscheid Sitzung
        # 20). "Nur wo dieser Plan baut" war seit Sitzung 19 Standard - fuer
        # den Simurgh-Fall (Struktur in einer anderen Region). Fuer den
        # ueblichen Fall - alle Strukturen in EINEM System, Datacores auf der
        # Refinery, Invention auf dem Raitaru - liess der Bereich Material
        # aussen vor, das erreichbar ist. Der Nutzer: "bei Only build
        # structures werden meine Materialien richtig getrackt." Der enge
        # Bereich bleibt waehlbar und sagt jetzt im Namen, wofuer er ist.
        stock_scope_cb.addItem(" " + _txt("Only build structures"), "structures")
        stock_scope_cb.addItem(" " + _txt(
            "Only this plan's structures (for structures in different regions)"),
            "plan")
        stock_scope_cb.addItem(" " + _txt("Everywhere (all locations)"), "all")
        # ALS BEDIENELEMENT ERKENNBAR (Sitzung 17, Nutzer: "man erkennt
        # nicht, dass es ein Button ist - evtl. mit blauem Kreis um den
        # Button herum, und beim Draufhalten bewegt er sich leicht").
        # Umgesetzt als deutlicher Rahmen in Cyan-Blau; beim Draufhalten
        # hellt er auf und der Rahmen wird kraeftiger. Ein echtes Verschieben
        # waere in Qt nur ueber Groessenaenderung machbar - das laesst die
        # Nachbarn springen, deshalb Farbe statt Bewegung.
        stock_scope_cb.setCursor(Qt.PointingHandCursor)
        stock_scope_cb.setStyleSheet(
            f"QComboBox{{border:2px solid {theme.BLUE}; border-radius:{theme.RAD}; "
            f"padding:4px 8px; background:{theme.PANEL2}; color:{theme.TEXT};}}"
            f"QComboBox:hover{{border-color:{theme.CYAN}; "
            f"background:{theme.PANEL};}}"
            f"QComboBox::drop-down{{border:none; width:18px;}}")
        stock_scope_cb.setToolTip(
            _txt(
                "WHERE stock counts:\nOnly build structures – items at all "
                "your linked build structures (default).\nOnly this plan's "
                "structures – only the structures this plan actually uses; "
                "for people whose structures sit in different regions, so "
                "material in the wrong region is not counted.\nEverywhere – "
                "all assets of all pool characters, wherever they are (when "
                "you pull everything together anyway)."))
        _ix_scope = stock_scope_cb.findData(
            self.settings.get("bau_stock_scope") or "structures")
        stock_scope_cb.setCurrentIndex(_ix_scope if _ix_scope >= 0 else 0)

        def _scope_changed(_i):
            self.settings["bau_stock_scope"] = stock_scope_cb.currentData()
            config.save_settings(self.settings)
            if asset_cb.isChecked():
                _toggle_assets(True)      # sofort mit neuem Scope neu laden
        stock_scope_cb.currentIndexChanged.connect(_scope_changed)
        # Alter der ESI-Bestandsdaten (CCP cacht /assets/ ~1 h - frisch
        # abgelieferte Reaktionen erscheinen entsprechend verspätet; das hier
        # macht sichtbar, WIE alt der Stand ist, statt still Falsches zu zeigen).
        asset_age_lbl = QLabel("")
        asset_age_lbl.setVisible(False)   # nur bei Reservierung/Warnung
        asset_age_lbl.setObjectName("Muted")
        asset_age_lbl.setStyleSheet("font-size:11px;")
        asset_age_lbl.setWordWrap(True)
        # asset_cb wird NICHT hier in die obere Leiste gehängt, sondern unten in die
        # rechte Spalte über „Meine Blueprints“ (einheitliches Aussehen).
        # fbtn/pbtn ("Kosten ignorieren \u2013 immer bauen"/"Lagerbestand immer verwenden") werden
        # HIER nur gebaut, aber NICHT mehr in die obere Kopfzeile gehängt - stehen
        # stattdessen als Checkboxen im "🔧 Bau-Strategie"-Panel weiter unten,
        # zusammen mit "Assets abziehen" (gehört inhaltlich zusammen: alle drei
        # entscheiden mit, was gebaut statt gekauft wird) - einheitlicher
        # Checkbox-Stil statt separater Buttons.
        on = bool(getattr(self, "_bd_force", False))
        # UMBENANNT (Nutzer-Frage "braucht es das noch?"): der Haken hiess
        # "Alles selbst bauen" und klang damit wie die Stufe "Alles selbst"
        # der Fertigungstiefe - er tut aber etwas ANDERES. Die Tiefe sagt,
        # WELCHE Kategorien du bauen KANNST; dieser Haken schaltet die
        # KOSTENOPTIMIERUNG ab und baut auch dann, wenn Kaufen guenstiger
        # waere. Beide zusammen sind sinnvoll, der Name war das Problem.
        fbtn = _QCheckBox(_txt("Ignore cost \u2013 always build"))
        fbtn.setIcon(icons.icon("hammer"))
        fbtn.setChecked(on)
        fbtn.setToolTip(_txt(
            "Builds everything that the manufacturing depth allows – "
              "EVEN when buying would be cheaper.\n\nDifference to the "
              "manufacturing depth: that decides WHICH categories you "
              "build yourself at all. This checkbox additionally "
              "switches off the cost comparison that otherwise decides "
              "per item."))
        _prefer_on = bool(getattr(self, "_bd_prefer_owned", False))
        # UMBENANNT (Nutzer, Sitzung 14). Der Haken hiess "Lagerbestand immer
        # verwenden" und beschrieb damit einen MATERIALFLUSS - er entscheidet
        # aber ueber das BAUEN. In `industry.production_plan` steht:
        #     _prefer_owned = opts["prefer_build_if_owned"] and
        #                     stock_used.get(tid, 0) > 0
        #     do_build = force or _prefer_owned or ...
        # Also: wo schon eigener Bestand eingesetzt wurde, wird das Item OHNE
        # Preisvergleich gebaut. Ob Bestand ueberhaupt VERWENDET wird, haengt
        # dagegen an "Assets abziehen" - nicht an diesem Haken.
        # BESTAND ZAEHLT ALS BEZAHLT (emm1198). Je Plan gespeichert, neuer
        # Plan immer aus (emm1199/1200).
        paid_cb = _QCheckBox(_txt("Stock counts as already paid"))
        paid_cb.setChecked(self._bestand_bezahlt())
        paid_cb.setToolTip(_txt(
            "On: material taken from your stock costs 0 in this plan - an "
            "earlier plan already paid for it. That includes datacores, "
            "decryptors and ore. Off: it is valued at what "
            "it would cost to replace (the cheaper of buying or building).\n\n"
            "Changes only the cost and profit shown. Quantities, the "
            "shopping list and build-or-buy stay the same. Saved with each "
            "build plan, new plans start with it off; frozen plans keep "
            "their numbers."))
        self._bd_paid_cb = paid_cb                        # fuer die b-Suite
        pbtn = _QCheckBox(_txt("Use what you have, even if buying "
                               "would be cheaper"))
        pbtn.setChecked(_prefer_on)
        pbtn.setToolTip(_txt(
            "Where stock of yours has already been used for an item, that "
              "item is BUILT without comparing prices - even if buying "
              "would be cheaper.\n\nThis does not decide WHETHER stock is "
              "used; that is what \u201eSubtract assets\u201c does."))

        def _pbtn_sperre():
            """`pbtn` grau schalten, wo er nachweislich nichts bewirkt.

            NUTZER (Sitzung 14): "komisch das man beides anhacken kann, das
            eine sollte das andere aushebeln" - und "wenn man das eine
            anhackt sollte das andere frei werden".

            ZWEI GRUENDE, beide aus dem Code:
            1. `do_build = force or _prefer_owned or ...` - steht `force`
               ("Kosten ignorieren") vorne, wird `_prefer_owned` NIE
               ausgewertet.
            2. `_prefer_owned` verlangt `stock_used.get(tid, 0) > 0`. Ohne
               "Assets abziehen" gibt es gar keinen Bestand, die Bedingung
               kann nie zutreffen.
            Ein Haken, der nichts bewirkt, aber bedienbar aussieht, ist
            dieselbe Fehlerklasse wie die Kaestchen an fertigen Runs.
            """
            _f = fbtn.isChecked()
            _a = asset_cb.isChecked()
            _aus = _f or not _a
            pbtn.setEnabled(not _aus)
            if _f:
                pbtn.setToolTip(_txt(
                    "Without effect while \u201eIgnore costs \u2013 always "
                      "build\u201c is on: that already builds everything "
                      "without comparing prices."))
            elif not _a:
                pbtn.setToolTip(_txt(
                    "Without effect while \u201eSubtract assets\u201c is "
                      "off: without stock there is nothing this could act "
                      "on."))

        fbtn.toggled.connect(lambda _v: _pbtn_sperre())
        asset_cb.toggled.connect(lambda _v: _pbtn_sperre())
        _pbtn_sperre()
        # FUER DIE PRUEFUNG ERREICHBAR MACHEN: der Test darf die Sperre nicht
        # ueber `setChecked` ausloesen - daran haengen weitere Slots, die
        # jedes Mal den ganzen Bauplan neu rechnen (die b-Suite lief damit in
        # ihr Zeitlimit). So laesst sich der Zustand setzen und die Sperre
        # gezielt nachziehen, ohne Neuberechnung.
        self._bd_pbtn_sperre = _pbtn_sperre
        endp_v.addLayout(ctrl)
        v.addWidget(endp_card)
        # MULTI-BAUPLAN (1.0.9): die Menge ist IMMER 1 Buendel - die Stueck-
        # zahlen je Endprodukt stehen im Multi Buildplaner. Der Spinner
        # bleibt sichtbar (Layout), aber gesperrt und erklaert sich.
        if type_id == industry.BUENDEL_ID:
            qty_spin.setValue(1)
            qty_spin.setEnabled(False)
            qty_spin.setToolTip(_txt(
                "A multi build plan is always ONE bundle. Change the quantity "
                "per end product in the multi build plan."))
            _qty_lbl.setText(_txt("Bundle:"))
        # Karte "Endprodukte" (nur Buendel): Kosten/Verkauf/Gewinn je Stueck
        # und Ende; rebuild() frischt sie ueber self._bd_multi_refresh auf.
        self._multi_enden_karte(type_id, names, v)

        # --- "Andere Blaupausen" (ME/TE-Einstellungen) - wird weiter unten in
        # den Blueprints-Tab eingehängt (nicht mehr in einer eigenen Seiten-
        # leiste), damit die Haupt-Tabs die volle Breite bekommen. ---------------
        cat_card = QWidget()
        cat_card.setStyleSheet(
            "QSpinBox#PctSpin { padding: 3px 20px 3px 6px; }"
            "QSpinBox#PctSpin::up-button, QSpinBox#PctSpin::down-button { width: 14px; }")
        cat_outer = QVBoxLayout(cat_card)
        cat_outer.setContentsMargins(0, 2, 0, 2); cat_outer.setSpacing(6)

        # Standardwerte je Kategorie (Settings, sonst Notfall-Default) -
        # greifen, wenn ein Attribut gar nicht bzw. auf None gesetzt ist.
        _catv = self._cat_me_te_defaults(self.settings)
        self._bd_esi_me_boxes = {}
        # DER EINE SCHALTER (emm1101) - ersetzt die drei Haken "Track via
        # ESI" je Karte. Gespeichert wie bisher in `bau_me_aus_esi`, nur
        # fuer alle drei Kategorien zugleich.
        from PySide6.QtWidgets import QComboBox as _QCB1101
        # UNTEREINANDER, NICHT NEBENEINANDER (emm1484, Nutzer 18.12.2026:
        # "rechte karte mit Other Blueprints ist zum scrollen nach links und
        # rechts, und dabei ist immer ein Teil abgeschnitten"). Beschriftung
        # und Auswahl in EINER Zeile waren breiter als die Seitenleiste
        # (380 px) - das zog die ganze Karte in die Breite.
        _mod_row = QVBoxLayout(); _mod_row.setSpacing(3)
        _mod_row.addWidget(QLabel(_txt("Components, fuel blocks, tools:")))
        _mod_cb = _QCB1101()
        _mod_cb.setSizeAdjustPolicy(
            _QCB1101.AdjustToMinimumContentsLengthWithIcon)
        _mod_cb.setMinimumContentsLength(10)
        _mod_cb.addItem(_txt("Worst own blueprint (ESI)"), True)
        _mod_cb.addItem(_txt("Always fully researched (ME {m} / TE {e})").format(
            m=config.KOMPONENTEN_ME_FEST, e=config.BP_TE_VOLL), False)
        _mod_cb.setCurrentIndex(0 if self._bd_esi_me_aktiv("components") else 1)
        _mod_cb.setToolTip(_txt(
            "Worst own blueprint: ME/TE come from your own blueprints "
            "(ESI) \u2013 per item the worst one found; without an own "
            "blueprint ME {m} / TE {e} applies.\nAlways fully researched: "
            "every component, fuel block and tool blueprint counts as ME "
            "{m} / TE {e} \u2013 if one of yours is researched less, the "
            "job needs more material in the game than the plan buys.\n"
            "Hulls always use your own blueprints.").format(
                m=config.KOMPONENTEN_ME_FEST, e=config.BP_TE_VOLL))

        def _mod_um(_i=0):
            _an = bool(_mod_cb.currentData())
            _sch = self.settings.get("bau_me_aus_esi")
            _sch = dict(_sch) if isinstance(_sch, dict) else {}
            for _k in config.KATEGORIEN_MIT_SCHALTER:
                _sch[_k] = _an
            self.settings["bau_me_aus_esi"] = _sch
            config.save_settings(self.settings)
            # Der Punkt am "Neu berechnen"-Knopf muss angehen (der Marker
            # wird erst SPAETER gebaut, deshalb ueber getattr).
            _sync = getattr(self, "_bd_sync_recalc_marker", None)
            if _sync is not None:
                _sync()
        _mod_cb.currentIndexChanged.connect(_mod_um)
        _mod_row.addWidget(_mod_cb)
        cat_outer.addLayout(_mod_row)
        self._bd_bp_modus_cb = _mod_cb

        def _cat_chip(label, me_attr, te_attr, tip, fest=None):
            # (emm1484) NUR DIE KARTE bekommt Rahmen und Flaeche. Die Regel
            # stand auf "QFrame" und galt damit auch fuer jede Beschriftung
            # darin (QLabel ist ein QFrame): "ME" und "TE" sahen aus wie
            # Eingabefelder und nahmen sich den Platz der Karte.
            chip = QFrame(); chip.setObjectName("CatChip")
            chip.setStyleSheet(
                f"QFrame#CatChip{{background:{theme.PANEL2}; "
                f"border:1px solid {theme.BORDER}; border-radius:{theme.RAD};}}")
            cl = QVBoxLayout(chip)
            cl.setContentsMargins(8, 6, 8, 6); cl.setSpacing(3)
            lbl = QLabel(label)
            lbl.setStyleSheet(f"color:{theme.BLUE}; font-weight:800; font-size:13px;")
            cl.addWidget(lbl)
            row = QHBoxLayout(); row.setSpacing(4)
            row.addWidget(QLabel(_txt("ME")))
            sm = QSpinBox(); sm.setRange(0, 10); sm.setSuffix(" %")
            sm.setObjectName("PctSpin")
            sm.setFixedWidth(102); sm.setAlignment(Qt.AlignRight)
            # `or 0` waere hier falsch: ein None (s. Fix in _plan_attrs)
            # wuerde zu 0 statt zum Standard. None heisst „nicht gesetzt".
            _mv = getattr(self, me_attr, None)
            sm.setValue(int(_mv if _mv is not None else _catv[me_attr]))
            sm.setToolTip(tip)
            row.addWidget(sm)
            row.addWidget(QLabel(_txt("TE")))
            st = QSpinBox(); st.setRange(0, 20); st.setSuffix(" %")
            st.setObjectName("PctSpin")
            st.setFixedWidth(102); st.setAlignment(Qt.AlignRight)
            _tv = getattr(self, te_attr, None)
            st.setValue(int(_tv if _tv is not None else _catv[te_attr]))
            st.setToolTip(tip)
            row.addWidget(st)
            row.addStretch()
            cl.addLayout(row)
            if fest is not None:
                # FEST, NICHT VERSTECKT (emm1101, Regel 7a): die Felder
                # zeigen die Zahlen, mit denen gerechnet wird, wenn der
                # Schalter auf "voll ausgeforscht" steht oder keine
                # eigene Blaupause da ist - drehen laesst sich nichts.
                sm.setValue(int(fest[0])); st.setValue(int(fest[1]))
                sm.setEnabled(False); st.setEnabled(False)
                _ft = _txt(
                    "Fixed: these numbers apply with \u201eAlways fully "
                    "researched\u201c and wherever you own no blueprint. "
                    "With \u201eWorst own blueprint (ESI)\u201c your own "
                    "blueprints decide.")
                sm.setToolTip(_ft); st.setToolTip(_ft)
            else:
                # HUELLEN: immer ESI; die Felder gelten nur fuer Huellen
                # ohne eigene Blaupause - darum bleiben sie drehbar.
                _ht = tip + "\n" + _txt(
                    "Hulls always take ME/TE from your own blueprints "
                    "(ESI, the worst one). These fields only apply to "
                    "hulls you own no blueprint for.")
                sm.setToolTip(_ht); st.setToolTip(_ht)
            cat_outer.addWidget(chip)
            return sm, st
        # BESCHRIFTUNG ENTZERRT (Nutzer, Sitzung 16: "ausserdem ist
        # Komponenten 2x vorhanden, das sollte wahrscheinlich nicht sein").
        # Es war KEIN doppelter Regler: in "Blueprints per stage" zaehlt
        # "Komponenten" die aus ESI gefundenen KOPIEN und RUNS fuer den
        # Runplaner, hier ging es um ME/TE fuer die KOSTEN. Zwei ganz
        # verschiedene Dinge unter demselben Namen - der Name war das
        # Problem, nicht die Doppelung. Deshalb tragen die Karten hier
        # jetzt den Zusatz "ME/TE".
        comp_me_spin, comp_te_spin = _cat_chip(
            _txt("Components") + " \u00b7 ME/TE", "_bd_me_component",
            "_bd_te_component",
            _txt("Build components (advanced/capital/hybrid components etc.)."),
            fest=(config.KOMPONENTEN_ME_FEST, config.BP_TE_VOLL))
        hull_me_spin, hull_te_spin = _cat_chip(
            _txt("Hulls") + " \u00b7 ME/TE", "_bd_me_t1hull", "_bd_te_t1hull",
            _txt("T1 ship hulls that serve as the invention base for T2 ships."))
        fuel_me_spin, fuel_te_spin = _cat_chip(
            "Fuel Blocks \u00b7 ME/TE", "_bd_me_fuel", "_bd_te_fuel",
            _txt("Fuel block blueprints for reaction/structure operation."),
            fest=(config.KOMPONENTEN_ME_FEST, config.BP_TE_VOLL))
        tools_me_spin, tools_te_spin = _cat_chip(
            "Tools \u00b7 ME/TE", "_bd_me_tools", "_bd_te_tools",
            _txt("Build aids such as R.A.M. (Robotics/Starship Tech)."),
            fest=(config.KOMPONENTEN_ME_FEST, config.BP_TE_VOLL))
        andere_bp_card = self._collapsible(
            _txt("Other blueprints (ME/TE)"), cat_card, expanded=False, accent=theme.MUTED,
            tip=_txt("Components/T1 hulls/Fuel Blocks/Tools \u2013 usually fully "
                     "researched T1 BPOs, unlike the end product above.\nDEFAULT is "
                     "ME 10 % / TE 20 % (fully researched BPO). What you change here "
                     "applies to THIS build plan and is saved with \u201eSave build "
                     "plan\u201c - it is back on the next opening. A NEW build plan "
                     "always starts at 10/20.\nChanges are applied automatically "
                     "after a short pause."))
        # Nutzer-Wunsch: die eigene Einstellung soll nicht bei jedem neuen
        # Bauplan verloren gehen. Bewusst an valueChanged (= der Nutzer dreht
        # wirklich) statt an "Neu berechnen": beim \u00d6ffnen eines GESPEICHERTEN
        # Plans schreibt dessen Wert per setValue in die Spins - h\u00e4ngte das
        # Speichern dort, w\u00fcrde ein einziges \u00d6ffnen eines alten Plans die
        # globale Vorgabe stillschweigend umstellen. Das setValue() im Aufbau
        # (_cat_chip) l\u00e4uft VOR diesem connect, feuert hier also nicht.
        _cat_spin_keys = ((comp_me_spin, "bau_me_component"),
                          (comp_te_spin, "bau_te_component"),
                          (hull_me_spin, "bau_me_t1hull"),
                          (hull_te_spin, "bau_te_t1hull"),
                          (fuel_me_spin, "bau_me_fuel"),
                          (fuel_te_spin, "bau_te_fuel"),
                          (tools_me_spin, "bau_me_tools"),
                          (tools_te_spin, "bau_te_tools"))

        # HINWEIS: hier schrieb ein entprellter Timer jeden Reglerwert sofort
        # als GLOBALEN Standard zurueck. Auf Nutzer-Entscheid entfernt: ein
        # versehentlicher Pfeilklick machte damit z.B. TE 19 % zum Standard
        # fuer alle kuenftigen Plaene. Jetzt gilt fest 10/20 als Standard
        # (config.DEFAULT_SETTINGS); eine Aenderung betrifft NUR den offenen
        # Bauplan und wird mit ihm gespeichert (_save_plan schreibt alle acht
        # Werte, _open_saved_plan stellt sie wieder her).

        # ---- ME/TE-Regler ueberwachen: weicht einer von dem ab, womit
        # zuletzt GERECHNET wurde, startet der Entprell-Timer (600 ms) und
        # _mete_uebernehmen rechnet neu (Nutzer 30.09.2026 - vorher musste man
        # "Neu berechnen" druecken und sah bis dahin alte Baukosten).
        # Entprellt, weil Pfeiltasten jede Stufe melden; OHNE Orderbuch-Abruf
        # (der liegt unter Tools) - also bezahlbar.
        _me_te_spins = ((me_spin, "end_me"), (te_spin, "end_te")) + tuple(
            (sp, key) for sp, key in _cat_spin_keys)

        def _current_me_te():
            _st = {_k: int(_sp.value()) for _sp, _k in _me_te_spins}
            # DIE ESI-SCHALTER GEHOEREN IN DEN VERGLEICH (Sitzung 16): sie
            # aendern die Rechnung genauso wie ein gedrehtes Feld. Ohne sie
            # bliebe der Punkt am "Neu berechnen"-Knopf aus, obwohl die
            # angezeigten Zahlen nicht mehr zur Einstellung passen.
            for _k in config.KATEGORIEN_MIT_SCHALTER:
                _st["esi:" + _k] = int(self._bd_esi_me_aktiv(_k))
            return _st

        def _sync_recalc_marker():
            # SEIT 30.09.2026 rechnet eine ME/TE-Aenderung automatisch (s.
            # _mete_uebernehmen) - kein Marker am Knopf mehr; hier startet
            # nur der Entprell-Timer, sobald es ihn gibt.
            _tm = getattr(self, "_bd_mete_timer", None)
            if _tm is not None and self._me_te_dirty(
                    _current_me_te(), getattr(self, "_bd_me_te_applied", None)):
                try:
                    _tm.start()
                except RuntimeError:
                    pass
        # Beim \u00d6ffnen gilt: was in den Reglern steht, IST der gerechnete
        # Stand (die Spins werden aus den _bd_*-Attributen des Plans gesetzt).
        self._bd_me_te_applied = _current_me_te()
        self._bd_sync_recalc_marker = _sync_recalc_marker
        _sync_recalc_marker()
        for _msp, _ in _me_te_spins:
            _msp.valueChanged.connect(lambda _v=0: _sync_recalc_marker())

        hdr_w = QFrame(); hdr_w.setObjectName("Card")
        # (emm1144) Raender 10 -> 8, Abstand 7 -> 5: die Karte soll in der
        # Hoehe sparen, ohne die Kennzahl-Karten kleiner zu machen.
        hv = QVBoxLayout(hdr_w); hv.setContentsMargins(14, 8, 14, 8); hv.setSpacing(5)
        st_title = QLabel("\u2013")
        st_title.setStyleSheet(f"color:{theme.AMBER}; font-size:19px; font-weight:700;")
        # Nutzer-Vorgabe: Titel+Bild und die Kennzahlen NEBENEINANDER statt
        # untereinander. Vorher brauchte der Kopfbereich zwei Zeilen Hoehe,
        # jetzt eine - der Platz geht an Tabs und Item-Liste.
        _hero_row = QHBoxLayout(); _hero_row.setSpacing(18)
        _hero_row.addWidget(st_title, 0, Qt.AlignVCenter)
        stats_row = QHBoxLayout(); stats_row.setSpacing(18)

        def _box(caption, accent=None):
            chip = QFrame()
            chip.setStyleSheet(
                f"QFrame{{background:{theme.PANEL2}; border:1px solid {theme.BORDER}; "
                f"border-radius:{theme.RAD_GROSS};}}")
            col = QVBoxLayout(chip); col.setContentsMargins(14, 9, 14, 9); col.setSpacing(2)
            cap = QLabel(caption); cap.setObjectName("Muted")
            cap.setStyleSheet("font-size:11px;")
            # TITELZEILE ALS REIHE (emm1258): rechts neben dem Titel der
            # Build-cost-Karte sitzt die Pille "Sell | Buy". Titel-Label und
            # Reihe haengen an der Zahl, damit die Ansicht den Titel
            # nachziehen kann ("... · buy orders").
            cap_row = QHBoxLayout()
            cap_row.setContentsMargins(0, 0, 0, 0); cap_row.setSpacing(6)
            cap_row.addWidget(cap); cap_row.addStretch(1)
            from .bewegung import Zahl, kachel_beleben        # emm1685
            val = Zahl("\u2013")
            kachel_beleben(chip)
            val.setStyleSheet("font-size:19px; font-weight:700;"
                              + (f" color:{accent};" if accent else ""))
            col.addLayout(cap_row); col.addWidget(val)
            val.cap_lbl = cap; val.cap_row = cap_row; val.cap_text = caption
            # GLEICHE GROESSE fuer alle Karten (Nutzer): ohne feste
            # Mindestbreite war jede Karte so breit wie ihre Zahl.
            chip.setMinimumWidth(210)
            val.chip = chip
            # Unterzeile: der BEZUG einer Zahl (pro Stueck bzw. Abzug). Der
            # Nutzer las "Gewinn gesamt 4'664'785" als Gewinn PRO STUECK und
            # hielt den Plan fuer falsch - drei Gesamtwerte und zwei
            # Stueckwerte standen gleich aussehend nebeneinander, einer davon
            # ganz ohne Kennzeichnung. Leer = unsichtbar, kostet keinen Platz.
            sub = QLabel("")
            sub.setObjectName("Muted")
            sub.setStyleSheet("font-size:11px;")
            sub.setVisible(False)
            # PARENT SETZEN, obwohl das Label nicht ins Layout kommt: ein
            # PARENTLOSES Widget wird durch setVisible(True) zu einem eigenen
            # Top-Level-Fenster - beim Nutzer poppte prompt ein leeres
            # "python"-Fenster mit dem Text "davon ... aus Bestand" auf.
            # Genau die Falle, die beim Werkzeuge-Menue schon dokumentiert
            # war. Mit Parent kann das nicht mehr passieren.
            sub.setParent(chip)
            # Nutzer-Vorgabe: "alle diese Kleininformationen weg, nur mit
            # Mouseover arbeiten". Die Unterzeile wird deshalb GAR NICHT ins
            # Layout gehaengt - alle bestehenden setText/setVisible-Aufrufe
            # bleiben gueltig und laufen ins Leere, die Inhalte stehen in den
            # Tooltips der jeweiligen Karte.
            val.sub_lbl = sub
            stats_row.addWidget(chip)
            return val
        # BEIM BUENDEL HEISST DIE ZAHL, WAS SIE IST (Nutzer 26.09.2026: "wie
        # ist hier Build Cost/unit gerechnet? ... wie machen wir das bei
        # mehreren Endprodukten?"): das Buendel hat Menge 1, die Karte zeigt
        # also die GESAMTEN Baukosten aller Enden. Ein Durchschnitt ueber
        # verschiedene Produkte waere eine Zahl ohne Bedeutung; die Kosten je
        # Stueck stehen je Ende in der Karte "Endprodukte".
        st_cost = _box(_txt("Build cost, bundle total") if _ist_buendel
                       else _txt("Build cost / unit"), theme.CYAN)
        st_total = _box(_txt("Total"))
        st_sell = _box(_txt("Sell / unit"))
        st_target = _box(_txt("Min. sell price / unit"), theme.AMBER)
        st_profit = _box(_txt("Total profit"))
        st_profit_raw = _box(_txt("Gross profit (before fees)"), theme.MUTED)
        # NUR DIE KARTEN-BESCHRIFTUNG uebersetzen. Die kleine Marge-Zeile
        # in den Details ist raus (emm394, Nutzer: "unnoetiger
        # Informationsueberfluss") - die Marge steht nur noch hier oben.
        st_marge = _box(_txt("Margin"))
        # SELL | BUY (emm1258, Nutzer 05.12.2026: "ich moechte gerne switchen
        # koennen ... auf eine ansicht mit Buy preisen" - "er soll nicht zu
        # gross sein nicht ablenken"). Beim Oeffnen Sell - AUSSER der
        # gespeicherte Plan traegt den Buy-Modus (emm1445, `kauf_modus`;
        # `_open_saved_plan` legt ihn als `_bd_restore_buy` bereit).
        self._bd_buy_ansicht = bool(getattr(self, "_bd_restore_buy", False))
        self._bd_restore_buy = False
        self._bd_buy_modus_aktiv = False
        self._bd_kauf_pfn_aktiv = None
        self._bd_bo_info = None
        self._bd_buy_karten = (st_cost, st_profit, st_marge)
        self._bd_buy_pille(st_cost, lambda: rebuild())
        # RECHTS NEBEN DER MARGE (Nutzer 28.11.2026, zweite Ansage: "build time
        # soll rechts neben margin karte stehen nicht links davon").
        # BAUZEIT ALS KARTE (emm1090, Nutzer 28.11.2026: "eine zusaetzliche
        # karte links neben margin. sie soll die gesammtbau Zeit anzeigen,
        # dafuer nehmen wir die build time in amber schrift aus recipie
        # structure heraus"). Gefuellt von `_bd_bauzeit_zeigen` - dieselbe
        # Zahl wie der Run planner, keine zweite Rechnung.
        st_zeit = _box(_txt("Build time"), theme.AMBER)
        self._bd_zeit_karte = st_zeit
        # (emm1375) DIE KARTE IST ANKLICKBAR: woraus besteht die Bauzeit?
        # Ein QLabel/QFrame hat kein clicked-Signal - der Klick haengt wie
        # beim Charakternamen der Rollen-Tafel direkt am Widget.
        for _w1375 in (st_zeit, st_zeit.chip):
            _w1375.setCursor(Qt.PointingHandCursor)
            _w1375.mousePressEvent = lambda _ev: self._bd_bauzeit_fenster()
        # (emm1376) MAN SOLL SEHEN, DASS ES EIN KNOPF IST (Nutzer 12.12.2026:
        # "wenn ich mit der Maus ueber buildtime fahre moechte ich sehen dass
        # es ein button ist, lass ihn herauspoppen ein wenig"). Unter der
        # Maus: amberner Rand und eine Stufe hellere Flaeche. Die Regel haengt
        # am NAMEN der Karte - die allgemeine `QFrame`-Regel darueber zeichnet
        # auch die Etiketten in der Karte, die sollen nicht mitspringen.
        # Randstaerke in Ruhe und unter der Maus gleich (1 px), sonst
        # verschiebt sich die Zeile.
        st_zeit.chip.setObjectName("BauzeitKarte")
        st_zeit.chip.setStyleSheet(
            st_zeit.chip.styleSheet()
            + f"QFrame#BauzeitKarte:hover{{background:{theme.PANEL_HELL}; "
              f"border:1px solid {theme.AMBER};}}")
        # Nutzer-Vorgabe: weniger Zahlen. "Gesamt", "Sell / Stk" und
        # "Rohgewinn" verschwinden aus der Leiste - berechnet werden sie
        # weiter und stehen in den Tooltips. Ausblenden statt entfernen:
        # so bleibt jede bestehende setText-Stelle gueltig.
        # Nutzer-Vorgabe (zweite Runde): auch "Min. Verkaufspreis / Stk" raus -
        # vier Karten nebeneinander waren zu viel. Die Zahl bleibt wichtig und
        # steht jetzt im Tooltip von t("Total profit"), zusammen mit dem
        # Verkaufspreis, mit dem dieser Gewinn gerechnet ist. Wieder
        # AUSBLENDEN statt entfernen: alle bestehenden setText/setStyleSheet/
        # setToolTip-Stellen bleiben gueltig und laufen weiter.
        for _hidden in (st_total, st_sell, st_profit_raw, st_target):
            _hidden.chip.setVisible(False)
        _hero_row.addLayout(stats_row, 1)
        # CHECKLIST RECHTS IM KOPF (emm1044, Nutzer 26.11.2026: "rechts neben
        # der Details karte ist noch Platz. Es soll sehr offensichtlich
        # sein"). IMMER SICHTBAR (emm1482) - auch bei jemandem, der sie
        # frueher ausgeblendet hatte (die alte Einstellung steuert nichts mehr).
        self._bd_cl_karte = self._cl_bauen()
        # DIREKT RECHTS NEBEN DER LETZTEN KARTE (emm1091, Nutzer 28.11.2026:
        # "checkliste rechts von buildtime karte anheften nicht so wie jetzt
        # wo Checklist karte an der rechten MoMa Fensterseite haengt"): die
        # Checkliste sitzt in DERSELBEN Reihe wie die Kennzahl-Karten, der
        # Leerraum kommt erst danach.
        stats_row.addWidget(self._bd_cl_karte, 0, Qt.AlignTop)
        stats_row.addStretch()
        hv.addLayout(_hero_row)
        # BESTANDS-STAND (Nutzer-Wunsch, Sitzung 8): "ich will oben im Bauplan
        # sehen, wann die letzte erfolgreiche ESI-Aktualisierung war, die
        # Veraenderungen festgestellt hat". Steht bewusst DIREKT unter den
        # KPI-Karten - der Plan ist nur so viel wert wie der Bestand, auf dem
        # er rechnet. Wird beim Oeffnen aus der Datenbank gefuellt und nach
        # jedem Bestands-Abruf in adone() aktualisiert.
        self._bd_esi_stand_lbl = QLabel("")
        # SICHTBARER (Sitzung 17, Nutzer: "kannst du die ESI-Info etwas
        # ersichtlicher machen?"). Sie sagt, WIE ALT der Bestand ist - und
        # ein veralteter Bestand laesst die Einkaufsliste zu viel kaufen.
        # Also kein Grau mehr: normale Textfarbe, groesser, mit Uhr-Symbol.
        self._bd_esi_stand_lbl.setStyleSheet(
            f"color:{theme.TEXT}; font-size:13px; padding:1px 0;")
        self._bd_update_esi_stand()
        # (emm1144) Die Zeile haengt nicht mehr allein im Kopf: sie sitzt
        # LINKS in der Zeile des Details-Knopfs (`st_break_row` unten) -
        # eine ganze Zeile Hoehe gespart.
        # Kostenzeile: standardmäßig nur die Marge sichtbar (das ist die eine
        # Zahl, die auf einen Blick zählt) - der Rest (Material/Job-Kosten/
        # Invention/Gebühren/Bestandswert/Transport) steckt in einem
        # einklappbaren Mini-Tabellen-Panel, nicht mehr in einer langen
        # Fließtext-Zeile mit sechs Zahlen drin.
        st_break_row = QHBoxLayout(); st_break_row.setContentsMargins(0, 0, 0, 0)
        st_marge_lbl = QLabel(""); st_marge_lbl.setWordWrap(True)
        # Die Marge steht jetzt als vierte KPI-Karte oben (Nutzer-Wunsch) -
        # die eigene Zeile darunter entfaellt. Das Label bleibt MIT PARENT
        # bestehen, damit jede setText-Stelle weiter gilt und daraus kein
        # parentloses Geisterfenster wird.
        st_marge_lbl.setParent(dlg)
        st_marge_lbl.setVisible(False)
        st_details_toggle = QPushButton(_txt("Details"))
        st_details_toggle.setCheckable(True)
        self._bd_details_toggle = st_details_toggle     # Checkliste (emm1044)
        icons.klapp_setzen(st_details_toggle, False)
        st_details_toggle.setFixedWidth(90)
        # ALS KNOPF ERKENNBAR (Sitzung 17, Nutzer: "auch das Details zum
        # Ausklappen ist kaum ersichtlich"). Vorher randlos und grau - das
        # sah aus wie Text. Jetzt Rahmen, Cyan-Schrift und ein Hover.
        st_details_toggle.setCursor(Qt.PointingHandCursor)
        st_details_toggle.setStyleSheet(
            f"QPushButton{{border:1px solid {theme.BORDER}; border-radius:{theme.RAD_KLEIN}; "
            f"color:{theme.CYAN}; font-size:11px; padding:2px 8px; "
            f"background:{theme.PANEL2};}}"
            f"QPushButton:hover{{border-color:{theme.CYAN}; "
            f"background:{theme.PANEL};}}"
            f"QPushButton:checked{{border-color:{theme.CYAN}; "
            f"background:{theme.PANEL};}}")
        # RECHTS (emm1090, Nutzer 28.11.2026: "der Details knopf ... haett ich
        # auch gerne rechts angebracht").
        # (emm1144) links die Bestandszeile, rechts der Knopf.
        st_break_row.addWidget(self._bd_esi_stand_lbl, 0, Qt.AlignVCenter)
        st_break_row.addStretch(1)
        st_break_row.addWidget(st_details_toggle)
        hv.addLayout(st_break_row)
        # GLEICH GROSSE KNOEPFE (emm1091, Nutzer 28.11.2026).
        self._bd_knoepfe_angleichen(
            getattr(self, "_bd_multi_klapp", None),       # emm1776: immer
            st_details_toggle)
        st_details_panel = QFrame()
        # (emm1694) nur die Tafel selbst - ohne Namen bekam jedes Label
        # darin denselben Rahmen (ein QLabel ist auch ein QFrame).
        st_details_panel.setObjectName("DetailTafel")
        st_details_panel.setStyleSheet(
            f"QFrame#DetailTafel{{background:{theme.PANEL2}; border:1px solid {theme.BORDER}; "
            f"border-radius:{theme.RAD};}}")
        # Nutzer-Vorgabe: nicht \u00fcber die ganze Fensterbreite ziehen
        # ("ich bin kein Cham\u00e4leon und kann nicht nach links und rechts
        # gleichzeitig schauen"). Label und Wert stehen jetzt dicht
        # beieinander, das Panel bekommt eine feste Maximalbreite.
        # ZWEI SPALTEN (Nutzer): links wie sich die Baukosten zusammensetzen,
        # rechts wie daraus der Gewinn wird. Ziel ist, dass man die Mouseover-
        # Tooltips nicht mehr braucht - alles steht ausgeklappt da. Deshalb
        # auch breiter als die frueheren 420 px; die alte Begrenzung galt fuer
        # EINE Spalte.
        st_details_panel.setMaximumWidth(1240)
        st_details_grid = QGridLayout(st_details_panel)
        st_details_grid.setContentsMargins(12, 8, 12, 8)
        st_details_grid.setHorizontalSpacing(14); st_details_grid.setVerticalSpacing(3)
        st_details_grid.setColumnStretch(0, 1)
        # BENENNUNG (Nutzer-Entscheid): der Bestand wird zu ERSATZKOSTEN
        # bewertet, nicht zum Jita-Sell - siehe stock_price_of(). Die alte
        # Beschriftung "zum Marktpreis" waere jetzt schlicht falsch; der
        # Jita-Sell-Vergleichswert steht im Tooltip der Zeile.
        # "Frachtdienst" steht BEWUSST direkt unter "Material": der ISK/m3-Satz
        # steckt rechnerisch im Materialpreis (siehe _fr_rate), und der Nutzer
        # will die Zahl trotzdem einzeln sehen. Die Material-Zeile zeigt
        # deshalb den Betrag OHNE Aufschlag - beide zusammen ergeben weiterhin
        # genau die Materialkosten, kein Posten wird doppelt abgezogen.
        # LINKE SPALTE - woraus die Baukosten bestehen. "Gebuehren" steht
        # bewusst NICHT mehr hier: sie gehoeren zum Verkauf, nicht zur
        # Herstellung, und stehen jetzt rechts in der Gewinnrechnung.
        # "Invention (\u00d8)" statt nur "Invention" (Nutzer-Befund Sitzung 9:
        # "die Invention-Kosten im Invention-Tab stimmen nicht mit der
        # Details-Liste ueberein"). Es sind ZWEI verschiedene Groessen mit
        # bisher demselben Namen: der Tab zeigt die KAUFMENGE (8 Versuche
        # fuer >=75% Sicherheit), diese Zeile den ERWARTUNGSWERT (Erfolge /
        # Erfolgschance, hier 6,58 Versuche) - denn nur der gehoert in die
        # Marge, sonst waere jedes Produkt zu teuer gerechnet. Nachgerechnet
        # mit den Nutzer-Zahlen: 15'516'167 / (18'879'287/8) = 6,575.
        # EINKAUFSLISTE ALS EIGENE ZEILEN (Nutzer, Sitzung 14): "die
        # gesammtkosten der einkaufsliste und pro stueck, ich will aber jita
        # Sell preis sehen". Ihm war aufgefallen, dass hier "nirgendwo die
        # einkaufsliste mitgerechnet oder angezeigt wird".
        #
        # WARUM DAS NOETIG IST: "Material" ist NICHT die Einkaufsliste. Die
        # Baukosten mischen zwei Dinge, die verschieden zu lesen sind - was
        # der Nutzer JETZT ausgeben muss, und was er zusaetzlich aus dem
        # Hangar verbraucht (Bestand, zu Ersatzkosten). Ohne die Trennung
        # laesst sich nicht beurteilen, was eine Einstellung wirklich kostet:
        # bei ihm sanken die Materialkosten um 250 Mio, waehrend der Bestand
        # um 240 Mio stieg - in der Summe fast unsichtbar.
        # Er hat gegengeprueft: Janice nannte fuer seine Einkaufsliste
        # 1'297 Mio, die Zeile "Material" 1'835 Mio. Zwei verschiedene
        # Groessen, und keine Zeile sagte welche was ist.
        # (SCHLUESSEL, englische Beschriftung): der Schluessel bleibt deutsch,
        # weil er an vielen Stellen als Dict-Key benutzt wird
        # (_detail_val_lbls["Job-Kosten"] ...). Nur die ANZEIGE laeuft durch
        # den Katalog (Englisch -> Deutsch). Sitzung 16.
        # de_scan2: aus  (die ERSTEN Elemente sind Dict-Schluessel, nie sichtbar)
        _detail_rows = [("Material", "Material"), ("Frachtdienst", "Freight service"),
                        ("Job-Kosten", "Job cost"),
                        ("Invention (\u00d8)", "Invention (\u00d8)"),
                        # emm1233/1234: Besitzer-Steuer aus Job-Kosten UND
                        # Invention (Kopieren + Invention), Summe + je Struktur
                        # eine Zeile (nur sichtbar, wenn der Plan sie meldet).
                        ("job_tax_rows", "of which facility tax (owner)"),
                        ("job_tax_row_0", ""), ("job_tax_row_1", ""),
                        ("job_tax_row_2", ""), ("job_tax_row_3", ""),
                        ("job_tax_row_4", ""), ("job_tax_row_5", ""),
                        ("Bestand (Ersatzkosten)", "Stock (replacement cost)"),
                        ("\u2212 R\u00fcckl\u00e4ufer", "\u2212 Returned (reprocessing)"),
                        ("Reprocessing-Steuer", "Reprocessing tax"),
                        # emm733: nur sichtbar, wenn ein Hub auf "Buy
                        # orders" steht - Gebuehr steckt im Material.
                        ("Buy-Order-Gebuehr", "Buy-order fees"),
                        ("= Baukosten gesamt", "= Total build cost"),
                        ("\u00f7 St\u00fcck", "\u00f7 units"),
                        ("Einkaufsliste (Jita Sell)", "Shopping list (Jita sell)"),
                        ("Einkaufsliste / St\u00fcck", "Shopping list / unit"),
                        # emm547, Nutzer 13.10.2026: "ja aber ich brauche das
                        # Volumen des einkaufs !" - die Zeilen darueber
                        # rechnen ueber plan["buy"] (Einfrier-Stand), der
                        # Kopier-Knopf ueber den heutigen Restbedarf. Diese
                        # Zeile nennt genau DIE Liste, die er kopiert.
                        ("Einkauf jetzt", "Purchase now")]
        # RECHTE SPALTE - wie aus dem Verkauf der Gewinn wird. Reihenfolge und
        # Vorzeichen genau wie im bisherigen Gewinn-Tooltip, damit man beim
        # Umgewoehnen dieselbe Rechnung wiedererkennt.
        _profit_rows = [("Verkaufspreis / Stk", "Sale price / unit"),
                        ("Verkaufserl\u00f6s brutto", "Gross sale proceeds"),
                        ("\u2212 Steuer + Broker", "\u2212 Tax + broker"),
                        ("\u2212 Baukosten", "\u2212 Build cost"),
                        # FRACHTDIENST SICHTBAR (Nutzer-Meldung 30.09.2026:
                        # "die Frachtkosten werden nicht mit dazu gerechnet").
                        # Mit "Fracht mitentscheiden" steckt er IN den
                        # Baukosten (Zeile heisst dann "davon ..."), sonst
                        # wird er hier abgezogen - fehlte vorher ganz.
                        ("\u2212 Frachtdienst", "\u2212 Freight service"),
                        # emm961: Zuschlag bis zur Mindestvolumen-Pauschale
                        ("\u2212 Mindestfracht", "\u2212 Freight minimum"),
                        # emm1146: Rueckfracht der gebauten Endprodukte
                        ("\u2212 Fracht Endprodukte", "\u2212 Freight end products"),
                        ("\u2212 Eigene Fahrt", "\u2212 Own trip"),
                        ("\u2212 Zusatzkosten", "\u2212 Extra cost"),
                        ("= Gewinn", "= Profit"), ("Gewinn / Stk", "Profit / unit"),
                        # KEINE Marge-Zeile mehr (emm394, Nutzer 04.10.2026:
                        # "wenn es dieselbe Zahl ist, warum wird sie dann
                        # angezeigt ... nimm die kleine Marge unten raus") -
                        # die Marge steht gross in der Kopfzeile.
                        ("Verlustschwelle / Stk", "Break-even / unit")]
        # KURZERKLAERUNG AN JEDER ZEILE (Nutzer 25.09.2026: "waere nett im
        # Dropdown Details auf allen Zeilen eine Mouseover-Info fuer alle
        # ISK-Eintraege, nur kurze Woerter oder Saetze die erklaeren was was
        # ist und kostet"). Bewusst EIN Satz je Zeile: wer hier hovert, will
        # wissen, was die Zahl bedeutet, nicht die Herleitung.
        # Zeilen mit einer EIGENEN, genaueren Erklaerung (Invention,
        # Ruecklaeufer, Frachtdienst, Job-Kosten, Bestand) behalten sie - die
        # wird weiter unten gesetzt und ueberschreibt diese hier.
        # de_scan2: aus  (Schluessel wie in _detail_rows, nie sichtbar)
        # de_scan4: aus  (dito - nur die WERTE laufen durch den Katalog)
        _DETAIL_TIPS = {
            "Material":
                "Value of all materials in the plan – bought plus taken "
                "from stock, without the freight markup.",
            "Frachtdienst":
                "Freight for the shopping list, at your ISK/m³ rate.",
            "Job-Kosten":
                "Installation fees for all jobs: system cost index, "
                "structure tax and SCC surcharge.",
            "Bestand (Ersatzkosten)":
                "Material from your own hangar, valued at what replacing it "
                "would cost.",
            "= Baukosten gesamt":
                "Everything above added up – what this build costs you.",
            "÷ Stück":
                "Total build cost divided by the quantity.",
            "Einkaufsliste (Jita Sell)":
                "What you still have to BUY, at Jita sell prices – your "
                "stock is not in here.",
            "Einkaufsliste / Stück":
                "The shopping list divided by the quantity.",
            "Einkauf jetzt":
                "Volume and freight of the list the copy button puts on "
                "your clipboard right now – today's remaining need, "
                "including the buy buffer.",
            "Verkaufspreis / Stk":
                "Price per unit at your sell hub – the basis of this "
                "whole calculation.",
            "Verkaufserlös brutto":
                "Sale price × quantity, before any fees.",
            "− Steuer + Broker":
                "Sales tax and broker fee of the selling character at that "
                "hub.",
            "− Baukosten":
                "The total build cost from the left column.",
            "− Mindestfracht":
                "Surcharge up to the flat fee of your freight service: a "
                "route whose volume stays under the minimum volume costs "
                "the flat fee instead of ISK/m\u00b3. With Multi-Hub it is "
                "calculated per hub.",
            "− Eigene Fahrt":
                "Flat fee for hauling it yourself \u2013 charged once per "
                "plan.",
            "− Zusatzkosten":
                "Your own flat extra – contracts, courier, whatever you "
                "enter.",
            "= Gewinn":
                "What is left after fees, build cost, trip and extras.",
            "Gewinn / Stk":
                "Profit divided by the quantity.",
            "Verlustschwelle / Stk":
                "Below this sale price per unit you make a loss – fees, "
                "trip and extras included.",
        }
        # de_scan4: an
        # de_scan2: an
        self._bd_detail_tips = _DETAIL_TIPS
        _detail_val_lbls = {}
        self._bd_detail_val_lbls = _detail_val_lbls   # fuer die Waechter (b7v)
        _detail_caps = {}     # Beschriftungen, damit eine Zeile als GANZES
                              # ausgeblendet werden kann (Reaktionen: Invention)
        self._bd_detail_caps = _detail_caps   # fuer die Waechter (b7v)
        for _ri, (_rlabel, _rtext) in enumerate(_detail_rows):
            _cap = QLabel(_txt(_rtext)); _cap.setObjectName("Muted")
            _cap.setStyleSheet("font-size:11px;")
            _val = QLabel("\u2013"); _val.setStyleSheet("font-size:11px; font-weight:700;")
            _val.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            _val.setMinimumWidth(120)
            st_details_grid.addWidget(_cap, _ri, 0)
            st_details_grid.addWidget(_val, _ri, 1)
            _tip0 = _DETAIL_TIPS.get(_rlabel)
            if _tip0:
                _cap.setToolTip(_txt(_tip0)); _val.setToolTip(_txt(_tip0))
            if _rlabel.startswith("Invention"):
                # ERKLAERT DIE ABWEICHUNG zum Invention-Tab (Nutzer-Befund
                # Sitzung 9). Beide Zahlen sind richtig, meinen aber
                # Verschiedenes - das gehoert an die Zeile, nicht in ein
                # Handbuch.
                _tt9 = _txt("Statistical EXPECTED VALUE of the invention (required "
                            "successes \u00f7 success chance) \u2013 only that belongs in "
                            "the margin, otherwise every product would be priced too "
                            "high.\nThe Invention tab, by contrast, shows the PURCHASE "
                            "QUANTITY: the attempts for \u226575 % certainty. That number "
                            "is higher \u2013 the difference is your safety buffer of "
                            "datacores.")
                _cap.setToolTip(_tt9)
                _val.setToolTip(_tt9)
            # de_scan4: aus - interner Dict-Schluessel (siehe _detail_rows)
            if _rlabel.startswith("\u2212 R\u00fcckl"):
            # de_scan4: an
                # WEG A: nur sichtbar, wenn es einen Ruecklaeufer gibt (rebuild).
                _ttr = _txt("Input material that comes back when the unrefined "
                            "products are reprocessed \u2013 credited at the hub price. "
                            "It stays on the shopping list because it returns only "
                            "after the reaction.")
                _cap.setToolTip(_ttr); _val.setToolTip(_ttr)
                _cap.setVisible(False); _val.setVisible(False)
            # de_scan4: aus - interner Dict-Schluessel (siehe _detail_rows)
            # de_scan5: aus - dito, nie sichtbar
            if _rlabel == "Reprocessing-Steuer":
            # de_scan4: an
            # de_scan5: an
                # emm393: nur sichtbar, wenn eine Steuer wirklich anfaellt.
                _tts = _txt("Reprocessing tax of the structure on the value of "
                            "the reprocessed output. It already shrinks the ore "
                            "saving, so it is PART of the material row - shown "
                            "here, not deducted again. The reprocessing credit "
                            "(way A) is already net of this tax.")
                _cap.setToolTip(_tts); _val.setToolTip(_tts)
                _cap.setVisible(False); _val.setVisible(False)
            # de_scan4: aus - interner Dict-Schluessel (siehe _detail_rows)
            # de_scan5: aus - dito, nie sichtbar
            if _rlabel == "Buy-Order-Gebuehr":
            # de_scan4: an
            # de_scan5: an
                # emm733: nur sichtbar, wenn ein Kauf-Hub auf "Buy orders"
                # steht und der Split dort wirklich kauft.
                _ttb = _txt("Broker fee for hubs set to „Buy "
                            "orders“: their book price is best buy "
                            "order x (1 + your broker fee at that hub). "
                            "The fee is already PART of the material row "
                            "- shown here, not deducted again.")
                _cap.setToolTip(_ttb); _val.setToolTip(_ttb)
                _cap.setVisible(False); _val.setVisible(False)
            # de_scan4: aus - interner Dict-Schluessel (siehe _detail_rows)
            # de_scan5: aus - dito, nie sichtbar
            if _rlabel == "Einkauf jetzt":
            # de_scan4: an
            # de_scan5: an
                # emm547: nur sichtbar, wenn wirklich etwas zu kaufen ist.
                _tte = _txt(
                    "Volume of the list that „Create shopping list“ "
                    "copies RIGHT NOW: today's remaining need plus your buy "
                    "buffer - the same quantities as in that window.\n\n"
                    "The rows above (material, freight service, shopping "
                    "list) come from the FROZEN plan. That is why the two "
                    "volumes differ once you have built part of the plan - "
                    "both are correct, they answer different questions.\n\n"
                    "The ISK here is only freight at your ISK/m³ rate "
                    "and is NOT part of the build cost.")
                self._bd_ej_tip = _tte
                _cap.setToolTip(_tte); _val.setToolTip(_tte)
                _cap.setVisible(False); _val.setVisible(False)
            if _rlabel.startswith("job_tax_row"):
                # emm1233: Besitzer-Steuer je Struktur - gefuellt und
                # eingeblendet von `_bd_steuer_zeilen` (rebuild).
                _ttj = _txt("Tax that the owners of the structures charge on "
                            "your jobs (job value x their tax rate), summed "
                            "over all manufacturing, reaction, copying and "
                            "invention jobs of this plan. It is PART of the "
                            "job cost and invention rows - shown here, not "
                            "deducted again.")
                _cap.setToolTip(_ttj); _val.setToolTip(_ttj)
                _cap.setVisible(False); _val.setVisible(False)
            _detail_val_lbls[_rlabel] = _val
            _detail_caps[_rlabel] = _cap
        _profit_val_lbls = {}
        _profit_caps = {}
        self._bd_profit_val_lbls = _profit_val_lbls   # fuer die Waechter (b7v)
        self._bd_profit_caps = _profit_caps
        for _ri, (_rlabel, _rtext) in enumerate(_profit_rows):
            _cap = QLabel(_txt(_rtext)); _cap.setObjectName("Muted")
            _cap.setStyleSheet("font-size:11px;")
            _val = QLabel("\u2013")
            _val.setStyleSheet("font-size:11px; font-weight:700;")
            _val.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            _val.setMinimumWidth(120)
            st_details_grid.addWidget(_cap, _ri, 2)
            st_details_grid.addWidget(_val, _ri, 3)
            _tip1 = _DETAIL_TIPS.get(_rlabel)
            if _tip1:
                _cap.setToolTip(_txt(_tip1)); _val.setToolTip(_txt(_tip1))
            _profit_val_lbls[_rlabel] = _val
            _profit_caps[_rlabel] = _cap
        st_details_grid.setColumnStretch(2, 1)
        # DRITTE SPALTE statt Zeile darunter (Nutzer: "nimm die einfach nach
        # rechts, da hat es so viel freien Platz"). Als Zeile UNTER den beiden
        # Zahlenspalten wurden die Fracht-Felder zusammengequetscht und
        # ueberlappten - der Platz rechts daneben lag dagegen leer.
        _set_row = QVBoxLayout()
        _set_row.setContentsMargins(18, 0, 0, 0)
        _set_row.setSpacing(6)
        st_details_grid.addLayout(_set_row, 0, 4, 13, 1)
        st_details_grid.setColumnStretch(4, 2)
        # Beschriftung + Feld bleiben zusammen (Label, Widget, Label, Widget …)
        # - ein Label ohne sein Feld daneben ist keine Zeile, sondern Raetsel.
        _pair = None
        for _w in _moved_ctrl:
            if isinstance(_w, QLabel):
                _pair = QHBoxLayout(); _pair.setSpacing(6)
                _pair.addWidget(_w)
                _set_row.addLayout(_pair)
            elif _pair is not None:
                _pair.addWidget(_w, 1)
                _pair = None
            else:
                _set_row.addWidget(_w)
        st_details_panel.setVisible(False)

        def _toggle_st_details(checked):
            icons.klapp_setzen(st_details_toggle, checked)
            st_details_panel.setVisible(checked)
            # emm993: Details auf/zu aendert den Platz - die Endprodukte-
            # Liste des Buendels richtet ihre Hoehe neu danach.
            _hn993 = getattr(self, "_bd_multi_hoehe_neu", None)
            if _hn993 is not None and getattr(self, "_bd_multi_tbl", None) is not None:
                # ERST NACH dem Layout-Durchlauf: direkt hier zaehlt das
                # Layout den gerade versteckten Bereich noch halb mit
                # (gemessen: 6 statt 9 Zeilen nach dem Zuklappen).
                from PySide6.QtCore import QTimer as _QT993
                _QT993.singleShot(0, lambda: (
                    getattr(self, "_bd_multi_hoehe_neu", None) or (lambda: None))())
        st_details_toggle.toggled.connect(_toggle_st_details)
        hv.addWidget(st_details_panel)
        st_struct = QLabel(""); st_struct.setWordWrap(True)
        st_struct.setStyleSheet(
            f"color:{theme.CYAN}; font-size:13px; padding:6px 10px; "
            f"background:{theme.toenung(theme.CYAN, 0.08)}; border:1px solid {theme.toenung(theme.CYAN, 0.25)}; "
            f"border-radius:{theme.RAD};")
        # Die Struktur-Zeile ("Fertigung: X (Auto) - Reaktionen: Y (Auto)")
        # ist reine Information und aendert sich waehrend eines Plans nie.
        # Sie wandert in den Tooltip der Baukosten-Karte; das Label bleibt
        # bestehen (mit Parent!), damit jede setText-Stelle weiter gilt.
        st_struct.setParent(dlg)
        st_struct.setVisible(False)
        st_transport = QLabel(""); st_transport.setWordWrap(True)
        st_transport.setStyleSheet("font-size:13px;")
        # (der Knopf "Set up freight cost" neben der Warnung, emm1090, ist seit
        # emm1697 weg: die Felder stehen selbst in der Transport-Karte)
        hv.addWidget(st_transport)
        v.addWidget(hdr_w)

        tw = QTreeWidget(); tw.setColumnCount(5)
        self._bd_rezept_baum = tw          # emm1145: Messung + b-Suite
        tw.setEditTriggers(QTreeWidget.NoEditTriggers)
        # Nutzer-Vorgabe: "ISK/Stk" und "Kosten" interessieren im Baum nicht -
        # das Tool rechnet ja. Die Spalten bleiben im Datenmodell (der Code
        # setzt sie weiter), werden aber ausgeblendet: so bleibt jede
        # bestehende setText-Stelle gueltig und nichts kann kaputtgehen.
        tw.setHeaderLabels([_txt("Item"), _txt("Quantity"), _txt("Action"), "ISK/" + _txt("unit"), _txt("Cost")])
        tw.setColumnHidden(3, True)
        tw.setColumnHidden(4, True)
        # RUHIGERE OPTIK (Nutzer: "weniger Excel-tabellenmaessig"): keine
        # Zebrastreifen, weichere Trennlinien und mehr Zeilenabstand. Der
        # Baum soll wie eine Gliederung wirken, nicht wie ein Datenblatt.
        tw.setAlternatingRowColors(False)
        tw.setRootIsDecorated(True)
        tw.setIndentation(22)
        tw.setUniformRowHeights(True)
        # KEINE eigene Hintergrundfarbe setzen: mit `background:transparent`
        # schien der dunkle Fensterhintergrund durch, und der Baum wirkte
        # deutlich dunkler als vorher (Nutzer: "den helleren Hintergrund
        # fand ich besser"). Ohne die Angabe greift wieder das globale
        # App-Stylesheet. Die uebrigen Beruhigungen bleiben.
        tw.setStyleSheet(
            "QTreeWidget{border:none; outline:none; font-size:13px;}"
            "QTreeWidget::item{padding:4px 2px; "
            f"border-bottom:1px solid {theme.schleier(0.04)};}}"
            f"QHeaderView::section{{border:none; "
            f"border-bottom:1px solid {theme.BORDER}; padding:6px 2px; "
            f"color:{theme.MUTED}; font-size:11px;}}")
        tw.header().setStretchLastSection(False)
        # Nur noch drei sichtbare Spalten -> mehr Platz fuer den Namen.
        self._make_tree_movable(tw, [560, 110, 260, 130, 140])
        tw.setContextMenuPolicy(Qt.CustomContextMenu)
        # Mehrere Zeilen auswaehlbar - fuer "Rechtsklick -> Blacklist"
        # (Nutzer-Wunsch). Tippen und Namen abgleichen entfaellt damit
        # komplett; genau daran war die Blacklist vorher gescheitert.
        tw.setSelectionMode(QTreeWidget.ExtendedSelection)
        # Dieselbe Absicherung wie beim Runplaner: Qt überschreibt sonst die
        # eigene Blau/Grau-Einfärbung (bauen/kaufen) beim Selektieren einer Zeile.
        from PySide6.QtGui import QPalette as _QPalette2
        _twp = tw.palette()
        _twp.setColor(_QPalette2.HighlightedText, _twp.color(_QPalette2.Text))
        tw.setPalette(_twp)

        def _on_tree_check(item, _col):
            struck = item.checkState(0) == Qt.Checked
            f = item.font(0); f.setStrikeOut(struck)
            for c in range(tw.columnCount()):
                item.setFont(c, f)
        tw.itemChanged.connect(_on_tree_check)
        from PySide6.QtWidgets import QTabWidget, QTableWidget, QTableWidgetItem
        # WARNZEILE UEBER DEN TABS (Nutzer, Sitzung 19). Bewusst HIER und
        # nicht in einem Tab: welche Struktur fehlt, haengt am Inhalt des
        # Plans - ein T2-Schiff braucht womoeglich Refinery, Invention und
        # Fertigung. In der Rezeptstruktur waere die Warnung weg, sobald
        # jemand auf Materialien oder Runplaner wechselt, und genau dort
        # stehen die Zahlen, die zu guenstig sind. Fuer Reaktionen gibt es
        # ausserdem gar keinen eigenen Tab.
        try:
            _fehlt_st = self._fehlende_bau_strukturen(
                tree, type_id,
                getattr(self._bd_recipes, "reaction_products", None) or set(),
                getattr(self, "_bd_reaction_stages", None), _is_invented)
        except Exception:
            _fehlt_st = []
        if _fehlt_st:
            _lbl_map = dict(self._STRUCT_ACTIVITIES)
            _namen = ", ".join(_txt(_lbl_map.get(_k, _k)) for _k, _kr in _fehlt_st)
            _kritisch = any(_kr for _k, _kr in _fehlt_st)
            # PUNKT D (Sitzung 20): "Index 0" stimmt nur, wenn wirklich keiner
            # gefunden wurde. Ist einer GELIEHEN - aus einem anderen System,
            # weil dieser Stufe keine Struktur zugewiesen ist -, dann ist die
            # Zahl plausibel und die Herkunft falsch. Das ist die gefaehrlichere
            # Lage, also wird sie benannt statt mit "0" verwechselt.
            _geliehen = getattr(self, "_bd_index_geliehen", None) or {}
            _gl = [(_k, _geliehen[_k]) for _k, _kr in _fehlt_st if _k in _geliehen]
            _warn_lbl = QLabel()
            _warn_lbl.setWordWrap(True)
            if _kritisch:
                # Reaktionen ohne Refinery sind in EVE nicht bloss unbekannt,
                # sondern unmoeglich - das darf nicht wie ein Schoenheits-
                # fehler aussehen.
                _warn_lbl.setText(_txt(
                    "\u26a0 No structure for: {stages}. Reactions REQUIRE a "
                    "refinery with a reactor module \u2013 they cannot run in an "
                    "NPC station at all. Job fees are calculated with system "
                    "cost index 0, so the profit shown here is too high."
                ).format(stages=_namen))
                _warn_lbl.setStyleSheet(
                    f"color:{theme.RED}; font-weight:700; padding:6px 8px;")
            else:
                _warn_lbl.setText(_txt(
                    "\u26a0 No structure for: {stages}. Job fees are calculated "
                    "with system cost index 0, so the profit shown here is too "
                    "high. Add a structure or an NPC station under "
                    "Setup \u2192 Structures."
                ).format(stages=_namen))
                _warn_lbl.setStyleSheet(
                    f"color:{theme.AMBER}; font-weight:700; padding:6px 8px;")
            if _gl:
                # NICHT statt der Warnung, sondern DAZU: die fehlende Struktur
                # bleibt das Problem, die geliehene Zahl erklaert nur, warum
                # die Job-Kosten trotzdem plausibel aussehen.
                _gl_txt = ", ".join(
                    "{a}: {v:.2f} % ({s})".format(
                        a=_txt(_lbl_map.get(_k, _k)), v=_w * 100.0, s=_s)
                    for _k, (_w, _s) in _gl)
                _warn_lbl.setText(_warn_lbl.text() + " " + _txt(
                    "The cost index is not 0 here but BORROWED from another "
                    "system \u2013 {liste}. The number looks plausible, its "
                    "origin is wrong."
                ).format(liste=_gl_txt))
            v.addWidget(_warn_lbl)
        # KEIN VERKAUFSCHARAKTER (emm567): dieselbe Stelle wie die Struktur-
        # Warnung - sie betrifft wie diese den Gewinn ueber allen Tabs. Wird
        # in `_fill_sellchar` nachgefuehrt: Daten kommen oft erst, wenn der
        # Bauplan schon offen ist.
        _gw_lbl = QLabel(self.bd_gebuehren_hinweis(self.settings))
        _gw_lbl.setWordWrap(True)
        _gw_lbl.setStyleSheet(
            f"color:{theme.AMBER}; font-weight:700; padding:6px 8px;")
        _gw_lbl.setVisible(bool(_gw_lbl.text()))
        self._bd_gebuehr_lbl = _gw_lbl
        v.addWidget(_gw_lbl)
        _tabs = QTabWidget()
        # (emm1694) die Reiter als animierte Knoepfe - VOR dem ersten Reiter
        from .sci_knopf import SciReiter as _Reiter1694
        _tabs.setTabBar(_Reiter1694(_tabs))
        _tabs.setDocumentMode(True)             # Reiter ueber die ganze Breite
        _tabs.tabBar().setExpanding(True)       # (setzt Qt dabei zurueck)
        self._bd_tabs_w = _tabs          # Checkliste (emm1044)
        # Eigene, deutlich fettere Tab-Optik nur für dieses Dialog-Herzstück (Rezept-
        # Struktur/Bau-Reihenfolge/Runplaner) - größer + kräftiger als die generische
        # QTabBar-Optik aus theme.py, damit die drei Ansichten sofort als DIE zentrale
        # Navigation des Bauplans erkennbar sind.
        _tabs.setStyleSheet(
            f"QTabWidget::pane {{ border: 1px solid {theme.BORDER}; top: -1px; "
            f"background: {theme.BG}; }}"
            f"QTabBar::tab {{ background: {theme.PANEL2}; color: {theme.MUTED}; "
            f"padding: 13px 28px; font-size: 15px; font-weight: 700; "
            f"border: 1px solid {theme.BORDER}; border-bottom: none; "
            f"border-top-left-radius: {theme.RAD_GROSS}; "
            f"border-top-right-radius: {theme.RAD_GROSS}; "
            f"margin-right: 4px; }}"
            f"QTabBar::tab:selected {{ background: {theme.CYAN_FILL}; color: {theme.CYAN}; "
            f"font-weight: 800; border: 1px solid {theme.CYAN}; }}"
            f"QTabBar::tab:hover {{ color: {theme.TEXT}; }}")
        struct_w = QWidget()
        struct_v = QVBoxLayout(struct_w)
        struct_v.setContentsMargins(0, 0, 0, 0); struct_v.setSpacing(6)
        tw_toolbar = QHBoxLayout()
        tw_expcol_btn = QPushButton(_txt("\u229e Expand all"))
        tw_expcol_btn.setToolTip(_txt("Expand/collapse all levels in the recipe structure."))
        tw_expcol_btn.setCheckable(True)
        tw_expcol_btn.setMaximumWidth(120)

        def _tw_toggle_expand(checked):
            tw_expcol_btn.setText(_txt("\u229f Collapse all") if checked else _txt("\u229e Expand all"))
            if checked:
                _fn1469 = getattr(self, "_bd_baum_alles_bauen", None)
                if _fn1469 is not None:
                    _fn1469()
            (tw.expandAll if checked else tw.collapseAll)()
        tw_expcol_btn.toggled.connect(_tw_toggle_expand)
        self._bd_baum_alle_btn = tw_expcol_btn          # fuer die b-Suite
        tw_toolbar.addWidget(tw_expcol_btn)
        # BAUZEIT AUCH HIER (emm955, Discord Robust 18.11.2026: "when a user
        # changes Production Depth under Recipe Structure, you need to tab
        # to Run Planner to see the time"). KEINE zweite Rechnung: die Zeile
        # zeigt die Gesamtzeit, die der Run planner gerade gerechnet hat
        # (`_bd_bauzeit_zeigen`), und aendert sich mit ihm - auch wenn dort
        # Charaktere an- oder abgehakt werden (Nutzer: "wechselt man danach
        # die charaktereslots im runplaner, wirds im Recipe structure
        # angepasst").
        self._bd_bauzeit_lbl = QLabel("")
        # SICHTBAR (emm956, Nutzer mit Bild: "recipe keine bauzeit" - die
        # Zeile stand da, grau und ganz rechts am Rand, er hat sie nicht
        # gesehen): direkt neben "Expand all", amber und fett.
        self._bd_bauzeit_lbl.setStyleSheet(
            f"color:{theme.AMBER}; font-weight:bold; padding-left:10px;")
        self._bd_bauzeit_lbl.setToolTip(_txt(
            "The same total time the Run planner shows - for the characters "
            "and slots ticked there. Change them in the Run planner and this "
            "line follows."))
        # (emm1090) NICHT MEHR IN DER LEISTE: die Bauzeit steht jetzt als
        # Karte oben neben der Marge. Das Label bleibt MIT PARENT bestehen
        # (jede setText-Stelle gilt weiter), ist aber unsichtbar.
        self._bd_bauzeit_lbl.setParent(dlg)
        self._bd_bauzeit_lbl.setVisible(False)
        tw_toolbar.addStretch()
        self._bd_bauzeit_zeigen()
        struct_v.addLayout(tw_toolbar)
        struct_h = QHBoxLayout()
        struct_h.setContentsMargins(0, 0, 0, 0); struct_h.setSpacing(8)
        struct_h.addWidget(tw, 1)
        struct_v.addLayout(struct_h, 1)
        _rightcol = QWidget()
        _rcv = QVBoxLayout(_rightcol)
        _rcv.setContentsMargins(0, 0, 0, 0); _rcv.setSpacing(8)
        # "Bau-Strategie": alle drei Bauen/Kaufen-Entscheidungs-Schalter in EINER
        # Sektion, einheitlicher Checkbox-Stil, keine sichtbaren Erklärtexte mehr
        # (stehen nur noch als Tooltip - spart Platz, jeder Schalter hat schon
        # eine ausführliche Erklärung beim Draufhalten).
        _strat_panel = QWidget()
        _spv = QVBoxLayout(_strat_panel)
        _spv.setContentsMargins(10, 4, 6, 4); _spv.setSpacing(6)
        _spv.addWidget(fbtn)
        _spv.addWidget(pbtn)
        _spv.addWidget(asset_cb)
        _spv.addWidget(paid_cb)
        _spv.addWidget(stock_scope_cb)
        _spv.addWidget(asset_age_lbl)
        # Nutzer-Vorgabe: k\u00fcrzere Titel und standardm\u00e4ssig EINGEKLAPPT.
        # Die Seitenleiste war ein Block aus vier dauerhaft offenen Panels -
        # man scrollte an Einstellungen vorbei, die man selten anfasst.
        # REIHENFOLGE nach dem Arbeitsablauf (Nutzer-Vorgabe): erst die
        # Grundentscheidung, dann die Tiefe, dann die Feinheiten. Alles
        # EINGEKLAPPT beim Oeffnen - man sucht sich gezielt, was man braucht,
        # statt an vier offenen Panels vorbeizuscrollen.
        # AN self MERKEN (Sitzung 17): das Tutorial zeigt auf diese Karte.
        self._bd_karte_bauenkaufen = self._collapsible(
            _txt("Build or buy?"),
            _strat_panel, expanded=True, accent=theme.CYAN)
        _rcv.addWidget(self._bd_karte_bauenkaufen)   # Nutzer, Sitzung 17: standard offen
        # AN self MERKEN (18.09.2026): das Tutorial laesst beide Karten blinken.
        self._bd_karte_tiefe = self._collapsible(
            _txt("Production depth"),   # ohne Zahnrad (Nutzer, Sitzung 17)
            self._build_depth_panel(), expanded=True, accent=theme.AMBER,   # standard offen
            tip=_txt("From which stage of the chain do you build yourself? Sets the "
                     "category ticks below \u2013 a shortcut, not a second setting."))
        _rcv.addWidget(self._bd_karte_tiefe)
        # BAU-STRUKTUREN JE BAUPLAN (emm720, Nutzer 25.10.2026: "koennen wir
        # einbauen, dass man Bauplan unabhaengig von der Standard Struktur
        # wahl die man im Structure Tab festlegt, trotzdem einen Bauplan auf
        # andere Bau-Strukturen (die natuerlich verlinkt sind) zwingen kann?
        # ... Also 4 Dropdowns wo man selber strukturen fuer den einen
        # Bauplan erwaehlen kann und die rechnungen steuern und Rig bonis
        # alles angepasst wird?"). Es sind FUENF Stufen, nicht vier -
        # dieselben wie im Structures-Tab (_STRUCT_ACTIVITIES, inkl.
        # Invention; "research"/"copy" haben dort bewusst keinen Topf).
        # Erster Eintrag je Dropdown "wie im Structures-Tab" - so entscheidet
        # man JE Stufe, ob man ueberhaupt abweicht. Untereinander, nicht
        # nebeneinander (die Leiste ist 380 px, die Namen lang); der volle
        # Name steht im Tooltip. Angeboten werden nur Strukturen, die die
        # Stufe laut EVE koennen (_struct_kann - dieselbe Sitzung-19-Regel,
        # die bei der globalen Zuweisung erst nachtraeglich eingebaut werden
        # musste; hier von Anfang an, dann gibt es die unmoegliche Wahl
        # gar nicht erst).
        _so_panel = QWidget()
        _sov = QVBoxLayout(_so_panel)
        _sov.setContentsMargins(10, 4, 6, 4); _sov.setSpacing(3)
        _so_combos = {}
        _so_warn = QLabel("")
        _so_warn.setWordWrap(True)
        _so_warn.setStyleSheet(f"font-size:11px; color:{theme.AMBER};")
        _so_warn.setVisible(False)

        def _so_fill():
            """Dropdowns aus Settings + Plan-Zustand fuellen. Zeigt der
            Hinweis-Zeile, wenn eine GESPEICHERTE Wahl ins Leere zeigt
            (Struktur geloescht oder kann die Stufe nicht mehr) - gerechnet
            wird dann mit dem Structures-Tab, und zwar NICHT still: genau
            dafuer steht der Text da. Der Eintrag im Plan bleibt erhalten,
            bis der Nutzer neu waehlt - blosses Oeffnen loescht nichts."""
            _ov_so = getattr(self, "_bd_struct_override", None) or {}
            _structs_so = self.settings.get("bau_structures", []) or []
            _tot_so = []
            for _ak, _cb in _so_combos.items():
                _cb.blockSignals(True)
                _cb.clear()
                _cb.addItem(" " + _txt("like Structures tab"), None)
                for _s_so in _structs_so:
                    if not self._struct_kann(_s_so, _ak):
                        continue        # kann die Stufe laut EVE nicht
                    _nm_so = str(_s_so.get("name") or _s_so.get("id"))
                    _cb.addItem(" " + _nm_so, _s_so.get("id"))
                    _cb.setItemData(_cb.count() - 1, _nm_so, Qt.ToolTipRole)
                _sid_so = _ov_so.get(_ak)
                _ix_so = _cb.findData(_sid_so) if _sid_so else 0
                if _sid_so and _ix_so < 0:
                    _tot_so.append(_txt(_cb.property("stufe_label") or _ak))
                    _ix_so = 0
                _cb.setCurrentIndex(max(0, _ix_so))
                _cb.setToolTip(_cb.currentText().strip())
                _cb.blockSignals(False)
            if _tot_so:
                _so_warn.setText("\u26a0 " + _txt(
                    "Saved structure for {stages} no longer exists or cannot "
                    "do this stage \u2013 the Structures tab applies until you "
                    "pick again.").format(stages=", ".join(_tot_so)))
                _so_warn.setVisible(True)
            else:
                _so_warn.setVisible(False)

        def _so_changed(_ak):
            _cb = _so_combos[_ak]
            _sid_so = _cb.currentData()
            _ov_so = dict(getattr(self, "_bd_struct_override", None) or {})
            if _sid_so:
                _ov_so[_ak] = _sid_so
            else:
                _ov_so.pop(_ak, None)
            self._bd_struct_override = _ov_so
            _so_fill()                 # Hinweis ggf. aufraeumen, Tooltip nachziehen
            # Dieselben Optionen wie beim Oeffnen neu herleiten (EINE Quelle:
            # main_window._bd_struct_override_anwenden ruft denselben Block
            # _bau_struct_opts_anwenden) - dann rechnet rebuild() sofort mit
            # den neuen Strukturen, ohne den Dialog neu zu oeffnen.
            try:
                self._bd_struct_override_anwenden()
            except Exception as _so_err:
                self._log_exception("Struktur je Bauplan", str(_so_err))
            rebuild()

        for _ak_so, _lab_so in self._STRUCT_ACTIVITIES:
            _l_so = QLabel(_txt(_lab_so))
            # EIGENER objectName statt "Muted": die Stufe "Invention" heisst
            # hier wie die Invention-KOSTENZEILE anfaengt, und b9 prueft
            # "alle Labels, die mit 'Invention' beginnen, sind bei einer
            # Reaktion versteckt". Dieses Label ist keine Kostenzeile -
            # am Namen unterscheidbar, nicht am Text (emm720).
            _l_so.setObjectName("SoStufe720")
            _l_so.setStyleSheet(f"font-size:11px; color:{theme.MUTED};")
            _sov.addWidget(_l_so)
            _cb_so = QComboBox()
            _cb_so.setProperty("stufe_label", _lab_so)
            _cb_so.currentIndexChanged.connect(
                lambda _i=0, _ak=_ak_so: _so_changed(_ak))
            _so_combos[_ak_so] = _cb_so
            _sov.addWidget(_cb_so)
        _sov.addWidget(_so_warn)
        _so_fill()
        # An self fuer Tests und fuer den Struktur-Tab (Neuladen der
        # Strukturliste soll die Dropdowns des offenen Plans nachziehen).
        self._bd_struct_override_combos = _so_combos
        self._bd_struct_override_warn = _so_warn
        self._bd_struct_override_fill = _so_fill
        self._bd_karte_strukturen = self._collapsible(
            _txt("Build structures (this plan)"),
            _so_panel, expanded=bool(getattr(self, "_bd_struct_override",
                                             None)),
            tip=_txt("Force THIS build plan onto other linked structures "
                     "than the Structures tab chooses \u2013 per stage. Rig "
                     "bonuses, system cost index, tax and role bonus all "
                     "follow the choice. \u201elike Structures tab\u201c = no "
                     "deviation for that stage."))
        # (die Karte wird weiter unten eingehaengt, NACH "Reprocessing" -
        # emm1042)
        # REPROCESSING (1.0.9, Weg B; Nutzer 17./18.09.2026): Compressed Ore
        # statt Minerale kaufen, wenn es am Hub guenstiger ist. Opt-in -
        # Standard aus und eingeklappt, ohne Schalter aendert sich nichts am
        # Plan. Zweite Frage: WO wird reprocesst (Struktur bestimmt Basis).
        _rp_panel = QWidget()
        _rpv = QVBoxLayout(_rp_panel)
        _rpv.setContentsMargins(10, 4, 6, 4); _rpv.setSpacing(6)
        rp_cb = _QCheckBox(_txt("Buy compressed ore instead of minerals"))
        rp_cb.setIcon(icons.icon("package"))
        rp_cb.setToolTip(_txt(
            "Buys compressed ore instead of a mineral when the ore is cheaper \u2013 "
            "with your yield (structure, rig, skills). By-products count as far as "
            "the plan needs them. Batches of 100.\nNeeds: hub scan + \u201eLoad skills\u201c."))
        rp_cb.setChecked(bool(self.settings.get("bau_reprocess_on")))
        _rpv.addWidget(rp_cb)
        # WEG A (Nutzer 19.09.2026: "erraten und einfuegen"): Unrefined-
        # Reaktionen, wo sie je Stueck guenstiger sind als normale Reaktion
        # und Kauf. Die Ausbeute-Annahme (Skills ohne Erz-Skill) ist noch
        # nicht gemessen - das steht sichtbar dabei, bis die Vorschau da ist.
        ru_cb = _QCheckBox(_txt("Use unrefined reactions where cheaper"))
        ru_cb.setIcon(icons.icon("package"))
        ru_cb.setToolTip(_txt(
            "Builds intermediates via their \u201eUnrefined \u2026 Reaction Formula\u201c "
            "when that is cheaper per unit than the normal reaction or buying.\n"
            "Yield: 50 % \u00d7 Scrapmetal Processing. The returned input is credited "
            "but stays on the shopping list.\nNeeds: hub scan + \u201eLoad skills\u201c."))
        ru_cb.setChecked(bool(self.settings.get("bau_unrefined_on")))
        _rpv.addWidget(ru_cb)
        ru_lbl = QLabel(""); ru_lbl.setObjectName("Muted"); ru_lbl.setWordWrap(True)
        ru_lbl.setStyleSheet("font-size:11px;")
        _rpv.addWidget(ru_lbl)
        _rp_row = QHBoxLayout()
        _rp_row.setSpacing(6)
        _rp_at = QLabel(_txt("Reprocess at")); _rp_at.setObjectName("Muted")
        _rp_row.addWidget(_rp_at)
        rp_struct_cb = QComboBox()
        for _s_rp in (self.settings.get("bau_structures", []) or []):
            rp_struct_cb.addItem(" " + str(_s_rp.get("name") or _s_rp.get("id")),
                                 _s_rp.get("id"))
        rp_struct_cb.addItem(" " + _txt("NPC station (50 %)"), "npc")
        _ix_rp = rp_struct_cb.findData(self._reprocess_struktur().get("id"))
        rp_struct_cb.setCurrentIndex(_ix_rp if _ix_rp >= 0 else rp_struct_cb.count() - 1)
        rp_struct_cb.setToolTip(_txt(
            "Where the ore is reprocessed. Refineries (Athanor/Tatara) get their "
            "bonus and reprocessing rig from the structure list; an NPC station "
            "has a flat 50 % base."))
        rp_struct_cb.setEnabled(rp_cb.isChecked() or ru_cb.isChecked())
        _rp_row.addWidget(rp_struct_cb, 1)
        # REPROCESSING-STEUER (emm392, Nutzer 04.10.2026: "werden
        # reprocessing kosten mit einkalkuliert?" -> "ja, in die
        # ausklappbare Karte"): Prozent der Struktur auf den Wert der
        # Ausgaenge; schrumpft die Erz-Ersparnis (Weg B) und die
        # Ruecklaeufer-Gutschrift (Weg A). 0 = wie bisher.
        from PySide6.QtWidgets import QDoubleSpinBox as _QDSB_RP
        _rp_tax_lbl = QLabel(_txt("Tax")); _rp_tax_lbl.setObjectName("Muted")
        _rp_row.addWidget(_rp_tax_lbl)
        rp_tax = _QDSB_RP()
        rp_tax.setRange(0.0, 100.0)
        rp_tax.setDecimals(2)
        rp_tax.setSingleStep(0.5)
        rp_tax.setSuffix(" %")
        # JE STRUKTUR gemerkt (emm496, Nutzer: "einmal eingegebene Steuer
        # soll auf zukuenftig erstellten Bauplaenen uebernommen werden,
        # solange die selbe Reprocessing Struktur gewaehlt ist").
        def _rp_tax_key():
            return str(rp_struct_cb.currentData() or "npc")

        def _rp_tax_gemerkt(key):
            try:
                return float((self.settings.get("bau_reproc_steuer_map")
                              or {}).get(key, 0) or 0.0)
            except (TypeError, ValueError):
                return 0.0
        rp_tax.setValue(_rp_tax_gemerkt(_rp_tax_key()))
        rp_tax.setToolTip(_txt(
            "Reprocessing tax of the structure (set by its owner; shown in the "
            "game's reprocessing window). Charged on the value of the output "
            "materials - it reduces the ore saving and the reprocessing credit."))
        rp_tax.setEnabled(rp_cb.isChecked() or ru_cb.isChecked())
        _rp_row.addWidget(rp_tax)
        _rpv.addLayout(_rp_row)
        rp_lbl = QLabel(""); rp_lbl.setObjectName("Muted"); rp_lbl.setWordWrap(True)
        rp_lbl.setStyleSheet("font-size:11px;")
        _rpv.addWidget(rp_lbl)
        # IMPLANTATE (Nutzer 18.09.2026): Knopf + Zeile direkt unter der
        # Struktur. Erkennung per ESI gegen die SDE-Tabelle, Ergebnis geht in
        # Ausbeute und Charakterwahl ein.
        _rp_imp_row = QHBoxLayout()
        _rp_imp_row.setSpacing(6)
        rp_imp_btn = QPushButton(" " + _txt("Load implants"))
        rp_imp_btn.setIcon(icons.icon("trend_up"))
        rp_imp_btn.setStyleSheet("padding:4px 10px; font-size:11px;")
        rp_imp_btn.setToolTip(_txt(
            "Detects the reprocessing implants (Zainou 'Beancounter' Reprocessing "
            "RX-801/802/804) of all linked characters via ESI. Needs the implant "
            "scope (Settings \u2192 \u201eImplant manufacturing bonus\u201c \u2192 On + "
            "relink). The bonus goes into the yield and the character choice."))
        _rp_imp_row.addWidget(rp_imp_btn)
        rp_imp_hand = QPushButton(" " + _txt("Set by hand\u2026"))
        rp_imp_hand.setStyleSheet("padding:4px 10px; font-size:11px;")
        rp_imp_hand.setToolTip(_txt(
            "Choose the reprocessing implant per character yourself \u2013 e.g. "
            "when it sits in a jump clone (ESI only sees the active clone). "
            "Wins over the ESI detection."))
        _rp_imp_row.addWidget(rp_imp_hand)
        rp_imp_lbl = QLabel(""); rp_imp_lbl.setObjectName("Muted"); rp_imp_lbl.setWordWrap(True)
        rp_imp_lbl.setStyleSheet("font-size:11px;")
        _rp_imp_row.addWidget(rp_imp_lbl, 1)
        _rpv.addLayout(_rp_imp_row)

        def _rp_imp_lbl_refresh():
            _tx = self._reprocess_implants_text()
            rp_imp_lbl.setText(_tx if _tx else _txt("no reprocessing implant detected"))
        _rp_imp_lbl_refresh()

        def _rp_lbl_refresh():
            _ro = self._reprocess_opts()
            if not _ro:
                rp_lbl.setText("")
                rp_lbl.setStyleSheet("font-size:11px;")
                return
            if _ro.get("basis") is None:
                if not _ro.get("on"):
                    rp_lbl.setText("")          # nur Weg A: Struktur ohne Belang
                    rp_lbl.setStyleSheet("font-size:11px;")
                    return
                rp_lbl.setText("\u26a0 " + _txt(
                    "No reprocessing data for this structure – run "
                    "„Load SDE“ once (Setup)."))
                rp_lbl.setStyleSheet(f"font-size:11px; color:{theme.AMBER};")
                return
            _inf = _ro.get("info") or {}
            _teile = [str(_ro.get("struct") or "")]
            if _inf.get("rig"):
                _teile.append(str(_inf["rig"]).replace("Standup ", ""))
            rp_lbl.setText(_txt("Structure base {pct} %").format(
                pct=f"{float(_ro['basis']) * 100.0:.1f}") + " \u00b7 " + " \u00b7 ".join(
                _x for _x in _teile if _x))
            rp_lbl.setStyleSheet("font-size:11px;")
        _rp_lbl_refresh()

        def _rp_karte_nachziehen(_plan):
            """Ergebnis-Zeilen in der Karte (Nutzer 19.09.2026: der Textblock
            ueber der Materialliste war "komisch und ueberladen"): Weg B -
            Ersparnis und Anzahl Erze; Weg A - wie viele Zwischenmaterialien
            den Unrefined-Weg gehen, "warum nicht" im Tooltip."""
            _rpp = (_plan or {}).get("reprocess") or {}
            _sch = _rpp.get("schritte") or []
            _erz = [_s for _s in _sch if _s.get("art") != "unrefined"]
            _unr = [_s for _s in _sch if _s.get("art") == "unrefined"]
            _rp_lbl_refresh()
            if rp_cb.isChecked() and _rpp.get("basis") is not None:
                # MARKT KNAPP (emm491): der Tausch war gewollt, aber am Hub
                # liegt zu wenig Erz - der Rest bleibt Mineral. Ohne diese
                # Zeile saehe das wie ein Rechenfehler aus ("warum kauft er
                # ploetzlich wieder Minerale?").
                _mk = _rpp.get("markt_knapp") or []
                _mk_txt = "\u26a0 " + _txt("market short of {n} ore(s)").format(
                    n=len(_mk))
                if _erz:
                    _z = "\u267b " + _txt("saves {isk} \u00b7 {n} ores").format(
                        # (emm1577) mit den Buechern die Zahl ueber die
                        # echte Markttiefe, nicht zum besten Preis
                        isk=isk(_rpp.get("ersparnis_tief",
                                         _rpp.get("ersparnis")) or 0.0),
                        n=len(_erz))
                    if _rpp.get("mit_fracht"):
                        _z += " \u00b7 " + _txt("incl. freight")
                    if _mk:
                        _z += " \u00b7 " + _mk_txt
                elif _rpp.get("erz_on") and _mk:
                    # Gar kein Tausch, und der Grund ist der MARKT, nicht
                    # der Preis - "kein Erz ist guenstiger" waere falsch.
                    _z = "\u267b " + _mk_txt
                elif _rpp.get("erz_on"):
                    _z = "\u267b " + _txt("no compressed ore is cheaper")
                else:
                    _z = ""
                if _z:
                    rp_lbl.setText((rp_lbl.text() + "\n" if rp_lbl.text() else "") + _z)
            _ru_lbl_refresh()
            if ru_cb.isChecked():
                _abg = _rpp.get("unrefined_abgelehnt") or {}
                if _unr:
                    ru_lbl.setText(ru_lbl.text() + "\n\u267b " + _txt(
                        "{n} intermediates via unrefined reaction").format(n=len(_unr)))
                elif _rpp.get("unrefined_on"):
                    ru_lbl.setText(ru_lbl.text() + "\n\u267b " + _txt(
                        "no unrefined reaction is cheaper"))
                if _abg:
                    ru_lbl.setToolTip(_txt("Unrefined reaction not cheaper for: {liste}").format(
                        liste=", ".join(
                            "{m} ({pct} %)".format(m=str(names.get(_m) or _m),
                                                   pct=f"{float(_e['aufpreis_pct']):+.0f}")
                            for _m, _e in sorted(_abg.items())
                            if _e.get("aufpreis_pct") is not None)))
                else:
                    ru_lbl.setToolTip("")
        self._bd_rp_karte_nachziehen = _rp_karte_nachziehen

        def _rp_namen_nachziehen():
            # `kandidaten()` erkennt komprimierte Erze am NAMEN. Wurde der
            # Schalter erst im offenen Dialog gesetzt, sind die Erz-Namen
            # noch nicht aufgeloest - einmal nachziehen (ESI cacht sie).
            try:
                _oids = self._reprocess_erz_ids(self._bd_pricemap.get)
                _fehlt = [_i for _i in _oids if _i not in names]
                if _fehlt:
                    names.update(esi.resolve_names(_fehlt))
            except Exception as _ne:
                self._log_exception("Reprocessing: Erz-Namen", str(_ne))

        def _rp_opts_setzen():
            _ro = self._reprocess_opts()
            if _ro:
                self._bd_opts["reprocess"] = _ro
            else:
                self._bd_opts.pop("reprocess", None)
            _rp_lbl_refresh()

        def _rp_imp_fertig():
            _rp_imp_lbl_refresh()
            if rp_cb.isChecked() or ru_cb.isChecked():
                _rp_opts_setzen()
                rebuild()
        rp_imp_btn.clicked.connect(lambda: self._load_reproc_implants(_rp_imp_fertig))
        rp_imp_hand.clicked.connect(lambda: self._reproc_implants_hand(fertig=_rp_imp_fertig))
        self._bd_reprocess_imp_fertig = _rp_imp_fertig      # b-Suite
        self._bd_reprocess_imp_btn = rp_imp_btn
        self._bd_reprocess_imp_lbl = rp_imp_lbl

        def _rp_toggle(checked=False):
            self.settings["bau_reprocess_on"] = bool(checked)
            config.save_settings(self.settings)
            rp_struct_cb.setEnabled(bool(checked) or ru_cb.isChecked())
            rp_tax.setEnabled(bool(checked) or ru_cb.isChecked())
            if checked:
                _rp_namen_nachziehen()
            _rp_opts_setzen()
            rebuild()
            _rp_ladder_nachziehen()
        rp_cb.clicked.connect(_rp_toggle)
        rp_cb.clicked.connect(lambda *_a: self._cl_merken("repro"))

        def _rp_ladder_nachziehen():
            # NACH DEM SCHALTER DIE ORDERBUCH-PREISE NACHHOLEN (Nutzer
            # 19.09.2026: "ich moechte nicht Recalculate druecken"). Die
            # Einkaufsliste aendert sich mit dem Schalter grundlegend (Erz
            # statt Minerale, andere Inputs) - die gecachten Buecher kennen
            # die neuen Positionen nicht. Nur wenn es schon Orderbuch-Preise
            # gibt (sonst rechnet der Plan ohnehin mit Flachpreisen, wie
            # jeder andere Schalter auch) und der Plan nicht eingefroren ist.
            if (self._bd_ladder_ctx(qty_spin.value()) is not None
                    and not getattr(self, "_bd_frozen", None)):
                try:
                    _ladder_refresh()
                except Exception as _lr:
                    self._log_exception("Reprocessing: Orderbuch nach Schalter", str(_lr))

        def _ru_lbl_refresh():
            # SCRAPMETAL-PFAD (gemessen 19.09.2026): 50 % x Scrapmetal Processing
            # des besten Charakters - die Struktur oben spielt hier keine Rolle.
            if not ru_cb.isChecked():
                ru_lbl.setText("")
                return
            _cid_s, _f_s = industry.bester_scrap_char(
                self.settings.get("bau_char_skills", {}) or {},
                industry.reprocess_skill_ids())
            if _f_s is None:
                ru_lbl.setText(_txt("Unrefined: 50 % \u00d7 Scrapmetal Processing \u2013 "
                                    "no skills loaded"))
                return
            _nm_s = {int(_ch["character_id"]): (_ch.get("character_name")
                                                or str(_ch["character_id"]))
                     for _ch in store.list_characters()}.get(_cid_s, str(_cid_s))
            ru_lbl.setText(_txt("Unrefined: {pct} % \u00b7 {char} (50 % \u00d7 Scrapmetal "
                                "Processing, structure does not apply)").format(
                pct=f"{industry.scrap_ausbeute(_f_s) * 100.0:.1f}", char=_nm_s))

        def _ru_toggle(checked=False):
            self.settings["bau_unrefined_on"] = bool(checked)
            config.save_settings(self.settings)
            rp_struct_cb.setEnabled(bool(checked) or rp_cb.isChecked())
            rp_tax.setEnabled(bool(checked) or rp_cb.isChecked())
            _ru_lbl_refresh()
            _rp_opts_setzen()
            rebuild()
            _rp_ladder_nachziehen()
        ru_cb.clicked.connect(_ru_toggle)
        ru_cb.clicked.connect(lambda *_a: self._cl_merken("repro"))
        _ru_lbl_refresh()
        self._bd_unrefined_cb = ru_cb
        self._bd_unrefined_lbl = ru_lbl

        def _rp_struct_changed(_i=0):
            self.settings["bau_reprocess_struct"] = rp_struct_cb.currentData()
            config.save_settings(self.settings)
            # STEUER JE STRUKTUR (emm496, Nutzer: "aendert man sie, faellt
            # die Tax auf 0 zurueck bei aktuell geoeffnetem plan"): das
            # Feld springt auf die gemerkte Steuer der NEUEN Struktur -
            # ohne Eintrag auf 0. setValue feuert editingFinished nicht,
            # gerechnet wird gleich darunter ueber _rp_opts_setzen.
            rp_tax.setValue(_rp_tax_gemerkt(_rp_tax_key()))
            if rp_cb.isChecked() or ru_cb.isChecked():
                _rp_opts_setzen()
                rebuild()
        rp_struct_cb.currentIndexChanged.connect(_rp_struct_changed)

        def _rp_tax_changed():
            try:
                _neu_tax = float(rp_tax.value())
            except (TypeError, ValueError):
                _neu_tax = 0.0
            _k_tax = _rp_tax_key()
            if abs(_rp_tax_gemerkt(_k_tax) - _neu_tax) < 1e-9:
                return
            _m_tax = dict(self.settings.get("bau_reproc_steuer_map") or {})
            _m_tax[_k_tax] = _neu_tax
            self.settings["bau_reproc_steuer_map"] = _m_tax
            config.save_settings(self.settings)
            if rp_cb.isChecked() or ru_cb.isChecked():
                _rp_opts_setzen()
                rebuild()
                _rp_ladder_nachziehen()
        rp_tax.editingFinished.connect(_rp_tax_changed)
        self._bd_reproc_tax = rp_tax                      # b-Suite
        self._bd_reprocess_cb = rp_cb
        self._bd_reprocess_struct_cb = rp_struct_cb
        self._bd_reprocess_lbl = rp_lbl
        _rcv.addWidget(self._collapsible(
            _txt("Reprocessing"), _rp_panel,
            expanded=True, accent=theme.AMBER))   # Nutzer 27.09.2026: offen
        # "BUILD STRUCTURES (THIS PLAN)" EINS TIEFER (emm1042, Nutzer
        # 26.11.2026: "unterhalb von Reprocessing - dann sind alle offenen
        # wichtigen Sachen oben und die standard geschlossenen unten").
        _rcv.addWidget(self._bd_karte_strukturen)
        # DIREKT UNTER PRODUCTION DEPTH (Nutzer 18.09.2026: "schieb das
        # bitte hoeher, da wo man es sieht"). STANDARD JETZT OFFEN (Nutzer
        # 27.09.2026: "im Bauplan den Reprocessing ausklappen als Standard" -
        # frueher, 26.09., hatte er es zu gewuenscht).
        # BLACKLIST DIREKT UNTER DIE FERTIGUNGSTIEFE (Nutzer, Sitzung 20).
        # Beide beantworten "was soll gar nicht erst im Plan auftauchen" -
        # die Fertigungstiefe grob nach Stufe, die Blacklist nach Gruppe und
        # Name. Die Blaupausen-Frage darunter ist die feinste Stufe.
        _rcv.addWidget(self._collapsible(
            _txt("Blacklist"),
            # STANDARD ZU (Nutzer 10.10.2026: "im Bauplan Blacklist und Do i
            # have the blueprints bitte standardmaessig ab jetzt eingeklappt
            # lassen" - ERSETZT den Sitzung-20-Entscheid "Standard offen").
            self._build_blacklist_compact(), expanded=False, accent=theme.AMBER))
        # TITEL SAGT, WAS DIE HAEKCHEN TUN (Nutzer, Sitzung 20: "Categories
        # sagt zu wenig ueber die Funktionalitaet aus ... eher: habe ich
        # Blueprints oder muss ich kaufen"). Die Karte ist die feine Fassung
        # der "Fertigungstiefe" darueber: je Kategorie entscheidet sie, ob das
        # Werkzeug annehmen darf, dass du selbst baust.
        # Die zwei Invention-Haken sind HIER RAUS und stehen im
        # Invention-Reiter, direkt unter ihrer Mengenrechnung - eine Karte,
        # eine Frage.
        _rcv.addWidget(self._collapsible(
            _txt("Build yourself, per category"),
            self._build_bp_ownership_panel(with_head=False),
            expanded=False, accent=theme.CYAN))
        _rcv.addStretch()
        # EINHEITLICHE BREITE aller drei Bauplan-Seitenleisten (Nutzer:
        # "einheitliches Layout bitte ueberall"). Vorher: Rezept-Struktur 380,
        # Runplaner 600, Blueprints 340 - dieselben Klapp-Karten sahen dadurch
        # in jedem Tab anders aus. Die App-Navigation links (sidebar 196,
        # rail 210) bleibt unberuehrt, das ist ein anderer Zweck.
        _rightcol.setFixedWidth(380)
        # In eine QScrollArea packen: vorher zwang die volle gestapelte Höhe
        # aller 4 aufgeklappten Panels (Assets/Inventions/Blueprints/Blacklist)
        # das ganze Bauplan-Fenster zu einer Mindesthöhe, die man nicht
        # unterschreiten konnte, selbst mit dlg.setMinimumSize() niedriger
        # gesetzt - Qt nimmt das Maximum aus beidem. Jetzt kann die rechte
        # Spalte bei wenig Platz einfach scrollen statt das Fenster aufzuzwingen.
        _rightcol_scroll = QScrollArea()
        _rightcol_scroll.setWidgetResizable(True)
        _rightcol_scroll.setFrameShape(QFrame.NoFrame)
        _rightcol_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        _rightcol_scroll.setMinimumHeight(120)
        _rightcol_scroll.setWidget(_rightcol)
        _rightcol_scroll.setFixedWidth(380)
        struct_h.addWidget(_rightcol_scroll)
        tab_icon(_tabs, struct_w, _txt("Recipe structure"), "blueprint")
        # "Bau-Reihenfolge" als eigener Tab ist raus (war redundant zum
        # Runplaner - der zeigt dieselbe Bau-Reihenfolge, nur zusätzlich mit
        # Charakter-Zuteilung. Die eine wirklich einzigartige Info dort war die
        # "Überschuss"-Spalte - die steht jetzt im Runplaner selbst). bo_tree
        # bleibt als (nie angezeigtes) Objekt bestehen, weil die bestehende
        # Füll-Logik weiter unten in rebuild() noch darauf zugreift - so bleibt
        # diese tief verschachtelte Stelle unangetastet, statt sie herauszureißen
        # und ein neues Risiko einzugehen.
        bo_tree = QTreeWidget(); bo_tree.setColumnCount(4)
        bo_tree.setEditTriggers(QTreeWidget.NoEditTriggers)
        bo_tree.setHeaderLabels([_txt("Build (category / component)"), "Runs",
                                 _txt("Units"), _txt("Surplus")])
        # ⏱ Runplaner-Tab (Char → Item → Runs, aus dem aktuellen Plan)
        sched_w = QWidget(); sched_v = QVBoxLayout(sched_w)
        sched_v.setContentsMargins(4, 0, 4, 4)
        # Diese Zeile ist eine AUFFORDERUNG, kein Dauertext - _fill_bauplan_schedule
        # ersetzt sie, sobald Charaktere da sind. Bleibt daher stehen.
        sched_hdr = QLabel(_txt("Tick build characters in the setup + \u201eLoad skills\u201c."))
        sched_hdr.setWordWrap(True); sched_hdr.setStyleSheet("font-weight:600;")
        sched_v.addWidget(sched_hdr)
        sched_sub = QLabel(""); sched_sub.setObjectName("Muted"); sched_sub.setWordWrap(True)
        sched_v.addWidget(sched_sub)
        sched_bp_warn = QLabel(""); sched_bp_warn.setWordWrap(True)
        sched_bp_warn.setVisible(False)
        sched_v.addWidget(sched_bp_warn)
        # (emm1782) "einige Inventions sind fehlgeschlagen" - gefuellt in
        # `_inv_runde_meldung`.
        _inv_lbl82 = QLabel(""); _inv_lbl82.setWordWrap(True)
        _inv_lbl82.setStyleSheet(
            f"color:{theme.AMBER}; border:1px solid {theme.AMBER_DIM}; "
            f"border-radius:{theme.RAD_KLEIN}; padding:6px 10px; "
            f"font-weight:700;")
        _inv_lbl82.setVisible(False)
        sched_v.addWidget(_inv_lbl82)
        self._bd_inv_runde_lbl = _inv_lbl82
        # --- Pro-Bauplan-Einstellungen: Blaupausen-Kopien \u00d7 Runs je Stufe ----------
        # Kompakt gestapelt statt 7-spaltiges Grid -- passt in die schmale Sidebar
        # und lässt sich einklappen, wenn man die Tabs (die eigentliche Stärke des
        # Tools) mehr Höhe geben will.
        from PySide6.QtWidgets import (QSpinBox as _SB, QCheckBox as _CB)
        if getattr(self, "_bd_bp", None) is None:
            # Endprodukt: braucht es Invention? Dann übernimmt die Invention-
            # Tab-Logik weiter unten die genaue Ableitung (Erfolge × Runs/BPC).
            # Braucht es KEINE Invention (T1, direkt gebaut), nehmen wir einfach
            # BPO/unbegrenzt an - Vereinfachung, damit man nicht erst angeben
            # muss, ob man die Blaupause hat, um bauen zu können.
            _end_needs_inv = False
            try:
                _bp0 = self._bd_recipes.product_to_bp.get(type_id) if getattr(
                    self, "_bd_recipes", None) else None
                if _bp0:
                    _end_needs_inv = bool(self._bd_recipes.invention_for_bpc.get(_bp0[0]))
            except Exception:
                pass
            self._bd_bp = {
                "end": ({"copies": 1, "runs": 1, "bpo": False} if _end_needs_inv
                       else (self._bd_lookup_owned_bp_for_item(type_id)
                             or {"copies": 999999, "runs": 1, "bpo": True})),
                # Komponenten/Reaktionen: Fallback für Items OHNE ESI-Daten
                # (unbegrenzt angenommen, wie bisher) - für Items MIT
                # ESI-Daten zählt eh die genaue Pro-Item-Zahl (per_item_cap),
                # nicht dieser Wert.
                "component": {"copies": 1, "runs": 1, "bpo": True},
                "reaction": {"copies": 1, "runs": 1, "bpo": True},
                "manual": False}
        bpcard = QWidget()
        _bg = QVBoxLayout(bpcard); _bg.setContentsMargins(0, 2, 0, 2); _bg.setSpacing(6)
        self._bd_bp_widgets = {}

        def _refill_schedule(*_a):
            self._fill_bauplan_schedule(plan_ref.get("plan"), res["names"], type_id,
                                        qty_spin.value(), sched_hdr, sched_sub, sched_tree,
                                        bp_tbl=bp_tab_tbl, bp_warn_lbl=sched_bp_warn)
        _stage_colors = {"end": theme.AMBER, "component": theme.BLUE,
                         "reaction": theme.VIOLET}
        # Ohne Emoji (Sitzung 16): die Farbe links unterscheidet die Stufen
        # bereits, ein zweites Signal braucht es nicht.
        for _key, _lab in (("end", _txt("End product")),
                           ("component", _txt("Components")),
                           ("reaction", _txt("Reactions"))):
            blk = QFrame()
            blk.setStyleSheet(
                f"QFrame{{background:{theme.PANEL2}; "
                f"border:1px solid {theme.BORDER}; border-radius:{theme.RAD};}}")
            bv = QVBoxLayout(blk); bv.setContentsMargins(8, 7, 8, 7); bv.setSpacing(5)
            lbl = QLabel(_lab)
            lbl.setStyleSheet(f"color:{_stage_colors[_key]}; font-weight:800; "
                              f"font-size:15px;")
            bv.addWidget(lbl)
            # Reine Anzeige, nicht mehr editierbar - Endprodukt kommt automatisch
            # aus der Invention-Erfolgschance (falls nötig) oder wird als BPO
            # angenommen; Komponenten/Reaktionen kommen aus "🛰 Alles aus ESI
            # laden" oben (pro Item genau, siehe Blueprints-Tab), Items ohne
            # eigene Blaupause werden dabei als unbegrenzt verfügbar angenommen
            # (du kaufst/kopierst sie eben) statt den Plan zu blockieren.
            info_lbl = QLabel(""); info_lbl.setWordWrap(True)
            info_lbl.setStyleSheet(f"color:{theme.TEXT}; font-size:13px;")
            bv.addWidget(info_lbl)
            status_lbl = QLabel(""); status_lbl.setWordWrap(True)
            status_lbl.setContentsMargins(0, 2, 0, 2)
            status_lbl.setStyleSheet(
                f"color:{theme.GREEN}; font-size:11px; line-height:150%; padding:2px 0;")
            bv.addWidget(status_lbl)
            capl = QLabel(""); capl.setObjectName("Muted"); capl.setStyleSheet("font-size:11px;")
            bv.addWidget(capl)
            self._bd_bp_widgets[_key] = {"info_lbl": info_lbl, "status_lbl": status_lbl,
                                         "cap": capl}
            _bg.addWidget(blk)
        self._bd_refresh_bp_stage_info()   # Labels initial befüllen
        # "SPLIT MYSELF (NO CHAR)" IST WEG (emm1043, Nutzer 26.11.2026: "ich
        # weiss nichtmal was das fuer eine Box ist? weg damit"). REGEL 7a: ein
        # frueher gespeicherter Haken darf nichts mehr steuern - der Runplaner
        # teilt IMMER auf die Charaktere auf.
        self._bd_bp["manual"] = False
        # t("Blueprints per stage") und "Andere Blaupausen" wandern jetzt in den
        # Blueprints-Tab (mehr Platz für die Haupt-Tabs) - hier nur bauen,
        # eingehängt wird weiter unten bei der Blueprints-Tab-Konstruktion.
        _bp_stage_collapsible = self._collapsible(
            _txt("Blueprints per stage"), bpcard, expanded=False, accent=theme.MUTED,
            tip=_txt("Copies \u00d7 runs per stage (end product/components/reactions) "
                     "\u2013 for this build plan only, remembered with \u201eSave build "
                     "plan\u201c."))
        # Bau-Charaktere direkt im Runplaner (wer baut/reagiert). Änderung → Plan neu füllen.
        self._char_roles_on_change = _refill_schedule
        # AUFGEKLAPPT (Nutzer, Sitzung 16). Nicht nur Geschmack: bei einer
        # frischen Installation ist KEIN Rollen-Haken gesetzt. Zugeklappt
        # sieht der Nutzer nicht, dass er noch niemanden zugeteilt hat -
        # der Runplaner bleibt leer und die Ursache unsichtbar.
        _char_roles_collapsible = self._collapsible(
            " " + _txt("Build characters"),
            self._build_char_roles_widget(), expanded=True, accent=theme.GREEN)
        self._bd_karte_charaktere = _char_roles_collapsible   # emm1362: Hilfe
        sched_tree = QTreeWidget(); sched_tree.setColumnCount(6)
        sched_tree.setEditTriggers(QTreeWidget.NoEditTriggers)
        sched_tree.setHeaderLabels([_txt("Character / item / material"), "Runs", _txt("Blueprints"),
                                    _txt("Time"), _txt("Stage"), _txt("Surplus")])
        sched_tree.setAlternatingRowColors(True)
        sched_tree.header().setStretchLastSection(False)
        self._make_tree_movable(sched_tree, [430, 90, 280, 130, 210, 100])
        sched_tree.header().setStretchLastSection(True)   # Überschuss füllt Restbreite
        # NAME ANKLICKBAR, ABER OHNE JEDE HERVORHEBUNG (Nutzer, 15.09.2026
        # nach dem Ausprobieren: "die Items sollen wieder normal aussehen").
        # Ein Rahmen und spaeter ein Chip waren beide zu laut - die Zeile
        # sieht jetzt aus wie immer, nur der Klick kopiert.
        # KEIN KOPIEREN PER LINKSKLICK AUF DEN NAMEN MEHR (emm401, Nutzer
        # 04.10.2026: "damit das gar nicht erst passieren kann im
        # Runplaner" - der Name-Klick kopierte, ohne den Run-Klick zu
        # merken; Runs gehoeren ueber den amber Knopf kopiert, Namen
        # weiter per Rechtsklick/Strg+C oder den Blueprint-Knopf).
        # DER NAME IST DER KNOPF (emm1304, Nutzer 07.12.2026: "jeder
        # Blueprint, ERZ Reaction name soll der Amber knopf sein. beim
        # draufklicken auf den namen wird schon kopiert"). ERSETZT die beiden
        # Absaetze darueber: der Name traegt wieder einen (amber) Rahmen und
        # ein Linksklick darauf kopiert - diesmal MIT Merken der
        # Job-Zuordnung (`_sched_namen_kopieren`), das war der Grund fuer
        # emm401. Gezeichnet und geklickt wird nur, wo die Zeile
        # `ROLLE_NAMENSKNOPF` traegt.
        from .mw_basis import NamensKnopf as _NK1304
        self._bd_sched_namensknopf = _NK1304(
            sched_tree, lambda _it: self._sched_namen_kopieren(_it))
        # RESTZEIT LAUFENDER JOBS (emm1313): gezeichnet rechts in der Spalte
        # "Time" (`mw_basis.RestZeichner`); der Takt stoesst nur das
        # Neuzeichnen an - die Zeit selbst wird beim Zeichnen gerechnet.
        # ALLE 5 s (emm1314, Nutzer: "Es soll ein live timer werden"): die
        # Minute springt dann zur rechten Zeit, der Balken waechst sichtbar.
        from .mw_basis import RestZeichner as _RZ1313
        self._bd_sched_rest = _RZ1313(sched_tree)
        _rt1313 = QTimer(dlg)
        _rt1313.setInterval(5000)
        _rt1313.timeout.connect(lambda: sched_tree.viewport().update())
        _rt1313.start()
        self._bd_sched_rest_takt = _rt1313
        sched_tree.headerItem().setTextAlignment(1, Qt.AlignCenter)   # Runs-Header mittig
        sched_tree.headerItem().setTextAlignment(5, Qt.AlignCenter)
        sched_tree.headerItem().setToolTip(
            5, _txt("Reactions often automatically produce more than exactly needed "
                    "(fixed batch size) - shows how much is left over that you can keep "
                    "for the next build plan instead of wasting it."))
        # Luftigeres Aussehen (weniger „Excel“): mehr Zeilenhöhe, keine harten
        # vertikalen Gitterlinien, dezente Auswahl. Hintergrund im Panel-Ton
        # (nicht transparent -> sonst scheint der schwarze Fensterhintergrund durch).
        # WICHTIG: "selection-background-color" statt einer "::item:selected {...}"-
        # Selektor-Regel - Letzteres zwingt Qt in einen kompletten eigenen Mal-Modus
        # für selektierte Zeilen, der die Palette-basierte Farb-Erhaltung unten
        # (HighlightedText = Text) komplett ignoriert. Die spezielle
        # "selection-background-color"-Eigenschaft mappt dagegen direkt auf die
        # Palette (Highlight-Rolle) und lässt die eigene Zeilenfarbe in Ruhe.
        sched_tree.setStyleSheet(
            f"QTreeWidget {{ border:none; background:{theme.PANEL2}; "
            f"selection-background-color:{theme.toenung(theme.CYAN, 0.15)}; }}"
            f"QTreeWidget::item {{ padding:5px 4px; }}")
        # Qt überschreibt beim Selektieren einer Zeile sonst die eigene Textfarbe
        # (z.B. das Orange für "mehrere Blaupausen nötig" oder das Violett für
        # "läuft laut ESI schon") mit der Palette-Farbe für markierten Text.
        # Explizit auf dieselbe Farbe wie normaler Text setzen, damit eigene
        # Zeilenfarben auch bei angeklickten/markierten Zeilen sichtbar bleiben.
        from PySide6.QtGui import QPalette as _QPalette
        _sp = sched_tree.palette()
        _sp.setColor(_QPalette.HighlightedText, _sp.color(_QPalette.Text))
        _sp.setColor(_QPalette.Inactive, _QPalette.HighlightedText, _sp.color(_QPalette.Text))
        sched_tree.setPalette(_sp)
        sched_tree.setIndentation(18)
        sched_tree.headerItem().setToolTip(
            4, _txt("Reaction stage (stage 1 \u2192 goes into a further reaction, stage 2 "
                    "\u2192 goes into the build) + material type (Composite/Intermediate/"
                    "...). The material type matches the checkbox under \u201eMy "
                    "blueprints\u201c in the recipe structure tab. No tick there = bought "
                    "instead of built."))

        # ENTPRELLTES SPEICHERN (Nutzer: "Abhaken dauert 5-8 Sekunden, in
        # der Zeit geht nichts"): der alte Handler formatierte 6 Spalten -
        # JEDE setFont/setForeground-Aenderung feuerte itemChanged erneut,
        # der Handler lief also zigfach rekursiv pro Klick, und jeder
        # Durchlauf schrieb die KOMPLETTEN Settings synchron auf Platte
        # (gross seit eingefrorenen Preisen + Reservierungs-Maps). Jetzt:
        # Formatierung unter blockSignals (feuert nichts), gespeichert wird
        # EINMAL, 400 ms nach dem letzten Klick (Timer haengt am Baum und
        # stirbt mit dem Dialog; der Timeout schreibt nur Settings - kein
        # UI-Rebuild, Regel 13 bleibt gewahrt).
        _sched_save_timer = QTimer(sched_tree)
        _sched_save_timer.setSingleShot(True)
        _sched_save_timer.setInterval(400)

        def _sched_save_now():
            pid = getattr(self, "_bd_open_plan_id", None)
            if pid is None:
                return
            cset = getattr(self, "_bd_runplan_checked", None) or set()
            for p in (self.settings.get("bau_saved_plans", []) or []):
                if p.get("id") == pid:
                    p["checked_runplan"] = list(cset)
                    # ZEITSTEMPEL MITSICHERN (Sitzung 10): ohne sie waere die
                    # mitlaufende Reservierung beim naechsten Oeffnen wieder
                    # ohne Grundlage - sie braucht je Haken den Zeitpunkt, um
                    # ihn gegen das Alter des ESI-Bestands zu halten. Nur die
                    # Stempel zu Haken sichern, die es noch gibt: sonst
                    # wuechse die Karte mit jedem Setzen-und-Loesen weiter.
                    _tsm = getattr(self, "_bd_runplan_ts", None) or {}
                    p["checked_runplan_ts"] = {str(k): float(v)
                                               for k, v in _tsm.items()
                                               if k in cset}
                    # ... und die erledigten Runs je Item, die eine
                    # Umverteilung ueberleben (s. `_runplan_erledigt_pflegen`).
                    _erl = getattr(self, "_bd_runplan_erledigt", None) or {}
                    p["checked_runplan_runs"] = {str(k): int(v)
                                                 for k, v in _erl.items()
                                                 if int(v or 0) > 0}
                    config.save_settings(self.settings)
                    break
        _sched_save_timer.timeout.connect(_sched_save_now)
        self._bd_sched_save_now = _sched_save_now      # fuer den Fehlklick-Abgleich

        def _fmt_struck(item, struck):
            for c in range(sched_tree.columnCount()):
                f = item.font(c); f.setStrikeOut(struck); item.setFont(c, f)
                if struck:
                    if item.data(c, Qt.UserRole + 5) is None:
                        # ganze QBrush merken (kennt auch die „Standardfarbe“)
                        item.setData(c, Qt.UserRole + 5, item.foreground(c))
                    item.setForeground(c, QColor(theme.GREEN))
                else:
                    orig = item.data(c, Qt.UserRole + 5)
                    if orig is not None:
                        item.setForeground(c, orig)   # Original-Brush zurück

        def _on_sched_check(item, _col):
            if _col != 0:
                return                     # nur die Checkbox-Spalte zaehlt
            # KLICK AUF EINEN VON MOMA GESETZTEN CHARAKTER-HAKEN (emm1254,
            # Befund der Durchsicht): der automatische Haken (emm1244) ist
            # nur Anzeige - die Positionen darunter tragen KEINEN Hand-Haken.
            # Der erste Klick konnte deshalb nur "abhaken" heissen und zog
            # dabei gesetzte Hand-Haken der Positionen wieder weg. Jetzt
            # UEBERNIMMT der erste Klick: der Haken bleibt, alle Positionen
            # bekommen ihren Hand-Haken (wie vor emm1244 der Sammel-Klick).
            # Sind schon alle abgehakt, loest der Klick wie gewohnt.
            _key_a = item.data(0, Qt.UserRole + 6)
            _auto1254 = getattr(self, "_bd_char_auto_haken", None)
            if (_auto1254 and _key_a in _auto1254
                    and item.checkState(0) == Qt.Unchecked):
                _auto1254.discard(_key_a)
                if any(item.child(_i).data(0, Qt.CheckStateRole) is not None
                       and item.child(_i).flags() & Qt.ItemIsUserCheckable
                       and item.child(_i).checkState(0) != Qt.Checked
                       for _i in range(item.childCount())):
                    sched_tree.blockSignals(True)
                    try:
                        item.setCheckState(0, Qt.Checked)
                    finally:
                        sched_tree.blockSignals(False)
            struck = item.checkState(0) == Qt.Checked
            sched_tree.blockSignals(True)
            try:
                _fmt_struck(item, struck)
            finally:
                sched_tree.blockSignals(False)
            # Häkchen = "Job schon ingame gestartet" - automatisch im gerade
            # geöffneten gespeicherten Bauplan sichern (NUR für diesen Plan, kein
            # globaler Zustand), damit er beim nächsten Öffnen noch da ist. Ohne
            # gespeicherten Plan (frisch geöffnetes Item) gibt's nichts, wohin
            # gespeichert werden könnte - dann bleibt es nur für diese Sitzung.
            key = item.data(0, Qt.UserRole + 6)
            if key is not None:
                cset = getattr(self, "_bd_runplan_checked", None)
                if cset is None:
                    cset = set(); self._bd_runplan_checked = cset
                # ZEITSTEMPEL JE HAKEN (Sitzung 10): die mitlaufende
                # Reservierung darf die Zutaten eines abgehakten Runs erst
                # freigeben, wenn ESI den Verbrauch auch gesehen hat - sonst
                # gibt der Plan sie frei, waehrend der Hangar-Stand sie noch
                # als vorhanden meldet, und niemand beansprucht sie mehr
                # (Nutzer: "so schnell gehts nicht, die ESI aktualisiert nur
                # alle Stunde"). Ohne den Stempel gaebe es dafuer keine
                # Grundlage. Beim Abhaken RAUS, damit ein versehentlich
                # gesetzter und wieder geloester Haken nichts nachwirkt.
                _tsmap = getattr(self, "_bd_runplan_ts", None)
                if _tsmap is None:
                    _tsmap = {}; self._bd_runplan_ts = _tsmap
                if struck:
                    cset.add(key)
                    _tsmap[key] = _time_mod.time()
                else:
                    cset.discard(key)
                    _tsmap.pop(key, None)
                # ERLEDIGTE RUNS JE ITEM MITFUEHREN (Nutzer-Befund
                # 24.09.2026: "ich habe mit Peanut Motor Runs gemacht und
                # abgehakt, danach Charaktere ausgewechselt und Apply
                # gedrueckt - nun sind die abgehakten Runs verschwunden").
                # Der Haken-Schluessel traegt die Charakter-ID; nach einer
                # Umverteilung zeigt er ins Leere. Was er wirklich gemeint
                # hat, ist "so viele Runs dieses Items habe ich gestartet" -
                # und das gilt unabhaengig davon, wer sie faehrt.
                self._runplan_erledigt_pflegen(key, struck)
                _sched_save_timer.start()   # entprellt: einmal am Ende
            # KINDER MITZIEHEN (Nutzer: "hake ich Peanut Motor ab, soll
            # Titanium Carbide darunter automatisch mit abgehakt werden"):
            # jedes abhakbare Kind bekommt denselben Zustand. setCheckState
            # feuert je Kind EIN itemChanged (Spalte 0) - das laeuft durch
            # DIESEN Handler und erledigt Formatierung, cset und (entprellt)
            # das Speichern; tiefere Ebenen ziehen dadurch rekursiv mit.
            # NUR ZEILEN, DIE SCHON EIN KAESTCHEN HABEN (Nutzer, 15.09.2026):
            # `checkState(0)` liefert auch fuer eine Zeile OHNE Kaestchen
            # brav "Unchecked", und Qt.ItemIsUserCheckable steht in den
            # Standard-Flags jedes QTreeWidgetItem. Beides zusammen hiess:
            # die Kaskade hat den Material-Unterzeilen ein Kaestchen
            # ANGELEGT, statt nur ein vorhandenes umzuschalten - der Haken,
            # den er nie gesetzt hat und nicht wegbekam. CheckStateRole ist
            # die ehrliche Frage: "gibt es hier ueberhaupt etwas zu haken?"
            _want = Qt.Checked if struck else Qt.Unchecked
            for _ci in range(item.childCount()):
                _ch = item.child(_ci)
                if (_ch.data(0, Qt.CheckStateRole) is not None
                        and _ch.flags() & Qt.ItemIsUserCheckable
                        and _ch.checkState(0) != _want):
                    _ch.setCheckState(0, _want)
        sched_tree.itemChanged.connect(_on_sched_check)

        def _sched_klapp_merken(item, offen):
            """Welche Charakterzeilen offen sind - AM FENSTER gemerkt, nicht
            am Baum (Nutzer 24.09.2026: "dann laedt es auch keine Runs" - der
            Neuaufbau klappte alles wieder zu, und die Runs stehen darunter.
            Beim Neuaufbau ist der alte Baum schon leer, also muss der Stand
            woanders liegen).

            Gemerkt wird NUR, was der Nutzer selbst getan hat: waehrend des
            Neuaufbaus sind die Signale des Baums abgeschaltet
            (`tbl.blockSignals`), die Vorgaben landen also nicht hier. Es ist
            ein Woerterbuch und keine Menge, weil beide Richtungen zaehlen -
            eine fertige Stufe klappt ihre Charakterzeilen von sich aus AUF,
            und wer sie zuklappt, will sie zu haben."""
            _k = item.data(0, Qt.UserRole + 6)
            if not _k:
                return
            _m = getattr(self, "_bd_sched_klapp", None)
            if _m is None:
                _m = {}; self._bd_sched_klapp = _m
            _m[str(_k)] = bool(offen)
        sched_tree.itemExpanded.connect(
            lambda _it: _sched_klapp_merken(_it, True))
        sched_tree.itemCollapsed.connect(
            lambda _it: _sched_klapp_merken(_it, False))
        # (emm1757) neues Fenster = Vorgabe: nur die erste Stufe offen. Vorher
        # galt der Klapp-Stand des zuletzt geoeffneten Plans weiter.
        self._bd_sched_klapp = {}
        self._sched_tree_ref = sched_tree

        # --- Blueprint-Namen kopieren (CTRL+C / Rechtsklick) ---------------------
        # In EVE heißt der Blueprint "<Item> Blueprint" (Fertigung) bzw.
        # "<Item> Reaction Formula" (Reaktion). So kann man ingame schnell filtern.
        def _bp_name_for(item):
            # Daten VOR Anzeigetext: der Text traegt Schmuck ("ESI 2/4",
            # Status-Punkte), der Nutzer will den suchbaren NAMEN. Das
            # Regex-Netz faengt Baeume, die vor der Daten-Rettung gefuellt
            # wurden (eingefrorene Plaene). `re` LOKAL importieren -
            # main_window hat KEINEN Modul-Import dafuer, und weil dieser
            # Zweig nur beim Kopieren laeuft, haette keine Suite den
            # NameError je ausgeloest.
            import re
            base = str(item.data(0, Qt.UserRole + 8) or item.text(0)).strip()
            # Die frueheren Marken vorn (\U0001F7E3 laeuft / \u2705 fertig) sind
            # seit Sitzung 16 raus; \u2705 setzt der Runplaner noch. Beide
            # abschneiden, falls doch eine dransteht - der Blueprint-Name
            # muss sauber ins Clipboard.
            if base[:1] in ("\U0001F7E3", "\u2705"):
                base = base[1:].strip()
            base = re.sub(r"\s+\u00b7\s+ESI \d+/\d+$", "", base).strip()
            if not base:
                return ""
            # DER HINTERLEGTE NAME IST SCHON DER GANZE NAME (emm1305,
            # NACHGESTELLT am echten Plan 07.12.2026: Strg+C und "Copy
            # blueprint name" kopierten "Hydrogen Fuel Block Blueprint
            # Blueprint", "Fernite Carbide Reaction Formula Reaction
            # Formula" und "Compressed Scordite Blueprint"). Die Bau- und
            # Erz-Zeilen hinterlegen seit langem den FERTIGEN Namen
            # (`_bp_name_fuer` bzw. den Erz-Namen), die Science-Zeilen den
            # Namen des Items - hier wurde fuer alle noch einmal angehaengt.
            # Zeilen mit Namens-Knopf tragen genau das, was der Knopf
            # kopiert; alles, was schon auf "Blueprint" / "Reaction
            # Formula" endet, bekommt nichts mehr dazu.
            from .mw_basis import ROLLE_NAMENSKNOPF as _RNK1305
            if (item.data(0, _RNK1305) is not None
                    or base.endswith((" Blueprint", " Reaction Formula"))):
                return base
            act = item.data(0, Qt.UserRole + 7)   # gemerkte Aktivität (11=Reaktion)
            if act == industry.REACTION:
                return f"{base} Reaction Formula"
            return f"{base} Blueprint"

        def _copy_bp_names():
            names_out = []
            for it in sched_tree.selectedItems():
                nm = _bp_name_for(it)
                if nm:
                    names_out.append(nm)
            if not names_out:
                return
            from PySide6.QtWidgets import QApplication as _QA
            _QA.clipboard().setText("\n".join(names_out))
            # Jede Namens-Kopie merkt die Job-Zuordnung mit (emm402).
            self._runplan_klick_bei_kopie(sched_tree.selectedItems())
            self._flash_tip(_txt("Blueprint name copied: {name}").format(
                                name=names_out[0])
                            + (f" (+{len(names_out) - 1})" if len(names_out) > 1 else ""))

        def _sched_key(ev):
            from PySide6.QtGui import QKeySequence
            if ev.matches(QKeySequence.Copy):
                _copy_bp_names()
                return
            QTreeWidget.keyPressEvent(sched_tree, ev)
        sched_tree.keyPressEvent = _sched_key
        sched_tree.setContextMenuPolicy(Qt.CustomContextMenu)

        def _sched_menu(pos):
            it = sched_tree.itemAt(pos)
            if it is None:
                return
            from PySide6.QtWidgets import QMenu
            m = QMenu(sched_tree)
            # EINE KATEGORIE AUF- ODER ZUKLAPPEN (emm1302, Nutzer 07.12.2026:
            # "mit rechtsklick moechte ich bestimmte kategorien aufklappen
            # koennen") - auf jeder Zeile, die Unterzeilen hat (Stufe,
            # Charakter, Item): diese Zeile samt allem darunter.
            if it.childCount() > 0:
                from PySide6.QtGui import QIcon as _QI1302
                _a_auf1302 = m.addAction(_QI1302(icons.klapp_pixmap(True)),
                                         _txt("Expand"))
                _a_auf1302.triggered.connect(
                    lambda *_a, _i=it: self._baum_zweig_klappen(_i, True))
                _a_zu1302 = m.addAction(_QI1302(icons.klapp_pixmap(False)),
                                        _txt("Collapse"))
                _a_zu1302.triggered.connect(
                    lambda *_a, _i=it: self._baum_zweig_klappen(_i, False))
                m.addSeparator()
            a_bp = m.addAction(icons.icon("clipboard"), _txt("Copy blueprint name"))
            a_bp.triggered.connect(_copy_bp_names)
            # ALLE auf einmal (Nutzer, Sitzung 9: "ich will da alle
            # blueprints per kopieren ins clipboard bekommen um ingame
            # schneller zu finden"). NUR echte Item-Zeilen: Stufen-Koepfe
            # und Charakter-Zeilen tragen keine Aktivitaet (UserRole+7) -
            # ohne den Filter stuende "Peanut Motor Blueprint" in der Liste.
            a_alle = m.addAction(icons.icon("clipboard"), _txt("Copy all blueprint names"))

            def _copy_all_bp_names():
                from PySide6.QtWidgets import (QApplication as _QA,
                                               QTreeWidgetItemIterator)
                seen, out, _kl9 = set(), [], []
                _sti = QTreeWidgetItemIterator(sched_tree)
                while _sti.value():
                    _it9 = _sti.value()
                    if _it9.data(0, Qt.UserRole + 7) is not None:
                        nm = _bp_name_for(_it9)
                        if nm and nm not in seen:
                            seen.add(nm)
                            out.append(nm)
                        _kl9.append(_it9)
                    _sti += 1
                if out:
                    # Jede Namens-Kopie merkt die Job-Zuordnung mit (emm402).
                    self._runplan_klick_bei_kopie(_kl9)
                    _QA.clipboard().setText("\n".join(out))
                    self._flash_tip(
                        _txt("{n} blueprint names copied \u2013 one line per "
                             "blueprint.").format(n=len(out)))
            a_alle.triggered.connect(_copy_all_bp_names)
            # "Where is it?" (emm459): Item- und Material-Zeilen tragen die
            # type_id in UserRole+12 -> Stock locations mit Suche + Plan.
            _lt = it.data(0, Qt.UserRole + 12)
            if _lt:
                m.addSeparator()
                self._markt_aktion(m, int(_lt))          # emm1064
                self._wo_liegt_aktion(m, int(_lt), it.text(0).split(" \u00b7 ")[0])
            # (emm1150) ... und die BLAUPAUSE dieser Zeile - auch fuer die
            # Kopier- und Invention-Zeilen, die keine type_id tragen. Nur
            # echte Job-Zeilen haben eine Aktivitaet (UserRole+7).
            if it.data(0, Qt.UserRole + 7) is not None:
                if not _lt:
                    m.addSeparator()
                self._wo_liegt_bp_aktion(m, _bp_name_for(it))
            m.exec(sched_tree.viewport().mapToGlobal(pos))
        sched_tree.customContextMenuRequested.connect(_sched_menu)

        sched_toolbar = QHBoxLayout()
        sched_expcol_btn = QPushButton(_txt("\u229e Expand all"))
        sched_expcol_btn.setToolTip(_txt("Expand/collapse all levels in the run planner."))
        sched_expcol_btn.setCheckable(True)
        sched_expcol_btn.setMaximumWidth(120)

        def _sched_toggle_expand(checked):
            sched_expcol_btn.setText(_txt("\u229f Collapse all") if checked else _txt("\u229e Expand all"))
            (sched_tree.expandAll if checked else sched_tree.collapseAll)()
        sched_expcol_btn.toggled.connect(_sched_toggle_expand)
        sched_toolbar.addWidget(sched_expcol_btn)
        # DIE DAUER-AUSWAHL IST WEG (emm1040, Nutzer 26.11.2026: "dieses as
        # fast as possible dropdown mit den tagen und stunden. lass uns das
        # entfernen, es scheint die Nutzer des Tools nur zu verwirren. in
        # 90% der faelle will man sowieso so schnell wie moeglich gebaut
        # haben"). ERSETZT die Zielzeit je Stufe vom 24.09.2026 und die
        # Umbenennung aus emm1022. Es gilt IMMER "so schnell wie moeglich";
        # eine gespeicherte Dauer rechnet nicht mehr (Regel 7a) - die EINE
        # Stelle dafuer ist `_runplan_ziel_sekunden`.
        self._bd_ziel_lbl = None
        self._bd_ziel_box = None
        sched_toolbar.addStretch()
        # OFFENE ZUORDNUNGEN (Stufe C, Teil 2, Nutzer-Entscheid 24.09.2026:
        # "einmal fragen, gesammelt im Runplaner"). Bewusst KEIN Dialog beim
        # Oeffnen: die Frage ist wichtig, aber nie so dringend, dass sie
        # einem den Bauplan vor die Nase stellen darf. Der Knopf ist weg,
        # solange es nichts zu fragen gibt.
        # UEBERSICHT + UMHAENGEN (emm427): nur am gespeicherten Plan.
        _jz_btn = QPushButton(_txt("Job assignments"))
        _jz_btn.setCursor(Qt.PointingHandCursor)
        _jz_btn.setStyleSheet(_secondary_btn_css)
        _jz_btn.setToolTip(_txt(
            "Which industry jobs count for this plan – and move a job to "
            "another plan if it was built for that one."))
        _jz_btn.clicked.connect(lambda: self._job_zuordnungen_dialog())
        _jz_btn.setVisible(getattr(self, "_bd_open_plan_id", None) is not None)
        sched_toolbar.addWidget(_jz_btn)
        self._bd_jobzuord_btn = _jz_btn
        # NEU VERTEILEN (emm685, Nutzer-Entscheid 24.10.2026). Seit emm681
        # haelt der eingefrorene Plan seine Verteilung fest - gewollt, denn
        # "der Plan sollte nicht staendig neu verteilen". Dann braucht es
        # aber EINEN sichtbaren Weg zurueck, und zwar hier, wo das Ergebnis
        # steht. Ich hatte ihn zuerst auf "ESI-Blaupausenbesitz laden"
        # geschickt - diesen Knopf GIBT ES GAR NICHT MEHR sichtbar (er ist
        # seit laengerem ausgeblendet, nur das Objekt lebt noch), und
        # "Alles aus ESI laden" waere der falsche Ausloeser: den drueckt er
        # auch, wenn er nur Bestaende auffrischen will, und bekaeme dann
        # jedes Mal die Verteilung umgeworfen - genau das, was er nicht
        # will.
        _nv_btn = QPushButton(_txt("Redistribute"))
        _nv_btn.setCursor(Qt.PointingHandCursor)
        _nv_btn.setStyleSheet(_secondary_btn_css)
        # HANDLUNG ZUERST, und ebenso wichtig: was NICHT passiert. Seine
        # Haken sind seine Arbeitsnotiz - wer befuerchten muss, sie zu
        # verlieren, drueckt den Knopf nie.
        # NACHGEMESSEN STATT BEHAUPTET (emm686): ich hatte ihm gesagt, ein
        # Neuverteilen streue die Reste ueber alle Zeilen. Falsch -
        # `budget_eigene_zuerst` fuellt die Zeilen NACHEINANDER ganz auf,
        # voll gedeckte verschwinden, und uebrig bleibt die eine
        # angebrochene. Gemessen an 480 Runs auf 16 Zeilen: bei 450
        # gedeckten bleibt EINE offene Zeile, mit laufenden Jobs bei
        # jedem Charakter zwei. Das gehoert in den Tooltip, denn genau
        # danach hat er gefragt.
        _nv_btn.setToolTip(_txt(
            "Press this after you have bought or used up blueprints - the "
            "planner then reads your blueprints again and splits the runs "
            "anew, so the longest reaction gets all copies and the stage "
            "finishes at one time.\n\n"
            "Your ticks and the runs already delivered stay untouched. "
            "Finished runs collapse together and fully covered rows "
            "disappear, so the leftovers end up on as few rows as "
            "possible - nothing you have already built is offered to you "
            "again.\n\n"
            "Without this the split stays exactly as it is - that is the "
            "point of a frozen plan."))
        _nv_btn.clicked.connect(lambda: self._runplan_neu_verteilen())
        _nv_btn.setVisible(getattr(self, "_bd_open_plan_id", None) is not None)
        sched_toolbar.addWidget(_nv_btn)
        self._bd_neuverteilen_btn = _nv_btn
        _jf_btn = QPushButton("")
        _jf_btn.setCursor(Qt.PointingHandCursor)
        _jf_btn.setStyleSheet(
            f"QPushButton{{background:{theme.PANEL2}; "
            f"border:1px solid {theme.AMBER_DIM}; color:{theme.AMBER}; "
            f"border-radius:{theme.RAD_KLEIN}; padding:3px 12px; font-weight:700;}}"
            f"QPushButton:hover{{border-color:{theme.AMBER}; "
            f"background:{theme.PANEL};}}")
        _jf_btn.clicked.connect(lambda: self._job_frage_dialog())
        _jf_btn.hide()
        sched_toolbar.addWidget(_jf_btn)
        self._bd_jobfrage_btn = _jf_btn
        sched_v.addLayout(sched_toolbar)
        sched_v.addWidget(sched_tree, 1)
        sched_main_w = QWidget()
        sched_main_v = QVBoxLayout(sched_main_w)
        sched_main_v.setContentsMargins(0, 0, 0, 0); sched_main_v.setSpacing(0)
        sched_main_v.addWidget(sched_w)
        from .bauplan_seite import rollen_stil as _rollen_stil1821
        sched_side_w = QWidget(); sched_side_w.setFixedWidth(380)   # s. _BD_SIDE_W
        sched_side_v = QVBoxLayout(sched_side_w)
        sched_side_v.setContentsMargins(4, 6, 0, 4)
        sched_side_scroll = QScrollArea(); sched_side_scroll.setWidgetResizable(True)
        sched_side_scroll.setFrameShape(QFrame.NoFrame)
        sched_side_inner = QWidget()
        sched_side_inner_v = QVBoxLayout(sched_side_inner)
        sched_side_inner_v.setContentsMargins(0, 0, 0, 0)
        # VON AUSSEN NACH INNEN (emm1821): die rund 400 Elemente der
        # Charakter-Karte ziehen EINMAL um, an ihren fertigen Platz - vorher
        # nahm jede der vier Huellen sie noch einmal mit, und Qt rechnete
        # jedes Mal den Stil fuer alle neu (GEMESSEN 0,3 s).
        sched_split_w = QWidget()
        sched_split = QHBoxLayout(sched_split_w)
        sched_split.setContentsMargins(0, 0, 0, 0); sched_split.setSpacing(8)
        sched_split.addWidget(sched_main_w, 1)
        sched_split.addWidget(sched_side_w)
        sched_side_v.addWidget(sched_side_scroll)
        sched_side_scroll.setWidget(sched_side_inner)
        sched_side_scroll.setStyleSheet(_rollen_stil1821())
        sched_side_inner_v.addWidget(_char_roles_collapsible)
        sched_side_inner_v.addStretch()
        # BREITE NACH INHALT (emm1066): die 380 oben sind nur der Anfang -
        # sobald die Charakter-Zeilen stehen, wird gemessen; nach jedem
        # Neuaufbau der Zeilen (`_reload_char_roles`) erneut.
        self._bd_sched_side_w = sched_side_w
        self._bd_sched_side_inner = sched_side_inner
        self._sched_seite_breite()
        QTimer.singleShot(0, lambda: self._sched_seite_breite())
        tab_icon(_tabs, sched_split_w, _txt("Run planner"), "clock")



        # ---- \U0001F4CB Blueprints-Tab: welche Blaupausen brauche ich, wie viele
        # Kopien für minimale Wellenzahl, und was besitze ich laut ESI? ----------
        bp_tab_w = QWidget()
        bp_tab_body = QHBoxLayout(bp_tab_w)
        bp_tab_body.setContentsMargins(0, 0, 0, 0); bp_tab_body.setSpacing(8)
        bp_tab_main_w = QWidget(); bp_tab_v = QVBoxLayout(bp_tab_main_w)
        bp_tab_v.setContentsMargins(4, 0, 4, 4); bp_tab_v.setSpacing(6)
        # Nutzer-Linie: kurze Zeile, Details in den Tooltip. Vorher stand
        # hier ein Vier-Zeilen-Absatz, der bei jedem Blick im Weg war.
        # Zeile "Alle Blaupausen der Kette - unabhaengig davon, ob der Plan
        # das Material kauft oder baut" ENTFERNT (Nutzer). Sie war seit der
        # Fertigungstiefe-Aenderung ausserdem SACHLICH FALSCH: der Tab folgt
        # jetzt `never_build`, zeigt also genau die Blaupausen, die der Plan
        # auch wirklich braucht.
        # Die Erklaerungen zu den Spalten ("Empf. Kopien", "Besitze") wandern
        # in die Spalten-Tooltips der Tabelle, wo sie hingehoeren.
        bp_tab_row = QHBoxLayout()
        # Der einzelne Knopf wurde entfernt (Übersichtlichkeit) - "🛰 Alles aus
        # ESI laden" oben im Dialog stößt "_load_bp_ownership()" jetzt
        # automatisch mit an. Das Button-Objekt bleibt (nur nicht sichtbar),
        # weil die Funktion intern dessen enabled-Status umschaltet.
        bp_own_btn = QPushButton(_txt("Load ESI ownership"))
        bp_own_btn.setIcon(icons.icon("link"))
        bp_own_btn.setToolTip(_txt(
            "Fetches across all linked characters which original "
              "blueprints (BPO) you own and how many."))
        bp_tab_status = QLabel(""); bp_tab_status.setObjectName("Muted")
        bp_tab_row.addWidget(bp_tab_status, 1)
        # CORP-HANGAR OHNE DIRECTOR-ROLLE ABWAEHLEN (emm1077, Nutzer
        # 27.11.2026: "ich habe halt diese blueprints einfach nicht ... kann
        # ich auch nicht buy missing Blueprints anklicken"). CCP gibt
        # Corp-Blaupausen nur an Directors heraus - Eve MoMa kann dort nie
        # nachsehen. Der Knopf erscheint NUR in dieser Lage; ein Klick sagt
        # "dort liegen keine Blaupausen von mir" (gemerkt je Corp), danach
        # gilt der Besitz als vollstaendig. Derselbe Knopf nimmt es zurueck.
        bp_ign_btn = QPushButton("")
        bp_ign_btn.setStyleSheet("padding:3px 10px; font-size:11px;")
        bp_ign_btn.hide()
        bp_tab_row.addWidget(bp_ign_btn)

        def _bp_ign_lage():
            _or = [str(_x) for _x in (getattr(self, "_bd_bp_ohne_rolle", None) or [])]
            _ig = [str(_x) for _x in (self.settings.get("corp_bp_ignoriert") or [])]
            return ([_x for _x in _or if _x not in _ig],
                    [_x for _x in _or if _x in _ig])

        def _bp_ign_sync():
            _offen, _weg = _bp_ign_lage()
            if _offen:
                bp_ign_btn.setText(_txt("I keep no blueprints there"))
                bp_ign_btn.setToolTip(_txt(
                    "EVE only shows a corporation hangar to Directors, so MoMa "
                    "cannot look into {names}. Click if none of your "
                    "blueprints are kept there: the list then shows what is "
                    "really missing and \u201eBuy Missing Blueprints\u201c works. "
                    "Click again to take it back.").format(
                        names=", ".join(_offen)))
                bp_ign_btn.show()
            elif _weg:
                bp_ign_btn.setText(_txt("Count that corp hangar again"))
                bp_ign_btn.setToolTip(_txt(
                    "You said you keep no blueprints in {names}. Click to "
                    "treat that hangar as unknown again.").format(
                        names=", ".join(_weg)))
                bp_ign_btn.show()
            else:
                bp_ign_btn.hide()

        def _bp_ign_klick():
            _offen, _weg = _bp_ign_lage()
            _ig = [str(_x) for _x in (self.settings.get("corp_bp_ignoriert") or [])]
            if _offen:
                _ig = sorted(set(_ig) | set(_offen))
            elif _weg:
                _ig = sorted(set(_ig) - set(_weg))
            else:
                return
            self.settings["corp_bp_ignoriert"] = _ig
            try:
                config.save_settings(self.settings)
            except Exception as _e1077:
                self._log_exception("Corp-Hangar abwaehlen", str(_e1077))
            _neu = getattr(self, "_bd_bp_neu_laden", None) or _load_bp_ownership
            _neu()                        # Besitz neu einlesen -> neue Lage
        bp_ign_btn.clicked.connect(lambda: _bp_ign_klick())
        self._bd_bp_ign_btn = bp_ign_btn            # b-Suite
        self._bd_bp_ign_sync = _bp_ign_sync
        self._bd_bp_ign_klick = _bp_ign_klick
        bp_tab_v.addLayout(bp_tab_row)
        bp_tab_tbl = QTableWidget()
        # ACHTE SPALTE "ME / TE" (emm561, Nutzer-Wunsch): mit welcher
        # Blaupausen-Forschung der Plan je Zeile rechnet, Quelle im Tooltip.
        # HINTEN angehaengt: Spalte 6 (Status-Pille) haengt an vielen Stellen
        # an ihrer Nummer.
        bp_tab_tbl.setColumnCount(8)
        bp_tab_tbl.setHorizontalHeaderLabels(
            ["Blueprint", _txt("Stage"), _txt("Runs needed"), _txt("Max runs/job"),
             _txt("Rec. copies"), _txt("Owned (BPO/BPC)"), _txt("Status"),
             _txt("ME / TE")])
        # SICHTBAR NEBEN "STAGE" (emm561): die Spalte ist logisch die achte
        # (siehe oben), steht aber dort, wo man sie liest - nicht hinter der
        # breiten Status-Pille am rechten Rand. Nur die ANZEIGE wandert;
        # jede Stelle, die mit Spaltennummern arbeitet, bleibt gueltig.
        bp_tab_tbl.horizontalHeader().moveSection(7, 2)
        # Spalten-Tooltips statt Kopfzeilen-Absatz: die Erklaerung steht dort,
        # wo die Zahl steht, und nur wenn man sie braucht.
        for _c, _tip in enumerate([
                _txt("All blueprints this plan needs at the configured production "
                     "depth."),
                _txt("Reaction stage or component/end product."),
                # (emm1169, Discord: "Total runs" las sich wie eigene Runs)
                _txt("Runs the plan needs for the current quantity \u2013 not runs you own."),
                _txt("How many runs a single job can hold at most."),
                _txt("Minimum number of rounds with a fully researched BPO and "
                     "unlimited runs, capped at your free job slots."),
                _txt("Live per ESI: own BPOs (unlimited) and BPCs (limited runs, "
                     "checked against the need)."),
                _txt("Is what you own enough for this plan?"),
                _txt("Material / time efficiency (%) of the blueprint the plan "
                     "calculates with \u2013 hover a cell to see where it comes "
                     "from. Rig and structure bonuses come on top and are not "
                     "included here.")]):
            _hi = bp_tab_tbl.horizontalHeaderItem(_c)
            if _hi is not None:
                _hi.setToolTip(_tip)
        # RUHIGERE OPTIK wie beim Rezept-Baum (Nutzer): kein Gitter, keine
        # Zeilennummern links, proportionale statt Monospace-Schrift, weiche
        # Trennlinien. Die Item-Icons uebernehmen die Orientierung, die
        # vorher die Nummernspalte leisten musste.
        bp_tab_tbl.setShowGrid(False)
        bp_tab_tbl.verticalHeader().setVisible(False)
        bp_tab_tbl.setAlternatingRowColors(False)
        bp_tab_tbl.setIconSize(QSize(22, 22))
        bp_tab_tbl.setStyleSheet(
            f"QTableWidget{{border:none; outline:none; font-size:13px;}}"
            f"QTableWidget::item{{padding:5px 4px; "
            f"border-bottom:1px solid {theme.schleier(0.04)};}}"
            f"QHeaderView::section{{border:none; "
            f"border-bottom:1px solid {theme.BORDER}; padding:6px 4px; "
            f"color:{theme.MUTED}; font-size:11px;}}")
        bp_tab_tbl.setEditTriggers(QTableWidget.NoEditTriggers)
        bp_tab_tbl.setSortingEnabled(True)
        bp_tab_v.addWidget(bp_tab_tbl, 1)
        self._bd_bp_tab_tbl = bp_tab_tbl
        self._bd_bp_owned_counts = getattr(self, "_bd_bp_owned_counts", None)
        # t("Blueprints per stage") (Zusammenfassung: Endprodukt/Komponenten/
        # Reaktionen) und "Andere Blaupausen" (ME/TE-Einstellungen) in eine
        # schmale, scrollbare Sidebar rechts - damit die eigentliche
        # Blaupausen-LISTE (die Haupt-Sache hier) die volle Höhe bekommt,
        # ohne dass man erst daran vorbeiscrollen muss.
        bp_tab_side_w = QWidget(); bp_tab_side_w.setFixedWidth(380)  # s. _BD_SIDE_W
        bp_tab_side_v = QVBoxLayout(bp_tab_side_w)
        bp_tab_side_v.setContentsMargins(4, 6, 0, 4)
        bp_tab_side_scroll = QScrollArea(); bp_tab_side_scroll.setWidgetResizable(True)
        bp_tab_side_scroll.setFrameShape(QFrame.NoFrame)
        # (emm1484) nie quer scrollen: der Inhalt passt in die Leiste.
        bp_tab_side_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        bp_tab_side_inner = QWidget()
        self._bd_bp_seite = (bp_tab_side_scroll, bp_tab_side_inner)  # b-Suite
        bp_tab_side_inner_v = QVBoxLayout(bp_tab_side_inner)
        bp_tab_side_inner_v.setContentsMargins(0, 0, 0, 0); bp_tab_side_inner_v.setSpacing(8)
        # "BUY MISSING BLUEPRINTS" (Nutzer 26.09.2026: "in der rechten
        # Sidebar einen funktionablen Button -> Buy Missing Blueprints, dann
        # werden die fehlenden Blueprints ins Clipboard kopiert, so dass man
        # sie ingame ins Multibuy-Fenster einfuegen kann. Dazu zaehlen nicht
        # die T2-Blueprint-Copys, die man erforschen muss").
        _bp_kauf_btn = QPushButton(_txt("Buy Missing Blueprints"))
        _bp_kauf_btn.setIcon(icons.icon("cart"))
        _bp_kauf_btn.setMinimumHeight(34)
        _bp_kauf_btn.setToolTip(_txt(
            "Copies every blueprint of this plan that you own neither as an "
            "original nor as a copy \u2013 one original each, in EVE multibuy "
            "format. Make copies from it yourself for parallel jobs. Invented T2 "
            "copies are left out (they cannot be bought)."))
        # WIE "CREATE SHOPPING LIST" (Nutzer 26.09.2026): nur Rahmen und
        # Text amber, Flaeche des Themas.
        _bp_kauf_btn.setStyleSheet(theme.amber_rahmen_knopf())
        _bp_kauf_btn.clicked.connect(lambda: self._bp_fehlende_kopieren())
        self._bd_bp_kauf_btn = _bp_kauf_btn          # b-Suite
        _bp_kauf_lbl = QLabel("")
        _bp_kauf_lbl.setWordWrap(True)
        self._bd_bp_kauf_lbl = _bp_kauf_lbl
        bp_tab_side_inner_v.addWidget(_bp_kauf_btn)
        bp_tab_side_inner_v.addWidget(_bp_kauf_lbl)
        _bp_kauf_lbl.hide()
        bp_tab_side_inner_v.addWidget(_bp_stage_collapsible)
        # "BLUEPRINTS PER STAGE" WIRD NICHT MEHR GEZEIGT (emm1043, Nutzer
        # 26.11.2026: "brauchen wir die Anzeige oder verwirrt sie nur?" -
        # "Ja, beide weg"). Reine Anzeige, die Zahlen stehen je Item in der
        # Tabelle links. Die Karte bleibt versteckt im Layout haengen, weil
        # `_bd_refresh_bp_stage_info` ihre Labels weiter fuellt.
        _bp_stage_collapsible.hide()
        self._bd_bp_stufen_karte = _bp_stage_collapsible      # b-Suite
        bp_tab_side_inner_v.addWidget(andere_bp_card)
        bp_tab_side_inner_v.addStretch()
        bp_tab_side_scroll.setWidget(bp_tab_side_inner)
        bp_tab_side_v.addWidget(bp_tab_side_scroll)
        bp_tab_body.addWidget(bp_tab_main_w, 1)
        bp_tab_body.addWidget(bp_tab_side_w)

        def _apply_bp_ownership(owned_bp, zeichnen=True):
            """Verarbeitet eine BEREITS geholte Blaupausen-Liste (gemeinsamer
            ESI-Cache) zu BPO-Zählungen UND BPC-Runs für die Blueprints-Tab-
            Tabelle - kein eigener ESI-Abruf mehr (früher: zweiter kompletter
            Abruf parallel zum zentralen "Alles aus ESI laden", jetzt: eine
            einzige Quelle). BPC-Runs werden SEPARAT erfasst (nicht mehr
            komplett ignoriert wie vorher) - eine BPC mit 15 Runs bedeutet
            nicht "fehlt komplett", auch wenn keine BPO vorhanden ist."""
            counts = {}       # bp_id -> Anzahl BPO (unbegrenzt nutzbar)
            bpc_runs = {}     # bp_id -> Summe verbleibender Runs über alle eigenen BPCs
            # WIEVIELE LIEGEN WOANDERS (Punkt C, Sitzung 20)? Die location_id
            # kam schon immer mit, wurde aber nie ausgewertet - deshalb stand
            # "enough" auch dann da, wenn die Kopie 30 Spruenge entfernt liegt.
            # Gezaehlt wird je Blaupausen-Typ, NICHT gefiltert und NICHT rot
            # gefaerbt (Nutzer-Entscheid: sonst wird der Reiter bei vielen
            # komplett rot, weil BPO woanders liegen als kopiert wird).
            anderswo = {}     # bp_id -> Anzahl Stueck ausserhalb der Bau-Strukturen
            _bau_orte = self._bau_plan_struct_ids()
            # NUR WAS BEWEISBAR WOANDERS LIEGT (Nutzer-Befund mit Screenshot,
            # Sitzung 20): liegt eine Blaupause in einem CONTAINER ("00 Amarr
            # Builder Pack", "BP COPY T1"), ist ihre `location_id` die ID des
            # CONTAINERS - nicht die der Struktur. Die erste Fassung hielt das
            # fuer "woanders" und schrieb den Hinweis an JEDE Zeile, obwohl
            # alles am richtigen Ort lag.
            # Deshalb: gezaehlt wird nur, wenn der Ort eine der EIGENEN
            # verknuepften Strukturen ist - dann ist er bekannt und die Aussage
            # belegt. Alles andere (Container, fremde Station, unbekannt) wird
            # NICHT gezaehlt. Lieber schweigen als etwas Falsches behaupten.
            _bekannt = set()
            for _bs in (self.settings.get("bau_structures") or []):
                _lsid = _bs.get("link_structure_id")
                if _lsid:
                    _bekannt.add(int(_lsid))
            # DIE ZAEHLUNG KOMMT AUS EINER STELLE (emm536): derselbe Helfer,
            # den der Blueprints-Reiter bei jedem Neuaufbau aus dem Cache
            # ruft - sonst gibt es wieder zwei Staende, von denen einer
            # altert (Regel 9).
            counts, bpc_runs = self.bp_besitz_zaehlen(owned_bp)
            for b in owned_bp:
                tid = b.get("type_id")
                if not tid:
                    continue
                # OHNE verknuepfte Bau-Struktur wird NICHTS gezaehlt: dann ist
                # "anderswo" keine Aussage, sondern eine Behauptung.
                if _bau_orte:
                    _loc = b.get("location_id")
                    _loc = int(_loc) if _loc else None
                    if _loc is not None and _loc in _bekannt and _loc not in _bau_orte:
                        anderswo[tid] = anderswo.get(tid, 0) + int(
                            b.get("quantity", 1) or 1)
            self._bd_bp_elsewhere = anderswo
            self._bd_bp_owned_counts = counts
            self._bd_bp_owned_bpc_runs = bpc_runs
            # ERFOLGSMELDUNG WEG (Nutzer): "1148 BPO ueber 467 Blueprint-Typen
            # ..." beschreibt den GESAMTBESITZ, nicht diesen Plan - und blieb
            # danach dauerhaft stehen. Was fuer den Plan zaehlt, steht je Zeile
            # in der Spalte "Besitze". Lade- und Fehlermeldungen bleiben.
            # GESCHEITERTE ABRUFE STEHEN DA (emm479): sonst sieht ein
            # unvollstaendiger Besitz aus wie "du hast sie nicht".
            from ..sprache import t as _txt479
            _bpf = [f for f in (getattr(self, "_bd_bp_fehler", None) or []) if f]
            # BEKANNTE LUECKEN SCHLAGEN NICHT ROT AN (emm808, Nutzer: "die
            # meldung ist etwas zu uebertrieben"): die fehlende
            # Director-Rolle bleibt eine Luecke (Zeilen amber, keine
            # Kaufliste - unveraendert seit emm743), aber angezeigt wird
            # sie dezent ueber die Lage-Zeile unten, nicht als roter Alarm.
            _bek808 = set(getattr(self, "_bd_bp_fehler_bekannt", None) or [])
            _bpf = [f for f in _bpf if f not in _bek808]
            if _bpf:
                bp_tab_status.setText(_txt479(
                    "⚠ Blueprints not loaded for: {names} – what they "
                    "own is missing here.").format(names=", ".join(_bpf)))
                bp_tab_status.setStyleSheet(f"color:{theme.RED}; font-weight:700;")
            else:
                # NUR EINE LAGE, KEIN FEHLSCHLAG (emm517): ohne Director-Rolle
                # bzw. ohne angekreuzten Hangar schaut Eve MoMa im Corp-Hangar
                # gar nicht nach. Wer keine Industrie-Corp hat, haette sonst
                # dauerhaft eine rote Zeile - gedaempft statt Alarm, und die
                # Kaufliste bleibt frei (der Besitz ist ja vollstaendig).
                _bpi517 = [f for f in
                           (getattr(self, "_bd_bp_corp_info", None) or []) if f]
                if _bpi517:
                    bp_tab_status.setText(_txt479(
                        "Not read: {names} – only matters if you keep "
                        "blueprints there.").format(names=", ".join(_bpi517)))
                    bp_tab_status.setStyleSheet(f"color:{theme.MUTED};")
                else:
                    bp_tab_status.setText("")
                    bp_tab_status.setStyleSheet("")
            _bp_ign_sync()                              # emm1077
            if not zeichnen:                            # emm1871, s. `_done`
                return
            _refill_schedule()   # Tabelle mit neuen Besitz-Daten neu füllen
            # (emm1526) ein Klick auf "Buy Missing Blueprints" waehrend des
            # Ladens wird jetzt nachgeholt - die Kaufliste steht erst hier.
            self._bp_kauf_nachholen()

        def _load_bp_ownership(auto=False, danach=None):
            from ..sprache import t as _txt   # `t` ist hier lokal belegt
            self._bd_bp_neu_laden = _load_bp_ownership   # emm1077 (Knopf oben)
            # Eigenständiger Aufruf (z.B. falls diese Funktion je einzeln
            # gebraucht wird) - holt sich die Daten über denselben
            # gemeinsamen Cache wie "Alles aus ESI laden".
            # auto=True (emm1018): der Reiter holt den Besitz SELBST - aus
            # dem Sitzungs-Cache, wenn es ihn gibt (kein erzwungener
            # Neuabruf), und OHNE die Blaupausen-Verteilung zu verwerfen
            # (das bleibt dem ausdruecklichen Neu-Einlesen vorbehalten).
            client_id = self.settings.get("client_id")
            chars = store.list_characters()
            if not client_id or not chars:
                bp_tab_status.setText(_txt("No characters / client ID linked."))
                return
            bp_own_btn.setEnabled(False)
            bp_tab_status.setText(_txt("Loading ESI blueprint ownership \u2026"))
            self._bd_bp_laedt = True
            if auto:
                _refill_schedule()        # Zeilen sagen sofort "loading"

            def job():
                return self._bd_fetch_all_owned_blueprints(force=not auto)

            def _fehl1018(msg):
                # Abruf gescheitert: die Zeilen nennen wieder den Weg von Hand.
                self._bd_bp_laedt = False
                bp_own_btn.setEnabled(True)
                bp_tab_status.setText(_txt(
                    "Blueprint ownership could not be loaded \u2013 use "
                    "Tools \u2192 \u201eLoad everything from ESI\u201c."))
                bp_tab_status.setStyleSheet(f"color:{theme.AMBER};")
                _refill_schedule()
                self._bp_kauf_nachholen()     # emm1526: sagt, warum nicht

            def done(owned_bp):
                self._bd_bp_laedt = False
                bp_own_btn.setEnabled(True)
                if auto:
                    _apply_bp_ownership(owned_bp)
                    # "Buy Missing Blueprints" wartet auf genau diesen Moment
                    # (emm1032): erst jetzt steht die Kaufliste.
                    if danach is not None:
                        danach()
                    return
                # emm681: wer seine Blaupausen AUSDRUECKLICH neu einliest,
                # will auch neu verteilt haben. Das ist der einzige Weg
                # zurueck zur Live-Rechnung, der den Einfrier-Bestand
                # NICHT anfasst (s. `_bp_stand_verwerfen`) - Auftauen
                # wuerde die Grundlage von "geliefert seit dem
                # Einfrieren" mitnehmen.
                try:
                    self._bp_stand_verwerfen()
                except Exception:
                    pass
                _apply_bp_ownership(owned_bp)
            self._run(Worker(job), done, _fehl1018,
                      label=_txt("ESI blueprint ownership \u2026"),
                      overlay=False)
        bp_own_btn.clicked.connect(lambda: _load_bp_ownership())
        # TAB-REIHENFOLGE FOLGT DEM ARBEITSABLAUF (Nutzer):
        #   Rezept-Struktur -> Invention -> Blueprints -> Materialien -> Runplaner
        # "Rezept anschauen, dann Invention planen, dann Blueprints checken,
        # dann Materialien einkaufen, dann ingame mit dem Runplaner arbeiten."
        # Die drei insertTab-Aufrufe stehen im Code an verschiedenen Stellen
        # (jeder Tab wird dort gebaut, wo seine Daten entstehen) - deshalb
        # zaehlen die Indizes, nicht die Reihenfolge der Zeilen:
        #   Blueprints kommt als erster dazu und landet auf 1,
        #   Materialien schiebt sich auf 2, Invention davor auf 1.
        tab_icon_at(_tabs, 1, bp_tab_w, "Blueprints", "columns")

        # DER REITER HOLT DEN BESITZ SELBST (emm1018, Discord-Nutzer
        # 23.11.2026: "Load ESI ownership first" - einen Knopf dieses Namens
        # gibt es seit dem Aufraeumen nicht mehr sichtbar, geladen wurde nur
        # ueber Tools -> "Load everything from ESI"). Beim ERSTEN Oeffnen des
        # Reiters ohne bekannten Besitz, einmal je Fenster - scheitert der
        # Abruf, wird nicht in einer Schleife neu versucht.
        self._bd_bp_laedt = False
        _auto1018 = [False]

        def _bp_reiter_gezeigt1018(_i=None):
            if _tabs.currentWidget() is not bp_tab_w or _auto1018[0]:
                return
            if getattr(self, "_bd_bp_owned_counts", None) is not None:
                return
            if getattr(self, "_bd_bp_laedt", False):
                return
            _auto1018[0] = True
            _load_bp_ownership(auto=True)
        _tabs.currentChanged.connect(lambda _i: _bp_reiter_gezeigt1018())
        # (emm1874) wurde eine Stufe fertig, waehrend er woanders war
        _tabs.currentChanged.connect(lambda _i: self._stufen_licht())
        self._bd_bp_auto_laden = (_tabs, bp_tab_w, _auto1018)   # b-Suite
        # Derselbe Lader fuer "Buy Missing Blueprints" (emm1032).
        self._bd_bp_besitz_laden = _load_bp_ownership

        # ---- \U0001F9F0 Materialien-Tab: alle tatsächlich einzukaufenden Rohstoffe
        # (Blaupausen/Komponenten stehen im "Blueprints"-Tab) mit ESI-Bestand +
        # Status, genau wie dort - nutzt dieselben Daten wie "📦 Assets abziehen"
        # oben, kein eigener ESI-Abruf nötig. ------------------------------------
        mat_tab_w = QWidget(); mat_tab_v = QVBoxLayout(mat_tab_w)
        mat_tab_v.setContentsMargins(4, 0, 4, 4); mat_tab_v.setSpacing(6)
        # Zeile "Rohstoffe, die eingekauft werden muessen. Details in den
        # Spalten-Tooltips." ENTFERNT (Nutzer): der Tab heisst "Materialien",
        # die Spalten heissen BENOETIGT/BESITZE/FEHLT - der Satz sagte nichts,
        # was die Tabelle nicht selbst zeigt.
        # DAS LABEL BLEIBT ABER: es trug zusaetzlich die EINGEFROREN-Warnung,
        # und die ist keine Erklaerung, sondern eine Zustandsinfo ueber die
        # gezeigten Zahlen. Jetzt standardmaessig unsichtbar und nur fuer
        # diese Warnung da (Testkette hat den Wegfall sofort gemeldet).
        mat_tab_info = QLabel("")
        mat_tab_info.setObjectName("Muted"); mat_tab_info.setWordWrap(True)
        mat_tab_info.setVisible(False)
        mat_tab_v.addWidget(mat_tab_info)
        mat_tab_toolbar = QHBoxLayout(); mat_tab_toolbar.setContentsMargins(0, 0, 0, 0)
        # "Einkaufsliste erstellen" (Nutzer) - der Knopf kopiert laengst nicht
        # mehr direkt, er oeffnet das Einkaufsfenster. Der alte Name versprach
        # das Falsche.
        # AN self MERKEN (Sitzung 17): das Tutorial laesst ihn blinken.
        mat_copy_btn = self._bd_mat_copy_btn = QPushButton(
            _txt("Create shopping list"))
        mat_copy_btn.setIcon(icons.icon("cart"))
        # AN self MERKEN (emm547): `_einkauf_jetzt` liest denselben Haken,
        # damit die Detail-Zeile "Einkauf jetzt" genau die Liste nennt, die
        # der Knopf daneben kopiert.
        _rest_only_cb = self._bd_rest_only_cb = QCheckBox(
            _txt("only what is still missing"))
        _rest_only_cb.setToolTip(_txt(
            'ON: only the material for the runs that are still OPEN – the list shrinks while you build (same calculation as „Check missing materials“).\nOFF: the full plan quantity, as on the freeze day.\nWhat you have already built into the next stage is NOT bought again.'))
        mat_copy_btn.setToolTip(_txt(
            'Opens a window with what this plan still has to buy. There you copy the list for Multibuy or go to the Shopping list.'))
        # Amber umrandet, ohne eigene Flaeche. ETWAS GROESSER (Nutzer
        # 26.09.2026) - 14 px Schrift, mehr Polster; derselbe Stil gilt fuer
        # "Buy Missing Blueprints" und beide "Best Decryptor"-Knoepfe
        # (theme.amber_rahmen_knopf, EINE Stelle).
        mat_copy_btn.setStyleSheet(theme.amber_rahmen_knopf())
        mat_copy_btn.setMinimumHeight(34)

        def _collect_materials():
            """Alle Materialien des Plans mit den ECHTEN Zahlen aus
            _fill_material_tab (self._bd_mat_rows) - NICHT aus den angezeigten
            Texten: die Tabelle kuerzt gross Zahlen ("5.53M"), daraus laesst
            sich nichts zurueckrechnen. EINE Sammelstelle fuer das
            Einkaufsfenster UND die Kopier-Knoepfe."""
            out = []
            for r in (getattr(self, "_bd_mat_rows", None) or []):
                _reason = r.get("reason") or ""
                out.append({
                    "name": r.get("name") or "",
                    # de_scan4: aus - interner SCHLUESSEL (Kategorie/Stufe/Dict), Anzeige uebersetzt woanders
                    "cat": r.get("category") or "Rohstoffe",
                    # de_scan4: an
                    # benoetigt = ALLES, was der Plan braucht (auch was aus dem
                    # Lager kommt oder selbst gebaut wird) - genau die Menge
                    # fuer "Alle Materialien kopieren".
                    "benoetigt": int(r.get("total", 0) or 0),
                    "besitze": int(r.get("owned", 0) or 0),
                    # fehlt = was wirklich eingekauft werden muss (plan["buy"]).
                    # de_scan4: aus - Dict-SCHLUESSEL (interne Materialzeile), nie sichtbar
                    "fehlt": int(r.get("missing", 0) or 0),
                    # de_scan4: an
                    "status": _reason,
                    # Blacklist = "hab ich schon, wird extern besorgt". Bleibt
                    # SICHTBAR (Nutzer will alles sehen), wandert aber nicht in
                    # die Kopie - dort waere es eine falsche Bestellung.
                    "kopierbar": "Blacklist" not in _reason})
            out.sort(key=lambda r: (r["cat"], r["name"]))
            return out

        def _materials_multibuy(rows, feld):
            """Multibuy-Text nach Kategorie sortiert. `feld` ist "benoetigt"
            oder "fehlt" - die Auswahl der Menge ist der EINZIGE Unterschied
            zwischen den beiden Kopier-Knoepfen."""
            _CAT_ORDER = ["Intermediate Reactions", "Composite Reactions",
                          # de_scan4: aus - interner SCHLUESSEL (Kategorie/Stufe/Dict), Anzeige uebersetzt woanders
                          "Komponenten", "Mineralien", "Mond-Materialien",
                          # de_scan4: an
                          # KEIN t() HIER: _CAT_ORDER ist eine SCHLUESSEL-Liste.
                          # Die Zeilen tragen ihre Kategorie als Datenwert
                          # (r["cat"]) - uebersetzt man den Schluessel, landen
                          # auf Englisch alle Huellen still in "Rohstoffe".
                          # de_scan2: aus  (Kategorie-SCHLUESSEL, Anzeige via _kategorie_anzeige)
                          "PI", "Tools", "H\u00fcllen", "Fuel", "Rohstoffe"]
                          # de_scan2: an
            by_cat = {c: [] for c in _CAT_ORDER}
            n = 0
            for r in rows:
                if not r["kopierbar"] or r[feld] <= 0:
                    continue
                by_cat.setdefault(
                    # de_scan4: aus - interner SCHLUESSEL (Kategorie/Stufe/Dict), Anzeige uebersetzt woanders
                    r["cat"] if r["cat"] in by_cat else "Rohstoffe",
                    # de_scan4: an
                    []).append(f"{r['name']}\t{r[feld]}")
                n += 1
            lines = []
            for cat in _CAT_ORDER:
                items = by_cat.get(cat) or []
                if not items:
                    continue
                if lines:
                    lines.append("")
                lines.append(f"# {cat}")
                lines.extend(items)
            return "\n".join(lines), n

        def _copy_materials():
            """EINKAUFSFENSTER DIREKT AUS DEM BAUPLAN (Nutzer: "ich will den
            Einkaufswagen ausserhalb des Bauplanes umgehen koennen").
            Benutzt DENSELBEN Dialog wie der Einkaufswagen
            (`_cart_conflict_filter`, copy_mode=True) statt einen zweiten mit
            gleichem Zweck danebenzustellen: Item-Bilder, Aufklappen nach
            Charakter ("wer hat was wo"), Ampelfarben und Sortierung sind dort
            schon drin - nachgebaut waeren sie eine zweite Wahrheit, die
            auseinanderlaufen kann.
            show_all=True, weil hier ALLE Materialien des Plans zu sehen sein
            sollen, nicht nur die mit Bestandskonflikt."""
            _rows = getattr(self, "_bd_mat_rows", None) or []
            # NUR DER RESTBEDARF (Nutzer, Sitzung 16): "die Einkaufsliste zeigt
            # absurd viele Materialien an, die ich gar nicht mehr brauche, weil
            # ich Teile davon schon hergebaut habe ... ich will ja nicht mehr
            # einkaufen als noetig."
            #
            # Der Plan-Bedarf (r["total"]) ist die VOLLE Menge fuer alle Runs.
            # Sobald Runs erledigt sind, ist er zu hoch: das Material steckt
            # laengst in der naechsten Stufe. Dieselbe Rechnung wie die
            # Fehlbedarfs-Pruefung (mw_helpers.restbedarf_map) - EINE Wahrheit,
            # sonst sagen Knopf und Pruefung wieder Verschiedenes.
            #
            # WICHTIG, und darum ein SCHALTER statt stiller Umstellung: der
            # eingefrorene Plan haelt die Einkaufsliste bewusst stabil
            # ("gekauft ist gekauft", Sitzung 13). Wer den Vollkauf will,
            # bekommt ihn weiter - der Haken sagt, was gerade gilt.
            # REST-MODUS = Haken an UND ein gerechneter Plan offen (emm457).
            # NICHT an `_rest` festmachen: ist ALLES gebaut, ist der
            # Restbedarf ein LEERES Dict - das sah aus wie "kein Plan" und
            # der fertige Plan wollte die volle Menge noch einmal kaufen.
            # Die MENGENFRAGE steht in `_einkauf_jetzt` (emm547) - dieselbe
            # Stelle, aus der die Detail-Zeile "Einkauf jetzt" ihr Volumen
            # rechnet. Vorher stand sie nur hier, und der Bauplan nannte
            # daneben das Volumen einer ANDEREN Liste.
            # (emm1871) ein Bestand fuer die ganze Liste - sonst 5 s Warten
            from .mw_helpers import mit_bestand_merker as _mbm1871
            _ej = _mbm1871(self, lambda: self._einkauf_jetzt())()
            _rest_modus = bool(_ej["rest_modus"])

            # WAS MUSS ICH NOCH KAUFEN? – EINE WAHRHEIT (Sitzung 16).
            #
            # NUTZER: "wenn ich dieser Einkaufsliste Glauben schenken wuerde
            # und das kaufen wuerde, koennte ich mir gar nicht meine
            # fehlenden Materialien zusammenbauen."
            #
            # ZWEI FEHLER DER ERSTEN FASSUNG, beide in die GEFAEHRLICHE
            # Richtung (zu wenig kaufen):
            #   1. sie zog `r["owned"]` ab - beim eingefrorenen Plan ist das
            #      `max(Einfrier-Stand, live)` und zeigt laengst Verbrauchtes
            #      weiter an (derselbe Mechanismus, der ihn 13'400 Thulium
            #      Hafnite gekostet hat).
            #   2. sie zog `built` ab - die VOLLE Planproduktion, nicht das
            #      schon Gebaute. Abgezogen wurde also Material, das erst
            #      entstehen muss.
            #
            # Die Rechnung selbst steht in `_einkauf_jetzt`; hier wird nur
            # noch ihre Funktion benutzt.
            _rest_kaufmenge = _ej["rest_kaufmenge"]
            # DIE PROBE, ob die Rest-Rechnung ueberhaupt laeuft - steht in
            # `_einkauf_jetzt`, wird hier nur gelesen. Sie muss VOR `_menge`
            # stehen: `_menge` fragt sie, und die Liste `_items` ruft `_menge`
            # gleich darunter auf.
            _rest_da = bool(_ej["rest_da"])

            def _menge(r):
                # OHNE HAKEN: der VOLLE Bedarf, aber OHNE die Stufen, die der
                # Plan selbst baut (Nutzer, Sitzung 17: "nur die
                # Grundmaterialien, alles weitere baue ich ja daraus").
                # `total = missing + used + built` - `built` ist die
                # Eigenproduktion. Ohne diesen Abzug kaufte die Liste die
                # Zwischenstufe UND ihre Rohstoffe, also doppelt.
                # `_rest_da` MUSS mitgefragt werden (emm556): laeuft die
                # Rest-Rechnung nicht, ist `_rest_fehlt` leer und
                # `_rest_kaufmenge` liefert 0 fuer alles - die Liste bliebe
                # leer und behauptete "schon alles gedeckt", statt auf die
                # Vollmenge zurueckzufallen.
                if _rest_modus and _rest_da:
                    return _rest_kaufmenge(r)
                # Durch Reprocessing gedeckte Minerale werden wie Gebautes
                # NICHT gekauft - das Erz steht als eigene Zeile drin.
                return max(0, int(r.get("total", 0) or 0)
                           - int(r.get("built", 0) or 0)
                           - int(r.get("reprocessed", 0) or 0))

            _items = [(int(r["tid"]), r.get("name") or f"#{r['tid']}")
                      for r in _rows if _menge(r) > 0]
            if not _items:
                self._flash_tip(
                    _txt("Nothing left to buy \u2013 the remaining runs are covered.")
                    if _rest_modus else
                    _txt("Nothing to copy - the materials tab is empty."),
                    ms=self.FLASH_LESEN_MS)     # lesbar lange (Nutzer 26.09.2026)
                return
            _needed = {int(r["tid"]): _menge(r) for r in _rows}
            # Zu kopierende Mengen kommen aus DEM PLAN (Materialien-Tab), nicht
            # aus der Bestandsrechnung des Dialogs - sonst zeigt das Fenster
            # die Plan-Zahlen und kopiert andere.
            # "vollkauf" = KOMPLETT-EINKAUF AN DER FERTIGUNGSGRENZE
            # (Nutzer: "alles kaufen, um selber zu reacten/Komponenten/
            # Endprodukt zu bauen - je nach eingestellter Fertigungsstufe"):
            # voller Bedarf OHNE Bestandsabzug, aber OHNE die Stufen, die
            # der Plan selbst baut (deren Rohstoffe stehen als eigene
            # Zeilen laengst in der Liste). total - built = missing + used.
            # Die Fertigungstiefe steckt bereits in der Bau-Entscheidung
            # des Plans - hier wird nichts zweites gerechnet.
            # WAS FEHLT JETZT WIRKLICH? (Nutzer-Entscheidung Sitzung 12)
            #
            # `r["missing"]` ist beim EINGEFRORENEN Plan die Kaufmenge vom
            # Einfrier-Tag - sie schrumpft nicht, waehrend gebaut wird.
            # Deshalb standen laengst gekaufte Mineralien wieder auf der
            # Liste ("warum sollte ich mehr einkaufen wollen, als ich
            # brauche?").
            #
            # EINFRIEREN SCHUETZT DIE PLANUNG, NICHT DIE EINKAUFSLISTE: sein
            # eigener Tooltip nennt Rezept-Struktur, Mengen, Runplaner und
            # Preise - "damit du tagelang am Runplaner arbeiten kannst".
            # Der Wagen darf also der Wirklichkeit folgen.
            #
            # BEIDE RICHTUNGEN stimmen damit: gebaut -> faellt raus;
            # verloren (Transport, zerstoert) -> taucht wieder auf UND wird
            # zusaetzlich als "war gedeckt" markiert, damit man den
            # Unterschied zu "hatte ich nie" sieht.
            # Die PROBE, ob die Rest-Rechnung laeuft, steckt in
            # `_einkauf_jetzt` - dort entsteht auch die Menge selbst; sie
            # steht oben als `_rest_da`, noch vor `_menge`.
            _cqty = {int(r["tid"]): {"need": int(r.get("total", 0) or 0),
                                     # GENAU DIE MENGE, DIE DIE LISTE WAEHLT
                                     # (emm556). Vorher stand hier eine
                                     # ZWEITE Rechnung: sie fragte `_rest_da`
                                     # statt `_rest_modus` und lief damit
                                     # ohne Haken durch `_rest_kaufmenge` -
                                     # das liefert ohne Rest-Modus 0, also
                                     # Zeilen mit Menge 0 und ein "es gibt
                                     # keine missing Items", obwohl `_menge`
                                     # dieselben Zeilen mit voller Menge in
                                     # die Liste gesetzt hatte. Jetzt kann
                                     # das nicht mehr auseinanderlaufen: es
                                     # IST dieselbe Funktion.
                                     "missing": _menge(r),
                                     # built: fuer die Kopier-Modus-Ampel
                                     # ("gedeckt - wird gebaut" statt eines
                                     # irrefuehrenden "es fehlen X").
                                     "built": int(r.get("built", 0) or 0),
                                     "vollkauf": max(0,
                                         int(r.get("total", 0) or 0)
                                         - int(r.get("built", 0) or 0)
                                         - int(r.get("reprocessed", 0) or 0))}
                     for r in _rows}
            # (emm1381) Invention-Material eines eingefrorenen Plans
            # rechnet gegen den ECHTEN Bestand - dieselbe Zahl gehoert in
            # die Spalte "At build location" (sonst stuende dort weiter der
            # Stand vom Einfriertag neben einer Fehlmenge, die nicht dazu
            # passt).
            # (emm1801) dasselbe gilt fuer JEDE Zeile: die Fehlmenge daneben
            # rechnet gegen den echten Bestand.
            _ps1381 = dict(self._bd_echter_bestand() or {})
            for _r1381 in _rows:
                if _r1381.get("inv_rest"):
                    _ps1381[int(_r1381["tid"])] = int(_r1381.get("owned") or 0)
            self._cart_conflict_filter(
                _items, needed=_needed,
                plan_stock=_ps1381,
                show_all=True, copy_mode=True, copy_qty=_cqty)
        # SCHALTER: Restbedarf statt Vollmenge. Vorgabe AN - der Nutzer hat
        # den Vollkauf-Fall genau einmal (beim ersten Einkauf), den
        # Nachkauf-Fall bei jedem weiteren Blick.
        _rest_only_cb.setChecked(True)

        def _rest_umgestellt():
            _z1801 = getattr(self, "_bd_ej_zeile", None)
            if _z1801 is None:
                return
            try:
                _z1801()
            except RuntimeError:
                self._bd_ej_zeile = None      # Zeile gehoert einem alten Fenster
        _rest_only_cb.toggled.connect(lambda *_a: _rest_umgestellt())
        mat_copy_btn.clicked.connect(_copy_materials)
        # (emm1431) "Materials bought?" wird nicht mehr schon beim OEFFNEN
        # des Einkaufsfensters "Yes" - erst, wenn dort kopiert oder zur
        # Shopping list gegangen wird (`_cart_conflict_filter`).
        # AUF-/ZUKLAPPEN wie in Rezept-Struktur und Runplaner (Nutzer: "im
        # Materialien-Tab fehlt der Button"). Der Materialien-Baum hat
        # dieselben einklappbaren Kategorie-Gruppen - dass der Knopf hier
        # fehlte, war schlicht eine Luecke.
        # Der Knopf wird ERST NACH dem Baum verdrahtet (mat_tab_tbl gibt es
        # hier noch nicht); hier nur anlegen und einsortieren, damit er links
        # neben "Einkaufsliste erstellen" steht wie in den anderen Tabs.
        mat_expcol_btn = QPushButton(_txt("\u229e Expand all"))
        mat_expcol_btn.setToolTip(_txt("Expand/collapse all category groups."))
        mat_expcol_btn.setCheckable(True)
        mat_expcol_btn.setMaximumWidth(120)
        mat_tab_toolbar.addWidget(mat_expcol_btn)
        mat_tab_toolbar.addWidget(mat_copy_btn)
        mat_tab_toolbar.addWidget(_rest_only_cb)
        mat_tab_toolbar.addStretch()
        mat_tab_v.addLayout(mat_tab_toolbar)
        mat_tab_status = QLabel(""); mat_tab_status.setObjectName("Muted")
        mat_tab_v.addWidget(mat_tab_status)
        # GRUPPEN-BAUM statt flacher Tabelle (Nutzer-Vorgabe): Kategorien
        # einklappbar, mit Fortschritt je Gruppe. Ein QTreeWidget sortiert
        # INNERHALB des Elternknotens - die Gruppierung kann durch Sortieren
        # also nicht zerfallen (das war bei Gruppenzeilen in einer Tabelle
        # der Knackpunkt).
        mat_tab_tbl = QTreeWidget()
        mat_tab_tbl.setColumnCount(7)
        mat_tab_tbl.setHeaderLabels(
            [_txt("Material"), _txt("Category"), _txt("Required"), _txt("Owned"),
             _txt("Pasted"), _txt("Missing"), _txt("Status")])
        def _mat_toggle_expand(checked):
            mat_expcol_btn.setText(_txt("\u229f Collapse all") if checked
                                   else _txt("\u229e Expand all"))
            (mat_tab_tbl.expandAll if checked else mat_tab_tbl.collapseAll)()

        mat_expcol_btn.toggled.connect(_mat_toggle_expand)
        mat_tab_tbl.setRootIsDecorated(True)
        mat_tab_tbl.setIndentation(18)
        mat_tab_tbl.setUniformRowHeights(True)
        mat_tab_tbl.setAlternatingRowColors(False)
        mat_tab_tbl.setIconSize(QSize(22, 22))
        mat_tab_tbl.setStyleSheet(
            "QTreeWidget{border:none; outline:none; font-size:13px;}"
            "QTreeWidget::item{padding:5px 4px; "
            f"border-bottom:1px solid {theme.schleier(0.04)};}}"
            "QHeaderView::section{border:none; "
            "border-bottom:1px solid " + theme.BORDER + "; padding:6px 4px; "
            "color:" + theme.MUTED + "; font-size:11px;}")
        mat_tab_tbl.setEditTriggers(QTreeWidget.NoEditTriggers)
        mat_tab_tbl.setSortingEnabled(True)

        def _mat_dbl(_it, _col):
            # Gruppenzeilen tragen keine type_id - dort passiert nichts.
            _t = _it.data(0, Qt.UserRole) if _it is not None else None
            if _t:
                self._build_to_chart_tid(int(_t), _it.text(0))
        mat_tab_tbl.itemDoubleClicked.connect(_mat_dbl)
        # Rechtsklick: "Copy" + "Where is it?" (emm459).
        from .mw_basis import kopier_menue as _kopier_menue
        _kopier_menue(mat_tab_tbl, self._mat_tab_menue)
        # ---- Zweispaltig (Nutzer-VORGABE): links die Tabelle wie bisher,
        # rechts das feste Clipboard-Panel. Vorher war die rechte Hälfte des
        # Tabs schlicht leer und die Funktion steckte als weiterer Knopf in
        # der ohnehin überfüllten Kopfleiste. Splitter statt fixer Breite,
        # damit man das Panel bei Bedarf schmaler ziehen kann. ------------
        mat_split = QSplitter(Qt.Horizontal)
        mat_split.addWidget(mat_tab_tbl)

        # Das Panel ist der wichtigste Bedienpunkt dieses Tabs (Nutzer:
        # "muss gesehen werden") - deshalb eigener Rahmen, grosse Ueberschrift
        # und nur EINE Zeile Erklaerung. Details stehen in den Tooltips.
        paste_panel = QFrame()
        # AMBER wie alle anderen Panel-Akzente (Nutzer: "ich moechte, dass
        # alle Tabs farblich gleich aufgebaut sind"). Cyan bleibt der Farbe
        # fuer AKTIVE/ausgewaehlte Elemente vorbehalten - ein Panel-Rahmen ist
        # kein Zustand.
        paste_panel.setStyleSheet(
            f"QFrame{{background:{theme.PANEL2}; border:2px solid {theme.AMBER}; "
            f"border-radius:{theme.RAD_GROSS};}}")
        pp = QVBoxLayout(paste_panel)
        pp.setContentsMargins(12, 10, 12, 10); pp.setSpacing(7)
        # KEIN EIGENER TITEL MEHR (26.09.2026): das Panel sitzt jetzt in der
        # Klappe "Paste stock" der Seitenleiste - deren Kopf ist der Titel.
        # WOF\u00dcR das gut ist - stand bisher nirgends. Ohne diesen Satz wirkt
        # das Panel wie eine Doppelung des ESI-Bestands (Nutzer-Wunsch).
        pp_why = QLabel(_txt("Paste here if ESI is not fast enough."))
        pp_why.setWordWrap(True)
        pp_why.setStyleSheet(
            f"font-size:13px; font-weight:700; color:{theme.AMBER}; border:none;")
        pp_why.setToolTip(_txt(
            "ESI caches assets for up to an hour. Freshly delivered "
              "or just relocated material is therefore still missing "
              "there.\nThe same goes for material in places ESI cannot "
              "see for you.\nWhat you paste here applies as long as it "
              "is NEWER than the ESI data – after that ESI takes over "
              "again automatically."))
        pp.addWidget(pp_why)
# Anleitung "Hangar markieren -> Strg+C -> einfuegen -> Uebernehmen"
        # ENTFERNT (Nutzer). Sie steht jetzt im Tooltip des Textfelds, und der
        # Platzhaltertext im Feld zeigt das erwartete Format ohnehin.
        _pp_help_tip = _txt("Select the hangar in game \u2192 Ctrl+C \u2192 paste here "
                            "\u2192 Apply.\nExpected is ONE item per line: name, then "
                            "quantity.")
        from PySide6.QtWidgets import QPlainTextEdit as _QPTE
        paste_box = _QPTE()
        # de_scan3: aus  (Beispiel-Itemnamen aus EVE, sprachneutral)
        paste_box.setPlaceholderText("Gravimetric Sensor Cluster\t1.485\n"
                                     "Magpulse Thruster\t1.188\n\u2026")
        # de_scan3: an
        paste_box.setMinimumHeight(260)
        paste_box.setToolTip(_pp_help_tip)
        pp.addWidget(paste_box, 1)
        paste_perm_cb = QCheckBox(_txt("Keep after ESI updates"))
        paste_perm_cb.setStyleSheet("border:none;")
        # STANDARD AN (Nutzer: "der Haken schadet ja nicht, ist sinnvoll").
        # Begruendung: wer etwas von Hand einfuegt, tut das GERADE WEIL ESI
        # es nicht oder nicht schnell genug sieht. Ohne den Haken faellt der
        # Wert beim naechsten Abruf still auf 0 zurueck - genau der Fall, den
        # man vermeiden wollte. Abschalten kann man ihn weiterhin.
        paste_perm_cb.setChecked(True)
        paste_perm_cb.setToolTip(_txt(
            "ON (default): the pasted quantities apply permanently – "
              "even when ESI later delivers fresher data. What your jobs "
              "use or deliver afterwards is counted.\nOFF: they "
              "apply only as long as they are NEWER than the ESI data; "
              "after that ESI counts again.\nLeave it ON when ESI "
              "fundamentally cannot see this material – otherwise the "
              "value drops to 0 on the next fetch."))
        pp.addWidget(paste_perm_cb)
        paste_only_cb = QCheckBox(_txt("Ignore ESI \u2013 use this list only"))
        paste_only_cb.setStyleSheet("border:none;")
        paste_only_cb.setToolTip(_txt(
            "ON: the ESI stock is ignored for this plan, only the "
              "pasted list counts.\nRunning and finished jobs still "
              "count – they are in no hangar and cannot be pasted at "
              "all."))
        pp.addWidget(paste_only_cb)
        pp_btns = QHBoxLayout(); pp_btns.setContentsMargins(0, 0, 0, 0)
        paste_apply_btn = QPushButton(_txt("Apply"))
        paste_apply_btn.setIcon(icons.icon("check"))
        # Derselbe Stil wie "Create shopping list" (aa78: die beiden
        # Aktions-Knoepfe des Reiters sehen gleich aus) - EINE Stelle.
        paste_apply_btn.setStyleSheet(theme.amber_rahmen_knopf())
        paste_clear_btn = QPushButton(_txt("Clear"))
        paste_clear_btn.setIcon(icons.icon("trash"))
        paste_clear_btn.setStyleSheet(
            f"QPushButton{{border:1px solid {theme.BORDER}; border-radius:{theme.RAD}; "
            f"padding:5px 12px; color:{theme.MUTED};}}"
            f"QPushButton:hover{{border-color:{theme.RED}; color:{theme.RED};}}")
        pp_btns.addWidget(paste_apply_btn); pp_btns.addWidget(paste_clear_btn)
        pp_btns.addStretch()
        pp.addLayout(pp_btns)
        paste_state_lbl = QLabel("")
        paste_state_lbl.setWordWrap(True)
        paste_state_lbl.setStyleSheet("font-size:11px; border:none;")
        pp.addWidget(paste_state_lbl)

        def _paste_state_text():
            """Zustandszeile des Panels: Alter der Einfügung + Trefferbilanz +
            ob sie gerade tatsächlich GILT (Zeitstempel-Automatik)."""
            n_ok = len(getattr(self, "_bd_manual_stock", None) or {})
            n_bad = len(getattr(self, "_bd_manual_unknown", None) or [])
            if not n_ok and not n_bad:
                # LEER = NORMALFALL, also nichts sagen (Nutzer). Die Zeile
                # "Noch nichts eingefuegt" stand dauerhaft da und beschrieb
                # den Zustand, den man ohnehin sieht: ein leeres Feld.
                return ""
            _ts = getattr(self, "_bd_manual_ts", None)
            bits = [f"<b>{self._stock_age_text(_ts)}</b>",
                    _txt("{ok} recognised, {bad} unknown").format(ok=n_ok, bad=n_bad)]
            # 🔒-ABZUG AUCH HIER SICHTBAR (Nutzer-Vorfall: Hangar
            # eingefuegt, "Besitze aendert sich gar nicht" - die
            # Reservierungen ANDERER Plaene hatten den eingefuegten Bestand
            # an der zentralen Abzugsstelle geschluckt, aber die einzige
            # Anzeige dafuer hing am ESI-Pfad. Ohne diese Zeile sieht der
            # Einfuege-Weg wie kaputt aus, obwohl er korrekt rechnet).
            _ra_p = getattr(self, "_bd_reserved_applied", None) or {}
            if _ra_p:
                _rp_p = ", ".join(getattr(self, "_bd_reserved_plans", None)
                                  or [])
                bits.append(
                    f"<span style='color:{theme.AMBER};'>"
                    + _txt("{n} units deducted by reservations ({plans})").format(
                        n=f"{sum(_ra_p.values()):,}".replace(",", "'"), plans=_rp_p)
                    + "</span>")
            if getattr(self, "_bd_manual_legacy", False):
                bits.append(f"<span style='color:{theme.AMBER};'>"
                            + _txt('⚠ no timestamp (plan from before this feature) – kept after ESI updates until you paste anew') + "</span>")
            if getattr(self, "_bd_manual_only", False):
                bits.append(f"<span style='color:{theme.CYAN};'>"
                            + _txt("only pasted stock active") + "</span>")
            elif self._manual_stock_is_current(
                    _ts, getattr(self, "_bd_esi_stock_ts", None),
                    bool(getattr(self, "_bd_manual_perm", False))):
                bits.append(f"<span style='color:{theme.GREEN};'>"
                            + _txt("applies \u2713") + "</span>")
            else:
                bits.append(f"<span style='color:{theme.MUTED};'>"
                            + _txt("superseded: ESI data is fresher \u2013 ESI counts again")
                            + "</span>")
            out = " \u00b7 ".join(bits)
            _unk = getattr(self, "_bd_manual_unknown", None) or []
            if _unk:
                out += (f"<br><span style='color:{theme.AMBER};'>"
                        + _txt("\u26a0 not recognised: ") + ", ".join(_unk[:4])
                        + ("\u2026" if len(_unk) > 4 else "") + "</span>")
            return out

        def _sync_paste_panel(refill_box=True):
            """Panel auf den gespeicherten Stand bringen. Liest bewusst NUR
            Widgets, die oben schon existieren, und self-Attribute - darf
            deshalb sofort beim Aufbau laufen (Reihenfolge-Lehre)."""
            cur = dict(getattr(self, "_bd_manual_stock", None) or {})
            if refill_box:
                if cur:
                    try:
                        _nm = store.cached_names(list(cur))
                    except Exception:
                        _nm = {}
                    paste_box.setPlainText("\n".join(
                        f"{_nm.get(t, '#%d' % t)}\t{q}"
                        for t, q in sorted(cur.items())))
                else:
                    paste_box.setPlainText("")
            # Standardwerte je Haken: "Dauerhaft gueltig" ist AN, wenn nichts
            # anderes gespeichert ist (s. oben).
            for _cb, _attr, _dflt in ((paste_perm_cb, "_bd_manual_perm", True),
                                      (paste_only_cb, "_bd_manual_only", False)):
                _cb.blockSignals(True)
                _cb.setChecked(bool(getattr(self, _attr, _dflt)))
                _cb.blockSignals(False)
            # Leere Zeile auch WIRKLICH verstecken - ein leeres QLabel behaelt
            # sonst seine Hoehe und laesst eine Luecke stehen.
            _pst = _paste_state_text()
            paste_state_lbl.setText(_pst)
            paste_state_lbl.setVisible(bool(_pst))
        self._bd_sync_paste_panel = _sync_paste_panel
        _sync_paste_panel()

        def _paste_refresh_view():
            """Bestand neu auflösen + Ansicht nachziehen. Der volle Rebuild
            läuft über self._bd_full_rebuild (wird weiter unten belegt) -
            als self-Attribut, damit hier keine Vorwärts-Referenz entsteht."""
            self._recompute_bd_stock()
            _sync_paste_panel(refill_box=False)
            _fn = getattr(self, "_bd_full_rebuild", None)
            if _fn is not None:
                _fn()

        def _paste_apply():
            try:
                nmap = store.name_to_type_id()
            except Exception:
                nmap = {}
            parsed, unknown = self._parse_pasted_stock(paste_box.toPlainText(),
                                                       nmap)
            self._bd_manual_stock = parsed
            self._bd_manual_unknown = list(unknown or [])
            # Zeitstempel = JETZT. Ab hier gilt die Einfügung, solange sie
            # neuer ist als die ESI-Bestandsdaten (bzw. dauerhaft, s. Häkchen).
            self._bd_manual_ts = _time_mod.time() if parsed else None
            self._bd_manual_legacy = False
            self._bd_manual_perm = paste_perm_cb.isChecked()
            self._bd_manual_only = paste_only_cb.isChecked()
            msg = _txt("{ok} recognised, {bad} unknown \u2013 applied as pasted "
                       "stock").format(ok=len(parsed), bad=len(unknown or []))
            if unknown:
                msg += (" \u00b7 \u26a0 " + ", ".join(unknown[:3])
                        + ("\u2026" if len(unknown) > 3 else ""))
            self._flash_tip(msg)
            _paste_refresh_view()

        def _paste_clear():
            paste_box.setPlainText("")
            self._bd_manual_stock = {}
            self._bd_manual_unknown = []
            self._bd_manual_ts = None
            self._bd_manual_legacy = False
            self._flash_tip(_txt("Pasted stock cleared \u2013 the ESI stock "
                                 "counts again"))
            _paste_refresh_view()

        def _paste_flags(_checked=False):
            self._bd_manual_perm = paste_perm_cb.isChecked()
            self._bd_manual_only = paste_only_cb.isChecked()
            _paste_refresh_view()
        paste_apply_btn.clicked.connect(_paste_apply)
        paste_clear_btn.clicked.connect(_paste_clear)
        paste_perm_cb.toggled.connect(_paste_flags)
        paste_only_cb.toggled.connect(_paste_flags)

        # IN EINE KLAPPE RECHTS, STANDARD ZU (Nutzer 26.09.2026: "Paste
        # Stock ist gut und nuetzlich, aber wenn alles richtig eingestellt
        # ist, braucht man das ja nicht. Packen wir das in ein Dropdown als
        # rechte Sidebar und machen es standardmaessig zu. Mit der Info, wenn
        # man es aufklappt: 'Du brauchst keine Stocks zu pasten, da dieses
        # Tool eigentlich mit ESI funktioniert. Es sei denn, du moechtest es
        # nicht.' und dann weiter -> Dropdown geht auf. Schliessen kann man
        # wieder ohne Kommentar").
        # Ablauf: Klappe auf -> NUR der Hinweis mit "Continue"; "Continue"
        # -> Hinweis weg, Panel da. Klappe zu -> einfach zu; beim naechsten
        # Aufklappen kommt der Hinweis wieder (jedes Oeffnen ist eine neue
        # Entscheidung gegen ESI).
        pp_side = QWidget()
        pp_side_v = QVBoxLayout(pp_side)
        pp_side_v.setContentsMargins(4, 6, 0, 4); pp_side_v.setSpacing(0)
        pp_inner = QWidget()
        pp_inner_v = QVBoxLayout(pp_inner)
        pp_inner_v.setContentsMargins(0, 0, 0, 0); pp_inner_v.setSpacing(6)
        pp_hint = QFrame()
        pp_hint.setStyleSheet(
            f"QFrame{{background:{theme.PANEL2}; border:1px solid {theme.AMBER}; "
            f"border-radius:{theme.RAD_GROSS};}}")
        pp_hint_v = QVBoxLayout(pp_hint)
        pp_hint_v.setContentsMargins(12, 10, 12, 10); pp_hint_v.setSpacing(8)
        pp_hint_lbl = QLabel(_txt(
            "You do not need to paste stock \u2013 this tool works with ESI. "
            "Only if you do not want that."))
        pp_hint_lbl.setWordWrap(True)
        pp_hint_lbl.setStyleSheet(
            f"font-size:13px; color:{theme.TEXT}; border:none;")
        pp_hint_v.addWidget(pp_hint_lbl)
        pp_weiter_btn = QPushButton(_txt("Continue"))
        pp_weiter_btn.setIcon(icons.icon("check"))
        pp_weiter_btn.setStyleSheet(theme.amber_rahmen_knopf())
        _pp_wr = QHBoxLayout(); _pp_wr.setContentsMargins(0, 0, 0, 0)
        _pp_wr.addWidget(pp_weiter_btn); _pp_wr.addStretch()
        pp_hint_v.addLayout(_pp_wr)
        pp_inner_v.addWidget(pp_hint)
        pp_inner_v.addWidget(paste_panel, 1)
        paste_panel.hide()
        # EINKAUFS-HUBS JE BAUPLAN (emm722, Teil 2a; emm619 war nur die
        # Speicherung). SITZT IM MATERIALS-TAB, ueber "Paste stock"
        # (Nutzer 25.10.2026: "das passt aber meiner meinung nach besser
        # in den Materials Tab, da wo man einkaufen geht").
        # Nutzer-Anforderungen: "1. ja genau auch Compresste
        # Erze Logik muss greiffen / 2. marktiefe orderstaerke sehr wichtig
        # orderleiter / 3. Hubs muessen beide auf aktuellen Preis stand
        # gescannt weren koennen" und "button ist noch nicht im Bauplan" -
        # die zwei Dropdowns sassen unauffindbar im "Details"-Block.
        _mh_panel = QWidget()
        _mhv = QVBoxLayout(_mh_panel)
        _mhv.setContentsMargins(10, 4, 6, 4); _mhv.setSpacing(4)
        # AUSDRUECKLICHER SCHALTER (Nutzer 25.10.2026: "nenne als titel
        # nicht Buy Hubs sondern effektiv 'Multi-Hub' und dann ein Button
        # oder schieberegler 'Activate Multi Hub'"): Multi-Hub ist nur an,
        # wenn der Haken gesetzt ist - die Hub-Wahl allein schaltet nichts
        # mehr scharf (_bd_multi_hub_an, pro Plan gespeichert; alte Plaene
        # mit gesetztem Hub A gelten als AN, s. Loader).
        mh_an_cb = _QCheckBox(_txt("Activate Multi-Hub"))
        mh_an_cb.setChecked(bool(getattr(self, "_bd_multi_hub_an", False)))
        mh_an_cb.setToolTip(_txt(
            "ON: this plan buys from all hubs below (after a scan). "
            "OFF: only „Buy from“ counts – pick a hub "
            "there to shop at ONE other hub, or leave it on "
            "„scanned hub only“ for the old behaviour. The "
            "chosen hubs stay saved."))
        _mhv.addWidget(mh_an_cb)
        # MINDESTVOLUMEN + PAUSCHALE AUCH HIER (emm961, Nutzer: "das ganze im
        # Details Tab Und im Materials Tab auch eingeben koennen"). Dieselben
        # zwei Werte wie im Details-Reiter - beide Feldpaare zeigen immer
        # dasselbe (`_bd_frmin_felder_bauen`).
        _mh_min_row = QHBoxLayout()
        _mh_min_row.setContentsMargins(0, 0, 0, 0); _mh_min_row.setSpacing(6)
        _mh_min_lbl = QLabel(_txt("Freight minimum:")); _mh_min_lbl.setObjectName("Muted")
        _mh_min_row.addWidget(_mh_min_lbl)
        _mh_min_vol, _mh_min_flat = self._bd_frmin_felder_bauen(dlg, lambda: rebuild())
        _mh_min_row.addWidget(_mh_min_vol)
        _mh_min_row.addWidget(_mh_min_flat)
        _mh_min_row.addStretch()
        _mhv.addLayout(_mh_min_row)
        from PySide6.QtWidgets import QDoubleSpinBox as _QDSB_MH

        def _mh_fracht_feld(key_fn):
            _sp = _QDSB_MH()
            _sp.setRange(0.0, 1000000.0)
            _sp.setDecimals(0)
            _sp.setSingleStep(50.0)
            _sp.setSuffix(" ISK/m\u00b3")
            _sp.setMaximumWidth(120)
            _sp.setToolTip(_txt(
                "This hub's own freight (ISK per m³) to the build site. It decides WHICH hub supplies a material (landed price comparison); with „Freight in decision“ on, it is also part of the calculated price."))

            def _laden():
                _fr = getattr(self, "_bd_buy_hub_fracht", None) or {}
                _sp.blockSignals(True)
                _sp.setValue(float(_fr.get(key_fn() or "", 0) or 0))
                _sp.blockSignals(False)

            def _geaendert():
                _k = key_fn()
                if not _k:
                    return
                _fr = dict(getattr(self, "_bd_buy_hub_fracht", None) or {})
                _alt_v = float(_fr.get(_k, 0) or 0)
                if _sp.value() > 0:
                    _fr[_k] = float(_sp.value())
                else:
                    _fr.pop(_k, None)
                if float(_fr.get(_k, 0) or 0) == _alt_v:
                    return             # unveraendert -> kein Rechenlauf
                self._bd_buy_hub_fracht = _fr
                self._bd_plan_cache = None
                rebuild()
                self._hub_wahl_sichern()        # emm1138
            _sp.editingFinished.connect(_geaendert)
            _sp._mh_laden = _laden
            _laden()
            return _sp

        def _mh_key_von(combo):
            _d = combo.currentData()
            if not _d:
                return None
            if isinstance(_d, (tuple, list)) and len(_d) == 2 \
                    and _d[0] == "struct":
                return f"struct:{int(_d[1])}"
            return str(_d)
        def _mh_key_a():
            # Hub A ausdruecklich gewaehlt -> dessen Schluessel; auf
            # "(scanned hub only)" gehoert das Feld dem IMPLIZITEN Hub A
            # = gescannter Hub (emm729/emm731, Nutzer: "Frachtkosten
            # greifen nur wenn Buy From extra gewaehlt wird und nicht
            # ueber den Global Hub") - vorher hatte es dann keinen
            # Schluessel und die eingetragene Fracht verpuffte still.
            _k = _mh_key_von(buyhub_a_cb)
            if _k:
                return _k
            _w = self._bd_aktiver_hub_wahl()
            if isinstance(_w, (tuple, list)) and len(_w) == 2 \
                    and _w[0] == "struct":
                return f"struct:{int(_w[1])}"
            return str(_w) if _w else None
        # "WIE KAUFEN?" JE HUB (emm733, Nutzer: "From By orders: oder
        # From Sell Orders ( Sell orders sind dabei immer standard
        # angehackt ... vielleicht einfach links vom Dropdown der
        # Hubs"): kleines Dropdown je Hub-Zeile. "Buy orders" heisst:
        # du stellst dort eigene Kauforders - der Plan rechnet mit
        # bester Buy-Order x (1 + deine Brokergebuehr am Hub), Details
        # weisen die Gebuehr aus. Ein Seiten-Wechsel nach dem Scan
        # macht das Buch unguetig (Karte warnt, Knopf blinkt).
        def _mh_seite_feld(key_fn):
            _cb7 = QComboBox()
            _cb7.addItem(_txt("Sell orders"), "sell")
            _cb7.addItem(_txt("Buy orders"), "buy")
            _cb7.setFixedWidth(96)
            _cb7.setToolTip(_txt(
                "How to shop at this hub: „Sell orders“ buys "
                "instantly from the sell ladder (default). „Buy "
                "orders“ means you place your own buy orders there "
                "– priced as best buy order plus your broker fee "
                "(fill time is up to the market)."))

            def _laden7():
                _cb7.blockSignals(True)
                _cb7.setCurrentIndex(
                    1 if self._bd_hub_seite(key_fn() or "") == "buy"
                    else 0)
                _cb7.blockSignals(False)

            def _ge7(_i=0):
                _k7 = key_fn()
                if not _k7:
                    return
                _s7 = dict(getattr(self, "_bd_buy_hub_seite", None) or {})
                _alt7 = "buy" if _s7.get(_k7) == "buy" else "sell"
                _neu7 = _cb7.currentData() or "sell"
                if _neu7 == _alt7:
                    return
                if _neu7 == "buy":
                    _s7[_k7] = "buy"
                else:
                    _s7.pop(_k7, None)
                self._bd_buy_hub_seite = _s7
                self._bd_plan_cache = None
                rebuild()
                self._hub_wahl_sichern()        # emm1138
            _cb7.currentIndexChanged.connect(_ge7)
            _cb7._mh_laden = _laden7
            _laden7()
            return _cb7
        # SPALTEN-TITEL ueber den ISK/m3-Feldern (emm731, Nutzer: "Schreib
        # da oben bitte noch an Freight Costs: Damit man weiss um was es
        # da geht bei diesen ISK/Kubik eingabe felder").
        _row_mh0 = QHBoxLayout(); _row_mh0.setSpacing(6)
        _row_mh0.addStretch(1)
        _mh_fr_titel = QLabel(_txt("Freight costs:"))
        _mh_fr_titel.setObjectName("Muted")
        _mh_fr_titel.setStyleSheet("font-size:11px;")
        _mh_fr_titel.setFixedWidth(120)
        _mh_fr_titel.setAlignment(Qt.AlignHCenter)
        _mh_fr_titel.setToolTip(_txt(
            "This hub's own freight (ISK per m³) to the build site. It decides WHICH hub supplies a material (landed price comparison); with „Freight in decision“ on, it is also part of the calculated price."))
        _row_mh0.addWidget(_mh_fr_titel)
        _mhv.addLayout(_row_mh0)
        _row_mha = QHBoxLayout(); _row_mha.setSpacing(6)
        _row_mha.addWidget(_buyhub_ctrl[0])          # "Buy from:"
        _mh_seite_a = _mh_seite_feld(_mh_key_a)      # emm733: Sell/Buy
        _row_mha.addWidget(_mh_seite_a)
        _row_mha.addWidget(_buyhub_ctrl[1], 1)       # Hub-A-Dropdown
        _mh_fracht_a = _mh_fracht_feld(_mh_key_a)
        _row_mha.addWidget(_mh_fracht_a)
        _mhv.addLayout(_row_mha)
        _row_mhb = QHBoxLayout(); _row_mhb.setSpacing(6)
        _row_mhb.addWidget(_buyhub_ctrl[2])          # "+ optional:"
        _mh_seite_b = _mh_seite_feld(lambda: _mh_key_von(buyhub_b_cb))
        _row_mhb.addWidget(_mh_seite_b)
        _row_mhb.addWidget(_buyhub_ctrl[3], 1)       # Hub-B-Dropdown
        _mh_fracht_b = _mh_fracht_feld(lambda: _mh_key_von(buyhub_b_cb))
        _row_mhb.addWidget(_mh_fracht_b)
        _mhv.addLayout(_row_mhb)
        _row_mhc = QHBoxLayout(); _row_mhc.setSpacing(6)
        _row_mhc.addWidget(_buyhub_ctrl[4])          # "+ optional:" (C)
        _mh_seite_c = _mh_seite_feld(lambda: _mh_key_von(buyhub_c_cb))
        _row_mhc.addWidget(_mh_seite_c)
        _row_mhc.addWidget(_buyhub_ctrl[5], 1)       # Hub-C-Dropdown
        _mh_fracht_c = _mh_fracht_feld(lambda: _mh_key_von(buyhub_c_cb))
        _row_mhc.addWidget(_mh_fracht_c)
        _mhv.addLayout(_row_mhc)
        # Aufgeklappte Liste BREITER als das Feld (emm722, Nutzer:
        # "dropdfown sehr schnmall teilweise kann man Hubname nicht
        # lesen"): die Popup-Breite folgt dem laengsten Eintrag, nicht
        # der Feldbreite - lange Strukturnamen ("4-HWWF - Winter
        # Palace Trade Center") bleiben lesbar.
        for _cb_mh in (buyhub_a_cb, buyhub_b_cb, buyhub_c_cb):
            try:
                _cb_mh.view().setMinimumWidth(
                    _cb_mh.view().sizeHintForColumn(0) + 28)
            except Exception:
                pass
        # Hub-Wechsel: Fracht-Feld springt auf den gemerkten Wert des
        # neuen Hubs (dieselbe Mechanik wie die Reprocessing-Steuer je
        # Struktur, emm496).
        buyhub_a_cb.currentIndexChanged.connect(
            lambda _i=0: (_mh_fracht_a._mh_laden(),
                          _mh_seite_a._mh_laden()))
        buyhub_b_cb.currentIndexChanged.connect(
            lambda _i=0: (_mh_fracht_b._mh_laden(),
                          _mh_seite_b._mh_laden()))
        buyhub_c_cb.currentIndexChanged.connect(
            lambda _i=0: (_mh_fracht_c._mh_laden(),
                          _mh_seite_c._mh_laden()))
        _mh_scan_btn = QPushButton(" " + _txt("Scan all hubs"))
        _mh_scan_btn.setIcon(icons.icon("refresh"))
        _mh_scan_btn.setStyleSheet("padding:4px 10px; font-size:11px;")
        _mh_scan_btn.setToolTip(_txt(
            "Fetches the CURRENT sell order ladders of the chosen buy "
            "hub(s) for this plan's materials (one request per item at an "
            "NPC hub; a player structure is read in one go). The plan then "
            "buys each material depth-aware from the cheaper source."))
        _mhv.addWidget(_mh_scan_btn)
        # BLINKENDER SCAN-KNOPF (emm726, Nutzer 25.10.2026: "wir muessen
        # den hub scan button blinken lassen wenn wir eine aenderung
        # vornehmen und die Hub Preise oder so nicht stimmen"): sobald die
        # gescannten Buecher nicht mehr zum Plan passen (Hub gewechselt,
        # noch gar nicht gescannt, Items ohne Antwort, oder NEUE Kauf-Items
        # die es beim Scan noch nicht gab - z. B. nach Decryptor- oder
        # Bau/Kauf-Wechsel), blinkt der Knopf amber. Ob das so ist,
        # entscheidet NUR _mh_karte_nachziehen - dieselbe Stelle, die die
        # Warnzeilen schreibt (Regel 9, kein zweiter Rechenweg).
        _mh_blink = QTimer(_mh_scan_btn)
        _mh_blink.setInterval(600)
        _mh_stil_normal = _mh_scan_btn.styleSheet()
        _mh_blink_an = {"an": False}

        def _mh_blink_tick():
            _mh_blink_an["an"] = not _mh_blink_an["an"]
            _mh_scan_btn.setStyleSheet(
                f"padding:4px 10px; font-size:11px; "
                f"background:{theme.AMBER}; color:#1a1a1a; "
                f"font-weight:bold;"
                if _mh_blink_an["an"] else _mh_stil_normal)
        _mh_blink.timeout.connect(_mh_blink_tick)

        def _mh_blink_setzen(noetig):
            # NUR MIT "ACTIVATE MULTI-HUB" (emm1025, Nutzer 24.11.2026: "scan
            # both hubs now soll nur blinken wenn ich multi Hub aktiviere").
            # Ohne Haken zaehlt zwar "Buy from" allein (Solo-Hub, emm732) und
            # die amberne Zeile darunter sagt weiter, dass ein Scan fehlt -
            # aber geblinkt wird nur, wenn er Multi-Hub wirklich angeschaltet
            # hat.
            noetig = bool(noetig) and bool(
                getattr(self, "_bd_multi_hub_an", False))
            if noetig and not _mh_blink.isActive():
                _mh_blink.start()
            elif not noetig and _mh_blink.isActive():
                _mh_blink.stop()
                _mh_blink_an["an"] = False
                _mh_scan_btn.setStyleSheet(_mh_stil_normal)
        _mh_status = QLabel("")
        _mh_status.setWordWrap(True)
        _mh_status.setStyleSheet("font-size:11px;")
        _mh_status.setObjectName("Muted")
        _mhv.addWidget(_mh_status)

        def _mh_karte_nachziehen(_plan=None):
            """Statuszeile der Karte: Preisstand, Ausfaelle, und der
            Einkaufs-Split der aktuellen Kaufliste je Hub (emm722) -
            dieselben Bausteine wie die Preisfunktion
            (industry.multihub_leiter/multihub_split, Regel 9)."""
            import time as _t_mh
            if not self._bd_buy_hub_locs():
                _mh_status.setText(_txt(
                    "No extra buy hub chosen \u2013 everything is bought "
                    "at the scanned hub, as before."))
                _mh_status.setStyleSheet("font-size:11px;")
                _mh_blink_setzen(False)
                return
            _stand = getattr(self, "_bd_mh_stand", None) or {}
            # Gefilterte Buecher (emm725): nur die der AKTUELL gewaehlten
            # Hubs - dieselbe Quelle wie Preisfunktion und Kopier-Knoepfe.
            _books = self._bd_multihub_books()
            # "Gescannt?" fragt die UNGEFILTERTEN Buecher (emm961): ein Hub,
            # der wegen der Fracht-Pauschale nichts liefert, ist trotzdem
            # gescannt - sonst blinkte der Scan-Knopf seinetwegen.
            _books_alle = self._bd_multihub_books(alle=True)
            if not _books:
                _mh_status.setText("\u26a0 " + _txt(
                    "Buy hubs chosen but not scanned yet \u2013 the plan "
                    "still calculates with the scanned hub. Press \u201e"
                    "Scan all hubs\u201c."))
                _mh_status.setStyleSheet(
                    f"font-size:11px; color:{theme.AMBER};")
                _mh_blink_setzen(True)
                return
            _teile = []
            _ts_mh = _stand.get("ts")
            if _ts_mh:
                _teile.append(_txt("prices from {hhmm}").format(
                    hhmm=_t_mh.strftime("%H:%M", _t_mh.localtime(_ts_mh))))
            _plan_mh = _plan or ((getattr(self, "_bd_plan_ref", None) or {})
                                 .get("plan")) or {}
            _buy_mh = _plan_mh.get("buy") or {}
            _fr_mh = getattr(self, "_bd_buy_hub_fracht", None) or {}
            try:
                _vols_mh, _ = self._item_volumes_with_esi_fix(
                    [int(_t2) for _t2 in _buy_mh])
            except Exception:
                _vols_mh = {}
            _summen, _rest_items, _fallback = {}, [], 0
            # NEUE Kauf-Items, die es beim Scan noch nicht gab (emm726):
            # fuer die faellt der Rueckfall auf den gescannten Hub nur an,
            # WEIL noch nicht gescannt wurde - ein neuer Scan holt sie in
            # die Hub-Listen. Genau dann soll der Knopf blinken; ein Item,
            # das gescannt wurde und wirklich keine Orders hat, nicht.
            _tids_scan = {int(_t3) for _t3 in (_stand.get("tids") or ())}
            _fb_neu = 0
            for _t2, _q2 in _buy_mh.items():
                _lt = industry.multihub_leiter(
                    _books, int(_t2), _fr_mh,
                    (_vols_mh or {}).get(int(_t2), 0) or 0)
                if not _lt:
                    _fallback += 1
                    if int(_t2) not in _tids_scan:
                        _fb_neu += 1
                    continue
                _sp2, _rest2 = industry.multihub_split(_lt, int(_q2 or 0))
                for _h2, (_n2, _roh2, _lp2) in _sp2.items():
                    _d2 = _summen.setdefault(_h2, [0, 0.0])
                    _d2[0] += _n2
                    _d2[1] += _roh2
                if _rest2 > 0:
                    _rest_items.append(int(_t2))
            _namen_mh = {_k2: (_l2.get("label") or _k2)
                         for _k2, _l2 in self._bd_buy_hub_locs()}
            for _h2 in sorted(_summen):
                _n2, _kost2 = _summen[_h2]
                _stk2 = f"{_n2:,}".replace(",", "'")
                _teile.append(f"{_namen_mh.get(_h2, _h2)}: "
                              f"{isk(_kost2)} ({_stk2} " + _txt("units")
                              + ")")
            if _fallback:
                _teile.append(_txt("{n} item(s) only at the scanned hub")
                              .format(n=_fallback))
            _warn_mh = []
            # Hub NACH dem Scan gewechselt (emm725): sein Buch fehlt noch -
            # bis zum naechsten Scan rechnet er nicht mit, und das steht
            # HIER statt stillschweigend falscher Listen (Nutzer-Fund
            # 25.10.2026: Dodixie statt 4-HWWF gewaehlt, alte Liste blieb).
            for _k2 in sorted(getattr(self, "_bd_mh_pauschal_aus", None) or ()):
                if _k2 in _books_alle:
                    _teile.append(_txt(
                        "{hub}: skipped \u2013 below the freight minimum (the "
                        "flat fee would cost more than buying there saves)")
                        .format(hub=_namen_mh.get(_k2, _k2)))
            for _k2, _l2 in self._bd_buy_hub_locs():
                if _k2 not in _books_alle:
                    _warn_mh.append("⚠ " + _txt(
                        "{hub}: not scanned yet – press „Scan "
                        "all hubs“").format(
                        hub=_namen_mh.get(_k2, _k2)))
            # Items ohne ESI-Antwort (emm725): die rechnen am gescannten
            # Hub weiter, aber der Nutzer sieht, dass ein neuer Scan sie
            # in die Hub-Listen holen wuerde.
            for _h2, _n2o in (_stand.get("no_answer") or {}).items():
                if _h2 in {_k3 for _k3, _l3 in self._bd_buy_hub_locs()}:
                    _warn_mh.append("⚠ " + _txt(
                        "{hub}: {n} item(s) without answer – scan "
                        "again").format(
                        hub=_namen_mh.get(_h2, _h2), n=int(_n2o)))
            for _h2, _e2 in (_stand.get("fehler") or {}).items():
                _warn_mh.append("\u26a0 " + _txt(
                    "{hub} not loadable: {err}").format(
                    hub=_namen_mh.get(_h2, _h2), err=_e2))
            if _rest_items:
                _warn_mh.append("\u26a0 " + _txt(
                    "market too thin for {n} item(s) \u2013 the chosen "
                    "hubs together do not cover the need").format(
                    n=len(_rest_items)))
            _mh_status.setText(" \u00b7 ".join(_teile)
                               + ("\n" + "\n".join(_warn_mh) if _warn_mh
                                  else ""))
            _mh_status.setStyleSheet(
                f"font-size:11px; color:{theme.AMBER};" if _warn_mh
                else "font-size:11px;")
            # BLINKEN genau dann, wenn ein NEUER Scan etwas aendern
            # wuerde (emm726): ungescannter Hub, Items ohne Antwort,
            # neue Kauf-Items ohne Buch, oder ein ganzer Hub-Ausfall
            # (emm728, Sicherheits-Pruefung: "Struktur-Orderbuch liess
            # sich nicht frisch laden" stand zwar als Warnzeile da,
            # blinkte aber nicht - dabei hilft genau hier ein neuer
            # Scan). "Markt zu duenn" blinkt NICHT - das aendert kein
            # Scan.
            _scan_noetig = (
                any(_k4 not in _books_alle
                    for _k4, _l4 in self._bd_buy_hub_locs())
                or bool(_stand.get("no_answer"))
                or bool(_stand.get("fehler"))
                or _fb_neu > 0)
            _mh_blink_setzen(_scan_noetig)
        self._bd_mh_karte_nachziehen = _mh_karte_nachziehen

        # LADESCREEN UEBER DEM GANZEN FENSTER WAEHREND DES SCANS (emm727,
        # Nutzer 25.10.2026: "gerne auch ein ladescreen einfuegen damit man
        # halt nichts flasches anklicken kann in der Zeit, wir muessen den
        # App-Nutzer manchmal vor sich selbst schuetzen"). Ein halb-
        # transparentes Kind des Dialogs deckt ALLES ab und schluckt jeden
        # Klick - waehrend des Scans kann man weder Hubs wechseln noch
        # Kopier-Knoepfe druecken noch den Plan umbauen.
        from PySide6.QtWidgets import QFrame as _QFrame727
        from PySide6.QtCore import QObject as _QObj727, QEvent as _QEv727
        _mh_lade = _QFrame727(dlg)
        _mh_lade.setObjectName("Ladeschirm")
        _mh_lade.setStyleSheet(
            f"QFrame#Ladeschirm{{background: {theme.vorhang(0.82)};}}")
        _lv727 = QVBoxLayout(_mh_lade)
        _lv727.setAlignment(Qt.AlignCenter)
        _mh_lade_spin = LadeRing("⠋")
        _mh_lade_spin.setAlignment(Qt.AlignCenter)
        _mh_lade_spin.setStyleSheet(
            f"color:{theme.auf_vorhang('CYAN')}; font-size:64px; "
            f"font-family:{theme.MONO}; background: transparent;")
        _mh_lade_txt = QLabel(_txt("Scanning buy hubs …"))
        _mh_lade_txt.setAlignment(Qt.AlignCenter)
        _mh_lade_txt.setStyleSheet(
            f"color:{theme.auf_vorhang('TEXT')}; font-size:19px; font-weight:600; "
            f"padding-top:6px; background: transparent;")
        _lv727.addWidget(_mh_lade_spin, alignment=Qt.AlignCenter)
        _lv727.addWidget(_mh_lade_txt, alignment=Qt.AlignCenter)
        _mh_lade.hide()
        _mh_lade_timer = QTimer(_mh_lade)
        _mh_lade_timer.setInterval(90)
        _mh_spin_zeichen = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"
        _mh_spin_idx = {"i": 0}

        def _mh_lade_tick():
            _mh_spin_idx["i"] = (_mh_spin_idx["i"] + 1) % len(_mh_spin_zeichen)
            _mh_lade_spin.setText(_mh_spin_zeichen[_mh_spin_idx["i"]])
        _mh_lade_timer.timeout.connect(_mh_lade_tick)

        def _mh_lade_zeigen(an):
            if an:
                _mh_lade.setGeometry(dlg.rect())
                _mh_lade.raise_()
                _mh_lade.show()
                # Tastatur-Loch stopfen (emm728, Sicherheits-Pruefung):
                # der Schirm schluckt Maus-Klicks, aber ein Knopf hinter
                # ihm behielte den Fokus - Enter/Leertaste haette ihn
                # trotzdem ausgeloest. Der Schirm zieht den Fokus an sich.
                _mh_lade.setFocusPolicy(Qt.StrongFocus)
                _mh_lade.setFocus()
                _mh_lade_timer.start()
            else:
                _mh_lade_timer.stop()
                _mh_lade.hide()

        class _MhLadeFolgt(_QObj727):
            # Fenster waehrend des Scans vergroessert? Der Schirm folgt -
            # sonst entstuende ein klickbarer Randstreifen.
            def eventFilter(self, _obj, _ev):
                if (_ev.type() == _QEv727.Resize
                        and _mh_lade.isVisible()):
                    _mh_lade.setGeometry(dlg.rect())
                return False
        _mh_lade_filter = _MhLadeFolgt(dlg)
        dlg.installEventFilter(_mh_lade_filter)

        def _mh_scan():
            _mh_blink_setzen(False)   # waehrend des Scans Ruhe (emm726)
            _mh_scan_btn.setEnabled(False)
            _mh_lade_zeigen(True)     # emm727: nichts anklickbar

            def _fertig_mh():
                _mh_lade_zeigen(False)
                _mh_scan_btn.setEnabled(True)
                # ruft _mh_karte_nachziehen mit dem neuen Plan; laedt noch
                # etwas anderes, rechnet DAS gleich fuer alle (emm1469).
                self._bd_rebuild_oder_sammeln("mh")
            if not self._bd_multihub_scan(fertig=_fertig_mh):
                _mh_lade_zeigen(False)
                _mh_scan_btn.setEnabled(True)
                _mh_karte_nachziehen()
        _mh_scan_btn.clicked.connect(_mh_scan)

        def _mh_enable():
            # Hub A, sein Frachtfeld und der Scan-Knopf sind IMMER
            # bedienbar (emm732, Nutzer 26.10.2026: "ich muss noch multi
            # hub aktivieren um den Buy From: Hub zu aendern" / "es kann
            # ja sein das ich solo hub will aber halt in Dodixie einkafen
            # moechte") - der Haken schaltet nur die Zusatz-Hubs B/C frei.
            _an = mh_an_cb.isChecked()
            for _w2 in (_buyhub_ctrl[3], _buyhub_ctrl[5],
                        _mh_fracht_b, _mh_fracht_c,
                        _mh_seite_b, _mh_seite_c):
                _w2.setEnabled(_an)

        def _mh_an_toggle(checked=False):
            self._bd_multi_hub_an = bool(checked)
            _mh_enable()
            self._bd_plan_cache = None
            # LADE-ANZEIGE WAEHREND DES UMRECHNENS (emm1226). Nutzer
            # 03.12.2026, zweimal mit Bildschirmfoto: der Haken stand schon
            # um, die Zahlen im Fenster waren noch die alten - das Umrechnen
            # dauert bei seinem Plan 7 bis 13 Sekunden, und in der Zeit sah
            # das Fenster aus wie fertig. Das Overlay wird SOFORT gemalt
            # (`repaint`, ohne die Ereignisschleife zu drehen) und verschwindet
            # erst, wenn die neuen Zahlen stehen.
            try:
                _dlg_overlay_show(_txt("Recalculating with the new hub "
                                       "selection \u2026"))
                dlg._calc_overlay.repaint()
            except Exception as _e1226:
                self._log_exception("Multi-Hub: overlay", str(_e1226))
            try:
                rebuild()                  # Statuszeile folgt im rebuild
                self._hub_wahl_sichern()            # emm1131
                self._sh_nach_multihub()            # emm1645
            finally:
                try:
                    _dlg_overlay_hide()
                except Exception:
                    pass
        mh_an_cb.clicked.connect(_mh_an_toggle)
        _mh_enable()
        _mh_karte_nachziehen()

        # SCAN BEIM OEFFNEN (emm1203): ein gespeicherter Plan mit Kauf-Hubs
        # holt seine Orderbuecher selbst - derselbe Weg wie der Knopf, nach
        # dem ersten Aufbau (der Scan braucht die Item-Liste des Plans).
        def _mh_auto1203():
            from .mw_helpers import mh_auto_scan_noetig
            try:
                if getattr(self, "_bd_dialog", None) is not dlg:
                    return False
                if not mh_auto_scan_noetig(
                        getattr(self, "_bd_open_plan_id", None),
                        self._bd_buy_hub_locs(),
                        getattr(self, "_bd_mh_stand", None)):
                    return False
                _mh_scan()
                return True
            except RuntimeError:
                return False              # Fenster inzwischen geschlossen
        self._bd_mh_auto_scan = _mh_auto1203            # fuer die b-Suite
        QTimer.singleShot(0, lambda: _mh_auto1203())
        self._bd_mh_an_cb = mh_an_cb
        self._bd_mh_scan_btn = _mh_scan_btn
        self._bd_mh_status_lbl = _mh_status
        self._bd_mh_blink = _mh_blink              # fuer Tests (b726)
        self._bd_mh_blink_setzen = _mh_blink_setzen
        self._bd_mh_lade = _mh_lade                # fuer Tests (b727)
        self._bd_mh_lade_zeigen = _mh_lade_zeigen
        self._bd_mh_seite_a = _mh_seite_a          # fuer Tests (b733)
        self._bd_karte_kaufhubs = self._collapsible(
            _txt("Multi-Hub"),
            _mh_panel,
            # STANDARD AUSGEKLAPPT (Nutzer 25.10.2026: "multi Hub Reiter
            # bitte als stnadard ausgeklappt haben") - der Schalter oben
            # zeigt den Zustand, die Karte versteckt ihn nicht.
            expanded=True,
            tip=_txt("Buy this plan's materials from up to three hubs: scan "
                     "both order books, then each material comes "
                     "depth-aware from the cheaper source (including that "
                     "hub's own freight). Empty = buy everything at the "
                     "scanned hub, as before."))
        pp_side_v.addWidget(self._bd_karte_kaufhubs)
        pp_side_v.addWidget(self._collapsible(
            _txt("Paste stock"), pp_inner, expanded=False,
            header_attr="_bd_paste_hdr",
            tip=_txt("Paste here if ESI is not fast enough.")))
        pp_side_v.addStretch(1)

        def _pp_zeigen(panel_da):
            """Hinweis ODER Panel; mit Panel bekommt die Klappe die Hoehe."""
            pp_hint.setVisible(not panel_da)
            paste_panel.setVisible(panel_da)
            pp_side_v.setStretch(0, 1 if panel_da else 0)
            pp_side_v.setStretch(1, 0 if panel_da else 1)

        def _pp_klappe(offen):
            if offen:
                _pp_zeigen(False)       # jedes Aufklappen: erst der Hinweis
        self._bd_paste_hdr.toggled.connect(_pp_klappe)
        pp_weiter_btn.clicked.connect(lambda _c=False: _pp_zeigen(True))
        self._bd_paste_hint = pp_hint            # b-Suite
        self._bd_paste_weiter = pp_weiter_btn    # b-Suite
        self._bd_paste_panel = paste_panel       # b-Suite
        mat_split.addWidget(pp_side)
        mat_split.setStretchFactor(0, 1)
        mat_split.setStretchFactor(1, 0)
        # Nutzer: das Panel darf gr\u00f6\u00dfer sein - in der Tabelle stand rechts
        # ohnehin viel Leerraum, seit zwei Spalten ausgeblendet sind.
        mat_split.setSizes([640, 480])
        mat_tab_v.addWidget(mat_split, 1)
        self._bd_mat_tab_tbl = mat_tab_tbl
        self._bd_mat_tab_status = mat_tab_status
        # Referenz merken: der Info-Text muss sich ändern, sobald der Plan
        # eingefroren ist - dann steht in der "ESI"-Spalte nicht mehr der
        # rohe ESI-Wert (s. _fill_material_tab).
        self._bd_mat_tab_info = mat_tab_info
        tab_icon_at(_tabs, 2, mat_tab_w, _txt("Materials"), "package")   # hinter Blueprints

        # ---- \U0001F9EA Invention-Tab: Datacores/Decryptor pro T2-Item, mit
        # live nachgerechneter Erfolgschance/Runs/ME/TE, plus Gesamtbedarf für
        # die aktuelle Bauplan-Menge. ------------------------------------------
        inv_tab_w = QWidget(); inv_tab_v = QVBoxLayout(inv_tab_w)
        # Gleiche Raender und Abstaende wie Materialien/Blueprints/Runplaner
        # (Nutzer: "Rezept-Struktur ist das Ausgangslayout"). Spacing 8 statt 6
        # war der einzige Ausreisser.
        inv_tab_v.setContentsMargins(4, 0, 4, 4); inv_tab_v.setSpacing(6)
        # Nutzer-Linie "mehr per Mouseover": vorher standen hier 314 Zeichen
        # Dauertext, die man einmal liest und danach jedes Mal ueberspringt.
        # Die kurze Zeile sagt, WAS der Tab tut; das WIE steht im Tooltip.
        # Auch diese Zeile weg (Nutzer): der Tab heisst "Invention", die
        # Karten zeigen Datacores, Decryptor und Kosten - der Satz wiederholte
        # nur die Ueberschrift. Das Label bleibt als TOOLTIP-Traeger fuer die
        # Erwartungswert-Warnung, die keine Erklaerung, sondern eine Einordnung
        # der Zahlen ist.
        inv_tab_info = QLabel("")
        inv_tab_info.setObjectName("Muted"); inv_tab_info.setWordWrap(True)
        inv_tab_info.setVisible(False)
        inv_tab_info.setToolTip(_txt(
            "Per T2 item created through invention: datacores "
              "(fixed, from the blueprint recipe) plus a decryptor "
              "(selectable).\nSuccess chance, runs, ME and TE change "
              "live with the choice.\n\nThe total costs below are "
              "EXPECTED VALUES – in a single session you may need "
              "considerably more attempts if you are unlucky."))
        inv_tab_v.addWidget(inv_tab_info)
        inv_scroll = QScrollArea(); inv_scroll.setWidgetResizable(True)
        inv_scroll.setFrameShape(QFrame.NoFrame)
        inv_inner = QWidget(); inv_cards_v = QVBoxLayout(inv_inner)
        # MEHR ABSTAND ZWISCHEN DEN KARTEN (emm1483, Nutzer 18.12.2026:
        # "bisschen mehr Abstand zwischen den Karten wie Imicus und Maulus
        # ... es ist nicht ganz klar"): bei 6 px sah die naechste Blaupause
        # aus wie ein weiterer Kasten derselben.
        inv_cards_v.setContentsMargins(0, 0, 0, 0)
        inv_cards_v.setSpacing(self.INV_KARTEN_ABSTAND)
        # Der Stretch wird beim Fuellen ohnehin neu gesetzt (s.
        # _fill_invention_tab) - hier nur, damit die Spalte auch VOR dem
        # ersten Fuellen oben ausgerichtet ist.
        inv_cards_v.addStretch()
        inv_scroll.setWidget(inv_inner)
        # GLEICHE INHALTSBREITE WIE DIE ANDEREN TABS (Nutzer: "jeder Tab soll
        # optisch gleich aussehen"). Rezept-Struktur, Blueprints und Runplaner
        # haben links den Inhalt und rechts eine 380px-Seitenleiste; der
        # Invention-Tab zog sich als einziger ueber die volle Fensterbreite,
        # wodurch die Karten auf breiten Monitoren auseinandergerissen wurden.
        # ECHTE SEITENLEISTE statt Platzhalter (Nutzer: "das gehoert doch
        # rechts ran, genau wie bei den anderen Tabs, in gelber Farbe,
        # dieselbe Groesse"). Der leere 380px-Block war nur ein Abstandhalter -
        # die Bedienelemente (Struktur, Skill-Charakter, Zuruecksetzen) lagen
        # weiterhin quer ueber der Kartenspalte. Jetzt liegen sie dort, wo in
        # jedem anderen Tab die Einstellungen liegen.
        _inv_row = QHBoxLayout()
        _inv_row.setContentsMargins(0, 0, 0, 0); _inv_row.setSpacing(8)
        _inv_row.addWidget(inv_scroll, 1)
        _inv_side = QWidget(); _inv_side.setFixedWidth(380)
        _inv_side_v = QVBoxLayout(_inv_side)
        _inv_side_v.setContentsMargins(0, 0, 0, 0); _inv_side_v.setSpacing(8)
        _inv_side_box = QWidget()
        self._bd_inv_side_v = QVBoxLayout(_inv_side_box)
        self._bd_inv_side_v.setContentsMargins(0, 0, 0, 0)
        self._bd_inv_side_v.setSpacing(6)
        # "BUY OR NOT?" GANZ OBEN, STANDARD OFFEN (Nutzer 26.09.2026: "Buy
        # Datacores und Buy Decryptors nimm das rechts in die Sidebar mit neuer
        # Kategorie 'Buy or not?' (standard ausgeklappt), ganz oben als erste
        # Position ueber Invention Settings"). Die zwei Haken sind globale
        # Einstellungen - einmal je Fenster, nicht je Karte.
        _inv_side_v.addWidget(self._collapsible(
            _txt("Buy or not?"), self._build_invention_purchase_panel(),
            expanded=True,
            tip=_txt("Whether the datacores and decryptors worked out in the "
                     "Invention tab go into the shopping list.")))
        # "BEST DECRYPTOR FOR ALL BLUEPRINTS" (Nutzer, gleiche Nachricht:
        # "damit man nicht jeden Blueprint separat ansteuern muss").
        # EIN AMBER-DROPDOWN STATT VIER KNOEPFEN (emm1060, Nutzer 27.11.2026:
        # "mache autodecryptoren als Amber Dropdown bitte sonst hats zu viele
        # Buttons, most profit an erster stelle"). ERSETZT die vier Knoepfe aus
        # emm988/emm1041 - dieselben vier Ziele, derselbe Weg
        # (`_inv_alle_besten(ziel)`), dieselben Erklaerungen je Eintrag.
        # Kein Eintrag ist vorgewaehlt (Platzhalter): eine Auswahl LOEST AUS
        # und springt danach zurueck - sonst saehe "most profit" aus wie ein
        # eingestellter Zustand.
        from PySide6.QtGui import QPalette as _QPal1060
        _auto_cb = QComboBox()
        for _z1060, _t1060, _i1060, _tip1060 in (
                ("profit", _txt("Auto-Decryptor: most profit"), "trophy", _txt(
                    "Picks the best decryptor for every blueprint in this tab, one after "
                    "the other: the lowest expected total cost for the current quantity. "
                    "Cards with \u201eOwn T2 BPC\u201c are left out.")),
                ("runs", _txt("Auto-Decryptor: fewest build slots"), "blueprint", _txt(
                    "Picks for every blueprint the decryptor that needs the FEWEST T2 copies for your quantity \u2013 fewer jobs to restart. Usually that is the one with the most runs per copy; where several need the same number of copies, the cheapest of them wins (no expensive decryptor where it saves no job). Usually costs more: such decryptors lower the success chance, so more invention attempts are needed. Cards with \u201eOwn T2 BPC\u201c are left out.")),
                ("zeit", _txt("Auto-Decryptor: fastest build"), "clock", _txt(
                    "Measures instead of guessing: sets the four decryptor "
                    "settings one after the other (best time efficiency, most "
                    "runs, highest chance, most profit), reads the real build "
                    "time of the plan each time \u2013 copying and invention "
                    "included \u2013 and keeps the fastest. Never slower than "
                    "what was set. Takes a moment on large plans. Cards with "
                    "\u201eOwn T2 BPC\u201c are left out.")),
                ("chance", _txt("Auto-Decryptor: highest success chance"), "target", _txt(
                    "Picks for every blueprint the decryptor with the HIGHEST SUCCESS "
                    "CHANCE per invention attempt \u2013 the fewest attempts and "
                    "datacores. Not necessarily the cheapest. Cards with \u201eOwn T2 "
                    "BPC\u201c are left out."))):
            _auto_cb.addItem(icons.icon(_i1060), _t1060, _z1060)
            _auto_cb.setItemData(_auto_cb.count() - 1, _tip1060, Qt.ToolTipRole)
        _auto_cb.setPlaceholderText(_txt("Auto-Decryptor \u2026"))
        _auto_cb.setCurrentIndex(-1)
        _auto_cb.setMinimumHeight(34)
        _auto_cb.setToolTip(_txt(
            "Pick a goal \u2013 the decryptor of every blueprint in this tab is "
            "set at once and the invention jobs are distributed. Cards with "
            "\u201eOwn T2 BPC\u201c are left out."))
        _auto_cb.setStyleSheet(
            f"QComboBox{{border:1.5px solid {theme.AMBER}; "
            f"border-radius:{theme.RAD}; padding:6px 34px 6px 12px; "
            f"color:{theme.AMBER}; font-weight:700; font-size:15px;}}")
        _pal1060 = _auto_cb.palette()
        _pal1060.setColor(_QPal1060.PlaceholderText, QColor(theme.AMBER))
        _auto_cb.setPalette(_pal1060)
        from .mw_basis import ohne_mausrad as _om1060
        _om1060(_auto_cb)
        _auto_cb.activated.connect(lambda _ix: self._inv_auto_dec_waehlen(_ix))
        self._bd_inv_alle_btn = _auto_cb            # b-Suite (alter Name)
        from .mw_basis import listen_tipps as _lt1062b
        _lt1062b(_auto_cb)
        from .mw_basis import dropdown_pfeil as _dp1071b
        _dp1071b(_auto_cb, theme.AMBER)             # als Dropdown erkennbar
        self._bd_inv_auto_cb = _auto_cb
        self._auto_wahl_zeigen()                    # gemerkte Auswahl (emm1065)
        _inv_side_v.addWidget(_auto_cb)
        # VERGLEICHEN STATT RATEN (emm1517): was bedeutet jede Einstellung an
        # DIESEM Plan - Gewinn, Bauzeit, T2-Jobs, Invention-Versuche.
        _verg1517 = QPushButton(" " + _txt("Compare decryptor settings"))
        _verg1517.setIcon(icons.icon("search"))
        _verg1517.setMinimumHeight(34)
        _verg1517.setCursor(Qt.PointingHandCursor)
        _verg1517.setToolTip(_txt("Sets the four decryptor settings one after the other, reads profit, build time, T2 jobs and invention attempts of this plan each time and shows them side by side. Nothing stays changed until you pick a row. Takes a moment on large plans. Cards with \u201eOwn T2 BPC\u201c are left out."))
        _verg1517.clicked.connect(lambda: self._inv_vergleich_zeigen())
        self._bd_inv_vergleich_btn = _verg1517
        _inv_side_v.addWidget(_verg1517)
        # Checkliste (emm1047) laesst "die ganze Gruppe" blinken - jetzt das
        # eine Dropdown.
        self._bd_inv_ziel_btns = {"auswahl": _auto_cb}
        # AUTO-VERTEILEN (emm1055, Nutzer 27.11.2026: "einen Knopf im
        # invention tab um die kopien sinnvoll zu verteilen"): stellt alle
        # Regler "Invention jobs at once" auf einmal.
        _auto_vert = QPushButton(_txt("Auto-distribute invention jobs"))
        _auto_vert.setIcon(icons.icon("flask"))
        _auto_vert.setMinimumHeight(34)
        _auto_vert.setStyleSheet(theme.amber_rahmen_knopf())
        _auto_vert.setToolTip(_txt(
            "Sets the slider \u201eInvention jobs at once\u201c of every "
            "blueprint: the science slots of your characters are shared out, "
            "the longest invention gets the most parallel jobs, so everything "
            "is done as early as possible. Only characters with the Inv tick "
            "in the Run planner count \u2013 tick Inv and Copy there first. "
            "Changes no quantities and no costs."))
        _auto_vert.clicked.connect(lambda: self._inv_auto_verteilen())
        self._bd_inv_auto_btn = _auto_vert          # b-Suite
        _inv_side_v.addWidget(_auto_vert)
        # LINKSBUENDIG (emm1056, Nutzer 27.11.2026: "jetzt sind sie alle
        # mittig und es sieht unsauber aus - mach so dass alle an der selben
        # Stelle beginnen mit Text"): Symbol und Text aller Auto-Knoepfe
        # beginnen an derselben Stelle.
        # (seit emm1060 gibt es nur noch EINEN Knopf - die vier
        # Auto-Decryptoren sind ein Dropdown, das ohnehin links beginnt.)
        for _b1056 in (_auto_vert,):
            _b1056.setStyleSheet(theme.amber_rahmen_knopf()
                                 + "QPushButton{text-align:left;}")
        # (emm1361) LISTE "T2 COPIES NEEDED": wie viele T2-Kopien der Plan
        # am Ende braucht - damit der Ueberschuss gleich aus dem Hangar
        # kann (Nutzer 11.12.2026).
        _t2_btn = QPushButton(_txt("T2 copies needed"))
        _t2_btn.setIcon(icons.icon("blueprint"))
        # (emm1361, Nachtrag: Nutzer-Bild 11.12.2026 "der button ... kann
        # unter success chance, und nicht amber fett. Der button ist nicht
        # so wichtig") - schlichter Knopf, ganz unten in der Seitenleiste.
        _t2_btn.setToolTip(_txt(
            "Lists every T2 blueprint copy this plan needs at the end: how many copies and runs, what you own and what is surplus."))
        _t2_btn.clicked.connect(lambda: self._t2_kopien_fenster())
        self._bd_t2_kopien_btn = _t2_btn            # b-Suite
        # (emm1519, Nutzer 21.12.2026: "genau dasselbe haette ich gerne
        # unten dran T1 Copys Needed und T1 Originals needed ... damit ich
        # im hangar manuell vergleichen kann ob ich wirklich alles habe und
        # starten kann") - zwei weitere schlichte Knoepfe darunter.
        _t1k_btn = QPushButton(_txt("T1 copies needed"))
        _t1k_btn.setIcon(icons.icon("blueprint"))
        _t1k_btn.setToolTip(_txt(
            "Lists every T1 blueprint copy this plan makes for invention: how many copies, runs per copy and runs in total, and what you own."))
        _t1k_btn.clicked.connect(lambda: self._t1_listen_fenster("copies"))
        _t1o_btn = QPushButton(_txt("T1 originals needed"))
        _t1o_btn.setIcon(icons.icon("blueprint"))
        _t1o_btn.setToolTip(_txt(
            "Lists every T1 original this plan copies from: copy jobs, copies and runs in total, and whether you own it."))
        _t1o_btn.clicked.connect(lambda: self._t1_listen_fenster("originals"))
        self._bd_t1_listen_btns = (_t1k_btn, _t1o_btn)      # b-Suite
        # ZUSATZKOPIEN FUER DEN BAU (emm1123) - s. mw_helpers
        # `zusatzkopien_vorschlag`. Vorgabe AUS.
        _zk_cb = QCheckBox(_txt("Extra T1 copies for building"))
        _zk_cb.setChecked(bool(self.settings.get("bau_t1_zusatzkopien")))
        _zk_cb.setToolTip(_txt(
            "Makes extra copies of the T1 blueprint, so the T1 hull is "
            "built on several slots at once. Only when it shortens "
            "the plan."))
        _zk_cb.toggled.connect(lambda _on: self._zusatz_schalten(_on))
        self._bd_zusatz_cb = _zk_cb                 # b-Suite
        _inv_side_v.addWidget(_zk_cb)
        _zk_lbl = QLabel("")
        _zk_lbl.setWordWrap(True)
        _zk_lbl.setStyleSheet(f"color:{theme.MUTED};")
        self._bd_zusatz_lbl = _zk_lbl
        _inv_side_v.addWidget(_zk_lbl)
        _zk_lbl.hide()
        _alle_lbl = QLabel("")
        _alle_lbl.setWordWrap(True)
        _alle_lbl.setStyleSheet(f"color:{theme.GREEN};")
        self._bd_inv_alle_lbl = _alle_lbl
        _inv_side_v.addWidget(_alle_lbl)
        _alle_lbl.hide()
        _inv_side_v.addWidget(self._collapsible(
            # Standard ZU (Nutzer): die Seitenleiste soll nicht dauerhaft
            # Platz kosten - man stellt Struktur, Sicherheit und Charakter
            # einmal ein und sieht danach lieber den Invention-Tab selbst.
            # "Erfolgschance" (emm1041, Nutzer 26.11.2026: "ich will das er
            # Erfolgschance heisst"; ersetzt "Planned certainty" aus emm1035).
            _txt("Success chance"), _inv_side_box, expanded=False,
            tip=_txt("Structure for the invention and the character whose skills "
                     "go into the success chance.")))
        _inv_side_v.addWidget(_t2_btn)              # emm1361: unter "Success chance"
        _inv_side_v.addWidget(_t1k_btn)             # emm1519
        _inv_side_v.addWidget(_t1o_btn)
        _inv_side_v.addStretch()
        _inv_row.addWidget(_inv_side)
        _inv_row_w = QWidget(); _inv_row_w.setLayout(_inv_row)
        inv_tab_v.addWidget(_inv_row_w, 1)
        # Auch der Erklaertext oben bricht jetzt in der Inhaltsspalte um,
        # statt sich als einzelne Zeile ueber den ganzen Bildschirm zu ziehen.
        inv_tab_info.setMaximumWidth(1200)
        self._bd_inv_cards_v = inv_cards_v
        self._bd_decryptor_map = getattr(self, "_bd_decryptor_map", {}) or {}
        self._bd_relic_map = getattr(self, "_bd_relic_map", {}) or {}   # emm826
        tab_icon_at(_tabs, 1, inv_tab_w, "Invention", "flask")

        # ZIELREIHENFOLGE (Nutzer): zuerst das, was man beim Bauen wirklich
        # braucht - Materialien (was kaufe ich?), Invention, Runplaner. Die
        # Nachschlage-Tabs Blueprints und Rezept-Struktur wandern nach hinten.
        # Deklarativ statt \u00fcber insertTab-Indizes: die verschieben sich, sobald
        # irgendwo ein Tab dazukommt, und dann stimmt die Reihenfolge still
        # nicht mehr.
        # REZEPT-STRUKTUR ZUERST (Nutzer): dort trifft man die Entscheidungen
        # (bauen/kaufen, Blacklist per Rechtsklick, Kategorien) - die
        # Materialliste ist das ERGEBNIS davon, nicht der Einstieg.
        # RUNPLANER GANZ NACH RECHTS (Nutzer): er ist der letzte Schritt -
        # erst entscheiden (Rezept-Struktur), dann einkaufen (Materialien),
        # dann erfinden, dann nachschlagen (Blueprints), und zuletzt die
        # Jobs verteilen.
        # Sitzung 17: UEBERSETZTE Titel suchen - mit "Materialien"/"Runplaner"
        # fand die Suche auf Englisch nichts (Reihenfolge stimmte nur zufaellig).
        for _pos, _key in enumerate((_txt("Recipe structure"), _txt("Materials"),
                                     "Invention", "Blueprints", _txt("Run planner"))):
            for _i in range(_tabs.count()):
                if _key in _tabs.tabText(_i):
                    if _i != _pos:
                        _tabs.tabBar().moveTab(_i, _pos)
                    break
        # Startet auf Materialien: die h\u00e4ufigste Frage ist "was muss ich
        # kaufen?", nicht "wie sieht die Rezept-Kette aus".
        _tabs.setCurrentIndex(0)
        if _is_reaction_product or not _is_invented:
            # KEIN INVENTION-TAB, wenn nichts erfunden wird: Reaktionen nicht,
            # T1 nicht. Bei T1 stehen ME/TE stattdessen oben neben der Menge
            # (s. _me_te_in_header) - sonst waere mit dem Tab auch das einzige
            # Eingabefeld verschwunden.
            # NACH dem Sortieren entfernen, nicht davor: die Reihenfolge oben
            # sucht per Namen, ein fehlender Tab wuerde sie sonst still
            # verschieben. removeTab loescht das Widget NICHT - die
            # bestehende Fuell-Logik in rebuild() greift weiter darauf zu,
            # genau wie beim ebenfalls nicht angezeigten bo_tree.
            for _i in range(_tabs.count() - 1, -1, -1):
                if "Invention" in _tabs.tabText(_i):
                    _tabs.removeTab(_i)
            # Die Kostenzeile "Invention" bliebe dauerhaft auf 0 ISK stehen -
            # eine Zahl, die nur Platz kostet und Fragen aufwirft.
            _inv_cap = _detail_caps.get("Invention (\u00d8)")
            if _inv_cap is not None:
                _inv_cap.setVisible(False)
            _detail_val_lbls["Invention (\u00d8)"].setVisible(False)
        # Rechte Seitenleiste weggefallen - t("Blueprints per stage") und "Andere
        # Blaupausen" sind in den Blueprints-Tab gezogen, alle Haupt-Tabs
        # bekommen jetzt die volle Breite.
        body = QHBoxLayout(); body.setSpacing(10)
        # REIHENFOLGE ZUM SCHLUSS EXPLIZIT SETZEN statt sie aus drei
        # insertTab-Indizes zusammenzuwuerfeln. Die drei Aufrufe stehen an
        # verschiedenen Stellen und laufen NICHT in Quelltext-Reihenfolge -
        # die tatsaechliche Abfolge war dadurch etwas anderes als die
        # Indizes vermuten liessen (im Test aufgefallen: Materialien landete
        # vor Blueprints). Ausserdem faellt der Invention-Tab bei T1 ganz
        # weg, was jede feste Indexrechnung verschiebt.
        # Reihenfolge = Arbeitsablauf des Nutzers: Rezept anschauen ->
        # Invention planen -> Blueprints checken -> Materialien einkaufen ->
        # ingame mit dem Runplaner arbeiten.
        _wunsch = [_txt("Recipe structure"), "Invention", "Blueprints",
                   _txt("Materials"), _txt("Run planner")]
        _ziel = 0
        for _name in _wunsch:
            for _i in range(_tabs.count()):
                if _name in _tabs.tabText(_i):
                    if _i != _ziel:
                        _tabs.tabBar().moveTab(_i, _ziel)
                    _ziel += 1
                    break
        _tabs.setCurrentIndex(0)

        body.addWidget(_tabs, 1)
        v.addLayout(body, 1)

        def fmt(q):
            return (f"{q:,.1f}".replace(",", "'") if q % 1
                    else f"{int(q):,}".replace(",", "'"))

        _TIER_COLORS = theme.TIER_PALETTE

        # Die "bauen vs. kaufen"-Entscheidung kommt aus production_plan (die eine
        # Wahrheit), NICHT aus build_tree. rebuild() füllt dieses Ref mit
        # plan["decision"]; add_node liest daraus. So zeigt die Rezept-Struktur
        # exakt das, was der Runplaner ausführt -- kein Auseinanderdriften mehr.
        plan_dec_ref = {"decision": {}}

        def _decision_of(comp):
            """Entscheidung für ein Item: bevorzugt aus dem Plan (Quelle),
            Fallback auf die vom build_tree gelieferte (falls das Item nicht im
            Plan auftaucht, z. B. bei abgeschnittener Baumtiefe)."""
            pd = plan_dec_ref["decision"]
            return pd.get(comp["type_id"], comp["decision"])

        def add_node(parent, comp, parent_runs, depth=1, eltern_tid=None):
            # comp["qty"] = Material pro RUN des Eltern-Items (durchgehender
            # Float aus build_tree) → × Runs des Eltern-Items = Bedarf für den
            # GESAMTEN Job. Genau HIER, einmal auf die Summe, wird aufgerundet
            # - offizielle CCP-Regel (Material-Efficiency-Research-Artikel):
            # "Material Efficiency calculations are applied to the whole job,
            # not individual runs [...] rounded up to the next significant
            # digit" (Beispiel dort: 14.4 Tritanium für 10 Stück → 15, NICHT
            # 10× einzeln aufgerundet). Vorher stand hier gar keine Rundung
            # (deshalb "174'585.9"-Dezimalstellen in der Anzeige).
            import math as _math
            aq_raw = comp["qty"] * parent_runs
            # JOB-SICHER (Sitzung 13): nicht einmal auf die Summe aller Runs
            # runden, sondern PRO RUN - der Runplaner verteilt die Runs auf
            # mehrere Jobs, und jeder Job rundet in EVE fuer sich auf.
            # Begruendung und Beweis in industry.material_menge; dieselbe
            # Funktion rechnet die Einkaufsliste, damit Baum und Wagen nicht
            # zwei verschiedene Zahlen zeigen.
            aq = (industry.material_menge(comp["qty"], parent_runs, 1.0)
                  if aq_raw > 0 else 0.0)
            # DIE REGEL DES PLANS (emm1202): rundet der Plan je JOB, zeigt
            # der Baum dieselbe Menge - sonst stand hier mehr als auf der
            # Einkaufsliste. Ohne Regel bleibt die Zeile darueber.
            aq = industry.baum_menge(plan_dec_ref.get("regel"), eltern_tid,
                                     comp["type_id"], parent_runs, aq)
            total = comp["unit_cost"] * aq
            dec = _decision_of(comp)          # Entscheidung aus dem Plan (Quelle)
            if dec == "owned":
                # "vorhanden" war irrefuehrend: bei einem Blacklist-Item sah
                # es aus, als waere es weiter Teil des Plans (Nutzer: "die
                # Blacklist funktioniert nicht"). Die RECHNUNG stimmt - das
                # Item wird weder gebaut noch gekauft, und seine Materialien
                # fallen ebenfalls weg -, aber die Zeile sagte das nicht.
                _excl = (getattr(self, "_bd_excluded_ids", None) or set())
                if int(comp["type_id"]) in _excl:
                    act = _txt("Blacklist \u2013 not planned")
                else:
                    act = _txt("on hand")
            elif dec == "build":
                act = _txt("BUILD")
                # "BAUEN \u00b7 0 Runs" las sich, als wuerde gebaut - dabei ist
                # genau NICHTS zu tun (der Bedarf ist bereits gedeckt oder
                # der Elternknoten wird gekauft). Nutzer-Meldung: "trotzdem
                # will der Bauplan sie bauen".
                if aq <= 0:
                    act = _txt("\u2014 nothing to build")
                # AUS DEM BESTAND GEDECKT: der Baum zeigt die ENTSCHEIDUNG
                # (bauen statt kaufen), der Runplaner die tatsaechlichen
                # JOBS. Was der Bestand deckt, wird nicht gebaut - deshalb
                # stand hier "BAUEN", waehrend der Runplaner nichts einplante
                # (Nutzer: "trotzdem will er gewisse Dinge bauen, aber im
                # Runplaner kommen sie nicht vor"). Jetzt sagt es die Zeile.
                # (emm1442) ALLE gebauten Items - auch die teils gekauften.
                _br = getattr(self, "_bd_plan_baut_alle", None)
                if _br is None:
                    _br = getattr(self, "_bd_plan_builds", None)
                _su = getattr(self, "_bd_plan_stock", None) or set()
                _cid = int(comp["type_id"])
                _act_fixed = False
                if aq > 0 and _br is not None and _cid not in _br:
                    act = (_txt("covered from stock")
                           if _cid in _su else _txt("\u2014 not planned"))
                    _act_fixed = True
                # (emm1448) TEILS GEKAUFT, TEILS GEBAUT - AUCH OHNE UNTERBAUM.
                # Nutzer-Bild 14.12.2026: "Inferno XL Torpedo 135'150 BUILD",
                # die Einkaufsliste kauft 9'350. Der Baum entscheidet am
                # Flachpreis "kaufen" und haengt deshalb keinen Unterbaum
                # an; der Zusatz aus emm1441 stand nur im Zweig MIT Unterbaum.
                _tk_o1448 = (getattr(self, "_bd_plan_teilkauf", None)
                             or {}).get(_cid)
                if (aq > 0 and not _act_fixed and _tk_o1448
                        and _tk_o1448[0] > 0 and _tk_o1448[1] > 0
                        and not comp.get("subtree")):
                    act = (_txt("BUILD \u00b7 {n} run") if _tk_o1448[1] == 1
                           else _txt("BUILD \u00b7 {n} runs")).format(
                               n=_tk_o1448[1])
                    act += "  \u00b7  " + _txt(
                        "buy {n} (cheap orders)").format(
                            n=f"{int(_tk_o1448[0]):,}".replace(",", "'"))
                    _act_fixed = True
                elif (aq > 0 and not _act_fixed
                      and not comp.get("subtree")):
                    # (emm1450) GEBAUT, ABER OHNE UNTERBAUM (der Baum haette
                    # am Flachpreis gekauft): die Runs des PLANS nennen -
                    # vorher stand nur "BUILD" (Nutzer-Bild 15.12.2026:
                    # "da steht 135150 Build, was ist mit dem Rest?").
                    _r1450 = int(((((getattr(self, "_bd_plan_ref", None)
                                     or {}).get("plan") or {})
                                   .get("build_runs") or {}).get(_cid)) or 0)
                    if _r1450 > 0:
                        act = (_txt("BUILD \u00b7 {n} run") if _r1450 == 1
                               else _txt("BUILD \u00b7 {n} runs")).format(
                                   n=_r1450)
                        _act_fixed = True
            else:
                # NETZ GEGEN EIN LUEGENDES ETIKETT (Sitzung 20). Selbst wenn
                # die Baum-Entscheidung einmal veralten sollte, darf "kaufen"
                # nicht ueber einer Zeile stehen, die der Plan gar nicht
                # kauft. Bedingung ist BEIDES - im Bestand verbraucht UND
                # nicht in der Kaufliste -, sonst verschwaende ein echter
                # Zukauf hinter einem beruhigenden Wort.
                _cid_b = int(comp["type_id"])
                _su_b = getattr(self, "_bd_plan_stock", None) or set()
                _by_b = getattr(self, "_bd_plan_buy", None)
                _rp_b = (getattr(self, "_bd_plan_repro", None) or {}).get(_cid_b)
                if aq > 0 and _rp_b and _by_b is not None and _cid_b not in _by_b:
                    # AUS KOMPRIMIERTEM ERZ (1.0.9, Weg B): der Plan kauft das
                    # Erz, nicht das Mineral - die Zeile nennt das Erz.
                    act = _txt("from compressed ore \u267b \u00b7 {ore}").format(
                        ore=", ".join(_rp_b))
                elif aq > 0 and _rp_b and _by_b is not None and _cid_b in _by_b:
                    act = _txt("buy \u00b7 partly from compressed ore \u267b")
                elif (aq > 0 and _cid_b in _su_b and _by_b is not None
                        and _cid_b not in _by_b):
                    act = _txt("covered from stock")
                elif (aq > 0 and _cid_b in _su_b and _by_b is not None
                        and _cid_b in _by_b):
                    # DER MITTLERE FALL (Nutzer, Sitzung 20): der Bestand deckt
                    # einen TEIL, der Rest wird wirklich gekauft. "kaufen"
                    # allein verschweigt den gedeckten Teil - dieselbe zu arme
                    # Sprache, die PI und Mineralien pauschal auf "kaufen"
                    # gesetzt hat.
                    # BEWUSST OHNE MENGEN: die Mengenspalte dieser Zeile zeigt
                    # den STRUKTUR-Bedarf des Rezepts, die Zahlen kaemen aber
                    # aus dem Plan NACH Bestandsabzug. Genau dieser Unterschied
                    # hat bei Fermionic Condensates 1'920 gegen 1'880 ergeben
                    # und wie ein Widerspruch ausgesehen. Die genauen Mengen
                    # stehen im Materialien-Reiter, wo sie EINE Bezugsgroesse
                    # haben.
                    act = _txt("buy \u00b7 partly from stock")
                else:
                    act = _txt("buy")
                    # KEIN REZEPT AUSDRUECKLICH SAGEN (Nutzer-Vorgabe zu
                    # Punkt G): wer nicht bauen KANN, soll das lesen - nicht
                    # stillschweigend auf "kaufen" fallen und raetseln, warum
                    # kein Aufklapp-Pfeil da ist.
                    _rec_b = getattr(self, "_bd_recipes", None)
                    _p2b = getattr(_rec_b, "product_to_bp", None) or {}
                    if not _p2b.get(_cid_b):
                        act = _txt("buy \u00b7 no recipe")
            runs = 0
            if dec == "build" and comp.get("subtree"):
                oq = comp["subtree"].get("output_qty", 1) or 1
                runs = int(-(-aq // oq))                 # ceil → ganze Runs dieses Items
                # NUR wenn oben nichts anderes entschieden wurde. Diese Zeile
                # hat `act` bisher BEDINGUNGSLOS ueberschrieben - deshalb
                # stand auch bei Items, die der Plan gar nicht baut,
                # "BAUEN - N Runs" (und der Runplaner zeigte sie folgerichtig
                # nicht). Der Merker war noetig, weil die Runs-Zahl weiter
                # unten noch gebraucht wird.
                if not locals().get("_act_fixed", False) and aq > 0:
                    act = (_txt("BUILD \u00b7 {n} run") if runs == 1
                           else _txt("BUILD \u00b7 {n} runs")).format(n=runs)
                    # WEG A (1.0.9): gebaut ueber die Unrefined-Formel - die
                    # Zeile nennt sie, sonst passen Runs und Materialien
                    # nicht zur normalen Formel, die man im Kopf hat.
                    # (emm1441) TEILS/TEILS: die Runs des PLANS (nicht
                    # die des ganzen Bedarfs) und der gekaufte Teil.
                    _tk_b = (getattr(self, "_bd_plan_teilkauf", None)
                             or {}).get(int(comp["type_id"]))
                    if _tk_b and _tk_b[0] > 0 and _tk_b[1] > 0:
                        # (emm1442) auch die ZUTATEN darunter gelten den
                        # Runs des Plans, nicht denen des ganzen Bedarfs.
                        runs = int(_tk_b[1])
                        act = (_txt("BUILD \u00b7 {n} run") if _tk_b[1] == 1
                               else _txt("BUILD \u00b7 {n} runs")).format(
                                   n=_tk_b[1])
                        act += "  \u00b7  " + _txt(
                            "buy {n} (cheap orders)").format(
                                n=f"{int(_tk_b[0]):,}".replace(",", "'"))
                    _uw_t = (getattr(self, "_bd_unrefined", None) or {}).get(
                        int(comp["type_id"]))
                    if _uw_t:
                        act += "  \u00b7  " + _txt("via {formula} \u267b").format(
                            formula=names.get(int(_uw_t.get("u") or 0),
                                              f"#{_uw_t.get('u')}"))
            # Transparenz: welcher Struktur-Rig wirkt (kategorie-spezifisch)?
            rmpct = (getattr(self, "_bd_rig_me_map", {}) or {}).get(comp["type_id"], 0)
            # Rig-Bonus wird weiter GERECHNET, nur nicht mehr angezeigt
            # (Nutzer: "logisch ein Muss, aber sehen muss ich es nicht").
            if False and dec == "build" and rmpct:
                act += f"  · Rig \u2212{rmpct:.1f}%"
            it = QTreeWidgetItem([names.get(comp["type_id"], f"#{comp['type_id']}"),
                                  fmt(aq), act, isk(comp["unit_cost"], suffix=False),
                                  isk(total, suffix=False)])
            it.setData(0, Qt.UserRole, comp["type_id"])
            # Item-Bildchen wie in den Tabellen - macht die Gliederung ohne
            # zusaetzliche Spalte lesbar (Nutzer-Wunsch).
            _ic = self._table_icon(comp["type_id"])
            if _ic:
                it.setIcon(0, _ic)
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(0, Qt.Unchecked)
            it.setForeground(0, QColor(_TIER_COLORS[min(depth, len(_TIER_COLORS) - 1)]))
            for cc in (1, 3, 4):
                it.setTextAlignment(cc, Qt.AlignRight | Qt.AlignVCenter)
            it.setForeground(2, QColor(theme.CYAN if dec == "build"
                                       else theme.MUTED))
            parent.addChild(it)
            if comp.get("subtree"):
                if _faul["an"] and comp["subtree"]["components"]:
                    _faul["nr"] += 1
                    _faul["offen"][_faul["nr"]] = (comp, runs, depth)
                    it.setData(0, Qt.UserRole + 69, _faul["nr"])
                    it.setChildIndicatorPolicy(QTreeWidgetItem.ShowIndicator)
                    return
                for c in comp["subtree"]["components"]:
                    add_node(it, c, runs, depth + 1,   # die RUNS dieses Items, nicht seine Stückzahl
                             eltern_tid=comp["type_id"])

        # WAS NOCH NICHT GEBAUT IST (emm1469): Nummer (an der Zeile) ->
        # (Bauteil, Runs, Tiefe). `exp` = Items, die aufgeklappt gehoeren,
        # `esi` = Faerbung "laeuft laut ESI" fuer neu gebaute Zeilen.
        _faul = {"an": False, "nr": 0, "offen": {}, "exp": set(), "esi": None}

        def _kinder_bauen(it):
            """Die Zeilen unter `it` jetzt bauen. -> True, wenn etwas fehlte."""
            _nr = it.data(0, Qt.UserRole + 69)
            _was = _faul["offen"].pop(int(_nr), None) if _nr else None
            if _was is None:
                return False
            _comp, _runs, _tiefe = _was
            _stumm = tw.blockSignals(True)
            try:
                it.setData(0, Qt.UserRole + 69, None)
                it.setChildIndicatorPolicy(
                    QTreeWidgetItem.DontShowIndicatorWhenChildless)
                for c in _comp["subtree"]["components"]:
                    add_node(it, c, _runs, _tiefe + 1,
                             eltern_tid=_comp["type_id"])
                for _i in range(it.childCount()):
                    _k = it.child(_i)
                    if _faul["esi"] is not None:
                        _faul["esi"](_k)
                    _t = _k.data(0, Qt.UserRole)
                    if _t is not None and int(_t) in _faul["exp"]:
                        _kinder_bauen(_k)
                        _k.setExpanded(True)
            finally:
                tw.blockSignals(_stumm)
            return True

        def _baum_alles_bauen():
            """Jede noch fehlende Zeile bauen (Expand all)."""
            def _tief(it):
                _kinder_bauen(it)
                for _i in range(it.childCount()):
                    _tief(it.child(_i))
            for _i in range(tw.topLevelItemCount()):
                _tief(tw.topLevelItem(_i))
        self._bd_baum_alles_bauen = _baum_alles_bauen
        tw.itemExpanded.connect(lambda _it: _kinder_bauen(_it))

        def _baum_zeilen(knoten):
            """Wie viele Zeilen der Baum haette (ohne ihn zu bauen)."""
            n, stapel = 0, list((knoten or {}).get("components") or [])
            while stapel:
                _c = stapel.pop()
                n += 1
                stapel.extend((_c.get("subtree") or {}).get("components") or [])
            return n

        plan_ref = {"plan": res.get("plan")}
        self._bd_plan_ref = plan_ref
        # Transport-Parameter als mutable Ref (Widgets werden erst weiter unten
        # gebaut, aber rebuild() wird schon vorher einmal aufgerufen).
        transport_ref = {"cap": float(self.settings.get("bau_transport_m3", 350000) or 0),
                         "mode": None,     # beide Kostenarten zaehlen immer
                         "rate": float(self.settings.get("bau_transport_rate", 0) or 0),
                         "trip": float(self.settings.get("bau_transport_trip_cost", 0) or 0),
                         "in_decision": bool(self.settings.get(
                             "bau_freight_in_decision", True))}

        from functools import partial as _pa1655
        from .mw_helpers import mit_bestand_merker as _mbm1655

        @_pa1655(_mbm1655, self)              # emm1655: Bestand nur einmal
        def rebuild():
            from ..sprache import t as _txt   # `t` ist hier lokal belegt
            from PySide6.QtWidgets import QTableWidgetItem
            # SANDUHR WAEHREND DER NEUBERECHNUNG (Nutzer: "lieber ein kleines
            # Ladepopup als warten und nicht wissen ob wir freezen").
            # rebuild() rechnet den ganzen Plan neu und laeuft im GUI-Thread,
            # das Fenster steht dabei zwangslaeufig. Die Sanduhr sagt
            # wenigstens ehrlich "ich arbeite" statt "ich haenge".
            # Gesetzt wird sie hier, zurueckgenommen am Ende der Funktion UND
            # in jedem vorzeitigen return - siehe _rb_done().
            from PySide6.QtWidgets import QApplication as _QAcur
            _QAcur.setOverrideCursor(Qt.WaitCursor)
            # WIE OFT UND WIE LANGE? (emm1139) - NUR ZAEHLER UND PROTOKOLL,
            # kein Verhalten. Gemessen am 29.11.2026 ("All 4 Mainfaction
            # Ships"): das Oeffnen dauert 37,9 s, weil diese Funktion nach
            # jedem Hintergrund-Abruf noch einmal ganz laeuft (je ~7 s), und
            # die zwei 5-Minuten-Takte rufen sie danach immer wieder. Bevor
            # daran etwas umgebaut wird, zaehlt sie sich selbst.
            import time as _t1139
            _z1139 = _t1139.monotonic()
            self._bd_rebuild_zaehler = int(
                getattr(self, "_bd_rebuild_zaehler", 0) or 0) + 1
            _n1139 = self._bd_rebuild_zaehler
            self._bd_baum_s = None        # emm1145: Baum-Zeit dieses Laufs
            # WER HAT GERUFEN? (emm1206) - nur Protokoll. Im Lauf vom
            # 03.12.2026 standen nach Auto build plan fuenf gleiche
            # Neuberechnungen im Protokoll, ohne dass man sah, woher.
            try:
                import sys as _sys1206
                _fr1206 = _sys1206._getframe(1)
                while _fr1206.f_code.co_name == "_einmal1655":
                    _fr1206 = _fr1206.f_back        # die Huelle (emm1655)
                _ruf1206 = _fr1206.f_code.co_name
                if _fr1206.f_back is not None:
                    _ruf1206 += " < " + _fr1206.f_back.f_code.co_name
            except Exception:
                _ruf1206 = "?"

            def _rb_done(_v=None):
                _QAcur.restoreOverrideCursor()
                try:
                    _bs1145 = getattr(self, "_bd_baum_s", None)
                    self._log_step("plan rebuild #%d: %.1fs%s by %s"
                                   % (_n1139, _t1139.monotonic() - _z1139,
                                      (" (tree %.1fs)" % _bs1145)
                                      if _bs1145 is not None else "",
                                      _ruf1206))
                except Exception:
                    pass
                return _v
            # T1-ME/TE nachziehen, sobald die Blaupausen da sind (emm453).
            try:
                if _t1_mete_nachziehen():
                    # Plan-Cache folgt den opts von selbst (Fingerabdruck),
                    # der Baum nicht.
                    self._bd_tree_cache = None
            except Exception as _t1e:
                self._log_exception("T1 ME/TE nachziehen", str(_t1e))
            # Charakter-Liste nachziehen: die Skills werden meist erst geholt,
            # WENN der Bauplan schon offen ist.
            _rf = getattr(self, "_bd_refill_sellchar", None)
            if _rf is not None:
                try:
                    _rf()
                except Exception:
                    pass
            qty = qty_spin.value()
            # FRACHTAUFSCHLAG: ist er aktiv, entscheidet der Plan pro Knoten
            # mit dem LANDEPREIS (Hub-Preis + Volumen x ISK/m3) statt dem
            # nackten Hub-Preis - sperriges Material wird dadurch
            # unattraktiver, kompaktes attraktiver. Die Frachtkosten stecken
            # dann in total_cost und duerfen unten NICHT nochmal abgezogen
            # werden (s. _rate_for_estimate).
            _pfn = self._bd_pricemap.get
            # (emm1445) BUY-MODUS: KAUFEN UEBER EIGENE BUY-ORDERS. Nutzer
            # 14.12.2026: "ich haette es gerne so dass man switschen kann
            # und die richtigen Preise und die richtige rechnung sieht
            # jeweils" / "Dann kann man ab dann wirklich entscheiden will
            # ich direkt kaufen oder selber order erstellen". Steht die
            # Pille auf Buy, RECHNET DER GANZE PLAN mit Buy-Order-Preisen
            # (Tick ueber der besten Buy-Order + Broker Fee; wo es keine
            # guenstigere Order gibt, der Sell-Preis) - Entscheidung,
            # Kosten, Reprocessing, Rezept-Baum, alles aus EINER
            # Preisfunktion. Keine Markttiefe (eigene Order = ein Preis).
            # Nicht beim eingefrorenen Plan (der Schnappschuss gilt) und
            # nicht mit Kauf-Hubs (deren Mischpreis hat eine eigene
            # Sell/Buy-Wahl je Hub) - dort faellt die Pille auf Sell.
            _buy_modus1445 = False
            _bop1445 = None
            self._bd_opts.pop("_bo_fp", None)
            _mh_an1445 = False
            try:
                _mh_an1445 = bool(self._bd_buy_hub_locs()
                                  and self._bd_multihub_books())
            except Exception:
                _mh_an1445 = False
            self._bd_buy_mh_sperre = _mh_an1445
            if _mh_an1445 and not (getattr(self, "_bd_frozen", None)
                                   or {}).get("plan_snapshot"):
                self._bd_buy_ansicht = False
            if (getattr(self, "_bd_buy_ansicht", False) and not _mh_an1445
                    and not (getattr(self, "_bd_frozen", None)
                             or {}).get("plan_snapshot")):
                try:
                    from .mw_helpers import BuyOrderPreis as _BOP1445
                    _bm1445, _brk1445, _q1445 = self._bd_buy_order_daten()
                    _bop1445 = _BOP1445(_bm1445, self._bd_pricemap.get,
                                        _brk1445, self._overbid_price)
                    _pfn = _bop1445
                    # In den Fingerabdruck des Plans (die Preisfunktion
                    # selbst steht dort nicht).
                    self._bd_opts["_bo_fp"] = _bop1445.stand()
                    _buy_modus1445 = True
                except Exception as _e1445:
                    # NICHT STILL auf Sell rechnen und Buy anzeigen: die
                    # Pille faellt sichtbar zurueck.
                    self._log_exception("Build plan: buy order mode",
                                        str(_e1445))
                    self._bd_buy_ansicht = False
                    _pfn = self._bd_pricemap.get
                    self._bd_opts.pop("_bo_fp", None)
            # (emm1446) FUER ALLE LESER NEBEN rebuild(): ist der Buy-Modus
            # aktiv, und mit welcher Roh-Preisfunktion (`_bd_kauf_pfn`,
            # `_bd_ladder_ctx`).
            self._bd_buy_modus_aktiv = bool(_buy_modus1445)
            self._bd_kauf_pfn_aktiv = _bop1445 if _buy_modus1445 else None
            _fr_rate = (float(transport_ref.get("rate", 0) or 0)
                        if transport_ref.get("in_decision") else 0.0)
            # (emm1465) EINGEFROREN GILT DIE FRACHT VON DAMALS. Der
            # Schnappschuss traegt den Frachtaufschlag im Materialpreis,
            # merkte sich aber nicht, ob und mit welchem Satz. GEMESSEN:
            # Schalter danach aus -> Fracht doppelt (1'000 zu viel);
            # ohne Satz eingefroren, Satz danach gesetzt -> gar keine.
            # Jetzt: steckte sie im Preis, bleibt sie genau dort; steckte sie
            # nicht darin, wird der heutige Satz normal abgezogen. Plaene
            # von vorher (ohne die Felder) rechnen wie bisher.
            _fr_dec = bool(transport_ref.get("in_decision"))
            _fz1465 = getattr(self, "_bd_frozen", None)
            if isinstance(_fz1465, dict) and "fracht_satz" in _fz1465:
                _fr_rate = float(_fz1465.get("fracht_satz") or 0)
                _fr_dec = bool(_fz1465.get("fracht_im_preis"))
            self._bd_fracht_stand = (_fr_rate, _fr_dec)
            self._bd_fracht_frost()
            if _fr_rate > 0:
                try:
                    _fvols, _ = self._item_volumes_with_esi_fix(
                        list(self._bd_pricemap.keys()))
                    _pfn = industry.freight_adjusted_price_fn(
                        _pfn, _fvols, _fr_rate)
                    # Der Frachtdienst transportiert NUR die Einkaufsliste
                    # (Nutzer-Klarstellung). Material, das schon am Bau-Ort
                    # liegt, wird deshalb OHNE Frachtaufschlag bewertet -
                    # sonst rechnet der Plan Fracht mit, die nie anfaellt.
                    # (emm1446) ... im Buy-Modus zum Buy-Order-Preis OHNE
                    # Fracht - mit dem Sell-Preis hier trug der Bestand
                    # ueber `eff()` den Frachtaufschlag der Buy-Order.
                    self._bd_opts["stock_price_fn"] = self._bd_kauf_pfn()
                except Exception as _fr_err:
                    # NICHT MEHR STILL (Sitzung 14): hier stand
                    # `except Exception:` ohne Meldung. Faellt die
                    # Volumen-Ermittlung aus, wird der Frachtaufschlag
                    # KOMPLETT abgeschaltet - der Plan entscheidet dann wieder
                    # ohne Fracht, waehrend die Frachtkosten in der Anzeige
                    # trotzdem erscheinen (sie werden separat gerechnet).
                    # Der Nutzer sieht also dieselbe Zahl und eine andere
                    # Entscheidung, ohne Hinweis.
                    #
                    # WARUM DAS HIER BESONDERS WIEGT: der Frachtvorteil kann
                    # eine Kauf/Bau-Entscheidung kippen. An echten Daten
                    # gerechnet - 50 Cormorants kaufen sind 250'000 m3, selbst
                    # bauen nur 50'500 m3 (die Mineralien); bei 350 ISK/m3
                    # rund 70 Mio ISK Unterschied. Faellt der Aufschlag
                    # stumm aus, plant das Tool an dieser Ersparnis vorbei.
                    self._log_exception("Frachtaufschlag: Volumen", str(_fr_err))
                    _fr_rate = 0.0
                    self._bd_opts.pop("stock_price_fn", None)
            else:
                # Ohne Aufschlag ist die Kaufpreis-Funktion ohnehin der reine
                # Marktpreis - dann keine Sonderbehandlung (identisches
                # Verhalten wie vorher).
                self._bd_opts.pop("stock_price_fn", None)
            # (emm1449) DER FRACHTSATZ GEHOERT IN DEN MERKER DES PLANS.
            # Befund der Fracht-Durchsicht 15.12.2026, im Fenster
            # nachgestellt: `_plan_fp` (unten) ist `repr(_bd_opts)`, der Satz
            # stand nicht darin - wer ihn im offenen Fenster aenderte, bekam
            # den Plan des ALTEN Satzes aus dem Merker (10 -> 100 ISK/m3:
            # weiter "kaufen" fuer 16'000, frisch geoeffnet "bauen" fuer
            # 20'000). Plan-, Baum- und Teil-Kauf-Merker haengen alle an
            # `_plan_fp`.
            if _fr_rate > 0:
                self._bd_opts["_fr_fp"] = float(_fr_rate)
            else:
                self._bd_opts.pop("_fr_fp", None)
            # MULTI-HUB-EINKAUF (emm722, Teil 2a): sind Kauf-Hubs gewaehlt
            # UND gescannt (Karte "Einkaufs-Hubs", Knopf "Hubs scannen"),
            # legt sich die Misch-Preisfunktion OBEN AUF die bisherige
            # Kette: je Material der guenstigste Einstieg der
            # zusammengelegten Leiter beider Hubs (Vergleich inkl.
            # hub-eigener Fracht, s. industry.multihub_pfn). Items ohne
            # Order an beiden Hubs fallen auf die Basis darunter zurueck -
            # also auf den gescannten Hub, MIT dessen globalem
            # Frachtaufschlag, falls der aktiv ist (deshalb "oben auf" statt
            # "statt": kein Item verliert seine bisherige Bepreisung).
            # Bestand bleibt ohne Fracht bewertet (stock_price_fn), wie
            # beim globalen Aufschlag auch.
            _mh_pfn_args = None        # emm1217: fuer den Mengen-Preis
            _mh_books = self._bd_multihub_books()
            if self._bd_buy_hub_locs() and _mh_books:
                try:
                    _fvols_mh, _ = self._item_volumes_with_esi_fix(
                        list(self._bd_pricemap.keys()))
                except Exception as _mhv_err:
                    self._log_exception("Multi-Hub: Volumen", str(_mhv_err))
                    _fvols_mh = {}
                _mh_fracht = dict(getattr(self, "_bd_buy_hub_fracht", None)
                                  or {})
                _mh_pfn_args = (_pfn, _mh_books, _mh_fracht, _fvols_mh,
                                bool(transport_ref.get("in_decision")))
                _pfn = industry.multihub_pfn(*_mh_pfn_args)
                self._bd_opts["stock_price_fn"] = self._bd_pricemap.get
                # In den Plan-Fingerabdruck (unten) gehoert der Preisstand -
                # sonst ueberlebt der Plan-Cache einen frischen Hub-Scan
                # oder eine geaenderte Hub-Fracht (genau die Fehlerklasse,
                # vor der der Fingerabdruck-Kommentar warnt).
                self._bd_opts["_mh_fp"] = (
                    (getattr(self, "_bd_mh_stand", None) or {}).get("ts"),
                    tuple(sorted(_mh_fracht.items())),
                    # emm733: auch die Sell/Buy-Seitenwahl je Hub -
                    # ein Seiten-Wechsel aendert die gefilterten Buecher.
                    tuple(sorted((getattr(self, "_bd_buy_hub_seite", None)
                                  or {}).items())),
                    # Hub-WAHL gehoert in den Fingerabdruck (emm725): ein
                    # Hub-Wechsel ohne neuen Scan aendert die gefilterten
                    # Buecher - ohne diesen Teil haette der Plan-Cache den
                    # alten Stand ausgeliefert.
                    tuple(sorted(str(_k) for _k in _mh_books)))
            else:
                self._bd_opts.pop("_mh_fp", None)
            # PLAN NUR NEU RECHNEN, WENN SICH DIE EINGABE GEAENDERT HAT.
            # production_plan laeuft ueber den ganzen Rezeptbaum und ist der
            # teuerste Teil von rebuild() - im GUI-Thread also der Grund fuer
            # das Stocken. Aenderungen, die den PLAN nicht beruehren (z.B.
            # Zusatzkosten: reine Gewinn-Rechnung), bekommen so den
            # zwischengespeicherten Plan.
            # FINGERABDRUCK statt "hat sich irgendwas geaendert?": er umfasst
            # ALLES, was in den Plan einfliesst. Kommt eine neue Option dazu,
            # gehoert sie hier hinein - sonst rechnet der Dialog mit einem
            # veralteten Plan weiter, und das ist der Fehler, der hier schon
            # zweimal Zeit gekostet hat (s. _depth_fingerprint).
            # REPROCESSING WEG A: die Rezept-Kopie jedes Mal neu aus den
            # Basis-Rezepten ableiten (Schalter, Struktur, Skills oder
            # Fracht koennen sich seit dem Oeffnen geaendert haben) - MIT
            # derselben Preisfunktion wie der Plan, Gutschrift zum reinen
            # Hub-Preis. Eingefroren: die Wahl kommt aus dem Schnappschuss,
            # damit Runs und Stueck je Run zu den eingefrorenen Zahlen passen.
            # (emm1649) ME/TE der eigenen Blaupausen - sie kommen oft erst
            # NACH dem Oeffnen von ESI. Vor allem anderen, was `opts` liest.
            try:
                self._bd_me_nachziehen()
            except Exception as _me1649:
                self._log_exception("Plan ME: own blueprints", str(_me1649))
            _fz_fuer_uo = self._frozen_snapshot_plan()
            _rec_basis = getattr(self, "_bd_recipes_basis", None) or self._bd_recipes
            # BUENDEL: DIE MENGEN DER ENDEN KOMMEN AUS DEM ZUSTAND, NICHT AUS
            # DEM OEFFNEN (Nutzer-Befund 26.09.2026: "warum hat die Prowler, von
            # der ich 10 Stk bauen will, gleich viel wie die Sacrilege, von der
            # ich nur 1 bauen will?"). Nachgestellt (b85): Menge in der
            # Endprodukte-Karte 10 -> 25, `_bd_buendel_enden` sagte 25, der
            # Plan rechnete weiter mit 10 - die Rezept-Kopie mit den Bündel-
            # Mengen entstand nur beim Oeffnen (`_bd_recipes_basis`). Folge:
            # Einkaufsliste, Invention-Versuche, Runplaner fuer die ALTE Menge,
            # also ZU WENIG (Regel 3). Jetzt jedes Mal neu aus dem Zustand.
            # `buendel_rezepte` ueberschreibt die Buendel-Eintraege der Kopie.
            if int(type_id) == industry.BUENDEL_ID and getattr(self, "_bd_buendel_enden", None):
                _rec_basis = industry.buendel_rezepte(_rec_basis, self._bd_buendel_enden)
                self._bd_recipes_basis = _rec_basis
            _uw_vorher = set((getattr(self, "_bd_unrefined", None) or {}).keys())
            self._bd_recipes, _uw = self._unrefined_overlay(
                type_id, _rec_basis, _pfn, self._bd_opts,
                kredit_pfn=self._bd_kauf_pfn(),
                fest=((_fz_fuer_uo or {}).get("unrefined") or {})
                if _fz_fuer_uo is not None else None)
            if set(_uw.keys()) != _uw_vorher:
                self._bd_reaction_stages = None     # Stufen-Karte haengt an den Rezepten
                self._bd_plan_cache = None
                self._bd_tree_cache = None
            if _uw:
                try:
                    _u_ids = set()
                    for _uk in _uw.values():
                        _u_ids.add(int(_uk["u"]))
                        _u_ids |= {int(_m) for _m, _q in _uk["mats"]}
                        _u_ids |= {int(_m) for _m in (_uk.get("zurueck_je_run") or {})}
                    _u_fehlt = [_i for _i in _u_ids if _i not in names]
                    if _u_fehlt:
                        names.update(esi.resolve_names(_u_fehlt))
                    # _bd_groups setzt open_build_detail; wird der Detail-
                    # Aufbau frueher erreicht (b-Suite, gespeicherter Plan),
                    # fehlt das Attribut - dann leer anlegen statt Ausnahme
                    # ("'MainWindow' object has no attribute '_bd_groups'",
                    # fehler.log 18.09.2026, sechsmal je Prueflauf).
                    _gm_u = getattr(self, "_bd_groups", None)
                    if _gm_u is None:
                        _gm_u = self._bd_groups = {}
                    _g_fehlt = [_i for _i in _u_ids if _i not in _gm_u]
                    if _g_fehlt:
                        _gm_u.update(industry.group_names(_g_fehlt))
                except Exception as _un:
                    self._log_exception("Reprocessing: Unrefined-Namen", str(_un))
            # emm635 (Nutzer: "sobald etwas in der Bauschleife ist, sollte es
            # als Bestand zaehlen"): laufende ESI-Jobs DIESES Plans sollen
            # fuer die Bauen-oder-Kaufen-Entscheidung wie schon verbauter
            # eigener Bestand zaehlen - sonst kann ein kurzfristig knapper
            # Rohstoff mitten im Bau die fertige Komponente auf die
            # Einkaufsliste zwingen, obwohl der Job laengst laeuft.
            # DIESELBE QUELLE wie `_bd_active_jobs_map` ueberall sonst (Jobs,
            # die ESI DIESEM Plan zuordnet) - keine zweite Ableitung. Muss
            # VOR dem Fingerabdruck stehen (steht in `self._bd_opts`, der
            # Fingerabdruck liest genau den), sonst rechnet rebuild() nach
            # einem neuen Job-Stand mit dem alten, zwischengespeicherten Plan.
            # ABER NICHT AUF UMSTRITTENEN ITEMS BEI UNGEFILTERTER KARTE
            # (emm721): "Jobs, die ESI DIESEM Plan zuordnet" stimmte nur im
            # Einfrier-Zweig - beim frischen/gespeichert-ungefrorenen Plan
            # traegt die Karte ALLE Jobs aller Plaene (emm717). Ein FREMDER
            # Job zwang die Bauen-oder-Kaufen-Entscheidung hier auf "schon
            # in der Bauschleife", obwohl dieser Plan gar nichts gestartet
            # hat. Dieselbe Umstritten-Regel wie in `_fehlbedarf_jetzt`
            # (Regel 9): baut ein anderer offener Plan das Item, zaehlt ein
            # nicht belegbar eigener Job nicht.
            _ja_umst721 = set()
            if not self._jobs_karte_plan_gefiltert():
                _ja_umst721 = self._umstrittene_items(
                    self.settings, getattr(self, "_bd_open_plan_id", None))
            self._bd_opts["job_angefangen"] = {
                int(_t) for _t, _js in
                (getattr(self, "_bd_active_jobs_map", None) or {}).items()
                if _js and int(_t) not in _ja_umst721}
            # MENGENREGEL: JE JOB + RESERVE (emm1189, Nutzer 02.12.2026:
            # "ich haette es gerne immer gerundet"). Bei JEDEM Neuaufbau
            # frisch aus Slots und Blaupausen-Bestand - und VOR dem
            # Fingerabdruck, damit ein geaenderter Slot den Plan neu rechnet.
            _jj1189 = self._je_job_standard(self._bd_recipes)
            if _jj1189:
                self._bd_opts["je_job"] = _jj1189
            else:
                self._bd_opts.pop("je_job", None)
            # (emm1198) BESTAND ALS BEZAHLT - vor dem Fingerabdruck, damit
            # der Haken den Plan neu rechnet.
            self._bd_opts["stock_at_market"] = not self._bestand_bezahlt()
            # (emm1346, Befund der unabhaengigen Gegenpruefung) SKILL-FAKTOR
            # UND EIGENE KOPIEN FRISCH IN DIE OPTIONEN. Beide wurden nur
            # beim OEFFNEN gesetzt: wer danach einen Inv-Haken aenderte
            # oder seine Kopien per ESI lud, bekam eine Invention-Karte
            # mit dem neuen Stand und eine Einkaufsliste mit dem alten -
            # zu wenig Datacores. Der Fingerabdruck unten sieht die
            # Aenderung und rechnet neu. Eingefroren: der Schnappschuss
            # gilt, nichts wird angefasst.
            if not (getattr(self, "_bd_frozen", None)
                    or {}).get("plan_snapshot"):
                try:
                    self._inv_opts_auffrischen()
                except Exception as _e1346:
                    self._log_exception("Invention: refresh options",
                                        str(_e1346))
            # (emm1577) die Orderbuecher der Erze fuer die Auswahl - HIER,
            # im Oberflaechen-Faden, gelesen (der Hub kommt aus einem
            # Qt-Feld). Ihr Stand gehoert in den Fingerabdruck: kommt ein
            # Buch dazu, muss der Plan neu gerechnet werden.
            self._bd_erz_buecher, _ob_stand1577 = (
                self._bd_erz_buecher_jetzt(qty)
                if self._bd_opts.get("reprocess") else (None, None))
            _plan_fp = (int(type_id), int(qty),
                        repr(sorted((str(k), repr(v))
                                    for k, v in self._bd_opts.items())),
                        _ob_stand1577)
            # EINGEFROREN = der PLAN steht (Nutzer-Spez): kein production_plan-
            # Aufruf, der Schnappschuss vom Einfrier-Zeitpunkt IST der Plan.
            # Nur der Verkaufspreis des Endprodukts (steckt live in
            # _bd_pricemap) fliesst weiter in die Gewinn-Rechnung. Alt-Payloads
            # ohne plan_snapshot behalten das bisherige Verhalten.
            # RECHEN-EINGANG merken (emm437, "Compare with My Blueprints"):
            # derselbe Aufruf, den die naechste Zeile macht - keine Kopie der
            # Logik, nur die Zutaten.
            self._bd_rechen_eingang = {"type_id": type_id, "qty": qty,
                                       "pfn": _pfn, "recipes": self._bd_recipes,
                                       "opts": dict(self._bd_opts)}
            # ZUTATEN DER RECHENKETTE (emm1370, "Fill up freighter"): die
            # Preisfunktion VOR der Kette und die Kauf-Hub-Zutaten - damit
            # `_bd_plan_kette` fuer andere Mengen genau so laeuft wie hier.
            self._bd_ketten_eingang = {"type_id": type_id, "qty": qty,
                                       "pfn": _pfn, "mh": _mh_pfn_args,
                                       "namen": names,
                                       "opts": dict(self._bd_opts)}
            _frozen_plan = self._frozen_snapshot_plan()
            _cached = getattr(self, "_bd_plan_cache", None)
            if _frozen_plan is not None:
                plan = _frozen_plan
            elif _cached and _cached[0] == _plan_fp and _cached[1] is not None:
                plan = _cached[1]
                # (emm1217) derselbe Mengen-Preis, mit dem dieser Plan
                # gerechnet wurde - Baum und Reiter sehen dieselbe Funktion.
                if (_mh_pfn_args is not None and len(_cached) > 2
                        and _cached[2]):
                    _pfn = industry.multihub_pfn(*_mh_pfn_args,
                                                 mengen=_cached[2])
                    self._bd_rechen_eingang["pfn"] = _pfn
            else:
                # DIE KETTE STEHT IN `_bd_plan_kette` (emm1370) - dieselbe
                # Stelle rechnet auch "Fill up freighter" (Regel 9).
                plan, _pfn, _mh_mengen = self._bd_plan_kette(
                    type_id, qty, _pfn, self._bd_recipes, self._bd_opts,
                    _mh_pfn_args, names, alt=plan_ref["plan"])
                self._bd_rechen_eingang["pfn"] = _pfn
                if self._bd_opts.get("reprocess"):
                    # Die Ersparnis ist mit DIESER Preisfunktion gerechnet -
                    # steckt die Fracht drin, soll die Zeile das sagen.
                    if isinstance(plan.get("reprocess"), dict):
                        plan["reprocess"]["mit_fracht"] = bool(_fr_rate > 0)
                self._bd_plan_cache = (_plan_fp, plan, _mh_mengen)
            # (emm1432) DIE MARKTTIEFE GEHOERT IN DEN PLAN: mit den Buechern
            # des Abrufs beim Oeffnen traegt jedes Kauf-Material, was es
            # ueber die Tiefe wirklich kostet. Der Cache oben haelt den
            # Plan OHNE Tiefe (die Buecher koennen sich aendern).
            # (emm1445) NUR IM SOFORTKAUF: eigene Buy-Orders haben keine
            # Markttiefe - im Buy-Modus weder Zuschlag noch Teil-Kauf.
            if _frozen_plan is None and not _buy_modus1445:
                plan = self._bd_tiefe_anwenden(
                    plan, qty, mh_aktiv=_mh_pfn_args is not None)
                # (emm1441) ... UND SIE ENTSCHEIDET MIT: wo die Orders teurer
                # werden als der Eigenbau, baut der Plan den Rest selbst.
                plan = self._bd_teilkauf_anwenden(
                    plan, type_id, qty, _pfn, names, _plan_fp,
                    mh_aktiv=_mh_pfn_args is not None)
            # Messwerkzeug vergleiche_mb.bat (emm437): nur mit
            # EMM_MB_VERGLEICH=1, sonst ohne Wirkung. Seit emm449 auch fuer
            # eingefrorene/gemerkte Plaene (der Vergleich rechnet selbst).
            self._mb_vergleich_nachziehen()
            plan_ref["plan"] = plan
            try:
                _rp_karte_nachziehen(plan)
            except Exception as _rk:
                self._log_exception("Reprocessing: Karte nachziehen", str(_rk))
            # emm722: Einkaufs-Hub-Karte mit dem FRISCHEN Plan nachziehen
            # (Split der Kaufliste je Hub, Preisstand, Warnungen).
            _mhk = getattr(self, "_bd_mh_karte_nachziehen", None)
            if _mhk is not None:
                try:
                    _mhk(plan)
                except Exception as _mhe:
                    self._log_exception("Multi-Hub: Karte nachziehen",
                                        str(_mhe))
            _mr = getattr(self, "_bd_multi_refresh", None)
            if _mr is not None:
                try:
                    _mr(plan)
                except Exception as _mre:
                    self._log_exception("Multi-Bauplan: Enden-Karte", str(_mre))
            # Fuer den Rezept-Baum: WAS baut der Plan wirklich, und was deckt
            # der Bestand? Der Baum kennt nur die Entscheidung bauen/kaufen -
            # ohne diese beiden Mengen zeigt er "BAUEN" fuer Dinge, die der
            # Runplaner gar nicht einplant (Nutzer-Meldung).
            self._bd_plan_builds = set((plan.get("build_runs") or {}).keys())
            # (emm1442) `_bd_plan_builds` HEISST UEBERALL "WIRD NICHT GEKAUFT"
            # (Einkaufsfenster, Multibuy-Kopie, Shopping list, Volumen). Ein
            # Item, das der Plan TEILS KAUFT (emm1441), gehoert dort NICHT
            # hinein - sonst fehlt sein Kauf-Teil auf der Einkaufsliste
            # (Nutzer-Bild 14.12.2026: 11'350 Inferno XL Torpedo ohne Haken,
            # "this plan builds it"). Der Rezept-Baum braucht weiter ALLE
            # gebauten Items: `_bd_plan_baut_alle`.
            self._bd_plan_baut_alle = set(self._bd_plan_builds)
            self._bd_plan_builds -= {
                int(_t1442) for _t1442, _q1442 in
                (plan.get("teil_kauf") or {}).items()
                if float(_q1442 or 0) > 0}
            self._bd_plan_stock = set((plan.get("stock_used") or {}).keys())
            # WAS DER PLAN WIRKLICH ZUKAUFT. Ohne diese Menge kann die
            # Rezept-Struktur "aus Bestand gedeckt" nicht von einem echten
            # Zukauf unterscheiden - und ein beruhigendes Wort ueber einem
            # Einkauf waere dieselbe Fehlerklasse mit umgekehrtem Vorzeichen.
            self._bd_plan_buy = set((plan.get("buy") or {}).keys())
            # (emm1441) TEILS GEKAUFT, TEILS GEBAUT: {tid: (gekauft, Runs)}
            # fuer die Aktionsspalte des Rezept-Baums.
            self._bd_plan_teilkauf = {
                int(_t1441): (float(_q1441 or 0),
                              int((plan.get("build_runs") or {})
                                  .get(_t1441, 0) or 0))
                for _t1441, _q1441 in (plan.get("teil_kauf") or {}).items()}
            # REPROCESSING (1.0.9, Weg B): welches Mineral kommt aus welchem
            # Erz - fuer die Aktionsspalte des Rezept-Baums (Nutzer 18.09.2026:
            # "im Rezeptbaum noch keine Beschreibung fuer compressed Ores").
            _repro_von = {}
            for _st_r in ((plan.get("reprocess") or {}).get("schritte") or []):
                _erz_nm = str(names.get(_st_r.get("erz")) or _st_r.get("erz"))
                for _m_r in (_st_r.get("deckt") or {}):
                    _repro_von.setdefault(int(_m_r), []).append(_erz_nm)
            self._bd_plan_repro = _repro_von
            # ---- DEN BAUM MITRECHNEN (Sitzung 20) --------------------------
            # NUTZER-BEFUND: Fermionic Condensates stand in der Rezept-Struktur
            # auf "kaufen", obwohl 10.2k im Hangar lagen und "Kosten ignorieren
            # - immer bauen" an war. Nach Schliessen+Neuoeffnen war es weg -
            # vom Nutzer bestaetigt.
            # URSACHE: `rebuild()` rechnete nur den Plan neu. Wo der Plan gar
            # keine Entscheidung setzt - Bedarf voll aus dem Bestand gedeckt,
            # `if D <= 1e-9: continue` in production_plan - faellt die Anzeige
            # ueber `_decision_of` auf die Baum-Entscheidung zurueck, und die
            # stammte vom Oeffnen des Fensters, als `force_build` noch False
            # war (main_window.py, "neuer Plan" setzt `_bd_force = False`).
            # DERSELBE FINGERABDRUCK wie beim Plan: aendert sich keine Option,
            # wird nichts gerechnet. Gemessen: build_tree 1 ms gegen 2 ms Plan.
            # DIESELBE PREISFUNKTION wie der Plan (`_pfn`, also mit
            # Frachtaufschlag, wenn er mitentscheidet) - sonst entstehen wieder
            # zwei Wahrheiten ueber denselben Plan.
            # EINGEFROREN = auch der Baum steht: beim eingefrorenen Plan ist
            # der Schnappschuss die Wahrheit, ein frischer Baum daneben waere
            # genau der Widerspruch, den das Einfrieren verhindern soll.
            if _frozen_plan is None:
                _tc = getattr(self, "_bd_tree_cache", None)
                if _tc and _tc[0] == _plan_fp and _tc[1] is not None:
                    tree_ref["tree"] = _tc[1]
                else:
                    try:
                        _neu_tree = industry.build_tree(
                            type_id, _pfn, self._bd_recipes, self._bd_opts)
                    except Exception:
                        _neu_tree = None      # lieber der alte Baum als keiner
                    if _neu_tree:
                        tree_ref["tree"] = _neu_tree
                        self._bd_tree_cache = (_plan_fp, _neu_tree)
            # FEHLENDE ITEM-NAMEN NACHLADEN -> keine "#12345". MUSS VOR dem
            # Fuellen der Tabellen stehen (emm828, zweiter Anlauf): der Block
            # sass 250 Zeilen WEITER UNTEN, also nach `_fill_material_tab` -
            # die Tabelle bekam die Namen erst beim naechsten Neuaufbau zu
            # sehen. Und er zaehlte `build_runs`/`buy`/`stock_used` VON HAND
            # auf, also ohne die Invention-Schluessel: nach einem Decryptor-
            # oder Relic-Wechsel standen Accelerant Decryptor und Small
            # Wrecked Hull Section als "#34201"/"#34416" im Materialien-Tab
            # (Nutzer-Screenshots Confessor, 05.11.2026). Beides behoben:
            # frueh genug UND ueber PLAN_QTY_KEYS, die EINE Liste dieser
            # Schluessel - genau davor warnt ihr Kommentar.
            if plan:
                _alle_ids = set()
                for _k828 in self.PLAN_QTY_KEYS:
                    _d828 = plan.get(_k828) or {}
                    if isinstance(_d828, dict):
                        _alle_ids |= {int(x) for x in _d828}
                miss = [t for t in _alle_ids if t not in names]
                if miss:
                    try:
                        names.update(esi.resolve_names(miss))
                    except Exception:
                        pass
            if hasattr(self, "bl_notice_lbl"):
                _hit = plan.get("excluded_hit") or set()
                # ZEILEN OHNE TREFFER melden. Beim Nutzer stand
                # "Gravimietric Sensor Cluster 1455" in der Blacklist -
                # Tippfehler plus angehaengte Menge. Der Abgleich schlug
                # still fehl, und er hielt die ganze Blacklist fuer kaputt.
                # Die Mengen faengt _bl_clean() ab; einen Tippfehler kann
                # niemand raten - also wird er wenigstens BENANNT.
                _bl_raw = [x for x in
                           (self.settings.get("bau_blacklist_names", []) or [])
                           if str(x).strip()]
                _hit_lc = {(_n or "").strip().lower()
                           for _n in store.cached_names(list(_hit)).values()}
                _miss_lines = []
                # ENDPRODUKT AUF DER BLACKLIST (emm1028, Nutzer-Screenshot
                # 24.11.2026: "Heavy Beam Laser II" stand als "match NO item
                # - check the spelling", obwohl er im Plan steht): die
                # Blacklist gilt nur fuer Zutaten, ein Endprodukt wird immer
                # gebaut. Das ist kein Tippfehler und wird so benannt.
                _end_lc1028 = {
                    (names.get(_e1028) or "").strip().lower()
                    for _e1028 in (set(self._bd_enden(type_id) or ())
                                   | {type_id})}
                _end_lines1028 = []
                for _raw in _bl_raw:
                    _c = self._bl_clean_name(_raw)
                    if _c and _c in _end_lc1028:
                        _end_lines1028.append(str(_raw).strip())
                    elif _c and _c not in _hit_lc:
                        _miss_lines.append(str(_raw).strip())
                self._bd_bl_end_zeilen = list(_end_lines1028)      # b-Suite
                if _end_lines1028 and not _miss_lines:
                    self.bl_notice_lbl.setText(
                        _txt("\u26a0 {n} blacklist line(s) are end products of "
                             "this plan \u2013 the blacklist only applies to "
                             "ingredients, end products are always built: "
                             ).format(n=len(_end_lines1028))
                        + ", ".join(_end_lines1028[:4]))
                    self.bl_notice_lbl.setStyleSheet(f"color:{theme.AMBER};")
                    self.bl_notice_lbl.setVisible(True)
                elif _miss_lines:
                    self.bl_notice_lbl.setText(
                        _txt("\u26a0 {n} blacklist line(s) match NO item in the plan "
                             "\u2013 check the spelling: ").format(n=len(_miss_lines))
                        + ", ".join(_miss_lines[:4])
                        + (f" (+{len(_miss_lines) - 4})"
                           if len(_miss_lines) > 4 else ""))
                    self.bl_notice_lbl.setStyleSheet(f"color:{theme.AMBER};")
                    self.bl_notice_lbl.setVisible(True)
                elif _hit:
                    _hit_names = store.cached_names(list(_hit))
                    _shown = ", ".join(sorted(_hit_names.get(t, f"#{t}") for t in _hit)[:6])
                    _more = (_txt(" (+{n} more)").format(n=len(_hit) - 6)
                             if len(_hit) > 6 else "")
                    self.bl_notice_lbl.setText(
                        _txt("\u26a0 {n} item(s) hidden by the blacklist: ").format(n=len(_hit))
                        + f"{_shown}{_more}")
                    self.bl_notice_lbl.setVisible(True)
                else:
                    self.bl_notice_lbl.setVisible(False)
            # Endprodukt-ME/TE oben synchron zur Invention-Tab-Wahl halten,
            # WENN das Endprodukt selbst über Invention entsteht und Invention
            # aktiv ist: die echten Werte kommen dann vom gewählten Decryptor
            # (2% Basis + Bonus), nicht vom Eingabefeld - das Feld würde sonst
            # "0%" zeigen, obwohl in Wirklichkeit z.B. 4% ME gerechnet werden.
            # Felder werden dafür schreibgeschützt (kein Doppel-Zählen möglich
            # - _invention_me_pct in industry.py ignoriert dieses Feld ohnehin
            # komplett, sobald Invention greift).
            try:
                _bp0 = self._bd_recipes.product_to_bp.get(type_id)
                # EINE Stelle fuer die Quellen-Wahl (emm826): die Runs je
                # erfundener Kopie (unten _out0["runs"]) haengen bei T3 an
                # der gewaehlten Relic-Qualitaet.
                _inv0 = _bp0 and industry.invention_quelle_fuer_bp(
                    _bp0[0], self._bd_recipes,
                    getattr(self, "_bd_opts", None) or {})
                # HAKEN NACHZIEHEN (emm712, Nutzer 25.10.2026: "own bpc ist
                # beim oeffnen per rechtsklick ueber my blueprints nicht
                # angehackt und auf standard" - Anathema, waehrend der Tab
                # darunter schon "54 runs already on hand as own BPC"
                # meldete). Dieselbe Doppelfalle wie emm709, nur fuer den
                # HAKEN statt fuer die Werte: die Automatik sitzt im
                # Dialog-AUFBAU (Zeile ~2058) und fragt dort
                # `_bd_own_bpc_me_te`. Zu diesem Zeitpunkt ist
                # `_bd_owned_bp_cache` aber noch leer - gefuellt wird er
                # erst vom asynchronen ESI-Lauf (QTimer.singleShot(50,
                # _run_esi_load_all)). Also 0/0, kein Haken - und weil die
                # Stelle NUR im Aufbau liegt, wurde es nie wiederholt.
                # Dass es bei einem anderen Item trotzdem klappte, lag am
                # Cache eines zuvor geoeffneten Plans (er wird nie geleert).
                # Hier im rebuild laeuft es erneut, sobald die echten Daten
                # da sind.
                # `_bd_own_bpc_auto` verhindert das Wieder-Anhaken: der
                # Merker wird in `_on_own_bpc_toggle` bei JEDER Aenderung
                # gesetzt - egal ob Automatik oder Nutzer. Wer den Haken
                # bewusst entfernt, bekommt ihn also nie zurueck.
                # HERKUNFT (emm716): nur wenn der Plan aus My Blueprints auf
                # eine eigene Kopie geoeffnet wurde (`_bd_obpc_quelle_mybp`)
                # - Sidebar/Scanner bleiben neutral (Begruendung an der
                # Aufbau-Automatik ~2065).
                if (_inv0 and type_id != industry.BUENDEL_ID
                        and not getattr(self, "_bd_own_bpc", False)
                        and not getattr(self, "_bd_own_bpc_auto", False)
                        and getattr(self, "_bd_open_plan_id", None) is None
                        and getattr(self, "_bd_obpc_quelle_mybp", False)
                        and not getattr(self, "_bd_frozen", None)):
                    _a_me, _a_te = self._bd_own_bpc_me_te(type_id)
                    if _a_me or _a_te:
                        own_bpc_cb.setChecked(True)   # loest _on_own_bpc_toggle aus
                if getattr(self, "_bd_own_bpc", False) and type_id != industry.BUENDEL_ID:
                    # Nutzer hat "Eigene BPC" angehakt: ME/TE oben bleiben frei
                    # editierbar, Invention wird für DIESES Item komplett
                    # ignoriert (kein Invention-Kosten-Posten, ME/TE kommen
                    # normal aus dem Eingabefeld über den bestehenden me_map-
                    # Pfad - nichts doppelt gezählt).
                    if _bp0:
                        self._bd_opts.setdefault(
                            "inv_manual_override", {})[_bp0[0]] = True
                    # DERSELBE RUECKFALL AUCH HIER (Sitzung 19). Der Zweig
                    # oben faengt das Umschalten ab; dieser faengt den Fall,
                    # dass ein Plan mit bereits gesetztem "Eigene BPC"
                    # aufgebaut wird, waehrend die Felder noch unter der
                    # Invention-Sperre stehen. `isEnabled() == False` heisst
                    # genau das: der Wert darin stammt aus der Invention und
                    # gehoert nicht zu einer eigenen Kopie.
                    _obc_me, _obc_te = self._bd_own_bpc_me_te(type_id)
                    # ENTSPERREN bleibt am Uebergang haengen (nur wer
                    # gesperrt war, muss entsperrt werden).
                    if not me_spin.isEnabled() and not me_spin.property("emm_frost"):
                        me_spin.setEnabled(True)
                        me_spin.setToolTip(_txt("Material efficiency of the FINAL product only."))
                    if not te_spin.isEnabled() and not te_spin.property("emm_frost"):
                        te_spin.setEnabled(True)
                        te_spin.setToolTip(_txt(
                            "Time efficiency of the FINAL product only – for the build "
                              "time."))
                    # DIE WERTE DAGEGEN NICHT MEHR (emm709, Nutzer 25.10.2026:
                    # "Habe ueber my blueprints eine T2 BPC -> Open Buildplan
                    # gemacht und die ME/TE werden nicht uebernommen im
                    # Bauplan da ist jetzt 0/0 was komplett falsch ist" -
                    # Damnation-BPC, ingame 3 %/2 %).
                    # Vorher hing das Setzen am selben `isEnabled`-Uebergang.
                    # Das war eine DOPPELFALLE: beim ersten Aufbau ist
                    # `_bd_owned_bp_cache` noch leer (er wird erst vom
                    # Asset-Abruf gefuellt, s. mw_bauplan_fenster adone()),
                    # also lieferte `_bd_own_bpc_me_te` 0/0 - und genau diese
                    # 0 wurde ins Feld geschrieben und das Feld dabei
                    # entsperrt. Beim naechsten Rebuild, wenn die echten
                    # ESI-Werte laengst da waren, griff die Bedingung nicht
                    # mehr (`isEnabled()` war jetzt True), und die 0 blieb
                    # fuer immer stehen.
                    # Jetzt dieselben Schranken wie bei der T1-Vorbelegung
                    # (emm454, Zeile ~1878): nur mit ECHTEN Werten (eine 0
                    # aus leerem Cache ueberschreibt nichts), nur solange
                    # der Nutzer nichts selbst eingetragen hat
                    # (`_bd_me_manuell`), und nie an einem GESPEICHERTEN
                    # Plan, der seine eigenen ME/TE mitbringt.
                    if ((_obc_me or _obc_te)
                            and not getattr(self, "_bd_me_manuell", False)
                            and getattr(self, "_bd_open_plan_id", None) is None):
                        if (not me_spin.property("emm_frost")
                                and me_spin.value() != _obc_me):
                            me_spin.blockSignals(True)
                            me_spin.setValue(_obc_me)
                            me_spin.blockSignals(False)
                            self._bd_me = _obc_me
                        if (not te_spin.property("emm_frost")
                                and te_spin.value() != _obc_te):
                            te_spin.blockSignals(True)
                            te_spin.setValue(_obc_te)
                            te_spin.blockSignals(False)
                            self._bd_te = _obc_te
                        # (emm1462) ... und in die Rechnung. Der Plan dieses
                        # Laufs ist weiter oben schon gerechnet - hat sich
                        # die ME geaendert, rechnet EIN Folgelauf neu (beim
                        # naechsten Mal ist sie gleich, also keine Schleife).
                        if self._ende_me_in_opts(type_id):
                            QTimer.singleShot(0, lambda: (
                                getattr(self, "_bd_full_rebuild", None)
                                or (lambda: None))())
                    # "Eigene BPC" = du hast schon eine eigene Kopie, keine
                    # Invention nötig - echte ESI-Daten nutzen, falls schon
                    # geladen (siehe "🛰 Alles aus ESI laden" oben, läuft beim
                    # Öffnen automatisch). Sonst aus "Runs/BPC" + Ziel-Menge
                    # errechnen, wie viele Kopien wirklich nötig sind - genau
                    # dasselbe Muster wie beim Invention-Zweig unten (jede BPC
                    # ist irgendwann aufgebraucht, keine unbegrenzte BPO).
                    _own_real = self._bd_lookup_owned_bp_for_item(type_id)
                    if _own_real:
                        self._bd_bp["end"] = _own_real
                        # RUNS/BPC AUS DER ECHTEN KOPIE (emm714, Nutzer
                        # 25.10.2026: "ja genau ingame waeren es 3 Runs ja.
                        # ist also noch nicht okey"). Das Feld stand auf
                        # dem Spinbox-Minimum 1, waehrend `_own_real`
                        # direkt daneben die echte Run-Zahl trug -
                        # dieselbe Luecke wie bei ME/TE (emm709), nur ein
                        # Feld weiter. Folge war nicht nur eine falsche
                        # Anzeige: `_bd_own_bpc_runs` blieb 0, und damit
                        # griff auch die Warnung aus emm706 nicht, die
                        # sagen soll "deine Kopie deckt die Planmenge
                        # nicht".
                        # NUR WENN DER NUTZER NICHTS EINGETRAGEN HAT: die
                        # Spinbox hat Minimum 1, eine 0 kann also nur der
                        # Ruecksetzwert eines neuen Plans sein - wer selbst
                        # etwas einstellt, wird nicht ueberschrieben.
                        _or_runs = int(_own_real.get("runs", 0) or 0)
                        if _or_runs > 0 and not int(
                                getattr(self, "_bd_own_bpc_runs", 0) or 0):
                            self._bd_own_bpc_runs = _or_runs
                            if own_bpc_runs_spin.value() != _or_runs:
                                own_bpc_runs_spin.blockSignals(True)
                                own_bpc_runs_spin.setValue(_or_runs)
                                own_bpc_runs_spin.blockSignals(False)
                    else:
                        _runs_per_bpc_e = max(1, int(getattr(
                            self, "_bd_own_bpc_runs", 0) or qty_spin.value() or 1))
                        _target_runs_e = max(1, int(qty_spin.value()))
                        _copies_needed_e = -(-_target_runs_e // _runs_per_bpc_e)  # ceil
                        self._bd_bp["end"] = {"copies": _copies_needed_e,
                                              "runs": _runs_per_bpc_e, "bpo": False,
                                              "runs_known": True}
                    self._bd_refresh_bp_stage_info()
                elif _inv0 and self._bd_opts.get("invention", True):
                    _dv0 = (self._bd_opts.get("inv_decryptor_map") or {}).get(_bp0[0])
                    if _dv0 is None:
                        _dv0 = (self._bd_opts.get("inv_prob_mult", 1.0),
                               self._bd_opts.get("inv_run_mod", 0),
                               self._bd_opts.get("inv_me_mod", 0),
                               self._bd_opts.get("inv_te_mod", 0),
                               self._bd_opts.get("inv_decryptor_id"))
                    _t1_0, _br0, _bp_0, _dcs0 = _inv0
                    _out0 = industry.invention_outcome(_br0, _bp_0, _dv0)
                    for _sp, _val, _attr, _tip in (
                            (me_spin, _out0["me_pct"], "_bd_me",
                             _txt("ME comes from the decryptor chosen in the Invention "
                                  "tab (2% base + bonus) - not editable here, as an "
                                  "invented BPC never has a freely researched ME.")),
                            (te_spin, _out0["te_pct"], "_bd_te",
                             _txt("TE comes from the decryptor chosen in the Invention "
                                  "tab (4% base + bonus) - now also acts directly on "
                                  "the planned build time."))):
                        if _sp.value() != _val:
                            _sp.blockSignals(True)
                            _sp.setValue(_val)
                            _sp.blockSignals(False)
                        setattr(self, _attr, _val)   # Bauzeit-Planung liest
                                                     # self._bd_te/_bd_me direkt,
                                                     # nicht nur das Widget
                        _sp.setEnabled(False)
                        _sp.setToolTip(_tip)
                    # "Kopien" fürs Endprodukt automatisch aus der erwarteten
                    # Anzahl erfolgreicher Invention-Versuche ableiten: JEDER
                    # Erfolg gibt eine EIGENE, NEUE BPC mit den Runs des
                    # gewählten Decryptors - also genau so viele "Kopien", wie
                    # du BPCs bekommen wirst. Damit kann der Runplaner die
                    # Endprodukt-Runs auf mehrere Charaktere gleichzeitig
                    # verteilen, statt (falscherweise) von nur 1 BPC
                    # auszugehen. "Eigene BPC" überschreibt das wie gewohnt
                    # (siehe Zweig oben - unbegrenzt angenommen).
                    _runs_per_bpc = max(1, int(_out0.get("runs", 1) or 1))
                    _target_runs = max(1, int(qty_spin.value()))
                    _successes_needed = -(-_target_runs // _runs_per_bpc)  # ceil
                    self._bd_bp["end"] = {"copies": _successes_needed,
                                          "runs": _runs_per_bpc, "bpo": False,
                                          "runs_known": True,
                                          "erfunden": True}      # emm1037
                    self._bd_refresh_bp_stage_info()
                else:
                    if not me_spin.isEnabled() and not me_spin.property("emm_frost"):
                        me_spin.setEnabled(True)
                        me_spin.setToolTip(_txt("Material efficiency of the FINAL product only (usually T2 "
                                                "\u2013 often 0 % as long as the BPC from invention has not "
                                                "been researched separately)."))
                    if not te_spin.isEnabled() and not te_spin.property("emm_frost"):
                        te_spin.setEnabled(True)
                        te_spin.setToolTip(_txt(
                            "Time efficiency of the FINAL product only – for the build "
                              "time."))
            except Exception:
                pass
            # ERST DIE INVENTION-KARTE, DANN ALLES, WAS IHRE ZAHLEN LIEST
            # (emm1800, Nutzer 28.12.2026: "stimmt die shopping list?").
            # GEMESSEN an "Multi Build Plan 2": Bedarf 442 Augmentation
            # Decryptor, richtig waren 413 - die Karte wusste laengst, dass 29
            # Versuche durch eigene T2-Kopien wegfallen. Sie wurde aber als
            # LETZTES gefuellt; Materialien, Einkaufsliste, "Purchase now",
            # Bau-Reihenfolge und Frachtzeile rechneten mit den Zahlen des
            # VORIGEN Aufbaus. Nach Fehlschlaegen war es umgekehrt: zu wenig.
            # Hier stehen ME/TE und Runs der eigenen Kopie schon fest
            # (Block darueber), mehr braucht die Karte nicht.
            # ME/TE NICHT ZWEIMAL VERGEBEN: _fill_invention_tab haengt me_spin/
            # te_spin in die Invention-Karte um (dieselben Widget-Objekte, nur
            # anderer Ort). Stehen sie oben im Header - also wenn das Endprodukt
            # NICHT erfunden wird -, verschwinden sie dadurch aus dem Header und
            # zurueck bleiben nur die Beschriftungen "ME TE" ohne Eingabefeld.
            # Genau das hat der Nutzer beim Rokh gesehen. In dem Fall bekommt der
            # Invention-Tab sie gar nicht erst; seine eigene Rueckfall-Karte
            # (_own_bpc_fallback_card) entfaellt damit ebenfalls - sie saesse
            # ohnehin in einem Tab, der fuer T1 entfernt wird.
            self._fill_invention_tab(
                plan, self._bd_recipes, names, inv_cards_v, type_id,
                own_bpc_widgets=None if _me_te_in_header else (
                    me_spin, te_spin, own_bpc_cb,
                    own_bpc_runs_lbl, own_bpc_runs_spin))
            # (emm1181) eingefroren: der Reiter ist nur noch Anzeige.
            self._bd_inv_gesperrt_n = self._inv_sperre_setzen(inv_cards_v)
            # (emm1182) der Neuaufbau gibt ME/TE je nach Invention wieder
            # frei - im eingefrorenen Plan gleich wieder zu.
            _kf1182 = getattr(self, "_bd_kopf_frost", None)
            if _kf1182 is not None:
                _kf1182()
            if hasattr(self, "_bd_mat_tab_tbl"):
                self._fill_material_tab(plan, names, self._bd_mat_tab_tbl,
                                        getattr(self, "_bd_mat_tab_status", None))
            # Entscheidungen aus dem Plan an die Rezept-Struktur weiterreichen
            # (production_plan ist die Quelle, der Baum zeigt sie nur an).
            plan_dec_ref["decision"] = (plan or {}).get("decision", {}) or {}
            plan_dec_ref["regel"] = (plan or {}).get("mengen_regel")   # emm1202
            total = plan["total_cost"] if plan else tree_ref["tree"]["per_unit"] * qty
            # BESTAND ZU ERSATZKOSTEN (Nutzer-Entscheid: er betreibt die
            # Reaktionskette weiter). Bewertet wird mit
            # `min(Kaufpreis, eigene Baukosten)` aus industry.stock_price_of -
            # was kostet es MICH, diese Einheit zu ersetzen. Zum Jita-Sell zu
            # bewerten hiesse, die Marge fremder Produzenten in die eigenen
            # Kosten zu rechnen: eine BESSERE eigene Reaktionskette liesse das
            # Schiff dadurch teurer aussehen (genau der Sprung 42 -> 64
            # Mio/Stk aus einer frueheren Sitzung).
            # WICHTIG: `stock_cost` steckt bereits in plan["total_cost"] -
            # hier also NICHTS mehr addieren (das war die Doppelzaehlung, die
            # bei Menge 1 aus 44,6 Mio/Stk 73,6 Mio/Stk gemacht hat).
            # `stock_value` = dieselbe Menge zum Kaufpreis, nur noch fuer den
            # Vergleich im Tooltip; geht in KEINE Summe ein.
            stock_cost = float((plan or {}).get("stock_cost", 0.0) or 0.0)
            stock_value = 0.0
            if plan:
                for _tid, _used_qty in (plan.get("stock_used") or {}).items():
                    _price = self._bd_pricemap.get(_tid)
                    if _price:
                        stock_value += _price * _used_qty
            per = total / qty if qty else total
            # Orderbuch-genaue Material-Ladder statt Flachpreis. Gilt jetzt
            # auch nach einer Mengenänderung im Spinner, solange die
            # Orderbücher des letzten Abrufs vorliegen - Gültigkeit
            # entscheidet _bd_ladder_ctx (eine Stelle, auch fürs
            # Decryptor-Ranking).
            # FRACHT VOR DER LADDER (18.09.2026, Befund am Compressed-Ore-
            # Vergleich): mit "Fracht entscheidet mit" und aktiver Orderbuch-
            # Ladder fehlte der Frachtdienst in Gesamtkosten und Gewinn - die
            # Ladder rechnet reine Orderbuchpreise, der Abzug unten nahm aber
            # an, die Fracht stecke im Materialpreis. Deshalb steht der
            # Frachtanteil jetzt VOR der Ladder fest und wird dort addiert.
            # --- Transportvolumen & -kosten der Einkaufsliste (Punkt B) ---
            # (emm1615) ohne das Erz, das schon im Hangar liegt
            buy_map = industry.kauf_zu_fahren(plan)
            buy_surplus = {t: self._buy_surplus_qty(q) for t, q in buy_map.items()}
            vols, _unpkg_ships = self._item_volumes_with_esi_fix(buy_surplus.keys())
            # Steckt der m3-Satz schon im Kaufpreis (Frachtaufschlag aktiv),
            # darf er hier NICHT nochmal berechnet werden - sonst zahlt man
            # ihn zweimal. Die Pauschale pro Fahrt bleibt in jedem Fall hier.
            tinfo = industry.transport_estimate(
                buy_surplus, vols, capacity_m3=transport_ref["cap"],
                mode=None,
                rate_per_m3=(0.0 if _fr_rate > 0 else transport_ref["rate"]),
                trip_cost=transport_ref["trip"])
            tinfo["rate_in_price"] = bool(_fr_rate > 0)
            # (emm1370) Volumen und Fahrten DIESES Laufs merken: "Fill up
            # freighter" prueft nach dem Uebernehmen dagegen.
            self._bd_tinfo = dict(tinfo)
            # WIEVIEL VOM MATERIALPREIS IST FRACHT? Aus DERSELBEN Einkaufsliste
            # und denselben Volumen, aus denen auch die Materialkosten
            # entstanden sind (buy_map x vols x Satz) - keine Nebenrechnung.
            # Nur zum AUSWEISEN: der Betrag steckt bereits in mc und wird
            # nirgends zusaetzlich abgezogen.
            # DREI ZEILEN, DREI EINGABEFELDER (Nutzer: "eine Kost ist zu viel"
            # - es war eine Zeile ZU VIEL BENANNT). transport_estimate liefert
            # beide Anteile schon getrennt; vorher wurden sie als eine Zahl
            # "Transport" angezeigt, fuer die es kein Eingabefeld gibt:
            #   Frachtdienst  <- Feld "Frachtdienst" (ISK/m3) x Volumen
            #   Eigene Fahrt  <- Feld "Eigene Fahrt"  (Pauschale) x Fahrten
            _eigene_fahrt = float((tinfo or {}).get("cost_trip", 0) or 0)
            # EINE EINKAUFSLISTE FUER PREIS, VOLUMEN UND FRACHT (emm545,
            # Nutzer-Befund 13.10.2026: Frachtdienst 46'109'654 ISK =
            # 103'617.20 m3, seine kopierte Liste aber 104'743.48 m3).
            # URSACHE: hier stand `buy_map` - die Mengen OHNE den
            # Material-Puffer `bau_buy_surplus`. Gekauft und geflogen wird
            # aber die Liste MIT Puffer (`_buy_surplus_qty`, Kopier-Knopf
            # und Einkaufswagen), und genau die steckt in `buy_surplus`.
            # Der Plan rechnete also mit weniger Frachtvolumen, als der
            # Nutzer wirklich transportiert - die gefaehrliche Richtung
            # (Regel 3): Baukosten zu klein, Gewinn zu gross.
            # `tinfo["volume"]` IST die Summe ueber buy_surplus x vols
            # (industry.transport_estimate) - dieselbe Zahl, die die
            # Beschriftung der Zeile zeigt. Keine zweite Rechnung mehr
            # (Regel 9), damit Betrag und ausgewiesene m3 nie auseinander
            # laufen koennen.
            _fr_vol = float((tinfo or {}).get("volume", 0) or 0)
            _fr_in_mat = (_fr_rate * _fr_vol) if _fr_rate > 0 else 0.0
            # Der Frachtdienst zaehlt entweder im Materialpreis ODER in der
            # Transportsumme - nie in beiden. Fuer die ANZEIGE ist es dieselbe
            # Zeile; wo er verrechnet wird, sagt der Tooltip.
            _fracht_dienst = _fr_in_mat or float(
                (tinfo or {}).get("cost_m3", 0) or 0)
            # MULTI-HUB-FRACHT (emm724, Nutzer 25.10.2026: "habe 445
            # isk/kubik eingegeben bei Buy from Jita aber es aendert
            # nichts am Margin und es gibt auch keine zusaetzliche
            # kostenzeile im Details Tab dafuer"): bei aktivem,
            # GESCANNTEM Multi-Hub traegt jeder Hub seinen EIGENEN
            # ISK/m3-Satz auf GENAU den Anteil, den er laut Split liefert
            # (dieselben Bausteine wie Preisrechnung und Kopier-Knoepfe:
            # multihub_leiter/multihub_split, Regel 9). Posten ohne Order
            # an den Hubs (Rest am gescannten Hub) behalten den globalen
            # Frachtdienst-Satz. Die Summe laeuft ueber DIESELBEN Zeilen
            # wie bisher - "Fracht entscheidet mit" AN: sie steckt via
            # Landepreisen im Materialpreis (_fr_in_mat, wird nicht
            # nochmal abgezogen); AUS: sie steht in tinfo["cost_m3"] und
            # geht wie bisher vom Gewinn ab. Kein eigener, zweiter
            # Rechenweg fuer die Anzeige.
            self._bd_mh_fracht_anteile = {}
            # emm733: Brokergebuehr der Buy-Order-Hubs - sie steckt BEREITS
            # in den Buchpreisen (beste Buy-Order x (1+Gebuehr), Scan) und
            # damit im Material; hier wird nur ihr Anteil fuer die
            # Details-Zeile herausgerechnet (Nutzer: "musste dann unter
            # Details aufgefuehrt werden und verrechnet") - aus DENSELBEN
            # Splits wie Fracht und Kopier-Knoepfe, kein zweiter Rechenweg.
            self._bd_mh_gebuehr_anteile = {}
            _mh_books_fr = self._bd_multihub_books()
            if _mh_books_fr and self._bd_buy_hub_locs():
                _fr_map_mh = getattr(self, "_bd_buy_hub_fracht", None) or {}
                _geb_map_mh = ((getattr(self, "_bd_mh_stand", None) or {})
                               .get("gebuehr") or {})
                _fb_vol_mh = 0.0
                _hub_fr = {}
                _hub_geb = {}
                for _t_fr, _q_fr in buy_surplus.items():
                    _v_fr = float(vols.get(_t_fr, 0) or 0)
                    _lt_fr = industry.multihub_leiter(
                        _mh_books_fr, int(_t_fr), _fr_map_mh, _v_fr)
                    if not _lt_fr:
                        _fb_vol_mh += _v_fr * int(_q_fr or 0)
                        continue
                    # (emm1815) samt dem Rest, den kein Hub anbietet
                    _sp_fr = industry.multihub_split_ganz(
                        _lt_fr, int(_q_fr or 0))
                    for _h_fr, (_n_fr, _roh_fr, _lp_fr) in _sp_fr.items():
                        _rate_h = float(_fr_map_mh.get(_h_fr, 0) or 0)
                        _e_fr = _hub_fr.setdefault(_h_fr, [0.0, 0.0])
                        _e_fr[0] += _n_fr * _v_fr
                        _e_fr[1] += _n_fr * _v_fr * _rate_h
                        _g_h = float(_geb_map_mh.get(_h_fr, 0) or 0)
                        if _g_h > 0:
                            # Anteil der Gebuehr am Buchpreis: Preis =
                            # Order x (1+g) -> Gebuehr = Preis x g/(1+g).
                            _hub_geb[_h_fr] = (_hub_geb.get(_h_fr, 0.0)
                                               + _roh_fr * _g_h
                                               / (1.0 + _g_h))
                _fb_fr_mh = _fb_vol_mh * float(transport_ref.get("rate", 0)
                                               or 0)
                if _fb_vol_mh > 0:
                    _hub_fr["_scanhub"] = [_fb_vol_mh, _fb_fr_mh]
                _mh_fr_sum = sum(_e[1] for _e in _hub_fr.values())
                self._bd_mh_fracht_anteile = {
                    _h: (_e[0], _e[1]) for _h, _e in _hub_fr.items()}
                self._bd_mh_gebuehr_anteile = dict(_hub_geb)
                if _fr_dec:
                    # steckt via Landepreisen (multihub_pfn mit_fracht)
                    # bzw. globalem Aufschlag im Materialpreis
                    _fr_in_mat = _mh_fr_sum
                    tinfo["cost_m3"] = 0.0
                    tinfo["rate_in_price"] = True
                else:
                    _fr_in_mat = 0.0
                    # (emm1465) AUCH DIE SUMME, NICHT NUR DIE ZEILE: abgezogen
                    # wird `tinfo["cost"]`. GEMESSEN: die Zeile zeigte 2'000
                    # Hub-Fracht, vom Gewinn gingen 0 ab (globaler Satz 0)
                    # bzw. 500 (globaler Satz auf das ganze Volumen).
                    tinfo["cost"] = (float(tinfo.get("cost") or 0)
                                     - float(tinfo.get("cost_m3") or 0)
                                     + _mh_fr_sum)
                    tinfo["cost_m3"] = _mh_fr_sum
                    tinfo["rate_in_price"] = False
                _fracht_dienst = _fr_in_mat or float(
                    tinfo.get("cost_m3") or 0)
            # MINDESTVOLUMEN-PAUSCHALE (emm961, Nutzer 21.11.2026). Je
            # Strecke MIT Frachtsatz: bleibt ihr Volumen unter dem
            # Mindestvolumen, kostet sie die Pauschale - der ZUSCHLAG zur
            # schon gerechneten ISK/m3-Fracht kommt hier dazu
            # (`industry.fracht_mindest`). Mit Multi-Hub je Hub aus
            # DENSELBEN Anteilen wie die Fracht oben; ohne Multi-Hub die
            # ganze Einkaufsliste mit dem Satz "Freight service". Er steckt
            # NIE im Materialpreis, sondern geht wie "Own trip" als
            # Transport vom Gewinn ab (eigene Zeile im Details-Reiter).
            # Beide Felder 0 (Vorgabe) -> 0, der Plan rechnet wie bisher.
            _mv961 = float(self.settings.get("bau_transport_min_vol", 0) or 0)
            _mp961 = float(self.settings.get("bau_transport_min_flat", 0) or 0)
            _gl961 = float(transport_ref.get("rate", 0) or 0)
            _cap1146 = float(transport_ref.get("cap", 0) or 0)   # emm1146
            _mh_an961 = bool(_mh_books_fr and self._bd_buy_hub_locs())
            _rt961 = getattr(self, "_bd_buy_hub_fracht", None) or {}
            self._bd_fr_min_anteile = {}
            if _mv961 > 0 and _mp961 > 0:
                if _mh_an961:
                    for _h961, (_v961, _k961) in (
                            self._bd_mh_fracht_anteile or {}).items():
                        _r961 = (_gl961 if _h961 == "_scanhub"
                                 else float(_rt961.get(_h961, 0) or 0))
                        if _r961 <= 0:
                            continue          # keine Fracht -> keine Pauschale
                        # (emm1146) JE FUHRE, nicht nur fuer die ganze
                        # Lieferung dieses Hubs.
                        _z961 = industry.fracht_fuhren(
                            _v961, _r961, _cap1146, _mv961, _mp961)["zuschlag"]
                        if _z961 > 0:
                            self._bd_fr_min_anteile[_h961] = _z961
                elif _gl961 > 0:
                    _z961 = industry.fracht_fuhren(
                        _fr_vol, _gl961, _cap1146, _mv961, _mp961)["zuschlag"]
                    if _z961 > 0:
                        self._bd_fr_min_anteile["_scanhub"] = _z961
            _fr_min = float(sum(self._bd_fr_min_anteile.values()))
            tinfo["cost_min"] = _fr_min
            tinfo["cost"] = float(tinfo.get("cost") or 0) + _fr_min
            # MESSDATEI zum Multi-Hub-Einkauf (emm1213) - nur Protokoll,
            # rechnet nichts (wie planer_diagnose.txt).
            try:
                self._multihub_diagnose_schreiben(
                    plan, buy_surplus, vols, _pfn, tinfo, names)
            except Exception as _e1213:
                self._log_exception("Multi-hub diagnose", str(_e1213))
            # WELCHE HUBS LOHNEN SICH NICHT? (emm961, zweiter Teil): die Wahl
            # rechnet ueber ALLE gescannten Buecher. Aendert sie sich, wird
            # sie gemerkt und der Plan GENAU EINMAL neu gerechnet (die
            # Preisfunktion oben hat noch mit der alten Auswahl gearbeitet).
            # Kaeme danach wieder etwas anderes heraus, bleibt es stehen -
            # die Kosten oben stimmen in jedem Fall fuer die gezeigte Liste.
            # Eingefrorene Plaene behalten ihre gespeicherte Auswahl.
            # (emm1769) an ALLEN gescannten Hubs gemessen: blieb nur der
            # ausgelassene uebrig, wurde die Wahl nie mehr geprueft - der Plan
            # rechnete dauerhaft mit dem gescannten Hub.
            if (self._bd_buy_hub_locs() and not getattr(self, "_bd_frozen", None)
                    and self._bd_multihub_books(alle=True)):
                try:
                    _neu961 = industry.multihub_pauschal_wahl(
                        self._bd_multihub_books(alle=True), buy_surplus,
                        vols, _rt961, _mv961, _mp961,
                        cap=_cap1146)
                except Exception as _e961:
                    self._log_exception("Fracht-Pauschale: Hub-Wahl", str(_e961))
                    _neu961 = set(getattr(self, "_bd_mh_pauschal_aus", None) or ())
                _alt961 = {str(_x) for _x in
                           (getattr(self, "_bd_mh_pauschal_aus", None) or ())}
                if _neu961 != _alt961:
                    if getattr(self, "_bd_mh_pauschal_nachlauf", False):
                        self._bd_mh_pauschal_nachlauf = False
                    else:
                        self._bd_mh_pauschal_aus = set(_neu961)
                        self._bd_mh_pauschal_nachlauf = True
                        self._bd_plan_cache = None
                        self._plan_kosten_nachfuehren(
                            mh_pauschal_aus=sorted(_neu961))
                        # NUR WENN SEITHER NICHTS NEU GERECHNET HAT (emm1218).
                        # GEMESSEN (Schrittprotokoll 03.12.2026, 16:34): nach
                        # "Auto build plan" liefen vier gleiche
                        # Neuberechnungen "by <lambda>" hintereinander (47 s,
                        # viermal dieselbe Summe). Der Lauf rechnet selbst
                        # immer wieder neu, ohne die Ereignisschleife zu
                        # drehen - jeder Wechsel der Hub-Wahl legte einen
                        # weiteren Nachlauf in die Warteschlange, obwohl der
                        # naechste Lauf die neue Wahl laengst benutzt hatte.
                        _nr1218 = int(getattr(self, "_bd_rebuild_zaehler", 0)
                                      or 0)

                        def _nachlauf1218():
                            if getattr(self, "_bd_dialog", None) is not dlg:
                                return
                            if int(getattr(self, "_bd_rebuild_zaehler", 0)
                                   or 0) != _nr1218:
                                return        # schon neu gerechnet
                            rebuild()
                        QTimer.singleShot(0, _nachlauf1218)
                else:
                    self._bd_mh_pauschal_nachlauf = False
            # (emm1445) Im Buy-Modus keine Sell-Orderbuecher: der Plan ist
            # schon mit Buy-Order-Preisen gerechnet.
            _lctx = None if _buy_modus1445 else self._bd_ladder_ctx(qty)
            # (emm1217) GESCANNTE HUB-BUECHER SCHLAGEN DEN ALTEN ABRUF: mit
            # Buechern der aktiven Kauf-Hubs kommt das Material IMMER aus
            # ihnen (dieselbe Aufteilung wie Karte und Fracht) - auch ohne
            # "Recalculate". Posten ohne Buch laufen wie bisher ueber die
            # Buecher des letzten Abrufs bzw. den Flachpreis.
            _mh_kosten = None
            try:
                _mh_kosten = self._bd_mh_material_kosten(
                    industry.kauf_zu_bezahlen(plan), vols)
            except Exception as _e1217b:
                self._log_exception("Multi-Hub: Material aus den Buechern",
                                    str(_e1217b))
            if _mh_kosten is not None and _lctx is None:
                _lctx = {"ladder": {"qty": int(qty or 0)}, "obs": {},
                         "qty": int(qty or 0), "same_qty": True}
            ladder = (_lctx or {}).get("ladder")
            ladder_active = _lctx is not None
            ladder_shorts = []
            self._bd_ladder_shorts = []
            ladder_no_book = []
            # Vorbelegen, damit der Tooltip-Zweig sie IMMER kennt - auch wenn
            # die Ladder gar nicht aktiv ist. Ein NameError haette hier die
            # ganze Kopfzeile gerissen.
            ladder_avg = []
            ladder_unpriced = []
            if ladder_active:
                # Orderbuch-PREISE bleiben aus der Ladder (gecacht, kein neuer
                # Live-Abruf nötig) - aber die benötigten MENGEN kommen LIVE aus
                # dem gerade frisch berechneten `plan`. Sonst bleibt die Menge
                # (und damit der Materialpreis) auf dem Stand von "Neu
                # berechnen" eingefroren, obwohl sich die Menge mit jedem
                # Decryptor-Wechsel (andere ME) ändert - genau das führte dazu,
                # dass "Beste Wahl" nicht den wirklich profitabelsten Decryptor
                # traf, weil die Kopfzeile dessen Materialersparnis ignorierte.
                _obs = _lctx["obs"]
                if _mh_kosten is not None and _obs is None:
                    _obs = {}
                if _obs is not None:
                    # Warnungen MIT der Summe holen: sie gelten fuer die
                    # gerade angezeigte Menge, nicht fuer die des Abrufs.
                    # Sonst zeigte eine bei Menge 20 geholte Ladder die
                    # Tiefen-Warnung von Menge 20 neben den Kosten fuer
                    # Menge 200.
                    _avg_map = ((getattr(self, "_bd_opts", None) or {})
                                .get("average_prices") or {})
                    _ldet = industry.ladder_detail_for_buy(
                        (_mh_kosten["ohne_buch"] if _mh_kosten is not None
                         else industry.kauf_zu_bezahlen(plan)), _obs,
                        self._bd_pricemap.get, _avg_map.get)
                    mat_ladder = _ldet["mat_cost"]
                    ladder_shorts = _ldet["short_materials"]
                    if _mh_kosten is not None:
                        mat_ladder += _mh_kosten["mat_cost"]
                        ladder_shorts = (list(ladder_shorts or [])
                                         + list(_mh_kosten["short_materials"]))
                    ladder_no_book = _ldet["no_book"]
                    # (emm1436) FEHLENDE BUECHER NACHLADEN: der Abruf beim
                    # Oeffnen kennt nur die Kaufliste der ROHEN Rechnung;
                    # kauft der gezeigte Plan weitere Materialien (Auto-
                    # Bauplan, Reprocessing, andere Menge), hatten sie kein
                    # Buch und liefen zum Flachpreis.
                    # (emm1450) ... und die Buecher der GEBAUTEN Teile, die
                    # guenstiger zu kaufen sein koennten (`_bd_gebaut_buch_ids`)
                    # - sonst sieht der Teil-Kauf ihre Orders nie.
                    _mehr1450 = []
                    if _frozen_plan is None and _mh_kosten is None:
                        _mehr1450 = self._bd_gebaut_buch_ids(
                            plan, type_id, _pfn, _plan_fp, _obs)
                        # (emm1577) ... und die Erze, die infrage kommen
                        _mehr1450 = list(_mehr1450 or []) + [
                            _i1577 for _i1577 in ((plan.get("reprocess") or {})
                                                  .get("buch_ids") or ())
                            if _i1577 not in _obs]
                    if (_frozen_plan is None and _mh_kosten is None
                            and (ladder_no_book or _mehr1450)):
                        self._bd_buecher_nachladen(
                            list(ladder_no_book or []) + list(_mehr1450),
                            qty, dlg,
                            lambda: self._bd_rebuild_oder_sammeln("buecher"))
                    ladder_avg = _ldet.get("avg_priced") or []
                    ladder_unpriced = _ldet.get("unpriced") or []
                else:
                    mat_ladder = float(ladder.get("mat_cost_ladder", 0.0) or 0.0)
                    ladder_shorts = list(ladder.get("short_materials") or [])
                # Orderbuchpreise sind OHNE Fracht - mit "Fracht entscheidet
                # mit" gehoert der Frachtanteil dazu, sonst fehlt er in
                # Gesamtkosten und Gewinn (Material-Zeile zieht ihn unten ab).
                if (plan or {}).get("tiefe") is not None:
                    # (emm1432) DER PLAN TRAEGT DIE TIEFE SCHON - seine
                    # Materialsumme (Buecher + Fracht-im-Preis) ist die EINE
                    # Zahl; sonst stuenden Kopf und Kosten je Endprodukt
                    # aus zwei Rechnungen nebeneinander.
                    mat_ladder = float(plan.get("mat_cost") or 0.0)
                elif _fr_rate > 0:
                    mat_ladder += _fr_in_mat
                elif _mh_kosten is not None and _fr_in_mat > 0:
                    # (emm1217) hub-eigener Frachtsatz OHNE globalen Satz:
                    # auch er steckt bei "Fracht entscheidet mit" im
                    # Material (Landepreise) - die Buecher sind roh.
                    mat_ladder += _fr_in_mat
                # FUER DEN MATERIALIEN-TAB (Nutzer 18.09.2026: "was passiert,
                # wenn in Jita etwas ausverkauft ist?"): die Knappheit stand
                # nur als Zahl im Tooltip der Baukosten. Der Tab nennt jetzt
                # die Materialien mit "da / gebraucht".
                self._bd_ladder_shorts = list(ladder_shorts or [])
                try:
                    self._knappheit_nachziehen(names)
                except Exception as _kn_err:
                    self._log_exception("Bauplan: Knappheitszeile", str(_kn_err))
                live_job = float((plan or {}).get("job_cost", 0.0) or 0.0)
                live_inv = float((plan or {}).get("inv_cost", 0.0) or 0.0)
                # WICHTIG: der Bestand darf hier NICHT fehlen - dieser Zweig
                # baut total/per komplett neu auf und wuerde ihn sonst
                # stillschweigend auf 0 setzen. Dieselbe Bewertung wie oben:
                # Ersatzkosten aus dem Plan, nicht der Kaufpreis.
                total = mat_ladder + live_job + live_inv + stock_cost
                # RUECKLAEUFER-GUTSCHRIFT (Weg A) auch hier abziehen - dieser
                # Zweig baut `total` neu auf und liess sie weg (Nutzer-Befund
                # 19.09.2026: Plan mit Unrefined 139.8 statt 127.6 M je Stueck,
                # obwohl jede Wahl in der Diagnose guenstiger war; die 435 M
                # Gutschrift fehlten nur in der Summe nach "Recalculate").
                total -= float(((plan or {}).get("reprocess") or {}).get(
                    "ruecklaeufer_wert") or 0.0)
                per = total / qty if qty else total
            # SELBSTPRUEFUNG (emm1222) - nur Protokoll, rechnet nichts um:
            # gehen die Gesamtkosten in ihren Teilen auf, und passt das
            # Material des Plans zu den Buechern der Kauf-Hubs?
            if plan and _frozen_plan is None:
                try:
                    self._bd_selbstpruefung_geld(
                        plan, total,
                        (mat_ladder if ladder_active else None),
                        stock_cost, _mh_kosten is not None)
                except Exception as _e1222:
                    self._log_exception("Self-check: totals", str(_e1222))
            # BUY-MODUS (emm1258 als reine Ansicht gebaut, seit emm1445 die
            # EINKAUFSART des Plans): der Plan ist dann schon mit
            # Buy-Order-Preisen gerechnet (`BuyOrderPreis` als Preisfunktion,
            # oben in rebuild) - `total` IST die Buy-Summe. Hier entsteht nur
            # noch die AUSKUNFT dazu (`_bd_bo_info`: welche Posten ueber eine
            # Order laufen, was dieselbe Liste im Sofortkauf kostete, welche
            # Orders weit unter dem Sell-Preis liegen) und der Stand der
            # Pille. Eingefrorener Plan: der Modus steht im Schnappschuss
            # (`frozen["buy_modus"]`).
            self._bd_bo_info = None
            _fbo1444 = ((getattr(self, "_bd_frozen", None) or {})
                        .get("buy_modus") if _frozen_plan is not None
                        else None)
            if _frozen_plan is not None and isinstance(_fbo1444, dict):
                # IM BUY-MODUS EINGEFROREN (emm1444/1445): der Einkauf ueber
                # Buy-Orders steht fest, die Pille steht auf Buy (gesperrt).
                # Die Kosten kommen aus dem SCHNAPPSCHUSS selbst (er ist
                # mit Buy-Order-Preisen gerechnet) - nicht aus einer
                # daneben gemerkten Zahl, die beim Herausnehmen eines
                # Endprodukts stehen bliebe.
                self._bd_buy_ansicht = True
                _bo1258 = dict(_fbo1444)
                _bo1258["total"] = total
                _bo1258["total_sell"] = None
                _bo1258.pop("mat", None)
                self._bd_bo_info = _bo1258
            elif _frozen_plan is not None:
                self._bd_buy_ansicht = False
            elif _buy_modus1445 and plan:
                # AUSKUNFT ZUM BUY-MODUS: welche Posten ueber eine Buy-Order
                # laufen, welche beim Sell-Preis bleiben, und was dieselbe
                # Liste im Sofortkauf (ohne Markttiefe) kosten wuerde. Die
                # KOSTEN selbst stehen schon in `total` - der Plan ist mit
                # der Buy-Preisfunktion gerechnet.
                try:
                    _bo1258 = self._bd_buy_ansicht_material(plan)
                except Exception as _e1258:
                    _bo1258 = None
                    self._log_exception("Build plan: buy order view",
                                        str(_e1258))
                if _bo1258 is not None:
                    _sell_mat1445 = 0.0
                    for _t1445, _q1445b in industry.kauf_zu_bezahlen(
                            plan).items():
                        _sell_mat1445 += float(_q1445b or 0) * float(
                            self._bd_pricemap.get(_t1445) or 0.0)
                    _bo1258["total_sell"] = (total - float(_bo1258["mat"])
                                             + _sell_mat1445)
                    _bo1258["total"] = total
                    # Namen fuer den Mouseover (die Pille kennt sie nicht).
                    _bo1258["weit_namen"] = [
                        str((names or {}).get(_w1445[0]) or _w1445[0])
                        for _w1445 in (_bo1258.get("weit") or [])[:3]]
                    self._bd_bo_info = _bo1258
            self._bd_buy_pille_stil(_frozen_plan is not None)
            # (emm1445) Was danach RECHNET oder GEMERKT wird (Mindestpreis,
            # Tiefenvergleich, Fenster-Stand der Plan-Karte), nimmt die
            # Kosten DES MODUS - emm1272 hielt hier die Sell-Kosten fest,
            # als "Buy" noch eine reine Ansicht war.
            _total_fest1272 = total
            # Aufklapp-Zustand merken, damit er bei Mengen-Änderung erhalten bleibt
            _was_exp = set()
            _da1469 = set()          # Items, die eine Zeile haben

            def _collect_exp(item):
                t = item.data(0, Qt.UserRole)
                if t is not None:
                    _da1469.add(int(t))
                    if item.isExpanded():
                        _was_exp.add(int(t))
                for i in range(item.childCount()):
                    _collect_exp(item.child(i))
            for i in range(tw.topLevelItemCount()):
                _collect_exp(tw.topLevelItem(i))
            # (emm1469) Aufgeklapptes unter einer zugeklappten Zeile hat
            # gerade keine Zeile - das Gemerkte gilt weiter.
            _was_exp |= (_faul["exp"] - _da1469)
            # --- Rezept-Baum (Struktur, pro Stück) ---
            _zb1145 = _t1139.monotonic()      # emm1145: Baum-Zeit messen
            tw.blockSignals(True)
            tw.clear()
            _tree = tree_ref["tree"]
            # (emm1469) Grosse Baeume entstehen beim Aufklappen. Nicht, wenn
            # gespeicherte Haken darauf warten (die gehoeren an jede Zeile).
            _faul["offen"].clear()
            _faul["esi"] = None
            _faul["exp"] = set(_was_exp)
            _faul["an"] = (not getattr(self, "_bd_restore_checked", None)
                           and _baum_zeilen(_tree) >= self.BAUM_FAUL_AB)
            cost = _tree["per_unit"]
            oq = _tree.get("output_qty", 1) or 1
            rr = int(-(-qty // oq))
            root_act = (_txt("BUILD \u00b7 {n} run") if rr == 1
                        else _txt("BUILD \u00b7 {n} runs")).format(n=rr)
            _rmr = (getattr(self, "_bd_rig_me_map", {}) or {}).get(type_id, 0)
            if False and _rmr:
                root_act += f"  · Rig \u2212{_rmr:.1f}%"
            root = QTreeWidgetItem([name + _txt("  (end product)"), fmt(qty), root_act,
                                    isk(cost, suffix=False), isk(cost * qty, suffix=False)])
            root.setData(0, Qt.UserRole, type_id)
            root.setFlags(root.flags() | Qt.ItemIsUserCheckable)
            root.setCheckState(0, Qt.Unchecked)
            root.setForeground(0, QColor(theme.AMBER))
            root.setForeground(2, QColor(theme.AMBER))
            tw.addTopLevelItem(root)
            # NACH KATEGORIE SORTIEREN + ANSCHREIBEN (Nutzer: "man erkennt
            # nicht, was welcher Kategorie angehoert, da fehlt mir
            # Uebersicht"). Die Reihenfolge folgt der Bau-Logik: erst die
            # Komponenten, dann Reaktionen, ganz zum Schluss das, was man nur
            # noch einkauft (Mineralien, T1-Huellen). Der Rezeptbaum
            # DARUNTER bleibt unveraendert - nur die oberste Ebene wird
            # geordnet, sonst waere es kein Rezept mehr.
            _rp = getattr(self._bd_recipes, "reaction_products", None) or set()
            _p2b = getattr(self._bd_recipes, "product_to_bp", None) or {}

            # FUEL und TOOLS als eigene Gruppen (Nutzer-Vorgabe) - dieselbe
            # Einteilung wie im Materialien-Baum, damit nicht zwei Schemata
            # nebeneinander laufen. Quelle ist wieder `_category_key`.
            _cm_rt = industry.item_category_map() or {}
            _gm_rt = (getattr(self, "_bd_groups", None)
                      or getattr(self, "_bd_groups_cache", None) or {})

            def _cat_of(_tid):
                if _tid in _rp:
                    # de_scan4: aus - interner SCHLUESSEL (Kategorie/Stufe/Dict), Anzeige uebersetzt woanders
                    return (4, "Reaktion")
                    # de_scan4: an
                _inf = _cm_rt.get(_tid)
                try:
                    _k = self._category_key(_tid, _gm_rt.get(_tid, ""), False,
                                            _inf[0] if _inf else None,
                                            _inf[2] if _inf else None)
                except Exception:
                    _k = None
                if _k == "t1_hulls":
                    # de_scan2: aus  (Kategorie-SCHLUESSEL, Anzeige via _kategorie_anzeige)
                    return (2, "H\u00fcllen")   # Kategoriename, kein Anzeigetext
                    # de_scan2: an
                if _k == "fuel_blocks":
                    return (3, "Fuel")
                if _k == "tools":
                    return (5, "Tools")
                # Planetary Interaction - eigene Gruppe, s. _fill_material_tab.
                if _inf and _inf[0] in (41, 43):
                    return (6, "PI")
                if _tid in _p2b:
                    # de_scan4: aus - interner SCHLUESSEL (Kategorie/Stufe/Dict), Anzeige uebersetzt woanders
                    return (1, "Komponente")
                    # de_scan4: an
                # Gleiche Aufteilung wie im Materialien-Tab, gleiche Quelle.
                # "noch nicht aufgeloest" bekommt einen EIGENEN Rang: die
                # Koepfe werden je Rang angelegt - mit demselben Rang wie
                # "Rohstoffe" stuenden unaufgeloeste Items unter einem
                # Rohstoffe-Kopf, und die Markierung waere wieder eine
                # Behauptung.
                _rg = self._bd_rohstoff_gruppe(_gm_rt.get(_tid, ""))
                # de_scan4: aus - interner SCHLUESSEL (Kategorie/Stufe/Dict), Anzeige uebersetzt woanders
                return ({"Mineralien": 7, "Mond-Materialien": 8,
                         "Rohstoffe": 9}.get(_rg, 10), _rg)
                # de_scan4: an
            _cat_col = {1: theme.CYAN, 2: theme.AMBER, 3: theme.GREEN,
                        4: theme.VIOLET, 5: theme.AMBER, 6: theme.CYAN,
                        7: theme.MUTED, 8: theme.VIOLET, 9: theme.MUTED,
                        10: theme.MUTED}
            _kids = sorted(
                _tree["components"],
                key=lambda _c: (_cat_of(_c.get("type_id"))[0],
                                names.get(_c.get("type_id"), "")))
            # ECHTE GRUPPEN statt nur Etiketten am Item (Nutzer: "Kategorien
            # ... wie im Materialien Tab"). Vorher stand die Kategorie als
            # "  · Komponente" hinter dem Namen und die erste Zeile je Rang war
            # fett - man musste die Zugehoerigkeit Zeile fuer Zeile ablesen.
            # Jetzt: ein Kopfknoten je Kategorie, die Items haengen darunter.
            # Die Sortierung nach Rang (_kids oben) bleibt die Reihenfolge der
            # Koepfe - EINE Quelle fuer Reihenfolge und Gruppierung.
            _headers = {}
            for c in _kids:
                _rank, _lbl = _cat_of(c.get("type_id"))
                _hdr = _headers.get(_rank)
                if _hdr is None:
                    _hdr = QTreeWidgetItem([self._kategorie_anzeige(_lbl), "", ""])
                    root.addChild(_hdr)
                    _hf = _hdr.font(0); _hf.setBold(True); _hdr.setFont(0, _hf)
                    _hdr.setForeground(0, QColor(_cat_col.get(_rank, theme.MUTED)))
                    # Kein Haken am Kopf: er ist kein Material, das man
                    # "erledigt" abhaken koennte.
                    _hdr.setFlags(_hdr.flags() & ~Qt.ItemIsUserCheckable)
                    _hdr.setToolTip(0, _txt("Category: ") + self._kategorie_anzeige(_lbl))
                    _headers[_rank] = _hdr
                add_node(_hdr, c, rr, eltern_tid=type_id)
                _it = _hdr.child(_hdr.childCount() - 1)
                _it.setToolTip(0, (_it.toolTip(0) + "\n" if _it.toolTip(0)
                                   else "") + _txt("Category: ") + self._kategorie_anzeige(_lbl))
            for _rank, _hdr in _headers.items():
                # Anzahl in den Kopf - so sieht man zugeklappt, wie viel
                # dahintersteckt.
                _hdr.setText(0, f"{_hdr.text(0)}   ({_hdr.childCount()})")
                _hdr.setExpanded(True)
            # KOMPRIMIERTES ERZ (1.0.9, Weg B; Nutzer 19.09.2026: "Rezept-
            # Struktur hat keine Eintragsmoeglichkeit fuer Ore"): das Erz ist
            # kein Rezept-Bestandteil, deshalb stand es nirgends im Baum. Ein
            # eigener Kopf unter den Kategorien: je Erz Menge, was es liefert,
            # Ausbeute. Zeilen sind Anzeige, kein Haken (nichts zu "erledigen").
            _rp_tree = (plan_ref.get("plan") or {}).get("reprocess") or {}
            _erz_steps = [_s for _s in (_rp_tree.get("schritte") or [])
                          if _s.get("art") != "unrefined"]
            if _erz_steps:
                # de_scan5: aus - Kategorie-SCHLUESSEL, Anzeige via _kategorie_anzeige
                _ehdr = QTreeWidgetItem([self._kategorie_anzeige("Erz")
                                         + f"   ({len(_erz_steps)})", "", ""])
                # de_scan5: an
                root.addChild(_ehdr)
                _ehf = _ehdr.font(0); _ehf.setBold(True); _ehdr.setFont(0, _ehf)
                _ehdr.setForeground(0, QColor(theme.GREEN))
                _ehdr.setFlags(_ehdr.flags() & ~Qt.ItemIsUserCheckable)
                _ehdr.setToolTip(0, _txt("Compressed ore the plan buys instead of "
                                         "minerals \u2013 reprocessed at {struct}.").format(
                    struct=str(_rp_tree.get("struct") or "")))
                for _s in _erz_steps:
                    _eid = int(_s.get("erz") or 0)
                    # NUR NOCH DIE HANDLUNG (emm1797, Nutzer 28.12.2026:
                    # "reprocess anzeige wieviel man bekommt ... ausgeblendet
                    # werden sonst verwirrt das nur, lieber bei Mouseover").
                    # Mengen und Ausbeute stehen im Hinweis der ganzen Zeile.
                    _eact = "\u267b " + _txt("reprocess")
                    _etip = _txt("Reprocessing gives for this plan "
                                 "({pct} % yield):\n{out}").format(
                        out="\n".join(
                            f"  {int(_q):,}".replace(",", "'") + " " + names.get(_m, f"#{_m}")
                            for _m, _q in sorted((_s.get("deckt") or {}).items())),
                        pct=f"{float(_s.get('ausbeute') or 0) * 100.0:.1f}")
                    if _s.get("gratis"):
                        _eact = _txt("on blacklist \u2013 provided, not bought") + "  \u00b7  " + _eact
                    _eit = QTreeWidgetItem([names.get(_eid, f"#{_eid}"),
                                            fmt(int(_s.get("menge") or 0)), _eact])
                    _eit.setData(0, Qt.UserRole, _eid)
                    _eic = self._table_icon(_eid)
                    if _eic:
                        _eit.setIcon(0, _eic)
                    _eit.setFlags(_eit.flags() & ~Qt.ItemIsUserCheckable)
                    _eit.setTextAlignment(1, Qt.AlignRight | Qt.AlignVCenter)
                    _eit.setForeground(0, QColor(_TIER_COLORS[1]))
                    _eit.setForeground(2, QColor(theme.GREEN))
                    for _sp in range(3):
                        _eit.setToolTip(_sp, _etip)
                    _ehdr.addChild(_eit)
                _ehdr.setExpanded(True)
            # STANDARD-AUFKLAPPZUSTAND, explizit und in EINER Richtung gesetzt
            # (Nutzer: "so standardmaessig ausgeklappt wie im Bild"):
            #   Endprodukt auf  ->  Kategorie-Koepfe auf  ->  alles darunter zu.
            # Vorher wurde das an drei Stellen nebenbei gesetzt (root hier, die
            # Koepfe in ihrer Schleife, die Items gar nicht) - und ob ein
            # setExpanded VOR dem Aufklappen des Elternteils haengenbleibt, ist
            # Qt-Reihenfolgeglueck. Jetzt einmal am Ende, deterministisch.
            root.setExpanded(True)

            def _collapse_below(_it):
                for _i in range(_it.childCount()):
                    _c = _it.child(_i)
                    _c.setExpanded(False)
                    _collapse_below(_c)
            for _hdr in _headers.values():
                _collapse_below(_hdr)      # Materialien und ihre Unterbaeume zu
                _hdr.setExpanded(True)     # der Kopf selbst auf
            restore = getattr(self, "_bd_restore_checked", None)
            if restore:
                def _apply_check(item):
                    t = item.data(0, Qt.UserRole)
                    if t is not None and int(t) in restore:
                        item.setCheckState(0, Qt.Checked)
                        f = item.font(0); f.setStrikeOut(True)
                        for cc in range(tw.columnCount()):
                            item.setFont(cc, f)
                    for i in range(item.childCount()):
                        _apply_check(item.child(i))
                for i in range(tw.topLevelItemCount()):
                    _apply_check(tw.topLevelItem(i))
                self._bd_restore_checked = None      # nur einmal anwenden
            # ESI-Live-Jobs: Items, die laut zuletzt geladenen ESI-Daten (\u201e\U0001F504
            # Live-Jobs laden\u201c im Bau-Kalender) GERADE von einem deiner Bau-/
            # Reaktions-Charaktere gebaut werden, automatisch markieren \u2013 nicht
            # nur einmalig wie restore, sondern bei JEDEM rebuild() (Menge \u00e4ndern
            # etc.), da sich die Live-Daten unabh\u00e4ngig \u00e4ndern k\u00f6nnen.
            _esi_ids = set()
            _live_jobs = self.settings.get("bau_live_jobs", []) or []
            if _live_jobs:
                _relevant_chars = set()
                _cmap_bc = {c["character_id"]: (c.get("character_name") or str(c["character_id"]))
                           for c in store.list_characters()}
                for _cid in (set(self.settings.get("bau_build_chars", []) or []) |
                            set(self.settings.get("bau_end_chars", []) or []) |
                            set(self.settings.get("bau_reaction_chars", []) or [])):
                    _relevant_chars.add(_cmap_bc.get(_cid, str(_cid)))
                for _jb in _live_jobs:
                    if _jb.get("char") in _relevant_chars and _jb.get("product_type_id"):
                        _esi_ids.add(int(_jb["product_type_id"]))
            if _esi_ids:
                def _apply_esi(item):
                    t = item.data(0, Qt.UserRole)
                    if t is not None and int(t) in _esi_ids:
                        # DURCHSTREICHEN nur bei Zwischenstufen: dort heisst es
                        # "laeuft schon, nicht nochmal einplanen". Auf dem
                        # ENDPRODUKT las es sich, als waere der ganze Plan
                        # ungueltig (Nutzer-Meldung) - dabei ist genau das das
                        # Item, das man bauen WILL. Dort nur einfaerben und im
                        # Tooltip sagen, was los ist.
                        # BUENDEL: JEDES ENDE IST EIN ENDPRODUKT (Nutzer-
                        # Befund 21.09.2026, Screenshot "warum ist Flycatcher
                        # violett?"). `== type_id` trifft beim Multi-Bauplan
                        # NIE zu - dort ist `type_id` die Buendel-ID (-1).
                        # Folge: ein Ende, fuer das gerade ein Job laeuft,
                        # wurde wie eine ZWISCHENSTUFE behandelt -
                        # durchgestrichen ("laeuft schon, nicht nochmal
                        # einplanen") und mit dem falschen Tooltip. Bei dem
                        # Item, das man bauen WILL, ist das die falsche
                        # Aussage - genau deshalb gibt es die Unterscheidung.
                        # In Schritt 2 (19.09.2026) wurde diese Frage ueberall
                        # auf `_bd_enden` umgestellt; diese eine Stelle wurde
                        # dabei uebersehen.
                        _is_root = (int(t) == int(type_id)
                                    or int(t) in self._bd_enden(type_id))
                        if not _is_root:
                            f = item.font(0); f.setStrikeOut(True)
                            for cc in range(tw.columnCount()):
                                item.setFont(cc, f)
                        for cc in range(tw.columnCount()):
                            item.setForeground(cc, QColor(theme.VIOLET))
                        item.setToolTip(0, (
                            _txt("\u23f3 A job for this item is running per ESI right "
                                 "now.\nThis is your end product \u2013 the plan stays "
                                 "valid. Just check whether you really want to build "
                                 "MORE.")
                            if _is_root else
                            _txt("\u23f3 Running per ESI right now (live jobs) \u2013 do "
                                 "not plan it extra.")))
                    for i in range(item.childCount()):
                        _apply_esi(item.child(i))
                for i in range(tw.topLevelItemCount()):
                    _apply_esi(tw.topLevelItem(i))
                _faul["esi"] = _apply_esi        # emm1469: spaetere Zeilen
            if _was_exp:                              # Aufklapp-Zustand wiederherstellen
                def _apply_exp(item):
                    t = item.data(0, Qt.UserRole)
                    if t is not None and int(t) in _was_exp:
                        _kinder_bauen(item)      # emm1469
                        item.setExpanded(True)
                    for i in range(item.childCount()):
                        _apply_exp(item.child(i))
                for i in range(tw.topLevelItemCount()):
                    _apply_exp(tw.topLevelItem(i))
            tw.blockSignals(False)
            self._bd_baum_s = _t1139.monotonic() - _zb1145
            # --- Bau-Reihenfolge (von unten nach oben) ---
            # --- Bau-Reihenfolge, kategorisiert (Jobs to Run) ---
            from collections import defaultdict as _dd
            bo_tree.clear()
            seq = (plan or {}).get("build_seq", [])
            surp = (plan or {}).get("surplus", {})
            groups = getattr(self, "_bd_groups", {})
            rp = self._bd_recipes.reaction_products
            # --- Invention ZUERST (eigener Slot, blockiert keine Bau-/Reaktions-
            # Slots) - eigene Kategorie oben in der Liste, separat von der
            # normalen Fertigung des Items (die bleibt zusätzlich in ihrer
            # üblichen Kategorie stehen, z.B. Endprodukt/Components). Menge kommt
            # aus self._bd_invention_needs (vom Invention-Tab live gepflegt).
            inv_needs = getattr(self, "_bd_invention_needs", None) or {}
            inv_rows = []
            for tid, _runs in seq:
                bp = self._bd_recipes.product_to_bp.get(tid)
                if not bp or not self._bd_recipes.invention_for_bpc.get(bp[0]):
                    continue
                need = inv_needs.get(bp[0]) or {}
                inv_rows.append((tid, need.get("attempts"), need.get("successes_needed")))
            if inv_rows:
                _n_jobs = len(inv_rows)
                inv_parent = QTreeWidgetItem([
                    _txt("Invention ({n} jobs)").format(n=_n_jobs),
                    "", "", ""])
                inv_parent.setToolTip(0, _txt("Own slot (science) - blocks no build/reaction "
                                              "slots. Can be scheduled first/in parallel."))
                inv_bg = QColor(theme.CYAN); inv_bg.setAlpha(38)
                ipf = inv_parent.font(0); ipf.setBold(True)
                ipf.setPointSize(ipf.pointSize() + 1)
                inv_parent.setFont(0, ipf)
                for col in range(4):
                    inv_parent.setBackground(col, QBrush(inv_bg))
                inv_parent.setForeground(0, QColor(theme.CYAN))
                bo_tree.addTopLevelItem(inv_parent)
                for tid, attempts, succ in inv_rows:
                    att_txt = f"{attempts:,}".replace(",", "'") if attempts else "\u2013"
                    succ_txt = f"{succ:,}".replace(",", "'") if succ else "\u2013"
                    ich = QTreeWidgetItem([
                        res["names"].get(tid, f"#{tid}") + _txt(" \u2013 invention attempts"),
                        att_txt, succ_txt, "\u2013"])
                    ich.setToolTip(0, _txt("Attempts (column \u201eRuns\u201c) \u00b7 required successes "
                                           "(column \u201eUnits\u201c) - details/decryptor choice in "
                                           "the Invention tab."))
                    for col in (1, 2, 3):
                        ich.setTextAlignment(col, Qt.AlignRight | Qt.AlignVCenter)
                    inv_parent.addChild(ich)
                inv_parent.setExpanded(False)
            # Stufen-Map aus der echten Rezept-Kette (Stufe 1 = Produkt geht in
            # weitere Reaktion, Stufe 2 = geht direkt in den Bau). Einmal je
            # Bauplan berechnet und gecacht.
            stage_map = getattr(self, "_bd_reaction_stages", None)
            if stage_map is None:
                try:
                    stage_map = industry.reaction_stage_map(self._bd_recipes)
                except Exception:
                    stage_map = {}
                self._bd_reaction_stages = stage_map

            _enden_kat = self._bd_enden(type_id)   # Buendel: jedes Ende

            def categorize(tid):
                if tid in _enden_kat:
                    return (6, _txt("End product"))
                if tid in rp:
                    st = stage_map.get(tid, 2)
                    if st == 1:
                        return (1, _txt("\u2697 Reactions \u00b7 stage 1 (\u2192 further reaction)"))
                    return (2, _txt("\u2697 Reactions \u00b7 stage 2 (\u2192 build)"))
                g = groups.get(tid, "") or ""
                if "Construction Component" in g:
                    return (4, _txt("Advanced Components"))
                return (5, _txt("Other (fuel blocks, components)"))

            cats = _dd(list)
            for tid, runs in seq:
                cats[categorize(tid)].append((tid, runs))
            for key in sorted(cats.keys()):
                items = cats[key]
                parent = QTreeWidgetItem([key[1] + _txt("   ({n} jobs)").format(n=len(items)), "", "", ""])
                # Dieselben Phasenfarben wie im Runplaner (Reaktionen violett,
                # Komponenten blau, Endprodukt amber) + Hintergrund-Tönung, damit
                # Kategorien wie echte Abschnitte aussehen, nicht wie Tabellenzeilen.
                cat_color = (theme.VIOLET if key[0] <= 3 else
                            theme.AMBER if key[0] == 6 else theme.BLUE)
                cbg = QColor(cat_color); cbg.setAlpha(38)
                pf = parent.font(0); pf.setBold(True); pf.setPointSize(pf.pointSize() + 1)
                parent.setFont(0, pf)
                for col in range(4):
                    parent.setBackground(col, QBrush(cbg))
                parent.setForeground(0, QColor(cat_color))
                bo_tree.addTopLevelItem(parent)
                for tid, runs in items:
                    bp = self._bd_recipes.product_to_bp.get(tid)
                    oqi = (bp[2] if bp else 1) or 1
                    stk = runs * oqi
                    ov = int(round(surp.get(tid, 0)))
                    ch = QTreeWidgetItem([res["names"].get(tid, f"#{tid}"),
                                          f"{runs:,}".replace(",", "'"),
                                          f"{int(stk):,}".replace(",", "'"),
                                          f"{ov:,}".replace(",", "'") if ov else "\u2013"])
                    for col in (1, 2, 3):
                        ch.setTextAlignment(col, Qt.AlignRight | Qt.AlignVCenter)
                    if ov:
                        ch.setForeground(3, QColor(theme.AMBER))
                    parent.addChild(ch)
                parent.setExpanded(False)
            # --- Kopfzeile (Kennzahl-Boxen) ---
            # Groesseres 3D-Render (Nutzer: "mehr wie ein Spiel aussehen").
            # _icon_html_hero faellt automatisch auf das kleine Icon zurueck,
            # wenn es kein Render gibt (Module/Komponenten haben keins).
            st_title.setText(f'{self._icon_html_hero(type_id, size=72)}{name}   '
                             f'<span style="color:{theme.AMBER}; '
                             f'font-size:25px; font-weight:800;">×{qty}</span>')
            st_cost.setText(isk(per))
            st_total.setText(isk(total))
            # AUFSCHLUESSELUNG: seit der Bestand mitzaehlt, ist "Gesamt" nicht
            # mehr dasselbe wie "was ich noch ausgeben muss". Beide Lesarten
            # bleiben ablesbar, statt eine davon still zu verlieren.
            # DIESELBE Zahl wie in `total` und in der Aufschluesselung
            # ("Bestand (Ersatzkosten)"): plan["stock_cost"]. Hier stand
            # zwischenzeitlich der Kaufwert - eine zweite Bewertung desselben
            # Bestands, direkt neben einer Summe, in der sie nicht steckt.
            _sc = float(stock_cost or 0)
            _mc = float((plan or {}).get("mat_cost", 0) or 0)
            _jc = float((plan or {}).get("job_cost", 0) or 0)
            _ic = float((plan or {}).get("inv_cost", 0) or 0)
            _tt = [_txt("Total cost of this build plan:"),
                   "  " + _txt("Material to BUY: ") + isk(_mc)]
            if _sc:
                _tt.append("  " + _txt("Material from STOCK: ") + isk(_sc))
            _tt.append("  " + _txt("Job cost: ") + isk(_jc))
            if _ic:
                _tt.append("  " + _txt("Invention: ") + isk(_ic))
            # WEG A: der Ruecklaeufer senkt die Gesamtkosten, nicht die
            # Einkaufsliste - als eigener Posten sichtbar, nie still.
            _rlw = float(((plan or {}).get("reprocess") or {}).get("ruecklaeufer_wert") or 0.0)
            if _rlw:
                _tt.append("  " + _txt("Returned after reprocessing (credit): ")
                           + "\u2212" + isk(_rlw))
            if _sc:
                _tt += ["",
                        _txt("The stock deliberately counts - it once cost you ISK. "
                             "Valued at REPLACEMENT COST: what it costs you to put "
                             "the unit back, via the cheaper of the two ways (buy OR "
                             "build yourself)."),
                        _txt("You only have to spend fresh: ") + isk(total - _sc)]
                if stock_value > 0 and abs(stock_value - _sc) > 1:
                    _tt.append(
                        _txt("At the pure purchase price it would be {isk} ({pct} %) - "
                             "that difference is other producers' margin and does not "
                             "belong in your cost.").format(
                            isk=isk(stock_value),
                            pct=f"{(stock_value / _sc - 1) * 100:+.1f}"))
            st_total.setToolTip("\n".join(_tt))
            # Bestandsanteil SICHTBAR machen: der Nutzer hielt die gestiegene
            # Summe fuer einen Rechenfehler, weil nirgends stand, wieviel
            # davon aus eigenem Material kommt.
            if _sc:
                st_total.sub_lbl.setText(_txt("of which {isk} from stock").format(isk=isk(_sc)))
                st_total.sub_lbl.setVisible(False)
            else:
                st_total.sub_lbl.setVisible(False)
            # (emm1441) Der Satz zum Teil-Kauf fuer den Mouseover - leer, wenn
            # der Plan nichts teils kauft und teils baut.
            _tk_satz1441 = ""
            if (plan or {}).get("teil_kauf"):
                _tk_satz1441 = _txt(
                    "Build or buy is decided with the order book too: {n} "
                    "item(s) are built from the point where the sell orders "
                    "cost more than building (saves {isk}).").format(
                        n=len(plan.get("teil_kauf") or {}),
                        isk=isk(float(plan.get("teil_kauf_spart") or 0.0)))
            if getattr(self, "_bd_buy_ansicht", False):
                # (emm1445) BUY-MODUS: die Zahl ist mit eigenen Buy-Orders
                # gerechnet - weder Orderbuch-Gruen noch "ohne Markttiefe".
                st_cost.setStyleSheet("font-size:19px; font-weight:700; "
                                      f"color:{theme.AMBER};")
                _cost_src_tip = _txt(
                    "Buy mode: every bought material is priced with your "
                    "own buy order (one tick above the best buy order, plus "
                    "broker fee); where no cheaper buy order exists, at the "
                    "sell price. No market depth.")
            elif ladder_active:
                st_cost.setStyleSheet("font-size:19px; font-weight:700; "
                                      f"color:{theme.GREEN};")
                # (emm1434, Nutzer 14.12.2026: "wo wuerde das im Bauplan
                # stehen die info? machen wir das als mouseover oder so?")
                # WOMIT GERECHNET WIRD, MIT HUB UND UHRZEIT. Den Mouseover an
                # der Baukosten-Zahl gab es schon (gruen = Orderbuch, cyan =
                # Flachpreis) - er nannte aber weder Hub noch Zeit, verwies
                # auf einen Tools-Eintrag, den es nicht mehr gibt, und
                # behauptete beim eingefrorenen Plan "current market scan".
                import time as _t1434
                _lts1434 = float(((_lctx or {}).get("ladder") or {}).get("_ts") or 0)
                _ltip = [_txt("With market depth: every bought material is priced over the real sell orders at {hub}, not at the single cheapest price.").format(
                             hub=self._active_hub_label())
                         + (" " + _txt("Order books from {zeit}.").format(
                             zeit=_t1434.strftime("%H:%M", _t1434.localtime(_lts1434)))
                            if _lts1434 else "")]
                if not (_lctx or {}).get("same_qty", True):
                    # Ehrlich bleiben: die MENGEN sind live, die PREISE stammen
                    # vom letzten Abruf. Das ist der Preis dafuer, dass die
                    # Menge ohne Klick durchrechnet.
                    _ltip.append(
                        _txt("\u2139 Quantities calculated live, order book prices from when the plan was opened (at quantity {qty}). Reopen the plan or use Tools \u2192 \u201eOrder-book exact\u201c for fresh prices.").format(
                                 qty=(_lctx or {}).get('qty')))
                if ladder_shorts:
                    _ltip.append(_txt("\u26a0 {n} material(s) not available at the hub in "
                                      "the full required depth \u2013 rest estimated "
                                      "conservatively at the most expensive known "
                                      "price.").format(n=len(ladder_shorts)))
                if ladder_no_book:
                    _ltip.append(_txt("\u26a0 {n} material(s) only on the shopping list at "
                                      "this quantity \u2013 no order book for them, "
                                      "calculated at the flat price.").format(
                        n=len(ladder_no_book)))
                # NICHTS AM MARKT -> CCP-DURCHSCHNITT (Nutzer, Sitzung 14).
                # Die Zahl ist grob (serverweiter Schnitt ueber ALLE Regionen,
                # kein Hub-Preis) und darf deshalb nicht aussehen wie eine
                # orderbuch-genaue - sie wird hier benannt.
                if ladder_avg:
                    _ltip.append(_txt(
                        "\u26a0 {n} material(s) are currently NOWHERE in the order book "
                        "\u2013 valued at the CCP average price (server-wide average, "
                        "not a hub price). You will probably not find them when "
                        "buying in Jita.").format(n=len(ladder_avg)))
                # KEIN PREIS ZU BEKOMMEN: diese Menge FEHLT in der Summe.
                # Frueher fiel sie still auf 0 und machte den Plan doppelt so
                # guenstig, wie er ist (Nutzer-Befund Sitzung 14).
                if ladder_unpriced:
                    _ltip.append(_txt(
                        "\u26d4 {n} material(s) without ANY price \u2013 neither order "
                        "book nor flat price nor average. These costs are MISSING from "
                        "the total, so the build cost is too low.").format(
                        n=len(ladder_unpriced)))
                if _tk_satz1441:
                    _ltip.append(_tk_satz1441)
                _cost_src_tip = " ".join(_ltip)
            elif _frozen_plan is not None and (plan or {}).get("tiefe") is not None:
                # (emm1434) EINGEFROREN MIT TIEFE: gruen wie die Orderbuch-
                # Zahl - der Schnappschuss traegt sie (emm1432).
                st_cost.setStyleSheet("font-size:19px; font-weight:700; "
                                      f"color:{theme.GREEN};")
                _cost_src_tip = _txt("Frozen with market depth: the material cost includes {mehr} more than the cheapest price \u00d7 quantity.").format(
                    mehr=isk(float((plan.get("tiefe") or {}).get("mehr") or 0.0)))
                if _tk_satz1441:
                    _cost_src_tip += " " + _tk_satz1441
            elif _frozen_plan is not None:
                st_cost.setStyleSheet("font-size:19px; font-weight:700; "
                                      f"color:{theme.CYAN};")
                _cost_src_tip = _txt("Frozen at the cheapest price per material, without a market-depth surcharge. Plans frozen before market depth was built in stay like this until you unfreeze and freeze them again.")
            else:
                st_cost.setStyleSheet("font-size:19px; font-weight:700; "
                                      f"color:{theme.CYAN};")
                _cost_src_tip = _txt("Cheapest price \u00d7 quantity, WITHOUT market depth: the order books are not loaded (no connection, or still loading). They are fetched every time the plan opens; Tools \u2192 \u201eOrder-book exact\u201c fetches them again.")
            plan_ref["transport"] = tinfo
            # Fuer die Kapazitaets-Warnung beim Einkaufswagen: die
            # Transportzeile verschwindet aus der Anzeige, die WARNUNG darf
            # nicht mit ihr verschwinden.
            self._bd_transport = dict(tinfo)
            transport_cost = tinfo["cost"]
            # RUECKFRACHT DER ENDPRODUKTE (emm1146): gepacktes Volumen der
            # GEBAUTEN Enden, in Fuhren, Minimum je Fuhre. Sie gehoert in
            # dieselbe Summe wie die Hinfahrt - und zwar HIER, bevor die
            # Summe fuer die Plan-Karten gemerkt wird (`own_trip_cost`),
            # sonst zeigte die Karte mehr Gewinn als das Fenster.
            self._bd_fracht_end = self._bd_fracht_endprodukte(
                plan, type_id, qty)
            transport_cost = (float(transport_cost or 0.0)
                              + float(self._bd_fracht_end.get("kosten") or 0.0))
            # emm759: die Own-Trip-Summe landet im gespeicherten Plan
            # (gleicher Weg wie die Kosten-Felder, emm757). Die Karten-
            # Schaetzung ("My build plans") kann das Einkaufsvolumen nicht
            # billig nachrechnen - ohne diese Zahl zog sie die eigenen
            # Fahrten NIE ab und lag beim Nutzer 360M zu optimistisch
            # (T1 Battlecruisers, 29.10.2026: Karte 932M, Fenster 769M).
            self._plan_kosten_nachfuehren(
                own_trip_cost=float(transport_cost or 0.0))
            # ZUSATZKOSTEN (Nutzer-Wunsch): einmaliger Betrag fuer den GANZEN
            # Bauplan, z.B. gekaufte BPCs. Wird wie Transport behandelt -
            # gehoert nicht in die Baukosten je Stueck (sonst verzerrt er die
            # Kauf-oder-Bau-Entscheidung jedes Materials), aber sehr wohl in
            # Gewinn und Marge.
            extra_cost = float(self.settings.get("bau_extra_cost", 0) or 0)
            marge = None
            self._bd_marge_stand = None
            fees = 0.0
            # OHNE VERKAUFSPREIS GIBT ES DIESE ZAHLEN NICHT.
            # Nutzer "buyenne", 15.09.2026 (Discord): Hel und Phoenix
            # stuerzten beim Oeffnen ab, Stork und Avalanche nicht. Grund:
            # Capitals haben in Jita praktisch keine Sell-Orders - sind dann
            # auch keine Contract-Preise geladen, bleibt `_sell_eff` leer.
            # Der ganze Gewinn-Block haengt aber an der Bedingung
            # `_sell_eff` (Anker von aa353 - HIER NICHT WOERTLICH
            # hinschreiben, sonst findet die Pruefung den Kommentar statt
            # der Verzweigung und meldet falsch), und die
            # rechte Spalte liest `gross`/`prof` danach BEDINGUNGSLOS:
            #   UnboundLocalError: cannot access local variable 'gross'
            # `marge` und `fees` waren vorbelegt, diese hier wurden beim
            # Nachruesten der Spalte vergessen.
            # KEINE 0 ALS VORGABE: eine 0 im Feld "Gewinn" liest sich wie ein
            # gerechnetes Ergebnis - und das waere eine erfundene Zahl. None
            # macht `_pset` zu einem Strich, so wie der Kopf es ohne Preis
            # auch schon tut. Waechter: b7d in test_bauplan_aufbau.py.
            gross = None
            prof = None
            prof_raw = None
            total_all = None

            def _r(lbl, val, col=None, bold=False):
                """Eine Tooltip-Tabellenzeile: Beschriftung links, Zahl rechts.
                BEWUSST HIER und nicht im Gewinn-Block: der Baukosten-Tooltip
                nutzt ihn ebenfalls, und der wird auch dann gebaut, wenn keine
                Gebuehren anfallen (fees == 0). Im inneren Block definiert
                waere er dort ein NameError."""
                _st = f"color:{col};" if col else ""
                if bold:
                    _st += "font-weight:700;"
                return (f"<tr><td style='padding:1px 10px 1px 0;'>{lbl}</td>"
                        f"<td align='right' style='{_st}'>{val}</td></tr>")

            _hubk = getattr(self, "_bd_sell_hub", None)
            tax, broker, _fee_src = self._fees_for_hub(
                self.settings, getattr(self, "_bd_sell_char", None),
                # emm1006: auch ("struct", id) - dort gilt die eingetragene
                # Gebuehr der Struktur.
                _hubk if isinstance(_hubk, (str, tuple, list)) else None)
            # Verkaufspreis des gewaehlten Hubs, falls schon geholt.
            # WICHTIG: NICHT an `sell` zuweisen! `sell` stammt aus dem
            # umgebenden _show_build_detail; eine Zuweisung hier machte es zur
            # LOKALEN Variable von rebuild() - und der Lesezugriff weiter oben
            # knallte als UnboundLocalError (vom Nutzer gemeldet). Genau die
            # Fehlerklasse, fuer die lint_order.py da ist; sie hat sie in
            # dieser Form (Closure-Shadowing in verschachtelter Funktion)
            # aber nicht erkannt - Pruefung dort nachgeruestet.
            _hp = getattr(self, "_bd_hub_sell_price", None)
            _sell_eff = float(_hp) if _hp else sell
            # BUENDEL: Verkaufswert = Summe Preis x AKTUELLE Menge je Ende.
            # `sell` und `_bd_hub_sell_price` entstanden beim Oeffnen bzw. beim
            # Hub-Wechsel mit den DAMALIGEN Mengen (Befund 26.09.2026, s. o.:
            # Prowler 10 statt 1 aenderte den Gewinn oben nicht). Preise je
            # Ende: vom gewaehlten Hub, sonst aus dem Scan.
            if int(type_id) == industry.BUENDEL_ID and getattr(self, "_bd_buendel_enden", None):
                # NUR WENN DIE HUB-PREISE JE ENDE WIRKLICH DA SIND (emm990,
                # Nutzer-Bild 22.11.2026: Gewinn und Marge "-", "Load contract
                # prices" blinkte). Ein gespeicherter Plan bringt seinen alten
                # `sell_hub_price` mit (`_bd_hub_sell_price`), die Preise JE
                # ENDE aber nicht - mit leerer Karte war der Verkaufswert 0.
                # Dann gilt der Scan, wie der Kommentar oben es zusagt.
                _hubje990 = getattr(self, "_bd_hub_sell_je_ende", None) or {}
                # (emm1590) Ein Ende OHNE Order am Verkaufsort behaelt den
                # Scan-Preis - wie die Tabelle der Endprodukte darunter.
                _scan1590 = getattr(self, "_bd_pricemap", None) or {}
                _je_sell = ({**_scan1590, **_hubje990}
                            if (_hp and _hubje990) else _scan1590)
                _sell_eff = float(self._multi_buendel_verkauf(
                    _je_sell, self._bd_buendel_enden) or 0.0)
            # CONTRACT-PREIS ALS QUELLE (Nutzer, Sitzung 9: "Gewinn ist
            # absoluter Quatsch" - Capitals haben in Jita praktisch keine
            # echten Sell-Orders, ein einzelner Hoffnungspreis stand als
            # Verkaufswert im Kopf). Werkzeuge -> "Contract-Preise laden"
            # setzt _bd_contract_sell; dann gilt der MEDIAN der
            # oeffentlichen New-Eden-Contracts und schlaegt Jita UND
            # Hub-Preis (Median statt Mittelwert wegen Scam-Ausreissern,
            # s. scanner.aggregate_contract_prices).
            # NEUER Name statt Zuweisung an sell_is_contract - das waere
            # exakt die oben dokumentierte Closure-Falle (UnboundLocal).
            _ct9 = getattr(self, "_bd_contract_sell", None)
            if _ct9 and _ct9.get("median"):
                _sell_eff = float(_ct9["median"])
            _ct_active9 = bool(_ct9 and _ct9.get("median")) or sell_is_contract
            # ZIELPREIS: zu welchem St\u00fcckpreis muss/kann ich verkaufen?
            # Auch OHNE Marktpreis sinnvoll - der Mindestpreis h\u00e4ngt nur an
            # den eigenen Kosten. Beim eingefrorenen Plan friert er
            # automatisch mit, weil Baukosten UND Marktpreis aus der
            # eingefrorenen Preistabelle kommen (genau der Nutzer-Fall:
            # "damit ich in 1-2 Wochen wei\u00df, zu welchem Preis ich verkaufen
            # muss").
            try:
                self._note_depth_cost(
                    _total_fest1272 / max(1, int(qty or 1)))
            except Exception:
                pass
            _rec = self._recommended_sell_price(
                _total_fest1272, qty, tax, broker, market_sell=_sell_eff,
                transport_cost=transport_cost, extra_cost=extra_cost)
            if _rec:
                # Nutzer-Vorgabe: die Karte zeigt den MINDESTPREIS (Break-even),
                # nicht den Unterbietungspreis. Das ist die Zahl, unter der
                # man Verlust macht - sie gilt auch noch in zwei Wochen, waehrend
                # der Unterbietungspreis von der Marktlage abhaengt. Der steht
                # jetzt in der Unterzeile bzw. im Tooltip.
                st_target.setText(isk(_rec["break_even"]))
                _frz = bool(getattr(self, "_bd_frozen", None))
                if _rec["can_undercut"] is False:
                    st_target.setStyleSheet(
                        f"font-size:19px; font-weight:700; color:{theme.RED};")
                    # NICHT hier in `_tip` schreiben: die Liste wird erst
                    # WEITER UNTEN gebaut - an dieser Stelle ist `_tip` noch
                    # eine Zeichenkette aus dem umgebenden Code, und
                    # `.insert()` darauf liess jeden Bauplan abstuerzen
                    # (AttributeError: 'str' object has no attribute
                    # 'insert'). Die Warnung wird jetzt gemerkt und nach dem
                    # Aufbau der Liste vorangestellt.
                    _tip_warn = _txt("\u26a0 THE MARKET IS BELOW YOUR MINIMUM PRICE "
                                     "\u2013 at this price you make a loss.")
                    st_target.sub_lbl.setText(
                        _txt("\u26a0 Market is BELOW your minimum price"))
                    st_target.sub_lbl.setVisible(False)
                else:
                    _tip_warn = None
                    st_target.setStyleSheet(
                        "font-size:19px; font-weight:700; color:"
                        + (theme.GREEN if _rec["can_undercut"] else theme.AMBER))
                    st_target.sub_lbl.setText(
                        (_txt("Undercut market: ") + isk(_rec["undercut"]))
                        if _rec["undercut"] is not None else _txt("no market price"))
                    st_target.sub_lbl.setVisible(False)
                _tip = [
                    _txt("Target price per unit for your sell order."),
                    "",
                    _txt("Minimum price (0 profit): ") + isk(_rec['break_even']),
                    "   = (" + _txt("build cost ") + isk(total)
                    + ((" + " + _txt("transport ") + isk(transport_cost))
                       if transport_cost else "")
                    + ") \u00f7 " + _txt("{n} units").format(n=max(1, int(qty or 1))),
                    "   \u00f7 (1 \u2212 " + _txt("{pct} % fees").format(
                        pct=f"{(tax + broker) * 100:.2f}") + ")"]
                if _rec["undercut"] is not None:
                    _tip += ["",
                             _txt("Market (cheapest sell order): ") + isk(_sell_eff),
                             _txt("Undercut: ") + isk(_rec['undercut'])]
                    if _rec["can_undercut"]:
                        _tip.append(
                            _txt("\u2192 You can undercut and earn ")
                            + isk((_rec["undercut"] - _rec["break_even"])
                                  * (1 - tax - broker) * max(1, int(qty or 1)))
                            + _txt(" in total."))
                    else:
                        _tip.append(_txt(
                            "\u2192 Undercutting would only work at a LOSS. The target "
                            "price stays the minimum price \u2013 so you are above the "
                            "market and do not sell for now."))
                else:
                    _tip += ["", _txt("No market price available \u2013 only the minimum "
                                      "price is known.")]
                if _frz:
                    _tip += ["", _txt(
                        "Plan frozen: build cost AND market price come "
                        "from the freeze day \u2013 so this target price no longer "
                        "changes, even if you only get to Jita in two weeks. The "
                        "MARKET there may have moved since; the minimum price still "
                        "applies.")]
                if _tip_warn:
                    _tip = [_tip_warn, ""] + _tip
                st_target.setToolTip("\n".join(_tip))
            else:
                st_target.setText("\u2013")
                st_target.sub_lbl.setVisible(False)
            # STUECKZAHL VOR DIE VERZWEIGUNG (Absturz beim Nutzer, Sitzung 20:
            # "UnboundLocalError: cannot access local variable '_q'").
            # `_q` wurde nur im Zweig MIT Verkaufspreis gesetzt, weiter unten
            # aber immer gebraucht (Kosten je Stueck im Tooltip). Ein Plan
            # ohne Verkaufspreis - bei ihm die Capital-Blaupausen mit "no
            # contract price" - riss das Fenster damit auf.
            _q = max(1, int(qty or 1))
            if _sell_eff:
                st_sell.setText((" " if _ct_active9 else "")
                                + isk(_sell_eff))
                if _ct9 and _ct9.get("median"):
                    _fb9 = int(_ct9.get("from_bundles") or 0)
                    st_sell.setToolTip(
                        _txt("Sale price = MEDIAN of public contracts across all of New "
                             "Eden (Tools \u2192 \u201eLoad contract prices\u201c).\n")
                        + _txt("{n} contract(s)").format(n=int(_ct9.get('count') or 0))
                        + (_txt(", {n} of them derived from bundles").format(n=_fb9) if _fb9
                           else "")
                        + (_txt(" \u00b7 mean: {v}").format(v=isk(_ct9['mean']))
                           if _ct9.get("mean") else "")
                        + (_txt(" \u00b7 range: {lo} \u2013 {hi}").format(
                               lo=isk(_ct9['min']), hi=isk(_ct9['max']))
                           if _ct9.get("min") is not None else "")
                        + _txt("\n\nMedian instead of mean: a few fantasy prices distort "
                               "the mean, not the median. ESI does not see "
                               "alliance-internal contracts."))
                elif sell_is_contract:
                    st_sell.setToolTip(
                        _txt(
                            "No market price available (capital ship) – this is "
                              "the median price from public contracts (load contract "
                              "prices in the capital area of the scanner). Not a "
                              "real market price, only a reference value – "
                              "alliance-internal contracts are not included."))
                # Verkaufsgebühren des Endprodukts abziehen: beim Verkauf per
                # Sell-Order zahlst du Sales Tax + Broker Fee (Materialeinkauf per
                # Multibuy aus Sell-Orders ist gebührenfrei -> nur Verkaufsseite).
                gross = _sell_eff * qty
                self._bd_brutto_stand = gross     # b-Suite: Verkaufswert folgt der Menge
                fees = gross * (tax + broker)
                prof = gross - fees - total - transport_cost - extra_cost
                prof_raw = gross - total - transport_cost - extra_cost  # OHNE Sales Tax/Broker Fee -
                                                                # für Contract-Verkauf/Tausch,
                                                                # wo der Markt umgangen wird.
                total_all = total + transport_cost + extra_cost
                from .mw_helpers import plan_marge_pct as _pmp1090
                marge = _pmp1090(prof, total_all) if total_all else 0.0
                if marge is None:
                    marge = 0.0
                self._bd_marge_stand = marge     # fuer den Multiplan-Vorschlag
                # GEGENRECHNUNG (emm349, Nutzer: "wie damals die doppelt
                # gezaehlten Frachtkosten"): die Bausteine der grossen Zahl
                # fuer die b-Suite, die sie von Hand nachrechnet (b158).
                self._bd_rechnung_stand = {
                    "gross": gross, "fees": fees, "satz": tax + broker,
                    "total": total, "transport": transport_cost,
                    "extra": extra_cost, "profit": prof}
                # (emm1158) ... und im Plan merken: die Karte zeigt sie.
                self._bd_fenster_stand_merken(
                    (prof - (_total_fest1272 - total)
                     if prof is not None else prof),
                    _total_fest1272, gross, fees, extra_cost, transport_cost,
                    plan=plan)
                # MESSZEILE (emm1154) - nur Protokoll, Gegenstueck zu
                # "plan card:" aus der Karten-Schaetzung.
                try:
                    self._log_step(
                        "plan window: total %.0f mat %.0f job %.0f inv %.0f "
                        "stock %.0f | net sell %.0f extra %.0f transport %.0f "
                        "| frozen=%s | freight in mat %.0f ladder=%s"
                        % (float(total or 0),
                           float(plan.get("mat_cost") or 0),
                           float(plan.get("job_cost") or 0),
                           float(plan.get("inv_cost") or 0),
                           float(plan.get("stock_cost") or 0),
                           float(gross or 0) - float(fees or 0),
                           float(extra_cost or 0),
                           float(transport_cost or 0),
                           bool(getattr(self, "_bd_frozen", None)),
                           float(_fr_in_mat or 0), bool(ladder_active))
                        + " no_book=%d" % len(ladder_no_book or []))
                except Exception:
                    pass
                # GEWINN JE ENDPRODUKT ERST HIER (Nutzer-Befund 20.09.2026:
                # "im Profit wirkt es falsch, es muesste mehr Profit sein").
                # Die Karte "Endprodukte" wird weiter oben gefuellt - da sind
                # Verkaufsgebuehren, Fracht und Extrakosten noch gar nicht
                # gerechnet. Ihre Gewinn-Spalte stand deshalb BRUTTO da,
                # waehrend der grosse Gewinn NETTO ist: bei seinem Buendel
                # 287 Mio gegen 164 Mio, die Differenz war genau
                # Steuer+Broker. Zwei Gewinnbegriffe nebeneinander - deshalb
                # traegt die Spalte die Zahlen jetzt von HIER.
                # KEIN ZWISCHENNAME: aa355 verlangt, dass jeder im
                # Gewinn-Block gelesene Name VOR dem Zweig vorbelegt ist -
                # zu Recht (zwei echte Abstuerze, siehe CLAUDE.md). Also
                # direkt ueber self, ohne lokale Variable.
                if getattr(self, "_multi_gewinn_nachziehen", None) is not None:
                    try:
                        self._multi_gewinn_nachziehen(
                            satz=(tax + broker),
                            fracht=(float(transport_cost or 0.0)
                                    - self._bd_fracht_end_kosten()),
                            extra=float(extra_cost or 0.0),
                            fracht_ende=dict((getattr(
                                self, "_bd_fracht_end", None)
                                or {}).get("je_ende") or {}),
                            gesamt=float(total or 0.0))
                    except Exception as _mge:
                        self._log_exception("Multi-Bauplan: Gewinn je Ende",
                                            str(_mge))
                st_profit.setText(isk(prof))
                st_profit.setStyleSheet("font-size:25px; font-weight:700; color:"
                                        + (theme.GREEN if prof >= 0 else theme.RED))
                st_profit_raw.setText(isk(prof_raw))
                st_profit_raw.setStyleSheet("font-size:15px; font-weight:700; color:"
                                            + (theme.MUTED if prof_raw >= 0 else theme.RED))
                # Bezug sichtbar machen: Gewinn PRO STUECK unter dem Gesamtwert,
                # und die Gebuehren als eigene Zahl (bei duennen Margen ist das
                # der groesste Posten und tauchte nirgends auf).
                # Die Geb\u00fchrenzeile gehoert unter den GEWINN, nicht unter
                # den Rohgewinn: dort las sie sich als "ohne Gebuehren, minus
                # Gebuehren" und der Nutzer hielt die Karten fuer
                # widerspruechlich. Jetzt steht bei jeder Karte, worauf sie
                # sich bezieht - und der Abzug dort, wo er wirkt.
                st_profit.sub_lbl.setText(
                    "= " + isk(prof / _q) + _txt(" / unit")
                    + ("   \u2190 " + _txt("after \u2212{fees} fees").format(fees=isk(fees))
                       if fees > 0 else ""))
                st_profit.sub_lbl.setVisible(False)
                if fees > 0:
                    st_profit_raw.sub_lbl.setText(
                        _txt("BEFORE fees \u00b7 = {v} / unit").format(v=isk(prof_raw / _q)))
                    st_profit_raw.sub_lbl.setToolTip(
                        _txt("This card shows the profit BEFORE sales tax and broker fee "
                             "\u2013 relevant when selling via contract or directly to "
                             "players.\n\n{raw}  (before fees)\n\u2212 {fees}  fees "
                             "({pct} % on {gross})\n= {prof}  \u2192 card \u201eTotal "
                             "profit\u201c").format(
                            raw=isk(prof_raw), fees=isk(fees),
                            pct=f"{(tax + broker) * 100:.2f}", gross=isk(gross),
                            prof=isk(prof))
                        + (_txt("\n\nThe fees eat {pct} % of your raw profit.").format(
                               pct=f"{fees / prof_raw * 100:.0f}")
                           if prof_raw > 0 else ""))
                    st_profit_raw.sub_lbl.setVisible(False)
                else:
                    st_profit_raw.sub_lbl.setVisible(False)
                st_profit_raw.setToolTip(_txt(
                    "Profit WITHOUT sales tax + broker fee ({tax}% + {broker}% = {sum}% "
                    "saved) - relevant if you sell/trade via contract or deal directly "
                    "with other players instead of via the market.\n"
                    "Sale proceeds: {gross}\n\u2212 Build cost: \u2212{total}\n"
                    "\u2212 Transport: \u2212{transport}\n= Raw profit: {raw}"
                ).format(tax=f"{tax*100:.2f}", broker=f"{broker*100:.2f}",
                         sum=f"{(tax+broker)*100:.2f}", gross=isk(gross),
                         total=isk(total), transport=isk(transport_cost),
                         raw=isk(prof_raw)))
                # Gebühren transparent machen (der Nutzer wollte sie sehen).
                if fees > 0:
                    # ZU WELCHEM PREIS? Das ist die Frage hinter jedem
                    # Gewinnbetrag, und seit die Karte "Min. Verkaufspreis"
                    # weg ist, stand sie nirgends mehr. Deshalb VORNE:
                    # angenommener Verkaufspreis je Stueck und die
                    # Verlustschwelle darunter.
                    # RICH-TEXT statt Fliesstext: rechtsbuendige Zahlenspalte,
                    # gedaempfte Beschriftungen, Farbe nur da wo sie etwas
                    # bedeutet (Abzuege rot, Ergebnis gruen). Vorher stand
                    # alles in 19px Gruen untereinander - unlesbar.
                    _src_lbl = (_txt("Contract Median") if _ct9 and _ct9.get("median")
                                else _txt("Contract") if sell_is_contract
                                else "Jita Sell")
                    # max-width mitgeben: der zentrale _wrap_tooltips laesst
                    # bereits formatierte Tooltips unangetastet, die
                    # Breitenbegrenzung muss also hier stehen (Test b7b prueft
                    # das fuer ALLE Tooltips - zu Recht rot geworden).
                    _t = [f"<div style='max-width:420px; font-size:13px; "
                          f"color:{theme.TEXT};'>",
                          "<table cellspacing='0' cellpadding='0'>",
                          _r(_txt("Sale price ({src})").format(src=_src_lbl),
                             isk(_sell_eff) + _txt(" / unit"), theme.CYAN, True)]
                    if _rec:
                        _t.append(_r(_txt("Break-even"),
                                     isk(_rec["break_even"]) + _txt(" / unit"), theme.RED))
                        # ZEILE NUR, WENN SIE ETWAS ANDERES SAGT. Der Tick ist
                        # fest 0.01 ISK - bei einem 44-Mio-Item verschwindet
                        # das in der Rundung, und die Zeile behauptete dann,
                        # zum Unterbieten reiche genau der Preis, mit dem
                        # ohnehin gerechnet wird (Nutzer-Fund). Sinnvoll ist
                        # sie nur bei billigen Items, wo 0.01 ISK sichtbar
                        # sind.
                        _und = _rec.get("undercut")
                        if (_rec.get("can_undercut") and _und
                                and isk(_und) != isk(_sell_eff)):
                            _t.append(_r(_txt("To undercut"),
                                         isk(_und) + _txt(" / unit"), theme.AMBER))
                    _t += ["</table>",
                           f"<hr style='border:0; border-top:1px solid {theme.BORDER};'>",
                           "<table cellspacing='0' cellpadding='0'>",
                           _r(_txt("Gross sale proceeds"), isk(gross)),
                           _r(_txt("\u2212 Tax + broker ({pct}%)").format(
                                  pct=f"{(tax + broker) * 100:.2f}"),
                              "\u2212" + isk(fees), theme.RED),
                           _r(_txt("\u2212 Build cost"), "\u2212" + isk(total), theme.RED)]
                    if transport_cost:
                        # Name = Eingabefeld. Steckt der Frachtdienst im
                        # Materialpreis, enthaelt diese Zeile NUR die Pauschale
                        # je Fahrt - dann darf sie auch nicht "Transport"
                        # heissen, sonst sucht man den Frachtdienst hier.
                        _t.append(_r(
                            _txt("\u2212 Own trip") if _fr_in_mat
                            else _txt("\u2212 Freight service + own trip"),
                            "\u2212" + isk(transport_cost), theme.RED))
                    if extra_cost:
                        _t.append(_r(_txt("\u2212 Extra cost"),
                                     "\u2212" + isk(extra_cost), theme.RED))
                    _t += [_r("<b>" + _txt("= Profit") + "</b>", "<b>" + isk(prof) + "</b>",
                              theme.GREEN if prof >= 0 else theme.RED, True),
                           _r(_txt("per unit"), isk(prof / _q), theme.MUTED),
                           "</table></div>"]
                    # TOOLTIP ENTFAELLT (Nutzer): jede Zeile daraus steht jetzt
                    # in der rechten Details-Spalte - Verkaufspreis, Erloes,
                    # Gebuehren, Baukosten, Eigene Fahrt, Zusatzkosten, Gewinn,
                    # Gewinn/Stk, Marge, Verlustschwelle. Ein Mouseover, das
                    # dasselbe nochmal sagt, ist eine zweite Anzeige derselben
                    # Zahlen - und genau daraus sind heute mehrfach Abweichungen
                    # entstanden. `_t` bleibt stehen: den Block bauen mehrere
                    # Stellen mit auf (Zielpreis/Verlustschwelle).
                    st_profit.setToolTip("")
            else:
                st_sell.setText("\u2013")
                st_profit.setText("\u2013")
                st_profit.setStyleSheet("font-size:25px; font-weight:700;")
                st_profit_raw.setText("\u2013")
                st_profit.sub_lbl.setVisible(False)
                st_profit_raw.sub_lbl.setVisible(False)
            # (emm1777) DIE ZAHLEN DER KARTEN, wie sie hier stehen - das
            # Fenster "je Stueck" zerlegt genau sie, rechnet nichts neu.
            self._bd_je_stand = {
                "total": total, "qty": max(1, int(qty or 1)),
                "tid": int(type_id), "name": name, "namen": names,
                "sell": _sell_eff, "prof": prof, "marge": marge,
                "order": bool(getattr(self, "_bd_buy_ansicht", False))}
            try:
                self._bd_je_stueck_auffrischen()
            except Exception as _e1777:
                self._log_exception("Cost and profit per unit", str(_e1777))
            # DER RICHTIGE MOMENT fuer den Contract-Knopf: hier steht fest,
            # ob dieser Plan einen Verkaufspreis hat. Gilt fuer BEIDE Zweige -
            # mit Preis verschwindet der Knopf wieder, auch wenn der Nutzer
            # ihn gerade selbst geladen hat.
            self._bd_contract_knopf(bool(_sell_eff))
            if plan:
                # DIESELBE Rechnung wie die Kopfzeile: ist die Ladder aktiv,
                # steckt in `total` der Orderbuch-Preis, nicht der Flachpreis
                # aus plan["mat_cost"]. Sonst ging die Aufschluesselung nie
                # ganz auf - beim Flycatcher um 3'790 ISK. Klein, aber genau
                # die Differenz, an der man den Bestands-Doppelzaehler
                # gefunden hat: die Details muessen sich addieren lassen.
                mc = mat_ladder if ladder_active else plan.get("mat_cost", 0.0)
                jco = plan.get("job_cost", 0.0)
                ico = plan.get("inv_cost", 0.0)
                if marge is None:
                    st_marge_lbl.setText("")
                    st_marge.setText("\u2013")
                    st_marge.setStyleSheet("font-size:19px; font-weight:700;")
                else:
                    st_marge_lbl.setText(
                        f'<span style="color:{theme.GREEN if marge >= 0 else theme.RED};'
                        f'font-weight:700;">' + _txt("Margin: {v} %").format(v=f"{marge:+.1f}")
                        + '</span>')
                    st_marge.setText(f"{marge:+.1f} %")
                    st_marge.setStyleSheet(
                        "font-size:19px; font-weight:700; color:"
                        + (theme.GREEN if marge >= 0 else theme.RED))
                    st_marge.setToolTip(_txt(
                        "Profit in relation to the total cost (build cost + "
                          "transport).\nPositive = you earn, negative = you are "
                          "paying in."))
                # BAUKOSTEN-AUFSCHLUESSELUNG (Nutzer-Wunsch, analog zum
                # Gewinn-Tooltip): woraus setzen sich die Kosten je Stueck
                # zusammen? Erst hier moeglich - vorher sind mc/jco/ico noch
                # nicht gerechnet. Deshalb wurde die Preisquelle oben nur
                # gemerkt (_cost_src_tip) statt gesetzt; ein frueher gesetzter
                # Tooltip wuerde hier ohnehin ueberschrieben.
                _ct = [f"<div style='max-width:420px; font-size:13px; "
                       f"color:{theme.TEXT};'>",
                       "<table cellspacing='0' cellpadding='0'>",
                       _r(_txt("Material (purchase)"), isk(mc - _fr_in_mat))]
                if _fr_in_mat:
                    _ct.append(_r(_txt("Freight service ({rate} ISK/m\u00b3)").format(
                                      rate=isk(_fr_rate, suffix=False)),
                                  isk(_fr_in_mat), theme.AMBER))
                _ct.append(_r(_txt("Job costs"), isk(jco)))
                if ico:
                    _ct.append(_r("Invention", isk(ico)))
                if stock_cost:
                    _ct.append(_r(_txt("Stock (replacement cost)"), isk(stock_cost),
                                  theme.AMBER))
                # TRANSPORT GEHOERT NICHT IN DIE STUECKKOSTEN - dieselbe
                # Entscheidung wie bei den Zusatzkosten (er faellt einmal fuer
                # den ganzen Plan an, nicht je Stueck). Die Summe hier zaehlte
                # ihn frueher TROTZDEM mit, waehrend die Karte darueber ohne
                # ihn rechnete: 1'571'378'925 im Tooltip gegen 129'281'577 x 12
                # auf der Karte. Zwei Zahlen fuer dieselbe Groesse, direkt
                # nebeneinander (Arbeitsregel 10). Jetzt zeigt der Tooltip
                # exakt das, was die Karte rechnet - und weist Transport und
                # Zusatzkosten darunter separat aus, statt sie zu verstecken.
                _ct += [_r("<b>" + _txt("= total build cost") + "</b>",
                           "<b>" + isk(total) + "</b>", theme.CYAN, True),
                        _r(_txt("\u00f7 {n} units").format(n=_q), isk(total / _q),
                           theme.MUTED),
                        "</table>"]
                _neben = []
                if _fracht_dienst and not _fr_in_mat:
                    # zaehlt hier nur, wenn er NICHT schon im Materialpreis
                    # steckt - sonst stuende er zweimal da
                    _neben.append((_txt("Freight service"), _fracht_dienst))
                if _eigene_fahrt:
                    _neben.append((_txt("Own haul"), _eigene_fahrt))
                if self._bd_fracht_end_kosten():          # emm1146
                    _neben.append((_txt("Freight end products"),
                                   self._bd_fracht_end_kosten()))
                if extra_cost:
                    _neben.append((_txt("Extra costs"), extra_cost))
                if _neben:
                    _ct.append("<table cellspacing='0' cellpadding='0' "
                               "style='margin-top:6px;'>")
                    _ct.append(_r("<i>" + _txt("Once for the whole plan \u2013 NOT "
                                               "per unit:") + "</i>", "", theme.MUTED))
                    for _lbl, _v in _neben:
                        _ct.append(_r(_lbl, isk(_v), theme.MUTED))
                    _ct.append("</table>")
                    _ct.append(
                        f"<div style='color:{theme.MUTED}; margin-top:4px;'>"
                        + _txt("Both come off in the profit tooltip, not here: they "
                               "belong to the plan, not to the single unit. Each row has "
                               "its own input field above: \u201eFreight service\u201c "
                               "(ISK/m\u00b3 \u00d7 volume), \u201eOwn trip\u201c (flat rate "
                               "\u00d7 trips) and \u201eExtra cost\u201c (everything else "
                               "one-off, e.g. bought BPCs).") + "</div>")
                # Steckt der ISK/m3-Satz schon im Materialpreis, sieht man ihn
                # in der Transportzeile NICHT - der Nutzer haelt ihn dann fuer
                # nicht berechnet. Also sagen, wo er steckt.
                if (tinfo or {}).get("rate_in_price"):
                    _ct.append(
                        f"<div style='color:{theme.MUTED}; margin-top:4px;'>"
                        + _txt("The freight service is shown SEPARATELY above but counts "
                               "towards the material cost (\u201eFreight in decision\u201c "
                               "is on, so it takes part in the buy-or-build decision for "
                               "every material). It is therefore inside the unit cost and "
                               "is NOT deducted again below \u2013 the transport row only "
                               "contains the flat rate per own trip.") + "</div>")
                # Gebuehren und Zusatzkosten sind bewusst NICHT dabei: sie
                # gehoeren zum Verkauf bzw. zum Bauplan als Ganzem, nicht zu
                # den Herstellkosten eines Stuecks. Sie stehen im
                # Gewinn-Tooltip.
                # DIE ZAHLEN-TABELLE WIRD NICHT MEHR ALS TOOLTIP GESETZT
                # (Nutzer): sie steht vollstaendig in der linken Details-Spalte.
                # `_ct` wird weiter gebaut - der Block oben ist die Stelle, an
                # der die Aufschluesselung entsteht, und die Tests haengen an
                # ihr; nur die Anzeige als Mouseover entfaellt.
                # WAS BLEIBT: der Hinweis zur PREISQUELLE (Orderbuch-genau vs.
                # Flachpreis, und wie viele Materialien mangels Orderbuch zum
                # Flachpreis gerechnet sind). Der steht in keiner Spalte, und
                # ihn mit wegzuwerfen hiesse, eine Unsicherheit zu verstecken.
                if _cost_src_tip:
                    st_cost.setToolTip(_cost_src_tip)
                else:
                    st_cost.setToolTip("")
                # (emm1434) DERSELBE HINWEIS AN DER ZEILE "Material" der
                # Details - dort sucht man die Zahl, die man mit dem Einkauf
                # vergleicht.
                for _w1434 in (_detail_val_lbls.get("Material"),
                               _detail_caps.get("Material")):
                    if _w1434 is not None:
                        _w1434.setToolTip(_cost_src_tip or "")
                _ct.append("</div>")
                _detail_val_lbls["Material"].setText(
                    isk(mc - _fr_in_mat, suffix=False))
                # (emm1437, Nutzer 14.12.2026 an zwei Bildern Sell/Buy: "wird
                # da wirklich die richtigen Baukosten angezeigt? ich dachte
                # immer es sollte guenstiger sein wenn man selber Buy order
                # erstellt") IN DER BUY-ANSICHT ZEIGT DIE ZEILE DEN BUY-ORDER-
                # WERT: vorher blieb sie beim Sell-Wert stehen, waehrend die
                # Karten und "Total build cost" umschalteten - die Spalte
                # ging nicht mehr auf. NUR ANZEIGE (wie die ganze Ansicht).
                _cap1437 = _detail_caps.get("Material")
                if getattr(self, "_bd_buy_ansicht", False):
                    # (emm1446) Die ZAHL bleibt die des Plans (er ist mit
                    # Buy-Order-Preisen gerechnet) - `_bo["mat"]` bewertete
                    # die Liste ein zweites Mal und liess Erz-Ersparnis und
                    # Rueckfall-Preise aus: die Spalte ging nicht mehr auf.
                    _tip1437 = _txt("Material of the shopping list at buy order prices (one tick above the best buy order) plus broker fee. No market depth: you are the order yourself.")
                    for _w1437 in (_detail_val_lbls["Material"], _cap1437):
                        if _w1437 is not None:
                            _w1437.setToolTip(_tip1437)
                    if _cap1437 is not None:
                        # (emm1450) MIT DER BROKER FEE DER BUY-ORDERS in
                        # Klammern (Nutzer 15.12.2026: "Tax/Broker zeige das
                        # mit klammer in material Buy order") - sie steckt
                        # im Betrag, "Tax + broker" rechts ist der VERKAUF.
                        _brk1450 = float((getattr(self, "_bd_bo_info", None)
                                          or {}).get("broker") or 0.0)
                        _cap1437.setText(
                            _txt("Material (buy orders, incl. {isk} broker fee)")
                            .format(isk=isk(_brk1450, suffix=False))
                            if _brk1450 >= 0.5 else
                            _txt("Material (buy orders)"))
                elif _cap1437 is not None:
                    _cap1437.setText(_txt("Material"))
                # de_scan4: aus - interner SCHLUESSEL (Kategorie/Stufe/Dict), Anzeige uebersetzt woanders
                _frl = _detail_val_lbls["Frachtdienst"]
                # de_scan4: an
                _frl.setText(isk(_fracht_dienst, suffix=False)
                             if _fracht_dienst else "\u2013")
                # DIE m3 STEHEN JETZT DANEBEN (emm545, Nutzer: er musste das
                # Volumen aus dem ISK-Betrag zurueckrechnen, um es mit der
                # Frachtseite zu vergleichen). Die eigene Transport-Zeile
                # bleibt ausgeblendet, solange der Frachtraum reicht - das
                # war seine Vorgabe; die Zahl gehoert aber an den Betrag.
                # de_scan4: aus - interner Dict-Schluessel (siehe _detail_rows)
                _frc = _detail_caps.get("Frachtdienst")
                # de_scan4: an
                if _frc is not None:
                    _frc.setText(
                        _txt("Freight service ({v} m\u00b3)").format(
                            v=f"{_fr_vol:,.0f}".replace(",", "'"))
                        if (_fracht_dienst and _fr_vol > 0)
                        else _txt("Freight service"))
                _frl.setToolTip(
                    _txt("ISK/m\u00b3 x volume of the shopping list. Included in the "
                         "material price (because \u201eFreight in decision\u201c is on) - "
                         "the material row above shows the amount WITHOUT this markup, "
                         "together both give the full material cost. Is NOT deducted "
                         "from the profit again.")
                    if _fr_in_mat else
                    _txt("No ISK/m\u00b3 rate set or \u201eFreight in decision\u201c is "
                         "off."))
                # emm724: Multi-Hub-Fracht je Hub aufschluesseln - dieselben
                # Anteile, aus denen die Summe entstand (keine Nebenrechnung).
                _mh_ant = getattr(self, "_bd_mh_fracht_anteile", None) or {}
                if _mh_ant and (_fracht_dienst or _fr_in_mat):
                    _mh_namen_fr = {_k2: (_l2.get("label") or _k2)
                                    for _k2, _l2 in self._bd_buy_hub_locs()}
                    _zeilen_fr = []
                    for _h3 in sorted(_mh_ant):
                        _m3_h, _isk_h = _mh_ant[_h3]
                        _nm3 = (_txt("scanned hub") if _h3 == "_scanhub"
                                else _mh_namen_fr.get(_h3, _h3))
                        _v3 = f"{_m3_h:,.0f}".replace(",", "'")
                        _zeilen_fr.append(
                            f"{_nm3}: {_v3} m\u00b3 \u2192 {isk(_isk_h)}")
                    _frl.setToolTip((_frl.toolTip() + "\n\n"
                                     + _txt("Multi-Hub freight per hub:")
                                     + "\n" + "\n".join(_zeilen_fr)))
                # de_scan4: aus - interner Dict-Schluessel; die Beschriftung kommt uebersetzt aus _detail_rows
                _detail_val_lbls["Job-Kosten"].setText(isk(jco, suffix=False))
                # de_scan4: an
                # AUFSCHLUESSELUNG (Nutzer: "Index-Anteil, Facility-Tax und
                # SCC einzeln sehen"). Die Teile kommen aus DERSELBEN
                # Rechnung wie die Summe (_job_cost, parts_out) - keine
                # Nebenrechnung fuer die Anzeige (Arbeitsregel 10). Sie
                # stehen NUR hier, die Summe bleibt die einzige Zahl in der
                # Spalte selbst.
                _jcp = (plan.get("job_cost_parts") or {}) if plan else {}
                if any(_jcp.get(_k) for _k in ("index", "tax", "scc")):
                    # de_scan4: aus - interner Dict-Schluessel; die Beschriftung kommt uebersetzt aus _detail_rows
                    _detail_val_lbls["Job-Kosten"].setToolTip(
                    # de_scan4: an
                        "<table cellspacing='0' cellpadding='1'>"
                        + _r("Index-Anteil (EIV \u00d7 System-Index, nach "
                             "Rollenbonus/Cost-Rig)",
                             isk(_jcp.get("index", 0.0)))
                        + _r(_txt("Facility tax (owner)"),
                             isk(_jcp.get("tax", 0.0)))
                        + _r(_txt("SCC surcharge"), isk(_jcp.get("scc", 0.0)))
                        + _r(_txt("= Job costs"), isk(jco))
                        + "</table>")
                else:
                    # de_scan4: aus - interner Dict-Schluessel; die Beschriftung kommt uebersetzt aus _detail_rows
                    _detail_val_lbls['Job-Kosten'].setToolTip(_txt(
                    # de_scan4: an
                        "No breakdown available – the plan was calculated without "
                          "ESI adjusted prices (flat rate instead of the EIV "
                          "formula)."))
                # emm1233: Besitzer-Steuer als Summe und je Struktur.
                self._bd_steuer_zeilen(plan)
                self._bd_ueberschuss_messen(plan)     # emm1242, nur Messzeile
                # de_scan4: aus - interner SCHLUESSEL (Kategorie/Stufe/Dict), Anzeige uebersetzt woanders
                _detail_val_lbls["= Baukosten gesamt"].setText(
                # de_scan4: an
                    isk(total, suffix=False))
                # de_scan2: aus  (Dict-Schluessel, Anzeige laeuft ueber _detail_rows)
                _detail_val_lbls["\u00f7 St\u00fcck"].setText(
                    # de_scan2: an
                    isk(total / max(1, int(qty or 1)), suffix=False))
                _detail_val_lbls["Invention (\u00d8)"].setText(isk(ico, suffix=False))
                # WEG A: Ruecklaeufer-Gutschrift als eigene Zeile, sonst weg.
                # de_scan4: aus - interner Dict-Schluessel; die Beschriftung kommt uebersetzt aus _detail_rows
                _rl_lbl = _detail_val_lbls.get("\u2212 R\u00fcckl\u00e4ufer")
                _rl_cap = _detail_caps.get("\u2212 R\u00fcckl\u00e4ufer")
                # de_scan4: an
                _rl_w = float(((plan or {}).get("reprocess") or {}).get(
                    "ruecklaeufer_wert") or 0.0)
                if _rl_lbl is not None:
                    _rl_lbl.setText("\u2212" + isk(_rl_w, suffix=False) if _rl_w else "\u2013")
                    _rl_lbl.setStyleSheet(
                        f"font-size:11px; font-weight:700; color:{theme.GREEN};")
                    _rl_lbl.setVisible(bool(_rl_w))
                    if _rl_cap is not None:
                        _rl_cap.setVisible(bool(_rl_w))
                # REPROCESSING-STEUER SICHTBAR (emm393, Nutzer: "sollte da
                # im Details-Tab jetzt nicht irgendwo die Reprocessing-
                # Kosten stehen?"): Summe der steuer_kosten der Erz-Schritte
                # (Weg B). Sie steckt schon in der Material-Zeile (die
                # Ersparnis ist um sie kleiner) - Anzeige grau, kein zweiter
                # Abzug; der Weg-A-Kredit ist ohnehin schon netto.
                # de_scan4: aus - interner Dict-Schluessel (siehe _detail_rows)
                _rst_lbl = _detail_val_lbls.get("Reprocessing-Steuer")
                _rst_cap = _detail_caps.get("Reprocessing-Steuer")
                # de_scan4: an
                _rst_w = sum(float(_s.get("steuer_kosten") or 0.0)
                             for _s in (((plan or {}).get("reprocess") or {})
                                        .get("schritte") or [])
                             if _s.get("art") != "unrefined")
                if _rst_lbl is not None:
                    _rst_lbl.setText(isk(_rst_w, suffix=False) if _rst_w else "\u2013")
                    _rst_lbl.setStyleSheet(
                        f"font-size:11px; font-weight:700; color:{theme.MUTED};")
                    _rst_lbl.setVisible(bool(_rst_w))
                    if _rst_cap is not None:
                        _rst_cap.setVisible(bool(_rst_w))
                # BUY-ORDER-GEBUEHR SICHTBAR (emm733, Nutzer: "musste dann
                # unter Details aufgefuehrt werden und verrechnet"): Summe
                # der Broker-Anteile aus DENSELBEN Splits wie die
                # Multi-Hub-Fracht. Sie steckt schon im Materialpreis
                # (beste Buy-Order x (1+Gebuehr)) - Anzeige grau, kein
                # zweiter Abzug.
                # de_scan4: aus - interner Dict-Schluessel (siehe _detail_rows)
                _bog_lbl = _detail_val_lbls.get("Buy-Order-Gebuehr")
                _bog_cap = _detail_caps.get("Buy-Order-Gebuehr")
                # de_scan4: an
                _bog_ant = getattr(self, "_bd_mh_gebuehr_anteile", None) or {}
                _bog_w = sum(float(_g9 or 0.0) for _g9 in _bog_ant.values())
                if _bog_lbl is not None:
                    _bog_lbl.setText(isk(_bog_w, suffix=False)
                                     if _bog_w else "\u2013")
                    _bog_lbl.setStyleSheet(
                        f"font-size:11px; font-weight:700; "
                        f"color:{theme.MUTED};")
                    _bog_lbl.setVisible(bool(_bog_w))
                    if _bog_cap is not None:
                        _bog_cap.setVisible(bool(_bog_w))
                    if _bog_w:
                        _bog_namen = {_k9: (_l9.get("label") or _k9)
                                      for _k9, _l9
                                      in self._bd_buy_hub_locs()}
                        _bog_zl = [f"{_bog_namen.get(_h9, _h9)}: "
                                   f"{isk(_g9)}"
                                   for _h9, _g9 in sorted(_bog_ant.items())
                                   if _g9]
                        _bog_lbl.setToolTip(
                            _bog_lbl.toolTip().split("\n\n")[0] + "\n\n"
                            + "\n".join(_bog_zl))
                # --- EINKAUFSLISTE ZU JITA SELL (Nutzer, Sitzung 14) ---
                # Was er JETZT ausgeben muss - im Unterschied zu "Material",
                # das den Bestandsanteil nicht enthaelt, und zu "Baukosten
                # gesamt", das ihn zu Ersatzkosten mitrechnet.
                #
                # DIESELBE Mengenliste, aus der auch der Einkaufswagen und das
                # Transportvolumen entstehen (`plan["buy"]`) - keine
                # Nebenrechnung fuer die Anzeige (Arbeitsregel 10). Preis ist
                # der Sell-Preis des gewaehlten Hubs aus `_bd_pricemap`, also
                # genau die Zahl, gegen die sich ein Janice-Vergleich prueft.
                #
                # POSTEN OHNE PREIS WERDEN GEZAEHLT, NICHT VERSCHWIEGEN: sie
                # als 0 durchgehen zu lassen war der Fehler, der heute aus
                # 20 Mio/Stk 10 Mio/Stk gemacht hat. Fehlt ein Preis, sagt es
                # der Tooltip.
                _buy_map_e = industry.kauf_zu_bezahlen(plan)    # emm1603
                _ekl_summe = 0.0
                _ekl_ohne = 0
                _ekl_posten = []      # (Wert, tid, Menge, Preis) fuer den Tooltip
                for _tid_e, _menge_e in _buy_map_e.items():
                    _m_e = int(round(_menge_e or 0))
                    if _m_e < 1:
                        continue
                    _p_e = self._bd_pricemap.get(_tid_e)
                    if _p_e:
                        _ekl_summe += _p_e * _m_e
                        _ekl_posten.append((_p_e * _m_e, _tid_e, _m_e, _p_e))
                    else:
                        _ekl_ohne += 1
                _q_e = max(1, int(qty or 1))
                # UEBER .get, NICHT ueber den Index: fehlt eine Zeile, soll
                # die Kopfzeile weiter stehen statt mit KeyError zu reissen.
                # Aufgefallen in der Rotprobe (Sitzung 14) - die Mutation, die
                # die Zeilen entfernt, brach die ganze b-Suite ab, statt eine
                # benannte Pruefung rot zu machen. Dieselbe Schwaeche haette
                # im Betrieb den ganzen Bauplan-Kopf mitgenommen.
                # de_scan4: aus - interner Dict-Schluessel; die Beschriftung kommt uebersetzt aus _detail_rows
                _ekl_lbl = _detail_val_lbls.get("Einkaufsliste (Jita Sell)")
                # de_scan4: an
                # de_scan4: aus - interner Dict-Schluessel; die Beschriftung kommt uebersetzt aus _detail_rows
                _ekl_stk = _detail_val_lbls.get("Einkaufsliste / St\u00fcck")
                # de_scan4: an
                if _ekl_lbl is not None:
                    _ekl_lbl.setText(isk(_ekl_summe, suffix=False))
                if _ekl_stk is not None:
                    _ekl_stk.setText(isk(_ekl_summe / _q_e, suffix=False))
                _ekl_tip = _txt(
                    "What you have to spend NOW: every position on the "
                    "shopping list at the sell price of the chosen hub.\n\n"
                    "This is NOT the same as \u201eMaterial\u201c (which "
                    "leaves out what comes from your own stock) and not the "
                    "same as \u201etotal build cost\u201c (which counts "
                    "that stock at replacement value).")
                if _ekl_ohne:
                    _ekl_tip += "\n\n" + _txt(
                        "{n} position(s) without a price - they are MISSING "
                        "from this sum.").format(n=_ekl_ohne)
                # DIE GROESSTEN POSTEN MIT MENGE x PREIS (emm320, Nutzer
                # 01.10.2026: "Shopping list 402 Mio, ingame kostet mich das
                # Einkaufen nur 242 Mio"). Ohne Aufschluesselung war die
                # Summe nicht nachpruefbar - jetzt steht jede Zeile da, mit
                # der man sie gegen das Ingame-Fenster halten kann.
                if _ekl_posten:
                    _nm_e = getattr(self, "_bd_names_ref", None) or {}
                    _ekl_tip += "\n\n" + _txt("Largest positions (quantity \u00d7 price):")
                    for _w_e, _t_e, _m_e, _p_e in sorted(_ekl_posten, reverse=True)[:12]:
                        _ekl_tip += "\n" + "{n}: {m} \u00d7 {p} = {w}".format(
                            n=_nm_e.get(_t_e) or f"#{_t_e}",
                            m=f"{_m_e:,}".replace(",", "'"),
                            p=isk(_p_e, suffix=False), w=isk(_w_e, suffix=False))
                # de_scan2: aus  (Dict-Schluessel, nie sichtbar)
                for _k_e in ("Einkaufsliste (Jita Sell)",
                             "Einkaufsliste / St\u00fcck"):
                    # de_scan2: an
                    for _w_e in (_detail_val_lbls.get(_k_e),
                                 _detail_caps.get(_k_e)):
                        if _w_e is not None:
                            _w_e.setToolTip(_ekl_tip)
                # --- EINKAUF JETZT: VOLUMEN DER LISTE, DIE ER KOPIERT ---
                # emm547, Nutzer 13.10.2026: "ja aber ich brauche das Volumen
                # des einkaufs !". Die Zeilen darueber rechnen ueber
                # plan["buy"], also den Einfrier-Stand; der Kopier-Knopf
                # rechnet den HEUTIGEN Restbedarf (bei ihm 329'380 m3 gegen
                # 335'499 m3). Mengen und Volumen kommen deshalb aus
                # DENSELBEN Stellen wie dort: `_einkauf_jetzt` (Regel 9),
                # `_buy_surplus_qty` fuer den Puffer und
                # `_item_volumes_with_esi_fix` fuer die m3.
                #
                # REINE ANZEIGE: keine Rechnung des Plans aendert sich, die
                # ISK hier sind nur Fracht und stecken in KEINER Summe.
                # de_scan4: aus - interner Dict-Schluessel (siehe _detail_rows)
                _ej_lbl = _detail_val_lbls.get("Einkauf jetzt")
                _ej_cap = _detail_caps.get("Einkauf jetzt")
                # de_scan4: an
                def _ej_zeile():
                    """Volumen und Fracht der Liste, die der Knopf kopiert."""
                    _ej_vol, _ej_n, _ej_ohne = 0.0, 0, 0
                    try:
                        _ej_p = self._einkauf_jetzt()["posten"]
                        _ej_vols = self._item_volumes_with_esi_fix(
                            [_tv_j for _tv_j, _nv_j, _qv_j in _ej_p])[0] if _ej_p else {}
                        for _t_j, _n_j, _q_j in _ej_p:
                            _ej_n += 1
                            _v_j = _ej_vols.get(int(_t_j))
                            if not _v_j:
                                _ej_ohne += 1
                                continue
                            _ej_vol += float(_v_j) * self._buy_surplus_qty(_q_j)
                    except Exception as _e_j:
                        import traceback as _tb_j
                        self._log_exception("Bauplan: Einkauf jetzt",
                                            "".join(_tb_j.format_exception(_e_j)))
                        _ej_vol, _ej_n, _ej_ohne = 0.0, 0, 0
                    _ej_rate = float(self.settings.get("bau_transport_rate", 0) or 0)
                    if _ej_lbl is not None:
                        _ej_lbl.setText(isk(_ej_rate * _ej_vol, suffix=False)
                                        if (_ej_rate > 0 and _ej_vol > 0) else "–")
                        _ej_lbl.setStyleSheet(
                            f"font-size:11px; font-weight:700; color:{theme.MUTED};")
                        _ej_lbl.setVisible(bool(_ej_n))
                    if _ej_cap is not None:
                        _ej_cap.setText(
                            _txt("Purchase now ({v} m³)").format(
                                v=f"{_ej_vol:,.0f}".replace(",", "'"))
                            if _ej_vol > 0 else _txt("Purchase now"))
                        _ej_cap.setVisible(bool(_ej_n))
                    # NICHT STILL: ein Posten ohne bekanntes Volumen zaehlt als
                    # 0 m3 - genau der Fehler, der aus 20 Mio/Stk 10 Mio/Stk
                    # gemacht hat (Sitzung 14). Die Warnung steht VOR der
                    # Erklaerung und verschwindet wieder, sobald das Volumen da
                    # ist (deshalb jedes Mal neu gesetzt, nicht angehaengt).
                    _ej_tip = getattr(self, "_bd_ej_tip", "") or ""
                    if _ej_ohne:
                        _ej_tip = (_txt(
                            "⚠ {n} position(s) without a known volume - they "
                            "count as 0 m³ here.").format(n=_ej_ohne)
                            + "\n\n" + _ej_tip)
                    for _w_j in (_ej_lbl, _ej_cap):
                        if _w_j is not None:
                            _w_j.setToolTip(_ej_tip)

                _ej_zeile()
                # (emm1801) der Haken "only what is still missing" aendert
                # genau diese Liste - die Zeile blieb bis zum naechsten
                # Neuaufbau auf der alten Zahl stehen.
                self._bd_ej_zeile = _ej_zeile
                # --- RECHTE SPALTE: die vollstaendige Gewinnrechnung ---
                # Alle Werte stammen aus DENSELBEN Variablen, aus denen auch
                # der Gewinn-Tooltip und die KPI-Karten gebaut werden - keine
                # Nebenrechnung fuer die Anzeige (Arbeitsregel 10).
                _q_ = max(1, int(qty or 1))
                _pf = _profit_val_lbls

                def _pset(_k, _v, _neg=False, _col=None):
                    _l = _pf.get(_k)
                    if _l is None:
                        return
                    _l.setText(("\u2212" if (_neg and _v) else "")
                               + isk(_v, suffix=False) if _v else "\u2013")
                    _l.setStyleSheet("font-size:11px; font-weight:700;"
                                     + (f" color:{_col};" if _col else ""))
                # de_scan2: aus  (Dict-Schluessel der Aufschluesselung, nie sichtbar)
                _pset("Verkaufspreis / Stk", _sell_eff)
                _pset("Verkaufserl\u00f6s brutto", gross)
                _pset("\u2212 Steuer + Broker", fees, True, theme.RED)
                _pset("\u2212 Baukosten", total, True, theme.RED)
                # FRACHTDIENST: im Materialpreis -> "davon" (grau, KEIN
                # zweiter Abzug); sonst Teil der Transportkosten -> Abzug.
                _fr_k = "\u2212 Frachtdienst"     # interner Dict-Schluessel
                _fr_cap = _profit_caps.get(_fr_k)
                if _fr_in_mat:
                    if _fr_cap is not None:
                        _fr_cap.setText(_txt("of which freight service"))
                    _pset(_fr_k, _fr_in_mat, False, theme.MUTED)
                    _fr_tip = _txt("Already included in the build cost above "
                                   "(\u201eFreight in decision\u201c is on) \u2013 "
                                   "not deducted a second time.")
                else:
                    if _fr_cap is not None:
                        _fr_cap.setText(_txt("\u2212 Freight service"))
                    _pset(_fr_k, float((tinfo or {}).get("cost_m3", 0) or 0),
                          True, theme.RED)
                    _fr_tip = _txt("ISK/m\u00b3 \u00d7 volume of the shopping "
                                   "list, deducted from the profit.")
                for _w_fr in (_fr_cap, _pf.get(_fr_k)):
                    if _w_fr is not None:
                        _w_fr.setToolTip(_fr_tip)
                _pset("\u2212 Mindestfracht", _fr_min, True, theme.RED)
                _fe_k = "\u2212 Fracht Endprodukte"     # interner Dict-Schluessel
                _pset(_fe_k, self._bd_fracht_end_kosten(), True, theme.RED)
                for _w_fe in (_profit_caps.get(_fe_k), _pf.get(_fe_k)):
                    if _w_fe is not None:
                        _w_fe.setToolTip(self._bd_fracht_end_tip())
                _pset("\u2212 Eigene Fahrt", _eigene_fahrt, True, theme.RED)
                _pset("\u2212 Zusatzkosten", extra_cost, True, theme.RED)
                # `prof` kann None sein (kein Verkaufspreis, s. oben) -
                # dann steht ein Strich da, und die Farbe spielt keine Rolle.
                _pset("= Gewinn", prof, False,
                      theme.GREEN if (prof or 0) >= 0 else theme.RED)
                _pset("Gewinn / Stk", (prof / _q_) if prof is not None else None,
                      False, theme.GREEN if (prof or 0) >= 0 else theme.RED)
                # de_scan2: an
                # Marge-Zeile entfernt (emm394) - nur noch die Kopfzeile.
                # de_scan4: aus - interner Dict-Schluessel (siehe _detail_rows)
                # de_scan5: aus - dito, nie sichtbar
                _pset("Verlustschwelle / Stk",
                # de_scan4: an
                # de_scan5: an
                      (total + transport_cost + extra_cost)
                      / (1 - tax - broker) / _q_ if (1 - tax - broker) else 0,
                      False, theme.AMBER)
                # de_scan4: aus - interner Dict-Schluessel; die Beschriftung kommt uebersetzt aus _detail_rows
                _sv = _detail_val_lbls["Bestand (Ersatzkosten)"]
                # de_scan4: an
                _sv.setText(isk(stock_cost, suffix=False)
                            if stock_cost > 0 else "\u2013")
                _sv.setStyleSheet(
                    f"font-size:11px; font-weight:700; color:{theme.AMBER};"
                    if stock_cost > 0 else "font-size:11px; font-weight:700;")
                # Der Kaufwert bleibt ablesbar - als VERGLEICH, nicht als
                # zweite Zahl in der Summe (er steckt in keiner).
                if stock_cost > 0:
                    _svtip = [_txt("Material you already have, valued at "
                                   "min(purchase price, your own build cost) - what "
                                   "it costs you to replace it.")]
                    if stock_value > 0:
                        _svtip.append(
                            _txt("Plain purchase price of the same quantity: "
                                 "{v}.").format(v=isk(stock_value)))
                    _sv.setToolTip("\n".join(_svtip))
                else:
                    # OHNE Bestand bleibt die KURZERKLAERUNG stehen - ein
                    # leerer Tooltip waere ein Rueckschritt gegenueber der
                    # Zeile daneben (Nutzer 25.09.2026: Erklaerung auf jeder
                    # Zeile).
                    # de_scan4: aus - interner Dict-Schluessel
                    _sv.setToolTip(_txt((getattr(self, "_bd_detail_tips", None)
                                         or {}).get("Bestand (Ersatzkosten)")
                                        or ""))
                    # de_scan4: an
                # "Eigene Fahrt" und "Zusatzkosten" stehen jetzt in der
                # RECHTEN Spalte (Gewinnrechnung) - sie sind keine
                # Herstellkosten. Hier nichts mehr zu setzen.
            else:
                st_marge_lbl.setText("")
                for _lbl in (list(_detail_val_lbls.values())
                             + list(_profit_val_lbls.values())):
                    _lbl.setText("\u2013")
            # --- ZWEI VOLUMEN-ZEILEN IN DEN DETAILS (emm769) ---------
            # Beide aus Zahlen, die hier ohnehin stehen: das Einkaufs-
            # volumen ist `tinfo["volume"]` (dieselbe Zahl wie in der
            # Transport-Zeile darunter, Regel 9), das Endprodukt-Volumen
            # kommt ueber denselben Volumen-Helfer wie der Einkauf
            # (`_item_volumes_with_esi_fix` - er holt bei Schiffen das
            # GEPACKTE Volumen von ESI nach, sonst stuende dort die
            # As-fit-Groesse, die fuers Verfrachten massiv zu gross ist).
            try:
                _vb769 = float((tinfo or {}).get("volume", 0) or 0)
                # FUELLSTAND DER LETZTEN FAHRT (emm1371, Nutzer-Wahl
                # 11.12.2026): man sieht ohne Klick, ob sich "Fill up
                # freighter" lohnt. Dieselbe Formel wie der Knopf
                # (`frachter_fuellstand`). Bei mehreren Kauf-Hubs hat jeder
                # Hub seine eigene letzte Fahrt - dann keine Zahl.
                from .mw_helpers import frachter_fuellstand as _ff1371
                self._bd_fuellstand = _ff1371(
                    _vb769, (tinfo or {}).get("capacity"))
                _fs1371 = ""
                if (self._bd_fuellstand[0]
                        and len(self._bd_buy_hub_locs() or []) <= 1):
                    _fs1371 = "  \u00b7  " + _txt("{n} trip(s), last one {p} % full").format(
                        n=self._bd_fuellstand[0],
                        p=int(self._bd_fuellstand[1] * 100))
                if getattr(self, "_bd_vol_buy_lbl", None) is not None:
                    self._bd_vol_buy_lbl.setText(
                        ((_txt("Shopping list volume: {v} m\u00b3")
                          if not getattr(self, "_bd_frozen", None) else
                          _txt("Purchase volume of the whole plan: {v} m\u00b3")
                          ).format(
                            v=f"{_vb769:,.0f}".replace(",", "'")) + _fs1371)
                        if _vb769 > 0 else "")
                # Endprodukte: beim Buendel alle Enden x Menge, sonst das
                # eine Endprodukt x Stueckzahl. `_q` ist die Buendel-Zahl
                # (Bundle-Feld), die Mengen der Enden stecken in `_enden`.
                _end769 = {}
                _eb769 = list(getattr(self, "_bd_buendel_enden", None) or [])
                if type_id == industry.BUENDEL_ID and _eb769:
                    for _t769, _m769 in _eb769:
                        _end769[int(_t769)] = (_end769.get(int(_t769), 0)
                                               + int(_m769) * int(_q or 1))
                elif type_id:
                    _end769[int(type_id)] = int(qty or 0)
                _vol_end769 = 0.0
                if _end769:
                    _ev769, _ = self._item_volumes_with_esi_fix(_end769.keys())
                    # Eigene Namen statt `_t`/`_m` (aa355): die kurzen
                    # Namen gibt es in `rebuild` schon, und der Lint-Test
                    # sieht eine Comprehension-Variable als Zuweisung im
                    # Block - er hat die Kollision sofort gemeldet.
                    _vol_end769 = sum((_ev769.get(_t769b, 0) or 0) * _m769b
                                      for _t769b, _m769b in _end769.items())
                if getattr(self, "_bd_vol_end_lbl", None) is not None:
                    self._bd_vol_end_lbl.setText(
                        _txt("End product volume: {v} m\u00b3").format(
                            v=f"{_vol_end769:,.0f}".replace(",", "'"))
                        if _vol_end769 > 0 else "")
            except Exception as _ve769:
                self._log_exception("Volumen-Zeilen (Details)", str(_ve769))
            # Welche Struktur baut was (Auto-Wahl bzw. zugewiesen)?
            su = getattr(self, "_bd_struct_used", {}) or {}
            parts = []
            for akey, icon, alabel in (("manufacturing", "factory",
                                        _txt("Manufacturing")),
                                       ("reaction", "flask", _txt("Reactions"))):
                info = su.get(akey)
                if not info:
                    continue
                nm, assigned = info
                if nm:
                    # "Auto" heisst in beiden Sprachen gleich und bleibt.
                    tag = _txt("assigned") if assigned else "Auto"
                    parts.append(icons.html(icon)
                                 + f' <span style="color:{theme.MUTED};">{alabel}:</span> '
                                 f'<b>{nm}</b> <span style="color:{theme.MUTED};">({tag})</span>')
            st_struct.setText("&nbsp;&nbsp;&nbsp;&nbsp;".join(parts) if parts else "")
            _ds_vor = dict(getattr(self, "_bd_runplan_delivered_sicher", None) or {})
            self._fill_bauplan_schedule(plan, names, type_id, qty,
                                        sched_hdr, sched_sub, sched_tree,
                                        bp_tbl=bp_tab_tbl, bp_warn_lbl=sched_bp_warn)
            # MATERIALIEN NACH DEM RUNPLANER NACHZIEHEN (28.09.2026, Nutzer:
            # Phenolic Composites "40 of 40 runs open, 88'000 missing",
            # der Runplaner zeigte 4 offene Runs; planer_diagnose.txt: 36
            # sicher geliefert). Der Materialien-Reiter wird OBEN gefuellt,
            # die sichere Liefer-Karte entsteht aber erst HIER im Runplaner.
            # Kamen die ESI-Jobs neu, las der Reiter die ALTE (leere) Karte -
            # nur von Hand abgehakte Zeilen stimmten. Aendert sich die Karte,
            # wird der Reiter mit der neuen noch einmal gefuellt.
            if (dict(getattr(self, "_bd_runplan_delivered_sicher", None) or {})
                    != _ds_vor and hasattr(self, "_bd_mat_tab_tbl")):
                self._fill_material_tab(plan, names, self._bd_mat_tab_tbl,
                                        getattr(self, "_bd_mat_tab_status", None))
            # --- Transport-Zeile (Volumen / Fahrten / Warnung) ---
            # (emm1651) STEHT HINTER DEM RUN PLANNER, weil "still to buy" die
            # frischen Liefer-Zahlen braucht. EINGEFROREN rechnet `tinfo` den
            # GANZEN Einkauf des Plans (richtig fuer die Kosten) - die Zeile
            # nannte ihn "shopping list" und warnte vor 2 Fahrten, waehrend
            # die Einkaufsliste noch 9 m3 hatte (Nutzer-Bild 25.12.2026).
            _rest1651 = self._transport_rest1651(vols, tinfo["capacity"])
            if tinfo["volume"] > 0:
                nfahrt = tinfo["trips"]
                # FAHRTEN JE HUB (emm1134): liefern mehrere Kauf-Hubs, zaehlt
                # jede Fuhre je Hub - NUR ANZEIGE, die Transportkosten
                # (`tinfo`) rechnen unveraendert.
                _jehub1134 = ""
                try:
                    _bk1134 = (self._bd_multihub_books()
                               if self._bd_buy_hub_locs() else {})
                    if _bk1134 and tinfo["capacity"] > 0:
                        from .mw_helpers import fahrten_je_hub
                        _fh1134 = fahrten_je_hub(
                            buy_surplus, vols, _bk1134,
                            getattr(self, "_bd_buy_hub_fracht", None) or {},
                            tinfo["capacity"])
                        if len(_fh1134) > 1:
                            _nm1134 = {_k: (_l.get("label") or _k) for _k, _l
                                       in self._bd_buy_hub_locs()}
                            _nm1134[""] = _txt("scanned hub")
                            nfahrt = sum(_n for _m, _n in _fh1134.values())
                            _jehub1134 = " \u00b7 ".join(
                                f"{_nm1134.get(_h, _h)} {_fh1134[_h][1]}"
                                for _h in sorted(_fh1134, key=str))
                except Exception as _e1134:
                    self._log_exception("Fahrten je Hub", str(_e1134))
                self._bd_fahrten_je_hub = _jehub1134        # b-Suite
                vol_txt = (f'{tinfo["volume"]:,.0f}'.replace(",", "'") + " m\u00b3")
                base = (f'<span style="color:{theme.MUTED};">'
                        + (_txt("Transport volume (shopping list, incl. buffer):")
                           if _rest1651 is None else
                           _txt("Transport volume of the whole plan:"))
                        + f'</span> <b>{vol_txt}</b>')
                # AUFSCHLUESSELUNG: bei Schiffen als Material (ein Cormorant hat
                # 5'000 m3 verpackt!) macht EIN Posten schnell 99 % des
                # Volumens aus. Der Nutzer hielt 100'010 m3 fuer einen Fehler,
                # weil im Wagen nur ein paar Promethium lagen - die 20
                # Cormorants stehen zwar auf der PLAN-Einkaufsliste, wurden im
                # "Schon vorhanden"-Dialog aber abgewaehlt (er besitzt sie,
                # nur nicht am Bau-Ort). Wer sie nicht kauft, muss sie
                # trotzdem hinkarren - das Volumen stimmt also, es war nur
                # nicht nachvollziehbar.
                _vparts = []
                for _t2, _q2 in sorted(
                        buy_surplus.items(),
                        key=lambda kv: -(vols.get(kv[0], 0) or 0) * kv[1])[:5]:
                    _v2 = (vols.get(_t2, 0) or 0) * _q2
                    if _v2 <= 0:
                        continue
                    _vparts.append(
                        "  " + names.get(_t2, f"#{_t2}") + f": {int(_q2):,}".replace(",", "'")
                        + " \u00d7 " + f"{vols.get(_t2, 0):,.2f}".replace(",", "'")
                        + " m\u00b3 = " + f"{_v2:,.0f}".replace(",", "'") + " m\u00b3"
                        + (f"  ({_v2 / tinfo['volume'] * 100:.0f} %)"
                           if tinfo["volume"] else ""))
                _vtip = [_txt("Volume of what this plan still has to buy \u2013 not of the Shopping list page.")
                         if _rest1651 is None else
                         _txt("Everything this frozen plan buys, including what you already bought. \u201eStill to buy\u201c is what the shopping list of this plan holds now."),
                         _txt("Material you own but do NOT have at the build location "
                              "counts here \u2013 you still have to bring it there."), ""]
                if _vparts:
                    _vtip.append(_txt("Largest items:"))
                    _vtip += _vparts
                _lbl_tip = "\n".join(_vtip)
                if tinfo["capacity"] > 0:
                    base += (f'  \u00b7  <span style="color:{theme.MUTED};">'
                             + _txt("{n} trip(s) \u00e0 ").format(n=nfahrt)
                             + f'{tinfo["capacity"]:,.0f}'.replace(",", "'")
                             + " m\u00b3"
                             + (" (" + _jehub1134 + ")" if _jehub1134 else "")
                             + "</span>")
                if _rest1651 is not None:
                    base += "  \u00b7  " + _txt("still to buy: {v} m\u00b3").format(
                        v=f"{-(-_rest1651['volume'] // 1):,.0f}".replace(",", "'"))
                if tinfo["missing_volume"]:
                    base += (f'  \u00b7  <span style="color:{theme.MUTED};">'
                            + _txt("{n} material(s) without volume data in the SDE "
                                   "\u2013 calculated with 0 m\u00b3 there").format(
                                n=len(tinfo["missing_volume"])) + '</span>')
                st_transport.setToolTip(_lbl_tip)
                # Nutzer-Vorgabe: die Zeile verschwindet aus der Anzeige. Die
                # Kapazitaets-WARNUNG lebt jetzt im Einkaufswagen-Dialog
                # (s. _plan_to_cart) - sie geht also nicht verloren. Nur wenn
                # der Frachtraum ueberschritten ist, bleibt sie sichtbar.
                # (emm1694, 26.12.2026) ERSETZT "nur bei Ueberschreitung": die
                # Zeile hat jetzt ihre eigene Karte "Transport" oben rechts,
                # sie steht dort immer - die Warnung weiter amber.
                st_transport.setVisible(True)
                # _unpkg_ships kommt schon von oben (nach ESI-Korrekturversuch) -
                # enthält jetzt nur noch Schiffe, die AUCH per ESI nicht aufgelöst
                # werden konnten (z.B. Netzwerkfehler).
                warn_lines = []
                if (tinfo if _rest1651 is None else _rest1651)["over_capacity"]:
                    warn_lines.append(_txt("\u26a0 Does NOT fit in one trip \u2013 {n} trips "
                                           "needed!").format(
                                               n=(nfahrt if _rest1651 is None
                                                  else _rest1651["trips"])))
                if _unpkg_ships:
                    warn_lines.append(_txt("\u26a0 {n} ship(s) without packaged volume in "
                                           "the SDE \u2013 AS-FIT size used (far too "
                                           "large)!").format(n=len(_unpkg_ships)))
                if warn_lines:
                    # EINE ZEILE, NORMALE GROESSE (emm1144, Nutzer: "Die Trip
                    # Warnung darf gerne kleiner sein"): vorher eigene Zeile
                    # in 15 px unter dem Volumen, 8 px Polster.
                    from .mw_helpers import transport_zeile
                    base = transport_zeile(base, warn_lines, theme.AMBER)
                st_transport.setStyleSheet(f"font-size:{theme.FS_SMALL};")
                st_transport.setText(base)
                self._bd_transport_text = base              # b-Suite
                if getattr(self, "_bd_fracht_moment", None):    # emm1823
                    QTimer.singleShot(0, lambda: self._fracht_moment_zeigen())
            else:
                st_transport.setStyleSheet(f"font-size:{theme.FS_SMALL};")
                st_transport.setText("\u2013")
            # Zum Schluss alle Tooltips umbrechen lassen - in diesem Durchlauf
            # sind viele neu gesetzt worden (KPI-Karten, Tabellen, Baum), und
            # reiner Text ohne Umbruch zieht sich sonst \u00fcber die ganze
            # Fensterbreite (s. _wrap_tooltips).
            try:
                self._wrap_tooltips(dlg)
            except Exception:
                pass
            # (emm1230) Copying/Invention mit den Angaben DIESES Laufs: der
            # Invention-Reiter oben hat das Neuzeichnen nur bestellt.
            try:
                self._science_jetzt()
            except Exception as _e1230:
                self._log_exception("Run planner: science refresh", str(_e1230))
            _rb_done()   # Sanduhr wieder weg - siehe Kopf der Funktion
        self._bd_full_rebuild = rebuild   # externer Trigger, z.B. Decryptor-Dropdown
        self._bd_rebuild_zaehler = 0      # emm1139: zaehlt je Fenster neu
        self._bd_rebuild_schuld = False   # emm1143
        self._bd_buecher_seit = None      # emm1469: neues Fenster
        self._bd_mh_scan_seit = None
        self._bd_stock_busy_seit = None   # emm1149: neues Fenster, kein Abruf
        self._bd_stock_gen = int(getattr(self, "_bd_stock_gen", 0) or 0) + 1
        rebuild()
        # ICONS NACHLADEN (Oeffnungszeit, gemessen ~62 % der Aufbauzeit): der
        # Aufbau oben hat alle fehlenden Icons nur VORGEMERKT statt sie einzeln
        # synchron aus dem Netz zu holen. Jetzt einmal im Hintergrund holen und
        # danach GENAU EINEN Nachtrag fahren (rebuild ist dieselbe Funktion, die
        # auch Decryptor-Wechsel & Co. nutzen - kein zweiter Aufbauweg).
        self._icon_prefetch_pending(rebuild)

        def _lade_popup(was, an, msg=None):
            """DAS LADEFENSTER IM BAUPLAN (emm1440, Nutzer 14.12.2026: "wenn
            etwas noch laedt, dann bitte mit ladepopup damit man sieht was
            passiert"). `was` = "bestand" / "buecher"; es bleibt stehen,
            bis ALLE angemeldeten Abrufe fertig sind - vorher blendete der
            Orderbuch-Abruf es aus, waehrend der Bestand noch lud (und der
            Bestands-Abruf zeigte sein Fenster nur im Hauptfenster, HINTER
            dem Bauplan)."""
            try:
                offen = set(getattr(dlg, "_lade_offen", None) or ())
                if an:
                    offen.add(was)
                    dlg._lade_offen = offen
                    _dlg_overlay_show(msg or _txt("Loading \u2026"))
                    return
                if was not in offen:
                    return
                offen.discard(was)
                dlg._lade_offen = offen
                if not offen:
                    _dlg_overlay_hide()
            except (NameError, RuntimeError):
                return          # Fenster noch im Aufbau oder schon zu

        def _toggle_assets(checked=False, silent=False):
            # silent=True (emm629): der 5-Min-Takt ruft dasselbe wie ein
            # Klick auf, aber OHNE das grosse zentrierte Overlay - sonst
            # wuerde das Fenster alle 5 Minuten unaufgefordert "blitzen",
            # obwohl niemand etwas angestossen hat (s. self._run unten).
            # HINWEIS: hier stand ein früher Abbruch für eingefrorene Pläne
            # ("kein Live-Abruf") - DER war der Grund, warum trotz entsperrter
            # Checkbox "nichts passierte" (Nutzer-Meldung). Eingefrorene Pläne
            # dürfen den Live-Abruf inzwischen ausdrücklich: adone() ERSETZT
            # den Einfrier-Bestand nicht, sondern mischt nur Zuwächse dazu
            # (max(eingefroren, live), s. _merge_frozen_stock).
            # (emm1588) JEDER WECHSEL ENTWERTET DEN LAUFENDEN ABRUF: der Haken
            # ging aus, waehrend der Bestand noch lud - die Antwort kam
            # Sekunden spaeter an und zog ihn trotzdem ab (gemessen, Sabre
            # x10: Einkauf 905'355 -> 0 Stueck bei AUSgeschaltetem Haken).
            # Dasselbe beim Fensterwechsel: die Antwort des alten Plans
            # landete im neuen.
            _gen1588 = self._bd_stock_gen = int(
                getattr(self, "_bd_stock_gen", 0) or 0) + 1
            if not checked:
                self._bd_stock_busy_seit = None
                _lade_popup("bestand", False)
                if getattr(self, "_bd_frozen", None):
                    # Abwählen bei eingefrorenem Plan = zurück auf den REINEN
                    # Einfrier-Stand (nicht auf "kein Bestand").
                    self._bd_esi_stock_base = {
                        int(k): int(v) for k, v in
                        ((self._bd_frozen or {}).get("stock") or {}).items()}
                else:
                    self._bd_esi_stock_base = {}
                # ESI-Seite aus, Pipeline aus - der EINGEFÜGTE Bestand bleibt
                # aber stehen: er ist seit dem Umbau eine eigene Quelle, nicht
                # ein Anhängsel des Assets-Häkchens. Zum Entfernen gibt's
                # "Leeren" im Panel. esi_ts=None -> die Einfügung gilt.
                self._bd_virt_stock = {}
                self._bd_esi_stock_ts = None
                self._recompute_bd_stock()
                _sp0 = getattr(self, "_bd_sync_paste_panel", None)
                if _sp0 is not None:
                    _sp0(refill_box=False)
                rebuild()
                return
            client_id = self.settings.get("client_id")
            chars = store.list_characters()
            if not client_id or not chars:
                self._flash_tip(_txt("No characters / client ID"))
                asset_cb.setChecked(False)
                return

            def ajob():
                agg = {}
                # ALLE verknuepften Bau-Strukturen zaehlen - nicht nur die
                # gerade zugewiesene Fertigungs-/Reaktionsstruktur. NUTZER-
                # FALL (Falcon-Plan): Mineralien lagen bei "Dockside
                # Innovations" (verknuepft), gebaut wurde aber an "Capslock"
                # (Fertigung, unverknuepft) und "R&R Yard" (Reaktionen) -
                # gezaehlt wurde nur der R&R Yard, alle Mineralien standen
                # auf 0. Dabei verspricht die Strukturen-Liste bei JEDER
                # verknuepften Struktur gruen "Assets von hier werden
                # gezaehlt" (Arbeitsregel 9: eine Wahrheit). Die Bau-
                # Strukturen sind die eigene Bau-Infrastruktur des Nutzers
                # (hier: alle im selben System) - das ist weiterhin der
                # bewusst enge Gegenpol zu "Ueberall" (die 91 Cormorants aus
                # dem Lowsec-Nirgendwo bleiben draussen: deren Ort ist keine
                # Bau-Struktur).
                structs = self.settings.get("bau_structures", []) or []
                _scope0 = (self.settings.get("bau_stock_scope") or "structures")
                if _scope0 == "plan":
                    # NUR DIE STRUKTUREN DIESES PLANS (Sitzung 19). Material,
                    # das woanders liegt, kann nicht in den Job - es als
                    # "gedeckt" auszuweisen ist eine falsche Aussage, keine
                    # grosszuegige.
                    # DIESELBE Antwort wie Plan und Runplaner (Sitzung 20):
                    # `_bau_plan_structs` nimmt die Stufen-Strukturen, die der
                    # Plan beim Rechnen gewaehlt hat. Vorher stand hier
                    # `_struct_for_activity` - eine ZWEITE Auto-Wahl nach
                    # pauschalem Rig-Prozent, die von der des Plans abweichen
                    # konnte. Dann zaehlte der Bereich eine Struktur, in der
                    # gar nicht gebaut wird, und uebersah die richtige.
                    structs = self._bau_plan_structs()
                locs = {}   # structure_id -> character_id (dedupe)
                loc_names = []
                for bs in structs:
                    # NUR die structure_id ist Pflicht: die Assets holt der
                    # Zweig unten ohnehin von ALLEN Pool-Charakteren, die
                    # verknuepfte character_id wird dort gar nicht benutzt.
                    _sid = bs.get("link_structure_id")
                    if not _sid:
                        continue
                    if int(_sid) not in locs:
                        loc_names.append(bs.get("name") or str(_sid))
                    locs[int(_sid)] = int(bs.get("link_character_id") or 0)
                _scope = (self.settings.get("bau_stock_scope") or "structures")
                # Nutzer-Wunsch: NICHT still auf "überall" zurückfallen (so
                # zählten 91 Cormorants aus dem Lowsec-Nirgendwo als Bestand).
                # Ohne verknüpfte Bau-Struktur wird im Struktur-Scope GAR KEIN
                # Lager-Bestand gezählt - nur der virtuelle (Jobs laufen ja per
                # Definition an Bau-Orten). Hier nur MERKEN: die Rückgabe
                # passiert weiter unten, wo _virtual_stock definiert ist
                # (der frühe Return hier war ein NameError - vom
                # Reihenfolge-Prüfer gefunden, bevor es jemand traf).
                _no_locs = (_scope != "all" and not locs)
                if _scope == "all":
                    locs = {}          # bewusst global: alle Orte zählen
                # Aktive Jobs derselben (Bau-/Reaktions-)Charaktere gleich mit
                # abrufen - fürs violette "läuft schon"-Label im Runplaner, ohne
                # dafür einen zweiten, separaten ESI-Rundgang zu brauchen.
                relevant_ids0 = self._runplan_pool_char_ids(self.settings)
                relevant_chars0 = ([c for c in chars if c["character_id"] in relevant_ids0]
                                   if relevant_ids0 else chars)
                active_by_product = {}
                failed = []          # Charaktere/Orte, deren Abruf scheiterte
                # (emm1864) davon: wessen Hangar oder Jobs dem Bestand jetzt
                # FEHLEN - nur Namen. (emm1868) auch, wenn die letzte gute
                # Job-Liste einspringt: `_bd_jobs_voll` ist dann aus, andere
                # Plaene halten alles fest, die Liste waere zu lang.
                _luecke1864 = []
                _bpf1868 = []        # emm1868: nur Blaupausen-Abrufe
                ages = []            # Alter der Asset-Daten (ESI Last-Modified)
                jobs_by_char = {}    # character_id -> rohe Jobliste (inkl. delivered)
                # (emm1582) letzter guter Stand je Charakter / Corporation
                from .mw_helpers import jobs_letzter_stand as _jls1582
                _gut1582 = self.__dict__.setdefault("_bd_jobs_gut", {})
                _alt1582 = {}        # character_id -> Alter in Sekunden
                for ch in relevant_chars0:
                    try:
                        try:
                            _jobs = esi.fetch_active_jobs(
                                client_id, ch["character_id"],
                                include_delivered=True)
                            _gut1582[ch["character_id"]] = (
                                _time_mod.time(), list(_jobs))
                        except Exception:
                            _jobs = _jls1582(_gut1582.get(ch["character_id"]),
                                             _time_mod.time())
                            if _jobs is None:
                                raise
                            _alt1582[ch["character_id"]] = (
                                _time_mod.time()
                                - _gut1582[ch["character_id"]][0])
                            import traceback as _tb1582
                            # de_scan4: aus - fehler.log, nicht Oberflaeche
                            self._log_exception(
                                f"Bestand: Jobs {ch.get('character_name', '?')}"
                                " (last known list is used)",
                                _tb1582.format_exc())
                            # de_scan4: an
                            failed.append(
                                f"Jobs: {ch.get('character_name', '?')}")
                            _luecke1864.append(
                                str(ch.get("character_name", "?")))
                        jobs_by_char[ch["character_id"]] = _jobs
                        for j in _jobs:
                            pid = j.get("product_type_id")
                            # 'delivered' NICHT ins "läuft schon"-Label - der Job
                            # ist Geschichte; er zählt nur unten für den
                            # virtuellen Bestand.
                            if not pid or j.get("status") == "delivered":
                                continue
                            _st = j.get("status")
                            if _st == "active" and esi.job_is_finished(j):
                                _st = "ready"     # ESI meldet fertige Jobs als 'active'
                            active_by_product.setdefault(pid, []).append(
                                {"char": ch.get("character_name", "?"),
                                 "runs": j.get("runs"), "end_date": j.get("end_date"),
                                 "licensed_runs": j.get("licensed_runs"),   # emm1168
                                 "status": _st,
                                 # fuer die Zuordnung BEIM START (28.09.2026)
                                 "job_id": j.get("job_id"),
                                 "start_date": j.get("start_date"),
                                 "activity_id": j.get("activity_id"),
                                 "blueprint_type_id": j.get("blueprint_type_id"),
                                 "ort": esi.job_ort(j),             # emm1793
                                 "product_type_id": pid})
                    except Exception as _jf_err:
                        # GRUND MITSCHREIBEN (Regel 8; Nutzer sah "alle 5
                        # Charaktere, Jobs+Assets nicht ladbar" und konnte
                        # nur raten: Token? ESI down? Timeout?). Die Warn-
                        # leiste bleibt kurz - der Grund steht in fehler.log.
                        # de_scan4: aus - Beschriftung fuer fehler.log, nicht Oberflaeche
                        self._log_exception(
                            f"Bestand: Jobs {ch.get('character_name', '?')}",
                            str(_jf_err))
                        # de_scan4: an
                        failed.append(f"Jobs: {ch.get('character_name', '?')}")
                        _luecke1864.append(str(ch.get("character_name", "?")))
                # FEHLKLICK-ABGLEICH BRAUCHT ALLE VERKNUEPFTEN (emm350, Nutzer:
                # "auf zwei verschiedene, aber verlinkte Chars gestartet - das
                # darf den Haken nicht entfernen"). Der Pool oben kennt nur
                # Charaktere mit Rollen-Haken; die uebrigen werden hier NUR
                # fuer diese Frage abgefragt (nicht fuer Bestand/Label).
                _haken_jobs = {"aktiv": set(), "geliefert": [], "voll": True}
                for _hj in jobs_by_char.values():
                    for _j in _hj:
                        if _j.get("product_type_id") and _j.get("status") != "delivered":
                            _haken_jobs["aktiv"].add(int(_j["product_type_id"]))
                _pool_ids0 = {c["character_id"] for c in relevant_chars0}
                for ch in chars:
                    if ch["character_id"] in _pool_ids0:
                        continue
                    try:
                        for _j in esi.fetch_active_jobs(client_id, ch["character_id"],
                                                        include_delivered=True):
                            _pid = _j.get("product_type_id")
                            if not _pid:
                                continue
                            if _j.get("status") == "delivered":
                                _haken_jobs["geliefert"].append(
                                    {"product_type_id": _pid,
                                     "completed_date": _j.get("completed_date"),
                                     "start_date": _j.get("start_date")})
                            else:
                                _haken_jobs["aktiv"].add(int(_pid))
                    except Exception as _hj_err:
                        _haken_jobs["voll"] = False
                        self._log_exception(
                            "Haken-Abgleich: Jobs " + str(ch.get("character_name", "?")),
                            str(_hj_err))

                # CORP-HANGAR (1.0.8, nur fuers Bauen). Dieselbe Orts-Grenze
                # wie der eigene Bestand: im Struktur-Bereich nur die
                # verknuepften Strukturen, bei "Ueberall" alles. Ohne
                # verknuepfte Struktur (_no_locs) zaehlt auch die Corp
                # nichts - sonst hiesse "kein Hangarbestand" ploetzlich
                # "kein eigener, aber der ganze Corp-Hangar".
                _corp = self._corp_bau_daten(
                    client_id, chars,
                    None if _scope == "all" else list(locs.keys())
                ) if not _no_locs else self._corp_bau_daten(client_id, [], [])
                failed.extend(_corp.get("failed") or [])
                _luecke1864.extend(_corp.get("luecke") or [])
                _bpf1868.extend(_corp.get("bp_failed") or [])
                # Corp-Jobs in den "laeuft schon"-Pool und (unten) in den
                # virtuellen Bestand - unter der CORP-Nummer, mit dem
                # Corp-Namen als "Charakter".
                for _corp_id, _cjobs in (_corp.get("jobs") or {}).items():
                    jobs_by_char[_corp_id] = _cjobs
                    _cn = next((c["name"] for c in _corp.get("corps") or []
                                if c.get("corp_id") == _corp_id), None)
                    # (emm1572) WER DEN CORP-JOB GESTARTET HAT: sein Slot
                    # ist belegt (CORP = CHARAKTER) - `slots_belegt` zaehlt
                    # ihn sonst unter dem Corp-Namen und haelt den Slot
                    # des Charakters fuer frei.
                    _starter1572 = {}
                    for _c1572 in (chars or []):
                        try:
                            _starter1572[int(_c1572["character_id"])] = (
                                _c1572.get("character_name"))
                        except (KeyError, TypeError, ValueError):
                            continue
                    for j in _cjobs:
                        pid = j.get("product_type_id")
                        if not pid or j.get("status") == "delivered":
                            continue
                        _st = j.get("status")
                        if _st == "active" and esi.job_is_finished(j):
                            _st = "ready"
                        try:
                            _inst1572 = _starter1572.get(
                                int(j.get("installer_id") or 0))
                        except (TypeError, ValueError):
                            _inst1572 = None
                        active_by_product.setdefault(pid, []).append(
                            {"char": _cn or _txt("Corp"),
                             "installer": _inst1572,
                             "runs": j.get("runs"), "end_date": j.get("end_date"),
                             "licensed_runs": j.get("licensed_runs"),   # emm1168
                             "status": _st,
                             "job_id": j.get("job_id"),
                             "start_date": j.get("start_date"),
                             "activity_id": j.get("activity_id"),
                             "blueprint_type_id": j.get("blueprint_type_id"),
                             "ort": esi.job_ort(j),                 # emm1793
                             "product_type_id": pid})
                # FEHLKLICK-ABGLEICH KENNT AUCH CORP-JOBS (emm482, Nutzer:
                # "Corp Jobs funktionieren exakt gleich wie normale Jobs?").
                # `_haken_jobs` entstand oben VOR dem Corp-Merge - ein Haken
                # auf einen Corp-Job galt damit als Fehlklick und flog raus,
                # obwohl haken_ohne_job "(oder der Corp)" zusagt. Und ein
                # gescheiterter Corp-Job-Abruf sperrt das Entfernen wie ein
                # gescheiterter Charakter-Abruf (emm351).
                for _cjl in (_corp.get("jobs") or {}).values():
                    for _j in _cjl or []:
                        _cpid = _j.get("product_type_id")
                        if not _cpid:
                            continue
                        if _j.get("status") == "delivered":
                            _haken_jobs["geliefert"].append(
                                {"product_type_id": _cpid,
                                 "completed_date": _j.get("completed_date"),
                                 "start_date": _j.get("start_date")})
                        else:
                            _haken_jobs["aktiv"].add(int(_cpid))
                if _corp.get("aktiv") and not _corp.get("jobs_ok", True):
                    _haken_jobs["voll"] = False
                # (emm1582) Alter der aeltesten weiterverwendeten Jobliste
                _alter1582 = list(_alt1582.values()) + [
                    _time_mod.time() - _gut1582[("corp", int(_ci))][0]
                    for _ci, _cj in (_corp.get("jobs") or {}).items()
                    if any(_j.get("alt_stand") for _j in (_cj or []))
                    and ("corp", int(_ci)) in _gut1582]
                _alt_min1582 = (max(_alter1582) / 60.0 if _alter1582
                                else None)

                # BLAUPAUSEN FRISCH MITHOLEN (Nutzer-Fund, Sitzung 8: "ich
                # habe neue Blueprints gekauft und ESI erkennt das nicht im
                # gespeicherten Bauplan"). Der gemeinsame Blaupausen-Cache
                # wurde bisher NUR bei 'Alles aus ESI laden' erneuert - der
                # Bestands-Refresh holte Assets und Jobs, aber keine
                # Blaupausen. Neue Kaeufe blieben damit fuer Runplaner UND
                # Blueprints-Tab unsichtbar, bis man den grossen Lade-Knopf
                # drueckte. Jetzt laufen sie hier mit (ein Abruf je
                # Charakter, wie Assets/Jobs auch).
                owned_bp_fresh = []
                # BLAUPAUSEN IN JOBS GETRENNT MERKEN (emm507): dieselbe
                # Aufteilung wie _bd_fetch_all_owned_blueprints - frei bleibt
                # frei (Entscheid 26.09.2026), aber der Blueprints-Reiter
                # erfaehrt, dass eine Blaupause im Kopier-/Forschungsjob
                # EXISTIERT, statt rot "completely missing" zu behaupten.
                bp_im_job_fresh = {}
                bp_fetch_ok = True
                _bauorte1501 = self._bau_alle_bauorte()
                _eltern1529 = {}   # Behaelter aller Charaktere (emm1529)
                for ch in chars:
                    try:
                        # jobs= : die oben schon geholte Liste, damit die
                        # Blaupausen in Jobs ohne zweiten Abruf wegfallen
                        # (esi.blaupausen_in_jobs, 26.09.2026). Charaktere
                        # ohne Job-Abruf holen sie sich selbst (None).
                        _bps1501 = esi.fetch_blueprints(
                            client_id, ch["character_id"],
                            jobs=(None if ch["character_id"] in _alt1582
                                  else jobs_by_char.get(ch["character_id"])),
                            mit_belegten=True)
                        # (emm1501) DER ORT JEDER BLAUPAUSE - wie beim grossen
                        # Abruf. Ohne verknuepfte Baustruktur zaehlt ohnehin
                        # alles; dann spart das den Asset-Abruf.
                        if _bauorte1501:
                            self._bp_orte_eintragen(client_id, ch, _bps1501,
                                                    _eltern1529)
                        for _b in _bps1501:
                            _b["char"] = str(ch.get("character_name")
                                             or ch.get("character_id"))
                            if _b.get("in_job"):
                                bp_im_job_fresh.setdefault(
                                    int(_b.get("type_id") or 0), []).append(_b)
                                continue
                            owned_bp_fresh.append(_b)
                    except Exception as _bp_err:
                        # Ein gescheiterter Charakter darf den ALTEN Cache
                        # nicht durch eine Teilliste ersetzen - sonst
                        # "verschwinden" Blaupausen und der Runplaner deckelt
                        # zu streng. Dann lieber beim alten Stand bleiben und
                        # den Grund nennen.
                        bp_fetch_ok = False
                        # de_scan4: aus - Beschriftung fuer fehler.log, nicht Oberflaeche
                        self._log_exception(
                            f"Bestand: Blaupausen "
                            f"{ch.get('character_name', '?')}", str(_bp_err))
                        # de_scan4: an
                        _bpf1868.append(
                            _txt("Blueprints: {name}").format(name=ch.get('character_name', '?')))
                        failed.append(_bpf1868[-1])
                # Corp-Blaupausen aus den gewaehlten Divisions dazu. Ein
                # gescheiterter Corp-Abruf steht schon in `failed`; dann gilt
                # dieselbe Regel wie bei den Charakteren: alter Vollstand
                # statt Teilliste.
                owned_bp_fresh.extend(_corp.get("blueprints") or [])
                # Corp-Blaupausen in laufenden Corp-Jobs: gleiche Im-Job-
                # Karte wie bei den Charakteren (REGEL CORP = CHARAKTER).
                for _b in (_corp.get("blueprints_belegt") or []):
                    _b["char"] = str(_b.get("_corp_name") or _txt("Corp"))
                    bp_im_job_fresh.setdefault(
                        int(_b.get("type_id") or 0), []).append(_b)
                if _corp.get("bp_ok") is False:
                    bp_fetch_ok = False
                # (emm1501) DIESELBE REGEL WIE DER GROSSE ABRUF: was nicht an
                # einer verknuepften Baustruktur liegt (oder dort im Job
                # steckt), kommt aus beiden Listen heraus und steht unter
                # "woanders" - sonst zaehlte nach jeder Bestands-
                # Aktualisierung wieder jede Blaupause.
                # (emm1529) der Ort haengt nicht daran, WESSEN Asset-Liste
                # den Behaelter nennt - ueber alle Charaktere neu aufloesen.
                self._bp_orte_nachziehen(
                    owned_bp_fresh + [_b for _l in bp_im_job_fresh.values()
                                      for _b in _l], _eltern1529)
                bp_woanders_fresh = self._bp_nach_ort_teilen(
                    owned_bp_fresh, bp_im_job_fresh)

                # GELIEFERTE Jobs flach einsammeln (fuer die automatische
                # Fortschritts-Erkennung eingefrorener Plaene): nur die vier
                # Felder, die _frozen_auto_checked braucht. Charakter-egal -
                # der Fortschritt zaehlt je ITEM, nicht je Haendepaar (wer den
                # Job gefahren hat, ist fuer "ist die Stufe durch?" egal).
                delivered_jobs = []
                for _ck1264, _jl in jobs_by_char.items():
                    for _j in _jl:
                        if _j.get("status") != "delivered":
                            continue
                        delivered_jobs.append({
                            # WER den Job gefahren hat (emm1264) - der Run
                            # planner zaehlt gelieferte Science-Jobs je
                            # Charakter der Zeile. Corp-Jobs tragen den
                            # Installer, Charakter-Jobs ihren Charakter.
                            "char_id": _j.get("installer_id") or _ck1264,
                            # (emm1522) fuer gerade abgeholte KOPIERJOBS:
                            # Runs je Kopie, und ob es ein Corp-Job war
                            # (dann landen die Kopien in der Corp-Liste).
                            "licensed_runs": _j.get("licensed_runs"),
                            # (emm1531) die Blaupause DES JOBS - fuer den
                            # Verbrauch seit dem vorigen Hangar-Stand.
                            "blueprint_type_id": _j.get("blueprint_type_id"),
                            "corp_id": _j.get("corporation_id"),
                            "product_type_id": _j.get("product_type_id"),
                            "activity_id": _j.get("activity_id"),
                            "runs": _j.get("runs"),
                            "completed_date": _j.get("completed_date"),
                            # (emm1557) GELUNGENE VERSUCHE eines
                            # abgelieferten Invention-Jobs - fuer Kopien,
                            # die EVEs Blaupausen-Liste noch nicht zeigt
                            # (`inv_frische_lage`). GEFUNDEN in der
                            # Durchsicht: ohne diese Zeile kam die Zahl im
                            # Bauplan nie an.
                            "successful_runs": _j.get("successful_runs"),
                            # JOB-ID UND START (Stufe B, 21.09.2026): ohne
                            # beide laesst sich ein Job weder dauerhaft einem
                            # Plan zuordnen noch gegen einen Klick halten -
                            # der Klick gilt nur fuer Jobs, die NACH ihm
                            # gestartet wurden. ESI liefert beides schon
                            # (s. esi.fetch_active_jobs), es wurde hier nur
                            # weggeworfen.
                            "job_id": _j.get("job_id"),
                            "start_date": _j.get("start_date"),
                        })

                _gez1585 = {}

                _halter1891 = {}      # {Item: aeltester Stand, der es zeigt}

                def _halter_dazu(ware, ts):
                    for _t, _q in (ware or {}).items():
                        if ts and int(_q or 0) > 0:
                            _halter1891[int(_t)] = min(
                                float(ts), _halter1891.get(int(_t), float(ts)))

                def _nach_stand1647(orte=None):
                    """Jobs, deren Material der gemeldete Hangar noch zeigt
                    (emm1647, Regel in `jobs_nach_stand`). Vorher kommt das
                    Alter der CORP-HANGARS in `ages`: der aelteste Stand
                    gilt - bisher zaehlten nur die Charaktere (CORP =
                    CHARAKTER), und ein Corp-Job von eben gab Material frei,
                    das der alte Corp-Stand noch mitzaehlte."""
                    ages.extend(max(0.0, _time_mod.time() - _a) for _a in
                                (_corp.get("asset_ts") or {}).values())
                    from .mw_helpers import jobs_nach_stand as _jns1647
                    return sorted(_jns1647(
                        jobs_by_char, esi._assets_meta, self._iso_job_ts,
                        rueckfall=((_time_mod.time() - max(ages))
                                   if ages else None), orte=orte))

                def _am_ort1817(orte=None):
                    """ALLE Jobs an den gezaehlten Bauorten (emm1817) - fuer
                    eingefuegten Bestand, der seinen eigenen Zeitpunkt hat
                    (`_einfuegung_jobs`)."""
                    from .mw_helpers import jobs_nach_stand as _jns1817
                    return sorted(_jns1817(jobs_by_char, {}, self._iso_job_ts,
                                           rueckfall=1.0, orte=orte))

                def _hangar_ts1585():
                    """Juengster Hangar-Stand aller gezaehlten Charaktere und
                    Corps; ohne Datenstand gilt der Abruf selbst."""
                    _z = [esi._assets_meta.get(int(_c)) for _c in jobs_by_char]
                    return max([_t for _t in _z if _t] or [_time_mod.time()])

                def _virtual_stock():
                    """Virtueller Bestand aus Jobs, deren Output existiert ODER
                    sicher entstehen wird. Doppelzählung ausgeschlossen (die
                    Inputs verlassen die Assets beim Jobstart, der Output ist
                    noch nirgends):
                    - 'ready' (fertig, nicht abgeliefert - ESI meldet das als
                      'active' mit abgelaufenem end_date, s. job_is_finished).
                    - 'delivered': nur wenn die Ablieferung NACH dem Asset-
                      Zeitstempel lag (sonst zählt sie der Asset-Stand schon).
                    - LAUFENDE Jobs ('active', end_date in der Zukunft) - auf
                      Nutzer-Wunsch: ein laufender Run ist ein Run, den der
                      Runplaner nicht nochmal einplanen darf; der Output ist
                      "in der Pipeline". Risiko bewusst akzeptiert: bricht man
                      den Job ab, fehlt das Material wieder. 'paused' zählt
                      NICHT (kann ewig stehen).
                    Output-Menge = Runs x Ausstoß/Run (SDE)."""
                    recipes = getattr(self, "_bd_recipes", None)
                    _gez1585.clear()
                    if recipes is None:
                        return {}, 0, 0, 0, 0
                    # (emm1869) EINE Stelle fuer das Fenster und den stillen
                    # Plan: `mw_helpers.job_ware`.
                    from .mw_helpers import job_ware as _jw1869
                    _v1869, _g1869, *_z1869 = _jw1869(
                        jobs_by_char, recipes.product_to_bp, esi._assets_meta,
                        esi._jobs_meta, self._iso_job_ts, esi.job_is_finished)
                    _gez1585.update(_g1869)
                    return (_v1869, *_z1869)

                if _no_locs:
                    _virt, _nr, _nf, _nrun, _units = _virtual_stock()
                    # assets/virt_map GETRENNT zurückgeben: nur so kann die
                    # Herkunft je Item auseinandergehalten werden (und nur so
                    # kann eine Einfügung den LAGER-Anteil ersetzen, ohne die
                    # Pipeline mit zu überschreiben).
                    return {"agg": dict(_virt), "assets": {},
                            "owned_bp": owned_bp_fresh if bp_fetch_ok else None,
                            "bp_im_job": bp_im_job_fresh if bp_fetch_ok else None,
                            "bp_woanders": bp_woanders_fresh,
                            "virt_map": dict(_virt), "located": False,
                            "no_locations": True, "active": active_by_product,
                            "delivered": delivered_jobs, "haken_jobs": _haken_jobs,
                            "jobs_alt_min": _alt_min1582,
                            "gezaehlt": dict(_gez1585),
                            "hangar_ts": _hangar_ts1585(),
                            "am_ort": _am_ort1817(),
                            "bp_failed": _bpf1868, "failed": failed, "luecke": _luecke1864, "age": None, "corp": _corp,
                            "virtual": {"ready": _nr, "fresh": _nf,
                                        "running": _nrun, "units": _units}}
                # CONTAINER-WURZELN (emm807): item_id -> Station/Struktur,
                # aus denselben Asset-Abrufen - fuer den Blueprints-Reiter
                # ("location unknown" bei Blaupausen im Container).
                _bp_orte807 = {}
                if locs:
                    # Ortsgebunden: Assets AN den verknüpften Strukturen -
                    # aber von ALLEN Pool-Charakteren (jedes Rollen-Häkchen),
                    # nicht nur vom je Struktur verknüpften Charakter.
                    # Nutzer-Setup "gemeinsames Inventar, verteilt auf
                    # Charaktere": das Material eines anderen Häkchen-Chars an
                    # derselben Struktur zählte vorher NICHT zum Bestand ->
                    # zweite Wurzel des "Reaktionen verschwinden nie"-Falls.
                    cmap0 = {c["character_id"]: c.get("character_name", "?")
                             for c in chars}
                    _loc_ids = list(locs.keys())
                    _pool = [c for c in relevant_chars0
                             if c["character_id"] in cmap0]
                    _loc_diag = {}   # Messung je Charakter (Aufgabe 0b)
                    for ch in _pool:
                        cid = ch["character_id"]
                        try:
                            _dg = {}
                            a = esi.assets_at_locations(client_id, cid,
                                                        _loc_ids, diag_out=_dg,
                                                        orte_out=_bp_orte807)
                            _loc_diag[cmap0.get(cid, cid)] = _dg
                            for t, q in (a or {}).items():
                                agg[int(t)] = agg.get(int(t), 0) + int(q)
                            _halter_dazu(a, esi._assets_meta.get(int(cid)) or 1.0)
                            _age = esi.assets_age_seconds(cid)
                            if _age is not None:
                                ages.append(_age)
                        except Exception as _af_err:
                            # de_scan4: aus - Beschriftung fuer fehler.log, nicht Oberflaeche
                            self._log_exception(
                                f"Bestand: Assets {cmap0.get(cid, cid)}",
                                str(_af_err))
                            # de_scan4: an
                            failed.append(f"Assets: {cmap0.get(cid, cid)}")
                            _luecke1864.append(str(cmap0.get(cid, cid)))
                    _halter_dazu(_corp.get("summe"), min(
                        (_corp.get("asset_ts") or {}).values(), default=1.0))
                    # CORP-HANGAR an denselben Strukturen dazu (1.0.8).
                    for t, q in (_corp.get("summe") or {}).items():
                        agg[int(t)] = agg.get(int(t), 0) + int(q)
                    _assets_only = dict(agg)      # vor dem Aufaddieren merken
                    _virt, _nr, _nf, _nrun, _units = _virtual_stock()
                    for t, q in _virt.items():
                        agg[t] = agg.get(t, 0) + q
                    return {"agg": agg, "assets": _assets_only,
                            "bp_orte": _bp_orte807,
                            "owned_bp": owned_bp_fresh if bp_fetch_ok else None,
                            "bp_im_job": bp_im_job_fresh if bp_fetch_ok else None,
                            "bp_woanders": bp_woanders_fresh,
                            "virt_map": dict(_virt),
                            "loc_diag": _loc_diag, "loc_ids": _loc_ids,
                            "located": True, "loc_names": loc_names,
                            "active": active_by_product,
                            "delivered": delivered_jobs, "haken_jobs": _haken_jobs,
                            "jobs_alt_min": _alt_min1582,
                            "gezaehlt": dict(_gez1585),
                            "hangar_ts": _hangar_ts1585(),
                            # vor "age": ergaenzt `ages` um die Corp
                            "nach_stand": _nach_stand1647(_loc_ids),
                            "halter": _halter1891,
                            "am_ort": _am_ort1817(_loc_ids),
                            "bp_failed": _bpf1868, "failed": failed, "luecke": _luecke1864, "age": max(ages) if ages else None,
                            "corp": _corp,
                            "virtual": {"ready": _nr, "fresh": _nf,
                                        "running": _nrun, "units": _units}}
                # Fallback: keine Verknüpfung -> altes Verhalten (alle Orte), aber
                # ehrlich kennzeichnen, damit der Nutzer weiß, dass es nicht
                # ortsgebunden ist. NUR die für Bauen/Reaktionen markierten
                # Charaktere zählen (bau_build_chars/bau_reaction_chars) - ein
                # unbeteiligter Handels-Alt, der zufällig irgendwo Material
                # liegen hat, das er nie an die Struktur liefert, darf nicht
                # als "schon vorhanden" durchgehen (führte dazu, dass Material
                # als gedeckt galt, obwohl es real nicht an der Struktur war).
                relevant_ids = relevant_ids0
                relevant_chars = relevant_chars0
                for ch in relevant_chars:
                    try:
                        from .mw_helpers import verlinkte_struktur_ids as _vsi1243
                        a = esi.fetch_assets(client_id, ch["character_id"],
                                             orte_out=_bp_orte807,
                                             frachter_orte=_vsi1243(
                                                 self.settings))
                        for t, q in (a or {}).items():
                            agg[int(t)] = agg.get(int(t), 0) + int(q)
                        _halter_dazu(a, esi._assets_meta.get(
                            int(ch["character_id"])) or 1.0)
                        _age = esi.assets_age_seconds(ch["character_id"])
                        if _age is not None:
                            ages.append(_age)
                    except Exception as _af2_err:
                        # de_scan4: aus - Beschriftung fuer fehler.log, nicht Oberflaeche
                        self._log_exception(
                            f"Bestand: Assets {ch.get('character_name', '?')}",
                            str(_af2_err))
                        # de_scan4: an
                        failed.append(f"Assets: {ch.get('character_name', '?')}")
                        _luecke1864.append(str(ch.get("character_name", "?")))
                _halter_dazu(_corp.get("summe"), min(
                    (_corp.get("asset_ts") or {}).values(), default=1.0))
                # CORP-HANGAR ueberall dazu (1.0.8).
                for t, q in (_corp.get("summe") or {}).items():
                    agg[int(t)] = agg.get(int(t), 0) + int(q)
                _assets_only = dict(agg)          # vor dem Aufaddieren merken
                _virt, _nr, _nf, _nrun, _units = _virtual_stock()
                for t, q in _virt.items():
                    agg[t] = agg.get(t, 0) + q
                return {"agg": agg, "assets": _assets_only,
                       "bp_orte": _bp_orte807,
                       "virt_map": dict(_virt), "located": False,
                       "limited_to_build_chars": bool(relevant_ids),
                       "active": active_by_product,
                       "delivered": delivered_jobs, "haken_jobs": _haken_jobs,
                            "jobs_alt_min": _alt_min1582,
                            "gezaehlt": dict(_gez1585),
                            "hangar_ts": _hangar_ts1585(),
                       "nach_stand": _nach_stand1647(),
                       "halter": _halter1891,
                       "am_ort": _am_ort1817(),
                       "bp_failed": _bpf1868, "failed": failed, "luecke": _luecke1864, "age": max(ages) if ages else None,
                       "corp": _corp,
                       "virtual": {"ready": _nr, "fresh": _nf,
                                   "running": _nrun, "units": _units}}

            def adone(result):
                if _gen1588 != getattr(self, "_bd_stock_gen", None):
                    return                 # emm1588: Haken aus / anderer Plan
                self._bd_stock_busy_seit = None       # emm1149: fertig
                _lade_popup("bestand", False)         # emm1440
                agg = result.get("agg", {})
                located = result.get("located", False)
                limited = result.get("limited_to_build_chars", False)
                failed = result.get("failed") or []
                # (emm1868) EINE GESCHEITERTE BLAUPAUSEN-ABFRAGE IST KEINE
                # LUECKE IM BESTAND. GEMESSEN an seinem Stand vom 29.12.2026
                # (EVEs Antworten von 15:45, nur die Blaupausen fehlten):
                # Hangar und Jobs waren vollstaendig, trotzdem galt alles als
                # unvollstaendig. Dann haelt der vordere Plan auch das fest,
                # was er erst noch baut - und der hintere verlangte 26 Posten
                # (326'613 Ceramic Powder, 280'390 Fernite Alloy ...), die
                # alle da lagen. Bei wem die Corp-Blaupausen NIE lesbar sind,
                # war das der Dauerzustand.
                _nurbp1868 = set(result.get("bp_failed") or ())
                self._bd_bp_abruf_fehl = bool(_nurbp1868)
                _unvoll1868 = [_f for _f in failed if _f not in _nurbp1868]
                # ... und ALLES andere, was scheiterte, ist eine - auch, was
                # keinen eigenen Namen nennt (Corporation unbekannt: ihr
                # Hangar und ihre Jobs fehlen, `luecke` blieb leer).
                # Blaupausen zaehlen nur mit, solange noch NIE eine Liste da
                # war: dann plant die Invention neu, was er schon erfunden hat
                # (gemessen: 40 Datacores zu viel).
                self._bd_stock_luecke = sorted(
                    set(result.get("luecke") or []) or set(_unvoll1868)
                    or (_nurbp1868 if getattr(
                        self, "_bd_owned_bp_cache", None) is None else set()))
                age = result.get("age")
                _manual = getattr(self, "_bd_manual_stock", None) or {}
                _assets = result.get("assets")
                if _assets is None:                # Rückfall für alte Pfade
                    _assets = dict(agg)
                _virt_map = result.get("virt_map") or {}
                _frozen = getattr(self, "_bd_frozen", None)
                # ZEITSTEMPEL der ESI-Bestandsdaten (Punkt 3): daran misst
                # sich, ob eine Einfügung noch gilt. Kein Alter, aber Assets
                # angekommen -> als "jetzt" werten; gar keine Lagerdaten
                # (Scope zählt nichts / Abruf leer) -> None, dann gilt die
                # Einfügung, weil ESI schlicht nichts weiß.
                _now = _time_mod.time()
                if age is not None:
                    self._bd_esi_stock_ts = _now - float(age)
                elif _assets:
                    self._bd_esi_stock_ts = _now
                else:
                    self._bd_esi_stock_ts = None
                # BIS WANN HAT ESI DEN BESTAND GESEHEN (Sitzung 10, fuer die
                # mitlaufende Reservierung): dieselbe Zahl, nur dauerhaft am
                # gespeicherten Plan statt nur am offenen Fenster. Die
                # Reservierung gibt die Zutaten eines abgehakten Runs erst
                # frei, wenn der Bestand JUENGER ist als der Haken - sonst
                # gibt der Plan sie frei, waehrend ESI sie noch als vorhanden
                # meldet (Nutzer: "die ESI aktualisiert nur alle Stunde").
                _sst = getattr(self, "_bd_esi_stock_ts", None)
                if _sst is not None:
                    _pid_s = getattr(self, "_bd_open_plan_id", None)
                    if _pid_s is not None:
                        for _p_s in (self.settings.get("bau_saved_plans", [])
                                     or []):
                            if _p_s.get("id") == _pid_s:
                                _fr_s = _p_s.get("frozen")
                                if isinstance(_fr_s, dict):
                                    _fr_s["stock_seen_ts"] = float(_sst)
                                    config.save_settings(self.settings)
                                break
                # NUTZER-WUNSCH (Sitzung 8): Zeitpunkt der letzten
                # Bestands-AENDERUNG festhalten, nicht nur des Abrufs.
                # `vollstaendig=not failed`: ist auch nur ein Charakter-Abruf
                # gescheitert, ist der Bestand unvollstaendig - daraus wuerde
                # sonst eine Schein-Aenderung, und die Anzeige waere wertlos.
                try:
                    # emm797: das ECHTE Datenalter mitgeben (wann ESI den
                    # Bestand gesehen hat), nicht die Abruf-Wanduhr.
                    _stand = store.note_asset_snapshot(
                        _assets, vollstaendig=not _unvoll1868, daten_ts=_sst)
                    self._bd_update_esi_stand(_stand)
                except Exception as _snap_err:
                    self._log_exception("Bestands-Zeitstempel", str(_snap_err))
                # DASSELBE STUECK IM HANGAR UND IM JOB (emm1585, Regel in
                # `doppelt_gemeldet`) - VOR der Uebergabe-Frist, damit sie den
                # Ueberschuss nicht noch 65 min festhaelt. Die Pipeline wird
                # selbst kleiner (auch `_bd_pipeline_live`): der Hangar-Anteil
                # wird spaeter als "Bestand minus Pipeline" gerechnet.
                try:
                    _ab1585, _korr1585 = self._doppelt_abzug1585(
                        _assets, result, _unvoll1868, _now)
                except Exception as _e1585:
                    _ab1585, _korr1585 = {}, {}
                    self._log_exception("Stock: counted twice", str(_e1585))
                # (emm1647) was mitzaehlt, je Job (fuer das Einfrieren); fertig,
                # aber noch nicht abgeholt - ohne die Items, deren Job-Ware
                # der Hangar schon meldet; und Jobs, deren Material er noch
                # zeigt.
                # (emm1831) JEDER JOB, DESSEN WARE HIER ALS JOB ZAEHLT, auch
                # der noch laufende und der frisch abgelieferte. GEMESSEN an
                # "Multi Build Plan 2" (29.12.2026): neun Fernite-Jobs von
                # Plan 1 wurden Sekunden nach dem Abruf fertig. Nach der Uhr
                # galten sie als abgeliefert, im gezaehlten Hangar lag ihre
                # Ware aber nicht - Plan 2 verlangte 104'119 Fernite Alloy
                # nach, obwohl nichts fehlte. Es gilt der Stand des Abrufs,
                # nicht die Uhr danach.
                self._bd_gezaehlt = dict(result.get("gezaehlt") or {})
                self._bd_ready_offen = {
                    int(_j1647) for _j1647, _d1647 in self._bd_gezaehlt.items()
                    if _d1647.get("pid") not in (_ab1585 or {})}
                self._bd_nach_stand = {
                    int(_j1647) for _j1647 in (result.get("nach_stand") or ())}
                self._bd_halter_ts = dict(result.get("halter") or {})   # emm1891
                from .stiller_plan import esi_zeiten
                self._bd_esi_zeiten = esi_zeiten(self)              # emm1869
                self._bd_jobs_am_ort = {                        # emm1817
                    int(_j1817) for _j1817 in (result.get("am_ort") or ())}
                if _ab1585:
                    agg = dict(agg)
                    _virt_map = dict(_virt_map)
                    for _t1585, _q1585 in _ab1585.items():
                        _q1585 = min(_q1585, _virt_map.get(_t1585, 0))
                        agg[_t1585] = max(0, agg.get(_t1585, 0) - _q1585)
                        _virt_map[_t1585] = _virt_map.get(_t1585, 0) - _q1585
                # UEBERGABE-FRIST (emm1531, Regel in `uebergabe_frist`): was
                # seit dem vorigen Abruf aus Lager + Pipeline verschwand,
                # ohne dass ein Job es verbraucht hat, zaehlt noch bis zu
                # 65 min als UNTERWEGS zwischen den Charakteren. Der Zuschlag
                # laeuft wie Pipeline mit (eine Einfuegung von Hand ersetzt
                # nur den Lager-Anteil - eingefuegte Posten bekommen deshalb
                # gar keinen Zuschlag, s. `_uebergabe_zuschlag`). Die ROHE
                # Pipeline bleibt fuers Protokoll, wie sie ist.
                _virt_roh1531 = dict(_virt_map)
                try:
                    _zu1531 = self._uebergabe_zuschlag(agg, result, _unvoll1868,
                                                       _sst, _now,
                                                       korrektur=_korr1585)
                except Exception as _e1531:
                    _zu1531 = {}
                    self._log_exception("Stock: handover grace", str(_e1531))
                if _zu1531:
                    agg = dict(agg)
                    _virt_map = dict(_virt_map)
                    for _t1531, _q1531 in _zu1531.items():
                        agg[_t1531] = agg.get(_t1531, 0) + _q1531
                        _virt_map[_t1531] = _virt_map.get(_t1531, 0) + _q1531
                if _frozen:
                    _fs = {int(k): int(v) for k, v
                           in (_frozen.get("stock") or {}).items()}
                    # Letzten LIVE-Stand merken: "Neu berechnen" setzt den
                    # Bestand sonst wieder hart auf den Einfrier-Stand und
                    # die gerade gutgeschriebenen Zuwächse wären bis zum
                    # nächsten Abruf wieder weg.
                    self._bd_live_stock = dict(agg)
                    self._bd_live_stock_von = _frozen.get("ts")    # emm1613
                    # Beim eingefrorenen Plan ist der Einfrier-Stand nicht in
                    # Lager/Pipeline zerlegbar - er zählt komplett als
                    # "ESI-Seite" (die Pipeline steckt bereits drin).
                    self._bd_esi_stock_base = self._merge_frozen_stock(_fs, agg)
                    self._bd_virt_stock = {}
                else:
                    self._bd_esi_stock_base = dict(_assets)
                    self._bd_virt_stock = dict(_virt_map)
                # KEIN stilles Überschreiben mehr: die Einfügung ersetzt nur
                # den Lager-Anteil, gilt nur solange sie neuer ist als ESI
                # (bzw. dauerhaft), und die Herkunft wird je Item mitgeführt.
                # ROH (alle laufenden Jobs aller Charaktere) und GEFILTERT
                # (nur die DIESES Plans, Nutzer 28.09.2026 - s.
                # `_aktive_jobs_filtern`).
                self._bd_active_jobs_alle = result.get("active") or {}
                self._bd_active_jobs_map = dict(self._bd_active_jobs_alle)
                # Gelieferte Jobs fuer die Fortschritts-Erkennung eingefrorener
                # Plaene merken - VOR rebuild(), damit der Runplaner-Aufbau
                # sie im selben Durchlauf schon sieht. (emm1640) Jetzt schon
                # vor dem Bestand: die Klicks ALLER Plaene werden zuerst
                # ausgewertet, sonst haelt ein anderer Plan Material fest,
                # das seine eben gestarteten Jobs laengst verbraucht haben.
                self._bd_delivered_jobs = result.get("delivered") or []
                self._bd_jobs_voll = not _unvoll1868     # emm1639/emm1868
                try:
                    # (emm1647) abgebrochene Jobs verlieren ihren Plan
                    store.job_zuordnung_jobs_loeschen(esi._jobs_abgebrochen)
                    self._inv_staende_genau(result.get("owned_bp"))
                    self._inv_staende_nachziehen()
                except Exception as _ab_e:
                    self._log_exception("Jobs: cancelled", str(_ab_e))
                try:
                    self._klicks_aller_plaene()
                except Exception as _ka_e:
                    self._log_exception("Jobs: clicks of all plans", str(_ka_e))
                try:
                    self._aktive_jobs_filtern()
                except Exception as _af_e:
                    self._log_exception("Laufende Jobs filtern", str(_af_e))
                # (emm1638) DIE JOBS ZUERST, DANN DER BESTAND: hier stand der
                # Bestand VOR den Jobs - `_fremde_pipeline_umstritten` sah
                # beim ersten Abruf nach dem Oeffnen noch die alte (leere)
                # Job-Liste, und was ein anderer, nicht reservierter Plan
                # gerade baut, galt als eigenes Lager. Nachgestellt an seinen
                # Plaenen: 248'085 statt 330'780 Runs, 15 Einkaufsposten zu
                # klein; erst der zweite Abruf war richtig.
                agg, _src = self._recompute_bd_stock()
                # Blaupausen-Cache erneuern - NUR wenn der Abruf fuer ALLE
                # Charaktere gelang (None = mindestens einer scheiterte, dann
                # bleibt der alte Stand; eine Teilliste waere schlimmer als
                # ein veralteter Vollstand). rebuild() unten liest den Cache
                # ueber _resolve_per_item_bp_cap - der Runplaner passt seine
                # Blaupausen-Deckel damit im selben Durchlauf an.
                if result.get("owned_bp") is not None:
                    self._bd_owned_bp_cache = result["owned_bp"]
                    # ... und die Im-Job-Karte dazu (emm507) - dieselbe
                    # Quelle, derselbe Zeitpunkt: zwei Staende waeren eine
                    # zweite Wahrheit (Regel 9).
                    self._bd_bp_im_job = result.get("bp_im_job") or {}
                    self._bd_bp_woanders = result.get("bp_woanders") or {}   # emm1501
                # Rohschichten fuer planer_diagnose.txt (26.09.2026): Hangar
                # ohne Pipeline und die Pipeline allein - nur zum Aufschreiben.
                self._bd_hangar_only = dict(_assets)
                # Container-Wurzeln fuer den Blueprints-Reiter (emm807).
                self._bd_bp_orte = dict(result.get("bp_orte") or {})
                self._bd_pipeline_live = dict(_virt_roh1531)   # roh, ohne "unterwegs"
                self._bd_jobs_da = True      # emm1582, s. _zeilenbild_pflegen
                # ZEITSTEMPEL DER JOB-DATEN. Ohne ihn kann die
                # Verlust-Warnung nicht wissen, ob sie auf frische Zahlen
                # schaut - und wuerde bei veralteten Job-Daten einen
                # Fehlbedarf melden, den es nicht gibt: verbrauchtes
                # Grundmaterial sieht dann aus wie verlorenes.
                import time as _t_jobs
                self._bd_jobs_ts = _t_jobs.time()
                # FEHLKLICK-ABGLEICH (emm350) VOR dem Neuaufbau, damit der
                # Runplaner gleich ohne den falschen Haken erscheint.
                try:
                    self._haken_ohne_job_pruefen(result)
                except Exception as _hj_e:
                    self._log_exception("Haken ohne Job", str(_hj_e))
                # (emm1143) laeuft "Alles aus ESI" noch, rechnet DER gleich.
                self._bd_rebuild_oder_sammeln("stock")
                # Datenalter sichtbar machen (CCP cacht /assets/ ~1 h): so sieht
                # man sofort, ob frisch abgelieferte Outputs schon drin sein
                # KÖNNEN - statt sich über "nicht erkannte" Reaktionen zu wundern.
                parts = []
                # (emm1531) SICHTBAR, nicht versteckt: was die Uebergabe-
                # Frist gerade haelt.
                _unt1531 = getattr(self, "_bd_unterwegs", None) or {}
                if _unt1531:
                    parts.append(_txt(
                        "{n} item type(s) left a hangar without a job \u2013 "
                        "they count for up to 65 min as handed to another "
                        "character; if you sold or gave them away, they are "
                        "missing").format(n=len(_unt1531)))
                if _manual:
                    _n_act = sum(1 for _i in (_src or {}).values()
                                 if _i.get("src") == "manuell")
                    if getattr(self, "_bd_manual_only", False):
                        parts.append(_txt("ONLY pasted stock: {n} item(s) \u2013 "
                                          "ESI hangar stock is OFF for this plan (job "
                                          "pipeline still counts)").format(n=len(_manual)))
                    elif _n_act:
                        parts.append(_txt("{n} item(s) from PASTED stock (").format(
                                         n=_n_act) +
                                     self._stock_age_text(
                                         getattr(self, "_bd_manual_ts", None))
                                     + (_txt(", permanent")
                                        if getattr(self, "_bd_manual_perm", False)
                                        else _txt(", newer than ESI")) + ")")
                    else:
                        parts.append(_txt("{n} pasted item(s) SUPERSEDED \u2013 the "
                                          "ESI data is fresher by now, ESI counts again"
                                          ).format(n=len(_manual)))
                if result.get("no_locations") and not getattr(
                        self, "_bd_nostruct_warned", False):
                    # EINMAL pro Dialog deutlich warnen, nicht nur eine Zeile
                    # in die Seitenleiste schreiben. Diese Warnung war der
                    # einzige Hinweis darauf, dass GAR KEIN Lagerbestand
                    # gezaehlt wird - sie darf nicht in einem Info-Block
                    # untergehen, den man ausblendet.
                    self._bd_nostruct_warned = True
                    from PySide6.QtWidgets import QMessageBox as _QMB2
                    _QMB2.warning(
                        dlg, _txt("No hangar stock is counted"),
                        _txt("None of your build structures is linked to a real EVE "
                             "structure.\n\nIn the \u201eBuild structures only\u201c scope, "
                             "therefore NO hangar stock is counted at all \u2013 only "
                             "running and finished jobs. The build costs are too high "
                             "because of this.\n\nFix: Structures tab \u2192 \u201e "
                             "Find locations and link all\u201c.\nImmediate workaround: set "
                             "the stock scope here on the right to \u201e "
                             "Everywhere\u201c."))
                if result.get("no_locations"):
                    # Die Struktur(en) BEIM NAMEN nennen und sagen, WO man es
                    # einstellt - "keine Struktur verknuepft" allein liess den
                    # Nutzer im Regen (er hatte ja Strukturen angelegt).
                    _unlinked = [str(_b.get("name") or "?") for _b in
                                 (self.settings.get("bau_structures", []) or [])
                                 if not _b.get("link_structure_id")]
                    _who = (": " + ", ".join(_unlinked[:4])
                            + ("\u2026" if len(_unlinked) > 4 else "")
                            ) if _unlinked else ""
                    parts.append(
                        _txt("\u26a0 None of your build structures is linked to a REAL "
                             "EVE structure") + _who
                        + _txt(" \u2013 in the \u201eBuild structures only\u201c scope, "
                               "therefore NO hangar stock is counted at all (only "
                               "running/finished jobs).\n   Fix: Structures tab \u2192 "
                               "Edit \u2192 field \u201e Real EVE structure\u201c. "
                               "Immediate workaround: scope to \u201e "
                               "Everywhere\u201c."))
                elif located and result.get("loc_names"):
                    parts.append(_txt("Stock only from: ")
                                 + ", ".join(result["loc_names"]))
                    # MESSUNG (Aufgabe "Bestand erreicht den Bauplan nicht"):
                    # Assets kamen an, aber KEINE Zeile haengt an den
                    # verknuepften structure_ids -> das ist die praezise
                    # Aussage, keine Vermutung. Moegliche Ursachen benennen
                    # und die Rohzahlen ins Fehlerprotokoll schreiben, damit
                    # die Ursache beim Nutzer OHNE Raten bestimmbar ist.
                    _ld = result.get("loc_diag") or {}
                    # MESSZEILE (emm1243): was aus dem Laderaum der
                    # Frachtschiffe an den Bau-Orten in den Bestand kam.
                    try:
                        _lz1243 = "plan stock: hauler cargo %d ship(s), %d " \
                            "type(s), %d unit(s)" % (
                                sum(int(((d or {}).get("laderaum") or {})
                                        .get("schiffe") or 0)
                                    for d in _ld.values()),
                                sum(int(((d or {}).get("laderaum") or {})
                                        .get("typen") or 0)
                                    for d in _ld.values()),
                                sum(int(((d or {}).get("laderaum") or {})
                                        .get("stueck") or 0)
                                    for d in _ld.values()))
                        if getattr(self, "_laderaum_log", None) != _lz1243:
                            self._laderaum_log = _lz1243
                            self._log_step(_lz1243)
                    except Exception:
                        pass
                    _rt = sum(int((d or {}).get("rows_total") or 0)
                              for d in _ld.values())
                    _ra = sum(int((d or {}).get("rows_at_loc") or 0)
                              for d in _ld.values())
                    if _rt and not _ra:
                        parts.append(_txt(
                            "\u26a0 NOT a single asset was found at the linked "
                            "structures \u2013 but the characters have {n} asset rows at "
                            "OTHER locations.\n   Typical causes: material sits in the "
                            "CORP hangar (the character-assets endpoint does not "
                            "return it \u2013 workaround: paste stock, \u201epermanent\u201c), "
                            "it sits with a character WITHOUT a role tick, or the link "
                            "points to a different structure_id. Details in fehler.log."
                        ).format(n=f"{_rt:,}".replace(",", "'")))
                        # de_scan2: aus  (fehler.log-Eintrag, nie in der Oberflaeche)
                        self._log_exception(
                            "Bestand-Ort",
                            "Ortsgebundener Abruf fand an den verknuepften "
                            "Strukturen keine Assets.\n"
                            f"loc_ids={result.get('loc_ids')}\n"
                            f"loc_names={result.get('loc_names')}\n"
                            + "\n".join(
                                f"  {n}: gesamt={d.get('rows_total')} "
                                f"an_orten={d.get('rows_at_loc')} "
                                f"je_ort={d.get('per_loc')}"
                                for n, d in _ld.items()) + "\n")
                _npool = len(self._runplan_pool_char_ids(self.settings))
                        # de_scan2: an
                # CORP-HANGAR (1.0.8): sagen, WAS gezaehlt wurde und WARUM
                # etwas nicht - "0 Bestand" allein liesse den Nutzer raten.
                _ci = result.get("corp") or {}
                if _ci.get("aktiv"):
                    if _ci.get("keine_division"):
                        parts.append(_txt(
                            "⚠ Corp hangars are ON, but no division is "
                            "selected – Settings → Corporation."))
                    for _c in _ci.get("corps") or []:
                        parts.append(_txt(
                            "Corp stock: {corp} via {char} – {divs} "
                            "({n} rows)").format(
                                corp=_c.get("name"), char=_c.get("via"),
                                divs=", ".join((_c.get("divisions") or {}).values()),
                                n=_c.get("rows", 0)))
                    if _ci.get("relink"):
                        parts.append(_txt(
                            "⚠ Re-link {names}: linked before the corp switch "
                            "was turned on, the login has no corp permission yet."
                        ).format(names=", ".join(_ci["relink"])))
                    if _ci.get("ohne_rolle"):
                        parts.append(_txt(
                            "⚠ No linked character holds the Director role in "
                            "{corps} – that corp hangar is NOT counted."
                        ).format(corps=", ".join(_ci["ohne_rolle"])))
                if _npool:
                    parts.append(_txt("Stock pool: {n} characters (all with role "
                                      "ticks)").format(n=_npool))
                if _frozen:
                    parts.append(_txt("Base frozen \u00b7 intermediates BUILT "
                                      "since are credited live"))
                _v = result.get("virtual") or {}
                if _v.get("units"):
                    _bits = []
                    if _v.get("ready"):
                        _bits.append(_txt("{n} finished (still to deliver!)").format(n=_v['ready']))
                    if _v.get("fresh"):
                        _bits.append(_txt("{n} freshly delivered").format(n=_v['fresh']))
                    if _v.get("running"):
                        _bits.append(_txt("{n} RUNNING (pipeline)").format(n=_v['running']))
                    parts.append(_txt("\u2795 {units} units from {jobs} jobs counted in").format(
                        units=f"{_v['units']:,}".replace(",", "'"), jobs=" + ".join(_bits)))
                if age is not None:
                    mins = int(age // 60)
                    parts.append(_txt("Stock per ESI \u00b7 as of {m} min ago").format(m=mins))
                    if mins >= 30:
                        parts.append(_txt("\u26a0 ESI caches assets for up to 1 h \u2013 "
                                          "freshly delivered items may still be missing"))
                _fail_zeile = None
                if failed:
                    parts.append(_txt("\u26a0 Not loadable: {what} \u2013 the plan "
                                      "calculates WITHOUT their stock!").format(
                                          what=", ".join(failed)))
                    _ja1582 = result.get("jobs_alt_min")
                    if _ja1582 is not None:
                        parts[-1] += " " + _txt(
                            "Jobs that did not load count as last seen "
                            "{m} min ago.").format(m=int(_ja1582))
                    # STRUKTURELL GEMERKT, nicht am Wortlaut wiedererkannt
                    # (die dokumentierte Falle "uebersetzte Meldung nie am
                    # Wortlaut erkennen") - der Sichtbarkeits-Filter unten
                    # braucht genau diese eine Zeile.
                    _fail_zeile = parts[-1]
                # 🔒-RESERVIERUNGEN SICHTBAR MACHEN: der Abzug passiert in
                # _recompute_bd_stock (das adone unten anstoesst) - ein
                # still schrumpfender Bestand waere eine neue Falle. Namen
                # der reservierenden Plaene und abgezogene Stueckzahl klar
                # benennen (Arbeitsregel 6/10).
                _ra = getattr(self, "_bd_reserved_applied", None) or {}
                _rp = getattr(self, "_bd_reserved_plans", None) or []
                _pend = int(getattr(self, "_bd_reserved_pending", 0) or 0)
                if _ra:
                    _sum = sum(_ra.values())
                    _line = (_txt("Reserved by: ") + ", ".join(_rp)
                             + _txt(" \u2013 {types} material types / {units} units "
                                    "deducted").format(
                                 types=len(_ra), units=f"{_sum:,}".replace(",", "'")))
                    if _pend:
                        _line += _txt(" \u00b7 {n} units of the claim not on site yet (in "
                                      "transit?) \u2013 apply automatically on delivery"
                                      ).format(n=f"{_pend:,}".replace(",", "'"))
                    parts.append(_line)
                elif _rp:
                    _line = _txt("Reservations active ({plans}), but none of the "
                                 "local stock is affected").format(plans=", ".join(_rp))
                    if _pend:
                        _line += _txt(" \u2013 {n} units waiting for delivery").format(
                            n=f"{_pend:,}".replace(",", "'"))
                    parts.append(_line)
                # UEBERSUBSKRIPTION SICHTBAR (emm793, Audit 31.10.2026):
                # Ansprueche > Bestand heisst, IRGENDEIN Plan steht am Ende
                # ohne Material da, und keine Einkaufsliste kauft die
                # Luecke nach (Ueberbau, Verkauf reservierter Ware,
                # Fortschritts-Reset). Das loest eine ENTSCHEIDUNG aus
                # (nachkaufen oder einen Plan zurueckstellen) und gehoert
                # darum in die sichtbare Zeile, nicht nur in den Tooltip.
                _konf793 = getattr(self, "_bd_reserved_konflikt", None) or {}
                _konf_zeile793 = None
                if _konf793:
                    _n793 = sum(_konf793.values())
                    _konf_zeile793 = _txt(
                        "⚠ Claims exceed the stock on site: {n} units "
                        "({t} material type(s)) are promised twice – "
                        "some plan will run short, buy the gap").format(
                        n=f"{_n793:,}".replace(",", "'"), t=len(_konf793))
                    parts.append(_konf_zeile793)
                # Panel rechts im Materialien-Tab nachziehen: ob die Einfügung
                # noch gilt, hängt am gerade geholten ESI-Zeitstempel.
                _sp = getattr(self, "_bd_sync_paste_panel", None)
                if _sp is not None:
                    _sp(refill_box=False)
                # KLEINGEDRUCKTES IN DEN TOOLTIP (Nutzer, Sitzung 16:
                # "dieses Kleingedruckte stoert mich, kann das weg").
                # NICHT geloescht, sondern verlegt: die Zeilen erklaeren den
                # Einfrier-Stand, die Pipeline und - wichtig - WELCHER Plan
                # gerade Material reserviert. Genau die Zeile hat heute den
                # Fall "Ametat II haelt 29,7 Mio Einheiten" aufgeklaert.
                # Sichtbar bleibt nur, was eine ENTSCHEIDUNG ausloest: eine
                # fremde Reservierung oder eine Warnung. Der Rest wandert
                # unter die Maus.
                # NUR NOCH DIE EINE WARNUNG, DIE DIE RECHNUNG AENDERT
                # (Nutzer 10.10.2026, Screenshot der Karte: "nimm diese
                # Anzeigen raus die sind verwirrend und zu viel Text!" -
                # gemeint: Director-Rolle, ESI-Cache-Hinweis und die
                # "Reserved by"-Zeile). ERSETZT den Sitzung-16-Filter "jede
                # \u26a0-Zeile + Reservierung". Sichtbar bleibt allein "Not
                # loadable" - dann rechnet der Plan OHNE diesen Bestand
                # (kostet ISK; steht zusaetzlich in Statuszeile + Hinweis).
                # ALLES andere wandert vollstaendig in den Tooltip; die
                # Reservierungs-Auskunft gibt es weiter je Zeile im
                # Materialien-Tab ("0 - von anderen Plaenen reserviert").
                _wichtig = [_fail_zeile] if _fail_zeile else []
                if _konf_zeile793:
                    _wichtig.append(_konf_zeile793)   # emm793: aendert die Rechnung
                asset_age_lbl.setText("\n".join(_wichtig))
                asset_age_lbl.setVisible(bool(_wichtig))
                asset_age_lbl.setToolTip("\n".join(parts))
                asset_age_lbl.setStyleSheet(
                    f"font-size:11px; color:{theme.AMBER}; font-weight:700;"
                    if failed else "font-size:11px;")
                if failed:
                    self.statusBar().showMessage(
                        _txt("\u26a0 Assets/jobs partly not loadable ({who}) \u2013 the plan "
                             "calculates without this stock. Try again later (tick "
                             "off/on); the REASON per character is in fehler.log."
                        ).format(who=", ".join(failed)))
                used = (plan_ref.get("plan") or {}).get("stock_used") or {}
                # NICHT BEIM STILLEN 5-MIN-TAKT (emm701, Nutzer 25.10.2026:
                # "kommt alle paar Minuten ... auch wenn ich irgendwo auf
                # nem anderen Monitor im Spiel bin ... das nervt enorm" -
                # Screenshot zeigte genau diesen Text an der Maus). `silent`
                # schaltete bisher NUR das grosse Overlay ab (Zeile unten,
                # "overlay=not silent") - der Flash-Tooltip an der Maus lief
                # bei jedem Takt unveraendert mit, ob jemand hinschaute oder
                # nicht. Ein Klick des Nutzers (silent=False) zeigt ihn
                # weiter; der automatische Hintergrund-Abgleich bleibt
                # lautlos wie das Overlay daneben.
                if not silent:
                    if failed:
                        self._flash_tip(_txt("\u26a0 Assets loaded incompletely"))
                    elif not used:
                        self._flash_tip(_txt("No matching assets found in stock"))
                    elif located:
                        self._flash_tip(_txt("Assets subtracted (build structures only) \u2013 "
                                             "{n} material(s) reduced \u2713").format(n=len(used)))
                    elif limited:
                        self._flash_tip(_txt("Assets subtracted (build structure not linked "
                                             "\u2013 only build/reaction characters counted) "
                                             "\u2013 {n} material(s) \u2713").format(n=len(used)))
                    elif result.get("no_locations"):
                        self._flash_tip(_txt("\u26a0 No hangar stock counted \u2013 no build "
                                             "structure linked (scope: build structures only)"))
                    else:
                        self._flash_tip(_txt("Assets subtracted ( ALL locations, per "
                                             "scope) \u2013 {n} material(s) \u2713").format(
                            n=len(used)))
            import time as _t1149
            self._bd_stock_busy_seit = _t1149.monotonic()   # emm1149: laeuft
            if not silent:
                # (emm1440) sichtbar IM Bauplan - nur beim Auftauen und beim
                # Umstellen von Hand, nicht beim stillen 10-Minuten-Nachlauf.
                # Der Bestands-Abruf hat keinen Fehlerweg: nach der
                # Hoechstdauer geht das Fenster von selbst weg.
                _lade_popup("bestand", True,
                            _txt("Loading your stock from EVE \u2026"))
                QTimer.singleShot(int(self.STOCK_BUSY_MAX_S * 1000),
                                  lambda: _lade_popup("bestand", False))
            self._run(Worker(ajob), adone, label=_txt("Loading assets \u2026"),
                      overlay=not silent)
        asset_cb.toggled.connect(_toggle_assets)
        # Gespeicherten "Assets abziehen"-Zustand wiederherstellen - ERST NACH dem
        # connect(), damit setChecked(True) den ESI-Abruf auch wirklich auslöst
        # (wie ein echter Klick). Nur einmalig anwenden (wie _bd_restore_checked).
        if getattr(self, "_bd_restore_assets_toggle", False):
            # STILL WIEDERHERSTELLEN (emm713, Nutzer 25.10.2026: noch ein
            # Maus-Tooltipp, Screenshot "Assets subtracted (build structures
            # only) - 22 material(s) reduced"). Das hier ist KEIN Klick,
            # sondern das Zuruecksetzen eines gemerkten Zustands beim
            # Oeffnen - trotzdem lief es ueber `toggled` in
            # `_toggle_assets(checked=True)` mit silent=False und meldete
            # sich wie eine Nutzeraktion. Der ESI-Abruf soll weiter
            # ausgeloest werden (dafuer stand das setChecken absichtlich
            # NACH dem connect) - nur eben lautlos. Also Signal blocken und
            # den Abruf direkt mit silent=True anstossen.
            asset_cb.blockSignals(True)
            asset_cb.setChecked(True)
            asset_cb.blockSignals(False)
            # `toggled` haengt ein ZWEITER Empfaenger an (Zeile ~2877,
            # `_pbtn_sperre` - graut "Kosten ignorieren" aus). Den blockt
            # blockSignals mit weg, also hier von Hand nachholen, sonst
            # steht der Knopf nach dem Oeffnen im falschen Zustand.
            try:
                _pbtn_sperre()
            except Exception:
                pass          # Anzeige darf das Oeffnen nie blockieren
            _toggle_assets(True, silent=True)
            self._bd_restore_assets_toggle = False

        # ALLE 5 MIN LIVE NEU LADEN, WAEHREND DER BAUPLAN OFFEN IST (emm629,
        # Nutzer 23.10.2026: "...Stocklocations und Bauplan mind alle 5 min
        # ESI checken ob sich meine Personal Assets also meine materials
        # veraendert haben"). Vorher aktualisierte sich der Bestand hier NUR
        # auf Knopfdruck (Haeckchen an / Fenster neu geoeffnet) - ein lange
        # offenes Fenster zeigte sonst bis zu einer Stunde alte Zahlen,
        # selbst mit angehaktem "Assets abziehen". Laeuft nur, solange das
        # Haeckchen an ist (sonst gibt es keinen Live-Bestand zum
        # Aktualisieren) - ruft dieselbe Funktion wie ein manueller Klick
        # (_toggle_assets(True)), nur automatisch angestossen. ESI selbst
        # cacht /assets/ weiterhin serverseitig bis zu einer Stunde (s.
        # esi._assets_meta) - das kann kein Client-Takt umgehen, aber sobald
        # CCP eine Aenderung zeigt, ist sie spaetestens 5 Min. spaeter hier.
        _bd_live_poll = QTimer(dlg)
        _bd_live_poll.setInterval(BD_ESI_TAKT_MS)     # emm1379: 10 Minuten
        _bd_live_poll.timeout.connect(
            lambda: _toggle_assets(True, silent=True)
            if asset_cb.isChecked() else None)
        _bd_live_poll.start()
        dlg.destroyed.connect(_bd_live_poll.stop)
        # AUCH BEIM SCHLIESSEN STOPPEN (emm696, von b26 gefunden):
        # `close()` versteckt den Dialog nur - `destroyed` allein liesse
        # diesen Takt fuer einen laengst geschlossenen Plan alle 5 Minuten
        # weiter ESI abfragen. Dieselbe Fehlerklasse wie beim Nachlauf-
        # Timer weiter unten (dort seit dem Fund dokumentiert und
        # behandelt); die Wrapper verketten sich, jeder stoppt seinen.
        _alt_close_poll = dlg.closeEvent

        def _poll_close_stop(ev):
            _bd_live_poll.stop()
            _alt_close_poll(ev)

        dlg.closeEvent = _poll_close_stop

        # --- Einfrieren-Handler ("Alle Materialien gekauft") --------------------
        # ME/TE UND "OWN BPC" IM KOPF STEHEN MIT (emm1182, Nutzer 02.12.2026
        # auf die Frage, ob sie im eingefrorenen Plan gesperrt werden sollen:
        # "ok"). GEMESSEN: die Menge war schon gesperrt (unten), diese Felder
        # nicht - "Own T2 BPC" liess im eingefrorenen Plan die Invention-Karte
        # samt Datacore-Bedarf verschwinden. Gesperrt wird nur, was gerade
        # BEDIENBAR ist, und genau das wird beim Auftauen wieder frei: die
        # Invention sperrt ME/TE aus eigenem Grund, das bleibt ihre Sache.
        self._bd_kopf_felder = (me_spin, te_spin, own_bpc_cb, own_bpc_runs_spin)
        self._bd_kopf_frost_mem = None

        def _kopf_frost():
            _an = bool(getattr(self, "_bd_frozen", None)) and bool(
                (self._bd_frozen or {}).get("plan_snapshot"))
            _mem = getattr(self, "_bd_kopf_frost_mem", None)
            if _an:
                if _mem is None:
                    _mem = self._bd_kopf_frost_mem = {}
                for _w in self._bd_kopf_felder:
                    try:
                        if _w is not None and _w.isEnabled():
                            _mem[id(_w)] = (_w, _w.toolTip())
                            _w.setEnabled(False)
                            _w.setToolTip(_txt(
                                "Plan frozen \u2013 this would change the plan. Unfreeze first (button \u201ePlan frozen \u2026\u201c at the top)."))
                    except RuntimeError:
                        continue      # Widget gehoert zu einem alten Fenster
            elif _mem:
                for _w, _tip in list(_mem.values()):
                    try:
                        _w.setEnabled(True)
                        _w.setToolTip(_tip)
                    except RuntimeError:
                        continue
                self._bd_kopf_frost_mem = None
        self._bd_kopf_frost = _kopf_frost

        def _apply_frozen_ui():
            _kopf_frost()
            _is_frozen = bool(getattr(self, "_bd_frozen", None))
            # Bewusst NICHT mehr gesperrt: der Live-Abruf ersetzt den
            # eingefrorenen Bestand nicht, er schreibt nur ZUWÄCHSE gut
            # (max(eingefroren, live), s. _merge_frozen_stock) - Baufort-
            # schritt bleibt damit auch bei eingefrorenen Plänen sichtbar.
            asset_cb.setToolTip(
                _txt("Frozen: the purchasing stock stays fixed, intermediate "
                     "products BUILT since then are credited live.")
                if _is_frozen else
                _txt("Subtracts what already lies on your build structures per ESI."))
            _frozen_btn_text()
            _frozen_btn_style(_is_frozen)
            # MENGE SPERREN, solange der PLAN eingefroren ist (neue Payloads
            # mit plan_snapshot): der Plan kommt aus dem Schnappschuss - eine
            # geaenderte Menge daneben ergaebe Zahlen aus ZWEI Rechnungen
            # (Arbeitsregel 10). Alt-Payloads (nur Preise fest) rechnen den
            # Plan weiterhin selbst, dort bleibt die Menge frei.
            _snap_on = _is_frozen and bool(
                (self._bd_frozen or {}).get("plan_snapshot"))
            if _snap_on:
                _fq = int((self._bd_frozen or {}).get("qty") or 0)
                if _fq > 0 and qty_spin.value() != _fq:
                    qty_spin.setValue(_fq)
                qty_spin.setEnabled(False)
                qty_spin.setToolTip(_txt(
                    "Plan frozen \u2013 the quantity belongs to the frozen plan. To change it, unfreeze first (button \u201ePlan frozen \u2026\u201c at the top)."))
            elif type_id == industry.BUENDEL_ID:
                # MULTI-BAUPLAN: die Menge bleibt IMMER gesperrt (1 Buendel),
                # der Tooltip von oben erklaert es - nicht wieder freigeben.
                qty_spin.setEnabled(False)
            else:
                qty_spin.setEnabled(True)
                qty_spin.setToolTip("")
            # Das Runs-Feld ist dieselbe Zahl - gesperrt und frei im Gleichtakt.
            if runs_spin is not None:
                runs_spin.setEnabled(qty_spin.isEnabled())
            # ALLES SPERREN, WAS DEN PLAN AENDERN WUERDE (Sitzung 17, Nutzer:
            # "unbedingt sperren solche Sachen"). Beim eingefrorenen Plan
            # rechnet production_plan NICHT mehr - ein Klick auf einen
            # Kategorie-Haken oder die Fertigungstiefe tat also NICHTS, ohne
            # dass man es sah. Stilles Nichtstun ist die schlechteste Antwort.
            # BEWUSST NICHT gesperrt: "Subtract assets" und der
            # Bestandsbereich - sie ersetzen den eingefrorenen Bestand nicht,
            # sie schreiben nur Zuwaechse gut (s. _merge_frozen_stock).
            _sperr_tip = _txt("Plan frozen \u2013 this would change the plan. Unfreeze first (button \u201ePlan frozen \u2026\u201c at the top).")
            for _w in ([fbtn, pbtn, paid_cb]
                       + list((getattr(self, "_bp_own_boxes", None) or {}).values())
                       + list((getattr(self, "_depth_btns", None) or {}).values())):
                try:
                    _w.setEnabled(not _snap_on)
                    if _snap_on:
                        _w.setToolTip(_sperr_tip)
                except RuntimeError:
                    continue          # Widget gehoert zu einem alten Fenster
            try:
                _fl1027 = getattr(self, "_bp_own_frost_lbl", None)
                if _fl1027 is not None:
                    _fl1027.setVisible(bool(_snap_on))
            except RuntimeError:
                pass
            # ME/TE GESPERRT (Nutzer 30.09.2026): seit ME/TE automatisch
            # rechnen, wuerde ein gedrehtes Feld den eingefrorenen Plan
            # verschieben. Reset gesperrt, sobald ueberhaupt eingefroren.
            self._frost_widgets([me_spin, te_spin]
                                + [_sp for _sp, _k in _cat_spin_keys],
                                _snap_on, _sperr_tip)
            self._frost_widgets([recalc], _is_frozen, _txt(
                "Plan frozen \u2013 unfreeze first (button \u201ePlan frozen \u2026\u201c at the top), then reset."))
            for _mz in (getattr(self, "_bd_multi_zeilen", None) or {}).values():
                try:
                    _mz["sperren"]()
                except (KeyError, RuntimeError):
                    continue
            if _is_frozen:
                fz = self._bd_frozen or {}
                d = (_time_mod.strftime("%d.%m.%Y %H:%M",
                                        _time_mod.localtime(fz["ts"]))
                     if fz.get("ts") else "?")
                if _snap_on:
                    asset_age_lbl.setText(
                        _txt("Plan frozen on {d} \u2013 structure, "
                             "quantities + run planner fixed; progress from ESI "
                             "jobs, profit live.").format(d=d))
                else:
                    asset_age_lbl.setText(_txt(
                        "Frozen on {d} \u2013 costs fixed, sale price + "
                        "build progress live.").format(d=d))
                asset_age_lbl.setStyleSheet("font-size:11px;")

        def _save_frozen_to_plan():
            pid = getattr(self, "_bd_open_plan_id", None)
            if pid is None:
                return
            for p in (self.settings.get("bau_saved_plans", []) or []):
                if p.get("id") == pid:
                    p["manual_stock"] = {str(k): int(v) for k, v in
                                         (getattr(self, "_bd_manual_stock",
                                                  None) or {}).items()}
                    p["manual_stock_ts"] = (
                        float(getattr(self, "_bd_manual_ts", None) or 0) or None)
                    p["manual_stock_perm"] = bool(
                        getattr(self, "_bd_manual_perm", False))
                    p["manual_stock_only"] = bool(
                        getattr(self, "_bd_manual_only", False))
                    p["frozen"] = (dict(self._bd_frozen)
                                   if getattr(self, "_bd_frozen", None) else None)
                    if p["frozen"]:
                        p.pop("auftau_fest", None)            # emm1647
                    # (emm1446) die Einkaufsart gehoert dazu - sonst
                    # oeffnete ein per Knopf im Buy-Modus eingefrorener und
                    # wieder aufgetauter Plan als Sofortkauf.
                    p["kauf_modus"] = ("buy" if getattr(
                        self, "_bd_buy_ansicht", False) else "")
                    # (emm1612) mit dieser Sicherheit ist der Schnappschuss
                    # gerechnet - sonst plante der Run planner nach dem
                    # Wiederoeffnen andere Versuche, als eingekauft wurden.
                    p["inv_sicherheit"] = self._bd_inv_confidence()
                    # "EINMAL GEDECKT" MUSS DEN NEUSTART UEBERLEBEN
                    # (Nutzer-Frage Sitzung 12: "wenn ich den 20mal oeffne
                    # und schliesse, sollte immer alles gleich bleiben?").
                    # Lebte es nur im Speicher, faenge die Verlust-Erkennung
                    # bei jedem Oeffnen bei null an - und ein zwischenzeitlich
                    # verlorenes Material saehe wieder aus wie ein
                    # gewoehnlicher Kauf-Posten. Damit waere die ganze
                    # Unterscheidung wertlos.
                    p["covered_once"] = sorted(
                        int(_x) for _x in
                        (getattr(self, "_bd_covered_once", None) or ()))
                    config.save_settings(self.settings)
                    break

        def _on_freeze_toggle(on):
            if (on and not getattr(self, "_bd_buy_modus_aktiv", False)
                    and ("buecher" in (getattr(dlg, "_lade_offen", None) or ())
                         or self._bd_buecher_laden_gerade())):
                # (emm1447) AUCH NICHT, SOLANGE DIE ORDERBUECHER LADEN: das
                # Auftauen holt Bestand UND Buecher; der Bestand ist meist
                # zuerst da - wer dann einfror, hielt einen Plan OHNE
                # Markttiefe fest (genau der Fall, den emm1433 schliessen
                # sollte). Im Buy-Modus braucht der Plan keine Buecher.
                frozen_btn.blockSignals(True)
                frozen_btn.setChecked(False)
                frozen_btn.blockSignals(False)
                self._flash_tip(_txt("The order books are still loading \u2013 freeze again in a few seconds."))
                self.statusBar().showMessage(_txt(
                    "Not frozen: the order books are still loading. Frozen now, the plan would keep the cheapest price without market depth."), 12000)
                return
            if on and self._bd_anderer_abruf_laeuft("esi"):
                # (emm1439) NICHT EINFRIEREN, SOLANGE DER BESTAND LAEDT.
                # Nutzer-Bild 14.12.2026: eingefrorener Plan mit "Material
                # 4'335'634'500" und OHNE Zeile Bestand, das Einkaufsfenster
                # kam auf 3,7 Mrd. Gemessen im Schrittprotokoll: aufgetaut
                # 17:37:55 (Auftauen wirft den Bestand weg und holt ihn neu),
                # eingefroren 17:38:01, der Bestand kam 17:38:02 - der
                # Schnappschuss hielt einen Plan fest, der alles neu kauft,
                # auch die 782 Mio, die schon im Hangar liegen.
                frozen_btn.blockSignals(True)
                frozen_btn.setChecked(False)
                frozen_btn.blockSignals(False)
                self._flash_tip(_txt("Your stock is still loading \u2013 freeze again in a few seconds."))
                self.statusBar().showMessage(_txt(
                    "Not frozen: the plan is still loading your stock from EVE. Frozen now, it would plan to buy what you already own. Try again in a few seconds."))
                return
            if on:
                # (emm1469) Steht noch eine vorgemerkte Rechnung aus, ist der
                # gezeigte Plan nicht der neueste Stand - erst rechnen.
                self._bd_rebuild_schuld_zahlen()
                from .mw_helpers import inv_skill_mod_einfrieren as _ise1338
                from .mw_helpers import bestand_ohne_unterwegs as _bou1582
                from .mw_helpers import jobs_drin_beim_einfrieren as _jde1647
                # (emm1613) ein Live-Stand aus einem frueheren Einfrieren
                # gehoert nicht zu diesem - bis zum naechsten Abruf gilt der
                # Bestand des Plans.
                self._bd_live_stock = self._bd_live_stock_von = None
                _fs1465 = getattr(self, "_bd_fracht_stand", None) or (0.0, False)
                self._bd_frozen = {
                    "ts": _time_mod.time(),
                    # (emm1465) Fracht im Materialpreis dieses Schnappschusses
                    "fracht_satz": float(_fs1465[0] or 0),
                    "fracht_im_preis": bool(_fs1465[1]),
                    "qty": int(getattr(self, "_bd_qty", 1) or 1),
                    "prices": dict(getattr(self, "_bd_pricemap", {}) or {}),
                    "adjusted": dict((getattr(self, "_bd_opts", {}) or {})
                                     .get("adjusted_prices") or {}),
                    # (emm1582) ohne das, was nur als unterwegs gilt
                    "stock": _bou1582(
                        (getattr(self, "_bd_opts", {}) or {}).get("stock"),
                        getattr(self, "_bd_unterwegs", None)),
                    "cost_idx": dict(getattr(self, "_bau_cost_idx", None) or {}),
                    # (emm1647) laufende Jobs, deren Ware dieser Plan schon
                    # als Bestand abgezogen hat - nie sein Fortschritt.
                    "jobs_drin": _jde1647(
                        getattr(self, "_bd_gezaehlt", None),
                        (getattr(self, "_bd_plan_ref", None) or {}).get("plan"),
                        self._fremde_pipeline_umstritten()),
                    # NEU (Nutzer-Spez "Einfrieren friert den PLAN ein"): der
                    # komplette Plan als Schnappschuss. Solange eingefroren,
                    # wird production_plan NICHT mehr aufgerufen - Rezept-
                    # Struktur, Kauf/Bau-Entscheidungen, Mengen und Runplaner
                    # stehen damit fest; nur der Verkaufspreis des Endprodukts
                    # bleibt live. (JSON macht int-Keys zu Strings ->
                    # _plan_snapshot_unpack dreht das beim Laden zurueck.)
                    "plan_snapshot": self._plan_snapshot_pack(
                        (getattr(self, "_bd_plan_ref", None) or {})
                        .get("plan")),
                    # (emm1444) IM BUY-MODUS EINGEFROREN: die Zahlen der
                    # Buy-Karten gehoeren zum Schnappschuss (der Plan ist
                    # fuer Buy-Orders entschieden). None = Sofortkauf.
                    "buy_modus": (
                        {_k1444: _v1444 for _k1444, _v1444 in
                         (getattr(self, "_bd_bo_info", None) or {}).items()
                         if _k1444 not in ("total_sell", "total", "mat")}
                        # (emm1446) AUCH OHNE AUSKUNFT ({}): kauft der
                        # Plan gerade nichts, gab es keine - und der Modus
                        # ging beim Einfrieren verloren.
                        if getattr(self, "_bd_buy_ansicht", False)
                        else None),
                    # (emm1338) DER SKILL-FAKTOR DER INVENTION, mit dem
                    # dieser Schnappschuss gerechnet ist - je erfundener
                    # Blaupause. Die Invention-Karte rechnet damit, solange
                    # der Plan eingefroren ist: sonst plante der Run
                    # planner nach einem geaenderten Inv-Haken mehr (oder
                    # weniger) Versuche, als eingekauft wurden.
                    "inv_sicherheit": self._bd_inv_confidence(),   # emm1612
                    "inv_skill_mod": _ise1338(
                        ((getattr(self, "_bd_plan_ref", None) or {})
                         .get("plan") or {}).get("build_runs"),
                        getattr(getattr(self, "_bd_recipes", None),
                                "product_to_bp", None),
                        getattr(getattr(self, "_bd_recipes", None),
                                "invention_for_bpc", None),
                        (getattr(self, "_bd_opts", {}) or {})
                        .get("inv_skill_modifier")),
                }
                self._bd_frozen_plan_cache = None
                _save_frozen_to_plan()
                _apply_frozen_ui()
                self._bd_einkauf_sofort()            # emm1463
                self._flash_tip(_txt("Plan frozen \u2713"))
                self.statusBar().showMessage(_txt(
                    "Frozen: recipe structure, quantities and run planner are fixed "
                    "from now on, progress is ticked off automatically from your ESI "
                    "jobs. Only the sale price of the final product stays live. Tip: "
                    "save the plan, then this survives a restart too."))
                if getattr(self, "_bd_open_plan_id", None) is None:
                    self._flash_tip(_txt("Frozen \u2013 SAVE the plan, or it is "
                                         "lost on closing!"))
                else:
                    # GESPEICHERTER PLAN: jetzt reservieren (emm314, ohne
                    # Frage seit emm1756) - nicht erst beim Speichern.
                    self._reservierung_nach_einfrieren(self._bd_open_plan_id)
            else:
                # WARNUNG VOR DEM AUFTAUEN (Sitzung 17, Nutzer: "kurz knapp
                # beschreiben, was dann die Folgen sind"). Der Plan wird neu
                # gerechnet - Kauf/Bau-Entscheidungen und die Reihenfolge im
                # Runplaner koennen sich aendern, obwohl schon eingekauft ist.
                if not self._auftauen_bestaetigen():
                    frozen_btn.blockSignals(True)
                    frozen_btn.setChecked(True)
                    frozen_btn.blockSignals(False)
                    return
                _ci1586 = self._bd_plan_cost_idx()
                self._auftau_fest_merken()                    # emm1647
                # (emm1769) der Plan rechnet neu, seine Liste kann sich
                # aendern - "eingekauft" muss er neu bestaetigen
                self._cl_vergessen("einkauf")
                self._bd_frozen = None
                self._bd_live_stock = self._bd_live_stock_von = None  # emm1613
                self._bd_frozen_plan_cache = None
                _save_frozen_to_plan()
                # Zurück zu Live-Daten: Preise frisch aus dem Markt-Snapshot,
                # Bestand per ESI neu (Häkchen wie ein echter Klick auslösen).
                # (emm1194) auch beim Auftauen: Kauf-Hub des Plans
                _snap = self._bau_plan_snapshot(
                    getattr(self, "_bd_buy_hub_a", None))
                _pm_live = {s["type_id"]: s["sell_min"] for s in _snap
                            if s["sell_min"] > 0}
                if _pm_live:
                    self._bd_pricemap = _pm_live
                    self._bd_plan_cache = None   # neue Preise -> Plan neu
                    self._bd_tree_cache = None   # emm1446: ... und der Baum
                self._bd_opts["adjusted_prices"] = (dict(self._adj_prices or {})
                                                    or dict(self._bd_pricemap))
                self._bd_opts.pop("stock", None)
                if _ci1586:
                    # (emm1586) auch die Jobkosten zurueck auf die heutigen
                    # System-Indizes - derselbe Rechenweg wie beim Oeffnen.
                    try:
                        self._bd_struct_override_anwenden()
                    except Exception as _e1586:
                        self._log_exception("Unfreeze: system cost index",
                                            str(_e1586))
                _apply_frozen_ui()
                rebuild()
                # (emm1433) AUFGETAUT = WIEDER MIT MARKTTIEFE. Nutzer-Bild
                # 14.12.2026: der eingefroren geoeffnete, dann aufgetaute
                # Plan zeigte "Material 3'695'893'564" (Flachpreis, wie
                # Janice), die Shopping list fuer dieselbe Liste
                # 4'074'527'557. Gemessen im Schrittprotokoll: "plan rebuild
                # by _on_freeze_toggle ... ladder=False" - beim Oeffnen
                # eines EINGEFRORENEN Plans werden keine Buecher geholt
                # (emm1432), und das Auftauen holte sie auch nicht. Haette er
                # so wieder eingefroren, stuende der Flachpreis erneut fest.
                _lr1433 = getattr(self, "_bd_ladder_refresh", None)
                if _lr1433 is not None:
                    _lr1433()
                if asset_cb.isChecked():
                    _toggle_assets(True)
                else:
                    asset_cb.setChecked(True)
                self._flash_tip(_txt("Back to live prices & live stock"))
        frozen_btn.toggled.connect(_on_freeze_toggle)
        _apply_frozen_ui()

        def _menu(pos):
            it = tw.itemAt(pos)
            if not it:
                return
            tid = it.data(0, Qt.UserRole)
            if not tid:
                return
            # ALLE ausgewaehlten Zeilen mit type_id einsammeln (nicht nur die
            # angeklickte) - so lassen sich mehrere Items auf einmal setzen.
            _sel = [x for x in tw.selectedItems() if x.data(0, Qt.UserRole)]
            if it not in _sel:
                _sel = [it]
            # NUR DEN ITEMNAMEN nehmen. Die Zeile enthaelt zusaetzlich das
            # Kategorie-Suffix ("Gravimetric Sensor Cluster  \u00b7 Komponente")
            # und beim Endprodukt "(Endprodukt)" - beides wanderte mit in die
            # Blacklist, wo es dann zu keinem Item passte (Nutzer-Meldung:
            # "wird nicht erkannt, wahrscheinlich weil Komponente
            # mitkopiert wird"). Genau der Fehler, den die neue
            # Nicht-Treffer-Meldung sichtbar gemacht hat.
            _sel_names = []
            for _x in _sel:
                _nm = _x.text(0).split("  (")[0]
                _nm = _nm.split("\u00b7")[0].strip()
                if _nm and _nm not in _sel_names:
                    _sel_names.append(_nm)
            _bl_now = [str(x).strip() for x in
                       (self.settings.get("bau_blacklist_names", []) or [])
                       if str(x).strip()]
            _bl_lc = {self._bl_clean_name(x) for x in _bl_now}
            _add = [n for n in _sel_names
                    if self._bl_clean_name(n) not in _bl_lc]
            _rem = [n for n in _sel_names
                    if self._bl_clean_name(n) in _bl_lc]
            m = QMenu(self)
            a_mkt = m.addAction(icons.icon("trend_up"), _txt("Open in-game market"))
            def _bl_uebernehmen():
                """Blacklist speichern UND die Ausschlussliste neu rechnen.

                NUTZER-BEFUND (Sitzung 20): "man kann Sachen per Rechtsklick
                blacklisten, sie kommen ins Feld, aber es wird dennoch nicht
                geblacklistet." Genau so war es: hier stand nur `rebuild()`.
                Das zeichnet den Plan neu, rechnet aber `opts["excluded"]`
                NICHT - und die entsteht erst in
                `_bau_refresh_exclusions_and_rebuild`, demselben Auffrischer,
                den das Textfeld und die Gruppen-Haekchen benutzen.
                Der Name stand also im Feld und wirkte nichts.
                Gespeichert wird ebenfalls hier - sonst waere der Eintrag nach
                einem Neustart weg.
                """
                try:
                    config.save_settings(self.settings)
                except Exception:
                    pass
                self._bau_refresh_exclusions_and_rebuild()

            a_chart = m.addAction(icons.icon("chart"), _txt("Show history"))
            m.addSeparator()
            a_bl = a_unbl = None
            if _add:
                a_bl = m.addAction(
                    _txt("Add to blacklist")
                    + (_txt(" ({n} items)").format(n=len(_add))
                       if len(_add) > 1 else ""))
            if _rem:
                a_unbl = m.addAction(
                    _txt("\u21a9 Remove from blacklist")
                    + (_txt(" ({n} items)").format(n=len(_rem))
                       if len(_rem) > 1 else ""))
            ch = m.exec(tw.viewport().mapToGlobal(pos))
            if ch == a_mkt:
                self.open_ingame_market(tid)
            elif ch == a_chart:
                self._open_chart_for(tid, it.text(0))
            elif a_bl is not None and ch == a_bl:
                self.settings["bau_blacklist_names"] = _bl_now + _add
                self._push_blacklist_to_ui()
                self._flash_tip(_txt("Added to the blacklist: ")
                                + ", ".join(_add[:3])
                                + ("\u2026" if len(_add) > 3 else ""))
                _bl_uebernehmen()
            elif a_unbl is not None and ch == a_unbl:
                _rem_lc = {self._bl_clean_name(n) for n in _rem}
                self.settings["bau_blacklist_names"] = [
                    x for x in _bl_now
                    if self._bl_clean_name(x) not in _rem_lc]
                self._push_blacklist_to_ui()
                self._flash_tip(_txt("\u21a9 Removed from the blacklist: ")
                                + ", ".join(_rem[:3]))
                _bl_uebernehmen()
        tw.customContextMenuRequested.connect(_menu)

        # MENGE: NICHT BEI JEDEM TASTENDRUCK RECHNEN (Nutzer, Sitzung 20:
        # "wenn ich 120 tippen will rechnet es 3 mal, das macht es laggy").
        # `valueChanged` feuert je Ziffer, und rebuild() rechnet den ganzen
        # Plan im GUI-Thread - bei "120" also drei komplette Laeufe, von denen
        # zwei niemanden interessieren.
        # DERSELBE MECHANISMUS WIE BEI DER BLACKLIST (Sitzung 19): ein
        # Einzelschuss-Timer sammelt die Tastendruecke ein. Enter oder ein
        # Klick woanders hin rechnen SOFORT (`editingFinished`) - so wartet
        # niemand auf den Timer, der fertig getippt hat.
        # Die Pfeiltasten des Feldes loesen kein `editingFinished` aus,
        # deshalb bleibt der Timer als Netz dahinter.
        _qty_timer = QTimer(dlg)
        _qty_timer.setSingleShot(True)
        _qty_timer.setInterval(450)

        def _qty_uebernehmen():
            _qty_timer.stop()
            # NUR DAS OFFENE FENSTER (26.09.2026, in der b-Suite nachgestellt):
            # der 450-ms-Timer eines FRUEHEREN Bauplan-Fensters lief nach dem
            # Oeffnen des naechsten noch ab und schrieb dessen Menge (10) in
            # den gemeinsamen Zustand `_bd_qty` - samt rebuild() mit den
            # Widgets des alten Fensters. Ein anderes Fenster ist dran: nichts tun.
            if getattr(self, "_bd_dialog", None) is not dlg:
                return
            if int(getattr(self, "_bd_qty", 0) or 0) == qty_spin.value():
                return                     # nichts geaendert -> nicht rechnen
            self._bd_qty = qty_spin.value()
            rebuild()
        _qty_timer.timeout.connect(_qty_uebernehmen)
        qty_spin.valueChanged.connect(lambda _=0: _qty_timer.start())
        qty_spin.editingFinished.connect(_qty_uebernehmen)
        # Das Runs-Feld rechnet genauso sofort bei Enter/Verlassen - es
        # schreibt ins Stueckfeld, und von dort geht es denselben Weg.
        if runs_spin is not None:
            runs_spin.editingFinished.connect(_qty_uebernehmen)

        def _store_cat_me_te():
            self._bd_me_component = comp_me_spin.value()
            self._bd_te_component = comp_te_spin.value()
            self._bd_me_t1hull = hull_me_spin.value()
            self._bd_te_t1hull = hull_te_spin.value()
            self._bd_me_fuel = fuel_me_spin.value()
            self._bd_te_fuel = fuel_te_spin.value()
            self._bd_me_tools = tools_me_spin.value()
            self._bd_te_tools = tools_te_spin.value()
            # Ab jetzt ist der eingestellte Stand auch der GERECHNETE ->
            # Marker an "Neu berechnen" verschwindet.
            self._bd_me_te_applied = _current_me_te()
            _sync_recalc_marker()

        # (emm1532) das Ladefenster auch fuer Wege ausserhalb dieses Aufbaus
        # ("Redistribute" im Run planner).
        self._bd_lade_popup = _lade_popup

        def _dlg_overlay_show(msg=_txt("Fetching order book prices \u2026")):
            ov = getattr(dlg, "_calc_overlay", None)
            if ov is None:
                ov = QFrame(dlg)
                ov.setObjectName("Ladeschirm")
                ov.setStyleSheet(
                    f"QFrame#Ladeschirm{{background: {theme.vorhang(0.90)};}}")
                ovl = QVBoxLayout(ov)
                ovl.setAlignment(Qt.AlignCenter); ovl.setSpacing(6)
                spin = LadeRing("\u280B"); spin.setAlignment(Qt.AlignCenter)
                spin.setStyleSheet(f"color:{theme.auf_vorhang('CYAN')}; font-size:40px; "
                                   f"font-family:{theme.MONO};")
                txt = QLabel(msg); txt.setAlignment(Qt.AlignCenter)
                txt.setWordWrap(True)
                txt.setStyleSheet(f"color:{theme.auf_vorhang('TEXT')}; font-size:15px; "
                                  f"font-weight:600; padding-top:4px;")
                tiphead = QLabel(_txt("\u25C8 TIP")); tiphead.setAlignment(Qt.AlignCenter)
                tiphead.setStyleSheet(f"color:{theme.auf_vorhang('AMBER')}; font-size:11px; "
                                      f"letter-spacing:2px; padding-top:16px;")
                tip = QLabel(""); tip.setAlignment(Qt.AlignCenter); tip.setWordWrap(True)
                tip.setMaximumWidth(480)
                tip.setStyleSheet(f"color:{theme.auf_vorhang('MUTED')}; font-size:13px; padding:0 18px;")
                for w in (spin, txt, tiphead, tip):
                    ovl.addWidget(w, alignment=Qt.AlignCenter)
                ov.hide()
                timer = QTimer(dlg)
                frames = "\u280B\u2819\u2839\u2838\u283C\u2834\u2826\u2827\u2807\u280F"

                def _tick():
                    i = (getattr(dlg, "_calc_spin_i", 0) + 1) % len(frames)
                    dlg._calc_spin_i = i
                    spin.setText(frames[i])
                timer.timeout.connect(_tick)
                dlg._calc_overlay = ov
                dlg._calc_overlay_txt = txt
                dlg._calc_overlay_tip = tip
                dlg._calc_overlay_timer = timer
            else:
                dlg._calc_overlay_txt.setText(msg)
            try:
                dlg._calc_overlay_tip.setText(self._pick_tip() if hasattr(
                    self, "_pick_tip") else "")
            except Exception:
                pass
            ov.setGeometry(0, 0, dlg.width(), dlg.height())
            ov.show(); ov.raise_()
            dlg._calc_overlay_timer.start(90)

        def _dlg_overlay_hide():
            ov = getattr(dlg, "_calc_overlay", None)
            if ov is not None:
                ov.hide()
                getattr(dlg, "_calc_overlay_timer", None) and dlg._calc_overlay_timer.stop()

        def _esi_lade_anzeige(an):
            """Dezente Anzeige in der Bestands-Zeile, solange ESI laeuft.

            NUTZER (Sitzung 14): "wenn der Bauplan ESI zieht koennen wir das
            im Bauplanfenster anzeigen? ESI laden oder so." Er hatte den
            5-Minuten-Nachlauf nur daran gemerkt, dass sich die Zahlen
            ploetzlich aenderten - waehrend er Jobs plante.

            NICHT das grosse Overlay: der Nachlauf soll den Nutzer beim
            Arbeiten nicht blockieren (so stand es auch im Kommentar am
            Timer - der Code zeigte es aber trotzdem, s. `still`-Schalter).
            """
            lbl = getattr(self, "_bd_esi_stand_lbl", None)
            if lbl is None:
                return
            _basis = getattr(self, "_bd_esi_stand_text", None)
            if _basis is None:
                _basis = self._bd_esi_stand_text = lbl.text()
            lbl.setText(_basis + ("&nbsp; \u00b7 &nbsp;" + _txt(
                "ESI loading \u2026") if an else ""))
            self._bd_esi_stand_platz()

        # (emm1550, Nutzer 23.12.2026 mit Bild - der Hinweis "Components:
        # 49/49 items covered" hing ueber dem Spiel: "beim laden oeffnen des
        # Bauplans kommen wieder popupss an der Maus .... gefaellt nicht").
        # Der Lauf, der beim OEFFNEN von selbst startet, zeigte seinen
        # Hinweis wie ein Klick an der Maus - Sekunden spaeter, wo immer die
        # Maus dann gerade war. Dieser Merker sagt `_done`, dass niemand
        # geklickt hat: dann steht der Hinweis in der Statuszeile.
        _esi_auto1550 = {}

        def _run_esi_load_all(still=False):
            # gleich am Anfang lesen UND loeschen - auch ein Fehlschlag
            # darf den Merker nicht stehen lassen (emm1550)
            _auto1550 = bool(_esi_auto1550.pop("an", False))
            # LAEUFT-MERKER fuer den automatischen Nachlauf: zwei
            # parallele ESI-Laeufe wuerden sich die Ergebnisse
            # ueberschreiben und CCPs Fehlerbudget verbrauchen.
            self._bd_esi_busy = True
            import time as _t1131
            _z1131 = [_t1131.monotonic(), 0.0]   # Start, Abruf fertig
            self._bd_esi_stand_text = None    # Basistext neu einlesen
            _esi_lade_anzeige(True)
            if not still:
                _dlg_overlay_show(_txt("Loading blueprints from ESI \u2026"))

            def _job():
                return self._load_all_esi_for_plan_core(type_id)

            def _done(result):
                self._bd_esi_busy = False
                _esi_lade_anzeige(False)
                _dlg_overlay_hide()
                _z1131[1] = _t1131.monotonic()
                summary, err, owned_bp = result
                if err:
                    # STILLER NACHLAUF: KEIN POPUP (emm711, REGEL 9 - gleiche
                    # Ursache, gleiche Klasse). Ein modales Fenster alle 5
                    # Minuten mitten in der Arbeit waere noch schlimmer als
                    # der Tooltip, den der Nutzer gemeldet hat - und es
                    # widersprach dem Versprechen am Timer ("STILL UND OHNE
                    # LADEBILDSCHIRM: der Nutzer arbeitet am Plan"). Der
                    # Fehler geht stattdessen ins Protokoll, wird also nicht
                    # verschluckt; beim KLICK (still=False) kommt er
                    # unveraendert als Popup.
                    if still:
                        self._log_exception("ESI-Nachlauf", str(err))
                    else:
                        QMessageBox.warning(self._tool_parent(),
                                            _txt("Load everything from ESI"), err)
                    self._bd_rebuild_schuld_zahlen()       # emm1143
                    return
                # Blueprints-Tab-Tabelle mit DERSELBEN gemeinsam geholten
                # Blaupausen-Liste befüllen - kein zweiter, paralleler
                # ESI-Abruf mehr nötig.
                # (emm1871) OHNE EIGENEN AUFBAU: gleich darunter baut das
                # Neurechnen Run planner und Blueprints ohnehin neu auf - hier
                # entstand derselbe Reiter zweimal hintereinander (gemessen
                # 0,9 s, das Fenster stand). Laeuft noch ein Abruf, zeichnet
                # DER (die Schuld ist vorgemerkt); sonst hier wie vorher.
                self._bd_bp_alt1871 = True
                try:
                    _apply_bp_ownership(owned_bp, False)
                except Exception:
                    pass
                self._bd_refresh_bp_stage_info()
                # (emm1149) laeuft der Bestands-Abruf noch, rechnet DER
                # gleich - sonst hier (die Sammelstelle misst auch den Baum).
                try:
                    self._bd_rebuild_oder_sammeln("esi")
                finally:
                    try:
                        if (self._bd_bp_alt1871
                                and not self._bd_rebuild_schuld):
                            _refill_schedule()
                        self._bp_kauf_nachholen()        # emm1526
                    except Exception as _e1871:
                        self._log_exception("blueprints after load",
                                            str(_e1871))
                self._log_step(
                    "plan esi: fetch %.1fs, recalc %.1fs (silent=%s)"
                    % (_z1131[1] - _z1131[0],
                       _t1131.monotonic() - _z1131[1], bool(still)))
                # NICHT BEIM STILLEN NACHLAUF (emm711, Nutzer 25.10.2026:
                # "die random Mous tooltipps alle paar minuten sind wieder
                # da"). emm701 hat dieselbe Falle im 5-Min-Takt von
                # `_toggle_assets` geschlossen - hier sass sie ein zweites
                # Mal, nur hiess der Schalter `still` statt `silent`, und
                # genau deshalb fand meine damalige Suche sie nicht.
                # `_nach_timer` (Zeile ~9379) ruft alle 5 Minuten
                # `_run_esi_load_all(still=True)`; `still` schaltete bisher
                # NUR das grosse Overlay ab (oben, `if not still:`), der
                # Flash-Tooltip an der Maus lief bei jedem Takt mit.
                # Ein Klick auf "Alles aus ESI laden" (still=False) zeigt
                # ihn weiter - nur der automatische Nachlauf ist still,
                # so wie es der Kommentar am Timer ohnehin versprach.
                if still:
                    pass
                elif _auto1550:
                    # von selbst gestartet: Statuszeile statt Maus (emm1550)
                    try:
                        self.statusBar().showMessage(
                            (" \u00b7 ".join(summary) + " \u2713") if summary
                            else _txt("no blueprints of your own"), 10000)
                    except Exception:
                        pass
                elif summary:
                    self._flash_tip(" \u00b7 ".join(summary) + " \u2713")
                else:
                    # NUTZER (Sitzung 8, ZWEITER Fund derselben Sorte):
                    # "Wenn ich einen Bauplan oeffne und deren Blueprints
                    # nicht habe, kommt dieses Warnpopup und der Bauplan
                    # rutscht in den Hintergrund. Das nervt." Beim ersten
                    # Mal wurde eine ANDERE, fast gleich aussehende Stelle
                    # entschaerft - diese hier blieb stehen. "Keine BPs
                    # gefunden" ist kein Fehler, sondern der Normalfall bei
                    # T2-Items, die man noch nicht erforscht hat.
                    self._flash_tip(_txt("no blueprints of your own"))

                # Nach dem Lauf den Bauplan-Dialog nach vorne holen - jeder
                # Dialog waehrend des Ladens aktiviert sonst die MainWindow
                # und schiebt den parentlosen Bauplan dahinter.
                QTimer.singleShot(0, lambda: dlg.raise_()
                                  or dlg.activateWindow())

            def _fail(msg):
                # AUCH IM FEHLERFALL freigeben - sonst blockiert ein einziger
                # misslungener Abruf den automatischen Nachlauf fuer immer.
                self._bd_esi_busy = False
                _dlg_overlay_hide()
                self._bd_rebuild_schuld_zahlen()           # emm1143
                # STILLER NACHLAUF: KEIN POPUP, s. `_done` oben (emm711).
                # Faellt ESI laenger aus, waere das sonst alle 5 Minuten ein
                # modales Fenster. Ins Protokoll statt auf den Schirm; beim
                # Klick unveraendert als Popup. Das Nach-vorne-Holen des
                # Dialogs entfaellt dann ebenfalls - ohne Popup hat sich
                # nichts davorgeschoben.
                if still:
                    self._log_exception("ESI-Nachlauf", str(msg))
                    return
                QMessageBox.warning(self._tool_parent(), _txt("Load everything from ESI"),
                                   _txt("Error while loading: ") + str(msg))
                QTimer.singleShot(0, lambda: dlg.raise_()
                                  or dlg.activateWindow())
            def _abbruch1769():
                # (den Merker `_bd_esi_busy` loest `_abbruch_aufraeumen`)
                _esi_lade_anzeige(False)
                _dlg_overlay_hide()
                self._bd_rebuild_schuld_zahlen()
            _w1769 = Worker(_job)
            _w1769.emm_abbruch = _abbruch1769
            self._run(_w1769, _done, fail_cb=_fail, overlay=False)
        esi_all_btn.clicked.connect(_run_esi_load_all)
        # Automatisch beim Öffnen laden (einmalig), damit der Runplaner von
        # Anfang an mit den echten Blaupausen-Daten rechnet, statt erst auf
        # einen Klick zu warten und bis dahin "unbegrenzt" anzunehmen.
        if self.settings.get("client_id") and store.list_characters():
            QTimer.singleShot(50, lambda: (
                _esi_auto1550.__setitem__("an", True), _run_esi_load_all()))
            # Nach dem automatischen Lauf den Bauplan-Dialog vorne halten -
            # der ESI-Lauf lief im Hintergrund, und jeder Dialog-Aufruf
            # (frueheres QMessageBox, Fehler-Box) haette das Fenster hinter
            # die MainWindow geschoben. 150 ms reichen, damit der Worker-
            # Start durch ist, ohne dass der Nutzer Flackern sieht.
            QTimer.singleShot(150, lambda: dlg.raise_() or dlg.activateWindow())

            # AUTOMATISCHER NACHLAUF, solange der Bauplan offen ist
            # (Nutzer: "der Runplaner reagiert nicht oder bleibt stehen").
            #
            # Bisher lief der ESI-Abruf NUR beim Oeffnen. Wer den Plan offen
            # liess und im Spiel weiterbaute, sah stundenlang den alten Stand
            # - der Runplaner leerte sich nicht, und die Verlust-Warnung
            # rechnete mit veralteten Job-Daten.
            #
            # STILL UND OHNE LADEBILDSCHIRM: der Nutzer arbeitet am Plan, ein
            # Overlay alle zwei Minuten waere unertraeglich. Laeuft schon ein
            # Abruf, wird dieser Takt uebersprungen statt zwei parallel zu
            # starten.
            _nach_timer = QTimer(dlg)
            # 5 MINUTEN, nicht kuerzer: CCP liefert Industrie-Jobs mit
            # 300 s Cache. Haeufiger zu fragen bringt keine neuen Daten und
            # verbraucht nur das Fehlerbudget. (Assets kommen sogar nur
            # stuendlich - dafuer gibt es die Einfuege-Funktion.)
            # (emm1379) seit 12.12.2026 10 Minuten - s. BD_ESI_TAKT_MS.
            _nach_timer.setInterval(BD_ESI_TAKT_MS)   # 10 Minuten (emm1379)

            def _nachlauf():
                if getattr(self, "_bd_esi_busy", False):
                    return          # laeuft schon - Takt auslassen
                try:
                    # STILL: kein Ladebildschirm mitten in der Arbeit. Nur die
                    # dezente Zeile oben zeigt, dass gerade geladen wird -
                    # genau das, was im Kommentar am Timer schon versprochen
                    # war, aber nicht umgesetzt: `_run_esi_load_all()` zeigte
                    # auch beim Nachlauf das volle Overlay.
                    _run_esi_load_all(still=True)
                except Exception as _nl_err:
                    # Nachlauf ist Komfort, nie kritisch - aber nicht stumm:
                    # ein `pass` hat in dieser Sitzung schon zweimal einen
                    # Ausfall verdeckt.
                    _esi_lade_anzeige(False)
                    self._log_exception("ESI-Nachlauf", str(_nl_err))

            _nach_timer.timeout.connect(_nachlauf)
            _nach_timer.start()
            # BEIM SCHLIESSEN ANHALTEN - nicht erst beim Zerstoeren.
            #
            # `destroyed` reicht NICHT: der Dialog wird beim Schliessen nur
            # versteckt, nicht geloescht. Nachgemessen (Sonde am laufenden
            # Fenster): der Takt lief nach `close()` munter weiter und haette
            # fuer einen laengst geschlossenen Bauplan alle zwei Minuten ESI
            # abgefragt - verschwendete Abrufe, und schlimmer: er haette den
            # `_bd_*`-Zustand eines Plans ueberschrieben, den der Nutzer gar
            # nicht mehr offen hat.
            dlg.destroyed.connect(_nach_timer.stop)
            _alt_close = dlg.closeEvent

            def _close_stop(ev):
                _nach_timer.stop()
                _alt_close(ev)

            dlg.closeEvent = _close_stop

        # "RECALCULATE" IST AUSGEBAUT (Nutzer 30.09.2026: "brauche ich nie,
        # die Wahrscheinlichkeit, dass ein Nutzer draufklickt, ist sehr hoch").
        # Sein Knopf ist jetzt "Reset" (_plan_reset, nach Rueckfrage); ME/TE
        # rechnen von selbst (_mete_uebernehmen), die Orderbuch-Preise liegen
        # unter Tools (_ladder_refresh). Die Runplaner-Haken raeumt nur noch
        # der Reset - ueber den frischen Neu-Zweig von open_build_detail.

        def _ladder_refresh():
            """Orderbuch-Abruf im Hintergrund, danach rebuild() - der Teil von
            "Recalculate", der die Preise holt. Eigene Funktion, damit ihn
            auch die Reprocessing-Schalter ausloesen koennen (Nutzer
            19.09.2026: "es soll automatisch nach dem Anhaken das selber
            machen")."""
            _qty_now = qty_spin.value()
            _lade_popup("buecher", True,
                        _txt("Fetching order book prices \u2026"))
            # (emm1432) im Oberflaechen-Faden lesen, nicht im Job - siehe
            # `open_build_detail`.
            _hub1432 = self._active_hub()
            # (emm1433) gleichzeitig holen wie beim Oeffnen - nur am NPC-Hub
            # ohne Multi-Hub-Buecher.
            _par1433 = 0
            try:
                if not _hub1432[2] and not self._bd_multihub_books():
                    _par1433 = 8
            except Exception:
                _par1433 = 0

            def _ladder_job():
                _l_region, _l_station, _l_struct = _hub1432

                def _lpf(n):
                    # (emm1447) Diese Rechnung gilt dem SOFORTKAUF: steht in
                    # den Optionen die Buy-Preisfunktion als Bestandspreis
                    # (Buy-Modus mit Fracht), wuerden Sell-Kaeufe und
                    # Buy-Bestand gemischt.
                    _o1447 = self._bd_opts
                    if "stock_price_fn" in (_o1447 or {}):
                        _o1447 = dict(_o1447,
                                      stock_price_fn=self._bd_pricemap.get)
                    return industry.production_plan(type_id, n, self._bd_pricemap.get,
                                                     self._bd_recipes, _o1447)

                def _lof(mtid):
                    try:
                        # emm722: dieselbe Kauf-Leiter wie der Oeffnen-Pfad -
                        # Multi-Hub-bewusst (Regel 9).
                        return self._bd_kauf_leiter(int(mtid), _l_region,
                                                    _l_station, _l_struct)
                    except Exception:
                        return []
                rows = industry.ladder_cost_curve([_qty_now], _lpf, _lof,
                                                  price_fn=self._bd_pricemap.get,
                                                  parallel=_par1433)
                return rows[0] if rows else None

            def _ladder_done(result):
                # (emm1433) nur fuer DIESES Fenster: kommt die Antwort, wenn
                # schon ein anderer Plan offen ist, gehoeren die Buecher
                # nicht zu ihm.
                if getattr(self, "_bd_dialog", None) is not dlg:
                    return
                if isinstance(result, dict):
                    import time as _t1434b
                    result["_ts"] = _t1434b.time()       # emm1434
                    result["_hub"] = _hub1432            # emm1447
                    self._bd_buecher_hub = _hub1432
                self._bd_ladder_result = result
                self.build_status.setText("")
                _lade_popup("buecher", False)
                rebuild()

            def _ladder_fail(msg):
                # (emm1447) wie `_ladder_done`: nur fuer DIESES Fenster -
                # sonst rechnete der Fehler eines geschlossenen Plans in den
                # Zustand des gerade offenen.
                if getattr(self, "_bd_dialog", None) is not dlg:
                    return
                self.build_status.setText(_txt("Recalculation failed: ") + str(msg))
                _lade_popup("buecher", False)
                rebuild()
            self._run(Worker(_ladder_job), _ladder_done, fail_cb=_ladder_fail,
                      label=_txt("Order book prices \u2026"), overlay=False)
        # FUER DAS ORDERBUCH-FENSTER ERREICHBAR MACHEN (emm840): dort
        # sitzt seit dem Ausduennen des Werkzeuge-Menues der Knopf
        # "Preise in den Plan uebernehmen". Es ruft GENAU DIESE
        # Funktion - kein zweiter Abrufweg, keine zweite Wahrheit.
        self._bd_ladder_refresh = _ladder_refresh
        # ME/TE AUTOMATISCH UEBERNEHMEN (Nutzer 30.09.2026): nach kurzer Pause
        # wie bei der Menge; ohne Orderbuch-Abruf (der liegt unter Tools) und
        # OHNE die Runplaner-Haken zu loeschen. Eingefroren: Felder gesperrt.
        _mete_timer = QTimer(dlg)
        _mete_timer.setSingleShot(True)
        _mete_timer.setInterval(600)
        self._bd_mete_timer = _mete_timer

        def _mete_uebernehmen():
            if getattr(self, "_bd_dialog", None) is not dlg:
                return
            if self._bd_plan_fest():
                return            # Felder sind gesperrt; Alt-Payload rechnet
            if not self._me_te_dirty(_current_me_te(),
                                     getattr(self, "_bd_me_te_applied", None)):
                return
            if (me_spin.value() != int(getattr(self, "_bd_me", 0) or 0)
                    or te_spin.value() != int(getattr(self, "_bd_te", 0) or 0)):
                # Endprodukt: ueber dieselbe Stelle wie editingFinished - nur
                # _bd_me zu setzen reichte nie, rebuild() liest _bd_opts.
                _ende_me_te_setzen()
            _store_cat_me_te()
            # Orderbuch-Ergebnis BLEIBT: die Ladder nimmt ihre Preise aus dem
            # Abruf, die Mengen live aus dem Plan (wie bei Menge/Decryptor).
            rebuild()
        _mete_timer.timeout.connect(_mete_uebernehmen)
        self._bd_mete_uebernehmen = _mete_uebernehmen   # fuer die b-Suite
        self._bd_mete_spins = tuple(_sp for _sp, _k in _me_te_spins)
        self._bd_reset_btn = recalc

        def _plan_reset():
            """RESET (Nutzer 30.09.2026): alles auf Standard - nach Rueckfrage.
            Einzelplan: frisch geoeffnet (wie "New build plan"). Buendel:
            dieselben Enden und Mengen, alles andere auf Standard. Der
            gespeicherte Plan aendert sich erst beim Speichern."""
            if getattr(self, "_bd_frozen", None):
                return
            ans = QMessageBox.question(
                dlg, _txt("Reset build plan?"),
                _txt("Do you really want to reset everything in \u201e{name}\u201c to "
                     "the defaults?").format(name=name),
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if ans != QMessageBox.Yes:
                return
            if type_id == industry.BUENDEL_ID:
                _e = {"type_id": industry.BUENDEL_ID, "multi": True, "qty": 1,
                      "label": name,
                      "enden": [[int(_t), int(_q)] for _t, _q in
                                (getattr(self, "_bd_buendel_enden", None) or [])]}
                dlg.close()
                self._multi_plan_oeffnen(_e, plan_id=None)
            else:
                dlg.close()
                self.open_build_detail(type_id, name, fresh=True)
        recalc.clicked.connect(lambda *_a: _plan_reset())
        self._bd_plan_reset = _plan_reset                # fuer die b-Suite

        def _toggle(checked=False):
            self._bd_force = bool(checked)
            self._bd_opts["force_build"] = bool(checked)
            rebuild()
        fbtn.clicked.connect(_toggle)

        def _toggle_prefer(checked=False):
            self._bd_prefer_owned = bool(checked)
            self._bd_opts["prefer_build_if_owned"] = bool(checked)
            rebuild()
        pbtn.clicked.connect(_toggle_prefer)

        def _toggle_paid(checked=False):
            # je Plan (emm1199); keine globale Vorgabe (emm1200) - der Stand
            # wird mit dem Plan gespeichert.
            self._bd_stock_paid = bool(checked)
            rebuild()
            # SOFORT IN DEN PLAN (Nutzer 02.12.2026: "aendere ich die
            # Einstellung, schliesse den Plan und oeffne ihn wieder, ist sie
            # per Plan gespeichert") - derselbe stille Weg wie die Hub-Wahl
            # (emm1131): nur ein SCHON gespeicherter, nicht eingefrorener
            # Plan; ein neuer bleibt ungespeichert.
            self._auto_plan_sichern()
        paid_cb.clicked.connect(_toggle_paid)

        # BUGFIX (4. und tats\u00e4chlich letzter Versuch - siehe die drei
        # vorherigen Kommentare unten f\u00fcr die Fehlschl\u00e4ge, alle mit echten
        # Dialog-Tests widerlegt): ME/TE des Endprodukts hatten bisher GAR
        # KEINEN Live-Handler.
        # WARUM SELBST "Neu berechnen" DAS NICHT KORRIGIERT: self._bd_opts wird
        # nur EINMAL beim \u00d6ffnen des Dialogs per "self._bd_opts = dict(opts)"
        # gesetzt (Zeile ~6546) - eine KOPIE, kein Alias. Danach schreibt NICHTS
        # den Schl\u00fcssel "me" (oder "me_map"[type_id]) je wieder neu - auch
        # "Neu berechnen"/_recompute() nicht, das nur self._bd_me aktualisiert,
        # aber nie in self._bd_opts zur\u00fcckschreibt. Direkter Fix: exakt
        # dieselbe eff_me-Formel wie beim ersten \u00d6ffnen (Zeile ~6400) hier
        # erneut anwenden UND direkt in self._bd_opts schreiben - genau das
        # Muster, das "Alles selbst bauen"/"Rest mitbauen" schon nutzen.
        def _ende_me_te_setzen():
            """ME/TE des Endprodukts aus den Feldern in _bd_* UND _bd_opts -
            EINE Stelle fuer editingFinished und den Entprell-Timer."""
            self._bd_me_manuell = True
            self._bd_me = me_spin.value()
            self._bd_te = te_spin.value()
            self._ende_me_in_opts(type_id)   # samt Rig und Rolle (emm1462)

        def _on_me_te_finished():
            # NUR BEI ECHTER AENDERUNG (Nutzer, Sitzung 20: beim Bearbeiten von
            # ME/TE "verschwindet die Anzeige kurzzeitig komplett").
            # `editingFinished` feuert auch beim blossen VERLASSEN des Feldes -
            # von ME nach TE zu klicken loeste also einen vollen Rebuild aus,
            # der die Karte abreisst und neu aufbaut, ohne dass sich ein Wert
            # geaendert hat.
            if (me_spin.value() == int(getattr(self, "_bd_me", 0) or 0)
                    and te_spin.value() == int(getattr(self, "_bd_te", 0) or 0)):
                return
            # SELBST GESETZT: ab hier fasst die ESI-Vorbelegung die Felder nicht
            # mehr an (Sitzung 20). Wer bewusst 0 eintraegt, behaelt 0.
            _ende_me_te_setzen()
            # NICHT DIREKT rebuild() AUFRUFEN - APP-ABSTURZ (Nutzer: "TE
            # eingeben im Bauplan, App schliesst sich, keine Fehlermeldung").
            # `editingFinished` feuert MITTEN in Qts Fokusbehandlung fuer genau
            # diesen Spinner. rebuild() baut den Invention-Tab neu auf und
            # loescht dabei per deleteLater() alle Karten - auch die, in der
            # dieser Spinner gerade steckt. Ein Widget, das aus seinem eigenen
            # Signal heraus sein Elternteil abraeumt, ist in Qt ein harter
            # Absturz (C++-Ebene, deshalb kein Python-Traceback und nichts in
            # fehler.log). singleShot(0, ...) haengt den Rebuild an die
            # Ereignisschleife: er laeuft erst, wenn Qt mit dem Fokuswechsel
            # fertig ist. Fuer den Nutzer identisch, nur einen Wimpernschlag
            # spaeter.
            QTimer.singleShot(0, rebuild)
        me_spin.editingFinished.connect(_on_me_te_finished)
        te_spin.editingFinished.connect(_on_me_te_finished)

        from PySide6.QtWidgets import QSpinBox as _SBx
        # Nutzer-Vorgabe: Puffer und Fracht gehoeren nach OBEN zu den
        # Grundeinstellungen, nicht in die Fusszeile. Eigene Zeile direkt
        # unter der Kopfleiste - dort ist Platz, und unten bleiben nur noch
        # die Aktionen.
        r2s = QHBoxLayout(); r2s.setContentsMargins(0, 0, 0, 0)
        r2 = QHBoxLayout()
        # PUFFER gehoert zur Einkaufsliste, nicht zu den Grundeinstellungen
        # (Nutzer). Er wirkt beim Hinzufuegen zum Wagen - also steht er auch
        # dort unten, direkt neben dem Knopf.
        # PUFFER UND EINKAUFSWAGEN-KNOPF ENTFERNT (Nutzer: "alles ist jetzt
        # ueber den Material-Tab machbar"). Beides ist in das Einkaufsfenster
        # gewandert, das "Einkaufsliste erstellen" oeffnet - dort stehen die
        # Mengen, der Puffer und beide Kopier-Knoepfe beieinander, und die
        # Zahlen stammen nachweislich aus derselben Rechnung wie der Plan.
        # Die EINSTELLUNG `bau_buy_surplus` bleibt: das Fenster liest und
        # schreibt sie, ebenso `_plan_to_cart` fuer andere Aufrufer.
        r2.addSpacing(14)
        _tl = QLabel(_txt("Cargo hold:")); _tl.setObjectName("Muted")
        transport_cap_spin = _SBx(); transport_cap_spin.setRange(0, 5_000_000)
        transport_cap_spin.setSingleStep(10000); transport_cap_spin.setSuffix(" m\u00b3")
        transport_cap_spin.setMaximumWidth(110)
        transport_cap_spin.setValue(int(self.settings.get("bau_transport_m3", 350000)))
        transport_cap_spin.setToolTip(_txt("Cargo per trip in m\u00b3 \u2013 ~350'000 m\u00b3 = 1 "
                                           "jump freighter. 0 = unlimited (no warning/trips)."))
        # Beide Kostenarten UNTEREINANDER, kein Entweder/Oder mehr
        # (Nutzer-Fall: Frachtdienst nach ISK/m\u00b3 UND zusaetzlich eigene
        # Jumpfrachter-Spruenge, deren Fuel als Pauschale pro Fahrt anfaellt).
        # Beides wird addiert; ein Feld auf 0 faellt einfach weg.
        _tcol = QVBoxLayout(); _tcol.setContentsMargins(0, 0, 0, 0); _tcol.setSpacing(2)
        _trow1 = QHBoxLayout(); _trow1.setContentsMargins(0, 0, 0, 0); _trow1.setSpacing(4)
        # ZWEI KATEGORIEN (emm1146, Nutzer: "Freight Costs Raw Materials (das
        # was es schon gibt aber nicht mit diesem Namen) und Freight Costs
        # Endproducts").
        _tlbl1 = QLabel(_txt("Raw materials:")); _tlbl1.setObjectName("Muted")
        _tlbl1.setMinimumWidth(96)
        transport_rate_m3_spin = IskGroupedSpin()
        transport_rate_m3_spin.setRange(0, 2_000_000_000)
        transport_rate_m3_spin.setMaximumWidth(140)
        transport_rate_m3_spin.setSuffix(" ISK/m\u00b3")
        transport_rate_m3_spin.setSingleStep(10)
        transport_rate_m3_spin.setValue(int(self.settings.get("bau_transport_rate", 0)))
        transport_rate_m3_spin.setToolTip(_txt(
            "ISK per m³ of transport volume – e.g. the price of your "
              "hauling service.\nMultiplied by the total volume of the "
              "shopping list."))
        _trow1b = QHBoxLayout(); _trow1b.setContentsMargins(0, 0, 0, 0); _trow1b.setSpacing(4)
        _tlbl1b = QLabel(_txt("End products:")); _tlbl1b.setObjectName("Muted")
        _tlbl1b.setMinimumWidth(96)
        transport_rate_end_spin = IskGroupedSpin()
        transport_rate_end_spin.setRange(0, 2_000_000_000)
        transport_rate_end_spin.setMaximumWidth(140)
        transport_rate_end_spin.setSuffix(" ISK/m\u00b3")
        transport_rate_end_spin.setSingleStep(10)
        transport_rate_end_spin.setValue(
            int(self.settings.get("bau_transport_rate_end", 0) or 0))
        transport_rate_end_spin.setToolTip(_txt(
            "ISK per m\u00b3 for hauling the BUILT end products back to your trade hub.\nMultiplied by their packaged volume. The load is split into trips of at most your cargo hold; a trip below the freight minimum costs the flat fee.\n0 = no return freight."))
        # EIGENER FRACHTRAUM FUER DIE RUECKFAHRT (emm1147). 0 zeigt "= cargo
        # hold" und rechnet mit dem Frachtraum der Hinfahrt.
        transport_cap_end_spin = _SBx()
        transport_cap_end_spin.setRange(0, 5_000_000)
        transport_cap_end_spin.setSingleStep(10000)
        transport_cap_end_spin.setSuffix(" m\u00b3")
        transport_cap_end_spin.setMaximumWidth(120)
        # EIN NORMALES ZAHLENFELD (emm1163, Nutzer 01.12.2026: "lass das
        # feld leer damit ich wenigstens was tippen kann also genau gleich
        # wie oben kubik/trip"). Der Sondertext "= cargo hold" ist weg; ohne
        # eigenen Wert steht der Frachtraum der Hinfahrt drin - dieselbe
        # Zahl, mit der dann auch gerechnet wird (`frachtraum_rueck`).
        transport_cap_end_spin.setValue(
            int(self.settings.get("bau_transport_m3_end", 0)
                or self.settings.get("bau_transport_m3", 0) or 0))
        transport_cap_end_spin.setToolTip(_txt(
            "Cargo per trip in m\u00b3 for the way BACK with the end products \u2013 it can differ from the way there (another ship or another freight service).\nEmpty (0) = same as the cargo hold of the way there."))
        self._bd_fracht_end_cap_spin = transport_cap_end_spin   # b-Suite
        self._bd_fracht_end_spin = transport_rate_end_spin      # b-Suite
        _trow2 = QHBoxLayout(); _trow2.setContentsMargins(0, 0, 0, 0); _trow2.setSpacing(4)
        _tlbl2 = QLabel(_txt("Own trip:")); _tlbl2.setObjectName("Muted")
        _tlbl2.setMinimumWidth(96)
        _trow2.addWidget(_tlbl2)
        transport_rate_trip_spin = IskMillionSpin()
        transport_rate_trip_spin.setRange(0, 100_000)
        transport_rate_trip_spin.setSingleStep(1)
        transport_rate_trip_spin.setMaximumWidth(140)
        transport_rate_trip_spin.setValue(
            float(self.settings.get("bau_transport_trip_cost", 0) or 0) / 1_000_000.0)
        _trow2.addWidget(transport_rate_trip_spin)
        # "OWN TRIP" NICHT MEHR IM FENSTER (emm1136): die Zeile wird nicht
        # eingehaengt, das Feld steht fest auf 0 - `config.own_trip_ausbauen`
        # hat alte Betraege in "Extra cost" ueberfuehrt.
        transport_rate_trip_spin.setValue(0)
        self._bd_own_trip_zeile = _trow2          # b-/aa-Suite
        # MINDESTVOLUMEN DES FRACHTDIENSTES (emm961) - dritte Zeile, dieselben
        # Felder wie in der Multi-Hub-Karte des Materials-Reiters.
        _trow3 = QHBoxLayout(); _trow3.setContentsMargins(0, 0, 0, 0); _trow3.setSpacing(4)
        _tlbl3 = QLabel(_txt("Freight minimum:")); _tlbl3.setObjectName("Muted")
        _tlbl3.setMinimumWidth(96)
        _tr_min_vol, _tr_min_flat = self._bd_frmin_felder_bauen(dlg, lambda: rebuild())
        # EIN GLEICHMAESSIGES RASTER (emm1156, Nutzer-Bild 01.12.2026:
        # "Frachtkosten kannst du schoener anordnen bitte das alles
        # gleichmaessig ist"). Drei Zeilen, je Beschriftung + zwei gleich
        # breite Felder; der Frachtraum der Hinfahrt steht jetzt in SEINER
        # Zeile (Raw materials) statt als eigener Block links daneben:
        #   Raw materials:    [ISK/m3]   [Frachtraum je Fuhre]
        #   End products:     [ISK/m3]   [Frachtraum je Fuhre]
        #   Freight minimum:  [m3]       [Pauschale]
        from PySide6.QtWidgets import QGridLayout as _QGrid1156, QSizePolicy
        _tg1156 = _QGrid1156()
        _tg1156.setContentsMargins(0, 0, 0, 0)
        _tg1156.setHorizontalSpacing(6)
        _tg1156.setVerticalSpacing(3)
        _tl.hide()                 # alte Beschriftung links: nicht mehr noetig
        _tl.setParent(dlg)         # kein Geisterfenster
        for _w1156 in (transport_cap_spin, transport_cap_end_spin):
            _w1156.setSuffix(_txt(" m\u00b3/trip"))
        _fz1156 = ((_tlbl1, transport_rate_m3_spin, transport_cap_spin),
                   (_tlbl1b, transport_rate_end_spin, transport_cap_end_spin),
                   (_tlbl3, _tr_min_vol, _tr_min_flat))
        for _r1156, _zl1156 in enumerate(_fz1156):
            for _c1156, _w1156 in enumerate(_zl1156):
                _tg1156.addWidget(_w1156, _r1156, _c1156)
        for _c1697 in (1, 2):         # die Felder fuellen die Karte (emm1697)
            _tg1156.setColumnStretch(_c1697, 1)
        self._bd_fracht_raster = _fz1156          # b-Suite
        _tcol.addLayout(_tg1156)
        r2s.addLayout(_tcol)
        # NICHT MEHR GEQUETSCHT (emm1148, Nutzer-Bild 01.12.2026: "Freight
        # minimur" und "argo hold" abgeschnitten). Die Beschriftungen und das
        # neue Frachtraum-Feld bekommen ihre GEMESSENE Breite als Minimum
        # (nicht geraten - unter Windows sind dieselben Texte breiter), und
        # der Haken "Freight in decision" wandert unter die Felder, damit
        # die Zeile daneben den Platz hat.
        # (ohne die Zeile "Own trip" - sie ist seit emm1136 ausgebaut)
        _lb1148 = (_tlbl1, _tlbl1b, _tlbl3)
        self._bd_fracht_breiten = (_lb1148, transport_cap_end_spin)  # b-Suite

        def _fracht_breiten1148():
            # ERST MESSEN, WENN DIE KARTE IM FENSTER SITZT: vorher gilt die
            # Schrift des Fensters noch nicht, und die gemessene Breite ist
            # zu klein (von b1148 gefangen).
            try:
                bw = 0
                for lb in _lb1148:
                    lb.setMinimumWidth(0)
                    bw = max(bw, lb.sizeHint().width())
                for lb in _lb1148:
                    lb.setMinimumWidth(max(96, bw + 4))
                # (emm1156) ALLE SECHS FELDER GLEICH BREIT. Seit emm1697 in
                # der Transport-Karte: sie teilen sich deren Breite und sind
                # mindestens so breit wie ihr breitester Inhalt (gemessen,
                # sechs Stellen - `sizeHint` rechnet mit der Obergrenze von
                # zwei Milliarden, das sprengte die Spalte).
                fw = 110
                for _zl in _fz1156:
                    for _f in _zl[1:]:
                        _fm = _f.fontMetrics()
                        fw = max(fw, 44 + max(
                            _fm.horizontalAdvance(_f.text()),
                            _fm.horizontalAdvance("999999" + _f.suffix())))
                for _zl in _fz1156:
                    for _f in _zl[1:]:
                        _f.setMinimumWidth(fw)
                        _f.setMaximumWidth(16777215)
                        _f.setSizePolicy(QSizePolicy.Expanding,
                                         QSizePolicy.Fixed)
                self._bd_seite.legen()
            except (RuntimeError, AttributeError):  # Fenster schon zu
                pass
        QTimer.singleShot(0, lambda: _fracht_breiten1148())
        freight_dec_cb = QCheckBox(_txt("Freight in decision"))
        freight_dec_cb.setChecked(
            bool(self.settings.get("bau_freight_in_decision", True)))
        freight_dec_cb.setToolTip(_txt(
            "ON: the freight service rate (ISK/m\u00b3) is added to the purchase price "
            "of every material \u2013 the plan then decides \u201ebuy or build\u201c with the "
            "LANDED price instead of the hub price. Bulky material becomes less "
            "attractive, compact material more.\n"
            "The freight cost is then inside \u201eBuild cost/unit\u201c and is NOT "
            "deducted twice.\n"
            "OFF: decision purely by hub price, freight cost deducted from profit "
            "only at the end (old behaviour).\n"
            "A flat amount for your own trip goes into \u201eExtra cost\u201c."))
        _tg1156.addWidget(freight_dec_cb, 3, 0, 1, 3)   # unter dem Raster
        # OFFEN IN DER TRANSPORT-KARTE (emm1697) - vorher zugeklappt unter
        # "Details".
        _fr_w = QWidget(); _fr_w.setLayout(r2s)
        # ZUSATZKOSTEN (Nutzer-Wunsch): frei eingebbarer Betrag, der vom Gewinn
        # abgeht - z.B. gekaufte BPCs, Vermittlungsgebuehren, Corp-Abgaben.
        # Bewusst EIN Feld ohne Kategorien: was da hineingehoert, weiss der
        # Nutzer besser als wir, und jede Kategorienliste waere geraten.
        _xc_row = QHBoxLayout(); _xc_row.setSpacing(6)
        _xc_lbl = QLabel(_txt("Total amount:")); _xc_lbl.setObjectName("Muted")
        _xc_row.addWidget(_xc_lbl)
        # IskMillionSpin statt roher QDoubleSpinBox: zeigt 850 als "850M" und
        # 1150 als "1,15B" und nimmt beide Schreibweisen auch entgegen. Die
        # Klasse gibt es schon - kein zweites Zahlenformat erfinden.
        extra_cost_spin = IskMillionSpin()
        extra_cost_spin.setRange(0.0, 1_000_000.0)
        extra_cost_spin.setDecimals(2)
        extra_cost_spin.setMaximumWidth(130)
        extra_cost_spin.setValue(
            float(self.settings.get("bau_extra_cost", 0) or 0) / 1_000_000.0)
        extra_cost_spin.setToolTip(_txt(
            "A freely entered amount deducted from the profit – e.g. "
              "purchased BPCs, brokerage, corp dues.\nApplies to the "
              "WHOLE build plan, not per unit."))
        _xc_row.addWidget(extra_cost_spin)
        _xc_row.addStretch()
        _xc_w = QWidget(); _xc_w.setLayout(_xc_row)
        # Beide Sektionen NEBENEINANDER in einer Zeile, jede nur so breit wie
        # ihr Text (compact_header) - vorher zog sich "Fracht & Transport"
        # ueber die volle Fensterbreite, ohne dass da etwas stand.
        _tp_row = QVBoxLayout(); _tp_row.setContentsMargins(0, 0, 0, 0)
        _tp_row.setSpacing(6)
        _tp_row.addWidget(self._collapsible(
            _txt("Extra cost"), _xc_w, expanded=False,
            compact_header=True,
            tip=_txt("One-off amount for this build plan that is deducted from the "
                     "profit \u2013 e.g. bought BPCs.")))
        # ZWEI VOLUMEN-ZEILEN UNTER DEN BEIDEN KLAPPSEKTIONEN (emm769).
        # Nutzer 30.10.2026: "füge bitte in Details Tab unterhalb von
        # freight cost und Extra kost, zwei neue Spalten ein die Zeigen
        # Einkaufsmaterial Volumen / Alle Endprodukte Volumen". Das
        # EINKAUFS-Volumen gab es schon in der Transport-Zeile weiter
        # unten (`tinfo["volume"]`) - es kommt hier aus DERSELBEN Zahl,
        # keine zweite Rechnung (Regel 9). Das ENDPRODUKT-Volumen ist
        # neu: was am Ende wieder heraustransportiert werden muss.
        self._bd_vol_buy_lbl = QLabel("")
        self._bd_vol_end_lbl = QLabel("")
        for _vl, _tip in (
                (self._bd_vol_buy_lbl,
                 _txt("Volume of the plan's shopping list including the "
                      "material buffer - the same number the transport "
                      "line below uses. This is what has to come IN.")),
                (self._bd_vol_end_lbl,
                 _txt("Packaged volume of ALL end products of this plan - "
                      "what has to go OUT once everything is built."))):
            _vl.setObjectName("Muted")
            _vl.setStyleSheet(f"font-size:{theme.FS_SMALL};")
            _vl.setToolTip(_tip)
            _tp_row.addWidget(_vl)
        _tp_w = QWidget(); _tp_w.setLayout(_tp_row)
        # IN DIE OBERE ZEILE (Nutzer: "nur in einer Linie, aktuell sinds 2").
        # VOR den Stretch einfuegen, sonst landen beide Sektionen ganz rechts
        # am Fensterrand statt neben den Bedienelementen. Kein eigener Stretch
        # im _tp_row - den liefert ctrl, zwei hintereinander wuerden den Platz
        # aufteilen und die Sektionen mittig zerren.
        # Nicht mehr in die Kopfzeile - dieselbe Details-Zeile wie Verkaufsort
        # und -charakter. VOR dem Stretch einfuegen, sonst rutschen die beiden
        # Klapp-Koepfe an den rechten Fensterrand.
        _set_row.addWidget(_tp_w)
        _set_row.addStretch()

        # NEURECHNUNG ENTKOPPELN. Erster Wurf haengte `rebuild()` direkt an
        # editingFinished - das rechnet `production_plan` ueber den GANZEN
        # Baum, im GUI-Thread, und editingFinished feuert bei jedem
        # Fokuswechsel und jedem Pfeilklick. Ergebnis beim Nutzer: "laedt
        # relativ lange und friert paar mal fast ein".
        # Zwei Bremsen:
        #   (1) nur bei ECHTER Aenderung - der bisherige Wert wird gemerkt.
        #   (2) Entprellung: schnelle Klicks loesen EINE Rechnung aus, nicht N.
        # Die Zusatzkosten aendern den Plan nicht, nur Gewinn/Marge - ein
        # vollstaendiger Neuaufbau ist hier ohnehin mehr als noetig; das
        # bleibt der naechste Schritt (s. OFFENE_PUNKTE).
        _xc_last = {"v": float(self.settings.get("bau_extra_cost", 0) or 0)}
        _xc_timer = QTimer(dlg)
        _xc_timer.setSingleShot(True)
        _xc_timer.setInterval(450)

        def _apply_extra_cost():
            _cb = getattr(self, "_bd_full_rebuild", None)
            if callable(_cb):
                _cb()

        _xc_timer.timeout.connect(_apply_extra_cost)

        def _save_extra_cost(*_a):
            _new = float(extra_cost_spin.value()) * 1_000_000.0
            if abs(_new - _xc_last["v"]) < 0.5:
                return          # unveraendert - nichts tun
            _xc_last["v"] = _new
            self.settings["bau_extra_cost"] = _new
            # emm757: sofort auch in den GESPEICHERTEN Plan - sonst ist
            # die Eingabe beim Schliessen ohne "Save build plan" weg.
            self._plan_kosten_nachfuehren(extra_cost=_new)
            config.save_settings(self.settings)
            _xc_timer.start()   # entprellt: erst 450 ms nach der letzten Eingabe

        extra_cost_spin.editingFinished.connect(_save_extra_cost)
        extra_cost_spin.valueChanged.connect(_save_extra_cost)

        # ENTPRELLT wie die Zusatzkosten daneben (gleiche Mechanik, gleicher
        # Grund): `valueChanged` feuert bei JEDER getippten Ziffer. Vorher hing
        # daran direkt ein config.save_settings() UND ein komplettes rebuild()
        # des Plans - bei "350000" also sechs volle Neuberechnungen hinter-
        # einander. Der Nutzer sah ein eingefrorenes Fenster ("einige Sekunden
        # spaeter war es wieder da, aber es war knapp"). Jetzt wird 450 ms nach
        # der LETZTEN Eingabe genau einmal gerechnet.
        _tr_timer = QTimer(dlg)
        _tr_timer.setSingleShot(True)
        _tr_timer.setInterval(450)

        def _apply_transport():
            self.settings["bau_transport_m3"] = int(transport_cap_spin.value())
            # BEIDE Werte werden immer gespeichert und immer gerechnet.
            self.settings["bau_transport_rate"] = float(
                transport_rate_m3_spin.value())
            self.settings["bau_transport_rate_end"] = float(   # emm1146
                transport_rate_end_spin.value())
            self.settings["bau_transport_m3_end"] = int(       # emm1147
                transport_cap_end_spin.value())
            self._plan_kosten_nachfuehren(
                transport_rate_end=float(
                    self.settings["bau_transport_rate_end"]),
                transport_m3_end=float(
                    self.settings["bau_transport_m3_end"]))
            self.settings["bau_transport_trip_cost"] = (
                float(transport_rate_trip_spin.value()) * 1_000_000.0)
            self.settings["bau_freight_in_decision"] = bool(
                freight_dec_cb.isChecked())
            # emm757: sofort auch in den GESPEICHERTEN Plan - sonst ist
            # die Eingabe beim Schliessen ohne "Save build plan" weg.
            self._plan_kosten_nachfuehren(
                transport_m3=float(self.settings["bau_transport_m3"]),
                transport_rate=float(self.settings["bau_transport_rate"]),
                transport_trip_cost=float(
                    self.settings["bau_transport_trip_cost"]))
            config.save_settings(self.settings)
            transport_ref["cap"] = float(self.settings.get("bau_transport_m3", 0) or 0)
            transport_ref["mode"] = None      # kein Entweder/Oder mehr
            transport_ref["rate"] = float(self.settings.get("bau_transport_rate", 0) or 0)
            transport_ref["trip"] = float(self.settings.get("bau_transport_trip_cost", 0) or 0)
            transport_ref["in_decision"] = bool(freight_dec_cb.isChecked())
            rebuild()

        _tr_timer.timeout.connect(_apply_transport)

        def _save_transport(*_a):
            _tr_timer.start()      # entprellt - siehe oben
            # Checkliste (emm1755): jedes Frachtfeld zaehlt, auch die 0 -
            # `valueChanged` haengt erst NACH dem Vorbelegen dran
            self._cl_merken("fracht")
        transport_cap_spin.valueChanged.connect(_save_transport)
        transport_rate_m3_spin.valueChanged.connect(_save_transport)
        transport_rate_end_spin.valueChanged.connect(_save_transport)
        transport_cap_end_spin.valueChanged.connect(_save_transport)
        transport_rate_trip_spin.valueChanged.connect(_save_transport)
        freight_dec_cb.toggled.connect(_save_transport)
        self._bd_fracht_felder = (transport_rate_m3_spin, freight_dec_cb)
        self._bd_fracht_frost()

        # (hier hing der Modus-Umschalter des alten Dropdowns - entfaellt,
        # seit beide Kostenarten gleichzeitig zaehlen)
        r2.addSpacing(14)
        _footer_sep = QFrame(); _footer_sep.setFrameShape(QFrame.VLine)
        _footer_sep.setStyleSheet(f"background:{theme.BORDER}; max-width:1px; min-width:1px;")
        r2.addWidget(_footer_sep)
        # Nutzer-Vorgabe: die beiden HAUPTAKTIONEN nach unten LINKS und
        # groesser - vorher standen sie ganz rechts am Fensterrand, wo man
        # sie zuletzt sucht. Der Stretch wandert dahinter.
        # "Zu Einkaufswagen hinzufuegen" ENTFAELLT - der Weg fuehrt jetzt ueber
        # Materialien-Tab -> "Einkaufsliste erstellen". Gegengeprueft, bevor der
        # Knopf verschwand: beide Wege lieferten dieselbe Appraisal auf die ISK
        # genau (Buy 40'842'249,21 / 9'552,47 m3, 15 Positionen).
        # "Bauplan speichern" sitzt jetzt OBEN in der Bedienleiste, zwischen
        # "Neu berechnen" und "Alle Materialien gekauft" (Nutzer) - und
        # BEWUSST NEUTRAL statt cyan: hervorgehoben ist dort genau EINE
        # Aktion, und das ist "Neu berechnen". Zwei leuchtende Knoepfe
        # nebeneinander heben sich gegenseitig auf.
        save_btn = self._bd_save_btn = QPushButton(_txt("Save build plan"))
        save_btn.setIcon(icons.icon("check"))
        save_btn.setMinimumHeight(34)
        # HERVORGEHOBEN IST JETZT SPEICHERN (Nutzer 30.09.2026: "ich wuerde
        # eher Save Buildplan einfaerben"); Reset daneben neutral.
        save_btn.setObjectName("Primary")
        save_btn.setStyleSheet("font-size:13px; font-weight:800; padding:6px 16px;")
        recalc.setStyleSheet(_secondary_btn_css)
        save_btn.setToolTip(_txt(
            "Save this build plan under a name \u2013 it then appears under \u201eMy build plans\u201c to work through."))

        def _save_plan(still=False):
            # `still` (emm1085): Auto build plan schreibt einen SCHON
            # gespeicherten Plan ohne Rueckfrage in sich selbst zurueck -
            # kein Popup, kein Einfrieren, keine Reservierungs-Frage. Ein
            # Klick auf den Knopf schickt Qts `checked` = False hierher,
            # also den normalen Weg.
            still = (still is True)
            from PySide6.QtWidgets import QInputDialog
            import time as _t
            default = f"{name} \u00d7{qty_spin.value()}"
            # GESPEICHERTER PLAN OFFEN -> SEIN NAME ist die Vorgabe (emm334,
            # Nutzer 02.10.2026: "2 Bauplaene per rotem X geloescht, beim
            # Wiederaufmachen waren sie wieder da"). Nachgestellt (b87): beim
            # Buendel schlug Speichern "<Name> x1" vor - ein anderer Name, also
            # entstand ein NEUER Plan, der geoeffnete blieb unveraendert.
            _offen_id = getattr(self, "_bd_open_plan_id", None)
            _offen = next((p for p in (self.settings.get("bau_saved_plans", []) or [])
                           if _offen_id is not None and p.get("id") == _offen_id), None)
            # UEBERSCHREIBEN ODER DUPLIKAT? (emm864, Nutzer 08.11.2026:
            # "mit 'speichern button' will ich ja eigentlich ein dublikat
            # erstellen, normalerweise". Am 02.10.2026 wollte derselbe
            # Nutzer beim Speichern ausdruecklich KEIN Duplikat - beides
            # stimmt fuer je einen Fall, also fragt ein Popup bei JEDEM
            # Speichern eines offenen gespeicherten Plans. Standard bleibt
            # Ueberschreiben (das Verhalten bis heute): es schreibt ueber
            # die id in GENAU diesen Plan zurueck, ohne Namensfeld;
            # Umbenennen geht weiter per Rechtsklick ("Rename...").
            plans = self.settings.setdefault("bau_saved_plans", [])
            overwrite_id = None
            existing = None
            if still and (_offen is None or not _offen.get("label")):
                return False           # nichts Gespeichertes offen
            if _offen is not None and _offen.get("label"):
                label = str(_offen["label"])
                box = QMessageBox(dlg)
                box.setWindowTitle(_txt("Save build plan"))
                box.setText(_txt("„{name}“ is a saved build plan. "
                                 "Write the changes back into it, or save "
                                 "them as a duplicate next to it?")
                            .format(name=label))
                _ow_btn = box.addButton(_txt("Overwrite"),
                                        QMessageBox.AcceptRole)
                _du_btn = box.addButton(_txt("Save as duplicate"),
                                        QMessageBox.DestructiveRole)
                box.addButton(_txt("Cancel"), QMessageBox.RejectRole)
                box.setDefaultButton(_ow_btn)
                if still:                  # still = ohne Popup ueberschreiben
                    box.exec = lambda: None
                    box.clickedButton = lambda: _ow_btn
                box.exec()
                _kl = box.clickedButton()
                if _kl is _ow_btn:
                    overwrite_id = _offen.get("id")
                    existing = _offen      # Quellen-Stand des Buendels bleibt
                elif _kl is _du_btn:
                    # Namensfeld NUR hier - beim bewussten Duplikat ist das
                    # kein Widerspruch zum 02.10.-Entscheid. Vorgabe: der
                    # naechste freie "{Name} (n)".
                    _vergeben = {p.get("label") for p in plans}
                    _n = 2
                    _kand = f"{label} ({_n})"
                    while _kand in _vergeben:
                        _n += 1
                        _kand = f"{label} ({_n})"
                    _neu, ok = QInputDialog.getText(
                        dlg, _txt("Save as duplicate"),
                        _txt("Name of the duplicate:"), text=_kand)
                    _neu = config.plan_name_bereinigen(_neu)
                    if not ok or not _neu:
                        return
                    # Ein Duplikat darf NIE stillschweigend einen
                    # bestehenden Plan ueberschreiben - ein vergebener
                    # Name wird hochnummeriert.
                    if _neu in _vergeben:
                        _n = 2
                        while f"{_neu} ({_n})" in _vergeben:
                            _n += 1
                        _neu = f"{_neu} ({_n})"
                    label = _neu
                else:
                    return                 # Abbrechen
            else:
                label, ok = QInputDialog.getText(
                    dlg, _txt("Save build plan"),
                    _txt("Name of the build plan:"), text=default)
                label = config.plan_name_bereinigen(label)
                if not ok or not label:
                    return
                existing = next((p for p in plans if p.get("label") == label), None)
            if existing is not None and overwrite_id is None:
                box = QMessageBox(dlg)
                box.setWindowTitle(_txt("Build plan already exists"))
                box.setText(_txt("A build plan named \u201e{name}\u201c already exists. "
                                 "Overwrite the existing one or create a new one next to "
                                 "it?").format(name=label))
                overwrite_btn = box.addButton(_txt("Overwrite"), QMessageBox.AcceptRole)
                new_btn = box.addButton(_txt("Create new"), QMessageBox.DestructiveRole)
                box.addButton(_txt("Cancel"), QMessageBox.RejectRole)
                box.setDefaultButton(overwrite_btn)
                box.exec()
                clicked = box.clickedButton()
                if clicked is overwrite_btn:
                    overwrite_id = existing.get("id")
                elif clicked is new_btn:
                    base = label
                    existing_labels = {p.get("label") for p in plans}
                    n = 2
                    candidate = f"{base} ({n})"
                    while candidate in existing_labels:
                        n += 1
                        candidate = f"{base} ({n})"
                    label = candidate
                else:
                    return   # Abbrechen
            # PLAN FESTNAGELN (Nutzer-Ansage Sitzung 10, Variante A:
            # "Bauplan einmal eingestellt, darf er sich nicht veraendern").
            # Gespeichert = fest. Ohne das rechnete jedes Oeffnen den Plan
            # neu: andere Runs (Bestand hat sich geaendert) UND eine andere
            # Charakter-Zuteilung (freie Slots haben sich geaendert). Weil der
            # Haekchen-Schluessel den Charakter traegt ("Stufe|Charakter|Item"),
            # verlor damit jeder gesetzte Haken seinen Anker - der Nutzer hakte
            # ab und fand am naechsten Tag wieder offene Runs vor.
            #
            # KEIN ZWEITER EINFRIER-PFAD: wir gehen ueber genau den Knopf, den
            # es schon gibt (EINE Wahrheit). Der packt den Plan-Schnappschuss,
            # und solange der liegt, wird production_plan gar nicht mehr
            # gerufen - Rezept-Struktur, Mengen, Runs und Zuteilung stehen fest.
            # Ist der Plan schon eingefroren, bleibt alles wie es ist.
            #
            # ERST FRAGEN (Nutzer 29.09.2026: "speichere ich einen Multiplan,
            # wird er automatisch eingefroren, das ist nicht gut, weil ich die
            # Materialien evtl. noch gar nicht gekauft habe - besser ein
            # Popup, das nachfragt, und WARUM man einfrieren soll", fuer
            # JEDEN Bauplan). Nein = gespeichert, aber offen; der Knopf
            # "Freeze plan" holt es spaeter nach und schreibt
            # es in den gespeicherten Plan (_save_frozen_to_plan).
            _war_schon_fest = bool((getattr(self, "_bd_frozen", None)
                                    or {}).get("plan_snapshot"))
            if still:
                _war_schon_fest = True     # stilles Speichern fragt nie
            _nicht_fest1769 = False
            if not _war_schon_fest and self._einfrieren_fragen(dlg, label):
                # Die zwei Hinweise aus dem Einfrier-Knopf passen hier nicht
                # ("Plan noch SPEICHERN!" - wir speichern ja gerade). Der
                # Aufrufer meldet stattdessen einmal am Ende, s. unten.
                self._bd_autofreeze = True
                # (emm1769) DAS EINFRIEREN GEHOERT DEM EINTRAG, DER GLEICH
                # ENTSTEHT: bei "Save as duplicate" stand hier noch die id
                # des Originals - es wurde mit eingefroren, bekam den
                # geaenderten Stand und reservierte dasselbe Material noch
                # einmal.
                _offen1769 = getattr(self, "_bd_open_plan_id", None)
                self._bd_open_plan_id = overwrite_id
                try:
                    frozen_btn.setChecked(True)   # -> _on_freeze_toggle(True)
                finally:
                    self._bd_autofreeze = False
                    self._bd_open_plan_id = _offen1769
                # Bestand oder Orderbuecher laden noch: abgelehnt - das muss
                # am Ende dastehen, "saved" allein klaenge nach fertig.
                _nicht_fest1769 = not getattr(self, "_bd_frozen", None)

            checked = []

            def collect(item):
                if item.checkState(0) == Qt.Checked:
                    t = item.data(0, Qt.UserRole)
                    if t is not None:
                        checked.append(int(t))
                for i in range(item.childCount()):
                    collect(item.child(i))
            for i in range(tw.topLevelItemCount()):
                collect(tw.topLevelItem(i))
            # Bauzeit für den Kalender FRISCH berechnen (parallele Char-Aufteilung),
            # statt auf einen evtl. veralteten Merker zu vertrauen. So bekommt der
            # Kalender immer die korrekte Runplaner-Zeit -- auch wenn der Nutzer den
            # Runplaner-Tab nicht angeschaut oder die Menge zuletzt geändert hat.
            try:
                self._fill_bauplan_schedule(plan_ref.get("plan"), res["names"],
                                            type_id, qty_spin.value(),
                                            sched_hdr, sched_sub, sched_tree,
                                            bp_tbl=bp_tab_tbl, bp_warn_lbl=sched_bp_warn)
            except Exception:
                pass
            if (overwrite_id is None
                    and getattr(self, "_bd_open_plan_id", None) is not None):
                # (emm1769) eine KOPIE ist noch nicht eingekauft
                self._cl_vergessen("einkauf", am_plan=False)
            new_entry = {"id": overwrite_id if overwrite_id is not None
                                else int(_t.time() * 1000),
                          "label": label,
                          "type_id": type_id,
                          "item_name": config.plan_name_bereinigen(name),
                          "qty": qty_spin.value(), "me": me_spin.value(),
                          "te": te_spin.value(), "checked": checked,
                          # PLAN-EIGENE EINSTELLUNGEN MITSICHERN (Nutzer,
                          # Sitzung 20): "jeder neue Bauplan sollte sich nach
                          # Standardeinstellung immer gleich oeffnen - nur
                          # gespeicherte Bauplaene speichern die
                          # Einstellungen." Vorher lagen Blacklist und die
                          # zwei Invention-Haken GLOBAL: was man in einem Plan
                          # eintrug, galt beim naechsten weiter, auch ohne zu
                          # speichern.
                          "blacklist_names": list(
                              self.settings.get("bau_blacklist_names", []) or []),
                          "blacklist_gruppen": list(
                              self.settings.get("bau_blacklist_gruppen", []) or []),
                          "buy_datacores": bool(
                              self.settings.get("bau_buy_datacores", True)),
                          "buy_decryptors": bool(
                              self.settings.get("bau_buy_decryptors", True)),
                          "reprocess_on": bool(self.settings.get("bau_reprocess_on")),
                          "unrefined_on": bool(self.settings.get("bau_unrefined_on")),
                          # (emm1445) DIE EINKAUFSART GEHOERT ZUM PLAN: sonst
                          # oeffnete ein im Buy-Modus gespeicherter, nicht
                          # eingefrorener Plan wieder als Sofortkauf - mit
                          # anderer Entscheidung und anderer Einkaufsliste.
                          "kauf_modus": ("buy" if getattr(
                              self, "_bd_buy_ansicht", False) else ""),
                          # Rollen je Plan (emm426, Nutzer: "fuer jeden
                          # Bauplan die Charaktere verschieden zuweisen").
                          "rollen": self._bau_rollen_stand(),
                          "bp": getattr(self, "_bd_bp", None),
                          # Verbrauchs-Map fuer die 🔒-Reservierung (Toggle in
                          # "Meine Bauplaene"): was DIESER Plan aus dem
                          # geteilten Pool nimmt. Immer mitsichern - der
                          # Schalter selbst bleibt aus, bis der Nutzer ihn
                          # setzt ("reserve" fehlt/False).
                          "reserve_map": self._plan_reserve_map(
                              (getattr(self, "_bd_plan_ref", None) or {})
                              .get("plan")),
                          # Die Karte kennt das Selbstgebaute (build_made) -
                          # auch ohne Einfrieren; das Schloss warnt dann
                          # nicht vor einem "Plan aus alter Fassung".
                          "reserve_map_voll": True,
                          # 🔒-Flag UEBERNEHMEN statt verlieren: beim
                          # Ueberschreiben ersetzt new_entry den ganzen
                          # Eintrag - ohne diese Zeile schaltete jedes
                          # Neu-Speichern die Reservierung still aus. Und
                          # Neu-Speichern ist genau das, was Alt-Plaenen
                          # fuer die Verbrauchsliste empfohlen wird.
                          # NUR beim echten Ueberschreiben (overwrite_id) -
                          # beim "Neu anlegen" neben einem gleichnamigen
                          # Plan ist `existing` der ANDERE Plan, dessen
                          # Flag hier nichts verloren hat.
                          "reserve": bool(existing.get("reserve"))
                          if (overwrite_id is not None
                              and existing is not None) else False,
                          "seconds": int(getattr(self, "_bd_last_sched_seconds", 0) or 0),
                          # DIE ZAHL DER KARTE "Build time" (emm1092, Nutzer
                          # 28.11.2026: "Im offenen Bauplan steht 9h und in
                          # my buildplans steht 1h57min"). `seconds` ist nur
                          # die Summe der Baustufen (fuer den Kalender) -
                          # OHNE das Warten auf Copying + Invention. Die
                          # Plan-Karte zeigt deshalb DIESEN Wert, denselben
                          # wie das Fenster.
                          "bauzeit_s": int(getattr(self, "_bd_bauzeit_s", 0) or 0),
                          # EINGABEN DES RUN PLANNERS (emm1094) - daraus
                          # verteilt "Build in parallel" Charaktere und
                          # Blaupausen, ohne jeden Plan zu oeffnen.
                          "planer_eingabe": getattr(
                              self, "_bd_planer_eingabe", None),
                          # COPYING + INVENTION (emm1099) - damit "Build
                          # in parallel" die Forschungszeit mitrechnet.
                          "forschung_eingabe": getattr(
                              self, "_bd_forschung_eingabe", None),
                          # Zuteilung aus "Build in parallel" UEBERNEHMEN -
                          # Speichern ersetzt den ganzen Eintrag.
                          "bp_res": dict((existing or {}).get("bp_res") or {})
                          if overwrite_id is not None else {},
                          "parallel_s": (existing or {}).get("parallel_s")
                          if overwrite_id is not None else None,
                          "planer_fest": (existing or {}).get("planer_fest")
                          if overwrite_id is not None else None,
                          # VERSCHMOLZEN (emm1114): Merker und die alten
                          # Plaene ueberleben das Speichern.
                          "merged": bool((existing or {}).get("merged"))
                          if overwrite_id is not None else False,
                          "merge_von": (existing or {}).get("merge_von")
                          if overwrite_id is not None else None,
                          "parallel_warte_s": (existing or {}).get(
                              "parallel_warte_s")
                          if overwrite_id is not None else None,
                          "parallel_mit_forschung": bool((existing or {}).get(
                              "parallel_mit_forschung"))
                          if overwrite_id is not None else False,
                          "planer_rest": (existing or {}).get("planer_rest")
                          if overwrite_id is not None else None,
                          # Kategorie-ME/TE (Komponenten/T1-Hüllen/Fuel Blocks/Tools)
                          # mitsichern, sonst gehen individuelle Annahmen beim
                          # späteren Neu-Öffnen verloren und alles springt auf die
                          # Standardwerte zurück.
                          "me_component": comp_me_spin.value(),
                          "te_component": comp_te_spin.value(),
                          "me_t1hull": hull_me_spin.value(),
                          "te_t1hull": hull_te_spin.value(),
                          "me_fuel": fuel_me_spin.value(),
                          "te_fuel": fuel_te_spin.value(),
                          "me_tools": tools_me_spin.value(),
                          "te_tools": tools_te_spin.value(),
                          # Invention-Tab: gewählter Decryptor je Blueprint (bp_id ->
                          # Decryptor-Name), sonst geht die Wahl beim Neu-Öffnen
                          # verloren und springt zurück auf "Kein Decryptor".
                          "decryptor_map": dict(getattr(self, "_bd_decryptor_map", {})
                                                or {}),
                          # Relic-Qualitaet je T3-Ende (emm826, bp_id ->
                          # type_id der Quelle) - dasselbe Muster.
                          "relic_map": dict(getattr(self, "_bd_relic_map", {})
                                            or {}),
                          # Manuelle Versuchszahl je Item (bp_id -> (manuell an/aus,
                          # Wert)) mitsichern, sonst springt beim Neu-Öffnen alles
                          # zurück auf die automatische ≥75%-Zahl.
                          "manual_attempts": {str(k): list(v) for k, v in
                                             (getattr(self, "_bd_manual_attempts", {})
                                              or {}).items()},
                          "inv_sicherheit": self._bd_inv_confidence(),  # emm1612
                          "own_bpc": bool(getattr(self, "_bd_own_bpc", False)),
                          "own_bpc_runs": int(getattr(self, "_bd_own_bpc_runs", 0) or 0),
                          "owned_bp": getattr(self, "_bd_owned_bp", None),
                          "assignments": getattr(self, "_bd_last_assignments", None) or [],
                          "waves": getattr(self, "_bd_last_waves", None) or {},
                          "stage_times": getattr(self, "_bd_last_stage_times", None) or {},
                          "invention_char": int(getattr(self, "_bd_invention_char", 0) or 0),
                          # REGLER "Invention jobs at once" JE BLAUPAUSE (emm328,
                          # Nutzer 02.10.2026: "es soll speichern wo es war").
                          "inv_split": self._inv_split_fuer_plan(),
                          # "Own T1 BPC" je Invention-Karte (emm1457)
                          "t1_eigen": self._t1_eigen_fuer_plan(),
                          # Checkliste (emm1044): was der Nutzer angefasst hat
                          "checkliste": sorted(getattr(self, "_bd_cl", None) or ()),
                          # Auswahl der Auto-Dropdowns (emm1065)
                          "auto_wahl": dict(getattr(self, "_bd_auto_wahl", None) or {}),
                          "checkliste_hand": dict(
                              getattr(self, "_bd_cl_hand", None) or {}),
                          # Invention ein/ausrechnen ist PRO PLAN gespeichert -
                          # sonst würde ein später geänderter globaler Standard
                          # (Bau-Setup) rückwirkend alte gespeicherte Pläne
                          # verändern, was der Nutzer beim Speichern nicht sah.
                          "invention": True,     # emm385: immer an
                          # "Alles selbst bauen" + "Assets abziehen" (Checkbox-
                          # Zustand) mitsichern - sonst geht beim Neu-Öffnen
                          # jede Einstellung verloren, die der User bewusst
                          # gesetzt hat, und der Bauplan verhält sich anders
                          # als beim Speichern.
                          "force": bool(getattr(self, "_bd_force", False)),
                          "prefer_build_if_owned": bool(getattr(
                              self, "_bd_prefer_owned", False)),
                          "assets_abziehen": bool(asset_cb.isChecked()),
                          # (emm1199) Bestand als bezahlt - je Plan
                          "stock_paid": bool(self._bestand_bezahlt()),
                          # BUGFIX (bei diesem Umbau gefunden): der eingefügte
                          # Bestand wurde hier NIE mitgespeichert - nur
                          # _save_frozen_to_plan schrieb ihn, und das läuft
                          # ausschließlich beim Einfrier-Klick. Wer Bestand
                          # einfügte und den Plan speicherte, verlor die
                          # Einfügung beim nächsten Öffnen. Jetzt inkl.
                          # Zeitstempel + Dauerhaft-Häkchen + "nur eingefügte".
                          "manual_stock": {str(k): int(v) for k, v in
                                           (getattr(self, "_bd_manual_stock",
                                                    None) or {}).items()},
                          "manual_stock_ts": (
                              float(getattr(self, "_bd_manual_ts", None) or 0)
                              or None),
                          "manual_stock_perm": bool(
                              getattr(self, "_bd_manual_perm", False)),
                          "manual_stock_only": bool(
                              getattr(self, "_bd_manual_only", False)),
                          # Verkaufscharakter mitspeichern: sonst rechnet der
                          # Plan beim naechsten Oeffnen mit anderen Gebuehren
                          # und der Zielpreis stimmt nicht mehr.
                          "sell_char_id": getattr(self, "_bd_sell_char", None),
                          "sell_hub": getattr(self, "_bd_sell_hub", None),
                          "sell_hub_price": getattr(
                              self, "_bd_hub_sell_price", None),
                          **self._kauf_hub_felder(),        # emm1647
                          # emm720: Pro-Plan-Struktur-Wahl (Dropdowns in der
                          # Seitenleiste). Leer = wie der Structures-Tab.
                          "struct_override": {
                              _k: _v for _k, _v in
                              (getattr(self, "_bd_struct_override", {})
                               or {}).items() if _v},
                          # Eingefrorener Kosten-Zustand ("Alle Materialien
                          # gekauft"): Preise/Adjusted/Bestand/Kostenindizes vom
                          # Einfrier-Zeitpunkt - damit der Plan auch in Wochen
                          # noch die DAMALIGEN Einkaufskosten zeigt.
                          "frozen": (dict(getattr(self, "_bd_frozen", None) or {})
                                     or None),
                          # Frachtraum/Transportkosten pro Plan (nicht nur global
                          # "zuletzt benutzt") - jeder Bauplan hat oft ein anderes
                          # Frachtvolumen/Route, daher hier mitgespeichert statt
                          # nur in den globalen Settings.
                          "transport_m3": float(self.settings.get("bau_transport_m3", 350000) or 0),
                          "buy_surplus": int(                # emm1680
                              self.settings.get("bau_buy_surplus", 0) or 0),
                          "transport_rate": float(self.settings.get("bau_transport_rate", 0) or 0),
                          "transport_m3_end": float(       # emm1147
                              self.settings.get("bau_transport_m3_end", 0) or 0),
                          "transport_rate_end": float(     # emm1146
                              self.settings.get("bau_transport_rate_end", 0) or 0),
                          "transport_trip_cost": float(
                              self.settings.get("bau_transport_trip_cost", 0) or 0),
                          # emm961: Mindestvolumen + Pauschale des Frachtdienstes
                          "transport_min_vol": float(
                              self.settings.get("bau_transport_min_vol", 0) or 0),
                          "transport_min_flat": float(
                              self.settings.get("bau_transport_min_flat", 0) or 0),
                          # Zusatzkosten gehoeren ebenfalls zum Plan - sie waren
                          # vorher NUR global und galten dadurch fuer jeden
                          # anderen Bauplan mit.
                          "extra_cost": float(
                              self.settings.get("bau_extra_cost", 0) or 0),
                          # Runplaner-Häkchen ("Job ingame gestartet") - werden ab
                          # jetzt automatisch bei jedem Klick nachgeführt (s.
                          # _on_sched_check), hier nur der Stand beim Speichern.
                          "checked_runplan": list(getattr(self, "_bd_runplan_checked",
                                                          set()) or []),
                          # ZIELZEIT JE PLAN (emm563) - sie war global.
                          "runplan_ziel": self.runplan_ziel_aus_plan(
                              {"runplan_ziel": self._runplan_ziel_jetzt()}),
                          # Zeitstempel je Haken - Grundlage fuer die
                          # mitlaufende Reservierung (s. _sched_save_now).
                          "checked_runplan_ts": {
                              str(_k): float(_v) for _k, _v in
                              (getattr(self, "_bd_runplan_ts", None) or {}).items()
                              if _k in (getattr(self, "_bd_runplan_checked", None)
                                        or set())}}
            # MULTI-BAUPLAN (1.0.9): Enden, Quellen und ME/TE je Ende gehoeren
            # zum Eintrag - sonst waere der gespeicherte Plan ein Buendel ohne
            # Inhalt (Format: mw_multi_bauplan, Kopf).
            if type_id == industry.BUENDEL_ID:
                new_entry.update(self._multi_eintrag_felder(existing))
                # QUELLEN FREIGEBEN - auch auf DIESEM Speicherweg (Nutzer-
                # Befund 26.09.2026: die drei Einzelplaene des Buendels
                # standen weiter eingefroren mit alten Einkaeufen da).
                _frei_q, _auf_q = config.buendel_quellen_freigeben(
                    plans, new_entry.get("quellen") or [])
                if _frei_q or _auf_q:
                    self._flash_tip(_txt(
                        "{n} single plan(s) unfrozen / released \u2013 build "
                        "and buy through the multi build plan from now on."
                    ).format(n=len(set(_frei_q + _auf_q))))
            if (overwrite_id is None or overwrite_id
                    != getattr(self, "_bd_open_plan_id", None)):
                # (emm1614) neuer Eintrag oder ein ANDERER Plan wird ersetzt:
                # den Stand dieses Fensters mitgeben. Wird der offene Plan
                # ueberschrieben, traegt er ihn schon (unten uebernommen).
                for _k1614, _v1614 in (getattr(self, "_bd_kosten_stand", None)
                                       or {}).items():
                    new_entry.setdefault(_k1614, _v1614)
            _war_frost1756 = False
            if overwrite_id is not None:
                for i, p in enumerate(plans):
                    if p.get("id") == overwrite_id:
                        _war_frost1756 = bool(p.get("frozen"))
                        # WAS DAS FENSTER LAUFEND IM PLAN MERKT, UEBERLEBT
                        # DAS SPEICHERN (emm1220). GEMESSEN 03.12.2026
                        # (Schrittprotokoll, "All 4 Mainfaction Ships"):
                        # nach jedem stillen Speichern rechnete die Karte
                        # 27,7 Mrd Baukosten statt 19,5 - `fenster_stand`
                        # (der Bestand fuer die Karte, emm1159) und
                        # `own_trip_cost` (emm759) stehen nicht im neuen
                        # Eintrag, also waren beide weg, bis die naechste
                        # Neuberechnung sie wieder hineinschrieb. Ob der
                        # Stand noch zum Plan passt, prueft weiter
                        # `fenster_stand_gueltig` (Menge + Endprodukte).
                        # (emm1463) `einkauf_stand` ebenso: er ging bei
                        # jedem Speichern verloren ("Open ... once").
                        for _k1220 in ("fenster_stand", "own_trip_cost",
                                       "einkauf_stand", "auftau_fest"):
                            if _k1220 not in new_entry and _k1220 in p:
                                new_entry[_k1220] = p[_k1220]
                        if new_entry.get("frozen"):
                            new_entry.pop("auftau_fest", None)   # emm1647
                        plans[i] = new_entry
                        break
                else:
                    plans.append(new_entry)
            else:
                plans.append(new_entry)
            config.save_settings(self.settings)
            self._bd_open_plan_id = new_entry["id"]   # ab jetzt Auto-Speicherung für Häkchen
            self._bd_einkauf_sofort()     # emm1463: erst eingefroren, dann gespeichert
            # RESERVIEREN (Nutzer, Sitzung 9: er hatte zwei Plaene fuer
            # dasselbe Produkt OHNE Schloss - beide sahen das Material des
            # anderen als frei an, und mitten im Bau fehlte es). Seit emm1756
            # ohne Frage (s. `_reservierung_nach_einfrieren`).
            # GEHOERT DER PLAN SCHON ZU EINEM MULTI-BAUPLAN, wird GAR NICHT
            # gefragt (Nutzer-Frage 20.09.2026: "wie soll ich da antworten?").
            # Dort reserviert das Buendel gemeinsam; ein "Ja" hier wuerde
            # denselben Bestand ein zweites Mal blockieren - genau das, wogegen
            # die Reservierung gebaut ist. Auf der Karte ist das Schloss aus
            # demselben Grund gesperrt (Entscheid C); ohne diese Stelle haette
            # der Speicherdialog es hintenrum doch eingeschaltet.
            _multi_von9 = self._multi_gehoert_zu(plans).get(new_entry["id"]) or []
            if str(new_entry["id"]) not in self.buendel_mitglieder(
                    self.settings):
                _multi_von9 = []         # (emm1769) Buendel abgeschlossen
            if _multi_von9:
                new_entry["reserve"] = False
                self._flash_tip(_txt(
                    "No separate reservation: this plan belongs to the multi "
                    "build plan \u201e{name}\u201c and is reserved there."
                ).format(name=_multi_von9[0]))
            # NUR EINGEFRORENE PLAENE (emm315): ohne Freeze gibt es nichts
            # zu reservieren - s. mw_helpers.reservierung_fragen.
            from .mw_helpers import reservierung_fragen as _res_fragen9
            _neu_res = _res_fragen9(new_entry, _multi_von9)
            # War der ersetzte Plan schon eingefroren, hat das Einfrieren ihn
            # reserviert - ist das Schloss jetzt offen, hat ER es aufgemacht
            # und das Speichern schliesst es nicht wieder (emm1756).
            if _neu_res and not _war_frost1756:
                new_entry["reserve"] = True
                config.save_settings(self.settings)
            if hasattr(self, "_reload_saved_plans"):
                self._reload_saved_plans()
            if _nicht_fest1769:
                self._flash_tip(_txt(
                    "Saved, but NOT frozen: the plan is still loading. Press \u201eFreeze plan\u201c in a few seconds."),
                    ms=self.FLASH_LESEN_MS)
                return True
            self._flash_tip(
                _txt("Build plan \u201e{name}\u201c saved \u2713").format(name=label)
                + (" \u00b7 " + _txt("material reserved")
                   if new_entry.get("reserve") else ""))
            return True
        save_btn.clicked.connect(_save_plan)
        self._bd_plan_still_speichern = lambda: _save_plan(still=True)
        # In die obere Leiste, direkt hinter "Neu berechnen". Der Knopf wird
        # WEITER UNTEN im Code gebaut als die Leiste - deshalb hier per
        # insertWidget an die feste Position statt per addWidget ans Ende.
        ctrl.insertWidget(ctrl.indexOf(recalc) + 1, save_btn)
        # "Schliessen" ENTFAELLT (Nutzer: "wir koennen das Fenster ja normal
        # ueber das rote X schliessen"). Ein zweiter Schliessen-Weg direkt
        # neben den Arbeitsknoepfen war nur eine Gelegenheit, versehentlich
        # das Fenster zuzumachen.
        r2.addStretch()      # schiebt alles Folgende nach rechts
        v.addLayout(r2)
        hint = QLabel(_txt("\u201eBuild cost/unit\u201c above accounts for batch rounding/"
                           "surplus for your quantity \u2013 small quantities cost more per "
                           "unit, large ones less. The tree shows the recipe structure. "
                           "Blue = build, grey = buy; right-click \u2192 in-game market."))
        hint.setObjectName("Muted"); hint.setWordWrap(True)
        # Dauerhafter Erklaertext am Fensterboden -> in die Tooltips, wo er
        # hingehoert (Nutzer-Linie "mehr per Mouseover").
        hint.setParent(dlg)
        hint.setVisible(False)
        st_cost.setToolTip(
            (st_cost.toolTip() + "\n\n" if st_cost.toolTip() else "")
            + _txt("Accounts for batch rounding and surplus for your quantity "
                   "\u2013 small quantities cost more per unit, large ones less."))
        # NUR AUF DER KOPFZEILE (Nutzer 27.09.2026: "wenn ich mit der Maus
        # herumfahre, kommt ab und zu so ein random Infotext" - er hing an
        # der GANZEN Baumflaeche, auch an leeren Stellen; "Variante 1").
        tw.header().setToolTip(_txt("Blue = will be built, grey = will be bought. "
                                    "Right-click \u2192 in-game market."))
        # MAUSRAD NUR ZUM SCROLLEN (Nutzer 27.09.2026: "scrollt das Dropdown
        # und nicht die rechte Sidebar - Dropdown bitte nur klickbar";
        # "dasselbe in den Invention-Settings, 75 % laesst sich scrollen"):
        # im ganzen Bauplan-Fenster aendern Dropdowns, Zahlenfelder und
        # Regler ihren Wert nie per Rad - auch spaeter entstehende.
        combos_ohne_mausrad(dlg)
        self._persist_window(dlg, "bauplan",
                             {"tree": tw.header(), "order": bo_tree.header(),
                              "sched": sched_tree.header()})
        # WICHTIG danach: `_persist_window` stellt den GESPEICHERTEN
        # Header-Zustand wieder her - und der enthaelt auch die
        # Spalten-Sichtbarkeit. Ein frueher gespeicherter Stand holte die
        # ausgeblendeten Spalten "ISK/Stk" und "Kosten" zurueck (Nutzer sah
        # sie weiterhin). Deshalb hier ERNEUT verstecken, nach dem Restore.
        tw.setColumnHidden(3, True)
        tw.setColumnHidden(4, True)
        # (emm1694) die letzte sichtbare Spalte fuellt die Liste aus - sonst
        # hoert der Tabellenkopf in der breiteren Mitte auf halbem Weg auf.
        tw.header().setStretchLastSection(True)
        # RUNPLANER OHNE "STAGE" UND "SURPLUS" (emm1067, Nutzer 27.11.2026
        # auf die Erklaerung der zwei Spalten: "beides unnoetig weg damit").
        # AUSGEBLENDET, nicht ausgebaut: die Zellen werden weiter gefuellt
        # (Anzeige-Text, keine Rechnung) - viele Stellen und Pruefungen
        # lesen sie. Ebenfalls NACH dem Restore, sonst holt ein alter
        # gespeicherter Kopf-Zustand sie zurueck.
        for _c1067 in (4, 5):
            sched_tree.setColumnHidden(_c1067, True)
        self._bd_sched_baum = sched_tree            # b-Suite
        dlg.finished.connect(lambda *_: setattr(self, "_char_roles_on_change", None))
        # (emm1694) ZUM SCHLUSS WIRD UMGEHAENGT: oben lesen, links arbeiten,
        # rechts bedienen (s. bauplan_seite.py). Alles darueber baut und
        # rechnet wie bisher.
        from .bauplan_seite import BauplanSeite as _Seite1694
        dlg._seite1694 = self._bd_seite = _Seite1694(self, dlg, {
            "v": v, "body": body, "tabs": _tabs, "ctrl": ctrl,
            "endp_card": endp_card, "hdr_w": hdr_w,
            "titel": name if _ist_buendel else _txt("Build plan"),
            "titel_transport": _txt("Transport"),
            "titel_enden": (_txt("End products of this bundle")
                            if _ist_buendel
                            else _txt("End product of this plan")),
            "tip_kosten": _txt("Click: what one unit of each end product costs you"),
            "tip_gewinn": _txt("Click: what one unit of each end product earns you"),
            "buendel": _ist_buendel,
            "held": None if _ist_buendel else st_title,
            "karten": (st_cost, st_profit, st_marge, st_zeit),
            "transport": st_transport, "fracht_felder": _fr_w,
            "details": st_details_panel,
            "reset": recalc, "tools": tools_btn, "ct": ct_btn,
            "lauf": sched_split_w, "hubs": mat_tab_w,
            "stil_neben": _secondary_btn_css,
            # (Reiter, Seite, ihr Rollbereich oder None, Layout der Karten)
            "seiten": (
                (struct_w, _rightcol_scroll, _rightcol_scroll, _rcv),
                (inv_tab_w, _inv_side, None, _inv_side_v),
                (bp_tab_w, bp_tab_side_w, bp_tab_side_scroll,
                 bp_tab_side_inner_v),
                (mat_tab_w, pp_side, None, pp_side_v),
                (sched_split_w, sched_side_w, sched_side_scroll,
                 sched_side_inner_v))})
        self._sched_seite_breite()
        self._show_tool_window(dlg)
