from pathlib import Path

import pytest

from negpy.desktop.view import baryta_auto_update as auto
from negpy.kernel.system import updater
from negpy.kernel.system.updater import UpdateError, UpdateInfo


@pytest.mark.parametrize(
    "script, relaunch",
    [
        (updater.appimage_script(Path("/tmp/new.AppImage"), Path("/opt/Baryta.AppImage"), 42), "exec /opt/Baryta.AppImage"),
        (
            updater.macos_script(Path("/tmp/b.dmg"), Path("/Applications/Baryta.app"), 42, Path("/tmp/mnt"), Path("/tmp/Baryta.app")),
            "open /Applications/Baryta.app",
        ),
        (updater.nsis_script(Path("C:/t/Setup.exe"), Path("C:/Baryta"), Path("C:/Baryta/Baryta.exe"), 42), 'explorer.exe "C:'),
    ],
)
def test_each_swap_script_loses_only_its_relaunch(script, relaunch):
    name = {"exec": "appimage_script", "open": "macos_script", "explorer.exe": "nsis_script"}[relaunch.split()[0]]
    kept = auto.drop_relaunch(script, auto._RELAUNCH[name])
    assert relaunch in script and relaunch not in kept
    assert len(kept.splitlines()) == len(script.splitlines()) - 1


def test_a_script_without_one_relaunch_line_refuses():
    with pytest.raises(UpdateError):
        auto.drop_relaunch("#!/bin/sh\necho hi\n", "exec ")


def test_install_at_quit_spawns_a_script_that_does_not_reopen(monkeypatch, tmp_path):
    target = tmp_path / "Baryta.AppImage"
    target.write_text("old")
    spawned = []
    monkeypatch.setattr(updater, "install_kind", lambda: updater.APPIMAGE)
    monkeypatch.setenv("APPIMAGE", str(target))
    monkeypatch.setattr(updater, "_spawn_posix", lambda script, workdir: spawned.append(script))
    make = updater.appimage_script

    auto.apply_without_relaunch(tmp_path / "new.AppImage", UpdateInfo(version="9.9.9", notes="", page_url=""))

    assert len(spawned) == 1 and "mv -f" in spawned[0] and "exec " not in spawned[0]
    assert updater.appimage_script is make


class _Repo:
    def __init__(self, on: bool) -> None:
        self.on = on

    def get_global_setting(self, key, default=None):
        return self.on if key == auto.AUTO_UPDATE_SETTING else default


@pytest.mark.parametrize("on", [True, False])
def test_a_downloaded_update_installs_at_quit_only_while_the_setting_is_on(qapp, monkeypatch, tmp_path, on):
    from PyQt6.QtWidgets import QWidget

    from negpy.desktop.view import update_notice

    monkeypatch.setattr(update_notice, "start_update_check", lambda callback: None)
    notice = update_notice.UpdateNotice(QWidget(), None)
    notice.update_info = UpdateInfo(version="9.9.9", notes="", page_url="")
    applied = []
    monkeypatch.setattr(auto, "apply_without_relaunch", lambda path, info: applied.append(path))
    hook = auto.AutoUpdate(notice, _Repo(on))
    hook._on_ready(tmp_path / "new.AppImage")

    hook._on_quit()

    assert applied == ([tmp_path / "new.AppImage"] if on else [])
    qapp.aboutToQuit.disconnect(hook._on_quit)


def test_an_appimage_in_a_folder_the_user_cannot_write_is_not_downloaded(monkeypatch, tmp_path):
    monkeypatch.setattr(updater, "install_kind", lambda: updater.APPIMAGE)
    monkeypatch.setenv("APPIMAGE", str(tmp_path / "Baryta.AppImage"))
    assert auto.can_install_here()
    monkeypatch.setattr(auto.os, "access", lambda path, mode: False)
    assert not auto.can_install_here()
