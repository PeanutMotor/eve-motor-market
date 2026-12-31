"""Configuration, constants and persisted user settings."""
import json
import os
import re
import time as _time873      # emm873: Drosselung der Ordner-Pruefung

# ORDNERNAME FUER DIE NUTZERDATEN.
# BEWUSST EIN EIGENES WORT und nicht `APP_NAME` aus eve_trader/__init__.py,
# obwohl beide gerade gleich lauten: der Anzeigename darf sich jederzeit
# wieder aendern, der Datenordner NICHT einfach mit. Waeren sie gekoppelt,
# wuerde die naechste Umbenennung des Programms unbemerkt einen weiteren
# Umzug ausloesen - und jeder Umzug ist ein Risiko fuer die Daten.
DATENORDNER_NAME = "EVE Motor Market"

# Der Ordner hiess frueher so (alter Projektname). app_data_dir() benennt
# ihn EINMAL um. Dieser Eintrag darf NIE geloescht werden: sonst findet das
# Programm bei jedem, der noch nicht umgestiegen ist, seine Daten nicht mehr
# und startet scheinbar leer.
_ALTER_DATENORDNER_NAME = "EveTradeLedger"

# ---- Distribution ------------------------------------------------------------
# Paste YOUR Client-ID between the quotes to share the program with others.
# With it set, anyone who runs the app skips setup entirely and only logs in
# their own character. The Client-ID is NOT a secret (PKCE flow), so embedding
# it here is safe and intended.
EMBEDDED_CLIENT_ID = "6a34624f4e954d6e9f4e9c23aed3ff52"

# GitHub-Repository fuer die PROGRAMM-Update-Pruefung (Auftrag F4).
# Form: "KONTO/REPO". Der Kontoname darf kein Leerzeichen enthalten -
# aus "Peanut Motor" wird deshalb "PeanutMotor".
# Umbenennen ist spaeter unkritisch: GitHub leitet alte Adressen weiter,
# und geaendert werden muss nur diese eine Zeile.
GITHUB_REPO = "PeanutMotor/eve-motor-market"
# COMMUNITY-SERVER (Nutzer, Sitzung 17) - EINE Stelle; der Knopf in der
# Seitenleiste oeffnet ihn im Browser. Das Werkzeug verbindet sich NICHT
# selbst dorthin (deshalb in aa293 bei den Ausnahmen).
DISCORD_URL = "https://discord.gg/Atuqe6c2Rj"
# VIDEO-TUTORIALS (emm572, Nutzer 17.10.2026: "auf Youtube 5 Videos ... dass man
# mit einem Klick auf meinen Kanal kommt") - die Playlist in der richtigen
# Reihenfolge. Nur im BROWSER geoeffnet wie Discord (aa293-Ausnahme).
YOUTUBE_URL = "https://www.youtube.com/playlist?list=PLGq68NYj2yL8"

# ---- EVE SSO / ESI endpoints ------------------------------------------------
SSO_AUTHORIZE = "https://login.eveonline.com/v2/oauth/authorize/"
SSO_TOKEN = "https://login.eveonline.com/v2/oauth/token"
ESI_BASE = "https://esi.evetech.net/latest"

# Market data
FORGE_REGION = 10000002          # The Forge
JITA_STATION = 60003760          # Jita IV - Moon 4 - Caldari Navy Assembly Plant

# Core access rights – these are always requested and known to work.
DEFAULT_SCOPES = [
    "publicData",
    "esi-wallet.read_character_wallet.v1",
    "esi-markets.read_character_orders.v1",
]
# Optional, only added when the user enables inventory import.
ASSETS_SCOPE = "esi-assets.read_assets.v1"
# MATERIAL IN OFFENEN VERTRAEGEN (emm760; Vorarbeit emm745). Haengt am
# SELBEN Schalter wie ASSETS_SCOPE (use_assets): wer seinen Bestand von
# ESI lesen laesst, will auch wissen, wo er GERADE NICHT liegt - ein
# nicht angenommener Vertrag haelt die Ware fest, und ESI meldet sie
# dann in KEINER /assets/-Antwort (Nutzer 28.10.2026: 18'240'750 Pyerite
# "ploetzlich fehlend" nach einem Charakter-Tausch per Contract). Der
# Nutzer hat den Scope am 28.10. in seiner EVE-Anwendung freigeschaltet.
CONTRACTS_SCOPE = "esi-contracts.read_character_contracts.v1"
# Optional, only added when the user enables player-structure markets.
# EINE QUELLE FUER DIESEN EINEN SCOPE (Sitzung 19): die Struktur-Suche muss
# pruefen koennen, ob ein Charakter ihn WIRKLICH erteilt hat - sonst kann sie
# ein 403 nicht von "kein Andockrecht" unterscheiden. Als Positionsindex in
# STRUCTURE_SCOPES waere das still falsch, sobald jemand die Liste umsortiert.
STRUCTURE_READ_SCOPE = "esi-universe.read_structures.v1"
STRUCTURE_SCOPES = ["esi-markets.structure_markets.v1", STRUCTURE_READ_SCOPE]
# Optional, only added when the user enables opening items in the game client.
UI_SCOPE = "esi-ui.open_window.v1"
# Optional, only added when fees are derived from skills (auto-read levels+standings).
# EINE QUELLE FUER DEN SKILL-LESE-SCOPE (emm910, dieselbe Lehre wie bei
# STRUCTURE_READ_SCOPE): der Start muss pruefen koennen, ob GENAU dieses
# Recht erteilt ist, bevor er die Skills von selbst nachholt. Als
# Positionsindex in SKILL_SCOPES waere das still falsch, sobald jemand
# die Liste umsortiert.
SKILL_READ_SCOPE = "esi-skills.read_skills.v1"
SKILL_SCOPES = [SKILL_READ_SCOPE, "esi-characters.read_standings.v1",
                "esi-industry.read_character_jobs.v1",
                "esi-characters.read_blueprints.v1"]
# Optional, only added when the user enables implant-based time-bonus detection
# (Zainou 'Beancounter' Industry BX-80X etc.).
IMPLANT_SCOPE = "esi-clones.read_implants.v1"
# Optional, only added when the user enables the location hint (emm313,
# Nutzer 01.10.2026: Meldung, wenn der Trading-Charakter nicht am Hub ist).
# Name laut esi/esi-issues #1518 ("esi-location.read_location.v1"); der
# Endpunkt /characters/{id}/location/ liefert solar_system_id (immer),
# station_id bzw. structure_id (nur wenn angedockt).
LOCATION_SCOPE = "esi-location.read_location.v1"
# Optional, only added when the user enables the PI overview (emm801,
# Discord-Wunsch 31.10.2026: "PI timers ... how much you have stored on a
# planet ... not only isk value, but cargo space taken up"). Es gibt KEINEN
# reinen Lese-Scope fuer PI - CCP bietet nur manage_planets an (so auch
# ingame-Tools ueblich); das Tool LIEST trotzdem nur (GET /characters/
# {id}/planets/ und .../planets/{planet_id}/).
PI_SCOPE = "esi-planets.manage_planets.v1"
# PI IST EINGELAGERT (emm803, Nutzer 31.10.2026: "wir verpacken das PI
# erstmal komplett wieder ich moechte es nicht in EVE MoMa sehen ... PI
# legen wir mal zur Seite. EVT machen wir nie weiter"). False = kein
# PI-Reiter, kein Settings-Eintrag, der Scope wird NIE angefragt. Der
# fertige Code (eve_trader/pi.py, _build_pi_tab) und seine Tests bleiben
# konserviert - EIN True hier holt alles zurueck.
PI_AKTIV = False
# Optional, only added when the user enables corporation hangars (build only).
# JEDER EINZELNE MIT NAMEN, nicht als Positionsindex (dieselbe Lehre wie bei
# STRUCTURE_READ_SCOPE): der Bauplan muss je Charakter pruefen koennen, ob
# GENAU dieser Scope erteilt ist - sonst ist ein 403 nicht von "keine
# Director-Rolle" zu unterscheiden. Rollen laut ESI-Doku (16.09.2026):
# Assets/Blueprints/Divisions = Director, Jobs = Factory_Manager, Rollen-
# Abfrage = keine.
CORP_ASSETS_SCOPE = "esi-assets.read_corporation_assets.v1"
CORP_BLUEPRINTS_SCOPE = "esi-corporations.read_blueprints.v1"
CORP_DIVISIONS_SCOPE = "esi-corporations.read_divisions.v1"
CORP_JOBS_SCOPE = "esi-industry.read_corporation_jobs.v1"
CORP_ROLES_SCOPE = "esi-characters.read_corporation_roles.v1"
CORP_SCOPES = [CORP_ASSETS_SCOPE, CORP_BLUEPRINTS_SCOPE, CORP_DIVISIONS_SCOPE,
               CORP_JOBS_SCOPE, CORP_ROLES_SCOPE]

# ============================================================================
# HARTCODIERTE CCP-SPIELWERTE: GEBÜHREN (bewusste Ausnahme von der Grundregel
# "alles aus ESI/SDE" - diese Formeln sind CCP-Server-Logik und stehen WEDER
# in der SDE NOCH sind sie per ESI abrufbar; hartcodieren ist unvermeidbar).
#
# >>> WENN CCP DIE GEBÜHREN PER PATCH ÄNDERT, NUR HIER ANPASSEN. <<<
#
# Alle anderen Stellen im Tool lesen die EFFEKTIVEN Werte aus den Settings
# (sales_tax_pct / broker_fee_pct) - die werden bei fees_from_skills=True
# laufend aus DIESEN Formeln neu berechnet (MainWindow._sync_fees_to_hub und
# MainWindow.save_settings). Wer hier ändert, muss danach prüfen:
#   1. SALES_TAX_BASE / effective_sales_tax  (Basis-%, Reduktion je
#      Accounting-Level)
#   2. BROKER_FEE_BASE / effective_broker_fee  (Basis-%, Reduktion je
#      Broker-Relations-Level, Standings-Koeffizienten, Floor/Cap)
#   3. Die aus den Formeln ABGELEITETEN Defaults unten in DEFAULT_SETTINGS
#      (sales_tax_pct, broker_fee_pct) - passiert automatisch mit, weil sie
#      hier per Funktionsaufruf berechnet werden. NICHT wieder als freie
#      Zahlen eintragen.
#   4. Verwandte CCP-Policy-Werte in DEFAULT_SETTINGS, die NICHT aus diesen
#      Formeln kommen, aber derselben Klasse angehören (bei einem Gebühren-
#      Patch mitprüfen!): structure_broker_pct (0,5 % SCC-Aufschlag + Owner-%
#      im Upwell-Markt) und bau_scc (4 % SCC-Surcharge auf Industriejobs).
#   5. Struktur-Rollen-Boni in industry.py (_STRUCT_ROLE_ME etc.) - eigene,
#      bereits dokumentierte Ausnahme, siehe OFFENE_PUNKTE.md.
#
# VERIFIKATION (nur ingame möglich): 1 Buy-Order + 1 Verkauf an einer
# NPC-Station aufgeben und die angezeigte Gebühr gegen die Formel rechnen.
# Stand: siehe OFFENE_PUNKTE.md (Ausnahme-Block).
# ============================================================================
SALES_TAX_BASE = 7.5      # % before Accounting
BROKER_FEE_BASE = 3.0     # % before Broker Relations / standings (NPC station)


def effective_sales_tax(accounting_level: int) -> float:
    """Base 7.5 %, reduced 11 % per Accounting level (3.375 % at V)."""
    lvl = max(0, min(5, int(accounting_level)))
    return round(SALES_TAX_BASE * (1 - 0.11 * lvl), 3)


def effective_broker_fee(broker_level: int, faction_standing: float = 0.0,
                         corp_standing: float = 0.0) -> float:
    """NPC station: 3 % − 0.3 %/BrokerRelations − 0.03 %/faction − 0.02 %/corp,
    floored at 1 %. Uses unmodified standings (skills like Connections don't
    count). Negative standings raise the fee (capped at 5 %)."""
    lvl = max(0, min(5, int(broker_level)))
    fee = (BROKER_FEE_BASE - 0.3 * lvl
           - 0.03 * faction_standing - 0.02 * corp_standing)
    # (emm1546) ACHT STELLEN STATT DREI. Nutzer 23.12.2026 mit Bild des
    # Verkaufsfensters (2'200 x 702.90): das Spiel zog 15'868.31 ISK Broker
    # Fee ab, MoMa rechnete 15'865.86 - sein Satz ist 1,02615854 %, die
    # Rundung auf 1,026 % machte 2,46 ISK Unterschied (sechs Stellen
    # laegen noch einen Cent daneben: 15'868.32).
    return round(max(1.0, min(5.0, fee)), 8)


