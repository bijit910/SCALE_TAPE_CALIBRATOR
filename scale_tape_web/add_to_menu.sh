#!/bin/bash
# Puts ScaleCalibrate with its icon into your Linux app menu:  ./add_to_menu.sh
# Run it again after moving this folder. Undo: delete the file it names.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
entry="${XDG_DATA_HOME:-$HOME/.local/share}/applications/ScaleCalibrate.desktop"
chmod +x "$here/ScaleCalibrate"
mkdir -p "$(dirname "$entry")"
cat > "$entry" <<EOF
[Desktop Entry]
Type=Application
Name=EMC Scale Tape Calibrator
Comment=Opens the scale calibrator's website with the camera
Exec="$here/ScaleCalibrate"
Icon=$here/icon/icon.png
StartupWMClass=Scalecalibrate
Categories=Utility;
EOF
echo "Added: $entry"
