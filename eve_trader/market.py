"""Buy/hold/margin- und FIFO-Berechnungen des Portfolios.

Preise kommen AUSSCHLIESSLICH aus dem ESI-Markt-Snapshot (store.get_snapshot)
- die frühere Fuzzwork-Aggregator-Abfrage (Drittanbieter, verstieß gegen die
Grundregel "nur ESI/SDE" und war die einzige zweite Preisquelle im Tool) wurde
entfernt."""
from dataclasses import dataclass


def fenster_nach_datum(history, tage):
    """Die Eintraege der letzten `tage` KALENDERTAGE einer ESI-Historie.

    DER UNTERSCHIED ZU `history[-tage:]` IST KEIN DETAIL (emm848,
    Nutzer-Fund mit Ingame-Beleg: "Items die nicht 1x verkauft wurden
    in den letzten Wochen, werden einfach als handelbar gelistet in
    MoMa, sowas ist echt gefaehrlich"): die ESI-Historie enthaelt NUR
    Tage, an denen gehandelt wurde. Bei einem toten Item sind die
    letzten 30 EINTRAEGE Monate oder Jahre alt - ein Positionsfenster
    rechnet dann aus der Steinzeit einen "Tagesumsatz" und das Tool
    nennt tot "handelbar". Beim Humboldt EC-900-I in Pure Blind stand
    so "Ø 6/Tag", waehrend die Ingame-Historie seit Monaten 0 zeigt.

    Eintraege ohne "date" (gestellte Historien in Tests, Altbestand)
    fallen auf das alte Positionsfenster zurueck - ohne Datum ist die
    Frage nicht beantwortbar, und ein leeres Fenster waere dort die
    falsche Art von streng.
    """
    if not tage:
        return list(history or [])
    hist = list(history or [])
    if not any(r.get("date") for r in hist):
        return hist[-int(tage):]
    import datetime as _dt
    cut = (_dt.datetime.now(_dt.timezone.utc).date()
           - _dt.timedelta(days=int(tage))).isoformat()
    return [r for r in hist if str(r.get("date") or "")[:10] >= cut]


def tage_seit_handel(history):
    """Kalendertage seit dem LETZTEN Tag mit Umsatz - oder None, wenn die
    Historie keinen Umsatztag mit Datum kennt (nie gehandelt, oder
    gestellte Historie ohne date-Feld: dann gibt es keine Aussage, und
    None heisst ehrlich "unbekannt", nicht "frisch").

    Das ist das FRISCHE-Signal zu fenster_nach_datum (emm849, Nutzer:
    "okey 30 Tage durchscnittvolume macht mehr sinn, ich wuerde das
    aber fuer alle Handelstabs sehen"): der 30-Tage-Schnitt sagt, WIE
    VIEL ein Markt traegt - diese Zahl sagt, ob er NOCH LEBT. Beides
    in einer Zahl zu vermatschen war der Humboldt-Fehler (emm848).
    """
    import datetime as _dt
    letzte = None
    for r in (history or []):
        if (r.get("volume") or 0) > 0 and r.get("date"):
            d = str(r["date"])[:10]
            if letzte is None or d > letzte:
                letzte = d
    if letzte is None:
        return None
    try:
        heute = _dt.datetime.now(_dt.timezone.utc).date()
        return max(0, (heute - _dt.date.fromisoformat(letzte)).days)
    except (ValueError, TypeError):
        return None


@dataclass
class Holding:
    type_id: int
    name: str
    quantity: int
    avg_buy: float
    oldest_date: str = ""
    jita_sell_min: float = 0.0
    jita_buy_max: float = 0.0
    net_unit: float = 0.0
    margin_pct: float = 0.0
    profit_total: float = 0.0
    flag: bool = False


def aggregate_holdings(transactions, paar=None, lose_orte=None) -> dict:
    """FIFO lot tracking PER CHARACTER (each character's sells consume only that
    character's own buy lots), then merged per type_id. So combining several
    characters can't mismatch one character's sells against another's buys – the
    combined view is exactly the sum of the individual characters.
    Returns {type_id: {"quantity", "avg_buy", "oldest"}} for qty > 0.

    `paar` (emm410, Nutzer: Handels-Paar auch fuer den Einstand): die
    Charaktere dieser Menge teilen sich EINEN Lot-Topf - verkauft der
    Verkaeufer-Charakter, werden die Kauf-Lots des Einkaeufers wirklich
    verbraucht, statt ewig liegenzubleiben und den Ø-Einkauf zu mischen.
    Dieselbe Regel wie in `realized_trades`. Leer/None = wie bisher.

    `lose_orte` (emm1426, dict als Ausgabe-Kanal): bekommt {type_id:
    {ort_id: [Stueck, Wert]}} - die NOCH LIEGENDEN Kauf-Lose nach dem ORT
    DES KAUFS (`location_id` der Transaktion). Dieselben Lose wie die
    Rueckgabe, nur nach Ort getrennt statt gemittelt; ohne Ort stehen sie
    unter None. Fuer `mw_helpers.einkauf_je_ort`."""
    from collections import defaultdict, deque
    paar = {int(c) for c in (paar or []) if str(c).lstrip("-").isdigit()}
    lots = defaultdict(deque)  # (character_id, type_id) -> deque[[qty, price, date]]
    # buys before sells on the same day so FIFO consumes correctly
    ordered = sorted(transactions, key=lambda x: (x["date"], 0 if x["is_buy"] else 1))
    for t in ordered:
        _cid = t.get("character_id")
        key = (("paar" if (_cid is not None and int(_cid) in paar) else _cid),
               t["type_id"])
        if t["is_buy"]:
            lots[key].append([t["quantity"], t["unit_price"], t["date"],
                              t.get("location_id")])
        else:
            qty = t["quantity"]
            dq = lots[key]
            while qty > 0 and dq:
                lot = dq[0]
                take = min(qty, lot[0])
                lot[0] -= take
                qty -= take
                if lot[0] == 0:
                    dq.popleft()
            # leftover sells (items owned before tracking began) are ignored
    holdings = {}
    _orte1426 = {}
    for (_char, tid), dq in lots.items():
        remaining = [l for l in dq if l[0] > 0]
        if not remaining:
            continue
        if lose_orte is not None:
            for _l in remaining:
                _e = _orte1426.setdefault(tid, {}).setdefault(_l[3], [0, 0.0])
                _e[0] += _l[0]
                _e[1] += _l[0] * _l[1]
        qty = sum(l[0] for l in remaining)
        val = sum(l[0] * l[1] for l in remaining)
        oldest = min(l[2] for l in remaining)[:10]
        if tid in holdings:                     # anderen Charakter mit gleichem Item mergen
            h = holdings[tid]
            newq = h["quantity"] + qty
            h["avg_buy"] = (h["avg_buy"] * h["quantity"] + val) / newq
            h["quantity"] = newq
            h["oldest"] = min(h["oldest"], oldest)
        else:
            holdings[tid] = {"quantity": qty, "avg_buy": val / qty, "oldest": oldest}
    if lose_orte is not None:
        lose_orte.clear()
        lose_orte.update(_orte1426)
    return holdings


ABGLEICH_TAGE = 30


