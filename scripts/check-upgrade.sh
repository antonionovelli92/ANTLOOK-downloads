#!/usr/bin/env bash
set -euo pipefail
mkdir -p reports
curl -fsSL --retry 3 https://github.com/antonionovelli92/ANTLOOK-downloads/releases/download/v1.11.0/ANTLOOK-1.11.0.apk -o previous.apk
echo '4e4e78605a03def7ae251ab09ee8a7ed9c5185b46e51e0420f07eb29ca1f81dc  previous.apk' | sha256sum --check
adb install previous.apk
python3 -u scripts/fixture.py upgrade
