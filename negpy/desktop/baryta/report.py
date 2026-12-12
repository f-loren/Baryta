"""Report an Issue: a file with the version, the system and the log, and GitHub's bug form filled in."""

import os
import platform
import sys
import time
from typing import Optional
from urllib.parse import urlencode

from PyQt6.QtCore import QT_VERSION_STR, QUrl
from PyQt6.QtGui import QDesktopServices, QPixmap
from PyQt6.QtWidgets import QWidget

from negpy.desktop.baryta.kit import Entry, Pill, Sheet, Switch, footer, label
from negpy.desktop.baryta import tokens as tk
from negpy.kernel.system.brand import APP_NAME
from negpy.kernel.system.config import BASE_USER_DIR
from negpy.kernel.system.i18n import language, tr
from negpy.kernel.system.version import GITHUB_REPO, get_app_version

LOG_LINES = 400
REPORT_FILE = "baryta-report.txt"


def gpu_summary() -> str:
    """The GPU the engine opened, without opening one: a report must not start the GPU it may be about."""
    from negpy.infrastructure.gpu.device import GPUDevice

    device = GPUDevice._instance
    if device is None:
        return "not started"
    return device.adapter.summary if device.adapter else "none, CPU"


def system_lines() -> list[str]:
    return [
        f"{APP_NAME} {get_app_version()}",
        f"OS: {platform.platform()} ({platform.machine()})",
        f"Python {platform.python_version()}, Qt {QT_VERSION_STR}{', packaged' if getattr(sys, 'frozen', False) else ''}",
        f"GPU: {gpu_summary()}",
        f"Language: {language()}",
    ]


def log_tail(path: str, lines: int = LOG_LINES) -> str:
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return "".join(f.readlines()[-lines:])
    except OSError:
        return "(no log)"


def report_text(what: str, log_path: str) -> str:
    return "\n".join([*system_lines(), "", "What happened:", what or "-", "", f"Last {LOG_LINES} lines of the log:", log_tail(log_path)])


def issue_url(what: str) -> str:
    """GitHub's bug form with the fields it takes from the address; the log stays in the file, too long for an address."""
    lines = system_lines()
    body = "\n".join([what, "", *lines, "", f"The file {REPORT_FILE} is attached below."])
    query = {
        "template": "bug_report.yml",
        "title": f"[Bug]: {what[:80]}",
        "negpy-version": lines[0],
        "os": lines[1][4:],
        "description": body,
    }
    return f"https://github.com/{GITHUB_REPO}/issues/new?{urlencode(query)}"


def write_report(what: str, picture: Optional[QPixmap], folder: str, log_path: str) -> str:
    """The report folder, with the report and, when given, the picture of the window."""
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, REPORT_FILE), "w", encoding="utf-8") as f:
        f.write(report_text(what, log_path))
    if picture is not None:
        picture.save(os.path.join(folder, "baryta-window.png"))
    return folder


class ReportSheet(Sheet):
    def __init__(self, parent: QWidget):
        super().__init__(tr("Report an Issue"), parent)
        self.picture: Optional[QPixmap] = None
        self.column.addWidget(label(tr("Report an Issue"), size=tk.FONT_TITLE, bold=True))
        note = label(
            tr(
                "{app} saves a file with its version, your system and its log, then opens a bug form on GitHub."
                " Drag the file into the form, with any screenshot you want.",
                app=APP_NAME,
            ),
            color=tk.T.ink2,
        )
        note.setWordWrap(True)
        self.column.addWidget(note)
        self.what = Entry(tr("What happened, and what you did before"))
        self.column.addWidget(self.what)
        self.add_picture = Switch(tr("Add a Picture of the Window"))
        self.add_picture.setToolTip(tr("Save a picture of the window beside the file. You choose if you attach it."))
        self.column.addWidget(self.add_picture)
        privacy = label(
            tr("The log holds the names of your files and folders. Read the file before you attach it."),
            size=tk.FONT_CAPTION,
            color=tk.T.ink3,
        )
        privacy.setWordWrap(True)
        self.column.addWidget(privacy)
        cancel = Pill(tr("Cancel"))
        cancel.clicked.connect(self.close_sheet)
        self.send = Pill(tr("Open the Form…"), kind="primary")
        self.send.setToolTip(tr("Save the file, show its folder and open the bug form on GitHub"))
        self.send.clicked.connect(self.submit)
        self.column.addLayout(footer(cancel, self.send))

    def open_with(self, error: str = "") -> None:
        # The window as the user saw it, before the sheet covers it.
        window = self.parentWidget().window()
        self.picture = window.grab()
        self.what.setText(error)
        self.add_picture.setChecked(False)
        self.open_sheet()
        self.what.setFocus()

    def submit(self) -> None:
        what = self.what.text().strip()
        folder = os.path.join(BASE_USER_DIR, "reports", time.strftime("%Y-%m-%d %H.%M.%S"))
        write_report(what, self.picture if self.add_picture.isChecked() else None, folder, os.path.join(BASE_USER_DIR, "negpy.log"))
        QDesktopServices.openUrl(QUrl.fromLocalFile(folder))
        QDesktopServices.openUrl(QUrl(issue_url(what)))
        self.close_sheet()
