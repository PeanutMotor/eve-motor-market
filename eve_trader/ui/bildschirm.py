"""ABSTUERZE RUND UM DEN BILDSCHIRM (emm1734, emm1737).

DIE WAHRE URSACHE (emm1737, `sichern`): NUTZER 27.12.2026, 16:14 "MoMa ist
gerade wieder abgestuerzt" - mit der Wache unten schon an Bord. Im
Speicherabbild kannte Qt alle VIER Bildschirme, aber der erste war bereits
geloescht. PySide haengt das Ergebnis von `fenster.screen()` als Kind an die
Python-Huelle des Fensters. Haelt sich das Fenster selbst fest (unser Rahmen
`rahmen.Fensterrahmen`, jedes Lambda), raeumt es erst Pythons Muellabfuhr weg
- und je nach Reihenfolge loescht PySide dabei Qts Bildschirm mit. Danach
reisst das naechste neue Fenster (jeder Tooltip ist eins) das Programm mit:
"Cannot create window: no screens available". NACHGESTELLT, siehe b1737.
Deshalb wird `screen()` fuer das ganze Programm ersetzt, auch fuer fremde
Bibliotheken (pyqtgraph).

DER ZWEITE FALL (emm1734, `Wache`):
NUTZER 27.12.2026: "in der verkaufsliste, nachdem ich die verkaufsliste
geloescht habe und dann den button fill from portfolio geklickt habe ist moma
abgestuerzt". Im Speicherabbild von Windows steht der Grund: Qt brach beim
Aufgehen eines Tooltips selbst ab - "Cannot create window: no screens
available". Mit der Verkaufsliste hatte es nichts zu tun.

NACHGESTELLT: meldet Windows einen Augenblick lang keinen einzigen Bildschirm
(Bildschirm wacht auf, Vollbild-Spiel schaltet um), wirft Qt alle weg. Die
offenen Fenster bleiben stehen, aber das naechste NEUE Fenster - und jeder
Tooltip ist eins - reisst das Programm mit. Fragt man Qt danach noch einmal
nach den Bildschirmen, sind sie sofort wieder da.

Deshalb: solange keiner da ist, gehen Tooltips, Klicks und Tasten ins Leere,
und alle 200 ms wird neu gefragt."""
import sys

from PySide6.QtCore import QEvent, QObject, Qt, QTimer
from PySide6.QtGui import QGuiApplication, QWindow
from PySide6.QtWidgets import QWidget

ALLE_MS = 200
GESPERRT = frozenset((
    QEvent.ToolTip, QEvent.WhatsThis, QEvent.ContextMenu,
    QEvent.MouseButtonPress, QEvent.MouseButtonRelease,
    QEvent.MouseButtonDblClick, QEvent.KeyPress, QEvent.Shortcut,
    QEvent.ShortcutOverride))


def schirm_von(w):
    """Der Bildschirm, auf dem `w` steht - ueber seine Lage statt ueber
    `w.screen()`. Noch nie gezeigt und nie hingestellt: der des Fensters
    darueber, sonst der Hauptbildschirm."""
    while w is not None:
        f = w.window()
        if f.isVisible() or f.testAttribute(Qt.WA_Moved):
            s = QGuiApplication.screenAt(f.frameGeometry().center())
            if s is not None:
                return s
        w = f.parentWidget()
    return QGuiApplication.primaryScreen()


def sichern():
    """`screen()` im ganzen Programm durch die ungefaehrliche Suche ersetzen."""
    QWidget.screen = schirm_von
    QWindow.screen = lambda f: (
        QGuiApplication.screenAt(f.frameGeometry().center())
        or QGuiApplication.primaryScreen())


def neu_fragen():
    """Qt noch einmal nach den Bildschirmen sehen lassen: dieselbe Nachricht,
    die Windows bei einem Wechsel schickt, an Qts eigenes Lausch-Fenster."""
    if sys.platform != "win32":
        return 0
    import ctypes
    import ctypes.wintypes as w
    u, gefunden = ctypes.WinDLL("user32"), []
    art = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)

    def _eins(hwnd, _l):
        name = ctypes.create_unicode_buffer(128)
        u.GetClassNameW(w.HWND(hwnd), name, 128)
        if "ScreenChangeObserver" in name.value:
            gefunden.append(hwnd)
        return True
    u.EnumThreadWindows.argtypes = [w.DWORD, art, w.LPARAM]
    u.EnumThreadWindows(ctypes.WinDLL("kernel32").GetCurrentThreadId(),
                        art(_eins), 0)
    u.SendMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
    for hwnd in gefunden:
        u.SendMessageW(hwnd, 0x007E, 32, 0)          # WM_DISPLAYCHANGE
    return len(gefunden)


class Wache(QObject):
    """Haengt sich NUR in die Ereignisse, solange kein Bildschirm da ist."""

    def __init__(self, app, melden=None, schirme=None, fragen=neu_fragen):
        super().__init__(app)
        self._app, self._melden, self._fragen = app, melden, fragen
        self._schirme = schirme or app.screens
        self.gesperrt = False
        self._uhr = QTimer(self)
        self._uhr.setInterval(ALLE_MS)
        self._uhr.timeout.connect(self.blick)
        app.screenRemoved.connect(lambda _s: self.weg())

    def weg(self):
        """Ein Bildschirm ist gegangen - war es der letzte?"""
        if self.gesperrt or self._schirme():
            return
        self.gesperrt = True
        self._app.installEventFilter(self)
        self._sagen("no screen reported by Windows - input paused")
        self._uhr.start()
        QTimer.singleShot(0, self, self.blick)

    def blick(self):
        if not self.gesperrt:
            return
        if not self._schirme():
            try:
                self._fragen()
            except Exception:
                pass                # naechster Versuch in 200 ms
        if self._schirme():
            self._uhr.stop()
            self.gesperrt = False
            self._app.removeEventFilter(self)
            self._sagen("screens are back")

    def eventFilter(self, obj, ev):
        return self.gesperrt and ev.type() in GESPERRT

    def _sagen(self, text):
        if self._melden is not None:
            try:
                self._melden(text)
            except Exception:
                pass
