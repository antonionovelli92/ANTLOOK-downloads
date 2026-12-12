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
  grep -Eq 'ResumedActivity[:=].*it.antlook.app' "reports/$name-activities.txt"
  grep -q 'it.antlook.app' "reports/$name-ui.xml"
  python3 - "$name" <<'PY'
import re, subprocess, sys, time, xml.etree.ElementTree as ET
name = sys.argv[1]
root = ET.parse(f"reports/{name}-ui.xml")
button = None
for attempt in range(5):
    button = next((node for node in root.iter("node") if node.get("resource-id") == "onboarding_welcome_start_button"), None)
    if button is not None:
        break
    frame = next(root.iter("node"))
    x0, y0, width, height = map(int, re.findall(r"\d+", frame.get("bounds")))
    subprocess.run(["adb", "shell", "input", "swipe", str(width//2), str(height*4//5), str(width//2), str(height//5), "500"], check=True)
    time.sleep(1)
    subprocess.run(["adb", "shell", "uiautomator", "dump", "/sdcard/antlook-ui.xml"], check=True)
    subprocess.run(["adb", "pull", "/sdcard/antlook-ui.xml", f"reports/{name}-ui.xml"], check=True)
    root = ET.parse(f"reports/{name}-ui.xml")
assert button is not None, "Start button remains unreachable after scrolling"
x1, y1, x2, y2 = map(int, re.findall(r"\d+", button.get("bounds")))
assert x2 > x1 and y2 > y1, "Start button is not visible"
subprocess.run(["adb", "shell", "input", "tap", str((x1+x2)//2), str((y1+y2)//2)], check=True)
PY
  sleep 5
  adb shell uiautomator dump /sdcard/antlook-account.xml
  adb pull /sdcard/antlook-account.xml "reports/$name-account.xml"
  adb shell screencap -p /sdcard/antlook-account.png
  adb pull /sdcard/antlook-account.png "reports/$name-account.png"
  adb logcat -d -b crash > "reports/$name-crash.txt"
  ! grep -Eq 'FATAL EXCEPTION|Fatal signal' "reports/$name-crash.txt"
  grep -q 'AccountAutoDiscoveryContent' "reports/$name-account.xml"
  echo "$name: STARTUP AND ACCOUNT SCREEN PASS" | tee -a reports/results.txt
done
