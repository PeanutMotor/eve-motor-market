"""Local SQLite persistence: linked characters, imported transactions,
and a cache of typeID -> item name."""
import contextlib
import json
import os
import shutil
import sqlite3
import threading
import time

from . import config


# WIE VIELE SICHERUNGEN BLEIBEN (emm1536, Nutzer 22.12.2026: "ja begrenzen").
# GEMESSEN in seinem Datenordner: 15 volle Kopien der Datenbank (je 391-578
# MB) = 6,7 GB, neun davon aus denselben drei Minuten (neun Charaktere
# nacheinander entfernt). Jede Kopie ist so gross wie die Datenbank selbst -
# drei reichen als Sicherheitsnetz.
BACKUPS_BEHALTEN = 3


def backups_ueberzaehlig(pfade_alt_zuerst, behalten=BACKUPS_BEHALTEN) -> list:
    """Welche Sicherungen wegkoennen: alle bis auf die `behalten` NEUESTEN
    (`pfade_alt_zuerst` = aelteste zuerst). Mit `behalten` < 1 bleibt
    trotzdem eine - die eben angelegte wird nie geloescht. Rein."""
    n = max(1, int(behalten or 0))
    pfade = list(pfade_alt_zuerst or [])
    return pfade[:-n] if len(pfade) > n else []


# HOECHSTENS EINE SICHERUNG JE STUNDE (emm1537). Mit nur noch drei Kopien
# (emm1536) verdraengten vier hintereinander entfernte Charaktere die ERSTE
# Kopie - und nur die enthaelt noch alle. Innerhalb der Frist bleibt deshalb
# die vorhandene stehen und gilt weiter: sie ist aelter als jede Loeschung
# dieser Stunde. BEWUSSTE GRENZE: was zwischen der Kopie und dem Loeschen
# neu von ESI kam (hoechstens eine Stunde), steht nicht darin - das liefert
# ESI beim Wieder-Verknuepfen ohnehin erneut (letzte ~30 Tage).
BACKUP_ABSTAND_S = 3600


def backup_zeit_aus_name(name):
    """Wann wurde die Sicherung "ledger-JJJJMMTT-HHMMSS[-grund].db" angelegt?
    -> Epoche (lokale Zeit wie beim Anlegen) oder None, wenn der Name nicht
    passt. Bewusst der NAME, nicht die Dateizeit: `shutil.copy2` uebernimmt
    die Zeit der Datenbank, nicht die des Kopierens. Rein."""
    kern = os.path.basename(str(name or ""))
    if not kern.startswith("ledger-"):
        return None
    try:
        return time.mktime(time.strptime(kern[7:22], "%Y%m%d-%H%M%S"))
    except (ValueError, OverflowError):
        return None


def backup_noch_frisch(namen, now, abstand_s=BACKUP_ABSTAND_S):
    """Die JUENGSTE vorhandene Sicherung, wenn sie juenger als `abstand_s`
    ist - dann braucht es keine neue. Sonst None. Eine Sicherung "aus der
    Zukunft" (Uhr verstellt) zaehlt nicht als frisch. Rein."""
    beste = None
    for n in (namen or []):
        ts = backup_zeit_aus_name(n)
        if ts is None or ts > float(now):
            continue
        if beste is None or ts > beste[0]:
            beste = (ts, n)
    if beste is not None and float(now) - beste[0] < float(abstand_s):
        return beste[1]
    return None


def backup_db(reason: str = "") -> str | None:
    """Sichere Kopie der gesamten Datenbank anlegen, BEVOR etwas Unwiderrufliches
    passiert (z. B. Charakter löschen -> löscht dessen Transaktions-Historie).
    ESI liefert nur die jüngsten ~30 Tage zurück, ältere Historie wächst lokal
    über die Zeit an -- einmal gelöscht ist sie also weg. Diese Backups sind das
    Sicherheitsnetz.

    Legt die Kopie in <appdata>/backups/ledger-<zeitstempel>[-reason].db ab und
    hält nur die letzten `BACKUPS_BEHALTEN` Backups (ältere werden entfernt;
    bis emm1536 waren es 15). Gibt den Pfad der
    Kopie zurück, oder None, wenn keine DB existiert / das Backup fehlschlägt.

    WICHTIG: Vor dem Kopieren wird der WAL-Inhalt in die Haupt-DB geschrieben
    (checkpoint), sonst würde eine reine Datei-Kopie die letzten, noch nur im
    -wal liegenden Änderungen verpassen."""
    src = config.db_path()
    if not os.path.exists(src):
        return None
    try:
        # WAL in die Haupt-DB einchecken, damit die Kopie wirklich vollständig ist.
        try:
            c = sqlite3.connect(src, timeout=30)
            c.execute("PRAGMA wal_checkpoint(FULL)")
            c.close()
        except Exception:
            pass
        bdir = os.path.join(config.app_data_dir(), "backups")
        os.makedirs(bdir, exist_ok=True)
        # (emm1537) hoechstens eine je Stunde - die vorhandene gilt weiter.
        _frisch = backup_noch_frisch(
            [os.path.join(bdir, f) for f in os.listdir(bdir)
             if f.startswith("ledger-") and f.endswith(".db")], time.time())
        if _frisch:
            return _frisch
        stamp = time.strftime("%Y%m%d-%H%M%S")
        safe = "".join(ch for ch in reason if ch.isalnum() or ch in "-_")[:40]
        name = f"ledger-{stamp}" + (f"-{safe}" if safe else "") + ".db"
        dest = os.path.join(bdir, name)
        shutil.copy2(src, dest)
        # Rotation: nur die neuesten `BACKUPS_BEHALTEN` Backups behalten.
        backups = sorted(
            (os.path.join(bdir, f) for f in os.listdir(bdir)
             if f.startswith("ledger-") and f.endswith(".db")),
            key=os.path.getmtime)
        for old in backups_ueberzaehlig(backups):
            try:
                os.remove(old)
            except Exception:
                pass
        return dest
    except Exception:
        return None


_WAL_GESETZT = set()


def _conn():
    pfad = config.db_path()
    try:
        c = sqlite3.connect(pfad, timeout=30)
    except sqlite3.OperationalError:
        # DER ORDNER IST WEG ODER UMGEZOGEN (emm873): seit der
        # Drosselung in config.app_data_dir kann die gemerkte Antwort
        # bis zu PRUEF_INTERVALL_S alt sein. HIER faellt es auf - also
        # die Merkung wegwerfen und EINMAL richtig nachsehen;
        # app_data_dir zieht dabei den alten Ordner um oder legt ihn neu
        # an (die Zusage "lieber der alte Ordner als verlorene Daten").
        # Ein zweiter Fehlschlag gehoert dem Aufrufer.
        config.vergiss_datenordner()
        pfad = config.db_path()
        c = sqlite3.connect(pfad, timeout=30)
    c.row_factory = sqlite3.Row
    # WAL + a busy timeout let many threads read/write the same file safely
    # instead of crashing or raising "database is locked".
    # journal_mode=WAL steht IN DER DATEI und gilt danach fuer jede
    # Verbindung - einmal je Datei reicht (Ladezeit-Messung 27.09.2026:
    # 27'000 Verbindungen beim Start). busy_timeout und synchronous gelten
    # je Verbindung und bleiben.
    try:
        if pfad not in _WAL_GESETZT:
            c.execute("PRAGMA journal_mode=WAL")
            _WAL_GESETZT.add(pfad)
        c.execute("PRAGMA busy_timeout=30000")
        c.execute("PRAGMA synchronous=NORMAL")
    except Exception:
        pass
    return c


# ALLE ZEILEN IN EINEM ZUG (emm1718). NUTZER 27.12.2026: "das leuchtende
# drehen der Waben ruckelt beim laden ... und bleibt ab und zu stehen".
# GEMESSEN: sqlite gibt nach JEDER Zeile den Python-Schluessel ab und muss
# ihn sich zurueckholen. Rechnet nebenher ein Hintergrund-Faden, kostet jede
# Zeile dessen naechste Pause - 25'000 Order- und Buchungszeilen hielten das
# Fenster in der Nachstellung ueber 25 s an, dieselben Zeilen allein 0,1 s.
# So packt die DATENBANK alle Zeilen in EINEN Text: ein Schritt statt
# tausender. ZAHLEN BLEIBEN EXAKT: Kommazahlen kommen mit 17 Stellen als Text
# (die uebliche JSON-Ausgabe von sqlite rundet auf 15); eine sqlite-Fassung,
# die das nicht genau kann, liest wie frueher Zeile fuer Zeile.
_ZUG_GENAU = [None]
_ZUG_PROBE = (0.1 + 0.2, 1 / 3, 838.6943022453962, 579256.2776470925,
              12345678901234.56, 98765432109.87, 0.01, 1e-7 / 3, 2.0, 0.0,
              -4837.129999999999, 5e10 / 7)


def _zug_genau(c) -> bool:
    if _ZUG_GENAU[0] is None:
        try:
            roh = c.execute("SELECT json_array(" + ",".join(
                ["printf('%!.17g',?)"] * len(_ZUG_PROBE)) + ")",
                _ZUG_PROBE).fetchone()[0]
            _ZUG_GENAU[0] = tuple(
                float(x) for x in json.loads(roh)) == _ZUG_PROBE
        except Exception:
            _ZUG_GENAU[0] = False
    return _ZUG_GENAU[0]


def _zeilen(c, sql, params=(), komma=()) -> list:
    """`[dict(r) for r in c.execute(sql, params)]` in einem Zug. `komma` =
    die Spalten, in denen Kommazahlen stehen koennen. Steht eine in einer
    ANDEREN Spalte, meldet die Datenbank das mit, und es wird Zeile fuer Zeile
    gelesen - nie still gerundet."""
    if not _zug_genau(c):
        return [dict(r) for r in c.execute(sql, params)]
    namen = [d[0] for d in c.execute(
        "SELECT * FROM (" + sql + ") LIMIT 0", params).description]
    werte = ",".join(
        ("CASE typeof(\"%s\") WHEN 'real' THEN printf('%%!.17g',\"%s\") "
         "ELSE \"%s\" END" % (n, n, n)) if n in komma else '"%s"' % n
        for n in namen)
    rest = " OR ".join("typeof(\"%s\")='real'" % n for n in namen
                       if n not in komma) or "0"
    # (emm1827) IN STUECKEN: ein Text mit 30'000 Zeilen hielt den Python-
    # Schluessel beim Zerlegen 40 ms am Stueck fest, mit Stuecken 2 ms -
    # gleich schnell (gemessen 0,24 gegen 0,22 s).
    aus = []
    for roh, vergessen in c.execute(
            "SELECT json_group_array(json_array(" + werte + ")), MAX(" + rest
            + ") FROM (SELECT *, (ROW_NUMBER() OVER () - 1) / 1000 AS emm_teil"
            " FROM (" + sql + ")) GROUP BY emm_teil ORDER BY emm_teil", params):
        if vergessen:
            return [dict(r) for r in c.execute(sql, params)]
        aus += [dict(zip(namen, z)) for z in json.loads(roh)]
    for n in komma:
        if n not in namen:      # aeltere Datenbank: diese Spalte fehlt noch
            continue
        for z in aus:
            if type(z[n]) is str:
                z[n] = float(z[n])
    return aus


def init_db() -> None:
    with _conn() as c:
        c.executescript(
            """
            CREATE TABLE IF NOT EXISTS characters (
                character_id   INTEGER PRIMARY KEY,
                character_name TEXT NOT NULL,
                added_at       REAL,
                tx_synced_at   REAL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS transactions (
                transaction_id INTEGER,
                character_id   INTEGER,
                date           TEXT,
                type_id        INTEGER,
                quantity       INTEGER,
                unit_price     REAL,
                is_buy         INTEGER,
                location_id    INTEGER,
                PRIMARY KEY (transaction_id, character_id)
            );
            -- (emm1900) asked once per shopping row: 951 ms without it
            CREATE INDEX IF NOT EXISTS idx_tx_item
                ON transactions (type_id, is_buy, date);
            CREATE TABLE IF NOT EXISTS type_names (
                type_id   INTEGER PRIMARY KEY,
                name      TEXT
            );
            CREATE TABLE IF NOT EXISTS market_snapshot (
                type_id     INTEGER,
                source      TEXT DEFAULT '',
                sell_min    REAL,
                buy_max     REAL,
                sell_qty    INTEGER,
                buy_qty     INTEGER,
                sell_orders INTEGER,
                buy_orders  INTEGER,
                updated_at  REAL,
                PRIMARY KEY (type_id, source)
            );
            CREATE TABLE IF NOT EXISTS history (
                type_id     INTEGER,
                region      INTEGER DEFAULT 10000002,
                date        TEXT,
                average     REAL,
                highest     REAL,
                lowest      REAL,
                volume      INTEGER,
                order_count INTEGER,
                PRIMARY KEY (type_id, region, date)
            );
            CREATE TABLE IF NOT EXISTS history_meta (
                type_id    INTEGER,
                region     INTEGER DEFAULT 10000002,
                updated_at REAL,
                PRIMARY KEY (type_id, region)
            );
            CREATE TABLE IF NOT EXISTS history_tot (
                type_id INTEGER,
                region  INTEGER DEFAULT 10000002,
                seit    REAL,
                PRIMARY KEY (type_id, region)
            );
            CREATE TABLE IF NOT EXISTS scan_meta (
                k TEXT PRIMARY KEY,
                v TEXT
            );
            CREATE TABLE IF NOT EXISTS contract_prices (
                type_id      INTEGER,
                region       INTEGER,
                median_price REAL,
                mean_price   REAL,
                min_price    REAL,
                max_price    REAL,
                count        INTEGER,
                updated_at   REAL,
                PRIMARY KEY (type_id, region)
            );
            CREATE TABLE IF NOT EXISTS order_mod_counts (
                order_id     INTEGER PRIMARY KEY,
                type_id      INTEGER,
                is_buy       INTEGER,
                character_id INTEGER,
                mod_count    INTEGER DEFAULT 0,
                updated_at   REAL
            );
            CREATE TABLE IF NOT EXISTS order_intervall (
                order_id     INTEGER PRIMARY KEY,
                last_issued  TEXT,
                clock_ts     REAL,
                seen_at      REAL,
                klick_issued TEXT
            );
            """
        )
    _migrate_history_region()
    _migrate_order_mod_counts()
    _migrate_contract_prices_mean()
    _migrate_snapshot_source()
    # DAS ALTER DES LETZTEN SCANS (emm1825) wird beim Start rund zehnmal
    # gefragt; ohne Verzeichnis las jede Frage alle Zeilen (GEMESSEN 50 ms).
    with _conn() as c:
        c.execute("CREATE INDEX IF NOT EXISTS idx_snapshot_alter "
                  "ON market_snapshot(source, updated_at)")
    _migrate_order_intervall_klick()


def _migrate_order_intervall_klick() -> None:
    """order_intervall aus einer frueheren Version kannte `klick_issued`
    noch nicht (emm883). Echte Nutzerdaten (laufende Uhren) - NICHT
    droppen, nur ergaenzen. Alte Zeilen bekommen NULL und gelten damit
    als bestaetigt; das ist das bisherige Verhalten und behauptet
    nichts, was wir nicht wissen."""
    with _conn() as c:
        cols = [r[1] for r in
                c.execute("PRAGMA table_info(order_intervall)").fetchall()]
        if cols and "klick_issued" not in cols:
            c.execute("ALTER TABLE order_intervall "
                      "ADD COLUMN klick_issued TEXT")


def _migrate_snapshot_source() -> None:
    """market_snapshot bekommt eine QUELLEN-Spalte (Nutzer-Befund Sitzung 9).

    Vorher lag GENAU EIN Snapshot in der Tabelle: jeder Scan machte
    'DELETE FROM market_snapshot' und schrieb seine Preise hinein - auch
    ein STRUKTUR-Scan. Das Portfolio rechnete danach seine Margen gegen
    die paar ueberteuerten Sell-Orders einer Spielerstruktur (gemeldet:
    +105% statt -4%). Jetzt haelt die Tabelle je Quelle EINEN Satz, PK
    ist (type_id, source): ein Struktur-Scan kann die Hub-Preise nicht
    mehr ueberschreiben.
    Die Altdaten werden der zuletzt gescannten Quelle zugeschlagen (die
    steht in scan_meta) - sie stammen ja genau von dort."""
    with _conn() as c:
        cols = [r["name"] for r in c.execute("PRAGMA table_info(market_snapshot)")]
        if not cols or "source" in cols:
            return
        row = c.execute("SELECT v FROM scan_meta WHERE k='source'").fetchone()
        if row and row["v"]:
            src = row["v"]
        else:
            reg = c.execute("SELECT v FROM scan_meta WHERE k='region'").fetchone()
            src = f"hub:{reg['v']}" if reg and reg["v"] else "hub:10000002"
        c.execute("ALTER TABLE market_snapshot RENAME TO market_snapshot_old")
        c.execute("""CREATE TABLE market_snapshot (
                type_id     INTEGER,
                source      TEXT DEFAULT '',
                sell_min    REAL,
                buy_max     REAL,
                sell_qty    INTEGER,
                buy_qty     INTEGER,
                sell_orders INTEGER,
                buy_orders  INTEGER,
                updated_at  REAL,
                sell_best_qty INTEGER DEFAULT 0,
                buy_best_qty  INTEGER DEFAULT 0,
                PRIMARY KEY (type_id, source)
            )""")
        _old = [r["name"] for r in
                c.execute("PRAGMA table_info(market_snapshot_old)")]
        _shared = [x for x in _old if x != "source"]
        c.execute(
            f"INSERT OR REPLACE INTO market_snapshot "
            f"(source,{','.join(_shared)}) "
            f"SELECT ?,{','.join(_shared)} FROM market_snapshot_old", (src,))
        c.execute("DROP TABLE market_snapshot_old")


def _migrate_order_mod_counts() -> None:
    """order_mod_counts aus einer früheren Version hatte noch keine
    last_price/last_vol_remain Spalten (für die Portfolio-Gebührenschätzung).
    Echte Nutzerdaten (Zählerstände) - NICHT droppen, nur ergänzen."""
    with _conn() as c:
        cols = [r[1] for r in c.execute("PRAGMA table_info(order_mod_counts)").fetchall()]
        if cols and "last_price" not in cols:
            c.execute("ALTER TABLE order_mod_counts ADD COLUMN last_price REAL DEFAULT 0")
        if cols and "last_vol_remain" not in cols:
            c.execute(
                "ALTER TABLE order_mod_counts ADD COLUMN last_vol_remain INTEGER DEFAULT 0")
        # emm907/emm908: der zuletzt GESEHENE Preis (zum Erkennen einer
        # echten Aenderung) und die daraus wirklich angefallene
        # Gebuehrensumme. BEWUSST NEUE SPALTEN statt `last_price`
        # mitzubenutzen: dort steht der von MoMa VORGESCHLAGENE Preis aus
        # einem "Next"-Klick, nicht der, den die Order wirklich hatte.
        if cols and "preis_gesehen" not in cols:
            c.execute("ALTER TABLE order_mod_counts "
                      "ADD COLUMN preis_gesehen REAL")
        if cols and "vol_gesehen" not in cols:
            c.execute("ALTER TABLE order_mod_counts "
                      "ADD COLUMN vol_gesehen INTEGER")
        if cols and "gebuehr_summe" not in cols:
            c.execute("ALTER TABLE order_mod_counts "
                      "ADD COLUMN gebuehr_summe REAL DEFAULT 0")
        # emm1547: was das WALLET ueber die Aenderungen dieser Order belegt
        # - Summe der gezahlten Betraege, ihre Zahl, und das `issued`, zu
        # dem zuletzt gebucht wurde (dieselbe Aenderung zaehlt nur einmal).
        if cols and "wallet_summe" not in cols:
            c.execute("ALTER TABLE order_mod_counts "
                      "ADD COLUMN wallet_summe REAL DEFAULT 0")
        if cols and "wallet_n" not in cols:
            c.execute("ALTER TABLE order_mod_counts "
                      "ADD COLUMN wallet_n INTEGER DEFAULT 0")
        if cols and "wallet_issued" not in cols:
            c.execute("ALTER TABLE order_mod_counts "
                      "ADD COLUMN wallet_issued TEXT")


def _migrate_contract_prices_mean() -> None:
    """contract_prices aus einer frueheren Version hatte keine mean_price-
    Spalte (Mittelwert neben dem Median, Nutzer-Wunsch Sitzung 7). Der alte
    Stand ist echter Nutzer-Scan - NICHT droppen, nur ergaenzen; die alten
    Zeilen behalten mean=NULL und fallen im UI auf den Median zurueck."""
    with _conn() as c:
        cols = [r[1] for r in c.execute(
            "PRAGMA table_info(contract_prices)").fetchall()]
        if cols and "mean_price" not in cols:
            c.execute("ALTER TABLE contract_prices ADD COLUMN mean_price REAL")


# ---- characters -------------------------------------------------------------
def upsert_character(cid: int, name: str) -> None:
    """Charakter verknuepfen ODER neu verknuepfen. `added_at` bleibt der
    Zeitpunkt des ERSTEN Verknuepfens; `linked_at` (emm1311, Nutzer
    08.12.2026 nach einem Abend Neu-Verlinken: "im character relinking
    Fenster bitte anzeigen WANN ein charakter verlinkt/ relinkt wurde")
    ist der Zeitpunkt des LETZTEN - er wandert bei jedem Login mit."""
    _tx_spalten_nachruesten()
    _jetzt = time.time()
    with _conn() as c:
        c.execute(
            "INSERT INTO characters(character_id,character_name,added_at,linked_at) "
            "VALUES(?,?,?,?) ON CONFLICT(character_id) DO UPDATE SET "
            "character_name=?, linked_at=?",
            (cid, name, _jetzt, _jetzt, name, _jetzt),
        )
    _CHAR_IDS.clear()                                            # emm1769
    _marke_weiter()                                              # emm1871


def list_characters() -> list:
    """Alle verknuepften Charaktere - ALPHABETISCH (emm954, Discord Robust
    18.11.2026: "for players with many characters, can all lists where you
    need to select a character be alphabetical"). EINE Stelle fuer jede
    Liste im Programm. Vorher stand hier die Reihenfolge des Verknuepfens;
    wer genau DEN zuerst verknuepften braucht (Vorgabe-Charakter), fragt
    `erst_verknuepfter_id()`."""
    def _lesen():
        with _conn() as c:
            return _zeilen(
                c, "SELECT * FROM characters "
                "ORDER BY character_name COLLATE NOCASE, added_at", (),
                ("added_at", "tx_synced_at", "linked_at"))
    return [dict(r) for r in _einmal_lesen("charaktere", _lesen)]


_CHAR_IDS = {}


def charakter_ids() -> frozenset:
    """Die IDs aller verknuepften Charaktere, GEMERKT (emm1769).
    GEMESSEN im grossen Klick-Test: `_handels_charaktere` fragte sie seit
    emm1748 je Zeile der Sell list aus der Datenbank - mit seinen Daten stand
    das Fenster bis zu 31 s. Verworfen wird beim Verknuepfen und Loesen; der
    Schluessel nennt Datei und Lesefunktion (die Pruefungen tauschen beide)."""
    schl = (str(config.db_path()), list_characters)
    if schl not in _CHAR_IDS:
        _CHAR_IDS.clear()
        _CHAR_IDS[schl] = frozenset(
            int(c["character_id"]) for c in list_characters())
    return _CHAR_IDS[schl]


def erst_verknuepfter_id():
    """character_id des ZUERST verknuepften Charakters - oder None. Das war
    bis emm954 `list_characters()[0]`: der Vorgabe-Charakter, wenn oben
    "All characters" steht. Bei gleichem (oder fehlendem) Zeitpunkt gewinnt
    der erste der Liste."""
    chars = list_characters()
    if not chars:
        return None

    def _wann(c):
        try:
            return float(c.get("added_at") or 0)
        except (TypeError, ValueError):
            return 0.0
    return min(chars, key=_wann)["character_id"]


def remove_character(cid: int) -> None:
    # HISTORIE BEHALTEN (Nutzer, Sitzung 9: das Tool soll den Einstand auch
    # nach 2 Jahren noch kennen). Transaktionen sind das Langzeit-Gedaechtnis
    # fuer den Oe-Einkauf - ESI liefert nur ~30 Tage rueckwirkend, geloeschte
    # Historie ist also UNWIEDERBRINGLICH. Vorher loeschte das Entfernen
    # eines Charakters (z.B. wegen Token-Aerger, mit Neu-Verknuepfen danach)
    # die komplette Historie mit. Jetzt bleibt sie liegen: save_transactions
    # arbeitet mit INSERT OR IGNORE (transaction_id ist eindeutig), ein
    # neu verknuepfter Charakter erzeugt also KEINE Dubletten, und
    # get_transactions joint nicht gegen die Charakter-Tabelle - verwaiste
    # Zeilen bleiben lesbar.
    with _conn() as c:
        c.execute("DELETE FROM characters WHERE character_id=?", (cid,))
    _CHAR_IDS.clear()                                            # emm1769
    _marke_weiter()                                              # emm1871


def set_tx_synced(cid: int) -> None:
    with _conn() as c:
        c.execute("UPDATE characters SET tx_synced_at=? WHERE character_id=?",
                  (time.time(), cid))


def tx_is_fresh(cid: int, max_minutes: float) -> bool:
    with _conn() as c:
        row = c.execute("SELECT tx_synced_at FROM characters WHERE character_id=?",
                        (cid,)).fetchone()
    if not row or not row["tx_synced_at"]:
        return False
    return (time.time() - row["tx_synced_at"]) < max_minutes * 60


# ---- transactions -----------------------------------------------------------
def save_transactions(cid: int, txs: list) -> None:
    with _conn() as c:
        c.executemany(
            "INSERT OR IGNORE INTO transactions "
            "(transaction_id,character_id,date,type_id,quantity,unit_price,"
            "is_buy,location_id) VALUES (?,?,?,?,?,?,?,?)",
            [(t["transaction_id"], cid, t["date"], t["type_id"], t["quantity"],
              t["unit_price"], 1 if t["is_buy"] else 0, t.get("location_id", 0))
             for t in txs],
        )


# ---- Eigenbedarf (emm1266) --------------------------------------------------
# Nutzer 05.12.2026: "manchmal kauft man einfach Schiffe die man fliegen will.
# und nicht zum handeln, deswegen MoMa soll nur gebautes oder gehandeltes
# tracken" - und zum Weg: "per rechtsklick ... im transaktionen tab ...
# mehrere Selectieren". Eine als Eigenbedarf gekennzeichnete Transaktion
# bleibt gespeichert und sichtbar, zaehlt aber nirgends als Handel:
# `get_transactions` liefert sie in der Vorgabe NICHT (EINE Stelle fuer
# Profits, Einstand, Order update - Regel 9); nur wer `mit_eigen=True`
# verlangt (Transactions-Reiter, Export, Namensaufloesung), bekommt sie.
# EIGENE TABELLE statt einer Spalte: `transactions` bleibt unangetastet, und
# ein erneutes Einlesen (INSERT OR IGNORE) kann die Marke nicht verlieren.
_eigen_init_fuer = set()


def init_eigenbedarf() -> None:
    _p = config.db_path()
    if _p in _eigen_init_fuer:
        return
    with _conn() as c:
        c.execute(
            """CREATE TABLE IF NOT EXISTS tx_eigenbedarf (
                   transaction_id INTEGER, character_id INTEGER, ts REAL,
                   PRIMARY KEY (transaction_id, character_id))""")
    _eigen_init_fuer.add(_p)


def eigenbedarf_vorhanden() -> bool:
    """Gibt es ueberhaupt eine Eigenbedarf-Marke? (emm1271) Billige Frage,
    damit das Portfolio die gebauten Lots nur dann zusammenstellt, wenn
    sie gebraucht werden."""
    init_eigenbedarf()
    with _conn() as c:
        return c.execute(
            "SELECT 1 FROM tx_eigenbedarf LIMIT 1").fetchone() is not None


def eigenbedarf_setzen(schluessel, an=True) -> int:
    """Transaktionen als Eigenbedarf kennzeichnen (`an=True`) oder die Marke
    zuruecknehmen. `schluessel` = [(transaction_id, character_id)].
    -> Anzahl wirklich geaenderter Zeilen."""
    init_eigenbedarf()
    n = 0
    with _conn() as c:
        for _tx, _cid in (schluessel or ()):
            try:
                _k = (int(_tx), int(_cid))
            except (TypeError, ValueError):
                continue
            if an:
                cur = c.execute(
                    "INSERT OR IGNORE INTO tx_eigenbedarf"
                    "(transaction_id, character_id, ts) VALUES (?,?,?)",
                    (_k[0], _k[1], time.time()))
            else:
                cur = c.execute(
                    "DELETE FROM tx_eigenbedarf WHERE transaction_id=? "
                    "AND character_id=?", _k)
            n += max(0, cur.rowcount or 0)
    return n


def eigenbedarf_zeilen() -> list:
    """Alle Transaktionen zu Items mit Eigenbedarf-Marke - fuer
    `eigenbedarf_mengen(zeilen=...)`. Das Portfolio fragt je Charakter; ohne
    das hier las es dieselbe Liste 26-mal (emm1720)."""
    init_eigenbedarf()
    with _conn() as c:
        return _zeilen(
            c, "SELECT t.*, (e.transaction_id IS NOT NULL) AS eigen "
            "FROM transactions t" + _EIGEN_JOIN
            + "WHERE t.type_id IN ("
            "SELECT t2.type_id FROM tx_eigenbedarf e2 "
            "JOIN transactions t2 ON t2.transaction_id=e2.transaction_id "
            "AND t2.character_id=e2.character_id)", (), ("unit_price",))