# ---- GEBUEHR FUERS AENDERN EINER ORDER (emm908) ---------------------------
# Nutzer 13.11.2026: "weiss moma wie man die modifizierungsegebuehren
# korrekt berrechnet? ich hoffe es" - NEIN, tat es nicht. MoMa rechnete
# `mod_count * Broker-% * Preis * Restmenge`, also die VOLLE Broker Fee je
# Aenderung, und lag damit um das Zwei- bis Fuenffache zu hoch. Darauf:
# "wir machen das was wir machen muessen damit die rechnungen exakt
# stimmen".
#
# DIE REGEL VON CCP (Dev-Blog "Broker Relations", eveonline.com):
#     Fee = max(0, BR * (W2 - W1))  +  (1 - RD) * BR * W2
# mit BR = effektive Broker-Fee-Rate, W1/W2 = ALTER bzw. NEUER Orderwert
# (Preis MAL Restmenge, nicht der Stueckpreis) und RD = Relist-Rabatt.
# Beide Gebuehrenarten haben eine Untergrenze von 100 ISK.
#
# RD = 50 % plus 5 PROZENTPUNKTE je Level "Advanced Broker Relations"
# (frueher Margin Trading): 50 % ohne den Skill, 75 % auf Level V. Der
# Rabatt gilt NUR fuer den Relist-Teil, nicht fuer den vollen Satz auf
# eine Werterhoehung - deshalb ist Hochbieten teurer als Unterbieten.
#
# QUELLENLAGE, offen gesagt: das EVE-University-Wiki nennt 6 % je Level
# (50-80 %), CCPs eigener Dev-Blog 5 Prozentpunkte (50-75 %). Hier gilt
# CCP als Primaerquelle. Aendert sich das je, ist DIESE Stelle zu
# aendern - und sonst nichts (Regel 9).
#
# KORRIGIERT am 23.12.2026 (emm1543) - AM WALLET GEMESSEN: bei 45
# ungefuellten Orders des Nutzers (28 Verkauf, 17 Kauf; Jita, Advanced
# Broker Relations V) ist die Buchung fuers Aendern genau 0,20 x volle
# Broker Fee - nie 0,25. Also 6 Prozentpunkte je Level (50-80 %), wie das
# EVE-University-Wiki sagt; die 5 Punkte aus dem Dev-Blog rechneten die
# Gebuehr auf Level V um ein Viertel zu hoch. Gemessen ist NUR Level V.
RELIST_RABATT_BASIS = 0.50       # ohne den Skill
RELIST_RABATT_JE_LEVEL = 0.06    # je Level Advanced Broker Relations
GEBUEHR_MINIMUM_ISK = 100.0      # CCP: "minimum charge of 100 ISK"


def relist_rabatt(adv_broker_level: int = 0) -> float:
    """Der Relist-Rabatt RD als Anteil (0.50 bis 0.80, emm1543)."""
    lvl = max(0, min(5, int(adv_broker_level or 0)))
    # gerundet: 0.5 + 0.06 * 3 ist als Gleitkommazahl 0.6799999999999999
    return round(RELIST_RABATT_BASIS + RELIST_RABATT_JE_LEVEL * lvl, 6)


def kosten_je_stueck(einkauf: float, gebuehr_summe: float,
                     rest_menge: int) -> float:
    """Einstand JE STUECK samt der schon bezahlten Relist-Gebuehren (emm911).

    Nutzer 14.11.2026: "Die Modifizierungsgebuehren muessen jetzt pro Item
    ganz genau obendraufgerechnet werden."

    VORHER wurde die Gebuehrensumme EINMAL vom Gesamtgewinn abgezogen. Die
    angezeigte Marge je Stueck kannte die Gebuehren damit gar nicht, und die
    Ziel-Marge wurde gegen einen Einkauf gerechnet, den es so nicht mehr
    gibt - deshalb stand die Warnung erst bei Verlust statt bei "Ziel nicht
    mehr erreichbar".

    DIE SUMME WIRD AUF DIE RESTMENGE VERTEILT, nicht auf die urspruengliche.
    Bezahlt ist bezahlt, und verdient werden muss sie an dem, was noch
    dasteht. Bei einer halb gefuellten Order ist der Aufschlag je Stueck
    damit hoeher, nie niedriger - die sichere Richtung (Regel 3).

    OHNE EINKAUFSPREIS gibt es keinen Einstand: 0.0, damit niemand aus einer
    unbekannten Zahl eine Marge rechnet (Regel 1).

    EINE STELLE FUER DIESE RECHNUNG (Regel 9): Kauf-Zweig, Verkauf-Zweig und
    die angezeigte Marge-Spalte holen sie alle hier.
    """
    _ek = float(einkauf or 0.0)
    if _ek <= 0:
        return 0.0
    _geb = float(gebuehr_summe or 0.0)
    _rest = int(rest_menge or 0)
    if _geb <= 0 or _rest <= 0:
        return _ek
    return _ek + _geb / _rest


def relist_gebuehr(wert_alt: float, wert_neu: float, broker_pct: float,
                   adv_broker_level: int = 0) -> float:
    """Was eine EINZELNE Preisaenderung wirklich kostet (emm908).

    `wert_alt` / `wert_neu`: Orderwert VOR und NACH der Aenderung, also
    Preis mal Restmenge. `broker_pct` ist die effektive Broker Fee in
    PROZENT (so wie sie in den Einstellungen steht), nicht als Anteil.

    Ohne Orderwert oder ohne Broker-Satz gibt es nichts zu zahlen - dann
    0.0 und NICHT die 100-ISK-Untergrenze, sonst erfaende die Rechnung
    eine Gebuehr fuer eine Aenderung, die es nicht gab.
    """
    _br = max(0.0, float(broker_pct or 0)) / 100.0
    _w2 = max(0.0, float(wert_neu or 0))
    _w1 = max(0.0, float(wert_alt or 0))
    if _w2 <= 0 or _br <= 0:
        return 0.0
    _erhoehung = max(0.0, _w2 - _w1) * _br
    _relist = (1.0 - relist_rabatt(adv_broker_level)) * _br * _w2
    return max(GEBUEHR_MINIMUM_ISK, _erhoehung + _relist)


# AUSGELIEFERTE STANDARDWERTE SIND NEUTRAL (Auftrag F1, Sitzung 11).
#
# Hier standen bis Sitzung 11 die Standings des Entwicklers zum Jita-4-4-Owner
# (corp und faction je knapp 10) und dazu Accounting V und Broker Relations V -
# also die Werte eines maximal geskillten Haendlers. Beim Erststart gegen ein
# leeres Verzeichnis bekam damit JEDER fremde Spieler diese Zahlen, ohne es
# zu merken: seine Margen waren still zu optimistisch, und 9,86 / 9,40 sind
# persoenliche Zahlen, die in einer oeffentlichen Fassung nichts verloren
# haben.
#
# NUTZER-ENTSCHEID: "zuerst muss man einen charakter verlinken." Die Werte
# kommen also NICHT mehr aus einer Annahme, sondern aus den echten Skills -
# und bis dahin steht hier der ungeskillte Grundfall. Der ist bewusst
# PESSIMISTISCH (7,5 % statt 3,375 % Steuer): wer ohne Charakter rechnet,
# sieht zu schlechte Margen statt zu guter. Ein Kauf, der sich nachher als
# besser herausstellt, ist verzeihlich - andersherum nicht.
_NEUTRALE_STANDINGS = {"corp": 0.0, "faction": 0.0}

# "KEIN DECRYPTOR" IST EIN GESPEICHERTER WERT, KEINE BESCHRIFTUNG.
# Er steht so in settings["bau_decryptor"], in den Bauplan-Zuordnungen und
# in gespeicherten Bau-Profilen. Er wird deshalb NICHT umbenannt - dieselbe
# Ueberlegung wie bei SERVICE in tokens.py: unter dem alten Namen liegt die
# Wahl aller bestehenden Nutzer. Angezeigt wird er uebersetzt, ueber
# ui.mw_basis.dec_anzeige.
# de_scan4: aus  (gespeicherter Wert, Anzeige laeuft ueber dec_anzeige)
# de_scan5: aus
KEIN_DECRYPTOR = "Kein Decryptor"

# EIN SCHALTER FUER KOMPONENTEN, FUEL BLOCKS UND TOOLS (emm1101, Nutzer
# 28.11.2026: "ich haette gerne einen schalter der das umschaltet, rechne
# mit schlechtest gefundene Blaupausen / rechne immer mit ME 10 / TE ...
# huellen sollen immer ESI sein"). Stellung "voll ausgeforscht" rechnet
# mit diesen zwei Zahlen; sie gelten auch als Rueckfall, wenn es in der
# Stellung "ESI" zu einem Bauteil keine eigene Blaupause gibt. Die
# Drehfelder dieser drei Karten sind deshalb fest (Regel 7a). ERSETZT
# emm1098 ("Komponenten immer ME 10") - das ist jetzt eine Stellung.
KOMPONENTEN_ME_FEST = 10
BP_TE_VOLL = 20
KATEGORIEN_MIT_SCHALTER = ("components", "fuel_blocks", "tools")
# de_scan5: an
# de_scan4: an

# SCC-ZUSCHLAG AUF MARKT-ORDERS IN SPIELERSTRUKTUREN (emm1013, Nutzer
# 24.11.2026: "ist der nicht immer gleich? da koennte man pro Spieler
# Tradehub doch einfach diesen Fixwert lassen ... pruefe ob es auch wirklich
# stimmt"). NACHGESCHLAGEN, nicht aus dem Kopf: EVE University Wiki
# (Sales_tax / Trading): in Upwell-Strukturen ist die Broker Fee "a fixed SCC
# surcharge of 0.5% plus a percentage set by the structure owner", von Skills
# unberuehrt; beim Sofortverkauf ("Immediate") faellt beides nicht an.
# GEMESSEN 24.11.2026 (Nutzer-Screenshot, RD-G2R, Dauer "3 Months"):
# "SCC surcharge (0.5%)  -340'550" auf 68'110'000 ISK = exakt 0.5 %, daneben
# "Broker's fee (1.0%)" des Besitzers. Gilt NUR fuer Spielerstrukturen.
SCC_ZUSCHLAG_STRUKTUR_PCT = 0.5


def struktur_broker_prozent(settings, structure_id):
    """(Broker Fee in % MIT SCC-Zuschlag, Quelle) einer Spielerstruktur -
    EINE Stelle (emm1324): Quelle "eingetragen" = der Nutzer hat die Gebuehr
    der Struktur selbst eingetragen (`struct_fees`, emm1006); "wallet" = aus
    seinen eigenen Wallet-Buchungen abgeleitet (`struct_fees_auto`,
    `market.broker_fee_je_struktur`); "vorgabe" = die Struktur-Gebuehr der
    Einstellungen (`structure_broker_pct`, dort ist der SCC-Zuschlag schon
    enthalten). Der eigene Eintrag gewinnt immer - wer ihn leert, bekommt
    die abgeleitete Zahl. Rein."""
    s = settings or {}
    try:
        _sid = str(int(structure_id))
    except (TypeError, ValueError):
        _sid = None
    for _feld, _quelle in (("struct_fees", "eingetragen"),
                           ("struct_fees_auto", "wallet")):
        try:
            _e = (s.get(_feld) or {}).get(_sid) or {}
            if _sid and _e.get("broker") is not None:
                return (float(_e["broker"]) + SCC_ZUSCHLAG_STRUKTUR_PCT,
                        _quelle)
        except (AttributeError, TypeError, ValueError):
            continue
    try:
        return float(s.get("structure_broker_pct", 1.0)), "vorgabe"
    except (TypeError, ValueError):
        return 1.0, "vorgabe"

