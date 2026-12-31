"""Multi-Bauplan (1.0.9) - mehrere Endprodukte ZUSAMMEN planen.

WARUM (Nutzer, Sitzung 23): "wenn wir Bauplaene zusammen nehmen, dass wir
overall etwas guenstiger kommen, weil wir Ueberschuss mitnehmen koennen und
auch evt. die Entscheidung auf Compressed Ore und so haeufiger faellt". Und:
"am Ende moechte ich den Einzelproduktionspreis sehen von jedem Endprodukt".

WIE (Weg 1 aus CLAUDE.md): das Buendel ist ein Pseudo-Endprodukt
(industry.BUENDEL_ID) mit dem Rezept "1 Buendel = 20 A + 10 B + ...". Der
normale Bauplan-Dialog rechnet damit wie mit jedem Item - Einkaufsliste,
Runplaner, Materialien, alles laeuft ueber die Rezept-Kopie
(industry.buendel_rezepte). Dieses Modul liefert den gespeicherten
Multi-Plan, die Wege, ein Ende DAZUZUNEHMEN (Rechtsklick "Add to multi build
plan >", Knopf "+ Add end product") oder HERAUSZUNEHMEN (x je Ende), und die
Karte "Endprodukte" im Bauplan-Dialog.

EIN BAUPLAN IST EIN BUENDEL MIT N ENDEN (Nutzer-Entscheid 26.09.2026): der
fruehere eigene "Multi Buildplaner"-Dialog (Einzelplaene ankreuzen, Vorschau
einzeln vs. gebuendelt, Bearbeiten-Dialog) ist AUSGEBAUT (Aufraeumen
26.09.2026, emm222). Ein Buendel entsteht aus jedem Bauplan, indem man ein
weiteres Endprodukt anhaengt; der Vergleich "alone vs. in bundle" steht in
der Karte "Endprodukte".

ENTSCHEIDE DES NUTZERS (A/B/C, CLAUDE.md "1.0.9 - Multi Buildplaner"):
  A  Der Multi-Plan uebernimmt die Einzelplaene SO, WIE SIE GESPEICHERT SIND
     (ME/TE des Endprodukts, Decryptoren, Versuchszahlen, Invention,
     Blacklist). Aendert sich ein Einzelplan spaeter, folgt der Multi-Plan
     NICHT still - beim Oeffnen kommt der Hinweis "Plan X geaendert -
     neu uebernehmen?" (_open_multi_saved_plan).
  B  Nur gleiche Struktur: erfuellt sich von selbst - die Strukturen stehen
     GLOBAL im Bau-Setup (bau_structures), nicht je Plan. Jeder Plan baut an
     denselben Strukturen; das Buendel auch.
  C  Einzelplaene, die in einem Multi-Plan stecken, werden markiert (Karte
     in "Meine Bauplaene") - Schritt 5, noch offen.

GESPEICHERTER MULTI-PLAN (bau_saved_plans-Eintrag):
  {"type_id": industry.BUENDEL_ID, "qty": 1, "multi": True,
   "enden": [[tid, stueck], ...], "quellen": [plan_id, ...],
   "me_je_ende": {"tid": me}, "te_je_ende": {"tid": te},
   "own_bpc_je_ende": {"tid": bool}, "own_bpc_runs_je_ende": {"tid": runs},
   "quellen_stand": {"plan_id": [qty, me, te, own_bpc, own_bpc_runs]},
   "mengen_je_quelle": {"plan_id": stueck},
   ... plus die ueblichen Felder eines Bauplans (label, item_name, checked, ...)}

`quellen`, `quellen_stand` und `mengen_je_quelle` stammen aus der Zeit des
Multi-Buildplaner-Dialogs (Buendel aus Einzelplaenen). Neue Buendel (Ende
angehaengt) haben `quellen = []`; alte behalten ihre Quellen, damit
_open_multi_saved_plan weiter fragen kann, wenn sich ein Quellplan
geaendert hat (Entscheid A), und die Mitglieder-Sperre (Entscheid C) gilt.
"""
from PySide6.QtCore import Qt, QSize, QTimer
from PySide6.QtGui import QColor, QIcon
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel,
                               QMessageBox, QPushButton, QSpinBox,
                               QTableWidget, QTableWidgetItem, QVBoxLayout,
                               QHeaderView, QWidget)

from .. import config, esi, industry
from ..sprache import t
from . import icons, theme
from .mw_basis import NumericItem, isk, stil_von as _stil1844
from .mw_helpers import eigene_kopie_lage, ist_platzhalter_name, snapshot_ohne_ende


class HoehenGriff(QFrame):
    """Schmaler Streifen unter einer Tabelle: mit der Maus nach unten oder
    oben ziehen = mehr oder weniger Zeilen zeigen (emm991, Nutzer 22.11.2026:
    "unten an der karte die moeglichkeit laenger zu ziehen mit der Maus damit
    man eben nicht unbedingt scrollen muesste"). Der Griff rechnet NICHTS -
    er meldet nur: `start()` -> Ausgangshoehe, `ziehen(px)` waehrend der
    Bewegung, `fertig()` beim Loslassen, `zurueck()` beim Doppelklick."""

    def __init__(self, start, ziehen, fertig, zurueck):
        super().__init__()
        self._start, self._ziehen = start, ziehen
        self._fertig, self._zurueck = fertig, zurueck
        self._y0 = None
        self._h0 = 0
        self.setFixedHeight(9)
        self.setCursor(Qt.SizeVerCursor)
        self.setStyleSheet(
            f"QFrame{{background:{theme.PANEL2}; border:1px solid {theme.BORDER}; "
            f"border-radius:{theme.RAD_KLEIN};}}"
            f"QFrame:hover{{background:{theme.CYAN}; border:1px solid {theme.CYAN};}}")

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._y0 = e.globalPosition().y()
            self._h0 = int(self._start())

    def mouseMoveEvent(self, e):
        if self._y0 is not None:
            self._ziehen(self._h0 + int(e.globalPosition().y() - self._y0))

    def mouseReleaseEvent(self, e):
        if self._y0 is not None:
            self._y0 = None
            self._fertig()

    def mouseDoubleClickEvent(self, e):
        self._y0 = None
        self._zurueck()


