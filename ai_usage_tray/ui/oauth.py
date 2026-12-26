from __future__ import annotations

from PyQt6.QtCore import QObject, Qt, pyqtSignal
from PyQt6.QtWidgets import QMessageBox


class OAuthSignals(QObject):
    device_code = pyqtSignal(str, str, str)
    done = pyqtSignal(str, bool, str)


def show_device_code(code: str, verification_uri: str) -> QMessageBox:
    dialog = QMessageBox()
    dialog.setWindowTitle("GitHub Device Authorization")
    dialog.setTextFormat(Qt.TextFormat.PlainText)
    dialog.setText(f"Enter this code at {verification_uri}:\n\n{code}")
    dialog.setTextInteractionFlags(
        Qt.TextInteractionFlag.TextSelectableByMouse | Qt.TextInteractionFlag.TextSelectableByKeyboard
    )
    dialog.setStandardButtons(QMessageBox.StandardButton.Ok)
    dialog.setModal(False)
    dialog.show()
    dialog.raise_()
    dialog.activateWindow()
    return dialog