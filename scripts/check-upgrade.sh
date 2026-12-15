#!/usr/bin/env bash
set -euo pipefail
mkdir -p reports
curl -fsSL --retry 3 https://github.com/antonionovelli92/ANTLOOK-downloads/releases/download/v1.8.0/ANTLOOK-1.8.0.apk -o previous.apk
echo 'b2864915a184bbf13d13ac85941d9d67201244a75742eb32f05bad5ab53c08e0  previous.apk' | sha256sum --check
adb install previous.apk
python3 -u scripts/fixture.py upgrade