DEFAULT_SETTINGS = {
    "client_id": EMBEDDED_CLIENT_ID,   # baked-in id for distribution (optional)
    "callback_port": 8635,    # must match the callback URL you register
    # ZIEL-MARGE: ab dieser NETTO-Marge meldet das Portfolio "verkaufen".
    # 12 statt 20 (Nutzer, 15.09.2026): "das gibt den Nutzern eher das
    # Gefuehl, dass sie etwas verkaufen koennen". Bei 20 % blieb die Liste
    # der Verkaufs-Empfehlungen oft leer - wer nichts empfohlen bekommt,
    # haelt das Werkzeug fuer nutzlos, obwohl 12 % netto ein guter Handel
    # sind. GILT NUR FUER NEUE NUTZER: wer schon eine settings.json hat,
    # behaelt seinen eingestellten Wert (Standardwerte fuellen nur Luecken).
    "target_margin": 12.0,    # flag a position once net margin >= this
    # AB WANN "FEES EAT THE PROFIT" (emm915, Nutzer 14.11.2026): eine schon
    # nachgebesserte Order kippt in diesen Status, wenn ihre Marge MIT den
    # bezahlten Relist-Gebuehren unter diese Schwelle faellt - nicht mehr
    # an der Ziel-Marge (emm911), die fuer den Verkaufsrat gilt.
    "fees_eat_min_margin": 5.0,
    # Effektive Arbeitswerte - werden bei fees_from_skills=True laufend aus den
    # Formeln oben überschrieben, sobald ein Charakter verlinkt und seine
    # Skills geladen sind. Defaults = Formel mit den Werten unten (KEINE
    # Skills, KEINE Standings), damit hier NIE eine freie Zahl steht, die zu
    # keiner Formel passt (alter Wert 4.5 war so ein Restwert).
    "sales_tax_pct": effective_sales_tax(0),
    "broker_fee_pct": effective_broker_fee(
        0, _NEUTRALE_STANDINGS["faction"], _NEUTRALE_STANDINGS["corp"]),
    "structure_broker_pct": 1.0,  # player Upwell market: 0.5% SCC surcharge + owner %
    # ---- fees derived from EVE skills (opt-in; NPC-station formulas) ----
    "fees_from_skills": True,      # an: sobald Skills da sind, gelten die echten
    "skill_accounting": 0,         # Accounting level 0-5 (sales tax)
    "skill_broker_relations": 0,   # Broker Relations level 0-5 (broker fee)
    # emm908: senkt NUR die Gebuehr fuers AENDERN einer Order
    # (Relist-Rabatt 50 % + 5 Punkte je Level). Fruehere Fassungen
    # kannten den Skill gar nicht und rechneten darum zu teuer.
    "skill_adv_broker_relations": 0,   # Advanced Broker Relations 0-5
    # emm909: wurde der Skill schon EINMAL aus EVE geholt? Solange
    # nicht, blinkt der Knopf "Aus EVE uebernehmen". Level 0 und
    # "nie abgefragt" sehen am Wert gleich aus - erst dieser Merker
    # unterscheidet beides.
    "skill_adv_broker_geholt": False,
    # per-hub unmodified standings to the station owner (corp + faction). The
    # broker fee is computed per hub because each hub has a different owner.
    # LEER ausgeliefert - Standings sind persoenlich und kommen aus ESI.
    "hub_standings": {},
    "sell_mode": "relist",    # "relist" = Jita sell min, "instant" = Jita buy max
    "use_assets": True,       # real inventory import on by default (needs assets scope)
    # STANDARD AN (Nutzer, Sitzung 17): "player structures ... soll bitte
    # standard einstellung sein". Wirkt auf NEUE Installationen; wer den
    # Schalter schon gespeichert hat, behaelt seinen Wert.
    "use_structures": True,   # player-structure markets (needs structure scopes)
    "use_ui": True,           # opening items in the game client on by default (needs ui scope)
    # IMPLANTAT-ERKENNUNG STANDARD AN (Nutzer, 19.09.2026: "genau so wie es
    # bei mir ist als Standard fuer alle Nutzer"). Der Implantat-Scope wird
    # beim Verlinken mit angefragt. Gilt fuer NEUE Installationen.
    "use_implants": True,
    # STANDORT-HINWEIS (emm313). STANDARD AN seit emm316 (Nutzer 01.10.2026:
    # "character location standardmaessig auf on bitte") - ERSETZT "Standard
    # aus". Folge: der Scope wird beim Verlinken angefragt, er muss also in
    # der EVE-App stehen; der Einrichtungs-Assistent listet ihn deshalb mit.
    "use_location": True,
    # OBERFLAECHEN-GROESSE (emm835): Faktor, den der Start an Qt weitergibt
    # (QT_SCALE_FACTOR, s. __main__.main). 1.0 = unveraendert; der Wert
    # kommt ZUSAETZLICH zur Windows-Skalierung. Nur Werte > 1.0 wirken -
    # Verkleinern waere eine Falle (Text unter der Lesbarkeit), deshalb
    # faengt die Auswahl bei 100 % an.
    "ui_scale": 1.0,
    "ui_theme": "caldari",
    # CORP-HANGAR ALS BAU-BESTAND (1.0.8). War STANDARD AUS (Entscheid
    # 14.09.2026, Regel 3). STANDARD AN seit 19.09.2026 (Nutzer-Entscheid,
    # s. oben) - ohne gewaehlte Division zaehlt trotzdem nichts, die Karte
    # sagt das ("Corp hangars are ON, but no division is selected"). Nur
    # fuers Bauen (Bauplan, Runplaner, Blueprints) - nicht Portfolio, nicht
    # Profits (Nutzer, 16.09.2026).
    # (emm1533) True = Shopping list, Sell list und Order update holen ihre
    # Preise beim Oeffnen selbst; False = nur auf Knopfdruck (Discord-Wunsch).
    # STANDARD NUR AUF KNOPFDRUCK seit emm1878 (Nutzer 30.12.2026 mit Bild
    # seiner Einstellungen: "das sollen die Standard-Einstellungen sein") -
    # ersetzt "Vorgabe an". Wer schon selbst gewaehlt hat, behaelt es.
    "auto_preise_laden": False,
    # (emm1682) AUSSEHEN: "holo" (Vorgabe) / "ruhig" (ohne Bewegung) /
    # "klassisch" (Karten, Leisten und Zahlen wie bis 1.1.9). Nutzer
    # 26.12.2026: "wenn ein nutzer erstmal noch beim alten bleiben will".
    "ui_stil": "holo",
    "use_corp": True,
    # Welche der sieben Corp-Hangars (Divisions 1..7) zaehlen. STANDARD
    # ALLE SIEBEN (Nutzer-Entscheid 19.09.2026: "alle Corp Divisions auf
    # Standard ON") - ersetzt den Entscheid vom 14.09.2026 (leer, einzeln
    # anwaehlen). Wer einen Hangar fuer den Corp-Verkauf nutzt, nimmt ihn
    # in den Einstellungen raus. Gilt fuer NEUE Installationen.
    "corp_divisions": [1, 2, 3, 4, 5, 6, 7],
    "bau_me": 10,             # assumed blueprint material efficiency % (BPO research)
    "bau_te": 0,              # assumed blueprint time efficiency % (0..20)
    # ---- ME/TE je Item-Kategorie (Punkt: "wir kaufen sonst zu viel Material") ----
    # Endprodukt kommt weiterhin aus bau_me/bau_te oben (meist T2, oft 0/0 ab
    # Invention). Alles andere hat ein EIGENES Forschungslevel: T1-Komponenten/
    # -Hüllen/Fuel Blocks/Tools sind normalerweise voll ausgeforschte BPOs (10/10).
    # Reaktionen sind absichtlich NICHT dabei – die sind in EVE nie erforschbar.
    # TE-Defaults sind 20, nicht 10: ein voll erforschtes BPO hat ME 10 % UND
    # TE 20 % (das sind die jeweiligen Maxima). Die frühere 10 hier war eine
    # Altlast, die nie gewirkt hat - der Bauplan-Dialog setzte hart 20. Diese
    # Werte sind jetzt der GLOBALE STANDARD für neue Baupläne und werden vom
    # Dialog zurückgeschrieben, sobald der Nutzer die Regler dreht
    # (MainWindow._CAT_ME_TE_KEYS ist die zugehörige Attribut-Zuordnung).
    "bau_me_component": 10,   # Komponenten-Blaupausen ME %
    "bau_te_component": 20,   # Komponenten-Blaupausen TE %
    "bau_me_t1hull": 10,      # T1-Schiffshüllen (Invention-Basis) ME %
    "bau_te_t1hull": 20,      # T1-Schiffshüllen TE %
    "bau_me_fuel": 10,        # Fuel-Block-Blaupausen ME %
    "bau_te_fuel": 20,        # Fuel-Block-Blaupausen TE %
    "bau_me_tools": 10,       # Tools (R.A.M. u.Ä.) ME %
    "bau_te_tools": 20,       # Tools (R.A.M. u.Ä.) TE %
    # Invention-Einkauf: Standard AN. Es wird ohnehin nur gekauft, was FEHLT -
    # der ESI-/eingefuegte Bestand wird vorher abgezogen (s. "covered_by_stock"
    # in _add_build_materials_to_cart). Ein voller Brutto-Einkauf ist also
    # nicht moeglich.
    "bau_buy_datacores": True,    # Datacores in die Einkaufsliste
    "bau_buy_decryptors": True,   # Decryptoren in die Einkaufsliste
    "bau_buy_inv_default_applied": False,   # Marker der Einmal-Migration
    "bau_cat_me_te_reset_applied": False,   # Marker: Kategorie-ME/TE-Aufraeumung
    # Fracht: BEIDE Kostenarten zaehlen immer und werden addiert (Frachtdienst
    # nach ISK/m3 + Pauschale je eigener Fahrt). "bau_transport_mode" ist damit
    # Geschichte - der Schluessel bleibt nur fuer die Einmal-Migration stehen.
    "fees_char_id": None,                 # Charakter fuer Tax/Broker-Berechnung
    "bau_freight_in_decision": True,       # ISK/m3 auf den Kaufpreis aufschlagen
    "bau_transport_both_applied": False,   # Marker der Einmal-Migration
    "bau_rollen_vorbelegt": False,         # Marker: Rollen-Haken nachgezogen
    "bau_job_pct": 3,         # job-cost overhead % on material value
    "bau_reactions": True,    # build T2 reaction intermediates yourself
    "bau_invention": True,    # include T2 invention cost (datacores / success chance)
    "bau_struct": "raitaru",  # manufacturing structure type (role bonus: cost/time)
    "bau_me_rig": 2,          # 0=none, 1=T1, 2=T2 material-efficiency rig
    "bau_te_rig": 2,          # 0=none, 1=T1, 2=T2 time-efficiency rig (for build time)
    "bau_security": 1.0,      # rig multiplier: 1.0 high · 1.9 low · 2.1 null/WH
    "bau_location": "npc",    # manufacturing structure (structure_id) or "npc"
    "bau_system_id": 0,       # solar system of the build location (for the cost index)
    "bau_system_name": "",    # its name (display)
    "bau_mfg_index": 0.0,     # manufacturing system cost index (live from ESI)
    "bau_reaction_index": 0.0,  # reaction system cost index (live from ESI)
    "bau_role_bonus": 0.0,    # structure manufacturing job-cost role bonus % (e.g. 3)
    "bau_facility_tax": 0.25,  # facility tax % set by the structure owner
    "bau_decryptor": KEIN_DECRYPTOR,  # invention decryptor choice
    "bau_parallel_chars": 1,   # build characters working in parallel (time estimate)
    "bau_buy_surplus": 0,      # extra % of materials to buy (safety, rounded up)
    "bau_blacklist_names": [],  # exact item names to never build (paste list)
    # REPROCESSING-SCHALTER (1.0.9) - plan-eigen wie die Blacklist: ein
    # neuer, ungespeicherter Bauplan oeffnet mit BEIDEN AUS (Nutzer
    # 19.09.2026), ein gespeicherter Plan bringt seinen Stand mit.
    "bau_reprocess_on": False,   # Weg B: Compressed Ore statt Minerale
    "bau_unrefined_on": False,   # Weg A: Unrefined-Reaktionen
    # Reprocessing-Steuer der Struktur in Prozent (emm392, Nutzer
    # 04.10.2026) - Prozent vom Wert der Ausgaenge, 0 = keine.
    "bau_reproc_steuer": 0.0,
    # JE STRUKTUR gemerkte Reprocessing-Steuer (emm496): {struct_id|"npc":
    # Prozent}. Der alte globale Wert oben bleibt nur als Migrationsquelle.
    "bau_reproc_steuer_map": {},
    # Preisverlauf: zuletzt angesehenes Item [type_id, Name] - beim Oeffnen
    # des Tabs steht sofort ein Graph (18.09.2026).
    "mk_last_item": None,
    # VERKAUFSLISTE: Items mit offener eigener Kauf-Order ausblenden.
    # Standard AUS (Nutzer-Befund 22.09.2026): bis dahin filterte die
    # Liste das IMMER und still - bei ihm fielen 13 von 14 verkaufs-
    # bereiten Positionen heraus, waehrend die Kachel "Ready to sell"
    # weiter 14 zeigte. Wer filtern will, schaltet es im Tools-Menue ein.
    "sell_hide_active_orders": False,
    # PORTFOLIO-KARTE "ORDERS LAUFEN AUS" (emm937, Nutzer 14.11.2026:
    # "Dropdown ... 3 Tage 7 Tage / 20 Tage ... Standard auf 7 Tage").
    "pf_ablauf_tage": 7,
    # FRACHT (Nutzer 29.09.2026): ISK je m3 fuer den Transport. EIN Wert fuer
    # Regional Trading UND Verkaufsliste. 0 = keine Fracht (Standard).
    # Fracht bekommen nur Stueck, die laut Wallet NICHT am Verkaufs-Hub
    # gekauft wurden (`market.fracht_je_item`).
    "fracht_isk_m3": 0,
    # Items, fuer die der Nutzer per Rechtsklick "keine Fracht" gewaehlt hat.
    "fracht_aus_items": [],
    # Die Karte "Endprodukte dieses Buendels" im Multi-Bauplan laesst sich
    # einklappen (Nutzer 23.09.2026) - standardmaessig OFFEN, weil dort die
    # Mengen und ME/TE jedes Endes geschraubt werden.
    "bau_multi_enden_offen": True,
    # ZIELZEIT JE STUFE IM RUNPLANER: seit emm563 (1.1.4) KEIN Programm-
    # Schluessel mehr, sondern Teil des Plans (`runplan_ziel` im Eintrag,
    # `_bd_runplan_ziel` am offenen Plan). Die alten Schluessel
    # `bau_runplan_ziel`/`bau_runplan_ziel_std` entfernt `_nach_migrationen`.
    # GANZE GRUPPEN nie bauen und nie kaufen (Nutzer, Sitzung 20).
    # Werte = die Gruppen des Materialien-Reiters, s. _MATERIAL_GRUPPEN.
    "bau_blacklist_gruppen": [],
    # Zuletzt sortierte Reihenfolge von "Meine Bauplaene" (Plan-IDs).
    # Damit stehen die Karten beim Oeffnen gleich richtig, statt sichtbar
    # umzuspringen, sobald der ESI-Fortschritt eintrifft.
    "bau_plan_sortierung": [],
    # EIGENE REIHENFOLGE DER BAUPLAN-KARTEN (Nutzer, 15.09.2026: "Bauplaene
    # selber anordnen ... die eigene Anordnung bleibt gespeichert beim
    # Schliessen und wieder Oeffnen, auch bei einem Update").
    # Zwei getrennte Schluessel mit Absicht: `bau_plan_sortierung` merkt sich
    # die zuletzt AUTOMATISCH sortierte Folge, damit beim Oeffnen nichts
    # sichtbar umspringt. Wuerde die Handsortierung dort hineinschreiben,
    # ueberschriebe der naechste ESI-Lauf sie wieder.
    # Beides liegt in settings.json im Nutzerordner, nicht im Programm - ein
    # Update ersetzt nur die .exe und laesst die Datei stehen.
    "bau_plan_manuell": False,      # Handsortierung an/aus
    "bau_plan_reihenfolge": [],     # Plan-IDs in der Reihenfolge des Nutzers
    # ZUGEKLAPPTE Multi-Baupläne in "Meine Baupläne" (Ordnerstruktur).
    # LEER = alle offen (Nutzer 26.09.2026: "Multiplans standard ausgeklappt,
    # es sei denn man schliesst das Dropdown"). Ersetzt `bau_multi_offen`
    # (Standard zu, 20.09.2026); der alte Schlüssel wird nicht mehr gelesen.
    "bau_multi_zu": [],
    # emm991: selbst gezogene Zeilenzahl der Endprodukte-Karte (0 = Vorgabe).
    "bau_multi_enden_zeilen": 0,
    # emm998: Verkaufs-Hub fuer My Blueprints / Build from stock / Bau-Scanner.
    # None = wie der Hub oben; sonst "jita"/... oder ["struct", id].
    "ind_sell_hub": None,
    # ZUSATZKOPIEN EINES T1-ORIGINALS FUER DEN BAU (emm1123) - nur wenn es
    # den Plan nachweislich verkuerzt; Haken im Invention-Reiter.
    "bau_t1_zusatzkopien": False,
    # emm1006: vom Nutzer abgelesene Verkaufsgebuehren je Spielerstruktur:
    # {str(structure_id): {"broker": %, "scc": %}}.
    "struct_fees": {},
    # emm1324: dieselbe Angabe, von Eve MoMa aus den eigenen Wallet-Buchungen
    # abgeleitet ({str(structure_id): {"broker": %, "n": Faelle}}); wird bei
    # jedem Neuberechnen frisch gesetzt. Ein Eintrag in `struct_fees` gewinnt.
    "struct_fees_auto": {},
    # Zugeklappte Karten im Invention-Reiter (Blaupausen-IDs), Standard
    # offen (Nutzer 26.09.2026: "kompakter, verbraucht zu viel Platz").
    "bau_inv_zu": [],
    # (emm1487) seit mehrere Karten ZU starten: die selbst AUFgeklappten.
    "bau_inv_auf": [],
    # GILT SEINE REIHENFOLGE? (Nutzer, 15.09.2026: "die Reihenfolge bleibt,
    # aber dann fuehren wir einen Knopf ein 'Nach Fortschritt sortieren'").
    # BEWUSST GETRENNT von `bau_plan_manuell`: der sagt nur, ob man gerade
    # ZIEHEN kann. Vorher haben beide dasselbe bedeutet - das Ausschalten
    # des Anordnen-Modus warf die Handarbeit sofort wieder um, und genau das
    # nannte er sinnlos. Jetzt endet die eigene Folge nur auf ausdruecklichen
    # Klick.
    "bau_plan_eigene_folge": False,
    # Mengenfeld im Bauplan in RUNS statt Stueck zeigen (Discord-Wunsch,
    # 16.09.2026). Wirkt nur bei Produkten mit mehr als 1 Stueck je Run.
    "bau_qty_in_runs": False,
    # Verdeckte Kennzahlen (Portfolio/Gewinne) - fuer Streams und
    # Screenshots. Nur die ANZEIGE, gerechnet wird unveraendert.
    "kpi_zensiert": [],
    "bau_sell_hub": 0,         # optimizer sell-hub station_id
    "bau_transport_m3": 350000,   # cargo capacity per trip for the buy-list (m3, ~1 jump freighter)
    "bau_transport_mode": "per_m3",  # "per_m3" (ISK/m3) or "per_trip" (flat/fuel per trip)
    "bau_transport_rate": 0.0,    # ISK per m3 (mode "per_m3")
    "bau_transport_m3_end": 0,       # emm1147: Frachtraum RUECKFAHRT (m3); 0 = wie bau_transport_m3
    "bau_transport_rate_end": 0.0,   # emm1146: ISK je m3, RUECKFRACHT der Endprodukte
    "bau_transport_trip_cost": 0.0,  # ISK flat cost per trip, e.g. fuel (mode "per_trip")
    # MINDESTVOLUMEN DES FRACHTDIENSTES (emm961): bis zu diesem Volumen kostet
    # die Strecke die Pauschale statt ISK/m3. Beide 0 = aus (Vorgabe) - dann
    # rechnet der Plan genau wie bisher.
    "bau_transport_min_vol": 0.0,    # m3
    "bau_transport_min_flat": 0.0,   # ISK
    # Frei eingebbarer Einmalbetrag je Bauplan (gekaufte BPCs, Gebuehren) -
    # geht vom Gewinn ab, nicht in die Baukosten je Stueck.
    "bau_extra_cost": 0.0,
    "bau_saved_plans": [],     # saved named build plans
    "bau_structures": [],      # player structures with rigs (Struktur-Fitting)
    "bau_activity_struct": {}, # activity -> structure id mapping
    "bau_scc": 0.04,           # SCC surcharge (CCP policy value, editable)
    "bau_build_chars": [],     # chars for manufacturing: components + fuel
    # ENDPRODUKT IST EINE EIGENE ROLLE (emm1128, Nutzer 29.11.2026: "Mache
    # aus Build 2 = Endproduct und Components (da zaehlt auch fuel mit)").
    "bau_end_chars": [],       # chars for manufacturing: the end product
    "bau_reaction_chars": [],  # chars for reactions
    "bau_invention_chars": [], # chars for invention
    "bau_copy_chars": [],      # chars for blueprint copying
    "bau_char_sets": {},       # saved role distributions {name: {role: [ids]}} (emm1228)
    "bau_component_bp": 1,     # copies of each component blueprint you own (split cap)
    "bau_reaction_bp": 1,      # copies of each reaction blueprint you own (split cap)
    "bau_char_roles": {},      # {char_id: [role keys]} for multi-char build scheduling
    "bau_char_slots": {},      # {char_id: [max_mfg, max_react]} from skills
    "bau_char_free": {},       # {char_id: [free_mfg, free_react]} from active ESI jobs
    "bau_char_skills": {},     # {char_id: {skill_id: level}} cached per build character
    "bau_character": 0,        # character whose manufacturing skills apply (0 = none)
    "bau_skills": {},          # cached manufacturing skill levels {skill_id: level}
    "bau_react_character": 0,  # character whose reaction skills apply (0 = none)
    "bau_react_skills": {},    # cached reaction skill levels {skill_id: level}
    "bau_blacklist": [],       # categories to NEVER build (always buy)
    "tx_cache_minutes": 5,    # how long imported transactions stay fresh (war 30 -
                               # neue Transaktionen sollten deutlich schneller
                               # sichtbar sein; 5 Min ist immer noch ein sinnvoller
                               # Puffer gegen zu häufige ESI-Anfragen bei jedem Klick
                               # auf "Alles aktualisieren")
    # ---- monetisation (local accounting; server validation comes later) ----
    "test_mode": True,        # unlimited Order Marks + everything unlockable (for the dev)
    "credits": 0,             # Order Marks balance
    "subs": {},               # {tab_key: unix expiry timestamp}
    "master": False,          # unlocked once via the secret master code
    "sim_slave": False,       # master flips this on to test the friend experience
    "trial_until": 0,         # unix ts a redeemed trial runs until (whole tool)
    "redeemed_codes": [],     # nonces of trial codes already used on this machine
}