class MultiBauplan:
    # Ziel "der gerade OFFENE, noch nicht gespeicherte Bauplan" im Untermenue
    # "Add to multi build plan" (Nutzer 29.09.2026). Keine Plan-ID - ein
    # ungespeicherter Plan hat keine.
    OFFENER_PLAN = "__offener_plan__"

    """Mixin fuer MainWindow - alles rund um den Multi-Bauplan (Buendel)."""

    # ------------------------------------------------------------ Daten
    @staticmethod
    def _multi_ist_plan(p):
        """Ist dieser gespeicherte Eintrag ein Multi-Plan?"""
        try:
            return int((p or {}).get("type_id", 0) or 0) == industry.BUENDEL_ID
        except (TypeError, ValueError):
            return False

    @staticmethod
    def _multi_ist_eingefroren(p):
        """Ist dieser Plan eingefroren? (Material gekauft, Plan festgenagelt)"""
        return bool((p or {}).get("frozen"))

    @staticmethod
    def _multi_gehoert_zu(plans):
        """{plan_id: [Multi-Plan-Name, ...]} - welcher Einzelplan steckt in
        welchem Multi-Bauplan? (Entscheid C, Schritt 5)

        ABGELEITET, NICHT GESPEICHERT: die Quellen stehen im Multi-Plan
        (`quellen`). Ein Merker auf dem Einzelplan waere eine ZWEITE
        Wahrheit - loescht man den Multi-Plan, bliebe die Markierung
        haengen und wuerde einen Plan sperren, der zu nichts mehr gehoert
        (Arbeitsregel 9)."""
        aus = {}
        for p in plans or []:
            try:
                if int(p.get("type_id", 0) or 0) != industry.BUENDEL_ID:
                    continue
            except (TypeError, ValueError):
                continue
            name = str(p.get("label") or "")
            for qid in (p.get("quellen") or []):
                aus.setdefault(qid, [])
                if name not in aus[qid]:
                    aus[qid].append(name)
        return aus

    @classmethod
    def _plan_gruppen(cls, plans, in_multi=None):
        """ORDNERSTRUKTUR fuer "Meine Bauplaene" (Nutzer 20.09.2026: "waere
        gut wenn die 2 Bauplaene in den Multibauplan untergeordnet werden, so
        dass man die ausklappen kann").

        Liefert ({multi_id: [Einzelplan, ...]}, {ids aller Kinder}). Ein
        Einzelplan haengt unter dem ERSTEN Multi-Plan, der ihn als Quelle
        nennt - steckt er (theoretisch) in zweien, waere er sonst zweimal auf
        der Seite. Alles ABGELEITET aus `quellen`, wie die Markierung selbst:
        kein Merker am Einzelplan, der nach dem Loeschen des Buendels haengen
        bliebe."""
        in_multi = in_multi if in_multi is not None else cls._multi_gehoert_zu(plans)
        kinder, kind_ids = {}, set()
        for p in plans or []:
            pid = p.get("id")
            if pid is None or not (in_multi.get(pid) or []):
                continue
            eltern = next((m for m in plans
                           if cls._multi_ist_plan(m)
                           and pid in (m.get("quellen") or [])), None)
            if eltern is None or eltern.get("id") == pid:
                continue
            kinder.setdefault(eltern["id"], []).append(p)
            kind_ids.add(pid)
        return kinder, kind_ids

    def _plan_gruppe_offen(self, pid):
        """Ist dieser Multi-Bauplan aufgeklappt? Standard: OFFEN (Nutzer
        26.09.2026: "Multiplans standard ausgeklappt, es sei denn man
        schliesst das Dropdown") - gemerkt wird, was ZUGEKLAPPT wurde.
        Ersetzt den Entscheid vom 20.09.2026 (Standard zu)."""
        try:
            return int(pid) not in {int(x) for x in
                                    (self.settings.get("bau_multi_zu") or [])}
        except (TypeError, ValueError):
            return True

    def _plan_gruppe_toggle(self, pid, offen):
        """Auf-/Zuklappen und den Zustand merken (ueberlebt den Neustart)."""
        box = (getattr(self, "_plan_gruppe_box", None) or {}).get(pid)
        if box is not None:
            box.setVisible(bool(offen))
        btn = (getattr(self, "_plan_multi_pfeil", None) or {}).get(pid)
        if btn is not None:
            icons.klapp_setzen(btn, offen)
        try:
            aus = [int(x) for x in (self.settings.get("bau_multi_zu") or [])]
        except (TypeError, ValueError):
            aus = []
        aus = [x for x in aus if x != int(pid)]
        if not offen:
            aus.append(int(pid))
        self.settings["bau_multi_zu"] = aus
        config.save_settings(self.settings)

    @staticmethod
    def _multi_quellen_stand(p):
        """Was vom Einzelplan in den Multi-Plan einfliesst - als Vergleichs-
        stand fuer den Hinweis "Plan geaendert" (Entscheid A).

        "Eigene BPC" gehoert dazu (Schritt 4): eine eigene erforschte Kopie
        (ME 10) statt der Invention-ME (2 %) aendert den Materialbedarf
        spuerbar - schaltet der Nutzer das im Einzelplan um, muss der
        Multi-Plan fragen, statt still mit der alten Annahme zu rechnen."""
        return [int(p.get("qty", 0) or 0), int(p.get("me", 0) or 0),
                int(p.get("te", 0) or 0), bool(p.get("own_bpc", False)),
                int(p.get("own_bpc_runs", 0) or 0)]

    def _multi_plan_aus_quellen(self, quellen, mengen=None, label=None):
        """Baut den Multi-Plan-Eintrag aus Einzelplaenen.

        quellen: Liste der Einzelplan-Eintraege; mengen: {plan_id: stueck}
        (fehlt -> die Menge des Einzelplans). Doppelte Endprodukte werden
        addiert (zwei Viator-Plaene = ein Ende mit der Summe; ME/TE nimmt
        den ersten). Liefert das dict OHNE id (die vergibt der Speicherer).
        """
        enden = {}
        mengen_je = {}
        me_je, te_je = {}, {}
        obpc_je, obpc_runs_je = {}, {}
        dec, man = {}, {}
        rel = {}      # Relic-Wahl je T3-Ende (emm826), wie dec
        bl_n, bl_g = [], []
        inv = False
        stand = {}
        for p in quellen:
            tid = int(p["type_id"])
            q = int((mengen or {}).get(p["id"], p.get("qty", 0)) or 0)
            if q <= 0:
                continue
            enden[tid] = enden.get(tid, 0) + q
            mengen_je[str(p["id"])] = q
            if tid not in me_je:
                me_je[tid] = int(p.get("me", 0) or 0)
                te_je[tid] = int(p.get("te", 0) or 0)
                # SCHRITT 4: "Eigene BPC" ist eine Aussage ueber DIESES
                # Endprodukt (eigene erforschte Kopie statt Invention) und
                # gehoert deshalb je Ende in den Multi-Plan - frueher war es
                # EIN Schalter fuer den ganzen Dialog.
                obpc_je[tid] = bool(p.get("own_bpc", False))
                obpc_runs_je[tid] = int(p.get("own_bpc_runs", 0) or 0)
            for k, v in (p.get("decryptor_map") or {}).items():
                dec.setdefault(str(k), v)
            # Relic-Wahl der Einzelplaene mitnehmen (emm826): T1+T2+T3
            # gemischt muss je Ende mit der dort getroffenen Wahl rechnen.
            for k, v in (p.get("relic_map") or {}).items():
                rel.setdefault(str(k), v)
            for k, v in (p.get("manual_attempts") or {}).items():
                man.setdefault(str(k), list(v))
            for n in (p.get("blacklist_names") or []):
                if n not in bl_n:
                    bl_n.append(n)
            for g in (p.get("blacklist_gruppen") or []):
                if g not in bl_g:
                    bl_g.append(g)
            inv = inv or bool(p.get("invention", False))
            stand[str(p["id"])] = self._multi_quellen_stand(p)
        if not enden:
            return None
        if not label:
            label = self._multi_standard_name(quellen)
        return {"label": label, "type_id": industry.BUENDEL_ID,
                "item_name": label, "qty": 1, "multi": True,
                # (emm1447) Einkaufsart wie beim Zusammenlegen: Buy nur,
                # wenn ALLE Quellen Buy sind.
                "kauf_modus": ("buy" if quellen and all(
                    str(p.get("kauf_modus") or "") == "buy"
                    for p in quellen) else ""),
                "enden": [[tid, q] for tid, q in sorted(enden.items())],
                "quellen": [p["id"] for p in quellen],
                "quellen_stand": stand,
                "mengen_je_quelle": mengen_je,
                "me_je_ende": {str(k): v for k, v in me_je.items()},
                "te_je_ende": {str(k): v for k, v in te_je.items()},
                "own_bpc_je_ende": {str(k): bool(v) for k, v in obpc_je.items()},
                "own_bpc_runs_je_ende": {str(k): int(v)
                                         for k, v in obpc_runs_je.items()},
                "me": 0, "te": 0, "checked": [],
                "decryptor_map": dec, "relic_map": rel, "manual_attempts": man,
                # (emm1612) EIN Wert fuer das ganze Buendel: der hoechste
                "inv_sicherheit": industry.inv_sicherheit_aus(*quellen),
                "blacklist_names": bl_n, "blacklist_gruppen": bl_g,
                "invention": inv}

    @staticmethod
    def _multi_standard_name(quellen):
        """"Multi: Viator + Ishtar" - aus den Item-Namen der Einzelplaene."""
        namen = []
        for p in quellen:
            n = str(p.get("item_name") or p.get("label") or "").strip()
            if n and n not in namen:
                namen.append(n)
        kurz = " + ".join(namen[:3]) + (" + …" if len(namen) > 3 else "")
        return t("Multi: {names}").format(names=kurz)

    @classmethod
    def _frozen_verkaufs_pm(cls, pm_live, frozen_prices, type_id, enden):
        """Preistabelle eines EINGEFRORENEN Plans: Einkauf fest, Verkauf
        live - in EINER Stelle (emm761).

        Nutzer 29.10.2026 ("der zieht immernoch einen komischen ghost
        betrag ab", T1 Battlecruisers: Fenster 626'160'550, Karte
        428'222'820): beim BUENDEL wurde der "live" gehaltene Verkauf
        NACH dem Ersetzen der Preistabelle neu summiert - also aus den
        EINGEFRORENEN Preisen vom Einfrier-Tag. GEMESSEN an seiner
        settings.json: die Summe der Einfrier-Preise ueber die 16 Enden
        traf das Fenster-Brutto AUF DEN ISK (12'107'620'000), waehrend
        die Karte live 11'900'571'938 rechnete - das Fenster lag 197,9M
        drueber, obwohl der Knopf "profit live" verspricht. Der
        EINZELPLAN hatte den Fehler nie (sein Live-Preis wurde VOR dem
        Ersetzen festgehalten).

        Regeln: Material-EINKAUF aus den Einfrier-Preisen; jedes ENDE
        bekommt seinen LIVE-Preis (Rueckfall: Einfrier-Preis, wenn live
        gerade keine Order da ist - dieselbe Vorsicht, die der
        Einzelplan immer hatte); der Buendel-Gesamtverkauf ist die Summe
        ueber DIESE Tabelle, damit Kopfzeile und Enden-Tabelle dieselbe
        Zahl sagen. RANDFALL, BEWUSST: ist ein Ende zugleich Material
        eines anderen Endes, rechnet auch dessen Einkauf live - exakt
        das Verhalten, das der Einzelplan fuer sein Endprodukt hat.
        """
        out = {int(k): v for k, v in (frozen_prices or {}).items()}
        _live = pm_live or {}
        gesamt = _live.get(type_id)
        if enden:
            for _t, _q in enden:
                _p = _live.get(int(_t))
                if _p and _p > 0:
                    out[int(_t)] = float(_p)
            gesamt = cls._multi_buendel_verkauf(out, enden)
        if gesamt and gesamt > 0:
            out[type_id] = gesamt
        return out

    @staticmethod
    def _multi_buendel_verkauf(pm, enden):
        """Verkaufswert EINES Buendels = Summe Preis x Menge ueber die Enden.
        Ein Ende ohne Preis zaehlt 0 (sichtbar in der Enden-Karte)."""
        s = 0.0
        for tid, q in enden or []:
            p = pm.get(int(tid))
            if p and p > 0:
                s += float(p) * int(q)
        return s

    def _multi_opts_je_ende(self, opts, recipes):
        """SCHRITT 4: "Eigene BPC" je Endprodukt in die opts uebersetzen.

        WARUM ES DAS BRAUCHT (Nutzer, 19.09.2026: "aber jeder Plan hat doch
        seine eigene ME/TE wenn sie T2 sind"): eine erfundene BPC hat eine
        FESTE ME (2 % + Decryptor), eine eigene erforschte Kopie dagegen bis
        zu 10 %. Der Dialog hatte dafuer EINEN Schalter ("Eigene BPC") und
        EIN ME-Feld - fuer EIN Endprodukt. Im Buendel zeigt `type_id` auf das
        Buendel, der Schalter landete auf dessen Pseudo-Blaupause (-2) und
        verpuffte: JEDES Ende rechnete mit der Invention-Annahme, auch das
        mit der eigenen ME-10-Kopie. Das ist kein Schoenheitsfehler - der
        Materialbedarf lag damit daneben.

        DIE RECHNUNG KANN DAS LAENGST: `inv_manual_override` ist je
        BLAUPAUSE (bp_id), `me_map`/`me_map_reaction` je ITEM. Es fehlte nur
        die Uebersetzung. `_invention_me_pct` gibt fuer ein Ende mit
        Override None zurueck -> `_me_of` nimmt die me_map, die
        `_bau_me_maps` aus `_bd_me_je_ende` gefuellt hat.

        Ohne Buendel passiert hier NICHTS (leere Mengen) - der Einzelplan
        behaelt sein bisheriges Verhalten unveraendert."""
        enden = self._bd_enden(industry.BUENDEL_ID, recipes) \
            if getattr(self, "_bd_buendel_enden", None) else set()
        if not enden:
            return opts
        obpc = getattr(self, "_bd_own_bpc_je_ende", None) or {}
        p2b = getattr(recipes, "product_to_bp", None) or {}
        ov = dict(opts.get("inv_manual_override") or {})
        for tid in enden:
            bp = p2b.get(int(tid))
            if not bp:
                continue
            if obpc.get(int(tid)):
                ov[bp[0]] = True
            else:
                # AUSDRUECKLICH WIEDER WEG, nicht nur "nicht setzen": der
                # Nutzer kann den Haken im offenen Plan auch ZURUECK-
                # nehmen, und `_bd_opts` ueberlebt den rebuild.
                ov.pop(bp[0], None)
        opts["inv_manual_override"] = ov
        # INVENTION IST IM BUENDEL IMMER AN, sobald ein Ende erfindbar ist
        # (Nutzer 26.09.2026: "Decryptorwahl ueberschreibt immer haendisch
        # eingegebene ME/TE, es sei denn man waehlt eigene BPC"). Der globale
        # Schalter "Include invention" gehoert zum Einzelplan; ein Buendel,
        # das aus einem Plan mit Schalter AUS entstand, rechnete seine
        # T2-Enden sonst mit getippter ME und ohne Datacores - und der
        # Invention-Tab fehlte (sein Screenshot: Sacrilege + Prowler, ME/TE
        # frei tippbar, kein Tab). "Eigene BPC" je Ende bleibt der einzige
        # Weg, die Invention fuer EIN Ende auszuschalten (Override oben).
        if self._multi_enden_erfindbar(recipes, enden):
            opts["invention"] = True
        self._multi_kauf_opts(opts, recipes, enden)
        return opts

    def _multi_kauf_opts(self, opts, recipes, enden,
                         billig=None, faction=None):
        """Die zwei Kauf-Schalter des Buendels in die opts uebersetzen
        (emm951) - die EINE Stelle dafuer: Oeffnen, Umschalten im Fenster und
        die Karten-Schaetzung (die gibt `billig`/`faction` aus dem
        gespeicherten Plan vor). AUS heisst: Schluessel WEG, nicht False -
        `_bd_opts` ueberlebt den rebuild, und ein Plan ohne Schalter soll
        exakt die opts von vor emm951 tragen."""
        if billig is None:
            billig = bool(getattr(self, "_bd_enden_kauf_billig", False))
        if faction is None:
            faction = bool(getattr(self, "_bd_enden_kauf_faction", False))
        if billig:
            opts["enden_kauf_billig"] = True
        else:
            opts.pop("enden_kauf_billig", None)
        kauf = set()
        if faction:
            p2b = getattr(recipes, "product_to_bp", None) or {}
            kauf = {int(x) for x in enden
                    if int(x) in p2b and self._ms_faction(int(x))}
        if kauf:
            opts["kauf_enden"] = sorted(kauf)
        else:
            opts.pop("kauf_enden", None)
        return opts

    @staticmethod
    def _multi_enden_erfindbar(recipes, enden):
        """{tid} der Enden, die ueber Invention entstehen (T2/T3): ihre
        Blaupause steht in invention_for_bpc. Leer bei T1/Reaktionen."""
        p2b = getattr(recipes, "product_to_bp", None) or {}
        inv = getattr(recipes, "invention_for_bpc", None) or {}
        aus = set()
        for tid in enden or ():
            try:
                bp = p2b.get(int(tid))
            except (TypeError, ValueError):
                continue
            if bp and bp[0] in inv:
                aus.add(int(tid))
        return aus

    def _multi_me_te_auffrischen(self, opts=None):
        """ME/TE je Ende in die opts nachziehen, wenn die Karte sie aendert.

        WARUM NOETIG: `me_map` und `te_by_tid` entstehen NUR im Rechenlauf
        beim Oeffnen (`open_build_detail`), nicht in `rebuild()`. Der
        Einzelplan kennt dasselbe Problem und loest es genauso - sein
        `_on_me_te_finished` schreibt den neuen Wert direkt in
        `opts["me_map"][type_id]` zurueck. Ohne das hier blieb die im
        Buendel eingetippte ME wirkungslos, bis man den Plan neu oeffnet
        (in der b-Suite GEMESSEN: B rechnete mit 1'000 statt 900 Stueck).

        KEINE ZWEITE FORMEL: die Rig-/EC-Anteile stehen schon in
        `rig_me_map`/`ec_me_map` (aus `_bau_me_maps`), und die Verrechnung
        macht `industry.me_invented_pct` - dieselbe drei-Faktoren-Formel,
        die auch `_bau_me_maps` benutzt. Die TE laeuft ueber genau die zwei
        Aufrufe des Rechenlaufs (`_bau_struct_fuer_item` +
        `_bau_category_te_factor`), damit dort keine dritte Ableitung
        entsteht (Arbeitsregel 9)."""
        opts = self._bd_opts if opts is None else opts
        if opts is None:
            return
        recipes = getattr(self, "_bd_recipes", None)
        enden = self._bd_enden(industry.BUENDEL_ID, recipes) \
            if getattr(self, "_bd_buendel_enden", None) else set()
        if not enden:
            return
        me_je = getattr(self, "_bd_me_je_ende", None) or {}
        rig = opts.get("rig_me_map") or {}
        ec = opts.get("ec_me_map") or {}
        mm = dict(opts.get("me_map") or {})
        for tid in enden:
            basis = me_je.get(int(tid))
            if basis is None:
                continue
            mm[int(tid)] = industry.me_invented_pct(
                basis, rig.get(int(tid), 0) or 0, ec.get(int(tid), 0) or 0)
        opts["me_map"] = mm
        _tb = dict(opts.get("te_by_tid") or {})
        if _tb:
            try:
                _sm = industry.reaction_stage_map(recipes) if recipes else {}
            except Exception:
                _sm = {}
            _rp = getattr(recipes, "reaction_products", None) or set()
            _gr = getattr(self, "_bd_groups", None) or {}
            for tid in enden:
                _s = self._bau_struct_fuer_item(int(tid), _rp, _sm,
                                                industry.BUENDEL_ID)
                _tb[int(tid)] = self._bau_category_te_factor(
                    int(tid), _gr, _rp, industry.BUENDEL_ID,
                    mfg_struct=_s, react_struct=_s, recipes=recipes, opts=opts)
            opts["te_by_tid"] = _tb

    def _multi_bp_je_ende(self, plan=None):
        """SCHRITT 4b: Blaupausen-Lage JE ENDPRODUKT -
        {tid: {"copies", "runs", "bpo"}}.

        WAS VORHER FEHLTE: `_bd_bp["end"]` haelt EINEN Satz Zahlen fuer die
        Stufe "Endprodukt" - Kopien, Runs je Kopie, BPO ja/nein. Beim
        Einzelplan ist das genau richtig, beim Buendel beschreibt es
        mehrere verschiedene Produkte mit EINER Zahl. Der Runplaner nahm
        sie dann fuer JEDES Ende: eine 10er-Kopie von A wurde auch B
        unterstellt, und die Kopienzahl von A deckelte B mit.

        DIESELBEN ZWEI RECHNUNGEN wie beim Einzelplan, nur je Ende:
          * "Eigene BPC": `mw_helpers.eigene_kopie_lage` - getippte
            "Runs/BPC", sonst die kleinste eigene Kopie aus dem
            Blaupausen-Cache, sonst KEIN Eintrag (Nutzer-Befund 51 Tage,
            21.09.2026 - die alte Annahme "alle Runs sind EINE Kopie"
            zwang den ganzen Plan auf einen einzigen Slot);
          * erfunden: Runs je BPC aus `invention_outcome` mit dem Decryptor
            DIESER Blaupause (`industry.decryptor_fuer_bp` - dieselbe
            Quelle, aus der auch die ME kommt), Kopien = ceil(Runs / Runs);
          * sonst (T1/BPO): kein Eintrag, also unbegrenzt wie bisher.

        `plan` liefert die tatsaechlichen Runs je Ende (`build_runs`);
        fehlt er, wird der offene Plan genommen."""
        rec = getattr(self, "_bd_recipes", None)
        enden = self._bd_enden(industry.BUENDEL_ID, rec) \
            if getattr(self, "_bd_buendel_enden", None) else set()
        if not enden or rec is None:
            return {}
        if plan is None:
            plan = (getattr(self, "_bd_plan_ref", None) or {}).get("plan") or {}
        runs_von = (plan or {}).get("build_runs") or {}
        opts = getattr(self, "_bd_opts", None) or {}
        obpc = getattr(self, "_bd_own_bpc_je_ende", None) or {}
        obpc_runs = getattr(self, "_bd_own_bpc_runs_je_ende", None) or {}
        p2b = getattr(rec, "product_to_bp", None) or {}
        inv_map = getattr(rec, "invention_for_bpc", None) or {}
        # DER BLAUPAUSEN-CACHE WEISS ES SCHON (Befund 21.09.2026): aus ihm
        # holt sich `_resolve_per_item_runs_cap` laengst den Runs-Deckel und
        # `_resolve_per_item_bp_cap` die Stueckzahl. Dieselbe Quelle hier,
        # statt danebenzuraten - sonst stehen zwei Ableitungen derselben
        # Tatsache im Code (Regel 9) und die geratene gewinnt.
        _cache = getattr(self, "_bd_owned_bp_cache", None) or []
        _esi_runs = self._bpc_runs_by_tid(_cache, runs_von, p2b) if _cache else {}
        _esi_kop = self._bp_copies_by_tid(_cache, runs_von, p2b) if _cache else {}
        # Welche Enden kennt der Cache? Dort sperrt die Karte "Runs/BPC"
        # (die echte Kopiengroesse gilt, eigene_kopie_lage).
        self._bd_multi_esi_runs = {int(k): int(v) for k, v in _esi_runs.items()}
        aus = {}
        for tid in sorted(enden):
            tid = int(tid)
            bp = p2b.get(tid)
            if not bp:
                continue
            noetig = max(1, int(runs_von.get(tid, 0) or 0))
            if obpc.get(tid):
                _lage = eigene_kopie_lage(noetig, obpc_runs.get(tid),
                                          _esi_runs.get(tid), _esi_kop.get(tid))
                if _lage is None:
                    # "EIGENE BPC" OHNE BEKANNTE GROESSE (Nutzer 26.09.2026,
                    # Einherji II: "da wird angezeigt, ich haette unendlich
                    # T2 Copys? das geht nicht"): das Feld "Runs/BPC" zeigt
                    # in dem Fall seine 1 - dann gilt auch die 1, und sie
                    # wird gespeichert, damit Feld und Rechnung dieselbe
                    # Zahl tragen. Vorher hiess "unbekannt" hier
                    # "unbegrenzt" - fuer eine KOPIE ist das nie wahr.
                    self._bd_own_bpc_runs_je_ende = dict(obpc_runs)
                    self._bd_own_bpc_runs_je_ende[tid] = 1
                    obpc_runs = self._bd_own_bpc_runs_je_ende
                    _lage = eigene_kopie_lage(noetig, 1, None, _esi_kop.get(tid))
                aus[tid] = {"copies": _lage["copies"], "runs": _lage["runs"],
                            "bpo": False, "runs_known": True}
                continue
            # EINE Stelle fuer die Quellen-Wahl (emm826): bei T3 haengen die
            # Runs je erfundener Kopie an der gewaehlten Relic-Qualitaet.
            _inv = (industry.invention_quelle_fuer_bp(bp[0], rec, opts)
                    if bp[0] in inv_map else None)
            if not _inv or not opts.get("invention", True):
                continue              # T1/BPO: unbegrenzt, wie bisher
            _t1, _br, _prob, _dcs = _inv
            try:
                _out = industry.invention_outcome(
                    _br, _prob, industry.decryptor_fuer_bp(bp[0], opts))
            except Exception as _ie:
                self._log_exception("Multi-Bauplan: Invention je Ende", str(_ie))
                continue
            je_bpc = max(1, int(_out.get("runs", 1) or 1))
            aus[tid] = {"copies": -(-noetig // je_bpc),   # ceil
                        "runs": je_bpc, "bpo": False, "runs_known": True,
                        "erfunden": True}          # emm1037
        return aus

    def _multi_enden_ohne_decryptor(self):
        """[tid] - T2-Enden ohne "Eigene BPC", deren Decryptor noch nie
        gewaehlt wurde (steht auf "No decryptor", nicht in
        `_bd_dec_bestaetigt`). Nutzer 26.09.2026: "eine Warnung, wenn man noch
        keinen Decryptor gewaehlt hat oder keine eigene BPC ME/TE eingegeben -
        das ist wichtig beim Bauen von T2". Dieselbe Bedingung wie die
        Warnzeile der Invention-Karte (dort mit gesperrter Combo = Own T2 BPC)."""
        from ..config import KEIN_DECRYPTOR
        rec = getattr(self, "_bd_recipes", None)
        enden = self._bd_enden(industry.BUENDEL_ID, rec) \
            if getattr(self, "_bd_buendel_enden", None) else set()
        if not enden or rec is None:
            return []
        p2b = getattr(rec, "product_to_bp", None) or {}
        obpc = getattr(self, "_bd_own_bpc_je_ende", None) or {}
        dmap = getattr(self, "_bd_decryptor_map", None) or {}
        ok = getattr(self, "_bd_dec_bestaetigt", None) or set()
        aus = []
        for tid in sorted(self._multi_enden_erfindbar(rec, enden)):
            if obpc.get(int(tid)):
                continue
            bp = (p2b.get(int(tid)) or (None,))[0]
            if bp is None:
                continue
            if dmap.get(bp, KEIN_DECRYPTOR) == KEIN_DECRYPTOR and int(bp) not in ok:
                aus.append(int(tid))
        return aus

    def _multi_unklare_enden(self, plan=None):
        """[(tid, eigene Kopien)] - T2-Enden ohne Haken "Eigene BPC", fuer die
        der Blaupausen-Cache eigene Kopien kennt (Nutzer 26.09.2026). Ohne
        Cache (noch nicht geladen) ist nichts unklar - dann fehlt schlicht
        die Auskunft, und Nichtwissen erzeugt keine Warnung."""
        # ERFUNDEN VOM PLAN SELBST (emm810, Nutzer 01.11.2026 zu genau
        # dieser Warnung auf seinem gefrorenen Multiplan: "natuerlich sind
        # es meine copys ich habe sie ja mit diesem Plan zusammen erfunden
        # zu T2 Copys"): bei einem EINGEFRORENEN Plan ist der Weg
        # Erfinden-oder-eigene-Kopien laengst entschieden, und die Kopien
        # im Hangar sind der Invention-Ausstoss dieses Plans - die Frage
        # stellt sich nur VOR dem Einfrieren. Danach waere die Warnung
        # Dauerlaerm, der mit jedem erfundenen Stapel lauter wird.
        if getattr(self, "_bd_frozen", None):
            return []
        rec = getattr(self, "_bd_recipes", None)
        enden = self._bd_enden(industry.BUENDEL_ID, rec) \
            if getattr(self, "_bd_buendel_enden", None) else set()
        _cache = getattr(self, "_bd_owned_bp_cache", None) or []
        if not enden or rec is None or not _cache:
            return []
        if plan is None:
            plan = (getattr(self, "_bd_plan_ref", None) or {}).get("plan") or {}
        runs_von = (plan or {}).get("build_runs") or {}
        p2b = getattr(rec, "product_to_bp", None) or {}
        obpc = getattr(self, "_bd_own_bpc_je_ende", None) or {}
        try:
            _kop = self._bp_copies_by_tid(_cache, runs_von, p2b)
        except Exception:
            return []
        aus = []
        for tid in sorted(self._multi_enden_erfindbar(rec, enden)):
            if obpc.get(int(tid)):
                continue
            n = int(_kop.get(int(tid)) or 0)
            if n > 0:
                aus.append((int(tid), n))
        return aus

    def _multi_runs_cap_je_ende(self, out=None):
        """{tid: max Runs je Job} je Endprodukt - Runs der EINEN Kopie.

        Eine BPC ist irgendwann aufgebraucht: wer 40 Viator mit 10er-Kopien
        baut, kann keinen 40er-Job fahren (Nutzer-Befund Einherji II, in
        derselben Fehlerklasse). `_resolve_per_item_runs_cap` kannte diese
        Grenze nur fuer EIN Endprodukt; hier kommt sie je Ende dazu - fuer
        eigene UND fuer erfundene Kopien. Kleinster Wert gewinnt (Regel 3)."""
        out = dict(out or {})
        for tid, d in (self._multi_bp_je_ende() or {}).items():
            r = int(d.get("runs", 0) or 0)
            if r >= 1:
                out[int(tid)] = min(out.get(int(tid), r), r)
        return out

    def _multi_bp_cap_je_ende(self, out=None):
        """{tid: Kopien} je Endprodukt fuer schedule_build's per_item_cap -
        der Pro-Item-Wert schlaegt dort die pauschale Stufen-Zahl."""
        out = dict(out or {})
        for tid, d in (self._multi_bp_je_ende() or {}).items():
            c = int(d.get("copies", 0) or 0)
            if c >= 1 and not d.get("bpo"):
                out[int(tid)] = c
        return out

    # ------------------------------------------------------------ Oeffnen
    def _multi_plan_oeffnen(self, eintrag, plan_id=None):
        """Den grossen Bauplan-Dialog mit dem Buendel oeffnen.

        `eintrag` ist ein Multi-Plan-dict (gespeichert oder frisch gebaut);
        `plan_id` bindet den Dialog an den gespeicherten Eintrag (Speichern
        ueberschreibt ihn dann, Runplaner-Haken landen dort)."""
        # SPERRE ZUERST (emm742): unten laufen _open_saved_plan_zustand und
        # das Setzen der Buendel-Pendings - alles geteilte Felder.
        if self._bauplan_sperre_meldung():
            return
        enden = []
        for a, b in (eintrag.get("enden") or []):
            try:
                if int(b) > 0:
                    enden.append((int(a), int(b)))
            except (TypeError, ValueError):
                continue
        if not enden:
            QMessageBox.information(self, t("Multi build plan"),
                                    t("This multi build plan has no end products."))
            return
        # ERST der gespeicherte Zustand (wie _open_saved_plan), DANN das
        # Buendel: open_build_detail verbraucht `_bd_buendel_pending` nach
        # seinem Zuruecksetz-Zweig - so ueberlebt es den Neustart der
        # Dialog-Felder, und ein normaler Plan danach findet es geleert vor.
        if plan_id is not None:
            self._open_saved_plan_zustand(eintrag, plan_id)
        else:
            self._bd_bp_pending = None
            self._bd_frozen_pending = None
            self._bd_manual_pending = None
            self._bd_manual_meta_pending = None
            self._bd_bp_type = None
            self._bd_open_plan_id = None
            # (emm1446) die Einkaufsart des Eintrags (s.
            # `_multi_offenen_plan_eintrag`) - ohne gespeicherten Plan laeuft
            # `_open_saved_plan_zustand` nicht, das sie sonst bereitlegt.
            self._bd_restore_buy = (str(eintrag.get("kauf_modus") or "")
                                    == "buy")
            self._bd_runplan_ziel = {"std": 0, "stufen": {}}   # emm563
            for _pk, _sk in (("blacklist_names", "bau_blacklist_names"),
                             ("blacklist_gruppen", "bau_blacklist_gruppen")):
                if _pk in eintrag:
                    self.settings[_sk] = list(eintrag[_pk] or [])
            self.settings["bau_invention"] = bool(eintrag.get("invention", False))
            self._bd_decryptor_map = {}
            for k, v in (eintrag.get("decryptor_map") or {}).items():
                try:
                    self._bd_decryptor_map[int(k)] = v
                except (TypeError, ValueError):
                    continue
            # Gespeicherte Wahl gilt als bewusst getroffen (keine Warnung).
            self._bd_dec_bestaetigt = set(self._bd_decryptor_map)
            # Relic-Wahl je T3-Ende (emm826), dasselbe Muster wie decryptor_map.
            self._bd_relic_map = {}
            for k, v in (eintrag.get("relic_map") or {}).items():
                try:
                    self._bd_relic_map[int(k)] = int(v)
                except (TypeError, ValueError):
                    continue
            # Gespeicherte Wahl gilt als bewusst getroffen (emm830).
            self._bd_relic_bestaetigt = set(self._bd_relic_map)
            # BAU-ODER-KAUF-WAHL MITNEHMEN (emm317): der Neuer-Plan-Zweig in
            # open_build_detail setzt sie zurueck - deshalb als Pending, das
            # NACH dem Zuruecksetzen eingesetzt wird.
            if "owned_bp" in eintrag or "force" in eintrag:
                self._bd_wahl_pending = {
                    "owned_bp": eintrag.get("owned_bp"),
                    "force": bool(eintrag.get("force", False)),
                    "prefer": bool(eintrag.get("prefer_build_if_owned", True))}
            self._bd_manual_attempts = {}
            for k, v in (eintrag.get("manual_attempts") or {}).items():
                try:
                    self._bd_manual_attempts[int(k)] = (bool(v[0]), int(v[1]))
                except (TypeError, ValueError, IndexError):
                    continue
        self._bd_buendel_pending = {
            "enden": enden,
            # (emm1612) `fresh` setzt die Sicherheit auf die Vorgabe zurueck
            "inv_sicherheit": industry.inv_sicherheit_aus(eintrag),
            "quellen": list(eintrag.get("quellen") or []),
            "me": {int(k): float(v) for k, v in (eintrag.get("me_je_ende") or {}).items()},
            "te": {int(k): float(v) for k, v in (eintrag.get("te_je_ende") or {}).items()},
            "own_bpc": {int(k): bool(v) for k, v in
                        (eintrag.get("own_bpc_je_ende") or {}).items()},
            "own_bpc_runs": {int(k): int(v) for k, v in
                             (eintrag.get("own_bpc_runs_je_ende") or {}).items()},
            "kauf_billig": bool(eintrag.get("enden_kauf_billig")),
            "kauf_faction": bool(eintrag.get("enden_kauf_faction")),
            "label": str(eintrag.get("label") or t("Multi build plan")),
        }
        self._bd_loading_saved = plan_id is not None
        self.open_build_detail(industry.BUENDEL_ID,
                               str(eintrag.get("label") or t("Multi build plan")),
                               fresh=plan_id is None)

    # ------------------------------------------------------------ Ende dazu
    # NUTZER-ENTSCHEID 26.09.2026 ("dann koennte man direkt aus einem Bauplan
    # ein Multibauplan erstellen ... per Rechtsklick in Multiplans umwandeln
    # und immer weitere hinzufuegen"): ein Bauplan ist ein Buendel mit N
    # Enden. Ein Einzelplan wird beim ersten Anhaengen zum Buendel (sein
    # bisheriges Endprodukt bleibt als erstes Ende, mit Menge, ME/TE und
    # "Eigene BPC"); ein Buendel waechst. EINGEFRORENE ODER RESERVIERTE
    # PLAENE SIND AUSGESCHLOSSEN - auch aus der Auflistung (Nutzer: "sogar
    # aus der Anzeige"): eingefroren heisst gekauft, ein neues Ende wuerde
    # Schnappschuss und Reservierung entwerten.
    @staticmethod
    def _multi_ende_anhaengbar(p):
        """Darf dieser gespeicherte Plan ein weiteres Ende bekommen?

        EINGEFROREN IST KEIN HINDERNIS (zweites Mal, 26.09.2026 - Nutzer:
        "ich habe Bauplaene, kann aber keinen Multiplan erstellen"):
        Speichern friert JEDEN Plan ein (Sitzung 10), ein Filter auf
        "eingefroren" schliesst also alle gespeicherten Plaene aus - genau
        die Falle vom 20.09.2026. Beim Anhaengen wird der Plan AUFGETAUT
        (der Schnappschuss passt nicht mehr zur neuen Materialliste) und
        der Nutzer erfaehrt es. Ausgeschlossen bleiben RESERVIERTE (das
        Material ist gekauft und gebunden) und abgeschlossene Plaene."""
        # SEIT 27.09.2026 JEDER gespeicherte Plan (Nutzer: "gespeicherte,
        # gefrorene, reservierte Plaene auch nehmen, dafuer eine Kopie davon
        # machen ... somit bleibt der alte Plan bestehen"): ist er eingefroren,
        # reserviert oder abgeschlossen, geht das Ende in eine KOPIE
        # (_multi_braucht_kopie / _multi_kopie_von) - der Plan selbst bleibt.
        if not p:
            return False
        try:
            return int(p.get("type_id", 0) or 0) != 0
        except (TypeError, ValueError):
            return False

    @staticmethod
    def _multi_braucht_kopie(p):
        """Eingefroren, reserviert oder abgeschlossen -> NICHT veraendern,
        sondern eine Kopie als neuen Multiplan anlegen (Nutzer 27.09.2026:
        "gefrorene und gespeicherte Plaene sind dazu da, dass ich im Profit-
        Overview immer weiss, wie viel Profit ich mache ... veraendere ich
        das, verliere ich die Uebersicht"; "alles, was in Meine Bauplaene
        steht, soll zaehlen" - also zaehlen Original UND Kopie)."""
        return bool(p) and bool(p.get("frozen") or p.get("reserve")
                                or p.get("done_manual"))

    def _multi_kopie_von(self, p):
        """Kopie eines Plans als NEUER Plan: neue ID (= neuer Zeitpunkt, ab
        dem ESI-Jobs zaehlen - die Plan-ID ist der ms-Zeitstempel), nicht
        eingefroren, nicht reserviert, nicht abgeschlossen, keine Haken,
        keine eingefuegten Bestaende, keine Quellplaene (die gehoeren weiter
        zum Original). Name "<alt> (copy)". Aendert `p` nicht."""
        import copy as _cp
        import time as _tm
        e = _cp.deepcopy(dict(p or {}))
        _ids = {x.get("id") for x in (self.settings.get("bau_saved_plans", []) or [])}
        nid = int(_tm.time() * 1000)
        while nid in _ids:
            nid += 1
        e["id"] = nid
        for _k, _v in (("frozen", None), ("reserve", False), ("reserve_map", {}),
                       ("done_manual", False), ("checked", []),
                       ("checked_runplan", []), ("checked_runplan_ts", None),
                       ("manual_stock", {}), ("manual_stock_ts", None),
                       ("quellen", []), ("quellen_stand", {}),
                       ("mengen_je_quelle", {})):
            if _k in e:
                e[_k] = _cp.deepcopy(_v)
        _alt = str(e.get("label") or e.get("item_name") or "")
        e["label"] = t("{name} (copy)").format(name=_alt)
        return e

    # ------------------------------------------------ Merge build plans (emm1114)
    # Nutzer 28.11.2026: "ich befuerchte das dieses pararell planing nicht
    # funktioniert in der praxis" - "Merge Buildplan neuer Button es soll
    # dann einfach alle erwaehlten Bauplaene verschmelzen und dann ist
    # nurnoch ein einziger grosser Plan da. Es soll aber einen button geben
    # der die Bauplaene wieder zuruecksetzt so wie sie vorher ungemerged da
    # waren. Ein gemergter Bauplan soll auch violett werden".
    #
    # BAUART: der verschmolzene Plan ist ein gewoehnlicher Multi-Bauplan
    # (Kopie des ERSTEN gewaehlten Plans + die Enden aller anderen, ueber
    # `_multi_ende_anhaengen` - dieselbe Stelle wie "Add build plan"). Die
    # alten Plaene verschwinden aus der Liste und liegen UNVERAENDERT in
    # `merge_von` des neuen Plans; "Unmerge" legt sie zurueck und loescht den
    # verschmolzenen. Ihre Job-Zuordnung (industry.db) bleibt dabei stehen,
    # deshalb wird fuer sie NICHT `_delete_saved_plan` gerufen.
    MERGE_WEG = ("planer_fest", "bp_res", "parallel_s", "parallel_warte_s",
                 "parallel_mit_forschung", "planer_rest", "planer_eingabe",
                 "forschung_eingabe", "runplan_bp_stand", "merge_von",
                 # GERECHNETES DES ERSTEN PLANS (emm1116, Nutzer: "in my
                 # blueprints steht build time 5 Tage, im bauplan selbst
                 # 15d14h") - gehoert nicht zum grossen Plan; die Zeit
                 # schreibt das Fenster beim Oeffnen (`_merge_zeit_merken`).
                 "bauzeit_s", "seconds", "stage_times", "waves",
                 "assignments", "merge_jobs", "covered_once")

    def _merge_frozen(self, quellen):
        """Der EINGEFRORENE Zustand des verschmolzenen Plans - oder None,
        wenn nicht JEDER Plan eingefroren ist (dann entsteht der grosse
        Plan aufgetaut und rechnet neu, wie ein neuer Multi-Bauplan).

        Schnappschuss = SUMME der Schnappschuesse (`snapshot_summe`, kein
        Neurechnen). Zeitpunkt = der FRUEHESTE: ab da zaehlen ESI-Jobs.
        GRENZE: ein Job fuer ein Item, das nur ein SPAETER eingefrorener
        Plan baut, zaehlt damit auch, wenn er zwischen den beiden
        Einfrier-Zeitpunkten geliefert wurde. Preise/Indizes: der erste
        Plan, ergaenzt um die der anderen. Bestand vom Einfrieren: je
        Item der GROESSTE (dasselbe Lager, zu verschiedenen Zeiten
        gesehen - addieren zaehlte es doppelt)."""
        from .mw_helpers import snapshot_summe
        fz = [(q.get("frozen") or {}) for q in quellen]
        if not fz or not all(f.get("plan_snapshot") and f.get("ts")
                             for f in fz):
            return None
        summe = snapshot_summe(
            [self._plan_snapshot_unpack(f["plan_snapshot"]) for f in fz])
        neu = {"ts": min(float(f["ts"]) for f in fz), "qty": 1}
        # (emm1445) Sind ALLE Plaene im Buy-Modus eingefroren, ist es der
        # grosse auch (seine Kosten sind die Summe der Schnappschuesse -
        # alle mit Buy-Order-Preisen gerechnet). Gemischt: kein Modus.
        if all(isinstance(f.get("buy_modus"), dict) for f in fz):
            neu["buy_modus"] = {"mit_order": [], "sell_preis": [],
                                "ohne_preis": [], "n": 0, "weit": [],
                                "broker": 0.0, "quelle": ""}
        for k in ("prices", "adjusted", "cost_idx"):
            d = {}
            for f in reversed(fz):
                d.update({str(a): b for a, b in (f.get(k) or {}).items()})
            neu[k] = d
        st = {}
        for f in fz:
            for a, b in (f.get("stock") or {}).items():
                a = str(a)
                try:
                    st[a] = max(st.get(a, 0), b)
                except TypeError:
                    st.setdefault(a, b)
        neu["stock"] = st
        _seen = [float(f["stock_seen_ts"]) for f in fz
                 if f.get("stock_seen_ts")]
        if len(_seen) == len(fz):
            neu["stock_seen_ts"] = min(_seen)
        neu["plan_snapshot"] = self._plan_snapshot_pack(summe)
        # (emm1647) Jobs, die schon in den eingefrorenen Bestaenden stecken
        # - nur wenn ALLE Quellen es wissen (sonst wie bisher).
        if all("jobs_drin" in f for f in fz):
            from .mw_helpers import jobs_drin_von as _jdv1647
            neu["jobs_drin"] = sorted(set().union(
                *(_jdv1647(f) for f in fz)))
        # (emm1338) der gemerkte Skill-Faktor der Invention wandert mit -
        # nur wenn ALLE Quellen ihn tragen (sonst rechnet die Karte live).
        from .mw_helpers import inv_skill_mod_summe as _iss1338
        _ism1338 = _iss1338([f.get("inv_skill_mod") for f in fz])
        if _ism1338 is not None:
            neu["inv_skill_mod"] = _ism1338
        # (emm1612) ebenso die Sicherheit - nur wenn alle dieselbe tragen
        _isi1612 = {f.get("inv_sicherheit") for f in fz}
        if len(_isi1612) == 1 and None not in _isi1612:
            neu["inv_sicherheit"] = _isi1612.pop()
        return neu

    @staticmethod
    def _merge_fortschritt(e, quellen):
        """Haken, eingefuegte Bestaende und Reservierung der alten Plaene
        in den grossen Plan uebernehmen (nur beim eingefrorenen Merge)."""
        haken, runs, zeit, hand = [], {}, {}, {}
        rmap, rvoll = {}, {}
        for q in quellen:
            for k in (q.get("checked_runplan") or []):
                if k not in haken:
                    haken.append(k)
            for k, v in (q.get("checked_runplan_runs") or {}).items():
                runs[k] = int(runs.get(k, 0) or 0) + int(v or 0)
            for k, v in (q.get("checked_runplan_ts") or {}).items():
                try:
                    zeit[k] = max(float(zeit.get(k, 0) or 0), float(v or 0))
                except (TypeError, ValueError):
                    continue
            for k, v in (q.get("manual_stock") or {}).items():
                hand[k] = max(int(hand.get(k, 0) or 0), int(v or 0))
            if q.get("reserve"):
                for ziel, feld in ((rmap, "reserve_map"),
                                   (rvoll, "reserve_map_voll")):
                    for k, v in (q.get(feld) or {}).items():
                        try:
                            ziel[k] = ziel.get(k, 0) + v
                        except TypeError:
                            ziel.setdefault(k, v)
        e["checked_runplan"] = haken
        e["checked_runplan_runs"] = runs
        e["checked_runplan_ts"] = zeit
        e["manual_stock"] = hand
        _mts = [float(q.get("manual_stock_ts") or 0) for q in quellen
                if q.get("manual_stock_ts")]
        e["manual_stock_ts"] = max(_mts) if _mts else None
        e["reserve"] = any(bool(q.get("reserve")) for q in quellen)
        e["reserve_map"] = rmap
        if rvoll:
            e["reserve_map_voll"] = rvoll
        return e

    @staticmethod
    def _merge_waehlbar(p, kinder=()):
        """Darf dieser Plan verschmolzen werden? Jeder offene Plan mit
        Endprodukt - nicht abgeschlossen, kein Mitglied eines Buendels (das
        Buendel selbst nimmt seine Mitglieder mit)."""
        if not isinstance(p, dict) or p.get("done_manual"):
            return False
        if p.get("id") in (kinder or ()):
            return False
        try:
            return int(p.get("type_id", 0) or 0) != 0
        except (TypeError, ValueError):
            return False

    @staticmethod
    def _merge_gemischt(quellen):
        """EINGEFROREN UND NICHT EINGEFROREN LASSEN SICH NICHT VERSCHMELZEN
        (emm1121, Nutzer 29.11.2026: "das sollte dann auch so gemacht sein
        dass es nicht moeglich ist gefroren und nicht gefroren zu mergen").
        Der eingefrorene Teil ist eingekauft - ein Neurechnen mit dem
        anderen zusammen wuerfe Einkauf und Runs um.
        -> Namen der NICHT eingefrorenen Plaene, wenn gemischt; sonst []."""
        fest, offen = [], []
        for q in (quellen or []):
            f = (q.get("frozen") or {}) if isinstance(q, dict) else {}
            (fest if (f.get("plan_snapshot") and f.get("ts")) else offen
             ).append(str(q.get("label") or q.get("item_name") or q.get("id")))
        return offen if (fest and offen) else []

    @classmethod
    def _merge_enden(cls, p):
        """[(tid, menge, me, te, own_bpc, own_bpc_runs)] eines Plans -
        Einzelplan ODER Buendel."""
        if cls._multi_ist_plan(p):
            aus = []
            for a, b in (p.get("enden") or []):
                k = str(int(a))
                aus.append((int(a), int(b),
                            int((p.get("me_je_ende") or {}).get(k, 0) or 0),
                            int((p.get("te_je_ende") or {}).get(k, 0) or 0),
                            bool((p.get("own_bpc_je_ende") or {}).get(k, False)),
                            int((p.get("own_bpc_runs_je_ende") or {}).get(k, 0)
                                or 0)))
            return aus
        tid = int(p.get("type_id") or 0)
        if tid <= 0:
            return []
        return [(tid, max(1, int(p.get("qty") or 1)),
                 int(p.get("me", 0) or 0), int(p.get("te", 0) or 0),
                 bool(p.get("own_bpc", False)),
                 int(p.get("own_bpc_runs", 0) or 0))]

    def _merge_plan_bauen(self, quellen, label=None):
        """Der verschmolzene Eintrag aus >= 2 Plaenen (noch ohne
        `merge_von`). Die Einstellungen des ERSTEN Plans gelten (Verkaufsort,
        Reprocessing, Strukturen ...); gleiche Enden werden addiert, ME/TE
        je Ende nimmt den ersten Plan, der das Ende nennt. None bei < 2."""
        quellen = [q for q in (quellen or []) if isinstance(q, dict)]
        if len(quellen) < 2:
            return None
        e = self._multi_kopie_von(quellen[0])
        for _k in self.MERGE_WEG:
            e.pop(_k, None)
        # (emm1446) EINKAUFSART: Buy nur, wenn ALLE Plaene Buy sind - sonst
        # erbte der grosse Plan still die des ersten.
        e["kauf_modus"] = ("buy" if all(
            str(q.get("kauf_modus") or "") == "buy" for q in quellen) else "")
        e["inv_sicherheit"] = industry.inv_sicherheit_aus(*quellen)  # emm1612
        # (emm1614) die Fracht des ERSTEN Plans stand hier fuer alle; bis das
        # Fenster des grossen Plans selbst rechnet, gilt die Summe (Regel 3).
        # Der gemerkte Bestand des ersten passt nicht zum grossen Plan.
        e.pop("fenster_stand", None)
        e["own_trip_cost"] = sum(float(q.get("own_trip_cost") or 0)
                                 for q in quellen)
        for q in quellen[1:]:
            for tid, qty, me, te, ob, obr in self._merge_enden(q):
                e = self._multi_ende_anhaengen(e, tid, qty, me, te, ob, obr)
            for _k in ("decryptor_map", "relic_map", "manual_attempts"):
                _d = dict(e.get(_k) or {})
                for a, b in (q.get(_k) or {}).items():
                    _d.setdefault(str(a), b)
                e[_k] = _d
            for _k in ("blacklist_names", "blacklist_gruppen"):
                _l = list(e.get(_k) or [])
                for x in (q.get(_k) or []):
                    if x not in _l:
                        _l.append(x)
                e[_k] = _l
            e["invention"] = bool(e.get("invention")) or bool(q.get("invention"))
            # WAS DER NUTZER JE PLAN ANGEKREUZT HAT, GILT ZUSAMMEN (Nutzer
            # 28.11.2026: "bauplan behauptet ich besaesse blueprints nicht die
            # ich aber ganz sicher besitze"). GEMESSEN an seinen Plaenen:
            # `owned_bp` (die Kategorien, deren Blaupausen er besitzt) kam nur
            # vom ERSTEN Plan - 6 Kategorien ohne Reaktionen; der zweite
            # hatte 12 mit Reaktionen. Vereinigt werden die Listen, bei den
            # Karten gilt je Schluessel der erste Plan, der ihn nennt.
            for _k in ("owned_bp", "checkliste", "checkliste_hand"):
                if isinstance(e.get(_k), list) and isinstance(q.get(_k), list):
                    e[_k] = list(e[_k]) + [x for x in q[_k] if x not in e[_k]]
                elif e.get(_k) is None and isinstance(q.get(_k), list):
                    e[_k] = list(q[_k])
            for _k in ("inv_split", "erz_bestand_stand", "struct_override",
                       "auto_wahl", "t1_eigen"):
                if isinstance(q.get(_k), dict):
                    _d = dict(e.get(_k) or {})
                    for a, b in q[_k].items():
                        _d.setdefault(a, b)
                    e[_k] = _d
            if isinstance(q.get("rollen"), dict):
                _r = {a: list(b) if isinstance(b, list) else b
                      for a, b in (e.get("rollen") or {}).items()}
                for a, b in q["rollen"].items():
                    if isinstance(b, list):
                        _l = list(_r.get(a) or []) if isinstance(
                            _r.get(a), list) or a not in _r else None
                        if _l is not None:
                            _r[a] = _l + [x for x in b if x not in _l]
                    else:
                        _r.setdefault(a, b)
                e["rollen"] = _r
        if not self._multi_ist_plan(e):
            return None
        # (emm1769) EINGEKAUFT nur, wenn es JEDER Plan war - ein gekaufter und
        # ein ungekaufter waren zusammen "gekauft"
        if not all("einkauf" in (q.get("checkliste") or ())
                   or (q.get("checkliste_hand") or {}).get("einkauf")
                   for q in quellen):
            e["checkliste"] = [x for x in (e.get("checkliste") or ())
                               if x != "einkauf"]
            e["checkliste_hand"] = {
                a: b for a, b in (e.get("checkliste_hand") or {}).items()
                if a != "einkauf"}
        e["checkliste"] = [x for x in (e.get("checkliste") or ())
                           if not str(x).startswith("bought|")]
        if not label:
            namen = []
            for q in quellen:
                n = str(q.get("label") or q.get("item_name") or "").strip()
                if n and n not in namen:
                    namen.append(n)
            label = t("Merged: {names}").format(
                names=" + ".join(namen[:3]) + (" + \u2026" if len(namen) > 3 else ""))
        e["label"] = e["item_name"] = str(label)
        e["merged"] = True
        # EINGEFROREN BLEIBT EINGEFROREN (emm1116): Einkauf, Runs, Haken und
        # Reservierung der alten Plaene gelten weiter - nur der Run planner
        # verteilt die Summe neu.
        _fz1116 = self._merge_frozen(quellen)
        if _fz1116 is not None:
            e["frozen"] = _fz1116
            self._merge_fortschritt(e, quellen)
        return e

    def _merge_ausfuehren(self, ids, label=None):
        """Die Plaene `ids` zu EINEM verschmelzen. -> id des neuen Plans
        oder None (weniger als zwei waehlbare)."""
        import copy as _cp
        plans = list(self.settings.get("bau_saved_plans") or [])
        kinder = set(self._multi_gehoert_zu(plans))
        by = {str(p.get("id")): p for p in plans if isinstance(p, dict)}
        quellen = []
        for i in ids or []:
            p = by.get(str(i))
            if p is not None and self._merge_waehlbar(p, kinder) \
                    and p not in quellen:
                quellen.append(p)
        if self._merge_gemischt(quellen):
            return None
        neu = self._merge_plan_bauen(quellen, label)
        if neu is None:
            return None
        weg = {str(q.get("id")) for q in quellen}
        # MITGLIEDER ALTER BUENDEL GEHEN MIT - sonst staenden sie danach als
        # eigene Plaene da und zaehlten doppelt.
        for q in quellen:
            for k in (q.get("quellen") or []):
                if str(k) in by:
                    weg.add(str(k))
        neu["merge_von"] = [_cp.deepcopy(p) for p in plans
                            if isinstance(p, dict) and str(p.get("id")) in weg]
        # DIE JOBS DER ALTEN PLAENE GEHOEREN JETZT DEM GROSSEN (emm1116) -
        # sonst gaelten sie als "fremd vergeben" und zaehlten nirgends.
        # Gemerkt wird, woher jeder kam: "Unmerge" gibt sie zurueck.
        if neu.get("frozen"):
            from .. import store
            _mj = {}
            try:
                for q in neu["merge_von"]:
                    _ids = list(store.job_zuordnung_fuer_plan(q.get("id")))
                    store.job_zuordnung_plan_wechsel(
                        _ids, q.get("id"), neu["id"])
                    for j in _ids:
                        _mj[str(j)] = q.get("id")
            except Exception as _mje:
                self._log_exception("Merge: job assignment", str(_mje))
            neu["merge_jobs"] = _mj
        pos = min(i for i, p in enumerate(plans)
                  if isinstance(p, dict) and str(p.get("id")) in weg)
        rest = [p for p in plans
                if not (isinstance(p, dict) and str(p.get("id")) in weg)]
        pos = min(pos, len(rest))
        rest.insert(pos, neu)
        self.settings["bau_saved_plans"] = rest
        if str(getattr(self, "_bd_open_plan_id", None)) in weg:
            self._bd_open_plan_id = None
        config.save_settings(self.settings)
        self._reload_saved_plans()
        return neu["id"]

    def _merge_aufloesen(self, pid):
        """"Unmerge": die alten Plaene kommen UNVERAENDERT zurueck (an die
        Stelle des verschmolzenen), der verschmolzene Plan wird geloescht.
        -> Anzahl zurueckgelegter Plaene (0 = nichts getan)."""
        import copy as _cp
        from .. import store
        plans = list(self.settings.get("bau_saved_plans") or [])
        ix = next((i for i, p in enumerate(plans)
                   if isinstance(p, dict) and p.get("id") == pid
                   and p.get("merge_von")), None)
        if ix is None:
            return 0
        da = {str(p.get("id")) for p in plans if isinstance(p, dict)}
        alt = [_cp.deepcopy(a) for a in (plans[ix].get("merge_von") or [])
               if isinstance(a, dict) and str(a.get("id")) not in da]
        if not alt:
            return 0
        plans_mj = dict(plans[ix].get("merge_jobs") or {})
        plans[ix:ix + 1] = alt
        self.settings["bau_saved_plans"] = plans
        if getattr(self, "_bd_open_plan_id", None) == pid:
            self._bd_open_plan_id = None
        try:
            # Erst die mitgenommenen Jobs an ihre alten Plaene ZURUECK
            # (emm1116), dann den Rest des verschmolzenen Plans loeschen.
            _zur = {}
            for j, alt_pid in (plans_mj or {}).items():
                _zur.setdefault(alt_pid, []).append(j)
            for alt_pid, _js in _zur.items():
                store.job_zuordnung_plan_wechsel(_js, pid, alt_pid)
            store.job_zuordnung_loeschen(pid)
            store.run_klicks_loeschen(pid)
        except Exception as _mz:
            self._log_exception("Unmerge: job assignment", str(_mz))
        config.save_settings(self.settings)
        self._reload_saved_plans()
        return len(alt)

    def _merge_aufloesen_fragen(self, pid):
        """Erst fragen (der verschmolzene Plan samt Fortschritt geht weg)."""
        from PySide6.QtWidgets import QMessageBox
        p = next((x for x in (self.settings.get("bau_saved_plans") or [])
                  if isinstance(x, dict) and x.get("id") == pid), None)
        if p is None or not p.get("merge_von"):
            return 0
        if QMessageBox.question(
                self, t("Unmerge build plan?"),
                t("Bring back the {n} original build plans exactly as they "
                  "were and delete the merged plan \u201e{name}\u201c? Its "
                  "ticks and job progress are lost."
                  ).format(n=len(p.get("merge_von") or []),
                           name=str(p.get("label") or pid)),
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No) != QMessageBox.Yes:
            return 0
        n = self._merge_aufloesen(pid)
        if n:
            self._flash_tip(t("{n} build plans are back as they were."
                              ).format(n=n))
        return n

    def _merge_dialog(self):
        """Knopf "Merge build plans" in My build plans: Plaene ankreuzen,
        Name, "Merge". -> der Dialog (nicht ausgefuehrt) oder None."""
        from PySide6.QtWidgets import (QDialog, QListWidget, QListWidgetItem,
                                       QLineEdit, QMessageBox)
        plans = [p for p in (self.settings.get("bau_saved_plans") or [])
                 if isinstance(p, dict)]
        kinder = set(self._multi_gehoert_zu(plans))
        wahl = [p for p in plans if self._merge_waehlbar(p, kinder)]
        if len(wahl) < 2:
            QMessageBox.information(self, t("Merge build plans"), t(
                "You need at least two open build plans to merge "
                "(found: {n}).").format(n=len(wahl)))
            return None
        dlg = QDialog(self)
        dlg.setWindowTitle(t("Merge build plans"))
        dlg.setMinimumWidth(560)
        v = QVBoxLayout(dlg)
        info = QLabel(t(
            "The ticked plans become ONE multi build plan; the old plans "
            "leave the list. Frozen plans stay frozen: purchase, runs, "
            "ticks and jobs are taken over, only the Run planner spreads "
            "the runs anew. Plans that are all not frozen yet are calculated "
            "anew as one plan. Frozen and not frozen cannot be mixed. "
            "\u201eUnmerge\u201c brings the old plans back exactly as "
            "they were."))
        info.setWordWrap(True)
        info.setStyleSheet(f"color:{theme.MUTED};")
        v.addWidget(info)
        lst = QListWidget()
        for p in wahl:
            it = QListWidgetItem(str(p.get("label") or p.get("item_name")
                                     or p.get("id")))
            it.setFlags((it.flags() | Qt.ItemIsUserCheckable)
                        & ~Qt.ItemIsSelectable)
            it.setCheckState(Qt.Unchecked)
            it.setData(Qt.UserRole, p.get("id"))
            lst.addItem(it)
        lst.setMinimumHeight(min(420, 30 * len(wahl) + 12))
        v.addWidget(lst, 1)
        zeile = QHBoxLayout()
        zeile.addWidget(QLabel(t("Name:")))
        name = QLineEdit()
        name.setPlaceholderText(t("(automatic)"))
        zeile.addWidget(name, 1)
        v.addLayout(zeile)
        kn = QHBoxLayout()
        kn.addStretch(1)
        ab = QPushButton(t("Cancel"))
        ab.setIcon(icons.icon("close"))
        ab.clicked.connect(lambda _c=False: dlg.reject())
        los = QPushButton(" " + t("Merge"))
        los.setObjectName("Primary")
        los.setIcon(icons.icon("package"))
        los.setEnabled(False)
        kn.addWidget(ab)
        kn.addWidget(los)
        v.addLayout(kn)

        def _gewaehlt():
            return [lst.item(i).data(Qt.UserRole) for i in range(lst.count())
                    if lst.item(i).checkState() == Qt.Checked]

        lst.itemChanged.connect(
            lambda _it=None: los.setEnabled(len(_gewaehlt()) >= 2))

        def _los():
            ids = _gewaehlt()
            _by = {p.get("id"): p for p in wahl}
            _off = self._merge_gemischt([_by[i] for i in ids if i in _by])
            if _off:
                QMessageBox.information(dlg, t("Merge build plans"), t(
                    "Frozen and not frozen build plans cannot be merged "
                    "together.\n\nNot frozen: {names}\n\nFreeze them "
                    "first (after buying the materials) \u2013 or merge only "
                    "plans that are all not frozen yet.").format(
                        names=", ".join(_off)))
                return
            nid = self._merge_ausfuehren(ids, name.text().strip() or None)
            if nid is None:
                return
            dlg.accept()
            self._flash_tip(t("{n} build plans merged into one. "
                              "\u201eUnmerge\u201c on its card brings them "
                              "back.").format(n=len(ids)))

        los.clicked.connect(lambda _c=False: _los())
        self._merge_liste = lst
        self._merge_name = name
        self._merge_los = los
        return dlg

    def _merge_zeit_merken(self, gesamt):
        """Die Bauzeit des OFFENEN verschmolzenen Plans in seinen Eintrag
        schreiben (emm1116): einen eingefrorenen Plan speichert man nicht
        neu, die Karte in My build plans soll trotzdem die Zahl des
        Fensters zeigen. -> True = geschrieben."""
        pid = getattr(self, "_bd_open_plan_id", None)
        if pid is None or not gesamt:
            return False
        for p in (self.settings.get("bau_saved_plans") or []):
            if isinstance(p, dict) and p.get("id") == pid:
                if not p.get("merged") or p.get("bauzeit_s") == int(gesamt):
                    return False
                p["bauzeit_s"] = int(gesamt)
                config.save_settings_async(self.settings)
                # DIE KARTE ZIEHT SOFORT NACH (Nutzer 28.11.2026: "zeigt
                # immernoch 5 tage zu 15 Tagen") - der Wert stand im Eintrag,
                # die offene Seite My build plans zeigte aber weiter den
                # alten Text bis zum naechsten Neuaufbau.
                try:
                    _zl = (getattr(self, "_plan_zeit_labels", None)
                           or {}).get(p.get("id"))
                    if _zl is not None:
                        _zl.setText(self._plan_zeit_text(p))
                except RuntimeError:
                    pass
                return True
        return False

    def _merge_zeigen(self):
        dlg = self._merge_dialog()
        if dlg is not None:
            dlg.exec()

    def _multi_ende_me_te_vorgabe(self, tid):
        """ME/TE eines NEUEN Endes im Multiplan (emm452, Nutzer "ja, wie
        Einzelplan"): dieselbe Regel wie ein neuer Einzelplan - die
        schlechteste eigene Blaupause aus dem Blaupausen-Cache, sonst 0/0
        (Nichtwissen darf keine guenstige Zahl erzeugen). Vorher kam hier die
        VERSTECKTE Einstellung bau_me/bau_te (Vorgabe 10/0) - Regel 7a."""
        try:
            rec = (getattr(self, "_bd_recipes", None)
                   or industry.recipes_cached())
            return self._bd_own_bpc_me_te(int(tid), recipes=rec)
        except Exception:
            return 0, 0

    def _multi_ende_anhaengen(self, eintrag, tid, qty, me=None, te=None,
                              own_bpc=False, own_bpc_runs=0):
        """NEUER Eintrag = `eintrag` (Einzelplan ODER Buendel) + Ende tid x qty.
        Aendert `eintrag` nicht. Gleiches Ende noch einmal -> Mengen addiert
        (wie _multi_plan_aus_quellen). ME/TE des neuen Endes: wie bei einem
        neuen Einzelplan (`_multi_ende_me_te_vorgabe`)."""
        e = dict(eintrag or {})
        tid = int(tid)
        qty = max(1, int(qty or 1))
        # Der Schnappschuss gehoert zur ALTEN Materialliste - auftauen.
        e["frozen"] = None
        if not self._multi_ist_plan(e):
            alt_tid = int(e.get("type_id") or 0)
            alt_q = max(1, int(e.get("qty") or 1))
            e.update({
                "type_id": industry.BUENDEL_ID, "qty": 1, "multi": True,
                "enden": [[alt_tid, alt_q]] if alt_tid > 0 else [],
                "quellen": [], "quellen_stand": {}, "mengen_je_quelle": {},
                "me_je_ende": {str(alt_tid): int(e.get("me", 0) or 0)} if alt_tid > 0 else {},
                "te_je_ende": {str(alt_tid): int(e.get("te", 0) or 0)} if alt_tid > 0 else {},
                "own_bpc_je_ende": ({str(alt_tid): bool(e.get("own_bpc", False))}
                                    if alt_tid > 0 else {}),
                "own_bpc_runs_je_ende": ({str(alt_tid): int(e.get("own_bpc_runs", 0) or 0)}
                                         if alt_tid > 0 else {}),
                "me": 0, "te": 0})
            if not e.get("label"):
                e["label"] = str(e.get("item_name") or "")
        enden = {}
        for a, b in (e.get("enden") or []):
            enden[int(a)] = enden.get(int(a), 0) + int(b)
        enden[tid] = enden.get(tid, 0) + qty
        e["enden"] = [[a, b] for a, b in sorted(enden.items())]
        if me is None or te is None:
            _vme, _vte = self._multi_ende_me_te_vorgabe(tid)
            me = _vme if me is None else me
            te = _vte if te is None else te
        for _k, _v in (("me_je_ende", int(me)),
                       ("te_je_ende", int(te)),
                       ("own_bpc_je_ende", bool(own_bpc)),
                       ("own_bpc_runs_je_ende", int(own_bpc_runs or 0))):
            _d = dict(e.get(_k) or {})
            _d.setdefault(str(tid), _v)
            e[_k] = _d
        return e

    def _multi_ende_zu_plan(self, plan_id, tid, name, qty=None, vorgabe=1):
        """Rechtsklick "Add to multi build plan > <Plan>": EIN Ende anhaengen.
        Ohne `qty` fragt der Mengen-Dialog, VORBEFUELLT mit `vorgabe` (aus
        dem Scanner: die Stueckzahl, mit der er gerechnet hat)."""
        self._multi_enden_zu_plan(
            plan_id, [{"tid": int(tid), "name": str(name),
                       "qty": qty, "vorgabe": vorgabe}])

    # Was der Mengen-Dialog NEBEN der Liste braucht (Titel, Haken, Hinweis,
    # Faktor, Knoepfe, Raender) - grosszuegig, lieber eine Zeile weniger.
    MENGEN_DIALOG_REST_PX = 320

    @staticmethod
    def _multi_mengen_fenster_anpassen(dlg):
        """Mengen-Dialog auf seinen Inhalt zusammenziehen (emm1010)."""
        try:
            dlg.adjustSize()
        except RuntimeError:                 # Fenster schon geschlossen
            pass

    def _multi_mengen_listen_grenze(self, dlg=None):
        """Wie hoch darf die Liste im Mengen-Dialog hoechstens sein, damit
        das Fenster auf den Bildschirm passt? (emm999)"""
        try:
            from PySide6.QtWidgets import QApplication
            _sc = (dlg.screen() if dlg is not None else None)                 or QApplication.primaryScreen()
            _verf = int(_sc.availableGeometry().height())
        except Exception:
            _verf = 900
        return max(160, int(_verf * 0.9) - self.MENGEN_DIALOG_REST_PX)

    def _multi_mengen_dialog(self, items, titel, hinweis=None,
                             voll_items=None, voll_an=False):
        """MENGEN-DIALOG, VORBEFUELLT (Nutzer 26.09.2026, Bedienidee 2: "den
        Mengen-Dialog aus dem Scanner vorbefuellen"). items = [{tid, name,
        vorgabe}] - EINE Zeile je Item mit eigener Menge, damit eine
        Mehrfachauswahl (Bedienidee 1) nicht N Dialoge nacheinander braucht.
        Gibt [{tid, name, qty}] zurueck oder None (Abbrechen).

        VORGABE ODER qty (emm857, Nutzer 07.11.2026: "das erstellen
        eines multiplan, stimmen die anzahl Items nicht wie in der
        Doctrine angegeben"): Market Stocks liefert seine Fehlmengen
        als "qty" - die wurde hier still ignoriert und JEDES Feld
        stand auf 1. Beide Schluessel gelten.

        `hinweis` (emm857, zweiter Teil desselben Berichts: "ausserdem
        fehlen Module und ITems"): was bewusst NICHT im Plan ist (kein
        Rezept, Faction auf Kaufen), stand nur in einem fluechtigen
        Flash-Tipp - jetzt steht es dauerhaft IM Dialog.

        `voll_items` (emm951, Nutzer 17.11.2026: "aber ich will doch die
        ganze Doctrine bauen ... eeh das ganze schiff"): die Liste fuer
        KOMPLETTE Schiffe (volle Zielmenge, Markt ignoriert). Ist sie da,
        zeigt der Dialog einen Haken, der zwischen "nur was fehlt" (items)
        und "ganze Schiffe" (voll_items) umschaltet; `voll_an` hakt ihn vor.
        Zurueck kommt die Liste, die beim Bestaetigen angezeigt war."""
        from PySide6.QtWidgets import QDialog, QGridLayout, QCheckBox
        dlg = QDialog(self._tool_parent()); dlg.setWindowTitle(titel)
        dlg.setMinimumWidth(420)
        v = QVBoxLayout(dlg); v.setContentsMargins(18, 16, 18, 16); v.setSpacing(10)
        v.addWidget(QLabel(t("How many of each?")))
        # DIE LISTE LAEUFT IN EINEM BILDLAUF-BEREICH (emm999, Nutzer-Bild
        # 22.11.2026, Doctrines "Multi build plan (all ships)": rund 40
        # Zeilen, "das popup fenster ist so lang dass ich nichts klicken
        # kann ... weil das fenster unten am Monitor verschwindet"). Die
        # Knoepfe stehen AUSSERHALB und bleiben damit immer erreichbar; die
        # Liste ist hoechstens so hoch, dass das Fenster auf den Schirm
        # passt.
        from PySide6.QtWidgets import QScrollArea
        from .mw_basis import ohne_mausrad
        _gw = QWidget()
        g = QGridLayout(_gw); g.setHorizontalSpacing(12); g.setVerticalSpacing(6)
        g.setContentsMargins(0, 0, 8, 0)
        _sa = QScrollArea(); _sa.setWidgetResizable(True)
        _sa.setFrameShape(QFrame.NoFrame)
        _sa.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        _sa.setWidget(_gw)
        self._multi_mengen_scroll = _sa          # b-Suite

        def _listen_hoehe():
            # AUS DEN ZEILEN GERECHNET, nicht aus `_gw.sizeHint()` (emm1010,
            # Nutzer-Bilder 23.11.2026: nach dem Haken "Build complete
            # ships" war die Liste leer). Zeilen, die in ein schon GEZEIGTES
            # Fenster kommen, sind bis zur naechsten Ereignisrunde versteckt
            # - das Layout zaehlt sie nicht, sizeHint war ~0 und die Liste
            # 4 px hoch (nachgestellt in b1010).
            _zh = max([sp.sizeHint().height() for sp in spins] or [24])
            _n = max(1, len(spins))
            _voll = _n * _zh + (_n - 1) * max(0, g.verticalSpacing()) + 4
            _sa.setMaximumHeight(_voll)
            _sa.setMinimumHeight(min(_voll, self._multi_mengen_listen_grenze(dlg)))
            # Wird die Liste KUERZER (Haken aus/an), zieht sich das Fenster
            # mit zusammen - sonst verteilt das Layout den freien Platz
            # zwischen die Zeilen (sein erstes Bild).
            QTimer.singleShot(0, lambda: self._multi_mengen_fenster_anpassen(dlg))
        spins = []
        _gezeigt = {"items": list(items)}

        def _fuellen(its):
            while g.count():
                _alt = g.takeAt(0).widget()
                if _alt is not None:
                    _alt.setParent(None)
                    _alt.deleteLater()
            del spins[:]
            _gezeigt["items"] = list(its)
            for _i, it in enumerate(its):
                # Kauf-Enden (emm859: kein Rezept / Faction auf Kaufen)
                # tragen ihr Etikett direkt in der Zeile.
                _zn = str(it["name"]) + (" " + t("(buy)")
                                         if it.get("kauf") else "")
                g.addWidget(QLabel(_zn), _i, 0)
                sp = QSpinBox(); sp.setRange(1, 100000000)
                sp.setGroupSeparatorShown(True); sp.setMinimumWidth(120)
                sp.setValue(max(1, int(it.get("vorgabe")
                                       or it.get("qty") or 1)))
                # Das Mausrad blaettert die Liste, es verstellt keine Menge.
                ohne_mausrad(sp)
                g.addWidget(sp, _i, 1)
                spins.append(sp)
            _listen_hoehe()

        self._multi_mengen_voll_cb = None       # b-Suite
        if voll_items:
            _vcb = QCheckBox(t("Build complete ships (ignore market)"))
            _vcb.setToolTip(t(
                "Off: only what is missing on the market of your trade hub. "
                "On: every ticked item with the full quantity for all ships - "
                "what is already on the market there is ignored."))
            _vcb.setChecked(bool(voll_an))
            _vcb.toggled.connect(
                lambda an: _fuellen(voll_items if an else items))
            v.addWidget(_vcb)
            self._multi_mengen_voll_cb = _vcb
        _fuellen(voll_items if (voll_items and voll_an) else items)
        v.addWidget(_sa)
        self._multi_mengen_hinweis_lbl = None   # b-Suite
        if hinweis:
            # GRAU UND DIREKT UNTER DER LISTE (emm951, Nutzer las die
            # orange Zeile als Warnung "ich muss das kaufen") - sie
            # erklaert nur das Etikett.
            _hl = QLabel(str(hinweis))
            _hl.setWordWrap(True)
            _hl.setStyleSheet(f"color:{theme.MUTED};")
            v.addWidget(_hl)
            self._multi_mengen_hinweis_lbl = _hl
        # GANZE DOCTRINE xN (emm857, Nutzer: "kann ich die anzahl der
        # ITems oder direktanzahl vom ganzen bundle nicht erhoehen oder
        # verringern"): EIN Faktor multipliziert beim Bestaetigen jede
        # Menge oben - zwei komplette Saetze = x2, ohne zehn Felder
        # einzeln anzufassen. (Im offenen Buendel ist der "Bundle:"-
        # Spinner seit 1.0.9 bewusst fest auf 1 - die Stueckzahl wohnt
        # je Endprodukt; hier beim Erstellen ist der Faktor der
        # richtige Hebel.)
        _fr = QHBoxLayout()
        _fr.addWidget(QLabel(t("Multiply all by:")))
        fakt = QSpinBox()
        fakt.setRange(1, 100000)
        fakt.setValue(1)
        fakt.setMaximumWidth(110)
        fakt.setToolTip(t(
            "Applied to every quantity above when you press Add."))
        _fr.addWidget(fakt)
        _fr.addStretch()
        v.addLayout(_fr)
        self._multi_mengen_faktor = fakt        # b-Suite
        row = QHBoxLayout(); row.addStretch()
        cancel = QPushButton(t("Cancel")); cancel.clicked.connect(dlg.reject)
        ok = QPushButton(" " + t("Add")); ok.setObjectName("Primary")
        ok.setIcon(icons.icon("plus")); ok.setDefault(True)
        ok.clicked.connect(dlg.accept)
        row.addWidget(cancel); row.addWidget(ok); v.addLayout(row)
        if spins:
            spins[0].setFocus(); spins[0].selectAll()
        self._multi_mengen_dlg = dlg            # b-Suite
        self._multi_mengen_spins = spins        # b-Suite
        if dlg.exec() != QDialog.Accepted:
            return None
        return [{"tid": int(it["tid"]), "name": str(it["name"]),
                 "qty": int(sp.value()) * max(1, int(fakt.value()))}
                for it, sp in zip(_gezeigt["items"], spins)]

    def _multi_enden_zu_plan(self, plan_id, items):
        """EIN ODER MEHRERE Enden an einen gespeicherten Plan haengen (auch
        aus einer Mehrfachauswahl, Bedienidee 1), SPEICHERN (es gibt kein
        offenes Fenster, das speichern koennte), Karten auffrischen und den
        Plan oeffnen. items = [{tid, name, qty|None, vorgabe, me?, te?,
        own_bpc?, own_bpc_runs?}]; fehlt eine Menge, fragt der Dialog."""
        if plan_id == self.OFFENER_PLAN:
            self._multi_offen_ungespeichert_zu(items)
            return
        plans = self.settings.get("bau_saved_plans", []) or []
        p = next((x for x in plans if x.get("id") == plan_id), None)
        if p is None or not self._multi_ende_anhaengbar(p):
            return
        items = [dict(x) for x in (items or [])]
        if not items:
            return
        # Eingefroren/reserviert/abgeschlossen: in eine KOPIE, das Original
        # bleibt (Nutzer 27.09.2026).
        _kopie = self._multi_braucht_kopie(p)
        _alt_label = str(p.get("label") or p.get("item_name") or "")
        if any(x.get("qty") is None for x in items):
            _m = self._multi_mengen_dialog(
                [x for x in items if x.get("qty") is None],
                t("Add to multi build plan"))
            if _m is None:
                return
            _it = iter(_m)
            for x in items:
                if x.get("qty") is None:
                    x["qty"] = next(_it)["qty"]
        neu = self._multi_kopie_von(p) if _kopie else p
        for x in items:
            neu = self._multi_ende_anhaengen(
                neu, int(x["tid"]), int(x["qty"]),
                me=x.get("me"), te=x.get("te"),
                own_bpc=bool(x.get("own_bpc", False)),
                own_bpc_runs=int(x.get("own_bpc_runs", 0) or 0))
        if _kopie:
            plans.append(neu)
            plan_id = neu["id"]
        else:
            for i, x in enumerate(plans):
                if x.get("id") == plan_id:
                    plans[i] = neu
                    break
        config.save_settings(self.settings)
        try:
            self._reload_saved_plans()
        except Exception as _re:
            self._log_exception("Multi-Bauplan: Karten nach Anhaengen", str(_re))
        if len(items) == 1:
            _msg = t("\u201e{name}\u201c \u00d7 {n} added to \u201e{plan}\u201c \u2013 "
                     "it is a bundle now.").format(
                         name=str(items[0]["name"]), n=int(items[0]["qty"]),
                         plan=str(neu.get("label") or ""))
        else:
            _msg = t("{n} end products added to \u201e{plan}\u201c.").format(
                n=len(items), plan=str(neu.get("label") or ""))
        if _kopie:
            _msg = t("Added to a copy of \u201e{plan}\u201c \u2013 the saved plan stays "
                     "unchanged. New plan: \u201e{neu}\u201c.").format(
                         plan=_alt_label, neu=str(neu.get("label") or ""))
        self._flash_tip(_msg)
        # IST GENAU DIESER PLAN SCHON OFFEN (Nutzer 27.09.2026: "hat man den
        # Multiplan offen und fuegt per Rechtsklick ein Endprodukt hinzu, wird
        # man gefragt, ob man ihn oeffnen moechte, dabei ist er ja schon
        # offen - bei No wird nichts hinzugefuegt"): das Ende kommt direkt
        # ins offene Fenster, ohne Frage und ohne Neu-Oeffnen.
        if self._multi_offen_einfuegbar(plan_id):
            self._multi_offen_einfuegen(items)
            return
        _offen_gleich = (plan_id is not None and self._offener_bauplan() is not None
                         and getattr(self, "_bd_open_plan_id", None) == plan_id)
        # ERST FRAGEN, DANN OEFFNEN (Nutzer 27.09.2026: "wenn der Plan nach
        # jedem Hinzufuegen geoeffnet wird, nervt das - das Oeffnen dauert
        # sehr lange, Multi-Bauplaene mehrere Minuten"). Gespeichert ist er
        # schon; "No" laesst ihn einfach zu. Ist er offen, aber noch ein
        # Einzelplan (oder eingefroren), muss das Fenster neu - dann ohne Frage.
        if not _offen_gleich and not self._multi_jetzt_oeffnen_fragen(
                str(neu.get("label") or "")):
            return
        # Lager des offenen Fensters mitnehmen (emm308)
        self._bd_bestand_pending = self._bd_bestand_mitnehmen()
        _d = self._offener_bauplan()
        if _d is not None:
            _d.close()
        self._multi_plan_oeffnen(neu, plan_id=plan_id)

    def _multi_jetzt_oeffnen_fragen(self, label):
        """Ja/Nein: den Plan nach dem Hinzufuegen jetzt oeffnen? Standard
        "No" - Enter oeffnet also nicht versehentlich einen langen Ladevorgang."""
        r = QMessageBox.question(
            self._tool_parent(), t("Multi build plan"),
            t("Open the multi build plan \u201e{plan}\u201c now?").format(plan=label),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        return r == QMessageBox.Yes

    @staticmethod
    def _multi_auswahl(tbl, row, lese):
        """MEHRFACHAUSWAHL einer Tabelle als [{tid, name, vorgabe}] (Bedienidee
        1). NUR wenn die angeklickte Zeile zur Auswahl gehoert und mehr als
        eine Zeile markiert ist - sonst [] (dann gilt das Einzel-Menue wie
        bisher). `lese(tbl, r)` liefert das dict einer Zeile oder None.
        Doppelte Items (gleiche type_id) zaehlen einmal."""
        try:
            # NUR SICHTBARE ZEILEN (emm708, Nutzer 25.10.2026: "my blueprints
            # selektiert immer noch mehr als angewaehlt" - Screenshot zeigte
            # "Add 9 selected", obwohl deutlich weniger markiert waren).
            # Qt behaelt die Markierung einer Zeile, wenn sie per
            # `setRowHidden` ausgeblendet wird - genau das macht jeder
            # Filter in diesen Tabellen (`_apply_bp_filter` in My
            # Blueprints, ebenso Scanner und Capital-Liste). Wer also
            # breit markierte und danach filterte, hatte unsichtbare
            # Zeilen weiter in der Auswahl und baute sie ahnungslos mit
            # in den Multi-Bauplan ein. Gemessen (6 markiert, 4 gefiltert:
            # gemeldet wurden 6, sichtbar waren 2).
            # HIER statt in den drei Aufrufern (Regel 9): bp_table,
            # b_table und b_cap_table haben alle Filter und damit alle
            # dasselbe Problem.
            rows = sorted({ix.row() for ix in tbl.selectionModel().selectedRows()
                           if not tbl.isRowHidden(ix.row())})
        except Exception:
            return []
        if row not in rows or len(rows) < 2:
            return []
        out, gesehen = [], set()
        for r in rows:
            x = lese(tbl, r)
            if x and int(x["tid"]) not in gesehen:
                gesehen.add(int(x["tid"]))
                out.append(x)
        return out if len(out) >= 2 else []

    def _multi_auswahl_menue(self, menu, auswahl):
        """Die zwei Eintraege fuer eine Mehrfachauswahl: "Add N selected to
        multi build plan >" (Untermenue wie beim Einzel-Item) und "New multi
        build plan from selection (N)". Gibt (aktionen, a_neu) zurueck."""
        n = len(auswahl)
        a_neu = menu.addAction(icons.icon("package"),
                               t("New multi build plan from selection ({n})").format(n=n))
        akt = self._multi_untermenue(
            menu, None, None,
            titel=t("Add {n} selected to multi build plan").format(n=n))
        return akt, a_neu

    def _multi_neu_aus_auswahl(self, items, hinweis=None, voll_items=None,
                               voll_an=False, plan_felder=None):
        """NEUER MULTI-BAUPLAN AUS EINER MEHRFACHAUSWAHL (Nutzer 26.09.2026,
        Bedienidee 1): mehrere Zeilen markieren -> Rechtsklick -> "New multi
        build plan from selection". Mengen im vorbefuellten Dialog, dann
        oeffnet das Buendel UNGESPEICHERT - gespeichert wird wie immer mit
        "Save build plan". Gleiche Items werden addiert
        (`_multi_ende_anhaengen`). Unter zwei verschiedenen Enden entsteht
        kein Buendel - dafuer gibt es "Open build plan"."""
        if len({int(x["tid"]) for x in ((voll_items if voll_an else items)
                                        or [])}) < 2:
            self._flash_tip(t("Select at least two different items for a multi "
                              "build plan."))
            return None
        if voll_items:
            _m = self._multi_mengen_dialog(items, t("New multi build plan"),
                                           hinweis=hinweis,
                                           voll_items=voll_items,
                                           voll_an=voll_an)
        else:
            _m = self._multi_mengen_dialog(items, t("New multi build plan"),
                                           hinweis=hinweis)
        if _m is None:
            return None
        if voll_items and len({int(x["tid"]) for x in _m}) < 2:
            self._flash_tip(t("Select at least two different items for a multi "
                              "build plan."))
            return None
        return self._multi_neu_aus_posten(_m, plan_felder=plan_felder)

    def _multi_neu_aus_posten(self, _m, plan_felder=None, label=None):
        """Aus fertigen Posten [{tid, name, qty}] ein UNGESPEICHERTES Buendel
        oeffnen - der Teil von `_multi_neu_aus_auswahl` NACH dem Mengen-
        Dialog, herausgeloest fuer "Build complete ships" im Doctrines-
        Reiter (emm1548): dort waehlt der Nutzer SCHIFFE, nicht Posten, und
        ein zweites Fenster mit hundert Zeilen waere das Gegenteil von
        "einfach". `label` = Name des Plans (sonst aus den Item-Namen)."""
        erst = _m[0]
        _me0, _te0 = self._multi_ende_me_te_vorgabe(int(erst["tid"]))
        e = {"type_id": int(erst["tid"]), "qty": int(erst["qty"]),
             "item_name": erst["name"],
             "me": _me0, "te": _te0,
             "label": label or self._multi_standard_name(
                 [{"item_name": x["name"]} for x in _m])}
        for x in _m[1:]:
            e = self._multi_ende_anhaengen(e, int(x["tid"]), int(x["qty"]))
        # PLAN-FELDER DES AUFRUFERS (emm951): der Doctrines-Reiter schaltet
        # damit "Buy end products that are cheaper" EIN (Nutzer-Vorgabe) -
        # sichtbar als Haken in der Endprodukte-Karte.
        e.update(plan_felder or {})
        # Lager des offenen Fensters mitnehmen (emm308)
        self._bd_bestand_pending = self._bd_bestand_mitnehmen()
        _d = self._offener_bauplan()
        if _d is not None:
            _d.close()
        self._multi_plan_oeffnen(e, plan_id=None)
        self._flash_tip(t("Multi build plan with {n} end products opened \u2013 "
                          "save it to keep it.").format(n=len(e.get("enden") or [])),
                        ms=getattr(self, "FLASH_LESEN_MS", 2000))
        return e

    def _plan_karten_menue(self, card, plan_id, pos):
        """RECHTSKLICK AUF EINE KARTE IN "MY BUILD PLANS" (Nutzer 26.09.2026,
        Bedienidee 3): "Add build plan..." haengt ein weiteres Endprodukt an
        DIESEN Plan (Suche oder gespeicherter Plan, wie der Knopf im
        Bauplan-Fenster) - ohne den Plan erst zu oeffnen. Reservierte und
        abgeschlossene Plaene: Eintrag gesperrt, mit Grund."""
        from PySide6.QtWidgets import QMenu
        plans = self.settings.get("bau_saved_plans", []) or []
        p = next((x for x in plans if x.get("id") == plan_id), None)
        if p is None:
            return
        menu = QMenu(card)
        a_open = menu.addAction(icons.icon("hammer"), t("Open"))
        a_add = menu.addAction(icons.icon("plus"), t("Add build plan\u2026"))
        if not self._multi_ende_anhaengbar(p):
            a_add.setEnabled(False)
            a_add.setText(t("Add build plan\u2026") + "  "
                          + t("(reserved or completed)"))
        elif str(plan_id) in self.buendel_mitglieder(self.settings):
            # Ein Buendel-Mitglied ist kein eigener Plan mehr (Entscheid C) -
            # das Ende gehoert an das Buendel, nicht an das Mitglied.
            a_add.setEnabled(False)
            a_add.setText(t("Add build plan\u2026") + "  "
                          + t("(part of a multi build plan)"))
        # UMBENENNEN (emm334, Nutzer 02.10.2026: "per Rechtsklick auf einen
        # Buildplan wuerde ich gerne Rename machen koennen"). Gesperrt, solange
        # GENAU dieser Plan im Bauplan-Fenster offen ist - dessen Speichern
        # sucht den Plan ueber den Namen und legte sonst ein Duplikat an.
        a_ren = menu.addAction(t("Rename\u2026"))
        if self._plan_offen_im_fenster(plan_id):
            a_ren.setEnabled(False)
            a_ren.setText(t("Rename\u2026") + "  " + t("(close the plan first)"))
        # AUS DEM GEWINN-TOTAL (emm343): ein Klick fuer den ganzen Plan,
        # beim Buendel alle Enden - dieselben Haken wie in der Uebersicht.
        _gk = self._gewinn_schluessel(p)
        _gaus = bool(_gk) and all(str(k) in self._gewinn_aus() for k in _gk)
        a_gew = menu.addAction(t("Include in profit total") if _gaus
                               else t("Exclude from profit total"))
        a_gew.setEnabled(bool(_gk))
        self._plan_karten_menu = menu            # b-Suite
        chosen = menu.exec(card.mapToGlobal(pos))
        if chosen is a_open:
            self._open_saved_plan(plan_id)
        elif chosen is a_add and a_add.isEnabled():
            self._plan_karte_ende_dazu(plan_id)
        elif chosen is a_ren and a_ren.isEnabled():
            self._plan_umbenennen(plan_id)
        elif chosen is a_gew and a_gew.isEnabled():
            self._gewinn_schalten(_gk, _gaus)

    def _plan_offen_im_fenster(self, plan_id):
        """Ist GENAU dieser gespeicherte Plan gerade im Bauplan-Fenster offen?"""
        dlg = getattr(self, "_bd_dialog", None)
        try:
            offen = dlg is not None and dlg.isVisible()
        except RuntimeError:
            offen = False
        return bool(offen) and getattr(self, "_bd_open_plan_id", None) == plan_id

    def _plan_umbenennen(self, plan_id, neu=None):
        """Namen eines gespeicherten Plans aendern (emm334). Nur `label` -
        Endprodukt, Menge, Schnappschuss und Zuordnungen haengen an der id.
        Leer, unveraendert oder schon von einem ANDEREN Plan belegt -> nichts
        (Speichern im Fenster findet Plaene ueber den Namen). `neu` nur fuer
        die b-Suite, sonst fragt ein Eingabefeld. -> True, wenn umbenannt."""
        plans = self.settings.get("bau_saved_plans", []) or []
        p = next((x for x in plans if x.get("id") == plan_id), None)
        if p is None or self._plan_offen_im_fenster(plan_id):
            return False
        alt = str(p.get("label") or "")
        if neu is None:
            from PySide6.QtWidgets import QInputDialog
            neu, ok = QInputDialog.getText(
                self._tool_parent(), t("Rename build plan"),
                t("New name of the build plan:"), text=alt)
            if not ok:
                return False
        neu = config.plan_name_bereinigen(str(neu or ""))
        if not neu or neu == alt:
            return False
        if any(x.get("label") == neu for x in plans if x.get("id") != plan_id):
            self._flash_tip(t("A build plan named \u201e{name}\u201c already "
                              "exists \u2013 choose another name.").format(name=neu))
            return False
        p["label"] = neu
        config.save_settings(self.settings)
        self._reload_saved_plans()
        self._flash_tip(t("Renamed to \u201e{name}\u201c \u2713").format(name=neu))
        return True

    def _plan_karte_ende_dazu(self, plan_id):
        """"Add build plan..." einer Karte: Endprodukt waehlen (derselbe Dialog
        wie im Bauplan-Fenster, ohne den Plan selbst in der Liste) und an den
        gespeicherten Plan haengen - gespeichert, Karten neu, Plan offen."""
        wahl = self._multi_ende_waehlen(ausser=plan_id)
        if not wahl:
            return
        self._multi_enden_zu_plan(plan_id, [{
            "tid": int(wahl["tid"]), "name": str(wahl["name"]),
            "qty": int(wahl["qty"]), "me": wahl.get("me"), "te": wahl.get("te"),
            "own_bpc": bool(wahl.get("own_bpc", False)),
            "own_bpc_runs": int(wahl.get("own_bpc_runs", 0) or 0)}])

    def _multi_ende_waehlen(self, ausser=None):
        """Kleiner Dialog "Endprodukt hinzufuegen": Item-Suche (dieselbe
        Liste wie "Neuer Bauplan") + Menge. Gibt (tid, name, qty) oder None."""
        from PySide6.QtWidgets import QComboBox, QDialog
        pairs = getattr(self, "_build_picker_pairs", None)
        if not pairs:
            self._flash_tip(t("Run \u201eLoad SDE\u201c first."))
            return None
        dlg = QDialog(self._tool_parent()); dlg.setWindowTitle(t("Add end product"))
        dlg.setMinimumWidth(440)
        v = QVBoxLayout(dlg); v.setContentsMargins(18, 16, 18, 16); v.setSpacing(10)
        v.addWidget(QLabel(t("Search blueprint / item:")))
        cb = QComboBox(); cb.setEditable(True); cb.setMinimumHeight(34)
        cb.setInsertPolicy(QComboBox.NoInsert)
        cb.addItems([_nm for _nm, _tid in pairs])       # emm1769: ein Zug
        cb.setCurrentIndex(-1); cb.setEditText("")
        # (emm1297) nur Namen, die so beginnen - derselbe Completer wie im
        # Auswahlfenster "New build plan".
        from .mw_basis import namens_completer, picker_hinweis, picker_treffer
        cb.setCompleter(namens_completer([_nm for _nm, _tid in pairs], cb))
        v.addWidget(cb)
        hinweis = QLabel(""); hinweis.setWordWrap(True); hinweis.hide()
        hinweis.setStyleSheet(f"color:{theme.AMBER}; font-size:13px;")
        v.addWidget(hinweis)
        self._picker_feld, self._picker_hinweis = cb, hinweis     # b-Suite
        _zr = QHBoxLayout(); _zr.addWidget(QLabel(t("Quantity")))
        menge = QSpinBox(); menge.setRange(1, 100000000); menge.setValue(1)
        menge.setGroupSeparatorShown(True)
        _zr.addWidget(menge); _zr.addStretch(); v.addLayout(_zr)
        # ODER EIN GESPEICHERTER BAUPLAN (Nutzer 26.09.2026: "ja unbedingt,
        # aber nur nicht eingefrorene, nicht reservierte Plaene"): Menge,
        # ME/TE und "Eigene BPC" kommen dann aus dem Plan; der Plan selbst
        # bleibt bestehen. Buendel stehen nicht drin (ein Buendel in ein
        # Buendel gibt es nicht).
        _mitgl = self.buendel_mitglieder(self.settings)
        plaene = [p for p in (self.settings.get("bau_saved_plans", []) or [])
                  if self._multi_ende_anhaengbar(p) and not self._multi_ist_plan(p)
                  and str(p.get("id")) not in _mitgl
                  and (ausser is None or p.get("id") != ausser)]
        v.addWidget(QLabel(t("\u2026 or take a saved build plan (open, not reserved):")))
        pb = QComboBox(); pb.setMinimumHeight(34)
        pb.addItem(t("(none \u2013 use the search above)"), None)
        for p in plaene:
            pb.addItem(f"{p.get('label') or p.get('item_name')}  \u00b7  "
                       f"{p.get('item_name')} \u00d7 {int(p.get('qty') or 1)}", p.get("id"))
        pb.setEnabled(bool(plaene))
        v.addWidget(pb)
        row = QHBoxLayout(); row.addStretch()
        cancel = QPushButton(t("Cancel")); cancel.clicked.connect(dlg.reject)
        ok = QPushButton(" " + t("Add")); ok.setObjectName("Primary")
        ok.setIcon(icons.icon("plus"))
        row.addWidget(cancel); row.addWidget(ok); v.addLayout(row)
        wahl = {}

        def _ok():
            _pid = pb.currentData()
            if _pid is not None:
                p = next((x for x in plaene if x.get("id") == _pid), None)
                if p is None:
                    return
                wahl["w"] = {"tid": int(p["type_id"]),
                             "name": str(p.get("item_name") or p.get("label")),
                             "qty": int(p.get("qty") or 1),
                             "me": int(p.get("me", 0) or 0), "te": int(p.get("te", 0) or 0),
                             "own_bpc": bool(p.get("own_bpc", False)),
                             "own_bpc_runs": int(p.get("own_bpc_runs", 0) or 0),
                             "plan_id": _pid}
                dlg.accept()
                return
            _fund = picker_treffer(pairs, cb.currentText())       # emm1790
            if _fund is None:
                hinweis.setText(picker_hinweis(pairs)); hinweis.show()
                return
            name, tid = _fund
            wahl["w"] = {"tid": int(tid), "name": name, "qty": int(menge.value())}
            dlg.accept()
        ok.clicked.connect(lambda _c=False: _ok())
        cb.lineEdit().returnPressed.connect(_ok)
        self._multi_ende_dialog = dlg          # b-Suite greift zu
        self._multi_ende_dialog_plaene = pb    # b-Suite liest die Planliste
        if dlg.exec() != QDialog.Accepted:
            return None
        return wahl.get("w")

    def _multi_offenen_plan_eintrag(self):
        """Der OFFENE Plan als Eintrag - Einzelplan oder Buendel, gespeichert
        oder nicht - so, wie das Fenster ihn gerade zeigt (Menge, ME/TE,
        Eigene BPC, Enden). Basis ist der gespeicherte Eintrag, falls es
        einen gibt (Haken, Blacklist, Decryptoren bleiben erhalten)."""
        plan_id = getattr(self, "_bd_open_plan_id", None)
        plans = self.settings.get("bau_saved_plans", []) or []
        e = dict(next((x for x in plans if x.get("id") == plan_id), None) or {}) \
            if plan_id is not None else {}
        _tid = int(getattr(self, "_bd_type", 0) or 0)
        if _tid == industry.BUENDEL_ID:
            e.update(self._multi_eintrag_felder(existing=e or None))
            e["type_id"] = industry.BUENDEL_ID
        else:
            e.update({"type_id": _tid,
                      "qty": int(getattr(self, "_bd_qty", 1) or 1),
                      "me": int(getattr(self, "_bd_me", 0) or 0),
                      "te": int(getattr(self, "_bd_te", 0) or 0),
                      "own_bpc": bool(getattr(self, "_bd_own_bpc", False)),
                      "own_bpc_runs": int(getattr(self, "_bd_own_bpc_runs", 0) or 0)})
        # DIE BAU-ODER-KAUF-WAHL DES FENSTERS GEHOERT DAZU (emm317, Nutzer
        # 01.10.2026: "Multibauplan ignoriert die Production Depth"): wer das
        # Fenster ueber diesen Eintrag neu oeffnet (Ende anhaengen, Kopie),
        # behaelt Fertigungstiefe, "Ignore cost" und "Use what you have" so,
        # wie sie gerade stehen - nicht den Stand des letzten Speicherns.
        e["owned_bp"] = (list(self._bd_owned_bp)
                         if getattr(self, "_bd_owned_bp", None) is not None else None)
        e["force"] = bool(getattr(self, "_bd_force", False))
        e["prefer_build_if_owned"] = bool(getattr(self, "_bd_prefer_owned", False))
        e["stock_paid"] = bool(self._bestand_bezahlt())          # emm1199
        e["inv_sicherheit"] = self._bd_inv_confidence()          # emm1612
        # (emm1446) DIE EINKAUFSART DES OFFENEN FENSTERS: "Add end product"
        # schliesst und oeffnet das Fenster neu - ohne das Feld kam ein
        # Buy-Plan still als Sofortkauf zurueck.
        e["kauf_modus"] = ("buy" if getattr(self, "_bd_buy_ansicht", False)
                           else "")
        if not e.get("label"):
            _d = self._offener_bauplan()
            _titel = str(_d.windowTitle() if _d is not None else "")
            e["label"] = (_titel.split("\u2013", 1)[1].strip() if "\u2013" in _titel
                          else str(getattr(self, "_bd_name", "") or ""))
        e.setdefault("item_name", e["label"])
        return e

    def _multi_ende_hinzufuegen_offen(self):
        """Knopf "+ Add end product" im Bauplan-Fenster: Item waehlen, an den
        OFFENEN Plan haengen (ein Einzelplan wird dabei zum Buendel), Fenster
        mit dem neuen Stand neu oeffnen. Gespeichert wird mit "Save build
        plan". Eingefroren -> wird aufgetaut (der Schnappschuss passt nicht
        mehr), Hinweis dazu. Reserviert oder abgeschlossen -> nur ein Hinweis
        (Nutzer 26.09.2026: "kann aber keinen Multiplan erstellen")."""
        plan_id = getattr(self, "_bd_open_plan_id", None)
        plans = self.settings.get("bau_saved_plans", []) or []
        gesp = next((x for x in plans if x.get("id") == plan_id), None) \
            if plan_id is not None else None
        # Gespeichert und eingefroren/reserviert/abgeschlossen (oder das
        # Fenster selbst eingefroren): KOPIE statt Umbau (Nutzer 27.09.2026).
        _kopie = self._multi_braucht_kopie(gesp) or bool(getattr(self, "_bd_frozen", None))
        wahl = self._multi_ende_waehlen()
        if not wahl:
            return
        tid, name, qty = int(wahl["tid"]), str(wahl["name"]), int(wahl["qty"])
        # OFFENES BUENDEL: direkt hinein, Fenster bleibt (Nutzer 27.09.2026:
        # "an einem offenen Multiplan arbeiten und gleichzeitig Endprodukte
        # hinzufuegen und loeschen, ohne Uebergaenge").
        if not _kopie and self._multi_offen_einfuegbar(plan_id, auch_ungespeichert=True):
            self._multi_offen_einfuegen([dict(wahl)])
            self._flash_tip(t("\u201e{name}\u201c \u00d7 {n} added \u2013 save the plan to "
                              "keep it.").format(name=name, n=qty))
            return
        _basis = self._multi_offenen_plan_eintrag()
        _alt_label = str(_basis.get("label") or "")
        if _kopie:
            # NEUES, noch ungespeichertes Fenster mit der Kopie - der
            # gespeicherte Plan bleibt, wie er ist.
            _basis = self._multi_kopie_von(_basis)
        eintrag = self._multi_ende_anhaengen(
            _basis, tid, qty,
            me=wahl.get("me"), te=wahl.get("te"),
            own_bpc=bool(wahl.get("own_bpc", False)),
            own_bpc_runs=int(wahl.get("own_bpc_runs", 0) or 0))
        # Lager des offenen Fensters mitnehmen (emm308)
        self._bd_bestand_pending = self._bd_bestand_mitnehmen()
        _d = self._offener_bauplan()
        if _d is not None:
            _d.close()
        self._multi_plan_oeffnen(eintrag, plan_id=None if _kopie else plan_id)
        if _kopie:
            self._flash_tip(t("\u201e{name}\u201c \u00d7 {n} added to a copy of \u201e{plan}\u201c "
                              "\u2013 the saved plan stays unchanged. Save the copy to "
                              "keep it.").format(name=name, n=qty, plan=_alt_label))
        else:
            self._flash_tip(t("\u201e{name}\u201c \u00d7 {n} added \u2013 save the plan to "
                              "keep it.").format(name=name, n=qty))

    def _multi_offen_ungespeichert(self):
        """Label des offenen Bauplan-Fensters, wenn es NICHT gespeichert und
        nicht eingefroren ist - sonst None. Genau dieses Fenster bietet das
        Untermenue als erstes Ziel an (Nutzer 29.09.2026: "einen Plan oeffnen
        ohne Speichern, einen anderen hinzufuegen, dann hat man einen offenen
        Multiplan, den man DANN speichert - sonst erstellt man immer ein
        Duplikat")."""
        if self._offener_bauplan() is None:
            return None
        if getattr(self, "_bd_open_plan_id", None) is not None:
            return None
        if getattr(self, "_bd_frozen", None):
            return None
        if not int(getattr(self, "_bd_type", 0) or 0):
            return None
        try:
            return str(self._multi_offenen_plan_eintrag().get("label") or "")
        except Exception:
            return str(getattr(self, "_bd_name", "") or "")

    def _multi_offen_ungespeichert_zu(self, items):
        """Enden an den OFFENEN, ungespeicherten Plan haengen - NICHTS wird
        gespeichert. Ein offenes Buendel nimmt sie direkt auf (Fenster
        bleibt); ein Einzelplan wird zum Buendel und das Fenster oeffnet
        ungespeichert neu - derselbe Weg wie der Knopf "+ Add build plan"
        im Fenster. Gespeichert wird danach mit "Save build plan", EINMAL."""
        if self._multi_offen_ungespeichert() is None:
            return
        items = [dict(x) for x in (items or [])]
        if not items:
            return
        if any(x.get("qty") is None for x in items):
            _m = self._multi_mengen_dialog(
                [x for x in items if x.get("qty") is None],
                t("Add to multi build plan"))
            if _m is None:
                return
            _it = iter(_m)
            for x in items:
                if x.get("qty") is None:
                    x["qty"] = next(_it)["qty"]
        if len(items) == 1:
            _msg = t("„{name}“ × {n} added – save the plan to "
                     "keep it.").format(name=str(items[0]["name"]), n=int(items[0]["qty"]))
        else:
            _msg = t("{n} end products added – save the plan to keep it.").format(
                n=len(items))
        if self._multi_offen_einfuegbar(None, auch_ungespeichert=True):
            self._multi_offen_einfuegen(items)
            self._flash_tip(_msg)
            return
        _neu_e = self._multi_offenen_plan_eintrag()
        for x in items:
            _neu_e = self._multi_ende_anhaengen(
                _neu_e, int(x["tid"]), int(x["qty"]),
                me=x.get("me"), te=x.get("te"),
                own_bpc=bool(x.get("own_bpc", False)),
                own_bpc_runs=int(x.get("own_bpc_runs", 0) or 0))
        # Lager des offenen Fensters mitnehmen (emm308)
        self._bd_bestand_pending = self._bd_bestand_mitnehmen()
        _d = self._offener_bauplan()
        if _d is not None:
            _d.close()
        self._multi_plan_oeffnen(_neu_e, plan_id=None)   # ungespeichert
        self._flash_tip(_msg)

    def _multi_untermenue(self, menu, tid, name, titel=None):
        """Untermenue "Add to multi build plan >": ein Eintrag je gespeichertem Plan,
        der ein Ende annehmen darf (s. _multi_ende_anhaengbar) - seit
        27.09.2026 JEDER; eingefrorene, reservierte und abgeschlossene bekommen
        das Ende in einer Kopie (_multi_braucht_kopie). Gibt {Action:
        plan_id} zurueck; der Aufrufer prueft `chosen` dagegen."""
        aktionen = {}
        # Mitglieder eines Buendels sind KEINE eigenen Plaene mehr (Entscheid
        # C) - sie stehen nicht in der Liste (Nutzer-Screenshot 26.09.2026:
        # Ametat II / Flycatcher / Stork aus Multiplan 1 wurden angeboten).
        _mitgl = self.buendel_mitglieder(self.settings)
        plans = [p for p in (self.settings.get("bau_saved_plans", []) or [])
                 if self._multi_ende_anhaengbar(p) and str(p.get("id")) not in _mitgl]
        sub = menu.addMenu(icons.icon("package"), titel or t("Add to multi build plan"))
        # DER OFFENE, UNGESPEICHERTE PLAN ZUERST (Nutzer 29.09.2026): so
        # entsteht ein Multiplan, ohne erst Einzelplaene zu speichern (die
        # beim Speichern einfrieren und dann nur noch als Kopie taugen).
        _offen_lbl = self._multi_offen_ungespeichert()
        if _offen_lbl is not None:
            a = sub.addAction(icons.icon("plus"), t(
                "Open build plan „{plan}“ (not saved yet)").format(plan=_offen_lbl))
            _f = a.font()
            _f.setBold(True)
            a.setFont(_f)
            aktionen[a] = self.OFFENER_PLAN
            if plans:
                sub.addSeparator()
        if not plans and _offen_lbl is not None:
            return aktionen
        if not plans:
            # KEIN STILLES VERSCHWINDEN (Nutzer 26.09.2026: "Rechtsklick-
            # Funktion ist weg" - alle seine Plaene waren eingefroren,
            # reserviert, abgeschlossen oder Buendel-Mitglieder). Der
            # Eintrag bleibt und sagt, warum er leer ist.
            _leer = sub.addAction(t("(no saved build plan yet)"))
            _leer.setEnabled(False)
            return aktionen
        # MULTIPLAENE ZUERST UND FETT (Nutzer 27.09.2026: "bestehende
        # Multiplaene hervorheben und ganz oben anzeigen, in Fett"). Danach
        # ein Trennstrich, dann die Einzelplaene - jeweils in der Reihenfolge
        # von "Meine Bauplaene".
        _multi = [p for p in plans if self._multi_ist_plan(p)]
        _einzel = [p for p in plans if not self._multi_ist_plan(p)]
        for p in _multi + _einzel:
            if p is (_einzel[0] if _einzel else None) and _multi:
                sub.addSeparator()
            _lbl = str(p.get("label") or p.get("item_name") or p.get("id"))
            if self._multi_ist_plan(p):
                _lbl += "  \u00b7 " + t("bundle, {n} end products").format(
                    n=len(p.get("enden") or []))
            a = sub.addAction(_lbl)
            if self._multi_ist_plan(p):
                _f = a.font()
                _f.setBold(True)
                a.setFont(_f)
            aktionen[a] = p.get("id")
        return aktionen

    # ------------------------------------------------------ Vorschlag
    VORSCHLAG_RECHNEN = 40      # "Gemeinsam %" nur fuer die besten 40 (Rechenzeit)

    def _multi_vorschlag_daten(self):
        """(Kandidaten, Plan-Marge, Techs, Fehlergrund) fuer den OFFENEN Plan -
        rein aus gemerkten Daten (My Blueprints + Fenster), ohne Netz."""
        econ = (getattr(self, "_bp_econ_stand", None) or {}).get("profit_by_bp")
        if not econ:
            return [], None, set(), "keine_bp"
        plan = (getattr(self, "_bd_plan_ref", None) or {}).get("plan") or {}
        typ = int(getattr(self, "_bd_type", 0) or 0)
        enden = ([int(t) for t, _q in (getattr(self, "_bd_buendel_enden", None) or [])]
                 if typ == industry.BUENDEL_ID else [typ])
        catmap = industry.item_category_map() or {}
        from .mw_helpers import vorschlag_tech, vorschlag_kandidaten
        techs = {vorschlag_tech((catmap.get(t) or (None, None, None))[2])
                 for t in enden if t}
        marge = getattr(self, "_bd_marge_stand", None)
        return (vorschlag_kandidaten(econ, techs, set(enden), marge),
                marge, techs, None if plan else "kein_plan")

    def _multi_vorschlag_fenster(self):
        """MULTIPLAN-VORSCHLAG (Nutzer 30.09.2026): "ein Fenster, das aussieht
        wie Meine Baupläne, einfach in klein ... per Rechtsklick zu Multiplan
        hinzufuegen". Kandidaten aus der Wirtschaftlichkeit von My Blueprints
        (gleiche Tech-Stufe, eigene Blaupausen, Marge >= Plan-Marge);
        "Gemeinsam %" = Anteil des Einkaufswerts, den der Plan auch kauft
        (im Hintergrund, fuer die besten VORSCHLAG_RECHNEN)."""
        from PySide6.QtWidgets import QDialog
        from .mw_basis import kopier_menue, kontext_menue
        from .mw_helpers import synergie
        from .. import workers as _wk
        kand, marge, techs, grund = self._multi_vorschlag_daten()
        names = dict((getattr(self, "_bp_econ_stand", None) or {}).get("names") or {})
        # NAMEN DER PRODUKTE (Nutzer 30.09.2026, Screenshot "nur Nummern in
        # diesem Fenster"): `names` von My Blueprints kennt nur die
        # BLAUPAUSEN. Erst Plan-Namen und Namens-Cache, der Rest kommt im
        # Hintergrund per ESI (`_fehlende_namen`).
        names.update(getattr(self, "_bd_names_ref", None) or {})
        _fehlende_namen = [k["tid"] for k in kand if not names.get(k["tid"])]
        if _fehlende_namen:
            try:
                from .. import store as _st
                names.update(_st.cached_names(_fehlende_namen) or {})
            except Exception as _ne:
                self._log_exception("Multiplan-Vorschlag: Namen", str(_ne))
            _fehlende_namen = [x for x in _fehlende_namen if not names.get(x)]
        dlg = QDialog(self._tool_parent())   # emm353: ueber dem Bauplan, nicht dahinter
        dlg.setWindowTitle(t("Suggestions for this plan"))
        dlg.resize(820, 520)
        lay = QVBoxLayout(dlg)
        info = QLabel("")
        info.setWordWrap(True)
        lay.addWidget(info)
        tbl = QTableWidget(0, 7)
        tbl.setHorizontalHeaderLabels(
            [t("End product"), t("Margin") + " (%)", t("Profit/unit"),
             t("Build cost/unit"), t("ISK/h"), t("Shared") + " (%)",
             t("Shared ISK")])
        tbl.verticalHeader().setVisible(False)
        # GEMEINSAM = ALLES, WAS DEIN PLAN SELBST BAUT (emm1052, ersetzt
        # emm451 "nur Reaktionen") - Komponenten und Reaktionen, nach der
        # Production depth des Plans, fuer Plan UND Kandidat.
        for _c in (5, 6):
            _sh = tbl.horizontalHeaderItem(_c)
            if _sh is not None:
                _sh.setToolTip(t("Part of this item made from components and "
                                 "reactions your plan builds itself (at its "
                                 "production depth) \u2013 the more is shared, "
                                 "the smaller the material list stays. Shared "
                                 "ISK = that value per unit; the list is sorted "
                                 "by it."))
        tbl.setEditTriggers(QTableWidget.NoEditTriggers)
        tbl.setSelectionBehavior(QTableWidget.SelectRows)
        tbl.setSelectionMode(QTableWidget.ExtendedSelection)
        # ITEM-BILDER (emm548, Nutzer 13.10.2026: "suggested products fuer
        # diesen build plan hat keine Bilder mehr der products"). GEMESSEN im
        # Quelltext: die Spalte hatte nie eines - sie entstand als nackter
        # QTableWidgetItem. Geholt wird wie in jeder anderen Tabelle ueber
        # `_table_icon` (NUR aus dem Cache, kein HTTP im Dialog-Aufbau - das
        # kostete beim Bauplan einmal 62 % der Oeffnungszeit) plus EIN
        # Hintergrund-Nachtrag.
        tbl.setIconSize(QSize(20, 20))
        hh = tbl.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Stretch)
        for c in range(1, 7):
            hh.setSectionResizeMode(c, QHeaderView.ResizeToContents)
        lay.addWidget(tbl)
        self._bd_vorschlag_dlg = dlg          # fuer die b-Suite
        self._bd_vorschlag_tbl = tbl
        self._bd_vorschlag_lade_btn = None
        if grund == "keine_bp":
            info.setText(t("Load your blueprints in \u201eMy Blueprints\u201c first "
                           "\u2013 the suggestions come from their profit calculation."))
            # LADEN DIREKT VON HIER (Nutzer 03.10.2026: "ja gerne" auf den
            # Vorschlag): My Blueprints laedt im Hintergrund, danach geht das
            # Fenster an derselben Stelle mit den Vorschlaegen neu auf.
            lade = QPushButton(t("Load blueprints"))
            lade.setIcon(icons.icon("refresh"))
            lade.setStyleSheet(theme.amber_rahmen_knopf())
            lay.insertWidget(1, lade, 0, Qt.AlignLeft)
            self._bd_vorschlag_lade_btn = lade      # fuer die b-Suite

            def _fertig(ok, msg=""):
                if getattr(self, "_bd_vorschlag_dlg", None) is not dlg:
                    return                          # Fenster inzwischen zu/ersetzt
                if not ok:
                    lade.setEnabled(True)
                    lade.setText(t("Load blueprints"))
                    info.setText(t("\u26a0 Error while loading: ") + str(msg))
                    return
                _pos = dlg.pos()
                dlg.close()
                neu = self._multi_vorschlag_fenster()
                neu.move(_pos)

            def _laden():
                lade.setEnabled(False)
                lade.setText(t("Loading blueprints \u2026"))
                self._bp_geladen_rueckrufe = (
                    list(getattr(self, "_bp_geladen_rueckrufe", None) or []) + [_fertig])
                self._reload_my_blueprints(overlay=False)
            lade.clicked.connect(lambda: _laden())
        elif not kand:
            info.setText(t("No end product of your blueprints fits: same tech level "
                           "({tech}), profitable and a margin of at least {m} %."
                           ).format(tech=", ".join(sorted(techs)) or "\u2013",
                                    m=f"{marge:.1f}" if marge is not None else "\u2013"))
        else:
            info.setText(t("{n} end products from your blueprints, tech level {tech}, "
                           "margin at least {m} % (this plan) \u2013 so the bundle "
                           "margin cannot drop. Right-click adds them to this plan."
                           ).format(n=len(kand), tech=", ".join(sorted(techs)),
                                    m=f"{marge:.1f}" if marge is not None else "\u2013"))
        tbl.setSortingEnabled(False)
        tbl.setRowCount(len(kand))
        for r, k in enumerate(kand):
            it = QTableWidgetItem(str(names.get(k["tid"]) or f"#{k['tid']}"))
            _ic0 = self._table_icon(k["tid"])
            if _ic0 is not None:
                it.setIcon(_ic0)
            it.setData(Qt.UserRole, k["tid"])
            it.setData(Qt.UserRole + 1, int(k.get("opt_qty") or 1))
            tbl.setItem(r, 0, it)
            _mi = NumericItem(f"{k['marge']:+.1f} %", k["marge"])
            _mi.setForeground(QColor(theme.GREEN))
            tbl.setItem(r, 1, _mi)
            tbl.setItem(r, 2, NumericItem(isk(k["profit"], suffix=False), k["profit"]))
            tbl.setItem(r, 3, NumericItem(isk(k["cost"], suffix=False), k["cost"]))
            _ih = k.get("isk_h")
            tbl.setItem(r, 4, NumericItem(isk(_ih, suffix=False) if _ih else "\u2014",
                                          float(_ih or 0)))
            tbl.setItem(r, 5, NumericItem("\u2026", -1.0))
            tbl.setItem(r, 6, NumericItem("\u2026", -1.0))
        tbl.setSortingEnabled(True)

        def _icons_nach():
            """Nach dem Hintergrund-Lauf die neu geholten Bilder eintragen.

            Nur fuer GENAU dieses Fenster - ein zweites Vorschlags-Fenster
            haette sonst die Zeilen des alten umgeschrieben (dieselbe
            Sperre wie in `done`)."""
            if getattr(self, "_bd_vorschlag_tbl", None) is not tbl:
                return
            for _r in range(tbl.rowCount()):
                _it = tbl.item(_r, 0)
                if _it is None:
                    continue
                try:
                    _ic = self._table_icon(int(_it.data(Qt.UserRole)))
                except Exception:
                    _ic = None
                if _ic is not None:
                    _it.setIcon(_ic)
        self._icon_prefetch_pending(_icons_nach)

        def _zeilen_items(row):
            rows = sorted({ix.row() for ix in tbl.selectionModel().selectedRows()})
            if row not in rows:
                rows = [row]
            out = []
            for r in rows:
                it = tbl.item(r, 0)
                if it is None:
                    continue
                out.append({"tid": int(it.data(Qt.UserRole)), "name": it.text(),
                            "qty": None, "vorgabe": int(it.data(Qt.UserRole + 1) or 1)})
            return out

        def _menue(pos):
            r = tbl.rowAt(pos.y())
            if r < 0:
                return
            items = _zeilen_items(r)
            m = kontext_menue(tbl)
            a = m.addAction(icons.icon("package"),
                            t("Add to this build plan ({n})").format(n=len(items)))
            if m.exec(tbl.viewport().mapToGlobal(pos)) is a:
                self._multi_vorschlag_hinzufuegen(items)
        kopier_menue(tbl, _menue)

        # "Gemeinsam %" im Hintergrund fuer die besten Kandidaten - ueber
        # ALLES, was der Plan benutzt (gebaut, gekauft, aus dem Bestand),
        # nicht nur ueber seine Einkaufsliste (emm450, `synergie_anteil`).
        _pl0 = (getattr(self, "_bd_plan_ref", None) or {}).get("plan") or {}
        # emm1052: gemeinsam = ALLES, was der Plan selbst baut (Komponenten
        # UND Reaktionen), ohne seine Endprodukte - EINE Stelle in mw_helpers.
        from .mw_helpers import vorschlag_plan_items
        _typ0 = int(getattr(self, "_bd_type", 0) or 0)
        _enden0 = ([int(_e) for _e, _q in (getattr(self, "_bd_buendel_enden", None) or [])]
                   if _typ0 == industry.BUENDEL_ID else [_typ0])
        plan_items = vorschlag_plan_items(_pl0.get("build_runs"), _enden0)
        _vnamen = dict(getattr(self, "_bd_names_ref", None) or {})
        pm = dict(getattr(self, "_bd_pricemap", None) or {})
        # Dieselben Plan-Optionen wie das Fenster (Strukturen, ME, Tiefe) -
        # nur ohne Bestand: gefragt ist, was der Kandidat EINKAUFEN wuerde.
        _opts = dict(getattr(self, "_bd_opts", None) or {})
        _opts.pop("stock", None)
        _opts["invention"] = True
        _liste = [k["tid"] for k in kand[:self.VORSCHLAG_RECHNEN]]

        def job():
            _namen = {}
            if _fehlende_namen:
                try:
                    _namen = esi.resolve_names(_fehlende_namen) or {}
                except Exception:
                    _namen = {}
            rec = industry.recipes_cached() if _liste else None
            out = {}
            for tid in _liste:
                try:
                    bpi = rec.product_to_bp.get(tid)
                    n = int(bpi[2]) if bpi and len(bpi) >= 3 and bpi[2] else 1
                    def _mats(t0, _rec=rec):
                        b = _rec.product_to_bp.get(t0)
                        if not b:
                            return None
                        m = _rec.bp_materials.get((b[0], b[1]))
                        return (m, b[2] if len(b) >= 3 else 1) if m else None
                    # DIESELBE PRODUCTION DEPTH FUER DEN KANDIDATEN (emm451):
                    # `never_build` des Plans kennt nur SEINE Items - die
                    # Regel wird hier fuer die Kette des Kandidaten angewandt.
                    _o = dict(_opts)
                    try:
                        _ids, _st = set(), [tid]
                        while _st:
                            _x = _st.pop()
                            if _x in _ids:
                                continue
                            _ids.add(_x)
                            _mx = _mats(_x)
                            if _mx:
                                _st.extend(int(m) for m, _q in _mx[0])
                        _grp = industry.group_names(list(_ids)) or {}
                        _o["never_build"] = (set(_o.get("never_build") or ())
                                             | set(self._bau_cant_build(
                                                 list(_ids), _grp,
                                                 rec.reaction_products, _vnamen,
                                                 tid, recipes=rec) or ()))
                    except Exception as _nbe:
                        self._log_exception("Multiplan-Vorschlag: Tiefe",
                                            str(_nbe))
                    pl = industry.production_plan(tid, n, pm.get, rec, _o)
                    out[tid] = synergie(
                        tid, _mats, (pl.get("build_runs") or {}).keys(),
                        plan_items, pm.get)
                except Exception:
                    out[tid] = None
            return {"gemeinsam": out, "namen": _namen}

        def done(erg):
            if getattr(self, "_bd_vorschlag_tbl", None) is not tbl:
                return
            res = (erg or {}).get("gemeinsam") or {}
            _nm = (erg or {}).get("namen") or {}
            tbl.setSortingEnabled(False)
            for r in range(tbl.rowCount()):
                it = tbl.item(r, 0)
                if it is None:
                    continue
                tid = int(it.data(Qt.UserRole))
                if _nm.get(tid):
                    it.setText(str(_nm[tid]))
                if not _liste:
                    continue
                if tid not in res or res.get(tid) is None:
                    tbl.setItem(r, 5, NumericItem("\u2014", -1.0))
                    tbl.setItem(r, 6, NumericItem("\u2014", -1.0))
                    continue
                v, v_isk = res.get(tid)
                tbl.setItem(r, 5, NumericItem(f"{v:.0f} %" if v is not None else "\u2014",
                                              float(v) if v is not None else -1.0))
                tbl.setItem(r, 6, NumericItem(isk(v_isk, suffix=False),
                                              float(v_isk or 0)))
            tbl.setSortingEnabled(True)
            if _liste:
                tbl.sortItems(6, Qt.DescendingOrder)
        if _liste or _fehlende_namen:
            self._run(_wk.Worker(job), done,
                      fail_cb=lambda _m: self._log_exception(
                          "Multiplan-Vorschlag", str(_m)),
                      overlay=False)
        dlg.show()
        return dlg

    def _multi_vorschlag_hinzufuegen(self, items):
        """Vorschlaege in den OFFENEN Plan: ungespeichert -> direkt ins Fenster
        (kein Duplikat), gespeichert -> derselbe Weg wie der Rechtsklick in
        My Blueprints auf genau diesen Plan."""
        if not items:
            return
        # emm1053: Stand VOR dem Anhaengen merken - danach kommt das
        # Vorschlags-Fenster von selbst wieder nach vorn (s. unten).
        _pos = self._multi_vorschlag_pos()
        _enden_vor = self._multi_vorschlag_enden()
        _bp_vor = self._offener_bauplan()
        if self._multi_offen_ungespeichert() is not None:
            self._multi_offen_ungespeichert_zu(items)
        else:
            pid = getattr(self, "_bd_open_plan_id", None)
            if pid is not None:
                self._multi_enden_zu_plan(pid, items)
        self._multi_vorschlag_nachfuehren(_pos, _enden_vor, _bp_vor)

    # VORSCHLAGS-FENSTER BLEIBT VORN (emm1053, Nutzer 27.11.2026: "wenn ich
    # ein neues Endprodukt hinzufuegen will, schliesst sich der Bauplan kurz,
    # laedt neu und oeffnet sich wieder, dann ist auch das Suggestions-Fenster
    # wieder hinter dem Bauplan"). Das Neu-Oeffnen des Bauplans ist noetig,
    # sobald ein Ende NEUE Items in die Kette bringt (emm317: Fertigungstiefe,
    # ME-Karten, Strukturwahl entstehen beim Oeffnen). Das Vorschlags-Fenster
    # geht deshalb danach von selbst an DERSELBEN Stelle wieder auf - frisch
    # gerechnet, ohne das eben hinzugefuegte Produkt.
    VORSCHLAG_WARTE_MS = 300
    VORSCHLAG_WARTE_TICKS = 400      # 2 Minuten, dann gibt der Takt auf

    def _multi_vorschlag_pos(self):
        """Position des offenen Vorschlags-Fensters, sonst None."""
        d = getattr(self, "_bd_vorschlag_dlg", None)
        if d is None:
            return None
        try:
            import shiboken6
            if not shiboken6.isValid(d) or not d.isVisible():
                return None
            return d.pos()
        except Exception:
            return None

    def _multi_vorschlag_enden(self):
        """Die Endprodukte des offenen Plans als Menge (Buendel oder eines)."""
        typ = int(getattr(self, "_bd_type", 0) or 0)
        if typ == industry.BUENDEL_ID:
            return {int(a) for a, _b in (getattr(self, "_bd_buendel_enden", None) or [])}
        return {typ} if typ else set()

    def _multi_vorschlag_neu_auf(self, pos):
        """Altes Vorschlags-Fenster zu, neues an derselben Stelle nach vorn."""
        alt = getattr(self, "_bd_vorschlag_dlg", None)
        try:
            import shiboken6
            if alt is not None and shiboken6.isValid(alt):
                alt.close()
        except Exception as _ae:
            self._log_exception("Multiplan-Vorschlag: altes Fenster", str(_ae))
        neu = self._multi_vorschlag_fenster()
        if neu is not None and pos is not None:
            neu.move(pos)
            neu.raise_()
            neu.activateWindow()
        return neu

    def _multi_vorschlag_tick(self, pos, bp_vor):
        """EIN Takt des Wartens: steht ein NEUES, fertig gerechnetes
        Bauplan-Fenster, geht das Vorschlags-Fenster wieder auf -> True."""
        d = self._offener_bauplan()
        if d is None or d is bp_vor:
            return False
        if not (getattr(self, "_bd_plan_ref", None) or {}).get("plan"):
            return False
        self._multi_vorschlag_neu_auf(pos)
        return True

    def _multi_vorschlag_nachfuehren(self, pos, enden_vor, bp_vor):
        """Nach dem Anhaengen: "now" (Fenster blieb, Enden geaendert),
        "waiting" (Bauplan oeffnet neu - ein Takt holt das Fenster nach) oder
        "none" (kein Vorschlags-Fenster offen / abgebrochen)."""
        if pos is None:
            return "none"
        d = self._offener_bauplan()
        if d is not None and d is bp_vor:
            if self._multi_vorschlag_enden() == set(enden_vor or ()):
                return "none"                 # abgebrochen - nichts geaendert
            self._multi_vorschlag_neu_auf(pos)
            return "now"
        alt_t = getattr(self, "_bd_vorschlag_takt", None)
        if alt_t is not None:
            alt_t.stop()
        takt = QTimer(self)
        takt.setInterval(self.VORSCHLAG_WARTE_MS)
        rest = {"n": int(self.VORSCHLAG_WARTE_TICKS)}

        def _tick():
            rest["n"] -= 1
            if self._multi_vorschlag_tick(pos, bp_vor) or rest["n"] <= 0:
                takt.stop()
        takt.timeout.connect(lambda: _tick())
        self._bd_vorschlag_takt = takt
        takt.start()
        return "waiting"

    def _multi_offen_einfuegbar(self, plan_id, auch_ungespeichert=False):
        """Kann ein Ende DIREKT ins offene Fenster (ohne Neu-Oeffnen)? Nur
        wenn dort ein Buendel offen ist (ein Einzelplan wird beim Anhaengen
        erst zum Buendel - das braucht ein neues Fenster), es nicht
        eingefroren ist (Schnappschuss-Preise) und - beim Rechtsklick - es
        GENAU dieser gespeicherte Plan ist."""
        if self._offener_bauplan() is None:
            return False
        if int(getattr(self, "_bd_type", 0) or 0) != industry.BUENDEL_ID:
            return False
        if not getattr(self, "_bd_buendel_enden", None):
            return False
        if getattr(self, "_bd_frozen", None):
            return False
        if getattr(self, "_bd_full_rebuild", None) is None:
            return False
        _offen = getattr(self, "_bd_open_plan_id", None)
        if auch_ungespeichert:
            return plan_id == _offen
        return plan_id is not None and plan_id == _offen

    def _multi_offen_einfuegen(self, items):
        """Enden ins OFFENE Buendel haengen, ohne das Fenster zu schliessen
        (Nutzer 27.09.2026). Derselbe Weg wie eine Mengen-Aenderung in der
        Endprodukte-Karte: Zustand aendern, neu rechnen - rebuild() baut das
        Buendel-Rezept aus `_bd_buendel_enden`, die Preise kommen aus dem
        ganzen Markt-Schnappschuss (`_bd_pricemap`), die Karte baut ihre
        Zeilen selbst neu. Was beim Oeffnen zusaetzlich entstand - NAMEN und
        GRUPPEN der Materialien -, holt ein Hintergrund-Job fuer die neuen
        Items nach und rechnet danach noch einmal.
        items = [{tid, name, qty, me?, te?, own_bpc?, own_bpc_runs?}]."""
        e = self._multi_offenen_plan_eintrag()
        for x in items:
            e = self._multi_ende_anhaengen(
                e, int(x["tid"]), int(x["qty"]),
                me=x.get("me"), te=x.get("te"),
                own_bpc=bool(x.get("own_bpc", False)),
                own_bpc_runs=int(x.get("own_bpc_runs", 0) or 0))
        self._bd_buendel_enden = [(int(a), int(b)) for a, b in (e.get("enden") or [])]
        self._bd_me_je_ende = {int(k): float(v) for k, v in
                               (e.get("me_je_ende") or {}).items()}
        self._bd_te_je_ende = {int(k): float(v) for k, v in
                               (e.get("te_je_ende") or {}).items()}
        self._bd_own_bpc_je_ende = {int(k): bool(v) for k, v in
                                    (e.get("own_bpc_je_ende") or {}).items()}
        self._bd_own_bpc_runs_je_ende = {int(k): int(v) for k, v in
                                         (e.get("own_bpc_runs_je_ende") or {}).items()}
        names = getattr(self, "_bd_names_ref", None)
        pm = getattr(self, "_bd_pricemap", None) or {}
        hub_je = getattr(self, "_bd_hub_sell_je_ende", None)
        for x in items:
            _tid = int(x["tid"])
            # Platzhalter "#123" nie als Namen merken (s. ist_platzhalter_name)
            if (names is not None and not ist_platzhalter_name(x.get("name"))
                    and ist_platzhalter_name(names.get(_tid))):
                names[_tid] = str(x["name"])
            # Anderer Verkaufs-Hub gewaehlt: fuer das neue Ende gibt es dort
            # noch keinen Preis - bis zum naechsten Hub-Abruf der Scan-Preis.
            if hub_je and _tid not in hub_je and pm.get(_tid):
                hub_je[_tid] = pm.get(_tid)
        # NEUE ITEMS IN DER KETTE -> FENSTER NEU AUFBAUEN (emm317, Nutzer
        # 01.10.2026: "Multibauplan ignoriert die Production Depth" - b150
        # nachgestellt). Fertigungstiefe (never_build), Blacklist, ME-Karten,
        # Strukturwahl und Jobkosten je Item entstehen beim OEFFNEN fuer genau
        # die Items, die es damals gab. Ein Ende mit neuer Kette (Reaktionen,
        # Komponenten) fiel durch alle diese Karten - "From components" baute
        # trotzdem seine Reaktionen. Dann also derselbe Weg wie beim Oeffnen,
        # mit Bestand und Bau-oder-Kauf-Wahl des Fensters (s. oben). Kennt
        # das Fenster die ganze Kette schon, bleibt es wie bisher stehen.
        if self._multi_kette_neu([int(x["tid"]) for x in items]):
            self._bd_bestand_pending = self._bd_bestand_mitnehmen()
            _pid_r = getattr(self, "_bd_open_plan_id", None)
            _d_r = self._offener_bauplan()
            if _d_r is not None:
                _d_r.close()
            self._multi_plan_oeffnen(e, plan_id=_pid_r)
            return
        self._bd_plan_cache = None
        self._bd_tree_cache = None
        self._bd_reaction_stages = None
        self._bd_full_rebuild()
        self._multi_namen_nachholen()

    def _multi_kette_neu(self, tids):
        """Bringen diese Enden Items mit, die das offene Fenster beim Oeffnen
        nicht kannte? (emm317) Die Enden selbst zaehlen nicht
        (`alle_items_der_kette` liefert nur die Materialien) - fuer sie gelten
        die Werte je Ende (ME/TE der Karte), und sie werden nie ausgeschlossen.
        Ohne bekannte Item-Liste: ja (lieber neu aufbauen)."""
        _bekannt = getattr(self, "_bd_all_ids", None)
        if not _bekannt:
            return True
        _rec = (getattr(self, "_bd_recipes_basis", None)
                or getattr(self, "_bd_recipes", None))
        if _rec is None:
            return True
        _neu = set()
        for _t in tids:
            try:
                _neu |= set(industry.alle_items_der_kette(int(_t), _rec))
            except Exception as _ke:
                self._log_exception("Buendel: Kette eines neuen Endes", str(_ke))
                return True
        return bool(_neu - set(int(_x) for _x in _bekannt))

    def _multi_namen_nachholen(self):
        """Namen + Gruppen fuer Items, die das offene Buendel neu braucht
        (im Hintergrund, ESI/SDE), danach einmal neu rechnen. Ohne das
        stuenden neue Materialien als "#34" da."""
        from .. import workers as _wk
        names = getattr(self, "_bd_names_ref", None)
        groups = getattr(self, "_bd_groups", None)
        rec = getattr(self, "_bd_recipes", None)
        pm = dict(getattr(self, "_bd_pricemap", None) or {})
        opts = dict(getattr(self, "_bd_opts", None) or {})
        if names is None or rec is None:
            return
        _keys = tuple(getattr(self, "PLAN_QTY_KEYS", ()) or ())
        _bekannt = {k for k, v in names.items() if not ist_platzhalter_name(v)}
        _gruppen_bekannt = set(groups or {})

        def job():
            plan = industry.production_plan(industry.BUENDEL_ID, 1, pm.get, rec, opts)
            ids = set()
            for _k in _keys:
                _d = plan.get(_k) or {}
                if isinstance(_d, dict):
                    ids |= {int(x) for x in _d}
            ids.discard(industry.BUENDEL_ID)
            neu_n = [i for i in ids if i not in _bekannt]
            neu_g = [i for i in ids if i not in _gruppen_bekannt]
            return (esi.resolve_names(neu_n) if neu_n else {},
                    industry.group_names(neu_g) if neu_g else {})

        def done(res):
            n_neu, g_neu = res or ({}, {})
            if not n_neu and not g_neu:
                return
            if getattr(self, "_bd_names_ref", None) is not names:
                return                      # inzwischen anderer Plan offen
            names.update({k: v for k, v in n_neu.items()
                          if not ist_platzhalter_name(v)
                          and ist_platzhalter_name(names.get(k))})
            if groups is not None:
                groups.update(g_neu)
            _fn = getattr(self, "_bd_full_rebuild", None)
            if _fn is not None:
                self._bd_tree_cache = None
                _fn()
        self._run(_wk.Worker(job), done,
                  fail_cb=lambda _m: self._log_exception(
                      "Multi-Bauplan: Namen nachholen", str(_m)),
                  overlay=False)

    def _multi_ohne_bp_fragen(self, sicher_namen, unklar_namen):
        """Rueckfrage vor dem Entfernen -> "sicher" | "alle" | None."""
        box = QMessageBox(self._tool_parent())
        box.setIcon(QMessageBox.Question)
        box.setWindowTitle(t("Multi build plan"))

        def _liste(namen):
            return ", ".join(namen[:12]) + (" \u2026" if len(namen) > 12 else "")
        txt = ""
        if sicher_namen:
            txt += t("{n} end product(s) with a missing blueprint (in "
                     "brackets: the part you have no blueprint for):\n"
                     "{liste}").format(
                n=len(sicher_namen), liste=_liste(sicher_namen))
        if unklar_namen:
            txt += ("\n\n" if txt else "") + t(
                "{n} unclear \u2013 the blueprint ownership could not be read "
                "for every owner (see the Blueprints tab):\n{liste}").format(
                    n=len(unklar_namen), liste=_liste(unklar_namen))
        box.setText(txt)
        b_sicher = b_alle = None
        if sicher_namen:
            b_sicher = box.addButton(
                t("Remove {n}").format(n=len(sicher_namen)), QMessageBox.AcceptRole)
        if unklar_namen:
            b_alle = box.addButton(
                t("Remove the unclear ones too ({n})").format(
                    n=len(sicher_namen) + len(unklar_namen)),
                QMessageBox.DestructiveRole)
        box.addButton(t("Cancel"), QMessageBox.RejectRole)
        box.exec()
        _c = box.clickedButton()
        if _c is not None and _c is b_sicher:
            return "sicher"
        if _c is not None and _c is b_alle:
            return "all"
        return None

    def _multi_enden_ohne_bp_entfernen(self):
        """ALLE ENDPRODUKTE OHNE BLAUPAUSE AUS DEM BUENDEL (emm1001, Nutzer
        22.11.2026: "damit ich das nicht haendisch stueck fuer stueck
        herauspicken muss"). Das Urteil kommt aus dem Blueprints-Reiter
        (`_bd_bp_urteil`), die Auswahl aus `enden_ohne_blaupause`, das
        Entfernen geht ueber `_multi_ende_entfernen` (EIN Weg, mit
        Speichern) - nur der Neuaufbau laeuft EINMAL am Ende.
        -> Anzahl entfernter Enden."""
        from .mw_helpers import enden_ohne_blaupause
        if getattr(self, "_bd_frozen", None):
            self._flash_tip(t("The plan is frozen \u2013 remove end products one "
                              "by one with the red X."))
            return 0
        enden = [int(a) for a, _b in (getattr(self, "_bd_buendel_enden", None) or [])]
        _rez = getattr(self, "_bd_recipes", None)

        def _mats1750(tid):
            _bp = _rez.product_to_bp.get(tid) if _rez is not None else None
            return ([_m for _m, _n in
                     _rez.bp_materials.get((_bp[0], _bp[1])) or ()]
                    if _bp else ())
        _grund = {}                 # emm1750: {Ende: fehlende Bauteile}
        sicher, unklar, ungeladen = enden_ohne_blaupause(
            getattr(self, "_bd_bp_urteil", None), enden, _mats1750, _grund)
        if ungeladen or getattr(self, "_bd_bp_urteil", None) is None:
            self._flash_tip(t("Blueprint ownership is not loaded yet \u2013 press "
                              "\u201eLoad everything from ESI\u201c under Tools first."))
            return 0
        if not sicher and not unklar:
            self._flash_tip(t("You own every blueprint this bundle needs "
                              "\u2013 nothing to remove."))
            return 0
        namen = getattr(self, "_bd_names_ref", None) or {}

        def _name1750(x):
            """"Panther (Capital Jump Drive)" - mit dem Teil, das fehlt."""
            _t = [str(namen.get(_g) or _g) for _g in _grund.get(x) or ()]
            return str(namen.get(x) or x) + (
                " ({})".format(", ".join(_t[:3])
                               + (" \u2026" if len(_t) > 3 else ""))
                if _t else "")
        wahl = self._multi_ohne_bp_fragen([_name1750(x) for x in sicher],
                                          [_name1750(x) for x in unklar])
        if wahl is None:
            return 0
        weg = list(sicher) + (list(unklar) if wahl == "all" else [])
        if len(enden) - len(weg) < 2:
            self._flash_tip(t("At least two end products must remain \u2013 "
                              "nothing removed."))
            return 0
        # EIN Neuaufbau und EINE Meldung am Ende statt je Ende.
        _fn = getattr(self, "_bd_full_rebuild", None)
        _tip = self.__dict__.get("_flash_tip")
        self._bd_full_rebuild = None
        self._flash_tip = lambda *a, **k: None
        try:
            for tid in weg:
                # (emm1750) gefragt ist schon - vorher kam fuer JEDES Ende
                # noch einmal "Remove ... from this bundle?".
                self._multi_ende_entfernen(tid, gefragt=True)
        finally:
            self._bd_full_rebuild = _fn
            if _tip is None:
                self.__dict__.pop("_flash_tip", None)
            else:
                self._flash_tip = _tip
        if _fn is not None:
            _fn()
        self._flash_tip(t("{n} end product(s) without blueprint removed from the "
                          "bundle.").format(n=len(weg)))
        return len(weg)

    def _multi_ende_entfernen(self, tid, gefragt=False):
        """Ein Endprodukt aus dem OFFENEN Buendel nehmen (Nutzer 26.09.2026:
        "nach genaueren Einstellungen habe ich festgestellt, dass sich einige
        Endprodukte nicht lohnen zu bauen, wir brauchen einen Knopf, um
        diese aus dem Multiplan wieder entfernen zu koennen").

        DAS FENSTER BLEIBT OFFEN (Nutzer 27.09.2026: "loescht man im
        Multiplan einen Bauplan heraus, schliesst sich der Multiplan und
        oeffnet sich anschliessend wieder - besser der bleibt offen und
        entfernt einfach einen Plan"). Frueher wurde neu geoeffnet, weil das
        Buendel-Rezept nur beim Oeffnen entstand. Seit b85 baut
        `rebuild()` es JEDES MAL aus `_bd_buendel_enden` neu (derselbe Weg
        wie eine Mengen-Aenderung in der Endprodukte-Karte) - also genuegt
        es, den Zustand zu aendern und neu zu rechnen; die Karte baut ihre
        Zeilen selbst neu, sobald sich ihre Anzahl aendert. Der Quellplan
        des Endes verlaesst `_bd_buendel_quellen` mit (er ist danach wieder
        frei). Gespeichert wird NICHT hier, sondern mit "Save build plan".

        EINGEFROREN (emm332/333, Nutzer 02.10.2026: "bei eingefrorenen
        Plaenen Endprodukte oben loeschen sollte dennoch moeglich sein, mit
        Klick aufs rote X, aber mit Popup-Nachfrage" und "die Runs im
        Runplaner duerfen sich nicht veraendern, sonst stimmen die
        Materialien nicht mehr"): EINE Warnfrage (Vorgabe Nein). Ja -> der
        Plan BLEIBT eingefroren, `snapshot_ohne_ende` nimmt nur das Ende und
        seine eigenen Vorstufen aus dem Schnappschuss; alle uebrigen Runs
        bleiben exakt (geteilte Vorstufen: Rest wird Ueberschuss).
        GRENZE: unter zwei Enden -> kein Buendel mehr, dafuer gibt es "Edit"
        in "Meine Bauplaene".
        """
        tid = int(tid)
        enden = [(int(a), int(b)) for a, b in
                 (getattr(self, "_bd_buendel_enden", None) or [])]
        if tid not in {a for a, _b in enden}:
            return
        namen = getattr(self, "_bd_names_ref", None) or {}
        name = str(namen.get(tid) or tid)
        if len(enden) <= 2:
            self._flash_tip(t("A bundle needs at least two end products \u2013 "
                              "use \u201eEdit\u201c in My build plans to dissolve it."))
            return
        _fz = getattr(self, "_bd_frozen", None)
        if _fz:
            r = QMessageBox.warning(
                self._tool_parent(), t("Multi build plan"),
                t("This plan is FROZEN \u2013 the materials are bought.\n\n"
                  "Remove \u201e{name}\u201c anyway? The plan stays frozen: only this "
                  "end product and the pre-stages only it needs are dropped. All "
                  "other runs in the run planner stay exactly as they are \u2013 what "
                  "it would have used of shared pre-stages becomes surplus."
                  ).format(name=name),
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if r != QMessageBox.Yes:
                return
            # NICHT auftauen, NICHT neu rechnen (Nutzer 02.10.2026: "die Runs
            # im Runplaner duerfen sich nicht veraendern"): der Schnappschuss
            # verliert nur das Ende und seine eigenen Vorstufen. Zeitstempel
            # bleibt (ESI-Jobs zaehlen weiter ab dem Einfrieren), der Cache
            # des entpackten Plans haengt am Zeitstempel -> leeren.
            if _fz.get("plan_snapshot"):
                _alt_plan = self._frozen_snapshot_plan()
                _neu_plan = snapshot_ohne_ende(
                    _alt_plan, tid, inv_mats_weg=self._inv_mats_des_endes(_alt_plan, tid))[0]
                self._bd_frozen = dict(_fz)
                self._bd_frozen["plan_snapshot"] = self._plan_snapshot_pack(_neu_plan)
                self._bd_frozen_plan_cache = None
        elif not gefragt:
            r = QMessageBox.question(
                self._tool_parent(), t("Multi build plan"),
                t("Remove \u201e{name}\u201c from this bundle?\n\nNothing is saved until you "
                  "click \u201eSave build plan\u201c.").format(name=name),
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if r != QMessageBox.Yes:
                return
        plans = self.settings.get("bau_saved_plans", []) or []
        by_id = {x.get("id"): x for x in plans}
        # Der Quellplan dieses Endes geht mit - und nur er.
        self._bd_buendel_quellen = [
            qid for qid in (getattr(self, "_bd_buendel_quellen", None) or [])
            if int((by_id.get(qid) or {}).get("type_id", 0) or 0) != tid]
        self._bd_buendel_enden = [(a, b) for a, b in enden if a != tid]
        for _attr in ("_bd_me_je_ende", "_bd_te_je_ende", "_bd_own_bpc_je_ende",
                      "_bd_own_bpc_runs_je_ende"):
            _d = dict(getattr(self, _attr, None) or {})
            _d.pop(tid, None)
            _d.pop(str(tid), None)
            setattr(self, _attr, _d)
        # Wie bei einer Mengen-Aenderung - plus Baum und Stufen, denn hier
        # faellt ein ganzer Ast weg.
        self._bd_plan_cache = None
        self._bd_tree_cache = None
        self._bd_reaction_stages = None
        # BEI EINEM GESPEICHERTEN PLAN SOFORT IN DEN EINTRAG SCHREIBEN
        # (emm391, Nutzer 04.10.2026: "man kann bei gespeicherten,
        # reservierten und eingefrorenen Plaenen immer noch nicht einen
        # Bauplan per rotes X herausloesen - nach dem Loeschen und
        # Wiederoeffnen sind die Endprodukte wieder da"). Vorher stand das
        # Entfernen nur im Fenster-Zustand und verlangte "Save build plan" -
        # den drueckt man am eingefrorenen Plan aber nicht (derselbe Befund
        # wie bei ME/TE je Ende, emm258/_multi_je_ende_merken). Jetzt gehen
        # Enden, Quellen (der Quellplan wird frei) und die vier
        # Je-Ende-Felder sofort in den Eintrag; beim eingefrorenen Plan auch
        # der um das Ende erleichterte Schnappschuss. reserve/reserve_map
        # bleiben unangetastet (zu viel reserviert ist die sichere Richtung,
        # Regel 3 - wie beim Entfernen im Fenster seit emm333).
        _gespeichert = False
        _pid = getattr(self, "_bd_open_plan_id", None)
        if _pid is not None:
            for _p in (self.settings.get("bau_saved_plans", []) or []):
                if _p.get("id") != _pid or not self._multi_ist_plan(_p):
                    continue
                _felder = self._multi_eintrag_felder(existing=_p)
                # Vergleichsstand nur fuer die VERBLEIBENDEN Quellen - der
                # Stand der entfernten faellt mit (sonst meldete Entscheid A
                # einen Plan, der gar nicht mehr dazugehoert).
                _bleibt = {str(q) for q in _felder["quellen"]}
                _felder["quellen_stand"] = {
                    k: v for k, v in (_felder["quellen_stand"] or {}).items()
                    if k in _bleibt}
                for _k in ("enden", "quellen", "quellen_stand") + self.JE_ENDE_SOFORT:
                    _p[_k] = _felder[_k]
                if _fz and _p.get("frozen") and getattr(self, "_bd_frozen", None):
                    _p["frozen"] = dict(self._bd_frozen)
                config.save_settings_async(self.settings)
                _gespeichert = True
                break
        _fn = getattr(self, "_bd_full_rebuild", None)
        if _fn is not None:
            _fn()
        if _gespeichert:
            self._flash_tip(t("\u201e{name}\u201c removed from the bundle and "
                              "saved.").format(name=name))
        else:
            self._flash_tip(t("\u201e{name}\u201c removed from the bundle \u2013 save the "
                              "plan to keep it.").format(name=name))

    def _inv_mats_des_endes(self, plan, tid):
        """Datacores/Decryptoren, die die Invention des Endes `tid` im
        eingefrorenen Plan braucht (emm336) - fuer `snapshot_ohne_ende`.
        Dieselbe Rechnung wie production_plan (`industry._inv_cost`). NUR
        wenn deren Kosten die im Schnappschuss gemerkten Invention-Kosten des
        Endes auf 1 % treffen: sonst rechnete sie mit anderen Annahmen als
        beim Einfrieren, und es bleibt lieber alles stehen (Regel 3)."""
        try:
            rec = getattr(self, "_bd_recipes", None)
            bp = ((rec.product_to_bp.get(int(tid)) if rec else None) or (None,))[0]
            runs = int(((plan or {}).get("build_runs") or {}).get(int(tid), 0) or 0)
            soll = float(((plan or {}).get("inv_cost_items") or {}).get(int(tid), 0) or 0)
            # (emm1603) was der Haken "already paid" herausnahm, gehoert hier
            # dazu - `_inv_cost` rechnet den vollen Preis.
            soll += float(((plan or {}).get("inv_bezahlt_items") or {}).get(int(tid), 0) or 0)
            if not bp or runs <= 0 or soll <= 0:
                return {}
            pm = dict(getattr(self, "_bd_pricemap", None) or {})
            mats = {}
            ist = industry._inv_cost(bp, runs, rec, pm.get,
                                     dict(getattr(self, "_bd_opts", None) or {}),
                                     mats_out=mats)
            if abs(float(ist) - soll) > 0.01 * soll:
                return {}
            return mats
        except Exception as e:
            self._log_exception("Multi: Invention-Material des Endes", str(e))
            return {}

    def _multi_eintrag_felder(self, existing=None):
        """Die Buendel-Felder fuer den Speicherer im Bauplan-Dialog: aus dem
        offenen Zustand (Enden, Quellen, ME/TE je Ende); den Vergleichsstand
        der Quellen vom vorhandenen Eintrag uebernehmen, sonst neu bilden."""
        enden = [[int(a), int(b)] for a, b in
                 (getattr(self, "_bd_buendel_enden", None) or [])]
        quellen = list(getattr(self, "_bd_buendel_quellen", None) or [])
        stand = dict((existing or {}).get("quellen_stand") or {})
        if not stand and quellen:
            by_id = {x.get("id"): x for x in
                     (self.settings.get("bau_saved_plans", []) or [])}
            for qid in quellen:
                q = by_id.get(qid)
                if q is not None and not self._multi_ist_plan(q):
                    stand[str(qid)] = self._multi_quellen_stand(q)
        return {"multi": True, "qty": 1, "enden": enden, "quellen": quellen,
                "quellen_stand": stand,
                "me_je_ende": {str(k): v for k, v in
                               (getattr(self, "_bd_me_je_ende", None) or {}).items()},
                "te_je_ende": {str(k): v for k, v in
                               (getattr(self, "_bd_te_je_ende", None) or {}).items()},
                "own_bpc_je_ende": {
                    str(k): bool(v) for k, v in
                    (getattr(self, "_bd_own_bpc_je_ende", None) or {}).items()},
                "own_bpc_runs_je_ende": {
                    str(k): int(v) for k, v in
                    (getattr(self, "_bd_own_bpc_runs_je_ende", None) or {}).items()},
                # KAUF-SCHALTER + WAS DER PLAN DAMIT KAUFT (emm951). Die
                # Liste kommt aus der Entscheidung des offenen Plans - sie
                # sagt Fortschritt, "Completed" und Funfact, welche Enden
                # nie einen Job bekommen.
                "enden_kauf_billig": bool(getattr(self, "_bd_enden_kauf_billig", False)),
                "enden_kauf_faction": bool(getattr(self, "_bd_enden_kauf_faction", False)),
                "enden_gekauft": self._multi_gekaufte_enden()}

    def _multi_gekaufte_enden(self, plan=None):
        """[tid] der Enden, die der OFFENE Buendel-Plan kauft (emm951)."""
        if plan is None:
            _c = getattr(self, "_bd_plan_cache", None)
            plan = _c[1] if _c else None
        try:
            return industry.buendel_gekaufte_enden(plan or {})
        except Exception:
            return []

    # Die vier Felder, die je Ende sofort gemerkt werden (s. unten).
    JE_ENDE_SOFORT = ("me_je_ende", "te_je_ende", "own_bpc_je_ende",
                      "own_bpc_runs_je_ende")

    def _multi_je_ende_merken(self):
        """ME, TE, Own T2 BPC und Runs/BPC je Ende SOFORT in den gespeicherten
        Buendel-Plan schreiben (Nutzer 28.09.2026: "es speichert nicht, wenn
        ich die ME/TE oben veraendere ... beim Schliessen und wieder Oeffnen
        ist der Own-Haken weg und die Ametat II Copy wieder auf 2/4").

        Bisher landeten sie nur mit "Save build plan" im Plan - beim
        eingefrorenen Plan drueckt man den aber nicht, und nichts warnte.
        NUR DIESE VIER FELDER: Mengen, Enden und der eingefrorene
        Schnappschuss bleiben dem Knopf vorbehalten (ein eingefrorener Plan
        darf seine Einkaufsliste nicht still aendern). Ein ungespeichertes
        Buendel hat noch keinen Eintrag - dann nichts. True = geschrieben."""
        pid = getattr(self, "_bd_open_plan_id", None)
        if pid is None:
            return False
        felder = self._multi_eintrag_felder()
        for p in (self.settings.get("bau_saved_plans", []) or []):
            if p.get("id") != pid or not self._multi_ist_plan(p):
                continue
            for k in self.JE_ENDE_SOFORT:
                p[k] = felder[k]
            config.save_settings_async(self.settings)
            return True
        return False

    def _multi_hinweis_einzelplan(self, pid):
        """Beim Oeffnen eines Einzelplans, der in einem Multi-Bauplan steckt:
        kurz sagen, dass eingekauft und gebaut DORT wird.

        BEWUSST KEIN MODALER DIALOG: den Plan einzeln anzusehen ist voellig
        in Ordnung (Preise pruefen, ME nachschlagen). Nur die Einkaufsliste
        waere doppelt - das ist einen Hinweis wert, keine Nachfrage."""
        namen = (self._multi_gehoert_zu(
            self.settings.get("bau_saved_plans", []) or []).get(pid) or [])
        if not namen:
            return False
        self._flash_tip(t(
            "Heads-up: this plan is part of the multi build plan \u201e{name}\u201c \u2013 "
            "buy and build there, otherwise you order the same material twice."
        ).format(name=namen[0]))
        return True

    def _open_multi_saved_plan(self, pid):
        """Gespeicherten Multi-Plan oeffnen - mit dem Hinweis aus Entscheid A,
        wenn sich ein Einzelplan seit dem Speichern geaendert hat."""
        plans = self.settings.get("bau_saved_plans", []) or []
        p = next((x for x in plans if x.get("id") == pid), None)
        if not p:
            return
        by_id = {x.get("id"): x for x in plans}
        stand_alt = p.get("quellen_stand") or {}
        geaendert = []
        for qid in (p.get("quellen") or []):
            q = by_id.get(qid)
            if q is None or self._multi_ist_plan(q):
                continue
            alt = stand_alt.get(str(qid))
            if alt is not None and list(alt) != self._multi_quellen_stand(q):
                geaendert.append(q)
        if geaendert:
            namen = "\n• ".join(str(q.get("label")) for q in geaendert[:6])
            r = QMessageBox.question(
                self, t("Multi build plan"),
                t("These build plans were changed since this multi build plan "
                  "was saved:\n• {names}\n\nTake over their current "
                  "quantity, ME and TE? (No = keep the multi build plan as it "
                  "is.)").format(names=namen),
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if r == QMessageBox.Yes:
                quellen = [by_id[qid] for qid in (p.get("quellen") or [])
                           if qid in by_id and not self._multi_ist_plan(by_id[qid])]
                # de_scan4: aus - Plan-Name des Nutzers, kein Anzeigetext
                neu = self._multi_plan_aus_quellen(quellen, label=p.get("label"))
                # de_scan4: an
                if neu:
                    for k in ("enden", "quellen", "quellen_stand",
                              "me_je_ende", "te_je_ende",
                              "own_bpc_je_ende", "own_bpc_runs_je_ende"):
                        p[k] = neu[k]
                    config.save_settings(self.settings)
        self._multi_plan_oeffnen(p, plan_id=pid)

    # ------------------------------------------------------------ Bauplan-Dialog
    # POLSTER UM DEN INHALT EINER ZAHLENSPALTE - hier und in b85 dieselbe
    # Quelle, sonst laufen Code und Pruefung auseinander. Gemessen ist der
    # Inhalt; das Polster ist nur der Zellenrand (4 px links, 4 px rechts)
    # plus ein wenig Luft, damit nichts an der Gitterlinie klebt.
    # HOECHSTENS SO VIELE ENDEN OHNE BILDLAUF in der Karte "Endprodukte"
    # (Nutzer 26.09.2026); mehr laufen in der Tabelle selbst.
    ENDEN_SICHTBAR = 5
    _SP_PAD_WIDGET = 8
    # 6 px Polster je Seite (theme: QTableWidget::item padding 5px 6px)
    # + 2 px Rahmen + Reserve; mit 14 wurden Zahlen auf seinem Windows
    # noch mit "..." gekuerzt (26.09.2026: "23'063'0...").
    _SP_PAD_TEXT = 24
    _SP_MIN = 46

    @staticmethod
    def _multi_enden_spalten(tbl):
        """Die Zahlenspalten der Endprodukte-Karte auf ihren INHALT deckeln.

        NUTZER-BEFUND 23.09.2026 (pruefe.py auf seinem Rechner): "alle
        Spalten passen ins Fenster (1361 px in 1334 px)" und "der Name
        bekommt den freien Platz" schlug fehl. Mit `ResizeToContents` nimmt
        eine Spalte die Breite des BREITESTEN von Kopf und Zelle - und der
        Kopf ist hier das Breitere. Auf seinem Windows sind dieselben
        Widgets rund 1,6x breiter (Lehre b66), also wuchsen die neun
        Zahlenspalten ueber das Fenster hinaus, und die Namensspalte
        (Stretch) fiel auf die Mindestbreite.

        HIER WIRD GEMESSEN, NICHT GERATEN: jede Spalte bekommt fest, was
        ihre ZELLEN brauchen - das Bedienfeld seine `sizeHint`, die Zahl
        ihre Textbreite. Der Kopf darf schmaler werden als sein Text (er
        kuerzt mit "..." und traegt den vollen Text als Tooltip); die Zahl
        darunter darf es nie, sonst liest man sie falsch. Was uebrig
        bleibt, geht an die Namensspalte - die einzige, die mit jeder
        Breite etwas anfangen kann.
        """
        from PySide6.QtWidgets import QHeaderView as _HV
        hh = tbl.horizontalHeader()
        hh.setMinimumSectionSize(MultiBauplan._SP_MIN)
        _fm = tbl.fontMetrics()
        # DER KOPF WIRD ANDERS GEZEICHNET ALS SEINE SCHRIFT VERSPRICHT
        # (Nutzer-Screenshot 26.09.2026, zweiter Anlauf: "COST/UNIT (I...",
        # "ROFIT/UNIT, NE" links abgeschnitten): das Thema setzt fuer
        # QHeaderView::section GROSSBUCHSTABEN, fett 12 px, 0,5 px
        # Buchstabenabstand und 8 px Polster je Seite - `hh.fontMetrics()`
        # misst davon nichts. Deshalb wird hier mit genau dieser Schrift
        # gemessen, am GROSSGESCHRIEBENEN Text, plus Polster.
        from PySide6.QtGui import QFont as _QF, QFontMetrics as _QFM
        _hf = _QF(hh.font())
        _hf.setBold(True)
        _hf.setPixelSize(12)
        _hf.setLetterSpacing(_QF.AbsoluteSpacing, 0.5)
        _hfm = _QFM(_hf)
        _KOPF_POLSTER = 16          # theme: padding 7px 8px
        for _c in range(1, tbl.columnCount()):
            _br = hh.minimumSectionSize()
            _nur_text = True
            for _r in range(tbl.rowCount()):
                _w = tbl.cellWidget(_r, _c)
                if _w is not None:
                    _nur_text = False
                    # Der Deckel gewinnt: ein Feld, das breiter sein WILL,
                    # als es sein darf, darf seine Spalte nicht aufblasen.
                    _wb = _w.sizeHint().width()
                    if _w.maximumWidth() > 0:
                        _wb = min(_wb, _w.maximumWidth())
                    _br = max(_br, _wb + MultiBauplan._SP_PAD_WIDGET)
                    continue
                _it = tbl.item(_r, _c)
                if _it is not None:
                    _br = max(_br, _fm.horizontalAdvance(_it.text() or "")
                              + MultiBauplan._SP_PAD_TEXT)
            # ZAHLENSPALTEN BEKOMMEN AUCH IHREN KOPF (Nutzer 26.09.2026:
            # "Profit/Unit, Cop..., Cost/uni abgeschnitten"): die Ueberschrift
            # ist zweizeilig, die laengste ZEILE davon passt neben die Zahl,
            # ohne die neun Spalten ueber das Fenster zu treiben - das taten
            # nur die Bedienfeld-Spalten (Quantity/ME/TE/Own T2 BPC/Runs/BPC),
            # und die bleiben bei der Breite ihres Feldes (Kopf kuerzt,
            # Tooltip traegt den Text).
            if _nur_text:
                _hi = tbl.horizontalHeaderItem(_c)
                for _zeile in str(_hi.text() if _hi is not None else "").split("\n"):
                    _br = max(_br, _hfm.horizontalAdvance(_zeile.upper())
                              + _KOPF_POLSTER + MultiBauplan._SP_PAD_TEXT)
            hh.setSectionResizeMode(_c, _HV.Fixed)
            tbl.setColumnWidth(_c, int(_br))
        hh.setSectionResizeMode(0, _HV.Stretch)

    # _einzel_absatz_zeigen (emm349) ist AUSGEBAUT (emm391, Nutzer
    # 04.10.2026: Sold/day nur noch in My Blueprints).

    def _multi_enden_platz_nachfassen(self):
        """Verzoegerte zweite Platz-Pruefung (emm1011) - nur schrumpfen."""
        try:
            self._multi_enden_platz_pruefen()
        except RuntimeError:                 # Fenster inzwischen geschlossen
            pass

    def _multi_enden_platz_pruefen(self):
        """DIE ENDPRODUKTE-LISTE DARF DEN REST NICHT ZUSAMMENDRUECKEN
        (emm993, Nutzer-Bild 22.11.2026: "details tab kann jetzt gedrueckt
        werden, nicht gut" - Liste hochgezogen, Details offen, die Zeilen
        darunter lagen uebereinander).

        NACHGESTELLT (Datenkopie, 9 Zeilen, Fenster 1164 px): die Kopfkarte
        bekam 348 statt 381 px, die Liste ragte ueber ihre eigene Karte.
        Gemessen wird der FEHLBETRAG des ganzen Fensters (Mindesthoehe des
        Layouts minus Fensterhoehe); um so viele Zeilen schrumpft die Liste, aber nie
        unter die Vorgabe ENDEN_SICHTBAR (dort galt das alte Verhalten).
        Der gemerkte Wunsch bleibt - ist wieder Platz, gilt er wieder."""
        import math
        tbl = getattr(self, "_bd_multi_tbl", None)
        dlg = getattr(self, "_bd_dialog", None)
        if tbl is None or dlg is None:
            return 0
        try:
            # (emm1141) Der Inhalt liegt im Roll-Bereich des Fensters: sein
            # Layout und dessen sichtbare Hoehe zaehlen, nicht das (fast
            # leere) Aussen-Layout des Dialogs.
            _rol1141 = getattr(dlg, "_roller1141", None)
            _inh1141 = _rol1141.inhalt() if _rol1141 is not None else dlg
            if _inh1141.layout() is None:
                return 0
            # EIN GEZOGENER WUNSCH GEWINNT (emm1142, Nutzer 30.11.2026 mit
            # Bild, Details offen, Leiste rechts: "jetzt kann ich es nicht
            # mehr groesser ziehen die Endprodukt liste"). Seit emm1141 rollt
            # das Fenster, wenn der Inhalt nicht passt - die Liste muss dem
            # Rest also nicht mehr weichen, sobald der Nutzer ihre Hoehe
            # selbst gezogen hat (laufender Zug oder gemerkte Zeilenzahl).
            # Nur die VORGABE (kein Wunsch) gibt weiter Zeilen ab.
            _wunsch1142 = (int(getattr(self, "_bd_enden_zug1094", 0) or 0)
                           or int(self.settings.get("bau_multi_enden_zeilen")
                                  or 0))
            if _rol1141 is not None and _wunsch1142 > 0:
                return 0
            zh = (tbl.rowHeight(0) if tbl.rowCount() else 30) or 30
            rand = tbl.horizontalHeader().height() + 2 * tbl.frameWidth() + 2
            # (emm1081, Nutzer 27.11.2026, drittes Mal: "wenn details
            # ausgeklappt ist und man will die Endprodukte karte groesser
            # ziehen, drueckt es Details zusammen"). Die Untergrenze stand
            # bei ENDEN_SICHTBAR (5) - reichte der Platz nicht einmal dafuer
            # (Details offen, Warnzeilen, groessere Windows-Schrift), blieb
            # die Liste stehen und Qt quetschte den REST. Jetzt gibt die
            # Liste nach, bis EINE Zeile uebrig ist (sie hat eine eigene
            # Bildlaufleiste) - der Details-Block wird nie gequetscht.
            unten = 1
            weg = 0
            # NACHFASSEN: nach dem Schrumpfen kann die Mindesthoehe des
            # Fensters noch einmal anders ausfallen (gemessen in b993: bei
            # 6 Zeilen fehlte danach noch eine). Hoechstens so oft, wie es
            # Zeilen gibt.
            for _runde in range(max(1, tbl.rowCount())):
                # ERST VERWERFEN, DANN MESSEN (emm1011): direkt nach einem
                # Neuaufbau nennt das Layout noch die ALTE Mindesthoehe
                # (gemessen: 1258 statt 1378) - die Liste blieb auf 9 Zeilen
                # und lag ueber dem Rest (Nutzer-Bild 23.11.2026).
                # ... und zwar auf JEDER Ebene zwischen Liste und Fenster:
                # `setFixedHeight` meldet sich per Ereignis nach oben, eine
                # Ebene je Runde - die Timer feuern davor (gemessen: 0 ms
                # und 250 ms sahen beide noch 1258).
                _w1011 = tbl
                while _w1011 is not None and _w1011 is not dlg:
                    _w1011 = _w1011.parentWidget()
                    if _w1011 is not None and _w1011.layout() is not None:
                        _w1011.layout().invalidate()
                _inh1141.layout().activate()
                # Was das Fenster MINDESTENS braeuchte, minus was es hat. Das
                # Layout rechnet das selbst (Regel 8a) - die Liste geht mit
                # ihrer festen Hoehe 1:1 darin ein.
                # MIT DER ECHTEN FENSTERBREITE MESSEN (emm1140, Nutzer
                # 30.11.2026, fuenfte Meldung: Liste aufgezogen -> unterste
                # Zeile abgeschnitten; Details auf -> Zeilen uebereinander;
                # Menge + Enter -> Liste faellt auf 3-4 Zeilen). GEMESSEN an
                # der Testkopie: `minimumSize()` zaehlt umbrechende Zeilen
                # (Warnzeile, Summenzeile) nur EINZEILIG - 1147 statt der
                # wirklich noetigen 1189 px - und kippt je nach Zustand
                # (Folge 7, 4, 7, 3 Zeilen beim Verkleinern; der "b993-
                # Befund"). `totalMinimumHeightForWidth` rechnet den Umbruch
                # bei der echten Breite mit: im selben Durchlauf nichts mehr
                # gequetscht, Liste 7, 6, 5, 4 ... ohne Kippen.
                # Mit der VOLLEN Fensterbreite: steht gerade die Leiste da,
                # ist der Inhalt schmaler und bricht frueher um - gemessen
                # gab die Liste dann eine Zeile zu viel ab (Folge 4, 3, 4).
                _breite1141 = (_rol1141.width() if _rol1141 is not None
                               else dlg.width())
                _lay1140 = _inh1141.layout()
                fehl = ((_lay1140.totalMinimumHeightForWidth(_breite1141)
                         if _lay1140.hasHeightForWidth()
                         else _lay1140.minimumSize().height())
                        - dlg.height())
                if fehl <= 0:
                    break
                # Die GESETZTE Hoehe zaehlt, nicht die gerade gezeichnete
                # (emm1011): nach `setFixedHeight(9 Zeilen)` meldet
                # `height()` bis zum naechsten Layout-Durchlauf noch die
                # alten 5 - die Pruefung sah "schon klein genug" und liess
                # die 9 stehen.
                jetzt = int(round((tbl.minimumHeight() - rand) / float(zh)))
                # UNTER DIE VORGABE NUR, WENN ES REICHT (emm1081): kann die
                # Liste den Fehlbetrag ganz freimachen (bis EINE Zeile bleibt),
                # gibt sie auch unter ENDEN_SICHTBAR nach - dann wird der
                # Details-Block nicht mehr gequetscht. Fehlt mehr, als sie
                # hergeben kann (Fenster schlicht zu klein), bleibt es bei
                # der Vorgabe: fuenf Zeilen zu opfern braechte dem Rest dann
                # trotzdem keinen sauberen Platz.
                _vorgabe1081 = max(1, min(tbl.rowCount(), self.ENDEN_SICHTBAR))
                unten = 1 if fehl <= (jetzt - 1) * zh else _vorgabe1081
                neu = max(unten, jetzt - int(math.ceil(fehl / float(zh))))
                if neu >= jetzt:
                    break
                tbl.setFixedHeight(rand + zh * neu)
                weg += jetzt - neu
                # Unter der Vorgabe nur EIN gerechneter Schritt, kein
                # Nachfassen: die Mindesthoehe des Layouts kippt an manchen
                # Grenzen (b993-Befund) - weiteres Nachfassen liesse die
                # Liste sonst grundlos auf eine Zeile fallen.
                if neu < _vorgabe1081:
                    break
            return weg
        except RuntimeError:                 # Qt-Objekt schon geloescht
            pass
        return 0

    def _einzel_ende_klappe(self):
        """DER SCHALTER "End products" AUCH BEI EINEM ENDPRODUKT (emm1776,
        Nutzer 28.12.2026: "Hat man im Bauplan nur 1 endprodukt, kann man
        nicht den Knopf Endproducts klicken damit es ausgeklappt wird") - es
        gab ihn nur beim Buendel. Aufgeklappt steht dort dieselbe Zeile wie
        beim Buendel, nur zum Lesen: Menge und ME/TE stellt man beim
        Einzelplan daneben ein. Von Haus aus zu (eigene Einstellung)."""
        self._bd_einzel_tbl = tbl = self._bd_je_stueck_tabelle()
        self._bd_multi_body = tbl
        self._bd_multi_klapp = kl = QPushButton("")
        kl.setCheckable(True)
        kl.setCursor(Qt.PointingHandCursor)

        def stellen(offen):
            icons.klapp_setzen(kl, offen, t("End products"))
            kl.setToolTip(t("Hide the end product of this plan") if offen
                          else t("Show the end product of this plan: cost and "
                                 "profit per unit"))

        def geklickt(offen):
            stellen(bool(offen))
            self.settings["bau_einzel_ende_offen"] = bool(offen)
            try:
                config.save_settings(self.settings)
            except Exception:
                pass
        kl.setChecked(bool(self.settings.get("bau_einzel_ende_offen", False)))
        stellen(kl.isChecked())
        kl.toggled.connect(geklickt)

    def _multi_enden_karte(self, type_id, names, parent_layout):
        """Karte "Endprodukte" im Bauplan-Dialog - nur fuer ein Buendel.

        SIE IST DIE EINE STELLE, AN DER MAN JE ENDPRODUKT SCHRAUBT
        (Schritt 4). Beim Einzelplan sitzen ME/TE und "Eigene BPC" oben in
        der Kopfzeile - fuer EIN Endprodukt. Ein Buendel hat mehrere, und
        jedes kann anders sein (Nutzer, 19.09.2026: "aber jeder Plan hat
        doch seine eigene ME/TE wenn sie T2 sind"). Deshalb sind die Felder
        oben beim Buendel ausgeblendet und stehen stattdessen HIER, je
        Zeile - direkt neben den Kosten, die sie erzeugen.

        Spalten: Endprodukt | Menge | ME | TE | Eigene BPC | Runs/BPC |
        Kosten/Stk | Verkauf/Stk | Gewinn/Stk.

        ME/TE sind GESPERRT, solange die Invention regiert: eine erfundene
        BPC hat eine feste ME (2 % + Decryptor), da gibt es nichts
        einzustellen - das Feld zeigt den echten Wert und sagt im Tooltip,
        woher er kommt. Erst "Eigene BPC" gibt sie frei; dann ist es DEINE
        Kopie, und die Invention wird fuer dieses Ende aus der Rechnung
        genommen. Genau dieselbe Regel wie oben beim Einzelplan, nur je
        Zeile.

        Liefert die Auffrisch-Funktion, die rebuild() nach jedem Plan
        aufruft (self._bd_multi_refresh)."""
        if type_id != industry.BUENDEL_ID:
            self._bd_multi_refresh = None
            self._bd_multi_hoehe_neu = None
            self._bd_multi_tbl = None
            self._bd_multi_karte = None
            # EINZELPLAN: dieselbe Karte, nur der Kopf - damit "+ Add build
            # plan" an DERSELBEN Stelle und im selben Stil steht wie beim
            # Buendel (Nutzer 27.09.2026).
            _eb = getattr(self, "_bd_ende_btn", None)
            if _eb is not None and _eb.parentWidget() is None:
                _k1 = QFrame(); _k1.setObjectName("Card")
                _k1.setStyleSheet(
                    f"QFrame#Card {{ border: 1px solid {theme.toenung(theme.AMBER, 0.4)}; }}")
                _v1 = QVBoxLayout(_k1); _v1.setContentsMargins(14, 10, 14, 10)
                _h1 = QHBoxLayout(); _h1.setContentsMargins(0, 0, 0, 0)
                _t1 = QLabel(t("END PRODUCT OF THIS PLAN"))
                _t1.setStyleSheet(
                    f"color:{theme.AMBER}; font-weight:800; letter-spacing:1px;")
                _h1.addWidget(_t1)
                _h1.addSpacing(14)
                _h1.addWidget(_eb)
                _h1.addStretch()
                _v1.addLayout(_h1)
                # Die Absatz-Zeile (emm349) ist raus (emm391: Sold/day nur
                # noch in My Blueprints).
                parent_layout.addWidget(_k1)
                self._bd_ende_karte_einzel = _k1        # b-Suite
            self._einzel_ende_klappe()
            return None
        card = QFrame(); card.setObjectName("Card")
        card.setStyleSheet(f"QFrame#Card {{ border: 1px solid {theme.toenung(theme.AMBER, 0.4)}; }}")
        cv = QVBoxLayout(card); cv.setContentsMargins(14, 10, 14, 10); cv.setSpacing(6)
        # EINKLAPPBAR WIE "DETAILS" (Nutzer 23.09.2026: "ausserdem moechte
        # ich, dass man 'Endprodukte dieses Buendels' einklappen kann wie
        # der Details auch - standardmaessig aber offen"). Dieselbe Optik
        # wie dort: kleiner Knopf mit Pfeil, Cyan, am rechten Rand der
        # Ueberschrift.
        _kopf = QHBoxLayout()
        _kopf.setContentsMargins(0, 0, 0, 0)
        titel = QLabel(t("END PRODUCTS OF THIS BUNDLE"))
        titel.setStyleSheet(f"color:{theme.AMBER}; font-weight:800; letter-spacing:1px;")
        _kopf.addWidget(titel)
        # "+ ADD BUILD PLAN" HIER, nicht in der Leiste oben (Nutzer
        # 26.09.2026: "in der Endprodukt-Box drin, direkt unter 'Bundle'").
        # Der Knopf entsteht im Fenster (mw_bauplan_fenster) und wird beim
        # Buendel nur hier eingehaengt.
        _ende_btn = getattr(self, "_bd_ende_btn", None)
        if _ende_btn is not None and _ende_btn.parentWidget() is None:
            _kopf.addSpacing(14)
            _kopf.addWidget(_ende_btn)
        _kopf.addStretch()
        _klapp = QPushButton("")
        _klapp.setCheckable(True)
        # MIT TEXT statt nur Pfeil (emm578, Nutzer: der kleine Knopf ist
        # kaum zu finden).
        _klapp.setMinimumWidth(34)
        _klapp.setCursor(Qt.PointingHandCursor)
        _klapp.setStyleSheet(
            f"QPushButton{{border:1px solid {theme.BORDER}; border-radius:{theme.RAD_KLEIN}; "
            f"color:{theme.CYAN}; font-size:11px; padding:2px 8px; "
            f"background:{theme.PANEL2};}}"
            f"QPushButton:hover{{border-color:{theme.CYAN}; "
            f"background:{theme.PANEL};}}")
        _kopf.addWidget(_klapp)
        cv.addLayout(_kopf)
        # ALLES AUSSER DER UEBERSCHRIFT KOMMT IN EINEN KASTEN - nur der
        # laesst sich am Stueck verstecken, und die Ueberschrift bleibt
        # stehen, damit man die Karte wiederfindet.
        _body = QWidget()
        _bv = QVBoxLayout(_body)
        _bv.setContentsMargins(0, 0, 0, 0); _bv.setSpacing(6)
        # DIE ZWEI KAUF-SCHALTER DES BUENDELS (emm951, Nutzer 17.11.2026:
        # "Diese beiden Knoepfe muessen aber ersichtlich sein im Bauplan an
        # einem sinnvollen Ort" / "beide standardmaessig auf off"). Sie
        # stehen HIER, weil sie ueber genau diese Liste entscheiden: welches
        # Endprodukt gebaut und welches gekauft wird. Regel 7: kein
        # versteckter Wert - was rechnet, ist ein sichtbarer Haken.
        from PySide6.QtWidgets import QCheckBox as _KCB
        _kz = QHBoxLayout(); _kz.setContentsMargins(0, 0, 0, 0); _kz.setSpacing(18)
        _kb_billig = _KCB(t("Buy end products that are cheaper to buy"))
        _kb_billig.setToolTip(t(
            "On: an end product of this bundle is bought instead of built "
            "when buying it at the plan's hub costs less than building it. It "
            "then stands in the shopping list and gets no job. Without a sell "
            "order at the hub there is no comparison - it is built. Off "
            "(default): every end product is built."))
        _kb_faction = _KCB(t("Buy faction end products"))
        _kb_faction.setToolTip(t(
            "On: faction end products are bought, not built from LP "
            "blueprints. Off (default): they are built like every other end "
            "product."))
        _kb_billig.setChecked(bool(getattr(self, "_bd_enden_kauf_billig", False)))
        _kb_faction.setChecked(bool(getattr(self, "_bd_enden_kauf_faction", False)))

        def _kauf_schalter(_an=False):
            self._bd_enden_kauf_billig = bool(_kb_billig.isChecked())
            self._bd_enden_kauf_faction = bool(_kb_faction.isChecked())
            try:
                self._multi_opts_je_ende(self._bd_opts,
                                         getattr(self, "_bd_recipes", None))
            except Exception as _ke:
                self._log_exception("Multi-Bauplan: Kauf-Schalter", str(_ke))
            self._bd_plan_cache = None
            self._bd_tree_cache = None
            _fn = getattr(self, "_bd_full_rebuild", None)
            if _fn is not None:
                _fn()
        _kb_billig.toggled.connect(lambda _a=False: _kauf_schalter())
        _kb_faction.toggled.connect(lambda _a=False: _kauf_schalter())
        _kz.addWidget(_kb_billig); _kz.addWidget(_kb_faction)
        # ENDPRODUKTE OHNE BLAUPAUSE ENTFERNEN (emm1001). EIN KNOPF, KEIN
        # HAKEN: Entfernen laesst sich nicht "abhaken" - die Enden sind dann
        # aus dem Plan (und dem gespeicherten Plan) heraus.
        _ohne_bp_btn = QPushButton(t("Remove end products without blueprint"))
        _ohne_bp_btn.setCursor(Qt.PointingHandCursor)
        _ohne_bp_btn.setToolTip(t(
            "Takes every end product out of this bundle whose blueprint you "
            "do not own \u2013 for T2 the T1 original for the invention \u2013 or "
            "that needs a part you build without owning its blueprint. Bought "
            "end products and bought parts do not count. Uses the status of the Blueprints tab; you are "
            "asked before anything is removed."))
        _ohne_bp_btn.clicked.connect(lambda: self._multi_enden_ohne_bp_entfernen())
        _kz.addWidget(_ohne_bp_btn)
        self._bd_ohne_bp_btn = _ohne_bp_btn                  # b-Suite
        _kz.addStretch()
        _bv.addLayout(_kz)
        self._bd_kauf_cbs = (_kb_billig, _kb_faction)       # b-Suite
        # KEIN ERKLAERTEXT MEHR IN DER KARTE (emm391, Nutzer 04.10.2026:
        # "dieser Text oben im Bauplan ist unnoetiger Reizueberfluss, weg
        # damit"). Die Erklaerung (Menge/ME/TE/Own T2 BPC gelten je Ende, T2
        # nimmt ME/TE vom Decryptor) steht jetzt NUR im Tooltip der
        # Tabelle (gesetzt unten, sobald es sie gibt).
        # WARNUNG, WENN UNKLAR IST, OB ERFUNDEN WIRD (Nutzer 26.09.2026:
        # "Warnmeldung wenn nicht klar ist, ob man T2 noch baut ueber
        # Decryptoren oder alle Own T2 BPC sind"): ein T2-Ende OHNE Haken
        # "Eigene BPC", fuer das der Blaupausen-Cache eigene Kopien kennt -
        # der Plan erfindet dann (Datacores, Versuche), obwohl Kopien im
        # Hangar liegen. Versteckt, solange nichts unklar ist.
        _warn = QLabel("")
        _warn.setStyleSheet(f"color:{theme.AMBER}; font-weight:700;")
        _warn.setWordWrap(True)
        _warn.setVisible(False)
        _bv.addWidget(_warn)
        self._bd_multi_warn_lbl = _warn
        # Die Duennmarkt-Warnzeile (emm349) ist AUSGEBAUT (emm391, Nutzer
        # 04.10.2026: "unnoetiger Reizueberfluss, weg damit") - die
        # Absatz-Zahlen stehen nur noch in My Blueprints (Spalte Sold/day).
        # ISK EINMAL IN DIE KOPFZEILE statt dreimal je Zeile (Nutzer-Befund
        # 20.09.2026: Spalten zu schmal, Text abgeschnitten) - " ISK" hinter
        # jeder Zahl kostet rund 45 px je Geldspalte, hier also 135.
        SPALTEN = [t("End product"), t("Quantity"), t("ME"), t("TE"),
                   t("Own BPC"), t("Runs/BPC"), t("Copies"),
                   # ZWEIZEILIG (Nutzer-Befund 23.09.2026, sein Windows:
                   # "1361 px in 1334 px" - die Spalten passten nicht mehr
                   # nebeneinander, der Name bekam nur noch die Mindest-
                   # breite). Die Ueberschrift ist das Breiteste an diesen
                   # Spalten, nicht die Zahl darunter; auf zwei Zeilen
                   # braucht sie rund ein Drittel weniger Platz.
                   t("Cost/unit") + "\n(ISK)", t("Sell/unit") + "\n(ISK)",
                   t("Profit/unit, net") + "\n(ISK)",
                   # MARGE JE ENDE (Nutzer 29.09.2026: "multiplan sehe ich
                   # zwar den profit aber die einzelmarge waere noch schoen
                   # zu wissen"). Dieselbe Formel wie die grosse "Margin"
                   # oben: Gewinn netto / (Kosten + Anteil Fracht/Extra).
                   t("Margin") + "\n(%)",
                   # KEIN "Sold/day" MEHR HIER (emm391, Nutzer 04.10.2026:
                   # "diese Spalten Sold/Day sollten nicht im Bauplan sein,
                   # nur im My-Blueprints-Tab") - die Spalte und die
                   # Duennmarkt-Warnzeile aus emm349 sind raus; My
                   # Blueprints behaelt seine Sold/day-Spalte.
                   # HERAUSNEHMEN (Nutzer 26.09.2026: "einige Endprodukte
                   # lohnen sich nicht ... wir brauchen einen Knopf, um diese
                   # aus dem Multiplan wieder entfernen zu koennen").
                   ""]
        tbl = QTableWidget(0, len(SPALTEN))
        tbl.setHorizontalHeaderLabels(SPALTEN)
        tbl.setToolTip(t(
            "Quantity, ME/TE and \u201eOwn T2 BPC\u201c belong to EACH end product here. "
            "T2 ends take ME/TE from their decryptor (Invention tab); tick "
            "\u201eOwn T2 BPC\u201c to build from your own copy with its own values."))
        tbl.verticalHeader().setVisible(False)
        tbl.setEditTriggers(QTableWidget.NoEditTriggers)
        tbl.setSelectionMode(QTableWidget.NoSelection)
        # Mehr als ENDEN_SICHTBAR Enden: Bildlaufleiste rechts, zeilenweise.
        tbl.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        # BILDLAUFLEISTE GUT SICHTBAR (Nutzer 30.09.2026: "den Hinweis fuers
        # Scrollen finde ich daemlich, mach lieber die Scrollbar
        # ersichtlicher"): 12 px breit, Griff in Cyan auf dunkler Bahn.
        tbl.verticalScrollBar().setStyleSheet(
            f"QScrollBar:vertical{{width:12px; background:{theme.PANEL2}; "
            f"border-left:1px solid {theme.BORDER}; margin:0px;}}"
            f"QScrollBar::handle:vertical{{background:{theme.CYAN}; "
            f"min-height:28px; border-radius:{theme.RAD_KLEIN}; margin:2px;}}"
            f"QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical"
            f"{{height:0px;}}"
            f"QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical"
            f"{{background:none;}}")
        tbl.setVerticalScrollMode(QTableWidget.ScrollPerPixel)
        hh = tbl.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Stretch)
        for c in range(1, len(SPALTEN)):
            hh.setSectionResizeMode(c, QHeaderView.ResizeToContents)
        hh.setMinimumSectionSize(58)
        hh.setTextElideMode(Qt.ElideRight)
        for _c0, _txt0 in enumerate(SPALTEN):
            _hi0 = tbl.horizontalHeaderItem(_c0)
            if _hi0 is not None:
                _hi0.setToolTip(_txt0.replace("\n", " ")
                                or t("Remove from bundle"))
        tbl.setFocusPolicy(Qt.NoFocus)
        tbl.setToolTip(t(
            "Cost per unit = this product's share of the bundle: shared "
            "intermediates (and their surplus) are split by demand, its own job "
            "and invention costs are its own. The sum over all end products is "
            "exactly the bundle's total cost."))
        # BILDER DER ENDPRODUKTE (Nutzer 23.09.2026: "danach fehlen mir in
        # einem Multibuildplan immer noch die Icons der Endprodukte ganz
        # oben"). Geholt wird EINMAL je Ende und dann gemerkt: `_refresh`
        # laeuft bei jedem Neuaufbau, ein Abruf je Durchgang waere eine
        # Abruf-Lawine (dieselbe Ueberlegung wie bei der Plan-Liste des
        # Multi-Dialogs, nur andersherum entschieden - hier sind es die
        # wenigen Enden EINES Buendels, dort waren es alle Plaene).
        tbl.setIconSize(QSize(24, 24))
        _bv.addWidget(tbl)

        # RECHTSKLICK AUF EIN ENDPRODUKT (emm1064, Nutzer 27.11.2026: "im
        # Bauplan Rechtsklick auf ein Produkt soll ebenfalls die options ->
        # open market ingame mit sich bringen"). Die Tabelle hatte bisher gar
        # kein Menue. "Copy" kommt vom Verteiler dazu.
        def _enden_menue_bauen1064(pos):
            # Bauen und Zeigen getrennt: die b-Suite baut das Menue, ohne
            # dass ein echtes Popup offen bleibt.
            _r1064 = tbl.rowAt(pos.y())
            _i1064 = tbl.item(_r1064, 0) if _r1064 >= 0 else None
            _t1064 = _i1064.data(Qt.UserRole) if _i1064 is not None else None
            if not _t1064 or int(_t1064) <= 0:
                return None
            from .mw_basis import kontext_menue as _km1064
            _m1064 = _km1064(tbl)
            self._markt_aktion(_m1064, int(_t1064))
            self._wo_liegt_aktion(_m1064, int(_t1064), _i1064.text())
            return _m1064

        def _enden_menue1064(pos):
            _m1064 = _enden_menue_bauen1064(pos)
            if _m1064 is not None:
                _m1064.exec(tbl.viewport().mapToGlobal(pos))
        from .mw_basis import kopier_menue as _kop1064
        _kop1064(tbl, _enden_menue1064)
        self._bd_multi_enden_menue_bauen = _enden_menue_bauen1064
        # HOEHE ZIEHEN (emm991, Nutzer 22.11.2026): Griff direkt unter der
        # Tabelle. Gemerkt wird die ZEILENZAHL, nicht die Pixelhoehe - die
        # haengt an Schrift und Oberflaechen-Groesse. 0 = Vorgabe
        # (ENDEN_SICHTBAR). Nie mehr Zeilen, als es Enden gibt: darunter
        # stuende ein leerer Streifen (b85).
        self._bd_enden_zug1094 = 0               # neues Fenster: kein Zug

        def _griff_rand991():
            return (tbl.horizontalHeader().height()
                    + 2 * tbl.frameWidth() + 2)

        def _griff_zeilen991(px):
            _zh = (tbl.rowHeight(0) if tbl.rowCount() else 30) or 30
            _n = int(round((px - _griff_rand991()) / float(_zh)))
            return max(1, min(tbl.rowCount() or 1, _n))

        def _griff_ziehen991(px):
            _n = _griff_zeilen991(px)
            _zh = (tbl.rowHeight(0) if tbl.rowCount() else 30) or 30
            tbl.setFixedHeight(_griff_rand991() + _zh * _n)
            # (emm1142) Der Zug gilt schon WAEHREND der Pruefung - sonst
            # schoebe sie die Liste beim ersten Ziehen wieder zusammen.
            self._bd_enden_zug1094 = _n
            # emm993: nur so weit, wie Platz ist - gemerkt wird, was wirklich
            # steht, nicht was die Maus wollte.
            self._multi_enden_platz_pruefen()
            self._bd_enden_zeilen991 = _griff_zeilen991(tbl.height())
            self._bd_enden_zug1094 = _n          # Wunsch des laufenden Zugs

        def _griff_fertig991():
            self._bd_enden_zug1094 = 0           # Zug beendet
            _n = int(getattr(self, "_bd_enden_zeilen991", 0) or 0)
            if _n > 0:
                self.settings["bau_multi_enden_zeilen"] = _n
                config.save_settings(self.settings)

        def _griff_zurueck991():
            self._bd_enden_zug1094 = 0
            self._bd_enden_zeilen991 = 0
            self.settings["bau_multi_enden_zeilen"] = 0
            config.save_settings(self.settings)
            _griff_ziehen991(_griff_rand991() + ((tbl.rowHeight(0) or 30)
                                                 * self.ENDEN_SICHTBAR))
            self._bd_enden_zeilen991 = 0
            self._bd_enden_zug1094 = 0           # der Hilfs-Zug oben zaehlt nicht

        def _wunsch_hoehe1093():
            """Hoehe = Vorgabe oder gezogener Wunsch, danach so weit
            schrumpfen, wie im Fenster Platz fehlt."""
            _zh = tbl.rowHeight(0) if tbl.rowCount() else 30
            _n_sicht = max(1, min(tbl.rowCount(), self.ENDEN_SICHTBAR))
            # emm991: selbst gezogene Zeilenzahl gilt statt der Vorgabe.
            _wunsch991 = int(self.settings.get("bau_multi_enden_zeilen") or 0)
            # Ein GERADE laufender Zug am Griff gilt vor dem gemerkten Wert
            # (emm1094, von b991 gefangen): sonst setzte der verzoegerte
            # Nachlauf die Liste mitten im Ziehen auf den alten Wunsch
            # zurueck.
            _zug1094 = int(getattr(self, "_bd_enden_zug1094", 0) or 0)
            if _zug1094 > 0:
                _wunsch991 = _zug1094
            if _wunsch991 > 0:
                _n_sicht = max(1, min(tbl.rowCount(), _wunsch991))
            tbl.setFixedHeight(tbl.horizontalHeader().height()
                               + (_zh or 30) * _n_sicht
                               + 2 * tbl.frameWidth() + 2)
            self._multi_enden_platz_pruefen()

        def _nach1093():
            # NACH DER EREIGNISRUNDE VOM WUNSCH AUS NEU (emm1093, Nutzer
            # 28.11.2026: "wenn ich die endprodukt karte groesser ziehe und
            # dann die quantity aendere, rutscht die endproduktkarte wieder
            # zusammen und wird ganz klein"). Bisher schrumpften die zwei
            # verzoegerten Pruefungen NUR: hatte die erste Messung mitten
            # im Neuaufbau zu wenig Platz gesehen, blieb die Liste klein,
            # auch wenn der Platz Augenblicke spaeter wieder da war. Jetzt
            # setzen sie erst wieder die gewuenschte Hoehe und pruefen
            # dann - die Liste kommt zurueck, sobald es passt.
            try:
                _wunsch_hoehe1093()
            except RuntimeError:             # Fenster inzwischen geschlossen
                pass
        self._bd_multi_hoehe_nach = _nach1093            # b-Suite

        def _hoehe_setzen993():
            """Tabellenhoehe = Vorgabe oder gezogener Wunsch - und danach
            NIE mehr, als im Fenster Platz ist (emm993)."""
            _wunsch_hoehe1093()
            # AUCH WENN DAS FENSTER KLEINER WIRD (emm1081): bisher pruefte
            # die Liste nur beim Ziehen am Griff und beim Auf-/Zuklappen der
            # Details - wer das Fenster verkleinerte, quetschte den Rest
            # (gemessen: 133 px Fehlbetrag bei 1200 px Fensterhoehe).
            _dlg1081 = getattr(self, "_bd_dialog", None)
            if _dlg1081 is not None:
                from .mw_basis import bei_groesse as _bg1081
                # NUR PRUEFEN (schrumpfen), nicht neu setzen: sonst wuerfe
                # jede Groessenaenderung eine gerade gezogene, noch nicht
                # gemerkte Hoehe wieder um.
                _bg1081(_dlg1081, lambda: self._multi_enden_platz_nachfassen())
            # ... UND NOCH EINMAL NACH DER EREIGNISRUNDE (emm1011): was der
            # Neuaufbau erst danach zeigt (Warnzeilen, Details), zaehlt mit.
            QTimer.singleShot(0, _nach1093)
            # Die Mindesthoehe des Fensters steht erst fest, wenn auch die
            # nachgezogenen Texte gesetzt sind (gemessen: 1258 gleich danach,
            # 1378 kurz spaeter) - deshalb ein zweites Nachfassen.
            QTimer.singleShot(250, _nach1093)

        def _hoehe_neu993():
            try:
                _hoehe_setzen993()
            except RuntimeError:             # Fenster inzwischen geschlossen
                pass
        self._bd_multi_hoehe_neu = _hoehe_neu993

        _griff991 = HoehenGriff(lambda: tbl.height(), _griff_ziehen991,
                                _griff_fertig991, _griff_zurueck991)
        _griff991.setToolTip(t(
            "Drag down to show more end products without scrolling, drag up "
            "for fewer. Double-click: back to the default height."))
        _bv.addWidget(_griff991)
        self._bd_multi_griff = _griff991
        # DIE SUMME DAZUSCHREIBEN (Nutzer-Befund 20.09.2026: "ich bin mir
        # nicht sicher ob hier auch die Rechnung beider Plaene stimmt, im
        # Profit wirkt es falsch"). Er hatte die Spalte selbst addiert und
        # kam auf eine andere Zahl als oben - weil die Spalte damals brutto
        # war. Jetzt steht die Summe da und muss den grossen Gewinn treffen.
        _gsum = QLabel("")
        _gsum.setObjectName("Muted"); _gsum.setWordWrap(True)
        _bv.addWidget(_gsum)
        self._bd_multi_gewinn_lbl = _gsum
        # "Compare: alone vs. in bundle" ist seit 26.09.2026 AUSGEBAUT (Nutzer:
        # "ich moechte, dass der Profit pro Unit oben rechts stimmt, einfach
        # ohne Button"). Die Spalten Kosten/Stk und Gewinn/Stk stimmen jetzt
        # von selbst mit den grossen Feldern darunter ueberein (s.
        # `_gewinn_nachziehen`, Parameter `gesamt`).
        cv.addWidget(_body)
        parent_layout.addWidget(card)
        self._bd_multi_karte = card                # s. `bauplan_seite`
        self._bd_multi_tbl = tbl
        self._bd_multi_body = _body
        self._bd_multi_klapp = _klapp

        def _klapp_setzen(offen):
            # setVisible erst JETZT - `_body` haengt seit cv.addWidget im
            # Layout (b8-Falle: vorher waere daraus ein eigenes Fenster
            # geworden).
            _body.setVisible(bool(offen))
            icons.klapp_setzen(_klapp, offen,
                               # (emm1694) er sagt selbst, WAS er zeigt;
                               # (emm1751) offen oder zu sagt der Pfeil, wie
                               # bei "Details" - so bleibt er gleich klein
                               t("End products"))
            _klapp.setToolTip(t("Hide the end products of this bundle")
                              if offen else
                              t("Show the end products of this bundle"))

        def _klapp_geklickt(offen):
            _klapp_setzen(bool(offen))
            self.settings["bau_multi_enden_offen"] = bool(offen)
            try:
                config.save_settings(self.settings)
            except Exception:
                pass
        # STANDARD OFFEN (Nutzer-Vorgabe), der eigene Stand gewinnt.
        _offen0 = bool(self.settings.get("bau_multi_enden_offen", True))
        _klapp.setChecked(_offen0)
        _klapp_setzen(_offen0)
        _klapp.toggled.connect(_klapp_geklickt)

        def _ende_icon(tid):
            """Bild eines Endprodukts - einmal geholt, dann gemerkt."""
            _c = getattr(self, "_bd_multi_icons", None)
            if _c is None:
                _c = {}
                self._bd_multi_icons = _c
            if int(tid) not in _c:
                try:
                    _c[int(tid)] = self._item_pixmap(int(tid), size=32)
                except Exception:
                    _c[int(tid)] = None
            return _c[int(tid)]

        # EINMAL BAUEN, NUR ZAHLEN NACHFUEHREN: die Bedien-Elemente je Zeile
        # duerfen nicht bei jedem rebuild() neu entstehen - sonst verliert
        # das Feld, in dem man gerade tippt, den Fokus.
        self._bd_multi_zeilen = {}
        _anstoss = QTimer(tbl); _anstoss.setSingleShot(True); _anstoss.setInterval(250)

        def _neu_rechnen():
            # ME/TE/Own T2 BPC/Runs je Ende SOFORT im gespeicherten Plan merken
            # (Nutzer 28.09.2026) - vor dem Neurechnen, damit ein Fehler dort
            # die Eingabe nicht verliert.
            try:
                self._multi_je_ende_merken()
            except Exception as _me:
                self._log_exception("Multi-Bauplan: je Ende merken", str(_me))
            _fn = getattr(self, "_bd_full_rebuild", None)
            if _fn is not None:
                _fn()
        _anstoss.timeout.connect(_neu_rechnen)

        def _invention_regiert(tid):
            """Kommt die ME dieses Endes aus der Invention (statt aus dem
            Feld)? Genau die Frage, die `_invention_me_pct` beantwortet -
            hier mit derselben Quelle, nicht nachgebaut."""
            rec = getattr(self, "_bd_recipes", None)
            opts = getattr(self, "_bd_opts", None) or {}
            bp = (getattr(rec, "product_to_bp", None) or {}).get(int(tid))
            if not bp:
                return False
            return industry._invention_me_pct(bp[0], rec, opts) is not None

        def _kann_invention(tid):
            rec = getattr(self, "_bd_recipes", None)
            bp = (getattr(rec, "product_to_bp", None) or {}).get(int(tid))
            return bool(bp and bp[0] in (getattr(rec, "invention_for_bpc", None) or {}))

        def _zeile_bauen(r, tid):
            from PySide6.QtWidgets import QCheckBox as _CB, QSpinBox as _SB
            w = {}
            menge = _SB(); menge.setRange(1, 100000000)
            menge.setGroupSeparatorShown(True); menge.setKeyboardTracking(False)
            menge.setToolTip(t("How many of THIS end product the bundle builds."))
            me = _SB(); me.setRange(0, 10)
            te = _SB(); te.setRange(0, 20)
            obpc = _CB()
            obpc.setToolTip(t(
                "On: you already own a blueprint copy of this end product \u2013 its "
                "ME/TE below are yours to set, and invention is left out of the "
                "calculation for THIS product (no invention cost). Off: the ME "
                "comes from the invention (2 % base plus decryptor) and cannot "
                "be edited. A T1 copy for the invention does NOT belong here "
                "\u2013 the plan finds it by itself."))
            runs = _SB(); runs.setRange(1, 9999)
            runs.setToolTip(t(
                "How many runs does ONE of your own BPCs of this product have? "
                "The run planner never puts more than this into a single job."))
            # BREITEN GEDECKELT (Nutzer-Befund "zu wenig Platz"): die
            # Mengenspalte nahm sich 121 px, die dem Namen fehlten.
            # ABER NIE UNTER DEM, WAS DIE BOX BRAUCHT (Nutzer-Befund
            # 20.09.2026: "oben rechts sind die ME/TE abgeschnitten, kann man
            # nicht lesen/tippen"). Die 58 px reichten hier offscreen, auf
            # seinem Windows nicht - dort sind dieselben Widgets rund 1,85x
            # breiter (derselbe Befund wie bei b66). Deshalb GEMESSEN statt
            # geraten: sizeHint() kennt Ziffern, Pfeile und Rand des Themas.
            _deckel = []
            for _w, _c, _br in ((menge, 1, 88), (me, 2, 58), (te, 3, 58),
                                (runs, 5, 74)):
                _w.setMinimumWidth(46)
                tbl.setCellWidget(r, _c, _w)
                _deckel.append((_w, _br))
            _wrap = QWidget(); _hl = QHBoxLayout(_wrap)
            _hl.setContentsMargins(6, 0, 6, 0); _hl.addWidget(obpc)
            _hl.setAlignment(Qt.AlignCenter)
            tbl.setCellWidget(r, 4, _wrap)
            # KNOPF "AUS DEM BUENDEL NEHMEN" (Nutzer 26.09.2026). Das Fenster
            # wird mit den restlichen Enden neu geoeffnet - gespeichert wird
            # erst mit "Save build plan", wie jede andere Aenderung hier.
            raus = QPushButton("\u2715")
            # SICHTBAR UND ROT (Nutzer 26.09.2026: "das X ist etwas
            # abgeschnitten und rot soll es sein, damit man erkennt, was es
            # fuer ein Symbol ist"). Der Themen-Stil "Danger" hat 12 px
            # Polster links und rechts - in 30 px blieben 6 px fuer das X.
            # Eigene Regel ohne Polster, feste Groesse, Rahmen in Ruhe und
            # Hover gleich stark (sonst springt die Zeile).
            # HOEHE NICHT FEST (Nutzer 26.09.2026, Bild: "X noch
            # abgeschnitten"): das Themen-QSS gibt QTableWidget::item 5 px
            # Polster oben/unten, der Zell-Widget-Rahmen ist darum nur ~18 px
            # hoch - ein fest 24 px hoher Knopf verlor seinen unteren Rand.
            # Nachgestellt mit theme.QSS: Rahmen 18, Knopf 24 -> abgeschnitten.
            # Jetzt feste Breite, Hoehe = Zellrahmen (AlignHCenter statt
            # AlignCenter), also passt er bei jedem Polster ganz hinein.
            raus.setFixedWidth(28)
            raus.setMinimumHeight(0)
            raus.setStyleSheet(
                f"QPushButton{{color:{theme.RED}; border:1px solid {theme.RED}; "
                f"border-radius:{theme.RAD_KLEIN}; padding:0px; font-weight:800; "
                f"font-size:13px; background:transparent;}}"
                f"QPushButton:hover{{background:{theme.RED}; color:{theme.BG}; "
                f"border:1px solid {theme.RED};}}")
            raus.setToolTip(t("Remove this end product from the bundle. The "
                              "window reopens with the remaining ones; save "
                              "the plan to keep it."))
            raus.clicked.connect(lambda _c=False, _t=tid: self._multi_ende_entfernen(_t))
            _wr = QWidget(); _hr = QHBoxLayout(_wr)
            _hr.setContentsMargins(4, 0, 4, 0); _hr.addWidget(raus)
            _hr.setAlignment(Qt.AlignHCenter)
            tbl.setCellWidget(r, 11, _wr)   # emm391: Sold/day-Spalte raus, X rueckt auf 11
            w.update({"menge": menge, "me": me, "te": te, "obpc": obpc,
                      "runs": runs, "deckel": _deckel, "raus": raus})

            def _breiten():
                """Deckel nachziehen - ERST JETZT kennt die Box ihre Groesse.

                Beim Bauen ist sie noch nicht im Layout und hat noch keinen
                Wert; ihr sizeHint war hier 104 px und nach dem Fuellen 120.
                Ein einmal gesetzter Deckel schnitt sie also ab - genau das,
                was der Nutzer sah ("ME/TE abgeschnitten, kann man nicht
                lesen/tippen"). Dieselbe Falle wie adjustSize() ohne Layout.
                """
                from PySide6.QtWidgets import (
                    QStyle as _QS, QStyleOptionSpinBox as _QO)
                for _wx, _brx in _deckel:
                    # DIE ZAHL, DIE DRINSTEHT, NICHT DIE OBERGRENZE (Nutzer-
                    # Messung 24.09.2026: 100'000'000 machte die Spalte
                    # 194 px breit) - plus Reserve zum Tippen.
                    # RAND GEMESSEN, NICHT AUS DEM SIZEHINT (emm1752): der
                    # Stil von Windows 11 schlaegt je Feld 38 px fuer SEINE
                    # Pfeile auf, die das Thema gar nicht zeichnet (109 statt
                    # 71 px). Bei vier Feldern blieb vom Namen des
                    # Endprodukts nur "E..." (Nutzer-Bild 27.12.2026).
                    _op = _QO()
                    _wx.initStyleOption(_op)
                    _op.rect.setRect(0, 0, 200, 30)
                    _rand = 200 - _stil1844(_wx).subControlRect(
                        _QS.CC_SpinBox, _op, _QS.SC_SpinBoxEditField,
                        _wx).width()
                    _res = "00" if _wx is menge else "0"
                    _soll = _rand + 8 + max(
                        _wx.fontMetrics().horizontalAdvance(
                            _wx.textFromValue(_n) + _res)
                        for _n in (_wx.value(), 10))
                    _wx.setMaximumWidth(max(_brx, _soll))

            w["breiten"] = _breiten

            def _sperren():
                """ME/TE nur frei, wenn KEINE Invention regiert - und alles
                gesperrt, solange der PLAN eingefroren ist (Nutzer
                30.09.2026). Erst die Frost-Sperre loesen, dann frisch
                rechnen, zuletzt ggf. wieder sperren."""
                _alle = (menge, me, te, obpc, runs, raus)
                self._frost_widgets(_alle, False)
                _frei = not _invention_regiert(tid)
                me.setEnabled(_frei); te.setEnabled(_frei)
                _esi_je = int((getattr(self, "_bd_multi_esi_runs", None) or {}).get(
                    int(tid), 0) or 0)
                runs.setEnabled(bool(obpc.isChecked()) and _esi_je < 1)
                if _esi_je >= 1:
                    runs.setToolTip(t(
                        "Your copies in the hangar have {n} runs each (ESI) – "
                        "every job uses a whole copy.").format(n=_esi_je))
                else:
                    runs.setToolTip(t(
                        "How many runs does ONE of your own BPCs of this product have? "
                        "The run planner never puts more than this into a single job."))
                if not _frei:
                    me.setToolTip(t(
                        "Comes from the invention (2 % base plus decryptor) \u2013 an "
                        "invented copy has no researched ME. Tick \u201eOwn T2 BPC\u201c to "
                        "enter your own copy's value."))
                    te.setToolTip(me.toolTip())
                else:
                    me.setToolTip(t("Material efficiency of YOUR blueprint copy "
                                    "of this end product (0\u201310 %)."))
                    te.setToolTip(t("Time efficiency of YOUR blueprint copy of "
                                    "this end product (0\u201320 %)."))
                if self._bd_plan_fest():
                    # Das rote X bleibt frei (emm333): Entfernen fragt selbst
                    # und laesst die uebrigen Runs unangetastet.
                    self._frost_widgets((menge, me, te, obpc, runs), True, t(
                        "Plan frozen \u2013 this would change the plan. Unfreeze first (button \u201ePlan frozen \u2026\u201c at the top)."))
            w["sperren"] = _sperren

            def _menge_geaendert(v, _tid=tid):
                _neu = []
                for _a, _b in (getattr(self, "_bd_buendel_enden", None) or []):
                    _neu.append((int(_a), int(v) if int(_a) == int(_tid) else int(_b)))
                self._bd_buendel_enden = _neu
                self._bd_plan_cache = None      # Menge geaendert -> Plan neu
                _anstoss.start()

            def _me_geaendert(v, _tid=tid):
                self._bd_me_je_ende = dict(getattr(self, "_bd_me_je_ende", None) or {})
                self._bd_me_je_ende[int(_tid)] = float(v)
                self._multi_me_te_auffrischen()
                self._bd_plan_cache = None
                _anstoss.start()

            def _te_geaendert(v, _tid=tid):
                self._bd_te_je_ende = dict(getattr(self, "_bd_te_je_ende", None) or {})
                self._bd_te_je_ende[int(_tid)] = float(v)
                self._multi_me_te_auffrischen()
                self._bd_plan_cache = None
                _anstoss.start()

            def _obpc_geaendert(an, _tid=tid):
                self._bd_own_bpc_je_ende = dict(
                    getattr(self, "_bd_own_bpc_je_ende", None) or {})
                self._bd_own_bpc_je_ende[int(_tid)] = bool(an)
                if an:
                    # Das Feld "Runs/BPC" zeigt schon eine Zahl - die gilt
                    # ab jetzt (s. _multi_bp_je_ende, Einherji-Befund).
                    _r0 = dict(getattr(self, "_bd_own_bpc_runs_je_ende", None) or {})
                    if int(_r0.get(int(_tid), 0) or 0) < 1:
                        _r0[int(_tid)] = max(1, int(runs.value()))
                        self._bd_own_bpc_runs_je_ende = _r0
                # Die Uebersetzung in inv_manual_override MUSS hier passieren:
                # `_bd_opts` ueberlebt den rebuild, und der Rechenlauf-Zweig
                # in open_build_detail laeuft nur beim Oeffnen.
                try:
                    self._multi_opts_je_ende(self._bd_opts,
                                             getattr(self, "_bd_recipes", None))
                except Exception as _oe:
                    self._log_exception("Multi-Bauplan: Eigene BPC je Ende", str(_oe))
                self._multi_me_te_auffrischen()
                self._bd_plan_cache = None
                self._bd_tree_cache = None
                _sperren()
                _anstoss.start()

            def _runs_geaendert(v, _tid=tid):
                self._bd_own_bpc_runs_je_ende = dict(
                    getattr(self, "_bd_own_bpc_runs_je_ende", None) or {})
                self._bd_own_bpc_runs_je_ende[int(_tid)] = int(v)
                _anstoss.start()

            menge.valueChanged.connect(_menge_geaendert)
            me.valueChanged.connect(_me_geaendert)
            te.valueChanged.connect(_te_geaendert)
            obpc.toggled.connect(_obpc_geaendert)
            runs.valueChanged.connect(_runs_geaendert)
            if not _kann_invention(tid):
                # KORRIGIERT (20.09.2026, beim Ansehen der Karte aufgefallen):
                # hier stand `setEnabled(False)` mit der Begruendung, bei einem
                # T1-Ende gaebe es keine Invention zum Abwaehlen. Das stimmt,
                # der Haken ist trotzdem NICHT wirkungslos: er unterscheidet
                # "ich habe die BPO, unbegrenzt" von "ich habe eine Kopie mit
                # N Runs" - und genau daraus kommen Kopienzahl und der
                # Runplaner-Deckel (`_multi_bp_je_ende`). Ausgegraut war er
                # eine Stellschraube, die man BRAUCHT und nicht erreicht.
                obpc.setToolTip(t(
                    "This end product is not invented. On: you build it from a "
                    "blueprint COPY with a limited number of runs (below). Off: "
                    "you own the original and can run it as often as you like."))
            return w

        def _werte_setzen(w, tid, bpd=None):
            """Felder aus dem Zustand fuellen, OHNE einen rebuild auszuloesen.

            `bpd` ist die Blaupausen-Lage dieses Endes (`_multi_bp_je_ende`);
            damit zeigen auch die GESPERRTEN Felder die Zahlen, mit denen
            wirklich gerechnet wird - sonst stuende in "Runs/BPC" eine 1,
            waehrend die Spalte daneben "40 x 10 Runs" meldet."""
            _me = (getattr(self, "_bd_me_je_ende", None) or {}).get(int(tid))
            _te = (getattr(self, "_bd_te_je_ende", None) or {}).get(int(tid))
            _ob = bool((getattr(self, "_bd_own_bpc_je_ende", None) or {}).get(int(tid)))
            _ru = int((getattr(self, "_bd_own_bpc_runs_je_ende", None) or {}).get(
                int(tid), 0) or 0)
            _mg = 0
            for _a, _b in (getattr(self, "_bd_buendel_enden", None) or []):
                if int(_a) == int(tid):
                    _mg = int(_b)
            # ME/TE unter Invention: den ECHTEN Wert zeigen, nicht 0 -
            # sonst stuende im gesperrten Feld eine Zahl, die nichts mit der
            # Rechnung zu tun hat (Regel: keine erfundenen Zahlen anzeigen).
            if _invention_regiert(tid):
                _rec = getattr(self, "_bd_recipes", None)
                _opt = getattr(self, "_bd_opts", None) or {}
                _bp = (getattr(_rec, "product_to_bp", None) or {}).get(int(tid))
                # EINE Stelle fuer die Quellen-Wahl (emm826).
                _inv = (industry.invention_quelle_fuer_bp(_bp[0], _rec, _opt)
                        if _bp else None)
                try:
                    _o = industry.invention_outcome(
                        _inv[1], _inv[2],
                        industry.decryptor_fuer_bp(_bp[0], _opt)) if _inv else None
                except Exception:
                    _o = None
                if _o is not None:
                    # ME UND TE der erfundenen Kopie - beide aus DERSELBEN
                    # Rechnung wie die Kosten, nicht aus dem leeren Feld.
                    _me, _te = _o["me_pct"], _o["te_pct"]
            # "Runs/BPC" zeigt, WOMIT GERECHNET WIRD - fuer die erfundene
            # Kopie wie fuer die eigene. Vorher stand hier `not _ob`: bei
            # "Eigene BPC" ohne getippten Wert zeigte das Feld seine 1,
            # waehrend die Spalte daneben "1 x 52 runs" meldete (Nutzer-
            # Befund 21.09.2026, zwei Zahlen fuer dieselbe Sache). Jetzt
            # steht dort die Kopiengroesse aus dem Blaupausen-Cache; kennt
            # der Cache sie, gilt SIE (28.09.2026, eigene_kopie_lage) und
            # das Feld ist gesperrt, sonst die getippte Zahl.
            if bpd and int(bpd.get("runs", 0) or 0) >= 1:
                _ru = int(bpd["runs"])
            for _w, _v in ((w["menge"], max(1, _mg)), (w["me"], int(_me or 0)),
                           (w["te"], int(_te or 0)), (w["runs"], max(1, _ru))):
                _w.blockSignals(True); _w.setValue(int(_v)); _w.blockSignals(False)
            w["obpc"].blockSignals(True); w["obpc"].setChecked(_ob)
            w["obpc"].blockSignals(False)
            w["sperren"]()
            _br = w.get("breiten")
            if _br is not None:
                _br()

        # _absatz_fuellen (emm349: Spalte Sold/day + Duennmarkt-Warnung) ist
        # AUSGEBAUT (emm391, Nutzer 04.10.2026: "diese Spalten Sold/Day
        # sollten nicht im Bauplan sein, nur im My-Blueprints-Tab").

        def _refresh(plan):
            je = industry.buendel_kosten_je_ende(plan or {})
            _bp_je_ende = self._multi_bp_je_ende(plan) or {}
            pm = getattr(self, "_bd_pricemap", None) or {}
            hub_je = getattr(self, "_bd_hub_sell_je_ende", None) or {}
            # fuers Umsortieren per Spaltenkopf (emm852) gemerkt - der
            # Klick-Handler ruft _refresh mit genau diesem Plan erneut.
            self._bd_multi_plan_letzt = plan
            reihen = sorted(je.items(), key=lambda kv: names.get(kv[0], str(kv[0])))
            # SORTIEREN PER SPALTENKOPF (emm852, Discord Robust: "Can we
            # possibly have a option to sort these columns under End
            # Products Of This Bundle"). Die Folge kommt aus den
            # SICHTBAREN Zellwerten des letzten Stands (_sortieren
            # unten) - keine zweite Preisformel. Neue Enden, die darin
            # noch nicht vorkommen, haengen alphabetisch hinten an.
            _sf852 = getattr(self, "_bd_multi_sortfolge", None)
            if _sf852:
                _pos852 = {int(t0): i for i, t0 in enumerate(_sf852)}
                reihen = sorted(je.items(), key=lambda kv: (
                    _pos852.get(int(kv[0]), 10**9),
                    names.get(kv[0], str(kv[0]))))
            if tbl.rowCount() != len(reihen) or not self._bd_multi_zeilen:
                tbl.setRowCount(0)
                self._bd_multi_zeilen = {}
                for tid, _k in reihen:
                    r = tbl.rowCount(); tbl.insertRow(r)
                    _it0 = QTableWidgetItem(names.get(tid, f"#{tid}"))
                    _it0.setData(Qt.UserRole, int(tid))   # Rechtsklick (emm1064)
                    _px0 = _ende_icon(tid)
                    if _px0 is not None and not _px0.isNull():
                        _it0.setIcon(QIcon(_px0))
                    tbl.setItem(r, 0, _it0)
                    self._bd_multi_zeilen[int(tid)] = _zeile_bauen(r, int(tid))
            # FUER DEN GEWINN-NACHZUG (der laeuft erst, wenn Gebuehren,
            # Fracht und Extrakosten gerechnet sind - siehe rebuild()).
            self._bd_multi_je = dict(je)
            self._bd_multi_reihen = [int(tid) for tid, _k in reihen]
            # GEKAUFTE ENDEN (emm951): keine Blaupause, keine Invention -
            # also auch keine Decryptor-/Kopien-Warnung fuer sie.
            _gek951 = set(self._multi_gekaufte_enden(plan))
            _unklar = [(_tu, _nu) for _tu, _nu in self._multi_unklare_enden(plan)
                       if int(_tu) not in _gek951]
            _ohne_dec = [_td for _td in self._multi_enden_ohne_decryptor()
                         if int(_td) not in _gek951]
            _kcbs = getattr(self, "_bd_kauf_cbs", None)
            if _kcbs:
                self._frost_widgets(_kcbs, False)
                if self._bd_plan_fest():
                    self._frost_widgets(_kcbs, True, t(
                        "Plan frozen – unfreeze it first to change this."))
            _wl = getattr(self, "_bd_multi_warn_lbl", None)
            if _wl is not None:
                _warn_teile = []
                if _ohne_dec:
                    _warn_teile.append(t(
                        "\u26a0 No decryptor chosen yet for: {items}. Invention tab: "
                        "pick one or press \u201eAuto-Decryptor\u201c; "
                        "building from your own copy? Tick "
                        "\u201eOwn T2 BPC\u201c and enter its ME/TE.").format(
                            items=", ".join(names.get(tid, f"#{tid}")
                                            for tid in _ohne_dec)))
                if _unklar:
                    _warn_teile.append(t(
                        "\u26a0 Unclear whether you invent or build from your own "
                        "copies: {items}. The plan INVENTS these (datacores, "
                        "attempts) \u2013 tick \u201eOwn T2 BPC\u201c if you build "
                        "from the copies in your hangar.").format(
                            items=", ".join(
                                t("{name} ({n} own copies)").format(
                                    name=names.get(tid, f"#{tid}"), n=n)
                                for tid, n in _unklar)))
                _wl.setText("<br>".join(_warn_teile))
                _wl.setVisible(bool(_warn_teile))
            for r, (tid, k) in enumerate(reihen):
                w = self._bd_multi_zeilen.get(int(tid))
                if w is not None:
                    _werte_setzen(w, int(tid), _bp_je_ende.get(int(tid)))
                # KOPIEN JE ENDE (Schritt 4b): "3 \u00d7 10 Runs" - dieselbe
                # Rechnung, die auch den Runplaner deckelt. Ohne eigene oder
                # erfundene Kopie steht hier "\u221e" (BPO-Annahme wie bisher).
                _bpd = _bp_je_ende.get(int(tid))
                if int(tid) in _gek951:
                    _kop = NumericItem(t("bought"), -1)
                    _kop.setToolTip(t(
                        "This end product is bought, not built - it stands in "
                        "the shopping list and needs no blueprint and no job."))
                elif _bpd:
                    _kop = NumericItem(
                        # NUR ZAHLEN (Nutzer-Messung 24.09.2026: die Spalte
                        # war auf seinem Rechner 146 px breit - das Wort
                        # "runs" machte aus einer Zahlenspalte eine
                        # Textspalte). Was es bedeutet, steht im Tooltip.
                        "{n} \u00d7 {r}".format(n=_bpd["copies"], r=_bpd["runs"]),
                        _bpd["copies"])
                    _kop.setToolTip(t(
                        "How many blueprint copies of this end product the plan "
                        "needs, and how many runs each one carries. The run "
                        "planner never puts more than that into one job."))
                elif (getattr(self, "_bd_own_bpc_je_ende", None) or {}).get(int(tid)):
                    # EIGENE KOPIE, GROESSE UNBEKANNT: frueher wurde hier
                    # "alle Runs sind EINE Kopie" angenommen - daraus wurde
                    # EIN Job auf EINEM Slot (Nutzer: 51 Tage). Jetzt wird
                    # nichts geraten, und der Tooltip sagt, was fehlt.
                    _kop = NumericItem("\u221e", 0)
                    _kop.setToolTip(t(
                        "Own copy \u2013 but how many runs one copy carries is "
                        "unknown. Load your blueprints or type \u201eRuns/BPC\u201c, "
                        "otherwise the run planner cannot limit the jobs."))
                else:
                    _kop = NumericItem("\u221e", 0)
                    _kop.setToolTip(t("Assumed: you own the blueprint (unlimited "
                                      "runs) \u2013 no invention, no copies needed."))
                tbl.setItem(r, 6, _kop)
                tbl.setItem(r, 7, NumericItem(isk(k["je_stueck"], suffix=False),
                                              k["je_stueck"]))
                sell = hub_je.get(tid) or pm.get(tid)
                tbl.setItem(r, 8, NumericItem(
                    isk(sell, suffix=False) if sell else "\u2014", sell or 0.0))
                # DIE GEWINN-SPALTE FUELLT _gewinn_nachziehen - hier steht
                # noch kein Wert, weil Verkaufsgebuehren und Zuschlaege an
                # dieser Stelle im rebuild() noch gar nicht gerechnet sind.
                # Lieber ein Strich als eine Zahl, die etwas anderes meint
                # als ihre Ueberschrift.
                if tbl.item(r, 9) is None:
                    tbl.setItem(r, 9, NumericItem("\u2014", 0.0))
                if tbl.item(r, 10) is None:
                    tbl.setItem(r, 10, NumericItem("\u2014", 0.0))
            # Hoehe aus den echten Zeilen (geschaetzte 34 px liessen unter der
            # letzten Zeile einen leeren Streifen stehen) - GEDECKELT auf
            # ENDEN_SICHTBAR Zeilen, darueber laeuft die Tabelle mit eigener
            # Bildlaufleiste (Nutzer 26.09.2026, elf Enden: "wir koennen
            # nicht scrollen ... maximal 5 Endprodukte, dafuer eine
            # Scrollleiste rechts, so wie unten im Planer selbst").
            _hoehe_setzen993()
            self._multi_enden_spalten(tbl)

        def _gewinn_nachziehen(satz=0.0, fracht=0.0, extra=0.0, gesamt=None,
                               fracht_ende=None):
            """Gewinn je Endprodukt NETTO - damit die Spalte dasselbe meint
            wie der grosse "Total profit" darunter.

            Verkaufsgebuehren (Sales Tax + Broker) sind ein PROZENTSATZ auf
            den Verkaufspreis, lassen sich also je Ende exakt abziehen.
            Fracht und Extrakosten sind Pauschalen fuer den ganzen Plan; sie
            werden nach dem KOSTENANTEIL des Endes verteilt - dieselbe
            Aufteilung, mit der buendel_kosten_je_ende die Gesamtkosten
            zerlegt. Damit trifft die Summe der Spalte den Gesamtgewinn."""
            from ..sprache import t as _txt
            # fuers Umsortieren gemerkt (emm852): nach dem Neuaufbau muss
            # derselbe Nachzug wieder laufen, sonst stehen Striche.
            # (emm1146) `fracht_ende` {tid: ISK}: die Rueckfracht traegt jedes
            # Ende nach seinem EIGENEN Volumen, nicht nach Kostenanteil.
            self._bd_multi_gewinn_args = (satz, fracht, extra, gesamt,
                                          fracht_ende)
            _fe1146 = fracht_ende or {}
            je = getattr(self, "_bd_multi_je", None) or {}
            reihen = getattr(self, "_bd_multi_reihen", None) or []
            lbl = getattr(self, "_bd_multi_gewinn_lbl", None)
            if not je or not reihen:
                return None
            pm = getattr(self, "_bd_pricemap", None) or {}
            hub_je = getattr(self, "_bd_hub_sell_je_ende", None) or {}
            _kges = sum(float(k.get("gesamt") or 0.0) for k in je.values())
            _zuschlag = float(fracht or 0.0) + float(extra or 0.0)
            # AUF DIE GROSSE ZAHL DARUNTER ABGLEICHEN (Nutzer 26.09.2026,
            # Screenshot: Summe der Enden 2'828'364'637, "Total profit"
            # 2'838'554'463 - 10'189'826 auseinander, ebenso Build cost gegen
            # Summe Kosten/Stk x Menge). Ursache: die Aufteilung je Ende kommt
            # aus dem Plan (Preise aus dem Scan), die Kopfzeile rechnet nach
            # "Recalculate" mit dem ORDERBUCH (`mat_ladder`). Der Unterschied
            # wird nach Kostenanteil verteilt - derselbe Schluessel wie Fracht
            # und Extrakosten -, damit Spalte und Kopfzeile dieselbe Zahl sind.
            _skala = ((float(gesamt) / _kges) if (gesamt is not None and _kges > 0
                                                   and float(gesamt) > 0) else 1.0)
            summe, fehlt = 0.0, 0
            _vje1777 = {}          # emm1777: Verkaufspreis je Ende
            _gje1370 = {}          # emm1370: Netto-Gewinn je Stueck, je Ende
            _mje1386 = {}          # emm1386: Marge je Ende (Prozent)
            for r, tid in enumerate(reihen):
                k = je.get(tid) or je.get(int(tid)) or {}
                if r >= tbl.rowCount():
                    break
                sell = hub_je.get(tid) or pm.get(tid)
                if not sell or not k:
                    tbl.setItem(r, 9, NumericItem("\u2014", 0.0))
                    tbl.setItem(r, 10, NumericItem("\u2014", 0.0))
                    fehlt += 1
                    continue
                menge = max(1, int(k.get("menge") or 1))
                anteil = (float(k.get("gesamt") or 0.0) / _kges) if _kges else 0.0
                _je_st = float(k.get("je_stueck") or 0.0) * _skala
                # Kosten/Stk-Spalte mit derselben Zahl, die hier abgezogen wird.
                tbl.setItem(r, 7, NumericItem(isk(_je_st, suffix=False), _je_st))
                _fe_st = float(_fe1146.get(tid) or _fe1146.get(int(tid))
                               or 0.0) / menge
                g = (float(sell) * (1.0 - float(satz or 0.0))
                     - _je_st
                     - (_zuschlag * anteil / menge)
                     - _fe_st)
                summe += g * menge
                _gje1370[int(tid)] = float(g)
                _vje1777[int(tid)] = float(sell)
                it = NumericItem(isk(g, suffix=False), g)
                it.setForeground(QColor(theme.GREEN if g >= 0 else theme.RED))
                it.setToolTip(_txt(
                    "Sale price minus sales tax and broker fee ({pct} %), minus "
                    "this product's share of the build cost and of freight and "
                    "extra costs. Quantity \u00d7 this column, summed over all end "
                    "products, is the total profit above.").format(
                        pct=f"{float(satz or 0.0) * 100:.2f}"))
                tbl.setItem(r, 9, it)
                # MARGE: Gewinn je Stueck durch die Kosten je Stueck MIT dem
                # Anteil an Fracht/Extra - genau der Nenner der grossen
                # Marge (prof / (total + Fracht + Extra)); Summe ueber die
                # Enden gewichtet = die Marge oben.
                _kost_st = _je_st + (_zuschlag * anteil / menge) + _fe_st
                if _kost_st > 0:
                    _mg = g / _kost_st * 100.0
                    _mje1386[int(tid)] = float(_mg)
                    it_m = NumericItem(f"{_mg:+.1f} %", _mg)
                    it_m.setForeground(QColor(theme.GREEN if _mg >= 0 else theme.RED))
                    it_m.setToolTip(_txt(
                        "Net profit per unit divided by this product's cost per "
                        "unit (incl. its share of freight and extra costs) \u2013 "
                        "the same formula as the margin above."))
                else:
                    it_m = NumericItem("\u2014", 0.0)
                tbl.setItem(r, 10, it_m)
            # (emm1370) DIESELBE Zahl wie die Spalte - "Fill up freighter"
            # reiht die Enden danach. Enden ohne Verkaufspreis fehlen.
            self._bd_multi_gewinn_je = _gje1370
            self._bd_multi_sell_je = _vje1777
            # (emm1386) dieselbe Marge wie die Spalte - "Fill up freighter"
            # laesst Enden unter der Mindest-Marge stehen.
            self._bd_multi_marge_je = _mje1386
            if lbl is not None:
                if fehlt:
                    lbl.setText(_txt(
                        "{n} end product(s) have no sale price \u2013 the sum is "
                        "therefore incomplete.").format(n=fehlt))
                else:
                    lbl.setText(_txt(
                        "Sum over all end products: {v} ISK \u2013 this is the "
                        "total profit above.").format(
                            v=isk(summe, suffix=False)))
            # DIE SPALTEN NACHMESSEN: die Gewinn-Zahl entsteht erst hier -
            # beim Fuellen stand noch ein Strich, und die Spalte war so
            # schmal wie der Strich (Nutzer 26.09.2026: "Profit/U...").
            self._multi_enden_spalten(tbl)
            return summe

        def _sortieren(col):
            """Spaltenkopf-Klick (emm852): sortiert nach den SICHTBAREN
            Zellwerten und baut die Zeilen in dieser Folge neu.

            Qt-setSortingEnabled kommt hier NICHT in Frage: die Zeilen
            tragen Zell-WIDGETS (Mengen-Spinner, ME/TE, Own-BPC-Haken,
            Entfernen-Knopf), und Qt sortiert nur die Items - die
            Widgets blieben an ihren alten Zeilen kleben (dieselbe Lage
            wie Einkaufs-/Verkaufsliste, gleiche Loesung: die DATEN
            sortieren, Pfeil von Hand fuehren)."""
            if col not in (0, 6, 7, 8, 9, 10):
                return                        # Widget-/Knopf-Spalten
            reihen852 = getattr(self, "_bd_multi_reihen", None) or []
            if not reihen852:
                return
            cur, cur_asc = getattr(self, "_bd_multi_sort", (None, True))
            asc = (not cur_asc) if cur == col else True
            self._bd_multi_sort = (col, asc)
            werte = {}
            for r852, tid852 in enumerate(reihen852):
                it852 = tbl.item(r852, col)
                v852 = getattr(it852, "_value", None)
                if v852 is None:
                    # Spalte 0 ist Text; in den Zahlenspalten darf eine
                    # fehlende Zelle NIE als Text einsortiert werden
                    # (str gegen float wirft beim Sortieren).
                    v852 = ((it852.text().lower() if it852 is not None
                             else "") if col == 0 else float("-inf"))
                werte[int(tid852)] = v852
            self._bd_multi_sortfolge = [t0 for t0, _v in sorted(
                werte.items(), key=lambda kv: kv[1], reverse=not asc)]
            tbl.horizontalHeader().setSortIndicator(
                col, Qt.AscendingOrder if asc else Qt.DescendingOrder)
            # Neuaufbau in der neuen Folge, dann den Gewinn-Nachzug mit
            # den zuletzt benutzten Werten wiederholen.
            self._bd_multi_zeilen = {}
            _refresh(getattr(self, "_bd_multi_plan_letzt", None))
            _ga852 = getattr(self, "_bd_multi_gewinn_args", None)
            if _ga852:
                _gewinn_nachziehen(*_ga852)

        hh.setSectionsClickable(True)
        hh.setSortIndicatorShown(True)
        hh.sectionClicked.connect(_sortieren)
        self._bd_multi_sortieren = _sortieren     # Tests (b852)

        self._bd_multi_refresh = _refresh
        self._multi_gewinn_nachziehen = _gewinn_nachziehen
        return _refresh

    # ------------------------------------------- Mengen-Vorschlag (emm987)
    SUGG_TAGE = 90        # wie Market stats / Favoriten "Units/day"

    def _bd_sell_region(self):
        """(region_id | None, Hub-Name) des Verkaufs-Hubs dieses Bauplans."""
        from .. import hubs, store
        key = getattr(self, "_bd_sell_hub", None) or "jita"
        if isinstance(key, tuple) and key and key[0] == "struct":
            for f in self._market_structures():
                if f.get("structure_id") == int(key[1]):
                    _r = f.get("region_id") or f.get("region")
                    return (int(_r) if _r else None), str(f.get("name") or key[1])
            return None, str(key[1])
        _h1111 = hubs.nach_schluessel(key)         # auch Zusatz-Station
        if _h1111 is not None:
            return int(_h1111[2]), str(_h1111[1])
        return None, str(key)

    def _sugg_pct_fragen(self, vorgabe, hubname=""):
        """Prozent-Eingabe fuer "Suggested quantity" (emm990) - direkt beim
        Klick unter Tools. -> Zahl oder None (abgebrochen). Eigene Methode,
        damit die Pruefung sie ersetzen kann (kein modales Fenster)."""
        from PySide6.QtWidgets import QInputDialog
        _v, _ok = QInputDialog.getInt(
            self._tool_parent(), t("Suggested quantity"),
            # DER HUB STEHT IN DER FRAGE (Nutzer 22.11.2026: er rechnete mit
            # RD-G2R, im Plan stand "Sell in: Jita" - 1'686 Acolyte II
            # statt 17).
            t("Sell hub of this plan: {hub}\n"
              "Build how much of the daily trade volume of its region? (%)\n"
              "25 = a quarter of one day \u00b7 100 = one day \u00b7 300 = three days"
              ).format(hub=hubname),
            int(vorgabe), 1, 10000, 5)
        return int(_v) if _ok else None

    def _bd_menge_vorschlagen(self, pct=None):
        """Tools -> "Suggested quantity" (emm987, Nutzer 22.11.2026): je
        Endprodukt Menge = Anteil (beim Klick gefragt, Vorgabe 25 %) am Tagesvolumen in
        der Region des Verkaufs-Hubs. Historie wird im Hintergrund geholt
        (`scanner.history_cached`), gerechnet in `menge_aus_volumen`. Gesetzt
        werden die MENGENFELDER - deren Handler rechnen den Plan neu, wie
        von Hand getippt. Enden ohne Handelshistorie bleiben unveraendert
        und werden genannt. Eingefroren: nichts (die Mengen sind gesperrt)."""
        from .. import store
        from .mw_helpers import menge_aus_volumen
        if getattr(self, "_bd_frozen", None):
            self._flash_tip(t("The plan is frozen \u2013 its quantities are fixed."))
            return False
        _enden = [int(a) for a, _b in (getattr(self, "_bd_buendel_enden", None) or [])]
        _buendel = bool(_enden)
        if not _buendel:
            _tid0 = int(getattr(self, "_bd_type", 0) or 0)
            if _tid0 <= 0:
                return False
            _enden = [_tid0]
        region, hubname = self._bd_sell_region()
        if not region:
            self._flash_tip(t("The region of the sell hub \u201e{hub}\u201c is "
                              "unknown \u2013 no trade volume.").format(hub=hubname))
            return False
        if pct is None:
            pct = self._sugg_pct_fragen(
                int(self.settings.get("bau_sugg_pct", 25) or 25), hubname)
            if pct is None:
                return False                         # abgebrochen
        pct = max(1, int(pct))
        if int(self.settings.get("bau_sugg_pct", 25) or 25) != pct:
            self.settings["bau_sugg_pct"] = pct      # naechstes Mal Vorgabe
            config.save_settings_async(self.settings)
        tage = int(self.SUGG_TAGE)

        def job():
            from .. import scanner as _sc
            for _t in _enden:
                try:
                    _sc.history_cached(_t, region)
                except Exception:
                    break                       # Rate-Limit o. ae.
            return store.item_handel(region, _enden, tage)

        def done(handel):
            handel = handel or {}
            _namen = store.cached_names(_enden)
            gesetzt, ohne = [], []
            for _t in _enden:
                _m = menge_aus_volumen((handel.get(_t) or {}).get("vol"),
                                       tage, pct)
                if _m is None:
                    ohne.append(_namen.get(_t) or f"#{_t}")
                    continue
                if _buendel:
                    _w = (getattr(self, "_bd_multi_zeilen", None) or {}).get(_t)
                    _feld = (_w or {}).get("menge")
                else:
                    _feld = getattr(self, "_bd_qty_spin", None)
                    # EIN RUN IST UNTEILBAR: auf volle Runs AUFrunden.
                    _schritt = int(_feld.singleStep() or 1) if _feld is not None else 1
                    if _schritt > 1:
                        _m = ((_m + _schritt - 1) // _schritt) * _schritt
                if _feld is None:
                    continue
                _feld.setValue(int(_m))
                gesetzt.append((_t, int(_m)))
            _msg = t("{n} quantity(ies) set to {pct} % of the daily volume in "
                     "the region of {hub} ({tage}-day average).").format(
                         n=len(gesetzt), pct=pct, hub=hubname, tage=tage)
            if ohne:
                _msg += " " + t("No trade history, unchanged: {liste}").format(
                    liste=", ".join(ohne[:6]) + (" \u2026" if len(ohne) > 6 else ""))
            self._flash_tip(_msg, ms=getattr(self, "FLASH_LESEN_MS", 4000))
            self._bd_sugg_letzte = {"set": gesetzt, "none": ohne,
                                    "pct": pct, "region": region}
        from .. import workers as _wk987
        self._run(_wk987.Worker(job), done, overlay=False)
        return True

    # ------------------------------------ Frachter auffuellen (emm1370)
    def _bd_frachter_messen(self, mengen):
        """Volumen der Einkaufsliste (m3, MIT Puffer) und Plan-Kosten fuer
        ANDERE Endprodukt-Mengen - ueber DIESELBE Rechenkette wie der
        offene Plan (`_bd_plan_kette`, Zutaten aus dem letzten rebuild:
        `_bd_ketten_eingang`) und dieselben drei Schritte wie dessen
        Transport-Zeile (Puffer, Volumen, `transport_estimate`). Wirft, wenn
        kein Plan entsteht - ein Rechenfehler ist nie "0 m3, passt"."""
        from .. import reprocess
        ein = getattr(self, "_bd_ketten_eingang", None) or {}
        tid0 = int(ein["type_id"])
        if tid0 == industry.BUENDEL_ID:
            enden = [(int(a), int(mengen.get(int(a), b)))
                     for a, b in (getattr(self, "_bd_buendel_enden", None) or [])]
            rec = industry.buendel_rezepte(
                getattr(self, "_bd_recipes_basis", None) or self._bd_recipes,
                enden)
            # Dieselbe Unrefined-Wahl wie im offenen Plan (sie haengt an den
            # Preisen je Stueck, nicht an der Menge).
            rec = reprocess.rezepte_mit_unrefined(
                rec, getattr(self, "_bd_unrefined", None) or {})
            menge = 1
        else:
            rec = self._bd_recipes
            menge = int(mengen[tid0])
        plan, _p1370, _m1370 = self._bd_plan_kette(
            tid0, menge, ein["pfn"], rec, dict(ein["opts"]), ein.get("mh"),
            ein.get("namen") or {})
        if not isinstance(plan, dict) or "buy" not in plan:
            raise RuntimeError("no plan for these quantities")
        # (emm1603) dieselbe Menge wie die Frachtzeile des Fensters
        kauf = {x: self._buy_surplus_qty(m)
                for x, m in industry.kauf_zu_fahren(plan).items()}
        vols, _u1370 = self._item_volumes_with_esi_fix(kauf.keys())
        ti = industry.transport_estimate(
            kauf, vols,
            capacity_m3=float(self.settings.get("bau_transport_m3", 0) or 0))
        return {"vol": float(ti["volume"]),
                "kosten": float(plan.get("total_cost") or 0.0)}

    def _bd_frachter_schritte(self, tids):
        """{tid: Stueck je Schritt} = EINE ganze Blaupausen-Kopie (Runs je
        Kopie x Stueck je Run). Buendel: die Kopien-Lage der Endprodukte-
        Karte (`_multi_bp_je_ende`); ohne Eintrag (T1 mit Original) ein Run.
        Einzelplan: erfundene Kopie oder getippte "Runs/BPC", sonst ein Run."""
        rec = getattr(self, "_bd_recipes", None)
        p2b = getattr(rec, "product_to_bp", None) or {}
        buendel = bool(getattr(self, "_bd_buendel_enden", None))
        lage = self._multi_bp_je_ende() if buendel else {}
        aus = {}
        for tid in tids:
            tid = int(tid)
            bp = p2b.get(tid)
            je_run = max(1, int((bp[2] if bp else 1) or 1))
            if buendel:
                runs = int((lage.get(tid) or {}).get("runs") or 1)
            else:
                e = (getattr(self, "_bd_bp", None) or {}).get("end") or {}
                runs = 1
                if e.get("runs_known") and not e.get("bpo") and (
                        e.get("erfunden")
                        or int(getattr(self, "_bd_own_bpc_runs", 0) or 0) > 0):
                    runs = int(e.get("runs") or 1)
            aus[tid] = je_run * max(1, runs)
        return aus

    def _bd_frachter_hindernisse(self):
        """[Text] - was fehlt, bevor "Fill up freighter" rechnen kann
        (Nutzer 11.12.2026: "die voraussetzungen dafuer muessen aber erfuellt
        sein, sind sie es nicht, kommt ein popup und sagt einem was man noch
        tun muss")."""
        aus = []
        if getattr(self, "_bd_frozen", None):
            aus.append(t("The plan is frozen \u2013 unfreeze it first."))
        try:
            cap = float(self.settings.get("bau_transport_m3", 0) or 0)
        except (TypeError, ValueError):
            cap = 0.0
        if cap <= 0:
            aus.append(t("\u201eCargo hold\u201c (m\u00b3 per trip) is 0 \u2013 enter the size of one freighter first."))
        try:
            hubs = len(self._bd_buy_hub_locs() or [])
        except Exception:
            hubs = 0
        if hubs > 1:
            aus.append(t("Not available yet with several buy hubs \u2013 every hub has its own last freighter."))
        ein = getattr(self, "_bd_ketten_eingang", None)
        if (not ein or int(ein.get("type_id") or 0)
                != int(getattr(self, "_bd_type", 0) or 0)):
            aus.append(t("The plan is not calculated yet \u2013 wait a moment and try again."))
        return aus

    def _bd_frachter_hinweis(self, zeilen):
        """Das Popup. Eigene Methode, damit die Pruefung sie ersetzen kann
        (kein modales Fenster im Testlauf)."""
        from PySide6.QtWidgets import QMessageBox
        QMessageBox.information(self._tool_parent(), t("Fill up freighter"),
                                "\n\n".join(str(z) for z in zeilen))

    def _bd_frachter_grund_text(self, erg):
        """Der Satz zu einem Ergebnis OHNE Aenderung."""
        g = erg.get("grund")

        def _z(x):
            return f"{int(round(float(x or 0))):,}".replace(",", "'")
        if g == "kein_frachtraum":
            return t("\u201eCargo hold\u201c (m\u00b3 per trip) is 0 \u2013 enter the size of one freighter first.")
        if g == "leer":
            return t("The shopping list is empty \u2013 there is nothing to haul.")
        if g == "voll":
            return t("The last freighter is already {pct} % full \u2013 nothing to add.").format(
                pct=int(float(erg.get("fuell_alt") or 0) * 100))
        if g == "kein_gewinn":
            if erg.get("unter_marge"):
                return t("Every end product with a profit is below the minimum margin of {pct} % \u2013 nothing is raised.").format(
                    pct=int(erg.get("min_marge") or 0))
            return t("No end product with a sale price and a profit \u2013 nothing is raised.")
        if g == "kein_volumen":
            return t("More of the profitable end products adds no freight volume (your stock covers it) \u2013 nothing is raised.")
        if g == "gedeckelt":
            return t("Every profitable end product is already at its cap ({pct} % of the daily trade volume) or has no trade history \u2013 nothing is raised.").format(pct=int(erg.get("deckel_pct") or 0))
        if g == "kein_platz":
            return t("The free space in the last freighter ({v} m\u00b3) is smaller than one more blueprint copy of any profitable end product.").format(v=_z(erg.get("frei")))
        return t("The plan could not be calculated for other quantities \u2013 nothing was changed.")

    def _bd_frachter_marge_fragen(self):
        """Das Fenster vor "Fill up freighter": nur noch die Mindest-Marge
        (emm1390 - der Markt-Deckel wird nicht mehr gefragt). -> True oder
        None (abgebrochen). Eigene Methode, damit die Pruefung sie ersetzen
        kann."""
        from PySide6.QtWidgets import QDialog
        dlg = self._bd_frachter_frage_bauen()
        if dlg.exec() != QDialog.Accepted:
            return None
        _mm = int(dlg._marge.value())
        if self.settings.get("bau_fill_min_marge") != _mm:
            self.settings["bau_fill_min_marge"] = _mm
            config.save_settings_async(self.settings)
        return True

    def _bd_frachter_frage_bauen(self):
        """Das Fenster vor "Fill up freighter" (emm1386/emm1390): die
        Mindest-Marge - und KEIN Markt-Deckel mehr. -> QDialog (nicht
        gezeigt) mit `_marge`."""
        from PySide6.QtWidgets import (QDialog, QVBoxLayout, QFormLayout,
                                       QLabel, QSpinBox, QDialogButtonBox)
        from .mw_helpers import FRACHTER_MIN_MARGE
        dlg = QDialog(self._tool_parent())
        dlg.setWindowTitle(t("Fill up freighter"))
        lay = QVBoxLayout(dlg)
        kopf = QLabel(t("Raises the end products until the last freighter is full.\nEnd products below the minimum margin keep their quantity (0 = off)."))
        kopf.setWordWrap(True)
        lay.addWidget(kopf)
        form = QFormLayout()
        marge = QSpinBox()
        marge.setRange(0, 1000)
        marge.setSingleStep(5)
        marge.setSuffix(" %")
        _mm = self.settings.get("bau_fill_min_marge")
        marge.setValue(FRACHTER_MIN_MARGE if _mm is None else int(_mm))
        form.addRow(t("Minimum margin:"), marge)
        lay.addLayout(form)
        bb = QDialogButtonBox()
        bb.addButton(t("OK"), QDialogButtonBox.AcceptRole)
        bb.addButton(t("Cancel"), QDialogButtonBox.RejectRole)
        bb.accepted.connect(lambda: dlg.accept())
        bb.rejected.connect(lambda: dlg.reject())
        lay.addWidget(bb)
        dlg._marge = marge
        return dlg

    def _bd_frachter_vorschau_bauen(self, erg, namen, schritte, kurz=None,
                                    voll=None):
        """Die Vorschau als normale Tabelle (alt -> neu je Ende), darunter
        Fuellstand, Volumen und Kosten. Geaendert ist noch NICHTS.
        Bis zu drei Wege, `dlg._wahl` sagt, welcher beim Uebernehmen gilt:
        "fill" (erhoehen mit dem eingegebenen Deckel), "voll" (emm1372: mit
        dem kleinsten Deckel, der den Frachter fuellt) und "cut" (emm1371:
        auf volle Frachter kuerzen)."""
        from PySide6.QtWidgets import (QDialog, QVBoxLayout, QTableWidget,
                                       QTableWidgetItem, QDialogButtonBox,
                                       QHeaderView, QRadioButton)
        from .mw_basis import NumericItem

        def _z(x):
            return f"{int(round(float(x or 0))):,}".replace(",", "'")

        def _zs(x):
            return ("\u2212" if float(x or 0) < 0 else "+") + _z(abs(float(x or 0)))

        def _pz(e):
            return int(float(e.get("fuell_neu") or 0) * 100)

        def _liste(tids):
            nn = [str(namen.get(x) or f"#{x}") for x in tids]
            return ", ".join(nn[:6]) + (" \u2026" if len(nn) > 6 else "")
        varianten = {}
        if not erg.get("grund"):
            varianten["fill"] = erg
        if voll and not voll.get("grund"):
            varianten["voll"] = voll
        if kurz and not kurz.get("grund"):
            varianten["cut"] = kurz
        dlg = QDialog(self._tool_parent())
        dlg.setWindowTitle(t("Fill up freighter"))
        v = QVBoxLayout(dlg)
        radios = {}
        if "cut" in varianten or "voll" in varianten:
            _n_f = int(erg.get("fahrten") or 0)
            if "voll" in varianten and "fill" in varianten:
                radios["fill"] = QRadioButton(t("Keep the cap at {pct} %: freighter {n} gets {b} % full").format(
                    pct=int(erg.get("deckel_pct") or 0), n=_n_f, b=_pz(erg)))
            else:
                radios["fill"] = QRadioButton(t("Raise: fill up freighter {n}").format(n=_n_f))
            if "voll" in varianten:
                radios["voll"] = QRadioButton(t("Raise the cap to {pct} % of the daily volume: freighter {n} gets {b} % full").format(
                    pct=int(voll.get("deckel_pct") or 0),
                    n=int(voll.get("fahrten") or 0), b=_pz(voll)))
            if "cut" in varianten:
                radios["cut"] = QRadioButton(t("Cut down: {n} full freighter(s) instead of {m}").format(
                    n=int(kurz.get("fahrten") or 0),
                    m=int(kurz.get("fahrten_alt") or 0)))
            for _rb in radios.values():
                v.addWidget(_rb)
            if "fill" not in varianten:
                # Mit dem eingegebenen Deckel geht nichts - der Grund steht
                # dabei.
                radios["fill"].setEnabled(False)
                radios["fill"].setToolTip(self._bd_frachter_grund_text(erg))
        kopf = QLabel("")
        kopf.setStyleSheet(f"font-weight:700; color:{theme.AMBER};")
        v.addWidget(kopf)
        tbl = QTableWidget(0, 5)
        tbl.setHorizontalHeaderLabels([t("End product"), t("Now"), t("New"), t("Change"),
                                       t("One copy")])
        tbl.verticalHeader().setVisible(False)
        tbl.setEditTriggers(QTableWidget.NoEditTriggers)
        tbl.setSelectionMode(QTableWidget.NoSelection)
        tbl.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        for c in (1, 2, 3, 4):
            tbl.horizontalHeader().setSectionResizeMode(
                c, QHeaderView.ResizeToContents)
        from .mw_basis import kopier_menue as _kop1375
        _kop1375(tbl)                # Rechtsklick -> Copy, wie jede Tabelle
        v.addWidget(tbl, 1)
        info = QLabel("")
        info.setWordWrap(True)
        v.addWidget(info)
        neben = QLabel("")
        neben.setWordWrap(True)
        neben.setObjectName("Muted")
        v.addWidget(neben)

        def _zeigen(key):
            e = varianten[key]
            dlg._wahl = key
            if key == "cut":
                kopf.setText(t("{a} \u2192 {b} freighter(s), the last one {p} % full").format(
                    a=int(e.get("fahrten_alt") or 0),
                    b=int(e.get("fahrten") or 0), p=_pz(e)))
            else:
                kopf.setText(t("Freighter {n} of {n}: {a} % \u2192 {b} % full").format(
                    n=int(e.get("fahrten") or 0),
                    a=int(float(e.get("fuell_alt") or 0) * 100), b=_pz(e)))
            zeilen = sorted((e.get("geaendert") or {}).items(),
                            key=lambda kv: str(namen.get(kv[0]) or kv[0]).lower())
            tbl.setRowCount(len(zeilen))
            for r, (tid, (alt, neu)) in enumerate(zeilen):
                tbl.setItem(r, 0, QTableWidgetItem(
                    str(namen.get(tid) or f"#{tid}")))
                for c, w in ((1, alt), (2, neu), (3, neu - alt),
                             (4, (schritte or {}).get(tid) or 1)):
                    it = NumericItem(_zs(w) if c == 3 else _z(w), float(w))
                    it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                    tbl.setItem(r, c, it)
            info.setText("\n".join([
                t("Shopping list volume: {a} \u2192 {b} m\u00b3 ({cap} m\u00b3 per trip)").format(a=_z(e.get("vol_alt")), b=_z(e.get("vol_neu")),
                               cap=_z(e.get("cap"))),
                t("Build cost of the plan: {d} ISK").format(d=_zs(float(e.get("kosten_neu") or 0)
                                      - float(e.get("kosten_alt") or 0)))]))
            zusatz = []
            if key != "cut":
                if e.get("ohne_gewinn"):
                    zusatz.append(t("Not raised (no profit or no sale price): {liste}").format(liste=_liste(e["ohne_gewinn"])))
                if e.get("ohne_volumen"):
                    zusatz.append(t("Not raised (more of it adds no freight volume): {liste}").format(liste=_liste(e["ohne_volumen"])))
                if e.get("gedeckelt"):
                    zusatz.append(t("At the cap of {pct} % of the daily trade volume: {liste}").format(
                        pct=int(e.get("deckel_pct") or 0),
                        liste=_liste(e["gedeckelt"])))
                if e.get("ohne_historie"):
                    zusatz.append(t("Not raised (no trade history): {liste}").format(liste=_liste(e["ohne_historie"])))
                if e.get("unter_marge"):
                    zusatz.append(t("Not raised (margin below {pct} %): {liste}").format(
                        pct=int(e.get("min_marge") or 0),
                        liste=_liste(e["unter_marge"])))
                zusatz.append(t("Quantities grow in whole blueprint copies. Nothing changes until you apply."))
            else:
                zusatz.append(t("Quantities shrink in whole blueprint copies: loss-making end products first, then the one with the least profit per m\u00b3. Nothing changes until you apply."))
            neben.setText("\n".join(zusatz))

        for _k1371, _rb in radios.items():
            _rb.toggled.connect(
                lambda an, _key=_k1371: _zeigen(_key) if an else None)
        _start = next(x for x in ("fill", "voll", "cut") if x in varianten)
        if radios:
            radios[_start].setChecked(True)
        _zeigen(_start)
        bb = QDialogButtonBox()
        ok = bb.addButton(t("Apply quantities"), QDialogButtonBox.AcceptRole)
        bb.addButton(t("Cancel"), QDialogButtonBox.RejectRole)
        ok.setObjectName("Primary")
        bb.accepted.connect(lambda: dlg.accept())
        bb.rejected.connect(lambda: dlg.reject())
        v.addWidget(bb)
        _n1371 = max(len(x.get("geaendert") or {}) for x in varianten.values())
        dlg.resize(680, min(700, 320 + 30 * max(1, _n1371)))
        dlg._tab = tbl
        dlg._kopf = kopf
        dlg._radios = radios
        dlg._zeigen = _zeigen
        self._bd_frachter_dlg = dlg
        return dlg

    def _bd_frachter_vorschau(self, erg, namen, schritte, kurz=None, voll=None):
        """Zeigt die Vorschau; -> "fill" / "voll" / "cut" (uebernehmen) oder
        False."""
        from PySide6.QtWidgets import QDialog
        dlg = self._bd_frachter_vorschau_bauen(erg, namen, schritte, kurz, voll)
        if dlg.exec() != QDialog.Accepted:
            return False
        return dlg._wahl

    def _bd_frachter_lage(self):
        """(mengen, gewinn, felder) des offenen Plans - Buendel oder
        Einzelplan. None, wenn es nichts zu fuellen gibt.

        EIN ENDE (Einzelplan): es gibt nichts zu waehlen - die Gewinn-
        Schranke gilt nur fuer die Auswahl UNTER mehreren Enden."""
        buendel = [(int(a), int(b))
                   for a, b in (getattr(self, "_bd_buendel_enden", None) or [])]
        if buendel:
            mengen = dict(buendel)
            gewinn = dict(getattr(self, "_bd_multi_gewinn_je", None) or {})
            _zl = getattr(self, "_bd_multi_zeilen", None) or {}
            felder = {x: (_zl.get(x) or {}).get("menge") for x in mengen}
            return mengen, gewinn, felder
        tid0 = int(getattr(self, "_bd_type", 0) or 0)
        feld0 = getattr(self, "_bd_qty_spin", None)
        if tid0 <= 0 or feld0 is None:
            return None
        return {tid0: int(feld0.value())}, {tid0: 1.0}, {tid0: feld0}

    def _bd_frachter_fuellen(self, bestaetigen=None, deckel_pct=None,
                             handel=None):
        """Tools -> "Fill up freighter" (emm1370/emm1371): erhoeht die Mengen
        der Endprodukte, bis die LETZTE Frachtfahrt der Einkaufsliste
        moeglichst voll ist - ohne eine neue Fahrt anzufangen. Einzelplan
        und Buendel. Gerechnet in `mw_helpers.frachter_auffuellen` (reihum,
        bestes Ende zuerst, ganze Kopien), gemessen mit
        `_bd_frachter_messen`. Gesetzt werden die MENGENFELDER - deren
        Handler rechnen den Plan neu, wie von Hand getippt -, und erst nach
        der bestaetigten Vorschau.

        KEIN MARKT-DECKEL MEHR BEIM KLICK (emm1390, Nutzer 13.12.2026: "fill up
        freigheter egal lass das mite dedm Volumen , einfach frachter
        fuellen fertig"): der Klick rechnet immer OHNE Deckel und holt keine
        Handelshistorie mehr; ein frueher gemerkter Deckel
        (`bau_fill_cap_pct`) rechnet nichts mehr (Regel 7a). Gefragt wird
        nur noch die Mindest-Marge, und nur bei mehreren Enden. Der
        Deckel-Rechenweg (emm1371/1372) bleibt geprueft im Code, ist aber
        nur noch ueber die Parameter erreichbar.
        `deckel_pct`/`handel` vorgegeben: nichts wird gefragt oder geholt
        (Testlauf). `bestaetigen(erg)` ersetzt das Vorschau-Fenster und
        liefert True/"fill", "cut" oder False.
        -> True, wenn Mengen gesetzt wurden ODER der Abruf gestartet ist."""
        hind = self._bd_frachter_hindernisse()
        if hind:
            self._bd_frachter_hinweis([t("Fill up freighter is not possible yet:")] + hind)
            return False
        lage = self._bd_frachter_lage()
        if lage is None:
            return False
        if deckel_pct is None:
            # (emm1390) nur noch die Mindest-Marge - und die nur, wenn es
            # unter mehreren Enden etwas zu waehlen gibt.
            if len(lage[0]) > 1 and self._bd_frachter_marge_fragen() is None:
                return False                         # abgebrochen
            deckel_pct = 0
        return self._bd_frachter_rechnen(lage, max(0, int(deckel_pct)),
                                         handel or {}, bestaetigen)

    def _bd_frachter_rechnen(self, lage, pct, handel, bestaetigen=None):
        """Der rechnende Teil von "Fill up freighter": Deckel bilden,
        auffuellen, und - wo es passt - die beiden anderen Wege gleich
        mitrechnen: "voll" (emm1372: reicht der Deckel nicht, der kleinste
        Deckel, mit dem der Frachter voll wird) und "cut" (emm1371: die
        letzte Fahrt ist fast leer). Dann Vorschau, Mengen setzen.
        -> True, wenn gesetzt."""
        import time as _zeit1372
        from PySide6.QtWidgets import QApplication
        from .mw_helpers import (frachter_auffuellen, frachter_kuerzen,
                                 frachter_deckel, frachter_deckel_fuer_voll,
                                 frachter_unter_marge, FRACHTER_MIN_MARGE,
                                 FRACHTER_KUERZEN_BIS, FRACHTER_OHNE_DECKEL,
                                 FRACHTER_VOLL_AB)
        from .. import store
        mengen, gewinn, felder = lage
        schritte = self._bd_frachter_schritte(list(mengen))
        cap = float(self.settings.get("bau_transport_m3", 0) or 0)
        tage = int(self.SUGG_TAGE)

        # (emm1386) MINDEST-MARGE: Enden darunter werden nicht erhoeht -
        # fuer das AUFFUELLEN zaehlen sie wie "ohne Gewinn"; das Kuerzen
        # rechnet weiter mit dem echten Gewinn (sonst fielen sie dort als
        # vermeintliche Verlust-Enden zuerst heraus). Nur bei mehreren Enden.
        _mm1386 = self.settings.get("bau_fill_min_marge")
        try:
            min_marge = max(0, int(FRACHTER_MIN_MARGE if _mm1386 is None
                                   else _mm1386))
        except (TypeError, ValueError):
            min_marge = FRACHTER_MIN_MARGE
        unter = (frachter_unter_marge(
            getattr(self, "_bd_multi_marge_je", None), min_marge, list(mengen))
            if len(mengen) > 1 else [])
        unter = [x for x in unter if float(gewinn.get(x) or 0) > 0]
        gew_fuell = dict(gewinn)
        for _x1386 in unter:
            gew_fuell[_x1386] = 0.0

        def _hoechst(prozent):
            deckel, ohne = frachter_deckel(handel, tage, prozent, list(mengen))
            aus = dict(deckel)
            for x in ohne:
                aus[x] = 0             # ohne Historie: waechst nicht
            return aus, ohne
        hoechst, ohne_hist = _hoechst(pct)
        kurz = None
        voll = None
        _t0 = _zeit1372.monotonic()
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            erg = frachter_auffuellen(
                mengen, schritte, gew_fuell, self._bd_frachter_messen, cap,
                hoechst=(hoechst if pct > 0 else FRACHTER_OHNE_DECKEL))
            # DER DECKEL REICHT NICHT (emm1372): den kleinsten suchen, mit
            # dem der Frachter voll wird - geschaetzt, dann mit einer echten
            # Fuellung nachgemessen (hoechstens vier Versuche, +10 % je
            # Versuch). Behalten wird die vollste gemessene Fassung.
            if (pct > 0 and erg.get("gedeckelt") and erg.get("rand")
                    and erg.get("grund") in (None, "gedeckelt", "kein_platz")
                    and float(erg.get("fuell_neu") or 0) < FRACHTER_VOLL_AB):
                p2 = frachter_deckel_fuer_voll(
                    mengen, schritte, erg["rand"], erg.get("faktor") or 1.0,
                    handel, tage, erg.get("vol_alt"), cap, pct)
                for _versuch in range(4):
                    if p2 is None or p2 > 1000:
                        break
                    h2, _o2 = _hoechst(p2)
                    kand = frachter_auffuellen(
                        mengen, schritte, gew_fuell, self._bd_frachter_messen,
                        cap, hoechst=h2, rand_vor=erg["rand"])
                    erg["gerechnet"] += int(kand.get("gerechnet") or 0)
                    if not kand.get("grund") and (
                            voll is None
                            or kand["vol_neu"] > voll["vol_neu"]):
                        kand["deckel_pct"] = int(p2)
                        voll = kand
                    if (not kand.get("grund")
                            and kand["fuell_neu"] >= FRACHTER_VOLL_AB):
                        break
                    p2 += 10
                if voll is not None and (
                        float(voll.get("vol_neu") or 0)
                        <= float(erg.get("vol_neu") or 0)):
                    voll = None        # bringt nichts gegenueber "fill"
            if (erg.get("fahrten_alt", 0) >= 2
                    and erg.get("grund") not in ("fehler", "leer", "voll")
                    and erg.get("fuell_alt", 1.0) <= FRACHTER_KUERZEN_BIS):
                kurz = frachter_kuerzen(mengen, schritte, gewinn,
                                        self._bd_frachter_messen, cap)
                erg["gerechnet"] += int(kurz.get("gerechnet") or 0)
                if kurz.get("grund") or not kurz.get("geaendert"):
                    kurz = None
        finally:
            QApplication.restoreOverrideCursor()
        try:
            self._log_step("fill up freighter: %d plan calculations in %.1fs "
                           "(%d end products, cap %d%%, min margin %d%%, "
                           "%d below)"
                           % (int(erg.get("gerechnet") or 0),
                              _zeit1372.monotonic() - _t0, len(mengen), pct,
                              min_marge, len(unter)))
        except Exception:
            pass
        erg["deckel_pct"] = pct
        erg["ohne_historie"] = [x for x in ohne_hist
                                if float(gewinn.get(x) or 0) > 0
                                and x not in unter]
        # (emm1386) wer an der Mindest-Marge haengt, steht unter SEINEM
        # Grund in der Vorschau, nicht unter "no profit".
        for _e1386 in (erg, voll):
            if _e1386 is None:
                continue
            _e1386["min_marge"] = min_marge
            _e1386["unter_marge"] = list(unter)
            _e1386["ohne_gewinn"] = [x for x in (_e1386.get("ohne_gewinn") or [])
                                     if x not in unter]
        if voll is not None:
            voll["ohne_historie"] = list(erg["ohne_historie"])
            voll["ohne_volumen"] = list(erg.get("ohne_volumen") or [])
        self._bd_frachter_letzte = erg
        self._bd_frachter_kurz = kurz
        self._bd_frachter_voll = voll
        if erg.get("grund") and kurz is None and voll is None:
            _zl1388 = [self._bd_frachter_grund_text(erg)]
            # (emm1388) WER WIRD VON DER MINDEST-MARGE ZURUECKGEHALTEN?
            # Nutzer 12.12.2026 (Popup "already at its cap ... nothing is
            # raised"): "der Frachter wurde nicht gefuellt warum ? was mache
            # ich falsch" - GEMESSEN (Protokoll: cap 100 %, min margin 20 %,
            # 1 below): das einzige Ende mit grossem Markt lag unter der
            # Mindest-Marge, der Hinweis nannte nur den Deckel.
            if unter and erg.get("grund") != "kein_gewinn":
                _nm1388 = dict(store.cached_names(list(unter)) or {})
                for _x1388, _n1388 in ((getattr(self, "_bd_ketten_eingang", None)
                                        or {}).get("namen") or {}).items():
                    if _x1388 in unter and _n1388:
                        _nm1388[_x1388] = _n1388
                _zl1388.append(t(
                    "Held back by the minimum margin of {pct} %: {liste}. Lower the minimum margin in the Fill up freighter window to let them grow.").format(
                    pct=min_marge,
                    liste=", ".join(str(_nm1388.get(_x) or f"#{_x}")
                                    for _x in unter[:6])
                    + (" \u2026" if len(unter) > 6 else "")))
            self._bd_frachter_hinweis(_zl1388)
            return False
        namen = dict(store.cached_names(list(mengen)) or {})
        for x, nm in ((getattr(self, "_bd_ketten_eingang", None) or {})
                      .get("namen") or {}).items():
            if x in mengen and nm:
                namen[x] = nm
        wahl = (bestaetigen(erg) if bestaetigen is not None
                else self._bd_frachter_vorschau(erg, namen, schritte, kurz,
                                                voll))
        if wahl == "cut":
            ziel = kurz
        elif wahl == "voll":
            ziel = voll
        elif wahl is True or wahl == "fill":
            ziel = erg
        else:
            return False
        if not ziel or ziel.get("grund"):
            return False
        gesetzt = 0
        # (emm1823) der Laderaum fuellt sich, sobald der Plan neu gerechnet
        # ist - `_fracht_moment_zeigen`
        self._bd_fracht_moment = (_zeit1372.monotonic(),
                                  float(ziel.get("fuell_alt") or 0),
                                  float(ziel.get("fuell_neu") or 0))
        for x, (_alt1370, neu) in ziel["geaendert"].items():
            feld = felder.get(x)
            if feld is None:
                continue
            feld.setValue(int(neu))
            gesetzt += 1
        if wahl == "cut":
            _msg = t("Freighter cut: {n} quantity(ies) lowered, {f} trip(s), last one {b} % full.").format(
                n=gesetzt, f=int(ziel.get("fahrten") or 0),
                b=int(float(ziel.get("fuell_neu") or 0) * 100))
        else:
            _msg = t("Freighter filled: {n} quantity(ies) raised, last trip {b} % full.").format(
                n=gesetzt, b=int(float(ziel.get("fuell_neu") or 0) * 100))
        self._flash_tip(_msg, ms=getattr(self, "FLASH_LESEN_MS", 4000))
        # NACH DEM NEURECHNEN GEGENPRUEFEN: die Vorschau ist gemessen, aber
        # der Plan rechnet nach dem Setzen der Felder selbst noch einmal.
        QTimer.singleShot(2500, lambda: self._bd_frachter_nachpruefen(ziel))
        return True

    def _fracht_moment_zeigen(self):
        """Nach "Fill up freighter" einmal: der Laderaum ueber der Transport-
        Karte fuellt sich (emm1823, nur Aussehen). -> das Bild oder None."""
        import time as _zeit1823
        von = getattr(self, "_bd_fracht_moment", None)
        self._bd_fracht_moment = None
        if von is None or _zeit1823.monotonic() - von[0] > 60:
            return None
        from . import zahlenspiel
        return zahlenspiel.fracht_fuellen(
            getattr(getattr(self, "_bd_seite", None), "fracht", None),
            von[1], von[2])

    def _bd_frachter_nachpruefen(self, erg):
        """Braucht der neu gerechnete Plan MEHR Fahrten als die Vorschau
        zusagte, wird das gesagt - nie still (Regel 1). -> True/False."""
        try:
            soll = int((erg or {}).get("fahrten") or 0)
            ist = int((getattr(self, "_bd_tinfo", None) or {}).get("trips") or 0)
        except (TypeError, ValueError):
            return True
        if soll and ist > soll:
            try:
                self._flash_tip(t("After recalculating, the plan needs {ist} trip(s) instead of {soll} \u2013 the forecast was off. Lower one quantity.").format(ist=ist, soll=soll), ms=9000)
            except Exception as _e1370:
                self._log_exception("Fill up freighter: re-check", str(_e1370))
            return False
        return True

    def _multi_hub_sell_job(self, enden, key):
        """Verkaufspreise ALLER Enden am gewaehlten Verkaufs-Hub (fuer
        _fetch_hub_sell_price beim Buendel). Rueckgabe {tid: preis}; Enden
        ohne Order fehlen."""
        from .. import hubs
        aus = {}
        if isinstance(key, tuple) and key and key[0] == "struct":
            sid = int(key[1])
            cid = None
            for f in self._market_structures():
                if f.get("structure_id") == sid:
                    cid = f.get("character_id")
                    break
            if not cid:
                return aus
            d = esi.fetch_structure_orders(self.settings.get("client_id", ""),
                                           int(cid), sid) or {}
            for tid, _q in enden:
                p = (d.get(int(tid)) or {}).get("sell_min")
                if p:
                    aus[int(tid)] = float(p)
            return aus
        _h1111 = hubs.nach_schluessel(key)         # auch Zusatz-Station
        if _h1111 is not None:
            for tid, _q in enden:
                lad = esi.fetch_type_orders(int(tid), _h1111[3], _h1111[2])
                s = (lad or {}).get("sell") or []
                if s:
                    aus[int(tid)] = float(s[0][0])
        return aus
