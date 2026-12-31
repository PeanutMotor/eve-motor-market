"""b-Suite in mehreren Prozessen GLEICHZEITIG (emm1787).

NUTZER 28.12.2026: "schade das die bearbeitungen aktuell wieder so lange
dauern ... ohne an qualitaet zu verlieren".

GEMESSEN: die b-Suite laeuft auf EINEM Kern, rund ein Zehntel ihrer Bloecke
verbraucht fast die ganze Zeit. Die Bloecke einzeln zu verteilen geht NICHT:
fast jeder laesst etwas am gemeinsamen Fenster zurueck, auf das ein spaeterer
baut (45 falsche rote Pruefungen im ersten Versuch). Deshalb:

* Die Suite wird in ZUSAMMENHAENGENDE Stuecke geschnitten, eins je Prozess.
* Davor spielt jeder Prozess den Anfang der Suite ab, aber ohne die schweren
  Bloecke - nur als VORBEREITUNG, ihr Ergebnis zaehlt nicht.
* In seinem Stueck laeuft ALLES, in der alten Reihenfolge, und nur das
  zaehlt. Danach laufen dort auch die Pruefungen "ueber den ganzen Lauf"
  (`WAECHTER`), damit keinem Stueck ein Absturz durchrutscht.
* Jeder Prozess arbeitet in einer eigenen Kopie des Projekts (eigene
  .smoke_home, eigene fehler.log).

ROT ist das Ergebnis, sobald EIN Teil rot ist, nicht bis zum Ende kommt oder
ein Block fehlt. Die Pruefzahl muss die des einzelnen Laufs sein.

DER EINZELNE LAUF BLEIBT DAS MASS: `pruefe.py` (vor jedem Release) faehrt
`test_bauplan_aufbau.py` weiter am Stueck. Ist hier etwas rot, das dort gruen
ist, fehlt der Vorbereitung ein Block: seinen Schluessel in `b_zeiten.json`
unter "mit" eintragen.

Aufruf:  python tests/b_parallel.py            alle Teile
         python tests/b_parallel.py --schnitt 6   Stuecke neu berechnen
"""
import ast
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import types

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SUITE = os.path.join("tests", "test_bauplan_aufbau.py")
_ZEITEN = os.path.join(_ROOT, "tests", "b_zeiten.json")
SCHWER_S = 0.4              # ab dieser Dauer faellt ein Block in der
#                             Vorbereitung weg
ENDE = "(b) Bauplan-Aufbau: "
#: Pruefungen, die ueber den GANZEN Lauf schauen - jedes Stueck faehrt sie.
WAECHTER = ("b162 keine unbehandelte", "b59b kein modales", "b59b Warnboxen",
            "_FLOG_START)", "_warn_fremd = ")


