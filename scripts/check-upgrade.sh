#!/usr/bin/env bash
set -euo pipefail
mkdir -p reports
curl -fsSL --retry 3 https://github.com/antonionovelli92/ANTLOOK-downloads/releases/download/v1.9.0/ANTLOOK-1.9.0.apk -o previous.apk
echo 'e7b6eede0966f45864413336143bb8f012c502c90db817e576050c359ebf9dcc  previous.apk' | sha256sum --check
adb install previous.apk
python3 -u scripts/fixture.py upgrade
