"""SUCHT EIN ITEM (ODER EINE BLAUPAUSE) UEBERALL - auch dort, wo Eve MoMa
es NICHT als Bestand zaehlt (Fassung 2, 08.12.2026).

WOZU: Nutzer 08.12.2026 - "suche ... Rapid Light Missile Launcher I, der
merged RD-Plan sagt ich habe alle gebaut, aber wo sind sie? sie fehlen mir
jetzt naemlich fuer die T2 produktion". Aus seinen Daten gemessen: EIN Job
mit 210 Runs, am 06.12. abgeliefert; kein Verkauf, keine Order; im
gezaehlten Bestand 0, und "Where is it? (Stock locations)" zeigt nichts.
Stock locations zaehlt nur, was mit Flag "Hangar" an einer Station/Struktur
liegt (samt Behaeltern) - NICHT Schiffe, Lieferungen, Asset Safety, den
Corp-Hangar bei ausgeschaltetem Corp-Schalter oder Ware in einem Vertrag.
Dieses Werkzeug sieht ueberall nach und raet nichts (Regel 5).
ERGEBNIS von Fassung 1: die 210 Stueck steckten in 21 laufenden CORP-Jobs
fuer Rapid Light Missile Launcher II.

FASSUNG 2 (seine Folgefrage: "warum habe ich dann so viel zu viele T2
Blueprints?"): mehrere Namen auf einmal (mit Komma getrennt), JEDE
Aktivitaet (auch Kopieren und Invention, mit Versuchen und Erfolgen), Jobs
auch ueber die BLAUPAUSE gefunden, Blaupausen im Bestand als Original/Kopie
gezaehlt, Corp-Jobs mit Installer.

WAS ES ZEIGT, je gesuchtem Namen:
  1. JEDES Vorkommen in den ROHEN Assets aller verknuepften Charaktere -
     mit Flag (Hangar, Cargo, Deliveries, AssetSafety ...), der Kette der
     Behaelter/Schiffe darueber und dem Ort.
  2. Die Industrie-Jobs (auch abgelieferte, ESI haelt rund 90 Tage), die
     es HERSTELLEN, die es als BLAUPAUSE benutzen oder die es VERBRAUCHEN.
     Bei Invention: Versuche (runs) und Erfolge (successful_runs).
  3. Offene Vertraege, in denen es steckt.
  4. Corp: Assets und Jobs je Corporation - oder der Grund, warum sie
     nicht abrufbar sind.

AUFRUF: werkzeuge\\suche_item.bat doppelklicken (sucht die Vorgabe unten)
oder mit Namen: suche_item.bat Heat Sink I, Heat Sink II Blueprint
Danach liegt `berichte\\suche_item_bericht.txt` da.
Es wird NUR GELESEN: settings.json direkt (ohne Migrationen), die
Datenbanken nur lesend, ESI nur per GET.
"""
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from eve_trader import config, esi, store   # noqa: E402

FASSUNG = 2
WURZEL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BERICHT = os.path.join(WURZEL, "berichte", "suche_item_bericht.txt")
VORGABE = ("Rapid Light Missile Launcher II Blueprint, "
           "Rapid Light Missile Launcher I")
AKTIVITAET = {1: "Fertigung", 3: "TE-Forschung", 4: "ME-Forschung",
              5: "Kopieren", 8: "Invention", 9: "Reaktion", 11: "Reaktion"}


def _z(n):
    try:
        return f"{int(n):,}".replace(",", "'")
    except (TypeError, ValueError):
        return "?"


def _settings_rohe():
    """settings.json ROH lesen (wie zeige_blaupausen: load_settings fuehrt
    Migrationen aus und wuerde dabei SCHREIBEN)."""
    data = dict(config.DEFAULT_SETTINGS)
    try:
        import json as _j
        with open(config.settings_path(), encoding="utf-8") as fh:
            data.update(_j.load(fh) or {})
    except Exception:
        data = config.load_settings() or {}
    return data