# ----- Order Marks economy -------------------------------------------------
CREDIT_NAME = "Order Marks"        # bilingual DE/EN; rename here only
CREDIT_ABBR = "OM"
ISK_PER_CREDIT = 1_000_000         # 1 OM = 1,000,000 ISK  → 1000 OM = 1B ISK
SUB_DAYS = 30                      # a tab subscription lasts this many days
# de_scan5: aus  (Eigenname einer Corporation im Spiel, wird nicht uebersetzt)
CORP_NAME = "Der Handelsorden"     # ISK transfers go to this in-game corp
# de_scan5: an

# unlockable (paid) tabs → cost in Order Marks per SUB_DAYS


def app_data_dir() -> str:
    """Per-user writable directory for settings + database.

    UMZUG (Sitzung 11, Nutzer: "es soll ueberall EVE Motor Market heissen"):
    der Ordner hiess bis dahin "EveTradeLedger", nach dem alten Projektnamen.
    Er wird EINMAL umbenannt, sobald das Programm das erste Mal in der neuen
    Fassung startet.

    DIE WICHTIGSTE REGEL DABEI: geht der Umzug schief, wird WEITER MIT DEM
    ALTEN ORDNER gearbeitet. Ein Programm, das nach einem misslungenen Umzug
    einen frischen, leeren Ordner anlegt, sieht fuer den Nutzer so aus, als
    waeren Handelsjournal, Einstellungen und alle gespeicherten Bauplaene
    verschwunden - und er merkt es erst, wenn er nachsieht. Lieber der alte
    Name als verlorene Daten.
    """
    if os.name == "nt":
        base = os.environ.get("APPDATA", os.path.expanduser("~"))
    else:
        base = os.path.join(os.path.expanduser("~"), ".local", "share")
    neu = os.path.join(base, DATENORDNER_NAME)
    # SCHNELLWEG (Ladezeit-Messung des Nutzers, 27.09.2026): jede
    # Datenbank-Verbindung fragt hier nach dem Ordner - 27'000 Mal beim
    # Start, jedes Mal exists + isdir + isdir + makedirs (unter Windows ein
    # echter mkdir-Versuch). Steht der NEUE Ordner schon da, ist die Antwort
    # immer dieselbe: EIN isdir genuegt. Fehlt er (erster Start, Umzug,
    # von Hand geloescht), laeuft der volle Weg darunter wie bisher.
    # NOCH SCHNELLER (emm873, UI-Wache-Befund 08.11.2026): auch EIN isdir
    # je Aufruf ist ein Platten-Zugriff, und der Schnellweg laeuft
    # hunderte Male je Oberflaechen-Durchgang (gemessen: 1'603 Aufrufe
    # fuer EIN Portfolio-Rendern mit 200 Zeilen). Unter Windows mit
    # Virenscanner wird daraus die Sekunden-Blockade, die der Nutzer als
    # "keine Rueckmeldung" sieht. Der Ordner verschwindet im Betrieb
    # praktisch nie - also wird hoechstens alle PRUEF_INTERVALL_S
    # nachgesehen. Wird er doch geloescht, merkt es der naechste
    # Durchgang, und der volle Weg darunter legt ihn neu an.
    if _DATENORDNER_BEKANNT.get(neu):
        _jetzt = _time873.monotonic()
        if _jetzt - _DATENORDNER_GEPRUEFT.get(neu, 0.0) < PRUEF_INTERVALL_S:
            return neu
        if os.path.isdir(neu):
            _DATENORDNER_GEPRUEFT[neu] = _jetzt
            return neu
    alt = os.path.join(base, _ALTER_DATENORDNER_NAME)
    if not os.path.exists(neu) and os.path.isdir(alt):
        try:
            # os.rename im selben Verzeichnis: EIN Schritt, kein Kopieren.
            # Entweder der Ordner heisst danach neu, oder es hat sich nichts
            # geaendert - es kann kein halb umgezogener Zustand entstehen.
            os.rename(alt, neu)
        except Exception:
            # Nichts weiter tun: die Zeile darunter faengt diesen Fall
            # ohnehin ab (alt ist noch da, neu nicht -> alt wird
            # zurueckgegeben). Ein zweiter Rueckgabeweg hier sah nach
            # Absicherung aus, war aber wirkungslos - eine Rotprobe hat es
            # aufgedeckt: die Mutation "except: pass" aenderte nichts.
            pass
    if os.path.isdir(alt) and not os.path.isdir(neu):
        # HIER haengt die Zusage "misslungener Umzug -> alte Daten
        # weiterbenutzen". Gilt auch, wenn der neue Ordner nachtraeglich
        # von Hand geloescht wurde.
        return alt
    os.makedirs(neu, exist_ok=True)
    _DATENORDNER_BEKANNT[neu] = True
    return neu


