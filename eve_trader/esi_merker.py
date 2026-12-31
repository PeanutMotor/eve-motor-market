"""EVEs ANTWORTEN BIS ZU IHREM ABLAUF MERKEN (emm1854).

Nutzer 29.12.2026: "ich oeffne MoMa, es muss recht lange laden, dann schliesse
ich moma und oeffne es wieder, MoMa muss nochmal lange laden.. kann man das
etwas verknuepfen das moma nicht komplett alles vergisst jedesmal und neu
holen muss ?"

GEMESSEN (sein Protokoll): Start 12:58:56 = 17,9 s, zweiter Start 13:00:20 =
29,1 s - live-prices 20,3 s, assets 13,8 s. In den 90 Sekunden dazwischen kann
sich nach EVEs eigener Regel nichts davon geaendert haben: jede Antwort traegt
im Kopf `Expires`, und bis dahin liefert CCP auf jede Nachfrage DASSELBE
(Hangar 60 min, eigene Orders 20 min, Jobs und Marktorders 5 min, Wallet
2 min). Diese Frist gilt auch ueber einen Neustart.

WAS DAS HEISST - und was nicht:
  * Keine Zahl wird dadurch aelter: vor Ablauf bekaeme Eve MoMa vom Server
    dieselbe Antwort. Nach Ablauf wird gefragt wie bisher.
  * Die Koepfe werden mitgemerkt (`Last-Modified`, `X-Pages`) - "Stand vor
    x min" bleibt also ehrlich.
  * Gemerkt werden NUR gelungene Antworten (200) und NUR Charakter-/Corp-Daten
    und die Orders EINES Items. Ganze Maerkte (Market scan) nicht: riesig, und
    nach fuenf Minuten ohnehin abgelaufen.
  * Kein Token auf der Platte: der Schluessel ist die Adresse der Anfrage.
  * Gerechnet wird mit `Expires` minus `Date` - beide von CCP. Eine falsch
    gehende PC-Uhr verlaengert nichts.
  * Jede Stoerung (Datei kaputt, gesperrt, voll) heisst "nichts gemerkt" -
    dann wird normal gefragt.

AUS, bis `einschalten` gerufen wird (Programmstart). Die Pruefungen stellen
dieselbe Adresse mit verschiedenen Antworten nach; dort darf nichts merken.
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import threading
import time
import zlib
from email.utils import parsedate_to_datetime

DATEI = "esi_cache.db"
RESERVE_S = 15          # kurz vor Ablauf lieber neu fragen (Seiten 1..n)
HOECHSTENS_S = 3700     # EVEs laengste Frist hier ist eine Stunde
GROESSE_MAX = 80 * 1024 * 1024
_KOEPFE = ("Last-Modified", "Expires", "Date", "X-Pages", "ETag",
           "Content-Type")
_EIGEN = re.compile(r"/(?:characters|corporations)/(\d+)/.+")
_ORDERS = re.compile(r"/markets/\d+/orders/?$")

_sperre = threading.Lock()
_db = None
_pfad = None
_treffer = 0


def an() -> bool:
    return _db is not None


def treffer() -> int:
    """Wie viele Abrufe seit dem Start aus dem Gemerkten kamen."""
    return _treffer


def _schluessel(url, params):
    """Schluessel einer Anfrage oder None, wenn sie nicht gemerkt wird."""
    u = str(url or "")
    p = {str(k): str(v) for k, v in dict(params or {}).items()
         if v is not None}
    if _EIGEN.search(u) or (_ORDERS.search(u) and p.get("type_id")):
        return u + "?" + json.dumps(sorted(p.items()))
    return None


def einschalten(pfad) -> bool:
    """Den Merker auf der Platte oeffnen und Abgelaufenes wegraeumen."""
    global _db, _pfad, _treffer
    ausschalten()
    for _versuch in (1, 2):
        db = None
        try:
            if os.path.exists(pfad) and os.path.getsize(pfad) > GROESSE_MAX:
                os.remove(pfad)
            db = sqlite3.connect(pfad, timeout=2, check_same_thread=False,
                                 isolation_level=None)
            db.execute("PRAGMA synchronous=OFF")
            db.execute("CREATE TABLE IF NOT EXISTS antwort (k TEXT PRIMARY "
                       "KEY, geholt REAL, bis REAL, kopf TEXT, daten BLOB)")
            db.execute("DELETE FROM antwort WHERE bis<? OR geholt>?",
                       (time.time(), time.time() + 60))
            with _sperre:
                _db, _pfad, _treffer = db, pfad, 0
            return True
        except Exception:
            try:
                if db is not None:
                    db.close()
                os.remove(pfad)         # nur Zwischenspeicher: neu anlegen
            except Exception:
                return False
    return False


def ausschalten() -> None:
    global _db
    with _sperre:
        db, _db = _db, None
        if db is not None:
            try:
                db.close()
            except Exception:
                pass


def hol(url, params=None):
    """Die gemerkte, noch gueltige Antwort als `requests.Response` - oder
    None. Seite 2..n gibt es nur, solange auch sie selbst noch gilt."""
    global _treffer
    if _db is None:
        return None
    k = _schluessel(url, params)
    if k is None:
        return None
    try:
        with _sperre:
            z = _db.execute("SELECT geholt, bis, kopf, daten FROM antwort "
                            "WHERE k=?", (k,)).fetchone()
        jetzt = time.time()
        if (z is None or jetzt >= float(z[1]) - RESERVE_S
                or float(z[0]) > jetzt + 5):    # Uhr zurueckgestellt
            return None
        import requests
        r = requests.Response()
        r.status_code = 200
        r.url = str(url)
        r.headers.update(json.loads(z[2]))
        r.encoding = "utf-8"
        r._content = zlib.decompress(z[3])
        _treffer += 1
        return r
    except Exception:
        return None


def merke(url, params, antwort) -> bool:
    """Eine gelungene Antwort bis zu ihrem Ablauf merken."""
    if _db is None:
        return False
    k = _schluessel(url, params)
    if k is None:
        return False
    try:
        if int(antwort.status_code) != 200:
            return False
        kopf = {n: antwort.headers[n] for n in _KOEPFE
                if antwort.headers.get(n)}
        frist = (parsedate_to_datetime(kopf["Expires"])
                 - parsedate_to_datetime(kopf["Date"])).total_seconds()
        if frist <= RESERVE_S:
            return False
        jetzt = time.time()
        daten = zlib.compress(antwort.content, 1)
        with _sperre:
            _db.execute("INSERT OR REPLACE INTO antwort VALUES (?,?,?,?,?)",
                        (k, jetzt, jetzt + min(frist, HOECHSTENS_S),
                         json.dumps(kopf), daten))
        return True
    except Exception:
        return False


def vergessen(kennung=None) -> None:
    """Alles vergessen - oder nur einen Charakter bzw. eine Corporation
    (beim Entfernen eines Charakters bleibt nichts von ihm liegen)."""
    if _db is None:
        return
    try:
        with _sperre:
            if kennung is None:
                _db.execute("DELETE FROM antwort")
            else:
                for art in ("characters", "corporations"):
                    _db.execute("DELETE FROM antwort WHERE instr(k, ?)>0",
                                (f"/{art}/{int(kennung)}/",))
    except Exception:
        pass