def _nur_lesen(datei):
    pfad = os.path.join(config.app_data_dir(), datei).replace("\\", "/")
    c = sqlite3.connect("file:" + pfad + "?mode=ro", uri=True, timeout=5)
    c.row_factory = sqlite3.Row
    return c


def _typen(suche):
    """{type_id: name} - erst der GENAUE Name, sonst alles, was ihn enthaelt."""
    try:
        c = _nur_lesen("ledger.db")
        rows = c.execute("select type_id,name from type_names where "
                         "lower(name)=lower(?)", (suche,)).fetchall()
        if not rows:
            rows = c.execute("select type_id,name from type_names where "
                             "lower(name) like lower(?) limit 12",
                             ("%" + suche + "%",)).fetchall()
        c.close()
        return {int(r["type_id"]): r["name"] for r in rows}
    except Exception:
        return {}


def _verbraucher(tids):
    """{produkt_tid} - Produkte, deren Rezept eines der Items braucht."""
    aus = set()
    try:
        c = _nur_lesen("industry.db")
        for t in tids:
            for r in c.execute(
                    "select distinct p.product_id from materials m join "
                    "products p on p.blueprint_id=m.blueprint_id and "
                    "p.activity_id=m.activity_id where m.material_id=?",
                    (int(t),)):
                aus.add(int(r[0]))
        c.close()
    except Exception:
        pass
    return aus


def _namen(tids):
    out = {}
    tids = sorted({int(t) for t in tids if int(t or 0) > 0})
    if not tids:
        return out
    try:
        out.update(store.cached_names(tids) or {})
    except Exception:
        pass
    fehlt = [t for t in tids if not out.get(t)]
    if fehlt:
        try:
            out.update(esi.resolve_names(fehlt) or {})
        except Exception:
            pass
    return out


def _ort_namen(settings):
    out = {str(k): str(v) for k, v in
           (settings.get("lager_ort_namen") or {}).items()}
    try:
        c = _nur_lesen("ledger.db")
        for r in c.execute("select structure_id,name from structure_cache"):
            if r["name"]:
                out.setdefault(str(r["structure_id"]), r["name"])
        c.close()
    except Exception:
        pass
    return out


def _kette(a, by_id):
    """(Wurzel-Eintrag, [Eltern von innen nach aussen])."""
    eltern, x, n = [], a, 0
    while n < 32:
        p = by_id.get(x.get("location_id"))
        if p is None:
            break
        eltern.append(p)
        x, n = p, n + 1
    return x, eltern


def _jobs_roh(client_id, cid):
    r = esi._get_with_retry(
        f"{config.ESI_BASE}/characters/{int(cid)}/industry/jobs/",
        headers=esi._auth_headers(client_id, cid),
        params={"include_completed": "true"}, timeout=30)
    r.raise_for_status()
    return list(r.json() or [])


def _corp_jobs_roh(client_id, cid, corp_id):
    rows, _ = esi._get_alle_seiten(
        f"{config.ESI_BASE}/corporations/{int(corp_id)}/industry/jobs/",
        esi._auth_headers(client_id, cid),
        params={"include_completed": "true"})
    return list(rows or [])


def _ort(oid, ortn, by_id=None):
    if oid is None:
        return "?"
    a = (by_id or {}).get(oid)
    if a is not None:                     # ein Behaelter/Schiff dieses Charakters
        w, _e = _kette(a, by_id)
        return (f"Behaelter/Schiff (item {oid}, Flag {a.get('location_flag')})"
                f" @ {ortn.get(str(w.get('location_id')), w.get('location_id'))}")
    return f"{ortn.get(str(oid), oid)}"


