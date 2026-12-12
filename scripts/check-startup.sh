#!/usr/bin/env bash
set -euo pipefail
mkdir -p reports
adb install -r antlook.apk | tee reports/install.txt
activity=$(adb shell cmd package resolve-activity --brief it.antlook.app | tail -n 1 | tr -d '\r')
[[ "$activity" == */* ]]
trap 'adb shell wm size reset; adb shell wm density reset' EXIT
for scenario in phone:1080x2340:420 phone-landscape:2340x1080:420 expanded:2160x1856:420 expanded-portrait:1856x2160:420; do
  IFS=: read -r name size density <<< "$scenario"
  adb shell am force-stop it.antlook.app
  adb shell wm size "$size"
  adb shell wm density "$density"
  adb shell cmd uimode night "$([[ "$name" == expanded* ]] && echo yes || echo no)"
  adb logcat -c
  adb shell am start -W -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -n "$activity" | tee "reports/$name-launch.txt"
  sleep 10
  adb logcat -d -b crash > "reports/$name-crash.txt"
  adb shell dumpsys activity activities > "reports/$name-activities.txt"
  adb shell screencap -p /sdcard/antlook-startup.png
  adb pull /sdcard/antlook-startup.png "reports/$name.png"
  adb shell uiautomator dump /sdcard/antlook-ui.xml
  adb pull /sdcard/antlook-ui.xml "reports/$name-ui.xml"
  grep -q 'Status: ok' "reports/$name-launch.txt"
  ! grep -Eq 'FATAL EXCEPTION|Fatal signal' "reports/$name-crash.txt"
  grep -Eq 'mResumedActivity:.*it.antlook.app' "reports/$name-activities.txt"
  grep -q 'it.antlook.app' "reports/$name-ui.xml"
  echo "$name: PASS" | tee -a reports/results.txt
done