_DATENORDNER_BEKANNT = {}
# emm873: wann wurde der Ordner zuletzt wirklich auf der Platte geprueft?
# Dazwischen gilt die letzte Antwort - siehe Kommentar in app_data_dir.
_DATENORDNER_GEPRUEFT = {}
PRUEF_INTERVALL_S = 5.0


def vergiss_datenordner():
    """Die gemerkte Ordner-Antwort wegwerfen - der naechste
    `app_data_dir()` sieht wieder richtig auf der Platte nach (emm873).

    WARUM ES DAS GIBT: die Drosselung oben spart den Platten-Zugriff im
    Hot Path, kann aber bis zu PRUEF_INTERVALL_S lang einen Ordner
    melden, den es nicht mehr gibt (Nutzer verschiebt oder loescht ihn
    im laufenden Betrieb). Die Zusage aus Sitzung 1 - "lieber der alte
    Ordner als verlorene Daten" - darf daran nicht scheitern. Wer
    merkt, dass der Pfad nicht stimmt (store._conn bei einem
    Oeffnen-Fehler), ruft das hier und bekommt beim naechsten Blick die
    Wahrheit samt Umzug."""
    _DATENORDNER_GEPRUEFT.clear()
    _DATENORDNER_BEKANNT.clear()


def db_path() -> str:
    return os.path.join(app_data_dir(), "ledger.db")


def settings_path() -> str:
    return os.path.join(app_data_dir(), "settings.json")


# Wie lange auf eine Datei gewartet wird, die ein anderes Programm gerade
# festhaelt (emm1810) - Virenscanner und Sicherungen tun das auf Windows
# regelmaessig fuer einen Augenblick.
_SPERRE_VERSUCHE = 20
_SPERRE_PAUSE_S = 0.1


def _settings_lesen(path) -> str:
    """Den Text der settings.json (emm1810). Ist die Datei nur GESPERRT, wird
    kurz gewartet: vorher galt das als "unlesbar" - die gute Datei wurde
    beiseitegelegt und Eve MoMa startete mit den Vorgaben."""
    import time as _t
    for n in range(_SPERRE_VERSUCHE):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return f.read()
        except PermissionError:
            if n + 1 >= _SPERRE_VERSUCHE:
                raise
            _t.sleep(_SPERRE_PAUSE_S)
    return ""


def _tauschen(tmp_path, ziel) -> None:
    """`os.replace`, das eine kurz gesperrte Zieldatei abwartet (emm1810)."""
    import time as _t
    for n in range(_SPERRE_VERSUCHE):
        try:
            os.replace(tmp_path, ziel)
            return
        except PermissionError:
            if n + 1 >= _SPERRE_VERSUCHE:
                raise
            _t.sleep(_SPERRE_PAUSE_S)


def load_settings() -> dict:
    path = settings_path()
    data = dict(DEFAULT_SETTINGS)
    if os.path.exists(path):
        try:
            data.update(json.loads(_settings_lesen(path)))
        except Exception:
            # NICHT STILL UEBERGEHEN (Nutzer-Befund Sitzung 11: auf einem
            # zweiten Rechner standen ploetzlich die Vorgaben statt der
            # eigenen Werte). Vorher stand hier `pass`: eine unlesbare
            # Datei wurde ignoriert, das Programm lief mit den Vorgaben
            # weiter - und beim naechsten Speichern war die kaputte Datei
            # ueberschrieben. Damit sind Gebuehren, Hub-Standings und alle
            # Einstellungen endgueltig weg, ohne dass je etwas gesagt wurde.
            # Jetzt wird sie ZUERST beiseitegelegt; wiederherstellen kann
            # man dann von Hand, und die Oberflaeche sagt Bescheid.
            _rette_defekte_settings(path)
    return _nach_migrationen(data)


# Wohin die unlesbare Datei gerettet wurde - die Oberflaeche liest das aus
# und sagt es dem Nutzer. None, solange nichts passiert ist.
defekte_settings_kopie = None


def _rette_defekte_settings(path):
    """Unlesbare settings.json beiseitelegen statt sie zu verlieren."""
    global defekte_settings_kopie
    import time as _t
    ziel = f"{path}.defekt-{_t.strftime('%Y%m%d-%H%M%S')}"
    try:
        os.replace(path, ziel)
        defekte_settings_kopie = ziel
    except Exception:
        # Selbst das Umbenennen kann scheitern (Datei in Benutzung). Dann
        # lieber gar nichts tun: eine unlesbare Datei ist immer noch besser
        # als eine geloeschte.
        defekte_settings_kopie = path


_PLAN_NAME_SCHMUTZ = "\U0001F9EA\u2697\ufe0f \t"


def plan_name_bereinigen(name: str) -> str:
    """Emoji-Vorsatz (Reagenzglas u.ae.) und Leerraum vom Plan-Namen."""
    return (name or "").strip(_PLAN_NAME_SCHMUTZ).strip()


def buendel_quellen_freigeben(plans, quellen_ids):
    """Quellen eines Buendels auftauen und ihre Reservierung loesen.
    Rueckgabe (freigegeben, aufgetaut) als Listen von Plan-Namen.

    EINE Stelle fuer beide Speicherwege (26.09.2026). Bis dahin tat das nur
    "In Meine Bauplaene speichern" im frueheren Multi-Buildplaner-Dialog
    (`_multi_plan_speichern`, ausgebaut 26.09.2026); wer stattdessen "Bauplan
    oeffnen" waehlte und das Buendel aus dem Bauplan-Dialog speicherte
    (`_save_plan`), liess seine Quellen eingefroren zurueck - mit
    Einkaufs-Schnappschuessen von frueher.
    Nutzer-Befund (karten_bericht): Ametat II / Flycatcher / Stork standen
    weiter mit ihren Einzel-Einkaeufen vom 10./11.09. da, obwohl alles ueber
    das Buendel vom 23.09. gekauft war. Ein eingefrorener Einzelplan rechnet
    nicht mehr; ab dem Buendeln rechnet das Buendel fuer ihn - also weg mit
    Schnappschuss und Schloss (Entscheid C, Korrektur 20.09.2026)."""
    frei, aufgetaut = [], []
    _q = set(quellen_ids or [])
    for x in plans or []:
        if x.get("id") not in _q:
            continue
        if x.get("reserve"):
            x["reserve"] = False
            frei.append(str(x.get("label") or ""))
        if x.get("frozen"):
            x["frozen"] = None
            aufgetaut.append(str(x.get("label") or ""))
    return frei, aufgetaut


def buendel_quellen_nachziehen(plans):
    """Alle Quellen aller OFFENEN Buendel freigeben (Migration fuer Plaene,
    die ueber den Bauplan-Dialog gespeichert wurden, s. oben). -1 ist
    industry.BUENDEL_ID; config darf industry nicht importieren.
    Abgeschlossene Buendel (done_manual) lassen ihre Quellen in Ruhe.
    Rueckgabe: Namen der veraenderten Quellen."""
    aus = []
    for p in plans or []:
        try:
            if int(p.get("type_id", 0) or 0) != -1 or p.get("done_manual"):
                continue
        except (TypeError, ValueError):
            continue
        frei, auf = buendel_quellen_freigeben(plans, p.get("quellen") or [])
        aus += [n for n in frei + auf if n not in aus]
    return aus


# BAU-PROFIL = NUR EINSTELLUNGEN (03.10.2026, gefunden in der settings.json des
# Nutzers): ein Profil speicherte ALLE "bau_*"-Schluessel - auch die
# gespeicherten Bauplaene (20 MB im Profil "WipeOut/A-DD Pocket"), Jobs,
# Skills und Reihenfolgen. "Profil laden" haette damit die aktuellen Plaene
# still durch einen alten Stand ersetzt (Fortschritt, Haken, Reservierungen
# weg). Ab jetzt: ein Profil traegt nur Einstellungen; Zustand und
# abgerufene Daten bleiben draussen - beim Speichern, beim Laden (alte
# Profile) und einmal per Migration.
BAU_PROFIL_OHNE = frozenset({
    "bau_profiles", "bau_saved_plans", "bau_live_jobs", "bau_owned_bp",
    "bau_char_skills", "bau_char_slots", "bau_char_free", "bau_char_free_ts",
    "bau_char_roles", "bau_char_implant", "bau_char_reproc_implant",
    "bau_char_reproc_implant_hand", "bau_structures", "bau_struct_scan_ts",
    "bau_online_windows", "bau_calendar", "bau_inv_zu", "bau_inv_auf",
    "bau_rollen_vorbelegt",
})


def bau_profil_schluessel(k) -> bool:
    """Gehoert der Schluessel in ein Bau-Profil? Nur Einstellungen - keine
    Plaene, keine Plan-Reihenfolge/-Ansicht, keine abgerufenen Daten, keine
    Migrations-Marker."""
    k = str(k)
    return (k.startswith("bau_") and k not in BAU_PROFIL_OHNE
            and not k.startswith(("bau_plan_", "bau_multi_"))
            and not k.endswith("_applied"))


def bau_profil_bereinigen(snap) -> dict:
    """Ein Profil (auch ein altes) auf seine Einstellungen reduzieren."""
    return {k: v for k, v in (snap or {}).items() if bau_profil_schluessel(k)}


ARCHIV_FRIST_SEK = 30 * 86400     # erledigte Plaene aelter als 30 Tage


def bauplan_archiv_path() -> str:
    return os.path.join(app_data_dir(), "bauplan_archiv.json")


_ARCHIV_ANZAHL = {"sig": None, "n": 0}


