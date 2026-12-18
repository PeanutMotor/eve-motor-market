"""Zeigt ALLE Invention-Jobs aus ESI seit dem Einfrieren der Bauplaene - je
T2-Blaupause die gefahrenen Versuche, die Erfolge und wer sie gefahren hat
(Fassung 1, 12.12.2026).

WOZU: Nutzer 12.12.2026 zum Rigs T2 Plan - "weisst du warum ich ploetzlich
zu wenig Material hatte ? suche nacher bitte danach". Aus Kaeufen, Plaenen
und seinem Hangar liess sich messen, DASS mehr Datacores verbraucht wurden,
als die Plaene vorsahen (Mechanical Engineering +310, Rocket Science +203) -
aber nicht, WELCHE Blaupause wie viele Versuche bekam und wie viele davon
gelangen. Das steht nur in der Job-Liste von ESI (rund 90 Tage zurueck).

Je T2-Blaupause zeigt der Bericht:
  * Jobs und Versuche (Runs) seit dem Stichtag, getrennt nach laufend und
    abgeliefert,
  * die ERFOLGE der abgelieferten Jobs (ESI: `successful_runs`) und die
    Quote daraus,
  * dieselben Zahlen je Charakter,
  * welcher gespeicherte Bauplan das Produkt dieser Blaupause baut.

GERATEN WIRD HIER NICHTS - es stehen nur Zahlen aus ESI und aus den
gespeicherten Plaenen da.

AUFRUF: werkzeuge\\zeige_invention.bat doppelklicken.
Danach liegt `berichte\\invention_bericht.txt` da.
Es wird NUR GELESEN: weder Datenbank noch Einstellungen werden veraendert.
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from eve_trader import config, esi, store   # noqa: E402

FASSUNG = 1
WURZEL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BERICHT = os.path.join(WURZEL, "berichte", "invention_bericht.txt")
TAGE_OHNE_PLAN = 30          # Stichtag, wenn kein Plan eingefroren ist


def _z(n):
    try:
        return f"{int(n):,}".replace(",", "'")
    except (TypeError, ValueError):
        return "?"


def _zeit(ts):
    try:
        return time.strftime("%Y-%m-%d %H:%M", time.localtime(float(ts)))
    except (TypeError, ValueError, OSError):
        return "?"


def _iso(s):
    """ESI-Zeitstempel -> Epochensekunden (wie mw_helpers._iso_job_ts)."""
    if not s:
        return None
    try:
        import datetime as _dt
        return _dt.datetime.fromisoformat(
            str(s).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        return None


def invention_auswerten(jobs, seit_ts):
    """Rein: Invention-Jobs (Aktivitaet 8) ab `seit_ts` je T2-Blaupause
    zusammenzaehlen. `jobs` = Zeilen wie `esi.fetch_active_jobs(...,
    include_delivered=True)` plus `_char`. Je job_id einmal.
    -> {bp: {"jobs", "versuche", "laufend", "geliefert", "erfolge",
             "erfolge_bekannt", "erster", "letzter",
             "chars": {name: {"versuche", "geliefert", "erfolge"}}}}"""
    aus, gesehen = {}, set()
    for j in (jobs or []):
        try:
            if int(j.get("activity_id") or 0) != 8:
                continue
            bp = int(j.get("product_type_id") or 0)
            n = int(j.get("runs") or 0)
        except (TypeError, ValueError):
            continue
        if bp <= 0 or n <= 0:
            continue
        jid = j.get("job_id")
        if jid is not None:
            if jid in gesehen:
                continue
            gesehen.add(jid)
        ts = _iso(j.get("start_date"))
        if ts is None or (seit_ts is not None and ts < float(seit_ts)):
            continue
        e = aus.setdefault(bp, {"jobs": 0, "versuche": 0, "laufend": 0,
                                "geliefert": 0, "erfolge": 0,
                                "erfolge_bekannt": 0, "erster": ts,
                                "letzter": ts, "chars": {}})
        c = e["chars"].setdefault(str(j.get("_char") or "?"),
                                  {"versuche": 0, "geliefert": 0, "erfolge": 0})
        e["jobs"] += 1
        e["versuche"] += n
        c["versuche"] += n
        e["erster"], e["letzter"] = min(e["erster"], ts), max(e["letzter"], ts)
        if j.get("status") == "delivered":
            e["geliefert"] += n
            c["geliefert"] += n
            if j.get("successful_runs") is not None:
                try:
                    ok = int(j.get("successful_runs") or 0)
                except (TypeError, ValueError):
                    ok = 0
                e["erfolge"] += ok
                e["erfolge_bekannt"] += n
                c["erfolge"] += ok
        else:
            e["laufend"] += n
    return aus


def _schreib(zeilen):
    os.makedirs(os.path.dirname(BERICHT), exist_ok=True)
    with open(BERICHT, "w", encoding="utf-8") as fh:
        fh.write("\n".join(zeilen) + "\n")
    print("\n".join(zeilen))
    print("")
    print(f"Geschrieben: {BERICHT}")


def main():
    aus = []
    p = aus.append
    p("=" * 78)
    p(f"INVENTION-JOBS AUS ESI (Fassung {FASSUNG})")
    p(f"Erstellt: {time.strftime('%Y-%m-%d %H:%M:%S')} (Ortszeit)")
    p("=" * 78)
    p("")
    try:
        chars = store.list_characters()
    except Exception as e:
        chars = []
        p(f"DATENBANK NICHT LESBAR: {type(e).__name__}: {e}")
        p("")
    settings = config.load_settings() or {}
    client_id = settings.get("client_id") or config.EMBEDDED_CLIENT_ID
    plaene = settings.get("bau_saved_plans") or []

    # STICHTAG: das frueheste Einfrieren eines gespeicherten Plans, der
    # Invention-Material fuehrt - sonst die letzten 30 Tage.
    stich = None
    for pl in plaene:
        fr = pl.get("frozen") or {}
        sn = fr.get("plan_snapshot") or {}
        if fr.get("ts") and (sn.get("inv_buy") or sn.get("inv_stock_used")):
            stich = float(fr["ts"]) if stich is None else min(stich,
                                                              float(fr["ts"]))
    if stich is None:
        stich = time.time() - TAGE_OHNE_PLAN * 86400
    p(f"Stichtag: {_zeit(stich)} (fruehestes Einfrieren eines Plans mit "
      f"Invention, sonst {TAGE_OHNE_PLAN} Tage)")
    p(f"Verlinkte Charaktere: {len(chars)}")
    p("")

    jobs, fehler = [], {}
    for c in chars:
        cid = c["character_id"]
        try:
            jobs += [dict(j, _char=c.get("character_name") or "?")
                     for j in esi.fetch_active_jobs(client_id, cid,
                                                    include_delivered=True)]
        except Exception as e:
            fehler[c.get("character_name") or cid] = f"{type(e).__name__}: {e}"
    # CORP-JOBS ZAEHLEN WIE CHARAKTER-JOBS (REGEL CORP = CHARAKTER, emm483).
    if settings.get("use_corp"):
        from eve_trader import corp
        _cv, _rv, _nm = {}, {}, {}
        for c in chars:
            cid = int(c["character_id"])
            _nm[cid] = c.get("character_name") or "?"
            try:
                _cv[cid] = esi.fetch_character_corporation(cid)
                _rv[cid] = esi.fetch_character_roles(client_id, cid)
            except Exception as e:
                _rv[cid] = None
                fehler[f"Corp-Rollen {_nm[cid]}"] = f"{type(e).__name__}: {e}"
        _pjobs, _ = corp.abrufplan(chars, _cv, _rv, corp.ROLLE_JOBS)
        for _cjid, _cvia in sorted(_pjobs.items()):
            try:
                for j in esi.fetch_corporation_jobs(
                        client_id, _cvia, _cjid, include_delivered=True) or []:
                    _wer = _nm.get(int(j.get("installer_id") or 0))
                    jobs.append(dict(j, _char=(_wer or f"Corp #{_cjid}")
                                     + " (Corp)"))
            except Exception as e:
                fehler[f"Corp-Jobs #{_cjid}"] = f"{type(e).__name__}: {e}"
    for _wer, _txt in sorted(fehler.items(), key=lambda kv: str(kv[0])):
        p(f"ABRUF FEHLGESCHLAGEN: {_wer}: {_txt}")
    if fehler:
        p("")

    erg = invention_auswerten(jobs, stich)
    try:
        namen = store.cached_names(sorted(erg)) or {}
    except Exception:
        namen = {}
    # WELCHER PLAN BAUT DAS PRODUKT DIESER BLAUPAUSE?
    plan_von = {}
    try:
        from eve_trader import industry
        p2b = industry.recipes_cached().product_to_bp
        for pl in plaene:
            sn = (pl.get("frozen") or {}).get("plan_snapshot") or {}
            for tid, runs in (sn.get("build_runs") or {}).items():
                try:
                    bp = p2b.get(int(tid))
                    if bp and int(runs or 0) > 0 and int(bp[0]) in erg:
                        plan_von.setdefault(int(bp[0]), []).append(
                            f"{pl.get('label') or '?'} ({_z(runs)} Runs)")
                except (TypeError, ValueError):
                    continue
    except Exception as e:
        p(f"REZEPTE NICHT LESBAR (Plan-Zuordnung fehlt): "
          f"{type(e).__name__}: {e}")
        p("")

    p("-" * 78)
    p(f"INVENTION-JOBS seit dem Stichtag: "
      f"{sum(e['jobs'] for e in erg.values())} Jobs, "
      f"{_z(sum(e['versuche'] for e in erg.values()))} Versuche, "
      f"{len(erg)} Blaupausen")
    p("-" * 78)
    for bp, e in sorted(erg.items(),
                        key=lambda kv: str(namen.get(kv[0]) or kv[0])):
        p("")
        p(f"{namen.get(bp) or '#' + str(bp)}  (Blaupause {bp})")
        p(f"  Jobs {e['jobs']} | Versuche {_z(e['versuche'])} | davon "
          f"abgeliefert {_z(e['geliefert'])}, laufend/fertig "
          f"{_z(e['laufend'])} | erster {_zeit(e['erster'])}, letzter "
          f"{_zeit(e['letzter'])}")
        if e["erfolge_bekannt"]:
            p(f"  Erfolge {_z(e['erfolge'])} von {_z(e['erfolge_bekannt'])} "
              f"abgelieferten Versuchen = "
              f"{100.0 * e['erfolge'] / e['erfolge_bekannt']:.1f} %")
        else:
            p("  Erfolge: ESI nennt keine (noch nichts abgeliefert)")
        for _pl in plan_von.get(bp, []):
            p(f"  gebaut von: {_pl}")
        for _c, _d in sorted(e["chars"].items()):
            _q = (f"{100.0 * _d['erfolge'] / _d['geliefert']:.0f} %"
                  if _d["geliefert"] else "-")
            p(f"    {_c:<24} Versuche {_z(_d['versuche']):>6} | abgeliefert "
              f"{_z(_d['geliefert']):>6} | Erfolge {_z(_d['erfolge']):>6} "
              f"({_q})")
    p("")
    p("-" * 78)
    p("INVENTION-MATERIAL DER GESPEICHERTEN PLAENE (Schnappschuss)")
    p("-" * 78)
    for pl in plaene:
        fr = pl.get("frozen") or {}
        sn = fr.get("plan_snapshot") or {}
        ges = {}
        for feld in ("inv_buy", "inv_stock_used"):
            for k, v in (sn.get(feld) or {}).items():
                try:
                    ges[int(k)] = ges.get(int(k), 0) + int(v or 0)
                except (TypeError, ValueError):
                    continue
        if not ges:
            continue
        try:
            _n2 = store.cached_names(sorted(ges)) or {}
        except Exception:
            _n2 = {}
        p("")
        p(f"{pl.get('label') or '?'} | eingefroren {_zeit(fr.get('ts'))}"
          + (" | abgeschlossen" if pl.get("done_manual") else ""))
        for k, v in sorted(ges.items(),
                           key=lambda kv: str(_n2.get(kv[0]) or kv[0])):
            p(f"    {str(_n2.get(k) or '#' + str(k)):<44} {_z(v):>8}")
    _schreib(aus)


if __name__ == "__main__":
    main()
