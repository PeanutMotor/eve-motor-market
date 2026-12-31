"""DER LETZTE STAND DES PORTFOLIOS (emm1879) - sichtbar, solange EVE laedt.

NUTZER 30.12.2026: "der start von MoMa dauerte gerade sehr lange"; auf den
Vorschlag, beim Start sofort den letzten Stand zu zeigen: "nur wenns fluessig
laeuft".

NUR EIN BILD: gespeichert sind die Texte der Zellen, gezeigt werden sie
gedimmt IM Holo-Scan, mit ihrer Uhrzeit. Kein Item, kein Preis und keine Menge
daraus erreicht das Programm - alter Bestand speiste sonst auch Sell list,
Order update und Bauplaene (deshalb war das am 25.12.2026 nicht gebaut
worden). Passt die Ansicht nicht mehr (anderer Charakter, Hub, Schalter,
Sprache), wird nichts gezeigt.
"""

import json
import os

from PySide6.QtCore import Qt

DATEI = "portfolio_last_state.json"
HOECHSTENS = 80                     # Zeilen - gemessen 14 ms (200: 33 ms)


def _pfad():
    from .. import config
    return os.path.join(config.app_data_dir(), DATEI)


def lesen(tabelle):
    """Die Zeilen, wie sie dastehen: [[type_id, [Text, Farbe, Lage], ...]]"""
    aus = []
    for z in range(min(tabelle.rowCount(), HOECHSTENS)):
        erste = tabelle.item(z, 0)
        zeile = [erste.data(Qt.UserRole) if erste is not None else None]
        for c in range(tabelle.columnCount()):
            it = tabelle.item(z, c)
            if it is None:
                zeile.append(["", "", 0])
                continue
            v = it.foreground()
            zeile.append([it.text().split("\n")[0][:80],
                          v.color().name() if v.style() != Qt.NoBrush else "",
                          int(it.textAlignment())])
        aus.append(zeile)
    return aus


def merken(tabelle, ansicht, ts):
    """Den Stand ablegen. `ts` = wann EVE ihn geliefert hat."""
    if not ts or not tabelle.rowCount():
        return False
    neu = _pfad() + ".tmp"
    with open(neu, "w", encoding="utf-8") as f:
        json.dump({"ts": float(ts), "view": ansicht,
                   "total": tabelle.rowCount(), "rows": lesen(tabelle)},
                  f, ensure_ascii=False)
    os.replace(neu, _pfad())
    return True


def holen(ansicht):
    """Der letzte Stand DIESER Ansicht oder None."""
    try:
        with open(_pfad(), encoding="utf-8") as f:
            d = json.load(f)
        # ueber JSON verglichen: Tupel werden dort zu Listen
        if (d["view"] != json.loads(json.dumps(ansicht))
                or not d["rows"] or not float(d["ts"]) > 0):
            return None
        return d
    except (OSError, ValueError, KeyError, TypeError):
        return None


def ueberschrift(d):
    """Was der Kasten dazu sagt; "" ohne Stand."""
    from ..sprache import t
    if not d:
        return ""
    n, alle = len(d["rows"]), int(d.get("total") or 0)
    s = t("Last state from {when}, updating").format(when=zeit_text(d["ts"]))
    if alle > n:                    # nie so tun, als waere das alles
        s += "  \u00b7  " + t("top {n} of {all}").format(n=n, all=alle)
    return s + "  \u00b7  "


def zeit_text(ts, jetzt=None):
    """"13:44" - von einem anderen Tag mit Datum."""
    import datetime as dt
    a = dt.datetime.fromtimestamp(float(ts))
    b = dt.datetime.now() if jetzt is None else dt.datetime.fromtimestamp(jetzt)
    return a.strftime("%H:%M" if a.date() == b.date() else "%d.%m. %H:%M")
