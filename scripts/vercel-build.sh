#!/usr/bin/env bash
# Vercel build: Vercel's build image has no Flutter, so fetch the same version we develop
# with, then build the web app into app/build/web (vercel.json's outputDirectory).
set -euo pipefail

FLUTTER_VERSION="3.47.7"
FLUTTER_DIR="${HOME}/flutter"

if [ ! -x "${FLUTTER_DIR}/bin/flutter" ]; then
  git clone --depth 1 --branch "${FLUTTER_VERSION}" https://github.com/flutter/flutter.git "${FLUTTER_DIR}"
fi
export PATH="${FLUTTER_DIR}/bin:${PATH}"

flutter --disable-analytics >/dev/null 2>&1 || true
flutter config --enable-web >/dev/null
cd app
flutter pub get
flutter build web --release
