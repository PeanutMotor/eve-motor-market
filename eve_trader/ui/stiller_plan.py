"""DER STILLE PLAN (emm1869): die Einkaufsliste eines eingefrorenen Bauplans,
gerechnet OHNE sein Fenster zu oeffnen.

NUTZER 29.12.2026: "warum braucht stocklocations keinen offenen bauplan und
die Einkaufsliste schon, laesst sich das nicht loesen" - und auf den
Vorschlag, die Shopping list selbst nachrechnen zu lassen: "ja aber erst wenn
du alles geloest hast".

Bis hier gab es ZWEI Rechnungen: das Bauplan-Fenster (`_fehlbedarf_jetzt`) und
Stock locations (`lagerorte.bedarf_aus_plaenen`). Jede Angleichung hielt nur
bis zum naechsten Sonderfall. GEMESSEN an seinen beiden Plaenen mit EVEs
echten Antworten und verschieden vollen Hangars: 61'946 statt 0 Thulium
Hafnite (fertige Jobs, die ein anderer Plan beansprucht) und 15'654 statt
14'024 Oxygen Fuel Block (Teile im Hangar sparen Bau-Runs).

Deshalb keine dritte Rechnung, sondern DIESELBE (Regel 8a/9): dieses Objekt
traegt nur die Zahlen, die ein offenes Fenster nach seinem ESI-Abruf traegt,
und leiht sich ALLE Methoden vom Hauptfenster. Was ihm fehlt, ist nie der
Wert eines zufaellig offenen Plans: unbekannte `_bd_*`-Felder gibt es hier
nicht (`getattr(..., Vorgabe)` greift).

Es rechnet nur: `_nur_rechnen` haelt die Stellen an, die unterwegs
etwas am gespeicherten Plan festhalten, und `settings` ist eine Kopie."""
from __future__ import annotations

import copy

from .. import config, store


