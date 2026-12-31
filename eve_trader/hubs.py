"""Regional / structure arbitrage: compare two trade locations and find items
that are cheaper at the source than they sell for at the target."""
import concurrent.futures as cf


from . import config, esi

_UA = {"User-Agent": "MotorMarket/0.1"}

# DIE 401/403-MELDUNG ALS SCHLUESSEL, NICHT ALS WORTLAUT.
# Bis Sitzung 22 stand in main_window `if "Kein Zugriff" in str(msg)` - und
# `msg` ist der bereits UEBERSETZTE Text. Auf der englischen Oberflaeche
# heisst er "No access to the order book of ...", die Bedingung traf also
# nie zu und die Neupruefung der Struktur lief dort NIE an. Wer eine
# uebersetzte Meldung spaeter wiedererkennen will, muss ueber den Katalog
# gehen - genau das macht `ist_zugriffsfehler`.
KEIN_ZUGRIFF_SCHLUESSEL = (
    "No access to the order book of „{name}“ with the linked "
    "character (check docking/market rights or the token).")


def ist_zugriffsfehler(text):
    """Stammt diese Fehlermeldung aus dem 401/403-Fall? Sprachunabhaengig:
    verglichen wird der Textanfang VOR dem Platzhalter, in beiden
    Fassungen - englischer Schluessel und deutscher Katalogeintrag."""
    from .sprache import KATALOG
    _de = KATALOG.get("de", {}).get(KEIN_ZUGRIFF_SCHLUESSEL,
                                    KEIN_ZUGRIFF_SCHLUESSEL)
    _vorn = [s.split("{name}")[0].strip()
             for s in (KEIN_ZUGRIFF_SCHLUESSEL, _de)]
    return any(v and v in (text or "") for v in _vorn)

# Built-in NPC trade hubs: (key, label, region_id, station_id)
NPC_HUBS = [
    ("jita", "Jita (The Forge)", 10000002, 60003760),
    ("amarr", "Amarr (Domain)", 10000043, 60008494),
    ("dodixie", "Dodixie (Sinq Laison)", 10000032, 60011866),
    ("rens", "Rens (Heimatar)", 10000030, 60004588),
    ("hek", "Hek (Metropolis)", 10000042, 60005686),
]

# Station owner corp + faction per hub — these are the standings that reduce the
# broker fee at that hub (corp reduces 0.02%/pt, faction 0.03%/pt). Verified
# against EVE station ownership.
HUB_OWNERS = {
    "jita":    {"corp": "Caldari Navy",     "faction": "Caldari State"},
    "amarr":   {"corp": "Emperor Family",   "faction": "Amarr Empire"},
    "dodixie": {"corp": "Federation Navy",  "faction": "Gallente Federation"},
    "rens":    {"corp": "Brutor Tribe",     "faction": "Minmatar Republic"},
    "hek":     {"corp": "Boundless Creation", "faction": "Minmatar Republic"},
}


# ---------------------------------------------------------------------------
# ZUSAETZLICHE NPC-STATIONEN ALS HUB (emm952, Discord Robust 18.11.2026: "will
# we be allowed to add another NPC station to Hubs?"; Nutzer: "von Region auf
# Station wuerde generell Sinn machen" / "nicht dass wir da was kaputt machen").
#
# DIE HUB-NUMMER: fuer die fuenf festen Hubs bleibt sie die REGION (so stehen
# ihre Preise seit jeher in der Datenbank - "hub:10000002"; nichts wird
# umgeschluesselt, also kann nichts verloren gehen). Eine ZUSAETZLICHE Station
# traegt ihre STATIONS-Nummer (>= 60 Mio, Regionen liegen bei 10 Mio - die zwei
# Bereiche ueberschneiden sich nie). Damit koennen mehrere Stationen derselben
# Region nebeneinander stehen, ohne einander die Preise zu ueberschreiben.
# ---------------------------------------------------------------------------
STATION_AB = 60_000_000
EXTRA = []          # [(key, label, region_id, station_id)] - s. extra_setzen


def extra_setzen(liste) -> list:
    """Die zusaetzlichen NPC-Stationen aus den Einstellungen uebernehmen
    (`settings["npc_hubs_extra"]` = [{"station_id", "name", "region_id"}]).
    Kaputte Eintraege, die fuenf festen Hubs und Doppelte fallen weg."""
    del EXTRA[:]
    fest = {sid for _k, _l, _r, sid in NPC_HUBS}
    gesehen = set()
    for e in (liste or []):
        try:
            sid = int(e.get("station_id") or 0)
            rid = int(e.get("region_id") or 0)
        except (AttributeError, TypeError, ValueError):
            continue
        if sid < STATION_AB or rid <= 0 or sid in fest or sid in gesehen:
            continue
        gesehen.add(sid)
        EXTRA.append((f"st{sid}", str(e.get("name") or sid), rid, sid))
    return list(EXTRA)


def npc_hubs() -> list:
    """Feste Hubs + zusaetzliche Stationen, als (key, label, region, station)."""
    return list(NPC_HUBS) + list(EXTRA)


def nach_schluessel(key):
    """Hub-SCHLUESSEL ("jita" / "st60012345") -> (key, label, region,
    station) oder None (emm1111). Der Schluessel ist das, was "Sell in"
    und "Buy from" speichern; feste Hubs UND zusaetzliche Stationen."""
    if not isinstance(key, str) or not key:
        return None
    for h in npc_hubs():
        if h[0] == key:
            return h
    return None


def ist_extra_schluessel(key) -> bool:
    return isinstance(key, str) and any(h[0] == key for h in EXTRA)


