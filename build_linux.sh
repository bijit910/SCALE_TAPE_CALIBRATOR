#!/bin/bash
# Builds dist/ScaleTapeCalibration. Needs only Docker:  ./build_linux.sh
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p dist
docker run --rm -i -v "$PWD":/project:ro -v "$PWD/dist":/out \
  python:3.12.16-bookworm bash -s <<EOF
set -e
mkdir /build && cd /build
cp /project/scale_tape_emc_UI.py /project/requirements.txt /project/scale_tape_web/icon/logo.png .
pip install -q --root-user-action=ignore -r requirements.txt \
  pyinstaller==6.22.3 pyinstaller-hooks-contrib==2026.11 </dev/null
pyinstaller --noconfirm --log-level ERROR --onefile --windowed \
  --add-data logo.png:scale_tape_web/icon --name ScaleTapeCalibration --hidden-import PIL._tkinter_finder scale_tape_emc_UI.py </dev/null
install -m 755 -o $(id -u) -g $(id -g) dist/ScaleTapeCalibration /out/
EOF
ls -lh dist/ScaleTapeCalibration
