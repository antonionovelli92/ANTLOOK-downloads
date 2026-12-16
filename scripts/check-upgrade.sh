#!/usr/bin/env bash
set -euo pipefail
mkdir -p reports
curl -fsSL --retry 3 https://github.com/antonionovelli92/ANTLOOK-downloads/releases/download/v1.10.0/ANTLOOK-1.10.0.apk -o previous.apk
echo 'eb0e65e4d9323b8f24595a04a3d4ed31cc91de579d8898cedced5c5748aad50c  previous.apk' | sha256sum --check
adb install previous.apk
python3 -u scripts/fixture.py upgrade
