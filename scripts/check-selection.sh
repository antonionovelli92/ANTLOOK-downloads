#!/usr/bin/env bash
set -euo pipefail
mkdir -p reports
adb install antlook.apk
python3 -u scripts/fixture.py selection