def lage_bauen(fenster, zeilen, jobs_je, recipes, luecke, nur_orte=None):
    """Bestand und Jobs, wie sie das Bauplan-Fenster nach seinem ESI-Abruf
    zaehlt - aus dem, was Stock locations ohnehin gelesen hat: `zeilen`
    (`lagerorte.zeilen_aus_assets`), `jobs_je` {Charakter/Corp: [Jobs]},
    `luecke` = ein Abruf fehlt.

    Dieselben Grenzen wie dort: nur die Charaktere mit einer Bau-Rolle, die
    gewaehlten Corp-Hangars und der Bestandsbereich des Bauplans. Was in
    offenen Vertraegen steckt, zaehlt der Bauplan nicht mit. `nur_orte`:
    statt des Bestandsbereichs genau diese Orte (Schalter in Stock
    locations)."""
    import time
    from .. import esi
    from .mw_helpers import job_ware, jobs_nach_stand, verlinkte_struktur_ids
    s = fenster.settings
    pool = {int(c) for c in fenster._runplan_pool_char_ids(s) or ()}
    alles = (s.get("bau_stock_scope") or "structures") == "all"
    orte = None if alles else set(verlinkte_struktur_ids(s))
    if nur_orte is not None:
        orte = {int(o) for o in nur_orte}
    corps = {int(z["besitzer"]) for z in zeilen if z.get("art") == "corp"}
    hangar = {}
    for z in zeilen:
        if (z.get("flag") == "Contract" or (orte is not None and int(z["ort"]) not in orte)
                or (z.get("art") != "corp" and pool
                    and int(z["besitzer"]) not in pool)):
            continue
        t = int(z["tid"])
        hangar[t] = hangar.get(t, 0) + int(z["menge"] or 0)
    chars = {int(c["character_id"]) for c in store.list_characters()}
    jobs = {int(k): v for k, v in (jobs_je or {}).items()
            if not pool or int(k) in pool or int(k) not in chars
            or int(k) in corps}
    ware, gezaehlt = job_ware(jobs, recipes.product_to_bp, esi._assets_meta,
                              esi._jobs_meta, fenster._iso_job_ts,
                              esi.job_is_finished)[:2]
    aktiv, geliefert = {}, []
    for k, js in jobs.items():
        for j in js or ():
            t, st = j.get("product_type_id"), j.get("status")
            if st == "delivered":
                geliefert.append(dict(j, char_id=j.get("installer_id") or k,
                                      corp_id=j.get("corporation_id")))
            elif t:
                if st == "active" and esi.job_is_finished(j):
                    st = "ready"
                aktiv.setdefault(int(t), []).append(dict(j, status=st))
    jetzt = time.time()
    staende = [esi._assets_meta.get(k) for k in jobs]
    alt = min([x for x in staende if x] or [jetzt])
    lage = {"hangar": hangar, "aktiv": aktiv, "geliefert": geliefert,
            "recipes": recipes, "voll": not luecke, "hangar_alt": alt,
            "nach_stand": jobs_nach_stand(jobs, esi._assets_meta,
                                          fenster._iso_job_ts, rueckfall=alt,
                                          orte=orte),
            "am_ort": jobs_nach_stand(jobs, {}, fenster._iso_job_ts,
                                      rueckfall=1.0, orte=orte)}
    # DASSELBE STUECK IM HANGAR UND IM JOB / UNTERWEGS ZWISCHEN CHARAKTEREN:
    # gefragt wird der Zustand, den die Bauplan-Fenster fuehren - gelesen,
    # nicht fortgeschrieben (`_Zustand`).
    # Bei anderen Orten (`nur_orte`) ist der Vergleich mit dem vorigen
    # Bestand keiner: ein abgeschalteter Ort galte als "unterwegs". Dann nur,
    # was schon bekannt ist - wie bei einem unvollstaendigen Abruf.
    ohne_urteil = bool(luecke) or nur_orte is not None
    z = _Zustand(fenster)
    erg = {"active": aktiv, "delivered": geliefert, "gezaehlt": gezaehlt,
           "hangar_ts": max([x for x in staende if x] or [jetzt])}
    ab, korr = z._doppelt_abzug1585(hangar, erg, ohne_urteil, jetzt)
    ware = dict(ware)
    for t, q in ab.items():
        ware[t] = max(0, ware.get(t, 0) - q)
    bestand = dict(hangar)
    for t, q in ware.items():
        bestand[t] = bestand.get(t, 0) + q
    lage["ware"] = dict(ware)
    for t, q in z._uebergabe_zuschlag(bestand, erg, ohne_urteil, alt, jetzt,
                                      korrektur=korr).items():
        bestand[t] = bestand.get(t, 0) + q
    lage.update(bestand=bestand, gezaehlt=gezaehlt, doppelt=ab,
                staende={n: z.__dict__.get(n) for n in _STAENDE})
    return lage


_STAENDE = ("_bd_doppelt_stand", "_bd_uebergabe_stand")


def esi_zeiten(fenster):
    """Von wann EVEs Antworten (Hangar, Jobs) der Bau-Charaktere sind."""
    from .. import esi
    return repr([(c, esi._assets_meta.get(c), esi._jobs_meta.get(c))
                 for c in sorted(int(c) for c in fenster._runplan_pool_char_ids(
                     fenster.settings) or ())])


def stempel(zeiten):
    """Kennung einer Rechnung: `esi_zeiten` und wem die Jobs JETZT gehoeren.
    Nur bei gleichem Stempel muessen zwei Einkaufslisten desselben Plans
    gleich sein (Selbstkontrolle, emm1869)."""
    import hashlib
    return hashlib.md5(repr((zeiten, sorted(
        (int(j), str(p)) for j, p in
        (store.job_zuordnung_alle() or {}).items()))).encode()).hexdigest()


