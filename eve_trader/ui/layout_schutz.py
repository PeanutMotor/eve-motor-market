"""TOTE VERWEISE IN LAYOUTS (emm1658) - Schutz gegen einen Fehler in PySide6.

WAS PASSIERT IST: "access violation" beim Anlegen eines Auftrags, selten und
scheinbar zufaellig (Testsuite 25.12.2026, b149). Nachgestellt ohne Eve MoMa
(berichte/pyside_absturz/klein6.py):

1. `aussen.addLayout(innen)` mit einem schon GEFUELLTEN `innen`: PySide legt
   fuer jedes Element von `innen` (QWidgetItem, QSpacerItem) ein
   Python-Objekt an und haengt es an `aussen`.
2. Stirbt der Inhalt spaeter (`deleteLater`), loescht Qt das Element. PySide
   erfaehrt das nicht - Elemente sind keine QObjects. Das Python-Objekt haelt
   sich weiter fuer gueltig.
3. Seit PySide6 6.10 darf eine Adresse in der inneren Liste mehrfach stehen.
   Bekommt ein neues Qt-Objekt (z. B. der Auftrag eines Hintergrund-Jobs) die
   freigewordene Adresse, findet PySide das tote Element statt des neuen
   Objekts -> Absturz.

ABHILFE: direkt nach dem Einhaengen meldet MoMa diese Element-Objekte bei
PySide ab. Das Layout, die Widgets und das Aussehen bleiben unberuehrt; fragt
jemand spaeter mit `itemAt`, legt PySide ein neues an.

Eine Stelle fuer alle Fenster: `aktivieren()` laeuft beim Import von
`mw_basis`, das jede Oberflaechen-Datei laedt. Ein leer eingehaengtes Layout
hatte das Problem nie (Gegenprobe: 40'000 Auftraege).

ZWEITER SCHUTZ (emm1852, zwei Abstuerze beim Bauplan-Oeffnen am 29.12.2026,
10:49 und 12:59): ein Layout ohne Fenster merkt sich seine Elemente als
"Verweise". Haengt man es ein, gehoeren sie dem Fenster - PySide loescht die
Verweise dann aber nur beim obersten Layout, nicht bei den verschachtelten.
Beide Speicherabbilder zeigen denselben Weg: eine geloeschte Karte laeuft ihre
Layouts ab, folgt so einem Verweis und trifft ein totes Objekt. `verweise_loesen`
raeumt sie beim Einhaengen auf allen Ebenen weg, wie PySide es oben selbst tut.
Nachgestellt ist der Absturz nicht; der Weg dorthin ist weg.

DRITTER SCHUTZ (emm1896, zwei Abstuerze am 30.12.2026, 18:39 beim Schliessen
und 22:41 beim Neurechnen): dasselbe tote Element, nur anders entstanden. Schon
`lay.itemAt(i).widget()` in einem Layout, das stehen bleibt, meldet das Element
an. Stirbt spaeter das Widget, bleibt der Eintrag; ein Fortschrittsbalken bekam
seine Adresse, und beim Loeschen des Balkens stuerzte Eve MoMa ab. NACHGESTELLT
mit fuenf Zeilen (30 Labels, `itemAt`, `deleteLater`, neue Balken: Absturz nach
3 bis 11 Runden). Darum im ganzen Programm `widget_an` statt `itemAt`.
`itemAt` selbst umzubiegen geht nicht: Qt ruft es auch selbst, bei jedem
Anordnen, und landete dann jedes Mal in Python.
"""
from PySide6.QtWidgets import (QBoxLayout, QFormLayout, QGridLayout, QLayout,
                               QSpacerItem, QWidgetItem)

try:
    import shiboken6 as _sh
except Exception:                                        # pragma: no cover
    _sh = None

