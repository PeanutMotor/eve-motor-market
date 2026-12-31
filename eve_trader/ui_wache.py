"""UI thread watchdog (emm869) - pure, testable without Qt.

User 08.11.2026: "Beim start von MoMa bleibt es fast stehen ...
(Keine Rueckmeldung) ... der ladebalken bleibt stehen bis es dann
'plopp' macht und alles da ist." The window freezing means the UI
THREAD is blocked - not the network, a worker never freezes the
window. The freeze happens on his Windows machine and is not
reproducible offscreen, so rule 5 (reproduce first) needs eyes ON
SITE: a heartbeat timer ticks on the UI thread; this watchdog thread
notices when the beat stops and writes WHO is blocking - the live
stack of the UI thread via sys._current_frames() - into fehler.log.
One report per freeze, plus the recovery with the total duration.
Always on: the cost is one 250 ms timer and a sleeping thread.
"""
import sys
import threading
import time
import traceback

SCHWELLE_S = 1.0          # ab hier gilt die Oberflaeche als blockiert
TAKT_S = 0.25             # Pruef- und Herzschlag-Takt
# emm873: EIN Stack reicht nicht. Am 08.11.2026 stand in fehler.log eine
# Blockade von 43 s - mit genau einem Stack, aufgenommen nach 1.2 s. Der
# zeigt, wo es ANFING, nicht wo die Zeit blieb. Bei einer langen Blockade
# wird deshalb nachgeschaut, und zwar mit wachsendem Abstand (5, 10,
# 20 ... s), gedeckelt auf HOECHSTENS_PROBEN - sonst fuellt eine haengende
# Oberflaeche die Logdatei.
NACHSCHAU_S = 5.0
HOECHSTENS_PROBEN = 6


class Ruckler:
    """Kleine Aussetzer der ersten zwei Minuten (emm1825). Die Wache unten
    sieht erst Stillstand ab 1 s; Bewegungen ruckeln schon ab 50 ms. Nutzer
    28.12.2026: "also ich fand den start jetzt gar nicht smooth" - gemessen
    war nur die Testkopie. EINE Zeile im Schrittprotokoll sagt seitdem, wie
    der Start bei ihm wirklich lief und wer gebremst hat."""
    AB_S, PROBE_S, DAUER_S, ZEIGE = 0.05, 0.02, 120.0, 12

    def __init__(self, log, kopf=""):
        self._log, self._kopf = log, kopf
        self._t0 = self._vor = time.monotonic()
        self._proben = {}
        self.liste = []                      # (wann, dauer, wer)
        self.fertig = False
        self._ui = threading.get_ident()
        threading.Thread(target=self._lauf, daemon=True,
                         name="hitch-meter").start()

    def schlag(self):
        """Vom schnellen Zeitgeber der Oberflaeche. False = Messung vorbei."""
        if self.fertig:
            return False
        jetzt = time.monotonic()
        d, self._vor = jetzt - self._vor, jetzt
        proben, self._proben = self._proben, {}
        if d > self.AB_S:
            wer = max(proben, key=proben.get) if proben else "?"
            self.liste.append((jetzt - d - self._t0, d, wer))
        if jetzt - self._t0 >= self.DAUER_S:
            self.fertig = True
            self._log(self.zeile())
            return False
        return True

    def zeile(self):
        ls = self.liste
        kurz = "; ".join(f"{a:.1f}s {d * 1000:.0f}ms {w}" for a, d, w in
                         sorted(ls, key=lambda z: -z[1])[:self.ZEIGE])
        return (f"start hitches: {self._kopf}{len(ls)} over 50 ms, "
                f"{sum(d for _, d, _w in ls):.1f} s in total"
                + (f" | {kurz}" if kurz else ""))

    def _lauf(self):
        while not self.fertig and time.monotonic() - self._t0 < \
                self.DAUER_S + 30:
            time.sleep(self.PROBE_S)
            if time.monotonic() - self._vor < 0.03:
                continue
            f = sys._current_frames().get(self._ui)
            while f is not None and "eve_trader" not in f.f_code.co_filename:
                f = f.f_back
            if f is not None:
                wer = f"{f.f_code.co_name}:{f.f_lineno}"
                p = self._proben
                p[wer] = p.get(wer, 0) + 1


class UiWache:
    def __init__(self, log, schwelle=SCHWELLE_S):
        self._log = log                    # fn(wo, text)
        self._schwelle = float(schwelle)
        self._letzter = time.monotonic()
        self._gemeldet = False
        self._start_block = 0.0
        self._proben = 0            # emm873: Stacks dieser Blockade
        self._naechste = 0.0        # ab welcher Stillstandsdauer die naechste
        self._stop = threading.Event()
        self._thread = None
        self._ui_tid = None

    def herzschlag(self):
        """Vom QTimer im UI-Thread gerufen - solange das tickt, lebt
        die Oberflaeche."""
        self._letzter = time.monotonic()

    def start(self, ui_thread_id):
        self._ui_tid = int(ui_thread_id)
        self._letzter = time.monotonic()
        self._thread = threading.Thread(target=self._lauf, daemon=True,
                                        name="ui-wache")
        self._thread.start()

    def stop(self):
        self._stop.set()

    def _stack_text(self):
        frames = sys._current_frames()
        f = frames.get(self._ui_tid)
        if f is None:
            return "(UI thread stack not reachable)"
        return "".join(traceback.format_stack(f))

    def _lauf(self):
        while not self._stop.wait(TAKT_S):
            still = time.monotonic() - self._letzter
            if still >= self._schwelle and not self._gemeldet:
                self._gemeldet = True
                self._start_block = self._letzter
                self._proben = 1
                self._naechste = NACHSCHAU_S
                try:
                    self._log("UI-Wache",
                              f"UI thread blocked for {still:.1f} s"
                              f" - live stack of the blocker:\n"
                              + self._stack_text())
                except Exception:
                    pass
            elif (still >= self._schwelle and self._gemeldet
                  and self._proben < HOECHSTENS_PROBEN
                  and still >= self._naechste):
                # WO BLEIBT DIE ZEIT WIRKLICH (emm873)? Die erste Probe
                # zeigt nur den Anfang der Blockade.
                self._proben += 1
                self._naechste = still * 2.0
                try:
                    self._log("UI-Wache",
                              f"still blocked after {still:.1f} s"
                              f" (sample {self._proben}"
                              f"/{HOECHSTENS_PROBEN}):\n"
                              + self._stack_text())
                except Exception:
                    pass
            elif still < self._schwelle and self._gemeldet:
                self._gemeldet = False
                dauer = self._letzter - self._start_block
                try:
                    self._log("UI-Wache",
                              f"UI thread responsive again (blocked for "
                              f"~{max(dauer, self._schwelle):.1f} s).")
                except Exception:
                    pass