def aufloesen(hub_id):
    """Hub-Nummer -> (key, label, region, station) oder None. Stations-Nummer
    (fest ODER zusaetzlich) wird ueber die Station gefunden, eine Region ueber
    den festen Hub dieser Region."""
    try:
        n = int(hub_id)
    except (TypeError, ValueError):
        return None
    if n >= STATION_AB:
        for h in npc_hubs():
            if h[3] == n:
                return h
        return None
    for h in NPC_HUBS:
        if h[2] == n:
            return h
    return None


def ist_extra(hub_id) -> bool:
    try:
        n = int(hub_id)
    except (TypeError, ValueError):
        return False
    return any(h[3] == n for h in EXTRA)


def region_von(hub_id):
    """Die ECHTE Region einer Hub-Nummer (fuer Historie und Orderabruf).
    Unbekanntes bleibt, wie es ist - eine Region ist ihre eigene Antwort."""
    h = aufloesen(hub_id)
    if h is not None:
        return h[2]
    return hub_id


def hub_id_fuer(region_id, station_id):
    """Hub-Nummer eines NPC-Orts: zusaetzliche Station -> ihre Stations-Nummer,
    sonst (fester Hub, unbekannt) die Region wie bisher."""
    if station_id and ist_extra(station_id):
        return int(station_id)
    return region_id


def standings_key(hub_id):
    """`hub_standings`-Schluessel einer Hub-Nummer. Feste Hubs: ihr Schluessel
    (Region wie bisher ueber hub_key_for_region, samt "jita"-Rueckfall).
    ZUSAETZLICHE Station: None - fuer sie sind keine Standings hinterlegt,
    die Broker-Gebuehr rechnet dann OHNE Rabatt (lieber zu hoch als zu tief)."""
    try:
        n = int(hub_id)
    except (TypeError, ValueError):
        return "jita"
    if n >= STATION_AB:
        for key, _l, _r, sid in NPC_HUBS:
            if sid == n:
                return key
        return None
    return hub_key_for_region(n)


def hub_key_for_region(region_id: int) -> str:
    """Map a scan region back to its hub key (defaults to jita)."""
    for key, _label, rid, _sid in NPC_HUBS:
        if rid == region_id:
            return key
    return "jita"


def station_for_region(region_id: int) -> int:
    """The hub STATION for a scan region (so a scan can be limited to the actual
    trade hub, not the whole region). Defaults to Jita 4-4."""
    # Eine Hub-Nummer im Stationsbereich IST die Station (emm952).
    try:
        if int(region_id) >= STATION_AB:
            return int(region_id)
    except (TypeError, ValueError):
        pass
    for _key, _label, rid, sid in NPC_HUBS:
        if rid == region_id:
            return sid
    return NPC_HUBS[0][3]


# ---------------------------------------------------------------------------
# KAUF-ORDERS MIT REICHWEITE ZAEHLEN AM HUB MIT (emm1119).
# Discord Spaceballs 2, 29.11.2026: "There might also be an issue if you are
# e.g. in Perimeter, 1j away from Jita, that it doesn't get the top prices
# correct." Nutzer: "dann koennen ja Leute in Perimeter mich in Jita
# ueberbieten" - "genau kauforder Regional machen".
#
# IM SPIEL verkauft ein Verkaeufer an die HOECHSTE Kauf-Order, die ihn
# erreicht - egal wo sie haengt. Der Markt-Scan zaehlte nur Orders, die IN der
# Hub-Station liegen. GEMESSEN (oeffentliche ESI-Daten The Forge, 29.11.2026):
# bei 3'862 von 18'103 Typen mit Kauf-Order in Jita 4-4 (21,3 %) schlaegt eine
# Order ausserhalb, deren Reichweite Jita erreicht, den Bestpreis der Station;
# 3'802 davon haengen in Perimeter (fast alle in Strukturen, Reichweite 1
# Sprung). Aufpreis im Median 0,17 %, bei 1'295 Typen ueber 1 %.
#
# GENAU, NICHT GENAEHERT: die Sprungzahl kommt aus ESI (/route/) und wird
# dauerhaft gemerkt. Anders als beim Order-Update (emm408, dort zaehlt jede
# Sprung-Reichweite als Konkurrent - lieber einer zu viel) waere ein zu hoher
# Kaufpreis hier ein versprochener Erloes, den es nicht gibt. Ist eine
# Sprungzahl nicht zu bekommen, zaehlt die Order NICHT.
# SELL-Orders haben keine Reichweite - sie bleiben stationsgebunden.
# SPIELERSTRUKTUREN als Hub: deren Abruf kennt nur die eigenen Orders der
# Struktur - `struktur_regional` holt den Rest der Region dazu (emm1472).
# ---------------------------------------------------------------------------
_SPRUNG = {}
_SPRUNG_GELADEN = [False]


def _sprung_datei() -> str:
    import os
    return os.path.join(config.app_data_dir(), "sprung_cache.json")


def _sprung_laden():
    if _SPRUNG_GELADEN[0]:
        return
    _SPRUNG_GELADEN[0] = True
    try:
        import json
        with open(_sprung_datei(), encoding="utf-8") as f:
            for k, v in (json.load(f) or {}).items():
                _SPRUNG[str(k)] = int(v)
    except Exception:
        pass


def _sprung_speichern():
    try:
        import json
        with open(_sprung_datei(), "w", encoding="utf-8") as f:
            json.dump(_SPRUNG, f)
    except Exception:
        pass


def _route_holen(von, nach):
    """Spruenge von -> nach laut ESI (kuerzeste Route) oder None."""
    r = esi._get_with_retry(f"{config.ESI_BASE}/route/{int(von)}/{int(nach)}/",
                            headers=_UA, timeout=20)
    if r.status_code != 200:
        return None
    return max(0, len(r.json()) - 1)


