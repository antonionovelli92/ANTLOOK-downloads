#!/usr/bin/env bash
set -euo pipefail
mkdir -p reports
curl -fsSL --retry 3 https://github.com/antonionovelli92/ANTLOOK-downloads/releases/download/v1.7.0/ANTLOOK-1.7.0.apk -o previous.apk
echo '8f2e831d52a780878e1e180c76e97e41aec8a78982f0c940ef84897aa62578b6  previous.apk' | sha256sum --check
adb install previous.apk
python3 -u scripts/fixture.py upgrade