def bauplan_archiv_anzahl() -> int:
    """Wie viele Plaene liegen im Archiv? 0 bei fehlender/unlesbarer Datei.

    GEMERKT (emm1470): die Seite "My build plans" fragt dreimal, und beim
    Nutzer sind es 20 MB. Gezaehlt wird neu, sobald sich die Datei aendert
    (Pfad, Groesse, Aenderungszeit). AUCH UEBER DEN NEUSTART HINWEG
    (emm1825): das Zaehlen hielt den Start 0,6 s an - die Zahl liegt mit
    Groesse und Aenderungszeit in einer kleinen Datei daneben."""
    try:
        pfad = bauplan_archiv_path()
        st = os.stat(pfad)
        sig = (pfad, st.st_size, st.st_mtime_ns)
        if _ARCHIV_ANZAHL["sig"] != sig:
            _da = [st.st_size, st.st_mtime_ns]
            n = None
            try:
                with open(pfad + ".count", encoding="utf-8") as f:
                    _alt = json.load(f)
                if _alt[:2] == _da:
                    n = int(_alt[2])
            except Exception:
                pass
            if n is None:
                with open(pfad, encoding="utf-8") as f:
                    n = len(json.load(f) or [])
                try:
                    with open(pfad + ".count", "w", encoding="utf-8") as f:
                        json.dump(_da + [n], f)
                except OSError:
                    pass
            _ARCHIV_ANZAHL.update({"sig": sig, "n": n})
        return _ARCHIV_ANZAHL["n"]
    except Exception:
        return 0


def archiv_faellig(plans, jetzt):
    """Welche Plaene duerfen ins Archiv? Rein (emm388, 04.10.2026, Nutzer:
    "solange du Bauplaene nicht einfach loeschst, ist es okay").

    Faellig: von Hand abgeschlossen (`done_manual`) und seit mehr als 30
    Tagen (`done_ts`). NIE faellig: ein Plan, den ein VERBLEIBENDER Plan als
    Quelle (`quellen`) nennt - sonst verloere ein offenes Buendel sein
    Mitglied (bzw. "Reopen" sein Ziel). Die Pruefung laeuft, bis sich nichts
    mehr aendert: faellt ein Buendel heraus, bleiben auch seine Mitglieder."""
    plans = list(plans or [])
    s = set()
    for p in plans:
        try:
            ts = float(p.get("done_ts") or 0)
        except (TypeError, ValueError):
            ts = 0.0
        if p.get("done_manual") and ts and (jetzt - ts) >= ARCHIV_FRIST_SEK:
            s.add(str(p.get("id")))
    while True:
        halter = set()
        for p in plans:
            if str(p.get("id")) in s:
                continue
            for q in (p.get("quellen") or []):
                halter.add(str(q))
        neu = s - halter
        if neu == s:
            return [p for p in plans if str(p.get("id")) in s]
        s = neu


def plaene_archivieren(data, jetzt=None) -> int:
    """Faellige erledigte Plaene aus den Settings in bauplan_archiv.json
    VERSCHIEBEN (nie loeschen). Erst wenn die Archivdatei sicher geschrieben
    ist, verlassen die Plaene die Settings; ist die vorhandene Archivdatei
    unlesbar, passiert NICHTS (lieber eine grosse settings.json als ein
    verlorener Plan). Gibt die Zahl der verschobenen Plaene zurueck."""
    import time as _t
    jetzt = jetzt if jetzt is not None else _t.time()
    plans = data.get("bau_saved_plans") or []
    weg = archiv_faellig(plans, jetzt)
    if not weg:
        return 0
    pfad = bauplan_archiv_path()
    alt = []
    if os.path.exists(pfad):
        try:
            with open(pfad, encoding="utf-8") as f:
                alt = json.load(f) or []
            if not isinstance(alt, list):
                return 0
        except Exception:
            return 0
    for p in weg:
        q = dict(p)
        q["archiviert_ts"] = jetzt
        alt.append(q)
    if not _archiv_schreiben(alt):
        return 0
    ids = {str(p.get("id")) for p in weg}
    data["bau_saved_plans"] = [p for p in plans if str(p.get("id")) not in ids]
    for k in ("bau_plan_reihenfolge", "bau_plan_eigene_folge", "bau_plan_sortierung"):
        if isinstance(data.get(k), list):
            data[k] = [x for x in data[k] if str(x) not in ids]
    return len(weg)


def _archiv_schreiben(liste) -> bool:
    """Die Archivdatei SICHER schreiben (erst Nebendatei, dann tauschen)."""
    import tempfile
    fd, tmp = tempfile.mkstemp(prefix="archiv-", suffix=".tmp", dir=app_data_dir())
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(liste, f, separators=(",", ":"))
            f.flush()
            os.fsync(f.fileno())
        _tauschen(tmp, bauplan_archiv_path())
        return True
    except Exception:
        try:
            os.remove(tmp)
        except OSError:
            pass
        return False


_ARCHIV_VORAB = {"sig": None, "plaene": None}


def _archiv_sig():
    try:
        pfad = bauplan_archiv_path()
        st = os.stat(pfad)
        return (pfad, st.st_size, st.st_mtime_ns)
    except OSError:
        return None


def _json_in_teilen(text, i, tiefe, lesen=json.JSONDecoder().raw_decode,
                    leer=re.compile(r"[ \t\n\r]*").match):
    """(Wert, Ende) wie `raw_decode`, aber die obersten `tiefe` Ebenen Stueck
    fuer Stueck (emm1830): `json` haelt den Python-Schluessel bis zum Ende
    eines Stuecks, ein einzelner Plan mit 5 MB hielt das Fenster 0,1 s an.
    Kaputter Text: ValueError oder IndexError, wie sonst auch."""
    z = text[i]
    if tiefe <= 0 or z not in "[{":
        return lesen(text, i)
    zu, aus = ("]", []) if z == "[" else ("}", {})
    i = leer(text, i + 1).end()
    if text[i] == zu:
        return aus, i + 1
    while True:
        if zu == "}":
            if text[i] != '"':
                raise ValueError("json: key expected")
            k, i = lesen(text, i)
            i = leer(text, i).end()
            if text[i] != ":":
                raise ValueError("json: ':' expected")
            i = leer(text, i + 1).end()
            aus[k], i = _json_in_teilen(text, i, tiefe - 1)
        else:
            v, i = _json_in_teilen(text, i, tiefe - 1)
            aus.append(v)
        i = leer(text, i).end()
        if text[i] == zu:
            return aus, i + 1
        if text[i] != ",":
            raise ValueError("json: ',' expected")
        i = leer(text, i + 1).end()


def bauplan_archiv_vorlesen():
    """Das Archiv im HINTERGRUND lesen (emm1718) und fuer den naechsten
    `bauplan_archiv_lesen` bereitlegen. GEMESSEN: 26 MB, 0,4 s am Stueck (neben
    einem Hintergrund-Faden ueber 1 s) - das Fenster stand solange bei jedem
    Laden. PLAN FUER PLAN: `json` gibt den Python-Schluessel erst am Ende
    eines Stuecks her, das ganze Archiv am Stueck hielte das Fenster auch
    von hier aus an. Bei jeder Unklarheit: nichts bereitlegen."""
    sig = _archiv_sig()
    if sig is None or _ARCHIV_VORAB["sig"] == sig:
        return False
    try:
        import time as _t
        with open(sig[0], encoding="utf-8") as f:
            text = f.read()
        i, aus = text.index("[") + 1, []
        while True:
            while text[i] in " ,\r\n\t":
                i += 1
            if text[i] == "]":
                break
            p, i = _json_in_teilen(text, i, 2)                  # emm1830
            aus.append(p)
            _t.sleep(0.002)
        if text[i + 1:].strip() or _archiv_sig() != sig:
            return False
        _ARCHIV_VORAB.update({"sig": sig, "plaene": aus})
        return True
    except Exception:
        return False


def bauplan_archiv_lesen():
    """Die archivierten Plaene. [] bei fehlender Datei, None bei UNLESBARER
    (dann darf niemand die Datei ueberschreiben - sonst waeren Plaene weg)."""
    pfad = bauplan_archiv_path()
    if not os.path.exists(pfad):
        return []
    # (emm1718) im Hintergrund schon gelesen? EINMAL hergeben (wer die Plaene
    # bekommt, darf sie veraendern) und nur, wenn die Datei dieselbe ist.
    vorab, sig = _ARCHIV_VORAB["plaene"], _ARCHIV_VORAB["sig"]
    _ARCHIV_VORAB.update({"sig": None, "plaene": None})
    if vorab is not None and sig == _archiv_sig():
        return [p for p in vorab if isinstance(p, dict)]
    try:
        with open(pfad, encoding="utf-8") as f:
            alt = json.load(f) or []
        return [p for p in alt if isinstance(p, dict)] if isinstance(alt, list) else None
    except Exception:
        return None


_ARCHIV_KURZ = {"sig": None, "zeilen": []}


def bauplan_archiv_kurz():
    """Je archiviertem Plan nur, was die Gewinn-Uebersicht braucht: id,
    quellen, gewinn_fest (emm1470) - gemerkt wie `bauplan_archiv_anzahl`,
    bis sich die Datei aendert. NUR LESEN."""
    try:
        pfad = bauplan_archiv_path()
        st = os.stat(pfad)
        sig = (pfad, st.st_size, st.st_mtime_ns)
    except OSError:
        return []
    if _ARCHIV_KURZ["sig"] != sig:
        alt = bauplan_archiv_lesen()
        if alt is None:
            return []
        _ARCHIV_KURZ.update({"sig": sig, "zeilen": [
            {k: p.get(k) for k in ("id", "quellen", "gewinn_fest")}
            for p in alt]})
    return _ARCHIV_KURZ["zeilen"]


def plaene_ins_archiv(data, ids, jetzt=None) -> int:
    """VON HAND archivieren (emm949, Nutzer 15.11.2026: "gerne wuerde ich
    Plaene archivieren und ausblenden koennen und bei Bedarf zurueckholen").
    Verschiebt die genannten ERLEDIGTEN Plaene ins Archiv - ein Buendel nimmt
    seine Mitglieder (`quellen`) mit. NICHT verschoben wird ein Plan, der
    nicht erledigt ist oder den ein verbleibender Plan als Quelle nennt.
    Erst wenn die Archivdatei sicher steht, verlassen die Plaene die
    Settings (Speichern macht der Aufrufer)."""
    import time as _t
    jetzt = jetzt if jetzt is not None else _t.time()
    plans = list(data.get("bau_saved_plans") or [])
    s = {str(i) for i in (ids or [])}
    for p in plans:
        if str(p.get("id")) in s:
            s |= {str(q) for q in (p.get("quellen") or [])}
    s = {str(p.get("id")) for p in plans
         if str(p.get("id")) in s and p.get("done_manual")}
    while True:
        halter = set()
        for p in plans:
            if str(p.get("id")) not in s:
                halter |= {str(q) for q in (p.get("quellen") or [])}
        frei = s - halter
        if frei == s:
            break
        s = frei
    if not s:
        return 0
    alt = bauplan_archiv_lesen()
    if alt is None:
        return 0
    for p in plans:
        if str(p.get("id")) in s:
            q = dict(p)
            q["archiviert_ts"] = jetzt
            alt.append(q)
    if not _archiv_schreiben(alt):
        return 0
    data["bau_saved_plans"] = [p for p in plans if str(p.get("id")) not in s]
    for k in ("bau_plan_reihenfolge", "bau_plan_eigene_folge", "bau_plan_sortierung"):
        if isinstance(data.get(k), list):
            data[k] = [x for x in data[k] if str(x) not in s]
    return len(s)


def plaene_aus_archiv(data, ids, speichern=None) -> int:
    """Archivierte Plaene ZURUECKHOLEN (emm949). Ein Buendel bringt seine
    Mitglieder mit. Reihenfolge gegen Verlust: erst stehen die Plaene wieder
    in den Settings (und `speichern(data)` ist gelaufen), DANN verlassen sie
    die Archivdatei - bricht es dazwischen ab, steht ein Plan doppelt, nie
    gar nicht. Was schon in den Settings steht, wird nicht verdoppelt."""
    alt = bauplan_archiv_lesen()
    if not alt:
        return 0
    s = {str(i) for i in (ids or [])}
    for p in alt:
        if str(p.get("id")) in s:
            s |= {str(q) for q in (p.get("quellen") or [])}
    holen = [p for p in alt if str(p.get("id")) in s]
    if not holen:
        return 0
    plans = list(data.get("bau_saved_plans") or [])
    da = {str(p.get("id")) for p in plans}
    for p in holen:
        if str(p.get("id")) in da:
            continue
        q = dict(p)
        q.pop("archiviert_ts", None)
        plans.append(q)
        da.add(str(p.get("id")))
    data["bau_saved_plans"] = plans
    if speichern is not None:
        speichern(data)
    weg = {str(p.get("id")) for p in holen}
    _archiv_schreiben([p for p in alt if str(p.get("id")) not in weg])
    return len(holen)