def spruenge_viele(systeme, ziel, holen=None) -> dict:
    """{system: Spruenge bis `ziel` | None} - aus dem Merker, Fehlendes per
    ESI (gleichzeitig), neu Gefundenes wird gespeichert. Ein gescheiterter
    Abruf bleibt None und wird NICHT gemerkt (naechster Scan versucht es
    wieder)."""
    _sprung_laden()
    holen = holen or _route_holen
    aus, fehlt = {}, []
    for s in set(int(x) for x in (systeme or ())):
        if s == int(ziel):
            aus[s] = 0
        elif f"{s}-{int(ziel)}" in _SPRUNG:
            aus[s] = _SPRUNG[f"{s}-{int(ziel)}"]
        else:
            fehlt.append(s)
    if fehlt:
        def _eins(s):
            try:
                return s, holen(s, ziel)
            except Exception:
                return s, None
        with cf.ThreadPoolExecutor(max_workers=8) as ex:
            neu = list(ex.map(_eins, fehlt))
        geaendert = False
        for s, n in neu:
            aus[s] = n
            if n is not None:
                _SPRUNG[f"{s}-{int(ziel)}"] = int(n)
                geaendert = True
        if geaendert:
            _sprung_speichern()
    return aus


def station_system(station_id):
    """Sonnensystem einer NPC-Station (ESI /universe/stations/, dauerhaft
    gemerkt) oder None - fuer Items, die an der Station selbst gerade
    keine Order haben (emm1120)."""
    _sprung_laden()
    k = f"st{int(station_id)}"
    if k in _SPRUNG:
        return _SPRUNG[k]
    try:
        r = esi._get_with_retry(
            f"{config.ESI_BASE}/universe/stations/{int(station_id)}/",
            headers=_UA, timeout=20)
        if r.status_code != 200:
            return None
        s = int(r.json()["system_id"])
    except Exception:
        return None
    _SPRUNG[k] = s
    _sprung_speichern()
    return s


def kauf_kandidat(o, station_id):
    """Eine Kauf-Order AUSSERHALB der Station, die sie erreichen KOENNTE
    (Reichweite groesser als "station") -> (type_id, preis, menge, reichweite,
    system, Mindestmenge) oder None. Rein."""
    try:
        if not o.get("is_buy_order") or o.get("location_id") == station_id:
            return None
        rg = str(o.get("range"))
        if rg in ("station", "None", ""):
            return None
        return (o["type_id"], o["price"], o["volume_remain"], rg,
                o.get("system_id"), int(o.get("min_volume") or 1))
    except (KeyError, AttributeError):
        return None


def reichweite_erreicht(reichweite, system, hub_system, spruenge) -> bool:
    """Erreicht eine Kauf-Order mit dieser Reichweite den Hub? `spruenge` =
    {system: Spruenge bis zum Hub | None}. Unbekanntes zaehlt NICHT. Rein."""
    rg = str(reichweite)
    if rg == "region":
        return True
    if system is None or hub_system is None:
        return False
    try:
        gleich = int(system) == int(hub_system)
    except (TypeError, ValueError):
        return False
    if rg == "solarsystem":
        return gleich
    try:
        n = int(rg)
    except ValueError:
        return False
    if gleich:
        return True
    j = (spruenge or {}).get(int(system))
    return j is not None and j <= n


def hub_stationen() -> set:
    """Die festen Handels-Hubs (Jita 4-4, Amarr, Dodixie, Rens, Hek)."""
    return {h[3] for h in NPC_HUBS}


def eigene_order_deckt(reichweite, mein_system, ziel_system, spruenge_fn=None) -> bool:
    """Deckt MEINE Kauf-Order (Feld `range`) ein anderes System ab? (emm1471)

    MAERKTE SIND REGIONAL (Nutzer 17.12.2026: "die maerkte funktionieren
    Regional nicht nur auf station begrenzt"). Wer in Perimeter mit 1 Sprung
    Reichweite kauft, will den Verkaeufer in Jita - der verkauft dort aber an
    die hoechste Order, auch wenn DIE nur in der Station gilt. Ist die
    Entfernung nicht zu bekommen, gilt sie als abgedeckt (lieber ein
    Konkurrent zu viel als ein uebersehener, wie emm408)."""
    rg = str(reichweite)
    if rg in ("station", "None", ""):
        return False
    if mein_system is None or ziel_system is None:
        return rg == "region"
    spr = {}
    if rg not in ("region", "solarsystem") and int(mein_system) != int(ziel_system):
        spr = (spruenge_fn or spruenge_viele)({int(mein_system)}, int(ziel_system))
        if spr.get(int(mein_system)) is None:
            return True
    return reichweite_erreicht(rg, mein_system, ziel_system, spr)


