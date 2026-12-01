#!/usr/bin/env bash
# Standalone installer for Xattendo Desktop Widget.
# Usage:
#   curl -fsSL https://raw.githubusercontent.com/ael-biss/xattendo-widget/main/install.sh | bash
# Or override the release download URL:
#   XATTENDO_BUNDLE_URL="https://..." bash install.sh

set -euo pipefail

BUNDLE_URL="${XATTENDO_BUNDLE_URL:-https://github.com/ael-biss/xattendo-widget/releases/latest/download/xattendo-widget.pyz}"
BIN_DIR="$HOME/.local/bin"
BIN_PATH="$BIN_DIR/xattendo-widget"
AUTOSTART_DIR="$HOME/.config/autostart"
AUTOSTART_FILE="$AUTOSTART_DIR/xattendo-desktop-widget.desktop"
APP_DIR="$HOME/.local/share/applications"
DESKTOP_FILE="$APP_DIR/xattendo-desktop-widget.desktop"
ASSETS_DIR="$HOME/.local/share/xattendo-widget/assets"
ICON_PATH="$ASSETS_DIR/xattendo.svg"

echo "Installing Xattendo Desktop Widget..."
mkdir -p "$BIN_DIR" "$AUTOSTART_DIR" "$APP_DIR" "$ASSETS_DIR"

TMP_FILE="${BIN_PATH}.tmp"
curl -fsSL "$BUNDLE_URL" -o "$TMP_FILE"
chmod +x "$TMP_FILE"
mv -f "$TMP_FILE" "$BIN_PATH"

python3 - "$BIN_PATH" "$ICON_PATH" <<'PYEOF' 2>/dev/null || true
import sys, zipfile
bundle_path, icon_path = sys.argv[1], sys.argv[2]
with zipfile.ZipFile(bundle_path, 'r') as zf:
    with zf.open('assets/xattendo.svg') as src, open(icon_path, 'wb') as dst:
        dst.write(src.read())
PYEOF

EXEC_CMD="${BIN_PATH//%/%%}"
_exec_re='[[:space:]"'\''\\><~|&;$*?#()`]'
if [[ -z "$EXEC_CMD" || "$EXEC_CMD" =~ $_exec_re ]]; then
    EXEC_CMD="${EXEC_CMD//\\/\\\\}"
    EXEC_CMD="${EXEC_CMD//\"/\\\"}"
    EXEC_CMD="${EXEC_CMD//\$/\\\$}"
    EXEC_CMD="${EXEC_CMD//\`/\\\`}"
    EXEC_CMD="\"$EXEC_CMD\""
fi

cat > "$AUTOSTART_FILE" <<EOF
[Desktop Entry]
Type=Application
Name=Xattendo Desktop Widget
Comment=1337 Campus Attendance & Lock Time Widget
Exec=$EXEC_CMD
Terminal=false
X-GNOME-Autostart-enabled=true
EOF

DESKTOP_TMP="${DESKTOP_FILE}.tmp"
cat > "$DESKTOP_TMP" <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=Xattendo Desktop Widget
Name[fr]=Xattendo Desktop Widget
Name[ar]=ودجت حضور إكس-أتندو
GenericName=Attendance & Logtime Widget
GenericName[fr]=Widget de présence et de logtime
GenericName[ar]=ودجت الحضور وساعات التواجد
Comment=1337 Campus Attendance & 42 Logtime Desktop Widget
Comment[fr]=Widget de suivi de présence 1337 et de logtime 42
Comment[ar]=ودجت سطح المكتب لتتبع حضور 1337 وساعات 42
Exec=$EXEC_CMD
Icon=$ICON_PATH
Terminal=false
Categories=Utility;Clock;
Keywords=xattendo;attendo;logtime;42;1337;attendance;clock;timer;widget;
StartupNotify=false
EOF
chmod 644 "$DESKTOP_TMP"
mv -f "$DESKTOP_TMP" "$DESKTOP_FILE"

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$APP_DIR" >/dev/null 2>&1 || true
fi

pkill -f "[x]attendo-widget" 2>/dev/null || true
nohup "$BIN_PATH" >/dev/null 2>&1 </dev/null &

echo "✔ Installed to $BIN_PATH"
echo "✔ Autostart enabled at $AUTOSTART_FILE"
echo "✔ App launcher added at $DESKTOP_FILE"
echo "✔ Widget is running!"
