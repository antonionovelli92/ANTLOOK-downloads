#!/usr/bin/env bash
set -euo pipefail
mkdir -p reports
curl -fsSL --retry 3 https://github.com/antonionovelli92/ANTLOOK-downloads/releases/download/v1.9.1/ANTLOOK-1.9.1.apk -o previous.apk
echo '2d63163d8a60a1a33085f670beac8d638cb6223ba896acae0805ee76a1d3202e  previous.apk' | sha256sum --check
adb install previous.apk
python3 -u scripts/fixture.py upgrade