def kauf_reichweite_anwenden(agg, kandidaten, hub_system, spruenge_fn=None) -> int:
    """Die Kandidaten, die den Hub erreichen, in die Kauf-Seite von `agg`
    einrechnen (buy_max, buy_qty und - wo vorhanden - buy_orders,
    buy_best_qty). Nur Typen, die am Hub ueberhaupt gehandelt werden (schon
    in `agg`). -> Anzahl eingerechneter Orders."""
    if not kandidaten or hub_system is None:
        return 0
    systeme = set()
    for _t, _p, _v, rg, sysid, *_mind in kandidaten:
        if sysid is not None and rg not in ("region", "solarsystem"):
            systeme.add(int(sysid))
    spr = (spruenge_fn or spruenge_viele)(systeme, hub_system) if systeme else {}
    n = 0
    neu1671 = set()
    for tid, preis, menge, rg, sysid, *_mind in kandidaten:
        a = agg.get(tid)
        if a is None or not reichweite_erreicht(rg, sysid, hub_system, spr):
            continue
        n += 1
        if "buy_orders" in a:
            a["buy_orders"] += 1
        a["buy_qty"] += menge
        if "buy_leiter" in a:                               # emm1671
            a["buy_leiter"].append((preis, menge, *_mind))
            neu1671.add(tid)
        if preis > a["buy_max"]:
            a["buy_max"] = preis
            if "buy_best_qty" in a:
                a["buy_best_qty"] = menge
        elif preis == a["buy_max"] and "buy_best_qty" in a:
            a["buy_best_qty"] += menge
    for tid in neu1671:
        agg[tid]["buy_leiter"].sort(key=lambda x: -x[0])
    return n


def region_kauforders(region_id: int) -> list:
    """ALLE Kauf-Orders einer Region (oeffentlich, emm1472). Eine fehlende
    Seite ist ein Fehler - lieber keine Auskunft als eine lueckenhafte."""
    url = f"{config.ESI_BASE}/markets/{int(region_id)}/orders/"

    def seite(p):
        r = esi._get_with_retry(url, params={"order_type": "buy", "page": p},
                                headers=_UA, timeout=40)
        r.raise_for_status()
        return r
    erste = seite(1)
    aus = list(erste.json() or [])
    n = int(erste.headers.get("X-Pages", "1"))
    if n > 1:
        with cf.ThreadPoolExecutor(max_workers=16) as ex:
            for r in ex.map(seite, range(2, n + 1)):
                aus += r.json() or []
    return aus


def struktur_regional(agg, structure_id, region_id, system, holen=None,
                      eigene_reichweite=None, eigene_ids=()) -> int:
    """KAUF-ORDERS DER REGION, DIE EINE SPIELER-STRUKTUR ERREICHEN, in ihre
    Kaufpreise einrechnen (emm1472) - dieselbe Regel wie beim Scan einer
    NPC-Station (emm1119).

    Nutzer 17.12.2026: "das muesste man auch so fixen, alles andere wuerde
    Order erstellen die nicht ausgeloest weirden" - wer den hoechsten
    Kaufpreis der Struktur ueberbietet, liegt sonst unter einer Order von
    nebenan und wird nie bedient. Ohne bekanntes System zaehlen nur die
    Orders, die fuer die ganze Region gelten. -> Anzahl eingerechneter
    Orders; ein gescheiterter Abruf wirft (der Aufrufer sagt es).

    `eigene_reichweite` (emm1473): womit der Nutzer hier kauft
    (`store.kauf_reichweite_am_ort`). Deckt sie einen Handels-Hub ab, steht
    dessen hoechste Kauf-Order in `buy_konk` - zum Ueberbieten, nicht als
    Erloes (s. `store.kauf_zu_schlagen`)."""
    if not agg or not region_id:
        return 0
    orders = (holen or region_kauforders)(int(region_id))
    if eigene_reichweite:
        _hubs, _deckt, _eig = hub_stationen(), {}, set(eigene_ids or ())
        for o in orders:
            a = agg.get(o.get("type_id"))
            if (a is None or not o.get("is_buy_order")
                    or o.get("location_id") not in _hubs
                    or o.get("order_id") in _eig):
                continue
            _s = o.get("system_id")
            if _s not in _deckt:
                _deckt[_s] = eigene_order_deckt(eigene_reichweite, system, _s)
            if _deckt[_s]:
                a["buy_konk"] = max(float(a.get("buy_konk") or 0.0),
                                    float(o["price"]))
    kand = [k for k in (kauf_kandidat(o, int(structure_id)) for o in orders)
            if k is not None]
    if system is None:
        return kauf_reichweite_anwenden(agg, kand, -1, lambda _s, _z: {})
    return kauf_reichweite_anwenden(agg, kand, int(system))


def fetch_hub_orders(region_id: int, station_id: int, progress=None) -> dict:
    """Best buy/sell + on-book qty per type at a specific NPC station.
    Fehlgeschlagene Seiten werden NICHT still weggelassen (das hieße: falsche
    sell_min/buy_max im Vergleich) - erst Retry pro Seite (esi._get_with_retry),
    dann serieller Nachversuch, sonst harter Fehler."""
    url = f"{config.ESI_BASE}/markets/{region_id}/orders/"
    first = esi._get_with_retry(url, params={"order_type": "all", "page": 1},
                                headers=_UA, timeout=40)
    pages = int(first.headers.get("X-Pages", "1"))
    agg = {}
    kand1119, hubsys1119 = [], [None]      # emm1119, s. oben

    def fold(orders):
        for o in orders:
            if o["location_id"] != station_id:
                _k1119 = kauf_kandidat(o, station_id)
                if _k1119 is not None:
                    kand1119.append(_k1119)
                continue
            if hubsys1119[0] is None:
                hubsys1119[0] = o.get("system_id")
            tid = o["type_id"]
            a = agg.setdefault(tid, {"sell_min": 0.0, "buy_max": 0.0,
                                     "sell_qty": 0, "buy_qty": 0,
                                     "sell_orders": [], "buy_leiter": []})
            if o["is_buy_order"]:
                a["buy_leiter"].append((o["price"], o["volume_remain"],
                                        int(o.get("min_volume") or 1)))
                a["buy_qty"] += o["volume_remain"]
                a["buy_max"] = max(a["buy_max"], o["price"])
            else:
                a["sell_qty"] += o["volume_remain"]
                a["sell_min"] = o["price"] if a["sell_min"] == 0 else min(a["sell_min"], o["price"])
                a["sell_orders"].append((o["price"], o["volume_remain"]))

    fold(first.json())
    if progress:
        progress(1, pages)

    def get_page(p):
        r = esi._get_with_retry(url, params={"order_type": "all", "page": p},
                                headers=_UA, timeout=40)
        return r.json()

    failed_pages = []
    with cf.ThreadPoolExecutor(max_workers=16) as ex:
        futures = {ex.submit(get_page, p): p for p in range(2, pages + 1)}
        done = 1
        for fut in cf.as_completed(futures):
            try:
                fold(fut.result())
            except Exception:
                failed_pages.append(futures[fut])
            done += 1
            if progress:
                progress(done, pages)
    still_failed = []
    for p in sorted(failed_pages):
        try:
            fold(get_page(p))
        except Exception:
            still_failed.append(p)
    if still_failed:
        from .sprache import t as _txt
        raise RuntimeError(_txt(
            "Hub fetch incomplete: {n} of {pages} order book pages could not be "
            "loaded (e.g. page {p}) \u2013 the comparison would be distorted, "
            "please try again.").format(n=len(still_failed), pages=pages,
                                         p=still_failed[0]))
    kauf_reichweite_anwenden(agg, kand1119, hubsys1119[0])
    return agg


