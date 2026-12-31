"""Welche Deals in die Karte "Best deals" duerfen (emm1691).

Nutzer 26.12.2026: "der Best Deals per day muss ein Gutes Rating haben,
tradabillity und ein gutes Volumen sowie gute margin. alles im verhaeltnis
wie man es braucht fuer jeweils eben Daytrade oder station Trade".

Vorher zaehlte nur ISK je Tag. GEMESSEN an seinem Markt-Scan: 6 von 8 Zeilen
in Daytrade trugen die Bewertung "tight" (Marge um 5 %), und in Regional
standen Deals ganz oben, deren Zielpreis gerade weit ueber dem ueblichen lag
(Amarr -> Jita: 232 Mio am Tag, zum ueblichen Preis ein Verlust).

ERST DIE HUERDEN, DANN DIE REIHENFOLGE: jede der vier Angaben muss fuer sich
gut sein - eine sehr gute gleicht keine schlechte aus. Gereiht wird nach dem
Wert MAL der Bewertung. Rein: keine Oberflaeche, kein Abruf.

Jede Funktion gibt None (gehoert nicht in die Karte) oder
{"wert", "rang", "ts", "vol", "marge"}."""

HANDELBAR = 55.0        # ab hier drei von vier Punkten in der Liste
UMSATZ = 20_000_000.0   # ISK, die das Item am Tag bewegt
STUECK = 50.0           # Stueck am Tag (Daytrade, Swing)
STUECK_ZIEL = 10.0      # Stueck am Tag am Ziel, wie "hardly traded there"
MARGE = 10.0            # % nach Gebuehren
MARGE_TAG = 6.0         # Daytrade dreht taeglich - 6 % wie `_GOLD_FLIP_FILTER`;
#                         mit 10 % fielen die Deals mit dem meisten Umsatz weg
FRISCH_TAGE = 7         # so lange darf der letzte Verkauf am Ziel her sein
VORRAT_TAGE = 30.0      # so viele Tage Absatz duerfen am Ziel schon liegen
ERHOLUNG_TAGE = 60.0    # Swing: laenger bindet ein Kauf das Geld zu lange
VERTRAG_TAGE, VERTRAG_ANTEIL = 7.0, 0.25    # in einer Woche weiterverkauft


def _erg(wert, pct, ts, vol, marge):
    if wert is None or wert <= 0:
        return None
    return {"wert": wert, "rang": wert * max(1, pct) / 100.0, "ts": ts,
            "vol": vol, "marge": marge}


def _handel_gut(ts, vol, preis, stueck):
    return ((ts or 0) >= HANDELBAR and (vol or 0) >= stueck
            and (vol or 0) * (preis or 0) >= UMSATZ)


def daytrade(d, pct):
    """`pct` = Balken der Bewertung. Die Marge gilt zur UEBLICHEN Tagesspanne,
    nicht zu der, die gerade im Orderbuch steht."""
    from .scanner import flip_am_tag
    marge = min(float(d.get("roi") or 0), float(
        d["roi_real"] if d.get("roi_real") is not None else d.get("roi") or 0))
    if marge < MARGE_TAG or not _handel_gut(
            d.get("trade_score"), d.get("daily_vol"), d.get("sell_min"),
            STUECK):
        return None
    return _erg(flip_am_tag(d), pct, d["trade_score"], d["daily_vol"], marge)


def swing(d, pct):
    """Wert = erwarteter Gewinn in %. Eine gemessene Erholung ueber 60 Tagen
    faellt weg; ist keine gemessen, zaehlt der Deal trotzdem."""
    marge = float(d.get("exp_pct") or 0)
    if (marge < MARGE or float(d.get("recovery_days") or 0) > ERHOLUNG_TAGE
            or not _handel_gut(d.get("trade_score"), d.get("daily_vol"),
                               d.get("sell_min"), STUECK)):
        return None
    # Die Swing-Bewertung enthaelt Rabatt, Gewinn, Trend und Volumen schon.
    e = _erg(marge, pct, d["trade_score"], d["daily_vol"], marge)
    e["rang"] = pct + marge / 1000.0
    return e


