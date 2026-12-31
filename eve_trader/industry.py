"""Recursive build-cost estimation (relative nullsec producer).

Uses the EVE SDE recipe tables (downloaded once from Fuzzwork) to compute an
approximate per-unit build cost. T2 intermediates from reactions are built from
scratch (that is where most of the margin sits), other components are built if
cheaper than buying, raw materials are priced from the market.

The result is a *relative* average, not an exact figure: it assumes a flat
material efficiency and a flat job-cost overhead rather than your specific
structure, rigs and system index.
"""
import csv
import io
import re
import json
import math
import os
import sqlite3
import time

import requests

from . import config

MANUFACTURING = 1
COPYING = 5
INVENTION = 8
REACTION = 11
ACTIVITIES = (MANUFACTURING, REACTION)

# MULTI-BAUPLAN (1.0.9, Weg 1 "Buendel-Plan"): ein Multi-Plan ist ein normaler
# Bauplan, dessen Endprodukt ein PSEUDO-ITEM ist - Rezept "1 Buendel = 20 Viator
# + 10 Ishtar + ...". Negative IDs, damit sie nie mit einer EVE-Type-ID
# kollidieren. Das Buendel selbst hat ME 0, keine Job-Kosten, keine Zeit, wird
# nie gekauft und taucht in keinem Job auf - seine direkten Zutaten sind die
# Endprodukte des Multi-Plans (werden IMMER gebaut, wie ein Endprodukt).
BUENDEL_ID = -1
BUENDEL_BP = -2


def buendel_rezepte(recipes, enden):
    """Flache Rezept-Kopie mit dem Buendel als baubarem Pseudo-Item.
    `enden`: [(type_id, stueck), ...] - die Endprodukte des Multi-Plans mit
    ihren Mengen. Doppelte Type-IDs werden addiert, Mengen <= 0 fallen weg.
    Das Original bleibt unberuehrt (Prozess-Cache). Kombinierbar mit
    reprocess.rezepte_mit_unrefined (beide kopieren ihre Tabellen)."""
    import copy as _copy
    summe = {}
    for t, q in enden or ():
        t, q = int(t), int(q)
        if q > 0:
            summe[t] = summe.get(t, 0) + q
    if not summe:
        raise ValueError("bundle without end products")
    neu = _copy.copy(recipes)
    neu.product_to_bp = dict(recipes.product_to_bp)
    neu.bp_materials = dict(recipes.bp_materials)
    neu.activity_time = dict(recipes.activity_time)
    neu.product_to_bp[BUENDEL_ID] = (BUENDEL_BP, MANUFACTURING, 1)
    neu.bp_materials[(BUENDEL_BP, MANUFACTURING)] = sorted(summe.items())
    neu.activity_time[(BUENDEL_BP, MANUFACTURING)] = 0
    neu.buendel_enden = dict(summe)
    return neu


def buendel_enden(recipes) -> dict:
    """{type_id: stueck} der Endprodukte, wenn `recipes` ein Buendel traegt,
    sonst leer. EINE Stelle, an der die Kopie erkannt wird."""
    return dict(getattr(recipes, "buendel_enden", None) or {})


def enden_von(type_id, recipes) -> set:
    """Die Endprodukt-MENGE eines Plans: {type_id} - beim Buendel seine
    Enden. Jede Stelle, die frueher `tid == type_id` fragte ("ist das das
    Endprodukt?"), fragt jetzt `tid in enden_von(...)` - sonst waeren die
    Enden eines Multi-Bauplans ueberall "Komponenten" (falsche Stufe,
    Kategorie-ME statt eigener ME, Fortschritt am falschen Item)."""
    if type_id == BUENDEL_ID:
        return set(buendel_enden(recipes))
    return {type_id}


def ist_ende(tid, type_id, recipes) -> bool:
    """Kurzform von `tid in enden_von(type_id, recipes)`."""
    return tid == type_id or (type_id == BUENDEL_ID and tid in buendel_enden(recipes))


def buendel_gekaufte_enden(plan: dict) -> list:
    """Die Enden eines Buendel-Plans, die er KAUFT statt baut (emm951) -
    sortiert. EINE Quelle fuer Anzeige, Speichern, Fortschritt und Funfact:
    gelesen aus der Entscheidung des Plans, nie nachgerechnet. Umfasst auch
    Enden ohne Rezept (die wurden schon immer gekauft)."""
    dec = (plan or {}).get("decision") or {}
    return sorted(int(t) for t in ((plan or {}).get("buendel_enden") or {})
                  if dec.get(t) == "buy")


def buendel_bedarf_je_ende(plan: dict, tid) -> dict:
    """{ende: Menge} - wie viel von Item `tid` jedes ENDPRODUKT eines
    Buendels braucht (emm1552, Nutzer 23.12.2026: "dann wird gezeigt welche
    Endprodukte denn dafuer sorgen dass man soviel mehr Blueprints kaufen
    muesste. dann wuerde ich eher Endprodukte austauschen statt mehr
    Blueprints zu kaufen").

    ANTEILIG NACH BEDARF durch den Rezeptbaum - dieselbe Zuordnung wie
    `buendel_kosten_je_ende`: braucht A 40 X und B 50 X, entfallen auf A
    40/90 von allem, was fuer X noetig ist. Ein Endprodukt, das Zutat eines
    anderen Endes ist, gibt seinen Anteil weiter. Rechnet nur mit
    `build_mats` und `buendel_enden` des Plans. Die Summe ueber alle Enden
    ist der Bedarf an `tid` im Plan. Ohne Buendel {}. Rein."""
    enden = {int(e): float(q) for e, q in
             dict(plan.get("buendel_enden") or {}).items()}
    if not enden:
        return {}
    build_mats = plan.get("build_mats") or {}
    bedarf, eltern = {}, {}
    for p, zutaten in build_mats.items():
        for m, jq in zutaten or ():
            bedarf[int(m)] = bedarf.get(int(m), 0.0) + float(jq)
            eltern.setdefault(int(m), []).append((int(p), float(jq)))
    for e, q in enden.items():
        bedarf[e] = bedarf.get(e, 0.0) + q
    memo = {}

    def _anteil(x):
        if x in memo:
            return memo[x]
        memo[x] = {}                    # Kreis-Schutz
        aus = {}
        if x in enden:
            aus[x] = aus.get(x, 0.0) + enden[x]
        for p, jq in eltern.get(x, ()):
            b = bedarf.get(p, 0.0)
            if b <= 0:
                continue
            for e, q in _anteil(p).items():
                aus[e] = aus.get(e, 0.0) + jq * q / b
        memo[x] = aus
        return aus
    try:
        return dict(_anteil(int(tid)))
    except (TypeError, ValueError):
        return {}


def buendel_kosten_je_ende(plan: dict) -> dict:
    """Was kostet JEDES Endprodukt eines Buendels - obwohl der Plan geteilte
    Zwischenprodukte nur EINMAL kauft oder baut?

    Zuordnung ANTEILIG NACH BEDARF: die Gesamtkosten eines Items (gekauft:
    Kaufpreis x Menge; gebaut: seine Zutaten zu deren Stueckkosten + Job +
    Invention; dazu verbrauchter Bestand) werden durch die Gesamtnachfrage
    geteilt und jedem Verbraucher mit seiner Menge belastet. Ueberschuss
    (Batch-Rundung) verteilt sich damit auf alle, die das Item brauchen -
    braucht A 2'000 X und B 1'000 X, traegt A zwei Drittel der X-Kosten.
    Ein Endprodukt, das selbst Zutat eines anderen Endes ist, gibt den
    Anteil weiter, den das andere Ende verbraucht.

    Rechnet NUR mit den Zahlen, die production_plan() exportiert
    (build_mats, *_cost_items) - kein zweiter Preisabruf, keine Nachrechnung
    (Arbeitsregel 9). Invariante: Summe von "gesamt" ueber alle Enden ==
    plan["total_cost"] (bis auf Gleitkomma).

    Rueckgabe {ende: {"menge", "gesamt", "je_stueck"}}; ohne Buendel {}."""
    enden = dict(plan.get("buendel_enden") or {})
    if not enden:
        return {}
    build_mats = plan.get("build_mats") or {}
    jc = plan.get("job_cost_items") or {}
    iv = plan.get("inv_cost_items") or {}
    kauf = plan.get("buy_cost_items") or {}
    bestand = plan.get("stock_cost_items") or {}
    # Gesamtnachfrage je Item = alles, was Verbraucher (Bau-Items + das
    # Buendel selbst) davon anfordern - VOR dem Bestandsabzug, denn auch der
    # verbrauchte Bestand kostet (stock_cost) und gehoert den Verbrauchern.
    bedarf = {}
    for tid, zutaten in build_mats.items():
        for m, jq in zutaten or ():
            bedarf[m] = bedarf.get(m, 0.0) + float(jq)
    for e, q in enden.items():
        bedarf[e] = bedarf.get(e, 0.0) + float(q)
    memo = {}
    unterwegs = set()

    def _gesamt(tid):
        """Alle Kosten, die dieses Item im Plan verursacht."""
        if tid in memo:
            return memo[tid]
        if tid in unterwegs:            # Kreis - production_plan laesst keinen zu
            return 0.0
        unterwegs.add(tid)
        k = float(kauf.get(tid, 0.0)) + float(bestand.get(tid, 0.0))
        if tid in build_mats:
            k += float(jc.get(tid, 0.0)) + float(iv.get(tid, 0.0))
            for m, jq in build_mats[tid] or ():
                k += float(jq) * _je_stueck(m)
        unterwegs.discard(tid)
        memo[tid] = k
        return k

    def _je_stueck(tid):
        b = bedarf.get(tid, 0.0)
        return _gesamt(tid) / b if b > 0 else 0.0

    aus = {}
    for e, q in enden.items():
        js = _je_stueck(e)
        aus[e] = {"menge": int(q), "gesamt": js * float(q), "je_stueck": js}
    # NACHGELAGERTE ERSPARNISSE ANTEILIG (Erz statt Mineral, Unrefined-
    # Ruecklaeufer): _reprocess_anwenden senkt plan["total_cost"], ohne die
    # Einzelposten zu aendern. Die Differenz zur Summe der Enden wird im
    # Verhaeltnis ihrer Kosten verteilt - so bleibt die Invariante
    # "Summe der Enden == total_cost" auch nach dem Reprocessing.
    summe = sum(k["gesamt"] for k in aus.values())
    tc = plan.get("total_cost")
    if summe > 0 and tc is not None and abs(float(tc) - summe) > 1e-6:
        f = float(tc) / summe
        for k in aus.values():
            k["gesamt"] *= f
            k["je_stueck"] *= f
    return aus


def _db_path():
    return os.path.join(config.app_data_dir(), "industry.db")


def type_id_for_name(name):
    """type_id für einen exakten Item-Namen, oder None. Für repräsentative
    Kategorie-Icons (z.B. "Meine Blueprints"-Panel) - kein Massen-Lookup,
    nur vereinzelte, feste Namen. Nutzt store.type_names (aus Markt-Scans/
    ESI gefüllt) - industry.db hat keine Namen, nur die rohe SDE-Struktur."""
    from . import store as _store
    try:
        with _store._conn() as c:
            row = c.execute("SELECT type_id FROM type_names WHERE name = ? LIMIT 1",
                            (name,)).fetchone()
            return int(row["type_id"]) if row else None
    except Exception:
        return None


def _conn():
    c = sqlite3.connect(_db_path(), timeout=30)
    c.row_factory = sqlite3.Row
    try:
        c.execute("PRAGMA journal_mode=WAL")
        c.execute("PRAGMA busy_timeout=30000")
    except Exception:
        pass
    return c


def init_db():
    # Tabellen `reprocess` / `reprocess_portion` (1.0.9, Vorbereitung): was
    # ein Erz oder ein Unrefined-Mineral beim Reprocessen ergibt - BASISWERT
    # je Portion laut SDE, ohne Ausbeute. Die Ausbeute (Struktur, Skills,
    # Implantat) kommt spaeter obendrauf. Kein SQL-Kommentar im Schema: der
    # steht in einem String, und de_scan4 liest Strings.
    with _conn() as c:
        c.executescript(
            """
            CREATE TABLE IF NOT EXISTS materials (
                blueprint_id INTEGER, activity_id INTEGER,
                material_id INTEGER, quantity INTEGER
            );
            CREATE TABLE IF NOT EXISTS products (
                blueprint_id INTEGER, activity_id INTEGER,
                product_id INTEGER, quantity INTEGER
            );
            CREATE TABLE IF NOT EXISTS probabilities (
                blueprint_id INTEGER, activity_id INTEGER,
                product_id INTEGER, probability REAL
            );
            CREATE TABLE IF NOT EXISTS activities (
                blueprint_id INTEGER, activity_id INTEGER, time INTEGER,
                max_runs INTEGER
            );
            CREATE INDEX IF NOT EXISTS ix_act ON activities(blueprint_id, activity_id);
            CREATE INDEX IF NOT EXISTS ix_mat ON materials(blueprint_id, activity_id);
            CREATE INDEX IF NOT EXISTS ix_prod ON products(product_id, activity_id);
            CREATE INDEX IF NOT EXISTS ix_prob ON probabilities(product_id, activity_id);
            CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT);
            CREATE TABLE IF NOT EXISTS item_cat (
                type_id INTEGER PRIMARY KEY, group_id INTEGER,
                category_id INTEGER, meta_group_id INTEGER, meta_level INTEGER
            );
            CREATE TABLE IF NOT EXISTS cat_name (category_id INTEGER PRIMARY KEY, name TEXT);
            CREATE TABLE IF NOT EXISTS group_name (group_id INTEGER PRIMARY KEY, name TEXT);
            CREATE TABLE IF NOT EXISTS rigs (
                type_id INTEGER PRIMARY KEY, name TEXT, group_name TEXT,
                time_bonus REAL, material_bonus REAL, cost_bonus REAL, effects TEXT
            );
            CREATE TABLE IF NOT EXISTS decryptors (
                type_id INTEGER PRIMARY KEY, name TEXT,
                prob_mult REAL, me_mod REAL, te_mod REAL, run_mod REAL
            );
            CREATE TABLE IF NOT EXISTS implant_time_bonus (
                type_id INTEGER PRIMARY KEY, name TEXT, activity TEXT, pct REAL
            );
            CREATE TABLE IF NOT EXISTS bp_science_skills (
                blueprint_id INTEGER, skill_id INTEGER
            );
            CREATE INDEX IF NOT EXISTS ix_bpsci ON bp_science_skills(blueprint_id);
            CREATE TABLE IF NOT EXISTS bp_job_skills (
                blueprint_id INTEGER, activity_id INTEGER, skill_id INTEGER,
                level INTEGER
            );
            CREATE INDEX IF NOT EXISTS ix_bpjob ON bp_job_skills(blueprint_id);
            CREATE TABLE IF NOT EXISTS bp_invention_skills (
                blueprint_id INTEGER, skill_id INTEGER, is_encryption INTEGER
            );
            CREATE INDEX IF NOT EXISTS ix_bpinvsci ON bp_invention_skills(blueprint_id);
            CREATE INDEX IF NOT EXISTS ix_itemcat ON item_cat(category_id);
            CREATE INDEX IF NOT EXISTS ix_itemcat_meta ON item_cat(meta_group_id);
            CREATE TABLE IF NOT EXISTS reprocess (
                type_id INTEGER, material_id INTEGER, quantity INTEGER
            );
            CREATE INDEX IF NOT EXISTS ix_repro ON reprocess(type_id);
            CREATE TABLE IF NOT EXISTS reprocess_portion (
                type_id INTEGER PRIMARY KEY, portion_size INTEGER
            );
            CREATE TABLE IF NOT EXISTS reprocess_skill_ids (
                name TEXT PRIMARY KEY, type_id INTEGER
            );
            CREATE TABLE IF NOT EXISTS reprocess_erz_skill (
                type_id INTEGER PRIMARY KEY, skill_id INTEGER
            );
            CREATE TABLE IF NOT EXISTS reprocess_implant (
                type_id INTEGER PRIMARY KEY, name TEXT, attr TEXT, value REAL
            );
            CREATE TABLE IF NOT EXISTS reprocess_struktur (
                type_id INTEGER PRIMARY KEY, name TEXT, bonus_pct REAL
            );
            CREATE TABLE IF NOT EXISTS reprocess_rig (
                type_id INTEGER PRIMARY KEY, name TEXT, mult REAL,
                hi REAL, low REAL, null_sec REAL
            );
            """
        )
        # migration for DBs created before meta_level existed
        try:
            c.execute("ALTER TABLE item_cat ADD COLUMN meta_level INTEGER")
        except Exception:
            pass   # column already present
        try:
            c.execute("ALTER TABLE item_cat ADD COLUMN volume REAL")
        except Exception:
            pass   # column already present
        try:
            c.execute("ALTER TABLE item_cat ADD COLUMN packaged_volume REAL")
        except Exception:
            pass   # column already present
        try:
            c.execute("ALTER TABLE item_cat ADD COLUMN race_id INTEGER")
        except Exception:
            pass   # column already present
        try:
            c.execute("ALTER TABLE rigs ADD COLUMN effects TEXT")
        except Exception:
            pass   # column already present
        try:
            c.execute("ALTER TABLE activities ADD COLUMN max_runs INTEGER")
        except Exception:
            pass   # column already present


_KATMAP_CACHE = {"sig": None, "obj": None}
_SIG_MERKER = [None]       # emm1470: (Pfad, SDE-Stand, Zeit, Siegel)
_SDE_MERKER = {}          # emm1470: Name -> (Siegel, Daten), s. `_sde_merk`
# SDE-STAND: wird bei jedem Neueinlesen der SDE hochgezaehlt. Der Datei-
# Schluessel allein reicht NICHT (gemessen, aa425): industry.db laeuft im
# WAL-Modus, neue Zeilen stehen zuerst in der -wal-Datei, und die Hauptdatei
# aendert Groesse und Zeit erst beim Checkpoint - solange noch Verbindungen
# offen sind, kann das dauern. Deshalb verwirft download_sde die gemerkten
# Kopien ausdruecklich, und eine Lesung, waehrend der die SDE neu kam, wird
# nicht gemerkt.
_SDE_STAND = [0]


def _sde_caches_verwerfen():
    """Gemerkte SDE-Kopien (Kategorien, Rezepte) verwerfen - nach jedem
    Neueinlesen der SDE."""
    _SDE_STAND[0] += 1
    _KATMAP_CACHE.update({"sig": None, "obj": None})
    _SDE_MERKER.clear()
    _RECIPES_CACHE.update({"sig": None, "obj": None})


def _industry_db_sig():
    """(Groesse, Aenderungszeit) von industry.db - dasselbe Prinzip und
    derselbe Schluessel wie `recipes_cached`: die Datei selbst, kein Zaehler.
    Die -wal-Datei zaehlt bewusst NICHT mit: sqlite legt sie beim Oeffnen an
    und loescht sie beim Schliessen der letzten Verbindung wieder - der
    Schluessel wuerde dann bei jedem Aufruf kippen (gemessen, aa425).

    EINE HALBE SEKUNDE GEMERKT (emm1470): `item_category_map` fragt je Item,
    und jede Frage an die Datei gibt den Faden frei - zwei rechnende Faeden
    warteten so 10 s aufeinander. Ein Neueinlesen der SDE zaehlt
    `_SDE_STAND` hoch und gilt deshalb sofort."""
    import time as _t1470
    pfad, stand, jetzt = _db_path(), _SDE_STAND[0], _t1470.monotonic()
    m = _SIG_MERKER[0]
    if m is not None and m[0] == pfad and m[1] == stand and jetzt - m[2] < 0.5:
        return m[3]
    try:
        _st = os.stat(pfad)
        sig = (_st.st_size, int(_st.st_mtime_ns))
    except OSError:
        return None
    _SIG_MERKER[0] = (pfad, stand, jetzt, sig)
    return sig


def _sde_merk(name, laden):
    """FESTE SPIELDATEN EINMAL LESEN (emm1470). `laden()` liest eine ganze
    Tabelle; das Ergebnis gilt, bis die SDE neu eingelesen wird (Siegel und
    Stand wie bei `item_category_map`). NUR LESEN: wer etwas herausgibt, das
    ein Aufrufer veraendern koennte, gibt eine Kopie.

    GEMESSEN am 16.12.2026 ("My build plans"): sqlite gibt nach JEDER Zeile
    den Faden frei. Rechnen zwei Hintergrund-Faeden gleichzeitig Plaene,
    lasen beide dieselben Tabellen Zeile fuer Zeile und warteten dabei
    aufeinander - bis die Karten ihre Zahlen hatten, vergingen je nach
    Zeitpunkt 1 oder 54 s bei gleicher Rechenarbeit."""
    sig = (_db_path(), _industry_db_sig())
    alt = _SDE_MERKER.get(name)
    if alt is not None and sig[1] is not None and alt[0] == sig:
        return alt[1]
    stand = _SDE_STAND[0]
    obj = laden()
    if sig[1] is not None and stand == _SDE_STAND[0]:
        _SDE_MERKER[name] = (sig, obj)
    return obj


def item_category_map() -> dict:
    """type_id -> (category_id, group_id, meta_group_id).

    GEMERKT (Ladezeit-Messung des Nutzers, 27.09.2026): die ganze Tabelle
    item_cat wurde bei JEDEM Aufruf neu gelesen - 309 Mal beim Oeffnen eines
    Bauplans samt Plan-Karten, 21 s reine Rechenzeit. Die Daten aendern sich
    nur, wenn die SDE neu eingelesen wird; dann aendert sich die Datei und
    die Kopie wird verworfen. NUR LESEN: niemand im Programm schreibt in das
    zurueckgegebene Woerterbuch (gemessen, wie bei recipes_cached)."""
    sig = _industry_db_sig()
    if sig is None:                      # keine Datenbank
        return {}
    if _KATMAP_CACHE["sig"] == sig and _KATMAP_CACHE["obj"] is not None:
        return _KATMAP_CACHE["obj"]
    stand = _SDE_STAND[0]
    try:
        with _conn() as c:
            obj = {r["type_id"]: (r["category_id"], r["group_id"], r["meta_group_id"])
                   for r in c.execute(
                       "SELECT type_id,category_id,group_id,meta_group_id FROM item_cat")}
    except Exception:
        return {}
    if stand == _SDE_STAND[0]:           # waehrenddessen keine neue SDE
        _KATMAP_CACHE["sig"] = sig
        _KATMAP_CACHE["obj"] = obj
    return obj


# WELCHES BILD BEKOMMT EIN MULTI-BAUPLAN (emm1865)? EVE-Gruppen der Schiffe,
# gelesen aus der SDE am 29.12.2026 (baubare Gruppen der Kategorie 6).
# Battlecruiser und Command Ships: es gibt kein eigenes Bild - Kreuzer.
_BILD_GRUPPEN = {
    "frigate": (25, 31, 237, 324, 830, 831, 834, 893, 1022, 1283, 1527),
    "destroyer": (420, 541, 1305, 1534),
    "cruiser": (26, 358, 419, 540, 832, 833, 894, 906, 963, 1201, 1972),
    "battleship": (27, 381, 898, 900),
    "capital": (30, 485, 547, 659, 883, 1538, 4594, 5120),
    "industrial": (28, 380, 463, 513, 543, 902, 941, 1202, 4902),
}
_BILD_JE_GRUPPE = {g: b for b, gs in _BILD_GRUPPEN.items() for g in gs}
# Module, Munition, Drohnen, Subsysteme, Jaeger | alles rund um Strukturen
_BILD_JE_KATEGORIE = {7: "module", 8: "module", 18: "module", 32: "module",
                      87: "module", 22: "structure", 23: "structure",
                      39: "structure", 40: "structure", 46: "structure",
                      65: "structure", 66: "structure"}
PLAN_BILDER = tuple(_BILD_GRUPPEN) + ("module", "rig", "structure", "eve")


def plan_bild_klasse(category_id, group_id, rig_gruppen=()) -> str:
    """Bild-Klasse eines Items; "eve" = passt zu keinem Bild. Rein."""
    if category_id == 6:
        return _BILD_JE_GRUPPE.get(group_id, "eve")
    if category_id == 7 and group_id in (rig_gruppen or ()):
        return "rig"
    return _BILD_JE_KATEGORIE.get(category_id, "eve")


def plan_bild(enden, kategorien, rig_gruppen=(), je_run=None) -> str:
    """Wovon baut dieser Multi-Bauplan am meisten (emm1865)? Nutzer
    29.12.2026: "schauen von was am meisten gebaut wird ... baut ein Plan 5
    Battleshits und 20 Fregatten, dann kommt das BP_Frigattes als Bild".

    `enden` = [(type_id, Stueck)], `kategorien` wie `item_category_map`.
    Gezaehlt werden RUNS (`je_run` = {type_id: Stueck je Run}): ein Run
    Munition sind 5'000 Schuss und schluege sonst jedes Schiff. Gleichstand:
    was im Plan zuerst steht. Rein."""
    zahl = {}
    for tid, menge in enden or ():
        kat = (kategorien or {}).get(tid) or (None, None, None)
        b = plan_bild_klasse(kat[0], kat[1], rig_gruppen)
        je = max(1, int((je_run or {}).get(tid) or 1))
        zahl[b] = zahl.get(b, 0) + max(0, -(-int(menge or 0) // je))
    return max(zahl, key=zahl.get) if zahl else "eve"


# Standard-Rassen-IDs (feste EVE-Konstanten, seit Spielbeginn unverändert):
RACE_NAMES = {1: "Caldari", 2: "Minmatar", 4: "Amarr", 8: "Gallente"}


def bp_zu_produkt(recipes) -> dict:
    """{Blaupause: (Produkt, Aktivitaet)} fuer alles Baubare - Fertigung
    UND Reaktion; bei Kollision gewinnt die Fertigung. Aus "My blueprints"
    herausgeloest (emm1460), weil die Seite die Zuordnung auch OHNE Preise
    braucht. Rein."""
    aus = {}
    for pid, (bp_id, act, _q) in recipes.product_to_bp.items():
        if act in (MANUFACTURING, REACTION):
            if bp_id not in aus or act == MANUFACTURING:
                aus[bp_id] = (pid, act)
    return aus


def produkt_klasse(product_id, activity, reaction_products, gruppe) -> str:
    """"end" / "component" / "reaction" - die drei Haken von "My blueprints"
    (emm1460, EINE Stelle fuer die Zeilen mit und ohne Preise). Rein."""
    if activity == REACTION or product_id in reaction_products:
        return "reaction"
    if "Component" in (gruppe or "") or "Construction" in (gruppe or ""):
        return "component"
    return "end"


def tech_stufe(meta) -> str:
    """"T1" / "T2" / "T3" aus der meta_group_id des Produkts. Rein."""
    return {2: "T2", 14: "T3"}.get(meta, "T1")


def item_race_map() -> dict:
    """type_id -> race_id (1=Caldari, 2=Minmatar, 4=Amarr, 8=Gallente), nur für
    Items mit einer echten Rassen-Zuordnung (v.a. Schiffe) - andere (Module,
    Munition usw.) haben meist KEINE raceID in der SDE und fehlen hier
    entsprechend. Separat von item_category_map(), damit dessen bestehende
    3-Tupel-Auswertungen im restlichen Code unverändert bleiben."""
    if not os.path.exists(_db_path()):
        return {}
    try:
        with _conn() as c:
            return {r["type_id"]: r["race_id"]
                    for r in c.execute(
                        "SELECT type_id, race_id FROM item_cat WHERE race_id IS NOT NULL")}
    except Exception:
        return {}


def bp_science_skills_map() -> dict:
    """blueprint_id -> set(skill_id) der zeitrelevanten Science-Skills (je −1 %
    Fertigungszeit/Level). Leer, wenn die SDE (noch) keine solchen Daten hat –
    dann einmal „SDE laden“ (neuer SDE-Download) ausführen."""
    if not os.path.exists(_db_path()):
        return {}
    try:
        out = {}
        with _conn() as c:
            for r in c.execute(
                    "SELECT blueprint_id, skill_id FROM bp_science_skills"):
                out.setdefault(r["blueprint_id"], set()).add(r["skill_id"])
        return out
    except Exception:
        return {}


def bp_limit_geladen() -> bool:
    """True, wenn die Rezeptdaten die Run-Grenze je Kopie tragen (Tabelle
    `bp_limit`, emm1500). False bei Rezepten von vor diesem Stand - dann
    plant MoMa Kopien OHNE Obergrenze, und die Oberflaeche sagt es
    (emm1512). NUR LESEN."""
    if not os.path.exists(_db_path()):
        return False
    try:
        with _conn() as c:
            return c.execute(
                "SELECT 1 FROM bp_limit LIMIT 1").fetchone() is not None
    except Exception:
        return False


def bp_job_skills_map() -> dict:
    """(blueprint_id, activity_id) -> {skill_id: Mindeststufe} - welche Skills
    ein Charakter braucht, um diesen Job im Spiel ueberhaupt STARTEN zu
    koennen (SDE industryActivitySkills mit `level`; Fertigung, Reaktion,
    Kopieren, Invention). emm1068, Nutzer 27.11.2026: "MoMa soll ab jetzt
    auch darauf achten welcher charakter die noetigen skills ueberhaupt hat".
    Leer, wenn die SDE diese Daten (noch) nicht hat - dann einmal "Load
    recipes"; leer heisst: NICHTS wird eingeschraenkt.

    GEMERKT (emm1470) wie `item_category_map`: je Plan-Karte wurde die
    Tabelle mehrmals neu gelesen und bremste nebenher die Oberflaeche.
    NUR LESEN."""
    if not os.path.exists(_db_path()):
        return {}

    def _laden():
        out = {}
        with _conn() as c:
            for r in c.execute(
                    "SELECT blueprint_id, activity_id, skill_id, level "
                    "FROM bp_job_skills"):
                out.setdefault((int(r["blueprint_id"]), int(r["activity_id"])),
                               {})[int(r["skill_id"])] = int(r["level"] or 0)
        return out
    try:
        return _sde_merk("bp_job_skills", _laden)
    except Exception:
        return {}


def skills_fehlen(req, char_skills):
    """Welche Pflicht-Skills fehlen einem Charakter fuer EINEN Job?
    `req` = {skill_id: Mindeststufe}, `char_skills` = {skill_id: Stufe}
    (Schluessel int oder str - die Einstellungen speichern sie als Text).
    -> [(skill_id, noetig, vorhanden)], leer = er darf.
    "WIR WISSEN ES NICHT" IST NICHT "ES FEHLT" (Regel 1): ein Charakter ohne
    geladene Skills (leer/None) wird NICHT ausgeschlossen - dann gilt das
    bisherige Verhalten. Ein Skill, der in geladenen Skills nicht vorkommt,
    ist dagegen wirklich Stufe 0 (ESI listet nur injizierte Skills)."""
    if not req or not char_skills:
        return []
    out = []
    for sid, need in req.items():
        try:
            sid_i, need_i = int(sid), int(need or 0)
        except (TypeError, ValueError):
            continue
        _st = _skill_stufe(char_skills, sid_i) if need_i > 0 else need_i
        if _st < need_i:
            out.append((sid_i, need_i, _st))
    if out and not _norm_skill_keys(char_skills):
        return []                                # kein einziger lesbar
    return sorted(out)


# (emm1352) DATACORE-SKILLS, DIE IN DER NAMENSLISTE DES SDE-IMPORTS FEHLTEN.
# Die Liste dort (`_sci_names`) ist die der 20 Skills mit -1 % FERTIGUNGSZEIT
# je Stufe - fuer die Invention-Chance wurde sie mitbenutzt, und "Nanite
# Engineering" (gibt keine Fertigungszeit, ist aber Datacore-Skill) fehlte.
# NUTZER-MESSUNG 11.12.2026 im Spiel: Small Auxiliary Thrusters II mit
# Symmetry, Peanut Motor (Minmatar Encryption 5, Molecular 4, Nanite 4):
# 47,3 % - MoMa rechnete 42,8 % (34 % x 1,258, nur EIN Science-Skill),
# richtig ist 34 % x (1 + 5/40 + 8/30) = 47,3 %. Drei Gegenproben am selben
# Tag (beide Skills bekannt) passten auf die Nachkommastelle.
# 11442 = "Nanite Engineering": GEMESSEN in seiner SDE (Pflicht-Skill der
# Invention von 159 Blaupausen, Name ueber den ESI-Namens-Cache geprueft),
# nicht aus dem Gedaechtnis. Der Import nimmt den Skill kuenftig ueber den
# NAMEN auf; die Konstante traegt Datenbanken, die vorher geladen wurden.
# (emm1467) 22242 = "Capital Ship Construction" (Pflicht-Skill der Invention
# von 55 Blaupausen: Capital-Module, Jaeger, XL-Waffen) zaehlt als DRITTER
# Skill mit /30 mit. ZWEI NUTZER-MESSUNGEN 16.12.2026 im Spiel, Siren I ohne
# Decryptor, beide Encryption 4 / Graviton 4 / Electronic 4: Peanut Motor
# (Capital 3) 49,9 %, Elrasier (Capital 2, vom Nutzer im Spiel geprueft)
# 48,7 % - MoMa rechnete bei beiden 46,5 %. Meine Aussage in emm1352 ("Pflicht-,
# aber kein Datacore-Skill, gehoert nicht hinein") war ungemessen und falsch.
# NUR GEMESSENES: dieselbe Luecke haben Outpost Construction (40 Blaupausen),
# Subsystem-Technology-, Triglavian- und Upwell-Skills - im Spiel UNGEMESSEN.
# Eine zu HOCH gerechnete Chance kauft zu wenig Datacores (Regel 3).
INV_SCIENCE_NACHTRAG = frozenset({11442, 22242})


def bp_invention_skills_map() -> dict:
    """blueprint_id (T1-BP, das für Invention genutzt wird) -> {"encryption":
    skill_id oder None, "science": [skill_id, ...]} - die Skills, die laut SDE
    (industryActivitySkills, activityID=INVENTION) für die Erfolgschance
    dieses Items zählen. Leer, wenn die SDE (noch) keine solchen Daten hat."""
    if not os.path.exists(_db_path()):
        return {}
    try:
        out = {}
        with _conn() as c:
            for r in c.execute(
                    "SELECT blueprint_id, skill_id, is_encryption "
                    "FROM bp_invention_skills"):
                d = out.setdefault(r["blueprint_id"], {"encryption": None, "science": []})
                if r["is_encryption"]:
                    d["encryption"] = r["skill_id"]
                else:
                    d["science"].append(r["skill_id"])
            # (emm1352) NACHTRAG aus den Pflicht-Skills der Invention
            # (`bp_job_skills`, Aktivitaet 8): nur die Skills aus
            # INV_SCIENCE_NACHTRAG, nur fuer Blaupausen, die die Tabelle
            # schon kennt. Fehlt `bp_job_skills` (alte Datenbank), bleibt
            # es beim bisherigen Stand.
            try:
                for r in c.execute(
                        "SELECT blueprint_id, skill_id FROM bp_job_skills "
                        "WHERE activity_id=?", (INVENTION,)):
                    _sid = int(r["skill_id"])
                    if _sid not in INV_SCIENCE_NACHTRAG:
                        continue
                    d = out.get(r["blueprint_id"])
                    if d is not None and _sid not in d["science"]:
                        d["science"].append(_sid)
            except sqlite3.Error:
                pass
        return out
    except Exception:
        return {}


def invention_skill_modifier(bp_id, char_skills, invention_skills_map):
    """Offizielle EVE-Formel: SkillModifier = 1 + Encryption-Level/40 +
    (Summe der Science-Skill-Level)/30 - multipliziert
    direkt auf die Basis-Erfolgschance (VOR dem Decryptor-Modifikator).
    Meist sind es zwei Science-Skills, bei Capital-Teilen und Jaegern DREI
    (emm1467, im Spiel gemessen - s. INV_SCIENCE_NACHTRAG); bis dahin
    zaehlten nur die zwei hoechsten.
    Ohne SDE-Daten für dieses Blueprint (invention_skills_map leer) oder ohne
    Charakter-Skilldaten: 1.0 (keine Änderung, alter Pfad bleibt aktiv statt
    zu raten). char_skills: {skill_id: level}, normalisierte int-Keys."""
    info = (invention_skills_map or {}).get(bp_id)
    if not info:
        return 1.0
    cs = char_skills or {}
    enc_id = info.get("encryption")
    enc_level = int(cs.get(enc_id, 0) or 0) if enc_id else 0
    sci_sum = sum(int(cs.get(sid, 0) or 0) for sid in (info.get("science") or []))
    return 1.0 + enc_level / 40.0 + sci_sum / 30.0


def invention_best_modifier(bp_id, invention_skills_map):
    """Der hoechste Skill-Faktor dieser T1-Blaupause: alles Stufe 5
    (emm1467). EINE Stelle fuer den Best-Case-Boden im Swing-Scan und die
    Obergrenze beim Zurueckrechnen - vorher stand dort fest "zwei
    Science-Skills" (1 + 5/40 + 10/30). Ohne Daten zur Blaupause gelten
    weiter zwei."""
    info = (invention_skills_map or {}).get(bp_id) or {}
    n = max(2, len(info.get("science") or []))
    return 1.0 + 5 / 40.0 + 5 * n / 30.0


def item_volume_map(type_ids=None) -> dict:
    """type_id -> packaged volume (m³) from the SDE. Uses invVolumes (packaged/
    cargo size) when the SDE has it — this is what matters for freight, and is
    the ONLY correct value for ships/capital modules (their invTypes volume is
    the as-fit size, e.g. ~15'000 m³ for a Vagabond vs. ~2'500 m³ packaged).
    Falls back to the invTypes volume when no packaged value is in the SDE
    (some SDE conversions don't ship invVolumes, or miss individual items —
    in that case ships will be overstated here; re-load the SDE to check).
    Empty if the SDE predates the volume column (re-load fixes it)."""
    if not os.path.exists(_db_path()):
        return {}

    def _laden():
        with _conn() as c:
            return {r["type_id"]: (r["v"] or 0.0) for r in c.execute(
                "SELECT type_id, COALESCE(packaged_volume, volume) AS v FROM item_cat "
                "WHERE COALESCE(packaged_volume, volume) IS NOT NULL")}
    try:
        alle = _sde_merk("volumen", _laden)
        if not type_ids:
            return dict(alle)
        aus = {t: alle[t] for t in (int(x) for x in type_ids) if t in alle}
    except Exception:
        return {}
    # (emm1627) wo die SDE nur die aufgebaute Groesse kennt, gilt das
    # gepackte ESI-Volumen, wenn es schon im Cache liegt - so zeigt auch die
    # Einkaufsliste bei einem Schiff nicht mehr 20'000 statt 2'500 m³.
    try:
        _auf = ships_with_unpackaged_volume(list(aus))
        if _auf:
            from . import store as _st1627
            for t, v in _st1627.cached_volumes(sorted(_auf)).items():
                if v:
                    aus[t] = v
    except Exception:
        pass
    return aus


def transport_estimate(buy: dict, volumes: dict, capacity_m3: float = 0.0,
                        mode: str = None, rate_per_m3: float = 0.0,
                        trip_cost: float = 0.0) -> dict:
    """Cargo volume + transport cost for a buy-list (type_id -> qty).

    volumes: type_id -> m³/unit (from item_volume_map). Items with an unknown
    volume count as 0 m³ and are listed in "missing" (SDE has no volume for
    them yet, or they're not in the buy list's category coverage).
    capacity_m3: cargo capacity per trip, e.g. ~350'000 m³ for one jump
    freighter. 0/None = unbegrenzt (no trip count, no over-capacity warning).
    BEIDE Kostenarten zaehlen IMMER und werden ADDIERT (Nutzer-Fall: ein
    Frachtdienst nach ISK/m3 UND zusaetzlich eigene Spruenge mit dem
    Jumpfrachter, deren Fuel als Pauschale pro Fahrt anfaellt):
        cost = total_volume * rate_per_m3  +  trips * trip_cost
    Ein Wert von 0 faellt dabei einfach weg - kein Entweder/Oder mehr.
    `mode` ist nur noch fuer Altaufrufer da: "per_m3" bzw. "per_trip"
    blenden die jeweils ANDERE Komponente aus (altes Verhalten).
    """
    total = 0.0
    missing = []
    for tid, qty in (buy or {}).items():
        v = volumes.get(tid)
        if v is None:
            missing.append(tid)
            v = 0.0
        total += float(v) * float(qty)
    cap = float(capacity_m3 or 0)
    trips = (int(-(-total // cap)) if cap > 0 else (1 if total > 0 else 0))
    over_capacity = bool(cap > 0 and total > cap)
    _c_m3 = total * float(rate_per_m3 or 0)
    # "OWN TRIP" IST EIN EINMALIGER BETRAG (emm1135, Nutzer 29.11.2026: "die
    # pauschale ist gemeint meine Fahrt, ich fahre einmal fuer 50 mio. nicht
    # pro trip, das ist einfach ein einziger pauschalbetrag" / "ja das ist
    # immer einmalig"). Bis dahin: mal der Fahrtenzahl - bei ihm 2 x 50 Mio.
    _c_trip = float(trip_cost or 0) if total > 0 else 0.0
    if mode == "per_trip":
        _c_m3 = 0.0            # Altverhalten
    elif mode == "per_m3":
        _c_trip = 0.0          # Altverhalten
    cost = _c_m3 + _c_trip
    return {"volume": total, "capacity": cap, "trips": trips,
            "over_capacity": over_capacity, "cost": cost,
            "cost_m3": _c_m3, "cost_trip": _c_trip,
            "missing_volume": missing}


def freight_adjusted_price_fn(price_fn, volumes, rate_per_m3):
    """Kaufpreis INKLUSIVE Frachtaufschlag (Nutzer-Wunsch).

    Ohne das entscheidet `production_plan`/`build_cost` pro Knoten allein
    ueber den reinen Marktpreis - dass eine Variante deutlich mehr Frachtraum
    frisst, sah das Tool nicht. Der Aufschlag `Volumen x ISK/m3` macht die
    Entscheidung frachtbewusst, OHNE die Entscheidungslogik anzufassen: sie
    rechnet einfach mit dem LANDEPREIS statt dem Hub-Preis.

    NUR die ISK/m3-Komponente laesst sich so verteilen. Eine Pauschale pro
    Fahrt ist eine Sprungfunktion (ein einzelnes Item kostet nichts extra,
    bis es die Fahrt kippt) - die bleibt bewusst eine Kostenposition auf
    Plan-Ebene und wird NICHT pro Item umgelegt.

    rate_per_m3 = 0 -> die Original-Funktion wird unveraendert zurueckgegeben
    (kein Wrapper, keine Kosten, kein Verhaltensunterschied).
    """
    rate = float(rate_per_m3 or 0)
    if rate <= 0:
        return price_fn
    vols = volumes or {}

    def _fn(tid):
        p = price_fn(tid)
        if p is None:
            return None
        return float(p) + float(vols.get(tid, 0) or 0) * rate
    return _fn


# ---------------------------------------------------------------------------
# MULTI-HUB-EINKAUF PRO BAUPLAN, Teil 2a (emm722, Nutzer 25.10.2026:
# "1. ja genau auch Compresste Erze Logik muss greiffen / 2. marktiefe
# orderstaerke sehr wichtig orderleiter / 3. Hubs muessen beide auf
# aktuellen Preis stand gescannt weren koennen"). Drei PURE Funktionen -
# die Daten (Orderbuecher je Hub) holt die UI ueber die laengst
# vorhandenen Abruf-Wege (esi.fetch_type_orders je Item am NPC-Hub,
# _structure_books fuer Spielerstrukturen); hier steht nur die
# Aggregations-Logik, testbar ohne Netz (Regel 9: kein neuer Fetch-Code).
# ---------------------------------------------------------------------------

def multihub_leiter(buecher, tid, fracht_je_hub=None, vol=0.0):
    """Zusammengelegte, hub-markierte VERKAUFS-Leiter fuer EIN Item.

    buecher       = {hub_key: {type_id: [(preis, menge), ...]}}
    fracht_je_hub = {hub_key: ISK/m3} - die hub-EIGENE Fracht (Nutzer-
                    Vorgabe aus OFFENE_PUNKTE Punkt B: "die guenstigere
                    Quelle inkl. hub-eigener Fracht"); fehlende Hubs = 0.
    vol           = Volumen des Items (m3/Stueck).

    Rueckgabe: [(landepreis, menge, hub_key, rohpreis), ...] AUFSTEIGEND
    nach LANDEPREIS (rohpreis + vol x Fracht des Hubs) - wer die Leiter
    von vorn abtraegt, kauft automatisch mengenbewusst am jeweils
    guenstigeren Ort (Markttiefe statt Bestpreis-Falle: deckt die
    billigste Order in Hub A nur 200 von 500 Stueck, uebernimmt ab da
    die naechstguenstigere Order - egal aus welchem Hub)."""
    eintraege = []
    _vol = float(vol or 0.0)
    for _hub, _book in (buecher or {}).items():
        try:
            _rate = float((fracht_je_hub or {}).get(_hub, 0) or 0)
        except (TypeError, ValueError):
            _rate = 0.0
        for _preis, _menge in ((_book or {}).get(int(tid)) or []):
            try:
                _p = float(_preis)
                _m = int(_menge)
            except (TypeError, ValueError):
                continue
            if _p <= 0 or _m <= 0:
                continue
            eintraege.append((_p + _vol * _rate, _m, _hub, _p))
    eintraege.sort(key=lambda e: (e[0], e[3]))
    return eintraege


def multihub_split(leiter, menge):
    """Bedarf ueber die zusammengelegte Leiter abtragen (Markttiefe).

    Rueckgabe: ({hub_key: (stueck, kosten_roh, kosten_mit_fracht)}, rest).
    rest > 0 heisst: beide Hubs zusammen haben zu wenig auf dem Markt -
    der Aufrufer sagt das SICHTBAR, statt still mit dem letzten Preis
    weiterzurechnen (Regel 3/6)."""
    offen = int(menge or 0)
    out = {}
    for _lp, _m, _hub, _roh in (leiter or []):
        if offen <= 0:
            break
        _n = min(offen, _m)
        _d = out.setdefault(_hub, [0, 0.0, 0.0])
        _d[0] += _n
        _d[1] += _n * _roh
        _d[2] += _n * _lp
        offen -= _n
    return {h: (v[0], v[1], v[2]) for h, v in out.items()}, offen


def multihub_split_ganz(leiter, menge):
    """Wie `multihub_split`, aber fuer die GANZE Menge (emm1815): was die
    Hubs zusammen nicht anbieten, zaehlt beim Hub der teuersten bekannten
    Order. Dort bewerten `multihub_pfn` und `multihub_kosten_fuer_buy` den
    Rest schon immer - nur seine FRACHT fehlte, die Baukosten waren bei
    duennem Markt zu niedrig. Fuer Kosten und Fracht; die Einkaufslisten je
    Hub nehmen weiter `multihub_split` (kaufen kann man den Rest dort nicht).
    -> {hub_key: (stueck, kosten_roh, kosten_mit_fracht)}. Rein."""
    teile, rest = multihub_split(leiter, menge)
    if rest > 0 and leiter:
        _lp, _m, _hub, _roh = leiter[-1]
        n, roh, mit = teile.get(_hub, (0, 0.0, 0.0))
        teile[_hub] = (n + rest, roh + rest * _roh, mit + rest * _lp)
    return teile


def multihub_pfn(basis_fn, buecher, fracht_je_hub=None, volumes=None,
                 mit_fracht=False, mengen=None):
    """Kaufpreis-Funktion ueber MEHRERE Hubs - fuer production_plan/
    build_cost, dieselbe Schnittstelle wie `freight_adjusted_price_fn`.

    Je Item der GUENSTIGSTE Einstieg der zusammengelegten Leiter
    (Vergleich IMMER inkl. hub-eigener Fracht - das ist die Hub-WAHL);
    `mit_fracht` entscheidet nur, ob der zurueckgegebene PREIS den
    Frachtanteil traegt (True = Landepreis, wie der bestehende
    "Frachtkosten entscheiden mit"-Schalter) oder der rohe Orderpreis
    (False - die Fracht bleibt dann wie bisher eine Kostenposition auf
    Plan-Ebene). Items OHNE Order an beiden Hubs fallen auf `basis_fn`
    zurueck (der gescannte Hub) - kein Fehler, kein None-Crash; genau der
    Fallback aus OFFENE_PUNKTE Punkt B. Leere `buecher` -> basis_fn
    unveraendert (kein Wrapper, kein Verhaltensunterschied).

    `mengen` = {type_id: Stueck} (emm1217, Nutzer 03.12.2026: "Mit multi
    Hub aktiv habe ich weniger Profit, warum?"). GEMESSEN an seinem Plan:
    Compressed Mercoxit bekam 18'360 ISK - den Preis EINER Order ueber 82
    Stueck an einer Struktur; gebraucht wurden 31'800, die in Wahrheit
    767 Mio kosten statt 588 Mio. Der Plan kaufte deshalb Erz, das teurer
    war als das Mineral, und `mat_cost` lag 137 Mio zu tief. Mit `mengen`
    gibt die Funktion fuer diese Items den DURCHSCHNITTSPREIS fuer genau
    diese Menge ueber die zusammengelegte Leiter zurueck (dieselbe
    Reihenfolge wie `multihub_split`); reicht die Tiefe nicht, zaehlt der
    Rest zum teuersten bekannten Angebot (wie `ladder_detail_for_buy`).
    Items ohne Menge behalten den guenstigsten Einstieg."""
    if not buecher:
        return basis_fn
    vols = volumes or {}
    _mengen = {}
    for _k, _v in (mengen or {}).items():
        try:
            if int(_v or 0) > 0:
                _mengen[int(_k)] = int(_v)
        except (TypeError, ValueError):
            continue

    def _fn(tid):
        _leiter = multihub_leiter(buecher, tid, fracht_je_hub,
                                  vols.get(tid, 0) or 0)
        if not _leiter:
            return basis_fn(tid)
        try:
            _q = _mengen.get(int(tid), 0)
        except (TypeError, ValueError):
            _q = 0
        if _q > 0:
            _offen = _q
            _sum = 0.0
            for _lp, _m, _hub, _roh in _leiter:
                if _offen <= 0:
                    break
                _n = min(_offen, _m)
                _sum += _n * (_lp if mit_fracht else _roh)
                _offen -= _n
            if _offen > 0:
                _lp, _m, _hub, _roh = _leiter[-1]
                _sum += _offen * (_lp if mit_fracht else _roh)
            return _sum / _q
        _lp, _m, _hub, _roh = _leiter[0]
        return _lp if mit_fracht else _roh
    return _fn


def multihub_mengen(*kauflisten):
    """{type_id: Stueck} fuer `multihub_pfn(mengen=...)` - je Item die
    GROESSTE Menge aus den uebergebenen Kauflisten (emm1217).

    Der Bauplan gibt zwei Listen herein: den Einkauf VOR dem Reprocessing
    (voller Mineralbedarf) und DANACH (mit den Erzen). So bekommt ein
    Mineral den Preis fuer seine ganze Menge und ein Erz den Preis fuer
    die Menge, die der Plan wirklich davon kaufen will."""
    out = {}
    for _liste in kauflisten:
        for _t, _q in (_liste or {}).items():
            try:
                _ti, _qi = int(_t), int(round(float(_q or 0)))
            except (TypeError, ValueError):
                continue
            if _qi > out.get(_ti, 0):
                out[_ti] = _qi
    return out


def multihub_kosten_fuer_buy(buy, buecher, fracht_je_hub=None, volumes=None):
    """Was die Einkaufsliste ueber die Orderbuecher der Kauf-Hubs WIRKLICH
    kostet (emm1217) - dieselben Bausteine wie die Karte "Buy from" und
    die Fracht-Anteile: `multihub_leiter` + `multihub_split`.

    Rueckgabe {"mat_cost": rohe Orderpreise ohne Fracht, "short_materials":
    [{type_id, needed, available, short}] (Rest zum teuersten bekannten
    Angebot gerechnet), "ohne_buch": {type_id: Stueck} - diese Posten hat
    kein Hub im Buch, der Aufrufer bewertet sie wie bisher,
    "mit_buch": Anzahl Posten mit Buch}."""
    vols = volumes or {}
    mat = 0.0
    shorts = []
    ohne = {}
    mit = 0
    for _t, _q in (buy or {}).items():
        try:
            _qi = int(round(float(_q or 0)))
        except (TypeError, ValueError):
            continue
        if _qi < 1:
            continue
        _leiter = multihub_leiter(buecher, _t, fracht_je_hub,
                                  vols.get(_t, 0) or 0)
        if not _leiter:
            ohne[_t] = _qi
            continue
        mit += 1
        _teile, _rest = multihub_split(_leiter, _qi)
        mat += sum(_x[1] for _x in _teile.values())
        if _rest > 0:
            mat += _rest * _leiter[-1][3]
            shorts.append({"type_id": _t, "needed": _qi,
                           "available": _qi - _rest, "short": _rest})
    return {"mat_cost": mat, "short_materials": shorts, "ohne_buch": ohne,
            "mit_buch": mit}


def fracht_mindest(volumen, kosten_m3, min_vol, pauschale) -> float:
    """MINDESTVOLUMEN eines Frachtdienstes (emm961, Nutzer 21.11.2026: "Viele
    Jumpfrachter service bieten zbsp 445isk per Kubik an ... hat man jetzt
    aber nur sehr wenig kubik ... bis zu min. Volume von 50000 Kubik kostet
    es einfach eine feste pauschale von 20millionen").

    Rueckgabe: der ZUSCHLAG, der zu den schon gerechneten ISK/m3-Kosten
    (`kosten_m3` = Satz x Volumen) dazukommt, damit die Strecke bis
    `min_vol` die `pauschale` kostet. 0, wenn nichts transportiert wird,
    eine der beiden Angaben fehlt oder das Volumen ueber dem Mindestvolumen
    liegt. Nie negativ (Regel 3: lieber zu viel): liegt Satz x Volumen
    knapp unter dem Mindestvolumen schon UEBER der Pauschale, bleibt es
    beim Satz - die Fracht wird durch diese Angabe nie billiger."""
    try:
        v = float(volumen or 0)
        mv = float(min_vol or 0)
        p = float(pauschale or 0)
        k = float(kosten_m3 or 0)
    except (TypeError, ValueError):
        return 0.0
    if v <= 0 or mv <= 0 or p <= 0 or v > mv:
        return 0.0
    return max(0.0, p - k)


def fracht_fuhren(volumen, satz, cap=0.0, min_vol=0.0, pauschale=0.0) -> dict:
    """FRACHT JE FUHRE (emm1146, Nutzer 01.12.2026: "ja es ist immer je
    Fure"). Ein Frachtdienst nimmt hoechstens `cap` m3 je Auftrag; was
    darueber liegt, braucht weitere Fuhren - und JEDE Fuhre kostet
    Satz x ihr Volumen, mindestens aber die `pauschale`, wenn sie unter dem
    Mindestvolumen `min_vol` bleibt (`fracht_mindest`, dieselbe Regel wie
    bisher - nur je Fuhre statt fuer die ganze Lieferung).

    Sein Beispiel: 4'561'500 m3 Endprodukte, 350'000 m3 je Fuhre, 450 ISK/m3,
    10 Mio unter 50'000 m3 -> 14 Fuhren; die letzte hat 11'500 m3 und kostet
    die 10 Mio statt 5'175'000 -> 2'057'500'000 ISK.

    Rueckgabe {"fuhren", "volumen", "kosten_m3" (Satz x Volumen),
    "zuschlag" (Summe der Minimum-Zuschlaege), "kosten", "letzte_m3"}.
    Ohne Satz oder ohne Volumen kostet nichts (kein Frachtdienst = auch
    kein Minimum). `cap` <= 0: EINE Fuhre mit allem (wie bisher)."""
    leer = {"fuhren": 0, "volumen": 0.0, "kosten_m3": 0.0, "zuschlag": 0.0,
            "kosten": 0.0, "letzte_m3": 0.0}
    try:
        v = float(volumen or 0)
        r = float(satz or 0)
        c = float(cap or 0)
    except (TypeError, ValueError):
        return leer
    if v <= 0 or r <= 0:
        return leer
    if c <= 0:
        voll, rest = 0, v
    else:
        voll = int(v // c)
        rest = v - voll * c
        if rest <= 1e-9:               # geht genau auf: keine Rest-Fuhre
            voll, rest = voll - 1, c
    z = 0.0
    if voll > 0:
        z += voll * fracht_mindest(c, r * c, min_vol, pauschale)
    z += fracht_mindest(rest, r * rest, min_vol, pauschale)
    return {"fuhren": voll + 1, "volumen": v, "kosten_m3": r * v,
            "zuschlag": z, "kosten": r * v + z, "letzte_m3": rest}
def multihub_pauschal_wahl(buecher, bedarf, volumes, fracht_je_hub,
                           min_vol, pauschale, cap=0.0) -> set:
    """Welche Kauf-Hubs LOHNEN sich wegen der Mindestvolumen-Pauschale nicht?

    Nutzer 21.11.2026: "Kauft man Items ueber mehrere Hubs lohnt es sich
    vielleicht nicht 10 Tritanium oder so auf einem anderen Hub zu kaufen
    nur weil der Preis da guenstiger ist, die Pauschaltransportkosten
    wuerden dann dazu fuehren dass man diese 10 tritanium dann doch am
    selben hub kauft".

    buecher  = {hub: {tid: [(preis, menge), ...]}} - ALLE gescannten Hubs
    bedarf   = {tid: stueck} (die Einkaufsliste MIT Puffer)
    Rueckgabe: Menge der Hub-Schluessel, die man besser WEGLAESST.

    Gerechnet wird mit DENSELBEN Bausteinen wie Preis, Fracht und
    Kopier-Knoepfe (`multihub_leiter`/`multihub_split`, Regel 9): fuer jede
    Teilmenge der Hubs die Summe der Landepreise plus je Hub MIT Fracht der
    Zuschlag aus `fracht_mindest`. Ein Hub faellt nur weg, wenn die Summe
    dadurch ECHT kleiner wird UND dabei kein Stueck mehr unversorgt bleibt
    als mit allen Hubs (sonst wuerde Material fehlen - Regel 3). Bei
    Gleichstand bleiben mehr Hubs. Ohne Angaben oder bei mehr als acht
    Hubs: leere Menge (nichts wird ausgeschlossen)."""
    try:
        mv = float(min_vol or 0)
        p = float(pauschale or 0)
    except (TypeError, ValueError):
        return set()
    hubs_alle = [str(h) for h in (buecher or {})]
    if mv <= 0 or p <= 0 or len(hubs_alle) < 2 or len(hubs_alle) > 8:
        return set()
    raten = {}
    for h in hubs_alle:
        try:
            raten[h] = float((fracht_je_hub or {}).get(h, 0) or 0)
        except (TypeError, ValueError):
            raten[h] = 0.0
    # Nur ein Hub MIT Fracht kann unter die Pauschale fallen.
    kandidaten = [h for h in hubs_alle if raten[h] > 0]
    if not kandidaten:
        return set()
    b_str = {str(h): bk for h, bk in (buecher or {}).items()}

    def _summe(aktiv):
        teil = {h: b_str[h] for h in aktiv}
        landung = 0.0
        rest = 0
        vol_h = {}
        fr_h = {}
        for tid, menge in (bedarf or {}).items():
            try:
                q = int(menge or 0)
                v = float((volumes or {}).get(tid, 0) or 0)
            except (TypeError, ValueError):
                continue
            if q <= 0:
                continue
            lt = multihub_leiter(teil, int(tid), raten, v)
            sp, offen = multihub_split(lt, q)
            rest += int(offen)
            for h, (n, _roh, mit) in sp.items():
                landung += mit
                vol_h[h] = vol_h.get(h, 0.0) + n * v
                fr_h[h] = fr_h.get(h, 0.0) + n * v * raten.get(h, 0.0)
        # (emm1146) JE FUHRE: mit Frachtraum `cap` zaehlt das Minimum fuer
        # jede Fuhre einer Strecke, nicht nur fuer die ganze Lieferung.
        zuschlag = sum(fracht_fuhren(vol_h[h], raten.get(h, 0.0), cap, mv,
                                     p)["zuschlag"]
                       for h in vol_h if raten.get(h, 0.0) > 0)
        return landung + zuschlag, rest

    basis, rest_basis = _summe(hubs_alle)
    bestes, weg = basis, set()
    import itertools as _it
    for k in range(1, len(kandidaten) + 1):
        for raus in _it.combinations(sorted(kandidaten), k):
            aktiv = [h for h in hubs_alle if h not in raus]
            if not aktiv:
                continue
            s, r = _summe(aktiv)
            if r > rest_basis:
                continue           # dann fehlte Material - nie weglassen
            if s < bestes - 1e-6:
                bestes, weg = s, set(raus)
    return weg


def ships_with_unpackaged_volume(type_ids) -> set:
    """type_ids (aus category 6 Ship / 65 Structure) deren SDE-Zeile KEIN
    packaged_volume (invVolumes) hat — item_volume_map() musste dann auf die
    AS-FIT-Größe zurückfallen, die für Fracht viel zu groß ist (z.B. Vagabond
    ~15'000 m³ as-fit vs. ~2'500 m³ gepackt). Zum Warnen, bevor man den
    Frachtraum-Zahlen für Schiffe/Strukturen im Plan blind vertraut.

    (emm1627) AUCH CAPITAL-MODULE UND CONTAINER: gemessen an 7'290 ESI-
    Volumen weichen ausser den Schiffen genau die Module ab 1'000 m³ ab
    (25000mm Plates, 10000MN Afterburner: 4'000 statt 1'000 m³ gepackt) und
    die Container - Capital-Module trugen die vierfache Fracht."""
    ids = list(type_ids or [])
    if not os.path.exists(_db_path()) or not ids:
        return set()

    def _laden():
        with _conn() as c:
            return {r["type_id"] for r in c.execute(
                "SELECT type_id FROM item_cat WHERE packaged_volume IS NULL "
                "AND (category_id IN (2,6,65) "
                "     OR (category_id = 7 AND volume >= 1000))")}
    try:
        return _sde_merk("ungepackt", _laden) & {int(t) for t in ids}
    except Exception:
        return set()


def item_meta_level_map() -> dict:
    """type_id -> metaLevel (0 = base T1, 1-4 = named 'Compact/Enduring/...'
    modules). Empty if the SDE predates the meta_level column (re-load fixes it)."""
    if not os.path.exists(_db_path()):
        return {}
    try:
        with _conn() as c:
            return {r["type_id"]: (r["meta_level"] or 0)
                    for r in c.execute(
                        "SELECT type_id, meta_level FROM item_cat "
                        "WHERE meta_level IS NOT NULL")}
    except Exception:
        return {}


def _gids_matching_from(names_by_gid, substrings) -> set:
    """group_ids, deren Name eines der Teilworte enthaelt - EIN Helfer fuer
    alle Gruppenregeln (LP-gesperrt, Capital-Bau-Teile, Booster), statt
    dreimal derselben Schleife (Arbeitsregel 9). PURE Funktion, ohne DB
    testbar; leere Eingabe -> leeres Set (Schutzgitter der Aufrufer)."""
    out = set()
    for gid, name in (names_by_gid or {}).items():
        low = (name or "").lower()
        if any(sub in low for sub in substrings):
            out.add(gid)
    return out


def _booster_gids_from(names_by_gid) -> set:
    """Booster-/Drogen-Gruppen ("Booster" im Gruppennamen). Nutzer: "Drogen
    und Booster haben im Reaktionen-Preset nix verloren" - die "Pure ..."-
    Booster sind SDE-Reaktionsprodukte (Gas -> Reaktion -> Pure Booster)
    und tauchten deshalb dort auf; gemeint sind mit dem Preset aber die
    Mond-/Hybrid-Ketten."""
    # NACHGEMESSEN (Nutzer-Screenshot: Booster standen weiter im
    # Reaktionen-Preset): die "Pure ..."-Booster heissen in der SDE-Gruppe
    # NICHT "Booster", sondern "Biochemical Material" (Gruppe 712, enthaelt
    # laut Item-DB ausschliesslich Pure-Booster). "booster" bleibt fuer die
    # Endprodukt-Gruppe drin, falls sie je als Reaktionsprodukt auftaucht.
    return _gids_matching_from(names_by_gid,
                               ("booster", "biochemical material"))


def booster_group_ids() -> set:
    """group_ids der Booster-Gruppen aus der lokalen SDE (Schutzgitter wie
    bei den Schwester-Funktionen: leere Tabelle -> nichts filtern)."""
    if not os.path.exists(_db_path()):
        return set()
    try:
        with _conn() as c:
            rows = {r["group_id"]: r["name"]
                    for r in c.execute("SELECT group_id, name FROM group_name")}
        return _booster_gids_from(rows)
    except Exception:
        return set()


def _container_gids_from(names_by_gid) -> set:
    """Gruppen ECHTER Behaelter - PURE Funktion, ohne DB testbar.

    NUTZER-BEFUND 15.09.2026: "das Portfolio trackt nur Items in Station
    Containern und in keinen anderen Containern". Der Grund lag darin, dass
    ein Behaelter bisher NICHT an seinem Typ erkannt wurde, sondern daran,
    dass sein Inhalt die ESI-Markierung `Unlocked`/`Locked` trug - und die
    tragen nur die abschliessbaren Station-Container. Was ein Freight
    Container meldet, weiss von aussen niemand sicher; deshalb wird der
    BEHAELTER erkannt, nicht sein Inhalt.

    Kriterium ist der Gruppenname ("... Container"), wie bei den
    Schwesterregeln - keine gepflegte Item-Liste, die bei jedem EVE-Update
    veraltet. Blaupausen fliegen raus ("Container Blueprints").

    "FREIGHT" DARF NICHT DAS KRITERIUM SEIN: die Gruppen "Freighter",
    "Jump Freighter" und "Irregular Freighter" sind SCHIFFE. Nur "container"
    im Namen trifft sie nicht - "Freight Container" dagegen schon.

    Gemessen an der mitgelieferten SDE: Cargo Container, Secure Cargo
    Container, Audit Log Secure Container, Freight Container, Spawn/Mission/
    Scatter/Irregular/Salvage Container.
    """
    out = set()
    for gid, name in (names_by_gid or {}).items():
        low = (name or "").lower()
        if "container" in low and "blueprint" not in low:
            out.add(gid)
    return out


def _gruppen_namen() -> dict:
    """{group_id: Name} aus der SDE, gemerkt (emm1871). GEMESSEN: der
    Bestandsabruf las die Tabelle je Charakter zweimal und nahm dem Fenster
    dabei die Rechenzeit weg. NUR LESEN."""
    def _lesen():
        with _conn() as c:
            return {r["group_id"]: r["name"] for r in c.execute(
                "SELECT group_id, name FROM group_name")}
    return _sde_merk("gruppen_namen", _lesen)


def container_group_ids() -> set:
    """group_ids der Behaelter-Gruppen aus der lokalen SDE (Schutzgitter wie
    bei den Schwesterfunktionen: keine Datenbank -> leeres Set. Dann gilt
    wieder allein die alte Inhalts-Regel, statt gar nichts zu finden)."""
    if not os.path.exists(_db_path()):
        return set()
    try:
        return _container_gids_from(_gruppen_namen())
    except Exception:
        return set()


# FRACHTSCHIFFE (emm1243, Nutzer 04.12.2026: "frachter jump freigher und alle
# Hauler genau"). Die Gruppen-NAMEN aus der SDE, gelesen am 04.12.2026 in
# seiner Rezeptdatenbank (28 Hauler, 380 Deep Space Transport, 513 Freighter,
# 902 Jump Freighter, 1202 Blockade Runner). Genaue Namen, damit weder die
# NPC-Gruppen ("Asteroid ... Hauler") noch die Blaupausen-Gruppen
# ("Freighter Blueprint") mitkommen. Orca/Rorqual gehoeren NICHT dazu.
FRACHTER_GRUPPEN = ("Hauler", "Deep Space Transport", "Blockade Runner",
                    "Freighter", "Jump Freighter")


def _frachter_gids_from(names_by_gid) -> set:
    """Gruppen der Frachtschiffe - PURE Funktion, ohne DB testbar."""
    return {gid for gid, name in (names_by_gid or {}).items()
            if str(name or "") in FRACHTER_GRUPPEN}


def frachter_type_ids() -> set:
    """type_ids aller Frachter und Hauler - fuer den Laderaum-Bestand des
    Bauplans (`esi.laderaum_an_orten`). Leeres Set ohne SDE: dann zaehlt
    kein Laderaum, wie vor emm1243."""
    if not os.path.exists(_db_path()):
        return set()
    try:
        gids = _frachter_gids_from(_gruppen_namen())
        if not gids:
            return set()
        return set(_sde_merk("frachter_typen", lambda: {
            t for t, v in item_category_map().items() if v[1] in gids}))
    except Exception:
        return set()


def container_type_ids() -> set:
    """type_ids ALLER Behaelter-Typen - das, was der Assets-Abruf braucht.

    Leeres Set, wenn die SDE fehlt: der Aufrufer faellt dann auf die alte
    Inhalts-Regel zurueck (Station-Container werden also weiter erkannt).
    """
    gids = container_group_ids()
    if not gids:
        return set()
    try:
        return set(_sde_merk("behaelter_typen", lambda: {
            t for t, v in item_category_map().items() if v[1] in gids}))
    except Exception:
        return set()


# ---- Reprocessing-Ausgang (1.0.9, Vorbereitung) ------------------------------
# Datengrundlage fuer zwei kommende Rechenwege (Nutzer, 17.09.2026):
#   A) Unrefined-Reaktionen: Prismaticite + Gas -> "Unrefined X" -> reprocess
#      -> Mineral X   (1 Eingang -> 1 Mineral)
#   B) Compressed Ore statt Minerale kaufen: Erz -> reprocess -> mehrere
#      Minerale, gegen Volumen/Transport gerechnet
# Hier liegt NUR der SDE-Basiswert je Portion. Die Ausbeute (Struktur x
# Skills x Implantat) und "variable Menge" bei Unrefined sind offen und
# werden erst nach der Messung im Spiel gebaut - vorher rechnet nichts damit.

def reprocess_map() -> dict:
    """{type_id: {"portion": n, "out": {material_id: Stueck je Portion}}}
    aus der lokalen Rezeptdatenbank. Leer, wenn die SDE fehlt oder die
    Tabelle noch nie gefuellt wurde (Fassung vor 1.0.9)."""
    if not os.path.exists(_db_path()):
        return {}
    def _laden():
        with _conn() as c:
            portion = {int(r["type_id"]): int(r["portion_size"] or 1)
                       for r in c.execute("SELECT type_id, portion_size "
                                          "FROM reprocess_portion")}
            out = {}
            for r in c.execute("SELECT type_id, material_id, quantity "
                               "FROM reprocess"):
                t = int(r["type_id"])
                e = out.setdefault(t, {"portion": portion.get(t, 1), "out": {}})
                e["out"][int(r["material_id"])] = int(r["quantity"] or 0)
            return out
    try:                                                     # emm1821: gemerkt
        return {t: {"portion": e["portion"], "out": dict(e["out"])}
                for t, e in _sde_merk("reprocess", _laden).items()}
    except Exception:
        return {}


def reprocess_ergebnis(basis: dict, portion: int, menge: int, ausbeute: float) -> dict:
    """{material_id: Stueck} fuer `menge` Eingangs-Items bei `ausbeute` (0..1).

    PURE Funktion, ohne DB pruefbar. Zwei Regeln, beide Regel 3 (im Zweifel
    weniger, nie mehr):
    - nur VOLLE Portionen zaehlen - ein Rest unter der Portionsgroesse wird
      im Spiel nicht reprocessed;
    - je Portion wird ABGERUNDET, nicht gerundet.
    Ausbeute ausserhalb 0..1 oder Portion < 1 -> leeres Ergebnis (lieber
    nichts als eine Fantasiezahl).
    """
    try:
        portion = int(portion)
        menge = int(menge)
        ausbeute = float(ausbeute)
    except (TypeError, ValueError):
        return {}
    if portion < 1 or menge < portion or not (0.0 < ausbeute <= 1.0):
        return {}
    portionen = menge // portion
    out = {}
    for mat, q in (basis or {}).items():
        try:
            je_portion = int(math.floor(int(q) * ausbeute))
        except (TypeError, ValueError):
            continue
        if je_portion > 0:
            out[int(mat)] = je_portion * portionen
    return out


def reprocess_skill_ids() -> dict:
    """{Skillname: type_id} der Gruppe, in der 'Reprocessing' liegt - aus der
    SDE, nicht hartkodiert. Leer ohne Datenbank / vor dem ersten Load."""
    if not os.path.exists(_db_path()):
        return {}
    try:
        def _laden():
            with _conn() as c:
                return {str(r["name"]): int(r["type_id"]) for r in c.execute(
                    "SELECT name, type_id FROM reprocess_skill_ids")}
        return dict(_sde_merk("repro_skills", _laden))       # emm1821
    except Exception:
        return {}


def reprocess_erz_skill() -> dict:
    """{type_id: skill_id} - welcher Erz-Skill zu welchem Erz / Unrefined-
    Produkt gehoert (SDE-Attribut reprocessingSkillType). Leer, wenn die SDE
    das Attribut nicht kennt."""
    if not os.path.exists(_db_path()):
        return {}
    try:
        def _laden():
            with _conn() as c:
                return {int(r["type_id"]): int(r["skill_id"]) for r in c.execute(
                    "SELECT type_id, skill_id FROM reprocess_erz_skill")}
        return dict(_sde_merk("repro_erz_skill", _laden))    # emm1821
    except Exception:
        return {}


def reprocess_implants() -> dict:
    """{type_id: {"name", "attr", "value"}} der Beancounter-Reprocessing-
    Implantate mit dem SDE-Attribut, das den Bonus traegt - MIT Namen, weil
    die Bedeutung des Werts erst gegen die Messung im Spiel geprueft wird."""
    if not os.path.exists(_db_path()):
        return {}
    try:
        with _conn() as c:
            return {int(r["type_id"]): {"name": str(r["name"] or ""),
                                        "attr": str(r["attr"] or ""),
                                        "value": float(r["value"] or 0.0)}
                    for r in c.execute("SELECT type_id, name, attr, value "
                                       "FROM reprocess_implant")}
    except Exception:
        return {}


def reprocess_struktur_sde() -> dict:
    """{"bonus": {name: pct}, "rig": {type_id: {"name","mult","hi","low","null"}}}
    aus der SDE (strRefiningYieldBonus der Refineries, refiningYieldMultiplier
    + Sicherheits-Faktoren der Standup-Reprocessing-Rigs). Leer vor dem
    ersten "Load SDE" mit dem Stand vom 18.09.2026."""
    if not os.path.exists(_db_path()):
        return {"bonus": {}, "rig": {}}
    out = {"bonus": {}, "rig": {}}
    try:
        with _conn() as c:
            for r in c.execute("SELECT name, bonus_pct FROM reprocess_struktur"):
                out["bonus"][str(r["name"])] = float(r["bonus_pct"] or 0.0)
            for r in c.execute("SELECT type_id, name, mult, hi, low, null_sec "
                               "FROM reprocess_rig"):
                out["rig"][int(r["type_id"])] = {
                    "name": str(r["name"] or ""), "mult": float(r["mult"] or 0.0),
                    "hi": float(r["hi"] or 1.0), "low": float(r["low"] or 1.0),
                    "null": float(r["null_sec"] or 1.0)}
    except Exception:
        return {"bonus": {}, "rig": {}}
    return out


# AUSBEUTE-FORMEL (gegen die Messung des Nutzers vom 18.09.2026 geprueft,
# Tatara "R&R Yard", Null, Standup L-Set Reprocessing Monitor I):
#   Struktur-Basis  = Rig-Multiplikator (0.51 / 0.53; ohne Rig 0.50 des
#                     Service-Moduls) x Sicherheits-Faktor des Rigs
#                     (hiSec 1.0 / lowSec 1.06 / nullSec 1.12, Attribute
#                     2355-2357 des Rigs) x (1 + Struktur-Bonus/100)
#                     (Athanor 2.0, Tatara 5.5, strRefiningYieldBonus)
#   Charakter-Faktor = (1 + 0.03 * Reprocessing) * (1 + 0.02 * Reprocessing
#   Efficiency) * (1 + 0.02 * Erz-Skill) * (1 + Implantat-% / 100)
#   Ausbeute        = Struktur-Basis * Charakter-Faktor, je Ausgang abgerundet
# BELEG: 0.51 x 1.12 x 1.055 = 0.60262; x 1.15 x 1.1 (Skills 5/5, Erz-Skill 0)
# = 0.76231 -> Compressed Arkonor 3200/1200/120 -> 2439/914/91 (Spiel: genau
# das); x 1.1 (Simple Ore Processing 5) = 0.83854 -> Compressed Veldspar 400
# -> 335 (Spiel: 335). Die Prozentsaetze stammen aus der SDE (Attribut
# refiningYieldMutator: Reprocessing 3, Efficiency 2, Erz-Skills 2, Implantat
# RX-801/802/804 = 1/2/4). NICHT gemessen: Struktur OHNE Rig (0.50 x Bonus)
# und das Implantat - beide folgen derselben Bauart, bleiben aber bis zu
# einer Messung als "aus der SDE abgeleitet" markiert. Wer die Formel
# aendert, aendert sie HIER - kein Korrekturfaktor anderswo.
REPRO_JE_STUFE = 0.03
REPRO_EFF_JE_STUFE = 0.02
REPRO_ERZ_JE_STUFE = 0.02
REPRO_SERVICE_BASIS = 0.50
# SCRAPMETAL-PFAD (gemessen 19.09.2026, Unrefined Titanium Chromide): Basis
# 50 % x (1 + 0.02 x Scrapmetal Processing) - sonst nichts. Reprocessing,
# Reprocessing Efficiency, Erz-Skill, Rig und Struktur-Bonus tauchten in der
# Vorschau nicht auf (Skills 5/5 vorhanden, Struktur mit Rig). 36 -> 19 und
# 164 -> 86 bei 53,0 %: abgerundet je Stueck, wie reprocess_ergebnis rechnet.
REPRO_SCRAP_JE_STUFE = 0.02


def reprocess_struktur_basis(rig_multiplikator=None, sicherheits_faktor=1.0,
                             struktur_bonus_pct=0.0):
    """Struktur-Basis 0..1. Ohne Rig gilt das Service-Modul (0.50); ein Rig
    ERSETZT diesen Wert (0.51 / 0.53) und wird mit dem Sicherheits-Faktor
    des Rigs multipliziert (1.0 / 1.06 / 1.12); der Struktur-Bonus (Athanor
    2.0, Tatara 5.5) wirkt multiplikativ. NPC-Station: alles leer -> 0.50.
    None bei Muell oder ueber 100 %."""
    try:
        basis = REPRO_SERVICE_BASIS if rig_multiplikator is None else float(rig_multiplikator)
        sec = float(sicherheits_faktor if sicherheits_faktor is not None else 1.0)
        bonus = float(struktur_bonus_pct or 0.0)
    except (TypeError, ValueError):
        return None
    if not (0.0 < basis <= 1.0) or sec < 1.0 or bonus < 0.0 or bonus > 100.0:
        return None
    a = basis * sec * (1.0 + bonus / 100.0)
    return a if a <= 1.0 else None


def _stufe(x):
    try:
        v = int(x)
    except (TypeError, ValueError):
        return None
    return v if 0 <= v <= 5 else None


def reprocess_char_faktor(reprocessing, efficiency, erz_skill, implant_pct=0.0):
    """Skill-x-Implantat-Faktor eines Charakters (>= 1.0) oder None bei
    Muell (Stufe ausserhalb 0..5, Implantat negativ / keine Zahl)."""
    r, e, s = _stufe(reprocessing), _stufe(efficiency), _stufe(erz_skill)
    if r is None or e is None or s is None:
        return None
    try:
        imp = float(implant_pct or 0.0)
    except (TypeError, ValueError):
        return None
    if imp < 0.0 or imp > 100.0:
        return None
    return ((1.0 + REPRO_JE_STUFE * r) * (1.0 + REPRO_EFF_JE_STUFE * e)
            * (1.0 + REPRO_ERZ_JE_STUFE * s) * (1.0 + imp / 100.0))


def reprocess_ausbeute(struktur_basis, char_faktor):
    """Ausbeute 0..1 aus Struktur-Basis (0..1, Rig schon eingerechnet) und
    Charakter-Faktor. None, wenn das Ergebnis keine Ausbeute mehr ist
    (ueber 100 %, Basis ausserhalb 0..1, Faktor unter 1)."""
    try:
        b = float(struktur_basis)
        f = float(char_faktor)
    except (TypeError, ValueError):
        return None
    if not (0.0 < b <= 1.0) or f < 1.0:
        return None
    a = b * f
    return a if a <= 1.0 else None


def scrap_char_faktor(scrapmetal):
    """Faktor des Scrapmetal-Pfads (>= 1.0) oder None bei Muell."""
    s = _stufe(scrapmetal)
    if s is None:
        return None
    return 1.0 + REPRO_SCRAP_JE_STUFE * s


def scrap_ausbeute(char_faktor):
    """Ausbeute 0..1 fuer Items ohne Erz-Skill (Unrefined-Produkte, Module):
    feste 50 % x Charakter-Faktor. Struktur, Rig und Implantat: NICHT
    beteiligt.

    DAS IMPLANTAT IST JETZT GEMESSEN (Nutzer 25.09.2026, Vorschau mit
    gestecktem Zainou 'Beancounter' Reprocessing RX-804): Unrefined Titanium
    Chromide liefert weiterhin 164 -> 86 Titanium und 36 -> 19 Titanium
    Chromide - exakt dieselben Zahlen wie ohne Implantat (53,0 %). Mit
    Implantat waeren es 90 und 19 gewesen. Das Implantat sagt es selbst:
    "4% bonus to ore and ice reprocessing yield" - ein Unrefined-Reaktions-
    produkt ist weder Erz noch Eis. Auf dem ERZ-Pfad (Weg B) zaehlt es
    weiterhin, dort ist es richtig angeschlossen. Wer hier ein Implantat
    einrechnen will, rechnet gegen eine Messung."""
    return reprocess_ausbeute(REPRO_SERVICE_BASIS, char_faktor)


def bester_scrap_char(skills_by_char, skill_ids):
    """(character_id, faktor) des Charakters mit der hoechsten Scrapmetal-
    Processing-Stufe - (None, None) ohne Skills oder ohne Skill-ID. Ohne den
    Skill zaehlt Stufe 0 (Faktor 1.0). Gleichstand: kleinere ID."""
    sid = (skill_ids or {}).get("Scrapmetal Processing")
    if not sid:
        return (None, None)
    best = (None, None)
    for cid, sk in (skills_by_char or {}).items():
        try:
            cid_i = int(cid)
        except (TypeError, ValueError):
            continue
        sk = {int(k): v for k, v in (sk or {}).items()} if sk else {}
        if not sk:
            continue
        f = scrap_char_faktor(sk.get(int(sid), 0))
        if f is None:
            continue
        if best[1] is None or f > best[1] or (f == best[1] and cid_i < best[0]):
            best = (cid_i, f)
    return best


def bester_reprocess_char(skills_by_char, implant_by_char, skill_ids, erz_skill_id):
    """(character_id, faktor) des Charakters mit dem hoechsten Skill-x-
    Implantat-Faktor fuer dieses Erz - oder (None, None), wenn niemand Skills
    geladen hat oder die Skill-IDs fehlen. Gleichstand: kleinere ID, damit
    das Ergebnis reproduzierbar ist. Ein Charakter ohne den Erz-Skill zaehlt
    mit Stufe 0, nicht als fehlend - er darf ja reprocessen, nur schlechter.

    skills_by_char: {cid: {skill_id: level}} (bau_char_skills, Schluessel
    duerfen str sein), implant_by_char: {cid: prozent}, skill_ids: Ergebnis
    von reprocess_skill_ids()."""
    rid = (skill_ids or {}).get("Reprocessing")
    eid = (skill_ids or {}).get("Reprocessing Efficiency")
    if not rid or not eid:
        return (None, None)
    best = (None, None)
    for cid, sk in (skills_by_char or {}).items():
        try:
            cid_i = int(cid)
        except (TypeError, ValueError):
            continue
        if not sk:
            continue
        imp = (implant_by_char or {}).get(cid_i, (implant_by_char or {}).get(str(cid_i), 0.0))
        # (emm1821) nur die drei gefragten Skills nachschlagen: vorher wurde
        # fuer JEDES Erz die ganze Skill-Liste JEDES Charakters umgeschrieben -
        # GEMESSEN 2,3 von 2,6 s je Neurechnen eines Bauplans mit
        # Reprocessing und Orderbuechern (1'512 Aufrufe, 25 Charaktere).
        f = reprocess_char_faktor(
            _skill_stufe(sk, int(rid)), _skill_stufe(sk, int(eid)),
            _skill_stufe(sk, int(erz_skill_id)) if erz_skill_id else 0, imp)
        if f is None:
            continue
        if best[1] is None or f > best[1] or (f == best[1] and cid_i < best[0]):
            best = (cid_i, f)
    return best


def _rig_gids_from(names_by_gid) -> set:
    """Die Rig-Gruppen ("Rig Armor", "Rig Shield", ...) - PURE Funktion,
    ohne DB testbar.

    NUTZER-WUNSCH 15.09.2026: "ich moechte auch Rigs finden koennen fuers
    Bauen". Rigs sind im Scanner nie ausgeschlossen gewesen (Kategorie 7 =
    Modul, Meta 1/2 - beides erlaubt), gehen aber zwischen allen anderen
    Modulen unter. Diese Gruppenliste ist die Grundlage fuers Preset.

    ANFANG DES NAMENS, NICHT IRGENDWO DARIN - und das ist kein Geschmack:
    der gemeinsame Helfer `_gids_matching_from` sucht Teilworte, und "rig"
    steckt auch in "F-r-i-g-ate". Mit der Teilwortsuche waeren alle
    Fregatten-Gruppen Rigs geworden. "rig " mit Leerzeichen trifft
    umgekehrt "Rigging" (Gruppe 269, ein Skill) nicht.

    BLAUPAUSEN RAUS: "Rig Blueprint" ist eine eigene Gruppe. Im Scanner
    kaeme sie nie vor (dort stehen Produkte), aber eine Regel, die nur
    zufaellig richtig liegt, ist keine Regel.

    Gemessen an der mitgelieferten SDE: 16 Gruppen, 632 Rigs - 316 T1 und
    316 T2.
    """
    out = set()
    for gid, name in (names_by_gid or {}).items():
        low = (name or "").lower()
        if low.startswith("rig ") and "blueprint" not in low:
            out.add(gid)
    return out


def rig_group_ids() -> set:
    """group_ids der Rig-Gruppen aus der lokalen SDE (Schutzgitter wie bei
    den Schwester-Funktionen: keine Datenbank -> leeres Set, also nichts
    filtern statt alles wegfiltern)."""
    if not os.path.exists(_db_path()):
        return set()
    try:
        with _conn() as c:
            rows = {r["group_id"]: r["name"]
                    for r in c.execute("SELECT group_id, name FROM group_name")}
        return _rig_gids_from(rows)
    except Exception:
        return set()


def _lp_locked_gids_from(names_by_gid) -> set:
    """Namensregel fuer LP-gesperrte EDENCOM-Gruppen - PURE Funktion, damit
    sie ohne Datenbank testbar ist. Kriterium ist der GRUPPENNAME, keine
    gepflegte Item-Liste (Arbeitsregel wie bei den Mond-Materialien):
    "Vorton ..." und "Condenser Pack" sind eigene SDE-Gruppen; ihre T1-BPCs
    gibt es NUR im DED-LP-Store (LP + ISK), und diese Beschaffungskosten
    kennt die Baukosten-Rechnung nicht -> Fantasie-Margen (Nutzer-Fund:
    Medium Vorton Projector II 1058 %, Vorton Tuning System II 7984 %).
    Der Invention-Filter greift hier NICHT: die T2-Vorton-BPCs SIND
    erfindbar (EVE-Uni: "Tech 2 BPC of them are only available from
    invention") - verzerrt ist die LP-only-T1-Grundlage der Invention."""
    return _gids_matching_from(names_by_gid, ("vorton", "condenser pack"))


def _capital_part_gids_from(names_by_gid) -> set:
    """Namensregel fuer Capital-BAU-TEILE (Capital Construction Components,
    Advanced ...) - PURE Funktion, ohne DB testbar. Das sind ZULIEFER-Teile
    fuer Capital-Schiffe, keine verkaufsfertigen Items; in den normalen
    T1/T2-Scans haben sie nichts verloren. Capital-MODULE und -WAFFEN
    ("Capital Shield Extender II" ...) sind dagegen normale Marktware und
    laufen ueber ihre Meta-Gruppe regulaer mit (Nutzer-Entscheidung: das
    fruehere Namens-Praefix "Capital " versteckte BEIDES pauschal)."""
    return _gids_matching_from(names_by_gid,
                               ("capital construction components",))


def capital_part_group_ids() -> set:
    """group_ids der Capital-Bau-Teile aus der lokalen SDE (Schutzgitter
    wie bei lp_locked_group_ids: leere Tabelle -> nichts filtern)."""
    if not os.path.exists(_db_path()):
        return set()
    try:
        with _conn() as c:
            rows = {r["group_id"]: r["name"]
                    for r in c.execute("SELECT group_id, name FROM group_name")}
        return _capital_part_gids_from(rows)
    except Exception:
        return set()


def lp_locked_group_ids() -> set:
    """group_ids der LP-gesperrten EDENCOM-Gruppen aus der lokalen SDE.
    Schutzgitter wie beim published-Filter: leere/alte group_name-Tabelle
    -> leeres Set, es wird dann NICHT gefiltert (alte DBs nicht kastrieren)."""
    if not os.path.exists(_db_path()):
        return set()
    try:
        with _conn() as c:
            rows = {r["group_id"]: r["name"]
                    for r in c.execute("SELECT group_id, name FROM group_name")}
        return _lp_locked_gids_from(rows)
    except Exception:
        return set()


def group_names(type_ids) -> dict:
    """type_id -> group name (e.g. 'Intermediate Materials', 'Composite',
    'Fuel Block', 'Construction Components') for job categorisation."""
    ids = list(type_ids)
    if not os.path.exists(_db_path()) or not ids:
        return {}

    def _laden():
        with _conn() as c:
            return {r["tid"]: r["gn"] or "" for r in c.execute(
                "SELECT ic.type_id AS tid, gn.name AS gn FROM item_cat ic "
                "LEFT JOIN group_name gn ON gn.group_id=ic.group_id")}
    try:
        alle = _sde_merk("gruppen", _laden)
        return {t: alle[t] for t in (int(x) for x in ids) if t in alle}
    except Exception:
        return {}


def reaction_stage_map(recipes):
    """Ordnet jedem Reaktionsprodukt eine STUFE zu, abgeleitet aus der ECHTEN
    Rezept-Kette (nicht aus Gruppennamen \u2013 die weichen zwischen SDE-Versionen
    und Marktnamen ab). Beantwortet die Frage, die den User beim Planen
    interessiert: "ist das eine fr\u00fche Reaktion (deren Produkt ich nochmal
    verreagiere) oder eine sp\u00e4te (deren Produkt direkt in den Schiffbau geht)?"

    Stufe 1 = Produkt wird SELBST wieder als Material einer ANDEREN Reaktion
              verbraucht (z. B. Titanium Chromide -> geht in weitere Reaktion).
              Das ist die "erste, kleine" Stufe aus rohem Moon-Material.
    Stufe 2 = Produkt geht NUR ins Manufacturing / Endprodukt, nicht mehr in
              eine Reaktion (z. B. Fullerides, Sylramic Fibers).

    recipes: industry.Recipes()-Instanz (nutzt reaction_products + bp_materials).
        Als Parameter \u00fcbergeben, damit die Funktion ohne globalen DB-Zugriff
        testbar ist.
    Returns {type_id: 1|2} nur f\u00fcr Reaktionsprodukte."""
    rp = set(recipes.reaction_products)
    consumed_in_reaction = set()
    for (bp_id, act), mats in recipes.bp_materials.items():
        if act == REACTION:
            for mtid, _q in mats:
                consumed_in_reaction.add(mtid)
    out = {}
    for tid in rp:
        out[tid] = 1 if tid in consumed_in_reaction else 2
    return out


# --- Kategorie-spezifische Rig-Wirkung ------------------------------------
# Aus der SDE-Diagnose: ein Fertigungs-/Reaktions-Rig trägt Effekte der Form
# rig<Domäne>Manufacture<Material|Time>Bonus (bzw. ...Reaction...). Die Domäne im
# Effekt-Namen sagt, auf WELCHE Item-Art der Rig wirkt. Ein Rig kann mehrere
# Domänen abdecken (z. B. „Advanced Component“ → advanced_component UND
# advanced_capital_component). Wir mappen Effekt→Domäne und Item→Domäne(n) und
# lassen den Rig nur greifen, wenn sich die Domänen überschneiden.

# Effekt-Namens-Fragment → Domänen-Tag. Reihenfolge: spezifisch vor allgemein.
# de_scan5: aus  (SDE-Effektnamen von CCP, englisch; "Charge" ist der
# EVE-Begriff fuer Munition, kein deutsches Wort - und kein Anzeigetext)
_RIG_EFFECT_DOMAINS = [
    ("AdvCapComponent", "advanced_capital_component"),
    ("AdvComponent", "advanced_component"),
    ("BasCapComp", "capital_component"),
    ("BasicCapitalComponent", "capital_component"),
    ("CapitalComponent", "capital_component"),
    ("CapComponent", "capital_component"),
    ("Component", "component"),
    ("Equipment", "equipment"),
    ("CapShip", "capital_ship"),
    ("CapitalShip", "capital_ship"),
    # emm719 (Nutzer 25.10.2026 "finde Wege es selber zu loesen", Punkt 1
    # "Rig-Wirkung gegen echte SDE verifizieren"): GEMESSEN gegen die echten
    # Effekt-Strings in sde_kompakt.db (Tabelle rigs, Spalte effects;
    # SELECT name, effects FROM rigs WHERE name LIKE '%Set%Ship%') - nicht
    # geraten. Die hier vorher stehenden Fragmente "AdvLargeShip",
    # "AdvMediumShip", "AdvSmallShip", "LargeShip", "MediumShip", "SmallShip"
    # matchten KEINEN einzigen realen Effekt-String: CCP verkuerzt/schreibt
    # anders, z.B. echt "rigAdvLarShipManufactureMaterialBonus" (nicht
    # "AdvLargeShip") und echt "rigLargeshipManufactureMaterialBonus"
    # (kleines "s" in "ship", nicht "LargeShip"). Folge: ALLE 12
    # Schiffsgroessen-Fertigungs-Rigs (Basic/Advanced x Small/Medium/Large,
    # I/II, in L- UND M-Set) wirkten im Tool mit 0% Bonus, obwohl eingebaut -
    # ein echter, bisher unbemerkter Kosten-Fehler. Korrigiert auf die
    # GEMESSENEN echten Strings:
    ("AdvLarShip", "advanced_large_ship"),
    ("AdvMedShip", "advanced_medium_ship"),
    ("AdvSmship", "advanced_small_ship"),
    ("AdvShip", "advanced_ship"),
    ("BasicLargeShip", "basic_large_ship"),
    ("BasicMediumShip", "basic_medium_ship"),
    ("BasicSmallShip", "basic_small_ship"),
    ("Largeship", "basic_large_ship"),
    ("Mediumship", "basic_medium_ship"),
    ("Smallship", "basic_small_ship"),
    # emm719: "Standup XL-Set Ship Manufacturing Efficiency I/II" nutzt
    # eigene Effekte "rigAllShipManufactureMaterial/TimeBonus" - GEMESSEN,
    # vorher in KEINEM Fragment vorhanden, also ebenfalls 0% Bonus. Dieses
    # Rig wirkt laut CCP auf JEDES Schiff, egal Groesse/Tier - braucht daher
    # BEIDE generischen Domaenen-Tags (ein Schiff trägt in item_domains()
    # entweder "basic_ship" ODER "advanced_ship", nie beide), damit die
    # Schnittmenge in jedem Fall trifft. Tupel-Wert statt String = mehrere
    # Domaenen aus einem Fragment, s. rig_domains() unten.
    # (emm1451, Nutzer 15.12.2026: "Auf einer Sotyio kann man Capitals
    # bauen" - und auf die Frage "Soll der XL-Ship-Rig der Sotiyo auch fuer
    # Capitals gelten?": "Ja, einbauen"). AUCH CAPITALS: CCPs eigene
    # Industrie-Daten (`industrymodifiersources` -> `industrytargetfilters`,
    # gelesen 15.12.2026) geben diesem Rig den Filter "Ships" = Kategorien 6
    # und 32 - Kategorie 6 sind ALLE Schiffe. Die Ausnahme fuer Capitals
    # (emm719, "laut CCP") war nie gemessen; in einer Sotiyo passen nur
    # XL-Rigs, Capitals und Supercapitals bekamen dort also 0 % Bonus -
    # der Plan kaufte zu viel Material (die sichere Seite, darum unbemerkt).
    ("AllShip", ("basic_ship", "advanced_ship", "capital_ship",
                 "supercapital_ship")),
    ("Structure", "structure"),
    ("Ammo", "ammo"),
    ("Charge", "ammo"),
    ("Drone", "drone"),
    ("Fighter", "drone"),
    # REAKTIONEN BEWUSST PAUSCHAL (emm559, nach einem zurueckgenommenen
    # Versuch): die SDE nennt als Effekte nur rigReactionBio/Comp/Hyb, also
    # lag es nahe, Intermediate Materials und Molecular-Forged Materials vom
    # Rig-Bonus auszunehmen. GEGEN DIESE ABLEITUNG STEHT EINE MESSUNG, und
    # die Messung gewinnt: am 15.10.2026 zeigte das Industry-Fenster des
    # Nutzers fuer Sulfuric Acid (Intermediate Materials, 23 Runs, R&R Yard
    # mit Standup L-Set Reactor Efficiency I) 2'250 statt 2'300 Eingang und
    # 113 statt 115 Fuel Blocks - der Rig wirkt dort also sehr wohl. Die
    # Effektnamen bilden die Reaktionsarten offenbar nicht so ab, wie ihre
    # Namen vermuten lassen. Wer das hier wieder einschraenken will, braucht
    # ZUERST ein Industry-Fenster, das eine Intermediate-Reaktion OHNE
    # Abzug zeigt - und eine Erklaerung, warum dieselbe Reaktion am selben
    # Ort einmal 2'300 und einmal 2'250 verlangt hat.
    #
    # AUFGELOEST (emm1592): der L-Set-Rig des Nutzers traegt ALLE DREI Effekte
    # (Comp + Hyb + Bio) - deshalb wirkte er auf alles, was er gemessen hat.
    # Welche Gruppen ein einzelner Effekt trifft, steht in CCPs eigenen
    # Filterdaten (industrytargetfilters 16-18): Composite = Intermediate
    # Materials, Composite UND Unrefined Mineral; Hybrid = Hybrid Polymers;
    # Biochemical = Biochemical Material und Molecular-Forged Materials. Die
    # M-Set-Rigs (Athanor) tragen je EINEN - vorher bekam dort jede Reaktion
    # 2 % Material und 20 % Zeit, also zu wenig Einkauf. `rig_domains` fasst
    # alle drei wieder zu "reaction" zusammen.
    ("ReactionComp", "reaction_rig_comp"),
    ("ReactionHyb", "reaction_rig_hyb"),
    ("ReactionBio", "reaction_rig_bio"),
    ("Reaction", "reaction"),
    ("Reactor", "reaction"),
]
_RIG_REAKTION_DREI = frozenset(
    ("reaction_rig_comp", "reaction_rig_hyb", "reaction_rig_bio"))
# de_scan5: an


def rig_domains(effect_names) -> set:
    """Domänen, auf die ein Rig wirkt – aus seinen SDE-Effekt-Namen abgeleitet.
    Nur echte Bonus-Effekte (rig...Material/TimeBonus) zählen."""
    doms = set()
    for eff in (effect_names or []):
        e = eff or ""
        if not e.startswith("rig") or "Bonus" not in e:
            continue
        for frag, dom in _RIG_EFFECT_DOMAINS:
            if frag in e:
                # emm719: dom kann ein Tupel sein (z.B. AllShip -> beide
                # generischen Ship-Domaenen), dann alle einzeln aufnehmen
                # statt das Tupel selbst als ein Element einzufuegen.
                if isinstance(dom, tuple):
                    doms.update(dom)
                else:
                    doms.add(dom)
                break
    if _RIG_REAKTION_DREI <= doms:
        # (emm1592) alle drei Reaktionsarten = der generische Reaktor-Rig
        doms = (doms - _RIG_REAKTION_DREI) | {"reaction"}
    return doms


# Metagruppen, die „advanced“ (T2/T3) bedeuten
_ADV_META = {2, 14}          # 2=Tech II, 14=Tech III
# Ship-Gruppen-Namensfragmente, die Capital-Schiffe kennzeichnen.
# ACHTUNG: Das ist die HANDELS-Bedeutung von "Capital" (Capital-Tab, Scan,
# Contract-Preise) - dort zaehlen Freighter mit. Fuer die RIG-Zuordnung gilt
# etwas anderes, s. _RIG_CAP_SHIP_HINTS. Zwei verschiedene Fragen, deshalb
# bewusst zwei Listen - NICHT wieder zusammenlegen.
_CAP_SHIP_HINTS = ("Carrier", "Command Carrier", "Dreadnought", "Titan",
                   "Supercarrier", "Force Auxiliary", "Capital Industrial",
                   "Freighter")
# Fuer die RIG-Zuordnung ist ein Freighter KEIN Capital: laut CCP deckt das
# "Basic Large Ship"-Rig Battleships, Freighter und Industrial Command Ships
# ab, das "Advanced Large Ship"-Rig T2-Battleships und Jump Freighter. Ein
# Capital-Ship-Rig wirkt NICHT auf Freighter. (Sitzung 8, gegen die
# CCP-Itembeschreibungen auf everef.net geprueft.)
# "Command Carrier" (Cradle of War, 09.06.2026: Simurgh/Salvation/Gaia/Ymir)
# steht hier AUSDRUECKLICH, obwohl der Teilstring "Carrier" ihn ohnehin
# treffen wuerde. Zufallstreffer sind keine Zuordnung: faellt der Kurzname
# irgendwann weg oder heisst eine Gruppe anders, faellt das Schiff still auf
# "groesse_unbekannt" und bekommt 0 % - genau der Fall, den wir hier jagen.
# aa184 nagelt die vier Command Carrier einzeln fest.
# (emm1452) s. `item_domains`: diese zwei werden VOR der Liste darunter
# geprueft und bekommen den L-Set-Capital-Rig nicht.
_RIG_SUPERCAP_HINTS = ("Titan", "Supercarrier")
_RIG_CAP_SHIP_HINTS = ("Carrier", "Command Carrier", "Dreadnought", "Titan",
                       "Supercarrier", "Force Auxiliary", "Capital Industrial")

# (emm1601) Gruppen aus CCPs Industrie-Filtern (`industrytargetfilters`,
# gelesen 24.12.2026), fuer die Kategorie, Name oder Metagruppe nicht genuegen.
_RIG_GRUPPEN_STRUKTUR = frozenset((          # Filter 12 "Structures"
    "Structure Components", "Fuel Block", "Skyhook"))
_RIG_GRUPPEN_KOMPONENTE = frozenset((        # Filter 14 "Components"
    "Tool", "Construction Components", "Data Interfaces",
    "Hybrid Tech Components"))
_RIG_GRUPPEN_EQUIPMENT = frozenset((         # Filter 2 "Equipment"
    "Cargo Container", "Secure Cargo Container",
    "Audit Log Secure Container", "Freight Container"))
_RIG_SCHIFFE_ADVANCED = frozenset((          # Filter 6, 8, 10
    "Assault Frigate", "Interdictor", "Covert Ops", "Interceptor",
    "Stealth Bomber", "Electronic Attack Ship", "Expedition Frigate",
    "Tactical Destroyer", "Logistics Frigate", "Command Destroyer",
    "Heavy Assault Cruiser", "Deep Space Transport", "Command Ship",
    "Exhumer", "Logistics", "Force Recon Ship", "Heavy Interdiction Cruiser",
    "Combat Recon Ship", "Strategic Cruiser", "Blockade Runner",
    "Flag Cruiser", "Black Ops", "Marauder", "Jump Freighter"))
_RIG_SCHIFFE_BEIDE = frozenset(("Expedition Command Ship",))   # 7 UND 8
_RIG_SCHIFFE_OHNE = frozenset(("Corvette",))                   # in keinem

# Schiffsgroesse je SDE-Gruppenname - die Achse, die den Falcon-Fehlbau
# verursacht hat. Vorher trug ein Schiff nur "advanced_ship"/"basic_ship" ohne
# Groesse, konnte sich also mit KEINEM groessenspezifischen Rig
# ("advanced_medium_ship" & Co.) schneiden - kein Nicht-Capital-Schiff bekam je
# einen Rig-Bonus. Quelle: CCPs eigene Rig-Itembeschreibungen.
#   Basic Small  : Fregatten, Zerstoerer, Shuttles
#   Basic Medium : Cruiser, Battlecruiser, Industrials, Mining Barges
#   Basic Large  : Battleships, Freighter, Industrial Command Ships
#   Adv Small    : T2-Fregatten, T2-/T3-Zerstoerer
#   Adv Medium   : T2-Cruiser, T2-Battlecruiser, T2-Hauler, T3-Cruiser,
#                  T3-Subsysteme, Exhumer
#   Adv Large    : T2-Battleships, Jump Freighter
# EXAKTER Gruppenname, kein Teilstring-Vergleich: sonst wuerde "Freighter"
# auch auf "Jump Freighter" passen und die T1/T2-Trennung zerstoeren.
_SHIP_SIZE_GROUPS = {
    "small": {
        "Corvette", "Shuttle", "Frigate", "Assault Frigate", "Interceptor",
        "Covert Ops", "Electronic Attack Ship", "Stealth Bomber",
        "Expedition Frigate", "Logistics Frigate", "Destroyer",
        "Interdictor", "Command Destroyer", "Tactical Destroyer",
    },
    "medium": {
        "Cruiser", "Combat Battlecruiser", "Attack Battlecruiser",
        "Heavy Assault Cruiser", "Heavy Interdiction Cruiser", "Logistics",
        "Force Recon Ship", "Combat Recon Ship", "Strategic Cruiser",
        "Command Ship", "Industrial", "Blockade Runner",
        "Deep Space Transport", "Mining Barge", "Exhumer",
        # emm1601: heutige Gruppennamen aus CCPs Filtern 7 und 8
        "Hauler", "Expedition Command Ship", "Special Edition Yachts",
        "Flag Cruiser",
    },
    "large": {
        "Battleship", "Marauder", "Black Ops", "Elite Battleship",
        "Freighter", "Jump Freighter", "Industrial Command Ship",
    },
}


GROESSE_UNBEKANNT = "groesse_unbekannt"


def ship_size(group_name) -> str:
    """'small' | 'medium' | 'large' | GROESSE_UNBEKANNT fuer einen
    Schiffs-Gruppennamen. Unbekannte Gruppen werden MARKIERT statt geraten
    (Arbeitsregel 6) - sie bekommen dann keinen Rig-Bonus, was zu wenig Bonus
    bedeutet und damit zu viel Material. Das ist die sichere Richtung: lieber
    Material uebrig als ein Job, der nicht startet."""
    g = (group_name or "").strip()
    for groesse, namen in _SHIP_SIZE_GROUPS.items():
        if g in namen:
            return groesse
    return GROESSE_UNBEKANNT


def item_domains(category_id, group_name, meta_group_id, is_reaction=False) -> set:
    """Domänen-Tags eines Items – für den Abgleich mit rig_domains().
    Nutzt SDE-Kategorie + Gruppenname + Metagruppe (nichts geraten)."""
    if is_reaction:
        # Reaktionen nach Typ unterscheiden: das Reactor-Efficiency-Rig wirkt laut
        # EVE nur auf COMPOSITE / HYBRID / BIOCHEMICAL – NICHT auf Intermediate.
        # Ohne diese Unterscheidung bekäme eine Intermediate-Reaktion (z.B.
        # Platinum Technite) fälschlich den Rig-Zeitbonus.
        g = (group_name or "").lower()
        tags = {"reaction"}
        # `reaction_rig_*` (emm1592): welcher der drei Reaktor-Rig-Effekte
        # diese Gruppe trifft - s. `_RIG_EFFECT_DOMAINS`. Eine unbekannte
        # Gruppe bekommt nur den generischen Rig (lieber zu viel Material).
        if "intermediate" in g:
            tags |= {"reaction_intermediate", "reaction_rig_comp"}
        elif "composite" in g:
            tags |= {"reaction_composite", "reaction_rig_comp"}
        elif "unrefined" in g:
            tags |= {"reaction_other", "reaction_rig_comp"}
        elif "hybrid" in g:
            tags |= {"reaction_hybrid", "reaction_rig_hyb"}
        elif "biochem" in g:
            tags |= {"reaction_biochem", "reaction_rig_bio"}
        elif "molecular" in g:
            tags |= {"reaction_molecular", "reaction_rig_bio"}
        else:
            tags.add("reaction_other")
        return tags
    g = group_name or ""
    # (emm1601) CCPs FILTER JE GRUPPE/KATEGORIE, die der Namens-Abgleich
    # unten nicht traf (`industrytargetfilters` 2, 12 und 14). Beleg aus dem
    # Spiel: Helium Fuel Block in der Sotiyo des Nutzers (24.12.2026) mit
    # "Installed Rig -4.2 %" - Eve MoMa gab 0 %. Vorher trafen die Rigs
    # auch R.A.M., Starbase-Teile, Implantate, Booster, Deployables und
    # Container nicht (zu viel Material, zu lange Bauzeit).
    if g in _RIG_GRUPPEN_STRUKTUR or category_id in (23, 39, 40, 65, 66):
        return {"structure"}
    if g in _RIG_GRUPPEN_KOMPONENTE:
        return {"advanced_component"}
    if g in _RIG_GRUPPEN_EQUIPMENT or category_id in (20, 22):
        return {"equipment"}
    # T2/T3 heisst fuer den Rig: CCPs GRUPPE steht im Advanced-Filter. Die
    # Metagruppe allein liess Sonder-Schiffe (Fraktions-Assault-Frigates
    # u. a.) am Basic-Rig haengen (emm1601).
    adv = meta_group_id in _ADV_META or g in _RIG_SCHIFFE_ADVANCED
    # Module / Ladung / Drohnen
    if category_id == 7:
        return {"equipment"}
    if category_id == 8:
        return {"ammo"}
    # DROHNEN UND FIGHTER SIND KEIN "EQUIPMENT" (Nutzer-Beleg, Sitzung 20).
    # Hier stand zusaetzlich "equipment" - dadurch griff ein
    # "Standup L-Set Equipment Manufacturing Efficiency" auch auf Fighter.
    # GEMESSEN am Industriefenster (Ametat I, Azbel "Dockside Innovations" mit
    # genau diesem Rig): das Tooltip "JOB DURATION MODIFIERS" listet NUR
    #   Blueprint Time Efficiency -20 % · Skills and Implants -32 %
    #   Structure Role Bonus -20 %
    # und KEINE Rig-Zeile. Nachgerechnet: 9'000 s x 0.8 x 0.68 x 0.8
    # = 3'917 s = 1:05:17 - exakt die angezeigte JOB DURATION. Das Equipment-
    # Rig wirkt also nicht auf Fighter.
    # RICHTUNG: die falsche Domaene machte Zeit UND Material zu guenstig
    # (-2 % Mat je Rig) - also zu wenig eingekauft, die Richtung, die wehtut.
    # Drohnen (18) laufen ueber dasselbe Rig-Paar "Drone and Fighter";
    # AM QUELLTEXT VERFOLGT, NICHT GEMESSEN - fuer Drohnen fehlt ein
    # Gegenbeleg aus dem Spiel. Die sichere Richtung ist dieselbe.
    if category_id == 18:
        return {"drone"}
    if category_id == 87:
        # Fighter: die SDE-Rig-Effekte fassen Drohnen und Fighter zusammen
        # (s. _RIG_EFFECT_DOMAINS: ("Fighter", "drone")), also dieselbe
        # Domaene wie Drohnen. Nicht geraten - die Zuordnung steht in der
        # Effekt-Tabelle, die aus der SDE kommt.
        return {"drone"}
    # Schiffe (Kategorie 6): Capital vs. Größe × Tier
    if category_id == 6:
        # (emm1452) TITAN UND SUPERCARRIER SIND EINE EIGENE DOMAENE. Nutzer
        # 15.12.2026: "dann sollten sie den boni nicht bekommen, lieber zu
        # viel material als zuwenig am ende". CCPs Industrie-Daten geben dem
        # "L-Set Capital Ship"-Rig den Filter "Capital Ships" = Gruppen
        # Dreadnought, Carrier, Capital Industrial Ship, Force Auxiliary,
        # Lancer Dreadnought, Command Carrier - Titan (30) und Supercarrier
        # (659) stehen NICHT darin. Sie bekommen nur noch den XL-Set Ship
        # Rig ("AllShip", alle Schiffe). VOR den Capital-Hinweisen pruefen:
        # "Supercarrier" enthaelt "Carrier".
        if any(h in g for h in _RIG_SUPERCAP_HINTS):
            return {"supercapital_ship"}
        if any(h in g for h in _RIG_CAP_SHIP_HINTS):
            return {"capital_ship"}
        # Tier UND Groesse - der generische Tag bleibt zusaetzlich erhalten,
        # damit ein Rig ohne Groessenangabe weiterhin passt.
        stufe = "advanced" if adv else "basic"
        groesse = ship_size(g)
        allgemein = {"advanced_ship"} if adv else {"basic_ship"}
        if g in _RIG_SCHIFFE_OHNE:      # emm1601: nur der XL-Rig "Ships"
            return allgemein
        if g in _RIG_SCHIFFE_BEIDE:     # emm1601: in beiden Medium-Filtern
            return allgemein | {f"basic_{groesse}_ship",
                                f"advanced_{groesse}_ship"}
        if groesse == GROESSE_UNBEKANNT:
            # Markiert statt geraten: schneidet sich mit keinem Rig -> 0 %.
            return allgemein | {f"{stufe}_ship_{GROESSE_UNBEKANNT}"}
        return allgemein | {f"{stufe}_{groesse}_ship"}
    # T3-Subsysteme haengen laut CCP am Advanced-MEDIUM-Ship-Rig, nicht am
    # Komponenten-Rig. Ueberraschend, aber so steht es in der Itembeschreibung.
    if category_id == 32:
        return {"advanced_medium_ship", "advanced_ship"}
    # Strukturen / Strukturkomponenten
    if "Structure" in g:
        return {"structure"}
    # Komponenten nach Gruppenname (deckt den Endprodukt-Baum ab)
    if "Advanced Capital" in g:
        return {"advanced_capital_component"}
    if "Capital Construction" in g or "Capital Component" in g:
        return {"capital_component"}
    if "Construction Component" in g:
        return {"advanced_component"}
    if "Component" in g:
        return {"component"}
    return set()


def group_name_map() -> dict:
    """group_id -> Gruppenname (Englisch, aus der SDE)."""
    if not os.path.exists(_db_path()):
        return {}
    try:
        with _conn() as c:
            return {r["group_id"]: r["name"]
                    for r in c.execute("SELECT group_id, name FROM group_name")}
    except Exception:
        return {}


def capital_ship_products(recipes: "Recipes") -> list:
    """(product_id, blueprint_id, group_name) für alle Capital-Schiffe (Carrier,
    Dreadnought, Titan, Supercarrier, Force Auxiliary, Capital Industrial Ship,
    Freighter/Jump Freighter), die laut SDE tatsächlich eine Blaupause haben.
    Nutzt dieselbe _CAP_SHIP_HINTS-Erkennung wie item_domains() (Rig-Bonus-
    Zuordnung) - eine Quelle für "ist das ein Capital", nicht zwei getrennte
    Definitionen, die auseinanderlaufen könnten."""
    catmap = item_category_map()
    gnames = group_name_map()
    out = []
    for product_id, (bp_id, activity, _oq) in recipes.product_to_bp.items():
        if activity not in (MANUFACTURING, REACTION):
            continue
        info = catmap.get(product_id)
        if not info:
            continue
        cat_id, group_id, _meta = info
        if cat_id != 6:          # nur Kategorie "Ship"
            continue
        gname = gnames.get(group_id) or ""
        if any(h in gname for h in _CAP_SHIP_HINTS):
            out.append((product_id, bp_id, gname))
    return out


def category_options() -> list:
    """List of (category_id, name) for the categories actually present, sorted."""
    if not os.path.exists(_db_path()):
        return []
    try:
        with _conn() as c:
            return [(r["category_id"], r["name"]) for r in c.execute(
                "SELECT DISTINCT ic.category_id, cn.name FROM item_cat ic "
                "LEFT JOIN cat_name cn ON cn.category_id=ic.category_id "
                "WHERE cn.name IS NOT NULL ORDER BY cn.name")]
    except Exception:
        return []


def buildable_category_options() -> list:
    """Wie category_options(), aber NUR Kategorien, die mindestens ein Item
    enthalten, das laut SDE tatsächlich über eine Blaupause (Fertigung ODER
    Reaktion) hergestellt wird - für Dropdowns rund um „Meine Blueprints“, wo
    z.B. Kleidung/Antike Relikte/SKINs/Blaupausen-von-Blaupausen (die es nicht
    gibt) nur unnötig Rauschen wären."""
    if not os.path.exists(_db_path()):
        return []
    try:
        with _conn() as c:
            placeholders = ",".join("?" * len(ACTIVITIES))
            return [(r["category_id"], r["name"]) for r in c.execute(
                "SELECT DISTINCT ic.category_id, cn.name FROM item_cat ic "
                "JOIN products p ON p.product_id = ic.type_id "
                "LEFT JOIN cat_name cn ON cn.category_id=ic.category_id "
                f"WHERE cn.name IS NOT NULL AND p.activity_id IN ({placeholders}) "
                "ORDER BY cn.name", ACTIVITIES)]
    except Exception:
        return []


# RIGS ALS EIGENER EINTRAG IM KATEGORIE-DROPDOWN (Nutzer 29.09.2026: "Category
# Modules gewaehlt, da werden aber Rigs aufgelistet, und den Filter Rigs gibts
# im Dropdown nicht" -> "ja sehr gerne"). GEMESSEN in der SDE: Rigs stehen in
# der Kategorie "Module", in 14 Gruppen, deren Name mit "Rig " beginnt (Rig
# Armor, Rig Shield ...). Erkannt wird ueber den GRUPPENNAMEN, nie ueber IDs.
RIGS_KAT = "rigs"


# "Rig" ALS WORT, nicht als Praefix (emm843, Nutzer: "mit Rigs meine
# ich alle Rigs"). GEMESSEN an der SDE: das alte `startswith("Rig ")`
# fing die 14 Ship-Rig-Gruppen (Kategorie 7, "Rig Armor", ...), aber
# KEINE der 86 Structure-Rig-Gruppen (Kategorie 66, "Structure Combat
# Rig L - ...", "Outpost Conversion Rigs"). Die Wortgrenze fängt beide;
# "Rigging" (die Skill-Gruppe, Kategorie 16) und "Frigate" matchen
# NICHT. Die Blueprint-Gruppen ("Rig Blueprint", Kategorie 9) matchen
# zwar hier, werden aber von den beiden Aufrufern ausgeschlossen:
# rig_gruppen() ueber den products-Join, rig_group_ids_all() ueber
# die Kategorie.
_RIG_WORT = re.compile(r"(^|\s)Rigs?($|[\s,:])")


def ist_rig_gruppe(name) -> bool:
    # de_scan4: aus - SDE-Gruppenname, kein Anzeigetext
    return bool(_RIG_WORT.search(str(name or "")))
    # de_scan4: an


def rig_gruppen() -> set:
    """group_ids aller Rig-Gruppen (Name beginnt mit "Rig ") aus der SDE -
    nur Gruppen GEBAUTER Items (ohne "Rig Blueprint", Kategorie Blueprint)."""
    if not os.path.exists(_db_path()):
        return set()
    try:
        with _conn() as c:
            placeholders = ",".join("?" * len(ACTIVITIES))
            return {r["group_id"] for r in c.execute(
                "SELECT DISTINCT ic.group_id, gn.name FROM item_cat ic "
                "JOIN group_name gn ON gn.group_id=ic.group_id "
                "JOIN products p ON p.product_id=ic.type_id "
                f"WHERE p.activity_id IN ({placeholders})", ACTIVITIES)
                if ist_rig_gruppe(r["name"])}
    except Exception:
        return set()


def bp_kategorie_passt(want, cat_id, group_id, rig_ids) -> bool:
    """Filter "Category" in My Blueprints: `want` ist eine Kategorie-ID,
    RIGS_KAT oder None (alle). Rigs gehoeren NUR zu RIGS_KAT, nicht mehr zu
    ihrer SDE-Kategorie (Module) - wie im Ingame-Markt."""
    if want is None:
        return True
    ist_rig = group_id is not None and group_id in (rig_ids or ())
    if want == RIGS_KAT:
        return ist_rig
    return cat_id == want and not ist_rig


# ---------------------------------------------------------------------------
# KATEGORIE-/META-MEHRFACHAUSWAHL FUER DAYTRADE/SWING/REGIONAL (emm611,
# Nutzer: "damit es zusaetzlich kathegorie und meta Dropdowns gibt um
# spezifische Trades zu finden, wenn ich zbsp nur Materialien mineralien
# ORes usw suchen will... standardmaessig alle Kathegorien auf ON"). Anders
# als bp_kategorie_passt() (NUR baubare Items, My Blueprints) gilt hier
# JEDES marktfaehige Item - Erze, SKINs, Commodities usw., die nie eine
# Blaupause haben, muessen trotzdem auftauchen.

def rig_group_ids_all() -> set:
    """Wie rig_gruppen(), aber OHNE die Baubarkeits-Einschraenkung (kein
    JOIN auf products/ACTIVITIES) - fuer den Handel zaehlt jede Rig-Gruppe,
    die am Markt gehandelt wird, nicht nur die, die auch eine Blaupause
    hat (bei Rigs in der Praxis ohnehin fast immer dieselbe Menge, aber
    "fast immer" ist keine Garantie - lieber die vollstaendige Menge)."""
    if not os.path.exists(_db_path()):
        return set()
    try:
        with _conn() as c:
            # OHNE Blaupausen-Gruppen (Kategorie 9): "Rig Blueprint" und
            # "Structure Rig Blueprint" matchen das Rig-Wort, sind aber
            # keine Rigs - der products-Join, der sie in rig_gruppen()
            # heraushaelt, fehlt hier absichtlich (emm843).
            return {r["group_id"] for r in c.execute(
                "SELECT DISTINCT gn.group_id, gn.name FROM group_name gn "
                "JOIN item_cat ic ON ic.group_id=gn.group_id "
                "WHERE ic.category_id != 9")
                if ist_rig_gruppe(r["name"])}
    except Exception:
        return set()


def kategorie_passt_mehrfach(want_set, cat_id, group_id, rig_ids) -> bool:
    """Wie bp_kategorie_passt(), aber `want_set` ist eine MENGE erlaubter
    Schluessel (Kategorie-IDs und/oder RIGS_KAT) statt eines einzelnen
    Werts - fuer die Checkbox-Mehrfachauswahl. None = kein Filter (alle
    Kategorien angehakt)."""
    if want_set is None:
        return True
    ist_rig = group_id is not None and group_id in (rig_ids or ())
    eff = RIGS_KAT if ist_rig else cat_id
    return eff in want_set


def market_category_options() -> list:
    """Kategorie-Dropdown fuer Daytrade/Swing/Regional: wie category_options()
    (ALLE am Markt vorkommenden Kategorien, nicht auf Baubares beschraenkt -
    sonst fehlten Erze, SKINs, Commodities), aber mit Rigs als eigenem
    konsolidierten Eintrag statt versteckt unter "Module" (dieselbe
    RIGS_KAT-Logik wie bp_kategorien_zeigen in My Blueprints, Nutzer-Wunsch
    29.09.2026 dort war derselbe: "Category Modules gewaehlt, da werden aber
    Rigs aufgelistet")."""
    return mit_rigs_eintrag(category_options())


def mit_rigs_eintrag(opts) -> list:
    """Haengt den konsolidierten "Rigs"-Eintrag an eine Kategorienliste
    an und sortiert alphabetisch - EINE Stelle fuer alle vier Filter
    (Daytrade, Swing, Regional, Industrie; emm843). Ohne SDE (keine
    Rig-Gruppen auffindbar) bleibt die Liste unveraendert."""
    opts = list(opts)
    if opts and rig_group_ids_all():
        opts.append((RIGS_KAT, "Rigs"))
    return sorted(opts, key=lambda o: str(o[1]).lower())


# Kanonische EVE-Metagruppen (dieselben IDs/Namen, die d_meta in Daytrade
# schon lange benutzt - hier NICHT neu geraten, siehe dortige Liste:
# 1 Tech I, 2 Tech II, 3 Storyline, 4 Faction, 5 Officer, 6 Deadspace,
# 14 Tech III, plus 15/17/19 (Abyssal/Premium/Limited) und jede weitere,
# seltenere Metagruppe gemeinsam unter "Other").
_META_BEKANNT = {1: "Tech I", 2: "Tech II", 14: "Tech III", 4: "Faction",
                 5: "Officer", 6: "Deadspace", 3: "Storyline"}
META_SONSTIGE = "meta_sonstige"


def meta_bucket_optionen() -> list:
    """[(key, name)] fuer das Meta-Mehrfachauswahl-Dropdown, feste
    Reihenfolge (nicht alphabetisch - "Tech I" zuerst ist intuitiver als
    "Deadspace" zuerst)."""
    # de_scan4: aus - BEGRUENDUNG: der "Other"-Text ist ein t()-SCHLUESSEL
    # mit Katalogeintrag ("Sonstige (Abyssal/Premium/Limited …)");
    # uebersetzt wird an den beiden Anzeige-Stellen (main_window,
    # _h_meta_refresh/_rg_meta_refresh) - industry.py bleibt bewusst ohne
    # UI-/Sprach-Import (emm696).
    return [(1, "Tech I"), (2, "Tech II"), (14, "Tech III"),
            (4, "Faction"), (5, "Officer"), (6, "Deadspace"),
            (3, "Storyline"),
            (META_SONSTIGE, "Other (Abyssal/Premium/Limited …)")]
    # de_scan4: an


def meta_bucket(meta_group_id) -> object:
    """Ordnet eine rohe meta_group_id einem Dropdown-Schluessel zu. 0/None
    (die SDE laesst die meisten T1-Items ohne invMetaTypes-Eintrag, s.
    main_window.py-Kommentar bei _SELLABLE_CATEGORIES) zaehlt als Tech I,
    jede unbekannte/seltene Gruppe (Abyssal, Premium, Limited, ...) faellt
    in den Sammel-Eintrag META_SONSTIGE statt stillschweigend zu
    verschwinden."""
    m = meta_group_id or 0
    if m == 0:
        return 1
    return m if m in _META_BEKANNT else META_SONSTIGE


def meta_passt_mehrfach(want_set, meta_group_id) -> bool:
    """Wie kategorie_passt_mehrfach(), fuer die Meta-Mehrfachauswahl."""
    if want_set is None:
        return True
    return meta_bucket(meta_group_id) in want_set


def bp_kategorien_zeigen(opts, zeilen, rig_ids, rigs_name) -> list:
    """Kategorie-Dropdown in My Blueprints (Nutzer 30.09.2026: "Category
    Dropdown enthaelt unnoetige Kategorien, die gar keine baubaren Items
    enthalten, z. B. Asteroid, Celestial, Commodity"). GEMESSEN: die SDE hat
    fuer alle drei Fertigungs-Blaupausen - es sind nur keine DEINER.
    `opts` = [(cat_id, name)] (baubar laut SDE), `zeilen` = [(cat_id,
    group_id)] der Tabelle oder None (keine Einschraenkung, z. B. vor dem
    Laden oder mit "Show missing"). Rigs bekommen ihren Eintrag, sobald eine
    Zeile ein Rig ist; ihre SDE-Kategorie nur, wenn dort noch Nicht-Rigs
    stehen. Alphabetisch."""
    rig_ids = set(rig_ids or ())
    out = list(opts or [])
    if zeilen is not None:
        kats, hat_rig = set(), False
        for _c, _g in zeilen:
            if _g is not None and _g in rig_ids:
                hat_rig = True
            elif _c is not None:
                kats.add(_c)
        out = [o for o in out if o[0] in kats]
        if hat_rig:
            out.append((RIGS_KAT, rigs_name))
    elif rig_ids and out:
        out.append((RIGS_KAT, rigs_name))
    return sorted(out, key=lambda _o: str(_o[1]).lower())


def group_options(category_id=None) -> list:
    """List of (group_id, name) for groups actually present, optionally
    beschränkt auf eine Kategorie - für einen "Kategorie -> Gruppe"-Filter
    (z.B. Ship -> Frigate), damit man z.B. exakt "T1 -> Schiffe -> Fregatten"
    filtern kann statt nur die grobe Kategorie "Schiffe"."""
    if not os.path.exists(_db_path()):
        return []
    try:
        with _conn() as c:
            if category_id is not None:
                rows = c.execute(
                    "SELECT DISTINCT ic.group_id, gn.name FROM item_cat ic "
                    "LEFT JOIN group_name gn ON gn.group_id=ic.group_id "
                    "WHERE gn.name IS NOT NULL AND ic.category_id=? ORDER BY gn.name",
                    (category_id,)).fetchall()
            else:
                rows = c.execute(
                    "SELECT DISTINCT ic.group_id, gn.name FROM item_cat ic "
                    "LEFT JOIN group_name gn ON gn.group_id=ic.group_id "
                    "WHERE gn.name IS NOT NULL ORDER BY gn.name").fetchall()
            return [(r["group_id"], r["name"]) for r in rows]
    except Exception:
        return []


def buildable_group_options(category_id=None) -> list:
    """Wie group_options(), aber NUR Gruppen mit mindestens einem tatsächlich
    baubaren Produkt (siehe buildable_category_options())."""
    if not os.path.exists(_db_path()):
        return []
    try:
        with _conn() as c:
            placeholders = ",".join("?" * len(ACTIVITIES))
            params = list(ACTIVITIES)
            cat_clause = ""
            if category_id is not None:
                cat_clause = "AND ic.category_id=? "
                params.append(category_id)
            rows = c.execute(
                "SELECT DISTINCT ic.group_id, gn.name FROM item_cat ic "
                "JOIN products p ON p.product_id = ic.type_id "
                "LEFT JOIN group_name gn ON gn.group_id=ic.group_id "
                f"WHERE gn.name IS NOT NULL AND p.activity_id IN ({placeholders}) "
                f"{cat_clause}ORDER BY gn.name", params).fetchall()
            return [(r["group_id"], r["name"]) for r in rows]
    except Exception:
        return []


def sde_ready() -> bool:
    if not os.path.exists(_db_path()):
        return False
    try:
        with _conn() as c:
            n = c.execute("SELECT COUNT(*) AS n FROM products").fetchone()
        return n and n["n"] > 0
    except Exception:
        return False


def times_ready() -> bool:
    """True if the build-time table (industryActivity) is populated."""
    if not os.path.exists(_db_path()):
        return False
    try:
        with _conn() as c:
            n = c.execute("SELECT COUNT(*) AS n FROM activities").fetchone()
        return bool(n and n["n"] > 0)
    except Exception:
        return False


_BASE = "https://www.fuzzwork.co.uk/dump/latest/"
_TABLES = {
    "materials": "industryActivityMaterials",
    "products": "industryActivityProducts",
    "probabilities": "industryActivityProbabilities",
}


_SQLITE_URL = "https://www.fuzzwork.co.uk/dump/latest-sqlite.db.gz"


# de_scan4: aus - ENTWICKLER-DIAGNOSEN (Sitzung 17): die _write_*_diagnostic-
# Funktionen schreiben nur Textdateien zum Nachsehen, nie in die Oberflaeche.
def _write_max_runs_diagnostic(src, act_has_max_runs):
    """DIAGNOSE (rein lesend): schreibt app_data_dir/max_runs_diagnose.txt.
    Zweck: der Blueprints-Tab zeigte 'MAX RUNS/JOB' überall als '-' (0), was
    'Empf. Kopien' immer auf 1 zwingt, egal wie viele Runs gebraucht werden.
    Diese Diagnose zeigt die ROHEN maxProductionLimit-Werte für ein paar
    bekannte Items (Komponente + Reaktion + Endprodukt), damit klar wird, ob
    a) die Spalte gar nicht gelesen wurde (act_has_max_runs=False) oder
    b) sie gelesen wurde, aber echte 0-Werte liefert (= laut SDE kein Limit
       für diese Items, meine Annahme war dann falsch)."""
    import os as _os

    def q(sql, params=()):
        try:
            return src.execute(sql, params).fetchall()
        except Exception:
            return None

    L = [f"MOTOR MARKET — MAX-RUNS-DIAGNOSE (maxProductionLimit)",
        f"act_has_max_runs (Spalte gefunden?): {act_has_max_runs}",
        "=" * 70]
    sample_names = ["Nanoelectrical Microprocessor", "Antimatter Reactor Unit",
                    "Retribution", "Tesseract Capacitor Unit", "Punisher"]
    for nm in sample_names:
        row = q("SELECT typeID FROM invTypes WHERE typeName=?", (nm,))
        if not row:
            L.append(f"\n[{nm}]  NICHT in invTypes gefunden")
            continue
        tid = row[0][0]
        act = q("SELECT activityID, typeID, maxProductionLimit, time "
                "FROM industryActivity WHERE typeID=?", (tid,))
        L.append(f"\n[{nm}  (typeID {tid})]")
        if act:
            for a in act:
                L.append(f"    activityID={a[0]} maxProductionLimit={a[2]} time={a[3]}")
        else:
            L.append("    KEIN industryActivity-Eintrag (evtl. kein Blueprint-Rezept)")
    path = _os.path.join(config.app_data_dir(), "max_runs_diagnose.txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    return path


def _write_decryptor_diagnostic(dec_records):
    """DIAGNOSE (rein lesend): schreibt app_data_dir/decryptor_diagnose.txt.
    Dump der aus der SDE extrahierten Decryptor-Werte (prob_mult, me_mod,
    te_mod, run_mod je type_id), um sie gegen die Ingame-Tooltips zu
    verifizieren (Quelle der Wahrheit: Rechtsklick -> Info auf den Decryptor)."""
    import os as _os
    L = ["MOTOR MARKET — DECRYPTOR-DIAGNOSE (aus SDE extrahiert)",
        "Format: Name (typeID): prob_mult=X me_mod=X te_mod=X run_mod=X",
        "Vergleich mit Ingame-Tooltip: prob_mult 1.20 = '+20%', 0.60 = '-40%' usw.",
        "=" * 70]
    for tid, name, prob, me, te, runs in sorted(dec_records, key=lambda r: r[1]):
        L.append(f"{name} ({tid}): prob_mult={prob} me_mod={me} te_mod={te} "
                 f"run_mod={runs}")
    path = _os.path.join(config.app_data_dir(), "decryptor_diagnose.txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    return path


def _write_struct_role_diagnostic(src):
    """DIAGNOSE (rein lesend): schreibt app_data_dir/struct_role_diagnose.txt.
    Zweck: pr\u00fcfen, WIE die SDE die Struktur-Rollen-Zeitboni (Raitaru -15%,
    Azbel -20%, Sotiyo -30% Fertigung; Tatara -25% Reaktion; Athanor 0%)
    dokumentiert. Type-IDs werden per NAME aus invTypes gesucht (nicht
    hartkodiert), damit auch das aus der SDE kommt. Bricht den SDE-Load nie ab."""
    import os as _os

    def q(sql, params=()):
        try:
            return src.execute(sql, params).fetchall()
        except Exception:
            return None

    names = ["Raitaru", "Azbel", "Sotiyo", "Athanor", "Tatara"]
    L = []
    L.append("MOTOR MARKET — STRUKTUR-ROLLEN-BONI-DIAGNOSE (Job-Zeit-Prozentsätze)")
    L.append("Zweck: herausfinden, ob/wie die SDE die Struktur-Zeitboni "
             "(Raitaru -15%, Azbel -20%, Sotiyo -30% Fertigung; Tatara -25% "
             "Reaktion) selbst dokumentiert. Type-IDs per Name aus invTypes.")
    L.append("=" * 70)

    for nm in names:
        row = q("SELECT typeID FROM invTypes WHERE typeName=?", (nm,))
        if not row:
            L.append(f"\n[{nm}]  NICHT in invTypes gefunden (Name-Mismatch?)")
            continue
        tid = row[0][0]
        L.append(f"\n[{nm}  (typeID {tid})]")
        desc = q("SELECT description FROM invTypes WHERE typeID=?", (tid,))
        if desc and desc[0][0]:
            L.append("  invTypes.description:")
            for line in str(desc[0][0]).splitlines():
                L.append(f"    {line}")
        eff = q("SELECT te.effectID, e.effectName FROM dgmTypeEffects te "
                "JOIN dgmEffects e ON e.effectID=te.effectID WHERE te.typeID=?",
                (tid,))
        if eff:
            L.append("  dgmTypeEffects:")
            for e in eff:
                L.append(f"    effectID={e[0]}  {e[1]}")
        at = q("SELECT ta.attributeID, at.attributeName, ta.valueInt, ta.valueFloat "
               "FROM dgmTypeAttributes ta "
               "LEFT JOIN dgmAttributeTypes at ON at.attributeID=ta.attributeID "
               "WHERE ta.typeID=?", (tid,))
        if at:
            L.append("  dgmTypeAttributes:")
            for a in at:
                val = a[2] if a[2] is not None else a[3]
                L.append(f"    attr {a[0]:>5} {str(a[1] or '?'):<40} = {val}")
        else:
            L.append("  dgmTypeAttributes: (keine)")

    L.append("\n[Breite Suche] Attribute mit 'Structure'/'Role'/'Job' im Namen, "
             "die auf einen Zeitbonus hindeuten könnten:")
    wide = q("SELECT attributeID, attributeName FROM dgmAttributeTypes "
             "WHERE (attributeName LIKE '%Structure%' OR attributeName LIKE '%Role%') "
             "AND (attributeName LIKE '%Time%' OR attributeName LIKE '%Job%' "
             "OR attributeName LIKE '%Bonus%')")
    for r in sorted(wide or [], key=lambda x: x[1] or ""):
        L.append(f"    attr {r[0]:>5}  {r[1]}")

    L.append("\n[Breite Suche 2] Attribute mit 'Manufactur'/'Research'/'Industry' "
             "im Namen (unabhängig von 'Structure'/'Role'):")
    wide2 = q("SELECT attributeID, attributeName FROM dgmAttributeTypes "
              "WHERE attributeName LIKE '%Manufactur%' "
              "OR attributeName LIKE '%esearch%' "
              "OR (attributeName LIKE '%ndustry%' AND attributeName LIKE '%ime%')")
    for r in sorted(wide2 or [], key=lambda x: x[1] or ""):
        L.append(f"    attr {r[0]:>5}  {r[1]}")

    L.append("\n[attr 2562 attributeStructureManufactureTimeMultiplier] "
             "Welche Typen haben dieses Attribut gesetzt? (erste 30, um zu sehen "
             "ob es Rigs, Skills, oder doch Strukturen sind):")
    owners = q("SELECT ta.typeID, t.typeName, ta.valueInt, ta.valueFloat "
              "FROM dgmTypeAttributes ta LEFT JOIN invTypes t ON t.typeID=ta.typeID "
              "WHERE ta.attributeID=2562 LIMIT 30")
    for o in (owners or []):
        val = o[2] if o[2] is not None else o[3]
        L.append(f"    typeID={o[0]:>6}  {str(o[1] or '?'):<45} = {val}")
    if not owners:
        L.append("    (kein Typ in der SDE hat attr 2562 gesetzt)")

    path = _os.path.join(config.app_data_dir(), "struct_role_diagnose.txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    return path


def _write_implant_diagnostic(src):
    """DIAGNOSE (rein lesend): schreibt app_data_dir/implant_diagnose.txt.
    Zweck: das Tool berücksichtigt bisher KEINE Implantate für die Fertigungs-
    /Reaktionszeit (nur Skills). Diese Diagnose sucht alle Implantat-Typen mit
    'Beancounter' im Namen (die bekannte Fertigungszeit-Serie, z.B. BX-804)
    UND generell alles mit 'Industry'/'Reaction' im Namen unter den Implant-
    Market-Gruppen, dumpt deren dgmTypeAttributes, damit klar wird, WELCHES
    Attribut den %-Bonus trägt (Vermutung: dasselbe 'manufacturingTimeBonus'
    wie beim Industry-Skill - aber NICHT geraten, sondern hier verifiziert)."""
    import os as _os

    def q(sql, params=()):
        try:
            return src.execute(sql, params).fetchall()
        except Exception:
            return None

    L = ["MOTOR MARKET — IMPLANTAT-DIAGNOSE (Fertigungs-/Reaktionszeit-Boni)",
        "Zweck: welche Implantate geben Zeit-Boni, und über welches SDE-"
        "Attribut? Bisher hartkodiert NICHTS berücksichtigt.",
        "=" * 70]
    rows = q("SELECT typeID, typeName FROM invTypes WHERE typeName LIKE "
            "'%Beancounter%' ORDER BY typeName")
    if not rows:
        L.append("\nKEINE 'Beancounter'-Implantate in invTypes gefunden.")
    for tid, nm in (rows or []):
        L.append(f"\n[{nm}  (typeID {tid})]")
        desc = q("SELECT description FROM invTypes WHERE typeID=?", (tid,))
        if desc and desc[0][0]:
            L.append("  invTypes.description:")
            for line in str(desc[0][0]).splitlines():
                L.append(f"    {line}")
        at = q("SELECT ta.attributeID, at.attributeName, ta.valueInt, ta.valueFloat "
               "FROM dgmTypeAttributes ta "
               "LEFT JOIN dgmAttributeTypes at ON at.attributeID=ta.attributeID "
               "WHERE ta.typeID=?", (tid,))
        if at:
            L.append("  dgmTypeAttributes:")
            for a in at:
                val = a[2] if a[2] is not None else a[3]
                L.append(f"    attr {a[0]:>5} {str(a[1] or '?'):<40} = {val}")
        else:
            L.append("  dgmTypeAttributes: (keine)")
    path = _os.path.join(config.app_data_dir(), "implant_diagnose.txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    return path


def _write_reprocess_diagnostic(src):
    """DIAGNOSE (rein lesend): schreibt app_data_dir/reprocess_diagnose.txt.
    Zweck (1.0.9): BEVOR eine Ausbeuteformel in den Bauplan kommt, muss
    sichtbar sein, was die SDE ueber Reprocessing weiss - Attributnamen,
    die Skills der Gruppe "Reprocessing", die Beancounter-Reprocessing-
    Implantate, und die Attribute von Veldspar / Compressed Veldspar /
    Unrefined Hexite / Athanor / Tatara / Reprocessing-Rigs. Nichts wird
    interpretiert, nur gezeigt. Bricht den SDE-Load nie ab."""
    import os as _os

    def q(sql, params=()):
        try:
            return src.execute(sql, params).fetchall()
        except Exception:
            return None

    def attrs(tid):
        at = q("SELECT ta.attributeID, at.attributeName, ta.valueInt, ta.valueFloat "
               "FROM dgmTypeAttributes ta "
               "LEFT JOIN dgmAttributeTypes at ON at.attributeID=ta.attributeID "
               "WHERE ta.typeID=? ORDER BY ta.attributeID", (tid,))
        if not at:
            return ["    dgmTypeAttributes: (keine)"]
        return [f"    attr {a[0]:>5} {str(a[1] or '?'):<44} = "
                f"{a[2] if a[2] is not None else a[3]}" for a in at]

    def block(title, rows):
        L.append("")
        L.append(f"== {title} ==")
        if not rows:
            L.append("  (nichts gefunden)")
            return
        for tid, nm in rows:
            L.append(f"  [{nm}  (typeID {tid})]")
            L.extend(attrs(tid))

    L = ["MOTOR MARKET - REPROCESSING-DIAGNOSE (1.0.9)",
         "Zweck: was die SDE ueber Reprocessing-Ausbeute weiss. Nur gezeigt, "
         "nicht interpretiert.",
         "=" * 70, "",
         "== Attributnamen mit 'reproc' oder 'refin' =="]
    names = q("SELECT attributeID, attributeName FROM dgmAttributeTypes "
              "WHERE LOWER(attributeName) LIKE '%reproc%' "
              "OR LOWER(attributeName) LIKE '%refin%' ORDER BY attributeID")
    for aid, an in (names or []):
        L.append(f"  {aid:>5}  {an}")
    if not names:
        L.append("  (keine)")
    grp = q("SELECT groupID FROM invTypes WHERE typeName='Reprocessing'")
    block("Skills in der Gruppe von 'Reprocessing'",
          q("SELECT typeID, typeName FROM invTypes WHERE groupID=? ORDER BY typeName",
            (grp[0][0],)) if grp else [])
    block("Implantate 'Beancounter Reprocessing'",
          q("SELECT typeID, typeName FROM invTypes "
            "WHERE typeName LIKE '%Beancounter%Reprocessing%' ORDER BY typeName"))
    block("Erze / Unrefined (Beispiele)",
          q("SELECT typeID, typeName FROM invTypes WHERE typeName IN "
            "('Veldspar','Compressed Veldspar','Unrefined Hexite','Hexite') "
            "ORDER BY typeName"))
    block("Refineries", q("SELECT typeID, typeName FROM invTypes "
                          "WHERE typeName IN ('Athanor','Tatara') ORDER BY typeName"))
    block("Reprocessing-Rigs (Standup)",
          q("SELECT typeID, typeName FROM invTypes "
            "WHERE typeName LIKE 'Standup%Reprocessing%' ORDER BY typeName"))
    path = _os.path.join(config.app_data_dir(), "reprocess_diagnose.txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    return path


def _write_skill_diagnostic(src):
    """DIAGNOSE (rein lesend): schreibt app_data_dir/skill_diagnose.txt.
    Zweck: prüfen, WIE/OB die SDE die Job-Zeit-Prozentsätze der Skills Industry
    (3380, hartkodiert -4%/Stufe), Advanced Industry (3388, hartkodiert -3%/Stufe)
    und Reactions (45746, hartkodiert -4%/Stufe) selbst dokumentiert – entweder
    als Dogma-Attribut/-Effekt ODER (wahrscheinlicher, da alter Kern-Mechanismus
    von vor dem generischen Skill-Bonus-System) im Klartext der invTypes.description.
    Bricht den SDE-Load nie ab."""
    import os as _os

    def q(sql, params=()):
        try:
            return src.execute(sql, params).fetchall()
        except Exception:
            return None

    skill_ids = {3380: "Industry", 3388: "Advanced Industry", 45746: "Reactions"}

    L = []
    L.append("MOTOR MARKET — SKILL-DIAGNOSE (Job-Zeit-Prozentsätze)")
    L.append("Zweck: herausfinden, ob/wie die SDE die -4%/-3%/-4%-pro-Stufe-Werte")
    L.append("von Industry/Advanced Industry/Reactions selbst dokumentiert.")
    L.append("=" * 70)

    for sid, sname in skill_ids.items():
        L.append(f"\n[{sname}  (typeID {sid})]")
        # 1) Klartext-Beschreibung (invTypes.description) - oft die Quelle für
        #    solche alten, nicht-generischen Skill-Boni.
        desc = q("SELECT description FROM invTypes WHERE typeID=?", (sid,))
        if desc and desc[0][0]:
            L.append("  invTypes.description:")
            for line in str(desc[0][0]).splitlines():
                L.append(f"    {line}")
        else:
            L.append("  invTypes.description: (leer / nicht gefunden)")
        # 2) Dogma-Effekte des Skills
        eff = q("SELECT te.effectID, e.effectName FROM dgmTypeEffects te "
                "JOIN dgmEffects e ON e.effectID=te.effectID WHERE te.typeID=?",
                (sid,))
        if eff:
            L.append("  dgmTypeEffects:")
            for e in eff:
                L.append(f"    effectID={e[0]}  {e[1]}")
        else:
            L.append("  dgmTypeEffects: (keine)")
        # 3) Dogma-Attribute des Skills (Wert könnte der %-Satz selbst sein)
        at = q("SELECT ta.attributeID, at.attributeName, ta.valueInt, ta.valueFloat "
               "FROM dgmTypeAttributes ta "
               "LEFT JOIN dgmAttributeTypes at ON at.attributeID=ta.attributeID "
               "WHERE ta.typeID=?", (sid,))
        if at:
            L.append("  dgmTypeAttributes:")
            for a in at:
                val = a[2] if a[2] is not None else a[3]
                L.append(f"    attr {a[0]:>5} {str(a[1] or '?'):<38} = {val}")
        else:
            L.append("  dgmTypeAttributes: (keine)")

    # 4) Breite Suche: alle Dogma-Attribut-NAMEN, die auf einen generischen
    #    Job-Zeit-Bonus-Mechanismus hindeuten könnten (falls Punkt 1-3 oben leer
    #    sind, damit wir wissen, wonach wir stattdessen suchen müssten).
    L.append("\n[Breite Suche] Attribute mit 'Job' oder 'Industry' oder 'Time' im "
             "Namen (evtl. Kandidat für einen generischen Mechanismus):")
    wide = q("SELECT attributeID, attributeName FROM dgmAttributeTypes "
             "WHERE attributeName LIKE '%Job%' OR attributeName LIKE '%Industry%' "
             "OR (attributeName LIKE '%Time%' AND attributeName LIKE '%Bonus%')")
    for r in sorted(wide or [], key=lambda x: x[1] or ""):
        L.append(f"    attr {r[0]:>5}  {r[1]}")

    path = _os.path.join(config.app_data_dir(), "skill_diagnose.txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    return path


def _write_rig_diagnostic(src, rig_rows, time_attr_ids=None, mat_attr_ids=None,
                          cost_attr_ids=None):
    """DIAGNOSE (rein lesend): schreibt app_data_dir/rig_diagnose.txt und zeigt,
    WIE die SDE die betroffenen Item-Gruppen eines Struktur-Rigs speichert.
    Grundlage für die kategorie-spezifische Rig-Wirkung. Bricht den SDE-Load nie ab.
    """
    import os as _os

    def q(sql, params=()):
        try:
            return src.execute(sql, params).fetchall()
        except Exception:
            return None

    def names_for(ids, table, id_col, name_col):
        out = {}
        if not ids:
            return out
        rows = q(f"SELECT {id_col},{name_col} FROM {table} "
                 f"WHERE {id_col} IN ({','.join('?' * len(ids))})", tuple(ids)) or []
        for r in rows:
            out[int(r[0])] = r[1]
        return out

    L = []
    L.append("MOTOR MARKET — RIG-DIAGNOSE (Rig -> betroffene Item-Gruppen)")
    L.append("Zweck: herausfinden, wie CCP/SDE speichert, worauf ein Rig wirkt.")
    L.append("=" * 70)

    # 0) ALLE rohen "Standup..."-Namen aus der SDE, unverändert – für die Suche nach
    # Dubletten/fehlenden Rigs (z. B. Tatara: Reactor Efficiency, Reprocessing Monitor).
    L.append("\n[0] ALLE rohen Standup-Items aus der SDE (typeID, Name) – ungefiltert:")
    for r in sorted((rig_rows or []), key=lambda x: (x[1] or "")):
        L.append(f"    #{r[0]}  {r[1]!r}")

    # 0b) Welche Attribut-IDs wurden für Zeit-/Material-/Kosten-Bonus über den
    # Attributnamen gefunden (dynamisch, s. download_sde)? Falls hier nur der
    # Fallback (2593/2594/2595) drinsteht, hat die Namenssuche NICHTS gefunden –
    # dann liegt der Rig-Bonus vermutlich auf ganz anderen IDs oder einem ganz
    # anderen Mechanismus (z.B. industryModifierSources statt dgmTypeAttributes).
    L.append("\n[0b] Für Rig-Boni verwendete Attribut-IDs (per Namenssuche gefunden):")
    L.append(f"    Zeit-Bonus-IDs:     {sorted(time_attr_ids or [2593])}")
    L.append(f"    Material-Bonus-IDs: {sorted(mat_attr_ids or [2594])}")
    L.append(f"    Kosten-Bonus-IDs:   {sorted(cost_attr_ids or [2595])}")
    attr_name_hits = q(
        "SELECT attributeID, attributeName FROM dgmAttributeTypes "
        "WHERE attributeName LIKE '%Rig%Bonus%'") or []
    L.append("    ALLE Attribute in der SDE, deren Name '...Rig...Bonus...' enthält:")
    for r in sorted(attr_name_hits, key=lambda x: x[1] or ""):
        L.append(f"      attr {r[0]:>5}  {r[1]}")

    # 1) Welche relevanten Tabellen gibt es ueberhaupt im Dump?
    tabs = q("SELECT name FROM sqlite_master WHERE type='table'") or []
    tnames = sorted(t[0] for t in tabs)
    rel = [t for t in tnames if any(k in t.lower() for k in
           ("industr", "modifier", "buff", "filter", "effect", "dgm"))]
    L.append("\n[1] Relevante Tabellen im SDE-Dump:")
    for t in rel:
        L.append(f"    - {t}")

    # 2) Zielrigs = genau die Kategorien aus deinem Setup + die beiden Tatara-Rigs
    # (Reactor Efficiency / Reprocessing Monitor müssen IMMER dabei sein, nicht nur
    # lose per "Reactor"-Teilstring – sonst gewinnt z.B. "Reactor Control Unit"
    # [ein irrelevantes altes POS-Modul] den Platz und die echten Rigs fehlen).
    want_tokens = ["Advanced Component", "Equipment", "Capital Ship",
                   "Basic Capital Component", "Structure"]
    must_have = ["Reactor Efficiency", "Reprocessing Monitor"]
    targets = []
    for r in (rig_rows or []):
        nm = r[1] or ""
        if any(tok in nm for tok in must_have):
            targets.append((int(r[0]), nm))     # IMMER dabei, keine Dedup-Auswahl
    for r in (rig_rows or []):
        nm = r[1] or ""
        if "Manufacturing Efficiency" in nm and any(tok in nm for tok in want_tokens):
            targets.append((int(r[0]), nm))
    # pro Kategorie-Token nur EIN Rig (das erste), damit der Report kurz bleibt –
    # gilt NICHT für must_have (die kommen immer alle rein).
    seen = set(); picked = []
    for tid, nm in targets:
        if any(tok in nm for tok in must_have):
            picked.append((tid, nm))
            continue
        tok = next((t for t in want_tokens if t in nm), nm)
        if tok in seen:
            continue
        seen.add(tok); picked.append((tid, nm))
    if not picked:                                   # Fallback: irgendein Mfg-Rig
        picked = [(int(r[0]), r[1]) for r in (rig_rows or [])
                  if "Manufacturing Efficiency" in (r[1] or "")][:5]

    # Attribut-Namen einmalig laden
    L.append("\n[2] Ziel-Rigs (aus deinem Setup):")
    for tid, nm in picked:
        L.append(f"    #{tid}  {nm}")

    for tid, nm in picked:
        L.append("\n" + "-" * 70)
        L.append(f"RIG #{tid}  {nm}")

        # 2a) industryModifierSources / aehnliche Tabellen (das waere die Gold-Quelle)
        for tbl in ("industryModifierSources", "industryTargetFilters",
                    "industryActivityModifiers", "ramInstallationTypeContents"):
            if tbl not in tnames:
                continue
            cols = q(f"PRAGMA table_info({tbl})") or []
            colnames = [c[1] for c in cols]
            # nach typeID-Spalte filtern, wenn vorhanden
            tcol = next((c for c in colnames if c.lower() in
                         ("typeid", "structuretypeid", "sourcetypeid")), None)
            if tcol:
                rows = q(f"SELECT * FROM {tbl} WHERE {tcol}=?", (tid,)) or []
            else:
                rows = q(f"SELECT * FROM {tbl} LIMIT 3") or []
            if rows:
                L.append(f"  [{tbl}] Spalten: {colnames}")
                for row in rows[:8]:
                    L.append(f"    {tuple(row)}")

        # 2b) Dogma-Effekte des Rigs
        eff = q("SELECT e.effectID, e.effectName FROM dgmTypeEffects te "
                "JOIN dgmEffects e ON e.effectID=te.effectID WHERE te.typeID=?",
                (tid,)) or []
        if eff:
            L.append("  [dgmTypeEffects] Effekte:")
            for e in eff[:12]:
                L.append(f"    effectID={e[0]}  {e[1]}")

        # 2c) Dogma-Attribute des Rigs (Werte koennten Gruppen-/Kategorie-IDs sein)
        at = q("SELECT ta.attributeID, at.attributeName, ta.valueInt, ta.valueFloat "
               "FROM dgmTypeAttributes ta "
               "LEFT JOIN dgmAttributeTypes at ON at.attributeID=ta.attributeID "
               "WHERE ta.typeID=?", (tid,)) or []
        if at:
            L.append("  [dgmTypeAttributes] Attribute:")
            grp_ids = set(); cat_ids = set()
            for a in at:
                val = a[2] if a[2] is not None else a[3]
                L.append(f"    attr {a[0]:>5} {str(a[1] or '?'):<38} = {val}")
                # Werte, die wie Gruppen-/Kategorie-IDs aussehen, spaeter aufloesen
                nm2 = (a[1] or "").lower()
                if "group" in nm2 and a[2]:
                    grp_ids.add(int(a[2]))
                if "categor" in nm2 and a[2]:
                    cat_ids.add(int(a[2]))
            gm = names_for(list(grp_ids), "invGroups", "groupID", "groupName")
            cm = names_for(list(cat_ids), "invCategories", "categoryID", "categoryName")
            for gid, gn in gm.items():
                L.append(f"      -> Gruppe {gid} = {gn}")
            for cid, cn in cm.items():
                L.append(f"      -> Kategorie {cid} = {cn}")

    path = _os.path.join(config.app_data_dir(), "rig_diagnose.txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    return path


# de_scan4: an


def download_sde(progress=None):
    """Download the complete Fuzzwork SDE SQLite database and read the recipe
    tables directly. This is robust against the per-table files being renamed or
    removed (which is what broke the old approach). progress(done, total)."""
    import gzip
    import os as _os
    import shutil
    import sqlite3
    import tempfile
    init_db()
    agents = [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
        "MotorMarket/1.0 (+EVE trading tool)",
    ]

    # 1) stream the (large, ~140 MB) gzipped database to a temp file
    tmp_gz = tempfile.NamedTemporaryFile(suffix=".db.gz", delete=False).name
    last_err = None
    ok = False
    for ua in agents:
        try:
            with requests.get(_SQLITE_URL, headers={"User-Agent": ua},
                              stream=True, timeout=600) as r:
                if r.status_code != 200:
                    last_err = f"HTTP {r.status_code}"
                    continue
                total = int(r.headers.get("Content-Length", 0))
                done = 0
                with open(tmp_gz, "wb") as f:
                    for chunk in r.iter_content(chunk_size=1 << 20):
                        if chunk:
                            f.write(chunk)
                            done += len(chunk)
                            # IMMER melden (Sitzung 17, Nutzer: "bleibt bei 0%
                            # und ploppt dann auf 100%"). Nachgestellt: ohne
                            # Content-Length kam KEINE Meldung. total 0 heisst
                            # "Groesse unbekannt" - die Anzeige laeuft dann als
                            # Laufband mit MB-Zahl statt als Prozent.
                            if progress:
                                progress(done // (1 << 20), total // (1 << 20))
                ok = True
                break
        except Exception as e:  # noqa: BLE001
            last_err = f"{type(e).__name__}: {e}"
    if not ok:
        try:
            _os.remove(tmp_gz)
        except Exception:
            pass
        from .sprache import t as _txt   # `t` ist hier lokal belegt
        raise RuntimeError(_txt("Recipe database download failed: {err}").format(
            err=last_err))

    # 2) decompress to a temp .db
    # PHASE "ENTPACKEN + EINLESEN" melden (-1): dauert Sekunden bis Minuten,
    # und ohne Meldung stand der Balken so lange stumm auf 100 %.
    if progress:
        progress(-1, 0)
    tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False).name
    try:
        with gzip.open(tmp_gz, "rb") as fin, open(tmp_db, "wb") as fout:
            shutil.copyfileobj(fin, fout, length=1 << 20)
    finally:
        try:
            _os.remove(tmp_gz)
        except Exception:
            pass

    # 3) read the recipe tables straight out of the SDE database
    try:
        src = sqlite3.connect(tmp_db)
        mat = src.execute(
            "SELECT typeID,activityID,materialTypeID,quantity "
            "FROM industryActivityMaterials").fetchall()
        prod = src.execute(
            "SELECT typeID,activityID,productTypeID,quantity "
            "FROM industryActivityProducts").fetchall()
        try:
            prob = src.execute(
                "SELECT typeID,activityID,productTypeID,probability "
                "FROM industryActivityProbabilities").fetchall()
        except Exception:
            prob = []
        try:
            act = src.execute(
                "SELECT typeID,activityID,time,maxProductionLimit "
                "FROM industryActivity").fetchall()
            _act_has_max_runs = True
        except Exception:
            # Spalte heißt evtl. anders / existiert in dieser SDE-Version nicht ->
            # NICHT raten. Fallback ohne max_runs (wie bisher) + Diagnose, damit
            # wir beim nächsten Mal den echten Spaltennamen sehen.
            try:
                act = src.execute(
                    "SELECT typeID,activityID,time FROM industryActivity").fetchall()
            except Exception:
                act = []
            _act_has_max_runs = False
            try:
                _cols = src.execute("PRAGMA table_info(industryActivity)").fetchall()
                _p = os.path.join(config.app_data_dir(), "industry_activity_columns.txt")
                with open(_p, "w", encoding="utf-8") as _f:
                    # de_scan4: aus - Diagnose-Datei, nicht Oberflaeche
                    _f.write("industryActivity Spalten (maxProductionLimit nicht "
                            "gefunden):\n")
                    for _c in _cols:
                        _f.write(f"  {_c}\n")
                    # de_scan4: an
            except Exception:
                pass
        # (emm1500) RUNS JE KOPIE. Nutzer 19.12.2026, Bilder aus dem Spiel:
        # "ich kann hier nicht mehr als 30 Runs per Copy machen, MoMa will
        # aber 41" (Punisher), "daselbe bei der Cormorant, mehr als 20 gehen
        # nicht". GEMESSEN an der SDE vom 17.12.2026: `maxProductionLimit`
        # steht NICHT in `industryActivity` (dort suchte der Abruf oben seit
        # Sitzung 8 vergeblich), sondern in `industryBlueprints` - Punisher
        # 30, Cormorant 20, Rifter 30. Es ist die Obergrenze fuer die Runs
        # EINER KOPIE, KEINE Grenze fuer einen Job aus dem Original (Mjolnir
        # XL Torpedo: 100, gebaut wird aus dem Original mit 988 Runs).
        # Deshalb eine EIGENE Tabelle - `activities.max_runs` bleibt leer,
        # sonst deckelte der Run planner jeden Job aus einem Original.
        try:
            bp_lim = src.execute(
                "SELECT typeID,maxProductionLimit "
                "FROM industryBlueprints").fetchall()
        except Exception:
            bp_lim = []
        try:
            _write_max_runs_diagnostic(src, _act_has_max_runs)
        except Exception:
            pass
        # category / group / tech-level metadata for the item-category filter.
        # Prefer invTypes.metaGroupID (authoritative & complete in modern SDE);
        # fall back to invMetaTypes for older dumps.
        types_rows = []
        have_meta_col = False
        for q in (
            "SELECT t.typeID, t.groupID, g.categoryID, t.metaGroupID, t.raceID "
            "FROM invTypes t LEFT JOIN invGroups g ON g.groupID=t.groupID "
            "WHERE t.published=1",
            "SELECT t.typeID, t.groupID, g.categoryID, t.metaGroupID, t.raceID "
            "FROM invTypes t LEFT JOIN invGroups g ON g.groupID=t.groupID",
        ):
            try:
                types_rows = src.execute(q).fetchall()
                have_meta_col = True
                break
            except Exception:
                continue
        if not types_rows:
            for q in (
                "SELECT t.typeID, t.groupID, g.categoryID, t.raceID "
                "FROM invTypes t LEFT JOIN invGroups g ON g.groupID=t.groupID "
                "WHERE t.published=1",
                "SELECT t.typeID, t.groupID, g.categoryID, t.raceID "
                "FROM invTypes t LEFT JOIN invGroups g ON g.groupID=t.groupID",
            ):
                try:
                    types_rows = src.execute(q).fetchall()
                    break
                except Exception:
                    continue
        try:
            cat_rows = src.execute(
                "SELECT categoryID, categoryName FROM invCategories").fetchall()
        except Exception:
            cat_rows = []
        try:
            grp_rows = src.execute(
                "SELECT groupID, groupName FROM invGroups").fetchall()
        except Exception:
            grp_rows = []
        try:
            meta_rows = src.execute(
                "SELECT typeID, metaGroupID FROM invMetaTypes").fetchall()
        except Exception:
            meta_rows = []
        # metaLevel (dogma attribute 633): 0 = base T1, 1-4 = named "Compact/
        # Enduring/Scoped/..." modules that NPCs drop. Lets us target those
        # cheap-buy / pricey-sell named modules even though they're metaGroup 1.
        try:
            metalevel_rows = src.execute(
                "SELECT typeID, valueInt, valueFloat FROM dgmTypeAttributes "
                "WHERE attributeID = 633").fetchall()
        except Exception:
            metalevel_rows = []
        try:
            vol_rows = src.execute("SELECT typeID, volume FROM invTypes").fetchall()
        except Exception:
            vol_rows = []
        # Blueprint-Skill-Anforderungen (industryActivitySkills): pro Blueprint +
        # Aktivität die benötigten Skill-typeIDs. Die zeitrelevanten Science-Skills
        # darunter (Molecular Engineering & Co., je −1 % Fertigungszeit/Level)
        # brauchen wir, um die Job-Zeit exakt wie im Spiel zu berechnen.
        try:
            bp_skill_rows = src.execute(
                "SELECT typeID, activityID, skillID FROM industryActivitySkills"
            ).fetchall()
        except Exception:
            bp_skill_rows = []
        # PFLICHT-SKILLS JE JOB (emm1068): dieselbe Tabelle MIT der Stufe.
        # Eigene Abfrage - fehlt die Spalte in einer SDE-Fassung, bleibt nur
        # diese Liste leer (dann schraenkt der Runplaner nichts ein).
        try:
            bp_job_skill_rows = [
                (int(r[0]), int(r[1]), int(r[2]), int(r[3] or 0))
                for r in src.execute(
                    "SELECT typeID, activityID, skillID, level "
                    "FROM industryActivitySkills").fetchall()
                if int(r[1]) in (MANUFACTURING, COPYING, INVENTION, REACTION)]
        except Exception:
            bp_job_skill_rows = []
        # Welche Skills geben −1 % Fertigungszeit/Level? Das sind genau die 20
        # Wissenschafts-Skills aus der offiziellen EVE-Doku ("Science skills with 1%
        # reduction in manufacturing time per level"). Diese Liste ist eindeutig und
        # stabil – anders als eine Attribut-Namenssuche, die auch den allgemeinen
        # Industry-Skill (−4 %/Level) fälschlich mitnehmen würde. Wir lesen die
        # typeIDs per Name aus der SDE (nichts geraten – die IDs kommen aus den Daten).
        _sci_names = (
            "Advanced Small Ship Construction", "Advanced Medium Ship Construction",
            "Advanced Large Ship Construction", "Advanced Industrial Ship Construction",
            "Amarr Starship Engineering", "Caldari Starship Engineering",
            "Gallente Starship Engineering", "Minmatar Starship Engineering",
            "Electromagnetic Physics", "Electronic Engineering", "Graviton Physics",
            "High Energy Physics", "Hydromagnetic Physics", "Laser Physics",
            "Mechanical Engineering", "Molecular Engineering", "Nuclear Physics",
            "Plasma Physics", "Quantum Physics", "Rocket Science",
        )
        science_skill_ids = set()
        try:
            _q = ("SELECT typeID FROM invTypes WHERE typeName IN (%s)"
                  % ",".join("?" * len(_sci_names)))
            _rows = src.execute(_q, _sci_names).fetchall()
            science_skill_ids = {int(r[0]) for r in _rows}
        except Exception:
            science_skill_ids = set()
        # Encryption-Methods-Skills (racial + Sleeper für T3) - der eine Skill
        # neben den 2 Datacore-Skills, der laut offizieller Formel
        # (SkillModifier = 1 + Encryption/40 + (Datacore1+Datacore2)/30) die
        # Invention-Erfolgschance beeinflusst. Namen aus SDE, nichts geraten.
        _enc_names = ("Amarr Encryption Methods", "Caldari Encryption Methods",
                     "Gallente Encryption Methods", "Minmatar Encryption Methods",
                     "Sleeper Encryption Methods")
        encryption_skill_ids = set()
        try:
            _q = ("SELECT typeID FROM invTypes WHERE typeName IN (%s)"
                  % ",".join("?" * len(_enc_names)))
            _rows = src.execute(_q, _enc_names).fetchall()
            encryption_skill_ids = {int(r[0]) for r in _rows}
        except Exception:
            encryption_skill_ids = set()
        # Invention-Skill-Zuordnung: pro T1-Blueprint (typeID bei
        # activityID=INVENTION) die 1 Encryption- + 2 Datacore-Skills, die
        # laut SDE für die Erfolgschance zählen - direkt aus denselben
        # industryActivitySkills-Zeilen wie oben gefiltert, nur die Invention-
        # Aktivität statt Fertigung.
        # (emm1352) Datacore-Skills OHNE Fertigungszeit-Bonus gehoeren in
        # die Invention-Chance, aber nicht in `science_skill_ids` (die
        # steuern die Bauzeit) - s. INV_SCIENCE_NACHTRAG.
        _inv_sci_extra = ("Nanite Engineering", "Capital Ship Construction")
        inv_science_extra_ids = set()
        try:
            _q = ("SELECT typeID FROM invTypes WHERE typeName IN (%s)"
                  % ",".join("?" * len(_inv_sci_extra)))
            inv_science_extra_ids = {int(r[0]) for r in
                                     src.execute(_q, _inv_sci_extra).fetchall()}
        except Exception:
            inv_science_extra_ids = set()
        invention_skill_rows = []
        for r in bp_skill_rows:
            if int(r[1]) != INVENTION:
                continue
            sid = int(r[2])
            if sid in encryption_skill_ids or sid in science_skill_ids \
                    or sid in inv_science_extra_ids:
                invention_skill_rows.append(
                    (int(r[0]), sid, 1 if sid in encryption_skill_ids else 0))
        # Gepacktes Volumen (v.a. Schiffe/Kapitalmodule): invTypes.volume ist die
        # AS-FIT-Größe (z.B. Vagabond ~15'000 m³), invVolumes.volume die Fracht-
        # Größe (~2'500 m³ für Cruiser). Für Transport/Frachtraum zählt IMMER die
        # gepackte Größe. Manche SDE-Konvertierungen haben die Tabelle nicht oder
        # nur teilweise befüllt -> dann Fallback auf invTypes.volume (s. u.).
        try:
            pkg_vol_rows = src.execute("SELECT typeID, volume FROM invVolumes").fetchall()
        except Exception:
            pkg_vol_rows = []
        # REPROCESSING-AUSGANG (1.0.9, Vorbereitung; Nutzer 17.09.2026:
        # Unrefined-Reaktionen und Compressed Ore statt Minerale). NUR die
        # Typen, um die es geht: Kategorie 25 (Asteroid = Erze, komprimiert
        # und roh) und Kategorie 4 (Material - dort liegen die Unrefined-
        # Minerale, Gruppe "Unrefined Mineral"). Alles andere (Module ->
        # Minerale) waere Ballast. Fehlt die Tabelle in einer SDE-Fassung,
        # bleibt die Liste leer - kein Absturz, kein Raten.
        try:
            repro_rows = src.execute(
                "SELECT m.typeID, m.materialTypeID, m.quantity "
                "FROM invTypeMaterials m JOIN invTypes t ON t.typeID=m.typeID "
                "JOIN invGroups g ON g.groupID=t.groupID "
                "WHERE g.categoryID IN (25, 4)").fetchall()
        except Exception:
            repro_rows = []
        try:
            portion_rows = src.execute(
                "SELECT t.typeID, t.portionSize FROM invTypes t "
                "JOIN invGroups g ON g.groupID=t.groupID "
                "WHERE g.categoryID IN (25, 4)").fetchall()
        except Exception:
            portion_rows = []
        # REPROCESSING-SKILLS, ERZ->SKILL, IMPLANTATE (1.0.9, Vorbereitung 2,
        # 17.09.2026). Nichts davon rechnet schon im Bauplan - es wird nur
        # gesammelt, damit die Ausbeuteformel gegen die Messung im Spiel
        # geprueft werden kann (Regel 1/2). Keine ID ist hier geraten: die
        # Skill-Gruppe kommt ueber den Namen "Reprocessing", das Erz->Skill-
        # Attribut ueber seinen Namen in dgmAttributeTypes, das Implantat-
        # Attribut wird MIT NAMEN gespeichert, damit man spaeter sieht, was
        # es war. Fehlt etwas in einer SDE-Fassung: leer, kein Absturz.
        try:
            _rs_grp = src.execute(
                "SELECT groupID FROM invTypes WHERE typeName='Reprocessing'").fetchone()
            repro_skill_rows = src.execute(
                "SELECT typeID, typeName FROM invTypes WHERE groupID=?",
                (_rs_grp[0],)).fetchall() if _rs_grp else []
        except Exception:
            repro_skill_rows = []
        try:
            _aid = src.execute(
                "SELECT attributeID FROM dgmAttributeTypes "
                "WHERE attributeName='reprocessingSkillType'").fetchone()
            erz_skill_rows = src.execute(
                "SELECT ta.typeID, ta.valueInt, ta.valueFloat FROM dgmTypeAttributes ta "
                "JOIN invTypes t ON t.typeID=ta.typeID "
                "JOIN invGroups g ON g.groupID=t.groupID "
                "WHERE ta.attributeID=? AND g.categoryID IN (25, 4)",
                (_aid[0],)).fetchall() if _aid else []
        except Exception:
            erz_skill_rows = []
        try:
            repro_imp_rows = src.execute(
                "SELECT t.typeID, t.typeName, at.attributeName, ta.valueInt, ta.valueFloat "
                "FROM invTypes t JOIN dgmTypeAttributes ta ON ta.typeID=t.typeID "
                "JOIN dgmAttributeTypes at ON at.attributeID=ta.attributeID "
                "WHERE t.typeName LIKE '%Beancounter%Reprocessing%' "
                "AND (LOWER(at.attributeName) LIKE '%reproc%' "
                "OR LOWER(at.attributeName) LIKE '%refin%')").fetchall()
        except Exception:
            repro_imp_rows = []
        # STRUKTUR-BONUS und RIG-WERTE fuers Reprocessing (18.09.2026, nach der
        # Messung): Athanor/Tatara tragen strRefiningYieldBonus (2.0 / 5.5),
        # die Standup-Reprocessing-Rigs refiningYieldMultiplier (0.51 / 0.53)
        # plus hi/low/nullSecModifier (1.0 / 1.06 / 1.12). Alle IDs ueber den
        # Attributnamen, wie bei den Skills.
        def _attr_id(name):
            try:
                _r = src.execute("SELECT attributeID FROM dgmAttributeTypes "
                                 "WHERE attributeName=?", (name,)).fetchone()
                return int(_r[0]) if _r else None
            except Exception:
                return None
        try:
            _a_bonus = _attr_id("strRefiningYieldBonus")
            repro_struct_rows = src.execute(
                "SELECT t.typeID, t.typeName, ta.valueInt, ta.valueFloat "
                "FROM invTypes t JOIN dgmTypeAttributes ta ON ta.typeID=t.typeID "
                "WHERE ta.attributeID=?", (_a_bonus,)).fetchall() if _a_bonus else []
        except Exception:
            repro_struct_rows = []
        try:
            _a_mult, _a_hi, _a_low, _a_null = (
                _attr_id("refiningYieldMultiplier"), _attr_id("hiSecModifier"),
                _attr_id("lowSecModifier"), _attr_id("nullSecModifier"))
            repro_rig_rows = []
            if _a_mult:
                for _tid, _nm, _vi, _vf in src.execute(
                        "SELECT t.typeID, t.typeName, ta.valueInt, ta.valueFloat "
                        "FROM invTypes t JOIN dgmTypeAttributes ta ON ta.typeID=t.typeID "
                        "WHERE ta.attributeID=?", (_a_mult,)).fetchall():
                    _mods = []
                    for _aid in (_a_hi, _a_low, _a_null):
                        _v = None
                        if _aid:
                            _r = src.execute(
                                "SELECT valueInt, valueFloat FROM dgmTypeAttributes "
                                "WHERE typeID=? AND attributeID=?", (_tid, _aid)).fetchone()
                            if _r:
                                _v = _r[0] if _r[0] is not None else _r[1]
                        _mods.append(_v)
                    repro_rig_rows.append((_tid, _nm, _vi if _vi is not None else _vf,
                                           _mods[0], _mods[1], _mods[2]))
        except Exception:
            repro_rig_rows = []
        try:
            _write_reprocess_diagnostic(src)   # Diagnose: Reprocessing in der SDE
        except Exception:
            pass
        # Struktur-Rigs (Standup) + ihre Boni. Die Attribut-IDs 2593/2594/2595 sind
        # NUR für Fertigungs-Rigs bestätigt (Name "attributeEngRig...Bonus" - "Eng" =
        # Engineering). Reaktions-/Refinery-Rigs könnten andere IDs mit demselben
        # Namensmuster benutzen -> IDs über dgmAttributeTypes.attributeName suchen,
        # statt sie zu erraten. Fallback auf 2593/2594/2595, falls die Namenssuche
        # nichts findet (z. B. sehr alte SDE ohne dgmAttributeTypes-Namen).
        try:
            attr_name_rows = src.execute(
                "SELECT attributeID, attributeName FROM dgmAttributeTypes "
                "WHERE attributeName LIKE '%RigTimeBonus%' "
                "OR attributeName LIKE '%RigMatBonus%' "
                "OR attributeName LIKE '%RigMaterialBonus%' "
                "OR attributeName LIKE '%RigCostBonus%'").fetchall()
        except Exception:
            attr_name_rows = []
        time_attr_ids, mat_attr_ids, cost_attr_ids = set(), set(), set()
        for _aid, _aname in attr_name_rows:
            try:
                _aid = int(_aid)
            except (TypeError, ValueError):
                continue
            _n = (_aname or "").lower()
            if "timebonus" in _n:
                time_attr_ids.add(_aid)
            elif "matbonus" in _n or "materialbonus" in _n:
                mat_attr_ids.add(_aid)
            elif "costbonus" in _n:
                cost_attr_ids.add(_aid)
        if not time_attr_ids:
            time_attr_ids = {2593}
        if not mat_attr_ids:
            mat_attr_ids = {2594}
        if not cost_attr_ids:
            cost_attr_ids = {2595}
        _all_rig_attr_ids = time_attr_ids | mat_attr_ids | cost_attr_ids
        try:
            rig_rows = src.execute(
                "SELECT t.typeID, t.typeName, g.groupName "
                "FROM invTypes t LEFT JOIN invGroups g ON g.groupID=t.groupID "
                "WHERE t.typeName LIKE 'Standup%' AND t.published=1").fetchall()
        except Exception:
            rig_rows = []
        try:
            _ids_str = ",".join(str(i) for i in _all_rig_attr_ids)
            rig_attr_rows = src.execute(
                "SELECT typeID, attributeID, valueFloat, valueInt "
                f"FROM dgmTypeAttributes WHERE attributeID IN ({_ids_str})").fetchall()
        except Exception:
            rig_attr_rows = []
        # Rig-Effekt-Namen (rig<Domäne>Manufacture/Reaction...Bonus) → betroffene
        # Item-Art. Nur für Standup-Rigs, nur echte Bonus-Effekte.
        try:
            rig_eff_rows = src.execute(
                "SELECT te.typeID, e.effectName FROM dgmTypeEffects te "
                "JOIN dgmEffects e ON e.effectID=te.effectID "
                "JOIN invTypes t ON t.typeID=te.typeID "
                "WHERE t.typeName LIKE 'Standup%' AND e.effectName LIKE 'rig%Bonus'"
                ).fetchall()
        except Exception:
            rig_eff_rows = []
        # Decryptors + ihre Boni: 1112=Chance, 1113=ME, 1114=TE, 1124=Runs
        try:
            dec_rows = src.execute(
                "SELECT t.typeID, t.typeName FROM invTypes t "
                "LEFT JOIN invGroups g ON g.groupID=t.groupID "
                "WHERE g.groupName='Generic Decryptor' AND t.published=1").fetchall()
        except Exception:
            dec_rows = []
        try:
            dec_attr_rows = src.execute(
                "SELECT typeID, attributeID, valueFloat, valueInt "
                "FROM dgmTypeAttributes WHERE attributeID IN (1112, 1113, 1114, 1124)").fetchall()
        except Exception:
            dec_attr_rows = []
        try:
            _write_rig_diagnostic(src, rig_rows, time_attr_ids, mat_attr_ids,
                                  cost_attr_ids)   # Diagnose: Rig→Gruppen-Mapping
        except Exception:
            pass
        try:
            _write_skill_diagnostic(src)   # Diagnose: Skill-Zeitboni-Quelle in SDE
        except Exception:
            pass
        try:
            _write_struct_role_diagnostic(src)   # Diagnose: Struktur-Rollen-Boni in SDE
        except Exception:
            pass
        try:
            _write_implant_diagnostic(src)   # Diagnose: Implantat-Zeitboni in SDE
        except Exception:
            pass
        # Fertigungszeit-Implantate (Zainou 'Beancounter' Industry BX-80X) aus der
        # SDE extrahieren. Nutzt dasselbe Attribut (440 manufacturingTimeBonus),
        # das für den Industry-SKILL bereits verifiziert ist - plausibelste Quelle,
        # da CCP denselben Mechanismus für Skill UND Implantat verwendet. Wird
        # zusätzlich per implant_diagnose.txt gegengecheckt, NICHT blind vertraut.
        try:
            _imp_rows = src.execute(
                "SELECT t.typeID, t.typeName, ta.valueFloat, ta.valueInt "
                "FROM invTypes t JOIN dgmTypeAttributes ta ON ta.typeID=t.typeID "
                "WHERE t.typeName LIKE '%Beancounter%Industry%' AND ta.attributeID=440"
            ).fetchall()
            _imp_records = []
            for tid, nm, vf, vi in _imp_rows:
                val = vf if vf is not None else vi
                if val is not None:
                    _imp_records.append((tid, nm, "manufacturing", float(val)))
            if _imp_records:
                with _conn() as _c:
                    _c.execute("DELETE FROM implant_time_bonus")
                    _c.executemany(
                        "INSERT OR REPLACE INTO implant_time_bonus"
                        "(type_id,name,activity,pct) VALUES (?,?,?,?)", _imp_records)
        except Exception:
            pass
        # Skill-Zeitboni SELBST aus der SDE lesen (nicht mehr hartkodiert). Namen
        # per skill_diagnose.txt verifiziert: manufacturingTimeBonus (Industry),
        # advancedIndustrySkillIndustryJobTimeBonus (Advanced Industry),
        # reactionTimeBonus (Reactions). Bei Namensänderung in künftigen SDE-
        # Releases bricht das NICHT den Load (try/except) – nur skill_time_factor()
        # fällt dann auf die zuletzt bekannten Werte zurück (s. dort).
        try:
            _skill_attr_names = {
                3380: "manufacturingTimeBonus",
                3388: "advancedIndustrySkillIndustryJobTimeBonus",
                45746: "reactionTimeBonus",
            }
            _skill_pct = {}
            for _sid, _aname in _skill_attr_names.items():
                _row = src.execute(
                    "SELECT ta.valueFloat, ta.valueInt FROM dgmTypeAttributes ta "
                    "JOIN dgmAttributeTypes at ON at.attributeID=ta.attributeID "
                    "WHERE ta.typeID=? AND at.attributeName=?",
                    (_sid, _aname)).fetchone()
                if _row is not None:
                    _v = _row[0] if _row[0] is not None else _row[1]
                    if _v is not None:
                        _skill_pct[_sid] = float(_v)
            if _skill_pct:
                with _conn() as _c:
                    _c.execute(
                        "INSERT OR REPLACE INTO meta(k,v) VALUES('skill_time_bonus_pct', ?)",
                        (json.dumps(_skill_pct),))
        except Exception:
            pass
        src.close()
    finally:
        try:
            _os.remove(tmp_db)
        except Exception:
            pass

    def clean_int(rows, n):
        out = []
        for r in rows:
            try:
                out.append(tuple(int(r[i]) for i in range(n)))
            except (TypeError, ValueError):
                continue
        return out

    mat_rows = clean_int(mat, 4)
    prod_rows = clean_int(prod, 4)
    prob_rows = []
    for r in prob:
        try:
            prob_rows.append((int(r[0]), int(r[1]), int(r[2]), float(r[3])))
        except (TypeError, ValueError):
            continue
    act_rows = []
    for r in act:
        try:
            mr = int(r[3]) if _act_has_max_runs and len(r) > 3 and r[3] is not None else 0
            act_rows.append((int(r[0]), int(r[1]), int(r[2] or 0), mr))
        except (TypeError, ValueError):
            continue
    bp_lim_rows = []                    # emm1500: Runs je Kopie
    for r in bp_lim:
        try:
            if r[1] is not None and int(r[1]) > 0:
                bp_lim_rows.append((int(r[0]), int(r[1])))
        except (TypeError, ValueError):
            continue

    # meta-group per type (T1=1, T2=2, Storyline=3, Faction=4, Officer=5,
    # Deadspace=6, T3=14 …). 0 = unknown (NOT assumed Tech I, so LP/Faction items
    # missing from the meta source are not mistaken for buildable T1).
    meta_map = {}
    for r in meta_rows:
        try:
            meta_map[int(r[0])] = int(r[1])
        except (TypeError, ValueError):
            continue
    metalevel_map = {}
    for r in metalevel_rows:
        try:
            tid = int(r[0])
            val = r[1] if r[1] is not None else r[2]
            if val is not None:
                metalevel_map[tid] = int(val)
        except (TypeError, ValueError):
            continue
    vol_map = {}
    for r in vol_rows:
        try:
            vol_map[int(r[0])] = float(r[1] or 0)
        except (TypeError, ValueError):
            continue
    pkg_vol_map = {}
    for r in pkg_vol_rows:
        try:
            pkg_vol_map[int(r[0])] = float(r[1] or 0)
        except (TypeError, ValueError):
            continue
    item_cat_rows = []
    for r in types_rows:
        try:
            tid = int(r[0])
            gid = int(r[1]) if r[1] is not None else 0
            cid = int(r[2]) if r[2] is not None else 0
        except (TypeError, ValueError):
            continue
        meta = 0
        if have_meta_col and len(r) > 3 and r[3] is not None:
            try:
                meta = int(r[3])
            except (TypeError, ValueError):
                meta = 0
        if not meta:
            meta = meta_map.get(tid, 0)
        race_idx = 4 if have_meta_col else 3
        race_id = None
        if len(r) > race_idx and r[race_idx] is not None:
            try:
                race_id = int(r[race_idx])
            except (TypeError, ValueError):
                race_id = None
        item_cat_rows.append((tid, gid, cid, meta, metalevel_map.get(tid, 0),
                              vol_map.get(tid, 0.0), pkg_vol_map.get(tid), race_id))
    cat_name_rows = []
    for r in cat_rows:
        try:
            cat_name_rows.append((int(r[0]), str(r[1])))
        except (TypeError, ValueError):
            continue
    grp_name_rows = []
    for r in grp_rows:
        try:
            grp_name_rows.append((int(r[0]), str(r[1])))
        except (TypeError, ValueError):
            continue

    # 4) write into our own small recipe DB
    rig_attr = {}   # type_id -> {2593:zeit, 2594:material, 2595:kosten}
    for r in rig_attr_rows:
        try:
            tid = int(r[0]); aid = int(r[1])
            val = r[2] if r[2] is not None else r[3]
            rig_attr.setdefault(tid, {})[aid] = float(val or 0)
        except (TypeError, ValueError):
            continue
    rig_records = []
    rig_effs = {}   # type_id -> "eff1,eff2,..."
    for r in rig_eff_rows:
        try:
            tid = int(r[0])
        except (TypeError, ValueError):
            continue
        rig_effs.setdefault(tid, []).append(str(r[1] or ""))
    for r in rig_rows:
        try:
            tid = int(r[0])
        except (TypeError, ValueError):
            continue
        name = r[1] or ""
        # Struktur-Rigs heißen "... M-Set/L-Set/XL-Set ..." – Service-Module (z. B.
        # „Manufacturing Plant“, „Research Lab“) NICHT. So kommen auch Research-/
        # Kopier-/Invention-Accelerators rein, deren Zeit-Bonus auf anderen
        # Attributen als 2593/2594/2595 liegt (die stünden sonst auf 0 → wären raus).
        if "-Set" not in name:
            continue
        # NUR ECHTE BLAUPAUSEN AUSSORTIEREN (Nutzer-Fund, Sitzung 20).
        # Hier stand `if "blueprint" in name.lower()` - das warf auch RIGS
        # raus, die das Wort im Namen tragen: "Standup M-Set Blueprint Copy
        # Accelerator I" ist ein Rig, keine Blaupause. Der Nutzer konnte es
        # in "Struktur bearbeiten" nicht auswaehlen, obwohl es in seiner
        # Struktur steckt.
        # EVE benennt Blaupausen IMMER "<Item> Blueprint" - also auf das
        # ENDE pruefen, nicht auf ein Vorkommen irgendwo im Namen.
        if name.strip().lower().endswith(" blueprint"):
            continue                        # die Blaupause des Rigs, nicht das
                                            # Rig selbst - schon HIER raus (nicht
                                            # erst beim Anzeigen), damit
                                            # load_rigs() sauber ist.
        a = rig_attr.get(tid, {})
        t = next((a[i] for i in time_attr_ids if i in a), 0.0)
        m = next((a[i] for i in mat_attr_ids if i in a), 0.0)
        co = next((a[i] for i in cost_attr_ids if i in a), 0.0)
        effs = ",".join(rig_effs.get(tid, []))
        rig_records.append((tid, name, r[2] or "", t, m, co, effs))

    dec_attr = {}   # type_id -> {1112:prob, 1113:me, 1114:te, 1124:runs}
    for r in dec_attr_rows:
        try:
            tid = int(r[0]); aid = int(r[1])
            val = r[2] if r[2] is not None else r[3]
            dec_attr.setdefault(tid, {})[aid] = float(val or 0)
        except (TypeError, ValueError):
            continue
    dec_records = []
    for r in dec_rows:
        try:
            tid = int(r[0])
        except (TypeError, ValueError):
            continue
        a = dec_attr.get(tid, {})
        dec_records.append((tid, r[1], a.get(1112, 1.0), a.get(1113, 0.0),
                            a.get(1114, 0.0), a.get(1124, 0.0)))
    try:
        _write_decryptor_diagnostic(dec_records)
    except Exception:
        pass

    # Pro Blueprint (nur Fertigung, activityID=1) die benötigten Science-Skills, die
    # −1 %/Level Fertigungszeit geben. Nur diese wenigen zählen für die Job-Zeit.
    bp_science_records = []
    for r in bp_skill_rows:
        try:
            bp_id = int(r[0]); act_id = int(r[1]); sk_id = int(r[2])
        except (TypeError, ValueError):
            continue
        if act_id != 1:               # nur Manufacturing
            continue
        if sk_id in science_skill_ids:
            bp_science_records.append((bp_id, sk_id))
    bp_invention_records = list(invention_skill_rows)
    repro_records = clean_int(repro_rows, 3)
    portion_records = []
    for r in portion_rows:
        try:
            portion_records.append((int(r[0]), int(r[1] or 1)))
        except (TypeError, ValueError):
            continue
    repro_skill_records = []
    for r in repro_skill_rows:
        try:
            repro_skill_records.append((str(r[1]), int(r[0])))
        except (TypeError, ValueError):
            continue
    erz_skill_records = []
    for r in erz_skill_rows:
        try:
            _v = r[1] if r[1] is not None else r[2]
            erz_skill_records.append((int(r[0]), int(_v)))
        except (TypeError, ValueError):
            continue
    repro_imp_records = []
    for r in repro_imp_rows:
        try:
            _v = r[3] if r[3] is not None else r[4]
            repro_imp_records.append((int(r[0]), str(r[1]), str(r[2]), float(_v)))
        except (TypeError, ValueError):
            continue
    repro_struct_records = []
    for r in repro_struct_rows:
        try:
            _v = r[2] if r[2] is not None else r[3]
            repro_struct_records.append((int(r[0]), str(r[1]), float(_v)))
        except (TypeError, ValueError):
            continue
    repro_rig_records = []
    for r in repro_rig_rows:
        try:
            # Fehlt ein Sicherheits-Faktor (Service-Modul hat keinen), gilt 1.0.
            repro_rig_records.append((int(r[0]), str(r[1]), float(r[2]),
                                      float(r[3] if r[3] is not None else 1.0),
                                      float(r[4] if r[4] is not None else 1.0),
                                      float(r[5] if r[5] is not None else 1.0)))
        except (TypeError, ValueError):
            continue

    with _conn() as c:
        c.execute("DELETE FROM materials")
        c.execute("DELETE FROM products")
        c.execute("DELETE FROM probabilities")
        c.execute("DELETE FROM activities")
        c.executemany(
            "INSERT INTO materials(blueprint_id,activity_id,material_id,quantity) "
            "VALUES (?,?,?,?)", mat_rows)
        c.executemany(
            "INSERT INTO products(blueprint_id,activity_id,product_id,quantity) "
            "VALUES (?,?,?,?)", prod_rows)
        c.executemany(
            "INSERT INTO probabilities(blueprint_id,activity_id,product_id,probability) "
            "VALUES (?,?,?,?)", prob_rows)
        c.executemany(
            "INSERT INTO activities(blueprint_id,activity_id,time,max_runs) "
            "VALUES (?,?,?,?)",
            act_rows)
        # (emm1500) hier angelegt, nicht in init_db: eine Datenbank von vor
        # diesem Stand bekommt die Tabelle beim naechsten "Load recipes".
        c.execute("CREATE TABLE IF NOT EXISTS bp_limit ("
                  "blueprint_id INTEGER PRIMARY KEY, max_runs INTEGER)")
        c.execute("DELETE FROM bp_limit")
        c.executemany(
            "INSERT OR REPLACE INTO bp_limit(blueprint_id,max_runs) "
            "VALUES (?,?)", bp_lim_rows)
        if item_cat_rows:
            c.execute("DELETE FROM item_cat")
            c.executemany(
                "INSERT OR REPLACE INTO item_cat"
                "(type_id,group_id,category_id,meta_group_id,meta_level,volume,"
                "packaged_volume,race_id) VALUES (?,?,?,?,?,?,?,?)", item_cat_rows)
        if cat_name_rows:
            c.execute("DELETE FROM cat_name")
            c.executemany("INSERT OR REPLACE INTO cat_name(category_id,name) VALUES (?,?)",
                          cat_name_rows)
        if grp_name_rows:
            c.execute("DELETE FROM group_name")
            c.executemany("INSERT OR REPLACE INTO group_name(group_id,name) VALUES (?,?)",
                          grp_name_rows)
        if rig_records:
            c.execute("DELETE FROM rigs")
            c.executemany(
                "INSERT OR REPLACE INTO rigs"
                "(type_id,name,group_name,time_bonus,material_bonus,cost_bonus,effects) "
                "VALUES (?,?,?,?,?,?,?)", rig_records)
        if dec_records:
            c.execute("DELETE FROM decryptors")
            c.executemany(
                "INSERT OR REPLACE INTO decryptors"
                "(type_id,name,prob_mult,me_mod,te_mod,run_mod) VALUES (?,?,?,?,?,?)",
                dec_records)
        c.execute("DELETE FROM bp_science_skills")
        if bp_science_records:
            c.executemany(
                "INSERT INTO bp_science_skills(blueprint_id,skill_id) VALUES (?,?)",
                bp_science_records)
        c.execute("DELETE FROM bp_job_skills")
        if bp_job_skill_rows:
            c.executemany(
                "INSERT INTO bp_job_skills(blueprint_id,activity_id,skill_id,level) "
                "VALUES (?,?,?,?)", bp_job_skill_rows)
        c.execute("DELETE FROM bp_invention_skills")
        if bp_invention_records:
            c.executemany(
                "INSERT INTO bp_invention_skills(blueprint_id,skill_id,is_encryption) "
                "VALUES (?,?,?)", bp_invention_records)
        # NUR ERSETZEN, WENN ETWAS ANKAM: eine SDE-Fassung ohne die Tabelle
        # darf einen frueheren, vollen Stand nicht durch Leere ersetzen.
        if repro_records:
            c.execute("DELETE FROM reprocess")
            c.executemany(
                "INSERT INTO reprocess(type_id,material_id,quantity) VALUES (?,?,?)",
                repro_records)
        if portion_records:
            c.execute("DELETE FROM reprocess_portion")
            c.executemany(
                "INSERT OR REPLACE INTO reprocess_portion(type_id,portion_size) "
                "VALUES (?,?)", portion_records)
        if repro_skill_records:
            c.execute("DELETE FROM reprocess_skill_ids")
            c.executemany(
                "INSERT OR REPLACE INTO reprocess_skill_ids(name,type_id) VALUES (?,?)",
                repro_skill_records)
        if erz_skill_records:
            c.execute("DELETE FROM reprocess_erz_skill")
            c.executemany(
                "INSERT OR REPLACE INTO reprocess_erz_skill(type_id,skill_id) VALUES (?,?)",
                erz_skill_records)
        if repro_imp_records:
            c.execute("DELETE FROM reprocess_implant")
            c.executemany(
                "INSERT OR REPLACE INTO reprocess_implant(type_id,name,attr,value) "
                "VALUES (?,?,?,?)", repro_imp_records)
        if repro_struct_records:
            c.execute("DELETE FROM reprocess_struktur")
            c.executemany(
                "INSERT OR REPLACE INTO reprocess_struktur(type_id,name,bonus_pct) "
                "VALUES (?,?,?)", repro_struct_records)
        if repro_rig_records:
            c.execute("DELETE FROM reprocess_rig")
            c.executemany(
                "INSERT OR REPLACE INTO reprocess_rig(type_id,name,mult,hi,low,null_sec) "
                "VALUES (?,?,?,?,?,?)", repro_rig_records)
        c.execute("INSERT OR REPLACE INTO meta(k,v) VALUES('updated', ?)",
                  (str(time.time()),))
    # ERST NACH DEM SCHREIBEN: gemerkte Kategorien/Rezepte verwerfen (der
    # Datei-Schluessel allein sieht die neue SDE im WAL-Modus nicht sicher).
    _sde_caches_verwerfen()
    _meta_counts = {}
    for _row in item_cat_rows:
        _meta_counts[_row[3]] = _meta_counts.get(_row[3], 0) + 1
    return {"materials": len(mat_rows), "products": len(prod_rows),
            "probabilities": len(prob_rows), "items": len(item_cat_rows),
            "activities": len(act_rows), "rigs": len(rig_records),
            "bp_science": len(bp_science_records),
            "bp_invention_skills": len(bp_invention_records),
            "reprocess": len(repro_records),
            "reprocess_skills": len(repro_skill_records),
            "reprocess_erz_skill": len(erz_skill_records),
            "reprocess_implants": len(repro_imp_records),
            "reprocess_struktur": len(repro_struct_records),
            "reprocess_rigs": len(repro_rig_records),
            "have_meta_col": have_meta_col,
            # Diagnose: wie viele Items je Tech-Stufe geladen wurden (1=T1,
            # 2=T2, 14=T3, 0=unbekannt/nicht zugeordnet) - macht sofort
            # sichtbar, ob z.B. gar keine T2-Items in der Quelle ankamen,
            # statt das erst über leere Scanner-Ergebnisse zu vermuten.
            "meta_counts": _meta_counts}


# ---- in-memory recipe index (built once per scan) --------------------------
_RECIPES_CACHE = {"sig": None, "obj": None}
_RECIPES_SPERRE = __import__("threading").Lock()


def recipes_cached():
    """Gemeinsame, wiederverwendete `Recipes`-Instanz.

    NUTZER-WUNSCH (Sitzung 20): "koennen wir das Laden der Bauplaene beim
    Oeffnen beschleunigen?" GEMESSEN, woran es liegt:
        Recipes laden        310 ms
        item_category_map     34 ms
        build_tree             1 ms
        production_plan        1 ms
    Die Rechnung ist also nicht das Problem - das Einlesen der Rezepte ist es.
    Es passierte bei JEDEM Oeffnen neu, obwohl sich die Daten nur aendern,
    wenn die SDE neu geladen wird.

    DER SCHLUESSEL IST DIE DATEI SELBST (Groesse + Aenderungszeit der
    industry.db). Wird die SDE neu eingelesen, aendert sich beides, und die
    Kopie wird verworfen - ohne dass irgendwer daran denken muss. Ein Zaehler,
    den man von Hand hochsetzt, waere genau die Falle, die hier schon oft
    zugeschnappt ist.

    DIE INSTANZ WIRD NUR GELESEN: im ganzen Programm setzt niemand ein Feld
    auf einer Recipes-Instanz (gemessen). Waere das anders, teilten sich zwei
    Bauplaene stillschweigend einen Zustand.
    """
    import os as _os
    try:
        _st = _os.stat(_db_path())
        sig = (_st.st_size, int(_st.st_mtime_ns))
    except Exception:
        return Recipes()                 # kein Schluessel -> lieber frisch
    if _RECIPES_CACHE["sig"] == sig and _RECIPES_CACHE["obj"] is not None:
        return _RECIPES_CACHE["obj"]
    # EINER LAEDT, DIE ANDEREN WARTEN (emm1470): nach dem Start luden mehrere
    # Hintergrund-Rechnungen dieselben Rezepte gleichzeitig.
    with _RECIPES_SPERRE:
        if (_RECIPES_CACHE["sig"] == sig
                and _RECIPES_CACHE["obj"] is not None):
            return _RECIPES_CACHE["obj"]
        stand = _SDE_STAND[0]
        obj = Recipes()
        if stand == _SDE_STAND[0]:       # waehrenddessen keine neue SDE
            _RECIPES_CACHE["sig"] = sig
            _RECIPES_CACHE["obj"] = obj
        return obj


def _ganze_tabelle(c, spalten, tabelle):
    """Alle Zeilen einer Tabelle aus GANZEN ZAHLEN in einem Stueck
    (emm1470): sqlite gibt nach jeder Zeile den Faden frei - bei 37'000
    Zeilen neben einem rechnenden Faden dauerte das Sekunden statt 0,1 s.
    Als EIN JSON-Wert ist es eine einzige Zeile. Reihenfolge wie beim
    gewoehnlichen Lesen; steht irgendwo etwas anderes als eine ganze Zahl
    (oder nichts), wird gewoehnlich gelesen."""
    import json as _js
    namen = ",".join(spalten)
    try:
        roh = c.execute(
            "SELECT json_group_array(json_array(%s)) FROM (SELECT %s FROM %s)"
            % (namen, namen, tabelle)).fetchone()[0]
        zeilen = _js.loads(roh)
        if all(type(x) is int or x is None for z in zeilen for x in z):
            return zeilen
    except (sqlite3.Error, ValueError, TypeError):
        pass
    return [tuple(r) for r in c.execute(
        "SELECT %s FROM %s" % (namen, tabelle))]


class Recipes:
    def __init__(self):
        self.product_to_bp = {}   # product_id -> (blueprint_id, activity_id, qty)
        self.bp_materials = {}     # (blueprint_id, activity_id) -> [(mat_id, qty)]
        self.reaction_products = set()
        self.invention_for_bpc = {}  # t2_bpc_id -> (t1_bp, runs, prob, [(dc,qty)])
        self.invention_quellen = {}  # bpc_id -> [(quelle, runs, prob, mats)],
                                     # ergiebigste (runs*prob) zuerst (emm826)
        self.relic_quellen = set()   # Invention-Quellen, die KEIN Blueprint
                                     # sind (Ancient Relics, Kategorie 34) -
                                     # sie werden je Versuch VERBRAUCHT und
                                     # muessen gekauft werden (emm826)
        self.invention_copy_mats = {}  # t2_bpc_id -> [(mat,qty)] fuers KOPIEREN (je Versuch)
        self.activity_time = {}      # (blueprint_id, activity_id) -> base time (s)
        self.bp_kopie_limit = {}     # blueprint_id -> max Runs EINER KOPIE
                                     # (emm1500; leer = unbekannt, bis
                                     # "Load recipes" einmal gelaufen ist)
        self.activity_max_runs = {}  # (blueprint_id, activity_id) -> max Runs/Job
                                      # (0/fehlt = kein Limit laut SDE)
        with _conn() as c:
            # SDE-Altlasten-Filter (Nutzer-Fund: Eis + gepresste Erze
            # erschienen als "baubar" unter Baupreis): die SDE enthält noch
            # UNVERÖFFENTLICHTE Legacy-Blueprints (z.B. die 2016 entfernten
            # "Compression Blueprints" für Erz/Eis). item_cat wird beim
            # SDE-Import aus invTypes WHERE published=1 befüllt - Blueprints,
            # die dort fehlen, sind ingame nicht erhältlich und ihre Produkte
            # damit für Spieler NICHT baubar. Schutzgitter: nur filtern, wenn
            # item_cat plausibel gefüllt ist (alte/leere lokale DBs sonst
            # nicht kastrieren).
            published = set()
            try:
                published = {z[0] for z in
                             _ganze_tabelle(c, ("type_id",), "item_cat")}
            except Exception:
                published = set()
            use_pub = len(published) > 1000
            # Ancient Relics (Kategorie 34) als Quell-Erkennung fuer T3:
            # sie sind published (stehen in item_cat), aber keine Blueprints.
            relics = set()
            try:
                relics = {row["type_id"] for row in c.execute(
                    "SELECT type_id FROM item_cat WHERE category_id=34")}
            except Exception:
                relics = set()
            inv_products = {}   # bpc -> [(quelle_bp, runs)] - LISTE (emm826)
            for r in c.execute("SELECT * FROM products"):
                if use_pub and r["blueprint_id"] not in published:
                    continue     # unveröffentlichter Legacy-Blueprint
                pid = r["product_id"]
                act = r["activity_id"]
                if act in ACTIVITIES:
                    cur = self.product_to_bp.get(pid)
                    if cur is None or act == MANUFACTURING:
                        self.product_to_bp[pid] = (r["blueprint_id"], act, r["quantity"] or 1)
                    if act == REACTION:
                        self.reaction_products.add(pid)
                elif act == INVENTION:
                    # ALLE Quellen sammeln (emm826): T2-BPCs haben genau eine
                    # (den T1-Blueprint), T3-BPCs DREI (die Relic-Qualitaeten
                    # Intact/Malfunctioning/Wrecked). Vorher ueberschrieb ein
                    # Dict-Eintrag die vorigen und behielt willkuerlich die
                    # zuletzt gelesene Quelle - GEMESSEN die schlechteste
                    # (Wrecked, 3 Runs/14 % statt Intact 20 Runs/26 %).
                    inv_products.setdefault(pid, []).append(
                        (r["blueprint_id"], r["quantity"] or 1))
            probs = {}
            for r in c.execute("SELECT * FROM probabilities WHERE activity_id=?", (INVENTION,)):
                # Je (Quelle, Produkt) - nur je Produkt ueberschrieb bei drei
                # Relic-Quellen und liess alle mit derselben Chance rechnen.
                probs[(r["blueprint_id"], r["product_id"])] = r["probability"]
            for _bp, _akt, _mat, _menge in _ganze_tabelle(
                    c, ("blueprint_id", "activity_id", "material_id",
                        "quantity"), "materials"):
                self.bp_materials.setdefault((_bp, _akt), []).append(
                    (_mat, _menge))
            try:
                try:
                    _zeiten = _ganze_tabelle(
                        c, ("blueprint_id", "activity_id", "time",
                            "max_runs"), "activities")
                except sqlite3.Error:        # alte Datenbank ohne max_runs
                    _zeiten = [tuple(_z) + (None,) for _z in _ganze_tabelle(
                        c, ("blueprint_id", "activity_id", "time"),
                        "activities")]
                for _bp, _akt, _sek, _mr in _zeiten:
                    self.activity_time[(_bp, _akt)] = _sek
                    self.activity_max_runs[(_bp, _akt)] = _mr or 0
            except Exception:
                pass
            try:                        # emm1500
                for _bp, _mr in _ganze_tabelle(
                        c, ("blueprint_id", "max_runs"), "bp_limit"):
                    if _mr:
                        self.bp_kopie_limit[int(_bp)] = int(_mr)
            except Exception:           # alte Datenbank ohne die Tabelle
                pass
            # assemble invention info keyed by the produced BPC. Je BPC ALLE
            # Quellen (emm826): invention_for_bpc behaelt sein 4-Tupel-Format
            # (35 Leser im Projekt) und zeigt auf die ERGIEBIGSTE Quelle
            # (runs*prob - bei T3 Intact, 20 Runs/26 %); die Wahl einer
            # anderen Relic-Qualitaet laeuft ueber invention_quellen +
            # invention_quelle_fuer_bp() (EINE Stelle, wie decryptor_fuer_bp).
            for t2_bpc, _qliste in inv_products.items():
                eintraege = []
                for t1_bp, runs in _qliste:
                    datacores = self.bp_materials.get((t1_bp, INVENTION), [])
                    prob = probs.get((t1_bp, t2_bpc), 0.0)
                    if not (prob > 0 and datacores):
                        continue
                    # KOPIER-MATERIAL GEHOERT DAZU (Nutzer 29.09.2026: "hast du
                    # gewusst, dass Mobile Warp Disruptors noch zusaetzlich
                    # Materialien brauchen, um Blueprint Copys zu machen? ...
                    # haben wir im Bauplan nicht eingerechnet"). GEMESSEN in
                    # der SDE: 938 Blaupausen haben Material fuer Aktivitaet 5
                    # (Kopieren), die Bubble-Vorlagen 15/10/5 Stueck Typ 3812
                    # je Kopie-Run. Ein Invention-Versuch braucht einen
                    # Kopie-Run (so rechnet schon die Jobgebuehr, `_inv_cost`),
                    # also ist das Kopier-Material Material JE VERSUCH - wie
                    # die Datacores. Hier angehaengt, damit JEDE Stelle, die
                    # Datacores kennt (Kosten, Einkaufsliste, Invention-Reiter,
                    # Decryptor-Wahl), es ohne zweite Rechnung mitnimmt.
                    # (Relics haben keine Kopier-Aktivitaet -> _cp bleibt leer.)
                    _cp = list(self.bp_materials.get((t1_bp, COPYING), []) or [])
                    eintraege.append((t1_bp, runs, prob,
                                      list(datacores) + _cp, _cp))
                    if t1_bp in relics:
                        self.relic_quellen.add(t1_bp)
                if not eintraege:
                    continue
                eintraege.sort(key=lambda e: e[1] * e[2], reverse=True)
                self.invention_quellen[t2_bpc] = [e[:4] for e in eintraege]
                self.invention_for_bpc[t2_bpc] = eintraege[0][:4]
                if eintraege[0][4]:
                    self.invention_copy_mats[t2_bpc] = eintraege[0][4]

    def is_manufactured(self, type_id) -> bool:
        """True only for real MANUFACTURING end-products. Excludes reaction-only
        outputs (moon goo like Tungsten Carbide), ores/compressed ore, minerals
        and NPC-drop items, which have no manufacturing blueprint.
        PLATZHALTER-REZEPTE zaehlen NICHT als baubar (Nutzer-Fund im
        T1-Scan: Praxis/Gnosis/Sunesis/Metamorphosis mit Milliarden-%-
        Margen). Die SoCT-Event-Blueprints stehen published=true in der SDE,
        ihre komplette Materialliste ist aber "1x Tritanium" (SDE-Referenz,
        z.B. Praxis Blueprint 47716) - ein Schiff fuer 4 ISK Baukosten.
        Kriterium: Gesamt-Materialmenge <= 1 ist kein echtes Rezept; kein
        reales Fertigungsprodukt entsteht aus einem einzigen Stueck
        Material. Folge ueberall gleich (EINE Regel): der Scanner bietet
        das Item nicht als Bau-Treffer an, der Bauplan sagt "kaufen"."""
        bp = self.product_to_bp.get(type_id)
        if not (bp and bp[1] == MANUFACTURING):
            return False
        mats = self.bp_materials.get((bp[0], MANUFACTURING)) or []
        if sum(q for _m, q in mats) <= 1:
            return False
        return True


def owned_bp_runs(blueprints, target_bp_ids=None):
    """ESI-Blaupausenliste -> ({bp_id: Summe verbleibender BPC-Runs}, {bp_ids mit BPO}).

    EINE Ableitung fuer BEIDE Nutzer - den Invention-Tab des Bauplan-Dialogs
    und den Bau-Scan. Vorher rechnete das nur der Dialog, direkt in
    _load_all_invention_bpc_from_esi(); der Scan kannte eigene BPCs deshalb
    gar nicht und stellte JEDEM T2-Item die vollen Invention-Kosten in
    Rechnung. Eine zweite Ableitung danebenzustellen waere genau die
    Zwei-Wahrheiten-Falle - also hier, einmal, ohne Qt und ohne Dialog-
    Zustand (damit auch ohne offenen Bauplan aufrufbar UND testbar).

    Regeln (unveraendert aus dem Dialog uebernommen):
    * Eine BPO deckt unbegrenzt viele Runs ab -> der bp_id landet in
      `bpo_ids` und NICHT in `runs` (eine Zahl waere dort gelogen).
    * BPCs stapeln: quantity x runs, ueber alle Charaktere summiert.
    * Eintraege ohne verbleibende Runs fallen raus (0 ist kein Besitz).
    `target_bp_ids=None` heisst "alles", sonst wird auf diese bp_ids gefiltert.
    """
    runs = {}
    bpo_ids = set()
    matches = {}
    for b in blueprints or []:
        bid = b.get("type_id")
        if bid is None:
            continue
        if target_bp_ids is not None and bid not in target_bp_ids:
            continue
        matches.setdefault(bid, []).append(b)
    for bid, rows in matches.items():
        if any(r.get("is_bpo") for r in rows):
            bpo_ids.add(bid)
            continue
        total = sum(int(r.get("quantity", 1) or 1) * int(r.get("runs", 0) or 0)
                    for r in rows)
        if total > 0:
            runs[bid] = total
    return runs, bpo_ids


# ---------------------------------------------------------------------------
# EIGENE T2-KOPIEN ZAEHLEN NUR MIT PASSENDER ME/TE (emm1557)
#
# NUTZER 23.12.2026 (zu "alte Kopien zaehlen mit"): "Das darf aber nicht fuer
# die T2 Copys so sein. Es sei denn ME/TE stimmt ueberein."
#
# GEMESSEN: `owned_bp_runs` zaehlt JEDE eigene Kopie der T2-Blaupause, egal
# mit welcher ME/TE. Der Plan rechnet das Material des T2-Items aber mit der
# ME der ERFUNDENEN Kopie (2 % + Decryptor, `invention_outcome`). Eine alte
# Kopie mit schlechterer ME braucht im Spiel MEHR Material, als gekauft
# wurde - der Job startet nicht (Regel 3). MEINE AUSLEGUNG, dem Nutzer so
# gesagt: gezaehlt wird, was MINDESTENS so gut ist wie die erfundene Kopie
# (ME und TE gleich oder besser) - eine bessere Kopie braucht weniger
# Material, damit fehlt nichts.
def owned_bpc_zeilen(blueprints, target_bp_ids=None):
    """{bp_id: [(Runs zusammen, ME, TE), ...]} der eigenen KOPIEN aus der
    ESI-Blaupausenliste - die Rohform hinter `owned_bp_runs`, mit ME/TE je
    Stapel. Blaupausen mit Original fehlen (unbegrenzt, s. dort), Stapel
    ohne Runs auch. Rein."""
    aus, bpo = {}, set()
    for b in blueprints or []:
        bid = b.get("type_id")
        if bid is None or (target_bp_ids is not None
                           and bid not in target_bp_ids):
            continue
        if b.get("is_bpo"):
            bpo.add(bid)
            continue
        try:
            r = int(b.get("quantity", 1) or 1) * int(b.get("runs", 0) or 0)
            me = int(b.get("material_efficiency", 0) or 0)
            te = int(b.get("time_efficiency", 0) or 0)
        except (TypeError, ValueError):
            continue
        if r > 0:
            aus.setdefault(bid, []).append((r, me, te))
    for bid in bpo:
        aus.pop(bid, None)
    return aus


def owned_runs_passend(zeilen, mindest):
    """({bp: Runs, die zaehlen}, {bp: Runs, die NICHT zaehlen}) aus
    `owned_bpc_zeilen`. `mindest` = {bp: (ME, TE)}: eine Kopie zaehlt nur,
    wenn ihre ME UND ihre TE mindestens so hoch sind; ohne Eintrag zaehlt
    alles (wie bisher). Rein."""
    gut, weg = {}, {}
    for bid, rows in (zeilen or {}).items():
        m = (mindest or {}).get(bid)
        for r, me, te in (rows or ()):
            if m is not None and (me < m[0] or te < m[1]):
                weg[bid] = weg.get(bid, 0) + r
            else:
                gut[bid] = gut.get(bid, 0) + r
    return gut, weg


def blaupausen_passend(blueprints, mindest):
    """Die Blaupausen-Liste OHNE die Kopien, deren ME oder TE unter dem
    Mindestwert ihrer Blaupause liegt (`mindest` {bp: (ME, TE)}) - fuer
    Stellen, die die Liste selbst auswerten (emm1563: die Liste "T2 copies
    needed" zaehlte weiter jede Kopie, waehrend die Karte daneben sagte,
    sie zaehle nicht). Originale und Blaupausen ohne Mindestwert bleiben.
    Rein."""
    aus = []
    for b in blueprints or []:
        m = (mindest or {}).get(b.get("type_id"))
        if m is not None and not b.get("is_bpo"):
            try:
                if (int(b.get("material_efficiency", 0) or 0) < m[0]
                        or int(b.get("time_efficiency", 0) or 0) < m[1]):
                    continue
            except (TypeError, ValueError):
                continue
        aus.append(b)
    return aus


def invention_mindest(bp_ids, opts):
    """{bp: (ME %, TE %)} der Kopie, die die Invention dieser Blaupause mit
    dem Decryptor des Plans liefert - `decryptor_fuer_bp` und
    `invention_outcome`, dieselben zwei Stellen wie die Material-Rechnung
    (`_invention_me_pct`). Rein."""
    aus = {}
    for bp in (bp_ids or ()):
        o = invention_outcome(1, 1.0, decryptor_fuer_bp(bp, opts or {}))
        aus[bp] = (int(o["me_pct"]), int(o["te_pct"]))
    return aus


def owned_bpc_kopien(blueprints, target_bp_ids=None):
    """{bp_id: Anzahl eigener KOPIEN mit verbleibenden Runs} - das
    Gegenstueck zu `owned_bp_runs` (emm1361). Dieselben Regeln, von dort
    genommen statt nachgebaut: eine Blaupause mit Original zaehlt nicht
    (unbegrenzt), Kopien ohne Runs auch nicht, Stapel zaehlen ihre
    Stueckzahl."""
    runs, _bpo = owned_bp_runs(blueprints, target_bp_ids)
    aus = {}
    for b in blueprints or []:
        bid = b.get("type_id")
        if bid not in runs or int(b.get("runs", 0) or 0) <= 0:
            continue
        aus[bid] = aus.get(bid, 0) + int(b.get("quantity", 1) or 1)
    return aus


def _job_cost(mats, activity, prod_qty, opts, parts_out=None, type_id=None,
              wo_out=None):
    """EIV-basierte Job-Kosten pro Run – oder None, wenn keine adjusted prices da sind.
      EIV = Σ(Basis-Menge × adjusted_price der Inputs)
      Job = EIV × Index × (1 − Rollenbonus) + EIV × (Facility-Tax + 4 % SCC)
    Ohne adjusted prices → None (dann greift die alte Pauschale).
    `parts_out` (optional, dict) ist ein AUSGABE-Kanal wie `mats_out` bei
    _inv_cost: die drei Bestandteile werden AUFADDIERT ("index" = EIV×Index
    nach Rollenbonus/Cost-Rig, "tax" = EIV×Facility-Tax, "scc" = EIV×SCC).
    Gegenprobe: die Summe der drei ist EXAKT der Rueckgabewert - dieselbe
    Rechnung, nur in Teilen gemeldet, keine zweite daneben."""
    adj = opts.get("adjusted_prices")
    if adj is None:
        return None
    eiv = 0.0
    for mat_id, qty in mats:
        eiv += qty * (adj.get(mat_id, 0) or 0)
    if activity == REACTION:
        idx = opts.get("system_index_reaction", 0.0) or 0.0
        cost_rig = opts.get("cost_rig_reaction", 0.0) or 0.0
    else:
        idx = opts.get("system_index_mfg", 0.0) or 0.0
        cost_rig = opts.get("cost_rig_mfg", 0.0) or 0.0
    # STEUER UND ROLLENBONUS JE AKTIVITAET: gebaut und reagiert wird in
    # VERSCHIEDENEN Strukturen (der Plan waehlt sie automatisch), und die
    # haben verschiedene Besitzer-Steuern und Strukturtypen. Vorher galt ein
    # Wert fuer beides - der aus der Standard-Struktur, auch wenn ganz
    # woanders gebaut wurde. Fallback auf die alten Schluessel, damit
    # Aufrufer ohne die neuen weiterhin funktionieren.
    if activity == REACTION:
        rbonus = opts.get("role_bonus_reaction", opts.get("role_bonus", 0.0)) or 0.0
        ftax = opts.get("facility_tax_reaction",
                        opts.get("facility_tax", 0.0)) or 0.0
    else:
        rbonus = opts.get("role_bonus", 0.0) or 0.0
        ftax = opts.get("facility_tax", 0.0) or 0.0
    scc = opts.get("scc_surcharge", 0.04)      # CCP-Policy-Wert, einstellbar
    # JE-ITEM-UEBERSCHREIBUNG (Sitzung 9, Simurgh): der Bau waehlt seit
    # Sitzung 8 pro STUFE eine Struktur, die Werte oben sind aber je
    # AKTIVITAET pauschal - beim Endprodukt kamen so Index, Cost-Rig,
    # Rollenbonus und Steuer der KOMPONENTEN-Struktur zum Zug. Steht fuer
    # dieses Produkt ein Eintrag in opts["jobcost_by_tid"], gilt DER.
    _ov = (opts.get("jobcost_by_tid") or {}).get(type_id) \
        if type_id is not None else None
    if _ov:
        idx = _ov.get("system_index", idx)
        cost_rig = _ov.get("cost_rig", cost_rig)
        rbonus = _ov.get("role_bonus", rbonus)
        ftax = _ov.get("facility_tax", ftax)
    # Cost-Rig der Struktur senkt den Index-Anteil (EIV × Index) der Job-Kosten.
    _p_index = eiv * idx * (1 - rbonus) * (1 - cost_rig / 100.0)
    _p_tax = eiv * ftax
    _p_scc = eiv * scc
    if parts_out is not None:
        parts_out["index"] = parts_out.get("index", 0.0) + _p_index
        parts_out["tax"] = parts_out.get("tax", 0.0) + _p_tax
        parts_out["scc"] = parts_out.get("scc", 0.0) + _p_scc
    if wo_out is not None:
        # WO UND ZU WELCHEM SATZ die Besitzer-Steuer DIESES Jobs anfaellt
        # (emm1233, Nutzer 03.12.2026: "wieviel Steuern ich bezahle fuer den
        # ganzen Job pro station"). Derselbe Betrag wie parts_out["tax"],
        # nur fuer EINEN Aufruf (ueberschrieben, nicht aufaddiert), dazu
        # Satz und Struktur-Name aus dem Eintrag, der ihn geliefert hat.
        wo_out["tax"] = _p_tax
        wo_out["rate"] = ftax
        wo_out["name"] = str((_ov or {}).get("struct_name") or "")
    return _p_index + _p_tax + _p_scc


def build_cost(type_id, price_fn, recipes: Recipes, opts: dict,
               memo=None, visiting=None, depth=0, parts_memo=None):
    """Per-unit build cost, or None if it can't be priced/built.
    price_fn(type_id) -> market unit price (or None).

    `parts_memo` (optional, {type_id: dict|None}) ist ein AUSGABE-Kanal: wird
    ein dict uebergeben, legt jeder berechnete Eintrag dort seine
    Aufschluesselung PRO STUECK ab - aus DERSELBEN Rechnung, die die Zahl
    liefert (keine zweite Ableitung daneben):
        mat_market   Material zum Marktpreis (inkl. selbst gebauter Stufen)
        mat_adjusted Material ueber den Adjusted-Price-Rueckfall bepreist
        job          Job-Kosten (EIV-Formel oder Pauschale)
        inv          verrechnete Invention-Kosten
    Die ersten vier ergeben zusammen exakt den Rueckgabewert. Dazu kommt
        inv_saved    Invention, die wegen EIGENER BPCs NICHT berechnet wurde
    - KEIN Summand, sondern der Ausweis einer Annahme (Arbeitsregel 6: nichts
    stillschweigend guenstiger rechnen, sondern es sichtbar machen).

    BEWUSSTE NÄHERUNG (kein Bug): ME wird hier KONTINUIERLICH gerechnet
    (qty x (1 - ME)), OHNE das Aufrunden auf ganze Stück - diese Pro-Stück-
    Funktion kennt keine Run-Zahl und wird vom Scanner für hunderte Items auf
    einmal genutzt. Deshalb weichen die Zahlen minimal vom Ingame-
    Industriefenster ab. production_plan() rundet exakt wie EVE - für den
    verbindlichen Bauplan gelten DESSEN Zahlen.

    "MINDESTENS 1 JE RUN" GILT AUCH HIER (emm1591): das ist keine Rundung,
    sondern eine Regel, die mit jeder Run-Zahl gleich viel ausmacht. Ohne sie
    kostete ein Teil mit Grundmenge 1 nur 0,85 Stueck - gemessen: Archon im
    Bau-Scan 1'475 Mio, im Bauplan 1'820 Mio (allein die Neurolink Protection
    Cell 85 Mio); Nanite Repair Paste 23'195 gegen 27'008 ISK. Ebenso fehlten
    die Kopier- und Invention-Gebuehren (`_science_gebuehr`)."""
    if memo is None:
        memo = {}
    if visiting is None:
        visiting = set()

    def _no_parts(tid):
        """Kein Ergebnis -> auch keine Aufschluesselung. Der Eintrag wird
        trotzdem gesetzt, sonst gilt der Posten unten als 'Aufschluesselung
        fehlt noch' und wuerde bei jedem Aufruf neu gerechnet."""
        if parts_memo is not None:
            parts_memo[tid] = None

    # Ein memoisierter Wert wird nur dann wiederverwendet, wenn auch seine
    # Aufschluesselung schon vorliegt - sonst kaeme bei gemeinsam genutztem
    # memo (Scanner: ein memo fuer hunderte Items) eine leere parts-Zeile raus.
    if type_id in memo and (parts_memo is None or type_id in parts_memo):
        return memo[type_id]
    if type_id in visiting or depth > opts.get("max_depth", 12):
        return None

    bp = recipes.product_to_bp.get(type_id)
    if not bp:
        memo[type_id] = None
        _no_parts(type_id)
        return None
    bp_id, activity, prod_qty = bp
    mats = recipes.bp_materials.get((bp_id, activity))
    if not mats:
        memo[type_id] = None
        _no_parts(type_id)
        return None

    me_map = opts.get("me_map")
    if type_id == BUENDEL_ID:
        me = 0.0                     # Buendel: Stueckzahlen sind exakt, kein ME
    elif activity == MANUFACTURING:
        inv_me = _invention_me_pct(bp_id, recipes, opts)
        if inv_me is not None:
            rig_me = (opts.get("rig_me_map") or {}).get(type_id, 0) or 0
            me_pct = me_invented_pct(inv_me, rig_me,
                                     (opts.get("ec_me_map") or {}).get(type_id, 0) or 0)
        else:
            me_pct = (me_map.get(type_id) if me_map and type_id in me_map
                      else opts.get("me", 0))
        me = (me_pct or 0) / 100.0
    elif activity == REACTION:
        rmap = opts.get("me_map_reaction")
        me_pct = (rmap.get(type_id) if rmap and type_id in rmap
                  else (opts.get("me_reaction", 0) or 0))
        me = (me_pct or 0) / 100.0   # Reaktions-ME-Rig (nur passende Domäne)
    else:
        me = 0.0
    visiting.add(type_id)
    total = 0.0
    ok = True
    _adj = opts.get("adjusted_prices") or {}
    # Aufschluesselung JE RUN (wird unten zusammen mit run_cost durch prod_qty
    # geteilt), damit sie am Ende garantiert auf per_unit aufgeht.
    _p_market = 0.0
    _p_adj = 0.0
    _p_job = 0.0
    _p_inv = 0.0
    _p_inv_saved = 0.0

    def _buy(tid):
        """(Preis, aus_Rueckfall). Das zweite Feld ist der Grund, warum es
        diese Aufschluesselung gibt: ein Adjusted-Price ist ein ESI-Mittelwert,
        kein Angebot am Hub - Kosten, die daraus stammen, sind unsicherer."""
        p = price_fn(tid)
        if p is not None and p > 0:
            return p, False
        a = _adj.get(tid)                 # kein Marktpreis → Adjusted (wie im Plan)
        return (a, True) if (a and a > 0) else (None, False)
    for mat_id, qty in mats:
        qeff = qty * (1 - me)
        if qty >= 1:
            qeff = max(1.0, qeff)      # emm1591: nie unter 1 Stueck je Run
        rc = build_cost(mat_id, price_fn, recipes, opts, memo, visiting, depth + 1,
                        parts_memo)
        buy, from_adj = _buy(mat_id)
        is_reaction = mat_id in recipes.reaction_products
        _never = opts.get("never_build") or set()
        if rc is not None and mat_id not in _never and (
                (is_reaction and opts.get("build_reactions", True))
                or opts.get("force_build")
                or buy is None
                or rc < buy):
            unit = rc
            _built = True
        elif buy is not None:
            unit = buy
            _built = False
        elif rc is not None:
            unit = rc
            _built = True
        else:
            ok = False
            break
        if parts_memo is not None:
            _sub = parts_memo.get(mat_id) if _built else None
            if _sub:
                # Selbst gebaut: die Anteile der Unterstufe zaehlen in DERSELBEN
                # Kategorie weiter (Material bleibt Material, Job bleibt Job).
                _p_market += _sub["mat_market"] * qeff
                _p_adj += _sub["mat_adjusted"] * qeff
                _p_job += _sub["job"] * qeff
                _p_inv += _sub["inv"] * qeff
                _p_inv_saved += _sub["inv_saved"] * qeff
            elif _built:
                # gebaut, aber ohne Aufschluesselung (nur bei Rekursionsabbruch)
                _p_market += unit * qeff
            elif from_adj:
                _p_adj += unit * qeff
            else:
                _p_market += unit * qeff
        total += unit * qeff
    visiting.discard(type_id)

    if not ok:
        memo[type_id] = None
        _no_parts(type_id)
        return None
    jc = (0.0 if type_id == BUENDEL_ID
          else _job_cost(mats, activity, prod_qty, opts, type_id=type_id))
    if jc is not None:
        run_cost = total + jc
        _p_job += jc
    else:
        run_cost = total * (1 + opts.get("job_pct", 0) / 100.0)
        _p_job += total * (opts.get("job_pct", 0) / 100.0)
    per_unit = run_cost / prod_qty if prod_qty else run_cost
    _div = prod_qty if prod_qty else 1
    _p_market /= _div
    _p_adj /= _div
    _p_job /= _div
    _p_inv /= _div
    _p_inv_saved /= _div

    # T2: add invention cost (datacores / success chance) spread over output.
    # HINWEIS: eigene, einfachere Formel als _inv_cost (dort: ≥75%-Sicherheits-
    # Versuche für eine konkrete Bauplan-Menge). Hier, in der PRO-STÜCK-
    # Funktion (kennt keine Ziel-Menge, wird u.a. vom Scanner "Bauplan Suchen"
    # für hunderte Items auf einmal genutzt), bleibt bewusst der reine
    # Erwartungswert (dc_cost/prob) - aber jetzt mit denselben Korrekturen wie
    # _inv_cost: per-Item-Decryptor, Skill-Modifier, "Eigene BPC"-Override.
    # Vorher fehlten alle drei hier, obwohl sie in _inv_cost längst gefixt waren.
    # "Eigene BPC"-Override (BPO im Hangar / wird gekauft statt erfunden) hebt
    # den Posten auf - die Rechnung laeuft trotzdem durch, damit der entfallene
    # Betrag unten als `inv_saved` ausgewiesen werden kann statt spurlos zu
    # verschwinden. Am Rueckgabewert aendert das nichts.
    _inv_override = bp_id in (opts.get("inv_manual_override") or {})
    if activity == MANUFACTURING and opts.get("invention", True):
        # EINE Stelle fuer die Quellen-Wahl (emm826): bei T3 entscheidet die
        # Relic-Qualitaet ueber Runs/Chance - und das Relic selbst kostet.
        inv = invention_quelle_fuer_bp(bp_id, recipes, opts)
        if inv:
            t1_bp, runs, prob, datacores = inv
            dc_cost = 0.0
            for dc_id, dc_qty in datacores:
                p = price_fn(dc_id)
                if p:
                    dc_cost += p * dc_qty
            if t1_bp in (getattr(recipes, "relic_quellen", None) or set()):
                dc_cost += (price_fn(t1_bp) or 0)   # ein Relic je Versuch
            # EINE Stelle fuer die Decryptor-Wahl (emm455).
            _dv = decryptor_fuer_bp(bp_id, opts)
            prob *= _dv[0]
            runs += _dv[1]
            dcy = _dv[4]
            prob = min(1.0, prob * (opts.get("inv_skill_modifier") or {}).get(bp_id, 1.0))
            if dcy:
                dc_cost += (price_fn(dcy) or 0)
            if prob > 0:
                # (emm1591) die Gebuehren EINES Versuchs (Kopieren +
                # Invention) - dieselbe Rechnung wie `_inv_cost`.
                dc_cost += _science_gebuehr(
                    bp_id, t1_bp, 1, recipes, opts, _adj,
                    relic=t1_bp in (getattr(recipes, "relic_quellen", None)
                                    or set()))
                cost_per_success = dc_cost / prob
                items_per_success = max(1, runs * prod_qty)
                _add = cost_per_success / items_per_success
                # EIGENE BPCs (opts["inv_owned_runs"], dieselbe Quelle wie
                # _inv_cost im Bauplan): wer die Kopien schon im Hangar hat,
                # zahlt fuer sie keine Invention mehr. Der Scanner rechnete
                # bisher fuer JEDES T2-Item die vollen Kosten und hielt
                # deshalb Dinge fuer unrentabel, die es nicht sind.
                # BEWUSST ALLES-ODER-NICHTS: diese Funktion rechnet PRO STUECK
                # und kennt keine Losgroesse. Ein anteiliger Abzug braeuchte
                # eine Referenzmenge, die es hier nicht gibt - und weil der
                # Scanner EIN memo ueber hunderte Items teilt, wuerde ein
                # mengenabhaengiger Wert den Cache vergiften. Der nicht
                # berechnete Betrag wird als "inv_saved" gemeldet, damit die
                # Zeile die Annahme ausweisen kann statt sie zu verstecken.
                if _inv_override or int(
                        (opts.get("inv_owned_runs") or {}).get(bp_id, 0) or 0) > 0:
                    _p_inv_saved += _add
                else:
                    per_unit += _add
                    _p_inv += _add

    # WEG A: RUECKLAEUFER-GUTSCHRIFT (Nutzer-Befund 19.09.2026, Ishtar x10:
    # Thulium Hafnite wurde GEKAUFT, obwohl die Unrefined-Wahl es fuer
    # 9'730 statt 18'560 je Stueck bauen wollte). Die Rezept-Kopie
    # (reprocess.rezepte_mit_unrefined) fuehrt X ueber die Unrefined-Formel,
    # deren Kosten je Run OHNE die zurueckkommenden 91 Hafnium 28'601 je
    # Stueck sind - production_plan sah nur diese Zahl und kaufte. Die Wahl
    # hatte die Gutschrift schon eingerechnet; hier zaehlt sie genauso,
    # damit build_cost, Rezeptbaum und Plan EINE Entscheidung treffen.
    _uw = (getattr(recipes, "unrefined", None) or {}).get(type_id)
    if _uw and prod_qty:
        _kr = float(_uw.get("kredit_je_run") or 0.0) / prod_qty
        if _kr > 0:
            per_unit = max(0.0, per_unit - _kr)
            _p_market = max(0.0, _p_market - _kr)
    memo[type_id] = per_unit
    if parts_memo is not None:
        parts_memo[type_id] = {"mat_market": _p_market, "mat_adjusted": _p_adj,
                               "job": _p_job, "inv": _p_inv,
                               "inv_saved": _p_inv_saved}
    return per_unit


def build_time_per_unit(type_id, price_fn, recipes: Recipes, opts: dict,
                        time_memo=None, cost_memo=None, visiting=None, depth=0):
    """Gesamt-Bauzeit (Sekunden) für EIN fertiges Stück von type_id, inklusive
    der Zeit für selbst gebaute Zwischenprodukte. „Selbst gebaut vs. gekauft“
    wird wie bei build_cost entschieden (billigere Option) -- gekaufte Materialien
    kosten keine Bauzeit. Ergebnis ist pro Stück (Run-Zeit / Output-Menge).

    Für den Scanner gedacht: mit gemeinsamem time_memo/cost_memo über viele Items
    aufrufen, dann ist es günstig. Gibt 0.0 zurück, wenn keine Zeitdaten da sind.

    te_factor/te_factor_reaction aus opts skalieren die Basiszeit (Rig/Skill-Boni)."""
    if time_memo is None:
        time_memo = {}
    if cost_memo is None:
        cost_memo = {}
    if visiting is None:
        visiting = set()
    if type_id in time_memo:
        return time_memo[type_id]
    if type_id in visiting or depth > opts.get("max_depth", 12):
        return 0.0
    bp = recipes.product_to_bp.get(type_id)
    if not bp:
        time_memo[type_id] = 0.0
        return 0.0
    bp_id, activity, out_qty = bp
    out_qty = out_qty or 1
    mats = recipes.bp_materials.get((bp_id, activity))
    if not mats:
        time_memo[type_id] = 0.0
        return 0.0
    te_fallback = opts.get("te_factor", 1.0)
    te = (opts.get("te_factor_reaction", te_fallback) if activity == REACTION
          else opts.get("te_factor_mfg", te_fallback))
    # JE-ITEM-TE (Sitzung 9, Simurgh): die Struktur wird pro STUFE gewaehlt,
    # der Pauschalwert oben stammt aber aus der Komponenten-Struktur. Steht
    # fuer dieses Item ein eigener Faktor in opts["te_by_tid"], gilt der.
    te = (opts.get("te_by_tid") or {}).get(type_id, te)
    base_t = (recipes.activity_time.get((bp_id, activity), 0) or 0) * te
    own_per_unit = base_t / out_qty if out_qty else base_t

    visiting.add(type_id)
    sub = 0.0
    _never = opts.get("never_build") or set()
    for m, base_qty in mats:
        # Nur selbst gebaute Sub-Materialien kosten zusätzlich Bauzeit. Die
        # Bau-vs-Kauf-Entscheidung ist EXAKT dieselbe Regel wie in build_cost
        # (vorher wurden never_build und force_build hier ignoriert: Items auf
        # der Blacklist zählten mit Bauzeit, obwohl sie laut Plan GEKAUFT
        # werden - Zeit überschätzt; und mit "Alles selbst bauen" fehlten
        # teurere erzwungene Eigenbauten - Zeit unterschätzt).
        b_cost = build_cost(m, price_fn, recipes, dict(opts, force_build=False), cost_memo)
        p = price_fn(m)
        is_reaction = m in recipes.reaction_products
        build_it = (b_cost is not None and m not in _never and (
            (is_reaction and opts.get("build_reactions", True))
            or opts.get("force_build")
            or p is None
            or b_cost < p))
        if build_it:
            per = base_qty / out_qty     # Sub-Menge je 1 Endprodukt-Stück
            sub += build_time_per_unit(m, price_fn, recipes, opts,
                                       time_memo, cost_memo, visiting, depth + 1) * per
    visiting.discard(type_id)
    total = own_per_unit + sub
    time_memo[type_id] = total
    return total


def alle_items_der_kette(type_id, recipes, max_depth=12):
    """JEDES Item, das im Rezeptbaum von `type_id` vorkommt - unabhängig
    davon, ob der Plan es kauft oder baut.

    WARUM ES DIESE FUNKTION GIBT (Nutzer-Befund Sitzung 14: "der runplaner
    zeigt immer dasselbe egal was man in der Fertigungsschleife ankreuzt").
    Die Item-Liste, aus der `never_build` gebildet wird, entstand bisher aus
    `build_tree` - und dort haengt ein Teilbaum an der Kauf/Bau-Entscheidung:
    `if decision == "build" and depth + 1 < tree_depth`. Bei "buy" ist
    `subtree` None. IM CONTAINER GEMESSEN: wird ein Zwischenprodukt gekauft,
    fehlen SEINE Materialien komplett in der Liste (Kette 100 -> 201 -> 301
    -> 401: gebaut ergab {201,301,401}, gekauft nur {201}).

    Die Folge war ein Kreis: Item wird gekauft -> kein Teilbaum -> seine
    Materialien nicht in der Liste -> nie auf "never_build" geprueft ->
    werden gebaut, egal was der Nutzer ankreuzt. Das Ergebnis entschied damit
    ueber seine eigene Eingabe.

    Diese Funktion beantwortet die reine Struktur-Frage "was kommt in dieser
    Kette ueberhaupt vor" - ohne jede Bewertung. Genau das braucht die
    Ausschluss-Rechnung als Eingabe.

    Blaetter (Rohstoffe ohne Rezept) sind ENTHALTEN: auch fuer sie gibt es
    Kategorien, und ein fehlendes Item waere wieder eines, das keine
    Einstellung erreichen kann.
    """
    raus = set()
    gesehen = set()

    def _geh(tid, tiefe):
        if tiefe > max_depth or tid in gesehen:
            return
        gesehen.add(tid)
        bp = recipes.product_to_bp.get(tid)
        if not bp:
            return                      # Rohstoff - selbst schon aufgenommen
        mats = recipes.bp_materials.get((bp[0], bp[1])) or []
        for mtid, _q in mats:
            raus.add(mtid)
            _geh(mtid, tiefe + 1)

    _geh(type_id, 0)
    return raus


def kaufpreis_oder_ersatz(tid, price_fn, opts):
    """Was ein Material beim KAUFEN kostet: der Marktpreis am Hub, sonst der
    Ersatzpreis von EVE (`adjusted_prices`) - dieselbe Regel wie `_buy` in
    `build_tree`. None = es gibt KEINEN von beiden. Rein (emm1502)."""
    p = price_fn(tid)
    if p is not None and p > 0:
        return p
    ersatz = (opts.get("adjusted_prices") or {}).get(tid)
    return ersatz if (ersatz and ersatz > 0) else None


def baum_hindernis(type_id, price_fn, recipes, opts):
    """WARUM liefert `build_tree` nichts? (emm1502, Discord 20.12.2026,
    Spaceballs 2: "Zirnitra cannot be built, or a material cannot be priced
    (market scan current?)" - die Meldung nannte weder Grund noch Material.)

    -> ("rezept", set()): fuer das Item selbst gibt es kein Rezept.
    -> ("preise", {type_ids}): die Materialien, an denen der Baum scheitert -
       sie haben weder einen Marktpreis noch einen Ersatzpreis UND lassen
       sich nicht bauen. Gemeldet wird der ROHSTOFF am Ende eines solchen
       Astes (das, was am Hub fehlt); sind Reaktionen abgeschaltet, das
       Reaktionsprodukt selbst. Leere Menge = kein solcher Grund gefunden.

    GEMESSEN an der Zirnitra (67 Rohstoffe): mit Jita-Preisen steht der
    Baum; am Markt einer Spielerstruktur scheitert er an fuenf Triglavian-
    Rohstoffen, die auch EVE ohne Ersatzpreis fuehrt. Bekommen genau die
    gemeldeten Materialien einen Preis, steht der Baum (aa1502).
    Rechnet nichts um - nur Auskunft. Rein."""
    bp = recipes.product_to_bp.get(type_id)
    mats = recipes.bp_materials.get((bp[0], bp[1])) if bp else None
    if not mats:
        return "rezept", set()
    excluded = opts.get("excluded") or set()
    tief = opts.get("max_depth", 12)
    memo, gesehen, aus = {}, set(), set()

    def _lauf(tid, tiefe):
        if tid in gesehen or tiefe > tief:
            return
        gesehen.add(tid)
        _bp = recipes.product_to_bp.get(tid)
        _m = recipes.bp_materials.get((_bp[0], _bp[1])) if _bp else None
        if not _m:
            aus.add(tid)                # Rohstoff ohne Preis
            return
        for m, _q in _m:
            if m in excluded and tid != BUENDEL_ID:
                continue                # Blacklist: gestellt, nie gekauft
            if kaufpreis_oder_ersatz(m, price_fn, opts) is not None:
                continue
            rc = build_cost(m, price_fn, recipes, opts, memo, set(), 0)
            if rc is None:
                _lauf(m, tiefe + 1)
            elif (m in recipes.reaction_products
                  and not opts.get("build_reactions", True)
                  and not opts.get("reaction_min")):
                aus.add(m)              # Reaktionen sind abgeschaltet
    _lauf(type_id, 0)
    return "preise", aus


def build_tree(type_id, price_fn, recipes: Recipes, opts: dict,
               memo=None, visiting=None, depth=0):
    """Like build_cost, but returns the full build-vs-buy decision tree for the
    detail view. Node:
      {type_id, activity, output_qty, per_unit, material_per_unit,
       invention_per_unit, components:[{type_id, qty, decision, unit_cost,
       buy_price, build_cost, subtree}]}
    `opts["force_build"]` = build every component that CAN be built (ignore price).
    `opts["tree_depth"]` limits how deep sub-trees are expanded (default 4)."""
    import math
    if memo is None:
        memo = {}
    if visiting is None:
        visiting = set()
    if type_id in visiting or depth > opts.get("max_depth", 12):
        return None
    bp = recipes.product_to_bp.get(type_id)
    if not bp:
        return None
    bp_id, activity, prod_qty = bp
    mats = recipes.bp_materials.get((bp_id, activity))
    if not mats:
        return None

    me_map = opts.get("me_map")
    if type_id == BUENDEL_ID:
        me = 0.0                     # Buendel: Stueckzahlen sind exakt, kein ME
    elif activity == MANUFACTURING:
        inv_me = _invention_me_pct(bp_id, recipes, opts)
        if inv_me is not None:
            rig_me = (opts.get("rig_me_map") or {}).get(type_id, 0) or 0
            me_pct = me_invented_pct(inv_me, rig_me,
                                     (opts.get("ec_me_map") or {}).get(type_id, 0) or 0)
        else:
            me_pct = (me_map.get(type_id) if me_map and type_id in me_map
                      else opts.get("me", 0))
        me = (me_pct or 0) / 100.0
    elif activity == REACTION:
        rmap = opts.get("me_map_reaction")
        me_pct = (rmap.get(type_id) if rmap and type_id in rmap
                  else (opts.get("me_reaction", 0) or 0))
        me = (me_pct or 0) / 100.0
    else:
        me = 0.0
    force = opts.get("force_build", False)
    tree_depth = opts.get("tree_depth", 4)
    excluded = opts.get("excluded") or set()
    visiting.add(type_id)
    comps = []
    total = 0.0
    ok = True
    _adj = opts.get("adjusted_prices") or {}

    def _buy(tid):
        p = price_fn(tid)
        if p is not None and p > 0:
            return p
        a = _adj.get(tid)                 # kein Marktpreis → Adjusted (wie im Plan)
        return a if (a and a > 0) else None
    for mat_id, qty in mats:
        # WICHTIG (korrigiert): CCP rundet NICHT pro Run auf, sondern EINMAL
        # auf die Summe des GESAMTEN Jobs (offizielle Doku, Material-
        # Efficiency-Research-Artikel: "Material Efficiency calculations are
        # applied to the whole job, not individual runs [...] rounded up to
        # the next significant digit, meaning 14.4 Tritanium for 10 items
        # rounds to 15" - NICHT 10× einzeln aufgerundet). qty bleibt hier
        # deshalb ein durchgehender Float pro Run; die eine, korrekte
        # Aufrundung passiert in add_node() (main_window.py), NACHDEM mit der
        # Run-Zahl des Eltern-Jobs multipliziert wurde - nicht hier vorher.
        qeff = qty * (1 - me)
        # DIE ENDEN EINES BUENDELS SIND NIE "OWNED" (emm1030, Nutzer-
        # Screenshot 24.11.2026: zwei Endprodukte auf der Blacklist standen
        # im Rezept-Baum als "BUILD" ohne Runs und ohne Unterzeilen). Die
        # RECHNUNG ignoriert die Blacklist fuer Enden laengst
        # (production_plan, `_enden`) - gemessen: 100 Runs, gleiche Kosten -,
        # nur dieser Baum schnitt sie ab. Die direkten Zutaten des Buendels
        # SIND die Enden.
        if mat_id in excluded and type_id != BUENDEL_ID:
            comps.append({"type_id": mat_id, "qty": qeff, "decision": "owned",
                          "unit_cost": 0.0, "buy_price": None, "build_cost": None,
                          "subtree": None})
            continue
        rc = build_cost(mat_id, price_fn, recipes, opts, memo, visiting, depth + 1)
        buy = _buy(mat_id)
        is_reaction = mat_id in recipes.reaction_products
        _never = opts.get("never_build") or set()
        buildable = rc is not None and mat_id not in _never
        # Bau-vs-Kauf-Entscheidung -- IDENTISCH zu production_plan(), damit
        # Rezept-Struktur und Runplaner nie widersprechen:
        #  - Reaktion + build_reactions=False  -> kaufen
        #  - sonst bauen, wenn: force ODER kein Kaufpreis ODER Bauen <= Kaufen
        # (Früher wurden Reaktionen IMMER gebaut -> das war der Widerspruch.)
        # reaction_min (Boden-Modus): Reaktionen NICHT hart abschalten,
        # sondern wie alles andere per "billiger gewinnt" entscheiden -
        # deckungsgleich mit build_cost, das bei build_reactions=False
        # ohnehin das Minimum nimmt (nur das ERZWINGEN fällt weg). Ohne
        # dieses Flag bleibt das bisherige production_plan-Verhalten
        # (False = Reaktionen immer kaufen) unverändert.
        react_off = (is_reaction and not opts.get("build_reactions", True)
                     and not opts.get("reaction_min"))
        if buildable and not react_off and (force or buy is None or rc <= buy):
            unit = rc
            decision = "build"
        elif buy is not None:
            unit = buy
            decision = "buy"
        elif rc is not None and not react_off:
            unit = rc
            decision = "build"
        else:
            ok = False
            break
        sub = None
        if decision == "build" and depth + 1 < tree_depth:
            sub = build_tree(mat_id, price_fn, recipes, opts, memo, visiting, depth + 1)
        comps.append({"type_id": mat_id, "qty": qeff, "decision": decision,
                      "unit_cost": unit, "buy_price": buy, "build_cost": rc,
                      "subtree": sub})
        total += unit * qeff
    visiting.discard(type_id)
    if not ok:
        return None

    jc = (0.0 if type_id == BUENDEL_ID
          else _job_cost(mats, activity, prod_qty, opts, type_id=type_id))
    if jc is not None:
        run_cost = total + jc
    else:
        run_cost = total * (1 + opts.get("job_pct", 0) / 100.0)
    mat_per_unit = run_cost / prod_qty if prod_qty else run_cost
    inv_per_unit = 0.0
    if activity == MANUFACTURING and opts.get("invention", True):
        # EINE Stelle fuer die Quellen-Wahl (emm826), Paritaet zu build_cost.
        inv = invention_quelle_fuer_bp(bp_id, recipes, opts)
        if inv:
            _t1_bp, runs, prob, datacores = inv
            dc_cost = sum((price_fn(dc_id) or 0) * dc_qty for dc_id, dc_qty in datacores)
            if _t1_bp in (getattr(recipes, "relic_quellen", None) or set()):
                dc_cost += (price_fn(_t1_bp) or 0)   # ein Relic je Versuch
            # Parität zu build_cost (dort seit dem T2-Boden-Fix vorhanden,
            # hier fehlte es - die Detailansicht zeigte sonst höhere
            # Invention-Kosten als der Scan): per-Item-Decryptor +
            # Skill-Modifier.
            # EINE Stelle fuer die Decryptor-Wahl (emm455).
            _dv = decryptor_fuer_bp(bp_id, opts)
            prob *= _dv[0]
            runs += _dv[1]
            dcy = _dv[4]
            prob = min(1.0, prob * (opts.get("inv_skill_modifier") or {}).get(bp_id, 1.0))
            if dcy:
                dc_cost += (price_fn(dcy) or 0)
            if prob > 0:
                inv_per_unit = (dc_cost / prob) / max(1, runs * prod_qty)
    return {"type_id": type_id, "activity": activity, "output_qty": prod_qty,
            "per_unit": mat_per_unit + inv_per_unit, "material_per_unit": mat_per_unit,
            "invention_per_unit": inv_per_unit, "components": comps}


def material_menge(base_qty, runs, me):
    """Materialmenge fuer `runs` Runs eines Items - SICHER gegen die Aufteilung
    in mehrere Jobs. EINE Wahrheit fuer Plan, Einkaufsliste und Anzeige.

    NUTZER-VORFALL (Sitzung 13, Screenshot Vanadium Hafnite): eingekauft nach
    Plan, und im Industry-Fenster stand beim letzten Job "195 / 196" - EIN
    Stueck zu wenig. Sein Satz: "mir passiert es oft, dass ich nicht genuegend
    Materialien bekomme vom Einkaufsfenster".

    URSACHE, GEMESSEN: CCP rundet den ME-Abzug EINMAL auf den ganzen JOB auf
    (offizielle Regel, s. recipe_tree). Der Plan rechnete deshalb
    `ceil(base * ALLE_runs * me)` - also so, als liefe alles in EINEM Job.
    Der Runplaner verteilt dieselben Runs aber auf mehrere Slots/Charaktere
    (`schedule_build`), und JEDER dieser Jobs rundet fuer sich auf. Sobald
    `base * me` keine ganze Zahl ist, kostet jede zusaetzliche Aufteilung bis
    zu 1 Stueck mehr; die Luecke ist (Anzahl Jobs - 1) je Material.
    Gemessen: 8 Runs, ME 2,2 %, 4 Jobs -> Plan kaufte 783, EVE brauchte 784.

    WARUM PRO RUN GERUNDET WIRD (REGEL 3, Nutzer woertlich: "in jedem fall
    gilt immer, lieber zu viel als zu wenig" / "lieber bisschen mehr
    einkaufen als zu wenig"): wie viele Jobs es am Ende werden, steht beim
    Planen noch nicht fest - es haengt an den angekreuzten Charakteren, den
    freien Slots und den Blaupausen-Kopien, und der Nutzer kann ingame
    anders aufteilen als geplant. Die Rundung PRO RUN ist der schlechteste
    Fall (jeder Run ein eigener Job) und damit die einzige Menge, die bei
    JEDER Aufteilung reicht. Beweis: ceil(base*r*me) <= r*ceil(base*me) fuer
    ganzzahliges r >= 1, also ist die Summe ueber beliebig viele Jobs nie
    groesser als diese Zahl.

    PREIS DAFUER (ehrlich): wer alle Runs doch in EINEM Job faehrt, kauft bis
    zu (runs - 1) Stueck je Material zu viel. Bei grossen Grundmengen ist das
    unter 1 %; bei kleinen Grundmengen faellt es staerker ins Gewicht. Das
    ist bewusst so gewaehlt - Material uebrig kostet einmal ISK, ein Job der
    nicht startet kostet einen Abend.

    base_qty: Grundmenge je Run laut Rezept
    runs:     Anzahl Runs dieses Items
    me:       ME-FAKTOR (0.978 = 2,2 % Abzug), NICHT die Prozentzahl
    """
    r = int(runs or 0)
    if r < 1:
        return 0
    pro_run = int(math.ceil(float(base_qty) * float(me) - 1e-9))
    return max(1, pro_run) * r


def material_menge_job(base_qty, runs, me, jobs_max):
    """MENGE JE JOB + RESERVE (emm1177, 02.12.2026) - die ZWEITE Regel neben
    `material_menge`, bisher NUR fuer den Vergleich (`opts["je_job"]`).

    ANLASS (gemessen am Plan "All 4 Mainfaction Ships", dann im Spiel
    bestaetigt): die Rundung je Run plant bei Zutaten mit kleiner Grundmenge
    die ganze ME-Ersparnis weg. 3'000 Sustained Shield Emitter: Spiel 23'047
    Sylramic Fibers / 56'337 Titanium Carbide, je Run 24'000 / 57'000.
    Ueber den Plan 2,04 Mrd ISK an gebauten Zwischenteilen.

    DIE REGEL: Spielbedarf fuer EINEN Job, `max(runs, ceil(base*runs*me))`
    (alle sechs Zahlen der zwei Vorschauen auf das Stueck), plus 1 Stueck
    je WEITEREM moeglichen Job. BEWEIS, dass das fuer jede Aufteilung in
    hoechstens `jobs_max` Jobs reicht: sum(ceil(x_i)) <= ceil(sum(x_i))
    + (N - 1); und fuer base*me < 1 braucht jeder Job genau seine Runs.
    Mehr Jobs als Runs gibt es nicht, deshalb `min(jobs_max, runs)`.

    NIE MEHR ALS HEUTE: das Ergebnis ist auf `material_menge` gedeckelt -
    die Rundung je Run reicht fuer JEDE Aufteilung (Regel 3), mehr braucht
    es nie. `jobs_max` < 1 oder unbekannt -> die alte Regel."""
    alt = material_menge(base_qty, runs, me)
    r = int(runs or 0)
    try:
        n = int(jobs_max)
    except (TypeError, ValueError):
        return alt
    if r < 1 or n < 1:
        return alt
    ein_job = max(r, int(math.ceil(float(base_qty) * r * float(me) - 1e-9)))
    return min(alt, ein_job + (min(n, r) - 1))


def je_job_jobs(regel, tid, activity, runs):
    """WIE VIELE JOBS KANN DIESES ITEM HOECHSTENS WERDEN? (emm1177) - die
    Eingabe fuer `material_menge_job`. `regel` = opts["je_job"]:
    {"jobs": {aktivitaet: Slots aller Bau-Charaktere}, "runs_cap": {tid:
    Runs je Kopie}}. Ein Item in ganzen Kopien laeuft in genau
    ceil(Runs / Runs-je-Kopie) Jobs; sonst begrenzen die Slots. Ohne
    Angabe -> None (alte Regel)."""
    if not isinstance(regel, dict):
        return None

    def _hol(d, k):
        # Ein GESPEICHERTER Plan kommt aus JSON - dort sind alle
        # Schluessel Text (dieselbe Falle wie emm672).
        d = d or {}
        return d.get(k) if k in d else d.get(str(k))
    # ENDPRODUKTE: JEDER RUN EIN EIGENER JOB (emm1189). Ein erfundenes
    # Ende laeuft in so vielen Jobs, wie es Kopien gibt - das koennen mehr
    # sein als Slots (Wellen), und die Kopien gibt es beim Planen noch gar
    # nicht. Mit `runs` als Job-Zahl bleibt dort praktisch die alte Menge.
    try:
        if int(tid) in {int(x) for x in (regel.get("enden") or ())}:
            return max(1, int(runs or 0))
    except (TypeError, ValueError):
        return None
    try:
        m = int(_hol(regel.get("runs_cap"), tid) or 0)
        n = int(_hol(regel.get("jobs"), activity) or 0)
        if m > 0:
            _j = max(1, int(math.ceil(int(runs or 0) / float(m))))
            # (emm1618) Kopien, die der Plan zum Erfinden braucht, begrenzen
            # den Bau nicht - dann koennen es so viele Jobs werden wie Slots.
            if int(tid) in {int(x) for x in (regel.get("auch_slots") or ())}:
                _j = max(_j, n)
            return _j
    except (TypeError, ValueError):
        return None
    return n if n > 0 else None


def baum_menge(regel, eltern_tid, tid, runs, alt):
    """MENGE EINER ZEILE IM REZEPTBAUM (emm1202, Nutzer 02.12.2026: "Ja,
    umstellen"). Der Baum rechnete weiter je RUN gerundet (`alt`), waehrend
    Einkaufsliste und Run planner seit emm1189 je JOB runden - zwei Zahlen
    fuer dieselbe Sache.

    Mit der Regel des Plans (`plan["mengen_regel"]`) gilt deren Menge fuer
    `runs` Runs des Eltern-Items; ohne Regel, ohne Eltern-Item oder fuer eine
    Zutat, die die Regel nicht kennt (alter/eingefrorener Plan, Buendel-Kopf,
    Zweig, den der Plan kauft), bleibt es bei `alt`. NIE MEHR als `alt`: die
    Regel je Job ist per Bauart hoechstens so gross wie die je Run."""
    try:
        alt = float(alt or 0.0)
    except (TypeError, ValueError):
        return 0.0
    if alt <= 0 or eltern_tid is None:
        return max(alt, 0.0)
    q = menge_fuer_runs(regel, eltern_tid, tid, runs)
    if q is None:
        return alt
    return float(min(q, alt))


# (emm1842) Mengen, die in DIESEM Neurechnen schon ausgerechnet sind:
# {(Regel, Item, Material, Runs): Menge} oder None = kein Neurechnen laeuft.
_mengen_merk1842 = None


def mengen_merken(an):
    """Den Merker auf- oder zumachen (emm1842). GEMESSEN 29.12.2026 an "Multi
    Build Plan 2": EIN Neurechnen fragte 83'608-mal nach einer Menge, fast
    immer nach denselben - das Fenster stand so lange. Er lebt nur in einem
    Neurechnen (`mw_helpers.mit_bestand_merker`), danach ist er weg."""
    global _mengen_merk1842
    _mengen_merk1842 = {} if an else None


def menge_fuer_runs(regel, tid, m, runs):
    """`_menge_fuer_runs`, im Neurechnen jede Frage nur einmal (emm1842).
    Die Regel steht MIT im Merker: ihre Nummer kann so keiner erben. Nichts
    Gefundenes (None) wird nicht gemerkt - der Plan traegt es vielleicht
    gerade erst ein."""
    merk = _mengen_merk1842
    if merk is None or not isinstance(regel, dict):
        return _menge_fuer_runs(regel, tid, m, runs)
    k = (id(regel), tid, m, runs)
    e = merk.get(k)
    if e is None:
        q = _menge_fuer_runs(regel, tid, m, runs)
        if q is None:
            return None
        e = merk[k] = (q, regel)
    return e[0]


def _menge_fuer_runs(regel, tid, m, runs):
    """WAS BRAUCHEN `runs` RUNS VON `tid` AN MATERIAL `m`? (emm1185) - fuer
    Restbedarf, Reservierung und Deckung, sobald der Plan je Job rechnet.

    `regel` = plan["mengen_regel"] = {"je_job": ..., "roh": {tid: {m: [Basis,
    ME-Faktor]}}, "akt": {tid: Aktivitaet}}; `production_plan` legt sie NUR
    an, wenn er mit opts["je_job"] gerechnet hat. -> None, wenn der Plan die
    Angabe nicht traegt (alter Plan, alte Regel): der Aufrufer rechnet dann
    wie bisher.

    WARUM NICHT ANTEILIG (Inventar 02.12.2026): `Plan-Summe x Rest / Runs`
    verteilt die Reserve gleichmaessig auf alle Runs - ein Rest, der noch in
    mehreren Jobs laeuft, bekaeme ZU WENIG. Diese Funktion rechnet den Rest
    wie einen eigenen kleinen Plan: ein Job + 1 Stueck je weiterem Job."""
    if not isinstance(regel, dict):
        return None

    def _hol(d, k):
        d = d or {}
        return d.get(k) if k in d else d.get(str(k))
    e = _hol(_hol(regel.get("roh"), tid), m)
    if not e:
        return None
    try:
        base, me = float(e[0]), float(e[1])
    except (TypeError, ValueError, IndexError):
        return None
    act = _hol(regel.get("akt"), tid)
    return material_menge_job(base, runs, me,
                              je_job_jobs(regel.get("je_job"), tid, act, runs))


def me_fehlmenge(regel, tid, runs, me_pct):
    """WAS FEHLT, WENN DIE BLAUPAUSE SCHLECHTER IST ALS IM PLAN? (emm1649) -
    {Material: Stueck mehr} fuer `runs` Runs von `tid`, gerechnet mit der
    Mengenregel des Plans. `me_pct` = wirksame ME in % (Blaupause, Rig und
    Struktur zusammen). Rechnet der Plan schon mit dieser ME oder einer
    schlechteren, oder kennt er das Item nicht: {}. Rein."""
    if not isinstance(regel, dict) or int(runs or 0) < 1:
        return {}
    roh = regel.get("roh") or {}
    zutaten = roh.get(tid) or roh.get(str(tid)) or {}
    akt = regel.get("akt") or {}
    faktor = 1.0 - float(me_pct or 0) / 100.0
    aus = {}
    for m, e in zutaten.items():
        try:
            base, alt = float(e[0]), float(e[1])
        except (TypeError, ValueError, IndexError):
            continue
        if faktor <= alt + 1e-6:
            continue
        jobs = je_job_jobs(regel.get("je_job"), tid,
                           akt.get(tid, akt.get(str(tid))), runs)
        mehr = (material_menge_job(base, runs, faktor, jobs)
                - material_menge_job(base, runs, alt, jobs))
        if mehr > 0:
            aus[int(m)] = int(mehr)
    return aus


def nachlauf_kosten(tid, mit_bau, mit_kauf, preise, vols, jobkosten, zutaten,
                    fracht_fn, vol_sonst=0.0, bezahlt=False):
    """FEHLT NACH DEN GEPLANTEN RUNS NOCH ETWAS: kaufen oder nachbauen?
    (emm1653, Nutzer 25.12.2026: "ja aber nur bauen wenn kaufen nicht lohnt
    mit Fracht" / "oder umgekehrt") -> (Kaufkosten, Baukosten) in ISK, je
    None = geht so nicht (kein Preis).

    `mit_bau` / `mit_kauf` = ({tid: Zusatz-Runs}, {tid: zu kaufen}) fuer beide
    Wege; `zutaten` {tid: [(material, Stueck je Run)]}; `jobkosten` {tid: ISK
    je Run}; `fracht_fn(m3)` = Fracht einer Lieferung. Zaehlt nur den
    ZUSCHLAG zur Lieferung, die ohnehin faehrt (`vol_sonst` + die uebrigen
    Einkaeufe) - die Mindestpauschale faellt so nicht doppelt an.
    `bezahlt` = Bestand gilt als bezahlt (Schalter des Plans): dann zaehlen
    nur die Zutaten, die noch gekauft werden muessen; sonst alle zum
    Marktpreis, wie in `production_plan`. Rein."""
    (runs_b, kauf_b), (runs_k, kauf_k) = mit_bau, mit_kauf
    ohne = {int(m): int(q) for m, q in kauf_k.items() if int(m) != int(tid)}
    luecke = int(kauf_k.get(tid, 0) or 0)
    dazu = {int(m): int(q) - ohne.get(int(m), 0) for m, q in kauf_b.items()
            if int(q) > ohne.get(int(m), 0)}

    def _vol(posten):
        return sum(float(vols.get(m) or 0) * q for m, q in posten.items())
    basis = float(vol_sonst or 0) + _vol(ohne)

    def _fracht(posten):
        return fracht_fn(basis + _vol(posten)) - fracht_fn(basis)
    kauf = bau = None
    if preise.get(tid) and luecke > 0:
        kauf = luecke * float(preise[tid]) + _fracht({tid: luecke})
    if all(preise.get(m) for m in dazu):
        bau = _fracht(dazu)
        for t, n in runs_b.items():
            bau += (max(0, n - int(runs_k.get(t, 0) or 0))
                    * float(jobkosten.get(t) or 0))
        if bezahlt:
            bau += sum(q * float(preise[m]) for m, q in dazu.items())
        else:
            # (emm1895) nur die Runs, die der Kauf wirklich spart
            bau += max(0, int(runs_b.get(tid, 0) or 0)
                       - int(runs_k.get(tid, 0) or 0)) * sum(
                float(q) * float(preise.get(m) or 0)
                for m, q in (zutaten.get(tid) or ()))
    return kauf, bau


def nachlauf_weg(kauf, bau, bisher=None, spiel=0.10) -> str:
    """"kauf" oder "bau" - der guenstigere Weg; ohne Preis fuer beides
    "bau" (wie bisher). Ein schon genannter Weg (`bisher`) wechselt erst,
    wenn der andere mindestens `spiel` guenstiger ist - die Zeile soll nicht
    hin und her springen (emm1653). Rein."""
    if kauf is None:
        return "bau"
    if bau is None:
        return "kauf"
    if bisher == "kauf":
        return "bau" if bau < kauf * (1 - spiel) else "kauf"
    if bisher == "bau":
        return "kauf" if kauf < bau * (1 - spiel) else "bau"
    return "bau" if bau <= kauf else "kauf"


def nach_ueberschuss(mehr, bestand, bedarf):
    """{Material: Stueck} aus `mehr`, das nicht durch Bestand MINUS Bedarf
    gedeckt ist (emm1652). Fehlt schon fuer den Bedarf etwas, zaehlt der
    Ueberschuss als 0 - nie negativ, das Fehlende steht auf der
    Einkaufsliste. Rein."""
    bestand = {int(k): int(v or 0) for k, v in (bestand or {}).items()}
    bedarf = {int(k): int(v or 0) for k, v in (bedarf or {}).items()}
    aus = {}
    for m, q in (mehr or {}).items():
        frei = max(0, bestand.get(int(m), 0) - bedarf.get(int(m), 0))
        if int(q) > frei:
            aus[int(m)] = int(q) - frei
    return aus


def plan_mats_pro_run(plan, tid):
    """Zutaten JE RUN eines Bau-Items, abgeleitet aus dem PLAN - fuer Anzeigen,
    die nur einen Teil der Runs zeigen (Runplaner-Baum je Charakter, "Selber
    aufteilen"). Liefert [(material_id, menge_je_run)] oder None, wenn der Plan
    das Item nicht baut oder keine build_mats mitfuehrt (alte Schnappschuesse).

    WARUM NICHT SELBST RECHNEN (Sitzung 13): der Runplaner-Baum rechnete die
    Zutaten mit einem globalen ME nach und setzte ihn bei Reaktionen auf
    1,0 - er zeigte 1'000 Vanadium, der Materialien-Reiter 980, EVE
    verlangt 980. Zwei Zahlen fuer dieselbe Sache. Nutzer: "es muss einfach
    stimmen am Ende". Jetzt kommt die Zahl aus build_mats, also aus DERSELBEN
    Rechnung wie die Einkaufsliste.

    Die Teilung ist exakt, weil material_menge PRO RUN rundet und
    build_mats[tid] = je_run x build_runs[tid] ist. Fuer aeltere Plaene, die
    noch einmal auf die Summe gerundet haben, wird AUFgerundet (Regel 3) -
    lieber ein Stueck zu viel anzeigen als zu wenig.
    """
    bm = (plan or {}).get("build_mats") or {}
    br = (plan or {}).get("build_runs") or {}
    runs = int(br.get(tid, 0) or 0)
    mats = bm.get(tid)
    if not mats or runs < 1:
        return None
    return [(m, -(-int(q) // runs)) for m, q in mats]


def plan_mats_fuer_runs(plan, tid, runs):
    """Zutaten fuer `runs` Runs eines Bau-Items AUS DEM PLAN (emm1187) - fuer
    Zeilen, die nur einen Teil der Runs zeigen (Run planner, "Selber
    aufteilen"). Rechnet der Plan je Job (`mengen_regel`), kommt die Menge
    aus `menge_fuer_runs`; sonst wie bisher `plan_mats_pro_run` x Runs.
    WARUM: unter der neuen Regel ist "je Run x Runs" MEHR, als der Plan
    kauft - die Zeile widerspraeche der Einkaufsliste. -> [(m, Menge)] oder
    None, wenn der Plan das Item nicht kennt."""
    pr = plan_mats_pro_run(plan, tid)
    if pr is None:
        return None
    try:
        r = int(runs or 0)
    except (TypeError, ValueError):
        return None
    regel = (plan or {}).get("mengen_regel")
    aus = []
    for m, je in pr:
        q = menge_fuer_runs(regel, tid, m, r) if (regel and r > 0) else None
        aus.append((m, int(q) if q is not None else je * r))
    return aus


def full_build_chain(type_id, units, recipes: Recipes, opts: dict,
                     max_depth: int = 20) -> dict:
    """Reiner Struktur-Durchlauf des Rezeptbaums, OHNE jede Kauf/Bau-
    Preisentscheidung - jedes Item mit eigener Blaupause/Reaktionsformel wird
    bedingungslos "gebaut" angenommen, komplett unabhängig von Preisen oder ob
    Unterpreise fehlen. Anders als production_plan(force_build=True): dort kann
    ein Item trotz force_build noch als "kaufen" enden (z.B. wenn ein
    Unter-Material weder bau- noch bepreisbar ist - eine Sicherheitsbremse, die
    dort bewusst Vorrang vor "force" hat). Für Referenz-Ansichten wie den
    Blueprints-Tab gedacht, wo man die KOMPLETTE Rezept-Kette von den ersten
    Reaktionen bis zum Endprodukt sehen will, nicht die kostenoptimierte
    Teilmenge.
    Returns: {type_id: runs} für jedes Item, das in der Kette gebaut würde."""
    import math
    build_runs: dict = {}
    me_map = opts.get("me_map") or {}
    me_map_reaction = opts.get("me_map_reaction") or {}

    # FERTIGUNGSTIEFE BEACHTEN (Nutzer: "wenn im Rezept-Baum auf 'nur
    # Endprodukt' geschaltet wird, sollen die nicht gebrauchten Blaupausen
    # verschwinden"). `never_build` ist genau diese Auswahl - dieselbe Quelle,
    # aus der auch production_plan seine Entscheidung zieht. Vorher lief
    # full_build_chain bedingungslos durch die ganze Kette, und der
    # Blueprints-Tab zeigte Blaupausen fuer Stufen, die der Plan gar nicht
    # baut. Das Endprodukt bleibt IMMER drin, auch wenn es in der Liste steht -
    # ohne das waere die Tabelle leer.
    _never = opts.get("never_build") or set()
    # GEKAUFTE BUENDEL-ENDEN (emm951): was der Plan als Endprodukt KAUFT,
    # braucht keine Blaupause - weder es selbst noch seine Kette. Der
    # Aufrufer nennt sie (`chain_ohne`, aus der Entscheidung des Plans).
    _ohne = {int(x) for x in (opts.get("chain_ohne") or ())}

    def recurse(tid, demand, depth):
        if demand <= 1e-9 or depth > max_depth:
            return
        if tid in _never and depth > 0:
            return                      # diese Stufe wird gekauft, nicht gebaut
        if tid in _ohne and depth > 0:
            return                      # gekauftes Ende des Buendels
        bp = recipes.product_to_bp.get(tid)
        if not bp:
            return                      # kein Rezept -> Blatt (Rohstoff), Ende
        bp_id, activity, out_qty = bp
        mats = recipes.bp_materials.get((bp_id, activity))
        if not mats or not out_qty:
            return
        runs = int(math.ceil(demand / out_qty))
        build_runs[tid] = build_runs.get(tid, 0) + runs
        if activity == REACTION:
            me_pct = (me_map_reaction.get(tid) if tid in me_map_reaction
                     else (opts.get("me_reaction", 0) or 0))
        else:
            me_pct = me_map.get(tid) if tid in me_map else (opts.get("me", 0) or 0)
        # (emm1465) DER FAKTOR, NICHT DER ANTEIL: `material_menge` will 0,9
        # (was bleibt), hier stand seit 1.0.7 die 0,1 (was wegfaellt). Die
        # Kette brauchte damit scheinbar nur 1 Stueck je Run - gemessen:
        # 20 statt 180 Runs bei ME 10 (Discord Spaceballs 2, 16.12.2026).
        me = 1 - (me_pct or 0) / 100.0
        for m, base_qty in mats:
            jq = material_menge(base_qty, runs, me)
            recurse(m, jq, depth + 1)

    recurse(type_id, units, 0)
    return build_runs


def science_job_fee(eiv_run, runs, cost_index, structure_bonus=0.0,
                    facility_tax=0.0):
    """Jobgebuehr fuer Wissenschafts-Aktivitaeten (Invention UND Kopieren)
    nach der EVE-Formel - per EVE-Ref-Beispiel ISK-genau verifiziert
    (Sitzung 9, docs.everef.net/api/industry-cost):
      Basis   = EIV x 0.02          (EIV skaliert mit den Runs;
                                     Fertigung nutzt EIV OHNE die 0.02)
      Gebuehr = Basis x Index x (1 + Strukturbonus)
              + Basis x Facility-Tax + Basis x 0.04 (SCC-Surcharge)
    GOLDENE KONTROLLZAHLEN (EVE-Ref Invention, 10 Runs, EIV 16'852'252,
    Index 0.1171, Raitaru -3%, Tax 0.5%): Basis 337'045 - Index-Anteil
    39'468 - Bonus -1'184 - Tax 1'685 - SCC 13'482 - GESAMT 53'451.
    aa204 rechnet genau diese Zahlen nach."""
    base = 0.02 * float(eiv_run or 0.0) * float(runs or 0.0)
    if base <= 0:
        return 0.0
    idx_part = base * float(cost_index or 0.0)
    idx_part += idx_part * float(structure_bonus or 0.0)
    return idx_part + base * (float(facility_tax or 0.0) + 0.04)


def _science_gebuehr(bp_id, _t1, attempts, recipes, opts, adj, relic=False,
                     tax_out=None):
    """Jobgebuehren (Kopieren + Invention) fuer `attempts` Versuche in ISK -
    EINE Stelle (emm1591) fuer den Bauplan (`_inv_cost`) und die Pro-Stueck-
    Rechnung (`build_cost`, Bau-Scan). Unveraendert aus `_inv_cost`
    herausgezogen; ohne Science-Indizes in den opts 0."""
    _relic = bool(relic)
    fee = 0.0
    _idx_inv = opts.get("sci_index_invention")
    _idx_cp = opts.get("sci_index_copying")
    if attempts > 0 and (_idx_inv is not None or _idx_cp is not None):
        def _eiv_run(_bpid):
            _m = recipes.bp_materials.get((_bpid, MANUFACTURING)) or []
            return sum(_q * (adj.get(_t, 0) or 0) for _t, _q in _m)
        _sb = float(opts.get("sci_structure_bonus", 0.0) or 0.0)
        # STRUKTUR-STEUER DER SCIENCE-JOBS (emm1234, Nutzer 03.12.2026: "ja
        # aber natuerlich sonst ist ja die ganze Rechnung falsch"). Bis dahin
        # setzte NIEMAND `sci_facility_tax` - Kopieren und Invention
        # rechneten mit 0 % Besitzer-Steuer. Jetzt liefert der Aufrufer den
        # Satz der zugewiesenen Invention-Struktur und, getrennt, den der
        # Kopier-Struktur (emm1112: Kopieren hat einen eigenen Topf; ohne
        # eigenen Satz gilt der der Invention).
        _sx = float(opts.get("sci_facility_tax", 0.0) or 0.0)
        _sxc = opts.get("sci_facility_tax_copy")
        _sxc = _sx if _sxc is None else float(_sxc or 0.0)
        # ROLLENBONUS DER SCIENCE-STRUKTUR (emm1235): Kopieren laeuft in
        # einer eigenen Struktur und bekommt deren Bonus (negativer Anteil,
        # Azbel -0.04); ohne eigenen Wert gilt der der Invention.
        _sbc = opts.get("sci_structure_bonus_copy")
        _sbc = _sb if _sbc is None else float(_sbc or 0.0)

        def _steuer(_art, _eiv, _idx, _satz):
            # Der Steuer-Anteil EINER Gebuehr, fuer die Details-Zeilen je
            # Struktur: dieselbe Formel mit und ohne Satz (Regel 8a).
            if tax_out is not None and _satz:
                tax_out[_art] = tax_out.get(_art, 0.0) + (
                    science_job_fee(_eiv, attempts, _idx, _sb, _satz)
                    - science_job_fee(_eiv, attempts, _idx, _sb, 0.0))
        if _idx_inv is not None:
            fee += science_job_fee(_eiv_run(bp_id), attempts,
                                   _idx_inv, _sb, _sx)
            _steuer("inv", _eiv_run(bp_id), _idx_inv, _sx)
        # (emm1453/emm1459) EIGENE T1-KOPIEN STATT ORIGINAL: besitzt der
        # Nutzer kein Original, aber T1-Kopien (`opts["inv_t1_kopien"]` =
        # {T2-Blaupause: Runs seiner T1-Kopien}, vom Fenster aus dem
        # Blaupausen-Besitz oder dem Haken "Own T1 BPC" gefuellt), wird NICHT
        # kopiert - also auch keine Kopier-Gebuehr. Das gilt auch, wenn die
        # Runs nicht reichen: aus einer Kopie laesst sich nicht kopieren, die
        # fehlenden Runs muss er kaufen (das Fenster nennt ihre Zahl).
        _t1k1453 = (opts.get("inv_t1_kopien") or {}).get(bp_id)
        _kopie_da1453 = bool(_t1k1453)
        if _idx_cp is not None and not _relic and not _kopie_da1453:
            # Bei T3 wird NICHT kopiert - das Relic wird direkt erfunden.
            # (Die Gebuehr waere ueber die leere Fertigungs-EIV des Relics
            # ohnehin 0, aber die Rechnung soll das WISSEN, nicht erraten.)
            fee += science_job_fee(_eiv_run(_t1), attempts,
                                   _idx_cp, _sbc, _sxc)
            _steuer("copy", _eiv_run(_t1), _idx_cp, _sxc)
    return fee


def _inv_cost(bp_id, runs, recipes, price_fn, opts, mats_out=None,
              tax_out=None, kosten_out=None):
    """Invention-Kosten (Datacores + Decryptor) für `runs` Fertigungs-Runs -
    auf Basis der ≥75%-Sicherheits-Versuchszahl (wie im Invention-Tab
    angezeigt), NICHT mehr des reinen Wahrscheinlichkeits-Erwartungswerts
    (der bei Pech oft zu wenige Versuche unterstellt). Ein manueller
    Versuchs-Override aus dem Invention-Tab (opts['inv_manual_attempts'])
    hat Vorrang, falls der Nutzer dort selbst eine Zahl vorgibt. Items, die
    der Nutzer explizit als "Eigene BPC" markiert hat (bereits im Besitz oder
    wird gekauft statt erfunden - opts['inv_manual_override'][bp_id]),
    kosten hier 0 - keine Invention nötig."""
    if bp_id in (opts.get("inv_manual_override") or {}):
        # (emm1344) REICHEN DIE EIGENEN KOPIEN NICHT, WIRD DER REST
        # ERFUNDEN - s. `own_bpc_rest_runs`. Unten zieht `inv_owned_runs`
        # die eigenen Runs ab; gerechnet wird also genau der Rest.
        if own_bpc_rest_runs(bp_id, runs, opts) <= 0:
            return 0.0
    if not opts.get("invention", True):
        return 0.0
    inv = invention_quelle_fuer_bp(bp_id, recipes, opts)
    if not inv:
        return 0.0
    adj = opts.get("adjusted_prices") or {}

    def _p(t):                                 # Markt-Preis, sonst Adjusted-Price
        v = price_fn(t)
        if v is not None and v > 0:
            return v
        return adj.get(t, 0.0) or 0.0
    _t1, inv_runs, prob, datacores = inv
    # T3 (emm826): die Quelle ist ein Ancient Relic, KEIN Blueprint - es wird
    # je Versuch VERBRAUCHT und muss gekauft werden (der Hauptkostenblock der
    # T3-Invention; Datacores sind daneben Kleingeld). Bei T2 kostet die
    # Quelle nichts: vom eigenen T1-BPO wird nur kopiert.
    _relic = _t1 in (getattr(recipes, "relic_quellen", None) or set())
    # Offizielle EVE-Formel: SkillModifier VOR dem Decryptor auf die Basis-
    # Erfolgschance anwenden (opts["inv_skill_modifier"][bp_id], vom
    # Invention-Tab/UI berechnet - 1.0, wenn keine Skill-Daten vorhanden).
    prob = min(1.0, prob * (opts.get("inv_skill_modifier") or {}).get(bp_id, 1.0))
    dc = sum(_p(d) * q for d, q in datacores)
    if _relic:
        dc += _p(_t1)       # ein Relic je Versuch, wie der Decryptor
    # Per-Item-Decryptor (aus dem Invention-Tab, opts["inv_decryptor_map"]) hat
    # Vorrang vor dem einen globalen Decryptor-Setting - so kann jedes Item
    # seinen eigenen Decryptor nutzen statt nur EINEN für den ganzen Bauplan.
    # EINE Stelle fuer die Decryptor-Wahl (emm455).
    prob_mult, run_mod, _me_mod, _te_mod, dcy = decryptor_fuer_bp(bp_id, opts)
    prob *= prob_mult
    inv_runs += run_mod
    if dcy:
        dc += _p(dcy)
    if prob <= 0 or inv_runs <= 0:
        return 0.0
    manual = (opts.get("inv_manual_attempts") or {}).get(bp_id)
    if manual is not None:
        attempts = max(0.0, float(manual))
    else:
        # Bereits per ESI geladene, vorhandene BPCs (opts["inv_owned_runs"])
        # decken einen Teil der benötigten Runs schon ab - nur der REST muss
        # noch neu erfunden werden.
        owned = (opts.get("inv_owned_runs") or {}).get(bp_id, 0) or 0
        remaining = max(0, int(runs or 0) - int(owned))
        successes_needed = -(-remaining // inv_runs)   # aufrunden
        confidence = opts.get("inv_confidence", DEFAULT_INVENTION_CONFIDENCE)
        attempts = invention_attempts_for_confidence(successes_needed, prob, confidence) or 0
    # MENGEN MELDEN (optional): Datacores und Decryptor sind echtes Material,
    # das man einkaufen muss - bisher tauchten sie NUR als Geldbetrag auf und
    # standen deshalb auf keiner Einkaufsliste. `mats_out` ist derselbe
    # Ausgabe-Kanal wie `parts_memo` bei build_cost: die Rechnung meldet ihre
    # Mengen SELBST, statt sie anderswo nachzubauen (Arbeitsregel 9).
    # ACHTUNG: die KOSTEN bleiben hier (Rueckgabewert). Wer die Mengen
    # zusaetzlich als Material verbucht, darf sie NICHT noch einmal bepreisen.
    if mats_out is not None and attempts > 0:
        _n = int(-(-float(attempts) // 1))      # angefangener Versuch zaehlt
        for _d, _q in datacores:
            mats_out[_d] = mats_out.get(_d, 0) + _n * int(_q)
        if dcy:
            mats_out[dcy] = mats_out.get(dcy, 0) + _n
        if _relic:
            # Das Relic gehoert auf die Einkaufsliste (eins je Versuch) -
            # bepreist ist es oben in `dc`, hier nur die Menge (s. ACHTUNG).
            mats_out[_t1] = mats_out.get(_t1, 0) + _n
    # (emm1603) WAS JEDES MATERIAL ZUR RECHNUNG BEITRAEGT - dieselben
    # Summanden wie in `dc`, damit "Stock counts as already paid" genau das
    # wieder herausnehmen kann, was hier hineinging.
    if kosten_out is not None and attempts > 0:
        for _d, _q in (list(datacores) + ([(dcy, 1)] if dcy else [])
                       + ([(_t1, 1)] if _relic else [])):
            kosten_out[_d] = (kosten_out.get(_d, 0.0)
                              + float(attempts) * _p(_d) * _q)
    # JOBGEBUEHREN Kopieren + Invention (Sitzung 9, Formel oben in
    # science_job_fee verifiziert). Beide Aktivitaeten skalieren mit der
    # Versuchszahl: 1 Invention-Versuch verbraucht 1 T1-Kopie-Run, also
    # laufen auch genau `attempts` Kopie-Runs. EIV je Run: Invention nutzt
    # die Fertigungs-EIV des T2-PRODUKTS (per EVE-Ref-Sin-Beispiel
    # rueckgerechnet, Abweichung < 0,001%), Kopieren die des T1-Produkts.
    # v1-GRENZE (dokumentiert): als Science-System gilt das BAU-System des
    # Plans (opts["sci_index_*"], vom Dialog aus esi.system_cost_indices()
    # gefuellt). Besitzer-STEUER (emm1234), ROLLENBONUS und SYSTEM-INDEX
    # (emm1235) und das KOSTEN-RIG (emm1236, im Struktur-Bonus enthalten)
    # kommen aus der zugewiesenen Invention- bzw. Kopier-Struktur. Fehlen
    # die Indizes (aeltere Aufrufer), bleibt alles beim alten Verhalten.
    fee = _science_gebuehr(bp_id, _t1, attempts, recipes, opts, adj,
                           relic=_relic, tax_out=tax_out)
    return attempts * dc + fee


def production_plan(type_id, units, price_fn, recipes: Recipes, opts: dict):
    """Aggregated build/buy plan with per-quantity decisions. For each item the plan
    compares — at its AGGREGATE demand — the batch-rounded build cost vs simply buying
    it, and picks the cheaper (unless force). So at 1 unit, batch reactions are bought
    (cheap); at scale they are built once (shared, surplus counted once) and the
    per-unit cost falls. Never exceeds the buy price.
    Returns {total_cost, buy:{tid:qty}, build_runs:{tid:runs}, build_seq:[(tid,runs)],
             surplus:{tid:overproduced}}."""
    import math
    from collections import defaultdict, deque
    me_map = opts.get("me_map") or {}
    me_map_reaction = opts.get("me_map_reaction") or {}

    # MULTI-BAUPLAN: die direkten Zutaten des Buendels sind Endprodukte -
    # sie werden wie DAS Endprodukt behandelt (immer bauen, kein Bestand,
    # keine Blacklist). Ohne Buendel ist die Menge leer und nichts aendert sich.
    _enden = set(buendel_enden(recipes)) if type_id == BUENDEL_ID else set()

    def _ist_ende(tid):
        return tid == type_id or tid in _enden

    # KAUF-ENDEN (emm950, Nutzer 17.11.2026: "Das was sich lohnt bauen wir,
    # das was sich nicht lohnt, kaufen wir ein"): Enden eines Buendels, die
    # ein Rezept HABEN, aber gekauft werden sollen. Sie gehen exakt den Weg,
    # den ein Ende OHNE Rezept schon immer geht (discover -> nicht baubar ->
    # `buy`), also keine zweite Kauf-Rechnung. Nur Buendel-Enden zaehlen:
    # das EINE Endprodukt eines normalen Plans und jede Zwischenstufe bleiben
    # unberuehrt (dafuer gibt es never_build). Ohne die Option ist die Menge
    # leer und nichts aendert sich.
    _kauf_enden = {int(x) for x in (opts.get("kauf_enden") or ())} & _enden
    # "KAUFEN, WENN BILLIGER" FUER BUENDEL-ENDEN (emm951, Schalter im
    # Bauplan): ein Ende wird dann entschieden wie jede Zwischenstufe -
    # gebaut, wenn der Bau nicht teurer ist als der Kauf AM HUB DES PLANS,
    # und IMMER gebaut, wenn es dort keine echte Sell-Order gibt (kein
    # Preisvergleich -> bauen). Vorgabe AUS: dann gilt unveraendert "ein
    # Ende wird immer gebaut". Nur Buendel-Enden - das EINE Endprodukt eines
    # normalen Plans bleibt ein Bau (Root-Kauf-Bug).
    _enden_billig = bool(opts.get("enden_kauf_billig")) and bool(_enden)

    # MENGENREGEL (emm1177): ohne opts["je_job"] rechnet ALLES wie bisher
    # (`material_menge`, je Run). Mit der Angabe rechnet der Plan je Job +
    # Reserve - bisher nur fuer den Vergleich im Fenster, nie fuer die
    # Einkaufsliste (Regel 7c: umgeschaltet wird erst nach Nutzer-Entscheid).
    _je_job = opts.get("je_job") or None
    if _je_job:
        # (emm1189) die Enden DIESES Plans gehoeren in die Regel - auch in
        # den Export, damit Restbedarf & Co. dieselbe Job-Zahl nehmen.
        _je_job = dict(_je_job)
        _je_job["enden"] = sorted(
            {int(type_id)} | {int(x) for x in _enden}
            | {int(x) for x in (_je_job.get("enden") or ())})
    _roh_regel, _akt_regel = {}, {}      # Export fuer `menge_fuer_runs`

    def _menge(tid, activity, base_qty, runs, me):
        if not _je_job:
            return material_menge(base_qty, runs, me)
        return material_menge_job(base_qty, runs, me,
                                  je_job_jobs(_je_job, tid, activity, runs))

    def _me_of(tid, activity, runs=None):
        """ME-Faktor pro Item: Rig wirkt nur auf die passende Item-Domäne (me_map),
        sonst der pauschale Wert (Blueprint-ME ohne passenden Rig). Für invented
        T2-Items gilt die ECHTE Invention-ME (2% Basis + Decryptor-Bonus) statt
        der Kategorie-/Blueprint-Annahme - siehe _invention_me_pct."""
        if tid == BUENDEL_ID:
            return 1.0                  # Buendel: Stueckzahlen exakt, kein ME
        if activity == MANUFACTURING:
            bp = recipes.product_to_bp.get(tid)
            inv_me = _invention_me_pct(bp[0], recipes, opts) if bp else None
            if inv_me is not None:
                rig_me = (opts.get("rig_me_map") or {}).get(tid, 0) or 0
                pct = me_invented_pct(inv_me, rig_me,
                                      (opts.get("ec_me_map") or {}).get(tid, 0) or 0)
            else:
                pct = me_map.get(tid, opts.get("me", 0))
                # (emm1344) EIGENE KOPIEN REICHEN NICHT -> ein Teil der
                # Runs laeuft auf ERFUNDENEN Kopien mit deren ME. Der Plan
                # kennt je Item nur EINE ME, also gilt fuer alle Runs die
                # SCHLECHTERE (Regel 3: lieber etwas zu viel Material als
                # zu wenig fuer die erfundenen Runs).
                if bp and runs and own_bpc_rest_runs(bp[0], runs, opts) > 0:
                    _im1344 = _invention_me_pct(bp[0], recipes, opts,
                                                trotz_eigener=True)
                    if _im1344 is not None:
                        _pi1344 = me_invented_pct(
                            _im1344,
                            (opts.get("rig_me_map") or {}).get(tid, 0) or 0,
                            (opts.get("ec_me_map") or {}).get(tid, 0) or 0)
                        pct = min(pct or 0, _pi1344)
            return 1 - (pct or 0) / 100.0
        if activity == REACTION:
            pct = me_map_reaction.get(tid, (opts.get("me_reaction", 0) or 0))
            return 1 - (pct or 0) / 100.0
        return 1.0

    force = opts.get("force_build", False)
    maxd = opts.get("max_depth", 12)
    never = opts.get("never_build") or set()
    excluded = opts.get("excluded") or set()   # „hab ich schon“ → ganz aus dem Plan
    # TEIL-KAUF (emm1441, Nutzer 14.12.2026: "der Bauplan darf dann auch
    # teils/ teils machen also einen Teil kaufen einen teil selber bauen ab
    # der stelle wo es sich lohnt"). {tid: Stueck, die HOECHSTENS gekauft
    # werden}: bis dahin sind die Orders am Hub guenstiger als der Eigenbau,
    # der Rest wird gebaut. Die Zahl kommt von `plan_mit_teilkauf` (aus dem
    # Orderbuch); ohne die Option ist die Karte leer und NICHTS aendert sich.
    _teil_kauf = {}
    for _k1441, _v1441 in (opts.get("teil_kauf") or {}).items():
        try:
            _teil_kauf[int(_k1441)] = max(0.0, float(_v1441))
        except (TypeError, ValueError):
            continue
    teil_kauf_aus = {}                  # {tid: wirklich gekaufter Teil}
    stock = dict(opts.get("stock") or {})      # {tid: qty} vorhandene Assets → abziehen
    stock_used = {}
    marg_opts = dict(opts); marg_opts["force_build"] = False

    eff_memo = {}
    adj_prices = opts.get("adjusted_prices") or {}

    def buy_price_src(tid):
        """(Preis, aus_Rueckfall) - EINE Stelle entscheidet, woher der Preis
        kommt. `buy_price_of` ist nur die Kurzform davon, damit der Rueckfall-
        Anteil unten nicht ein zweites Mal (und womoeglich anders) abgeleitet
        werden muss."""
        p = price_fn(tid)
        if p is not None and p > 0:
            return p, False
        a = adj_prices.get(tid)
        return (a, True) if (a and a > 0) else (None, False)

    def buy_price_of(tid):
        """Kaufpreis: Sell-Order-Preis, sonst Fallback auf den Adjusted-Price (ESI),
        damit Items ohne Marktpreis nicht als gratis (0) gerechnet werden."""
        return buy_price_src(tid)[0]

    _stock_pfn = opts.get("stock_price_fn")

    def stock_price_of(tid):
        """Bewertung des VERBRAUCHTEN Bestands.

        Standard: derselbe Kaufpreis wie fuer Zukaeufe. Ist eine eigene
        Preisfunktion gesetzt, gilt die - der Dialog uebergibt dort den Preis
        OHNE Frachtaufschlag. Grund (Nutzer-Klarstellung): der Frachtdienst
        transportiert NUR, was auf der Einkaufsliste steht. Material, das
        bereits am Bau-Ort liegt, verursacht keine Fracht - es mit dem
        Landepreis zu bewerten waere zu hoch.
        Der Adjusted-Price-Fallback bleibt identisch, damit Items ohne
        Marktpreis auch hier nicht als gratis durchrutschen.
        """
        # WAS KOSTET DICH DAS ITEM WIRKLICH? Der guenstigere der beiden Wege:
        # kaufen ODER selbst bauen. Ein selbst reagiertes Zwischenprodukt zum
        # MARKTPREIS zu bewerten rechnet die Marge fremder Produzenten in die
        # eigenen Kosten - genau dadurch verdoppelten sich beim Nutzer die
        # Baukosten (42 -> 64 Mio/Stk), sobald eine Reaktions-Struktur voller
        # Zwischenprodukte dazukam. `eff()` ist dieselbe Groesse, mit der der
        # Plan auch kaufen-oder-bauen entscheidet.
        _mk = buy_price_of(tid) if _stock_pfn is None else _stock_pfn(tid)
        if _mk is not None and _mk <= 0:
            _mk = None
        try:
            _bw = eff(tid)
        except Exception:
            _bw = None
        if _bw is not None and _bw > 0:
            return min(_mk, _bw) if _mk else _bw
        if _mk is not None:
            return _mk
        if _stock_pfn is None:
            return buy_price_of(tid)
        p = _stock_pfn(tid)
        if p is not None and p > 0:
            return p
        a = adj_prices.get(tid)
        return a if (a and a > 0) else None

    def eff(tid):
        if tid in eff_memo:
            return eff_memo[tid]
        b = build_cost(tid, price_fn, recipes, marg_opts)
        p = buy_price_of(tid)
        cands = [x for x in (b, p) if x is not None]
        v = min(cands) if cands else None
        eff_memo[tid] = v
        return v

    recipe_of = {}
    depth_of = {}
    buildable = {}
    nicht_kaufbar = set()   # Items OHNE echte Sell-Order am Hub. Der Preis
                            # stammt dann aus dem ESI-Adjusted-Price - eine
                            # Schaetzung, keine Kaufoption. Wird gemeldet,
                            # damit die Rezept-Struktur es kennzeichnen kann
                            # (Nutzer, Sitzung 14: "aber mit vermerk dazu in
                            # Rezeptstruktur sollte etwas stehen").
    never_hit = set()   # Items, die NUR wegen "never_build" (Meine Blueprints -
                        # Kategorie nicht als besessen markiert) nicht gebaut
                        # werden - separat von der Blacklist (excluded) und
                        # "hat gar kein Rezept" getrackt, für eine genaue
                        # Fehlerursache in der UI statt nur "kaufen".

    def discover(tid, depth, path):
        depth_of[tid] = max(depth_of.get(tid, 0), depth)
        if tid in buildable:
            return
        bp = recipes.product_to_bp.get(tid)
        mats = recipes.bp_materials.get((bp[0], bp[1])) if bp else None
        # Die Enden eines Buendels kennen weder never_build noch Blacklist -
        # sie sind Endprodukte und werden gebaut. (Das EINE Endprodukt eines
        # normalen Plans bleibt hier bewusst wie bisher: bestehendes Verhalten
        # nicht mitveraendern.)
        _sperre = (tid in never or tid in excluded) and tid not in _enden
        # DAS BUENDEL SELBST IST NIE GESPERRT (emm1017, Blacklist-Rundlauf
        # 24.11.2026): das Gruppen-Haekchen "Komponenten" setzte die
        # Buendel-ID in `excluded` - der Plan "kaufte" dann das Buendel
        # (buy == {-1: 1}), baute nichts mehr und zeigte 2.74 statt 2.47 Mrd.
        # Das Buendel ist kein Item, nur die Klammer um die Enden.
        # EINE Bedingung fuer beides (das Buendel IST das `type_id` seines
        # Plans; eine eigene Buendel-Zeile war doppelt - Rotprobe BLIND).
        # DASSELBE FUER DAS EINE ENDPRODUKT EINES EINZELPLANS (Regel 9,
        # gemessen 24.11.2026 an der echten SDE: Acolyte II x10 mit sich
        # selbst in `excluded` -> buy == {Acolyte II: 10}, nichts gebaut).
        # Wer einen Bauplan fuer X oeffnet, will X bauen - die Blacklist
        # meint Zutaten. Nur die Blacklist: `never_build` am Endprodukt
        # bleibt, wie es war.
        if tid == type_id and tid in excluded and tid not in never:
            _sperre = False
        if bp and mats and tid not in path and depth <= maxd and tid in never \
                and tid not in excluded and tid not in _enden:
            never_hit.add(tid)
        if not bp or not mats or tid in path or depth > maxd or _sperre                 or tid in _kauf_enden:
            buildable[tid] = False
            return
        buildable[tid] = True
        recipe_of[tid] = (bp[0], bp[1], bp[2] or 1, mats)
        for m, _q in mats:
            discover(m, depth + 1, path | {tid})

    discover(type_id, 0, frozenset())

    consumers = defaultdict(int)
    for tid, ok in buildable.items():
        if ok:
            for m, _q in recipe_of[tid][3]:
                consumers[m] += 1

    demand = defaultdict(float); demand[type_id] = units
    decision = {}; build_runs = {}; surplus = {}; build_mats = {}
    # WIEVIEL STUECK dieser Plan selbst HERSTELLT (nicht Runs, sondern
    # Einheiten inkl. Ueberschuss). Gebraucht fuer die 🔒-Reservierung:
    # was ein Plan baut, liegt danach im Hangar und darf von einem
    # ANDEREN Plan nicht als freier Bestand gezaehlt werden (Nutzer-Fall
    # Sitzung 10: Composite aus eigenen Intermediates gebaut, zweiter
    # Plan verbaute es, erster Plan stand am Ende ohne da).
    # HIER exportiert statt in der UI nachgerechnet, damit die
    # Reservierung mit DENSELBEN Zahlen arbeitet, mit denen geplant
    # wurde (Arbeitsregel 9).
    build_made = {}
    buy = defaultdict(float)
    jc_total = 0.0; inv_total = 0.0
    jc_parts = {}          # Index/Tax/SCC, von _job_cost aufaddiert (parts_out)
    inv_mats = {}          # Datacores/Decryptoren, von _inv_cost gemeldet
    inv_isk = {}           # emm1603: {Item: {Material: ISK darin}}
    # JE ITEM (Multi-Bauplan, Kosten je Endprodukt): dieselben Zahlen, die
    # unten in jc_total/inv_total/mat_cost/stock_cost einfliessen - nur
    # nicht zusammengeworfen. Invariante: Summe der Werte == Gesamtwert.
    jc_items = {}; inv_items = {}; buy_cost_items = {}; stock_cost_items = {}
    jc_tax_items = {}; jc_tax_wo = {}    # Besitzer-Steuer je Item + [Struktur, Satz]
    inv_tax_items = {}; copy_tax_items = {}   # dasselbe fuer Invention / Kopieren
    queue = deque(t for t in buildable if consumers[t] == 0)
    processed = set()

    # (emm1449) s. `build_estimate`: nur wo verbrauchter Bestand ueberhaupt
    # bewertet wird (Vorgabe) und Bestand da ist.
    _lager_entscheid1449 = bool(stock) and bool(opts.get("stock_at_market", True))

    def build_estimate(tid, D):
        bp_id, activity, out_qty, mats = recipe_of[tid]
        runs = int(math.ceil(D / out_qty)) if D > 0 else 0
        me = _me_of(tid, activity, runs)
        c = 0.0; eiv = []; complete = True
        for m, base_qty in mats:
            jq = _menge(tid, activity, base_qty, runs, me)
            em = eff(m)
            if em is None:               # Material weder bau- noch bepreisbar
                complete = False
            # (emm1449) ZUTATEN, DIE SCHON IM LAGER LIEGEN, ZAEHLEN IN DER
            # ENTSCHEIDUNG SO, WIE DER PLAN SIE DANACH BUCHT. Befund der
            # Fracht-Durchsicht 15.12.2026, nachgestellt (Nutzer: "was der
            # plan kauft trotzdem das fertige teil neu ?ich hoffe nicht!"):
            # die Entscheidung rechnete JEDE Zutat mit `eff()` - dem
            # Landepreis MIT Fracht -, gebucht wird verbrauchter Bestand aber
            # mit `stock_price_of` (ohne Fracht: er liegt schon am Bau-Ort).
            # X kaufen 645 gelandet, bauen aus gekauftem M 850, aus M im
            # Lager 400 - der Plan kaufte X (6'450 statt 4'000).
            # Gedeckt gilt nur, was der Bestand NACH dem Bedarf der schon
            # entschiedenen Verbraucher noch hergibt (`demand[m]` waechst mit
            # jedem, der vor diesem Item "bauen" gesagt hat). Ohne eigene
            # Bestands-Preisfunktion ist `stock_price_of` == `eff` - dann
            # aendert sich nichts.
            _lager1449 = 0.0
            if _lager_entscheid1449 and em is not None:
                _frei1449 = (float(stock.get(m, 0) or 0)
                             - float(demand.get(m, 0.0) or 0.0))
                if _frei1449 > 1e-9:
                    _sp1449 = stock_price_of(m)
                    if _sp1449 is not None and 0 < _sp1449 < em:
                        _lager1449 = min(float(jq), _frei1449)
                        c += _lager1449 * _sp1449
            c += (jq - _lager1449) * (em or 0)
            eiv.append((m, base_qty * runs))
        if tid != BUENDEL_ID:           # das Buendel ist kein Job
            # MIT DEN STRUKTUR-WERTEN DIESES ITEMS (emm1255, Befund der
            # Durchsicht 04.12.2026, nachgestellt; Nutzer: "Ja, beheben").
            # Die ENTSCHEIDUNG bauen-oder-kaufen rief `_job_cost` ohne
            # `type_id` - sie rechnete mit Index/Steuer/Rig der Aktivitaet,
            # die BUCHUNG weiter unten mit denen des Items
            # (`jobcost_by_tid`). Steht das Item in einer teureren Struktur,
            # entschied der Plan "bauen" (billig geschaetzt) und buchte
            # dann teuer: im Testfall 13'400 statt 11'500 fuers Kaufen -
            # gegen die Zusage "nie teurer als der Kaufpreis". `build_cost`
            # und die Buchung gaben `type_id` schon mit; hier fehlte es.
            c += _job_cost(eiv, activity, out_qty, opts, type_id=tid) or 0.0
            if activity == MANUFACTURING:
                c += _inv_cost(bp_id, runs, recipes, price_fn, opts)
        # WEG A: Ruecklaeufer-Gutschrift je Run (s. build_cost, gleiche
        # Quelle recipes.unrefined) - sonst kauft der Plan X, das die Wahl
        # gerade als guenstiger befunden hat (Thulium-Hafnite-Fund).
        _uw = (getattr(recipes, "unrefined", None) or {}).get(tid)
        if _uw and runs > 0:
            c = max(0.0, c - runs * float(_uw.get("kredit_je_run") or 0.0))
        return c, runs, eiv, activity, out_qty, bp_id, complete

    while queue:
        tid = queue.popleft()
        if tid in processed or consumers[tid] > 0:
            continue
        processed.add(tid)
        if tid in excluded and not _ist_ende(tid):
            decision[tid] = "owned"          # vorhanden → raus aus dem Plan
            continue
        D = demand[tid]
        if stock and not _ist_ende(tid):
            owned = stock.get(tid, 0)
            if owned > 0:
                used = min(owned, D)
                if used > 0:
                    D -= used
                    demand[tid] = D
                    stock_used[tid] = stock_used.get(tid, 0) + used
        if D <= 1e-9:                       # nichts gebraucht → weder bauen noch kaufen
            if buildable.get(tid) and tid in recipe_of:
                for m, _q in recipe_of[tid][3]:
                    consumers[m] -= 1
                    if consumers[m] <= 0 and m not in processed:
                        queue.append(m)
            continue
        ok = buildable.get(tid, False)
        buy_price = buy_price_of(tid)
        do_build = False
        # TEIL-KAUF (emm1441): der guenstige Teil wird gekauft, der Rest in
        # GANZEN Runs gebaut - abgerundet, damit kein Ueberschuss entsteht
        # (die paar Stueck bis zum vollen Run werden mitgekauft). Nie fuer
        # ein Endprodukt, nie ohne Kaufpreis; bleibt kein ganzer Run uebrig,
        # ist es ein gewoehnlicher Kauf.
        _tk_kauf, _teil1441 = 0.0, False
        if (ok and _teil_kauf and tid in _teil_kauf and not _ist_ende(tid)
                and buy_price is not None):
            _out1441 = recipe_of[tid][2] or 1
            _rest1441 = D - min(D, _teil_kauf[tid])
            _runs1441 = int(math.floor(_rest1441 / _out1441 + 1e-9))
            if _runs1441 > 0:
                _tk_kauf = D - _runs1441 * _out1441
                if _tk_kauf < 1e-9:
                    _tk_kauf = 0.0      # alles bauen: kein Kauf-Teil
                D = float(_runs1441 * _out1441)
                demand[tid] = D
                _teil1441 = True
        if ok:
            bcost, runs, eiv, activity, out_qty, bp_id, complete = build_estimate(tid, D)
            buy_est = (buy_price * D) if buy_price is not None else None
            if _ist_ende(tid) and not (_enden_billig and tid in _enden):
                # Endprodukt wird IMMER gebaut, nie gekauft. Sonst würde bei
                # bcost > Marktpreis der Bauplan das Endprodukt „kaufen“ →
                # total_cost = Marktpreis × Menge, Baukosten/Stk konstant und
                # Gewinn exakt 0 (Sell = Baukosten). Das ist der Root-Kauf-Bug.
                do_build = True
            elif tid in _enden and not complete:
                # BUENDEL-ENDE MIT SCHALTER "KAUFEN, WENN BILLIGER", ABER
                # OHNE VOLLSTAENDIGE BAUKOSTEN (emm951, in der Fenster-
                # Simulation gefunden): die Regel darunter ("ein Material
                # ist nicht bepreisbar -> die fertige Komponente kaufen")
                # kaufte Enden schon deshalb, weil am Hub ein Material ohne
                # Preis war - der Plan wurde TEURER statt billiger (ein
                # Schiff 9,3 -> 19,6 Mrd). Der Schalter heisst "kaufen,
                # wenn BILLIGER": ohne vollstaendige Baukosten gibt es
                # keinen Vergleich, also wird gebaut - wie ohne Schalter.
                do_build = True
            elif activity == REACTION and not opts.get("build_reactions", True):
                do_build = False           # Reaktionen global auf „kaufen“
            elif not complete and buy_price is not None and not force:
                # Ein Material ist weder bau- noch bepreisbar → nicht „gratis“ bauen,
                # sondern kaufen (konsistent mit dem Rezept-Baum). ABER: bei "Alles
                # selbst bauen" (force) hat das keine Ausnahme mehr - force soll
                # wirklich ALLES bauen, was baubar ist, auch wenn irgendein tief
                # verschachteltes Unter-Material gerade keinen Preis hat (dann eben
                # mit 0 ISK für den unbepreisten Teil - besser als ein Item trotz
                # "Alles selbst bauen: AN" munter zu kaufen).
                # emm634 PRUEFTE HIER eine Ausnahme fuer "prefer_build_if_owned"
                # (ZURUECKGEBAUT, Nutzer-Bestaetigung 23.10.2026: "wenn der
                # markt das material nicht hergibt dann ist das okey und
                # diese Regel macht dann auch Sinn") - gibt der Markt ein
                # Material WIRKLICH nicht her (keine Sell-Order, kein
                # Adjusted-Price), ist "dann kaufe ich eben die fertige
                # Komponente" die richtige Antwort, nicht "bau mit einem
                # Material, das ich so oder so nicht bekomme". Der vom
                # Nutzer urspruenglich gemeldete Fall ("zu wenig
                # Rohstoffmaterial, muss nachkaufen") betrifft einen
                # Rohstoff, der am Markt SEHR WOHL einen Preis hat (nur sein
                # eigener Bestand ist knapp) - dieser Fall landet nie in
                # diesem Zweig (complete bleibt True, `eff()` findet den
                # Kaufpreis), sondern im normalen Kostenvergleich unten, der
                # "prefer_build_if_owned" schon immer respektiert. Kein Bug
                # hier gefunden - nur der echte "Markt hat es nicht"-Fall,
                # und der soll genau so bleiben.
                do_build = False
            else:
                # bauen nur, wenn es (inkl. günstigster Sub-Materialien) billiger ist -
                # ES SEI DENN "prefer_build_if_owned" ist an UND für dieses Item wurde
                # schon (mindestens teilweise) eigener Bestand verwendet (stock_used) -
                # dann bauen, ohne den Preis zu vergleichen (Reste/Kapazität, die man
                # eh schon hat, nicht künstlich liegen lassen, nur weil der Markt
                # gerade minimal billiger wäre). Bei Besitze=0 bleibt der normale
                # Kostenvergleich unverändert aktiv.
                # emm635 (Nutzer 23.10.2026: "sobald etwas in der
                # Bauschleife ist, sollte es als ''Bestand'' zaehlen"):
                # ein LAUFENDER Job zaehlt wie eigener Bestand. Das
                # Material dafuer ist im Moment des Starts aus dem Hangar
                # verschwunden - wer es jetzt noch einmal kauft, kauft es
                # zweimal. `job_angefangen` kommt aus `_bd_active_jobs_map`
                # (Bauplan-Fenster), also aus derselben Quelle wie das
                # "laeuft schon"-Kennzeichen; hier wird nichts abgeleitet.
                # emm644: DIESE HAELFTE FEHLTE auf dem Rechner des Nutzers -
                # das Fenster setzte die Option, niemand las sie, und emm635
                # war wirkungslos. aa644 pinnt jetzt BEIDE Seiten.
                _prefer_owned = bool(
                    opts.get("prefer_build_if_owned")
                    and (stock_used.get(tid, 0) > 0
                         or tid in (opts.get("job_angefangen") or ())))
                # AM HUB NICHT KAUFBAR -> BAUEN (Nutzer, Sitzung 14: "der
                # Bauplan will immer dass ich Ametat I kaufe,.. ja aber in
                # Jita gibts gar keine. Auch wenns da einen
                # durchschnitspreis jetzt gibt,.. sollte der Bauplan sich
                # dafuer entscheiden das zu bauen, weil ich koennte es ja
                # gar nicht kaufen").
                #
                # `buy_price_src` sagt, WOHER der Preis kommt: aus einer
                # echten Sell-Order am Hub - oder aus dem
                # ESI-Adjusted-Price als Rueckfall. Der Rueckfall war
                # richtig gedacht (Items ohne Marktpreis sollen nicht als
                # gratis durchgehen), er liess den Plan aber so tun, als
                # koenne man kaufen. Ein Preis, den niemand anbietet, ist
                # keine Kaufoption.
                #
                # SEIN FALL: Ametat I hat in Jita 4-4 keine einzige
                # Sell-Order (Verkaeufer nur in Obe VI, 10 Spruenge weg -
                # die filtert der Scanner korrekt weg, weil sie nicht an der
                # Hub-Station liegen). Dasselbe bei Solerium: "No orders
                # found".
                #
                # NUR WENN BAUBAR: ist das Item nicht baubar, bleibt es beim
                # Rueckfall - sonst rutschte es als gratis durch.
                # NICHT gegen `never_build`: dort steht oft, dass der Nutzer
                # die Blaupause GAR NICHT BESITZT. Ihm dann einen Job
                # einzuplanen, den er nicht starten kann, waere schlimmer
                # als der Kauf. Dieser Fall wird stattdessen GEMELDET
                # (`nicht_kaufbar`), damit er ihn vor dem Einkauf sieht.
                _fallback = buy_price_src(tid)[1] if buy_est is not None else False
                if _fallback or buy_est is None:
                    nicht_kaufbar.add(tid)
                # (emm1441) Den REST eines Teil-Kaufs entscheidet nicht
                # mehr der Flachpreis - der gilt nur fuer die guenstigste
                # Order, und die ist im Kauf-Teil schon verbraucht. Die
                # harten Regeln darueber (Reaktionen aus, Material ohne
                # Preis) gelten weiter.
                do_build = (force or _prefer_owned or buy_est is None
                            or _fallback or bcost <= buy_est or _teil1441)
        if _tk_kauf > 0:
            buy[tid] += _tk_kauf
        if _teil1441 and do_build:
            # 0 = wegen der Tiefe GANZ gebaut (kein Order war guenstiger).
            teil_kauf_aus[tid] = _tk_kauf
        if not do_build:
            decision[tid] = "buy"
            buy[tid] += D
            if ok:
                for m, _q in recipe_of[tid][3]:
                    consumers[m] -= 1
                    if consumers[m] <= 0 and m not in processed:
                        queue.append(m)
            continue
        decision[tid] = "build"
        build_runs[tid] = runs
        # EXAKTE Zutatenmengen DIESES Bau-Items (inkl. ME, je Job gerundet) -
        # exportiert als plan["build_mats"], damit die UI ("kann gebaut
        # werden") gegen DIESELBEN Zahlen prueft, mit denen hier geplant
        # wird, statt sie nachzubauen (Arbeitsregel 9). Nutzer-Ansage:
        # "es soll genau passen, ich will so guenstig wie moeglich bauen".
        build_mats[tid] = []
        made = runs * out_qty
        if made > 0:
            build_made[tid] = build_made.get(tid, 0) + int(made)
        if made - D > 0:
            surplus[tid] = made - D
        me = _me_of(tid, activity, runs)
        if _je_job:
            _roh_regel[tid] = {m: [base_qty, me]
                               for m, base_qty in recipe_of[tid][3]}
            _akt_regel[tid] = activity
        for m, base_qty in recipe_of[tid][3]:
            jq = _menge(tid, activity, base_qty, runs, me)
            build_mats[tid].append((m, jq))
            demand[m] += jq
            consumers[m] -= 1
            if consumers[m] <= 0 and m not in processed:
                queue.append(m)
        # AUFSCHLUESSELUNG (Nutzer: Index-Anteil, Facility-Tax und SCC
        # einzeln sehen): NUR an dieser Stelle mitschreiben - build_estimate
        # oben rechnet auch fuer Items, die am Ende GEKAUFT werden (reine
        # Entscheidungs-Schaetzung); dort mitzuzaehlen wuerde die Teile
        # groesser machen als die Summe.
        _wo1233 = {}                        # emm1233: Steuer + Ort dieses Jobs
        if tid != BUENDEL_ID:               # das Buendel ist kein Job
            _jc1 = _job_cost(eiv, activity, out_qty, opts,
                             parts_out=jc_parts, type_id=tid,
                             wo_out=_wo1233) or 0.0
            jc_total += _jc1
            jc_items[tid] = jc_items.get(tid, 0.0) + _jc1
            if _wo1233:
                # Invariante: Summe(job_tax_items) == job_cost_parts["tax"].
                jc_tax_items[tid] = jc_tax_items.get(tid, 0.0) + _wo1233["tax"]
                jc_tax_wo[tid] = [_wo1233["name"], _wo1233["rate"]]
            if activity == MANUFACTURING:
                _st1234 = {}
                _iv1 = _inv_cost(bp_id, runs, recipes, price_fn, opts,
                                 mats_out=inv_mats, tax_out=_st1234,
                                 kosten_out=inv_isk.setdefault(tid, {}))
                inv_total += _iv1
                inv_items[tid] = inv_items.get(tid, 0.0) + _iv1
                if _st1234.get("inv"):
                    inv_tax_items[tid] = (inv_tax_items.get(tid, 0.0)
                                          + _st1234["inv"])
                if _st1234.get("copy"):
                    copy_tax_items[tid] = (copy_tax_items.get(tid, 0.0)
                                           + _st1234["copy"])

    # INVENTION-MATERIAL (Datacores/Decryptoren) als echter Bedarf, aufgeteilt
    # in "aus dem Bestand gedeckt" und "muss gekauft werden" - genau das
    # Muster, das jedes andere Material durchlaeuft.
    # BEWUSST EIGENE SCHLUESSEL, NICHT `buy`/`stock_used`: die KOSTEN stecken
    # bereits in `inv_cost` und damit in `total_cost`. Waeren die Mengen in
    # `buy`, wuerde `mat_cost` sie ein ZWEITES Mal bepreisen und die
    # Baukosten je Stueck stiegen ohne Grund. `total_cost` bleibt deshalb
    # unveraendert - das ist die Gegenprobe fuer diesen Umbau.
    inv_buy = {}
    inv_stock_used = {}
    for _t, _q in inv_mats.items():
        # `stock` wird oben NICHT heruntergezaehlt, `stock_used` haelt fest,
        # was die Fertigung schon verbraucht hat - also hier abziehen, sonst
        # wuerde derselbe Bestand zweimal vergeben.
        _have = int(stock.get(_t, 0) or 0) - int(stock_used.get(_t, 0) or 0)
        _use = max(0, min(int(_q), _have))
        if _use:
            inv_stock_used[_t] = _use
        _rest = int(_q) - _use
        if _rest > 0:
            inv_buy[_t] = _rest
    # "STOCK COUNTS AS ALREADY PAID" GILT AUCH HIER (emm1603, Nutzer
    # 24.12.2026: "Nur wenn man den hacken setzt dass bestand als schon
    # bezahl werden soll. Wenn die datacores und Decrypotren da schon
    # liegen"). Der Haken wirkte nur auf `stock_used`; Datacores,
    # Decryptoren und Relics aus dem Lager standen weiter voll in den
    # Invention-Kosten. Jedes Material faellt mit dem Anteil heraus, den das
    # Lager deckt. Jobgebuehren bleiben. Ohne Haken aendert sich nichts.
    inv_bezahlt_items = {}
    if not opts.get("stock_at_market", True):
        for _tid1603, _isk1603 in inv_isk.items():
            _weg1603 = sum(
                _k * inv_stock_used.get(_m, 0) / inv_mats[_m]
                for _m, _k in _isk1603.items() if inv_mats.get(_m))
            if _weg1603 > 0:
                inv_bezahlt_items[_tid1603] = _weg1603
                inv_items[_tid1603] -= _weg1603
                inv_total -= _weg1603

    mat_cost = 0.0
    # Wieviel der EINGEKAUFTEN Materialkosten haengt nur am Adjusted-Price
    # (kein Angebot am Hub)? Gleiche Frage wie parts["mat_adjusted"] in
    # build_cost, hier aus DIESER Rechnung beantwortet - damit die Trefferzeile
    # des Scanners nach der genauen Nachrechnung nicht mit einem Anteil aus der
    # Schnellschaetzung danebensteht (Arbeitsregel 10).
    # NUR die Kaufseite: verbrauchter Bestand (stock_cost) wird mit
    # min(Kaufpreis, eigene Baukosten) bewertet und ist eine andere Groesse.
    mat_cost_adjusted = 0.0
    for t, q in buy.items():
        _p, _from_adj = buy_price_src(t)
        _c = (_p or 0) * q
        mat_cost += _c
        buy_cost_items[t] = _c
        if _from_adj:
            mat_cost_adjusted += _c
    # BESTAND IST NICHT GRATIS (Nutzer-Entscheid: "alles was ich habe hat
    # einmal ISK gekostet"). Frueher reduzierte vorhandenes Material nur die
    # Nachfrage und verschwand damit spurlos aus den Kosten - der Bau sah
    # dadurch billiger aus, als er ist, und der Gewinn war um den Wert des
    # verbrauchten Bestands zu hoch.
    # DIE BEGRUENDUNG IST ERSATZ, NICHT ENTGANGENER VERKAUF. Hier stand
    # frueher "Opportunitaetskosten: was hier verbaut wird, kann nicht
    # verkauft werden" - das trifft es nicht: der Nutzer verkauft
    # ausschliesslich Endprodukte, nie Zwischenprodukte. Es gibt also gar
    # keinen entgangenen Verkauf. Was der Bestand kostet, ist das, was es
    # kostet, ihn zu ERSETZEN - und zwar auf dem guenstigeren der beiden
    # offenen Wege. Genau das liefert stock_price_of() mit
    # min(Kaufpreis, eigene Baukosten); zum reinen Kaufpreis zu bewerten
    # rechnete die Marge fremder Produzenten in die eigenen Kosten (Sprung
    # 42 -> 64 Mio/Stk, sobald die Reaktions-Struktur dazukam).
    # (Ist der Frachtaufschlag aktiv, steckt er nur im Kauf-Zweig; Material,
    # das schon am Bau-Ort liegt, verursacht keine Fracht - s. _stock_pfn.)
    # opts["stock_at_market"]=False stellt das alte Verhalten wieder her.
    stock_cost = 0.0
    if opts.get("stock_at_market", True):
        stock_cost_items = {t: (stock_price_of(t) or 0) * q
                            for t, q in stock_used.items()}
        stock_cost = sum(stock_cost_items.values())
    total = mat_cost + stock_cost + jc_total + inv_total
    # DAS BUENDEL IST KEIN JOB: aus Runs, Zutaten, Herstellung und Entscheidung
    # streichen - die Endprodukte darunter bleiben als echte Jobs stehen.
    # `buendel_enden` nennt sie, damit UI und Runplaner die Stufe "Endprodukt"
    # ueber die Menge statt ueber EIN Item bestimmen koennen.
    if type_id == BUENDEL_ID:
        for _d in (build_runs, build_mats, build_made, decision, surplus, demand):
            _d.pop(BUENDEL_ID, None)
    seq = sorted(build_runs.keys(), key=lambda t: -depth_of.get(t, 0))
    build_seq = [(t, build_runs[t]) for t in seq if build_runs[t] > 0]
    # "owned" wird NUR für Blacklist-Treffer vergeben (s. oben) - daraus lässt
    # sich ableiten, welche Items in DIESEM Plan wirklich rausgefallen sind
    # (nicht nur, was auf der Blacklist STEHT, sondern was hier auch wirklich
    # gebraucht worden wäre) - für einen sichtbaren Hinweis in der UI, statt
    # dass Items einfach kommentarlos verschwinden.
    excluded_hit = {tid for tid, dec in decision.items() if dec == "owned"}
    # never_build_hit wurde nur für Items gesetzt, die TATSÄCHLICH im Baum
    # gebraucht wurden (discover() läuft nur für erreichte Items) - trotzdem
    # gegen buy/decision filtern, falls ein Item am Ende doch anders behandelt
    # wurde (z.B. Bestand hat es komplett gedeckt).
    never_build_hit = {tid for tid in never_hit if tid in buy or tid in decision}
    # Nur wenn es welche gibt - ein Plan ohne Kauf-Enden traegt den Schluessel
    # nicht und ist damit Feld fuer Feld derselbe wie vor emm950.
    _kauf_extra = ({"kauf_enden": sorted(_kauf_enden)} if _kauf_enden else {})
    # (emm1441) Ebenso: nur ein Plan MIT Teil-Kauf traegt den Schluessel.
    if teil_kauf_aus:
        _kauf_extra["teil_kauf"] = dict(teil_kauf_aus)
    if inv_bezahlt_items:                       # emm1603, nur mit dem Haken
        _kauf_extra["inv_bezahlt_items"] = inv_bezahlt_items
    return {**_kauf_extra,
            "inv_buy": inv_buy, "inv_stock_used": inv_stock_used,
            "total_cost": total, "mat_cost": mat_cost, "stock_cost": stock_cost,
            "mat_cost_adjusted": mat_cost_adjusted,
            "job_cost": jc_total,
            # Bestandteile von job_cost, ueber alle Stufen aufsummiert.
            # Invariante: index + tax + scc == job_cost (dieselbe Rechnung).
            "job_cost_parts": {k: jc_parts.get(k, 0.0)
                               for k in ("index", "tax", "scc")},
            "inv_cost": inv_total, "buy": dict(buy), "build_runs": build_runs,
            "build_made": build_made,
            "build_seq": build_seq, "surplus": surplus, "stock_used": stock_used,
            "decision": dict(decision), "build_mats": build_mats,
            "excluded_hit": excluded_hit,
            "never_build_hit": never_build_hit,
            "buendel_enden": dict(buendel_enden(recipes)) if type_id == BUENDEL_ID else {},
            # Je Item (Summe je Schluessel == job_cost / inv_cost / mat_cost /
            # stock_cost) - Eingabe fuer buendel_kosten_je_ende().
            "job_cost_items": jc_items, "inv_cost_items": inv_items,
            # Besitzer-Steuer je Item und WO sie anfaellt ([Struktur-Name,
            # Satz als Anteil]) - fuer die Details-Zeilen je Struktur
            # (emm1233).
            "job_tax_items": jc_tax_items, "job_tax_wo": jc_tax_wo,
            # Steuer der Invention- und Kopier-Jobs je Item (emm1234) - sie
            # steckt in inv_cost. Ort und Satz gelten je Aktivitaet fuer den
            # ganzen Plan (eine Invention-, eine Kopier-Struktur).
            "inv_tax_items": inv_tax_items, "copy_tax_items": copy_tax_items,
            "sci_tax_wo": {
                "invention": [str(opts.get("sci_struct_name") or ""),
                              float(opts.get("sci_facility_tax") or 0.0)],
                "copy": [str(opts.get("sci_struct_name_copy",
                                      opts.get("sci_struct_name")) or ""),
                         float((opts.get("sci_facility_tax")
                                if opts.get("sci_facility_tax_copy") is None
                                else opts.get("sci_facility_tax_copy"))
                               or 0.0)]},
            "buy_cost_items": buy_cost_items, "stock_cost_items": stock_cost_items,
            # NUR die Items, die am Ende auch wirklich im Plan stehen -
            # sonst meldete die Anzeige Positionen, die gar nicht vorkommen.
            "nicht_kaufbar": {t for t in nicht_kaufbar
                              if t in buy or t in decision},
            # (emm1185) NUR wenn je Job gerechnet wurde: Basis + ME je
            # Zutat, damit Restbedarf & Co. denselben Weg gehen koennen.
            # Runs je Kopie nur fuer die Items DIESES Plans (der Besitz
            # aller Blaupausen gehoert nicht in jeden Schnappschuss).
            **({"mengen_regel": {
                "je_job": dict(_je_job, runs_cap={
                    _t: _m for _t, _m in
                    (_je_job.get("runs_cap") or {}).items()
                    if _t in build_runs},
                    **({"auch_slots": [
                        _t for _t in _je_job["auch_slots"] if _t in build_runs]}
                       if _je_job.get("auch_slots") else {})),
                "roh": _roh_regel, "akt": _akt_regel}} if _je_job else {})}



def buy_cost(sell_orders, qty):
    """Cost of buying `qty` units immediately from the sell-order book, cheapest
    first (the price you actually pay rises as you eat up the cheap orders).
    sell_orders: list of (price, volume_remaining) \u2013 wie von
    esi.fetch_type_orders(...)['sell']. Returns (cost, bought_qty). Wenn qty
    das verf\u00fcgbare Volumen \u00fcbersteigt, ist bought_qty < qty (der Rest ist am
    Hub nicht sofort kaufbar \u2013 man m\u00fcsste eine eigene Buy-Order stellen)."""
    orders = sorted(sell_orders or [], key=lambda x: x[0])   # cheapest first
    cost = 0.0
    bought = 0
    for price, avail in orders:
        if bought >= qty:
            break
        take = int(min(avail, qty - bought))
        if take < 1:
            continue
        cost += take * price
        bought += take
    return cost, bought


def refine_plan_with_ladder(plan, orderbooks, price_fn=None):
    """Verfeinert plan["buy"] (type_id -> Menge) mit ECHTEN Orderbuch-Preisen
    statt dem flachen price_fn-Wert, den production_plan() sonst nutzt.
    orderbooks: {type_id: [(price, qty), ...]} \u2013 die 'sell'-Liste aus
    esi.fetch_type_orders() je ben\u00f6tigtem Material (separater Live-Abruf pro
    Material \u2013 die SDE/der Markt-Scan-Cache haben keine echte Orderbuch-Tiefe).
    price_fn (optional): dieselbe Preisfunktion, die production_plan() f\u00fcr den
    Flachpreis nutzte \u2013 f\u00fcr den Zeilen-Vergleich Flach vs. Orderbuch je Material.
    Returns {"total_cost", "flat_cost", "delta", "delta_pct", "rows": [
    {type_id, qty, flat_unit, flat_line_cost, ladder_unit, ladder_cost, bought,
    short, has_orderbook}]} sortiert nach absoluter Kostenabweichung (die
    auff\u00e4lligsten Materialien zuerst)."""
    buy = kauf_zu_bezahlen(plan)                                # emm1603
    flat_cost = float(plan.get("total_cost", 0.0))
    rows = []
    ladder_total = 0.0
    # MATERIALIEN OHNE ORDERBUCH GEHEN ZUM FLACHPREIS IN DIE SUMME
    # (emm842). Vorher gingen sie mit 0 hinein - und steckten zugleich
    # VOLL in flat_cost. Beim Nutzer (Ishtar an einem Nullsec-Hub, das
    # Moon-Goo ohne einzige Order) stand darum "Total markup -34.8 %
    # (-35'145'192 ISK)": eine Ersparnis, die in Wahrheit ein Loch war -
    # die beruhigende Richtung, also die gefaehrliche (Arbeitsregel 3).
    # Kaufen muss man diese Materialien ja trotzdem, irgendwo; der
    # Flachpreis ist die beste bekannte Schaetzung dafuer. GENAU SO
    # macht es die Schwesterfunktion ladder_cost_curve seit jeher
    # (ihr price_fn-Fallback) - diese hier hatte den Fallback nicht.
    # Die ZEILE des Materials bleibt unveraendert ehrlich ("ladder_cost"
    # NaN, has_orderbook False -> "No order book" im Fenster); nur die
    # SUMME rechnet ihn mit und weist ihn getrennt aus, damit die
    # Kopfzeile sagen kann, welcher Anteil NICHT vom Orderbuch kommt.
    no_book_cost = 0.0
    no_book_n = 0
    unpriced_n = 0
    for tid, qty in buy.items():
        q = int(round(qty))
        if q < 1:
            continue
        ob = orderbooks.get(tid) or []
        flat_unit = float(price_fn(tid)) if (price_fn and price_fn(tid) is not None) else None
        ladder_c, bought = buy_cost(ob, q)
        short = q - bought
        if short > 0 and ob:
            # Rest ist am Hub gerade nicht in dieser Menge kaufbar -> teuersten
            # bekannten Preis als konservative Sch\u00e4tzung f\u00fcr den Rest ansetzen,
            # damit "kein Orderbuch" nicht faelschlich wie "gratis" aussieht.
            worst = max(p for p, _v in ob)
            ladder_c += short * worst
        elif short > 0:
            ladder_c = float("nan")   # kein Orderbuch da -> nicht sch\u00e4tzbar
            if flat_unit is not None:
                no_book_cost += q * flat_unit
                no_book_n += 1
            else:
                # Weder Orderbuch noch Flachpreis: die Summe ist dann
                # UNVOLLSTAENDIG, und das muss der Aufrufer sagen koennen.
                unpriced_n += 1
        ladder_total += ladder_c if ladder_c == ladder_c else 0.0  # NaN-sicher
        rows.append({"type_id": tid, "qty": q, "ladder_cost": ladder_c,
                     "ladder_unit": (ladder_c / q) if (q and ladder_c == ladder_c) else None,
                     "flat_unit": flat_unit,
                     "flat_line_cost": (flat_unit * q) if flat_unit is not None else None,
                     "bought": bought, "short": max(0, short),
                     "has_orderbook": bool(ob)})
    # nicht in der Kaufliste bepreiste Anteile (Job-Kosten, Invention, Endprodukt-
    # eigener Bau) bleiben vom flachen Plan \u00fcbernommen \u2013 nur der reine
    # Material-Einkauf wird durch die Ladder-Summe ersetzt.
    other_cost = flat_cost - float(plan.get("mat_cost", flat_cost))
    total_cost = ladder_total + no_book_cost + other_cost
    rows.sort(key=lambda r: r["ladder_cost"] if r["ladder_cost"] == r["ladder_cost"]
              else -1.0, reverse=True)
    # DAS DELTA IST JETZT FAIR: die Materialien ohne Orderbuch stehen
    # auf BEIDEN Seiten zum Flachpreis und heben sich weg - uebrig
    # bleibt der echte Orderbuch-Aufschlag der kaufbaren Materialien.
    delta = total_cost - flat_cost
    return {"total_cost": total_cost, "flat_cost": flat_cost, "delta": delta,
           "delta_pct": (delta / flat_cost * 100.0) if flat_cost else 0.0,
           "no_book_cost": no_book_cost, "no_book_n": no_book_n,
           "unpriced_n": unpriced_n,
           "rows": rows}


def kauf_zu_bezahlen(plan):
    """{type_id: Menge} der Einkaufsliste, die noch GELD KOSTET (emm1603).

    `plan["buy"]` nennt beim Erz auch, was schon im Hangar liegt (die
    Einkaufsliste zieht es spaeter ab). Mit dem Haken "Stock counts as
    already paid" steht dieser Teil in `plan["buy_bezahlt"]`: er kostet weder
    Material noch Fracht. EINE Stelle fuer alle, die aus der Kaufmenge ISK
    oder m3 machen. Ohne Haken: genau `plan["buy"]`. Rein."""
    buy = (plan or {}).get("buy") or {}
    weg = {int(k): v for k, v in
           ((plan or {}).get("buy_bezahlt") or {}).items()}
    if not weg:
        return buy
    aus = {t: q - weg.get(int(t), 0) for t, q in buy.items()}
    return {t: q for t, q in aus.items() if q > 0}


def erz_liegt_da(plan):
    """{type_id: Menge} Erz auf `plan["buy"]`, das schon im Hangar liegt
    (emm1615) - mit oder ohne Haken "Stock counts as already paid". Rein."""
    aus = {}
    for feld in ("buy_bezahlt", "buy_liegt_da"):
        for k, v in ((plan or {}).get(feld) or {}).items():
            aus[int(k)] = max(aus.get(int(k), 0), v)
    return aus


def kauf_zu_fahren(plan):
    """{type_id: Menge} der Einkaufsliste, die noch GEFAHREN wird (emm1615):
    ohne das Erz, das schon im Hangar liegt.

    GEMESSEN (Multi-Plan, 300 ISK/m3, Haken aus, alles Erz im Hangar): die
    Frachtzeile rechnete 393'673 m3, die Einkaufsliste 228'502. Was das Erz
    WERT ist, entscheidet weiter `kauf_zu_bezahlen`. Rein."""
    buy = (plan or {}).get("buy") or {}
    weg = erz_liegt_da(plan)
    if not weg:
        return buy
    aus = {t: q - weg.get(int(t), 0) for t, q in buy.items()}
    return {t: q for t, q in aus.items() if q > 0}


def plan_mit_markttiefe(plan, orderbooks, price_fn=None, avg_fn=None):
    """DIE MARKTTIEFE IM PLAN SELBST (emm1432).

    Nutzer 14.12.2026, an vier Zahlen fuer dieselbe Einkaufsliste: "nicht mal
    der Bauplan zeigt die richtigen Material kosten an. Die Materialkosten
    sind desshalb hoeher weil wir uns sehr tief in die Orderbuecher kaufen.
    Merkt denn Moma das nicht ?" - und: "kauft man von Sell orderen direkt
    muss Ordertiefe beachtet werden". Gemessen: der Plan rechnete jedes
    Kauf-Material mit EINEM Preis (bester Sell x Menge); bei 135'150 Inferno
    XL Torpedo waren das 8'527 statt im Schnitt 11'242 je Stueck - 367 Mio
    zu wenig Material, entsprechend zu viel Gewinn.

    `plan` = Ergebnis von `production_plan`, `orderbooks` = {type_id:
    [(preis, menge), ...]} (Sell-Seite am Kauf-Hub), `price_fn` = der ROHE
    Flachpreis, mit dem verglichen wird. Je Kauf-Material MIT Buch und MIT
    Flachpreis: Kosten ueber die Tiefe (`ladder_detail_for_buy`, dieselbe
    Rechnung wie "Order-book exact") minus Menge x Flachpreis = Zuschlag.
    Der Zuschlag wandert in `buy_cost_items[tid]`, `mat_cost` und
    `total_cost` - alles, was den Plan liest (Kosten je Endprodukt,
    Einfrieren, Plan-Karten, Baukosten als Einkaufspreis), sieht damit
    dieselbe Zahl. Fracht-im-Preis bleibt, wie sie war (der Zuschlag ist
    eine Differenz roher Preise).

    -> der Plan selbst (unveraendert), wenn nichts zu aendern ist oder er
    die Tiefe schon traegt; sonst eine KOPIE mit `tiefe` = {"mehr": Summe
    der Zuschlaege, "items": {tid: Zuschlag}}. BAUEN-ODER-KAUFEN ist davon
    unberuehrt (entscheidet weiter am Flachpreis). Rein."""
    if not plan or plan.get("tiefe") is not None:
        return plan
    buy = kauf_zu_bezahlen(plan)                                # emm1603
    posten = dict(plan.get("buy_cost_items") or {})
    mehr, je = 0.0, {}
    for tid, need in buy.items():
        ob = (orderbooks or {}).get(tid) or []
        if not ob:
            continue
        need_i = int(round(need))
        if need_i < 1:
            continue
        flach = price_fn(tid) if price_fn else None
        if flach is None:
            continue
        tief = ladder_detail_for_buy({tid: need}, {tid: ob}, price_fn,
                                     avg_fn)["mat_cost"]
        zus = float(tief) - need_i * float(flach)
        if abs(zus) < 0.005:
            continue
        posten[tid] = float(posten.get(tid, 0.0) or 0.0) + zus
        je[tid] = zus
        mehr += zus
    if not je:
        return plan
    neu = dict(plan)
    neu["buy_cost_items"] = posten
    neu["mat_cost"] = float(plan.get("mat_cost") or 0.0) + mehr
    neu["total_cost"] = float(plan.get("total_cost") or 0.0) + mehr
    neu["tiefe"] = {"mehr": mehr, "items": je}
    return neu


def ladder_cost_curve(qtys, plan_fn, orderbook_fn, price_fn=None,
                      parallel=0):
    """Echte, orderbuch-basierte Baukosten \u00fcber mehrere Baumengen hinweg \u2013
    Ersatz f\u00fcr den Flachpreis-Materialeinkauf, den production_plan() sonst
    nutzt. Beantwortet: "ab welcher Baumenge wird der MATERIAL-EINKAUF am
    Markt so teuer (weil die billigen Sell-Orders aufgebraucht sind), dass
    sich das Bauen nicht mehr lohnt" \u2013 UNABH\u00c4NGIG vom Verkaufspreis des
    Endprodukts (der bleibt beim Aufrufer flach/fix, siehe Bauplan-Dialog).

    Anders als production_plan() (ein Preis pro Material, egal wie viel man
    kauft) l\u00e4uft diese Funktion pro Menge das Sell-Order-Buch JEDES ben\u00f6tigten
    Materials herunter (buy_cost()): je mehr man von einem Material braucht,
    desto teurer wird der Durchschnittspreis, weil billige Orders zuerst
    verbraucht werden.

    plan_fn(qty) -> production_plan()-Ergebnis f\u00fcr GENAU diese St\u00fcckzahl.
        Der Aufrufer bindet type_id/price_fn/recipes/opts vorher ein (z. B.
        via functools.partial oder lambda) \u2013 diese Funktion selbst kennt
        weder Recipes noch die SDE, damit sie ohne echte Bauplan-Daten
        (Mock plan_fn) testbar ist.
    orderbook_fn(type_id) -> [(price, qty_remaining), ...] Sell-Orders am
        gew\u00e4hlten Einkaufs-Hub. Wird PRO MATERIAL GENAU EINMAL aufgerufen und
        f\u00fcr ALLE qtys wiederverwendet \u2013 das Orderbuch selbst \u00e4ndert sich
        zum Berechnungszeitpunkt nicht zwischen den Kurvenpunkten, nur die
        BEN\u00d6TIGTE Menge \u00e4ndert sich. Das h\u00e4lt die Zahl der Live-Abrufe klein,
        selbst wenn die Kurve viele Mengen-Stufen hat.
    price_fn(type_id) -> Flachpreis, NUR als Fallback f\u00fcr Materialien OHNE
        Sell-Orders am Hub (sonst w\u00fcrde so ein Material f\u00e4lschlich "gratis").

    Returns [{"qty", "total_cost", "mat_cost_ladder", "job_cost", "inv_cost",
              "cost_unit", "short_materials"}] sortiert nach qty aufsteigend.
    "short_materials": [{"type_id", "needed", "available", "short"}] \u2013 NICHT
    leer, sobald das Orderbuch f\u00fcr ein Material bei dieser St\u00fcckzahl nicht
    mehr genug Volumen hat (der fehlende Rest wird konservativ zum teuersten
    bekannten Orderbuch-Preis gesch\u00e4tzt, oder zum Flachpreis als letzter
    Fallback) \u2013 das ist der eigentliche Fingerzeig auf "hier wird der Markt
    zu d\u00fcnn f\u00fcr diese Menge"."""
    all_qtys = sorted(set(int(q) for q in (qtys or []) if q and q >= 1))
    if not all_qtys:
        return []
    ref_qty = all_qtys[-1]
    ref_plan = plan_fn(ref_qty)
    material_ids = set((ref_plan.get("buy") or {}).keys())
    orderbooks = {}

    def _buch(tid):
        try:
            return orderbook_fn(tid) or []
        except Exception:
            return []
    if parallel and int(parallel) > 1 and len(material_ids) > 1:
        # (emm1432) `parallel` Abrufe gleichzeitig: seit der Bauplan die
        # Buecher bei JEDEM Oeffnen holt, zaehlt die Wartezeit - jedes
        # Material bleibt GENAU EINMAL abgefragt.
        from concurrent.futures import ThreadPoolExecutor
        _ids = sorted(material_ids)
        with ThreadPoolExecutor(max_workers=int(parallel)) as _ex:
            for _tid, _ob in zip(_ids, _ex.map(_buch, _ids)):
                orderbooks[_tid] = _ob
    else:
        for tid in material_ids:
            orderbooks[tid] = _buch(tid)

    out = []
    for q in all_qtys:
        plan = ref_plan if q == ref_qty else plan_fn(q)
        buy = kauf_zu_bezahlen(plan)                            # emm1603
        mat_cost = 0.0
        shorts = []
        for tid, need in buy.items():
            need_i = int(round(need))
            if need_i < 1:
                continue
            ob = orderbooks.get(tid)
            if ob is None:
                # Material taucht bei dieser Menge neu auf (selten \u2013 z. B.
                # wenn sich eine Bau/Kauf-Entscheidung mit der Stückzahl
                # \u00e4ndert): nachtr\u00e4glich abrufen statt ihn zu \u00fcbergehen.
                try:
                    ob = orderbook_fn(tid) or []
                except Exception:
                    ob = []
                orderbooks[tid] = ob
            ladder_c, bought = buy_cost(ob, need_i)
            short = need_i - bought
            if short > 0:
                if ob:
                    worst = max(p for p, _v in ob)
                    ladder_c += short * worst
                elif price_fn:
                    flat = price_fn(tid)
                    if flat is not None:
                        ladder_c += short * flat
                shorts.append({"type_id": tid, "needed": need_i,
                               "available": bought, "short": short})
            mat_cost += ladder_c
        job_cost = float(plan.get("job_cost", 0.0))
        inv_cost = float(plan.get("inv_cost", 0.0))
        total = mat_cost + job_cost + inv_cost
        out.append({"qty": q, "total_cost": total, "mat_cost_ladder": mat_cost,
                    "job_cost": job_cost, "inv_cost": inv_cost,
                    "cost_unit": (total / q) if q else 0.0,
                    "short_materials": shorts, "buy": dict(buy),
                    "_orderbooks": orderbooks})
    return out


def optimiser_nebenkosten(plan, volumen, satz=0.0, cap=0.0, min_vol=0.0,
                          pauschale=0.0, fahrt=0.0, zusatz=0.0,
                          menge_fn=None):
    """WAS DER OPTIMISER NEBEN DEM EINKAUF ZAHLT (emm1621).

    `ladder_cost_curve` kennt Material, Jobs und Invention - der Bauplan
    rechnet dazu den Lagerwert (`stock_cost`, 0 mit "Stock counts as already
    paid") und die Fracht. GEMESSEN an 474 Thrasher mit 90 % im Lager: der
    Optimiser nannte 154'319 ISK je Stueck statt 1'126'791 und empfahl 5'000
    statt 474; mit 1'000 ISK/m3 zeigte er +155'190 Gewinn je Stueck, der Plan
    -802'740.

    `volumen` = {type_id: m3}, `menge_fn` = Einkaufspuffer des Plans. Fracht
    wie im Fenster: Satz je m3 auf das, was gefahren wird (`kauf_zu_fahren`),
    Mindestpauschale je Fuhre (`fracht_fuhren`), "Own trip" einmal, dazu die
    Zusatzkosten des Plans. -> {"lager", "fracht", "zusatz", "summe",
    "volumen"}. Rein."""
    mf = menge_fn or (lambda q: q)
    v = sum(float((volumen or {}).get(t) or 0.0) * float(mf(q) or 0)
            for t, q in kauf_zu_fahren(plan).items())
    fracht = v * float(satz or 0.0)
    if v > 0:
        fracht += float(fahrt or 0.0)
        if float(satz or 0.0) > 0:
            fracht += float(fracht_fuhren(v, satz, cap, min_vol,
                                          pauschale)["zuschlag"])
    lager = float((plan or {}).get("stock_cost") or 0.0)
    return {"lager": lager, "fracht": fracht, "zusatz": float(zusatz or 0.0),
            "summe": lager + fracht + float(zusatz or 0.0), "volumen": v}


def teilkauf_menge(orderbook, bedarf, grenze, aufschlag=0.0):
    """Wie viele Stueck lohnt es zu KAUFEN, bevor der Eigenbau guenstiger
    ist? (emm1441, rein.)

    `orderbook` = [(preis, menge), ...] der Sell-Seite, `grenze` = was ein
    selbst gebautes Stueck kostet, `aufschlag` = was je gekauftem Stueck
    noch dazukommt (Fracht im Preis). Gezaehlt werden alle Orders, deren
    Preis + Aufschlag UNTER der Grenze liegt - guenstigste zuerst,
    hoechstens `bedarf`. Bei Gleichstand wird gebaut (wie der Plan:
    `bcost <= buy_est`).

    -> int. Ohne Grenze (None) oder ohne Buch: der ganze Bedarf (dann
    aendert sich nichts)."""
    need = int(round(bedarf or 0))
    if need < 1:
        return 0
    if grenze is None or not orderbook:
        return need
    q = 0
    for preis, menge in sorted(((float(a), float(b)) for a, b in orderbook),
                               key=lambda x: x[0]):
        if preis + float(aufschlag or 0.0) >= float(grenze):
            break
        q += int(menge)
        if q >= need:
            return need
    return max(0, min(need, q))


# Wie viele Kauf-Materialien eines Plans hoechstens auf Teil-Kauf geprueft
# werden (die mit dem groessten Tiefe-Zuschlag zuerst). Jede Pruefung
# rechnet den ganzen Plan einmal neu.
TEILKAUF_MAX_ITEMS = 6
# (emm1443) Zutaten eines Versuchs, die im selben Versuch mitgeteilt werden,
# und die Obergrenze aller Plan-Laeufe einer Pruefung (je Lauf wenige ms).
TEILKAUF_MAX_KINDER = 3
TEILKAUF_MAX_LAEUFE = 16


def plan_mit_teilkauf(plan, kette_fn, orderbooks, bau_fn, aufschlag_fn=None,
                      max_items=TEILKAUF_MAX_ITEMS, sperre=None, out_fn=None):
    """BAUEN ODER KAUFEN MIT DER MARKTTIEFE ENTSCHEIDEN - AUCH TEILS/TEILS
    (emm1441).

    Nutzer 14.12.2026: "aber wenn ich mich so Tief in die orderbuecher
    fresse, waere es doch besser der Bauplan entscheidet bauen statt kaufen
    vorallem bei inferno XL Torpedo" und "der Bauplan darf dann auch teils/
    teils machen also einen Teil kaufen einen teil selber bauen ab der
    stelle wo es sich lohnt". GEMESSEN an seinem Plan: `production_plan`
    entscheidet am Flachpreis (8'527 - eine einzige Order), bezahlt wurden
    ueber die Tiefe im Schnitt 11'377; der Eigenbau liegt dazwischen.

    `plan`      = Plan MIT Tiefe (`plan_mit_markttiefe`).
    `kette_fn`  = caps -> derselbe Plan mit `opts["teil_kauf"] = caps`,
                  durch DIESELBE Rechenkette und wieder mit Tiefe (None =
                  nicht rechenbar).
    `bau_fn`    = tid -> Baukosten je Stueck (`build_cost`, mit derselben
                  Preisfunktion wie der Plan) oder None.
    `aufschlag_fn` = tid -> Fracht je gekauftem Stueck (0 ohne).

    Je Kauf-Material mit Tiefe-Zuschlag (groesster zuerst): Kaufmenge aus
    dem Buch (`teilkauf_menge`), Plan damit neu rechnen, und NUR
    UEBERNEHMEN, WENN DIE GESAMTKOSTEN WIRKLICH SINKEN - beide Plaene mit
    Tiefe, dieselbe Zahl, die der Kopf zeigt. Damit kann der Plan durch
    diese Funktion nie teurer werden als ohne sie. Bekannte Grenze: die
    Baukosten der Grenze kennen die Tiefe der Zutaten nicht - der
    Gesamtvergleich faengt das auf, findet aber nicht immer die allerbeste
    Aufteilung.

    AUCH GEBAUTE TEILE (emm1450, Nutzer 15.12.2026: "ich will doch so
    guenstig wie moeglich bauen ... Das muss ueberall verglichen werden mit
    jedem ITem/Mineral ERz whatever"). GEMESSEN an seinem Plan: seit die
    Entscheidung Zutaten im Lager ohne Fracht rechnet (emm1449), baute der
    Plan alle 135'150 Inferno XL Torpedo selbst - die 9'350 Orders unter den
    Baukosten wurden nicht mehr geprueft, weil hier nur GEKAUFTE Materialien
    Kandidaten waren. Jetzt wird auch ein GEBAUTES Teil versucht, wenn
      * Orders im Buch unter seinen Baukosten liegen (dieselbe Grenze wie
        oben), oder
      * sein letzter Run nur angebrochen gebraucht wird und die fehlenden
        Stueck zu kaufen guenstiger ist als ein ganzer Run -
    wieder NUR UEBERNOMMEN, WENN DIE GESAMTKOSTEN SINKEN. Und umgekehrt
    ein GEKAUFTES Teil, dessen Bau je Stueck guenstiger waere und das nur
    wegen des angebrochenen letzten Runs gekauft wird: volle Runs bauen,
    den Rest kaufen (`out_fn` = tid -> Stueck je Run; ohne sie entfaellt
    dieser Versuch). `sperre` = Teile, die nie geteilt werden (Endprodukte;
    was der Nutzer per "Use what you have" oder "always build" erzwungen
    oder per Blacklist vom Bauen ausgenommen hat).

    -> der uebernommene Plan (traegt `teil_kauf` = {tid: gekaufter Teil}
    und `teil_kauf_spart` = Ersparnis gegen den Plan ohne) oder `plan`
    selbst. Rein."""
    if not plan or not kette_fn:
        return plan
    try:
        plan.get("tiefe")
    except AttributeError:
        return plan
    sperre = {int(_x) for _x in (sperre or ())}
    _bau_memo = {}

    def _bau(tid):
        if tid not in _bau_memo:
            try:
                _bau_memo[tid] = bau_fn(tid) if bau_fn else None
            except Exception:
                _bau_memo[tid] = None
        return _bau_memo[tid]

    def _auf(tid):
        try:
            return float(aufschlag_fn(tid) if aufschlag_fn else 0.0)
        except Exception:
            return 0.0

    def _gebaut_wahl(pl, tid):
        """Fuer ein GEBAUTES Teil: (geschaetzte Ersparnis, Kaufmenge) oder
        None. Kaufmenge = die Orders unter den Baukosten; 0 = nur die
        Stueck des angebrochenen letzten Runs kaufen."""
        runs = int((pl.get("build_runs") or {}).get(tid) or 0)
        made = float((pl.get("build_made") or {}).get(tid) or 0)
        if runs < 1 or made <= 0:
            return None
        ueber = float((pl.get("surplus") or {}).get(tid) or 0)
        need = int(round(made - ueber))
        ob = (orderbooks or {}).get(tid) or []
        grenze = _bau(tid)
        if need < 1 or not ob or grenze is None or grenze <= 0:
            return None
        auf = _auf(tid)
        buch = sorted(((float(a), float(b)) for a, b in ob),
                      key=lambda x: x[0])
        q = teilkauf_menge(buch, need, grenze, auf)
        # WAS DAS LAGER DECKT, WIRD NICHT GEKAUFT: `grenze` sind die
        # Baukosten aus GEKAUFTEN Zutaten. Die Runs, deren Zutaten im
        # Lager liegen, sind guenstiger - gekauft wird hoechstens der
        # Teil, den das Lager nicht deckt (Schaetzung aus `stock_used`
        # und `build_mats`; das Urteil faellt der Gesamtvergleich).
        _su = pl.get("stock_used") or {}
        _kf = pl.get("buy") or {}
        _anteil = 1.0
        for _eintrag in ((pl.get("build_mats") or {}).get(tid) or ()):
            try:
                _m, _mq = _eintrag[0], float(_eintrag[1] or 0)
            except (TypeError, ValueError, IndexError):
                continue
            if _mq <= 0:
                continue
            if _m in _su:
                _anteil = min(_anteil, float(_su[_m] or 0) / _mq)
            elif _m in _kf:
                _anteil = 0.0
        _gedeckt = int(math.floor(max(0.0, _anteil) * runs + 1e-9)
                       * (made / runs))
        q = min(q, max(0, need - _gedeckt))
        spar = 0.0
        if q > 0:
            rest = q
            for preis, menge in buch:
                n = min(rest, int(menge))
                spar += n * (grenze - preis - auf)
                rest -= n
                if rest <= 0:
                    break
        elif ueber > 0:
            # nur der angebrochene Run: die fehlenden Stueck kaufen statt
            # einen ganzen Run zu bauen
            out = made / runs
            stueck = int(round(need - math.floor(need / out + 1e-9) * out))
            if stueck < 1:
                return None
            kosten, rest = 0.0, stueck
            for preis, menge in buch:
                n = min(rest, int(menge))
                kosten += n * (preis + auf)
                rest -= n
                if rest <= 0:
                    break
            if rest > 0:
                return None
            spar = out * grenze - kosten
        if spar <= 0.5:
            return None
        return spar, min(q, need)

    def _rest_wahl(pl, tid):
        """Fuer ein GEKAUFTES Teil ohne guenstigere Orders: lohnt es, die
        vollen Runs zu bauen und nur den Rest zu kaufen? -> geschaetzte
        Ersparnis oder None."""
        if out_fn is None:
            return None
        ob = (orderbooks or {}).get(tid) or []
        grenze = _bau(tid)
        if not ob or grenze is None or grenze <= 0:
            return None
        try:
            out = float(out_fn(tid) or 0)
        except Exception:
            return None
        need = float((pl.get("buy") or {}).get(tid) or 0)
        if out <= 0 or need < out:
            return None
        p0 = min(float(a) for a, _b in ob) + _auf(tid)
        if p0 <= grenze:
            return None             # kaufen ist je Stueck nicht teurer
        spar = math.floor(need / out + 1e-9) * out * (p0 - grenze)
        return spar if spar > 0.5 else None

    def _alle_kandidaten(pl, aus):
        """[(Art, tid)] - Art 0 = gekauft mit Tiefe-Zuschlag, 1 = gebaut
        mit guenstigeren Orders / angebrochenem Run, 2 = gekauft, volle
        Runs bauen. Die groesste geschaetzte Ersparnis zuerst."""
        zus = dict((pl.get("tiefe") or {}).get("items") or {})
        tk = pl.get("teil_kauf") or {}
        gef = []
        erste = set()
        for t in _kandidaten(pl, aus):
            if t in sperre:
                continue
            erste.add(t)
            gef.append((float(zus.get(t) or 0), 0, t))
        for t in (pl.get("build_runs") or {}):
            if t in aus or t in sperre or t in tk:
                continue
            w = _gebaut_wahl(pl, t)
            if w:
                gef.append((w[0], 1, t))
        dec = pl.get("decision") or {}
        for t in (pl.get("buy") or {}):
            if (t in aus or t in sperre or t in tk or t in erste
                    or dec.get(t) != "buy"):
                continue
            w = _rest_wahl(pl, t)
            if w:
                gef.append((w, 2, t))
        return [(a, t) for _s, a, t in
                sorted(gef, key=lambda x: (-x[0], x[2]))]

    def _kandidaten(pl, aus):
        """Kauf-Materialien von `pl` mit Tiefe-Zuschlag, groesster zuerst."""
        zus = dict((pl.get("tiefe") or {}).get("items") or {})
        dec = pl.get("decision") or {}
        buy = pl.get("buy") or {}
        return sorted((t for t, z in zus.items()
                       if (z or 0) > 0 and dec.get(t) == "buy" and buy.get(t)
                       and t not in aus),
                      key=lambda t: (-zus[t], t))

    def _kaufmenge(pl, tid):
        """Wie viel von `tid` zu kaufen lohnt - None = alles (kein Versuch)."""
        ob = (orderbooks or {}).get(tid) or []
        if not ob:
            return None
        try:
            grenze = bau_fn(tid) if bau_fn else None
        except Exception:
            grenze = None
        if grenze is None or grenze <= 0:
            return None
        need = int(round((pl.get("buy") or {}).get(tid) or 0))
        q = teilkauf_menge(ob, need, grenze,
                           (aufschlag_fn(tid) if aufschlag_fn else 0.0))
        return None if q >= need else q

    laeufe = [0]

    def _rechne(caps):
        if laeufe[0] >= TEILKAUF_MAX_LAEUFE:
            return None
        laeufe[0] += 1
        try:
            return kette_fn(caps)
        except Exception:
            return None

    def _kosten(pl):
        return float(pl["total_cost"])

    best, caps = plan, {}
    versucht = set()
    _versuche1450 = 0
    while _versuche1450 < max(0, int(max_items)):
        # (emm1443) Kandidaten aus dem BESTEN Plan bisher, nicht nur aus dem
        # Ausgangsplan: was ein angenommener Teil-Kauf neu einkauft, kann
        # selbst tief im Buch stehen.
        # (emm1450) Alle drei Arten (`_alle_kandidaten`), die groesste
        # geschaetzte Ersparnis zuerst. Gezaehlt werden nur echte
        # Versuche - ein Rohstoff ohne Rezept verbraucht keinen mehr.
        kand = _alle_kandidaten(best, versucht)
        if not kand:
            break
        _art1450, tid = kand[0]
        versucht.add(tid)
        if _art1450 == 1:
            _w1450 = _gebaut_wahl(best, tid)
            q = _w1450[1] if _w1450 else None
        elif _art1450 == 2:
            q = 0
        else:
            q = _kaufmenge(best, tid)
        if q is None:
            continue
        _versuche1450 += 1
        versuch = dict(caps)
        versuch[tid] = q
        neu = _rechne(versuch)
        if not neu or tid not in (neu.get("teil_kauf") or {}):
            continue                     # der Plan hat nicht geteilt
        # DIE KETTE (emm1443, gemessen): das selbst gebaute Teil braucht
        # Zutaten, die der Plan vorher gar nicht kaufte. Stehen DIE tief im
        # Buch, sah der Versuch teurer aus als der Ausgangsplan und wurde
        # verworfen (18'700 blieb stehen, 9'650 waren moeglich). Deshalb
        # VOR dem Urteil: die Zutaten, deren Kaufmenge durch den Versuch
        # gewachsen ist, im selben Versuch mitteilen.
        _vor = best.get("buy") or {}
        kinder = [k for k in _kandidaten(neu, set(versuch))
                  if float((neu.get("buy") or {}).get(k) or 0)
                  > float(_vor.get(k) or 0) + 1e-9]
        for kind in kinder[:TEILKAUF_MAX_KINDER]:
            qk = _kaufmenge(neu, kind)
            if qk is None:
                continue
            v2 = dict(versuch)
            v2[kind] = qk
            n2 = _rechne(v2)
            try:
                if (n2 and kind in (n2.get("teil_kauf") or {})
                        and _kosten(n2) < _kosten(neu) - 0.5):
                    neu, versuch = n2, v2
            except (KeyError, TypeError, ValueError):
                continue
        try:
            if _kosten(neu) < _kosten(best) - 0.5:
                best, caps = neu, versuch
        except (KeyError, TypeError, ValueError):
            continue
    if best is plan:
        return plan
    best = dict(best)
    best.setdefault("teil_kauf", {})
    best["teil_kauf_spart"] = float(plan["total_cost"]) - float(best["total_cost"])
    return best


def teilkauf_buch_ids(plan, preis_fn, bau_fn, sperre=()):
    """GEBAUTE Teile, fuer die `plan_mit_teilkauf` ein Orderbuch braucht
    (emm1893). `preis_fn` = guenstigster Kaufpreis je Stueck mit Fracht,
    `bau_fn` = Baukosten je Stueck; None = unbekannt.

    Zwei Gruende, DIESELBEN wie dort in `_gebaut_wahl`:
      * der guenstigste Kaufpreis liegt unter den Baukosten (emm1450), oder
      * der letzte Run wird nur angebrochen gebraucht, und die fehlenden
        Stueck kosten zum guenstigsten Preis weniger als ein ganzer Run.
    BEFUND 30.12.2026: der zweite Grund fehlte hier. Der Plan konnte den
    Rest-Kauf rechnen, bekam die Buecher dafuer aber nie - 10 Ishtar
    zeigten 107,6 Mio Gewinn, mit zufaellig schon geladenen Buechern
    120,4 Mio. -> [tid], Reihenfolge des Plans. Rein."""
    aus = []
    plan = plan or {}
    zu = {int(_s) for _s in (sperre or ())}
    made_von = plan.get("build_made") or {}
    ueber_von = plan.get("surplus") or {}
    for tid, runs in (plan.get("build_runs") or {}).items():
        if int(tid) <= 0 or int(tid) in zu:
            continue
        kauf = preis_fn(tid)
        if kauf is None or kauf <= 0:
            continue
        bau = bau_fn(tid)
        if bau is None or bau <= 0:
            continue
        if kauf < bau:
            aus.append(int(tid))
            continue
        runs = int(runs or 0)
        made = float(made_von.get(tid) or 0)
        ueber = float(ueber_von.get(tid) or 0)
        if runs < 1 or made <= 0 or ueber <= 0:
            continue
        out = made / runs
        need = int(round(made - ueber))
        stueck = int(round(need - math.floor(need / out + 1e-9) * out))
        if stueck >= 1 and stueck * kauf < out * bau:
            aus.append(int(tid))
    return aus


def ladder_detail_for_buy(buy, orderbooks, price_fn=None, avg_fn=None):
    """Wie ladder_cost_for_buy, aber MIT den Warnungen statt nur der Summe.

    Rückgabe {"mat_cost", "short_materials", "no_book", "avg_priced",
    "unpriced"}:
      short_materials: [{type_id, needed, available, short}] - Orderbuch am Hub
        reicht bei DIESER Menge nicht; der Rest ist konservativ zum teuersten
        bekannten Preis geschätzt.
      no_book: [type_id] - für dieses Material liegt gar kein gecachtes Buch
        vor (taucht erst bei der aktuellen Menge in der Einkaufsliste auf) →
        Flachpreis. Beides muss sichtbar bleiben, sobald die Bücher für eine
        ANDERE Menge geholt wurden als die gerade angezeigte - sonst sähe eine
        grobe Schätzung wie eine orderbuch-genaue Zahl aus.
      avg_priced: [type_id] - weder Buch noch Hub-Preis; bewertet mit dem
        serverweiten CCP-Durchschnitt (`avg_fn`).
      unpriced: [type_id] - überhaupt kein Preis zu bekommen. Diese Menge
        FEHLT in `mat_cost` und muss angezeigt werden.

    STILLE NULL BESEITIGT (Nutzer-Befund Sitzung 14: "es ist nicht möglich
    dass eine Ametat II nur 10 mio kostet"). Vorher endete der Zweig ohne
    Orderbuch bei `if flat is not None: ...` - war auch der Flachpreis None,
    ging das Material mit 0 ISK in die Summe. Es landete zwar in `no_book`,
    aber `short_materials` blieb leer, sodass die Knappheits-Warnung nicht
    ansprang. Sichtbare Folge: die Baukosten halbierten sich, sobald ein
    Wechsel der Fertigungstiefe neue Materialien in die Einkaufsliste brachte,
    für die nie Bücher geholt worden waren.

    RÜCKFALL-KETTE (sein Vorschlag): Orderbuch → Hub-Flachpreis →
    CCP-Durchschnitt → als ungeschätzt MELDEN. Nie mehr stillschweigend 0.
    """
    mat_cost = 0.0
    shorts = []
    no_book = []
    avg_priced = []
    unpriced = []
    for tid, need in (buy or {}).items():
        need_i = int(round(need))
        if need_i < 1:
            continue
        ob = (orderbooks or {}).get(tid) or []
        if not ob:
            no_book.append(tid)
        ladder_c, bought = buy_cost(ob, need_i)
        short = need_i - bought
        if short > 0:
            if ob:
                worst = max(p for p, _v in ob)
                ladder_c += short * worst
                shorts.append({"type_id": tid, "needed": need_i,
                               "available": bought, "short": short})
            else:
                _flat = price_fn(tid) if price_fn else None
                if _flat is None and avg_fn:
                    # NICHTS AM MARKT -> CCP-DURCHSCHNITT. Grob, aber ehrlich:
                    # dass in Jita gerade nichts liegt, merkt man beim
                    # Einkaufen ohnehin; eine fehlende Position im Plan merkt
                    # man nicht.
                    _flat = avg_fn(tid)
                    if _flat is not None:
                        avg_priced.append(tid)
                if _flat is None:
                    # KEIN PREIS ZU BEKOMMEN: die Menge fehlt in der Summe.
                    # Das wird GEMELDET, nicht als 0 behauptet (Regel 6).
                    unpriced.append(tid)
                else:
                    ladder_c += short * _flat
        mat_cost += ladder_c
    return {"mat_cost": mat_cost, "short_materials": shorts,
            "no_book": no_book, "avg_priced": avg_priced,
            "unpriced": unpriced}


def ladder_cost_for_buy(buy, orderbooks, price_fn=None):
    """Rechnet die orderbuch-basierten Materialkosten für eine BELIEBIGE
    Bedarfsliste (`buy`: {type_id: Menge}) anhand bereits gecachter
    Orderbücher (`orderbooks`, aus ladder_cost_curve()['_orderbooks']) neu -
    OHNE erneuten Live-Abruf. Wichtig, weil sich die benötigte MENGE pro
    Material ändert, sobald der Nutzer im Invention-Tab einen anderen
    Decryptor (andere ME) wählt ODER die Stückzahl dreht - die Orderbuch-
    PREISE selbst ändern sich in der Zwischenzeit nicht so schnell, dass man
    dafür jedes Mal neu abrufen müsste. Gleiche buy_cost()-Logik wie in
    ladder_cost_curve, nur auf einer bereits vorhandenen Bedarfsliste statt
    einer neu geplanten. Nur die Summe; Warnungen liefert
    ladder_detail_for_buy()."""
    return ladder_detail_for_buy(buy, orderbooks, price_fn)["mat_cost"]


def reaction_surplus_pct(plan, reaction_products, batch_size_of, exclude=None):
    """Prozentualer Reaktions-\u00dcberschuss eines Plans. Reaktionen laufen in
    festen Chargen (man kann keine halbe Charge machen), also f\u00e4llt fast immer
    etwas \u00dcberproduktion an. Bei "glatten" Baumengen gehen die Chargen fast auf
    (wenig \u00dcberschuss), bei "krummen" bleibt viel \u00fcbrig -- genau der Punkt, den
    man beim Optimieren minimieren will.

    plan: production_plan()-Ergebnis (nutzt "surplus" {tid: \u00fcberproduziert} und
        "build_runs" {tid: runs}).
    reaction_products: set/dict der type_ids, die per Reaktion entstehen
        (recipes.reaction_products) -- nur diese z\u00e4hlen als Reaktions-\u00dcberschuss.
    batch_size_of(tid) -> Output-St\u00fcck pro Run (Chargengr\u00f6\u00dfe), z. B.
        recipes.product_to_bp[tid][2].
    exclude: type_ids, die NICHT mitz\u00e4hlen. Gedacht f\u00fcr das ENDPRODUKT, wenn
        das selbst eine Reaktion ist: dessen Menge w\u00e4hlt der Nutzer, sie liegt
        (seit der Run-Rundung) immer auf ganzen Chargen und hat daher per
        Konstruktion 0 \u00dcberschuss. Weil der Wert nach St\u00fcckzahl gewichtet ist
        und das Endprodukt die mit Abstand gr\u00f6\u00dfte Charge hat, dr\u00fcckte es den
        Prozentwert massiv: gemessen an Phenolic Composites erschienen 51,0 %
        Verschnitt bei den Zwischenprodukten als 4,25 %. Entscheidungsrelevant
        ist genau der Zwischenprodukt-Verschnitt.

    Returns {"pct", "surplus_units", "produced_units", "per_item": [{type_id,
    surplus, produced, pct}]}. "pct" = gesamter \u00fcberproduzierter Reaktions-
    Output / gesamter produzierter Reaktions-Output * 100 (gewichtet nach
    St\u00fcckzahl, also z\u00e4hlen gro\u00dfe Chargen st\u00e4rker). 0.0 wenn keine Reaktionen
    gebaut werden."""
    surplus = plan.get("surplus") or {}
    build_runs = plan.get("build_runs") or {}
    rp = reaction_products if hasattr(reaction_products, "__contains__") else set(reaction_products)
    total_surplus = 0.0
    total_produced = 0.0
    per_item = []
    _skip = set(exclude or ())
    for tid, runs in build_runs.items():
        if tid not in rp or runs <= 0 or tid in _skip:
            continue
        batch = int(batch_size_of(tid) or 1) or 1
        produced = runs * batch
        over = float(surplus.get(tid, 0) or 0)
        if produced <= 0:
            continue
        total_surplus += over
        total_produced += produced
        per_item.append({"type_id": tid, "surplus": over, "produced": produced,
                         "pct": (over / produced * 100.0) if produced else 0.0})
    pct = (total_surplus / total_produced * 100.0) if total_produced else 0.0
    per_item.sort(key=lambda r: r["pct"], reverse=True)
    return {"pct": pct, "surplus_units": total_surplus,
            "produced_units": total_produced, "per_item": per_item}


def balanced_score(curve, monthly_absorption=None, w_profit=0.45,
                   w_capital=0.25, w_surplus=0.15, w_absorption=0.15):
    """Ausgewogener 'beste Menge'-Score pro Kurvenpunkt (0..100). Verrechnet vier
    teils widerspr\u00fcchliche Ziele, damit man nicht mehrere Kurven im Kopf
    gegeneinander abw\u00e4gen muss. KEIN Kapital-BUDGET (der Nutzer entscheidet die
    absolute H\u00f6he selbst) -- Kapital geht nur als *relative* Effizienz ein
    (Gewinn pro gebundenem ISK), damit nicht stumpf 'immer mehr' gewinnt.

    Bewertet jeden Punkt auf vier normalisierten Achsen (0..1, h\u00f6her = besser):
      - profit: Gewinn gesamt, linear normiert auf [min..max] der Kurve.
        Haupttreiber (w_profit).
      - capital: Kapital-Effizienz = Gewinn / gebundene Baukosten (Marge-Rendite).
        D\u00e4mpft 'immer mehr bauen', wenn der Zusatzgewinn pro gebundenem ISK
        sinkt (steigende Materialkosten). Normiert auf [min..max].
      - surplus: 1 - Reaktions-\u00dcberschuss%/100 (weniger Verschnitt = besser).
      - absorption: 1.0 solange qty <= Monats-Absorption, danach linear
        fallend (mehr bauen als der Markt/Monat aufnimmt wird abgewertet, aber
        nicht hart gekappt -- Einlagern/l\u00e4nger verkaufen ist ja m\u00f6glich).
        Ohne monthly_absorption neutral (1.0 f\u00fcr alle).

    curve: Liste von Punkten mit mind. {qty, profit, cost_unit, surplus_pct}.
        (cost_unit*qty = gebundene Baukosten je Punkt.)
    Returns dieselbe Liste, jeder Punkt um "score" (0..100) erweitert, plus die
    Einzelachsen unter "score_parts" f\u00fcr Transparenz/Tooltips. Gibt zus\u00e4tzlich
    den besten Punkt als zweites Element zur\u00fcck: (curve, best_point)."""
    pts = [c for c in (curve or []) if c.get("qty")]
    if not pts:
        return curve, None

    profits = [c.get("profit", 0.0) for c in pts]
    caps = []
    for c in pts:
        bound = c.get("cost_unit", 0.0) * c["qty"]      # gebundenes Kapital
        caps.append((c.get("profit", 0.0) / bound) if bound > 0 else 0.0)

    def _norm(vals):
        lo, hi = min(vals), max(vals)
        rng = hi - lo
        if rng <= 0:
            return [1.0 for _ in vals]      # alle gleich -> neutral (nicht 0)
        return [(x - lo) / rng for x in vals]

    profit_n = _norm(profits)
    cap_n = _norm(caps)

    for i, c in enumerate(pts):
        surplus_n = max(0.0, 1.0 - (c.get("surplus_pct", 0.0) / 100.0))
        if monthly_absorption and monthly_absorption > 0:
            if c["qty"] <= monthly_absorption:
                abso_n = 1.0
            else:
                # linear fallend: bei 2x Monats-Absorption auf 0
                over = (c["qty"] - monthly_absorption) / monthly_absorption
                abso_n = max(0.0, 1.0 - over)
        else:
            abso_n = 1.0
        raw = (w_profit * profit_n[i] + w_capital * cap_n[i]
               + w_surplus * surplus_n + w_absorption * abso_n)
        total_w = w_profit + w_capital + w_surplus + w_absorption
        c["score"] = round(raw / total_w * 100.0, 1) if total_w else 0.0
        c["score_parts"] = {"profit": round(profit_n[i], 3),
                            "capital": round(cap_n[i], 3),
                            "surplus": round(surplus_n, 3),
                            "absorption": round(abso_n, 3)}
    best = max(pts, key=lambda c: c["score"])
    return curve, best


def _sweep_points(lo, hi, n=48):
    """A log-spaced set of candidate quantities between lo and hi (inclusive)."""
    lo = max(1, int(lo))
    hi = max(lo, int(hi))
    if hi == lo:
        return [lo]
    pts = {lo, hi}
    ratio = hi / lo
    for i in range(n):
        f = i / (n - 1)
        pts.add(int(round(lo * (ratio ** f))))
    return sorted(p for p in pts if p >= 1)


def market_absorption(history_entries, days=30):
    """Wie viel von einem Item sich an einem Hub durchschnittlich wirklich
    verkauft -- KOMPLETT unabhängig von der Baumenge/den Baukosten. Nutzt die
    letzten `days` Tage aus der ESI-Markt-Historie (rohes fetch_market_history()-
    Ergebnis, unsortiert ok). Returns {"avg_daily", "per_week", "per_month",
    "days_used"} oder None, wenn keine Historie da ist."""
    if not history_entries:
        return None
    # (emm1625) KALENDERTAGE wie im Scan: ein Tag ohne Handel zaehlt als 0 -
    # sonst verkauft sich ein Item, das zweimal im Monat gehandelt wird,
    # scheinbar jeden Tag.
    from .market import fenster_nach_datum as _fnd1625
    # (emm1671) erst das Fenster, dann sortieren: `sorted` verliert den Tag
    # des Abrufs (`store.Historie.bis`).
    recent = sorted(_fnd1625(history_entries, days),
                    key=lambda e: e.get("date", "")) if any(
        e.get("date") for e in history_entries) else list(
            history_entries)[-days:]
    vols = [float(e.get("volume") or 0) for e in recent]
    if not vols:
        return None
    _dat1625 = any(e.get("date") for e in recent)
    avg = sum(vols) / (max(len(vols), days) if _dat1625 else len(vols))
    return {"avg_daily": avg, "per_week": avg * 7, "per_month": avg * 30,
           "days_used": len(vols)}


# EVE-Skill-IDs für parallele Job-Slots
_SLOT_SKILLS_MFG = (3387, 24625)       # Mass Production, Advanced Mass Production
_SLOT_SKILLS_REACTION = (45748, 45749)  # Mass Reactions, Advanced Mass Reactions
_SLOT_SKILLS_SCIENCE = (3406, 24624)   # Laboratory Operation, Advanced Lab. Operation
                                        # (Science-Slots: Invention + Kopieren)

_TIME_SKILL_INDUSTRY = 3380            # Industry: −4 % Fertigungszeit/Stufe
_TIME_SKILL_ADV_INDUSTRY = 3388        # Advanced Industry: −3 % Job-Zeit/Stufe
_TIME_SKILL_REACTIONS = 45746          # Reactions: −4 % Reaktionszeit/Stufe
                                        # (gilt EXKLUSIV für Reaktionen; Advanced
                                        # Industry wirkt NICHT auf Reaktionen)
                                        # Die -4/-3/-4-Werte sind Fallbacks, falls
                                        # die SDE-Werte (noch) fehlen. Verifiziert
                                        # gegen skill_diagnose.txt (SDE-Attribute
                                        # manufacturingTimeBonus=-4.0,
                                        # advancedIndustrySkillIndustryJobTimeBonus=
                                        # -3.0, reactionTimeBonus=-4.0) - siehe
                                        # _skill_time_bonus_pct().

_skill_time_bonus_cache = None


def _skill_time_bonus_pct(skill_id, fallback):
    """%-Bonus/Stufe (positiv) für einen Zeit-Skill, aus der SDE gelesen (meta-
    Tabelle 'skill_time_bonus_pct', beim SDE-Download befüllt, s. download_sde).
    Fallback auf den zuletzt verifizierten Wert, falls die SDE-Daten fehlen
    (alte DB vor diesem Feature, oder Attributname ändert sich in künftigem
    SDE-Release -> download_sde() bricht dann still ab, s. dort)."""
    global _skill_time_bonus_cache
    if _skill_time_bonus_cache is None:
        _skill_time_bonus_cache = {}
        try:
            with _conn() as c:
                row = c.execute(
                    "SELECT v FROM meta WHERE k='skill_time_bonus_pct'").fetchone()
            if row and row[0]:
                _skill_time_bonus_cache = {
                    int(k): float(v) for k, v in json.loads(row[0]).items()}
        except Exception:
            _skill_time_bonus_cache = {}
    return abs(_skill_time_bonus_cache.get(skill_id, fallback))


def science_jobzeit(basis, art, rolle_pct=0.0, rig_pct=0.0, adv_industry=0,
                    science=0):
    """Dauer EINES Invention-Versuchs bzw. EINES Kopier-Runs in Sekunden (emm325).

    Nutzer 01.10.2026 mit zwei Ingame-Fenstern, an denen das hier gemessen ist:
      * Invention Ultraviolet XL -> Scorch XL, KEINE Anlage gewaehlt:
        17:00:00 = 20 h (SDE) x 0,85 -> Advanced Industry 5 x 3 %.
      * Kopieren Ultraviolet XL, Raitaru (A-DDGY, Null x2,1, Blueprint Copy
        Accelerator I -20 %), 4 Kopien x 4 Runs: 1:20:27 = 16 x 16 min x
        (1-0,15 Raitaru) x (1-0,42 Rig x Sicherheit) x 0,85 Adv. Industry 5
        x 0,75 Science 5 (5 %/Stufe) = 4'828 s.
    `rig_pct` kommt SCHON mit dem Sicherheits-Faktor. Vorher rechnete Eve
    MoMa nur den nackten Rig (-24 %), ohne Rolle, Sicherheit und Skills."""
    f = ((1.0 - float(rolle_pct or 0) / 100.0)
         * (1.0 - float(rig_pct or 0) / 100.0)
         * (1.0 - 0.03 * int(adv_industry or 0)))
    if art == "copy":
        f *= (1.0 - 0.05 * int(science or 0))
    return float(basis or 0) * max(0.01, f)


def skill_time_bonus_pct(skill_id, fallback):
    """Öffentlicher Wrapper um _skill_time_bonus_pct (fürs UI, z.B. Anzeige-Labels)."""
    return _skill_time_bonus_pct(skill_id, fallback)


def load_rigs():
    """Struktur-Rigs direkt aus der SDE: [{type_id, name, group, time, material, cost}].
    time/material/cost sind die Basis-Boni in % (negativ). Leer, wenn die SDE noch
    ohne Rig-Daten ist (dann nutzt das UI einen verifizierten Fallback)."""
    try:
        with _conn() as c:
            try:
                rows = c.execute(
                    "SELECT type_id,name,group_name,time_bonus,material_bonus,"
                    "cost_bonus,effects FROM rigs ORDER BY name").fetchall()
            except Exception:
                rows = c.execute(          # ältere DB ohne effects-Spalte
                    "SELECT type_id,name,group_name,time_bonus,material_bonus,"
                    "cost_bonus FROM rigs ORDER BY name").fetchall()
    except Exception:
        return []
    out = []
    for r in rows:
        keys = r.keys()
        effs = (r["effects"] or "") if "effects" in keys else ""
        out.append({"type_id": r["type_id"], "name": r["name"] or "",
                    "group": r["group_name"] or "",
                    "time": r["time_bonus"] or 0.0,
                    "material": r["material_bonus"] or 0.0,
                    "cost": r["cost_bonus"] or 0.0,
                    "effects": [e for e in effs.split(",") if e]})
    return out


def load_implant_time_bonuses():
    """Fertigungszeit-Implantate aus der SDE: {type_id: {"name","activity","pct"}}.
    Leer, wenn die SDE (noch) ohne Implantat-Daten ist."""
    try:
        with _conn() as c:
            rows = c.execute(
                "SELECT type_id,name,activity,pct FROM implant_time_bonus").fetchall()
    except Exception:
        return {}
    return {r["type_id"]: {"name": r["name"] or "", "activity": r["activity"] or "",
                           "pct": r["pct"] or 0.0} for r in rows}


def load_decryptors():
    """Decryptors aus der SDE: [{type_id, name, prob_mult, me_mod, te_mod, run_mod}].
    Leer, wenn die SDE (noch) ohne Decryptor-Daten ist (dann Fallback im UI)."""
    def _laden():
        with _conn() as c:
            return [dict(r) for r in c.execute(
                "SELECT type_id,name,prob_mult,me_mod,te_mod,run_mod "
                "FROM decryptors ORDER BY name")]
    try:
        rows = _sde_merk("decryptoren", _laden)
    except Exception:
        return []
    out = []
    for r in rows:
        out.append({"type_id": r["type_id"], "name": r["name"] or "",
                    "prob_mult": r["prob_mult"] if r["prob_mult"] is not None else 1.0,
                    "me_mod": r["me_mod"] or 0.0, "te_mod": r["te_mod"] or 0.0,
                    "run_mod": r["run_mod"] or 0.0})
    return out


def _norm_skill_keys(skills):
    """Skill-Dict mit int-Keys zurückgeben. Nötig, weil gespeicherte Skills aus
    JSON String-Keys haben (\"3380\"), die Skill-ID-Konstanten aber int sind."""
    out = {}
    for k, v in (skills or {}).items():
        try:
            out[int(k)] = int(v or 0)
        except (TypeError, ValueError):
            continue
    return out


def _skill_stufe(skills, sid):
    """Stufe EINES Skills, dieselbe Antwort wie `_norm_skill_keys(skills)
    .get(sid, 0)` - ohne dafuer alle Skills des Charakters umzuschreiben
    (emm1780: 7'500-mal je Aufbau des Run planners, 0,4 s)."""
    if not skills:
        return 0
    als_text = str(sid)
    if sid in skills and als_text in skills:     # doppelt: wie bisher
        return _norm_skill_keys(skills).get(sid, 0)
    try:
        return int(skills.get(sid, skills.get(als_text)) or 0)
    except (TypeError, ValueError):
        return 0


def recommended_bp_copies(total_runs, max_runs_per_job, available_slots):
    """Wie viele Kopien eines Blueprints (BPO, unbegrenzt Runs, voll erforscht)
    du besitzen solltest, um dieses Item mit möglichst wenig Wellen zu bauen -
    ohne mehr Kopien zu empfehlen, als ohnehin sinnvoll nutzbar sind (die
    verfügbaren Slots sind eine harte Obergrenze; keine 500 Kopien für ein
    Item mit nur 3 nutzbaren Slots).
    - total_runs: wie viele Runs insgesamt gebraucht werden.
    - max_runs_per_job: max. Runs, die EIN einzelner Job dieses Blueprints auf
      einmal bauen kann (SDE maxProductionLimit; 0/None = kein Limit).
    - available_slots: wie viele parallele Job-Slots realistisch für DIESES
      Item zur Verfügung stehen (Summe der Fertigungs-/Reaktions-Slots der
      dafür eingeplanten Charaktere).
    Rückgabe: (empfohlene_kopien, jobs_insgesamt_nötig, wellen_mit_dieser_kopienzahl).
    """
    total_runs = max(0, int(total_runs or 0))
    available_slots = max(1, int(available_slots or 1))
    if total_runs <= 0:
        return 0, 0, 0
    if max_runs_per_job and max_runs_per_job > 0:
        jobs_needed = -(-total_runs // max_runs_per_job)   # aufrunden
    else:
        jobs_needed = 1        # ein Job kann theoretisch alle Runs auf einmal
    copies = min(jobs_needed, available_slots)
    waves = -(-jobs_needed // copies) if copies > 0 else jobs_needed
    return copies, jobs_needed, waves


def _binomial_p_at_least(n, k, prob):
    """P(X >= k) für X ~ Binomial(n, prob). Numerisch stabil über PMF-Rekursion
    (pmf(j+1) = pmf(j) · (n-j)/(j+1) · p/(1-p)) statt math.comb, das bei
    größeren n/k schnell zu riesigen Zwischenwerten führt."""
    n = max(0, int(n or 0)); k = max(0, int(k or 0))
    prob = max(0.0, min(1.0, float(prob or 0)))
    if k <= 0:
        return 1.0
    if k > n:
        return 0.0
    if prob <= 0.0:
        return 0.0
    if prob >= 1.0:
        return 1.0
    pmf = (1.0 - prob) ** n          # P(X=0)
    if pmf < 1e-280:
        # (Schwelle 1e-280, nicht 0: schon im denormalen Bereich davor
        # verliert die Rekursion Stellen - gemessen 600 bei 34 %: 1'791
        # statt 1'804.)
        # UNTERLAUF (emm992, gemessen 22.11.2026): bei grossem n wird
        # (1-p)**n zu 0.0 (0.66**1794) - dann blieb die ganze Summe 0 und die
        # Funktion meldete P = 1.0. Folge: 1'000 noetige Erfolge bei 34 %
        # bekamen 1'794 Versuche (reicht im Schnitt fuer 610). Hier dieselbe
        # Rekursion im LOGARITHMUS; ein einzelner Summand, der beim exp()
        # unterlaeuft, ist wirklich vernachlaessigbar.
        _lp = n * math.log1p(-prob)
        _lq = math.log(prob) - math.log1p(-prob)
        cdf_below = 0.0
        for j in range(0, k):
            if _lp > -745.0:
                cdf_below += math.exp(_lp)
            _lp += math.log((n - j) / (j + 1.0)) + _lq
        return max(0.0, min(1.0, 1.0 - cdf_below))
    cdf_below = pmf                  # Summe P(X=0..k-1)
    for j in range(0, k - 1):
        pmf = pmf * (n - j) / (j + 1) * (prob / (1.0 - prob))
        cdf_below += pmf
    return max(0.0, min(1.0, 1.0 - cdf_below))


def invention_attempts_for_confidence(successes_needed, prob, confidence=0.75,
                                      max_attempts=200000):
    """Kleinste Versuchszahl n, sodass P(mind. `successes_needed` Erfolge bei n
    Versuchen, Erfolgschance `prob`) >= `confidence` ist. Das ist die Zahl, die
    das Tool jetzt standardmäßig vorschlägt (statt nur des Erwartungswerts) -
    mit reinem Erwartungswert liegt die tatsächliche Trefferchance oft nur bei
    ~50-60%, das reicht dem User nicht."""
    successes_needed = max(0, int(successes_needed or 0))
    if successes_needed == 0:
        return 0
    prob = max(0.0, min(1.0, float(prob or 0)))
    if prob <= 0.0:
        return None
    if prob >= 1.0:
        return successes_needed
    # HALBIEREN statt hochzaehlen (emm992): P waechst mit n, das kleinste n
    # ist also dasselbe wie beim Hochzaehlen - nur braucht ein Plan mit
    # 1'000 noetigen Erfolgen so ~25 statt ~2'000 Auswertungen.
    def _reicht(n):
        return _binomial_p_at_least(n, successes_needed, prob) >= confidence
    if _reicht(successes_needed):
        return successes_needed
    lo, hi = successes_needed, successes_needed * 2
    while not _reicht(hi):
        if hi >= max_attempts:
            return max_attempts
        lo, hi = hi, min(max_attempts, hi * 2)
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if _reicht(mid):
            hi = mid
        else:
            lo = mid
    return hi


def me_invented_pct(inv_me, rig_me, ec_me=0.0):
    """Effektive ME einer INVENTED Blaupause: Invention-ME x Rig x Struktur-
    Rollenbonus (Engineering Complex 1 %), multiplikativ wie im Spiel.
    NUTZER-BEFUND 19.09.2026 (Viator x20, ME 3 % Parity, Azbel): von JEDER
    Komponente blieb ~1 % uebrig (Plates 580 von 58'200, Fusion Reactor 10
    von 740, Ion Thruster 25 von 2'200). Nachgerechnet: 38 x 4 Runs x 0,97
    x 0,99 = 145,96 -> 146 je Job, 5 Jobs = 730 -> genau 10 uebrig. Der
    invented-Pfad nahm nur Invention-ME x Rig - der 1-%-Bonus des Complexes
    stand zwar in me_map (T1-Pfad), wurde hier aber uebersprungen. EINE
    Formel fuer build_cost, build_time_per_unit, Rezeptbaum und
    production_plan."""
    return (1 - (1 - float(inv_me or 0) / 100.0) * (1 - float(rig_me or 0) / 100.0)
            * (1 - float(ec_me or 0) / 100.0)) * 100.0


def decryptor_fuer_bp(bp_id, opts):
    """Welcher Decryptor gilt fuer DIESE Blaupause?

    Erst die Wahl je Item aus dem Invention-Tab
    (`opts["inv_decryptor_map"][bp_id]`), sonst die globale Einstellung,
    sonst "Kein Decryptor". EINE Stelle dafuer (Arbeitsregel 9): die Frage
    stellen `_invention_me_pct` (fuer die ME) und der Multi-Bauplan (fuer
    Runs je erfundener BPC) - stuende sie zweimal im Code, koennten ME und
    Kopienzahl irgendwann von VERSCHIEDENEN Decryptoren ausgehen."""
    per_item = (opts.get("inv_decryptor_map") or {}).get(bp_id)
    if per_item is not None:
        return per_item
    return (opts.get("inv_prob_mult", 1.0), opts.get("inv_run_mod", 0),
            opts.get("inv_me_mod", 0), opts.get("inv_te_mod", 0),
            opts.get("inv_decryptor_id"))


def invention_quelle_fuer_bp(bp_id, recipes, opts):
    """Welche Invention-QUELLE gilt fuer DIESE Blaupause? (emm826)

    T2-BPCs haben genau eine Quelle (den T1-Blueprint); T3-BPCs entstehen
    aus DREI Relic-Qualitaeten (GEMESSEN in der SDE: Intact 20 Runs/26 %,
    Malfunctioning 10/21 %, Wrecked 3/14 % - gleiche Datacores). Erst die
    Wahl je Item aus dem Invention-Tab (`opts["inv_relic_map"][bp_id]` =
    type_id der Quelle), sonst die ergiebigste (runs*prob, erste der
    sortierten Liste). EINE Stelle dafuer (Arbeitsregel 9), wie
    decryptor_fuer_bp: jede Rechnung, die (quelle, runs, prob, mats)
    entpackt, fragt HIER - sonst koennten Kosten und Versuchszahl von
    verschiedenen Relics ausgehen. Rueckgabe im invention_for_bpc-Format
    (4-Tupel) oder None, wenn das Item keine Invention braucht."""
    quellen = (getattr(recipes, "invention_quellen", None) or {}).get(bp_id)
    if not quellen:
        return recipes.invention_for_bpc.get(bp_id)
    gewaehlt = (opts.get("inv_relic_map") or {}).get(bp_id)
    if gewaehlt:
        for e in quellen:
            if e[0] == gewaehlt:
                return e
    return quellen[0]


def beste_relic_quellen(recipes, runs_je_bp, price_fn, opts):
    """{bp_id: type_id} - je Blaupause mit MEHREREN Invention-Quellen die
    GUENSTIGSTE (emm830, Nutzer-Entscheid "Billigste automatisch").

    Warum nicht einfach die ergiebigste? GEMESSEN an echten Preisen: ein
    Intact-Relic (20 Runs / 26 %) kostet ~20 Mio, ein Wrecked (3 / 14 %)
    ~1,2 Mio - fuer EINEN Confessor sind das 82,8 Mio gegen 11,4 Mio
    Invention. Welche Sorte gewinnt, entscheidet also der MARKT, nicht die
    Ergiebigkeit; ein frisch geoeffneter T3-Plan stand deshalb mit -58 %
    Marge da, obwohl -6,7 % moeglich waren (Nutzer-Praxislauf 05.11.2026).

    Verglichen wird ueber `_inv_cost` - nicht ueber den ganzen Plan: die
    Quellen-Wahl aendert NUR die Invention (Runs je Erfolg, Erfolgschance,
    Preis des verbrauchten Relics). ME und TE der erfundenen Kopie haengen
    am Decryptor, nicht an der Relic-Sorte (invention_outcome), und die
    Materialliste des Produkts bleibt unberuehrt. Ein voller production_plan
    je Sorte kaeme also auf dieselbe Rangfolge und kostet ein Vielfaches.

    runs_je_bp: {bp_id: benoetigte Fertigungs-Runs} - aus dem Plan.
    `opts["inv_relic_fest"]`: bp_ids, deren Wahl der Nutzer selbst getroffen
    hat (oder die aus einem gespeicherten Plan kommen) - die bleiben, wie
    sie sind. Ebenso Items mit "Eigene BPC" (inv_manual_override), die gar
    nicht erfunden werden."""
    aus = {}
    quellen_alle = getattr(recipes, "invention_quellen", None) or {}
    fest = set(opts.get("inv_relic_fest") or ())
    override = opts.get("inv_manual_override") or {}
    for bp_id, quellen in quellen_alle.items():
        if len(quellen) < 2 or bp_id in fest or bp_id in override:
            continue
        runs = int(runs_je_bp.get(bp_id, 0) or 0)
        if runs <= 0:
            continue
        bester, bester_preis = None, None
        bester_ohne = False
        for eintrag in quellen:
            probe = dict(opts)
            karte = dict(opts.get("inv_relic_map") or {})
            karte[bp_id] = eintrag[0]
            probe["inv_relic_map"] = karte
            try:
                kosten = _inv_cost(bp_id, runs, recipes, price_fn, probe)
            except Exception:
                continue
            # Eine Quelle ohne Preis (kein Markt, kein Adjusted Price) sieht
            # GRATIS aus und wuerde jede echte unterbieten - genau die
            # beruhigende Richtung, vor der Arbeitsregel 3 warnt. Solche
            # Quellen kommen nur zum Zug, wenn es keine bepreiste gibt.
            _ohne = (price_fn(eintrag[0]) or 0) <= 0
            if _ohne and bester is not None:
                continue
            # (emm1593) ... und eine bepreiste schlaegt eine unbepreiste auch
            # dann, wenn die unbepreiste ZUERST in der Liste stand - vorher
            # blieb sie mit ihren scheinbar kleinen Kosten stehen.
            if bester_preis is None or bester_ohne or kosten < bester_preis:
                bester, bester_preis = eintrag[0], kosten
                bester_ohne = _ohne
        if bester is not None:
            aus[bp_id] = int(bester)
    return aus


def own_bpc_rest_runs(bp_id, runs, opts):
    """Runs, die trotz "Eigene BPC" noch ERFUNDEN werden muessen (emm1344).

    Nutzer 10.12.2026 (Durchsicht "nur gewarnt statt gerechnet"): "ich
    finde alles gut sollten wir fixen" / "Ja, so bauen". NACHGESTELLT
    (Small Auxiliary Thrusters II x200, Kopie fuer 30 Runs): ohne Haken
    rechnete der Plan 179 Versuche fuer den Rest, MIT Haken 0 - 170 Runs
    ohne Kopie, nichts auf der Einkaufsliste, nur eine Warnzeile (emm706).

    REGEL: mit Haken UND per ESI bekannten eigenen Runs
    (`opts["inv_owned_runs"]`), die nicht reichen, ist der Rest zu
    erfinden. Kennt das Werkzeug KEINE Kopie (der Nutzer kauft sie zu,
    oder er besitzt ein Original - das steht nie in `inv_owned_runs`),
    bleibt es bei 0: "Nichtwissen" ist kein Auftrag zu erfinden. Rein."""
    if bp_id not in (opts.get("inv_manual_override") or {}):
        return 0
    try:
        _eig = int((opts.get("inv_owned_runs") or {}).get(bp_id, 0) or 0)
        _runs = int(runs or 0)
    except (TypeError, ValueError):
        return 0
    if _eig <= 0:
        return 0
    return max(0, _runs - _eig)


def _invention_me_pct(bp_id, recipes, opts, trotz_eigener=False):
    """ECHTE ME einer invented BPC (2% Basis-Invention-ME + Decryptor-Bonus)
    statt der geschätzten Kategorie-/Blueprint-ME - eine invented BPC hat NIE
    eine frei recherchierte ME, nur die feste Invention-ME. Nutzt den per-Item
    gewählten Decryptor (opts['inv_decryptor_map'][bp_id]) falls vorhanden,
    sonst den globalen Decryptor (opts['inv_prob_mult']/'inv_run_mod'/
    'inv_me_mod'/'inv_te_mod'/'inv_decryptor_id'), sonst 'Kein Decryptor'
    (2% Basis). None, wenn dieses Item keine Invention braucht oder Invention
    in den opts ausgeschaltet ist (dann bleibt der bisherige me_map-Pfad
    unverändert aktiv). Auch None, wenn der Nutzer dieses Item explizit als
    "Eigene BPC" markiert hat (opts['inv_manual_override'][bp_id]) - dann
    sollen die manuell eingetragene ME (me_map, normaler Pfad) gelten, nicht
    die Invention-Rechnung."""
    # `trotz_eigener` (emm1344): die Invention-ME auch fuer ein Item mit
    # "Eigene BPC" liefern - gebraucht, wenn die Kopien nicht reichen und
    # der Rest erfunden wird (`_me_of` nimmt dann den schlechteren Wert).
    if (bp_id in (opts.get("inv_manual_override") or {})
            and not trotz_eigener):
        return None
    if not opts.get("invention", True):
        return None
    inv = invention_quelle_fuer_bp(bp_id, recipes, opts)
    if not inv:
        return None
    _t1_bp, base_runs, base_prob, _datacores = inv
    return invention_outcome(base_runs, base_prob,
                             decryptor_fuer_bp(bp_id, opts))["me_pct"]


def invention_outcome(base_runs, base_prob, decryptor):
    """Ergebnis einer Invention mit gewähltem Decryptor (oder None/'Kein Decryptor').
    decryptor: (prob_mult, run_mod, me_mod, te_mod, type_id) oder None.
    base_runs/base_prob: aus der SDE (Invention-Basiswerte OHNE Decryptor,
    z.B. base_runs=1, base_prob=0.385 für Flycatcher laut Ingame-Panel).
    Rückgabe: {"prob", "runs", "me_pct", "te_pct"} - "me_pct"/"te_pct" sind die
    FESTEN EVE-Invention-Basiswerte (2%/4%, dokumentierte Spielkonstante seit
    Einführung der T2-Invention, nicht SDE-abhängig) + Decryptor-Modifikator."""
    pm, rm, me_mod, te_mod = (1.0, 0, 0, 0) if not decryptor else decryptor[:4]
    prob = min(1.0, max(0.0, float(base_prob or 0) * pm))
    runs = max(1, int(base_runs or 1) + int(rm or 0))
    me_pct = max(0, 2 + int(me_mod or 0))
    te_pct = max(0, 4 + int(te_mod or 0))
    return {"prob": prob, "runs": runs, "me_pct": me_pct, "te_pct": te_pct}


DEFAULT_INVENTION_CONFIDENCE = 0.75    # User will >=75% Trefferchance, nicht nur Ø


def inv_sicherheit_aus(*plaene):
    """Die "Planned certainty" gespeicherter Plaene als 0.5..0.99 (emm1612).

    EINE Stelle fuer Oeffnen, Plan-Karte, Buendel und Merge. Ein Plan ohne das
    Feld (vor emm1612 gespeichert) gilt als Vorgabe. Mehrere Plaene -> der
    HOECHSTE Wert (Regel 3: lieber zu viele Datacores als zu wenige). Rein."""
    werte = []
    for p in plaene:
        try:
            v = float((p or {}).get("inv_sicherheit") or 0)
        except (TypeError, ValueError, AttributeError):
            v = 0.0
        werte.append(max(0.5, min(0.99, v)) if v > 0
                     else DEFAULT_INVENTION_CONFIDENCE)
    return max(werte) if werte else DEFAULT_INVENTION_CONFIDENCE


def invention_attempt_plan(runs_needed, outcome, datacore_unit_costs, decryptor_cost,
                           job_cost_per_attempt=0.0, confidence=DEFAULT_INVENTION_CONFIDENCE):
    """Wie viele Invention-Versuche nötig sind, um `runs_needed` Runs zu
    bekommen (bei `outcome["runs"]` Runs pro Erfolg, `outcome["prob"]`
    Erfolgschance) - sowohl im Durchschnitt (expected_attempts, nur zur Info)
    ALS AUCH die Versuchszahl für eine `confidence`-Erfolgswahrscheinlichkeit
    (confident_attempts/confident_cost - das ist jetzt die Zahl, die das Tool
    empfiehlt). datacore_unit_costs: Liste der Gesamtkosten aller Datacores
    für EINEN Versuch (schon × Menge)."""
    runs_needed = max(0, int(runs_needed or 0))
    if runs_needed <= 0:
        return {"successes_needed": 0, "expected_attempts": 0.0, "total_cost": 0.0,
               "datacore_cost_per_attempt": 0.0, "confidence": confidence,
               "confident_attempts": 0, "confident_cost": 0.0}
    successes_needed = -(-runs_needed // outcome["runs"])          # aufrunden
    prob = max(1e-6, outcome["prob"])
    expected_attempts = successes_needed / prob
    dc_cost = sum(datacore_unit_costs or [])
    cost_per_attempt = dc_cost + (decryptor_cost or 0.0) + (job_cost_per_attempt or 0.0)
    total_cost = expected_attempts * cost_per_attempt
    confident_attempts = invention_attempts_for_confidence(successes_needed, prob, confidence)
    confident_cost = (confident_attempts or 0) * cost_per_attempt
    return {"successes_needed": successes_needed, "expected_attempts": expected_attempts,
            "total_cost": total_cost, "datacore_cost_per_attempt": dc_cost,
            "confidence": confidence, "confident_attempts": confident_attempts,
            "confident_cost": confident_cost}


def kopie_limit(recipes, bp_id):
    """Wie viele Runs darf EINE KOPIE dieser Blaupause hoechstens tragen?
    (SDE `maxProductionLimit`, emm1500.) -> Zahl oder None = unbekannt
    (Rezepte von vor diesem Stand, keine Blaupause). Rein."""
    try:
        m = int((getattr(recipes, "bp_kopie_limit", None) or {}).get(
            int(bp_id), 0) or 0)
    except (TypeError, ValueError):
        return None
    return m if m > 0 else None


def kopien_aufteilung(attempts, runs_per_success, slots=None, kopien=None,
                      max_runs_je_kopie=None, prob=None):
    """Wie teile ich die Invention-Versuche auf T1-Kopien auf? (pur, testbar)

    NUTZER-PROBLEM (Sitzung 8): "Ich kann nicht aufteilen, in wievielen Tagen
    ich die Invention gemacht haben will. Wenn ich 500 T2-Runs brauche, macht
    es mehr Sinn, das auf 10 Kopien aufzuteilen - also erst aus dem Original
    10x T1-Kopie mit je 50 Runs ziehen."

    DER KERN, warum das ueberhaupt zaehlt: EIN Invention-Job verbraucht EINEN
    Run EINER Kopie - und eine Kopie kann immer nur EINEN Job gleichzeitig
    tragen. Mit einer einzigen 500-Run-Kopie laufen die 500 Versuche also
    NACHEINANDER. Mit 10 Kopien laufen 10 Jobs PARALLEL (soweit
    Wissenschafts-Slots frei sind) - dieselbe Arbeit in einem Zehntel der
    Wandzeit.

    Argumente:
      attempts          - benoetigte Versuche (aus der 75%-Sicherheit)
      runs_per_success  - T2-Runs je gelungener Invention (Decryptor-abhaengig)
      slots             - freie Wissenschafts-Slots (begrenzt die Parallelitaet)
      kopien            - gewuenschte Kopienzahl; None = automatisch = slots
      max_runs_je_kopie - Kopier-Obergrenze der Blaupause (None = egal)

    Rueckgabe-Schluessel: kopien, runs_je_kopie, versuche_gesamt (kann durch
    das Aufrunden ueber `attempts` liegen - Rest bleibt als Reserve auf der
    letzten Kopie), parallel (tatsaechlich gleichzeitig laufende Jobs),
    wellen (wie oft nacheinander), rest_reserve, und - NUR mit `prob` -
    erfolge_erwartet / t2_runs_erwartet.

    ACHTUNG (eigener Fehler, Sitzung 8 korrigiert): t2_runs_erwartet hiess
    frueher `runs_per_success x KOPIEN` - das war Unsinn (10 Kopien haetten
    "100 Runs" ergeben, unabhaengig von den Versuchen). Richtig ist
    Versuche x Erfolgschance x Runs-je-Erfolg; ohne `prob` gibt es den Wert
    gar nicht mehr, statt eine Zahl zu erfinden."""
    attempts = max(0, int(attempts or 0))
    if attempts <= 0:
        return {"kopien": 0, "runs_je_kopie": 0, "versuche_gesamt": 0,
                "parallel": 0, "wellen": 0, "rest_reserve": 0}
    frei = max(1, int(slots or 1))
    n = int(kopien) if kopien else frei
    n = max(1, min(n, attempts))          # nie mehr Kopien als Versuche
    runs_je = -(-attempts // n)           # aufrunden
    if max_runs_je_kopie:
        runs_je = min(runs_je, int(max_runs_je_kopie))
        # Deckelt die Blaupause die Runs, braucht es entsprechend MEHR Kopien.
        n = max(n, -(-attempts // runs_je))
        # (emm1500) ... und die Runs werden GLEICH verteilt: 41 Versuche bei
        # hoechstens 30 sind 2 x 21, nicht 2 x 30 (19 Runs umsonst kopiert).
        runs_je = -(-attempts // n)
    gesamt = n * runs_je
    parallel = min(n, frei)
    out = {"kopien": n, "runs_je_kopie": runs_je, "versuche_gesamt": gesamt,
           "parallel": parallel,
           "wellen": -(-runs_je * n // parallel) if parallel else 0,
           "rest_reserve": gesamt - attempts}
    if prob:
        # Nur MIT Erfolgschance sinnvoll: nicht jeder Versuch gelingt.
        out["erfolge_erwartet"] = attempts * float(prob)
        out["t2_runs_erwartet"] = (attempts * float(prob)
                                   * int(runs_per_success or 0))
    return out


def kopien_fuers_bauen(assignments, nur_stufen=None, ohne_tids=None,
                       hat_original=True):
    """Welche T1-Blaupausen-KOPIEN braucht es, um den Plan parallel zu bauen?
    (pur, testbar)

    NUTZER-PROBLEM (Sitzung 8): "Zusaetzlich brauche ich ja noch T1-Kopien,
    um genuegend T1 bauen zu koennen wie im Runplaner angegeben. Ich muesste
    3 Blueprint-Copys mit jeweils 28 Runs haben, damit alle 3 Charaktere
    gleichzeitig das T1 bauen koennen."

    DER KERN: eine Blaupause traegt immer nur EINEN Job. Der Runplaner teilt
    z. B. 245 Runs auf 9 gleichzeitige Jobs auf - dafuer braucht es 9
    Blaupausen desselben Items. Wer nur EIN Original besitzt, muss vorher 9
    KOPIEN ziehen (bzw. 8, wenn das Original selbst mitlaeuft). Der
    Runplaner zeigt die Aufteilung, sagte aber nie, dass es Kopien SIND.

    ZWEI KORREKTUREN nach Nutzer-Screenshots (Sitzung 8):
    1. `ohne_tids` = Items, deren Blaupausen aus der INVENTION stammen. Bei
       Rigs (z. B. Medium Projectile Collision Accelerator II) braucht das
       T2 KEIN T1-Modul; die 9 "Blueprints" der Endprodukt-Stufe sind die
       erfundenen T2-BPCs. Die kopiert man NICHT - sie fallen bei der
       Invention an. Ohne diesen Filter haette das Tool geraten, sie zu
       kopieren: schlicht falsch.
    2. `hat_original`: wer das Original besitzt, kann damit EINEN der Jobs
       fahren - es braucht also nur jobs-1 Kopien. Items mit nur einem Job
       tauchen dann gar nicht auf (das Original genuegt).

    assignments: Liste der Runplaner-Zuteilungen, je Eintrag mindestens
    {"tid", "name", "jobs", "runs"} (mehrere Eintraege je Item moeglich -
    einer pro Charakter).

    Rueckgabe je Item: {"tid", "name", "kopien", "gruppen": [(runs, anzahl)],
    "runs_gesamt"} - "gruppen" absteigend nach Run-Zahl, exakt wie die
    Anzeige im Runplaner."""
    from collections import Counter
    je_item = {}
    for a in assignments or []:
        stufe = a.get("stage")
        if nur_stufen and stufe not in nur_stufen:
            continue
        tid = a.get("tid")
        if tid is None or tid in (ohne_tids or ()):
            continue
        njobs = int(a.get("jobs", 1) or 1)
        runs = int(a.get("runs") or 0)
        if runs <= 0 or njobs <= 0:
            continue
        # Gleiche Aufteilung wie der Runplaner: Rest auf die ersten Jobs.
        basis, rest = divmod(runs, njobs)
        teile = [basis + 1] * rest + [basis] * (njobs - rest)
        eintrag = je_item.setdefault(
            tid, {"tid": tid, "name": a.get("name") or f"#{tid}",
                  "teile": [], "runs_gesamt": 0})
        eintrag["teile"] += [t for t in teile if t > 0]
        eintrag["runs_gesamt"] += runs
    out = []
    for e in je_item.values():
        if not e["teile"]:
            continue
        cnt = Counter(e["teile"])
        blaupausen = len(e["teile"])
        # Mit Original in der Hand deckt dieses EINEN Job ab.
        kopien = blaupausen - 1 if hat_original else blaupausen
        if kopien <= 0:
            continue          # ein Job - das Original genuegt
        out.append({"tid": e["tid"], "name": e["name"],
                    "kopien": kopien, "blaupausen": blaupausen,
                    "gruppen": sorted(cnt.items(), reverse=True),
                    "runs_gesamt": e["runs_gesamt"]})
    out.sort(key=lambda x: (-x["kopien"], x["name"]))
    return out


def invention_manual_plan(attempts, outcome, datacore_unit_costs, decryptor_cost,
                          job_cost_per_attempt=0.0, successes_needed=None):
    """Umkehrung von invention_attempt_plan: gibt der Nutzer selbst eine
    Versuchszahl vor (statt Ziel-Runs), wie viele Runs/Erfolge er damit im
    Schnitt bekommt + die Gesamtkosten. Wenn `successes_needed` übergeben
    wird, zusätzlich die TATSÄCHLICHE Erfolgswahrscheinlichkeit (Binomial),
    genau die Zahl an Erfolgen oder mehr zu erreichen - nicht nur den Ø."""
    attempts = max(0.0, float(attempts or 0))
    prob = max(0.0, min(1.0, outcome["prob"]))
    expected_successes = attempts * prob
    expected_runs = expected_successes * outcome["runs"]
    dc_cost = sum(datacore_unit_costs or [])
    cost_per_attempt = dc_cost + (decryptor_cost or 0.0) + (job_cost_per_attempt or 0.0)
    total_cost = attempts * cost_per_attempt
    result = {"expected_successes": expected_successes, "expected_runs": expected_runs,
              "total_cost": total_cost, "cost_per_attempt": cost_per_attempt}
    if successes_needed is not None:
        result["confidence_actual"] = _binomial_p_at_least(
            int(round(attempts)), int(successes_needed), prob)
    return result


DEFAULT_INVENTION_TIME_THRESHOLD_DAYS = 3.0   # nur noch Info-Anzeige, kein Auswahlkriterium
_INVENTION_HIGH_STAKES_RUNS = 3               # nur noch Info-Anzeige, kein Auswahlkriterium


def invention_decryptor_options(base_runs, base_prob, target_runs, decryptor_list,
                                datacore_unit_costs, material_cost_per_run_0me,
                                decryptor_price_fn, build_seconds_per_run_0decryptor=None,
                                time_threshold_days=DEFAULT_INVENTION_TIME_THRESHOLD_DAYS):
    """Vergleicht ALLE Decryptoren (inkl. 'Kein Decryptor') nach der GESAMTEN
    ISK-Wirkung: Invention-Kosten (≥75%-Sicherheits-Versuchszahl × Datacores+
    Decryptor) PLUS der Materialkosten, die aus der resultierenden BPC-ME für
    `target_runs` Bau-Runs entstehen. Reine Gesamtgewinn-Optimierung - der
    Decryptor mit dem niedrigsten total_score gewinnt IMMER, ohne Ausnahme.

    (Frühere Versionen hatten hier zusätzlich Zeit-/Risiko-Tiebreaks, die bei
    ISK-mäßig "nahen" Optionen abseits der reinen Kostenrechnung wählten -
    das führte bei teuren Items wie Capitals dazu, dass eine scheinbar
    "kleine" Prozent-Toleranz in Wirklichkeit zig Millionen ISK Unterschied
    bedeutete und das Tool nicht mehr den wirklich gewinnstärksten Decryptor
    vorschlug. Auf Nutzerwunsch entfernt - `build_days`/`is_time_critical`
    werden weiter berechnet und zurückgegeben, dienen aber nur noch der
    Anzeige im Invention-Tab, nicht mehr der Auswahl.)

    material_cost_per_run_0me: Materialkosten EINES Bau-Runs dieses Items bei
    0% ME (aus build_cost mit me=0 nur für dieses Item isoliert) - die Basis,
    auf die die BPC-ME (2% Standard, je nach Decryptor modifiziert) angewandt
    wird. Struktur-/Rig-ME wird hier bewusst NICHT eingerechnet, da sie für
    jeden Decryptor gleich ausfällt und den Vergleich nicht verändert - nur
    der von der Decryptor-Wahl selbst abhängige Unterschied zählt.

    Rückgabe: nach total_score sortierte Liste (günstigster/gewinnstärkster
    zuerst, `out[0]["chosen_reason"]` ist immer "cost") von Dicts: {name,
    decryptor, outcome, successes_needed, expected_attempts, invention_cost,
    material_cost, total_score, actual_runs, waste_runs, build_days,
    is_time_critical, is_high_stakes}."""
    target_runs = max(0, int(target_runs or 0))
    dc_cost = sum(datacore_unit_costs or [])
    out = []
    for name, dv in (decryptor_list or []):
        outcome = invention_outcome(base_runs, base_prob, dv)
        if target_runs > 0:
            successes_needed = -(-target_runs // outcome["runs"])   # aufrunden
        else:
            successes_needed = 0
        prob = max(1e-6, outcome["prob"])
        expected_attempts = successes_needed / prob
        # WICHTIG: für die Kosten-Rechnung dieselbe ≥75%-Sicherheits-Versuchszahl
        # nutzen wie überall sonst im Tool (Kopfzeile/_inv_cost, Invention-Tab-
        # Anzeige) - sonst optimiert "Beste Wahl" den Erwartungswert, während
        # die tatsächliche Kopfzeile (Gewinn gesamt) längst die höhere,
        # realistischere ≥75%-Zahl nutzt und am Ende einen ANDEREN Decryptor
        # günstiger zeigt als den vorgeschlagenen.
        confident_attempts = invention_attempts_for_confidence(
            successes_needed, prob, DEFAULT_INVENTION_CONFIDENCE) or 0
        dcy_tid = dv[4] if dv else None
        dcy_cost = (decryptor_price_fn(dcy_tid) or 0.0) if dcy_tid else 0.0
        invention_cost = confident_attempts * (dc_cost + dcy_cost)
        material_cost = (material_cost_per_run_0me or 0.0) * \
            (1 - outcome["me_pct"] / 100.0) * target_runs
        actual_runs = successes_needed * outcome["runs"]
        build_days = None
        if build_seconds_per_run_0decryptor is not None:
            build_days = (build_seconds_per_run_0decryptor *
                          (1 - outcome["te_pct"] / 100.0) * target_runs) / 86400.0
        out.append({
            "name": name, "decryptor": dv, "outcome": outcome,
            "successes_needed": successes_needed,
            "expected_attempts": expected_attempts,
            "invention_cost": invention_cost, "material_cost": material_cost,
            "total_score": invention_cost + material_cost,
            "actual_runs": actual_runs,
            "waste_runs": max(0, actual_runs - target_runs),
            "build_days": build_days,
        })
    out.sort(key=lambda r: r["total_score"])
    is_time_critical = False
    if build_seconds_per_run_0decryptor is not None and target_runs > 0:
        ref_days = (build_seconds_per_run_0decryptor * (1 - 4 / 100.0) *
                   target_runs) / 86400.0     # "Kein Decryptor" = 4% TE Basis
        is_time_critical = ref_days > time_threshold_days
    is_high_stakes = 0 < target_runs <= _INVENTION_HIGH_STAKES_RUNS
    for r in out:
        r["is_time_critical"] = is_time_critical
        r["is_high_stakes"] = is_high_stakes
        r["chosen_reason"] = "cost"
    return out


def invention_best_decryptor_by_real_cost(type_id, qty, price_fn, recipes, opts,
                                          bp_id, decryptor_list):
    """Testet JEDEN Decryptor mit der ECHTEN production_plan-Rechnung (exakt
    dieselbe Formel, die die Bauplan-Kopfzeile für Material/Job-Kosten/
    Invention/Gewinn nutzt) - statt der Näherung in invention_decryptor_options
    (die nur die eigenen Materialien dieses einen Items isoliert schätzt, ohne
    z.B. mitzurechnen, dass eine höhere ME auch die Job-Installationskosten
    senkt, welche vom Materialwert abhängen). Damit kann das Ranking nicht
    mehr von dem abweichen, was am Ende wirklich in "Gewinn gesamt" steht -
    etwas teurer (ein production_plan-Aufruf pro Decryptor), aber nur bei
    Klick auf "Beste Wahl" nötig, nicht bei jeder Anzeige-Aktualisierung.

    type_id/qty: das TOP-LEVEL-Endprodukt und seine Bauplan-Menge (nicht
    zwingend dasselbe Item wie bp_id - bp_id kann auch eine T2-Zwischen-
    komponente sein, deren Decryptor-Wahl über production_plan korrekt durch
    den ganzen Baum propagiert).

    T3 (emm827): hat die Blaupause MEHRERE Invention-Quellen
    (recipes.invention_quellen, die drei Relic-Qualitaeten), wird jede
    Kombination Quelle x Decryptor durchgerechnet - welche Qualitaet am
    billigsten baut, haengt an den Relic-Marktpreisen (gemessen: bei teurem
    Intact kann Wrecked trotz 3 Runs/14 % gewinnen) und laesst sich nicht
    vorab entscheiden. Bei einer Quelle (T2) bleibt alles wie bisher.

    Rückgabe: nach total_cost sortierte Liste (günstigster/gewinnstärkster
    zuerst) von {name, decryptor, relic, total_cost} - relic ist die
    type_id der getesteten Quelle oder None (eine Quelle/T2)."""
    _quellen = (getattr(recipes, "invention_quellen", None) or {}).get(bp_id) or []
    _relics = [int(q[0]) for q in _quellen] if len(_quellen) > 1 else [None]
    out = []
    for rel in _relics:
        for name, dv in (decryptor_list or []):
            test_opts = dict(opts)
            dm = dict(opts.get("inv_decryptor_map") or {})
            dm[bp_id] = dv
            test_opts["inv_decryptor_map"] = dm
            if rel is not None:
                rm = dict(opts.get("inv_relic_map") or {})
                rm[bp_id] = rel
                test_opts["inv_relic_map"] = rm
            try:
                test_plan = production_plan(type_id, qty, price_fn, recipes, test_opts)
                total_cost = float(test_plan["total_cost"]) if test_plan else float("inf")
            except Exception:
                total_cost = float("inf")
            out.append({"name": name, "decryptor": dv, "relic": rel,
                        "total_cost": total_cost})
    out.sort(key=lambda r: r["total_cost"])
    return out


def skill_time_factor(skills, is_reaction=False):
    """Zeit-Multiplikator aus Skills (kleiner = schneller).
    Fertigung: Industry −4 %/Stufe · Advanced Industry −3 %/Stufe.
    Reaktionen: NUR der Reactions-Skill −4 %/Stufe (Advanced Industry und die
    anderen Industry-Skills wirken laut CCP NICHT auf Reaktionen).
    Die %/Stufe kommen jetzt aus der SDE (_skill_time_bonus_pct), nicht mehr
    hartkodiert."""
    s = _norm_skill_keys(skills)
    if is_reaction:
        rea = s.get(_TIME_SKILL_REACTIONS, 0)
        pct = _skill_time_bonus_pct(_TIME_SKILL_REACTIONS, 4.0) / 100.0
        return max(0.1, 1.0 - pct * rea)
    adv = s.get(_TIME_SKILL_ADV_INDUSTRY, 0)
    ind = s.get(_TIME_SKILL_INDUSTRY, 0)
    pct_adv = _skill_time_bonus_pct(_TIME_SKILL_ADV_INDUSTRY, 3.0) / 100.0
    pct_ind = _skill_time_bonus_pct(_TIME_SKILL_INDUSTRY, 4.0) / 100.0
    return max(0.1, (1.0 - pct_adv * adv) * (1.0 - pct_ind * ind))


def science_time_factor(char_skills, needed_science_skills):
    """Zeit-Multiplikator (<=1) aus den item-spezifischen Science-Skills eines
    Charakters. Jeder von diesem Item benötigte Science-Skill gibt −1 %
    Fertigungszeit pro trainiertem Level. Multiplikativ, wie im Spiel.
    char_skills: {skill_id: level} · needed_science_skills: iterable skill_ids."""
    f = 1.0
    for sid in (needed_science_skills or ()):
        try:
            sid = int(sid)
        except (TypeError, ValueError):
            continue
        lvl = _skill_stufe(char_skills, sid)
        if lvl:
            f *= (1.0 - 0.01 * lvl)
    return f


def job_slots(skills):
    """{skill_id: level} -> (mfg_slots, reaction_slots, science_slots). Basis 1 pro
    Typ; jede Mass-Production-/Mass-Reactions-/Laboratory-Operation-Stufe (+Advanced)
    gibt +1 parallelen Slot. Science-Slots gelten für Invention UND Kopieren.
    Max 11 Fertigungs-, 11 Reaktions- und 11 Science-Slots."""
    s = skills or {}
    mfg = 1 + sum(int(s.get(sid, 0) or 0) for sid in _SLOT_SKILLS_MFG)
    rea = 1 + sum(int(s.get(sid, 0) or 0) for sid in _SLOT_SKILLS_REACTION)
    sci = 1 + sum(int(s.get(sid, 0) or 0) for sid in _SLOT_SKILLS_SCIENCE)
    return mfg, rea, sci


JOB_MAX_SEKUNDEN = 30 * 86400.0      # laenger laeuft im Spiel kein Job


# ===========================================================================
# DIE ECHTEN KOPIEN STATT "ALLE SO KLEIN WIE DIE KLEINSTE" (emm1648).
# Discord 25.12.2026 (Spaceballs 2), Nutzer: "Ja, umbauen". NACHGESTELLT:
# Capital Cargo Bay, 154 Runs, 9 Kopien (5 5 10 10 16 20 35 40 40) - der Run
# planner nahm fuer JEDE Kopie 5 Runs an: 31 Jobs, "split across 31
# blueprints", und 42 h, die es im Spiel nicht gibt (eine Kopie mit 5 Runs
# baut nur einmal 5 Runs; die 40er muessen laenger laufen).
#
# WIE ES JETZT GEHT: der Job traegt die Runs seiner Kopien (`bpc_runs`).
# Sind sie verschieden gross, wird jede benutzte Kopie zu EINEM Posten mit
# ihren eigenen Runs; die Verteilung darunter bleibt Zeile fuer Zeile, wie
# sie ist. Sind alle Kopien gleich gross (oder unbekannt, oder liegt ein
# Original dabei), aendert sich NICHTS.
#
# DIE MATERIALMENGE BLEIBT: die Mengenregel (`je_job_jobs`) rechnet mit
# ceil(Runs / kleinste Kopie) Jobs. Hier werden nie mehr - bei weniger Jobs
# rundet das Spiel seltener auf, das gekaufte Material reicht also.
# ===========================================================================
def kopien_gemischt(jobs, per_item_cap=None, per_item_runs_cap=None):
    """{tid: [Runs je Kopie, groesste zuerst]} fuer die Items, deren eigene
    Kopien VERSCHIEDEN gross sind - nur sie laufen ueber `_mit_kopien`.

    WAECHTER: gerechnet wird nur mit der Liste, wenn der Runs-Deckel des
    Laufs genau ihre kleinste Kopie ist. Kommt er woanders her (erfundene
    Kopien, "Runs/BPC" von Hand, Zusatzkopien), beschreibt die Liste nicht
    diese Kopien.
    ANDERE STUECKZAHL als Kopien (`per_item_cap`): darf der Plan nur einen
    TEIL benutzen (parallele Plaene), gelten die KLEINSTEN - welche der
    andere Plan nimmt, weiss niemand. Mehr als bekannt (Rechnung "eine
    Blaupause mehr") -> die weiteren zaehlen so gross wie die kleinste."""
    aus = {}
    for j in (jobs or []):
        try:
            tid, R = j["tid"], int(j.get("runs") or 0)
            ks = sorted(int(x) for x in (j.get("bpc_runs") or ()) if int(x) >= 1)
            m = int((per_item_runs_cap or {}).get(tid) or 0)
            c = int((per_item_cap or {}).get(tid) or 0) or len(ks)
        except (TypeError, ValueError, KeyError):
            continue
        if R < 1 or len(ks) < 2 or m != ks[0]:
            continue
        hoechstens = -(-R // m)              # so viele Jobs kennt das Material
        ks = (ks[:c] if c <= len(ks)
              else ks + [m] * min(c - len(ks), hoechstens))
        if max(ks) == m:
            continue                         # alle gleich gross: wie bisher
        aus[tid] = sorted(ks, reverse=True)
    return aus


def kopien_teilen(kopien, runs, laenge=None):
    """[[Runs je Job], ...] - je Eintrag EINE Kopie (ihre Jobs laufen
    nacheinander). `laenge` = so viele Runs soll ein Job hoechstens haben;
    ohne Angabe die kuerzeste, die reicht. Nie mehr Jobs als
    ceil(runs / kleinste Kopie).

    REICHEN DIE KOPIEN NICHT, laeuft der Rest in Stuecken der kleinsten
    hinter ihnen weiter: diese Kopien gibt es noch nicht, und niemand weiss,
    wie gross sie werden. Rein."""
    R = int(runs or 0)
    ks = sorted((int(k) for k in (kopien or ()) if int(k) >= 1), reverse=True)
    if R < 1 or not ks:
        return []
    m = ks[-1]
    ks = ks[:-(-R // m)]
    if sum(ks) >= R:
        lo, hi = 1, ks[0]
        while lo < hi:
            _mi = (lo + hi) // 2
            if sum(min(k, _mi) for k in ks) >= R:
                hi = _mi
            else:
                lo = _mi + 1
        L = max(lo, int(laenge or 0))
        aus, rest = [], R
        for k in ks:
            if rest < 1:
                break
            n = min(k, L, rest)
            aus.append([n])
            rest -= n
        return aus
    aus = [[k] for k in ks]
    rest = R - sum(ks)
    while rest > 0:
        n = min(m, rest)
        min(aus, key=sum).append(n)
        rest -= n
    return aus


def _mit_kopien(jobs, chars, kw, mix):
    """`schedule_build` mit den echten Kopien der Items in `mix`.

    1. Lauf: jedes Item so schnell, wie seine Kopien es hergeben - daraus
    folgt, wie lange die Stufe OHNEHIN dauert. 2. Lauf: bis zu dieser Zeit
    (oder der Zielzeit) duerfen die Jobs laenger werden, dann braucht das
    Item weniger Kopien. Wird die Stufe dadurch laenger, bleibt es fuer sie
    beim 1. Lauf."""
    import math
    fuel = set(kw.get("fuel_ids") or ())
    te = kw.get("te_factor", 1.0)
    posten = {j["tid"]: j for j in jobs if j["tid"] in mix}

    def _je_run(j, wahl):
        """Sekunden je Run beim schnellsten (min) / langsamsten (max) Char."""
        rea = j["activity"] == REACTION
        fs = []
        for c in chars:
            ok = (c.get("can_react", True) if rea else
                  c.get("can_end", c.get("can_mfg", True)) if j.get("is_end")
                  else c.get("can_mfg", True))
            if ok:
                fs.append(c.get("react_time" if rea else "mfg_time", 1.0) * (
                    1.0 if rea else science_time_factor(
                        c.get("all_skills") or {}, j.get("sci_skills") or ())))
        return max(1e-9, j["base_time"] * j.get("te_factor", te)
                   * wahl(fs or [1.0]))

    def _lauf(teile):
        neu, echt = [], {}
        k2 = dict(kw)
        cap = dict(kw.get("per_item_cap") or {})
        rcap = dict(kw.get("per_item_runs_cap") or {})
        wer = dict(kw.get("per_item_chars") or {})
        nr = 0
        for j in jobs:
            if j["tid"] not in posten:
                neu.append(j)
                continue
            for bahn in teile[j["tid"]]:
                nr -= 1
                pid = nr - 10 ** 9           # eigene Kennung je Kopie
                neu.append({**j, "tid": pid, "runs": 1, "bpc_runs": None,
                            "base_time": j["base_time"] * sum(bahn),
                            "is_fuel": bool(j.get("is_fuel")
                                            or j["tid"] in fuel)})
                echt[pid] = (j["tid"], list(bahn))
                cap[pid] = rcap[pid] = 1
                if j["tid"] in wer:
                    wer[pid] = wer[j["tid"]]
        k2.update(per_item_cap=cap, per_item_runs_cap=rcap,
                  per_item_chars=(wer or None), kopien_lauf=echt)
        return schedule_build(neu, chars, **k2)

    def _auf_slots(t, j):
        """Hoechstens so viele Kopien wie Slots: 20 kleine Jobs auf 8 Slots
        sind drei Runden, 8 laengere oft schneller."""
        rea = j["activity"] == REACTION
        n = sum(max(0, int(c.get("reaction_slots" if rea else "mfg_slots",
                                 0) or 0)) for c in chars
                if (c.get("can_react", True) if rea
                    else c.get("can_mfg", True)))
        if n < 1 or len(kurz[t]) <= n or sum(mix[t]) < int(j["runs"]):
            return kurz[t]
        lo, hi = 1, max(mix[t])
        while lo < hi:
            _mi = (lo + hi) // 2
            if len(kopien_teilen(mix[t], j["runs"], _mi)) <= n:
                hi = _mi
            else:
                lo = _mi + 1
        return kopien_teilen(mix[t], j["runs"], lo)

    kurz = {t: kopien_teilen(mix[t], j["runs"]) for t, j in posten.items()}
    erst = _lauf(kurz)
    stufe = {a["tid"]: a["stage"] for a in erst["assignments"]}
    breit = {t: _auf_slots(t, j) for t, j in posten.items()}
    if breit != kurz:
        # je Stufe gewinnt, was frueher fertig ist
        zwei = _lauf(breit)
        besser = {s for s, z in zwei["stage_times"].items()
                  if z < erst["stage_times"].get(s, z) - 1.0}
        if besser:
            kurz = {t: (breit[t] if stufe.get(t) in besser else kurz[t])
                    for t in kurz}
            erst = zwei if kurz == breit else _lauf(kurz)
    res = erst
    ziel = kw.get("stage_ziel") or {}
    zeit = {s: max(z, float(ziel.get(s) or 0.0))
            for s, z in erst["stage_times"].items()}
    lang, schlecht = dict(kurz), set()
    for wahl in (min, max):
        # erst mit dem schnellsten Charakter gerechnet, dann - fuer Stufen,
        # die dabei laenger wurden - mit dem langsamsten
        for t, j in posten.items():
            if t not in stufe or (wahl is max and stufe[t] not in schlecht):
                continue
            z = zeit[stufe[t]] / _je_run(j, wahl)
            lang[t] = kopien_teilen(mix[t], j["runs"],
                                    10 ** 9 if math.isinf(z)
                                    else int(z + 1e-9))
        if lang == kurz:
            res = erst
            break
        res = _lauf(lang)
        schlecht = {s for s, z in res["stage_times"].items()
                    if z > zeit[s] + 1.0}
        if not schlecht:
            break
    else:
        for t in posten:
            if stufe.get(t) in schlecht:
                lang[t] = kurz[t]
        res = _lauf(lang)
        if any(z > zeit[s] + 1.0 for s, z in res["stage_times"].items()):
            res = erst
    # Die Untergrenze des Reglers ist die des SCHNELLEN Laufs, die Obergrenze
    # reicht bis zur laengsten Kopie.
    res["stage_min_times"] = dict(erst["stage_min_times"])
    _by = dict(erst["stage_min_by"])
    _echt = {t: (j.get("name") or "", int(j["runs"]), len(kurz[t]))
             for t, j in posten.items()}
    for s, w in list(_by.items()):
        if w.get("tid") in _echt:
            _n, _r, _k = _echt[w["tid"]]
            _by[s] = dict(w, name=_n, runs=_r, slots=_k)
    res["stage_min_by"] = _by
    _mx = dict(erst["stage_max_times"])
    for t, j in posten.items():
        if t in stufe:
            _l = max(sum(b) for b in kopien_teilen(mix[t], j["runs"], 10 ** 9))
            _mx[stufe[t]] = max(_mx[stufe[t]],
                                min(_l * _je_run(j, min), JOB_MAX_SEKUNDEN))
    res["stage_max_times"] = _mx
    return res


# Die Bau-Stufen des Planers in ihrer Reihenfolge.
BAU_STUFEN = ("fuel", "unrefined", "reaction_1", "reaction_2", "component",
              "end")


def schedule_build(jobs, chars, te_factor=1.0, mfg_bp=1, react_bp=1, end_bp=None,
                   fuel_ids=None, per_item_chars=None,
                   per_item_cap=None, per_item_runs_cap=None, stage_ziel=None,
                   kopien_lauf=None, ganz_stufen=()):
    """Verteilt die Runs eines Bauplans auf Charaktere/Slots, damit alles möglichst
    gleichzeitig fertig wird – mit Aufteilung großer Items über mehrere Slots/Chars.
      jobs:  [{tid, name, runs, activity, base_time, is_end, te_factor?}]  (base_time
        = s/Run; optionales te_factor pro Job überschreibt den globalen te_factor
        – für Kategorie-TE wie T1-Hüllen/Fuel Blocks/Tools, die meist voll
        ausgeforscht sind, während das Endprodukt oft 0 % TE hat.)
      chars: [{id, name, mfg_slots, reaction_slots, can_mfg, can_react}]
      mfg_bp / react_bp / end_bp: wie viele Kopien JEDER benötigten Bau-/Reaktions-/
        Endprodukt-Blaupause du hast → so viele parallele Jobs eines Items sind maximal
        möglich. end_bp=None → wie mfg_bp (rückwärtskompatibel).
      per_item_cap: optional {tid: copies} - überschreibt mfg_bp/react_bp/end_bp für
        EINZELNE Items mit der ECHTEN Anzahl deiner Blaupausen dieses Items (z.B. aus
        ESI geladen) - für Items ohne Eintrag gilt weiter die pauschale Stufen-Zahl.
      per_item_runs_cap: optional {tid: max Runs je JOB} - eine BPC hat nur so
        viele Runs (bzw. SDE maxProductionLimit). Das Item wird dann in GANZEN
        Kopien geplant (Einheiten von m Runs, nur die letzte kleiner), die
        nacheinander auf einem Slot laufen koennen. Nutzer 19.09.2026 (Einherji
        II): "Der Runplaner denkt ich kann 17 Stueck mit einem Blueprint bauen
        ... gibts maximal 10 runs" und "moeglichst alle Blueprints am Ende
        verbraucht haben, nicht dass Blueprints mit angefangenen Runs stehen
        bleiben". Zuteilungen tragen dann "max_runs" und "parts".
      stage_ziel: optional {stage: Sekunden} - wie lange diese Stufe LAUFEN
        DARF. Nutzer 24.09.2026: "90 % der Nutzer setzen sich abends an den PC,
        lassen die Reactions laufen und loggen aus [...] am nächsten Tag um
        dieselbe Uhrzeit bauen sie weiter". Eine Stufe, die nachts ohnehin 23
        Stunden Zeit hat, braucht keine zehn Blaupausen mit je einem Run - sie
        braucht so WENIGE Jobs wie möglich, die in der Zeit fertig werden.
        Ohne Eintrag (oder 0) wird nur gestrafft: die Stufe ist ohnehin erst
        fertig, wenn ihr LÄNGSTES Item fertig ist, also dürfen alle kürzeren
        auf genau diese Zeit gestreckt werden - das kostet keine Minute und
        spart Slots und Blaupausen. Eine Zielzeit UNTER der so erreichbaren
        Dauer verkürzt nichts (dann fehlt es an Slots, nicht am Willen).
      ganz_stufen (emm1872): Stufen (`BAU_STUFEN`), in denen gleiche Jobs
        zuletzt moeglichst zu EINEM Charakter getauscht werden - s.
        `_beieinander1648`. Leer = wie frueher (eingefrorene Plaene).
    Modell: drei Stufen nacheinander (Reaktionen → Komponenten → Endprodukt). Je Stufe
    ist jeder Slot eines geeigneten Chars ein „Track“. Ein Item wird über bis zu
    min(bp, #Tracks, runs) Tracks aufgeteilt (längster Job zuerst, auf die am wenigsten
    ausgelasteten Tracks). Zeit ≈ Runs·base_time. Rückgabe: assignments/stage_times/
    total_seconds/per_char."""
    from collections import defaultdict
    if end_bp is None:
        end_bp = mfg_bp
    # VERSCHIEDEN GROSSE KOPIEN (emm1648) - s. `_mit_kopien`. `kopien_lauf`
    # {Kennung: (tid, [Runs je Job])} setzt nur dieser Weg selbst.
    if kopien_lauf is None:
        _mix1648 = kopien_gemischt(jobs, per_item_cap, per_item_runs_cap)
        if _mix1648:
            return _mit_kopien(jobs, chars, {
                "te_factor": te_factor, "mfg_bp": mfg_bp, "react_bp": react_bp,
                "end_bp": end_bp, "fuel_ids": fuel_ids,
                "per_item_chars": per_item_chars, "per_item_cap": per_item_cap,
                "per_item_runs_cap": per_item_runs_cap,
                "stage_ziel": stage_ziel,
                "ganz_stufen": ganz_stufen}, _mix1648)
    # per_item_chars (emm1068): optional {tid: {char_id, ...}} - NUR diese
    # Charaktere haben die Pflicht-Skills fuer das Item. Items ohne Eintrag:
    # jeder angekreuzte Charakter. Wirkt als NACHLAUF je Stufe (s. unten) -
    # ohne Eintrag bleibt die Planung Zeile fuer Zeile wie bisher.
    _skill_ohne = []            # Items, fuer die KEIN angekreuzter Charakter reicht

    def elig(activity, stage=None):
        if activity == REACTION:
            key, flag = "reaction_slots", "can_react"
        else:
            key, flag = "mfg_slots", "can_mfg"
        # ENDPRODUKT = EIGENE ROLLE (emm1128). Ohne `can_end` am Charakter
        # (aeltere Aufrufer, gespeicherte Planer-Eingaben) gilt wie bisher
        # die Bau-Rolle.
        if stage == "end":
            return [(c["id"], c["name"], max(1, int(c.get(key, 0) or 0)))
                    for c in chars
                    if c.get("can_end", c.get("can_mfg", True))]
        # WER ANGEKREUZT IST, IST DABEI (Nutzer-Befund Sitzung 11: drei
        # Bau-Charaktere angekreuzt, alle Komponenten landeten auf EINEM).
        # Frueher stand hier zusaetzlich `and int(c.get(key, 0) or 0) >= 1` -
        # ein Charakter mit 0 Slots fiel damit KOMPLETT aus der Stufe, statt
        # nur wenig Arbeit zu bekommen. Zusammen mit der frueheren Planung
        # nach FREIEN Slots hiess das: wer gerade baute, war im Plan nicht
        # mehr vorhanden. Jetzt zaehlt nur noch das Kreuz; eine fehlende oder
        # 0-Slot-Angabe wird als EIN Slot gelesen, nicht als Ausschluss.
        return [(c["id"], c["name"], max(1, int(c.get(key, 0) or 0)))
                for c in chars if c.get(flag, True)]

    # FUEL IST EINE EIGENE STUFE VOR DEN REAKTIONEN (Nutzer, Sitzung 8:
    # "Fuel brauche ich um die Stufe 1 Reactions zu bauen"). Fuel Blocks sind
    # FERTIGUNGS-Jobs und landeten deshalb bei den Komponenten - also HINTER
    # den Reaktionen, die sie verbrauchen. Wer den Runplaner von oben nach
    # unten abarbeitet, stand damit ohne Treibstoff da.
    # UNREFINED-REAKTIONEN ALS EIGENE STUFE VOR DEN INTERMEDIATES (Nutzer
    # 19.09.2026: "an erster Stelle ueber den Intermediate Reactions - schon
    # aus Zeitgruenden, weil sie mehr Zeit brauchen"; erst danach kann das
    # Unrefined-Produkt reprocesst werden). Job-Feld "is_unrefined".
    stages = {"fuel": [], "unrefined": [], "reaction_1": [], "reaction_2": [],
              "component": [], "end": []}
    _fuel = set(fuel_ids or ())
    for j in jobs:
        if j["activity"] == REACTION and j.get("is_unrefined"):
            stages["unrefined"].append(j)
        elif j["activity"] == REACTION:
            # Stufe 1 (Intermediate) MUSS fertig sein, bevor Stufe 2 (Composite)
            # sie als Zutat verbrauchen kann - deshalb zwei getrennte, nacheinander
            # laufende Phasen statt einer gemeinsamen "reaction"-Phase (die
            # Composite-Jobs vorher fälschlich parallel zu ihren eigenen
            # Zutaten-Reaktionen einplante, statt zu warten, bis die fertig sind).
            tier = j.get("reaction_tier") or 2
            stages["reaction_1" if tier == 1 else "reaction_2"].append(j)
        elif j.get("is_end"):
            stages["end"].append(j)
        elif j.get("is_fuel") or j.get("tid") in _fuel:
            stages["fuel"].append(j)
        else:
            stages["component"].append(j)

    assignments = []
    stage_times = {"fuel": 0.0, "unrefined": 0.0, "reaction_1": 0.0, "reaction_2": 0.0,
                   "component": 0.0, "end": 0.0}
    # WIE KURZ KOENNTE DIESE STUFE? Die gestraffte Dauer OHNE Zielzeit - also
    # das, was mit den vorhandenen Slots ueberhaupt geht. Der Regler in der
    # Oberflaeche beginnt genau dort: links steht die Zeit, die man sowieso
    # braucht, nach rechts verlaengert man sie (Nutzer 24.09.2026).
    stage_min_times = {"fuel": 0.0, "unrefined": 0.0, "reaction_1": 0.0,
                       "reaction_2": 0.0, "component": 0.0, "end": 0.0}
    # WER SETZT DIESE UNTERGRENZE? {stage: {tid, name, runs, slots, seconds}}
    stage_min_by = {}
    # LAENGSTE SINNVOLLE DAUER JE STUFE (emm1171) - das rechte Ende des
    # Reglers im Run planner: alle Runs eines Items auf EINEM Slot. Items in
    # ganzen Kopien lassen sich nicht zusammenfassen und zaehlen mit ihrer
    # heutigen Dauer. Nie unter der Mindestdauer, nie ueber 30 Tage (laenger
    # laeuft im Spiel kein Job).
    stage_max_times = {"fuel": 0.0, "unrefined": 0.0, "reaction_1": 0.0,
                       "reaction_2": 0.0, "component": 0.0, "end": 0.0}
    per_char = defaultdict(float)
    per_char_stage = {}
    job_durs = {}          # (cid, stage) -> Liste einzelner Job-Dauern (Sekunden)
    name_of = {c["id"]: c["name"] for c in chars}

    for stage in ("fuel", "unrefined", "reaction_1", "reaction_2", "component", "end"):
        jlist = stages[stage]
        if not jlist:
            continue
        is_reaction = stage.startswith("reaction") or stage == "unrefined"
        act = REACTION if is_reaction else MANUFACTURING
        if is_reaction:
            bp_cap = max(1, int(react_bp))
        elif stage == "end":
            bp_cap = max(1, int(end_bp))
        else:
            bp_cap = max(1, int(mfg_bp))
        # Pro-Item-Override (echte Blaupausen-Anzahl EINES bestimmten Items,
        # z.B. aus ESI geladen) - hat Vorrang vor der pauschalen Stufen-Zahl.
        _pic = per_item_cap or {}

        def _cap_for(tid):
            v = _pic.get(tid)
            return max(1, int(v)) if v else bp_cap
        _prc = per_item_runs_cap or {}

        def _rcap_for(tid):
            """Max Runs je Job dieses Items - None = kein Limit bekannt."""
            v = _prc.get(tid)
            try:
                v = int(v or 0)
            except (TypeError, ValueError):
                v = 0
            return v if v >= 1 else None
        machines = elig(act, stage)
        if not machines:
            continue
        factor = {c["id"]: (c.get("react_time", 1.0) if is_reaction
                            else c.get("mfg_time", 1.0)) for c in chars}
        # Science-Skill-Zeitbonus PRO (Charakter, Job): jedes Item braucht bestimmte
        # Science-Skills (je −1 %/Level), und jeder Charakter hat andere Level. Nur
        # für Fertigung relevant (Reaktionen haben keine solchen Skills).
        _char_all_skills = {c["id"]: (c.get("all_skills") or {}) for c in chars}
        sci_factor = {}
        if not is_reaction:
            for j in jlist:
                need = j.get("sci_skills") or ()
                if not need:
                    continue
                for c in chars:
                    sci_factor[(c["id"], j["tid"])] = science_time_factor(
                        _char_all_skills.get(c["id"], {}), need)
        # Tracks pro Char gruppiert – ein Item bleibt komplett bei EINEM Char, der
        # dafür bis zu bp_cap seiner Slots nutzt. Verschiedene Items werden über die
        # Chars verteilt (das am wenigsten ausgelastete zuerst).
        # Tracks VERSCHRÄNKT über die Chars aufbauen (round-robin): so verteilt die
        # „am wenigsten ausgelastet zuerst“-Wahl gleiche Last automatisch über mehrere
        # Chars, statt ein Item komplett auf den ersten Char zu legen.
        char_tracks = {cid: [] for cid, _nm, _s in machines}
        tracks = []
        maxslots = max((s for _c, _n, s in machines), default=0)
        for si in range(maxslots):
            for cid, _nm, slots in machines:
                if si < slots:
                    char_tracks[cid].append(len(tracks))
                    tracks.append(cid)
        load = [0.0] * len(tracks)
        tr_runs = defaultdict(float)                 # (track, tid, name) → runs
        item_dur = {}                                # (cid, tid, name) → Sekunden
        tv_by_track = {}                             # (track, tid, name) → Zeit/Run
        # Last je Charakter (für "ganze Items pro Char"-Zuteilung).
        char_load = {cid: 0.0 for cid, _nm, _s in machines}
        cid_slots = {cid: s for cid, _nm, s in machines}
        # RUNS-DECKEL -> GANZE KOPIEN (Nutzer 19.09.2026: "Bei fertig
        # geforschten Blueprints moechte man moeglichst alle Blueprints am
        # Ende verbraucht haben, nicht dass Blueprints mit angefangenen Runs
        # stehen bleiben"). Ein Item mit Deckel m wird in EINHEITEN von m
        # Runs geplant (330 Runs / 10 = 33 Jobs a 10) - die Einheiten werden
        # auf Charaktere und Slots verteilt, nie die Runs einzeln. Nur die
        # letzte Einheit ist kleiner (Rest). Preis: ein Slot kann statt 17
        # Runs (10 + 7) 20 Runs (10 + 10) bekommen - dafuer bleibt keine
        # halbe Kopie liegen. Die Job-Rechnung unten arbeitet mit
        # `runs` = Einheiten und `base_time` = m x Zeit je Run; erst
        # _place_on_tracks rechnet in Runs zurueck.
        _unit = {}                                   # tid -> (m, Runs gesamt)
        _jl = []
        for j in jlist:
            _m = _rcap_for(j["tid"])
            _R0 = int(j["runs"])
            if _m and _R0 >= 1:
                # auch unter dem Deckel: 8 Runs = EINE Kopie mit 8 Runs,
                # nicht 8 Kopien mit je 1 Run (jede davon bliebe angefangen).
                _unit[j["tid"]] = (_m, _R0)
                _jl.append({**j, "runs": -(-_R0 // _m), "base_time": j["base_time"] * _m})
            else:
                _jl.append(j)
        jlist = _jl
        tr_chunks = {}                               # (track, tid, name) → Runs je Job

        def _place_on_tracks(track_ids, tid, name, R, tbase):
            """Verteilt R Runs eines Items auf die gegebenen Tracks (Wasserfüllung),
            aktualisiert load/tr_runs. Gibt die Dauer (max belegte Zeit) zurück.
            Bei einem Item mit Runs-Deckel ist R die Zahl der EINHEITEN (ganze
            Kopien) und tbase die Zeit je Einheit."""
            P = len(track_ids)
            if P < 1:
                return 0.0
            tv = [tbase * factor.get(tracks[i], 1.0)
                  * sci_factor.get((tracks[i], tid), 1.0) for i in track_ids]
            lo = min(load[i] for i in track_ids)
            hi = max(load[i] for i in track_ids) + R * max(tv)
            for _ in range(60):
                T = (lo + hi) / 2
                cap = sum(max(0.0, (T - load[track_ids[k]]) / tv[k]) for k in range(P))
                if cap >= R:
                    hi = T
                else:
                    lo = T
            T = hi
            rf = [max(0.0, (T - load[track_ids[k]]) / tv[k]) for k in range(P)]
            ri = [int(x) for x in rf]
            for k in sorted(range(P), key=lambda k: -(rf[k] - ri[k]))[:R - sum(ri)]:
                ri[k] += 1
            _um = _unit.get(tid)
            if _um:
                # Einheiten -> Runs: jede Einheit ist eine volle Kopie (m
                # Runs); der Rest (letzte Einheit) liegt auf dem Slot, der
                # am spaetesten fertig wuerde - dort spart er am meisten.
                _m, _R0 = _um
                _rem = _R0 % _m
                runs_k = [ri[k] * _m for k in range(P)]
                chunks_k = [[_m] * ri[k] for k in range(P)]
                if _rem and sum(ri) > 0:
                    _kr = max((k for k in range(P) if ri[k] >= 1),
                              key=lambda k: (load[track_ids[k]] + ri[k] * tv[k], -k))
                    runs_k[_kr] -= (_m - _rem)
                    chunks_k[_kr][-1] = _rem
                tv_run = [x / _m for x in tv]
            else:
                runs_k = list(ri)
                chunks_k = [[ri[k]] for k in range(P)]
                tv_run = tv
            dur = 0.0
            for k, ti in enumerate(track_ids):
                if ri[k] < 1:
                    continue
                _d = runs_k[k] * tv_run[k]
                load[ti] += _d
                tr_runs[(ti, tid, name)] += runs_k[k]
                tr_chunks[(ti, tid, name)] = list(chunks_k[k])
                tv_by_track[(ti, tid, name)] = tv_run[k]
                key = (tracks[ti], tid, name)
                item_dur[key] = max(item_dur.get(key, 0.0), _d)
                dur = max(dur, _d)
            return dur

        jobs_sorted = sorted(jlist, key=lambda x: -(x["runs"] * x["base_time"]
                                                    * x.get("te_factor", te_factor)))

        # ===== Phase 1: Items als GANZES auf die Chars verteilen (Balance) =====
        # Jedes Item kommt komplett zu einem Char (kein BPO-Schieben). Zuteilung
        # nach geschätzter Last, längstes Item zuerst an den am wenigsten belasteten
        # Char. Split eines Items über mehrere Chars nur, wenn es allein den Plan
        # massiv verlängern würde (>1.5x faire Ziel-Last).
        n_chars = max(1, len(char_load))
        total_slots = len(tracks)
        n_items = len([j for j in jobs_sorted if int(j["runs"]) >= 1])

        def _hoechst_slots(tid, R):
            """(emm1619) Hoechstens so viele Slots darf EIN Item belegen -
            dieselbe Grenze in ALLEN Verteilwegen: Kopien-Items und
            Reaktionen alle, Bauteile 2 x der groesste Charakter. Mit dieser
            Zahl rechnet die Mengenregel (`je_job_regel`); der Weg "mehr
            Sorten als Slots" kannte sie nicht - gemessen 6 bis 26 Stueck
            Material zu wenig."""
            if tid in _unit or is_reaction:
                return R
            return max(1, 2 * max((s for _c, _n, s in machines), default=1))

        # ----- 1-WELLE-MODUS (Priorität des Nutzers): alle Slots als EIN Pool -----
        # Wenn mind. so viele Slots wie Items da sind, passt (mit Aufteilung großer
        # Items) alles in EINE Welle. Dann verteilen wir die Jobs global über ALLE
        # Slots aller Chars, statt Items fest an je einen Char zu binden. So bleibt
        # kein Slot leer und niemand muss eine zweite Welle fahren.
        if total_slots >= n_items and n_items > 0:
            # Jedes Item bekommt zunächst so viele Slots, wie es fair braucht
            # (proportional zur Arbeit), mind. 1, höchstens bp_cap bzw. Runs.
            work_of = {}
            for j in jobs_sorted:
                R = int(j["runs"])
                if R < 1:
                    continue
                tb = j["base_time"] * j.get("te_factor", te_factor)
                work_of[j["tid"]] = R * tb
            total_w = sum(work_of.values()) or 1.0
            # Slot-Budget je Item proportional zur Arbeit, gerundet, dann auf die
            # verfügbaren Slots einpegeln. WICHTIG (korrigiert): zusätzlich auf
            # höchstens 2 Charaktere Kapazität deckeln (der bisherige Deckel war
            # nur die Blaupausen-Kopien-Zahl - wer viele BPCs per ESI geladen hat,
            # bekam dadurch ein Budget quer über 5+ Charaktere, obwohl 1-2 Chars
            # mit voll ausgelasteten Slots dasselbe in vergleichbarer Zeit
            # geschafft hätten, nur ohne die Blaupausen/Material auf 5 Leute
            # verteilen zu müssen).
            max_char_slots = max((s for _c, _n, s in machines), default=1)
            max_reasonable = max(1, 2 * max_char_slots)

            def _deckel_slots(tid):
                # GANZE KOPIEN (Nutzer 19.09.2026: "ich kann nicht 18
                # Blueprints laufen lassen ... auf andere Charaktere
                # verteilen"): ein Item mit Runs-Deckel darf ALLE Slots aller
                # angekreuzten Charaktere nutzen - die Kopien liegen ohnehin
                # getrennt vor, der 2-Charaktere-Deckel gilt hier nicht.
                # REAKTIONEN SIND IMMER ORIGINALE (emm627, Nutzer 23.10.2026:
                # "es kann nicht sein dass ein Reaction formula ploetzlich 20
                # Tage dauert weil die freien Charaktere nicht genutzt
                # werden"): Reaction-Formula-Blaupausen lassen sich laut
                # Spielmechanik nie kopieren (Nutzer-Bestaetigung, s. emm625) -
                # jede eigene Blaupause ist ein eigenes Original mit
                # unbegrenzten Runs, genau wie ein BPC-Original oben. Der
                # 2-Charaktere-Deckel unten ist fuer KOMPONENTEN gedacht, wo
                # mehr Material auf mehr Charaktere verteilen ein echter
                # Nachteil ist - bei Reaktionen nicht: mehr eigene
                # Original-Blaupausen duerfen auch mehr Charaktere
                # gleichzeitig nutzen, sonst bleiben freie Reaktionsslots
                # ungenutzt stehen, waehrend die Stufe unnoetig lange dauert.
                return R if (tid in _unit or is_reaction) else max_reasonable
            budget = {}
            for j in jobs_sorted:
                R = int(j["runs"])
                if R < 1:
                    continue
                cap_i = min(int(_cap_for(j["tid"])), R, _deckel_slots(j["tid"]))
                want = max(1, round(total_slots * work_of[j["tid"]] / total_w))
                budget[j["tid"]] = min(want, cap_i)
            # Rest-Slots (falls Summe < total_slots) an die Items mit der höchsten
            # Zeit-pro-Slot geben (die profitieren am meisten), bis alles verteilt
            # oder alle bei bp_cap/Runs sind.
            def _slot_used():
                return sum(budget.values())
            guard = 0
            while _slot_used() < total_slots and guard < total_slots * 4:
                guard += 1
                best = None; best_t = -1
                for j in jobs_sorted:
                    R = int(j["runs"])
                    if R < 1:
                        continue
                    s = budget[j["tid"]]
                    if s >= min(int(_cap_for(j["tid"])), R, _deckel_slots(j["tid"])):
                        continue
                    tb = j["base_time"] * j.get("te_factor", te_factor)
                    t_per = (R * tb) / s
                    if t_per > best_t:
                        best_t = t_per; best = j["tid"]
                if best is None:
                    break
                budget[best] += 1
            # ===== ZIELZEIT / STRAFFUNG (Nutzer 24.09.2026) =====
            # BIS HIERHER wurde so breit wie moeglich verteilt - das ergibt die
            # SCHNELLSTE Stufe, aber auch zehn Blaupausen mit je einem Run.
            # Die Stufe ist jedoch erst fertig, wenn ihr LAENGSTES Item fertig
            # ist; jedes kuerzere darf bis dahin gestreckt werden, ohne dass
            # der Plan eine Minute spaeter fertig ist. Genau das passiert hier:
            # jedes Item behaelt nur so viele Slots, wie es fuer die Zeit T
            # braucht. T ist die Dauer der Stufe - oder die Zielzeit des
            # Nutzers, wenn er mehr Zeit hat als noetig (nachts, ueber Tage).
            # EINE ZIELZEIT UNTER DER ERREICHBAREN DAUER AENDERT NICHTS: mehr
            # Slots als hier verteilt gibt es nicht, also waere jede kuerzere
            # Zahl ein Versprechen, das der Plan nicht halten kann.
            # DIE ZEIT JE RUN, WIE DER SLOT SIE WIRKLICH SIEHT (Nutzer
            # 25.09.2026, planer_diagnose.txt nachgestellt: "as fast as
            # possible" zeigte 7 h, das Spiel 5 h 36 m; "23 h eingestellt"
            # ergab 15 h 26 m). `work_of` rechnet mit base_time x TE - OHNE
            # den Zeitfaktor des Charakters (Reactions V = x0.8, bei ihm
            # 6'318 s statt 5'054 s je Run). Damit war jede Mindestdauer
            # ein Viertel zu lang und die Straffung hielt ein Slot mehr als
            # noetig (66 Runs: ceil(66x6318/82800) = 6 Slots a 11 Runs =
            # 15 h 26 m statt 5 Slots a 14 Runs = 19 h 40 m). Hier zaehlt
            # der SCHNELLSTE zulaessige Charakter - er bekommt die Slots
            # auch zuerst (char_cycle unten ist nach factor sortiert).
            # Und: eine Kopie faehrt GANZE Runs. 66 Runs auf 19 Kopien sind
            # 4 Runs auf der vollsten, nicht 3,47 - die Stufe dauert
            # 4 x 5'054 s = 5 h 37 m, exakt was das Spiel zeigt.
            def _sek_je_run(j):
                _tb = j["base_time"] * j.get("te_factor", te_factor)
                _fb = min((factor.get(_c, 1.0)
                           * sci_factor.get((_c, j["tid"]), 1.0)
                           for _c, _n, _s in machines), default=1.0)
                return _tb * _fb

            def _einheiten(tid, U, s):
                """Laengster Slot in EINHEITEN. (emm1808) Bei ganzen Kopien
                ist die letzte nur angebrochen: 3 Runs auf einer 10er-Kopie
                galten als 10 Runs - die Mindestdauer der Stufe war zu lang,
                und die uebrigen Items wurden auf diese falsche Zeit
                gestreckt (weniger Slots, Stufe unnoetig laenger)."""
                n = math.ceil(U / s)
                _m, _R0 = _unit.get(tid) or (1, 0)
                if _R0 % _m and (U - 1) % s == 0:
                    # nur EIN Slot hat n Einheiten, und seine letzte ist
                    # die angebrochene
                    return max(n - 1 if s > 1 else 0, n - 1 + (_R0 % _m) / _m)
                return n
            _dauer_st = 0.0
            _wer_st = None
            for j in jobs_sorted:
                _s0 = budget.get(j["tid"]) or 0
                if _s0 >= 1 and work_of.get(j["tid"]):
                    _d_j = (_einheiten(j["tid"], int(j["runs"]), _s0)
                            * _sek_je_run(j))
                    if _d_j > _dauer_st:
                        # WER BREMST? (Nutzer 24.09.2026: "es ist mir nicht
                        # moeglich, bei Composite Reactions 2 Stunden
                        # einzustellen".) Eine Untergrenze ohne Begruendung
                        # sieht aus wie eine Sperre. Der Verursacher ist das
                        # Item mit der laengsten Arbeit je Slot - genau das,
                        # was auch die Stufendauer setzt.
                        _dauer_st = _d_j
                        _wer_st = (j["tid"], j.get("name") or "", int(j["runs"]),
                                   _s0)
            if _wer_st is not None:
                stage_min_by[stage] = {
                    "tid": _wer_st[0], "name": _wer_st[1],
                    "runs": _wer_st[2], "slots": _wer_st[3],
                    "seconds": _dauer_st}
            stage_min_times[stage] = _dauer_st
            _max_st = _dauer_st
            for j in jobs_sorted:
                _s0 = budget.get(j["tid"]) or 0
                if (_s0 >= 1 and work_of.get(j["tid"])
                        and j["tid"] not in _unit):
                    _max_st = max(_max_st, int(j["runs"]) * _sek_je_run(j))
            stage_max_times[stage] = max(_dauer_st,
                                         min(_max_st, 30 * 86400.0))
            if _dauer_st > 0:
                _T_st = max(_dauer_st, float((stage_ziel or {}).get(stage) or 0.0))
                for j in jobs_sorted:
                    _tid_st = j["tid"]
                    _s0 = budget.get(_tid_st) or 0
                    if _s0 <= 1 or not work_of.get(_tid_st):
                        continue
                    # GANZE KOPIEN WERDEN NICHT GESTRAFFT (Nutzer-Befund
                    # 24.09.2026: "bei Endprodukt hat Peanut Motor 2 Wellen
                    # bekommen, warum? da gibt es noch mehr Charaktere zur
                    # Auswahl [...] da koennte man sich die 2. Welle sparen").
                    # Bei einem Item mit Runs-Deckel liegt die ZAHL DER JOBS
                    # fest - 13 Kopien a 4 Runs bleiben 13 Jobs, ob sie
                    # nebeneinander oder nacheinander laufen. Weniger Slots
                    # sparen dort also keine einzige Blaupause; sie zwingen
                    # denselben Charakter nur, spaeter noch einmal ranzugehen
                    # (die zweite Welle). Gespart wird nur, wo der Planer die
                    # Runs wirklich zusammenfassen kann.
                    if _tid_st in _unit:
                        continue
                    # WIE VIELE GANZE RUNS PASSEN IN T? So viele bekommt jede
                    # Kopie, und daraus folgt die Zahl der Kopien. So bleibt
                    # die Stufe unter T (ceil(R/n) x t <= T), und bei 23 h
                    # Ziel bekommt eine Kopie 16 Runs a 1 h 24 m = 22 h 28 m
                    # statt 11 (Nutzer: "obwohl man bis auf 3 Tage+
                    # hochschrauben koennte"). 1e-9: sonst macht ein
                    # Rundungsrest aus genau passenden Runs einen Run weniger.
                    # "SO LANGE WIE MOEGLICH" IST UNENDLICH (emm562, Nutzer-
                    # Absturz 16.10.2026 auf Discord: "OverflowError: cannot
                    # convert float infinity to integer" beim Oeffnen JEDES
                    # Plans - die Zielzeit gilt fuer alle Plaene, und aendern
                    # laesst sie sich nur im Runplaner eines offenen Plans).
                    # `_runplan_ziel_sekunden` liefert bewusst float("inf");
                    # inf / t ist inf, und int(floor(inf)) wirft. Unendlich
                    # Zeit heisst: EINE Kopie faehrt alle Runs - genau das
                    # meint die Einstellung ("so wenige Jobs wie moeglich").
                    # 1.1.2 stuerzt genauso (gemessen am Backup-Quelltext).
                    if math.isinf(_T_st):
                        _je = max(1, int(j["runs"]))
                    else:
                        _je = max(1, int(math.floor(_T_st / _sek_je_run(j) + 1e-9)))
                    _noetig = max(1, int(math.ceil(int(j["runs"]) / _je)))
                    if _noetig < _s0:
                        budget[_tid_st] = _noetig
            # Jetzt die Slots (Tracks) den Items zuweisen. WICHTIG (korrigiert):
            # NICHT mehr strikt round-robin pro einzelnem Slot - das hat ein Item
            # unnötig über ALLE Chars verteilt, selbst wenn ein einzelner Char mit
            # genug freien Slots die komplette Menge genauso schnell geschafft
            # hätte (z.B. 19 Runs auf EINEM 10-Slot-Char in 2 Wellen statt auf 7
            # Chars mit je nur 1 belegten Slot - gleiche Zeit, aber plötzlich
            # müssen Blueprint UND Material zu 7 statt zu 1-2 Chars geschoben
            # werden). Jetzt: der aktuell schnellste Char mit noch freien Slots
            # bekommt so viele Slots wie er hat, ERST wenn er ausgeschöpft ist,
            # kommt der nächste dran - Streuung über mehrere Chars passiert
            # weiterhin automatisch, aber nur wenn wirklich nötig (Item braucht
            # mehr Slots, als ein einzelner Char hat, oder der nächste Char in
            # der Zuteilungsreihenfolge ist für ein ANDERES Item dran, weil
            # dieser hier schon ausgelastet ist).
            tracks_by_char = {}
            for i in range(len(tracks)):
                tracks_by_char.setdefault(tracks[i], []).append(i)
            char_cycle = sorted(tracks_by_char.keys(),
                               key=lambda c: factor.get(c, 1.0))
            free_ptr = {c: 0 for c in char_cycle}
            ci = 0
            # GESCHICHTE DIESER STELLE: emm625 (21.10.2026) verteilte die
            # durch die Straffung gekuerzten 1-Slot-Items bewusst BREIT (Start
            # auf dem Char mit den wenigsten Items), damit nicht alles auf
            # Elrasier landet. emm737 (27.10.2026) dreht das auf Nutzer-Wunsch
            # um ("Charakter-Slots sparen ist wichtig!") - die Startwahl steht
            # jetzt IN der Schleife unten; dieser Absatz blieb nur als
            # Begruendung, warum es die Zyklus-Reihenfolge allein nicht tut.

            def _next_free_track():
                nonlocal ci
                for _ in range(len(char_cycle)):
                    c = char_cycle[ci % len(char_cycle)]
                    if free_ptr[c] < len(tracks_by_char[c]):
                        ti = tracks_by_char[c][free_ptr[c]]
                        free_ptr[c] += 1
                        return ti
                    ci += 1   # dieser Char ist ausgeschöpft -> erst DANN weiter
                return None

            # Items nach Arbeit absteigend zuweisen (große zuerst -> streuen breit).
            for j in sorted(jobs_sorted, key=lambda x: -work_of.get(x["tid"], 0)):
                R = int(j["runs"])
                if R < 1:
                    continue
                s = budget[j["tid"]]
                # SLOTS FUELLEN, NICHT STREUEN (emm737, Nutzer 27.10.2026,
                # T1-Battlecruiser-Buendel: "von jedem Char wird nur 2 der
                # Bauslots verwendet, anstatt alle 10 ... wenn ich 12
                # verschiedene Schiffe habe, soll der Runplaner 10 BPOs auf
                # Char 1 setzen und 2 auf Char 2 - Charakter-Slots sparen
                # ist wichtig!"). Vorher (emm625) startete jedes Item auf dem
                # Char mit den WENIGSTEN Items - das gab 12 Jobs auf 8
                # Chars. Jetzt zaehlt die ZAHL DER BENUTZTEN CHARAKTERE:
                #   1. ein schon ANGEFANGENER Char, der das Item (s Slots)
                #      noch ganz aufnimmt - der knappste davon (eng packen);
                #   2. sonst ein frischer Char: der mit den MEISTEN freien
                #      Slots, denn auf den grossen passen auch die naechsten
                #      Items noch (kleinste-zuerst benutzte bei 3/10/5 Slots
                #      und sechs Schiffen ZWEI Chars, obwohl alle sechs auf
                #      den 10er passen - gemessen, Fable-Nachpruefung);
                #   3. passt es nirgends ganz, startet es auf dem ersten Char
                #      mit freien Slots (char_cycle) und laeuft von dort auf
                #      den naechsten ueber.
                # Gleichstand -> Reihenfolge von char_cycle (schnellster
                # zuerst). Die Zahl der Slots je Item (budget) bleibt
                # unveraendert, also aendert sich die Stufendauer nicht.
                _free_n = {c: len(tracks_by_char[c]) - free_ptr[c]
                           for c in char_cycle}
                _start_cands = [c for c in char_cycle if _free_n[c] > 0]
                if _start_cands:
                    _fit = [c for c in _start_cands if _free_n[c] >= s]
                    _benutzt = [c for c in _fit if free_ptr[c] > 0]
                    if _benutzt:
                        _start_c = min(_benutzt,
                                       key=lambda c: (_free_n[c],
                                                      char_cycle.index(c)))
                    elif _fit:
                        _start_c = max(_fit,
                                       key=lambda c: (_free_n[c],
                                                      -char_cycle.index(c)))
                    else:
                        _start_c = _start_cands[0]
                    ci = char_cycle.index(_start_c)
                use = []
                for _ in range(s):
                    ti = _next_free_track()
                    if ti is None:
                        break
                    use.append(ti)
                if not use:
                    ti = _next_free_track()
                    if ti is not None:
                        use = [ti]
                if not use and tracks:
                    # SLOTS ERSCHOEPFT - trotzdem einplanen (Fund Sitzung 7,
                    # beim Blackbird-Vorfall aufgefallen): frueher blieb `use`
                    # leer und das Item fiel STILL aus dem Runplaner heraus -
                    # 6 gebrauchte Blackbird-Runs waren schlicht nicht mehr da,
                    # ohne Hinweis. Ein Slot kann zwei Items nacheinander
                    # fahren; der am wenigsten belastete Track ist dafuer die
                    # ehrlichste Wahl (das Item laeuft dort in einer spaeteren
                    # Welle). Lieber eine zweite Welle zeigen als Arbeit
                    # verschweigen (Regel 6).
                    use = [min(range(len(tracks)), key=lambda i: load[i])]
                if use:
                    tbase = j["base_time"] * j.get("te_factor", te_factor)
                    _place_on_tracks(use, j["tid"], j["name"], R, tbase)
            # Fertig für diese Stufe – agg/Rückgabe unten übernimmt.
            _single_wave = True
        else:
            _single_wave = False

        fair_target = 0.0
        if not _single_wave:
            total_work = 0.0
            for j in jobs_sorted:
                R0 = int(j["runs"])
                if R0 < 1:
                    continue
                tb0 = j["base_time"] * j.get("te_factor", te_factor)
                total_work += (R0 * tb0) / max(1, _cap_for(j["tid"]))
            fair_target = total_work / n_chars if n_chars else total_work
        # char_items[cid] = Liste von (tid, name, runs, tbase, split_over_chars?)
        char_items = {cid: [] for cid, _nm, _s in machines}
        est_load = {cid: 0.0 for cid, _nm, _s in machines}
        split_jobs = []      # Items, die über mehrere Chars gesplittet werden
        if not _single_wave:
          for j in jobs_sorted:
            R = int(j["runs"])
            if R < 1:
                continue
            tbase = j["base_time"] * j.get("te_factor", te_factor)
            _sf = lambda c: factor.get(c, 1.0) * sci_factor.get((c, j["tid"]), 1.0)
            cand = sorted(est_load.keys(),
                          key=lambda c: (est_load[c], tbase * _sf(c)))
            best_cid = cand[0]
            # grobe Item-Dauer auf bp_cap eigenen Slots (für Split-Entscheidung)
            item_time = (R * tbase * _sf(best_cid)) / max(1, _cap_for(j["tid"]))
            if len(char_load) > 1 and fair_target > 0 and item_time > fair_target * 1.5:
                split_jobs.append(j)          # später über alle Chars verteilen
            else:
                char_items[best_cid].append((j["tid"], j["name"], R, tbase))
                est_load[best_cid] += item_time

        # ===== Phase 2: pro Char die SLOTS zuweisen =====
        # Ziel (deine Priorität): ALLE Items eines Chars sollen in EINE Welle passen
        # -> jedes Item bekommt erst 1 Slot. Übrige freie Slots dann auf die längsten
        # Items verteilen (bis zu bp_cap pro Item), um Zeit zu sparen.
        for cid, items in char_items.items():
            cslots = cid_slots[cid]
            my_tracks = char_tracks[cid]
            if not items:
                continue
            n_items = len(items)
            # Slot-Budget je Item bestimmen.
            slots_per_item = {}
            if n_items >= cslots:
                # Mehr (oder gleich viele) Items als Slots -> jedes 1 Slot, der Rest
                # läuft in weiteren Wellen (unvermeidbar).
                for (tid, nm, R, tb) in items:
                    slots_per_item[(tid, nm)] = 1
            else:
                # Alle Items passen gleichzeitig: jedes mind. 1 Slot.
                for (tid, nm, R, tb) in items:
                    slots_per_item[(tid, nm)] = 1
                free = cslots - n_items
                # Freie Slots auf die Items verteilen, die am meisten davon
                # profitieren (längste Rest-Zeit pro belegtem Slot), bis bp_cap.
                while free > 0:
                    # aktuelle Zeit je Item = R*tb / slots
                    best = None; best_time = -1
                    for (tid, nm, R, tb) in items:
                        s = slots_per_item[(tid, nm)]
                        if s >= min(_cap_for(tid), R):        # nicht über bp_cap / runs
                            continue
                        cur = (R * tb) / s
                        if cur > best_time:
                            best_time = cur; best = (tid, nm)
                    if best is None:
                        break
                    slots_per_item[best] += 1
                    free -= 1
            # Items auf ihre zugewiesenen Slots legen (die Tracks des Chars).
            next_track = 0
            for (tid, nm, R, tb) in items:
                s = slots_per_item[(tid, nm)]
                use = my_tracks[next_track:next_track + s]
                if not use:            # Slots erschöpft (mehr Items als Slots)
                    use = [my_tracks[next_track % len(my_tracks)]]
                _place_on_tracks(use, tid, nm, R, tb)
                next_track = (next_track + s)
                if next_track >= len(my_tracks):
                    next_track = 0     # nächste Welle auf denselben Slots
        # Gesplittete Items über alle Chars verteilen. WICHTIG: nicht stur die
        # bp_cap leersten Tracks nehmen (die liegen oft alle auf EINEM leeren Char
        # -> das Item landet doch nur dort). Stattdessen die Slots über möglichst
        # VIELE verschiedene Chars streuen, damit die Last sich verteilt. bp_cap
        # (= besessene Blueprints/Kopien) bleibt die harte Obergrenze paralleler
        # Jobs – wir splitten nie auf mehr Slots, als du Blaupausen hast.
        for j in split_jobs:
            R = int(j["runs"]); tbase = j["base_time"] * j.get("te_factor", te_factor)
            P = max(1, min(_cap_for(j["tid"]), len(tracks), R,
                           _hoechst_slots(j["tid"], R)))
            # Tracks nach Char gruppieren, innerhalb jedes Chars nach Last sortiert.
            by_char = {}
            for i in range(len(tracks)):
                by_char.setdefault(tracks[i], []).append(i)
            for cid in by_char:
                by_char[cid].sort(key=lambda i: load[i])
            # Chars nach aktueller Char-Last (leerster zuerst) durchgehen und
            # reihum je einen Slot picken (round-robin), bis P Slots gewählt sind.
            char_order = sorted(by_char.keys(),
                                key=lambda c: min((load[i] for i in by_char[c]),
                                                  default=0.0))
            picks = []
            ptr = {c: 0 for c in by_char}
            while len(picks) < P:
                progressed = False
                for c in char_order:
                    if len(picks) >= P:
                        break
                    lst = by_char[c]
                    if ptr[c] < len(lst):
                        picks.append(lst[ptr[c]]); ptr[c] += 1
                        progressed = True
                if not progressed:
                    break
            _place_on_tracks(picks, j["tid"], j["name"], R, tbase)

        # ===== MEHR SORTEN ALS SLOTS (emm1619) =====
        # Der Weg oben bindet jedes Item an EINEN Charakter und gibt ihm
        # EINEN Slot, sobald der Charakter so viele Items wie Slots hat - ein
        # langes Bauteil bleibt dann allein auf seinem Slot, egal wie viele
        # Blaupausen es gibt. GEMESSEN: 53 Sorten auf 51 Slots 29,6 Tage,
        # moeglich 8,1 (mit 54 Slots waren es schon immer rund 8). Deshalb
        # wird eine zweite Verteilung gerechnet: kuerzeste Dauer T, bei der
        # jedes Item in so WENIGEN Jobs laeuft, wie T erlaubt (nie mehr als
        # Blaupausen da sind), laengste Jobs zuerst auf den Slot, der sie am
        # fruehesten fertig hat. Genommen wird sie nur, wenn die Stufe
        # dadurch wirklich kuerzer wird.
        def _dicht_packen(T_max):
            import heapq
            _pic = per_item_chars or {}
            _cids = [cid for cid, _nm, _s in machines]
            _posten = []
            for j in jobs_sorted:
                R = int(j["runs"])
                if R < 1:
                    continue
                _tb = j["base_time"] * j.get("te_factor", te_factor)
                _erl = _pic.get(j["tid"])
                _cs = [c for c in _cids if _erl is None or c in _erl] or _cids
                _tv = {c: _tb * factor.get(c, 1.0)
                       * sci_factor.get((c, j["tid"]), 1.0) for c in _cs}
                _posten.append((j, R, _tv, max(_tv.values()),
                                max(1, min(int(_cap_for(j["tid"])), R,
                                           _hoechst_slots(j["tid"], R),
                                           sum(cid_slots[c] for c in _cs)))))

            def _versuch(T):
                _teile = []
                for j, R, _tv, _lang, _cap in _posten:
                    _je = int(math.floor(T / _lang + 1e-9)) if _lang > 0 else R
                    if _je < 1:
                        return None
                    _n = max(1, -(-R // _je))
                    if _n > _cap:
                        return None
                    _b, _x = divmod(R, _n)
                    _teile.append(((_b + (1 if _x else 0)) * _lang, j, _tv,
                                   [_b + 1] * _x + [_b] * (_n - _x)))
                _teile.sort(key=lambda z: -z[0])
                _frei = {c: [(0.0, i) for i in char_tracks[c]] for c in _cids}
                _leg, _ende = [], 0.0
                for _d, j, _tv, _runs in _teile:
                    _weg = []
                    for _r in _runs:
                        # je Job ein eigener Slot (eine Blaupause faehrt nur
                        # einen Job zur Zeit) - belegte kommen danach zurueck
                        _c = min((c for c in _tv if _frei[c]),
                                 key=lambda c: _frei[c][0][0] + _r * _tv[c],
                                 default=None)
                        if _c is None:
                            return None
                        _l, _i = heapq.heappop(_frei[_c])
                        _l += _r * _tv[_c]
                        if _l > T * 1.0001:
                            return None
                        _ende = max(_ende, _l)
                        _weg.append((_c, (_l, _i)))
                        _leg.append((_i, j, _r, _tv[_c]))
                    for _c, _e in _weg:
                        heapq.heappush(_frei[_c], _e)
                return _ende, _leg
            _lo, _hi, _gut = 0.0, float(T_max), None
            for _ in range(14):
                _mitte = (_lo + _hi) / 2
                _v = _versuch(_mitte)
                if _v is None:
                    _lo = _mitte
                else:
                    _gut, _hi = _v, _mitte
            return _gut

        if not _single_wave and tr_chunks:
            _alt1619 = max(load) if load else 0.0
            _neu1619 = _dicht_packen(_alt1619 * 0.98) if _alt1619 > 0 else None
            if _neu1619 is not None:
                load[:] = [0.0] * len(tracks)
                for _d1619 in (tr_runs, tr_chunks, tv_by_track, item_dur):
                    _d1619.clear()
                for _i, j, _r, _tvx in _neu1619[1]:
                    _k = (_i, j["tid"], j["name"])
                    _um = _unit.get(j["tid"])
                    if _um:
                        # Einheiten sind ganze Kopien; der Rest kommt unten
                        _m, _R0 = _um
                        _ch, _tvr = [_m] * _r, _tvx / _m
                    else:
                        _ch, _tvr = [_r], _tvx
                    tr_chunks.setdefault(_k, []).extend(_ch)
                    tr_runs[_k] = tr_runs.get(_k, 0.0) + sum(_ch)
                    tv_by_track[_k] = _tvr
                    load[_i] += sum(_ch) * _tvr
                # die letzte Kopie eines Items ist kleiner (Rest-Runs)
                for _tid, (_m, _R0) in _unit.items():
                    _rest = _R0 % _m
                    _ks = [k for k in tr_chunks if k[1] == _tid]
                    if _rest and _ks:
                        _k = max(_ks, key=lambda k: (load[k[0]], -k[0]))
                        tr_chunks[_k][-1] = _rest
                        tr_runs[_k] -= (_m - _rest)
                        load[_k[0]] -= (_m - _rest) * tv_by_track[_k]
                for _k, _r in tr_runs.items():
                    _kd = (tracks[_k[0]], _k[1], _k[2])
                    item_dur[_kd] = max(item_dur.get(_kd, 0.0),
                                        _r * tv_by_track[_k])

        # ===== WAVE-2-BUENDELUNG (emm786, Nutzer 31.10.2026: "Wave 2 im
        # runplaner koennte man alles auch auf 1 Charakter nehmen" /
        # "charakterslots sollen gefuellt werden, wenn sie alle voll sind,
        # dann 2ten charakter anfangen aufzufuellen"). Bis hierher streut
        # die Wasserfuellung Ueberlauf-Jobs (mehr Starts als Slots) auf die
        # am wenigsten belasteten Slots QUER ueber alle Charaktere - im
        # Nutzer-Screenshot trugen drei Charaktere je 1-2 Wave-2-Jobs
        # (2+1+1), obwohl alle vier auf einen gepasst haetten. Wer die
        # zweite Welle startet, will dafuer EINEN Charakter einloggen.
        # REGELN: (1) hat ein Charakter noch freie Erstwellen-Slots,
        # wandern Ueberlauf-Jobs zuerst dorthin (fuellt Slots UND spart
        # die Welle); (2) der restliche Ueberlauf fuellt je Ziel-Charakter
        # erst dessen Slotzahl GANZ, bevor der naechste drankommt.
        # Ziel-Reihenfolge: wer schon die meisten Ueberlauf-Jobs traegt
        # (wenigste Umzuege), bei Gleichstand der schnellste (factor).
        # Ein Umzug rechnet mit dem Zeitfaktor des NEUEN Charakters -
        # die Stufe darf dadurch laenger werden (Nutzer-Entscheid:
        # Einlogg-Aufwand schlaegt Minuten). Ein Item OHNE Runs-Deckel
        # (eine Blaupause faehrt alle Runs) zieht auf einen Track, der
        # dieses Item schon traegt - zwei Jobs desselben Items laufen
        # dort NACHEINANDER auf derselben Blaupause, nie parallel auf
        # einer Kopie, die es nicht gibt.
        def _wave2_buendeln():
            if len(cid_slots) < 2 or not tr_chunks:
                return
            _chunks_je_track = {i: 0 for i in range(len(tracks))}
            _jobs_c = {c: [] for c in cid_slots}
            for (_ti, _tid, _nm), _chl in tr_chunks.items():
                _chunks_je_track[_ti] = _chunks_je_track.get(_ti, 0) + len(_chl)
                _tvx = tv_by_track.get((_ti, _tid, _nm), 0.0)
                for _cr in _chl:
                    _jobs_c[tracks[_ti]].append((_cr * _tvx, _cr, _ti, _tid, _nm))
            _cap_c = {c: max(1, len(char_tracks.get(c) or ())) for c in cid_slots}
            _ueber = {c: len(_jobs_c[c]) - _cap_c[c] for c in cid_slots}
            if sum(1 for v in _ueber.values() if v > 0) < 1:
                return
            if (sum(1 for v in _ueber.values() if v > 0) == 1
                    and not any(v < 0 for v in _ueber.values())):
                return     # schon gebuendelt, nichts frei - nichts zu tun
            # Geber: je Charakter seine KUERZESTEN Ueberlauf-Jobs (die
            # Wellen-Rechnung fuellt die erste Welle mit den laengsten).
            _pool = []
            for _c0, _n_ue in _ueber.items():
                if _n_ue > 0:
                    for _j0 in sorted(_jobs_c[_c0])[:_n_ue]:
                        _pool.append((_c0,) + _j0)

            def _sci(cid0, tid0):
                return sci_factor.get((cid0, tid0), 1.0)

            def _umzug(_rec, _ziel):
                """True = umgezogen; False = bleibt (nicht erlaubt/moeglich).

                KOPIEN-DECKEL (aa387-Befund beim Einbau): ein Item darf nie
                auf mehr Tracks liegen, als es parallele Blaupausen hat
                (_cap_for) - 13 Flycatcher-Kopien auf EINER Blaupause
                (cap 1) laufen zwingend nacheinander auf einem Slot; sie
                auf einen zweiten Charakter zu "buendeln" hiesse, eine
                Blaupause zweimal gleichzeitig zu fahren."""
                _von, _d1, _cr1, _ti1, _tid1, _nm1 = _rec
                if _von == _ziel:
                    return False
                _key_s = (_ti1, _tid1, _nm1)
                _tv_s = tv_by_track.get(_key_s, 0.0)
                _chl = tr_chunks.get(_key_s) or []
                if _cr1 not in _chl:
                    return False
                # Ziel-Track VOR dem Ausbau bestimmen und den Kopien-Deckel
                # pruefen: ein Track, der das Item schon traegt, ist immer
                # erlaubt (dort laeuft es nacheinander); ein NEUER Track nur,
                # wenn die Traeger-Zahl unter dem Deckel bleibt (die Quelle
                # zaehlt nicht mehr mit, wenn ihr letzter Chunk geht).
                _zt = None
                for _i2 in char_tracks.get(_ziel) or ():
                    if tr_chunks.get((_i2, _tid1, _nm1)):
                        _zt = _i2
                        break
                if _zt is None:
                    _traeger = sum(
                        1 for (_i4, _t4, _n4), _c4 in tr_chunks.items()
                        if _t4 == _tid1 and _c4)
                    if len(_chl) == 1:
                        _traeger -= 1       # Quelle wird frei
                    if _traeger >= _cap_for(_tid1):
                        return False
                    _frei2 = [i for i in (char_tracks.get(_ziel) or ())]
                    if not _frei2:
                        return False
                    _zt = min(_frei2, key=lambda i: (_chunks_je_track.get(i, 0),
                                                     load[i]))
                _chl.remove(_cr1)
                load[_ti1] -= _cr1 * _tv_s
                tr_runs[_key_s] -= _cr1
                _chunks_je_track[_ti1] -= 1
                if not _chl:
                    tr_chunks.pop(_key_s, None)
                    tr_runs.pop(_key_s, None)
                    tv_by_track.pop(_key_s, None)
                # Zeit je Run beim ZIEL-Charakter (aus der Quell-Zeit
                # zurueckgerechnet - tbase ist hier nicht mehr greifbar).
                _f_s = factor.get(_von, 1.0) * _sci(_von, _tid1)
                _f_z = factor.get(_ziel, 1.0) * _sci(_ziel, _tid1)
                _tv_z = _tv_s * (_f_z / _f_s) if _f_s > 0 else _tv_s
                _key_z = (_zt, _tid1, _nm1)
                tr_chunks.setdefault(_key_z, []).append(_cr1)
                tr_runs[_key_z] = tr_runs.get(_key_z, 0.0) + _cr1
                if _key_z not in tv_by_track:
                    tv_by_track[_key_z] = _tv_z
                load[_zt] += _cr1 * tv_by_track[_key_z]
                _chunks_je_track[_zt] = _chunks_je_track.get(_zt, 0) + 1
                return True

            # (1) Freie Erstwellen-Slots zuerst fuellen (schnellster zuerst).
            for _cz in sorted((c for c, v in _ueber.items() if v < 0),
                              key=lambda c: (factor.get(c, 1.0), str(c))):
                _frei_z = -_ueber[_cz]
                _rest1 = []
                for _rec in _pool:
                    if _frei_z > 0 and _umzug(_rec, _cz):
                        _ueber[_rec[0]] -= 1
                        _ueber[_cz] += 1
                        _frei_z -= 1
                    else:
                        _rest1.append(_rec)
                _pool = _rest1
            # (2) Rest je Ziel-Charakter GANZ fuellen, dann der naechste.
            # Ein Job, der nirgendwohin darf (Kopien-Deckel), bleibt einfach
            # auf seinem Charakter stehen - lieber eine verteilte Welle als
            # eine Blaupause, die es doppelt nicht gibt.
            _ziele = sorted(_cap_c,
                            key=lambda c: (-max(0, _ueber.get(c, 0)),
                                           factor.get(c, 1.0),
                                           -_cap_c[c], str(c)))
            for _cz in _ziele:
                if not _pool:
                    break
                _budget_z = _cap_c[_cz]
                _rest = []
                for _rec in _pool:
                    if _budget_z <= 0:
                        _rest.append(_rec)
                    elif _rec[0] == _cz:
                        _budget_z -= 1          # bleibt, zaehlt gegen das Budget
                    elif _umzug(_rec, _cz):
                        _budget_z -= 1
                    else:
                        _rest.append(_rec)      # zu DIESEM Ziel nicht erlaubt
                _pool = _rest
            # Dauer je (Charakter, Item) neu aus den Tracks ableiten -
            # Umzuege haben Quelle UND Ziel veraendert.
            item_dur.clear()
            for (_ti3, _tid3, _nm3), _r3 in tr_runs.items():
                _d3 = _r3 * tv_by_track.get((_ti3, _tid3, _nm3), 0.0)
                _k3 = (tracks[_ti3], _tid3, _nm3)
                item_dur[_k3] = max(item_dur.get(_k3, 0.0), _d3)
        # BUENDELN NUR OHNE ZEITVERLUST (emm1107, Nutzer 28.11.2026 "ja" auf
        # "Buendeln nur, wenn die Stufe dadurch nicht laenger wird"; davor:
        # "wir wollen ja optimieren und nicht verschlechtern"). ERSETZT den
        # Satz aus emm786 "die Stufe darf dadurch laenger werden" - gemeint
        # waren Minuten, GEMESSEN wurden Tage: Endprodukt-Stufe seines Plans
        # mit einem Charakter MEHR 4,50 statt 2,29 Tage, mit allen 1,54 statt
        # 0,75. Damit wurde der Planer mit mehr Charakteren langsamer. Jetzt:
        # Stand merken, buendeln, und zuruecknehmen, wenn der laengste Slot
        # dadurch laenger geworden ist.
        def _stand1107():
            return (list(load), dict(tr_runs),
                    {k: list(v) for k, v in tr_chunks.items()},
                    dict(tv_by_track), dict(item_dur), list(_skill_ohne))

        def _setzen1107(st):
            load[:] = st[0]
            tr_runs.clear(); tr_runs.update(st[1])
            tr_chunks.clear()
            tr_chunks.update({k: list(v) for k, v in st[2].items()})
            tv_by_track.clear(); tv_by_track.update(st[3])
            item_dur.clear(); item_dur.update(st[4])
            _skill_ohne[:] = st[5]

        # NUR WER DIE SKILLS HAT (emm1068, Nutzer 27.11.2026: "Transport
        # Motor 3 soll unglaublich oft Large Rocket Fuel Cache Partition II
        # bauen, aber ich glaube dazu hat er die Skills gar nicht ... MoMa
        # soll darauf achten welcher charakter die noetigen skills ueberhaupt
        # hat"). NACHLAUF statt Eingriff in die Verteilung oben: liegt ein
        # Item auf einem Slot eines Charakters, der es nicht bauen darf,
        # zieht der GANZE Slot-Eintrag auf den am wenigsten belasteten Slot
        # eines Charakters, der darf. Die Zahl der Slots, die ein Item
        # traegt, steigt dabei nie (Kopien-Deckel bleibt gewahrt). Darf es
        # KEINER der angekreuzten Charaktere, bleibt die Zeile stehen und
        # wird gemeldet (`skill_ohne`) - ein Plan ohne diese Zeile wuerde
        # die Arbeit verschweigen.
        def _skill_nachlauf1107():
            _pic = per_item_chars or {}
            if _pic and tr_chunks:
                _mach_ids = [cid for cid, _nm, _s in machines]
                _bewegt = False
                for _key in sorted(list(tr_chunks.keys()),
                                   key=lambda k: (-(tr_runs.get(k, 0.0)
                                                    * tv_by_track.get(k, 0.0)),
                                                  k[0], str(k[1]))):
                    if _key not in tr_chunks:
                        continue
                    _ti, _tid, _nm = _key
                    _erl = _pic.get(_tid)
                    if _erl is None or tracks[_ti] in _erl:
                        continue
                    _kand = [i for c in _mach_ids if c in _erl
                             for i in char_tracks.get(c, ())]
                    if not _kand:
                        if not any(o["tid"] == _tid and o["stage"] == stage
                                   for o in _skill_ohne):
                            _skill_ohne.append({"tid": _tid, "name": _nm,
                                                "stage": stage})
                        continue
                    _chl = list(tr_chunks.get(_key) or [])
                    _r = float(tr_runs.get(_key, 0.0))
                    if not _chl or _r <= 0:
                        continue
                    _zt = min(_kand, key=lambda i: (load[i], i))
                    _von, _zc = tracks[_ti], tracks[_zt]
                    _tv_s = tv_by_track.get(_key, 0.0)
                    _f_s = factor.get(_von, 1.0) * sci_factor.get((_von, _tid), 1.0)
                    _f_z = factor.get(_zc, 1.0) * sci_factor.get((_zc, _tid), 1.0)
                    _tv_z = _tv_s * (_f_z / _f_s) if _f_s > 0 else _tv_s
                    load[_ti] = max(0.0, load[_ti] - _r * _tv_s)
                    tr_chunks.pop(_key, None)
                    tr_runs.pop(_key, None)
                    tv_by_track.pop(_key, None)
                    _kz = (_zt, _tid, _nm)
                    tr_chunks.setdefault(_kz, []).extend(_chl)
                    tr_runs[_kz] = tr_runs.get(_kz, 0.0) + _r
                    if _kz not in tv_by_track:
                        tv_by_track[_kz] = _tv_z
                    load[_zt] += _r * tv_by_track[_kz]
                    _bewegt = True
                if _bewegt:
                    item_dur.clear()
                    for (_ti5, _tid5, _nm5), _r5 in tr_runs.items():
                        _d5 = _r5 * tv_by_track.get((_ti5, _tid5, _nm5), 0.0)
                        _k5 = (tracks[_ti5], _tid5, _nm5)
                        item_dur[_k5] = max(item_dur.get(_k5, 0.0), _d5)
                    # die Stufe dauert jetzt so lange wie ihr laengster Slot
                    stage_times[stage] = max(load) if load else 0.0
        # CHARAKTERE MIT MEHR SLOTS ZUERST (emm1301, Nutzer 07.12.2026, Run
        # planner eines Buendels mit 16 Endprodukten: "generell bei der Job
        # verteilung von allem, wenn die charaktere die skills ahben achte
        # darauf das Charaktere mit mehr Bau/Science slots bevorzugt werden,
        # lieber 1 charakter mit 10 Bauslots waehlen als 2 charakter mit je
        # 5 Slots oder schlimmer 1 Chjrakter 2x runden geben mit 5 slots").
        # GEMESSEN an seinem Plan (Datenkopie): Apple Motor (5 Slots) trug
        # 16 Jobs = 4 Runden, waehrend Transport Motor und Leziris Getflow
        # (je 10 Slots, duerfen dasselbe bauen) bei 2 Runden standen.
        # GEZAEHLT WIRD IN RUNDEN: eine Runde = einmal alle Slots eines
        # Charakters starten (so zeigt sie der Run planner, "round 2 ...").
        # Zehn Jobs sind auf einem 10-Slot-Charakter EINE Runde, auf zwei
        # 5-Slot-Charakteren zwei, auf einem 5-Slot-Charakter auch zwei -
        # genau seine drei Faelle. NACHLAUF (wie Buendeln und Skills): Jobs
        # ziehen von Charakter A zu Charakter B, wenn die Zahl der Runden
        # dadurch SINKT - entweder ueber die beiden (A verliert mehr Runden
        # als B dazubekommt), oder wenn MEHRERE kleinere Charaktere zusammen
        # ganz auf einen groesseren passen und dabei Runden wegfallen (zwei
        # 5-Slot-Charaktere mit je einer Runde -> eine Runde auf dem
        # 10-Slot-Charakter). Bleibt die Rundenzahl GLEICH, bleibt alles, wie
        # es ist: ein kleiner Charakter, der seine Slots in der ERSTEN Runde
        # fuellt, ist besser als eine zusaetzliche Runde auf einem grossen
        # (Nutzer 24.09.2026: "da gibt es noch mehr Charaktere zur Auswahl
        # ... da koennte man sich die 2. Welle sparen"; aa368).
        # Und nur, wenn B das Item bauen darf (`per_item_chars`), die
        # Blaupausen reichen (Kopien-Deckel wie beim Buendeln) und KEIN Slot
        # dadurch laenger laeuft als die Stufe vorher dauerte (emm1107:
        # "optimieren und nicht verschlechtern"). Zuerst der Umzug, der die
        # meisten Runden spart; bei Gleichstand zum Charakter mit den
        # meisten Slots, vom Charakter mit den wenigsten. Gleich grosse
        # Charaktere tauschen nur, wenn eine Runde wegfaellt (angebrochene
        # Runden zusammenlegen) - das Buendeln der zweiten Welle auf EINEN
        # Charakter (emm786) bleibt also bestehen.
        def _mehr_slots_zuerst1301():
            if len(cid_slots) < 2 or not tr_chunks:
                return
            _t0 = (max(load) if load else 0.0) + 1.0
            _pic = per_item_chars or {}
            _cap_c = {c: max(1, len(char_tracks.get(c) or ()))
                      for c in cid_slots}
            _reihe = {c: i for i, c in enumerate(cid_slots)}

            def _rd(n, c):
                return -(-int(n) // _cap_c[c])

            def _darf(tid, c):
                _erl = _pic.get(tid)
                return _erl is None or c in _erl

            # DIE LAGE WIRD GEMERKT (emm1466, Nutzer "Ja, beheben" zu den
            # Haengern im Bauplan). GEMESSEN an "All 4 Mainfaction Ships":
            # 88 % der Planer-Zeit steckten hier - `_lage` baute dieselbe
            # Aufstellung zigtausendmal neu (allein `_wellen` je Charakter
            # einmal), `_darf` lief 30 Millionen Mal. Sie aendert sich nur
            # durch einen gelungenen Umzug oder das Zuruecksetzen; nur dort
            # wird sie verworfen. Das ERGEBNIS ist unveraendert (aa1466).
            # Ein EINTRAG haelt die Lage samt allem, was daraus folgt
            # (Runden-Dauer, bewegliche Jobs, Kandidaten); nach einem
            # Zuruecksetzen gilt wieder der Eintrag vom Anfang des Schritts.
            _merk = {"akt": None, "traeger": None}

            def _neu(eintrag=None):
                _merk["akt"] = eintrag
                _merk["traeger"] = None

            def _lage():
                if _merk["akt"] is not None:
                    return _merk["akt"]["je"]
                je = {c: [] for c in cid_slots}
                for (_ti, _tid, _nm), _chl in tr_chunks.items():
                    _tvx = tv_by_track.get((_ti, _tid, _nm), 0.0)
                    for _cr in _chl:
                        je[tracks[_ti]].append((_cr * _tvx, _cr, _ti, _tid, _nm))
                _merk["akt"] = {"je": je, "wellen": {}, "mov": {}, "ab": {},
                                "wahl": None}
                return je

            def _beweglich(a, b):
                """Wie viele Jobs von `a` duerfte `b` bauen? Je Item gezaehlt
                statt je Job gefragt."""
                _je9 = _lage()
                _e9 = _merk["akt"]
                _m9 = _e9["ab"].get((a, b))
                if _m9 is None:
                    _z = _e9["mov"].get(a)
                    if _z is None:
                        _z = {}
                        for r in _je9[a]:
                            _z[r[3]] = _z.get(r[3], 0) + 1
                        _e9["mov"][a] = _z
                    _m9 = sum(_n9 for _t9, _n9 in _z.items() if _darf(_t9, b))
                    _e9["ab"][(a, b)] = _m9
                return _m9

            def _umzug(rec, ziel):
                _d1, _cr, _ti, _tid, _nm = rec
                _von = tracks[_ti]
                _key_s = (_ti, _tid, _nm)
                _chl = tr_chunks.get(_key_s) or []
                if (_cr not in _chl or not _darf(_tid, ziel)
                        or tr_runs.get(_key_s, 0.0) < _cr):
                    return False
                _tv_s = tv_by_track.get(_key_s, 0.0)
                _f_s = factor.get(_von, 1.0) * sci_factor.get((_von, _tid), 1.0)
                _f_z = factor.get(ziel, 1.0) * sci_factor.get((ziel, _tid), 1.0)
                _tv_neu = _tv_s * (_f_z / _f_s) if _f_s > 0 else _tv_s
                _tr_z = list(char_tracks.get(ziel) or ())
                # KOPIEN-DECKEL wie beim Buendeln: ein Slot, der das Item
                # schon traegt, ist immer erlaubt (dort laeuft es
                # nacheinander); ein NEUER Slot nur, solange die Zahl der
                # Traeger unter der Zahl der Blaupausen bleibt.
                if _merk["traeger"] is None:
                    _merk["traeger"] = {}
                    for (_i4, _t4, _n4), _c4 in tr_chunks.items():
                        if _c4:
                            _merk["traeger"][_t4] = _merk["traeger"].get(_t4, 0) + 1
                _traeger = _merk["traeger"].get(_tid, 0)
                if len(_chl) == 1:
                    _traeger -= 1           # die Quelle wird frei
                _kand = (_tr_z if _traeger < _cap_for(_tid) else
                         [i for i in _tr_z if tr_chunks.get((i, _tid, _nm))])
                _zt, _zl = None, None
                for i in _kand:
                    _l = load[i] + _cr * tv_by_track.get((i, _tid, _nm), _tv_neu)
                    if _l <= _t0 and (_zl is None or _l < _zl):
                        _zt, _zl = i, _l
                if _zt is None:
                    return False
                _chl.remove(_cr)
                load[_ti] = max(0.0, load[_ti] - _cr * _tv_s)
                tr_runs[_key_s] -= _cr
                _zaehl = _merk["traeger"]      # mitfuehren statt neu zaehlen
                if not _chl:
                    _zaehl[_tid] = _zaehl.get(_tid, 0) - 1
                    tr_chunks.pop(_key_s, None)
                    tr_runs.pop(_key_s, None)
                    tv_by_track.pop(_key_s, None)
                _key_z = (_zt, _tid, _nm)
                if not tr_chunks.get(_key_z):
                    _zaehl[_tid] = _zaehl.get(_tid, 0) + 1
                tr_chunks.setdefault(_key_z, []).append(_cr)
                tr_runs[_key_z] = tr_runs.get(_key_z, 0.0) + _cr
                if _key_z not in tv_by_track:
                    tv_by_track[_key_z] = _tv_neu
                load[_zt] += _cr * tv_by_track[_key_z]
                _merk["akt"] = None
                return True

            _gesperrt = set()
            _gesperrt_b = set()

            # NIE LAENGER - AUCH IN RUNDEN GERECHNET (emm1305, Befund der
            # Durchsicht 07.12.2026, gemessen: die Sperre oben prueft nur die
            # Zeit je SLOT; in der Runden-Rechnung des Run planners - eine
            # Runde dauert so lange wie ihr laengster Job, die naechste
            # beginnt erst danach - wurde der laengste Charakter in 1'656 von
            # 10'444 Zufalls-Stufen laenger). `_wellen(c)` ist genau diese
            # Summe; kein Umzug darf den Empfaenger ueber den laengsten
            # Charakter VOR dem Ausgleich heben.
            def _wellen(c):
                _je9 = _lage()
                _w9 = _merk["akt"]["wellen"].get(c)
                if _w9 is None:
                    _ds = sorted((r[0] for r in _je9[c]), reverse=True)
                    _w9 = sum(_ds[i] for i in range(0, len(_ds), _cap_c[c]))
                    _merk["akt"]["wellen"][c] = _w9
                return _w9
            _w0 = max((_wellen(c) for c in cid_slots), default=0.0) + 1.0

            def _frei_geben(*cs):
                # Nach einem gelungenen Umzug duerfen Versuche mit DIESEN
                # Charakteren neu geprueft werden (emm1305: die Sperren
                # blieben sonst bis zum Ende stehen - in 2 % der
                # Zufalls-Stufen blieb dadurch eine Runde liegen).
                for _e in [e for e in _gesperrt if e[0] in cs or e[1] in cs]:
                    _gesperrt.discard(_e)
                for c in cs:
                    _gesperrt_b.discard(c)
            _bewegt = False
            for _schritt in range(len(cid_slots) * len(cid_slots) + 64):
                je = _lage()
                _eintrag = _merk["akt"]
                n = {c: len(je[c]) for c in cid_slots}
                _wahl9 = _eintrag["wahl"]
                _bauen9 = _wahl9 is None
                if _bauen9:
                    _wahl9 = _eintrag["wahl"] = []
                for a in (cid_slots if _bauen9 else ()):
                    if n[a] < 1:
                        continue
                    ra = _rd(n[a], a)
                    _rest = n[a] - (ra - 1) * _cap_c[a]
                    for b in cid_slots:
                        if b == a:
                            continue
                        _mov = _beweglich(a, b)
                        if _mov < 1:
                            continue
                        rb = _rd(n[b], b)
                        # Stueckzahlen, bei denen A eine Runde verliert,
                        # dazu "alles, was darf".
                        _ks = {_mov}
                        _k = _rest
                        while _k <= _mov:
                            _ks.add(_k)
                            _k += _cap_c[a]
                        for k in _ks:
                            d1 = ((_rd(n[a] - k, a) - ra)
                                  + (_rd(n[b] + k, b) - rb))
                            if d1 >= 0:
                                continue
                            _key = (d1, -_cap_c[b], _rd(n[b] + k, b),
                                    _cap_c[a], -k,
                                    _reihe[a], _reihe[b])
                            _wahl9.append((_key, a, b, k))
                if _bauen9:
                    _wahl9.sort(key=lambda _x9: _x9[0])
                best = next((_x9 for _x9 in _wahl9
                             if _x9[1:] not in _gesperrt), None)
                if best is None:
                    # MEHRERE KLEINE ZUSAMMEN AUF EINEN GROSSEN: paarweise
                    # spart hier nichts mehr - aber zwei (oder mehr) kleinere
                    # Charaktere, die GANZ auf einen groesseren passen,
                    # koennen zusammen Runden sparen. Kleinste Geber zuerst;
                    # genommen wird die erste Gruppe, mit der die Rundenzahl
                    # sinkt. Geht ein Job nicht mit (Zeit, Blaupausen),
                    # bleibt alles stehen und dieser Empfaenger ruht.
                    _weiter = False
                    for b in sorted(cid_slots,
                                    key=lambda c: (-_cap_c[c], _rd(n[c], c),
                                                   _reihe[c])):
                        if b in _gesperrt_b:
                            continue
                        _geber = sorted(
                            (c for c in cid_slots
                             if _cap_c[c] < _cap_c[b] and n[c] >= 1
                             and all(_darf(r[3], b) for r in je[c])),
                            key=lambda c: (_cap_c[c], n[c], _reihe[c]))
                        _sk, _sr, _wahl = 0, 0, []
                        for c in _geber:
                            _sk += n[c]
                            _sr += _rd(n[c], c)
                            _wahl.append(c)
                            if (len(_wahl) >= 2 and
                                    _rd(n[b] + _sk, b) - _rd(n[b], b) < _sr):
                                break
                        else:
                            continue
                        _vor = _stand1107()
                        _ok = True
                        for c in _wahl:
                            for rec in sorted(je[c]):
                                if not _umzug(rec, b):
                                    _ok = False
                                    break
                            if not _ok:
                                break
                        if _ok and _wellen(b) <= _w0:
                            _bewegt = True
                            _weiter = True
                            _frei_geben(b, *_wahl)
                            break
                        _setzen1107(_vor)
                        _neu(_eintrag)
                        _gesperrt_b.add(b)
                    if _weiter:
                        continue
                    # FREIE ERSTE RUNDE VOR ZWEITER RUNDE (wie emm786, Regel
                    # 1): hat ein Charakter ZWEI oder mehr Runden und steht
                    # ein mindestens gleich grosser Charakter ganz leer,
                    # zieht die letzte (angebrochene) Runde dorthin. Die
                    # Rundenzahl bleibt gleich, aber niemand faehrt eine
                    # zweite Runde, waehrend ein gleich grosser Charakter
                    # nichts tut. Nie zu einem KLEINEREN Charakter.
                    # GLEICH GROSSE TEILEN SICH DIE RUNDEN (emm1306, Nutzer
                    # 08.12.2026: "hier faende ich es besser dass nicht einer
                    # 2 runden bekommt, sonder dass wir mit 2 charakter
                    # arbeiten die je 10 slots haben"): dasselbe gilt jetzt
                    # nicht nur fuer einen LEEREN Empfaenger, sondern fuer
                    # jeden mindestens gleich grossen, der ZWEI oder mehr
                    # Runden WENIGER faehrt (6 und 2 Runden -> 4 und 4). Die
                    # Summe der Runden bleibt gleich (der Geber verliert
                    # seine letzte Runde, der Empfaenger bekommt hoechstens
                    # eine dazu), laenger wird nichts (`_umzug` je Slot,
                    # `_wellen` in Runden, seit emm1318 auch gegen den Stand
                    # direkt vor dem Umzug). Umgezogen werden die KUERZESTEN
                    # Jobs des Gebers - das ist genau seine letzte Runde.
                    for a in sorted(cid_slots,
                                    key=lambda c: (-_rd(n[c], c), _cap_c[c],
                                                   _reihe[c])):
                        ra = _rd(n[a], a)
                        if ra < 2:
                            break
                        _rest = n[a] - (ra - 1) * _cap_c[a]
                        for b in sorted(
                                (c for c in cid_slots
                                 if c != a and _rd(n[c], c) <= ra - 2
                                 and _cap_c[c] >= _cap_c[a]
                                 and (a, c, "s") not in _gesperrt),
                                key=lambda c: (_rd(n[c], c), -_cap_c[c],
                                               _reihe[c])):
                            _recs = sorted(r for r in je[a]
                                           if _darf(r[3], b))[:_rest]
                            if len(_recs) < _rest:
                                continue
                            _vor = _stand1107()
                            # NIE LAENGER ALS UNMITTELBAR VORHER (emm1318,
                            # Fund der Durchsicht vor 1.1.8, nachgestellt:
                            # zwei Charaktere mit 10 Slots, einer 20 %
                            # schneller - das Teilen hob die Stufe von 560
                            # auf 600 s, weil `_t0`/`_w0` den Stand VOR dem
                            # ganzen Ausgleich messen und die paarweisen
                            # Schritte davor schon Zeit gespart hatten).
                            # Zieht die Runde zu einem Charakter, der schon
                            # Jobs hat, darf weder der laengste Slot noch der
                            # laengste Charakter (in Runden) laenger werden
                            # als direkt vor diesem Umzug. Der LEERE
                            # Empfaenger bleibt wie seit emm1301.
                            _leer1318 = n[b] == 0
                            _wm1318 = max(_wellen(c) for c in cid_slots)
                            _lm1318 = max(load) if load else 0.0
                            if (all(_umzug(rec, b) for rec in _recs)
                                    and _wellen(b) <= _w0
                                    and (_leer1318 or (
                                        max(_wellen(c) for c in cid_slots)
                                        <= _wm1318 + 1e-6
                                        and (max(load) if load else 0.0)
                                        <= _lm1318 + 1e-6))):
                                _bewegt = True
                                _weiter = True
                                _frei_geben(a, b)
                                break
                            _setzen1107(_vor)
                            _neu(_eintrag)
                            _gesperrt.add((a, b, "s"))
                        if _weiter:
                            break
                    if _weiter:
                        continue
                    break
                _key, a, b, k = best
                _vor = _stand1107()
                _n = 0
                for rec in sorted(r for r in je[a] if _darf(r[3], b)):
                    if _n >= k:
                        break
                    if _umzug(rec, b):
                        _n += 1
                d1 = ((_rd(n[a] - _n, a) - _rd(n[a], a))
                      + (_rd(n[b] + _n, b) - _rd(n[b], b)))
                if _n < 1 or d1 >= 0 or _wellen(b) > _w0:
                    # nicht alles liess sich umziehen (Zeit, Blaupausen), der
                    # Rest lohnt nicht, oder der Empfaenger wuerde in Runden
                    # gerechnet laenger -> zurueck; DIESE Stueckzahl ruht,
                    # eine kleinere fuer dasselbe Paar wird noch versucht.
                    _setzen1107(_vor)
                    _neu(_eintrag)
                    _gesperrt.add((a, b, k))
                else:
                    _bewegt = True
                    _frei_geben(a, b)
            if _bewegt:
                item_dur.clear()
                for (_ti6, _tid6, _nm6), _r6 in tr_runs.items():
                    _d6 = _r6 * tv_by_track.get((_ti6, _tid6, _nm6), 0.0)
                    _k6 = (tracks[_ti6], _tid6, _nm6)
                    item_dur[_k6] = max(item_dur.get(_k6, 0.0), _d6)
        # BEIDE WEGE ZU ENDE RECHNEN, DER SCHNELLERE GILT (emm1107): erst
        # nach dem Skill-Nachlauf steht fest, wie lange die Stufe dauert -
        # gemessen: mit 4 Charakteren machte das Buendeln die Stufe sogar
        # KUERZER (2,80 statt 3,10 Tage), mit 5 laenger (4,50 statt 2,29).
        # Bei Gleichstand gilt die gebuendelte Fassung (weniger Einloggen).
        _start1107 = _stand1107()
        _skill_nachlauf1107()
        stage_times[stage] = max(load) if load else 0.0
        _ohne1107 = (stage_times[stage], _stand1107())
        _setzen1107(_start1107)
        _wave2_buendeln()
        _skill_nachlauf1107()
        stage_times[stage] = max(load) if load else 0.0
        if stage_times[stage] > _ohne1107[0] + 1.0:
            _setzen1107(_ohne1107[1])
            stage_times[stage] = _ohne1107[0]
        # (emm1301) zuletzt: Charaktere mit mehr Slots zuerst - auf dem
        # Stand, der oben gewonnen hat. Laenger wird die Stufe dadurch nie.
        _mehr_slots_zuerst1301()
        stage_times[stage] = max(load) if load else 0.0
        def _beieinander1648():
            """EIN ITEM BLEIBT MOEGLICHST BEI EINEM CHARAKTER (Discord
            25.12.2026, Spaceballs 2: "spread on multiple character"). Jede
            Kopie wurde einzeln gelegt - ohne diesen Schritt landen die
            kleinen beim naechsten Charakter. Getauscht wird der Inhalt
            zweier Slots, nur wenn die Stufe nicht laenger wird, niemand
            eine Runde mehr startet und der neue Charakter darf."""
            if len(cid_slots) < 2 or not tr_chunks:
                return
            _t0 = (max(load) if load else 0.0) + 1.0
            _pic = per_item_chars or {}
            _vor = _stand1107()

            def _it(tid):
                return (kopien_lauf or {}).get(tid, (tid,))[0]

            inh = {i: [] for i in range(len(tracks))}
            auf = [set() for _ in tracks]        # Items je Slot
            je, starts = {}, {c: 0 for c in cid_slots}
            for k, chl in tr_chunks.items():
                inh[k[0]].append(k)
                auf[k[0]].add(_it(k[1]))
                _d = je.setdefault(_it(k[1]), {})
                _d[tracks[k[0]]] = _d.get(tracks[k[0]], 0) + len(chl)
                starts[tracks[k[0]]] += len(chl)
            ges = {t: sum(d.values()) for t, d in je.items()}
            _paare = sum(len(d) for d in je.values())

            def _runden(n, c):
                return -(-n // max(1, len(char_tracks.get(c) or ())))

            def _f(tid, c):
                return factor.get(c, 1.0) * sci_factor.get((c, tid), 1.0)

            def _sek(ti, c):
                """Dauer des Slot-Inhalts beim Charakter `c`; None = darf
                nicht."""
                z = 0.0
                for k in inh[ti]:
                    if k[1] in _pic and _pic[k[1]] is not None \
                            and c not in _pic[k[1]]:
                        return None
                    _alt = _f(k[1], tracks[ti])
                    z += tr_runs[k] * tv_by_track[k] * (
                        _f(k[1], c) / _alt if _alt > 0 else 1.0)
                return z

            def _tausch(q, z):
                """Gewinn an Zusammenhalt (Summe n^2 je Item), None = nein."""
                a, b = tracks[q], tracks[z]
                nq = sum(len(tr_chunks[k]) for k in inh[q])
                nz = sum(len(tr_chunks[k]) for k in inh[z])
                if max(_runden(starts[a] - nq + nz, a),
                       _runden(starts[b] - nz + nq, b)) > max(
                           _runden(starts[a], a), _runden(starts[b], b)):
                    return None
                dl = {}
                for ti, x in ((q, 1), (z, -1)):
                    for k in inh[ti]:
                        t = _it(k[1])
                        dl[t] = dl.get(t, 0) + x * len(tr_chunks[k])
                g = 0.0
                for t, d in dl.items():
                    na, nb = je[t].get(a, 0), je[t].get(b, 0)
                    g += ((na - d) ** 2 + (nb + d) ** 2
                          - na ** 2 - nb ** 2) / ges[t]
                if g <= 1e-9:
                    return None
                sq, sz = _sek(q, b), _sek(z, a)
                if sq is None or sz is None or max(sq, sz) > _t0:
                    return None
                return g

            for _n48 in range(400):
                best = None
                for t, d in je.items():
                    if len(d) < 2:
                        continue
                    for ti in range(len(tracks)):
                        if t not in auf[ti]:
                            continue
                        for c in d:
                            if c == tracks[ti] or d[c] < d[tracks[ti]]:
                                continue
                            for z in char_tracks.get(c) or ():
                                if t in auf[z]:
                                    continue
                                g = _tausch(ti, z)
                                if g is not None and (best is None
                                                      or g > best[0] + 1e-9):
                                    best = (g, ti, z)
                if best is None:
                    break
                _g, q, z = best
                neu = []
                for von, nach in ((q, z), (z, q)):
                    a, b = tracks[von], tracks[nach]
                    for k in inh[von]:
                        chl, r = tr_chunks.pop(k), tr_runs.pop(k)
                        tv = tv_by_track.pop(k)
                        _alt = _f(k[1], a)
                        if _alt > 0:
                            tv *= _f(k[1], b) / _alt
                        neu.append(((nach, k[1], k[2]), chl, r, tv))
                        d = je[_it(k[1])]
                        d[a] -= len(chl)
                        if not d[a]:
                            d.pop(a)
                        d[b] = d.get(b, 0) + len(chl)
                        starts[a] -= len(chl)
                        starts[b] += len(chl)
                inh[q], inh[z] = [], []
                auf[q], auf[z] = auf[z], auf[q]
                load[q] = load[z] = 0.0
                for k, chl, r, tv in neu:
                    tr_chunks[k], tr_runs[k], tv_by_track[k] = chl, r, tv
                    inh[k[0]].append(k)
                    load[k[0]] += r * tv
            if sum(len(d) for d in je.values()) >= _paare:
                _setzen1107(_vor)            # nichts gewonnen: wie vorher
                return
            item_dur.clear()
            for k, r in tr_runs.items():
                _kd = (tracks[k[0]], k[1], k[2])
                item_dur[_kd] = max(item_dur.get(_kd, 0.0), r * tv_by_track[k])

        def _lage1872():
            """(Runden aller Charaktere, laengster Charakter in Runden
            gerechnet, Charaktere, Jobs ueber 30 Tage)."""
            je, ueber = {}, 0
            for k, chl in tr_chunks.items():
                _ds = [x * tv_by_track[k] for x in chl]
                je.setdefault(tracks[k[0]], []).extend(_ds)
                ueber += sum(1 for x in _ds if x > JOB_MAX_SEKUNDEN)
            rd, lang = 0, 0.0
            for c, ds in je.items():
                n = max(1, len(char_tracks.get(c) or ()))
                ds.sort(reverse=True)
                rd += -(-len(ds) // n)
                lang = max(lang, sum(ds[i] for i in range(0, len(ds), n)))
            return rd, lang, len(je), ueber

        if stage in (ganz_stufen or ()) and tr_chunks:
            # (emm1872) GLEICHE JOBS BEIM SELBEN CHARAKTER, in JEDER Stufe.
            # Nutzer 30.12.2026 (ein Stork-Job lag bei einem zweiten
            # Charakter, er sah ihn nicht und startete zu viel): "darum will
            # ich das gleiche Jobs moeglichst auf den selben charakter
            # gelegt werden" - "bei components endprodukte und reactions
            # verhaelt es sich auch so ?". Bis hierher lief der Tausch nur
            # fuer verschieden grosse Kopien; ein Item mit 20 Jobs begann auf
            # dem letzten freien Slot des vorigen Charakters und lag bei
            # dreien statt zweien. Getauscht werden ganze Slot-Inhalte: Zahl
            # und Runs der Jobs bleiben. Wird irgendetwas schlechter (Dauer,
            # Runden, Charaktere, Jobs ueber 30 Tage), bleibt alles.
            _v1872, _st1872 = _lage1872(), _stand1107()
            _beieinander1648()
            _n1872 = _lage1872()
            if (_n1872[0] > _v1872[0] or _n1872[1] > _v1872[1] + 1.0
                    or _n1872[2] > _v1872[2] or _n1872[3] > _v1872[3]):
                _setzen1107(_st1872)
            stage_times[stage] = max(load) if load else 0.0
        elif kopien_lauf:
            _beieinander1648()
            stage_times[stage] = max(load) if load else 0.0
        # (emm1648) DIE POSTEN DER EINZELNEN KOPIEN WIEDER ZUM ITEM MACHEN:
        # ab hier stehen echte Runs je Job unter der echten type_id.
        if kopien_lauf:
            _sek1648 = defaultdict(float)
            for _k48 in [k for k in tr_chunks if k[1] in kopien_lauf]:
                _t48, _b48 = kopien_lauf[_k48[1]]
                _k2 = (_k48[0], _t48, _k48[2])
                _d48 = tr_runs.pop(_k48) * tv_by_track[_k48]
                tr_chunks.pop(_k48)
                item_dur.pop((tracks[_k48[0]], _k48[1], _k48[2]), None)
                tr_chunks.setdefault(_k2, []).extend(_b48)
                tr_runs[_k2] += sum(_b48)
                tv_by_track[_k2] = tv_by_track.pop(_k48) / sum(_b48)
                _sek1648[_k2] += _d48
            for _k2, _d48 in _sek1648.items():
                _kd = (tracks[_k2[0]], _k2[1], _k2[2])
                item_dur[_kd] = max(item_dur.get(_kd, 0.0), _d48)
            if stage in stage_min_by and stage_min_by[stage]["tid"] in kopien_lauf:
                stage_min_by[stage]["tid"] = kopien_lauf[
                    stage_min_by[stage]["tid"]][0]
        # LAENGER ALS 30 TAGE LAEUFT IM SPIEL KEIN JOB (emm1619): ein solcher
        # Job wird in mehrere nacheinander auf demselben Slot geteilt - die
        # Dauer bleibt, aber die Zeile nennt jetzt Runs, die EVE annimmt.
        for _k30, _ch30 in tr_chunks.items():
            _tv30 = tv_by_track.get(_k30, 0.0)
            if _tv30 <= 0:
                continue
            _max30 = max(1, int(JOB_MAX_SEKUNDEN / _tv30 + 1e-9))
            if any(c > _max30 for c in _ch30):
                _neu30 = []
                for c in _ch30:
                    _n30 = -(-int(c) // _max30)
                    _b30, _x30 = divmod(int(c), max(1, _n30))
                    _neu30 += [_b30 + 1] * _x30 + [_b30] * (_n30 - _x30)
                tr_chunks[_k30] = _neu30
        agg = defaultdict(lambda: [0.0, 0])          # (cid, tid, name) → [runs, #jobs]
        agg_parts = {}                               # (cid, tid, name) → Runs je Job (nur mit Deckel)
        # Einzelne Job-Dauern je Track sammeln (für die Wellen-Berechnung: jeder
        # Job belegt einen Slot für seine Dauer). tv_by_track = Zeit/Run je Track.
        for (ti, tid, nm), r in tr_runs.items():
            a = agg[(tracks[ti], tid, nm)]
            cid = tracks[ti]
            _tv = tv_by_track.get((ti, tid, nm), 0.0)
            # RUNS-DECKEL JE JOB (BPC-Runs / maxProductionLimit): die Runs
            # dieses Slots sind Jobs von hoechstens `_m` Runs (ganze Kopien,
            # s. _unit), die NACHEINANDER auf demselben Slot laufen - jede
            # Kopie ist ein Start und zaehlt bei den Wellen mit.
            _chunks = [c for c in tr_chunks.get((ti, tid, nm), [int(round(r))]) if c >= 1]
            if not _chunks:
                _chunks = [int(round(r))]
            a[0] += r; a[1] += len(_chunks)
            if _rcap_for(tid):
                agg_parts.setdefault((cid, tid, nm), []).extend(_chunks)
            for _ch in _chunks:
                dur = _ch * _tv
                if dur > 0:
                    job_durs.setdefault((cid, stage), []).append(dur)
        for (cid, tid, nm), (r, njobs) in agg.items():
            _asg = {"char_id": cid, "char_name": name_of.get(cid, str(cid)),
                    "tid": tid, "name": nm, "runs": int(round(r)),
                    "jobs": njobs, "seconds": item_dur.get((cid, tid, nm), 0.0),
                    "activity": act, "stage": stage}
            _m = _rcap_for(tid)
            if _m:
                _asg["max_runs"] = _m
                # Runs je Job, groesste zuerst (10 + 7 statt 9 + 8): so, wie
                # die Slots sie wirklich fahren - die Anzeige uebernimmt das.
                _asg["parts"] = sorted(agg_parts.get((cid, tid, nm), []), reverse=True)
                # (emm1648) gemischte Kopien: der Deckel ist die groesste
                # Kopie dieser Zeile, nicht die kleinste, die es gibt.
                if (kopien_lauf and _asg["parts"]
                        and any(t == tid for t, _b in kopien_lauf.values())):
                    _asg["max_runs"] = _asg["parts"][0]
                # Sekunden je Run (laengster Slot) - fuer die Wellen-Zeilen
                # im Runplaner (Zeit einer Welle = groesste Kopie x tv).
                _asg["tv"] = max((tv_by_track.get((ti, tid, nm), 0.0)
                                  for ti in range(len(tracks)) if tracks[ti] == cid), default=0.0)
            assignments.append(_asg)
        char_load = defaultdict(float)               # Char-Zeit = max seiner Tracks
        for ti, cid in enumerate(tracks):
            char_load[cid] = max(char_load[cid], load[ti])
        for cid, cl in char_load.items():
            per_char[cid] += cl
            # Pro Stufe pro Char die echte Last merken (wann dieser Char in dieser
            # Stufe mit ALLEN seinen Slots durch ist – Wasserfüll-Ergebnis).
            per_char_stage[(cid, stage)] = cl

    # Wellen je Char+Stufe: bei deinem Workflow ("erst wenn ALLE Slots leer sind,
    # alle neu befüllen") laufen die Jobs in Runden von je 'slots' Stück. Jede
    # Runde dauert so lang wie ihr LÄNGSTER Job. Die längsten Jobs zuerst.
    slots_lookup = {}
    for c in chars:
        slots_lookup[c["id"]] = (max(1, int(c.get("mfg_slots", 1) or 1)),
                                 max(1, int(c.get("reaction_slots", 1) or 1)))
    waves_by_char_stage = {}
    for (cid, stage), durs in job_durs.items():
        mfg_c, react_c = slots_lookup.get(cid, (1, 1))
        # "unrefined" ist eine Reaktionsstufe (siehe is_reaction oben).
        cslots = (react_c if (stage.startswith("reaction") or stage == "unrefined")
                  else mfg_c)
        ds = sorted(durs, reverse=True)
        waves = []
        for i in range(0, len(ds), cslots):
            batch = ds[i:i + cslots]
            if batch:
                waves.append(max(batch))    # Runde dauert wie ihr längster Job
        waves_by_char_stage[f"{cid}|{stage}"] = waves

    if kopien_lauf and _skill_ohne:
        _ein1648 = {}
        for o in _skill_ohne:
            _t48 = kopien_lauf.get(o["tid"], (o["tid"],))[0]
            _ein1648.setdefault((_t48, o["stage"]), dict(o, tid=_t48))
        _skill_ohne = list(_ein1648.values())
    total = (stage_times["fuel"] + stage_times["unrefined"] + stage_times["reaction_1"]
            + stage_times["reaction_2"]
            + stage_times["component"] + stage_times["end"])
    return {"assignments": assignments, "stage_times": stage_times,
            "stage_min_times": stage_min_times,
            "stage_max_times": stage_max_times,
            "stage_min_by": stage_min_by,
            "total_seconds": total, "per_char": dict(per_char),
            "skill_ohne": _skill_ohne,
            "per_char_stage": {f"{cid}|{st}": v
                               for (cid, st), v in per_char_stage.items()},
            "waves_by_char_stage": waves_by_char_stage}