def eigenbedarf_mengen(cid=None, bau=None, paar=None, zeilen=None) -> dict:
    """{type_id: Stueck}, die als Eigenbedarf noch DA sind - das Portfolio
    zieht diese Menge vom gezeigten Bestand ab.

    (emm1268) Der Abzug baut sich von selbst ab, sobald so ein Stueck
    verkauft wird (`market.eigenbedarf_rest`). Gelesen werden nur die
    Transaktionen der Items, die ueberhaupt eine Marke tragen - ohne
    Eigenbedarf ist das eine leere Abfrage.

    (emm1270) `bau` (gebaute Lots) und `paar` (Handels-Paar) gehen an die
    Rechnung weiter. Dafuer werden die Transaktionen ALLER Charaktere zu
    diesen Items gelesen (die gebauten Stueck und die Kaeufe des Paares
    gehoeren nicht einem Charakter) - `cid` waehlt nur noch, WESSEN
    Eigenbedarf zurueckkommt."""
    from . import market as _market
    if zeilen is None:
        zeilen = eigenbedarf_zeilen()
    return _market.eigenbedarf_rest(
        zeilen, bau=bau, paar=paar,
        nur_char=(None if cid in (None, "all") else cid))


_EIGEN_JOIN = (" LEFT JOIN tx_eigenbedarf e ON e.transaction_id=t.transaction_id"
               " AND e.character_id=t.character_id ")


def get_transactions(cid=None, since=None, is_buy=None, name_like=None,
                     limit=None, mit_eigen=False, type_id=None) -> list:
    """Filtered transaction rows, newest first. `since` = ISO date string,
    `is_buy` = True/False, `name_like` = item-name substring, `limit` caps the
    number of rows returned so the UI never has to render tens of thousands.

    `mit_eigen` (emm1266): in der Vorgabe fehlen die als EIGENBEDARF
    gekennzeichneten Transaktionen - sie sind kein Handel. Jede Zeile traegt
    `eigen` (0/1)."""
    init_eigenbedarf()
    where = []
    params = []
    if cid not in (None, "all"):
        where.append("t.character_id=?"); params.append(cid)
    if since:
        where.append("t.date>=?"); params.append(since)
    if is_buy is not None:
        where.append("t.is_buy=?"); params.append(1 if is_buy else 0)
    if not mit_eigen:
        where.append("e.transaction_id IS NULL")
    join = _EIGEN_JOIN
    if type_id is not None:      # GENAU dieses Item statt der Namenssuche
        where.append("t.type_id=?"); params.append(int(type_id))   # emm1834
    elif name_like:
        join += "LEFT JOIN type_names n ON n.type_id=t.type_id"
        where.append("n.name LIKE ?"); params.append(f"%{name_like}%")
    sql = ("SELECT t.*, (e.transaction_id IS NOT NULL) AS eigen "
           "FROM transactions t" + join)
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY t.date DESC"
    if limit:
        sql += " LIMIT ?"; params.append(int(limit))
    if limit or name_like:
        with _conn() as c:
            return _zeilen(c, sql, params, ("unit_price",))
    return _tx_gemerkt(sql, params)


# GEMERKTE TRANSAKTIONEN (emm1718): (Datei, Abfrage, Werte) -> (Siegel, Zeilen).
# NUTZER 27.12.2026: "das leuchtende drehen der Waben ruckelt beim laden ...
# und bleibt ab und zu stehen". GEMESSEN: ein `_recompute` las 144'000
# Zeilen, davon 107'000 aus fuenf fast gleichen Lesungen dieser Tabelle.
# sqlite gibt nach JEDER Zeile den Python-Schluessel ab; rechnet nebenher ein
# Hintergrund-Faden, wartet das Fenster jedes Mal, bis er ihn hergibt.
# Dasselbe Muster wie `get_snapshot` (emm1470): das SIEGEL ist EINE Zeile und
# wird jedes Mal frisch gelesen - kommt, geht oder aendert sich eine
# Transaktion oder eine Eigenbedarf-Marke, wird neu gelesen. Jeder Aufrufer
# bekommt eigene Zeilen.
_TX_MERKER = {}
_TX_SPERRE = __import__("threading").Lock()


def _tx_siegel(c):
    return (tuple(c.execute(
        "SELECT COUNT(*),TOTAL(transaction_id),TOTAL(character_id),"
        "TOTAL(type_id),TOTAL(quantity),TOTAL(unit_price),TOTAL(is_buy),"
        "TOTAL(location_id),MIN(date),MAX(date) FROM transactions").fetchone())
        + tuple(c.execute(
            "SELECT COUNT(*),TOTAL(transaction_id),TOTAL(character_id) "
            "FROM tx_eigenbedarf").fetchone()))


def _tx_gemerkt(sql, params):
    key = (config.db_path(), sql, tuple(params))
    with _conn() as c:
        sig = _tx_siegel(c)
        with _TX_SPERRE:
            alt = _TX_MERKER.get(key)
        if alt is None or alt[0] != sig:
            alt = (sig, _zeilen(c, sql, params, ("unit_price",)))
            with _TX_SPERRE:
                _TX_MERKER.pop(key, None)
                _TX_MERKER[key] = alt
                while len(_TX_MERKER) > 6:
                    _TX_MERKER.pop(next(iter(_TX_MERKER)))
    return [dict(r) for r in alt[1]]


def transaktionen_vorlesen():
    """Die drei Lesungen, die ein `_recompute` braucht, im HINTERGRUND holen
    (emm1718) - danach findet das Fenster sie fertig vor."""
    get_transactions()
    get_transactions(mit_eigen=True)
    get_transactions(is_buy=True, mit_eigen=True)
    all_names()


def transaction_stats(cid=None, since=None, is_buy=None, name_like=None,
                      type_id=None) -> dict:
    """Aggregate counts/sums in SQL (fast even for very large tables), so the
    summary never loads every row into memory.

    (emm1266) `n`/`total` zaehlen ALLE Zeilen der Liste; `bought`/`sold`
    summieren nur den HANDEL, `eigen` nennt die Zahl der Eigenbedarf-Zeilen."""
    init_eigenbedarf()
    where = []
    params = []
    if cid not in (None, "all"):
        where.append("t.character_id=?"); params.append(cid)
    if since:
        where.append("t.date>=?"); params.append(since)
    if is_buy is not None:
        where.append("t.is_buy=?"); params.append(1 if is_buy else 0)
    join = _EIGEN_JOIN
    if type_id is not None:                                        # emm1834
        where.append("t.type_id=?"); params.append(int(type_id))
    elif name_like:
        join += "LEFT JOIN type_names n ON n.type_id=t.type_id"
        where.append("n.name LIKE ?"); params.append(f"%{name_like}%")
    wsql = (" WHERE " + " AND ".join(where)) if where else ""
    with _conn() as c:
        row = c.execute(
            "SELECT COUNT(*) n, "
            "COALESCE(SUM(CASE WHEN t.is_buy=1 AND e.transaction_id IS NULL "
            "THEN t.unit_price*t.quantity END),0) bought, "
            "COALESCE(SUM(CASE WHEN t.is_buy=0 AND e.transaction_id IS NULL "
            "THEN t.unit_price*t.quantity END),0) sold, "
            "COALESCE(SUM(CASE WHEN e.transaction_id IS NOT NULL "
            "THEN 1 ELSE 0 END),0) eigen "
            "FROM transactions t" + join + wsql, params).fetchone()
    # "total" war früher eine zweite COUNT-Abfrage mit exakt denselben Filtern
    # und damit immer identisch zu n - der Schlüssel bleibt für die UI erhalten
    # (Vergleich gegen die Anzeige-Obergrenze), die Abfrage aber nicht.
    return {"n": row["n"], "bought": row["bought"], "sold": row["sold"],
            "total": row["n"], "eigen": int(row["eigen"] or 0)}


# ---- type names -------------------------------------------------------------
def name_to_type_id() -> dict:
    """{name_kleingeschrieben: type_id} aus dem Namens-Cache - für das
    Einfügen von Bestandslisten aus dem Spiel (Ingame-Kopie liefert nur
    Namen, keine IDs). Bewusst kleingeschrieben und getrimmt, damit
    Groß-/Kleinschreibung und Leerzeichen aus dem Clipboard egal sind."""
    with _conn() as c:
        rows = c.execute("SELECT type_id, name FROM type_names").fetchall()
    return {(r["name"] or "").strip().lower(): r["type_id"]
            for r in rows if r["name"]}


def all_names() -> dict:
    """{type_id: name} - der GANZE Namens-Cache (nach einem Market scan
    ~13k). Fuer die Vervollstaendigung im Preisverlauf; cached_names() mit
    13k Parametern liefe in die SQLite-Grenze fuer Platzhalter.

    (emm1718) Gemerkt bis zum naechsten `save_names` - 21'600 Zeilen bei
    jedem Neurechnen."""
    pfad, stand = config.db_path(), _NAMEN_STAND[0]
    alt = _ALLE_NAMEN.get(pfad)
    if alt is None or alt[0] != stand:
        with _conn() as c:
            rows = _zeilen(c, "SELECT type_id, name FROM type_names")
        alt = (stand, {r["type_id"]: r["name"] for r in rows if r["name"]})
        _ALLE_NAMEN[pfad] = alt
    return dict(alt[1])


# GEMERKTE NAMEN (emm1470): Datei -> {type_id: name}. Geschrieben wird
# `type_names` nur an EINER Stelle (`save_names`) - die zaehlt den Stand hoch
# und wirft das Gemerkte weg. Eine Lesung, waehrend der geschrieben wurde,
# wird nicht gemerkt: ein veralteter Name fuehrt im Spiel zum falschen
# Einkauf (emm1448).
_NAMEN_MERKER = {}
_NAMEN_STAND = [0]
_ALLE_NAMEN = {}                         # emm1718: Datei -> (Stand, alle Namen)


def cached_names(type_ids) -> dict:
    """{type_id: name} der gespeicherten Namen; unbekannte fehlen.

    GEMESSEN 16.12.2026 ("My build plans"): jede Karte fragte einzeln, und
    jede Frage oeffnet die Datenbank neu - neben einem rechnenden
    Hintergrund-Faden zusammen ueber 2 s."""
    if not type_ids:
        return {}
    ids = list(type_ids)
    pfad, stand = config.db_path(), _NAMEN_STAND[0]
    da = _NAMEN_MERKER.get(pfad) or {}
    try:
        aus = {int(t): da[int(t)] for t in ids if int(t) in da}
        fehlt = [t for t in ids if int(t) not in da]
    except (TypeError, ValueError):
        aus, fehlt = {}, ids
    if not fehlt:
        return aus
    with _conn() as c:
        q = "SELECT type_id,name FROM type_names WHERE type_id IN (%s)" % \
            ",".join("?" * len(fehlt))
        neu = {r["type_id"]: r["name"] for r in _zeilen(c, q, fehlt)}
    if stand == _NAMEN_STAND[0]:
        _NAMEN_MERKER.setdefault(pfad, {}).update(neu)
    aus.update(neu)
    return aus


def doppelte_namen_ids(type_ids=None) -> set:
    """Die type_ids (aus `type_ids`, ohne Angabe alle), deren GESPEICHERTER
    Name auch von einem ANDEREN Typ getragen wird (emm1448).

    Nutzer-Befund 14.12.2026: das Multibuy-Fenster im Spiel kam 140 Mio
    hoeher heraus als der Bauplan. GEMESSEN: CCP hatte Typ 92820 von
    "Compressed Moissanite X-Grade" in "Compressed Flawed Moissanite"
    umbenannt und den alten Namen einem NEUEN Typ (97569) gegeben. Der
    Namens-Speicher behielt den alten Namen - beim Kopieren stand
    "X-Grade" in der Liste und das Spiel setzte das teurere Erz ein
    (ab 168,70 statt 129,90 ISK). 106 Namen trugen zwei Typen, bei 87
    Typen war der gespeicherte Name veraltet.

    Ein doppelter Name ist das Zeichen dafuer: mindestens einer der beiden
    stimmt nicht mehr (oder zwei Items heissen wirklich gleich - dann ist
    das Kopieren nach Namen ohnehin nicht eindeutig)."""
    # (emm1657) EINMAL ZAEHLEN: vorher suchte die Datenbank zu JEDEM Namen
    # seinen Zwilling in der ganzen Tabelle (3,6 s bei jedem Start).
    # (emm1720) die Datenbank zaehlt - Python hielt dabei das Fenster an.
    with _conn() as c:
        rows = c.execute(
            "SELECT type_id FROM type_names WHERE name IN ("
            "SELECT name FROM type_names WHERE name IS NOT NULL AND name != '' "
            "GROUP BY name HAVING COUNT(*) > 1)").fetchall()
    doppelt = {int(r["type_id"]) for r in rows}
    if type_ids is None:
        return doppelt
    return doppelt & {int(t) for t in type_ids}


def save_names(mapping: dict) -> None:
    with _conn() as c:
        c.executemany("INSERT OR REPLACE INTO type_names(type_id,name) VALUES(?,?)",
                      list(mapping.items()))
    _NAMEN_STAND[0] += 1                 # emm1470: erst NACH dem Schreiben
    _NAMEN_MERKER.clear()


# ---- structure resolution cache (emm553) -----------------------------------
# WOZU (Nutzer 15.10.2026, Fund in seiner eigenen fehler.log beim Start):
# esi.resolve_structure() hatte KEIN Caching, und wird von 10 Stellen in der
# Oberflaeche aufgerufen - bei JEDEM Start fragte das Werkzeug ALLE in
# gespeicherten Plaenen referenzierten Strukturen frisch ab, viele davon ohne
# Andockrecht (403). Jeder 403 zaehlt gegen das GEMEINSAME ESI-Fehlerbudget
# (CCP, ~100 je Fenster) und blockierte dadurch nachfolgende, wichtigere
# Abrufe (Orders/Assets/Blueprints/Industry-Jobs mehrerer Charaktere) fuer
# die Dauer der Sperre. Name/System einer Struktur aendern sich praktisch
# nie - Erfolge duerfen daher lange gecached werden. Ein verweigerter
# Zugriff dagegen KANN sich aendern (Standings, Rollen, neue Struktur) -
# deshalb fuer Fehlschlaege eine deutlich kuerzere Frist.
STRUCT_CACHE_OK_TAGE = 30
STRUCT_CACHE_FAIL_TAGE = 1