def load_location_orders(loc: dict, settings, progress=None) -> dict:
    """loc is a favourite/hub dict: {kind:'hub'|'structure', ...}.
    WICHTIG: liefert für BEIDE Seiten dieselbe Form wie fetch_hub_orders -
    insbesondere sell_orders als PREISLEITER [(preis, menge), …]. Der alte
    Pfad nahm esi.fetch_structure_orders, dessen sell_orders eine ANZAHL
    (int) ist - hubs.arbitrage sortiert die Quell-Leiter und stürzte bei
    Struktur-QUELLE mit "'int' object is not iterable" ab (Nutzer-Fall
    X47L-Q -> 4-HWWF; NPC->Struktur lief nur, weil dort die NPC-Seite die
    Quelle war)."""
    if loc["kind"] == "hub":
        return fetch_hub_orders(loc["region_id"], loc["station_id"], progress)
    try:
        book = esi.fetch_structure_orders_full(
            settings["client_id"], loc["character_id"],
            loc["structure_id"], progress)
    except Exception as e:
        code = getattr(getattr(e, "response", None), "status_code", None)
        if code in (401, 403):
            from .sprache import t as _txt
            raise RuntimeError(_txt(KEIN_ZUGRIFF_SCHLUESSEL).format(
                    name=loc.get('name', loc['structure_id']))) from e
        raise
    agg = {tid: {"sell_min": b["sell_min"], "buy_max": b["buy_max"],
                 "sell_qty": b["sell_qty"], "buy_qty": b["buy_qty"],
                 "sell_orders": list(b["sell"]),
                 "buy_leiter": list(b.get("buy_mind") or b.get("buy") or [])}
           for tid, b in book.items()}
    # (emm1472) wie an einer NPC-Station: auch Kauf-Orders der Region, die
    # bis hierher reichen. Scheitert das, gelten die der Struktur allein.
    try:
        _sys = esi.resolve_structure(
            settings["client_id"], loc["character_id"],
            loc["structure_id"]).get("solar_system_id")
    except Exception:
        _sys = None
    try:
        struktur_regional(agg, loc["structure_id"], loc.get("region_id"), _sys)
    except Exception as e:
        print("structure orders: regional buy orders not loaded:", e)
    return agg


def leere_zielmaerkte(source: dict, target: dict, deals: list, cap: int = 200) -> list:
    """Kandidaten fuer den Fall "am Ziel liegt NICHTS, obwohl dort gehandelt
    wird" - nach Quell-Wert sortiert, gedeckelt.

    NUTZER (Sitzung 16): "Falls der Zielhub ein Item gar nicht mehr hat, was
    passiert dann mit dem Tool? Eigentlich waere das eine wahre Goldgrube,
    ein Item was Handelsvolumen hat, aber der Markt leer ist. So etwas muss
    gefunden werden!"

    GEMESSEN, WARUM ES BISHER NICHT GEFUNDEN WURDE - `arbitrage` hat zwei
    harte Ausstiege:
      * `t = target.get(tid); if not t: continue`  -> Item am Ziel unbekannt
      * `if sell_price <= 0: continue`             -> keine Sell-Orders da
    Und `load_location_orders` baut das Ziel-Orderbuch AUS den vorhandenen
    Orders: ein Item ohne jede Order ist dort gar kein Eintrag. Genau der
    interessante Fall fiel also raus, BEVOR die Absatzpruefung begann.

    DIESE FUNKTION SUCHT NUR AUS, SIE BEWERTET NICHT. Ob am Ziel wirklich
    gehandelt wird, kann sie nicht wissen - das steht in der Markthistorie
    und wird vom Aufrufer geprueft. Sie liefert die type_ids, fuer die sich
    ein Historien-Abruf lohnt.

    RANGFOLGE nach `sell_min * min(sell_qty, 100)`: ein GROBER Stellvertreter
    fuer "wie viel Kapital koennte diese Luecke aufnehmen". Der echte Wert
    waere (Zielpreis - Quellpreis) x Menge - aber den Zielpreis gibt es ja
    gerade nicht, das ist der ganze Punkt. Die Deckelung bei 100 Stueck
    verhindert, dass ein einziger Riesenstapel billiger Ware die Liste
    belegt. Der Nutzer hat die Top 200 gewaehlt ("Scan bleibt schnell").
    """
    schon = {d.get("type_id") for d in (deals or [])}
    kandidaten = []
    for tid, s in (source or {}).items():
        if tid in schon:
            continue
        sell_min = s.get("sell_min") or 0
        if sell_min <= 0:
            continue                      # in der Quelle gar nicht kaufbar
        t = (target or {}).get(tid)
        # NUR WIRKLICH LEERE ZIELE. Liegt dort eine Sell-Order, ist es der
        # normale Fall und `arbitrage` hat ihn bereits bewertet (oder wegen
        # der Marge verworfen - das ist dann kein leerer Markt).
        if t is not None and (t.get("sell_min") or 0) > 0:
            continue
        menge = min(int(s.get("sell_qty") or 0), 100)
        kandidaten.append((sell_min * max(menge, 1), tid))
    kandidaten.sort(reverse=True)
    return [tid for _w, tid in kandidaten[:max(0, int(cap))]]