def blaupausen_stempel(meta):
    """Von wann EVEs Blaupausen-Listen sind, als Text - None ohne Stand."""
    return repr(sorted((str(k), float(v)) for k, v in meta.items())) \
        if meta else None


def listen_unterschied(a, b):
    """[(Name, Stueck laut `a`, Stueck laut `b`)] - die Mengen, in denen sich
    zwei abgelegte Einkaufslisten unterscheiden. Rein."""
    aus = []
    for t in sorted(set(a or {}) | set(b or {})):
        x, y = (a or {}).get(t) or ("", 0), (b or {}).get(t) or ("", 0)
        if int(x[1] or 0) != int(y[1] or 0):
            aus.append((str(x[0] or y[0]), int(x[1] or 0), int(y[1] or 0)))
    return aus


class _Leihe:
    """Methoden vom Hauptfenster, an DIESES Objekt gebunden; der Zustand des
    Fensters bleibt draussen."""

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        fenster = self.__dict__["_fenster"]
        for k in type(fenster).__mro__:
            if name in k.__dict__:
                v = k.__dict__[name]
                return (v.__get__(self, type(fenster))
                        if hasattr(v, "__get__") else v)
        raise AttributeError(name)


class _Zustand(_Leihe):
    def __init__(self, fenster):
        self.__dict__["_fenster"] = fenster
        self.settings = fenster.settings
        for n in _STAENDE + ("_bd_recipes", "_bd_manual_stock"):
            if n in fenster.__dict__:
                v = fenster.__dict__[n]
                self.__dict__[n] = copy.deepcopy(v) if isinstance(
                    v, dict) else v


class _BlaupausenLeser(_Leihe):
    """Liest die eigenen Blaupausen mit DERSELBEN Funktion wie der Bauplan,
    behaelt aber alles, was sie sich merkt, fuer sich."""

    def __init__(self, fenster):
        self.__dict__["_fenster"] = fenster
        self.settings = fenster.settings
        self.nur_jobs = set()

    def _corp_blaupausen(self, *a, **k):
        r = _Leihe.__getattr__(self, "_corp_blaupausen")(*a, **k)
        self.nur_jobs = set(r.get("jobs_failed") or ())
        return r


def blaupausen_lesen(fenster):
    """(die eigenen Blaupausen, wie der Bauplan sie zaehlt, und wessen
    Antwort von EVE fehlt) (emm1870)."""
    le = _BlaupausenLeser(fenster)
    liste = le._bd_fetch_all_owned_blueprints(force=True, merken=False)
    # Fehlen nur die Corp-JOBS, ist die Blaupausen-Liste trotzdem da - wie im
    # Bauplan (`bp_failed`, emm1868); die Jobs meldet ihr eigener Abruf.
    return list(liste or []), [str(x) for x in le._bd_bp_fehler_echt()
                               if x not in le.nur_jobs]


def lage_nur_jobs(fenster):
    """Die Lage fuer `StillerPlan.invention_rest`, aus dem, was das offene
    Bauplan-Fenster schon weiss - dafuer braucht es nur Jobs."""
    return {"recipes": fenster._bd_recipes, "hangar_alt": None,
            "gezaehlt": {}, "nach_stand": (), "am_ort": (), "ware": {},
            "bestand": {}, "aktiv": fenster._bd_active_jobs_alle,
            "geliefert": fenster._bd_delivered_jobs, "voll": True}


def _gemerkt(name):
    """Dieselbe Frage nur einmal rechnen: nach `_lage_setzen` aendert sich an
    diesem Objekt nichts mehr. (GEMESSEN an zwei echten Plaenen: 56-mal
    derselbe Bestand, 28-mal dieselben erledigten Runs.) Jeder bekommt seine
    eigene Kopie."""
    def f(self, **kw):
        merk = self.__dict__.get("_antworten")
        k = (name, tuple(sorted(kw.items())))
        if merk is None or k not in merk:
            erg = _Leihe.__getattr__(self, name)(**kw)
            if merk is None:
                return erg
            merk[k] = erg
        return copy.copy(merk[k])
    return f


