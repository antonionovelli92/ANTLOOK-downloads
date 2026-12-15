#!/usr/bin/env bash
set -euo pipefail
mkdir -p reports
adb install antlook.apk
adb install share-test.apk
python3 -u scripts/fixture.py files