def order_kauf_abgleich(orders, transactions, tage=ABGLEICH_TAGE,
                        issued_alt=None):
    """{order_id: {"preis", "ort", "kaeufer", "menge", "tag"}} - welche
    eigene SELL-ORDER stammt aus welchem KAUF eines ANDEREN eigenen
    Charakters (emm1325).

    NUTZER 09.12.2026 zu "Mengen-Abgleich statt Schnitt": "1 ja" und zur
    Liste der Handels-Charaktere: "zu viel Aufwand das muss automatisiert
    bisschen funktionieren". Sein Ablauf: Lezaar kauft am 22.11. in Jita 142
    Warp Disruptor II, Fredy stellt am 23.11. genau 142 ein. ESI meldet die
    Uebergabe nicht - aber MENGE und ZEITNAEHE verraten sie.

    Ein KAUF-PAKET sind alle Kaeufe EINES Charakters von EINEM Item an EINEM
    Tag (UTC). Eine Order (`orders`: order_id, character_id, type_id,
    volume_total, issued, is_buy_order) passt zu einem Paket, wenn es von
    einem ANDEREN Charakter stammt, hoechstens `tage` Tage vor `issued`
    liegt und GENAU `volume_total` Stueck traegt. Gewertet wird nur der
    EINDEUTIGE Fall: genau EIN passendes Paket fuer die Order, und kein
    Paket fuer zwei Orders. Alles andere bleibt beim Schnitt (Regel 1:
    lieber keine Zuordnung als eine geratene).
    "preis" = mit der Menge gewichteter Stueckpreis des Pakets, "ort" = der
    Kaufort mit den meisten Stueck, "kaeufer" = der Charakter. Rein.

    DER EIGENE KAUF GEHT VOR (emm1328, Nutzer 09.12.2026 auf den Befund an
    vier Orders von Leziris Lezflow: "was denkst du"): hat der VERKAEUFER
    in denselben `tage` Tagen vor der Order selbst mindestens so viel
    gekauft, wie in der Order steht, erklaert sein eigener Kauf die Order -
    keine Zuordnung. Das ist seine Regel vom 05.12. ("eigene Kaeufe
    zuerst"); der Abgleich fuellt nur die Luecke, wo der Verkaeufer die Ware
    NICHT selbst gekauft hat. Gemessen: Sacrilege, am 14.11. in 4-HWWF fuer
    197,8 Mio gekauft und am selben Tag dort eingestellt, rechnete mit
    Fredys Kauf von 174,5 Mio, nur weil dessen Menge (1) auch passte. Ein
    paar eigene Stueck (Fredy: 2 von 50) heben die Zuordnung nicht auf."""
    from collections import defaultdict
    pakete = defaultdict(lambda: {"menge": 0, "wert": 0.0, "orte": {},
                                  "zuletzt": 0.0})
    kaeufe = defaultdict(list)          # (type_id, Charakter) -> [(Zeit, Stueck)]
    for t in transactions or ():
        if not t.get("is_buy") or t.get("character_id") is None:
            continue
        _e = _iso_epoche(t.get("date"))
        if _e is None:
            continue
        try:
            _q = int(t.get("quantity") or 0)
            _p = float(t.get("unit_price") or 0.0)
        except (TypeError, ValueError):
            continue
        if _q <= 0 or _p <= 0:
            continue
        _k = (int(t["type_id"]), int(t["character_id"]), str(t["date"])[:10])
        kaeufe[(_k[0], _k[1])].append((float(_e), _q))
        b = pakete[_k]
        b["menge"] += _q
        b["wert"] += _q * _p
        _o = int(t.get("location_id") or 0)
        b["orte"][_o] = b["orte"].get(_o, 0) + _q
        b["zuletzt"] = max(b["zuletzt"], float(_e))
    je_tid = defaultdict(list)
    for _k, b in pakete.items():
        je_tid[_k[0]].append((_k, b))
    vorlaeufig, je_paket = {}, defaultdict(list)
    kandidaten1336 = {}             # {order_id: {Paket-Schluessel: Paket}}
    blockiert1345 = set()           # Pakete, die niemand bekommen darf
    for o in orders or ():
        if o.get("is_buy_order") or o.get("order_id") is None:
            continue
        # (emm1345, Befund der unabhaengigen Gegenpruefung) EINE
        # GESCHLOSSENE ORDER, DIE NICHTS VERKAUFT HAT, IST KEIN
        # MITBEWERBER. emm1336 nahm ALLE geschlossenen Sell-Orders mit -
        # auch stornierte und abgelaufene, deren Ware zurueck im Hangar
        # liegt und neu eingestellt wird. GEMESSEN an seinen Daten: 68
        # solche Orders. Folge (ausgefuehrt belegt): die neue Order verlor
        # ihre Zuordnung oder bekam das FALSCHE Paket (150 statt 100).
        #   * storniert/abgelaufen UND nichts verkauft -> zaehlt nicht
        #   * ganz oder teilweise verkauft -> Mitbewerber wie bisher
        #   * anderer Zustand ("weg": verschwunden, letzter Stand
        #     unverkauft) -> Ausgang unbekannt: ihre moeglichen Pakete
        #     bekommt NIEMAND (lieber nichts als eine falsche Zahl).
        _st1345 = o.get("state")
        _blockt1345 = False
        if _st1345 not in (None, "", "open"):
            try:
                _nix1345 = (int(o.get("volume_remain"))
                            >= int(o.get("volume_total") or 0))
            except (TypeError, ValueError):
                _nix1345 = False
            if _nix1345:
                if _st1345 in ("cancelled", "expired"):
                    continue
                _blockt1345 = True
        _t = _iso_epoche(o.get("issued"))
        # (emm1334, Befund der Durchsicht) `issued` IST KEIN ERSTELLDATUM:
        # EVE setzt es bei jeder Preisaenderung neu. `issued_alt` =
        # {order_id: ein frueher gesehenes `issued` derselben Order}; das
        # AELTERE gilt - es liegt naeher am Einstellen. Sonst kippte nach
        # dem Nachbessern nicht nur eine Zuordnung weg, es entstanden auch
        # FALSCHE (der eigene Kauf fiel aus den 30 Tagen, emm1328).
        _ta1334 = _iso_epoche((issued_alt or {}).get(o.get("order_id")))
        if _t is not None and _ta1334 is not None and _ta1334 < _t:
            _t = _ta1334
        try:
            _v = int(o.get("volume_total") or 0)
            _c = int(o.get("character_id"))
            _tid = int(o.get("type_id"))
        except (TypeError, ValueError):
            continue
        if _t is None or _v <= 0:
            continue
        _ab = float(_t) - float(tage) * 86400.0
        _selbst = sum(_q for _e, _q in kaeufe.get((_tid, _c), ())
                      if _ab <= _e <= float(_t))
        if _selbst >= _v:
            # der eigene Kauf erklaert die Order. (emm1334) Sein eigenes
            # Paket genau dieser Groesse ist damit VERGEBEN - sonst bekam
            # die gleich grosse Order eines anderen Charakters es noch
            # einmal (Lezaar kauft 142 und stellt sie selbst ein).
            for _k1334, _b1334 in je_tid.get(_tid, ()):
                if (_k1334[1] == _c and _b1334["menge"] == _v
                        and _ab <= _b1334["zuletzt"] <= float(_t)):
                    je_paket[_k1334].append(o["order_id"])
            continue
        _kand = [(_k, b) for _k, b in je_tid.get(_tid, ())
                 if _k[1] != _c and b["menge"] == _v
                 and float(_t) - float(tage) * 86400.0 <= b["zuletzt"] <= float(_t)]
        if _kand and _blockt1345:
            blockiert1345.update(_k for _k, _b in _kand)
        elif _kand:
            kandidaten1336[o["order_id"]] = dict(_kand)
    # (emm1336, Befund der Nachkontrolle) AUSSCHLUSS VERGEBENER PAKETE.
    # Vorher: genau EIN passendes Paket oder gar nichts. Wer regelmaessig
    # dieselbe Menge nachkauft (142 am 22.11., 142 am 29.11.), hatte fuer
    # die zweite Order zwei passende Pakete und bekam nie eine Zuordnung.
    # Jetzt: eine Order mit genau einem FREIEN Paket bekommt es, und das
    # Paket faellt bei den anderen heraus - so lange, bis sich nichts mehr
    # aendert. Wollen ZWEI Orders dasselbe letzte Paket, bekommt es keine
    # (wie bisher), und es bleibt fuer Dritte ein offener Kandidat.
    # `je_paket` traegt die Pakete, die ihr Kaeufer selbst eingestellt hat
    # (emm1334) - sie sind von Anfang an vergeben.
    _vergeben1336 = set(je_paket)
    # (emm1345) wer ein Paket mit einer Order unbekannten Ausgangs teilt,
    # bekommt keine Zuordnung - das Paket kann vergeben sein oder nicht.
    _raus1336 = {_oid for _oid, _kd in kandidaten1336.items()
                 if any(_k in blockiert1345 for _k in _kd)}
    while True:
        _einzel1336 = defaultdict(list)
        for _oid, _kd in kandidaten1336.items():
            if _oid in vorlaeufig or _oid in _raus1336:
                continue
            _frei1336 = [_k for _k in _kd if _k not in _vergeben1336]
            if len(_frei1336) == 1:
                _einzel1336[_frei1336[0]].append(_oid)
        _neu1336 = False
        for _k, _oids in _einzel1336.items():
            if len(_oids) == 1:
                vorlaeufig[_oids[0]] = (_k, kandidaten1336[_oids[0]][_k])
                _vergeben1336.add(_k)
                _neu1336 = True
            else:
                _raus1336.update(_oids)     # ein Paket, mehrere Orders
        if not _neu1336:
            break
    aus = {}
    for _oid, (_k, b) in vorlaeufig.items():
        aus[_oid] = {"preis": b["wert"] / b["menge"],
                     "ort": max(b["orte"].items(),
                                key=lambda kv: (kv[1], -kv[0]))[0],
                     "kaeufer": _k[1], "menge": b["menge"], "tag": _k[2]}
    return aus


def order_bezugsdaten(orders, *quellen) -> dict:
    """{order_id: das AELTESTE bekannte `issued` als ISO-Text} (emm1336).

    EVE setzt `issued` bei jeder Preisaenderung neu - als "wann wurde die
    Order eingestellt" taugt nur das frueheste Datum, das Eve MoMa je fuer
    diese order_id gesehen hat. `orders` tragen das heutige `issued`,
    `quellen` sind beliebig viele {order_id: ISO-Text} (das gemerkte erste
    Datum, die Intervall-Uhr des Order update). Das aelteste gewinnt.

    WARUM NUR DAS DATUM GEMERKT WIRD (Befund der Nachkontrolle,
    10.12.2026): emm1331/1334 merkten die ENTSCHEIDUNG je Order ("dieser
    Kauf" bzw. "keiner"). Eine Entscheidung auf unvollstaendigen Daten -
    der Abruf eines Charakters scheitert, alte Kaeufe kommen erst spaeter,
    ein Charakter wird vom Handel ausgenommen und wieder dazugenommen -
    blieb damit fuer immer, ohne Weg zurueck. Das Datum ist dagegen eine
    Tatsache, die nur genauer werden kann; der Abgleich selbst rechnet
    jedes Mal neu und heilt sich, sobald die Daten vollstaendig sind. Rein."""
    aus = {}

    def _nimm(oid, iso):
        _e = _iso_epoche(iso)
        if oid is None or _e is None:
            return
        if oid not in aus or _e < aus[oid][0]:
            aus[oid] = (_e, str(iso))
    for o in orders or ():
        _nimm(o.get("order_id"), o.get("issued"))
    for q in quellen:
        for _oid, _iso in (q or {}).items():
            if _oid in aus:                 # nur Orders, um die es geht
                _nimm(_oid, _iso)
    return {_oid: _v[1] for _oid, _v in aus.items()}


