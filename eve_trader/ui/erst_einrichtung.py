"""Einrichtung beim ERSTEN Start - drei Schritte, blockierend.

NUTZER (Sitzung 16, vor der Github-Welle): "so dass das Tool erstmal
ausgegraut ist oder im Ladezustand, dafuer kommt ein Installations-Popup
fuer diese wichtigen Daten, ohne es herunterzuladen kommt man nicht weiter."

WARUM UEBERHAUPT: bis hierher feuerten beim ersten Start DREI einzelne
Dialoge kurz nacheinander (kein Charakter / Rezepte / Preisverlaeufe) und
legten sich uebereinander. Ein Fremder sah einen Stapel Fenster und wusste
nicht, was zuerst zu tun ist - und wer die 140-MB-Frage wegklickte, hielt
den Bauplan-Teil danach fuer kaputt.

DIE DREI SCHRITTE SIND NICHT GLEICHARTIG:
  1. Charakter verlinken - eine ANMELDUNG im Browser. Kein Fortschritt
     moeglich, es wartet auf den Menschen. Muss ZUERST kommen: ohne Zugriff
     sieht das Werkzeug weder Assets noch Blaupausen.
  2. Rezeptdaten  - 140 MB Download, Fortschritt in Prozent.
  3. Preisverlaeufe - viele ESI-Abrufe, Fortschritt in Stueck.

Schritt 2 und 3 laufen von selbst; 3 darf uebersprungen werden (es laedt
sonst ohnehin im Hintergrund nach). 1 und 2 nicht - ohne sie ist das
Werkzeug leer.

KEINE SACKGASSE (Regel 3): wer offline ist oder es sich anders ueberlegt,
kommt ueber "Beenden" heraus - das Fenster schliesst das Programm, statt
den Nutzer festzuhalten. Beim naechsten Start faengt es wieder an.

IM NEUEN AUSSEHEN SEIT emm1889 (30.12.2026, Nutzer: "ja umbauen"): Logo oben,
je Schritt eine Karte wie ueberall, die Nummer in einer Wabe. Gold = hier geht
es weiter, tuerkis = kommt noch, gruener Haken = fertig. Der Ablauf ist
unveraendert.
"""

import math

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QFont, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QProgressBar,
                               QPushButton, QVBoxLayout, QWidget)

from ..sprache import t
from . import cockpit, icons, theme
from .logo import LogoSchild


class _Wabe(QWidget):
    """Die Nummer eines Schritts in einer Wabe; fertig = gruener Haken."""

    GROSS = 46

    def __init__(self, nummer):
        super().__init__()
        self.nummer, self.stand = str(nummer), "later"
        self.setFixedSize(self.GROSS, self.GROSS)

    def setzen(self, stand):
        self.stand = stand
        self.update()

    def ton(self):
        return {"now": theme.AMBER, "done": theme.GREEN,
                "error": theme.RED}.get(self.stand, theme.CYAN)

    def paintEvent(self, ev):
        ton, m = self.ton(), self.GROSS / 2.0
        still = self.stand == "later"
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(cockpit._farbe(ton, 120 if still else 255), 2))
        p.setBrush(cockpit._farbe(ton, 14 if still else 44))
        p.drawPolygon(QPolygonF([
            QPointF(m + (m - 3) * math.sin(math.pi / 3 * k),
                    m - (m - 3) * math.cos(math.pi / 3 * k))
            for k in range(6)]))
        if self.stand == "done":
            p.drawPixmap(QPointF(m - 11, m - 11),
                         icons.pixmap("check", farbe=ton, groesse=22))
        else:
            f = QFont(self.font())
            f.setPixelSize(19)
            f.setWeight(QFont.ExtraBold)
            p.setFont(f)
            p.setPen(cockpit._farbe(ton, 150 if still else 255))
            p.drawText(QRectF(self.rect()), int(Qt.AlignCenter), self.nummer)
        p.end()


