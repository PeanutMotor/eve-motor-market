"""Assets tab helpers (emm863) - pure functions, testable without network.

User request 08.11.2026: a new main tab "Assets" with one card per
character (same look as Industry jobs), every station/structure the
character keeps items at as a fold-out, and a live search box: typing
"Retribution" leaves only the cards of characters that own Retributions,
each card showing the stations they sit at and, unfolded, how many.
"""

from .esi import container_wurzeln


def ort_art(lid):
    """"station" | "system" | "structure" | "other" fuer eine
    Orts-ID (emm865, Nutzer-Screenshot: "teilweise nur zahlen anstatt
    Struktur Namen koennten auch WH's sein wie Terra").

    #30000852 war ein SONNENSYSTEM (Assets "im All", auch Wurmloecher
    wie Thera, J-Space: 31xxxxxx), keine Struktur - der Struktur-Abruf
    scheiterte daran und frass das Fehlerbudget leer, wonach auch echte
    Strukturen namenlos blieben. ID-Baender wie in is_npc_station:
    NPC-Stationen 60-64 Mio, Sonnensysteme 30-34 Mio, Spielerstrukturen
    ab 10^12."""
    try:
        lid = int(lid)
    except (TypeError, ValueError):
        return "other"
    if 60000000 <= lid < 64000000:
        return "station"
    if 30000000 <= lid < 34000000:
        return "system"
    if lid >= 10 ** 12:
        return "structure"
    return "other"


def orte_mengen(assets):
    """{root_location_id: {type_id: qty}} from a raw ESI assets list.

    EVERY row counts and is pinned to its ROOT location (station,
    structure or solar system): items inside containers and ships hang
    on item_ids - `container_wurzeln` walks the chain up (emm807). This
    is a WAREHOUSE view, deliberately unlike the build-material rules in
    `bestand_an_orten` (ships' fittings excluded there): whoever searches
    "Retribution" here wants fitted and bagged hulls found too.
    """
    wurzeln = container_wurzeln(assets)
    out = {}
    for a in (assets or []):
        try:
            iid = int(a["item_id"])
            tid = int(a["type_id"])
            qty = int(a.get("quantity") or 1)
        except (KeyError, TypeError, ValueError):
            continue
        ort = wurzeln.get(iid)
        if not ort:
            continue
        je = out.setdefault(int(ort), {})
        je[tid] = je.get(tid, 0) + qty
    return out


def platz_art(flag):
    """What kind of bay an ESI `location_flag` is (emm1890): "fitted",
    "cargo", "fleet", "ships", "drones", "fighters", "fuel", "hold",
    "safety", "deliveries" - or "" for a plain hangar/container slot."""
    f = str(flag or "")
    if f.startswith(("HiSlot", "MedSlot", "LoSlot", "RigSlot",
                     "SubSystemSlot", "ServiceSlot")):
        return "fitted"
    if f.startswith("Fighter"):
        return "fighters"
    if f.startswith("Specialized") or f.endswith("Hold"):
        return "fuel" if f == "SpecializedFuelBay" else "hold"
    return {"Cargo": "cargo", "FleetHangar": "fleet",
            "ShipHangar": "ships", "DroneBay": "drones",
            "AssetSafety": "safety", "Deliveries": "deliveries"}.get(f, "")


def orte_plaetze(assets):
    """{root_location_id: {type_id: {place: qty}}} - WHERE inside a station
    an item sits (emm1890, user 30.12.2026: "waere schoen wenn Assets
    anzeigen wuerde wo, wo drin also auch wie der Container heisst und oder
    Welches Schiff auch Fleethangar usw").

    `place` = the chain from the inside out: ((parent item_id, parent
    type_id, bay), ...); () = loose in the hangar. The seven slots of one
    ship are ONE place ("fitted"). Same rows as `orte_mengen`: the places
    of an item always add up to its quantity there."""
    wurzeln = container_wurzeln(assets)
    zeile = {}
    for a in (assets or []):
        try:
            zeile[int(a["item_id"])] = (int(a["type_id"]),
                                        int(a.get("location_id") or 0),
                                        platz_art(a.get("location_flag")),
                                        int(a.get("quantity") or 1))
        except (KeyError, TypeError, ValueError):
            continue
    out = {}
    for iid, (tid, _l, _a, qty) in zeile.items():
        ort = wurzeln.get(iid)
        if not ort:
            continue
        kette, i = [], iid
        while zeile[i][1] in zeile:         # Kreise haben keine Wurzel
            eltern = zeile[i][1]
            kette.append((eltern, zeile[eltern][0], zeile[i][2]))
            i = eltern
        if not kette and zeile[i][2] in ("safety", "deliveries"):
            kette.append((0, 0, zeile[i][2]))
        je = out.setdefault(int(ort), {}).setdefault(tid, {})
        je[tuple(kette)] = je.get(tuple(kette), 0) + qty
    return out