def init_structure_cache():
    # SELBSTSTAENDIG WIE init_volumes() (nicht Teil von init_db()'s
    # executescript): resolve_structure() in esi.py soll funktionieren,
    # auch wenn irgendein Aufrufpfad init_db() je ausliess - idempotent
    # und billig genug fuer "vor jedem Zugriff".
    with _conn() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS structure_cache (
                         structure_id    INTEGER PRIMARY KEY,
                         name            TEXT,
                         solar_system_id INTEGER,
                         type_id         INTEGER,
                         ok              INTEGER DEFAULT 1,
                         updated_at      REAL)""")


def cached_structure(structure_id: int):
    """Gecachtes resolve_structure()-Ergebnis, oder None (nie gecacht).
    {"name","solar_system_id","type_id","ok","updated_at"} - "ok"=0 heisst:
    ein frueherer Versuch ist gescheitert (kein Andockrecht o.ae.) und wird
    erinnert, damit ESI nicht bei jedem Start erneut gefragt wird. Die
    Frischepruefung (TTL) macht der Aufrufer (esi.py) - hier nur Lesen."""
    init_structure_cache()
    with _conn() as c:
        row = c.execute(
            "SELECT name, solar_system_id, type_id, ok, updated_at "
            "FROM structure_cache WHERE structure_id=?",
            (int(structure_id),)).fetchone()
    return dict(row) if row else None


def save_structure(structure_id: int, name=None, solar_system_id=None,
                    type_id=None, ok: bool = True) -> None:
    init_structure_cache()
    with _conn() as c:
        c.execute(
            "INSERT OR REPLACE INTO structure_cache"
            "(structure_id,name,solar_system_id,type_id,ok,updated_at) "
            "VALUES(?,?,?,?,?,?)",
            (int(structure_id), name, solar_system_id, type_id,
             1 if ok else 0, time.time()))


# ---- market snapshot (all Jita items) --------------------------------------
def hub_source(region: int = 10000002) -> str:
    """Quellen-Schluessel eines NPC-Hub-Scans."""
    return f"hub:{int(region)}"


def struct_source(structure_id: int) -> str:
    """Quellen-Schluessel eines Struktur-Scans."""
    return f"struct:{int(structure_id)}"


def get_scan_source(default: str = "") -> str:
    """Quelle des ZULETZT gefahrenen Scans (fuer Scanner-Ansichten)."""
    with _conn() as c:
        row = c.execute("SELECT v FROM scan_meta WHERE k='source'").fetchone()
    if row and row["v"]:
        return row["v"]
    return default or hub_source(get_scan_region())


def get_hub_source() -> str:
    """Quelle des zuletzt gefahrenen HUB-Scans - die Preisbasis fuers
    Portfolio. Ein Struktur-Scan aendert sie NICHT mehr (Nutzer-Befund
    Sitzung 9: Struktur-Preise hatten das ganze Portfolio verfaelscht)."""
    with _conn() as c:
        row = c.execute("SELECT v FROM scan_meta WHERE k='hub_source'").fetchone()
    if row and row["v"]:
        return row["v"]
    return hub_source(get_scan_region())


def save_snapshot(rows: list, region: int = 10000002, source: str = None,
                  hub_id: int = None) -> None:
    import time
    now = time.time()
    with _conn() as c:
        # Migration: Best-Order-Tiefe (Menge am jeweils besten Preis) - ein
        # Spread hinter nur 1 Stück ist keiner. Alte Snapshots lesen 0 =
        # "unbekannt"; der Filter greift dann bewusst nicht.
        # `buy_konk` (emm1473): s. `kauf_zu_schlagen`.
        # `sell_leiter` (emm1728): s. `market.leiter_text`.
        for col, art in (("sell_best_qty", "INTEGER DEFAULT 0"),
                         ("buy_best_qty", "INTEGER DEFAULT 0"),
                         ("buy_konk", "REAL DEFAULT 0"),
                         ("sell_leiter", "TEXT DEFAULT ''")):
            try:
                c.execute(f"ALTER TABLE market_snapshot ADD COLUMN {col} "
                          + art)
            except Exception:
                pass    # Spalte existiert schon
        # NUR DIE EIGENE QUELLE ersetzen (Sitzung 9): frueher loeschte jeder
        # Scan die GANZE Tabelle - ein Struktur-Scan nahm damit dem
        # Portfolio seine Hub-Preise weg und ersetzte sie durch die
        # Fantasiepreise einer einzelnen Spielerstruktur.
        # `hub_id` (emm952): eine ZUSAETZLICHE NPC-Station legt ihre Preise
        # unter ihrer Stations-Nummer ab ("hub:<station>") - sonst loeschte
        # ihr Scan die Preise des festen Hubs derselben Region. Ohne hub_id
        # bleibt alles beim Schluessel der Region.
        src = source or hub_source(hub_id if hub_id else region)
        c.execute("DELETE FROM market_snapshot WHERE source=?", (src,))
        c.executemany(
            "INSERT OR REPLACE INTO market_snapshot "
            "(type_id,source,sell_min,buy_max,sell_qty,buy_qty,sell_orders,"
            "buy_orders,updated_at,sell_best_qty,buy_best_qty,buy_konk,"
            "sell_leiter) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [(r["type_id"], src, r["sell_min"], r["buy_max"], r["sell_qty"],
              r["buy_qty"], r["sell_orders"], r["buy_orders"], now,
              r.get("sell_best_qty", 0) or 0, r.get("buy_best_qty", 0) or 0,
              r.get("buy_konk", 0) or 0, r.get("sell_leiter") or "")
             for r in rows],
        )
        # REGION UNBEKANNT WIRD ALS 0 FESTGEHALTEN, nicht als Jita
        # (emm838). Eine Struktur ohne bekannte Region darf nicht stumm
        # die Forge-Historie erben - dann stuenden in "Sold/day" Zahlen
        # aus einer Region, in der der Nutzer gar nicht handelt. Die 0
        # ist das Signal an die Anzeige, "kein Handelsvolumen" zu
        # schreiben statt einer erfundenen Zahl.
        c.execute("INSERT OR REPLACE INTO scan_meta(k,v) VALUES('region', ?)",
                  (str(int(region) if region else 0),))
        c.execute("INSERT OR REPLACE INTO scan_meta(k,v) VALUES('source', ?)",
                  (src,))
        # Die HUB-NUMMER des Scans (emm952) - bei allem ausser einer
        # zusaetzlichen Station dieselbe Zahl wie die Region.
        c.execute("INSERT OR REPLACE INTO scan_meta(k,v) VALUES('hub_id', ?)",
                  (str(int(hub_id) if hub_id else (int(region) if region else 0)),))
        if src.startswith("hub:"):
            c.execute("INSERT OR REPLACE INTO scan_meta(k,v) "
                      "VALUES('hub_source', ?)", (src,))


_SNAP_MERKER = {}                        # (Datei, Quelle) -> (Siegel, Zeilen)
_SNAP_SPERRE = __import__("threading").Lock()


def get_snapshot(source: str = None) -> list:
    """Preise EINER Quelle. `source=None` = zuletzt gescannte Quelle
    (Scanner-Ansichten); das Portfolio fragt ausdruecklich nach
    get_hub_source(), damit ein Struktur-Scan es nicht verfaelscht.

    GEMERKT (emm1470). GEMESSEN am 16.12.2026 beim Wechsel auf "My build
    plans" (Nutzer: "Ja, machen"): 71 % der Wartezeit waren zwei Lesungen
    derselben Liste (19'400 Zeilen). Allein dauert eine 0,11 s; rechnet
    nebenher ein Hintergrund-Faden, gibt sqlite nach JEDER Zeile ab und
    wartet - dann 1 bis 2 s. Das SIEGEL (Anzahl, juengster Stand und die
    Summen von Preisen und Mengen dieser Quelle) ist EINE Zeile und wird
    jedes Mal frisch gelesen: ein neuer Scan, ein Loeschen oder eine
    geaenderte Zahl liest die Liste neu. Jeder Aufrufer bekommt eigene
    Zeilen (Kopie) - wer sie veraendert, trifft niemanden sonst."""
    src = source or get_scan_source()
    key = (config.db_path(), src)
    with _conn() as c:
        sig = tuple(c.execute(
            "SELECT COUNT(*),MAX(updated_at),TOTAL(sell_min),TOTAL(buy_max),"
            "TOTAL(sell_qty),TOTAL(buy_qty),TOTAL(sell_orders),"
            "TOTAL(buy_orders),TOTAL(type_id) "
            "FROM market_snapshot WHERE source=?", (src,)).fetchone())
        with _SNAP_SPERRE:
            alt = _SNAP_MERKER.get(key)
        if alt is None or alt[0] != sig:
            alt = (sig, _zeilen(
                c, "SELECT * FROM market_snapshot WHERE source=?", (src,),
                ("sell_min", "buy_max", "updated_at", "buy_konk")))
            with _SNAP_SPERRE:
                _SNAP_MERKER.pop(key, None)
                _SNAP_MERKER[key] = alt
                while len(_SNAP_MERKER) > 4:      # mehr Quellen nie noetig
                    _SNAP_MERKER.pop(next(iter(_SNAP_MERKER)))
    return [dict(r) for r in alt[1]]


def snapshot_age_seconds(source: str = None):
    import time
    with _conn() as c:
        row = c.execute("SELECT MAX(updated_at) AS u FROM market_snapshot "
                        "WHERE source=?",
                        (source or get_scan_source(),)).fetchone()
    if not row or not row["u"]:
        return None
    return time.time() - row["u"]


def snapshot_timestamp():
    """Roher (stabiler) Zeitstempel des letzten Markt-Scans - für Cache-Keys, wo
    ein sich jede Sekunde änderndes "Alter in Sekunden" ungeeignet wäre."""
    with _conn() as c:
        row = c.execute("SELECT MAX(updated_at) AS u FROM market_snapshot").fetchone()
    return row["u"] if row else None


# ---- Bestand: wann hat sich wirklich etwas geaendert? -----------------------
# NUTZER-WUNSCH (Sitzung 8): "ich will oben im Bauplan sehen, wann die letzte
# erfolgreiche ESI-Aktualisierung war, die Veraenderungen festgestellt hat".
# Der ESI-Header `Last-Modified` taugt dafuer NICHT: er wandert bei jedem
# Cache-Zyklus von CCP weiter, auch wenn sich am Bestand nichts geaendert hat.
# Deshalb vergleicht das Programm den Bestand selbst - ueber einen
# Fingerabdruck der Menge {type_id: qty}. Aendert der sich, ist das eine echte
# Veraenderung.

def asset_fingerprint(bestand) -> str:
    """Stabiler Fingerabdruck einer Bestandsmenge {type_id: menge}.
    Sortiert, damit die Reihenfolge des Abrufs egal ist - sonst haette jeder
    Abruf einen neuen Fingerabdruck und ALLES waere staendig 'geaendert'.
    Nullmengen fliegen raus: ein Item, das von 0 auf 0 geht, ist keine
    Aenderung, wuerde die Menge aber je nach Abruf mal enthalten sein."""
    import hashlib
    teile = ";".join(f"{int(t)}:{int(q)}"
                     for t, q in sorted((bestand or {}).items())
                     if int(q) != 0)
    return hashlib.sha256(teile.encode("utf-8")).hexdigest()


def note_asset_snapshot(bestand, vollstaendig=True, daten_ts=None) -> dict:
    """Einen erfolgreichen Bestands-Abruf vermerken. Gibt den Stand zurueck
    (dieselben Felder wie asset_snapshot_info()).

    `vollstaendig=False` (ein Charakter-Abruf ist fehlgeschlagen) schreibt
    NICHTS: aus einem unvollstaendigen Bestand wuerde sonst eine
    'Veraenderung' - genau die Sorte Falschmeldung, die die Anzeige wertlos
    macht. Lieber ein aelterer, ehrlicher Zeitpunkt als ein frischer falscher.

    `daten_ts` (emm797, Audit 31.10.2026, M5): der Zeitpunkt, zu dem ESI
    die DATEN gesehen hat (Last-Modified), nicht die Wanduhr des Abrufs.
    ESI cached Assets bis ~1 h: ein Abruf um 12:05 kann Daten von 11:10
    liefern - `checked_at` auf 12:05 zu setzen liess die ESI-Verzugs-
    Sperre (`bestand_gesehen_bis` nimmt das MAXIMUM) Belege durch, deren
    Verbrauch der benutzte Bestand noch gar nicht zeigt: dieselben
    Einheiten zaehlten doppelt (freigegebener Anspruch UND alter Bestand).
    Ohne `daten_ts` (None, alte Aufrufer) gilt die Wanduhr wie bisher.
    """
    import time
    if not vollstaendig:
        return asset_snapshot_info()
    fp = asset_fingerprint(bestand)
    jetzt = time.time()
    try:
        _stempel = min(jetzt, float(daten_ts)) if daten_ts else jetzt
    except (TypeError, ValueError):
        _stempel = jetzt
    with _conn() as c:
        row = c.execute(
            "SELECT v FROM scan_meta WHERE k='assets_fingerprint'").fetchone()
        alt = row["v"] if row else None
        c.execute("INSERT OR REPLACE INTO scan_meta(k,v) "
                  "VALUES('assets_checked_at', ?)", (str(_stempel),))
        if alt != fp:
            c.execute("INSERT OR REPLACE INTO scan_meta(k,v) "
                      "VALUES('assets_fingerprint', ?)", (fp,))
            # Beim ALLERERSTEN Abruf gibt es keinen Vorgaenger - dann ist das
            # keine festgestellte Veraenderung, sondern nur der Anfang der
            # Aufzeichnung. Trotzdem als Zeitpunkt merken, aber gekennzeichnet.
            c.execute("INSERT OR REPLACE INTO scan_meta(k,v) "
                      "VALUES('assets_changed_at', ?)", (str(jetzt),))
            if alt is None:
                c.execute("INSERT OR REPLACE INTO scan_meta(k,v) "
                          "VALUES('assets_first_seen', ?)", (str(jetzt),))
    _marke_weiter()                      # emm1655
    return asset_snapshot_info()


def asset_snapshot_info() -> dict:
    """{'changed_at', 'checked_at', 'erstaufzeichnung'} - Zeitstempel als
    float oder None. `erstaufzeichnung=True` heisst: der Zeitpunkt ist der
    Beginn der Aufzeichnung, nicht eine beobachtete Aenderung. Wichtig, damit
    die Oberflaeche nicht 'zuletzt geaendert' behauptet, wo sie in Wahrheit
    nur 'seit hier wird geschaut' meint."""
    def _f(x):
        try:
            return float(x)
        except (TypeError, ValueError):
            return None
    def _lesen():
        with _conn() as c:
            return {r["k"]: r["v"] for r in c.execute(
                "SELECT k, v FROM scan_meta WHERE k IN "
                "('assets_changed_at','assets_checked_at','assets_first_seen')")}
    try:
        werte = _einmal_lesen("asset_stempel", _lesen)
    except sqlite3.OperationalError:
        # Tabelle noch nicht angelegt (init_db() lief nicht, frische
        # Installation, fremdes HOME): das ist kein Fehler, sondern schlicht
        # "noch nichts aufgezeichnet". Vorher flog hier eine Ausnahme bis in
        # den Bauplan-Kopf, und die Zeile zeigte "Stand unbekannt" statt der
        # ehrlichen Auskunft.
        werte = {}
    geaendert = _f(werte.get("assets_changed_at"))
    zuerst = _f(werte.get("assets_first_seen"))
    return {"changed_at": geaendert,
            "checked_at": _f(werte.get("assets_checked_at")),
            # EXAKTER Vergleich, KEINE Toleranz: beide Werte stammen aus
            # demselben str(time.time())-Schreibvorgang. Mit abs(...) < 0.001
            # galt eine echte Aenderung, die weniger als eine Millisekunde
            # nach der Erstaufzeichnung kam, faelschlich noch als
            # "Aufzeichnung beginnt hier" - und der Bauplan-Kopf verschwieg
            # sie. Fiel als flackernde Pruefung auf (Sitzung 8).
            "erstaufzeichnung": bool(geaendert is not None and zuerst is not None
                                     and geaendert == zuerst)}


# ---- Order-Update: wie oft wurde eine Order schon nachgebessert -------------
# (jede Nachbesserung kostet Broker-Gebühr, auch wenn günstiger dank Advanced
# Broker Relations - das summiert sich bei vielen Nachbesserungen. Wird NUR
# im Abarbeiten-Modus über "Nächste" hochgezählt, per order_id (bleibt bei
# "Order ändern" ingame gleich - nur bei Löschen+Neuanlegen ändert sie sich,
# was inhaltlich auch ein neuer Versuch ist, also folgerichtig bei 0 startet).
def bump_order_mod_count(order_id: int, type_id: int, is_buy: bool,
                         character_id: int, price: float = 0.0,
                         vol_remain: int = 0) -> int:
    """Zählt eine Nachbesserung. Gibt den neuen Zählerstand zurück. Merkt sich
    auch Preis/Restmenge zum Zeitpunkt der Nachbesserung - für die spätere
    Gebührenschätzung im Portfolio (auch nachdem die Order längst gefüllt und
    aus "Orders prüfen" verschwunden ist)."""
    import time
    with _conn() as c:
        c.execute(
            """INSERT INTO order_mod_counts (order_id, type_id, is_buy,
                   character_id, mod_count, updated_at, last_price,
                   last_vol_remain)
               VALUES (?, ?, ?, ?, 1, ?, ?, ?)
               ON CONFLICT(order_id) DO UPDATE SET
                   mod_count = mod_count + 1, updated_at = excluded.updated_at,
                   type_id = excluded.type_id, is_buy = excluded.is_buy,
                   character_id = excluded.character_id,
                   last_price = excluded.last_price,
                   last_vol_remain = excluded.last_vol_remain""",
            (order_id, type_id, int(bool(is_buy)), character_id, time.time(),
             float(price or 0), int(vol_remain or 0)))
        row = c.execute("SELECT mod_count FROM order_mod_counts WHERE order_id=?",
                        (order_id,)).fetchone()
    return row["mod_count"] if row else 1


def order_preise_abgleichen(orders, broker_pct_je_order=None,
                            adv_broker_level: int = 0,
                            broker_pct: float = 0.0,
                            adv_je_order=None) -> dict:
    """ZAEHLT EINE AENDERUNG, WENN SICH DER PREIS DIESER ORDER WIRKLICH
    GEAENDERT HAT - und rechnet dabei die echte Gebuehr dazu (emm907/908).

    Nutzer 13.11.2026: "counter nur hochstellen wenn sich der preis
    meiner order veraendert hat, das ist die pruefung ob ich modifiziert
    habe oder nicht. Es muss aber exakt diese order sein. nicht eine neue
    die gleich heisst oder so ein fehler."

    GENAU DAS LEISTET DIE order_id: EVE behaelt sie beim Aendern einer
    Order und vergibt fuer eine NEUE Order eine neue - zwei gleichnamige
    Orders koennen sich hier also nicht vermischen. Der Primaerschluessel
    der Tabelle ist die order_id, nichts anderes wird verglichen.

    VORHER zaehlte `bump_order_mod_count` schon beim "Next"-KLICK hoch -
    also auch dann, wenn der Nutzer die Order danach gar nicht aenderte.
    Jetzt zaehlt nur die TAT.

    `orders`: [(order_id, preis, vol_remain)] oder Dicts mit diesen
    Schluesseln. `broker_pct_je_order`: optional {order_id: Prozentsatz}
    (die Fee haengt am Charakter und am Hub); sonst gilt `broker_pct`.

    PREIS `None` = GERADE NICHT BEKANNT (emm1803): nur lesen. Faellt das
    Orderbuch aus, bleibt nur der ESI-Preis der eigenen Orders - und der ist
    nach einer Aenderung bis zu 20 Minuten alt. Neu -> alt -> neu zaehlte
    dann als zwei weitere Aenderungen samt Gebuehren.

    ERSTE BEGEGNUNG ZAEHLT NICHT. Eine Order, deren Preis MoMa noch nie
    gesehen hat (`preis_gesehen` ist NULL), wird nur aufgenommen. Sonst
    zaehlte der erste Aufbau nach dieser Aenderung bei jeder Order eine
    Aenderung, die nie stattfand - dieselbe Regel wie bei den neuen
    Lagerorten (emm905).

    -> {order_id: {"mod_count", "gebuehr"}}
    """
    import time
    from . import config as _cfg
    _liste = []
    for _o in (orders or []):
        if isinstance(_o, dict):
            _oid = _o.get("order_id")
            _pr = _o.get("price")
            _vol = _o.get("vol_remain")
        else:
            _oid, _pr, _vol = (list(_o) + [None, None, None])[:3]
        if not _oid:
            continue
        _liste.append((int(_oid), None if _pr is None else float(_pr),
                       int(_vol or 0)))
    if not _liste:
        return {}
    _jetzt = time.time()
    _raus = {}
    with _conn() as c:
        _qs = ",".join("?" * len(_liste))
        _vorher = {
            int(r["order_id"]): r for r in c.execute(
                f"SELECT order_id, mod_count, preis_gesehen, vol_gesehen, "
                f"gebuehr_summe FROM order_mod_counts "
                f"WHERE order_id IN ({_qs})",
                [o for o, _p, _v in _liste]).fetchall()}
        for _oid, _pr, _vol in _liste:
            _r = _vorher.get(_oid)
            if _pr is None:
                _raus[_oid] = {
                    "mod_count": int(_r["mod_count"] or 0) if _r else 0,
                    "gebuehr": float(_r["gebuehr_summe"] or 0) if _r else 0.0}
                continue
            if _r is None:
                # Noch nie gesehen: aufnehmen, NICHT zaehlen.
                c.execute(
                    "INSERT OR IGNORE INTO order_mod_counts "
                    "(order_id, mod_count, updated_at, preis_gesehen, "
                    " vol_gesehen, gebuehr_summe) VALUES (?,0,?,?,?,0)",
                    (_oid, _jetzt, _pr, _vol))
                _raus[_oid] = {"mod_count": 0, "gebuehr": 0.0}
                continue
            _alt = _r["preis_gesehen"]
            _mc = int(_r["mod_count"] or 0)
            _geb = float(_r["gebuehr_summe"] or 0)
            if _alt is None:
                # Zeile aus einer frueheren Fassung: Preis nachtragen,
                # NICHT zaehlen (sonst zaehlte die Umstellung selbst).
                c.execute(
                    "UPDATE order_mod_counts SET preis_gesehen=?, "
                    "vol_gesehen=?, updated_at=? WHERE order_id=?",
                    (_pr, _vol, _jetzt, _oid))
            elif abs(float(_alt) - _pr) > 0.005:
                # ECHTE AENDERUNG. ISK hat zwei Nachkommastellen, darum
                # eine halbe davon als Schwelle - Gleitkomma-Rauschen
                # darf keine Gebuehr erfinden.
                _bp = (broker_pct_je_order or {}).get(_oid, broker_pct)
                _vol_alt = int(_r["vol_gesehen"] or _vol or 0)
                _geb += _cfg.relist_gebuehr(
                    float(_alt) * _vol_alt, _pr * _vol, _bp,
                    # (emm1543) der Skill des Charakters DIESER Order
                    (adv_je_order or {}).get(_oid, adv_broker_level))
                _mc += 1
                c.execute(
                    "UPDATE order_mod_counts SET mod_count=?, "
                    "gebuehr_summe=?, preis_gesehen=?, vol_gesehen=?, "
                    "updated_at=? WHERE order_id=?",
                    (_mc, _geb, _pr, _vol, _jetzt, _oid))
            else:
                # Gleicher Preis: nur die Restmenge nachfuehren (sie
                # schrumpft beim Fuellen), nichts zaehlen.
                c.execute(
                    "UPDATE order_mod_counts SET vol_gesehen=? "
                    "WHERE order_id=?", (_vol, _oid))
            _raus[_oid] = {"mod_count": _mc, "gebuehr": _geb}
    return _raus


def order_wallet_stand(stand) -> dict:
    """Die AENDERUNGEN, DIE DAS WALLET BELEGT, je Order fortschreiben
    (emm1547) -> {order_id: {"unchanged", "n", "total"}}.

    `stand` = {order_id: (issued, art, isk)} aus
    `market.aenderung_aus_wallet` (dazu das heutige `issued` der Order).
      * "unchanged": die Order wurde nie geaendert - Summe und Zahl 0.
      * "changed": die Buchung zu DIESEM `issued` ist die Gebuehr einer
        Aenderung. Sie zaehlt EINMAL: erst ein neues `issued` (die naechste
        Aenderung im Spiel) bucht wieder dazu. So waechst die Summe mit
        jeder Aenderung, die Eve MoMa bei einem Laden sieht - gezahlt,
        nicht gerechnet. Aenderungen zwischen zwei Ladungen kennt auch
        diese Zaehlung nicht (nur die letzte davon)."""
    import time
    _migrate_order_mod_counts()
    _jetzt = time.time()
    aus = {}
    if not stand:
        return aus
    with _conn() as c:
        for _oid, (_iss, _art, _isk) in stand.items():
            try:
                _oid = int(_oid)
            except (TypeError, ValueError):
                continue
            _zeile = c.execute(
                "SELECT wallet_summe, wallet_n, wallet_issued FROM "
                "order_mod_counts WHERE order_id=?", (_oid,)).fetchone()
            if _zeile is None:
                c.execute("INSERT OR IGNORE INTO order_mod_counts "
                          "(order_id, mod_count, updated_at) VALUES (?,0,?)",
                          (_oid, _jetzt))
                _sum, _n, _alt = 0.0, 0, None
            else:
                _sum = float(_zeile["wallet_summe"] or 0.0)
                _n = int(_zeile["wallet_n"] or 0)
                _alt = _zeile["wallet_issued"]
            if _art == "unchanged":
                _sum, _n = 0.0, 0
            elif _art == "changed":
                if str(_iss) != str(_alt):
                    _sum += float(_isk or 0.0)
                    _n += 1
            else:
                continue
            c.execute("UPDATE order_mod_counts SET wallet_summe=?, "
                      "wallet_n=?, wallet_issued=? WHERE order_id=?",
                      (_sum, _n, str(_iss), _oid))
            aus[_oid] = {"unchanged": _art == "unchanged", "n": _n,
                         "total": _sum}
    return aus


def get_order_mod_counts(order_ids: list) -> dict:
    """{order_id: mod_count} für die angegebenen Orders (fehlende = 0, nicht
    im Dict enthalten - Aufrufer soll .get(id, 0) nutzen)."""
    if not order_ids:
        return {}
    with _conn() as c:
        qs = ",".join("?" * len(order_ids))
        rows = c.execute(
            f"SELECT order_id, mod_count FROM order_mod_counts "
            f"WHERE order_id IN ({qs})", order_ids).fetchall()
    return {r["order_id"]: r["mod_count"] for r in rows}


# ORDER-UPDATE-INTERVALL (emm735, Nutzer 27.10.2026, Discord-Wunsch von
# "Spaceballs 2"): "Next" soll Orders ueberspringen, die vor kurzem erst
# angefasst wurden. Die UHR JE ORDER startet von selbst - beim ersten "Next"
# auf diese Order ODER wenn sich ihr ESI-Zeitstempel `issued` aendert (=
# im Spiel nachgebessert; `issued` springt bei jeder Aenderung). Sie endet,
# wenn die Order nicht mehr existiert (die Zeile wird dann spaeter geloescht;
# eine neue Order hat eine neue order_id und damit eine frische, leere Uhr).
# Eine Order, die die App zum ERSTEN Mal sieht, hat KEINE Uhr (clock_ts None):
# `issued` ist bei ihr nur das Erstelldatum, nicht "zuletzt angefasst" - sie
# gilt als faellig, bis "Next" oder eine Aenderung im Spiel die Uhr startet.
# Im Zweifel also faellig, nie faelschlich ueberspringen.
_INTERVALL_VERGESSEN_S = 120 * 86400     # laenger gesehene-nicht: Zeile weg


def _iso_ts(s):
    """ESI-Zeitstempel ("2026-10-27T10:05:00Z") -> Epoche, None wenn unlesbar."""
    import datetime as _dt
    try:
        return _dt.datetime.fromisoformat(
            str(s).replace("Z", "+00:00")).timestamp()
    except Exception:
        return None


def order_intervall_sync(issued_by_oid: dict, now: float = None,
                         stand_ts=None, mit_status: bool = False):
    """Gleicht die gesehenen Orders mit den gemerkten ab und gibt
    {order_id: clock_ts oder None} zurueck. Eine geaenderte `issued` (im Spiel
    nachgebessert) startet die Uhr beim Zeitpunkt der Aenderung neu.

    DER VERKLICKER (emm883, Nutzerfrage 09.11.2026: "falls ich in 2 Days
    Anzeige ausloese und ESI trackt, dass ich doch nicht geupdatet habe
    ingame, sondern mich nur verklickt habe in MoMa"): "Next" startet
    die Uhr SOFORT, ohne dass im Spiel etwas geschehen ist - MoMa kennt
    nur den Klick, nicht die Tat. `order_intervall_start` merkt sich
    deshalb in `klick_issued`, welches `issued` beim Klick galt. Solange
    das gesetzt ist, ist die Uhr UNBESTAETIGT.

    `stand_ts` ist die `Last-Modified`-Zeit der Antwort (esi.orders_stand),
    also WANN ESI diese Daten erzeugt hat - eine Zahl fuer alle, oder ein
    {order_id: Zeit} je Charakter. Liegt sie NACH dem Klick und
    steht dort immer noch dasselbe `issued`, hat ESI die unveraenderte
    Order nach dem Klick gesehen: die Uhr faellt weg, die Zeile ist
    wieder faellig. OHNE `stand_ts` wird NICHTS zurueckgesetzt - ein
    Abruf aus dem Cache koennte aelter sein als der Klick, und die
    Cache-Dauer zu raten waere genau das, was Regel 2 verbietet. Dann
    bleibt die Uhr stehen und gilt weiter als unbestaetigt.

    `mit_status=True` liefert (clocks, unbestaetigt_set) statt nur
    clocks - die Oberflaeche zeigt die unbestaetigten anders an."""
    import time
    now = time.time() if now is None else float(now)
    if not issued_by_oid:
        return ({}, set()) if mit_status else {}
    out = {}
    unbestaetigt = set()
    _stand_je = stand_ts if isinstance(stand_ts, dict) else None

    def _stand_fuer(oid):
        _v = _stand_je.get(oid) if _stand_je is not None else stand_ts
        try:
            return None if _v is None else float(_v)
        except (TypeError, ValueError):
            return None
    with _conn() as c:
        have = {r["order_id"]: (r["last_issued"], r["clock_ts"],
                                r["klick_issued"])
                for r in c.execute(
                    "SELECT order_id, last_issued, clock_ts, klick_issued "
                    "FROM order_intervall").fetchall()}
        for oid, iss in issued_by_oid.items():
            if not oid:
                continue
            iss = str(iss) if iss else ""
            row = have.get(oid)
            if row is None:
                c.execute("INSERT OR REPLACE INTO order_intervall "
                          "(order_id, last_issued, clock_ts, seen_at, "
                          "klick_issued) VALUES (?, ?, NULL, ?, NULL)",
                          (oid, iss, now))
                out[oid] = None
                continue
            last_iss, clock, klick_iss = row
            if iss and iss != (last_iss or ""):
                clock = _iso_ts(iss) or now          # im Spiel angefasst
                klick_iss = None                     # bestaetigt (emm883)
            elif klick_iss and iss and iss == klick_iss and clock:
                # Unbestaetigte Uhr: zeigt ein Abruf, den ESI NACH dem
                # Klick erzeugt hat, immer noch dasselbe `issued`, war es
                # ein Verklicker.
                _st = _stand_fuer(oid)
                if _st is not None and _st > float(clock):
                    clock = None
                    klick_iss = None
            # Ein fehlendes issued ueberschreibt das gemerkte NICHT - sonst
            # zaehlte die Rueckkehr des Felds als "im Spiel geaendert".
            c.execute("UPDATE order_intervall SET last_issued=?, clock_ts=?, "
                      "seen_at=?, klick_issued=? WHERE order_id=?",
                      (iss or (last_iss or ""), clock, now, klick_iss, oid))
            out[oid] = clock
            if klick_iss and clock:
                unbestaetigt.add(oid)
        c.execute("DELETE FROM order_intervall WHERE seen_at < ?",
                  (now - _INTERVALL_VERGESSEN_S,))
    return (out, unbestaetigt) if mit_status else out


def order_intervall_start(order_id: int, issued: str = "",
                          now: float = None) -> None:
    """Startet die Uhr dieser Order jetzt ("Next" wurde benutzt). Eine spaeter
    geaenderte `issued` (im Spiel nachgebessert) setzt sie auf den genauen
    Zeitpunkt der Aenderung.

    DIESE UHR IST UNBESTAETIGT (emm883): gedrueckt wurde ein Knopf in
    MoMa, geaendert werden muss die Order im SPIEL. `klick_issued` haelt
    fest, welches `issued` dabei galt - bleibt es so, war es ein
    Verklicker (siehe `order_intervall_sync`)."""
    import time
    now = time.time() if now is None else float(now)
    if not order_id:
        return
    with _conn() as c:
        c.execute(
            """INSERT INTO order_intervall (order_id, last_issued, clock_ts,
                   seen_at, klick_issued) VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(order_id) DO UPDATE SET clock_ts = excluded.clock_ts,
                   seen_at = excluded.seen_at,
                   klick_issued = excluded.klick_issued""",
            (order_id, str(issued or ""), now, now, str(issued or "")))


def get_buy_mod_fee_raw_by_type() -> dict:
    """{type_id: SUM(mod_count * last_price * last_vol_remain)} NUR für
    Buy-Order-Nachbesserungen (das ist, was den Kaufpreis erhöht - Sell-Order-
    Nachbesserungen sind ein Kostenpunkt beim Verkauf, nicht beim Einstand).
    Noch OHNE den Broker-Satz multipliziert (der kann sich zwischen jetzt und
    dem Zeitpunkt der einzelnen Nachbesserungen geändert haben, z.B. neuer
    Skill - wird vom Aufrufer mit dem AKTUELLEN Satz draufgerechnet, als
    Näherung für alle historischen Nachbesserungen einheitlich)."""
    with _conn() as c:
        rows = _zeilen(
            c, """SELECT type_id, SUM(mod_count * last_price * last_vol_remain) AS raw
               FROM order_mod_counts WHERE is_buy = 1 AND mod_count > 0
               GROUP BY type_id""", (), ("raw",))
    return {r["type_id"]: (r["raw"] or 0.0) for r in rows}


# ---- contract-price cache (Capital-Schiffe: kein Marktpreis, nur Contracts) -
# Pseudo-Region fuer "ganz New Eden" (Nutzer-Wunsch: Durchschnitts-Contract-
# Preis ueber alle Regionen). 0 ist keine echte Regions-ID, kollidiert also
# nie mit einem regionalen Stand - beide koennen nebeneinander liegen.
ALL_REGIONS = 0


def save_contract_prices(rows: list, region: int) -> None:
    """rows: [{type_id, median, min, max, count}]. Ersetzt den alten Stand NUR
    für diese Region (andere Regionen bleiben unberührt, falls man mehrere
    scannt)."""
    import time
    now = time.time()
    with _conn() as c:
        try:
            # Migration (Sitzung 8): wie viele Preise stammen aus Bundles
            # (Beilagen abgezogen). Alte Installationen bekommen die Spalte
            # beim ersten Speichern; alte Zeilen zaehlen als 0.
            c.execute("ALTER TABLE contract_prices "
                      "ADD COLUMN from_bundles INTEGER DEFAULT 0")
        except sqlite3.OperationalError:
            pass   # Spalte existiert schon
        c.execute("DELETE FROM contract_prices WHERE region=?", (region,))
        c.executemany(
            "INSERT OR REPLACE INTO contract_prices"
            "(type_id,region,median_price,mean_price,min_price,max_price,"
            "count,updated_at,from_bundles) VALUES (?,?,?,?,?,?,?,?,?)",
            [(r["type_id"], region, r["median"], r.get("mean"), r["min"],
              r["max"], r["count"], now, int(r.get("from_bundles") or 0))
             for r in rows],
        )


def get_contract_prices(region: int) -> dict:
    """{type_id: {median, min, max, count, updated_at}} für eine Region."""
    with _conn() as c:
        try:
            rows = c.execute(
                "SELECT type_id, median_price, mean_price, min_price, "
                "max_price, count, updated_at, from_bundles "
                "FROM contract_prices WHERE region=?", (region,)).fetchall()
        except sqlite3.OperationalError:
            # Alte DB ohne die Spalte (noch nie neu gespeichert): ohne sie
            # lesen, from_bundles unten als 0 behandeln.
            rows = c.execute(
                "SELECT type_id, median_price, mean_price, min_price, "
                "max_price, count, updated_at, 0 AS from_bundles "
                "FROM contract_prices WHERE region=?", (region,)).fetchall()
    return {r["type_id"]: {"median": r["median_price"],
                           # mean: erst ab dem New-Eden-Scan gefuellt; bei
                           # alten Staenden None -> Aufrufer faellt auf den
                           # Median zurueck, statt 0 zu behaupten.
                           "mean": r["mean_price"],
                           "min": r["min_price"],
                           "max": r["max_price"], "count": r["count"],
                           "from_bundles": int(r["from_bundles"] or 0),
                           "updated_at": r["updated_at"]} for r in rows}


def contract_prices_age_seconds(region: int):
    import time
    with _conn() as c:
        row = c.execute("SELECT MAX(updated_at) AS u FROM contract_prices WHERE region=?",
                        (region,)).fetchone()
    if not row or not row["u"]:
        return None
    return time.time() - row["u"]


# ---- price history cache ----------------------------------------------------
def _migrate_history_region() -> None:
    """Older databases have history/history_meta keyed by type_id only. Add the
    region dimension. History is just a cache, so we drop and rebuild it."""
    with _conn() as c:
        cols = [r[1] for r in c.execute("PRAGMA table_info(history)").fetchall()]
        if cols and "region" not in cols:
            c.executescript(
                """
                DROP TABLE IF EXISTS history;
                DROP TABLE IF EXISTS history_meta;
                CREATE TABLE history (
                    type_id INTEGER, region INTEGER DEFAULT 10000002, date TEXT,
                    average REAL, highest REAL, lowest REAL, volume INTEGER,
                    order_count INTEGER, PRIMARY KEY (type_id, region, date)
                );
                CREATE TABLE history_meta (
                    type_id INTEGER, region INTEGER DEFAULT 10000002,
                    updated_at REAL, PRIMARY KEY (type_id, region)
                );
                """
            )


def set_scan_label(label: str) -> None:
    """Merkt, VON WELCHEM HUB (NPC oder Struktur, menschenlesbar) der aktuelle
    Snapshot stammt. Ohne das musste die UI raten und beschriftete die
    Portfolio-Preisspalte hart mit "Jita Sell" - auch wenn längst ein
    Nullsec-Keepstar gescannt war (Nutzer-Fall 4-HWWF)."""
    with _conn() as c:
        c.execute("INSERT OR REPLACE INTO scan_meta(k, v) VALUES('hub_label', ?)",
                  (label or "",))


def get_scan_label(default: str = "Jita") -> str:
    with _conn() as c:
        row = c.execute("SELECT v FROM scan_meta WHERE k='hub_label'").fetchone()
    return (row["v"] if row and row["v"] else default)


def get_scan_hub(default: int = 10000002) -> int:
    """HUB-NUMMER des letzten Scans (emm952): Region - oder, bei einer
    zusaetzlichen NPC-Station, deren Stations-Nummer. Datenbanken von vor
    emm952 kennen den Eintrag nicht; dann gilt die Region wie bisher."""
    with _conn() as c:
        row = c.execute("SELECT v FROM scan_meta WHERE k='hub_id'").fetchone()
    if row is None or row["v"] is None or row["v"] == "":
        return get_scan_region(default)
    try:
        return int(row["v"])
    except (TypeError, ValueError):
        return get_scan_region(default)


def get_scan_region(default: int = 10000002) -> int:
    """Region des letzten Scans - oder 0, wenn sie UNBEKANNT ist.

    DIE 0 IST EIN ECHTER WERT, kein Fehler (emm838): ein Struktur-Scan
    ohne bekannte Region schreibt sie absichtlich, damit die Anzeige
    "kein Handelsvolumen" sagen kann. Wer hier ungeprueft weiterrechnet,
    holt Historien fuer Region 0 - die es nicht gibt - und bekommt leere
    Listen; das ist gewollt und besser als Jita-Zahlen an einem
    Nullsec-Hub.
    """
    with _conn() as c:
        row = c.execute("SELECT v FROM scan_meta WHERE k='region'").fetchone()
    if row is None or row["v"] is None or row["v"] == "":
        return default
    return int(row["v"])


_REIN_GENAU = [None]


def _rein_genau(c) -> bool:
    """Liest DIESE sqlite-Fassung Kommazahlen aus einem JSON-Text exakt?"""
    if _REIN_GENAU[0] is None:
        try:
            _REIN_GENAU[0] = tuple(r[0] for r in c.execute(
                "SELECT value FROM json_each(?) ORDER BY key",
                (json.dumps(_ZUG_PROBE),))) == _ZUG_PROBE
        except Exception:
            _REIN_GENAU[0] = False
    return _REIN_GENAU[0]


def save_history(type_id: int, entries: list, region: int = 10000002) -> None:
    import time
    zeilen = [(e["date"], e.get("average"), e.get("highest"), e.get("lowest"),
               e.get("volume"), e.get("order_count")) for e in entries]
    with _conn() as c:
        # (emm1827) IN EINEM ZUG statt 400 Schritten: jeder Schritt gab den
        # Python-Schluessel ab und holte ihn zurueck - neben dem Fenster, das
        # ihn gerade brauchte.
        if _rein_genau(c):
            c.execute(
                "INSERT OR REPLACE INTO history "
                "(type_id,region,date,average,highest,lowest,volume,order_count) "
                "SELECT ?,?," + ",".join(
                    "json_extract(value,'$[%d]')" % i for i in range(6))
                + " FROM json_each(?) WHERE true",
                (type_id, region, json.dumps(zeilen)))
        else:
            c.executemany(
                "INSERT OR REPLACE INTO history "
                "(type_id,region,date,average,highest,lowest,volume,order_count) "
                "VALUES (?,?,?,?,?,?,?,?)",
                [(type_id, region) + z for z in zeilen])
        c.execute("INSERT OR REPLACE INTO history_meta(type_id,region,updated_at) "
                  "VALUES(?,?,?)", (type_id, region, time.time()))


# (emm1827) hier koennen Kommazahlen stehen - auch in den beiden Zaehlern,
# die sonst die Zeile-fuer-Zeile-Lesung ausloesten
_HISTORIE_KOMMA = ("average", "highest", "lowest", "volume", "order_count")


class Historie(list):
    """Die Tage einer Markthistorie, dazu `bis` = Tag des letzten Abrufs
    ("JJJJ-MM-TT" oder None). `market.fenster_nach_datum` zaehlt von dort
    zurueck (emm1671): eine 7 Tage alte Historie gegen ein Fenster bis HEUTE
    halbierte den Tagesumsatz (100 am Tag -> 50 im 14-Tage-Fenster)."""
    __slots__ = ("bis",)

    def __init__(self, zeilen=(), bis=None):
        super().__init__(zeilen)
        self.bis = bis


def _tag_utc(ts):
    import datetime as _dt
    try:
        return (_dt.datetime.fromtimestamp(float(ts), _dt.timezone.utc)
                .date().isoformat() if ts else None)
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def get_history(type_id: int, region: int = 10000002) -> list:
    with _conn() as c:
        _m = c.execute("SELECT updated_at FROM history_meta WHERE type_id=? "
                       "AND region=?", (type_id, region)).fetchone()
        return Historie(_zeilen(                                # emm1827
            c, "SELECT date,average,highest,lowest,volume,order_count "
            "FROM history WHERE type_id=? AND region=? ORDER BY date",
            (type_id, region), _HISTORIE_KOMMA),
            _tag_utc(_m["updated_at"]) if _m else None)


def historien_stand(type_ids, region: int = 10000002) -> dict:
    """{type_id: Zeitpunkt des letzten Abrufs} fuer DIESE Items (emm1780) -
    aendert er sich nicht, gilt eine gemerkte Rechnung aus der Historie
    weiter (`save_history` schreibt beides zusammen)."""
    ids = sorted({int(t) for t in (type_ids or ())})
    aus = {}
    with _conn() as c:
        for i in range(0, len(ids), 500):
            teil = ids[i:i + 500]
            for tid, ts in c.execute(
                    "SELECT type_id,updated_at FROM history_meta WHERE region=? "
                    "AND updated_at IS NOT NULL AND type_id IN (%s)"
                    % ",".join("?" * len(teil)), [region] + teil).fetchall():
                aus[int(tid)] = float(ts)
    return aus


def get_histories_ende(type_ids, region: int = 10000002, tage: int = 100) -> dict:
    """Wie `get_histories`, aber je Item nur die letzten `tage` ZEILEN
    (emm1780). Je Kalendertag gibt es hoechstens eine - die letzten `tage`
    Tage sind also sicher dabei."""
    ids = sorted({int(t) for t in (type_ids or ())})
    aus = {t: Historie() for t in ids}
    with _conn() as c:
        for tid, ts in historien_stand(ids, region).items():
            aus[tid].bis = _tag_utc(ts)
        for tid in ids:
            zl = _zeilen(                                       # emm1827
                c, "SELECT date,average,highest,lowest,volume,order_count "
                "FROM history WHERE type_id=? AND region=? "
                "ORDER BY date DESC LIMIT ?", (tid, region, int(tage)),
                _HISTORIE_KOMMA)
            aus[tid].extend(reversed(zl))
    return aus


def get_histories(type_ids, region: int = 10000002, ab: str = None) -> dict:
    """Wie get_history, aber fuer VIELE Items in wenigen Abfragen (emm336,
    offen seit der Ladezeit-Messung emm237: 1729 Einzelabfragen im Scan, je
    eine neue Verbindung). {type_id: [Zeilen nach Datum]} - Items ohne Zeilen
    stehen mit [] darin, genau wie get_history sie liefern wuerde.

    `ab` ("JJJJ-MM-TT", emm1657): nur Zeilen ab diesem Tag - fuer Rechnungen
    ueber ein festes Fenster. Beim Start wurden ueber eine Million Zeilen
    (Jahre) gelesen, gebraucht wurden 90 Tage."""
    ids = sorted({int(t) for t in (type_ids or ())})
    out = {t: Historie() for t in ids}
    _wo = " AND date>=?" if ab else ""
    _p = [str(ab)] if ab else []
    if not ids:
        return out
    with _conn() as c:
        for i in range(0, len(ids), 500):          # SQLite-Grenze fuer ?-Platzhalter
            teil = ids[i:i + 500]
            for r in c.execute(
                    "SELECT type_id,updated_at FROM history_meta WHERE region=? "
                    "AND type_id IN (%s)" % ",".join("?" * len(teil)),
                    [region] + teil):
                out[r["type_id"]].bis = _tag_utc(r["updated_at"])
            for d in _zeilen(                                   # emm1827
                    c, "SELECT type_id,date,average,highest,lowest,volume,"
                    "order_count FROM history WHERE region=? "
                    "AND type_id IN (%s)%s ORDER BY type_id,date"
                    % (",".join("?" * len(teil)), _wo),
                    [region] + teil + _p, _HISTORIE_KOMMA):
                out[d.pop("type_id")].append(d)
    return out


def markt_statistik(tage: int = 90) -> list:
    """RANKING DER REGIONEN aus der gespeicherten Preishistorie (emm894).

    Nutzer 10.11.2026: "ich habe jetzt viele verschiedene Tradehubs schon
    in denen ich einen Marktscann ausfuehren kann. koennen wir eine
    'Marktstatistik' ... die zeigt von allen Hubs: Volumen, verschiedene
    gehandelte Items, wieviel ISK gefossen ist? ... Es geht darum ich
    brauche ein ranking, von den Regionen wo ich handeln willl."

    KEIN EINZIGER ESI-ABRUF: die `history`-Tabelle traegt je Item, Region
    und Tag schon `volume`, `average` und `order_count`. Alles Gefragte
    ergibt sich durch Summieren.

    WAS DIE ZAHLEN EHRLICH SIND - und was nicht: die Historie liegt nur
    fuer Items vor, die MoMa schon einmal abgerufen hat (Scan, Portfolio,
    Bauplan). Das ist NICHT der gesamte Handel einer Region, sondern der
    Teil, den MoMa kennt. Darum kommt `items` mit zurueck: zwei Regionen
    sind nur vergleichbar, wenn aehnlich viele Items dahinterstehen. Die
    Oberflaeche muss das dazusagen, sonst liest sich eine schlecht
    gescannte Region als toter Markt.

    Rueckgabe je Region, nach ISK absteigend:
      {"region", "items", "volumen", "isk", "orders", "tage"}
    `volume > 0` haelt Tage OHNE Handel draussen - sie wuerden `tage`
    aufblaehen und einen Markt lebendiger aussehen lassen, als er ist.
    """
    _jo, _wo, _pa = _fenster_je_item(tage)               # emm1633
    with _conn() as c:
        rows = c.execute(
            "SELECT h.region AS region, "
            "       COUNT(DISTINCT h.type_id) AS items, "
            "       SUM(h.volume)             AS volumen, "
            "       SUM(h.volume * h.average) AS isk, "
            "       SUM(h.order_count)        AS orders, "
            "       MIN(?, COUNT(DISTINCT h.date)) AS tage "
            "FROM history h " + _jo + "WHERE " + _wo +
            "GROUP BY h.region", [max(1, int(tage))] + _pa).fetchall()
    aus = [{"region": int(r["region"]), "items": int(r["items"] or 0),
            "volumen": int(r["volumen"] or 0), "isk": float(r["isk"] or 0.0),
            "orders": int(r["orders"] or 0), "tage": int(r["tage"] or 0)}
           for r in rows]
    aus.sort(key=lambda x: x["isk"], reverse=True)
    return aus


def _fenster_je_item(tage):
    """DAS ZEITFENSTER ENDET BEIM LETZTEN ABRUF DES ITEMS (emm1633).

    Eine Region, die lange nicht gescannt wurde, hat ihre Historie nur bis
    dahin - geteilt wurde trotzdem durch volle 90 Tage: Paladin in Amarr
    4,5 statt 9,2 Stueck am Tag (Daten bis 31.10., heute 24.12.). Jetzt
    zaehlen die `tage` Tage VOR dem Abruf (`history_meta`). Ist der Abruf
    selbst aelter als das Fenster, bleibt es beim Fenster bis heute - ein
    halbes Jahr alter Handel ist keine Auskunft.
    -> (JOIN, WHERE, Parameter) fuer eine Abfrage mit `history h`."""
    import datetime as _dt
    t = max(1, int(tage))
    ab = _dt.date.today() - _dt.timedelta(days=t)
    frueh = (ab - _dt.timedelta(days=t)).isoformat()
    ab = ab.isoformat()
    return (" LEFT JOIN history_meta hm ON hm.type_id = h.type_id "
            "AND hm.region = h.region ",
            " h.date >= ? AND h.volume > 0 AND h.date >= CASE WHEN "
            "date(hm.updated_at, 'unixepoch') >= ? THEN "
            "date(hm.updated_at, 'unixepoch', ?) ELSE ? END ",
            [frueh, ab, f"-{t} days", ab])


def ort_top_gehandelt(source: str, region: int, tage: int = 90,
                      limit: int = 15) -> list:
    """DIE TOP-HANDELSWARE EINES ORTES (emm922, neu gewichtet emm923).

    Nutzer 14.11.2026: "mich interessiert hier einzig und alleine die Sell
    orders wieviel kaufen die Leute es muss eine sinnvolle Liste sein die
    einen kompromiss macht zwischen ISK Flow und Handelsvolumen."

    GEMESSEN (emm922 in seiner DB, Jita): nach ISK allein standen
    Leviathan Blueprint (0,1 Abschluesse/Tag) und zwei Fortizars (0/Tag)
    oben - teuer, aber kaum gehandelt. Nach Stueck allein gewinnen
    Minerale mit Millionen Stueck und duennen Margen.

    KOMPROMISS: Rangfolge = ISK-Umsatz x Zahl der Abschluesse (beides aus
    der Historie der Region, `tage` Tage). Das ist dieselbe Reihenfolge
    wie das geometrische Mittel der beiden, also beides gleich gewichtet:
    ein Item muss VIEL ISK bewegen UND OFT gehandelt werden. Nur Items mit
    Sell-Orders an diesem Ort (sell_qty > 0).

    GRENZE (ehrlich): die ESI-Historie trennt nicht, ob ein Abschluss eine
    Sell- oder eine Buy-Order bediente. Es gibt keine Quelle, die nur die
    Kaeufe aus Sell-Orders zaehlt.

    Rueckgabe [{type_id, menge, gehandelt, isk, abschluesse, sell_min}],
    Rang absteigend; `sell_min` = guenstigste Sell-Order an DIESEM Ort
    (Verkaufspreis der Gewinn-Spalte, emm924).
    """
    _jo, _wo, _pa = _fenster_je_item(tage)               # emm1633
    with _conn() as c:
        rows = c.execute(
            "SELECT s.type_id AS type_id, COALESCE(s.sell_qty,0) AS menge, "
            "       COALESCE(s.sell_min,0) AS sell_min, "
            "       h.vol AS gehandelt, h.isk AS isk, h.abs AS abschluesse "
            "FROM market_snapshot s JOIN ("
            "    SELECT h.type_id AS type_id, SUM(h.volume) AS vol, "
            "           SUM(h.volume * h.average) AS isk, "
            "           SUM(h.order_count) AS abs FROM history h " + _jo +
            "    WHERE h.region = ? AND " + _wo +
            "    GROUP BY h.type_id) h ON h.type_id = s.type_id "
            "WHERE s.source = ? AND COALESCE(s.sell_qty,0) > 0 "
            "ORDER BY h.isk * h.abs DESC LIMIT ?",
            [int(region)] + _pa
            + [str(source), max(1, int(limit))]).fetchall()
    return [{"type_id": int(r["type_id"]), "menge": int(r["menge"]),
             "gehandelt": int(r["gehandelt"] or 0),
             "isk": float(r["isk"] or 0.0),
             "abschluesse": int(r["abschluesse"] or 0),
             "sell_min": float(r["sell_min"] or 0.0)} for r in rows]


def item_handel(region: int, tids, tage: int = 90) -> dict:
    """{type_id: {"vol": Stueck, "abs": Abschluesse}} der Region ueber
    `tage` Tage (emm930, Doctrines: "Abschluesse/Tag + Stueck/Tag").
    Dieselbe Quelle wie Market Stats (`history`), nur fuer die genannten
    Items. Items ohne Historie fehlen im Ergebnis."""
    ids = sorted({int(x) for x in (tids or [])})
    if not ids:
        return {}
    _jo, _wo, _pa = _fenster_je_item(tage)               # emm1633
    out = {}
    with _conn() as c:
        for i in range(0, len(ids), 500):
            teil = ids[i:i + 500]
            for r in c.execute(
                    "SELECT h.type_id AS type_id, SUM(h.volume) AS vol, "
                    "       SUM(h.order_count) AS abs FROM history h " + _jo +
                    "WHERE h.region = ? AND " + _wo +
                    f"AND h.type_id IN ({','.join('?' * len(teil))}) "
                    "GROUP BY h.type_id", [int(region)] + _pa + teil):
                out[int(r["type_id"])] = {"vol": int(r["vol"] or 0),
                                          "abs": int(r["abs"] or 0)}
    return out


def region_top_items(region: int, tage: int = 90, limit: int = 15) -> list:
    """DIE ITEMS MIT DEM MEISTEN ISK-UMSATZ EINER REGION (emm921).

    Nutzer 14.11.2026: "ich muss wissen welche Items am meisten ISK
    abwerfen koennen, wenn ich diese dort handel" - "Also Handelsvolumen,
    isk flow". Die Liste "biggest positions in the order book" sagte nur,
    was im Buch LIEGT; hier steht, was wirklich GEHANDELT wurde.

    Dieselbe Quelle wie `markt_statistik` (die `history`-Tabelle, kein
    ESI-Abruf), nur je Item statt je Region: Summe Stueck und Summe
    Stueck x Tagesdurchschnitt ueber die letzten `tage` Tage. Es gilt
    dieselbe Einschraenkung: nur Items, deren Historie MoMa kennt.

    Rueckgabe [{type_id, volumen, isk, tage}], ISK absteigend; `tage` =
    Tage mit Handel.
    """
    _jo, _wo, _pa = _fenster_je_item(tage)               # emm1633
    with _conn() as c:
        rows = c.execute(
            "SELECT h.type_id AS type_id, SUM(h.volume) AS volumen, "
            "       SUM(h.volume * h.average) AS isk, "
            "       COUNT(DISTINCT h.date) AS tage "
            "FROM history h " + _jo + "WHERE h.region = ? AND " + _wo +
            "GROUP BY h.type_id ORDER BY isk DESC LIMIT ?",
            [int(region)] + _pa + [max(1, int(limit))]).fetchall()
    return [{"type_id": int(r["type_id"]), "volumen": int(r["volumen"] or 0),
             "isk": float(r["isk"] or 0.0), "tage": int(r["tage"] or 0)}
            for r in rows]


def snapshot_statistik() -> list:
    """WAS IN JEDEM GESCANNTEN ORT GERADE IM BUCH STEHT (emm894).

    Fuer eine SPIELERSTRUKTUR gibt es keine Historie - `/markets/{region}/
    history/` kennt nur Regionen. Ueber eine Keepstar laesst sich darum
    kein gehandeltes Volumen sagen, nur was ihr Orderbuch beim letzten
    Scan hergab. Genau das steht hier, GETRENNT von den Regionszahlen,
    damit niemand das eine fuer das andere haelt.

    Rueckgabe je Quelle (`hub:<region>` / `struct:<id>`), nach Buchwert
    absteigend: {"source", "items", "sell_wert", "buy_wert", "orders",
    "alter"}.
    """
    with _conn() as c:
        rows = c.execute(
            "SELECT source, "
            "       COUNT(*)                        AS items, "
            "       SUM(COALESCE(sell_qty,0) * COALESCE(sell_min,0)) "
            "                                       AS sell_wert, "
            "       SUM(COALESCE(buy_qty,0) * COALESCE(buy_max,0)) "
            "                                       AS buy_wert, "
            "       SUM(COALESCE(sell_orders,0) + COALESCE(buy_orders,0)) "
            "                                       AS orders, "
            "       MAX(updated_at)                 AS stand "
            "FROM market_snapshot GROUP BY source").fetchall()
    jetzt = time.time()
    aus = [{"source": str(r["source"] or ""), "items": int(r["items"] or 0),
            "sell_wert": float(r["sell_wert"] or 0.0),
            "buy_wert": float(r["buy_wert"] or 0.0),
            "orders": int(r["orders"] or 0),
            "alter": (jetzt - float(r["stand"])) if r["stand"] else None}
           for r in rows]
    aus.sort(key=lambda x: x["sell_wert"] + x["buy_wert"], reverse=True)
    return aus


def ort_top_items(source: str, nach: str = "wert", limit: int = 15) -> list:
    """DIE GROESSTEN POSTEN IM ORDERBUCH EINES ORTES (emm896).

    Nutzer 11.11.2026: "die strukturen haben dann nochmal ein dropdown
    wo man die Highest volume und ISK Value Items der Struktren sieht".

    WAS DIESE ZAHLEN SIND - und der Name muss es sagen: das ist, was
    dort im BUCH LIEGT, nicht was gehandelt wurde. Fuer eine
    Spielerstruktur fuehrt ESI keine Handelshistorie, es gibt also gar
    keine andere Zahl. "Menge" ist die Stueckzahl aller Verkaufs-Orders,
    "Wert" dieselbe Menge mal dem guenstigsten Preis.

    `nach`: "wert" (Menge x Preis) oder "menge" (reine Stueckzahl).
    Rueckgabe [{type_id, menge, preis, wert}], groesste zuerst.
    """
    _sp = ("COALESCE(sell_qty,0) * COALESCE(sell_min,0)"
           if nach != "menge" else "COALESCE(sell_qty,0)")
    with _conn() as c:
        rows = c.execute(
            "SELECT type_id, COALESCE(sell_qty,0) AS menge, "
            "       COALESCE(sell_min,0) AS preis "
            "FROM market_snapshot "
            "WHERE source=? AND COALESCE(sell_qty,0) > 0 "
            f"ORDER BY {_sp} DESC LIMIT ?",
            (str(source), max(1, int(limit)))).fetchall()
    return [{"type_id": int(r["type_id"]), "menge": int(r["menge"]),
             "preis": float(r["preis"]),
             "wert": int(r["menge"]) * float(r["preis"])} for r in rows]


def fresh_history_type_ids(region: int = 10000002, max_age_h: float = 24) -> set:
    """Alle type_ids dieser Region, deren Preishistorie FRISCH im Cache liegt
    (Zeitstempel jünger als max_age_h UND tatsächlich Zeilen vorhanden).

    Zweck: der Scanner darf gecachte Kandidaten beliebig mitanalysieren - sie
    kosten keinen einzigen ESI-Abruf, nur einen DB-Lesevorgang. Dafür muss er
    VOR der Kandidatenauswahl wissen, welche das sind, und zwar in EINER
    Abfrage statt 13.000 Einzel-Checks (scanner.history_cached pro Item).

    Bewusst identisch zur "kein Abruf nötig"-Bedingung in
    scanner.history_cached: Zeilen vorhanden + Alter <= max_age_h. Der dortige
    Sonderfall "Zeitstempel, aber KEINE Zeilen" (fehlgeschlagener/leerer Abruf,
    Wiederholung nach 1 h) bleibt bewusst draußen - solche Items haben keine
    Historie zu analysieren und gehören ins Abruf-Budget, nicht in den
    Gratis-Topf."""
    cutoff = time.time() - max_age_h * 3600
    with _conn() as c:
        rows = c.execute(
            "SELECT m.type_id FROM history_meta m "
            "WHERE m.region=? AND m.updated_at IS NOT NULL AND m.updated_at>=? "
            "  AND EXISTS (SELECT 1 FROM history h "
            "              WHERE h.type_id=m.type_id AND h.region=m.region)",
            (region, cutoff)).fetchall()
    return {r["type_id"] for r in rows}


def history_alter_map(region: int = 10000002) -> dict:
    """{type_id: Zeitpunkt des letzten Historien-Abrufs} dieser Region -
    EINE Abfrage statt einer je Item (emm1348, `scanner.abruf_mischen`:
    was am laengsten nicht dran war, kommt zuerst). Ein Item ohne Eintrag
    wurde nie abgerufen."""
    with _conn() as c:
        return {int(r["type_id"]): float(r["updated_at"]) for r in c.execute(
            "SELECT type_id, updated_at FROM history_meta "
            "WHERE region=? AND updated_at IS NOT NULL", (region,))}


def history_age_seconds(type_id: int, region: int = 10000002):
    import time
    with _conn() as c:
        row = c.execute("SELECT updated_at FROM history_meta WHERE type_id=? AND region=?",
                        (type_id, region)).fetchone()
    if not row or not row["updated_at"]:
        return None
    return time.time() - row["updated_at"]


def touch_history(type_id: int, region: int = 10000002) -> None:
    """Record a *failed* history fetch so it isn't retried on every run. The
    timestamp is backdated so the item gets another chance in ~4 hours (with the
    usual 24h cache window), instead of hammering ESI every single scan."""
    import time
    with _conn() as c:
        c.execute("INSERT OR REPLACE INTO history_meta(type_id,region,updated_at) "
                  "VALUES(?,?,?)", (type_id, region, time.time() - 20 * 3600))


def mark_history_tot(type_id: int, region: int = 10000002) -> None:
    """ESI ANTWORTETE MIT 404: DIESE type_id GIBT ES NICHT MEHR (emm899).

    Anders als `touch_history` (vorruebergehender Fehlschlag, bald wieder
    versuchen) haelt das den Fall dauerhaft fest. Siehe `esi.UnknownType`
    fuer den Beleg aus `werkzeuge/pruefe_historie.py`.
    """
    import time
    with _conn() as c:
        c.execute("INSERT OR REPLACE INTO history_tot(type_id,region,seit) "
                  "VALUES(?,?,?)", (type_id, region, time.time()))


def history_ist_tot(type_id: int, region: int = 10000002) -> bool:
    """Steht diese type_id als 404 vermerkt? (emm899)"""
    with _conn() as c:
        row = c.execute("SELECT 1 FROM history_tot WHERE type_id=? AND region=?",
                        (type_id, region)).fetchone()
    return bool(row)


def history_tot_ids(region: int = 10000002) -> set:
    """ALLE 404-Vermerke in EINER Abfrage (emm899).

    Fuer Stellen, die viele Items auf einmal pruefen - `history_ist_tot`
    je Item waere derselbe Fehler, den emm336/emm878 schon einmal gekostet
    haben (eine neue Verbindung je Item).
    """
    with _conn() as c:
        return {int(r["type_id"]) for r in c.execute(
            "SELECT type_id FROM history_tot WHERE region=?", (region,))}


# ---- region-trading favourites ---------------------------------------------
def _tx_spalten_nachruesten() -> None:
    """`tx_backfill_done`: ist das Rueckwaertsblättern bis ans Ende der
    ESI-Retention EINMAL durchgelaufen? (Sitzung 17)"""
    with _conn() as c:
        cols = [r[1] for r in c.execute("PRAGMA table_info(characters)").fetchall()]
        if cols and "tx_backfill_done" not in cols:
            c.execute("ALTER TABLE characters ADD COLUMN "
                      "tx_backfill_done INTEGER DEFAULT 0")
        # `linked_at` (emm1311): wann der Charakter ZULETZT (neu) verknuepft
        # wurde. Leer bei allen, die vor dieser Fassung verknuepft wurden.
        if cols and "linked_at" not in cols:
            c.execute("ALTER TABLE characters ADD COLUMN linked_at REAL")


def oldest_transaction_id(character_id: int):
    """Kleinste gespeicherte transaction_id - Ansatzpunkt, um NOCH AELTERE
    Eintraege nachzuholen (Sitzung 17)."""
    with _conn() as c:
        row = c.execute("SELECT MIN(transaction_id) m FROM transactions "
                        "WHERE character_id=?", (character_id,)).fetchone()
    return row["m"] if row and row["m"] else None


def tx_backfill_done(character_id: int) -> bool:
    _tx_spalten_nachruesten()
    with _conn() as c:
        row = c.execute("SELECT tx_backfill_done d FROM characters "
                        "WHERE character_id=?", (character_id,)).fetchone()
    return bool(row and row["d"])


def set_tx_backfill_done(character_id: int) -> None:
    _tx_spalten_nachruesten()
    with _conn() as c:
        c.execute("UPDATE characters SET tx_backfill_done=1 WHERE character_id=?",
                  (character_id,))


def verkaeufe_seit(marke):
    """({(transaction_id, character_id)}, neue Marke) - Verkaeufe, die seit
    `marke` GESPEICHERT wurden (emm1717, "Gewinn seit dem letzten Start").

    Die Marke ist die Zeilennummer, nicht Datum oder transaction_id: EVE
    liefert einen Verkauf bis zu einer Stunde spaeter, und je Charakter zu
    einer anderen Zeit - nach Datum fehlte er dann. Ein Charakter ohne Zeile
    vor der Marke ist NEU verknuepft: seine alten Verkaeufe sind keine
    Neuigkeit. Eigenbedarf zaehlt nicht. `marke` None = nur die neue Marke."""
    init_eigenbedarf()
    with _conn() as c:
        oben = int(c.execute("SELECT MAX(rowid) m FROM transactions")
                   .fetchone()["m"] or 0)
        if marke is None:
            return set(), oben
        m = min(int(marke), oben)
        alt = {r["character_id"] for r in c.execute(
            "SELECT DISTINCT character_id FROM transactions WHERE rowid<=?",
            (m,))}
        neu = {(r["transaction_id"], r["character_id"]) for r in c.execute(
            "SELECT t.transaction_id, t.character_id FROM transactions t"
            + _EIGEN_JOIN + " WHERE t.rowid>? AND t.is_buy=0 "
            "AND e.transaction_id IS NULL", (m,))
            if r["character_id"] in alt}
    return neu, oben


def newest_transaction_id(character_id: int):
    """Höchste gespeicherte transaction_id dieses Charakters (oder None) -
    Stopp-Marke fürs Rückwärtsblättern beim ESI-Abruf (Lücke schließen,
    statt blind alle ~30 Tage Retention neu zu ziehen)."""
    with _conn() as c:
        row = c.execute("SELECT MAX(transaction_id) m FROM transactions "
                        "WHERE character_id=?", (character_id,)).fetchone()
    return row["m"] if row and row["m"] else None


def init_journal():
    """Gebühren-Einträge aus dem Wallet-Journal (brokers_fee/transaction_tax).
    Akkumuliert wie die Transaktionen: ESI liefert nur ~30 Tage zurück, die DB
    behält alles ab Einführung. PK (journal_id, character_id) dedupliziert."""
    with _conn() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS wallet_journal (
            journal_id INTEGER NOT NULL,
            character_id INTEGER NOT NULL,
            date TEXT,
            ref_type TEXT,
            amount REAL,
            PRIMARY KEY (journal_id, character_id))""")
        c.execute("""CREATE INDEX IF NOT EXISTS idx_journal_char_date
                     ON wallet_journal (character_id, date)""")


def save_journal(character_id: int, entries) -> None:
    init_journal()
    with _conn() as c:
        c.executemany(
            "INSERT OR IGNORE INTO wallet_journal VALUES (?,?,?,?,?)",
            [(e["journal_id"], character_id, e.get("date"), e.get("ref_type"),
              float(e.get("amount") or 0.0))
             for e in entries if e.get("journal_id")])


def doctrine_verlauf_umbenennen(alt, neu) -> None:
    """Der Deckungs-Verlauf zieht beim Umbenennen einer Doctrine mit
    (emm936) - sonst finge die Kurve unter dem neuen Namen bei null an."""
    with _conn() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS doctrine_verlauf (
            doctrine TEXT, hub TEXT, ts REAL, pct REAL,
            fits INTEGER, ziel INTEGER)""")
        c.execute("UPDATE doctrine_verlauf SET doctrine=? WHERE doctrine=?",
                  (str(neu), str(alt)))


def doctrine_verlauf_merken(eintraege) -> None:
    """Deckung je Doctrine bei einem "Fetch market" merken (emm933, Nutzer
    14.11.2026: Idee "Deckungs-Verlauf" - "ja"). `eintraege` =
    [(doctrine, hub, ts, pct, fits, ziel)]. Eigene Tabelle, NICHT
    settings.json (waechst mit jedem Abruf)."""
    with _conn() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS doctrine_verlauf (
            doctrine TEXT, hub TEXT, ts REAL, pct REAL,
            fits INTEGER, ziel INTEGER)""")
        c.executemany("INSERT INTO doctrine_verlauf VALUES (?,?,?,?,?,?)",
                      [(str(d), str(h), float(ts), float(p), int(f), int(z))
                       for d, h, ts, p, f, z in (eintraege or [])])