def zum_ueblichen_preis(d):
    """Regional mit eigener Sell-Order: steht der Zielpreis gerade ueber dem
    30-Tage-Schnitt, wird mit dem Schnitt gerechnet - bis die Ware dort ist
    und verkauft, ist die Spitze oft vorbei. Kopie von `d`; None, wenn der
    uebliche Preis unbekannt ist.
    (emm1732) Damit rechnet die GANZE Liste (`_apply_rg_view`), nicht nur die
    Karte "Best deals". Der Preis der Order steht dann in `target_order`; ein
    zweiter Aufruf aendert nichts mehr."""
    preis, schnitt = d.get("target_sell") or 0, d.get("target_avg") or 0
    if preis <= 0 or schnitt <= 0:
        return None
    d = dict(d)
    if schnitt < preis:
        # was von einem ISK Verkaufspreis nach Steuer und Broker bleibt
        netto = (d["profit_unit"] + float(d.get("haul_unit") or 0)
                 + d["source_sell"]) / preis
        d["profit_unit"] -= (preis - schnitt) * netto
        d["target_order"], d["target_sell"] = preis, schnitt
        d["margin"] = d["profit_unit"] / d["source_sell"] * 100.0
    return d


def regional(d, pct, anteil, tage):
    """`d` kommt aus `zum_ueblichen_preis`."""
    from .hubs import regional_am_tag
    vol = d.get("target_vol")
    if (d["margin"] < MARGE
            or not _handel_gut(d.get("target_ts"), vol, d["target_sell"],
                               STUECK_ZIEL)
            or (d.get("target_frisch") or 0) > FRISCH_TAGE
            or (d.get("target_supply") or 0) > VORRAT_TAGE * vol):
        return None
    return _erg(regional_am_tag(d, anteil, tage), pct, d["target_ts"], vol,
                d["margin"])


def sofort(d, pct):
    """Regional an Kauf-Orders: die Menge steht fest, der Tagesabsatz ist
    egal - es zaehlen Marge und was die Kauf-Orders wirklich nehmen."""
    from .hubs import sofort_gewinn
    if d["margin"] < MARGE:
        return None
    return _erg(sofort_gewinn(d), pct, None, None, d["margin"])


def vertrag(ct, items, preis_fn, statistik, bewerten):
    """Firesales: derselbe Rechenweg wie die Liste (`bewerten`), aber mit
    sicheren Preisen - hoechstens der 30-Tage-Schnitt, und nur Ware, die sich
    in einer Woche mit einem Viertel des Tagesabsatzes verkaufen laesst.
    `statistik(type_id)` = window_stats oder None."""
    menge = {}
    for it in items or ():
        if it.get("is_included", True) and not it.get("is_blueprint_copy"):
            t = int(it.get("type_id") or 0)
            menge[t] = menge.get(t, 0) + int(it.get("quantity") or 0)

    def sicher(t):
        s, p = statistik(t) or {}, float(preis_fn(t) or 0)
        weg = (s.get("daily_vol") or 0) * VERTRAG_TAGE * VERTRAG_ANTEIL
        return (min(p, s.get("avg") or 0)
                if 0 < menge.get(t, 0) <= weg else 0.0)
    z = bewerten(ct, items, sicher)
    marge = (z["gewinn"] / z["preis"] * 100.0
             if z["gewinn"] is not None and z["preis"] > 0 else 0.0)
    if marge < MARGE or z["wert"] <= 0:
        return None
    haupt = max(menge, key=lambda t: menge[t] * sicher(t))
    s = statistik(haupt) or {}
    if (s.get("trade_score") or 0) < HANDELBAR:
        return None
    return _erg(z["gewinn"], min(100, round(marge / 30.0 * 100)),
                s["trade_score"], s["daily_vol"], marge)