def _job_zeile(j, wer, tids, vn, cname, ortn, by_id=None):
    """Zwei Zeilen zu einem rohen Job - oder [] wenn er nichts mit der
    Suche zu tun hat."""
    p = int(j.get("product_type_id") or 0)
    b = int(j.get("blueprint_type_id") or 0)
    if p in tids:
        art = "STELLT HER"
    elif b in tids:
        art = "BENUTZT BLAUPAUSE"
    elif p in vn:
        art = "VERBRAUCHT"
    else:
        return []
    akt = AKTIVITAET.get(int(j.get("activity_id") or 0),
                         f"Aktivitaet {j.get('activity_id')}")
    zus = ""
    if int(j.get("activity_id") or 0) == 8:
        zus = (f" | Versuche {_z(j.get('runs'))}, Erfolge "
               f"{_z(j.get('successful_runs')) if j.get('successful_runs') is not None else '?'}")
    elif int(j.get("activity_id") or 0) == 5:
        zus = f" | Runs je Kopie {_z(j.get('licensed_runs'))}"
    return [
        f"{art} ({akt}): {wer} | Job {j.get('job_id')} | "
        f"{tids.get(p) or vn.get(p) or p} x {_z(j.get('runs'))} Runs{zus} | "
        f"{j.get('status')} | Start {j.get('start_date')} | Ende "
        f"{j.get('end_date')} | abgeliefert {j.get('completed_date') or '-'}",
        "      Installer "
        f"{cname.get(int(j.get('installer_id') or 0), j.get('installer_id'))}"
        f" | Anlage {_ort(j.get('station_id') or j.get('location_id') or j.get('facility_id'), ortn)}"
        f" | Blaupause aus {_ort(j.get('blueprint_location_id'), ortn, by_id)}"
        f" | AUSGABE-ORT {_ort(j.get('output_location_id'), ortn, by_id)}"]


def _schreib(zeilen):
    os.makedirs(os.path.dirname(BERICHT), exist_ok=True)
    with open(BERICHT, "w", encoding="utf-8") as fh:
        fh.write("\n".join(zeilen) + "\n")
    print("\n".join(zeilen))
    print("")
    print(f"Geschrieben: {BERICHT}")


