#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="${HOME}/.local/share/ai-usage-tray/app"
BIN_DIR="${HOME}/.local/bin"
LAUNCHER_PATH="${BIN_DIR}/ai-usage-tray"
UNIT_DIR="${HOME}/.config/systemd/user"
UNIT_PATH="${UNIT_DIR}/ai-usage-tray.service"
DESKTOP_DIR="${HOME}/.local/share/applications"
DESKTOP_PATH="${DESKTOP_DIR}/ai-usage-tray.desktop"
ICON_DIR="${HOME}/.local/share/icons/hicolor/64x64/apps"
ICON_PATH="${ICON_DIR}/ai-usage-tray.png"

python3 - <<'PY' >/dev/null 2>&1 || {
import PyQt6  # noqa: F401
import keyring  # noqa: F401
import requests  # noqa: F401
import cryptography  # noqa: F401
import secretstorage  # noqa: F401
PY
    echo "[install] Missing required Python packages (PyQt6, keyring, requests, cryptography, secretstorage)." >&2
    exit 1
}

mkdir -p "${APP_DIR}" "${BIN_DIR}" "${UNIT_DIR}" "${DESKTOP_DIR}" "${ICON_DIR}"
rm -rf "${APP_DIR}/ai_usage_tray"
cp -r "${SCRIPT_DIR}/ai_usage_tray" "${APP_DIR}/ai_usage_tray"

cat > "${LAUNCHER_PATH}" <<EOF
#!/usr/bin/env bash
export PYTHONPATH="${APP_DIR}\${PYTHONPATH:+:\$PYTHONPATH}"
exec python3 -m ai_usage_tray "\$@"
EOF
chmod +x "${LAUNCHER_PATH}"

install -m 0644 "${SCRIPT_DIR}/ai_usage_tray/assets/ai-usage-tray.png" "${ICON_PATH}"
if [[ ! -e "${DESKTOP_PATH}" ]] || grep -qx 'X-AIUsageTray-Managed=true' "${DESKTOP_PATH}"; then
    desktop_exec="$(printf '%s' "${LAUNCHER_PATH}" | sed 's/\\/\\\\\\\\/g; s/"/\\\\"/g; s/\$/\\\\$/g; s/`/\\\\`/g; s/%/%%/g')"
    cat > "${DESKTOP_PATH}" <<EOF
[Desktop Entry]
Type=Application
Name=AIUsageTray
Comment=System tray monitor for AI usage limits
Exec="${desktop_exec}"
Icon=ai-usage-tray
Terminal=false
Categories=Utility;
StartupNotify=false
X-AIUsageTray-Managed=true
EOF
else
    echo "[install] Keeping existing desktop entry: ${DESKTOP_PATH}" >&2
fi

sed "s|@LAUNCHER_PATH@|${LAUNCHER_PATH}|g" \
    "${SCRIPT_DIR}/packaging/systemd/ai-usage-tray.service" > "${UNIT_PATH}"

systemctl --user daemon-reload
systemctl --user enable --now ai-usage-tray.service

echo "[install] AIUsageTray installed and started via systemd --user (ai-usage-tray.service)."