def kaufgebuehr_je_order(abgleich, sell_orders, kauf_orders, buchungen) -> dict:
    """{order_id: ISK je Stueck} - die Broker Fee, die der KAEUFER auf seine
    Kauf-Order gezahlt hat, fuer jede Sell-Order, die `order_kauf_abgleich`
    einem Kauf zugeordnet hat (emm1326, Nutzer 09.12.2026: "mit
    einkaufsgebuehren/skills von Lezaar"; Punkt 5: "ja").

    GEZAHLT, nicht geschaetzt: gesucht werden die Kauf-Orders des Kaeufers
    fuer dieses Item, die am TAG des Kauf-Pakets eingestellt wurden
    (`kauf_orders`: character_id, type_id, issued), und dazu die
    Wallet-Buchung `brokers_fee` in DERSELBEN Sekunde (genau eine Order und
    eine Buchung dieses Charakters - wie `broker_fee_je_struktur`).
    Kaufte er direkt aus fremden Sell-Orders (keine Kauf-Order, keine
    Buchung), ist sie 0. Rein.

    (emm1334, Befund der Durchsicht) JE STUECK = Gebuehr der Kauf-Order /
    `volume_total` DIESER ORDER - die Gebuehr wird auf die ganze Order
    gezahlt, nicht auf das, was am Tag gefuellt wurde. Vorher wurde durch
    die Stueck des Pakets geteilt: Order ueber 500, am Tag 142 gefuellt,
    Gebuehr 7,5 Mio -> 52'817 statt 15'000 je Stueck, und jede weitere,
    ungefuellte Kauf-Order des Tages kam obendrauf. Mehrere Kauf-Orders
    am selben Tag: die HOECHSTE Gebuehr je Stueck (welche gefuellt wurde,
    ist nicht bekannt - die Kosten werden nicht zu niedrig angesetzt).
    Ohne `volume_total` gibt es keine Zahl. (emm1336) Mit `volume_remain`
    zaehlen nur die GEFUELLTEN Stueck der Kauf-Order."""
    from collections import defaultdict
    _tid_von = {}
    for o in sell_orders or ():
        if o.get("order_id") is not None:
            try:
                _tid_von[o["order_id"]] = int(o.get("type_id"))
            except (TypeError, ValueError):
                continue
    je_sek_o, je_sek_b = defaultdict(list), defaultdict(list)
    for o in kauf_orders or ():
        _s = _iso_epoche(o.get("issued"))
        if _s is None or o.get("character_id") is None:
            continue
        je_sek_o[(int(o["character_id"]), int(_s))].append(o)
    for b in buchungen or ():
        _s = _iso_epoche(b.get("date"))
        if _s is None or b.get("character_id") is None:
            continue
        try:
            je_sek_b[(int(b["character_id"]), int(_s))].append(
                abs(float(b.get("amount") or 0.0)))
        except (TypeError, ValueError):
            continue
    gezahlt = defaultdict(float)        # (kaeufer, tid, tag) -> ISK
    for _k, _ol in je_sek_o.items():
        _bl = je_sek_b.get(_k) or ()
        if len(_ol) != 1 or len(_bl) != 1:
            continue
        o = _ol[0]
        try:
            _vt1334 = int(o.get("volume_total") or 0)
            if _vt1334 <= 0:
                continue
            # (emm1336, Befund der Nachkontrolle) JE GEFUELLTEM STUECK: ist
            # bekannt, wie viel der Kauf-Order noch offen ist, zaehlen nur
            # die gekauften Stueck (Order 500, 142 gefuellt, Rest
            # storniert -> 7,5 Mio / 142). Eine Kauf-Order, auf die noch
            # nichts kam, hat zu diesem Paket nichts geliefert.
            try:
                _vr1336 = int(o.get("volume_remain"))
            except (TypeError, ValueError):
                _vr1336 = None
            # (emm1345, Befund der Gegenpruefung) NUR EINE ENDGUELTIG
            # TEILGEFUELLTE ORDER RECHNET DURCH DIE GEFUELLTEN STUECK.
            # emm1336 teilte immer durch das Gefuellte - bei einer noch
            # OFFENEN Kauf-Order (500, erst 142 da) stand damit 52'817 je
            # Stueck, bei 1 von 500 die ganze Gebuehr auf einem Stueck, und
            # die Zahl wanderte mit jedem weiteren Kauf. Offen = die Order
            # kann sich noch fuellen -> durch die ganze Order.
            if _vr1336 is not None:
                _st1345 = o.get("state")
                _zu1345 = _st1345 not in (None, "", "open")
                if _vr1336 >= _vt1334:
                    # nichts gekauft: offen (noch nichts) oder ungefuellt
                    # storniert/abgelaufen. Nur "verschwunden" bleibt
                    # unbekannt und rechnet mit der ganzen Order.
                    if not _zu1345 or _st1345 in ("cancelled", "expired"):
                        continue
                elif _vr1336 > 0 and _zu1345:
                    _vt1334 = _vt1334 - _vr1336
            _schl1334 = (_k[0], int(o.get("type_id")),
                         str(o.get("issued"))[:10])
            gezahlt[_schl1334] = max(gezahlt[_schl1334], _bl[0] / _vt1334)
        except (TypeError, ValueError):
            continue
    aus = {}
    for _oid, m in (abgleich or {}).items():
        _tid = _tid_von.get(_oid)
        try:
            _menge = int(m.get("menge") or 0)
            _g = gezahlt.get((int(m.get("kaeufer")), _tid, str(m.get("tag"))))
        except (TypeError, ValueError):
            continue
        if _tid is not None and _menge > 0 and _g:
            aus[_oid] = _g                  # schon je Stueck (emm1334)
    return aus


# BROKER FEE EINER SPIELERSTRUKTUR AUS DEN EIGENEN BUCHUNGEN (emm1324).
# Nutzer 09.12.2026: "kann moma die broker fee nicht selber finden ?" - ESI
# liefert sie nicht, aber jede eingestellte Order bucht sie im Wallet.
BROKER_MIN_ISK = 100.0          # Mindestgebuehr des Spiels je Order
BROKER_AUTO_MIN_FAELLE = 3      # so oft muss derselbe Satz vorkommen
BROKER_NULL_AB_ISK = 2_000_000.0


def broker_fee_je_struktur(orders, buchungen, mind=BROKER_AUTO_MIN_FAELLE):
    """{ort_id: {"broker": %, "n": Faelle}} - der Anteil des BESITZERS an
    der Broker Fee je Spielerstruktur, abgeleitet aus den eigenen Orders
    (`orders`: character_id, location_id, price, issued, volume_total) und
    den Wallet-Buchungen der Art `brokers_fee` (`buchungen`: character_id,
    date, amount). Der feste SCC-Zuschlag steckt NICHT darin - er wird im
    Spiel getrennt gebucht und von Eve MoMa selbst addiert.

    GEMESSEN an seinen Daten (09.12.2026): Order und Buchung tragen dieselbe
    Sekunde. Gewertet wird nur der EINDEUTIGE Fall - genau EINE Order und
    genau EINE Buchung dieses Charakters in dieser Sekunde. Satz = Betrag /
    (Preis x Menge), auf 0,01 % gerundet.

    * DAS AENDERN einer Order bucht unter derselben Art eine KLEINERE
      Gebuehr (bei ihm 0,20 % / 0,26 % neben den 1,00 % des Einstellens in
      RD-G2R). Deshalb gilt der HOECHSTE Satz, der mindestens `mind`-mal
      vorkommt - ein einzelner Ausreisser zaehlt nicht, und im Zweifel ist
      die Gebuehr eher zu hoch als zu tief (Regel 3).
    * MINDESTGEBUEHR: bucht das Spiel nur die 100 ISK, obwohl die Order
      mindestens 2 Mio wert ist, nimmt der Besitzer NICHTS (0,00 %) - bei
      kleineren Orders sagt der Betrag nichts, der Fall zaehlt nicht.
    * Weniger als `mind` gleiche Faelle: KEIN Eintrag (dann gilt weiter der
      eingetragene Wert bzw. die Vorgabe der Einstellungen).
    Nur Orte ab 1'000'000'000'000 (Spielerstrukturen); an NPC-Stationen
    kommt die Gebuehr aus Skills und Standings. Rein."""
    from collections import Counter, defaultdict
    je_sek_o, je_sek_b = defaultdict(list), defaultdict(list)
    for o in orders or ():
        _s = _iso_epoche(o.get("issued"))
        if _s is None or o.get("character_id") is None:
            continue
        je_sek_o[(int(o["character_id"]), int(_s))].append(o)
    for b in buchungen or ():
        _s = _iso_epoche(b.get("date"))
        if _s is None or b.get("character_id") is None:
            continue
        try:
            je_sek_b[(int(b["character_id"]), int(_s))].append(
                abs(float(b.get("amount") or 0.0)))
        except (TypeError, ValueError):
            continue
    saetze = defaultdict(list)
    for _k, _ol in je_sek_o.items():
        _bl = je_sek_b.get(_k) or ()
        if len(_ol) != 1 or len(_bl) != 1:
            continue
        o = _ol[0]
        try:
            _ort = int(o.get("location_id") or 0)
            _wert = float(o.get("price") or 0.0) * float(o.get("volume_total") or 0)
        except (TypeError, ValueError):
            continue
        if _ort < 1_000_000_000_000 or _wert <= 0:
            continue
        _betrag = _bl[0]
        if _betrag <= BROKER_MIN_ISK + 0.5:
            if _wert < BROKER_NULL_AB_ISK:
                continue
            saetze[_ort].append(0.0)
        else:
            saetze[_ort].append(round(_betrag / _wert * 100.0, 2))
    aus = {}
    for _ort, _l in saetze.items():
        _oft = [(_v, _n) for _v, _n in Counter(_l).items() if _n >= int(mind)]
        if _oft:
            _v, _n = max(_oft)
            aus[_ort] = {"broker": float(_v), "n": int(_n)}
    return aus


def ist_container(gruppenname) -> bool:
    """CONTAINER BEKOMMEN NIE FRACHT (Nutzer 29.09.2026: "das sind Container,
    die ausgepackt sind und etwas drin ist ... koennen immer weg aus der
    Rechnung"). Die SDE kennt fuer sie nur das Volumen AUSGEPACKT
    (Giant Freight Container 120'000 m3) - daraus wurden +16'699 % Fracht.
    Erkannt am Gruppennamen ("Cargo Container", "Secure Cargo Container",
    "Audit Log Secure Container", "Freight Container"), nicht an Type-IDs;
    "Container Blueprints" endet nicht auf "Container" und bleibt."""
    # de_scan4: aus - SDE-Gruppenname (interner Schluessel), keine Anzeige
    return str(gruppenname or "").strip().endswith("Container")
    # de_scan4: an