def bewerte_leeren_markt(tid, quell_preis, hist, tax, broker, ziel_eintrag=None,
                         quell_leiter=None):
    """Macht aus einem leeren Zielmarkt einen Treffer - oder None.

    ES GIBT AM ZIEL KEINEN PREIS. Das ist der ganze Punkt und zugleich das
    Problem: was dort erzielbar ist, ist eine SCHAETZUNG. Genommen wird der
    30-Tage-DURCHSCHNITT aus der Markthistorie, nicht das Hoch - eine grosse
    gruene Marge, die auf dem Bestpreis eines einzelnen Tages steht, waere
    eine Luege (Regel 3: im Zweifel die schlechtere Zahl).

    ABSATZ IN DER HISTORIE IST NICHT ABSATZ HEUTE. Ein Item mit Umsatz vor
    drei Wochen und nichts seither ist tot, keine Goldgrube. Deshalb wird
    auf TAGE MIT UMSATZ IN DEN LETZTEN 7 gefiltert, nicht auf den
    30-Tage-Schnitt.

    Rueckgabe: dict in derselben Form wie `arbitrage`, zusaetzlich
    `leerer_markt=True` und `sell_geschaetzt=True` - die Oberflaeche MUSS
    das kennzeichnen koennen, sonst sieht eine Schaetzung aus wie ein
    gerechneter Preis.
    """
    if not hist or quell_preis <= 0:
        return None
    # NACH DATUM, NICHT NACH POSITION (emm848, Begruendung bei
    # market.fenster_nach_datum): hist[-7:] waren die letzten 7
    # HANDELSTAGE - bei einem toten Item liegen die Monate zurueck, und
    # genau diese Funktion haette ihn dann "mit nachgewiesenem Absatz"
    # geadelt.
    from . import market as _mk_fnd
    _fnd = _mk_fnd.fenster_nach_datum
    letzte7 = _fnd(hist, 7)
    tage_mit_umsatz = sum(1 for r in letzte7 if (r.get("volume") or 0) > 0)
    if tage_mit_umsatz < 1:
        return None                       # am Ziel wird gar nicht gehandelt
    letzte30 = _fnd(hist, 30)
    preise = [r.get("average") or 0 for r in letzte30
              if (r.get("volume") or 0) > 0 and (r.get("average") or 0) > 0]
    if not preise:
        return None
    schaetzung = sum(preise) / len(preise)
    netto = schaetzung * (1 - tax - broker)
    gewinn = netto - quell_preis
    if gewinn <= 0:
        return None
    tagesmenge = sum((r.get("volume") or 0) for r in letzte30) / 30.0
    t = ziel_eintrag or {}
    # (emm1675) DIE LEITER DER QUELLE GEHOERT DAZU: ohne sie war der Einkauf
    # der Preis des billigsten EINEN Stuecks (423 % statt 7,4 %), und die
    # Preisleiter unten kam vom Hub oben statt von der gewaehlten Quelle.
    d = {
        "type_id": tid,
        "modus": "relist", "want": 1,
        "source_sell": quell_preis,
        "target_sell": schaetzung,
        "target_buy": t.get("buy_max", 0) or 0,
        "profit_unit": gewinn,
        "margin": gewinn / quell_preis * 100.0,
        "target_demand": t.get("buy_qty", 0) or 0,
        "target_supply": 0,               # genau darum geht es: nichts da
        "sell_orders": sorted(quell_leiter or []),
        "leerer_markt": True,
        "sell_geschaetzt": True,
        "tage_mit_umsatz_7": tage_mit_umsatz,
        # DAS ZIEL-VOLUMEN GLEICH MITGEBEN. Diese Treffer laufen NICHT durch
        # die normale Absatz-Schleife des Scans (sie standen nie in deren
        # id-Liste) - ohne diesen Wert stuende in der Spalte "Ø daily vol
        # destination" ein Strich, ausgerechnet bei den Zeilen, deren
        # ganzer Sinn der nachgewiesene Absatz ist.
        "target_vol": tagesmenge,
        "target_frisch": _mk_fnd.tage_seit_handel(hist),
    }
    quelle_nach_absatz(d, tagesmenge)
    if d["profit_unit"] <= 0:
        return None
    d["score"] = d["profit_unit"] * max(1, min(int(tagesmenge), 10_000))
    return d


def leiter_schnitt(leiter, menge):
    """(Ø-Preis, gefuellte Stueck) fuer `menge` Stueck aus einer Preisleiter
    [(Preis, Stueck), ...] - die beste Stufe zuerst. Rein."""
    voll, isk = 0, 0.0
    for preis, vol in leiter:
        if voll >= menge:
            break
        n = min(menge - voll, vol)
        isk += n * preis
        voll += n
    return (isk / voll if voll else 0.0), voll