try:
    import ctypes as _ct
    _merken = getattr(
        _ct.PyDLL("shiboken6.abi3.dll"),
        "?keepReference@Object@Shiboken@@YAXPEAUSbkObject@@PEBDPEAU_object@@_N@Z")
    _merken.argtypes = [_ct.py_object, _ct.c_char_p, _ct.py_object, _ct.c_bool]
    _merken.restype = None
except Exception:                       # andere Plattform/Fassung: ohne Schutz
    _merken = None

_AKTIV = []


def verweise_loesen(lay):
    """Die gemerkten Verweise von `lay` und allen Layouts darin loeschen.
    Nur aufrufen, wenn `lay` schon in einem Fenster haengt."""
    if _merken is None or not isinstance(lay, QLayout):
        return
    for i in range(lay.count()):
        verweise_loesen(lay.itemAt(i).layout())
    _merken(lay, str(lay).encode("utf-8"), None, False)


def abmelden(lay):
    """Die Element-Objekte von `lay` und allen Layouts darin abmelden.

    Nur Elemente, die Qt selbst angelegt hat. Ein in Python gebautes
    QSpacerItem meldet sein Ende selbst (und `invalidate` laesst es stehen)."""
    if _sh is None or not isinstance(lay, QLayout):
        return
    for i in range(lay.count()):
        el = lay.itemAt(i)
        if isinstance(el, QLayout):
            abmelden(el)
        else:
            fertig(el)


def fertig(el):
    """Ein Element aus `itemAt` ist angesehen: bei PySide abmelden (emm1896).
    Danach `el` nicht mehr benutzen."""
    if _sh is not None and isinstance(el, (QWidgetItem, QSpacerItem)) \
            and not _sh.createdByPython(el):
        _sh.invalidate(el)


def widget_an(lay, i):
    """Das Widget an Stelle `i` oder None - ohne Rest bei PySide (emm1896).
    Ersetzt `lay.itemAt(i).widget()`."""
    el = lay.itemAt(i)
    if el is None:
        return None
    if isinstance(el, QLayout):
        abmelden(el)        # der Blick auf ein inneres Layout meldet dessen
        return None         # Elemente gleich mit an
    w = el.widget()
    fertig(el)
    return w


def layout_an(lay, i):
    """Das innere Layout an Stelle `i` oder None, wie `widget_an` (emm1896)."""
    el = lay.itemAt(i)
    if isinstance(el, QLayout):
        abmelden(el)
        return el
    fertig(el)
    return None


def inhalt(lay):
    """[(Widget oder None, Layout oder None), ...] der Reihe nach - und danach
    ist nichts mehr angemeldet (emm1694). `itemAt` in einem Layout, das stehen
    bleibt, legt sonst genau die Verweise an, vor denen diese Datei schuetzt:
    der Umbau des Bauplan-Fensters fragte so ab, und die Testsuite stuerzte in
    einem von drei Laeufen ab."""
    was = [(el.widget(), el.layout())
           for el in (lay.itemAt(i) for i in range(lay.count()))]
    abmelden(lay)
    return was


def _mit_abmelden(alt):
    def neu(self, *a, **k):
        erg = alt(self, *a, **k)
        for x in list(a) + list(k.values()):
            if isinstance(x, QLayout):
                try:
                    if self.parentWidget() is not None:
                        verweise_loesen(x)
                    abmelden(x)
                except Exception:                        # pragma: no cover
                    pass            # der Schutz darf nie ein Fenster kosten
        return erg
    neu.__name__ = getattr(alt, "__name__", "addLayout")
    neu.__doc__ = getattr(alt, "__doc__", None)
    return neu


def aktivieren():
    """Einmal je Programmlauf; ein zweiter Aufruf aendert nichts."""
    if _AKTIV:
        return
    for klasse, namen in ((QBoxLayout, ("addLayout", "insertLayout")),
                          (QGridLayout, ("addLayout",)),
                          (QFormLayout, ("addRow", "insertRow", "setLayout"))):
        for n in namen:
            setattr(klasse, n, _mit_abmelden(getattr(klasse, n)))
            _AKTIV.append((klasse.__name__, n))
