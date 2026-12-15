#!/usr/bin/env bash
set -euo pipefail
mkdir -p reports
curl -fsSL --retry 3 https://github.com/antonionovelli92/ANTLOOK-downloads/releases/download/v1.6.0/ANTLOOK-1.6.0.apk -o previous.apk
echo '2758da2b53caec0cff6cc5b027750ab5bd3eef2c97740e6dd60dc1c30a8f2bdb  previous.apk' | sha256sum --check
adb install previous.apk
python3 -u scripts/fixture.py upgrade