def fracht_gemischt(eigen, alle, mengen, bau=None, fremd=None) -> dict:
    """Fracht je Item fuer die Ansicht EINES Charakters, MENGENRICHTIG
    (emm1322) - dieselbe Regel wie beim Einkaufspreis (`mit_fremdem_einkauf`,
    emm1320): die eigenen Kaeufe (`eigen`) tragen nur die Stueck, die sie
    decken; liegt mehr da (`mengen` = {type_id: Stueck im Hangar und in
    eigenen Sell-Orders}), traegt der REST die Fracht der Kaeufe der ANDEREN
    Charaktere (`alle` minus `eigen`). Beide Karten kommen aus
    `fracht_je_item(..., auch_ohne=True)`.

    NUTZER 09.12.2026: "Freddy erhaelt nahezu alle trading Items von Lezaar
    der in Jita einkauft ... freddy hat hier im Portfolio fast nirgends das
    Kisten symbol" - gemessen: die Fracht kannte nur Fredys eigene Kaeufe.

    Decken die eigenen Kaeufe alles oder hat sonst niemand gekauft, bleibt
    der Eintrag der eigenen Karte unveraendert (wie vor emm1322). Zurueck
    kommen nur Items mit Fracht > 0, in der Form von `fracht_je_item`
    (`menge` = die Stueck der Zeile). Rein.

    `bau` (emm1323, Fund der Durchsicht): Items mit gespeicherten Baukosten
    - dieselbe Regel wie `mit_fremdem_einkauf`: decken die Kaeufe den
    Bestand NICHT, ist die Ware gebaut, und der fremde Kauf einiger Stueck
    legt keine Fracht auf sie (10 gebaute Tornado trugen sonst 6 Mio Fracht
    je Stueck, weil ein anderer Charakter einmal 2 gekauft hatte).

    `fremd` (emm1325): {type_id: {"menge", "menge_fracht", "fracht", "m3"}}
    - die fremden Lose direkt (`fracht_fremd`), statt "`alle` minus die
    eigenen"."""
    aus = {}
    for tid, q in (mengen or {}).items():
        try:
            q = int(q or 0)
        except (TypeError, ValueError):
            continue
        if q <= 0:
            continue
        e = (eigen or {}).get(tid) or {}
        a = (alle or {}).get(tid) or {}
        em = int(e.get("menge") or 0)
        eq = min(q, em)
        rest = q - eq
        if fremd is not None:
            _f = fremd.get(tid) or {}
            fm = int(_f.get("menge") or 0)
            a = {"menge": em + fm, "m3": _f.get("m3") or e.get("m3"),
                 "fracht": float(e.get("fracht") or 0.0)
                 + float(_f.get("fracht") or 0.0),
                 "menge_fracht": int(e.get("menge_fracht") or 0)
                 + int(_f.get("menge_fracht") or 0)}
        else:
            fm = int(a.get("menge") or 0) - em
        _gebaut = bool(bau) and tid in bau and int(a.get("menge") or 0) < q
        if rest > 0 and fm > 0 and not _gebaut:
            ff = max(0.0, float(a.get("fracht") or 0.0)
                     - float(e.get("fracht") or 0.0))
            fmf = max(0, int(a.get("menge_fracht") or 0)
                      - int(e.get("menge_fracht") or 0))
            je = (eq * float(e.get("je_stueck") or 0.0)
                  + rest * (ff / fm)) / q
            if je <= 0:
                continue
            mf = ((round(eq * int(e.get("menge_fracht") or 0) / em) if em else 0)
                  + round(rest * fmf / fm))
            aus[tid] = {"menge": q, "menge_fracht": min(q, int(mf)),
                        "fracht": je * q, "je_stueck": je,
                        "m3": float(a.get("m3") or e.get("m3") or 0.0)}
        elif (_gebaut and rest > 0 and eq > 0
              and _bau_stueckkosten(bau, tid) > 0
              and float(e.get("je_stueck") or 0.0) > 0):
            # (emm1330) GEKAUFT UND GEBAUT IN EINER ZEILE - dieselbe Regel
            # wie beim Preis (`mit_fremdem_einkauf`): nur die gekauften
            # Stueck tragen ihre Fracht, die gebauten keine (deren Fahrten
            # stecken in den Baukosten). Vorher galt die Fracht je Stueck
            # der 6 gekauften Stork fuer alle 18.
            je = eq * float(e["je_stueck"]) / q
            aus[tid] = {"menge": q,
                        "menge_fracht": min(q, (round(
                            eq * int(e.get("menge_fracht") or 0) / em)
                            if em else 0)),
                        "fracht": je * q, "je_stueck": je,
                        "m3": float(e.get("m3") or 0.0)}
        elif float(e.get("je_stueck") or 0.0) > 0:
            aus[tid] = dict(e)
    for tid, e in (eigen or {}).items():
        if tid not in (mengen or {}) and float(e.get("je_stueck") or 0.0) > 0:
            aus[tid] = dict(e)
    return aus


def fracht_je_item(transactions, hub_orte, satz, volumen, ohne=(),
                   paar=None, auch_ohne=False) -> dict:
    """FRACHT JE ITEM aus den echten Kaeufen (Nutzer 29.09.2026: "ich muss
    die Frachtkosten VOR dem Verkauf auf die Marge obendrauf schlagen
    koennen" - und die Menge darf NICHT aus dem Warenkorb kommen, "oft fuegt
    man die Anzahl erst mit Suggested quantity hinzu oder findet eine freie
    Anzahl direkt ingame").

    Dieselbe FIFO-Rechnung wie `aggregate_holdings` (je Charakter, Kaeufe
    vor Verkaeufen am selben Tag), nur tragen die Lots ihren KAUFORT mit.
    Fracht bekommen genau die noch liegenden Stueck, die NICHT an einem Ort
    aus `hub_orte` gekauft wurden: Stueck x m3 x ISK/m3. Unbekannter Ort
    (alte Daten, 0/None) -> keine Fracht; unbekanntes Volumen -> keine.

    Rueckgabe {type_id: {"menge", "menge_fracht", "fracht", "je_stueck",
    "m3"}} nur fuer Items mit Fracht > 0. `je_stueck` ist ueber ALLE noch
    liegenden Stueck gemittelt - genau wie `avg_buy` - damit beide Zahlen
    zusammen die Kostenbasis desselben Stapels sind.

    `auch_ohne` (emm1322): auch Items OHNE Fracht kommen zurueck (Fracht 0)
    - `fracht_gemischt` braucht die Zahl der noch liegenden Stueck je Item.
    """
    from collections import defaultdict, deque
    try:
        satz = float(satz or 0)
    except (TypeError, ValueError):
        satz = 0.0
    if satz <= 0:
        return {}
    hub = {int(o) for o in (hub_orte or ()) if o}
    ohne = {int(x) for x in (ohne or ())}
    # Handels-Paar teilt sich EINEN Lot-Topf (emm410) - wie aggregate_holdings.
    paar = {int(c) for c in (paar or []) if str(c).lstrip("-").isdigit()}
    lots = defaultdict(deque)       # (char, tid) -> [[menge, ort], ...]
    ordered = sorted(transactions, key=lambda x: (x["date"], 0 if x["is_buy"] else 1))
    for t in ordered:
        _cid = t.get("character_id")
        key = (("paar" if (_cid is not None and int(_cid) in paar) else _cid),
               t["type_id"])
        if t["is_buy"]:
            lots[key].append([t["quantity"], t.get("location_id") or 0])
        else:
            qty = t["quantity"]
            dq = lots[key]
            while qty > 0 and dq:
                lot = dq[0]
                take = min(qty, lot[0])
                lot[0] -= take
                qty -= take
                if lot[0] == 0:
                    dq.popleft()
    aus = {}
    for (_char, tid), dq in lots.items():
        for menge, ort in dq:
            if menge <= 0:
                continue
            e = aus.setdefault(tid, {"menge": 0, "menge_fracht": 0})
            e["menge"] += menge
            if ort and int(ort) not in hub:
                e["menge_fracht"] += menge
    ergebnis = {}
    for tid, e in aus.items():
        m3 = float((volumen or {}).get(tid) or 0)
        if tid in ohne or m3 <= 0 or e["menge_fracht"] <= 0 or e["menge"] <= 0:
            if auch_ohne and e["menge"] > 0:
                ergebnis[tid] = {"menge": e["menge"], "menge_fracht": 0,
                                 "fracht": 0.0, "je_stueck": 0.0, "m3": m3}
            continue
        fracht = e["menge_fracht"] * m3 * satz
        ergebnis[tid] = {"menge": e["menge"], "menge_fracht": e["menge_fracht"],
                         "fracht": fracht, "je_stueck": fracht / e["menge"],
                         "m3": m3}
    return ergebnis