class _Balken(QProgressBar):
    """Fortschritt in schraegen Feldern; ohne bekannte Groesse (Bereich 0..0)
    laeuft ein Licht durch, statt stumm auf 0 % zu stehen."""

    FELDER = 40

    def __init__(self):
        super().__init__()
        self.setFixedHeight(14)
        self._lauf = 0
        self._uhr = QTimer(self)
        self._uhr.setInterval(50)
        self._uhr.timeout.connect(self._weiter)

    def _weiter(self):
        if not self.isVisible() or self.maximum() > 0:
            self._uhr.stop()
            return
        self._lauf = (self._lauf + 1) % (self.FELDER + 8)
        self.update()

    def helligkeit(self, i):
        """0..1 fuer das Feld `i`."""
        if self.maximum() > 0:
            anteil = (self.value() - self.minimum()) / float(
                self.maximum() - self.minimum() or 1)
            return 1.0 if i < anteil * self.FELDER else 0.0
        return max(0.0, 1.0 - abs(i + 4 - self._lauf) / 5.0)

    def paintEvent(self, ev):
        if self.maximum() <= 0 and not self._uhr.isActive():
            self._uhr.start()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        h, b = self.height(), (self.width() - 5.0) / self.FELDER
        for i in range(self.FELDER):
            x, w = i * b, b - 3
            p.setBrush(cockpit._farbe(theme.AMBER,
                                      28 + int(210 * self.helligkeit(i))))
            p.drawPolygon(QPolygonF([
                QPointF(x + 5, 0), QPointF(x + 5 + w, 0),
                QPointF(x + w, h), QPointF(x, h)]))
        p.end()


class _Schritt(cockpit.HoloKarte):
    """Eine Karte: Wabe, Titel, Zustandstext, Balken, Knopf."""

    def __init__(self, nummer, titel, erklaerung, knopftext=None):
        super().__init__()
        self._fertig = False
        self.inhalt.setContentsMargins(16, 12, 16, 12)
        reihe = QHBoxLayout()
        reihe.setSpacing(14)
        self.marke = _Wabe(nummer)
        reihe.addWidget(self.marke, 0, Qt.AlignVCenter)

        # NICHT `self.titel`: das ist bei der Karte ihr gemalter Titel
        texte = QVBoxLayout()
        texte.setSpacing(3)
        self.name = QLabel(titel)
        self.name.setStyleSheet(
            "font-size:15px; font-weight:800; background:transparent;")
        texte.addStretch()
        texte.addWidget(self.name)
        self.zeile = QLabel(erklaerung)
        self.zeile.setWordWrap(True)
        texte.addWidget(self.zeile)
        texte.addStretch()
        reihe.addLayout(texte, 1)

        self.knopf = QPushButton(knopftext or "")
        self.knopf.setVisible(bool(knopftext))
        if knopftext:
            self.knopf.setObjectName("Primary")
            self.knopf.setMinimumWidth(56 + self.knopf.fontMetrics(
                ).horizontalAdvance(knopftext))
        reihe.addWidget(self.knopf, 0, Qt.AlignVCenter)
        self.inhalt.addLayout(reihe)

        self.balken = _Balken()
        self.balken.setVisible(False)
        self.inhalt.addWidget(self.balken)
        self._zeigen("later", theme.MUTED)

    def _zeigen(self, stand, farbe):
        """Wabe, Kartenrand und Textfarbe gehoeren zusammen."""
        self.marke.setzen(stand)
        self.zeile.setStyleSheet(
            f"color:{farbe}; font-size:13px; background:transparent;")
        self._amber = stand == "now"
        self._grund = None
        self.update()

    def dran(self):
        """Hier geht es weiter (goldene Karte)."""
        self._zeigen("now", theme.MUTED)

    def laeuft(self, text=""):
        self.balken.setRange(0, 0)      # Laufband, bis eine Zahl kommt
        self.balken.setVisible(True)
        if text:
            self.zeile.setText(text)
        self._zeigen("now", theme.TEXT)

    def fortschritt(self, getan, gesamt):
        """getan/gesamt in MB. Drei Zustaende (Sitzung 17):
        gesamt > 0  -> Prozent; gesamt 0 -> Groesse unbekannt, Laufband mit
        MB-Zahl; getan < 0 -> Entpacken/Einlesen, Laufband mit Text."""
        self.balken.setVisible(True)
        getan, gesamt = int(getan), int(gesamt)
        if getan < 0:
            self.balken.setRange(0, 0)                 # Laufband
            self.zeile.setText(t("Unpacking and importing \u2026"))
        elif gesamt > 0:
            self.balken.setRange(0, gesamt)
            self.balken.setValue(min(getan, gesamt))
            self.zeile.setText(t("Downloading \u2026 {n} of {total} MB").format(
                n=getan, total=gesamt))
        else:
            self.balken.setRange(0, 0)                 # Groesse unbekannt
            self.zeile.setText(t("Downloading \u2026 {n} MB").format(n=getan))

    def fertig(self, text):
        self._fertig = True
        self.balken.setVisible(False)
        self.knopf.setVisible(False)
        self.zeile.setText(text)
        self._zeigen("done", theme.GREEN)

    def fehler(self, text):
        self.balken.setVisible(False)
        self.zeile.setText(text)
        self._zeigen("error", theme.RED)


