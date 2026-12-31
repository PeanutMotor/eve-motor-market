"""Wohin mit der Datei? - das Speichern-Fenster im Aussehen von Eve MoMa
(emm1767, Nutzer 28.12.2026: "2 und 3 machen"). Vorher ging das Fenster von
Windows auf. In "Classic" bleibt es dabei.

Bewusst einfach: eine Liste mit Ordnern und passenden Dateien, links die
ueblichen Orte, kein zweiter Ansichts-Modus."""
import os

from PySide6.QtCore import QSize, QStandardPaths, Qt, QUrl
from PySide6.QtGui import QIcon, QTransform
from PySide6.QtWidgets import (QAbstractItemView, QFileDialog, QFileIconProvider,
                               QMessageBox, QToolButton)

from . import cockpit, icons, theme
from ..sprache import t

_zuletzt = ""                       # der Ordner vom letzten Mal (je Start)


class _Symbole(QFileIconProvider):
    """Ordner und Dateien mit den Symbolen von Eve MoMa."""

    def icon(self, was):
        if isinstance(was, QFileIconProvider.IconType):
            ordner = was != QFileIconProvider.File
        else:
            ordner = was.isDir()
        return icons.icon("package" if ordner else "blueprint",
                          theme.AMBER if ordner else theme.MUTED)


def _gedreht(name, grad):
    return QIcon(icons.pixmap(name, theme.CYAN, 18).transformed(
        QTransform().rotate(grad), Qt.SmoothTransformation))


def _orte():
    aus = []
    for o in (QStandardPaths.DesktopLocation, QStandardPaths.DocumentsLocation,
              QStandardPaths.DownloadLocation, QStandardPaths.HomeLocation):
        p = QStandardPaths.writableLocation(o)
        if p and os.path.isdir(p) and p not in aus:
            aus.append(p)
    return aus


def fenster(parent, titel, name, filter_, endung):
    """Das Fenster, fertig zum Zeigen."""
    d = QFileDialog(parent, titel)
    d.setOption(QFileDialog.DontUseNativeDialog, True)
    # die Rueckfrage kommt von uns - Qts eigene waere immer englisch
    d.setOption(QFileDialog.DontConfirmOverwrite, True)
    d.setOption(QFileDialog.DontUseCustomDirectoryIcons, True)
    d._symbole = _Symbole()                     # Qt haelt ihn nicht fest
    d.setIconProvider(d._symbole)
    d.setAcceptMode(QFileDialog.AcceptSave)
    d.setFileMode(QFileDialog.AnyFile)
    d.setViewMode(QFileDialog.List)
    d.setNameFilter(filter_)
    d.setDefaultSuffix(endung)
    orte = _orte()
    d.setSidebarUrls([QUrl.fromLocalFile(p) for p in orte])
    ordner = _zuletzt if os.path.isdir(_zuletzt) else ""
    d.setDirectory(ordner or (orte[1] if len(orte) > 1 else os.getcwd()))
    d.selectFile(name)
    for was, text in ((QFileDialog.LookIn, t("Folder:")),
                      (QFileDialog.FileName, t("File name:")),
                      (QFileDialog.FileType, t("File type:")),
                      (QFileDialog.Accept, t("Save")),
                      (QFileDialog.Reject, t("Cancel"))):
        d.setLabelText(was, text)
    for n, bild, tip in (
            ("backButton", _gedreht("arrow_right", 180), t("Back")),
            ("toParentButton", _gedreht("arrow_right", -90), t("One folder up")),
            ("newFolderButton", icons.icon("plus", theme.CYAN), t("New folder")),
            ("forwardButton", None, ""), ("listModeButton", None, ""),
            ("detailModeButton", None, "")):
        k = d.findChild(QToolButton, n)
        if k is None:
            continue
        if bild is None:
            k.hide()
            continue
        k.setIcon(bild)
        k.setIconSize(QSize(18, 18))
        k.setToolTip(tip)
    for v in d.findChildren(QAbstractItemView):
        v.setIconSize(QSize(18, 18))
    d.setStyleSheet(
        f"QListView, QTreeView {{ background:{theme.PANEL2};"
        f" border:1px solid {theme.BORDER}; }}")
    d.resize(720, 460)
    return d


def ersetzen(parent, pfad):
    """Die Datei gibt es schon - ueberschreiben?"""
    return QMessageBox.question(
        parent, t("Replace file?"),
        t("{name} already exists. Replace it?").format(
            name=os.path.basename(pfad)),
        QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes


def speichern_unter(parent, titel, name, filter_, endung):
    """-> Pfad, oder "" bei Abbruch."""
    global _zuletzt
    if cockpit.KLASSISCH:
        return QFileDialog.getSaveFileName(parent, titel, name, filter_)[0]
    d = fenster(parent, titel, name, filter_, endung)
    try:
        while d.exec():
            pfad = (d.selectedFiles() or [""])[0]
            if not pfad or os.path.isdir(pfad):
                continue
            if os.path.exists(pfad) and not ersetzen(d, pfad):
                continue
            _zuletzt = os.path.dirname(pfad)
            return pfad
        return ""
    finally:
        d.deleteLater()