def _iso_epoche(text):
    """ISO-Zeitstempel einer Transaktion -> Epochensekunde, unlesbar -> None."""
    import datetime as _dt
    try:
        return _dt.datetime.fromisoformat(
            str(text).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        return None


class _LotKette:
    """Mehrere Lot-Schlangen HINTEREINANDER, als waeren sie eine (emm1276):
    erst die eigenen Einkaeufe des Verkaeufers, dann die Hub-Einkaeufe
    aller. Die Verbrauchs-Schleife in `realized_trades` braucht von ihrer
    Schlange nur drei Dinge - "ist noch etwas da", "das vorderste Lot",
    "das vorderste Lot ist leer, weg damit" - genau die bietet die Kette.

    Ein Hub-Einkauf steht in ZWEI Schlangen (der eigenen seines Kaeufers und
    der gemeinsamen), als DASSELBE Lot: wer ihn verbraucht, setzt die Menge
    herunter, und die jeweils andere Schlange ueberspringt das leere Lot."""

    def __init__(self, *schlangen):
        self._s = schlangen

    def _vorn(self):
        for d in self._s:
            while d and d[0][0] <= 0:
                d.popleft()
            if d:
                return d
        return None

    def __bool__(self):
        return self._vorn() is not None

    def __getitem__(self, i):
        return self._vorn()[i]

    def popleft(self):
        for d in self._s:
            if d:
                return d.popleft()
        raise IndexError("pop from an empty chain")


def _bau_lots_kopie(bau) -> dict:
    """Eigene, sortierte Kopie der gebauten Lots {type_id: [[ts, menge,
    kosten], ...]} - die Rechnung VERBRAUCHT sie, das Original des Aufrufers
    bleibt (emm1269/emm1270: EINE Stelle fuer Gewinn und Eigenbedarf)."""
    aus = {}
    for _bt, _bl in (bau or {}).items():
        try:
            # (emm1272) was hinter Zeit/Menge/Kosten steht (die Plan-Kennung
            # aus `bau_lots(mit_plan=True)`), wandert mit.
            aus[int(_bt)] = sorted(
                ([float(l[0]), int(l[1]), float(l[2])] + list(l[3:])
                 for l in (_bl or ())
                 if int(l[1]) > 0 and float(l[2]) > 0),
                key=lambda l: l[:3])
        except (TypeError, ValueError, IndexError):
            continue
    return aus


def _bau_nehmen(lots, qty, datum, teile=None):
    """`qty` Stueck eines Verkaufs vom `datum` aus den gebauten Lots EINES
    Items nehmen (nur Lots, die VOR dem Verkauf geschickt wurden) ->
    (genommene Stueck, ihre Kosten). Verbraucht `lots`.

    DAS JUENGSTE LOT ZUERST (emm1272, Befund der zweiten Durchsicht): ein
    Lot, das nie ueber den Markt ging (vor "Done" verkauft, per Vertrag
    abgegeben, selbst verbraucht), bleibt sonst fuer immer vorn stehen und
    jeder spaetere Verkauf rechnete mit SEINEN alten Kosten (nachgestellt:
    Lots Aug 20 Mio + Dez 30 Mio, Verkauf im Dezember -> 20 Mio). Der
    juengste Bau vor dem Verkauf ist die wahrscheinlichste Herkunft; alte
    Reste kommen erst dran, wenn die juengeren aufgebraucht sind.

    `teile` (emm1477): eine Liste - sie bekommt je angefasstem Lot
    (Plan-Kennung, Stueck, Kosten), wenn die Lots eine tragen."""
    genommen, kosten = 0, 0.0
    if qty <= 0 or not lots:
        return genommen, kosten
    _vts = _iso_epoche(datum)
    for _bl in reversed(lots):          # emm1272: juengstes Lot zuerst
        if qty <= 0:
            break
        if _bl[1] <= 0 or _vts is None or _vts < _bl[0]:
            continue
        take = min(qty, _bl[1])
        genommen += take
        kosten += take * _bl[2]
        if teile is not None and len(_bl) > 3:
            teile.append((_bl[3], take, take * _bl[2]))
        _bl[1] -= take
        qty -= take
    return genommen, kosten


def realized_trades(transactions, tax: float = 0.0, broker: float = 0.0,
                    paar=None, fracht_satz=0.0, volumen=None, ohne=(),
                    herkunft=None, bau=None, nur_char=None,
                    bau_rest=None, hub_fuer_alle=None,
                    lots_rest=None) -> list:
    """Match each sell against FIFO buy lots to get realised profit per sale.
    tax/broker are fractions (e.g. 0.045). Returns events sorted by date.
    Sells whose buy lot isn't in the data are matched only for the known part.

    `paar` = Menge von character_ids, die als EIN Haendler gelten.

    WARUM ES DAS GIBT (Sitzung 16). Der Nutzer kauft mit einem Charakter in
    Jita und verkauft mit einem anderen in 4-HWWF. FIFO je Charakter findet
    fuer diesen Verkauf KEIN Kauf-Lot - der Handel verschwindet spurlos aus
    dem Profits-Tab. In seinen echten Daten gemessen: 26,4 Mrd ISK Umsatz,
    der genau so wegfiel.

    DIE TRENNUNG JE CHARAKTER BLEIBT DIE VORGABE und ist richtig: ohne sie
    matchen Verkaeufe von Char A gegen Kaeufe von Char B, und bei "Alle
    Charaktere" blaeht sich der Umsatz auf (Entscheidung aus Sitzung 9).
    Nur wer ein Handels-PAAR ausdruecklich eingetragen hat, sagt damit: diese
    beiden sind ein Betrieb. Dann - und nur dann - teilen sie sich die Lots.

    FRACHT (Nutzer 30.09.2026: "Profits-Tab muss Fracht mitrechnen und mit
    einem Symbol anzeigen"): mit `fracht_satz` > 0 traegt jedes Lot seinen
    Kaufort; ein verkauftes Stueck, das an einem ANDEREN Ort gekauft wurde
    als dort, wo es verkauft wurde, kostet m3 x Satz. Unbekannter Ort (0),
    unbekanntes Volumen oder Rechtsklick "keine Fracht" -> keine. Das
    Ereignis traegt "fracht", `net` ist um sie gemindert. Der Satz ist der
    HEUTIGE (welcher damals galt, weiss niemand).

    HERKUNFT (Funfact, emm570): mit `herkunft` = {(transaction_id,
    character_id): True | False | None} aus `funfact.kauf_herkunft` traegt
    jedes Ereignis ZUSAETZLICH, wie viele seiner Stueck ueber die eigene
    Buy-Order (`kauf_eigen`), aus fremden Sell-Orders (`kauf_markt`) oder
    unbekannt (`kauf_unbekannt`) gekauft wurden, und die mengengewichtete
    Haltedauer `halte_h`. OHNE `herkunft` ist das Ergebnis Zahl fuer Zahl
    das alte - kein neuer Schluessel, keine andere Rechnung.

    GEBAUTE STUECK (emm1269, Stufe 2 "Bauplan -> Handel"): `bau` = {type_id:
    [[ts, menge, kosten_je_stueck], ...]} - Endprodukte, die aus einem
    Bauplan in die Sell list geschickt wurden. Ein Verkauf nimmt ZUERST
    seine Kauf-Lots (gehandelte Stueck, wie immer). Nur der Teil, fuer den
    es KEINEN Einkauf gibt, wird gegen die gebauten Stueck gerechnet - mit
    den Baukosten als Einstand -, wenn der Verkauf NACH dem Schicken liegt
    und solange von der geschickten Menge etwas uebrig ist. Das Ereignis
    traegt dann `bau_qty`. Ohne `bau` (oder ohne passenden Eintrag) ist
    das Ergebnis Zahl fuer Zahl das alte: so ein Verkauf zaehlt nicht.

    `nur_char` (emm1270): die gebauten Stueck gehoeren dem ITEM, nicht einem
    Charakter. Fuer die Ansicht EINES Charakters werden deshalb ALLE
    Transaktionen durchgerechnet (wer zuerst verkauft, nimmt zuerst von den
    gebauten Stueck) und nur die Ereignisse dieses Charakters geliefert -
    sonst zeigte jede Einzelansicht die volle gebaute Menge und die Summe
    der Charaktere laege ueber "All characters".

    `hub_fuer_alle` (emm1276) = die Stationen der Handels-Hubs. DREI STUFEN
    JE VERKAUF, statt alle Einkaeufe aller Charaktere in einen Topf zu
    werfen (Nutzer 05.12.2026: "ist da auch wirklich ein passender einkauf
    auf einer anderen station gefunden worden", auf den Vorschlag: "wir
    machen dein vorschlag" / "solche aus Handelshaub gehen"):
      1. die EIGENEN Einkaeufe des Verkaeufers (egal wo gekauft),
      2. Einkaeufe ANDERER Charaktere, aber nur aus einem Handels-Hub - das
         ist die Importware (Lezaar kauft in Jita, Fredy verkauft in RD-),
      3. die gebauten Stueck (`bau`); sonst zaehlt der Verkauf nicht.
    Was ein Charakter vor Ort in einer Struktur kauft, bleibt bei ihm. Mit
    dem einen Topf (`paar` = alle) liefen dessen teure Einzelkaeufe in die
    Verkaeufe der anderen (gemessen: 5MN Quad LiF, 205'266 gegen 74'981).
    BEWUSSTE GRENZE: Einkauf in einer Struktur + Verkauf durch einen
    anderen Charakter zaehlt nicht (weder Gewinn noch Minus). Ohne die
    Angabe (None) bleibt alles, wie es war.

    `bau_rest` (emm1272): ein leeres dict - es bekommt die gebauten Lots,
    wie sie NACH allen Verkaeufen noch dastehen (was vom Bauplan unverkauft
    ist). Das Order update fragt damit, ob ein Plan ueberhaupt noch Stueck
    zu verkaufen hat.

    `lots_rest` (emm1325): ein leeres dict - es bekommt {type_id: [{"key",
    "menge", "preis", "ort", "datum"}, ...]}: die KAUF-Lose, wie sie NACH
    allen Verkaeufen noch dastehen ("key" = der Kaeufer bzw. "paar"). Das
    Portfolio nimmt daraus den Einkaufspreis fuer Ware, die ein anderer
    Charakter gekauft hat - aus DERSELBEN Rechnung wie der Gewinn, nicht aus
    einer zweiten Regel.
    """
    _mit_h = herkunft is not None
    try:
        fracht_satz = max(0.0, float(fracht_satz or 0))
    except (TypeError, ValueError):
        fracht_satz = 0.0
    ohne = set(int(x) for x in (ohne or ()))
    from collections import defaultdict, deque
    # eigene Kopie: die gebauten Stueck werden verbraucht
    _bau = _bau_lots_kopie(bau)
    paar = {int(c) for c in (paar or []) if str(c).lstrip("-").isdigit()}
    lots = defaultdict(deque)
    events = []
    ordered = sorted(transactions, key=lambda x: (x["date"], 0 if x["is_buy"] else 1))
    # (emm1276) die gemeinsame Schlange der Hub-Einkaeufe je Item
    _hub_alle = (None if hub_fuer_alle is None
                 else {int(h) for h in hub_fuer_alle
                       if str(h).lstrip("-").isdigit()})
    hub_lots = defaultdict(deque)
    for t in ordered:
        tid = t["type_id"]
        _cid = t.get("character_id")
        # Alle Charaktere des Paares teilen sich EINEN Schluessel.
        key = (("paar" if (_cid is not None and int(_cid) in paar) else _cid),
               tid)                            # FIFO je Charakter getrennt halten,
        if t["is_buy"]:                         # sonst matchen Verkäufe von Char A gegen
            lots[key].append([t["quantity"], t["unit_price"],    # Käufe von Char B →
                              int(t.get("location_id") or 0),
                              t.get("date"),
                              (herkunft.get((t.get("transaction_id"), _cid))
                               if _mit_h else None)])
            if _hub_alle is not None and lots[key][-1][2] in _hub_alle:
                hub_lots[tid].append(lots[key][-1])     # dasselbe Lot, zweimal
        else:                                   # falscher, aufgeblähter Umsatz bei „Alle“.
            qty = t["quantity"]
            sell = t["unit_price"]
            dq = lots[key]
            if _hub_alle is not None:           # emm1276: eigene, dann Hub
                dq = _LotKette(dq, hub_lots[tid])
            matched_qty = 0
            matched_cost = 0.0
            fracht = 0.0
            _vort = int(t.get("location_id") or 0)
            _m3 = (float((volumen or {}).get(tid) or 0)
                   if (fracht_satz > 0 and tid not in ohne) else 0.0)
            _h_eigen = _h_markt = _h_unbek = 0
            _h_std = 0.0
            while qty > 0 and dq:
                lot = dq[0]
                take = min(qty, lot[0])
                matched_qty += take
                matched_cost += take * lot[1]
                if _mit_h:
                    if lot[4] is True:
                        _h_eigen += take
                    elif lot[4] is False:
                        _h_markt += take
                    else:
                        _h_unbek += take
                    _h_std += take * _stunden_zwischen(lot[3], t.get("date"))
                if _m3 > 0 and _vort and lot[2] and lot[2] != _vort:
                    fracht += take * _m3 * fracht_satz
                lot[0] -= take
                qty -= take
                if lot[0] == 0:
                    dq.popleft()
            # GEBAUT STATT GEKAUFT (emm1269): der Rest ohne Einkauf.
            _bau_qty = 0
            _bau_teile = []
            if qty > 0 and _bau.get(tid):
                _bau_qty, _bau_kost = _bau_nehmen(_bau[tid], qty, t.get("date"),
                                                  _bau_teile)
                matched_qty += _bau_qty
                matched_cost += _bau_kost
                qty -= _bau_qty
            if matched_qty <= 0:
                continue
            if nur_char is not None and str(_cid) != str(nur_char):
                continue                # emm1270: verbraucht, aber nicht gezeigt
            buy_avg = matched_cost / matched_qty
            gross = (sell - buy_avg) * matched_qty
            net = (sell * (1 - tax - broker) - buy_avg) * matched_qty - fracht
            events.append({
                "date": t["date"][:10],
                "type_id": tid,
                "qty": matched_qty,
                "sell": sell,
                "buy": buy_avg,
                "gross": gross,
                "net": net,
                "revenue": sell * matched_qty,
                "fracht": fracht,
            })
            if _bau_qty:
                events[-1]["bau_qty"] = _bau_qty
                events[-1]["bau_kosten"] = _bau_kost      # emm1479
                if _bau_teile:          # emm1477: aus welchem Plan
                    events[-1]["bau_teile"] = _bau_teile
            if _mit_h:
                events[-1].update({
                    "kauf_eigen": _h_eigen, "kauf_markt": _h_markt,
                    "kauf_unbekannt": _h_unbek,
                    "halte_h": _h_std / matched_qty})
    if bau_rest is not None:
        bau_rest.update(_bau)
    if lots_rest is not None:
        lots_rest.clear()
        for (_k, _tid), _dq in lots.items():
            for _lot in _dq:
                if _lot[0] > 0:
                    lots_rest.setdefault(_tid, []).append(
                        {"key": _k, "menge": _lot[0], "preis": _lot[1],
                         "ort": _lot[2], "datum": _lot[3]})
    return events


def gewinn_auswahl(events, gebuehr, handel, plaene, plan_von=None) -> list:
    """Die Ereignisse aus `realized_trades` auf Handel und/oder Bauplaene
    beschraenkt (emm1477, Auswahl "Profit from" in Profits; Nutzer
    17.12.2026: "Profits und Portfolio").

    EIN VERKAUF KANN BEIDES SEIN: 10 Stueck, davon 3 gekauft und 7 gebaut.
    Gezeigt wird dann nur der gewaehlte TEIL mit seiner Menge, seinem Erloes
    und seinen Kosten - nie der ganze Verkauf unter beiden Namen. Handel und
    alle Plaene einzeln ergeben zusammen genau das Ganze.
    `gebuehr` = Sales Tax + Broker Fee als Anteil (dieselbe wie in
    `realized_trades`); `handel` = der gekaufte Teil zaehlt; `plaene` = die
    gewaehlten Plan-Kennungen; `plan_von` {Los-Kennung: Plan-Kennung} (ein
    frueherer Durchgang traegt eine eigene). Die FRACHT gehoert zum
    gekauften Teil - nur Kauf-Lose tragen einen Kaufort. Rein."""
    plaene = {str(p) for p in (plaene or ())}
    plan_von = plan_von or {}
    aus = []
    for e in events or []:
        bau_m = bau_k = 0
        for key, m, k in e.get("bau_teile") or ():
            if str(plan_von.get(str(key), key)) in plaene:
                bau_m += m
                bau_k += k
        menge, kosten, fracht = bau_m, float(bau_k), 0.0
        if handel:
            gebaut = int(e.get("bau_qty") or 0)
            menge += e["qty"] - gebaut
            kosten += e["buy"] * e["qty"] - sum(
                k for _key, _m, k in e.get("bau_teile") or ())
            fracht = float(e.get("fracht") or 0.0)
        if menge <= 0:
            continue
        if menge == e["qty"]:
            aus.append(e)               # ganz gewaehlt: Zahl fuer Zahl dasselbe
            continue
        sell = e["sell"]
        n = dict(e, qty=menge, buy=kosten / menge, revenue=sell * menge,
                 gross=sell * menge - kosten, fracht=fracht,
                 net=sell * (1 - gebuehr) * menge - kosten - fracht)
        n.pop("bau_qty", None)
        n.pop("bau_kosten", None)
        if bau_m:
            n["bau_qty"] = bau_m
            n["bau_kosten"] = float(bau_k)
        aus.append(n)
    return aus


def fremde_hub_lose(lots_rest, hub_orte, eigen) -> dict:
    """{type_id: {"quantity", "avg_buy", "oldest", "orte": {ort: Stueck}}} -
    die noch liegenden Kaeufe ANDERER Charaktere an einem HANDELS-HUB
    (emm1325): das ist Stufe 2 der Gewinn-Rechnung (`realized_trades`,
    emm1276 - "Lezaar kauft in Jita, Fredy verkauft in RD-"), von der
    anderen Seite gelesen: was dort noch NICHT verkauft ist, ist die Ware,
    die bei den Verkaeufern liegt.

    `lots_rest` kommt aus `realized_trades(..., lots_rest=)`; `eigen` = die
    Charaktere, deren Lose als die EIGENEN der Ansicht gelten (der Charakter
    selbst bzw. sein Buyer/Seller-Paar) - sie fallen heraus. Was ein
    Charakter vor Ort in einer Struktur kauft, bleibt bei ihm (dieselbe
    Grenze wie im Gewinn): so verduennt der Eigenbedarf eines Bau-Charakters
    den Preis nicht (gemessen: Cap Booster 3200, 27'808 statt 28'983).
    Rein."""
    hub = {int(h) for h in (hub_orte or ()) if str(h).lstrip("-").isdigit()}
    _eig = set()
    for _c in (eigen or ()):
        _eig.add(_c)
        _eig.add(str(_c))
    aus = {}
    for tid, lose in (lots_rest or {}).items():
        for lot in lose or ():
            _k = lot.get("key")
            if _k in _eig or str(_k) in _eig or (_k == "paar" and "paar" in _eig):
                continue
            try:
                _o = int(lot.get("ort") or 0)
                _m = int(lot.get("menge") or 0)
                _p = float(lot.get("preis") or 0.0)
            except (TypeError, ValueError):
                continue
            if _o not in hub or _m <= 0 or _p <= 0:
                continue
            e = aus.setdefault(tid, {"quantity": 0, "wert": 0.0, "oldest": "",
                                     "orte": {}})
            e["quantity"] += _m
            e["wert"] += _m * _p
            e["orte"][_o] = e["orte"].get(_o, 0) + _m
            _d = str(lot.get("datum") or "")[:10]
            if _d and (not e["oldest"] or _d < e["oldest"]):
                e["oldest"] = _d
    for e in aus.values():
        e["avg_buy"] = e.pop("wert") / e["quantity"]
    return aus


def fracht_fremd(fremd, ort, satz, volumen, ohne=()) -> dict:
    """{type_id: {"menge", "menge_fracht", "fracht", "m3"}} - die Fracht der
    fremden Hub-Lose (`fremde_hub_lose`) gegen EINEN Verkaufsort (emm1325):
    Fracht bekommt, was NICHT an `ort` gekauft wurde. Fuer
    `fracht_gemischt(..., fremd=)`. Rein."""
    try:
        satz = max(0.0, float(satz or 0))
        _ort = int(ort or 0)
    except (TypeError, ValueError):
        return {}
    # (andere Schreibweise als in `fracht_je_item`: die Rotprobe-Mutation
    # 'Rechtsklick "keine Fracht"' ankert dort auf genau EINER Zeile.)
    ohne = set(int(_o) for _o in (ohne or ()))
    aus = {}
    for tid, e in (fremd or {}).items():
        m3 = float((volumen or {}).get(tid) or 0)
        _mf = sum(int(_q) for _o, _q in (e.get("orte") or {}).items()
                  if int(_o) != _ort)
        if tid in ohne or m3 <= 0 or satz <= 0:
            _mf = 0
        aus[tid] = {"menge": int(e.get("quantity") or 0), "menge_fracht": _mf,
                    "fracht": _mf * m3 * satz, "m3": m3}
    return aus


def _stunden_zwischen(a, b) -> float:
    """Stunden von Kauf `a` bis Verkauf `b` (ISO-Zeitstempel). Unlesbar ->
    0 (zaehlt dann als kurz gehalten - nur fuer die Funfact-Einteilung)."""
    import datetime as _dt
    try:
        x = _dt.datetime.fromisoformat(str(a).replace("Z", "+00:00"))
        y = _dt.datetime.fromisoformat(str(b).replace("Z", "+00:00"))
        return max(0.0, (y - x).total_seconds() / 3600.0)
    except (TypeError, ValueError):
        return 0.0


def realized_summary(events, days: int = 0):
    """Aggregate realised events over the last `days` (0 = all). Returns
    (totals dict, per_type list sorted by net profit)."""
    import datetime as _dt
    if days:
        cutoff = (_dt.date.today() - _dt.timedelta(days=days)).isoformat()
        events = [e for e in events if e["date"] >= cutoff]
    by_type = {}
    tot_net = tot_gross = tot_rev = tot_fr = 0.0
    tot_qty = 0
    for e in events:
        tot_net += e["net"]
        tot_gross += e["gross"]
        tot_rev += e["revenue"]
        tot_fr += float(e.get("fracht") or 0.0)
        tot_qty += e["qty"]
        a = by_type.setdefault(e["type_id"], {"type_id": e["type_id"], "qty": 0,
                                              "net": 0.0, "revenue": 0.0, "cost": 0.0,
                                              "fracht": 0.0})
        a["fracht"] += float(e.get("fracht") or 0.0)
        a["qty"] += e["qty"]
        a["net"] += e["net"]
        a["revenue"] += e["revenue"]
        a["cost"] += e["buy"] * e["qty"]
        if e.get("bau_qty"):           # emm1269: davon aus Bauplaenen
            a["bau_qty"] = a.get("bau_qty", 0) + e["bau_qty"]
            a["bau_kosten"] = (a.get("bau_kosten", 0.0)
                               + float(e.get("bau_kosten") or 0.0))
    rows = sorted(by_type.values(), key=lambda x: x["net"], reverse=True)
    for r in rows:
        # Marge auf Einkauf + Fracht (dieselbe Basis wie in der Verkaufsliste)
        _b = r["cost"] + r["fracht"]
        r["margin"] = (r["net"] / _b * 100) if _b else 0.0
        # (emm1479) JE STUECK: Einkauf der gekauften, Baukosten der gebauten
        # Stueck und der erzielte Verkaufspreis - None, was es nicht gibt.
        _bq = int(r.get("bau_qty") or 0)
        _bk = float(r.get("bau_kosten") or 0.0)
        r["vk"] = (r["revenue"] / r["qty"]) if r["qty"] else None
        r["ek"] = ((r["cost"] - _bk) / (r["qty"] - _bq)
                   if r["qty"] > _bq else None)
        r["bau"] = (_bk / _bq) if (_bq and _bk > 0) else None
    totals = {"net": tot_net, "gross": tot_gross, "revenue": tot_rev,
              "qty": tot_qty, "trades": len(events), "fracht": tot_fr}
    return totals, rows


def _fill(ladder, qty, buy=True):
    """Walk an order ladder to fill `qty`. ladder is [(price, volume), ...]
    ascending for buying, descending for selling."""
    remaining = qty
    total = 0.0
    marginal = 0.0
    for price, vol in ladder:
        if remaining <= 0:
            break
        take = min(remaining, vol)
        total += take * price
        marginal = price
        remaining -= take
    filled = qty - remaining
    key = "cost" if buy else "revenue"
    return {key: total, "avg": (total / filled if filled else 0.0),
            "marginal": marginal, "filled": filled, "short": max(0, remaining)}


def worthwhile_fill(sell_ladder, cutoff):
    """Walk ascending sell orders and take every order whose price is still at
    or below `cutoff` (the point where the trade stops being worth it).
    Returns the cumulative worthwhile quantity, its average price and the last
    (highest still-worthwhile) price."""
    qty = 0
    cost = 0.0
    last = 0.0
    if not cutoff or cutoff <= 0:
        # Ohne gültigen Break-even-Preis wäre JEDE Order "lohnend" und die
        # ganze Leiter würde empfohlen - dann lieber ehrlich: nichts.
        return {"qty": 0, "avg": 0.0, "last": 0.0, "cost": 0.0}
    for price, vol in sell_ladder:
        if cutoff and price > cutoff:
            break
        qty += vol
        cost += price * vol
        last = price
    return {"qty": qty, "avg": (cost / qty if qty else 0.0),
            "last": last, "cost": cost}


def fill_buy(sell_ladder, qty):
    """Realistic cost to buy qty by walking ascending sell orders."""
    return _fill(sell_ladder, qty, buy=True)


def eigenbedarf_rest(transactions, bau=None, paar=None, nur_char=None) -> dict:
    """Wie viele als EIGENBEDARF gekennzeichnete Stueck noch DA sind
    (emm1268) -> {type_id: Stueck}. `transactions` = ALLE Zeilen der
    betroffenen Items, jede mit `eigen` (0/1).

    Nutzer 05.12.2026 zum Abzug im Portfolio: "kann man das
    automatisieren?" - vorher blieb der Abzug stehen, bis auch der VERKAUF
    von Hand gekennzeichnet war. Jetzt je Charakter und Item, der Reihe
    nach: ein gekennzeichneter Kauf legt Eigenbedarf an; ein Verkauf nimmt
    zuerst die HANDELS-Kaeufe (genau wie die Gewinn-Rechnung), und nur was
    dort keinen Einkauf findet, baut den Eigenbedarf ab. Ein
    gekennzeichneter Verkauf baut ihn direkt ab. Ein Verkauf VOR dem
    gekennzeichneten Kauf kann ihn nicht abbauen (die Reihenfolge zaehlt).

    (emm1270, Befund der Durchsicht) GENAU WIE DIE GEWINN-RECHNUNG heisst
    auch: nach den Handels-Kaeufen kommen die GEBAUTEN Stueck (`bau`, wie
    in `realized_trades`) - wer zehn gebaute Schiffe verkauft, verkauft
    nicht das eine, das er fliegt; und die Charaktere des Handels-Paares
    (`paar`) teilen sich ihre Handels-Kaeufe. Der Eigenbedarf selbst bleibt
    beim Charakter, der ihn gekauft hat. `nur_char`: nur dessen Stueck."""
    from collections import defaultdict
    _bau = _bau_lots_kopie(bau)
    paar = {int(c) for c in (paar or []) if str(c).lstrip("-").isdigit()}
    handel = defaultdict(int)
    eigen = defaultdict(int)
    for tx in sorted(transactions or (),
                     key=lambda r: (r["date"], 0 if r["is_buy"] else 1)):
        _cid = tx.get("character_id")
        key = (_cid, tx["type_id"])
        try:
            _im_paar = _cid is not None and int(_cid) in paar
        except (TypeError, ValueError):
            _im_paar = False
        hkey = (("paar" if _im_paar else _cid), tx["type_id"])
        q = int(tx.get("quantity") or 0)
        if tx["is_buy"]:
            if tx.get("eigen"):
                eigen[key] += q
            else:
                handel[hkey] += q
            continue
        if not tx.get("eigen"):
            aus_handel = min(q, handel[hkey])
            handel[hkey] -= aus_handel
            q -= aus_handel
            q -= _bau_nehmen(_bau.get(tx["type_id"]), q, tx.get("date"))[0]
        eigen[key] = max(0, eigen[key] - q)
    aus = {}
    for (_cid, tid), menge in eigen.items():
        if menge <= 0:
            continue
        if nur_char is not None and str(_cid) != str(nur_char):
            continue
        aus[int(tid)] = aus.get(int(tid), 0) + menge
    return aus


def ohne_eigenbedarf(assets: dict, eigen: dict) -> dict:
    """Bestand {type_id: Menge} ohne die Stueck, die als EIGENBEDARF
    gekennzeichnet sind (emm1266) - das Schiff zum Fliegen steht nicht im
    Portfolio, zehn Handelsstueck daneben bleiben. Nie unter 0; was auf 0
    faellt, verschwindet."""
    if not eigen:
        return dict(assets or {})
    aus = {}
    for tid, menge in (assets or {}).items():
        rest = (menge or 0) - int(eigen.get(tid, 0) or 0)
        if rest > 0:
            aus[tid] = rest
    return aus


def ohne_items(holdings: dict, type_ids) -> dict:
    """Bestand {type_id: ...} OHNE die Items der Eigenbedarf-Liste (emm1288,
    Rechtsklick im Portfolio "Own use - hide from Portfolio"). Anders als
    `ohne_eigenbedarf` (Stueckzahl aus markierten Kaeufen) verschwindet das
    Item GANZ - auch ohne jeden Einkauf. Ohne Liste unveraendert."""
    if not type_ids:
        return holdings
    return {tid: h for tid, h in (holdings or {}).items()
            if tid not in type_ids}


def holdings_from_assets(assets: dict, transactions, paar=None,
                         lose_orte=None) -> dict:
    """Real inventory (from the assets endpoint) priced with the FIFO cost basis
    derived from transactions. assets = {type_id: quantity}.
    Items you hold but never bought on the market show avg_buy = 0 (unknown).
    `paar` wird an aggregate_holdings durchgereicht (emm410)."""
    lots = aggregate_holdings(transactions, paar=paar, lose_orte=lose_orte)
    holdings = {}
    for tid, qty in assets.items():
        if qty <= 0:
            continue
        lot = lots.get(tid)
        holdings[tid] = {
            "quantity": qty,
            "avg_buy": lot["avg_buy"] if lot else 0.0,
            "oldest": lot["oldest"] if lot else "",
            # (emm1320) WIE VIELE Stueck die eigenen Kaeufe ueberhaupt
            # decken - `mit_fremdem_einkauf` bepreist nur diese mit dem
            # eigenen Schnitt.
            "lot_qty": lot["quantity"] if lot else 0,
        }
    return holdings


def evaluate(holdings: dict, names: dict, prices: dict, settings: dict) -> list:
    tax = settings["sales_tax_pct"] / 100.0
    broker = settings["broker_fee_pct"] / 100.0
    target = settings["target_margin"]
    mode = settings["sell_mode"]
    rows = []
    for tid, h in holdings.items():
        p = prices.get(tid, {})
        sell_min = p.get("sell_min", 0.0)
        buy_max = p.get("buy_max", 0.0)
        if mode == "instant":
            market = buy_max
            net = market * (1 - tax)
        else:
            market = sell_min
            net = market * (1 - tax - broker)
        avg_buy = h["avg_buy"]
        if avg_buy and avg_buy > 0:
            margin = (net - avg_buy) / avg_buy * 100.0
            profit_total = (net - avg_buy) * h["quantity"]
            flag = margin >= target
        else:
            margin = 0.0
            profit_total = 0.0
            flag = False
        rows.append(Holding(
            type_id=tid,
            name=names.get(tid, f"#{tid}"),
            quantity=h["quantity"],
            avg_buy=avg_buy,
            oldest_date=h.get("oldest", ""),
            jita_sell_min=sell_min,
            jita_buy_max=buy_max,
            net_unit=net,
            margin_pct=margin,
            profit_total=profit_total,
            flag=flag,
        ))
    rows.sort(key=lambda r: r.margin_pct, reverse=True)
    return rows


def _bau_stueckkosten(bau, tid) -> float:
    """Baukosten je Stueck eines Items aus `bau` ({type_id: {"cost_unit"}},
    `bau_kostenbasis_je_item`) - 0.0, wenn keine bekannt sind (emm1330)."""
    try:
        return max(0.0, float(((bau or {}).get(tid) or {}).get("cost_unit")
                              or 0.0))
    except (TypeError, ValueError, AttributeError):
        return 0.0


def mit_fremdem_einkauf(holdings: dict, lots: dict, merk=None,
                        bau=None, gesamt=None, fremd=None,
                        mix=None) -> dict:
    """Bestand EINES Charakters ({type_id: {"quantity", "avg_buy",
    "oldest"}}): hat er ein Item nie selbst gekauft (avg_buy 0), gilt der
    Einkaufspreis aus `lots` - den Kaeufen ALLER Charaktere
    (`aggregate_holdings` ueber alle Transaktionen), also genau die Zahl, die
    die Ansicht "All characters" zeigt (emm1293, Nutzer 06.12.2026: bei
    seinem Verkaeufer fehlte bei 197 von 212 Items der Einkaufspreis - 164
    davon hatte ein anderer Charakter gekauft). Ein EIGENER Einkaufspreis
    bleibt unangetastet (kein Mischen: ein fremder Einzelkauf darf den
    eigenen Schnitt nicht verziehen). `merk` (Menge) bekommt die type_ids,
    bei denen der fremde Preis gilt. Die Eingabe wird nicht veraendert.

    `bau` (Items mit gespeicherten Baukosten): EINKAUF ZUERST, SOWEIT
    GEDECKT - dieselbe Regel wie beim Order update (emm1281). Gibt es fuer
    das Item Baukosten und deckt die gekaufte Menge den Bestand NICHT, bleibt
    der Preis offen (dann greifen die Baukosten): gemessen an seinen Daten
    trugen gebaute Schiffe (Tornado, Kitsune) sonst den Preis einiger
    Stueck, die ein anderer Charakter irgendwann gekauft hatte.

    DER EIGENE PREIS GILT NUR FUER DIE STUECK, DIE DIE EIGENEN KAEUFE DECKEN
    (emm1320, Nutzer 09.12.2026: "Der einkaufspreis ist der von lezaar in
    Jita und der verkaufspreis ist der von Freddy" - GEMESSEN: Fredy hat 140
    Warp Disruptor II in einer Sell-Order, 142 davon kaufte Lezaar in Jita
    zu 1'117'683; Fredy selbst hatte einmal 3 Stueck gekauft und 2 verkauft,
    sein eines uebriges Los zu 1'204'000 galt fuer ALLE 140 - Marge und
    Break-even rechneten mit dem falschen Einkauf). Traegt die Zeile
    `lot_qty` (aus `holdings_from_assets`) und liegt MEHR da, als die
    eigenen Kaeufe decken, wird der REST mit dem Schnitt der Kaeufe der
    ANDEREN Charaktere bepreist (`lots` minus die eigenen Lose) - nach Menge
    gemischt. Decken die eigenen Kaeufe alles, bleibt der eigene Preis wie
    bisher (ein fremder Einzelkauf verzieht ihn nicht). Ohne `lot_qty`
    (alte Aufrufer) und bei Items mit Baukosten aendert sich nichts.

    `gesamt` (emm1323, Fund der Durchsicht): {type_id: Stueck im Hangar UND
    in eigenen Sell-Orders}. Die Hangar-Zeile und die Markt-Zeile desselben
    Items werden getrennt gebaut - jede rechnete mit IHRER Menge, die
    eigenen Lose zaehlten doppelt und die zusammengefuehrte Portfolio-Zeile
    behielt den Preis der Hangar-Zeile (1 Stueck im Hangar + 140 in der
    Order -> wieder 1'204'000). Mit `gesamt` rechnen beide mit derselben
    Menge und tragen denselben Preis.

    `fremd` (emm1325): {type_id: {"quantity", "avg_buy", "oldest"}} - die
    Kaeufe der ANDEREN direkt (`fremde_hub_lose`: was nach der Gewinn-
    Rechnung an Hub-Kaeufen noch liegt). Ist es gegeben, gilt es statt
    "`lots` minus die eigenen" - EINE Regel fuer Gewinn und Portfolio.

    GEKAUFT UND GEBAUT IN EINER ZEILE (emm1330, Nutzer 09.12.2026: "Bei
    Lezaar die Items die da im Minus sind, ich bin mir fast sicher, dass
    ich die einmal gebaut habe" - GEMESSEN: Stork, 18 in der Sell-Order,
    28 gebaut zu 31'716'787; sein Handels-Partner hatte einmal 6 Stueck
    zu 51'283'333 gekauft, und DIESER Preis galt fuer alle 18 - Marge
    im Minus statt weit im Plus. Dasselbe bei Multispectrum Coating II
    und Missile Guidance Enhancer II). Bis dahin aenderte sich bei Items
    mit Baukosten nichts, sobald es EIGENE Lose gab. Jetzt: decken die
    eigenen Kaeufe nur einen Teil und decken auch die Kaeufe der anderen
    den Rest nicht, rechnet der REST mit den Baukosten je Stueck
    (`bau[tid]["cost_unit"]`) - nach Menge gemischt, dieselben drei
    Stufen wie in Profits (emm1276). Decken die anderen den Rest, oder
    sind keine Baukosten bekannt, bleibt es wie bisher. `mix` (dict)
    bekommt {type_id: (gekaufte Stueck, gebaute Stueck)} fuer Anzeige."""
    aus = {}
    for tid, h in holdings.items():
        _eq = h.get("lot_qty")
        _q = max(h.get("quantity") or 0, (gesamt or {}).get(tid) or 0)
        if ((h.get("avg_buy") or 0) > 0 and _eq is not None
                and 0 < _eq < _q):
            if fremd is not None:
                _f = fremd.get(tid) or {}
                _fq = _f.get("quantity") or 0
                _fv = _fq * (_f.get("avg_buy") or 0)
            else:
                lot = (lots or {}).get(tid) or {}
                _fq = (lot.get("quantity") or 0) - _eq
                _fv = ((lot.get("quantity") or 0) * (lot.get("avg_buy") or 0)
                       - _eq * h["avg_buy"])
            if bau and tid in bau:
                # (emm1330) der Rest ueber den eigenen Kaeufen ist GEBAUT,
                # wenn ihn auch die Kaeufe der anderen nicht decken.
                _bk = _bau_stueckkosten(bau, tid)
                if _fq >= _q - _eq and _fv > 0:
                    # (emm1334, Befund der Durchsicht) DECKEN die Kaeufe
                    # der anderen den Rest, ist es Handelsware - wie ohne
                    # Baukosten. Vorher galt hier der eigene Einzelkauf
                    # fuer alle Stueck (der Fehler aus emm1320 kam zurueck,
                    # sobald das Item irgendeinen Bauplan hatte), waehrend
                    # `fracht_gemischt` die fremden Stueck schon zaehlte.
                    h = dict(h, avg_buy=(_eq * h["avg_buy"]
                                         + (_q - _eq) * (_fv / _fq)) / _q)
                    if merk is not None:
                        merk.add(tid)
                elif _bk > 0:
                    h = dict(h, avg_buy=(_eq * h["avg_buy"]
                                         + (_q - _eq) * _bk) / _q)
                    if mix is not None:
                        mix[tid] = (int(_eq), int(_q - _eq))
            elif _fq > 0 and _fv > 0:
                h = dict(h, avg_buy=(_eq * h["avg_buy"]
                                     + (_q - _eq) * (_fv / _fq)) / _q)
                if merk is not None:
                    merk.add(tid)
        if not (h.get("avg_buy") or 0) > 0:
            lot = ((fremd if fremd is not None else lots) or {}).get(tid)
            # (emm1334, Befund der Durchsicht) gegen die GESAMTMENGE `_q`
            # (Hangar + Orders), nicht gegen die Stueck dieser einen Zeile:
            # 1 Stueck im Hangar + 140 in der Order, 50 fremde -> die
            # Hangar-Zeile galt als gedeckt (Kaufpreis), die Markt-Zeile
            # nicht (Baukosten) - ein Item, zwei Preise.
            _gedeckt = ((lot or {}).get("quantity") or 0) >= _q
            if bau and tid in bau and not _gedeckt:
                lot = None
            if lot and (lot.get("avg_buy") or 0) > 0:
                h = dict(h, avg_buy=lot["avg_buy"],
                         oldest=h.get("oldest") or lot.get("oldest", ""))
                if merk is not None:
                    merk.add(tid)
        aus[tid] = h
    return aus


def holding_mit_einkauf(h, avg_buy, target):
    """Eine fertig bewertete Zeile (`Holding`) mit einem ANDEREN
    Einkaufspreis neu bewerten - Marge, Gewinn und Marke nach denselben drei
    Formeln wie `evaluate` (aa1293 haelt beide gegeneinander). Fuer die
    Baukosten als Einkaufspreis im Portfolio (emm1293). Ohne Preis kommt die
    Zeile unveraendert zurueck."""
    import dataclasses
    if not avg_buy or avg_buy <= 0:
        return h
    margin = (h.net_unit - avg_buy) / avg_buy * 100.0
    return dataclasses.replace(
        h, avg_buy=avg_buy, margin_pct=margin,
        profit_total=(h.net_unit - avg_buy) * h.quantity,
        flag=margin >= target)
