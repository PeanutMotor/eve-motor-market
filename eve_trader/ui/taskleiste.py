# -*- coding: utf-8 -*-
"""DAS SYMBOL IN DER WINDOWS-TASKLEISTE (emm1578).

Nutzer 24.12.2026, Bild der Taskleiste mit dem leeren Standard-Fenstersymbol:
"bitte das Windows ICon auf EVE MoMa icon aendern in der Taskleiste wenn MoMa
offen ist". GEMESSEN am laufenden Programm (`python main.py`): das Fenster
traegt das Logo (WM_GETICON gross und klein vorhanden), die eigene
AppUserModelID (18.09.2026) ist gesetzt - die Taskleiste zeigt es trotzdem
nicht. Zu dieser ID kennt Windows keine Verknuepfung, aus der es ein Symbol
lesen koennte.

Der dafuer vorgesehene Weg: die Angaben am FENSTER selbst ablegen - Symbol-
Datei, Name und Startbefehl. Angeheftet startet die Taskleiste dann auch
wirklich Eve MoMa und nicht ein leeres Python.

Nur unter Windows und nur beim Start aus dem Quelltext: die EXE bringt ihr
Symbol mit. Eine EIGENE ID (".Source") trennt den Start aus dem Quelltext von
der installierten EXE - sonst gruppiert Windows beide und nimmt das Symbol
vom jeweils anderen. Jeder Fehler ist folgenlos (dann bleibt es wie bisher)."""
import os
import sys

APP_ID = "PeanutMotor.EVEMotorMarket.Source"
_FMTID = "{9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3}"   # System.AppUserModel.*
_PID_BEFEHL, _PID_SYMBOL, _PID_NAME, _PID_ID = 2, 3, 4, 5
_IID_SPEICHER = "{886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99}"   # IPropertyStore


def angaben(python_exe, main_py, ico, name):
    """[(Eigenschaft, Text)] fuers Fenster - die ID ZULETZT: erst mit ihr
    liest Windows die anderen. `pythonw.exe` statt `python.exe`, wenn es sie
    gibt: angeheftet soll kein Konsolenfenster aufgehen. Rein."""
    ordner, datei = os.path.split(str(python_exe))
    leise = os.path.join(ordner, "pythonw.exe")
    exe = leise if (datei.lower() == "python.exe"
                    and os.path.exists(leise)) else str(python_exe)
    return [(_PID_BEFEHL, '"%s" "%s"' % (exe, main_py)),
            (_PID_NAME, str(name)),
            (_PID_SYMBOL, "%s,0" % ico),
            (_PID_ID, APP_ID)]


def _speicher(hwnd):
    """(Zeiger auf IPropertyStore, Methode(index, *typen)) des Fensters."""
    import ctypes
    from ctypes import wintypes

    class GUID(ctypes.Structure):
        _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD),
                    ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]

    class SCHLUESSEL(ctypes.Structure):
        _fields_ = [("fmtid", GUID), ("pid", wintypes.DWORD)]

    class WERT(ctypes.Structure):          # PROPVARIANT, nur VT_LPWSTR
        _fields_ = [("vt", ctypes.c_ushort), ("r1", ctypes.c_ushort),
                    ("r2", ctypes.c_ushort), ("r3", ctypes.c_ushort),
                    ("text", ctypes.c_wchar_p), ("rest", ctypes.c_void_p)]

    def _guid(text):
        g = GUID()
        ctypes.oledll.ole32.CLSIDFromString(ctypes.c_wchar_p(text),
                                            ctypes.byref(g))
        return g
    hol = ctypes.windll.shell32.SHGetPropertyStoreForWindow
    hol.argtypes = [wintypes.HWND, ctypes.c_void_p,
                    ctypes.POINTER(ctypes.c_void_p)]
    hol.restype = ctypes.HRESULT
    zeiger = ctypes.c_void_p()
    hol(int(hwnd), ctypes.byref(_guid(_IID_SPEICHER)), ctypes.byref(zeiger))
    tafel = ctypes.cast(zeiger, ctypes.POINTER(ctypes.POINTER(
        ctypes.c_void_p))).contents

    def ruf(index, *argumente):
        typen = [ctypes.c_void_p] * (len(argumente) + 1)
        f = ctypes.WINFUNCTYPE(ctypes.HRESULT, *typen)(tafel[index])
        return f(zeiger, *argumente)

    def schluessel(pid):
        return SCHLUESSEL(_guid(_FMTID), pid)
    return ruf, schluessel, WERT


def symbol_setzen(hwnd, name, ico=None, main_py=None):
    """Die Angaben am Fenster `hwnd` ablegen. -> True, wenn Windows sie
    angenommen hat; False, wenn hier nichts zu tun ist."""
    if sys.platform != "win32" or getattr(sys, "frozen", False):
        return False
    import ctypes
    wurzel = os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))))
    ico = ico or os.path.join(wurzel, "eve_trader", "ui", "assets", "logo.ico")
    main_py = main_py or os.path.join(wurzel, "main.py")
    if not os.path.exists(ico):
        return False
    ruf, schluessel, WERT = _speicher(hwnd)
    try:
        for pid, text in angaben(sys.executable, main_py, ico, name):
            w = WERT(vt=31, text=text)                     # 31 = VT_LPWSTR
            ruf(6, ctypes.byref(schluessel(pid)), ctypes.byref(w))  # SetValue
        ruf(7)                                             # Commit
    finally:
        ruf(2)                                             # Release
    return True


def symbol_lesen(hwnd):
    """{Eigenschaft: Text}, wie sie jetzt am Fenster stehen (fuer die Suite)."""
    import ctypes
    ruf, schluessel, WERT = _speicher(hwnd)
    aus = {}
    try:
        for pid in (_PID_BEFEHL, _PID_SYMBOL, _PID_NAME, _PID_ID):
            w = WERT()
            ruf(5, ctypes.byref(schluessel(pid)), ctypes.byref(w))  # GetValue
            aus[pid] = w.text if w.vt == 31 else None
            ctypes.oledll.ole32.PropVariantClear(ctypes.byref(w))
    finally:
        ruf(2)
    return aus
