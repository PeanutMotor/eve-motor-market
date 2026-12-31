"""Speicherbereinigung NUR im Hauptfaden (emm1084, 27.11.2026).

WARUM. Pythons Speicherbereinigung fuer Kreisverweise laeuft von selbst an,
sobald genug neue Objekte entstanden sind - und zwar in DEM Faden, der
gerade ein Objekt anlegt. In Eve MoMa sind das oft Hintergrund-Faeden
(ESI-Abrufe, Thread-Pools) oder der Hauptfaden mitten in einem
Qt-Konstruktor. Raeumt sie dabei Qt-Objekte ab (ein geschlossenes
Bauplan-Fenster ist ein einziger grosser Kreis aus Widgets, Zeitgebern und
Lambdas), geschieht das am falschen Ort zur falschen Zeit - Qt bricht den
Prozess ab oder greift auf freigegebenen Speicher zu.

GEMESSEN an der b-Suite (60 Laeufe je Zeile, gleiche Last, 20 gleichzeitig):
    automatische Bereinigung AN   2 Abstuerze ("Fatal Python error: Aborted",
                                  einmal mit "Garbage-collecting" im Auszug,
                                  einmal im Thread-Pool der Live-Preise)
    automatische Bereinigung AUS  0 Abstuerze
Dazu vorher 2 von 72 Laeufen mit "access violation" beim Anlegen eines
Hintergrund-Fadens. Die HAUPTURSACHE der Abstuerze (ein laufender Faden
verwaiste) sitzt in `workers.py`; dies hier ist der Rest.

WAS. Die automatische Bereinigung wird abgeschaltet; ein Zeitgeber im
Hauptfaden raeumt stattdessen auf - an einer Stelle, an der gerade nichts
anderes laeuft (oberste Ebene der Ereignisschleife):
    alle 2 s    die jungen Objekte        (gemessen ~1 ms)
    ab 60 s     alles                     (gemessen 70-100 ms bei 180'000
                                           Objekten und offenem Bauplan)
Der Speicher waechst dazwischen nicht unbegrenzt: fast alles wird ohnehin
sofort ueber den Verweiszaehler frei, die Bereinigung braucht es nur fuer
Kreise.

NICHT, WAEHREND JEMAND ZUSIEHT (emm1827, Nutzer 28.12.2026: "ich fand den
start jetzt gar nicht smooth", "ja beheben"). GEMESSEN an seinem echten
Start: ist gerade das ganze Portfolio geladen worden, sind die "jungen"
Objekte hunderttausende - die kleine Runde hielt das Fenster 866 ms an.
Darum: kam sehr viel auf einmal dazu, wird es nur beiseitegelegt
(`gc.freeze`, kostet nichts), und die volle Runde wartet, bis Eve MoMa im
Hintergrund steht oder die Maus drei Minuten ruht - hoechstens zehn Minuten.
"""
import gc

from PySide6.QtCore import QCoreApplication, QTimer

JUNG_MS = 2000          # Abstand der kleinen Bereinigung
VOLL_JEDE = 30          # jede wievielte Runde alles einsammelt (30 x 2 s = 60 s)

VOLL_SPAET = 300        # ... und spaetestens so (300 x 2 s = 10 min)
VIEL_NEU = 40000        # mehr neue Objekte: beiseitelegen statt durchsehen
MAUS_RUHT = 90          # so viele Runden ohne Mausbewegung (3 min) = niemand da

_stand = {"timer": None, "voll": 0, "maus": None, "still": 0}


def _keiner_sieht_zu():
    """Steht Eve MoMa im Hintergrund, oder ruht die Maus schon laenger?"""
    try:
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QCursor, QGuiApplication
        ort = QCursor.pos()
        _stand["still"] = _stand["still"] + 1 if ort == _stand["maus"] else 0
        _stand["maus"] = ort
        return (QGuiApplication.applicationState() != Qt.ApplicationActive
                or _stand["still"] >= MAUS_RUHT)
    except Exception:
        return True


def sammeln():
    """Eine Runde: jung; ist die volle faellig und sieht niemand zu, alles.
    -> eingesammelt."""
    _stand["voll"] += 1
    frei = _keiner_sieht_zu()
    if _stand["voll"] >= (VOLL_JEDE if frei else VOLL_SPAET):
        _stand["voll"] = 0
        gc.unfreeze()
        return gc.collect()
    if gc.get_count()[0] > VIEL_NEU:
        gc.freeze()
        return 0
    return gc.collect(1)


def einrichten():
    """Automatische Bereinigung aus, Zeitgeber im Hauptfaden an. Mehrfach-
    Aufruf harmlos (ein Zeitgeber je Programm). Ohne laufende Qt-Anwendung
    geschieht nichts - dann bleibt Pythons Vorgabe. -> der Zeitgeber."""
    if _stand["timer"] is not None:
        return _stand["timer"]
    app = QCoreApplication.instance()
    if app is None:
        return None
    gc.disable()
    tm = QTimer(app)
    tm.setInterval(JUNG_MS)
    tm.timeout.connect(sammeln)
    tm.start()
    _stand["timer"] = tm
    return tm


def aktiv():
    """True = die Bereinigung laeuft ueber den Zeitgeber (Tests)."""
    tm = _stand["timer"]
    return bool(tm is not None and tm.isActive() and not gc.isenabled())