def behaelter_ids(plaetze):
    """item_ids of every container/ship named in `orte_plaetze` (emm1890)."""
    return {p[0] for je in (plaetze or {}).values()
            for orte in je.values() for k in orte for p in k if p[0]}


def _worte(text):
    """Lower-case `text` with everything that is not a letter or digit
    turned into a blank, single-spaced: "Hammerhead II" -> "hammerhead ii",
    "'Augmented' Hammerhead" -> "augmented hammerhead"."""
    return " ".join("".join(c if c.isalnum() else " "
                            for c in str(text or "").lower()).split())


def suche_filter(je_ort, namen, text, wortanfang=False):
    """Filter {ort: {tid: qty}} down to items whose NAME matches `text`.

    Multi-word AND, case-insensitive (same contract as the emm855 table
    search): every word must appear somewhere in the item's name. An
    empty/blank `text` returns the input unchanged. Locations without a
    single match disappear - the card logic drops characters that end up
    with no locations, exactly what the user described ("dann sehe ich
    nur noch die charakter karten die Retributions besitzen").

    `wortanfang=True` (emm1252): every word must be the START of a word
    in the name. User 04.12.2026: "ich gebe Rhea ein und es werden
    Hammerhead II gefunden" - "rhea" sits in the middle of
    "hamme-rhea-d". With word starts "rhea" finds the Rhea, "ham" still
    finds the Hammerhead, "ii" every "... II".
    """
    if wortanfang:
        # JEDES SUCHWORT ALS GANZES STUECK (emm1254, Befund der Durchsicht):
        # "a-type" wird zu "a type" und muss SO hintereinander an einem
        # Wortanfang stehen - vorher zaehlten "a" und "type" einzeln, und
        # "Type-D Attenuation ..." passte. Ein Suchwort nur aus Satzzeichen
        # ("-") faellt weg.
        woerter = [w for w in (_worte(s) for s in str(text or "").split())
                   if w]
    else:
        woerter = [w for w in str(text or "").lower().split() if w]
    if not woerter:
        return je_ort
    out = {}
    for ort, mengen in (je_ort or {}).items():
        rest = {}
        for tid, qty in (mengen or {}).items():
            roh = str((namen or {}).get(int(tid)) or "")
            if wortanfang:
                nm = " " + _worte(roh)
                treffer = bool(nm.strip()) and all(
                    (" " + w) in nm for w in woerter)
            else:
                nm = roh.lower()
                treffer = bool(nm) and all(w in nm for w in woerter)
            if treffer:
                rest[tid] = qty
        if rest:
            out[ort] = rest
    return out


def suche_ueber_alle(je_char, namen, text):
    """Search across ALL characters at once (emm1252).
    `je_char` = {cid: {ort: {tid: qty}}} -> ({cid: filtered}, modus).

    modus "": no search text, everything unchanged.
    modus "wortanfang": at least one item of ANY character has a word
        starting with every search word - only those are shown.
    modus "teilwort": no word start anywhere - then, and only then, names
        that merely CONTAIN the text are shown (so "head" still finds the
        Hammerhead). The tab says so, otherwise "Rhea" showing drones
        looks like a broken search.
    The decision is made over all characters TOGETHER - per character it
    would show Rheas on one card and Hammerheads on the next.
    """
    # ohne Suchtext - oder nur Satzzeichen ("-"): nichts zu suchen
    if not _worte(text):
        return {c: o for c, o in (je_char or {}).items()}, ""
    genau = {c: suche_filter(o, namen, text, wortanfang=True)
             for c, o in (je_char or {}).items()}
    if any(genau.values()):
        return genau, "wortanfang"
    return ({c: suche_filter(o, namen, text)
             for c, o in (je_char or {}).items()}, "teilwort")