def frei(n):
    """(von aussen gelesene Namen, geschriebene Namen) einer Modul-Anweisung"""
    load=[];store=[]
    def args(a): return {x.arg for x in a.posonlyargs+a.args+a.kwonlyargs}|({a.vararg.arg} if a.vararg else set())|({a.kwarg.arg} if a.kwarg else set())
    def lok(fn):
        s=args(fn.args); g=set()
        body=fn.body if isinstance(fn.body,list) else [fn.body]
        def w(x):
            if isinstance(x,ast.Global): g.update(x.names)
            if isinstance(x,ast.Name) and isinstance(x.ctx,(ast.Store,ast.Del)): s.add(x.id)
            if isinstance(x,(ast.Import,ast.ImportFrom)): s.update((a.asname or a.name).split('.')[0] for a in x.names)
            if isinstance(x,ast.ExceptHandler) and x.name: s.add(x.name)
            if isinstance(x,(ast.FunctionDef,ast.ClassDef)): s.add(x.name); return
            if isinstance(x,ast.Lambda): return
            if isinstance(x,(ast.ListComp,ast.SetComp,ast.DictComp,ast.GeneratorExp)): return
            for y in ast.iter_child_nodes(x): w(y)
        for b in body: w(b)
        return s-g
    def v(x,zu):
        if isinstance(x,ast.Name):
            if x.id in zu: return
            (load if isinstance(x.ctx,ast.Load) else store).append((x.lineno,x.col_offset,x.id)); return
        if isinstance(x,(ast.FunctionDef,ast.Lambda)):
            for d in x.args.defaults+[k for k in x.args.kw_defaults if k]: v(d,zu)
            if isinstance(x,ast.FunctionDef):
                for d in x.decorator_list: v(d,zu)
                if x.name not in zu: store.append((x.lineno,x.col_offset,x.name))
            z2=zu|lok(x)
            for b in (x.body if isinstance(x.body,list) else [x.body]): v(b,z2)
            return
        if isinstance(x,ast.ClassDef):
            if x.name not in zu: store.append((x.lineno,x.col_offset,x.name))
            for d in x.bases+x.decorator_list: v(d,zu)
            z2=set(zu)
            for b in x.body:
                v(b,z2)
                for y in ast.walk(b):
                    if isinstance(y,ast.Name) and isinstance(y.ctx,ast.Store): z2.add(y.id)
                    if isinstance(y,ast.FunctionDef): z2.add(y.name)
            return
        if isinstance(x,(ast.ListComp,ast.SetComp,ast.DictComp,ast.GeneratorExp)):
            z2=set(zu)
            for g in x.generators: z2|={y.id for y in ast.walk(g.target) if isinstance(y,ast.Name)}
            for y in ast.iter_child_nodes(x): v(y,z2)
            return
        if isinstance(x,(ast.Import,ast.ImportFrom)):
            for a in x.names:
                nm=(a.asname or a.name).split('.')[0]
                if nm not in zu: store.append((x.lineno,x.col_offset,nm))
            return
        if isinstance(x,ast.ExceptHandler) and x.name and x.name not in zu: store.append((x.lineno,x.col_offset,x.name))
        if isinstance(x,ast.Assign):
            v(x.value,zu)
            for y in x.targets: v(y,zu)
            # Zuweisung: rechte Seite zaehlt zuerst
            for k in range(len(store)):
                if store[k][0]>=x.lineno and store[k][0]<=x.end_lineno: store[k]=(x.end_lineno,x.end_col_offset,store[k][2])
            return
        for y in ast.iter_child_nodes(x): v(y,zu)
    v(n,frozenset())
    first={}
    for l,c,i in store: first[i]=min(first.get(i,(10**9,0)),(l,c))
    return {i for l,c,i in load if i not in first or (l,c)<first[i]}, set(first)


def baum(pfad):
    return ast.parse(open(pfad, encoding="utf-8").read())


def schluessel(koerper):
    """Name je Block, der einen Umbau davor ueberlebt (sein eigener Anfang)."""
    aus, zahl = [], {}
    for n in koerper:
        k = hashlib.sha1(ast.dump(n)[:400].encode("utf-8")).hexdigest()[:12]
        zahl[k] = zahl.get(k, 0) + 1
        aus.append(f"{k}-{zahl[k]}")
    return aus


def grenzen(koerper):
    """(erster Block nach `check`, Block mit der Ergebniszeile)."""
    ab = next(i for i, n in enumerate(koerper)
              if isinstance(n, ast.FunctionDef) and n.name == "eq") + 1
    bis = next(i for i, n in enumerate(koerper) if i > ab
               and isinstance(n, ast.Expr) and ENDE in ast.unparse(n))
    return ab, bis


def weglassbar(koerper, daten):
    """Schwere Bloecke, aus denen kein spaeterer einen Namen braucht."""
    keys = schluessel(koerper)
    mit = set(daten.get("mit") or ())
    zuletzt, gebraucht = {}, set()
    for i, n in enumerate(koerper):
        liest, schreibt = frei(n)
        for x in liest:
            if x in zuletzt:
                gebraucht.add(zuletzt[x])
        for x in schreibt:
            zuletzt[x] = i
    return {i for i, k in enumerate(keys)
            if daten["zeiten"].get(k, 0) >= SCHWER_S and k not in mit
            and i not in gebraucht
            and isinstance(koerper[i], (ast.Try, ast.With, ast.For, ast.If))}