def doctrine_verlauf(doctrine: str, hub: str, limit: int = 60) -> list:
    """[(ts, pct)] einer Doctrine an einem Hub, ALT -> NEU, hoechstens die
    letzten `limit` Abrufe (emm933)."""
    with _conn() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS doctrine_verlauf (
            doctrine TEXT, hub TEXT, ts REAL, pct REAL,
            fits INTEGER, ziel INTEGER)""")
        rows = c.execute(
            "SELECT ts, pct FROM doctrine_verlauf WHERE doctrine=? AND hub=? "
            "ORDER BY ts DESC LIMIT ?",
            (str(doctrine), str(hub), max(1, int(limit)))).fetchall()
    return [(float(r[0]), float(r[1])) for r in reversed(rows)]


def order_issued_bekannt() -> dict:
    """{order_id: `issued`, wie es die Intervall-Uhr des Order update
    zuletzt gemerkt hat} (emm1334) - fuer den Mengen-Abgleich: ist dieses
    Datum AELTER als das heutige `issued` der Order, liegt es naeher an
    ihrem Einstellen (EVE setzt `issued` bei jeder Preisaenderung neu)."""
    with _conn() as c:
        rows = _zeilen(c, "SELECT order_id, last_issued FROM order_intervall "
                          "WHERE last_issued IS NOT NULL")
    return {int(r["order_id"]): r["last_issued"] for r in rows
            if r["last_issued"]}


def init_order_erst_issued():
    with _conn() as c:
        c.execute(
            """CREATE TABLE IF NOT EXISTS order_erst_issued (
                   order_id  INTEGER PRIMARY KEY,
                   issued    TEXT,
                   ts        REAL)""")


ORDER_ERST_ISSUED_TAGE = 400


def order_erst_issued_alle() -> dict:
    """{order_id: das AELTESTE `issued`, das je fuer diese Order gesehen
    wurde} (emm1336) - der Bezugspunkt des Mengen-Abgleichs Order <->
    Kauf. Gemerkt wird NUR dieses Datum, keine Entscheidung (siehe
    `market.order_bezugsdaten`)."""
    init_order_erst_issued()
    with _conn() as c:
        rows = _zeilen(c, "SELECT order_id, issued FROM order_erst_issued")
    return {int(r["order_id"]): r["issued"] for r in rows if r["issued"]}


def order_erst_issued_merken(daten, ts=None) -> int:
    """Das erste Datum je Order merken - ein AELTERES ersetzt das
    gemerkte, ein juengeres nie. Was laenger als ORDER_ERST_ISSUED_TAGE
    nicht mehr beruehrt wurde, wird aufgeraeumt. -> Anzahl geschriebener."""
    if not daten:
        return 0
    init_order_erst_issued()
    import time as _t
    _jetzt = float(ts if ts is not None else _t.time())
    n = 0
    with _conn() as c:
        c.execute("DELETE FROM order_erst_issued WHERE ts < ?",
                  (_jetzt - ORDER_ERST_ISSUED_TAGE * 86400.0,))
        for _oid, _iso in daten.items():
            try:
                _z = (int(_oid), str(_iso), _jetzt)
            except (TypeError, ValueError):
                continue
            if not _z[1]:
                continue
            n += c.execute(
                "INSERT INTO order_erst_issued (order_id, issued, ts) "
                "VALUES (?,?,?) ON CONFLICT(order_id) DO UPDATE SET "
                "issued=excluded.issued, ts=excluded.ts "
                "WHERE excluded.issued < order_erst_issued.issued",
                _z).rowcount
    return n


def order_erst_issued_loeschen(order_ids) -> int:
    """Gemerkte erste Daten einzelner Orders vergessen. -> Anzahl."""
    _ids = [int(_i) for _i in (order_ids or [])]
    if not _ids:
        return 0
    init_order_erst_issued()
    with _conn() as c:
        return sum(c.execute("DELETE FROM order_erst_issued WHERE "
                             "order_id=?", (_i,)).rowcount for _i in _ids)


def sell_orders_seit(seit_iso: str) -> list:
    """Die eigenen SELL-Orders (offen UND geschlossen) ab `seit_iso`
    (emm1336), Felder wie `offene_sell_orders` - als MITBEWERBER im
    Mengen-Abgleich: eine inzwischen verkaufte Order hat ihren Kauf
    behalten; verschwaende sie aus der Rechnung, bekaeme die naechste
    gleich grosse Order deren Kauf zugeordnet."""
    init_order_history()
    with _conn() as c:
        return _zeilen(
            c, "SELECT order_id, character_id, type_id, location_id, price, "
            "issued, volume_total, volume_remain, is_buy_order, state "
            "FROM order_history WHERE is_buy_order=0 AND issued>=?",
            (str(seit_iso),),
            ("price",))


def offene_sell_orders() -> list:
    """Die eigenen OFFENEN Sell-Orders aller Charaktere (emm1326):
    [{"order_id", "character_id", "type_id", "location_id", "price",
    "issued", "volume_total", "volume_remain", "is_buy_order"}] - fuer den
    Mengen-Abgleich Order <-> Kauf (`market.order_kauf_abgleich`)."""
    init_order_history()
    with _conn() as c:
        return _zeilen(
            c, "SELECT order_id, character_id, type_id, location_id, price, "
            "issued, volume_total, volume_remain, is_buy_order "
            "FROM order_history WHERE state='open' AND is_buy_order=0", (),
            ("price",))


def kauf_orders_seit(seit_iso: str) -> list:
    """Die eigenen KAUF-Orders (offen und geschlossen) ab `seit_iso`
    (emm1326): [{"character_id", "type_id", "location_id", "price",
    "issued", "volume_total", "volume_remain"}] - fuer die Broker Fee, die
    der Kaeufer auf seine Kauf-Order gezahlt hat
    (`market.kaufgebuehr_je_order`; `volume_remain` seit emm1336: nur die
    gefuellten Stueck tragen die Gebuehr)."""
    init_order_history()
    with _conn() as c:
        return _zeilen(
            c, "SELECT order_id, character_id, type_id, location_id, price, issued, "
            "volume_total, volume_remain, state FROM order_history WHERE is_buy_order=1 "
            "AND issued>=?", (str(seit_iso),),
            ("price",))


def kauf_orders_mit_dauer() -> list:
    """ALLE eigenen Kauf-Orders samt `duration` und der Summe der bekannten
    Aenderungsgebuehren `change_fees` (emm1542) - fuer die Kaufgebuehr im
    Einkaufspreis (`market.kaufgebuehr_je_kauf`). `duration` 0 = Sofortkauf
    (keine Broker Fee), > 0 = echte Kauf-Order. `change_fees` ist
    `order_mod_counts.gebuehr_summe` (None, wenn die Order dort fehlt)."""
    init_order_history()
    _migrate_order_mod_counts()         # emm1547: `wallet_summe` muss da sein
    with _conn() as c:
        return _zeilen(
            c, "SELECT o.order_id, o.character_id, o.type_id, o.location_id, "
            "o.price, o.issued, o.duration, o.volume_total, o.volume_remain, "
            # (emm1547) die hoehere der beiden Summen: nach der Formel
            # gezaehlt oder im Wallet belegt
            "o.state, MAX(COALESCE(m.gebuehr_summe, 0), "
            "COALESCE(m.wallet_summe, 0)) AS change_fees "
            "FROM order_history o LEFT JOIN order_mod_counts m "
            "ON m.order_id=o.order_id WHERE o.is_buy_order=1", (),
            ("price", "change_fees",))


def verkauf_orders_mit_wallet() -> list:
    """ALLE eigenen Sell-Orders samt der im WALLET belegten Summe ihrer
    Aenderungsgebuehren (`wallet_summe`, `wallet_issued`, emm1599) - fuer
    `market.verkauf_aenderungen`. Die Formel-Summe (`gebuehr_summe`) bleibt
    bewusst draussen: im Gewinn zaehlt nur Gezahltes."""
    init_order_history()
    _migrate_order_mod_counts()
    with _conn() as c:
        return _zeilen(
            c, "SELECT o.order_id, o.character_id, o.type_id, o.location_id, "
            "o.price, o.issued, o.volume_total, "
            "COALESCE(m.wallet_summe, 0) AS wallet_summe, m.wallet_issued "
            "FROM order_history o LEFT JOIN order_mod_counts m "
            "ON m.order_id=o.order_id "
            "WHERE o.is_buy_order=0 AND o.duration>0", (),
            ("price", "wallet_summe",))


def journal_siegel():
    """Aendert sich, sobald eine Wallet-Buchung dazukommt oder geht
    (emm1827) - daran haengt, was sich das Fenster daraus gemerkt hat."""
    init_journal()
    with _conn() as c:
        return (config.db_path(),) + tuple(c.execute(
            "SELECT COUNT(*), MAX(rowid) FROM wallet_journal").fetchone())


def gebuehr_buchungen_seit(seit_iso: str) -> list:
    """Wallet-Buchungen `brokers_fee` UND `scc_surcharge` ab `seit_iso`
    (emm1553): [{"character_id", "date", "ref_type", "amount"}] - fuer
    `market.buchungen_mit_scc`. Die Ableitung der Struktur-Gebuehr will NUR
    den Anteil des Besitzers (`_gebuehr_buchungen(..., roh=True)`)."""
    init_journal()
    with _conn() as c:
        return _zeilen(
            c, "SELECT character_id, date, ref_type, amount FROM wallet_journal "
            "WHERE ref_type IN ('brokers_fee', 'scc_surcharge') AND date>=?",
            (str(seit_iso),),
            ("amount",))


def verkauf_eingestellt_seit(ts) -> dict:
    """{type_id: Stueck} der eigenen Sell-Orders, die seit `ts` (Epoche)
    eingestellt oder geaendert wurden (emm1583) - Ware, die den Hangar
    Richtung Markt verlassen hat. Eine nur im Preis geaenderte Order zaehlt
    mit: dann haelt die Uebergabe-Frist eher zu wenig (Regel 3)."""
    import datetime as _dt
    if not ts:
        return {}
    init_order_history()
    ab = _dt.datetime.fromtimestamp(
        float(ts), _dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with _conn() as c:
        return {int(r[0]): int(r[1] or 0) for r in c.execute(
            "SELECT type_id, SUM(volume_total) FROM order_history "
            "WHERE is_buy_order=0 AND issued>=? GROUP BY type_id", (ab,))
            if r[0]}


def scc_ab_je_char() -> dict:
    """{character_id: Datum der ersten gespeicherten `scc_surcharge`-Buchung}
    (emm1582) - davor kennt Eve MoMa von einer Struktur-Order nur den Anteil
    des Besitzers (s. `market.scc_unbekannt`)."""
    init_journal()
    with _conn() as c:
        return {int(r[0]): r[1] for r in c.execute(
            "SELECT character_id, MIN(date) FROM wallet_journal "
            "WHERE ref_type='scc_surcharge' GROUP BY character_id")}


def orders_je_sekunde(seit_iso: str) -> list:
    """Alle eigenen echten Orders (offen UND geschlossen, `duration` > 0) ab
    `seit_iso` als [{"character_id", "issued"}] (emm1551) - damit
    `market.aenderung_aus_wallet` sieht, ob eine Order ihre Sekunde mit
    anderen teilt, die laengst verkauft sind (gemeinsam eingestellt, EINE
    Buchung)."""
    init_order_history()
    with _conn() as c:
        return _zeilen(
            c, "SELECT character_id, issued FROM order_history "
            "WHERE duration>0 AND issued>=?", (str(seit_iso),))


def kauf_orders_fuer_liste(seit_iso: str) -> list:
    """Die eigenen KAUF-Orders fuer die Plan-Einkaufsliste (emm1411): alle
    OFFENEN (egal wie alt - eine von Hand zugeordnete Order kann Wochen alt
    sein) und alle seit `seit_iso` ausgestellten samt Zustand
    ("open", "weg", "cancelled", "expired"). Zeilen wie `kauf_orders_seit`."""
    init_order_history()
    with _conn() as c:
        return _zeilen(
            c, "SELECT order_id, character_id, type_id, location_id, price, issued, "
            "volume_total, volume_remain, state FROM order_history WHERE is_buy_order=1 "
            "AND (state='open' OR issued>=?)", (str(seit_iso),),
            ("price",))


def max_kauf_order_id() -> int:
    """Die hoechste bekannte Kauf-Order-Nummer (emm1411) - ein Klick in der
    Shopping list merkt sie sich: was danach mit hoeherer Nummer auftaucht,
    ist NEU (`issued` taugt dafuer nicht, EVE setzt es bei jeder
    Preisaenderung neu). 0 = keine bekannt."""
    init_order_history()
    with _conn() as c:
        row = c.execute("SELECT MAX(order_id) AS m FROM order_history "
                        "WHERE is_buy_order=1").fetchone()
    return int(row["m"] or 0) if row else 0


def orders_seit(seit_iso: str) -> list:
    """Eigene Orders (offen und geschlossen), die ab `seit_iso` eingestellt
    oder zuletzt geaendert wurden (emm1324): [{"character_id",
    "location_id", "price", "issued", "volume_total"}]."""
    init_order_history()
    with _conn() as c:
        return _zeilen(
            c, "SELECT character_id, location_id, price, issued, volume_total "
            "FROM order_history WHERE issued>=?", (str(seit_iso),),
            ("price",))


def init_order_history():
    """Eigene Market-Orders, offen UND geschlossen (Funfact, emm570).

    ESI liefert geschlossene Orders nur rund 90 Tage zurueck (UNGEPRUEFT);
    Eve MoMa sammelt sie deshalb ab 1.1.5 dauerhaft, wie die Transaktionen.
    PK order_id: derselbe Auftrag kommt erst offen und spaeter in der
    Historie - der juengere Stand gewinnt (INSERT OR REPLACE), auch der
    juengere Preis. `order_history_stand` merkt je Charakter den ERSTEN
    Abruf: davor kennt Eve MoMa die Orders nur ab 90 Tagen vor diesem Tag."""
    with _conn() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS order_history (
            order_id INTEGER PRIMARY KEY,
            character_id INTEGER NOT NULL,
            type_id INTEGER,
            location_id INTEGER,
            is_buy_order INTEGER,
            price REAL,
            issued TEXT,
            duration INTEGER,
            volume_total INTEGER,
            volume_remain INTEGER,
            state TEXT)""")
        # REICHWEITE EIGENER KAUF-ORDERS (emm1473), eigene Tabelle statt einer
        # Spalte: `order_history` wird ohne Spaltennamen beschrieben.
        c.execute("""CREATE TABLE IF NOT EXISTS order_reichweite (
            order_id INTEGER PRIMARY KEY, reichweite TEXT)""")
        c.execute("""CREATE INDEX IF NOT EXISTS idx_orderhist_item
                     ON order_history (type_id)""")
        c.execute("""CREATE INDEX IF NOT EXISTS idx_orderhist_char
                     ON order_history (character_id, type_id)""")
        c.execute("""CREATE TABLE IF NOT EXISTS order_history_stand (
            character_id INTEGER PRIMARY KEY,
            erster_abruf TEXT)""")
        # LETZTER ABRUF (emm825): fuer die Frage "liegt davon noch etwas im
        # Verkauf?" ist nicht nur die Menge wichtig, sondern WIE ALT sie
        # ist - eine 0 kann "alles verkauft" heissen oder "seit zwei Tagen
        # nicht nachgesehen". Alte Datenbanken bekommen die Spalte hier
        # nachtraeglich (Muster wie _migrate_order_mod_counts).
        _cols = [r[1] for r in
                 c.execute("PRAGMA table_info(order_history_stand)").fetchall()]
        if _cols and "letzter_abruf" not in _cols:
            c.execute("ALTER TABLE order_history_stand "
                      "ADD COLUMN letzter_abruf TEXT")
        # WANN WURDE DIESE ORDER ERLEDIGT (emm884)? Eigene Tabelle, nicht
        # eine Spalte in `order_history`: dort schreibt
        # `INSERT OR REPLACE` die ganze Zeile neu, und der Zeitstempel
        # waere bei jedem Abruf wieder weg.
        c.execute("""CREATE TABLE IF NOT EXISTS order_erledigt (
            order_id INTEGER PRIMARY KEY,
            ts       REAL)""")