def abnehmbar(sell_leiter, buy_leiter, steuer):
    """Die Kauf-Orders, die sich mit der Ware der Quelle ueberhaupt bedienen
    lassen (emm1675) -> [(Preis, Stueck)], bestes Gebot zuerst. Eine Order mit
    Mindestmenge nimmt weniger gar nicht an - ein bekannter Koeder: 10'000 zu
    200, mindestens 10'000, waehrend die Quelle 50 hat. `buy_leiter` =
    [(Preis, Stueck[, Mindestmenge])]. Rein."""
    aus = []
    for preis, menge, *mind in sorted(buy_leiter or (), reverse=True):
        da = sum(v for p, v in sell_leiter or () if p < preis * (1 - steuer))
        if da >= min(mind[0] if mind else 1, menge):
            aus.append((preis, menge))
    return aus


ABSATZ_TAGE = 7     # Regional "Sell order": hoechstens so viele Tage Absatz


def absatz_menge(d, tage=ABSATZ_TAGE):
    """Was das Ziel in `tage` Tagen verkauft - so viel schlaegt Regional
    Trading bei "Sell order" hoechstens vor (emm1676, Nutzer 26.12.2026: "Ja,
    beide beheben"). Vorher galt die ganze guenstige Menge der Quelle:
    GEMESSEN Amarr -> Jita lagen 355 von 1018 Treffern ueber 7 Tagen Absatz,
    98 ueber 30. Aufgerundet; None, wenn der Absatz unbekannt ist (Struktur,
    nicht geholt) oder der Treffer ein Sofort-Verkauf ist."""
    import math
    if d.get("modus") != "relist" or d.get("target_vol") is None:
        return None
    return math.ceil(max(0.0, float(d["target_vol"])) * tage)


def lohnende_menge(d, marge=0.0):
    """Wie viele Stueck dieses Sofort-Treffers sich mit mindestens `marge`
    (Anteil) lohnen, nach Sales Tax und Fracht (emm1675) - Stufe gegen Stufe,
    wie `sofort_menge`. None, wenn der Treffer kein Sofort-Verkauf ist."""
    if d.get("modus") != "instant" or "buy_leiter" not in d:
        return None
    st, fr = float(d.get("steuer") or 0.0), float(d.get("haul_unit") or 0.0)
    return sofort_menge(d.get("sell_orders"),
                        [((p * (1 - st) - fr) / (1 + marge), v)
                         for p, v in d["buy_leiter"]], 0.0)


def sofort_menge(sell_leiter, buy_leiter, steuer):
    """Wie viele Stueck lohnen sich, wenn man an der Quelle aus Sell-Orders
    kauft und am Ziel SOFORT an Kauf-Orders verkauft (emm1671)? Stufe gegen
    Stufe, solange das Gebot nach Sales Tax ueber dem Kaufpreis liegt. Vorher
    galt das hoechste Gebot fuer jede Menge - eine Kauf-Order ueber 1 Stueck
    machte 1000 Stueck zum Geschaeft. Rein."""
    s = [[p, v] for p, v in sorted(sell_leiter or ()) if v > 0]
    b = [[p, v] for p, v in sorted(buy_leiter or (), reverse=True) if v > 0]
    i = j = menge = 0
    while i < len(s) and j < len(b) and b[j][0] * (1 - steuer) > s[i][0]:
        n = min(s[i][1], b[j][1])
        menge += n
        s[i][1] -= n
        b[j][1] -= n
        i += s[i][1] <= 0
        j += b[j][1] <= 0
    return menge


def sofort_mit_fracht(d, fracht):
    """Ein Sofort-Treffer samt Fracht je Stueck (emm1805, Pruefung Block 4):
    die Fracht macht die letzten, knappen Stuecke zum Verlust. Bisher wurde
    sie vom Schnitt ALLER Stuecke abgezogen - ein Treffer, bei dem sich nur
    die besten 5 von 40 lohnen, stand mit zu kleiner Marge da oder fehlte
    ganz ("freight eats the profit"). Jetzt Preis, Gewinn und Menge nur fuer
    die Stuecke, die sich MIT Fracht lohnen. Kopie, wenn sich etwas aendert;
    `profit_unit` bleibt vor Fracht. Rein."""
    if d.get("modus") != "instant" or not d.get("buy_leiter") or fracht <= 0:
        return d
    n = lohnende_menge(dict(d, haul_unit=fracht))
    if not n or n >= (d.get("target_demand") or 0):
        return d
    want = min(n, 1000)
    buy = leiter_schnitt(sorted(d["sell_orders"]), want)[0]
    sell = leiter_schnitt(sorted(d["buy_leiter"], reverse=True), want)[0]
    profit = sell * (1 - float(d.get("steuer") or 0.0)) - buy
    return dict(d, source_sell=buy, target_buy=sell, profit_unit=profit,
                margin=profit / buy * 100.0, target_demand=n, want=want)


def quelle_nach_absatz(d, tagesmenge):
    """Regional "Sell order" (emm1671): den Einkaufspreis eines Treffers ueber
    mindestens ein VIERTEL des Tagesabsatzes am Ziel mitteln - beim Suchen ist
    der noch nicht bekannt, und ohne Kauf-Orders am Ziel zaehlte nur das
    billigste EINE Stueck der Quelle. Aendert `d`, nur nach oben."""
    import math
    want = min(1000, math.ceil(max(0.0, float(tagesmenge or 0)) / 4.0))
    if (d.get("modus") != "relist" or want <= (d.get("want") or 1)
            or not d.get("sell_orders")):
        return d
    buy, _voll = leiter_schnitt(d["sell_orders"], want)
    if buy > d["source_sell"]:
        d["profit_unit"] -= buy - d["source_sell"]
        d["source_sell"] = buy
        d["margin"] = d["profit_unit"] / buy * 100.0
        d["want"] = want
    return d