def aufraeumen(n):
    """Was ein weggelassener Block am Ende WIEDERHERSTELLT (`finally`).

    Oft wird eine Funktion VOR dem Block ersetzt (`config.save_settings =
    lambda ...`) und erst in seinem `finally` zurueckgegeben. Ohne das bliebe
    der Ersatz fuer den Rest der Vorbereitung stehen. Jede Zeile fuer sich:
    fehlt ihr ein Name, war auch nichts ersetzt."""
    aus = []
    if isinstance(n, ast.Try):
        for m in n.body:
            aus += aufraeumen(m)
        for m in n.finalbody:
            huelle = ast.parse("try:\n    pass\nexcept Exception:\n    pass"
                               ).body[0]
            huelle.body = [m]
            for x in ast.walk(huelle):
                if hasattr(x, "lineno") or isinstance(x, (ast.stmt, ast.expr,
                                                          ast.excepthandler)):
                    x.lineno = x.end_lineno = m.lineno
                    x.col_offset = x.end_col_offset = 0
            aus.append(huelle)
    return aus


def schneide(koerper, daten, teile):
    """Startbloecke, bei denen der laengste Teil am kuerzesten ist."""
    keys = schluessel(koerper)
    zeit = [daten["zeiten"].get(k, 0) for k in keys]
    weg = weglassbar(koerper, daten)
    ab, bis = grenzen(koerper)

    def versuch(grenze):
        starts, vor, last = [ab], sum(zeit[:ab]), 0.0
        for i in range(ab, bis):
            if last and vor + last + zeit[i] > grenze:
                vor = sum(z for j, z in enumerate(zeit[:i]) if j not in weg)
                starts.append(i)
                last = 0.0
            last += zeit[i]
        return starts
    grenze = 1.0
    while len(versuch(grenze)) > teile:
        grenze += 1.0
    return [keys[i] for i in versuch(grenze)], grenze


def teil_fahren(nr, aus_datei):
    """KINDPROZESS: Vorbereitung, dann das eigene Stueck."""
    daten = json.load(open(_ZEITEN))
    t = baum(_SUITE)
    ab, bis = grenzen(t.body)
    von, nach = stuecke(t.body, daten)[nr]
    weg = weglassbar(t.body, daten)
    marken, uhr = [], [time.perf_counter(), 0, 0]

    def marke(i, ok, fail):
        jetzt = time.perf_counter()
        if i >= 0:
            marken.append((i, round(jetzt - uhr[0], 3), ok - uhr[1],
                           list(fail[uhr[2]:])))
        uhr[:] = [jetzt, ok, len(fail)]

    def fertig():
        with open(aus_datei, "w", encoding="utf-8") as fh:
            json.dump(marken, fh)

    def ruf(text, zeile):
        neu = ast.parse(text).body
        for x in neu:
            for y in ast.walk(x):
                if hasattr(y, "lineno"):
                    y.lineno = y.end_lineno = zeile
        return neu

    neu = list(t.body[:ab])
    for i in range(ab, bis):
        n = t.body[i]
        if i == von:
            # ab hier zaehlt es: was die Vorbereitung hinterliess, vergessen
            neu += ruf("_unbehandelt162.clear(); _MODAL_UNBESTELLT.clear()\n"
                       "_WARNBOXEN.clear(); _EINRICHTUNG_UNBESTELLT.clear()\n"
                       "_FLOG_START = (os.path.getsize(_FLOG)"
                       " if os.path.exists(_FLOG) else 0)\n"
                       "__b_marke(-1, _ok, _fail)", n.lineno)
        if von <= i < nach:
            neu.append(n)
            neu += ruf(f"__b_marke({i}, _ok, _fail)", n.end_lineno)
        elif i < von:
            neu += aufraeumen(n) if i in weg else [n]
        elif i >= nach and any(w in ast.unparse(n) for w in WAECHTER):
            neu.append(n)
            neu += ruf(f"__b_marke({i}, _ok, _fail)", n.end_lineno)
    neu += ruf("__b_fertig()", t.body[bis].lineno) + t.body[bis:]
    t.body = neu
    pfad = os.path.abspath(_SUITE)
    sys.argv = [pfad]
    sys.path.insert(0, os.path.dirname(pfad))
    # eigenes __main__: die Suite darf Namen dieses Werkzeugs nicht treffen
    modul = types.ModuleType("__main__")
    sys.modules["__main__"] = modul
    modul.__dict__.update({"__file__": pfad, "__b_marke": marke,
                           "__b_fertig": fertig})
    exec(compile(t, pfad, "exec"), modul.__dict__)


