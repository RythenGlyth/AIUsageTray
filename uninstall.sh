#!/usr/bin/env bash
set -euo pipefail

APP_DIR="${HOME}/.local/share/ai-usage-tray/app"
LAUNCHER_PATH="${HOME}/.local/bin/ai-usage-tray"
UNIT_PATH="${HOME}/.config/systemd/user/ai-usage-tray.service"
DESKTOP_PATH="${HOME}/.local/share/applications/ai-usage-tray.desktop"
ICON_PATH="${HOME}/.local/share/icons/hicolor/64x64/apps/ai-usage-tray.png"

systemctl --user disable --now ai-usage-tray.service 2>/dev/null || true
rm -f "${UNIT_PATH}" "${LAUNCHER_PATH}"
if [[ -f "${DESKTOP_PATH}" ]] && grep -qx 'X-AIUsageTray-Managed=true' "${DESKTOP_PATH}"; then
	rm -f "${DESKTOP_PATH}"
fi
rm -f "${ICON_PATH}"
rm -rf "${APP_DIR}"
systemctl --user daemon-reload || true

echo "[uninstall] AIUsageTray removed."
