"""Reprocessing im Bauplan (1.0.9, Weg B: Compressed Ore statt Minerale,
Weg A: Unrefined-Reaktionen).

Reine Rechenlogik, ohne Oberflaeche und ohne ESI - alles hier ist mit
Woerterbuechern pruefbar (Waechter aa366 / aa367). Die Ausbeute-Formel
selbst liegt in `industry` (reprocess_struktur_basis / reprocess_char_faktor
/ reprocess_ausbeute / reprocess_ergebnis) und ist gegen die Messungen vom
18.09.2026 geprueft.

Weg B (Erz):
  struktur_basis(s, sde)      - Struktur-Basis aus Typ, Rig, Sicherheit
  kandidaten(...)             - welche komprimierten Erze ueberhaupt in Frage
                                kommen (Preis bekannt, Ausgang bekannt)
  plane_erz_einkauf(...)      - ersetzt Mineral-Kaeufe durch Erz-Kaeufe,
                                wo das nach Preis guenstiger ist

Weg A (Unrefined-Reaktionen, Nutzer 19.09.2026 "erraten und einfuegen"):
  unrefined_kandidaten(...)   - je Zwischenmaterial X die Unrefined-Formel,
                                die nach Reprocessing X liefert (aus der SDE:
                                Formel mit Ausgang 1 Stueck, dessen
                                Reprocessing-Ausgang genau EIN Material ist,
                                das nicht zu den Inputs gehoert)
  unrefined_ausbeute(...)     - Stueck X je Run nach Ausbeute (abgerundet),
                                Ruecklaeufer je Run
  unrefined_wahl(...)         - Unrefined-Weg nur, wenn er je Stueck X
                                guenstiger ist als normale Reaktion UND Kauf
  rezepte_mit_unrefined(...)  - Rezept-Kopie, in der X ueber die Unrefined-
                                Formel gebaut wird (alles Weitere - Plan,
                                Baum, Runplaner, Zeiten - laeuft unveraendert
                                ueber dieselben Rezepte)
  unrefined_anwenden(...)     - Reprocessing-Schritte + Ruecklaeufer-
                                Gutschrift auf den fertigen Plan

AUSBEUTE WEG A (gemessen 19.09.2026, Vorschau Unrefined Titanium Chromide):
die Unrefined-Produkte laufen ueber den SCRAPMETAL-Pfad - Basis 50 % x
(1 + 0.02 x Scrapmetal Processing), sonst nichts: kein Reprocessing/
Efficiency (der Nutzer hat beide auf 5, sie fehlten in der Vorschau), kein
Erz-Skill, kein Rig, kein Struktur-Bonus. 53,0 % -> 36 -> 19, 164 -> 86
(abgerundet). Implantat: nicht gemessen, deshalb nicht gerechnet (Regel 3).
Die Struktur-Auswahl der Karte spielt fuer Weg A keine Rolle.

RUECKLAEUFER (Nutzer-Entscheid 19.09.2026): 16 der 17 Formeln geben beim
Reprocessing einen ihrer Inputs zurueck (z. B. 164 Vanadium je Unrefined
Vanadium Hafnite). Er kommt erst NACH der Reaktion, die Einkaufsliste
bleibt deshalb voll; Entscheidung und Baukosten schreiben ihn zum Hub-Preis
gut (eigener Posten, nicht still).

Regel 3 durchgehend: Portionen werden AUFgerundet, Ausgang je Portion
ABgerundet, Nebenprodukte zaehlen nur so weit, wie der Plan sie braucht
(der Rest ist Ueberschuss mit Wert 0). Fehlt ein Preis, kommt das Erz nicht
in Frage - lieber kein Tausch als ein geratener.
"""
import copy
import bisect
import math

from . import industry

# Typschluessel der Struktur-Liste -> Name in der SDE (fuer den Bonus).
REFINERY_NAMEN = {"athanor": "Athanor", "tatara": "Tatara"}
# Sicherheits-Schluessel aus dem Sicherheits-Multiplikator der Struktur-Liste
# (1.0 High, 1.9 Low, 2.1 Null/WH). Wurmloch zaehlt wie Null - fuer
# Reprocessing-Rigs NICHT gemessen, nur uebernommen.
def sicherheits_schluessel(security) -> str:
    try:
        v = float(security if security is not None else 1.0)
    except (TypeError, ValueError):
        v = 1.0
    if v < 1.5:
        return "hi"
    if v < 2.0:
        return "low"
    return "null"


def struktur_basis(s: dict, sde: dict):
    """(basis 0..1 | None, info). `s` ist ein Eintrag der Struktur-Liste
    ({"type","rigs","security",...}), `sde` das Ergebnis von
    industry.reprocess_struktur_sde(). None + Grund, wenn die SDE die Werte
    nicht hat (Refinery ohne Bonus-Eintrag) - kein Rueckfall auf geratene
    Zahlen. Engineering Complexes: Basis des Service-Moduls ohne Bonus (in
    der SDE steht fuer sie kein strRefiningYieldBonus) - NICHT gemessen."""
    s = s or {}
    sde = sde or {}
    typ = (s.get("type") or "").lower()
    info = {"typ": typ, "rig": None, "sec": None, "bonus": 0.0}
    if typ == "npc":
        return industry.REPRO_SERVICE_BASIS, dict(info, quelle="npc")
    bonus = 0.0
    if typ in REFINERY_NAMEN:
        bonus = (sde.get("bonus") or {}).get(REFINERY_NAMEN[typ])
        if bonus is None:
            return None, dict(info, grund="sde")
    info["bonus"] = float(bonus)
    rig_mult = None
    rigs = sde.get("rig") or {}
    for key in (s.get("rigs") or []):
        if not key or not str(key).startswith("sde:"):
            continue
        try:
            rid = int(str(key)[4:])
        except ValueError:
            continue
        r = rigs.get(rid)
        if not r:
            continue
        # Nur echte Rigs (mit Sicherheits-Faktoren); das Service-Modul traegt
        # dasselbe Attribut, sitzt aber nie in einem Rig-Slot.
        if rig_mult is None or r["mult"] > rig_mult:
            rig_mult = r["mult"]
            info["rig"] = r["name"]
            info["sec"] = sicherheits_schluessel(s.get("security"))
            sec_faktor = r.get(info["sec"], 1.0)
    if rig_mult is None:
        return industry.reprocess_struktur_basis(None, 1.0, bonus), info
    return industry.reprocess_struktur_basis(rig_mult, sec_faktor, bonus), info


def kandidaten(karte: dict, names: dict, cats: dict, price_fn, gratis=()) -> dict:
    """{erz_id: {"portion", "out"}} - komprimierte Erze (Kategorie 25, Name
    beginnt mit "Compressed " oder "Batch Compressed "), die einen bekannten
    Ausgang UND einen Preis haben. Prismaticite (Zufallsausgang) bleibt
    draussen. "Batch Compressed" (Nutzer-Screenshot 18.09.2026: Batch
    Compressed Plagioclase -> 175 Tritanium + 70 Mexallon, Portion und
    Ausgang stehen in der SDE) zaehlt wie jedes andere komprimierte Erz.
    `cats` wie industry.item_category_map(). `gratis` (Blacklist, Nutzer
    19.09.2026: "das Compressed Erz bekommt man z. B. von einem Kollegen"):
    diese Erze zaehlen auch OHNE Hub-Preis - sie werden nicht gekauft."""
    out = {}
    gratis = set(int(g) for g in (gratis or ()))
    for tid, e in (karte or {}).items():
        nm = (names or {}).get(tid) or ""
        if not (nm.startswith("Compressed ") or nm.startswith("Batch Compressed ")):
            continue
        if "Prismaticite" in nm:
            continue
        info = (cats or {}).get(tid)
        if not info or info[0] != 25:
            continue
        if not e.get("out") or int(e.get("portion") or 0) < 1:
            continue
        try:
            p = float(price_fn(tid) or 0.0)
        except (TypeError, ValueError):
            p = 0.0
        if p <= 0.0 and int(tid) not in gratis:
            continue
        out[tid] = {"portion": int(e["portion"]), "out": dict(e["out"])}
    return out


