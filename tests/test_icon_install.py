import os
from pathlib import Path
import shutil
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def install_environment(tmp_path):
    home = tmp_path / "home with spaces"
    home.mkdir()
    binaries = tmp_path / "bin"
    binaries.mkdir()
    for name in ("systemctl", "python3"):
        command = binaries / name
        command.write_text("#!/bin/sh\nexit 0\n")
        command.chmod(0o755)
    environment = os.environ.copy()
    environment["HOME"] = str(home)
    environment["PATH"] = str(binaries) + os.pathsep + environment.get("PATH", "")
    return home, environment


def run_script(name, environment):
    subprocess.run(["bash", str(ROOT / name)], env=environment, check=True, capture_output=True, text=True)


def test_install_and_uninstall_icon_and_launcher(install_environment):
    home, environment = install_environment
    desktop = home / ".local/share/applications/ai-usage-tray.desktop"
    icon = home / ".local/share/icons/hicolor/64x64/apps/ai-usage-tray.png"

    run_script("install.sh", environment)
    contents = desktop.read_text()
    assert f'Exec="{home}/.local/bin/ai-usage-tray"' in contents
    assert "Icon=ai-usage-tray\n" in contents
    assert icon.read_bytes() == (ROOT / "ai_usage_tray/assets/ai-usage-tray.png").read_bytes()
    validator = shutil.which("desktop-file-validate")
    if validator:
        subprocess.run([validator, str(desktop)], check=True, capture_output=True, text=True)

    run_script("uninstall.sh", environment)
    assert not desktop.exists()
    assert not icon.exists()


def test_unmanaged_desktop_entry_is_preserved(install_environment):
    home, environment = install_environment
    desktop = home / ".local/share/applications/ai-usage-tray.desktop"
    desktop.parent.mkdir(parents=True)
    desktop.write_text("[Desktop Entry]\nName=Custom launcher\n")

    run_script("install.sh", environment)
    run_script("uninstall.sh", environment)

    assert desktop.read_text() == "[Desktop Entry]\nName=Custom launcher\n"