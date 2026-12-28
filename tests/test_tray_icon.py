from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication, QWidget

from ai_usage_tray.ui import tray


@pytest.fixture(scope="module")
def app():
    application = QApplication.instance() or QApplication([])
    yield application


def test_fallback_icon_loads(app):
    icon = tray.build_fallback_icon()
    assert not icon.isNull()
    assert not icon.pixmap(64, 64).isNull()


def test_initial_tray_and_panel_icons_match(app, monkeypatch):
    panel = Mock()
    tray_icon = Mock()
    coordinator = Mock()
    monkeypatch.setattr(tray, "UsagePopupPanel", Mock(return_value=panel))
    monkeypatch.setattr(tray, "QSystemTrayIcon", Mock(return_value=tray_icon))
    monkeypatch.setattr(tray, "RefreshCoordinator", Mock(return_value=coordinator))

    controller = tray.AIUsageTrayApp(app, Mock(), Mock(), Mock())

    tray_value = tray_icon.setIcon.call_args.args[0]
    panel_value = panel.setWindowIcon.call_args.args[0]
    assert not tray_value.isNull()
    assert tray_value.cacheKey() == panel_value.cacheKey()
    assert controller.panel is panel


@pytest.mark.parametrize("fraction", [None, 0.1, 0.8])
def test_summary_updates_tray_and_hidden_window(app, fraction):
    controller = tray.AIUsageTrayApp.__new__(tray.AIUsageTrayApp)
    controller.app = app
    controller.panel = QWidget()
    controller.tray = Mock()
    controller.coordinator = SimpleNamespace(latest_snapshots=lambda: {})
    controller.registry = SimpleNamespace(all=lambda: [])
    controller._resolve_tray_fraction = Mock(return_value=fraction)

    controller._update_tray_summary()
    icon = controller.tray.setIcon.call_args.args[0]
    assert not icon.isNull()
    assert controller.panel.windowIcon().cacheKey() == icon.cacheKey()
    controller.panel.show()
    app.processEvents()
    assert controller.panel.windowIcon().cacheKey() == icon.cacheKey()
    controller.panel.close()


def test_null_gauge_uses_application_fallback(app, monkeypatch):
    previous_icon = app.windowIcon()
    fallback = tray.build_fallback_icon()
    app.setWindowIcon(fallback)
    controller = tray.AIUsageTrayApp.__new__(tray.AIUsageTrayApp)
    controller.app = app
    controller.panel = QWidget()
    controller.tray = Mock()
    monkeypatch.setattr(tray, "build_tray_icon", lambda fraction: QIcon())

    try:
        controller._set_usage_icon(0.5)
        assert controller.tray.setIcon.call_args.args[0].cacheKey() == fallback.cacheKey()
        assert controller.panel.windowIcon().cacheKey() == fallback.cacheKey()
    finally:
        app.setWindowIcon(previous_icon)


def test_settings_refreshes_icon_summary():
    controller = tray.AIUsageTrayApp.__new__(tray.AIUsageTrayApp)
    controller.panel = Mock()
    controller.coordinator = Mock()
    controller._update_tray_summary = Mock()

    controller._on_settings_saved()

    controller._update_tray_summary.assert_called_once_with()