# Was "Build in parallel" (emm1094-1110) an einem Plan hinterlaesst.
PARALLEL_FELDER = ("planer_fest", "bp_res", "parallel_s", "parallel_warte_s",
                   "parallel_mit_forschung", "planer_rest")


def parallel_ausbauen(data) -> bool:
    """"Build in parallel" gibt es nicht mehr (emm1115, Nutzer 28.11.2026:
    "pararell will ich nicht mehr" - ersetzt durch "Merge build plans").
    Alte Verteilungen werden beim Laden GELOEST, genau wie "Release all"
    es tat: keine feste Planer-Eingabe, keine reservierten Blaupausen,
    keine Gruppe - jeder Plan rechnet wieder fuer sich, die Charaktere
    sind im Run planner wieder frei waehlbar. Die MATERIAL-Reservierung
    und alles andere am Plan bleiben unberuehrt. Ohne das hielte ein Plan
    seine alte Zuteilung fuer immer fest (Regel 7a: ein Wert ohne
    Bedienelement darf nichts mehr rechnen). Auch die in einem
    verschmolzenen Plan abgelegten alten Plaene (`merge_von`) werden
    bereinigt. Wiederholbar. -> True, wenn etwas geaendert wurde."""
    geaendert = False

    def _plan(p):
        nonlocal geaendert
        if not isinstance(p, dict):
            return
        for k in PARALLEL_FELDER:
            if k in p:
                p.pop(k, None)
                geaendert = True
        for a in (p.get("merge_von") or []):
            _plan(a)

    for p in ((data or {}).get("bau_saved_plans") or []):
        _plan(p)
    if (data or {}).get("bau_parallel"):
        data["bau_parallel"] = []
        geaendert = True
    return geaendert


def own_trip_in_extra(p) -> bool:
    """"OWN TRIP" IST AUSGEBAUT (emm1136, Nutzer 29.11.2026: "Theoretisch
    koennte man own trip auch entfernen weil unten haetten wir ja Extra Cost
    wo man einen einmaligen pauschalbetrag eingeben kann" -> "Ja, entfernen").
    Ein Plan, der noch einen Betrag traegt, verliert ihn nicht: er wandert
    EINMAL in `extra_cost` (dieselbe Wirkung auf den Gewinn, seit emm1135
    zaehlte er ohnehin einmal). -> True, wenn etwas umgezogen ist."""
    if not isinstance(p, dict):
        return False
    try:
        alt = float(p.get("transport_trip_cost") or 0)
    except (TypeError, ValueError):
        alt = 0.0
    if alt <= 0:
        return False
    try:
        extra = float(p.get("extra_cost") or 0)
    except (TypeError, ValueError):
        extra = 0.0
    p["extra_cost"] = extra + alt
    p["transport_trip_cost"] = 0.0
    return True


def own_trip_ausbauen(data: dict) -> bool:
    """Alle gespeicherten Plaene umziehen und den globalen Wert leeren -
    ein Feld ohne Bedienelement darf nichts mehr rechnen (Regel 7a).
    Wiederholbar."""
    n = sum(1 for p in (data.get("bau_saved_plans") or [])
            if own_trip_in_extra(p))
    if data.get("bau_transport_trip_cost"):
        data["bau_transport_trip_cost"] = 0.0
        n += 1
    return bool(n)


def end_rolle_nachziehen(data: dict) -> bool:
    """Einmalig (emm1128): die neue Rolle "End product" bekommt genau die
    Charaktere, die bisher "Build" hatten - global UND in den Rollen jedes
    gespeicherten Plans. Damit plant jeder Plan nach dem Update wie vorher
    (Regel 7c). -> True, wenn etwas geaendert wurde."""
    if data.get("bau_end_rolle_da"):
        return False
    data["bau_end_chars"] = list(data.get("bau_build_chars") or [])
    for p in (data.get("bau_saved_plans") or []):
        r = p.get("rollen") if isinstance(p, dict) else None
        if isinstance(r, dict) and "bau_end_chars" not in r \
                and "bau_build_chars" in r:
            r["bau_end_chars"] = list(r.get("bau_build_chars") or [])
    data["bau_end_rolle_da"] = True
    return True


def _nach_migrationen(data: dict) -> dict:
    parallel_ausbauen(data)                    # emm1115
    end_rolle_nachziehen(data)                 # emm1128
    own_trip_ausbauen(data)                    # emm1136
    # Migration (emm563, 1.1.4): die Runplaner-Zielzeit war global und ist
    # jetzt Sache des Plans. Die alten Werte RECHNEN NICHTS MEHR (Regel 7a) -
    # sie liegen sonst unsichtbar in der Datei und wuerden beim naechsten
    # Umbau versehentlich wieder gelesen. Ohne Marker: Entfernen ist
    # wiederholbar.
    data.pop("bau_runplan_ziel", None)
    data.pop("bau_runplan_ziel_std", None)
    # Migration: tx_cache_minutes war nie über die UI einstellbar - jeder
    # gespeicherte Wert von genau 30 ist also der alte hartkodierte Default,
    # nicht eine bewusste Nutzerwahl. Auf den neuen, kürzeren Default heben,
    # damit neue Transaktionen schneller sichtbar werden.
    if data.get("tx_cache_minutes") == 30:
        data["tx_cache_minutes"] = DEFAULT_SETTINGS["tx_cache_minutes"]
    # Migration (Nutzer-Wunsch: "in die Standardisierung aufnehmen"): die
    # beiden Invention-Einkaufshaken sind ab jetzt Standard AN. Ein frueher
    # gespeichertes False haette den neuen Default fuer immer verdeckt.
    # GENAU EINMAL nachziehen, per Marker - danach gilt wieder ausschliesslich
    # die Nutzerwahl (sonst koennte man sie nie wieder ausschalten).
    _migrated = False
    if not data.get("bau_buy_inv_default_applied"):
        data["bau_buy_datacores"] = True
        data["bau_buy_decryptors"] = True
        data["bau_buy_inv_default_applied"] = True
        _migrated = True
    # Migration: die Kategorie-ME/TE ("ANDERE BLAUPAUSEN") waren kurzzeitig
    # "letzter Reglerwert wird globaler Standard". Ein versehentlicher
    # Pfeilklick konnte damit z.B. TE 19 % zum Standard fuer ALLE kuenftigen
    # Plaene machen. Nutzer-Entscheid: Standard ist fest 10/20, Abweichungen
    # gehoeren in den EINZELNEN Bauplan (wird dort mitgespeichert). Einmalig
    # auf die Defaults zuruecksetzen, damit keine verirrten Werte kleben.
    if not data.get("bau_cat_me_te_reset_applied"):
        for _k in ("bau_me_component", "bau_te_component",
                   "bau_me_t1hull", "bau_te_t1hull",
                   "bau_me_fuel", "bau_te_fuel",
                   "bau_me_tools", "bau_te_tools"):
            data[_k] = DEFAULT_SETTINGS[_k]
        data["bau_cat_me_te_reset_applied"] = True
        _migrated = True
    # Migration: frueher galt ENTWEDER ISK/m3 ODER Pauschale/Fahrt (Dropdown).
    # Jetzt zaehlen beide. Ein liegengebliebener Wert der damals INAKTIVEN
    # Variante wuerde ab sofort ploetzlich Kosten verursachen, die der Nutzer
    # nie gewollt hat - deshalb einmalig auf 0 setzen.
    if not data.get("bau_transport_both_applied"):
        _m = data.get("bau_transport_mode")
        if _m == "per_trip":
            data["bau_transport_rate"] = 0.0
        elif _m == "per_m3":
            data["bau_transport_trip_cost"] = 0.0
        data["bau_transport_both_applied"] = True
        _migrated = True
    # ROLLEN-HAKEN FUER SCHON VERKNUEPFTE CHARAKTERE (Sitzung 19).
    # Wer seine Charaktere vor dieser Fassung verknuepft hat, hat womoeglich
    # gar keine Rollen gesetzt - dann bleiben Runplaner UND Blueprints-Tabelle
    # leer, ohne dass irgendwo steht warum. Neue Charaktere bekommen die Haken
    # jetzt beim Verknuepfen (_bau_rollen_vorbelegen); die bestehenden holt
    # diese Einmal-Migration nach.
    #
    # NUR wenn NICHTS gesetzt ist. Wer bewusst einzelne Charaktere abgewaehlt
    # hat, hat mindestens einen drin - dem wird hier nichts umgestellt.
    if not data.get("bau_rollen_vorbelegt"):
        _rollen = ("bau_build_chars", "bau_end_chars", "bau_reaction_chars",
                   "bau_invention_chars", "bau_copy_chars")
        if not any(data.get(_k) for _k in _rollen):
            try:
                from . import store as _st
                _cids = [int(c["character_id"]) for c in _st.list_characters()]
            except Exception:
                _cids = []
            if _cids:
                for _k in _rollen:
                    data[_k] = list(_cids)
        data["bau_rollen_vorbelegt"] = True
        _migrated = True
    # BESTANDS-POOL FUER ROLLEN JE PLAN (emm426): einmalig die heutigen
    # Rollen-Charaktere merken - ab jetzt koennen Plaene eigene Rollen
    # tragen, ihr Bestand soll aber fuer jeden Plan weiter zaehlen.
    if "bau_rollen_pool" not in data:
        _pool = set()
        for _k in ("bau_build_chars", "bau_end_chars", "bau_reaction_chars",
                   "bau_invention_chars", "bau_copy_chars"):
            for _c in (data.get(_k) or []):
                try:
                    _pool.add(int(_c))
                except (TypeError, ValueError):
                    continue
        data["bau_rollen_pool"] = sorted(_pool)
        _migrated = True
    # REAGENZGLAS-EMOJI AUS ALTEN PLAN-NAMEN (Nutzer 18.09.2026: "diese
    # Reagenzglas-Emojis im Profit-Tab muessen weg"). Eine fruehere Fassung
    # nannte erfindbare T2-Zeilen "\U0001F9EA Name"; gespeicherte Plaene
    # tragen das Zeichen bis heute in label und item_name. Hier einmalig
    # abstreifen - im Code entsteht es nicht mehr.
    for _p in (data.get("bau_saved_plans") or []):
        for _k in ("label", "item_name"):
            _v = _p.get(_k)
            if isinstance(_v, str) and plan_name_bereinigen(_v) != _v:
                _p[_k] = plan_name_bereinigen(_v)
                _migrated = True
    # QUELLEN OFFENER BUENDEL SIND NIE EINGEFROREN (26.09.2026, s.
    # buendel_quellen_freigeben). Idempotent: beim zweiten Lauf gibt es
    # nichts mehr zu aendern.
    if buendel_quellen_nachziehen(data.get("bau_saved_plans") or []):
        _migrated = True
    # MITGLIEDER ABGESCHLOSSENER BUENDEL (29.09.2026): Buendel, die VOR emm269
    # abgeschlossen wurden, liessen ihre Einzelplaene offen - sie bekamen
    # Rang #3/#4/#5 und schoben neue Plaene nach hinten (Nutzer-Screenshot
    # "Linsen Multiplan 1 #6"). Dasselbe wie "Done" am Buendel heute:
    # abschliessen mit Merker, "Reopen" am Buendel oeffnet sie wieder.
    # EINMAL (Marker) - wer danach ein Mitglied selbst oeffnet, behaelt das.
    if not data.get("buendel_done_nachgezogen"):
        _pl = data.get("bau_saved_plans") or []
        _nach_id = {str(x.get("id")): x for x in _pl}
        for _b in _pl:
            try:
                _ist_b = int(_b.get("type_id", 0) or 0) == -1
            except (TypeError, ValueError):
                _ist_b = False
            if not _ist_b or not _b.get("done_manual"):
                continue
            for _qid in (_b.get("quellen") or []):
                _q = _nach_id.get(str(_qid))
                if _q is not None and not _q.get("done_manual"):
                    _q["done_manual"] = True
                    _q["reserve"] = False
                    _q["done_durch_buendel"] = _b.get("id")
        data["buendel_done_nachgezogen"] = True
        _migrated = True
    # INVENTION WIEDER AN (emm385, 03.10.2026): die Einstellung ist seit
    # langem unsichtbar, stand bei manchen Nutzern aber noch auf "aus"
    # (geerbt von einem alten gespeicherten Plan) - Decryptoren wirkten dann
    # nicht. EINMAL zuruecksetzen; der Code rechnet ohnehin immer mit Invention.
    if not data.get("bau_invention_an_applied"):
        data["bau_invention"] = True
        data["bau_invention_an_applied"] = True
        _migrated = True
    # REPROCESSING-STEUER JE STRUKTUR (emm496, Nutzer 09.10.2026: "einmal
    # eingegebene Steuer soll auf zukuenftig erstellten Bauplaenen
    # uebernommen werden, solange die selbe Reprocessing Struktur gewaehlt
    # ist"): der alte GLOBALE Wert wandert EINMAL unter die damals
    # gewaehlte Struktur, danach zaehlt nur noch die Karte je Struktur.
    if not data.get("reproc_steuer_map_applied"):
        try:
            _alt_st = float(data.get("bau_reproc_steuer") or 0.0)
        except (TypeError, ValueError):
            _alt_st = 0.0
        if _alt_st > 0 and not (data.get("bau_reproc_steuer_map") or {}):
            data["bau_reproc_steuer_map"] = {
                str(data.get("bau_reprocess_struct") or "npc"): _alt_st}
        data["reproc_steuer_map_applied"] = True
        _migrated = True
    # ALTE BAU-PROFILE ENTSCHLACKEN (03.10.2026): Plaene, Jobs, Skills raus
    # (siehe BAU_PROFIL_OHNE). EINMAL per Marker.
    if not data.get("bau_profile_bereinigt"):
        _pr = data.get("bau_profiles")
        if isinstance(_pr, dict):
            data["bau_profiles"] = {_n: bau_profil_bereinigen(_v)
                                    for _n, _v in _pr.items() if isinstance(_v, dict)}
        data["bau_profile_bereinigt"] = True
        _migrated = True
    # FUNFACT-STATISTIK NACHTRAGEN (emm570, 1.1.5): was beim ersten Start
    # schon abgeschlossen ist - gespeicherte UND archivierte Plaene -, kommt
    # EINMAL in settings["funfact"]. Ein unlesbares Archiv zaehlt einfach
    # nicht mit (lieber zu wenig gezaehlt als eine Migration, die abbricht).
    if not data.get("funfact_applied"):
        try:
            import time as _t_ff
            from . import funfact as _ff
            _arch = []
            try:
                with open(bauplan_archiv_path(), encoding="utf-8") as _f_ff:
                    _arch = json.load(_f_ff) or []
                if not isinstance(_arch, list):
                    _arch = []
            except Exception:
                _arch = []
            _stand = data.get("funfact")
            if not isinstance(_stand, dict):
                _stand = _ff.leer()
            _ff.nachtragen(_stand, list(data.get("bau_saved_plans") or []) + _arch,
                           _t_ff.time())
            data["funfact"] = _stand
            data["funfact_applied"] = True
            _migrated = True
        except Exception:
            pass
    # done_manual ohne Zeitstempel bekommt ihn JETZT (nie rueckwirkend raten).
    # KEIN AUTOMATISCHES ARCHIVIEREN MEHR (emm949, Nutzer 15.11.2026: "geht
    # das automatisch? das mag ich nicht") - emm388 schob erledigte Plaene
    # nach 30 Tagen von selbst ins Archiv; ab jetzt nur noch von Hand
    # (`plaene_ins_archiv`, Knopf "Archive" auf der Karte).
    try:
        import time as _t_arch
        for _p in (data.get("bau_saved_plans") or []):
            if _p.get("done_manual") and not _p.get("done_ts"):
                _p["done_ts"] = _t_arch.time()
                _migrated = True
    except Exception:
        pass
    if _migrated:
        try:
            save_settings(data)   # Marker muss ueberleben, sonst Endlos-Lauf
        except Exception:
            pass
    return data