def arbitrage(source: dict, target: dict, settings: dict, filters: dict,
              sell_mode: str = "relist", target_is_structure: bool = False) -> list:
    """Buy at source (sell orders), sell at target. Returns ranked deals.
    In a player Upwell structure the sell-order broker fee is the structure's
    fee (0.5% SCC surcharge + owner %), not the skill-reduced NPC fee."""
    tax = settings["sales_tax_pct"] / 100.0
    if target_is_structure:
        broker = settings.get("structure_broker_pct", 1.0) / 100.0
    else:
        broker = settings["broker_fee_pct"] / 100.0
    pmin = filters.get("price_min", 0) or 0
    pmax = filters.get("price_max", 0) or 0
    min_margin = filters.get("min_margin", 0) or 0
    min_profit = filters.get("min_profit_isk", 0) or 0
    min_liq = filters.get("min_liquidity", 0) or 0
    cap = filters.get("max_items", 400)

    out = []
    for tid, s in source.items():
        # realistic source buy price: average to fill a representative quantity,
        # so a single ghost order at the very bottom can't distort the margin
        ladder = sorted(s.get("sell_orders", []))
        sell_min = s["sell_min"]
        if sell_min <= 0:
            continue
        t = target.get(tid)
        if not t:
            continue
        want = min(max(int(t.get("buy_qty", 0)), 1), 1000)
        if sell_mode == "instant":
            _leiter = abnehmbar(ladder, t.get("buy_leiter") or
                                [(t["buy_max"], max(1, int(t["buy_qty"] or 0)))],
                                tax)
            _lohnt = sofort_menge(ladder, _leiter, tax)
            if not _lohnt:
                continue                    # emm1671: kein Stueck mit Gewinn
            want = min(max(1, _lohnt), 1000)
        buy, filled = leiter_schnitt(ladder, want)
        buy = buy if filled else sell_min
        if buy <= 0:
            continue
        if pmin and buy < pmin:
            continue
        if pmax and buy > pmax:
            continue
        if sell_mode == "instant":
            sell_price = leiter_schnitt(_leiter, want)[0]
            net = sell_price * (1 - tax)
            liquidity = _lohnt
        else:
            sell_price = t["sell_min"]
            net = sell_price * (1 - tax - broker)
            liquidity = t["buy_qty"]  # demand at target
        if sell_price <= 0:
            continue
        profit = net - buy
        if profit < min_profit:
            continue
        margin = (profit / buy * 100) if buy else 0
        if margin < min_margin:
            continue
        if min_liq and liquidity < min_liq:
            continue
        out.append({
            "type_id": tid,
            "source_sell": buy,
            "target_sell": t["sell_min"],
            "target_buy": sell_price if sell_mode == "instant" else t["buy_max"],
            "profit_unit": profit,
            "margin": margin,
            "target_demand": liquidity,
            "modus": sell_mode, "want": want,               # emm1671
            **({"buy_leiter": _leiter, "steuer": tax}       # emm1675
               if sell_mode == "instant" else {}),
            "target_supply": t["sell_qty"],
            "sell_orders": sorted(s.get("sell_orders", [])),
            "score": profit * max(1, min(liquidity, 10_000)),
        })
    out.sort(key=lambda r: r["score"], reverse=True)
    return out[:cap]


def regional_am_tag(d, anteil, tage):
    """Gewinn je Tag eines Regional-Treffers mit eigener Sell-Order
    (emm1688): vom Tagesabsatz am Ziel der Anteil `anteil` aus der
    Einkaufsliste, eingekauft fuer `tage` Tage - und zwar Stufe fuer Stufe aus
    den Sell-Orders der Quelle. Liegt dort weniger, zaehlt nur das. None, wenn
    Absatz oder Orders unbekannt sind. Rein."""
    vol, orders = d.get("target_vol"), d.get("sell_orders")
    if not vol or not isinstance(orders, list) or not orders or tage <= 0:
        return None
    rest = max(1, int(round(float(vol) * tage * anteil)))
    basis = float(d["profit_unit"]) + float(d["source_sell"])
    summe = 0.0
    for preis, menge in sorted(orders):
        if rest <= 0 or basis - preis <= 0:
            break
        n = min(rest, menge)
        summe += n * (basis - preis)
        rest -= n
    return summe / tage


def sofort_gewinn(d):
    """Gewinn EINER Fahrt bei Sofort-Verkauf an die Kauf-Orders am Ziel
    (emm1688): Stufe gegen Stufe wie `sofort_menge`, nach Sales Tax und
    Fracht. Danach sind die Kauf-Orders weg - deshalb nie "je Tag". Rein."""
    st, fr = float(d.get("steuer") or 0.0), float(d.get("haul_unit") or 0.0)
    s = [[p, v] for p, v in sorted(d.get("sell_orders") or ()) if v > 0]
    b = [[p * (1 - st) - fr, v] for p, v in
         sorted(d.get("buy_leiter") or (), reverse=True) if v > 0]
    i = j = 0
    summe = 0.0
    while i < len(s) and j < len(b) and b[j][0] > s[i][0]:
        n = min(s[i][1], b[j][1])
        summe += n * (b[j][0] - s[i][0])
        s[i][1] -= n
        b[j][1] -= n
        i += s[i][1] <= 0
        j += b[j][1] <= 0
    return summe