class StillerPlan(_Leihe):
    _nur_rechnen = True
    _bd_echter_bestand = _gemerkt("_bd_echter_bestand")
    _rest_geliefert_jetzt = _gemerkt("_rest_geliefert_jetzt")
    _restbedarf_jetzt = _gemerkt("_restbedarf_jetzt")
    _erz_bestand_lage = _gemerkt("_erz_bestand_lage")
    _fehlbedarf_jetzt = _gemerkt("_fehlbedarf_jetzt")
    _bestand_fuer_deckung = _gemerkt("_bestand_fuer_deckung")

    def __init__(self, fenster, plan, lage):
        from .mw_helpers import erledigt_ts_aus_haken
        s = dict(fenster.settings)
        s["bau_saved_plans"] = [
            dict(p, frozen=dict(p["frozen"]))
            if isinstance(p, dict) and isinstance(p.get("frozen"), dict) else p
            for p in (s.get("bau_saved_plans") or [])]
        for quelle, ziel in (("blacklist_names", "bau_blacklist_names"),
                             ("blacklist_gruppen", "bau_blacklist_gruppen"),
                             ("buy_datacores", "bau_buy_datacores"),
                             ("buy_decryptors", "bau_buy_decryptors"),
                             ("buy_surplus", "bau_buy_surplus"),
                             ("transport_m3", "bau_transport_m3")):
            if plan.get(quelle) is not None:
                s[ziel] = plan[quelle]
        for quelle in ("transport_rate", "transport_min_vol",
                       "transport_min_flat"):       # fehlt = 0, wie im Fenster
            s["bau_" + quelle] = float(plan.get(quelle, 0) or 0)
        # (emm1870) was die ANDERN Plaene an Invention-Material festhalten:
        # ihr Stand von jetzt, nicht der von ihrem letzten Oeffnen.
        for x in s["bau_saved_plans"]:
            if isinstance(x, dict) and (lage.get("inv_staende") or {}).get(
                    x.get("id")):
                x["inv_rest_stand"] = lage["inv_staende"][x.get("id")]
        p = next(x for x in s["bau_saved_plans"]
                 if isinstance(x, dict) and x.get("id") == plan.get("id"))
        self.__dict__.update(_fenster=fenster, settings=s, plan=p)
        self._bd_bestand_merk = {}
        self._bd_open_plan_id = p.get("id")
        self._bd_type = p.get("type_id")
        self._bd_frozen = p["frozen"]
        snap = self._plan_snapshot_unpack(p["frozen"]["plan_snapshot"])
        self._bd_plan_ref = {"plan": snap}
        self._bd_buendel_enden = [(int(a), int(b))
                                  for a, b in (p.get("enden") or [])] or None
        self._bd_recipes = lage["recipes"]
        teil = {int(t) for t, q in (snap.get("teil_kauf") or {}).items()
                if float(q or 0) > 0}
        self._bd_plan_builds = {int(t) for t in
                                (snap.get("build_runs") or {})} - teil
        self._bd_buy_hub_a = p.get("buy_hub_a") or None
        self._bd_stock_paid = bool(p.get("stock_paid", False))
        self._bd_pricemap = {int(k): v for k, v in
                             (p["frozen"].get("prices") or {}).items()}
        # Haken rechnen nur beim Erz (Stufe 0, dafuer gibt es keinen ESI-Job)
        self._bd_runplan_checked = set(p.get("checked_runplan") or ())
        self._bd_runplan_erledigt = {
            str(k): int(v) for k, v in
            (p.get("checked_runplan_runs") or {}).items() if int(v or 0) > 0}
        self._bd_runplan_erledigt_ts = erledigt_ts_aus_haken(
            {str(k): float(v) for k, v in
             (p.get("checked_runplan_ts") or {}).items()})
        man = {int(k): int(v) for k, v in (p.get("manual_stock") or {}).items()}
        ts = p.get("manual_stock_ts")
        alt = bool(man) and ts is None         # vor der Zeitstempel-Automatik
        self._bd_manual_stock = man
        self._bd_manual_ts = 0.0 if alt else (float(ts) if ts else None)
        self._bd_manual_perm = alt or bool(p.get("manual_stock_perm"))
        self._bd_manual_only = bool(p.get("manual_stock_only"))
        self._bd_opts = {}
        self._lage_setzen(lage)

    def _lage_setzen(self, lage):
        """Wie nach dem Bestands-Abruf im Fenster (`adone`)."""
        from .mw_helpers import (delivered_sicher, jobs_drin_von, ohne_jobs)
        self._bd_esi_stock_ts = lage.get("hangar_alt")
        self._bd_gezaehlt = dict(lage["gezaehlt"])
        ab = lage.get("doppelt") or {}
        self._bd_ready_offen = {int(j) for j, d in self._bd_gezaehlt.items()
                                if d.get("pid") not in ab}
        self._bd_nach_stand = set(lage["nach_stand"])
        self._bd_jobs_am_ort = set(lage["am_ort"])
        self._bd_pipeline_live = dict(lage["ware"])
        self._bd_live_stock = dict(lage["bestand"])
        self._bd_live_stock_von = self._bd_frozen.get("ts")
        self._bd_esi_stock_base = self._merge_frozen_stock(
            self._bd_frozen.get("stock") or {}, self._bd_live_stock)
        self._bd_virt_stock = {}
        self._bd_active_jobs_alle = lage["aktiv"]
        self._bd_active_jobs_map = dict(lage["aktiv"])
        self._bd_delivered_jobs = list(lage["geliefert"])
        self._bd_jobs_voll = bool(lage["voll"])
        self._aktive_jobs_filtern()
        self._recompute_bd_stock()
        ts = float(self._bd_frozen["ts"])
        runs = {int(t): int(r or 0) for t, r in
                (self._bd_plan_ref["plan"].get("build_runs") or {}).items()}
        reakt = set(getattr(self._bd_recipes, "reaction_products", None) or ())
        gel = ohne_jobs(self._bd_delivered_jobs, jobs_drin_von(self._bd_frozen))
        da = self._frozen_auto_checked(
            gel, [{"tid": t, "runs": r, "char_id": 0,
                   "stage": "reaction" if t in reakt else "component"}
                  for t, r in runs.items()], ts,
            vergeben=store.job_zuordnung_alle(),
            plan_id=self._bd_open_plan_id)[1]
        self._bd_runplan_delivered_sicher = delivered_sicher(
            da, runs, self._umstrittene_items(self.settings,
                                              self._bd_open_plan_id),
            self._belegt_geliefert(gel, ts))
        self._bd_runplan_delivered = dict(self._bd_runplan_delivered_sicher)
        self._antworten = {}

    def zusatz_runs(self):
        """Was dieser Plan ueber den Plan hinaus noch baut ("+8 to run"), wie
        sein Fenster es am Plan ablegt (`nachlauf_ziel`, emm1857) - oder None
        (emm1870)."""
        self._nachlauf_merken(
            self._nachlauf_fuer_plan(self._bd_plan_ref["plan"])[0])
        return self.plan.get("nachlauf_ziel")

    def invention_rest(self, eigene, fehler=()):
        """{Material: Stueck} an Datacores, Decryptoren und Relics, die dieser
        Plan noch braucht - mit der Rechnung des geoeffneten Plans
        (`_inv_rest_esi`), aus den Blaupausen von JETZT (emm1870). None, wenn
        sie nicht zu rechnen ist.

        NUTZER 29.12.2026: "also konntest du das problem doch nicht loesen".
        Bis hier zaehlte ein geschlossener Plan seit dem letzten Oeffnen
        jeden gescheiterten Versuch dazu - auch die, die in seiner Planung
        laengst drin waren (75 % Sicherheit heisst: Fehlschlaege sind
        einkalkuliert). Decryptoren, Sicherheit und Skill-Faktor stehen im
        gespeicherten Plan; gefehlt haben nur die Blaupausen.

        Danach steht der Stand auch in `self.plan["inv_rest_stand"]`: so viel
        haelt der Plan andern Plaenen gegenueber fest."""
        from .. import industry
        from .mw_helpers import (inv_karten_items, inv_material_ids,
                                 inv_versuche_aus_schnappschuss)
        p, rec = self.plan, self._bd_recipes
        plan = self._bd_plan_ref["plan"]
        if not inv_material_ids(plan):
            return None

        def zahlen(d, f):
            return {int(k): f(v) for k, v in (d or {}).items()}
        self._bd_decryptor_map = zahlen(p.get("decryptor_map"), str)
        self._bd_relic_map = zahlen(p.get("relic_map"), int)
        self._bd_inv_conf = industry.inv_sicherheit_aus(p)
        self._bd_invention_char = int(p.get("invention_char") or 0)
        self._bd_opts = dict(
            self._bau_decryptor_opts(), inv_relic_map=self._bd_relic_map,
            inv_decryptor_map=self._resolve_inv_decryptor_map())
        buendel = int(self._bd_type or 0) == industry.BUENDEL_ID
        items = inv_karten_items(
            plan, rec, self._bd_opts,
            int(self._bd_type or 0) if p.get("own_bpc") and not buendel
            else None)[0]
        ohne = dict(self._decryptor_list())
        for _t, bp, _r, _i in items:
            self._bd_opts["inv_decryptor_map"].setdefault(
                bp, ohne[config.KEIN_DECRYPTOR])
        # die eigenen Kopien - gezaehlt wie nach "alles aus ESI"
        self._bd_owned_bp_cache = eigene
        self._bd_bp_fehler, self._bd_bp_abruf_fehl = list(fehler), bool(fehler)
        self._load_all_invention_bpc_from_esi(items, None, silent=True,
                                              owned_bp=eigene)
        self._bd_inv_je1575 = self._inv_je_versuch(items, rec)[0]
        v = inv_versuche_aus_schnappschuss(
            self._bd_frozen["plan_snapshot"], self._bd_inv_je1575)
        self._bd_inv_plan1381 = {"je": self._bd_inv_je1575,
                                 "versuche": dict(v)} if v else None
        eigen = {int(k) for k, an in (p.get("own_bpc_je_ende") or {}).items()
                 if an and buendel}
        faktor = self._skill_faktoren(items)
        for _runde in (1, 2):       # beginnt eine Runde, gilt ihre Zahl
            vorher = self._bd_frozen.get("inv_runde")
            self._bd_invention_needs = self._karten(items, faktor, eigen)
            rest = self._inv_rest_esi()
            if self._bd_frozen.get("inv_runde") == vorher:
                break
        self._inv_rest_stand_merken(rest)
        return None if rest is None else {int(m): int(q or 0)
                                          for m, q in rest.items()}

    def _skill_faktoren(self, items):
        """{Blaupause: Skill-Faktor} wie auf den Karten: der beim Einfrieren
        gemerkte, sonst der aus dem Schnappschuss, sonst der von heute."""
        from .. import industry
        from .mw_helpers import inv_skill_mod_fest
        fz, aus, rek = self._bd_frozen, {}, {}
        if not isinstance(fz.get("inv_skill_mod"), dict):
            rek = self._inv_faktor_aus_schnappschuss(
                fz, items, self._bd_recipes) or {}
        for _t, bp, _r, (t1, *_i) in items:
            f = inv_skill_mod_fest(fz, bp) or rek.get(int(bp))
            if not f:
                self._bd_invention_skills_map = \
                    industry.bp_invention_skills_map()
                f = self._bau_invention_skill_modifier_with_char(t1)[0]
            aus[bp] = f
        return aus

    def _karten(self, items, faktor, eigen):
        """Die Zahlen der Invention-Karten, die `_inv_rest_esi` liest."""
        from .. import industry
        from .mw_helpers import inv_karte_sig, inv_runde_anzahl
        da, conf, aus = (self._resolve_inv_owned_runs(),
                         self._bd_inv_confidence(), {})
        for tid, bp, runs, (t1, base_runs, prob, cores) in items:
            dv = self._bd_opts["inv_decryptor_map"][bp]
            o = industry.invention_outcome(
                base_runs, min(1.0, prob * faktor[bp]), dv)
            ap = industry.invention_attempt_plan(
                max(0, runs - da.get(bp, 0)), o, [0.0], 0.0, confidence=conf)
            live = int(ap["confident_attempts"] or 0)
            sig = inv_karte_sig(
                self._bd_decryptor_map.get(bp) or config.KEIN_DECRYPTOR, t1,
                o.get("runs"), runs, conf, tid in eigen)
            n = max(0, int(inv_runde_anzahl(self._inv_runde(), bp, sig, live)
                           or 0))
            aus[bp] = {"attempts": n, "attempts_live": live, "runde_sig": sig,
                       "datacores": [(d, q * n) for d, q in cores],
                       "decryptor_id": dv[4],
                       "successes_needed": ap["successes_needed"],
                       "runs_je_kopie": int(o.get("runs") or 1),
                       "prob": o.get("prob"), "runs_noetig": int(runs or 0)}
        return aus

    def _gebaut(self):
        """Was der Plan selbst baut und verbraucht, wie im Reiter Materials."""
        from .mw_helpers import gebaut_netto
        return {int(t): q for t, q in gebaut_netto(
            self._bd_plan_ref["plan"], self._bd_recipes,
            self._bd_enden(self._bd_type, self._bd_recipes)
            if self._bd_type is not None else set()).items()}

    def material_ids(self, inv_rest=None):
        """Die Items der Materialliste - dieselben wie im Reiter Materials."""
        from .mw_helpers import inv_material_ids
        plan = self._bd_plan_ref["plan"]
        ids = {int(t) for f in ("buy", "stock_used") for t in plan.get(f) or {}}
        for st in (plan.get("reprocess") or {}).get("schritte") or ():
            ids |= {int(m) for m in st.get("deckt") or {}}
            if st.get("gratis") and st.get("art") != "unrefined":
                ids.add(int(st.get("erz") or 0))
        return (ids | set(self._gebaut()) | inv_material_ids(plan)
                | {int(t) for t in inv_rest or {}})

    def material_zeilen(self, namen, inv_rest=None):
        """Die Zeilen, aus denen das Einkaufsfenster seine Posten nimmt - nur
        mit dem, was es dafuer braucht. `inv_rest` = Datacores/Decryptoren,
        die die Invention noch verlangt (`invention_rest`); None = nicht
        bekannt, dann alles, was der Plan dafuer vorsah (Regel 3)."""
        from .mw_helpers import inv_material_ids
        inv = (inv_material_ids(self._bd_plan_ref["plan"])
               | {int(t) for t in inv_rest or {}})
        plan = self._bd_plan_ref["plan"]
        ganz = {}                   # Bedarf des GANZEN Plans, wie im Reiter
        for f in ("buy", "stock_used"):
            for t, q in (plan.get(f) or {}).items():
                ganz[int(t)] = ganz.get(int(t), 0) + (q or 0)
        for st in (plan.get("reprocess") or {}).get("schritte") or ():
            for t, q in (st.get("deckt") or {}).items():
                ganz[int(t)] = ganz.get(int(t), 0) + int(q or 0)
            if st.get("gratis") and st.get("art") != "unrefined":
                e = int(st.get("erz") or 0)
                ganz[e] = ganz.get(e, 0) + int(st.get("menge") or 0)
        for t, q in self._gebaut().items():
            ganz[t] = ganz.get(t, 0) + q
        da = self._bd_echter_bestand() or {}
        rows = []
        for t in sorted(self.material_ids(inv_rest)):
            if t in inv and inv_rest is None:
                soll = sum(int(q or 0) for f in ("inv_buy", "inv_stock_used")
                           for m, q in (plan.get(f) or {}).items()
                           if int(m) == t)
            else:
                soll = int(inv_rest.get(t, 0) or 0) if t in inv \
                    else ganz.get(t, 0)
            hat = int(da.get(t, 0) or 0)
            rows.append({"tid": t, "name": namen.get(t) or f"#{t}",
                         "total": soll, "owned": hat,
                         "inv_rest": t in inv and inv_rest is not None,
                         "missing": max(0, soll - hat)})
        return rows

    def einkaufsliste(self, namen, inv_rest=None):
        """{str(type_id): [Name, fehlt, frei]} - dieselbe Liste, die das
        offene Fenster fuer die Shopping list ablegt - oder None, wenn die
        Rest-Rechnung nicht laeuft. `self.roh` danach = {type_id: fehlt OHNE
        Puffer}."""
        from .mw_helpers import sh_plan_stand_bauen
        self._bd_mat_rows = self.material_zeilen(namen, inv_rest)
        if any(str(r["name"]).startswith("#") for r in self._bd_mat_rows):
            return None         # ohne Namen fiele es still aus der Liste
        ej = self._einkauf_jetzt(immer_rest=True)
        plan = self._bd_plan_ref["plan"]
        if (plan.get("build_runs") and plan.get("build_mats")
                and not (ej["rest_modus"] and ej["rest_da"])):
            return None
        self.roh = {int(t): int(q or 0) for t, _n, q in ej["posten"]}
        return sh_plan_stand_bauen(
            ej["posten"], self._bd_mat_rows, self._bd_plan_builds,
            self._buy_surplus_qty, ohne=self._einkauf_inv_aus(),
            gezaehlt=self._bd_echter_bestand(),
            bedarf=self._restbedarf_mit_nachlauf() or None)

    def stand(self, namen, inv_rest=None):
        """Was Stock locations und Shopping list von diesem Plan brauchen:
        "zeilen" (`einkaufsliste`), "roh", dazu die Jobs ohne Plan, wie sie
        das Fenster ablegt (`jobs_offen`/`jobs_frei`, emm1861), und die
        gemerkten Wege nachbauen/kaufen. None wie `einkaufsliste`."""
        from .mw_helpers import jobs_drin_von, jobs_fuer_zuordnung, ohne_jobs
        zeilen = self.einkaufsliste(namen, inv_rest)
        if zeilen is None:
            return None
        aus = {"zeilen": zeilen, "roh": self.roh,
               "nachlauf_weg": self._bd_frozen.get("nachlauf_weg")}
        reakt = set(getattr(self._bd_recipes, "reaction_products", None) or ())
        runs = {int(t): int(r or 0) for t, r in
                (self._bd_plan_ref["plan"].get("build_runs") or {}).items()}
        jobs = jobs_fuer_zuordnung(self._bd_delivered_jobs,
                                   self._bd_active_jobs_alle, self._iso_job_ts)
        self._bd_job_offen = self._job_fragen(
            ohne_jobs(jobs, jobs_drin_von(self._bd_frozen)), runs,
            {t: t in reakt for t in runs}, self._bd_frozen["ts"])
        aus["jobs_offen"] = len(self._bd_job_offen)
        self._antworten = None          # gefragt wird "als ob": nichts merken
        try:
            aus["jobs_frei"] = self._bd_jobs_frei(
                zeilen, lambda: self.einkaufsliste(namen, inv_rest))
        finally:
            self._antworten = {}
        return aus
