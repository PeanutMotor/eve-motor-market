"""Run a blocking function on a background thread and emit the result."""
import threading

from PySide6.QtCore import QThread, Signal

from . import ladezeit

# KEIN LAUFENDER FADEN DARF VERWAISEN (emm1080, 27.11.2026). Qt bricht den
# ganzen Prozess HART ab ("QThread: Destroyed while thread is still
# running"), wenn ein QThread-Objekt abgeraeumt wird, waehrend sein Faden
# noch laeuft. Genau das geschieht, wenn der letzte Python-Verweis
# verschwindet - z.B. `self._ms_est_worker = w; w.start()` und beim
# naechsten Start wird der Verweis ueberschrieben. GEFUNDEN an der b-Suite
# (rund jeder zehnte Lauf endete mit "Fatal Python error: Aborted", einmal
# mitten in `Worker.__init__`, einmal in einem Thread-Pool - je nachdem, wo
# die Speicherbereinigung gerade zuschlug) und NACHGESTELLT: zwei Zeilen
# genuegen, der Prozess stirbt jedes Mal. Deshalb haelt sich jeder Worker
# ab `start()` SELBST am Leben und traegt sich erst aus, wenn sein Faden
# wirklich zu Ende ist - egal, wie der Aufrufer ihn aufbewahrt.
_LEBEND = set()
_LEBEND_SPERRE = threading.Lock()


def laufende():
    """Wie viele Worker halten sich gerade selbst am Leben (Tests)."""
    with _LEBEND_SPERRE:
        return len(_LEBEND)


class Worker(QThread):
    done = Signal(object)
    failed = Signal(str)
    progress = Signal(int, int)
    status = Signal(str)

    def __init__(self, fn, *args, with_progress=False, with_cancel=False,
                 with_status=False, **kwargs):
        super().__init__()
        # Austragen im Faden des EIGENTUEMERS (Hauptfaden), nachdem `run`
        # zurueckgekehrt ist - s. `_LEBEND` oben.
        self.finished.connect(self._austragen)
        self._fn = fn
        self._args = args
        self._cancelled = False
        if with_progress:
            kwargs["progress"] = self.progress.emit
        if with_cancel:
            kwargs["should_cancel"] = self.is_cancelled
        if with_status:
            kwargs["status"] = self.status.emit
        self._kwargs = kwargs

    def start(self, *args, **kwargs):
        """Wie QThread.start - haelt den Worker dabei selbst am Leben."""
        with _LEBEND_SPERRE:
            _LEBEND.add(self)
        super().start(*args, **kwargs)

    def _austragen(self):
        try:
            self.wait(5000)          # `finished` kommt kurz VOR dem Faden-Ende
        except RuntimeError:
            pass                     # C++-Objekt schon weg (deleteLater)
        with _LEBEND_SPERRE:
            _LEBEND.discard(self)

    def cancel(self):
        """Ask the job to stop. Cooperative: jobs that accept `should_cancel`
        check it and bail early; results are discarded either way."""
        self._cancelled = True
        try:
            self.requestInterruption()
        except Exception:
            pass

    def is_cancelled(self):
        return self._cancelled

    def run(self):
        try:
            # LADEZEIT-MESSUNG (nur mit EMM_LADEZEIT=1, sonst ohne Wirkung):
            # jeder Hintergrund-Job mit Wandzeit und teuersten Funktionen.
            with ladezeit.messen("Job " + str(getattr(self._fn, "__qualname__", self._fn))):
                ergebnis = self._fn(*self._args, **self._kwargs)
            self.done.emit(ergebnis)
        except Exception as e:  # surfaced to the UI as a friendly message
            self.failed.emit(str(e))