def plane_erz_einkauf(buy: dict, price_fn, kand: dict, ausbeute_von, gratis=(),
                      steuer=0.0, vorrat=None) -> dict:
    """Ersetzt Mineral-Kaeufe durch Erz-Kaeufe, wo es guenstiger ist.

    buy:          {type_id: Menge} aus production_plan()["buy"]
    price_fn:     type_id -> Preis je Stueck (0/None = unbekannt)
    kand:         Ergebnis von kandidaten()
    ausbeute_von: erz_id -> (ausbeute 0..1 | None, char_id | None)
    steuer:       Reprocessing-Steuer der Struktur 0..1 (emm392, Nutzer
                  04.10.2026: "werden reprocessing kosten mit einkalkuliert?"
                  -> "ja"). Das Spiel nimmt sie als Prozent vom WERT der
                  AUSGAENGE; hier mit den Plan-Preisen bewertet (price_fn -
                  CCPs Schaetzpreise liegen nicht vor). Sie verteuert jeden
                  Tauschschritt und schrumpft die Ersparnis; auch Gratis-Erz
                  (Blacklist) zahlt sie - reprocesst wird trotzdem.
    vorrat:       MARKTTIEFE (emm491, Nutzer 09.10.2026: "Bauplan schlaegt
                  mir vor Compressed Ore zu kaufen ... leider lassen die
                  vorhandenen market orders in Jita es nicht zu"):
                  {erz_id: Stueck auf den Sell-Orders am Hub} aus dem
                  Markt-Scan (sell_qty). Der Tausch plant je Erz NIE mehr
                  ein, als der Markt hergibt - abgerundet auf VOLLE
                  Portionen (Portionsregel: reprocesst wird nur in
                  Bloecken; eine angebrochene Portion waere gekauft und
                  nie getauscht). Was der Markt nicht deckt, bleibt als
                  Mineral auf der Einkaufsliste - der "andere Ausweg".
                  None = keine Tiefen-Daten -> wie bisher unbegrenzt
                  (eingefrorene Plaene, alte Aufrufer); ein Erz, das im
                  Dict fehlt, gilt ebenfalls als unbegrenzt (der Aufrufer
                  baut das Dict aus denselben Scan-Zeilen wie die Preise -
                  fehlt die Zeile, gibt es keinen Preis und das Erz ist
                  ohnehin kein Kandidat). Gratis-Erz (Blacklist) wird
                  nicht gekauft und kennt deshalb keinen Vorrat.

    Gierig, deterministisch: in jeder Runde das (Erz, Ziel-Material)-Paar mit
    der groessten Ersparnis; Nebenprodukte werden dem Plan gutgeschrieben,
    soweit er sie braucht, der Rest ist Ueberschuss (Wert 0). Endet, wenn
    kein Tausch mehr spart. Gibt {"buy", "schritte", "ersparnis",
    "ueberschuss"} zurueck; ohne Tausch ist "buy" eine Kopie des Eingangs.
    """
    buy = {int(k): int(v) for k, v in (buy or {}).items() if int(v or 0) > 0}
    need = dict(buy)
    schritte = []
    ueberschuss = {}
    ersparnis_gesamt = 0.0
    # GRATIS-ERZ (Blacklist = "bekomme ich, kaufe ich nicht"): kostet in
    # der Rechnung 0, gewinnt also ueberall, wo es etwas Gebrauchtes liefert,
    # und landet NICHT auf der Einkaufsliste (Schritt traegt "gratis").
    gratis = set(int(g) for g in (gratis or ()))
    if vorrat is not None:
        vorrat = {int(k): int(v or 0) for k, v in (vorrat or {}).items()}
    geplant = {}          # je Erz schon eingeplante Stueck (gegen vorrat)
    markt_knapp = set()   # Erze, die der Markt begrenzt oder verhindert hat

    def _max_portionen(erz, portion):
        """Volle Portionen, die der Markt fuer dieses Erz noch hergibt.
        None = unbegrenzt (keine Tiefen-Daten oder Gratis-Erz)."""
        if vorrat is None or erz in gratis:
            return None
        v = vorrat.get(erz)
        if v is None:
            return None
        return max(0, (v - geplant.get(erz, 0)) // portion)

    def _preis(tid):
        try:
            return float(price_fn(tid) or 0.0)
        except (TypeError, ValueError):
            return 0.0

    def _preis_erz(erz):
        return 0.0 if erz in gratis else _preis(erz)

    # Ausbeute je Erz einmal holen (Charakterwahl ist teuer genug).
    ausg = {}
    for erz, e in (kand or {}).items():
        a, cid = ausbeute_von(erz)
        if a is None or not (0.0 < a <= 1.0):
            continue
        je_portion = industry.reprocess_ergebnis(e["out"], e["portion"], e["portion"], a)
        if je_portion:
            # Wert ALLER Ausgaenge je Portion - darauf liegt die Steuer.
            ausg[erz] = (a, cid, je_portion,
                         sum(q * _preis(m) for m, q in je_portion.items()))

    # (emm1821) Je Erz nur die Ziele, die es ueberhaupt liefert und der Plan
    # braucht (`need` bekommt nie einen neuen Schluessel) - vorher fragte
    # jede Runde jedes Erz nach JEDEM Kaufposten. Reihenfolge wie vorher.
    ziele = {erz: [z for z in sorted(need) if x[2].get(z, 0) > 0
                   and _preis(z) > 0.0] for erz, x in ausg.items()}
    while True:
        best = None
        for erz in sorted(ausg):
            if not ziele[erz]:
                continue
            a, cid, je_portion, wert_portion = ausg[erz]
            portion = kand[erz]["portion"]
            p_erz = _preis_erz(erz)
            if p_erz <= 0.0 and erz not in gratis:
                continue
            maxp = _max_portionen(erz, portion)
            if maxp is not None and maxp < 1:
                # Der Markt gibt keine volle Portion mehr her - dieses Erz
                # faellt aus. In markt_knapp kommt es erst, wenn es den
                # Plan WIRKLICH begrenzt hat (begrenzter Schritt oder
                # bestes Erz eines liegen gebliebenen Ziels) - sonst
                # warnte die Karte vor Erzen, die ohnehin teurer waeren.
                continue
            for ziel in ziele[erz]:
                q_ziel = je_portion[ziel]
                if need[ziel] <= 0:
                    continue
                p_ziel = _preis(ziel)
                portionen = int(math.ceil(need[ziel] / float(q_ziel)))
                if maxp is not None and portionen > maxp:
                    portionen = maxp
                kosten = (portionen * portion * p_erz
                          + steuer * wert_portion * portionen)
                # Mit Markt-Deckel deckt der Schritt das Ziel evtl. nur
                # TEILWEISE - bewertet wird nur, was er wirklich ersetzt.
                # Ohne Deckel ist min(...) == need[ziel] (ceil deckt immer
                # alles): exakt die alte Rechnung, Zahl fuer Zahl.
                ersetzt = min(q_ziel * portionen, need[ziel]) * p_ziel
                for mat, q in je_portion.items():
                    if mat == ziel:
                        continue
                    gedeckt = min(q * portionen, need.get(mat, 0))
                    if gedeckt > 0:
                        ersetzt += gedeckt * _preis(mat)
                ersp = ersetzt - kosten
                if ersp <= 0.0:
                    continue
                kand_tuple = (ersp, -erz, -ziel)
                if best is None or kand_tuple > best[0]:
                    best = (kand_tuple, erz, ziel, portionen, kosten, ersetzt)
        if best is None:
            break
        _k, erz, ziel, portionen, kosten, ersetzt = best
        a, cid, je_portion, wert_portion = ausg[erz]
        portion = kand[erz]["portion"]
        # Markt-begrenzt? VOR dem Abbuchen von need gemessen (danach waere
        # der Bedarf schon kleiner und der Vergleich verfaelscht).
        _begrenzt = portionen < int(math.ceil(
            need[ziel] / float(je_portion[ziel])))
        deckt = {}
        ueb = {}
        for mat, q in je_portion.items():
            ganz = q * portionen
            gedeckt = min(ganz, need.get(mat, 0))
            if gedeckt > 0:
                deckt[mat] = gedeckt
                need[mat] -= gedeckt
                buy[mat] = buy.get(mat, 0) - gedeckt
                if buy[mat] <= 0:
                    buy.pop(mat, None)
            if ganz - gedeckt > 0:
                ueb[mat] = ganz - gedeckt
                ueberschuss[mat] = ueberschuss.get(mat, 0) + ganz - gedeckt
        if erz not in gratis:
            buy[erz] = buy.get(erz, 0) + portionen * portion
            geplant[erz] = geplant.get(erz, 0) + portionen * portion
        if _begrenzt:
            markt_knapp.add(erz)
        ersparnis_gesamt += ersetzt - kosten
        schritte.append({"erz": erz, "portionen": portionen, "portion": portion,
                         "menge": portionen * portion, "ausbeute": a, "char": cid,
                         "ausgang": {m: q * portionen for m, q in je_portion.items()},
                         "deckt": deckt, "ueberschuss": ueb,
                         "kosten": kosten, "ersetzt": ersetzt,
                         "steuer_kosten": steuer * wert_portion * portionen,
                         "gratis": erz in gratis,
                         "markt_begrenzt": _begrenzt})
    # WARUM NICHT? (Nutzer 18.09.2026: "ist es richtig, dass Mexallon und
    # Isogen trotzdem gekauft werden?") Je Material, das gekauft bleibt und
    # das irgendein Kandidat liefern koennte: das beste geprueft Erz und
    # sein Aufpreis in % - oder "kein Erz", wenn keines es liefert. Nur
    # Anzeige, keine Entscheidung.
    abgelehnt = {}
    for ziel in sorted(need):
        if need[ziel] <= 0:
            continue
        p_ziel = _preis(ziel)
        best_erz, best_pct = None, None
        for erz in sorted(ausg):
            a, cid, je_portion, wert_portion = ausg[erz]
            q_ziel = je_portion.get(ziel, 0)
            p_erz = _preis(erz)
            if q_ziel <= 0 or p_erz <= 0.0 or p_ziel <= 0.0:
                continue
            portionen = int(math.ceil(need[ziel] / float(q_ziel)))
            kosten = (portionen * kand[erz]["portion"] * _preis_erz(erz)
                      + steuer * wert_portion * portionen)
            ersetzt = need[ziel] * p_ziel
            for mat, q in je_portion.items():
                if mat != ziel:
                    gedeckt = min(q * portionen, need.get(mat, 0))
                    if gedeckt > 0:
                        ersetzt += gedeckt * _preis(mat)
            pct = (kosten - ersetzt) / ersetzt * 100.0 if ersetzt > 0 else None
            if pct is not None and (best_pct is None or pct < best_pct):
                best_erz, best_pct = erz, pct
        eintrag = {"erz": best_erz, "aufpreis_pct": best_pct}
        # MARKT LEER (emm491): das beste Erz waere vielleicht sogar
        # GUENSTIGER (pct < 0), aber der Markt gibt keine volle Portion
        # mehr her - dann ist DAS der Grund, nicht der Preis. Der Aufpreis
        # bleibt als Zahl stehen (ohne Deckel gerechnet), die Anzeige
        # nennt aber den Markt.
        if best_erz is not None:
            _mp = _max_portionen(best_erz, kand[best_erz]["portion"])
            if _mp is not None and _mp < 1:
                eintrag["markt_leer"] = True
                markt_knapp.add(best_erz)
        abgelehnt[ziel] = eintrag
    return {"buy": buy, "schritte": schritte, "ersparnis": ersparnis_gesamt,
            "ueberschuss": ueberschuss, "abgelehnt": abgelehnt,
            "markt_knapp": sorted(markt_knapp)}


class _Leiter:
    """Ein Sell-Orderbuch als Kostenkurve: `kosten(a, b)` = was die Stuecke a..b
    kosten, wenn a Stueck schon weg sind; `stufe(a)` = bis wohin der jetzige
    Preis (auf 0,2 %) reicht. Rein (emm1577)."""

    def __init__(self, orders):
        self.q, self.c, self.p = [0], [0.0], []
        for preis, menge in sorted((float(p), int(m)) for p, m in (orders or ())
                                   if int(m or 0) > 0 and float(p or 0) > 0):
            self.p.append(preis)
            self.q.append(self.q[-1] + menge)
            self.c.append(self.c[-1] + menge * preis)

    @property
    def menge(self):
        return self.q[-1]

    def _bis(self, n):
        i = bisect.bisect_left(self.q, n)
        if i <= 0:
            return 0.0
        if i >= len(self.q):
            return self.c[-1]
        return self.c[i - 1] + (n - self.q[i - 1]) * self.p[i - 1]

    def kosten(self, a, b):
        return self._bis(b) - self._bis(a)

    def preis(self, a):
        i = bisect.bisect_right(self.q, a) - 1
        return self.p[i] if i < len(self.p) else None

    def stufe(self, a):
        i = bisect.bisect_right(self.q, a) - 1
        if i >= len(self.p):
            return self.menge
        grenze = self.p[i] * 1.002
        while i + 1 < len(self.p) and self.p[i + 1] <= grenze:
            i += 1
        return self.q[i + 1]


def plane_erz_mit_tiefe(buy, price_fn, kand, ausbeute_von, gratis=(), steuer=0.0,
                        vorrat=None, buecher=None):
    """`plane_erz_einkauf` MIT DEN ORDERBUECHERN DER ERZE (emm1577).

    Nutzer 24.12.2026 (Corp-Frage "warum kaufen wir nicht 2ten Grades?" zu
    1,4 Mio Compressed Omber III-Grade): "wenn die markttiefe den Preis nicht
    mehr hergibt soll er ausweichen auf andere Varianten". GEMESSEN in Jita:
    III-Grade kostete im Schnitt ueber 1,4 Mio 0.828 je ISK Mineralwert,
    normales Compressed Omber 0.788 - rund 11,6 Mio ISK zu viel. Die Auswahl
    kannte je Erz nur EINEN Preis und die Gesamtmenge.

    `buecher` = {erz_id: [(Preis mit Fracht, Menge), ...]}. Gekauft wird
    PREISSTUFE FUER PREISSTUFE: ist die billige Menge einer Sorte leer,
    konkurriert ihre naechste Stufe wieder mit allen anderen Sorten. Drei
    Reihenfolgen werden durchgerechnet (beste Ersparnis je ISK, groesste
    Ersparnis, ganze Menge auf einmal), dazu die bisherige Auswahl - genommen
    wird, was ueber die ECHTE Tiefe am meisten spart. Schlechter als vorher
    kann es damit nicht werden. Ohne Buecher: exakt `plane_erz_einkauf`.

    ZWEI ZAHLEN, MIT ABSICHT: `ersparnis` und `kosten` je Schritt bleiben zum
    Flachpreis (die Tiefe legt `industry.plan_mit_markttiefe` danach auf den
    Plan - sonst zaehlte sie doppelt), `ersparnis_tief` ist die ehrliche Zahl
    fuer die Anzeige. GRENZE: ersetzte Minerale zaehlen zum Flachpreis. Rein."""
    basis = plane_erz_einkauf(buy, price_fn, kand, ausbeute_von, gratis=gratis,
                              steuer=steuer, vorrat=vorrat)
    gratis = set(int(g) for g in (gratis or ()))
    leiter = {}
    for erz, orders in (buecher or {}).items():
        if int(erz) in (kand or {}) and int(erz) not in gratis:
            _l = _Leiter(orders)
            if _l.menge > 0:
                leiter[int(erz)] = _l
    if not leiter:
        return basis
    bedarf = {int(k): int(v) for k, v in (buy or {}).items() if int(v or 0) > 0}

    def _preis(tid):
        try:
            return float(price_fn(tid) or 0.0)
        except (TypeError, ValueError):
            return 0.0
    wert = {m: _preis(m) for m in bedarf}
    ausg = {}
    for erz, e in (kand or {}).items():
        a, cid = ausbeute_von(erz)
        if a is None or not (0.0 < a <= 1.0):
            continue
        je = industry.reprocess_ergebnis(e["out"], e["portion"], e["portion"], a)
        if not je:
            continue
        ausg[erz] = (a, cid, je, sum(q * _preis(m) for m, q in je.items()))

    def _menge_da(erz):
        if erz in gratis:
            return None
        if erz in leiter:
            return leiter[erz].menge
        return (vorrat or {}).get(erz) if vorrat is not None else None

    def _kosten(erz, a, b):
        if erz in gratis:
            return 0.0
        if erz in leiter:
            return leiter[erz].kosten(a, b)
        return (b - a) * _preis(erz)

    # Wer schon zum BILLIGSTEN Preis nichts spart, spart ueber die Tiefe erst
    # recht nichts.
    lohnt = []
    for erz in sorted(ausg):
        _a, _c, je, w_alle = ausg[erz]
        portion = kand[erz]["portion"]
        nutzen = sum(q * wert.get(m, 0.0) for m, q in je.items())
        if _preis(erz) <= 0.0 and erz not in gratis and erz not in leiter:
            continue
        if nutzen > _kosten(erz, 0, portion) + steuer * w_alle:
            lohnt.append(erz)

    def _lauf(schluessel, ganz):
        need, weg = dict(bedarf), {}
        for _runde in range(5000):
            best = None
            for erz in lohnt:
                _a, _c, je, w_alle = ausg[erz]
                portion = kand[erz]["portion"]
                used = weg.get(erz, 0) * portion
                da = _menge_da(erz)
                maxp = None if da is None else (int(da) - used) // portion
                if maxp is not None and maxp < 1:
                    continue
                if erz in leiter and not ganz:
                    maxp = min(maxp, max(
                        1, (leiter[erz].stufe(used) - used) // portion))
                for ziel, qz in je.items():
                    if qz <= 0 or need.get(ziel, 0) <= 0:
                        continue
                    n = -(-need[ziel] // qz)
                    if maxp is not None:
                        n = min(n, maxp)
                    k = (_kosten(erz, used, used + n * portion)
                         + steuer * w_alle * n)
                    ers = sum(min(q * n, need.get(m, 0)) * wert.get(m, 0.0)
                              for m, q in je.items())
                    if ers - k <= 0.0:
                        continue
                    rang = ((ers - k) / k if (schluessel == "rate" and k > 0)
                            else ers - k, ers - k, -erz, -ziel)
                    if best is None or rang > best[0]:
                        best = (rang, erz, n)
            if best is None:
                break
            _r, erz, n = best
            weg[erz] = weg.get(erz, 0) + n
            for m, q in ausg[erz][2].items():
                if m in need:
                    need[m] = max(0, need[m] - q * n)
        return weg

    def _echt(weg):
        """Ersparnis ueber die echte Tiefe fuer {Erz: Portionen}."""
        aus, k = {}, 0.0
        for erz, n in weg.items():
            _a, _c, je, w_alle = ausg[erz]
            k += _kosten(erz, 0, n * kand[erz]["portion"]) + steuer * w_alle * n
            for m, q in je.items():
                aus[m] = aus.get(m, 0) + q * n
        return sum(min(q, bedarf.get(m, 0)) * wert.get(m, 0.0)
                   for m, q in aus.items()) - k

    alt = {}
    for st in basis["schritte"]:
        alt[st["erz"]] = alt.get(st["erz"], 0) + st["portionen"]
    # die bisherige Auswahl zaehlt nur, wenn die Buecher sie hergeben
    passt = all(_menge_da(e) is None
                or n * kand[e]["portion"] <= int(_menge_da(e))
                for e, n in alt.items())
    wahl, spart = (alt, _echt(alt)) if passt else ({}, 0.0)
    for schluessel, ganz in (("rate", False), ("summe", False), ("summe", True)):
        _w = _lauf(schluessel, ganz)
        _s = _echt(_w)
        if _s > spart + 0.005:
            wahl, spart = _w, _s
    # KLEINSTPOSTEN WEG: eine Sorte, die weniger als 1 % der Ersparnis
    # bringt, ist nur eine Zeile mehr zum Einkaufen.
    if wahl is not alt:
        for erz in sorted(wahl, key=lambda e: (_kosten(
                e, 0, wahl[e] * kand[e]["portion"]), e)):
            ohne = {e: n for e, n in wahl.items() if e != erz}
            if ohne and _echt(ohne) >= spart * 0.99:
                wahl = ohne
        spart = _echt(wahl)
    if wahl is alt and passt:
        return dict(basis, ersparnis_tief=spart)

    need, neu_buy = dict(bedarf), dict(bedarf)
    schritte, ueberschuss, flach = [], {}, 0.0
    # die ergiebigste Sorte zuerst - so liest sich auch die Liste
    for erz in sorted(wahl, key=lambda e: (-wahl[e] * kand[e]["portion"], e)):
        n = wahl[erz]
        if n <= 0:
            continue
        a, cid, je, w_alle = ausg[erz]
        portion = kand[erz]["portion"]
        deckt, ueb = {}, {}
        for m, q in je.items():
            g = min(q * n, need.get(m, 0))
            if g > 0:
                deckt[m] = g
                need[m] -= g
                neu_buy[m] = neu_buy.get(m, 0) - g
                if neu_buy[m] <= 0:
                    neu_buy.pop(m, None)
            if q * n - g > 0:
                ueb[m] = q * n - g
                ueberschuss[m] = ueberschuss.get(m, 0) + q * n - g
        if erz not in gratis:
            neu_buy[erz] = neu_buy.get(erz, 0) + n * portion
        kosten = ((0.0 if erz in gratis else n * portion * _preis(erz))
                  + steuer * w_alle * n)
        ersetzt = sum(g * wert.get(m, 0.0) for m, g in deckt.items())
        flach += ersetzt - kosten
        da = _menge_da(erz)
        schritte.append({
            "erz": erz, "portionen": n, "portion": portion,
            "menge": n * portion, "ausbeute": a, "char": cid,
            "ausgang": {m: q * n for m, q in je.items()}, "deckt": deckt,
            "ueberschuss": ueb, "kosten": kosten, "ersetzt": ersetzt,
            "steuer_kosten": steuer * w_alle * n, "gratis": erz in gratis,
            "markt_begrenzt": bool(da is not None
                                   and int(da) - n * portion < portion)})

    # "WARUM NICHT?" fuer das, was gekauft bleibt: zum Preis der Stufe, an der
    # das Erz jetzt steht.
    def _rest_preis(tid):
        if tid in leiter:
            return leiter[tid].preis(wahl.get(tid, 0) * kand[tid]["portion"])
        return price_fn(tid)
    offen = {m: q for m, q in need.items() if q > 0}
    rest = plane_erz_einkauf(offen, _rest_preis, kand, ausbeute_von,
                             gratis=gratis, steuer=steuer)
    return {"buy": neu_buy, "schritte": schritte, "ersparnis": flach,
            "ersparnis_tief": spart, "ueberschuss": ueberschuss,
            "abgelehnt": {m: v for m, v in rest["abgelehnt"].items()
                          if m in offen},
            "markt_knapp": sorted(s["erz"] for s in schritte
                                  if s["markt_begrenzt"])}


# Erz im Hangar wird nur eingeplant, wenn die gebrauchten Minerale mindestens
# die Haelfte seines Marktwerts ausmachen (emm1582): sonst verfeuerte der Plan
# teures Erz fuer ein bisschen Pyerite.
ERZ_BESTAND_MIN = 0.5


def erz_aus_bestand(buy, price_fn, kand, ausbeute_von, bestand, gratis=(),
                    steuer=0.0):
    """ERZ, DAS SCHON IM HANGAR LIEGT, ZUERST (emm1582) - rein.
    -> ({erz: Portionen}, Restbedarf {mineral: Stueck}).

    GEFUNDEN in der Goldfisch-Pruefung 24.12.2026 (Folge von emm1577): wer
    die 500'000 Stueck der billigen Sorte kaufte, nahm sie damit vom Markt -
    beim naechsten Rechnen war eine ANDERE Sorte die guenstigste, und die
    Liste verlangte sie, obwohl das gekaufte Erz im Hangar lag. Material im
    Lager wird ueberall sonst zuerst verbraucht; Erz jetzt auch.

    Genommen wird das Erz, bei dem die gebrauchten Minerale am meisten vom
    eigenen Marktwert wieder hereinholen, hoechstens bis der Bedarf gedeckt
    ist. BEZAHLT wird es in der Kostenrechnung wie bisher zum Marktpreis
    (wie jedes Material aus dem Lager) - nur die WAHL aendert sich."""
    need = {int(k): int(v) for k, v in (buy or {}).items() if int(v or 0) > 0}
    gratis = set(int(g) for g in (gratis or ()))

    def _p(tid):
        try:
            return float(price_fn(tid) or 0.0)
        except (TypeError, ValueError):
            return 0.0
    da, je = {}, {}
    for erz, e in (kand or {}).items():
        if int(erz) in gratis:
            continue
        try:
            n = int((bestand or {}).get(erz, 0) or 0) // int(e["portion"])
        except (TypeError, ValueError):
            continue
        if n < 1:
            continue
        a, _cid = ausbeute_von(erz)
        if a is None or not (0.0 < a <= 1.0):
            continue
        aus = industry.reprocess_ergebnis(e["out"], e["portion"], e["portion"], a)
        if aus:
            da[erz] = n
            je[erz] = (aus, e["portion"] * _p(erz) + steuer * sum(
                q * _p(m) for m, q in aus.items()))
    weg = {}
    while da:
        best = None
        for erz, frei in da.items():
            aus, kosten = je[erz]
            for ziel, qz in aus.items():
                if qz <= 0 or need.get(ziel, 0) <= 0:
                    continue
                n = min(frei, -(-need[ziel] // qz))
                wert = sum(min(q * n, need.get(m, 0)) * _p(m)
                           for m, q in aus.items())
                if wert <= 0 or wert < ERZ_BESTAND_MIN * kosten * n:
                    continue
                rang = (wert / (kosten * n) if kosten > 0 else float("inf"),
                        wert, -erz, -ziel)
                if best is None or rang > best[0]:
                    best = (rang, erz, n)
        if best is None:
            break
        _r, erz, n = best
        weg[erz] = weg.get(erz, 0) + n
        da[erz] -= n
        if da[erz] <= 0:
            da.pop(erz)
        for m, q in je[erz][0].items():
            if m in need:
                need[m] = max(0, need[m] - q * n)
    return weg, {m: q for m, q in need.items() if q > 0}


def plane_erz(buy, price_fn, kand, ausbeute_von, gratis=(), steuer=0.0,
              vorrat=None, buecher=None, bestand=None):
    """DIE ERZ-WAHL DES BAUPLANS (emm1582): erst das Erz im Hangar
    (`erz_aus_bestand`), fuer den Rest der Markt (`plane_erz_mit_tiefe`).
    Ohne eigenes Erz genau `plane_erz_mit_tiefe`. Gleiche Form der Antwort;
    ein Erz aus beiden Teilen steht als EIN Schritt da. Die gekaufte Menge
    (`buy`) enthaelt das eigene Erz mit - was davon da ist, zieht die
    Einkaufsliste wie bisher ab. Rein."""
    markt = dict(gratis=gratis, steuer=steuer, vorrat=vorrat, buecher=buecher)
    eigen, rest = erz_aus_bestand(buy, price_fn, kand, ausbeute_von, bestand,
                                  gratis=gratis, steuer=steuer)
    if not eigen:
        return plane_erz_mit_tiefe(buy, price_fn, kand, ausbeute_von, **markt)
    res = plane_erz_mit_tiefe(rest, price_fn, kand, ausbeute_von, **markt)

    def _p(tid):
        try:
            return float(price_fn(tid) or 0.0)
        except (TypeError, ValueError):
            return 0.0
    need = {int(k): int(v) for k, v in (buy or {}).items() if int(v or 0) > 0}
    schritte = {s["erz"]: dict(s) for s in res["schritte"]}
    if len(schritte) != len(res["schritte"]):     # ein Erz in zwei Schritten
        schritte = {}
        for s in res["schritte"]:
            _schritt_dazu(schritte, s)
    ueberschuss = dict(res["ueberschuss"])
    neu_buy, spar = dict(res["buy"]), 0.0
    for erz, n in sorted(eigen.items()):
        a, cid = ausbeute_von(erz)
        portion = kand[erz]["portion"]
        aus = industry.reprocess_ergebnis(kand[erz]["out"], portion, portion, a)
        deckt, ueb = {}, {}
        for m, q in aus.items():
            g = min(q * n, need.get(m, 0))
            if g > 0:
                deckt[m] = g
                need[m] -= g
            if q * n - g > 0:
                ueb[m] = q * n - g
                ueberschuss[m] = ueberschuss.get(m, 0) + q * n - g
        st = steuer * sum(q * _p(m) for m, q in aus.items()) * n
        kosten = n * portion * _p(erz) + st
        ersetzt = sum(g * _p(m) for m, g in deckt.items())
        spar += ersetzt - kosten
        neu_buy[erz] = neu_buy.get(erz, 0) + n * portion
        _schritt_dazu(schritte, {
            "erz": erz, "portionen": n, "portion": portion,
            "menge": n * portion, "ausbeute": a, "char": cid,
            "ausgang": {m: q * n for m, q in aus.items()}, "deckt": deckt,
            "ueberschuss": ueb, "kosten": kosten, "ersetzt": ersetzt,
            "steuer_kosten": st, "gratis": False, "markt_begrenzt": False})
    aus = dict(res, buy=neu_buy, ueberschuss=ueberschuss,
               schritte=sorted(schritte.values(),
                               key=lambda s: (-s["menge"], s["erz"])),
               ersparnis=res["ersparnis"] + spar)
    if "ersparnis_tief" in res:
        aus["ersparnis_tief"] = res["ersparnis_tief"] + spar
    return aus


def _schritt_dazu(schritte, s):
    """`s` in {erz: Schritt} einrechnen - Mengen und ISK werden addiert."""
    alt = schritte.get(s["erz"])
    if alt is None:
        schritte[s["erz"]] = dict(s)
        return
    for k in ("portionen", "menge", "kosten", "ersetzt", "steuer_kosten"):
        alt[k] = alt[k] + s[k]
    for k in ("ausgang", "deckt", "ueberschuss"):
        d = dict(alt[k])
        for m, q in s[k].items():
            d[m] = d.get(m, 0) + q
        alt[k] = d
    alt["markt_begrenzt"] = bool(alt["markt_begrenzt"] or s["markt_begrenzt"])


def erz_buch_ids(buy, price_fn, kand, ausbeute_von, steuer=0.0, gratis=()):
    """Erze, fuer die sich ein Orderbuch-Abruf lohnt (emm1577): zum besten
    Preis sparen sie gegenueber den gebrauchten Mineralen. Teurer wird ein
    Erz ueber die Tiefe nur - wer hier nichts spart, gewinnt nie. Rein."""
    def _p(tid):
        try:
            return float(price_fn(tid) or 0.0)
        except (TypeError, ValueError):
            return 0.0
    gratis = set(int(g) for g in (gratis or ()))
    aus = []
    for erz, e in (kand or {}).items():
        if int(erz) in gratis or _p(erz) <= 0.0:
            continue
        a, _cid = ausbeute_von(erz)
        if a is None or not (0.0 < a <= 1.0):
            continue
        je = industry.reprocess_ergebnis(e["out"], e["portion"], e["portion"], a)
        nutzen = sum(q * _p(m) for m, q in (je or {}).items()
                     if (buy or {}).get(m))
        if nutzen > (e["portion"] * _p(erz)
                     + steuer * sum(q * _p(m) for m, q in (je or {}).items())):
            aus.append(int(erz))
    return sorted(aus)


def ausbeute_funktion(basis, skills_by_char, implant_by_char, skill_ids, erz_skill,
                      fest=None):
    """Baut `ausbeute_von` fuer plane_erz_einkauf: je Erz den besten
    Charakter (industry.bester_reprocess_char) und daraus die Ausbeute.
    basis: Struktur-Basis 0..1; erz_skill: industry.reprocess_erz_skill().
    fest: Charakter-ID -> NUR dieser Charakter (ein Charakter reprocesst
    alles, s. ein_charakter)."""
    cache = {}
    je_skill = {}        # (emm1821) Erze mit demselben Skill: eine Antwort
    if fest is not None:
        skills_by_char = {str(k): v for k, v in (skills_by_char or {}).items()
                          if str(k) == str(fest)}

    def _f(erz):
        if erz in cache:
            return cache[erz]
        if basis is None:
            cache[erz] = (None, None)
            return cache[erz]
        _sk = (erz_skill or {}).get(erz)
        if _sk not in je_skill:
            je_skill[_sk] = industry.bester_reprocess_char(
                skills_by_char, implant_by_char, skill_ids, _sk)
        cid, faktor = je_skill[_sk]
        if faktor is None:
            cache[erz] = (None, None)
            return cache[erz]
        cache[erz] = (industry.reprocess_ausbeute(basis, faktor), cid)
        return cache[erz]
    return _f


def ein_charakter(schritte, price_fn, skills_by_char, implant_by_char, skill_ids,
                  erz_skill):
    """EIN Charakter fuer alle Erze (Nutzer 19.09.2026: "man reprocesst mit
    einem Charakter alles auf einmal, dazu muss man kein Multi-Charakter-
    Setup machen - der mit den besten Skills/Implantaten, der den hoechsten
    Reprocessing-Output bekommt"). Die Charaktere unterscheiden sich nur im
    Erz-Skill je Erz; gewaehlt wird der mit dem hoechsten Faktor ueber die
    Erze des Plans, gewichtet mit dem Einkaufswert je Erz (Menge x Preis,
    ohne Preis = Menge). Gleichstand: kleinere ID. None ohne Schritte oder
    ohne Skills."""
    gewicht = {}
    for st in (schritte or []):
        erz = st.get("erz")
        if erz is None:
            continue
        try:
            p = float(price_fn(int(erz)) or 0.0)
        except Exception:
            p = 0.0
        gewicht[int(erz)] = gewicht.get(int(erz), 0.0) + float(st.get("menge") or 0) * (p or 1.0)
    if not gewicht:
        return None
    best = (None, None)
    for cid in (skills_by_char or {}):
        try:
            cid_i = int(cid)
        except (TypeError, ValueError):
            continue
        summe = 0.0
        ok = False
        for erz, w in gewicht.items():
            _c, f = industry.bester_reprocess_char(
                {str(cid_i): (skills_by_char or {}).get(cid, {})}, implant_by_char,
                skill_ids, (erz_skill or {}).get(erz))
            if f is None:
                continue
            ok = True
            summe += w * f
        if not ok:
            continue
        if best[1] is None or summe > best[1] or (summe == best[1] and cid_i < best[0]):
            best = (cid_i, summe)
    return best[0]


def scrap_ausbeute_funktion(skills_by_char, skill_ids):
    """`ausbeute_von` fuer Weg A (Unrefined-Produkte): je Item der Charakter
    mit der hoechsten Scrapmetal-Processing-Stufe, Ausbeute 0.50 x Faktor.
    Das Item selbst spielt keine Rolle - eine Antwort fuer alle."""
    cid, faktor = industry.bester_scrap_char(skills_by_char, skill_ids)
    if faktor is None:
        antwort = (None, None)
    else:
        antwort = (industry.scrap_ausbeute(faktor), cid)

    def _f(_item):
        return antwort
    return _f


# ---- Fortschritt: Stufe 0 abgehakt oder nicht ---------------------------
# Der Runplaner fuehrt je Schritt einen Haken ("reprocesst"). Solange er
# fehlt, zaehlt das ERZ als Bedarf und die gedeckten Minerale nicht; danach
# muessen die Minerale im Bestand liegen und das Erz ist verbraucht.

def schritt_key(schritt) -> str:
    """Schluessel eines Reprocessing-Schritts in _bd_runplan_checked."""
    return f"repro|{int((schritt or {}).get('erz') or 0)}"


def schritte_rest_portionen(schritte, need, stock, erz_da=None) -> dict:
    """{schritt_key: (rest_portionen, portionen)} - wie viele VOLLE Portionen
    jedes Erz-Schritts der Mineral-Bestand noch NICHT deckt.

    NUTZER 27.10.2026 (T1 Battlecruisers, emm738): "Im Materials Tab stehen
    noch die alten Compressed Ores die ich natuerlich schon gekauft und zu
    Mineralien verarbeitet habe - jetzt will die Shopping-Liste die wieder
    kaufen". Die alte Regel (s. `schritte_durch_bestand`) war ganz oder gar
    nicht: fehlten von 541 Mio Tritanium noch 20 Mio, stand das Erz wieder
    mit der VOLLEN Menge auf der Liste (144 Mio statt der ~6 Mio, die den
    Rest decken). Hier wird je Schritt gerechnet, wie viele Portionen fuer
    das verbleibende Mineral-DEFIZIT (need minus stock) noch noetig sind -
    aufgerundet auf volle Portionen (reprocesst wird in Bloecken; lieber
    eine Portion zu viel als ein Mineral zu wenig, Regel 3).

    Schritte in Eingabe-Reihenfolge; liefern zwei Erze dasselbe Mineral,
    verbraucht der fruehere Schritt das Defizit zuerst (der spaetere braucht
    dann entsprechend weniger). Unrefined-Schritte (Weg A, `built`) und
    Gratis-Erz (Blacklist) fehlen im Ergebnis - fuer sie gilt wie bisher
    die volle Menge.

    ERZ, DAS SCHON DA LIEGT, DECKT ZUERST (emm1801, `erz_da` = {erz: Menge}
    im Hangar). GEMESSEN an seinen zwei Plaenen: das halbe Erz reprocesst,
    die andere Haelfte noch im Hangar - das fehlende Tritanium ging an den
    ERSTEN Schritt (Veldspar, laengst verarbeitet) statt an das Plagioclase
    daneben, und die Einkaufsliste verlangte 1'882'400 Veldspar noch einmal.
    Deshalb zwei Durchgaenge: erst nur die Portionen, die im Hangar liegen,
    dann der Rest wie bisher in Eingabe-Reihenfolge. Ohne `erz_da`
    unveraendert."""
    defizit = {}
    out = {}
    gueltig = []
    for st in (schritte or []):
        if st.get("built") or st.get("gratis") or not st.get("erz"):
            continue
        deckt = st.get("deckt") or {}
        if not deckt:
            continue
        try:
            port = max(1, int(st.get("portionen") or 1))
        except (TypeError, ValueError):
            port = 1
        gueltig.append((st, port, {int(m): int(q or 0) for m, q in
                                   deckt.items() if int(q or 0) > 0}))
        for m in gueltig[-1][2]:
            defizit.setdefault(m, max(0, int((need or {}).get(m, 0) or 0)
                                      - int((stock or {}).get(m, 0) or 0)))
    rest = [0] * len(gueltig)

    def _decken(i, deckel):
        """Schritt i bis hoechstens `deckel` Portionen auffuellen."""
        _st, port, deckt = gueltig[i]
        alt = neu = rest[i]
        for m, q in deckt.items():
            schon = q * alt // port
            fehlt_m = min(q - schon, defizit[m])
            if fehlt_m > 0:
                # Portionen, die dieses Mineral noch braucht (aufgerundet).
                neu = max(neu, -(-(schon + fehlt_m) * port // q))
        neu = max(alt, min(neu, port, deckel))
        if neu > alt:
            for m, q in deckt.items():
                defizit[m] = max(0, defizit[m]
                                 - (q * neu // port - q * alt // port))
        rest[i] = neu

    liegt = {int(k): int(v or 0) for k, v in (erz_da or {}).items()}
    for i, (st, _port, _d) in enumerate(gueltig):
        erz, block = int(st["erz"]), int(st.get("portion") or 0)
        if block > 0 and liegt.get(erz, 0) >= block:
            _decken(i, liegt[erz] // block)
            liegt[erz] -= rest[i] * block
    for i, (st, port, _d) in enumerate(gueltig):
        _decken(i, port)
        out[schritt_key(st)] = (rest[i], port)
    return out


def schritte_durch_bestand(schritte, need, stock, erz_da=None) -> set:
    """Schluessel der Erz-Schritte, deren Minerale der Bestand SCHON deckt.

    NUTZER 28.09.2026 (Basilisk): "compressed Ore wird als nicht covered
    markiert, dabei habe ich das compressed ore zu Mineralien verarbeitet".
    Bisher galt ein Erz-Schritt nur durch den Hand-Haken in Stufe 0 als
    erledigt; ohne Haken stand das Erz als fehlend da, obwohl ALLE seine
    Minerale laengst im Hangar lagen. Seit emm738 der Sonderfall
    rest_portionen == 0 der anteiligen Rechnung (`schritte_rest_portionen`,
    EINE Formel - Regel 9); dadurch zaehlt jetzt auch ein Schritt als
    erledigt, dessen Defizit ein FRUEHERER Schritt desselben Minerals schon
    mitdeckt. Unrefined-Schritte (Weg A, `built`) und Gratis-Erz fallen
    weiterhin nicht darunter (Regel 3)."""
    return {k for k, (rest, _p) in
            schritte_rest_portionen(schritte, need, stock, erz_da).items()
            if rest == 0}


def _teil_faktor(st, teil):
    """(rest, portionen) eines Schritts aus der anteiligen Karte (emm738) -
    None = keine Karte oder kein Eintrag, dann gilt die volle Menge."""
    if not teil:
        return None
    v = teil.get(schritt_key(st))
    if not v:
        return None
    try:
        rest, port = int(v[0]), max(1, int(v[1]))
    except (TypeError, ValueError, IndexError):
        return None
    if rest >= port or rest < 0:
        return None
    return rest, port


def erz_deckung(schritte, erz_bestand, teil=None, abgehakt=()) -> list:
    """Reicht das ERZ IM HANGAR fuer die noch offenen Reprocessing-Schritte?

    NUTZER 27.10.2026 (T1 Battlecruisers, emm739). Vorgeschichte: am
    25.10. wurde die Einkaufsliste gekauft, aber der Hub gab nicht alles
    her - Compressed Veldspar II-Grade 139'803'200 statt 144'261'600
    (-3.1 %), Zeolites -3.9 %, Hemorphite -3.0 %. Das Loch blieb
    UNSICHTBAR: der eingefrorene Plan zeigt max(Einfrier-Bestand, live),
    und solange das Erz noch nicht verarbeitet war, stand ueberall
    "gedeckt". Erst zwei Tage spaeter, als die gestarteten Jobs den
    Bestand real leergezogen hatten, fehlten ingame 16.7 Mio Tritanium -
    nachgerechnet exakt die 16.3 Mio, die das fehlende Veldspar geliefert
    haette. Dieselbe Rechnung, zwei Tage frueher, haette den Abend
    gerettet. "pruefungen sind immer gut ja".

    QUELLENUNABHAENGIG (Nutzer-Einwand: "ich habe noch Erze ueber
    Contracts bekommen"): geprueft wird, was WIRKLICH IM HANGAR LIEGT -
    nicht, was die Wallet an Kaeufen kennt. Erz aus Vertraegen, aus dem
    eigenen Abbau oder von einem Corp-Kameraden zaehlt damit genauso
    mit; die Charakter-Vertraege kann die App gar nicht lesen (der
    ESI-Scope fehlt), eine Kauf-Quittung waere also systematisch blind.

    `schritte`: plan["reprocess"]["schritte"], `erz_bestand`: {tid: Menge}
    des LIVE-Hangars (nicht der eingefrorene Stand - der versteckt genau
    diese Luecke), `teil`: {schritt_key: (rest, portionen)} aus
    `schritte_rest_portionen` (emm738) - nur die noch offenen Portionen
    brauchen Erz; `abgehakt`: erledigte Schritte.

    Rueckgabe je UNTERDECKTEM Erz, groesste Luecke zuerst:
      {"erz", "soll", "da", "luecke", "pct", "ausfall": {mineral: Menge}}
    `ausfall` ist linear hochgerechnet (fehlt/soll x gedeckte Menge) und
    deshalb eine SCHAETZUNG - sie sagt, was an Mineralen nicht ankommen
    wird. Gratis-Erz (Blacklist) und Unrefined-Schritte (Weg A) bleiben
    draussen: beides wird nicht gekauft. Ein Erz mit mehreren Schritten
    wird zusammengefasst (ein Hangar, eine Antwort)."""
    _ab = set(abgehakt or ())
    soll_je = {}
    da_je = {}
    deckt_je = {}
    for st in (schritte or []):
        if st.get("built") or st.get("gratis") or not st.get("erz"):
            continue
        if schritt_key(st) in _ab:
            continue
        erz = int(st.get("erz") or 0)
        _tf = _teil_faktor(st, teil)
        if _tf is not None:
            rest, port = _tf
            if rest <= 0:
                continue                 # Minerale liegen schon da
            menge = rest * int(st.get("portion") or 0)
            anteil = rest / float(port)
        else:
            v = (teil or {}).get(schritt_key(st))
            if v:
                try:
                    if int(v[0]) <= 0:
                        continue         # voll gedeckt (rest == 0)
                except (TypeError, ValueError, IndexError):
                    pass
            menge = int(st.get("menge") or 0)
            anteil = 1.0
        if menge <= 0:
            continue
        soll_je[erz] = soll_je.get(erz, 0) + menge
        da_je[erz] = int((erz_bestand or {}).get(erz, 0) or 0)
        _d = deckt_je.setdefault(erz, {})
        for m, q in (st.get("deckt") or {}).items():
            _d[int(m)] = _d.get(int(m), 0) + int(round(int(q or 0) * anteil))
    aus = []
    for erz, soll in soll_je.items():
        da = da_je.get(erz, 0)
        fehlt = soll - da
        if fehlt <= 0:
            continue
        ausfall = {m: int(round(q * fehlt / float(soll)))
                   for m, q in (deckt_je.get(erz) or {}).items()
                   if int(round(q * fehlt / float(soll))) > 0}
        aus.append({"erz": erz, "soll": soll, "da": da, "luecke": fehlt,
                    "pct": fehlt * 100.0 / float(soll), "ausfall": ausfall})
    aus.sort(key=lambda r: -r["luecke"])
    return aus


def rest_anpassen(need: dict, schritte, abgehakt, teil=None) -> dict:
    """Restbedarf {tid: Menge} um NICHT abgehakte Schritte anpassen: die
    gedeckten Minerale sinken (nie unter 0, 0 faellt raus), das Erz kommt
    mit seiner Blockmenge dazu. Abgehakte Schritte aendern nichts.

    `teil` (emm738): {schritt_key: (rest, portionen)} aus
    `schritte_rest_portionen` - fuer teilgedeckte Schritte kommt nur noch
    `rest` Portionen Erz dazu, und nur die davon gelieferten Minerale
    (abgerundet - die Gutschrift lieber zu klein, Regel 3) sinken; den
    Rest deckt der Bestand, gegen den der Aufrufer vergleicht."""
    out = {int(k): int(v) for k, v in (need or {}).items()}
    abgehakt = set(abgehakt or ())
    for st in (schritte or []):
        if schritt_key(st) in abgehakt or st.get("built"):
            continue           # Weg A: das Unrefined-Produkt wird gebaut, nie gekauft
        _tf = _teil_faktor(st, teil)
        for m, q in (st.get("deckt") or {}).items():
            m = int(m)
            q = int(q or 0)
            if _tf is not None:
                q = q * _tf[0] // _tf[1]
            rest = out.get(m, 0) - q
            if rest > 0:
                out[m] = rest
            else:
                out.pop(m, None)
        erz = int(st.get("erz") or 0)
        menge = int(st.get("menge") or 0)
        if _tf is not None:
            menge = _tf[0] * int(st.get("portion") or 0)
        if erz and menge > 0 and not st.get("gratis"):
            out[erz] = out.get(erz, 0) + menge
    return out


def anspruch_anpassen(anspruch: dict, schritte, abgehakt, teil=None) -> dict:
    """Material-ANSPRUCH {tid: Menge} eines eingefrorenen Plans um die
    ABGEHAKTEN Erz-Schritte anpassen - das Gegenstueck zu `rest_anpassen`.

    NUTZER 11.10.2026 ("die beiden Bauplaene wollen immernoch material
    kaufen. aber ich WEISS ich habe diese Materialien"). GEMESSEN an seiner
    settings.json, Multibuildplan Amarr 1:

      Anspruch Tritanium 33'386'579, verlangt werden 55'384'600.
      Differenz 21'998'021 = exakt das Tritanium seiner zwei abgehakten
      Erz-Schritte (62530: 1'621'872 + 62522: 20'376'149).
      Mexallon  2'989'691 +   646'809 =  3'636'500  (verlangt)
      Pyerite   3'732'402 + 15'116'748 = 18'849'150 (verlangt)

    URSACHE: der Schnappschuss-Anspruch (buy + stock_used) entsteht NACH
    `_reprocess_anwenden` - das Erz steht in `buy`, die daraus gedeckten
    Minerale sind herausgerechnet. Das ist der Zustand "noch nicht
    reprocesst". Ein ABGEHAKTER Schritt sagt genau das Gegenteil: das Erz
    ist verarbeitet, die Minerale liegen im Hangar. Dann beansprucht der
    Plan Minerale, die er selbst braucht, gar nicht - jeder andere Plan
    sieht sie als frei, nimmt sie weg, und der Plan meldet sie danach als
    fehlend. Die gefaehrliche Richtung (Regel 3): der Nutzer kauft nach,
    was er laengst hat. Es ist auch die Herkunft der "Karteileichen" aus
    emm523: 40'725'400 Stueck eines Erzes, das es so nicht mehr gibt.

    Deshalb wandert der Anspruch dorthin, wo das Material WIRKLICH liegt:
    gedeckte Minerale dazu, die Blockmenge des Erzes raus. NICHT abgehakte
    Schritte bleiben unberuehrt - dort liegt wirklich noch Erz.
    `built`-Schritte (Weg A, Unrefined) werden nie gekauft - wie in
    `rest_anpassen` uebersprungen."""
    out = {int(k): int(v or 0) for k, v in (anspruch or {}).items()}
    abgehakt = set(abgehakt or ())
    for st in (schritte or []):
        if st.get("built"):
            continue
        _hakt = schritt_key(st) in abgehakt
        _tf = None if _hakt else _teil_faktor(st, teil)
        if not _hakt and _tf is None:
            continue
        # TEILGEDECKT (emm738, Nutzer: "reservationslogik checken"): deckt
        # der Mineral-Bestand einen Teil des Schritts, KAUFT der Plan nur
        # noch `rest` Portionen Erz - die uebrigen Minerale nimmt er aus dem
        # Hangar. Genau die muss er BEANSPRUCHEN, sonst zaehlt jeder andere
        # Plan sie als frei und die gefaehrliche Richtung aus emm523 ist
        # zurueck (zwei Plaene rechnen mit denselben Mineralen). Umgebucht
        # wird der NICHT mehr vom Erz gelieferte Anteil (aufgerundet -
        # lieber zu viel beanspruchen, Regel 3); das Erz verliert die
        # weggefallenen Portionen. Abgehakte Schritte: wie bisher alles.
        for m, q in (st.get("deckt") or {}).items():
            m = int(m)
            q = int(q or 0)
            if _tf is not None:
                q = q - (q * _tf[0] // _tf[1])
            out[m] = out.get(m, 0) + q
        erz = int(st.get("erz") or 0)
        menge = int(st.get("menge") or 0)
        if _tf is not None:
            menge = (_tf[1] - _tf[0]) * int(st.get("portion") or 0)
        # Gratis-Erz (Blacklist) steht gar nicht erst im Anspruch.
        if erz and menge > 0 and not st.get("gratis"):
            rest = out.get(erz, 0) - menge
            if rest > 0:
                out[erz] = rest
            else:
                out.pop(erz, None)
    return out


def fehl_anpassen(fehl, schritte, abgehakt, live_stock=None, teil=None) -> list:
    """Fehlbedarfs-Liste [(tid, fehlt, bedarf, da, prod), ...] um NICHT
    abgehakte Schritte anpassen: gedeckte Minerale fehlen entsprechend
    weniger (Zeile faellt bei 0 weg), fehlendes Erz kommt als eigene Zeile
    dazu (Blockmenge minus Bestand). Reihenfolge wie die Eingabe:
    absteigend nach Fehlmenge.

    `teil` (emm738) wie bei `rest_anpassen`: teilgedeckte Schritte bringen
    nur noch `rest` Portionen Erz; die Mineral-Gutschrift ist hier
    AUFGERUNDET, denn die Fehl-Zeilen sind bereits bestandsbereinigt und
    `schritte_rest_portionen` hat den Rest gegen denselben Bestand
    gerechnet - abgerundet bliebe eine 1-Stueck-Geisterzeile stehen."""
    abgehakt = set(abgehakt or ())
    kredit = {}
    erz_bedarf = {}
    for st in (schritte or []):
        if schritt_key(st) in abgehakt or st.get("built"):
            continue           # Weg A: siehe rest_anpassen
        _tf = _teil_faktor(st, teil)
        for m, q in (st.get("deckt") or {}).items():
            q = int(q or 0)
            if _tf is not None:
                q = -(-q * _tf[0] // _tf[1])
            kredit[int(m)] = kredit.get(int(m), 0) + q
        erz = int(st.get("erz") or 0)
        menge = int(st.get("menge") or 0)
        if _tf is not None:
            menge = _tf[0] * int(st.get("portion") or 0)
        if erz and menge > 0 and not st.get("gratis"):
            erz_bedarf[erz] = erz_bedarf.get(erz, 0) + menge
    out = []
    for row in (fehl or []):
        tid = int(row[0])
        fehlt = int(row[1]) - kredit.get(tid, 0)
        if fehlt > 0:
            out.append((tid, fehlt) + tuple(row[2:]))
    for erz, menge in sorted(erz_bedarf.items()):
        da = int((live_stock or {}).get(erz, 0) or 0)
        if menge - da > 0:
            out.append((erz, menge - da, menge, da, 0))
    out.sort(key=lambda x: -x[1])
    return out


# ---- Weg A: Unrefined-Reaktionen -----------------------------------------
# Eine Unrefined-Formel (z. B. "Unrefined Hexite Reaction Formula") liefert
# 1 Stueck "Unrefined Hexite" je Run; erst das Reprocessing macht daraus das
# Zwischenmaterial (36 Hexite bei 100 %). 16 der 17 Formeln geben dabei
# einen ihrer Inputs zurueck (Ruecklaeufer). Alles aus der SDE - erkannt an
# der Form, nicht am Namen.

def unrefined_kandidaten(recipes, karte: dict) -> dict:
    """{X: {"u": U, "bp": bp_id, "mats": [(m, q)], "je_run": {X: n, A: r},
    "zurueck": {A: r}}} - je Zwischenmaterial X die Unrefined-Formel U.

    Erkennung (ohne Namen): U ist Reaktions-Produkt mit 1 Stueck je Run,
    hat einen Reprocessing-Ausgang (Portion 1), und darin ist GENAU EIN
    Material, das nicht zu den Inputs der Formel gehoert - das ist X. X
    muss selbst ein Reaktions-Produkt sein (die normale Formel existiert).
    Alle uebrigen Ausgaenge sind Inputs der Formel: Ruecklaeufer. Passt die
    Form nicht, faellt U weg - lieber kein Kandidat als ein falscher."""
    out = {}
    p2b = getattr(recipes, "product_to_bp", None) or {}
    mats_of = getattr(recipes, "bp_materials", None) or {}
    rp = getattr(recipes, "reaction_products", None) or set()
    for u, bp in p2b.items():
        try:
            bp_id, act, qty = bp
        except (TypeError, ValueError):
            continue
        if act != industry.REACTION or int(qty or 0) != 1:
            continue
        e = (karte or {}).get(u)
        if not e or int(e.get("portion") or 0) != 1 or not e.get("out"):
            continue
        mats = list(mats_of.get((bp_id, act)) or [])
        if not mats:
            continue
        inputs = {int(m) for m, _q in mats}
        fremd = [int(m) for m in e["out"] if int(m) not in inputs]
        if len(fremd) != 1:
            continue
        x = fremd[0]
        if x == u or x not in rp or int(e["out"].get(x) or 0) < 1:
            continue
        je_run = {int(m): int(q) for m, q in e["out"].items() if int(q or 0) > 0}
        zurueck = {m: q for m, q in je_run.items() if m != x}
        # Ein Zwischenmaterial mit zwei Unrefined-Formeln gibt es in der SDE
        # nicht; kaeme es vor, gewinnt die kleinere Formel-ID (reproduzierbar).
        if x in out and out[x]["bp"] <= bp_id:
            continue
        out[x] = {"u": int(u), "bp": int(bp_id), "mats": [(int(m), int(q)) for m, q in mats],
                  "je_run": je_run, "zurueck": zurueck}
    return out


def unrefined_ausbeute(kand: dict, ausbeute_von) -> dict:
    """Ergaenzt je X: "ausbeute", "char", "out_je_run" (Stueck X je Run,
    abgerundet), "zurueck_je_run" ({A: Stueck}, abgerundet). Kandidaten ohne
    Ausbeute oder mit 0 Stueck je Run fallen weg. `ausbeute_von(U)` wie bei
    plane_erz_einkauf (der beste Charakter, hier ohne Erz-Skill)."""
    out = {}
    for x, k in (kand or {}).items():
        a, cid = ausbeute_von(k["u"])
        if a is None or not (0.0 < a <= 1.0):
            continue
        erg = industry.reprocess_ergebnis(k["je_run"], 1, 1, a)
        n = int(erg.get(x, 0) or 0)
        if n < 1:
            continue
        out[x] = dict(k, ausbeute=float(a), char=cid, out_je_run=n,
                      zurueck_je_run={m: int(q) for m, q in erg.items() if m != x})
    return out


def unrefined_wahl(kand: dict, ids, price_fn, recipes, opts: dict,
                   kredit_pfn=None) -> dict:
    """Entscheidet je X in `ids`: Unrefined-Weg oder nicht.

    Je Stueck X: (Inputs der Unrefined-Formel zu eff-Preisen x ME + Job-
    Kosten - Ruecklaeufer zum Hub-Preis) / out_je_run, verglichen mit dem
    guenstigeren von normaler Reaktion (industry.build_cost) und Kauf.
    Nur STRIKT guenstiger gewinnt. Gibt {"wahl": {X: kand+per_unit+
    vergleich}, "abgelehnt": {X: {"aufpreis_pct": ..}}} zurueck; ohne Preis
    fuer einen Input kein Tausch."""
    wahl, abgelehnt = {}, {}
    adj = (opts or {}).get("adjusted_prices") or {}
    marg = dict(opts or {}); marg["force_build"] = False
    kredit_pfn = kredit_pfn or price_fn
    memo = {}

    def _kauf(tid):
        try:
            p = float(price_fn(tid) or 0.0)
        except (TypeError, ValueError):
            p = 0.0
        if p > 0.0:
            return p
        a = adj.get(tid)
        return float(a) if (a and a > 0) else None

    never = set((opts or {}).get("never_build") or ()) | set((opts or {}).get("excluded") or ())

    def _eff2(tid):
        """(Preis, Quelle). Was das Material den Plan wirklich kostet: das
        guenstigere von Eigenbau und Kauf - aber Eigenbau nur, wenn der Plan
        es auch bauen DARF (never_build / Blacklist). build_cost() prueft
        das nur fuer die Unter-Materialien, nicht fuer das Item selbst; ein
        Fuel Block ohne eigene Blaupause stuende sonst mit seinem Baupreis
        in der Rechnung, waehrend die Einkaufsliste ihn zum Hub-Preis kauft.
        Bei 5 Bloecken je Run und 19 Stueck Ausgang kippt das die Wahl."""
        b = None if int(tid) in never else industry.build_cost(tid, price_fn, recipes, marg, memo)
        p = _kauf(tid)
        if b is not None and (p is None or b <= p):
            return b, "bau"
        if p is not None:
            return p, "kauf"
        return None, "-"

    def _eff(tid):
        return _eff2(tid)[0]

    def _me(x):
        rmap = (opts or {}).get("me_map_reaction") or {}
        pct = rmap.get(x, (opts or {}).get("me_reaction", 0) or 0)
        return 1.0 - float(pct or 0) / 100.0

    def _normal_detail(x, me):
        """Die normale Formel von X (Rezept, Inputs mit Bau-/Kaufpreis, Job,
        eigene Rechnung je Stueck) - nur fuer die Diagnose-Datei."""
        bp = (getattr(recipes, "product_to_bp", None) or {}).get(x)
        if not bp:
            return None
        mats = (getattr(recipes, "bp_materials", None) or {}).get((bp[0], bp[1])) or []
        zeilen = []
        summe = 0.0
        ok = True
        for m, q in mats:
            try:
                b = industry.build_cost(m, price_fn, recipes, marg, memo)
            except Exception:
                b = None
            p = _kauf(m)
            em, quelle = _eff2(m)
            zeilen.append((int(m), int(q), em, quelle, b, p,
                           int(m) in getattr(recipes, "reaction_products", set())))
            if em is None:
                ok = False
            else:
                summe += q * me * em
        try:
            jn = industry._job_cost(list(mats), bp[1], int(bp[2] or 1), opts or {}, type_id=x)
        except Exception:
            jn = None
        if jn is None:
            jn = summe * ((opts or {}).get("job_pct", 0) / 100.0)
        return {"bp": int(bp[0]), "out": int(bp[2] or 1), "inputs": zeilen, "job": jn,
                "kosten_run": summe + jn if ok else None,
                "per_unit": (summe + jn) / float(bp[2] or 1) if ok else None}

    detail = {}
    for x in sorted(set(int(i) for i in (ids or ())) & set(kand or {})):
        k = kand[x]
        me = _me(x)
        kosten = 0.0
        ok = True
        inputs = []
        for m, q in k["mats"]:
            em, quelle = _eff2(m)
            inputs.append((int(m), int(q), em, quelle))
            if em is None:
                ok = False
                break
            kosten += q * me * em
        if not ok:
            detail[x] = {"inputs": inputs, "grund": "no price"}
            continue
        jc = industry._job_cost(list(k["mats"]), industry.REACTION, 1, opts or {},
                                type_id=x)
        jc = jc if jc is not None else kosten * ((opts or {}).get("job_pct", 0) / 100.0)
        kosten += jc
        kredit = 0.0
        ruecklaeufer = []
        for m, q in (k.get("zurueck_je_run") or {}).items():
            try:
                pk = float(kredit_pfn(m) or 0.0)
            except (TypeError, ValueError):
                pk = 0.0
            kredit += q * pk
            ruecklaeufer.append((int(m), int(q), pk))
        per_unit = (kosten - kredit) / float(k["out_je_run"])
        vergleich = _eff(x)
        # DIAGNOSE (jede Zahl, die in die Entscheidung ging - nichts nachgerechnet)
        detail[x] = {"inputs": inputs, "me": me, "job": jc, "kosten_run": kosten,
                     "kredit_run": kredit, "ruecklaeufer": ruecklaeufer,
                     "out_je_run": int(k["out_je_run"]), "per_unit": per_unit,
                     "normal": industry.build_cost(x, price_fn, recipes, marg, memo),
                     "kauf": _kauf(x), "vergleich": vergleich,
                     # Die NORMALE Formel, wie build_cost sie sieht - Nutzer-
                     # Befund 19.09.2026 (Ishtar): build_cost(Hexite) 7'837
                     # je Stueck, aus Cobalt + Vanadium waeren es ~1'800.
                     # Nachgerechnet je Input mit Bau- UND Kaufpreis.
                     "normal_detail": _normal_detail(x, me)}
        if vergleich is None:
            # weder baubar noch kaufbar - dann ist Unrefined der einzige Weg
            wahl[x] = dict(k, per_unit=per_unit, vergleich=None, kredit_je_run=kredit)
            continue
        if per_unit < vergleich:
            wahl[x] = dict(k, per_unit=per_unit, vergleich=vergleich, kredit_je_run=kredit)
        else:
            abgelehnt[x] = {"aufpreis_pct": (per_unit - vergleich) / vergleich * 100.0
                            if vergleich > 0 else None, "per_unit": per_unit,
                            "vergleich": vergleich}
    return {"wahl": wahl, "abgelehnt": abgelehnt, "detail": detail}


# de_scan4: aus - ENTWICKLER-DIAGNOSE (Textdatei zum Nachsehen, nie Oberflaeche)
# de_scan5: aus
def unrefined_diagnose_text(res: dict, names=None, titel="") -> str:
    """Lesbarer Bericht der Wahl (fuer unrefined_diagnose.txt): je X die
    Inputs mit Preis, Job, Gutschrift, Stueck je Run, ISK je Stueck gegen
    normale Reaktion und Kauf. Nur Anzeige der Entscheidungszahlen."""
    names = names or {}

    def nm(t):
        return str(names.get(int(t)) or f"#{t}")

    def isk(v):
        try:
            return f"{float(v):,.2f}".replace(",", "'")
        except (TypeError, ValueError):
            return "-"
    zeilen = [f"UNREFINED-DIAGNOSE {titel}".rstrip(), ""]
    wahl = res.get("wahl") or {}
    for x, d in sorted((res.get("detail") or {}).items(), key=lambda kv: nm(kv[0])):
        zeilen.append(f"{nm(x)}  ->  {'GEWAEHLT' if x in wahl else 'abgelehnt'}")
        if d.get("grund"):
            zeilen.append(f"    {d['grund']}: " + ", ".join(
                f"{nm(m)} {q}x {isk(e) if e is not None else 'KEIN PREIS'}"
                for m, q, e, _qu in d.get("inputs") or []))
            zeilen.append("")
            continue
        for m, q, e, qu in d.get("inputs") or []:
            zeilen.append(f"    Input   {q:>5} x {nm(m):<32} je {isk(e):>16} ({qu:<4}) = {isk(q * (e or 0) * d.get('me', 1.0)):>18}")
        zeilen.append(f"    Job-Kosten je Run                                              {isk(d.get('job')):>18}")
        zeilen.append(f"    = Kosten je Run (ME {d.get('me', 1.0):.4f})                                {isk(d.get('kosten_run')):>18}")
        for m, q, pk in d.get("ruecklaeufer") or []:
            zeilen.append(f"    Zurueck {q:>5} x {nm(m):<32} je {isk(pk):>16}  = {isk(q * pk):>18}")
        zeilen.append(f"    - Gutschrift je Run                                            {isk(d.get('kredit_run')):>18}")
        zeilen.append(f"    / {d.get('out_je_run')} Stueck je Run  ->  UNREFINED je Stueck                 {isk(d.get('per_unit')):>18}")
        zeilen.append(f"    normale Reaktion je Stueck (build_cost)                        {isk(d.get('normal')) if d.get('normal') is not None else '-':>18}")
        nd = d.get("normal_detail")
        if nd:
            zeilen.append(f"      normale Formel #{nd.get('bp')}, {nd.get('out')} Stueck je Run - nachgerechnet:")
            for m, q, e, qu, b, p, rp in nd.get("inputs") or []:
                zeilen.append(
                    f"      Input {q:>5} x {nm(m):<30} je {isk(e) if e is not None else '-':>14} ({qu:<4})"
                    f"  bau {isk(b) if b is not None else '-':>14}  kauf {isk(p) if p is not None else '-':>14}"
                    f"{'  [Reaktionsprodukt -> wird immer gebaut]' if rp else ''}")
            zeilen.append(f"      Job je Run {isk(nd.get('job')):>16}   = je Run {isk(nd.get('kosten_run')) if nd.get('kosten_run') is not None else '-':>16}"
                          f"   -> eigene Rechnung je Stueck {isk(nd.get('per_unit')) if nd.get('per_unit') is not None else '-':>14}")
        zeilen.append(f"    Kaufpreis je Stueck                                            {isk(d.get('kauf')) if d.get('kauf') is not None else '-':>18}")
        zeilen.append(f"    Vergleichswert (kleinerer der beiden)                          {isk(d.get('vergleich')) if d.get('vergleich') is not None else '-':>18}")
        zeilen.append("")
    return "\n".join(zeilen)
# de_scan5: an
# de_scan4: an


def rezepte_mit_unrefined(recipes, wahl: dict):
    """Flache Kopie der Rezepte, in der jedes X aus `wahl` ueber seine
    Unrefined-Formel gebaut wird: product_to_bp[X] = (U-Formel, REACTION,
    out_je_run). Materialien und Zeiten der Formel stehen schon unter der
    Formel-ID - nichts weiter zu aendern. Das Original bleibt unberuehrt
    (es ist der Prozess-Cache). Ohne Wahl: das Original selbst."""
    if not wahl:
        return recipes
    neu = copy.copy(recipes)
    neu.product_to_bp = dict(recipes.product_to_bp)
    for x, k in wahl.items():
        neu.product_to_bp[int(x)] = (int(k["bp"]), industry.REACTION, int(k["out_je_run"]))
    neu.unrefined = {int(x): dict(k) for x, k in wahl.items()}
    return neu


def unrefined_anwenden(plan: dict, wahl: dict, kredit_pfn) -> dict:
    """Reprocessing-Schritte (gebaut, nicht gekauft) und Ruecklaeufer-
    Gutschrift auf den fertigen Plan. Kopie; ohne gebautes X unveraendert.
    Schritt: {"art": "unrefined", "built": True, "erz": U, "menge": Runs,
    "deckt": {X: Stueck}, "ueberschuss": {A: Ruecklaeufer}, "kredit": ISK}.
    total_cost sinkt um die Gutschrift (mat_cost NICHT: die Einkaufsliste
    bleibt voll), plan["reprocess"]["ruecklaeufer_wert"] nennt sie."""
    if not plan or not wahl:
        return plan
    runs_von = plan.get("build_runs") or {}
    neu = dict(plan)
    rp = dict(neu.get("reprocess") or {})
    schritte = list(rp.get("schritte") or [])
    surplus = dict(neu.get("surplus") or {})
    gesamt = 0.0
    for x in sorted(wahl):
        k = wahl[x]
        runs = int(runs_von.get(int(x), 0) or 0)
        if runs < 1:
            continue
        gemacht = runs * int(k["out_je_run"])
        deckt = {int(x): max(0, gemacht - int(surplus.get(int(x), 0) or 0))}
        zurueck = {int(m): int(q) * runs for m, q in (k.get("zurueck_je_run") or {}).items()}
        kredit = 0.0
        for m, q in zurueck.items():
            try:
                kredit += q * float(kredit_pfn(m) or 0.0)
            except (TypeError, ValueError):
                pass
            surplus[m] = int(surplus.get(m, 0) or 0) + q
        gesamt += kredit
        schritte.append({"art": "unrefined", "built": True, "erz": int(k["u"]),
                         "produkt": int(x), "portionen": runs, "portion": 1,
                         "menge": runs, "ausbeute": float(k["ausbeute"]),
                         "char": k.get("char"),
                         "ausgang": dict([(int(x), gemacht)] + list(zurueck.items())),
                         "deckt": deckt, "ueberschuss": zurueck,
                         "kredit": kredit, "kosten": 0.0, "ersetzt": 0.0})
    if gesamt or any(s.get("art") == "unrefined" for s in schritte):
        rp["schritte"] = schritte
        rp["ruecklaeufer_wert"] = float(rp.get("ruecklaeufer_wert") or 0.0) + gesamt
        rp.setdefault("ersparnis", 0.0)
        rp.setdefault("ueberschuss", {})
        neu["reprocess"] = rp
        neu["surplus"] = surplus
        if isinstance(neu.get("total_cost"), (int, float)):
            neu["total_cost"] = float(neu["total_cost"]) - gesamt
        # Die Wahl wandert mit dem Plan (Einfrieren): daraus laesst sich die
        # Rezept-Kopie spaeter ohne neue Entscheidung wiederherstellen.
        neu["unrefined"] = {int(x): dict(wahl[x]) for x in wahl
                            if int(runs_von.get(int(x), 0) or 0) > 0}
    return neu
