import threading
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PyQt6.QtCore import QEventLoop, QTimer
from PyQt6.QtWidgets import QApplication, QLabel, QMessageBox

from ai_usage_tray.core.provider import AuthStatus, UsageProvider
from ai_usage_tray.ui.oauth import OAuthSignals
from ai_usage_tray.ui.settings_dialog import SettingsDialog
from ai_usage_tray.ui.tray import AIUsageTrayApp


def wait_for(predicate):
    loop = QEventLoop()
    timer = QTimer()
    timer.timeout.connect(lambda: loop.quit() if predicate() else None)
    timer.start(5)
    QTimer.singleShot(3000, loop.quit)
    loop.exec()
    timer.stop()
    assert predicate()


@pytest.mark.parametrize("entry_point", ["panel", "settings"])
def test_oauth_device_code_is_shown_while_login_is_pending(monkeypatch, entry_point):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    finished = threading.Event()
    release = threading.Event()

    class Provider(UsageProvider):
        provider_id = "github_copilot"

        def fetch_usage(self):
            raise NotImplementedError

        def get_auth_status(self):
            return AuthStatus(True, "Connected")

        def start_oauth_login_with_device_code(self, on_device_code):
            on_device_code("ABCD-1234", "https://github.com/login/device")
            release.wait(5)
            finished.set()
            return True, "Connected"

    provider = Provider()
    registry = SimpleNamespace(get=lambda provider_id: provider)
    monkeypatch.setattr(QMessageBox, "information", lambda *args: None)

    if entry_point == "panel":
        controller = AIUsageTrayApp.__new__(AIUsageTrayApp)
        controller.registry = registry
        controller.panel = SimpleNamespace(set_refreshing=Mock())
        controller.coordinator = SimpleNamespace(refresh_provider=Mock())
        controller.tray = SimpleNamespace(showMessage=Mock())
        controller._oauth_signals = OAuthSignals()
        controller._oauth_signals.device_code.connect(controller._on_device_code)
        controller._oauth_signals.done.connect(controller._on_oauth_finished)
        controller._device_code_dialogs = {}
        start = controller._connect_oauth_from_panel
    else:
        monkeypatch.setattr(SettingsDialog, "_build_ui", lambda self: None)
        monkeypatch.setattr(SettingsDialog, "_apply_controls_to_config", lambda self: None)
        controller = SettingsDialog(SimpleNamespace(), registry, Mock())
        controller._provider_controls = {provider.provider_id: {"status_label": QLabel()}}
        start = controller._start_oauth

    try:
        start(provider.provider_id)
        wait_for(lambda: provider.provider_id in controller._device_code_dialogs)
        dialog = controller._device_code_dialogs[provider.provider_id]
        assert dialog.isVisible()
        assert "ABCD-1234" in dialog.text()
        assert "https://github.com/login/device" in dialog.text()
        assert not finished.is_set()
        release.set()
        wait_for(lambda: provider.provider_id not in controller._device_code_dialogs)
        assert not dialog.isVisible()
        if entry_point == "panel":
            controller.coordinator.refresh_provider.assert_called_once_with(provider.provider_id, force=True)
        else:
            controller.on_settings_saved.assert_called_once()
    finally:
        release.set()
        app.processEvents()