def stuecke(koerper, daten):
    """[(erster Block, erster Block danach)] - lueckenlos ab `check`."""
    keys = {k: i for i, k in enumerate(schluessel(koerper))}
    ab, bis = grenzen(koerper)
    # ein verschwundener Schnitt faellt weg: das Stueck davor wird laenger
    starts = sorted({ab} | {keys[k] for k in daten["schnitte"]
                            if ab < keys.get(k, -1) < bis})
    return list(zip(starts, starts[1:] + [bis]))


def kopie(ziel):
    """Projekt ohne Ballast (Bauordner, Archive, Protokolle) nach `ziel`."""
    os.makedirs(ziel)
    for n in os.listdir(_ROOT):
        q = os.path.join(_ROOT, n)
        if os.path.isfile(q):
            if not n.endswith((".zip", ".log", ".bmp", ".exe")):
                shutil.copy2(q, ziel)
        elif n in ("eve_trader", "tests", "werkzeuge", "release", "docs",
                   ".smoke_home"):
            shutil.copytree(q, os.path.join(ziel, n),
                            ignore=shutil.ignore_patterns(
                                "__pycache__", "*.log", "*.zip", "*.exe",
                                "rotprobe_stand.json"))


def main():
    anfang = time.time()
    t = baum(os.path.join(_ROOT, _SUITE))
    daten = json.load(open(_ZEITEN))
    teile = stuecke(t.body, daten)
    tmp = tempfile.mkdtemp(prefix="emm_b_")
    laeufe, fehler, gut, dauer = [], [], 0, {}
    try:
        umg = dict(os.environ, QT_QPA_PLATFORM="offscreen",
                   PYTHONIOENCODING="utf-8")
        for nr in range(len(teile)):
            ordner = os.path.join(tmp, f"teil{nr}")
            kopie(ordner)
            aus = os.path.join(tmp, f"aus{nr}.json")
            log = open(os.path.join(tmp, f"log{nr}.txt"), "w+",
                       encoding="utf-8", errors="replace")
            laeufe.append((nr, aus, log, time.time(), subprocess.Popen(
                [sys.executable, os.path.join(ordner, "tests",
                                              "b_parallel.py"),
                 "--teil", str(nr), aus],
                cwd=ordner, env=umg, stdout=log, stderr=log)))
        for nr, aus, log, _start, p in laeufe:
            code = p.wait()
            von, nach = teile[nr]
            log.seek(0)
            text = log.read()
            log.close()
            erg = {}
            if os.path.exists(aus):
                erg = {i: (s, ok, rot) for i, s, ok, rot in
                       json.load(open(aus, encoding="utf-8"))}
            if ENDE not in text or any(i not in erg
                                       for i in range(von, nach)):
                fehler.append(f"Teil {nr + 1} kam nicht bis zum Ende "
                              f"(Code {code}): {text[-900:]}")
            for i, (s, ok, rot) in erg.items():
                if von <= i < nach:
                    gut += ok
                    dauer[i] = s
                fehler += [f"[Teil {nr + 1}] {r}" for r in rot]
            print(f"  Teil {nr + 1}: ab Zeile {t.body[von].lineno}, "
                  f"{sum(v[0] for v in erg.values()):.0f} s eigenes Stueck",
                  flush=True)
    finally:
        for *_x, p in laeufe:
            if p.poll() is None:
                p.kill()
                p.wait()
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"(b) Bauplan-Aufbau: {gut}/{gut + len(fehler)} gruen")
    for f in fehler:
        print("  FEHLER: " + f)
    print(f"(b) {len(teile)} Teile gleichzeitig, {time.time() - anfang:.0f} s")
    return 1 if fehler else 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["--teil"]:
        os.chdir(_ROOT)
        teil_fahren(int(sys.argv[2]), sys.argv[3])
    elif sys.argv[1:2] == ["--schnitt"]:
        d = json.load(open(_ZEITEN))
        d["schnitte"], g = schneide(baum(os.path.join(_ROOT, _SUITE)).body, d,
                                    int(sys.argv[2]))
        with open(_ZEITEN, "w", encoding="utf-8") as fh:
            json.dump(d, fh, indent=0)
        print(f"{len(d['schnitte'])} Stuecke, laengster Teil rund {g:.0f} s")
    else:
        sys.exit(main())