def save_settings(settings: dict) -> None:
    """Atomar speichern: erst vollständig in eine Temp-Datei im selben Ordner
    schreiben, dann per os.replace über die alte Datei schieben (atomar, auch
    unter Windows). Grund: settings.json enthält Guthaben/Subs/Trial und
    gespeicherte Baupläne - ein Absturz mitten im Schreiben (oder zwei Threads
    gleichzeitig) darf die Datei nicht halb geschrieben zurücklassen, sonst
    fällt load_settings still auf die Defaults zurück und alles ist weg."""
    # Ein noch laufendes Hintergrund-Schreiben ZUERST abwarten, sonst koennte
    # es hinterher den aelteren Stand ueber den neueren schieben.
    flush_settings()
    _schreibe_settings(_settings_text(settings))
    with _schreib_sperre_holen():
        _schreib_offen["text"] = None      # ueberholt (emm1810)


def _settings_text(settings: dict) -> str:
    """EINE Stelle fuer den JSON-Text (emm388, 04.10.2026, Nutzer: "machen").
    OHNE Einrueckung: an seiner echten settings.json (39 MB) gemessen dauerte
    `json.dumps(indent=2)` 1,7 s je Speichern, kompakt 0,34 s - und die Datei
    wird nebenbei kleiner. Lesbarkeit braucht die Datei nicht, sie wird nur
    von Programmen gelesen."""
    return json.dumps(settings, separators=(",", ":"))


def _schreibe_settings(text: str) -> None:
    """Der eigentliche atomare Schreibvorgang - Text rein, Datei raus."""
    import tempfile
    # (emm1810) Beim Start nicht lesbar und auch nicht beiseitezulegen: dann
    # liegen hier noch die echten Einstellungen - nie ueberschreiben.
    if (defekte_settings_kopie
            and defekte_settings_kopie == settings_path()
            and os.path.exists(settings_path())):
        _rette_defekte_settings(settings_path())
        if defekte_settings_kopie == settings_path():
            raise OSError("settings.json is locked by another program")
    fd, tmp_path = tempfile.mkstemp(prefix="settings-", suffix=".tmp",
                                    dir=app_data_dir())
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        _tauschen(tmp_path, settings_path())
    except Exception:
        # Halb geschriebene Temp-Datei nicht liegen lassen; Original bleibt
        # unangetastet gültig.
        try:
            os.remove(tmp_path)
        except OSError:
            pass
        raise


# ---- Hintergrund-Schreiben ---------------------------------------------------
# NUTZER-BEFUND (Sitzung 10 + 11): "wenn ich da mehrere Sachen und Charaktere
# austauschen und anhaken will, dauert es sehr lange, teilweise friert mir das
# Tool fast ein" - nachgemessen ~3 s je Klick auf seinem Rechner.
#
# GEMESSEN (hier, an einer settings.json in seiner Groessenordnung):
#   JSON-Text bauen  ~57 ms   <- muss auf dem Oberflaechen-Faden passieren,
#                                sonst koennte sich das Dict waehrenddessen
#                                aendern ("dictionary changed size")
#   Platte + fsync    ~8 ms   <- hier auf schneller SSD ohne Virenscanner;
#                                bei ihm ist GENAU DAS der teure Teil, weil
#                                der Scanner jede frisch angelegte Temp-Datei
#                                anfasst, bevor os.replace sie umhaengt.
# Deshalb wird der teure Teil ausgelagert: der Text entsteht sofort (der Stand
# ist damit eingefroren und kann nicht mehr verlorengehen), das Schreiben
# laeuft im Hintergrund. Die Oberflaeche wartet nicht mehr auf die Platte.
_schreib_sperre = None
_schreib_offen = {"text": None}
_schreib_faden = None


def _schreib_sperre_holen():
    global _schreib_sperre
    if _schreib_sperre is None:
        import threading
        _schreib_sperre = threading.Lock()
    return _schreib_sperre


def save_settings_async(settings: dict) -> None:
    """Wie save_settings, aber die Platte wartet nicht auf die Oberflaeche.

    Der JSON-Text wird SOFORT erzeugt (Momentaufnahme - spaetere Aenderungen
    am Dict koennen ihn nicht mehr verfaelschen), geschrieben wird er von
    einem Hintergrundfaden. Laeuft schon einer, uebernimmt der einfach den
    neuesten Text - es gibt also nie eine Warteschlange veralteter Staende,
    immer nur den letzten.
    """
    import threading
    global _schreib_faden
    text = _settings_text(settings)
    with _schreib_sperre_holen():
        _schreib_offen["text"] = text
        if _schreib_faden is not None and _schreib_faden.is_alive():
            return                      # laufender Faden nimmt den neuen Text
        _schreib_faden = threading.Thread(target=_schreib_schleife,
                                          name="settings-writer", daemon=True)
        _schreib_faden.start()


def _schreib_schleife():
    global _schreib_faden
    while True:
        with _schreib_sperre_holen():
            text = _schreib_offen["text"]
            _schreib_offen["text"] = None
            if text is None:
                # (emm1810) NOCH UNTER DER SPERRE abmelden: ein Faden, der
                # nichts mehr nimmt, aber noch "lebt", bekam sonst den
                # naechsten Stand hingelegt - und der wurde nie geschrieben.
                _schreib_faden = None
                return
        try:
            _schreibe_settings(text)
        except Exception:
            # der Stand geht nicht verloren: `flush_settings` (jedes
            # Speichern, Schliessen) und der naechste Aufruf schreiben ihn
            with _schreib_sperre_holen():
                if _schreib_offen["text"] is None:
                    _schreib_offen["text"] = text
                _schreib_faden = None
            return


def flush_settings(timeout: float = 10.0) -> None:
    """Auf ein laufendes Hintergrund-Schreiben warten.

    Wird vor jedem synchronen Speichern und beim Schliessen des Programms
    gerufen: ein Fenster-Schliessen darf die letzte Auswahl nicht mitnehmen,
    nur weil sie noch im Hintergrund unterwegs war.
    """
    faden = _schreib_faden
    if faden is not None and faden.is_alive():
        faden.join(timeout)
        if faden.is_alive():
            return
    # (emm1810) Ist das Schreiben im Hintergrund gescheitert, liegt der Stand
    # noch hier - jetzt nachholen.
    with _schreib_sperre_holen():
        text = _schreib_offen["text"]
        _schreib_offen["text"] = None
    if text is None:
        return
    try:
        _schreibe_settings(text)
    except Exception:
        with _schreib_sperre_holen():
            if _schreib_offen["text"] is None:
                _schreib_offen["text"] = text


def wirksamer_callback_port(settings) -> int:
    """Der Port, mit dem der Login WIRKLICH laeuft (emm1252).

    Discord (Spaceballs 2, 04.12.2026): "there seems to be a problem when
    one wants to add a new char or re-link an existing char - occured after
    I had made a change in settings ... The redirect URL does not match any
    of the configured values for this client."
    NACHGESTELLT: das Feld "Callback port" der Einstellungen nahm das
    MAUSRAD an - wer ueber die Seite rollte, stellte 8635 still auf 8632,
    "Save" schrieb es, und die Login-Adresse passte nicht mehr zur
    eingebauten EVE-App. Die kennt genau EINE Adresse: den Vorgabe-Port.
    Deshalb: mit der EINGEBAUTEN Client-ID gilt IMMER der Vorgabe-Port,
    egal was gespeichert ist - ein verstellter Wert heilt sich damit von
    selbst. Nur wer seine EIGENE ESI-App eingetragen hat, bestimmt den
    Port selbst."""
    s = settings or {}
    vorgabe = int(DEFAULT_SETTINGS["callback_port"])
    cid = str(s.get("client_id") or "").strip()
    if cid in ("", EMBEDDED_CLIENT_ID):
        return vorgabe
    try:
        port = int(s.get("callback_port") or vorgabe)
    except (TypeError, ValueError):
        return vorgabe
    return port if 1024 <= port <= 65535 else vorgabe


def callback_url(port: int) -> str:
    return f"http://localhost:{port}/callback"

# Spenden (Nutzer-Entscheidung, Sitzung 8: Abo-Modell verworfen). Der
# Name erscheint im Spenden-Hinweis; ingame oeffnet der Spieler damit das
# Corporation-Fenster. Hier zentral aenderbar.
# Spenden-Ziel: NAME der Corporation ingame. Die ID wird zur Laufzeit ueber
# ESI aufgeloest (esi.resolve_corp_id) - so bleibt der Eintrag lesbar und
# ueberpruefbar, statt einer stillen Zahl.
# de_scan5: aus  (Eigenname einer Corporation im Spiel, wird nicht uebersetzt)
DONATION_CORP = "Der Handelsorden"
# de_scan5: an