# Wie lange ein erledigter Auftrag ueberhaupt aufgehoben wird - weit
# ueber jedem einstellbaren Nachleuchten, damit die Einstellung frei
# bleibt (emm884).
_ERLEDIGT_VERGESSEN_S = 120 * 86400


def _ts_aus_iso884(iso_text):
    """ISO-Zeitstempel -> Epochensekunde; ohne/unlesbar -> jetzt."""
    import time as _t884
    _v = _iso_ts(iso_text) if iso_text else None
    return float(_v) if _v else _t884.time()


def kuerzlich_erledigte_orders(max_alter_s, now: float = None,
                               character_ids=None) -> list:
    """Orders, die INNERHALB der letzten `max_alter_s` Sekunden von
    offen auf erledigt gewechselt sind (emm884).

    Community-Wunsch (Spaceballs 2, Discord 09.11.2026): "Could you
    maybe keep the item listed on that page on the bottom of the page
    with the status text BOUGHT for few days. And similar behavior in
    sell orders with status text SOLD. ... because I could keep on
    buying/selling the same item without having to check other lists."

    `art` sagt, WAS geschehen ist, und unterscheidet sauber:
      * "erfuellt" - die Order ist aus den offenen verschwunden, ohne in
        der ESI-Historie aufzutauchen. Das IST der Verkauf bzw. Kauf:
        ESI listet unter /orders/history/ nur abgelaufene und
        stornierte Auftraege (siehe `save_orders`).
      * "abgelaufen" / "storniert" - so hat ESI sie selbst gemeldet.
        AUSNAHME (emm927): "expired" mit volume_remain 0 ist ausverkauft,
        also ebenfalls "erfuellt" - so meldet ESI leer verkaufte Orders.
    Ein Pauschal-"SOLD" waere hier falsch und wuerde einen Verkauf
    behaupten, den es nie gab (Regel 1)."""
    import time as _t884
    now = _t884.time() if now is None else float(now)
    grenze = now - float(max_alter_s or 0)
    if max_alter_s is None or float(max_alter_s) <= 0:
        return []
    _wo, _par = "", [grenze]
    if character_ids:
        _cids = [int(x) for x in character_ids]
        _wo = f" AND h.character_id IN ({','.join('?' * len(_cids))})"
        _par += _cids
    init_order_history()
    _ART = {"weg": "erfuellt", "expired": "abgelaufen",
            "cancelled": "storniert"}
    out = []
    with _conn() as c:
        c.execute("DELETE FROM order_erledigt WHERE ts < ?",
                  (now - _ERLEDIGT_VERGESSEN_S,))
        for r in c.execute(
                "SELECT h.order_id, h.character_id, h.type_id, "
                "h.is_buy_order, h.price, h.volume_total, h.volume_remain, "
                "h.state, h.location_id, e.ts "
                "FROM order_erledigt e JOIN order_history h "
                "  ON h.order_id = e.order_id "
                "WHERE e.ts >= ?" + _wo + " ORDER BY e.ts DESC", _par):
            out.append({
                "order_id": r[0], "character_id": r[1], "type_id": r[2],
                "is_buy": bool(r[3]), "price": float(r[4] or 0.0),
                "volume_total": r[5], "volume_remain": r[6],
                "state": r[7], "location_id": r[8], "ts": float(r[9] or 0.0),
                # AUSVERKAUFT IST NICHT ABGELAUFEN (emm927, Nutzer
                # 14.11.2026: "ich habe keine abgelaufenen Orders mit diesem
                # Charakter"). ESI meldet eine leer verkaufte Order in der
                # Historie als state "expired" mit volume_remain 0 -
                # gemessen in seiner DB: alle "EXPIRED"-Zeilen Restmenge 0,
                # erst Tage alt bei 90 Tagen Laufzeit; die einzige echte
                # Ablaufung (90 Tage um) hatte Restmenge 1.
                "art": ("erfuellt" if str(r[7] or "") == "expired"
                        and r[6] is not None and int(r[6]) == 0
                        else _ART.get(str(r[7] or ""), "beendet")),
                "alter_s": max(0.0, now - float(r[9] or 0.0))})
    return out


def kauf_reichweite_am_ort(location_id):
    """MIT WELCHER REICHWEITE KAUFT DER NUTZER AN DIESEM ORT? (emm1473) Die
    haeufigste unter seinen OFFENEN Kauf-Orders dort; bei Gleichstand die
    groessere. None, wenn er dort keine hat - dann wird nichts geraten."""
    def weite(rg):
        return {"station": -1, "solarsystem": 0, "region": 999}.get(
            rg, int(rg) if str(rg).isdigit() else -2)
    try:
        init_order_history()
        with _conn() as c:
            zeilen = [(r["rg"], int(r["n"])) for r in c.execute(
                "SELECT w.reichweite AS rg, COUNT(*) AS n FROM order_history h "
                "JOIN order_reichweite w ON w.order_id=h.order_id "
                "WHERE h.location_id=? AND h.is_buy_order=1 AND h.state='open' "
                "GROUP BY w.reichweite", (int(location_id),))]
    except (sqlite3.Error, TypeError, ValueError):
        return None
    if not zeilen:
        return None
    return max(zeilen, key=lambda z: (z[1], weite(z[0])))[0]


def eigene_offene_order_ids(is_buy=None) -> set:
    """order_ids aller eigenen offenen Orders (emm1473) - nie Konkurrenz.
    `is_buy` (emm1636): nur eine Seite."""
    try:
        init_order_history()
        with _conn() as c:
            return {int(r["order_id"]) for r in c.execute(
                "SELECT order_id, is_buy_order FROM order_history "
                "WHERE state='open'")
                if is_buy is None or bool(r["is_buy_order"]) == bool(is_buy)}
    except sqlite3.Error:
        return set()


def kauf_zu_schlagen(zeile) -> float:
    """DER KAUFPREIS, DEN EINE EIGENE KAUF-ORDER SCHLAGEN MUSS (emm1473).

    `buy_max` hat zwei Bedeutungen: was ein Verkaeufer HIER sofort bekommt
    (Erloes - Portfolio, Regional trading) und was man ueberbieten muss.
    Kauft jemand aus Perimeter mit 1 Sprung Reichweite in Jita ein, gehoeren
    zum zweiten auch Orders, die nur in Jita 4-4 gelten - zum ersten nie.
    Die stehen deshalb getrennt in `buy_konk`."""
    try:
        return max(float(zeile.get("buy_max") or 0.0),
                   float(zeile.get("buy_konk") or 0.0))
    except (TypeError, ValueError):
        return 0.0


