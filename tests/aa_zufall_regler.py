"""Zufallsprobe der Stufen-Regler (aa1174) - laeuft neben der aa-Suite her.

Ausgelagert am 28.12.2026 (emm1786): in der Suite kostete sie 55 s, in denen
alles andere wartete. Unveraendert: Seed 1171, 80 Plaene x 6 Stellungen.
Letzte Zeile der Ausgabe: [Zahl der Stellungen, Fehlerliste] als JSON; das
Urteil faellt in `test_bestand_herkunft.py`.
"""
import json
import os
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(_ROOT)
sys.path.insert(0, _ROOT)
for _k in ("HOME", "APPDATA", "USERPROFILE"):
    os.environ[_k] = os.path.join(_ROOT, ".smoke_home")

import random as _rnd1174
from eve_trader import industry as _I1174
from eve_trader.ui import mw_helpers as _H1174
_zz1174 = _rnd1174.Random(1171)
_n1174, _f1174 = 0, []
for _runde1174 in range(80):
    _ch = [{"id": _c + 1, "name": f"C{_c + 1}",
            "mfg_slots": _zz1174.randint(1, 10),
            "react_slots": _zz1174.randint(1, 10),
            "mfg_time": _zz1174.choice([0.6, 0.66, 0.75, 0.88, 1.0]),
            "react_time": _zz1174.choice([0.8, 0.9, 1.0])}
           for _c in range(_zz1174.randint(1, 6))]
    _jb, _tid = [], 100
    for _act, _end, _fuel in ((_I1174.MANUFACTURING, False, True),
                              (_I1174.REACTION, False, False),
                              (_I1174.MANUFACTURING, False, False),
                              (_I1174.MANUFACTURING, True, False)):
        for _k in range(_zz1174.randint(0, 5)):
            _tid += 1
            _jb.append({"tid": _tid, "name": f"I{_tid}",
                        "runs": _zz1174.randint(1, 3000),
                        "base_time": float(_zz1174.choice(
                            [60, 600, 1800, 3600, 10800])),
                        "activity": _act, "is_end": _end, "is_fuel": _fuel,
                        "reaction_tier": (1 if _act == _I1174.REACTION
                                          else None)})
    if not _jb:
        continue
    _rc = {_j["tid"]: _zz1174.choice([1, 2, 4, 10, 16]) for _j in _jb
           if _zz1174.random() < 0.25}
    _bc = {_t: _zz1174.randint(1, 30) for _t in _rc}
    _fu = {_j["tid"] for _j in _jb if _j.get("is_fuel")}
    _pl = lambda _z, _jb=_jb, _ch=_ch, _fu=_fu, _bc=_bc, _rc=_rc: (
        _I1174.schedule_build(_jb, _ch, te_factor=1.0, mfg_bp=20,
                              react_bp=20, end_bp=20, stage_ziel=_z,
                              fuel_ids=_fu, per_item_cap=_bc,
                              per_item_runs_cap=_rc))
    _r0 = _pl(None)
    _soll = {_j["tid"]: _j["runs"] for _j in _jb}
    for _pct in (0, 10, 35, 60, 85, 100):
        _z = _H1174.regler_ziel_sekunden(
            {_st: _pct for _st in _H1174.REGLER_STUFEN},
            _r0["stage_min_times"], _r0["stage_max_times"])
        _r = _pl(_z) if _z else _r0
        _n1174 += 1
        _ist = {}
        for _a in _r["assignments"]:
            _ist[_a["tid"]] = _ist.get(_a["tid"], 0) + int(_a["runs"])
            if _a.get("parts") and (
                    sum(_a["parts"]) != int(_a["runs"])
                    or (_a["tid"] in _rc
                        and max(_a["parts"]) > _rc[_a["tid"]])):
                _f1174.append(("Teile", _runde1174, _pct, _a["tid"]))
        if _ist != _soll:
            _f1174.append(("Runs", _runde1174, _pct))
print(json.dumps([_n1174, _f1174]))
