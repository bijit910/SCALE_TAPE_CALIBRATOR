#!/bin/bash
# Builds the one-click apps ScaleCalibrate (Linux) and ScaleCalibrate.exe (Windows)
# into this folder. Needs only Docker:  ./build_apps.sh
set -euo pipefail
cd "$(dirname "$0")"

build() {    # image, python, name of the app
  # --noupx: compressed, python312.dll does not load on Windows
  docker run --rm -i -v "$PWD":/project:ro -v "$PWD":/out "$1" bash -s <<EOF
set -e
mkdir /build && cd /build
cp -r /project/open_website.py /project/find_calibrator.py /project/icon .
$2 -m pip install -q pyinstaller==6.22.3 pyinstaller-hooks-contrib==2026.11 </dev/null
$2 -m PyInstaller --noconfirm --log-level ERROR --onefile --windowed --noupx \
  --icon icon/icon.ico --add-data icon/icon.png:icon --add-data icon/logo.png:icon \
  --name ScaleCalibrate open_website.py </dev/null
install -m 755 -o $(id -u) -g $(id -g) dist/$3 /out/
EOF
}

build python:3.12.16-bookworm python ScaleCalibrate & linux=$!
build tobix/pywine:3.12 "xvfb-run -a wine python" ScaleCalibrate.exe & windows=$!
wait $linux; wait $windows
ls -lh ScaleCalibrate ScaleCalibrate.exe