def save_orders(character_id: int, orders, jetzt_iso: str = None,
                nur_offene: bool = False) -> int:
    """Orders eines Charakters speichern (offen oder Historie). Rueckgabe:
    Zahl der geschriebenen Zeilen. Der erste Aufruf je Charakter setzt
    `erster_abruf` (INSERT OR IGNORE - spaetere aendern ihn nie),
    `letzter_abruf` wird jedes Mal gesetzt.

    `nur_offene=True` (emm825) sagt: DIESE Liste ist der VOLLSTAENDIGE
    Bestand der offenen Orders dieses Charakters (aus
    esi.fetch_character_orders). Dann werden alle bisher als "open"
    gefuehrten Orders, die NICHT mehr dabei sind, auf "weg" gesetzt.

    WARUM DAS NOETIG IST: ESI listet unter `/orders/history/` nur
    abgelaufene und stornierte Auftraege. Eine VOLLSTAENDIG ERFUELLTE
    Order taucht dort nicht wieder auf - sie verschwindet einfach aus
    den offenen. Ohne dieses Aufraeumen bliebe sie fuer immer als
    "open" stehen, und die Spalte "noch im Verkauf" zeigte Ware an, die
    laengst verkauft ist. Genau die Frage des Nutzers ("did I sell
    everything or do I need still to attend to it?") waere damit falsch
    beantwortet - und zwar in die beruhigende Richtung."""
    import datetime as _dt
    init_order_history()
    rows = []
    for o in (orders or []):
        try:
            oid = int(o["order_id"])
        except (KeyError, TypeError, ValueError):
            continue
        rows.append((oid, int(character_id), o.get("type_id"),
                     o.get("location_id"),
                     1 if o.get("is_buy_order") else 0,
                     float(o.get("price") or 0.0), o.get("issued"),
                     int(o.get("duration") or 0),
                     o.get("volume_total"), o.get("volume_remain"),
                     o.get("state") or "open"))
    if jetzt_iso is None:
        jetzt_iso = _dt.datetime.utcnow().replace(microsecond=0).isoformat()
    with _conn() as c:
        # WAS KANNTEN WIR BISHER ALS OFFEN (emm884)? Nur der beobachtete
        # UEBERGANG offen -> nicht mehr offen bekommt einen Zeitstempel.
        # Wuerde stattdessen jede geschlossene Order beim ersten Abruf
        # einen bekommen, truege eine Monate alte Order das heutige
        # Datum - und die Liste behauptete, sie sei gerade erledigt
        # worden (Regel 1).
        _war_offen884 = {r[0] for r in c.execute(
            "SELECT order_id FROM order_history "
            "WHERE character_id=? AND state='open'", (int(character_id),))}
        if nur_offene:
            _ids = [r[0] for r in rows]
            _frage = ",".join("?" * len(_ids))
            c.execute(
                "UPDATE order_history SET state='weg' "
                "WHERE character_id=? AND state='open'"
                + (f" AND order_id NOT IN ({_frage})" if _ids else ""),
                [int(character_id)] + _ids)
        c.executemany(
            "INSERT OR REPLACE INTO order_history VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            rows)
        c.executemany(
            "INSERT OR REPLACE INTO order_reichweite(order_id, reichweite) "
            "VALUES (?,?)",
            [(int(o["order_id"]), str(o["range"])) for o in (orders or [])
             if o.get("is_buy_order") and o.get("range") and o.get("order_id")])
        if _war_offen884:
            _jetzt884 = _ts_aus_iso884(jetzt_iso)
            _liste884 = list(_war_offen884)
            _fr884 = ",".join("?" * len(_liste884))
            # INSERT OR IGNORE: der ERSTE beobachtete Uebergang gilt -
            # ein spaeterer Abruf darf den Zeitstempel nicht vorruecken,
            # sonst wuerde die Zeile nie aus der Nachleuchten-Liste
            # herausaltern.
            c.execute(
                "INSERT OR IGNORE INTO order_erledigt (order_id, ts) "
                f"SELECT order_id, ? FROM order_history "
                f"WHERE state != 'open' AND order_id IN ({_fr884})",
                [_jetzt884] + _liste884)
        c.execute("INSERT OR IGNORE INTO order_history_stand "
                  "(character_id, erster_abruf) VALUES (?,?)",
                  (int(character_id), jetzt_iso))
        if nur_offene:
            # Nur der Abruf der OFFENEN sagt etwas ueber die Aktualitaet
            # des Bestands - die Historie kann alt sein, ohne dass das
            # etwas heisst.
            c.execute("UPDATE order_history_stand SET letzter_abruf=? "
                      "WHERE character_id=?", (jetzt_iso, int(character_id)))
    return len(rows)


def offene_order_mengen(cid=None, mit_seiten=False) -> dict:
    """{type_id: {"sell": Stueck, "buy": Stueck}} der eigenen OFFENEN
    Orders (emm825, Nutzerwunsch aus Discord 04.11.2026: "maybe add next
    to column QTY another column that shows how many items I am still
    selling").

    ENTHALTEN IST JEDES ITEM, ZU DEM JE EINE ORDER BEKANNT WAR - mit 0,
    wenn aktuell nichts mehr offen ist. Dieser Unterschied ist der Kern
    der Frage ("did I sell everything, or do I need still to attend to
    it?"): eine 0 heisst "du hattest hier Orders, jetzt ist alles weg" -
    die gute Nachricht. Ein FEHLENDER Eintrag heisst dagegen "zu diesem
    Item ist gar keine Order bekannt" - dazu darf die Oberflaeche nichts
    behaupten und laesst die Zelle leer. Wuerde hier nur `state='open'`
    gefiltert, fielen beide Faelle zusammen und das erfolgreiche
    Ausverkaufen saehe aus wie Unwissen.

    Gezaehlt wird nur, was offen IST; was `save_orders(..., nur_offene=
    True)` als verschwunden erkannt hat, steht auf 'weg'.

    `mit_seiten` (emm1423): dazu "hat_sell" / "hat_buy" - gab es auf DIESER
    Seite je eine Order? Ein Item mit nur Kauf-Orders trug sonst "sell": 0,
    und die 0 las sich als "alles verkauft" (Discord 13.12.2026: zwei
    Kauf-Orders ueber 10 Stueck, die Spalte zeigte 0)."""
    init_order_history()
    sql = ("SELECT type_id,"
           " SUM(CASE WHEN is_buy_order=0 THEN 1 ELSE 0 END) AS n_verkauf,"
           " SUM(CASE WHEN is_buy_order=1 THEN 1 ELSE 0 END) AS n_kauf,"
           " SUM(CASE WHEN state='open' AND is_buy_order=0"
           "          THEN volume_remain ELSE 0 END) AS verkauf,"
           " SUM(CASE WHEN state='open' AND is_buy_order=1"
           "          THEN volume_remain ELSE 0 END) AS kauf"
           " FROM order_history")
    params = []
    if cid not in (None, "all"):
        sql += " WHERE character_id=?"
        params.append(cid)
    sql += " GROUP BY type_id"
    out = {}
    with _conn() as c:
        for r in _zeilen(c, sql, params):
            if r["type_id"] is None:
                continue
            out[int(r["type_id"])] = {"sell": int(r["verkauf"] or 0),
                                      "buy": int(r["kauf"] or 0)}
            if mit_seiten:
                out[int(r["type_id"])]["hat_sell"] = bool(r["n_verkauf"])
                out[int(r["type_id"])]["hat_buy"] = bool(r["n_kauf"])
    return out


def orders_letzter_abruf(cid=None):
    """Juengster Abruf der OFFENEN Orders als ISO-Text - oder None.

    Bei "alle Charaktere" zaehlt der AELTESTE der Charaktere: solange
    einer veraltet ist, ist die Gesamtsicht so alt wie er (Regel 3 -
    lieber zu vorsichtig als faelschlich frisch)."""
    init_order_history()
    sql = "SELECT letzter_abruf FROM order_history_stand"
    params = []
    if cid not in (None, "all"):
        sql += " WHERE character_id=?"
        params.append(cid)
    with _conn() as c:
        werte = [r["letzter_abruf"] for r in c.execute(sql, params)
                 if r["letzter_abruf"]]
    return min(werte) if werte else None


def auslaufende_orders(cid=None, tage=7, jetzt=None) -> list:
    """Offene eigene Orders, deren Laufzeit in hoechstens `tage` Tagen
    endet (emm937, Nutzer 14.11.2026: "Items ... die drohen auszulaufen").
    Ablauf = `issued` + `duration` Tage - beides liefert ESI je Order
    (`issued` springt beim Aendern der Order neu). Die am fruehesten
    endende zuerst. Ohne lesbares Datum oder ohne Laufzeit wird die Order
    NICHT gezeigt (keine erfundene Restzeit, Regel 1).
    `rest_s` kann negativ sein: laut gespeichertem Stand schon vorbei."""
    import datetime as _dt
    init_order_history()
    now = time.time() if jetzt is None else float(jetzt)
    sql = ("SELECT order_id, character_id, type_id, location_id, "
           "is_buy_order, price, issued, duration, volume_total, "
           "volume_remain FROM order_history WHERE state='open'")
    params = []
    if cid not in (None, "all"):
        sql += " AND character_id=?"
        params.append(int(cid))
    out = []
    with _conn() as c:
        rows = [tuple(r.values()) for r in _zeilen(c, sql, params,
                                                   ("price",))]
    for r in rows:
        try:
            _d = _dt.datetime.fromisoformat(str(r[6]).replace("Z", "+00:00"))
            if _d.tzinfo is None:
                _d = _d.replace(tzinfo=_dt.timezone.utc)
            _dauer = int(r[7] or 0)
        except (TypeError, ValueError):
            continue
        if _dauer <= 0 or not r[2]:
            continue
        ablauf = _d.timestamp() + _dauer * 86400.0
        rest = ablauf - now
        if rest > float(tage) * 86400.0:
            continue
        out.append({"order_id": int(r[0]), "character_id": int(r[1]),
                    "type_id": int(r[2]), "location_id": r[3],
                    "is_buy": bool(r[4]), "price": float(r[5] or 0.0),
                    "volume_total": r[8], "volume_remain": r[9],
                    "ablauf_ts": ablauf, "rest_s": rest})
    out.sort(key=lambda x: (x["rest_s"], x["order_id"]))
    return out


def get_orders(cid=None) -> list:
    """Gespeicherte Orders als dicts (Schluessel wie ESI, plus character_id)."""
    init_order_history()
    sql, params = "SELECT * FROM order_history", []
    if cid not in (None, "all"):
        sql += " WHERE character_id=?"; params.append(cid)
    with _conn() as c:
        out = []
        for r in c.execute(sql, params):
            d = dict(r)
            d["is_buy_order"] = bool(d.get("is_buy_order"))
            out.append(d)
        return out


def order_abdeckung(tage: int = 90) -> dict:
    """{character_id: ISO-Datum}, ab dem die Orders vollstaendig bekannt
    sind = erster Abruf minus `tage`. Ein Kauf davor ist "unbekannt"."""
    import datetime as _dt
    init_order_history()
    out = {}
    with _conn() as c:
        for r in c.execute("SELECT character_id, erster_abruf FROM order_history_stand"):
            try:
                ab = _dt.datetime.fromisoformat(str(r["erster_abruf"]))
            except (TypeError, ValueError):
                continue
            out[int(r["character_id"])] = (ab - _dt.timedelta(days=tage)).isoformat()
    return out


def journal_fee_sums(character_id=None, since: str = "") -> dict:
    """Echte Gebühren-Summen aus dem Journal (als POSITIVE Beträge) plus das
    früheste erfasste Datum (für den Hinweis "seit Aufzeichnung")."""
    init_journal()
    w, params = [], []
    if isinstance(character_id, (set, frozenset)):      # emm1748
        w.append("character_id IN (%s)" % ",".join("?" * len(character_id)))
        params.extend(sorted(character_id))
    elif character_id not in (None, "all"):
        w.append("character_id=?"); params.append(character_id)
    if since:
        w.append("date>=?"); params.append(since)
    wsql = (" WHERE " + " AND ".join(w)) if w else ""
    # (emm1553) dazu der SCC-Zuschlag an Spielerstrukturen
    out = {"brokers_fee": 0.0, "transaction_tax": 0.0, "scc_surcharge": 0.0,
           "earliest": None}
    with _conn() as c:
        for r in c.execute("SELECT ref_type, SUM(amount) s FROM wallet_journal"
                           + wsql + " GROUP BY ref_type", params):
            if r["ref_type"] in out:
                out[r["ref_type"]] = abs(r["s"] or 0.0)
        row = c.execute("SELECT MIN(date) d FROM wallet_journal" + wsql,
                        params).fetchone()
        out["earliest"] = (row["d"] or "")[:10] if row and row["d"] else None
    return out


# ---------------------------------------------------------------------------
# JOB -> BAUPLAN (Stufe B, 21.09.2026)
#
# WOZU: ESI sagt NICHT, zu welchem Bauplan ein Industry-Job gehoert - das
# Feld gibt es in der Antwort schlicht nicht. Bis hierher wurde die Zuordnung
# bei JEDEM Bestands-Abruf neu erraten (Item + Aktivitaet + Zeitpunkt), und
# zwar fuer jeden Plan getrennt. Nachgestellt (aa382): EIN Job ueber 2'250
# Runs wurde zwei Plaenen gleichzeitig angerechnet, obwohl der zweite nur
# 400 Runs brauchte - und beider Einkaufsliste fiel auf leer.
#
# DIE ZUORDNUNG WIRD DESHALB GEMERKT, nicht jedes Mal neu geraten. Einmal
# entschieden, bleibt ein Job bei seinem Plan; die Runs anderer Plaene
# bewegen sich nicht mehr mit.
#
# WAS HIER STEHT UND WAS NICHT (Abgrenzung aus der Skizze, Punkt 2.4):
# gespeichert wird NUR die ZUORDNUNG (Job -> Plan). Die TATSACHE, dass
# gebaut wurde, bleibt die Aussage von ESI - ein Job, den das Spiel
# abbricht, verschwindet dort und darf hier nicht als gebaut weiterleben.
# Diese Tabelle ist also ein Adressbuch, kein Fortschrittsspeicher.
#
# WARUM IN industry.db UND NICHT IN settings.json: `config.save_settings`
# schreibt die Einstellungen bei JEDEM Speichern komplett neu (json.dumps
# der ganzen Struktur, inklusive aller Bauplan-Schnappschuesse). Eine
# wachsende Liste dort wuerde jedes Speichern verlangsamen und die Datei
# aufblaehen. Dasselbe Muster wie `favorites` und `wallet_journal`.
# "eindeutig" kam mit Stufe C dazu (24.09.2026): kein anderer gespeicherter
# Plan beansprucht das Item, also kann der Job nur von hier stammen. Die
# Liste ist eine SPERRE - eine Quelle, die hier fehlt, laesst
# `job_zuordnung_setzen` mit ValueError scheitern, und der Aufrufer faengt
# das ab. Ergebnis waere: die Zuordnung passiert nie, und niemand sieht es
# ausser fehler.log. Wer eine neue Quelle einfuehrt, traegt sie HIER ein.
JOB_QUELLEN = ("klick", "signatur", "reservierung", "nutzer", "eindeutig",
               # "prioritaet" (28.09.2026): strittiger Job, nach der
               # Kartenreihenfolge verteilt - GESPEICHERT, damit Umsortieren
               # ihn nicht rueckwirkend verschiebt; der Nutzer kann ihn im
               # Frage-Dialog bestaetigen oder umhaengen (-> "nutzer").
               "prioritaet")

# "Zu keinem meiner Plaene" (Stufe C, Teil 2): auch das ist eine ANTWORT und
# muss gemerkt werden, sonst fragt das Werkzeug bei jedem Aufbau erneut. Als
# Plan-Id gespeichert heisst das: der Job gilt als vergeben (keine Automatik
# fasst ihn mehr an), gehoert aber keinem Plan - `job_zuordnung_fuer_plan`
# einer echten Plan-Id liefert ihn nie. Ein Minus kann keine echte Plan-Id
# sein (die sind Zahlen als Text).
PLAN_KEINER = "-"


# (emm1655) ZAEHLER DER SCHREIBVORGAENGE, die den gezaehlten Bestand eines
# Bauplans aendern (Job-Zuordnung, Bestands-Stempel). Der Bauplan merkt sich
# seinen Bestand fuer EIN Neurechnen - aendert sich diese Zahl, gilt der
# Merker nicht mehr. Immer NACH dem Schreiben hochzaehlen.
_BESTAND_MARKE = [0]


def bestand_marke() -> int:
    return _BESTAND_MARKE[0]


def _marke_weiter():
    _BESTAND_MARKE[0] += 1


# (emm1871) EIN NEURECHNEN LIEST JEDE TABELLE EINMAL. Nutzer 30.12.2026:
# "alles eins nach dem anderen los" - am 29.12. stand das Fenster 92-mal.
# GEMESSEN beim Oeffnen von "Multi Build Plan 2": 1'108 neue Verbindungen zur
# Datenbank, 277-mal derselbe Bestands-Stempel, 390-mal dieselben
# Zuordnungen. Jede gibt den Python-Schluessel ab; rechnet nebenher ein Abruf,
# wartet das Fenster jedes Mal auf ihn (bei ihm bis 13,7 s).
# Der Merker lebt nur in `lesen_merken()`, nur im eigenen Faden, und gilt nur,
# solange sich `bestand_marke()` nicht aendert (jeder Schreiber zaehlt sie
# NACH dem Schreiben hoch).
_LESE_MERK = threading.local()


@contextlib.contextmanager
def lesen_merken():
    """Solange der Block laeuft, werden Zuordnungen, Bestands-Stempel und
    Charaktere nur einmal gelesen. Verschachtelt gilt der aeussere."""
    if getattr(_LESE_MERK, "m", None) is not None:
        yield
        return
    _LESE_MERK.m = {}
    try:
        yield
    finally:
        _LESE_MERK.m = None


def _einmal_lesen(name, lesen):
    """`lesen()` - in `lesen_merken()` hoechstens einmal je Stand. NUR LESEN:
    wer das Ergebnis herausgibt, gibt eine Kopie."""
    m = getattr(_LESE_MERK, "m", None)
    if m is None:
        return lesen()
    marke = _BESTAND_MARKE[0]            # VOR dem Lesen: nie zu neu gemerkt
    alt = m.get(name)
    if alt is None or alt[0] != marke:
        alt = m[name] = (marke, lesen())
    return alt[1]


# (emm1861) ZUORDNUNG "ALS OB": nur gelesen, nie geschrieben, und nur im
# eigenen Faden - ein Abruf im Hintergrund sieht davon nichts.
_ALS_OB = threading.local()


@contextlib.contextmanager
def zuordnung_als_ob(eintraege):
    """Solange der Block laeuft, gelten `eintraege` {job_id: {plan_id,
    type_id, runs, quelle, ts}} als Zuordnungen (emm1861) - fuer die Frage
    "was fehlte diesem Plan, wenn der Job seiner waere?". Beantwortet wird
    sie so von DENSELBEN Rechnungen wie sonst, nicht von einem Nachbau."""
    vorher = getattr(_ALS_OB, "zu", None)
    _ALS_OB.zu = {int(_j): dict(_e) for _j, _e in (eintraege or {}).items()}
    _marke_weiter()
    try:
        yield
    finally:
        _ALS_OB.zu = vorher
        _marke_weiter()


def _mit_als_ob(aus, plan_id=None):
    for _j, _e in (getattr(_ALS_OB, "zu", None) or {}).items():
        if plan_id is None or str(_e.get("plan_id")) == str(plan_id):
            aus.setdefault(_j, dict(_e))
    return aus


def init_job_zuordnung():
    with _conn() as c:
        c.execute(
            """CREATE TABLE IF NOT EXISTS job_zuordnung (
                   job_id    INTEGER PRIMARY KEY,
                   plan_id   TEXT,
                   type_id   INTEGER,
                   runs      INTEGER,
                   quelle    TEXT,
                   ts        REAL)""")


def _zuordnung_lesen(sql, params=()) -> list:
    """Aus `job_zuordnung` lesen, EINE Verbindung (emm1871): frueher legte
    jede Frage die Tabelle vorher noch einmal an. Fehlt sie wirklich, wird
    sie angelegt und noch einmal gelesen."""
    try:
        with _conn() as c:
            return c.execute(sql, params).fetchall()
    except sqlite3.OperationalError:
        init_job_zuordnung()
        with _conn() as c:
            return c.execute(sql, params).fetchall()


def job_zuordnung_setzen(job_id, plan_id, type_id, runs, quelle, ts=None):
    """Einen Job einem Plan zuordnen. Eine bestehende Zuordnung bleibt.

    BEWUSST `INSERT OR IGNORE` STATT `REPLACE`: die erste Entscheidung
    gewinnt. Genau das ist der Zweck der Tabelle - wuerde jeder Abruf die
    Zuordnung ueberschreiben duerfen, waere sie wieder so wackelig wie die
    Raterei vorher. Eine falsche Zuordnung korrigiert der NUTZER
    (`quelle="nutzer"`, s. `job_zuordnung_umhaengen`), nicht die Automatik.
    """
    if job_id is None or plan_id is None:
        return False
    if quelle not in JOB_QUELLEN:
        raise ValueError("unknown origin: %r" % (quelle,))
    init_job_zuordnung()
    import time as _t
    with _conn() as c:
        cur = c.execute(
            "INSERT OR IGNORE INTO job_zuordnung "
            "(job_id, plan_id, type_id, runs, quelle, ts) VALUES (?,?,?,?,?,?)",
            (int(job_id), str(plan_id), int(type_id or 0), int(runs or 0),
             str(quelle), float(ts if ts is not None else _t.time())))
        neu = cur.rowcount > 0
    _marke_weiter()                      # emm1655
    return neu


def job_zuordnung_umhaengen(job_id, plan_id, ts=None):
    """Zuordnung eines Jobs ERSETZEN - nur fuer eine Nutzer-Korrektur.
    `ts` (emm1855) wie bei `job_zuordnung_setzen`: der START des Jobs."""
    if job_id is None:
        return False
    init_job_zuordnung()
    import time as _t
    with _conn() as c:
        cur = c.execute(
            "UPDATE job_zuordnung SET plan_id=?, quelle='nutzer', ts=? "
            "WHERE job_id=?",
            (str(plan_id), float(ts if ts is not None else _t.time()),
             int(job_id)))
        neu = cur.rowcount > 0
    _marke_weiter()                      # emm1655
    return neu


def job_zuordnung_plan_wechsel(job_ids, von_plan, zu_plan) -> int:
    """Zuordnungen `job_ids` von einem Plan auf einen anderen umschreiben
    - NUR die Plan-Nummer; Quelle und Zeit bleiben (emm1116, "Merge build
    plans": die Jobs der alten Plaene gehoeren dem verschmolzenen, und
    "Unmerge" gibt sie zurueck). Nur Zeilen, die noch `von_plan` gehoeren.
    -> Anzahl geaenderter Zeilen."""
    init_job_zuordnung()
    n = 0
    with _conn() as c:
        for j in (job_ids or ()):
            try:
                cur = c.execute(
                    "UPDATE job_zuordnung SET plan_id=? "
                    "WHERE job_id=? AND plan_id=?",
                    (str(zu_plan), int(j), str(von_plan)))
                n += cur.rowcount
            except (TypeError, ValueError):
                continue
    _marke_weiter()                      # emm1655
    return n


def job_zuordnung_fuer_plan(plan_id) -> dict:
    """{job_id: {plan_id, type_id, runs, quelle, ts}} dieses Plans."""
    if plan_id is None:
        return {}

    rows = _einmal_lesen(("zuordnung", str(plan_id)), lambda: _zuordnung_lesen(
        "SELECT job_id,plan_id,type_id,runs,quelle,ts "
        "FROM job_zuordnung WHERE plan_id=?", (str(plan_id),)))
    return _mit_als_ob(
        {int(r["job_id"]): {"plan_id": r["plan_id"], "type_id": r["type_id"],
                            "runs": r["runs"], "quelle": r["quelle"],
                            "ts": r["ts"]} for r in rows}, plan_id)


def job_zuordnung_alle() -> dict:
    """{job_id: plan_id} - fuer die Frage \"ist dieser Job schon vergeben?\"."""
    rows = _einmal_lesen("zuordnung_alle", lambda: _zuordnung_lesen(
        "SELECT job_id,plan_id FROM job_zuordnung"))
    aus = {int(r["job_id"]): r["plan_id"] for r in rows}
    for _j, _e in (getattr(_ALS_OB, "zu", None) or {}).items():
        aus.setdefault(_j, str(_e.get("plan_id")))
    return aus


def job_zuordnung_details() -> dict:
    """{job_id: {plan_id, type_id, runs, quelle, ts}} ALLER Eintraege - fuer
    die Uebersicht "Job assignments" (emm427, Umhaengen bestaetigter Jobs)."""
    init_job_zuordnung()
    with _conn() as c:
        rows = _zeilen(
            c, "SELECT job_id,plan_id,type_id,runs,quelle,ts "
            "FROM job_zuordnung", (), ("ts",))
    return {int(r["job_id"]): {"plan_id": r["plan_id"], "type_id": r["type_id"],
                               "runs": r["runs"], "quelle": r["quelle"],
                               "ts": r["ts"]} for r in rows}


def job_zuordnung_mit_quelle(quelle) -> dict:
    """{job_id: {plan_id, type_id, runs, ts}} aller Jobs einer Quelle."""
    init_job_zuordnung()
    with _conn() as c:
        rows = c.execute(
            "SELECT job_id,plan_id,type_id,runs,ts FROM job_zuordnung "
            "WHERE quelle=?", (str(quelle),)).fetchall()
    return {int(r["job_id"]): {"plan_id": r["plan_id"], "type_id": r["type_id"],
                               "runs": r["runs"], "ts": r["ts"]} for r in rows}


def job_zuordnung_loeschen(plan_id) -> int:
    """Alle Zuordnungen eines Plans entfernen (Plan geloescht/zurueckgesetzt)."""
    if plan_id is None:
        return 0
    init_job_zuordnung()
    with _conn() as c:
        cur = c.execute("DELETE FROM job_zuordnung WHERE plan_id=?",
                        (str(plan_id),))
        n = cur.rowcount
    _marke_weiter()                      # emm1655
    return n


def job_zuordnung_jobs_loeschen(job_ids) -> int:
    """Die Zuordnungen einzelner Jobs entfernen (emm1647) - fuer Jobs, die
    EVE als abgebrochen meldet: ihr Material ist weg, gebaut wurde nichts,
    also darf der Plan sie nicht laenger als eigenen Fortschritt fuehren."""
    ids = sorted({int(j) for j in (job_ids or ())})
    if not ids:
        return 0
    init_job_zuordnung()
    n = 0
    with _conn() as c:
        for i in range(0, len(ids), 500):
            teil = ids[i:i + 500]
            cur = c.execute("DELETE FROM job_zuordnung WHERE job_id IN (%s)"
                            % ",".join("?" * len(teil)), teil)
            n += max(0, cur.rowcount)
    _marke_weiter()                      # emm1655
    return n


# ---- BAUKOSTEN-BASIS JE ITEM (emm1245, Projekt "Bauplan -> Handel") ------
# Nutzer 04.12.2026: "Wenn ein Item ueber den Bauplan auf die Sellist
# geschickt wurde, weiss MoMa dann auch den Einkaufspreis". Sell list,
# Order update und Profits kennen den Einkauf nur aus WALLET-Kaeufen - ein
# gebautes Item hat dort 0. Diese Tabelle ist die Bruecke: je Item und Plan
# die Stueckkosten aus dem Bauplan, so wie sie beim Schicken dastanden.
# In der Datenbank, nicht in den Einstellungen (settings.json wird bei
# jedem Speichern komplett neu geschrieben) - Muster wie job_zuordnung.
# `in_liste` = steht die Zeile in der Sell list; die Kostenbasis selbst
# bleibt auch danach stehen (Stufe 2: Order update und Profits lesen sie).
def init_bau_kostenbasis():
    with _conn() as c:
        c.execute(
            """CREATE TABLE IF NOT EXISTS bau_kostenbasis (
                   type_id   INTEGER NOT NULL,
                   plan_id   TEXT NOT NULL,
                   plan_name TEXT,
                   name      TEXT,
                   qty       INTEGER,
                   cost_unit REAL,
                   sell_unit REAL,
                   in_liste  INTEGER DEFAULT 1,
                   ts        REAL,
                   PRIMARY KEY (type_id, plan_id))""")
        # emm1250: stammen die Kosten aus einem EINGEFRORENEN Plan (Einkauf
        # fest) oder aus der Schaetzung zu Marktpreisen? Nachtraeglich
        # dazugekommen - eine Tabelle von vor emm1250 bekommt die Spalte.
        _sp = {r[1] for r in c.execute("PRAGMA table_info(bau_kostenbasis)")}
        if "frozen" not in _sp:
            c.execute("ALTER TABLE bau_kostenbasis "
                      "ADD COLUMN frozen INTEGER DEFAULT 0")
        # (emm1605) traegt der Baupreis die Rueckfracht der Endprodukte
        # schon? NULL = vor emm1605 gespeichert, unbekannt.
        if "rueckfracht" not in _sp:
            c.execute("ALTER TABLE bau_kostenbasis "
                      "ADD COLUMN rueckfracht INTEGER")


def bau_kostenbasis_setzen(plan_id, plan_name, zeilen, ts=None,
                           eingefroren=False, runde=0.0,
                           rueckfracht=None) -> int:
    """Die Endprodukte EINES Plans eintragen (und in die Sell list stellen).
    `zeilen` = [(type_id, name, qty, cost_unit, sell_unit)]. Dasselbe Item
    desselben Plans wird ERSETZT (nochmal schicken = neuer Stand), andere
    Plaene bleiben daneben stehen. Zeilen ohne Menge oder ohne Kosten
    werden ausgelassen - eine Kostenbasis 0 hiesse "geschenkt".
    -> Anzahl eingetragener Zeilen.

    (emm1270, Befund der Durchsicht) DER ERSTE ZEITPUNKT BLEIBT: Menge und
    Kosten sind beim nochmaligen Schicken der neue Stand, der Zeitstempel
    nicht. Die Gewinn-Rechnung zaehlt nur Verkaeufe NACH dem Schicken - mit
    einem frischen Stempel fielen alle Verkaeufe seit dem ersten Klick
    wieder aus Profits (gemessen: 320 ISK -> keine Zeile).

    (emm1282) AUSSER DER PLAN WURDE NEU GEBAUT: `runde` = wann der Plan
    JETZT eingefroren wurde. Stammt der alte Klick aus einem Durchgang, der
    schon erledigt und gemerkt ist (`bau_durchgang`), beginnt der Zeitpunkt
    neu - sonst traegt der zweite Bau den Zeitpunkt des ersten.

    (emm1609) UND AUSSER DER ERSTE KLICK GALT EINEM ENTWURF: war der Plan
    beim alten Klick NICHT eingefroren und ist er es jetzt, zaehlt der
    Zeitpunkt fruehestens ab dem Einfrieren (`runde`) - vorher war kein
    Material gekauft, also konnte nichts aus diesem Plan verkauft werden.
    Gemessen am 24.12.2026: Klick am 05.12., eingefroren am 21.12. ->
    Verkaeufe dazwischen (Purifier, Flycatcher, Bifrost aus aelteren
    Plaenen) bekamen die Kosten des neuen Plans, Profits 69,4 Mio zu hoch.
    War der alte Klick schon eingefroren, bleibt er wie bisher (mitten im
    Bau neu einfrieren ist kein neuer Bau).

    `rueckfracht` (emm1605): stecken die Fahrten der Endprodukte schon in
    `cost_unit` (`mw_helpers.plan_traegt_rueckfracht`)? None = unbekannt."""
    if plan_id is None:
        return 0
    init_bau_kostenbasis()
    init_bau_durchgang()
    _ts = float(ts if ts is not None else time.time())
    n = 0
    with _conn() as c:
        for tid, name, qty, cost_unit, sell_unit in zeilen or []:
            try:
                tid, qty = int(tid), int(qty)
                cost_unit = float(cost_unit)
                sell_unit = float(sell_unit or 0.0)
            except (TypeError, ValueError):
                continue
            if tid <= 0 or qty <= 0 or cost_unit <= 0:
                continue
            _ts_z = _ts
            _alt = c.execute(
                "SELECT ts,frozen FROM bau_kostenbasis "
                "WHERE type_id=? AND plan_id=?",
                (tid, str(plan_id))).fetchone()
            try:
                if _alt is not None and float(_alt[0] or 0) > 0:
                    _ts_z = min(_ts, float(_alt[0]))
                    # (emm1609) der alte Klick galt einem Entwurf
                    if eingefroren and not _alt[1]:
                        _ts_z = min(_ts, max(_ts_z, float(runde or 0.0)))
            except (TypeError, ValueError):
                pass
            # (emm1282) der alte Klick gehoert zu einem erledigten Durchgang
            if _ts_z != _ts and _klick_aus_fertigem_durchgang(
                    c, plan_id, tid, _ts_z, runde):
                _ts_z = _ts
            c.execute(
                "INSERT OR REPLACE INTO bau_kostenbasis "
                "(type_id,plan_id,plan_name,name,qty,cost_unit,sell_unit,"
                "in_liste,ts,frozen,rueckfracht) "
                "VALUES (?,?,?,?,?,?,?,1,?,?,?)",
                (tid, str(plan_id), str(plan_name or ""), str(name or ""),
                 qty, cost_unit, sell_unit, _ts_z, 1 if eingefroren else 0,
                 None if rueckfracht is None else int(bool(rueckfracht))))
            n += 1
    return n


def bau_kostenbasis_alle(nur_liste=False) -> list:
    """[{type_id, plan_id, plan_name, name, qty, cost_unit, sell_unit,
    in_liste, ts, frozen, rueckfracht}] - aelteste zuerst. `nur_liste`: nur
    was in der Sell list steht. `rueckfracht` None = unbekannt (emm1605)."""
    init_bau_kostenbasis()
    with _conn() as c:
        rows = c.execute(
            "SELECT type_id,plan_id,plan_name,name,qty,cost_unit,sell_unit,"
            "in_liste,ts,frozen,rueckfracht FROM bau_kostenbasis "
            + ("WHERE in_liste=1 " if nur_liste else "")
            + "ORDER BY ts, plan_id, type_id").fetchall()
    return [{"type_id": int(r["type_id"]), "plan_id": r["plan_id"],
             "plan_name": r["plan_name"] or "", "name": r["name"] or "",
             "qty": int(r["qty"] or 0),
             "cost_unit": float(r["cost_unit"] or 0.0),
             "sell_unit": float(r["sell_unit"] or 0.0),
             "in_liste": bool(r["in_liste"]), "ts": r["ts"],
             "frozen": bool(r["frozen"]),
             "rueckfracht": (None if r["rueckfracht"] is None
                             else bool(r["rueckfracht"]))} for r in rows]


def bau_kostenbasis_aus_liste(type_id=None, plan_id=None) -> int:
    """Ein Item (oder einen Plan) aus der Sell list nehmen - die Kostenbasis
    bleibt. Ohne Angabe ALLE (emm1250: "Clear list" der Verkaufsliste)."""
    init_bau_kostenbasis()
    with _conn() as c:
        if plan_id is not None:                          # emm1772: "Reopen"
            cur = c.execute("UPDATE bau_kostenbasis SET in_liste=0 "
                            "WHERE plan_id=? AND in_liste=1", (str(plan_id),))
        elif type_id is None:
            cur = c.execute("UPDATE bau_kostenbasis SET in_liste=0 "
                            "WHERE in_liste=1")
        else:
            cur = c.execute("UPDATE bau_kostenbasis SET in_liste=0 "
                            "WHERE type_id=? AND in_liste=1", (int(type_id),))
        return cur.rowcount


def bau_kostenbasis_loeschen(plan_id=None, type_id=None) -> int:
    """Eintraege ganz entfernen: eines Plans, eines Items oder beides.
    Ohne Angabe passiert NICHTS (kein versehentliches Leeren)."""
    if plan_id is None and type_id is None:
        return 0
    init_bau_kostenbasis()
    _wo, _arg = [], []
    if plan_id is not None:
        _wo.append("plan_id=?"); _arg.append(str(plan_id))
    if type_id is not None:
        _wo.append("type_id=?"); _arg.append(int(type_id))
    with _conn() as c:
        cur = c.execute("DELETE FROM bau_kostenbasis WHERE "
                        + " AND ".join(_wo), tuple(_arg))
        return cur.rowcount


# ---- GESCHAETZTE KOSTEN ARCHIVIERTER PLAENE (emm1275) ---------------------
# Nutzer 05.12.2026: "Archivierte nicht gefrorene Plaene zaehlen auch,
# Archiviert ist abgeschlossen". Ein nie eingefrorener Plan traegt keine
# Kosten - sie werden EINMAL geschaetzt (dieselbe Rechnung wie die
# Plan-Karte, zu den Preisen dieses Tages) und hier gemerkt: ein
# archivierter Plan aendert sich nicht mehr, und die Zahl soll nicht mit
# jedem Markt-Scan wandern.
# ---- EIGENBEDARF JE ITEM (emm1288) ----------------------------------------
# Nutzer 06.12.2026: "ich will im Portfolio auch rechtsklick own use not a
# trade machen koennen damit dass Item verschwinden aus Portfolio" - und eine
# Liste, um sie zurueckzuholen, die sich selbst leert, "wenn das Item 3 Monate
# lang nicht im Besitz auftaucht". Die Marke haengt am ITEM (nicht an einer
# Transaktion wie `tx_eigenbedarf`): viele dieser Items haben gar keinen
# Einkauf (Schiffe aus Vertraegen, Geschenke, gebaut).
def init_item_eigen():
    with _conn() as c:
        c.execute(
            """CREATE TABLE IF NOT EXISTS item_eigen (
                   type_id    INTEGER PRIMARY KEY,
                   name       TEXT,
                   ts         REAL,
                   gesehen_ts REAL)""")


def item_eigen_setzen(type_id, name="", ts=None) -> int:
    """Ein Item als Eigenbedarf merken (im Portfolio ausgeblendet). Steht es
    schon da, bleibt der erste Zeitpunkt. -> 1 wenn neu, sonst 0."""
    init_item_eigen()
    try:
        tid = int(type_id)
    except (TypeError, ValueError):
        return 0
    if tid <= 0:
        return 0
    _ts = float(ts if ts is not None else time.time())
    with _conn() as c:
        cur = c.execute(
            "INSERT OR IGNORE INTO item_eigen (type_id,name,ts,gesehen_ts) "
            "VALUES (?,?,?,?)", (tid, str(name or ""), _ts, _ts))
        return max(0, cur.rowcount or 0)


def item_eigen_alle() -> list:
    """[{type_id, name, ts, gesehen_ts}] - nach Name geordnet."""
    init_item_eigen()
    with _conn() as c:
        rows = c.execute(
            "SELECT type_id,name,ts,gesehen_ts FROM item_eigen "
            "ORDER BY name COLLATE NOCASE, type_id").fetchall()
    return [{"type_id": int(r[0]), "name": r[1] or "",
             "ts": float(r[2] or 0.0), "gesehen_ts": float(r[3] or 0.0)}
            for r in rows]


def item_eigen_gesehen(type_ids, ts=None) -> int:
    """Diese Items lagen gerade im Besitz - Zeitpunkt merken. -> Anzahl."""
    init_item_eigen()
    _ts = float(ts if ts is not None else time.time())
    n = 0
    with _conn() as c:
        for tid in type_ids or ():
            try:
                cur = c.execute(
                    "UPDATE item_eigen SET gesehen_ts=? WHERE type_id=?",
                    (_ts, int(tid)))
            except (TypeError, ValueError):
                continue
            n += max(0, cur.rowcount or 0)
    return n


def item_eigen_loeschen(type_ids) -> int:
    """Items aus der Eigenbedarf-Liste nehmen (sie stehen dann wieder im
    Portfolio). -> Anzahl."""
    init_item_eigen()
    n = 0
    with _conn() as c:
        for tid in type_ids or ():
            try:
                cur = c.execute("DELETE FROM item_eigen WHERE type_id=?",
                                (int(tid),))
            except (TypeError, ValueError):
                continue
            n += max(0, cur.rowcount or 0)
    return n


# ---- BAU-DURCHGAENGE (emm1282) --------------------------------------------
# Nutzer 06.12.2026: "die darf man nur einmal benutzen, es sei denn ich baue
# wieder aber dafuer wuerde ich ja einen Bauplan entfreiren um material
# einzukaufen und dann wieder einfreiren, dann bauen". Je Plan gab es genau
# EINEN Stand - ein zweiter Bau ueberschrieb den ersten (nachgestellt: ein
# Durchgang ging in Profits verloren). Hier steht jeder ERLEDIGTE Durchgang:
# ein Durchgang = ein Einfrieren (`runde` = Zeitpunkt des Einfrierens).
def init_bau_durchgang():
    with _conn() as c:
        c.execute(
            """CREATE TABLE IF NOT EXISTS bau_durchgang (
                   plan_id   TEXT NOT NULL,
                   runde     REAL NOT NULL,
                   type_id   INTEGER NOT NULL,
                   qty       INTEGER,
                   cost_unit REAL,
                   ts        REAL,
                   plan_name TEXT,
                   rueckfracht INTEGER,
                   PRIMARY KEY (plan_id, runde, type_id))""")
        # (emm1582) Tabelle von vorher: Spalte nachruesten
        if "rueckfracht" not in {r[1] for r in c.execute(
                "PRAGMA table_info(bau_durchgang)")}:
            c.execute("ALTER TABLE bau_durchgang ADD COLUMN "
                      "rueckfracht INTEGER")


def bau_durchgang_merken(zeilen) -> int:
    """Erledigte Durchgaenge merken. `zeilen` = [{plan_id, runde, type_id,
    qty, cost_unit, ts, plan_name}]. Derselbe Durchgang (Plan, Runde, Item)
    wird ERSETZT - Menge und Kosten sind der neue Stand, der FRUEHERE
    Zeitpunkt bleibt (wie bei `bau_kostenbasis_setzen`). -> Anzahl."""
    init_bau_durchgang()
    n = 0
    with _conn() as c:
        for zeile in zeilen or []:
            try:
                pid, runde = str(zeile["plan_id"]), float(zeile["runde"])
                tid, qty = int(zeile["type_id"]), int(zeile["qty"])
                cost, ts = float(zeile["cost_unit"]), float(zeile["ts"])
            except (KeyError, TypeError, ValueError):
                continue
            if tid <= 0 or qty <= 0 or cost <= 0 or runde <= 0 or ts <= 0:
                continue
            _alt = c.execute(
                "SELECT ts FROM bau_durchgang WHERE plan_id=? AND runde=? "
                "AND type_id=?", (pid, runde, tid)).fetchone()
            try:
                if _alt is not None and 0 < float(_alt[0] or 0) < ts:
                    ts = float(_alt[0])
            except (TypeError, ValueError):
                pass
            c.execute(
                "INSERT OR REPLACE INTO bau_durchgang "
                "(plan_id,runde,type_id,qty,cost_unit,ts,plan_name,"
                "rueckfracht) VALUES (?,?,?,?,?,?,?,?)",
                (pid, runde, tid, qty, cost, ts,
                 str(zeile.get("plan_name") or ""),
                 1 if zeile.get("rueckfracht") else 0))      # emm1582
            n += 1
    return n


def bau_durchgang_alle() -> list:
    """[{plan_id, runde, type_id, qty, cost_unit, ts, plan_name}] - alle
    gemerkten Durchgaenge, aelteste zuerst."""
    init_bau_durchgang()
    with _conn() as c:
        rows = c.execute(
            "SELECT plan_id,runde,type_id,qty,cost_unit,ts,plan_name,"
            "rueckfracht "
            "FROM bau_durchgang ORDER BY ts, plan_id, runde, type_id"
        ).fetchall()
    return [dict({"plan_id": str(r[0]), "runde": float(r[1] or 0.0),
                  "type_id": int(r[2]), "qty": int(r[3] or 0),
                  "cost_unit": float(r[4] or 0.0), "ts": float(r[5] or 0.0),
                  "plan_name": r[6] or ""},
                 **({"rueckfracht": True} if r[7] else {})) for r in rows]


def bau_durchgang_ohne(plan_id, runde, type_ids) -> int:
    """Endprodukte, von denen KEIN Stueck gebaut wurde, aus dem gemerkten
    Durchgang nehmen (emm1772). -> Anzahl."""
    init_bau_durchgang()
    n = 0
    with _conn() as c:
        for tid in type_ids or []:
            n += c.execute(
                "DELETE FROM bau_durchgang WHERE plan_id=? AND runde=? "
                "AND type_id=?",
                (str(plan_id), float(runde or 0.0), int(tid))).rowcount
    return n


def bau_durchgang_loeschen(plan_id) -> int:
    """Alle gemerkten Durchgaenge EINES Plans vergessen. -> Anzahl."""
    if plan_id is None:
        return 0
    init_bau_durchgang()
    with _conn() as c:
        return c.execute("DELETE FROM bau_durchgang WHERE plan_id=?",
                         (str(plan_id),)).rowcount


def _klick_aus_fertigem_durchgang(c, plan_id, type_id, alt_ts, runde) -> bool:
    """Gehoert ein ALTER "Sell list"-Klick (Zeitpunkt `alt_ts`) zu einem
    Durchgang, der schon erledigt und gemerkt ist? Dann beginnt der Klick des
    NEUEN Durchgangs (`runde` = jetziges Einfrieren, 0 = nicht eingefroren)
    seinen Zeitpunkt neu. Dieselbe Regel wie
    `mw_helpers.klick_aus_fertigem_durchgang` (dort fuer das Lesen)."""
    try:
        _r, _a = float(runde or 0.0), float(alt_ts or 0.0)
        if _r > 0 and _a >= _r:
            return False                # der Klick liegt im jetzigen Durchgang
        # (emm1283, Befund der Durchsicht) auch am GEMERKTEN ZEITPUNKT
        # erkennen: der Klick kann VOR dem Einfrieren seines Durchgangs
        # liegen (erst geklickt, dann eingefroren) - dann traegt der
        # gemerkte Durchgang genau diesen frueheren Zeitpunkt.
        return c.execute(
            "SELECT 1 FROM bau_durchgang WHERE plan_id=? AND type_id=? "
            "AND runde>0 AND runde<>? "
            "AND (runde<=? OR (ts>0 AND ts<=?)) LIMIT 1",
            (str(plan_id), int(type_id), _r, _a, _a)).fetchone() is not None
    except Exception:
        return False


def init_bau_archiv_kosten():
    with _conn() as c:
        c.execute(
            """CREATE TABLE IF NOT EXISTS bau_archiv_kosten (
                   plan_id   TEXT NOT NULL,
                   type_id   INTEGER NOT NULL,
                   qty       INTEGER,
                   cost_unit REAL,
                   ts        REAL,
                   PRIMARY KEY (plan_id, type_id))""")


def bau_archiv_kosten_setzen(plan_id, zeilen, ts=None) -> int:
    """Die geschaetzten Stueckkosten EINES archivierten Plans merken.
    `zeilen` = [(type_id, qty, cost_unit)]; ersetzt den alten Stand des
    Plans. -> Anzahl."""
    if plan_id is None:
        return 0
    init_bau_archiv_kosten()
    _ts = float(ts if ts is not None else time.time())
    n = 0
    with _conn() as c:
        c.execute("DELETE FROM bau_archiv_kosten WHERE plan_id=?",
                  (str(plan_id),))
        for zeile in zeilen or []:
            try:
                tid, qty, cost = int(zeile[0]), int(zeile[1]), float(zeile[2])
            except (TypeError, ValueError, IndexError):
                continue
            if tid <= 0 or qty <= 0 or cost <= 0:
                continue
            c.execute("INSERT OR REPLACE INTO bau_archiv_kosten "
                      "(plan_id,type_id,qty,cost_unit,ts) VALUES (?,?,?,?,?)",
                      (str(plan_id), tid, qty, cost, _ts))
            n += 1
    return n


def bau_archiv_kosten_alle() -> dict:
    """{plan_id: [(type_id, qty, cost_unit)]} - alles Gemerkte."""
    init_bau_archiv_kosten()
    aus = {}
    with _conn() as c:
        for r in c.execute("SELECT plan_id,type_id,qty,cost_unit FROM "
                           "bau_archiv_kosten ORDER BY plan_id, type_id"):
            aus.setdefault(str(r["plan_id"]), []).append(
                (int(r["type_id"]), int(r["qty"] or 0),
                 float(r["cost_unit"] or 0.0)))
    return aus


def init_run_klicks():
    with _conn() as c:
        c.execute(
            """CREATE TABLE IF NOT EXISTS run_klicks (
                   id       INTEGER PRIMARY KEY AUTOINCREMENT,
                   plan_id  TEXT,
                   type_id  INTEGER,
                   runs     INTEGER,
                   reaktion INTEGER,
                   ts       REAL)""")


def run_klick_merken(plan_id, type_id, runs, reaktion, ts=None):
    """Einen Klick auf einen Run-Knopf festhalten.

    Der Klick ist KEIN Fortschritt und KEIN Beweis - er sagt nur "diese
    Zeile, dieser Plan, jetzt". Wirksam wird er erst, wenn ESI danach einen
    passenden Job meldet (s. `mw_helpers.job_zuordnen`). Ein Fehlklick
    bleibt deshalb folgenlos.

    Warum hier und nicht in den Einstellungen: dieselbe Begruendung wie bei
    `job_zuordnung` - `save_settings` schreibt die ganze Datei neu.
    """
    if plan_id is None or not type_id:
        return False
    init_run_klicks()
    import time as _t
    with _conn() as c:
        c.execute(
            "INSERT INTO run_klicks (plan_id,type_id,runs,reaktion,ts) "
            "VALUES (?,?,?,?,?)",
            (str(plan_id), int(type_id), int(runs or 0),
             1 if reaktion else 0, float(ts if ts is not None else _t.time())))
    return True


def run_klicks_fuer_plan(plan_id, aelter_als=None) -> list:
    """[{tid, runs, ts, reaktion}] - das Eingabeformat von `job_zuordnen`."""
    if plan_id is None:
        return []
    init_run_klicks()
    with _conn() as c:
        rows = c.execute(
            "SELECT type_id,runs,reaktion,ts FROM run_klicks WHERE plan_id=? "
            "ORDER BY ts", (str(plan_id),)).fetchall()
    aus = []
    for r in rows:
        if aelter_als is not None and float(r["ts"]) < float(aelter_als):
            continue
        aus.append({"tid": int(r["type_id"]), "runs": int(r["runs"] or 0),
                    "reaktion": bool(r["reaktion"]), "ts": float(r["ts"])})
    return aus


def run_klicks_andere(plan_id, aelter_als=None) -> list:
    """Klicks ALLER ANDEREN Plaene, gleiches Format wie
    `run_klicks_fuer_plan` - damit bei gleichem Item und gleicher Run-Zahl
    der LETZTE Klick vor dem Jobstart gewinnt (Nutzer 28.09.2026)."""
    init_run_klicks()
    with _conn() as c:
        rows = c.execute(
            "SELECT type_id,runs,reaktion,ts FROM run_klicks WHERE plan_id<>? "
            "ORDER BY ts", (str(plan_id),)).fetchall()
    aus = []
    for r in rows:
        if aelter_als is not None and float(r["ts"]) < float(aelter_als):
            continue
        aus.append({"tid": int(r["type_id"]), "runs": int(r["runs"] or 0),
                    "reaktion": bool(r["reaktion"]), "ts": float(r["ts"])})
    return aus


def run_klicks_loeschen(plan_id) -> int:
    """Alle gemerkten Klicks eines Plans entfernen (Plan geloescht, oder der
    Plan wird neu aufgesetzt - alte Klicks duerfen dann nichts mehr binden)."""
    if plan_id is None:
        return 0
    init_run_klicks()
    with _conn() as c:
        cur = c.execute("DELETE FROM run_klicks WHERE plan_id=?",
                        (str(plan_id),))
        return cur.rowcount


def run_klicks_aufraeumen(vor_ts) -> int:
    """Klicks entfernen, die aelter sind als `vor_ts` - sie koennen keinen
    Job mehr binden (s. KLICK_FENSTER_SEK). Haelt die Tabelle klein."""
    init_run_klicks()
    with _conn() as c:
        cur = c.execute("DELETE FROM run_klicks WHERE ts < ?", (float(vor_ts),))
        return cur.rowcount


def init_favorites():
    with _conn() as c:
        c.execute(
            """CREATE TABLE IF NOT EXISTS favorites (
                   id INTEGER PRIMARY KEY AUTOINCREMENT,
                   kind TEXT, name TEXT,
                   region_id INTEGER, station_id INTEGER,
                   structure_id INTEGER, character_id INTEGER)""")
        # (emm1498) NUR GEFUNDEN ODER SELBST ALS HUB GEWAEHLT? Nutzer
        # 19.12.2026: "ich wollte strukturen zum bauen hinzufuegen keine
        # neuen Tradehubs, Tradhubs hinzufuegen hat seinen eigenen Button
        # oben neben Global Hub Dropdown. so solls sein". Die Suche markiert
        # ihre Funde seit Sitzung 17 mit `discovered` - gespeichert wurde
        # das Merkmal aber NIE (keine Spalte), also stand jeder Fund in
        # allen Hub-Listen. Alte Zeilen bekommen 0 = Hub, wie sie es bisher
        # waren: fuer bestehende Nutzer verschwindet nichts.
        cols = [r[1] for r in c.execute("PRAGMA table_info(favorites)").fetchall()]
        if "discovered" not in cols:
            c.execute("ALTER TABLE favorites ADD COLUMN discovered INTEGER DEFAULT 0")


def _favorite_schluessel(fav) -> tuple:
    """Woran man einen Ort wiedererkennt: Art + Struktur- ODER Stations-ID."""
    return (fav.get("kind"), fav.get("structure_id") or 0, fav.get("station_id") or 0)


def _verlinkte_charaktere() -> set:
    try:
        return {int(c["character_id"]) for c in list_characters()}
    except Exception:
        return set()


def add_favorite(fav: dict) -> bool:
    """Ort merken. Gibt False zurueck, wenn derselbe Ort (Art + ID) schon
    drin ist - Nutzer 19.09.2026: "falls man aus Versehen einen Hub doppelt
    hinzugefuegt hat". Vorher stand er dann zweimal im Dropdown.

    DER CHARAKTER ZAEHLT MIT: bei einer Struktur ruft der gemerkte Charakter
    das Orderbuch ab (Docking-Zugang). Ist der alte Eintrag an einen NICHT
    mehr verlinkten Charakter gebunden und der neue an einen verlinkten,
    wird der Eintrag auf den neuen Charakter umgeschrieben statt abgelehnt.

    `discovered` (emm1498): True = der Ort wurde nur GEFUNDEN (Suche nach
    Material/Orders) - er ist ein Ort zum Verknuepfen, kein Handels-Hub
    (`hub_favorites` laesst ihn aus). Wer denselben Ort spaeter SELBST
    hinzufuegt ("+" neben dem Hub), macht ihn damit zum Hub; ein Fund
    macht aus einem Hub nie wieder einen blossen Ort."""
    init_favorites()
    _entdeckt = 1 if fav.get("discovered") else 0
    _neu = _favorite_schluessel(fav)
    if _neu[1] or _neu[2]:
        _da = _verlinkte_charaktere()
        for _alt in list_favorites():
            if _favorite_schluessel(_alt) == _neu:
                _alt_cid = int(_alt.get("character_id") or 0)
                _neu_cid = int(fav.get("character_id") or 0)
                if _alt_cid not in _da and _neu_cid in _da and _neu_cid != _alt_cid:
                    with _conn() as c:
                        c.execute("UPDATE favorites SET character_id=?, name=? WHERE id=?",
                                  (_neu_cid, fav.get("name") or _alt.get("name"), _alt["id"]))
                if not _entdeckt and int(_alt.get("discovered") or 0):
                    with _conn() as c:      # emm1498: selbst gewaehlt -> Hub
                        c.execute("UPDATE favorites SET discovered=0 WHERE id=?",
                                  (_alt["id"],))
                return False
    with _conn() as c:
        c.execute(
            "INSERT INTO favorites(kind,name,region_id,station_id,structure_id,"
            "character_id,discovered) VALUES (?,?,?,?,?,?,?)",
            (fav["kind"], fav["name"], fav.get("region_id"), fav.get("station_id"),
             fav.get("structure_id"), fav.get("character_id"), _entdeckt))
    return True


def remove_favorite(fav_id: int) -> None:
    """Gemerkten Ort (Struktur/Station) wieder aus der Liste nehmen."""
    init_favorites()
    with _conn() as c:
        c.execute("DELETE FROM favorites WHERE id=?", (int(fav_id),))


def dedupe_favorites() -> int:
    """Doppelte Orte aus frueheren Fassungen (ohne Doppel-Sperre) einmalig
    bereinigen. Es BLEIBT der Eintrag, dessen Charakter noch verlinkt ist
    (er ruft das Orderbuch ab) - bei mehreren der aelteste. Gibt die Zahl
    der entfernten Eintraege zurueck."""
    init_favorites()
    _da = _verlinkte_charaktere()
    gruppen = {}
    for f in sorted(list_favorites(), key=lambda r: r["id"]):
        k = _favorite_schluessel(f)
        if not (k[1] or k[2]):
            continue
        gruppen.setdefault(k, []).append(f)
    weg = []
    for k, eintraege in gruppen.items():
        if len(eintraege) < 2:
            continue
        behalten = next((e for e in eintraege
                         if int(e.get("character_id") or 0) in _da), eintraege[0])
        weg += [e["id"] for e in eintraege if e["id"] != behalten["id"]]
    for i in weg:
        remove_favorite(i)
    return len(weg)


def list_favorites() -> list:
    init_favorites()
    with _conn() as c:
        return [dict(r) for r in c.execute("SELECT * FROM favorites ORDER BY name")]


def hub_favorites() -> list:
    """Die gemerkten Orte, die HANDELS-HUBS sind (emm1498): alles ausser den
    nur gefundenen (`discovered`). EINE Stelle fuer jede Hub-Liste (Global
    Hub, Regional Trading, Firesales, Market stats). Wer ALLE Orte braucht -
    Verknuepfen einer Bau-Struktur, Bau-Ort-Waehler, Namen nachschlagen -
    nimmt weiter `list_favorites`."""
    return [f for f in list_favorites() if not f.get("discovered")]


# ---- shopping list ----------------------------------------------------------
def init_shopping():
    """'done' ist eine Altlast: das Abhaken-Feature im Einkaufswagen wurde
    entfernt. Die Spalte bleibt nur für die Kompatibilität bestehender
    Datenbanken stehen und wird nicht mehr gelesen oder geschrieben."""
    with _conn() as c:
        c.execute(
            """CREATE TABLE IF NOT EXISTS shopping (
                   id INTEGER PRIMARY KEY AUTOINCREMENT,
                   type_id INTEGER, name TEXT, qty INTEGER,
                   buy_price REAL, sell_price REAL, done INTEGER DEFAULT 0,
                   source TEXT DEFAULT '')""")
        # migrate older DBs that predate the 'done' / 'source' columns
        cols = [r[1] for r in c.execute("PRAGMA table_info(shopping)").fetchall()]
        if "done" not in cols:
            c.execute("ALTER TABLE shopping ADD COLUMN done INTEGER DEFAULT 0")
        if "source" not in cols:
            c.execute("ALTER TABLE shopping ADD COLUMN source TEXT DEFAULT ''")
        if "sugg_qty" not in cols:
            c.execute("ALTER TABLE shopping ADD COLUMN sugg_qty INTEGER DEFAULT 0")
        # GEKAUFTES ABZIEHEN (emm980): `seit` = wann die Zeile angelegt wurde
        # (ISO, UTC - nur Kaeufe DANACH zaehlen), `tx_bis` = hoechste schon
        # abgezogene transaction_id (kein Kauf wird zweimal abgezogen).
        if "seit" not in cols:
            c.execute("ALTER TABLE shopping ADD COLUMN seit TEXT")
        if "tx_bis" not in cols:
            c.execute("ALTER TABLE shopping ADD COLUMN tx_bis INTEGER DEFAULT 0")
        # (emm1802) `tx_weg` = die schon abgezogenen transaction_ids (JSON).
        # ERSETZT `tx_bis`: die Wallets der Charaktere kommen zu verschiedenen
        # Zeiten - ein frueherer Kauf, der spaeter gemeldet wurde, lag unter
        # der hoechsten Nummer und wurde NIE abgezogen (zu viel gekauft).
        # `abzug_ab` = ab wann Kaeufe zaehlen, seit die Menge neu gesetzt
        # wurde (`update_shopping`); leer = `seit`.
        if "tx_weg" not in cols:
            c.execute("ALTER TABLE shopping ADD COLUMN tx_weg TEXT DEFAULT ''")
        if "abzug_ab" not in cols:
            c.execute("ALTER TABLE shopping ADD COLUMN abzug_ab TEXT DEFAULT ''")
        # HERKUNFT (emm1538): aus welchem Handels-Reiter die Zeile kam
        # (`HERKUNFT_TABS`). Eigene Spalte, weil `source` zugleich die
        # KAUFART ist und sich umstellen laesst (emm973) - und weil auch
        # Bauplan-Zeilen "daytrade" tragen (emm1257). Vorhandene Zeilen aus
        # Swing Trade und Regional Trading sind eindeutig und werden einmal
        # uebernommen.
        if "herkunft" not in cols:
            c.execute("ALTER TABLE shopping ADD COLUMN herkunft TEXT DEFAULT ''")
            c.execute("UPDATE shopping SET herkunft=source "
                      "WHERE source IN ('swing', 'region')")
        # GRENZEN (emm1677): was der Handels-Reiter beim Hinzufuegen wusste -
        # Zielregion, Absatz dort, hoechster lohnender Kaufpreis (JSON, s.
        # `sh_grenzen`). Ohne sie rechnete "Suggested quantity" mit dem
        # Absatz am Hub oben.
        if "grenzen" not in cols:
            c.execute("ALTER TABLE shopping ADD COLUMN grenzen TEXT DEFAULT ''")
        # ... und was davon GEKAUFT wurde, je Item (das Portfolio zeigt es).
        c.execute(
            """CREATE TABLE IF NOT EXISTS kauf_herkunft (
                   type_id INTEGER PRIMARY KEY, herkunft TEXT, ts TEXT)""")
        # (emm1900) WELCHER KAUF WAR FUER DEN HANDEL, Stueck je Transaktion
        # (`zeile` = `seit` der Zeile, fuer die er zaehlt) - und die Zeilen,
        # die er aus der Liste genommen hat: die Wallet meldet einen Kauf bis
        # zu einer Stunde spaeter, eine eigene Buy-Order fuellt sich Tage
        # danach.
        c.execute(
            """CREATE TABLE IF NOT EXISTS handel_kauf (
                   transaction_id INTEGER, character_id INTEGER,
                   type_id INTEGER, menge INTEGER, zeile TEXT,
                   PRIMARY KEY (transaction_id, character_id, zeile))""")
        c.execute("CREATE INDEX IF NOT EXISTS idx_handel_kauf "
                  "ON handel_kauf (type_id)")
        c.execute(
            """CREATE TABLE IF NOT EXISTS shopping_weg (
                   type_id INTEGER, qty INTEGER, herkunft TEXT, seit TEXT,
                   abzug_ab TEXT, tx_bis INTEGER, tx_weg TEXT, bis TEXT,
                   row_key TEXT)""")
        # FAVORITEN-ITEMS (emm962). Eigene Tabelle `item_favoriten` - die
        # Tabelle `favorites` gehoert den HUBS (Strukturen), nicht verwechseln.
        c.execute(
            """CREATE TABLE IF NOT EXISTS item_favoriten (
                   type_id INTEGER PRIMARY KEY, name TEXT, ts REAL)""")
        # (emm1680) Menge und Kaufart je Favorit - die Favoriten sind ein
        # zweiter Reiter der Shopping list mit denselben Funktionen.
        # qty NULL = nie eingestellt (dann gilt der Vorschlag).
        cols = [r[1] for r in c.execute("PRAGMA table_info(item_favoriten)")]
        for _sp, _typ in (("qty", "INTEGER"), ("source", "TEXT DEFAULT ''")):
            if _sp not in cols:
                c.execute(f"ALTER TABLE item_favoriten ADD COLUMN {_sp} {_typ}")


# Die Favoriten tragen in der Shopping list die id FAV_BASIS + type_id
# (Listen-Zeilen: 1, 2, 3 ...; Bauplan-Zeilen: negativ). `update_shopping`
# und `remove_shopping` erkennen sie daran - so arbeiten alle Knoepfe der
# Liste ohne Sonderfall auch auf Favoriten.
FAV_BASIS = 2_000_000_000


def ist_fav_id(row_id) -> bool:
    return isinstance(row_id, int) and row_id > FAV_BASIS


def fav_zeilen() -> list:
    """Die Favoriten als Zeilen wie `list_shopping()` (emm1680)."""
    init_shopping()
    with _conn() as c:
        rows = c.execute(
            "SELECT type_id, name, qty, source FROM item_favoriten "
            "ORDER BY name COLLATE NOCASE, type_id").fetchall()
    return [{"id": FAV_BASIS + int(r["type_id"]), "type_id": int(r["type_id"]),
             "name": r["name"] or str(r["type_id"]), "qty": r["qty"],
             "buy_price": 0.0, "sell_price": 0.0, "done": 0,
             "source": r["source"] or "", "sugg_qty": 0, "herkunft": "",
             "grenzen": "", "fav": True} for r in rows]


def fav_leeren():
    init_shopping()
    with _conn() as c:
        c.execute("DELETE FROM item_favoriten")


def fav_items() -> list:
    """Favoriten-Items [{type_id, name}], alphabetisch (emm962)."""
    try:
        with _conn() as c:
            rows = c.execute(
                "SELECT type_id, name FROM item_favoriten "
                "ORDER BY name COLLATE NOCASE, type_id").fetchall()
    except sqlite3.OperationalError:
        return []                  # Tabelle noch nicht angelegt
    return [{"type_id": int(r["type_id"]), "name": r["name"] or str(r["type_id"])}
            for r in rows]


def fav_item_dazu(type_id, name, qty=None) -> bool:
    """Item in die Favoriten. False, wenn es schon drin stand (kein
    Doppel - type_id ist der Schluessel)."""
    init_shopping()
    with _conn() as c:
        cur = c.execute(
            "INSERT OR IGNORE INTO item_favoriten(type_id, name, ts, qty) "
            "VALUES (?,?,?,?)",
            (int(type_id), item_name_rein(name) or str(name or type_id),
             time.time(), int(qty) if qty else None))
        return cur.rowcount > 0


def fav_item_weg(type_id) -> bool:
    """Item aus den Favoriten nehmen. False, wenn es nicht drin stand."""
    try:
        with _conn() as c:
            cur = c.execute("DELETE FROM item_favoriten WHERE type_id=?",
                            (int(type_id),))
            return cur.rowcount > 0
    except sqlite3.OperationalError:
        return False


# ANZEIGE-MARKER, die nie in einen Item-Namen gehoeren (emm359, Nutzer:
# EVE-Multibuy meldete "Could not be interpreted: ⚠ Curator I 166" - der
# Swing-Tab schreibt "⚠ " vor verdaechtige Items, und genau dieser Zellentext
# landete als Name in der Einkaufsliste).
_NAME_MARKER = "\u2605\u26a0\u2197\u26a1\u2713\ufe0f\u25cf\u2022"


def item_name_rein(name) -> str:
    """Item-Name ohne vorangestellte Anzeige-Marker (★ ⚠ ↗ ⚡ ✓ ● •) und
    ohne Rand-Leerzeichen - so, wie EVE ihn im Multibuy versteht. Rein.
    (emm1862) Auch ohne unsere Hinweise dahinter: "(order running)" und
    "(for a build plan)" gingen sonst mit in Suche, Favoriten und Verlauf."""
    s = str(name or "").strip()
    if s.endswith(")"):
        from .sprache import t
        for h in (t("(order running)"), t("(order running: {n})").split("{")[0],
                  t("(for a build plan)")):
            i = s.rfind(" " + h)
            if i > 0:
                s = s[:i].rstrip()
    while s and (s[0] in _NAME_MARKER or s[0].isspace()):
        s = s[1:]
    return s.strip()


def hangar_name(zeile) -> str:
    """Item-Name aus EINER Zeile einer Ingame-Hangar-Kopie (Strg+C).

    Erste Tab-Spalte, ohne das Sternchen am Ende (emm428, Discord: die
    Verkaufsliste bekam "'Arbalest' Rocket Launcher I*" und fand das Item
    nicht -> Preis "?"). WOHER das "*" kommt, ist NICHT geklaert: die
    Vermutung "unverpackt" war FALSCH (Discord-Nutzer: 25 frisch in Jita
    gekaufte, gestapelte Items). Sein Verkaufsfenster zeigte auch den
    STATIONSNAMEN mit "*" ("Caldari Navy Montagewerk*", deutscher Client,
    englische Item-Namen) - Verdacht: eine Anzeige-/Spracheinstellung des
    Clients. Im Item-Namen selbst kommt "*" nie vor. Der Bestands-Import im
    Bauplan streift es laengst ab.
    """
    s = str(zeile or "").split("\t")[0].strip()
    while s.endswith("*"):
        s = s[:-1].rstrip()
    return s


# Die Handels-Reiter, deren Namen das Portfolio als Herkunft zeigt (emm1538).
HERKUNFT_TABS = ("daytrade", "swing", "region")


def sh_grenzen(row) -> dict:
    """Die beim Hinzufuegen gemerkten Grenzen einer Zeile der Shopping list
    (emm1677), {} wenn es keine gibt (von Hand, Daytrade, alte Zeilen)."""
    try:
        g = json.loads((row or {}).get("grenzen") or "{}")
    except (TypeError, ValueError):
        return {}
    return g if isinstance(g, dict) else {}


# Ruft das Fenster, sobald etwas auf die Einkaufsliste kommt (emm1731) -
# EINE Stelle statt siebzehn. Nur fuers Bild, nie fuer eine Rechnung.
EINKAUF_MELDER = None


def add_shopping(type_id, name, qty, buy=0.0, sell=0.0, source="", sugg_qty=0,
                 herkunft="", grenzen=None):
    """Add qty of an item. If the item is already on the list, the quantity is
    accumulated into the existing row (multibuy-style merge). The 'source'
    (daytrade / swing / …) of an existing row is kept, not overwritten.
    'sugg_qty' is the daily-volume-based suggested quantity, stored so the
    shopping list can apply it later per button.
    `herkunft` (emm1538) = der Handels-Reiter, aus dem die Zeile kommt
    (`HERKUNFT_TABS`), sonst "". Eine Zeile, die schon eine Herkunft hat,
    behaelt sie. `grenzen` (emm1677) gehoeren zur Herkunft und werden nur
    mit ihr gesetzt."""
    herkunft = herkunft if herkunft in HERKUNFT_TABS else ""
    _gr = json.dumps(grenzen) if (grenzen and herkunft) else ""
    name = item_name_rein(name)
    init_shopping()
    with _conn() as c:
        row = c.execute("SELECT id, qty FROM shopping WHERE type_id=?",
                        (type_id,)).fetchone()
        if row:
            if sugg_qty:
                c.execute("UPDATE shopping SET qty=qty+?, sugg_qty=? WHERE id=?",
                          (qty, sugg_qty, row["id"]))
            else:
                c.execute("UPDATE shopping SET qty=qty+? WHERE id=?", (qty, row["id"]))
            if herkunft:
                c.execute("UPDATE shopping SET herkunft=?, grenzen=? WHERE id=? "
                          "AND (herkunft IS NULL OR herkunft='')",
                          (herkunft, _gr, row["id"]))
        else:
            c.execute("INSERT INTO shopping(type_id,name,qty,buy_price,sell_price,"
                      "source,sugg_qty,seit,herkunft,grenzen) "
                      "VALUES (?,?,?,?,?,?,?,?,?,?)",
                      (type_id, name, qty, buy, sell, source, sugg_qty,
                       _utc_iso_jetzt(), herkunft, _gr))
    if EINKAUF_MELDER is not None:
        EINKAUF_MELDER(type_id)


def _sh_kaeufe(c, r):
    """(Kaeufe des Items seit dem Anlegen der Zeile `r` bzw. seit ihrer neu
    gesetzten Menge, schon abgezogene transaction_ids) - EINE Lesung fuers
    Abziehen (emm980/emm1802) und fuer die Handels-Kaeufe (emm1900)."""
    try:
        weg = {int(x) for x in json.loads(r["tx_weg"] or "[]")}
    except (TypeError, ValueError):
        weg = set()
    kaeufe = c.execute(
        "SELECT transaction_id AS tx, quantity AS menge, character_id AS cid, "
        "date, unit_price AS preis FROM transactions "
        "WHERE type_id=? AND is_buy=1 AND date>=? ORDER BY date, tx",
        (r["type_id"], max(r["seit"], r["abzug_ab"] or ""))).fetchall()
    if not weg and int(r["tx_bis"] or 0):   # Zeile von vor emm1802
        weg = {int(k["tx"]) for k in kaeufe if int(k["tx"]) <= int(r["tx_bis"])}
    return kaeufe, weg


def _plan_order_preise(c, type_id, plan_orders):
    """{(character_id, Preis)} der Buy-Orders dieses Items, die einem Bauplan
    gehoeren (emm1900): was zu diesem Preis gekauft wurde, ist seins."""
    if not plan_orders:
        return set()
    return {(int(o["character_id"]), round(float(o["price"] or 0), 2))
            for o in c.execute(
                "SELECT character_id, price, order_id FROM order_history "
                "WHERE is_buy_order=1 AND type_id=?", (type_id,))
            if int(o["order_id"]) in plan_orders}


def _handel_kaeufe_zeile(c, r, bis, plan_orders):
    """DIE KAEUFE EINER ZEILE AUS DAYTRADE / SWING TRADE / REGIONAL TRADING
    ALS HANDEL MERKEN (emm1900) - hoechstens so viele Stueck, wie sie noch
    verlangt; jedes Stueck eines Kaufs gehoert nur EINER Zeile. Zaehlt nicht:
    was eine Order gefuellt hat, die er einem Bauplan zugeordnet hat
    (`plan_orders`). `bis` = wann die Zeile aus der Liste genommen wurde:
    danach zaehlen nur noch Kaeufe ueber eigene Buy-Orders, die er bis dahin
    gestellt hatte, hoechstens ihre gefuellte Menge.
    -> Zeitpunkt des juengsten gemerkten Kaufs oder None."""
    kaeufe, weg = _sh_kaeufe(c, r)
    if not kaeufe:
        return None
    fremd = _plan_order_preise(c, r["type_id"], plan_orders)
    gefuellt = {}           # cid -> Stueck, die nach `bis` noch zaehlen
    if bis:
        for o in c.execute(
                "SELECT h.character_id AS cid, h.order_id AS oid, "
                "h.volume_total - h.volume_remain AS voll, "
                "COALESCE(e.issued, h.issued) AS ab FROM order_history h "
                "LEFT JOIN order_erst_issued e ON e.order_id=h.order_id "
                "WHERE h.is_buy_order=1 AND h.type_id=? "
                "AND COALESCE(h.duration, 1)>0", (r["type_id"],)):
            if (int(o["oid"]) not in plan_orders and int(o["voll"] or 0) > 0
                    and r["row_key"] == r["seit"]
                    and r["seit"] <= str(o["ab"] or "") <= bis):
                gefuellt[int(o["cid"])] = (
                    gefuellt.get(int(o["cid"]), 0) + int(o["voll"]))
    schon = {}              # (tx, cid) -> {Zeile: Stueck}
    for h in c.execute("SELECT * FROM handel_kauf WHERE type_id=?",
                       (r["type_id"],)):
        schon.setdefault((int(h["transaction_id"]), int(h["character_id"])),
                         {})[h["zeile"]] = int(h["menge"])
    frei, letzter = int(r["qty"] or 0), None
    offen = []
    for k in kaeufe:
        key = (int(k["tx"]), int(k["cid"]))
        meins = schon.get(key, {}).get(r["row_key"], 0)
        if meins:
            gefuellt[key[1]] = gefuellt.get(key[1], 0) - meins
            letzter = k["date"]
            if key[0] not in weg:       # abgezogenes steckt schon in `qty`
                frei -= meins
        elif key[0] not in weg:
            offen.append((k, key))
    for k, key in offen:
        if (key[1], round(float(k["preis"] or 0), 2)) in fremd:
            continue
        n = min(frei, int(k["menge"] or 0) - sum(schon.get(key, {}).values()))
        if bis and k["date"] > bis:
            n = min(n, gefuellt.get(key[1], 0))
        if n <= 0:
            continue
        c.execute("INSERT OR IGNORE INTO handel_kauf VALUES (?,?,?,?,?)",
                  (key[0], key[1], int(r["type_id"]), n, r["row_key"]))
        frei -= n
        gefuellt[key[1]] = gefuellt.get(key[1], 0) - n
        letzter = k["date"]
    return letzter


def handel_kaeufe() -> dict:
    """{(transaction_id, character_id): Stueck}, die fuer den HANDEL gekauft
    wurden (emm1900) - sie gehoeren keinem Bauplan."""
    init_shopping()
    with _conn() as c:
        return {(int(r["t"]), int(r["c"])): int(r["n"]) for r in c.execute(
            "SELECT transaction_id AS t, character_id AS c, SUM(menge) AS n "
            "FROM handel_kauf GROUP BY transaction_id, character_id")}


def handel_bestand() -> dict:
    """{(type_id, character_id, ort): Stueck}, die fuer den Handel gekauft und
    dort noch nicht wieder verkauft sind (emm1900)."""
    init_shopping()
    aus = {}
    try:
        with _conn() as c:
            for r in c.execute(
                    "SELECT h.type_id AS t, h.character_id AS c, "
                    "x.location_id AS o, SUM(h.menge) AS n, MIN(x.date) AS ab "
                    "FROM handel_kauf h JOIN transactions x "
                    "ON x.transaction_id=h.transaction_id "
                    "AND x.character_id=h.character_id "
                    "GROUP BY h.type_id, h.character_id, x.location_id"
                    ).fetchall():
                weg = c.execute(
                    "SELECT SUM(quantity) AS n FROM transactions WHERE "
                    "type_id=? AND character_id=? AND location_id=? "
                    "AND is_buy=0 AND date>=?",
                    (r["t"], r["c"], r["o"], r["ab"])).fetchone()["n"] or 0
                if int(r["n"]) > int(weg):
                    aus[(int(r["t"]), int(r["c"]), int(r["o"] or 0))] = (
                        int(r["n"]) - int(weg))
    except sqlite3.OperationalError as e:
        if "no such table" not in str(e):
            raise                  # der Aufrufer schreibt es ins Protokoll
        return {}                  # Tabelle `transactions` noch nicht da
    return aus


def kauf_herkunft_nachtragen(plan_orders=()) -> int:
    """WOHER KAM, WAS GEKAUFT WURDE? (emm1538, Nutzer 22.12.2026: "wenn man
    Items ueber Daytrade tab auf shoppingliste gemacht hat und dann die Items
    kauft dass sie als Daytrade getaggt weden /swingtrade und Regional
    Trade").

    Je Zeile der Shopping list MIT Herkunft: gibt es einen KAUF dieses Items
    nach dem Anlegen der Zeile (`date >= seit`, alle verknuepften
    Charaktere), merkt sich `kauf_herkunft` fuer das Item diese Herkunft -
    die JUENGSTE gewinnt. Unabhaengig vom Abziehen (emm980, abschaltbar) und
    deshalb VOR ihm zu rufen: eine fertig gekaufte Zeile verschwindet dort.
    GRENZE wie bei emm980: das Wallet sagt nicht, WOFUER gekauft wurde.
    Seit emm1900 dazu je KAUF, wie viele Stueck fuer den Handel waren
    (`_handel_kaeufe_zeile`) - auch fuer Zeilen, die er schon aus der Liste
    genommen hat. -> Anzahl nachgetragener Items."""
    init_shopping()
    init_order_history()
    init_order_erst_issued()
    plan_orders = {int(o) for o in plan_orders or ()}
    n = 0
    try:
        with _conn() as c:
            # NUR SCHREIBEN, WENN ES ETWAS GIBT: ein DELETE holt sich auch
            # ohne Treffer die Schreibsperre. GEMESSEN: speichert im
            # Hintergrund gerade ein anderer Faden, stand das Fenster so
            # lange still (3 s Speichern = 2,7 s Haenger).
            _alt = (_utc_iso_jetzt(-SH_WEG_TAGE * 86400),)
            if c.execute("SELECT 1 FROM shopping_weg WHERE bis<? LIMIT 1",
                         _alt).fetchone():
                c.execute("DELETE FROM shopping_weg WHERE bis<?", _alt)
            _sp = "type_id, herkunft, seit, qty, abzug_ab, tx_bis, tx_weg"
            rows = c.execute(
                f"SELECT {_sp}, bis, row_key FROM shopping_weg UNION ALL "
                f"SELECT {_sp}, '' AS bis, seit AS row_key FROM shopping "
                "WHERE herkunft IS NOT NULL AND herkunft<>'' "
                "AND seit IS NOT NULL AND seit<>'' ORDER BY seit").fetchall()
            for r in rows:
                if r["herkunft"] not in HERKUNFT_TABS:
                    continue
                _d1900 = _handel_kaeufe_zeile(c, r, r["bis"], plan_orders)
                s = {"d": _d1900} if r["bis"] else c.execute(
                    "SELECT MAX(date) AS d FROM transactions "
                    "WHERE type_id=? AND is_buy=1 AND date>=?",
                    (r["type_id"], r["seit"])).fetchone()
                if not s or not s["d"]:
                    continue
                n += 1
                _da = c.execute(            # steht schon da: nicht schreiben
                    "SELECT herkunft, ts FROM kauf_herkunft WHERE type_id=?",
                    (int(r["type_id"]),)).fetchone()
                if _da is not None and (
                        str(_da["ts"] or "") > s["d"] or (
                            _da["ts"], _da["herkunft"]) == (
                            s["d"], r["herkunft"])):
                    continue
                c.execute(
                    "INSERT INTO kauf_herkunft(type_id, herkunft, ts) "
                    "VALUES (?,?,?) ON CONFLICT(type_id) DO UPDATE SET "
                    "herkunft=excluded.herkunft, ts=excluded.ts "
                    "WHERE excluded.ts >= kauf_herkunft.ts",
                    (int(r["type_id"]), r["herkunft"], s["d"]))
    except sqlite3.OperationalError as e:
        if "no such table" not in str(e):
            raise                  # der Aufrufer schreibt es ins Protokoll
        return 0                   # Tabelle `transactions` noch nicht da
    return n


def kauf_herkunft_alle() -> dict:
    """{type_id: Herkunft} - was `kauf_herkunft_nachtragen` gemerkt hat."""
    try:
        with _conn() as c:
            return {int(r["type_id"]): r["herkunft"] for r in c.execute(
                "SELECT type_id, herkunft FROM kauf_herkunft")
                if r["herkunft"] in HERKUNFT_TABS}
    except sqlite3.OperationalError:
        return {}


SH_WEG_TAGE = 95           # so lange kann eine Buy-Order hoechstens laufen (90)


def _utc_iso_jetzt(plus_s=0) -> str:
    """Jetzt als ISO-Zeit in UTC - dasselbe Format wie `transactions.date`
    (ESI: 2026-11-22T10:15:00Z), damit beide als Text vergleichbar sind."""
    import datetime as _dt
    return (_dt.datetime.now(_dt.timezone.utc) + _dt.timedelta(
        seconds=plus_s)).strftime("%Y-%m-%dT%H:%M:%SZ")


def shopping_kaeufe_abziehen(jetzt_iso=None, plan_orders=()) -> list:
    """GEKAUFTES VON DER EINKAUFSLISTE ABZIEHEN (emm980, Nutzer 22.11.2026:
    "3. ja auch shopping list" - "pruefe dann bauen").

    Je Zeile: alle KAEUFE dieses Items aus dem Wallet (alle verknuepften
    Charaktere), die NACH dem Anlegen der Zeile liegen (`date >= seit`, bzw.
    nach der letzten neu gesetzten Menge: `abzug_ab`) und noch nicht
    abgezogen wurden (`tx_weg`, jede Transaktion einzeln - emm1802). Die
    Menge sinkt um das Gekaufte; ist nichts mehr uebrig, verschwindet die
    Zeile.

    Eine Zeile ohne `seit` (aus der Zeit vor emm980) bekommt beim ersten
    Lauf `jetzt` - fuer sie zaehlen also nur Kaeufe ab jetzt, nie alte.

    Rueckgabe [{type_id, name, bought, rest, entfernt}] der veraenderten
    Zeilen. GRENZE (dem Nutzer gesagt): das Wallet sagt nicht, WOFUER
    gekauft wurde - ein Kauf desselben Items fuer etwas anderes zaehlt mit."""
    init_shopping()
    # emm1538: VOR dem Loeschen fertiger Zeilen
    kauf_herkunft_nachtragen(plan_orders)
    plan_orders = {int(o) for o in plan_orders or ()}
    jetzt = jetzt_iso or _utc_iso_jetzt()
    out = []
    with _conn() as c:
        rows = c.execute(
            "SELECT id, type_id, name, qty, seit, tx_bis, tx_weg, abzug_ab "
            "FROM shopping").fetchall()
        for r in rows:
            if not r["seit"]:
                c.execute("UPDATE shopping SET seit=? WHERE id=?",
                          (jetzt, r["id"]))
                continue
            kaeufe, weg = _sh_kaeufe(c, r)
            neu = [k for k in kaeufe if int(k["tx"]) not in weg]
            # (emm1902) FUER EINEN BAUPLAN GEKAUFT nimmt der Handelsliste
            # nichts weg. GEMESSEN: 1000 auf der Handelsliste, die Buy-Order
            # eines Plans fuellt 595 - es blieben 405 stehen, zu wenig. Die
            # Kaeufe gelten als erledigt: faellt der Plan spaeter weg, zieht
            # sie auch dann niemand ab.
            _plan = _plan_order_preise(c, r["type_id"], plan_orders)
            gekauft = sum(int(k["menge"] or 0) for k in neu
                          if (int(k["cid"]), round(float(k["preis"] or 0), 2))
                          not in _plan)
            if gekauft <= 0:
                if neu:
                    c.execute("UPDATE shopping SET tx_weg=? WHERE id=?",
                              (json.dumps(sorted(
                                  weg | {int(k["tx"]) for k in neu})),
                               r["id"]))
                continue
            rest = int(r["qty"] or 0) - gekauft
            if rest <= 0:
                c.execute("DELETE FROM shopping WHERE id=?", (r["id"],))
            else:
                c.execute("UPDATE shopping SET qty=?, tx_weg=? WHERE id=?",
                          (rest, json.dumps(sorted(
                              weg | {int(k["tx"]) for k in neu})), r["id"]))
            out.append({"type_id": int(r["type_id"]), "name": r["name"],
                        "bought": gekauft, "rest": max(0, rest),
                        "entfernt": rest <= 0})
    return out


def list_shopping():
    init_shopping()
    with _conn() as c:
        return [dict(r) for r in c.execute("SELECT * FROM shopping ORDER BY id")]


def update_shopping(row_id, **fields):
    """Felder einer Zeile setzen.

    EINE NEU GESETZTE MENGE GILT AB JETZT (emm1802): "qty" setzt `abzug_ab`.
    GEMESSEN: 100 auf der Liste, 40 gekauft, die Wallet meldet es noch nicht,
    er stellt selbst auf 60 - danach zog Eve MoMa die 40 noch einmal ab und
    zeigte 20, also zu wenig. `seit` bleibt stehen: daran haengt die Herkunft
    (`kauf_herkunft_nachtragen`)."""
    if not fields:
        return
    if "qty" in fields and not ist_fav_id(row_id):
        init_shopping()
        fields = {**fields, "abzug_ab": _utc_iso_jetzt()}
        with _conn() as c:
            _handel_vor_aenderung(c, row_id, int(fields["qty"] or 0))
    cols = ", ".join(f"{k}=?" for k in fields)
    if ist_fav_id(row_id):                                  # emm1680
        with _conn() as c:
            c.execute(f"UPDATE item_favoriten SET {cols} WHERE type_id=?",
                      (*fields.values(), row_id - FAV_BASIS))
        return
    with _conn() as c:
        c.execute(f"UPDATE shopping SET {cols} WHERE id=?",
                  (*fields.values(), row_id))


def remove_shopping(row_id):
    if ist_fav_id(row_id):                                  # emm1680
        fav_item_weg(row_id - FAV_BASIS)
        return
    init_shopping()
    with _conn() as c:
        _handels_zeilen_merken(c, " AND id=?", (row_id,))
        c.execute("DELETE FROM shopping WHERE id=?", (row_id,))


def _handel_vor_aenderung(c, row_id, neu):
    """Die Menge einer Handels-Zeile wird neu gesetzt: ihre Kaeufe zaehlen
    erst ab jetzt (`abzug_ab`). Was er bis dahin gekauft hat und die Wallet
    noch nicht zeigt, bleibt trotzdem Handel (emm1900)."""
    r = c.execute("SELECT * FROM shopping WHERE id=? AND herkunft<>'' "
                  "AND seit<>''", (row_id,)).fetchone()
    if r is None or max(r["seit"], r["abzug_ab"] or "") > _utc_iso_jetzt(-60):
        return                          # gerade erst: noch nichts gekauft
    alt = int(r["qty"] or 0)
    offen = (alt - neu if neu < alt else alt) - sum(
        int(h["menge"]) for h in c.execute(
            "SELECT h.menge FROM handel_kauf h JOIN transactions x "
            "ON x.transaction_id=h.transaction_id AND "
            "x.character_id=h.character_id WHERE h.zeile=? AND h.type_id=? "
            "AND x.date>=?", (r["seit"], r["type_id"],
                              max(r["seit"], r["abzug_ab"] or ""))))
    if offen > 0:
        _jetzt = _utc_iso_jetzt()
        c.execute("INSERT INTO shopping_weg VALUES (?,?,?,?,?,?,?,?,?)",
                  (r["type_id"], offen, r["herkunft"], r["seit"],
                   r["abzug_ab"], r["tx_bis"], r["tx_weg"], _jetzt,
                   r["seit"] + "|" + _jetzt))


def _handels_zeilen_merken(c, wo="", werte=()):
    """Was aus einem Handels-Reiter kam und jetzt aus der Liste geht, noch
    kennen, bis die Wallet seine Kaeufe zeigt (`shopping_weg`, emm1900)."""
    c.execute("INSERT INTO shopping_weg SELECT type_id, qty, herkunft, seit, "
              "abzug_ab, tx_bis, tx_weg, ?, seit FROM shopping WHERE herkunft<>'' "
              "AND seit<>''" + wo, (_utc_iso_jetzt(), *werte))


def clear_shopping():
    init_shopping()
    with _conn() as c:
        _handels_zeilen_merken(c)
        c.execute("DELETE FROM shopping")


def tx_synced_min(max_alter_s: float = 86400.0):
    """Wann die Wallet-Transaktionen ALLER Charaktere zuletzt geholt wurden
    (emm1409): der aelteste Abruf-Zeitpunkt - so weit zurueck ist die Wallet
    sicher vollstaendig. Charaktere, deren Abruf aelter als `max_alter_s`
    ist (Token abgelaufen, nie geholt), zaehlen nicht mit. None = unbekannt."""
    import time
    with _conn() as c:
        rows = c.execute("SELECT tx_synced_at FROM characters").fetchall()
    jetzt = time.time()
    zeiten = [float(r["tx_synced_at"]) for r in rows
              if r["tx_synced_at"] and jetzt - float(r["tx_synced_at"]) < max_alter_s]
    return min(zeiten) if zeiten else None


def tx_age_seconds():
    import time
    with _conn() as c:
        row = c.execute("SELECT MAX(tx_synced_at) AS u FROM characters").fetchone()
    if not row or not row["u"]:
        return None
    return time.time() - row["u"]


# ---- ignored containers (kept, not traded) ---------------------------------
def init_container_ignore():
    with _conn() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS container_ignore (
                         item_id INTEGER PRIMARY KEY)""")


def set_container_ignored(item_id, ignored: bool):
    init_container_ignore()
    with _conn() as c:
        if ignored:
            c.execute("INSERT OR IGNORE INTO container_ignore(item_id) VALUES (?)",
                      (item_id,))
        else:
            c.execute("DELETE FROM container_ignore WHERE item_id=?", (item_id,))


def ignored_containers() -> set:
    init_container_ignore()
    with _conn() as c:
        return {r["item_id"] for r in c.execute("SELECT item_id FROM container_ignore")}


# ---- item volumes (m3) cache -----------------------------------------------
_VOLUMEN_DA = set()       # Datenbanken, in denen die Tabelle sicher steht


def init_volumes():
    # (emm1821) Einmal je Datei: `cached_volumes` laeuft beim Zeichnen von
    # Portfolio und Sell list je Zeile - jedes Mal eine zweite Verbindung nur
    # fuer "gibt es die Tabelle schon".
    pfad = config.db_path()
    if pfad in _VOLUMEN_DA:
        return
    with _conn() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS type_volumes (
                         type_id INTEGER PRIMARY KEY, volume REAL)""")
    _VOLUMEN_DA.add(pfad)