class ErstEinrichtung(QDialog):
    """Blockierendes Fenster: erst einrichten, dann arbeiten."""

    LOGO = 96

    def __init__(self, fenster, auto=True):
        """`auto=False` baut das Fenster, ohne die Kette anzustossen.

        WARUM DER SCHALTER (Sitzung 16): der Konstruktor stiess bisher
        selbst `_pruefe_stand()` an - und damit im Testlauf einen echten
        140-MB-Download. Ein Fenster, das beim BAUEN schon Daten holt, ist
        auch sonst schwer zu handhaben; wer es nur ansehen will, soll das
        koennen.
        """
        super().__init__(fenster)
        self._mw = fenster
        self._abgeschlossen = False
        self.setWindowTitle(t("EVE MoMa setup"))
        self.setModal(True)
        # KEIN Schliessen-Kreuz: der Weg hinaus ist "Beenden" - das ist
        # ehrlicher als ein Kreuz, hinter dem ein halb eingerichtetes
        # Werkzeug steht.
        self.setWindowFlag(Qt.WindowCloseButtonHint, False)
        self.setMinimumWidth(620)

        v = QVBoxLayout(self)
        v.setContentsMargins(20, 16, 20, 16)
        v.setSpacing(10)

        kopf = QHBoxLayout()
        kopf.setSpacing(16)
        self.logo = LogoSchild()
        _bild = icons.logo_pixmap(self.LOGO)
        if _bild is not None and not _bild.isNull():
            self.logo.setPixmap(_bild)
            self.logo.setFixedSize(self.LOGO, self.LOGO)
            kopf.addWidget(self.logo)
        worte = QVBoxLayout()
        worte.setSpacing(4)
        worte.addStretch()
        ueber = QLabel(t("One-time setup"))
        ueber.setStyleSheet(f"color:{theme.AMBER}; font-size:19px; "
                            f"font-weight:800; letter-spacing:1px; "
                            f"background:transparent;")
        worte.addWidget(ueber)
        unter = QLabel(t("Without this data the tool stays empty. It takes a "
                         "few minutes - you can leave the window open."))
        unter.setWordWrap(True)
        unter.setStyleSheet(f"color:{theme.MUTED}; font-size:13px; "
                            f"background:transparent;")
        worte.addWidget(unter)
        worte.addStretch()
        kopf.addLayout(worte, 1)
        v.addLayout(kopf)
        v.addSpacing(4)

        self.s1 = _Schritt(1, t("Link character"),
                           t("Opens your browser. Log in with EVE and confirm "
                             "the access."),
                           knopftext=t("Link character"))
        self.s2 = _Schritt(2, t("Recipe data"),
                           t("About 140 MB, once. Needed for every build "
                             "plan."),
                           knopftext=t("Try again"))
        self.s2.knopf.setVisible(False)     # erst nach einem Fehler (emm1820)
        self.s3 = _Schritt(3, t("Price histories"),
                           t("For the deal lists. Can also run later in the "
                             "background."))
        for s in (self.s1, self.s2, self.s3):
            v.addWidget(s)

        v.addStretch()
        unten = QHBoxLayout()
        self.hinweis = QLabel("")
        self.hinweis.setWordWrap(True)
        self.hinweis.setStyleSheet(f"color:{theme.MUTED}; font-size:13px; "
                                   f"background:transparent;")
        unten.addWidget(self.hinweis, 1)
        self.beenden_btn = QPushButton(t("Quit"))
        self.beenden_btn.setToolTip(t(
            "Closes the program. The setup starts again next time."))
        unten.addWidget(self.beenden_btn)
        self.weiter_btn = QPushButton(t("Start"))
        self.weiter_btn.setObjectName("Primary")
        self.weiter_btn.setEnabled(False)
        unten.addWidget(self.weiter_btn)
        v.addLayout(unten)

        self.s1.knopf.clicked.connect(self._schritt1)
        self.s2.knopf.clicked.connect(lambda: self._schritt2())
        self.beenden_btn.clicked.connect(self._beenden)
        self.weiter_btn.clicked.connect(self.accept)
        self.s1.dran()
        if auto:
            QTimer.singleShot(0, self._pruefe_stand)

    def paintEvent(self, ev):
        """Der dunkle Grund mit Waben wie an den Raendern von Eve MoMa."""
        super().paintEvent(ev)
        p = QPainter(self)
        cockpit.rahmen_malen(p, self)
        p.end()

    # ---- Ablauf ---------------------------------------------------------
    def _pruefe_stand(self):
        """Was ist schon da? Erledigte Schritte werden uebersprungen.

        Wer die Einrichtung beim letzten Mal beendet hat, faengt nicht von
        vorn an - das waere Strafe fuer einen Abbruch.
        """
        from .. import industry, store
        if store.list_characters():
            self.s1.fertig(t("linked \u2713"))
            if industry.sde_ready():
                self.s2.fertig(t("loaded \u2713"))
                self._schritt3()
            else:
                self._schritt2()

    def _schritt1(self):
        self.s1.knopf.setEnabled(False)
        self.s1.laeuft(t("Waiting for the login in your browser \u2026"))
        try:
            self._mw.link_character()
        except Exception as e:                       # pragma: no cover
            self.s1.fehler(t("Login failed: ") + str(e))
            self.s1.knopf.setEnabled(True)
            return
        # (emm1813) DIE ANMELDUNG LAEUFT IM HINTERGRUND und dauert so lange,
        # wie der Mensch im Browser braucht (hoechstens drei Minuten). Einmal
        # nach 1,2 s nachzusehen meldete jedem neuen Nutzer "No character
        # linked yet", und nach der Anmeldung ging es nicht weiter. Jetzt wird
        # gewartet, bis der Charakter da ist oder die Anmeldung zu Ende ist.
        self._takt1 = QTimer(self)
        self._takt1.timeout.connect(self._nach_schritt1)
        self._takt1.start(400)

    def _nach_schritt1(self):
        from .. import store
        _da = bool(store.list_characters())
        if not _da and getattr(self._mw, "_login_laeuft", False):
            return                              # noch im Browser
        _takt = getattr(self, "_takt1", None)
        if _takt is not None:
            _takt.stop()
        if _da:
            self.s1.fertig(t("linked \u2713"))
            self._schritt2()
        else:
            self.s1.knopf.setEnabled(True)
            self.s1.fehler(t("No character linked yet - please try again."))

    def _schritt2(self):
        from .. import industry
        from ..workers import Worker
        if industry.sde_ready():
            self.s2.fertig(t("loaded \u2713"))
            self._schritt3()
            return
        self.s2.knopf.setVisible(False)
        self.hinweis.setText("")
        self.s2.laeuft(t("Downloading \u2026"))
        self._stand2 = (0, 1)

        def job(progress=None):
            def _fort(getan, gesamt):
                self._stand2 = (getan, gesamt)
            return industry.download_sde(progress=_fort)

        def done(_res):
            self._takt.stop()
            self.s2.fertig(t("loaded \u2713"))
            self._schritt3()

        def fail(msg):
            self._takt.stop()
            # (emm1820) Vorher blieb hier nur "Quit" - ein kurzer Aussetzer
            # der Leitung hiess: Programm zu und von vorn.
            self.s2.fehler(t("Download failed: ") + str(msg))
            self.s2.knopf.setVisible(True)
            self.hinweis.setText(t(
                "Check your internet connection, then press \u201eTry "
                "again\u201c."))

        self._takt = QTimer(self)
        self._takt.timeout.connect(
            lambda: self.s2.fortschritt(*self._stand2))
        self._takt.start(200)
        self._w2 = Worker(job)
        self._w2.done.connect(done)
        self._w2.failed.connect(fail)
        self._w2.start()

    def _schritt3(self):
        """Preisverlaeufe - der EINZIGE Schritt, der uebersprungen werden
        darf: sie laden sonst im Hintergrund nach, und ohne sie ist das
        Werkzeug benutzbar (die Deal-Listen fuellen sich eben spaeter)."""
        self.s3.zeile.setText(t("Runs in the background once you start."))
        self.s3.fertig(t("will run in the background \u2713"))
        self._fertig_machen()

    def _fertig_machen(self):
        self._abgeschlossen = True
        self.weiter_btn.setEnabled(True)
        self.hinweis.setText(t("Everything ready."))

    def _beenden(self):
        from PySide6.QtWidgets import QApplication
        self.reject()
        QApplication.quit()

    def reject(self):
        """Esc darf nicht heimlich durchlassen."""
        if self._abgeschlossen:
            super().reject()