def main():
    suchen = [s.strip() for s in (os.environ.get("ITEM_SUCHE")
                                  or " ".join(sys.argv[1:])
                                  or VORGABE).split(",") if s.strip()]
    z = [f"ITEM-SUCHE (Fassung {FASSUNG}): " + " | ".join(suchen), "=" * 72]
    settings = _settings_rohe()
    client_id = settings.get("client_id")
    chars = store.list_characters() or []
    if not client_id or not chars:
        z.append("Kein client_id oder kein verknuepfter Charakter - Abbruch.")
        return _schreib(z)
    ortn = _ort_namen(settings)
    cname = {int(c["character_id"]): str(c.get("character_name")
                                         or c["character_id"]) for c in chars}

    # ---- EINMAL abrufen (fuer alle Suchnamen) ---------------------------
    assets_je, jobs_je, vertr_je, fehler = {}, {}, {}, []
    for c in chars:
        cid = int(c["character_id"])
        try:
            assets_je[cid] = esi.fetch_assets_raw(client_id, cid) or []
        except Exception as e:
            fehler.append(f"{cname[cid]}: ASSET-ABRUF GESCHEITERT: {e}")
        try:
            jobs_je[cid] = _jobs_roh(client_id, cid)
        except Exception as e:
            fehler.append(f"{cname[cid]}: JOB-ABRUF GESCHEITERT: {e}")
        try:
            if config.CONTRACTS_SCOPE in (esi.granted_scopes(client_id, cid)
                                          or set()):
                vertr_je[cid] = [v for v in (esi.fetch_character_contracts(
                    client_id, cid) or []) if v.get("status") in
                    ("outstanding", "in_progress")]
            else:
                fehler.append(f"{cname[cid]}: Vertrags-Berechtigung fehlt - "
                              "Vertraege nicht geprueft")
        except Exception as e:
            fehler.append(f"{cname[cid]}: VERTRAGS-ABRUF GESCHEITERT: {e}")
    corps = {}
    for c in chars:
        k = esi.fetch_character_corporation(int(c["character_id"]))
        if k:
            corps.setdefault(int(k), []).append(int(c["character_id"]))
    corp_assets, corp_jobs, corp_name, corp_grund = {}, {}, {}, {}
    for corp_id, cids in sorted(corps.items()):
        try:
            corp_name[corp_id] = esi.fetch_corporation_name(corp_id)
        except Exception:
            corp_name[corp_id] = f"#{corp_id}"
        for cid in cids:
            if corp_id not in corp_assets:
                try:
                    corp_assets[corp_id] = (cid, esi.fetch_corporation_assets(
                        client_id, cid, corp_id))
                except Exception as e:
                    corp_grund.setdefault(corp_id, []).append(
                        f"Assets ueber {cname[cid]}: {str(e)[:60]}")
            if corp_id not in corp_jobs:
                try:
                    corp_jobs[corp_id] = (cid, _corp_jobs_roh(
                        client_id, cid, corp_id))
                except Exception as e:
                    corp_grund.setdefault(corp_id, []).append(
                        f"Jobs ueber {cname[cid]}: {str(e)[:60]}")
            if corp_id in corp_assets and corp_id in corp_jobs:
                break
    if fehler:
        z += ["", "ABRUF-HINWEISE", "-" * 72] + fehler
    vertr_items = {}

    for suche in suchen:
        z += ["", "", "#" * 72, f"### {suche}", "#" * 72]
        tids = _typen(suche)
        if not tids:
            z.append("Kein Item mit diesem Namen im Namens-Cache.")
            continue
        z.append("Gesucht: " + ", ".join(f"{n} ({t})" for t, n in tids.items()))
        vn = _namen(_verbraucher(tids))
        z.append("Wird verbraucht von: "
                 + (", ".join(sorted(str(v) for v in vn.values())) or "-"))

        # ---- 1. Assets --------------------------------------------------
        z += ["", "1. ASSETS ALLER CHARAKTERE (roh, JEDES Flag)", "-" * 72]
        summe = orig = kop = 0
        for cid, assets in assets_je.items():
            by_id = {a.get("item_id"): a for a in assets}
            treffer = [a for a in assets if int(a.get("type_id") or 0) in tids]
            if not treffer:
                continue
            tn = _namen({p.get("type_id") for a in treffer
                         for p in _kette(a, by_id)[1]})
            je = {}
            for a in treffer:
                w, eltern = _kette(a, by_id)
                q = int(a.get("quantity") or 1)
                summe += q
                if a.get("is_blueprint_copy") is True:
                    kop += q
                elif a.get("is_blueprint_copy") is False:
                    orig += q
                in_ = " in ".join(
                    f"{tn.get(p.get('type_id'), p.get('type_id'))} "
                    f"[{p.get('location_flag')}]" for p in eltern)
                k = (a.get("location_flag"), in_,
                     ortn.get(str(w.get("location_id")), w.get("location_id")),
                     a.get("is_blueprint_copy"))
                je[k] = je.get(k, 0) + q
            for (flag, in_, ort, bpc), q in sorted(je.items(), key=str):
                z.append(
                    f"{cname[cid]}: {_z(q)} x | Flag {flag}"
                    + (" | KOPIE" if bpc is True else
                       " | ORIGINAL" if bpc is False else "")
                    + (f" | in {in_}" if in_ else "") + f" | Ort {ort}")
        z.append(f"SUMME in Charakter-Assets: {_z(summe)}"
                 + (f" (Originale {_z(orig)}, Kopien {_z(kop)})"
                    if orig or kop else ""))

        # ---- 2. Jobs ----------------------------------------------------
        z += ["", "2. JOBS DER CHARAKTERE (auch abgelieferte, rund 90 Tage)",
              "-" * 72]
        n_inv = v_inv = e_inv = 0
        for cid, jobs in jobs_je.items():
            by_id = {a.get("item_id"): a for a in assets_je.get(cid, [])}
            for j in sorted(jobs, key=lambda q: str(q.get("start_date"))):
                zl = _job_zeile(j, cname[cid], tids, vn, cname, ortn, by_id)
                if zl and int(j.get("activity_id") or 0) == 8 \
                        and int(j.get("product_type_id") or 0) in tids:
                    n_inv += 1
                    v_inv += int(j.get("runs") or 0)
                    e_inv += int(j.get("successful_runs") or 0)
                z += zl
        if n_inv:
            z.append(f"INVENTION ZUSAMMEN: {_z(n_inv)} Jobs, {_z(v_inv)} "
                     f"Versuche, {_z(e_inv)} Erfolge (= neue Kopien)")

        # ---- 3. Vertraege -----------------------------------------------
        z += ["", "3. OFFENE VERTRAEGE MIT DEM ITEM", "-" * 72]
        gefunden = False
        for cid, vs in vertr_je.items():
            for v in vs:
                vid = v.get("contract_id")
                if vid not in vertr_items:
                    try:
                        vertr_items[vid] = esi.fetch_character_contract_items(
                            client_id, cid, vid)
                    except Exception as e:
                        vertr_items[vid] = []
                        z.append(f"{cname[cid]}: Vertrag {vid}: Positionen "
                                 f"nicht lesbar: {e}")
                for it in vertr_items[vid]:
                    if int(it.get("type_id") or 0) in tids:
                        gefunden = True
                        z.append(
                            f"{cname[cid]}: Vertrag {vid} ({v.get('type')}, "
                            f"{v.get('status')}) | {_z(it.get('quantity'))} x | "
                            f"{'wird abgegeben' if it.get('is_included') else 'wird verlangt'}"
                            f" | von {cname.get(int(v.get('issuer_id') or 0), v.get('issuer_id'))}"
                            f" an {cname.get(int(v.get('assignee_id') or 0), v.get('assignee_id'))}")
        if not gefunden:
            z.append("in keinem offenen Vertrag")

        # ---- 4. Corp ----------------------------------------------------
        z += ["", "4. CORP-HANGAR UND CORP-JOBS", "-" * 72]
        z.append("Corp-Schalter in Eve MoMa: "
                 + ("AN" if settings.get("use_corp") else
                    "AUS (Corp-Hangar und Corp-Jobs zaehlen dort nirgends)"))
        for corp_id in sorted(corps):
            cn = corp_name[corp_id]
            if corp_id in corp_assets:
                via, ca = corp_assets[corp_id]
                by_id = {a.get("item_id"): a for a in ca}
                tr = [a for a in ca if int(a.get("type_id") or 0) in tids]
                z.append(f"{cn}: {_z(len(ca))} Corp-Assets (ueber "
                         f"{cname[via]}), Treffer: {_z(sum(int(a.get('quantity') or 1) for a in tr))}")
                for a in tr:
                    w, eltern = _kette(a, by_id)
                    z.append(
                        f"   {_z(a.get('quantity') or 1)} x | Flag "
                        f"{a.get('location_flag')} | Kette "
                        f"{[p.get('location_flag') for p in eltern]} | Ort "
                        f"{ortn.get(str(w.get('location_id')), w.get('location_id'))}")
            if corp_id in corp_jobs:
                via, cj = corp_jobs[corp_id]
                n = 0
                for j in sorted(cj, key=lambda q: str(q.get("start_date"))):
                    zl = _job_zeile(j, f"CORP {cn}", tids, vn, cname, ortn)
                    n += bool(zl)
                    z += ["   " + x for x in zl]
                z.append(f"{cn}: {_z(len(cj))} Corp-Jobs lesbar (ueber "
                         f"{cname[via]}), davon zur Suche: {n}")
            if corp_id not in corp_assets or corp_id not in corp_jobs:
                z.append(f"{cn}: NICHT (vollstaendig) ABRUFBAR - "
                         + "; ".join((corp_grund.get(corp_id) or ["?"])[:3]))
                z.append("   (Corp-Hangar: Rolle Director; Corp-Jobs: Rolle "
                         "Factory_Manager; dazu die Corp-Berechtigungen im "
                         "Token.)")
    _schreib(z)


if __name__ == "__main__":
    main()
