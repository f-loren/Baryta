"""Updates that install themselves: the startup check's release downloads in the background and installs when the app closes.

The ⋯ menu's update item then offers Restart Now in place of NegPy's download window.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Optional

from PyQt6.QtWidgets import QApplication, QMessageBox

from negpy.desktop.view.update_notice import UpdateNotice
from negpy.desktop.view.widgets.update_dialog import DownloadWorker, UpdateDialog
from negpy.kernel.system import updater
from negpy.kernel.system.i18n import tr
from negpy.kernel.system.logging import get_logger
from negpy.kernel.system.updater import UpdateError, UpdateInfo

logger = get_logger(__name__)

AUTO_UPDATE_SETTING = "baryta_auto_update"
# The first word of the line that starts the app again, in each of NegPy's swap scripts.
_RELAUNCH = {"appimage_script": "exec ", "macos_script": "open ", "nsis_script": "explorer.exe "}


def mac_gatekeeper_note() -> str:
    """The step a Mac needs when macOS blocks the updated app: the builds have no Apple signature."""
    if sys.platform != "darwin":
        return ""
    return tr("If macOS blocks NegPy after the update, open System Settings > Privacy & Security and click Open Anyway.")


def drop_relaunch(script: str, first_word: str) -> str:
    """The swap script without its last step, which starts the app again. Raises UpdateError when that step is not one line."""
    lines = script.splitlines(keepends=True)
    kept = [line for line in lines if not line.startswith(first_word)]
    if len(kept) != len(lines) - 1:
        raise UpdateError(tr("The update script changed, so the update cannot install when NegPy closes."))
    return "".join(kept)


def can_install_here() -> bool:
    """apply_update's folder checks, made before the download: a folder the user cannot write would fail at every quit."""
    kind = updater.install_kind()
    if kind == updater.APPIMAGE:
        return os.access(Path(os.environ["APPIMAGE"]).resolve().parent, os.W_OK)
    if kind == updater.APP_BUNDLE:
        bundle = updater.app_bundle_path()
        return bundle is not None and os.access(bundle.parent, os.W_OK)
    return kind == updater.NSIS


def apply_without_relaunch(downloaded: Path, info: UpdateInfo) -> None:
    """updater.apply_update, with its checks and its spawn, but the app stays closed: the user closed it."""
    originals = {name: getattr(updater, name) for name in _RELAUNCH}
    for name, word in _RELAUNCH.items():
        setattr(updater, name, lambda *args, _make=originals[name], _word=word: drop_relaunch(_make(*args), _word))
    try:
        updater.apply_update(downloaded, info)
    finally:
        for name, make in originals.items():
            setattr(updater, name, make)


class AutoUpdate:
    """Downloads the release that the update check finds, then installs it at quit or on Restart Now."""

    def __init__(self, notice: UpdateNotice, repo) -> None:
        self._notice = notice
        self._repo = repo
        self._worker: Optional[DownloadWorker] = None
        self._ready: Optional[Path] = None
        self._failed = False
        notice.show_update_dialog = self.show_update_dialog
        notice.update_found.connect(self._download)
        app = QApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self._on_quit)

    def _enabled(self) -> bool:
        return bool(self._repo.get_global_setting(AUTO_UPDATE_SETTING, True))

    def _download(self, _version: str) -> None:
        info = self._notice.update_info
        if info is None or not info.can_self_install or not self._enabled() or self._worker is not None or not can_install_here():
            return
        self._worker = DownloadWorker(info)
        self._worker.ready.connect(self._on_ready)
        self._worker.failed.connect(self._on_failed)
        self._worker.start()

    def _on_ready(self, path: Path) -> None:
        self._ready = path
        logger.info("Update %s downloaded to %s", self._notice.update_info.version if self._notice.update_info else "", path)

    def _on_failed(self, message: str) -> None:
        # The worker stays referenced: a QThread destroyed while it still runs takes the process down.
        logger.warning("Background update download failed: %s", message)
        self._failed = True

    def show_update_dialog(self) -> None:
        info = self._notice.update_info
        if info is None:
            return
        if self._worker is None or self._failed or not self._enabled():
            dialog = UpdateDialog(info, self._notice.parent(), repo=self._repo)
            if note := mac_gatekeeper_note():
                dialog.subtitle.setText(f"{dialog.subtitle.text()}\n{note}")
            dialog.exec()
            return
        box = QMessageBox(self._notice.parent())
        box.setWindowTitle(tr("Check for Updates"))
        if self._ready is None:
            box.setText(tr("NegPy {version} is downloading. It installs when you close NegPy.", version=info.version))
        else:
            box.setText(tr("NegPy {version} is ready. It installs when you close NegPy.", version=info.version))
        box.setInformativeText(mac_gatekeeper_note())
        later = box.addButton(tr("Later"), QMessageBox.ButtonRole.RejectRole)
        restart = box.addButton(tr("Restart Now"), QMessageBox.ButtonRole.AcceptRole) if self._ready is not None else None
        box.setDefaultButton(restart or later)
        box.exec()
        if restart is not None and box.clickedButton() is restart:
            self._restart(info)

    def _restart(self, info: UpdateInfo) -> None:
        assert self._ready is not None
        try:
            updater.apply_update(self._ready, info)
        except UpdateError as exc:
            QMessageBox.warning(self._notice.parent(), tr("Check for Updates"), str(exc))
            return
        self._ready = None
        app = QApplication.instance()
        if app is not None:
            app.closeAllWindows()
            app.quit()

    def _on_quit(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            self._worker.cancel()
            self._worker.wait(6000)
        info = self._notice.update_info
        if self._ready is None or info is None or not self._enabled():
            return
        try:
            apply_without_relaunch(self._ready, info)
        except Exception:
            logger.exception("Could not install the update at quit")
