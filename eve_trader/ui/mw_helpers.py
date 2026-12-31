"""Pure/statische Helfer der MainWindow - als Mixin ausgelagert
(Sitzung 7, Nutzer: "jetzt wird aufgeraeumt" / main_window.py zerlegen).

REGELN FUER DIESES MODUL:
* Nur Methoden OHNE Qt-Widget-Bau und ohne Dialog-Zustand - alles, was
  sich mit einfachen Eingaben pur testen laesst (die aa-Suite tut genau
  das). Wer hier etwas ergaenzt: zuerst pruefen, ob es wirklich ohne
  `self`-Widget auskommt.
* Verhalten identisch zur alten Inline-Fassung - die Methodenrümpfe sind
  UNVERAENDERT hierher verschoben (nur `MainWindow.`-Selbstbezuege heissen
  jetzt `MainWindowHelpers.`, sonst gaebe es einen Zirkel-Import).
* Die Tests lesen den Quelltext beider Dateien zusammengehaengt
  (`_src_txt` in test_bestand_herkunft.py) - Text-/AST-Pruefungen sehen
  also weiterhin ALLES.
"""
import functools
import pickle
import threading


#: (emm1891) "Was waere, wenn alle Hangare eben gelesen waeren" - nur fuer die
#: Dauer EINER Frage (`_nachlauf_wartet`) und nur in dem Faden, der sie stellt:
#: eine Einkaufsliste, die gleichzeitig im Hintergrund rechnet, sieht nichts.
_hangar_frage = threading.local()

#: So lange darf "wartet auf neue Hangar-Daten" hoechstens gelten: EVE erneuert
#: jeden Hangar nach spaetestens 1 h; danach stimmt etwas anderes nicht.
HANGAR_WARTEN_S = 90 * 60


class MainWindowHelpers:
    @staticmethod
    def bestand_gesehen_bis(p):
        """Bis wann hat ESI den Bestand gesehen? (emm638)

        NUTZER 23.10.2026: "meine vermutung mit der reservation vom bestand
        stimmt etwas nicht". GEMESSEN an seiner settings.json, Plan
        "Minmatar 1": `frozen.stock_seen_ts` stand auf 19:23:53, die fuenf
        grossen Komponenten-Haken (59'648 / 25'420 / 8'911 / 5'011 / 2'255
        Runs) wurden um 20:03-20:04 gesetzt. Die ESI-Verzugs-Sperre in
        `_reserve_map_mitlaufend` liess sie damit durchfallen - und weil
        `stock_seen_ts` NUR vorrueckt, wenn man GENAU DIESEN Plan oeffnet
        und Assets laedt, blieb das so. Der Plan hielt 3'194'819 Fernite
        Carbide und 7'266 Ferrogel fest, die er laengst verbraucht hatte;
        "Gallente 1" bekam dafuer Kaufvorschlaege fuer Material, das im
        Hangar lag.

        DER DENKFEHLER WAR DER ORT, NICHT DIE REGEL: "wann hat ESI den
        Bestand gesehen" ist eine Eigenschaft der ASSET-DATEN, nicht eines
        einzelnen Plans. Der plan-eigene Stempel ist nur eine UNTERE
        Schranke - der juengste Abruf zaehlt, egal welche Seite ihn
        ausgeloest hat (Stock locations, ein anderer Bauplan, der
        5-Minuten-Takt aus emm629). `store.asset_snapshot_info()`
        ["checked_at"] haelt genau das fest, und zwar nur bei
        VOLLSTAENDIGEN Abrufen (`note_asset_snapshot(vollstaendig=...)`) -
        ein halber Abruf verschiebt den Stempel nicht.

        Die Sperre selbst bleibt damit unveraendert scharf: frisch
        Abgehaktes gibt weiterhin nichts frei, solange ESI es nicht
        gesehen hat. Sie laeuft jetzt nur nicht mehr ins Unendliche.
        """
        werte = []
        _lokal = ((p or {}).get("frozen") or {}).get("stock_seen_ts")
        if _lokal is not None:
            try:
                werte.append(float(_lokal))
            except (TypeError, ValueError):
                pass
        try:
            from .. import store as _st638
            _glob = (_st638.asset_snapshot_info() or {}).get("checked_at")
            if _glob is not None:
                werte.append(float(_glob))
        except Exception:
            pass          # kein Speicher/kein Eintrag -> nur der lokale Wert
        if werte and getattr(_hangar_frage, "an", False):      # emm1891
            import time as _t1891
            werte.append(_t1891.time())
        return max(werte) if werte else None

    @staticmethod
    def bp_besitz_zaehlen(owned_bp):
        """{bp_type_id: Stueck BPO}, {bp_type_id: Summe BPC-Runs} aus der
        FREIEN Blaupausen-Rohliste - die EINE Zaehlung des Blueprints-
        Reiters (emm536).

        NUTZER-BEFUND 11.10.2026 ("jetzt wird behauptet ich habe nicht alle
        blueprints, aber ich habe sie"): der Reiter zeigte Hobgoblin I,
        Particle Accelerator Unit und R.A.M.- Robotics rot als "completely
        missing", waehrend sein Blaupausen-Bericht 15 Minuten vorher fuer
        genau diese drei "BPO x1 / x2 / x1" meldete; nach "Alles aus ESI
        laden" waren sie da. Ursache: die Zaehlung entstand NUR in
        `_apply_bp_ownership` (Knopf bzw. "Alles aus ESI laden") und lag
        als `_bd_bp_owned_counts` am Hauptfenster - sie ueberlebte das
        Schliessen eines Bauplans und wurde vom Bestands-Refresh, der den
        Blaupausen-Cache laengst mitholt (Sitzung 8), nie erneuert. Neu
        gekaufte Blaupausen blieben damit "fehlt komplett", und
        "Buy Missing Blueprints" haette sie ein zweites Mal gekauft -
        dieselbe Fehlerklasse wie emm479/516 (unvollstaendiger Besitz sieht
        aus wie "du hast sie nicht"), nur mit einem ALTEN statt einem
        luecken-haften Stand.

        Deshalb wird die Zaehlung nicht mehr gespeichert, sondern aus dem
        Cache ABGELEITET (Regel 9): eine Wahrheit, die nicht altern kann.
        Blaupausen in laufenden Jobs stehen gar nicht in dieser Liste
        (emm507, `_bd_bp_im_job`) - sie zaehlen hier zu Recht nicht als
        frei."""
        counts = {}
        bpc_runs = {}
        for b in (owned_bp or []):
            tid = b.get("type_id")
            if not tid:
                continue
            try:
                qty = int(b.get("quantity", 1) or 1)
            except (TypeError, ValueError):
                qty = 1
            if b.get("is_bpo"):
                counts[tid] = counts.get(tid, 0) + qty
            else:
                try:
                    runs = int(b.get("runs", 0) or 0)
                except (TypeError, ValueError):
                    runs = 0
                bpc_runs[tid] = bpc_runs.get(tid, 0) + qty * runs
        return counts, bpc_runs

    @staticmethod
    def _bp_copies_by_tid(owned_bp, build_runs, product_to_bp, nur_bpo=None,
                          ignoriert=None):
        """{type_id: PHYSISCH besessene Blaupausen-Stueck} fuer die Items,
        die der Plan BAUT - die Obergrenze fuer gleichzeitige Jobs.
        Wie gezaehlt wird, sagt `bp_parallel_slots` (EINE Regel); wer ein
        Woerterbuch als `ignoriert` mitgibt, bekommt dort {tid: (Originale,
        nicht verplante Kopien)} - nur fuer die Anzeige.

        `nur_bpo`: Blaupausen-type_ids, bei denen NUR Originale zaehlen
        (emm535, Nutzer: "er hat die Kopien mitgezaehlt, die ich gemacht
        habe - dabei brauche ich die Kopien fuers T2-Forschen"). Eine
        T1-Kopie, deren T2 derselbe Plan ERFINDET, ist Invention-Input und
        keine freie Fertigungs-Blaupause; gemessen an seinem Hobgoblin-Plan:
        1 Original + 3 Kopien a 1 Run -> der Runplaner stellte 4 parallele
        Jobs mit 3/3/2/2 Runs ein, von denen drei im Spiel gar nicht
        starten koennten. Leere/unbekannte Menge aendert nichts.

        NUTZER-VORFALL (Falcon, Sitzung 7): 1 eigene Blackbird-BPO, der
        Runplaner verteilte trotzdem 3+3 Blueprints auf zwei Charaktere.
        Der Blueprints-Tab wusste "Besitze 1" - er liest aber
        `_bd_bp_owned_counts`, waehrend der Runplaner aus
        `_bd_stage_bp_esi` speiste: ZWEI Ableitungen derselben Tatsache
        (Regel 9). Die zweite entsteht nur beim Stufen-Ladelauf und kennt
        deshalb kein Item, das der Plan ERST SPAETER zu bauen beschliesst
        (Kauf -> Bau nach Mengen-/Preisaenderung) - fuer solche Items fiel
        der Runplaner auf die pauschale Stufen-Zahl zurueck und nahm
        beliebig viele Kopien an.

        BPO wie BPC zaehlen gleich: eine BPO erlaubt unbegrenzt RUNS, aber
        pro Stueck immer nur EINEN gleichzeitigen Job. Items ohne eigene
        Blaupause bekommen bewusst KEINEN Eintrag - fuer die gilt weiter
        die pauschale Annahme "kaufst/kopierst du eben", statt den Plan zu
        blockieren."""
        _runs = build_runs or {}
        _p2b = product_to_bp or {}
        try:
            _nur = {int(x) for x in (nur_bpo or ())}
        except (TypeError, ValueError):
            _nur = set()
        je_bp = {}
        for b in (owned_bp or []):
            _bid = b.get("type_id")
            if _bid is None:
                continue
            je_bp.setdefault(_bid, []).append(b)
        out = {}
        for t, r in _runs.items():
            try:
                if int(r) < 1:
                    continue
            except (TypeError, ValueError):
                continue
            _bp = _p2b.get(t)
            if not _bp:
                continue
            _eintraege = je_bp.get(_bp[0])
            if not _eintraege:
                continue
            try:
                _nb = int(_bp[0]) in _nur
            except (TypeError, ValueError):
                _nb = False
            _n, _aus = MainWindowHelpers.bp_parallel_slots(
                MainWindowHelpers.bp_kopien_tragen(_eintraege, r), nur_bpo=_nb)
            if _n:
                out[t] = int(_n)
                if _aus and ignoriert is not None:
                    ignoriert[t] = (int(_n), int(_aus))
        return out

    @staticmethod
    def bp_kopien_tragen(eintraege, runs):
        """NEBEN EINEM ORIGINAL ZAEHLEN NUR KOPIEN, DIE IHREN TEIL SCHAFFEN
        (emm1620). emm624 zaehlt Original und Kopien als gleichzeitige Jobs
        und deckelt jeden Job auf die kleinste Kopie. Bei KLEINEN Kopien
        stimmt das nicht: 1 Original + 3 Kopien a 1 Run bei 40 Runs ergab
        vier Slots mit je zehn Starts a 1 Run - im Spiel sind die Kopien
        nach EINEM Start leer, und der Rest laeuft auf dem Original.
        Eine Kopie zaehlt deshalb nur, wenn ihre Runs fuer den gleichen
        Anteil reichen wie die anderen Slots: groesstes k (Kopien nach Runs
        sortiert), bei dem die k-te mindestens ceil(Runs / (Originale + k))
        traegt. 14 volle Kopien neben einem Original zaehlen also weiter
        alle (der Fall, fuer den emm624 gebaut wurde). Ohne Original, ohne
        bekannte Runs oder wenn alle passen: unveraendert. Rein -> Liste."""
        _alle = list(eintraege or [])
        try:
            _R = int(runs or 0)
        except (TypeError, ValueError):
            _R = 0
        if _R < 1:
            return _alle

        def _zahl(b, feld, vor):
            try:
                return int(b.get(feld, vor) or vor)
            except (TypeError, ValueError):
                return vor
        _orig = [b for b in _alle if b.get("is_bpo")]
        _n0 = sum(max(0, _zahl(b, "quantity", 1)) for b in _orig)
        if _n0 < 1:
            return _alle
        _kop = sorted((b for b in _alle if not b.get("is_bpo")),
                      key=lambda b: -_zahl(b, "runs", 0))
        _aus, _k, _gut = [], 0, 0
        for _i, b in enumerate(_kop):
            _k += max(1, _zahl(b, "quantity", 1))
            if _zahl(b, "runs", 0) >= -(-_R // (_n0 + _k)):
                _gut = _i + 1
        _aus = _kop[:_gut]
        return _orig + _aus

    @staticmethod
    def bp_parallel_slots(eintraege, nur_bpo=False):
        """(Jobs gleichzeitig, dabei NICHT verplante Kopien) fuer EINE
        Blaupause - die EINE Regel dafuer (Regel 9: der Runplaner-Deckel und
        die Stufen-Ladung fragen beide hier).

        Liegt ein ORIGINAL dabei, zaehlen NUR die Originale (emm538, Nutzer:
        "es ist gut moeglich dass dieser fall eintritt"): ein Original darf
        beliebig viele Runs in EINEM Job fahren, eine angefangene Kopie nur
        ihre eigenen. Wer Original UND kleine Kopien hat, bekaeme sonst
        Jobs, die im Spiel nicht starten - und das kostet einen Abend
        (Regel 3). Die Kopien bleiben liegen und werden GEMELDET, damit
        niemand raten muss, warum weniger parallel laeuft.

        Ohne Original zaehlen die Kopien wie bisher (jede ist ein Job);
        `nur_bpo` ist der Invention-Fall (emm535): dort sind die Kopien
        Material fuers Erfinden, also gar keine Bau-Blaupausen - sie fallen
        nicht "unter den Tisch" und werden deshalb auch nicht gemeldet."""
        bpo = 0
        kopien = 0
        for b in (eintraege or []):
            try:
                q = int(b.get("quantity", 1) or 1)
            except (TypeError, ValueError):
                q = 1
            if b.get("is_bpo"):
                bpo += q
            else:
                kopien += q
        if nur_bpo:
            return bpo, 0             # Kopie fuers Erfinden, nicht fuers Bauen
        # ORIGINAL UND KOPIEN LAUFEN GLEICHZEITIG (emm624, Nutzer: "ich habe
        # ingame 15 Blueprints, MoMa teilt aber nur 1 Blueprint zu" - 480
        # Runs Terahertz Metamaterials landeten dadurch auf EINEM Slot statt
        # auf bis zu 15, 28 echte Tage wurden im Planer zu 39, und ein
        # 1-Run-Item (Sylramic Fibers, 1h24m real) stand mit 31 Tagen da,
        # weil es hinter diesem einen Slot in der Warteschlange stand).
        # VORHER (emm538) warf ein vorhandenes Original ALLE Kopien raus -
        # das loeste zwar den Original+kleine-Kopien-Fall (unten), ging
        # aber weit darueber hinaus: ein Original und 14 volle Kopien sind
        # im Spiel 15 GLEICHZEITIG startbare Jobs, nicht einer. Die Kopien
        # bleiben also mitgezaehlt; `_bpc_runs_by_tid` deckelt separat die
        # Runs JE JOB auf die kleinste Kopie (emm624-Gegenstueck unten),
        # damit kein Job mehr Runs bekommt, als seine Blaupause kann.
        return bpo + kopien, 0

    def _bau_plan_snapshot(self, hub_a=None, cache=None):
        """DIE PREISLISTE, MIT DER EIN BAUPLAN RECHNET (emm1194). Quelle =
        Kauf-Hub des Plans ("Buy from"), sonst der Hub des Hauptfensters -
        NIE einfach die zuletzt gescannte Quelle (s. `plan_preis_quelle`).
        `cache` {quelle: Zeilen} spart beim Plan-Karten-Lauf das doppelte
        Lesen. Merkt die benutzte Quelle in `_bd_preis_quelle_zuletzt`."""
        from .. import store as _st
        _c = cache if cache is not None else {}

        def _zeilen(src):
            if src not in _c:
                try:
                    _c[src] = _st.get_snapshot(src) or []
                except Exception:
                    _c[src] = []
            return _c[src]
        try:
            _hub = _st.get_hub_source()
        except Exception:
            _hub = None
        src = plan_preis_quelle(hub_a, _hub, lambda q: bool(_zeilen(q)))
        self._bd_preis_quelle_zuletzt = src
        if src:
            return _zeilen(src)
        return _st.get_snapshot() or []

    def _bestand_bezahlt(self, plan=None):
        """Gilt verbrauchter BESTAND als schon bezahlt? (emm1198, Nutzer
        02.12.2026: "Bestand ist ja nur etwas, was ich frueher schonmal fuer
        einen Bauplan gebraucht habe und einfach uebrig blieb ... nochmal
        verrechnen, habe ich es quasi 2x bezahlt" und "in meinem Fall gilt
        Bestand immer als schon bezahlt, da ich selbst nicht Erze abbaue").

        EINE Quelle fuer Fenster, Oeffnen-Weg und Plan-Karte:
        -> opts["stock_at_market"] = not self._bestand_bezahlt().
        Aendert NUR den Posten "Bestand" in den Baukosten - Mengen,
        Einkaufsliste und Bauen/Kaufen bleiben gleich.

        JE BAUPLAN (emm1199, Nutzer 02.12.2026: "Die Schalter-Einstellung
        soll sich bitte auch je Bauplan speichern"):
        * mit `plan` (gespeicherter Plan, Plan-Karte): dessen Feld
          "stock_paid";
        * ohne `plan` (offenes Fenster): `_bd_stock_paid`, gesetzt beim
          Oeffnen des Plans und vom Haken;
        * wo beides fehlt (neuer Plan, alter Plan ohne Feld): AUS.
          (emm1200, Nutzer 02.12.2026: "nein, neue Plaene starten immer auf
          Off".) Es gibt KEINE globale Einstellung mehr - ein gemerkter
          Wert, der still mitrechnet, waere Regel 7a."""
        if plan is not None:
            return bool(plan.get("stock_paid", False))
        return bool(getattr(self, "_bd_stock_paid", False))

    def _je_job_standard(self, recipes=None):
        """DIE MENGENREGEL, MIT DER MOMA BAUPLAENE RECHNET (emm1189, Nutzer
        02.12.2026: "die Materialien sollen doch immer richtig gerundet
        werden ... ich haette es gerne immer gerundet, wenn man mehr
        Material kaufen will als noetig kann man in der einkaufsliste den
        % Buffer benutzen"). EINE Quelle fuer Bauplan-Fenster UND
        Plan-Karte - zwei Regeln waeren wieder "Karte gegen Fenster".

        -> opts["je_job"]: Slots aller Bau-Charaktere je Aktivitaet
        (`je_job_regel`) + Runs je Kopie fuer Items, von denen NUR Kopien im
        Blaupausen-Bestand liegen. Ohne einen einzigen Bau-Charakter -> None
        (alte Rundung je Run: es gibt keine Slot-Zahl, auf die sich die
        Reserve stuetzen koennte)."""
        regel = je_job_regel(getattr(self, "settings", None) or {}, None)
        if not any(int(v or 0) > 0 for v in regel["jobs"].values()):
            return None
        _rec = recipes if recipes is not None else getattr(
            self, "_bd_recipes", None)
        caps = je_job_caps(getattr(self, "_bd_owned_bp_cache", None),
                           getattr(_rec, "product_to_bp", None))
        if caps:
            regel["runs_cap"] = caps
            _t1_1618 = je_job_t1(caps, getattr(_rec, "product_to_bp", None),
                                 getattr(_rec, "invention_for_bpc", None))
            if _t1_1618:
                regel["auch_slots"] = _t1_1618
        return regel

    @staticmethod
    def _bpc_runs_by_tid(owned_bp, build_runs, product_to_bp):
        """{type_id: Runs der KLEINSTEN eigenen BPC} fuer Items, die der Plan
        baut und von denen NUR Kopien (keine BPO) im ESI-Cache liegen. Eine
        BPC hat nur so viele Runs - mehr passen nicht in EINEN Job. Die
        kleinste Kopie zaehlt (Regel 3: lieber ein Job zu viel als einer,
        der im Spiel nicht startet). Liegt eine BPO dabei, gibt es KEINEN
        Eintrag (unbegrenzt)."""
        _runs = build_runs or {}
        _p2b = product_to_bp or {}
        je_bp = {}
        for b in (owned_bp or []):
            if b.get("type_id") is not None:
                je_bp.setdefault(b.get("type_id"), []).append(b)
        out = {}
        for t, r in _runs.items():
            try:
                if int(r) < 1:
                    continue
            except (TypeError, ValueError):
                continue
            _bp = _p2b.get(t)
            if not _bp:
                continue
            # emm624-GEGENSTUECK: ein vorhandenes Original schloss den
            # Eintrag bisher KOMPLETT aus ("_bp[0] in bpo: continue") - dann
            # bekam JEDE Kopie unbegrenzt viele Runs im selben Job zugeteilt,
            # obwohl `bp_parallel_slots` die Kopien jetzt als eigene Slots
            # mitzaehlt. `min_runs` traegt ohnehin NUR Kopien ein (Originale
            # werden oben per `continue` uebersprungen) - gibt es also
            # Kopien NEBEN dem Original, deckelt ihre kleinste weiterhin
            # jeden Job dieses Items; gibt es NUR ein Original, bleibt
            # `min_runs` fuer es leer und die Zeile unten faellt durch
            # (kein Deckel, wie bisher).
            # (emm1620) Neben einem Original zaehlen nur Kopien, die ihren
            # Teil schaffen (`bp_kopien_tragen`) - die uebrigen sind weder
            # Slot noch Deckel, sonst liefe das Original in Mini-Jobs.
            _m = 0
            for b in MainWindowHelpers.bp_kopien_tragen(je_bp.get(_bp[0]), r):
                if b.get("is_bpo"):
                    continue
                try:
                    _r = int(b.get("runs", 0) or 0)
                except (TypeError, ValueError):
                    continue
                if _r >= 1:
                    _m = min(_m or _r, _r)
            if _m:
                out[t] = int(_m)
        return out

    @staticmethod
    def _bpc_kopien_by_tid(owned_bp, build_runs, product_to_bp, alle=False):
        """{type_id: [Runs JEDER eigenen Kopie]} fuer Items, die der Plan
        baut und von denen NUR Kopien da sind - Gegenstueck zu
        `_bpc_runs_by_tid` (die kleinste), fuer `kopien_gemischt` (emm1648).
        Nur, wenn sie verschieden gross sind (`alle`: auch gleich grosse,
        fuer `kopien_zu_klein`). Liegt ein ORIGINAL dabei,
        gibt es keinen Eintrag: dort gilt weiter `bp_kopien_tragen`."""
        je_bp = {}
        for b in (owned_bp or []):
            if b.get("type_id") is not None:
                je_bp.setdefault(b.get("type_id"), []).append(b)
        out = {}
        for t, r in (build_runs or {}).items():
            try:
                _bp = (product_to_bp or {}).get(t)
                if not _bp or int(r) < 1:
                    continue
                _da = je_bp.get(_bp[0]) or []
                if any(b.get("is_bpo") for b in _da):
                    continue
                _l = []
                for b in _da:
                    _r = int(b.get("runs", 0) or 0)
                    if _r >= 1:
                        _l += [_r] * max(1, int(b.get("quantity", 1) or 1))
            except (TypeError, ValueError):
                continue
            if len(set(_l)) > 1 or (alle and _l):
                out[t] = sorted(_l, reverse=True)
        return out

    @staticmethod
    def _bp_teile(R, njobs, max_runs=None, parts=None):
        """Aufteilung einer Runplaner-Zeile in Blaupausen-Jobs: (njobs, Teile).
        Ohne Deckel wie bisher gleichmaessig ueber die geplanten Jobs (divmod).
        Mit `max_runs` (Runs je BPC / maxProductionLimit) GANZE Kopien
        (Nutzer 19.09.2026: "moeglichst alle Blueprints am Ende verbraucht
        haben, nicht dass Blueprints mit angefangenen Runs stehen bleiben"):
        `parts` = die Jobs, wie schedule_build sie gelegt hat, solange ihre
        Summe noch zur Zeile passt; sonst (nach ESI-Fortschritt, R kleiner)
        neu: volle Kopien, der Rest als letzter Job (23 -> 10 + 10 + 3)."""
        R = max(0, int(R or 0))
        try:
            m = int(max_runs or 0)
        except (TypeError, ValueError):
            m = 0
        if R < 1:
            return 1, [0]
        try:
            _p = [int(x) for x in (parts or ()) if int(x) >= 1]
        except (TypeError, ValueError):
            _p = []
        if _p and sum(_p) == R and (m < 1 or max(_p) <= m):
            return len(_p), sorted(_p, reverse=True)
        # GEMISCHTE KOPIEN (emm1648): mehr als eine kleiner als die groesste.
        # Ein Teil ist geliefert -> uebrig sind GENAU die anderen Jobs, nicht
        # lauter volle Kopien der groessten (die gibt es nicht).
        if m >= 1 and sum(1 for x in _p if x < m) > 1 and max(_p) <= m:
            _fehlt = R - sum(_p)
            if _fehlt > 0:
                _k = min(_p)
                _p += [_k] * (_fehlt // _k) + ([_fehlt % _k] if _fehlt % _k else [])
                return len(_p), sorted(_p, reverse=True)
            _weg = {0: ()}                 # erreichbare Summe -> welche Jobs
            for _i, x in enumerate(_p):
                for _s, _w in list(_weg.items()):
                    if _s + x <= -_fehlt:
                        _weg.setdefault(_s + x, _w + (_i,))
            _raus = _weg.get(-_fehlt)
            if _raus is not None:
                _p = [x for _i, x in enumerate(_p) if _i not in _raus]
                return len(_p), sorted(_p, reverse=True)
            # anders geschnitten gebaut: kleine Jobs zuerst - die passen in
            # jede uebrige Kopie (Regel 3)
            _aus, _offen = [], R
            for x in sorted(_p):
                if _offen < 1:
                    break
                _aus.append(min(x, _offen))
                _offen -= _aus[-1]
            return len(_aus), sorted(_aus, reverse=True)
        if m >= 1:
            parts = [m] * (R // m) + ([R % m] if R % m else [])
            return len(parts), parts
        try:
            njobs = max(1, int(njobs or 1))
        except (TypeError, ValueError):
            njobs = 1
        njobs = max(1, min(njobs, R))
        base, extra = divmod(R, njobs)
        return njobs, [base + 1] * extra + [base] * (njobs - extra)

    def _muell_abraeumen(self):
        """Reste geschlossener Fenster SOFORT und im GUI-Faden abraeumen
        (emm1034, 25.11.2026).

        BEFUND: ein Bauplan-Fenster hinterlaesst hunderte Qt-Objekte in
        Verweis-Zyklen (Lambdas an Signalen) - nur Pythons zyklische
        Speicherbereinigung raeumt sie ab, und die laeuft IRGENDWANN.
        Sammelt sich der Muell mehrerer Fenster und wird spaet in EINEM Lauf
        abgeraeumt, stuerzt der Prozess dabei manchmal ab (gemessen in der
        b-Suite: erzwungener spaeter Sammellauf 5 Abstuerze in 14, Windows-
        Code 0xc0000374 "Heap-Beschaedigung"; laufendes Abraeumen 0 in 4).
        Welches Objekt den Schaden macht, ist NICHT gefunden - deshalb die
        Ursache "Ansammeln" abstellen statt ein einzelnes Objekt zu raten.

        ES GEHT NUR UM SPEICHER, DEN NIEMAND MEHR ERREICHT: Python raeumt
        ausschliesslich Objekte ab, auf die kein Verweis mehr zeigt. Plaene,
        Einstellungen, Bestand und offene Fenster sind davon nie betroffen.

        Kostet einen vollen Sammellauf je Fenster (Zehntelsekunden), an
        einer Stelle, an der ohnehin ein Fenster auf- oder zugeht. Gibt die
        Zahl der abgeraeumten Objekte zurueck (Pruefungen)."""
        import gc as _gc1034
        try:
            return _gc1034.collect()
        except Exception:
            return 0

    def _bd_enden(self, type_id, recipes=None):
        """Die Endprodukt-MENGE des offenen Plans (Multi-Bauplan 1.0.9):
        {type_id} - beim Buendel seine Enden aus den Rezepten (Aufrufer-
        Rezepte, sonst self._bd_recipes). Ein Buendel ohne Rezepte kennt
        keine Enden -> leere Menge, nie das Buendel selbst."""
        from .. import industry as _ind
        _rec = recipes if recipes is not None else getattr(self, "_bd_recipes", None)
        if type_id == _ind.BUENDEL_ID and _rec is None:
            return set()
        return _ind.enden_von(type_id, _rec)

    def _run_klick_merken(self, tid, runs, reaktion):
        """Klick auf einen Run-Knopf festhalten (Stufe B, 21.09.2026).

        DER KLICK IST KEIN FORTSCHRITT. Er sagt nur: "diese Zeile, dieser
        Plan, jetzt". Wirksam wird er erst, wenn ESI danach einen passenden
        Job meldet (`job_zuordnen`) - ein Fehlklick bleibt folgenlos, und
        wer die Zahl lieber abtippt, verliert nichts: dann greift wie bisher
        die Reihenfolge Signatur -> Reservierung -> im Zweifel nichts.

        Nur fuer GESPEICHERTE Plaene: ohne Plan-ID gibt es niemanden, dem
        ein Job gehoeren koennte.
        """
        # (emm1569) WANN zuletzt eine Zahl dieser Zeile kopiert wurde - auch
        # beim ungespeicherten Plan: solange gearbeitet wird, bleibt die
        # Zeile im Run planner unveraendert (`zeile_in_arbeit`).
        try:
            import time as _zeit1569
            _kz1569 = getattr(self, "_bd_klick_zeit", None)
            if _kz1569 is None:
                _kz1569 = self._bd_klick_zeit = {}
            _kz1569[int(tid)] = _zeit1569.time()
        except (TypeError, ValueError):
            pass
        _pid = getattr(self, "_bd_open_plan_id", None)
        if _pid is None:
            return
        try:
            from .. import store as _st
            _st.run_klick_merken(_pid, int(tid), int(runs), bool(reaktion))
        except Exception as _e:
            # Ein nicht gemerkter Klick kostet nur Genauigkeit, nie Material.
            self._log_exception("Run-Klick merken", str(_e))

    def _runplan_klick_bei_kopie(self, items):
        """JEDE Namens-Kopie einer Runplaner-Zeile merkt die Zuordnung mit
        (emm402, Nutzer: "Alle Wege merken mit" - wer den Namen per
        Rechtsklick/Strg+C/Blueprint-Knopf kopiert und die Runs abtippt,
        verlor sonst die Job-Zuordnung bei geteilten Items). Dieselbe
        Wirkung wie der amber Runs-Knopf: ohne spaeteren passenden
        ESI-Job bleibt der Klick folgenlos."""
        from PySide6.QtCore import Qt as _Qt
        for _it in items or []:
            try:
                for _t, _r, _rk in (_it.data(0, _Qt.UserRole + 9) or []):
                    if _t and _r:
                        self._run_klick_merken(int(_t), int(_r), bool(_rk))
            except Exception:
                pass    # Komfortweg - nie kritisch

    def _klicks_aller_plaene(self):
        """Die Klicks ALLER offenen, eingefrorenen Plaene auswerten - bei
        jedem Abruf, VOR der Bestandsrechnung (emm1640).

        NACHGESTELLT (24.12.2026, zwei Plaene parallel): Klicks wertete nur
        der Run planner des Plans aus, dem sie gehoeren. Wer in Plan 1 Jobs
        startete und dann Plan 2 oeffnete, bekam dort das Material von Plan 1
        als fehlend genannt (bis 12'408 Stueck), dazu Fragen zu Jobs, die
        laengst angeklickt waren - und die Run-Zahl konnte sie Plan 2 geben.
        Hier zaehlt nur der KLICK, dieselbe Regel wie dort (`job_zuordnen`);
        alles Uebrige bleibt beim Run planner. Der Deckel sind die Runs, die
        dem Plan seit dem Einfrieren noch nicht zugeordnet sind.
        Rueckgabe: Zahl der neu zugeordneten Jobs."""
        import time as _zeit
        from .. import store as _st
        jobs = jobs_fuer_zuordnung(
            getattr(self, "_bd_delivered_jobs", None),
            getattr(self, "_bd_active_jobs_alle", None),
            MainWindowHelpers._iso_job_ts)
        vergeben = _st.job_zuordnung_alle() or {}
        jobs = [j for j in jobs if int(j["job_id"]) not in vergeben]
        if not jobs:
            return 0
        start = {int(j["job_id"]): j["start_ts"] for j in jobs}
        ab = _zeit.time() - KLICK_FENSTER_SEK
        n = 0
        for p in self._prio_plaene():
            klicks = _st.run_klicks_fuer_plan(p["id"], aelter_als=ab)
            if not klicks:
                continue
            weg = MainWindowHelpers.belegte_runs_seit(
                _st.job_zuordnung_fuer_plan(p["id"]), float("inf"),
                p["seit"], ohne=p["drin"]) or {}
            offen = {int(t): int(r or 0) - int(weg.get(int(t), 0) or 0)
                     for t, r in (p["runs"] or {}).items()}
            neu = job_zuordnen(
                ohne_jobs(jobs, p["drin"]), klicks, vergeben, p["id"], offen,
                fremde_klicks=_st.run_klicks_andere(p["id"], aelter_als=ab))
            for jid, (t, r) in neu.items():
                if _st.job_zuordnung_setzen(
                        jid, p["id"], t, r, "klick",
                        ts=zuordnung_ts(start.get(int(jid)), p["seit"])):
                    n += 1
                vergeben[int(jid)] = p["id"]
        return n

    def _job_zuordnung_nachfuehren(self, assignments, seit_ts=None):
        """Neue ESI-Jobs den Klicks dieses Plans zuordnen und das MERKEN.

        Laeuft bei jedem Runplaner-Aufbau. Neu ist daran nur eines: die
        Entscheidung wird gespeichert statt jedes Mal neu getroffen. Schon
        vergebene Jobs bleiben unangetastet - auch die anderer Plaene.

        ZWEI QUELLEN, in dieser Reihenfolge (Stufe C, 24.09.2026):
          1. der KLICK (`job_zuordnen`) - der staerkere Beleg, er gilt auch
             bei umstrittenem Item;
          2. die EINDEUTIGKEIT (`job_zuordnen_eindeutig`) - kein anderer
             gespeicherter Plan will dieses Item, also kann der Job nur von
             hier stammen. Erst was zuerst geschrieben wird, gilt; die
             Klick-Zuordnung laeuft deshalb vorher.
        """
        _pid = getattr(self, "_bd_open_plan_id", None)
        if _pid is None:
            return
        from .. import store as _st
        # LAUFENDE JOBS GLEICH BEIM START ZUORDNEN (Nutzer 28.09.2026: "wenn
        # ich Plan 1 Intermediates gebaut habe und die Composites starte,
        # dann mit Plan 2 die Intermediates beginne - geht das mit der
        # Bestandsreservierung?" -> "ja genau so"). Das Material eines
        # gestarteten Jobs ist im Spiel weg; bisher hielt Plan 1 seinen
        # Anspruch darauf, bis der Job ABGELIEFERT war, und die frischen
        # Intermediates von Plan 2 galten so lange als Plan 1s. Mit der
        # Zuordnung gibt `_reserve_map_mitlaufend` (ueber `_belegt_fuer_plan`)
        # die Zutaten ab dem naechsten Bestandsabruf frei. Als "fertig" gilt
        # hier der START - er muss nach dem Einfrieren liegen. Fortschritt
        # zaehlt weiter NUR, was abgeliefert ist (`_belegt_s` liest die
        # gelieferten Jobs). SEIT 28.09.2026 (Nutzer "ja, wenn das eine gute
        # Loesung ist ... wir brauchen etwas, was fix haelt"): auch LAUFENDE
        # Jobs gehen durch Prioritaet und Frage - dann ist ein Job ab dem
        # Start zugeordnet, nicht erst beim Abliefern.
        _roh = getattr(self, "_bd_active_jobs_alle", None)
        if _roh is None:
            _roh = getattr(self, "_bd_active_jobs_map", None) or {}
        _jobs = jobs_fuer_zuordnung(getattr(self, "_bd_delivered_jobs", None),
                                    _roh, MainWindowHelpers._iso_job_ts)
        _start1640 = {int(_j["job_id"]): _j["start_ts"] for _j in _jobs}
        if not _jobs:
            return
        _plan_runs = {}
        _is_react = {}
        for _a in (assignments or []):
            try:
                _t = int(_a["tid"])
            except (KeyError, TypeError, ValueError):
                continue
            _plan_runs[_t] = _plan_runs.get(_t, 0) + int(_a.get("runs") or 0)
            # EINE Wahrheit fuer "ist das eine Reaktion", s. stufe_ist_reaktion.
            _is_react[_t] = stufe_ist_reaktion(_a.get("stage"))
        import time as _time_jz
        _klicks = _st.run_klicks_fuer_plan(
            _pid, aelter_als=_time_jz.time() - KLICK_FENSTER_SEK)
        # (emm1647) Jobs, die schon im eingefrorenen Bestand stecken, sind
        # nie Fortschritt dieses Plans; und der Deckel sind die Runs, die er
        # noch NICHT belegt hat - vorher zaehlte jeder Aufbau wieder ab 0,
        # und ein zweiter gleich grosser Job ging auf denselben Klick.
        _drin1647 = jobs_drin_von(getattr(self, "_bd_frozen", None))
        _jobs1647 = ohne_jobs(_jobs, _drin1647)
        _weg1647 = MainWindowHelpers.belegte_runs_seit(
            _st.job_zuordnung_fuer_plan(_pid), float("inf"), seit_ts,
            ohne=_drin1647) or {}
        _neu = job_zuordnen(_jobs1647, _klicks, _st.job_zuordnung_alle(),
                            _pid, {_t: _r - int(_weg1647.get(_t, 0) or 0)
                                   for _t, _r in _plan_runs.items()},
                            fremde_klicks=_st.run_klicks_andere(
                                _pid, aelter_als=_time_jz.time() - KLICK_FENSTER_SEK))
        for _jid, (_t, _r) in _neu.items():
            _st.job_zuordnung_setzen(
                _jid, _pid, _t, _r, "klick",
                ts=zuordnung_ts(_start1640.get(int(_jid)), seit_ts))
        if seit_ts is None:
            return
        _um_seit = self._umstrittene_seit(getattr(self, "settings", None), _pid)
        _eind = job_zuordnen_eindeutig(
            _jobs1647, _plan_runs, _is_react, _st.job_zuordnung_alle(),
            self._umstrittene_items(getattr(self, "settings", None), _pid),
            seit_ts, umstritten_seit=_um_seit)
        for _jid, (_t, _r) in _eind.items():
            _st.job_zuordnung_setzen(
                _jid, _pid, _t, _r, "eindeutig",
                ts=zuordnung_ts(_start1640.get(int(_jid)), seit_ts))
        # RUN-ZAHL (emm430): hat genau EIN Plan so viele Runs offen wie der
        # Job, gehoert er ihm - ohne Frage. Mehrere exakte Treffer bleiben
        # liegen und werden gefragt (die Prioritaet darf sie nicht nehmen).
        _mehrdeutig = set()
        try:
            _mehrdeutig = self._signatur_zuordnung_schreiben(_jobs)
        except Exception as _se:
            self._log_exception("Run-Zahl: Jobs", str(_se))
        # BAU-PRIORITAET (Kartenreihenfolge): was jetzt noch niemandem
        # gehoert, verteilt die Rangfolge - gespeichert, s. dort. SEIT
        # emm430 STILL (Nutzer: "Prioritaet, still"): keine Pruef-Frage mehr,
        # korrigiert wird ueber "Job assignments".
        try:
            self._prio_zuordnung_schreiben(
                [_j for _j in _jobs if int(_j["job_id"]) not in _mehrdeutig])
        except Exception as _pe:
            self._log_exception("Bau-Prioritaet: Jobs", str(_pe))
        # WAS DANACH NOCH OFFEN IST, wird EINMAL gefragt (Stufe C, Teil 2).
        # Hier wird nur GESAMMELT - gefragt wird ueber die Zeile im
        # Runplaner, nie von selbst. `_bd_job_offen` ist transient wie
        # `_bd_runplan_auto`: es entsteht bei jedem Aufbau neu.
        self._bd_job_offen = self._job_fragen(_jobs1647, _plan_runs,
                                              _is_react, seit_ts)
        # emm430: Prioritaets-Zuordnungen werden nicht mehr zur Pruefung
        # vorgelegt (`_prio_zur_pruefung` bleibt fuer die Pruefungen stehen).
        self._bd_job_prio = []

    def _job_fragen(self, jobs, plan_runs, is_react, seit_ts):
        """Die Jobs, die dem offenen Plan oder einem anderen gehoeren koennen
        und noch niemandem zugeordnet sind, mit den moeglichen Plaenen - fuer
        den Run planner und die stille Einkaufsliste (emm1869)."""
        from .. import store as _st
        _pid = getattr(self, "_bd_open_plan_id", None)
        _s = getattr(self, "settings", None)
        return [dict(_f, kandidaten=self._job_plan_kandidaten(_f["type_id"]))
                for _f in offene_job_fragen(
                    jobs, plan_runs, is_react, _st.job_zuordnung_alle(),
                    self._umstrittene_items(_s, _pid), seit_ts,
                    umstritten_seit=self._umstrittene_seit(_s, _pid))]

    def _inv_verbraucht_esi(self):
        """{material: Menge}, die gestartete Invention-Jobs DIESES
        eingefrorenen Plans schon verbraucht haben (emm431). Quelle: die
        Invention-Karte (`_bd_invention_needs`: Datacores, Decryptor,
        Versuche) und ESI (`_bd_active_jobs_alle` + `_bd_delivered_jobs`).
        Ungespeichert oder nicht eingefroren -> {} (kein Startzeitpunkt,
        ab dem gezaehlt werden duerfte)."""
        self._bd_inv_esi_versuche = {}
        _pid = getattr(self, "_bd_open_plan_id", None)
        if _pid is None:
            return {}
        _s = getattr(self, "settings", None) or {}
        _ich = None
        for _p in (_s.get("bau_saved_plans") or []):
            if str(_p.get("id")) == str(_pid):
                _ich = _p
                break
        _seit = ((_ich or {}).get("frozen") or {}).get("ts")
        if _seit is None:
            return {}
        _je, _max = {}, {}
        for _bp, _i in (getattr(self, "_bd_invention_needs", None) or {}).items():
            _n = int((_i or {}).get("attempts") or 0)
            if _n <= 0:
                continue
            _per = {}
            for _d, _q in ((_i or {}).get("datacores") or []):
                _per[int(_d)] = _per.get(int(_d), 0) + int(_q or 0) // _n
            if (_i or {}).get("decryptor_id"):
                _per[int(_i["decryptor_id"])] = _per.get(int(_i["decryptor_id"]), 0) + 1
            _je[int(_bp)] = _per
            _max[int(_bp)] = _n
        # (emm1782) die Karte zeigt nur die laufende Runde - die Versuche der
        # vorigen haben von IHREM Material nichts verbraucht.
        for _bp, _d in ((getattr(self, "_bd_inv_rest_stand", None)
                         or {}).get("round") or {}).items():
            if _bp in _max:
                _max[_bp] = min(_max[_bp], int(_d or 0))
        if not _je:
            return {}
        # UMSTRITTEN: erfindet ein anderer offener Plan dasselbe (baut er
        # das T2-Produkt dieser Blaupause), zaehlt der Job nirgends.
        _p2b = getattr(getattr(self, "_bd_recipes", None), "product_to_bp", None) or {}
        _prod = {}
        for _t, _v in _p2b.items():
            try:
                if int(_v[0]) in _je:
                    _prod[int(_v[0])] = int(_t)
            except (TypeError, ValueError, IndexError):
                continue
        # (emm1558) EINE Stelle, mit der Bau-Rangfolge.
        _andere = MainWindowHelpers.inv_andere_plaene_items(_s, _pid)
        _um = {b for b, t in _prod.items() if t in _andere}
        _jobs = [j for js in (getattr(self, "_bd_active_jobs_alle", None) or {}).values()
                 for j in (js or [])]
        _jobs += list(getattr(self, "_bd_delivered_jobs", None) or [])
        mats, vers = invention_verbraucht(_jobs, _seit, _je, _max,
                                          MainWindowHelpers._iso_job_ts, _um)
        self._bd_inv_esi_versuche = vers
        return mats

    def _inv_rest_esi(self):
        """{Material: Restbedarf} an Invention-Material fuer den offenen
        EINGEFRORENEN Plan (emm1381) - oder None, wenn der Plan seine
        Versuche nicht hergibt (nicht eingefroren, Decryptor gewechselt,
        eigene Kopien beim Einfrieren): dann rechnet der Materialien-Reiter
        wie bisher ueber `_inv_verbraucht_esi`.

        Quellen: `_bd_inv_plan1381` (Versuche und Material je Versuch aus
        dem Schnappschuss, gemerkt in `_fill_invention_tab`), die
        Invention-Karte (`_bd_invention_needs`) und ESI
        (`_bd_active_jobs_alle` + `_bd_delivered_jobs`)."""
        import time as _zeit
        self._bd_inv_rest_versuche = {}
        self._bd_inv_rest_stand = None        # emm1556: s. unten
        merk = getattr(self, "_bd_inv_plan1381", None)
        # (emm1567) GIBT DER PLAN SEINE VERSUCHE NICHT HER, bleibt die
        # MATERIAL-Rechnung beim alten Weg (Rueckgabe None, wie bisher) -
        # der STAND fuer den Run planner (gefahren, schwebend, Karte, noch
        # zu starten) wird trotzdem gerechnet. GEMESSEN an seinem Plan "All
        # 4 Mainfaction Ships" (26 erfundene Schiffe, die sich die Datacores
        # teilen: die Versuche lassen sich aus dem Schnappschuss nicht
        # eindeutig zurueckrechnen): `invention_stand.txt` meldete
        # "remaining-need calculation: not active" - der ganze Schutz gegen
        # verdeckte Nachhol-Versuche (emm1556) griff bei ihm nicht.
        _plan_da = bool(isinstance(merk, dict) and merk.get("versuche")
                        and merk.get("je"))
        _pid = getattr(self, "_bd_open_plan_id", None)
        if _pid is None:
            return None
        _s = getattr(self, "settings", None) or {}
        _ich = next((_p for _p in (_s.get("bau_saved_plans") or [])
                     if str(_p.get("id")) == str(_pid)), None)
        _seit = ((_ich or {}).get("frozen") or {}).get("ts")
        if _seit is None:
            return None
        je = ({int(b): dict(m) for b, m in merk["je"].items()}
              if _plan_da else {})
        plan = ({int(b): int(n) for b, n in merk["versuche"].items()}
                if _plan_da else {})
        # die Blaupausen, um die es geht: die des Plans - ohne ihn die der
        # Karte.
        _bps = set(plan)
        if not _plan_da:
            for _bp in (getattr(self, "_bd_invention_needs", None) or {}):
                try:
                    _bps.add(int(_bp))
                except (TypeError, ValueError):
                    continue
        if not _bps:
            return None
        _p2b = getattr(getattr(self, "_bd_recipes", None), "product_to_bp",
                       None) or {}
        _prod = {}
        for _t, _v in _p2b.items():
            try:
                if int(_v[0]) in _bps:
                    _prod[int(_v[0])] = int(_t)
            except (TypeError, ValueError, IndexError):
                continue
        # UMSTRITTEN (wie in `_inv_verbraucht_esi`): erfindet ein anderer
        # offener Plan dasselbe, ist nicht klar, wessen Job es war - dann
        # zaehlt kein Job, der Bedarf bleibt beim vollen Plan (Regel 3).
        # (emm1558) EINE Stelle, mit der Bau-Rangfolge.
        _andere = MainWindowHelpers.inv_andere_plaene_items(_s, _pid)
        _um = {b for b, t in _prod.items() if t in _andere}
        _aktiv = [j for js in (getattr(self, "_bd_active_jobs_alle", None)
                               or {}).values() for j in (js or [])]
        _gel = list(getattr(self, "_bd_delivered_jobs", None) or [])
        _iso = MainWindowHelpers._iso_job_ts
        gef, schw = inv_jobs_zaehlen(_aktiv, _gel, _seit, _bps - _um,
                                     _iso, _zeit.time())
        karte = {}
        for _bp, _i in (getattr(self, "_bd_invention_needs", None)
                        or {}).items():
            try:
                # (emm1782) was JETZT fehlt - "attempts" zeigt die Runde.
                karte[int(_bp)] = int((_i or {}).get(
                    "attempts_live", (_i or {}).get("attempts")) or 0)
            except (TypeError, ValueError):
                continue
        # (emm1582) BAU-Jobs nur, soweit sie diesem Plan gehoeren koennen.
        try:
            from .. import store as _st1582
            _zu1582 = _st1582.job_zuordnung_alle() or {}
        except Exception:
            _zu1582 = {}
        _str1582 = {_prod[_b] for _b in _um if _b in _prod}
        _bakt1582 = jobs_dieses_plans(_aktiv, _pid, _zu1582, _str1582)
        _bgel1582 = jobs_dieses_plans(_gel, _pid, _zu1582, _str1582)
        _bau = inv_bau_begonnen(_bakt1582, _bgel1582, _seit, _prod, _iso)
        _bau0 = set(_bau)                 # emm1557: vor der Berichtigung
        # (emm1383) DER BAU VERBRAUCHT KOPIEN: die Karte wird um die
        # verbauten Runs berichtigt (`inv_karte_nach_bau`); nur wo die
        # Angaben dafuer fehlen, gilt allein der Plan.
        if _bau:
            try:
                _br = (((_ich or {}).get("frozen") or {}).get("plan_snapshot")
                       or {}).get("build_runs") or {}
                _runs_plan = {_b: int(_br.get(_t, _br.get(str(_t), 0)) or 0)
                              for _b, _t in _prod.items()}
                _kopie = {}
                for _bp, _i in (getattr(self, "_bd_invention_needs", None)
                                or {}).items():
                    _kopie[int(_bp)] = (int((_i or {}).get("runs_je_kopie") or 0),
                                        float((_i or {}).get("prob") or 0))
                _eig = {int(_a): int(_b) for _a, _b in
                        (self._resolve_inv_owned_runs() or {}).items()}
                karte, _bau = inv_karte_nach_bau(
                    karte, _bau,
                    inv_gebaute_runs(_bakt1582, _bgel1582, _seit, _prod, _iso,
                                     _zeit.time()),
                    _eig, _runs_plan, _kopie, float(self._bd_inv_confidence()))
            except Exception:
                pass          # Angaben fehlen -> wie bisher nur der Plan
        # (emm1557) FRISCH ABGELIEFERTE JOBS GENAUER: steht fest, dass die
        # Blaupausen-Liste der Karte die Kopien eines abgelieferten Jobs
        # noch nicht enthalten KANN (Lieferung nach ihrem Datenstand), und
        # nennt ESI seine Erfolge, zaehlen DIESE statt der Hoffnung - ein
        # Fehlschlag ist dann sofort Bedarf, nicht erst nach einer Stunde.
        # Enthaelt die Liste die Kopien schon, schwebt der Job nicht mehr.
        # Ohne gemerkten Stand (`_bd_owned_bpc_meta`) bleibt alles beim
        # 65-Minuten-Fenster. Nicht fuer Blaupausen im Bau (dort rechnet
        # `inv_karte_nach_bau`).
        _meta1557 = getattr(self, "_bd_owned_bpc_meta", None)
        _ohne1557 = set()
        if isinstance(_meta1557, dict):
            try:
                def _stand1557(_j):
                    _art = "corp" if _j.get("corp_id") else "char"
                    _wer = _j.get("corp_id") or _j.get("char_id")
                    try:
                        return _meta1557.get((_art, int(_wer)))
                    except (TypeError, ValueError):
                        return None
                _info1557 = {}
                for _bp, _i in (getattr(self, "_bd_invention_needs", None)
                                or {}).items():
                    try:
                        _info1557[int(_bp)] = (
                            int((_i or {}).get("successes_needed") or 0),
                            int((_i or {}).get("runs_je_kopie") or 0),
                            float((_i or {}).get("prob") or 0))
                    except (TypeError, ValueError):
                        continue
                _weg1557, _erf1557 = inv_frische_lage(
                    _gel, _seit, _bps - _um - _bau0, _iso,
                    _zeit.time(), _stand1557)
                karte, schw, _ohne1557 = inv_karte_mit_erfolgen(
                    karte, schw, _weg1557, _erf1557, _info1557,
                    float(self._bd_inv_confidence()))
            except Exception as _e1557:
                self._log_exception("Invention: fresh jobs", str(_e1557))
        rest = (inv_rest_versuche(plan, gef, karte, schw, _bau)
                if _plan_da else {})
        _start1782 = (inv_noch_zu_starten(plan, karte, schw, rest, _bau)
                      if _plan_da else
                      inv_zu_starten_ohne_plan(_bps, karte, schw, _bau))
        # (emm1641/emm1782) was JETZT fehlt, haelt andere Plaene vom Material
        # ab - auch wenn dieser Plan erst nach der Runde nachplant.
        self._bd_inv_start_live = dict(_start1782)
        _lage1782 = self._inv_runde_pflegen(
            _ich, _seit, karte, _start1782, gef, schw, _um, _bau0, _ohne1557,
            _gel, plan)
        for _b82, (_n82, _s82, _d82) in _lage1782.items():
            karte[_b82], _start1782[_b82] = _n82, _s82
            if _plan_da:
                rest[_b82] = max(0, int(plan.get(_b82, 0) or 0)
                                 - int(gef.get(_b82, 0) or 0), _s82)
        self._bd_inv_rest_versuche = rest
        # (emm1556) DERSELBE STAND FUER DEN RUN PLANNER (Regel 9): gefahrene
        # und schwebende Versuche und die umstrittenen Blaupausen - damit
        # seine Zeilen dieselben Versuche offen zeigen, fuer die hier noch
        # Material gerechnet wird. (emm1559) dazu die Karte, wie sie HIER
        # gilt, und die Blaupausen, die nach Baubeginn berichtigt wurden.
        self._bd_inv_rest_stand = {"driven": dict(gef),
                                   "pending": dict(schw),
                                   "contested": set(_um),
                                   "plan": dict(plan),
                                   "card": dict(karte),
                                   "card_fixed": set(_bau0) - set(_bau),
                                   "uncredited": set(_ohne1557),
                                   # (emm1563) was noch zu STARTEN ist -
                                   # nicht dasselbe wie das Material-Budget
                                   "to_start": _start1782,
                                   # (emm1782) Blaupausen in einer Runde:
                                   # {bp: in dieser Runde schon gestartet}
                                   "round": {_b82: _d82 for _b82,
                                             (_n82, _s82, _d82)
                                             in _lage1782.items()},
                                   "plan_known": _plan_da}
        if not _plan_da:
            # (emm1575) MATERIAL AUS DER KARTE: noch zu startende Versuche
            # mal Material je Versuch. Vorher ging es hier IMMER auf den
            # alten Weg - mit dem Bestand vom Einfriertag.
            _je1575 = getattr(self, "_bd_inv_je1575", None)
            if not isinstance(_je1575, dict):
                return None
            _pm1575 = inv_material_ids(
                ((_ich or {}).get("frozen") or {}).get("plan_snapshot"))
            _erg1575 = inv_rest_aus_karte(
                _bps, self._bd_inv_rest_stand["to_start"],
                {int(_b): _m for _b, _m in _je1575.items()}, _pm1575)
            if _erg1575 is None:
                return None
            self._bd_inv_rest_versuche = dict(_erg1575[0])
            return _erg1575[1]
        return inv_rest_bedarf(rest, je)

    def _inv_runde(self):
        """Die laufende Invention-Runde des offenen eingefrorenen Plans
        (emm1782, s. `inv_runde_schritt`) - oder None."""
        fz = getattr(self, "_bd_frozen", None)
        r = fz.get("inv_runde") if isinstance(fz, dict) else None
        return r if isinstance(r, dict) else None

    def _inv_runde_pflegen(self, ich, seit, karte, start, gef, schw, um,
                           bau0, ohne, gel, plan):
        """Den Stand der Invention-Runde fortschreiben (emm1782) - gerufen
        von `_inv_rest_esi`. -> {Blaupause: (Versuche der Runde, davon noch
        zu starten, davon schon gestartet)} fuer alle, die in ihr stecken.

        Gemerkt wird sie beim EINGEFRORENEN Plan (wie `nachlauf_max`): neues
        Einfrieren = neue Runde 1. Geschrieben erst, wenn EVEs Jobs und die
        eigenen Blaupausen vollstaendig da sind - ein halber Stand darf nie
        eine Runde beenden."""
        import time as _zeit
        fz = getattr(self, "_bd_frozen", None)
        if not isinstance(fz, dict) or fz.get("ts") != seit:
            self._bd_inv_runde_info = None
            return {}
        iso = MainWindowHelpers._iso_job_ts
        needs = getattr(self, "_bd_invention_needs", None) or {}
        meta = getattr(self, "_bd_owned_bpc_meta", None)
        reif = bool(getattr(self, "_bd_jobs_voll", False)
                    and not getattr(self, "_bd_bp_abruf_fehl", False)
                    and getattr(self, "_bd_owned_bp_cache", None)
                    and isinstance(meta, dict)
                    and not self._bd_bp_fehler_echt())
        sig = {b: str((needs.get(b) or {}).get("runde_sig") or "")
               for b in start}
        # Ergebnis noch offen: EVE nennt es nicht, und die Blaupausen-Liste
        # ist aelter als die Ablieferung (nach Baubeginn zaehlt `ohne` nicht).
        unsicher, letzte = set(ohne or ()), None
        for j in (gel or ()):
            try:
                b = int(j.get("product_type_id") or 0)
                if int(j.get("activity_id") or 0) != 8 or b not in karte:
                    continue
                s, e = iso(j.get("start_date")), iso(j.get("completed_date"))
                if s is None or float(s) < float(seit) or e is None:
                    continue
                wer = (("corp", int(j["corp_id"])) if j.get("corp_id")
                       else ("char", int(j.get("char_id") or 0)))
            except (TypeError, ValueError, AttributeError):
                continue
            letzte = max(float(e), letzte or 0.0)
            st = (meta or {}).get(wer) if isinstance(meta, dict) else None
            if (st is not None and float(st) < float(e)
                    and (b in bau0 or j.get("successful_runs") is None)):
                unsicher.add(b)
        erg = inv_ergebnisse(gel, seit, set(karte), iso)
        genug = set()
        for b, (ok, _n, alle) in erg.items():
            i = needs.get(b) or {}
            try:
                if alle and int(i.get("runs_noetig") or 0) > 0 and ok * int(
                        i.get("runs_je_kopie") or 0) >= int(i["runs_noetig"]):
                    genug.add(b)
            except (TypeError, ValueError):
                continue
        alt = fz.get("inv_runde")
        # ein Plan von vor emm1782, der seine Versuche schon verbraucht hat,
        # steckt bereits in der zweiten Runde.
        zweite = bool(plan) and any(
            int(plan.get(b, 0) or 0) > 0
            and int(gef.get(b, 0) or 0) >= int(plan[b]) and int(n or 0) > 0
            for b, n in start.items())
        neu, was = inv_runde_schritt(
            alt, sig, karte, start, gef, schw, reif, unsicher, genug,
            ende_ts=letzte or _zeit.time(), zweite=zweite)
        if was and neu:
            for ziel in ((ich or {}).get("frozen"), fz):
                if isinstance(ziel, dict) and ziel.get("ts") == seit:
                    ziel["inv_runde"] = neu
            if not getattr(self, "_nur_rechnen", False):       # emm1870
                try:
                    self._log_step("invention round: %s, round %s" % (
                        was, neu.get("nr")))
                except Exception:
                    pass
                if was == "naechste":
                    self._inv_runde_beginnt(ich)
                from .. import config as _cfg
                _cfg.save_settings_async(self.settings)
        if not neu:
            self._bd_inv_runde_info = None
            return {}
        aus = {}
        for b in start:
            if (str(b) not in neu["soll"]
                    or neu["sig"].get(str(b), "") != sig[b]):
                continue
            n = max(0, int(neu["soll"][str(b)]) - int(neu["base"][str(b)]))
            s = min(n, max(0, int(neu["soll"][str(b)])
                           - int(gef.get(b, 0) or 0)))
            if b in genug or int(karte.get(b, 0) or 0) <= 0:
                s = 0           # es sind genug T2-Blaupausen da
            aus[b] = (n, s, n - s)
        if was and any(n != int((needs.get(b) or {}).get("attempts") or 0)
                       for b, (n, _s, _d) in aus.items()):
            self._inv_runde_neu_rechnen()
        # FUER DIE MELDUNG IM RUN PLANNER
        self._bd_inv_runde_info = {
            "nr": int(neu["nr"]),
            "offen": {b: s for b, (_n, s, _d) in aus.items() if s > 0},
            "erg": {b: erg[b] for b in aus if b in erg},
            # genug gelungen, aber die Blaupausen fehlen im Bestand
            "vermisst": sorted(b for b in aus if reif and b in genug
                               and b not in unsicher and b not in bau0
                               and not schw.get(b)
                               and int(karte.get(b, 0) or 0) > 0)}
        return aus

    def _inv_runde_beginnt(self, ich):
        """EINE NEUE RUNDE FAENGT AN (emm1782): die Haken der alten Kopier-
        und Invention-Zeilen gelten nicht fuer die neuen (gleicher Schluessel
        je Charakter und Blaupause), ihr gemerktes Zeilenbild auch nicht.
        Zusatzkopien fuer den Bau behalten ihren Haken."""
        def _weg(k):
            t = str(k).split("|")
            return ((t[0] in ("copy", "inv") and "bau" not in t[3:])
                    or t[:2] in (["char", "copy"], ["char", "inv"]))
        for name in ("_bd_runplan_checked", "_bd_char_auto_haken"):
            menge = getattr(self, name, None)
            if isinstance(menge, set):
                menge.difference_update([k for k in menge if _weg(k)])
        ts = getattr(self, "_bd_runplan_ts", None)
        if isinstance(ts, dict):
            for k in [k for k in ts if _weg(k)]:
                ts.pop(k, None)
        if isinstance(ich, dict) and ich.get("checked_runplan"):
            ich["checked_runplan"] = [k for k in ich["checked_runplan"]
                                      if not _weg(k)]
        self._bd_science_bild = {}

    def _inv_runde_neu_rechnen(self):
        """Der Plan rechnet einmal neu, nachdem die Runde ihre Zahlen
        geaendert hat (emm1782): Karte, Materialien und Einkaufsliste sollen
        dieselben Versuche zeigen."""
        dlg = getattr(self, "_bd_dialog", None)
        if dlg is not None and getattr(self, "_bd_full_rebuild", None):
            from PySide6.QtCore import QTimer
            QTimer.singleShot(0, lambda: (
                self._bd_rebuild_oder_sammeln("stock")
                if getattr(self, "_bd_dialog", None) is dlg else None))

    @staticmethod
    def stufe_mit_status(text, status):
        """"Copying  \u00b7  Struktur" + "Completed" -> "Copying  (Completed)
        \u00b7  Struktur" (emm1652). Der Zusatz stand hinter dem Strukturnamen
        und war dort abgeschnitten ("(C..."); der Name darf es sein. Rein."""
        kopf, trenner, rest = str(text).partition("  \u00b7  ")
        return f"{kopf}  ({status}){trenner}{rest}"

    def _bd_bp_im_job_wirksam(self):
        """`_bd_bp_im_job` plus die Blaupausen, die ein laufender ESI-Job
        belegt (emm580, `bp_im_job_mit_jobs`) - EINE Stelle fuer
        Blueprints-Reiter, Kopieranleitung und Runplaner (Regel 9)."""
        return bp_im_job_mit_jobs(
            getattr(self, "_bd_bp_im_job", None),
            getattr(self, "_bd_active_jobs_alle", None))

    def _aktive_jobs_filtern(self):
        """Laufende Jobs NUR fuer den Plan, dem sie gehoeren (Nutzer
        28.09.2026, gemessen mit werkzeuge/szenario_prioritaet.py: lief ein
        Job von Plan A, zeigten auch B und C seine Runs als erledigt - der
        Runplaner zaehlte `_bd_active_jobs_map` ungeteilt fuer JEDEN Plan).

        Quelle ist `job_zuordnung` - dieselbe wie bei abgelieferten Jobs:
          * zugeordnet zu DIESEM Plan -> `_bd_active_jobs_map` (zaehlt),
          * zugeordnet zu einem ANDEREN Plan -> nirgends,
          * noch NIEMANDEM zugeordnet (und nach dem Einfrieren gestartet) ->
            `_bd_active_unzugeordnet`: zaehlt NICHT als erledigt, die Zeile
            sagt "laeuft, noch keinem Plan zugeordnet" (Regel 3 - lieber
            eine offene Zeile als Material, das doppelt abgebucht wird).
        Ungespeicherter Plan (keine Plan-Id): wie bisher alles, er kann
        keine Zuordnung haben. Die Rohliste bleibt in `_bd_active_jobs_alle`
        (die Zuordnung selbst braucht ALLE Jobs)."""
        from .. import store as _st
        alle = getattr(self, "_bd_active_jobs_alle", None)
        if alle is None:
            alle = dict(getattr(self, "_bd_active_jobs_map", None) or {})
            self._bd_active_jobs_alle = alle
        pid = getattr(self, "_bd_open_plan_id", None)
        if pid is None:
            self._bd_active_jobs_map = dict(alle)
            self._bd_active_unzugeordnet = {}
            return
        # (emm1647) was schon im eingefrorenen Bestand steckt, ist kein
        # eigener laufender Fortschritt (`jobs_drin_von`).
        _drin1647 = jobs_drin_von(getattr(self, "_bd_frozen", None))
        zu = {_j: _e for _j, _e in (_st.job_zuordnung_fuer_plan(pid)
                                    or {}).items() if int(_j) not in _drin1647}
        verg = _st.job_zuordnung_alle() or {}
        seit = None
        for _p in ((getattr(self, "settings", None) or {}).get("bau_saved_plans") or []):
            if str(_p.get("id")) == str(pid):
                seit = (_p.get("frozen") or {}).get("ts")
                break
        mein, offen = {}, {}
        for _t, _js in (alle or {}).items():
            for _j in (_js or []):
                try:
                    _jid = int(_j.get("job_id"))
                except (TypeError, ValueError):
                    continue          # ohne job_id kein Beleg - zaehlt nicht
                if _jid in zu:
                    mein.setdefault(_t, []).append(_j)
                elif _jid not in verg:
                    _st_ts = MainWindowHelpers._iso_job_ts(_j.get("start_date"))
                    if seit is None or (_st_ts is not None and _st_ts >= float(seit)):
                        offen.setdefault(_t, []).append(_j)
        self._bd_active_jobs_map = mein
        self._bd_active_unzugeordnet = offen

    def _science_jobs_dieses_plans(self):
        """Laufende Jobs, die in den Kopier- und Erfindungs-Zeilen dieses
        Plans zaehlen duerfen (emm1637).

        NUTZER 24.12.2026 mit Bild: "Baupl\u00e4ne die nichts machen zeigen
        Bauschleifen anderer Pl\u00e4ne an". Kopier- und Erfindungs-Jobs haben
        keine Plan-Zuordnung; der eingefrorene Plan zaehlt deshalb nur, was
        nach dem Einfrieren gestartet wurde. Ein GESPEICHERTER, aber nicht
        eingefrorener Plan hat noch nichts gestartet - vorher bekam er jeden
        laufenden Job derselben Blaupause als seinen eigenen (sein Fall:
        zwei Raptor-Erfindungen in Multi Build Plan 2). Jetzt keinen, wie
        die Bau-Zeilen seit 28.09.2026. Ungespeichert bleibt es beim
        Bisherigen (`_aktive_jobs_filtern`: wer nie speichert, sieht seine
        Jobs weiter)."""
        alle = getattr(self, "_bd_active_jobs_alle", None) or {}
        pid = getattr(self, "_bd_open_plan_id", None)
        if pid is None or (getattr(self, "_bd_frozen", None) or {}).get("ts"):
            return alle
        for _p in ((getattr(self, "settings", None) or {}).get(
                "bau_saved_plans") or []):
            if str(_p.get("id")) == str(pid):
                return alle if (_p.get("frozen") or {}).get("ts") else {}
        return alle

    def _jobs_karte_plan_gefiltert(self):
        """True NUR, wenn `_bd_active_jobs_map` wirklich plan-gefiltert ist
        (emm717, Nutzer 25.10.2026: "gespeichert aber noch nicht gefrohren /
        reserviert funktioniert also nicht - koennen wir da was machen").

        `_aktive_jobs_filtern` laeuft ausschliesslich im Einfrier-Zweig des
        Zeitplan-Aufbaus (mw_bauplan_tabs, Bedingung: frozen mit
        plan_snapshot UND ts). Ein GESPEICHERTER, aber noch NICHT
        gefrorener Plan hat zwar eine Plan-Id, seine Karte traegt aber ALLE
        laufenden Jobs aller Plaene - genau wie beim frischen Plan. Wer
        dort nur auf die Plan-Id schaut (so taten es das Erledigt-Budget,
        `_rest_geliefert_jetzt` und der Vorstufen-Block bis emm717), laesst
        fremde Jobs als eigenen Fortschritt zaehlen - die GEFAEHRLICHE
        Richtung aus emm715, nur einen Speicherstand spaeter.

        EINE Funktion fuer alle drei Leser (Regel 9): zaehlen duerfen die
        Karten-Jobs nur, wenn Plan-Id UND Einfrier-Stand (mit Snapshot und
        Zeitstempel) da sind - dieselbe Bedingung, unter der der Aufbau die
        Filterung wirklich faehrt. Sonst gilt die Umstritten-Regel wie beim
        frischen Plan (harmlose Richtung: schlimmstenfalls zeigt der Plan
        zu viel offen, nie zu wenig). Nachgefahren in
        werkzeuge/sim_emm715_lebenszyklus.py (Szenario C), gepinnt in b216
        (gespeichert-ungefroren) und aa717 (Verdrahtung)."""
        _frz = getattr(self, "_bd_frozen", None)
        return bool(getattr(self, "_bd_open_plan_id", None)
                    and _frz
                    and _frz.get("plan_snapshot")
                    and _frz.get("ts"))

    def _prio_zuordnung_schreiben(self, jobs_geliefert):
        """Noch niemandem gehoerende gelieferte Jobs nach BAU-PRIORITAET
        (Kartenreihenfolge, Nutzer 28.09.2026) verteilen und SPEICHERN
        (Quelle "prioritaet"). Gespeichert, weil Umsortieren sonst schon
        gebaute Jobs rueckwirkend verschob; der Nutzer bestaetigt oder
        haengt sie im Frage-Dialog um (dann "nutzer").

        Gerechnet ueber ALLE offenen, eingefrorenen Plaene mit Rang, damit
        #1 zuerst satt wird (`prio_jobs_zuteilen`, rein). `jobs_geliefert`
        im Format von `_job_zuordnung_nachfuehren` (fertig_ts). Rueckgabe:
        {job_id: plan_id} der neu geschriebenen."""
        from .. import store as _st
        _jobs = [dict(_j, _ts=_j.get("fertig_ts")) for _j in (jobs_geliefert or [])
                 if _j.get("fertig_ts") is not None and _j.get("job_id") is not None]
        _plaene = self._prio_plaene() if _jobs else []
        if not _plaene:
            return {}
        _rp = set(getattr(getattr(self, "_bd_recipes", None),
                          "reaction_products", None) or ())
        _, _verteilt = prio_jobs_zuteilen(
            _jobs, _plaene, _st.job_zuordnung_alle().keys(),
            lambda _t: int(_t) in _rp)
        _nach_job = {int(_j["job_id"]): _j for _j in _jobs}
        _seit1640 = {str(_p["id"]): _p.get("seit") for _p in _plaene}
        _neu = {}
        for _jid, _pid in _verteilt.items():
            _j = _nach_job.get(int(_jid)) or {}
            if _st.job_zuordnung_setzen(int(_jid), _pid, _j.get("product_type_id"),
                                        _j.get("runs"), "prioritaet",
                                        ts=zuordnung_ts(
                                            _j.get("start_ts"),
                                            _seit1640.get(str(_pid)))):
                _neu[int(_jid)] = _pid
        return _neu

    def _signatur_zuordnung_schreiben(self, jobs):
        """`signatur_zuteilen` ueber alle offenen, eingefrorenen Plaene;
        eindeutige Treffer gespeichert ("signatur"). -> {mehrdeutige job_ids}
        (emm430)."""
        from .. import store as _st
        _jobs = [dict(_j, _ts=_j.get("fertig_ts")) for _j in (jobs or [])
                 if _j.get("fertig_ts") is not None and _j.get("job_id") is not None]
        _plaene = self._prio_plaene() if _jobs else []
        if not _plaene:
            return set()
        _rp = set(getattr(getattr(self, "_bd_recipes", None),
                          "reaction_products", None) or ())
        if self._prio_widerlegt(_jobs, _plaene, lambda _t: int(_t) in _rp):
            _plaene = self._prio_plaene()
        _verteilt, _mehr = signatur_zuteilen(
            _jobs, _plaene, _st.job_zuordnung_alle().keys(),
            lambda _t: int(_t) in _rp)
        _nach_job = {int(_j["job_id"]): _j for _j in _jobs}
        _seit1640 = {str(_p["id"]): _p.get("seit") for _p in _plaene}
        for _jid, _pid in _verteilt.items():
            _j = _nach_job.get(int(_jid)) or {}
            _st.job_zuordnung_setzen(int(_jid), _pid, _j.get("product_type_id"),
                                     _j.get("runs"), "signatur",
                                     ts=zuordnung_ts(
                                         _j.get("start_ts"),
                                         _seit1640.get(str(_pid))))
        return set(_mehr)

    def _prio_widerlegt(self, jobs, plaene, ist_reaktion):
        """`prio_zuruecknehmen` ausfuehren: widerlegte stille Zuordnungen aus
        der Tabelle nehmen (emm1857). -> {job_id: Eintrag}. EINE Stelle fuer
        Run planner und Stock locations."""
        from .. import store as _st
        weg = prio_zuruecknehmen(
            jobs, plaene, _st.job_zuordnung_mit_quelle("prioritaet"),
            _st.job_zuordnung_alle().keys(), ist_reaktion)
        if weg:
            _st.job_zuordnung_jobs_loeschen(list(weg))
        return weg

    def _nachlauf_merken(self, nachlauf):
        """Was der offene, eingefrorene Plan UEBER den Plan hinaus noch baut
        ("+8 to run"), in seinen Eintrag schreiben (emm1857) - nur er selbst
        kann es rechnen, die Zuteilung der Jobs braucht es auch, wenn ein
        anderer Plan offen ist. -> True, wenn sich etwas geaendert hat."""
        from .. import config as _cfg
        pid = getattr(self, "_bd_open_plan_id", None)
        if pid is None or getattr(self, "_bd_active_jobs_alle", None) is None:
            return False
        ich = next((p for p in self._prio_plaene()
                    if str(p["id"]) == str(pid)), None)
        if ich is None:
            return False
        # (emm1895) OHNE die Runs, die der Bestand nur gestrichen hatte: die
        # stehen schon in den Plan-Runs. Mitgezaehlt verlangte Stock locations
        # das Material fuer mehr Runs, als der Run planner zeigt.
        _gestr1895 = getattr(self, "_bd_bestand_runs", None) or {}
        ziel = nachlauf_ziel(ich["plan"], ich["belegt"], {
            int(t): int(n or 0) - int(_gestr1895.get(int(t), 0) or 0)
            for t, n in (nachlauf or {}).items()})
        neu = ({"seit": ich["seit"], "runs": {str(t): r for t, r
                                              in sorted(ziel.items())}}
               if ziel else None)
        for p in (self.settings.get("bau_saved_plans") or []):
            if isinstance(p, dict) and str(p.get("id")) == str(pid):
                if p.get("nachlauf_ziel") == neu:
                    return False
                if neu:
                    p["nachlauf_ziel"] = neu
                else:
                    p.pop("nachlauf_ziel", None)
                if not getattr(self, "_nur_rechnen", False):       # emm1870
                    _cfg.save_settings_async(self.settings)
                return True
        return False

    def _prio_plaene(self, zusatz=None):
        """Offene, eingefrorene Plaene in Bau-Prioritaet, mit Bau-Runs und
        schon belegten Runs - fuer Prioritaet UND Run-Zahl (eine Quelle).
        `zusatz` {Plan-Id: sein `nachlauf_ziel` von jetzt} geht vor dem, was
        am Plan steht (emm1870)."""
        from .. import store as _st
        _s = getattr(self, "settings", None) or {}
        _rang = MainWindowHelpers.plan_rang(_s)
        if not _rang:
            return []
        _nach_id = {str(p.get("id")): p for p in (_s.get("bau_saved_plans") or [])}
        _plaene = []
        for _pid_s, _r in sorted(_rang.items(), key=lambda kv: kv[1]):
            _p = _nach_id.get(_pid_s) or {}
            _frz = _p.get("frozen") or {}
            _snap = _frz.get("plan_snapshot")
            if not _snap or not _frz.get("ts"):
                continue
            _seit = float(_frz["ts"])
            _runs = MainWindowHelpers._plan_snapshot_unpack(_snap).get("build_runs") or {}
            # (emm1647) nur Jobs DIESES Durchlaufs (Regel wie emm1346): die
            # eines frueheren nahmen dem Plan sonst seine offenen Runs weg.
            _drin = jobs_drin_von(_frz)
            _bel = MainWindowHelpers.belegte_runs_seit(
                _st.job_zuordnung_fuer_plan(_p.get("id")), float("inf"),
                _seit, ohne=_drin) or {}
            # (emm1857) DER NACHLAUF GEHOERT DAZU: was der Run planner dieses
            # Plans ueber den Plan hinaus verlangt, ist SEIN offener Bedarf.
            _plan1857 = {int(_t): int(_r2 or 0) for _t, _r2 in _runs.items()}
            _runs = dict(_plan1857)
            _nz = (zusatz or {}).get(_p.get("id"),
                                     _p.get("nachlauf_ziel")) or {}
            if _nz.get("seit") == _seit:
                for _t, _r2 in (_nz.get("runs") or {}).items():
                    if int(_t) in _runs:
                        _runs[int(_t)] = max(_runs[int(_t)], int(_r2 or 0))
            _plaene.append({"id": _p.get("id"), "runs": _runs, "seit": _seit,
                            "belegt": _bel, "drin": _drin, "plan": _plan1857})
        return _plaene

    def _prio_zur_pruefung(self, plan_runs):
        """Nach Prioritaet verteilte, noch nicht bestaetigte Jobs, die DIESEN
        Plan betreffen (sein Item) - fuer den Frage-Dialog, vorbelegt mit dem
        Plan, dem sie jetzt gehoeren. Format wie `_bd_job_offen`."""
        from .. import store as _st
        _pr = {int(t) for t, r in (plan_runs or {}).items() if int(r or 0) > 0}
        aus = []
        for _jid, _e in sorted((_st.job_zuordnung_mit_quelle("prioritaet") or {}).items()):
            try:
                _t = int(_e.get("type_id") or 0)
            except (TypeError, ValueError):
                continue
            if _t not in _pr:
                continue
            _kand = self._job_plan_kandidaten(_t)
            # emm427: baut nur EIN offener Plan das Item, gibt es nichts zu
            # pruefen - die Prioritaet hatte gar keine Wahl.
            if len(_kand) <= 1:
                continue
            aus.append({"job_id": int(_jid), "type_id": _t,
                        "runs": int(_e.get("runs") or 0),
                        "fertig_ts": _e.get("ts"), "prio_plan": _e.get("plan_id"),
                        "kandidaten": _kand})
        return aus

    def _job_plan_kandidaten(self, type_id):
        """Welche gespeicherten Plaene kommen fuer diesen Job in Frage?

        Gelesen wird `reserve_map` - dieselbe Quelle wie
        `_umstrittene_items`, also genau die Liste, aus der der Streit
        ueberhaupt entstanden ist. Der OFFENE Plan steht vorn: er ist der
        wahrscheinlichste, und der Dialog soll nicht zum Suchspiel werden.
        Rueckgabe: [(plan_id, Name), ...].
        """
        _tid = int(type_id)
        _pid = getattr(self, "_bd_open_plan_id", None)
        raus, _gesehen = [], set()
        _mitgl = MainWindowHelpers.buendel_mitglieder(getattr(self, "settings", None) or {})
        for _p in ((getattr(self, "settings", None) or {})
                   .get("bau_saved_plans") or []):
            _id = _p.get("id")
            if _id is None:
                continue
            # Buendel-Mitglied: zur Wahl steht das Buendel, nicht sein Teil.
            if str(_id) in _mitgl:
                continue
            # DIESELBE REGEL WIE DIE FRAGE (emm427, Nutzer: "ich kann immer
            # nur dem Plan zuordnen, den ich gerade offen habe"): vorher las
            # die Frage die SCHLUESSEL der reserve_map, das Dropdown aber nur
            # Werte > 0 - der Plan, ueber den gestritten wurde, stand nicht
            # zur Wahl. Jetzt beide: offene Plaene, die das Item SELBST BAUEN.
            if _p.get("done_manual"):
                continue
            if _tid not in MainWindowHelpers.plan_baut_items(_p):
                continue
            if str(_id) in _gesehen:
                continue
            _gesehen.add(str(_id))
            raus.append((_id, str(_p.get("label")
                                  or _p.get("item_name") or "?")))
        # DER OFFENE PLAN GEHOERT IMMER DAZU - er baut das Item ja gerade
        # (sonst waere der Job hier nie aufgetaucht). Seine reserve_map kann
        # trotzdem leer sein: sie entsteht erst beim Speichern.
        if _pid is not None and str(_pid) not in _gesehen:
            for _p in ((getattr(self, "settings", None) or {})
                       .get("bau_saved_plans") or []):
                if str(_p.get("id")) == str(_pid):
                    raus.append((_p.get("id"),
                                 str(_p.get("label")
                                     or _p.get("item_name") or "?")))
                    break
        raus.sort(key=lambda kv: (str(kv[0]) != str(_pid), str(kv[1]).lower()))
        return raus

    def _job_frage_antworten(self, antworten, fragen=None):
        """Die Antworten des Nutzers festschreiben. {job_id: plan_id|None}.
        `fragen` (emm1861): die Fragen der Shopping list statt die des
        offenen Plans.

        `None` heisst "zu keinem meiner Plaene" - auch das ist eine Antwort
        und wird gemerkt (`store.PLAN_KEINER`), sonst kaeme dieselbe Frage
        bei jedem Aufbau wieder. Die Quelle ist immer `nutzer`: seine
        Entscheidung steht ueber jeder Automatik und wird deshalb auch
        ueber eine bestehende Zuordnung geschrieben.
        """
        from .. import store as _st
        _offen = {int(_f["job_id"]): _f
                  for _f in (list(getattr(self, "_bd_job_offen", None) or [])
                             + list(getattr(self, "_bd_job_prio", None) or [])
                             if fragen is None else fragen)}
        _n = 0
        for _jid, _plan in (antworten or {}).items():
            _f = _offen.get(int(_jid))
            if _f is None:
                continue
            _ziel = _st.PLAN_KEINER if _plan is None else _plan
            _ts1855 = self._zuordnung_ts_nutzer(_jid, _ziel,
                                                _f.get("start_ts"))
            if not _st.job_zuordnung_setzen(int(_jid), _ziel,
                                            _f["type_id"], _f["runs"],
                                            "nutzer", ts=_ts1855):
                _st.job_zuordnung_umhaengen(int(_jid), _ziel, ts=_ts1855)
            _n += 1
        return _n

    def _zuordnung_ts_nutzer(self, jid, plan_id, start=None):
        """(emm1855) `zuordnung_ts` fuer eine Antwort oder Korrektur des
        Nutzers: der START des Jobs, wie ihn EVE meldet - nie der Moment des
        Klicks. Sonst hielt der Plan das laengst verbrauchte Material bis zum
        naechsten Hangar-Stand (bis zu 1 h) fest, und ein anderer Plan
        verlangte es nach. Unbekannt -> None (= jetzt, wie bisher)."""
        for _l in (list((getattr(self, "_bd_active_jobs_alle", None)
                         or {}).values())
                   + [getattr(self, "_bd_delivered_jobs", None) or []]
                   if start is None else []):
            for _j in _l or ():
                if str((_j or {}).get("job_id")) == str(jid):
                    start = MainWindowHelpers._iso_job_ts(_j.get("start_date"))
                    break
            if start is not None:
                break
        seit = next((((_p.get("frozen") or {}).get("ts"))
                     for _p in ((getattr(self, "settings", None) or {}).get(
                         "bau_saved_plans") or [])
                     if str(_p.get("id")) == str(plan_id)), None)
        return zuordnung_ts(start, seit)

    def _erfundene_enden(self, end_tid=None):
        """{type_id} der Endprodukte, deren Kopien der Plan ERFINDET (kein
        "Own T2 BPC") - EINE Stelle (emm1037). Buendel: Eintraege von
        `_multi_bp_je_ende` mit `erfunden`; Einzelplan: `_bd_bp["end"]`.
        Im Zweifel leer - dann bleibt alles beim bisherigen, vorsichtigen
        Deckel (Regel 3)."""
        aus = set()
        _mbe = getattr(self, "_multi_bp_je_ende", None)
        if _mbe is not None:
            try:
                for _t, _d in (_mbe() or {}).items():
                    if (_d or {}).get("erfunden"):
                        aus.add(int(_t))
            except Exception:
                pass
        _end = (getattr(self, "_bd_bp", None) or {}).get("end") or {}
        if end_tid is not None and _end.get("erfunden"):
            try:
                aus.add(int(end_tid))
            except (TypeError, ValueError):
                pass
        return aus

    def _resolve_per_item_runs_cap(self, end_tid=None):
        """{type_id: max Runs je JOB} fuer schedule_build's per_item_runs_cap
        (Nutzer-Befund 19.09.2026, Einherji II: "Der Runplaner denkt ich kann
        17 Stueck mit einem Blueprint bauen ... gibts maximal 10 runs").
        Drei Quellen, je Item die KLEINSTE (Regel 3):
          1. SDE maxProductionLimit (`activity_max_runs`) - der Blueprints-
             Tab rechnet damit schon seine Kopien-Empfehlung;
          2. eigene BPCs aus dem ESI-Cache (kleinste Kopie, ohne BPO);
          3. das Endprodukt aus `_bd_bp["end"]` (Invention: Runs je
             erfundener BPC; eigene BPC: ESI oder "Runs/BPC") - nur wenn
             `runs_known` gesetzt ist, der Platzhalter 1x1 vor dem ersten
             rebuild() zaehlt NICHT."""
        out = {}
        _rec = getattr(self, "_bd_recipes", None)
        _p2b = getattr(_rec, "product_to_bp", None) or {}
        _plan = (getattr(self, "_bd_plan_ref", None) or {}).get("plan") or {}
        _runs = _plan.get("build_runs") or {}
        _amr = getattr(_rec, "activity_max_runs", None) or {}
        for t in _runs:
            _bp = _p2b.get(t)
            if not _bp:
                continue
            try:
                _m = int(_amr.get((_bp[0], _bp[1]), 0) or 0)
            except (TypeError, ValueError):
                _m = 0
            if _m >= 1:
                out[t] = _m
        # ERFUNDENE ENDEN KENNEN DEN REST ALTER KOPIEN NICHT (emm1037, Nutzer
        # 26.11.2026: "Endprodukt aufteilung komisch"). GEMESSEN an seiner
        # planer_diagnose.txt: Retribution 150 Runs in 50 Jobs a 3, Purifier
        # 100 Runs in 100 Jobs a 1 - Stufe 12.8 statt 3.7 Tage. Er hatte 5
        # bzw. 8 ALTE Kopien im Hangar; die kleinste (3 / 1 Run) wurde zum
        # Deckel, obwohl der Plan die Kopien NEU ERFINDET (kein "Own T2 BPC").
        # Wer erfindet, baut aus den erfundenen Kopien - deren Groesse kommt
        # unten aus `_multi_runs_cap_je_ende` bzw. `_bd_bp["end"]`.
        # Ueber die KLASSE gerufen: aa368 uebergibt ein Platzhalter-Objekt,
        # das nur die gelesenen Felder traegt.
        _erf = MainWindowHelpers._erfundene_enden(self, end_tid)
        _cache = getattr(self, "_bd_owned_bp_cache", None)
        if _cache:
            # emm1113: Kopien einer T1-Blaupause, aus der der Plan ERFINDET,
            # sind verplant (wie bei der Stueckzahl, emm535) - sie deckeln
            # den Bau des T1-Bauteils nicht. s. `runs_cap_ohne_t1`.
            _t1_1113 = (getattr(self, "_inv_t1_bps", None)
                        or (lambda: set()))() or set()
            for t, _m in self._bpc_runs_by_tid(_cache, _runs, _p2b).items():
                if t in _erf:
                    continue
                if t != end_tid and (_p2b.get(t) or (None,))[0] in _t1_1113:
                    continue
                out[t] = min(out.get(t, _m), _m)
        # MULTI-BAUPLAN, SCHRITT 4: "Runs/BPC" je ENDPRODUKT. `_bd_bp["end"]`
        # unten kennt nur EIN Endprodukt - im Buendel braucht jedes Ende
        # seine eigene Grenze (eine 10er-Kopie kann keinen 40er-Job fahren).
        _mr = getattr(self, "_multi_runs_cap_je_ende", None)
        if _mr is not None:
            out = _mr(out)
        _end = (getattr(self, "_bd_bp", None) or {}).get("end") or {}
        if end_tid is not None and _end.get("runs_known") and not _end.get("bpo"):
            try:
                _m = int(_end.get("runs", 0) or 0)
            except (TypeError, ValueError):
                _m = 0
            if _m >= 1:
                out[end_tid] = min(out.get(end_tid, _m), _m)
        return out

    def _resolve_per_item_kopien(self, end_tid=None, alle=False):
        """{type_id: [Runs je eigene Kopie]} fuer den Run planner (emm1648).
        Dieselben Ausnahmen wie beim Deckel darueber: Kopien, die der Plan
        erst ERFINDET, und T1-Kopien, die er zum Erfinden VERBRAUCHT, sind
        keine Bau-Kopien."""
        _cache = getattr(self, "_bd_owned_bp_cache", None)
        if not _cache:
            return {}
        _p2b = getattr(getattr(self, "_bd_recipes", None),
                       "product_to_bp", None) or {}
        _plan = (getattr(self, "_bd_plan_ref", None) or {}).get("plan") or {}
        _erf = MainWindowHelpers._erfundene_enden(self, end_tid)
        _t1 = self._inv_t1_bps()
        return {t: l for t, l in self._bpc_kopien_by_tid(
                    _cache, _plan.get("build_runs"), _p2b, alle).items()
                if t not in _erf and (t == end_tid
                                      or (_p2b.get(t) or (None,))[0] not in _t1)}

    def _inv_t1_bps(self):
        """Die T1-Blaupausen, aus denen DIESER Plan Kopien fuers Erfinden
        macht - EINE Quelle (Regel 9) fuer den Runplaner-Deckel und die
        Stufen-Ladung.

        emm535 (Nutzer: "er hat die Kopien mitgezaehlt, die ich gemacht
        habe"): wer sein T1-Original kopiert, um daraus T2 zu erfinden, hat
        die Kopien VERPLANT - sie duerfen nicht zusaetzlich als freie
        Fertigungs-Blaupausen gelten. Gelesen wird `_bd_invention_needs`,
        dieselbe Karte, aus der Invention-Reiter und Science-Block ihre
        T1-Blaupause nehmen (Feld "t1", emm411).

        REGEL 1: ist die Karte leer (Reiter noch nicht gerechnet, eigene
        BPC, kein T2), wird NICHTS gefiltert - dann bleibt es exakt beim
        bisherigen Verhalten, statt einen Besitz zu bestreiten, den wir
        noch gar nicht kennen."""
        out = set()
        for _e in (getattr(self, "_bd_invention_needs", None) or {}).values():
            try:
                _t1 = int((_e or {}).get("t1") or 0)
            except (TypeError, ValueError):
                continue
            if _t1 > 0:
                out.add(_t1)
        return out

    def _resolve_per_item_bp_cap(self):
        """{type_id: Kopien} für schedule_build's per_item_cap - für JEDES
        Item, das der aktuelle Plan baut und von dem eigene Blaupausen im
        gemeinsamen ESI-Cache liegen (Endprodukt läuft separat über
        end_bp=_cap("end"), braucht hier keinen Eintrag). NUR für die
        live offene Bauplan-Sitzung (nie in den Hintergrund-Recompute für
        andere gespeicherte Pläne einspeisen - das wäre wieder dieselbe Art
        von Cross-Dialog-Bug wie beim Nachfüll-Plan-Fix).

        Basis ist der GEMEINSAME Blaupausen-Cache und der AKTUELLE Plan
        (s. _bp_copies_by_tid) - dieselbe Quelle, aus der auch der
        Blueprints-Tab seine "Besitze"-Spalte speist. Die Stufen-Ladung
        (`_bd_stage_bp_esi`) wird darüber gelegt: sie stammt aus demselben
        Cache, kann aber gezielt zurückgenommen werden ("Rückgängig" je
        Stufe), und diese ausdrückliche Nutzer-Entscheidung gewinnt."""
        out = {}
        _cache = getattr(self, "_bd_owned_bp_cache", None)
        if _cache:
            _plan = (getattr(self, "_bd_plan_ref", None) or {}).get("plan") or {}
            _rec = getattr(self, "_bd_recipes", None)
            # `_ign538` sammelt, welche Kopien hinter einem Original liegen
            # bleiben - der Runplaner sagt das im Tooltip (emm538).
            _ign538 = {}
            out.update(self._bp_copies_by_tid(
                _cache, _plan.get("build_runs"),
                getattr(_rec, "product_to_bp", None),
                # getattr: aeltere Testdoubles/Stubs tragen den Helfer nicht
                nur_bpo=(getattr(self, "_inv_t1_bps", None) or (lambda: set()))(),
                ignoriert=_ign538))
            self._bd_bp_kopien_aus = _ign538
        for stage_dict in (getattr(self, "_bd_stage_bp_esi", None) or {}).values():
            out.update(stage_dict)
        # LUECKENHAFTE BLAUPAUSENLISTE (emm1241, Nutzer 03.12.2026: "Build
        # time ist wieder auf 42 Tage gesprungen"). GEMESSEN: ESI lieferte
        # eine Stunde lang 511 statt 1'693 Blaupausen - die 11 Fusion-
        # Thruster-Originale lagen im Hangar-Container, die Liste kannte 0.
        # Der BESTAND (anderer ESI-Abruf) kannte sie. Kennt er mehr
        # ORIGINALE als die Liste (frei + im Job), gilt die Differenz dazu.
        self._bd_bp_aus_bestand = {}
        try:
            _orig1241 = bp_originale_im_bestand(
                getattr(self, "_assets_struct", None))
            if _orig1241:
                _pl1241 = (getattr(self, "_bd_plan_ref", None) or {}).get("plan") or {}
                out, self._bd_bp_aus_bestand = bp_deckel_ergaenzen(
                    out, _pl1241.get("build_runs"),
                    getattr(getattr(self, "_bd_recipes", None),
                            "product_to_bp", None),
                    _cache, getattr(self, "_bd_bp_im_job", None), _orig1241,
                    getattr(self, "_bd_bp_woanders", None))
        except Exception:
            self._bd_bp_aus_bestand = {}
        # MULTI-BAUPLAN, SCHRITT 4b: Kopien JE ENDPRODUKT. Die Stufen-Zahl
        # `end_bp` gilt fuer alle Enden gemeinsam - beim Buendel beschreibt
        # sie mehrere verschiedene Produkte mit EINER Zahl.
        _mc = getattr(self, "_multi_bp_cap_je_ende", None)
        if _mc is not None:
            out = _mc(out)
        return out

    @staticmethod
    def _icon_fetch_size(size):
        """CCPs Bilder-Server akzeptiert nur feste Groessen - die angefragte
        auf die naechstgroessere gueltige runden. EINE Stelle dafuer (die
        Formel stand vorher dreimal im Code: _icon_html, _item_pixmap,
        Prefetch - Regel 9)."""
        try:
            _s = int(size)
        except (TypeError, ValueError):
            _s = 64
        return next((v for v in (32, 64, 128, 256, 512) if v >= _s), 512)

    @staticmethod
    def _pixmap_im_rahmen(pm, groesse):
        """Ein geladenes Item-Bild so verkleinern, dass es GANZ in seinen
        Rahmen passt.

        Sitzung 17 (Nutzer: "die Bilder ... zu nahe rangezoomt fuer dessen
        Rahmen"). `_item_pixmap` liefert die LADEgroesse des Bildservers
        (48 angefragt -> 64 geliefert, 20 -> 32). Ohne Verkleinern zeigte
        das QLabel nur den mittleren Ausschnitt - gemessen: bei 64 in 48
        fehlten 8 px an jedem Rand.
        """
        from PySide6.QtCore import Qt as _Qt
        if pm is None or pm.isNull():
            return pm
        return pm.scaled(int(groesse), int(groesse), _Qt.KeepAspectRatio,
                         _Qt.SmoothTransformation)

    @staticmethod
    def _icon_cache_name(type_id, kind, fetch_size):
        """Dateiname im icon_cache - ebenfalls nur EINMAL definiert."""
        return f"{int(type_id)}_{kind}_{int(fetch_size)}.png"

    @staticmethod
    def _icon_keys_to_fetch(wanted, tried):
        """Welche Icon-Schluessel muss der Hintergrund-Lauf wirklich holen?
        Alles, was gewuenscht und noch nicht VERSUCHT wurde. Schon versuchte
        bleiben draussen, auch wenn sie fehlgeschlagen sind (404 bei
        Blueprint-typeIDs ist normal) - sonst laeuft der Nachtrag endlos:
        holen -> nichts da -> neu aufbauen -> wieder gewuenscht -> holen ...
        Sortiert zurueck, damit der Lauf reproduzierbar ist."""
        return sorted(set(wanted or ()) - set(tried or ()))

    @staticmethod
    def _icon_prefetch_job(keys, cache_dir, fetch_fn, mkdir_fn, write_fn,
                           should_cancel=None):
        """HINTERGRUND-LAUF (kein Qt, keine self-Zugriffe - deshalb pur
        testbar und thread-sicher): holt die Bilder und legt sie als Datei
        im icon_cache ab. BEWUSST kein QPixmap hier - Qt-Bildobjekte duerfen
        nur im GUI-Thread entstehen; der Thread schreibt nur Bytes, das
        Laden passiert danach wieder im GUI-Thread aus dem Disk-Cache.
        Fehler (404 bei Blueprint-typeIDs ist normal) werden je Icon
        uebersprungen, nicht hochgereicht - ein fehlendes Bild darf den
        Rest nicht aufhalten. Gibt (n_geladen, n_fehler) zurueck."""
        _ok = 0
        _err = 0
        _made = False
        for (tid, fetch_size, kind) in keys:
            if should_cancel and should_cancel():
                break
            try:
                data = fetch_fn(tid, size=fetch_size, kind=kind)
                if not data:
                    _err += 1
                    continue
                if not _made:
                    mkdir_fn(cache_dir)
                    _made = True
                write_fn(cache_dir, MainWindowHelpers._icon_cache_name(
                    tid, kind, fetch_size), data)
                _ok += 1
            except Exception:
                _err += 1
        return _ok, _err

    @staticmethod
    def _cart_need_status(need, own):
        """Ampel fuer „habe ich genug?": (Schluessel, Klartext).
          covered  gruen  - Bestand deckt den Bedarf komplett
          partial  gelb   - etwas da, aber nicht genug
          none     rot    - nichts davon da
          unknown  grau   - Bedarf unbekannt (Aufrufer ohne Mengen)
        """
        from ..sprache import t as _txt   # Sitzung 17: Klartext zweisprachig
        if need is None:
            return ("unknown", _txt("need unknown"))
        own = int(own or 0)
        need = int(need)
        if own >= need:
            return ("covered", _txt("covered \u2713"))
        if own > 0:
            return ("partial", _txt("partial \u2013 {n} missing").format(
                n=f"{need - own:,}".replace(",", "'")))
        return ("none", _txt("missing completely \u2013 {n}").format(
            n=f"{need:,}".replace(",", "'")))

    @staticmethod
    def _copy_mode_status(missing, built, need, own):
        """Ampel im KOPIER-MODUS (Einkaufsliste aus dem Bauplan): dort ist
        der PLAN massgeblich, nicht der rohe Bedarf-vs-Besitz-Vergleich.
        NUTZER-VORFALL (Cerberus, Sitzung 7): der Plan sagte "0 zu kaufen"
        (gebaut/aus Bestand gedeckt), die Zeilen schrien trotzdem
        "teilweise - es fehlen 2'811'881" - und der Kopier-Knopf kopierte
        folgerichtig nichts. Angezeigte und kopierte Zahl kamen aus zwei
        Rechnungen (Regel 10).
        Regeln: plan-missing > 0 -> normale Bedarf/Besitz-Ampel (die sagt,
        WIE VIEL fehlt). plan-missing == 0 -> gruen, mit dem GRUND aus dem
        Plan: "wird gebaut" (built > 0) oder "Plan deckt's" (Bestand/
        eingefuegt/laufende Jobs). "own" bleibt der ECHTE Besitz (aa118)
        und steht weiter in der Spalte daneben."""
        if int(missing or 0) > 0:
            # DIE ZAHL AUS DEM PLAN NENNEN, nicht `Bedarf - Besitz` neu
            # rechnen (Nutzer-Screenshot Sitzung 12: Technetium stand mit
            # "Fehlt 78" und "In den Wagen 78" da, waehrend der Status
            # "teilweise - es fehlen 20" sagte).
            #
            # `_cart_need_status` kennt den Plan nicht: sie sieht nur Bedarf
            # und Besitz. Der Plan weiss dagegen, was reserviert, gebaut
            # oder aus anderem Bestand gedeckt ist - deshalb weichen die
            # Zahlen ab. Zwei Zahlen fuer dieselbe Zeile sind schlimmer als
            # eine unbequeme: der Nutzer weiss sonst nicht, welcher er
            # folgen soll. Genau davor warnt der Kommentar oben schon -
            # diese Stelle war das letzte Schlupfloch.
            from ..sprache import t as _txt   # Sitzung 17
            _fehlt_txt = f"{int(missing):,}".replace(",", "'")
            if int(own or 0) <= 0:
                # GAR NICHTS DA -> ROT. "teilweise" waere gelogen und
                # verharmlost: hier liegt kein einziges Stueck.
                return ("none", _txt("missing completely \u2013 {n}").format(n=_fehlt_txt))
            return ("partial", _txt("partial \u2013 {n} missing").format(n=_fehlt_txt))
        from ..sprache import t as _txt   # Sitzung 17
        if int(built or 0) > 0:
            return ("covered", _txt("covered \u2713 \u2013 being built"))
        return ("covered", _txt("covered \u2713 \u2013 the plan covers it "
                                "(stock/jobs)"))

    @staticmethod
    def belegte_runs_seit(zuordnung, stock_seen_ts, seit_ts=None, ohne=()):
        """{type_id: Runs} aus der Job-Zuordnung eines Plans - NUR Eintraege,
        die ESI im Bestand schon gesehen hat.

        RESERVIERUNG OHNE HAND-HAKEN (Nutzer 26.09.2026: "machen okey, aber
        Handhaken als optischen Marker will ich behalten, weil ESI einfach
        sehr langsam ist"). Bisher gab NUR der Hand-Haken die Zutaten einer
        Zeile frei (`_reserve_map_mitlaufend`). Seit Stufe B/C steht in
        `job_zuordnung`, welche GELIEFERTEN Jobs diesem Plan gehoeren
        (Klick, eindeutig, Nutzer-Antwort) - ihre Zutaten sind im Spiel
        laengst verbraucht, der Plan hielt sie trotzdem fest, bis jemand
        hakte. Der Haken bleibt (Marker und Sofort-Freigabe), der Beleg
        kommt dazu.

        DIESELBE ESI-VERZUGS-SPERRE wie beim Haken: ein Eintrag zaehlt erst,
        wenn der Bestand von NACH der Zuordnung stammt (`ts` <=
        `stock_seen_ts`). Ohne Bestandszeit zaehlt nichts (Regel 3: lieber
        zu viel reserviert als zu wenig). Rein und ohne Fenster pruefbar;
        `zuordnung` ist {job_id: {type_id, runs, ts, ...}} wie
        `store.job_zuordnung_fuer_plan`.
        """
        if not zuordnung or stock_seen_ts is None:
            return {}
        try:
            _grenze = float(stock_seen_ts)
        except (TypeError, ValueError):
            return {}
        # (emm1346, Befund der unabhaengigen Gegenpruefung) NUR SEIT DEM
        # EINFRIEREN (`seit_ts`): die Zuordnungen eines Plans bleiben in
        # der Tabelle, auch nach "Done". Wird er fuer einen ZWEITEN BAU neu
        # eingefroren, galten die Jobs des ersten sofort wieder als Beleg -
        # ausgefuehrt belegt: 1000 von 1000 Zutaten frei, ohne dass ein Run
        # gebaut war. Der Run planner filtert laengst so ("ein Job aus
        # einem FRUEHEREN Durchlauf ist kein Fortschritt dieses
        # Durchlaufs"); die Reservierung tat es nicht (Regel 9).
        try:
            _seit1346 = None if seit_ts is None else float(seit_ts)
        except (TypeError, ValueError):
            _seit1346 = None
        aus = {}
        for _jid1647, _e in (zuordnung or {}).items():
            try:
                _t = int(_e.get("type_id"))
                _r = int(_e.get("runs") or 0)
                _ts = float(_e.get("ts") or 0.0)
                # (emm1647) `ohne` = Jobs, die schon im eingefrorenen Bestand
                # stecken (`jobs_drin_von`) - kein Fortschritt des Plans.
                if ohne and int(_jid1647) in ohne:
                    continue
            except (TypeError, ValueError, AttributeError):
                continue
            if _r <= 0 or _ts > _grenze:
                continue
            if _seit1346 is not None and _ts < _seit1346:
                continue
            aus[_t] = aus.get(_t, 0) + _r
        return aus

    @staticmethod
    def _reserve_map_mitlaufend(plan, reserve_map, checked_ts, assignments,
                                stock_seen_ts, belegt=None, haken_runs=None):
        """Reservierung, die dem Baufortschritt FOLGT statt beim Speichern
        stehenzubleiben.

        NUTZER-FALL (Sitzung 10): "ich arbeite die Runs nach und nach ab, und
        dabei fallen staendig neue Zwischenprodukte von verschiedenen
        Bauplaenen in den Hangar". Die alte Reservierung war eine
        Momentaufnahme vom Speichern und wurde NIE kleiner - ein halb
        abgearbeiteter Plan sperrte weiter seine laengst verbrauchten
        Zutaten. Legte ein anderer Plan frische nach, sah ein dritter sie
        als belegt.

        REGEL: ein abgehakter Run bucht die ZUTATEN dieses Items ab (sie sind
        verbraucht) - das ERZEUGNIS bleibt reserviert (es liegt jetzt im
        Hangar und gehoert diesem Plan). Der Anspruch wandert also mit dem
        Material die Stufen hoch.

        ANTEILIG, NICHT ALLES-ODER-NICHTS: jede Zuteilung traegt ihre eigene
        Run-Zahl, deshalb wird `erledigte Runs / geplante Runs` je Item
        gerechnet. Zwei Charaktere am selben Item, einer fertig -> die Haelfte
        der Zutaten faellt raus.

        ESI-VERZUG (Nutzer: "so schnell gehts nicht, die ESI aktualisiert nur
        alle Stunde"): ein Haken wird ERST beruecksichtigt, wenn der
        Bestand von NACH dem Haken stammt (`stock_seen_ts`). Sonst gaebe der
        Plan seine Zutaten frei, waehrend ESI sie noch als vorhanden meldet -
        und niemand beansprucht sie mehr. IM ZWEIFEL LIEBER ZU VIEL
        RESERVIEREN: zu viel heisst, ein anderer Plan wartet eine Stunde
        laenger; zu wenig heisst, dem Nutzer fehlt mitten im Bau Material.

        BELEGTE RUNS (26.09.2026, `belegt` = {type_id: Runs} aus
        `belegte_runs_seit`): zaehlen wie ein Haken - je Item das MAXIMUM
        aus Haken und Beleg, nie die Summe (derselbe Run kann in beiden
        stehen), gedeckelt auf die geplanten Runs.

        DER HAND-HAKEN GIBT HIER NICHTS MEHR FREI (emm750, Nutzer
        29.10.2026, woertlich): "der Handhacken von mir gesetzt sollte
        keine Reservierten Materialien frei geben, weil eben verklicke
        ich mich, wird material freigegeben und andere Pläne nutzen es
        dann, das wäre falsch". Freigegeben wird nur noch, was ESI
        wirklich belegt (`belegt`). Die beiden Haken-Zweige - der ueber
        `checked_ts`/`assignments` und der ueber `haken_runs` - sind
        damit still; `checked_ts` dient nur noch der ESI-Verzugs-Sperre
        des Belegs und der Meldung, welche Haken ignoriert wurden.

        WARUM DAS DIE ANDERE RICHTUNG IST ALS emm747/748/749: dort
        versteckte ein unbelegter Haken BEDARF, hier gibt er ANSPRUCH
        frei. Dort war Kappen die sichere Richtung, hier ist es
        Nicht-Freigeben. Der Preis steht in emm638 (ein Plan haelt
        Material fest, das er laengst verbraucht hat, und ein anderer
        bekommt Kaufvorschlaege dafuer) - GEMESSEN an seinen Plaenen am
        29.10.2026 betrifft das 16 Materialien, die groessten Helium
        Isotopes 52'531, Liquid Ozone 40'872, Heavy Water 19'912. Diesen
        Preis hat der Nutzer bewusst gewaehlt: ein Verklicker darf kein
        Material an andere Plaene verschenken.

        Gibt eine NEUE Karte zurueck, die Eingaben bleiben unangetastet.
        """
        out = {int(t): int(q) for t, q in (reserve_map or {}).items()}
        _br_plan = (plan or {}).get("build_runs") or {}
        if (not checked_ts and not belegt) or (not assignments and not _br_plan):
            return out
        # Geplante Runs je Item aus den Zuteilungen. ERLEDIGT kommt seit
        # emm750 NUR noch aus `belegt` - der Haken zaehlt hier nicht mehr.
        geplant, erledigt = {}, {}
        # DER NENNER KOMMT AUS DEM SCHNAPPSCHUSS (emm790, Audit 31.10.2026,
        # KRITISCH "Nenner-Drift", per Nachstellung belegt): die unten
        # freigegebenen Mengen stammen aus `build_mats` DES SCHNAPPSCHUSSES -
        # Zaehler und Nenner muessen also aus DERSELBEN Wahrheit kommen
        # (dieselbe Lehre wie emm523 fuer die reserve_map). Vorher kam
        # `geplant` zuerst aus den AKTUELLEN assignments: wer den Plan nach
        # dem Einfrieren neu speicherte (30 statt 50 Runs) und 30 baute,
        # bekam anteil = 30/30 = 1.0 - die Freigabe gab 5'000/5'000
        # Tritanium frei, verbraucht waren nur 3'000; die 2'000, die der
        # Schnappschuss noch braucht, sah jeder andere Plan als frei.
        # Die assignments bleiben NUR Rueckfall fuer Items, die der
        # Schnappschuss nicht kennt (alte Plaene ohne build_runs; Befund
        # 28.09.2026: 17 Plaene ganz ohne tid in den Zuteilungen).
        _aus_snap = set()
        for _t_b, _r_b in _br_plan.items():
            try:
                _t_b, _r_b = int(_t_b), int(_r_b or 0)
            except (TypeError, ValueError):
                continue
            if _r_b > 0:
                geplant[_t_b] = _r_b
                _aus_snap.add(_t_b)
        for a in (assignments or []):
            _tid = a.get("tid", a.get("type_id"))
            if _tid is None:
                continue
            _tid = int(_tid)
            _runs = int(a.get("runs", 0) or 0)
            if _runs <= 0 or _tid in _aus_snap:
                continue
            geplant[_tid] = geplant.get(_tid, 0) + _runs
        # HIER STAND DER ZWEITE HAKEN-ZWEIG (emm-Eintrag 28.09.2026, "HAND-
        # HAKEN ALTER PLAENE"): `haken_runs` (= `checked_runplan_runs`)
        # buchte die Zutaten ab, sobald der Bestand juenger war als der
        # juengste Haken des Items. ENTFERNT mit emm750 - zusammen mit dem
        # Haken-Teil des assignments-Zweigs oben. Beide Parameter
        # (`checked_ts`, `haken_runs`) bleiben in der Signatur, damit die
        # Aufrufer unveraendert bleiben; `checked_ts` traegt weiterhin den
        # fruehen Ausstieg oben. KEIN TOTER RECHENBLOCK als Leiche: wer
        # die Freigabe wieder will, baut sie neu - und fragt vorher den
        # Nutzer, dessen Ansage woertlich in der Beschreibung steht.
        for _tid, _n in (belegt or {}).items():
            try:
                _tid = int(_tid)
                _n = int(_n or 0)
            except (TypeError, ValueError):
                continue
            if _n <= 0 or _tid not in geplant:
                continue
            # MAXIMUM, nicht Summe - und nie mehr als geplant.
            erledigt[_tid] = min(geplant[_tid], max(erledigt.get(_tid, 0), _n))
        if not erledigt:
            return out
        _mats = (plan or {}).get("build_mats") or {}
        # (emm1186) RECHNET DER PLAN JE JOB, bleibt reserviert, was die
        # RESTLICHEN Runs brauchen (`menge_fuer_runs`: ein Job + Reserve) -
        # freigegeben wird nur der Rest der Plan-Menge. Der Anteil gaebe
        # die Reserve mit frei, die der Rest in mehreren Jobs noch braucht.
        from ..industry import menge_fuer_runs as _mfr1186
        _regel1186 = (plan or {}).get("mengen_regel")
        for _tid, _fertig in erledigt.items():
            _ges = geplant.get(_tid, 0)
            if _ges <= 0:
                continue
            _anteil = min(1.0, float(_fertig) / float(_ges))
            for _m, _q in (_mats.get(_tid) or []):
                _m = int(_m)
                if _m not in out:
                    continue
                if _regel1186:
                    _rest1186 = max(0, int(_ges) - int(_fertig))
                    _bleibt1186 = (_mfr1186(_regel1186, _tid, _m, _rest1186)
                                   if _rest1186 > 0 else 0)
                    if _bleibt1186 is not None:
                        _weg = max(0, int(_q) - int(_bleibt1186))
                        out[_m] = max(0, out[_m] - _weg)
                        if out[_m] == 0:
                            out.pop(_m, None)
                        continue
                # AUFRUNDEN (emm793, Audit 31.10.2026): int() liess den
                # Anspruch je Material bis zu 1 Stueck GROESSER als die
                # physisch verbliebene Eigenmenge - zusammen mit dem
                # Eigenschutz in bestand_nach_reservierungen sah dann
                # eigener+fremder Anspruch mehr Bestand, als da ist, und
                # NIEMAND kaufte das fehlende Stueck (gemessen: 29'600
                # Bestand, 29'601 Anspruch, 1 Tritanium fehlte am Ende).
                # Mit ceil liegt der Rundungsrest auf der EIGENEN Liste
                # dieses Plans - der kauft ihn beim naechsten Rechnen nach.
                import math as _m793
                _weg = int(_m793.ceil(float(_q) * _anteil - 1e-9))
                out[_m] = max(0, out[_m] - _weg)
                if out[_m] == 0:
                    out.pop(_m, None)
        return out

    @staticmethod
    def plan_rang(settings):
        """BAU-PRIORITAET = Reihenfolge der Karten in "My build plans"
        (Nutzer-Entscheid 28.09.2026: "vielleicht koennen wir eine Art
        Zuordnung machen, welchen Plan man als erstes baut, als 2tes usw. ...
        und dementsprechend sind die Mats immer klar" -> "Kartenreihenfolge").

        {str(plan_id): Rang 1..n} fuer die OFFENEN Plaene (nicht
        abgeschlossen, kein Buendel-Mitglied). Die Folge ist die eigene
        (Arrange, `bau_plan_reihenfolge`); Plaene, die dort noch fehlen,
        haengen in Speicher-Reihenfolge hinten an. Rang 1 bekommt Bestand und strittige
        Jobs zuerst. Rein und ohne Fenster pruefbar."""
        s = settings or {}
        plaene = list(s.get("bau_saved_plans") or [])
        _mitgl = MainWindowHelpers.buendel_mitglieder(s)
        # NUR DEINE EIGENE FOLGE (Nutzer 28.09.2026, "ja alles bauen"): die
        # Sortierung nach Fortschritt aenderte die Prioritaet von selbst -
        # Material wanderte zwischen Plaenen, ohne dass er etwas tat. Jetzt
        # zaehlt die zuletzt von Hand angeordnete Folge, auch wenn die
        # Karten gerade nach Fortschritt angezeigt werden (die "#n" auf der
        # Karte sagt dann, was gilt).
        folge = MainWindowHelpers.plan_folge(s)
        _pos = {str(p): i for i, p in enumerate(folge)}
        offen = [p for p in plaene
                 if p.get("id") is not None and not p.get("done_manual")
                 and str(p.get("id")) not in _mitgl]
        offen.sort(key=lambda p: (_pos.get(str(p.get("id")), 10 ** 6),
                                  plaene.index(p)))
        return {str(p.get("id")): i + 1 for i, p in enumerate(offen)}

    @staticmethod
    def plan_folge(settings):
        """Die eigene Karten-Folge VOLLSTAENDIG: jeder gespeicherte Plan hat
        einen Platz.

        NEUE PLAENE UEBER DIE FERTIGEN (Nutzer 29.09.2026: "neu erstellte
        Bauplaene sollten nicht ganz unten gelistet werden ... sondern ueber
        den bereits fertigen, in meinem Fall auf Position 3, weil Pos. 1 und
        2 schon angefangen und von mir fixiert wurden"). Vorher bekam ein
        Plan, der noch nicht in `bau_plan_reihenfolge` stand, den Platz
        10**6 - ganz unten, unter allen abgeschlossenen, mit Rang #6.
        Jetzt: fehlende OFFENE Plaene (in Speicher-Reihenfolge) direkt VOR
        den ersten abgeschlossenen, fehlende abgeschlossene ans Ende. Die
        Plaene, die er selbst angeordnet hat, bleiben wo sie sind.
        Rein; aendert die Einstellungen nicht."""
        s = settings or {}
        plaene = [p for p in (s.get("bau_saved_plans") or []) if p.get("id") is not None]
        ids = [str(p.get("id")) for p in plaene]
        _da = set(ids)
        folge = []
        for x in (s.get("bau_plan_reihenfolge") or []):
            if str(x) in _da and str(x) not in folge:
                folge.append(str(x))
        _drin = set(folge)
        fertig = {str(p.get("id")) for p in plaene if p.get("done_manual")}
        fehlt = [i for i in ids if i not in _drin]
        if not fehlt:
            return folge
        neu_offen = [i for i in fehlt if i not in fertig]
        neu_fertig = [i for i in fehlt if i in fertig]
        k = next((n for n, x in enumerate(folge) if x in fertig), len(folge))
        return folge[:k] + neu_offen + folge[k:] + neu_fertig

    @staticmethod
    def buendel_mitglieder(settings):
        """ids der Einzelplaene, die in einem NICHT abgeschlossenen
        Multi-Bauplan stecken (dessen `quellen`).

        NUTZER 26.09.2026: "Flycatcher, Stork und Ametat II sollten gar
        nicht mehr als Einzelplaene gelten, die sind aktuell in einem
        Multiplan verflochten - die sollen NUR noch da existieren, nicht
        doppelt oder sonstwo als einzelner." Vorher galt jeder der drei
        weiter als eigener, offener Plan: seine reserve_map machte Titanium
        Carbide STRITTIG, die 143 gelieferten TC-Runs durfte die Einkaufs-
        liste darum keinem Plan zuschreiben, und der Bauplan verlangte 66
        statt 0 Silicon-Diborite-Runs (zuordnung_bericht 25.09.2026).

        ABGELEITET wie `_multi_gehoert_zu` in mw_multi_bauplan: die Quelle
        ist das Buendel, kein Merker am Einzelplan. Ein abgeschlossenes
        Buendel gibt seine Mitglieder wieder frei - sie sind dann ohnehin
        selbst abgeschlossen oder wieder eigenstaendig.

        Rein und ohne Fenster pruefbar. Rueckgabe: set von str(plan_id).
        """
        raus = set()
        for p in ((settings or {}).get("bau_saved_plans") or []):
            try:
                if int(p.get("type_id", 0) or 0) != -1:   # industry.BUENDEL_ID (kein Import: Zirkel)
                    continue
            except (TypeError, ValueError):
                continue
            if p.get("done_manual"):
                continue
            for qid in (p.get("quellen") or []):
                raus.add(str(qid))
        return raus

    @staticmethod
    def buendel_mitglieder_unreserviert(settings):
        """ids der Einzelplaene in einem offenen Buendel OHNE Schloss
        (emm795, Audit 31.10.2026, M6): die Reservierungs-Leser nahmen
        JEDES Buendel-Mitglied aus ("reserviert nicht noch einmal neben
        dem Buendel") - traegt aber das Buendel KEIN Schloss und das
        Mitglied noch seines, reservierte am Ende NIEMAND (nachgestellt,
        repro2.py: Anspruch = {}), obwohl auf der Mitglieds-Karte ein
        Schloss sichtbar war. Diese Mitglieder zaehlen jetzt selbst;
        sobald das Buendel reserviert, gilt wieder nur das Buendel
        (kein Doppelanspruch). Rein, Rueckgabe: set von str(plan_id)."""
        raus = set()
        for p in ((settings or {}).get("bau_saved_plans") or []):
            try:
                if int(p.get("type_id", 0) or 0) != -1:
                    continue
            except (TypeError, ValueError):
                continue
            if p.get("done_manual") or p.get("reserve"):
                continue
            for qid in (p.get("quellen") or []):
                raus.add(str(qid))
        return raus

    @staticmethod
    def _eigene_quellen(settings, plan_id):
        """{str(id)} der Einzelplaene, aus denen DIESES Buendel besteht
        (emm1647). Ihr Schloss haelt genau das Material, das das Buendel
        selbst braucht: traegt das Buendel kein eigenes Schloss, zaehlen die
        Mitglieder selbst (emm795) - und nahmen dem Buendel sein eigenes
        Material weg (nachgestellt: 50 zu viel gekauft)."""
        if plan_id is None:
            return set()
        for p in ((settings or {}).get("bau_saved_plans") or []):
            if str(p.get("id")) == str(plan_id):
                return {str(q) for q in (p.get("quellen") or [])}
        return set()

    @staticmethod
    def _fremde_reservierungen(settings, exclude_plan_id):
        """{Plan-Name: reserve_map} aller ANDEREN Plaene mit aktivem Schloss.

        `_reserved_by_other_plans` summiert ueber alle Plaene - fuer die
        Job-Zuordnung braucht es die Karten EINZELN, sonst laesst sich kein
        Name nennen.
        """
        raus = {}
        _mitgl = MainWindowHelpers.buendel_mitglieder(settings)
        _mitgl_frei = MainWindowHelpers.buendel_mitglieder_unreserviert(settings)
        _meine1647 = MainWindowHelpers._eigene_quellen(settings,
                                                       exclude_plan_id)
        for p in (settings.get("bau_saved_plans") or []):
            if not p.get("reserve") or str(p.get("id")) in _meine1647:
                continue
            # Buendel-Mitglied: sein Anspruch lebt im Buendel, nicht doppelt
            # - AUSSER das Buendel traegt kein Schloss (emm795), dann
            # zaehlt das Mitglieds-Schloss selbst.
            if str(p.get("id")) in _mitgl and str(p.get("id")) not in _mitgl_frei:
                continue
            try:
                if exclude_plan_id is not None and int(p.get("id") or 0) == int(exclude_plan_id):
                    continue
            except (TypeError, ValueError):
                pass
            rm = p.get("reserve_map") or {}
            if rm:
                raus[str(p.get("label") or p.get("item_name") or "?")] = {
                    int(k): int(v) for k, v in rm.items()}
        return raus

    @staticmethod
    def inv_andere_plaene_items(settings, pid):
        """Items, die ein ANDERER offener Plan baut, der bei Invention-Jobs
        VOR diesem Plan dran ist - erfindet er dasselbe, ist die Blaupause
        fuer DIESEN Plan umstritten (kein Job zaehlt, Bedarf bleibt voll).

        RANGFOLGE (emm1558, Nutzer 23.12.2026 "Ja, alle fuenf" auf: zwei
        Plaene, dieselbe Blaupause -> der Plan weiter oben in "My
        Buildplans" bekommt die Jobs): ein Plan, der HINTER diesem steht
        (`plan_rang`, dieselbe Folge wie bei Bestand und strittigen
        Bau-Jobs), macht nichts mehr strittig - der obere zaehlt die Jobs.
        Der untere bleibt BEWUSST beim vollen Bedarf: ihm den "Rest" zu
        geben, koennte ihn zu wenig kaufen lassen, wenn der obere Pech hat
        und mehr Versuche braucht als geplant (Regel 3). Die Summe beider
        Plaene deckt damit immer mindestens den echten Bedarf.
        Ohne eigenen Rang (ungespeichert, Buendel-Mitglied): wie bisher
        macht jeder andere offene Plan strittig."""
        s = settings or {}
        rang = MainWindowHelpers.plan_rang(s)
        mein = rang.get(str(pid))
        mitgl = MainWindowHelpers.buendel_mitglieder(s)
        aus = set()
        for p in (s.get("bau_saved_plans") or []):
            if (p.get("done_manual") or str(p.get("id")) == str(pid)
                    or str(p.get("id")) in mitgl):
                continue
            sein = rang.get(str(p.get("id")))
            if mein is not None and (sein is None or sein > mein):
                continue
            aus |= MainWindowHelpers.plan_baut_items(p)
        return aus

    @staticmethod
    def plan_baut_items(p, reserve_rueckfall=True):
        """type_ids, die dieser gespeicherte Plan SELBST BAUT (emm427).

        Nutzer 05.10.2026 (Linsen, Tungsten Carbide): "hier soll ich wieder
        irgendetwas zuordnen" - gefragt wurde, weil MulitPlan Caldari das
        Item in seiner reserve_map hatte. Die reserve_map ist aber der
        MATERIAL-Anspruch (Kauf, Bestand, Selbstgebautes) - ein Plan, der ein
        Item nur verbraucht, startet nie einen Job dafuer. Die Frage "wer
        koennte diesen Job gebaut haben" beantworten die BAU-Runs des
        Schnappschusses. Ohne Schnappschuss (gespeichert, nie eingefroren)
        bleibt der Rueckfall auf die reserve_map: lieber eine Frage zu viel
        (Regel 3).
        """
        _snap = ((p or {}).get("frozen") or {}).get("plan_snapshot")
        _br = _snap.get("build_runs") if isinstance(_snap, dict) else None
        raus = set()
        if isinstance(_br, dict):
            for k, v in _br.items():
                try:
                    if int(v or 0) > 0:
                        raus.add(int(k))
                except (TypeError, ValueError):
                    continue
            return raus
        # ZWEITER RUECKFALL (emm799, Audit 31.10.2026, G3): die beim
        # Speichern abgelegten Zuteilungen tragen seit 28.09.2026 eine
        # tid - sie nennen GENAU die Items, die der Plan baut. Der alte
        # Rueckfall auf die reserve_map-SCHLUESSEL erklaerte auch reine
        # KAUF-Posten (Tritanium!) zu "baut es selbst": fremde Jobs auf
        # solchen Items wurden dauerhaft umstritten, ihr Fortschritt
        # verschwand aus delivered_sicher, die Einkaufsliste wuchs, und
        # der Frage-Dialog fragte ohne Ende.
        _ass = (p or {}).get("assignments") or []
        for _a in _ass:
            try:
                _t = int(_a.get("tid"))
                if int(_a.get("runs", 0) or 0) > 0:
                    raus.add(_t)
            except (TypeError, ValueError, AttributeError):
                continue
        if raus:
            return raus
        if not reserve_rueckfall:
            # (emm1377) Wer nur wissen will, WAS GEBAUT WIRD (Filter in My
            # blueprints), darf den Material-Anspruch nicht mitlesen: die
            # reserve_map nennt auch reine Kauf-Posten.
            return raus
        for k in ((p or {}).get("reserve_map") or {}):
            try:
                raus.add(int(k))
            except (TypeError, ValueError):
                continue
        return raus

    @staticmethod
    def _umstrittene_items(settings, exclude_plan_id):
        """type_ids, die mindestens ein ANDERER gespeicherter Plan beansprucht.

        SEIT emm427 heisst "beansprucht": der Plan BAUT das Item selbst
        (`plan_baut_items`, Bau-Runs des Schnappschusses); die reserve_map
        nur noch als Rueckfall ohne Schnappschuss. Alter Text:
        Gelesen wird `reserve_map` - die schreibt jeder Plan beim Speichern,
        UNABHAENGIG vom Schloss. Das ist hier die richtige Quelle: die Frage
        lautet nicht "wer hat reserviert", sondern "wer koennte denselben
        Job gebaut haben". Ein Plan ohne Schloss baut genauso.

        Unterschied zu `_fremde_reservierungen` (die nur Plaene MIT Schloss
        nennt): dort geht es um den Materialpool, hier um die Zuordnung
        eines Jobs.

        ABGESCHLOSSENE PLAENE ZAEHLEN NICHT MEHR (Nutzer 25.09.2026: "die
        Frage war relativ unnoetig, es ist der einzige nicht abgeschlossene
        Bauplan den ich habe"). Die Frage lautet "wer koennte den Job gebaut
        haben" - wer seinen Plan auf FERTIG gestellt hat, baut dafuer nichts
        mehr. Seine `reserve_map` bleibt trotzdem stehen (das Schloss geht
        beim Abschliessen nur auf), und genau daran haengt sonst jedes
        Zwischenprodukt fuer immer im Streit fest: der laufende Plan
        verliert seinen Fortschritt, und gefragt wird ueber Plaene, die
        niemand mehr baut.
        """
        raus = set()
        _mitgl = MainWindowHelpers.buendel_mitglieder(settings)
        for p in ((settings or {}).get("bau_saved_plans") or []):
            if p.get("done_manual"):
                continue
            # BUENDEL-MITGLIEDER ZAEHLEN NICHT (Nutzer 26.09.2026): wer in
            # einem Multiplan steckt, baut nicht noch einmal fuer sich.
            if str(p.get("id")) in _mitgl:
                continue
            try:
                if exclude_plan_id is not None and \
                        int(p.get("id") or 0) == int(exclude_plan_id):
                    continue
            except (TypeError, ValueError):
                pass
            # emm427: nur wer das Item SELBST BAUT, kann den Job gebaut haben.
            raus |= MainWindowHelpers.plan_baut_items(p)
        return raus

    @staticmethod
    def _umstrittene_seit(settings, exclude_plan_id):
        """{type_id: fruehester Einfrier-Zeitpunkt eines ANDEREN Plans, der
        das Item beansprucht}.

        ZEIT ENTSCHEIDET (Nutzer 26.09.2026: "wie koennte man so etwas
        zusaetzlich verhindern im Falle von Einzelplaenen?" - "ja macht
        Sinn"). Ein Plan, der erst NACH dem Start eines Jobs eingefroren
        wurde, kann diesen Job nicht gebaut haben - er existierte in dieser
        Form noch nicht. Bleibt fuer den Job kein anderer Plan uebrig, ist
        er eindeutig, ohne Frage.

        Dieselbe Auswahl wie `_umstrittene_items` (offen, kein Buendel-
        Mitglied, nicht der eigene Plan). Ein Plan OHNE Einfrier-Zeitpunkt
        zaehlt als "schon immer" (0.0) - ohne Beleg gilt der Streit
        (Regel 3). Rein und ohne Fenster pruefbar; s. `job_umstritten`.
        """
        raus = {}
        _mitgl = MainWindowHelpers.buendel_mitglieder(settings)
        for p in ((settings or {}).get("bau_saved_plans") or []):
            if p.get("done_manual"):
                continue
            if str(p.get("id")) in _mitgl:
                continue
            try:
                if exclude_plan_id is not None and \
                        int(p.get("id") or 0) == int(exclude_plan_id):
                    continue
            except (TypeError, ValueError):
                pass
            try:
                _ts = float((p.get("frozen") or {}).get("ts") or 0.0)
            except (TypeError, ValueError):
                _ts = 0.0
            for _t in MainWindowHelpers.plan_baut_items(p):   # emm427
                raus[_t] = min(raus.get(_t, _ts), _ts)
        return raus

    @staticmethod
    def _plan_mit_anspruch(type_id, fremde_reservierungen):
        """Welcher ANDERE Plan beansprucht dieses Item ebenfalls?

        Unterschied zu `_job_gehoert_anderem_plan`: hier wird der EIGENE
        Anspruch NICHT geprueft. Gerade der Fall "beide Plaene bauen dasselbe
        Zwischenprodukt" soll den Hinweis ausloesen - dort laesst sich der
        laufende Job naemlich gar nicht zuordnen, und der Lauf-Punkt bleibt
        stehen (Regel 3). Statt eine Zuordnung vorzutaeuschen, sagt das
        Werkzeug die Unsicherheit.

        Rueckgabe: Name des anderen Plans, oder None.
        """
        tid = int(type_id)
        for name, karte in (fremde_reservierungen or {}).items():
            if int((karte or {}).get(tid, 0) or 0) > 0:
                return name
        return None

    @staticmethod
    def _job_gehoert_anderem_plan(type_id, fremde_reservierungen, eigene=None):
        """Gehoert ein laufender ESI-Job wahrscheinlich einem ANDEREN Plan?

        NUTZER-BEFUND (Sitzung 16): im Ametat-Plan stand "Phenolic Composites"
        mit dem Lauf-Punkt, obwohl der Job zum Viator-Plan gehoerte. Sein
        Hinweis war der Schluessel: "es muesste doch erkennen, dass der andere
        Bauplan die Materialien reserviert hat."

        WARUM DAS GEHT: ESI sagt NICHT, zu welchem Bauplan ein Job gehoert -
        Baupläne sind unser Begriff, nicht der des Spiels. Reservierungen sind
        das EINZIGE plan-zugeordnete Signal, und `_plan_reserve_map` traegt
        seit Sitzung 15 auch die SELBST GEBAUTEN Zwischenprodukte. Damit
        laesst sich schliessen: reserviert genau ein anderer Plan dieses
        Item, gehoert der Job dorthin.

        WAS ES NICHT IST: ein Beweis. Reservieren beide Plaene dasselbe Item -
        oder keiner -, gibt es keine Aussage, und die Funktion sagt None.
        Dann bleibt es beim bisherigen Verhalten.

        RICHTUNG DER UNSICHERHEIT (Regel 3): im Zweifel NICHTS behaupten.
        Ein Lauf-Punkt zu viel ist harmlos; einer zu wenig liesse den Nutzer
        einen Job doppelt starten.

        Rueckgabe: Name des fremden Plans, oder None.
        """
        tid = int(type_id)
        if int((eigene or {}).get(tid, 0) or 0) > 0:
            return None              # der eigene Plan beansprucht es auch
        for name, karte in (fremde_reservierungen or {}).items():
            if int((karte or {}).get(tid, 0) or 0) > 0:
                return name
        return None

    @staticmethod
    def _plan_reserve_map(plan):
        """Was ein Plan aus dem GETEILTEN Materialpool beansprucht: Einkauf
        (wird beschafft, eingelagert und dann verbraucht) + Bestandsdeckung
        + Invention-Material + WAS ER SELBST BAUT (`build_made`).

        DAS SELBSTGEBAUTE MUSS MIT (Nutzer-Ansage Sitzung 10): "wenn wir ein
        Produkt bauen, darf das nicht fuer einen anderen Bauplan als Bestand
        gewertet werden". Genau das passierte - Plan 1 baute aus eigenen
        Intermediates ein Composite, das Composite lag danach im Hangar, und
        weil nur `buy`/`stock_used` reserviert waren, sah Plan 2 es als freies
        Material und verbaute es. Plan 1 stand am Ende ohne da.

        WARUM DAS NICHT DOPPELT SPERRT (das war die alte Begruendung fuers
        Weglassen): ein Gegenstand existiert immer nur in EINER Form. Solange
        die Intermediates da sind, gibt es das Composite noch nicht - die
        Reservierung darauf zeigt ins Leere und nimmt niemandem etwas weg.
        Sind sie verbaut, zeigt umgekehrt die Reservierung auf die
        Intermediates ins Leere. Beansprucht wird also zu jedem Zeitpunkt nur,
        was tatsaechlich im Hangar liegt. Der EIGENE Plan wird bei der
        Pool-Rechnung ohnehin ausgenommen, er hungert sich nicht selbst aus.

        `build_runs` waere hier FALSCH - das sind Runs, keine Stueckzahlen.
        `build_made` traegt die Einheiten (inkl. Reaktions-Ueberschuss, der
        ebenfalls dem erzeugenden Plan gehoert).
        """
        out = {}
        for key in ("buy", "stock_used", "inv_buy", "inv_stock_used",
                    "build_made"):
            for t, q in ((plan or {}).get(key) or {}).items():
                if q and q > 0:
                    out[int(t)] = out.get(int(t), 0) + int(q)
        return out

    @staticmethod
    def _plan_snapshot_pack(plan):
        """Plan-dict JSON-fest machen (fuer das Einfrieren des PLANS, nicht
        nur der Preise). Sets werden zu SORTIERTEN Listen (deterministisch),
        Tupel zu Listen - alles andere bleibt. Die int-Keys der Mengen-Maps
        macht erst json.dump kaputt (Strings); das dreht _plan_snapshot_unpack
        beim Laden zurueck - dieselbe Falle wie bei den eingefrorenen
        "prices"."""
        def _pack(v):
            if isinstance(v, dict):
                return {str(k): _pack(x) for k, x in v.items()}
            if isinstance(v, (set, frozenset)):
                return sorted(_pack(x) for x in v)
            if isinstance(v, (list, tuple)):
                return [_pack(x) for x in v]
            return v
        return _pack(plan or {})

    @staticmethod
    def _plan_snapshot_unpack(snap):
        """Gegenstueck zu _plan_snapshot_pack: nach JSON-Roundtrip die
        Ziffern-String-Keys wieder zu int machen (Plan-Maps sind mit type_id/
        bp_id verschluesselt; Text-Keys wie "index"/"tax"/"scc" bleiben
        Strings). Negative IDs gibt es im Plan nicht, werden aber der
        Vollstaendigkeit halber genauso behandelt."""
        def _key(k):
            if isinstance(k, str):
                _k = k[1:] if k.startswith("-") else k
                if _k.isdigit():
                    return int(k)
            return k

        def _unpack(v):
            if isinstance(v, dict):
                return {_key(k): _unpack(x) for k, x in v.items()}
            if isinstance(v, list):
                return [_unpack(x) for x in v]
            return v
        return _unpack(snap or {})

    @staticmethod
    @functools.lru_cache(maxsize=65536)
    def _iso_job_ts(s):
        """ESI-Zeitstempel ('2026-08-04T12:00:00Z') -> Epochensekunden,
        None bei Unlesbarem (Job wird dann NICHT gezaehlt - lieber eine
        Zeile zu wenig automatisch abhaken als eine falsche)."""
        from datetime import datetime
        try:
            return datetime.fromisoformat(
                str(s).replace("Z", "+00:00")).timestamp()
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _frozen_auto_checked(delivered_jobs, assignments, frozen_ts,
                             vergeben=None, plan_id=None):
        """FORTSCHRITT AUS ESI-JOBS (pure Funktion, Nutzer-Spez Punkt 2):
        gelieferte Jobs seit dem Einfrier-Zeitpunkt je Plan-Item aufsummieren.
        Erreicht die Summe die Plan-Runs des Items, gelten ALLE Runplaner-
        Zeilen dieses Items als automatisch abgehakt (dieselben Schluessel
        wie die Hand-Haekchen: "{stage}|{char_id}|{tid}" - EINE Wahrheit).

        Bewusst ueber JOBS statt Bestand: "gebaut und schon in Stufe 2
        verbraucht" ist im Bestand unsichtbar, in der Job-Historie nicht.
        Aktivitaet muss zur Stufe passen (Reaktion 9/11 vs. Fertigung 1),
        sonst zaehlte ein zufaellig gleichnamiger Fertigungs-Job eine
        Reaktions-Zeile ab. Rueckgabe: (keys:set, geliefert:{tid: runs}).

        FREMD ZUGEORDNETE JOBS ZAEHLEN NICHT (emm791, Audit 31.10.2026,
        KRITISCH): `vergeben` ({job_id: plan_id} aus
        store.job_zuordnung_alle) + `plan_id` sieben Jobs aus, die laut
        Zuordnung einem ANDEREN Plan oder ausdruecklich KEINEM
        (store.PLAN_KEINER) gehoeren. Vorher zaehlten die Jobs eines
        abgeschlossenen oder geloeschten Plans voll als eigener
        Fortschritt, sobald das Item aus `_umstrittene_items` fiel -
        die Einkaufsliste schrumpfte um Fortschritt, den dieser Plan
        nie gebaut hat. Ohne `vergeben` (None) rechnet alles wie bisher."""
        plan_runs = {}
        is_react = {}
        keys_by_tid = {}
        for a in (assignments or []):
            try:
                tid = int(a["tid"])
            except (KeyError, TypeError, ValueError):
                continue
            plan_runs[tid] = plan_runs.get(tid, 0) + int(a.get("runs") or 0)
            # EINE Wahrheit, s. stufe_ist_reaktion - "unrefined" ist
            # ebenfalls eine Reaktion und wurde hier frueher uebersehen.
            is_react[tid] = stufe_ist_reaktion(a.get("stage"))
            keys_by_tid.setdefault(tid, set()).add(
                f"{a.get('stage')}|{a.get('char_id')}|{tid}")
        delivered = {}
        try:
            _fts = float(frozen_ts)
        except (TypeError, ValueError):
            return set(), {}
        _eig_id = None if plan_id is None else str(plan_id)
        for j in (delivered_jobs or []):
            pid = j.get("product_type_id")
            try:
                tid = int(pid)
            except (TypeError, ValueError):
                continue
            if tid not in plan_runs:
                continue
            # emm791: ein Job, der laut Zuordnung einem ANDEREN Plan oder
            # KEINEM gehoert, ist kein Fortschritt dieses Plans.
            if vergeben is not None and j.get("job_id") is not None:
                try:
                    _wem = vergeben.get(int(j.get("job_id")))
                except (TypeError, ValueError):
                    _wem = None
                if _wem is not None and str(_wem) != _eig_id:
                    continue
            act = j.get("activity_id")
            if is_react.get(tid):
                if act not in (9, 11):
                    continue
            elif act != 1:
                continue
            cts = MainWindowHelpers._iso_job_ts(j.get("completed_date"))
            if cts is None or cts < _fts:
                continue
            delivered[tid] = delivered.get(tid, 0) + int(j.get("runs") or 0)
        keys = set()
        for tid, got in delivered.items():
            if plan_runs.get(tid, 0) > 0 and got >= plan_runs[tid]:
                keys |= keys_by_tid.get(tid, set())
        return keys, delivered

    def _frozen_snapshot_plan(self):
        """Der EINGEFRORENE Plan (entpackt + gecacht). None, wenn nicht
        eingefroren oder wenn ein ALT-Payload ohne plan_snapshot vorliegt
        (Plaene aus der Zeit, als nur die Preise eingefroren wurden -
        die rechnen weiter wie bisher, kein stilles Umdeuten).
        Cache-Schluessel ist der Einfrier-Zeitstempel: neu einfrieren =
        neuer ts = Cache verworfen."""
        fz = getattr(self, "_bd_frozen", None)
        snap = (fz or {}).get("plan_snapshot")
        if not snap:
            return None
        _key = fz.get("ts")
        _c = getattr(self, "_bd_frozen_plan_cache", None)
        if _c and _c[0] == _key:
            return _c[1]
        plan = self._plan_snapshot_unpack(snap)
        self._bd_frozen_plan_cache = (_key, plan)
        return plan

    @staticmethod
    def bestand_nach_reservierungen(stock, fremd, eigen):
        """Verfuegbarer Bestand nach Abzug FREMDER Reservierungen - der eigene
        reservierte Anteil bleibt geschuetzt (Sitzung 17).

        Faire Aufteilung: jeder Plan bekommt zuerst seinen reservierten
        Anteil, vom Rest bedient er sich. Als Deckel gerechnet; beides ist
        dasselbe:  eigen + max(0, Bestand - alle)  ==  max(Bestand - fremd, eigen)

        Aendert `stock` an Ort und Stelle und liefert {type_id: abgezogen}.
        """
        applied = {}
        if not fremd or not stock:
            return applied
        for _t, _q in (fremd or {}).items():
            _have = stock.get(_t, 0)
            if _have <= 0:
                continue
            _schutz = min(int((eigen or {}).get(int(_t), 0) or 0), _have)
            _cut = min(_have - _schutz, int(_q or 0))
            if _cut <= 0:
                continue
            stock[_t] = _have - _cut
            if stock[_t] <= 0:
                stock.pop(_t, None)
            applied[_t] = _cut
        return applied

    @staticmethod
    def _reserved_by_this_plan(settings, plan_id):
        """Was DIESER Plan selbst reserviert hat - {type_id: Menge}.

        Sitzung 17 (Nutzer): seine eigene Reservierung nahm ihn bisher nur
        von der Kuerzung AUS, sie SCHUETZTE aber nichts. Andere Plaene
        durften den Bestand rechnerisch bis auf Null aufbrauchen - auch die
        Einheiten, die er laengst gekauft und fuer sich reserviert hatte.
        Dieselbe mitlaufende Rechnung wie fuer die anderen Plaene, damit
        beide Seiten dieselbe Wahrheit benutzen (Arbeitsregel 9).
        """
        if plan_id is None:
            return {}
        for p in (settings or {}).get("bau_saved_plans", []) or []:
            if p.get("id") != plan_id or not p.get("reserve"):
                continue
            # EINE Stelle fuer den Anspruch (emm523).
            rm = MainWindowHelpers.plan_anspruch_mitlaufend(p)
            return {int(t): int(q or 0) for t, q in (rm or {}).items()}
        return {}

    @staticmethod
    def plan_anspruch_mitlaufend(p):
        """Was ein gespeicherter Plan WIRKLICH beansprucht - EINE Stelle
        fuer beide Leser (`_reserved_by_other_plans`, `_reserved_by_this_plan`).

        emm523, NUTZER 11.10.2026 ("Das muss abgeglichen werden,
        ueberreservationen duerfen nicht passieren"). GEMESSEN an seiner
        settings.json: `reserve_map` entsteht beim SPEICHERN, der
        Schnappschuss beim EINFRIEREN - zwei Momente, nie abgeglichen. Das
        ging in BEIDE Richtungen, und beide taten weh:
          * ZU VIEL: "Multibuildplan Amarr 1" hielt 7 Posten, die in seinem
            eingefrorenen Plan gar nicht vorkommen (groesster: 40'725'400
            Stueck, zusammen 52,3 Mio) - Reste einer frueheren Erz-Wahl.
            Freigeben konnte sie niemand: die mitlaufende Kuerzung kennt
            nur Zutaten, die in einem Rezept stehen.
          * ZU WENIG - die gefaehrliche Richtung: derselbe Plan beanspruchte
            3'045'901 Tritanium, sein eingefrorener Plan braucht 33'386'579.
            Die Differenz sah jeder andere Plan als freien Bestand.
        REGEL (Regel 9): der eingefrorene Schnappschuss ist die Wahrheit des
        Plans - der Anspruch wird daraus abgeleitet, nicht aus einer
        aelteren Zweitkopie. DIESELBE Formel wie beim Speichern
        (`_plan_reserve_map`), nur auf dem Schnappschuss. Ohne Schnappschuss
        (gespeichert, nicht eingefroren) bleibt die gespeicherte Karte
        stehen - sicherer Rueckfall, lieber zu viel als zu wenig (Regel 3).
        """
        rm = {int(t): int(q or 0)
              for t, q in ((p or {}).get("reserve_map") or {}).items()}
        _snap = (((p or {}).get("frozen") or {}).get("plan_snapshot")) or None
        if not _snap:
            return rm
        try:
            _plan = MainWindowHelpers._plan_snapshot_unpack(_snap)
            # Der Anspruch AUS DEM SCHNAPPSCHUSS ersetzt die gespeicherte
            # Karte vollstaendig - nicht min()/max(): ein min() haette den
            # zu kleinen Anspruch festgeschrieben, ein max() die Leichen.
            _basis = MainWindowHelpers._plan_reserve_map(_plan) or {}
            # SICHERER RUECKFALL (Regel 3): ein Schnappschuss ohne
            # buy/stock_used/build_made (alte oder unvollstaendige Plaene)
            # ergaebe einen LEEREN Anspruch - der Plan stuende ohne
            # Reservierung da, und ein anderer wuerde sein Material
            # einplanen. Dann bleibt die gespeicherte Karte stehen.
            if not _basis:
                return rm
            # emm524: ABGEHAKTE Erz-Schritte umbuchen. Der Schnappschuss
            # fuehrt sie als "Erz im Kauf, Minerale gedeckt"; der Haken
            # sagt, dass das Erz verarbeitet ist und die Minerale im
            # Hangar liegen. Ohne diese Umbuchung beansprucht der Plan
            # genau die Minerale nicht, die er selbst braucht (gemessen:
            # 21'998'021 Tritanium bei Amarr 1). Gegenstueck zu
            # `reprocess.rest_anpassen` auf der Bedarfsseite - EINE
            # Familie, damit Anspruch und Bedarf dasselbe sagen (Regel 9).
            try:
                from .. import reprocess as _rp523
                _basis = _rp523.anspruch_anpassen(
                    _basis, (_plan.get("reprocess") or {}).get("schritte"),
                    p.get("checked_runplan"),
                    # emm738 (Nutzer: "reservationslogik checken"): auch
                    # BESTANDSGEDECKTE Erz-Schritte buchen um - der Plan
                    # nimmt diese Minerale aus dem Hangar und muss sie
                    # beanspruchen, sonst plant jeder andere Plan mit
                    # ihnen. Der Stand kommt aus `_erz_bestand_lage` des
                    # zuletzt offenen Plans (dort gesichert); fehlt er
                    # (alte Plaene), bleibt alles wie bisher.
                    teil=p.get("erz_bestand_stand"))
            except Exception:
                pass
            # emm638: der JUENGSTE Bestands-Abruf zaehlt, nicht nur der
            # dieses Plans (s. `bestand_gesehen_bis`) - sonst wird ein
            # Haken nie wirksam, solange man den Plan nicht wieder oeffnet.
            # emm652 ZURUECKGENOMMEN: `haken_runs` hier wegzulassen
            # ("Haken nur optisch") wurde umgesetzt und gemessen - rot
            # wurden aa218, aa273, aa436, aa639 und b145. Der Hand-Haken
            # ist an FUENF Stellen tragend. Wer es doch macht, stellt
            # alle fuenf zusammen um; die Aufrufer einzeln abzuklemmen
            # laesst frisch gestartete Runs minutenlang als "fehlt"
            # erscheinen. Begruendung in MEMORY.md/CLAUDE.md emm652.
            _bel1806, _rest1806 = MainWindowHelpers.belegt_mit_unnoetigen(
                p, _plan, MainWindowHelpers._belegt_fuer_plan(p))
            _aus1339 = MainWindowHelpers._reserve_map_mitlaufend(
                _plan, _basis, p.get("checked_runplan_ts") or {},
                p.get("assignments") or [],
                MainWindowHelpers.bestand_gesehen_bis(p),
                belegt=_bel1806,
                haken_runs=p.get("checked_runplan_runs"))
            for _m1806, _q1806 in _rest1806.items():
                if int(_aus1339.get(_m1806, 0) or 0) > _q1806:
                    if _q1806 > 0:
                        _aus1339[_m1806] = _q1806
                    else:
                        _aus1339.pop(_m1806, None)
            # (emm1339) INVENTION-MATERIAL FAELLT RAUS, WENN DIE INVENTION
            # DURCH IST - s. `_inv_frei_fuer_plan`.
            _frei1641 = MainWindowHelpers._inv_frei_fuer_plan(p, _plan)
            for _m1641, _q1641 in MainWindowHelpers._inv_frei_nach_stand(
                    p, _plan).items():
                if _m1641 not in _frei1641:
                    _frei1641[_m1641] = _q1641
            for _m1339, _q1339 in _frei1641.items():
                _r1339 = int(_aus1339.get(_m1339, 0) or 0) - int(_q1339)
                if _r1339 > 0:
                    _aus1339[_m1339] = _r1339
                else:
                    _aus1339.pop(_m1339, None)
            return _aus1339
        except Exception:
            return rm

    @staticmethod
    def _inv_frei_nach_stand(p, plan):
        """{Material: Menge}, die ein eingefrorener Plan von seinem
        Invention-Material NICHT mehr braucht - nach dem Restbedarf, den er
        beim letzten Oeffnen selbst gerechnet hat (`inv_rest_stand`,
        emm1641). NEGATIV, wenn er wegen Fehlschlaegen MEHR braucht als
        geplant.

        GEMESSEN an seinen Plaenen (24.12.2026): "All 4 Mainfaction Ships"
        hielt sein ganzes Invention-Material fest, obwohl fast alle Versuche
        gestartet waren - Multi Build Plan 2 verlangte nach dem Einkauf 10
        Posten (559 Mio) noch einmal. `_inv_frei_fuer_plan` gibt erst frei,
        wenn alle Items GEBAUT sind; dort heisst es zu Recht, anteilig nach
        gebauten Runs waere falsch. Hier ist es kein Anteil, sondern die
        Zahl des Plans selbst (`_inv_rest_esi`: Fehlschlaege, laufende und
        noch zu startende Versuche sind drin).

        NUR WENN der Stand zu DIESEM Einfrieren gehoert und der Bestand
        juenger ist als der letzte gezaehlte Invention-Job - sonst laege
        verbrauchtes Material noch im Bestand und gaelte als frei. Ohne
        Stand: {} (alles bleibt reserviert, wie bisher).

        (emm1884) IST DER BESTAND AELTER, haelt der Plan fest, was er noch
        braucht, PLUS das Material seiner eigenen Jobs seit dem Bestand
        (`jung`). GEMESSEN 30.12.2026: der Nutzer startete 2 Vagabond-Inventions
        fuer Multi Build Plan 2 - "All 4 Mainfaction Ships" hielt danach bis
        zum naechsten Hangar-Stand wieder seine ganze Anfangsmenge fest (1185
        statt 113 Decryptoren), und Plan 2 verlangte 118 Datacores und 59
        Decryptoren, die alle im Hangar lagen. Nur wenn `jung` fehlt oder
        nicht so weit zurueckreicht, bleibt alles reserviert."""
        st = (p or {}).get("inv_rest_stand")
        fz = (p or {}).get("frozen") or {}
        if not isinstance(st, dict) or not fz.get("ts"):
            return {}
        try:
            if float(st.get("frozen_ts")) != float(fz["ts"]):
                return {}
            gesehen = MainWindowHelpers.bestand_gesehen_bis(p)
            if gesehen is None:
                return {}
            mats = {int(m): int(q) for m, q in (st.get("mats") or {}).items()}
            gesehen, letzter = float(gesehen), float(st.get("jobs_ts"))
            if gesehen < letzter:                                 # emm1884
                jung = st.get("jung")
                if (not isinstance(jung, list)
                        or gesehen < letzter - INV_JUNG_S):
                    return {}
                for start, verbraucht in jung:
                    if float(start) > gesehen:
                        for m, q in verbraucht.items():
                            mats[int(m)] = mats.get(int(m), 0) + int(q)
        except (TypeError, ValueError, AttributeError):
            return {}
        aus = {}
        for m in inv_material_ids(plan):
            q = 0
            for key in ("inv_buy", "inv_stock_used"):
                d = (plan or {}).get(key) or {}
                q += int(d.get(m, d.get(str(m), 0)) or 0)
            if m in mats and q != mats[m]:
                aus[m] = q - mats[m]
        return aus

    def _inv_staende_genau(self, eigene):
        """WAS DIE ANDERN PLAENE AN INVENTION-MATERIAL FESTHALTEN, GENAU
        (emm1870): beim Oeffnen eines Bauplans rechnet jeder geschlossene
        seinen Rest aus den Blaupausen und Jobs von jetzt - statt dass
        `_inv_staende_nachziehen` jeden Fehlschlag voll dazuzaehlt (auch die
        einkalkulierten; dann verlangte DIESER Plan zu viel). Scheitert es
        oder fehlt eine Antwort von EVE, bleibt es bei jenem Weg."""
        if (eigene is None or not getattr(self, "_bd_jobs_voll", False)
                or getattr(self, "_bd_bp_abruf_fehl", False)):
            return
        from ..lagerorte import plaene_fuer_lagerorte
        from .stiller_plan import StillerPlan, lage_nur_jobs
        offen = str(getattr(self, "_bd_open_plan_id", None))
        for p in plaene_fuer_lagerorte(self.settings):
            if str(p.get("id")) == offen or not isinstance(
                    p.get("inv_rest_stand"), dict):
                continue
            try:
                sp = StillerPlan(self, p, lage_nur_jobs(self))
                if sp.invention_rest(eigene) is not None \
                        and sp.plan.get("inv_rest_stand"):
                    p["inv_rest_stand"] = sp.plan["inv_rest_stand"]
            except Exception as e:
                self._log_exception("Invention of the other plans", str(e))

    def _inv_staende_nachziehen(self):
        """FEHLSCHLAEGE SEIT DEM GEMERKTEN STAND (emm1647): `inv_rest_stand`
        entsteht nur, wenn sein Plan offen ist, und gibt frei, was dieser
        nicht mehr braucht. Wurden danach Versuche abgeliefert und schlugen
        fehl, braucht er wieder mehr - bis zum naechsten Oeffnen sah ein
        anderer Plan das Material als frei. Jeder fehlgeschlagene Versuch
        kommt deshalb mit seinem Material dazu (hoechstens zu viel, Regel 3);
        der Plan selbst rechnet beim Oeffnen genau. Zu wem ein Invention-Job
        gehoert, sagt nur die Blaupause - bauen sie zwei Plaene, zaehlt er
        bei beiden."""
        s = getattr(self, "settings", None) or {}
        p2b = getattr(getattr(self, "_bd_recipes", None), "product_to_bp",
                      None) or {}
        geaendert = False
        for p in (s.get("bau_saved_plans") or []):
            st = p.get("inv_rest_stand")
            snap = (p.get("frozen") or {}).get("plan_snapshot")
            if not isinstance(st, dict) or not snap:
                continue
            bps = {int((p2b.get(t) or (0,))[0]) for t in
                   MainWindowHelpers.plan_baut_items(p)} if p2b else None
            seit = float(st.get("gel_ts") or st.get("jobs_ts") or 0)
            neu_ts, fehl, je_core = seit, 0, {}
            gesehen = set()
            for j in (getattr(self, "_bd_delivered_jobs", None) or []):
                try:
                    if int(j.get("activity_id") or 0) != 8 \
                            or j.get("job_id") in gesehen:
                        continue
                    if bps is not None and int(j.get("product_type_id")
                                               or 0) not in bps:
                        continue
                    ts = MainWindowHelpers._iso_job_ts(j.get("completed_date"))
                    if ts is None or ts <= seit:
                        continue
                    gesehen.add(j.get("job_id"))
                    neu_ts = max(neu_ts, ts)
                    n = int(j.get("runs") or 0) - int(
                        j.get("successful_runs") or 0)
                except (TypeError, ValueError):
                    continue
                if n <= 0:
                    continue
                fehl += n
                for m, q in (self._uebergabe_job_mats(j) or []):
                    je_core[int(m)] = je_core.get(int(m), 0) + int(q) * n
            if neu_ts <= seit:
                continue
            mats = dict(st.get("mats") or {})
            if fehl:
                _kerne = self._inv_kerne()
                for m in inv_material_ids(
                        MainWindowHelpers._plan_snapshot_unpack(snap)):
                    # Datacores nach Rezept; alles andere (Decryptor) ist
                    # hoechstens einer je Versuch.
                    dazu = je_core.get(m, 0 if m in _kerne else fehl)
                    if dazu:
                        mats[str(m)] = int(mats.get(str(m), 0) or 0) + dazu
            p["inv_rest_stand"] = dict(st, mats=mats, gel_ts=neu_ts)
            geaendert = True
        if geaendert:
            from .. import config as _cfg
            _cfg.save_settings(s)

    def _inv_kerne(self):
        """{type_id} aller Datacores der Invention-Rezepte (emm1647)."""
        aus = set()
        for v in (getattr(getattr(self, "_bd_recipes", None),
                          "invention_for_bpc", None) or {}).values():
            try:
                aus |= {int(m) for m, _q in (v[3] or ())}
            except (TypeError, IndexError, ValueError):
                continue
        return aus

    def _inv_jobs_jung(self, p, letzter, ids):
        """[[Start, {Material: Menge}]] der Invention-Jobs von Plan `p` aus
        den letzten `INV_JUNG_S` vor `letzter` (emm1884) - ihr Material zeigt
        EVEs Hangar-Liste noch, wenn sie aelter ist. None = von einem Job ist
        das Material unbekannt (dann bleibt es beim vollen Anspruch).
        `ids` = Invention-Material des Plans."""
        p2b = getattr(getattr(self, "_bd_recipes", None), "product_to_bp",
                      None) or {}
        bps = ({int((p2b.get(x) or (0,))[0])
                for x in MainWindowHelpers.plan_baut_items(p)}
               if p2b else None)
        je = getattr(self, "_bd_inv_je1575", None) or {}
        kerne = None
        aus, gesehen = [], set()
        for j in ([x for xs in (getattr(self, "_bd_active_jobs_alle", None)
                                or {}).values() for x in (xs or [])]
                  + list(getattr(self, "_bd_delivered_jobs", None) or [])):
            try:
                if (int(j.get("activity_id") or 0) != 8
                        or j.get("job_id") in gesehen):
                    continue
                bp, runs = int(j.get("product_type_id") or 0), int(
                    j.get("runs") or 0)
            except (TypeError, ValueError):
                return None
            start = MainWindowHelpers._iso_job_ts(j.get("start_date"))
            if start is None:
                return None
            if (float(start) <= float(letzter) - INV_JUNG_S
                    or (bps is not None and bp not in bps)):
                continue
            gesehen.add(j.get("job_id"))
            mats = {int(m): int(q) for m, q in (je.get(bp) or {}).items()}
            if not mats:
                mats = {int(m): int(q)
                        for m, q in (self._uebergabe_job_mats(j) or [])}
                if not mats:
                    return None
                # Decryptor: hoechstens einer je Versuch, welcher ist offen
                # (Regel 3: alle festhalten)
                if kerne is None:
                    kerne = self._inv_kerne()
                for m in ids:
                    if m not in kerne:
                        mats.setdefault(int(m), 1)
            aus.append([float(start), {str(m): q * runs
                                       for m, q in sorted(mats.items())}])
        return sorted(aus, key=lambda x: (x[0], sorted(x[1].items())))

    def _inv_rest_stand_merken(self, rest):
        """Den Restbedarf an Invention-Material am gespeicherten Plan
        festhalten (emm1641, wie `erz_bestand_stand`): andere Plaene sehen
        so, was dieser wirklich noch braucht. `rest` = Ergebnis von
        `_inv_rest_esi`; None (nicht rechenbar) loescht den Stand. Erst mit
        geladenen Jobs."""
        if (not getattr(self, "_bd_jobs_voll", False)
                or getattr(self, "_bd_bp_abruf_fehl", False)):     # emm1868
            return
        pid = getattr(self, "_bd_open_plan_id", None)
        s = getattr(self, "settings", None) or {}
        p = next((x for x in (s.get("bau_saved_plans") or [])
                  if pid is not None and str(x.get("id")) == str(pid)), None)
        seit = ((p or {}).get("frozen") or {}).get("ts")
        if p is None or seit is None:
            return
        neu = None
        if rest is not None:
            letzter = geliefert1647 = float(seit)
            for j in ([x for xs in (getattr(self, "_bd_active_jobs_alle", None)
                                    or {}).values() for x in (xs or [])]
                      + list(getattr(self, "_bd_delivered_jobs", None) or [])):
                try:
                    if int(j.get("activity_id") or 0) != 8:
                        continue
                except (TypeError, ValueError):
                    continue
                ts = MainWindowHelpers._iso_job_ts(j.get("start_date"))
                if ts is not None:
                    letzter = max(letzter, float(ts))
                ts = MainWindowHelpers._iso_job_ts(j.get("completed_date"))
                if ts is not None:
                    geliefert1647 = max(geliefert1647, float(ts))
            ids = inv_material_ids(MainWindowHelpers._plan_snapshot_unpack(
                (p.get("frozen") or {}).get("plan_snapshot")))
            # (emm1782) Fehlschlaege, die erst nach der Runde nachgeholt
            # werden, halten ihr Material schon jetzt fest.
            je = getattr(self, "_bd_inv_je1575", None) or {}
            live = inv_rest_bedarf(
                {b: n for b, n in (getattr(self, "_bd_inv_start_live", None)
                                   or {}).items() if je.get(b)}, je)
            # (emm1866) ... die ANZEIGE nimmt bis dahin die Zahl dieser Runde,
            # wie die Shopping list (`lagerorte.inv_rest_je_plan`).
            _runde1866 = {str(m): int(rest.get(m, 0) or 0) for m in sorted(ids)}
            rest = {m: max(int(rest.get(m, 0) or 0), int(live.get(m, 0) or 0))
                    for m in set(rest) | set(live)}
            neu = {"frozen_ts": float(seit), "jobs_ts": letzter,
                   "gel_ts": geliefert1647,                  # emm1647
                   "mats": {str(m): int(rest.get(m, 0) or 0)
                            for m in sorted(ids)}}
            _jung1884 = self._inv_jobs_jung(p, letzter, ids)
            if _jung1884 is not None:
                neu["jung"] = _jung1884
            if _runde1866 != neu["mats"]:
                neu["runde"] = {
                    "mats": _runde1866, "gel_ts": geliefert1647,
                    "offen": sum(int(n or 0) for n in ((getattr(
                        self, "_bd_inv_rest_stand", None) or {}).get(
                            "to_start") or {}).values())}
        if p.get("inv_rest_stand") == neu:
            return
        if neu is None:
            p.pop("inv_rest_stand", None)
        else:
            p["inv_rest_stand"] = neu
        if getattr(self, "_nur_rechnen", False):               # emm1870
            return
        from .. import config as _cfg
        _cfg.save_settings(s)

    @staticmethod
    def _inv_frei_fuer_plan(p, plan, belegt=None):
        """{Material: Menge} an Invention-Material, das ein eingefrorener
        Plan NICHT mehr beansprucht (emm1339, Nutzer 10.12.2026 auf den
        Befund "ein Plan haelt Decryptoren und Datacores reserviert, auch
        wenn seine Invention laengst durch ist": "anfassen").

        GEMESSEN an seinen Plaenen: "Merged: RD-Market Stats ..." hielt
        274 Symmetry Decryptor fest, das einzige Item dazu (Small Core
        Defense Field Extender II) war 357/357 gebaut - der Rigs-Plan
        bekam sie vom Hangar abgezogen. Die mitlaufende Reservierung
        (`_reserve_map_mitlaufend`) gibt nur ZUTATEN aus `build_mats`
        frei; Invention-Material steht dort nicht.

        REGEL, BEWUSST ALLES-ODER-NICHTS: ein Material wird erst frei,
        wenn JEDES erfundene Item des Plans, das es braucht, FERTIG gebaut
        ist - belegt durch ESI-Jobs dieses Plans (`_belegt_fuer_plan`,
        dieselbe Quelle und dieselbe ESI-Verzugs-Sperre wie bei den
        Zutaten; ein Hand-Haken gibt nichts frei, emm750). Wer das
        T2-Item gebaut hat, braucht keine Kopie mehr dafuer. ANTEILIG
        waere falsch: wer Glueck hatte, hat fuer die halbe Menge weniger
        als die Haelfte verbraucht - der Rest braucht dann mehr, als
        noch reserviert waere (Regel 3).

        Wer ein Material braucht, sagt `inv_material_nutzer` aus den
        Rezepten (Datacores je Blaupause) und der Decryptor-Wahl des
        Plans. Ohne Rezepte, ohne Beleg oder bei Fehlern: nichts frei."""
        try:
            _ids = inv_material_ids(plan)
            if not _ids:
                return {}
            if belegt is None:
                belegt = MainWindowHelpers._belegt_fuer_plan(p)
            if not belegt:
                return {}
            from .. import industry as _ind1339
            _rec = _ind1339.recipes_cached()
            _p2b = getattr(_rec, "product_to_bp", None) or {}
            _ifb = getattr(_rec, "invention_for_bpc", None) or {}
            _erf, _dcs = {}, {}
            for _t, _r in ((plan or {}).get("build_runs") or {}).items():
                if int(_r or 0) <= 0:
                    continue
                _bp = (_p2b.get(int(_t)) or (None,))[0]
                if _bp is None or _bp not in _ifb:
                    continue
                _erf[int(_t)] = _bp
                _dcs[_bp] = {int(_d) for _d, _q in (_ifb[_bp][3] or ())}
            if not _erf:
                return {}
            return inv_material_frei(plan, belegt, inv_material_nutzer(
                _ids, _erf, _dcs))
        except Exception:
            return {}

    @staticmethod
    def belegt_mit_unnoetigen(p, plan, belegt):
        """(belegte Runs plus die, die der Plan NICHT MEHR BRAUCHT,
        {Vorstufe: was seine offenen Runs davon noch brauchen}) (emm1806).

        NACHGESTELLT (28.12.2026, zwei Plaene, ein Hangar): Plan 1 startet
        seine Fernite-Carbide-Jobs mit der Legierung, die Plan 2 gebaut hat -
        im Spiel liegt alles in einem Hangar. Plan 1 baut seine 12 Runs
        Legierung danach nie mehr, hielt ihr Material (1'176 Vanadium und
        Scandium) aber bis "Done" fest. Plan 2 musste die Legierung ersetzen
        und verlangte dasselbe Material noch einmal vom Markt.

        DIESELBE REGEL wie im Plan selbst (`bestand_deckt_runs`), aber mit
        LEEREM Bestand: weg faellt nur, was seine offenen Verbraucher auch
        dann nicht brauchen, wenn von der Vorstufe nichts im Hangar liegt.
        Ein gestarteter Verbraucher hat sein Material schon verbraucht.
        Enden nie, und nie eine Vorstufe, die (auch) reprocesst wird - die
        steht nicht in `build_mats`."""
        done = {}
        for _t, _n in (belegt or {}).items():
            try:
                done[int(_t)] = int(_n or 0)
            except (TypeError, ValueError):
                continue
        if not done:
            return belegt, {}
        runs = {int(t): int(r or 0) for t, r in
                ((plan or {}).get("build_runs") or {}).items()}
        fest = {int(t) for t in ((plan or {}).get("buendel_enden") or {})}
        try:
            fest.add(int((p or {}).get("type_id") or 0))
        except (TypeError, ValueError):
            pass
        for _s in ((plan or {}).get("reprocess") or {}).get("schritte") or []:
            fest.add(int(_s.get("erz") or 0))
        regel = (plan or {}).get("mengen_regel")
        mats = (plan or {}).get("build_mats")
        weg = set()
        for _ in range(len(runs) + 1):       # Vorstufe der Vorstufe
            neu = bestand_deckt_runs(runs, mats, (plan or {}).get("build_made"),
                                     done, {}, fest, regel=regel)
            if not neu:
                break
            for _t, _n in neu.items():
                done[_t] = min(runs[_t], done.get(_t, 0)) + int(_n)
                weg.add(_t)
        if not weg:
            return belegt, {}
        bedarf = restbedarf_map(runs, mats, done, regel)[1]
        return done, {t: int(bedarf.get(t, 0) or 0) for t in weg}

    @staticmethod
    def _belegt_fuer_plan(p):
        """Belegte Runs eines gespeicherten Plans (s. `belegte_runs_seit`);
        ohne Speicher oder bei Fehlern leer - dann gilt der Haken allein."""
        try:
            from .. import store as _st
            return MainWindowHelpers.belegte_runs_seit(
                _st.job_zuordnung_fuer_plan(p.get("id")),
                # emm638: derselbe, juengste Stand wie oben.
                MainWindowHelpers.bestand_gesehen_bis(p),
                # emm1346: nur Jobs DIESES Durchlaufs.
                seit_ts=((p or {}).get("frozen") or {}).get("ts"),
                ohne=jobs_drin_von((p or {}).get("frozen")))   # emm1647
        except Exception:
            return {}

    @staticmethod
    def _reserved_by_other_plans(settings, exclude_plan_id):
        """Summierte Reservierungen aller ANDEREN gespeicherten Bauplaene
        mit aktiver 🔒-Reservierung (Nutzer-Fall: Material fuer Plan 1
        liegt schon auf der Station, waehrend Plan 2 eingekauft wird - ohne
        Reservierung zaehlte Plan 2 diese Einkaeufe als freien Bestand und
        die Einkaufsliste wurde falsch klein). Der EIGENE Plan wird
        ausgenommen - er darf sich nicht selbst aushungern.

        MITLAUFEND seit Sitzung 10: je Plan wird nicht mehr die starre Liste
        vom Speichern genommen, sondern das, was er NOCH braucht - abgehakte
        Runs buchen ihre Zutaten ab (s. `_reserve_map_mitlaufend`). Ohne das
        sperrte ein halb abgearbeiteter Plan dauerhaft Material, das er
        laengst verbraucht hatte, und blockierte damit den Nachschub anderer
        Plaene.
        """
        agg = {}
        labels = []
        for _lab, rm in MainWindowHelpers._reservierende_plaene(
                settings, exclude_plan_id):
            labels.append(_lab)
            for t, q in rm.items():
                agg[int(t)] = agg.get(int(t), 0) + int(q or 0)
        return agg, labels

    @staticmethod
    def _reservierende_plaene(settings, exclude_plan_id, mit_plan=False,
                              nach=False):
        """[(Plan-Name, Anspruch)] der Plaene, die DIESEM Plan Material
        wegnehmen - die EINE Stelle mit den Filterregeln (Schloss, eigener
        Plan, Bau-Rang, Buendel-Mitglied, Anspruch).

        emm525 herausgeloest: `reservierung_je_item` (wer haelt wie viel)
        hatte die Schleife zuerst KOPIERT - zwei Stellen mit denselben
        Regeln sind zwei Gelegenheiten, dass eine stehen bleibt (Regel 9),
        und die Rotprobe sah ihre Anker prompt doppelt. Jetzt liest die
        Anzeige exakt das, was auch abgezogen wird."""
        out = []
        _mitgl = MainWindowHelpers.buendel_mitglieder(settings)
        # BAU-PRIORITAET (28.09.2026, Nutzer-Entscheid "Kartenreihenfolge"):
        # ein Plan sieht nur die Reservierungen der Plaene VOR ihm. Ein
        # neuerer Plan weiter unten kann ihm also kein Material mehr
        # "wegnehmen"; ein Plan ohne Rang (ungespeichert, abgeschlossen)
        # steht hinten und sieht wie bisher alle.
        _rang = MainWindowHelpers.plan_rang(settings)
        _mein = (_rang.get(str(exclude_plan_id))
                 if exclude_plan_id is not None else None)
        _meine1647 = MainWindowHelpers._eigene_quellen(settings,
                                                       exclude_plan_id)
        for p in (settings or {}).get("bau_saved_plans", []) or []:
            if not p.get("reserve"):
                continue
            if exclude_plan_id is not None and p.get("id") == exclude_plan_id:
                continue
            if str(p.get("id")) in _meine1647:
                continue
            _sein = _rang.get(str(p.get("id")))
            if nach:
                # (emm1639) die GEGENSEITE: Plaene HINTER diesem - nur fuer
                # `_fest_aufteilen`, mit denselben Filtern.
                if _mein is None or _sein is None or _sein <= _mein:
                    continue
            elif _mein is not None and _sein is not None and _sein > _mein:
                continue
            # Buendel-Mitglied: reserviert nicht noch einmal neben dem
            # Buendel - AUSSER das Buendel traegt selbst kein Schloss
            # (emm795): dann zaehlt das Mitglieds-Schloss, sonst
            # reserviert niemand.
            if (str(p.get("id")) in _mitgl
                    and str(p.get("id")) not in
                    MainWindowHelpers.buendel_mitglieder_unreserviert(settings)):
                continue
            # BEIDE RICHTUNGEN (Nutzer-Entscheid Sitzung 16, nach Verlust).
            #
            # HISTORIE, damit niemand die alte Regel zurueckholt:
            # Sitzung 10 fuehrte "Vorrang nach Speicherreihenfolge" ein (der
            # aeltere Plan sieht alles, juengere blockieren ihn nicht), weil
            # bei geteiltem Hangar-Bestand sonst BEIDE Plaene nichts sahen
            # und BEIDE einkauften ("bezahle zu viel Einkaufsmaterialien").
            #
            # SITZUNG 16, WARUM UMGESTELLT WURDE - UND WAS DER ANLASS NICHT
            # WAR. Anlass war ein vermeintlicher Materialverlust: 13'400
            # Thulium Hafnite schienen von einem aelteren Plan aufgebraucht.
            # DAS HAT SICH SPAETER ALS IRRTUM HERAUSGESTELLT - der Nutzer
            # hatte sie mit einem anderen Charakter gebaut und in einem
            # Contract liegen lassen. Das Werkzeug hatte richtig gerechnet.
            # Der Irrtum steht hier, damit niemand aus einer Geschichte
            # Schlüsse zieht, die so nicht passiert ist.
            #
            # DIE REGEL BLEIBT TROTZDEM, aus einem anderen Grund - dem
            # einzigen, der traegt (Nutzer, Sitzung 16 woertlich): "wenn ich
            # einen Plan reserviert habe, dann baue ich ihn IMMER."
            # Reserviert heisst also VERGEBEN. Ein anderer Plan darf mit
            # diesem Material nicht rechnen - egal, welcher Plan aelter ist.
            #
            # WAS ES KOSTET: bei geteiltem Bestand kann Material auf der
            # Kaufliste stehen, das der Nutzer besitzt (es haengt am Schloss
            # eines anderen Plans). Gebundenes ISK, nichts verloren - und er
            # steuert es selbst, indem er das Schloss nur bei Plaenen setzt,
            # die er wirklich baut.
            #
            # Der EIGENE Plan bleibt ausgenommen (oben) - er darf sich nicht
            # selbst aushungern.
            # Der eingefrorene Plan traegt den Rezeptbaum (build_mats) - ohne
            # ihn gibt es nichts abzubuchen, dann bleibt die starre Liste
            # stehen. Das ist der SICHERE Rueckfall: lieber zu viel
            # reserviert als zu wenig. EINE Stelle fuer den Anspruch
            # (emm523) - Schnappschuss schlaegt gespeicherte Zweitkopie.
            rm = MainWindowHelpers.plan_anspruch_mitlaufend(p)
            if not rm:
                continue
            # (emm1209) `mit_plan=True`: der Plan selbst kommt als drittes
            # Feld mit - fuer Leser, die mehr als den Anspruch brauchen
            # (offener Eigenbau), aber DIESELBE Auswahl (Regel 9).
            _lab1209 = str(p.get("label") or p.get("item_name") or "?")
            out.append((_lab1209, rm, p) if mit_plan else (_lab1209, rm))
        return out

    @staticmethod
    def _eigenbau_offen_sicher(p, anspruch, jobs, laufend_offen=False,
                               noch_im_job=()):
        """{type_id: Stueck}: der Teil von `anspruch`, den es SICHER noch
        nicht gibt, weil dieser eingefrorene Plan ihn erst baut (emm1639).

        Wie `eigenbau_offen`, aber fuer die RECHNUNG und deshalb strenger
        (Regel 3): jeder Job dieses Plans zaehlt sofort (ohne auf den
        naechsten Bestand zu warten), und ein Job, der noch NIEMANDEM
        gehoert, zaehlt so, als waere er seiner - sonst hielte ein anderer
        Plan frisch gelieferte Ware dieses Plans fuer frei.

        `laufend_offen=True`: der Aufrufer rechnet mit dem HANGAR ohne
        laufende Jobs. Dann ist die Ware eines Jobs, dessen Ende noch in der
        ZUKUNFT liegt, ebenfalls noch nicht da (gemessen: Plan 1 startet
        seine Fuel Blocks, und Plan 2 verlangte seine gekauften nach). Ist
        das Ende vorbei, kann er abgeliefert sein - dann zaehlt er, AUSSER
        er steht in `noch_im_job` (emm1647/1831: seine Ware zaehlte beim
        Abruf als Job und nicht als Hangar - fertig und nicht abgeholt, seit
        dem Abruf fertig geworden oder frisch abgeliefert)."""
        fz = (p or {}).get("frozen") or {}
        if not fz.get("plan_snapshot") or not fz.get("ts"):
            return {}
        from .. import store as _st
        seit = float(fz["ts"])
        laeuft = set()
        if laufend_offen:
            laeuft |= {int(x) for x in (noch_im_job or ())}
            import time as _zeit
            for j in (jobs or ()):
                try:
                    ende = MainWindowHelpers._iso_job_ts(j.get("end_date"))
                    if (j.get("status") in ("active", "paused")
                            and ende is not None and ende > _zeit.time()):
                        laeuft.add(int(j.get("job_id")))
                except (AttributeError, TypeError, ValueError):
                    continue
        belegt = dict(MainWindowHelpers.belegte_runs_seit(
            {k: v for k, v in (_st.job_zuordnung_fuer_plan(p.get("id"))
                               or {}).items() if int(k) not in laeuft},
            float("inf"), seit, ohne=jobs_drin_von(fz)) or {})
        vergeben = _st.job_zuordnung_alle() or {}
        gesehen = set()
        for j in (jobs or ()):
            try:
                if int(j.get("activity_id") or 0) not in (1, 9, 11):
                    continue
                jid = int(j.get("job_id"))
                t, r = int(j.get("product_type_id")), int(j.get("runs") or 0)
            except (AttributeError, TypeError, ValueError):
                continue
            if jid in vergeben or jid in gesehen or jid in laeuft:
                continue
            gesehen.add(jid)
            start = MainWindowHelpers._iso_job_ts(j.get("start_date"))
            if start is not None and start < seit:
                continue
            belegt[t] = belegt.get(t, 0) + r
        aus = {}
        for t, q in (MainWindowHelpers.eigenbau_offen(p, belegt=belegt)
                     or {}).items():
            n = min(int((anspruch or {}).get(t, 0) or 0), int(q))
            if n > 0:
                aus[t] = n
        return aus

    @staticmethod
    def _fester_anspruch(p, rm, jobs, laufend_offen=False, noch_im_job=()):
        """(offener Eigenbau, fester Rest) des Anspruchs `rm` von Plan `p` -
        fest ist, was er gekauft hat oder kauft (emm1639)."""
        offen = MainWindowHelpers._eigenbau_offen_sicher(
            p, rm, jobs, laufend_offen, noch_im_job)
        return offen, {t: int(q) - offen.get(t, 0) for t, q in rm.items()
                       if int(q) - offen.get(t, 0) > 0}

    @staticmethod
    def _unten_fest(settings, plan_id, jobs, laufend_offen=False,
                    noch_im_job=()):
        """({Item: fester Anspruch}, {Item: [Plan-Namen]}) der eingefrorenen,
        reservierten Plaene WEITER UNTEN - fuer `_fest_aufteilen` und den
        aufgetauten Plan (emm1647)."""
        unten, wer = {}, {}
        for _l, rm, p in MainWindowHelpers._reservierende_plaene(
                settings, plan_id, mit_plan=True, nach=True):
            if not (p.get("frozen") or {}).get("plan_snapshot") \
                    or not (p.get("frozen") or {}).get("ts"):
                continue
            for t, q in MainWindowHelpers._fester_anspruch(
                    p, rm, jobs, laufend_offen, noch_im_job)[1].items():
                unten[t] = unten.get(t, 0) + q
                wer.setdefault(t, []).append(_l)
        return unten, wer

    @staticmethod
    def auftau_fest(p, jobs, noch_im_job=()):
        """{str(Item): eigener fester Anteil} fuer jedes Teil, das der
        eingefrorene Plan SELBST BAUT - gemerkt beim Auftauen (emm1647)."""
        fz = (p or {}).get("frozen") or {}
        if not fz.get("plan_snapshot") or not fz.get("ts"):
            return {}
        baut = {int(t) for t, r in ((MainWindowHelpers._plan_snapshot_unpack(
            fz["plan_snapshot"]) or {}).get("build_runs") or {}).items()
            if int(r or 0) > 0}
        fest = MainWindowHelpers._fester_anspruch(
            p, MainWindowHelpers.plan_anspruch_mitlaufend(p) or {}, jobs,
            True, noch_im_job)[1]
        return {str(t): int(fest.get(t, 0)) for t in sorted(baut)}

    @staticmethod
    def _fest_aufteilen(settings, plan_id, jobs, laufend_offen=False,
                        noch_im_job=()):
        """({Item: (eigen fest, Vorrangige fest)},
        {Item: (eigen fest, Nachrangige fest)}) - wem GEKAUFTE Ware gehoert, wenn ein Plan weiter oben dasselbe Teil
        selbst baut (emm1639).

        NUTZER 24.12.2026: "was passiert wenn ich 2 verschiedene Bauplaene
        parallel laufen lasse". NACHGESTELLT (Sabre + Jaguar): Plan 1 baut
        Nanotransistors, Plan 2 kauft 3'947. Der Anspruch von Plan 1 enthaelt
        auch, was er erst noch BAUT - er nahm Plan 2 die gekaufte Ware weg,
        und Plan 2 verlangte sie bei jedem Nachsehen neu. Zugleich rechnete
        Plan 1 sie sich als "from stock" an und baute weniger.

        FEST = Anspruch minus noch offener Eigenbau. BEIDE SEITEN ZUSAMMEN,
        sonst zaehlen beide dieselben Stuecke (dann fehlt Material):
          * der UNTERE Plan behaelt, was er fest beansprucht - soweit es
            ueber den festen Teil der oberen hinaus da ist (nur Items, die
            ein oberer selbst noch baut);
          * der OBERE deckt seine Bau-Runs nur mit dem, was die unteren
            nicht fest beanspruchen - seinen eigenen festen Teil behaelt er
            immer (`_bestand_fuer_deckung`).
        Beide Seiten zusammen sehen nie mehr als den Bestand. Nur zwischen
        eingefrorenen, reservierten Plaenen mit Rang; sonst wie bisher."""
        ich = next((p for p in ((settings or {}).get("bau_saved_plans") or [])
                    if str(p.get("id")) == str(plan_id)), None)
        fz = (ich or {}).get("frozen") or {}
        if (ich is None or not ich.get("reserve") or not fz.get("ts")
                or not fz.get("plan_snapshot")
                or str(plan_id) not in MainWindowHelpers.plan_rang(settings)):
            return {}, {}

        def _fest(rm, p):
            return MainWindowHelpers._fester_anspruch(
                p, rm, jobs, laufend_offen, noch_im_job)
        _off, mein = _fest(MainWindowHelpers.plan_anspruch_mitlaufend(ich), ich)
        oben, baut_oben = {}, set()
        for _l, rm, p in MainWindowHelpers._reservierende_plaene(
                settings, plan_id, mit_plan=True):
            offen, fest = _fest(rm, p)
            baut_oben |= set(offen)
            for t, q in fest.items():
                oben[t] = oben.get(t, 0) + q
        unten = MainWindowHelpers._unten_fest(
            settings, plan_id, jobs, laufend_offen, noch_im_job)[0]
        return ({t: (mein[t], oben.get(t, 0)) for t in baut_oben
                 if mein.get(t)},
                {t: (mein.get(t, 0), q) for t, q in unten.items()})

    @staticmethod
    def eigenbau_offen(p, belegt=None):
        """{type_id: Stueck}, die ein EINGEFRORENER Plan selbst noch baut -
        also der Teil seines Anspruchs, der noch gar nicht existieren KANN
        (emm1209, 03.12.2026).

        `_plan_reserve_map` nimmt `build_made` bewusst in den Anspruch auf
        ("die Reservierung darauf zeigt ins Leere", solange nicht gebaut
        ist). Die Warnung "Claims exceed the stock" (emm793) rechnete
        diesen Teil aber als FEHLEND. GEMESSEN an seinem Plan "Merged":
        Deflection Shield Emitter Anspruch 10'776 = 3'952 aus Bestand +
        6'824 Eigenbau, Hangar 3'952 - gemeldet als Luecke 6'824; bei allen
        10 Materialien war Luecke == Eigenbau.

        Fertig ist ein Run erst, wenn ESI die Lieferung DIESEM Plan belegt
        (`_belegt_fuer_plan`, dieselbe Quelle wie die mitlaufende
        Reservierung). ABGERUNDET - die Entlastung darf lieber zu klein
        sein (Regel 3). Ohne Schnappschuss: nichts (alte Warnung)."""
        _snap = (((p or {}).get("frozen") or {}).get("plan_snapshot")) or None
        if not _snap:
            return {}
        try:
            _plan = MainWindowHelpers._plan_snapshot_unpack(_snap)
        except Exception:
            return {}
        _made = _plan.get("build_made") or {}
        _belegt = (belegt if belegt is not None
                   else MainWindowHelpers._belegt_fuer_plan(p)) or {}
        aus = {}
        for _t, _r in (_plan.get("build_runs") or {}).items():
            try:
                _t, _r = int(_t), int(_r or 0)
                _m = int(_made.get(_t, 0) or 0)
            except (TypeError, ValueError):
                continue
            if _r <= 0 or _m <= 0:
                continue
            _fertig1209 = min(_r, max(0, int(_belegt.get(_t, 0) or 0)))
            _offen = (_m * (_r - _fertig1209)) // _r
            if _offen > 0:
                aus[_t] = _offen
        return aus

    @staticmethod
    def eigenbau_offen_der_halter(settings, exclude_plan_id, mit_eigenem=False):
        """{type_id: Stueck} - Summe des offenen Eigenbaus aller Plaene,
        deren Anspruch DIESEM Plan abgezogen wird; je Plan gedeckelt auf
        seinen Anspruch (ein Batch-Ueberschuss entlastet niemanden).
        `mit_eigenem`: der eigene Plan zaehlt mit (wenn auch sein Anspruch
        in der Warnung mitzaehlt). Dieselbe Auswahl wie der Abzug:
        `_reservierende_plaene`."""
        aus = {}

        def _dazu(rm, p):
            for _t, _q in (MainWindowHelpers.eigenbau_offen(p) or {}).items():
                _n = min(int((rm or {}).get(_t, 0) or 0), int(_q))
                if _n > 0:
                    aus[_t] = aus.get(_t, 0) + _n
        for _lab, _rm, _p in MainWindowHelpers._reservierende_plaene(
                settings, exclude_plan_id, mit_plan=True):
            _dazu(_rm, _p)
        if mit_eigenem and exclude_plan_id is not None:
            for _p in (settings or {}).get("bau_saved_plans", []) or []:
                if _p.get("id") == exclude_plan_id and _p.get("reserve"):
                    _dazu(MainWindowHelpers.plan_anspruch_mitlaufend(_p), _p)
                    break
        return aus

    @staticmethod
    def reservierung_je_item(settings, exclude_plan_id):
        """{type_id: [(Plan-Name, Menge), ...]} - WER haelt wie viel, je Item,
        groesster Halter zuerst.

        NUTZER 11.10.2026 ("da steht doch ich habe 270 Weapon Tech und ich
        brauche 10 ... Keine anderen plaene erheben anspruch darauf per
        reservation. und dennoch soll ich 10 kaufen? warum"). GEMESSEN an
        seiner settings.json: doch - Riggs 1 (#3) beansprucht 826 Stueck,
        MulitPlan Caldari 20; zusammen 846 bei 270 im Hangar, also bekommt
        Hangar Cleaner (#5) nichts. Die Zeile sagte aber nur "reserved by
        other plans", und der Tooltip nannte ALLE reservierenden Plaene ohne
        Mengen - eine Behauptung, die der Nutzer nicht nachpruefen kann und
        deshalb zu Recht nicht glaubt.

        Gefiltert wird mit DERSELBEN Schleife wie `_reserved_by_other_plans`
        (Rang, Buendel-Mitglieder, Schloss, Anspruch) - diese Funktion
        wiederholt sie bewusst NICHT nach eigenen Regeln, sondern ruft je
        Plan dieselbe Summe ab, die auch abgezogen wird (Regel 9). Reine
        Anzeige: sie aendert keine Menge."""
        out = {}
        for _lab, rm in MainWindowHelpers._reservierende_plaene(
                settings, exclude_plan_id):
            for t, q in rm.items():
                q = int(q or 0)
                if q > 0:
                    out.setdefault(int(t), []).append((_lab, q))
        for t in out:
            out[t].sort(key=lambda x: (-x[1], x[0]))
        return out

    @staticmethod
    def reservierung_text(halter, trenner=", "):
        """"Riggs 1: 826, Caldari: 20" - EINE Formatstelle fuer Zeile und
        Tooltip, damit beide dasselbe sagen (Regel 9). Leere Liste -> ""."""
        return trenner.join(
            f"{_n}: {int(_q):,}".replace(",", "'") for _n, _q in (halter or []))

    # AB WANN DAS DATENALTER GENANNT WIRD (emm560): unter 5 Minuten ist der
    # ESI-Stand so frisch, wie er werden kann - die Zusatzangabe waere nur
    # Laerm. EINE Zahl fuer Bauplan-Kopf und Stock locations (Regel 9).
    ESI_ALTER_ZEIGEN_AB_S = 300

    @staticmethod
    def bestand_alter_text(alter_s):
        """"stock data 51 min old (ESI caches ~1 h)" - oder "" (unbekannt
        oder juenger als ESI_ALTER_ZEIGEN_AB_S).

        EINE Formatstelle fuer das ALTER DER DATEN (emm528 Stock locations,
        emm560 Bauplan-Kopf). Das Alter kommt aus dem Last-Modified-Header
        der Asset-Antwort (`esi.assets_age_seconds`) und ist etwas anderes
        als der Abruf-Zeitpunkt: CCP cacht /assets/ rund eine Stunde, ein
        Abruf "gerade eben" kann also 50 Minuten alte Daten liefern."""
        from ..sprache import t as _txt
        if alter_s is None:
            return ""
        try:
            alter_s = float(alter_s)
        except (TypeError, ValueError):
            return ""
        if alter_s < MainWindowHelpers.ESI_ALTER_ZEIGEN_AB_S:
            return ""
        return _txt("stock data {n} min old (ESI caches ~1 h)").format(
            n=int(alter_s // 60))

    @staticmethod
    def bestand_stand_text(info, jetzt=None, daten_ts=None):
        """Kopfzeile fuer den Bauplan: wann hat sich der ESI-Bestand zuletzt
        WIRKLICH geaendert - und wann wurde zuletzt nachgesehen.

        NUTZER-WUNSCH (Sitzung 8): "ich will oben im Bauplan sehen, wann die
        letzte erfolgreiche ESI-Aktualisierung war, die Veraenderungen
        festgestellt hat. Das ist wichtig fuer mich."

        Der Unterschied ist der ganze Punkt: `checked_at` heisst nur "ESI hat
        geantwortet", `changed_at` heisst "der Bestand war danach ein anderer".
        Beides steht da, sonst haelt man einen frischen Abruf faelschlich fuer
        eine frische Bestandsaenderung.

        `erstaufzeichnung=True` -> es gab noch keinen Vergleichsstand. Dann
        wird NICHT "zuletzt geaendert" behauptet, sondern ehrlich gesagt, dass
        die Aufzeichnung hier erst beginnt (Arbeitsregel 6: lieber markieren
        als etwas vortaeuschen).
        """
        import time as _t
        from ..sprache import t as _txt      # `t` ist hier kein Name, aber klarer
        jetzt = _t.time() if jetzt is None else jetzt

        def _wann(ts):
            if not ts:
                return None
            alter = max(0.0, jetzt - float(ts))
            uhr = _t.strftime("%d.%m.%Y %H:%M", _t.localtime(float(ts)))
            if alter < 90:
                return uhr + " " + _txt("(just now)")
            if alter < 3600:
                return uhr + " " + _txt("({n} min ago)").format(n=int(alter // 60))
            if alter < 86400:
                return uhr + " " + _txt("({n} h ago)").format(n=int(alter // 3600))
            return uhr + " " + _txt("({n} d ago)").format(n=int(alter // 86400))

        if not info or not info.get("checked_at"):
            return _txt("Stock (ESI): no fetch yet in this installation")
        geprueft = _wann(info.get("checked_at"))
        if info.get("erstaufzeichnung"):
            kopf = _txt("Stock (ESI): last checked {checked} \u00b7 changes are "
                        "recorded from now on").format(checked=geprueft)
        else:
            geaendert = _wann(info.get("changed_at"))
            if not geaendert:
                kopf = _txt("Stock (ESI): last checked {checked}").format(
                    checked=geprueft)
            else:
                kopf = _txt("Stock (ESI): last detected change {changed} "
                            "\u00b7 last checked {checked}").format(
                                changed=geaendert, checked=geprueft)
        # DAS ALTER DER DATEN DAZU (emm560, Nutzer 15.10.2026: er hatte
        # Material gekauft, der Plan sah es nicht, die Zeile sagte "last
        # checked 21:13 (just now)" - es sah nach einem Rechenfehler aus und
        # kostete eine Dreiviertelstunde). "(just now)" stimmt nur fuer "MoMa
        # hat gefragt"; ESI liefert bis zu einer Stunde alte Daten.
        # `daten_ts` = Zeitpunkt, bis zu dem ESI den Bestand gesehen hat
        # (`_bd_esi_stock_ts`, aeltester Charakter - Regel 3). Gerechnet wird
        # gegen DIESELBE Uhr wie oben (`jetzt`).
        if daten_ts is not None:
            try:
                _zus = MainWindowHelpers.bestand_alter_text(
                    max(0.0, jetzt - float(daten_ts)))
            except (TypeError, ValueError):
                _zus = ""
            if _zus:
                kopf = kopf + " \u00b7 " + _zus
        return kopf

    @staticmethod
    def bestand_kurz_text(info, jetzt=None, daten_ts=None):
        """Dieselbe Auskunft in einer kurzen Zeile mit Uhrzeit (emm1789).

        NUTZER 28.12.2026: "nutze im Bauplan den Platz zwischen Endproducts
        button und Tools button fuer die Anzeige des letzten ESI Abrufs mit
        gezeigter aenderung ... finde einen guten namen, und zeige die Uhrzeit
        nebenan". Der ganze Satz (`bestand_stand_text`) steht im Tooltip.

        "EVE data from" statt "last checked": `checked_at` ist seit emm797 der
        Stand der DATEN, nicht der Abruf - in seinem Bild stand "last change
        13:40 (just now), last checked 12:46", als haette MoMa vor der
        Aenderung nachgesehen. `daten_ts` (aeltester Charakter) geht vor.
        """
        import time as _t
        from . import theme
        from ..sprache import t as _txt
        jetzt = _t.time() if jetzt is None else jetzt

        def _uhr(ts):
            z = _t.localtime(float(ts))
            heute = _t.localtime(jetzt)[:3] == z[:3]
            return _t.strftime("%H:%M" if heute else "%d.%m. %H:%M", z)

        def _paar(name, wert, farbe):
            return (f'<span style="color:{theme.MUTED};">{name}</span>&nbsp; '
                    f'<b style="color:{farbe};">{wert}</b>')
        if not info or not info.get("checked_at"):
            return _paar(_txt("Last stock change"), "\u2013", theme.TEXT)
        stand = _paar(_txt("EVE data from"),
                      _uhr(daten_ts or info["checked_at"]), theme.TEXT)
        if info.get("erstaufzeichnung") or not info.get("changed_at"):
            return stand
        return (_paar(_txt("Last stock change"), _uhr(info["changed_at"]),
                      theme.CYAN) + " &nbsp;\u00b7&nbsp; " + stand)

    # ---------------------------------------------------------------- #
    # UNTERBIETEN AM AKTIVEN HUB (Nutzer-Wunsch, Sitzung 8)
    # ---------------------------------------------------------------- #
    @staticmethod
    def naechster_tick_darunter(preis):
        """Naechster GUELTIGER EVE-Orderpreis unter `preis` - oder None, wenn
        es keinen gibt.

        EVE erlaubt seit "Broker Relations" nur noch **vier signifikante
        Stellen**; das alte 0,01-Unterbieten ist ungueltig und wuerde vom
        Spiel weggerundet. Die Schrittweite haengt von der Zehnerpotenz ab und
        WECHSELT an der Potenzgrenze - genau dort liegt die Falle:
        ueber 1'000'000 sind es 1'000er-Schritte, direkt darunter 100er.
        Gegenprobe gegen CCPs eigene Beispielliste:
        1'002'000 - 1'001'000 - 1'000'000 - 999'900 - 999'800 - 999'700.

        Untergrenze bleibt 0,01 ISK. Bei sehr billigen Items waeren vier
        signifikante Stellen FEINER als das - dort wird auf 0,01 begrenzt.
        Kann nicht mehr unterboten werden (Preis schon bei 0,01), gibt es
        None zurueck: lieber ehrlich melden als stillschweigend GLEICHziehen,
        denn bei Preisgleichheit steht die aeltere Order vorn.
        """
        import math
        try:
            p = float(preis)
        except (TypeError, ValueError):
            return None
        if p <= 0.01:
            return None
        d = math.floor(math.log10(p))
        tick = 10.0 ** (d - 3)
        stufe = math.floor(round(p / tick, 9)) * tick
        if stufe < p - 1e-9:
            # `preis` lag zwischen zwei Stufen (Altbestand: bestehende Orders
            # durften ihre krummen Preise behalten) - die naechste gueltige
            # Stufe darunter genuegt bereits zum Unterbieten.
            kand = stufe
        else:
            if abs(p - 10.0 ** d) < 1e-9:
                tick = 10.0 ** (d - 4)     # Potenzgrenze: darunter feiner
            kand = p - tick
        # ABWAERTS runden, nicht kaufmaennisch: round() koennte den Wert
        # wieder auf den Ausgangspreis heben und wir stuenden nur gleichauf.
        kand = math.floor(kand * 100.0 + 1e-6) / 100.0
        if kand < 0.01:
            kand = 0.01
        if kand >= p:
            kand = math.floor((p - 0.01) * 100.0 + 1e-6) / 100.0
        return kand if 0.01 <= kand < p else None

    @staticmethod
    def naechster_tick_ab(preis):
        """Kleinster GUELTIGER EVE-Orderpreis >= `preis` (emm926) - das
        Gegenstueck zu `naechster_tick_darunter`, AUFgerundet (Regel 3:
        ein Mindestgewinn darf nie durch Rundung unterschritten werden).
        Vier signifikante Stellen, Untergrenze 0,01 ISK. None bei <= 0."""
        import math
        try:
            p = float(preis)
        except (TypeError, ValueError):
            return None
        if p <= 0:
            return None
        d = math.floor(math.log10(p))
        tick = max(10.0 ** (d - 3), 0.01)
        kand = math.ceil(round(p / tick, 9)) * tick
        kand = math.ceil(round(kand * 100.0, 6)) / 100.0
        return kand

    @staticmethod
    def min_gewinn_preis(basis, gebuehr_anteil, min_pct):
        """Niedrigster gueltiger Sell-Preis, bei dem nach Steuer+Broker
        mindestens `min_pct` % auf `basis` bleiben (emm926, Nutzer
        14.11.2026: "wenn ich loss status habe ... einen Preis ins
        clipboard, sodass ich mindestens 5% gewinn mache").
        Preis = basis x (1 + min_pct/100) / (1 - Gebuehren), AUFgerundet
        auf einen gueltigen EVE-Preis. `basis` ist der Einstand je Stueck
        MIT den schon bezahlten Relist-Gebuehren (wie `marge_neu`).
        None, wenn keine Basis da ist oder die Gebuehren >= 100 %."""
        try:
            b = float(basis)
            g = float(gebuehr_anteil)
            m = float(min_pct)
        except (TypeError, ValueError):
            return None
        if b <= 0 or g >= 1.0:
            return None
        return MainWindowHelpers.naechster_tick_ab(b * (1 + m / 100.0) / (1 - g))

    @staticmethod
    def preis_mit_aufschlag(preis, pct):
        """Kopierpreis fuer die Hangar-Liste (emm847, Nutzer: "Ich gebe
        also ein +15% dann kann ich alle Items in der Liste zu 15% ueber
        Jita sell kopiert bekommen, gebe ich ein -15% bekomme ich alles
        15% unter jita Sell (oder halt oben gewaehlter hub)").

        pct == 0  -> das klassische Ein-Tick-Unterbieten (unveraendert).
        pct != 0  -> bester Sell x (1 + pct/100), dann ABGERUNDET auf den
        naechsten gueltigen EVE-Preis (vier signifikante Stellen, wie in
        naechster_tick_darunter begruendet). Abrunden in BEIDE
        Richtungen: bei +15 % wird es nie teurer als gewollt, bei -15 %
        bleibt der Preis sicher UNTER der Marke - die Richtung, in der
        man lieber einen Tick verschenkt als drueber zu liegen.
        None, wenn kein gueltiger Preis herauskommt (unter 0,01 ISK) -
        die Zeile wird dann zur sichtbaren "?"-Platzhalterzeile.
        """
        import math
        if not pct:
            return MainWindowHelpers.naechster_tick_darunter(preis)
        try:
            p = float(preis) * (1.0 + float(pct) / 100.0)
        except (TypeError, ValueError):
            return None
        if p < 0.01:
            return None
        d = math.floor(math.log10(p))
        tick = 10.0 ** (d - 3)
        stufe = math.floor(round(p / tick, 9)) * tick
        return max(0.01, round(stufe, 2))

    @staticmethod
    def unterbieten_liste(zeilen, sell_min_map, tick_fn):
        """Aus (type_id|None, name) je Zeile die Preisliste bauen.

        Rueckgabe: (preise, notizen) - `preise` hat GENAU so viele Eintraege
        wie `zeilen`, in derselben Reihenfolge.

        DIE REIHENFOLGE IST DER GANZE PUNKT: der Nutzer tabbt die Preise in
        EVEs Verkaufsfenster durch. Faellt eine Zeile aus (Name unbekannt,
        kein Sell-Angebot, Preis nicht unterbietbar), MUSS trotzdem eine
        Zeile ausgegeben werden - sonst verrutscht alles darunter und er
        stellt hunderte Items zum falschen Preis ein. Ausfaelle bekommen
        deshalb eine sichtbare Platzhalterzeile, keine leere.
        """
        from ..sprache import t as _txt
        preise, notizen = [], []
        for tid, name in zeilen:
            if not tid:
                preise.append("?")
                notizen.append(_txt("{name}: name not recognised").format(name=name))
                continue
            sm = (sell_min_map or {}).get(tid)
            if not sm:
                preise.append("?")
                notizen.append(name + ": " + _txt("no sell offer at the hub"))
                continue
            neu = tick_fn(sm)
            if neu is None:
                preise.append("?")
                notizen.append(name + ": " + _txt("{p} cannot be undercut").format(p=f"{sm:.2f}"))
                continue
            preise.append(f"{neu:.2f}")
        return preise, notizen


# Wie lange ein gemerkter Klick einen Job noch an sich binden darf.
# BEGRUENDUNG statt runder Zahl: ein Job wird gestartet, kurz nachdem man
# die Run-Zahl kopiert hat - meist Sekunden, bei einem langen Runplaner-
# Abend auch Stunden. Sieben Tage sind grosszuegig genug, dass niemand
# seinen Fortschritt verliert, und eng genug, dass ein vergessener Klick
# von vorletzter Woche keinen fremden Job mehr schluckt. Die eigentliche
# Bremse ist ohnehin der Plan-Deckel, nicht die Zeit.
KLICK_FENSTER_SEK = 7 * 24 * 3600


def stufe_ist_reaktion(stage) -> bool:
    """Laeuft diese Runplaner-Stufe als REAKTION (ESI-Aktivitaet 9/11)?

    EINE WAHRHEIT FUER EINE REGEL (Befund 21.09.2026). Die Antwort stand
    zweimal im Code, und die zwei Fassungen waren verschieden:
      * `_fill_bauplan_schedule`:  stage.startswith("reaction") or
                                   stage == "unrefined"        - richtig
      * `_frozen_auto_checked`:    stage.startswith("reaction") - FALSCH

    Folge der falschen Fassung: die Stufe "unrefined" galt dort als
    FERTIGUNG, also wurde fuer sie ein Job mit activity_id == 1 verlangt.
    Unrefined-Reaktionen laufen aber als 9/11 - ihre gelieferten Jobs
    wurden deshalb NIE als Fortschritt erkannt. Die Zeilen blieben offen,
    egal wie oft man sie gebaut hat. Nutzer-Bild dazu: "ich muss staendig
    Reactions nachbauen".

    Gemessen: derselbe Job, einmal mit stage "reaction_1" (erkannt: 10 Runs)
    und einmal mit "unrefined" (erkannt: nichts).
    """
    _s = str(stage or "")
    return _s.startswith("reaction") or _s == "unrefined"


def jobs_fuer_zuordnung(geliefert, laufend, iso_ts):
    """Die ESI-Jobs im Format der Zuordnung (`job_zuordnen` ff.) - EINE
    Stelle fuer den Run planner und fuer `_klicks_aller_plaene` (emm1640).
    `geliefert` = Liste, `laufend` = {Item: [Jobs]}. Rein."""
    aus, da = [], set()
    for j in (geliefert or []):
        ts = iso_ts(j.get("start_date"))
        if j.get("job_id") is None or ts is None:
            continue              # Alt-Daten ohne job_id: nichts zu merken
        aus.append({"job_id": j.get("job_id"),
                    "product_type_id": j.get("product_type_id"),
                    "runs": j.get("runs"),
                    "activity_id": j.get("activity_id"),
                    "start_ts": ts,
                    "fertig_ts": iso_ts(j.get("completed_date"))})
        da.add(int(j["job_id"]))
    for j in [x for xs in (laufend or {}).values() for x in (xs or [])]:
        ts = iso_ts(j.get("start_date"))
        if j.get("job_id") is None or ts is None or int(j["job_id"]) in da:
            continue
        aus.append({"job_id": j.get("job_id"),
                    "product_type_id": j.get("product_type_id"),
                    "runs": j.get("runs"),
                    "activity_id": j.get("activity_id"),
                    "start_ts": ts, "fertig_ts": ts, "laeuft": True})
    return aus


def jobs_drin_von(frozen):
    """{job_id} der Jobs, deren Ausstoss schon im EINGEFRORENEN Bestand des
    Plans steckt (emm1647, gemerkt beim Einfrieren als `jobs_drin`). Der Plan
    hat ihre Ware bereits als "aus Bestand" abgezogen und seine Runs darum
    kleiner geplant - sie sind NIE Fortschritt dieses Plans.

    NACHGESTELLT: 10 Runs noetig, 5 laufen, einfrieren -> geplant 5. Wurden
    die 5 danach geliefert (ganz ohne Klick) oder waren sie angeklickt,
    galten die geplanten 5 als gebaut: 0 offen, Rohstoff nicht gekauft.
    Aeltere eingefrorene Plaene tragen das Feld nicht -> leer, wie bisher."""
    aus = set()
    for j in ((frozen or {}).get("jobs_drin") or ()):
        try:
            aus.add(int(j))
        except (TypeError, ValueError):
            continue
    return aus


def laufend_fortschritt(fenster, tid, runs, umstritten=()):
    """Wie viele LAUFENDE Runs zaehlen als Fortschritt dieses Plans?
    (emm1792) - EINE Stelle fuer Einkaufsliste, Run planner und Materials.

    EINGEFROREN: die Karte traegt nur eigene Jobs -> alle.
    NICHT EINGEFROREN: der Plan rechnet bei jedem Abruf neu, und die Ware der
    laufenden Jobs steckt dann schon im BESTAND - seine Runs sind nur noch der
    Rest. Dieselben Jobs zusaetzlich als erledigt zu zaehlen, zieht sie
    zweimal ab. NACHGESTELLT (Spaceballs 2, 28.12.2026): 60 noetig, 35 laufen,
    Plan baut 25 -> die 35 galten als "alle 25 fertig", die Vorstufen fielen
    weg, und auf der Einkaufsliste fehlte ihr ganzer Rohstoff (0 statt 300).
    Nur wenn der Bestand die Job-Ware NICHT enthaelt (ohne "Subtract
    assets"), sind sie weiter Fortschritt. Umstrittene Items: nie."""
    runs = int(runs or 0)
    if runs <= 0:
        return 0
    if fenster._jobs_karte_plan_gefiltert():
        return runs
    tid = int(tid)
    if tid in (umstritten or ()):
        return 0
    src = (getattr(fenster, "_bd_stock_src", None) or {}).get(tid) or {}
    if int(src.get("job", 0) or 0) > 0:
        return 0
    # Eingefroren ohne Schnappschuss: Lager und Jobs sind dort EINE Zahl.
    if (getattr(fenster, "_bd_frozen", None)
            and int((getattr(fenster, "_bd_pipeline_live", None)
                     or {}).get(tid, 0) or 0) > 0
            and ((getattr(fenster, "_bd_opts", None) or {})
                 .get("stock") or {}).get(tid)):
        return 0
    return runs


def lager_und_jobs(fenster, tid, besitz):
    """(im Hangar, in Jobs) - woraus die Zahl in "Owned" besteht (emm1792).
    Spaceballs 2: "owned: 34, but location shows only 9" - 25 davon steckten
    in laufenden Jobs, und nirgends stand es. `None`, wenn keine Job-Ware
    dabei ist."""
    tid = int(tid)
    jobs = int((getattr(fenster, "_bd_pipeline_live", None)
                or getattr(fenster, "_bd_virt_stock", None)
                or {}).get(tid, 0) or 0)
    if jobs <= 0 or int(besitz or 0) <= 0:
        return None
    src = (getattr(fenster, "_bd_stock_src", None) or {}).get(tid) or {}
    if src.get("src") == "manuell":             # emm1817: eingefuegt
        in_jobs = int(src.get("job", 0) or 0)
        return ((int(src.get("manual") or 0), in_jobs) if in_jobs > 0
                else None)
    if getattr(fenster, "_bd_frozen", None):
        da = (getattr(fenster, "_bd_live_stock", None) or {}).get(tid)
        if da is None:
            return None
        return max(0, int(da or 0) - jobs), jobs
    if int(src.get("job", 0) or 0) <= 0:
        return None
    # Was gerade zwischen zwei Charakteren unterwegs ist (emm1531), laeuft in
    # der Rechnung mit den Jobs - ein Job ist es nicht, es lag eben im Hangar.
    in_jobs = min(jobs, int(src.get("job", 0) or 0))
    return (int(src.get("esi", 0) or 0)
            + int(src.get("job", 0) or 0) - in_jobs), in_jobs


def sicherheit_faktor(sec):
    """Sicherheitsstatus eines Systems -> Rig-Faktor (1.0 High, 1.9 Low,
    2.1 Null/Wurmloch). None = unbekannt. EINE Stelle (emm1795): dieselbe
    Zeile stand viermal da, und zweimal wurde "unbekannt" still zu Highsec -
    ein Discord-Nutzer bekam so im Nullsec 22 h 55 m statt 16 h 37 m."""
    if sec is None:
        return None
    sec = float(sec)
    return 1.0 if sec >= 0.45 else (1.9 if sec > 0.0 else 2.1)


def sicherheit_gelesen(s) -> bool:
    """Kam die Sicherheit dieser Bau-Struktur von EVE, und zwar fuer das
    System, das jetzt eingetragen ist? (emm1795)"""
    sysid = (s or {}).get("system_id")
    return bool(sysid) and (s or {}).get("security_checked") == sysid


def sicherheit_eintragen(s, sysid, info) -> tuple:
    """EVEs Antwort in den Eintrag uebernehmen. -> (alter, neuer Faktor)
    oder None, wenn die Antwort keine Sicherheit nennt."""
    neu = sicherheit_faktor((info or {}).get("security"))
    if neu is None or not sysid:
        return None
    alt = float(s.get("security", 1.0) or 1.0)
    s["system_id"] = int(sysid)
    s["security"] = neu
    s["security_checked"] = int(sysid)
    if not str(s.get("system") or "").strip():
        s["system"] = info.get("name") or ""
    return alt, neu


def besitz_zelle(besitz, teile, kurz):
    """Text der Zelle "Owned" (emm1793, Nutzer 28.12.2026: "wie machen wir eine
    gute Loesung die nicht noch mehr knoepfe und verwirrung bringt?"):
    "34 (25 in jobs)" statt nur 34 - erst die ganze Zahl, sonst muss man
    selbst addieren, um auf "Missing" zu kommen (Nutzer, emm1794: "was
    versteht sogar ein Anfaenger?"). `teile` aus `lager_und_jobs`. Geht die Summe
    nicht auf (der eingefrorene Plan haelt mehr fest, als heute da ist), bleibt
    es bei der einen Zahl - nie eine Rechnung, die nicht stimmt."""
    from ..sprache import t
    if not teile or teile[1] <= 0 or teile[0] + teile[1] != int(besitz or 0):
        return kurz(int(besitz or 0))
    if teile[0] <= 0:
        return t("{n} (all in jobs)").format(n=kurz(teile[1]))
    return t("{n} ({j} in jobs)").format(n=kurz(int(besitz)), j=kurz(teile[1]))


def fehlt_zelle(menge, bauen, kaufen, kurz):
    """Text der Spalte "Missing" (emm1794): "26 to build" / "312 to buy". Eine
    blosse "26" klang nach Einkaufen, obwohl der Plan sie selbst baut. Das
    Wort steht NUR da, wenn die Zahl der Spalte genau die Menge ist, die der
    Status zum Bauen oder zum Kaufen nennt - teils/teils bleibt die Zahl."""
    from ..sprache import t
    menge = int(menge or 0)
    if menge <= 0:
        return "\u2013"
    if bauen is not None and int(bauen) == menge and not int(kaufen or 0):
        return t("{n} to build").format(n=kurz(menge))
    if kaufen is not None and int(kaufen) == menge and not int(bauen or 0):
        return t("{n} to buy").format(n=kurz(menge))
    return kurz(menge)


def jobs_im_tooltip(jobs, ausstoss, namen, in_jobs, jetzt=None, hoechstens=8):
    """WER BAUT ES, WO, BIS WANN? (emm1793, Wunsch von Spaceballs 2.) Zeilen
    fuer den Tooltip von "Owned": je Charakter und Ort eine, die naechste
    fertige zuerst. UHRZEIT statt Restzeit: der Tooltip entsteht beim Fuellen
    der Tabelle - eine Restzeit waere eine Stunde spaeter falsch."""
    import time as _tm
    from datetime import datetime as _dt
    from .. import esi as _esi
    from ..sprache import t
    jetzt = _tm.time() if jetzt is None else float(jetzt)
    gruppen, summe = {}, 0
    for j in jobs or []:
        # dieselben Jobs wie `_virtual_stock`: 'paused' zaehlt dort nicht mit
        if (j.get("activity_id") not in (None, 1, 9, 11)
                or j.get("status") not in ("active", "ready")):
            continue
        menge = int(j.get("runs") or 0) * max(1, int(ausstoss or 1))
        if menge <= 0:
            continue
        try:
            ende = _dt.fromisoformat(
                str(j.get("end_date")).replace("Z", "+00:00")).timestamp()
        except (TypeError, ValueError):
            ende = None
        fertig = (j.get("status") == "ready" or _esi.job_is_finished(j)
                  or (ende is not None and ende <= jetzt))
        wer = str(j.get("char") or "?")
        if j.get("installer"):
            wer += f" ({j['installer']})"
        g = gruppen.setdefault((wer, j.get("ort"), fertig), [0, None])
        g[0] += menge
        summe += menge
        if ende is not None:
            g[1] = ende if g[1] is None else max(g[1], ende)
    zeilen = []
    for (wer, ort, fertig), (menge, ende) in sorted(
            gruppen.items(), key=lambda x: (not x[0][2], x[1][1] or 0, x[0][0])):
        teile = [f"{menge:,}".replace(",", "'"), wer]
        try:
            _name = (namen or {}).get(int(ort)) if ort else None
        except (TypeError, ValueError):
            _name = None
        if _name:
            teile.append(str(_name))
        if fertig:
            teile.append(t("ready to deliver"))
        elif ende is not None:
            _z = _tm.localtime(ende)
            _heute = _tm.localtime(jetzt)[:3] == _z[:3]
            teile.append(t("done at {z}").format(
                z=_tm.strftime("%H:%M" if _heute else "%d.%m. %H:%M", _z)))
        zeilen.append("  \u00b7 " + " \u00b7 ".join(teile))
    aus = zeilen[:hoechstens]
    if len(zeilen) > hoechstens:
        aus.append("  " + t("\u2026 and {n} more").format(
            n=len(zeilen) - hoechstens))
    rest = int(in_jobs or 0) - summe
    if rest > 0:
        # `_virtual_stock` zaehlt sonst nur noch das eben Abgelieferte
        aus.append("  \u00b7 " + t(
            "{n} just delivered, EVE has not updated the hangar yet").format(
                n=f"{rest:,}".replace(",", "'")))
    return aus


def mit_tx_merker(fn):
    """Huelle um `_recompute` (emm1657): die Transaktionen werden in diesem
    Durchgang EINMAL gelesen (`_tx_lesen`) - danach gilt der Merker nicht
    mehr, auch nicht nach einem Fehler."""
    import functools

    @functools.wraps(fn)
    def _huelle1657(self, *a, **k):
        self._tx_merk1657 = {}
        try:
            return fn(self, *a, **k)
        finally:
            self._tx_merk1657 = None
    return _huelle1657


def mit_bestand_merker(selbst, fn):
    """`fn` so verpacken, dass `_bd_echter_bestand` waehrenddessen nur einmal
    rechnet (emm1655).

    GEMESSEN 25.12.2026 an "All 4 Mainfaction Ships" (eingefroren,
    reserviert): ein Neurechnen rief den Bestand 193-mal ab, jedes Mal mit
    demselben Ergebnis - 12,2 von 17,3 s, das Fenster hing so lange.

    DER MERKER LEBT NUR IN DIESEM AUFRUF: danach ist er weg, auch nach einer
    Ausnahme - kein alter Stand ueberlebt ein Neurechnen. Und er gilt nur,
    solange sich NICHTS geaendert hat, wovon der Bestand abhaengt
    (`_bestand_kennung`). Verschachtelte Aufrufe teilen sich den aeusseren.

    Die Huelle traegt KEINE Parameter: sonst schiebt ein Qt-Signal sein
    `checked` hinein (Falle in CLAUDE.md)."""
    def _einmal1655():
        if getattr(selbst, "_bd_bestand_merk", None) is not None:
            return fn()
        from .. import industry, store
        selbst._bd_bestand_merk = {}
        industry.mengen_merken(True)            # emm1842
        try:
            with store.lesen_merken():          # emm1871
                return fn()
        finally:
            selbst._bd_bestand_merk = None
            industry.mengen_merken(False)
    return _einmal1655


def bestand_einmal(methode):
    """Dasselbe fuer eine Fenster-Methode, als Dekorator (emm1655)."""
    import functools

    @functools.wraps(methode)
    def _huelle(self, *a, **k):
        return mit_bestand_merker(self, lambda: methode(self, *a, **k))()
    return _huelle


def _werte_text(x):
    """Der Inhalt von `x` als Bytes: gleiche Bytes = gleiche Werte. `pickle`
    statt `repr` (emm1871): 1'776-mal je Oeffnen, eine halbe Sekunde im
    Fenster. Umgekehrt gilt es NICHT (gleiche Werte koennen einmal andere
    Bytes geben) - nur dort nehmen, wo "ungleich" bloss heisst: neu rechnen."""
    try:
        return pickle.dumps(x, 5)
    except Exception:
        return repr(x)


def plan_kennung(p, text=repr):
    """Alles an einem gespeicherten Plan, was seinen Anspruch aendern kann
    (emm1655) -> (Text, [grosse Teile]). Die grossen Karten des
    Einfrierens werden nie an Ort und Stelle geaendert, nur ersetzt - fuer
    sie genuegt "ist es noch dasselbe Ding". Bewusst eine AUSSCHLUSS-Liste:
    ein neues Feld zaehlt von selbst mit (hoechstens einmal zu oft
    gerechnet, nie mit altem Stand)."""
    p = p or {}
    fz = p.get("frozen") or {}
    klein = {k: v for k, v in p.items()
             if k not in ("frozen", "planer_eingabe", "forschung_eingabe",
                          "merge_von", "einkauf_stand", "fenster_stand")}
    fz_klein = {k: v for k, v in fz.items()
                if k not in ("plan_snapshot", "prices", "adjusted",
                             "cost_idx", "stock")}
    return text((klein, fz_klein)), [fz.get("plan_snapshot"), fz.get("stock")]


def ohne_jobs(jobs, ids):
    """`jobs` ohne die Jobs mit einer der `ids`. Rein."""
    if not ids:
        return list(jobs or [])
    aus = []
    for j in (jobs or []):
        try:
            if int(j.get("job_id")) in ids:
                continue
        except (TypeError, ValueError):
            pass
        aus.append(j)
    return aus


def jobs_drin_beim_einfrieren(gezaehlt, plan, fremd=()):
    """Welche Jobs stecken im Bestand, mit dem dieser Plan gerade gerechnet
    hat? (emm1647) `gezaehlt` = {job_id: {"pid"}} der Bestandsrechnung
    (laufend, fertig, frisch abgeliefert), `plan["stock_used"]` = was der
    Plan wirklich aus Bestand nahm (Endprodukte nie), `fremd` = Items, deren
    Pipeline vorher herausfiel (ein anderer Plan baut sie auch). Rein."""
    genutzt = set()
    for t, q in ((plan or {}).get("stock_used") or {}).items():
        try:
            if float(q or 0) > 0:
                genutzt.add(int(t))
        except (TypeError, ValueError):
            continue
    genutzt -= {int(t) for t in (fremd or ())}
    aus = set()
    for jid, d in (gezaehlt or {}).items():
        try:
            if int(d["pid"]) in genutzt:
                aus.add(int(jid))
        except (KeyError, TypeError, ValueError):
            continue
    return sorted(aus)


def jobs_nach_stand(jobs_by_char, assets_meta, iso_ts, rueckfall=None,
                    orte=None):
    """{job_id} der Jobs, die NACH dem Hangar-Stand ihres Besitzers gestartet
    wurden: im Spiel ist ihr Material weg, EVEs Hangar-Liste zeigt es noch
    (emm1647). Je Charakter bzw. Corp gegen DESSEN Stand - die Hangars
    werden zu verschiedenen Zeiten erneuert. `rueckfall` = Stand, wenn der
    eigene unbekannt ist (None -> der Job zaehlt nicht). `orte` = gezaehlte
    Bauorte; ein Job, der nachweislich woanders laeuft, nahm sein Material
    nicht aus dem gezaehlten Bestand. Rein."""
    aus = set()
    _orte = {int(o) for o in (orte or ())}
    for wer, jobs in (jobs_by_char or {}).items():
        try:
            stand = (assets_meta or {}).get(int(wer)) or rueckfall
        except (TypeError, ValueError):
            stand = rueckfall
        if not stand:
            continue
        for j in (jobs or []):
            start = iso_ts(j.get("start_date"))
            if j.get("job_id") is None or start is None \
                    or start <= float(stand):
                continue
            _wo = {int(j[k]) for k in ("facility_id", "station_id",
                                       "location_id") if j.get(k)}
            if _orte and _wo and not (_wo & _orte):
                continue
            aus.add(int(j["job_id"]))
    return aus


def job_ware(jobs_by_char, product_to_bp, assets_meta, jobs_meta, iso_ts,
             fertig_fn):
    """WAS IN DEN JOBS STECKT - (Ware {Item: Stueck}, je Job {job_id: {"pid",
    "q", "art", "ts", "jobs_ts"}}, fertig, frisch abgeliefert, laufend,
    Stueck). Aus dem Bestands-Abruf des Bauplans herausgeloest (emm1869),
    damit der stille Plan dieselbe Zahl bekommt.

    Gezaehlt wird, was der Hangar noch nicht zeigt: laufende und fertige Jobs
    und Ablieferungen NACH dem Hangar-Stand ihres Besitzers. ESI-Falle (s.
    `esi.job_is_finished` = `fertig_fn`): fertige, nicht abgeholte Jobs melden
    weiter "active". 'paused' zaehlt nicht. Rein."""
    virt, je = {}, {}
    n_ready = n_fresh = n_running = units = 0
    for cid, jobs in (jobs_by_char or {}).items():
        asset_ts = (assets_meta or {}).get(int(cid))
        for j in jobs or ():
            st, pid = j.get("status"), j.get("product_type_id")
            runs = int(j.get("runs") or 0)
            if st == "active" and fertig_fn(j):
                st = "ready"
            if not pid or runs <= 0 or st not in ("ready", "delivered",
                                                  "active"):
                continue
            # (emm1582) aus einer ALTEN Jobliste: vielleicht schon
            # abgeliefert - nie doppelt zaehlen.
            if (st == "ready" and j.get("alt_stand")
                    and not alt_job_zaehlt(iso_ts(j.get("end_date")),
                                           asset_ts)):
                continue
            bp = product_to_bp.get(pid)
            out_qty = int(bp[2]) if bp else 0
            if out_qty <= 0:
                continue
            if st == "delivered":
                ende = iso_ts(j.get("completed_date"))
                if ende is None or not asset_ts or ende <= asset_ts:
                    continue
                n_fresh += 1
            elif st == "active":
                n_running += 1
            else:
                n_ready += 1
            q = runs * out_qty
            virt[int(pid)] = virt.get(int(pid), 0) + q
            units += q
            # (emm1585) was mitzaehlt, je Job - damit dasselbe Stueck nicht
            # im Hangar UND im Job zaehlt.
            if j.get("job_id") is not None:
                je[str(j["job_id"])] = {
                    "pid": int(pid), "q": q,
                    "art": {"active": "active",
                            "delivered": "fresh"}.get(st, "ready"),
                    "ts": iso_ts(j.get("completed_date") if st == "delivered"
                                 else j.get("end_date")),
                    "jobs_ts": (jobs_meta or {}).get(int(cid))}
    return virt, je, n_ready, n_fresh, n_running, units


def zuordnung_ts(start_ts, seit_ts):
    """Ab wann der BESTAND den Verbrauch eines Jobs zeigt: ab seinem START
    (emm1640) - oder None (= jetzt), wenn er vor dem Einfrieren lag oder
    unbekannt ist.

    Vorher stand hier immer der Moment, in dem MoMa den Job ZUORDNETE. Der
    Plan hielt das verbrauchte Material dann bis zum naechsten Bestand fest
    (EVE: bis zu 1 h), obwohl der vorliegende es schon nicht mehr zeigte -
    und ein anderer Plan verlangte es nach. Rein."""
    try:
        s = float(start_ts)
        return s if seit_ts is not None and s >= float(seit_ts) else None
    except (TypeError, ValueError):
        return None


def job_zuordnen(jobs, klicks, vergeben, plan_id, plan_runs,
                 fenster_sek=KLICK_FENSTER_SEK, fremde_klicks=None):
    """Welche ESI-Jobs gehoeren DIESEM Plan - belegt durch deine Klicks?

    DIE LOGIK, und sie ist bewusst herum (Skizze 21.09.2026, Punkt 2.1):

        ESI belegt, DASS gebaut wurde. Der Klick belegt, FUER WEN.

    Ein Klick allein bewirkt hier gar nichts. Er wird erst wirksam, wenn ESI
    einen Job mit demselben Item und derselben Run-Zahl meldet, der NACH dem
    Klick gestartet wurde. Ein Fehlklick kann deshalb nichts kaputtmachen -
    ohne passenden Job bleibt er folgenlos. (Meine erste Fassung im Gespraech
    nannte den Klick selbst den Beweis; das war falsch - man kann kopieren
    und den Job dann doch nicht starten.)

    EIN KLICK ORDNET DIE ZEILE ZU, NICHT EINEN JOB (Skizze 2.2): bei "6 x 375"
    klickt man EINMAL und startet SECHS Jobs. Der Klick wird deshalb nicht
    verbraucht. Die Bremse ist der DECKEL: zugeordnet wird nur, solange die
    bereits vergebenen Runs dieses Items unter den Plan-Runs bleiben - wie in
    `delivered_sicher`.

    SCHON VERGEBENE JOBS BLEIBEN, WO SIE SIND. `vergeben` ist {job_id:
    plan_id} ueber ALLE Plaene; ein Job darin wird uebersprungen, egal zu wem
    er gehoert. Genau das macht die Zuordnung stabil: sie wird einmal
    getroffen und nicht bei jedem Abruf neu gewuerfelt.

    AKTIVITAET MUSS PASSEN (wie in `_frozen_auto_checked`): eine Reaktion
    (9/11) darf keine Fertigungs-Zeile abrechnen und umgekehrt.

    Eingaben sind einfache Datentypen, damit das hier ohne Fenster und ohne
    ESI pruefbar bleibt:
      jobs    [{job_id, product_type_id, runs, activity_id, start_ts}]
      klicks  [{tid, runs, ts, reaktion}]
      plan_runs {tid: geplante Runs}   - der Deckel
    Rueckgabe: {job_id: (type_id, runs)} - die neu zuzuordnenden Jobs.

    DER LETZTE KLICK VOR DEM JOBSTART GEWINNT (Nutzer 28.09.2026, "ja alles
    bauen"): `fremde_klicks` sind die Klicks der ANDEREN Plaene. Hat dort
    jemand dasselbe Item mit derselben Run-Zahl SPAETER (aber noch vor dem
    Start) geklickt, gehoert der Job dem anderen Plan - vorher bekam ihn
    der Plan, den man zuerst oeffnete.
    """
    if not jobs or not klicks or plan_id is None:
        return {}
    _fremd = []
    for k in (fremde_klicks or []):
        try:
            _fremd.append((int(k["tid"]), int(k["runs"]), float(k["ts"]),
                           bool(k.get("reaktion"))))
        except (KeyError, TypeError, ValueError):
            continue
    _pr = {int(t): int(r or 0) for t, r in (plan_runs or {}).items()}
    # Runs, die dieser Lauf dem Item schon zugeteilt hat - gegen den Deckel.
    # Was FRUEHERE Laeufe zugeteilt haben, steckt in `vergeben`: jene Jobs
    # werden unten uebersprungen, ihre Runs koennen also nicht doppelt
    # zaehlen.
    _schon = {}
    _klicks = []
    for k in (klicks or []):
        try:
            _klicks.append((int(k["tid"]), int(k["runs"]), float(k["ts"]),
                            bool(k.get("reaktion"))))
        except (KeyError, TypeError, ValueError):
            continue
    if not _klicks:
        return {}
    aus = {}
    # Aelteste Jobs zuerst: wer zuerst gebaut wurde, bekommt den Deckel-Platz.
    # Ohne feste Reihenfolge waere das Ergebnis von der Listenfolge abhaengig
    # und damit nicht reproduzierbar - dieselbe Regel wie in
    # `reprocess.plane_erz_einkauf` (deterministisch, nicht "wie es kommt").
    def _sk(j):
        try:
            return (float(j.get("start_ts") or 0), int(j.get("job_id") or 0))
        except (TypeError, ValueError):
            return (0.0, 0)
    for j in sorted(jobs or [], key=_sk):
        try:
            jid = int(j["job_id"])
            tid = int(j["product_type_id"])
            runs = int(j.get("runs") or 0)
        except (KeyError, TypeError, ValueError):
            continue
        if runs <= 0 or jid in (vergeben or {}) or jid in aus:
            continue
        akt = j.get("activity_id")
        ist_reaktion = akt in (9, 11)
        if akt not in (1, 9, 11):
            continue
        try:
            jts = float(j.get("start_ts") or 0)
        except (TypeError, ValueError):
            continue
        # DECKEL: nicht mehr Runs zuordnen, als der Plan fuer dieses Item hat.
        _grenze = _pr.get(tid, 0)
        if _grenze <= 0:
            continue
        if _schon.get(tid, 0) + runs > _grenze:
            continue
        _mein = None
        for k_tid, k_runs, k_ts, k_reaktion in _klicks:
            if k_tid != tid or k_runs != runs:
                continue
            if k_reaktion != ist_reaktion:
                continue
            # Der Job muss NACH dem Klick gestartet sein - ein Klick kann
            # nichts belegen, was vorher schon lief.
            if jts < k_ts or jts - k_ts > float(fenster_sek):
                continue
            _mein = k_ts if _mein is None else max(_mein, k_ts)
        if _mein is None:
            continue
        if any(f_tid == tid and f_runs == runs and f_re == ist_reaktion
               and _mein < f_ts <= jts
               for f_tid, f_runs, f_ts, f_re in _fremd):
            continue          # ein anderer Plan hat danach geklickt
        aus[jid] = (tid, runs)
        _schon[tid] = _schon.get(tid, 0) + runs
    return aus


def job_umstritten(tid, start_ts, umstritten, umstritten_seit=None):
    """Ist DIESER Job umstritten - nicht nur sein Item?

    Ein Item ist umstritten, wenn ein anderer offener Plan es beansprucht.
    Ein JOB ist es nur, wenn so ein Plan beim Start des Jobs schon
    eingefroren war (`umstritten_seit` = fruehester Einfrier-Zeitpunkt je
    Item). Ohne `umstritten_seit`, ohne Startzeit oder ohne Eintrag fuer
    das Item bleibt es bei der Item-Regel - lieber einmal zu viel fragen
    als einen fremden Job anrechnen (Regel 3).
    """
    try:
        _t = int(tid)
    except (TypeError, ValueError):
        return True
    if _t not in {int(x) for x in (umstritten or set())}:
        return False
    if not umstritten_seit or _t not in umstritten_seit or start_ts is None:
        return True
    try:
        return float(umstritten_seit[_t]) <= float(start_ts)
    except (TypeError, ValueError):
        return True


def job_zuordnen_eindeutig(jobs, plan_runs, is_react, vergeben, umstritten,
                           seit_ts, umstritten_seit=None):
    """STUFE C: Jobs, die NUR dieser Plan gebaut haben kann - festgeschrieben.

    WOZU. Bis Stufe B wurde ein gelieferter Job bei JEDEM Abruf neu geraten
    (Item + Aktivitaet + Zeitpunkt). Solange nur ein Plan das Item baut,
    faellt die Raterei immer gleich aus - bis der Nutzer einen ZWEITEN Plan
    mit demselben Zwischenprodukt anlegt. Von da an ist das Item
    "umstritten", `delivered_sicher` verwirft seine Runs, und der
    Fortschritt, den er laengst gebaut hat, verschwindet aus dem alten Plan.
    Das ist sein Bild "es gehen bei anderen Plaenen die Runs zurueck".

    DIE HEILUNG ist nicht eine bessere Vermutung, sondern ein GEDAECHTNIS:
    solange es keinen Streit gibt, ist die Zuordnung eindeutig - und genau
    dann wird sie in `job_zuordnung` geschrieben. Ein spaeter angelegter
    Plan kann sie nicht mehr kippen (`INSERT OR IGNORE`, die erste
    Entscheidung gewinnt). Was heute stimmt, bleibt morgen stehen.

    WAS DAS NICHT IST: ein Beweis wie der Klick. Es ist die Feststellung
    "zum Zeitpunkt der Lieferung wollte kein anderer Plan dieses Item".
    Deshalb aendert sich am RECHNEN nichts: eindeutige Items zaehlten in
    `delivered_sicher` schon bisher voll mit (sie waren ja nicht
    umstritten). Festgeschrieben wird nur, WEM sie gehoeren - die
    Einkaufsliste wird davon in keinem Fall kleiner als vorher.

    Die Sicherungen, dieselben wie in `job_zuordnen`:
      * der Plan muss das Item ueberhaupt bauen (`plan_runs` > 0),
      * die Aktivitaet muss zur Stufe passen (`is_react` je Item),
      * der Job muss NACH `seit_ts` fertig geworden sein (Einfrier-
        Zeitpunkt - dieselbe Grenze wie `_frozen_auto_checked`),
      * DECKEL auf die Plan-Runs,
      * schon vergebene Jobs bleiben, wo sie sind,
      * aelteste Jobs zuerst, damit das Ergebnis nicht an der
        Listenreihenfolge haengt.

    Eingaben sind einfache Datentypen (ohne Fenster und ohne ESI pruefbar):
      jobs   [{job_id, product_type_id, runs, activity_id, fertig_ts}]
    Rueckgabe: {job_id: (type_id, runs)}.
    """
    if not jobs or not plan_runs:
        return {}
    try:
        _seit = float(seit_ts)
    except (TypeError, ValueError):
        return {}
    _pr = {int(t): int(r or 0) for t, r in (plan_runs or {}).items()}
    _um = {int(t) for t in (umstritten or set())}
    _schon = {}
    aus = {}

    def _sk(j):
        try:
            return (float(j.get("fertig_ts") or 0), int(j.get("job_id") or 0))
        except (TypeError, ValueError):
            return (0.0, 0)
    for j in sorted(jobs or [], key=_sk):
        try:
            jid = int(j["job_id"])
            tid = int(j["product_type_id"])
            runs = int(j.get("runs") or 0)
        except (KeyError, TypeError, ValueError):
            continue
        if runs <= 0 or jid in (vergeben or {}) or jid in aus:
            continue
        # ZEIT ENTSCHEIDET (26.09.2026): ein anderer Plan, der erst nach
        # dem Start dieses Jobs eingefroren wurde, kann ihn nicht gebaut
        # haben - dann ist der Job eindeutig, obwohl das Item strittig ist.
        if job_umstritten(tid, j.get("start_ts"), _um, umstritten_seit):
            continue          # umstritten: kein Gedaechtnis, nur Vorsicht
        grenze = _pr.get(tid, 0)
        if grenze <= 0:
            continue
        akt = j.get("activity_id")
        if (is_react or {}).get(tid):
            if akt not in (9, 11):
                continue
        elif akt != 1:
            continue
        try:
            fts = float(j.get("fertig_ts") or 0)
        except (TypeError, ValueError):
            continue
        if fts < _seit:
            continue
        # UEBERLIEFERUNG ZAEHLT MIT (emm792, Audit 31.10.2026, M4): ein
        # 60-Run-Job bei 50 geplanten Runs ist bei einem EINDEUTIGEN Item
        # (nur dieser Plan baut es) trotzdem dieser Plan - der Nutzer hat
        # schlicht mehr gebaut. Vorher blieb so ein Job unzuordenbar
        # haengen: die Reservierung fror ein, waehrend die Anzeige
        # "fertig" sagte. Der Deckel bleibt fuer FOLGE-Jobs bestehen
        # (erst wenn schon etwas zugeteilt ist, schuetzt er die
        # Reihenfolge); die Mengen-Leser kappen ohnehin auf die
        # Plan-Runs (delivered_sicher, _reserve_map_mitlaufend).
        if _schon.get(tid, 0) and _schon.get(tid, 0) + runs > grenze:
            continue
        aus[jid] = (tid, runs)
        _schon[tid] = _schon.get(tid, 0) + runs
    return aus


def _science_ganz(rest, ch, darf):
    """(emm1858) Dieselbe Verteilung, aber eine Blaupause bleibt GANZ bei
    einem Charakter, wo es geht. Nutzer 29.12.2026 (Crane 8 + 15, Scimitar
    16 + 7 Runs auf je zwei Charakteren): "versuche selbe Jobs auf selben
    charakter zu legen bitte ... in der praxis muss ich ingame unnoetig
    blueprints hin un her schieben".

    Je Welle: (1) was in KEINEN Charakter ganz passt, fuellt zuerst leere
    Charaktere; (2) der Rest geht der Reihe nach dorthin, wo er ganz passt;
    (3) nur was dann noch uebrig ist, wird geteilt - auf moeglichst wenige.
    Jede Welle ist damit so voll wie bisher, es wird also nicht laenger
    gewartet. Es kann ein Charakter mehr dabei sein. Rein."""
    out, welle = [], 1
    while rest:
        frei = dict(ch)
        hat = {c: {} for c, _s in ch}

        def nimm(c, r, n):
            hat[c][r[0]] = hat[c].get(r[0], 0) + n
            frei[c] -= n
            r[1] -= n
        for r in rest:
            gross = max(s for c, s in ch if darf(c, r[0]))
            for c, s in ch:
                if (r[1] > gross and s == gross and frei[c] == s
                        and darf(c, r[0])):
                    nimm(c, r, s)
        for c, _s in ch:
            for r in rest:
                if 0 < r[1] <= frei[c] and darf(c, r[0]):
                    nimm(c, r, r[1])
        for r in rest:
            for c, _s in sorted(ch, key=lambda x: -frei[x[0]]):
                n = min(r[1], frei[c])
                if n > 0 and darf(c, r[0]):
                    nimm(c, r, n)
        out += [(c, welle, list(hat[c].items())) for c, _s in ch if hat[c]]
        rest = [r for r in rest if r[1] > 0]
        welle += 1
    return out


def science_verteilen(auftraege, chars, erlaubt=None, ganz=False):
    """Science-Jobs auf Charaktere verteilen (emm425, Nutzer: "charaktere
    hinzuschalten koennen, wenn die Slots von einem Charakter nicht
    reichen"). Rein.

    `auftraege` = [(schluessel, anzahl Jobs)] in Reihenfolge, `chars` =
    [(cid, slots)] in Reihenfolge. Jeder Charakter bekommt der Reihe nach
    bis zu `slots` Jobs; sind alle Slots belegt, beginnt die naechste
    Welle (2. Auflistung - startet, sobald Slots frei werden). Charaktere
    mit 0 Slots fallen raus; ohne brauchbare Charaktere -> [].
    Rueckgabe [(cid, welle, [(schluessel, n)])], nur Eintraege mit Jobs.

    `erlaubt` (emm1346) = {schluessel: {cid, ...}}: nur diese Charaktere
    duerfen den Auftrag nehmen (Pflicht-Skills). Nutzer-Screenshot
    10.12.2026: Apple Motor bekam Invention-Jobs ohne die Skills dafuer -
    die Regel aus emm1068 galt nur fuer Fertigung und Reaktion. Ein
    Auftrag ohne Eintrag ist fuer alle frei; darf ihn NIEMAND der
    uebergebenen Charaktere, ebenfalls (dann sieht man ihn wenigstens).

    `ganz` (emm1858): eine Blaupause moeglichst bei EINEM Charakter lassen
    (`_science_ganz`) - ausser das kostete eine Welle mehr."""
    ch = [(c, int(s or 0)) for c, s in (chars or []) if int(s or 0) > 0]
    rest = [[k, max(0, int(n or 0))] for k, n in (auftraege or [])]
    rest = [r for r in rest if r[1] > 0]
    if not ch or not rest:
        return []
    _alle1346 = {c for c, _s in ch}
    _erl1346 = {}
    for _k, _e in (erlaubt or {}).items():
        _e2 = set(_e or ()) & _alle1346
        if _e2:
            _erl1346[_k] = _e2

    def _darf(cid, k):
        _e = _erl1346.get(k)
        return True if _e is None else cid in _e
    _ganz1858 = (_science_ganz([list(r) for r in rest], ch, _darf)
                 if ganz else None)
    out = []
    welle = 1
    while rest:
        _vorher1346 = sum(r[1] for r in rest)
        for cid, cap in ch:
            if not rest:
                break
            frei = cap
            liste = []
            i = 0
            while i < len(rest) and frei > 0:
                k, n = rest[i]
                if not _darf(cid, k):
                    i += 1
                    continue
                nimm = min(n, frei)
                liste.append((k, nimm))
                frei -= nimm
                rest[i][1] -= nimm
                if rest[i][1] <= 0:
                    rest.pop(i)
                else:
                    i += 1
            if liste:
                out.append((cid, welle, liste))
        if sum(r[1] for r in rest) == _vorher1346:
            break                   # Sicherheitsnetz: nichts mehr verteilbar
        welle += 1
    if (_ganz1858 and max(e[1] for e in _ganz1858)
            <= max(e[1] for e in out)):
        return _ganz1858
    return out


# ---------------------------------------------------------------------------
# "SHOW MY SKILLS" (emm1059, Nutzer 27.11.2026: "in moma ein button einfuehren
# 'Show my Skills', die Liste als neues Fenster oeffnen lassen. Faerbe
# charaktere ein: gut geskillte gruen, mittel gelb, schlecht rot").
# Skill-IDs GEMESSEN an seinen geladenen Skills (Name + ID aus dem
# Namens-Cache, 27.11.2026) - keine aus dem Gedaechtnis.
SKILL_GRUPPEN = (
    ("Manufacturing", (3380, 3388, 3387, 24625, 3395, 3397, 3398, 3396, 22242)),
    ("Reactions", (45746, 45748, 45749)),
    ("Science", (3402, 3406, 24624)),
    ("Reprocessing", (3385, 3389)),
)


def skill_note(level):
    """"gut" (4-5), "mittel" (2-3) oder "schlecht" (0-1) - auch fuer einen
    Durchschnitt (>= 4 / >= 2 / darunter). None -> None (nicht geladen)."""
    if level is None:
        return None
    try:
        v = float(level)
    except (TypeError, ValueError):
        return None
    # de_scan4: aus - interne Schluessel, nie sichtbar
    return "gut" if v >= 4 else ("mittel" if v >= 2 else "schlecht")
    # de_scan4: an


def skill_tabelle(chars, skills_je_char, gruppen):
    """Zeilen des Skill-Fensters. `chars` = [cid], `skills_je_char` =
    {str(cid): {str(skill_id): level}} (wie `bau_char_skills`), `gruppen` =
    [(titel, [skill_id])]. -> (zeilen, schnitt):
    zeilen = [("gruppe", titel)] bzw. [("skill", skill_id, [level|None je
    Charakter])]; None = fuer diesen Charakter sind KEINE Skills geladen
    (das ist nicht "Stufe 0"). schnitt = [Durchschnitt|None je Charakter]
    ueber alle gezeigten Skills. Jede Skill-ID nur einmal (erste Gruppe)."""
    geladen = []
    for c in chars or []:
        s = (skills_je_char or {}).get(str(c))
        geladen.append(s if isinstance(s, dict) and s else None)
    zeilen, gesehen = [], set()
    summe = [0.0] * len(geladen)
    anzahl = 0
    for titel, ids in gruppen or []:
        block = []
        for sid in ids or []:
            try:
                sid = int(sid)
            except (TypeError, ValueError):
                continue
            if sid in gesehen:
                continue
            gesehen.add(sid)
            werte = []
            for i, s in enumerate(geladen):
                if s is None:
                    werte.append(None)
                    continue
                try:
                    lv = int(s.get(str(sid), s.get(sid, 0)) or 0)
                except (TypeError, ValueError):
                    lv = 0
                werte.append(lv)
                summe[i] += lv
            block.append(("skill", sid, werte))
            anzahl += 1
        if block:
            zeilen.append(("gruppe", titel))
            zeilen.extend(block)
    schnitt = [None if s is None or not anzahl else summe[i] / anzahl
               for i, s in enumerate(geladen)]
    return zeilen, schnitt


def inv_jobs_verteilen(auftraege, slots):
    """"Auto-Verteilen" im Invention-Reiter (emm1055, Nutzer 27.11.2026:
    "einen Knopf im invention tab um die kopien sinnvoll zu verteilen" -
    und dann genau: "Der Job der am laengsten dauert mit max aufgeteilten
    Slots bestimmt die ungefaehre Laenge der anderen ... kurze Jobs bekommen
    nur 1 Slot ... duerfen aber nicht die Zeit des groessten Jobs
    ueberschreiten").

    `auftraege` = [(bp, versuche, sek_je_versuch, hoechstens)] - `hoechstens`
    ist das rechte Ende des Reglers dieser Karte; `slots` = Science-Slots
    aller Charaktere mit Inv-Haken. -> {bp: Jobs gleichzeitig}.
    SCHRITT 1 - die ZIELZEIT: jede Blaupause beginnt mit EINEM Job; die
    uebrigen Slots gehen einer nach dem anderen an die Blaupause, die gerade
    am LAENGSTEN dauert (ceil(Versuche / Jobs) x Sekunden je Versuch) - bis
    die Slots aus sind oder die laengste an ihrem Regler-Ende steht. Deren
    Dauer ist die Zielzeit.
    SCHRITT 2 - SPARSAM: jede Blaupause bekommt die WENIGSTEN Jobs, mit denen
    sie die Zielzeit nicht ueberschreitet (kurze bleiben bei 1 Slot).
    Reichen die Slots nicht einmal fuer je einen Job, bleibt es bei 1 (dann
    entscheidet der Runplaner ueber die Wellen). Gleichstand: kleinere ID.
    Rein."""
    import math
    liste = []
    for bp, att, sek, cap in (auftraege or []):
        try:
            att, cap = int(att or 0), int(cap or 0)
            sek = float(sek or 0)
        except (TypeError, ValueError):
            continue
        if att <= 0:
            continue
        liste.append((int(bp), att, sek, max(1, min(cap or 1, att))))
    out = {bp: 1 for bp, _a, _s, _c in liste}
    if not liste:
        return out
    frei = int(slots or 0) - len(liste)

    def _dauer(att, sek, k):
        return math.ceil(att / k) * sek

    while frei > 0:
        _d, bp, cap = min((-_dauer(att, sek, out[bp]), bp, cap)
                          for bp, att, sek, cap in liste)
        if out[bp] >= cap:
            break                       # die laengste steht am Regler-Ende
        out[bp] += 1
        frei -= 1
    ziel = max(_dauer(att, sek, out[bp]) for bp, att, sek, cap in liste)
    for bp, att, sek, cap in liste:
        k = 1
        while k < out[bp] and _dauer(att, sek, k) > ziel:
            k += 1
        out[bp] = k
    return out


def science_dauer(verteilung, sek_je_job, slots=None, kette=None,
                  mit_char=False):
    """ECHTE Dauer einer Science-Stufe aus ihrer Slot-Verteilung (emm1054,
    Nutzer 27.11.2026: "Invention wird angezeigt 151 Tage ... dafuer haben
    wir ja mehrere Bauslots"; genauer seit emm1058, Nutzer: "da steht
    immernoch 13D 18h 40m aber es koennen hoechstens 11T 13h sein wenn ich
    in die Liste schaue").

    `verteilung` = [(cid, welle, [(schluessel, n_jobs)])] wie von
    `science_verteilen`; `sek_je_job(schluessel)` -> Sekunden EINES Jobs;
    `slots` = {cid: Science-Slots} (fehlt ein Charakter: so viele, wie er in
    seiner ersten Welle Jobs hat); `kette(schluessel)` -> Kennung, deren Jobs
    NACHEINANDER laufen muessen (Kopieren: dasselbe T1-Original), sonst None.
    Jeder Job startet, sobald EIN Slot seines Charakters frei ist - und, bei
    einer Kette, sobald der Job davor fertig ist. Vorher (emm1054) wartete
    eine ganze Welle auf den LAENGSTEN Job der Welle davor: ein zweiter
    2-Tage-Kopierjob hing damit hinter einem 11-Tage-Job eines ANDEREN
    Originals. Rein -> Sekunden bis der letzte Job fertig ist."""
    import heapq
    eintr = sorted(enumerate(verteilung or []), key=lambda x: (x[1][1], x[0]))
    frei = {}                                   # cid -> Heap der Slot-Zeiten
    for _i, (cid, _w, liste) in eintr:
        if cid in frei:
            continue
        try:
            cap = int((slots or {}).get(cid) or 0)
        except (TypeError, ValueError):
            cap = 0
        if cap <= 0:
            cap = sum(max(0, int(n or 0)) for _k, n in (liste or []))
        frei[cid] = [0.0] * max(1, cap)
    ketten_ende = {}
    ende = 0.0
    for _i, (cid, _w, liste) in eintr:
        heap = frei[cid]
        for k, n in (liste or []):
            # (emm1161) `mit_char`: die Dauer haengt am Charakter, der den
            # Job faehrt - dann bekommt `sek_je_job` ihn als zweites Argument.
            try:
                s = float((sek_je_job(k, cid) if mit_char
                           else sek_je_job(k)) or 0)
            except Exception:
                s = 0.0
            kid = kette(k) if kette is not None else None
            for _ in range(max(0, int(n or 0))):
                start = heapq.heappop(heap)
                if kid is not None:
                    start = max(start, ketten_ende.get(kid, 0.0))
                fertig = start + s
                heapq.heappush(heap, fertig)
                if kid is not None:
                    ketten_ende[kid] = fertig
                if fertig > ende:
                    ende = fertig
    return ende


def corp_bp_luecken(cres, ignoriert=()):
    """Welche Corp-Lagen machen den BLAUPAUSEN-BESITZ UNVOLLSTAENDIG?
    EINE Quelle fuer beide Abrufwege (Regel 9): den grossen Lade-Knopf
    (`_bd_fetch_all_owned_blueprints`) und den Bestands-Worker.

    emm743, Nutzer 28.10.2026: "Bauplan behauptet ploetzlich ich haette
    blueprints nicht, ich habe sie aber alle". Sein Bericht
    (werkzeuge/zeige_blaupausen.py) zeigte: KEIN Charakter-Abruf
    gescheitert, aber "Angekreuzte Hangars: 1, 2, 3, 4, 5, 6, 7" und
    "WipeOut Inc.: KEIN Charakter mit Director-Rolle - Corp-Blaupausen
    werden nicht geholt". Acht Blaupausen standen trotzdem ROT als
    "completely missing" und in "Buy Missing Blueprints".

    emm517 hatte die fehlende Rolle bewusst als LAGE eingestuft (dezent,
    nie rot) - damals hatte der Nutzer gar keine Corp-Hangars angekreuzt,
    Eve MoMa schaute dort also gar nicht hin. ANGEKREUZT heisst aber: hier
    SOLL nachgesehen werden. Gelingt das nicht, ist der Besitz
    unvollstaendig - dieselbe Fehlerklasse wie ein 403 (emm479/516):
    lieber laut sagen, dass die Daten unvollstaendig sind, als etwas
    Falsches behaupten. Die Bedingung steckt schon in den Daten:
    `ohne_rolle` fuellt sich nur bei aktivem Schalter UND gewaehlten
    Divisions (s. `_corp_blaupausen` - ohne beides kehrt es vorher um).

    LAGE BLEIBT LAGE: `keine_division` (Schalter an, kein Hangar
    angekreuzt) steht weiter nur dezent da - dort hat der Nutzer selbst
    gesagt, dass nicht nachgesehen werden soll.

    `cres` = Rueckgabe von `_corp_blaupausen` (oder `_corp_bau_daten`,
    gleiche Schluessel). Rueckgabe (luecken, lagen):
      luecken  Texte fuer `_bd_bp_fehler` - leer heisst vollstaendig;
               alles darin macht die Zeilen amber und sperrt die Kaufliste
      lagen    Texte fuer `_bd_bp_corp_info` - nur dezent, nie rot
    """
    from ..sprache import t as _txt
    luecken, lagen, bekannt = [], [], []
    if not isinstance(cres, dict):
        return luecken, lagen, bekannt
    for _f in (cres.get("failed") or []):
        luecken.append(str(_f))
    for _r in (cres.get("relink") or []):
        luecken.append(_txt("Corp hangar via {name} (re-link needed)")
                       .format(name=_r))
    _ign = {str(x) for x in (ignoriert or ())}
    for _o in (cres.get("ohne_rolle") or []):
        # VOM NUTZER ABGEWAEHLT (emm1077, Nutzer 27.11.2026: "ownership not
        # loaded for Corp hangar no director Role ... naja ich habe halt
        # diese blueprints einfach nicht" und "weil das da steht kann ich
        # auch nicht buy missing Blueprints anklicken"). emm743 machte die
        # fehlende Rolle zur LUECKE (damals lagen seine Blaupausen wirklich
        # in einem nicht lesbaren Hangar und standen rot als "fehlt") - das
        # bleibt die Vorgabe. Sagt er aber AUSDRUECKLICH je Corp "dort liegen
        # keine Blaupausen", ist es wie `keine_division`: nur noch eine
        # Lage, der Besitz gilt als vollstaendig, die Kaufliste ist frei.
        if str(_o) in _ign:
            lagen.append(_txt("Corp hangar {name} (no Director role \u2013 "
                              "ignored: you keep no blueprints there)")
                         .format(name=_o))
            continue
        # BEKANNTE LUECKE, KEIN ALARM (emm808, Nutzer 01.11.2026: "ich
        # weiss das ich keine direktor rolle habe mit meinen chars ...
        # die meldung ist etwas zu uebertrieben, die braucht es meiner
        # meinung nach nicht"). Die fehlende Rolle BLEIBT eine Luecke im
        # Besitz (emm743: Zeilen amber, keine Kaufliste - das ist die
        # Sicherheit), aber sie ist ein DAUERZUSTAND, den der Nutzer
        # kennt: die Statuszeile zeigt sie dezent (Lage-Stil), nicht rot.
        # `bekannt` ist die Teilmenge von `luecken`, die der Reiter NICHT
        # rot anschlagen soll; `lagen` bekommt die kurze Anzeige-Zeile.
        luecken.append(_txt(
            "Corp hangar {name}: no Director role – blueprints kept "
            "there stay invisible").format(name=_o))
        bekannt.append(luecken[-1])
        lagen.append(_txt("Corp hangar {name} (no Director role)")
                     .format(name=_o))
    if cres.get("keine_division"):
        lagen.append(_txt("Corp hangar (no hangar division ticked)"))
    return luecken, lagen, bekannt


# ---------------------------------------------------------------------------
# SELBSTPRUEFUNG DES BAUPLAN-FENSTERS (emm1222). Nutzer 03.12.2026: "was die
# funktionalitaet des gesammten Bauplans gewaehrleisten kann, etwas pruefen?
# nachschauen simulieren ?" An diesem Tag standen zwei Widersprueche im
# SELBEN Fenster, ohne dass etwas sie meldete: Karte Multi-Hub 13'117 Mio
# gegen Zeile Material 13'427 Mio, und ein Run planner ohne die Strukturen
# des Plans (60 statt 28 Tage). Die Testsuiten pruefen einzelne Funktionen an
# festen Zahlen - diese Pruefungen laufen im ECHTEN Fenster mit den ECHTEN
# Zahlen des Nutzers, bei jeder Neuberechnung, und schreiben einen
# Widerspruch ins Schrittprotokoll ("SELF-CHECK ..."). Sie rechnen nichts um
# und zeigen nichts an. Rein, damit sie ohne Fenster pruefbar sind; die Texte
# sind Protokollzeilen und deshalb englisch.
# ---------------------------------------------------------------------------
SELBST_MAT_TOLERANZ = 0.01      # Plan-Material gegen Hub-Buecher: 1 %
SELBST_KARTE_TOLERANZ = 0.15    # Karte gegen Fenster: 15 % (andere Preise)


def selbstpruefung_geld(plan, total, mat_buch=None, stock_cost=0.0,
                        multihub=False):
    """[(code, text), ...] - leer heisst: die Zahlen des Fensters passen
    zusammen.
      T1  die Gesamtkosten sind die Summe ihrer Teile (Material + Jobs +
          Invention + Bestand - Ruecklaeufer); `mat_buch` ist das Material
          aus den Orderbuechern, wenn das Fenster damit rechnet.
      M1  nur mit Hub-Buechern (`multihub`): das Material des PLANS weicht
          mehr als 1 % vom Material ueber die Buecher ab - die
          Preisfunktion und die Buecher erzaehlen dann zwei Geschichten."""
    p = plan or {}
    out = []

    def _f(v):
        try:
            return float(v or 0.0)
        except (TypeError, ValueError):
            return 0.0
    mat, job, inv = _f(p.get("mat_cost")), _f(p.get("job_cost")), _f(p.get("inv_cost"))
    rueck = _f((p.get("reprocess") or {}).get("ruecklaeufer_wert"))
    mc = _f(mat_buch) if mat_buch is not None else mat
    soll = mc + job + inv + _f(stock_cost) - rueck
    if abs(_f(total) - soll) > max(1.0, abs(soll) * 1e-9):
        out.append(("T1", "total %.0f is not material %.0f + jobs %.0f + "
                    "invention %.0f + stock %.0f - returns %.0f (off by %.0f)"
                    % (_f(total), mc, job, inv, _f(stock_cost), rueck,
                       _f(total) - soll)))
    if multihub and mat_buch is not None and mat > 0:
        ab = (_f(mat_buch) - mat) / mat
        if abs(ab) > SELBST_MAT_TOLERANZ:
            out.append(("M1", "plan material %.0f differs from the hub order "
                        "books %.0f by %+.1f %%" % (mat, _f(mat_buch),
                                                    ab * 100.0)))
    return out


def selbstpruefung_struktur(ohne, gesamt):
    """[(code, text)] fuer den Run planner: `ohne` = Namen der Jobs, die
    OHNE Struktur gerechnet wurden, obwohl eine angelegte Struktur ihre
    Stufe kann (S1) - dann fehlen Rig- und Rollenbonus in der Zeit."""
    ohne = [str(n) for n in (ohne or [])]
    if not ohne:
        return []
    return [("S1", "%d of %d run planner job(s) calculated WITHOUT their "
             "structure (time bonuses missing): %s%s"
             % (len(ohne), int(gesamt or 0), ", ".join(ohne[:4]),
                " ..." if len(ohne) > 4 else ""))]


STEUER_ZEILEN_MAX = 6


def steuer_je_struktur(plan, hoechstens=STEUER_ZEILEN_MAX):
    """BESITZER-STEUER JE STRUKTUR (emm1233, Nutzer 03.12.2026: "sehe ich
    irgendwo wieviel Steuern ich bezahle fuer den ganzen Job pro station (die
    steuer die die Corp verlangt der die Struktur gehoert)").

    Liest NUR, was `production_plan` selbst gemeldet hat (`job_tax_items`
    {Item: ISK}, `job_tax_wo` {Item: [Struktur-Name, Satz]}, seit emm1234
    auch `inv_tax_items` / `copy_tax_items` mit `sci_tax_wo`) - keine zweite
    Rechnung (Regel 8a). Liefert [(name, satz_prozent|None, isk)], groesster
    Betrag zuerst. Name "" = keine Struktur zugeordnet (Pauschalsatz).
    Satz None, wenn Items derselben Struktur verschiedene Saetze tragen
    (verschmolzene Plaene) - lieber kein Satz als ein falscher. Mehr
    Strukturen als Zeilen: der Rest steht zusammen in der letzten (Name
    None). Ohne die Angaben (alter eingefrorener Plan, Pauschale statt
    EIV-Formel): leere Liste."""
    items = (plan or {}).get("job_tax_items") or {}
    wo = (plan or {}).get("job_tax_wo") or {}
    gruppen = {}

    def _dazu(w, betrag):
        name, satz = "", None
        if isinstance(w, (list, tuple)) and len(w) >= 2:
            name = str(w[0] or "")
            try:
                satz = round(float(w[1]) * 100.0, 6)
            except (TypeError, ValueError):
                satz = None
        g = gruppen.setdefault(name, [0.0, set()])
        g[0] += betrag
        g[1].add(satz)

    for k, v in items.items():
        try:
            betrag = float(v or 0.0)
        except (TypeError, ValueError):
            continue
        w = wo.get(k)
        if w is None:
            w = wo.get(str(k))
        _dazu(w, betrag)
    # INVENTION UND KOPIEREN (emm1234): ihre Steuer steckt in inv_cost; Ort
    # und Satz gelten je Aktivitaet fuer den ganzen Plan. Liegt die Struktur
    # auch in der Fertigung vor, zaehlt alles in EINER Zeile zusammen.
    swo = (plan or {}).get("sci_tax_wo") or {}
    for art, feld in (("invention", "inv_tax_items"),
                      ("copy", "copy_tax_items")):
        try:
            betrag = sum(float(v or 0.0)
                         for v in ((plan or {}).get(feld) or {}).values())
        except (TypeError, ValueError):
            continue
        if betrag:
            _dazu(swo.get(art), betrag)
    out = [(name, (next(iter(g[1])) if len(g[1]) == 1 else None), g[0])
           for name, g in gruppen.items()]
    out.sort(key=lambda z: (-z[2], z[0]))
    hoechstens = max(1, int(hoechstens or 1))
    if len(out) > hoechstens:
        rest = out[hoechstens - 1:]
        out = out[:hoechstens - 1] + [(None, None, sum(z[2] for z in rest))]
    return out


def selbstpruefung_karte(karte_total, fenster_total):
    """[(code, text)] fuer die Karte in "My build plans": weicht ihre
    Rechnung mehr als 15 % vom gemerkten Stand des Fensters ab (K1)?"""
    try:
        k, f = float(karte_total or 0), float(fenster_total or 0)
    except (TypeError, ValueError):
        return []
    if k <= 0 or f <= 0:
        return []
    ab = (k - f) / f
    if abs(ab) <= SELBST_KARTE_TOLERANZ:
        return []
    return [("K1", "plan card build cost %.0f differs from the window %.0f "
             "by %+.1f %%" % (k, f, ab * 100.0))]


def isk_je_stunde(gewinn, sekunden):
    """Gewinn je Stunde Bauzeit (emm1231, Nutzer 03.12.2026 zum
    Ergebnisfenster von "Auto build plan": "wie waere es wenn das popup
    zusaetzlich noch die ISK per Hour anzeigt"). None ohne Gewinn oder ohne
    Bauzeit - dann zeigt die Zelle einen Strich statt einer Division durch
    null. Rein."""
    try:
        if gewinn is None:
            return None
        s = float(sekunden or 0)
        if s <= 0:
            return None
        return float(gewinn) / (s / 3600.0)
    except (TypeError, ValueError):
        return None


def char_set_aus_rollen(settings, rollen):
    """Die Rollen-Verteilung als speicherbarer Satz (emm1228):
    {Rolle: [Charakter-IDs, sortiert]} fuer die Rollen-Schluessel `rollen`
    (`bau_end_chars`, `bau_build_chars`, ...). Rein, JSON-fest."""
    aus = {}
    for k in (rollen or []):
        ids = []
        for c in ((settings or {}).get(k) or []):
            try:
                ids.append(int(c))
            except (TypeError, ValueError):
                continue
        aus[str(k)] = sorted(set(ids))
    return aus


def char_set_haken(satz, kaestchen):
    """Welche Kaestchen ein gespeicherter Satz anhakt (emm1228):
    {(cid, rolle): bool} fuer jedes vorhandene Kaestchen `kaestchen`
    [(cid, rolle)]. Charaktere, die nicht (mehr) verknuepft sind, haben kein
    Kaestchen und fallen damit weg; eine Rolle, die der Satz nicht kennt,
    wird abgehakt. Rein."""
    drin = {}
    for k, ids in (satz or {}).items():
        s = set()
        for c in (ids or []):
            try:
                s.add(int(c))
            except (TypeError, ValueError):
                continue
        drin[str(k)] = s
    aus = {}
    for cid, rolle in (kaestchen or []):
        try:
            aus[(cid, rolle)] = int(cid) in drin.get(str(rolle), set())
        except (TypeError, ValueError):
            aus[(cid, rolle)] = False
    return aus


def bp_aus_lager(type_id, plan, recipes):
    """{type_id: "lager" | "weg"} - Items, fuer die DIESER Plan keine
    Blaupause braucht, weil der BESTAND sie deckt (emm1465):
      "lager"  kommt ganz aus dem Bestand (weder gebaut noch gekauft),
      "weg"    wird nur fuer so ein Teil gebraucht.

    DISCORD (Spaceballs 2, 16.12.2026): "In Materials I got 30 required and
    30 owned items. I am ready to build. But when I look at Blueprints, it
    tells me ... too few - 3 more runs (BPC) needed". Nachgestellt: der
    Reiter zeigt die GANZE Kette, und Stufen, die der Plan nicht baut,
    behielten die Runs der Kette - samt Warnung im Run planner.

    GEKAUFTE Teile stehen bewusst NICHT hier (b119, Nutzer 26.09.2026): dort
    soll "missing" samt "Buy Missing Blueprints" bleiben - wer die Blaupause
    hat, baut vielleicht lieber selbst. Ohne gerechneten Plan: {}. Rein."""
    def _pos(feld):
        aus = set()
        for k, v in ((plan or {}).get(feld) or {}).items():
            try:
                if float(v or 0) > 0:
                    aus.add(int(k))
            except (TypeError, ValueError):
                continue
        return aus
    gebaut = _pos("build_runs")
    if not gebaut or recipes is None:
        return {}
    lager = _pos("stock_used") - gebaut - _pos("buy")

    def _zutaten(tid):
        bp = (getattr(recipes, "product_to_bp", None) or {}).get(tid)
        if not bp:
            return []
        return [int(m) for m, _q in ((getattr(recipes, "bp_materials", None)
                                      or {}).get((bp[0], bp[1])) or [])]
    gesehen, offen = set(), [int(type_id)]
    while offen:                        # alles, was NICHT hinter Lager liegt
        tid = offen.pop()
        if tid in gesehen or (tid in lager and tid != int(type_id)):
            continue
        gesehen.add(tid)
        offen.extend(_zutaten(tid))
    aus, offen = {t: "lager" for t in lager if t != int(type_id)}, []
    for t in list(aus):
        offen.extend(_zutaten(t))
    while offen:
        tid = offen.pop()
        if tid in gesehen or tid in aus:
            continue
        aus[tid] = "weg"
        offen.extend(_zutaten(tid))
    return aus


def bp_runs_wie_plan(kette, plan_runs):
    """Runs je Item fuer den Blueprints-Reiter (emm1225): die ganze Kette
    (`industry.full_build_chain`), aber WO DER PLAN SELBST BAUT, mit SEINEN
    Runs.

    BEFUND 02.12.2026 (Punkt 2 der Liste "wo noch die alte Rundung je Run
    steht"): die Kette rechnet jede Stufe mit `material_menge` je Run und
    ohne Bestand - der Run planner startet aber `plan["build_runs"]` (Menge
    je Job + Reserve, Bestand abgezogen). Zwei Zahlen fuer dieselbe
    Blaupause: der Reiter verlangte Runs und Kopien, die der Plan gar nicht
    faehrt. Stufen, die der Plan NICHT baut (gekauft, ganz aus dem Bestand),
    behalten die Zahl der Kette - der Reiter soll die ganze Kette zeigen."""
    aus = {}
    plan_runs = plan_runs or {}
    for tid, runs in (kette or {}).items():
        try:
            p = int(plan_runs.get(tid) or 0)
        except (TypeError, ValueError):
            p = 0
        aus[tid] = p if p >= 1 else runs
    return aus


def puffer_menge(qty, prozent):
    """Menge inkl. Material-Puffer, AUFgerundet, mindestens 1 (emm1219).

    EINE Stelle fuer Bauplan und Mengen-Optimierer. Gerundet wird die
    RECHNERISCHE Menge: 100 Stueck + 10 % sind 110 - `100 * 1.1` ergibt als
    Kommazahl aber 110.00000000000001, und das blosse Aufrunden machte 111
    daraus (gemessen: 11'055 solcher Faelle zwischen 1 und 200'000 Stueck
    bei den ueblichen Puffern, z. B. 50, 90, 100 mit 10 %). Mit ganzen
    Stueckzahlen und einem Puffer mit hoechstens zwei Nachkommastellen hat
    die echte Menge hoechstens vier - auf sechs gerundet ist sie exakt."""
    import math
    try:
        q = float(qty or 0)
        s = float(prozent or 0)
    except (TypeError, ValueError):
        return 1
    return max(1, int(math.ceil(round(q * (1 + s / 100.0), 6))))


class Leihsicht:
    """Eine SICHT auf das Hauptfenster, die den Zustand des offenen
    Bauplans (`_bd_*`) nur LEIHT (emm1215).

    WOZU (Nutzer 03.12.2026: "All 4 Mainhsip Bauplan dauert ploetzlich
    doppelt solange", 60 statt 28 Tage): `_bau_saved_plan_quick_estimate`
    rechnet im HINTERGRUND (Karten in "My build plans", Fortschritt,
    Funfact) und benutzt dafuer die Rechenwege des Bauplan-Fensters - die
    lesen ihre Einstellungen aus `self._bd_*`. Die Schaetzung setzte
    deshalb die Werte IHRES Plans aufs Fenster und legte am Ende die
    alten zurueck. Wurde waehrenddessen ein Plan geoeffnet, loeschte das
    Zuruecklegen dessen Strukturen (nachgestellt: Zeitfaktor 0.8 statt
    0.56 - der Run planner rechnete ohne Sotiyo/Tatara/Rigs), und ein
    Rebuild des offenen Plans sah waehrend der Schaetzung fremde ME-Werte.

    WIE: die Schaetzung laeuft mit dieser Sicht als `self`. Jedes
    SCHREIBEN auf einen Namen mit `_bd_` bleibt in der Sicht; gelesen
    wird zuerst dort, sonst vom Fenster. Methoden der Fenster-Klasse
    laufen mit der Sicht als `self` weiter, damit auch sie die geliehenen
    Werte sehen. Alles ohne `_bd_` (Caches wie `_inv_skills_map_cache`)
    geht unveraendert ans Fenster. Das Fenster selbst wird von der
    Schaetzung nicht mehr angefasst - kein Zuruecklegen, kein Wettlauf."""

    __slots__ = ("_fenster", "_leih", "_gebunden")
    PRAEFIX = "_bd_"

    def __init__(self, fenster):
        object.__setattr__(self, "_fenster", fenster)
        object.__setattr__(self, "_leih", {})
        object.__setattr__(self, "_gebunden", {})

    def __getattr__(self, name):
        _leih = object.__getattribute__(self, "_leih")
        if name in _leih:
            return _leih[name]
        _f = object.__getattribute__(self, "_fenster")
        if name.startswith(Leihsicht.PRAEFIX):
            return getattr(_f, name)
        # Am Fenster SELBST ersetzte Methoden (Tests, spaete Bindung)
        # gehen vor - wie bei einem normalen Attributzugriff.
        try:
            _eigen = _f.__dict__
        except AttributeError:
            _eigen = {}
        if name in _eigen:
            return _eigen[name]
        _geb = object.__getattribute__(self, "_gebunden")
        if name in _geb:
            return _geb[name]
        import types as _ty
        for _kl in type(_f).__mro__:
            _a = _kl.__dict__.get(name)
            if _a is None and name not in _kl.__dict__:
                continue
            if isinstance(_a, _ty.FunctionType):
                _m = _ty.MethodType(_a, self)
                _geb[name] = _m
                return _m
            break
        return getattr(_f, name)

    def __setattr__(self, name, value):
        if name.startswith(Leihsicht.PRAEFIX):
            object.__getattribute__(self, "_leih")[name] = value
        else:
            setattr(object.__getattribute__(self, "_fenster"), name, value)

    def __delattr__(self, name):
        if name.startswith(Leihsicht.PRAEFIX):
            # Nur das Geliehene faellt weg - das Fenster behaelt seins.
            object.__getattribute__(self, "_leih").pop(name, None)
        else:
            delattr(object.__getattribute__(self, "_fenster"), name)


def t1_original_lage(t1_bp, cache, im_job=None, fehler=None):
    """Hat der Nutzer das T1-ORIGINAL, aus dem die Kopieranleitung kopieren
    laesst? (emm512, Nutzer-Befund vom Sitzungsanfang: "Bauplan hatte mir
    angezeigt ich haette blueprint originale zum kopieren ... Aber im Hangar
    hatte ich nur T1 Copys liegen keine T1 Originale"). Rein.

    `cache` = die Blaupausen-Rohliste (`_bd_owned_bp_cache`), `im_job` die
    Karte der belegten (`_bd_bp_im_job`, emm507), `fehler` die Charaktere mit
    gescheitertem Abruf (`_bd_bp_fehler`, emm479).

    Rueckgabe (lage, bpo, bpc_runs):
      "unknown"   Besitz nicht (vollstaendig) geladen -> NICHTS behaupten
                    (Regel 1; eine leere Liste heisst hier "noch nichts
                    geholt", nicht "du besitzt nichts")
      "ok"          mindestens ein freies Original (BPO)
      "in_job"      kein freies, aber eines laeuft gerade in einem Job -
                    es kommt zurueck, nur jetzt nicht greifbar
      "copies_only"  kein Original, nur Kopien: AUS EINER KOPIE KANN MAN
                    NICHT KOPIEREN - genau sein Fall
      "none"       weder Original noch Kopie"""
    try:
        t1 = int(t1_bp or 0)
    except (TypeError, ValueError):
        t1 = 0
    if not t1 or fehler or not cache:
        return ("unknown", 0, 0)
    bpo = 0
    bpc_runs = 0
    for b in cache:
        try:
            if int(b.get("type_id") or 0) != t1:
                continue
            menge = int(b.get("quantity", 1) or 1)
        except (TypeError, ValueError):
            continue
        if b.get("is_bpo"):
            bpo += menge
        else:
            try:
                bpc_runs += menge * max(0, int(b.get("runs", 0) or 0))
            except (TypeError, ValueError):
                continue
    if bpo:
        return ("ok", bpo, bpc_runs)
    _belegt = [b for b in ((im_job or {}).get(t1) or []) if b.get("is_bpo")]
    if _belegt:
        return ("in_job", 0, bpc_runs)
    if bpc_runs:
        return ("copies_only", 0, bpc_runs)
    return ("none", 0, 0)


def t1_kopien_frei(t1_bp, cache):
    """(Zahl der eigenen T1-KOPIEN dieser Blaupause, ihre Runs zusammen) aus
    der Blaupausen-Rohliste (emm1453). Originale zaehlen nicht. Rein."""
    try:
        t1 = int(t1_bp or 0)
    except (TypeError, ValueError):
        return (0, 0)
    kopien = runs = 0
    for b in (cache or ()):
        try:
            if int(b.get("type_id") or 0) != t1 or b.get("is_bpo"):
                continue
            menge = int(b.get("quantity", 1) or 1)
            r = max(0, int(b.get("runs", 0) or 0))
        except (TypeError, ValueError, AttributeError):
            continue
        if r > 0 and menge > 0:
            kopien += menge
            runs += menge * r
    return (kopien, runs)


def t1_kopien_stapel(t1_bp, cache):
    """[(Kopien, Runs je Kopie)] der eigenen freien T1-KOPIEN dieser
    Blaupause (emm1781) - dieselben Eintraege, die `t1_kopien_frei` zur
    Summe zusammenzaehlt. Grosse zuerst. Rein."""
    je = {}
    for b in (cache or ()):
        k, r = t1_kopien_frei(t1_bp, [b])
        if k > 0:
            je[r // k] = je.get(r // k, 0) + k
    return [(k, r) for r, k in sorted(je.items(), reverse=True)]


def t1_stapel_abzug(stapel, weg, ab=1):
    """Nimmt `weg` Runs aus dem Stapel (emm1781): Kopien, die fertige
    Invention-Jobs schon verbraucht haben, EVEs alte Liste aber noch zeigt
    (`t1_runs_verbraucht_nach_stand`). In GANZEN Kopien, zuerst die
    passenden (ab `ab` Runs, kleine zuerst) - welche es war, sagt die Summe
    nicht, und zu viel offen ist die sichere Richtung (Regel 3). Rein."""
    weg = max(0, int(weg or 0))
    aus = []
    for k, r in sorted(stapel or (), key=lambda x: (x[1] < ab, x[1])):
        n = min(k, -(-weg // r)) if weg > 0 and r > 0 else 0
        weg = max(0, weg - n * r)
        if k - n > 0:
            aus.append((k - n, r))
    return sorted(aus, key=lambda x: -x[1])


def t1_deckung(bedarf, stapel):
    """WELCHE T1-KOPIEN PASSEN ZU DEN JOBS DES RUN PLANNERS? (emm1781)

    NUTZER 28.12.2026 (Punisher: Kopien mit zusammen 80 Runs, gebraucht
    3 x 20): "die kopien die ich habe passen die mit Anzahl und runs? weil
    wenn das vereinzelte kopien sind dann muss ich danach die inventionjobs
    anderst aufteilen, und das nervt. ich will alles so wie der Bauplan es
    vorbereitet im Runplaner, deswegen mach ich lieber neue kopien die genau
    passen". Das ersetzt die Summe aus emm1560 (23.12.2026, "viele kleine
    einzelne um auf die 60 Runs zu kommen").

    `bedarf` = [(Runs je Kopie, offene Runs, begonnen, noch zu starten)],
    `stapel` = [(Kopien, Runs je Kopie)]. Eine Kopie zaehlt nur, wenn sie
    MINDESTENS die Runs je Kopie der Zeile hat:
      * nichts erfunden: jeder Invention-Job braucht SEINE Kopie - eine
        Kopie deckt genau einen Job, auch wenn sie groesser ist (zwei Jobs
        koennen nicht gleichzeitig aus einer Kopie laufen);
      * schon begonnen: die Karte wird mit jeder Erfindung kleiner und
        teilt neu auf (3 x 20 -> 3 x 14); die uebrigen Kopien (2 x 20)
        zaehlen dann mit ALLEN Runs, sonst verlangte die Zeile mitten in
        der Arbeit neue Kopien. Reichen sie fuer alles, was noch zu starten
        ist, ist auch der Rundungs-Rest gedeckt;
      * "round" (emm1782): die Runde haelt die Job-Groessen fest, also gilt
        auch mitten in der Arbeit: eine Kopie = ein Job. Nur der letzte,
        kleinere Job nimmt auch eine kleinere Kopie, die fuer ihn reicht.
    Der groesste Bedarf waehlt zuerst, und zwar die kleinste passende Kopie.
    -> (gedeckte Runs, uebriger Bedarf, benutzte [(Kopien, Runs)],
        uebriger Stapel). Rein."""
    lager = {}
    for k, r in (stapel or ()):
        if int(k) > 0 and int(r) > 0:
            lager[int(r)] = lager.get(int(r), 0) + int(k)
    ged, rest, benutzt = 0, [], {}
    for je, offen, begonnen, start in sorted(bedarf or (),
                                             key=lambda b: -b[0]):
        je, offen, start = max(1, int(je)), max(0, int(offen)), int(start)
        for r in sorted(lager):
            if offen <= 0:
                break
            if r < je or lager[r] <= 0:
                continue
            wert = r if begonnen and begonnen != "round" else je
            n = min(lager[r], -(-offen // wert))
            lager[r] -= n
            benutzt[r] = benutzt.get(r, 0) + n
            nimm = min(offen, n * wert)
            ged, offen, start = ged + nimm, offen - nimm, start - n * wert
        if begonnen == "round" and 0 < offen < je:
            # der letzte, kleinere Job: eine Kopie, die fuer IHN reicht
            r = next((x for x in sorted(lager)
                      if lager[x] > 0 and x >= min(offen, max(1, start))),
                     None)
            if r is not None:
                lager[r] -= 1
                benutzt[r] = benutzt.get(r, 0) + 1
                ged, offen = ged + offen, 0
        if begonnen and offen > 0 and start <= 0:
            ged, offen = ged + offen, 0
        if offen > 0:
            rest.append((je, offen, begonnen, start))
    return (ged, rest,
            [(k, r) for r, k in sorted(benutzt.items(), reverse=True) if k],
            [(k, r) for r, k in sorted(lager.items(), reverse=True) if k])


def kopien_teile_text(teile):
    """"3 \u00d7 20 \u00b7 1 \u00d7 10" - Kopien mal Runs je Kopie."""
    return " \u00b7 ".join(f"{k} \u00d7 {r}" for k, r in (teile or ()))


def t1_kopie_quelle(lage, bpc_runs, kopien, versuche, bau_runs=0):
    """INVENTION AUS EIGENEN T1-KOPIEN (emm1453). Discord-Meldung 15.12.2026
    (Caramio): er besitzt nur T1-KOPIEN (Retriever 1 Run, Badger 10 Runs),
    der Plan verlangte trotzdem "Copying: Job Runs 1 / Runs/Copy 5" - aus
    einer Kopie kann man nicht kopieren, und die Badger-Kopie haette fuer die
    5 Versuche direkt gereicht. Nutzer: "Ja, so bauen".

    `lage` = `t1_original_lage(...)[0]`. Nur bei "copies_only" (kein
    Original, auch keines im Job, Besitz vollstaendig geladen) gibt es eine
    Antwort, sonst None - mit Original bleibt alles beim Kopieren.
    BEDARF = Invention-Versuche (jeder verbraucht EINEN Run einer T1-Kopie)
    + die Runs, mit denen der Plan das T1-Teil aus DERSELBEN Blaupause baut
    (fuer eine Mackinaw braucht es auch eine Retriever).
    -> {"runs", "kopien", "versuche", "bau_runs", "bedarf", "luecke",
        "reicht"}. Rein."""
    if lage != "copies_only":
        return None

    def _z(x):
        try:
            return max(0, int(x or 0))
        except (TypeError, ValueError):
            return 0
    runs, n_inv, n_bau = _z(bpc_runs), _z(versuche), _z(bau_runs)
    bedarf = n_inv + n_bau
    return {"runs": runs, "kopien": max(1, _z(kopien)), "versuche": n_inv,
            "bau_runs": n_bau, "bedarf": bedarf,
            "luecke": max(0, bedarf - runs), "reicht": bedarf <= runs}


# Aktivitaeten, deren Job die Blaupause selbst als Produkt fuehrt (Research
# TE/ME, Kopieren) - und dafuer brauchen sie das ORIGINAL.
JOB_BP_IST_PRODUKT = (3, 4, 5)
# laufend, pausiert oder abholbereit: die Blaupause steckt noch im Job.
JOB_BELEGT_STATUS = ("active", "paused", "ready")


def bp_im_job_mit_jobs(im_job, jobs_alle):
    """Ein laufender ESI-Job BEWEIST die Blaupause (emm580, Nutzer
    17.10.2026: "blueprints werden als missing angezeigt aber sie sind in
    der kopieren ingame bauschleife" - Exequror und Siren I standen rot
    "completely missing", der Runplaner zeigte zu GENAU diesen den blauen
    ESI-Punkt des Kopierjobs). Rein.

    `im_job` = {bp: [Eintraege]} aus der Blaupausen-Liste (emm507, ueber die
    item_id gegen die Jobs). Fehlt die Blaupause dort ganz, sieht sie der
    Reiter als "nicht vorhanden" - obwohl ein Job mit ihr laeuft, und einen
    Job startet man nur mit einer EIGENEN (oder Corp-)Blaupause. Hier kommt
    deshalb je laufendem Research-/Kopierjob (3/4/5 - das Produkt IST die
    Blaupause, und sie braucht das Original) ein Eintrag dazu; ein Job, der
    schon ueber seine job_id in `im_job` steht, nie ein zweites Mal.
    `jobs_alle` = {product_type_id: [{activity_id, status, job_id, char,
    end_date, blueprint_type_id?}]} (`_bd_active_jobs_alle`).
    Gibt eine NEUE Karte zurueck, `im_job` bleibt unberuehrt."""
    out = {}
    for k, v in (im_job or {}).items():
        out[k] = list(v or [])
    _schon = set()
    for v in out.values():
        for b in v:
            try:
                _jid = (b.get("in_job") or {}).get("job_id")
            except AttributeError:
                _jid = None
            if _jid is not None:
                _schon.add(_jid)
    for _pid, js in (jobs_alle or {}).items():
        for j in js or []:
            try:
                akt = int(j.get("activity_id") or 0)
            except (TypeError, ValueError, AttributeError):
                continue
            if akt not in JOB_BP_IST_PRODUKT:
                continue
            if j.get("status") not in JOB_BELEGT_STATUS:
                continue
            try:
                bp = int(j.get("blueprint_type_id") or _pid or 0)
            except (TypeError, ValueError):
                continue
            jid = j.get("job_id")
            if not bp or (jid is not None and jid in _schon):
                continue
            if jid is not None:
                _schon.add(jid)
            out.setdefault(bp, []).append({
                "type_id": bp, "is_bpo": True, "quantity": 1,
                "char": j.get("char"), "aus_job": True,
                "in_job": {"job_id": jid, "activity_id": akt,
                           "end_date": j.get("end_date")}})
    return out


def kopier_schritte(auftraege, t1_je_bp, originale):
    """Kopierjobs in SCHRITTE teilen (emm510, Nutzer: "ich kann nicht aus
    einer kopie mehr kopieren. ich habe 1 originale also kann ich nur 1mal
    kopieren ... dass muesste ich in 2 schritten erledigen"). Aus einer
    KOPIE kann man nicht kopieren - je T1-Blaupause laufen hoechstens so
    viele Kopierjobs GLEICHZEITIG, wie ORIGINALE (BPOs) frei da sind.
    Rein.

    `auftraege` = [(schluessel, n)] wie fuer science_verteilen, `t1_je_bp`
    = {schluessel: T1-Blaupausen-Id}, `originale` = {T1-Id: Anzahl BPOs}.
    Unbekannter oder leerer Besitz zaehlt als 1 Original (Regel 3: nie
    mehr Parallelitaet behaupten, als belegt ist - kopieren setzt ohnehin
    EIN Original voraus; fehlt es wirklich, warnt der Blueprints-Reiter).
    Rueckgabe: Liste von Auftrags-Gruppen; Gruppe s darf erst starten,
    wenn Gruppe s-1 fertig ist (das Original ist vorher belegt)."""
    gruppen = []
    belegt = {}
    for k, n in (auftraege or []):
        t1 = (t1_je_bp or {}).get(k)
        try:
            kap = int((originale or {}).get(t1, 0) or 0)
        except (TypeError, ValueError):
            kap = 0
        kap = max(1, kap)
        s = (belegt.get(t1, 0) // kap) if t1 is not None else 0
        belegt[t1] = belegt.get(t1, 0) + 1
        while len(gruppen) <= s:
            gruppen.append([])
        gruppen[s].append((k, n))
    return gruppen


KOPIERJOB_MAX_S = 30 * 86400    # laenger nimmt EVE keinen Job an


def kopierjobs_zusammen(jobs, originale, max_s=KOPIERJOB_MAX_S):
    """GLEICHE KOPIEN IN EINEM JOB (emm1847). Nutzer 29.12.2026, Venture
    (Prospect und Endurance brauchen je 3 x 19): "also einmal auf eine zweite
    runde geschoben,.. warum nicht gleich von anfang an 6x19 Runs?"

    `jobs` = [(schluessel, t1, Kopien, Runs je Kopie, Sekunden)],
    `originale` = {t1: Anzahl Originale}. Zusammengelegt wird nur, was sonst
    auf das Original WARTEN muesste (mehr Jobs als Originale) - mit zwei
    Originalen laufen zwei Jobs schneller nebeneinander - und nur bei
    gleichen Runs je Kopie: im Spiel hat ein Kopierjob genau EINE Zahl
    dafuer, und jeder Invention-Job braucht seine passende Kopie (emm1781).
    Ein Job bleibt unter `max_s`. Rein.
    -> [(schluessel des ersten, [alle schluessel], Kopien)] in Reihenfolge."""
    gr = [{"ks": [k], "t1": t1, "n": int(n or 0), "r": int(r or 0),
           "s": float(s or 0)} for k, t1, n, r, s in (jobs or ())]
    for t1 in {g["t1"] for g in gr if g["t1"]}:
        try:
            kap = max(1, int((originale or {}).get(t1, 0) or 0))
        except (TypeError, ValueError):
            kap = 1
        while True:
            mein = [g for g in gr if g["t1"] == t1]
            if len(mein) <= kap:
                break
            paare = [(a["s"] + b["s"], i, j) for i, a in enumerate(mein)
                     for j, b in enumerate(mein) if i < j
                     and a["r"] == b["r"] and a["s"] + b["s"] <= float(max_s)]
            if not paare:
                break
            _s, i, j = min(paare)
            a, b = mein[i], mein[j]
            a["ks"], a["n"], a["s"] = a["ks"] + b["ks"], a["n"] + b["n"], _s
            gr = [g for g in gr if g is not b]
    return [(g["ks"][0], g["ks"], g["n"]) for g in gr]


UEBERGABE_FRIST_S = 65 * 60     # EVE meldet einen Hangar bis ~1 h verspaetet
UEBERGABE_VORHER_MAX_S = 3 * 3600   # aelterer Vergleichsstand: kein Urteil


def uebergabe_frist(vorher, jetzt, verbraucht, unterwegs, now,
                    frist_s=UEBERGABE_FRIST_S, vollstaendig=True,
                    gleiche_lage=True, vorher_ts=None, nur_abbau=False):
    """UEBERGABE-FRIST (emm1530) - rein.

    NUTZER 22.12.2026: "dieses hin und her tauschen der Materialien ist ganz
    normal, das muss man machen zwischen de charakteren, wenn sowas jedesmal
    den Bauplan verfaelscht,.. ist das schlecht gibts da eine Loesung" - und
    auf den Vorschlag: "die idee finde ich gut, aber da darf nichts
    schiefgehen evt gefahren eerkenen Testen simulieren jelgiche
    moeglichkeiten durchgehen vorher dann bauen".

    GEMESSEN an seinem Plan (planer_diagnose 13:25 -> 13:45): Helium Fuel
    Block zaehlte 46'836 (156 Hangar + 46'680 aus gerade abgeholten Jobs),
    zwanzig Minuten spaeter 156 - im Spiel lagen 46,68K bei Peanut Motor.
    Die Jobs lieferte Leziris Lezflow, die Blocks gingen an Peanut Motor;
    EVE meldet jeden Hangar bis zu einer Stunde verspaetet und jeden zu
    einer anderen Zeit - dazwischen steht der Posten bei KEINEM.

    DIE REGEL: verschwindet ein Posten aus dem sichtbaren Bestand (Lager +
    Pipeline), ohne dass ein seither gestarteter Job ihn verbraucht hat,
    gilt er noch `frist_s` als UNTERWEGS. Taucht er wieder auf, zaehlt
    wieder nur EVEs Meldung.

    `vorher`/`jetzt` = {type_id: Stueck} beim letzten VOLLSTAENDIGEN Abruf
    und jetzt; `verbraucht` = {type_id: Stueck}, die seit `vorher`
    gestartete Jobs verbraucht haben (Obergrenze ist richtig - lieber zu
    viel erklaert als zu wenig); `unterwegs` = {type_id: [[Stueck,
    gilt_bis], ...]} vom letzten Aufruf; `now` = Zeit dieses Abrufs.
    -> (zuschlag {type_id: Stueck}, unterwegs_neu).

    SICHERUNGEN (jede aus einer benannten Gefahr):
      * NIE MEHR ALS VORHER DA WAR: jetzt + zuschlag <= max(vorher +
        alter Zuschlag, jetzt). Die Regel erfindet nichts, sie haelt nur
        fest (geprueft in aa1530 an 4'000 Zufallsfolgen).
      * KEIN DOPPELTES ZAEHLEN: was wieder auftaucht, zehrt die Eintraege
        auf (aelteste zuerst). Auch ein Zukauf desselben Items zehrt sie
        auf - dann ist die Regel zu vorsichtig, nie zu grosszuegig.
      * DIE FRIST LAEUFT AB DEM ENTDECKEN und wird nie verlaengert: ein
        Eintrag stirbt nach `frist_s`, egal wie oft neu abgerufen wird.
      * UNVOLLSTAENDIGER ABRUF (ein Charakter gescheitert) ist KEIN
        Verschwinden: nichts Neues, nichts aufgezehrt, Altes laeuft weiter.
      * ANDERE LAGE (Bereich, Strukturen, Charaktere geaendert): alles
        weg - der Vergleich waere einer zwischen zwei verschiedenen Fragen.
      * ZU ALTER VERGLEICHSSTAND (> UEBERGABE_VORHER_MAX_S): kein Urteil;
        je laenger der Abstand, desto eher war es ein Verkauf.
      * VERBRAUCH durch Jobs erklaert das Verschwinden und zaehlt nie als
        unterwegs.
      * `nur_abbau` (emm1582): laesst sich das Verschwinden nicht beurteilen
        (Job ohne bekanntes Rezept), entsteht nichts Neues - was wieder
        AUFTAUCHT, zehrt trotzdem auf (vorher zaehlte es dann doppelt).
    REPROCESSING erkennt der Aufrufer (`reprocessed_ids`, emm1582).
    BEWUSST IN KAUF GENOMMEN (dem Nutzer gesagt): wird etwas VERKAUFT oder
    weggeflogen, haelt die Regel es bis zu `frist_s` noch fuer vorhanden.
    """
    def _zahl(x):
        try:
            return max(0, int(x or 0))
        except (TypeError, ValueError):
            return 0
    try:
        now = float(now)
    except (TypeError, ValueError):
        return {}, {}
    if not gleiche_lage:
        return {}, {}
    # 1) abgelaufene Eintraege weg
    lebend = {}
    for _t, _es in (unterwegs or {}).items():
        try:
            _t = int(_t)
        except (TypeError, ValueError):
            continue
        _rest = []
        for _e in (_es or []):
            try:
                _q, _bis = _zahl(_e[0]), float(_e[1])
            except (TypeError, ValueError, IndexError):
                continue
            if _q > 0 and _bis > now:
                _rest.append([_q, _bis])
        if _rest:
            lebend[_t] = sorted(_rest, key=lambda e: e[1])
    _urteil = bool(vollstaendig) and vorher is not None and jetzt is not None
    if _urteil and vorher_ts is not None:
        try:
            if now - float(vorher_ts) > UEBERGABE_VORHER_MAX_S:
                _urteil = False
        except (TypeError, ValueError):
            _urteil = False
    if _urteil:
        _v, _j, _c = {}, {}, {}
        for _ziel, _quelle in ((_v, vorher), (_j, jetzt), (_c, verbraucht)):
            for _t, _q in (_quelle or {}).items():
                try:
                    _ziel[int(_t)] = _zahl(_q)
                except (TypeError, ValueError):
                    continue
        for _t in set(_v) | set(_j):
            _delta = _j.get(_t, 0) - _v.get(_t, 0)
            if _delta > 0:
                # WIEDER DA (oder zugekauft): Eintraege aufzehren.
                _es = lebend.get(_t)
                while _es and _delta > 0:
                    _nimm = min(_delta, _es[0][0])
                    _es[0][0] -= _nimm
                    _delta -= _nimm
                    if _es[0][0] <= 0:
                        _es.pop(0)
                if _es is not None and not _es:
                    lebend.pop(_t, None)
            elif _delta < 0:
                _weg = -_delta - _c.get(_t, 0)
                if _weg > 0 and not nur_abbau:
                    lebend.setdefault(_t, []).append([_weg, now + float(frist_s)])
    zuschlag = {_t: sum(_e[0] for _e in _es) for _t, _es in lebend.items()}
    return {_t: _q for _t, _q in zuschlag.items() if _q > 0}, lebend


REPRO_ERKANNT_AB = 0.25


def reprocessed_ids(vorher, jetzt, verbraucht, unterwegs, karte,
                    ab=REPRO_ERKANNT_AB):
    """WAS WURDE REPROCESSED STATT UEBERGEBEN? (emm1582) -> {type_id}. Rein.

    GEFUNDEN in der Goldfisch-Pruefung 24.12.2026: 1,4 Mio Erz verschwinden,
    die Minerale liegen da - die Uebergabe-Frist hielt das Erz trotzdem noch
    65 min fuer unterwegs, der Bestand zaehlte doppelt und die Einkaufsliste
    war zu klein. Reprocessing ist kein Job, `job_verbrauch_seit` sieht es
    nicht.

    REGEL: fehlt ein Item (oder wird es schon gehalten) und ist mindestens
    EINER seiner Ausgaenge um `ab` der vollen Ausbeute dieser Menge
    gestiegen (Zuwachs plus das, was Jobs davon gleich verbraucht haben),
    gilt es als reprocessed. Ein Zukauf derselben Minerale kann das auch
    ausloesen - dann haelt die Frist nichts, die Liste ist zu GROSS, nie zu
    klein (Regel 3). `karte` = `industry.reprocess_map()`."""
    def _z(d, k):
        try:
            return max(0, int((d or {}).get(k, 0) or 0))
        except (TypeError, ValueError):
            return 0
    aus = set()
    for t in set(vorher or {}) | set(unterwegs or {}):
        e = (karte or {}).get(t)
        if not e or not e.get("out"):
            continue
        fehlt = _z(vorher, t) - _z(jetzt, t) - _z(verbraucht, t)
        for _h in ((unterwegs or {}).get(t) or ()):
            try:
                fehlt = max(fehlt, 0) + max(0, int(_h[0] or 0))
            except (TypeError, ValueError, IndexError):
                continue
        portionen = fehlt / float(max(1, int(e.get("portion") or 1)))
        if portionen <= 0:
            continue
        for m, q in e["out"].items():
            soll = portionen * float(q or 0)
            if soll <= 0:
                continue
            plus = _z(jetzt, m) + _z(verbraucht, m) - _z(vorher, m)
            if plus > 0 and plus >= ab * soll:
                aus.add(t)
                break
    return aus


DOPPELT_OHNE_STAND_S = 600      # Job-Liste ohne Datenstand: so lange gilt's


def doppelt_gemeldet(st, lager, jobs, hangar_ts, geliefert, verbraucht, now,
                     unterwegs=None):
    """DASSELBE STUECK IM HANGAR UND IM JOB (emm1585) - rein.

    NUTZER 24.12.2026: "wie meinst du job zaehlt doppelt?" / "Ja, beheben".
    GEMESSEN ueber den echten Bestands-Abruf (b1585): ein Job stellt 1'000
    her, sie werden abgeliefert - gezaehlt wurden 2'000, weil EVE Hangar und
    Job-Liste getrennt meldet:
      (a) der Hangar zeigt die Ware schon, die aeltere Job-Liste den Job
          noch als fertig;
      (b) A liefert ab und gibt an B weiter: Bs Hangar zeigt sie, As
          Hangar-Stand ist aelter als die Ablieferung - der Job zaehlte bis
          zu einer Stunde als "frisch abgeliefert" mit.
    Danach hielt die Uebergabe-Frist den Ueberschuss noch 65 min fest. Die
    Einkaufsliste war so lange zu klein.

    REGEL: waechst das Lager um ein Item, dessen Job noch mitzaehlt und
    schon abgeliefert sein KANN, zaehlt der Job um diesen Zuwachs weniger.
    Zuwachs, den ein anderer Job erklaert (seit dem vorigen Abruf aus der
    Zaehlung gefallen, weil sein Hangar nachzog), gilt nicht als Beleg -
    ebenso wenig Ware, auf die die Uebergabe-Frist noch wartet (`unterwegs`,
    dieselbe Form wie dort): sie zehrt gleich darauf deren Eintrag auf.
    Die Marke bleibt am JOB, bis er aus der Zaehlung faellt - oder eine
    Job-Liste, die NEUER ist als der Hangar-Stand mit dem Zuwachs, ihn immer
    noch als fertig zeigt: dann war er nicht abgeliefert, der Zuwachs war
    ein Zukauf, und er zaehlt wieder voll.

    `st` = Zustand vom letzten Aufruf (None = kein Vergleich moeglich),
    `lager` = {type_id: Stueck} nur Hangar, `jobs` = {job_id: {"pid", "q",
    "art": "ready"/"fresh"/"active", "ts": Ende bzw. Ablieferung,
    "jobs_ts": Datenstand der Job-Liste}} - alles, was gerade mitzaehlt,
    `hangar_ts` = juengster Hangar-Stand, `geliefert` = {job_id: Zeit der
    Ablieferung}, `verbraucht` = {type_id: Stueck} der Jobs, die beim vorigen
    Abruf noch fehlten (hebt nur einen Zuwachs an, begruendet nie einen).
    -> (abzug {type_id: Stueck}, korrektur {type_id: Stueck}, Zustand).

    `korrektur`: beim ERSTEN Abruf gibt es keinen Vergleich, die Ware kann
    da schon doppelt gezaehlt sein. Zeigt sich beim naechsten Abruf, dass der
    Job schon VOR jenem Hangar-Stand abgeliefert war, stand sie doppelt im
    vorigen Bestand - hoechstens so viel, wie damals im Hangar lag. Die
    Uebergabe-Frist zieht das vom Vergleichsstand ab.

    BEWUSST (Regel 3): kauft man genau das zu, was man gerade abgeliefert
    hat, ist die Liste bis zum naechsten Hangar-Stand zu gross, nie zu klein.
    """
    marken, offen, abzug, korr = {}, {}, {}, {}
    alt_jobs = (st or {}).get("jobs") or {}
    alt_mark = (st or {}).get("marken") or {}
    alt_lager = (st or {}).get("lager") or {}
    for jid, m in alt_mark.items():
        j = jobs.get(jid)
        if j is None:
            continue
        if j["art"] == "ready":
            if (now - m[2] > DOPPELT_OHNE_STAND_S if j.get("jobs_ts") is None
                    else j["jobs_ts"] >= m[1]):
                continue                         # doch nicht abgeliefert
        elif j["art"] != "fresh":
            continue
        marken[jid] = [min(m[0], j["q"]), m[1], m[2]]

    def _kann(j):
        """Kann das Erzeugnis schon in einem gemeldeten Hangar liegen?"""
        if j.get("ts") is None or hangar_ts is None or j["ts"] > hangar_ts:
            return False
        if j["art"] == "fresh":
            return True
        return j["art"] == "ready" and (j.get("jobs_ts") is None
                                        or j["jobs_ts"] < hangar_ts)
    kand = {}
    for jid, j in jobs.items():
        if _kann(j):
            kand.setdefault(j["pid"], []).append((j["ts"], str(jid), jid))
    if st is None:
        offen = {jid: hangar_ts for es in kand.values() for _a, _b, jid in es
                 if lager.get(jobs[jid]["pid"], 0) > 0}
    else:
        erklaert = {}
        for jid, (pid, q) in alt_jobs.items():
            if jid not in jobs and jid in geliefert:
                n = q - (alt_mark.get(jid) or [0])[0]
                erklaert[pid] = erklaert.get(pid, 0) + max(0, n)
        for pid, es in kand.items():
            plus = (lager.get(pid, 0) - alt_lager.get(pid, 0)
                    - erklaert.get(pid, 0)
                    - sum(e[0] for e in ((unterwegs or {}).get(pid) or ())
                          if e[1] > now))
            if plus <= 0:
                continue
            plus += max(0, (verbraucht or {}).get(pid, 0))
            for _ts, _s, jid in sorted(es):
                da = (marken.get(jid) or [0])[0]
                n = min(plus, jobs[jid]["q"] - da)
                if n > 0:
                    marken[jid] = [da + n, hangar_ts, now]
                    plus -= n
        for jid, ts in ((st.get("offen") or {}).items()):
            if jid in jobs:
                offen[jid] = ts
            elif jid in alt_jobs and geliefert.get(jid) is not None \
                    and geliefert[jid] <= ts:
                pid, q = alt_jobs[jid]
                n = max(0, q - (alt_mark.get(jid) or [0])[0])
                korr[pid] = min(korr.get(pid, 0) + n, alt_lager.get(pid, 0))
    for jid, m in marken.items():
        pid = jobs[jid]["pid"]
        abzug[pid] = abzug.get(pid, 0) + m[0]
    return ({t: q for t, q in abzug.items() if q > 0},
            {t: q for t, q in korr.items() if q > 0},
            {"lager": dict(lager), "marken": marken, "offen": offen,
             "jobs": {jid: (j["pid"], j["q"]) for jid, j in jobs.items()}})


def halte_abbauen(unterwegs, neue_jobs, frist_s=UEBERGABE_FRIST_S):
    """EIN JOB STEHT ERST JETZT IN DER LISTE (emm1582) - rein.

    EVE meldet Hangar und Jobs getrennt: das Material war schon weg, der Job
    noch nicht da - es galt als unterwegs, und als der Job auftauchte, blieb
    der Eintrag trotzdem stehen. `neue_jobs` = [(Startzeit, {Material:
    Stueck})] der Jobs, die beim vorigen Abruf noch fehlten. Abgebaut werden
    nur Eintraege, die NACH dem Start des Jobs entstanden sind - ein frueher
    entdecktes Verschwinden kann er nicht erklaeren. -> neue Eintraege."""
    aus = {}
    for t, es in (unterwegs or {}).items():
        try:
            aus[int(t)] = [[int(e[0]), float(e[1])] for e in (es or ())]
        except (TypeError, ValueError, IndexError):
            continue
    for start, mats in (neue_jobs or ()):
        for m, q in (mats or {}).items():
            for e in sorted(aus.get(m) or [], key=lambda x: x[1]):
                if q <= 0:
                    break
                if e[1] - float(frist_s) < float(start):
                    continue
                n = min(q, e[0])
                e[0] -= n
                q -= n
    return {t: [e for e in es if e[0] > 0] for t, es in aus.items()
            if any(e[0] > 0 for e in es)}


def bestand_ohne_unterwegs(stock, unterwegs):
    """Der Bestand OHNE den Zuschlag der Uebergabe-Frist (emm1582): beim
    Einfrieren wird nur gespeichert, was EVE wirklich meldet. Der Zuschlag
    ist eine Annahme fuer 65 min; im Schnappschuss stuende sie fuer immer
    (dort gilt das Maximum aus eingefroren und live). Rein."""
    aus = {}
    for t, q in (stock or {}).items():
        try:
            n = int(q) - max(0, int((unterwegs or {}).get(int(t), 0) or 0))
        except (TypeError, ValueError):
            aus[t] = q
            continue
        if n > 0:
            aus[t] = n
    return aus


LADE_FRIST_S = 300.0


def lade_knopf_zustand(auto, geladen_ts, geladen_hub, hub, now,
                       frist_s=LADE_FRIST_S, fehlt=0):
    """DER LADE-KNOPF EINER SEITE (emm1533) -> (zeigen, blinken, Alter in s
    oder None). Rein.

    Nutzer 22.12.2026 auf den Discord-Wunsch "nicht so viele automatische
    Ladungen": ein Schalter; wer die Automatik ausschaltet, bekommt auf
    jeder Seite den Lade-Knopf an derselben Stelle, das Alter der Preise
    daneben, und der Knopf blinkt, wenn die Preise FEHLEN, aelter als
    `frist_s` sind oder zu einem ANDEREN Hub gehoeren. Mit Automatik: nichts
    zeigen, nie blinken - die Seiten bleiben, wie sie waren."""
    if auto:
        return (False, False, None)
    if not geladen_ts:
        return (True, True, None)
    alter = max(0.0, float(now) - float(geladen_ts))
    # (emm1539) `fehlt` = Zeilen der Seite OHNE Preis (z. B. eben erst auf
    # die Shopping list gelegt): dann blinkt der Knopf, egal wie frisch der
    # letzte Abruf ist - fuer diese Zeilen gab es noch keinen.
    return (True, bool(geladen_hub != hub or alter > float(frist_s)
                       or int(fehlt or 0) > 0), alter)


def job_verbrauch_seit(jobs, seit_ts, mats_fn):
    """WAS HABEN JOBS SEIT `seit_ts` VERBRAUCHT? (emm1531, fuer die
    Uebergabe-Frist) - rein. -> ({material: Stueck}, unbekannt).

    `jobs` = flache Liste von Job-Eintraegen ALLER Charaktere (laufend,
    fertig UND abgeliefert - ein kurzer Job kann zwischen zwei Abrufen
    starten und enden), `seit_ts` = der AELTESTE Datenstand von EVEs
    Hangar-Meldungen beim vorigen Abruf (nicht die Wanduhr des Abrufs: ein
    kurz davor gestarteter Job zeigt seinen Verbrauch erst im naechsten
    Hangar-Stand - mit der Wanduhr bliebe der unerklaert und gaelte als
    "unterwegs", die gefaehrliche Richtung). `mats_fn(job)` -> [(material,
    Stueck je Run)] oder None, wenn das Rezept unbekannt ist.

    `unbekannt` > 0 heisst: mindestens ein Job im Zeitraum laesst sich
    nicht erklaeren (Rezept fehlt, Startzeit unlesbar, kein Zeitpunkt) -
    der Aufrufer faellt dann KEIN Urteil (lieber die alte Luecke als eine
    erfundene Menge). Abgebrochene Jobs zaehlen nicht."""
    import datetime as _dt
    if not seit_ts:
        return {}, 1
    out, unbekannt = {}, 0
    for j in (jobs or []):
        if not isinstance(j, dict) or j.get("status") in ("cancelled",
                                                          "reverted"):
            continue
        try:
            st = _dt.datetime.fromisoformat(
                str(j.get("start_date") or "").replace("Z", "+00:00")
            ).timestamp()
        except (ValueError, TypeError):
            unbekannt += 1
            continue
        if st <= float(seit_ts):
            continue
        try:
            runs = max(0, int(j.get("runs") or 0))
        except (TypeError, ValueError):
            runs = 0
        try:
            mats = mats_fn(j)
        except Exception:
            mats = None
        if mats is None:
            unbekannt += 1
            continue
        for m, q in mats:
            try:
                out[int(m)] = out.get(int(m), 0) + int(q) * runs
            except (TypeError, ValueError):
                continue
    return out, unbekannt


def lag_verbrauch(jobs_alle, seit_ts, mats_je_run):
    """Material, das Jobs NACH dem letzten ESI-Bestandsstand schon
    verbraucht haben (emm424, Nutzer: "die Warnung finde ich gut" - der
    Materials-Reiter zeigte "covered" fuer 1'858 Technetium, im Spiel lagen
    nur noch 391: ein Job hatte 1'467 verbraucht, ESI meldet den Hangar
    aber nur etwa stuendlich neu). Rein, nur AUSKUNFT - rechnet nichts um.

    `jobs_alle` = {product_tid: [job {status, start_date, runs,
    activity_id, product_type_id}]} (alle Jobs der Bau-Charaktere, egal
    welchem Plan zugeordnet - der Hangar ist gemeinsam), `seit_ts` =
    Zeitpunkt des ESI-Bestands (epoch) oder None, `mats_je_run(pid, act)`
    = [(material, menge je Run)] oder None. Mit BASISmengen (ohne ME)
    ist das Ergebnis eine Obergrenze - daher "bis zu".
    Rueckgabe {material: Menge}; ohne Zeitpunkt {}."""
    import datetime as _dt
    if not seit_ts:
        return {}
    out = {}
    for _pid, js in (jobs_alle or {}).items():
        for j in (js or []):
            if j.get("status") not in ("active", "paused", "ready"):
                continue
            try:
                st = _dt.datetime.fromisoformat(
                    str(j.get("start_date") or "").replace("Z", "+00:00")
                ).timestamp()
            except (ValueError, TypeError):
                continue
            if st <= float(seit_ts):
                continue
            try:
                mats = mats_je_run(int(j.get("product_type_id") or _pid),
                                   int(j.get("activity_id") or 0)) or []
            except Exception:
                mats = []
            runs = max(0, int(j.get("runs") or 0))
            for m, q in mats:
                out[int(m)] = out.get(int(m), 0) + int(q) * runs
    return out


def laufend_verbraucht(build_runs, build_mats, laufend):
    """Wie viel von jedem Material steckt schon in LAUFENDEN Jobs?

    WOZU (Nutzer-Befund 25.09.2026: "es fehlen anscheinend Silicon Diborite,
    das ist aber neu, die haben nicht immer gefehlt"). Gemessen an seinen
    Zahlen: der Plan braucht 22'932 Silicon Diborite, im Hangar liegen noch
    9'913, es fehlen 13'019. Gleichzeitig laufen 143 von 194 Runs Titanium
    Carbide, und jeder davon frisst laut SDE 100 Silicon Diborite - 14'300
    Stueck, die im Spiel also laengst weg sind.

    Das ist KEIN Fehler in der Rechnung, sondern eine Luecke in der
    AUSKUNFT: die Einkaufsliste zaehlt den Bedarf eines laufenden Jobs
    weiter mit (sein Erzeugnis ist ja noch nicht da), und der Nutzer sieht
    nur "fehlt". Nutzer-Entscheid: die Rechnung bleibt, wie sie ist (lieber
    zu viel als zu wenig, Regel 3) - aber die Zeile sagt jetzt, warum.

    Gerechnet wird mit denselben Zahlen wie `restbedarf_map`: die Mengen in
    `build_mats[t]` gelten fuer ALLE `build_runs[t]` Runs, also anteilig.
    ABGERUNDET, und die laufenden Runs sind auf die Plan-Runs gedeckelt -
    eine Auskunft darf lieber zu wenig behaupten als zu viel.

    Rein und ohne Fenster pruefbar. `laufend` ist {type_id: laufende Runs}.
    Rueckgabe: {material_id: Menge, die in laufenden Jobs steckt}.
    """
    aus = {}
    for t, mats in (build_mats or {}).items():
        try:
            runs_t = int((build_runs or {}).get(t, 0) or 0)
            lauf_t = int((laufend or {}).get(t, 0) or 0)
        except (TypeError, ValueError):
            continue
        if runs_t <= 0 or lauf_t <= 0:
            continue
        lauf_t = min(lauf_t, runs_t)
        for m in (mats or []):
            try:
                _mid, _jq = int(m[0]), int(m[1])
            except (TypeError, ValueError, IndexError):
                continue
            if _jq <= 0:
                continue
            aus[_mid] = aus.get(_mid, 0) + (_jq * lauf_t) // runs_t
    return {k: v for k, v in aus.items() if v > 0}


def plan_offene_runs(plan, type_id, zuordnung, ausser=()):
    """Offene Runs eines gespeicherten Plans fuer ein Item (emm429): Bau-Runs
    des Schnappschusses minus die Runs der Jobs, die ihm schon gehoeren.
    `zuordnung` wie `store.job_zuordnung_fuer_plan`; `ausser` = job_ids, die
    gerade gefragt werden (ein Prioritaets-Job gehoert dem Plan vorlaeufig
    schon und darf seinen eigenen Rest nicht verbrauchen). Ohne
    Schnappschuss None (unbekannt). Rein."""
    _snap = ((plan or {}).get("frozen") or {}).get("plan_snapshot")
    _br = _snap.get("build_runs") if isinstance(_snap, dict) else None
    if not isinstance(_br, dict):
        return None
    try:
        _t = int(type_id)
        _plan_r = int(_br.get(str(_t), _br.get(_t, 0)) or 0)
    except (TypeError, ValueError):
        return None
    _aus = {int(j) for j in (ausser or ())}
    _belegt = 0
    for _jid, _e in (zuordnung or {}).items():
        try:
            if int(_jid) in _aus or int((_e or {}).get("type_id") or 0) != _t:
                continue
            _belegt += int((_e or {}).get("runs") or 0)
        except (TypeError, ValueError):
            continue
    return max(0, _plan_r - _belegt)


def job_vorschlag(runs, kandidaten_rest):
    """Welcher Plan hat GENAU so viele offene Runs wie der Job? (emm429,
    Nutzer: "wie weiss ich, wie ich die assignment Frage beantworten soll")

    `kandidaten_rest` = [(plan_id, offene Runs | None)] in Bau-Prioritaet.
    Nur ein exakter Treffer schlaegt etwas vor - "passt irgendwie hinein"
    waere geraten. Bei mehreren gewinnt die hoehere Prioritaet. Rein."""
    try:
        _r = int(runs)
    except (TypeError, ValueError):
        return None
    if _r <= 0:
        return None
    for _pid, _rest in (kandidaten_rest or []):
        if _rest is not None and int(_rest) == _r:
            return _pid
    return None


def zuordnung_uebersicht(details, plan_id, meine_items, offene_ids, keiner="-"):
    """Zeilen fuer "Job assignments" (emm427, Nutzer: eine bestaetigte
    Zuordnung liess sich nie mehr aendern - Particle Accelerator Unit lag
    bei Modules 1, gebaut war sie fuer Caldari).

    Gezeigt werden (rein, ohne Fenster pruefbar):
      * jeder Job, der DIESEM Plan gehoert;
      * Jobs fuer Items, die dieser Plan baut, die einem anderen OFFENEN Plan
        gehoeren oder "keinem" - so kann man einen Job von beiden Seiten
        zurueckholen. Jobs abgeschlossener Plaene bleiben draussen (sonst
        stuenden hunderte alte Eintraege in der Liste).
    `details` wie `store.job_zuordnung_details`. Rueckgabe: Liste
    [{job_id, plan_id, type_id, runs, quelle, ts}], nach Item und Job sortiert.
    """
    _mein = str(plan_id)
    _items = {int(t) for t in (meine_items or ())}
    _offen = {str(i) for i in (offene_ids or ())}
    raus = []
    for _jid, _e in (details or {}).items():
        try:
            _t = int((_e or {}).get("type_id") or 0)
            _pid = str((_e or {}).get("plan_id"))
        except (TypeError, ValueError):
            continue
        if _pid == _mein:
            pass
        elif _t in _items and (_pid in _offen or _pid == str(keiner)):
            pass
        else:
            continue
        _z = dict(_e)
        _z["job_id"] = int(_jid)
        raus.append(_z)
    raus.sort(key=lambda z: (int(z.get("type_id") or 0), z["job_id"]))
    return raus


def offene_job_fragen(jobs, plan_runs, is_react, vergeben, umstritten,
                      seit_ts, umstritten_seit=None):
    """STUFE C, Teil 2: die Jobs, bei denen die Zuordnung WIRKLICH offen ist.

    Uebrig bleibt genau der Fall, den weder ein Klick noch die
    Eindeutigkeit loesen kann: ZWEI gespeicherte Plaene bauen dasselbe Item,
    ESI meldet einen gelieferten Job, und niemand kann sagen, zu wem er
    gehoert. Bisher zaehlte er deshalb fuer GAR KEINEN Plan (sicher, aber
    man kauft dauerhaft zu viel). Nutzer-Entscheid 24.09.2026: **einmal
    fragen und die Antwort an der job_id merken.**

    Was hier NICHT auftaucht (und warum):
      * Jobs mit Zuordnung - die Frage ist beantwortet, auch wenn die
        Antwort "keiner" war (`store.PLAN_KEINER`);
      * Jobs, deren Aktivitaet nicht zur Stufe passt - die kann der Plan
        gar nicht gebaut haben;
      * Jobs von vor dem Einfrieren.
    SEIT emm792 (Audit 31.10.2026) wird auch ein UEBERGROSSER Job gefragt
    (60 Runs bei 50 geplanten): "stammt sicher von woanders" war geraten -
    der Nutzer baut ausdruecklich auch mal mehr Runs als geplant. Vorher
    war so ein Job NIRGENDS zuordenbar (Klick verlangt exakte Runs,
    Signatur den exakten Rest, der Deckel uebersprang ihn): die
    Reservierung fror dauerhaft ein, waehrend die Fortschritts-Anzeige
    (ohne Job-Deckel) "fertig" sagte - zwei Wahrheiten. Die Mengen-Deckel
    der Leser (delivered_sicher, _reserve_map_mitlaufend: min/max) kappen
    eine Antwort ohnehin auf die Plan-Runs.

    Rein und ohne Fenster pruefbar. Rueckgabe: Liste
    [{job_id, type_id, runs, fertig_ts}], aelteste zuerst - damit die
    Reihenfolge im Dialog nicht an der Listenfolge von ESI haengt.
    """
    if not jobs or not plan_runs:
        return []
    try:
        _seit = float(seit_ts)
    except (TypeError, ValueError):
        return []
    _pr = {int(t): int(r or 0) for t, r in (plan_runs or {}).items()}
    _um = {int(t) for t in (umstritten or set())}
    raus = []
    for j in (jobs or []):
        try:
            jid = int(j["job_id"])
            tid = int(j["product_type_id"])
            runs = int(j.get("runs") or 0)
        except (KeyError, TypeError, ValueError):
            continue
        if runs <= 0 or jid in (vergeben or {}):
            continue
        # dieselbe Zeit-Regel wie in `job_zuordnen_eindeutig`: was dort
        # eindeutig ist, wird hier nicht gefragt.
        if not job_umstritten(tid, j.get("start_ts"), _um, umstritten_seit):
            continue          # eindeutig - dafuer gibt es keine Frage
        grenze = _pr.get(tid, 0)
        if grenze <= 0:
            continue
        akt = j.get("activity_id")
        if (is_react or {}).get(tid):
            if akt not in (9, 11):
                continue
        elif akt != 1:
            continue
        try:
            fts = float(j.get("fertig_ts") or 0)
        except (TypeError, ValueError):
            continue
        if fts < _seit:
            continue
        raus.append({"job_id": jid, "type_id": tid, "runs": runs,
                     "fertig_ts": fts, "laeuft": bool(j.get("laeuft")),
                     "start_ts": j.get("start_ts")})
    raus.sort(key=lambda d: (d["fertig_ts"], d["job_id"]))
    return raus


def delivered_sicher(geliefert, plan_runs, umstritten, belegt=None):
    """Von den ESI-gelieferten Runs NUR das, was diesem Plan sicher gehoert.

    WOZU (Befund 21.09.2026, nachgestellt): `_frozen_auto_checked` ordnet
    einen gelieferten Job allein ueber Item + Aktivitaet + Zeitpunkt zu -
    ESI sagt naemlich NICHT, zu welchem Bauplan ein Job gehoert. Bauen zwei
    eingefrorene Plaene dieselbe Reaktion, bekommen BEIDE dieselben Runs
    angerechnet. In der Messung: ein Job ueber 2'250 Runs, Plan A braucht
    2'250 (richtig), Plan B nur 400 - und bekam trotzdem 2'250 gutge-
    schrieben. Beider Einkaufsliste fiel auf leer, obwohl Plan B nie etwas
    gebaut hatte. Nutzer-Bild dazu: "ich muss staendig Reactions nachbauen,
    es gehen aber bei anderen Plaenen die Runs zurueck".

    DIE TRENNUNG, die diese Funktion durchzieht: eine GERATENE Zuordnung
    darf die ANZEIGE steuern (Zeile einfaerben, Punkt setzen) - dort kostet
    ein Irrtum nichts. Sie darf NICHT den Restbedarf steuern: dort kostet
    ein Irrtum Material, weil die Einkaufsliste zu klein wird und der
    Nutzer vor dem Reaktor steht (Regel 3). Deshalb rechnet die
    Einkaufsliste mit DIESER Karte.
    UEBERHOLT SEIT STUFE C (26.09.2026), hier am 24.10.2026
    nachgezogen: die ANZEIGE liest inzwischen EBENFALLS diese Karte
    (`_bd_runplan_delivered = dict(_bd_runplan_delivered_sicher)`).
    Es gibt also nur noch EINE Wahrheit auf dem Bildschirm. Der alte
    Satz "die Anzeige weiter mit der vollen" stand hier bis heute und
    hat prompt zu einer falschen Auskunft an den Nutzer gefuehrt.

    Zwei Sicherungen:
      1. DECKEL auf die Plan-Runs - kein Job kann mehr abbuchen, als der
         Plan ueberhaupt vorhat.
      2. UMSTRITTENE Items zaehlen GAR NICHT. Beansprucht ein anderer
         gespeicherter Plan dasselbe Item, laesst sich der Job nicht
         zuordnen; dann lieber zu viel einkaufen als zu wenig.

    `belegt` HEBT SICHERUNG 2 AUF - aber nur, wo es etwas zu belegen gibt
    (Stufe B, 21.09.2026): {type_id: Runs} aus Jobs, die diesem Plan
    nachweislich gehoeren, weil du ihre Zeile angeklickt hast und ESI
    danach den passenden Job gemeldet hat. Diese Runs sind keine Vermutung
    mehr, also darf der Streit sie nicht mehr verwerfen - sonst wuerde
    ausgerechnet der belegte Fortschritt verschenkt und du kauftest dauerhaft
    zu viel. Der DECKEL gilt auch fuer sie.

    Rein und ohne Fenster pruefbar. `umstritten` ist die Menge der
    type_ids, die mindestens ein ANDERER Plan ebenfalls beansprucht.
    """
    aus = {}
    _bel = {int(t): int(n or 0) for t, n in (belegt or {}).items() if n}
    for t, n in (geliefert or {}).items():
        t = int(t)
        if t in (umstritten or set()):
            # Umstritten: nur was BELEGT ist, zaehlt - der Rest ist geraten.
            _b = _bel.get(t, 0)
            _d = int((plan_runs or {}).get(t, 0) or 0)
            if _b > 0 and _d > 0:
                aus[t] = min(_b, _d)
            continue
        n = int(n or 0)
        if n <= 0:
            continue
        deckel = int((plan_runs or {}).get(t, 0) or 0)
        if deckel <= 0:
            continue
        aus[t] = min(n, deckel)
    return aus


def fehlt_spalte(fehlt_hangar, fehlt_live):
    """Zahl fuer die Spalte "Missing" im Materialien-Reiter: (menge, von_live).

    Nutzer 27.09.2026 (Basilisk x28): Mexallon "Owned 1.98M, Missing -",
    daneben rot "counted 0 - 748'440 missing for the remaining runs". Die
    Spalte rechnete Benoetigt minus HANGAR, der Status mit dem Bestand, der
    fuer DIESEN Plan zaehlt (andere Plaene haben reserviert). Die Spalte log
    also in die gefaehrliche Richtung - "genug da" -, waehrend die
    Einkaufsliste richtig kaufte. Jetzt zeigt sie mindestens den
    Live-Fehlbedarf; `von_live` sagt, dass die Zahl von dort kommt.
    """
    _h = max(0, int(fehlt_hangar or 0))
    _l = max(0, int(fehlt_live or 0))
    if _l > _h:
        return _l, True
    return _h, False


def stufe_status(abgedeckt, laufend, bereit):
    """Zustand einer Runplaner-Stufe (emm433): "offen" (noch nicht alles
    abgedeckt), "im_bau" (abgedeckt, aber Jobs laufen), "bereit" (alles
    fertig gebaut, mindestens ein Job ist noch nicht abgeholt) oder
    "erledigt" (fertig und alles abgeliefert bzw. von Hand abgehakt). Rein."""
    if not abgedeckt:
        return "offen"
    if int(laufend or 0) > 0:
        return "im_bau"
    if int(bereit or 0) > 0:
        return "bereit"
    return "erledigt"


def stufen_licht_weg(vorher, koepfe):
    """Wohin das Licht im Run planner laeuft (emm1874): `vorher` = {Stufen, die
    schon als fertig gezeigt wurden}, `koepfe` = [(Stufe, fertig, zu tun)] von
    oben nach unten. -> (Start, Ziel) oder None.

    Start = die oberste NEU fertige Stufe, Ziel = die erste offene unter der
    letzten neu fertigen - zuerst eine, in der es etwas zu TUN gibt (laeuft
    dort schon alles, zeigte das Licht auf eine Stufe zum Warten). Ist
    darunter nichts offen, None: dann leuchtet nur der Start. Rein."""
    neu = [i for i, (k, f, _z) in enumerate(koepfe) if f and k not in vorher]
    if not neu:
        return None
    offen = [(k, z) for k, f, z in koepfe[neu[-1] + 1:] if not f]
    return koepfe[neu[0]][0], next(
        (k for k, z in offen if z), offen[0][0] if offen else None)


def enden_als_zutat(enden, build_runs, product_to_bp, bp_materials):
    """Endprodukte, die ein ANDERES Bau-Item des Plans als Zutat braucht
    (emm432, Nutzer: Linsen-Buendel - Multifrequency XL und Ultraviolet XL
    sind Enden UND Zutat von Scorch XL / Gleam XL; der Runplaner plante sie
    gleichzeitig in der Endprodukt-Stufe, obwohl Scorch/Gleam sie ZUERST
    brauchen). Nutzer-Entscheid "Ganz nach vorn": solche Enden laufen in
    der Stufe davor (Komponenten). Rein. -> set(type_id)."""
    _enden = {int(e) for e in (enden or ())}
    raus = set()
    for y, runs in (build_runs or {}).items():
        try:
            if int(runs or 0) < 1:
                continue
            bp = (product_to_bp or {}).get(y) or (product_to_bp or {}).get(int(y))
            if not bp:
                continue
            for m, _q in ((bp_materials or {}).get((bp[0], bp[1])) or []):
                if int(m) in _enden and int(m) != int(y):
                    raus.add(int(m))
        except (TypeError, ValueError, IndexError):
            continue
    return raus


def haken_stufe_umziehen(sammlung, tids, alt="end", neu="component"):
    """Haken-Schluessel eines Items, das die Stufe gewechselt hat, mitnehmen
    (emm432: Zutat-Enden wandern von "end" nach "component" - ohne Umzug
    stuenden ihre Haken auf Zeilen, die es nicht mehr gibt, und die schon
    gestarteten Runs gaelten wieder als offen = Material doppelt).
    Formen: "stufe|cid|tid[|wN]" (Zeilen-Haken) und "stufe|tid" (erledigte
    Runs). Set -> Set, Dict -> Dict (Werte bleiben; trifft ein Umzug auf
    einen vorhandenen neuen Schluessel, gewinnt der groessere Wert). Rein."""
    _t = {str(int(x)) for x in (tids or ())}

    def _neu(k):
        p = str(k).split("|")
        if p and p[0] == alt and ((len(p) >= 3 and p[2] in _t)
                                  or (len(p) == 2 and p[1] in _t)):
            return "|".join([neu] + p[1:])
        return k
    if isinstance(sammlung, dict):
        raus = {}
        for k, v in sammlung.items():
            nk = _neu(k)
            if nk in raus:
                try:
                    raus[nk] = max(raus[nk], v)
                except TypeError:
                    pass
            else:
                raus[nk] = v
        return raus
    return {_neu(k) for k in (sammlung or ())}


# RESTBEDARF AN INVENTION-MATERIAL EINES EINGEFRORENEN PLANS (emm1381).
#
# NUTZER 12.12.2026 (Rigs T2 Plan, eingefroren 29.11.): "check mal warum der
# Rigs T2 Bauplan die einkaufsliste wieder soviel Decryptoren und datacores
# haben will" - die Liste verlangte 117 Parity / 445 Symmetry / 394 Electronic
# Engineering, im Run planner waren noch 39 Versuche offen.
#
# GEMESSEN: `_inv_verbraucht_esi` deckelte den Verbrauch je Blaupause auf die
# Versuche, die die Invention-KARTE gerade plant. Die Karte rechnet aus
# "Runs des Plans minus eigene T2-Kopien" - mit jeder erfundenen Kopie plant
# sie WENIGER, also zaehlte immer weniger als verbraucht, und eine fertige
# Blaupause (0 Versuche) gar nicht mehr: 156 - 39 = 117, 487 - 42 = 445,
# 472 - 2 x 39 = 394 (seine drei Zahlen). ZWEITER FEHLER an derselben Zeile:
# gekauft wurde gegen max(Einfrier-Bestand, live) - sein Hangar hatte 0
# Symmetry, gerechnet wurde mit den 98 vom 29.11. (vierte Fundstelle des
# Einfrier-Merge nach emm636/671/1183).
#
# JETZT: je Blaupause  Rest = Versuche des PLANS - gefahrene Versuche (ESI).
# REGEL 3 dazu: braucht die Karte MEHR (Pech bei der Erfolgschance), gilt
# ihre Zahl - abzueglich der Versuche, deren Kopien ESI noch nicht zeigen
# kann (laufende Jobs, frisch abgelieferte). Sobald das T2-Produkt gebaut
# wird, verbraucht der Bau die Kopien; die Karte ist dann kein Mass mehr und
# es gilt nur noch der Plan.
INV_KOPIE_VERZUG_S = 65 * 60     # ESI cacht Blaupausen rund eine Stunde


def inv_jobs_zaehlen(aktiv, geliefert, seit_ts, bps, iso_ts, jetzt,
                     verzug=INV_KOPIE_VERZUG_S):
    """Invention-Jobs eines eingefrorenen Plans zaehlen. `aktiv` = laufende
    / fertige, nicht abgelieferte Jobs, `geliefert` = abgelieferte (mit
    `completed_date`). Nur Aktivitaet 8, nur Blaupausen `bps`, nur Jobs, die
    NACH dem Einfrieren gestartet wurden, je job_id einmal. Rein.
    -> (gefahren {bp: Versuche}, schwebend {bp: Versuche, deren Kopien ESI
    noch nicht zeigen kann: laufend oder vor weniger als `verzug` Sekunden
    abgeliefert; ohne Ablieferzeit gilt ein Job NICHT als schwebend})."""
    try:
        seit = float(seit_ts)
    except (TypeError, ValueError):
        return {}, {}
    bps = {int(b) for b in (bps or ())}
    gef, schw, gesehen = {}, {}, set()
    for liste, laeuft in ((aktiv, True), (geliefert, False)):
        for j in (liste or []):
            try:
                if int(j.get("activity_id") or 0) != 8:
                    continue
                bp = int(j.get("product_type_id") or 0)
                n = int(j.get("runs") or 0)
                jid = j.get("job_id")
            except (TypeError, ValueError, AttributeError):
                continue
            if bp not in bps or n <= 0:
                continue
            if jid is not None:
                if int(jid) in gesehen:
                    continue
                gesehen.add(int(jid))
            ts = iso_ts(j.get("start_date"))
            if ts is None or float(ts) < seit:
                continue
            gef[bp] = gef.get(bp, 0) + n
            frisch = laeuft
            if not laeuft:
                cd = iso_ts(j.get("completed_date"))
                frisch = cd is not None and float(jetzt) - float(cd) < float(verzug)
            if frisch:
                schw[bp] = schw.get(bp, 0) + n
    return gef, schw


def jobs_dieses_plans(jobs, pid, zuordnung, strittig=()):
    """BAU-JOBS, DIE DIESEM PLAN GEHOEREN KOENNEN (emm1582) - rein.

    GEFUNDEN in der Goldfisch-Pruefung 24.12.2026: zwei offene Plaene mit
    demselben T2-Schiff - baute der obere, galten seine Jobs auch beim
    unteren als "Bau begonnen", und dort verschwanden die Invention-Zeilen
    (30 noetige Versuche -> 0).

    Raus faellt ein Job, den `job_zuordnung` einem ANDEREN Plan (oder
    keinem) zuschreibt. Baut ein vorrangiger Plan dasselbe Item (`strittig`
    = Produkt-IDs), zaehlt nur, was ausdruecklich DIESEM Plan zugeordnet ist
    - lieber eine Zeile zu viel als fehlende Kopien (Regel 3)."""
    aus = []
    streit = {int(x) for x in (strittig or ())}
    for j in (jobs or ()):
        try:
            z = (zuordnung or {}).get(int(j.get("job_id") or 0))
            tid = int(j.get("product_type_id") or 0)
        except (TypeError, ValueError, AttributeError):
            continue
        if z is not None and str(z) != str(pid):
            continue
        if z is None and tid in streit:
            continue
        aus.append(j)
    return aus


JOBS_ALT_MAX_S = 3 * 3600


def jobs_letzter_stand(merk, jetzt, max_alter=JOBS_ALT_MAX_S):
    """DIE LETZTE GUTE JOBLISTE EINES CHARAKTERS (emm1582) - rein.

    GEFUNDEN in der Goldfisch-Pruefung 24.12.2026: scheitert der Job-Abruf
    EINES Charakters, fehlten alle seine laufenden Jobs - die Zeilen standen
    wieder als offen da (0 -> 30 Versuche), obwohl alles laeuft. Blaupausen
    behalten in dem Fall laengst ihren alten Vollstand; Jobs jetzt auch.

    `merk` = (Zeitpunkt, Jobs) des letzten gelungenen Abrufs. -> Kopien mit
    der Marke `alt_stand`, oder None, wenn es keine gibt oder sie aelter als
    `max_alter` ist. Was davon als Bestand zaehlt: `alt_job_zaehlt`."""
    try:
        ts, jobs = merk
        if float(jetzt) - float(ts) > float(max_alter):
            return None
        return [dict(j, alt_stand=True) for j in jobs]
    except (TypeError, ValueError):
        return None


def alt_job_zaehlt(ende_ts, asset_ts):
    """Zaehlt das Erzeugnis eines FERTIGEN Jobs aus einer alten Jobliste als
    Bestand? (emm1582) Er kann inzwischen abgeliefert sein - dann liegt es
    schon im Hangar. Sicher noch nicht dort ist es nur, wenn der Job nach
    EVEs Hangar-Stand fertig wurde. Unbekannt = nein (Regel 3). Rein."""
    try:
        return float(ende_ts) > float(asset_ts)
    except (TypeError, ValueError):
        return False


def inv_bau_begonnen(aktiv, geliefert, seit_ts, produkt, iso_ts):
    """{Blaupause}, deren T2-PRODUKT seit dem Einfrieren schon gebaut wird
    (Fertigungs-Job, laufend oder abgeliefert). `produkt` = {bp: Produkt}.
    Rein."""
    try:
        seit = float(seit_ts)
    except (TypeError, ValueError):
        return set()
    von = {}
    for bp, tid in (produkt or {}).items():
        try:
            von[int(tid)] = int(bp)
        except (TypeError, ValueError):
            continue
    aus = set()
    for liste in (aktiv, geliefert):
        for j in (liste or []):
            try:
                if int(j.get("activity_id") or 0) != 1:
                    continue
                tid = int(j.get("product_type_id") or 0)
            except (TypeError, ValueError, AttributeError):
                continue
            if tid not in von:
                continue
            ts = iso_ts(j.get("start_date"))
            if ts is None or float(ts) < seit:
                continue
            aus.add(von[tid])
    return aus


def inv_gebaute_runs(aktiv, geliefert, seit_ts, produkt, iso_ts, jetzt,
                     verzug=INV_KOPIE_VERZUG_S):
    """{Blaupause: Runs ihres T2-PRODUKTS, die seit dem Einfrieren gebaut
    werden oder wurden} - nur Fertigungs-Jobs, die vor MEHR als `verzug`
    Sekunden gestartet sind: erst dann zeigt ESI die Kopien sicher ohne die
    verbauten Runs. Ein frischer Bau-Job zaehlt noch nicht (sonst wuerden
    seine Runs doppelt abgezogen - einmal hier, einmal in den noch alten
    Kopien). Je job_id einmal. Rein."""
    try:
        seit = float(seit_ts)
    except (TypeError, ValueError):
        return {}
    von = {}
    for bp, tid in (produkt or {}).items():
        try:
            von[int(tid)] = int(bp)
        except (TypeError, ValueError):
            continue
    aus, gesehen = {}, set()
    for liste in (aktiv, geliefert):
        for j in (liste or []):
            try:
                if int(j.get("activity_id") or 0) != 1:
                    continue
                tid = int(j.get("product_type_id") or 0)
                n = int(j.get("runs") or 0)
                jid = j.get("job_id")
            except (TypeError, ValueError, AttributeError):
                continue
            if tid not in von or n <= 0:
                continue
            if jid is not None:
                if int(jid) in gesehen:
                    continue
                gesehen.add(int(jid))
            ts = iso_ts(j.get("start_date"))
            if ts is None or float(ts) < seit:
                continue
            if float(jetzt) - float(ts) < float(verzug):
                continue
            aus[von[tid]] = aus.get(von[tid], 0) + n
    return aus


def inv_karte_nach_bau(karte, bau_begonnen, gebaut, eigene, runs_plan, kopie,
                       conf):
    """DIE KARTE BERICHTIGEN, WENN DER BAU SCHON KOPIEN VERBRAUCHT (emm1383).

    Die Invention-Karte rechnet "Runs des Plans minus eigene T2-Runs"; sind
    Kopien verbaut, fehlen sie dort und die Karte plant zu viel. Hier wird
    fuer die Blaupausen in `bau_begonnen` neu gerechnet: offen = Plan-Runs -
    gebaute Runs - eigene Runs, daraus die Versuche mit DERSELBEN Funktion
    wie die Karte (`industry.invention_attempt_plan`, Runs je Kopie und
    Chance der Karte, selbe Planungssicherheit).

    GEFUNDEN in der Simulation (Nutzer 12.12.2026: "mach noch ein paar
    simulationsdurchlaeufe"): mit der ersten Fassung von emm1381 zaehlte bei
    begonnenem Bau nur noch der Plan - war der aufgebraucht und fehlten
    trotzdem Kopien (Pech), fehlte das Material (10 nicht startbare Versuche
    je Lauf im Mittel).

    `kopie` = {bp: (Runs je Kopie, Erfolgschance)}. -> (karte, ohne_mass):
    `ohne_mass` = Blaupausen, fuer die die Angaben fehlen - dort gilt wie
    bisher nur der Plan. Rein."""
    from .. import industry
    aus, ohne = dict(karte or {}), set()
    for bp in (bau_begonnen or ()):
        try:
            rk, prob = (kopie or {})[bp]
            r = int((runs_plan or {})[bp])
            if int(rk) <= 0 or float(prob) <= 0 or r <= 0:
                raise ValueError(bp)
            offen = max(0, r - int((gebaut or {}).get(bp, 0) or 0)
                        - int((eigene or {}).get(bp, 0) or 0))
            n = industry.invention_attempt_plan(
                offen, {"runs": int(rk), "prob": float(prob)}, [0.0], 0.0,
                confidence=conf)["confident_attempts"]
            if n is None:
                raise ValueError(bp)
            aus[bp] = int(n)
        except (KeyError, TypeError, ValueError):
            ohne.add(bp)
    return aus, ohne


def inv_frische_lage(geliefert, seit_ts, bps, iso_ts, jetzt, stand_fn,
                     verzug=INV_KOPIE_VERZUG_S):
    """DIE FRISCH ABGELIEFERTEN INVENTION-JOBS GENAUER (emm1557) - also die,
    die `inv_jobs_zaehlen` als schwebend zaehlt (Aktivitaet 8, Blaupause in
    `bps`, nach dem Einfrieren gestartet, vor weniger als `verzug` Sekunden
    abgeliefert). `stand_fn(job)` = Datenstand der Blaupausen-Liste, aus der
    die Karte ihre eigenen Kopien kennt (oder None).
    -> (weg {bp: Versuche, die NICHT mehr schweben},
        erfolge {bp: (davon noch schwebende Versuche, gelungene)} - Kopien,
        die die Liste noch nicht zeigen kann, deren Zahl ESI aber nennt;
        das gilt auch fuer LAENGST abgelieferte Jobs, solange die Liste der
        Karte aelter ist als ihre Lieferung)
      * Stand >= Lieferung: die Kopien stehen schon in der Liste (die Karte
        kennt sie) -> schwebt nicht mehr, keine Gutschrift.
      * Stand < Lieferung UND `successful_runs` bekannt -> Gutschrift der
        Erfolge statt Schweben.
      * sonst (Stand oder Erfolge unbekannt) -> bleibt schwebend wie bisher.
    Rein."""
    try:
        seit = float(seit_ts)
    except (TypeError, ValueError):
        return {}, {}
    bps = {int(b) for b in (bps or ())}
    weg, erf, gesehen = {}, {}, set()
    for j in (geliefert or ()):
        try:
            if int(j.get("activity_id") or 0) != 8:
                continue
            bp = int(j.get("product_type_id") or 0)
            n = int(j.get("runs") or 0)
            jid = j.get("job_id")
        except (TypeError, ValueError, AttributeError):
            continue
        if bp not in bps or n <= 0:
            continue
        if jid is not None:
            if jid in gesehen:
                continue
            gesehen.add(jid)
        ts, cd = iso_ts(j.get("start_date")), iso_ts(j.get("completed_date"))
        if ts is None or float(ts) < seit or cd is None:
            continue
        # zaehlt `inv_jobs_zaehlen` diesen Job (noch) als schwebend?
        schwebt = float(jetzt) - float(cd) < float(verzug)
        stand = stand_fn(j)
        if stand is None:
            continue
        if float(stand) >= float(cd):
            if schwebt:
                weg[bp] = weg.get(bp, 0) + n
            continue
        # DIE LISTE DER KARTE IST AELTER ALS DIE LIEFERUNG - egal, wie lange
        # die her ist (Fenster seit Stunden offen): ohne Gutschrift plante
        # die Karte diese Versuche fuer immer noch einmal.
        try:
            ok = int(j.get("successful_runs"))
        except (TypeError, ValueError):
            continue
        ok = max(0, min(n, ok))
        a, b = erf.get(bp, (0, 0))
        erf[bp] = (a + (n if schwebt else 0), b + ok)
    return weg, erf


def inv_karte_mit_erfolgen(karte, schwebend, weg, erfolge, info, conf):
    """(karte, schwebend) nach `inv_frische_lage` (emm1557): `weg`-Versuche
    schweben nicht mehr; fuer `erfolge` {bp: (Versuche, gelungene)} wird die
    Karte mit den schon gelungenen Kopien neu gerechnet - mit DERSELBEN
    Funktion wie die Karte (`industry.invention_attempt_plan`, Chance und
    Planungssicherheit der Karte) - und ihre Versuche schweben nicht mehr.
    `info` = {bp: (noetige Erfolge, T2-Runs je Kopie, Chance)} der Karte.
    Laesst sich die Karte so nicht nachrechnen (ihre Zahl kommt anders
    zustande), bleibt fuer diese Blaupause alles wie bisher - sie steht
    dann im dritten Rueckgabewert (der Run planner laesst dort seine
    Zaehlung ebenfalls beim Alten). -> (karte, schwebend, {ohne Gutschrift})
    Rein."""
    from .. import industry
    k2, s2, ohne = dict(karte or {}), dict(schwebend or {}), set()
    for bp, n in (weg or {}).items():
        s2[bp] = max(0, int(s2.get(bp, 0) or 0) - int(n or 0))
    for bp, (n, ok) in (erfolge or {}).items():
        try:
            succ, rk, prob = (info or {})[bp]
            if int(succ) <= 0 or int(rk) <= 0 or float(prob) <= 0:
                raise ValueError(bp)

            def _versuche(erfolge_noetig):
                if erfolge_noetig <= 0:
                    return 0
                v = industry.invention_attempt_plan(
                    int(erfolge_noetig) * int(rk),
                    {"runs": int(rk), "prob": float(prob)}, [0.0], 0.0,
                    confidence=conf)["confident_attempts"]
                if v is None:
                    raise ValueError(bp)
                return int(v)
            if _versuche(int(succ)) != int(k2.get(bp, 0) or 0):
                raise ValueError(bp)
            k2[bp] = _versuche(int(succ) - int(ok))
            s2[bp] = max(0, int(s2.get(bp, 0) or 0) - int(n))
        except (KeyError, TypeError, ValueError):
            ohne.add(bp)
            continue
    return k2, s2, ohne


def inv_noch_zu_starten(plan, karte, schwebend, rest, ohne_mass):
    """{Blaupause: Invention-Versuche, die noch zu STARTEN sind} - die Zahl
    fuer den RUN PLANNER (emm1563).

    GEFUNDEN IN DER UNABHAENGIGEN DURCHSICHT: `inv_rest_versuche` ist ein
    MATERIAL-Budget, max(Plan - gefahren, Karte - schwebend). Der erste
    Teil haelt das gekaufte Material des Plans fest, bis es verbraucht ist
    (Regel 3) - er sagt NICHT, dass noch Versuche zu starten sind. Plan 63
    Versuche; 31 abgeliefert, die Karte will danach noch 29, er startet
    genau 29: Rest = 63 - 60 = 3, zu starten ist aber NICHTS. Der Run
    planner zeigte "26/29 runs - the rest is still to start".

    Zu starten ist, was die KARTE noch will und nicht schon unterwegs ist:
    Karte - schwebend. Nur wo die Karte kein Mass ist (`ohne_mass`: der Bau
    verbraucht Kopien und sie liess sich nicht berichtigen), gilt der Rest.
    Nie mehr als der Rest - der Run planner zeigt nie mehr offen, als
    Material gerechnet ist. Rein."""
    aus = {}
    for bp in (plan or {}):
        try:
            r = max(0, int((rest or {}).get(bp, 0) or 0))
            if bp in (ohne_mass or ()):
                aus[bp] = r
            else:
                aus[bp] = min(r, max(0, int((karte or {}).get(bp, 0) or 0)
                                     - int((schwebend or {}).get(bp, 0) or 0)))
        except (TypeError, ValueError):
            continue
    return aus


def inv_ergebnisse(geliefert, seit_ts, bps, iso_ts):
    """{Blaupause: (gelungen, Versuche, alle_bekannt)} der seit dem Einfrieren
    gestarteten und ABGELIEFERTEN Invention-Jobs (emm1782). `alle_bekannt`
    ist False, sobald ein Job seine Erfolge nicht nennt. Rein."""
    aus, gesehen = {}, set()
    try:
        seit = float(seit_ts)
    except (TypeError, ValueError):
        return aus
    bps = {int(b) for b in (bps or ())}
    for j in (geliefert or ()):
        try:
            if int(j.get("activity_id") or 0) != 8:
                continue
            bp, n = int(j.get("product_type_id") or 0), int(j.get("runs") or 0)
        except (TypeError, ValueError, AttributeError):
            continue
        jid, ts = j.get("job_id"), iso_ts(j.get("start_date"))
        if (bp not in bps or n <= 0 or ts is None or float(ts) < seit
                or (jid is not None and jid in gesehen)):
            continue
        gesehen.add(jid)
        ok, m, alle = aus.get(bp, (0, 0, True))
        try:
            e = max(0, min(n, int(j.get("successful_runs"))))
        except (TypeError, ValueError):
            e, alle = 0, False
        aus[bp] = (ok + e, m + n, alle)
    return aus


def inv_runde_schritt(runde, sig, karte, start, gef, schw, reif, unsicher,
                      genug, ende_ts=None, zweite=False):
    """DIE INVENTION LAEUFT IN RUNDEN (emm1782).

    NUTZER 28.12.2026: "wenn die T2 inventions abgeliefert wurden und einige
    gescheitert sind, dann erst dann soll die Copy karte im runplaner neue
    kopien planen fuer die restlichen, auch neue invention versuche ... achte
    darauf dass das erst dann passiert wenn die inventions durch sind und
    nicht genuegend T2 Blueprints entstanden sind. nicht vorher, sonst
    vertauscht es uns wieder waehrend der arbeit den Runplaner".

    Vorher rechnete die Karte nach JEDER Ablieferung neu (3 Jobs x 20 ->
    3 x 14): mitten in der Arbeit andere Job-Groessen, andere Kopien.

    `runde` = {"nr", "ts", "soll": {bp: Versuche seit dem Einfrieren am Ende
    der Runde}, "base": {bp: davon vor der Runde}, "sig": {bp: Eingaben der
    Karte}} oder None. Die Runde plant `soll - vor` Versuche je Blaupause.
    `karte` = was JETZT wirklich noch fehlt, `start` = davon noch zu starten
    (nur Blaupausen, bei denen Jobs zaehlen), `gef` = gestartet seit dem
    Einfrieren, `schw` = unterwegs, `reif` = Jobs und Blaupausen vollstaendig
    geladen, `unsicher` = Blaupausen, deren Ergebnis noch offen ist, `genug` =
    Blaupausen, fuer die laut EVE genug Erfindungen gelungen sind.

    EINE NEUE RUNDE beginnt erst, wenn ALLE Blaupausen der Runde durch sind
    (alles gestartet, nichts unterwegs, jedes Ergebnis bekannt) UND etwas
    fehlt. Aendert er selbst Decryptor o. ae. (`sig`), gilt fuer diese
    Blaupause sofort die neue Zahl. -> (Runde, "neu" | "angepasst" |
    "naechste" | None). Rein."""
    def _z(d, b):
        return max(0, int((d or {}).get(b, 0) or 0))

    def _setzen(r, b):
        r["soll"][str(b)] = _z(gef, b) + _z(start, b)
        r["base"][str(b)] = max(0, r["soll"][str(b)] - _z(karte, b))
        r["sig"][str(b)] = str((sig or {}).get(b) or "")
    if not isinstance(runde, dict) or not isinstance(runde.get("soll"), dict):
        bps = [b for b in (start or {}) if _z(karte, b) or _z(gef, b)]
        if not reif or not bps:
            return None, None
        r = {"nr": 2 if zweite else 1, "ts": ende_ts if zweite else None,
             "soll": {}, "base": {}, "sig": {}}
        for b in bps:
            _setzen(r, b)
        return r, "neu"
    if not reif:
        return runde, None
    r = {"nr": int(runde.get("nr") or 1), "ts": runde.get("ts"),
         "soll": dict(runde["soll"]), "base": dict(runde.get("base") or {}),
         "sig": dict(runde.get("sig") or {})}
    neu = [b for b in (start or {})
           if str(b) not in r["soll"]
           or r["sig"].get(str(b), "") != str((sig or {}).get(b) or "")]
    neu = [b for b in neu if str(b) in r["soll"] or _z(karte, b)]
    if neu:
        for b in neu:
            _setzen(r, b)
        return r, "angepasst"
    fehlt = {}
    for k in r["soll"]:
        b = int(k)
        if b not in (karte or {}) or _z(schw, b) or b in (unsicher or ()):
            return runde, None
        if b not in (start or {}):
            continue                    # hier zaehlt kein Job (umstritten)
        n = 0 if b in (genug or ()) else _z(karte, b)
        if n and _z(gef, b) < int(r["soll"][k]):
            return runde, None          # noch nicht alles gestartet
        if n:
            fehlt[b] = n
    if not fehlt:
        return runde, None
    for k in r["soll"]:
        r["soll"][k] = r["base"][k] = _z(gef, int(k))
    for b, n in fehlt.items():
        r["soll"][str(b)] += n
    r["nr"], r["ts"] = r["nr"] + 1, ende_ts
    return r, "naechste"


def inv_karten_items(plan, recipes, opts, ohne_tid=None):
    """[(Item, Blaupause, Runs, Quelle)] - was dieser Plan ERFINDEN muss, und
    die weggelassenen mit eigener Kopie [(Item, Blaupause, Runs)]
    (`ohne_tid`). EINE Stelle fuer die Karten im Reiter Invention und den
    stillen Plan (emm1870, Regel 9). Rein."""
    from .. import industry
    items, weg = [], []
    for tid, runs in ((plan or {}).get("build_runs") or {}).items():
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
        inv = industry.invention_quelle_fuer_bp(bp_id, recipes, opts or {})
        if not inv:
            continue
        if ohne_tid is not None and tid == ohne_tid:
            weg.append((tid, bp_id, runs))
            continue
        items.append((tid, bp_id, runs, inv))
    return items, weg


def gebaut_netto(plan, recipes, enden):
    """{type_id: Stueck}, die der Plan SELBST baut und verbraucht (Runs x
    Ausstoss - Ueberschuss), ohne die Endprodukte - eine Stelle fuer den
    Reiter Materials und den stillen Plan (emm1870). Fehlten sie dort, fiel
    ein Zusatz-Run, der guenstiger GEKAUFT wird, still aus der Liste."""
    aus = {}
    ueber = (plan or {}).get("surplus") or {}
    for tid, runs in ((plan or {}).get("build_runs") or {}).items():
        if tid in enden:
            continue              # das Endprodukt selbst ist kein "Material"
        bp = recipes.product_to_bp.get(tid) if recipes is not None else None
        net = (int(runs) * (int(bp[2]) or 1 if bp else 1)
               - int(ueber.get(tid, 0) or 0))
        if net > 0:
            aus[tid] = net
    return aus


def inv_karte_sig(name, t1, runs, noetig, conf, eigen=False):
    """Wofuer die Versuchszahl einer Invention-Karte gilt (emm1782): aendert
    sich Decryptor, Quelle, Menge oder Sicherheit, gilt die laufende Runde
    nicht mehr. Rein."""
    return "%s|%d|%d|%d|%.3f%s" % (name, int(t1 or 0), int(runs or 1),
                                   int(noetig or 0), conf,
                                   "|own" if eigen else "")


def inv_runde_anzahl(runde, bp, sig, live):
    """Versuche, die die Karte einer Blaupause zeigt (emm1782): die der
    laufenden Runde - `live` (die jetzt gerechnete Zahl), wo es keine Runde
    gibt oder die Eingaben sich geaendert haben. Rein."""
    try:
        k = str(int(bp))
        if (runde or {})["sig"][k] == str(sig or ""):
            return max(0, int(runde["soll"][k]) - int(runde["base"][k]))
    except (KeyError, TypeError, ValueError):
        pass
    return int(live or 0)


def t1_vorrang(bedarf, stapel, frisch=(), jobs=()):
    """DIESELBEN KOPIEN ZAEHLEN NICHT IN ZWEI PLAENEN (emm1782): was ein Plan
    weiter oben in "My build plans" fuer seine noch offenen Invention-Jobs
    braucht (`bedarf` wie bei `t1_deckung`), nimmt er zuerst - aus dem Hangar
    (`stapel`), dann aus den gerade abgeholten, dann aus den laufenden
    Kopierjobs. -> (Stapel, frisch, jobs) die fuer diesen Plan uebrig sind
    und die genommenen [(Kopien, Runs)]. Rein."""
    aus, weg, rest = [], {}, list(bedarf or ())
    for teil in (stapel, frisch, jobs):
        if rest:
            _g, rest, ben, teil = t1_deckung(rest, teil)
            for k, r in ben:
                weg[r] = weg.get(r, 0) + k
        aus.append(list(teil or ()))
    return aus[0], aus[1], aus[2], [(k, r) for r, k in
                                    sorted(weg.items(), reverse=True)]


def inv_zu_starten_ohne_plan(bps, karte, schwebend, ohne_mass):
    """{Blaupause: Versuche, die noch zu STARTEN sind}, wenn die Versuche
    des eingefrorenen Plans NICHT bekannt sind (emm1567): dann ist die
    Karte das einzige Mass - Karte minus schwebende Versuche. Blaupausen,
    bei denen die Karte kein Mass ist (`ohne_mass`: der Bau verbraucht
    schon Kopien und sie liess sich nicht berichtigen), fehlen im Ergebnis
    - der Run planner laesst dort seine Zaehlung beim Alten. Rein."""
    aus = {}
    for bp in (bps or ()):
        if bp in (ohne_mass or ()):
            continue
        try:
            aus[bp] = max(0, int((karte or {}).get(bp, 0) or 0)
                          - int((schwebend or {}).get(bp, 0) or 0))
        except (TypeError, ValueError):
            continue
    return aus


def zeilen_offen(zeilen_runs, versuche, zu_starten):
    """Runs der Science-Zeilen EINER Blaupause, die noch offen sind.
    Die Zeilen-Runs liegen durch das Aufrunden auf ganze Kopien oft UEBER
    den Versuchen der Karte (58 Versuche auf 4 Kopien = 60):
      * nichts gestartet (`zu_starten` >= `versuche`): ALLE Zeilen-Runs
        sind offen, auch die Rundungs-Reserve (emm1563: sonst galten 2 von
        60 als "gedeckt durch eigene Kopien", obwohl nichts da war);
      * nichts mehr zu starten: 0 - die Reserve wird nie verlangt;
      * dazwischen: genau die Versuche, die noch zu starten sind.
    Rein."""
    try:
        z = max(0, int(zeilen_runs or 0))
        a = max(0, int(versuche or 0))
        s = max(0, int(zu_starten or 0))
    except (TypeError, ValueError):
        return 0
    if s <= 0:
        return 0
    if s >= a:
        return z
    return min(z, s)


def t1_runs_verbraucht_nach_stand(jobs, t1, stand_fn, ts_fn):
    """Runs von T1-KOPIEN, die Invention-Jobs schon verbraucht haben, ohne
    dass EVEs Blaupausen-Liste es zeigt (emm1563): Jobs (Aktivitaet 8) AUS
    dieser T1-Blaupause (`blueprint_type_id`), die nicht mehr aktiv sind -
    ein aktiver Job sperrt seine Kopie ohnehin (`blaupausen_in_jobs`). Ist
    er fertig, steht die Kopie in der alten Liste wieder mit ihren alten
    Runs da: die Kopier-Zeile hiess dann "gedeckt", waehrend die
    Invention-Zeile neue Versuche verlangte.

    WANN EVE DIE RUNS IN DER LISTE ABZIEHT, IST NICHT GEMESSEN (beim Start
    oder erst beim Abliefern). Deshalb die VORSICHTIGE Regel (Regel 3):
      * abgeliefert NACH dem Datenstand der Liste (`completed_date` >
        `stand_fn(job)`) -> zaehlt als verbraucht;
      * fertig, aber NICHT abgeliefert ("ready") -> zaehlt immer.
    Zieht EVE schon beim Start ab, zeigt die Kopier-Zeile bis zur naechsten
    Liste zu viel offen - nie zu wenig. Abgeliefert vor dem Stand, Stand
    oder Lieferzeit unbekannt: zaehlt nicht. Rein."""
    try:
        _t1 = int(t1 or 0)
    except (TypeError, ValueError):
        return 0
    summe, gesehen = 0, set()
    for j in (jobs or ()):
        try:
            if (int(j.get("activity_id") or 0) != 8
                    or int(j.get("blueprint_type_id") or 0) != _t1):
                continue
            n = int(j.get("runs") or 0)
        except (AttributeError, TypeError, ValueError):
            continue
        if n <= 0 or j.get("status") in ("active", "paused"):
            continue
        jid = j.get("job_id")
        if jid is not None:
            if jid in gesehen:
                continue
            gesehen.add(jid)
        if j.get("status") != "ready":
            fertig, stand = ts_fn(j.get("completed_date")), stand_fn(j)
            if stand is None or fertig is None or float(fertig) <= float(stand):
                continue
        summe += n
    return summe


def inv_rest_versuche(plan, gefahren, karte, schwebend, bau_begonnen):
    """{Blaupause: Versuche, fuer die noch Material gebraucht wird}.
    `plan` = Versuche des eingefrorenen Plans, `gefahren` = seit dem
    Einfrieren gestartete, `karte` = was die Invention-Karte jetzt noch
    plant, `schwebend` = Versuche, deren Kopien noch nicht sichtbar sind,
    `bau_begonnen` = Blaupausen, deren Produkt schon gebaut wird. Rein."""
    aus = {}
    for bp, n in (plan or {}).items():
        try:
            bp, n = int(bp), max(0, int(n or 0))
        except (TypeError, ValueError):
            continue
        rest = max(0, n - int((gefahren or {}).get(bp, 0) or 0))
        if bp not in (bau_begonnen or ()):
            rest = max(rest, int((karte or {}).get(bp, 0) or 0)
                       - int((schwebend or {}).get(bp, 0) or 0))
        aus[bp] = max(0, rest)
    return aus


def inv_jobs_exakt(versuche, kopien, runs_je_job):
    """(Jobs, Runs weniger im LETZTEN Job): so viele Invention-Jobs, dass sie
    zusammen GENAU `versuche` ergeben (emm1576).

    GEMESSEN am Plan des Nutzers (23.12.2026): der Run planner machte aus 31
    Versuchen "2x 16" = 32 - ueber den ganzen Plan 1'199 statt 1'180.
    Eingekauft werden Datacores und Decryptoren fuer die Versuche der Karte
    (8 von 10 Datacore-Sorten stimmten auf das Stueck mit 1'180 ueberein).
    Wer den Run planner genau abarbeitete, stand am Ende ohne Datacores da.
    Die T1-Kopien bleiben gleich gross (ein Kopierjob macht nur gleiche
    Kopien) - ein Run einer Kopie bleibt uebrig. Rein."""
    v, k, r = (max(0, int(versuche or 0)), max(0, int(kopien or 0)),
               max(0, int(runs_je_job or 0)))
    if v <= 0 or k <= 0 or r <= 0:
        return k, 0
    jobs = min(k, -(-v // r))
    return jobs, max(0, jobs * r - v)


def inv_job_teile(runs, runs_je_job):
    """[(Anzahl, Runs)] - volle Jobs zuerst, der Rest als ein kleinerer:
    31 zu 16 -> [(1, 16), (1, 15)]. Rein."""
    n, r = max(0, int(runs or 0)), max(1, int(runs_je_job or 1))
    voll, klein = divmod(n, r)
    return (([(voll, r)] if voll else []) + ([(1, klein)] if klein else [])
            or [(1, r)])


def inv_rest_aus_karte(bps, zu_starten, je_versuch, plan_mats):
    """(offene Versuche, {Material: Menge}) aus der INVENTION-KARTE, wenn der
    eingefrorene Plan seine Versuche nicht hergibt (emm1575) - oder None,
    dann gilt der alte Weg.

    NUTZER 23.12.2026 (im Spiel "Datacore - Mechanical Engineering 0 / 6",
    die Einkaufsliste schwieg): "aber warum sagt dann die Einkaufsliste
    nicht dass ich das brauche?". GEMESSEN an seinem Plan (26 Blaupausen
    teilen sich die Datacores): noetig 6, gerechnet wurde gegen 66 - den
    Bestand vom EINFRIERTAG (max-Merge). Zugleich verlangte die Liste 184
    High Energy Physics, noetig waren 116: der alte Weg zaehlt gefahrene
    Versuche nur bis zur heutigen Karte. Der bessere Weg (emm1381) lief bei
    ihm nie, weil sich die Versuche nicht eindeutig zurueckrechnen lassen.
    Die Karte kennt sie aber: `zu_starten` ist die Zahl, die auch der Run
    planner zeigt (Regel 9).

    None, sobald etwas unsicher ist: eine Blaupause ohne Mass (`zu_starten`
    kennt sie nicht), ohne bekanntes Material je Versuch, oder ein Material,
    das der Plan gar nicht fuehrt (`plan_mats`; z. B. Decryptor gewechselt -
    seine Zeile gaebe es im Reiter nicht). Rein."""
    rest = {}
    for bp in (bps or ()):
        if bp not in (zu_starten or {}):
            return None
        n = max(0, int(zu_starten[bp] or 0))
        if n > 0 and not (je_versuch or {}).get(bp):
            return None
        rest[bp] = n
    if not rest:
        return None
    bedarf = inv_rest_bedarf(rest, je_versuch)
    if any(q > 0 and m not in (plan_mats or ()) for m, q in bedarf.items()):
        return None
    return rest, bedarf


def inv_rest_bedarf(rest, je_versuch):
    """{Material: Menge} fuer die offenen Versuche (`inv_rest_versuche`) -
    `je_versuch` = {Blaupause: {Material: Stueck je Versuch}}. Rein."""
    aus = {}
    for bp, n in (rest or {}).items():
        for m, q in ((je_versuch or {}).get(bp) or {}).items():
            try:
                aus[int(m)] = aus.get(int(m), 0) + int(n) * int(q or 0)
            except (TypeError, ValueError):
                continue
    return aus


def invention_verbraucht(jobs, seit_ts, je_versuch, max_versuche, iso_ts,
                         umstritten=()):
    """Datacores/Decryptoren, die GESTARTETE Invention-Jobs schon verbraucht
    haben (emm431, Nutzer 05.10.2026: "zuviele Datacores und Decryptoren
    sind immer schlecht, baue die ESI-Variante" - statt Haken, auf die man
    sich nicht verlassen kann).

    `jobs`: ESI-Jobs (laufend, fertig, abgeliefert) mit job_id, activity_id,
    product_type_id (bei Invention die T2-Blaupause), runs (= Versuche),
    start_date. Gezaehlt wird nur Aktivitaet 8, nur Blaupausen dieses Plans
    (`je_versuch` {bp: {material: Menge je Versuch}}), nur Jobs, die NACH
    dem Einfrieren gestartet wurden (`seit_ts`; ohne -> nichts), je job_id
    einmal, je Blaupause hoechstens die geplanten Versuche (`max_versuche`
    - sonst wuerde ein Ueberschuss bei A den Datacore-Bedarf von B senken).
    `umstritten`: Blaupausen, die auch ein anderer offener Plan erfindet -
    dort ist nicht klar, wessen Job es war: sie zaehlen nicht (Regel 3:
    lieber zu viel gekauft). Rein. -> ({material: Menge}, {bp: Versuche})."""
    if seit_ts is None:
        return {}, {}
    try:
        _seit = float(seit_ts)
    except (TypeError, ValueError):
        return {}, {}
    _um = {int(b) for b in (umstritten or ())}
    versuche, gesehen = {}, set()
    for j in (jobs or []):
        try:
            if int(j.get("activity_id") or 0) != 8:
                continue
            bp = int(j.get("product_type_id") or 0)
            jid = j.get("job_id")
            n = int(j.get("runs") or 0)
        except (TypeError, ValueError):
            continue
        if bp not in je_versuch or bp in _um or n <= 0:
            continue
        if jid is not None:
            if int(jid) in gesehen:
                continue
            gesehen.add(int(jid))
        _ts = iso_ts(j.get("start_date"))
        if _ts is None or float(_ts) < _seit:
            continue
        versuche[bp] = versuche.get(bp, 0) + n
    mats = {}
    for bp, n in list(versuche.items()):
        n = min(n, max(0, int((max_versuche or {}).get(bp, 0) or 0)))
        versuche[bp] = n
        for m, q in (je_versuch.get(bp) or {}).items():
            if int(q or 0) > 0 and n > 0:
                mats[int(m)] = mats.get(int(m), 0) + n * int(q)
    return mats, {b: n for b, n in versuche.items() if n > 0}


def datacore_gesamt(je_versuch, versuche):
    """Gesamtmenge eines Datacores fuer die Invention-Karte: Menge je Versuch
    x geplante Versuche (emm1035). Nie negativ; ohne Versuche 0."""
    return max(0, int(je_versuch or 0)) * max(0, int(versuche or 0))


def inv_material_nutzer(inv_ids, erfunden, datacores_je_bp):
    """{Material: [type_id der ERFUNDENEN Items, die es brauchen]} (emm1339).

    `erfunden` {Item: Blaupause}, `datacores_je_bp` {Blaupause: {Datacore}}
    aus den Rezepten (eine Spielregel, kein gespeicherter Stand).
    IM ZWEIFEL MEHR NUTZER (das haelt laenger fest, Regel 3):
      * Datacore: jedes Item, dessen Blaupause ihn verlangt.
      * alles andere (DECRYPTOR, Relic, unbekannt): ALLE erfundenen Items.
    (emm1346, Befund der unabhaengigen Gegenpruefung) Die erste Fassung
    las die Decryptor-Wahl aus `decryptor_map` des gespeicherten Plans.
    Die schreibt nur "Save build plan", nicht das Einfrieren - wer nach
    dem Auftauen einen Decryptor wechselt und neu einfriert, hat einen
    Schnappschuss MIT und eine Karte OHNE ihn: der Decryptor wurde frei,
    obwohl ein Item ihn noch braucht (ausgefuehrt belegt). Ein Decryptor
    wird deshalb erst frei, wenn ALLE erfundenen Items gebaut sind. Rein."""
    erfunden = {int(_t): _b for _t, _b in (erfunden or {}).items()}
    _alle = sorted(erfunden)
    aus = {}
    for m in inv_ids or ():
        m = int(m)
        _n = [_t for _t in _alle
              if m in ((datacores_je_bp or {}).get(erfunden[_t]) or ())]
        if not _n:
            _n = list(_alle)
        aus[m] = _n
    return aus


def inv_material_frei(plan, belegt, nutzer):
    """{Material: Menge}: Invention-Material, dessen SAEMTLICHE Nutzer
    fertig gebaut sind (`belegt` {Item: belegte Runs} >= Plan-Runs) - die
    ganze Plan-Menge (`inv_buy` + `inv_stock_used`). Ein Material ohne
    bekannten Nutzer oder mit einem unfertigen bleibt ganz stehen
    (emm1339, alles oder nichts - s. `_inv_frei_fuer_plan`). Rein."""
    p = plan or {}
    _runs = p.get("build_runs") or {}
    aus = {}
    for m in inv_material_ids(p):
        _n = (nutzer or {}).get(m)
        if not _n:
            continue
        _fertig = True
        for _t in _n:
            _r = int(_runs.get(_t, _runs.get(str(_t), 0)) or 0)
            if _r <= 0 or int((belegt or {}).get(_t, 0) or 0) < _r:
                _fertig = False
                break
        if not _fertig:
            continue
        _q = 0
        for _key in ("inv_buy", "inv_stock_used"):
            _d = p.get(_key) or {}
            _q += int(_d.get(m, _d.get(str(m), 0)) or 0)
        if _q > 0:
            aus[m] = _q
    return aus


def inv_skill_mod_einfrieren(build_runs, product_to_bp, invention_for_bpc,
                             mods):
    """{str(Blaupause): Skill-Faktor} fuer die Blaupausen, die der Plan
    ERFINDET - der Merker, den das Einfrieren ablegt (emm1338).

    `mods` ist `opts["inv_skill_modifier"]`, also genau die Faktoren, mit
    denen der Schnappschuss (und seine Einkaufsliste) gerechnet wurde; eine
    Blaupause ohne Eintrag rechnete mit 1.0. Aufgenommen wird nur, was der
    Plan wirklich baut (Runs > 0) und was ueber Invention entsteht. Rein."""
    out = {}
    _p2b = product_to_bp or {}
    _inv = invention_for_bpc or {}
    for _t, _r in (build_runs or {}).items():
        try:
            if int(_r or 0) <= 0:
                continue
            _bp = (_p2b.get(int(_t)) or (None,))[0]
        except (TypeError, ValueError, IndexError):
            continue
        if _bp is None or _bp not in _inv:
            continue
        try:
            out[str(int(_bp))] = float((mods or {}).get(_bp, 1.0))
        except (TypeError, ValueError):
            continue
    return out


def inv_skill_mod_fest(frozen, bp_id):
    """Der beim Einfrieren gemerkte Skill-Faktor dieser Blaupause - oder
    None: nicht eingefroren, alter Plan ohne Merker, Blaupause nicht
    darin oder Wert unbrauchbar. None heisst: die Karte rechnet live
    (emm1338). Rein."""
    _d = frozen.get("inv_skill_mod") if isinstance(frozen, dict) else None
    if not isinstance(_d, dict):
        return None
    _v = _d.get(str(bp_id))
    if _v is None:
        try:
            _v = _d.get(int(bp_id))
        except (TypeError, ValueError):
            _v = None
    try:
        _v = float(_v)
    except (TypeError, ValueError):
        return None
    return _v if _v > 0 else None


def inv_skill_mod_summe(karten):
    """Gemerkte Skill-Faktoren mehrerer eingefrorener Plaene zu EINER
    Karte (Zusammenfuehren, emm1338): je Blaupause der KLEINSTE (Regel 3,
    lieber zu viele Versuche). Traegt eine Quelle keinen Merker -> None:
    dann rechnet die Karte live, statt halb zu raten. Rein."""
    karten = list(karten or [])
    if not karten or not all(isinstance(_k, dict) for _k in karten):
        return None
    out = {}
    for _k in karten:
        for _a, _b in _k.items():
            try:
                _b = float(_b)
            except (TypeError, ValueError):
                continue
            out[str(_a)] = min(out.get(str(_a), _b), _b)
    return out


def inv_versuche_aus_schnappschuss(snap, je_versuch):
    """{Blaupause: Invention-Versuche}, mit denen ein EINGEFRORENER
    Schnappschuss gerechnet wurde - zurueckgerechnet aus seinen Mengen
    (emm1353). None, wenn es nicht eindeutig aufgeht.

    NUTZER 11.12.2026 zum Rigs-Plan (eingefroren am 29.11.): "Der Plan ist
    aber schon laenger eingefroren" - die Karte plante 746 Versuche, gekauft
    war fuer 643. Der Merker aus emm1338 fehlt Plaenen, die VORHER
    eingefroren wurden; ihr Schnappschuss traegt aber die Mengen
    (`inv_buy` + `inv_stock_used` je Material).

    `je_versuch` = {Blaupause: {Material: Stueck je Versuch}} (Datacores,
    Decryptor, Relic). Geloest wird durch Ausschliessen: ein Material, das
    nur EINE noch offene Blaupause braucht, legt deren Versuche fest; ihr
    Verbrauch wird ueberall abgezogen. Bleibt am Ende Material uebrig,
    geht eine Division nicht auf oder gibt es kein eindeutiges Material,
    ist der Schnappschuss anders entstanden (anderer Decryptor, eigene
    Kopien, alte Rechnung) -> None, die Karte rechnet dann wie bisher
    live. Rein."""
    if not isinstance(snap, dict) or not je_versuch:
        return None
    rest = {}
    for _feld in ("inv_buy", "inv_stock_used"):
        for _k, _v in (snap.get(_feld) or {}).items():
            try:
                rest[int(_k)] = rest.get(int(_k), 0) + int(_v or 0)
            except (TypeError, ValueError):
                return None
    if not rest:
        return None
    offen = {}
    for _bp, _d in je_versuch.items():
        _m = {}
        for _t, _q in (_d or {}).items():
            try:
                if int(_q) > 0:
                    _m[int(_t)] = _m.get(int(_t), 0) + int(_q)
            except (TypeError, ValueError):
                return None
        if _m:
            offen[_bp] = _m
    aus = {}
    while offen:
        _treffer = None
        for _bp in sorted(offen, key=str):
            for _t in sorted(offen[_bp]):
                if sum(1 for _b2 in offen if _t in offen[_b2]) == 1:
                    _treffer = (_bp, _t)
                    break
            if _treffer:
                break
        if _treffer is None:
            return None
        _bp, _t = _treffer
        _q = offen[_bp][_t]
        _menge = rest.get(_t, 0)
        if _menge < 0 or _menge % _q:
            return None
        _n = _menge // _q
        for _t2, _q2 in offen[_bp].items():
            rest[_t2] = rest.get(_t2, 0) - _n * _q2
            if rest[_t2] < 0:
                return None
        aus[_bp] = _n
        del offen[_bp]
    if any(_v != 0 for _v in rest.values()):
        return None
    return aus


def inv_skill_mod_aus_versuchen(versuche, versuche_bei, lo=1.0,
                                hi=1.0 + 5 / 40.0 + 10 / 30.0):
    """Der Skill-Faktor, mit dem `versuche_bei(faktor)` die eingefrorene
    Versuchszahl ergibt (emm1353) - oder None.

    `versuche_bei` ist die Rechnung der Karte selbst (mehr Faktor = weniger
    Versuche). Gesucht ist der GROESSTE Faktor, dessen Versuchszahl nicht
    UNTER der eingefrorenen liegt: gibt es keinen exakten Treffer (die Zahl
    springt), plant die Karte lieber einen Versuch mehr als gekauft
    (Regel 3). None, wenn die Zahl mit keinem Faktor zwischen `lo` (kein
    Skill) und `hi` (alles Stufe 5) erreichbar ist - dann war der
    Schnappschuss anders gerechnet, und die Karte bleibt live. Rein."""
    try:
        versuche = int(versuche)
    except (TypeError, ValueError):
        return None
    if versuche <= 0:
        return None
    if int(versuche_bei(lo) or 0) < versuche:
        return None
    if int(versuche_bei(hi) or 0) > versuche:
        return None
    if int(versuche_bei(hi) or 0) == versuche:
        return float(hi)
    for _ in range(40):
        _mid = (lo + hi) / 2.0
        if int(versuche_bei(_mid) or 0) >= versuche:
            lo = _mid
        else:
            hi = _mid
    return float(lo)


def gewinn_fest_fuer_karte(pid, fest, enden_live=None):
    """Der Gewinn, den die KARTE eines erledigten Plans zeigt - dieselbe
    Zahl wie die Gewinn-Uebersicht (emm1354). None = nichts
    festgeschrieben, die Karte rechnet live.

    NUTZER-BILD 11.12.2026: der erledigte "Merged: RD-..." stand auf der
    Karte mit +719'390'297, in der Uebersicht daneben mit +732'343'411.
    Die Uebersicht nimmt seit emm989 die beim Abschluss festgeschriebenen
    Zahlen (`gewinn_fest`), die Karte rechnete weiter mit den Preisen von
    heute - zwei Zahlen fuer denselben Plan.

    `fest` = {Schluessel: Gewinn} aller erledigten Plaene ("<pid>" oder,
    beim Buendel, "<pid>:<tid>" je Ende). Fehlt einem Ende der feste Wert,
    zaehlt wie in der Uebersicht sein heutiger (`enden_live`). Rein."""
    fest = fest or {}
    _eigen = str(pid)
    if _eigen in fest:
        try:
            return float(fest[_eigen])
        except (TypeError, ValueError):
            return None
    _vor = _eigen + ":"
    _fk = [str(_k) for _k in fest if str(_k).startswith(_vor)]
    if not _fk:
        return None
    _alle = set(_fk) | {str(_k) for _k in (enden_live or {})
                        if str(_k).startswith(_vor)}
    summe = 0.0
    for _k in _alle:
        try:
            summe += float(fest[_k] if _k in fest
                           else (enden_live or {}).get(_k) or 0.0)
        except (TypeError, ValueError):
            continue
    return summe


def inv_material_ids(plan):
    """Die Items, die der Plan als ERFINDUNGSMATERIAL fuehrt (Datacores,
    Decryptoren, Relics) - EINE Stelle (emm1035, Regel 9).

    Sie stehen bewusst in eigenen Feldern (`inv_buy` / `inv_stock_used`),
    damit ihre Kosten nicht doppelt zaehlen - `_fehlbedarf_jetzt` und
    `_restbedarf_jetzt` kennen sie deshalb NICHT (reines Fertigungs-
    Material). Jede Stelle, die "steht nicht im Fehlbedarf" als "gedeckt"
    liest, muss diese Items ausnehmen: die Einkaufsliste tat das schon
    (Sitzung 17), die Statusspalte des Materialien-Reiters nicht - dort
    stand "covered for the remaining runs" neben "fehlt 51" (Nutzer-
    Screenshot 26.11.2026)."""
    p = plan or {}
    return {int(t) for t in (set(p.get("inv_buy") or {})
                             | set(p.get("inv_stock_used") or {}))}


def inv_kaufmenge(plan_fehlt, benoetigt, bestand):
    """Kaufmenge fuer Datacores/Decryptoren auf der Einkaufsliste.

    Nutzer 27.09.2026: "ich habe hier Decryptoren als Bestand, aber das Tool
    legt mir diese in die Einkaufsliste" (Einkaufsfenster: Datacore 105
    benoetigt, 1'000 besessen, 105 fehlend). `plan_fehlt` ist `inv_buy` des
    Plans - beim EINGEFRORENEN Plan der Stand vom Einfrier-Tag; war der
    Bestand da nicht geladen, bleibt dort fuer immer der volle Bedarf stehen.
    Jetzt zaehlt zusaetzlich der Bestand, den der Materialien-Reiter zeigt:
    gekauft wird hoechstens, was nach Abzug des Bestands wirklich fehlt -
    und nie mehr, als der Plan sagt.
    """
    _f = max(0, int(plan_fehlt or 0))
    _rest = max(0, int(benoetigt or 0) - int(bestand or 0))
    return min(_f, _rest)


def restbedarf_map(build_runs, build_mats, delivered=None, regel=None):
    """Was die NOCH OFFENEN Runs an Material brauchen.

    Rueckgabe: (rem, need)
      rem  = {type_id: noch offene Runs}   (plan_runs - geliefert, >= 0)
      need = {type_id: Menge fuer genau diese Runs}

    WARUM ALS EIGENE FUNKTION (Sitzung 16, Nutzer-Befund): die
    Einkaufsliste rechnete mit der VOLLEN Planmenge, waehrend die
    Fehlbedarfs-Pruefung laengst nur die Restmenge nahm. Ergebnis: der
    Nutzer sah "absurd viele Materialien", die er zum Teil schon in die
    naechste Stufe verbaut hatte - "ich will ja nicht mehr einkaufen als
    noetig". Beide lesen jetzt DIESELBE Rechnung.

    Anteilig gerundet (ceil): wer 153 von 200 Runs offen hat, braucht auch
    nur 153/200 des Materials - aufgerundet, damit nie zu wenig dasteht.

    `regel` = plan["mengen_regel"] (emm1185): traegt der Plan sie, wurde er
    je JOB gerundet - dann rechnet der Rest ueber `industry.menge_fuer_runs`
    (ein Job + Reserve), NICHT anteilig: der Anteil verteilte die Reserve
    auf alle Runs und gaebe einem Rest in mehreren Jobs zu wenig. Ohne
    `regel` unveraendert.
    """
    import math
    from ..industry import menge_fuer_runs as _mfr1185
    rem = {t: max(0, int(r or 0) - int((delivered or {}).get(t, 0) or 0))
           for t, r in (build_runs or {}).items()}
    need = {}
    for t, mats in (build_mats or {}).items():
        runs_t = int((build_runs or {}).get(t, 0) or 0)
        rem_t = rem.get(t, 0)
        if runs_t <= 0 or rem_t <= 0:
            continue
        for m, jq in mats:
            _q1185 = _mfr1185(regel, t, m, rem_t) if regel else None
            if _q1185 is None:
                _q1185 = math.ceil(int(jq) * rem_t / runs_t)
            need[m] = need.get(m, 0) + int(_q1185)
    return rem, need


# Wie lange ein Haken auf seinen ESI-Beleg warten darf, bevor er als
# unbestaetigt gilt. ESI meldet JOBS binnen Minuten, den HANGAR erst nach
# etwa einer Stunde - also ist eine Stunde plus Puffer die ehrliche
# Grenze. Kuerzer waere ein Fehlalarm, laenger verschenkt das Signal.
HAKEN_FRIST_S = 3900


def haken_wirksam(stand):
    """{tid: Runs, die der Haken WIRKLICH zaehlen darf} aus dem Ergebnis
    von `haken_pruefen` - plus {tid: offene Differenz} fuer die Anzeige.

    emm747, Nutzer 28.10.2026 (woertlich): "es kann ja sein das ich bsp
    10 runs machen muss ich mache ingame nur 8 runs und meine ich habe 10
    gemacht also ein fehler, ich hacke aber trotzdem ab. ESI müsste
    prüfen, hacken lösen und 2 Runs hinschreiben für amber mit kopieren
    wie wirs kennen. so muss das laufen".

    BIS HIERHER GALT DER HAKEN UNBEFRISTET. emm650 hat den Fall zwar
    ERKANNT und amber gewarnt, den Haken aber ausdruecklich stehen
    lassen ("Hier wird nichts geaendert"). Damit blieb das Material der
    nie gefahrenen Runs aus dem Bedarf - genau sein Catalyst-Fall vom
    27./28.10.: 50 abgehakt, kein Job, die Einkaufsliste nannte
    3'459'456 Tritanium zu wenig. Am naechsten Tag baute er sie
    wirklich, das Material war weg, und die Liste sprang.

    WARUM NICHT EINFACH "HAKEN NUR OPTISCH" (sein Vorschlag vom
    24.10., s. emm652): gemessen und zurueckgenommen - er hakt SOFORT
    nach dem Start ab, ESI sieht den Job erst Minuten spaeter. In
    diesem Fenster stuende das Material des eben gestarteten Runs
    wieder als "fehlt" im Wagen. Der Haken muss also kurzfristig
    tragen und sich erst dann korrigieren, wenn ESI widersprochen hat.

    DIE KORREKTUR LAEUFT IN BEIDE RICHTUNGEN (seine Nachfrage: "würde
    aber nach 2 oder 3 stunden ESI merken, ah ist doch da muss es
    korrigieren können"). Deshalb wird hier NICHTS gespeichert und
    nichts aus `checked_runplan` geloescht: der Zustand entsteht bei
    JEDEM Aufbau neu aus Haken + ESI. Kommt der Beleg spaeter doch,
    zaehlt der Haken wieder voll - ohne dass der Nutzer etwas tun muss.

    `stand` = Rueckgabe von `haken_pruefen` ({tid: (zustand, n, belegt)}).
    Rueckgabe (wirksam, offen):
      wirksam {tid: Runs} - "unbestaetigt" zaehlt nur noch das Belegte,
              alles andere zaehlt voll (auch "wartet": die Frist laeuft
              ja noch, und bis dahin gilt seine Angabe).
      offen   {tid: Runs} - die Differenz, die der Runplaner amber
              hinschreibt und zum Kopieren anbietet. Nur dort, wo
              wirklich etwas fehlt.
    """
    wirksam, offen = {}, {}
    for _t, _e in (stand or {}).items():
        try:
            _zustand, _n, _belegt = str(_e[0]), int(_e[1]), int(_e[2])
        except (TypeError, ValueError, IndexError, KeyError):
            continue
        if _zustand != "unbestaetigt":
            wirksam[int(_t)] = _n
            continue
        wirksam[int(_t)] = max(0, min(_n, _belegt))
        _diff = _n - _belegt
        if _diff > 0:
            offen[int(_t)] = _diff
    return wirksam, offen


def haken_pruefen(haken_runs, haken_ts, geliefert, laufend, jetzt,
                  frist_s=HAKEN_FRIST_S, gedeckt=None, plan_runs=None):
    """Deckt ESI deinen Haken? (emm650)

    DAS ARBEITSMODELL DES NUTZERS, in seinen Worten (24.10.2026):
    "ich gehe ingame führe einen run nach plan aus, und dann drücke ich
    direkt den grünen hacken an, sieht für mich als erledigt aus und ich
    vergesse nicht dass ich es gemacht habe, ESI zieht dann ca 1 stunde
    später den grünen Icon Dot nach oder blau wenn ich bauschleife. Kann
    es das nicht, ist mein run nicht komplett abgeschlossen und ich habe
    ingame einen fehler gemacht oder nicht alle runs wie angegeben
    gefahren".

    DER HAKEN IST EINE BEHAUPTUNG, DER PUNKT IST DER BELEG - und die
    DIFFERENZ ist das Wertvollste daran: sie findet Fehler, die sonst
    erst Wochen spaeter als fehlendes Material auffallen. Bisher warf das
    Programm dieses Signal weg.

    Vier Antworten je Item:
      "bestaetigt"   - ESI deckt den Haken (geliefert oder laufend).
      "gedeckt"      - ESI deckt ihn NICHT, aber das Erzeugnis liegt in
                       ausreichender Menge da (s. `gedeckt`). Dann ist
                       der Haken folgenlos - KEINE Warnung.
      "wartet"       - der Haken ist juenger als die Frist; ESI hinkt
                       noch nach, das ist normal und KEINE Warnung.
      "unbestaetigt" - die Frist ist um, ESI sieht nichts UND der
                       Bestand deckt es nicht. Hier lohnt ein Blick ins
                       Spiel.

    `plan_runs` (emm670) = {tid: geplante Runs}. Ein Haken zaehlt nur bis
    zur Planmenge - wer mehr faehrt, als der Plan vorsieht, soll dafuer
    keine Dauerwarnung bekommen.

    `gedeckt` (emm664, Nutzer-Frage 24.10.2026: "kann MoMa nicht pruefen
    ob ueber alle Plaene hinweg gesehen genuegend Crystalline Carbonide
    da ist? oder fehlt wirklich und tatsaechlich 1 Run?") = Menge der
    type_ids, deren Bestand den offenen Bedarf schon deckt. SEIN FALL:
    973 Runs abgehakt, ESI sieht 972 - Differenz EINS, bei 9'718'312
    Stueck Crystalline Carbonide im Hangar. Die Warnung war wahr ("ESI
    belegt diesen Haken nicht") und trotzdem wertlos: aus ihr folgt
    nichts, weil das Material da ist. Eine Warnung, aus der nichts
    folgt, trainiert den Nutzer darauf, Warnungen zu uebersehen - und
    dann uebersieht er die eine, die zaehlt.

    Rein und ohne Fenster pruefbar. `haken_ts` = {tid: Zeitpunkt des
    Hakens}, `geliefert`/`laufend` = {tid: Runs} aus ESI.
    """
    aus = {}
    for _t, _n in (haken_runs or {}).items():
        try:
            _t, _n = int(_t), int(_n or 0)
        except (TypeError, ValueError):
            continue
        if _n <= 0:
            continue
        # MEHR ABGEHAKT ALS GEPLANT ZAEHLT NUR BIS ZUM PLAN (emm670).
        # Gemessen bei Promethium Mercurite: 575 abgehakte Runs gegen 329
        # geplante. Ohne Deckel vergleicht die Pruefung 575 gegen die 329,
        # die ESI diesem Plan zuordnen KANN - und meldet auf Dauer
        # "unbestaetigt", obwohl alles stimmt. Eine Warnung, die sich nie
        # mehr abstellen laesst, ist schlimmer als keine: er gewoehnt sich
        # an sie. Was er ueber den Plan hinaus gebaut hat, ist
        # Mehrproduktion und kein Fortschritt DIESES Plans.
        _soll = int((plan_runs or {}).get(_t, 0) or 0)
        if _soll > 0:
            _n = min(_n, _soll)
        # GELIEFERT UND LAUFEND SIND ZWEI VERSCHIEDENE RUNS, ALSO SUMME
        # (emm747, Nutzer 28.10.2026: "zwischen den beiden mineralien
        # screenshots und dem catalist bau sind ueber 8h vergangen, ESI
        # haette tracken muessen"). GEMESSEN in seinem diagnose_export
        # vom 28.10., Plan "T1 Battlecruisers", Catalyst (16240):
        #     Job 677140263 ->  2 Runs, Status delivered
        #     Job 677188361 -> 48 Runs, Status active
        # Beide sind diesem Plan zugeordnet. `max(2, 48) = 48` gegen 50
        # abgehakte Runs ergab dauerhaft "unbestaetigt" - eine Warnung,
        # die durch Warten NIE verschwindet, weil die fehlenden 2 Runs
        # in einem Topf liegen, den `max` wegwirft. 2 + 48 = 50 stimmt.
        # WARUM SUMMIEREN HIER ERLAUBT IST: ein ESI-Job hat GENAU EINEN
        # Status. `geliefert` entsteht aus `_frozen_auto_checked` (nur
        # status 'delivered'), `laufend` aus `_bd_active_jobs_map` (nur
        # active/paused/ready) - dieselben Runs koennen also nicht in
        # beiden stehen. Das ist der Unterschied zu `_hr_h[tid] = max(...)`
        # in mw_bauplan_tabs (emm654): dort sind es dieselben Runs ueber
        # mehrere STUFEN, da waere Summieren eine Doppelzaehlung.
        _belegt = (int((geliefert or {}).get(_t, 0) or 0)
                   + int((laufend or {}).get(_t, 0) or 0))
        if _belegt >= _n:
            aus[_t] = ("bestaetigt", _n, _belegt)
            continue
        # BESTAND SCHLAEGT BELEG (emm664): liegt genug davon da, ist der
        # fehlende Beleg folgenlos - egal, ob der Run ausserhalb lief,
        # das Erzeugnis zugekauft wurde oder die Job-Zuordnung ihn
        # verloren hat. Am Ende zaehlt, was im Hangar liegt.
        # de_scan4: aus - BEGRUENDUNG: "gedeckt" ist ein interner
        # ZUSTANDSNAME dieser Funktion, keine Oberflaechen-Ausgabe. Er
        # steht in derselben Reihe wie "bestaetigt", "wartet" und
        # "unbestaetigt" und wird NIE angezeigt - gemalt wird allein
        # der Fall "unbestaetigt" (s. aa657). Ohne diese Ausnahme waere
        # die Ratsche von 5 auf 6 gestiegen, und zwar fuer einen Text,
        # den kein Nutzer je sieht.
        if gedeckt and _t in gedeckt:
            aus[_t] = ("gedeckt", _n, _belegt)
            continue
        # de_scan4: an
        _ts = (haken_ts or {}).get(_t)
        try:
            _alt = float(jetzt) - float(_ts)
        except (TypeError, ValueError):
            # OHNE ZEITSTEMPEL NICHT WARNEN (Regel 3): alte Haken aus der
            # Zeit vor den Stempeln wuerden sonst alle rot.
            aus[_t] = ("wartet", _n, _belegt)
            continue
        aus[_t] = (("wartet" if _alt < float(frist_s) else "unbestaetigt"),
                   _n, _belegt)
    return aus


def offener_bedarf(build_runs, build_mats, erledigt, regel=None, merk=None):
    """{type_id: Menge} - was die NOCH OFFENEN Runs brauchen. (emm648)

    Herausgeloest, damit `nachlauf_runs` und der Zusammenlegen-Hinweis
    DIESELBE Zahl benutzen (Arbeitsregel 9). `build_mats` traegt die
    GESAMTmenge aller geplanten Runs - geteilt wird je Run und
    aufgerundet (Regel 3: lieber ein Stueck zu viel verlangen).
    `merk` = {} fuer mehrere Fragen mit DERSELBEN `regel` hintereinander
    (emm1869): jede Menge wird dann nur einmal gerechnet.
    """
    aus = {}
    for _t, _ges in (build_runs or {}).items():
        try:
            _t, _ges = int(_t), int(_ges or 0)
        except (TypeError, ValueError):
            continue
        if _ges <= 0:
            continue
        _offen = max(0, _ges - int((erledigt or {}).get(_t, 0) or 0))
        if _offen <= 0:
            continue
        for _m, _q in ((build_mats or {}).get(_t) or []):
            try:
                _pro = -(-int(_q or 0) // _ges)
            except (TypeError, ValueError):
                continue
            # (emm1187) MIT DER MENGENREGEL des Plans: was `_offen` Runs
            # wirklich brauchen (ein Job + Reserve) - "je Run x Runs" waere
            # mehr, als der Plan kauft, und loeste falsche Nachlauf-Runs
            # und Zusammenlegen-Warnungen aus.
            _q1187 = None
            if regel:
                from ..industry import menge_fuer_runs as _mfr1187
                if merk is None:
                    _q1187 = _mfr1187(regel, _t, int(_m), _offen)
                else:
                    _k1869 = (_t, int(_m), _offen)
                    if _k1869 not in merk:
                        merk[_k1869] = _mfr1187(regel, *_k1869)
                    _q1187 = merk[_k1869]
            aus[int(_m)] = aus.get(int(_m), 0) + (
                int(_q1187) if _q1187 is not None else _pro * _offen)
    return aus


def nachlauf_runs(build_runs, build_mats, je_run, erledigt, lager,
                  ofen=None, runden=12, regel=None, teil_kauf=None,
                  zurueck=None, kaufen=()):
    """Welche Runs muss der Plan NACHZIEHEN? (emm645)

    DAS LOCH, DAS DEN NUTZER MONATE GEKOSTET HAT: die geplante Run-Zahl
    einer Zwischenstufe ist eine EINMAL-ZAHL vom Einfrieren. Sind alle
    diese Runs abgehakt, nimmt der Plan an, das Erzeugnis sei fuer immer
    da. In Wirklichkeit hat die naechste Stufe es verbraucht - dafuer ist
    es ja da - und braucht mehr. Ausdruecken kann der Plan das nicht:
    Runs alle abgehakt, `buy` ist 0 (er baut es selbst), und Stock
    Locations meldet selbstgebaute Posten grundsaetzlich nicht. Der
    Posten steht stumm rot da, und der Nutzer steht vor dem leeren
    Reaktor.

    GEMESSEN an seinem Stand vom 24.10.2026: 351'435 Stueck in 16
    solchen Posten, groesster Sulfuric Acid 134'361.

    REKURSIV, weil die Antwort sonst nichts wert ist (seine Frage: "wie
    soll ich die runs ausführen wenn mir material fehlt das ich niemals
    nachkaufen kann?"): ein Nachlauf-Run braucht selbst Zutaten, die
    wieder fehlen koennen. Es wird so lange aufgeloest, bis sich nichts
    mehr aendert - bei ihm endete die Kette nach zwei Stufen (1 Run
    Fernite Alloy -> 3 Runs Fernite Carbide), alle Zutaten im Hangar.
    Jede Reaktionskette endet irgendwann bei kaufbarem Mondmaterial;
    was dann noch fehlt, ist ein EINKAUF und steht in `fehlt_kauf`.

    `je_run`   = {tid: Stueck je Run} - aus dem Plan selbst
                 (`build_made` / `build_runs`), nicht aus der SDE: dort
                 hat z.B. Tungsten Carbide ZWEI Rezepte (20 und 10'000
                 je Run), und wer das falsche erwischt, rechnet um den
                 Faktor 500 daneben (mir am 24.10. passiert).
    `erledigt` = {tid: Runs} geliefert/laufend/abgehakt
    `ofen`     = {tid: Stueck}, die laufende Jobs noch liefern

    `teil_kauf` = Items, die der Plan TEILS KAUFT, TEILS BAUT (emm1441,
                 `plan["teil_kauf"]`). Ihre Luecke ist der geplante
                 EINKAUF, kein Nachlauf - sonst verlangte die Zeile vom
                 ersten Moment an Hunderte "more run(s)", wo der Plan
                 bewusst die guenstigen Orders kauft.

    `zurueck` = {tid: Runs}, die `erledigt` nur enthaelt, weil der BESTAND sie
                 deckt (`bestand_deckt_runs`) - gebaut sind sie nicht. Braucht
                 ein Zusatz-Run den Bestand doch, kommen zuerst DIESE Runs
                 zurueck; gekauft wird nur, was auch sie nicht liefern
                 (emm1895). GEMESSEN: Ferrogel, 400 je Run, teils gekauft.
                 Jeder Einkauf von 400 strich einen geplanten Run (Bedarf OHNE
                 Zusatz-Runs), und MIT ihnen fehlten danach wieder 400 -
                 siebenmal hintereinander, bis kein Run mehr uebrig war.
                 Fuer Items ohne Kauf-Teil aendert sich nichts: ihre Luecke
                 wurde schon immer ganz in Runs gerechnet.
    `kaufen`  = Items, bei denen Kaufen als guenstiger GEWAEHLT ist (emm1653):
                 hier kommen nur GANZE Runs zurueck, der angebrochene letzte
                 bleibt ein Einkauf. Sonst gilt der geplante Run - 70 Stueck
                 mehr im Hangar verlangten vorher 330 zu kaufen.

    Liefert ({tid: zusaetzliche Runs}, {tid: zu kaufende Stueck}).
    """
    _tk1441 = set()
    # (emm1442) Nur Items MIT Kauf-Teil: der Merker 0 heisst "wegen der
    # Tiefe GANZ gebaut" - dort ist eine Luecke weiter ein Nachlauf.
    _tk_roh1442 = teil_kauf or ()
    for _x1441 in _tk_roh1442:
        try:
            if (isinstance(_tk_roh1442, dict)
                    and float(_tk_roh1442[_x1441] or 0) <= 0):
                continue
            _tk1441.add(int(_x1441))
        except (TypeError, ValueError):
            continue
    _br = {int(k): int(v or 0) for k, v in (build_runs or {}).items()}
    _je = {int(k): max(1, int(v or 1)) for k, v in (je_run or {}).items()}
    _erl = {int(k): int(v or 0) for k, v in (erledigt or {}).items()}
    _vor = {int(k): int(v or 0) for k, v in (lager or {}).items()}
    for _t, _q in (ofen or {}).items():
        _vor[int(_t)] = _vor.get(int(_t), 0) + int(_q or 0)
    extra, kauf = {}, {}
    _kf1895 = {int(k) for k in (kaufen or ())}
    _zur1895 = {int(k): min(int(v or 0), _erl.get(int(k), 0))
                for k, v in (zurueck or {}).items()}
    _merk1869 = {}

    def _bedarf(zusatz):
        """Materialbedarf aller OFFENEN Runs plus der Nachlauf-Runs.

        emm648: dieselbe Zaehlung wie `offener_bedarf` - die Nachlauf-Runs
        kommen als negativ Erledigtes dazu, damit es EINE Stelle bleibt.
        """
        _erl2 = {_t: _erl.get(_t, 0) - int(zusatz.get(_t, 0)) for _t in _br}
        return offener_bedarf(_br, build_mats, _erl2, regel, _merk1869)

    for _ in range(max(1, int(runden))):
        _b = _bedarf(extra)
        _neu = False
        for _m, _br_m in _b.items():
            # Eigene Produktion dieses Materials (offene + Nachlauf-Runs).
            _eigen = 0
            if _br.get(_m):
                _eigen = (max(0, _br[_m] - _erl.get(_m, 0))
                          + int(extra.get(_m, 0))) * _je.get(_m, 1)
            _luecke = _br_m - _vor.get(_m, 0) - _eigen
            if _luecke <= 0:
                continue
            if _br.get(_m) and _m not in _tk1441:
                _dazu = -(-_luecke // _je.get(_m, 1))     # aufrunden
                if _dazu > 0:
                    extra[_m] = int(extra.get(_m, 0)) + _dazu
                    _neu = True
            else:
                # (emm1895) erst die vom Bestand gestrichenen Runs zurueck,
                # dann erst kaufen.
                _her = 0
                if _br.get(_m):
                    _her = min(_zur1895.get(_m, 0) - int(extra.get(_m, 0)),
                               _luecke // _je.get(_m, 1) if _m in _kf1895
                               else -(-_luecke // _je.get(_m, 1)))
                if _her > 0:
                    extra[_m] = int(extra.get(_m, 0)) + int(_her)
                    _luecke -= int(_her) * _je.get(_m, 1)
                    _neu = True
                    if _luecke <= 0:
                        kauf.pop(_m, None)
                        continue
                # Niemand baut es: das ist ein Einkauf, kein Run.
                if kauf.get(_m) != _luecke:
                    kauf[_m] = _luecke
                    _neu = True
        if not _neu:
            break
    return extra, kauf


def nachlauf_waehlen(rechne, zutaten, entscheide):
    """Nachlauf-Runs mit KAUFEN ODER BAUEN je Item (emm1653).
    `rechne(kaufen)` -> ({tid: Runs}, {tid: zu kaufen}), die Items in
    `kaufen` werden gekauft statt nachgebaut; `entscheide(tid, mit_bau,
    mit_kauf)` -> "kauf" oder "bau". Verbraucher zuerst: wird er gekauft,
    entfallen die Runs seiner Vorstufen. -> (Runs, zu kaufen, {tid: Weg})."""
    kaufen, wege = set(), {}
    extra, kauf = rechne(kaufen)
    while True:
        offen = sorted(t for t in extra if t not in wege)
        if not offen:
            return extra, kauf, wege
        t = next((x for x in offen if not any(
            x == m for o in offen if o != x
            for m, _q in (zutaten.get(o) or ()))), offen[0])
        anders = rechne(kaufen | {t})
        if (int(anders[1].get(t, 0) or 0) <= 0
                or int(anders[0].get(t, 0) or 0) >= int(extra[t] or 0)):
            # (emm1895) alles davon sind geplante Runs, die der Bestand nur
            # gestrichen hatte - Kaufen spart hier keinen Run.
            wege[t] = "bau"
            continue
        wege[t] = entscheide(t, (extra, kauf), anders)
        if wege[t] == "kauf":
            kaufen.add(t)
            extra, kauf = anders


def run_zustand(geliefert, laeuft, abholbereit, aus_bestand, runs_plan):
    """Welchen PUNKT bekommt eine fertige Runplaner-Zeile? (emm645)

    HERAUSGELOEST, NICHT GEAENDERT. Die Entscheidung stand bisher als
    Ausdruck mitten im Zeilenaufbau (mw_bauplan_tabs). Sie ist die
    Sicherheit des Nutzers - seine Worte am 24.10.2026: "das ist ja meine
    sicherheit um zu wissen 'ah okey' ich habe die Runs fertig
    abgeschlossen und kann zu komponenten wechseln". Bevor der Runplaner
    dynamische Nachlauf-Runs bekommt, gehoert diese Regel an eine Stelle,
    die man ohne Fenster pruefen kann - sonst merkt niemand, wenn ein
    Umbau sie verbiegt.

    Die vier Zustaende und WARUM es sie gibt (alles Nutzer-Befunde):
      "laeuft"       - ein Job laeuft wirklich (Status active). "ready"
                       zaehlt NICHT dazu: fertig gebaut, nur noch nicht
                       abgeholt (Entscheid Sitzung 14, nach dem Screenshot
                       "da steckt aber schon lange nichts mehr in der
                       Bauschleife").
      "fertig"       - ESI hat geliefert ODER ein Job ist abholbereit. NUR
                       hier gibt es den gruenen Punkt: gruen heisst im
                       ganzen Werkzeug "ESI hat die Runs geliefert".
      "bestand"      - kein Job, aber der Bestand deckt die Runs (emm518,
                       "oxygen und hydrogen fuel blocks, habe ich nie
                       gebaut aber dazu gekauft, warum zeigt ESI gruener
                       Punkt = wurde gebaut?") - gedaempfter Punkt.
      "nicht_noetig" - kein Beleg irgendeiner Art (emm521): frueher der
                       Auffangzweig, der faelschlich gruen wurde.

    `laeuft` kommt bereits bereinigt herein (ein Job, der nachweislich
    einem ANDEREN Plan gehoert, wurde dort auf 0 gesetzt) - diese Frage
    braucht die Job-Zuordnung und gehoert nicht in eine reine Funktion.
    """
    try:
        _gel = int(geliefert or 0)
        _lauf = int(laeuft or 0)
        _fert = int(abholbereit or 0)
        _best = int(aus_bestand or 0)
        _plan = int(runs_plan or 0)
    except (TypeError, ValueError):
        return "nicht_noetig"
    if _lauf > 0 and _gel < _plan:
        return "laeuft"
    # de_scan4: aus - BEGRUENDUNG: "fertig" ist ein interner ZUSTANDSNAME
    # dieser Funktion, in derselben Reihe wie "laeuft"/"bestand"/
    # "nicht_noetig" (die stehen nicht in der Scanner-Wortliste, darum
    # schlug nur dieses eine Wort an). Angezeigt wird der Name NIE - die
    # Oberflaeche malt Punkte und uebersetzte Statustexte (emm696).
    if _gel > 0 or _fert > 0:
        return "fertig"
    # de_scan4: an
    if _best > 0:
        return "bestand"
    return "nicht_noetig"


def zusammenlegen_noetig(bedarf, je_besitzer):
    """Wo reicht die SUMME, aber kein einzelner Charakter? (emm645)

    NUTZER 24.10.2026: "charaktere sind quasi ein erweiterter hangar ...
    Alle meine Accounts/Charaktere verwende ich wie 1 einziger riesiger
    Mastercharakter". Genau so rechnet MoMa - und genau da liegt die
    Falle: ein EVE-Job greift nur auf den Hangar SEINES Charakters zu.

    GEMESSEN an seinem Fall: Ceramic Powder 26'150 insgesamt, davon
    Berry Motor 22'400 und Peanut Motor 3'750. Fuer 255 Runs Sylramic
    Fibers braucht er 24'990 - die Summe reicht, kein einzelner Slot
    kann starten. MoMa meldete "covered", EVE zeigte "3'750 / 24'939".

    `bedarf` = {type_id: Menge}, `je_besitzer` = {type_id: {Name: Menge}}.
    Liefert NUR die echten Faelle:
        {type_id: {"brauch", "gesamt", "bester", "bester_menge", "fehlt"}}
    Nichts gemeldet wird, wenn schon die Summe nicht reicht - das ist ein
    EINKAUFS-Fall und steht an anderer Stelle (Regel: eine Meldung je
    Ursache, sonst stehen zwei Warnungen fuer dasselbe Material da).
    Rein und ohne Fenster pruefbar.
    """
    aus = {}
    for _t, _b in (bedarf or {}).items():
        try:
            _t, _b = int(_t), int(_b or 0)
        except (TypeError, ValueError):
            continue
        if _b <= 0:
            continue
        _wer = {k: int(v or 0) for k, v in ((je_besitzer or {}).get(_t)
                                            or {}).items() if int(v or 0) > 0}
        if not _wer:
            continue
        _ges = sum(_wer.values())
        _bester = max(_wer, key=lambda k: _wer[k])
        if _ges < _b or _wer[_bester] >= _b:
            continue           # zu wenig insgesamt / ein Slot reicht
        # de_scan4: aus - BEGRUENDUNG: "fehlt" ist ein interner KARTEN-
        # SCHLUESSEL (wie "brauch"/"gesamt"/"bester"); angezeigt wird die
        # ZAHL dahinter, formatiert in uebersetzte t()-Texte
        # ("consolidate {n} from {who}", mw_bauplan_tabs) (emm696).
        aus[_t] = {"brauch": _b, "gesamt": _ges, "bester": _bester,
                   "bester_menge": _wer[_bester], "fehlt": _b - _wer[_bester]}
        # de_scan4: an
    return aus


def start_blocker(mats, build_runs, lager, virt=None):
    """Warum kann dieser Job JETZT nicht starten? (emm645)

    NUTZER 24.10.2026, nach einer langen Suche: "warum kann ich dann
    keine Components bauen weil mir ingame sylramic Fibers fehlt?" -
    Antwort: weil 4'236'000 Sylramic Fibers in laufenden Reaktionen
    stecken, die erst am 27.10. fertig sind. Ihm fehlte kein Material,
    ihm fehlte die ANZEIGE. Der Runplaner zeigte die Komponenten-Zeile
    wie etwas, das man sofort starten koennte.

    Gegenstueck zu `_baubereit` im Materialien-Reiter: dasselbe
    Ja/Nein, aber MIT Begruendung. Gerechnet wird gegen `build_mats` -
    die exakten Mengen des Plans (Regel 9), ohne Pipeline-Anteil
    (`virt`): der Reaktor-Inhalt liegt nicht im Hangar.

    Liefert [] (startbereit) oder eine Liste
        [{"tid", "braucht", "da", "grund"}]
    mit `grund` = "wird_gebaut" (die Zutat haengt selbst am Bau - erst
    danach stimmt die Zusage) oder "zu_wenig".
    """
    aus = []
    for _m, _q in (mats or []):
        try:
            _m, _q = int(_m), int(_q or 0)
        except (TypeError, ValueError):
            continue
        if _q <= 0:
            continue
        _da = (int((lager or {}).get(_m, 0) or 0)
               - int((virt or {}).get(_m, 0) or 0))
        if int((build_runs or {}).get(_m, 0) or 0) > 0:
            # Zutat wird selbst gebaut: startbereit ist sie erst, wenn sie
            # WIRKLICH schon im Lager liegt (nicht in der Pipeline).
            if _da < _q:
                aus.append({"tid": _m, "braucht": _q, "da": max(0, _da),
                            "grund": "wird_gebaut"})
            continue
        if _da < _q:
            aus.append({"tid": _m, "braucht": _q, "da": max(0, _da),
                        "grund": "zu_wenig"})
    return aus


def fehlbedarf_vorschau(build_runs, build_mats, out_qty_map, delivered,
                        live_stock, im_bestand=None, regel=None):
    """Was wird beim Abarbeiten der RESTLICHEN Runs fehlen? (pur, testbar)

    NUTZER-VORFAELLE (Sitzung 8): 290 Ferrofluid, 805 Ferrogel, dann Hexite
    und wieder Ferrofluid - immer derselbe Mechanismus: der eingefrorene
    Plan haelt per max(eingefroren, live) am Einfrier-Bestand fest (bewusst,
    damit Verbrauchtes die Einkaufsliste nicht wieder aufreisst), ist aber
    BLIND dafuer, wenn Bestand real verschwindet (verkauft, anderer Bau,
    beim Einfrieren als Pipeline gezaehlt). Diese Vorschau rechnet gegen den
    ROHEN Ist-Bestand (live_stock = aktuelles Lager + Pipeline, NICHT der
    max-Merge) und beantwortet: "wenn ich jetzt alle restlichen Jobs starte,
    was fehlt mir dann - und wie viel?"

    Je Bau-Item: remaining = max(0, plan_runs - geliefert). Der Rest-Bedarf
    je Zutat wird aus den EXAKTEN Planmengen (build_mats) anteilig
    hochgerechnet - ceil je Verbraucher, also hoechstens 1 Stueck zu streng
    pro Verbraucher, nie zu lasch. Die Rest-Produktion eigener Runs wird
    gutgeschrieben (3 restliche Ferrogel-Runs decken den Ferrogel-Bedarf,
    brauchen aber selbst Ferrofluid + Hexite - genau die Kaskade des
    Nutzers).

    Rueckgabe: [(type_id, fehlt, rest_bedarf, da, rest_produktion)],
    absteigend nach Fehlmenge; leer = alles deckt sich."""
    rem, need = restbedarf_map(build_runs, build_mats, delivered, regel)
    # ZWEI ERLEDIGT-BEGRIFFE (Nutzer 30.09.2026: "kann man die Nebenwirkung
    # verhindern?"). `delivered` (inkl. Hand-Haken) sagt, welche Runs ihre
    # ZUTATEN schon verbraucht haben. Ob ihr ERZEUGNIS schon im Bestand
    # steht, sagt nur ESI: `im_bestand` = Runs, deren Output geliefert oder
    # als Pipeline in `live_stock` steckt. Ein abgehakter Run, den ESI noch
    # nicht kennt, zaehlt deshalb weiter als kommende Produktion - sonst
    # fehlte sein Erzeugnis kurz, bis der naechste Abruf ihn sieht.
    # Ohne `im_bestand`: wie bisher dieselbe Karte fuer beides.
    rem_p = (restbedarf_map(build_runs, {}, im_bestand)[0]
             if im_bestand is not None else rem)
    out = []
    for m, bedarf in need.items():
        prod = rem_p.get(m, 0) * int((out_qty_map or {}).get(m, 1) or 1)
        da = int((live_stock or {}).get(m, 0) or 0)
        bilanz = da + prod - bedarf
        if bilanz < 0:
            out.append((m, -bilanz, bedarf, da, prod))
    out.sort(key=lambda x: -x[1])
    return out


def war_gedeckt_status(rest_fehlt, gedeckt_einmal, tids):
    """Welche Materialien waren SCHON EINMAL gedeckt und fehlen JETZT?

    NUTZER-VORFALL (Sitzung 12): "Wie kann Fehlbedarf entstehen, wenn ich
    doch einmal alles komplett eingekauft habe? Das sollte nicht moeglich
    sein." - Richtig. Wenn es doch passiert, ist es KEIN Rechenartefakt,
    sondern ein echter Vorfall: versehentlich weggeworfen, anderweitig
    verbaut, verkauft.

    Genau das unterscheidet diese Funktion. Ein Material, das NIE gedeckt
    war, ist schlicht noch nicht gekauft ("kaufen"). Eines, das gedeckt WAR
    und jetzt fehlt, verdient eine andere Aussage - und nur dort darf die
    Einkaufsliste ueberhaupt wieder wachsen (und auch dann nur auf Klick:
    "gekauft ist gekauft").

    rest_fehlt:      {type_id: fehlende_menge} aus `fehlbedarf_vorschau`
    gedeckt_einmal:  Menge/Liste der type_ids, die frueher gedeckt waren
    tids:            alle type_ids, die der Plan ueberhaupt kennt

    Rueckgabe: (neu_gedeckt, verloren)
      neu_gedeckt = type_ids, die JETZT gedeckt sind und gemerkt werden
                    sollen (Aufrufer legt sie zum Bestand dazu)
      verloren    = {type_id: fehlende_menge} - war gedeckt, fehlt jetzt
    """
    _fehlt = {int(k): int(v) for k, v in (rest_fehlt or {}).items()}
    _frueher = {int(x) for x in (gedeckt_einmal or ())}
    _alle = {int(x) for x in (tids or ())}
    neu_gedeckt = {t for t in _alle if t not in _fehlt}
    verloren = {t: q for t, q in _fehlt.items() if t in _frueher}
    return neu_gedeckt, verloren


def verlust_stabil(verlust_roh, seit, jetzt, mindestdauer=3600.0):
    """Nur Verluste melden, die LANGE GENUG bestehen.

    WARUM (Nutzer, Sitzung 12): "ESI-Daten werden ca. stuendlich geliefert."
    Fuer ASSETS stimmt das - CCP cacht sie bis zu einer Stunde. Wer gerade
    Material gekauft hat, sieht es in ESI also noch nicht: der Bestand
    erscheint zu niedrig, und ein frisch gekauftes Material saehe aus wie
    ein Verlust. Ein Fehlalarm direkt nach dem Einkauf waere das Gegenteil
    von hilfreich - er wuerde zum Doppelkauf verleiten.

    Deshalb zaehlt hier die DAUER: ein Fehlbetrag wird erst gemeldet, wenn
    er die Asset-Cachezeit ueberdauert hat. Was nach einem Kauf wieder
    verschwindet, war nie ein Verlust.

    verlust_roh:   {type_id: menge} - was die Rechnung JETZT als fehlend sieht
    seit:          {type_id: zeitstempel} - seit wann schon (wird gepflegt)
    jetzt:         aktueller Zeitstempel
    mindestdauer:  Sekunden, die ein Fehlbetrag bestehen muss (Vorgabe 1 h)

    Rueckgabe: (zu_melden, seit_neu)
    """
    _roh = {int(k): int(v) for k, v in (verlust_roh or {}).items()}
    _seit = {int(k): float(v) for k, v in (seit or {}).items()}
    # Verschwundene Fehlbetraege vergessen - sonst zaehlte eine alte,
    # laengst behobene Luecke spaeter wieder mit.
    seit_neu = {t: _seit.get(t, jetzt) for t in _roh}
    zu_melden = {t: q for t, q in _roh.items()
                 if (jetzt - seit_neu[t]) >= mindestdauer}
    return zu_melden, seit_neu


def fertig_menge(plan_runs, geliefert, laufend):
    """Wie viele Runs eines Items gelten als ERLEDIGT - gedeckelt auf den Plan.

    NUTZER-VORFALL (Sitzung 13, Screenshot): eingefrorener Plan vom 28.08.,
    Quantum Microprocessor. Der Runplaner verlangte 7'321 Runs, obwohl der
    Materialien-Reiter daneben 3'700 vorhanden und nur 3'661 fehlend auswies.
    Er hatte die Haelfte laengst gebaut - der eingefrorene Plan wusste nur
    nichts davon.

    Gezaehlt wird NUR, was ESI als abgeliefert (`_bd_runplan_delivered`) oder
    als gerade laufend (`_bd_active_jobs_map`) gesehen hat - also Ausführung
    DIESES Plans. Bewusst NICHT der Lagerbestand: der kann gekauft, gelootet
    oder fuer einen anderen Plan gedacht sein.

    Der Deckel ist noetig, weil man MEHR bauen kann als geplant; ohne ihn
    zeigte die naechste Zuteilung negative Runs.
    """
    return max(0, min(int(geliefert or 0) + int(laufend or 0),
                      int(plan_runs or 0)))


def rest_und_budget(runs, budget):
    """Eine Zuteilung gegen das Erledigt-Budget verrechnen.

    Gibt (offene Runs dieser Zuteilung, verbleibendes Budget) zurueck. Die
    Zuteilungen eines Items werden der Reihe nach abgearbeitet; die Summe der
    offenen Runs bleibt dadurch exakt Plan minus Erledigt - es geht nichts
    verloren und nichts wird doppelt abgezogen.

    EINE WAHRHEIT: der Runplaner-Baum rechnet nicht selbst, er ruft das hier.
    """
    r = max(0, int(runs or 0))
    b = max(0, int(budget or 0))
    weg = min(b, r)
    return r - weg, b - weg


def job_fahrer(job):
    """Name des Charakters, der den Job GESTARTET hat (emm1887) - rein.

    Ein Corp-Job traegt als "char" den Corp-Namen; wer ihn gestartet hat,
    steht in "installer" (emm1572). Fuer die Frage "zu welcher Zeile des Run
    planners gehoert er" zaehlt der Mensch, nicht die Corp (CORP =
    CHARAKTER)."""
    return (job or {}).get("installer") or (job or {}).get("char")


def jobs_je_fahrer(jobs):
    """{tid: [Job]} mit dem Starter als "char" (s. `job_fahrer`), Kopien der
    Eintraege - die Quelle bleibt unveraendert. Rein."""
    return {t: [dict(j, char=job_fahrer(j)) for j in (js or ())]
            for t, js in (jobs or {}).items()}


def lauf_jobs_je_zeile(zeilen, jobs):
    """JEDER LAUFENDE JOB MARKIERT GENAU EINE RUNPLANER-ZEILE (emm1307).

    Nutzer 08.12.2026 mit Bild: "warum ist ESI getrackt mit gruenem hacken
    von ESI gesetzt, aber gruener Dot fehlt?". NACHGESTELLT an seinem Plan
    (Datenkopie): zehn abholbereite Jobs a 10 Runs bei Leziris Gotflow
    setzten den Haken "DONE per ESI" auf DREI Zeilen (Runde 1, 2 und 3,
    jede 10 x 10), den gruenen Punkt bekam nur Runde 1. Grund: die Marke
    pruefte jede Zeile fuer sich gegen ALLE Jobs des Charakters, das
    Erledigt-Budget vergibt jeden Run aber nur einmal.

    `zeilen` = [(schluessel, tid, plan_runs, charakter_name, teile)] in der
    Reihenfolge des Baums; `teile` = die Runs je Job dieser Zeile (dieselbe
    Aufteilung wie die Blaupausen-Anzeige, `_bp_teile`). `jobs` = {tid:
    [Job, ...]} (wie `_bd_active_jobs_map`: "char", "runs", "status").
    Jobs ohne Charakter markieren nichts (wie bisher).
    Vergeben wird in drei Durchgaengen, jeder Job hoechstens einmal, die
    Zeilen immer in der Reihenfolge des Baums (Runde 1 vor Runde 2):
      1. Jobs, deren Run-Zahl zu einem Teil der Zeile passt (10 Jobs a 10
         -> die erste 10x10-Zeile; 5 Jobs -> dieselbe Zeile, angefangen);
      2. anders geschnitten, aber dieselbe Bestellung: die Summe der
         uebrigen Jobs ist genau der Rest der Zeile;
      3. was dann noch uebrig ist, der Reihe nach an Zeilen, die noch
         nicht voll sind.
    Rein. -> {schluessel: [Jobs]} (nur Zeilen, die Jobs bekommen)."""
    def _r(j):
        try:
            return max(0, int(j.get("runs") or 0))
        except (TypeError, ValueError):
            return 0
    pool = {}
    for tid, js in (jobs or {}).items():
        for j in (js or []):
            if not j.get("char"):
                continue
            try:
                pool.setdefault((int(tid), str(j["char"])), []).append(j)
            except (TypeError, ValueError):
                continue
    aus = {}

    def _offen(sk, runs):
        return max(0, int(runs or 0)) - sum(_r(j) for j in aus.get(sk, ()))
    # KEIN VORRANG FUER "DIE ZEILE, DIE GANZ PASST" (gemessen 08.12.2026 an
    # seinem Plan: mit 5 Jobs a 10 nahm sich die 3x10-Zeile der VIERTEN Runde
    # drei davon, Runde 1 den Rest - niemand startet Runde 4 vor Runde 1).
    for sk, tid, runs, cname, teile in zeilen:           # 1. passende Teile
        p = pool.get((int(tid), str(cname)))
        if not p:
            continue
        soll = [int(x) for x in (teile or ()) if int(x or 0) > 0]
        for j in list(p):
            if _r(j) in soll:
                soll.remove(_r(j))
                aus.setdefault(sk, []).append(j)
                p.remove(j)
    for sk, tid, runs, cname, teile in zeilen:           # 2. gleiche Summe
        p = pool.get((int(tid), str(cname)))
        if p and _offen(sk, runs) > 0 \
                and sum(_r(j) for j in p) == _offen(sk, runs):
            aus.setdefault(sk, []).extend(p)
            del p[:]
    for sk, tid, runs, cname, teile in zeilen:           # 3. der Rest
        p = pool.get((int(tid), str(cname)))
        while p and _offen(sk, runs) > 0:
            aus.setdefault(sk, []).append(p.pop(0))
    return aus


def haken_ungedeckt(zeilen, haken_schluessel, gehakt, gedeckt):
    """Bei welchen Items gibt es eine ABGEHAKTE Zeile, die ESI NICHT ganz
    deckt? (emm1307, Nutzer 08.12.2026 mit Bild: "das sieht mir mehr wie
    eine Warnung aus bei ESI Done" - die Warnung "ESI does not confirm
    this" stand auch auf Zeilen mit gruenem Punkt.)

    Die Haken-Warnung gilt je ITEM ("du hast n abgehakt, ESI sieht m"); an
    welcher Zeile sie steht, entschied bisher nur der Haken. Sie gehoert an
    die abgehakte Zeile, der die Deckung FEHLT - nicht an eine, die ESI
    gerade bestaetigt hat. Nur wenn es keine solche Zeile gibt, bleibt sie
    wie bisher an der ersten abgehakten (die Differenz muss sichtbar
    bleiben, emm747).

    `zeilen` = [(schluessel, tid, plan_runs, charakter)] und
    `haken_schluessel` = [Haken-Schluessel je Zeile] in DERSELBEN
    Reihenfolge, `gehakt` = Menge der gesetzten Haken, `gedeckt` =
    {schluessel: gedeckte Runs} aus `budget_eigene_zuerst`.
    Rein. -> Menge der tids."""
    aus = set()
    for (sk, tid, runs, _cn), hk in zip(zeilen or (), haken_schluessel or ()):
        if hk in (gehakt or ()) and \
                int((gedeckt or {}).get(sk, 0) or 0) < max(0, int(runs or 0)):
            aus.add(int(tid))
    return aus


def budget_eigene_zuerst(zeilen, budget, eigene_lauf, zuerst=None,
                         gehakt=None):
    """Erledigt-Budget auf die Runplaner-Zeilen verteilen - LAUFENDE JOBS
    ZUERST BEI DEM CHARAKTER, DER SIE FAEHRT.

    Nutzer 29.09.2026 (Screenshot Basilisk): Nonlinear Metamaterials, 34 Runs
    bei Banana Motor UND 34 bei Peanut Motor. Nur Peanut Motor hatte gebaut -
    trotzdem bekam Banana Motors Zeile den blauen Lauf-Punkt. Das Budget war
    je ITEM und wurde der Reihe nach verbraucht; Banana stand in der Liste
    vor Peanut und nahm sich die 34 laufenden Runs von Peanut.

    `zeilen` = [(schluessel, tid, plan_runs, charakter_name)] in der
    Reihenfolge des Baums, `budget` = {tid: gedeckte Runs (geliefert +
    laufend)}, `eigene_lauf` = {tid: {charakter_name: laufende Runs}}.
    Rueckgabe ({schluessel: gedeckte Runs}, Rest-Budget).
    Runde 1: jeder Charakter bekommt seine EIGENEN laufenden Runs.
    Runde 2: der Rest (geliefert, ohne Charakter) der Reihe nach wie bisher.
    Die Summe bleibt exakt wie vorher - es wird nur anders zugeteilt.

    `zuerst` (emm1307) = {schluessel: Runs der Jobs, die GENAU DIESE Zeile
    markieren} aus `lauf_jobs_je_zeile`. Diese Zeilen nehmen sich ihre
    eigenen laufenden Runs VOR Runde 1 (Runde 0) - sonst traegt eine Zeile
    den gruenen Haken "DONE per ESI" und eine ANDERE Zeile desselben
    Charakters den Punkt. Ohne `zuerst` rechnet die Funktion wie bisher.

    `gehakt` (emm1887) = Schluessel der abgehakten Zeilen. Was in Runde 2
    noch uebrig ist (gestartet von einem Charakter, der hier keine Zeile
    hat), geht zuerst an diese Zeilen. NUTZER 30.12.2026: "ich starte die
    runs mit zufaelligen charaktere ich folge nicht der Runplaner
    charakterliste" - sein Haken sagt, WELCHE Zeile er gestartet hat. Die
    Summe je Item bleibt gleich, nur die Verteilung auf die Zeilen folgt ihm.
    """
    rest = {int(t): max(0, int(v or 0)) for t, v in (budget or {}).items()}
    eigen = {int(t): {str(c): max(0, int(r or 0)) for c, r in (m or {}).items()}
             for t, m in (eigene_lauf or {}).items()}
    gedeckt = {}
    if zuerst:
        for sk, tid, runs, cname in zeilen:
            tid = int(tid)
            eig0 = eigen.get(tid, {}).get(str(cname), 0)
            take = min(max(0, int(zuerst.get(sk, 0) or 0)), eig0,
                       max(0, int(runs or 0)), rest.get(tid, 0))
            if take > 0:
                gedeckt[sk] = take
                rest[tid] -= take
                eigen[tid][str(cname)] = eig0 - take
    for sk, tid, runs, cname in zeilen:
        tid = int(tid)
        own = eigen.get(tid, {}).get(str(cname), 0)
        take = min(own, max(0, int(runs or 0)) - gedeckt.get(sk, 0),
                   rest.get(tid, 0))
        if take > 0:
            gedeckt[sk] = gedeckt.get(sk, 0) + take
            rest[tid] -= take
            eigen[tid][str(cname)] = own - take
    for sk, tid, runs, _cname in sorted(
            zeilen, key=lambda z: z[0] not in (gehakt or ())):
        tid = int(tid)
        offen = max(0, int(runs or 0)) - gedeckt.get(sk, 0)
        take = min(offen, rest.get(tid, 0))
        if take > 0:
            gedeckt[sk] = gedeckt.get(sk, 0) + take
            rest[tid] -= take
    return gedeckt, rest


def haken_nachtragen(zeilen, gehakt, erledigt):
    """Welche Zeilen bekommen einen Haken ZURUECK (nach einer Umverteilung)?

    Nutzer 29.09.2026: er hakte Peanut Motors Nonlinear-Zeile ab - und
    Banana Motors Zeile bekam einen gruenen Haken, den er nie gesetzt hatte.
    Die Regel "abgehakte Runs je Item ueberleben eine Umverteilung" gab die
    gemerkten Runs der ERSTEN offenen Zeile, bevor die Zeile, die den Haken
    wirklich traegt, sie verbraucht hatte.

    `zeilen` = [(schluessel, item_schluessel, runs)], `gehakt` = Menge der
    gesetzten Haken, `erledigt` = {item_schluessel: abgehakte Runs}.
    Erst verbrauchen die WIRKLICH gehakten Zeilen ihre Runs, nur was dann
    uebrig ist, wandert an offene Zeilen (nur ganze Zeilen). Rueckgabe: die
    Schluessel, die nachgetragen werden.
    """
    rest = {k: max(0, int(v or 0)) for k, v in (erledigt or {}).items()}
    for sk, ik, runs in zeilen:
        if sk in gehakt:
            rest[ik] = max(0, rest.get(ik, 0) - max(0, int(runs or 0)))
    neu = []
    for sk, ik, runs in zeilen:
        r = max(0, int(runs or 0))
        if sk not in gehakt and r > 0 and rest.get(ik, 0) >= r:
            neu.append(sk)
            rest[ik] -= r
    return neu


def plan_fortschritt_runs(plan_runs, geliefert, laufend=None, fremd=None,
                          plan_id=None, laufend_gewicht=0.5):
    """Fortschritt eines Bauplans in RUNS statt in Positionen.
    Gibt (erledigte Runs, geplante Runs) zurueck - beides als float.

    NUTZER 22.09.2026: "es fuehlt sich an, als gaebe es am Anfang kaum
    Fortschritt und dann springt der Fortschrittsbalken von 20 % auf 100 %
    und fertig."

    WARUM ER SPRANG: gezaehlt wurden POSITIONEN - eine Stufe galt als
    erledigt, sobald EIN Job dafuer geliefert war. Ein Plan mit 30 Positionen
    bewegt sich damit in 3,3-%-Spruengen, und eine Position mit 52 Runs sieht
    genauso weit aus wie eine mit 2. Jetzt zaehlen die RUNS: jeder einzelne
    Job schiebt den Balken ein Stueck.

    LAUFENDE JOBS ZAEHLEN HALB (`laufend_gewicht`). Gestartet ist nicht
    fertig - ein 4-Tage-Job darf nicht sofort als erledigt gelten. Aber er
    ist auch nicht nichts: der Nutzer hat Material verbraucht und einen Slot
    belegt. Halb heisst auch: der Balken geht beim Abliefern noch einmal
    HOCH, nie zurueck.

    "FEST ZUGEORDNET" (seine Worte): `fremd` ist {job_id: plan_id} aus der
    Zuordnungs-Tabelle. Ein Job, der nachweislich einem ANDEREN Plan gehoert,
    zaehlt hier nicht mit - sonst steigt der Balken zweier Plaene an
    demselben Job. Ohne Eintrag bleibt es bei der bisherigen Zaehlung
    (die Karte meldet solche Faelle als "shared").

    DECKEL JE POSITION: mehr als geplant kann eine Position nicht beitragen,
    sonst gliche ein einzelner grosser Job einen ganzen Plan aus.
    """
    def _i(v):
        try:
            return int(v or 0)
        except (TypeError, ValueError):
            return 0
    ziel = {int(t): _i(r) for t, r in (plan_runs or {}).items() if _i(r) > 0}
    if not ziel:
        return 0.0, 0.0
    _fremd = fremd or {}
    _pid = None if plan_id is None else str(plan_id)

    def _summe(jobs):
        aus = {}
        for j in (jobs or []):
            _t = j.get("product_type_id")
            if _t is None or int(_t) not in ziel:
                continue
            _jid = j.get("job_id")
            if _jid is not None:
                _gehoert = _fremd.get(int(_jid))
                if _gehoert is not None and str(_gehoert) != _pid:
                    continue      # belegt fremd - nicht meiner
            aus[int(_t)] = aus.get(int(_t), 0) + _i(j.get("runs"))
        return aus

    _gel = _summe(geliefert)
    _lauf = _summe(laufend)
    erledigt = 0.0
    for _t, _soll in ziel.items():
        _g = min(_soll, _gel.get(_t, 0))
        # Der laufende Rest fuellt nur auf, was die Lieferungen offen lassen.
        _l = min(_soll - _g, _lauf.get(_t, 0))
        erledigt += _g + _l * float(laufend_gewicht)
    return erledigt, float(sum(ziel.values()))


def eigene_kopie_lage(noetig, user_runs, esi_runs, esi_kopien=None):
    """Blaupausen-Lage eines Endprodukts mit Haken "Eigene BPC":
    {"copies", "runs"} - oder None, wenn die Kopiengroesse UNBEKANNT ist.

    NUTZER-BEFUND 21.09.2026 (Multi-Bauplan, Runplaner Stufe "End product"):
    "es werden zwar die bpc copy runs vollstaendig aufgeteilt, doch werden
    nicht alle charaktere verwendet und somit steht 51 Tage Bauzeit."
    NACHGESTELLT (aa387, nicht hergeleitet): Flycatcher 52 Runs, 13 eigene
    Kopien a 4 Runs. Hier stand frueher

        je_bpc = max(1, int(obpc_runs.get(tid, 0) or 0) or noetig)

    - ohne getippte "Runs/BPC" wurde also die GESAMTE Run-Zahl als EINE
    Kopie angenommen. Eine Kopie heisst EIN gleichzeitiger Job, ein Job
    heisst EIN Slot, also EIN Charakter und alles hintereinander: aus
    3,97 Tagen wurden 51,63. Dabei wusste der Blaupausen-Cache die Wahrheit
    laengst - der Runs-Deckel des Runplaners kam bereits von dort (die
    Jobs liefen mit 4 Runs), nur die KOPIENZAHL wurde daneben geraten und
    ueberschrieb die echte.

    DIE REGEL DAHINTER (Sitzung 21.09.2026): eine geratene Zahl darf die
    Anzeige steuern, nie die Rechnung. Hier wird nichts mehr geraten:
      1. die kleinste eigene Kopie aus dem ESI-Cache (`esi_runs`, dieselbe
         Quelle, aus der `_bpc_runs_by_tid` schon den Runs-Deckel nimmt -
         EINE Wahrheit);
      2. nur wenn der Cache sie NICHT kennt: das Feld "Runs/BPC"
         (`user_runs`);
      3. sonst None: unbekannt heisst unbegrenzt (wie bei T1/BPO), NICHT
         "eine Riesenkopie".

    REIHENFOLGE GETAUSCHT (Nutzer 28.09.2026, Multiplan 1, Flycatcher: der
    Runplaner wollte 10 x 1 Run je Welle, im Hangar liegen 13 Kopien a 4
    Runs): "man will IMMER die gesamte Blueprint verbrauchen ... ALLE Runs
    durchziehen ... beim Endprodukt, NUR beim Endprodukt". GEMESSEN in
    seiner settings.json: `own_bpc_runs_je_ende` Flycatcher = 1, Stork = 1 -
    das Feld schlug die echte Kopiengroesse, daraus wurde "13 x 1". Kennt
    der Cache die Kopie, gilt jetzt SIE; das Feld ist dann gesperrt.
    Die Kopienzahl ist, was der Plan braucht (`ceil`), gedeckelt auf die
    Stueckzahl, die wirklich im Hangar liegt (`esi_kopien`) - mehr Jobs
    als Blaupausen kann niemand fahren.
    """
    def _i(v):
        try:
            return int(v or 0)
        except (TypeError, ValueError):
            return 0
    n = max(1, _i(noetig))
    je = _i(esi_runs)
    if je < 1:
        je = _i(user_runs)
    if je < 1:
        return None
    kop = -(-n // je)                     # ceil
    hab = _i(esi_kopien)
    if hab >= 1:
        kop = min(kop, hab)
    return {"copies": max(1, kop), "runs": je}


def bau_offen(rest_lots):
    """Was von den gebauten Stueck noch UNVERKAUFT ist, je Item und Plan
    (emm1272) -> {(type_id, plan_id): Stueck}. `rest_lots` = was
    `market.realized_trades(..., bau=bau_lots(.., mit_plan=True),
    bau_rest=...)` uebrig laesst."""
    aus = {}
    for tid, lots in (rest_lots or {}).items():
        for l in lots or []:
            try:
                key = (int(tid), str(l[3]))
                aus[key] = aus.get(key, 0) + int(l[1])
            except (TypeError, ValueError, IndexError):
                continue
    return aus


def bau_offen_mit_zeitlosen(rest_lots, eintraege):
    """`bau_offen`, dazu die Eintraege OHNE Zeitstempel mit ihrer vollen
    Menge (emm1331): `bau_lots` laesst sie weg (ohne Zeit laesst sich nicht
    sagen, ob ein Verkauf davor oder danach lag) - also laesst sich auch
    nicht sagen, dass sie verkauft sind. Sie bleiben, wie sie vor emm1331
    im Portfolio zaehlten. Rein."""
    aus = bau_offen(rest_lots)
    for e in eintraege or []:
        try:
            if float(e.get("ts") or 0.0) > 0:
                continue
            key = (int(e.get("type_id") or 0),
                   str(e.get("los") or e.get("plan_id")))
            aus[key] = aus.get(key, 0) + int(e.get("qty") or 0)
        except (TypeError, ValueError, AttributeError):
            continue
    return aus


def bau_lots(eintraege, mit_plan=False):
    """Die gespeicherten Baukosten (store.bau_kostenbasis_alle) als Lots fuer
    die Gewinn-Rechnung (emm1269) -> {type_id: [[ts, menge, kosten_je_stueck],
    ...]}, je Item nach Zeit geordnet. Eintraege ohne Menge, Kosten oder
    Zeitstempel zaehlen nicht (ohne Zeit liesse sich nicht sagen, ob ein
    Verkauf davor oder danach lag)."""
    aus = {}
    for e in eintraege or []:
        try:
            tid, qty = int(e.get("type_id") or 0), int(e.get("qty") or 0)
            cost = float(e.get("cost_unit") or 0.0)
            ts = float(e.get("ts") or 0.0)
        except (TypeError, ValueError, AttributeError):
            continue
        if tid <= 0 or qty <= 0 or cost <= 0 or ts <= 0:
            continue
        # (emm1272) `mit_plan`: die Plan-Kennung haengt hinten an - nur so
        # laesst sich nach der Gewinn-Rechnung sagen, WELCHER Plan noch
        # unverkaufte Stueck hat (`bau_offen`).
        # (emm1282) ein FRUEHERER Durchgang desselben Plans hat seinen
        # eigenen Schluessel (`los`) - sonst liefen zwei Durchgaenge beim
        # Zaehlen der unverkauften Stueck zusammen.
        aus.setdefault(tid, []).append(
            [ts, qty, cost]
            + ([str(e.get("los") or e.get("plan_id"))] if mit_plan else []))
    for _l in aus.values():
        _l.sort(key=lambda l: l[:3])
    return aus


def plan_traegt_rueckfracht(p):
    """Steckt die Fracht der ENDPRODUKTE schon in den Baukosten dieses Plans?
    Nur mit einem Satz dafuer UND eigenen Fahrten in den Kosten (emm1540) -
    EINE Stelle fuer Portfolio, Profits und Verkaufsliste (emm1582). Rein."""
    try:
        return (float((p or {}).get("transport_rate_end") or 0) > 0
                and float((p or {}).get("own_trip_cost") or 0) > 0)
    except (TypeError, ValueError):
        return False


def bau_eintraege_aus_plaenen(plaene, kosten_fn):
    """Baukosten-Eintraege VON SELBST aus den erledigten Plaenen (emm1271)
    -> Eintraege wie `store.bau_kostenbasis_alle`.

    Nutzer 05.12.2026: "kann profits die Baukosten nicht selber nachschauen
    im Bauplan? selbst wenn er 'done' oder Im Archiv liegt" und "mach was
    einfacher, benutzerfreundlich mehr automatisierung hat. lieber einmal
    nichts zaehlen als Minuszahlen zu haben die nicht stimmten".
      * `plaene` = die Plaene der Liste UND des Archivs.
      * Es zaehlt nur ein ERLEDIGTER Plan ("Done") - ab seinem Done-Zeitpunkt.
      * `kosten_fn(plan)` -> [(type_id, menge, kosten_je_stueck)] oder leer;
        sie liefert FESTE Kosten (eingefrorener Plan). Ohne Kosten zaehlt
        der Plan nicht - lieber nichts als eine Schaetzung.
      * (emm1275, Nutzer: "Archivierte nicht gefrorene Plaene zaehlen auch,
        Archiviert ist abgeschlossen") fuer einen ARCHIVIERTEN Plan ohne
        feste Kosten darf `kosten_fn` einmal geschaetzte, gemerkte Kosten
        liefern - als viertes Feld `True`; der Eintrag traegt dann
        "geschaetzt".
      * Ein Einzelplan, der zu einem Buendel gehoert (`quellen`), zaehlt
        nicht selbst: gebaut hat ihn das Buendel (sonst doppelt)."""
    plaene = [p for p in (plaene or []) if isinstance(p, dict)]
    mitglieder = {str(q) for p in plaene for q in (p.get("quellen") or [])}
    aus = []
    for p in plaene:
        pid = p.get("id")
        if pid is None:
            continue
        if not p.get("done_manual"):           # emm1271: nur erledigte Plaene
            continue
        if str(pid) in mitglieder:             # emm1271: das Buendel zaehlt
            continue
        if p.get("handel_aus"):                # emm1272: vom Nutzer abgewaehlt
            continue
        try:
            ts = float(p.get("done_ts") or p.get("archiviert_ts") or 0.0)
        except (TypeError, ValueError):
            ts = 0.0
        if ts <= 0:
            continue
        name = str(p.get("label") or p.get("item_name") or "?")
        # (emm1272) wann das Material gekauft war (Einfrieren): eine Order,
        # die AELTER ist, kann nichts aus diesem Plan verkaufen.
        try:
            start = float((p.get("frozen") or {}).get("ts") or 0.0)
        except (AttributeError, TypeError, ValueError):
            start = 0.0
        # (emm1283, Befund der Durchsicht) "DONE" VOR DEM JETZIGEN EINFRIEREN:
        # der Plan wurde nach seinem Done neu eingefroren, aber nicht wieder
        # als erledigt gemeldet. Ob das ein zweiter Bau ist, weiss hier
        # niemand - der Eintrag traegt nur die Marke; `bau_ohne_unfertige`
        # entscheidet (emm1282 zaehlte ihn sofort ab dem Einfrieren: wer
        # einen erledigten Plan nur auftaute und wieder einfror, bekam einen
        # zweiten Bau, den es nie gab).
        _vor1283 = bool(start > ts)
        # (emm1540) TRAEGT DER BAUPREIS DIE RUECKFRACHT SCHON? Nur, wenn der
        # Plan einen Satz fuer die Endprodukte hatte UND eigene Fahrten in
        # seinen Kosten stehen (`own_trip_cost`, emm1146). Dann legt das
        # Portfolio keine Fracht mehr obendrauf.
        _rueck1540 = plan_traegt_rueckfracht(p)
        for zeile in (kosten_fn(p) or []):
            try:
                tid, qty, cost = int(zeile[0]), int(zeile[1]), float(zeile[2])
            except (TypeError, ValueError, IndexError):
                continue
            if tid <= 0 or qty <= 0 or cost <= 0:
                continue
            aus.append({"type_id": tid, "plan_id": str(pid), "plan_name": name,
                        "name": "", "qty": qty, "cost_unit": cost,
                        "sell_unit": 0.0, "in_liste": False, "ts": ts,
                        "frozen": True, "auto": True, "start_ts": start,
                        "geschaetzt": bool(len(zeile) > 3 and zeile[3]),
                        "done_vor_einfrieren": _vor1283})
            if _rueck1540:               # nur dann - sonst fehlt der Schluessel
                aus[-1]["rueckfracht"] = True
    return aus


def plaene_ohne_schloss_vor_schloss(settings):
    """[{vorn_id, hinten_id, vorn, hinten, n}] - offene Plaene OHNE
    Schloss, die in der Bau-Folge VOR einem Plan MIT Schloss stehen und
    mindestens ein Material mit ihm teilen (emm1357). Rein.

    GEMESSEN am 11.12.2026 (`sim1357.py`, echte
    `_reservierungen_anwenden`): tragen beide Plaene ein Schloss, kauft
    immer der hintere die Luecke. Steht aber ein Plan ohne Schloss weiter
    VORN, sehen BEIDE den ganzen Bestand - der vordere, weil Reservierungen
    von Plaenen hinter ihm fuer ihn nicht zaehlen (Bau-Prioritaet), der
    hintere, weil der vordere nichts reserviert. Bestand 120, gebraucht
    100 + 80: gekauft 0, keine Warnung.
    Die Vorgaben schuetzen davor (neue Plaene haengen hinten an, das
    Schloss wird beim Speichern eines eingefrorenen Plans angeboten); die
    Lage entsteht nur, wenn jemand die Karten selbst so anordnet. Genau
    dann fragt MoMa nach (`_plan_reihenfolge_merken`).

    Bedarf des vorderen Plans = seine `reserve_map` (entsteht beim
    Speichern, auch ohne Schloss), Anspruch des hinteren =
    `plan_anspruch_mitlaufend`. `n` = gemeinsame Material-Arten."""
    s = settings or {}
    rang = MainWindowHelpers.plan_rang(s)
    offen = [p for p in (s.get("bau_saved_plans") or [])
             if str(p.get("id")) in rang]
    offen.sort(key=lambda p: rang[str(p.get("id"))])

    def _ids(d):
        aus = set()
        for _k, _v in (d or {}).items():
            try:
                if int(_v or 0) > 0:
                    aus.add(int(_k))
            except (TypeError, ValueError):
                continue
        return aus

    def _name(p):
        return str(p.get("label") or p.get("item_name") or "?")
    aus = []
    for _i, vorn in enumerate(offen):
        if vorn.get("reserve"):
            continue
        bedarf = _ids(vorn.get("reserve_map"))
        if not bedarf:
            continue
        for hinten in offen[_i + 1:]:
            if not hinten.get("reserve"):
                continue
            gem = bedarf & _ids(
                MainWindowHelpers.plan_anspruch_mitlaufend(hinten))
            if gem:
                aus.append({"vorn_id": vorn.get("id"),
                            "hinten_id": hinten.get("id"),
                            "vorn": _name(vorn), "hinten": _name(hinten),
                            "n": len(gem)})
    return aus


def plaene_mit_geteiltem_ende(plans, gebunden=()):
    """Kennungen der Plaene, deren Endprodukt auch ein ANDERER Plan BAUT
    (emm1342) - nur dort zaehlen dieselben ESI-Jobs fuer mehrere Balken.

    Ein Plan mit mehreren Endprodukten zaehlt mit JEDEM Ende, das er baut;
    was er nur KAUFT (`enden_gekauft`), bekommt nie einen Job. Mitglieder
    eines Buendels (`gebunden`) zaehlen nicht als eigener Plan - sonst
    teilte jedes Buendel mit seinen eigenen Mitgliedern. Rein."""
    from ..industry import BUENDEL_ID
    gebunden = set(gebunden or ())
    je = {}
    for _p in plans or []:
        if not isinstance(_p, dict) or _p.get("id") in gebunden:
            continue
        _tid = _p.get("type_id")
        if not _tid:
            continue
        _enden = set()
        if _tid == BUENDEL_ID:
            _gek = set()
            for _g in (_p.get("enden_gekauft") or []):
                try:
                    _gek.add(int(_g))
                except (TypeError, ValueError):
                    continue
            for _e in (_p.get("enden") or []):
                try:
                    _enden.add(int(_e[0]))
                except (TypeError, ValueError, IndexError):
                    continue
            _enden = _enden - _gek
        else:
            _enden = {_tid}
        for _t in _enden:
            je.setdefault(_t, []).append(_p.get("id"))
    return {_i for _ids in je.values() if len(_ids) > 1 for _i in _ids}


def plan_zaehlt_seit(p, seit_plan):
    """Ab wann zaehlen abgelieferte Jobs fuer die Karte dieses Plans?
    -> (fruehester Beginn, {Endprodukt: Beginn}) (emm1341).

    Ein gewoehnlicher Plan zaehlt ab seinem Anlegen (`seit_plan`, die
    Kennung ist ein ms-Zeitstempel). Ein ZUSAMMENGEFUEHRTER Plan traegt
    seine Quell-Plaene in `merge_von` (auch geschachtelt): je Endprodukt
    gilt der Beginn des AELTESTEN Quell-Plans, der es baute - nicht der
    frueheste ueberhaupt, sonst zaehlte ein Ende Lieferungen aus einer
    Zeit, in der sein Plan noch nicht bestand. Ein Quell-Plan, der
    juenger ist als der Plan selbst, aendert nichts. Rein."""
    try:
        seit_plan = float(seit_plan or 0.0)
    except (TypeError, ValueError):
        seit_plan = 0.0
    je = {}

    def _lauf(q):
        for _m in ((q or {}).get("merge_von") or []):
            if not isinstance(_m, dict):
                continue
            try:
                _s = float(_m.get("id") or 0) / 1000.0
            except (TypeError, ValueError):
                _s = 0.0
            if _s > 0:
                _enden = ([_e[0] for _e in (_m.get("enden") or [])
                           if isinstance(_e, (list, tuple)) and _e]
                          or [_m.get("type_id")])
                for _t in _enden:
                    try:
                        _t = int(_t)
                    except (TypeError, ValueError):
                        continue
                    if _t > 0:              # das Buendel selbst ist kein Ende
                        je[_t] = min(je.get(_t, _s), _s)
            _lauf(_m)
    _lauf(p)
    je = {_t: _s for _t, _s in je.items() if _s < seit_plan}
    return min([seit_plan] + list(je.values())), je


def gebaut_je_ende(jobs, enden, seit, stueck_je_run=None, seit_je_ende=None,
                   fremd=None, plan_id=None, seit_sonst=None, mit_id=False):
    """Was wurde von den ENDPRODUKTEN eines Plans seit `seit` abgeliefert?
    (emm1284) -> ({type_id: Stueck}, [(Zeitpunkt, type_id, Stueck)] nach
    Zeit). `jobs` = abgelieferte ESI-Jobs (Charaktere und Corp), `enden` =
    die Endprodukte, `stueck_je_run(type_id)` = Stueck je Run laut Rezept.
    EINE Zaehlung fuer den Fortschrittsbalken der Plan-Karte (seit dem
    Anlegen des Plans) und fuer "zweiter Bau fertig" (seit dem jetzigen
    Einfrieren) - nur das `seit` ist verschieden (Arbeitsregel 9). Ein Job
    ohne lesbares Lieferdatum zaehlt nicht. Rein."""
    import datetime as _dt
    je, lief = {}, []
    # (emm1345, Befund der Gegenpruefung) `seit_sonst`: der Beginn fuer
    # Enden, die NICHT in `seit_je_ende` stehen. Die Karte eines
    # zusammengefuehrten Plans gab hier den FRUEHESTEN Quell-Plan mit -
    # ein spaeter dazugenommenes Ende zaehlte damit Lieferungen aus einer
    # Zeit, in der es den Plan noch nicht gab. Jetzt: ab dem Plan selbst.
    if seit_sonst is not None:
        seit = seit_sonst
    for j in jobs or []:
        pt = j.get("product_type_id")
        if pt not in enden:
            continue
        try:
            ts = _dt.datetime.fromisoformat(
                (j.get("end_date") or "").replace("Z", "+00:00")).timestamp()
        except Exception:
            continue
        # (emm1341) `seit_je_ende` {type_id: Beginn}: ein Ende eines
        # zusammengefuehrten Plans zaehlt ab SEINEM Quell-Plan.
        if ts < (seit_je_ende or {}).get(pt, seit):
            continue
        # (emm1343, Nutzer 10.12.2026 zu "dieselben Jobs zaehlen fuer
        # beide Balken": "kann man das nicht beheben?") `fremd` =
        # {job_id: plan_id} aus der Zuordnungs-Tabelle: ein Job, der
        # nachweislich einem ANDEREN Plan gehoert (oder laut Nutzer
        # keinem), zaehlt hier nicht - DIESELBE Regel wie in
        # `plan_fortschritt_runs`. Ein Job ohne Eintrag zaehlt wie bisher
        # fuer jeden Plan, der das Endprodukt baut (dann steht "shared").
        _jid1343 = j.get("job_id")
        if fremd and _jid1343 is not None:
            try:
                _geh1343 = fremd.get(int(_jid1343))
            except (TypeError, ValueError):
                _geh1343 = None
            if _geh1343 is not None and str(_geh1343) != str(plan_id):
                continue
        try:
            pq = (stueck_je_run(pt) if stueck_je_run else 1) or 1
        except Exception:
            pq = 1
        stk = (j.get("runs") or 0) * pq
        je[int(pt)] = je.get(int(pt), 0) + stk
        lief.append((ts, int(pt), stk) + ((_jid1343,) if mit_id else ()))
    lief.sort(key=lambda z: z[:3])
    return je, lief


def gebaut_bis_done(lieferungen, soll, bis, ab=0.0, topf=None):
    """Wie viele Stueck JEDES Endprodukts sind bis "Done" wirklich gebaut?
    (emm1772, Nutzer 28.12.2026: "will der Bauplan bsp 50 Retributions bauen
    ich habe aber nur 45 gebaut und druecke auf done, dann werden 45
    Retributions in die sell list gelegt") -> {type_id: Stueck}, 0 = keines.
    `lieferungen` = [(Bauende, type_id, Stueck, job_id)] der ABGELIEFERTEN
    Jobs (`gebaut_je_ende(mit_id=True)`). Gezaehlt wird, was vor `bis` (Done)
    fertig war - ein spaeterer Job gehoert schon zum naechsten Bau - und nach
    `ab` (Done des vorigen Durchgangs). Hoechstens die Menge des Plans.
    `topf` {job_id: uebrige Stueck}: bauen zwei erledigte Plaene dasselbe,
    zaehlt jedes Stueck nur einmal - der Aufrufer fragt in der Folge der
    "Done". Rein bis auf `topf`."""
    aus = {int(k): 0 for k, v in (soll or {}).items() if int(v) > 0}
    topf = {} if topf is None else topf
    for ts, tid, stk, jid in lieferungen or []:
        if tid not in aus or not float(ab or 0.0) < ts <= float(bis or 0.0):
            continue
        da = topf.get(jid, int(stk or 0)) if jid is not None else int(stk or 0)
        n = max(0, min(int(soll[tid]) - aus[tid], da))
        aus[tid] += n
        if jid is not None:
            topf[jid] = da - n
    return aus


def plan_gebaut(p):
    """Die gezaehlten Endprodukte eines ERLEDIGTEN Plans -> {type_id: Stueck}
    (0 = keines gebaut), None = nicht gezaehlt. Gilt nur fuer das "Done", zu
    dem gezaehlt wurde (emm1772). Rein."""
    g = (p or {}).get("built_items")
    if not isinstance(g, dict) or not (p or {}).get("done_manual"):
        return None
    try:
        if (g.get("je") is None or float(g.get("ts") or 0.0)
                != float(p.get("done_ts") or 0.0)):
            return None
        return {int(k): int(v) for k, v in g["je"].items()}
    except (AttributeError, TypeError, ValueError):
        return None


def auf_gebaut_kappen(zeilen, gebaut, an=1):
    """Zeilen (type_id, ..., Menge an Stelle `an`, ...) auf die gebaute Menge
    kuerzen; ein nicht gebautes Endprodukt faellt weg. Ohne Zaehlung - oder
    wenn EVE gar keinen Job kennt - bleibt alles, wie es ist (emm1772).
    Rein."""
    if not gebaut or not any(gebaut.values()):
        return list(zeilen or [])
    aus = []
    for z in zeilen or []:
        n = min(int(z[an]), int(gebaut.get(int(z[0]), 0)))
        if n > 0:
            aus.append(tuple(z[:an]) + (n,) + tuple(z[an + 1:]))
    return aus


def zweiter_bau_fertig(lieferungen, soll):
    """WANN war alles gebaut? (emm1284) `lieferungen` = [(Zeitpunkt,
    type_id, Stueck)] seit dem jetzigen Einfrieren (`gebaut_je_ende`),
    `soll` = {type_id: Stueck} der Endprodukte. -> der Zeitpunkt der
    Lieferung, mit der JEDES Ende seine Menge erreicht hat, sonst None
    (auch wenn nur EIN Ende fehlt - lieber nichts zaehlen). Rein."""
    rest = {}
    for k, v in (soll or {}).items():
        try:
            if int(v) > 0:
                rest[int(k)] = int(v)
        except (TypeError, ValueError):
            return None
    if not rest:
        return None
    for ts, tid, stk in sorted(lieferungen or []):
        if tid in rest:
            rest[tid] -= stk
            if rest[tid] <= 0:
                del rest[tid]
            if not rest:
                return ts
    return None


def bau_runde_zeitpunkt(eintraege, gemerkt):
    """EIN DURCHGANG BEHAELT SEINEN ERSTEN DONE-ZEITPUNKT (emm1285).
    Nutzer 06.12.2026: "ich habe T1 Battlecruiser plan aus Archiv geholt
    reopen gedrueckt und wieder done". Das neue Done setzt `done_ts` auf
    JETZT - und weil die Gewinn-Rechnung nur Verkaeufe NACH dem Zeitpunkt
    eines Lots zaehlt, fielen alle bisherigen Verkaeufe dieses Plans aus
    Profits (gemessen an der Kopie: 24'712'181'394 -> 24'561'768'327 ISK,
    168 Trades weniger). Der gemerkte Durchgang (gleicher Plan, gleiches
    Einfrieren, gleiches Item) kennt den FRUEHEREN Zeitpunkt - der gilt.
    Betrifft nur erledigte Plaene mit festen Kosten; ein anderes Einfrieren
    ist ein anderer Durchgang und bleibt unberuehrt. Die Eintraege werden
    nicht veraendert (Kopie). Rein."""
    alt = {}
    for g in gemerkt or []:
        try:
            alt[(str(g["plan_id"]), float(g["runde"]), int(g["type_id"]))] = \
                float(g.get("ts") or 0.0)
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
    aus = []
    for e in eintraege or []:
        if isinstance(e, dict) and e.get("auto") and not e.get("geschaetzt"):
            try:
                k1285 = (str(e.get("plan_id")), float(e.get("start_ts") or 0.0),
                         int(e.get("type_id") or 0))
                ts1285 = float(e.get("ts") or 0.0)
            except (TypeError, ValueError):
                aus.append(e)
                continue
            a1285 = alt.get(k1285, 0.0)
            if k1285[1] > 0 and 0 < a1285 < ts1285:
                e = dict(e, ts=a1285)
        aus.append(e)
    return aus


# ---- WO LIEGT ES? (emm1290) ------------------------------------------------
# Nutzer 06.12.2026: "ich moechte im Portfolio sehen WO eine neue Column
# damit ich sehe auf welcher station meine Items liegen. Ebenso in Orders
# running out karte".
def sell_order_merken(ziel, order):
    """EINE offene Order in `ziel` = {type_id: {ort_id: [Stueck, Wert]}}
    eintragen (Wert = Preis x Restmenge, daraus der eigene Order-Preis) -
    nur SELL-Orders mit Restmenge (emm1291, Nutzer 06.12.2026: "Lass uns im
    Portfolio alle Items anzeigen auch die die im Markt sind ... Dann kann
    man naemlich die margin schon sehen"). Stueck in einer Sell-Order zaehlen
    bei EVE nicht zum Inventar; ohne diese Zahl kennt das Portfolio sie mit
    Inventar-Import gar nicht. Buy-Orders, Orders ohne Item und unlesbare
    Eintraege werden uebergangen - die Funktion wirft nie (sie laeuft in
    den Order-Schleifen beider Abrufwege). Ein fehlender Ort ist 0. Rein."""
    try:
        if order.get("is_buy_order"):
            return
        _tid = int(order.get("type_id") or 0)
        _rest = int(order.get("volume_remain") or 0)
        _ort = int(order.get("location_id") or 0)
        _preis = float(order.get("price") or 0.0)
    except (AttributeError, TypeError, ValueError):
        return
    if _tid <= 0 or _rest <= 0:
        return
    _d = ziel.setdefault(_tid, {})
    _alt = _d.get(_ort) or [0, 0.0]
    _d[_ort] = [_alt[0] + _rest, _alt[1] + _preis * _rest]


def markt_stueck(sell_menge_je_char, cid=None):
    """({type_id: Stueck}, {type_id: [(ort_id, Stueck)]}, {ort_id: [char_id]},
    {type_id: eigener Order-Preis}) der Stueck in offenen Sell-Orders
    (emm1291). `sell_menge_je_char` = {char_id: {type_id: {ort_id: [Stueck,
    Wert]}}} (aus `sell_order_merken`; eine blosse Stueckzahl statt des
    Paares gilt als "Preis unbekannt"); `cid` = nur dieser Charakter, None =
    alle. Der Ort mit den meisten Stueck zuerst (wie `bestand_orte_je_item`).
    Der Order-Preis ist der mit den Stueck gewichtete Schnitt ueber die
    Orders MIT Preis - ohne Preis steht das Item dort nicht. Rein."""
    mengen, orte, chars, wert = {}, {}, {}, {}
    for _c, _teil in (sell_menge_je_char or {}).items():
        if cid is not None and str(_c) != str(cid):
            continue
        for _tid, _je_ort in (_teil or {}).items():
            for _ort, _v in (_je_ort or {}).items():
                if isinstance(_v, (list, tuple)):
                    _q, _w = (_v[0] or 0), float(_v[1] or 0.0)
                else:
                    _q, _w = (_v or 0), 0.0
                if _q <= 0:
                    continue
                mengen[_tid] = mengen.get(_tid, 0) + _q
                _d = orte.setdefault(_tid, {})
                _d[_ort] = _d.get(_ort, 0) + _q
                if _c not in chars.setdefault(_ort, []):
                    chars[_ort].append(_c)
                if _w > 0:
                    _pw = wert.setdefault(_tid, [0.0, 0])
                    _pw[0] += _w
                    _pw[1] += _q
    return (mengen,
            {_tid: sorted(_d.items(), key=lambda _kv: (-_kv[1], _kv[0]))
             for _tid, _d in orte.items()},
            chars,
            {_tid: _pw[0] / _pw[1] for _tid, _pw in wert.items() if _pw[1] > 0})


def markt_marge(order_preis, einkauf, steuer, broker, fracht=0.0):
    """Marge in % EINER EIGENEN SELL-ORDER (emm1291): was bleibt, wenn sie
    zu IHREM Preis verkauft - nach Sales Tax und Broker Fee (Anteile 0..1),
    gegen Einkauf plus Fracht je Stueck. Dieselbe Formel wie die Marge der
    Portfolio-Zeile, nur mit dem eigenen Order-Preis statt des Hub-Preises:
    eine Order in 4-HWWF gegen den Jita-Preis zu messen, zeigte ein Minus,
    das es nicht gibt (gemessen 06.12.2026: 265 von 348 Marktzeilen im Minus
    gegen den Scan-Preis, 27 gegen den eigenen). None ohne Order-Preis oder
    ohne Einkaufspreis. Rein."""
    try:
        _p = float(order_preis or 0.0)
        _e = float(einkauf or 0.0)
        _b = _e + float(fracht or 0.0)
        ant = 1.0 - float(steuer or 0.0) - float(broker or 0.0)
    except (TypeError, ValueError):
        return None
    if _p <= 0 or _e <= 0 or _b <= 0:
        return None
    return (_p * ant - _b) / _b * 100.0


def order_preis_vorschlag(einkauf, steuer, broker, fracht=0.0, ziel_pct=0.0,
                          relist=None):
    """Zwei Preise fuer eine EIGENE SELL-ORDER, die im Minus steht (emm1294,
    Nutzer 06.12.2026: "eine einfache loesung um die mal eben zu modifizieren
    auf unseren angegebenen gewinn margin oder break even"):
    -> (Preis fuer die Ziel-Marge, Break-even-Preis).

    Die Umkehrung von `markt_marge` - dieselbe Basis (Einkauf plus Fracht je
    Stueck) und dieselben Gebuehren (Sales Tax + Broker Fee als Anteile):
    zu diesem Preis zeigt die Portfolio-Zeile danach mindestens `ziel_pct`
    bzw. mindestens 0 %. Gerechnet wird mit `min_gewinn_preis` (EINE Formel,
    die des Knopfs "Min profit" im Order update), also AUFgerundet auf einen
    gueltigen EVE-Preis - nie knapp darunter. Die Gebuehr fuer das AENDERN
    der Order (Relist) steckt seit emm1347 IM Preis, wenn `relist`
    mitkommt (alter Preis, Stueck, Broker Fee in Prozent, Advanced Broker
    Relations); ohne `relist` wie bisher ohne sie.
    (None, None) ohne Einkaufspreis. Rein."""
    try:
        _e = float(einkauf or 0.0)
        _basis = _e + float(fracht or 0.0)
        _g = float(steuer or 0.0) + float(broker or 0.0)
        _z = max(0.0, float(ziel_pct or 0.0))
    except (TypeError, ValueError):
        return None, None
    if _e <= 0 or _basis <= 0:
        return None, None

    def _preis1347(_zz):
        # (emm1347, Nutzer 10.12.2026, Durchsicht "nur gewarnt statt
        # gerechnet": "ich finde alles gut sollten wir fixen") DIE
        # RELIST-GEBUEHR STECKT IM PREIS. `relist` = (alter Preis, Stueck
        # der Order, Broker Fee in PROZENT, Advanced Broker Relations).
        # Vorher nannte die Meldung die Gebuehr nur ("it is not included
        # in this price") - wer den Preis einsetzte, lag um genau sie
        # unter seiner Ziel-Marge. Die Gebuehr haengt selbst vom neuen
        # Preis ab (`config.relist_gebuehr`), also wird nachgezogen, bis
        # der Preis steht; er steigt dabei nur und nur um wenige Ticks.
        _p = MainWindowHelpers.min_gewinn_preis(_basis, _g, _zz)
        if not relist or not _p:
            return _p
        try:
            _alt = float(relist[0] or 0.0)
            _stk = int(relist[1] or 0)
            _bpct = float(relist[2] or 0.0)
            _adv = int(relist[3] or 0)
        except (TypeError, ValueError, IndexError):
            return _p
        if _stk <= 0:
            return _p
        from .. import config as _cfg1347
        for _i1347 in range(20):
            _f = _cfg1347.relist_gebuehr(_alt * _stk, _p * _stk,
                                         _bpct, _adv) / _stk
            _p2 = MainWindowHelpers.min_gewinn_preis(_basis + _f, _g, _zz)
            if not _p2 or _p2 <= _p:
                break
            _p = _p2
        return _p
    return _preis1347(_z), _preis1347(0.0)


def bestand_mit_markt(hangar, markt):
    """Die Zeilen der Portfolio-TABELLE: Hangar-Bestand plus die Stueck in
    eigenen Sell-Orders (emm1291). `hangar` und `markt` sind Listen von
    `market.Holding` (beide mit DEMSELBEN Einkaufspreis je Item - der haengt
    an den Transaktionen, nicht an der Menge). -> (Zeilen, {type_id:
    (im Hangar, in Sell-Orders)}). Ein Item an beiden Stellen bekommt EINE
    Zeile mit der Summe; ein Item nur am Markt haengt hinten an. Die
    Hangar-Zeilen selbst bleiben unveraendert - aus ihnen rechnet das
    Portfolio weiter seine Kennzahlen (Sell-Orders stehen dort schon unter
    "In sell orders", sonst zaehlte derselbe Wert doppelt). Rein."""
    import dataclasses as _dc
    _m = {}
    for _h in (markt or []):
        if int(_h.quantity or 0) > 0:
            _m[int(_h.type_id)] = _h
    zeilen, teile = [], {}
    for _h in (hangar or []):
        _tid = int(_h.type_id)
        _qh = int(_h.quantity or 0)
        _mh = _m.get(_tid)
        _qm = int(_mh.quantity or 0) if _mh is not None else 0
        if _qm > 0:
            ges = _qh + _qm
            _h = _dc.replace(
                _h, quantity=ges,
                profit_total=(float(_h.profit_total or 0.0) / _qh * ges)
                if _qh else float(_mh.profit_total or 0.0))
        teile[_tid] = (_qh, _qm)
        zeilen.append(_h)
    for _h in (markt or []):
        _tid = int(_h.type_id)
        if _tid in teile or _tid not in _m:
            continue
        teile[_tid] = (0, int(_h.quantity or 0))
        zeilen.append(_h)
    return zeilen, teile


def einkauf_je_ort(preis_mix, bestand_orte, lose_orte, gekauft, gebaut=None):
    """EIN KAUF GEHOERT ZU DEM ORT, AN DEM GEKAUFT WURDE (emm1426).

    Nutzer 13.12.2026 (Portfolio, zwei Zeilen Retribution - 75 im Markt in
    4-HWWF, 1 im Hangar in RD-G2R - beide "75 built + 1 bought", beide mit
    Hammer und demselben Preis): "aber es stimmt nicht ... einmal build
    einmal bought" - "wir machen die gute Loesung". GEMESSEN: das eine
    Stueck wurde in RD-G2R zu 24'010'000 gekauft, die 75 sind gebaut; der
    gemeinsame Schnitt 17'672'220 zeigte fuer das gekaufte Stueck 20,4 %
    und "SELL", obwohl der Markt dort bei 22'360'000 lag.

    `preis_mix` = der heutige gemeinsame Einkaufspreis des Items (gekauft
    und gebaut gemischt); `bestand_orte` {ort: Stueck} = wo es liegt (Hangar
    UND eigene Sell-Orders); `lose_orte` {ort: [Stueck, Wert]} = die noch
    liegenden eigenen Kauf-Lose nach dem Ort des Kaufs
    (`market.aggregate_holdings(lose_orte=)`); `gekauft` / `gebaut` = die
    Stueckzahlen der Mischung.

    REGEL: liegt an einem Ort Bestand UND wurde dort gekauft, gehoeren
    diese Stueck (hoechstens so viele, wie dort liegen und wie gekauft
    sind) zu diesem Ort - mit IHREM Kaufpreis. Der Rest traegt, was vom
    Gesamtwert uebrig bleibt.
    DIE SUMME BLEIBT GLEICH: Σ(Preis x Stueck) ueber alle Orte ist exakt
    `preis_mix` x Gesamtmenge - nur die Verteilung auf die Zeilen aendert
    sich, der Gewinn im Ganzen nicht.
    -> None, wenn es nichts zuzuordnen gibt (kein Kauf an einem Ort mit
       Bestand - z. B. in Jita gekauft und weggebracht: dann bleibt der
       gemeinsame Schnitt) oder wenn die Zahlen nicht aufgehen (Bestand je
       Ort ≠ gekauft + gebaut; der Rest wuerde ≤ 0) - im Zweifel nichts
       anfassen (Regel 3).
       Sonst {"orte": {ort: {"preis", "n_buy", "menge"}}, "rest_preis",
       "rest_buy", "n_built", "zugeordnet"}. Rein."""
    try:
        preis = float(preis_mix or 0.0)
        k_rest = int(gekauft or 0)
    except (TypeError, ValueError):
        return None
    bestand = {}
    for _o, _q in (bestand_orte or {}).items():
        try:
            if _o is not None and int(_q or 0) > 0:
                bestand[int(_o)] = bestand.get(int(_o), 0) + int(_q)
        except (TypeError, ValueError):
            continue
    gesamt = sum(bestand.values())
    if preis <= 0 or gesamt <= 0 or k_rest <= 0:
        return None
    if gebaut is not None:
        try:
            if int(gekauft) + int(gebaut) != gesamt:
                return None
        except (TypeError, ValueError):
            return None
    zug = {}
    for _o in sorted((_x for _x in (lose_orte or {}) if _x is not None),
                     key=lambda _x: int(_x)):
        try:
            _lq, _lw = (lose_orte[_o] or (0, 0.0))[:2]
            _lq, _lw, _oi = int(_lq or 0), float(_lw or 0.0), int(_o)
        except (TypeError, ValueError):
            continue
        if _lq <= 0 or _lw <= 0:
            continue
        # liegt an diesem Ort nichts, ist die Menge 0 - dann nichts zuordnen
        _m = min(bestand.get(_oi, 0), _lq, k_rest)
        if _m <= 0:
            continue
        zug[_oi] = (_m, _m * (_lw / _lq))
        k_rest -= _m
    if not zug:
        return None
    _stk = sum(_m for _m, _w in zug.values())
    _wert = sum(_w for _m, _w in zug.values())
    _rest = gesamt - _stk
    rest_preis = None
    if _rest > 0:
        rest_preis = (preis * gesamt - _wert) / _rest
        if rest_preis <= 0:
            return None
    orte = {}
    for _o, _q in bestand.items():
        _m, _w = zug.get(_o, (0, 0.0))
        if _m <= 0:
            orte[_o] = {"preis": rest_preis, "n_buy": 0, "menge": _q}
        else:
            orte[_o] = {"preis": (_w + (_q - _m) * (rest_preis or 0.0)) / _q,
                        "n_buy": _m, "menge": _q}
    return {"orte": orte, "rest_preis": rest_preis, "rest_buy": k_rest,
            "n_built": gebaut, "zugeordnet": _stk}


def bestand_orte_je_item(ort_by_char, cid=None):
    """{type_id: [(ort_id, Menge), ...]} - an welchen Orten liegt jedes Item,
    der Ort mit den meisten Stueck zuerst (bei Gleichstand die kleinere
    Ort-Nummer). `ort_by_char` = {char_id: {ort_id: {type_id: Menge}}}
    (`_assets_ort_by_char`); `cid` = nur dieser Charakter, None = alle.
    Rein."""
    summe = {}
    for _c, _orte in (ort_by_char or {}).items():
        if cid is not None and str(_c) != str(cid):
            continue
        for _ort, _teil in (_orte or {}).items():
            for _tid, _q in (_teil or {}).items():
                if (_q or 0) <= 0:
                    continue
                _d = summe.setdefault(_tid, {})
                _d[_ort] = _d.get(_ort, 0) + _q
    return {_tid: sorted(_d.items(), key=lambda _kv: (-_kv[1], _kv[0]))
            for _tid, _d in summe.items()}


def ort_system(name):
    """Der kurze Name eines Ortes: das SYSTEM. NPC-Stationen heissen
    "<System> <Planet> [- Moon n] - <Firma>" ("Jita IV - Moon 4 - Caldari
    Navy Assembly Plant" -> "Jita"), Strukturen "<System> - <Name>"
    ("KQK1-2 - Workshop" -> "KQK1-2"). Ohne " - " bleibt der Name. Rein."""
    s = str(name or "").strip()
    if not s:
        return ""
    kopf = s.split(" - ")[0].strip()
    teile = kopf.split(" ")
    if len(teile) > 1 and teile[-1] and all(_z in "IVX" for _z in teile[-1]):
        kopf = " ".join(teile[:-1])
    return kopf or s


def ort_anzeige(orte, namen, markt=None, markt_text=""):
    """Text und Tooltip-Zeilen fuer die Spalte "Location" (emm1290).
    `orte` = [(ort_id, Menge)] aus `bestand_orte_je_item`, `namen` =
    {ort_id: Name}. Gezeigt wird der Ort mit den meisten Stueck - eine
    NPC-Station kurz als System, eine Struktur mit vollem Namen (zwei
    Strukturen im selben System waeren sonst nicht zu unterscheiden); liegt
    es an weiteren Orten, haengt " +n" an. Ein noch unbekannter Name steht
    als "..." da. -> (Text, [Zeile je Ort "Name: Menge"]).
    (emm1291) `markt` = [(ort_id, Menge)] der Stueck in eigenen Sell-Orders:
    sie stehen im Tooltip hinter den Hangar-Orten mit dem Zusatz
    "(`markt_text`)"; liegt nichts im Hangar, nennt der Text den Ort der
    Order. Rein."""
    orte = list(orte or [])
    markt = list(markt or [])
    if not orte and not markt:
        return "", []
    erster = (orte or markt)[0][0]
    name = (namen or {}).get(erster)
    try:
        npc = 0 < int(erster) < 2 ** 31
    except (TypeError, ValueError):
        npc = False
    haupt = (ort_system(name) if npc else str(name)) if name else "\u2026"
    _n_orte = len({_o for _o, _q in orte} | {_o for _o, _q in markt})
    text = haupt + (" +%d" % (_n_orte - 1) if _n_orte > 1 else "")
    zeilen = ["%s: %s" % ((namen or {}).get(_o) or "#%s" % _o,
                          f"{int(_q):,}".replace(",", "'"))
              for _o, _q in orte]
    _zusatz = (" (%s)" % markt_text) if markt_text else ""
    zeilen += ["%s: %s%s" % ((namen or {}).get(_o) or "#%s" % _o,
                             f"{int(_q):,}".replace(",", "'"), _zusatz)
               for _o, _q in markt]
    return text, zeilen


# ---------------------------------------------------------------------------
# WORAUS DIE BAUZEIT BESTEHT (emm1375). Nutzer 11./12.12.2026: "die buildtime
# sprang von 26 tage auf 43 tage, warum ?" - GEMESSEN an seinem Planer-
# Protokoll: die Komponenten-Stufe (22,8 d) war so lang wie ihr laengster
# Einzeljob (372'186 Runs auf einem Charakter). Auf den Vorschlag, das an der
# Karte "Build time" zu zeigen: "buildtime finde ich gut" -> "ja".
# NUR ANZEIGE: gelesen wird das Ergebnis von `industry.schedule_build`
# (`assignments`, `stage_times`), gerechnet wird hier nichts neu.
# ---------------------------------------------------------------------------
BAUZEIT_STUFEN = ("fuel", "unrefined", "reaction_1", "reaction_2",
                  "component", "end")


def bauzeit_engpass(assignments, stage_times):
    """-> {"stufen": [{"stage", "dauer", "anteil", "job": {"name", "tid",
    "runs", "jobs", "char", "dauer"} | None}], "gesamt", "laengste"}.
    Stufen in Bau-Reihenfolge, nur die mit Dauer oder Jobs; "job" ist die
    Zuteilung mit der laengsten Zeit dieser Stufe (bei Gleichstand mehr
    Runs, dann der Name); "laengste" = die Stufe mit der groessten Dauer.
    Rein."""
    stufen, gesamt = [], 0.0
    for st in BAUZEIT_STUFEN:
        try:
            dauer = max(0.0, float((stage_times or {}).get(st) or 0))
        except (TypeError, ValueError):
            dauer = 0.0
        jobs = [a for a in (assignments or []) if a.get("stage") == st]
        if dauer <= 0 and not jobs:
            continue
        bester = None
        for a in jobs:
            try:
                rang = (float(a.get("seconds") or 0), int(a.get("runs") or 0),
                        str(a.get("name") or ""))
            except (TypeError, ValueError):
                continue
            if bester is None or rang > bester[0]:
                bester = (rang, a)
        job = None
        if bester is not None:
            a = bester[1]
            job = {"name": str(a.get("name") or ""), "tid": a.get("tid"),
                   "runs": bester[0][1], "jobs": int(a.get("jobs") or 0),
                   "char": str(a.get("char_name") or ""),
                   "dauer": bester[0][0]}
        stufen.append({"stage": st, "dauer": dauer, "anteil": 0.0, "job": job})
        gesamt += dauer
    laengste = None
    if gesamt > 0:
        for s in stufen:
            s["anteil"] = s["dauer"] / gesamt
        laengste = max(stufen, key=lambda s: s["dauer"])["stage"]
    return {"stufen": stufen, "gesamt": gesamt, "laengste": laengste}


# ---------------------------------------------------------------------------
# PORTFOLIO: EINE ZEILE JE ORT UND ART (emm1373). Nutzer 12.12.2026 am Bild
# ("Retribution 76 ... on market ... RD-G2R", im Spiel 1 Stueck im Hangar in
# RD-G2R, die 75 stehen in einer Sell-Order in 4-HWWF): "du musst schon
# unterscheiden zischen im markt und auf der statin liegen" und "wenn es an
# zwei verschiedenen Orten liegt, dann soll es auch 2 verschiedene spalten
# geben. heisst wenn RD- im dropdown gewaehlt ist, soll nur die spalte
# gezeigt werden was in RD- ist, also 1ne Retribution" (gemeint: Zeilen).
# Bis emm1372 trug ein Item EINE Zeile mit der Summe aus Hangar und
# Sell-Orders ueber alle Orte (emm1291) - diese Zusage ist hiermit ersetzt.
# Die RECHNUNG je Item (Einkauf, Marge, Gebuehren) bleibt dieselbe; geaendert
# ist nur, auf wie viele Zeilen sie sich verteilt.
# ---------------------------------------------------------------------------
def markt_preise_je_ort(sell_menge_je_char, cid=None):
    """{type_id: {ort_id: eigener Order-Preis}} - der mit den Stueck
    gewichtete Schnitt der eigenen offenen Sell-Orders AN DIESEM ORT
    (`sell_menge_je_char` wie bei `markt_stueck`). Ohne Preis fehlt der Ort.
    Rein."""
    summe = {}
    for _c, _teil in (sell_menge_je_char or {}).items():
        if cid is not None and str(_c) != str(cid):
            continue
        for _tid, _je_ort in (_teil or {}).items():
            for _ort, _v in (_je_ort or {}).items():
                if not isinstance(_v, (list, tuple)):
                    continue
                _q, _w = (_v[0] or 0), float(_v[1] or 0.0)
                if _q <= 0 or _w <= 0:
                    continue
                _pw = summe.setdefault(_tid, {}).setdefault(_ort, [0.0, 0])
                _pw[0] += _w
                _pw[1] += _q
    return {_tid: {_ort: _pw[0] / _pw[1] for _ort, _pw in _d.items()}
            for _tid, _d in summe.items()}


def portfolio_zeilen(zeilen, teile, hangar_orte, markt_orte, preis_je_ort,
                     preis_je_item, nur_ort=None):
    """Die ANZEIGE-Zeilen der Portfolio-Tabelle.

    `zeilen`, `teile` aus `bestand_mit_markt`; `hangar_orte` {type_id:
    [(ort_id, Stueck)]} oder None (kein Inventar-Import: MoMa weiss nicht, wo
    etwas liegt - dann bleibt es bei EINER Zeile je Item, Art "all");
    `markt_orte` {type_id: [(ort_id, Stueck)]}; `preis_je_ort` aus
    `markt_preise_je_ort`; `preis_je_item` {type_id: Order-Preis} als
    Rueckfall; `nur_ort` = nur Zeilen an diesem Ort (Schalter "Only at
    hub"), None = alle.

    -> [{"h": Holding mit der Menge DIESER Zeile, "qh", "qm" (im Hangar / in
        Sell-Orders, eine von beiden ist 0), "hangar_orte", "markt_orte"
        (hoechstens ein Ort), "preis" (Order-Preis oder None), "ort",
        "art": "hangar" | "market" | "all", "qh_item", "qm_item"}].
    Hangar-Zeilen eines Items vor seinen Markt-Zeilen, der Ort mit den
    meisten Stueck zuerst. Was das Inventar keinem Ort zuordnet, bekommt
    eine Zeile ohne Ort - es verschwindet nicht. Rein."""
    import dataclasses as _dc
    aus = []
    for h in (zeilen or []):
        tid = int(h.type_id)
        ges = int(h.quantity or 0)
        qh_i, qm_i = (teile or {}).get(tid, (ges, 0))
        qh_i, qm_i = int(qh_i or 0), int(qm_i or 0)

        def _teil(menge, _h=h, _ges=ges):
            if menge == _ges:
                return _h
            return _dc.replace(
                _h, quantity=menge,
                profit_total=(float(_h.profit_total or 0.0) / _ges * menge)
                if _ges else 0.0)

        if hangar_orte is None:
            aus.append({"h": h, "qh": qh_i, "qm": qm_i, "hangar_orte": [],
                        "markt_orte": list((markt_orte or {}).get(tid) or []),
                        "preis": (preis_je_item or {}).get(tid), "ort": None,
                        "art": "all", "qh_item": qh_i, "qm_item": qm_i})
            continue
        rest = qh_i
        for ort, menge in (hangar_orte.get(tid) or []):
            menge = min(int(menge or 0), rest)
            if menge <= 0:
                continue
            rest -= menge
            aus.append({"h": _teil(menge), "qh": menge, "qm": 0,
                        "hangar_orte": [(ort, menge)], "markt_orte": [],
                        "preis": None, "ort": ort, "art": "hangar",
                        "qh_item": qh_i, "qm_item": qm_i})
        if rest > 0:
            aus.append({"h": _teil(rest), "qh": rest, "qm": 0,
                        "hangar_orte": [], "markt_orte": [], "preis": None,
                        "ort": None, "art": "hangar",
                        "qh_item": qh_i, "qm_item": qm_i})
        rest = qm_i
        for ort, menge in ((markt_orte or {}).get(tid) or []):
            menge = min(int(menge or 0), rest)
            if menge <= 0:
                continue
            rest -= menge
            preis = ((preis_je_ort or {}).get(tid) or {}).get(ort)
            if not preis:
                preis = (preis_je_item or {}).get(tid)
            aus.append({"h": _teil(menge), "qh": 0, "qm": menge,
                        "hangar_orte": [], "markt_orte": [(ort, menge)],
                        "preis": preis, "ort": ort, "art": "market",
                        "qh_item": qh_i, "qm_item": qm_i})
        if rest > 0:
            aus.append({"h": _teil(rest), "qh": 0, "qm": rest,
                        "hangar_orte": [], "markt_orte": [],
                        "preis": (preis_je_item or {}).get(tid), "ort": None,
                        "art": "market", "qh_item": qh_i, "qm_item": qm_i})
    if nur_ort is not None:
        def _hier(z):
            try:
                return z["ort"] is not None and int(z["ort"]) == int(nur_ort)
            except (TypeError, ValueError):
                return False
        # Ohne Inventar ("all") gibt es keine Orte - dann filtert nichts.
        aus = [z for z in aus if z["art"] == "all" or _hier(z)]
    return aus


def portfolio_zeile_teilen(zl, n_kauf, ek, bau, ziel, h_mix=None):
    """EINE GEMISCHTE PORTFOLIO-ZEILE IN ZWEI (emm1478) -> [gekauft, gebaut].

    Nutzer 18.12.2026 (Auswahl "Only trade items", darin "93 built + 2
    bought" mit Hammer): "warum kommen da dennoch Builded Items? kann man die
    nicht separieren". Dieselbe Richtung wie emm1426 ("einmal build einmal
    bought"), jetzt auch, wenn beides am SELBEN Ort liegt.
    `n_kauf` Stueck zum Einkaufspreis `ek`, der Rest zu den Baukosten `bau`.
    Jede Haelfte ist neu bewertet (`market.holding_mit_einkauf`) und traegt
    "teil" ("bought" / "built"), die ungeteilte Zeile als "h_mix" (fuer
    alles, was die ORDER als Ganzes betrifft) und ihre Order-Menge als
    "qm_ganz". Die Summe Preis x Stueck bleibt, was sie war.
    Nicht geteilt ([zl] zurueck): Mengen passen nicht, ein Preis fehlt, oder
    die Zeile fuehrt Hangar UND Markt zusammen (ohne Inventar-Import). Rein."""
    import dataclasses as _dc
    from .. import market as _mk
    h = zl["h"]
    try:
        ges, n_kauf = int(h.quantity or 0), int(n_kauf or 0)
        ek, bau = float(ek or 0.0), float(bau or 0.0)
    except (TypeError, ValueError):
        return [zl]
    if (not 0 < n_kauf < ges or ek <= 0 or bau <= 0
            or (zl.get("qh", 0) > 0 and zl.get("qm", 0) > 0)):
        return [zl]
    aus = []
    for art, menge, preis in (("bought", n_kauf, ek),
                              ("built", ges - n_kauf, bau)):
        z = dict(zl, h=_mk.holding_mit_einkauf(
            _dc.replace(h, quantity=menge), preis, ziel),
            teil=art, h_mix=h_mix if h_mix is not None else h,
            qm_ganz=int(zl.get("qm", 0) or 0))
        if zl.get("qm", 0) > 0:
            z["qm"] = menge
            z["markt_orte"] = [(_o, menge) for _o, _q in
                               (zl.get("markt_orte") or [])[:1]]
        else:
            z["qh"] = menge
            z["hangar_orte"] = [(_o, menge) for _o, _q in
                                (zl.get("hangar_orte") or [])[:1]]
        aus.append(z)
    return aus


def bau_material_zuordnen(plaene, bestand, kaeufe, hubs=(), gebaut=(),
                          wahl=None, handel=None):
    """WAS IM HANGAR IST BAU-MATERIAL, WAS IST HANDELSWARE? (emm1899)
    -> {char_id: {ort_id: {type_id: [(Plan-id, Stueck), ...]}}}

    NUTZER 31.12.2026: "ab wann erkennt moma automatisch dass diese Items zum
    Bauen sind und nicht zum traden ?" - "wir muessen sicherstellen das das
    tracking richtig funktioniert bis zum ende hin wo sie dann verbaut werden".

    ES GIBT KEIN ETIKETT. Bei jedem Aufruf wird neu gerechnet, aus dem, was
    die Bauplaene JETZT noch brauchen - ein gemerktes Etikett muesste den
    Transport, jeden Job, jeden Verkauf und jedes Umplanen mitmachen und waere
    irgendwann falsch. Ist das Material verbaut oder der Plan fertig, gehoert
    ihm von selbst nichts mehr.

    `plaene` = [{"id", "orte" ("all" oder Liste: wo der Plan Bestand zaehlt),
    "missing" {tid: Stueck} (seine Einkaufsliste), "anspruch" {tid: Stueck} (was
    er noch verbaut), "enden" (seine Endprodukte), "ab" (ISO: seit wann es ihn
    gibt), "fresh" (die Liste kennt den heutigen Hangar)}] der Reihe nach.
    `kaeufe` = [(tid, char_id, ort_id, ISO-Zeit, Stueck)]. Je Material:
      1. WO DER PLAN ZAEHLT: bis zu seinem Anspruch samt SEINEM Material-
         Puffer ("puffer" in Prozent) - sonst wuerde die mitgekaufte Reserve
         bei der Ankunft an der Baustruktur auf einmal zur Handelsware.
      2. WO ER NICHT ZAEHLT (gekauft in Jita, gebaut anderswo): hoechstens,
         was ihm fehlt UND was seit dem Plan gekauft wurde - Handelsware,
         die schon vorher da lag, bleibt Handelsware. Verkaeufe zaehlen
         nicht dagegen: verkauft er eine alte Order leer, liegt das Gekaufte
         trotzdem noch da; ist es selbst verkauft, ist die Stelle leer.
         Zuerst dort, wo gekauft wurde; dann am selben Ort bei einem anderen
         Charakter (an den Fahrer uebergeben); dann anderswo bei demselben
         und bei den anderen, aber nicht an einem anderen Handels-Hub
         (`hubs`).
    Ein Stueck gehoert nur EINEM Plan. `gebaut` = was der Nutzer als
    Endprodukt baut: bei 1. nie Material (es steht dort als "Built"); fuer
    einen Plan GEKAUFT kann es trotzdem sein (T1-Rumpf fuer ein T2-Schiff).
    `wahl` = seine Rechtsklicks {tid: {"art":
    "trade" | "build", "plaene": [ids]}}; "build" braucht keinen Kauf.
    `kaeufe` enthaelt nicht, was fuer den HANDEL gekauft wurde (emm1900,
    Nutzer 31.12.2026: "was passiert wenn ich selbes material ueber daytrade
    oder swingtrade einkaufe ?"). `handel` = {(tid, char_id, ort_id): Stueck},
    die davon noch da sein muessten: liegt am Kaufort GENAU so viel, ist das
    die Handelsware, und das Material des Plans ist unterwegs.
    GRENZE: liegt dort eine andere Menge (ein Teil der Handelsware ist
    ebenfalls weg), gilt der Rest bis zur Fehlmenge als Material. Rein."""
    frei = {}               # tid -> {(cid, ort): Stueck}
    for c, orte in (bestand or {}).items():
        for o, teil in (orte or {}).items():
            for t, q in (teil or {}).items():
                if (q or 0) > 0:
                    frei.setdefault(int(t), {})[(int(c), int(o))] = int(q)
    ware = {(int(t), (int(c), int(o))) for (t, c, o), q in (handel or {}).items()
            if q > 0 and frei.get(int(t), {}).get((int(c), int(o))) == int(q)}
    gebaut = {int(t) for t in gebaut or ()}
    hubs = {int(o) for o in hubs or ()}
    je_tid = {}             # tid -> [(Zeit, cid, ort, Stueck)]
    for t, c, o, wann, q in kaeufe or ():
        je_tid.setdefault(int(t), []).append(
            (str(wann or ""), int(c or 0), int(o or 0), int(q or 0)))
    aus, vergeben = {}, {}  # vergeben: (tid, cid, ort) des KAUFS -> Stueck

    def _nehmen(t, stelle, menge, pid):
        n = min(int(menge), frei[t].get(stelle, 0))
        if n <= 0:
            return 0
        frei[t][stelle] -= n
        aus.setdefault(stelle[0], {}).setdefault(stelle[1], {}).setdefault(
            t, []).append((pid, n))
        return n

    for p in plaene or ():
        pid, orte = p.get("id"), p.get("orte")
        fehlt, anspruch = p.get("missing") or {}, p.get("anspruch") or {}
        eigen = {int(x) for x in p.get("enden") or ()}
        zaehlt = (lambda o: True) if orte == "all" else (
            lambda o, _o=frozenset(int(x) for x in orte or ()): o in _o)
        for t in sorted({int(x) for x in fehlt} | {int(x) for x in anspruch}):
            if t in eigen or t not in frei:
                continue
            w = (wahl or {}).get(str(t)) or {}
            w = w.get("art") if str(pid) in {
                str(x) for x in w.get("plaene") or ()} else None
            if w == "trade":
                continue
            stellen = sorted(frei[t], key=lambda s: (-frei[t][s], s))
            rest = int(anspruch.get(t) or 0)
            luft = max(0, puffer_menge(rest, p.get("puffer") or 0) - rest
                       ) if rest > 0 else 0
            for s in stellen:
                if rest + luft > 0 and t not in gebaut and zaehlt(s[1]):
                    rest -= _nehmen(t, s, rest + luft, pid)
            fehl = int(fehlt.get(t) or 0)
            if fehl <= 0 or orte == "all" or (
                    rest <= 0 and not p.get("fresh")):
                continue
            stellen = [s for s in stellen if not zaehlt(s[1])]
            if w == "build":
                for s in stellen:
                    fehl -= _nehmen(t, s, fehl, pid)
                continue
            kauf = {}
            for wann, c, o, q in je_tid.get(t, ()):
                if wann >= str(p.get("ab") or ""):
                    kauf[(c, o)] = kauf.get((c, o), 0) + q
            kauf = {s: q - vergeben.get((t,) + s, 0) for s, q in kauf.items()}
            kauf = {s: q for s, q in kauf.items() if q > 0}
            passt = (lambda s, k: s == k,
                     lambda s, k: s[1] == k[1],
                     lambda s, k: s[1] not in hubs and s[0] == k[0],
                     lambda s, k: s[1] not in hubs)
            for passend in passt:
                for k in sorted(kauf, key=lambda s: (-kauf[s], s)):
                    for s in stellen:
                        if not passend(s, k) or (t, s) in ware:
                            continue
                        n = _nehmen(t, s, min(fehl, kauf[k]), pid)
                        fehl -= n
                        kauf[k] -= n
                        vergeben[(t,) + k] = vergeben.get((t,) + k, 0) + n
    return aus


def bau_material_sicht(zuordnung, cid=None):
    """{ort_id: {type_id: [(Plan-id, Stueck), ...]}} aus
    `bau_material_zuordnen` fuer EINEN Charakter, None = alle. Rein."""
    aus = {}
    for c, orte in (zuordnung or {}).items():
        if cid is not None and str(c) != str(cid):
            continue
        for o, teil in orte.items():
            for t, liste in teil.items():
                je = aus.setdefault(o, {}).setdefault(t, {})
                for pid, n in liste:
                    je[pid] = je.get(pid, 0) + n
    return {o: {t: list(je.items()) for t, je in teil.items()}
            for o, teil in aus.items()}


def portfolio_bau_abteilen(zeilen, sicht, namen):
    """Die Hangar-Zeilen des Portfolios in BAU-MATERIAL und den Rest teilen
    (emm1899). `sicht` aus `bau_material_sicht`, `namen` = {Plan-id: Name}.
    Die Bau-Zeile traegt "bau" = [Plan-Namen]; gehoert die ganze Zeile einem
    Plan, bleibt es EINE. Preis und Summe bleiben, was sie waren. Rein."""
    import dataclasses as _dc
    aus = []
    for zl in zeilen or ():
        h, ort = zl["h"], zl.get("ort")
        liste = ((sicht or {}).get(ort) or {}).get(int(h.type_id)) if (
            zl.get("art") == "hangar" and ort is not None) else None
        ganz = int(h.quantity or 0)
        n = min(ganz, sum(q for _p, q in liste or ()))
        if n <= 0:
            aus.append(zl)
            continue
        wer = [str(namen.get(p) or p) for p, _q in liste]
        for menge, bau in ((n, wer), (ganz - n, None)):
            if menge <= 0:
                continue
            aus.append(dict(
                zl, qh=menge, hangar_orte=[(ort, menge)], bau=bau,
                h=h if menge == ganz else _dc.replace(
                    h, quantity=menge, profit_total=float(
                        h.profit_total or 0.0) / ganz * menge)))
    return aus


def portfolio_ohne_markt(zeilen):
    """Die Anzeige-Zeilen des Portfolios OHNE das, was nur in eigenen
    Sell-Orders steht (emm1393, Schalter "Show items in market" AUS).
    Nutzer 13.12.2026: "neu ist ja dass man immer Items sieht im Portfolio
    die im Markt sind, wir fuegen eine Box hinzu zum anhaken 'show Items in
    Market' zum switchen". Weg fallen Markt-Zeilen ("market") und - ohne
    Inventar-Import ("all", eine Zeile je Item) - Zeilen, von denen NICHTS
    im Hangar liegt. Eine "all"-Zeile mit Hangar-Stueck bleibt ganz stehen
    (ohne Inventar laesst sie sich nicht teilen). Rein."""
    aus = []
    for z in (zeilen or []):
        art = z.get("art")
        if art == "market":
            continue
        if art == "all" and int(z.get("qh") or 0) <= 0 and int(z.get("qm") or 0) > 0:
            continue
        aus.append(z)
    return aus


# Nach so vielen Tagen OHNE das Item im Besitz verlaesst es die
# Eigenbedarf-Liste von selbst (emm1288, Nutzer 06.12.2026: "wenn der
# Zeitraum zu kurz ist, es kann sein das ein Item sich in einem Contract oder
# so befinden ... also wenn das Item 3 Monate lang nicht im Besitz auftaucht,
# kann es eigenstaendig verschwinden").
EIGEN_ITEM_TAGE = 90


def besitz_typen(assets_struct):
    """Alle Items, die IRGENDEIN Charakter gerade besitzt (emm1288) - Hangar
    und JEDER Behaelter, auch die im Portfolio ignorierten: "im Besitz" ist
    hier die Frage, nicht "im Portfolio gezeigt". `assets_struct` =
    {char_id: {"hangar": {type_id: Menge}, "containers": [{"contents":
    {type_id: Menge}}]}}. -> Menge der type_ids. Rein."""
    aus = set()
    for st in (assets_struct or {}).values():
        if not isinstance(st, dict):
            continue
        for tid, q in (st.get("hangar") or {}).items():
            if (q or 0) > 0:
                aus.add(tid)
        for c in (st.get("containers") or []):
            for tid, q in ((c or {}).get("contents") or {}).items():
                if (q or 0) > 0:
                    aus.add(tid)
    return aus


def eigen_abgelaufen(eintraege, jetzt, tage=EIGEN_ITEM_TAGE):
    """Welche Eigenbedarf-Items verlassen die Liste von selbst? (emm1288)
    Ein Item, das seit `tage` Tagen nicht mehr im Besitz gesehen wurde.
    `eintraege` = `store.item_eigen_alle()`; gezaehlt wird ab dem SPAETEREN
    von "gemerkt" und "zuletzt gesehen". -> [type_id]. Rein."""
    aus = []
    grenze = float(tage) * 86400.0
    for e in eintraege or []:
        try:
            zuletzt = max(float(e.get("ts") or 0.0),
                          float(e.get("gesehen_ts") or 0.0))
            tid = int(e.get("type_id") or 0)
        except (TypeError, ValueError, AttributeError):
            continue
        if tid > 0 and zuletzt > 0 and float(jetzt) - zuletzt > grenze:
            aus.append(tid)
    return aus


def skill_luecken_je_char(jobs, chars, req_map, fehlen_fn, ist_reaktion,
                          p2b=None):
    """Welchem Charakter fehlen fuer Items des Plans die Pflicht-Skills?
    (emm1287) -> {char_id: {"ok": n, "total": m, "missing": {skill_id:
    noetige Stufe}}} - nur Charaktere, die in IHREN angehakten Rollen
    mindestens ein Item nicht fahren duerfen.
    Nutzer 06.12.2026: "im Plan RD- kann ich den charakter Transport Motor 3
    nicht finden unter Runplaner Endprodukt. er soll auch endprodukte bauen
    doch ich sehe nichts" - ihm fehlten die Skills fuer 13 von 16
    Endprodukten, und nirgends stand das.
      * Gezaehlt wird je Charakter nur, was seine Rollen betrifft: Endprodukte
        bei "End" (`can_end`, ohne Angabe wie `can_mfg`), andere Fertigung bei
        "Comp" (`can_mfg`), Reaktionen bei "React" (`can_react`).
      * Ohne geladene Skills (leer) steht der Charakter NICHT in der Liste:
        "wir wissen es nicht" ist nicht "es fehlt" (Regel 1).
      * Jobs ohne Runs zaehlen nicht.
    `fehlen_fn(req, skills)` = `industry.skills_fehlen`, `ist_reaktion(a)` =
    ist die Aktivitaet eine Reaktion, `p2b` = product_to_bp. Rein."""
    aus = {}
    if not req_map:
        return aus
    for c in chars or []:
        sk = c.get("all_skills")
        if not sk:
            continue
        von, darf, fehlt = 0, 0, {}
        for j in jobs or []:
            try:
                if int(j.get("runs") or 0) < 1:
                    continue
            except (TypeError, ValueError):
                continue
            if ist_reaktion(j.get("activity")):
                rolle = bool(c.get("can_react"))
            elif j.get("is_end"):
                rolle = bool(c.get("can_end", c.get("can_mfg")))
            else:
                rolle = bool(c.get("can_mfg"))
            if not rolle:
                continue
            von += 1
            bp = j.get("bp_id") or (((p2b or {}).get(j.get("tid")))
                                    or (None,))[0]
            req = req_map.get((bp, j.get("activity")))
            f = fehlen_fn(req, sk) if req else []
            if not f:
                darf += 1
                continue
            for sid, noetig, _hat in f:
                fehlt[sid] = max(fehlt.get(sid, 0), int(noetig or 0))
        if von and darf < von:
            aus[c["id"]] = {"ok": darf, "total": von, "missing": fehlt}
    return aus


def bau_ohne_unfertige(automatisch, gemerkt):
    """Die Eintraege der erledigten Plaene OHNE die, deren jetziger Durchgang
    noch gar nicht als erledigt gemeldet ist (emm1283). Das trifft einen
    Plan, dessen "Done" VOR seinem jetzigen Einfrieren liegt UND der schon
    einen gemerkten ANDEREN Durchgang hat: er wurde nach einem fertigen Bau
    aufgetaut und neu eingefroren. Erst ein neues "Done" macht daraus einen
    zweiten Bau - sonst zaehlte jedes blosse Auftauen und Einfrieren eines
    erledigten Plans als weiterer Bau (lieber nichts zaehlen). Ohne
    gemerkten anderen Durchgang (zum ERSTEN Mal eingefroren, nachdem er
    schon erledigt war) bleibt der Eintrag wie bisher. Rein."""
    runden = {}
    for g in gemerkt or []:
        try:
            runden.setdefault(str(g["plan_id"]), set()).add(float(g["runde"]))
        except (KeyError, TypeError, ValueError):
            continue
    aus = []
    for e in automatisch or []:
        # (emm1283, Befund der unabhaengigen Durchsicht) EINE SCHAETZUNG
        # NEBEN EINEM GEMERKTEN DURCHGANG: ein erledigter Plan wird
        # aufgetaut und ohne Einfrieren archiviert - dann lieferte das
        # Archiv geschaetzte Kosten (emm1275) UND der gemerkte Durchgang
        # zaehlte: ein Bau als zwei. Die festen Kosten sind die Wahrheit.
        if (isinstance(e, dict) and e.get("geschaetzt")
                and runden.get(str(e.get("plan_id")))):
            continue
        if isinstance(e, dict) and e.get("done_vor_einfrieren"):
            try:
                start = float(e.get("start_ts") or 0.0)
            except (TypeError, ValueError):
                start = 0.0
            if any(r != start for r in runden.get(str(e.get("plan_id")), ())):
                continue
        aus.append(e)
    return aus


def bau_plan_staende(plaene):
    """Wo steht jeder Plan gerade? (emm1282) -> ({plan_id: {"runde", "aus"}},
    Mitglieder). `runde` = Zeitpunkt des JETZIGEN Einfrierens (0 = nicht
    eingefroren) - ein Durchgang ist ein Einfrieren. `aus` = vom Nutzer
    abgewaehlt (`handel_aus`). Mitglieder = Plaene, die ein Buendel baut.
    Steht ein Plan zweimal da (Liste und Archiv), gilt der erste. Rein."""
    staende, mitglieder = {}, set()
    for p in plaene or []:
        if not isinstance(p, dict) or p.get("id") is None:
            continue
        for q in (p.get("quellen") or []):
            mitglieder.add(str(q))
        pid = str(p.get("id"))
        if pid in staende:
            continue
        _fz = p.get("frozen")
        try:
            runde = float((_fz.get("ts") if isinstance(_fz, dict) else 0) or 0.0)
        except (TypeError, ValueError):
            runde = 0.0
        staende[pid] = {"runde": runde, "aus": bool(p.get("handel_aus"))}
    return staende, mitglieder


def klick_aus_fertigem_durchgang(ts, runde_jetzt, gemerkte_runden):
    """Gehoert ein "Sell list"-Klick vom Zeitpunkt `ts` zu einem Durchgang,
    der schon erledigt und gemerkt ist? (emm1282) Nein, wenn er im JETZIGEN
    Durchgang liegt (nach dem jetzigen Einfrieren). Sonst ja, sobald es einen
    gemerkten ANDEREN Durchgang gibt, der vor dem Klick eingefroren wurde.
    Ohne gemerkten Durchgang bleibt der Klick, wie er ist (ein Plan, der
    mitten im Bau neu eingefroren wurde, ist KEIN neuer Bau). Dieselbe Regel
    wie `store._klick_aus_fertigem_durchgang` (dort fuer das Schreiben)."""
    try:
        _ts, _r = float(ts or 0.0), float(runde_jetzt or 0.0)
    except (TypeError, ValueError):
        return False
    if _r > 0 and _ts >= _r:
        return False
    # (emm1283, Befund der unabhaengigen Durchsicht) `gemerkte_runden` =
    # Paare (Einfrieren, gemerkter Zeitpunkt). Der Klick kann VOR dem
    # Einfrieren seines Durchgangs liegen (erst geklickt, dann eingefroren;
    # der erste Klick-Zeitpunkt bleibt ja stehen) - dann traegt der gemerkte
    # Durchgang genau diesen frueheren Zeitpunkt. Ohne den zweiten Vergleich
    # zaehlten Klick UND gemerkter Durchgang: 10 gebaute Stueck als 20.
    for _g in gemerkte_runden or ():
        try:
            if isinstance(_g, (tuple, list)):
                _gr, _gts = float(_g[0]), float(_g[1] or 0.0)
            else:
                _gr, _gts = float(_g), 0.0
        except (TypeError, ValueError, IndexError):
            continue
        if (_gr > 0 and _gr != _r
                and (_gr <= _ts or 0 < _gts <= _ts)):
            return True
    return False


def bau_klicks_gueltig(klicks, gemerkt, staende, mitglieder=None):
    """Die gespeicherten "Sell list"-Klicks OHNE die, deren Durchgang schon
    als erledigt gemerkt ist (emm1282) - der gemerkte Durchgang zaehlt
    selbst, der Klick daneben waere dasselbe Stueck ein zweites Mal. Ein
    Klick, dessen Plan es nicht mehr gibt, bleibt wie bisher.
    (emm1283) Der Klick eines ABGEWAEHLTEN Plans zaehlt nie - auch wenn der
    Plan inzwischen im Archiv liegt (vorher wurde nur die Liste gefragt).
    Der Klick eines Buendel-MITGLIEDS bleibt: seine gemerkten Durchgaenge
    zaehlen nicht (`bau_fruehere_durchgaenge`), also gibt es nichts
    doppelt. Rein."""
    runden = {}
    for g in gemerkt or []:
        try:
            runden.setdefault((str(g["plan_id"]), int(g["type_id"])),
                              []).append((float(g["runde"]),
                                          float(g.get("ts") or 0.0)))
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
    aus = []
    for e in klicks or []:
        if not isinstance(e, dict):
            continue
        pid = str(e.get("plan_id"))
        st = (staende or {}).get(pid)
        if st is None:
            aus.append(e)
            continue
        if st.get("aus"):                      # emm1283: abgewaehlt
            continue
        if pid in (mitglieder or ()):          # emm1283: das Buendel baut
            aus.append(e)
            continue
        try:
            tid, ts = int(e.get("type_id") or 0), float(e.get("ts") or 0.0)
        except (TypeError, ValueError):
            aus.append(e)
            continue
        if klick_aus_fertigem_durchgang(ts, st.get("runde"),
                                        runden.get((pid, tid))):
            continue
        aus.append(e)
    return aus


def bau_klicks_ab_erstem_ende(klicks, zuordnung):
    """"Sell list"-Klicks zaehlen erst, wenn der Plan sein ERSTES ENDPRODUKT
    gestartet hat (emm1609) - vorher kann nichts daraus verkauft worden sein.
    `zuordnung` = `store.job_zuordnung_details()` ({job_id: {plan_id,
    type_id, ts}}).

    Gemessen am 24.12.2026: Plan am 21.12. um 16 Uhr eingefroren, noch kein
    Schiff gestartet - zwei alte Purifier, am selben Abend verkauft, bekamen
    seine Baukosten. An seinen 15 abgeschlossenen Plaenen mit Jobs war bei
    ALLEN ein Endprodukt zugeordnet, die Marke traegt also.
      * Eve MoMa kennt KEINEN Job des Plans (nichts zugeordnet): der Klick
        bleibt, wie er ist.
      * Es kennt Jobs, aber noch keinen fuer ein Endprodukt: der Klick zaehlt
        noch nicht.
      * sonst fruehestens ab dem ersten Endprodukt-Job.
    Ein erledigter Plan ("Done") kommt nicht hier durch, er zaehlt selbst.
    Rein, die Eintraege werden nicht veraendert."""
    enden = {}
    for e in klicks or []:
        try:
            enden.setdefault(str(e.get("plan_id")), set()).add(
                int(e.get("type_id") or 0))
        except (TypeError, ValueError, AttributeError):
            continue
    jobs, erster = set(), {}
    for z in (zuordnung or {}).values():
        try:
            pid, ts = str(z["plan_id"]), float(z.get("ts") or 0.0)
            tid = int(z.get("type_id") or 0)
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
        if pid not in enden:
            continue
        jobs.add(pid)
        if tid in enden[pid] and ts > 0:
            erster[pid] = min(ts, erster.get(pid, ts))
    aus = []
    for e in klicks or []:
        pid = str(e.get("plan_id")) if isinstance(e, dict) else None
        if pid not in jobs:
            aus.append(e)
        elif pid in erster:
            aus.append(dict(e, ts=max(float(e.get("ts") or 0.0),
                                      erster[pid])))
    return aus


def bau_ab_erstem_ende(eintraege, zuordnung):
    """Ein ERLEDIGTER Plan zaehlt ab dem ersten Job seines Endprodukts, nicht
    erst ab "Done" (emm1804). Wer die ersten Stueck verkauft, waehrend der
    Rest noch baut, verkauft Ware aus diesem Plan.

    Gemessen am 28.12.2026: 31 Stueck fuer 317 Mio ISK Baukosten fehlten in
    Profits (25 Mobile Small Warp Disruptor II, 5 Prophecy ...) und galten
    danach fuer immer als unverkauft - Portfolio und Order update rechneten
    mit Ware, die es nicht mehr gab.
      * Nur Jobs DIESES Durchgangs (nach dem Einfrieren, vor dem bisherigen
        Zeitpunkt); ohne solchen Job bleibt der Eintrag, wie er ist.
      * Nur frueher, nie spaeter.
    `zuordnung` = `store.job_zuordnung_details()`. Rein, die Eintraege werden
    nicht veraendert."""
    jobs = {}
    for z in (zuordnung or {}).values():
        try:
            jobs.setdefault((str(z["plan_id"]), int(z.get("type_id") or 0)),
                            []).append(float(z.get("ts") or 0.0))
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
    aus = []
    for e in eintraege or []:
        try:
            ts, von = float(e.get("ts") or 0.0), float(e.get("start_ts") or 0.0)
            da = [j for j in jobs.get(
                (str(e.get("plan_id")), int(e.get("type_id") or 0)), ())
                  if 0 < von <= j < ts] if e.get("auto") else []
        except (TypeError, ValueError, AttributeError):
            da = []
        aus.append(dict(e, ts=min(da)) if da else e)
    return aus


def bau_durchgaenge_abgleich(eintraege, gemerkt):
    """Welche Durchgaenge sind neu zu merken? (emm1282) -> Zeilen fuer
    `store.bau_durchgang_merken`. Gemerkt wird nur ein ERLEDIGTER Plan mit
    FESTEN Kosten (`auto`, nicht `geschaetzt`) unter seinem Einfrieren
    (`start_ts`). Steht derselbe Durchgang schon mit denselben Zahlen da,
    kommt nichts zurueck; der FRUEHERE Zeitpunkt bleibt. Rein."""
    alt = {}
    for g in gemerkt or []:
        try:
            alt[(str(g["plan_id"]), float(g["runde"]), int(g["type_id"]))] = g
        except (KeyError, TypeError, ValueError):
            continue
    neu = []
    for e in eintraege or []:
        if not isinstance(e, dict) or not e.get("auto") or e.get("geschaetzt"):
            continue
        try:
            runde = float(e.get("start_ts") or 0.0)
            tid, qty = int(e.get("type_id") or 0), int(e.get("qty") or 0)
            cost, ts = float(e.get("cost_unit") or 0.0), float(e.get("ts") or 0.0)
        except (TypeError, ValueError):
            continue
        if runde <= 0 or tid <= 0 or qty <= 0 or cost <= 0 or ts <= 0:
            continue
        key = (str(e.get("plan_id")), runde, tid)
        a = alt.get(key)
        if a is not None:
            try:
                _ats = float(a.get("ts") or 0.0)
                if 0 < _ats < ts:
                    ts = _ats
                if (int(a.get("qty") or 0), float(a.get("cost_unit") or 0.0),
                        _ats, bool(a.get("rueckfracht"))) == (
                            qty, cost, ts, bool(e.get("rueckfracht"))):
                    continue
            except (TypeError, ValueError):
                pass
        neu.append({"plan_id": key[0], "runde": runde, "type_id": tid,
                    "qty": qty, "cost_unit": cost, "ts": ts,
                    "plan_name": str(e.get("plan_name") or "")})
        if e.get("rueckfracht"):                     # emm1582
            neu[-1]["rueckfracht"] = True
    return neu


def bau_fruehere_durchgaenge(gemerkt, staende, mitglieder=None, baubar=None):
    """Die FRUEHEREN Durchgaenge der Plaene als Eintraege fuer Profits und
    Order update (emm1282). Ein gemerkter Durchgang zaehlt, wenn
      * es den Plan noch gibt (Liste oder Archiv) und er nicht abgewaehlt
        ist und ihn kein Buendel baut,
      * er NICHT der jetzige Durchgang ist (anderes Einfrieren) - fuer den
        jetzigen spricht der Plan selbst (erledigt oder nicht),
      * das Item sich bauen laesst (`baubar`, wie emm1273).
    Jeder Eintrag traegt `los` = eigener Schluessel je Durchgang. Rein."""
    aus = []
    for g in gemerkt or []:
        try:
            pid, runde = str(g["plan_id"]), float(g["runde"])
            tid, qty = int(g["type_id"]), int(g["qty"])
            cost, ts = float(g["cost_unit"]), float(g["ts"])
        except (KeyError, TypeError, ValueError):
            continue
        st = (staende or {}).get(pid)
        if st is None or st.get("aus"):
            continue
        if pid in (mitglieder or ()):
            continue
        if runde <= 0 or runde == st.get("runde"):
            continue                    # der jetzige Durchgang: der Plan zaehlt
        if tid <= 0 or qty <= 0 or cost <= 0 or ts <= 0:
            continue
        if baubar is not None and tid not in baubar:
            continue
        aus.append({"type_id": tid, "plan_id": pid,
                    "plan_name": str(g.get("plan_name") or ""), "name": "",
                    "qty": qty, "cost_unit": cost, "sell_unit": 0.0,
                    "in_liste": False, "ts": ts, "frozen": True, "auto": True,
                    "start_ts": runde, "frueher": True,
                    "los": "%s|%r" % (pid, runde)})
        if g.get("rueckfracht"):                     # emm1582
            aus[-1]["rueckfracht"] = True
    return aus


def bau_eintraege_fuer_handel(gespeichert, automatisch, baubar=None):
    """Welche Baukosten gelten fuer PROFITS und das ORDER UPDATE? (emm1271)

    Zwei Quellen: `gespeichert` (Klick auf "Sell list" einer Plan-Karte,
    `store.bau_kostenbasis_alle`) und `automatisch` (erledigte Plaene,
    `bau_eintraege_aus_plaenen`).
      * NUR FESTE KOSTEN: ein gespeicherter Eintrag aus einem NICHT
        eingefrorenen Plan ist eine Schaetzung zu Marktpreisen - er zaehlt
        hier nicht (die Sell list zeigt ihn weiter, dort hilft er beim
        Preis).
      * Derselbe Plan und dasselbe Item aus beiden Quellen zaehlt EINMAL -
        mit dem FRUEHEREN Zeitpunkt (wer vor "Done" schon verkauft hat,
        hat vorher "Sell list" gedrueckt).
      * NUR BAUBARES (emm1273, Nutzer 05.12.2026 zum Hammer an "5MN Quad
        LiF Restrained Microwarpdrive": "dieses Item kann man gar nicht
        bauen"): ein Buendel aus Market stats / Doctrinen hat auch Enden,
        die nur GEKAUFT werden. Ihr Einkauf steht in den Transaktionen -
        das ist Handel, kein Bau. `baubar` = die Items mit Rezept
        (`recipes.product_to_bp`); was nicht darin steht, zaehlt nicht.
        Ohne `baubar` (None) wird nicht gefiltert."""
    aus = {}
    for e in list(gespeichert or []) + list(automatisch or []):
        if not isinstance(e, dict):
            continue
        if not e.get("frozen"):                # emm1271: nur feste Kosten
            continue
        try:
            key = (str(e.get("plan_id")), int(e.get("type_id") or 0))
            ts = float(e.get("ts") or 0.0)
        except (TypeError, ValueError):
            continue
        alt = aus.get(key)
        if alt is None:
            aus[key] = dict(e, ts=ts)
            continue
        _frueh = ts if (ts > 0 and (alt["ts"] <= 0 or ts < alt["ts"])) \
            else alt["ts"]
        if e.get("auto") and not alt.get("auto"):
            # (emm1272) DER DONE-STAND GEWINNT: Menge und Kosten kommen aus
            # dem Schnappschuss des erledigten Plans, nicht aus dem aelteren
            # Klick (nachgestellt: Klick 10 zu 100, Done 20 zu 90 -> es
            # blieben 10 zu 100). Nur der fruehere Zeitpunkt bleibt.
            aus[key] = dict(e, ts=_frueh)
        else:
            alt["ts"] = _frueh
    if baubar is not None:                     # emm1273: nur Baubares
        aus = {k: e for k, e in aus.items() if k[1] in baubar}
    return sorted(aus.values(),
                  key=lambda e: (e["ts"], str(e.get("plan_id")),
                                 int(e.get("type_id") or 0)))


BAU_ORDER_TOLERANZ = 0.20


def bau_kosten_fuer_order(eintrag, handels_kosten, vol_total,
                          toleranz=BAU_ORDER_TOLERANZ, issued_ts=None,
                          handel_menge=None, vol_rest=None):
    """Welcher Einstand gilt fuer eine SELL-ORDER eines Items, das auch aus
    einem Bauplan in die Sell list ging (emm1269)? -> (kosten, plaene oder
    None).

    Nutzer 04.12.2026: "Findest du eine aehnliche anzahl verkaufsgegenstaende
    die auch per Buildplan verkauft wurden, ist es sicherlich der Buildplan,
    ansonsten nicht dann war es normaler Handel. anhand von Ordergroesse
    bestimmen".
      * Kein Einkauf bekannt (das Item wurde nie am Markt gekauft): die
        Baukosten - es gibt nichts zu verwechseln.
      * Einkauf UND Bauplan bekannt: die Baukosten nur, wenn die Order etwa
        so gross ist wie die geschickte Menge (+-20 %); sonst der Einkauf
        wie bisher (normaler Handel).
    Den Anfangspreis der Order kennt MoMa nicht (ESI liefert nur den
    aktuellen) - er entscheidet deshalb nicht mit.

    (emm1270, Befund der Durchsicht) DASSELBE ITEM AUS MEHREREN PLAENEN:
    verglichen wird die Order mit JEDEM Plan einzeln (`teile`) und mit
    allen zusammen; der Kandidat, dessen Menge der Order am naechsten
    liegt, gibt die Kosten - SEINE, nicht den Mischpreis. Vorher galt nur
    die Summe: gemessen an Bifrost (6 zu 33.39 Mio + 50 zu 24.77 Mio)
    wurde die Order ueber 6 nicht erkannt und die ueber 50 bekam 25.69
    Mio. Ohne bekannten Einkauf und ohne passende Groesse bleibt der
    Schnitt aller Plaene.

    (emm1272, zweite Durchsicht) NUR PLAENE, DIE NOCH ETWAS ZU VERKAUFEN
    HABEN: `bau_kostenbasis_je_item(.., offen=..)` laesst Plaene weg, deren
    Stueck laut Transaktionen schon verkauft sind - vorher stand jeder je
    erledigte Plan fuer immer als Kandidat da (gemessen: 22 Orders mit
    bekanntem Einkauf bekamen Baukosten alter Plaene, Multispectrum Coating
    II 117'442 statt 286'400). Und `issued_ts` (wann die Order zuletzt
    eingestellt/geaendert wurde): liegt das VOR dem Einfrieren des Plans
    (viertes Feld von `teile`), war dessen Material noch nicht einmal
    gekauft - der Plan scheidet aus. Bleibt kein Plan uebrig: der Einkauf
    wie bisher.

    (emm1281, Nutzer 06.12.2026 auf die Frage, ob der echte Einkauf vor den
    Baukosten gehen soll: "Ja, Einkauf zuerst" - dieselbe Reihenfolge wie die
    drei Stufen in Profits, emm1276) DER ECHTE EINKAUF GEHT VOR, SOWEIT ER
    DIE ORDER DECKT: `handel_menge` = die laut Transaktionen noch
    UNVERKAUFTEN gekauften Stueck des Items, `vol_rest` = was von der Order
    noch am Markt steht (unbekannt/0 -> die Gesamtmenge). Reichen die
    gekauften Stueck fuer die Order, ist es Handel - auch wenn die Groesse
    zu einem Bauplan passt (das DREHT den Entscheid vom 04.12. fuer genau
    diesen Fall um). Reichen sie NICHT (gemessen an seinen Orders: Tornado,
    Order 20, nur noch 3 gekaufte Stueck), kann die Order nicht aus dem
    Einkauf stammen - dann gilt die Groessen-Regel wie bisher. Ohne
    `handel_menge` (None) aendert sich nichts."""
    try:
        bau = float((eintrag or {}).get("cost_unit") or 0.0)
        menge = int((eintrag or {}).get("qty") or 0)
        handel = float(handels_kosten or 0.0)
    except (TypeError, ValueError):
        return handels_kosten, None
    if bau <= 0 or menge <= 0:
        return handels_kosten, None
    plaene = list((eintrag or {}).get("plaene") or []) or [""]
    try:
        vol = int(vol_total or 0)
    except (TypeError, ValueError):
        vol = 0
    # (emm1281) der echte Einkauf geht vor, soweit er die Order deckt
    if handel > 0 and handel_menge is not None:
        try:
            _hm = int(handel_menge or 0)
            _rest = int(vol_rest or 0)
        except (TypeError, ValueError):
            _hm, _rest = 0, 0
        _brauch = _rest if _rest > 0 else vol
        if _brauch > 0 and _hm >= _brauch:
            return handels_kosten, None
    kandidaten = []
    for _teil in ((eintrag or {}).get("teile") or []):
        try:
            _q, _c = int(_teil[0]), float(_teil[1])
        except (TypeError, ValueError, IndexError):
            continue
        try:
            _start = float(_teil[3]) if len(_teil) > 3 else 0.0
        except (TypeError, ValueError):
            _start = 0.0
        if issued_ts and _start > 0 and float(issued_ts) < _start:
            continue                    # emm1272: die Order ist aelter als der Plan
        if _q > 0 and _c > 0:
            kandidaten.append((_q, _c, [str(_teil[2]) if len(_teil) > 2 else ""]))
    if (eintrag or {}).get("teile"):
        if not kandidaten:
            return handels_kosten, None
        if len(kandidaten) > 1:         # alle zulaessigen Plaene zusammen
            _qs = sum(_k[0] for _k in kandidaten)
            _ns = []
            for _k in kandidaten:
                _ns += [_n for _n in _k[2] if _n not in _ns]
            # (emm1610) zaehlen alle Plaene des Eintrags, gilt SEIN Schnitt
            # (nach unverkauften Stueck) - dieselbe Zahl wie im Portfolio.
            kandidaten.append(
                (_qs, bau if len(kandidaten) == len(eintrag["teile"])
                 else sum(_k[0] * _k[1] for _k in kandidaten) / _qs, _ns))
    else:
        kandidaten = [(menge, bau, plaene)]            # Eintrag ohne Einzelplaene
    bau, plaene = kandidaten[-1][1], kandidaten[-1][2]
    passend = [_k for _k in kandidaten
               if vol > 0 and abs(vol - _k[0]) <= toleranz * _k[0]]
    if passend:
        _best = min(passend, key=lambda _k: abs(vol - _k[0]))
        # (emm1804) MEHRERE PASSEN GLEICH GUT (zwei Plaene mit derselben
        # Menge): welcher es ist, weiss niemand - dann der Schnitt aller,
        # wie im Portfolio. Vorher galt still der aeltere.
        if len({_k[1] for _k in passend
                if abs(vol - _k[0]) == abs(vol - _best[0])}) > 1:
            return kandidaten[-1][1], kandidaten[-1][2]
        return _best[1], _best[2]
    if handel <= 0:
        return bau, plaene
    return handels_kosten, None


def bau_kostenbasis_je_item(eintraege, offen=None):
    """Die gespeicherten Baukosten (store.bau_kostenbasis_alle) je ITEM
    zusammenfassen (emm1245): {type_id: {"qty", "cost_unit", "sell_unit",
    "name", "plaene": [Plan-Namen]}}.

    Steht dasselbe Item in ZWEI Plaenen, ist `cost_unit` der Schnitt nach
    Menge ((10 x 100 + 30 x 200) / 40 = 175), `qty` die Summe und `plaene`
    nennt beide - in der Reihenfolge des Eintragens. Eintraege ohne Menge
    oder Kosten zaehlen nicht.

    (emm1610) MIT `offen` WIRD NACH DEN UNVERKAUFTEN STUECK GEWICHTET: von
    einem Plan mit 50 Stueck, der 42 davon verkauft hat, liegen noch 8 -
    also zaehlt er mit 8. Vorher mit 50 (gemessen am 24.12.2026: Purifier
    11,75 statt 10,67 Mio). `qty` und `teile` bleiben die Plan-Mengen (daran
    erkennt das Order update eine Order), die unverkaufte Menge steht in
    `offen`. `rueck_plaene` = die Plaene, deren Preis die Rueckfracht traegt;
    `fracht_anteil` (0..1, emm1605) = der Anteil der Stueck, die sie NICHT
    tragen - bei zwei Plaenen, von denen nur einer sie traegt, bekommt der
    Schnitt sonst die Fracht auch fuer die schon bezahlten Stueck."""
    aus = {}
    for e in eintraege or []:
        try:
            tid, qty = int(e.get("type_id") or 0), int(e.get("qty") or 0)
            cost = float(e.get("cost_unit") or 0.0)
        except (TypeError, ValueError, AttributeError):
            continue
        if tid <= 0 or qty <= 0 or cost <= 0:
            continue
        # (emm1272) `offen` = {(type_id, plan_id): unverkaufte Stueck}
        # (`bau_offen`): ein Plan ohne unverkaufte Stueck hat keine Order
        # mehr zu erklaeren. Ohne `offen` (Sell list) zaehlt jeder.
        gew = qty
        if offen is not None:
            gew = min(qty, int(offen.get(
                (tid, str(e.get("los") or e.get("plan_id"))), 0) or 0))
            if gew <= 0:
                continue
        d = aus.setdefault(tid, {"qty": 0, "_wert": 0.0, "sell_unit": 0.0,
                                 "offen": 0, "rueck_plaene": [], "_frei": 0,
                                 "name": "", "plaene": [], "teile": [],
                                 "frozen": True, "_rueck": True})
        # (emm1540) "rueckfracht" gilt nur, wenn ALLE Plaene dieses Items sie
        # im Baupreis tragen - sonst bekommt die Zeile ihre Fracht.
        d["_rueck"] = d["_rueck"] and bool(e.get("rueckfracht"))
        # emm1250: "frozen" gilt nur, wenn ALLE Plaene dieses Items
        # eingefroren waren - ein einziger zu Marktpreisen macht die Zahl
        # zur Schaetzung.
        d["frozen"] = d["frozen"] and bool(e.get("frozen"))
        d["qty"] += qty
        d["offen"] += gew
        d["_wert"] += gew * cost
        try:
            _s = float(e.get("sell_unit") or 0.0)
        except (TypeError, ValueError):
            _s = 0.0
        if _s > 0:
            d["sell_unit"] = _s              # der juengste Stand gewinnt
        d["name"] = str(e.get("name") or "") or d["name"]
        _pn = str(e.get("plan_name") or "") or str(e.get("plan_id") or "?")
        if _pn not in d["plaene"]:
            d["plaene"].append(_pn)
        if e.get("rueckfracht"):
            d["rueck_plaene"].append(_pn)
        else:
            d["_frei"] += gew
        try:
            _st = float(e.get("start_ts") or 0.0)
        except (TypeError, ValueError):
            _st = 0.0
        # emm1270: je Plan einzeln; emm1272: dazu, ab wann der Plan sein
        # Material hatte (0 = unbekannt).
        d["teile"].append((qty, cost, _pn, _st))
    for d in aus.values():
        d["cost_unit"] = d.pop("_wert") / d["offen"]
        d["fracht_anteil"] = d.pop("_frei") / d["offen"]
        if d.pop("_rueck"):
            d["rueckfracht"] = True
    return aus


def bau_fracht_anteil(eintrag, plaene):
    """Anteil (0..1) der Fracht, der auf eine Order mit den Baukosten von
    `plaene` noch obendrauf gehoert (emm1608): 0, wenn jeder dieser Plaene
    die Rueckfracht im Preis traegt, 1, wenn keiner, bei allen Plaenen des
    Items zusammen dessen `fracht_anteil`. Rein."""
    _n = set(plaene or ())
    if _n and _n >= set((eintrag or {}).get("plaene") or ()):
        return float(eintrag.get("fracht_anteil", 1.0))
    _r = set((eintrag or {}).get("rueck_plaene") or ())
    return 0.0 if _n and _n <= _r else 1.0


def sell_gewinn_summe(zeilen):
    """ERWARTETER GEWINN DER GANZEN SELL LIST (emm1541).

    NUTZER 23.12.2026: "dann koennte man ja unten links anzeigen wieviel
    Profit man macht wenn man jetzt alle Items aus der Sell Liste in den
    Markt stellt zu den Preisen die die Sell Liste verlangt. Auch wenn man
    switcht zu All target Price button".

    `zeilen`: [(netto, kosten, einkauf_bekannt)] je Zeile der Liste -
    `netto` = Preis x Menge nach Sales Tax und Broker Fee, `kosten` =
    (Einkauf oder Baukosten + Fracht) x Menge; beides rechnet die Liste
    selbst, hier wird nur gezaehlt.

    EINE ZEILE OHNE BEKANNTEN EINKAUFSPREIS ZAEHLT NICHT (gemessen vor dem
    Bau: sie stand mit Kosten 0 da, ihr ganzer Erloes galt als Gewinn -
    1'409'060 statt "unbekannt"). Lieber keine Zahl als eine falsche; die
    Anzeige sagt, wie viele Zeilen gerechnet sind.

    Rueckgabe (gewinn, gezaehlt, alle). Rein."""
    gewinn, gezaehlt, alle = 0.0, 0, 0
    for netto, kosten, bekannt in (zeilen or []):
        alle += 1
        if not bekannt:
            continue
        gezaehlt += 1
        gewinn += float(netto or 0.0) - float(kosten or 0.0)
    return gewinn, gezaehlt, alle


def sell_preis_ziel_modus(ziel_preis, undercut_preis):
    """Welcher Preis gilt im ZIEL-PREIS-MODUS fuer EINE Zeile - und wie
    heisst diese Zahl ehrlich?

    NUTZER-WUNSCH (22.09.2026): "Also wenn der Zielpreis unter dem
    aktuellen Undercut-Preis liegen wuerde, sollten wir vielleicht den
    Undercut-Preis fuer diese spezifischen Einzelfaelle nehmen."

    Er hat recht, und der Grund ist reine Arithmetik: der Ziel-Preis aus
    `_optimal_sell_price` kennt den Markt gar nicht, er rechnet nur
    Einkauf + Ziel-Marge + Gebuehren. Liegt der billigste Sell am Hub
    HOEHER als dieser Ziel-Preis, dann verschenkt die Ziel-Rechnung
    genau die Differenz: die Order verkauft trotzdem sofort (sie ist ja
    die billigste), nur eben unnoetig billig. Sein Beispiel: Triglavian
    Encryption Methods, Ziel 196'745 gegen Markt 234'700 - rund 38'000
    ISK je Stueck verschenkt, bei 12 % Ziel-Marge.

    Der hoehere der beiden Preise ist deshalb IMMER mindestens so gut:
      * Ziel >= Undercut  -> Ziel-Preis (der Markt ist billiger als noetig,
        die Ziel-Marge ist die Untergrenze, unter die nicht gegangen wird);
      * Undercut >  Ziel  -> Undercut-Preis (mehr Marge als das Ziel, und
        trotzdem die billigste Order am Hub).

    Rueckgabe `(preis, quelle)` mit quelle "ziel" oder "markt_statt_ziel".
    Die QUELLE ist kein Schmuck: dieselbe Spalte traegt dann zwei
    verschiedene Zahlen-Arten, und genau daraus entsteht die Fehlerklasse
    aus Sitzung 9 (eine Zahl traegt einen Namen, der etwas anderes
    meint). Anzeige, Tooltip und Zwischenablage-Meldung nehmen ihre
    Formulierung aus dieser Quelle - eine Wahrheit, kein zweites Urteil.
    """
    def _f(v):
        try:
            return float(v or 0.0)
        except (TypeError, ValueError):
            return 0.0
    z = _f(ziel_preis)
    u = _f(undercut_preis)
    if u > z:
        return u, "markt_statt_ziel"
    return z, "ziel"


# ---- Corp-Blaupausen in My Blueprints (1.1.0) -------------------------------
# Discord-Wunsch 27.09.2026 ("Blueprints im Corp-Hangar"). Rein, ohne Qt -
# die aa-Suite prueft sie direkt.

# ---- Order-Update-Intervall (emm735) ----------------------------------------
# Nutzer 27.10.2026 (Discord-Wunsch "Spaceballs 2", 22.10.): "Next" soll
# Orders ueberspringen, die vor weniger als N Tagen angefasst wurden. Die Uhr
# je Order startet von selbst (store.order_intervall_*); hier steht nur die
# REINE Entscheidung - EINE Stelle fuer Anzeige UND "Next".

def _intervall_paar(roh):
    """(Tage, Stunden) aus einem gespeicherten Wert: Zahl = nur Tage (alte
    Form), Liste/Tupel = (Tage, Stunden). Unlesbares/Negatives zaehlt als 0."""
    try:
        if isinstance(roh, (list, tuple)):
            t = roh[0] if len(roh) > 0 else 0
            h = roh[1] if len(roh) > 1 else 0
        else:
            t, h = roh, 0
        return (max(0, int(round(float(t or 0)))),
                max(0, int(round(float(h or 0)))))
    except (TypeError, ValueError):
        return (0, 0)


def order_intervall_dauer(einstellungen, tid):
    """Wirksames Intervall (Tage, Stunden) fuer ein Item: Ausnahme je Item,
    sonst der Standard; (0, 0) = aus.

    HAUPTSCHALTER (emm741): steht `ord_intervall_aktiv` in den
    Einstellungen auf False, ist das Intervall UEBERALL aus - Standard UND
    Ausnahmen je Item -, die Werte bleiben aber gespeichert. FEHLT der
    Eintrag, gilt seit emm785 AUS (Nutzer 31.10.2026: "der Skip button
    sollte standardmaessig nicht angehackt sein"); bis dahin galt AN.
    EINE Stelle dafuer (Regel 9): alle Leser (Next-Filter, Statusspalte,
    Stufe-0-Anzeige) fragen dieses Intervall hier ab."""
    e = einstellungen or {}
    _akt = e.get("ord_intervall_aktiv") if isinstance(e, dict) else None
    if not _akt:
        return 0, 0
    try:
        je_item = (e.get("ord_intervall_item") or {}).get(str(int(tid)))
    except (TypeError, ValueError):
        je_item = None
    if je_item is not None:
        return _intervall_paar(je_item)
    return _intervall_paar([e.get("ord_intervall_tage", 0),
                            e.get("ord_intervall_stunden", 0)])


def order_intervall_faellig_ts(clock_ts, tage, stunden=0):
    """Zeitpunkt (Epoche), AB DEM die Order wieder dran ist - oder None ohne
    Uhr/Intervall.

    NUR TAGE: Kalendertage, faellig um 00:01 (lokal) des N-ten Tags. Nutzer
    27.10.2026: "ab dem 3. Tag kann man wieder modifizieren, also ab 00:01
    Uhr morgens IMMER" - 1 Tag heisst einmal je Kalendertag (wer um 23:59
    anfasst, ist um 00:01 wieder dran).
    MIT STUNDEN: genau gerechnet, Uhr + Tage x 24 h + Stunden, ohne 00:01-
    Ausrichtung (Nutzer: "auch eine Stunden-Eingabe" - der Weg zu einer
    echten Mindestpause, z.B. 24 h statt "ein Kalendertag")."""
    import datetime as _dt
    tage, stunden = int(tage or 0), int(stunden or 0)
    if not clock_ts or (tage <= 0 and stunden <= 0):
        return None
    if stunden > 0:
        return float(clock_ts) + tage * 86400.0 + stunden * 3600.0
    tag = (_dt.datetime.fromtimestamp(float(clock_ts)).date()
           + _dt.timedelta(days=tage))
    return _dt.datetime.combine(tag, _dt.time(0, 1)).timestamp()


def order_intervall_status(clock_ts, tage, jetzt, stunden=0):
    """(faellig, rest_sekunden). Ohne Uhr oder ohne Intervall IMMER faellig -
    im Zweifel nachbessern, nie faelschlich ueberspringen."""
    ab = order_intervall_faellig_ts(clock_ts, tage, stunden)
    if ab is None:
        return True, 0.0
    rest = ab - float(jetzt)
    return (rest <= 0), max(0.0, rest)


def order_intervall_tage_bis(clock_ts, tage, jetzt):
    """Ganze Kalendertage von HEUTE bis zum Faelligkeitstag (nur Tage-Modus;
    0 = heute faellig oder keine Uhr)."""
    import datetime as _dt
    ab = order_intervall_faellig_ts(clock_ts, tage, 0)
    if ab is None:
        return 0
    return max(0, (_dt.datetime.fromtimestamp(ab).date()
                   - _dt.datetime.fromtimestamp(float(jetzt)).date()).days)


def order_intervall_dauer_kurz(sek):
    """Restzeit knapp: '2 d 4 h' / '5 h 10 min' / '12 min'."""
    s = max(0, int(sek or 0))
    d, r = divmod(s, 86400)
    h, r = divmod(r, 3600)
    m = r // 60
    if d:
        return f"{d} d {h} h"
    if h:
        return f"{h} h {m} min"
    return f"{max(1, m)} min"


def eigener_preis_live(order_id, preis, buch):
    """Preis der EIGENEN Order, wie das Orderbuch ihn gerade zeigt (emm321).

    Nutzer-Meldung 01.10.2026 (Screenshots): nach dem Aendern im Spiel
    meldete das Order-Update "ueberboten" - der "beste Buy" war seine EIGENE
    neue Order (901'400, im Spiel mit Personen-Symbol), "deine Order" stand
    noch auf dem alten Preis (901'000). Die eigenen Orders kommen von einem
    langsamer aufgefrischten ESI-Endpunkt als das Orderbuch. Steht die
    order_id im Orderbuch, gilt dessen Preis; sonst der ESI-Wert."""
    try:
        _p = ((buch or {}).get("ids") or {}).get(int(order_id))
    except (TypeError, ValueError):
        _p = None
    return float(_p) if _p is not None else float(preis or 0.0)


def preise_ohne_andere_eigene(buch, seite, eigene, diese):
    """(emm1636, Nutzer 24.12.2026: "also ja") EIGENE ORDERS SIND KEINE
    KONKURRENZ: die Preise einer Buchseite ("sell"/"buy") ohne die ANDEREN
    eigenen Orders; `diese` selbst bleibt drin (steht sie vorn, ist sie
    weiter "top"). -> (Preise, Preise der anderen eigenen).

    `eigene` = order_ids der eigenen Orders DIESER Seite, aller Charaktere.
    Je eigener Order faellt genau EIN Eintrag mit ihrem Preis weg: das Buch
    fuehrt jede Order einzeln, und ein Fremder mit demselben Preis bleibt
    Konkurrenz. Was nicht im Buch steht, nimmt nichts weg."""
    preise = [float(_x[0]) for _x in ((buch or {}).get(seite) or [])]
    ids = (buch or {}).get("ids") or {}
    andere = []
    for _o in (eigene or ()):
        _p = ids.get(_o)
        if _p is None or str(_o) == str(diese):
            continue
        if float(_p) in preise:
            preise.remove(float(_p))
            andere.append(float(_p))
    return preise, andere


def reservierung_fragen(eintrag, multi_von=None):
    """Beim SPEICHERN reservieren? (emm315; seit emm1756, 27.12.2026, ohne
    Frage - der Name stammt von der frueheren Rueckfrage.)

    Nutzer 01.10.2026: "Dafuer muss nicht gefragt werden, nachdem wir einen
    Bauplan schliessen/speichern OHNE zu freezen, dann gibt's auch nichts zu
    reservieren." Gefragt wird nur, wenn der Plan EINGEFROREN ist, noch
    nicht reserviert, etwas zu reservieren hat und kein Mitglied eines
    Multi-Bauplans ist (dort reserviert das Buendel). ERSETZT "jedes
    Speichern fragt" (30.09.2026)."""
    e = eintrag or {}
    return bool(e.get("frozen") and not e.get("reserve")
                and e.get("reserve_map") and not multi_von)


def verlinkte_struktur_ids(settings):
    """Die Bau-Strukturen, die mit einer ECHTEN Struktur im Spiel verlinkt
    sind (`link_structure_id`), in der Reihenfolge der Einstellungen, ohne
    Doppelte.

    EINE STELLE (emm490): der Bestands-Abruf von "Build from stock" fragt
    danach, wo er ueberhaupt suchen soll, und die Bau-Leiste laesst den
    Strukturen-Knopf blinken, solange die Liste leer ist. Zwei Kopien
    waeren zwei Wahrheiten - eine angelegte, aber nicht verlinkte Struktur
    zaehlt hier NICHT: ohne Verlinkung kennt Eve MoMa ihren Hangar nicht."""
    out = []
    for bs in ((settings or {}).get("bau_structures") or []):
        sid = (bs or {}).get("link_structure_id")
        if sid and int(sid) not in out:
            out.append(int(sid))
    return out


def gebuehren_schluessel_fuer_ort(ort_id):
    """Ort einer eigenen Order -> Schluessel fuer `_fees_for_hub` (emm1321):
    Spielerstruktur -> ("struct", id) (dort gilt die Broker Fee der Struktur
    samt SCC-Zuschlag, nicht die Skill-Gebuehr einer NPC-Station); NPC-
    Station, die als Hub bekannt ist (fest oder zusaetzlich) -> ihr
    Schluessel; alles andere -> None (der Aufrufer bleibt dann bei seinen
    bisherigen Gebuehren). Rein."""
    from .. import hubs as _hubs
    try:
        _n = int(ort_id)
    except (TypeError, ValueError):
        return None
    if _n >= 1_000_000_000_000:
        return ("struct", _n)
    _h = _hubs.aufloesen(_n) if _n >= _hubs.STATION_AB else None
    return _h[0] if _h is not None else None


def hub_ort_id(hub_daten):
    """Ort-Nummer des gewaehlten Hubs (emm313): Struktur-Hub = structure_id
    (die Hub-Box traegt dort ein dict), NPC-Hub = Station aus hubs.NPC_HUBS
    (die Hub-Box traegt die Region). None, wenn nicht bestimmbar."""
    from .. import hubs as _hubs
    if isinstance(hub_daten, dict):
        try:
            return int(hub_daten.get("structure_id") or 0) or None
        except (TypeError, ValueError):
            return None
    try:
        _reg = int(hub_daten)
    except (TypeError, ValueError):
        return None
    # Hub-Nummer (emm952): Region eines festen Hubs oder Stations-Nummer.
    _h952 = _hubs.aufloesen(_reg)
    return int(_h952[3]) if _h952 is not None else None


def standort_am_hub(ort, hub_id):
    """Steht der Charakter am Hub? (emm313, Nutzer 01.10.2026: Meldung,
    wenn der Trading-Charakter woanders ist als der gewaehlte Hub.)
    True = angedockt genau dort; False = woanders (auch: im All, selbst im
    Hub-System - Orders gehen dorthin, wo man angedockt ist); None = nicht
    zu sagen (kein Standort oder kein Hub) - dann KEINE Meldung."""
    if not ort or not hub_id:
        return None
    _hier = ort.get("structure_id") or ort.get("station_id")
    try:
        return bool(_hier) and int(_hier) == int(hub_id)
    except (TypeError, ValueError):
        return None


def job_fragen_gruppieren(offen, prio):
    """Zeilen fuer "Which build plan do these jobs belong to?" (emm312).

    Nutzer 01.10.2026: "es kommen enorm viele Fragen" - 4x Item 16679, 2x
    16678 ... je EIN Job eine Zeile, alle schon per Bau-Prioritaet demselben
    Plan gegeben. Prioritaets-Jobs (`prio`) desselben Items und desselben
    Plans werden deshalb EINE Zeile (Runs summiert, eine Antwort fuer alle).
    NICHT zugeordnete (`offen`) bleiben je Job eine Zeile: dort kann jeder
    Job zu einem anderen Plan gehoeren.
    Rueckgabe: [{type_id, runs, job_ids, ts_von, ts_bis, laeuft, prio_plan,
    kandidaten}] - offene zuerst, dann die Gruppen in Reihenfolge des
    ersten Auftretens."""
    def _ts(_f):
        try:
            return float(_f.get("fertig_ts"))
        except (TypeError, ValueError):
            return None
    zeilen = []
    for _f in (offen or []):
        zeilen.append({"type_id": int(_f["type_id"]),
                       "runs": int(_f.get("runs") or 0),
                       "job_ids": [int(_f["job_id"])],
                       "ts_von": _ts(_f), "ts_bis": _ts(_f),
                       "laeuft": bool(_f.get("laeuft")),
                       "prio_plan": _f.get("prio_plan"),
                       "name": _f.get("name"),
                       "kandidaten": list(_f.get("kandidaten") or [])})
    gruppen = {}
    for _f in (prio or []):
        _k = (int(_f["type_id"]), str(_f.get("prio_plan")), bool(_f.get("laeuft")))
        _z = gruppen.get(_k)
        if _z is None:
            _z = gruppen[_k] = {"type_id": int(_f["type_id"]), "runs": 0,
                                "job_ids": [], "ts_von": None, "ts_bis": None,
                                "laeuft": bool(_f.get("laeuft")),
                                "prio_plan": _f.get("prio_plan"),
                                "name": _f.get("name"),
                                "kandidaten": list(_f.get("kandidaten") or [])}
            zeilen.append(_z)
        _z["runs"] += int(_f.get("runs") or 0)
        _z["job_ids"].append(int(_f["job_id"]))
        _t = _ts(_f)
        if _t is not None:
            _z["ts_von"] = _t if _z["ts_von"] is None else min(_z["ts_von"], _t)
            _z["ts_bis"] = _t if _z["ts_bis"] is None else max(_z["ts_bis"], _t)
    return zeilen


def ist_platzhalter_name(name):
    """"#26378" ist KEIN Name, sondern der Ersatz, wenn keiner da war (Nutzer
    30.09.2026: "nur Nummern ... und dann kommen sie auch so in den
    Runplaner"). Wer Namen sammelt, darf so etwas nicht als bekannt merken -
    sonst holt ihn niemand mehr nach."""
    _s = str(name or "").strip()
    return not _s or (_s.startswith("#") and _s[1:].isdigit())


def plaene_bau_items(plaene):
    """WAS BAUEN DIE OFFENEN BAUPLAENE? (emm1377, Nutzer 12.12.2026: "in my
    Blueprints einen knopf der alle Blueprints ausblenden soll, die ich
    gerade in aktiven Bauplaenen offen habe, also gefrorene und nicht
    gefrorene ... Archivierte sollen nicht zaehlen, abgeschlossene auch
    nicht"). -> {type_id der Produkte}.

    `plaene` = settings["bau_saved_plans"]. Archivierte Plaene stehen dort
    nicht (sie liegen in bauplan_archiv.json); abgeschlossene (`done_manual`)
    werden uebersprungen. Je Plan EINE Quelle, dieselbe wie ueberall
    (`plan_baut_items`): Bau-Runs des Schnappschusses, ohne Schnappschuss
    die gespeicherten Zuteilungen des Run planners - aber OHNE den Rueckfall
    auf die reserve_map (die nennt auch Gekauftes). Traegt ein Plan keins
    von beidem (nie gerechnet), zaehlen wenigstens seine Endprodukte."""
    raus = set()
    for p in (plaene or []):
        if not isinstance(p, dict) or p.get("done_manual"):   # emm1377
            continue
        eigene = {int(x) for x in MainWindowHelpers.plan_baut_items(
            p, reserve_rueckfall=False) if int(x) > 0}
        if not eigene:
            for e in (p.get("enden") or []):
                try:
                    eigene.add(int(e[0]))
                except (TypeError, ValueError, IndexError):
                    continue
            try:
                eigene.add(int(p.get("type_id") or 0))
            except (TypeError, ValueError):
                pass
            eigene = {x for x in eigene if x > 0}
        raus |= eigene
    return raus


def corp_bp_ort(b, loc_names=None):
    """Ort-Spalte einer Corp-Blaupause: "<Corp> · Corp hangar N" bzw.
    "<Corp> · several hangars". None fuer eine Charakter-Blaupause. Die
    location_id einer Corp-Blaupause ist das BUERO (ein Item), kein Ort mit
    Namen - ohne Assets-Abruf nicht aufloesbar; deshalb nennt die Zeile Corp
    und Hangar statt "#<Nummer>"."""
    from ..sprache import t as _txt
    _corp = (b or {}).get("_corp_name")
    if not _corp:
        return None
    if b.get("_ort_gemischt"):
        return _txt("{corp} · several hangars").format(corp=_corp)
    _div = int(b.get("division") or 0)
    if _div:
        return _txt("{corp} · Corp hangar {n}").format(corp=_corp, n=_div)
    return str(_corp)


def corp_bp_hinweis(cb):
    """Kurzer Zusatz fuer die Statuszeile von My Blueprints aus dem Ergebnis
    von `_corp_blaupausen`: wie viele Corp-Blaupausen aus welcher Corp, und
    beim Namen, warum eine Corp fehlt (neu verlinken, keine Director-Rolle,
    Abruf gescheitert, kein Hangar gewaehlt). Leer, wenn der Corp-Schalter
    aus ist - dann gibt es nichts zu sagen."""
    from ..sprache import t as _txt
    cb = cb or {}
    if not cb.get("aktiv"):
        return ""
    if cb.get("keine_division"):
        return _txt("Corp blueprints: no corp hangar selected in the settings")
    teile = []
    _corps = [str(c.get("name")) for c in (cb.get("corps") or []) if c.get("name")]
    if _corps:
        _n = sum(int(b.get("quantity", 1) or 1) for b in (cb.get("blueprints") or []))
        teile.append(_txt("{n} corp blueprint(s) from {corps}").format(
            n=_n, corps=", ".join(_corps)))
    if cb.get("relink"):
        teile.append(_txt("re-link for corp access: {names}").format(
            names=", ".join(str(x) for x in cb["relink"])))
    if cb.get("ohne_rolle"):
        teile.append(_txt("no Director role in: {corps}").format(
            corps=", ".join(str(x) for x in cb["ohne_rolle"])))
    teile.extend(str(x) for x in (cb.get("failed") or []))
    return " · ".join(teile)


def vorstufen_erledigt(build_runs, build_mats, erledigt):
    """Vorstufen, die NICHT MEHR GEBRAUCHT werden: {type_id: Plan-Runs}.

    NUTZER 28.09.2026 (Multiplan 1, Phenolic Composites): "wie kann ich mehr
    Composite Reactions brauchen ... ich habe schon alle Komponenten, die
    ich benoetige?" Gemessen: 36 von 40 Runs geliefert, und ALLE Verbraucher
    im Plan (Quantum Microprocessor, Fusion Thruster, Magpulse Thruster) waren
    fertig - den Rest hatte der Hangar gedeckt. Das Werkzeug zeigte trotzdem
    4 offene Runs und rechnete ihr Material in die Einkaufsliste.

    REGEL: ein Bau-Item, von dem JEDER Verbraucher im Plan erledigt ist
    (geliefert, laufend oder abgehakt - `erledigt` >= Plan-Runs), wird
    selbst nicht mehr gebraucht. Weiter nach unten (die Vorstufe der
    Vorstufe), bis sich nichts mehr aendert. Items OHNE Verbraucher im Plan
    (das Endprodukt, die Buendel-Enden) faellt die Regel nie an - dort gibt
    es nichts, woran sie sich halten koennte. Ein einziger offener
    Verbraucher haelt die Vorstufe offen (Regel 3).

    Rein und ohne Fenster pruefbar. Schluessel werden als int gelesen.
    """
    runs = {}
    for _t, _r in (build_runs or {}).items():
        try:
            if int(_r or 0) > 0:
                runs[int(_t)] = int(_r)
        except (TypeError, ValueError):
            continue
    verbraucher = {}
    for _c, _mats in (build_mats or {}).items():
        try:
            _c = int(_c)
        except (TypeError, ValueError):
            continue
        if _c not in runs:
            continue
        for _m in (_mats or []):
            try:
                _mid = int(_m[0])
            except (TypeError, ValueError, IndexError):
                continue
            if _mid in runs and _mid != _c:
                verbraucher.setdefault(_mid, set()).add(_c)
    _erl = {}
    for _t, _n in (erledigt or {}).items():
        try:
            _erl[int(_t)] = int(_n or 0)
        except (TypeError, ValueError):
            continue
    fertig = {t for t, r in runs.items() if _erl.get(t, 0) >= r}
    neu = {}
    geaendert = True
    while geaendert:
        geaendert = False
        for _t, _vs in verbraucher.items():
            if _t in fertig or not _vs:
                continue
            if all(_v in fertig for _v in _vs):
                fertig.add(_t)
                neu[_t] = runs[_t]
                geaendert = True
    return neu


def vorstufen_ins_budget(rest_budget, plan_runs, build_mats, erledigt, schon_fertig=()):
    """Runplaner-Budget {type_id: erledigte Runs} um die Vorstufen-Regel
    ergaenzen - gibt eine NEUE Karte zurueck.

    NUTZER 28.09.2026, nach emm259: "die 4 Runs sind immer noch da".
    GEMESSEN (planer_diagnose, Abschnitt VORSTUFEN-REGEL): Phenolic 40/40
    erledigt, alle drei Verbraucher fertig - und trotzdem "erkannt: 0". Die
    Regel lieferte nur NEU erkannte Items; Phenolic stand in `erledigt`
    aber schon auf 40, weil `_rest_geliefert_jetzt` die Regel selbst
    anwendet. Das Budget des Runplaners (nur ESI: 36) wurde darum nie
    angehoben. Jetzt zaehlt jedes Item, das die Regel hier ODER dort
    (`schon_fertig` = `_bd_vorstufen_fertig`) als nicht mehr gebraucht
    fuehrt; es bekommt seine vollen Plan-Runs.
    """
    out = dict(rest_budget or {})
    try:
        _neu = set(vorstufen_erledigt(plan_runs, build_mats, erledigt))
    except Exception:
        _neu = set()
    for _t in _neu | {int(x) for x in (schon_fertig or ())}:
        if _t in out:
            out[_t] = max(int(out.get(_t, 0) or 0),
                          int((plan_runs or {}).get(_t, 0) or 0))
    return out


def bestand_deckt_runs(build_runs, build_mats, build_made, geliefert,
                       bestand, enden=(), regel=None):
    """ANTEILIGE Vorstufen-Regel (emm514, Nutzer 11.10.2026: "es ist zu
    100% klar, dass der Bauplan diese Fuelblocks nicht mehr braucht" -
    er hatte Helium Fuel Blocks ZUGEKAUFT und die Reaktionen gestartet,
    der eingefrorene Plan verlangte trotzdem alle 202 Fuel-Runs, weil die
    Run-Zahl aus dem Schnappschuss kommt und der Zukauf sie nie senkte).

    {type_id: ZUSAETZLICH gedeckte Runs} fuer Bau-Items, deren noch offene
    VERBRAUCHER weniger brauchen, als die offenen eigenen Runs plus der
    heutige Bestand des Erzeugnisses hergeben:

        bedarf  = Summe je Verbraucher v: ceil(offene_runs(v) x Menge je
                  Run) - Brutto aus build_mats, AUFgerundet je Verbraucher
                  (Regel 3)
        noetig  = ceil(max(0, bedarf - bestand[t]) / Stueck je Run)
        gedeckt = max(0, offene eigene Runs - noetig)

    SICHERUNGEN (jede aus einer benannten Gefahr):
      * Stueck je Run = build_made[t] / build_runs[t] - fehlt eines davon,
        wird NICHTS behauptet (Regel 1).
      * `bestand` liefert der AUFRUFER als den fuer DIESEN Plan zaehlenden
        Hangar-Bestand OHNE Pipeline (der EIGENE Ofen zaehlt, emm1806:
        `_bestand_fuer_deckung`) und OHNE den Verbrauch seit dem
        ESI-Bestandsstand (lag_verbrauch) - sonst zaehlte der Output
        laufender Jobs doppelt (die Runs gelten schon als erledigt) bzw.
        schon gefressenes Material noch als da.
      * ENDEN nie (auch Enden, die Zutat eines anderen Endes sind,
        emm432): die Stueckzahl will der Nutzer wirklich bauen.
      * Items ohne Verbraucher im Plan nie (Endprodukt-Schutz wie
        `vorstufen_erledigt`).
      * Die offenen Runs der Verbraucher kommen aus `geliefert` (ESI +
        Haken + Vorstufen-Regel), NIE aus der eigenen Senkung - keine
        Iteration, eine Kaskade rechnet sich hoechstens zu VORSICHTIG.
      * Das Ergebnis kann einen Rest nur SENKEN, nie erhoehen
        (gedeckt >= 0, geliefert + gedeckt <= Plan-Runs).

    Rein und ohne Fenster pruefbar. Rueckgabe nur Eintraege > 0.

    `regel` = plan["mengen_regel"] (emm1186): rechnet der Plan je JOB, ist
    der Bedarf der offenen Verbraucher-Runs `industry.menge_fuer_runs`
    (ein Job + Reserve) statt des Anteils - der Anteil waere zu klein und
    erklaerte zu viele Vorstufen-Runs fuer gedeckt. Ohne `regel` unveraendert.
    """
    import math as _math
    from ..industry import menge_fuer_runs as _mfr1186
    runs = {}
    for _t, _r in (build_runs or {}).items():
        try:
            if int(_r or 0) > 0:
                runs[int(_t)] = int(_r)
        except (TypeError, ValueError):
            continue
    _erl = {}
    for _t, _n in (geliefert or {}).items():
        try:
            _erl[int(_t)] = int(_n or 0)
        except (TypeError, ValueError):
            continue
    _enden = set()
    for _t in (enden or ()):
        try:
            _enden.add(int(_t))
        except (TypeError, ValueError):
            continue
    # Brutto-Bedarf je Vorstufe aus den OFFENEN Runs ihrer Verbraucher.
    bedarf = {}
    hat_verbraucher = set()
    for _c, _mats in (build_mats or {}).items():
        try:
            _c = int(_c)
        except (TypeError, ValueError):
            continue
        _r_c = runs.get(_c, 0)
        if _r_c <= 0:
            continue
        _offen_c = max(0, _r_c - min(_erl.get(_c, 0), _r_c))
        for _m in (_mats or []):
            try:
                _mid, _q = int(_m[0]), int(_m[1])
            except (TypeError, ValueError, IndexError):
                continue
            if _mid not in runs or _mid == _c:
                continue
            hat_verbraucher.add(_mid)
            if _offen_c > 0 and _q > 0:
                # je Verbraucher AUFgerundet (krumme Je-Run-Mengen, Regel 3)
                _b1186 = (_mfr1186(regel, _c, _mid, _offen_c)
                          if regel else None)
                if _b1186 is None:
                    _b1186 = _math.ceil(_offen_c * _q / _r_c)
                bedarf[_mid] = bedarf.get(_mid, 0) + int(_b1186)
    out = {}
    for _t in hat_verbraucher:
        if _t in _enden:
            continue
        _r_t = runs[_t]
        try:
            _made = int((build_made or {}).get(_t)
                        or (build_made or {}).get(str(_t)) or 0)
        except (TypeError, ValueError):
            _made = 0
        if _made <= 0:
            continue                      # Stueck je Run unbekannt -> nichts
        _out_je_run = _made / _r_t
        _offen_t = max(0, _r_t - min(_erl.get(_t, 0), _r_t))
        if _offen_t <= 0:
            continue
        try:
            _best = max(0, int((bestand or {}).get(_t, 0) or 0))
        except (TypeError, ValueError):
            _best = 0
        _noetig = _math.ceil(max(0, bedarf.get(_t, 0) - _best) / _out_je_run)
        _gedeckt = _offen_t - _noetig
        if _gedeckt > 0:
            out[_t] = int(_gedeckt)
    return out


def jobs_gehen_auf(rest, jobs, darf, schritte=20000):
    """ALLE JOBS ZUSAMMEN FUELLEN ALLE PLAENE GENAU (emm1859) -> {job: plan}
    oder {}.

    Nutzer 29.12.2026: "hast du es generell behoben was passiert ist oder nur
    den aktuellen fall?" - gemessen: nur einen Teil. Wer in welchen Plan
    gehoert, ist oft nicht zu sehen. Decken die offenen Jobs aber zusammen
    GENAU, was alle Plaene noch bauen muessen, ist es egal: danach fehlt
    keinem Plan mehr etwas, gleich welcher Job wem gehoert.

    `rest` {plan: offene Runs}, `jobs` [(job_id, Runs)], `darf(job, plan)`.
    Grosse Jobs zuerst; nach `schritte` Versuchen aufgeben (dann bleibt es
    bei der Frage). Rein."""
    offen = {p: int(n) for p, n in rest.items() if int(n) > 0}
    if not jobs or sum(offen.values()) != sum(n for _, n in jobs):
        return {}
    js = sorted(jobs, key=lambda x: (-x[1], x[0]))
    aus, zahl = {}, [0]

    def _setze(i):
        if i == len(js):
            return True
        zahl[0] += 1
        if zahl[0] > schritte:
            return False
        j, n = js[i]
        for p in offen:
            if offen[p] < n or not darf(j, p):
                continue
            offen[p] -= n
            aus[j] = p
            if _setze(i + 1):
                return True
            offen[p] += n
            del aus[j]
        return False
    return aus if _setze(0) else {}


def signatur_zuteilen(jobs, plaene, vergeben, ist_reaktion):
    """RUN-ZAHL ENTSCHEIDET (emm430, Nutzer 05.10.2026: "muss es ueberhaupt
    gefragt werden ... gefragt werden muss nur, wenn ein Plan existiert, der
    auch genau dieselbe Anzahl Runs machen muss vom selben Item").

    Je noch NIEMANDEM gehoerendem Job: welche offenen, eingefrorenen Plaene
    haben fuer sein Item GENAU so viele Runs offen, wie der Job hat?
      * genau EINER  -> der Job gehoert ihm (gespeichert als "signatur");
      * ZWEI ODER MEHR -> echte Mehrdeutigkeit, NICHT verteilen - der Job
        kommt in die Frage (und die Prioritaet laesst ihn liegen);
      * keiner       -> nichts; danach verteilt die Prioritaet still.
    Dieselben Regeln wie `prio_jobs_zuteilen`: Format von `plaene`/`jobs`,
    nur Jobs nach dem Einfrieren des Plans, Aktivitaet passend zum Item,
    aelteste zuerst, ein vergebener Job senkt den Rest fuer die naechsten.
    Rein. Rueckgabe ({job_id: plan_id}, {job_id mehrdeutig}).
    """
    rest = {}
    for p in plaene or []:
        _b = p.get("belegt") or {}
        rest[p["id"]] = {int(t): max(0, int(r or 0) - int(_b.get(int(t), 0) or 0))
                         for t, r in (p.get("runs") or {}).items()}
    _verg = set()
    for _j in (vergeben or ()):
        try:
            _verg.add(int(_j))
        except (TypeError, ValueError):
            continue
    verteilt, mehrdeutig = {}, set()
    for j in sorted([j for j in (jobs or []) if j.get("job_id") is not None],
                    key=lambda j: (float(j.get("_ts") or 0.0),
                                   int(j.get("job_id") or 0))):
        try:
            jid = int(j["job_id"])
            tid = int(j.get("product_type_id") or 0)
            n = int(j.get("runs") or 0)
        except (TypeError, ValueError):
            continue
        if jid in _verg or n <= 0 or j.get("_ts") is None:
            continue
        _act = j.get("activity_id")
        if ist_reaktion(tid):
            if _act not in (9, 11):
                continue
        elif _act != 1:
            continue
        treffer = [p["id"] for p in (plaene or [])
                   if float(j["_ts"]) >= float(p.get("seit") or 0.0)
                   and jid not in (p.get("drin") or ())          # emm1647
                   and rest[p["id"]].get(tid, 0) == n]
        if len(treffer) == 1:
            verteilt[jid] = treffer[0]
            rest[treffer[0]][tid] = 0
        elif len(treffer) > 1:
            mehrdeutig.add(jid)
    # (emm1859) GEHEN DIE UEBRIGEN JOBS ZUSAMMEN GENAU AUF? Dann braucht es
    # keine Frage mehr - s. `jobs_gehen_auf`.
    uebrig = {}
    for j, tid, n in _offene_jobs1859(jobs, _verg | set(verteilt),
                                      ist_reaktion):
        uebrig.setdefault(tid, []).append((j, n))
    _pl1859 = {p["id"]: p for p in (plaene or [])}
    for tid, js in uebrig.items():
        _j1859 = {int(j["job_id"]): j for j, _ in js}
        neu = jobs_gehen_auf(
            {p: r.get(tid, 0) for p, r in rest.items()},
            [(i, int(j.get("runs") or 0)) for i, j in _j1859.items()],
            lambda i, p: _job_darf1859(_j1859[i], _pl1859[p]))
        for i, p in neu.items():
            verteilt[i] = p
            rest[p][tid] = 0
            mehrdeutig.discard(i)
    return verteilt, mehrdeutig


def _job_darf1859(j, plan):
    """Kann dieser Job fuer diesen Plan gelaufen sein (nach dem Einfrieren,
    nicht schon im eingefrorenen Bestand)?"""
    return (float(j["_ts"]) >= float(plan.get("seit") or 0.0)
            and int(j["job_id"]) not in (plan.get("drin") or ()))


def _offene_jobs1859(jobs, vergeben, ist_reaktion):
    """[(Job, Item, Runs)] - noch niemandem gehoerend, Aktivitaet passt."""
    verg = {int(v) for v in (vergeben or ())}
    aus, da = [], set()
    for j in jobs or []:
        try:
            jid, tid = int(j["job_id"]), int(j.get("product_type_id") or 0)
            n = int(j.get("runs") or 0)
            float(j["_ts"])
        except (KeyError, TypeError, ValueError):
            continue
        if jid in verg or jid in da or n <= 0:
            continue
        if (j.get("activity_id") not in (9, 11) if ist_reaktion(tid)
                else j.get("activity_id") != 1):
            continue
        da.add(jid)
        aus.append((j, tid, n))
    return aus


def nachlauf_ziel(plan_runs, belegt, nachlauf):
    """{tid: Runs}, die ein Plan INSGESAMT braucht, wo der Run planner mehr
    verlangt als geplant ("+8 to run"). Rein (emm1857)."""
    aus = {}
    for t, n in (nachlauf or {}).items():
        t, n = int(t), int(n or 0)
        if n > 0 and int((plan_runs or {}).get(t, 0) or 0) > 0:
            aus[t] = max(int(plan_runs[t]), int((belegt or {}).get(t, 0) or 0)) + n
    return aus


def prio_zuruecknehmen(jobs, plaene, prio, vergeben, ist_reaktion):
    """STILLE ZUORDNUNGEN, DIE EIN SPAETERER JOB WIDERLEGT (emm1857).

    Nutzer 29.12.2026: "ich habe fuer den Buildplan 2 viele inventions
    gestartet, jetzt will die Einkaufsliste ploetzlich wieder Material ... das
    muss ein fehler sein". GEMESSEN: er startete 8 Runs Helium Fuel Block fuer
    Plan 1 (dessen Nachlauf, "+8 to run") und 393 fuer Plan 2 - genau dessen
    Zeile. Die 8 gingen still an Plan 2 (Plan 1 galt als fertig), dort waren
    nur noch 385 offen, der 393er passte nirgends und blieb ohne Plan: sein
    Material war verbraucht, der Bedarf blieb stehen.

    Regel: passt ein noch nicht vergebener Job in KEINEN Plan, aber GENAU in
    einen, sobald dort EIN kleinerer still (Quelle "prioritaet") verteilter
    Job desselben Items wegfaellt, dann war dessen Zuordnung geraten und
    falsch. Klick, Eindeutigkeit, Run-Zahl und die Antwort des Nutzers werden
    nie angetastet. `prio` wie `store.job_zuordnung_mit_quelle`.
    -> {job_id: Eintrag} zum Freigeben. Rein."""
    rest = {p["id"]: {int(t): max(0, int(r or 0) - int(
                (p.get("belegt") or {}).get(int(t), 0) or 0))
                for t, r in (p.get("runs") or {}).items()}
            for p in (plaene or [])}
    verg = {int(j) for j in (vergeben or ())}
    aus = {}
    for j in jobs or []:
        try:
            jid, tid = int(j["job_id"]), int(j.get("product_type_id") or 0)
            n, ts = int(j.get("runs") or 0), float(j["_ts"])
        except (KeyError, TypeError, ValueError):
            continue
        if jid in verg or n <= 0 or (j.get("activity_id") not in (9, 11)
                                     if ist_reaktion(tid)
                                     else j.get("activity_id") != 1):
            continue
        moeglich = [p for p in (plaene or [])
                    if ts >= float(p.get("seit") or 0.0)
                    and jid not in (p.get("drin") or ())
                    and tid in rest[p["id"]]]
        if any(rest[p["id"]][tid] >= n for p in moeglich):
            continue
        treffer = []
        for p in moeglich:
            weg = [q for q, e in sorted((prio or {}).items())
                   if q not in aus and str(e.get("plan_id")) == str(p["id"])
                   and int(e.get("type_id") or 0) == tid
                   and int(e.get("runs") or 0) < n
                   and int(e.get("runs") or 0) == n - rest[p["id"]][tid]]
            if weg:
                treffer.append((p["id"], weg[0]))
        if len(treffer) == 1:
            pid, q = treffer[0]
            aus[int(q)] = prio[q]
            rest[pid][tid] = 0
            verg.add(jid)
    # (emm1859) Auch wenn erst ALLE stillen Jobs eines Items zusammen mit den
    # offenen genau aufgehen, waren die stillen geraten: freigeben - die
    # Run-Zahl-Stufe verteilt sie gleich neu.
    _pl1859 = {p["id"]: p for p in (plaene or [])}
    je = {}
    for j, tid, n in _offene_jobs1859(jobs, verg, ist_reaktion):
        je.setdefault(tid, []).append(j)
    for tid, js in je.items():
        frei = {p: r.get(tid, 0) for p, r in rest.items()}
        zuviel = {p["id"]: max(0, int((p.get("belegt") or {}).get(tid, 0) or 0)
                               - int((p.get("runs") or {}).get(tid, 0) or 0))
                  for p in (plaene or [])}
        alle = {int(j["job_id"]): j for j in js}
        if jobs_gehen_auf(frei, [(i, int(j["runs"])) for i, j in alle.items()],
                          lambda i, p: _job_darf1859(alle[i], _pl1859[p])):
            continue                     # geht auch ohne Freigeben auf
        still = {}
        for q, e in (prio or {}).items():
            pid = next((p for p in frei if str(p) == str(e.get("plan_id"))),
                       None)
            if (int(q) in aus or pid is None
                    or int(e.get("type_id") or 0) != tid):
                continue
            still[int(q)] = e
            frei[pid] += int(e.get("runs") or 0)
            alle[int(q)] = {"job_id": int(q), "runs": e.get("runs"),
                            "_ts": e.get("ts") or 0.0}
        frei = {p: max(0, n - zuviel.get(p, 0)) for p, n in frei.items()}
        if still and jobs_gehen_auf(
                frei, [(i, int(j["runs"] or 0)) for i, j in alle.items()],
                lambda i, p: _job_darf1859(alle[i], _pl1859[p])):
            aus.update(still)
    return aus


def prio_jobs_zuteilen(jobs, plaene, vergeben, ist_reaktion):
    """Strittige, noch NIEMANDEM zugeordnete gelieferte Jobs nach BAU-
    PRIORITAET verteilen (Nutzer-Entscheid 28.09.2026, Kartenreihenfolge).

    `plaene` in Rang-Folge: [{"id", "runs": {tid: Plan-Runs},
    "seit": Einfrier-Zeitpunkt, "belegt": {tid: schon belegte Runs}}].
    `jobs`: gelieferte Jobs mit `job_id`, `product_type_id`, `runs`,
    `activity_id`, `_ts` (Fertig-Zeitpunkt). `vergeben`: job_ids, die schon
    in `job_zuordnung` stehen (Klick, eindeutig, deine Antwort - auch "zu
    keinem") - die bleiben unangetastet. `ist_reaktion(tid)` sagt, ob das
    Item per Reaktion (9/11) oder Fertigung (1) entsteht.

    Aelteste Jobs zuerst; jeder Plan bekommt hoechstens seine offenen Runs
    (Plan - belegt), nur Jobs, die NACH seinem Einfrieren fertig wurden.
    GANZE JOBS (28.09.2026, weil die Zuordnung jetzt GESPEICHERT wird und
    ein Job nur einem Plan gehoeren kann): ein Job geht an den ersten Plan
    in der Rangfolge, in den er ganz passt; passt er nirgends ganz, bleibt
    er eine offene Frage. Rueckgabe ({plan_id: {tid: Runs}},
    {job_id: plan_id}).
    """
    rest = {}
    for p in plaene or []:
        _b = p.get("belegt") or {}
        rest[p["id"]] = {int(t): max(0, int(r or 0) - int(_b.get(int(t), 0) or 0))
                         for t, r in (p.get("runs") or {}).items()}
    out = {p["id"]: {} for p in (plaene or [])}
    verteilt = {}
    _verg = set()
    for _j in (vergeben or ()):
        try:
            _verg.add(int(_j))
        except (TypeError, ValueError):
            continue

    def _schluessel(j):
        return (float(j.get("_ts") or 0.0), int(j.get("job_id") or 0))
    for j in sorted([j for j in (jobs or []) if j.get("job_id") is not None],
                    key=_schluessel):
        try:
            jid = int(j["job_id"])
            tid = int(j.get("product_type_id") or 0)
            n = int(j.get("runs") or 0)
        except (TypeError, ValueError):
            continue
        if jid in _verg or n <= 0 or j.get("_ts") is None:
            continue
        _act = j.get("activity_id")
        if ist_reaktion(tid):
            if _act not in (9, 11):
                continue
        elif _act != 1:
            continue
        # NUR BEI EINDEUTIGKEIT ZUORDNEN (emm792, Audit 31.10.2026,
        # KRITISCH "stille Prio-Fehlzuordnung"): passt der Job in MEHRERE
        # Plaene, ist die Rangfolge nur eine Vermutung - der Nutzer baut
        # ausdruecklich "kreuz und quer, ohne sich an die Runs zu halten".
        # 7 Runs fuer Plan #2 gebaut landeten still bei Rang 1, der
        # daraufhin unverbrauchte Zutaten freigab (nachgestellt,
        # repro.py F3). Jetzt: genau EIN Kandidat -> zuordnen wie bisher;
        # mehrere -> Job bleibt unvergeben und laeuft in den Frage-Dialog
        # (offene_job_fragen), wie es der Nutzer-Entscheid vom 24.09.2026
        # ("einmal fragen und die Antwort an der job_id merken") vorsieht.
        _kand = [p for p in (plaene or [])
                 if float(j["_ts"]) >= float(p.get("seit") or 0.0)
                 and jid not in (p.get("drin") or ())            # emm1647
                 and rest[p["id"]].get(tid, 0) >= n]
        if len(_kand) != 1:
            continue
        p = _kand[0]
        out[p["id"]][tid] = out[p["id"]].get(tid, 0) + n
        rest[p["id"]][tid] = rest[p["id"]][tid] - n
        verteilt[jid] = p["id"]
    return out, verteilt


# ---------------------------------------------------------------------------
# MULTIPLAN-VORSCHLAG (Nutzer 30.09.2026: "T1-Plan -> nur T1-Vorschlaege, T2-
# Plan -> nur T2, nur Blaupausen, die wir haben, lohnenswert, und sie duerfen
# die Marge nicht nach unten ziehen, nur erhoehen oder gleich halten").
def vorschlag_tech(meta):
    """Tech-Stufe aus meta_group_id: 2 -> "T2", 14 -> "T3", sonst "T1"."""
    try:
        m = int(meta) if meta is not None else 0
    except (TypeError, ValueError):
        m = 0
    return "T2" if m == 2 else ("T3" if m == 14 else "T1")


def vorschlag_kandidaten(econ, techs, vorhanden, plan_marge):
    """Kandidaten aus der Wirtschaftlichkeit von My Blueprints.

    `econ` = {bp_type: entry} (entry: category, meta, product_id, cost_unit,
    profit, isk_h, opt_qty); `techs` = Tech-Stufen der Plan-Enden;
    `vorhanden` = Produkte, die schon im Plan sind; `plan_marge` = Marge des
    Plans in % (Gewinn / Kosten) oder None.
    Nur Endprodukte mit Gewinn > 0, passender Tech-Stufe und eigener Marge
    >= Plan-Marge: dann kann die Buendel-Marge (Summe Gewinn / Summe Kosten)
    rechnerisch nicht sinken. Sortiert nach Marge absteigend."""
    out, gesehen = [], set()
    vorhanden = {int(x) for x in (vorhanden or ())}
    for bp, e in (econ or {}).items():
        pid = e.get("product_id")
        cost, prof = e.get("cost_unit"), e.get("profit")
        if pid is None or cost is None or prof is None:
            continue
        if e.get("category") != "end" or float(cost) <= 0 or float(prof) <= 0:
            continue
        if int(pid) in vorhanden or int(pid) in gesehen:
            continue
        if vorschlag_tech(e.get("meta")) not in set(techs or ()):
            continue
        marge = float(prof) / float(cost) * 100.0
        if plan_marge is not None and marge < float(plan_marge):
            continue
        gesehen.add(int(pid))
        out.append({"bp": bp, "tid": int(pid), "marge": marge,
                    "profit": float(prof), "cost": float(cost),
                    "isk_h": e.get("isk_h"), "opt_qty": e.get("opt_qty")})
    out.sort(key=lambda x: (-x["marge"], x["tid"]))
    return out


def vorschlag_plan_items(build_runs, enden):
    """Was im Vorschlags-Fenster als GEMEINSAM zaehlt (emm1052, Nutzer
    27.11.2026: "moeglichst dieselben Komponenten und oder Reactions ...
    somit bleibt die Materialliste klein aber die Endprodukte vielseitig").

    ALLES, was der Plan bei seiner Fertigungstiefe SELBST BAUT - Komponenten
    und Reaktionen. ERSETZT emm451 (nur Reaktionen): damit stand bei "From
    components" ueberall 0. Nicht dabei: die Endprodukte des Plans (die werden
    verkauft, nicht geteilt) und Pseudo-IDs (Buendel, <= 0). Rein."""
    enden = {int(x) for x in (enden or ())}
    out = set()
    for x in (build_runs or {}):
        try:
            x = int(x)
        except (TypeError, ValueError):
            continue
        if x > 0 and x not in enden:
            out.add(x)
    return out


def synergie(ende, mats_fn, gebaut, plan_items, preis, tiefe=12):
    """"Gemeinsam" der Vorschlaege (emm450/emm451, Nutzer: Vagabond-Plan
    schlug die Oneiros vor, die Claymore - fast dieselben Komponenten - nur
    mit 4 %; dann: "der einzige Ort, wo Overflow entsteht, ist bei
    Reactions" und "abhaengig von der Production depth").

    Vom Endprodukt abwaerts. Ein Material in `plan_items` zaehlt mit seinem
    Wert als gemeinsam und beendet den Abstieg - der AUFRUFER gibt dort nur
    die REAKTIONEN, die der Plan selbst baut (nur dort entsteht Overflow).
    Ein Item, das der Kandidat selbst baut (`gebaut`, nach derselben
    Production depth), wird in seine Zutaten zerlegt; alles andere
    (gekauft, Rohstoff) zaehlt als nicht gemeinsam. Rohstoffe ohne Rezept
    zaehlen nie als gemeinsam.
    `mats_fn(tid)` -> ([(mat, menge_je_run)], stueck_je_run) oder None;
    `preis(tid)` -> ISK oder None.
    -> (Prozent oder None, gemeinsamer Wert in ISK je Stueck). Rein."""
    werte = {"gem": 0.0, "ges": 0.0}
    plan_items = {int(x) for x in (plan_items or ())}
    gebaut = {int(x) for x in (gebaut or ())}

    def _p(t):
        try:
            return float(preis(int(t)) or 0)
        except Exception:
            return 0.0

    def _geh(tid, faktor, d):
        r = mats_fn(tid)
        if not r:
            return
        mats, _out = r
        for m, q in mats or []:
            m = int(m)
            menge = float(q or 0) * faktor
            if menge <= 0:
                continue
            if m in plan_items and mats_fn(m):
                v = menge * _p(m)
                werte["gem"] += v
                werte["ges"] += v
            elif m in gebaut and d < tiefe and mats_fn(m):
                _geh(m, menge / (float(mats_fn(m)[1] or 1) or 1.0), d + 1)
            else:
                werte["ges"] += menge * _p(m)

    _geh(int(ende), 1.0, 0)
    _r0 = mats_fn(int(ende))
    _je = float((_r0[1] if _r0 else 1) or 1) or 1.0
    if werte["ges"] <= 0:
        return None, 0.0
    return werte["gem"] / werte["ges"] * 100.0, werte["gem"] / _je


def synergie_anteil(ende, mats_fn, gebaut, plan_items, preis, tiefe=12):
    """Nur der Prozentwert von `synergie` (aa503)."""
    return synergie(ende, mats_fn, gebaut, plan_items, preis, tiefe)[0]


def gemeinsam_anteil(kand_buy, plan_buy, preis):
    """Anteil (%) des Einkaufswerts eines Kandidaten, dessen Materialien auch
    der Plan einkauft - wertgewichtet (Menge x Preis). Ohne Preis/Menge None."""
    ges = gem = 0.0
    plan = {int(t) for t, q in (plan_buy or {}).items() if q}
    for t, q in (kand_buy or {}).items():
        try:
            w = float(q or 0) * float(preis(int(t)) or 0)
        except Exception:
            w = 0.0
        if w <= 0:
            continue
        ges += w
        if int(t) in plan:
            gem += w
    return (gem / ges * 100.0) if ges > 0 else None


# INDUSTRY-JOB-UEBERSICHT (emm327, Discord-Wunsch ueber den Nutzer 01.10.2026:
# "Uebersicht ueber alle Indu-Jobs ... welcher Char welche Slots belegt hat mit
# was und wie lange"). Die Anzeige-Namen der Aktivitaeten stehen in
# `_jobs_art_name` (mw_bauplan_tabs), dort mit t().


def job_slot_art(activity_id):
    """Welcher Slot-Typ ein Job belegt - dieselbe Einteilung wie
    `esi.fetch_industry_jobs` (1 Fertigung, 9/11 Reaktion, Rest Science)."""
    a = int(activity_id or 0)
    if a == 1:
        return "mfg"
    if a in (9, 11):
        return "react"
    return "sci"


def jobs_uebersicht(jobs, slots_max, now):
    """Ein Charakter: belegte/maximale/freie Slots je Typ und seine Jobs,
    nach Ende sortiert (zuerst fertig). Rein, ohne Qt.

    jobs: Eintraege wie `esi.fetch_active_jobs` (active/paused/ready).
    slots_max: (mfg, react, sci) aus `industry.job_slots` oder None (Skills
    unbekannt -> keine Freiezahl, nie eine geratene).
    Ein fertiger, nicht abgelieferter Job belegt den Slot WEITER (erst das
    Abliefern gibt ihn frei) - er zaehlt also mit, Restzeit 0, fertig=True.
    """
    from datetime import datetime as _dt
    belegt = {"mfg": 0, "react": 0, "sci": 0}
    zeilen = []
    for j in jobs or []:
        art = job_slot_art(j.get("activity_id"))
        belegt[art] += 1
        try:
            ende = _dt.fromisoformat(
                str(j.get("end_date")).replace("Z", "+00:00")).timestamp()
        except (TypeError, ValueError):
            ende = None
        try:
            start = _dt.fromisoformat(
                str(j.get("start_date")).replace("Z", "+00:00")).timestamp()
        except (TypeError, ValueError):
            start = None
        st = j.get("status")
        fertig = st == "ready" or (st == "active" and ende is not None
                                   and ende <= now)
        rest = None if ende is None else max(0, int(ende - now))
        if fertig:
            rest = 0
        zeilen.append({"art": art, "activity_id": int(j.get("activity_id") or 0),
                       "tid": int(j.get("product_type_id") or 0),
                       "runs": int(j.get("runs") or 0), "status": st,
                       "ende": ende, "start": start, "rest": rest, "ready": fertig,
                       "paused": st == "paused",
                       "corp": bool(j.get("corporation_id")),
                       # (emm1306) fuer die Frage "welchem Bauplan gehoert
                       # der Job" - s. `jobs_plaene_eintragen`.
                       "job_id": j.get("job_id")})
    zeilen.sort(key=lambda z: (z["ende"] is None,
                               z["ende"] if z["ende"] is not None else 0,
                               z["tid"]))
    mx = frei = None
    if slots_max:
        mx = {"mfg": int(slots_max[0]), "react": int(slots_max[1]),
              "sci": int(slots_max[2])}
        frei = {k: max(0, mx[k] - belegt[k]) for k in mx}
    return {"belegt": belegt, "max": mx, "frei": frei, "zeilen": zeilen}


def job_fortschritt(start, ende, now):
    """Anteil 0..1 eines laufenden Jobs; ohne Zeiten None (kein geratener Wert)."""
    if start is None or ende is None or ende <= start:
        return None
    return max(0.0, min(1.0, (now - start) / (ende - start)))


def jobs_gruppen(zeilen, now):
    """Gleiche Jobs zusammenfassen (emm330, Nutzer: "kein Excel-Tabellen-
    Simulator ... mit wenigen Blicken verstaendlich"): je (Aktivitaet, Item)
    EINE Zeile "5x Scalar Capacitor Unit". Fertige stehen getrennt ("ready"),
    pausierte bekommen eine eigene Gruppe. Eine laufende Gruppe zeigt den
    Job, der ZUERST fertig wird (Restzeit, Fortschritt); alle Enden stehen in
    `enden`. Rein, ohne Qt.
    -> {"ready": [...], "laufend": [...]}, laufend nach Restzeit sortiert."""
    ready, lauf = {}, {}
    for z in zeilen or []:
        key = (z["activity_id"], z["tid"])
        if z["ready"]:
            g = ready.setdefault(key, {"activity_id": z["activity_id"], "tid": z["tid"],
                                       "art": z["art"], "n": 0, "runs": 0,
                                       "corp": False})
            g["n"] += 1
            g["runs"] += int(z["runs"] or 0)
            g["corp"] = g["corp"] or bool(z.get("corp"))
            continue
        key = key + (bool(z["paused"]),)
        g = lauf.setdefault(key, {"activity_id": z["activity_id"], "tid": z["tid"],
                                  "art": z["art"], "paused": bool(z["paused"]),
                                  "n": 0, "runs": 0, "enden": [], "rest": None,
                                  "ende": None, "start": None, "corp": False})
        g["n"] += 1
        g["runs"] += int(z["runs"] or 0)
        g["corp"] = g["corp"] or bool(z.get("corp"))
        if z["ende"] is not None:
            g["enden"].append(z["ende"])
            if g["ende"] is None or z["ende"] < g["ende"]:
                g["ende"], g["start"], g["rest"] = z["ende"], z["start"], z["rest"]
    for g in lauf.values():
        g["enden"].sort()
        g["fortschritt"] = job_fortschritt(g["start"], g["ende"], now)
    _r = sorted(ready.values(), key=lambda g: (-g["n"], g["tid"]))
    _l = sorted(lauf.values(), key=lambda g: (g["paused"], g["rest"] is None,
                                              g["rest"] or 0, g["tid"]))
    return {"ready": _r, "laufend": _l}


def corp_jobs_verteilen(corp_jobs, cids, bekannte_job_ids):
    """Corp-Jobs auf die Charakter-Karten verteilen (emm389, Discord
    HerrLades: "corp jobs still use the normal slots of the character you
    put up the job with"). Rein, ohne Qt.

    -> ({installer_cid: [Jobs]}, uebrige): Jobs eines VERKNUEPFTEN
    Installers landen bei dessen Karte (dort zaehlen sie in die Slots);
    schon bekannte job_ids werden nie doppelt gezaehlt; der Rest (fremde
    Installer) bleibt uebrig - er zaehlt in keine Slot-Zaehlung, die
    Corp-Karte zeigt ihn trotzdem."""
    cids = {int(c) for c in (cids or ())}
    bekannt = {j for j in (bekannte_job_ids or ()) if j is not None}
    je_cid, uebrig = {}, []
    for j in corp_jobs or []:
        jid = j.get("job_id")
        if jid is not None and jid in bekannt:
            continue
        if jid is not None:
            bekannt.add(jid)
        try:
            inst = int(j.get("installer_id") or 0)
        except (TypeError, ValueError):
            inst = 0
        if inst in cids:
            je_cid.setdefault(inst, []).append(j)
        else:
            uebrig.append(j)
    return je_cid, uebrig


def jobs_hand_spalten(chars, anordnung, max_spalten=5, folge=None):
    """Die SELBST GEZOGENE Anordnung der Charakter-Karten (emm775).

    Nutzer 30.10.2026: "Eigentlich könnten wir die karten auch selber
    anordnen wie wir es schon in my blueprints machen ... Bis maximal
    5 Rows und die tiefe darf natürlich quasi unendlich laufen."
    Er hat sich dafuer entschieden, dass das die Account-Nummern
    ERSETZT (emm772) - ein Mechanismus statt zwei.

    `anordnung`: [[cid, ...], ...] wie zuletzt gespeichert (je Spalte
    eine Liste). -> dieselbe Form, aber abgeglichen mit der Wirklichkeit:

      * Charaktere, die es NICHT MEHR gibt (entlinkt, ausgeblendet),
        fallen heraus - sonst zeigte die Seite Luecken oder stuerzte.
      * NEUE Charaktere, die in der Anordnung fehlen, haengen hinten an
        der kuerzesten Spalte - niemand wird unsichtbar, und die Spalten
        bleiben halbwegs gleich lang, bis er sie selbst hinzieht.
      * Mehr als `max_spalten` Spalten werden zusammengelegt: der
        Ueberhang wandert an die kuerzeste der erlaubten Spalten.
      * Leere Spalten fallen weg.

    Ohne gespeicherte Anordnung (erster Aufruf) wird `folge` auf
    `max_spalten` Spalten verteilt - reihum, damit alle etwa gleich
    lang sind. Corp-Karten (negative Schluessel) zaehlen wie jede
    andere Karte; sie lassen sich genauso ziehen. Rein, ohne Qt.
    """
    chars = chars or {}
    _da = {int(c) for c in chars}
    _reihe = [int(c) for c in (folge if folge is not None
                               else jobs_karten_folge(chars))]
    try:
        _mx = max(1, int(max_spalten or 1))
    except (TypeError, ValueError):
        _mx = 5
    spalten, gesehen = [], set()
    for _g in (anordnung or []):
        _sp = []
        for cid in (_g or []):
            try:
                c = int(cid)
            except (TypeError, ValueError):
                continue
            if c in _da and c not in gesehen:
                _sp.append(c)
                gesehen.add(c)
        if _sp:
            spalten.append(_sp)
    # Zu viele Spalten: den Ueberhang auf die erlaubten verteilen.
    while len(spalten) > _mx:
        _ueber = spalten.pop()
        _kurz = min(range(_mx), key=lambda i: len(spalten[i]))
        spalten[_kurz].extend(_ueber)
    # Neue oder bisher unverteilte Charaktere einsortieren.
    _neu = [c for c in _reihe if c not in gesehen]
    if _neu and not spalten:
        spalten = [[] for _ in range(min(_mx, max(1, len(_neu))))]
    for c in _neu:
        _kurz = min(range(len(spalten)), key=lambda i: len(spalten[i]))
        spalten[_kurz].append(c)
    return [g for g in spalten if g]


def chars_nach_account(chars, zuordnung):
    """Die Charaktere der Seite "Characters" NACH ACCOUNT GRUPPIERT (emm1310,
    Nutzer 08.12.2026 mit Bild der Liste: "character linkin bitte nach
    Account anordnen, dass alle charaktere mit dem dazugehoertigen account
    unter einander sind").

    WARUM VON HAND: ESI gibt die Account-Zugehoerigkeit nicht heraus (s.
    `jobs_account_spalten`) - `zuordnung` ist die Auswahl des Nutzers
    {character_id: Account-Nummer}; 0, leer oder Unsinn = kein Account.

    `chars`: [{"character_id", "character_name"}, ...] in der Reihenfolge
    der Liste. -> [(account, [chars])]:
      * hat KEINER der Charaktere einen Account: [(None, chars)] - die Liste
        bleibt flach und in ihrer Reihenfolge, wie bisher;
      * sonst je Account eine Gruppe (aufsteigend nach Nummer, innen nach
        Namen), und die Charaktere ohne Account als letzte Gruppe (0) -
        niemand verschwindet.
    Rein, ohne Qt."""
    zu = {}
    for k, v in (zuordnung or {}).items():
        try:
            if int(v) > 0:
                zu[int(k)] = int(v)
        except (TypeError, ValueError):
            continue
    gruppen, ohne = {}, []
    for c in chars or []:
        try:
            a = zu.get(int(c.get("character_id") or 0))
        except (TypeError, ValueError):
            a = None
        (gruppen.setdefault(a, []) if a else ohne).append(c)
    if not gruppen:
        return [(None, list(chars))] if chars else []

    def _name(c):
        return str(c.get("character_name") or "").lower()
    aus = [(a, sorted(gruppen[a], key=_name)) for a in sorted(gruppen)]
    if ohne:
        aus.append((0, sorted(ohne, key=_name)))
    return aus


def jobs_account_spalten(chars, zuordnung, max_spalten=4, folge=None):
    """Charakter-Karten nach ACCOUNT in Spalten (emm772).

    Nutzer 30.10.2026: "Sortiere die charaktere in industrie jobs nach
    Account -> charaktere. Also alle charaktere von Account 1 sitzen
    links untereinander, Alle charaktere von Account 2 sitzen mittig
    unter einander ... nicht mehr als 4 Accounts neben einander. wer
    mehr Accounts hat rutscht dann Account 5 mit seinen charakteren
    nach unten."

    WARUM VON HAND: ESI gibt die Account-Zugehoerigkeit NICHT heraus -
    CCP veroeffentlicht sie bewusst nicht (sonst waere Multiboxing von
    aussen nachweisbar). Es gibt keinen Endpunkt, aus dem man sie
    ableiten koennte; geraten wird hier nichts. `zuordnung` ist deshalb
    die Hand-Eingabe des Nutzers: {character_id: Account-Nummer}.

    -> [[cid, ...], ...] - eine Liste je SPALTE, in Anzeige-Reihenfolge
    (erst die ersten `max_spalten` Accounts nebeneinander, dann die
    naechsten darunter). Charaktere OHNE Zuordnung kommen in eine
    eigene letzte Spalte, damit niemand unsichtbar wird; sie
    verschwinden, sobald alle zugeordnet sind.

    Innerhalb einer Spalte gilt `folge` (Vorgabe: `jobs_karten_folge`,
    also Handlungsbedarf zuerst) - die Account-Einteilung ersetzt die
    Dringlichkeits-Sortierung nicht, sie gruppiert sie nur. Corp-Karten
    (negative Schluessel) haengen hinten an, sie gehoeren zu keinem
    Account. Rein, ohne Qt.
    """
    chars = chars or {}
    _reihe = list(folge if folge is not None else jobs_karten_folge(chars))
    _zu = {}
    for k, v in (zuordnung or {}).items():
        try:
            _zu[int(k)] = int(v)
        except (TypeError, ValueError):
            continue
    _gruppen = {}
    _ohne, _corp = [], []
    for cid in _reihe:
        if int(cid) < 0:
            _corp.append(cid)
            continue
        acc = _zu.get(int(cid))
        if acc is None or acc <= 0:
            _ohne.append(cid)
        else:
            _gruppen.setdefault(acc, []).append(cid)
    spalten = [_gruppen[a] for a in sorted(_gruppen)]
    if _ohne:
        spalten.append(_ohne)
    if _corp:
        spalten.append(_corp)
    if not spalten:
        return []
    try:
        _mx = max(1, int(max_spalten or 1))
    except (TypeError, ValueError):
        _mx = 4
    # Bloecke zu je `_mx` Spalten: Account 5 rutscht unter Account 1.
    out = []
    for _i in range(0, len(spalten), _mx):
        out.extend(spalten[_i:_i + _mx])
    return out


def jobs_karten_folge(chars):
    """Reihenfolge der Charakter-Karten (emm331, Nutzer: Vorschlag
    "Handlungsbedarf zuerst" gewaehlt). chars: {cid: {"name", "ueb"}} wie
    `_jobs_laden` sie liefert. -> [cid, ...]
      0. fertige Jobs zum Abliefern (die meisten zuerst),
      1. freie Slots (die meisten zuerst),
      2. der Rest - voll belegt oder Maximum unbekannt - nach dem naechsten
         fertigen Job; ohne laufenden Job ganz hinten.
    Gleichstand: Name. Rein, ohne Qt."""
    def _key(kv):
        cid, e = kv
        u = e.get("ueb") or {}
        zeilen = u.get("zeilen") or []
        name = str(e.get("name") or "").lower()
        fertig = sum(1 for z in zeilen if z.get("ready"))
        if fertig:
            return (0, -fertig, 0.0, name)
        frei = sum((u.get("frei") or {}).values()) if u.get("frei") else 0
        if frei:
            return (1, -frei, 0.0, name)
        enden = [z["ende"] for z in zeilen
                 if z.get("ende") is not None and not z.get("paused")]
        return (2, 0, min(enden) if enden else float("inf"), name)
    return [cid for cid, _e in sorted((chars or {}).items(), key=_key)]


# Felder eines Plan-Schnappschusses, die sich beim Verschmelzen ADDIEREN.
SNAP_ZAHLEN = ("total_cost", "mat_cost", "stock_cost", "mat_cost_adjusted",
               "job_cost", "inv_cost",
               # (emm1446) die Ersparnis des Teil-Kaufs addiert sich; vorher
               # trug der zusammengelegte Plan nur die des ERSTEN.
               "teil_kauf_spart")
SNAP_KARTEN = ("inv_buy", "inv_stock_used", "buy", "build_runs", "build_made",
               "surplus", "stock_used", "buendel_enden", "job_cost_items",
               "inv_cost_items", "buy_cost_items", "stock_cost_items",
               "job_cost_parts", "job_tax_items", "inv_tax_items",
               "copy_tax_items",
               # (emm1603) was der Haken "already paid" herausnahm
               "buy_bezahlt", "inv_bezahlt_items",
               # (emm1615) Erz im Hangar, das nicht mehr gefahren wird
               "buy_liegt_da",
               # (emm1442) der Kauf-Teil teils gekaufter Items addiert sich
               # wie `buy` - sonst trug ein zusammengelegter Plan nur den
               # Merker des ERSTEN Plans.
               "teil_kauf")
SNAP_LISTEN = ("excluded_hit", "never_build_hit", "nicht_kaufbar")


def _karte_plus(ziel, quelle):
    for a, b in (quelle or {}).items():
        try:
            ziel[a] = ziel.get(a, 0) + b
        except TypeError:
            ziel.setdefault(a, b)
    return ziel


def snapshot_summe(plaene):
    """EINGEFRORENE PLAENE VERSCHMELZEN, OHNE NEU ZU RECHNEN (emm1116, Nutzer
    28.11.2026: "ich hatte fuer beide Plaene voll eingekauft" - "vielleicht
    weil der plan entfroren wurde" - "der runplaner soll sich dann halt
    anpassen").

    Der erste Bau von "Merge" (emm1114) legte den grossen Plan AUFGETAUT an:
    er rechnete neu, vergass Einkauf und laufende Jobs und vermisste
    Material, das laengst in den Bauschleifen steckte. Dieselbe Lehre wie
    emm333 (`snapshot_ohne_ende`): an einem eingekauften Plan duerfen sich
    Runs und Kaufmengen NICHT aendern. Also wird nicht gerechnet, sondern
    ADDIERT: Runs, gebaute Stueck, Kauf, Bestandsnutzung, Ueberschuss, Kosten
    und die Zutaten je Item - genau die Summe dessen, was die einzelnen
    Plaene eingekauft und geplant haben. (Ein Ueberschuss von Plan A, der
    Plan B gedeckt haette, bleibt Ueberschuss - gekauft ist gekauft.)

    `build_seq` wird aus den Zutaten neu geordnet (Vorstufe vor Verbraucher).
    Entscheidung: baut EIN Plan ein Item, gilt "build" (seine Runs stehen in
    `build_runs`; was ein anderer davon kaufte, bleibt in `buy`).
    Reprocessing: Schritte je Erz addiert. Unbekannte Felder: der erste Plan.
    Rein -> neuer Plan (entpackte Form, int-Schluessel)."""
    import copy as _cp
    plaene = [p for p in (plaene or []) if isinstance(p, dict) and p]
    if not plaene:
        return {}
    out = {}
    folge = []
    repro = []
    for p in plaene:
        for k, v in p.items():
            if k in SNAP_ZAHLEN:
                out[k] = float(out.get(k, 0.0) or 0.0) + float(v or 0.0)
            elif k in SNAP_KARTEN:
                _karte_plus(out.setdefault(k, {}), v)
            elif k in SNAP_LISTEN:
                _l = out.setdefault(k, [])
                for x in (v or []):
                    if x not in _l:
                        _l.append(x)
            elif k == "tiefe":
                # (emm1446) DER TIEFE-ZUSCHLAG ALLER PLAENE, nicht nur des
                # ersten: sonst nannte der Mouseover des zusammengelegten
                # Plans einen zu kleinen Zuschlag - oder gar "ohne
                # Markttiefe", obwohl die Summe ihn traegt.
                if isinstance(v, dict):
                    _tf = out.setdefault(k, {"mehr": 0.0, "items": {}})
                    _tf["mehr"] = (float(_tf.get("mehr") or 0.0)
                                   + float(v.get("mehr") or 0.0))
                    _karte_plus(_tf.setdefault("items", {}),
                                v.get("items") or {})
            elif k == "decision":
                _d = out.setdefault(k, {})
                for a, b in (v or {}).items():
                    if _d.get(a) != "build":
                        _d[a] = b
            elif k == "job_tax_wo":
                # WO die Steuer anfaellt (emm1233): je Item der erste Plan,
                # der es baut - Text laesst sich nicht addieren.
                _d = out.setdefault(k, {})
                for a, b in (v or {}).items():
                    _d.setdefault(a, b)
            elif k == "build_mats":
                _d = out.setdefault(k, {})
                for a, liste in (v or {}).items():
                    _alt = [list(x) for x in _d.get(a, [])]
                    _ix = {x[0]: i for i, x in enumerate(_alt)}
                    for m, q in (liste or []):
                        if m in _ix:
                            _alt[_ix[m]][1] += q
                        else:
                            _ix[m] = len(_alt)
                            _alt.append([m, q])
                    _d[a] = _alt
            elif k == "build_seq":
                for x in (v or []):
                    if x and x[0] not in folge:
                        folge.append(x[0])
            elif k == "reprocess":
                if v:
                    repro.append((v, p))
            elif k not in out:
                out[k] = _cp.deepcopy(v)
    # ---- Reihenfolge: jede Vorstufe vor ihrem Verbraucher
    runs = out.get("build_runs") or {}
    mats = out.get("build_mats") or {}
    for t in runs:
        if t not in folge:
            folge.append(t)
    fertig, seq = set(), []

    def _legen(t, pfad=()):
        if t in fertig or t in pfad or t not in runs:
            return
        for m, _q in (mats.get(t) or []):
            _legen(m, pfad + (t,))
        fertig.add(t)
        seq.append([t, runs[t]])

    for t in folge:
        _legen(t)
    if "build_seq" in plaene[0] or seq:
        out["build_seq"] = seq
    # ---- Reprocessing
    if repro:
        r = _cp.deepcopy(repro[0][0])
        mit = {id(p) for _v, p in repro}
        kauf = dict(r.get("buy") or {})
        je_erz = {s.get("erz"): s for s in (r.get("schritte") or [])}
        for v, _p in repro[1:]:
            _karte_plus(kauf, v.get("buy"))
            # (emm1577) erst die Zahl ueber die Markttiefe, dann die flache
            if "ersparnis_tief" in r or "ersparnis_tief" in v:
                r["ersparnis_tief"] = sum(
                    float(_x.get("ersparnis_tief", _x.get("ersparnis")) or 0)
                    for _x in (r, v))
            r["ersparnis"] = float(r.get("ersparnis") or 0) + float(
                v.get("ersparnis") or 0)
            r["ueberschuss"] = _karte_plus(dict(r.get("ueberschuss") or {}),
                                           v.get("ueberschuss"))
            for s in (v.get("schritte") or []):
                a = je_erz.get(s.get("erz"))
                if a is None:
                    a = _cp.deepcopy(s)
                    je_erz[s.get("erz")] = a
                    r.setdefault("schritte", []).append(a)
                    continue
                for f in ("portionen", "menge"):
                    a[f] = (a.get(f) or 0) + (s.get(f) or 0)
                for f in ("ausgang", "deckt", "ueberschuss"):
                    a[f] = _karte_plus(dict(a.get(f) or {}), s.get(f))
            for a2, b2 in (v.get("abgelehnt") or {}).items():
                r.setdefault("abgelehnt", {}).setdefault(a2, b2)
        # Plaene OHNE Reprocessing: ihr Einkauf gehoert in dieselbe Liste.
        for p in plaene:
            if id(p) not in mit:
                _karte_plus(kauf, p.get("buy"))
        r["buy"] = kauf
        out["reprocess"] = r
    return out


def snapshot_ohne_ende(plan, tid, inv_mats_weg=None):
    """EIN ENDE AUS DEM EINGEFRORENEN BUENDEL NEHMEN, OHNE DIE UEBRIGEN RUNS
    ANZUFASSEN (emm333, Nutzer 02.10.2026: "die Runs im Runplaner duerfen
    sich nicht veraendern, sonst stimmen die Materialien nicht mehr" ->
    Rueckfrage "geteilte Vorstufen?" -> "Alles bleibt").

    Rein, rechnet NICHT neu (kein production_plan): aus dem Schnappschuss
    fallen nur das Ende und die Vorstufen, die AUSSCHLIESSLICH (auch ueber
    mehrere Stufen) von ihm verbraucht wurden, dazu Kauf-/Bestandsmaterial,
    das nur diese brauchten. Alles, was ein uebriges Ende braucht, behaelt
    seine Runs EXAKT; was das entfernte Ende davon verbraucht haette, steht
    als Ueberschuss in `surplus` (Regel 3: lieber zu viel). Wird das Ende
    selbst noch von einem anderen Bau-Item verbraucht (Ende-in-Ende), bleibt
    es als Bau-Item stehen - nur die Ende-Menge faellt weg.
    Kosten: die Posten der entfernten Items werden aus den Summen gezogen
    (Summe der Posten == Gesamt bleibt). Invention-Material (`inv_buy`) ist
    nicht je Item aufgeschluesselt: `inv_mats_weg` {type: Menge} nennt, was
    die Invention des entfernten Endes braucht (emm336, Nutzer: "alle Punkte
    dringend"); das faellt zuerst aus `inv_buy`, der Rest aus
    `inv_stock_used` - nie unter 0. Ohne Angabe bleibt beides stehen.

    Liefert (neuer_plan, {entfernte Bau-Items}). Die Eingabe bleibt unberuehrt."""
    import copy
    p = copy.deepcopy(plan or {})
    tid = int(tid)
    enden = {int(k): v for k, v in (p.get("buendel_enden") or {}).items()}
    if tid not in enden:
        return p, set()
    enden.pop(tid)
    p["buendel_enden"] = enden
    bm = {int(k): v for k, v in (p.get("build_mats") or {}).items()}
    verbr = {}
    for _b, _mats in bm.items():
        for _m, _q in (_mats or []):
            verbr.setdefault(int(_m), {})
            verbr[int(_m)][_b] = verbr[int(_m)].get(_b, 0) + int(_q or 0)
    weg = set()
    if not verbr.get(tid):
        weg.add(tid)
        _neu = True
        while _neu:
            _neu = False
            for _b in bm:
                if _b in weg or _b in enden:
                    continue
                _v = verbr.get(_b)
                if _v and set(_v) <= weg:
                    weg.add(_b)
                    _neu = True

    def _pop(key, k):
        d = p.get(key)
        if isinstance(d, dict):
            for _k in (k, str(k)):
                if _k in d:
                    return d.pop(_k)
        return None

    def _abzug(item_key, summe_key, k):
        c = float(_pop(item_key, k) or 0.0)
        if c:
            p[summe_key] = float(p.get(summe_key) or 0.0) - c
        return c

    abzug = 0.0
    _job_alt = float(p.get("job_cost") or 0.0)
    for k in weg:
        for key in ("build_runs", "build_mats", "build_made", "decision", "surplus"):
            _pop(key, k)
        abzug += _abzug("job_cost_items", "job_cost", k)
        abzug += _abzug("inv_cost_items", "inv_cost", k)
        _pop("job_tax_items", k)        # emm1233: seine Steuer geht mit
        _pop("job_tax_wo", k)
        _pop("inv_tax_items", k)        # emm1234: Science-Steuer ebenso
        _pop("copy_tax_items", k)
        _pop("inv_bezahlt_items", k)    # emm1603
    # Job-Kosten-Aufschluesselung im selben Verhaeltnis (index+tax+scc == job_cost)
    _teile = p.get("job_cost_parts")
    if isinstance(_teile, dict) and _job_alt > 0:
        _job_neu = float(p.get("job_cost") or 0.0)
        _jt1255 = p.get("job_tax_items")
        if isinstance(_jt1255, dict) and "tax" in _teile:
            # DIE STEUER GENAU, DER REST IM VERHAELTNIS (emm1255, Befund der
            # Durchsicht): alle Teile mit EINEM Faktor zu kuerzen stimmt nur,
            # wenn das entfernte Ende denselben Steuersatz hatte wie der
            # Rest. Seit emm1233 liegt die Steuer je Item vor - die Zeile
            # "Steuer" der Aufschluesselung ist deshalb genau die Summe der
            # verbliebenen `job_tax_items` (dieselbe Zahl wie die Zeilen je
            # Struktur), Index und SCC teilen sich den Rest.
            _tax_neu = sum(float(v or 0.0) for v in _jt1255.values())
            _rest_alt = sum(float(vv or 0.0) for kk, vv in _teile.items()
                            if kk != "tax")
            _f = ((_job_neu - _tax_neu) / _rest_alt) if _rest_alt > 0 else 0.0
            p["job_cost_parts"] = {
                kk: (_tax_neu if kk == "tax" else float(vv or 0.0) * _f)
                for kk, vv in _teile.items()}
        else:
            # Schnappschuss von vor emm1233 (keine Steuer je Item): wie bisher
            _f = _job_neu / _job_alt
            p["job_cost_parts"] = {kk: float(vv or 0.0) * _f
                                   for kk, vv in _teile.items()}

    def _nur_weg(m):
        # DAS ENTFERNTE ENDE SELBST (emm1255, Befund der Durchsicht): ein
        # GEKAUFTES Ende hat keine Verbraucher - es blieb deshalb in `buy`,
        # in den Materialkosten und in `kauf_enden` stehen, und das
        # verbliebene Ende trug seine Kosten (im Testfall 95'500 statt
        # 45'500). Ist es nicht Zutat eines anderen Bau-Items (`weg`), geht
        # sein Einkauf mit ihm.
        if int(m) == tid and tid in weg:
            return True
        v = verbr.get(int(m))
        return bool(v) and set(v) <= weg

    for _key, _items, _summe in (("buy", "buy_cost_items", "mat_cost"),
                                 ("stock_used", "stock_cost_items", "stock_cost")):
        d = p.get(_key)
        if not isinstance(d, dict):
            continue
        for _m in [m for m in list(d) if _nur_weg(m)]:
            d.pop(_m)
            abzug += _abzug(_items, _summe, int(_m))
            if _key == "buy" and (p.get("decision") or {}).get(int(_m)) == "buy":
                _pop("decision", int(_m))
    # ... und es steht nicht laenger als "gekauftes Ende" im Plan (emm1255).
    _ke1255 = p.get("kauf_enden")
    if isinstance(_ke1255, (list, tuple, set)) and tid in weg:
        try:
            p["kauf_enden"] = [k for k in _ke1255 if int(k) != tid]
        except (TypeError, ValueError):
            pass
    nk = p.get("nicht_kaufbar")
    if isinstance(nk, (list, set)):
        _bleibt = set(int(x) for x in (p.get("buy") or {})) | set(
            int(x) for x in (p.get("decision") or {}))
        p["nicht_kaufbar"] = [x for x in nk if int(x) in _bleibt]
    if abzug:
        p["total_cost"] = float(p.get("total_cost") or 0.0) - abzug
    # Was die entfernten Items von GEBLIEBENEN Bau-Items verbraucht haetten,
    # wird Ueberschuss - die Runs bleiben, wie sie sind.
    sp = p.get("surplus")
    if not isinstance(sp, dict):
        sp = p["surplus"] = {}
    for _m, _v in verbr.items():
        if _m in weg or _m not in bm:
            continue
        _q = sum(q for b, q in _v.items() if b in weg)
        if _q > 0:
            sp[_m] = int(sp.get(_m, 0) or 0) + _q
    if tid not in weg and tid in bm:
        # Ende-in-Ende: die Ende-Menge wird jetzt Ueberschuss
        _alt_menge = int((plan.get("buendel_enden") or {}).get(
            tid, (plan.get("buendel_enden") or {}).get(str(tid), 0)) or 0)
        if _alt_menge > 0:
            sp[tid] = int(sp.get(tid, 0) or 0) + _alt_menge
    seq = p.get("build_seq")
    if isinstance(seq, list):
        p["build_seq"] = [x for x in seq if int(x[0]) not in weg]
    if tid in weg:
        for _m, _q in (inv_mats_weg or {}).items():
            _rest = int(_q or 0)
            for _key in ("inv_buy", "inv_stock_used"):
                d = p.get(_key)
                if _rest <= 0 or not isinstance(d, dict):
                    continue
                _k = int(_m) if int(_m) in d else (str(_m) if str(_m) in d else None)
                if _k is None:
                    continue
                _ab = min(_rest, int(d[_k] or 0))
                d[_k] = int(d[_k] or 0) - _ab
                _rest -= _ab
                if d[_k] <= 0:
                    d.pop(_k)
    return p, weg


def jobs_dauer_kurz(sek):
    """Restzeit fuer die Job-Karten in den ZWEI groessten Einheiten (emm334,
    Nutzer: "immer noch nicht uebersichtlich genug" - "1 T 5 h 13 m" wurde in
    der Zeile abgeschnitten). Gleiche Buchstaben wie `_fmt_dur` (T/h/m).
    Rein: 0 -> "< 1 m"."""
    s = max(0, int(sek or 0))
    d, s = divmod(s, 86400)
    h, s = divmod(s, 3600)
    m = s // 60
    if d:
        # Tages-Buchstabe uebersetzt wie in _fmt_dur (emm412): EN "d", DE "T".
        from ..sprache import t as _txt
        return f"{d} " + _txt("d") + f" {h} h"
    if h:
        return f"{h} h {m} m"
    return f"{m} m" if m else "< 1 m"


def jobs_sichtbar(chars, aus):
    """Nur die eingeschalteten Charaktere (emm334, Nutzer: "verlinkte
    Charaktere ... per On/Off zu- und ausschalten, standardmaessig alle On").
    aus: gespeicherte Liste der AUSgeschalteten (Text oder Zahl). Rein."""
    _aus = {str(x) for x in (aus or ())}
    return {cid: e for cid, e in (chars or {}).items() if str(cid) not in _aus}


def jobs_summe(chars, now):
    """Gesamt-Leiste ueber die gezeigten Charaktere (emm334): fertige Jobs,
    freie Slots je Art (nur Charaktere mit bekanntem Maximum; `ohne_max`
    zaehlt die anderen), naechster fertig werdender Job (Restzeit, Name).
    Pausierte zaehlen nicht als "naechster". Rein."""
    fertig = 0
    frei = {"mfg": 0, "react": 0, "sci": 0}
    ohne_max = 0
    naechst = None
    for _cid, e in (chars or {}).items():
        u = e.get("ueb") or {}
        zeilen = u.get("zeilen") or []
        fertig += sum(1 for z in zeilen if z.get("ready"))
        if u.get("frei"):
            for k in frei:
                frei[k] += int(u["frei"].get(k, 0) or 0)
        else:
            ohne_max += 1
        for z in zeilen:
            if z.get("ready") or z.get("paused") or z.get("ende") is None:
                continue
            rest = max(0, int(z["ende"] - now))
            if naechst is None or rest < naechst[0]:
                naechst = (rest, str(e.get("name") or ""))
    return {"ready": fertig, "free": frei, "no_max": ohne_max,
            "next": naechst}


def jobs_kapazitaet(chars):
    """Slot-Auslastung ueber die gezeigten Charaktere je Art (emm346, Nutzer:
    "den Text oben mehr in eine Grafik umwandeln, damit man schoen sieht,
    wie viele Slots frei sind"): {art: {"running", "ready", "max", "free"}}.
    Nur Charaktere mit bekanntem Maximum - sonst stimmte "frei" nicht. Ein
    fertiger Job belegt seinen Slot weiter (zaehlt als "ready"). Rein."""
    out = {k: {"running": 0, "ready": 0, "max": 0, "free": 0}
           for k in ("mfg", "react", "sci")}
    for _cid, e in (chars or {}).items():
        u = e.get("ueb") or {}
        mx = u.get("max")
        if not mx:
            continue
        bel = u.get("belegt") or {}
        for k in out:
            _rd = sum(1 for z in (u.get("zeilen") or [])
                      if z.get("ready") and z.get("art") == k)
            _b = int(bel.get(k, 0) or 0)
            out[k]["ready"] += _rd
            out[k]["running"] += max(0, _b - _rd)
            out[k]["max"] += int(mx.get(k, 0) or 0)
            out[k]["free"] += max(0, int(mx.get(k, 0) or 0) - _b)
    return out


def fehlende_scopes(gewuenscht, erteilt_je_char):
    """{cid: sortierte fehlende Scopes} - nur Charaktere, bei denen etwas
    fehlt (emm355, Nutzer: "wenn ein ESI-Scope fehlt, steht oben re-link -
    das sieht kein Mensch, da muss beim Login ein Popup kommen").
    `erteilt_je_char`: {cid: set | None}; None = unbekannt (Token nicht
    lesbar) -> dieser Charakter wird NICHT gemeldet (lieber still als
    falsch). "publicData" zaehlt nie. Rein."""
    soll = {str(s) for s in (gewuenscht or ()) if s and s != "publicData"}
    out = {}
    for cid, hat in (erteilt_je_char or {}).items():
        if hat is None:
            continue
        fehlt = sorted(soll - {str(s) for s in hat})
        if fehlt:
            out[cid] = fehlt
    return out


def bp_marge(profit, cost_unit):
    """Marge in % wie im Bauplan: Gewinn / Baukosten (emm354, Spalte "Margin %"
    in My Blueprints). None ohne Gewinn oder ohne positive Kosten. Rein."""
    try:
        p, c = float(profit), float(cost_unit)
    except (TypeError, ValueError):
        return None
    if c <= 0:
        return None
    return p / c * 100.0


HAKEN_FRIST = 1800.0       # so lange nach dem Haken bekommt ESI Zeit
HAKEN_RUECK = 3 * 86400.0  # gelieferte Jobs bis so weit VOR dem Haken zaehlen


def _iso_ts(s):
    from datetime import datetime as _dt
    try:
        return _dt.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        return None


def haken_ohne_job(haken_ts, aktiv_tids, geliefert, abruf_ts,
                   frist=HAKEN_FRIST, rueck=HAKEN_RUECK, plan_runs=None,
                   seit=None):
    """Hand-Haken im Runplaner, zu denen ESI KEINEN Job kennt -> Fehlklick
    (emm350, Nutzer: "habe ich selbst abgehakt und ESI trackt keinen Job zu
    diesem Item, darf der Bauplan meinen Haken wieder entfernen, dann habe
    ich offensichtlich missklickt"; "ein nicht verknuepfter Charakter ist
    ein falscher Charakter"; "der Job kann auf einem ANDEREN verknuepften
    Charakter gestartet worden sein - das ist okay").

    Je ITEM, nicht je Charakter: ein Job irgendeines verknuepften
    Charakters (oder der Corp) zaehlt. Geprueft wird ein Haken erst, wenn
    der Job-Abruf mindestens `frist` Sekunden NACH dem Haken lag. Es zaehlt
    jeder laufende/fertige Job (`aktiv_tids`) und jeder gelieferte, der
    hoechstens `rueck` vor dem Haken endete. Nur Job-Stufen
    ("stufe|cid|tid"), keine Charakter- oder Reprocessing-Zeilen. Haken
    ohne Zeitstempel bleiben unberuehrt. -> sortierte Schluessel. Rein.

    COPYING UND INVENTION ZAEHLEN SEIT emm1799 MIT (NUTZER 28.12.2026:
    "mein gesetzter hacken bleibt nur wenn danah auch jobs erkannt werden").
    Der Befund von emm526 darunter bleibt geschuetzt: fuer sie gilt KEIN
    Rueckblick-Fenster - JEDER seit `seit` (Einfrier-Zeit des Plans, None =
    egal wann) gestartete gelieferte Job haelt den Haken, auch wenn er Tage
    vor dem Abhaken fertig war.

    BIS emm1799 WAREN SIE AUSGENOMMEN (emm526, NUTZER 11.10.2026: "die ganzen
    invention jobs laufen ebenfalls, ich habe sie sogar mal abgehakt und
    jetzt sind sie es einfach nicht mehr"). NACHGESTELLT, zwei Gruende -
    der zweite trifft seine Arbeitsweise:

    1. Ein Science-Haken gibt KEIN Material frei (emm425: die Stufen stehen
       nicht in `_bd_runplan_runs_by_key`, Reservierung und `haken_runs`
       kennen sie nicht). Das Entfernen hat hier also gar keinen
       Schutzwert - anders als beim Bau-Haken, wo ein Fehlklick Material
       freigibt. Es bleibt nur der Schaden: die Markierung ist weg.
    2. Das Rueckblick-Fenster `rueck` (3 Tage) passt nicht zur Arbeitsweise.
       Invention und Kopieren laufen EINMAL am Anfang eines Plans; abgehakt
       wird die Zeile, wenn man den Runplaner spaeter durchgeht. GEMESSEN:
       ein Job, der 5 Tage vor dem Haken abgeliefert wurde, zaehlt nicht
       mehr - der Haken fliegt beim naechsten Job-Abruf. Bei Bau-Haken ist
       das Fenster richtig (man hakt ab, waehrend man baut), bei Science
       ist es systematisch falsch.

    EIN KOMPLETT GEBAUTES ITEM IST NIE EIN FEHLKLICK (emm751, Nutzer
    29.10.2026): "Probe und Breacher habe ich schon mehrmals angehackt
    und sie lösen sich immer wieder von selbst. ich weiss nicht warum,
    ausserdem hat ESI schon lange gegengechecket und bestätigt dass sie
    da sind und/oder gebaut wurden". GEMESSEN an seiner settings.json,
    Plan "Minmatar 1": die Probe-/Breacher-Jobs (je 50 Runs) stehen in
    der Job-Zuordnung, geliefert um den 18.10.; abgehakt hat er die
    Zeilen neu am 28.10. 18:37 (nach einer Umverteilung trug die Zeile
    einen anderen Charakter). 10 Tage > `rueck` (3 Tage) - der Beleg
    fiel aus dem Fenster, der Haken flog, bei jedem neuen Haken wieder.
    DERSELBE SYSTEMATISCHE FEHLER WIE emm526 bei Science, nur bei
    Bau-Zeilen: das Rueckblick-Fenster passt nicht, wenn man eine Zeile
    erst lange nach dem Bau abhakt. Das Fenster selbst bleibt (es
    verhindert, dass ein Uralt-Job eines FRUEHEREN Plans einen frischen
    Fehlklick deckt) - aber decken die gelieferten Runs eines Items die
    GEPLANTEN Runs (`plan_runs`) VOLLSTAENDIG, ist das Item nachweislich
    fertig gebaut, und sein Haken bleibt, egal wie alt die Jobs sind.
    Sein eigenes emm350-Modell sagt genau das: "ESI trackt keinen Job zu
    diesem Item" trifft hier nicht zu - ESI trackt ihn, er ist nur alt.

    Regel 3: im Zweifel die sichere Seite - und sicher ist hier, den Haken
    des Nutzers stehen zu lassen."""
    if abruf_ts is None:
        return []
    gel, gel_runs, gel_seit = {}, {}, set()
    for j in geliefert or []:
        try:
            pid = int(j.get("product_type_id") or 0)
        except (TypeError, ValueError, AttributeError):
            continue
        if not pid:
            continue
        try:
            gel_runs[pid] = gel_runs.get(pid, 0) + int(j.get("runs") or 0)
        except (TypeError, ValueError):
            pass
        ts = _iso_ts(j.get("completed_date")) or _iso_ts(j.get("end_date")) \
            or _iso_ts(j.get("start_date"))
        if ts is not None:
            gel.setdefault(pid, []).append(ts)
        _st1799 = _iso_ts(j.get("start_date"))
        if seit is None or _st1799 is None or _st1799 >= float(seit):
            gel_seit.add(pid)          # Science: kein Rueckblick-Fenster
    aktiv = set()
    for t in aktiv_tids or ():
        try:
            aktiv.add(int(t))
        except (TypeError, ValueError):
            continue
    out = []
    for key, ts in (haken_ts or {}).items():
        teile = str(key).split("|")
        if (len(teile) < 3 or teile[0] in ("char", "repro")
                or not teile[2].isdigit()):
            continue
        try:
            ts = float(ts)
        except (TypeError, ValueError):
            continue
        if float(abruf_ts) < ts + float(frist):
            continue
        tid = int(teile[2])
        if tid in aktiv:
            continue
        if teile[0] in ("copy", "inv") and tid in gel_seit:
            continue                   # emm526/emm1799, s. Docstring
        # emm751: alle geplanten Runs geliefert -> fertig gebaut, kein
        # Fehlklick - unabhaengig davon, wie alt die Jobs sind.
        try:
            _soll751 = int((plan_runs or {}).get(tid, 0) or 0)
        except (TypeError, ValueError):
            _soll751 = 0
        if _soll751 > 0 and gel_runs.get(tid, 0) >= _soll751:
            continue
        if any(g >= ts - float(rueck) for g in gel.get(tid, [])):
            continue
        out.append(key)
    return sorted(out, key=str)


ABSATZ_TAGE = 30           # Fenster fuer das Tagesvolumen
ABSATZ_LANGSAM = 7.0       # ab hier "langsam" (Tage bis verkauft)
ABSATZ_DUENN = 30.0        # ab hier Warnung "Markt zu duenn"


def tagesvolumen(rows, heute=None, tage=ABSATZ_TAGE):
    """Durchschnittlich verkaufte Stueck je Tag am Hub (emm349, Nutzer: "das
    Handelsvolumen haette ich gerne in einer Spalte, damit ich sehen kann,
    ob etwas, das ich baue, auch gekauft wird"). Grundlage: die Markt-
    Historie (je Tag eine Zeile, Tage ohne Handel fehlen bei ESI - sie
    zaehlen als 0). Ueber die letzten `tage` Tage bis `heute` (Datum
    "YYYY-MM-DD"), sonst bis zum letzten ABRUF (`store.Historie.bis`; eine
    blosse Liste gilt als eben geholt). None = keine Historie bekannt (nicht:
    kein Handel).

    (emm1672, Nutzer 26.12.2026 "Ja, korrigieren") Vorher endete das Fenster
    am juengsten HANDELSTAG: ein Item, das seit Monaten niemand kauft, zeigte
    die Verkaeufe von damals - 1'972 von 17'851 Items in Jita. Und liegt der
    Abruf laenger zurueck als das Fenster, weiss niemand, was seither lief:
    None ("?", wird nachgeladen), nicht 0."""
    import datetime as _d
    zeilen = [r for r in (rows or []) if r.get("date")]
    if not zeilen:
        return None
    if heute is None:
        from ..market import _historie_ende, fenster_nach_datum
        if (hasattr(rows, "bis")
                and _historie_ende(rows, tage).isoformat() != rows.bis):
            return None
        return (sum(float(r.get("volume") or 0)
                    for r in fenster_nach_datum(rows, tage)) / float(tage))
    try:
        ende = _d.date.fromisoformat(str(heute)[:10])
    except ValueError:
        return None
    start = ende - _d.timedelta(days=int(tage) - 1)
    summe = 0.0
    for r in zeilen:
        try:
            tag = _d.date.fromisoformat(str(r["date"])[:10])
        except ValueError:
            continue
        if start <= tag <= ende:
            summe += float(r.get("volume") or 0)
    return summe / float(tage)


def tage_bis_verkauft(menge, vol):
    """Wie viele Tage der Markt braucht, um `menge` aufzunehmen (wenn man
    ALLES selbst verkauft, Konkurrenz nicht mitgerechnet). None = Volumen
    unbekannt, inf = es wird nichts gehandelt. Rein."""
    if vol is None:
        return None
    if vol <= 0:
        return float("inf")
    return float(menge or 0) / float(vol)


def absatz_stufe(tage):
    """"unknown" / "ok" (<= 7 Tage) / "slow" (<= 30) / "thin" (> 30). Rein."""
    if tage is None:
        return "unknown"
    if tage <= ABSATZ_LANGSAM:
        return "ok"
    if tage <= ABSATZ_DUENN:
        return "slow"
    return "thin"


def preis_schnitt(rows, tage, heute=None):
    """Durchschnittspreis der letzten `tage` Tage am Hub (emm499, Nutzer:
    "eine Columne ... wieviel % das Item gerade ueber oder unter dem
    durchschnittlichen Marktpreis liegt" + "ein 3 Monate avarage finde ich
    besser"). Grundlage: die Markt-Historie (je Tag eine Zeile mit dem
    Tages-Durchschnitt "average"); Tage ohne Handel fehlen bei ESI und
    zaehlen NICHT mit (ein Tag ohne Handel hat keinen Preis). Fenster wie
    `tagesvolumen`: die letzten `tage` Tage bis `heute` bzw. bis zum
    juengsten Tag der Historie. None = keine brauchbare Historie. Rein."""
    import datetime as _d
    zeilen = [r for r in (rows or []) if r.get("date")]
    if not zeilen:
        return None
    try:
        ende = _d.date.fromisoformat(
            str(heute or max(str(r["date"]) for r in zeilen))[:10])
    except ValueError:
        return None
    start = ende - _d.timedelta(days=int(tage) - 1)
    summe = 0.0
    n = 0
    for r in zeilen:
        try:
            tag = _d.date.fromisoformat(str(r["date"])[:10])
            avg = float(r.get("average") or 0)
        except (ValueError, TypeError):
            continue
        if avg > 0 and start <= tag <= ende:
            summe += avg
            n += 1
    return (summe / n) if n else None


def preis_bewegung(rows, tage, heute=None):
    """Preisbewegung in Prozent: juengster Tages-Durchschnitt gegen den
    Tages-Durchschnitt vor `tage` Tagen (emm499, Discord HerrLades: "price
    movement of the finished product for the last 7, 30 and 90 days").
    "Damals" ist der vorhandene Tag, der der Zielmarke (juengster Tag -
    `tage`) am naechsten liegt - aber hoechstens `tage` und mindestens die
    Haelfte davon zurueck: eine kuerzere Historie soll keine 90-Tage-
    Bewegung BEHAUPTEN, die in Wahrheit nur 10 Tage misst (Regel 1).
    None = zu wenig Historie. Rein."""
    import datetime as _d
    paare = []
    for r in (rows or []):
        try:
            tag = _d.date.fromisoformat(str(r.get("date"))[:10])
            avg = float(r.get("average") or 0)
        except (ValueError, TypeError):
            continue
        if avg > 0:
            paare.append((tag, avg))
    if len(paare) < 2:
        return None
    paare.sort()
    ende, jetzt = paare[-1]
    if heute:
        try:
            ende = _d.date.fromisoformat(str(heute)[:10])
        except ValueError:
            return None
    ziel = ende - _d.timedelta(days=int(tage))
    kandidat = None
    for tag, avg in paare[:-1]:
        abstand = (ende - tag).days
        if abstand > int(tage) or abstand < int(tage) / 2.0:
            continue
        if kandidat is None or abs((tag - ziel).days) < abs((kandidat[0] - ziel).days):
            kandidat = (tag, avg)
    if kandidat is None or kandidat[1] <= 0:
        return None
    return (jetzt - kandidat[1]) / kandidat[1] * 100.0


def preis_abweichung(preis, schnitt):
    """Wie viel Prozent `preis` ueber (+) oder unter (-) dem Durchschnitt
    liegt. None, wenn eine der beiden Zahlen fehlt. Rein. BEWUSST ohne
    Farb-Urteil (Nutzer emm499: "faerbe es nicht rot oder gruen ein ...
    das Risiko, dass es ein market scam ist ... ist hoch")."""
    try:
        p = float(preis)
        s = float(schnitt)
    except (TypeError, ValueError):
        return None
    if p <= 0 or s <= 0:
        return None
    return (p - s) / s * 100.0


def job_anzeigename(name, activity_id):
    """Bei Science-Jobs (alles ausser Fertigung/Reaktion) ist das Produkt
    eine Blaupause - das Kuerzel davor sagt es schon, " Blueprint" am Ende
    faellt weg (emm334: Zeilen wurden abgeschnitten). Rein."""
    n = str(name or "")
    if int(activity_id or 0) not in (1, 9, 11) and n.endswith(" Blueprint"):
        return n[:-len(" Blueprint")]
    return n


def knopf_passend(btn, hoehe=26):
    """Row-action button sizing: fixed HEIGHT, width from the button's own
    size hint (emm861, user screenshot: "Open und Price und dahinter
    +irgendwas ist zusammengedrueckt"). A fixed pixel width (84/72) clips
    the text and lets neighbours overlap as soon as the system font is
    wider than ours - the hint already knows icon + text + style padding.
    Call it AFTER setText/setIcon/setStyleSheet, those change the hint."""
    btn.setFixedHeight(int(hoehe))
    btn.setMinimumWidth(btn.sizeHint().width())
    from .sci_knopf import listen_haut          # emm1760
    listen_haut(btn)
    return btn


def fracht_als_isk(je_stueck, einkauf):
    """Fracht-Abzeichen in ISK statt Prozent? (emm336, Nutzer: "das 1-ISK-
    Problem loesen" - fuer 1 ISK gekaufte Items stand "+250000.00 %").
    Ja, sobald die Fracht je Stueck groesser ist als der Einkauf je Stueck
    (also ueber +100 %) oder kein Einkaufspreis bekannt ist. Rein."""
    try:
        j, e = float(je_stueck or 0), float(einkauf or 0)
    except (TypeError, ValueError):
        return False
    if j <= 0:
        return False
    return e <= 0 or j > e


def fracht_kiste_zeigen(pct, als_isk):
    """Soll das Fracht-Abzeichen ueberhaupt stehen? (emm1280) Bei winziger
    Fracht stand "+0.00 %" neben dem Item - ein Symbol, das nichts sagt.
    Gezeigt wird, was als ISK dasteht (`fracht_als_isk`), und sonst nur ein
    Prozentwert, der mit ZWEI STELLEN nicht 0.00 ist - dieselbe Rundung wie
    die Anzeige selbst. An der Rechnung aendert das nichts (die Fracht
    bleibt in der Kostenbasis). Rein."""
    if als_isk:
        return True
    try:
        return float(f"{float(pct or 0):.2f}") > 0
    except (TypeError, ValueError):
        return False


def bild_art(kind, kategorie):
    """Welche Bild-Art fragt man beim EVE-Bildserver? (emm1280, Nutzer
    05.12.2026 zur Sell list: "blueprints ... erstens kein Bild") Fuer
    Blaupausen (SDE-Kategorie 9, auch Reaction Formulas) gibt es dort KEIN
    "icon", nur "bp" und "bpc" - wer "icon" fragt, bekommt nichts. Eine
    ausdruecklich gewaehlte Art ("bp", "bpc", "render") bleibt. Rein."""
    if kind == "icon" and kategorie == 9:
        return "bp"
    return kind


def skin_rumpf(name, schiffe):
    """type_id des Schiffs, das am Anfang eines SKIN-Namens steht, sonst 0
    (emm1724): "Caracal Navy Issue Dawn SKIN" -> Caracal Navy Issue. Der
    LAENGSTE passende Name gewinnt, sonst waere es die Caracal. `schiffe` =
    {Name: type_id}. Rein."""
    worte = str(name or "").split(" ")
    for i in range(len(worte) - 1, 0, -1):
        tid = schiffe.get(" ".join(worte[:i]))
        if tid:
            return int(tid)
    return 0


def bau_geschaetzte_items(eintraege):
    """Items, zu denen es Baukosten gibt, die nur GESCHAETZT sind (emm1280):
    ein Plan, der ohne Einfrieren archiviert wurde (emm1275), zaehlt mit
    einmal geschaetzten, gemerkten Kosten. Der Hammer-Tooltip in Profits
    sagt das dazu. `eintraege` = `bau_eintraege_fuer_handel`. Rein."""
    aus = set()
    for e in eintraege or []:
        if not isinstance(e, dict) or not e.get("geschaetzt"):
            continue
        try:
            tid = int(e.get("type_id") or 0)
        except (TypeError, ValueError):
            continue
        if tid > 0:
            aus.add(tid)
    return aus


def erledigt_ts_aus_haken(haken_ts):
    """Zeitstempel je "stufe|tid" aus den gespeicherten Haken-Stempeln
    (emm336; offen seit emm252: `_bd_runplan_erledigt_ts` wurde nie gesetzt,
    ein nachgetragener Haken bekam "jetzt"). Je Item der JUENGSTE Haken -
    dieselbe Regel wie die ESI-Sperre der Reservierung (emm265): frei wird
    erst, wenn der Bestand juenger ist als der letzte Haken. Schluessel
    "stufe|cid|tid[|w2]"; Charakter-Sammelzeilen ("char|...") und Erz-Zeilen
    ("repro|...") tragen kein Item und fallen weg. Rein."""
    out = {}
    for k, ts in (haken_ts or {}).items():
        teile = str(k).split("|")
        if len(teile) < 3 or teile[0] in ("char", "repro") or not teile[2].isdigit():
            continue
        try:
            v = float(ts)
        except (TypeError, ValueError):
            continue
        key = f"{teile[0]}|{int(teile[2])}"
        if v > out.get(key, 0.0):
            out[key] = v
    return out


def jobs_einzeln(zeilen, now):
    """JEDER laufende Job eine Zeile (emm338, Nutzer: "komplette Anzeige" -
    "9x Sensor Booster II" war 9 Jobs in einer Zeile, er hat die 10/10
    Science-Jobs darunter nicht wiedergefunden). Fertige bleiben
    zusammengefasst (`jobs_gruppen`). Laufende tragen dieselben Schluessel
    wie eine Gruppe mit n=1 und sind nach Restzeit sortiert, pausierte
    hinten. Rein."""
    gr = jobs_gruppen(zeilen, now)
    lauf = []
    for z in zeilen or []:
        if z.get("ready"):
            continue
        ende = z.get("ende")
        lauf.append({"activity_id": z["activity_id"], "tid": z["tid"], "art": z["art"],
                     "paused": bool(z.get("paused")), "n": 1,
                     "corp": bool(z.get("corp")),
                     "runs": int(z.get("runs") or 0),
                     "enden": [ende] if ende is not None else [],
                     "rest": z.get("rest"), "ende": ende, "start": z.get("start"),
                     "fortschritt": job_fortschritt(z.get("start"), ende, now)})
    lauf.sort(key=lambda g: (g["paused"], g["rest"] is None, g["rest"] or 0, g["tid"]))
    return {"ready": gr["ready"], "laufend": lauf}


def jobs_plaene_eintragen(chars, zuordnung, plan_namen):
    """WELCHEM BAUPLAN GEHOERT DER JOB? (emm1306, Nutzer 08.12.2026 auf den
    Vorschlag "Bauplan je Job in der Jobliste": "all"; sein Ziel vom
    06.12.: "dass ich ungefaer weiss wann ich fuer einen laufenden Bauplan
    etwas fertig bin").

    Schreibt in jede Job-Zeile von `chars` (wie in `jobs_summe`) das Feld
    "plan": (plan_id, Name) oder None. Quelle ist `job_zuordnung`
    ({job_id: plan_id}) - DIESELBE wie im Run planner (Regel 9), hier wird
    nichts geraten: ein Job ohne Eintrag, mit der Antwort "zu keinem Plan"
    oder mit einem Plan, den es nicht mehr gibt, bleibt ohne Bauplan.
    Rein. -> Anzahl der Zeilen mit Bauplan."""
    n = 0
    for e in (chars or {}).values():
        for zl in ((e.get("ueb") or {}).get("zeilen") or []):
            zl["plan"] = None
            try:
                pid = (zuordnung or {}).get(int(zl.get("job_id")))
            except (TypeError, ValueError):
                pid = None
            name = (plan_namen or {}).get(str(pid)) if pid is not None else None
            if name:
                zl["plan"] = (str(pid), str(name))
                n += 1
    return n


def jobs_liste(chars, art, now, fenster=600):
    """DIE JOBLISTE HINTER EINER KACHEL von "Industry jobs" (emm1299, Nutzer
    06.12.2026: "wenn ich zbsp auf Manufacturing karte klicke faehrt dropdown
    aus und ich sehe jedes Manufacturing Job den ich am laufen haben und wie
    lange er noech laeuft (jobs die bald fertig sind ganz oben) ausserdem
    wird mir angezeigt wann die ganze Dropdown fertig gebaut ist").

    `chars` wie in `jobs_summe` ({cid: {"name", "ueb": {"zeilen": [...]}}}),
    `art` "mfg" / "react" / "sci" (laufende Jobs dieser Slot-Art) oder
    "ready" (alles Abholbereite, jede Art).

    LAUFEND: gleiche Jobs EINES Charakters stehen in EINER Zeile ("8x") -
    gleich heisst: selbe Aktivitaet, selbes Item, selbe Runs je Job, und die
    Enden liegen hoechstens `fenster` Sekunden nach dem ERSTEN der Zeile (in
    einem Zug gestartet). Laeuft dasselbe Item deutlich spaeter aus, bekommt
    es eine eigene Zeile - sonst stimmte die Restzeit der Zeile nicht. Die
    Zeile zeigt das LETZTE Ende ihrer Jobs (dann ist die ganze Zeile fertig).
    Sortiert: was zuerst fertig wird oben, pausierte unten.
    `fertig_ende` = das spaeteste Ende aller laufenden (nicht pausierten)
    Jobs - dann ist die ganze Liste durch; None ohne laufenden Job.
    BAUPLAN (emm1306): traegt eine Zeile "plan" (s.
    `jobs_plaene_eintragen`), stehen Jobs verschiedener Bauplaene in
    EIGENEN Zeilen; "plans" nennt je Bauplan, wie viele seiner Jobs hier
    laufen und wann der LETZTE davon fertig ist (frueh fertige oben),
    "no_plan" die laufenden Jobs ohne Bauplan (0, wenn gar kein Job einen
    Bauplan traegt - dann gibt es nichts zu unterscheiden).
    Rein -> {"laufend", "ready", "fertig_ende", "n", "paused", "n_ready",
    "plans", "no_plan"}."""
    lauf, ready = [], {}
    for cid, e in (chars or {}).items():
        wer = str(e.get("name") or cid)
        je = {}
        for zl in ((e.get("ueb") or {}).get("zeilen") or []):
            if zl.get("ready"):
                if art == "ready":
                    _pl = zl.get("plan") or (None, None)
                    g = ready.setdefault(
                        (cid, zl["activity_id"], zl["tid"], _pl[0]),
                        {"cid": cid, "wer": wer, "activity_id": zl["activity_id"],
                         "tid": zl["tid"], "art": zl["art"], "n": 0, "runs": 0,
                         "corp": False, "ready": True, "paused": False,
                         "rest": 0, "plan_id": _pl[0], "plan": _pl[1]})
                    g["n"] += 1
                    g["runs"] += int(zl.get("runs") or 0)
                    g["corp"] = g["corp"] or bool(zl.get("corp"))
                continue
            if art == "ready" or zl.get("art") != art:
                continue
            je.setdefault((zl["activity_id"], zl["tid"], int(zl.get("runs") or 0),
                           bool(zl.get("paused")),
                           zl.get("plan") or (None, None)), []).append(zl)
        for (aid, tid, runs, paused, _pl), zs in je.items():
            zs.sort(key=lambda q: (q.get("ende") is None, q.get("ende") or 0))
            g = None
            for zl in zs:
                ende = zl.get("ende")
                if (g is None or ende is None or g["erste"] is None
                        or ende - g["erste"] > fenster):
                    g = {"cid": cid, "wer": wer, "activity_id": aid, "tid": tid,
                         "art": zl["art"], "paused": paused, "n": 0,
                         "runs": runs, "corp": False, "enden": [],
                         "erste": ende, "ende": None, "start": None,
                         "rest": None, "plan_id": _pl[0], "plan": _pl[1]}
                    lauf.append(g)
                g["n"] += 1
                g["corp"] = g["corp"] or bool(zl.get("corp"))
                if ende is not None:
                    g["enden"].append(ende)
                    g["ende"], g["start"] = ende, zl.get("start")
    for g in lauf:
        if g["ende"] is not None:
            g["rest"] = max(0, int(g["ende"] - now))
        g["fortschritt"] = job_fortschritt(g["start"], g["ende"], now)
    lauf.sort(key=lambda g: (g["paused"], g["ende"] is None, g["ende"] or 0,
                             g["wer"].lower(), g["tid"]))
    _enden = [g["ende"] for g in lauf
              if not g["paused"] and g["ende"] is not None]
    # (emm1306) JE BAUPLAN: Anzahl und letztes Ende seiner laufenden Jobs.
    _je_plan, _ohne = {}, 0
    for g in lauf:
        if g["paused"]:
            continue
        if g.get("plan_id") is None:
            _ohne += g["n"]
            continue
        _e = _je_plan.setdefault(g["plan_id"], {
            "plan_id": g["plan_id"], "name": g["plan"], "n": 0, "ende": None})
        _e["n"] += g["n"]
        if g["ende"] is not None and (_e["ende"] is None
                                      or g["ende"] > _e["ende"]):
            _e["ende"] = g["ende"]
    return {"plans": sorted(_je_plan.values(),
                            key=lambda e: (e["ende"] is None, e["ende"] or 0,
                                           str(e["name"]).lower())),
            "no_plan": _ohne if _je_plan else 0,
            "laufend": lauf,
            "ready": sorted(ready.values(),
                            key=lambda g: (g["wer"].lower(), -g["n"], g["tid"])),
            "fertig_ende": max(_enden) if _enden else None,
            "n": sum(g["n"] for g in lauf if not g["paused"]),
            "paused": sum(g["n"] for g in lauf if g["paused"]),
            "n_ready": sum(g["n"] for g in ready.values())}


def kosten_zerlegen(rechne, start, ziel):
    """WOHER KOMMT DER UNTERSCHIED? (emm437, Nutzer: Golem in My Blueprints
    +64.8M, im Bauplan -7.3M - "koennen wir das testen?").

    `start` und `ziel` sind Rechen-Eingaenge {"qty", "pfn", "recipes",
    "opts"}; `rechne(qty, pfn, recipes, opts)` liefert den Plan (dict mit
    total_cost, mat_cost, job_cost, inv_cost, stock_cost). Vom Start aus wird
    SCHRITT FUER SCHRITT ein Teil des Ziels uebernommen - Menge, Preise,
    Rezepte, dann jeder abweichende opts-Schluessel (alphabetisch),
    kumulativ. Das letzte Ergebnis IST die Ziel-Rechnung.

    -> [{"schritt", "je_stk", "delta", "teile": {mat, job, inv, stock} je
    Stueck}]. Die Zuordnung haengt an der Reihenfolge (Wechselwirkungen
    landen beim spaeteren Schritt) - das steht im Bericht dazu. Rein."""
    def _teile(pl, q):
        q = max(1, int(q or 1))
        return {k: float((pl or {}).get(k + "_cost", 0.0) or 0.0) / q
                for k in ("mat", "job", "inv", "stock")}

    cur = {"qty": start["qty"], "pfn": start["pfn"],
           "recipes": start["recipes"], "opts": dict(start["opts"])}
    raus = []
    vorher = None

    def _messen(name):
        nonlocal vorher
        try:
            pl = rechne(cur["qty"], cur["pfn"], cur["recipes"], dict(cur["opts"]))
            je = float((pl or {}).get("total_cost", 0.0) or 0.0) / max(1, int(cur["qty"]))
            teile = _teile(pl, cur["qty"])
        except Exception as ex:                  # ein Schritt darf scheitern
            raus.append({"schritt": name, "je_stk": None, "delta": None,
                         "teile": {}, "fehler": str(ex)[:120]})
            return
        raus.append({"schritt": name, "je_stk": je,
                     "delta": None if vorher is None else je - vorher,
                     "teile": teile})
        vorher = je

    _messen("start")
    if int(ziel["qty"]) != int(cur["qty"]):
        cur["qty"] = ziel["qty"]
        _messen("qty")
    if ziel["pfn"] is not cur["pfn"]:
        cur["pfn"] = ziel["pfn"]
        _messen("prices")
    if ziel["recipes"] is not cur["recipes"]:
        cur["recipes"] = ziel["recipes"]
        _messen("recipes")
    zo = ziel["opts"]
    for k in sorted(set(cur["opts"]) | set(zo), key=str):
        if repr(cur["opts"].get(k)) == repr(zo.get(k)):
            continue
        if k in zo:
            cur["opts"][k] = zo[k]
        else:
            cur["opts"].pop(k, None)
        _messen("opts:" + str(k))
    return raus


def sell_hub_vorgabe(hub_daten):
    """Verkaufsort eines NEUEN Bauplans = der Hub oben (emm437, Nutzer:
    "er hat den Verkaufsort zu Amarr gewechselt und den globalen Hub auch").
    NPC-Hub (Region-Nr.) -> sein Schluessel, Struktur -> ("struct", id),
    unbekannt -> "jita" wie bisher. Rein."""
    from .. import hubs as _hubs
    if isinstance(hub_daten, dict) and hub_daten.get("structure_id"):
        return ("struct", int(hub_daten["structure_id"]))
    if isinstance(hub_daten, int):
        # emm1111: die Hub-Box traegt bei einer Zusatz-Station deren
        # Stations-Nummer - `aufloesen` kennt beide Formen.
        _h = _hubs.aufloesen(hub_daten)
        if _h is not None:
            return _h[0]
    return "jita"


class JobkostenJeStufe:
    """`opts["jobcost_by_tid"]` fuer My Blueprints (emm443, Nutzer: "nimmt
    My Blueprints fuer Reactions die angegebene Reaktions-Struktur und fuer
    Components und Endprodukt die angegebene Bau-Struktur?" - vorher nur EINE
    Fertigungs- und EINE Reaktions-Struktur). Je Item die Struktur SEINER
    STUFE (dieselbe Stufen-Regel wie der Bauplan, `stufe_fn`), `ende` ist das
    Endprodukt der Zeile. `je_stufe` {stufe: Eintrag} - ohne Eintrag gilt der
    Pauschalwert der Aktivitaet. Antwortet nur auf .get() - mehr fragt
    industry nicht. Rein."""

    def __init__(self, ende, stufe_fn, je_stufe):
        self.ende = ende
        self.stufe_fn = stufe_fn
        self.je_stufe = dict(je_stufe or {})

    def get(self, tid, default=None):
        # Reaktion bleibt Reaktion, auch als Endprodukt der Zeile (emm445) -
        # dieselbe Regel wie `_bau_stufe_fuer_item` im Bauplan.
        st = self.stufe_fn(tid)
        if tid == self.ende and not str(st).startswith("reaction"):
            st = "endproduct"
        e = self.je_stufe.get(st)
        return e if e else default

    def __bool__(self):
        return bool(self.je_stufe)

    def __repr__(self):
        return "JobkostenJeStufe(%r, %r)" % (self.ende, sorted(self.je_stufe))


class FaulKarte:
    """{tid: wert}, der erst beim Fragen gerechnet wird (emm445). industry
    fragt die ME-Karten nur mit `in`, `.get` und als Wahrheitswert - mehr
    braucht es nicht. `wert_fn(tid)` -> Wert oder None (None = nicht drin,
    industry nimmt dann seinen Rueckfall). Gemerkt je tid. Rein."""

    def __init__(self, wert_fn, name="FaulKarte"):
        self._fn = wert_fn
        self._memo = {}
        self._name = name

    def _wert(self, tid):
        if tid not in self._memo:
            self._memo[tid] = self._fn(tid)
        return self._memo[tid]

    def __contains__(self, tid):
        return self._wert(tid) is not None

    def get(self, tid, default=None):
        v = self._wert(tid)
        return default if v is None else v

    def __getitem__(self, tid):
        v = self._wert(tid)
        if v is None:
            raise KeyError(tid)
        return v

    def __bool__(self):
        return True

    def __repr__(self):
        return "%s(%d)" % (self._name, len(self._memo))


def me_vergleich(items, mb_opts, plan_opts):
    """WELCHES ITEM MACHT DEN ME-UNTERSCHIED? (emm446, Damnation: nach emm445
    blieb im Vergleich nur noch "opts:me_map -12.6M"). Je Fertigungs-Item
    die Blaupausen-ME, Rig und Rolle in My Blueprints und im Bauplan; die
    Blaupausen-ME wird aus der Gesamt-ME zurueckgerechnet (Gesamt =
    1 - (1-Bp)(1-Rig)(1-Rolle)). Nur Items mit Unterschied.
    -> [(tid, (bp, rig, rolle) MB, (bp, rig, rolle) Plan)]. Rein."""
    def _drei(o, tid):
        mm = o.get("me_map") or {}
        ges = float(mm.get(tid) if tid in mm else (o.get("me", 0) or 0))
        rig = float((o.get("rig_me_map") or {}).get(tid, 0) or 0)
        ec = float((o.get("ec_me_map") or {}).get(tid, 0) or 0)
        n = (1 - rig / 100.0) * (1 - ec / 100.0)
        bp = (1 - (1 - ges / 100.0) / n) * 100.0 if n > 0 else ges
        return (round(bp, 2), round(rig, 2), round(ec, 2))
    raus = []
    for tid in items:
        a, b = _drei(mb_opts or {}, tid), _drei(plan_opts or {}, tid)
        if a != b:
            raus.append((tid, a, b))
    return raus


def struktur_me_karten(ende, stufe_fn, rig_ec_fn, basis, me_vorgabe):
    """MY BLUEPRINTS MIT DEN STRUKTUR-BONI (emm445, Nutzer: "ja genau so" auf
    "Rig-Boni der Strukturen (Material und Jobkosten) auch in My Blueprints
    einrechnen - der Bauplan waere nur noch durch Decryptor, Skills und
    Bestand besser, nie schlechter").

    Je Item die Struktur SEINER STUFE (`stufe_fn(tid)`; das Endprodukt der
    Zeile `ende` -> "endproduct", ausser es ist eine Reaktion - wie
    `_bau_stufe_fuer_item`), `rig_ec_fn(tid, stufe)` -> (Rig-ME %, Rollen-
    ME %). Blaupausen-ME bleibt die von My Blueprints (`basis` je Produkt,
    sonst `me_vorgabe`) - der Bauplan nimmt seine genaue ME, wird also nur
    besser. Kombiniert wie im Spiel und im Bauplan: EINE Formel
    (`industry.me_invented_pct`, multiplikativ).
    -> {"me_map", "me_map_reaction", "rig_me_map", "ec_me_map"}. Rein."""
    from .. import industry as _ind

    def _stufe(tid):
        st = stufe_fn(tid)
        if tid == ende and not str(st).startswith("reaction"):
            st = "endproduct"
        return st

    def _re(tid):
        return rig_ec_fn(tid, _stufe(tid))

    # basis: {tid: ME} oder Funktion tid -> ME (emm447: Kategorie-Regel
    # des Bauplans je Item).
    if callable(basis):
        _bas = basis
    else:
        _bd = basis or {}

        def _bas(t):
            return _bd.get(t, me_vorgabe)
    return {
        "me_map": FaulKarte(lambda t: _ind.me_invented_pct(
            _bas(t), *_re(t)), "me_map"),
        "me_map_reaction": FaulKarte(lambda t: _ind.me_invented_pct(
            0.0, *_re(t)), "me_map_reaction"),
        "rig_me_map": FaulKarte(lambda t: (_re(t)[0] or None), "rig_me_map"),
        "ec_me_map": FaulKarte(lambda t: (_re(t)[1] or None), "ec_me_map"),
    }



def gelieferte_je_charakter(jobs, tid, act, seit_ts, ts_fn):
    """Gelieferte Jobs EINER Blaupause und Aktivitaet seit `seit_ts`, je
    Charakter gezaehlt (emm1264) -> {char_id: Anzahl}; Jobs ohne
    Charakter-Angabe stehen unter None. Jede `job_id` zaehlt einmal (ein
    Corp-Job kann in zwei Antworten stehen). `ts_fn` macht aus dem
    ESI-Startdatum einen Zeitstempel (None = unlesbar -> zaehlt nicht)."""
    pool, gesehen = {}, set()
    for j in (jobs or ()):
        try:
            if (int(j.get("product_type_id") or 0) != int(tid)
                    or int(j.get("activity_id") or 0) != int(act)):
                continue
            jc = j.get("char_id")
            jc = int(jc) if jc is not None else None
        except (AttributeError, TypeError, ValueError):
            continue
        ts = ts_fn(j.get("start_date"))
        if ts is None or float(ts) < float(seit_ts):
            continue
        jid = j.get("job_id")
        if jid is not None:
            if jid in gesehen:
                continue
            gesehen.add(jid)
        pool[jc] = pool.get(jc, 0) + 1
    return pool


def gelieferte_nehmen(pool, cid, brauch=1, fremde=False):
    """Gibt `pool` (aus `gelieferte_je_charakter`) `brauch` gelieferte Jobs
    fuer den Charakter `cid` her? Dann True und sie sind VERBRAUCHT - eine
    zweite Zeile desselben Charakters bekommt nur den Rest. Eigene Jobs
    zuerst, danach solche ohne Charakter-Angabe (None). Reicht es nicht,
    bleibt der Pool unberuehrt.

    `fremde=True` (emm1265, Nutzer 05.12.2026: "faehrt ein anderer charakter
    den job ist egal, hauptsache job ist erledigt, kann ausgegraut werden"):
    danach zaehlen auch die UEBRIGEN Jobs anderer Charaktere. Der Aufrufer
    fragt damit erst im ZWEITEN Durchgang - nachdem jede Zeile ihre eigenen
    genommen hat -, sonst naehme die erste Zeile der zweiten die Jobs weg.
    Die ANZAHL zaehlt weiter: ein gelieferter Job deckt nie zwei."""
    try:
        kc = int(cid)
    except (TypeError, ValueError):
        kc = None
    nimm = max(1, int(brauch or 1))
    eigen = int(pool.get(kc, 0) or 0) if kc is not None else 0
    ohne = int(pool.get(None, 0) or 0)
    andere = sorted((k for k in pool if k is not None and k != kc),
                    key=str) if fremde else []
    if eigen + ohne + sum(int(pool.get(k, 0) or 0) for k in andere) < nimm:
        return False
    aus_eigen = min(eigen, nimm)
    if kc is not None:
        pool[kc] = eigen - aus_eigen
    rest = nimm - aus_eigen
    aus_ohne = min(ohne, rest)
    pool[None] = ohne - aus_ohne
    rest -= aus_ohne
    for k in andere:
        if rest <= 0:
            break
        hat = int(pool.get(k, 0) or 0)
        weg = min(hat, rest)
        pool[k] = hat - weg
        rest -= weg
    return True


def buy_order_preis(buy_max, sell_preis, broker, ueberbieten):
    """Was EIN Stueck kostet, wenn es per eigener Buy-Order gekauft wird -
    oder None, wenn dafuer der Sell-Preis gilt (emm1444, herausgeloest aus
    `buy_order_material`, damit die ENTSCHEIDUNG des Plans im Buy-Modus und
    die Buy-Karten des Fensters DIESELBE Regel rechnen - Regel 9).

    Preis = `ueberbieten(beste Buy-Order)` x (1 + Broker Fee). None, wenn
    es am Hub keine Buy-Order gibt oder die Order samt Gebuehr nicht unter
    dem Sofortkauf laege (niemand stellt so eine Order). Rein."""
    try:
        bm = float(buy_max or 0.0)
        sp = float(sell_preis or 0.0)
        brk = max(0.0, float(broker or 0.0))
    except (TypeError, ValueError):
        return None
    if bm <= 0:
        return None
    bo = float(ueberbieten(bm) or 0.0) * (1.0 + brk)
    if bo > 0 and (sp <= 0 or bo < sp):
        return bo
    return None


class BuyOrderPreis:
    """DIE PREISFUNKTION DES PLANS IM BUY-MODUS (emm1445): was ein Stueck
    kostet, wenn es per eigener Buy-Order gekauft wird (`buy_order_preis`:
    Tick ueber der besten Order + Broker Fee) - und der Sell-Preis, wo es
    keine (guenstigere) Buy-Order gibt.

    emm1444 hatte damit nur ENTSCHIEDEN und weiter zu Sell-Preisen gebucht.
    Die Durchsicht am selben Abend fand die Folgen: Plan-Karten,
    Kostenbasis der Sell list, Kosten je Endprodukt, Mindestpreis,
    Rezept-Baum und Reprocessing blieben auf Sell-Preisen, waehrend oben
    Buy-Zahlen standen. Jetzt RECHNET der ganze Plan mit dieser Funktion -
    wie mit jeder anderen Preisfunktion, eine Wahrheit.

    `stand()` ist der Preisstand fuer den Plan-Fingerabdruck
    (`opts["_bo_fp"]`), weil die Preisfunktion selbst dort nicht steht."""

    def __init__(self, buy_max, sell_fn, broker, ueberbieten):
        self.buy_max = dict(buy_max or {})
        self.sell_fn = sell_fn
        self.broker = float(broker or 0.0)
        self.ueberbieten = ueberbieten

    def order_preis(self, tid):
        """Der Buy-Order-Preis allein - None, wo der Sell-Preis gilt."""
        bm = self.buy_max.get(tid)
        if not bm:
            return None
        return buy_order_preis(bm, self.sell_fn(tid), self.broker,
                               self.ueberbieten)

    def __call__(self, tid):
        bo = self.order_preis(tid)
        return bo if bo is not None else self.sell_fn(tid)

    def stand(self):
        return (round(self.broker, 6), len(self.buy_max),
                round(sum(self.buy_max.values()), 2))

    def __repr__(self):
        # FEST (emm1446): die Funktion steht im Buy-Modus als
        # `stock_price_fn` in den Optionen des Plans, und die gehen in
        # seinen Fingerabdruck. Mit der Speicheradresse im repr griffe der
        # Plan-Cache nie. Der Preisstand steht in `opts["_bo_fp"]`.
        return "<BuyOrderPreis>"


def buy_order_weit(buy, buy_max, sell_preis, broker, ueberbieten,
                   anteil=0.5):
    """Posten der Einkaufsliste, deren Buy-Order-Preis WEIT unter dem
    Sell-Preis liegt (emm1445, gemessen am 14.12.2026 in Jita: Nuclear
    Pulse Generator beste Buy-Order 352 ISK, Sell 17'290). So eine Order
    fuellt sich womoeglich nie - der Plan rechnet trotzdem damit. Das wird
    GENANNT, nicht verschwiegen. -> [(tid, order_preis, sell_preis)],
    groesster Abstand zuerst; `anteil` = Grenze (Order < Anteil x Sell)."""
    aus = []
    for tid, menge in (buy or {}).items():
        try:
            if float(menge or 0) <= 0:
                continue
            sp = float(sell_preis(tid) or 0.0)
        except (TypeError, ValueError):
            continue
        bo = buy_order_preis((buy_max or {}).get(tid), sp, broker, ueberbieten)
        if bo is not None and sp > 0 and bo < float(anteil) * sp:
            aus.append((tid, bo, sp))
    aus.sort(key=lambda x: (x[1] / x[2], x[0]))
    return aus


def buy_order_material(buy, buy_max, sell_preis, broker, ueberbieten):
    """Was die Einkaufsliste eines Bauplans kostet, wenn sie ueber BUY-ORDERS
    gekauft wird statt sofort aus den Sell-Orders (emm1258, Nutzer
    05.12.2026: "jetzt moechte ich switchen auf eine ansicht mit Buy preisen
    also wenn ich alle meine fehlenden benoetigten Materialien ueber Buy
    order einkaufen wuerde"). Rein, ohne Fenster.

    Je Posten: Preis = `ueberbieten(beste Buy-Order)` (ein Tick darueber -
    dieselbe Funktion wie der Knopf "Buy" der Shopping list) x (1 + Broker
    Fee der Buy-Order). Drei Sicherungen, alle hin zur TEUREREN Seite oder
    zur ehrlichen Auskunft (Regel 3):
      * gibt es am Hub KEINE Buy-Order, bleibt der Posten beim Sell-Preis;
      * waere die Buy-Order samt Gebuehr TEURER als der Sofortkauf, gilt
        der Sell-Preis (niemand stellt so eine Order);
      * ohne jeden Preis zaehlt der Posten 0 und wird GENANNT.
    -> {"mat": Summe, "mit_order": [tid], "sell_preis": [tid],
        "ohne_preis": [tid]} - ohne Fracht, die rechnet der Aufrufer wie
    im Orderbuch-Zweig dazu."""
    try:
        brk = max(0.0, float(broker or 0.0))
    except (TypeError, ValueError):
        brk = 0.0
    mat = 0.0
    brk_sum = 0.0
    mit, sell, ohne = [], [], []
    for tid, menge in (buy or {}).items():
        try:
            q = float(menge or 0)
        except (TypeError, ValueError):
            continue
        if q <= 0:
            continue
        try:
            bm = float((buy_max or {}).get(tid) or 0.0)
        except (TypeError, ValueError):
            bm = 0.0
        try:
            sp = float(sell_preis(tid) or 0.0)
        except (TypeError, ValueError):
            sp = 0.0
        bo = buy_order_preis(bm, sp, brk, ueberbieten)
        if bo is not None:
            mat += q * bo
            # (emm1450) der Broker-Anteil: Preis = Order x (1 + Broker)
            brk_sum += q * bo * brk / (1.0 + brk)
            mit.append(tid)
        elif sp > 0:
            mat += q * sp
            sell.append(tid)
        else:
            ohne.append(tid)
    return {"mat": mat, "mit_order": mit, "sell_preis": sell,
            "ohne_preis": ohne, "broker": brk_sum}


def einkauf_posten(rows, feld, baut, nur_tids=None):
    """Die Posten, die der Einkaufs-Dialog wirklich kopiert bzw. in den
    Wagen legt - EINE Stelle (Regel 9).

    Entstanden in emm546, weil die neue Volumen-Zeile unter der Liste
    sonst ihre eigene Auswahl getroffen haette: zwei Listen, zwei
    Volumen, und genau an so einem Auseinanderlaufen ist die
    Fracht-Frage des Nutzers hochgekommen (emm545, `buy_map` gegen
    `buy_surplus`).

    Die drei Regeln stehen deshalb nur noch hier:
      * Was der Plan SELBST BAUT, wird nicht gekauft (Sitzung 20, an
        seiner Appraisal belegt: sonst zahlt man die Komponente UND ihr
        Material).
      * Menge <= 0 faellt weg.
      * Ein unaufgeloester Name ("#16642") kann von EVE-Multibuy nicht
        gelesen werden - lieber benennen als still mitschicken.

    `feld` ist der Mengen-Schluessel der Zeile ("missing"/"cart_qty"),
    die Menge ist die ROHMENGE ohne Puffer (den rechnet der Aufrufer mit
    `_buy_surplus_qty`, auch das nur an einer Stelle).

    `nur_tids` (emm783, Nutzer-Screenshot 31.10.2026: Megacyte trotz
    entferntem Haken mitkopiert): None = alle Zeilen wie bisher; eine
    Menge = NUR diese type_ids kommen in die Liste. Der Kopier-Dialog
    reicht hier seine ANGEHAKTEN Zeilen durch - ein von Hand entfernter
    Haken heisst "nicht kaufen", und der gilt vor allen anderen Regeln
    (eine abgewaehlte Zeile zaehlt auch nicht als "ohne Namen" oder
    "wird gebaut").

    Rueckgabe: (posten, ohne_namen, gebaut_raus) -
    posten = [(tid, name, rohmenge)] in der Reihenfolge von `rows`.
    """
    _baut = set()
    for _b in (baut or ()):
        try:
            _baut.add(int(_b))
        except Exception:
            continue
    posten, ohne_namen, gebaut = [], [], []
    for r in (rows or ()):
        try:
            tid = int(r.get("tid"))
        except Exception:
            continue
        if nur_tids is not None and tid not in nur_tids:
            continue
        name = (r.get("name") or "").strip()
        # "TROTZDEM KAUFEN" GILT (emm796, Audit 31.10.2026, M7): drei
        # Tooltips des Kopier-Dialogs versprechen, dass ein BEWUSST
        # gesetzter Haken ein plan-gebautes Item kauft ("ticking there
        # explicitly means 'buy anyway'") - der Filter hier warf es
        # trotzdem raus; der einzige Nachkauf-Weg fuer verlorene
        # Eigenbau-Zwischenprodukte war damit tot. Mit Haken-Filter
        # (`nur_tids` gesetzt) heisst ein angehaktes Bau-Item also KAUFEN;
        # ohne Haken-Filter (None, z.B. "Einkauf jetzt") bleibt die alte
        # Schutzregel: Selbstgebautes wird nie still mitgekauft.
        if tid in _baut and nur_tids is None:
            gebaut.append(name or f"#{tid}")
            continue
        try:
            # AUFRUNDEN, NIE ABSCHNEIDEN (emm796, Audit 31.10.2026, G5):
            # Plan-Mengen sind floats; int() haette aus 4'799.999 still
            # 4'799 gemacht - 1 Stueck zu wenig gekauft (Regel 3).
            import math as _m796
            q = int(_m796.ceil(float(r.get(feld) or 0) - 1e-9))
        except Exception:
            q = 0
        if q <= 0:
            continue
        if not name or name.startswith("#"):
            ohne_namen.append(name or f"#{tid}")
            continue
        posten.append((tid, name, q))
    return posten, ohne_namen, gebaut


# ----------------------------------------------------------------------
# BLAUPAUSEN-STAND EINES EINGEFRORENEN PLANS (emm681)
# ----------------------------------------------------------------------
# Nutzer 24.10.2026: "Aber der Plan sollte nicht staendig neu verteilen
# denn durch dass das meine ingame bauschleifen einfach mal mehrere
# Stunde oder Tage laufen, sollte ja klar sein was in Zukunft im Hangar
# landet und was nicht."
#
# GEMESSEN (seine echte Planer-Diagnose vom 23.10.2026, Plan -1, 26 Jobs,
# 7 Charaktere):
#   * `schedule_build` ist bei IDENTISCHER Eingabe deterministisch -
#     zweimal derselbe Lauf gibt zweimal dieselbe Zuteilung.
#   * Von allen Eingaben bewegen sich nur ZWEI von selbst:
#     `per_item_cap` (wie viele eigene Blaupausen-Kopien) und
#     `per_item_runs_cap` (Runs je Kopie). Beide kommen aus dem
#     ESI-Blaupausen-Cache - und der schrumpft, waehrend er baut, weil
#     verbrauchte Kopien im Spiel verschwinden.
#   * Folge, nachgerechnet: drei verbrauchte Kopien auf vier Reaktionen
#     reichen, damit Ferrogel von "Leziris Getflow" zu "Fredy" springt,
#     188 Runs Crystalline Carbonide den Charakter wechseln und die
#     Gesamtdauer von 20,84 auf 22,75 Tage steigt. Angebrochene
#     Endprodukt-Kopien verschieben ebenfalls Runs zwischen Charakteren.
#
# DESHALB WIRD NICHT DIE ZUTEILUNG GESPEICHERT, SONDERN IHRE EINGABE.
# Das ist die kleinere und die ehrlichere Aenderung: die Zuteilung
# entsteht weiterhin jedes Mal aus demselben Planer - sie faellt nur
# gleich aus, weil er dieselbe Frage gestellt bekommt. Eine gespeicherte
# Zuteilung muesste dagegen gegen den uebrigen Ablauf (Stufenzeiten,
# Teile, Kalender) konsistent gehalten werden; jede Luecke darin waere
# ein neuer stiller Fehler.

def kopien_zu_klein(zeilen, kopien, laufend=()):
    """JOBS, DIE MIT KEINER HEUTIGEN KOPIE STARTEN (emm1648).
    Discord 25.12.2026: ein eingefrorener Plan zeigte "1x 37 runs", obwohl
    vier Kopien mit 7 bis 10 Runs da waren - er rechnet mit den Blaupausen
    von damals, und das stand nur in einem Tooltip.
    `zeilen` = [(tid, Name, groesster offener Job)], `kopien` = {tid: [Runs
    je eigene Kopie]} (nur Items ohne Original). Laeuft schon ein Job des
    Items, steckt seine Kopie darin und fehlt in der Liste - dann keine
    Aussage. -> [(Name, Job, groesste Kopie)], je Item einmal. Rein."""
    aus = {}
    _lauf = {int(x) for x in (laufend or ())}
    for tid, name, job in (zeilen or ()):
        ks = (kopien or {}).get(tid)
        if ks and int(tid) not in _lauf and int(job) > max(ks):
            alt = aus.get(tid)
            if alt is None or job > alt[1]:
                aus[tid] = (str(name), int(job), int(max(ks)))
    return sorted(aus.values())


def bp_stand_kopien(stand):
    """{tid: [Runs je Kopie]} aus einem festgehaltenen Blaupausen-Stand
    (emm1648). Ein Stand von VOR dem Umbau hat das Feld nicht -> {}: der
    eingefrorene Plan verteilt weiter genau wie bisher, bis der Nutzer
    "Redistribute" drueckt."""
    aus = {}
    for _k, _v in ((stand or {}).get("kopien") or {}).items():
        try:
            aus[int(_k)] = [int(x) for x in _v]
        except (TypeError, ValueError):
            continue
    return aus


def bp_stand_packen(cap, runs_cap, build_runs, frost_ts, kopien=None):
    """Den Blaupausen-Stand JSON-fest machen (Regel: alles, was durch
    settings.json geht, kommt als STRING zurueck - emm672 hat gezeigt,
    was ein uebersehener Zahlenschluessel kostet).

    ZWEI GUELTIGKEITS-SCHLUESSEL werden mitgespeichert:
      * `tids` - die Items des Plans. Aendert der Nutzer den Plan, passt
        der Stand nicht mehr und wird neu genommen.
      * `frost_ts` - der Zeitpunkt des Einfrierens. Wer auftaut, etwas
        aendert und neu einfriert, bekommt einen neuen Stand, ohne dass
        dafuer irgendwo ein Loeschen stehen muss. Eine Gueltigkeit, die
        sich von selbst ergibt, kann man nicht vergessen."""
    def _m(d):
        out = {}
        for _k, _v in (d or {}).items():
            try:
                _ki, _vi = int(_k), int(_v or 0)
            except (TypeError, ValueError):
                continue
            if _vi >= 1:
                out[str(_ki)] = _vi
        return out
    _tids = []
    for _t in (build_runs or {}):
        try:
            _tids.append(int(_t))
        except (TypeError, ValueError):
            continue
    try:
        _ft = float(frost_ts or 0)
    except (TypeError, ValueError):
        _ft = 0.0
    # STAND-FASSUNG (emm684). Die erste Fassung entstand mit einer zu
    # schwachen Bremse und konnte einen Stand festhalten, in dem der
    # ESI-Blaupausen-Cache gar nichts beigesteuert hatte. Solche Staende
    # liegen jetzt in echten settings.json - sie muessen verworfen
    # werden, und zwar ohne dass irgendwo ein Aufraeum-Schritt noetig
    # ist, den man vergessen kann. Die Fassungsnummer erledigt das: wer
    # sie nicht traegt, gilt als ungueltig.
    return {"cap": _m(cap), "runs_cap": _m(runs_cap),
            "tids": sorted(_tids), "frost_ts": _ft, "v": 2,
            # (emm1648) nur wenn es etwas zu merken gibt
            **({"kopien": {str(int(a)): [int(x) for x in b]
                           for a, b in kopien.items()}} if kopien else {})}


def bp_cap_behalten(live, vor, vor_runs_cap, vor_kopien, sde_cap):
    """{type_id: Originale}, die der vorige Blaupausen-Stand kannte und der
    neue Abruf nicht mehr (emm1886) - rein.

    NUTZER 30.12.2026: "die blueprints im Corp hangar liegen.. ich mache das
    um Corp Jobs zu starten, habe aber keine Directr rolle deswegen findet
    moma keine Blueprints ... wir muessen das so machen, dass das die Runs
    nicht einfach so verstellt wenn die Blueprints mal einen Moment weg
    sind". GEMESSEN: "Redistribute" nahm in diesem Moment einen neuen Stand,
    20 Items verloren Formeln (z. B. 25 -> 15).

    Der Aufrufer fragt nur, wenn eine Corp ohne Director-Rolle dabei ist -
    nur dann heisst "nicht gemeldet" nicht "weg". NUR ORIGINALE: Kopien
    werden verbraucht, ihr Rueckgang ist echt (erkennbar am Runs-Deckel, der
    nicht aus EVEs Regeln stammt, oder an gemerkten Kopien)."""
    aus = {}
    for t, n in (vor or {}).items():
        if int(n or 0) <= int((live or {}).get(t) or 0):
            continue
        if (vor_kopien or {}).get(t):
            continue
        rc = (vor_runs_cap or {}).get(t)
        if rc and rc != (sde_cap or {}).get(t):
            continue
        aus[t] = int(n)
    return aus


def bp_stand_lesen(stand, build_runs, frost_ts):
    """(cap, runs_cap) mit ZAHLEN-Schluesseln, oder (None, None).

    (None, None) heisst "nimm den Live-Stand": entweder gibt es noch
    keinen gespeicherten, oder er beschreibt einen anderen Plan oder ein
    anderes Einfrieren. Im Zweifel lieber neu rechnen als mit einem
    fremden Stand planen (Regel 3)."""
    if not isinstance(stand, dict):
        return None, None
    # Fassung 1 stammt aus der zu schwachen Bremse (emm684) - verwerfen.
    if int(stand.get("v") or 0) < 2:
        return None, None
    try:
        _ft = float(frost_ts or 0)
    except (TypeError, ValueError):
        _ft = 0.0
    try:
        _ft_alt = float(stand.get("frost_ts") or 0)
    except (TypeError, ValueError):
        _ft_alt = 0.0
    # Ein Stand ohne Einfrier-Zeitpunkt ist kein gueltiger Stand: er
    # koennte aus einem frueheren Einfrieren stammen, und das waere die
    # Art von stiller Altlast, die spaeter niemand mehr zuordnet.
    if _ft <= 0 or _ft_alt <= 0 or abs(_ft - _ft_alt) > 1.0:
        return None, None
    _soll = []
    for _t in (build_runs or {}):
        try:
            _soll.append(int(_t))
        except (TypeError, ValueError):
            continue
    _hat = []
    for _t in (stand.get("tids") or ()):
        try:
            _hat.append(int(_t))
        except (TypeError, ValueError):
            continue
    if sorted(_soll) != sorted(_hat):
        return None, None

    def _m(d):
        out = {}
        for _k, _v in (d or {}).items():
            try:
                _ki, _vi = int(_k), int(_v or 0)
            except (TypeError, ValueError):
                continue
            if _vi >= 1:
                out[_ki] = _vi
        return out
    return _m(stand.get("cap")), _m(stand.get("runs_cap"))


def menge_aus_volumen(volumen, tage, prozent):
    """MENGEN-VORSCHLAG AUS DEM HANDELSVOLUMEN (emm987, Nutzer 22.11.2026:
    "25% bauen vom taeglichen Handelsvolumen ... oder 300% wenn man den
    Markt fuer die naechsten 3 Tage auffuellen will").

        Menge = Volumen / Tage x Prozent / 100, AUFgerundet, mindestens 1

    `volumen` = gehandelte Stueck ueber `tage` Tage (Region des Verkaufs-
    Hubs, Kauf- und Verkaufsorder zusammen - ESI trennt sie nicht).
    Ohne Volumen, ohne Tage oder ohne Prozent -> None (kein Vorschlag,
    keine erfundene 1)."""
    import math
    try:
        v, tg, p = float(volumen or 0), float(tage or 0), float(prozent or 0)
    except (TypeError, ValueError):
        return None
    if v <= 0 or tg <= 0 or p <= 0:
        return None
    return max(1, int(math.ceil(v / tg * p / 100.0 - 1e-9)))


def plan_skill_bedarf(bps, req_map):
    """ALLE PFLICHT-SKILLS EINES BAUPLANS (emm1068, Nutzer 27.11.2026: "alle
    noetigen skills (mindestanforderungen) fuer diesen Bauplan").
    `bps` = [(blueprint_id, activity_id)] - jede Blaupause, die der Plan
    faehrt; `req_map` = `industry.bp_job_skills_map()`.
    Rein -> {skill_id: {"level": hoechste verlangte Stufe, "akt": {activity},
    "bps": Anzahl Blaupausen, die ihn verlangen}}."""
    out = {}
    for bp, akt in set(bps or ()):
        for sid, lvl in ((req_map or {}).get((bp, akt)) or {}).items():
            e = out.setdefault(int(sid), {"level": 0, "akt": set(), "bps": 0})
            e["level"] = max(e["level"], int(lvl or 0))
            e["akt"].add(int(akt))
            e["bps"] += 1
    return out


# DIE SECHS SLOT-SKILLS (emm1125, Nutzer-Bild 29.11.2026 aus dem
# Industriefenster: "diese skills fehlen noch in tools -> skills"). Sie sind
# keine Pflicht-Skills (kein Job verlangt sie), bestimmen aber, wie viele
# Jobs ein Charakter gleichzeitig faehrt. IDs = `industry._SLOT_SKILLS_*`;
# die Namen sind die EVE-Namen (Rueckfall, wenn der Namens-Cache sie nicht
# kennt). (id, name, art)
SLOT_SKILLS = (
    (3387, "Mass Production", "mfg"),
    (24625, "Advanced Mass Production", "mfg"),
    (3406, "Laboratory Operation", "sci"),
    (24624, "Advanced Laboratory Operation", "sci"),
    (45748, "Mass Reactions", "react"),
    (45749, "Advanced Mass Reactions", "react"),
)
SLOT_SKILL_GUT = 4          # ab hier gruen; darunter gelb, 0 rot


def chars_mit_rolle(chars, settings, rollen_keys):
    """NUR WER AM PLAN MITBAUT (emm1380, Nutzer 12.12.2026 am Fenster "Skills
    for this build plan": "Fredy und Lezaar kommen in der Liste vor obwohl
    sie nichts an dem Bauplan machen laut runplanner so angegeben").
    `chars` = [(cid, name)], `rollen_keys` = die Einstellungen der Karte
    "Build characters" (End / Comp / React / Inv / Copy). -> (Liste, Zahl
    der weggelassenen). Hat KEINER eine Rolle, bleiben alle stehen - ein
    leeres Fenster sagt nichts."""
    mit = set()
    for k in (rollen_keys or ()):
        for c in ((settings or {}).get(k) or []):
            try:
                mit.add(int(c))
            except (TypeError, ValueError):
                continue
    aus = [(c, n) for c, n in (chars or []) if int(c) in mit]
    if not aus:
        return list(chars or []), 0
    return aus, len(chars) - len(aus)


def skill_zelle(stufe, noetig):
    """Farb-Urteil EINER Zelle im Fenster "Skills for this plan":
    None (nicht geladen) -> None; Stufe 0 -> "null" (ROT, Nutzer: "mit roter
    Farbe wird markiert bei welchem charakter noch lvl 0 ist"); unter der
    Mindeststufe -> "wenig"; sonst "ok". Rein."""
    if stufe is None:
        return None
    try:
        v, n = int(stufe), int(noetig or 0)
    except (TypeError, ValueError):
        return None
    if v <= 0:
        return "null"
    return "ok" if v >= n else "wenig"


def plan_gesamtzeit(vor_s, end_s, copy_s=0, inv_s=0):
    """GESAMTZEIT EINES BAUPLANS MIT COPYING UND INVENTION (emm1082, Nutzer
    27.11.2026: "Copying und Inventions tragen nur dann zur gesamtzeit hinzu
    wenn sie laenger dauern als alles andere ... man braucht die erfundenen
    T2 kopien erst beim Endprodukt ... ansonsten muss man warten mit
    Endprodukten bauen bis die T2 copys fertig sind").

    `vor_s`  = alles VOR den Endprodukten (Fuel, Reaktionen, Komponenten),
    `end_s`  = die Endprodukt-Stufe,
    `copy_s` + `inv_s` = Kopieren, DANACH Invention (nacheinander - erst
    aus der Kopie wird erfunden); beides laeuft NEBEN `vor_s` her.
    Die Endprodukte starten, wenn BEIDES fertig ist:
        gesamt = max(vor, copy + inv) + end
    Rein -> (gesamt, wartezeit) - wartezeit > 0 heisst: die Endprodukte
    warten so lange auf die T2-Kopien."""
    def _z(x):
        try:
            return max(0.0, float(x or 0))
        except (TypeError, ValueError):
            return 0.0
    vor, end, sci = _z(vor_s), _z(end_s), _z(copy_s) + _z(inv_s)
    return max(vor, sci) + end, max(0.0, sci - vor)


def stufen_luft(vor_s, end_s, copy_s=0, inv_s=0, gesamt_s=None):
    """WAS SCHNELLERE STUFEN HOECHSTENS SPAREN (emm1491). Die Endprodukte
    starten erst, wenn Fuel/Reaktionen/Komponenten (`vor_s`) UND Copying +
    Invention fertig sind (`plan_gesamtzeit`). Kuerzer als Copying +
    Invention wird das Warten also nie - mehr Blaupausen oder Slots fuer die
    Stufen davor sparen hoechstens `vor - (copy + inv)`.
    -> (science_s, luft_s, begrenzt): `begrenzt` = eine Gesamtzeit
    `gesamt_s` (z. B. "mit unbegrenzt vielen Blaupausen") steht schon an
    dieser Untergrenze (auf eine Minute). Rein."""
    def _z(x):
        try:
            return max(0.0, float(x or 0))
        except (TypeError, ValueError):
            return 0.0
    sci = _z(copy_s) + _z(inv_s)
    luft = max(0.0, _z(vor_s) - sci)
    begrenzt = bool(sci > 0 and gesamt_s is not None
                    and _z(gesamt_s) <= sci + _z(end_s) + 60.0)
    return sci, luft, begrenzt


AUTO_PLAN_ZIELE = ("profit", "zeit")


# ---------------------------------------------------------------------------
# MEHRERE BAUPLAENE GLEICHZEITIG (emm1094, Nutzer 28.11.2026: "aktuell achtet
# moma nicht darauf ob blueprints in benutzung sind ... wenn ich aber diese
# Bauplaene gleichzeitig bauen will ..." -> "MoMa verteilt die verfuegbaren
# Charakter und Slots und Blaupausen automatisch ... so dass die Plaene halt
# in etwa gleich lange brauchen").
#
# EINHEITEN DER VERTEILUNG: je Charakter die ROLLE ("ein Charakter kann bei
# Plan 1 Build und bei Plan 2 React") und je Blaupause/Formel die STUECKZAHL.
# Gerechnet wird mit dem Run planner selbst (`industry.schedule_build`) auf
# den Eingaben, die jeder Plan beim Speichern ablegt (`planer_eingabe`) -
# keine zweite Rechnung (Regel 8a).
PAR_ROLLEN = (("mfg", "bau_build_chars", "can_mfg", "mfg_slots"),
              ("react", "bau_reaction_chars", "can_react", "reaction_slots"))
PAR_FORSCHUNG = ("bau_invention_chars", "bau_copy_chars")
PAR_UNENDLICH = float("inf")
# Hoechstens so viele Nachbesserungen nach dem Verteilen (emm1105).
PAR_NACHBESSERN = 12
# Hoechstens so viele Zuege je Plan beim Feilen (emm1106).
PAR_FEILEN = 10


def planer_eingabe_schlank(jobs, chars, kw):
    """Die Eingaben EINES Planerlaufs so klein, dass sie in den gespeicherten
    Plan passen (JSON): Jobs, Charaktere (von `all_skills` nur die Skills, die
    die Jobs wirklich brauchen) und die uebrigen Parameter. `kw` = die
    Schluesselwort-Argumente von `schedule_build` (per_item_cap mit dem
    BESITZ, nicht mit einer schon verkleinerten Zahl)."""
    noetig = set()
    js = []
    for j in (jobs or []):
        sk = sorted(int(x) for x in (j.get("sci_skills") or ()))
        noetig.update(sk)
        js.append({"tid": int(j["tid"]), "name": str(j.get("name") or ""),
                   "runs": int(j.get("runs") or 0),
                   "activity": int(j.get("activity") or 0),
                   "base_time": float(j.get("base_time") or 0),
                   "is_end": bool(j.get("is_end")),
                   "is_fuel": bool(j.get("is_fuel")),
                   "is_unrefined": bool(j.get("is_unrefined")),
                   "reaction_tier": j.get("reaction_tier"),
                   "te_factor": j.get("te_factor"),
                   # (emm1648) Runs der einzelnen Kopien, nur wo verschieden
                   **({"bpc_runs": [int(x) for x in j["bpc_runs"]]}
                      if j.get("bpc_runs") else {}),
                   "sci_skills": sk})
    cs = []
    for c in (chars or []):
        alle = c.get("all_skills") or {}
        cs.append({"id": int(c["id"]), "name": str(c.get("name") or ""),
                   "mfg_slots": int(c.get("mfg_slots") or 0),
                   "reaction_slots": int(c.get("reaction_slots") or 0),
                   "can_mfg": bool(c.get("can_mfg")),
                   "can_react": bool(c.get("can_react")),
                   # DIE END-ROLLE GEHOERT DAZU (emm1221). GEMESSEN
                   # 03.12.2026: die gespeicherte Eingabe von "All 4
                   # Mainfaction Ships" rechnete nachgespielt End product
                   # 16,36 d, das Fenster 9,31 d - ohne `can_end` faellt
                   # der Planer auf `can_mfg` zurueck, und statt 16
                   # Charakteren bauten nur die 6 mit der
                   # Komponenten-Rolle die Endprodukte. Alt-Eintraege ohne
                   # das Feld behalten den Rueckfall.
                   "can_end": bool(c.get("can_end", c.get("can_mfg"))),
                   "mfg_time": float(c.get("mfg_time", 1.0) or 1.0),
                   "react_time": float(c.get("react_time", 1.0) or 1.0),
                   "all_skills": {str(s): int(alle.get(s) or 0)
                                  for s in sorted(noetig) if s in alle}})

    def _ints(d):
        return {str(int(a)): int(b) for a, b in (d or {}).items()}
    return {"jobs": js, "chars": cs,
            "te_factor": float(kw.get("te_factor", 1.0) or 1.0),
            "mfg_bp": int(kw.get("mfg_bp") or 1),
            "react_bp": int(kw.get("react_bp") or 1),
            "end_bp": int(kw.get("end_bp") or 1),
            "fuel_ids": sorted(int(x) for x in (kw.get("fuel_ids") or ())),
            "per_item_cap": _ints(kw.get("per_item_cap")),
            "per_item_runs_cap": _ints(kw.get("per_item_runs_cap")),
            "per_item_chars": {str(int(a)): sorted(int(x) for x in b)
                               for a, b in (kw.get("per_item_chars") or {}).items()},
            # (emm1872) eine alte Eingabe ohne das Feld verteilt wie damals
            "ganz_stufen": [str(x) for x in (kw.get("ganz_stufen") or ())]}


def planer_eingabe_aufruf(e, chars=None, cap=None):
    """(jobs, chars, kwargs) fuer `industry.schedule_build` aus einer
    gespeicherten Eingabe. `chars` / `cap` ersetzen die gespeicherten Werte
    (die Verteilung probiert andere Charaktere und Stueckzahlen)."""
    jobs = []
    for j in (e.get("jobs") or []):
        j2 = {a: b for a, b in j.items() if b is not None}
        j2["sci_skills"] = set(j.get("sci_skills") or ())
        jobs.append(j2)
    cs = []
    for c in (chars if chars is not None else (e.get("chars") or [])):
        c2 = dict(c)
        c2["all_skills"] = {int(a): int(b) for a, b in
                            (c.get("all_skills") or {}).items()}
        cs.append(c2)

    def _ints(d):
        return {int(a): int(b) for a, b in (d or {}).items()}
    kw = {"te_factor": float(e.get("te_factor", 1.0) or 1.0),
          "mfg_bp": int(e.get("mfg_bp") or 1),
          "react_bp": int(e.get("react_bp") or 1),
          "end_bp": int(e.get("end_bp") or 1),
          "fuel_ids": set(int(x) for x in (e.get("fuel_ids") or ())),
          "per_item_cap": (_ints(cap) if cap is not None
                           else _ints(e.get("per_item_cap"))),
          "per_item_runs_cap": _ints(e.get("per_item_runs_cap")),
          "per_item_chars": ({int(a): set(int(x) for x in b) for a, b in
                              (e.get("per_item_chars") or {}).items()} or None),
          "ganz_stufen": tuple(e.get("ganz_stufen") or ()),
          "stage_ziel": {}}
    return jobs, cs, kw


# WAS BRAECHTE EINE BLAUPAUSE / FORMEL MEHR? (emm1378, Nutzer 12.12.2026:
# "koennte man buildtime anzeigen lassen von welcher Blueprint/reaction man
# mehr kaufen muesste damit der Plan schneller geht und wievie lschneller er
# waere?"). GEMESSEN vor dem Bau an seinem Plan (116 Sorten): nur zwei
# wirken, alles andere begrenzen die Job-Slots - eine Faustregel ("die
# laengste Zeile") haette das nicht gezeigt. Deshalb rechnet der Run planner
# selbst (Regel 8a), je Sorte einmal mit einer Blaupause mehr.
BP_MEHR_SCHWELLE_S = 600.0     # wie emm1123: unter 10 Minuten kein Vorschlag
BP_UNBEGRENZT = 999999
# "SINNVOLL BIS" (emm1486): hoechstens so viele weitere je Sorte werden
# durchprobiert, und nach so vielen Schritten ohne Gewinn ist Schluss.
BP_MEHR_SCHRITTE = 24
BP_MEHR_GEDULD = 3


def planer_kette(planen, regler, fest=False):
    """DIE LAEUFE DES RUN PLANNERS in derselben Folge wie
    `_fill_bauplan_schedule`: erst "so schnell wie moeglich", dann die
    Reglerstellung, dann `planer_schnellste` fuer die Stufen ohne Regler.
    Ein festgeschriebener Plan ("Build in parallel") bleibt beim ersten Lauf.
    `planen(stage_ziel)` -> Ergebnis von `schedule_build`. -> Ergebnis."""
    res = planen({})
    if fest:
        return res
    lo = dict(res.get("stage_min_times") or {})
    hi = dict(res.get("stage_max_times") or {})
    zs = regler_ziel_sekunden(regler, lo, hi)
    if zs:
        res = planen(zs)
    res, _zv = planer_schnellste(planen, zs, lo, hi, basis=res)
    return res


def planer_kette_zeit(res, copy_s=0, inv_s=0):
    """Gesamtzeit eines Planer-Ergebnisses MIT Copying/Invention - dieselbe
    Formel wie die Karte "Build time" (`plan_gesamtzeit`): eine kuerzere
    Komponenten-Stufe spart nichts, solange die Endprodukte ohnehin auf die
    T2-Kopien warten."""
    stt = res.get("stage_times") or {}
    end = float(stt.get("end") or 0)
    return float(plan_gesamtzeit(
        max(0.0, float(res.get("total_seconds") or 0) - end), end,
        copy_s, inv_s)[0])


def bp_mehr_sorten(assignments, cap, stufen_bp):
    """Die Sorten eines Planer-Ergebnisses mit der Stueckzahl, mit der der
    Planer rechnet: `cap[tid]`, sonst die Stufen-Zahl (`stufen_bp` =
    {"react", "end", "mfg"}) - wie `_cap_for` in `schedule_build`. Sorten,
    die als unbegrenzt zaehlen (Original der Endprodukt-Stufe), fehlen.
    -> [{"tid", "name", "stage", "stueck"}] in Planer-Reihenfolge."""
    aus, gesehen = [], set()
    for a in (assignments or []):
        try:
            tid = int(a.get("tid"))
        except (TypeError, ValueError, AttributeError):
            continue
        if tid in gesehen:
            continue
        gesehen.add(tid)
        stage = str(a.get("stage") or "")
        if stage.startswith("reaction") or stage == "unrefined":
            vorgabe = (stufen_bp or {}).get("react")
        elif stage == "end":
            vorgabe = (stufen_bp or {}).get("end")
        else:
            vorgabe = (stufen_bp or {}).get("mfg")
        try:
            eigen = int((cap or {}).get(tid) or 0)
            stueck = max(1, eigen if eigen else int(vorgabe or 1))
        except (TypeError, ValueError):
            continue
        if stueck >= BP_UNBEGRENZT:
            continue
        aus.append({"tid": tid,
                    "name": str(a.get("name") or a.get("item") or tid),
                    "stage": stage, "stueck": stueck})
    return aus


def blaupausen_mehr(planen_mit, zeit_von, cap, stufen_bp,
                    schwelle=BP_MEHR_SCHWELLE_S, progress=None):
    """JE SORTE: wie lange dauert der Plan mit EINER Blaupause/Formel mehr?

    `planen_mit(cap)` -> Planer-Ergebnis mit diesen Stueckzahlen (die ganze
    Kette, `planer_kette`); `zeit_von(res)` -> Sekunden (`planer_kette_zeit`).
    Rein, ohne Fenster - laeuft im Hintergrund.
    -> {"basis": s, "zeilen": [{tid, name, stage, stueck, spart, neu,
        bis, spart_bis, neu_bis}] (nur ab `schwelle`, groesste Ersparnis
        zuerst), "unbegrenzt": s (alle Sorten unbegrenzt; nie schlechter
        gemeldet als die beste Einzelzeile), "geprueft": Zahl der Sorten}

    SINNVOLL BIS (emm1486, Nutzer 18.12.2026: "sagt nur wie es waere haette
    ich 1 Blueprint mehr ... aber wieviele koennte ich wirklich mehr haben um
    alle slots zu fuellen?"): fuer jede Sorte, bei der EINE mehr schon etwas
    bringt, zaehlt der Planer weiter hoch - `bis` ist die Stueckzahl, bis zu
    der jede weitere noch mindestens `schwelle` spart, `spart_bis`/`neu_bis`
    die Ersparnis und die Bauzeit damit. Je Sorte ALLEIN gerechnet."""
    cap0 = {int(a): int(b) for a, b in (cap or {}).items()}
    res0 = planen_mit(dict(cap0))
    basis = float(zeit_von(res0))
    sorten = bp_mehr_sorten(res0.get("assignments"), cap0, stufen_bp)
    zeilen, n = [], len(sorten)
    for i, sorte in enumerate(sorten):
        c = dict(cap0)
        c[sorte["tid"]] = sorte["stueck"] + 1
        neu = float(zeit_von(planen_mit(c)))
        if progress is not None:
            progress(i + 1, n)
        if basis - neu >= schwelle:
            bis, beste, ohne = sorte["stueck"] + 1, neu, 0
            for mehr in range(2, BP_MEHR_SCHRITTE + 1):
                c[sorte["tid"]] = sorte["stueck"] + mehr
                zeit = float(zeit_von(planen_mit(c)))
                if beste - zeit >= schwelle:
                    bis, beste, ohne = sorte["stueck"] + mehr, zeit, 0
                else:
                    ohne += 1
                    if ohne >= BP_MEHR_GEDULD:
                        break
            zeilen.append(dict(sorte, spart=basis - neu, neu=neu, bis=bis,
                               spart_bis=basis - beste, neu_bis=beste))
    zeilen.sort(key=lambda z: (-z["spart"], z["name"], z["tid"]))
    unb = basis
    if sorten:
        c = dict(cap0)
        c.update({sorte["tid"]: BP_UNBEGRENZT for sorte in sorten})
        unb = float(zeit_von(planen_mit(c)))
    unb = min([unb, basis] + [z["neu_bis"] for z in zeilen])
    return {"basis": basis, "zeilen": zeilen, "unbegrenzt": unb, "geprueft": n}


# WELCHE BLAUPAUSEN KAUFEN? (emm1549, Nutzer 23.12.2026: "Nuetzlich waere
# noch eine auflistung von welchen Blueprints ich wieviele noch kaufen muss
# um moeglichst nahe an die kuerzeste Bauzeit zu kommen die mir moeglich ist
# mit meinen Anzahl Slots. Zeige nicht jede kleinste blueprint die mir 3
# min. einbringt aber dinge die mir wirklich ganze Tage einsparen ... bis
# die Top 10 kaufempfehlungen und Anzahl blueprints, dahinter wieviele Tage
# mir eingespart werden ... daruneter wieviel gesammtbauzeit eingespart
# wird wenn ich alle kaufe").
#
# GEMESSEN an seinem Plan (100 Sorten, 32,52 Tage; unbegrenzt 20,83):
# `blaupausen_mehr` rechnet JEDE SORTE ALLEIN - so sind nur 3,3 der 11,7
# Tage zu holen (eine Stufe dauert so lange wie ihr laengster Job; eine
# Sorte allein zu verkuerzen bringt nichts, solange die naechste gleich
# lang ist). Die Sorten wirken ZUSAMMEN. Deshalb hier vom SCHNELLSTEN Plan
# rueckwaerts: was der Planer mit unbegrenzten Blaupausen wirklich benutzt,
# dann je Sorte so weit herunter, wie die Bauzeit es erlaubt.
BP_KAUF_TOP = 10
# So weit darf die Liste ueber dem schnellsten Plan liegen - als Anteil
# SEINER Bauzeit (an seinem Plan: 20,8 Tage -> 10 Stunden). Gemessen: gegen
# die ERSPARNIS gerechnet (erste Fassung) blieb ein Plan mit grosser Ersparnis
# bei fast der doppelten kuerzesten Bauzeit stehen.
BP_KAUF_TOLERANZ = 0.02
BP_KAUF_ZEILE = 0.005       # eine Zeile muss mindestens das der Bauzeit sparen


def blaupausen_kaufplan(planen_mit, zeit_von, cap, stufen_bp,
                        top=BP_KAUF_TOP, progress=None):
    """WELCHE BLAUPAUSEN/FORMELN KAUFEN, um nahe an die kuerzeste Bauzeit zu
    kommen, die mit den Job-Slots moeglich ist? Der Run planner selbst
    rechnet (`planen_mit`, `zeit_von` wie bei `blaupausen_mehr`). Rein.

    -> {"basis": s, "unbegrenzt": s, "time_listed": s (Bauzeit, wenn die gelisteten
        gekauft sind), "zeilen": [{tid, name, stage, stueck, buy, spart}]
        (hoechstens `top`, groesste Ersparnis zuerst), "weitere": Zahl der
        Sorten, die zu wenig bringen, "geprueft": Zahl der Sorten}

    WEG: (1) Plan mit unbegrenzten Blaupausen - je Sorte die Zahl der
    gleichzeitigen Jobs ist, was er wirklich BENUTZT. (2) Je Sorte die
    kleinste Stueckzahl, mit der die Bauzeit hoechstens `BP_KAUF_TOLERANZ`
    (2 % der kuerzesten Bauzeit, mindestens 10 Minuten) ueber dem schnellsten
    Plan bleibt.
    (3) `spart` einer Sorte = um wie viel der Plan LAENGER dauert, wenn man
    alles andere kauft und nur sie nicht - die Sorten wirken zusammen, die
    Spalte geht deshalb NICHT zur Summe auf. (4) Zeilen unter
    `BP_KAUF_ZEILE` der Bauzeit (mindestens 10 Minuten) fallen weg;
    `time_listed`
    ist die Bauzeit mit genau den gelisteten Kaeufen, vom Planer gerechnet."""
    cap0 = {int(a): int(b) for a, b in (cap or {}).items()}
    schritt = [0]

    def _zeit(c):
        schritt[0] += 1
        if progress is not None:
            progress(schritt[0], 0)
        return float(zeit_von(planen_mit(dict(c))))
    res0 = planen_mit(dict(cap0))
    basis = float(zeit_von(res0))
    sorten = bp_mehr_sorten(res0.get("assignments"), cap0, stufen_bp)
    leer = {"basis": basis, "unbegrenzt": basis, "time_listed": basis, "zeilen": [],
            "weitere": 0, "geprueft": len(sorten)}
    if not sorten:
        return leer
    besitz = {s["tid"]: s["stueck"] for s in sorten}
    c_unb = dict(cap0)
    c_unb.update({tid: BP_UNBEGRENZT for tid in besitz})
    res_u = planen_mit(c_unb)
    unb = min(basis, float(zeit_von(res_u)))
    leer["unbegrenzt"] = unb
    if basis - unb < BP_MEHR_SCHWELLE_S:
        return leer
    # (1) was der schnellste Plan wirklich benutzt
    nutzt = {}
    for a in (res_u.get("assignments") or []):
        try:
            nutzt[int(a.get("tid"))] = (nutzt.get(int(a.get("tid")), 0)
                                        + int(a.get("jobs") or 0))
        except (TypeError, ValueError, AttributeError):
            continue
    kand = {tid: n for tid, n in nutzt.items()
            if tid in besitz and n > besitz[tid]}
    if not kand:
        return leer
    c = dict(cap0)
    c.update(kand)
    voll = _zeit(c)
    ziel = voll + max(BP_MEHR_SCHWELLE_S, BP_KAUF_TOLERANZ * voll)
    # (2) je Sorte so weit herunter, wie die Bauzeit es erlaubt - die mit
    # den meisten zusaetzlichen Stueck zuerst (dort ist am meisten zu holen)
    for tid in sorted(kand, key=lambda k: (-(kand[k] - besitz[k]), k)):
        lo, hi = besitz[tid], c[tid]
        while lo < hi:
            mitte = (lo + hi) // 2
            c2 = dict(c)
            c2[tid] = mitte
            if _zeit(c2) <= ziel:
                hi = mitte
            else:
                lo = mitte + 1
        c[tid] = lo
    kauf = {tid: c[tid] - besitz[tid] for tid in kand if c[tid] > besitz[tid]}
    if not kauf:
        return leer
    alle = _zeit(c)
    # (3) was jede Sorte im Paket wert ist
    wert = {}
    for tid in kauf:
        c2 = dict(c)
        c2[tid] = besitz[tid]
        wert[tid] = _zeit(c2) - alle
    # (4) nur was wirklich Zeit spart, hoechstens `top`
    grenze = max(BP_MEHR_SCHWELLE_S, BP_KAUF_ZEILE * basis)
    gut = sorted((tid for tid in kauf if wert[tid] >= grenze),
                 key=lambda k: (-wert[k], k))[:max(1, int(top))]
    je = {s["tid"]: s for s in sorten}
    zeilen = [dict(je[tid], buy=kauf[tid], spart=wert[tid])
              for tid in gut]
    mit = basis
    if gut:
        c3 = dict(cap0)
        c3.update({tid: c[tid] for tid in gut})
        mit = min(basis, _zeit(c3))
    # DER PLANER IST NICHT MONOTON (gemessen an "All 4 Mainfaction Ships":
    # mit unbegrenzten Blaupausen 21 d 0 h, mit der Liste 20 d 12 h) - mehr
    # Blaupausen koennen ihn langsamer machen. "Unbegrenzt" wird deshalb nie
    # schlechter gemeldet als das, was die Liste erreicht.
    unb = min(unb, mit)
    return {"basis": basis, "unbegrenzt": unb, "time_listed": mit, "zeilen": zeilen,
            "weitere": len(kauf) - len(gut), "geprueft": len(sorten)}


def planer_zeit(e, chars=None, cap=None):
    """Summe der Stufenzeiten (Sekunden) eines Plans mit diesen Charakteren
    und Stueckzahlen - der Run planner selbst rechnet."""
    from .. import industry
    jobs, cs, kw = planer_eingabe_aufruf(e, chars, cap)
    if not jobs:
        return 0.0
    r = industry.schedule_build(jobs, cs, **kw)
    return float(sum((r.get("stage_times") or {}).values()))


def parallel_bp_aufteilen(eingaben):
    """Blaupausen/Formeln auf die Plaene verteilen.

    Je Sorte, die MEHRERE Plaene bauen: der Besitz (die groesste gespeicherte
    Stueckzahl) wird nach der ARBEIT geteilt, die jeder Plan mit ihr hat
    (Runs x Zeit je Run) - jeder bekommt mindestens 1. Reicht der Besitz
    nicht fuer 1 je Plan, steht die Sorte in `knapp`: die Plaene muessen sich
    dort im Spiel abwechseln. T2-Endprodukte bleiben draussen (deren Kopien
    erfindet jeder Plan selbst).
    -> ({pid: {tid: n}}, [(tid, name, besitz, anzahl_plaene)])"""
    braucht = {}
    for pid, e in (eingaben or {}).items():
        cap = e.get("per_item_cap") or {}
        for j in (e.get("jobs") or []):
            if j.get("is_end"):
                continue
            tid = int(j["tid"])
            if str(tid) not in cap and tid not in cap:
                continue
            besitz = int(cap.get(str(tid), cap.get(tid, 0)) or 0)
            arbeit = float(j.get("runs") or 0) * float(j.get("base_time") or 0)
            d = braucht.setdefault(tid, {"name": j.get("name") or str(tid),
                                         "besitz": 0, "je": {}})
            d["besitz"] = max(d["besitz"], besitz)
            d["je"][pid] = d["je"].get(pid, 0.0) + arbeit
    aus = {pid: {} for pid in (eingaben or {})}
    knapp = []
    for tid, d in sorted(braucht.items()):
        pids = sorted(d["je"], key=lambda p: str(p))
        besitz = max(1, d["besitz"])
        if len(pids) == 1:
            aus[pids[0]][tid] = besitz
            continue
        if besitz < len(pids):
            knapp.append((tid, d["name"], besitz, len(pids)))
            for p in pids:
                aus[p][tid] = 1
            continue
        summe = sum(d["je"].values()) or float(len(pids))
        rest = besitz - len(pids)                  # 1 ist jedem sicher
        roh = {p: rest * ((d["je"][p] / summe) if summe else 1.0 / len(pids))
               for p in pids}
        teil = {p: 1 + int(roh[p]) for p in pids}
        uebrig = besitz - sum(teil.values())
        for p in sorted(pids, key=lambda p: (-(roh[p] - int(roh[p])), str(p))):
            if uebrig <= 0:
                break
            teil[p] += 1
            uebrig -= 1
        for p in pids:
            aus[p][tid] = teil[p]
    return aus, knapp


def parallel_verteilen(eingaben, zeit_fn=None, fortschritt=None,
                       vergeben=None):
    """Charakter-Rollen und Blaupausen auf mehrere Plaene verteilen, so dass
    die Plaene etwa gleich lange brauchen.

    `eingaben` = {plan_id: planer_eingabe}. Gierig: immer der Plan, der
    gerade am LAENGSTEN braucht, bekommt die freie Rolle, die ihn am meisten
    verkuerzt. Eine Rolle (Charakter x Bau bzw. Charakter x Reaktion) gehoert
    genau EINEM Plan. Ein Plan ohne Charakter fuer eine Arbeit, die er hat,
    zaehlt als unendlich lang - er kommt also zuerst dran.

    -> {"rollen": {pid: {"mfg": [cid], "react": [cid]}},
        "bp": {pid: {tid: n}}, "scarce": [...],
        "zeit": {pid: sek}, "allein": {pid: sek}}
    `allein` = die Zeit, wenn der Plan ALLE Rollen und den ganzen Besitz
    fuer sich haette (zum Vergleich in der Anzeige)."""
    zeit_fn = zeit_fn or planer_zeit
    pids = sorted((eingaben or {}), key=lambda p: str(p))
    bp, knapp = parallel_bp_aufteilen(eingaben)
    pool = {}
    for pid in pids:
        for c in (eingaben[pid].get("chars") or []):
            alt = pool.get(int(c["id"]))
            if alt is None:
                pool[int(c["id"])] = dict(c)
            else:
                for _r, _k, flag, slots in PAR_ROLLEN:
                    alt[flag] = bool(alt.get(flag) or c.get(flag))
                    alt[slots] = max(int(alt.get(slots) or 0),
                                     int(c.get(slots) or 0))
    frei = []
    # `vergeben` = Rollen, die ein schon LAUFENDER Plan hat (emm1096): sie
    # stehen den neuen Plaenen nicht zur Verfuegung - ein gestarteter Plan
    # wird nie umverteilt.
    _vergeben = {(int(c), str(r)) for c, r in (vergeben or ())}
    for cid in sorted(pool):
        for rolle, _k, flag, slots in PAR_ROLLEN:
            if (cid, rolle) in _vergeben:
                continue
            if pool[cid].get(flag) and int(pool[cid].get(slots) or 0) > 0:
                frei.append((cid, rolle))
    bedarf = {}
    for pid in pids:
        js = eingaben[pid].get("jobs") or []
        bedarf[pid] = {"mfg": any(int(j.get("activity") or 0) == 1 for j in js),
                       "react": any(int(j.get("activity") or 0) != 1 for j in js)}
    hat = {pid: set() for pid in pids}
    eigen = {pid: {int(c["id"]): c for c in (eingaben[pid].get("chars") or [])}
             for pid in pids}

    def _chars(pid, einheiten):
        cs = []
        for cid in sorted({c for c, _r in einheiten}):
            # DIE SKILLS DES EIGENEN PLANS (emm1096, gemessen: 97,0 h
            # gerechnet gegen 88,0 h im Fenster). Jeder Plan speichert von
            # einem Charakter nur die Skills, die SEINE Jobs brauchen - der
            # gemeinsame Pool traegt die des zuerst gesehenen Plans. Wer in
            # diesem Plan nie angehakt war, hat hier keine eigenen Daten;
            # dann gilt der Pool (ohne Skill-Bonus = eher zu langsam, die
            # sichere Seite).
            c2 = dict(eigen[pid].get(cid) or pool[cid])
            c2["can_mfg"] = (cid, "mfg") in einheiten
            c2["can_react"] = (cid, "react") in einheiten
            cs.append(c2)
        return cs

    def _zeit(pid, einheiten, cap):
        for rolle in ("mfg", "react"):
            if bedarf[pid][rolle] and not any(r == rolle for _c, r in einheiten):
                return PAR_UNENDLICH
        return float(zeit_fn(eingaben[pid], _chars(pid, einheiten), cap))

    alle = set(frei)
    allein = {}
    for pid in pids:
        _cap_voll = eingaben[pid].get("per_item_cap")
        allein[pid] = _zeit(pid, alle, _cap_voll)
    # DIE ZUTEILUNG ERGAENZT DEN BESITZ, SIE ERSETZT IHN NICHT (emm1096,
    # gemessen: gemerkt 106,2 h, im Fenster 97,2 h). `bp[pid]` nennt nur die
    # geteilten Sorten - die Stueckzahlen der T2-Endprodukte fehlen darin.
    # Gerechnet wird deshalb mit dem vollen Satz, in dem die Zuteilung die
    # geteilten Sorten ueberschreibt (wie `planer_fest_bauen`).
    capv = {}
    for pid in pids:
        c = {str(a): int(b) for a, b in
             (eingaben[pid].get("per_item_cap") or {}).items()}
        for tid, n in bp[pid].items():
            c[str(int(tid))] = int(n)
        capv[pid] = c
    zeit = {pid: _zeit(pid, hat[pid], capv[pid]) for pid in pids}
    # GANZE CHARAKTERE (emm1106, Nutzer 28.11.2026: "wenn ein charakter bei
    # einem Plan fuer reactions genommen wird soll er doch gleich beim selben
    # Plan auch bauen ... sonst muss ich 1000 mal charaktere ein und aus und
    # umloggen"). Verteilt wird nicht mehr die einzelne Rolle, sondern der
    # CHARAKTER: ein Plan bekommt von ihm alle Rollen, die er braucht. Was
    # der Plan nicht braucht (z.B. Reaktion bei einem Plan ohne Reaktionen),
    # bleibt frei - ein anderer Plan nimmt so einen Rest aber erst, wenn ihm
    # kein ganzer freier Charakter mehr hilft.
    gesamt = len(frei) or 1

    def _buendel(pid, cid, quelle):
        return {u for u in quelle if u[0] == cid and bedarf[pid][u[1]]}

    def _fremd(cid, pid):
        return any(u[0] == cid for q in pids if q != pid for u in hat[q])

    def _kandidaten(pid):
        cids = sorted({u[0] for u in frei if bedarf[pid][u[1]]})
        return ([c for c in cids if not _fremd(c, pid)],
                [c for c in cids if _fremd(c, pid)])

    def _nehmen(pid, einheiten, z):
        nonlocal frei
        hat[pid] |= set(einheiten)
        frei = [u for u in frei if u not in einheiten]
        zeit[pid] = z

    def _schrittweise():
        """Der Plan, der am laengsten braucht, bekommt den freien Charakter,
        der ihn am meisten verkuerzt."""
        satt = set()
        while frei and len(satt) < len(pids):
            if fortschritt is not None:
                fortschritt(gesamt - len(frei), gesamt)
            ziel = max([p for p in pids if p not in satt],
                       key=lambda p: (zeit[p], allein[p], str(p)))
            beste = None
            # DEN REST EINES FREMDEN CHARAKTERS NUR IM NOTFALL (gemessen an
            # seinen zwei Plaenen: sonst baute Leziris Lezflow fuer den
            # einen Plan und reagierte fuer den anderen, obwohl zehn
            # Charaktere frei waren): nur, wenn der Plan sonst gar nicht
            # arbeiten kann.
            _ganz, _rest = _kandidaten(ziel)
            for gruppe in ([_ganz, _rest] if zeit[ziel] == PAR_UNENDLICH
                           else [_ganz]):
                for c in gruppe:
                    b = _buendel(ziel, c, frei)
                    z = _zeit(ziel, hat[ziel] | b, capv[ziel])
                    if beste is None or z < beste[0]:
                        beste = (z, b)
                if beste is not None and (zeit[ziel] == PAR_UNENDLICH
                                          or beste[0] < zeit[ziel]):
                    break              # ein ganzer Charakter hilft - kein Rest
            if beste is None or (zeit[ziel] != PAR_UNENDLICH
                                 and beste[0] >= zeit[ziel]):
                satt.add(ziel)                 # nichts Freies hilft ihm mehr
                continue
            _nehmen(ziel, beste[1], beste[0])

    def _mehrere():
        """MEHRERE AUF EINMAL (emm1106, gemessen an seinen zwei Plaenen: 10
        Charaktere blieben frei, kein einzelner half - alle zusammen machten
        die Baustufen aber 1,06 Tage kuerzer). Dem Plan alle freien ganzen
        Charaktere geben; wird er schneller, die wieder abgeben, ohne die er
        genauso schnell ist."""
        for ziel in sorted(pids, key=lambda p: (-zeit[p], str(p))):
            ganz = _kandidaten(ziel)[0]
            if not ganz:
                continue
            neu = set()
            for c in ganz:
                neu |= _buendel(ziel, c, frei)
            z = _zeit(ziel, hat[ziel] | neu, capv[ziel])
            if z >= zeit[ziel]:
                continue
            for c in sorted({u[0] for u in neu}, reverse=True):
                ohne = {u for u in neu if u[0] != c}
                if _zeit(ziel, hat[ziel] | ohne, capv[ziel]) <= z:
                    neu = ohne
            _nehmen(ziel, neu, z)

    def _feilen():
        """FEILEN JE PLAN (emm1106). GEMESSEN an seinem Plan: der Run
        planner wird mit einem Charakter MEHR oft langsamer (5 Charaktere
        3,67 Tage, ein sechster dazu 5,30) - "dazugeben, solange es
        hilft" bleibt deshalb haengen. Je Plan wird darum probiert, einen
        freien Charakter dazuzunehmen, einen eigenen abzugeben oder einen
        gegen einen freien zu tauschen - der beste Zug zaehlt, bis keiner
        mehr die Zeit senkt (hoechstens PAR_FEILEN Zuege je Plan)."""
        nonlocal frei
        for ziel in sorted(pids, key=lambda p: (-zeit[p], str(p))):
            for _zug in range(PAR_FEILEN):
                ganz = _kandidaten(ziel)[0]
                eigene = sorted({u[0] for u in hat[ziel]})
                beste = None
                zuege = ([(None, c) for c in ganz] + [(w, None) for w in eigene]
                         + [(w, c) for w in eigene for c in ganz])
                for w, c in zuege:
                    weg = ({u for u in hat[ziel] if u[0] == w}
                           if w is not None else set())
                    dazu = _buendel(ziel, c, frei) if c is not None else set()
                    z = _zeit(ziel, (hat[ziel] - weg) | dazu, capv[ziel])
                    if z < zeit[ziel] and (beste is None or z < beste[0]):
                        beste = (z, weg, dazu)
                if beste is None:
                    break
                hat[ziel] = (hat[ziel] - beste[1]) | beste[2]
                frei = [u for u in frei if u not in beste[2]] + sorted(beste[1])
                zeit[ziel] = beste[0]

    def _rang(z):
        return sorted(z.values(), reverse=True)

    def _nachbessern():
        """NACHBESSERN (emm1105, gemessen 28.11.2026: mit MEHR Slots wurden
        zwei von vier Plaenen langsamer). Dem LAENGSTEN Plan einen Charakter
        eines anderen geben (oder einen gegen einen tauschen), solange
        dadurch die Liste der Zeiten - laengster zuerst - kleiner wird.
        Begrenzt (PAR_NACHBESSERN), damit der Knopf nicht haengt."""
        nonlocal frei, zeit
        schritte = 0
        besser = True
        while besser and schritte < PAR_NACHBESSERN and len(pids) > 1:
            besser = False
            ziel = max(pids, key=lambda p: (zeit[p], str(p)))
            beste = None
            for geber in pids:
                if geber == ziel:
                    continue
                for c in sorted({u[0] for u in hat[geber]}):
                    bc = {u for u in hat[geber] if u[0] == c}
                    zu = {u for u in bc if bedarf[ziel][u[1]]}
                    if not zu:
                        continue
                    # (a) verschieben, (b) gegen einen eigenen tauschen
                    for w in [None] + sorted({u[0] for u in hat[ziel]}):
                        bw = ({u for u in hat[ziel] if u[0] == w}
                              if w is not None else set())
                        zur = {u for u in bw if bedarf[geber][u[1]]}
                        hz = (hat[ziel] - bw) | zu
                        hg = (hat[geber] - bc) | zur
                        zz = _zeit(ziel, hz, capv[ziel])
                        if zz >= zeit[ziel]:
                            continue
                        zg = _zeit(geber, hg, capv[geber])
                        neu = dict(zeit)
                        neu[ziel], neu[geber] = zz, zg
                        if _rang(neu) < _rang(zeit) and (
                                beste is None or _rang(neu) < _rang(beste[0])):
                            beste = (neu, geber, hz, hg,
                                     (bc - zu) | (bw - zur))
            if beste is not None:
                zeit = beste[0]
                hat[ziel], hat[beste[1]] = beste[2], beste[3]
                frei = frei + sorted(beste[4])
                schritte += 1
                besser = True

    def _abgeben():
        """Wer einem Plan NICHTS bringt, wird wieder frei - weniger
        Charaktere je Plan heisst weniger Umloggen, und der Freie kann einem
        anderen Plan helfen."""
        nonlocal frei
        for pid in pids:
            for c in sorted({u[0] for u in hat[pid]}, reverse=True):
                bc = {u for u in hat[pid] if u[0] == c}
                if _zeit(pid, hat[pid] - bc, capv[pid]) <= zeit[pid]:
                    hat[pid] -= bc
                    frei = frei + sorted(bc)

    _schrittweise()
    _mehrere()
    _nachbessern()
    _abgeben()
    _schrittweise()
    _mehrere()
    _feilen()
    _abgeben()
    if fortschritt is not None:
        fortschritt(gesamt, gesamt)
    return {"rollen": {pid: {"mfg": sorted(c for c, r in hat[pid] if r == "mfg"),
                             "react": sorted(c for c, r in hat[pid] if r == "react")}
                       for pid in pids},
            "bp": bp, "scarce": knapp, "zeit": zeit, "allein": allein,
            "chars": {pid: _chars(pid, hat[pid]) for pid in pids}}


def parallel_forschung(plaene, rollen_alt):
    """Forschungs-Rollen (Invention, Copying) reihum auf die Plaene verteilen,
    die sie heute benutzen. Der Run planner rechnet die Forschung nicht mit,
    darum hier nach KOEPFEN statt nach Zeit - der Plan mit den meisten
    Endprodukt-Runs faengt an.
    `plaene` = [(pid, endprodukt_runs)], `rollen_alt` = {pid: {key: [cid]}}
    -> {pid: {key: [cid]}}"""
    aus = {pid: {k: [] for k in PAR_FORSCHUNG} for pid, _n in plaene}
    for key in PAR_FORSCHUNG:
        nutzer = [pid for pid, _n in sorted(plaene, key=lambda x: (-x[1], str(x[0])))
                  if (rollen_alt.get(pid) or {}).get(key)]
        if not nutzer:
            continue
        cids = sorted({int(c) for pid in nutzer
                       for c in (rollen_alt.get(pid) or {}).get(key) or []})
        for i, cid in enumerate(cids):
            aus[nutzer[i % len(nutzer)]][key].append(cid)
    return aus


def bp_wurzel_ort(location_id, eltern, tiefe=8):
    """Der ORT (Station/Struktur), an dem ein Gegenstand liegt: von seiner
    `location_id` die Kette der Behaelter hinauf (`eltern` = {item_id:
    location_id} aus der Asset-Liste), bis kein Behaelter mehr folgt.
    Rein -> id oder None (keine Angabe)."""
    try:
        loc = int(location_id)
    except (TypeError, ValueError):
        return None
    for _ in range(max(1, int(tiefe))):
        nxt = (eltern or {}).get(loc)
        if nxt is None:
            return loc
        try:
            loc = int(nxt)
        except (TypeError, ValueError):
            return loc
    return loc


def ueberschuss_wert(plan, preise, reaktionen=None):
    """WAS DER PLAN MEHR HERSTELLT, ALS ER BRAUCHT (emm1242, Nutzer
    03.12.2026: "moeglichst wenig Reaction ueberschuss und moeglichst
    perfekt gerundete Jobs" - erst messen, ob sich das lohnt). Rein, nur
    lesen: `plan["surplus"]` ({Item: Stueck zu viel}, von `production_plan`
    gemeldet) x Preis. -> {"gesamt", "reaktion", "bau", "ohne_preis",
    "zeilen": [(tid, stueck, wert, ist_reaktion)]}, groesster Wert zuerst.
    Ein Item ohne Preis zaehlt mit 0 und wird in `ohne_preis` gezaehlt."""
    rea = set(reaktionen or ())
    zeilen = []
    ohne = 0
    for t, n in ((plan or {}).get("surplus") or {}).items():
        try:
            n = float(n or 0)
        except (TypeError, ValueError):
            continue
        if n <= 0:
            continue
        try:
            p = float((preise or {}).get(t) or 0.0)
        except (TypeError, ValueError):
            p = 0.0
        if p <= 0:
            ohne += 1
        zeilen.append((t, n, n * p, t in rea))
    zeilen.sort(key=lambda z: (-z[2], str(z[0])))
    return {"gesamt": sum(z[2] for z in zeilen),
            "reaktion": sum(z[2] for z in zeilen if z[3]),
            "bau": sum(z[2] for z in zeilen if not z[3]),
            "ohne_preis": ohne, "zeilen": zeilen}


def bp_originale_im_bestand(assets_struct):
    """{Blaupausen-Typ: ORIGINALE} aus dem strukturierten Bestand aller
    Charaktere (`_assets_struct`: Hangar + Inhalt aller Behaelter), ohne
    die Kopien (`bp_kopien`, s. `esi.bp_kopien_aus_assets`). Rein.

    Ein Stand OHNE `bp_kopien` (vor emm1241 geladen) liefert nichts: ohne
    das Kennzeichen sind Original und Kopie nicht zu trennen, und eine
    verbrauchte Kopie darf nie als Blaupause zaehlen (Regel 3). Die Karte
    enthaelt auch Nicht-Blaupausen - der Aufrufer fragt nur Blaupausen-Typen
    ab. ALTER: so alt wie der letzte grosse "Refresh"."""
    out = {}
    for st in (assets_struct or {}).values():
        kop = (st or {}).get("bp_kopien")
        if kop is None:
            continue
        ges = {}
        for k, v in ((st or {}).get("hangar") or {}).items():
            ges[k] = ges.get(k, 0) + int(v or 0)
        for c in ((st or {}).get("containers") or []):
            for k, v in ((c or {}).get("contents") or {}).items():
                ges[k] = ges.get(k, 0) + int(v or 0)
        for k, v in ges.items():
            n = v - int(kop.get(k, 0) or 0)
            if n > 0:
                out[int(k)] = out.get(int(k), 0) + n
    return out


def bp_deckel_ergaenzen(deckel, plan_runs, product_to_bp, cache, im_job,
                        originale, woanders=None):
    """BLAUPAUSEN-DECKEL AUS DEM BESTAND ERGAENZEN (emm1241). Rein.

    Fuer jedes Item, das der Plan baut: kennt der Bestand MEHR Originale
    seiner Blaupause als die ESI-Blaupausenliste (freie Originale im
    `cache` + alles, was laut `im_job` in einem Job steckt), kommt die
    Differenz auf den Deckel. Ist die Liste vollstaendig, ist die
    Differenz nie positiv (ein Original im Job fehlt im Bestand) - dann
    aendert sich nichts. -> (neuer Deckel, {tid: ergaenzte Stueck})."""
    out = dict(deckel or {})
    erg = {}
    gelistet = {}
    for b in (cache or []):
        if b.get("is_bpo"):
            try:
                q = int(b.get("quantity", 1) or 1)
            except (TypeError, ValueError):
                q = 1
            gelistet[b.get("type_id")] = gelistet.get(b.get("type_id"), 0) + q
    for typ, liste in (im_job or {}).items():
        gelistet[typ] = gelistet.get(typ, 0) + len(liste or [])
    # ORIGINALE, DIE DIE LISTE KENNT - ABER AN EINEM NICHT VERKNUEPFTEN ORT
    # (`woanders`, emm1103). emm1254, Befund der Durchsicht (nachgestellt):
    # der Bestand zaehlt ALLE Stationen, der Cache nur verknuepfte
    # Baustrukturen. 1 Original an der Baustruktur + 3 in Jita ergab einen
    # Deckel von 4 - der Planer haette vier Jobs nebeneinander geplant, wo
    # eine Blaupause liegt. Was die Liste woanders kennt, ist nicht
    # "fehlt in der Liste" und zaehlt hier als gelistet.
    for typ, liste in (woanders or {}).items():
        for b in (liste or []):
            if (b or {}).get("is_bpo"):
                try:
                    q = int(b.get("quantity", 1) or 1)
                except (TypeError, ValueError):
                    q = 1
                gelistet[typ] = gelistet.get(typ, 0) + q
    for t, r in (plan_runs or {}).items():
        try:
            if int(r) < 1:
                continue
        except (TypeError, ValueError):
            continue
        bp = (product_to_bp or {}).get(t)
        if not bp:
            continue
        fehlt = (int((originale or {}).get(bp[0], 0) or 0)
                 - int(gelistet.get(bp[0], 0) or 0))
        if fehlt > 0:
            out[t] = int(out.get(t, 0) or 0) + fehlt
            erg[t] = fehlt
    return out, erg


def bp_me_te(b):
    """(ME, TE) EINER eigenen Blaupause - None, wenn ESI sie nicht nennt
    (Geister-Eintrag: 0/0 ist dort ein Platzhalter) (emm1649). Rein."""
    if b.get("geist"):
        return None
    try:
        return int(b["material_efficiency"]), int(b["time_efficiency"])
    except (KeyError, TypeError, ValueError):
        return None


def bp_me_te_zusatz(b):
    """" \u00b7 ME 4 / TE 8" fuer die Besitz-Liste, sonst "" (emm1649)."""
    w = bp_me_te(b)
    return "" if w is None else " \u00b7 ME %d / TE %d" % w


def bp_am_bauort(rows, bauorte):
    """Welche Zeilen von "My blueprints" haben mindestens EIN Stueck an einer
    verknuepften Baustruktur? (emm1660, Haken "At my build structures").

    -> (an, unbekannt): Mengen der Zeilen-Schluessel (type_id, BPO?,
    Besitzer) wie in `_bp_zeilen_gruppieren`; eine Inventable-Zeile traegt
    ("inv", type_id) und richtet sich nach der T1-Blaupause, aus der sie
    erfunden wuerde - egal wessen Kopie. Die Regel selbst ist
    `bp_zaehlt_fuer_me`: dort in einem Job zaehlt, Ort unbekannt (Corp-
    Hangar, Asset-Abruf gescheitert) bleibt sichtbar. Der Geister-Eintrag
    eines Fertigungs-Jobs wird nach dem Ort seines Jobs beurteilt - wie in
    `_bp_nach_ort_teilen`. Rein."""
    an, unbekannt, t1_an = set(), set(), set()
    for b in rows or []:
        if b.get("_inventable_from"):
            continue
        k = (b.get("type_id"), bool(b.get("is_bpo")), b.get("_cid"))
        _pb = dict(b, geist=False) if b.get("geist") else b
        if not bp_zaehlt_fuer_me(_pb, bauorte):
            continue
        an.add(k)
        t1_an.add(b.get("type_id"))
        _j = b.get("in_job")
        _o = _j.get("ort") if isinstance(_j, dict) else b.get("ort")
        if bauorte and _o is None:
            unbekannt.add(k)
    for b in rows or []:
        if b.get("_inventable_from") in t1_an:
            an.add(("inv", b.get("type_id")))
    return an, unbekannt


def bp_zaehlt_fuer_me(b, bauorte):
    """Zaehlt diese eigene Blaupause fuer die ESI-ME/TE des Bauplans?
    (emm1102, Nutzer 28.11.2026: "wenn man in Jita eine neue Blaupause
    kauft hat die 0/0 und das wuerde dann alles verfaelschen, Blaupausen
    sollen nur zaehlen wenn sie auf den verlinkten Baustrukturen liegen" -
    und: "unabhaengig davon ob die in der bauschleife sind oder nicht, die
    bauschleife befindet sich ja auch auf verlinkten Baustrukturen").

    * ohne verknuepfte Baustruktur laesst sich "woanders" nicht sagen ->
      alle zaehlen (wie bisher);
    * Geister-Eintrag (Fertigungs-Job, Blaupause von ESI ausgeblendet) ->
      nie: seine ME/TE sind Platzhalter, keine gelesenen Werte;
    * im Job -> zaehlt, wenn der Job an einer verknuepften Baustruktur
      laeuft (Nutzer: "sie muessen sich schon in der bauschleife einer
      verlinkten struktur befinden"); Job-Ort unbekannt -> zaehlt;
    * Ort unbekannt (`ort` fehlt: Asset-Abruf gescheitert, Corp-Buero) ->
      zaehlt (Regel 3: im Zweifel die schlechtere Annahme);
    * sonst nur, wenn der Ort eine verknuepfte Baustruktur ist. Rein."""
    if b.get("geist"):
        return False
    if not bauorte:
        return True
    if b.get("in_job"):
        _j = b.get("in_job")
        _jo = _j.get("ort") if isinstance(_j, dict) else None
        if _jo is None:
            return True
        try:
            return int(_jo) in bauorte
        except (TypeError, ValueError):
            return True
    ort = b.get("ort")
    if ort is None:
        return True
    try:
        return int(ort) in bauorte
    except (TypeError, ValueError):
        return True


def runs_cap_ohne_t1(rcap, product_to_bp, t1_bps, enden=(),
                     activity_max_runs=None):
    """Runs-Deckel je Job OHNE die Kopien, die fuers Erfinden gezogen
    wurden (emm1113, Nutzer 28.11.2026, Bild: "Rapid Light Missile Launcher
    I 21 jobs 21x 10 runs" - "ich habe nur 1 blueprint ... 21 Slots
    befuellen ist eine komplette dummheit").

    GEMESSEN an seinem Plan: `per_item_runs_cap` trug fuer den Launcher I
    (Bauteil des Launcher II) den Wert 10 - die Groesse seiner T1-KOPIEN
    fuer die Invention. Die Stueckzahl (`_resolve_per_item_bp_cap`,
    emm535) zaehlt bei solchen T1-Blaupausen laengst nur das Original;
    der Runs-Deckel nahm trotzdem die kleinste Kopie. Ergebnis: 210 Runs
    als 21 Jobs a 10 auf EINEM Original statt ein Job mit 210.

    `t1_bps` = Blaupausen, aus denen der Plan erfindet (ihre Kopien sind
    verplant). Deren Bauteil-Eintraege fallen weg; gilt fuer die
    Blaupause ein SDE-Limit (`activity_max_runs`), bleibt DAS stehen.
    ENDPRODUKTE (`enden`) bleiben unberuehrt - ihr Deckel kommt aus
    Invention / "Own T2 BPC". Rein -> {tid: n}."""
    p2b = product_to_bp or {}
    t1 = set()
    for x in (t1_bps or ()):
        try:
            t1.add(int(x))
        except (TypeError, ValueError):
            continue
    end = set()
    for x in (enden or ()):
        try:
            end.add(int(x))
        except (TypeError, ValueError):
            continue
    out = {}
    for a, b in (rcap or {}).items():
        try:
            tid, n = int(a), int(b)
        except (TypeError, ValueError):
            continue
        bp = p2b.get(tid)
        if tid in end or not bp or int(bp[0]) not in t1:
            out[tid] = n
            continue
        try:
            m = int((activity_max_runs or {}).get((bp[0], bp[1]), 0) or 0)
        except (TypeError, ValueError):
            m = 0
        if m >= 1:
            out[tid] = m
    return out


def eingabe_t1_bps(eingabe, product_to_bp, invention_for_bpc=None):
    """T1-Blaupausen, aus denen die ENDEN einer gespeicherten Planer-Eingabe
    erfunden werden - EINE Quelle (Regel 9) fuer `parallel_cap_frisch` und
    den Runs-Deckel (emm1113). Rein -> set."""
    p2b = product_to_bp or {}
    t1 = set()
    for j in ((eingabe or {}).get("jobs") or []):
        if not j.get("is_end"):
            continue
        bp = p2b.get(int(j["tid"]))
        inv = (invention_for_bpc or {}).get(bp[0]) if bp else None
        if inv:
            try:
                t1.add(int(inv[0]))
            except (TypeError, ValueError, IndexError):
                pass
    return t1


def parallel_cap_frisch(eingabe, frei, im_job, product_to_bp,
                        invention_for_bpc=None):
    """Die Stueckzahlen (`per_item_cap`) einer gespeicherten Planer-Eingabe
    mit dem FRISCHEN Blaupausen-Besitz (emm1099, Nutzer 28.11.2026 "1 ja":
    "Distribute" holt den Besitz selbst, statt mit dem Stand vom letzten
    Speichern zu rechnen - ein eingefrorener Plan haelt seinen Stand fest,
    emm681, und sah nachgekaufte Blaupausen deshalb nie).

    Gezaehlt wird wie die Stufen-Ladung des Run planners (Regel 9, derselbe
    Helfer `bp_parallel_slots`): bei Komponenten und Reaktionen FREIE UND
    BELEGTE Blaupausen (emm633; Nutzer-Entscheid 28.11.2026: auch die in
    Forschung/Kopie zaehlen), T1-Blaupausen, aus denen der Plan erfindet,
    nur als Originale (emm535). ENDPRODUKTE behalten ihre gespeicherte Zahl -
    die kommt aus der Invention bzw. "Own T2 BPC" des Plans, nicht aus dem
    Hangar. Ein Bauteil ohne eigene Blaupause verliert seinen Eintrag (wie
    live: dann gilt die pauschale Stufen-Zahl). Rein -> {tid: n}."""
    p2b = product_to_bp or {}
    alt = {}
    for a, b in ((eingabe or {}).get("per_item_cap") or {}).items():
        try:
            alt[int(a)] = int(b)
        except (TypeError, ValueError):
            continue
    jobs = (eingabe or {}).get("jobs") or []
    t1 = eingabe_t1_bps(eingabe, p2b, invention_for_bpc)
    je = {}
    for b in list(frei or []) + [x for liste in (im_job or {}).values()
                                 for x in (liste or [])]:
        if b.get("type_id") is not None:
            je.setdefault(int(b["type_id"]), []).append(b)
    neu = dict(alt)
    for j in jobs:
        if j.get("is_end"):
            continue
        tid = int(j["tid"])
        bp = p2b.get(tid)
        if not bp:
            continue
        treffer = je.get(int(bp[0]))
        n = (MainWindowHelpers.bp_parallel_slots(
            MainWindowHelpers.bp_kopien_tragen(treffer, j.get("runs")),
            nur_bpo=int(bp[0]) in t1)[0] if treffer else 0)
        if n:
            neu[tid] = int(n)
        else:
            neu.pop(tid, None)
    return neu


def planer_rest_eingabe(eingabe, rest):
    """Die Planer-Eingabe mit den NOCH OFFENEN Runs (emm1099, "Redistribute
    the rest"): `rest` = {tid: offene Runs} aus dem Run planner des Plans
    (`_rest_runs_jetzt` - geliefert, abgehakt und zugeordnet-laufend sind
    schon abgezogen). Ein Item ohne Rest faellt heraus; ein Item, das `rest`
    nicht kennt, behaelt seine Plan-Runs (Regel 3: lieber zu viel Arbeit
    annehmen). Ohne `rest` kommt die Eingabe unveraendert zurueck. Rein."""
    if not rest:
        return dict(eingabe or {})
    r = {}
    for a, b in rest.items():
        try:
            r[int(a)] = int(b)
        except (TypeError, ValueError):
            continue
    jobs = []
    for j in ((eingabe or {}).get("jobs") or []):
        tid = int(j["tid"])
        runs = min(int(j.get("runs") or 0), r[tid]) if tid in r \
            else int(j.get("runs") or 0)
        if runs > 0:
            jobs.append(dict(j, runs=runs))
    return dict(eingabe or {}, jobs=jobs)


def planer_teile(e, chars=None, cap=None):
    """(alles VOR den Endprodukten, Endprodukt-Stufe) in Sekunden - die zwei
    Teile, aus denen `plan_gesamtzeit` die Gesamtzeit mit Copying/Invention
    macht. Der Run planner selbst rechnet; die Summe ist `planer_zeit`."""
    from .. import industry
    jobs, cs, kw = planer_eingabe_aufruf(e, chars, cap)
    if not jobs:
        return 0.0, 0.0
    st = industry.schedule_build(jobs, cs, **kw).get("stage_times") or {}
    end = float(st.get("end", 0) or 0)
    return max(0.0, float(sum(st.values())) - end), end


# ---------------------------------------------------------------------------
# ZUSATZKOPIEN EINES T1-ORIGINALS FUER DEN BAU (emm1123).
# Nutzer 29.11.2026: "koennte moma zusaetzliche T1 kopien anordern um damit
# spaeter die produktion von T1 Huellen schneller zu machen? ... Aber nur so
# dass es Sinn macht wenn der Bauplan droht laenger zu werden als noetig nur
# weil ich auf T1 Produktion warten muss ... fuer T2 produktion muss ich ja
# sowieso die T1 Huelle kopieren, also wieso nicht gleich ein paar
# zusaetzliche kopien?" - nach der Messung an seinem Plan: "ja okey nur dann".
#
# EIN ORIGINAL TRAEGT NUR EINEN BAU-JOB. Mit k-1 Zusatzkopien laufen k Jobs
# gleichzeitig (das Original baut den k-ten Teil selbst). Die Kopien kosten
# aber KOPIERZEIT am selben Original (in den Spieldaten rund 80 % der
# Bauzeit je Run) und stehen in derselben Kette wie die Invention-Kopien.
# DESHALB WIRD NICHT GESCHAETZT, SONDERN GERECHNET (Regel 8a): der Run planner
# (`planer_teile` -> `schedule_build`) und die Forschungsrechnung
# (`forschung_zeit`) rechnen den Plan MIT den Zusatzkopien noch einmal, und
# nur wenn die GESAMTZEIT (`plan_gesamtzeit`) dabei um mindestens
# ZUSATZ_MIN_GEWINN_S sinkt, gibt es einen Vorschlag.
# VORSICHTIG GERECHNET: sind die Zusatzkopien erst NACH dem Start der
# Komponenten-Stufe fertig, wird die ganze Zeit vor den Endprodukten um die
# Verspaetung verlaengert; und das Kopieren zaehlt wie im Run planner VOR der
# Invention (eine laengere Kopier-Stufe verlaengert die Forschung).
# ---------------------------------------------------------------------------
ZUSATZ_MIN_GEWINN_S = 600        # unter 10 Minuten lohnt kein Kopierjob
ZUSATZ_MAX_JOBS = 20
# (emm1195) VORPRUEFUNG: bringt ein Kandidat bei keiner dieser Job-Zahlen
# (und beim Hoechstwert) die Mindest-Ersparnis, wird er nicht weiter
# durchprobiert. Und der letzte Lauf wird gemerkt - dieselben Eingaben
# rechnen nicht noch einmal.
ZUSATZ_PROBEN = (2, 4, 8)
_ZUSATZ_MERKER = {"schluessel": None, "ergebnis": None}
_ZUSATZ_SPERRE = __import__("threading").Lock()   # Suche laeuft im Hintergrund
# (emm1466) ab so viel Arbeit (Kandidaten x Jobs) sucht das Fenster im
# Hintergrund. Darunter dauert es Zehntelsekunden (gemessen: 4 x 19 = 0,1 s,
# 6 x 42 = 0,3 s, 22 x 117 = 5,9 s).
ZUSATZ_HINTERGRUND_AB = 150
# (emm1468) ... und zwar erst, wenn so lange (ms) nicht neu gerechnet wurde.
ZUSATZ_RUHE_MS = 3000


def zusatz_schluessel(pe, fe, kandidaten):
    """Merker-Schluessel einer Zusatzkopien-Suche (emm1195) - None, wenn die
    Eingaben sich nicht festhalten lassen. Rein."""
    try:
        import json as _js1195
        return _js1195.dumps([pe, fe, sorted(
            [int(a), int(b), float(c or 0)] for a, b, c in (kandidaten or []))],
            sort_keys=True, default=str)
    except Exception:
        return None


def zusatz_gemerkt(schluessel):
    """Das gemerkte Ergebnis (Kopie) - oder None, wenn neu zu rechnen ist."""
    import copy as _cp
    with _ZUSATZ_SPERRE:
        if schluessel is None or _ZUSATZ_MERKER.get("schluessel") != schluessel:
            return None
        return _cp.deepcopy(_ZUSATZ_MERKER.get("ergebnis") or {})


def zusatzkopien_vorschlag(pe, fe, kandidaten):
    """`pe` = Planer-Eingabe (`planer_eingabe_schlank`), `fe` = Forschungs-
    Eingabe (`forschung_eingabe_schlank`), beide OHNE Zusatzkopien;
    `kandidaten` = [(tid, t1_blaupause, Kopier-Sekunden je Run)] - T1-Bauteile
    des Plans, deren Original der Plan ohnehin kopiert.
    -> {tid: {"k": Jobs gleichzeitig, "runs": Runs je Job, "t1": Blaupause,
              "cps": Kopier-Sekunden je Run, "vorher": s, "nachher": s}}
    (leer = nichts lohnt sich). Rein."""
    import copy as _cp
    import math
    from .. import industry
    if not pe or not (pe.get("jobs") or []):
        return {}
    fe = fe or {}

    def _rechne(pe_, fe_, tid=None, t1=None):
        jobs, cs, kw = planer_eingabe_aufruf(pe_)
        st = industry.schedule_build(jobs, cs, **kw).get("stage_times") or {}
        end = float(st.get("end", 0) or 0)
        vor = max(0.0, float(sum(st.values())) - end)
        cp, iv = forschung_zeit(fe_)
        spaet = 0.0
        if tid is not None:
            start = sum(float(st.get(k_, 0) or 0) for k_ in (
                "fuel", "unrefined", "reaction_1", "reaction_2"))
            kette = [float(s) for _b, t, s in (fe_.get("kopie") or [])
                     if int(t or 0) == int(t1)]
            ketten = {int(t or 0) for _b, t, _s in (fe_.get("kopie") or [])}
            slots = sum(int(s or 0) for _c, s in (fe_.get("copy_chars") or []))
            orig = max(1, int((fe_.get("orig") or {}).get(str(int(t1)), 1) or 1))
            fertig = (sum(kette) / orig) if slots >= len(ketten) else cp
            spaet = max(0.0, fertig - start)
        return plan_gesamtzeit(vor + spaet, end, cp, iv)[0]

    # GEMERKT (emm1195, Nutzer 02.12.2026: "wollte gerade fuel slider
    # verstellen, wieder gefreezed"): die Suche lief bei JEDEM Fuellen des
    # Run planners neu - bei seinem Plan 400 Planer-Laeufe, 7,5 s hier, 20 s
    # und mehr im laufenden Programm, dazu bis zu zwei Folge-Neuaufbauten
    # mit DERSELBEN Rechnung. Gleiche Eingaben -> gleiches Ergebnis.
    _key1195 = zusatz_schluessel(pe, fe, kandidaten)
    _alt1195 = zusatz_gemerkt(_key1195)
    if _alt1195 is not None:
        return _alt1195
    try:
        ges = _rechne(pe, fe)
    except Exception:
        return {}
    if not (ges < PAR_UNENDLICH):
        return {}
    slots_bau = sum(int(c.get("mfg_slots") or 0) for c in (pe.get("chars") or [])
                    if c.get("can_mfg"))
    arbeit = {int(j["tid"]): float(j.get("runs") or 0) * float(j.get("base_time") or 0)
              for j in pe["jobs"] if not j.get("is_end")}
    runs = {int(j["tid"]): int(j.get("runs") or 0)
            for j in pe["jobs"] if not j.get("is_end")}
    aus = {}
    pe_akt, fe_akt = pe, fe
    for tid, t1, cps in sorted(kandidaten or [],
                               key=lambda x: (-arbeit.get(int(x[0]), 0), int(x[0]))):
        tid, t1, cps = int(tid), int(t1), float(cps or 0)
        R = runs.get(tid, 0)
        if R < 2 or cps <= 0 or tid in aus:
            continue
        # (emm1500) EINE KOPIE TRAEGT HOECHSTENS SO VIELE RUNS, WIE DIE
        # BLAUPAUSE ERLAUBT: eine Job-Zahl, bei der jeder Job mehr Runs
        # braeuchte, laesst sich im Spiel nicht kopieren - sie scheidet aus.
        try:
            _lim1500 = int((fe.get("kopie_max") or {}).get(str(t1), 0) or 0)
        except (TypeError, ValueError, AttributeError):
            _lim1500 = 0
        best = None
        _kmax1195 = max(1, min(ZUSATZ_MAX_JOBS, R, slots_bau))

        def _eingabe1195(k):
            """(Runs je Job, Planer-, Forschungs-Eingabe) mit k Jobs."""
            r = int(math.ceil(R / k))
            pe2 = _cp.deepcopy(pe_akt)
            pe2.setdefault("per_item_cap", {})[str(tid)] = k
            pe2.setdefault("per_item_runs_cap", {})[str(tid)] = r
            fe2 = _cp.deepcopy(fe_akt)
            fe2.setdefault("kopie", []).append([-tid, t1, cps * r * (k - 1)])
            fe2.setdefault("orig", {}).setdefault(str(t1), 1)
            return r, pe2, fe2

        def _probe1195(k):
            _r, pe2, fe2 = _eingabe1195(k)
            return _rechne(pe2, fe2, tid, t1)
        # VORPRUEFUNG: lohnt dieser Kandidat UEBERHAUPT? Ein Bauteil, das
        # die Stufe nicht aufhaelt, wird durch mehr Kopien nicht schneller -
        # bei ihm 19 von 21 Kandidaten. Erst wenn eine Probe die
        # Mindest-Ersparnis bringt, wird jede Job-Zahl durchgerechnet.
        _lohnt1195 = False
        for _kp in sorted({_k for _k in ZUSATZ_PROBEN + (_kmax1195,)
                           if 2 <= _k <= _kmax1195}):
            if _lim1500 and math.ceil(R / _kp) > _lim1500:
                continue                # emm1500: so grosse Kopie gibt es nicht
            try:
                if ges - _probe1195(_kp) >= ZUSATZ_MIN_GEWINN_S:
                    _lohnt1195 = True
                    break
            except Exception:
                continue
        if not _lohnt1195:
            continue
        for k in range(2, _kmax1195 + 1):
            if _lim1500 and math.ceil(R / k) > _lim1500:
                continue                # emm1500
            r, pe2, fe2 = _eingabe1195(k)
            try:
                g = _rechne(pe2, fe2, tid, t1)
            except Exception:
                continue
            if best is None or g < best[0] - 1.0:
                best = (g, k, r, pe2, fe2)
        if best is not None and ges - best[0] >= ZUSATZ_MIN_GEWINN_S:
            aus[tid] = {"k": best[1], "runs": best[2], "t1": t1, "cps": cps,
                        "vorher": ges, "nachher": best[0]}
            ges, pe_akt, fe_akt = best[0], best[3], best[4]
    if _key1195 is not None:
        with _ZUSATZ_SPERRE:
            _ZUSATZ_MERKER["schluessel"] = _key1195
            _ZUSATZ_MERKER["ergebnis"] = _cp.deepcopy(aus)
    return aus


def forschung_eingabe_schlank(kopie, originale, inv, copy_chars, inv_chars,
                             kopie_max=None, ganz=True):
    """Die Eingaben der Stufen Copying + Invention eines Plans, klein genug
    fuer den gespeicherten Plan (emm1099, Nutzer "3 ja": Forschung in die
    Verteilung einrechnen). `kopie` = [(bp, t1, Sekunden des Kopierjobs)],
    `originale` = {t1: Anzahl Originale}, `inv` = [(bp, Jobs, Sekunden je
    Job)], `*_chars` = [(cid, Science-Slots)] - genau die Werte, mit denen
    der Run planner seine Science-Stufen rechnet. Rein."""
    def _i(x):
        try:
            return int(x or 0)
        except (TypeError, ValueError):
            return 0
    k = [[_i(bp), _i(t1), float(s or 0)] for bp, t1, s in (kopie or [])]
    t1s = {x[1] for x in k if x[1]}
    aus = {"kopie": k,
           "orig": {str(t): _i((originale or {}).get(t)) for t in sorted(t1s)},
           "inv": [[_i(bp), _i(n), float(s or 0)] for bp, n, s in (inv or [])],
           "copy_chars": [[_i(c), _i(s)] for c, s in (copy_chars or [])],
           "inv_chars": [[_i(c), _i(s)] for c, s in (inv_chars or [])]}
    # (emm1500) `kopie_max` = {T1-Blaupause: max Runs einer Kopie} - nur wenn
    # bekannt; ohne Angabe ist die Eingabe Zeichen fuer Zeichen die alte.
    _km = {str(_i(t)): _i(m) for t, m in (kopie_max or {}).items() if _i(m) > 0}
    if _km:
        aus["kopie_max"] = _km
    if not ganz:                    # (emm1858) alter Plan mit Haken
        aus["geteilt"] = True
    return aus


def forschung_zeit(e, copy_chars=None, inv_chars=None):
    """(Copying-Sekunden, Invention-Sekunden) aus einer gespeicherten
    Forschungs-Eingabe - mit DENSELBEN Helfern wie der Run planner
    (`kopier_schritte`, `science_verteilen`, `science_dauer`; Regel 8a).
    `copy_chars` / `inv_chars` ersetzen die gespeicherten Charaktere (die
    Verteilung probiert andere). Ohne Charakter fuer eine Stufe, die Jobs
    hat -> unendlich. Rein."""
    e = e or {}
    cc = [(int(c), int(s)) for c, s in
          (copy_chars if copy_chars is not None else e.get("copy_chars") or [])]
    ic = [(int(c), int(s)) for c, s in
          (inv_chars if inv_chars is not None else e.get("inv_chars") or [])]
    kopie = [(int(bp), int(t1), float(s)) for bp, t1, s in (e.get("kopie") or [])]
    inv = [(int(bp), int(n), float(s)) for bp, n, s in (e.get("inv") or [])
           if int(n) > 0]
    cp = 0.0
    if kopie:
        if not any(s > 0 for _c, s in cc):
            cp = PAR_UNENDLICH
        else:
            t1je = {bp: t1 for bp, t1, _s in kopie}
            sek = {bp: s for bp, _t1, s in kopie}
            orig = {int(a): int(b) for a, b in (e.get("orig") or {}).items()}
            vert, wab = [], 0
            for grp in kopier_schritte([(bp, 1) for bp, _t1, _s in kopie],
                                       t1je, orig):
                wmax = wab
                for cid, welle, liste in science_verteilen(grp, cc):
                    welle += wab
                    wmax = max(wmax, welle)
                    vert.append((cid, welle, liste))
                wab = wmax
            cp = float(science_dauer(vert, lambda b: sek.get(b, 0.0),
                                     slots=dict(cc),
                                     kette=lambda b: t1je.get(b) or None))
    iv = 0.0
    if inv:
        if not any(s > 0 for _c, s in ic):
            iv = PAR_UNENDLICH
        else:
            sek_i = {bp: s for bp, _n, s in inv}
            iv = float(science_dauer(
                science_verteilen([(bp, n) for bp, n, _s in inv], ic,
                                  ganz=not e.get("geteilt")),
                lambda b: sek_i.get(b, 0.0), slots=dict(ic)))
    return cp, iv


def parallel_forschung_zeit(eingaben, belegt=None, heim=None):
    """Forschungs-Charaktere (Copying, Invention) NACH ZEIT auf die Plaene
    verteilen (emm1099) - vorher reihum nach Koepfen (`parallel_forschung`),
    weil die Forschungszeit nicht bekannt war.

    `eingaben` = {pid: forschung_eingabe}, `belegt` = {(cid, Schluessel)}
    der Rollen, die ein laufender Plan schon hat. Je Stufe: jeder Plan mit
    Jobs bekommt zuerst EINEN Charakter (der mit der laengsten Forschung
    zuerst), die uebrigen gehen einzeln an den Plan, dessen Forschung gerade
    am laengsten dauert. Rein.
    -> ({pid: {Schluessel: [cid]}}, {pid: {Schluessel: [(cid, slots)]}})"""
    stufen = (("bau_copy_chars", "copy_chars", "kopie", 0),
              ("bau_invention_chars", "inv_chars", "inv", 1))
    pids = sorted((eingaben or {}), key=str)
    _bel = {(int(c), str(k)) for c, k in (belegt or ())}
    hat = {pid: {s[0]: [] for s in stufen} for pid in pids}

    def _dauer(pid, idx):
        return forschung_zeit(
            eingaben[pid], hat[pid]["bau_copy_chars"],
            hat[pid]["bau_invention_chars"])[idx]

    for key, feld, arbeit, idx in stufen:
        nutzer = [p for p in pids if (eingaben[p] or {}).get(arbeit)]
        if not nutzer:
            continue
        pool = {}
        for p in nutzer:
            for c, s in ((eingaben[p] or {}).get(feld) or []):
                if int(c) > 0 and int(s) > 0 and (int(c), key) not in _bel:
                    pool[int(c)] = max(pool.get(int(c), 0), int(s))
        # ERST DIE EIGENEN (emm1106, Nutzer: "nicht zu fest splitten ...
        # sonst muss ich 1000 mal charaktere ein und aus und umloggen"):
        # `heim` = {pid: Charaktere, die fuer diesen Plan schon bauen oder
        # reagieren}. Ein Plan forscht zuerst mit seinen eigenen; freie
        # Charaktere (bei keinem Plan) kommen danach; der Charakter eines
        # ANDEREN Plans nur, wenn ein Plan sonst gar nicht forschen kann.
        _heim = {p: {int(c) for c in ((heim or {}).get(p) or ())}
                 for p in pids}
        _irgendwo = set().union(*_heim.values()) if _heim else set()
        benutzt = set()
        for p in sorted(nutzer, key=lambda p: (-_dauer(p, idx), str(p))):
            for c in sorted(_heim[p] & set(pool)):
                if c in benutzt:
                    continue          # forscht schon fuer einen anderen Plan
                vor = _dauer(p, idx)
                hat[p][key].append((c, pool[c]))
                if vor == PAR_UNENDLICH or _dauer(p, idx) < vor:
                    benutzt.add(c)
                else:
                    hat[p][key].pop()
        for p in nutzer:
            if _dauer(p, idx) != PAR_UNENDLICH:
                continue
            for c in sorted(pool):          # Notfall: sonst forscht er nie
                if c in benutzt or c not in _irgendwo:
                    continue
                if any(c == x for q in nutzer for x, _s in hat[q][key]):
                    continue
                if not any(c not in _heim[q] for q in [p]):
                    continue
                # nur, wenn auch kein freier Charakter da ist
                if any(f not in _irgendwo and f not in benutzt for f in pool):
                    break
                hat[p][key].append((c, pool[c]))
                benutzt.add(c)
                break
        for c in sorted(pool):
            if c in benutzt or c in _irgendwo:
                continue
            # Der Plan mit der laengsten Forschung zuerst; hilft ihm der
            # Charakter nicht (z.B. nur EIN Original zum Kopieren), geht er
            # an den naechsten. Hilft er keinem, bleibt er frei.
            for p in sorted(nutzer, key=lambda p: (-_dauer(p, idx),
                                                   len(hat[p][key]), str(p))):
                vor = _dauer(p, idx)
                hat[p][key].append((c, pool[c]))
                if vor == PAR_UNENDLICH or _dauer(p, idx) < vor:
                    break
                hat[p][key].pop()
    return ({pid: {k: [c for c, _s in v] for k, v in hat[pid].items()}
             for pid in pids}, hat)


def planer_fest_bauen(eingabe, chars, cap):
    """Die FESTE Eingabe eines gleichzeitig gebauten Plans (emm1096,
    Nutzer 28.11.2026: "wir muessen es hinbekommen dass sich nichts mehr
    veraendert nach starten des multi multi bauauftrages"). GEMESSEN an
    zwei eingefrorenen Plaenen: dieselbe Eingabe ergibt im Run planner
    exakt dieselbe Zuteilung - also wird die EINGABE festgeschrieben
    (zugeteilte Charaktere mit Slots und Tempo, Stueckzahlen, TE), nicht
    eine zweite Tabelle. `chars` = die zugeteilten Charaktere mit ihren
    Rollen, `cap` = {tid: zugeteilte Stueckzahl}."""
    fest = dict(eingabe or {})
    fest["chars"] = [dict(c) for c in (chars or [])]
    voll = {str(a): int(b) for a, b in ((eingabe or {}).get("per_item_cap") or {}).items()}
    for tid, n in (cap or {}).items():
        voll[str(int(tid))] = int(n)
    fest["per_item_cap"] = voll
    return fest


def planer_fest_anwenden(fest, jobs, chars):
    """Die LIVE gebauten Eingaben eines Planerlaufs durch die
    festgeschriebenen ersetzen. Die Jobs selbst (Runs, Fortschritt)
    bleiben die des Fensters - nur ihr TE-Faktor kommt aus `fest`.
    Die Charakter-OBJEKTE des Fensters bleiben erhalten (der Runplaner
    liest daraus weiter Namen und Skills), ueberschrieben werden Slots,
    Tempo und Rollen; wer nicht zugeteilt ist, faellt heraus.
    -> (jobs, chars, kwargs fuer schedule_build) oder None, wenn `fest`
    nicht zu den Jobs passt (andere Items) - dann rechnet das Fenster
    wie sonst."""
    if not fest or not (fest.get("chars") or []):
        return None
    _j, _c, kw = planer_eingabe_aufruf(fest)
    te = {int(j["tid"]): j.get("te_factor") for j in _j}
    kop = {int(j["tid"]): j.get("bpc_runs") for j in _j}      # emm1648
    if {int(j["tid"]) for j in (jobs or [])} != set(te):
        return None
    jobs2 = []
    for j in jobs:
        j2 = dict(j)
        # ohne eigenen TE-Faktor in der festen Eingabe gilt der globale -
        # ein inzwischen live gesetzter Wert darf dann NICHT durchkommen.
        if te.get(int(j["tid"])) is not None:
            j2["te_factor"] = te[int(j["tid"])]
        else:
            j2.pop("te_factor", None)
        # Kopien-Groessen ebenso: die von damals oder gar keine - ein vorher
        # festgeschriebener Plan verteilt nicht ploetzlich anders.
        j2.pop("bpc_runs", None)
        if kop.get(int(j["tid"])):
            j2["bpc_runs"] = kop[int(j["tid"])]
        jobs2.append(j2)
    live = {int(c["id"]): c for c in (chars or [])}
    chars2 = []
    for c in _c:
        c2 = dict(live.get(int(c["id"])) or c)
        for k in ("mfg_slots", "reaction_slots", "can_mfg", "can_react",
                  "mfg_time", "react_time"):
            c2[k] = c[k]
        chars2.append(c2)
    return jobs2, chars2, kw


def parallel_summe(zeilen):
    """Kennzahlen ALLER gleichzeitig gebauten Plaene zusammen (emm1097,
    Nutzer 28.11.2026: "soll das Fenster zeigen wie lange ich habe fuer
    alle Parallel Bauplaene zusammen, und wieviel Profit und margin ich
    mache nach abschluss aller Plaene").
    `zeilen` = [(sekunden | None, gewinn | None, kosten | None)] je Plan.
    Zeit = der LAENGSTE Plan (sie laufen nebeneinander, nicht
    nacheinander). Gewinn/Kosten = Summe ueber die Plaene MIT Schaetzung;
    `ohne` zaehlt die uebrigen - eine Summe, in der ein Plan fehlt, wird
    als solche gezeigt, nicht als Gesamtzahl verkauft.
    -> {zeit, gewinn, kosten, marge, ohne, ohne_zeit}"""
    zeit, gewinn, kosten, ohne, ohne_zeit, mit = None, 0.0, 0.0, 0, 0, 0
    for z, g, k in (zeilen or []):
        if z:
            zeit = max(zeit or 0.0, float(z))
        else:
            ohne_zeit += 1
        if g is None or k is None:
            ohne += 1
            continue
        gewinn += float(g)
        kosten += float(k)
        mit += 1
    return {"zeit": zeit, "gewinn": gewinn if mit else None,
            "kosten": kosten if mit else None,
            "marge": plan_marge_pct(gewinn, kosten) if mit else None,
            "no_est": ohne, "no_time": ohne_zeit}


def parallel_belegt(plaene, parallel_ids, ausser=None):
    """Was die gleichzeitig gebauten Plaene belegen - aus Sicht eines
    ANDEREN Plans (`ausser` = dessen id, None = neuer Plan).
    Abgeschlossene Plaene belegen nichts.
    -> ({(cid, rollen_key): plan_name}, {tid: reservierte Stueckzahl})"""
    ids = {str(x) for x in (parallel_ids or [])}
    rollen, bp = {}, {}
    for p in (plaene or []):
        if not isinstance(p, dict) or str(p.get("id")) not in ids:
            continue
        if p.get("done_manual") or str(p.get("id")) == str(ausser):
            continue
        name = str(p.get("label") or p.get("item_name") or "?")
        for key, liste in (p.get("rollen") or {}).items():
            for cid in (liste or []):
                rollen.setdefault((int(cid), str(key)), name)
        for tid, n in (p.get("bp_res") or {}).items():
            bp[int(tid)] = bp.get(int(tid), 0) + int(n or 0)
    return rollen, bp


def parallel_cap(cap, eigene, fremde):
    """Stueckzahlen fuer den Run planner des offenen Plans.
    `eigene` = {tid: n} (der Plan baut gleichzeitig mit anderen und hat
    diese Zuteilung) oder None; `fremde` = {tid: von anderen reserviert}.
    Eigene Zuteilung gilt (nie mehr als der Besitz); sonst Besitz minus
    Fremdes, mindestens 1."""
    aus = dict(cap or {})
    if eigene is not None:
        for tid, n in eigene.items():
            tid, n = int(tid), int(n or 0)
            if n > 0:
                aus[tid] = min(int(aus.get(tid, n) or n), n)
        return aus
    for tid, n in (fremde or {}).items():
        tid = int(tid)
        if tid in aus:
            aus[tid] = max(1, int(aus[tid]) - int(n or 0))
    return aus


def inv_jobs_und_slots(auftraege, chars, erlaubt=None):
    """DIE ZAHLEN FUER DEN TEXT NACH "AUTO-DISTRIBUTE" (emm1525) - rein.
    NUTZER 21.12.2026 (auf den Befund am eigenen Plan): "ja".

    NACHGESTELLT an der Kopie seines Plans: der Text sagte "26 invention
    job(s) spread over 139 science slots of 22 character(s)" - der Run
    planner verteilte 58 Jobs (eine Kopie traegt hoechstens 30 Runs, also
    entstehen bei Regler 1 mehrere Kopien: Buzzard 4 x 28), und erfinden
    durften laut Skills nur Charaktere mit zusammen 135 Slots. Der Text
    zaehlte die REGLER und ALLE Slots - zwei Zahlen, die nirgends gerechnet
    werden.

    `auftraege` = [(Blaupause, Jobs gleichzeitig)] wie der Run planner sie
    verteilt, `chars` = [(cid, Science-Slots)], `erlaubt` = {Blaupause:
    {cid}} wie bei `science_verteilen` (kein Eintrag oder niemand = fuer
    alle frei - dieselbe Regel dort). Ein Charakter zaehlt, wenn er Slots
    hat und MINDESTENS EINEN Auftrag nehmen darf.
    -> (Jobs, nutzbare Slots, nutzbare Charaktere)."""
    ch = []
    for c, s in (chars or []):
        try:
            if int(s or 0) > 0:
                ch.append((c, int(s)))
        except (TypeError, ValueError):
            continue
    auf = []
    for k, n in (auftraege or []):
        try:
            if int(n or 0) > 0:
                auf.append((k, int(n)))
        except (TypeError, ValueError):
            continue
    alle = {c for c, _s in ch}
    if not auf:
        return 0, sum(s for _c, s in ch), len(alle)
    darf = set()
    for k, _n in auf:
        e = set((erlaubt or {}).get(k) or ()) & alle
        darf |= (e or alle)
    return (sum(n for _k, n in auf),
            sum(s for c, s in ch if c in darf), len(darf))


def kopien_runs_text(kopien, runs):
    """"4 copies - 52 runs" mit richtiger EINZAHL (emm1525): in der Liste
    "T1 copies needed" stand bei einem einzelnen Kopierjob "1 copies -
    1 runs" (Nutzer-Bild 21.12.2026, Talwar)."""
    from ..sprache import t as _txt
    try:
        _eins_k, _eins_r = int(kopien) == 1, int(runs) == 1
    except (TypeError, ValueError):
        _eins_k = _eins_r = False
    return ((_txt("1 copy") if _eins_k
             else _txt("{k} copies").format(k=kopien))
            + " \u00b7 "
            + (_txt("1 run") if _eins_r
               else _txt("{r} runs").format(r=runs)))


def runs_rest_text(n, fehlt):
    """"6 runs missing" / "29 runs too many" mit richtiger Einzahl
    (emm1525) - dieselbe Stelle fuer beide Listen (T1 und T2)."""
    from ..sprache import t as _txt
    try:
        _eins = int(n) == 1
    except (TypeError, ValueError):
        _eins = False
    if fehlt:
        return (_txt("1 run missing") if _eins
                else _txt("{n} runs missing").format(n=n))
    return (_txt("1 run too many") if _eins
            else _txt("{n} runs too many").format(n=n))


def inv_slots_fuer_regler(slots, split):
    """Das Feld "Free science slots" darf nie UNTER dem groessten
    gespeicherten Regler stehen (emm1524) - rein.

    NACHGESTELLT an der Kopie seines Plans (21.12.2026): das Feld wird nicht
    mit dem Plan gespeichert und faellt nach einem Neustart auf 10 zurueck.
    Stand ein Regler im Plan auf 25, zeigte er danach 10 (sein rechtes Ende
    ist dieses Feld), waehrend Run planner und Listen weiter mit 25
    rechneten - zwei Zahlen fuer dieselbe Sache, und der erste Griff an den
    Regler haette die 10 gespeichert. Nutzer: "Ja, beheben".
    `split` = {Blaupause: Jobs gleichzeitig} aus dem Plan. -> int >= 1."""
    try:
        s = max(1, int(slots or 0))
    except (TypeError, ValueError):
        s = 1
    for v in (split or {}).values():
        try:
            s = max(s, int(v))
        except (TypeError, ValueError):
            continue
    return s


def kopien_frisch_geliefert(geliefert, t1, stand_fn, ts_fn):
    """GERADE ABGEHOLTE KOPIEN, DIE EVES BLAUPAUSEN-LISTE NOCH NICHT ZEIGT
    (emm1522) - rein. Nutzer 21.12.2026 auf die Liste meiner Maengel ("bis zu
    einer Stunde stehen frisch abgeholte Kopien weder als Job noch als Besitz
    da"): "alles beheben".

    KEIN ZEITFENSTER, SONDERN EIN BELEG: ein Kopierjob (Aktivitaet 5) dieser
    Blaupause zaehlt genau dann, wenn er NACH dem Datenstand der Blaupausen-
    Liste seines Empfaengers abgeliefert wurde (`completed_date` >
    `stand_fn(job)`, ESIs `Last-Modified`). Dann kann die Liste die Kopien
    noch nicht enthalten - und sobald sie nachzieht, ist ihr Stand juenger
    als die Lieferung und der Job faellt von selbst heraus (kein doppeltes
    Zaehlen). Unbekannter Stand oder unlesbares Datum: zaehlt nicht.
    `geliefert` = `_bd_delivered_jobs` (job_id, runs = Kopien,
    licensed_runs = Runs je Kopie, completed_date, char_id, corp_id).
    -> (Kopien, Runs zusammen, [(Kopien, Runs je Kopie)])."""
    teile, gesehen = {}, set()
    try:
        _t1 = int(t1 or 0)
    except (TypeError, ValueError):
        return (0, 0, [])
    for j in (geliefert or ()):
        try:
            if (int(j.get("product_type_id") or 0) != _t1
                    or int(j.get("activity_id") or 0) != 5):
                continue
            k = int(j.get("runs") or 0)
            r = int(j.get("licensed_runs") or 0)
        except (TypeError, ValueError, AttributeError):
            continue
        if k <= 0 or r <= 0:
            continue
        fertig, stand = ts_fn(j.get("completed_date")), stand_fn(j)
        if fertig is None or stand is None or float(fertig) <= float(stand):
            continue
        jid = j.get("job_id")
        if jid is not None:
            if jid in gesehen:
                continue
            gesehen.add(jid)
        teile[r] = teile.get(r, 0) + k
    st = [(k, r) for r, k in sorted(teile.items(), reverse=True)]
    return (sum(k for k, _r in st), sum(k * r for k, r in st), st)


def kopierjobs_laufend(jobs):
    """LAUFENDE KOPIERJOBS EINER BLAUPAUSE (emm1521) - rein. NUTZER 21.12.2026
    zum Bild der Liste "T1 copies needed" neben seinen Industry-Jobs (Heron:
    "0 copies - 0 runs", "112 runs missing", waehrend der Kopierjob "x 7"
    laeuft): "die missing Runs in T1 Copies needed achtet die bitte auf was
    in den ingame Kopier Auftraegen gerade laeuft, ist der Auftrag gestartet,
    dann bittie diese Runs mitzaehen".

    `jobs` = die ESI-Jobs dieser Blaupause (`_bd_active_jobs_alle[t1]`, alle
    Bau-Charaktere und die Corp). Gezaehlt wird nur KOPIEREN (Aktivitaet 5),
    laufend, pausiert oder fertig-aber-nicht-abgeholt. `runs` eines
    Kopierjobs = Zahl der Kopien, `licensed_runs` = Runs je Kopie; fehlt
    eine der beiden Zahlen, zaehlt der Job nicht (lieber nichts als eine
    geratene Zahl).
    -> (Kopien, Runs zusammen, [(Kopien, Runs je Kopie)])."""
    teile = {}
    for j in (jobs or ()):
        try:
            if int(j.get("activity_id") or 0) != 5:
                continue
            _zustand = j.get("status")
            if _zustand not in ("active", "paused", "ready"):
                continue
            k = int(j.get("runs") or 0)
            r = int(j.get("licensed_runs") or 0)
        except (TypeError, ValueError, AttributeError):
            continue
        if k <= 0 or r <= 0:
            continue
        teile[r] = teile.get(r, 0) + k
    st = [(k, r) for r, k in sorted(teile.items(), reverse=True)]
    return (sum(k for k, _r in st), sum(k * r for k, r in st), st)


def bp_besitzer(eintraege, type_id, original=False):
    """WER HAT SIE? (emm1520) Die freien Blaupausen EINES Typs je Besitzer -
    rein. NUTZER 21.12.2026 zum Bild der Liste "T1 copies needed" (Condor:
    "11 copies - 87 runs", "29 runs too many") neben seinem Hangar: "da
    stimmt was nicht ich habe nicht 29 Runs too many". Die Liste zaehlt die
    Kopien ALLER Charaktere und der Corp-Hangars zusammen - im Hangar EINES
    Charakters liegt nur ein Teil. Ohne die Aufteilung laesst sich die Zahl
    nicht mit dem Spiel vergleichen (und genau dafuer ist die Liste da).

    `eintraege` = die Blaupausen-Rohliste (`_bd_owned_bp_cache`, jeder
    Eintrag traegt `char` = Charakter- bzw. Corp-Name). Kopien: nur mit Runs
    (dieselbe Regel wie `t1_kopien_frei` - die Summe hier IST dessen Zahl).
    -> [(Besitzer, [(Stueck, Runs je Stueck)])], Besitzer nach Namen, die
    groessten Kopien zuerst; bei Originalen ist "Runs" 0."""
    try:
        tid = int(type_id or 0)
    except (TypeError, ValueError):
        return []
    je = {}
    for b in (eintraege or ()):
        try:
            if (int(b.get("type_id") or 0) != tid
                    or bool(b.get("is_bpo")) != bool(original)):
                continue
            menge = int(b.get("quantity", 1) or 1)
            r = 0 if original else max(0, int(b.get("runs", 0) or 0))
        except (TypeError, ValueError, AttributeError):
            continue
        if menge <= 0 or (not original and r <= 0):
            continue
        d = je.setdefault(str(b.get("char") or "?"), {})
        d[r] = d.get(r, 0) + menge
    return [(wer, [(n, r) for r, n in sorted(je[wer].items(), reverse=True)])
            for wer in sorted(je, key=lambda w: w.lower())]


def bp_besitzer_text(besitzer, original=False):
    """`bp_besitzer` als eine Zeile: "Name: 4 x 13, 2 x 5 . Name: 7 x 5";
    bei Originalen nur der Name (mit Stueckzahl ab 2). Rein."""
    teile = []
    for wer, stapel in (besitzer or []):
        if original:
            n = sum(int(k) for k, _r in stapel)
            teile.append(wer if n == 1 else f"{wer} \u00d7{n}")
        else:
            teile.append(wer + ": " + ", ".join(
                f"{k} \u00d7 {r}" for k, r in stapel))
    return " \u00b7 ".join(teile)


def zusatz_kopierjob(zz):
    """Der Kopierjob EINES Zusatzkopien-Vorschlags (emm1123): `k` Jobs laufen
    gleichzeitig, einer davon am Original selbst - kopiert werden also k - 1
    Kopien mit je `runs` Runs. EINE Stelle fuer den Run planner und die Liste
    "T1 copies needed" (emm1519, Regel 9). Rein."""
    return {"kopien": max(0, int((zz or {}).get("k") or 0) - 1),
            "runs_je_kopie": max(0, int((zz or {}).get("runs") or 0))}


def _t1_auftrag_lesen(a):
    """(t1, kopien, runs je kopie, art, bedarf) eines Kopier-Auftrags oder
    None, wenn er nicht lesbar ist."""
    try:
        return (int(a.get("t1") or 0), int(a.get("kopien") or 0),
                int(a.get("runs_je_kopie") or 0), str(a.get("art") or "inv"),
                int(a.get("bedarf") or 0))
    except (TypeError, ValueError, AttributeError):
        return None


def t1_kopier_zeilen(auftraege, besitz=None, in_jobs=None, frisch=None,
                     stapel=None):
    """Die Zeilen der Liste "T1 copies needed" (emm1519) - rein.

    NUTZER 21.12.2026 (Bild Invention-Reiter): "da gibts schon ein knopf T2
    Copies needed. genau dasselbe haette ich gerne unten dran T1 Copys Needed
    und T1 Originals needed" - "neben dran immer die Run anzahl insgesammt" -
    "damit ich im hangar manuell vergleichen kann ob ich wirklich alles habe
    und starten kann".

    `auftraege` = [{t1, tid, kopien, runs_je_kopie, art, bedarf}] - dieselben
    Kopierjobs, die der Run planner unter "Copying" zeigt
    (`_t1_kopier_auftraege`). `art`: "inv" = Kopien fuer die Invention,
    "extra" = Zusatzkopien fuer den Bau (emm1123), "own" = kein Original, die
    Invention laeuft aus eigenen T1-Kopien (emm1453) - dort wird nichts
    kopiert, gebraucht werden `bedarf` Runs.
    EINE ZEILE JE T1-BLAUPAUSE (so liegt sie auch im Hangar): brauchen zwei
    T2-Blaupausen dasselbe T1-Original, stehen ihre Kopien zusammen;
    `teile` = [(Kopien, Runs je Kopie)] sagt, wie sie sich aufteilen.
    `besitz` = {t1: (eigene freie Kopien, ihre Runs)}; None = NICHT GELADEN -
    dann bleiben Besitz und Ueberschuss None (Regel 1).
    `in_jobs` = {t1: `kopierjobs_laufend(...)`} (emm1521): was gerade kopiert
    wird, zaehlt beim Fehlbetrag wie Besitz - der Job ist gestartet, die
    Kopien kommen. Eigene Spalte (`job_kopien`, `job_runs`, `job_teile`),
    damit die Zahl nachvollziehbar bleibt.

    WAS NOCH GEBRAUCHT WIRD (emm1522, Nutzer 21.12.2026 auf meinen Mangel
    "gilt nur vor dem Start der Invention": "alles beheben und wenn di runs
    inventet werden dann auch als erledigt anzeigen ja?"). Ein Auftrag kann
    tragen: `versuche` (Versuche der Invention-Karte JETZT), `rest` (davon
    noch offen - aus `_inv_rest_versuche_jetzt`, DERSELBEN Zaehlung wie der
    Materialien-Reiter; None = unbekannt, z. B. Plan nicht eingefroren),
    `plan` (Versuche des eingefrorenen Plans, nur fuer die Anzeige) und
    `erledigt` (die Karte plant nichts mehr, der Plan hatte aber Versuche).
    Gestartete Versuche brauchen keine Kopier-Runs mehr: `rest_runs` ist der
    Bedarf ABZUEGLICH der schon gestarteten, Fehlbetrag und Ueberschuss
    rechnen dagegen. `done` = bekannt und nichts mehr offen.
    `frisch` = {t1: `kopien_frisch_geliefert(...)`}: gerade abgeholte
    Kopien, die EVEs Liste noch nicht zeigt - zaehlen wie Besitz
    (`neu_kopien`, `neu_runs`, `neu_teile`).
    `stapel` = {t1: [(Kopien, Runs je Kopie)]} (emm1781, seit emm1782
    ALLE Kopien, die fuer diesen Plan zaehlen: Hangar, gerade abgeholt und in
    laufenden Kopierjobs, ohne das, was ein Plan weiter oben braucht): der
    Fehlbetrag
    zaehlt dann nur Kopien, die zu den Jobs PASSEN (`t1_deckung`, dieselbe
    Regel wie die Kopier-Zeile); `unpassend` = Kopien, die uebrig sind,
    waehrend noch etwas fehlt. None = nur Summen (alte Zaehlung)."""
    je = {}
    for a in (auftraege or []):
        g = _t1_auftrag_lesen(a)
        if g is None:
            continue
        t1, k, r, art, bedarf = g
        if not t1:
            continue
        erledigt = bool(a.get("erledigt"))
        if erledigt:
            k = r = bedarf = 0
        elif art == "own":
            if bedarf <= 0:
                continue
        elif k <= 0 or r <= 0:
            continue
        z = je.setdefault(t1, {"t1": t1, "kopien_noetig": 0, "runs_noetig": 0,
                               "_teile": {}, "ziele": [], "eigene": True,
                               "versuche": 0, "erfunden": 0, "rest_runs": 0,
                               "rest_bekannt": False, "_bedarf": []})
        voll = bedarf if art == "own" else k * r
        try:
            vers = max(0, int(a.get("versuche") or 0))
            rest = (None if a.get("rest") is None
                    else max(0, int(a.get("rest"))))
            plan = max(0, int(a.get("plan") or 0)) or vers
        except (TypeError, ValueError):
            vers, rest, plan = 0, None, 0
        if erledigt:
            z["rest_bekannt"] = True
            z["versuche"] += plan
            z["erfunden"] += plan
            offen = 0
        elif art == "extra" or rest is None or not vers:
            if art != "extra":
                z["versuche"] += plan
            offen = voll
        else:
            z["rest_bekannt"] = True
            z["versuche"] += plan
            z["erfunden"] += max(0, plan - rest)
            offen = 0 if rest <= 0 else max(0, voll - max(0, vers - rest))
        z["rest_runs"] += offen
        if offen > 0:
            # (emm1781) nur Invention-Jobs brauchen je EINE passende Kopie;
            # Bau-Kopien und "nur eigene Kopien" (emm1453) zaehlen Runs.
            z["_bedarf"].append(
                (r, offen, bool(a.get("begonnen")),
                 offen if rest is None else min(offen, rest))
                if art == "inv" else (1, offen, True, offen))
        if erledigt:
            z["eigene"] = False
        elif art == "own":
            z["runs_noetig"] += bedarf
        else:
            z["eigene"] = False
            z["kopien_noetig"] += k
            z["runs_noetig"] += k * r
            z["_teile"][r] = z["_teile"].get(r, 0) + k
        z["ziele"].append((art, a.get("tid")))
    aus = []
    for t1, z in je.items():
        z["teile"] = [(k, r) for r, k in sorted(z.pop("_teile").items(),
                                                reverse=True)]
        z["done"] = bool(z["rest_bekannt"]) and z["rest_runs"] == 0
        hat = None if besitz is None else (besitz.get(t1) or (0, 0))
        z["hat_kopien"] = None if hat is None else int(hat[0] or 0)
        z["hat_runs"] = None if hat is None else int(hat[1] or 0)
        _job = (in_jobs or {}).get(t1) or (0, 0, [])
        z["job_kopien"], z["job_runs"] = int(_job[0] or 0), int(_job[1] or 0)
        z["job_teile"] = list(_job[2] or [])
        _neu = (frisch or {}).get(t1) or (0, 0, [])
        z["neu_kopien"], z["neu_runs"] = int(_neu[0] or 0), int(_neu[1] or 0)
        z["neu_teile"] = list(_neu[2] or [])
        _da = (z["hat_runs"] or 0) + z["job_runs"] + z["neu_runs"]
        z["ueber_runs"] = (None if hat is None
                           else max(0, _da - z["rest_runs"]))
        z["fehlt_runs"] = (None if hat is None
                           else max(0, z["rest_runs"] - _da))
        _bed1781, z["unpassend"] = z.pop("_bedarf"), []
        z["je_kopie"] = max([b[0] for b in _bed1781] or [0])
        if hat is not None and stapel is not None:
            # DATIERT 28.12.2026 (emm1782): `stapel` traegt jetzt auch die
            # laufenden und gerade abgeholten Kopien (nach `t1_vorrang`).
            _g1781, _r1781, _b1781, _u1781 = t1_deckung(
                _bed1781, list(stapel.get(t1) or []))
            z["fehlt_runs"] = sum(b[1] for b in _r1781)
            if z["fehlt_runs"]:
                z["ueber_runs"], z["unpassend"] = 0, _u1781
        aus.append(z)
    return aus


def t1_original_zeilen(auftraege, lage=None):
    """Die Zeilen der Liste "T1 originals needed" (emm1519) - rein.

    Je T1-ORIGINAL, von dem der Plan kopiert: wie viele Kopierjobs, wie viele
    Kopien und wie viele Kopier-Runs zusammen. Auftraege der Art "own"
    (kein Original, Invention aus eigenen T1-Kopien) brauchen keines und
    stehen nicht hier. `lage` = {t1: (lage, Stueck, gerade_zurueck)} aus
    `t1_original_lage`; fehlt der Eintrag, gilt "unknown" - nichts behaupten
    (Regel 1)."""
    je, _jobs1847 = {}, {}
    for a in (auftraege or []):
        g = _t1_auftrag_lesen(a)
        if g is None:
            continue
        t1, k, r, art, _bedarf = g
        if not t1 or art == "own" or k <= 0 or r <= 0:
            continue
        if art == "inv":
            _jobs1847.setdefault(t1, []).append(
                (len(_jobs1847.get(t1, ())), t1, k, r, a.get("sek") or 0))
        z = je.setdefault(t1, {"t1": t1, "auftraege": 0, "kopien": 0,
                               "runs": 0, "ziele": []})
        z["auftraege"] += 1
        z["kopien"] += k
        z["runs"] += k * r
        z["ziele"].append((art, a.get("tid")))
    aus = []
    for t1, z in je.items():
        lg = (lage or {}).get(t1) or ("unknown", 0, False)
        z["lage"], z["originale"], z["zurueck"] = (
            str(lg[0]), int(lg[1] or 0), bool(lg[2]))
        # (emm1847) so viele Kopierjobs, wie der Run planner zeigt
        _j1847 = _jobs1847.get(t1) or []
        z["auftraege"] -= len(_j1847) - len(
            kopierjobs_zusammen(_j1847, {t1: z["originale"]}))
        aus.append(z)
    return aus


def t2_kopien_liste(needs, hat_runs=None, hat_kopien=None, originale=()):
    """Die Zeilen der Liste "T2 copies needed" (emm1361) - rein.

    NUTZER 11.12.2026: "ich wuensche im Bauplan zu sehen als Liste wieviele
    BPC T2 ich am Ende von welchen haben muss um alle meine endprodukte
    bauen zu koennen. Ich will das wissen um von anfang an den BPC T2
    ueberschuss den ich inventet habe ingame aus dem Hangar zu entfernen."

    `needs` = {bp: {tid, runs_noetig, runs_je_kopie}} aus den
    Invention-Karten (`_bd_invention_needs`). `hat_runs` / `hat_kopien` =
    eigene freie Kopien (`industry.owned_bp_runs` / `owned_bpc_kopien`);
    None heisst NICHT GELADEN - dann bleiben Besitz und Ueberschuss None
    ("wir wissen es nicht" ist nicht "du hast keine", Regel 1).
    GEZAEHLT WIRD IN RUNS: eigene Kopien koennen verschieden viele Runs
    tragen (ohne Decryptor 1, mit Symmetry 3) - die Stueckzahl allein sagt
    nicht, ob es reicht. `kopien_noetig` = Runs / Runs je Kopie des Plans,
    AUFgerundet (Regel 3)."""
    aus = []
    for bp, d in (needs or {}).items():
        try:
            noetig = int((d or {}).get("runs_noetig") or 0)
            je = max(1, int((d or {}).get("runs_je_kopie") or 1))
            tid = int((d or {}).get("tid") or 0)
        except (TypeError, ValueError):
            continue
        if noetig <= 0:
            continue
        kop = -(-noetig // je)
        original = bp in (originale or ())
        hr = (None if hat_runs is None or original
              else int((hat_runs or {}).get(bp, 0) or 0))
        hk = (None if hat_kopien is None or original
              else int((hat_kopien or {}).get(bp, 0) or 0))
        aus.append({"bp": bp, "tid": tid, "runs_noetig": noetig,
                    "runs_je_kopie": je, "kopien_noetig": kop,
                    "original": original, "hat_runs": hr, "hat_kopien": hk,
                    "ueber_runs": None if hr is None else max(0, hr - noetig),
                    "fehlt_runs": None if hr is None else max(0, noetig - hr)})
    return aus


def plan_sortier_rang(info, eingefroren):
    """Sortierschluessel einer Plan-Karte fuer "Sort by progress" (rein).

    (emm1359, Nutzer 11.12.2026: "sinnvoll wenn der button nur
    eingefrorene plaene sortiert?" -> "bauen".) Drei Gruppen:
      0  EINGEFRORENE offene Plaene - der am weitesten gebaute zuerst;
      1  Plaene IN ARBEIT (nicht eingefroren) - in ihrer bisherigen Folge
         (gleicher Schluessel, die Sortierung ist stabil). Vorher mischten
         sie sich mit 0 % unter die eingefrorenen: ein Plan, an dem noch
         geplant wird, hat keinen Baufortschritt;
      2  FERTIGE (von Hand abgeschlossen, Stueckzahl erreicht oder 100 %).
    `info` = {qty, built, pct, done_manual} aus der Fertig-Pruefung.
    Nur ANZEIGE - die Bau-Prioritaet kommt aus `plan_rang`."""
    info = info or {}
    _q = int(info.get("qty") or 0)
    _b = int(info.get("built") or 0)
    _pc = info.get("pct")
    if _pc is None:
        _pc = (100.0 * _b / _q) if _q else 0.0
    fertig = bool(info.get("done_manual")) or (_q and _b >= _q) or _pc >= 100
    if fertig:
        return (2, -float(_pc))
    if not eingefroren:
        return (1, 0.0)
    return (0, -float(_pc))


def plan_marge_pct(gewinn, kosten):
    """Marge in Prozent wie im Bauplan-Fenster: Gewinn / gesamte Kosten
    (Bau + eigene Fahrten + Extrakosten). None ohne Kosten - dann gibt es
    nichts zu teilen und die Karte zeigt nichts (emm1090)."""
    try:
        g, k = float(gewinn), float(kosten)
    except (TypeError, ValueError):
        return None
    if k <= 0:
        return None
    return g / k * 100.0


def auto_plan_tiefe(lagen, ziel, grenze_pct):
    """WELCHE FERTIGUNGSTIEFE "AUTO BUILD PLAN" NIMMT (emm1061, Nutzer
    27.11.2026: "einen button der einfach Auto Build Plan heisst und alles
    perfekt einstellt ... 2 optionen cheapest Way oder Cheapest Time, also so
    schnell wie moeglich bauen, so dass es sich aber dennoch lohnt").

    `lagen` = [(schluessel, gewinn, marge_pct, bau_sekunden)] - je Stufe das,
    was der Bauplan nach dem Umschalten WIRKLICH zeigt (gemessen, nicht
    geschaetzt); gewinn/marge None = ohne Verkaufspreis nicht bewertbar.
    `ziel` "profit": der hoechste Gewinn (Gleichstand: die kuerzere Bauzeit).
    `ziel` "zeit": die kuerzeste Bauzeit unter den Stufen, die Gewinn machen
    UND deren Marge mindestens `grenze_pct` ist (Nutzer-Entscheid: die
    Ziel-Marge aus den Einstellungen); Gleichstand: der hoehere Gewinn.
    Erreicht KEINE Stufe die Grenze, gewinnt der hoechste Gewinn - lieber
    langsam verdienen als schnell nichts.
    Rein -> (schluessel | None, grund) mit grund "profit" / "fastest" /
    "none" (Grenze von keiner Stufe erreicht)."""
    brauchbar = [l for l in (lagen or []) if l and l[1] is not None]
    if not brauchbar:
        return None, "none"

    def _meister(ls):
        return max(ls, key=lambda l: (float(l[1]), -float(l[3] or 0)))

    if ziel != "zeit":
        return _meister(brauchbar)[0], "profit"
    try:
        grenze = float(grenze_pct or 0)
    except (TypeError, ValueError):
        grenze = 0.0
    lohnt = [l for l in brauchbar
             if float(l[1]) > 0 and l[2] is not None and float(l[2]) >= grenze]
    if not lohnt:
        return _meister(brauchbar)[0], "none"
    return min(lohnt, key=lambda l: (float(l[3] or 0), -float(l[1])))[0], "fastest"


# Ab wann zwei Bauzeiten als "etwa gleich" gelten (emm1078) - dann
# entscheiden die Runden. Eine SETZUNG, keine Messung (dem Nutzer gesagt).
AUTO_RUNDEN_TOLERANZ = 0.10

# Wie viel Gewinn ein gesparter Neustart hoechstens kosten darf (emm1523).
# Eine SETZUNG, keine Messung - dem Nutzer vorher gesagt ("bauen").
AUTO_RUNDEN_GEWINN = 0.02


def auto_gewinn_haelt(vor, nach):
    """Kostet der Wechsel von `vor` nach `nach` hoechstens
    `AUTO_RUNDEN_GEWINN` vom Gewinn? Lagen = (schluessel, gewinn, ...).
    Ohne bekannten Gewinn (oder wenn `vor` keinen macht) gibt es kein
    Urteil - dann True, die Regel greift nicht. Rein."""
    try:
        gv, gn = vor[1], nach[1]
        if gv is None or gn is None:
            return True
        gv, gn = float(gv), float(gn)
    except (TypeError, ValueError, IndexError):
        return True
    if gv <= 0:
        return True
    return gn >= gv * (1.0 - AUTO_RUNDEN_GEWINN)


def auto_dec_schnell(vor, nach, grenze_pct, runden_vor=None, runden_nach=None):
    """Ist die Decryptor-Wahl `nach` im Schnell-Modus BESSER als `vor`
    (emm1061)? Lagen = (schluessel, gewinn, marge_pct, bau_sekunden).
    Immer Bedingung: Gewinn bleibt, die Marge haelt die Grenze (ohne
    Verkaufspreis entscheidet nur die Zeit).

    OHNE Runden: nur wenn die Bauzeit WIRKLICH kuerzer ist.

    MIT Runden (emm1078, Nutzer 27.11.2026, zweimal: "fastest build ist
    nicht unbedingt am schnellsten ... fewest build slots ist schneller,
    weil ich mehrere Bauslots gleichzeitig belegen kann und weniger
    Bau-Runden habe" - und nach emm1076: "wird immernoch fastest build
    decryptor gewaehlt"). GEMESSEN an seinen Bildern: mit den TE-Decryptoren
    rechnet der Planer 4 d 15 h 10 m fuer die Endstufe, mit den
    Runs-Decryptoren 4 d 15 h 31 m - 21 Minuten Unterschied, aber 5 und mehr
    Runden statt einer. Der Planer rechnet jede Runde als SOFORT neu
    gestartet; in Wirklichkeit muss er dafuer am Rechner sein. Deshalb:
      - deutlich kuerzer (mehr als die Toleranz) gewinnt immer;
      - bei ETWA GLEICHER Bauzeit (innerhalb der Toleranz) gewinnt, wer
        WENIGER RUNDEN hat (weniger Neustarts von Hand);
      - bei gleichen Runden entscheidet die Zeit.

    DER GESPARTE NEUSTART DARF NICHT BELIEBIG GEWINN KOSTEN (emm1523,
    Nutzer 21.12.2026 "bauen"). GEMESSEN an der Kopie seines Plans "All 4
    Mainfaction Ships" (Tiefe ab Komponenten): die Runs-Decryptoren waren
    9 Stunden LANGSAMER (38 d 10 h 49 m gegen 38 d 1 h 29 m), brachten
    1,27 Mrd ISK WENIGER (8,30 gegen 9,57 Mrd, Marge 17,6 % gegen 20,9 %)
    und gewannen trotzdem - 2 Runden statt 3, die Marge hielt die Grenze.
    Jetzt zaehlen weniger Runden nur noch als Vorteil, wenn der Gewinn
    dabei hoechstens um `AUTO_RUNDEN_GEWINN` (2 %, am GANZEN Plan) sinkt;
    sonst entscheidet allein die Zeit. Deutlich kuerzer gewinnt weiter
    immer - das ist das Ziel des Knopfes.
    Rein -> bool."""
    try:
        tv, tn = float(vor[3] or 0), float(nach[3] or 0)
        if nach[2] is None or nach[1] is None:
            if vor[2] is not None:
                return False
        elif not (float(nach[1]) > 0
                  and float(nach[2]) >= float(grenze_pct or 0)):
            return False
        if runden_vor is None or runden_nach is None:
            return tn < tv
        rv, rn = int(runden_vor), int(runden_nach)
        if tn < tv * (1.0 - AUTO_RUNDEN_TOLERANZ):
            return True
        if rn < rv and not auto_gewinn_haelt(vor, nach):
            return tn < tv              # emm1523: nur die Zeit zaehlt
        if tn <= tv * (1.0 + AUTO_RUNDEN_TOLERANZ) and rn < rv:
            return True
        return rn <= rv and tn < tv
    except (TypeError, ValueError, IndexError):
        return False


def schnellste_decryptor_wahl(lagen):
    """WELCHE DECRYPTOR-EINSTELLUNG IST WIRKLICH DIE SCHNELLSTE (emm1505,
    Nutzer 21.12.2026 am Buendel "All 4 Mainfaction Ships": "ich habe auto
    decryptor fastest build gewaehlt und die Bauzeit sprang von 24 Tagen auf
    53 Tage" - "dann sollte der das schon machen ja").

    (emm1523) Eine Lage darf als viertes Feld den GEWINN tragen - dann gilt
    auch hier: weniger Runden zaehlen nur, wenn es hoechstens 2 % Gewinn
    kostet (`auto_gewinn_haelt`). Ohne Gewinn wie bisher.
    `lagen` = [(schluessel, bau_sekunden, runden)] in der Reihenfolge, in
    der sie gemessen wurden; die ERSTE ist der Stand vor dem Klick. Eine
    spaetere gewinnt nur, wenn sie nach DERSELBEN Regel besser ist, mit der
    "Auto build plan" vergleicht (`auto_dec_schnell`, hier ohne Gewinn und
    Marge - gefragt ist die Zeit): deutlich kuerzer gewinnt, bei etwa
    gleicher Zeit die mit weniger Runden, bei Gleichstand bleibt die
    fruehere. Damit macht der Knopf einen Plan NIE langsamer, als er war.
    Lagen ohne Zeit (0 = nicht messbar) zaehlen nicht; Runden 0 heissen
    "unbekannt", dann entscheidet nur die Zeit.
    Rein -> schluessel oder None (nichts messbar)."""
    best = None
    for lage in (lagen or ()):
        try:
            sek = float(lage[1] or 0)
            rnd = int(lage[2] or 0) if len(lage) > 2 else 0
            gew = lage[3] if len(lage) > 3 else None       # emm1523
        except (TypeError, ValueError, IndexError):
            continue
        if sek <= 0:
            continue
        if best is None:
            best = (lage[0], sek, rnd, gew)
            continue
        rv, rn = (best[2], rnd) if (best[2] and rnd) else (None, None)
        if auto_dec_schnell((best[0], best[3], None, best[1]),
                            (lage[0], gew, None, sek), 0, rv, rn):
            best = (lage[0], sek, rnd, gew)
    return best[0] if best else None


DECRYPTOR_ZIELE = ("profit", "runs", "zeit", "chance")


def decryptor_nach_ziel(ranked, dv_nach_name, ziel="profit", bedarf=None):
    """WELCHE ZEILE DER RANGLISTE GEWINNT (emm988, Nutzer 22.11.2026:
    "Autodecryptor fuer most Profit ... fuer wenigste Bauslots (also so dass
    man am meisten Runs bekommt in der T2 Blueprint) ... for fastest
    Building").

    `ranked` = Rangliste einer Karte, GUENSTIGSTE ZUERST (wie
    `invention_best_decryptor_by_real_cost`); `dv_nach_name` = {Name:
    (prob_mult, run_mod, me_mod, te_mod, type_id) | None}.
      profit -> die erste Zeile (niedrigste Gesamtkosten), wie bisher
      runs   -> der groesste Runs-Zuschlag (run_mod); MIT `bedarf` der
                Decryptor mit den WENIGSTEN T2-KOPIEN (s. u.)
      zeit   -> der groesste TE-Zuschlag (te_mod = kuerzeste Bauzeit)
      chance -> der groesste Chancen-Faktor (prob_mult, emm1041); "kein
                Decryptor" zaehlt als 1.0
    Gleichstand -> die GUENSTIGERE Zeile (kleinerer Rang). Leere Liste ->
    None. Unbekanntes Ziel -> wie profit.

    `bedarf` = (benoetigte T2-Runs, Runs je Kopie OHNE Decryptor) - nur fuer
    "runs" (emm1511, Nutzer 21.12.2026: "ja wir wollen einen intelligenten
    Bauplan"). GEMESSEN an der Kopie seines Plans: "meiste Runs" nahm auf
    allen 26 Karten den Augmentation - auch bei den XL-Torpedos, wo schon
    EINE Kopie reicht (10 Runs gebraucht, 10 je Kopie): kein Job gespart,
    16-19 Mio je Karte teurer. Worum es ihm geht, sind die NEUSTARTS, also
    die Zahl der T2-Kopien = ceil(Bedarf / Runs je Kopie). Deshalb: die
    wenigsten Kopien gewinnen; brauchen mehrere gleich viele, gewinnt die
    guenstigere Zeile (die Rangliste traegt den Decryptor-Preis schon in
    ihren Gesamtkosten). Die Runs je Kopie rechnet
    `industry.invention_outcome` - keine zweite Formel."""
    ranked = list(ranked or [])
    if not ranked:
        return None
    if ziel not in ("runs", "zeit", "chance"):
        return ranked[0]
    if ziel == "runs" and bedarf:
        try:
            _need, _basis = int(bedarf[0] or 0), int(bedarf[1] or 1)
        except (TypeError, ValueError, IndexError):
            _need = 0
        if _need > 0:
            from .. import industry as _ind1511
            _best, _bk = None, None
            for r in ranked:                 # guenstigste zuerst
                dv = (dv_nach_name or {}).get(r.get("name"))
                _rj = int(_ind1511.invention_outcome(_basis, 1.0, dv)["runs"])
                _kop = -(-_need // max(1, _rj))          # aufrunden
                if _bk is None or _kop < _bk:
                    _best, _bk = r, _kop
            return _best
    _ix = {"runs": 1, "zeit": 3, "chance": 0}[ziel]

    def _wert(r):
        dv = (dv_nach_name or {}).get(r.get("name"))
        try:
            _w = (dv or (1.0, 0, 0, 0))[_ix] or 0
            # der Chancen-Faktor ist eine Kommazahl (1.2, 1.8, 0.6)
            return float(_w) if ziel == "chance" else int(_w)
        except (TypeError, ValueError, IndexError):
            return 0
    _best, _bw = None, None
    for r in ranked:                     # erster Treffer gewinnt = guenstiger
        w = _wert(r)
        if _bw is None or w > _bw:
            _best, _bw = r, w
    return _best


# (emm1431) REIHENFOLGE WIE MAN ES TUT: speichern -> einfrieren -> kaufen
# (der Knopf heisst seit emm1403 "Freeze plan - then buy"); vorher stand
# "einkauf" VOR "frost" und "gespeichert".
CHECKLISTE = ("tiefe", "repro", "fracht", "decryptor", "invzeit",
              "blaupausen", "gespeichert", "frost", "einkauf", "jobs")


def checkliste_stand(f):
    """DIE CHECKLISTE DES BAUPLANS (emm1044, Nutzer 26.11.2026: "Ich moechte
    gerne eine Checklist einfuehren die sich selbst aktualisiert").

    `f` = Fakten des offenen Plans, Rueckgabe [(punkt, ja)] in fester
    Reihenfolge. NUR ANZEIGE - nichts hiervon rechnet am Plan.
      tiefe       Fertigungstiefe in DIESEM Plan angeklickt
      repro       Reprocessing-Haken angeklickt oder einer ist an
      fracht      ein Frachtsatz (ISK/m3 oder je Fahrt) ist eingetragen
      decryptor   jede Invention-Karte hat eine bestaetigte Decryptor-Wahl
      invzeit     der Regler "Invention jobs at once" wurde gezogen
      gespeichert Plan gespeichert
      frost       Plan eingefroren
      einkauf     im Einkaufsfenster gehandelt: fuer Multibuy kopiert oder
                  "Go to Shopping List" (emm1431 - vorher schon das blosse
                  OEFFNEN des Fensters, und Einfrieren hiess "gekauft"; seit
                  emm1403 wird aber VOR dem Kauf eingefroren)
      blaupausen  (emm1753) keine fehlt, oder jede fehlende ist bestaetigt
                  ("bp|Name" in `beruehrt`; Besitz unbekannt: "bp|?")
      jobs        (emm1753) jede Stufe im Run planner ist abgeliefert
    Die zwei Invention-Punkte gibt es nur, wenn der Plan erfindet.
    `beruehrt` enthaelt auch, was mit "Keep it" bestaetigt wurde (emm1753,
    Nutzer 27.12.2026: "schon voreingestellt aber noch nicht gruen ... man
    muss also etwas machen")."""
    f = f or {}
    ber = set(f.get("beruehrt") or ())
    try:
        fracht = float(f.get("fracht") or 0) > 0
    except (TypeError, ValueError):
        fracht = False
    aus = [("tiefe", "tiefe" in ber),
           ("repro", "repro" in ber or bool(f.get("repro_an"))),
           ("fracht", fracht or "fracht" in ber)]
    if f.get("invention"):
        aus.append(("decryptor", bool(f.get("decryptor_alle"))))
        aus.append(("invzeit", bool(f.get("inv_split")) or "invzeit" in ber))
    fehlt = f.get("bp_fehlt")
    aus.append(("blaupausen", ("bp|?" in ber) if fehlt is None else
                all("bp|" + str(n) in ber for n in fehlt)))
    aus.append(("gespeichert", bool(f.get("gespeichert"))))
    aus.append(("frost", bool(f.get("frost")) or "frost" in ber))
    aus.append(("einkauf", "einkauf" in ber))
    stufen = list(f.get("stufen") or ())
    aus.append(("jobs", bool(stufen)
                and all(s == "erledigt" for s in stufen)))
    # VON HAND UMGESCHALTET (emm1046, Nutzer 26.11.2026: "mit einem
    # Rechtsklick in der Checkliste soll man ebenfalls zu YES wechseln
    # koennen oder zurueck zu NO"): die Hand-Antwort gewinnt.
    hand = f.get("hand") or {}
    return [(k, bool(hand[k]) if k in hand else v) for k, v in aus]


# Welche Fragen der Checkliste zu welchem Reiter gehoeren (wie `_cl_gehe`).
REITER_FRAGEN = {"struktur": ("tiefe", "repro", "fracht"),
                 "invention": ("decryptor", "invzeit"),
                 "blueprints": ("blaupausen",),
                 "material": ("gespeichert", "frost", "einkauf"),
                 "runplan": ("jobs",)}


def reiter_fertig(stand, bp_fehlt=None, stufen=None, hand=None):
    """GRUENER HAKEN IM REITER (emm1717, Nutzer 27.12.2026: "dass auch ein
    gruener Haken im Tab selbst erscheint, nicht nur in der Checkliste").

    -> {Reiter: True / False / None}. None = nicht bekannt, kein Haken.
      struktur, invention, material   alle Fragen des Reiters stehen in der
                  Checkliste (`stand`) auf Ja - auch von Hand
      blueprints  `bp_fehlt` ist die Kaufliste fehlender Blaupausen: leer =
                  fertig, None = Besitz noch nicht geladen
      runplan     `stufen` sind die Zustaende der Stufen-Koepfe: ALLE
                  "erledigt" (abgeliefert) - im Bau zaehlt nicht"""
    stand = dict(stand or {})
    aus = {}
    for reiter, fragen in REITER_FRAGEN.items():
        da = [bool(stand[f]) for f in fragen if f in stand]
        aus[reiter] = all(da) if da else None
    # (emm1753) bestaetigt oder von Hand auf Ja: der Haken folgt der Frage.
    # Sonst wie bisher - auch "unbekannt" bleibt unbekannt.
    if not aus["blueprints"] and "blaupausen" not in (hand or ()):
        aus["blueprints"] = None if bp_fehlt is None else not bp_fehlt
    stufen = list(stufen or ())
    if not aus["runplan"] and "jobs" not in (hand or ()):
        aus["runplan"] = (all(s == "erledigt" for s in stufen)
                          if stufen else None)
    return aus


def checkliste_schritt(stand, reiter, offen):
    """DER SCHRITT, IN DEM MAN IST (emm1753, Nutzer 27.12.2026: "ja nur den
    schritt in dem man ist und man kann nur next druecken wenn alle punkte
    gruen sind").

    `reiter` = Schluessel der SICHTBAREN Reiter von links nach rechts,
    `offen` = der offene. -> {nr, von, fragen, ja, weiter}: `weiter` ist der
    naechste Reiter, None = es ist der letzte; `zurueck` (emm1755) der davor,
    None = es ist der erste. `ja` zaehlt die gruenen
    Punkte; "Next" geht erst bei ja == len(fragen). Rein."""
    stand, reiter = dict(stand or {}), list(reiter or ())
    if offen not in reiter:
        return None
    i = reiter.index(offen)
    fragen = [f for f in REITER_FRAGEN.get(offen, ()) if f in stand]
    return {"nr": i + 1, "von": len(reiter), "fragen": fragen,
            "ja": sum(1 for f in fragen if stand[f]),
            "weiter": reiter[i + 1] if i + 1 < len(reiter) else None,
            "zurueck": reiter[i - 1] if i else None}


def checkliste_hand_umschalten(f, punkt):
    """Rechtsklick auf `punkt`: die gezeigte Antwort umdrehen. Liefert die
    neue Hand-Tabelle. Entspricht die neue Antwort dem, was MoMa selbst
    erkennt, faellt der Hand-Eintrag weg - dann aktualisiert sich der Punkt
    wieder von allein."""
    f = dict(f or {})
    hand = dict(f.get("hand") or {})
    gezeigt = dict(checkliste_stand(f))
    if punkt not in gezeigt:
        return hand
    f["hand"] = {}
    selbst = dict(checkliste_stand(f)).get(punkt)
    neu = not gezeigt[punkt]
    if neu == selbst:
        hand.pop(punkt, None)
    else:
        hand[punkt] = neu
    return hand


def bp_kette_ohne(gekaufte_enden, blacklist, enden):
    """Items, deren Kette der Blueprints-Reiter NICHT zeigt (emm1016,
    Discord-Nutzer 23.11.2026: Blaupausen von Blacklist-Items wurden weiter
    verlangt; nachgestellt 24.11.2026 an "RD-Market Stats": der Plan baute
    und kaufte Acolyte I nicht mehr, die Zeile blieb).

    = gekaufte Buendel-Enden (emm951) + alles auf der Blacklist
    (`opts["excluded"]`: "bekomme ich, baue und kaufe ich nicht") - AUSSER
    den Enden selbst: ein Endprodukt kennt die Blacklist in der Rechnung
    nicht (`production_plan` baut es immer), also bleibt auch seine Zeile."""
    _enden = {int(x) for x in (enden or ())}
    aus = {int(x) for x in (gekaufte_enden or ())}
    aus |= {int(x) for x in (blacklist or ()) if int(x) not in _enden}
    return sorted(aus)


def bp_fehlt_text(runs, limit, nur_kopie=False):
    """(emm1604) Was fehlt bei "completely missing"? -> (Status, Tooltip).

    Discord-Wunsch 24.12.2026 (Spaceballs 2): sechs Avalanche geplant, der
    Reiter sagte "you need 1" - gemeint war EIN ORIGINAL. Wer Kopien kauft,
    braucht sechs: die Avalanche-Kopie traegt hoechstens 1 Run (SDE
    `maxProductionLimit`, `industry.kopie_limit`). Beides steht jetzt da.
    `nur_kopie`: eine T2-Kopie (erfindbar) - ein Original kauft man nicht.
    `limit` None = Rezeptdaten von vor 1.1.9 -> None (alter Text). Rein."""
    from ..sprache import t
    try:
        runs, limit = int(runs or 0), int(limit or 0)
    except (TypeError, ValueError):
        return None
    if runs <= 0 or limit <= 0:
        return None
    n = -(-runs // limit)                       # Regel 3: aufrunden
    if nur_kopie:
        status = (t("completely missing \u2013 you need 1 copy") if n == 1 else
                  t("completely missing \u2013 you need {n} copies").format(n=n))
    else:
        status = (t("completely missing \u2013 1 original or 1 copy") if n == 1
                  else t("completely missing \u2013 1 original or {n} copies")
                  .format(n=n))
    tip = t("You own neither an original nor a copy. The plan needs {runs} "
            "runs, one copy carries at most {max}: {n} full copies. Copies "
            "with fewer runs: you need more of them.").format(
        runs=runs, max=limit, n=n)
    if not nur_kopie:
        tip += " " + t("One original is always enough, but not every "
                       "blueprint is sold as an original.")
    return status, tip


def bp_rest_runs(ketten_runs, plan_runs, rest_runs):
    """Runs, fuer die der Blueprints-Reiter NOCH eine Blaupause verlangt
    (emm1015, Discord-Nutzer 23.11.2026: 12 geplant, 4 gebaut - der Reiter
    wollte weiter Blaupausen fuer 12; Nutzer 24.11.2026: "ja aber es soll
    klar sein dass es urspruenglich mal 12 waren").

    ketten_runs = Runs der Zeile (aus `full_build_chain`, volle Planmenge),
    plan_runs   = Runs desselben Items im gerechneten Plan (oder None),
    rest_runs   = davon noch offen (aus `_rest_runs_jetzt`, oder None).

    Abgezogen wird nur, was der Plan als ERLEDIGT kennt (plan - rest), nie
    mehr als die Zeile hat. Unbekannt (kein Plan, Item nicht im Plan) =
    nichts abziehen: lieber eine Blaupause zu viel verlangt (Regel 3)."""
    try:
        k = max(0, int(ketten_runs or 0))
        if plan_runs is None or rest_runs is None:
            return k
        erledigt = max(0, int(plan_runs) - max(0, int(rest_runs)))
    except (TypeError, ValueError):
        return max(0, int(ketten_runs or 0)) if isinstance(
            ketten_runs, (int, float)) else 0
    return max(0, k - erledigt)


def enden_ohne_blaupause(urteile, enden, mats_fn=None, grund=None):
    """WELCHE ENDPRODUKTE HABEN KEINE BLAUPAUSE? (emm1001, Nutzer 22.11.2026:
    "entferne endprodukte von denen ich keine Blueprints habe (also T1
    Blueprints die fehlen wenn ich davon die T2 machen will und so weiter)").

    `urteile` = die Zeilen des Blueprints-Reiters ({"tid", "bp_id",
    "erfunden", "quelle", "urteil"}; urteil = ok | fehlt | unklar |
    ungeladen), `enden` = type_ids der Endprodukte.
      * Ende mit Zeile "missing"                      -> sicher ohne Blaupause
      * ERFUNDENES Ende (T2): es zaehlt die QUELLE (T1-Original) - fehlt
        die, fehlt die Blaupause; die T2-Kopie selbst wird ja erfunden
      * "unklar" (Besitz eines Charakters/Corp-Hangars nicht lesbar) ->
        eigene Liste, NIE still mit entfernt (Regel 3)
      * Ende OHNE Zeile (gekauft, kein Rezept)      -> bleibt
      * AUCH DIE BAUTEILE (emm1750, Nutzer 27.12.2026: "mindestens ein
        Endprodukt sollte entfernt werden da ich kein Capital Jump drive
        Blueprint besitze"): `mats_fn(tid)` -> Zutaten eines Items. Gelaufen
        wird vom Ende durch alles, was der Plan SELBST baut ("noetig" der
        Zeile); fehlt dort eine Blaupause, zaehlt das Ende mit. Gekaufte,
        vorraetige und fertig gebaute Teile brauchen keine. `grund` = ein
        leeres dict, es bekommt {Ende: [Bauteil, ...]}.
    -> (sicher, unklar, ungeladen): zwei Listen in der Reihenfolge von
    `enden`, und True, wenn der Besitz gar nicht geladen ist."""
    je_tid = {}
    je_bp = {}
    for u in (urteile or []):
        try:
            if u.get("tid") is not None:
                je_tid.setdefault(int(u["tid"]), u)
            if u.get("bp_id") is not None:
                je_bp.setdefault(int(u["bp_id"]), u)
        except (TypeError, ValueError):
            continue
    def _urteil(u):
        urteil = u.get("urteil")
        # `kopie_da` (emm1750): die eigene T2-Kopie reicht schon - dann
        # erfindet niemand mehr und das T1-Original wird nicht gebraucht.
        if u.get("erfunden") and urteil == "ok" and not u.get("kopie_da"):
            # Erst der direkte Besitz des T1-Originals (emm1002: das
            # Original hat bei Rigs keine eigene Zeile), sonst seine Zeile.
            q = je_bp.get(int(u.get("quelle") or 0))
            if u.get("quelle_urteil"):
                urteil = u["quelle_urteil"]
            else:
                urteil = q.get("urteil") if q is not None else "ok"
        return urteil

    sicher, unklar, ungeladen = [], [], False
    for tid in (enden or []):
        u = je_tid.get(int(tid))
        if u is None:
            continue
        urteil = _urteil(u)
        if urteil not in ("missing", "ungeladen") and mats_fn is not None:
            _teile = {"missing": [], "unklar": []}
            _da, _offen = {int(tid)}, [int(tid)]
            while _offen:
                for m in mats_fn(_offen.pop()) or ():
                    z = je_tid.get(int(m))
                    if int(m) in _da or z is None or not z.get("noetig"):
                        continue
                    _da.add(int(m))
                    _offen.append(int(m))
                    _uz = _urteil(z)       # auch ein T2-TEIL wird erfunden
                    if _uz in _teile:
                        _teile[_uz].append(int(m))
                    elif _uz == "ungeladen":
                        ungeladen = True
            for _u in ("missing", "unklar"):       # sicher schlaegt unklar
                if _teile[_u]:
                    urteil = _u
                    if grund is not None:
                        grund[int(tid)] = _teile[_u]
                    break
        if urteil == "ungeladen":
            ungeladen = True
        elif urteil == "missing":
            sicher.append(int(tid))
        elif urteil == "unklar":
            unklar.append(int(tid))
    return sicher, unklar, ungeladen


def prozent_lesen(text):
    """Getippte Prozentzahl -> float (2 Stellen) oder None (emm1012).
    Nimmt "1.5", "1,5", " 1,50 % "; leer, Unsinn oder ausserhalb 0..100 =
    None ("nicht gesetzt") - ein unlesbarer Wert rechnet NICHTS (Regel 1)."""
    t_ = str(text or "").replace("%", "").replace(",", ".").strip()
    if not t_:
        return None
    try:
        v = float(t_)
    except ValueError:
        return None
    if not (0.0 <= v <= 100.0):
        return None
    return round(v, 2)


# ---------------------------------------------------------------------------
# BAUSTRUKTUREN SIND KEINE HANDELSPLAETZE (emm1132). Nutzer 29.11.2026 mit Bild
# des "Buy from"-Dropdowns: "hier sind strukturen drin die keine market hubs
# sein koennen, baustrukturen koennen kein markt Modul fitten" - auf die
# Rueckfrage "Ja, ausblenden".
# Ausgeblendet wird eine gemerkte Struktur, wenn sie im Structures-Reiter als
# Baustruktur VERKNUEPFT ist UND ihr Typ dort ein Engineering Complex, eine
# Refinery oder eine Astrahus ist. Fortizar und Keepstar bleiben - sein
# eigener Handels-Keepstar ist zugleich Baustruktur.
# EHRLICH: fuer Raitaru, Athanor, Tatara und Astrahus ist "kein Markt-Modul"
# belegt (nur L/XL, keine Refinery); Azbel und Sotiyo KOENNTEN laut EVE-Uni-
# Wiki eines tragen. Dass sie hier trotzdem verschwinden, ist der Entscheid
# des Nutzers - wer in einer Azbel handelt, verknuepft sie nicht als
# Baustruktur.
# ---------------------------------------------------------------------------
OHNE_MARKT_TYPEN = ("raitaru", "azbel", "sotiyo", "athanor", "tatara",
                    "astrahus")


def ohne_markt_ids(bau_structures, markt_cache=None) -> set:
    """{structure_id}: verknuepfte Baustrukturen, die kein Hub sind. Rein.

    (emm1137) PLUS jede Struktur, fuer die die ESI-Probe "kein Markt"
    gemessen hat (`struct_market_cache[sid] is False`) - derselbe Filter,
    den die Hub-Box oben, Regional Trading und Market Stocks schon immer
    benutzen. Bis dahin kannten ihn die Dropdowns im Bauplan nicht: beim
    Nutzer standen dort 14 Strukturen ohne Markt. "Unbekannt" (kein
    Eintrag) blendet nichts aus."""
    aus = set()
    for _k, _v in (markt_cache or {}).items():
        if _v is False:
            try:
                aus.add(int(_k))
            except (TypeError, ValueError):
                pass
    for b in (bau_structures or []):
        if str((b or {}).get("type") or "").lower() not in OHNE_MARKT_TYPEN:
            continue
        try:
            sid = int(b.get("link_structure_id") or 0)
        except (TypeError, ValueError):
            sid = 0
        if sid:
            aus.add(sid)
    return aus


# ---------------------------------------------------------------------------
# FAHRTEN JE HUB (emm1134). Nutzer 29.11.2026 am Bild (drei Kauf-Hubs, Zeile
# "2 trip(s) a 350'000 m3"): "ich habe 3 hubs gewaehlt.. wie ist das jetzt mit
# den Trips? es braucht mindestens 3 trips nicht nur 2". Die Zeile teilte nur
# das GESAMTVOLUMEN durch den Frachtraum - von jedem Hub, der etwas liefert,
# faehrt aber mindestens eine Fuhre.
# Aufgeteilt wird mit DENSELBEN Helfern wie die Einkaufslisten je Hub
# (`industry.multihub_leiter` / `multihub_split`, Regel 8a). Was kein Hub-Buch
# deckt, bleibt beim gescannten Hub (Schluessel "").
# ---------------------------------------------------------------------------
def fahrten_je_hub(mengen, vols, books, fracht, cap):
    """{hub: [m3, Fahrten]} fuer die Einkaufsliste `mengen` {tid: Stueck}.
    `books` = Hub-Buecher des Scans, `fracht` = ISK/m3 je Hub, `cap` =
    Frachtraum in m3 (<= 0: Fahrten 0). Fahrten AUFgerundet, mindestens 1 je
    Hub mit Volumen. Rein."""
    import math
    from .. import industry
    m3 = {}
    for tid, q in (mengen or {}).items():
        try:
            tid, q = int(tid), int(q or 0)
        except (TypeError, ValueError):
            continue
        v = float((vols or {}).get(tid, 0) or 0)
        if q <= 0 or v <= 0:
            continue
        lt = industry.multihub_leiter(books or {}, tid, fracht or {}, v)
        teile, rest = industry.multihub_split(lt, q) if lt else ({}, q)
        for hub, (n, _roh, _mit) in teile.items():
            m3[hub] = m3.get(hub, 0.0) + n * v
        if rest > 0:
            m3[""] = m3.get("", 0.0) + rest * v
    cap = float(cap or 0)
    return {h: [x, (max(1, int(math.ceil(x / cap))) if cap > 0 else 0)]
            for h, x in m3.items() if x > 0}


# ---------------------------------------------------------------------------
# TRANSPORT-ZEILE IN EINER ZEILE (emm1144). Nutzer 30.11.2026 mit Bild der
# Kopfkarte: "diese Karte hier nimmt mir in der Hoehe zu viel Platz ... Die
# Trip Warnung darf gerne kleiner sein". Die Warnung stand als eigene, 15 px
# grosse Zeile UNTER der Volumen-Angabe; jetzt haengt sie in normaler Groesse
# dahinter. Rein, damit die Zusammensetzung ohne Fenster pruefbar ist.
# ---------------------------------------------------------------------------
def transport_zeile(base, warnungen, farbe):
    """Volumen-Text und Warnungen als EINE Zeile (HTML), Warnungen farbig
    und fett, aber ohne eigene Schriftgroesse. Leere Teile fallen weg."""
    teile = [str(base or "")]
    for w in (warnungen or []):
        if w:
            teile.append(f'<span style="color:{farbe}; font-weight:700;">'
                         f'{w}</span>')
    return "  \u00b7  ".join(x for x in teile if x)


# ---------------------------------------------------------------------------
# RUECKFRACHT DER ENDPRODUKTE (emm1146). Nutzer 01.12.2026: "ich muss ja meine
# gebauten Produkte auch wieder auf die Handelsstation zurueckbringen ...
# fertig gebaute produkte haben einen viel hoeheren Kubik als einzelteile ...
# Hinfahrt Raw Material Freight Costs / Retour Fahrt Endproduct Freight Costs".
# Gerechnet wird mit DERSELBEN Fuhren-Regel wie die Hinfahrt
# (`industry.fracht_fuhren`). Im Multi-Plan traegt jedes Ende die Fracht
# seines EIGENEN Volumens - die Summe trifft die Gesamtkosten exakt.
# ---------------------------------------------------------------------------
def fracht_endprodukte(enden, vols, satz, cap, min_vol, pauschale):
    """`enden` {tid: gebaute Stueck}, `vols` {tid: m3 je Stueck, gepackt}.
    -> {"volumen", "fuhren", "kosten", "zuschlag", "je_ende": {tid: ISK},
        "vol_je_ende": {tid: m3}}. Rein."""
    from .. import industry
    vol_je = {}
    for tid, q in (enden or {}).items():
        try:
            v = float((vols or {}).get(int(tid), 0) or 0) * int(q or 0)
        except (TypeError, ValueError):
            continue
        if v > 0:
            vol_je[int(tid)] = v
    gesamt = float(sum(vol_je.values()))
    f = industry.fracht_fuhren(gesamt, satz, cap, min_vol, pauschale)
    je = ({x: f["kosten"] * v / gesamt for x, v in vol_je.items()}
          if gesamt > 0 else {})
    return {"volumen": gesamt, "fuhren": f["fuhren"], "kosten": f["kosten"],
            "zuschlag": f["zuschlag"], "je_ende": je, "vol_je_ende": vol_je}


def frachtraum_rueck(settings) -> float:
    """FRACHTRAUM DER RUECKFAHRT (emm1147, Nutzer 01.12.2026: "Rueckfahrt und
    hinfahrt Frachtkapazitaet kann unterschiedlich sein"). Eigener Wert
    `bau_transport_m3_end`; 0/leer = derselbe Frachtraum wie auf der
    Hinfahrt (`bau_transport_m3`) - so rechnet ohne Eingabe alles wie in
    emm1146."""
    def _z(k):
        try:
            return max(0.0, float((settings or {}).get(k, 0) or 0))
        except (TypeError, ValueError):
            return 0.0
    return _z("bau_transport_m3_end") or _z("bau_transport_m3")


# ---------------------------------------------------------------------------
# FRACHTER AUFFUELLEN (emm1370). Nutzer 11.12.2026: "die meisten
# Frachtservices fliegen erst los wenn sie den Frachter voll haben ... ein
# button 'Fill up full Freighter'. Dieser button erhoeht einem die gewaehlten
# endprodukte (gemischt) so dass sie in etwa moeglichst den letzten Frachter
# fuellen (auch wenn es mehrere Frachterfahrten sind), dabei wird auf die BPC
# T2 copy geschaut dass man da auch moeglichst die runs ausnutzt".
# REIN: die Funktion kennt weder Fenster noch Plan. Das Volumen einer
# Mengen-Kombination liefert `mess_fn` - im Bauplan ist das die ECHTE
# Rechenkette (`_bd_plan_kette`), nie eine Schaetzformel (Regel 8a).
# Geschaetzt wird nur, WELCHE Kombination als naechste gemessen wird;
# angenommen wird ausschliesslich eine GEMESSENE Kombination, die keine neue
# Fahrt anfaengt (Regel 3: eine Fahrt mehr kostet ihn einen ganzen Frachter).
# VERTEILUNG (Entscheid 11.12.2026): reihum - je Runde bekommt jedes Ende
# EINE Kopie mehr, das Ende mit dem meisten Gewinn je m3 zuerst. Enden ohne
# Gewinn oder ohne Verkaufspreis wachsen nicht, ebenso Enden, von denen mehr
# kein Frachtvolumen bringt (der Bestand deckt es - sie fuellen nichts).
# ---------------------------------------------------------------------------
# ---- (emm1400) SHOPPING LIST: WOFUER WIRD EINGEKAUFT? ----------------------
# Nutzer 13.12.2026: "wir fuegen ein Dropdown ein wo Automatisch alle
# Einkaufslisten aller aktiven gespeichert und eingefrorenen Bauplaene liegen.
# Da kann man einzeln die Bauplaene durchklicken ... oder man waehlt sie alle
# an oder man waehlt soviele zusammen wie man zusammen haben will und die
# Liste legt alle materialien zusammen"; die Liste ohne Plan heisst "Standard
# trading list". "Die Plaene muessen eingefroren sein, weil ansonsten koennte
# sich der bedarf der Materialien veraendern".
SH_TRADING = "trading"
# So lange gilt Gekauftes/Bestelltes als "unterwegs", bevor ESI es zeigen
# MUSS (Hangar und Wallet werden bis zu einer Stunde gecacht) - derselbe
# Wert wie INV_KOPIE_VERZUG_S.
SH_VERZUG_S = 75 * 60
# (emm1833) FASSUNG DER MENGENRECHNUNG in `einkauf_stand`. Die Shopping list
# zeigt, was der Plan zuletzt abgelegt hat, und rechnet nicht selbst. GEMESSEN
# 29.12.2026: nach emm1831 standen dort weiter 47'585 Fernite Alloy (1,6 Mrd
# ISK), abgelegt VOR der Reparatur. HOCHZAEHLEN, wenn sich die Rechnung der
# Fehlmengen aendert: aeltere Listen erscheinen dann erst nach dem naechsten
# Oeffnen des Plans wieder ("Open ... once").
SH_STAND_FASSUNG = 5
# (emm1884) So weit zurueck merkt sich ein Plan das Material seiner eigenen
# Invention-Jobs - EVEs Hangar-Liste ist hoechstens rund eine Stunde alt.
INV_JUNG_S = 24 * 3600
# (emm1409) Die Zeiten, mit denen die Plan-Einkaufsliste rechnet:
SH_WALLET_S = 3600          # so alt darf die Wallet-Antwort von ESI sein
SH_KLICK_S = 600            # zwischen dem Klick hier und dem Kauf im Spiel
SH_VOR_S = 300              # Toleranz fuer Uhr und Reihenfolge
SH_MARKE_MAX_S = 3 * 3600   # so lange lebt eine Marke ohne Wallet-Abruf
SH_AN_MAX_S = 24 * 3600     # so lange wird eine Ankunft hoechstens gemerkt
SH_UHR_S = 120              # Spielraum zwischen ESI-Zeit und Rechner-Uhr
SH_UNTERWEGS_S = 2 * 86400  # ab dann fragt die Liste: unterwegs verloren?
SH_ERSATZ_S = 2 * 3600      # so lange wartet ein Klick auf die neu eingestellte Order
SH_BINDEN_S = 20 * 60       # so kurz nach dem Klick muss die Order aufgegeben sein


def plan_multi_hub(p):
    """Ist Multi-Hub an diesem gespeicherten Plan an? Plaene von vor dem
    Schalter gelten als AN, wenn sie einen Kauf-Hub gesetzt hatten - deren
    Wahl war die Aktivierung. EINE Stelle (emm1645)."""
    return bool((p or {}).get("multi_hub_an", bool((p or {}).get("buy_hub_a"))))


def sh_listen_eintraege(settings, offen=None):
    """Die Eintraege der Auswahl "Shopping for" ->
    [{"key", "label", "waehlbar", "grund"}]. Erster Eintrag ist die
    Standard trading list (key `SH_TRADING`, label None - die Anzeige
    uebersetzt). Dann die EINGEFRORENEN, nicht abgeschlossenen Plaene
    (`lagerorte.plaene_fuer_lagerorte`: ohne Buendel-Mitglieder, ohne
    Archiv), dann die aktiven NICHT eingefrorenen - sichtbar, aber nicht
    waehlbar (grund "nicht_eingefroren"), damit sie niemand sucht. Rein.

    (emm1645, Nutzer 25.12.2026: "Ja, sperren") EIN PLAN MIT MULTI-HUB ist
    ebenso sichtbar, aber gesperrt (grund "multi_hub"): die Shopping list
    kennt nur EINEN Hub und wuerde alles dort einkaufen. `offen` =
    (Plan-id, Multi-Hub an?) des gerade offenen Plans - dort gilt der Haken
    im Fenster, nicht der zuletzt gespeicherte Stand (ein eingefrorener
    Plan speichert ihn nicht)."""
    from .. import lagerorte

    def _mehrere(p):
        if offen is not None and str(p.get("id")) == str(offen[0]):
            return bool(offen[1])
        return plan_multi_hub(p)
    aus = [{"key": SH_TRADING, "label": None, "waehlbar": True, "grund": ""}]
    frozen = lagerorte.plaene_fuer_lagerorte(settings)
    drin, mehrere = set(), []
    for p in frozen:
        drin.add(str(p.get("id")))
        e = {"key": str(p.get("id")),
             "label": str(p.get("label") or p.get("item_name") or p.get("id")),
             "waehlbar": True, "grund": ""}
        if _mehrere(p):
            mehrere.append(dict(e, waehlbar=False, grund="multi_hub"))
        else:
            aus.append(e)
    aus += mehrere
    try:
        mitglieder = {str(x) for x in MainWindowHelpers.buendel_mitglieder(settings)}
    except Exception:
        mitglieder = set()
    for p in ((settings or {}).get("bau_saved_plans") or []):
        if not isinstance(p, dict) or p.get("done_manual"):
            continue
        k = str(p.get("id"))
        if k in drin or k in mitglieder:
            continue
        aus.append({"key": k,
                    "label": str(p.get("label") or p.get("item_name") or p.get("id")),
                    "waehlbar": False,
                    "grund": ("multi_hub" if _mehrere(p)
                              else "nicht_eingefroren")})
    return aus


def sell_listen_eintraege(settings, gemerkt=(), am_hub=None, klicks=()):
    """Die Eintraege der Auswahl "Selling for" der Sell list (emm1475) ->
    [{"key", "label", "waehlbar", "grund", "archiv"}], gebaut wie
    `sh_listen_eintraege`.

    Nutzer 17.12.2026: "In der Sell List will ich auch ein Bauplan Dropdown
    ... Soll gleich funktionieren wie die Buy List fuer Bauplaene einfach
    fuer das verkaufen der gebauten Items".
    ANDERS ALS BEIM EINKAUF stehen auch ERLEDIGTE Plaene da - verkauft wird
    ja, was fertig gebaut ist. Waehlbar ist, was feste Baukosten hat
    (eingefroren). ARCHIVIERTE Plaene (`gemerkt` = die gemerkten Bau-
    Durchgaenge, `store.bau_durchgang_alle`) nur, solange eines ihrer
    Endprodukte am gewaehlten Hub liegt (`am_hub` {type_id: Stueck}; None =
    nicht bekannt, dann keine) - sonst waechst die Liste mit jedem Plan, den
    es je gab.
    (emm1826, Nutzer 28.12.2026: "bei der standard trading list sollten
    gebaute ITems nicht auftauchen oder? dafuer gibts ja das dropdown oben")
    `klicks` = `store.bau_kostenbasis_alle()`: auch ein NICHT eingefrorener
    Plan ist waehlbar, sobald seine Endprodukte in die Sell list geschickt
    wurden - ihre Baukosten stehen dann fest. Vorher landeten genau die in
    der Standard trading list, weil sie sonst nirgends standen. Rein."""
    aus = [{"key": SH_TRADING, "label": None, "waehlbar": True, "grund": "",
            "archiv": False}]
    plaene = [p for p in ((settings or {}).get("bau_saved_plans") or [])
              if isinstance(p, dict)]
    try:
        mitglieder = {str(x) for x in MainWindowHelpers.buendel_mitglieder(settings)}
    except Exception:
        mitglieder = set()
    offen, fertig, grau = [], [], []
    alle1826 = {str(k.get("plan_id")) for k in (klicks or ())}
    drin1826 = {str(k.get("plan_id")) for k in (klicks or ())
                if k.get("in_liste")}
    for p in plaene:
        k = str(p.get("id"))
        if k in mitglieder:
            continue
        e = {"key": k, "waehlbar": True, "grund": "", "archiv": False,
             "label": str(p.get("label") or p.get("item_name") or p.get("id"))}
        _fertig1826 = bool(p.get("done_manual"))
        if ((p.get("frozen") or {}).get("plan_snapshot")
                or k in (alle1826 if _fertig1826 else drin1826)):
            (fertig if _fertig1826 else offen).append(e)
        elif not p.get("done_manual"):
            grau.append(dict(e, waehlbar=False, grund="nicht_eingefroren"))
    bekannt = {str(p.get("id")) for p in plaene}
    archiv = {}
    for g in list(gemerkt or ()) + list(klicks or ()):
        try:
            k, tid, ts = str(g["plan_id"]), int(g["type_id"]), float(g.get("ts") or 0)
        except (KeyError, TypeError, ValueError):
            continue
        if k in bekannt:
            continue
        d = archiv.setdefault(k, [0.0, str(g.get("plan_name") or k), False])
        d[0] = max(d[0], ts)
        d[2] = d[2] or int((am_hub or {}).get(tid, 0) or 0) > 0
    alt = [{"key": k, "label": d[1], "waehlbar": True, "grund": "", "archiv": True}
           for k, d in sorted(archiv.items(), key=lambda x: -x[1][0]) if d[2]]
    return aus + offen + fertig + alt + grau


def einkauf_bau_teilen(preis, gebaut=False, gekauft=False, mix=None,
                       mix_preis=0.0, bau=0.0):
    """(Einkaufspreis, Baukosten) je Stueck einer Zeile - None, was es nicht
    gibt (emm1474).

    Nutzer 17.12.2026 (Portfolio, gebaute Items): "Da steht buy aber
    eigentlich ist es kein einkaufspreis sondern Buildprice, fuege eine neue
    Column hinzu und nenne Build".
    `preis` = womit die Zeile rechnet. Gebaut: alles Baukosten; gekauft:
    alles Einkauf. GEMISCHT (`mix` = (gekaufte, gebaute Stueck)) traegt
    `mix_preis` den Schnitt nach Menge (`market.mit_fremdem_einkauf`,
    emm1330) und `bau` die Baukosten - der Einkauf ist der Rest davon:
    (Schnitt x alle - gebaut x Baukosten) / gekauft. Keine neue Bewertung:
    Marge und Gewinn rechnen weiter mit `preis`. Rein."""
    def _f(x):
        try:
            return float(x or 0.0)
        except (TypeError, ValueError):
            return 0.0
    preis = _f(preis)
    if preis <= 0:
        return None, None
    if gebaut:
        return None, preis
    if gekauft or not mix:
        return preis, None
    try:
        n, m = int(mix[0]), int(mix[1])
    except (TypeError, ValueError, IndexError):
        return preis, None
    bau = _f(bau)
    if n <= 0 or m <= 0 or bau <= 0:
        return preis, None
    ek = (_f(mix_preis) * (n + m) - m * bau) / n
    return (ek if ek > 0 else None), bau


def isk_eingabe(text):
    """Ein getippter ISK-Betrag als Zahl, 0.0 wenn er keiner ist (emm1670).

    Alles, was man fuer 8,5 Mrd schreibt: "8500000000", "8'500'000'000",
    "8.500.000.000", "8,500,000,000", "8.5b", "8,5 mrd", "8500m".
    Punkt oder Komma vor GENAU drei Ziffern trennt Tausender - "8.500" sind
    8500 ISK, nicht 8,5 (ISK hat hoechstens zwei Nachkommastellen); mit
    Kuerzel dahinter ist es ein Komma ("1.250b" = 1,25 Mrd). Rein."""
    import re
    s = re.sub(r"['\u2019\s]", "", str(text or "")).lower()
    if s.endswith("isk"):
        s = s[:-3]
    mal = 1.0
    for _k, _m in (("mrd", 1e9), ("mio", 1e6), ("k", 1e3), ("m", 1e6),
                   ("b", 1e9)):
        if s.endswith(_k):
            s, mal = s[:-len(_k)], _m
            break
    if mal == 1.0 or s.count(".") + s.count(",") > 1:
        for _t, _d in ((".", ","), (",", ".")):
            if re.fullmatch(r"\d{1,3}(%s\d{3})+(%s\d{1,2})?" % (
                    re.escape(_t), re.escape(_d)), s):
                s = s.replace(_t, "")
                break
    s = s.replace(",", ".")
    if not re.fullmatch(r"\d+(\.\d*)?|\.\d+", s):
        return 0.0
    return float(s) * mal


def ord_wahl_passt(wahl, plaene):
    """Gehoert eine Order mit den Bauplan-Schluesseln `plaene` (leer = eine
    Handels-Order) zur Auswahl "Orders for" von Order update? (emm1476)
    `wahl` = {"all": bool, "trading": bool, "plaene": [Schluessel]}; nichts
    gewaehlt = nur Handels-Orders, der Standard (Nutzer 17.12.2026: "Order
    updates soll auch only trade Orders im dropdown moeglich sein und dies
    soll standard ausgewaehlt sein"). Rein."""
    wahl = wahl if isinstance(wahl, dict) else {}
    if wahl.get("all"):
        return True
    gewaehlt = {str(x) for x in (wahl.get("plaene") or [])}
    if not plaene:
        return bool(wahl.get("trading", True)) or not gewaehlt
    return any(str(x) in gewaehlt for x in plaene)


def sh_listen_wahl(settings, eintraege, schluessel="sh_listen"):
    """Die gemerkte Auswahl, bereinigt -> (trading: bool, [Plan-keys]).
    Ein Plan, der inzwischen abgeschlossen, aufgetaut oder geloescht ist,
    faellt heraus; ist dann nichts mehr gewaehlt, gilt die Standard trading
    list (eine leere Auswahl gibt es nicht). Rein."""
    roh = (settings or {}).get(schluessel)
    roh = roh if isinstance(roh, dict) else {}
    erlaubt = [e["key"] for e in (eintraege or [])
               if e.get("waehlbar") and e.get("key") != SH_TRADING]
    gewollt = {str(k) for k in (roh.get("plaene") or [])}
    plaene = [k for k in erlaubt if k in gewollt]
    trading = bool(roh.get("trading", True)) or not plaene
    return trading, plaene


def sh_plan_stand_bauen(posten, rows, baut, puffer_fn, ohne=None,
                        gezaehlt=None, bedarf=None):
    """WAS DER OFFENE BAUPLAN ALS EINKAUF AUSWEIST (emm1406/emm1409) ->
    {str(type_id): [Name, fehlt, frei]}.

    Nutzer 13.12.2026: "ich will nicht dass die Liste mit Stocklocations
    rechnet sie soll genau das zeigen was der Bauplan hat eingestellt und
    macht".
    `posten` = `_einkauf_jetzt()["posten"]` - GENAU die Zeilen, die das
    Einkaufsfenster des Plans kopiert (Restbedarf der offenen Runs,
    Invention ueber `inv_kaufmenge`); `ohne` = was `_cart_conflict_filter`
    dort noch herausnimmt (Schalter "Buy datacores/decryptors", erledigte
    Invention). GEMESSEN (emm1409): die erste Fassung nahm `missing` der
    Materialzeilen - beim eingefrorenen Plan die Kaufmenge vom EINFRIERTAG.
    `fehlt` traegt den Puffer (`puffer_fn`).
    `frei` = was der Plan von einem gedeckten Material UEBER seinen Bedarf
    hinaus zaehlt (so viel darf verkauft werden, ohne dass etwas fehlt):
    `gezaehlt` {tid: Stueck} ist der Bestand, den der Plan wirklich zaehlt,
    `bedarf` {tid: Stueck} der Bedarf der offenen Runs; fehlt eines, gilt
    der volle Bedarf der Zeile bzw. frei = 0 (knapp gerechnet, Regel 3).
    Was der Plan selbst baut und was keinen aufgeloesten Namen hat, bleibt
    draussen. Rein."""
    def _menge(x):
        _m = set()
        for _o in (x or ()):
            try:
                _m.add(int(_o))
            except (TypeError, ValueError):
                continue
        return _m
    _ohne, _baut = _menge(ohne), _menge(baut)
    aus = {}
    for _t, _n, _q in (posten or ()):
        try:
            tid, q = int(_t), int(_q or 0)
        except (TypeError, ValueError):
            continue
        name = str(_n or "")
        if tid in _ohne or q <= 0 or not name or name.startswith("#"):
            continue
        aus[str(tid)] = [name, int(puffer_fn(q)), 0]
    for r in (rows or ()):
        try:
            tid = int(r.get("tid"))
        except (TypeError, ValueError, AttributeError):
            continue
        name = str(r.get("name") or "")
        if (str(tid) in aus or tid in _baut or tid in _ohne
                or not name or name.startswith("#")):
            continue
        frei = 0
        if gezaehlt is not None:
            try:
                _soll = (bedarf or {}).get(tid)
                if _soll is None:
                    _soll = r.get("total")
                frei = max(0, int(gezaehlt.get(tid, 0) or 0) - int(_soll or 0))
            except (TypeError, ValueError):
                frei = 0
        aus[str(tid)] = [name, 0, frei]
    return aus


def _sh_iso_ts(iso):
    """ISO-Zeit -> Sekunden (UTC) oder None."""
    import datetime as _dt
    try:
        d = _dt.datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
        if d.tzinfo is None:
            d = d.replace(tzinfo=_dt.timezone.utc)
        return d.timestamp()
    except (TypeError, ValueError):
        return None


def sh_fehlt_eff(stand, tid):
    """Was EINEM Plan von einem Material fehlt: die Menge seiner abgelegten
    Liste plus, was seither VERKAUFT wurde und ueber seinen freien Bestand
    hinausgeht (Nutzer: "und wenn ich von gekauftem material aus versehen
    wieder etwas verkaufe?"). Gezaehlt werden alle gemerkten Verkaeufe -
    `sh_stand_uebernehmen` vergisst sie, sobald ein Stand sie sicher
    enthaelt. Rein."""
    try:
        z = ((stand or {}).get("zeilen") or {}).get(str(tid))
        fehlt, frei = int(z[1] or 0), int(z[2] or 0)
    except (TypeError, ValueError, IndexError):
        return 0
    verkauft = 0
    for v in ((stand or {}).get("verkauf") or []):
        try:
            if int(v[0]) == int(tid):
                verkauft += int(v[1] or 0)
        except (TypeError, ValueError, IndexError):
            continue
    return fehlt + max(0, verkauft - frei)


def _sh_konto(stand, k, anlegen=False):
    """Das Konto eines Materials in einem Stand: {"u": Stueck, "uc": Stueck,
    "an": [[Zeit, Stueck], ...]} - oder None."""
    if not isinstance(stand, dict):
        return None
    if not isinstance(stand.get("konto"), dict):
        if not anlegen:
            return None
        stand["konto"] = {}
    kt = stand["konto"].get(str(k))
    if not isinstance(kt, dict):
        if not anlegen:
            return None
        kt = stand["konto"][str(k)] = {"u": 0, "uc": 0, "an": []}
    kt.setdefault("u", 0)
    kt.setdefault("uc", 0)
    if not isinstance(kt.get("an"), list):
        kt["an"] = []
    return kt


def _sh_zaehlt_ort(stand, ort):
    """Zaehlt der Plan Ware an diesem Ort? True / False - oder None, wenn
    der Stand seine Orte nicht kennt."""
    orte = (stand or {}).get("orte")
    if orte == "all":
        return True
    if not isinstance(orte, list):
        return None
    try:
        return int(ort) in {int(_o) for _o in orte}
    except (TypeError, ValueError):
        return None


def _sh_verdeckt(marken, pid, tid, kt):
    """Was fuer EINEN Plan geklickt wurde und weder die Wallet zeigt noch
    der Plan als Ankunft zaehlt (`kt` = sein Konto fuer das Material)."""
    kl = [_c for _c in _sh_klicks(marken, tid) if _sh_klick_menge(_c, pid) > 0]
    if not kl:
        return 0
    mf = sum(_sh_klick_menge(_c, pid) for _c in kl)
    try:
        mts = min(float(_c.get("ts") or 0) for _c in kl)
        gesehen = sum(int(_a[1]) for _a in (kt or {}).get("an") or []
                      if float(_a[0]) >= mts - SH_VOR_S)
    except (TypeError, ValueError, IndexError):
        gesehen = 0
    return max(0, mf - gesehen)


def _sh_bestand_bis(stand, verzug_s=SH_VERZUG_S):
    """Bis zu welchem Zeitpunkt der Hangar-Bestand eines Standes die Welt
    sicher enthaelt -> (Zeit, genau). `genau`: der Stand kennt das Alter
    seiner ESI-Daten ("bts", `sh_stand_uebernehmen`); sonst gilt die
    Rechenzeit minus `verzug_s` (so alt darf die ESI-Antwort sein)."""
    try:
        if (stand or {}).get("bts"):
            return float(stand["bts"]), True
        return float((stand or {}).get("ts") or 0) - float(verzug_s), False
    except (TypeError, ValueError):
        return 0.0, False


def sh_stand_gilt(stand):
    """Ist das eine Einkaufsliste, die mit der HEUTIGEN Rechnung entstand
    (emm1833)? Rein."""
    try:
        return (isinstance(stand, dict)
                and isinstance(stand.get("zeilen"), dict)
                and int(stand.get("fassung") or 1) >= SH_STAND_FASSUNG)
    except (TypeError, ValueError):
        return False


SH_LUECKE_S = 70 * 60          # EVEs Bestand gilt eine Stunde
SH_ALT_S = 60 * 60
SH_FRISCH_S = 9 * 60           # ab dann rechnet die Shopping list selbst neu


def sh_faellig(plaene, wahl, offen, jetzt):
    """[Plan-id]: gewaehlte Bauplaene, deren Einkaufsliste fehlt oder aelter
    als `SH_FRISCH_S` ist (emm1869). `plaene` = die eingefrorenen Plaene;
    der `offen`e Plan fuehrt seine Liste selbst. Rein."""
    aus, wahl = [], {str(k) for k in wahl or ()}
    for p in plaene or ():
        pid = str(p.get("id"))
        if pid not in wahl or pid == str(offen):
            continue
        st = p.get("einkauf_stand")
        try:
            alt = float(jetzt) - float((st or {}).get("ts") or 0)
        except (TypeError, ValueError):
            alt = SH_FRISCH_S
        if not sh_stand_gilt(st) or alt >= SH_FRISCH_S:
            aus.append(p.get("id"))
    return aus


def sh_veraltet(ts, jetzt):
    """Ist die abgelegte Einkaufsliste sicher ueberholt (emm1867)? EVE
    erneuert den Bestand stuendlich - eine aeltere Liste kennt Gekauftes,
    Verbautes und neue Jobs nicht. Rein."""
    try:
        return float(ts or 0) > 0 and float(jetzt) - float(ts) >= SH_ALT_S
    except (TypeError, ValueError):
        return False


def sh_stand_behalten(stand, luecke, jetzt):
    """Bleibt die alte Einkaufsliste stehen, weil dem Bestand gerade jemand
    FEHLT (emm1864)?

    Bei 28 Charakteren genuegt EINE gescheiterte Antwort, und alles, was bei
    diesem Charakter liegt, stand wieder auf der Shopping list - ohne ein
    Wort dort. Behalten wird hoechstens `SH_LUECKE_S`, und nur, wenn wirklich
    jemand NEU fehlt: wer schon im alten Stand fehlte (Charakter abgemeldet),
    haelt die Liste nicht fuer immer fest. Rein."""
    if not luecke or not sh_stand_gilt(stand):
        return False
    try:
        alter = float(jetzt) - float(stand.get("ts") or 0)
    except (TypeError, ValueError):
        return False
    return (0 <= alter < SH_LUECKE_S
            and bool(set(luecke) - set(stand.get("absent") or ())))


def plan_material_offen(plaene, ueberall=False):
    """{type_id: [Plan-Name, ...]}: was eingefrorene, offene Bauplaene noch
    brauchen (emm1862). Per Kauf-Order gekauftes Bau-Material liegt zuerst im
    Hangar des Haendlers - steigt der Preis, stand es als "SELL" in der Sell
    list. Die Menge kommt aus der Einkaufsliste, die der Plan ablegt; zaehlt
    sein Bestand `ueberall`, gilt auch, was er reserviert hat (dann fehlt es
    nicht mehr, gehoert aber trotzdem ihm). Rein."""
    aus = {}
    for p in plaene or ():
        if not (p or {}).get("frozen") or p.get("done_manual"):
            continue
        tids = set()
        st = p.get("einkauf_stand")
        if sh_stand_gilt(st):
            tids |= {int(t) for t, z in st["zeilen"].items()
                     if len(z) > 1 and (z[1] or 0) > 0}
        if ueberall and p.get("reserve", True):
            tids |= {int(t) for t, q in (
                MainWindowHelpers.plan_anspruch_mitlaufend(p) or {}).items()
                if q > 0}
        for t in tids:
            aus.setdefault(t, []).append(
                str(p.get("label") or p.get("item_name") or "?"))
    return aus


def sh_stand_uebernehmen(alt, neu_zeilen, jetzt, verzug_s=SH_VERZUG_S, orte=None,
                         bestand_ts=None):
    """DER PLAN HAT NEU GERECHNET (emm1407/emm1409): sein neuer Stand, mit
    dem fortgeschriebenen KONTO je Material.

    NUTZER 13.12.2026: "kaufen tut man aber in Jita, wenn im Bauplan gewaehlt
    ist only build structures, wird das Material gefunden wenn es in Jita
    liegt? nicht oder?" - der Plan zaehlt es dann NICHT und meldet es weiter
    als fehlend; es darf trotzdem nicht wieder zum Kauf stehen.

    KONTO {str(tid): {"u": Stueck, "uc": Stueck, "an": [[Zeit, Stueck], ...]}}:
      "u"  = gebuchte Kaeufe, die der Plan noch NICHT zaehlt, weil sie an
             einem Ort liegen, an dem er nichts zaehlt (unterwegs),
      "uc" = gebuchte Kaeufe an einem Ort, an dem er zaehlt, die sein
             Hangar-Abruf aber noch nicht zeigen kann (hoechstens 1 Stunde),
      "an" = Ankuenfte, die der Plan schon zaehlt, zu denen aber noch kein
             Kauf gebucht ist (die Wallet kommt bis zu einer Stunde spaeter
             als der Hangar).
    Eine ANKUNFT ist der RUECKGANG der Fehlmenge gegenueber dem alten Stand
    (nicht der Zuwachs des Bestands: ein gestarteter Job nimmt Material UND
    Bedarf weg, die Fehlmenge bleibt). Sie tilgt zuerst "u"; der Rest wird
    als "an" gemerkt und von `sh_konto_buchen` mit einem spaeter gebuchten
    Kauf verrechnet. GEMESSEN in der Simulation (emm1409): ohne "an" wurde
    ein Kauf, den der Plan schon gezaehlt hatte, beim spaeteren Buchen noch
    einmal gutgeschrieben - die Liste zeigte zu wenig.
    VERKAEUFE bleiben gemerkt, bis dieser Stand sie sicher enthaelt (aelter
    als `verzug_s`).
    `bestand_ts` = von wann die Hangar-Daten sind, mit denen der Plan
    gerechnet hat (ESI Last-Modified): was davor geschah, steckt in seiner
    Fehlmenge, was danach geschah, nicht - ohne diese Angabe gilt
    `verzug_s`.
    `orte` = wo der Plan Bestand zaehlt: "all" oder eine Liste von
    Stations-/Struktur-ids (Bestandsbereich des Plans); damit weiss
    `sh_konto_buchen`, ob ein Kauf sofort zaehlt oder erst nach dem
    Transport. Rein. -> neuer Stand."""
    alt = alt if isinstance(alt, dict) else {}
    alt_z = alt.get("zeilen") if isinstance(alt.get("zeilen"), dict) else {}
    konto = {}
    _alt_k = alt.get("konto") if isinstance(alt.get("konto"), dict) else None
    if _alt_k is None and isinstance(alt.get("unterwegs"), dict):
        # Fassung emm1407 (nie veroeffentlicht): nur "unterwegs".
        _alt_k = {_k: {"u": _v} for _k, _v in alt["unterwegs"].items()}
    for _k, _v in (_alt_k or {}).items():
        try:
            u = max(0, int((_v or {}).get("u") or 0))
            uc = max(0, int((_v or {}).get("uc") or 0))
            uct = float((_v or {}).get("uct") or 0)
            an = [[float(_a[0]), int(_a[1])] for _a in ((_v or {}).get("an") or [])
                  if int(_a[1]) > 0 and float(jetzt) - float(_a[0]) < SH_AN_MAX_S]
        except (TypeError, ValueError, IndexError, AttributeError):
            continue
        konto[str(_k)] = {"u": u, "uc": uc, "uct": uct, "an": an}
        try:
            # (emm1410) seit wann etwas unterwegs ist - bleibt, solange es
            # unterwegs ist.
            if u > 0 and (_v or {}).get("ut"):
                konto[str(_k)]["ut"] = float(_v["ut"])
        except (TypeError, ValueError):
            pass
    neu = {"ts": float(jetzt), "fassung": SH_STAND_FASSUNG,     # emm1833
           "zeilen": {str(_k): list(_v) for _k, _v in (neu_zeilen or {}).items()},
           "konto": {}, "verkauf": []}
    try:
        if bestand_ts:
            neu["bts"] = float(bestand_ts)
    except (TypeError, ValueError):
        pass
    _bis, _genau = _sh_bestand_bis(neu, verzug_s)
    if _genau:
        _bis -= SH_UHR_S                # im Zweifel bleibt der Verkauf gemerkt
    for v in (alt.get("verkauf") or []):
        try:
            if float(v[2]) > _bis:
                neu["verkauf"].append([int(v[0]), int(v[1]), float(v[2])])
        except (TypeError, ValueError, IndexError):
            continue
    # "seit" = wann dieser Plan zum ERSTEN Mal eine Liste abgelegt hat. Was
    # davor gekauft wurde, bucht `sh_konto_buchen` ihm nicht gut: seine
    # erste Liste kennt den Hangar von damals schon, und ob aeltere Kaeufe
    # noch unterwegs waren, weiss niemand (Regel 3).
    try:
        neu["seit"] = float(alt.get("seit") or jetzt)
    except (TypeError, ValueError):
        neu["seit"] = float(jetzt)
    if orte == "all":
        neu["orte"] = "all"
    elif orte is not None:
        try:
            neu["orte"] = sorted({int(_o) for _o in orte})
        except (TypeError, ValueError):
            pass
    for _k in neu["zeilen"]:
        if str(_k) not in alt_z:
            continue                    # erstes Mal gesehen: kein Vergleich
        # VERGLICHEN WIRD, WAS DIE LISTE ALS FEHLEND FUEHRT - also MIT den
        # gemerkten Verkaeufen. GEMESSEN in der Simulation (emm1409): ein
        # Verkauf, sein Nachkauf und die Ankunft des Nachkaufs fielen in
        # EINEN Schritt des Plans; die rohe Fehlmenge ging dabei nicht
        # zurueck, "unterwegs" blieb fuer immer stehen und die Liste zeigte
        # zu wenig.
        weniger = sh_fehlt_eff(alt, _k) - sh_fehlt_eff(neu, _k)
        kt = konto.setdefault(str(_k), {"u": 0, "uc": 0, "uct": 0.0, "an": []})
        if kt["uc"] > 0 and neu.get("bts") and kt.get("uct", 0) <= neu["bts"] - SH_UHR_S:
            # Was an einem gezaehlten Ort gekauft wurde, STECKT jetzt im
            # Bestand des Plans (seine Hangar-Daten sind juenger als der
            # Kauf) - auch wenn ein Verkauf im selben Schritt den Rueckgang
            # der Fehlmenge verdeckt.
            weniger = max(0, weniger - kt["uc"])
            kt["uc"] = 0
        if weniger <= 0:
            continue
        # ERST "uc" (das wird binnen einer Stunde sichtbar), dann
        # "unterwegs", dann "an". Die umgekehrte Reihenfolge (erst
        # gegen das Geklickte) wurde gemessen und verworfen (emm1409): der
        # Rest einer geloeschten Order schluckte dann Ankuenfte, und
        # "unterwegs" blieb fuer immer stehen.
        ab = min(kt["uc"], weniger)
        kt["uc"] -= ab
        ab2 = min(kt["u"], weniger - ab)
        kt["u"] -= ab2
        ab += ab2
        if weniger - ab > 0:
            kt["an"].append([float(jetzt), weniger - ab])
    neu["konto"] = {_k: _v for _k, _v in konto.items()
                    if (_v["u"] > 0 or _v["uc"] > 0 or _v["an"])
             and str(_k) in neu["zeilen"]}
    return neu


def _sh_klicks(marken, k):
    """Die gueltigen Klicks eines Materials, aelteste zuerst. Marken sind
    {str(type_id): [Klick, ...]}; ein Klick:
    {"ts": Zeit, "art": "sofort"/"order", "plans": {Plan-id: Stueck}} -
    `plans` sagt, fuer welchen Plan beschafft wurde und wie viel davon die
    Wallet noch NICHT zeigt. Jeder Klick hat seine eigene Frist
    (`sh_marken_pflegen`): GEMESSEN in der Simulation (emm1409) verlaengerte
    ein neuer Klick sonst die Frist eines alten Rests (geloeschte Order)."""
    aus = []
    liste = (marken or {}).get(str(k))
    for c in (liste if isinstance(liste, list) else []):
        if isinstance(c, dict) and isinstance(c.get("plans"), dict):
            try:
                float(c.get("ts") or 0)
            except (TypeError, ValueError):
                continue
            aus.append(c)
    aus.sort(key=lambda _c: float(_c.get("ts") or 0))
    return aus


def _sh_klick_menge(c, pid=None):
    """Stueck eines Klicks - fuer einen Plan oder insgesamt."""
    try:
        if pid is not None:
            return max(0, int(c["plans"].get(str(pid)) or 0))
        return sum(max(0, int(_q or 0)) for _q in c["plans"].values())
    except (TypeError, ValueError, AttributeError):
        return 0


def _sh_order(o, tid):
    """Eine Kauf-Order dieses Materials als (Nummer, Zustand, Gesamtmenge,
    Rest, Preis, Ausstellung) - oder None."""
    try:
        if int(o.get("type_id") or 0) != int(tid):
            return None
        oid = int(o.get("order_id") or 0)
        if not oid:
            return None
        return (oid, str(o.get("state") or "open"), int(o.get("volume_total") or 0),
                int(o.get("volume_remain") or 0), float(o.get("price") or 0.0),
                _sh_iso_ts(o.get("issued")))
    except (TypeError, ValueError, AttributeError):
        return None


def _sh_klick_kuerzen(c, menge):
    """Einen Klick um `menge` kuerzen, beim letzten Plan zuerst.
    -> {Plan-id: gekuerzte Stueck}."""
    weg = {}
    for _p in reversed(list(c["plans"].keys())):
        if menge <= 0:
            break
        a = min(menge, _sh_klick_menge(c, _p))
        if a > 0:
            c["plans"][_p] = _sh_klick_menge(c, _p) - a
            weg[_p] = a
            menge -= a
    return weg


def _sh_klicks_binden(klicks, tid, kauf_orders):
    """EINE KAUF-ORDER GEHOERT ZU EINEM KLICK, SOBALD SIE IM SPIEL
    AUFTAUCHT (emm1411, Nutzer 13.12.2026: "MoMa muss ab jetzt immer wissen
    welche Items in Order update zu einem Bauplan gehoeren" - "aber nur wenn
    die order dann tatsaechlich auch ingame landet, erkennbar anhand von
    material name und anzahl").

    Gebunden wird an die ORDER-NUMMER ("oid"), und erkannt wird die neue
    Order an ihrer Nummer, NICHT am Datum: EVE setzt `issued` bei jeder
    Preisaenderung neu - eine alte Handels-Order, die kurz nach dem Klick
    hochgezogen wird, saehe sonst aus wie die neue (der Klick merkt sich die
    hoechste Nummer, die es vor ihm gab: "oid_vor"). Dazu muss das Material
    stimmen UND die Stueckzahl oder der kopierte Preis; passt beides nicht,
    bleibt die Order ungebunden (`sh_order_vorschlaege` bietet sie an).
    Wurde weniger bestellt als geklickt, gilt die Menge der Order.
    ERSATZ: hat `_sh_klicks_storno` eine geloeschte Order freigegeben, uebernimmt
    eine neuere Order mit GENAU der Restmenge ihren Platz (loeschen und neu
    einstellen). Schreibt die Klicks fort. -> Anzahl gebundener Orders."""
    gebunden = set()
    for c in klicks:
        try:
            if c.get("oid"):
                gebunden.add(int(c["oid"]))
        except (TypeError, ValueError):
            continue
    neue = sorted(_o for _o in (_sh_order(_x, tid) for _x in (kauf_orders or []))
                  if _o and _o[1] == "open" and _o[0] not in gebunden)
    n = 0
    for c in klicks:
        if c.get("art") != "order" or c.get("oid"):
            continue
        ers = c.get("ersatz") if isinstance(c.get("ersatz"), dict) else None
        for (oid, _zu, total, rest, preis, _ot) in neue:
            if oid in gebunden:
                continue
            try:
                if ers:
                    if oid <= int(ers.get("nach") or 0):
                        continue
                    _ep = {str(_p): int(_q) for _p, _q in (ers.get("plans") or {}).items()
                           if int(_q or 0) > 0}
                    if not _ep or total != sum(_ep.values()):
                        continue
                    for _p, _q in _ep.items():
                        c["plans"][_p] = _sh_klick_menge(c, _p) + _q
                    c.pop("ersatz", None)
                    c.pop("zu", None)
                    # was von der ALTEN Order gefuellt, aber noch nicht in
                    # der Wallet war, bleibt als Grundstock stehen
                    c["gef_basis"] = max(0, int(c.get("gef") or 0)
                                         - int(c.get("geb") or 0))
                    c["gef"], c["geb"] = c["gef_basis"], 0
                else:
                    if oid <= int(c.get("oid_vor") or 0):
                        continue        # die gab es schon vor dem Klick
                    if _ot is not None and not (
                            float(c.get("ts") or 0) - SH_VOR_S <= _ot
                            <= float(c.get("ts") or 0) + SH_BINDEN_S):
                        # nicht kurz nach dem Klick aufgegeben: nur noch als
                        # Vorschlag (GEMESSEN in der Simulation, emm1411: eine
                        # spaetere Handels-Order mit zufaellig derselben
                        # Stueckzahl hing sonst am Plan).
                        continue
                    menge = int(c.get("menge") or _sh_klick_menge(c))
                    passt = total == menge or (
                        c.get("preis") and abs(preis - float(c["preis"])) < 0.011)
                    if not passt:
                        continue
                    if menge > total:
                        _sh_klick_kuerzen(c, menge - total)
                        c["menge"] = total
            except (TypeError, ValueError):
                continue
            c["oid"] = oid
            gebunden.add(oid)
            n += 1
            break
    return n


def _sh_klicks_storno(klicks, tid, kauf_orders, jetzt):
    """GELOESCHTE / ABGELAUFENE KAUF-ORDERS GEBEN IHRE MENGE FREI (emm1410,
    Nutzer 13.12.2026: "aber die 70 min koennen wir beschleunigen wenn moma
    auf die order schaut"). Die Order-Historie nennt den Zustand
    ("cancelled", "expired") und was UNGEFUELLT blieb (`volume_remain`) -
    das wurde nie gekauft und geht vom Klick ab, sobald die Historie es
    zeigt (vorher: erst rund eine Stunde nachdem die Order verschwand). Je
    Order EINMAL (gemerkt unter "ab"). Was gefuellt wurde, bleibt im Klick,
    bis die Wallet es zeigt. Der Klick ist danach wieder frei und merkt sich
    das Freigegebene als "ersatz" (emm1411): stellt der Nutzer genau diese
    Menge neu ein, gehoert die neue Order wieder zu ihm (`_sh_klicks_binden`).
    Schreibt die Klicks fort. -> freigegebene Stueck."""
    je_oid = {}
    for _x in (kauf_orders or []):
        _o = _sh_order(_x, tid)
        if _o and _o[1] in ("cancelled", "expired") and _o[3] > 0:
            je_oid[_o[0]] = _o
    frei = 0
    for c in klicks:
        try:
            oid = int(c.get("oid") or 0)
        except (TypeError, ValueError):
            continue
        if not oid or oid not in je_oid:
            continue
        schon = c.get("ab") if isinstance(c.get("ab"), list) else []
        if oid in schon:
            continue
        c["ab"] = list(schon) + [oid]
        weg = _sh_klick_kuerzen(c, je_oid[oid][3])
        c.pop("oid", None)
        if weg:
            c["ersatz"] = {"plans": weg, "nach": oid, "ts": float(jetzt)}
            frei += sum(weg.values())
    return frei


def _sh_klicks_offen(klicks, tid, kauf_orders):
    """Je Klick: was in SEINER Kauf-Order (gebunden ueber die Nummer) noch
    offen ist. -> Liste, parallel zu `klicks`."""
    rest = {}
    for _x in (kauf_orders or []):
        _o = _sh_order(_x, tid)
        if _o and _o[1] == "open" and _o[3] > 0:
            rest[_o[0]] = _o[3]
    aus = []
    for c in klicks:
        try:
            aus.append(int(rest.get(int(c.get("oid") or 0), 0)))
        except (TypeError, ValueError):
            aus.append(0)
    return aus


def _sh_an_tilgen(stand, k, menge, zeit):
    """Von den gemerkten Ankuenften eines Plans abziehen, was zu einem Kauf
    um `zeit` gehoeren kann (gesehen NACH dem Kauf). -> getilgte Stueck."""
    kt = _sh_konto(stand, k)
    if not kt or menge <= 0:
        return 0
    weg = 0
    for _a in kt["an"]:
        if weg >= menge:
            break
        try:
            if zeit is not None and float(_a[0]) < float(zeit) - SH_VOR_S:
                continue                # vor dem Kauf angekommen: anderes
            ab = min(menge - weg, int(_a[1]))
        except (TypeError, ValueError, IndexError):
            continue
        _a[1] = int(_a[1]) - ab
        weg += ab
    kt["an"] = [_a for _a in kt["an"] if int(_a[1]) > 0]
    return weg


def _sh_u_buchen(stand, tid, menge, feld="u", zeit=None):
    """Einen Kauf als "unterwegs" (`feld` "u") bzw. als "gekauft, wo der
    Plan zaehlt, aber noch nicht sichtbar" ("uc") gutschreiben - hoechstens
    so viel, wie dem Plan noch fehlt. -> gebuchte Stueck."""
    if menge <= 0:
        return 0
    kt = _sh_konto(stand, tid, anlegen=True)
    platz = (sh_fehlt_eff(stand, tid) - int(kt.get("u") or 0)
             - int(kt.get("uc") or 0))
    if platz <= 0:
        return 0
    ab = min(menge, platz)
    if feld == "u" and zeit is not None and not (
            int(kt.get("u") or 0) > 0 and kt.get("ut")):
        # (emm1410) der AELTESTE Kauf, der noch unterwegs ist: daran misst
        # die Liste, ob sie nachfragen soll ("unterwegs verloren?").
        try:
            kt["ut"] = float(zeit)
        except (TypeError, ValueError):
            pass
    kt[feld] = int(kt.get(feld) or 0) + ab
    if feld == "uc" and zeit is not None:
        try:
            kt["uct"] = max(float(kt.get("uct") or 0), float(zeit))
        except (TypeError, ValueError):
            pass
    return ab


def sh_konto_buchen(staende, tx_neu, marken=None, wallet_ts=None,
                    verzug_s=SH_VERZUG_S):
    """NEUE WALLET-TRANSAKTIONEN AUF DIE PLAN-STAENDE BUCHEN (emm1407/1409).
    `staende` = [(Plan-id, Stand)] der aktiven Plaene in fester Reihenfolge,
    `marken` = die Klick-Marken dieser Liste - beide werden an Ort und
    Stelle fortgeschrieben; `tx_neu` = noch nicht gebuchte Transaktionen,
    aelteste zuerst; `wallet_ts` = wann die Wallet (aller Charaktere)
    zuletzt geholt wurde.

    KAUF, der zu einem Klick gehoert (nach ihm geschehen): geht an die
    Plaene, fuer die geklickt wurde, und der Klick schrumpft um ihn - er
    ist jetzt in der Wallet zu sehen. Je Plan tilgt er zuerst gemerkte
    Ankuenfte ("an": der Plan zaehlt die Ware schon), der Rest wird
    "unterwegs" ("u"), hoechstens so viel, wie dem Plan fehlt.
    KAUF ohne Marke oder darueber hinaus: tilgt Ankuenfte irgendeines Plans,
    dann "unterwegs" beim ersten Plan, dem etwas fehlt, dann beim naechsten.
    Was kein Plan braucht, ist Handel. Ein Kauf wird nie zwei Plaenen
    gutgeschrieben.
    VERKAUF: trifft JEDEN Plan, der das Material fuehrt (jeder zaehlt
    denselben Hangar): er nimmt zuerst weg, was am Ort des Verkaufs
    gutgeschrieben war ("uc" an einem gezaehlten Ort, sonst "u"), der Rest
    wird gemerkt, wenn der Stand des Plans ihn noch nicht sicher enthaelt
    (`sh_fehlt_eff`).
    Was VOR der ersten Liste eines Plans geschah, trifft ihn nicht.
    Kennt ein Stand seine Orte (`sh_stand_uebernehmen`): ein Kauf an einem
    gezaehlten Ort, nach dem der Plan lange genug gerechnet hat, steckt
    schon in dessen Fehlmenge und wird NICHT gutgeschrieben; ein Verkauf an
    einem nicht gezaehlten Ort nimmt nur Unterwegs-Ware weg.
    Ankuenfte, zu denen kein Kauf mehr kommen kann (die Wallet reicht ueber
    sie hinaus), werden vergessen.
    -> Anzahl gebuchter Transaktionen."""
    paare = []
    for _e in (staende or []):
        try:
            _pid, _st = _e
        except (TypeError, ValueError):
            continue
        if isinstance(_st, dict) and isinstance(_st.get("zeilen"), dict):
            paare.append((str(_pid), _st))
    n = 0
    for x in (tx_neu or []):
        try:
            tid = int(x.get("type_id") or 0)
            menge = int(x.get("quantity") or 0)
        except (TypeError, ValueError, AttributeError):
            continue
        if tid <= 0 or menge <= 0:
            continue
        k = str(tid)
        zeit = _sh_iso_ts(x.get("date"))
        ort = x.get("location_id")
        fuehrt = []
        for _pid, _st in paare:
            if k not in _st["zeilen"]:
                continue
            try:
                # GEMESSEN in der Simulation (emm1409): ein Kauf von VOR der
                # ersten Liste des Plans (laengst im Hangar und gezaehlt)
                # wurde als "unterwegs" gutgeschrieben.
                if zeit is not None and zeit < float(
                        _st.get("seit") or _st.get("ts") or 0) - SH_VOR_S:
                    continue
            except (TypeError, ValueError):
                pass
            fuehrt.append((_pid, _st))

        def _feld(st):
            return "uc" if _sh_zaehlt_ort(st, ort) is True else "u"

        def _schon_drin(st):
            """Enthaelt der Stand dieses Plans die Transaktion sicher schon?
            Nur, wenn er an ihrem Ort zaehlt und lange genug danach
            gerechnet hat."""
            if zeit is None or _sh_zaehlt_ort(st, ort) is not True:
                return False
            _bis, _genau = _sh_bestand_bis(st, verzug_s)
            # ("bts" liegt eher etwas zu spaet - im Zweifel also "schon
            # drin": dann zeigt die Liste hoechstens zu viel.)
            return zeit <= _bis
        if x.get("is_buy"):
            rest_k = menge
            je_pid = dict(fuehrt)
            # ZUERST die Klicks, deren Order nachweislich gefuellt wurde und
            # deren Fuellung die Wallet noch nicht gezeigt hat ("gef" aus den
            # Order-Daten minus "geb" = schon gebucht; aeltester zuerst) -
            # GEMESSEN in der Simulation (emm1411): sonst nahm ein juengerer
            # Klick desselben Materials die Kaeufe des aelteren, und der
            # aeltere behielt eine Gutschrift, die laengst gekauft war.
            # DANACH der JUENGSTE Klick vor dem Kauf - so bleibt ein alter
            # Rest (geloeschte Order) bei seiner eigenen Frist.
            _kl = _sh_klicks(marken, k)
            _folge = []
            for m in _kl:
                try:
                    _lim = int(m.get("gef") or 0) - int(m.get("geb") or 0)
                except (TypeError, ValueError):
                    _lim = 0
                if _lim > 0:
                    _folge.append((m, _lim))
            _folge += [(m, None) for m in reversed(_kl)]
            for m, _lim in _folge:
                if rest_k <= 0:
                    break
                if zeit is not None and zeit < float(m.get("ts") or 0) - SH_VOR_S:
                    continue            # vor dem Klick gekauft: anderes
                _frei = rest_k if _lim is None else min(rest_k, _lim)
                for _pid in list(m["plans"].keys()):
                    if rest_k <= 0 or _frei <= 0:
                        break
                    a = min(_frei, _sh_klick_menge(m, _pid))
                    if a <= 0:
                        continue
                    m["plans"][_pid] = _sh_klick_menge(m, _pid) - a
                    m["geb"] = int(m.get("geb") or 0) + a
                    _frei -= a
                    st = je_pid.get(str(_pid))
                    if st is None:
                        continue        # Plan weg: der Kauf bleibt frei
                    weg = _sh_an_tilgen(st, k, a, zeit)
                    if _schon_drin(st):
                        weg = a         # der Plan zaehlt die Ware laengst
                    else:
                        weg += _sh_u_buchen(st, tid, a - weg, _feld(st), zeit)
                    rest_k -= weg
            for _pid, st in fuehrt:
                if rest_k <= 0:
                    break
                rest_k -= _sh_an_tilgen(st, k, rest_k, zeit)
            if any(_schon_drin(st) for _pid, st in fuehrt):
                # GEMESSEN in der Simulation (emm1409): ein Kauf, den der
                # Plan laengst zaehlte (das Programm war zu, die Wallet kam
                # erst danach), wurde noch als "unterwegs" gutgeschrieben.
                rest_k = 0
            for _pid, st in fuehrt:
                if rest_k <= 0:
                    break
                rest_k -= _sh_u_buchen(st, tid, rest_k, _feld(st), zeit)
            n += 1
            continue
        # JEDER Plan fuer sich (jeder zaehlt denselben Hangar): erst seine
        # Unterwegs-Ware, der Rest als gemerkter Verkauf. GEMESSEN in der
        # Simulation (emm1409): der Reihe nach verteilt, nahm der Verkauf
        # einem ANDEREN Plan die Unterwegs-Ware und fehlte diesem hier.
        for _pid, st in fuehrt:
            rest_v = menge
            kt = _sh_konto(st, k)
            _zo = _sh_zaehlt_ort(st, ort)
            # verkauft werden kann nur, was am Ort des Verkaufs lag: an
            # einem gezaehlten Ort "uc", sonst "u" (Ort unbekannt: beides).
            for _f in (("u",) if _zo is False else
                       ("uc",) if _zo is True else ("uc", "u")):
                u = int((kt or {}).get(_f) or 0)
                if u > 0 and rest_v > 0:
                    ab = min(rest_v, u)
                    kt[_f] = u - ab
                    rest_v -= ab
            if rest_v <= 0 or zeit is None:
                continue
            if _zo is False:
                # Dort zaehlt der Plan nichts - verkauft wurde Ware, die
                # unterwegs war. Reicht "unterwegs" dafuer nicht und hat der
                # Plan seither gerechnet, dann hat er Ankuenfte gesehen, die
                # von "unterwegs" abgingen, obwohl sie zu einem noch nicht
                # gebuchten Kauf gehoeren (GEMESSEN in der Simulation,
                # emm1409): der Rest gilt als gesehene Ankunft.
                try:
                    if float(st.get("ts") or 0) >= zeit:
                        _sh_konto(st, k, anlegen=True)["an"].append(
                            [float(st.get("ts") or 0), rest_v])
                except (TypeError, ValueError):
                    pass
                continue
            try:
                _bis, _genau = _sh_bestand_bis(st, verzug_s)
                if zeit <= _bis - (SH_UHR_S if _genau else 0):
                    # DER STAND ENTHAELT IHN SCHON - seine Fehlmenge ist um
                    # den Verkauf gestiegen und hat dabei Ankuenfte
                    # VERDECKT. GEMESSEN in der Simulation (emm1409): ein
                    # Kauf, der in demselben Schritt ankam, wurde danach
                    # noch als "unterwegs" gutgeschrieben. Der Rest des
                    # Verkaufs gilt deshalb als gesehene Ankunft: er tilgt
                    # "unterwegs" und wird sonst als "an" gemerkt
                    # (hoechstens zu viel gezeigt, nie zu wenig).
                    _kt = _sh_konto(st, k, anlegen=True)
                    _ab = min(rest_v, int(_kt.get("u") or 0))
                    _kt["u"] = int(_kt.get("u") or 0) - _ab
                    if rest_v - _ab > 0:
                        _kt["an"].append([float(st.get("ts") or 0), rest_v - _ab])
                    continue
            except (TypeError, ValueError):
                pass
            if not isinstance(st.get("verkauf"), list):
                st["verkauf"] = []
            st["verkauf"].append([tid, rest_v, zeit])
        n += 1
    if wallet_ts:
        try:
            grenze = float(wallet_ts) - SH_WALLET_S - SH_VOR_S
        except (TypeError, ValueError):
            grenze = None
        if grenze is not None:
            for _pid, st in paare:
                for _k, _kt in list((st.get("konto") or {}).items()):
                    try:
                        _kt["an"] = [_a for _a in (_kt.get("an") or [])
                                     if float(_a[0]) > grenze]
                    except (TypeError, ValueError, IndexError, AttributeError):
                        continue
    return n


def sh_marken_pflegen(marken, kauf_orders, jetzt, wallet_ts=None):
    """DIE KLICK-MARKEN FORTSCHREIBEN (emm1409) -> neue Marken.

    Ein Klick steht fuer Beschafftes, das die Wallet noch NICHT zeigt
    (`sh_konto_buchen` zieht ab, was sie zeigt). Er lebt
      * solange eine Kauf-Order offen ist, die zu ihm gehoert;
      * danach, bis die Wallet sicher ueber den Zeitpunkt hinausreicht, zu
        dem die Order zuletzt gefuellt worden sein kann ("zu" = als sie zum
        ersten Mal nicht mehr offen gesehen wurde) - was eine GELOESCHTE
        Order ungefuellt liess, geht sofort ab, sobald die Order-Historie
        es zeigt (`_sh_klicks_storno`);
      * als Sofortkauf, bis die Wallet sicher ueber Klick + Kaufzeit
        hinausreicht.
    GEMESSEN in der Simulation (emm1409): mit der festen Frist von 65
    Minuten stand Gefuelltes bis zu 70 Minuten weder in der Order noch in
    der Wallet - die Liste bot es noch einmal an.
    Ohne Wallet-Abruf endet ein Klick nach `SH_MARKE_MAX_S`. Rein."""
    neu = {}
    for k in (marken or {}):
        try:
            tid = int(k)
        except (TypeError, ValueError):
            continue
        klicks = []
        for c0 in _sh_klicks(marken, k):
            c = dict(c0)
            c["plans"] = {str(_p): _sh_klick_menge(c0, _p) for _p in c0["plans"]
                         if _sh_klick_menge(c0, _p) > 0}
            c["ts"] = float(c0.get("ts") or 0)
            if isinstance(c0.get("ersatz"), dict):
                c["ersatz"] = dict(c0["ersatz"])
            # ein Klick mit Order oder mit erwartetem Ersatz bleibt auch
            # ohne Menge bestehen (die Wallet kann sie ihm genommen haben).
            if c["plans"] or c.get("oid") or c.get("ersatz"):
                klicks.append(c)
        # (emm1411) erst die Orders zuordnen, die neu aufgetaucht sind,
        # (emm1410) dann freigeben, was eine geloeschte Order nie gekauft
        # hat - und gleich noch einmal zuordnen (neu eingestellte Order).
        _sh_klicks_binden(klicks, tid, kauf_orders)
        if _sh_klicks_storno(klicks, tid, kauf_orders, jetzt):
            _sh_klicks_binden(klicks, tid, kauf_orders)
        for c in klicks:
            c["plans"] = {_p: _q for _p, _q in c["plans"].items() if _q > 0}
        # was von der gebundenen Order nachweislich GEFUELLT ist ("gef") -
        # daran erkennt `sh_konto_buchen`, wessen Kauf die Wallet zeigt.
        _je_oid = {_o[0]: _o for _o in (_sh_order(_x, tid) for _x in (kauf_orders or []))
                   if _o}
        for c in klicks:
            try:
                _o = _je_oid.get(int(c.get("oid") or 0))
                if _o and _o[2] > 0:
                    c["gef"] = max(int(c.get("gef") or 0),
                                   int(c.get("gef_basis") or 0) + _o[2] - _o[3])
            except (TypeError, ValueError):
                continue
        offen = _sh_klicks_offen(klicks, tid, kauf_orders)
        bleibt = []
        for c, o in zip(klicks, offen):
            if o > 0:
                # WAS IN SEINER ORDER OFFEN IST, ZAEHLT IMMER: ein anderer
                # Kauf desselben Materials kann dem Klick Menge genommen
                # haben (die Wallet sagt nicht, aus welcher Order ein Kauf
                # stammt) - die offene Restmenge ist sicher bestellt.
                # ... aber nie mehr, als nach den schon GEBUCHTEN Kaeufen von
                # der Order uebrig sein kann: die Wallet kann frischer sein
                # als die Order-Daten (GEMESSEN in der Simulation, emm1411 -
                # sonst zaehlte eine Fuellung als gekauft UND als noch offen).
                try:
                    _o_ges = _je_oid[int(c["oid"])][2]
                    o = min(o, max(0, _o_ges + int(c.get("gef_basis") or 0)
                                   - int(c.get("geb") or 0)))
                except (TypeError, ValueError, KeyError):
                    pass
                _zu_wenig = o - _sh_klick_menge(c)
                _erste = next(iter(c.get("pids") or c["plans"] or []), None)
                if _zu_wenig > 0 and _erste is not None:
                    c["plans"][str(_erste)] = _sh_klick_menge(c, _erste) + _zu_wenig
                c["war_offen"] = True
                c.pop("zu", None)
                bleibt.append(c)
                continue
            if not c["plans"]:
                # leer: nur noch behalten, solange eine neu eingestellte
                # Order ihren Platz uebernehmen kann.
                try:
                    if c.get("ersatz") and float(jetzt) - float(
                            c["ersatz"].get("ts") or 0) < SH_ERSATZ_S:
                        bleibt.append(c)
                except (TypeError, ValueError):
                    pass
                continue
            if c.get("art") == "order" and c.get("war_offen"):
                if not c.get("zu"):
                    c["zu"] = float(jetzt)
                basis = float(c["zu"])
            else:
                basis = c["ts"] + SH_KLICK_S
            try:
                if wallet_ts and float(wallet_ts) >= basis + SH_WALLET_S:
                    continue
            except (TypeError, ValueError):
                pass
            if float(jetzt) >= basis + SH_MARKE_MAX_S:
                continue
            bleibt.append(c)
        if bleibt:
            neu[str(k)] = bleibt
    return neu


def _sh_marken_kopie(marken):
    """Tiefe Kopie der Marken (Klicks samt ihrer Plaene)."""
    neu = {}
    for _k, _v in (marken or {}).items():
        if not isinstance(_v, list):
            continue
        neu[str(_k)] = []
        for _c in _v:
            if not isinstance(_c, dict):
                continue
            _c2 = dict(_c)
            if isinstance(_c.get("plans"), dict):
                _c2["plans"] = dict(_c["plans"])
            neu[str(_k)].append(_c2)
    return neu


def sh_marke_setzen(marken, tid, fuer, art, jetzt, preis=None, oid_vor=None):
    """Einen Klick merken: `fuer` = [(Plan-id, Stueck)] (gemerkt unter "plans") -> neue Marken
    (die alten Klicks des Materials bleiben, jeder mit seiner Frist).
    `preis` = der kopierte Kauf-Order-Preis, `oid_vor` = die hoechste
    Kauf-Order-Nummer, die es vor dem Klick gab - daran erkennt
    `_sh_klicks_binden` die Order, die zu diesem Klick gehoert. Rein."""
    neu = _sh_marken_kopie(marken)
    c = {"ts": float(jetzt), "art": str(art), "plans": {}}
    for _p, _q in (fuer or []):
        try:
            if int(_q) > 0:
                c["plans"][str(_p)] = c["plans"].get(str(_p), 0) + int(_q)
        except (TypeError, ValueError):
            continue
    if not c["plans"]:
        return neu
    c["pids"] = list(c["plans"].keys())
    c["menge"] = sum(c["plans"].values())
    try:
        if preis:
            c["preis"] = float(preis)
        if oid_vor is not None:
            c["oid_vor"] = int(oid_vor)
    except (TypeError, ValueError):
        pass
    neu.setdefault(str(int(tid)), []).append(c)
    return neu


def jobs_ersparnis(plaene, runs):
    """WAS JOBS, DIE ZU MEHREREN PLAENEN PASSEN, MINDESTENS SPAREN (emm1861).

    `plaene` = [(Runs, die dieser Plan davon hoechstens braucht, {Material:
    Stueck, die er dafuer nicht mehr kauft})], `runs` = Runs der Jobs. Die
    Runs werden so auf die Plaene verteilt, dass am WENIGSTEN gespart wird -
    keiner bekommt mehr, als er braucht. Zwei Jobs, die beide Plaene zusammen
    genau fuellen, sparen damit alles; einer, der in jeden Plan passt, nur
    das Kleinere. Abgerundet (Regel 3: nie zu viel abziehen).
    -> {Material: Stueck}. Rein."""
    import math as _m
    je = [(min(int(c), int(runs)), w) for c, w in plaene if int(c) > 0]
    aus = {}
    for t in {t for _c, w in je for t in w}:
        rest, summe = int(runs), 0.0
        for satz, c in sorted((w.get(t, 0) / c, c) for c, w in je):
            n = min(rest, c)
            summe += satz * n
            rest -= n
        q = _m.floor(summe + 1e-6)
        if q:
            aus[t] = q
    return aus


def sh_jobs_abzug(staende, vergeben):
    """JOBS OHNE PLAN EINMAL ABZIEHEN (emm1861) -> ({Material: Stueck},
    [offene Fragen], Zahl der verrechneten Jobs). Der Abzug gilt fuer die
    gewaehlten Plaene ZUSAMMEN (`sh_plan_zeilen_einfach`).

    Nutzer 29.12.2026: "koennte man das zuverlaessig loesen?" - ein Job, der
    zu zwei Plaenen passt, zaehlte fuer KEINEN: sein Material war im Spiel
    weg, beide Plaene brauchten es noch, die Liste war zu lang.

    `staende` = [(Plan-id, Name, Stand)], jeder Stand traegt unter
    "jobs_frei" je Teil {"type", "name", "jobs": [[job_id, Runs, Zeit,
    laeuft, Start]], "kand": [[Plan-id, Name]], "platz": Runs, die dem Plan
    davon noch fehlen, "wege": {Plan-id: {Material: Stueck}}} - um so viel
    kuerzer waere SEINE Liste, gehoerten die Jobs diesem oder jenem Plan
    (`_bd_jobs_frei`; gehoeren sie einem anderen, gibt der reserviertes
    Material frei). `vergeben` = {job_id: Plan-id} von jetzt.
      * inzwischen zugeordnet: was diese Antwort spart ("keiner": nichts);
      * noch offen: was JEDE Antwort mindestens spart (`jobs_ersparnis`).
    Jede offene Frage steht in der Liste; "verrechnet" heisst, die Antwort
    aendert an dieser Einkaufsliste nichts mehr. Rein."""
    ab, fragen, verrechnet = {}, {}, set()
    zu = {int(j): str(p) for j, p in (vergeben or {}).items()}
    grp = {}
    for pid, _lab, st in (staende or ()):
        for g in ((st or {}).get("jobs_frei") or ()):
            try:
                js = {int(j[0]): (int(j[1]), j) for j in g["jobs"]
                      if int(j[1]) > 0}
                wege = {str(k): {int(t): int(q) for t, q in w.items()}
                        for k, w in g["wege"].items()}
                platz, tid = int(g["platz"]), int(g["type"])
            except (KeyError, TypeError, ValueError, IndexError,
                    AttributeError):
                continue
            if js:
                grp.setdefault(tid, {})[str(pid)] = (js, platz, wege, g)

    def _dazu(mengen):
        for t, q in mengen.items():
            ab[t] = ab.get(t, 0) + q
    for tid, je in grp.items():
        ges = {pid: sum(n for n, _x in x[0].values()) for pid, x in je.items()}
        platz = {pid: min(x[1], ges[pid]) for pid, x in je.items()}
        belegt = {}
        for pid, (js, _p, wege, _g) in je.items():
            for k, w in wege.items():
                r = sum(n for j, (n, _x) in js.items() if zu.get(j) == k)
                belegt[k] = max(belegt.get(k, 0), r)
                if r:
                    _dazu(jobs_ersparnis([(platz.get(k, ges[pid]), w)], r))
        offen = {j: n for x in je.values()
                 for j, (n, _x) in x[0].items() if j not in zu}
        # nur Jobs, die in JEDEM Stand noch offen sind: ein Stand von spaeter
        # zaehlt sie schon mit
        alle = set(offen)
        for x in je.values():
            alle &= set(x[0])
        if alle:
            runs = sum(offen[j] for j in alle)
            summe = {}
            for pid, x in je.items():
                for k, w in x[2].items():
                    d = summe.setdefault(k, {})
                    for t, q in w.items():
                        d[t] = d.get(t, 0) + q
            wahl = []
            for k, w in summe.items():
                c = platz.get(k, max(ges.values()))
                f = c - min(c, belegt.get(k, 0))
                wahl.append((f, {t: q * f / c for t, q in w.items()}
                             if c else {}))
            wenig = jobs_ersparnis(wahl, runs)
            viel = jobs_ersparnis(
                [(c, {t: -q for t, q in w.items()}) for c, w in wahl], runs)
            _dazu(wenig)
            if all(-viel.get(t, 0) - wenig.get(t, 0)
                   <= max(3, -0.01 * viel.get(t, 0))
                   for t in set(viel) | set(wenig)):
                verrechnet |= alle
        for x in je.values():
            for j in sorted(x[0]):
                if j not in offen or j in fragen:
                    continue
                n, z = x[0][j]
                fragen[j] = {
                    "job_id": j, "type_id": tid, "runs": n,
                    "fertig_ts": z[2] if len(z) > 2 else None,
                    "laeuft": bool(z[3]) if len(z) > 3 else False,
                    "start_ts": z[4] if len(z) > 4 else None,
                    "name": x[3].get("name"), "verrechnet": j in verrechnet,
                    "kandidaten": [tuple(k) for k in x[3].get("kand") or ()]}
    return ab, [fragen[j] for j in sorted(fragen)], len(verrechnet)


def sh_plan_zeilen_einfach(staende, kaufart_fn, weg=None, abzug=None):
    """DIE PLAN-ZEILEN DER SHOPPING LIST, EINFACH (emm1427): was den
    gewaehlten Bauplaenen laut ihrer abgelegten Einkaufsliste fehlt - sonst
    nichts.

    Nutzer 13.12.2026, nachdem "Copy multibuy" nach zwei Klicks nichts mehr
    kopierte und "Clear list" die Plan-Zeilen stehen liess: "ich will liste
    clearen koennen da soll einfach ne normale Einkaufsliste sein, das soll
    nix mehr tracken nichts mehr blockeren einfach Items die ich kaufen
    kann". ERSETZT fuer die Anzeige `sh_plan_rest` (emm1406-1410: Klick-
    Merker, Wallet-Buchung, "unterwegs"): hier zaehlt kein Klick und keine
    Wallet, keine Zeile ist je "erledigt".

    `staende` = [(Plan-id, Plan-Name, Stand)] in der Reihenfolge der
    Auswahl; je Material die SUMME der Fehlmengen (`zeilen[tid][1]`).
    `weg` = Materialien, die der Nutzer aus der Liste genommen hat.
    `abzug` = {Material: Stueck} aus `sh_jobs_abzug` (emm1861), ueber alle
    Plaene zusammen.
    -> Zeilen wie `store.list_shopping()` mit negativer id und "plan":
    True, dazu "plan_bedarf" [(Plan, Stueck)], "plan_rest" [(Plan-id,
    Stueck)] und "plan_fuer". Die groesste Menge zuerst. Rein."""
    weg_n = set()
    for _w in (weg or ()):
        try:
            weg_n.add(int(_w))
        except (TypeError, ValueError):
            continue
    _ab = {int(t): int(q) for t, q in (abzug or {}).items()}
    bedarf, name, fuer, je = {}, {}, {}, {}
    for _e in (staende or []):
        try:
            pid, label, stand = _e
        except (TypeError, ValueError):
            continue
        for _k, _v in (((stand or {}).get("zeilen")) or {}).items():
            try:
                tid, nm, f0 = int(_k), str(_v[0]), int(_v[1] or 0)
            except (TypeError, ValueError, IndexError):
                continue
            if _ab.get(tid) and f0 > 0:
                _n = min(f0, _ab[tid])
                f0 -= _n
                _ab[tid] -= _n
            if f0 <= 0 or tid in weg_n:
                continue
            bedarf[tid] = bedarf.get(tid, 0) + f0
            name.setdefault(tid, nm)
            fuer.setdefault(tid, []).append((str(label), f0))
            je.setdefault(tid, []).append((str(pid), f0))
    rows = []
    for tid, q in bedarf.items():
        rows.append({
            "id": -tid, "type_id": tid, "name": name[tid], "qty": q,
            "buy_price": 0.0, "sell_price": 0.0, "done": 0,
            "source": str(kaufart_fn(tid) or ""), "sugg_qty": 0, "plan": True,
            "plan_bedarf": list(fuer[tid]), "plan_rest": list(je[tid]),
            "plan_fuer": " + ".join(dict.fromkeys(_l for _l, _q in fuer[tid])),
            "plan_gekauft": 0, "plan_soll": int(q), "plan_order_offen": 0,
            "plan_unterwegs_seit": None})
    rows.sort(key=lambda _z: (-_z["qty"], _z["name"]))
    return rows


def sh_klicks_ohne_order(marken, tid):
    """Die Klicks auf "Buy order" / "Next" eines Materials, zu denen EVE
    (noch) KEINE Kauf-Order gezeigt hat - sie tragen keine gebundene
    Order-Nummer ("oid", `_sh_klicks_binden`). Ein gebundener Klick ist eine
    echte Order und gehoert nicht dazu; ein "sofort"-Klick auch nicht.
    -> Liste der Klicks. Rein. (emm1419)"""
    return [c for c in _sh_klicks(marken, tid)
            if c.get("art") == "order" and not c.get("oid")]


def sh_marken_ohne_order_klicks(marken, tids):
    """Kopie der Marken, in der fuer die Materialien `tids` die Klicks ohne
    gebundene Order fehlen (`sh_klicks_ohne_order`) - gebundene Orders und
    "sofort"-Klicks bleiben. Fuer "Copy multibuy" nach der Rueckfrage
    (emm1419): die Zeile wird jetzt sofort gekauft, der Order-Klick gilt
    nicht mehr. Rein."""
    neu = _sh_marken_kopie(marken)
    for _t in (tids or []):
        _k = str(int(_t))
        _rest = [c for c in neu.get(_k, [])
                 if not (c.get("art") == "order" and not c.get("oid"))]
        if _rest:
            neu[_k] = _rest
        else:
            neu.pop(_k, None)
    return neu


def sh_order_plaene(marken):
    """WELCHE KAUF-ORDER GEHOERT ZU WELCHEM BAUPLAN (emm1411) ->
    {Order-Nummer: [Plan-id, ...]} - aus den Klicks, die an eine Order
    gebunden sind. EINE Wahrheit fuer die Spalte "For" in Order update und
    fuer die Rechnung der Shopping list. Rein."""
    aus = {}
    for _k in (marken or {}):
        for c in _sh_klicks(marken, _k):
            try:
                oid = int(c.get("oid") or 0)
            except (TypeError, ValueError):
                continue
            if not oid:
                continue
            pids = [str(_p) for _p in c["plans"] if _sh_klick_menge(c, _p) > 0]
            aus[oid] = pids or [str(_p) for _p in (c.get("pids") or [])]
    return aus


def sh_order_zuordnen(marken, order, pid, jetzt):
    """EINE KAUF-ORDER VON HAND EINEM BAUPLAN ZUORDNEN (emm1411, Rechtsklick
    in Order update; auch fuer Orders von vor dem Upgrade und fuer von Hand
    im Spiel aufgegebene). Sie zaehlt ab jetzt mit ihrer offenen Restmenge
    fuer diesen Plan; war sie schon zugeordnet, wechselt sie den Plan.
    `pid` None loest die Zuordnung. -> neue Marken. Rein."""
    neu = _sh_marken_kopie(marken)
    try:
        tid = int(order.get("type_id"))
        oid = int(order.get("order_id"))
        rest = max(0, int(order.get("volume_remain") or 0))
    except (TypeError, ValueError, AttributeError):
        return neu
    k = str(tid)
    alt = None
    for c in neu.get(k) or []:
        try:
            if int(c.get("oid") or 0) == oid:
                alt = c
        except (TypeError, ValueError):
            continue
    if pid is None:
        if alt is not None:
            neu[k] = [c for c in neu[k] if c is not alt]
            if not neu[k]:
                neu.pop(k)
        return neu
    if rest <= 0:
        return neu
    if alt is not None:
        alt["plans"] = {str(pid): max(rest, _sh_klick_menge(alt))}
        alt["pids"] = [str(pid)]
        alt["hand"] = True
        return neu
    # WARTET EIN KLICK DIESES PLANS NOCH AUF SEINE ORDER (bestellt, aber mit
    # anderer Stueckzahl und anderem Preis als geklickt)? Dann ist DAS seine
    # Order - sonst stuende dieselbe Bestellung zweimal gut.
    for c in neu.get(k) or []:
        try:
            if (c.get("art") == "order" and not c.get("oid")
                    and _sh_klick_menge(c, pid) > 0
                    and oid > int(c.get("oid_vor") or 0)):
                total = max(rest, int(order.get("volume_total") or rest))
                menge = int(c.get("menge") or _sh_klick_menge(c))
                if menge > total:
                    _sh_klick_kuerzen(c, menge - total)
                    c["menge"] = total
                c["plans"] = {_p: _q for _p, _q in c["plans"].items() if _q > 0}
                c["oid"] = oid
                c["hand"] = True
                return neu
        except (TypeError, ValueError):
            continue
    neu.setdefault(k, []).append(
        {"ts": float(jetzt), "art": "order", "plans": {str(pid): rest},
         "pids": [str(pid)], "menge": rest, "oid": oid, "hand": True,
         "war_offen": True,
         # was VOR der Zuordnung gefuellt wurde, gehoert nicht dazu
         "gef_basis": -max(0, int(order.get("volume_total") or rest) - rest)})
    return neu


def sh_order_vorschlaege(zeilen, marken, kauf_orders):
    """OFFENE KAUF-ORDERS, DIE ZU EINEM BAUPLAN PASSEN KOENNTEN (emm1411) -
    fuer Orders von vor dem Upgrade, von Hand aufgegebene und solche, bei
    denen weder Stueckzahl noch Preis zum Klick passten: jede offene, noch
    nicht zugeordnete Kauf-Order eines Materials, das einem Plan noch fehlt
    (`zeilen` = `sh_plan_rest` ueber die aktiven Plaene). Nur ein VORSCHLAG -
    zugeordnet wird erst, wenn der Nutzer bestaetigt (eine geratene
    Zuordnung darf die Einkaufsliste nie von selbst kuerzen).
    -> [{"order_id", "type_id", "name", "rest", "pid"}]. Rein."""
    schon = set(sh_order_plaene(marken))
    je_tid, namen = {}, {}
    for z in (zeilen or []):
        try:
            namen[int(z["type_id"])] = str(z.get("name") or "")
            if z.get("erledigt"):
                continue
            offen = [(str(_p), int(_q)) for _p, _q in (z.get("plan_rest") or [])
                     if int(_q) > 0]
            if offen:
                je_tid[int(z["type_id"])] = (str(z.get("name") or ""), offen)
        except (TypeError, ValueError, KeyError):
            continue
    aus = []
    for _x in (kauf_orders or []):
        try:
            tid = int(_x.get("type_id") or 0)
        except (TypeError, ValueError, AttributeError):
            continue
        if tid not in je_tid:
            continue
        _o = _sh_order(_x, tid)
        if not _o or _o[1] != "open" or _o[3] <= 0 or _o[0] in schon:
            continue
        aus.append({"order_id": _o[0], "type_id": tid, "name": je_tid[tid][0],
                    "rest": _o[3], "pid": je_tid[tid][1][0][0]})
    # ... und Orders, die NACH einem Klick neu aufgetaucht sind, aber weder
    # in der Stueckzahl noch im Preis zu ihm passten (`_sh_klicks_binden`
    # hat sie deshalb nicht von selbst zugeordnet).
    drin = {_v["order_id"] for _v in aus}
    for _k in (marken or {}):
        try:
            tid = int(_k)
        except (TypeError, ValueError):
            continue
        for c in _sh_klicks(marken, _k):
            if c.get("art") != "order" or c.get("oid") or not c["plans"]:
                continue
            _pid = next((str(_p) for _p in c["plans"]
                         if _sh_klick_menge(c, _p) > 0), None)
            if _pid is None:
                continue
            for _x in (kauf_orders or []):
                _o = _sh_order(_x, tid)
                try:
                    if (not _o or _o[1] != "open" or _o[3] <= 0 or _o[0] in schon
                            or _o[0] in drin or _o[0] <= int(c.get("oid_vor") or 0)
                            or (_o[5] is not None
                                and _o[5] < float(c.get("ts") or 0) - SH_VOR_S)):
                        continue
                except (TypeError, ValueError):
                    continue
                drin.add(_o[0])
                aus.append({"order_id": _o[0], "type_id": tid,
                            "name": namen.get(tid, ""), "rest": _o[3], "pid": _pid})
    aus.sort(key=lambda _v: (_v["name"], _v["order_id"]))
    return aus


def sh_plan_rest(staende, marken, kauf_orders, jetzt, kaufart_fn):
    """DIE PLAN-ZEILEN DER SHOPPING LIST (emm1406/1407/1409) aus den
    abgelegten Einkaufslisten der gewaehlten Bauplaene.

    `staende` = [(Plan-id, Plan-Name, Stand)] in der Reihenfolge der
    Auswahl; `marken` = die gepflegten Klick-Marken (`sh_marken_pflegen`);
    `kauf_orders` = eigene Kauf-Orders (nur fuer die Anzeige "offen").

    JE PLAN UND MATERIAL: offen = was dem Plan fehlt (`sh_fehlt_eff`)
      - gebuchte Kaeufe, die er noch nicht zaehlt ("u")
      - was fuer ihn geklickt wurde und die Wallet noch nicht zeigt (seine
        Klicks), abzueglich dessen, was er davon schon als Ankunft zaehlt
        ("an" seit dem aeltesten Klick).
    Die Zeile ist die Summe ueber die gewaehlten Plaene. Ist nichts mehr
    offen, bleibt sie "erledigt" sichtbar ("unterwegs" = gekauft, der Plan
    zaehlt es noch nicht; "order" = bestellt; "sofort" = gerade kopiert).
    -> Zeilen wie `store.list_shopping()` mit negativer id und "plan": True,
    dazu "plan_bedarf" [(Plan, Stueck)], "plan_rest" [(Plan-id, Stueck)],
    "plan_fuer", "plan_gekauft", "plan_soll", "plan_order_offen",
    "plan_unterwegs_seit". Rein."""
    bedarf, gekauft, name, fuer, rest_je, marke_sel = {}, {}, {}, {}, {}, {}
    seit_u = {}
    for _e in (staende or []):
        try:
            pid, label, stand = _e
        except (TypeError, ValueError):
            continue
        for _k, _v in (((stand or {}).get("zeilen")) or {}).items():
            try:
                tid = int(_k)
                nm = str(_v[0])
            except (TypeError, ValueError, IndexError):
                continue
            f0 = sh_fehlt_eff(stand, tid)
            if f0 <= 0:
                continue
            kt = _sh_konto(stand, tid) or {"u": 0, "uc": 0, "an": []}
            try:
                u = max(0, min(f0, int(kt.get("u") or 0) + int(kt.get("uc") or 0)))
            except (TypeError, ValueError):
                u = 0
            try:
                if int(kt.get("u") or 0) > 0 and kt.get("ut"):
                    seit_u[tid] = min(seit_u.get(tid, float(kt["ut"])),
                                      float(kt["ut"]))
            except (TypeError, ValueError):
                pass
            verdeckt = _sh_verdeckt(marken, pid, tid, kt)
            marke_sel[tid] = marke_sel.get(tid, 0) + sum(
                _sh_klick_menge(_c, pid) for _c in _sh_klicks(marken, tid))
            r0 = max(0, f0 - u - verdeckt)
            bedarf[tid] = bedarf.get(tid, 0) + f0
            gekauft[tid] = gekauft.get(tid, 0) + u
            name.setdefault(tid, nm)
            fuer.setdefault(tid, []).append((str(label), f0))
            rest_je.setdefault(tid, []).append((str(pid), r0))
    rows = []
    for tid, t0 in bedarf.items():
        _kl = _sh_klicks(marken, tid)
        rest = sum(_q for _p, _q in rest_je[tid])
        g = gekauft.get(tid, 0)
        offen = min(sum(_sh_klicks_offen(_kl, tid, kauf_orders)),
                    marke_sel.get(tid, 0))
        z = {"id": -tid, "type_id": tid, "name": name[tid], "qty": rest,
             "buy_price": 0.0, "sell_price": 0.0, "done": 0,
             "source": str(kaufart_fn(tid) or ""), "sugg_qty": 0, "plan": True,
             "plan_bedarf": list(fuer[tid]),
             "plan_rest": [(_p, _q) for _p, _q in rest_je[tid] if _q > 0],
             "plan_fuer": " + ".join(dict.fromkeys(_l for _l, _q in fuer[tid])),
             # (emm1408) fuer die Spalte "Bought": Bedarf, was davon schon
             # gekauft ist und was in einer Kauf-Order aus dieser Liste
             # noch aussteht.
             "plan_gekauft": int(max(0, t0 - rest - offen)),
             "plan_soll": int(t0), "plan_order_offen": int(offen),
             # (emm1410) seit wann der aelteste gebuchte Kauf unterwegs ist
             "plan_unterwegs_seit": seit_u.get(tid)}
        if rest <= 0:
            z["qty"] = t0
            z["erledigt"] = ("unterwegs" if g >= t0 else
                             "order" if any(_c.get("art") == "order" for _c in _kl)
                             else "sofort")
        rows.append(z)
    rows.sort(key=lambda _z: (bool(_z.get("erledigt")), -_z["qty"], _z["name"]))
    return rows


def sh_zeile_kosten(qty, sofort_avg, order_preis, broker, kauf_order):
    """Was eine Zeile der Shopping list kostet (emm1389) - EINE Stelle fuer
    Tabelle, Sortierung und die Summe "Total cost".
    -> (stueckpreis, kosten, art)

    art "order": die Zeile steht auf "Buy order" - Order-Preis x Menge plus
    Broker (das AUFGEBEN einer Order kostet Broker). art "sofort": aus den
    Sell-Orders, Durchschnitt ueber die Tiefe, ohne Broker.

    Nutzer 13.12.2026 (Bilder: Janice Sell 2'589'150'794 gegen "Total cost"
    2'626'786'022, alle Zeilen "Buy order"): "das ist sell und bild 2 ist
    ueber buy orders Warum ists ueber Buy orders teurer ?macht nicht sinn"
    -> "ja umstellen". Vorher rechnete die Summe JEDE Zeile als Sofortkauf
    (Ansage Sitzung 8), die Sortierung dagegen jede Zeile als Kauf-Order -
    zwei Rechnungen fuer dieselbe Spalte.

    Eine Kauf-Order-Zeile OHNE Kauf-Order im Buch faellt auf den Sofortkauf
    zurueck (Regel 3: der hoehere Preis)."""
    q = max(0, int(qty or 0))
    op = float(order_preis or 0)
    if kauf_order and op > 0:
        return op, op * q * (1 + float(broker or 0)), "order"
    sv = float(sofort_avg or 0)
    return sv, sv * q, "sofort"


FRACHTER_VOLL_AB = 0.98          # ab diesem Fuellstand gilt die Fahrt als voll
FRACHTER_SCHRITTE_MAX = 100000   # Notbremse der Verteil-Schleife
FRACHTER_KUERZEN_BIS = 0.25      # so leer muss die letzte Fahrt sein, damit
#                                  "kuerzen" angeboten wird (emm1371)
FRACHTER_OHNE_DECKEL = 100000000


def frachter_fuellstand(volumen, cap):
    """(Fahrten, Anteil der LETZTEN Fahrt 0..1) - EINE Formel fuer die
    Anzeige in den Details und fuer "Fill up freighter" (emm1371). Die
    Fahrten zaehlen wie `industry.transport_estimate` (aufgerundet, ohne
    Toleranz). Ohne Frachtraum oder Volumen: (0, 0.0)."""
    try:
        v, c = float(volumen or 0), float(cap or 0)
    except (TypeError, ValueError):
        return 0, 0.0
    if v <= 0 or c <= 0:
        return 0, 0.0
    n = max(1, int(-(-v // c)))
    return n, (v - (n - 1) * c) / c


def frachter_naechste_menge(menge, schritt):
    """Naechste Menge in GANZEN Kopien: 17 bei Schritt 10 -> 20 (die
    angebrochene Kopie wird zuerst aufgefuellt), 20 -> 30."""
    s = max(1, int(schritt or 1))
    return (max(0, int(menge or 0)) // s + 1) * s


def frachter_vorige_menge(menge, schritt):
    """Naechstkleinere Menge in ganzen Kopien, NIE unter eine Kopie: 17 bei
    Schritt 10 -> 10, 30 -> 20, 10 -> 10 (bleibt), Schritt 1: 2 -> 1 -> 1."""
    s = max(1, int(schritt or 1))
    m = max(0, int(menge or 0))
    v = ((m - 1) // s) * s
    return v if v >= s else m


def _frachter_nachlegen(cur, cur_v, cur_k, folge, naechste, rand, faktor,
                        ziel, mess, runden=8):
    """REST IN BLOECKEN NACHLEGEN (emm1814). Liegt viel im Hangar oder wird
    in grossen Portionen gebaut, waechst das Volumen nicht gleichmaessig: das
    Nachstellen blieb dann weit unter dem Frachtraum haengen, und danach kamen
    nur noch 16 einzelne Kopien dazu. Hier geht es vom GEMESSENEN Stand aus
    reihum weiter, gemessen wird jeder Block; was nicht passt, wird mit dem
    neuen Volumen je Stueck verkleinert. -> (mengen, vol, kosten). Rein."""
    cur = dict(cur)
    for _r in range(int(runden)):
        if ziel - cur_v <= (1.0 - FRACHTER_VOLL_AB) * max(ziel, 1e-9) * 0.25:
            break
        cand, est = _frachter_reihum(cur, cur_v, folge, naechste, rand,
                                     faktor, ziel)
        if cand == cur:
            break
        m = mess(cand)
        if m is None:
            break
        gemessen = m[0] - cur_v
        if est - cur_v > 1e-9 and gemessen > 1e-9:
            neu = faktor * gemessen / (est - cur_v)
        else:
            neu = faktor
        if m[0] <= ziel:
            if m[0] <= cur_v:
                break
            cur, cur_v, cur_k = cand, m[0], m[1]
            faktor = neu
        else:
            faktor = max(neu, faktor * 1.5)
    return cur, cur_v, cur_k


def _frachter_reihum(start, vol, folge, naechste, rand, faktor, ziel):
    """REIHUM je eine Kopie, bestes Ende zuerst, bis geschaetzt nichts mehr
    passt. -> (mengen, geschaetztes Volumen). Ganze Runden, die sicher
    passen, gehen in EINEM Schritt (emm1814) - sonst hoerte die Notbremse bei
    kleinen Kopien (Munition) mitten im Fuellen auf. Rein."""
    cur = dict(start)
    est = float(vol)
    n = 0
    while n < FRACHTER_SCHRITTE_MAX:
        # Sprung: k volle Runden, solange kein Ende an seine Grenze stoesst
        erste = {tid: naechste(tid, cur[tid], 1) for tid in folge}
        if all(erste[tid] > cur[tid] for tid in folge):
            k = 0
            _eine = sum(rand[tid] * faktor * (erste[tid] - cur[tid])
                        for tid in folge)
            _je = sum(rand[tid] * faktor
                      * (naechste(tid, erste[tid], 1) - erste[tid])
                      for tid in folge)
            if _je > 0 and est + _eine <= ziel:
                k = 1 + int((ziel - est - _eine) // _je)
            if k > 2:
                sprung = {tid: naechste(tid, cur[tid], k - 1) for tid in folge}
                neu = est + sum(rand[tid] * faktor * (sprung[tid] - cur[tid])
                                for tid in folge)
                if (all(sprung[tid] > erste[tid] for tid in folge)
                        and neu <= ziel):
                    cur.update(sprung)
                    est = neu
                    n += 1
                    continue
        getan = False
        for tid in folge:
            q1 = naechste(tid, cur[tid], 1)
            if q1 <= cur[tid]:
                continue
            dv = rand[tid] * faktor * (q1 - cur[tid])
            if est + dv <= ziel + 1e-6:
                cur[tid] = q1
                est += dv
                n += 1
                getan = True
        if not getan:
            break
    return cur, est


def frachter_deckel(handel, tage, prozent, tids):
    """MARKT-DECKEL (emm1371, Nutzer-Wahl 11.12.2026): ({tid: hoechste
    Menge}, [tid ohne Handelshistorie]). Hoechste Menge = `prozent` des
    Tagesvolumens - dieselbe Rechnung wie "Suggested quantity"
    (`menge_aus_volumen`). prozent <= 0: ({}, []) = kein Deckel."""
    try:
        p = float(prozent or 0)
    except (TypeError, ValueError):
        p = 0.0
    if p <= 0:
        return {}, []
    deckel, ohne = {}, []
    for tid in tids:
        m = menge_aus_volumen(((handel or {}).get(int(tid)) or {}).get("vol"),
                              tage, p)
        if m is None:
            ohne.append(int(tid))
        else:
            deckel[int(tid)] = int(m)
    return deckel, ohne


def _frachter_start(mengen, gewinn, mess_fn, cap):
    """Gemeinsamer Anfang von Auffuellen und Kuerzen: Eingaben saeubern,
    Ausgangslage messen. -> (basis, gew, erg, _mess, v0, k0)."""
    basis = {int(k): int(v) for k, v in (mengen or {}).items()}
    gew = {}
    for k, v in (gewinn or {}).items():
        try:
            gew[int(k)] = float(v or 0.0)
        except (TypeError, ValueError):
            continue
    try:
        cap = float(cap or 0)
    except (TypeError, ValueError):
        cap = 0.0
    erg = {"grund": None, "mengen": dict(basis), "geaendert": {},
           "vol_alt": 0.0, "vol_neu": 0.0, "kosten_alt": 0.0,
           "kosten_neu": 0.0, "fahrten": 0, "fahrten_alt": 0, "cap": cap,
           "frei": 0.0, "fuell_alt": 0.0, "fuell_neu": 0.0,
           "ohne_gewinn": [], "ohne_volumen": [], "gedeckelt": [],
           "gerechnet": 0}

    def _mess(m):
        # EINE FEHLGESCHLAGENE RECHNUNG IST NIE "PASST": None, nicht 0 m3.
        erg["gerechnet"] += 1
        try:
            r = mess_fn(dict(m))
            return float(r["vol"]), float(r.get("kosten") or 0.0)
        except Exception:
            return None

    if cap <= 0:
        erg["grund"] = "kein_frachtraum"
        return basis, gew, erg, _mess, 0.0, 0.0
    b = _mess(basis)
    if b is None:
        erg["grund"] = "fehler"
        return basis, gew, erg, _mess, 0.0, 0.0
    v0, k0 = b
    erg["vol_alt"] = erg["vol_neu"] = v0
    erg["kosten_alt"] = erg["kosten_neu"] = k0
    if v0 <= 0:
        erg["grund"] = "leer"
        return basis, gew, erg, _mess, v0, k0
    n, anteil = frachter_fuellstand(v0, cap)
    erg["fahrten"] = erg["fahrten_alt"] = n
    erg["frei"] = n * cap - v0
    erg["fuell_alt"] = erg["fuell_neu"] = anteil
    return basis, gew, erg, _mess, v0, k0


# MINDEST-MARGE FUER "FILL UP FREIGHTER" (emm1386, Nutzer 12.12.2026 am
# Torpedo-Plan: "fill up freighter hat mir die torpedos die die schlechteste
# margin hat am haeufigsten hinzugefuegt, nicht sehr schlau"). GEMESSEN: alle
# fuenf Enden standen am selben Markt-Deckel (rund 385 % des Tagesvolumens);
# die Scourge Rage Torpedo (13 % Marge) hat den 45- bis 110-mal groesseren
# Markt und bekam deshalb 5,25 Mio Stueck - die Haelfte des Plan-Gewinns an
# einer Position, deren Gewinn ein Preisrutsch von gut 10 % aufzehrt.
FRACHTER_MIN_MARGE = 20        # Vorgabe in Prozent; 0 = aus


def frachter_unter_marge(marge_je, min_pct, tids):
    """[tid]: Endprodukte, deren Marge BEKANNT ist und unter `min_pct`
    liegt - sie werden beim Auffuellen nicht erhoeht. Ohne bekannte Marge
    (kein Verkaufspreis) entscheidet wie bisher der Gewinn. 0 = aus. Rein."""
    try:
        grenze = float(min_pct or 0)
    except (TypeError, ValueError):
        grenze = 0.0
    if grenze <= 0:
        return []
    aus = []
    for x in (tids or ()):
        try:
            m = (marge_je or {}).get(int(x))
            if m is not None and float(m) < grenze:
                aus.append(int(x))
        except (TypeError, ValueError):
            continue
    return aus


def frachter_deckel_fuer_voll(mengen, schritte, rand, faktor, handel, tage,
                              v0, cap, start_pct, max_pct=1000, schritt_pct=5):
    """DER KLEINSTE MARKT-DECKEL, MIT DEM DER FRACHTER VOLL WIRD (emm1372,
    Nutzer 12.12.2026: "am ende soll der frachter voll sein" -> "ja mach
    so"). GESCHAETZT aus dem gemessenen Volumen je Stueck (`rand`, `faktor`
    aus `frachter_auffuellen`) und dem Tagesvolumen je Ende - die Zahl wird
    danach mit einer ECHTEN Fuellung nachgemessen, hier faellt keine
    Entscheidung ueber Mengen. -> Prozent (Vielfaches von `schritt_pct`,
    groesser als `start_pct`) oder None, wenn auch `max_pct` nicht reicht."""
    n, _anteil = frachter_fuellstand(v0, cap)
    if not n or not rand:
        return None
    soll = (n - 1) * float(cap) + FRACHTER_VOLL_AB * float(cap)
    sp = max(1, int(schritt_pct))
    p = (max(0, int(start_pct)) // sp + 1) * sp
    while p <= int(max_pct):
        deckel, _ohne = frachter_deckel(handel, tage, p, list(rand))
        est = float(v0)
        for tid, dv in rand.items():
            if tid not in deckel:
                continue
            s = max(1, int((schritte or {}).get(tid) or 1))
            jetzt = int((mengen or {}).get(tid) or 0)
            oben = (deckel[tid] // s) * s          # ganze Kopien unter dem Deckel
            if oben > jetzt:
                est += float(dv) * float(faktor or 1.0) * (oben - jetzt)
        if est >= soll:
            return p
        p += sp
    return None


def frachter_auffuellen(mengen, schritte, gewinn, mess_fn, cap,
                        hoechst=FRACHTER_OHNE_DECKEL, nachmessen=16,
                        rand_vor=None):
    """`mengen` {tid: Stueck jetzt}, `schritte` {tid: Stueck je Kopie},
    `gewinn` {tid: Netto-Gewinn je Stueck}, `mess_fn(mengen)` ->
    {"vol": m3 der Einkaufsliste, "kosten": ISK}, `cap` = m3 je Fahrt,
    `hoechst` = Obergrenze je Ende: eine Zahl fuer alle oder {tid: Menge}
    (Markt-Deckel; ein Ende ohne Eintrag ist unbegrenzt).

    -> {"grund": None | "kein_frachtraum" | "fehler" | "leer" | "voll" |
        "kein_gewinn" | "kein_volumen" | "gedeckelt" | "kein_platz",
        "mengen", "geaendert": {tid: (alt, neu)}, "vol_alt", "vol_neu",
        "kosten_alt", "kosten_neu", "fahrten", "fahrten_alt", "cap", "frei",
        "fuell_alt", "fuell_neu" (Anteil der LETZTEN Fahrt),
        "ohne_gewinn": [tid], "ohne_volumen": [tid], "gedeckelt": [tid],
        "gerechnet": n, "rand": {tid: m3 je Stueck mehr}, "faktor": f}.
    Mit einem `grund` sind die Mengen unveraendert.
    `rand_vor` (emm1372): das Volumen je Stueck aus einem frueheren Lauf
    mit DENSELBEN Mengen - dann wird es nicht noch einmal gemessen."""
    basis, gew, erg, _mess, v0, k0 = _frachter_start(mengen, gewinn, mess_fn, cap)
    if erg["grund"]:
        return erg
    cap = erg["cap"]
    fahrten = erg["fahrten"]
    ziel = fahrten * cap

    def _fuell(v):
        return (v - (fahrten - 1) * cap) / cap

    if _fuell(v0) >= FRACHTER_VOLL_AB:
        erg["grund"] = "voll"
        return erg

    def _grenze(tid):
        if isinstance(hoechst, dict):
            return int(hoechst.get(tid, FRACHTER_OHNE_DECKEL))
        return int(hoechst)

    def _naechste(tid, menge, kopien=1):
        s = max(1, int((schritte or {}).get(tid) or 1))
        q1 = frachter_naechste_menge(menge, s) + (int(kopien) - 1) * s
        return q1 if q1 <= _grenze(tid) else menge

    def _am_deckel(tid, menge):
        return (frachter_naechste_menge(menge, (schritte or {}).get(tid))
                > _grenze(tid))

    kand = []
    for tid in sorted(basis):
        if gew.get(tid, 0.0) > 0:
            kand.append(tid)
        else:
            erg["ohne_gewinn"].append(tid)
    if not kand:
        erg["grund"] = "kein_gewinn"
        return erg
    # VOLUMEN JE STUECK MEHR - gemessen ueber DREI Kopien (eine einzelne
    # kann wegen Batch-Rundung 0 m3 oder einen ganzen Batch bringen).
    # OHNE DECKEL GEMESSEN (emm1372): der Deckel begrenzt die VERTEILUNG,
    # nicht die Messung - so kennt auch ein Ende, das schon am Deckel steht,
    # sein Volumen je Stueck (die Deckel-Suche braucht es).
    rand = {}
    fehl = 0
    if rand_vor is not None:
        for _k, _v in rand_vor.items():
            try:
                if int(_k) in kand and float(_v) > 1e-12:
                    rand[int(_k)] = float(_v)
            except (TypeError, ValueError):
                continue
    for tid in ([] if rand_vor is not None else kand):
        q3 = basis[tid]
        for _i in range(3):
            q3 = frachter_naechste_menge(q3, (schritte or {}).get(tid))
        probe = dict(basis)
        probe[tid] = q3
        m = _mess(probe)
        if m is None:
            fehl += 1
            continue
        dv = (m[0] - v0) / (q3 - basis[tid])
        if dv > 1e-12:
            rand[tid] = dv
        else:
            erg["ohne_volumen"].append(tid)
    if not rand:
        erg["gedeckelt"] = [x for x in kand if _am_deckel(x, basis[x])]
        erg["grund"] = ("kein_volumen" if erg["ohne_volumen"]
                        else "fehler" if fehl else "gedeckelt")
        return erg
    folge = sorted(rand, key=lambda x: (-(gew[x] / rand[x]), x))

    def _gierig(faktor):
        return _frachter_reihum(basis, v0, folge, _naechste, rand, faktor, ziel)

    # SCHAETZEN -> MESSEN -> NACHSTELLEN. Die Schaetzung ist linear, der
    # Plan nicht (Bestand, Batches, Rundung je Job): weicht die Messung ab,
    # wird der Faktor nachgestellt. Behalten wird nur, was GEMESSEN passt -
    # ohne Toleranz, denn die Fahrten des Plans zaehlen auch ohne.
    best = None
    faktor = 1.0
    for _runde in range(5):
        cand, est = _gierig(faktor)
        if cand == basis:
            break
        m = _mess(cand)
        if m is None:
            break
        if m[0] <= ziel:
            if best is None or m[0] > best[0]:
                best = (m[0], m[1], cand)
            if _fuell(m[0]) >= FRACHTER_VOLL_AB:
                break
        if est - v0 <= 1e-9 or m[0] - v0 <= 1e-9:
            break
        neu = faktor * (m[0] - v0) / (est - v0)
        if abs(neu - faktor) <= 1e-9 * max(1.0, faktor):
            break
        faktor = neu
    if best is None:
        cur_v, cur_k, cur = v0, k0, dict(basis)
    else:
        cur_v, cur_k, cur = best[0], best[1], dict(best[2])
    if _fuell(cur_v) < FRACHTER_VOLL_AB:
        cur, cur_v, cur_k = _frachter_nachlegen(
            cur, cur_v, cur_k, folge, _naechste, rand, faktor, ziel, _mess)
    # NACHFUELLEN: einzelne Kopien, jede GEMESSEN, bestes Ende zuerst.
    rest = int(nachmessen or 0)
    weiter = True
    while weiter and rest > 0 and _fuell(cur_v) < FRACHTER_VOLL_AB:
        weiter = False
        for tid in folge:
            q1 = _naechste(tid, cur[tid])
            if q1 <= cur[tid]:
                continue
            dv = rand[tid] * faktor * (q1 - cur[tid])
            if cur_v + 0.5 * dv > ziel:
                continue              # passt absehbar nicht
            if rest <= 0:
                break
            rest -= 1
            probe = dict(cur)
            probe[tid] = q1
            m = _mess(probe)
            if m is not None and m[0] <= ziel:
                cur, cur_v, cur_k = probe, m[0], m[1]
                weiter = True
                break
    erg["gedeckelt"] = [x for x in kand if _am_deckel(x, cur[x])]
    erg["rand"] = dict(rand)
    erg["faktor"] = faktor
    geaendert = {tid: (basis[tid], cur[tid]) for tid in sorted(cur)
                 if cur[tid] != basis[tid]}
    if not geaendert:
        # Steht JEDES Ende, das wachsen koennte, am Deckel, ist das der
        # Grund - nicht der Platz.
        erg["grund"] = ("gedeckelt" if all(_am_deckel(x, basis[x])
                                           for x in folge)
                        else "kein_platz")
        return erg
    erg["mengen"] = cur
    erg["geaendert"] = geaendert
    erg["vol_neu"] = cur_v
    erg["kosten_neu"] = cur_k
    erg["fuell_neu"] = _fuell(cur_v)
    return erg


def frachter_kuerzen(mengen, schritte, gewinn, mess_fn, cap, nachmessen=16):
    """DIE ANDERE RICHTUNG (emm1371, Nutzer-Wahl 11.12.2026 "auch nach
    unten"): ist die letzte Fahrt fast leer, die Mengen so weit SENKEN, dass
    eine Fahrt wegfaellt - und die verbleibenden moeglichst voll sind.
    In ganzen Kopien: zuerst die Verlust-Enden (ganz, bis auf eine Kopie),
    dann reihum die Enden mit Gewinn, das mit dem WENIGSTEN Gewinn je m3
    zuerst; kein Ende faellt unter eine
    Kopie, keines steigt ueber seine heutige Menge. Enden OHNE Eintrag in
    `gewinn` (kein Verkaufspreis) bleiben unberuehrt. Gemessen wie beim
    Auffuellen: angenommen wird nur eine GEMESSENE Kombination.

    -> dieselben Felder wie `frachter_auffuellen`; "fahrten" ist die NEUE
    Zahl, "fahrten_alt" die bisherige. Gruende: "kein_frachtraum",
    "fehler", "leer", "eine_fahrt", "kein_spielraum"."""
    basis, gew, erg, _mess, v0, k0 = _frachter_start(mengen, gewinn, mess_fn, cap)
    if erg["grund"]:
        return erg
    cap = erg["cap"]
    alt = erg["fahrten"]
    if alt < 2:
        erg["grund"] = "eine_fahrt"
        return erg
    ziel = (alt - 1) * cap

    def _fuell(v):
        return frachter_fuellstand(v, cap)[1]

    def _vorige(tid, menge):
        return frachter_vorige_menge(menge, (schritte or {}).get(tid))

    kand = [tid for tid in sorted(basis)
            if tid in gew and _vorige(tid, basis[tid]) < basis[tid]]
    erg["ohne_gewinn"] = [tid for tid in sorted(basis) if tid not in gew]
    rand = {}
    for tid in kand:
        q3 = basis[tid]
        for _i in range(3):
            q3 = _vorige(tid, q3)
        probe = dict(basis)
        probe[tid] = q3
        m = _mess(probe)
        if m is None:
            continue
        dv = (v0 - m[0]) / (basis[tid] - q3)
        if dv > 1e-12:
            rand[tid] = dv
    if not rand:
        erg["grund"] = "kein_spielraum"
        return erg
    folge = sorted(rand, key=lambda x: (gew[x] / rand[x], x))

    def _gierig(faktor):
        cur = dict(basis)
        est = v0
        n = 0
        # 1. VERLUST-ENDEN ZUERST, und zwar ganz (bis auf eine Kopie): wer
        #    kuerzt, behaelt nicht das, was Verlust macht.
        for tid in folge:
            if gew[tid] > 0:
                continue
            while est > ziel and n < FRACHTER_SCHRITTE_MAX:
                q1 = _vorige(tid, cur[tid])
                if q1 >= cur[tid]:
                    break
                est -= rand[tid] * faktor * (cur[tid] - q1)
                cur[tid] = q1
                n += 1
        # 2. DANN REIHUM unter den Enden mit Gewinn, das schwaechste zuerst.
        while est > ziel and n < FRACHTER_SCHRITTE_MAX:
            getan = False
            for tid in folge:
                if est <= ziel:
                    break
                if gew[tid] <= 0:
                    continue
                q1 = _vorige(tid, cur[tid])
                if q1 >= cur[tid]:
                    continue
                est -= rand[tid] * faktor * (cur[tid] - q1)
                cur[tid] = q1
                n += 1
                getan = True
            if not getan:
                break
        return cur, est

    best = None
    faktor = 1.0
    for _runde in range(5):
        cand, est = _gierig(faktor)
        if cand == basis:
            break
        m = _mess(cand)
        if m is None:
            break
        if m[0] <= ziel:
            if best is None or m[0] > best[0]:
                best = (m[0], m[1], cand)
            if _fuell(m[0]) >= FRACHTER_VOLL_AB:
                break
        if v0 - est <= 1e-9 or v0 - m[0] <= 1e-9:
            break
        neu = faktor * (v0 - m[0]) / (v0 - est)
        if abs(neu - faktor) <= 1e-9 * max(1.0, faktor):
            break
        faktor = neu
    if best is None:
        erg["grund"] = "kein_spielraum"
        return erg
    cur_v, cur_k, cur = best[0], best[1], dict(best[2])

    def _zurueck(tid, menge, kopien=1):
        s = max(1, int((schritte or {}).get(tid) or 1))
        q1 = frachter_naechste_menge(menge, s) + (int(kopien) - 1) * s
        return min(q1, basis[tid])
    if ziel - cur_v > (1.0 - FRACHTER_VOLL_AB) * cap:
        # nur Enden mit Gewinn - Verlust-Enden bekommt niemand zurueck, bevor
        # die anderen ihre alte Menge haben (das macht die Schleife darunter)
        cur, cur_v, cur_k = _frachter_nachlegen(
            cur, cur_v, cur_k, [x for x in reversed(folge) if gew[x] > 0],
            _zurueck, rand, faktor, ziel, _mess)
    # ZURUECKGEBEN, was noch hineinpasst: einzelne Kopien, jede GEMESSEN,
    # das Ende mit dem meisten Gewinn je m3 zuerst, nie ueber die heutige
    # Menge.
    rest = int(nachmessen or 0)
    weiter = True
    while weiter and rest > 0 and _fuell(cur_v) < FRACHTER_VOLL_AB:
        weiter = False
        for tid in reversed(folge):
            q1 = frachter_naechste_menge(cur[tid], (schritte or {}).get(tid))
            if q1 > basis[tid]:
                q1 = basis[tid]
            if q1 <= cur[tid]:
                continue
            dv = rand[tid] * faktor * (q1 - cur[tid])
            if cur_v + 0.5 * dv > ziel:
                continue
            if rest <= 0:
                break
            rest -= 1
            probe = dict(cur)
            probe[tid] = q1
            m = _mess(probe)
            if m is not None and m[0] <= ziel:
                cur, cur_v, cur_k = probe, m[0], m[1]
                weiter = True
                break
    erg["mengen"] = cur
    erg["geaendert"] = {tid: (basis[tid], cur[tid]) for tid in sorted(cur)
                        if cur[tid] != basis[tid]}
    erg["vol_neu"] = cur_v
    erg["kosten_neu"] = cur_k
    erg["fahrten"], erg["fuell_neu"] = frachter_fuellstand(cur_v, cap)
    return erg


# ---------------------------------------------------------------------------
# STOCK LOCATIONS: ENTFERNTE ORTE (emm1151). Nutzer 01.12.2026: "ich moechte
# gerne per rechtsklick locations entfernen aus der Liste, ich will sie
# wiederholen in dem ich die Struktur neu verlinke".
# Gemerkt wird je entferntem Ort, ob er beim letzten Hinsehen VERLINKT war.
# Zurueck kommt er beim UEBERGANG "nicht verlinkt -> verlinkt" - also beim
# Verlinken eines unverlinkten Orts, und bei einem verlinkten erst nach
# Loesen und erneutem Verlinken ("neu verlinken"). So braucht es keinen Haken
# an jeder der fuenf Stellen, die eine Verlinkung schreiben.
# ---------------------------------------------------------------------------
def lager_weg_abgleich(weg, verlinkt):
    """`weg` {str(ort): war_verlinkt}, `verlinkt` = aktuell verlinkte
    Ort-Nummern. -> (neues weg, [zurueckgeholte Orte als str]). Rein."""
    try:
        ver = {int(x) for x in (verlinkt or [])}
    except (TypeError, ValueError):
        ver = set()
    bleibt, zurueck = {}, []
    for o, war in dict(weg or {}).items():
        try:
            ist = int(o) in ver
        except (TypeError, ValueError):
            continue                      # kaputter Eintrag: verwerfen
        if ist and not war:
            zurueck.append(str(o))
        else:
            bleibt[str(o)] = bool(ist)
    return bleibt, zurueck


def lager_orte_ohne_weg(orte, weg):
    """Die Ort-Liste von Stock locations OHNE die entfernten Orte (emm1151).
    `orte` [(ort, name, menge)], `weg` = entfernte Orte (Schluessel als
    Text). Eigene Funktion, damit die Zusage GERECHNET pruefbar ist - die
    erste Mutation dagegen blieb blind, weil nur der Quelltext gelesen wurde."""
    w = {str(x) for x in (weg or ())}
    if not w:
        return list(orte or [])
    return [x for x in (orte or []) if str(x[0]) not in w]


# ---------------------------------------------------------------------------
# DIE KARTE ZEIGT DIE ZAHL DES FENSTERS (emm1158). Nutzer 01.12.2026: "warum
# kopierst du nicht einfach genau die Profit Zahl vom Bauplan und laesst sie
# in my blueprints anzeigen?" Das Fenster merkt seinen letzten Gewinn-Stand im
# Plan (`fenster_stand`), die Karte zeigt ihn - solange er zu DIESEM Plan
# passt: gleiche Menge, gleiche Endprodukte (`plan_sig`). Sonst rechnet die
# Karte wie bisher selbst.
# ---------------------------------------------------------------------------
def plan_sig(qty, enden):
    """Signatur eines Plans fuer den Abgleich Fenster <-> Karte: Menge und
    Endprodukte (sortiert). JSON-fest (nur Listen und Zahlen)."""
    try:
        q = int(qty or 0)
    except (TypeError, ValueError):
        q = 0
    out = []
    for e in (enden or []):
        try:
            out.append([int(e[0]), int(e[1])])
        except (TypeError, ValueError, IndexError):
            continue
    return [q, sorted(out)]


def fenster_stand_gueltig(p):
    """Der gemerkte Stand des Fensters, wenn er zu Plan `p` passt - sonst
    None. Eingefrorene Plaene bleiben bei ihrer eigenen Rechnung (Einkauf
    fest, Verkauf live)."""
    fs = (p or {}).get("fenster_stand")
    if not isinstance(fs, dict) or (p or {}).get("frozen"):
        return None
    try:
        float(fs["profit"]); float(fs["total"]); float(fs["net_sell"])
    except (KeyError, TypeError, ValueError):
        return None
    if fs.get("sig") != plan_sig(p.get("qty"), p.get("enden")):
        return None
    return fs


# ---------------------------------------------------------------------------
# SCIENCE-ZEIT JE ZUGEWIESENEM CHARAKTER (emm1161). Nutzer 01.12.2026: "Zeit
# soll ueberall mit den richtigen Skills des von MoMa zugewiesenen charakters
# gerechnet werden" - sein Bild: Medium EM Shield Reinforcer I, 3 x 16 Runs,
# Spiel 09:27:56, MoMa 11 h 8 m. Nachgerechnet: MoMa 0,348 = Azbel 0,8 x Rig
# 0,58 x Science 5 (0,75) OHNE Advanced Industry; das Spiel 0,296 = dasselbe
# x 0,85. Die Zeit galt fuer EINEN Charakter je Blaupause (den der
# Invention-Karte) - gefahren wird der Job aber von dem, dem der Run planner
# ihn zuteilt (hier Peanut Motor, Advanced Industry 5).
# ---------------------------------------------------------------------------
def science_skills(sk):
    """(Advanced Industry, Science) aus den Skills EINES Charakters -
    Schluessel als Text oder Zahl. None, wenn keine Skills geladen sind."""
    if not isinstance(sk, dict) or not sk:
        return None
    try:
        return (int(sk.get("3388") or sk.get(3388) or 0),
                int(sk.get("3402") or sk.get(3402) or 0))
    except (TypeError, ValueError):
        return None


def science_zeit_je_char(sek, art, basis_skills, char_skills):
    """Sekunden eines Science-Jobs fuer den Charakter, der ihn faehrt.
    `sek` ist mit `basis_skills` (adv, sci) gerechnet; `char_skills` sind die
    des zugewiesenen Charakters. `art` "copy" (Advanced Industry 3 %/Stufe
    UND Science 5 %/Stufe) oder "inv" (nur Advanced Industry) - dieselben
    Saetze wie `industry.science_jobzeit`. Fehlt eine der beiden Angaben,
    bleibt `sek` unveraendert (lieber die alte Zahl als eine geratene)."""
    try:
        sek = float(sek or 0)
    except (TypeError, ValueError):
        return 0.0
    if not basis_skills or not char_skills:
        return sek

    def _f(sk):
        adv = min(5, max(0, int(sk[0] or 0)))
        sci = min(5, max(0, int(sk[1] or 0)))
        f = 1.0 - 0.03 * adv
        if art == "copy":
            f *= 1.0 - 0.05 * sci
        return f
    try:
        fb, fc = _f(basis_skills), _f(char_skills)
    except (TypeError, ValueError, IndexError):
        return sek
    return sek * fc / fb if fb > 0 else sek


def science_schnell_zuerst(auftraege, chars, dauer, tempo):
    """DER SCHNELLERE CHARAKTER BEKOMMT DEN GROESSEREN JOB (emm1162, Nutzer
    01.12.2026: "falls 2 charakter das selbe koennen der eine Aber schneller
    ist, sollte der schnellere Charakter den groesseren Job bekommen. So
    koennen wir nochmal Zeit einsparen, Zeit ist bei produktion ALLES!").

    `auftraege` [(schluessel, n)], `chars` [(cid, slots)]; `dauer(schluessel)`
    -> Sekunden eines Jobs (ohne Skills), `tempo(cid)` -> Zeitfaktor des
    Charakters (kleiner = schneller). -> (auftraege, chars) neu gereiht:
    laengster Job zuerst, schnellster Charakter zuerst - `science_verteilen`
    fuellt die Charaktere der Reihe nach, also landet das Laengste beim
    Schnellsten. Gleichstand behaelt die alte Reihenfolge (stabil). Rein.

    MEHR SLOTS GEHT VOR (emm1301, Nutzer 07.12.2026: "achte darauf das
    Charaktere mit mehr Bau/Science slots bevorzugt werden, lieber 1
    charakter mit 10 Bauslots waehlen als 2 charakter mit je 5 Slots"):
    die Charaktere stehen zuerst nach ihrer SLOT-ZAHL (meiste zuerst), erst
    bei gleicher Slot-Zahl nach dem Tempo. Bei gleich grossen Charakteren
    gilt also weiter emm1162; ein Charakter mit wenigen Science-Slots kommt
    erst dran, wenn die grossen voll sind."""
    def _z(fn, x, vorgabe):
        try:
            return float(fn(x))
        except Exception:
            return vorgabe
    a = sorted(enumerate(list(auftraege or [])),
               key=lambda x: (-_z(dauer, x[1][0], 0.0), x[0]))
    def _slots(ch):
        try:
            return int(ch[1] or 0)
        except (TypeError, ValueError, IndexError):
            return 0
    c = sorted(enumerate(list(chars or [])),
               key=lambda x: (-_slots(x[1]), _z(tempo, x[1][0], 1.0), x[0]))
    return [x for _i, x in a], [x for _i, x in c]


def zeilen_nach_dauer(alist):
    """Die Job-Zeilen EINES Charakters im Run planner: laengste Dauer oben,
    kuerzeste unten (emm1164, Nutzer 01.12.2026: "sortiere auch gleich die
    Jobs nach dauer lang oben kurz unten"). Dauer = `seconds` der Zuteilung
    (die Wanduhr dieses Charakters fuer das Item); bei Gleichstand wie bisher
    die meisten Runs zuerst. Nur die REIHENFOLGE der Anzeige - Zuteilung,
    Zeiten und Haken-Schluessel bleiben. Rein."""
    def _k(a):
        try:
            sek = float(a.get("seconds") or 0)
        except (TypeError, ValueError):
            sek = 0.0
        try:
            runs = int(a.get("runs") or 0)
        except (TypeError, ValueError):
            runs = 0
        return (-sek, -runs)
    return sorted(list(alist or []), key=_k)


# ---------------------------------------------------------------------------
# HAKEN OHNE ITEM-ZAEHLER (emm1165). NACHGESTELLT 01.12.2026 (Nutzerfrage "7
# Runs, 4 gebaut, dann aendern sich die Skills - koennen Materialverluste
# entstehen?"): Plan 7 Runs, ESI 4 geliefert, in `checked_runplan` liegt noch
# der Schluessel einer Zeile ueber 7 Runs, der Zaehler je Item
# (`_bd_runplan_erledigt`) steht aber auf 0 - z.B. weil der Nutzer den Haken
# an der Zeile eines ANDEREN Charakters geloest hat und das Item danach
# zurueckgewandert ist. `_rest_geliefert_jetzt` zaehlte dann 7 erledigt, das
# Material fuer 3 Runs fiel von der Einkaufsliste. Grund: der emm747-Deckel
# greift nur fuer Items im Haken-Stand, und der entsteht aus dem Zaehler.
# Ein Haken ohne Zaehler ist kein frischer Klick (der fuehrt den Zaehler
# immer mit) - er zaehlt deshalb nur, soweit ESI ihn belegt (Regel 3).
# ---------------------------------------------------------------------------
def haken_ohne_zaehler(hand, stand, belegt):
    """`hand` {tid: abgehakte Runs aus den Zeilen-Schluesseln}, `stand` =
    Haken-Stand (`haken_pruefen`, {tid: ...}), `belegt` {tid: Runs laut ESI}.
    -> `hand`, wobei Items OHNE Eintrag im Stand auf das Belegte gedeckelt
    sind. Items im Stand bleiben unberuehrt (die deckelt `haken_wirksam`)."""
    out = {}
    for t, n in (hand or {}).items():
        try:
            n = int(n or 0)
        except (TypeError, ValueError):
            continue
        if t not in (stand or {}):
            try:
                n = min(n, max(0, int((belegt or {}).get(t, 0) or 0)))
            except (TypeError, ValueError):
                n = 0
        out[t] = n
    return out


# ---------------------------------------------------------------------------
# KOPIER-JOB AUF EINEM ANDEREN CHARAKTER (emm1168). Nutzer 01.12.2026 (zwei
# Bilder): Shield Command Burst I und Small Core Defense Field Extender I
# stehen im Run planner bei Leziris Gotflow, gestartet hat er sie mit dem
# Charakter, der im Spiel 10/10 Science-Jobs faehrt - kein Punkt, weil die
# Zeile nur Jobs IHRES Charakters ansah. Seine Vorgabe, woertlich: "job
# derselben blaupause mit den exakt selben runs und jobs per kopie wenn alles
# stimmt muss es genau dieser Auftrag sein".
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# COPYING / INVENTION: DIE RUNS ZAEHLEN, NICHT DIE JOBS (emm1555)
#
# NUTZER 23.12.2026 (Run planner: Retribution Blueprint "116 Runs, 4x 29";
# im Spiel zwei Invention-Jobs mit 4 und 14 Runs): "Runplanner soll beim
# Copying darauf achten das die gesammt Runs erfuellt werden. Es kann sein
# dass ich manchmal nicht exakt die richtigen kopien habe als zbsp nicht
# genau 3x20 Eris BPC T1. dann nehme ich viele kleine einzelne um auf die 60
# Runs zu kommen." - "am ende muessen ja die Runs in der Summe stimmen" -
# und auf die Frage nach anderen Charakteren: "Ja, alle Charaktere".
#
# GEMESSEN IM CODE: der Block zaehlte JOBS (`_punkt(..., n_jobs)`,
# `gelieferte_nehmen`). Zwei kleine Jobs galten als die zwei geplanten
# grossen - nach dem Abliefern stand die Zeile als erledigt da, mit 18 von
# 58 Runs. Der Bau waere dann ohne Kopien dagestanden.
def science_job_runs(job, act):
    """Runs, die EIN Science-Job zur Summe der Zeile beitraegt: Invention =
    `runs` (Versuche); Kopieren = `runs` x `licensed_runs` (Kopien mal Runs
    je Kopie). None = unbekannt (alter Stand ohne die Zahl). Rein."""
    try:
        r = int(job.get("runs") or 0)
    except (AttributeError, TypeError, ValueError):
        return None
    if r <= 0:
        return None
    if int(act) == 5:
        try:
            lr = int(job.get("licensed_runs") or 0)
        except (TypeError, ValueError):
            return None
        return r * lr if lr > 0 else None
    return r


def science_topf(aktive, gelieferte, tid, act, seit_ts, ts_fn):
    """Alle ESI-Jobs EINER Blaupause und Aktivitaet als Liste von Eintraegen
    {"art": "del" | "ready" | "run", "char": Name | None, "char_id": Nummer |
    None, "runs": Zahl | None, "job": der Job, "ende": Enddatum}.

    `aktive` = laufende/abholbereite Jobs dieser Blaupause (mit `char`),
    `gelieferte` = abgelieferte Jobs (mit `char_id`, `product_type_id`) -
    sie zaehlen nur ab `seit_ts` (Einfrieren des Plans; None = gar nicht).
    Jede `job_id` einmal. Rein."""
    aus, gesehen = [], set()
    for j in (aktive or ()):
        try:
            if int(j.get("activity_id") or 0) != int(act):
                continue
        except (AttributeError, TypeError, ValueError):
            continue
        st = j.get("status")
        art = ("ready" if st == "ready"
               else "run" if st in ("active", "paused") else None)
        if art is None:
            continue
        jid = j.get("job_id")
        if jid is not None:
            if jid in gesehen:
                continue
            gesehen.add(jid)
        aus.append({"art": art, "char": job_fahrer(j) or None,   # emm1887
                    "char_id": None, "runs": science_job_runs(j, act),
                    "job": j, "ende": str(j.get("end_date") or ""),
                    "start": str(j.get("start_date") or "")})
    if seit_ts is not None:
        for j in (gelieferte or ()):
            try:
                if (int(j.get("product_type_id") or 0) != int(tid)
                        or int(j.get("activity_id") or 0) != int(act)):
                    continue
                jc = j.get("char_id")
                jc = int(jc) if jc is not None else None
            except (AttributeError, TypeError, ValueError):
                continue
            ts = ts_fn(j.get("start_date"))
            if ts is None or float(ts) < float(seit_ts):
                continue
            jid = j.get("job_id")
            if jid is not None:
                if jid in gesehen:
                    continue
                gesehen.add(jid)
            aus.append({"art": "del", "char": None, "char_id": jc,
                        "runs": science_job_runs(j, act), "job": j,
                        "ende": "",
                        "start": str(j.get("start_date") or "")})
    return aus


def science_nehmen(topf, soll, je_job=1, cname=None, cid=None, fremde=False,
                   min_kopie=0):
    """Nimmt aus `topf` (`science_topf`) bis zu `soll` RUNS fuer eine Zeile
    und VERBRAUCHT sie - die naechste Zeile derselben Blaupause bekommt nur
    den Rest; ein grosser Job kann zwei Zeilen fuellen, viele kleine eine.

    Reihenfolge: abgeliefert, dann abholbereit, dann laufend (frueh endende
    zuerst) - was schon fertig ist, fuellt die erste Zeile. OHNE `fremde`
    nur die Jobs des Charakters der Zeile (`cname` bei laufenden, `cid` bei
    gelieferten; Jobs ohne Angabe gehoeren jedem), MIT `fremde` nur die der
    ANDEREN - der Aufrufer fragt damit erst im zweiten Durchgang, nachdem
    jede Zeile ihre eigenen genommen hat. Ein Job OHNE bekannte Runs zaehlt
    wie EIN geplanter Job der Zeile (`je_job`) - so viel galt er bisher.
    `min_kopie` (emm1781, Kopier-Zeilen): Kopierjobs mit WENIGER Runs je
    Kopie passen nicht zu den Invention-Jobs und zaehlen nicht.
    -> {"del", "ready", "run": genommene Runs, "jobs": die angezapften
        LAUFENDEN Jobs, "fremd": Name eines fremden Charakters oder None}"""
    try:
        kc = int(cid) if cid is not None else None
    except (TypeError, ValueError):
        kc = None
    try:
        offen = int(soll or 0)
    except (TypeError, ValueError):
        offen = 0
    aus = {"del": 0, "ready": 0, "run": 0, "own": 0, "jobs": [],
           "fremd": None}

    def _passt1781(e):
        try:
            _lr = int((e.get("job") or {}).get("licensed_runs") or 0)
        except (AttributeError, TypeError, ValueError):
            _lr = 0
        return not (min_kopie and 0 < _lr < int(min_kopie))

    def _eigen(e):
        if e["art"] == "del":
            return e["char_id"] is None or (kc is not None
                                            and e["char_id"] == kc)
        return (not e["char"]) or (not cname) or e["char"] == cname
    for art in ("del", "ready", "run"):
        if offen <= 0:
            break
        for e in sorted((x for x in (topf or ()) if x["art"] == art),
                        key=lambda x: x["ende"]):
            if offen <= 0:
                break
            if not _passt1781(e):
                continue
            if _eigen(e) == bool(fremde):
                continue
            if "rest" not in e:
                e["rest"] = (int(e["runs"]) if e["runs"] is not None
                             else max(1, int(je_job or 1)))
            if e["rest"] <= 0:
                continue
            nimm = min(e["rest"], offen)
            e["rest"] -= nimm
            offen -= nimm
            aus[art] += nimm
            if e.get("eigen"):
                aus["own"] += nimm          # emm1560: kein Job, eigener Besitz
            if art == "run":
                aus["jobs"].append(e["job"])
            if fremde and aus["fremd"] is None and e.get("char"):
                aus["fremd"] = e["char"]
    return aus


def science_zeilen_lage(lage, soll):
    """(punkt, geliefert, gedeckt) einer Science-Zeile aus `science_nehmen`:
    `punkt` = "run" (laeuft) / "done" (abholbereit) / None - NUR wenn die
    Runs der Zeile VOLL gedeckt sind; `geliefert` = voll gedeckt und alles
    abgeliefert; `gedeckt` = Runs bisher. Eine TEILWEISE gedeckte Zeile ist
    weder das eine noch das andere - sie bleibt offen. Rein."""
    gedeckt = (int(lage.get("del") or 0) + int(lage.get("ready") or 0)
               + int(lage.get("run") or 0))
    if gedeckt < int(soll or 0) or gedeckt <= 0:
        return None, False, gedeckt
    if int(lage.get("run") or 0) > 0:
        return "run", False, gedeckt
    if int(lage.get("ready") or 0) > 0:
        return "done", False, gedeckt
    return None, True, gedeckt


# ---------------------------------------------------------------------------
# NACHZUHOLENDE VERSUCHE BLEIBEN IM RUN PLANNER OFFEN (emm1556)
#
# NUTZER 23.12.2026: "es kann auch sein das T2 erfindungen failen dann gehen
# sie kaputt und wir haben nicht genuegend runs, wie loesen wir das? auch
# mit ESI tracking" - "Dann muessten wieder neue T1 Copys gemacht werden,
# einkaufsliste muss sich korekt aktualisieren, es knnten dann wieder
# Datacores und Decryptoren fehlen" - "es sei denn der Bestand deckt es
# sowieso. und aufpassen das es mit reservierten materialien keine probleme
# gibt" - "pruefe die Idee fehler entstehungsmoeglichkeiten ... wenn du
# denkst es ist sicher. dann bauen".
#
# GEPRUEFT IM CODE, VOR DEM BAUEN: mein erster Vorschlag (Erfolge aus ESI
# zaehlen und einen eigenen Nachschub rechnen) waere eine ZWEITE Rechnung
# neben einer vorhandenen gewesen. Das MATERIAL nach Pech rechnet MoMa seit
# emm1381/emm1383 (`_inv_rest_esi`): Rest = max(Plan - gefahrene Versuche,
# Karte - schwebende), die Karte = Plan-Runs minus eigene T2-Kopien;
# gekauft wird gegen den echten Bestand MIT Abzug der Reservierungen
# anderer Plaene (`_bd_echter_bestand`). Materialien-Reiter, Einkaufsliste
# und "T1 copies needed" lesen diese eine Zahl.
#
# DIE LUECKE, NACHGESTELLT MIT DEN PRODUKTFUNKTIONEN: Plan 58 Versuche, alle
# gefahren und laengst abgeliefert, Pech - die Karte will noch 7.
# `inv_rest_versuche` -> 7 Versuche Material. Der Run planner aber zaehlte
# JEDEN seit dem Einfrieren gelieferten Job gegen die Zeilen der Karte: die
# neue Zeile "7 Runs" stand als ABGELIEFERT da (gruen, Knoepfe gesperrt) -
# zwei Stellen sagten Gegenteiliges ueber dieselben 7 Versuche (Regel 10).
#
# JETZT: je Blaupause duerfen ESI-Jobs in den Zeilen nur so viele Runs
# decken, wie NICHT mehr zu starten sind - Zeilen-Runs minus Rest aus
# DERSELBEN Rechnung. Gestrichen werden zuerst die AELTESTEN gelieferten
# Jobs (ihre Kopien stecken schon in der Karte). Kopieren: offen ist, was
# die noch zu startenden Versuche an T1-Runs brauchen und der Vorrat aus
# den Kopierjobs dieses Plans (kopiert minus von Versuchen verbraucht)
# nicht hergibt. NUR ANZEIGE - an keiner Mengenrechnung aendert sich etwas.
def science_topf_summe(topf, je_job=1):
    """Runs, die im Topf (noch) liegen; ein Job ohne bekannte Runs zaehlt
    wie `je_job` (dieselbe Regel wie in `science_nehmen`). Rein."""
    summe = 0
    for e in (topf or ()):
        if "rest" not in e:
            e["rest"] = (int(e["runs"]) if e["runs"] is not None
                         else max(1, int(je_job or 1)))
        summe += max(0, int(e["rest"]))
    return summe


def science_deckel(topf, erlaubt, je_job=1):
    """Kuerzt den Topf auf `erlaubt` Runs und gibt zurueck, wie viele
    gestrichen wurden. Gestrichen wird in dieser Folge: die AELTESTEN
    abgelieferten Jobs (frueher Start zuerst), dann abholbereite, dann
    laufende (spaet endende zuerst) - was gerade laeuft, bleibt am laengsten
    stehen. `erlaubt` None = kein Deckel. Rein."""
    gesamt = science_topf_summe(topf, je_job)
    if erlaubt is None:
        return 0
    try:
        weg = gesamt - max(0, int(erlaubt))
    except (TypeError, ValueError):
        return 0
    if weg <= 0:
        return 0
    reihe = (sorted((e for e in topf if e["art"] == "del"),
                    key=lambda e: e.get("start") or "")
             + sorted((e for e in topf if e["art"] == "ready"),
                      key=lambda e: e["ende"])
             + sorted((e for e in topf if e["art"] == "run"),
                      key=lambda e: e["ende"], reverse=True))
    gestrichen = 0
    for e in reihe:
        if weg <= 0:
            break
        n = min(max(0, int(e["rest"])), weg)
        e["rest"] -= n
        weg -= n
        gestrichen += n
    return gestrichen


# ---------------------------------------------------------------------------
# REST-RUNS: ZUSAMMENFASSEN UND AUF FREIE SLOTS LEGEN (emm1566)
#
# NUTZER 23.12.2026 (Run planner, Plan "All 4 Mainfaction Ships": 102 Rest-
# Runs Ceramic Powder standen als "3x 10 + 8x 9" da, 2 Rest-Runs Sulfuric
# Acid als "2x 1"): "es darf schon an freie slots gegeben werden (weil
# aktuell laufende jobs besetzen ja slots ... also falls jetzt freie slots
# da sind darf verteilt werden, es darf auch zusammengefasst werden die
# Runs/jobs aber nur solange sie nicht die aktuelle gesammtzeit der
# Reactions der anderen ueberschreiten." - und, auf meinen Einwand, das
# Material liege beim Charakter: "Wo das material herkommt ist egal, alle
# charaktere teilen sich einen Hangar" - "Ja, bauen".
#
# GEMESSEN: `_bp_teile` teilt den REST einer Zeile ueber die URSPRUENGLICH
# geplante Job-Zahl (divmod) - 102 Runs ueber 11 geplante Jobs, obwohl 10
# der 11 Slots laengst mit den gestarteten Jobs belegt sind.
JOB_KLASSEN = {1: "mfg", 9: "react", 11: "react",
               3: "science", 4: "science", 5: "science", 7: "science",
               8: "science"}


def slots_belegt(jobs_alle):
    """{Charaktername: {"mfg": n, "react": n, "science": n}} aus den Jobs,
    die EVE meldet (`_bd_active_jobs_alle`): laufend und pausiert. FERTIGE
    zaehlen nicht (emm1885): er holt sie ab und startet sofort neu - bis EVE
    das Abholen meldet, vergehen Minuten. Jede job_id einmal. Rein."""
    aus, gesehen = {}, set()
    for js in (jobs_alle or {}).values():
        for j in (js or ()):
            try:
                kl = JOB_KLASSEN.get(int(j.get("activity_id") or 0))
            except (AttributeError, TypeError, ValueError):
                continue
            if (kl is None or not j.get("char")
                    or j.get("status") not in ("active", "paused")):
                continue
            jid = j.get("job_id")
            if jid is not None:
                if jid in gesehen:
                    continue
                gesehen.add(jid)
            # (emm1572) ein Corp-Job belegt den Slot dessen, der ihn
            # gestartet hat ("installer"), nicht einen der Corp.
            d = aus.setdefault(j.get("installer") or j["char"],
                               {"mfg": 0, "react": 0, "science": 0})
            d[kl] += 1
    return aus


def laengster_lauf(jobs_alle, klasse, tids, iso_ts, jetzt):
    """Sekunden, die der LAENGSTE noch laufende Job dieser Klasse unter den
    Items `tids` (die Items des Plans) noch braucht - 0, wenn keiner
    laeuft. Das ist die Zeitgrenze fuers Zusammenfassen: ein neuer Job, der
    vorher fertig ist, verlaengert die Stufe nicht. Rein."""
    best = 0.0
    for t in (tids or ()):
        for j in ((jobs_alle or {}).get(t) or ()):
            try:
                if (JOB_KLASSEN.get(int(j.get("activity_id") or 0)) != klasse
                        or j.get("status") not in ("active", "paused")):
                    continue
            except (AttributeError, TypeError, ValueError):
                continue
            ende = iso_ts(j.get("end_date"))
            if ende is not None:
                best = max(best, float(ende) - float(jetzt))
    return max(0.0, best)


def rest_jobs(rest, geplante_jobs, sek_je_run, zeit_grenze):
    """IN WIE VIELE JOBS DER REST EINER ZEILE GEHT. Rein.

      * so WENIGE wie moeglich, solange keiner laenger laeuft als
        `zeit_grenze` Sekunden (n = ceil(Rest x Zeit je Run / Grenze));
      * nie mehr, als der Planer der Zeile gegeben hat, nie mehr als Runs.

    FREIE SLOTS ZAEHLEN NICHT (emm1885, ersetzt den Deckel aus emm1566).
    Nutzer 30.12.2026 zu "Elrasier 1x 1229 runs" (71 Tage statt 11 Jobs zu
    6,5 Tagen, weil 10 fertige Jobs noch nicht abgeholt waren): "der
    runplaner soll doch die belegten Slots nicht beachten ... wenn ich jobs
    abliefere, dann will ich direkt die neuen starten nicht warten bis MoMa
    von ESI mitgeteilt bekommt dass die Jobs abgegeben wurden".
    Fehlt die Zeit je Run oder die Grenze, bleibt die geplante Job-Zahl."""
    import math
    try:
        r = max(0, int(rest or 0))
        gp = max(1, int(geplante_jobs or 1))
    except (TypeError, ValueError):
        return 1
    if r < 1:
        return 1
    n = ober = min(gp, r)
    try:
        sek, grenze = float(sek_je_run or 0), float(zeit_grenze or 0)
    except (TypeError, ValueError):
        sek, grenze = 0.0, 0.0
    if sek > 0 and grenze > 0:
        n = int(math.ceil(r * sek / grenze - 1e-9))
    return max(1, min(n, ober))


# ---------------------------------------------------------------------------
# EINE ZEILE, AN DER GEARBEITET WIRD, BLEIBT UNVERAENDERT (emm1569)
#
# NUTZER 23.12.2026 (28 Charaktere, mehrere Bildschirme): "besser waere, wenn
# der Runplanner einfach so bleibt wie er ist, keine zahlen aendert ... die
# Job abrufe, wenn die einfach runs aendern waehrend ich am bauen bin, das
# kommt schief, egal welche warnung da steht, da passieren menschliche
# fehler" - "vergleichen was gestartet ist und was nicht ist fast nicht
# moeglich bei 28 charakteren" - "oder er aendert (falls noetig) die runs
# erst am schluss ... schaut nochmal drueber ob keine fehler sind" -
# "mittem im job ablauf irgendwas zu aendern oder eine kleine Warnung und
# selber anfangen zusammen zu zaehlen, ist keine Option".
#
# REGEL: solange an einem Item gearbeitet wird, zeigt seine Zeile den
# Stand vom BEGINN dieser Arbeit - unveraendert, egal was die Abrufe in der
# Zwischenzeit melden. "Arbeit" = eine Kette von Job-Starts (laut EVE) und
# Klicks auf eine Zahl der Zeile, in der nie mehr als `ZEILE_RUHE_S`
# zwischen zwei Ereignissen liegen und deren juengstes weniger als
# `ZEILE_RUHE_S` her ist. Was VOR dem Beginn dieser Kette gestartet wurde,
# gilt als erledigt (eine nach einer Pause fortgesetzte Zeile zeigt also
# "2x 98 + 4x 97" und nicht wieder alle zehn Jobs); was SEITDEM gestartet
# wurde, veraendert die Zeile nicht. Erst wenn eine Stunde Ruhe ist, schaut
# MoMa nach: passen die Jobs zum Plan, bleiben die uebrigen geplanten
# Groessen stehen (emm1568), sonst steht der Rest als ein Stueck da
# (emm1566). Eine GANZ gedeckte Zeile bekommt ihren Punkt wie bisher sofort
# - dabei aendert sich keine Zahl.
ZEILE_RUHE_S = 3600


def arbeits_beginn(zeiten, jetzt, ruhe=ZEILE_RUHE_S):
    """Seit wann wird an diesem Item gearbeitet - oder None, wenn dort Ruhe
    ist. `zeiten` = Epochensekunden der Job-Starts, die EVE fuer das Item
    meldet, und des letzten Klicks auf eine Zahl der Zeile (None erlaubt).
    Vom juengsten Ereignis aus rueckwaerts: solange der Abstand zum
    naechstaelteren kleiner als `ruhe` ist, gehoert es zur selben Arbeit.
    Liegt das juengste `ruhe` oder laenger zurueck: None. Rein."""
    werte = []
    for x in (zeiten or ()):
        try:
            if x is not None:
                werte.append(float(x))
        except (TypeError, ValueError):
            continue
    if not werte:
        return None
    werte.sort(reverse=True)
    if float(jetzt) - werte[0] >= float(ruhe):
        return None
    beginn = werte[0]
    for w in werte[1:]:
        if beginn - w < float(ruhe):
            beginn = w
        else:
            break
    return beginn


def rest_teile_fest(plan_teile, job_runs, gedeckt):
    """DIE GEPLANTEN JOB-GROESSEN BLEIBEN, NUR DIE ANZAHL SINKT (emm1568).

    NUTZER 23.12.2026, nachdem bei vier Reaktionen je ein Job die kleinere
    von zwei fast gleichen Zahlen trug: "es kann sich veraendern waehrend
    ich tippe?" - "ja daran wirds gelegen haben waehrend ich an den
    reactions gearbeitet habe hat sich der Plan mehrmals ESI abruf geholt
    ... gibts evt eine bessere Loesung?" - "testest du das durch bevor du
    es baust bitte, wir muessen sicher gehen" - "Ja, einbauen".

    GEMESSEN: der Plan holt alle 10 Minuten Jobs und Bestand. Sah ein Abruf
    erst einen Teil der gerade gestarteten Jobs, teilte `_bp_teile` den Rest
    neu - bei "6x 98 + 4x 97" standen nach vier gestarteten 98ern
    "4x 59 + 6x 58" da.

    `plan_teile` = die geplanten Jobs der Zeile (Runs je Job), `job_runs` =
    Runs der Jobs dieses Items, die EVE meldet, `gedeckt` = Runs, die der
    Zeile schon angerechnet sind. Gesucht wird eine Auswahl geplanter Teile,
    die zusammen GENAU `gedeckt` ergibt und fuer die es je einen Job mit
    derselben Run-Zahl gibt (moeglichst viele grosse zuerst). Gibt es sie,
    bleiben die uebrigen geplanten Teile stehen: "2x 98 + 4x 97". Gibt es
    sie nicht (ein Job traegt eine andere Zahl), None - dann zeigt der Run
    planner den Rest als ein Stueck (`rest_jobs`).

    VOR DEM EINBAU GETESTET (Probe ausserhalb des Produkts): 20'000
    simulierte Ablaeufe / 196'065 Schritte mit Abrufen mitten im Starten -
    ohne Verklicker stimmte die Summe am Ende immer, nie eine fremde Zahl,
    immer die richtige Anzahl; mit Verklickern nannte die Anzeige nach
    jedem Abruf exakt den wahren Rest. Rein."""
    import collections
    try:
        teile = [int(x) for x in (plan_teile or ())]
        g = int(gedeckt)
    except (TypeError, ValueError):
        return None
    if not teile or g < 0 or g > sum(teile):
        return None
    if g == 0:
        return sorted(teile, reverse=True)
    plan = collections.Counter(teile)
    jobs = collections.Counter()
    for r in (job_runs or ()):
        try:
            if int(r) > 0:
                jobs[int(r)] += 1
        except (TypeError, ValueError):
            continue
    groessen = sorted(plan, reverse=True)
    wahl = {}

    def suche(i, rest):
        if rest == 0:
            return True
        if i >= len(groessen):
            return False
        gr = groessen[i]
        hoechstens = min(plan[gr], jobs.get(gr, 0), rest // gr)
        for n in range(hoechstens, -1, -1):
            wahl[gr] = n
            if suche(i + 1, rest - n * gr):
                return True
        wahl[gr] = 0
        return False
    if not suche(0, g):
        return None
    offen = []
    for gr in groessen:
        offen += [gr] * (plan[gr] - wahl.get(gr, 0))
    return offen


def slot_hinweis(frei_je_char, eigener, naechste):
    """WER KANN DEN REST STARTEN, wenn der Charakter der Zeile keinen Slot
    frei hat? `frei_je_char` = [(Name, freie Slots)] der fuer die Stufe
    angekreuzten Charaktere, `naechste` = [(Name, Sekunden bis ein Slot
    frei wird)]. -> ("other", Name, freie Slots) | ("wait", Name,
    Sekunden) | None (der eigene Charakter hat selbst einen frei, oder es
    ist nichts bekannt). Der mit den MEISTEN freien Slots zuerst
    (Gleichstand: Name). Rein."""
    frei = {n: int(k or 0) for n, k in (frei_je_char or ())}
    if frei.get(eigener, 0) > 0:
        return None
    andere = sorted(((k, n) for n, k in frei.items()
                     if n != eigener and k > 0), key=lambda x: (-x[0], x[1]))
    if andere:
        return ("other", andere[0][1], andere[0][0])
    wart = sorted(((float(s), n) for n, s in (naechste or ())
                   if s is not None), key=lambda x: (x[0], x[1]))
    if wart:
        return ("wait", wart[0][1], max(0.0, wart[0][0]))
    return None


def science_reserve_fuellen(topf, erlaubt, offen, je_job=1):
    """DIE RUNDUNGS-RESERVE DER ZEILEN FUELLEN (emm1564) - und zurueckgeben,
    wie viele Runs dazukamen.

    GEMESSEN IN DER SIMULATION (3'000 Ablaeufe ueber die Produktfunktionen,
    19'847 Schritte): in 3'199 Schritten blieb eine Zeile offen, obwohl
    NICHTS mehr zu starten war. Die Zeilen-Runs liegen durch das Aufrunden
    auf ganze Kopien ueber den Versuchen der Karte (20 Versuche -> 21
    Zeilen-Runs); startet er genau die 20, stand "20/21 runs - 1 open" da,
    bis die Kopien in EVEs Liste erschienen.

    Ist nichts mehr zu starten (`offen` == 0), gilt die ganze Zeile als
    gedeckt: was die Jobs im Topf nicht hergeben, kommt als Reserve-Eintrag
    dazu. Mit `offen` > 0 passiert nichts - dann fehlt wirklich etwas. Die
    Reserve ist nie groesser als der Rundungs-Rest, weil die laufenden Jobs
    die Versuche der Karte schon decken (sonst waere `offen` > 0). Rein."""
    try:
        if int(offen or 0) != 0:
            return 0
        fehl = int(erlaubt or 0) - science_topf_summe(topf, je_job)
    except (TypeError, ValueError):
        return 0
    if fehl <= 0:
        return 0
    topf.insert(0, {"art": "del", "char": None, "char_id": None,
                    "runs": fehl, "rest": fehl, "job": {}, "ende": "",
                    "start": "", "reserve": True})
    return fehl


def science_erlaubt(zeilen_runs, rest):
    """Runs, die ESI-Jobs in den INVENTION-Zeilen EINER Blaupause decken
    duerfen = Zeilen-Runs minus die Versuche, die noch zu STARTEN sind
    (`inv_rest_versuche`). None bei Unlesbarem. Rein. (Kopieren: s.
    `kopier_lage`, emm1560.)"""
    try:
        z, r = max(0, int(zeilen_runs or 0)), max(0, int(rest or 0))
    except (TypeError, ValueError):
        return None
    return max(0, z - r)


def kopier_lage(zeilen_runs, rest, besitz, frisch=0):
    """KOPIER-ZEILEN EINES T1-ORIGINALS: (fest gedeckt, fehlt) in Runs
    (emm1560). NUTZER 23.12.2026: "Es kann sein dass ich manchmal nicht
    exakt die richtigen kopien habe ... dann nehme ich viele kleine
    einzelne um auf die 60 Runs zu kommen."

    `rest` = Invention-Versuche, die noch zu STARTEN sind (je einer braucht
    einen Run einer T1-Kopie); `besitz` = Runs der eigenen FREIEN T1-Kopien
    (`t1_kopien_frei`), `frisch` = Runs gerade abgeholter Kopien, die EVEs
    Liste noch nicht zeigt (`kopien_frisch_geliefert`) - DIESELBE Zaehlung
    wie die Liste "T1 copies needed" (Regel 9). `fehlt` muss noch kopiert
    werden (laufende Kopierjobs decken es als "laeuft"); der Rest der
    Zeilen-Runs ist gedeckt - die Kopien sind da, oder ihre Versuche sind
    schon gestartet. Rein."""
    try:
        z = max(0, int(zeilen_runs or 0))
        fehlt = max(0, int(rest or 0) - max(0, int(besitz or 0))
                    - max(0, int(frisch or 0)))
    except (TypeError, ValueError):
        return (0, 0)
    fehlt = min(z, fehlt)
    return (z - fehlt, fehlt)


def inv_karte_aktuell(geliefert, bp, seit_ts, stand_fn, ts_fn):
    """KANN DIE KARTE DIE KOPIEN SCHON KENNEN? True, wenn die Blaupausen-
    Liste des Empfaengers JEDEN seit dem Einfrieren abgelieferten
    Invention-Job dieser Blaupause schon enthalten kann (Datenstand der
    Liste `stand_fn(job)` juenger als `completed_date` - derselbe Beleg wie
    in `kopien_frisch_geliefert`, emm1522). Unbekannter Stand, unlesbares
    Datum oder ein juengerer Job: False - dann bleibt der Run planner bei
    der alten Zaehlung, statt fertige Versuche wieder als offen zu zeigen
    (Regel 1: "wir wissen es nicht" ist nicht "es fehlt"). Rein."""
    try:
        seit, _bp = float(seit_ts), int(bp)
    except (TypeError, ValueError):
        return False
    for j in (geliefert or ()):
        try:
            if (int(j.get("activity_id") or 0) != 8
                    or int(j.get("product_type_id") or 0) != _bp):
                continue
        except (AttributeError, TypeError, ValueError):
            continue
        ts = ts_fn(j.get("start_date"))
        if ts is None or float(ts) < seit:
            continue
        fertig, stand = ts_fn(j.get("completed_date")), stand_fn(j)
        if fertig is None or stand is None:
            return False
        # (emm1557) ein Job, den die Liste noch nicht zeigt, ist kein
        # Hindernis, wenn ESI seine Erfolge nennt - die Rest-Rechnung
        # zaehlt sie dann selbst (`inv_frische_lage`).
        if (float(stand) <= float(fertig)
                and j.get("successful_runs") is None):
            return False
    return True


def kopier_job_fremd(jobs, act, cname, job_runs, runs_je_kopie, verbraucht=None):
    """Ein Job EINES ANDEREN Charakters, der exakt zu dieser Zeile passt:
    gleiche Aktivitaet, gleiche Job-Runs (`runs`) UND gleiche Runs je Kopie
    (`licensed_runs`). `jobs` = ESI-Jobs dieser Blaupause (Eintraege mit
    char/status/runs/licensed_runs/job_id), `verbraucht` = job_ids, die schon
    einer Zeile gehoeren. -> ("run"|"done", Charaktername, job_id) oder None.
    Fehlt eine der beiden Zahlen im Job (alter Stand ohne `licensed_runs`),
    passt er NICHT - lieber kein Punkt als ein geratener."""
    try:
        soll = (int(job_runs), int(runs_je_kopie))
    except (TypeError, ValueError):
        return None
    if soll[0] <= 0 or soll[1] <= 0:
        return None
    weg = verbraucht if verbraucht is not None else set()
    for j in (jobs or []):
        try:
            if int(j.get("activity_id") or 0) != int(act):
                continue
            ist = (int(j.get("runs") or 0), int(j.get("licensed_runs") or 0))
        except (TypeError, ValueError):
            continue
        if not j.get("char") or j.get("char") == cname or ist != soll:
            continue
        if j.get("job_id") is not None and j.get("job_id") in weg:
            continue
        if j.get("status") == "ready":
            return ("done", j.get("char"), j.get("job_id"))
        if j.get("status") in ("active", "paused"):
            return ("run", j.get("char"), j.get("job_id"))
    return None


# ---------------------------------------------------------------------------
# REGLER JE STUFE IM RUN PLANNER (emm1171). Nutzer 01./02.12.2026: "ich will
# die einstellung im Runplaner wieder ... kein Dropdown wo man Tage angeben
# kann sondern ein Regler zum ziehen pro Fuel / Component / Reactions ...
# startet bei links (Schnell), zieht man ihn nach rechts werden die jobs so
# verteilt dass es laenger dauert" und "wenn ich mehr Zeit investieren will
# braucht es auch automatisch weniger charaktere (bevorzugt high Skill)".
# Der Planer kann das laengst (`schedule_build(stage_ziel=...)`): mit einer
# Zieldauer fasst er Runs auf weniger Slots zusammen und fuellt den
# schnellsten Charakter zuerst (nachgestellt: 15 Jobs / 3 Charaktere -> 4
# Jobs / 1 Charakter). Der Regler ist nur die Bedienung dazu.
# ---------------------------------------------------------------------------
REGLER_STUFEN = ("fuel", "unrefined", "reaction_1", "reaction_2",
                 "component", "end")


def regler_bereinigen(regler):
    """{stufe: 1..100} - nur bekannte Stufen, nur Werte ueber 0 (0 = links =
    so schnell wie moeglich, wird nicht gespeichert)."""
    out = {}
    for k, v in (regler or {}).items() if isinstance(regler, dict) else ():
        try:
            n = int(v or 0)
        except (TypeError, ValueError):
            continue
        if str(k) in REGLER_STUFEN and n > 0:
            out[str(k)] = min(100, n)
    return out


def regler_ziel_sekunden(regler, min_zeiten, max_zeiten):
    """Reglerstellung -> {stufe: Zieldauer in Sekunden} fuer
    `schedule_build(stage_ziel=...)`. Linear zwischen der Mindestdauer
    (links) und der laengsten sinnvollen Dauer (rechts). Stufen ohne
    Spielraum (max <= min) oder mit Regler links fehlen im Ergebnis."""
    out = {}
    for st, pct in regler_bereinigen(regler).items():
        try:
            lo = float((min_zeiten or {}).get(st) or 0)
            hi = float((max_zeiten or {}).get(st) or 0)
        except (TypeError, ValueError):
            continue
        if lo <= 0 or hi <= lo:
            continue
        out[st] = lo + (hi - lo) * pct / 100.0
    return out


def regler_vorschau(planen, regler, grenzen, copy_s=0, inv_s=0):
    """WAS WUERDE DIESE REGLERSTELLUNG ERGEBEN? (emm1172, Nutzer 02.12.2026:
    "wichtig ist, das ich waehrend dem ziehen die gesammtdauer sehen kann,
    damit ich weiss wann ich loslassen muss"). Rechnet den Plan mit der
    Stellung `regler` {stufe: 0..100} durch, OHNE etwas zu zeichnen.

    `planen(stage_ziel)` -> Ergebnis von `schedule_build` (der Run planner
    reicht seine eigenen Eingaben herein - dieselbe Rechnung wie beim
    Loslassen, Regel 8a), `grenzen` = (min_zeiten, max_zeiten).
    -> {"gesamt": Sekunden MIT Copying/Invention (`plan_gesamtzeit`),
        "stufen": {stufe: Sekunden}, "chars": Zahl der Charaktere mit Jobs,
        "jobs": Zahl der Jobs} oder None, wenn nicht rechenbar."""
    try:
        lo, hi = grenzen
        res = planen(regler_ziel_sekunden(regler, lo, hi))
        stt = dict(res.get("stage_times") or {})
        end = float(stt.get("end") or 0)
        gesamt, _ = plan_gesamtzeit(
            max(0.0, float(res.get("total_seconds") or 0) - end), end,
            copy_s, inv_s)
        zu = res.get("assignments") or []
        return {"gesamt": float(gesamt), "stufen": stt,
                "chars": len({a.get("char_id") for a in zu}),
                "jobs": sum(int(a.get("jobs") or 1) for a in zu)}
    except Exception:
        return None


def je_job_regel(settings, runs_cap=None):
    """EINGABE FUER DIE MENGE JE JOB (emm1177): wie viele Jobs kann ein Item
    hoechstens werden? Fertigung = Fertigungs-Slots aller Charaktere mit
    Komponenten- ODER Endprodukt-Rolle, Reaktion = Reaktions-Slots aller
    Reaktions-Charaktere (Slots laut "Load skills"; unbekannt = 1).
    BEWUSST DAS MAXIMUM, nicht die Zuteilung des Run planners: so haengt die
    Menge nicht an der Reglerstellung. -> opts["je_job"] fuer
    `industry.production_plan`."""
    s = settings or {}
    slots = s.get("bau_char_slots") or {}

    def _liste(ids, idx):
        aus = []
        for c in ids:
            try:
                aus.append(max(1, int((slots.get(str(c)) or [1, 1])[idx] or 1)))
            except (TypeError, ValueError, IndexError):
                aus.append(1)
        return aus

    def _summe(ids, idx):
        return sum(_liste(ids, idx))
    mfg = set(s.get("bau_build_chars") or []) | set(s.get("bau_end_chars") or [])
    rea = set(s.get("bau_reaction_chars") or [])
    # FERTIGUNG: HOECHSTENS 2 x DER GROESSTE CHARAKTER (emm1190, Nutzer
    # 02.12.2026 zur Reserve: "164 mio das ist genau 1x Frachtservice").
    # GEMESSEN im Planer (`schedule_build`, `max_reasonable = 2 *
    # max_char_slots`): ein Bauteil ohne Runs-Deckel bekommt nie mehr
    # Slots - die Reserve fuer ALLE Slots aller Charaktere war zu gross.
    # Reaktionen duerfen alle Reaktions-Slots nutzen (emm627), Kopien-Items
    # laufen ueber `runs_cap`, Endprodukte ueber ihre Runs.
    _ml1190 = _liste(mfg, 0)
    _mfg1190 = min(sum(_ml1190), 2 * max(_ml1190)) if _ml1190 else 0
    return {"jobs": {1: _mfg1190, 11: _summe(rea, 1)},
            "runs_cap": {int(k): int(v) for k, v in (runs_cap or {}).items()
                         if v}}


def je_job_vergleich(plan_alt, plan_neu, preis_fn):
    """WAS WUERDE DIE MENGE JE JOB AENDERN? (emm1177) Zwei Plaene aus
    `production_plan` - heutige Regel und je Job - nebeneinander. Reine
    Auskunft, nichts wird uebernommen.
    -> {"zeilen": [(tid, heute, neu, weniger, isk)] (groesster Betrag
    zuerst, nur geaenderte Rohmaterialien - Kauf UND aus Bestand gedeckt),
    "isk": Kosten heute - neu,
    "kosten_alt", "kosten_neu", "runs_weniger": gesparte Bau-Runs}."""
    # BEDARF = KAUF + AUS BESTAND (emm1184, Nutzer-Bild 02.12.2026: "209 Mio
    # weniger (0 materials)" bei leerer Tabelle). Im Plan mit Bestand deckt
    # der Bestand alles - `buy` ist in BEIDEN Rechnungen leer, der
    # Unterschied steckt in `stock_used`. Verglichen wird, was der Plan an
    # Rohmaterial BRAUCHT, egal woher es kommt.
    def _bedarf(plan):
        out = {}
        for _feld in ("buy", "stock_used"):
            for _t, _q in ((plan or {}).get(_feld) or {}).items():
                try:
                    out[int(_t)] = out.get(int(_t), 0) + int(_q or 0)
                except (TypeError, ValueError):
                    continue
        return out
    a = _bedarf(plan_alt)
    n = _bedarf(plan_neu)
    zeilen = []
    for tid in set(a) | set(n):
        qa, qn = int(a.get(tid) or 0), int(n.get(tid) or 0)
        if qa == qn:
            continue
        try:
            p = float(preis_fn(tid) or 0)
        except Exception:
            p = 0.0
        zeilen.append((tid, qa, qn, qa - qn, (qa - qn) * p))
    zeilen.sort(key=lambda z: (-z[4], z[0]))
    ka = float((plan_alt or {}).get("total_cost") or 0)
    kn = float((plan_neu or {}).get("total_cost") or 0)
    ra = (plan_alt or {}).get("build_runs") or {}
    rn = (plan_neu or {}).get("build_runs") or {}
    return {"zeilen": zeilen, "isk": ka - kn, "kosten_alt": ka,
            "kosten_neu": kn,
            "runs_weniger": int(sum(ra.values()) - sum(rn.values()))}


# "inv_ganz" (emm1858): Invention mit ganzen Blaupausen je Charakter - gilt
# wie die Reihe nur, solange beim Verteilen noch kein Haken gesetzt war.
# "bau_ganz" (emm1872): Fuel, Reaktionen, Bauteile und Endprodukte halten
# gleiche Jobs beim selben Charakter (`bau_ganz_stufen`).
SCIENCE_STUFEN = ("copy", "inv", "inv_ganz", "bau_ganz")


def bau_ganz_stufen(eingefroren, gemerkt):
    """Fuer welche Bau-Stufen gilt "gleiche Jobs beim selben Charakter"?
    (emm1872) Alle - ausser der Plan ist EINGEFROREN und wurde noch nach der
    alten Regel verteilt: dort laufen Jobs, und ein eingefrorener Plan
    verteilt nie von selbst neu (Nutzer 25.12.2026: "redistribute reicht").
    `gemerkt` = die Marken des Plans (`science_schnell`). Rein."""
    from ..industry import BAU_STUFEN
    return (BAU_STUFEN if not eingefroren or "bau_ganz" in (gemerkt or ())
            else ())


def _inv_ids1487(wert):
    aus = []
    for x in (wert or []):
        try:
            x = int(x)
        except (TypeError, ValueError):
            continue
        if x not in aus:
            aus.append(x)
    return aus


def inv_karte_offen(bp_id, zu, auf, anzahl):
    """STARTET DIE INVENTION-KARTE DIESER BLAUPAUSE OFFEN? (emm1487, Nutzer
    18.12.2026: "invention standardmaessig bitte alle invention Karten
    zugeklappt machen ab mehr als 1 Invention karte".)

    Was der Nutzer selbst auf- oder zugeklappt hat, gilt (`auf` / `zu` =
    die gemerkten Blaupausen-IDs). Sonst: EINE Karte allein steht offen,
    mehrere stehen zu. Rein."""
    try:
        bp = int(bp_id)
    except (TypeError, ValueError):
        return True
    if bp in _inv_ids1487(zu):
        return False
    if bp in _inv_ids1487(auf):
        return True
    try:
        return int(anzahl or 0) <= 1
    except (TypeError, ValueError):
        return True


def inv_klapp_merken(bp_id, offen, zu, auf):
    """Den Klick auf den Pfeil einer Invention-Karte merken: die Blaupause
    steht danach in GENAU EINER der beiden Listen. -> (zu, auf). Rein."""
    bp = int(bp_id)
    zu = [x for x in _inv_ids1487(zu) if x != bp]
    auf = [x for x in _inv_ids1487(auf) if x != bp]
    (auf if offen else zu).append(bp)
    return zu, auf


def science_reihe(haken_da, gemerkt):
    """GILT IN DIESER SCIENCE-STUFE "SCHNELLSTER ZUERST"? (emm1180, Nutzer
    02.12.2026: "ploetzlich ... verstellt mir alle meine Runs in Invention",
    dann "Ja, gleich lassen"). NACHGESTELLT: emm1162 reihte nur OHNE Haken
    neu - der ERSTE Haken schaltete auf die alte Reihe zurueck und wuerfelte
    die ganze Stufe um.
    Jetzt: ohne Haken immer schnell zuerst (und der Plan MERKT sich das);
    mit Haken gilt, was gemerkt ist. Ein alter Plan, der seine Haken unter
    der alten Reihe bekam, hat nichts gemerkt und bleibt bei ihr - seine
    Haken-Schluessel tragen den Charakter."""
    return True if not haken_da else bool(gemerkt)


def science_reihe_bereinigen(wert):
    """Gemerkte Stufen als sortierte Liste, nur bekannte Namen."""
    try:
        return sorted({str(x) for x in (wert or [])
                       if str(x) in SCIENCE_STUFEN})
    except TypeError:
        return []


def te_je_blaupause(rows, product_to_bp, struktur=1.0):
    """{Produkt: Zeitfaktor} aus der TE der EIGENEN Blaupausen (emm1623) -
    die schlechteste Kopie zaehlt, wie bei der ME (`_bp_me_map`). Nur
    Fertigung: Reaktionsformeln haben keine TE. Ohne bekannte TE kein
    Eintrag (dann gilt der Struktur-Faktor allein). Rein."""
    te = {}
    for b in (rows or []):
        try:
            _bp, _w = int(b.get("type_id")), float(b.get("time_efficiency"))
        except (TypeError, ValueError, AttributeError):
            continue
        te[_bp] = min(te.get(_bp, _w), _w)
    aus = {}
    for _t, _b in (product_to_bp or {}).items():
        try:
            if int(_b[1]) == 1 and int(_b[0]) in te:
                aus[int(_t)] = max(0.02, (1.0 - te[int(_b[0])] / 100.0)
                                   * float(struktur or 1.0))
        except (TypeError, ValueError, IndexError):
            continue
    return aus


def je_job_t1(caps, product_to_bp, invention_for_bpc):
    """BAUTEILE, DEREN KOPIEN FUERS ERFINDEN GEBRAUCHT WERDEN (emm1618).
    Fuer sie laesst der Run planner den Kopien-Deckel fallen (emm1113), die
    Mengenregel behielt ihn: GEMESSEN an 200 Thrasher (8 Originale + 1 Kopie
    a 200 Runs) rechnete sie mit EINEM Job, der Planer startet acht - bis zu
    7 Stueck je Zutat zu wenig, der letzte Job startet nicht (Regel 3). Ob
    der Plan wirklich erfindet, steht beim Rechnen noch nicht fest; deshalb
    gilt fuer sie der groessere der beiden Werte (`je_job_jobs`).
    -> sortierte Liste der Produkte aus `caps`. Rein."""
    t1 = set()
    for _inv in (invention_for_bpc or {}).values():
        try:
            t1.add(int(_inv[0]))
        except (TypeError, ValueError, IndexError, KeyError):
            continue
    aus = []
    for _t in (caps or {}):
        try:
            if int((product_to_bp or {})[_t][0]) in t1:
                aus.append(int(_t))
        except (TypeError, ValueError, IndexError, KeyError):
            continue
    return sorted(aus)


def je_job_caps(owned_bp, product_to_bp):
    """{Produkt: Runs der KLEINSTEN eigenen Kopie} fuer alle Items, von
    deren Blaupause Kopien im Bestand liegen (emm1189). Ein solches Item
    laeuft in ceil(Runs / Runs je Kopie) Jobs - das koennen mehr sein als
    Slots. Rein; ohne Bestand {}.

    AUCH MIT ORIGINAL DANEBEN (emm1254, Befund der Durchsicht 04.12.2026,
    NACHGESTELLT): bis hier galt "liegt ein Original dabei: kein Eintrag".
    Der Run planner deckelt aber seit emm624 JEDEN Job auf die kleinste
    Kopie, auch neben einem Original (`_bpc_runs_by_tid`) - zwei Regeln fuer
    dieselbe Sache. Folge: 384 Runs, 1 Original + 3 Kopien a 10 Runs -> der
    Planer startet 39 Jobs, die Materialrechnung nahm 10 an und kaufte 2'585
    statt der noetigen 2'611 Stueck - 26 zu wenig (Regel 3: ein Job, der
    nicht startet). Jetzt dieselbe Regel wie im Planer; der Plan kauft in
    diesem Fall MEHR."""
    bpo, klein = set(), {}
    for b in (owned_bp or []):
        try:
            _bid = int(b.get("type_id"))
        except (TypeError, ValueError, AttributeError):
            continue
        if b.get("is_bpo"):
            bpo.add(_bid)
            continue
        try:
            _r = int(b.get("runs", 0) or 0)
        except (TypeError, ValueError):
            _r = 0
        if _r >= 1:
            klein[_bid] = min(klein.get(_bid, _r), _r)
    aus = {}
    if not klein:
        return aus
    for _t, _bp in (product_to_bp or {}).items():
        try:
            _b = int(_bp[0])
        except (TypeError, ValueError, IndexError):
            continue
        if _b in klein:
            aus[int(_t)] = klein[_b]
    return aus


SCHNELL_PROBEN = (1, 2, 3, 5, 8)


def planer_schnellste(planen, ziel, min_zeiten, max_zeiten, basis=None,
                      proben=SCHNELL_PROBEN):
    """DER REGLER LINKS IST WIRKLICH "SO SCHNELL WIE MOEGLICH" (emm1192).

    NUTZER 02.12.2026 (Plan "All 4 Mainfaction Ships"): "bei components
    slider runplaner wenn ich nach rechts ziehe wird aus 8T erstmal 5 Tage
    wieso ?" NACHGESTELLT mit seinen gespeicherten Planer-Eingaben: ohne
    Zieldauer plante `schedule_build` die Stufe mit 8,08 Tagen (78 Jobs,
    ein Charakter mit 14 Jobs auf 10 Slots -> zweite Runde hinter einem
    5,5-Tage-Job), mit 1 % Zieldauer 5,83 Tage (76 Jobs). Die Verteilung
    ohne Ziel ist nicht die schnellste, die der Planer kann.

    Deshalb probiert diese Funktion fuer jede Stufe OHNE Reglerstellung ein
    paar kleine Zieldauern (`proben`, Prozent des Spielraums) und nimmt je
    Stufe die mit der KUERZESTEN echten Stufendauer. Stufen mit
    Reglerstellung (`ziel`) bleiben, wie der Nutzer sie will. NIE
    SCHLECHTER als der Lauf ohne Probe: wird die Summe nicht kuerzer,
    bleibt es beim Ausgangslauf.

    `planen(stage_ziel)` -> Ergebnis von `schedule_build`.
    -> (Ergebnis, {stufe: Zieldauer}) - die Karte enthaelt `ziel` plus die
    gefundenen Proben."""
    ziel = dict(ziel or {})
    res0 = basis if basis is not None else planen(ziel or None)
    try:
        st0 = dict(res0.get("stage_times") or {})
        frei = [st for st in REGLER_STUFEN
                if st not in ziel
                and float((min_zeiten or {}).get(st) or 0) > 0
                and float((max_zeiten or {}).get(st) or 0)
                > float((min_zeiten or {}).get(st) or 0) * 1.001]
        if not frei:
            return res0, ziel
        best = {st: (float(st0.get(st) or 0), None) for st in frei}
        for pct in proben:
            z = dict(ziel)
            z.update(regler_ziel_sekunden({st: pct for st in frei},
                                          min_zeiten, max_zeiten))
            r = planen(z)
            stt = r.get("stage_times") or {}
            for st in frei:
                t = float(stt.get(st) or 0)
                if 0 < t < best[st][0] - 1.0 and z.get(st):
                    best[st] = (t, z[st])
        voll = dict(ziel)
        for st, (_t, zv) in best.items():
            if zv:
                voll[st] = zv
        if voll == ziel:
            return res0, ziel
        res1 = planen(voll)
        if (float(res1.get("total_seconds") or 0)
                < float(res0.get("total_seconds") or 0) - 1.0):
            return res1, voll
        return res0, ziel
    except Exception:
        return res0, ziel


INV_PUFFER_S = 86400.0        # 24 h zwischen Kopie fertig und Invention-Start


def inv_jobs_frist(auftraege, slots, frist_s, copy_s=None,
                   puffer_s=INV_PUFFER_S):
    """"Auto-distribute" NACH FRIST (emm1193, Nutzer 02.12.2026): "Reaction
    und Component Gesamtzeit aus dem Runplaner ... dass das Kopieren so lange
    dauert wie es dauert, aber dass man dann 24h Zeit hat zum reagieren und
    DANN Invention moeglichst langsame Slots (fuer weniger arbeit) aber die
    invention Zeit muss kleiner sein als Reaction und Components zusammen ...
    Auf Endprodukte bauen soll man nie warten muessen" - und: "der button
    soll jede invention einzeln einstellen natuerlich".

    JE BLAUPAUSE die WENIGSTEN gleichzeitigen Jobs k, mit denen ihre Kette
        Kopieren(k) + Puffer + ceil(Versuche / k) x Sekunden je Versuch
    die Frist haelt. `frist_s` = wann die Endprodukte starten koennen
    (alles vor der End-Stufe im Run planner). Der Puffer zaehlt nur, wo
    ueberhaupt kopiert wird (Relic-Invention kopiert nicht).

    `auftraege` = [(bp, versuche, sek_je_versuch, hoechstens)] wie bei
    `inv_jobs_verteilen`; `copy_s(bp, k)` -> Sekunden des Kopierjobs.
    -> ({bp: Jobs}, [bp, die die Frist auch mit allen Jobs nicht halten])
    oder (None, [...]), wenn es KEINE Frist gibt (Run planner noch nicht
    gerechnet) oder die Slots dafuer nicht reichen - dann verteilt der
    Aufrufer wie bisher so schnell wie moeglich. Rein."""
    import math
    try:
        frist = float(frist_s or 0)
    except (TypeError, ValueError):
        frist = 0.0
    if frist <= 0:
        return None, []
    out, spaet = {}, []
    for bp, att, sek, cap in (auftraege or []):
        try:
            bp, att, cap = int(bp), int(att or 0), int(cap or 0)
            sek = float(sek or 0)
        except (TypeError, ValueError):
            continue
        if att <= 0:
            continue
        cap = max(1, min(cap or 1, att))
        gefunden = None
        for k in range(1, cap + 1):
            try:
                c = float(copy_s(bp, k) or 0) if copy_s else 0.0
            except Exception:
                c = 0.0
            if (c + (float(puffer_s) if c > 0 else 0.0)
                    + math.ceil(att / k) * sek) <= frist + 1e-6:
                gefunden = k
                break
        if gefunden is None:
            spaet.append(bp)
            out[bp] = cap
        else:
            out[bp] = gefunden
    if not out:
        return None, spaet
    try:
        if int(slots or 0) > 0 and sum(out.values()) > int(slots):
            return None, spaet
    except (TypeError, ValueError):
        pass
    return out, spaet


SCIENCE_VORLAUF_S = 12 * 3600.0     # Copying + Invention fertig, 12 h bevor
#                                     die Endprodukte starten koennen


def inv_jobs_frist_gesamt(auftraege, slots, ziel_s, dauer):
    """"Auto-distribute" NACH FRIST FUER COPYING + INVENTION ZUSAMMEN
    (emm1232, Nutzer 03.12.2026): "ich habe nicht bedacht das Copying und
    inventions beide Science Slots belegen. Deswegen muss man dann in der
    praxis doch immer warten ... man muesste Copying und Inventions
    zusammen nehmen und diese beiden duerfen nicht laenger gehen als Fuel
    Reactions Components minus ... 12 stunden" - und: "reichen die Slots
    nicht, soll moma nicht einfach slots vergeben die nicht da sind, wir
    versuchen dann einfach moeglichst nahe an die Zeit heranzukommen".

    ERSETZT im Fenster `inv_jobs_frist` (emm1193): die pruefte JEDE
    Blaupause fuer sich (Kopieren + 24 h + Invention). Gemessen an seinem
    Plan: alles vor den Endprodukten 12 d 4 h, Copying 5 d 13 h + Invention
    7 d 7 h = 12 d 20 h - 16 h Warten, weil sich die Jobs in den
    Science-Slots stauen.

    `auftraege` = [(bp, versuche, sek_je_versuch, hoechstens)] wie bei
    `inv_jobs_verteilen`; `ziel_s` = so lange duerfen Copying + Invention
    zusammen dauern (der Aufrufer zieht die 12 h ab); `dauer(plan)` ->
    Sekunden, die der RUN PLANNER fuer Copying + Invention mit dieser
    Verteilung rechnet (keine zweite Rechnung hier), oder None.

    GESUCHT: die Verteilung mit den WENIGSTEN Jobs, die das Ziel haelt.
    Kandidaten sind "jede Blaupause so wenige Jobs, dass ihre eigene Kette
    hoechstens L dauert" fuer alle vorkommenden L - von wenigen zu vielen
    Jobs, NIE mehr als `slots` zusammen. Dazu die schnellste Verteilung
    von `inv_jobs_verteilen`. Haelt keine das Ziel, gewinnt die mit der
    kuerzesten Dauer (so nah wie moeglich).
    -> (plan, erreicht, sekunden) oder (None, False, None) ohne Ziel, ohne
    Auftraege oder wenn `dauer` nichts liefert. Rein."""
    import math
    try:
        ziel = float(ziel_s or 0)
    except (TypeError, ValueError):
        ziel = 0.0
    liste = []
    for bp, att, sek, cap in (auftraege or []):
        try:
            att, cap = int(att or 0), int(cap or 0)
            sek = float(sek or 0)
        except (TypeError, ValueError):
            continue
        if att <= 0:
            continue
        _ende1232 = max(1, min(cap or 1, att))     # Regler-Ende
        liste.append((int(bp), att, sek, _ende1232))
    if ziel <= 0 or not liste or dauer is None:
        return None, False, None
    try:
        n_slots = max(int(slots or 0), len(liste))    # je Blaupause mind. 1
    except (TypeError, ValueError):
        n_slots = len(liste)

    def _kette(att, sek, k):
        return math.ceil(att / k) * sek

    def _plan_fuer(grenze):
        p = {}
        for bp, att, sek, cap in liste:
            k = 1
            while k < cap and _kette(att, sek, k) > grenze + 1e-9:
                k += 1
            p[bp] = k
        return p

    grenzen = sorted({_kette(att, sek, k) for bp, att, sek, cap in liste
                      for k in range(1, cap + 1)}, reverse=True)
    plaene = []
    for g in grenzen:                    # von wenigen zu vielen Jobs
        p = _plan_fuer(g)
        if sum(p.values()) > n_slots:
            break                        # ab hier braeuchte es Slots, die es nicht gibt
        if p not in plaene:
            plaene.append(p)
    schnell = inv_jobs_verteilen(auftraege, slots)
    if (schnell and sum(schnell.values()) <= n_slots
            and schnell not in plaene):
        plaene.append(schnell)
    if not plaene:
        return None, False, None
    gemessen = {}

    def _d(i):
        if i not in gemessen:
            try:
                v = dauer(dict(plaene[i]))
                gemessen[i] = None if v is None else float(v)
            except Exception:
                gemessen[i] = None
        return gemessen[i]

    letzter = len(plaene) - 1
    if _d(letzter) is None:
        return None, False, None
    # Haelt die Verteilung mit den MEISTEN Jobs das Ziel nicht (und auch die
    # schnellste nicht), ist es nicht zu halten: so nah wie moeglich.
    _voll = [i for i in {letzter, max(0, letzter - 1)} if _d(i) is not None]
    if all(_d(i) > ziel + 1e-6 for i in _voll):
        bester = min(_voll, key=lambda i: (_d(i), sum(plaene[i].values())))
        return dict(plaene[bester]), False, _d(bester)
    # Sonst: die ERSTE (wenigste Jobs), die das Ziel haelt - Halbierung,
    # die Dauer faellt mit mehr Jobs.
    lo = 0
    hi = min(i for i in _voll if _d(i) <= ziel + 1e-6)
    while lo < hi:
        mid = (lo + hi) // 2
        v = _d(mid)
        if v is not None and v <= ziel + 1e-6:
            hi = mid
        else:
            lo = mid + 1
    return dict(plaene[hi]), True, _d(hi)


def mh_auto_scan_noetig(plan_id, locs, stand):
    """SOLL DER BAUPLAN SEINE KAUF-HUBS BEIM OEFFNEN SELBST SCANNEN? (emm1203,
    Nutzer 02.12.2026: "gespeicherte und gefrorene Plaene, bei denen ich
    einst Multihub aktiviert habe, soll das bitte auch so gespeichert und
    wieder geoeffnet werden, direkter Multihub-Scan erwarte ich").

    Die Orderbuecher werden bewusst nie gespeichert (Preise veralten) und bei
    jedem Oeffnen geleert - bis zum Knopf rechnete der Plan deshalb mit EINEM
    Hub. Ja, wenn: der Plan gespeichert ist (`plan_id`), Kauf-Hubs gelten
    (`locs` = _bd_buy_hub_locs(): Multi-Hub oder Solo-"Buy from") und noch
    kein Buch da ist. Ein NEUER Plan hat nie Kauf-Hubs (Standard aus) - dort
    bleibt es beim Knopf."""
    if plan_id is None or not locs:
        return False
    return not ((stand or {}).get("books"))


def plan_preis_quelle(hub_a, hub_quelle, hat_daten=None):
    """AUS WELCHER PREISLISTE RECHNET EIN BAUPLAN? (emm1194)

    NUTZER 02.12.2026: "seit wann macht All 4 Plan 17B gewinn ? das waren
    vorher noch 5B" - er hatte die Struktur RD-G2R gescannt (2'274 Artikel).
    Bauplan und Plan-Karte lasen `store.get_snapshot()` OHNE Quelle, also
    die ZULETZT GESCANNTE Liste: 26 von 55 Kauf-Materialien hatten dort
    keinen Preis (19,6 von 22,7 Mrd ISK), die Baukosten fielen von 27,8 auf
    18,7 Mrd. Das Portfolio ist seit Sitzung 9 dagegen geschuetzt
    (`get_hub_source`), der Bauplan war es nicht. Seine Antwort auf "aus
    dem Kauf-Hub des Plans?": "ja davon solls kommen".

    Reihenfolge: (1) der Kauf-Hub des Plans - "jita"/"st..."-Schluessel
    oder ("struct", id); (2) der Hub des Hauptfensters (`hub_quelle`).
    Eine Quelle zaehlt nur, wenn sie Daten hat (`hat_daten(quelle)`; ohne
    Pruefer immer). -> Quellen-Schluessel oder None (dann bleibt dem
    Aufrufer nur die zuletzt gescannte Liste). Rein bis auf die
    Schluessel-Aufloesung."""
    from .. import store as _st, hubs as _hb
    kand = None
    try:
        if (isinstance(hub_a, (list, tuple)) and len(hub_a) == 2
                and hub_a[0] == "struct"):
            kand = _st.struct_source(int(hub_a[1]))
        elif isinstance(hub_a, str) and hub_a:
            _h = _hb.nach_schluessel(hub_a)
            if _h is not None:
                kand = _st.hub_source(int(_hb.hub_id_fuer(_h[2], _h[3])))
    except (TypeError, ValueError, IndexError):
        kand = None
    for q in (kand, hub_quelle):
        if not q:
            continue
        try:
            if hat_daten is None or hat_daten(q):
                return q
        except Exception:
            continue
    return None