def cached_volumes(type_ids) -> dict:
    if not type_ids:
        return {}

    def _lesen():
        init_volumes()
        with _conn() as c:
            q = "SELECT type_id, volume FROM type_volumes WHERE type_id IN (%s)" % \
                ",".join("?" * len(type_ids))
            return {r["type_id"]: r["volume"]
                    for r in _zeilen(c, q, list(type_ids), ("volume",))}
    try:
        return _lesen()
    except sqlite3.OperationalError:
        # Datei unter demselben Namen ausgetauscht (Sicherung zurueckgespielt)
        _VOLUMEN_DA.discard(config.db_path())
        return _lesen()


def save_volumes(mapping: dict):
    init_volumes()
    with _conn() as c:
        c.executemany("INSERT OR REPLACE INTO type_volumes(type_id,volume) VALUES(?,?)",
                      list(mapping.items()))


# ---- maintenance / cleanup --------------------------------------------------
def _table_count(c, table) -> int:
    try:
        return c.execute(f"SELECT COUNT(*) n FROM {table}").fetchone()["n"]
    except Exception:
        return 0


def db_stats() -> dict:
    """File size on disk plus row counts of the tables that actually grow, so
    the cleanup UI can show what is taking space."""
    import os
    path = config.db_path()
    size = 0
    for suffix in ("", "-wal", "-shm"):
        try:
            size += os.path.getsize(path + suffix)
        except OSError:
            pass
    with _conn() as c:
        counts = {t: _table_count(c, t) for t in
                  ("history", "market_snapshot", "transactions", "type_names")}
    return {"size_bytes": size, "counts": counts}


def clear_market_cache() -> dict:
    """Delete the self-healing market caches (per-item history + last hub scan).
    These are re-fetched automatically on the next scan, so this only costs a
    slower next run. Transactions, characters and the shopping list are kept.
    Runs VACUUM so the file on disk actually shrinks."""
    before = db_stats()["size_bytes"]
    with _conn() as c:
        for t in ("history", "history_meta", "market_snapshot", "scan_meta"):
            try:
                c.execute(f"DELETE FROM {t}")
            except Exception:
                pass
    # VACUUM must run outside a transaction / WAL checkpoint
    con = sqlite3.connect(config.db_path(), timeout=60)
    try:
        con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        con.execute("VACUUM")
    finally:
        con.close()
    after = db_stats()["size_bytes"]
    return {"freed_bytes": max(0, before - after), "size_bytes": after}


def prune_transactions(before_date: str) -> dict:
    """Delete transactions older than an ISO date (YYYY-MM-DD). Sensitive: very
    old buys are the cost basis for long-held items, so the UI warns first.
    Legt davor IMMER ein Backup an (gleiche Regel wie beim Charakter-Entfernen:
    alte Historie ist über ESI nicht wiederbeschaffbar)."""
    backup_db(reason="prune")
    with _conn() as c:
        cur = c.execute("DELETE FROM transactions WHERE date < ?", (before_date,))
        removed = cur.rowcount
    con = sqlite3.connect(config.db_path(), timeout=60)
    try:
        con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        con.execute("VACUUM")
    finally:
        con.close()
    return {"removed": removed, "size_bytes": db_stats()["size_bytes"]}
