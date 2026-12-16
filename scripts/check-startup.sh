#!/usr/bin/env bash
set -euo pipefail
mkdir -p reports
curl -fsSL --retry 3 https://github.com/antonionovelli92/ANTLOOK-downloads/releases/download/v1.11.0/ANTLOOK-1.11.0.apk -o previous.apk
echo '4e4e78605a03def7ae251ab09ee8a7ed9c5185b46e51e0420f07eb29ca1f81dc  previous.apk' | sha256sum --check
adb install previous.apk | tee reports/previous-install.txt
adb install -r antlook.apk | tee reports/install.txt
adb shell dumpsys package it.antlook.app > reports/version.txt
grep -Fq 'versionName=1.12.0' reports/version.txt
adb shell cmd package resolve-activity --brief -a android.intent.action.VIEW -c android.intent.category.BROWSABLE -d 'msauth://it.antlook.app/kd%2BXSkXN%2FPu63ITpkj8uCXpBXXw%3D' | tee reports/redirect.txt
grep -Fq 'it.antlook.app/net.openid.appauth.RedirectUriReceiverActivity' reports/redirect.txt
activity=$(adb shell cmd package resolve-activity --brief it.antlook.app | tail -n 1 | tr -d '\r')
[[ "$activity" == */* ]]
trap 'adb shell wm size reset; adb shell wm density reset' EXIT
for scenario in phone:1248x1972:440 phone-landscape:1972x1248:440 expanded:2448x1848:440 expanded-portrait:1848x2448:440; do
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
  # The Android 36 emulator occasionally stalls its launcher after resizing.
  # Only wait for Pixel Launcher. A stall in the app under test must fail.
  if grep -Fq "Pixel Launcher isn't responding" "reports/$name-ui.xml"; then
    python3 - "$name" <<'PY'
import re, subprocess, sys, xml.etree.ElementTree as ET
root = ET.parse(f"reports/{sys.argv[1]}-ui.xml")
button = next(n for n in root.iter('node') if n.get('resource-id') == 'android:id/aerr_wait')
x,y,r,b = map(int,re.findall(r'\d+',button.get('bounds')))
subprocess.run(['adb','shell','input','tap',str((x+r)//2),str((y+b)//2)],check=True)
PY
    sleep 3
    adb shell uiautomator dump /sdcard/antlook-ui.xml
    adb pull /sdcard/antlook-ui.xml "reports/$name-ui.xml"
    adb shell screencap -p /sdcard/antlook-startup.png
    adb pull /sdcard/antlook-startup.png "reports/$name.png"
    adb logcat -d -b crash > "reports/$name-crash.txt"
  fi
  grep -q 'Status: ok' "reports/$name-launch.txt"
  if grep -Eq 'FATAL EXCEPTION|Fatal signal' "reports/$name-crash.txt"; then exit 1; fi
  grep -Eq 'ResumedActivity[:=].*it.antlook.app' "reports/$name-activities.txt"
  grep -q 'it.antlook.app' "reports/$name-ui.xml"
  python3 - "$name" <<'PY'
import re, subprocess, sys, time, xml.etree.ElementTree as ET
name = sys.argv[1]
root = ET.parse(f"reports/{name}-ui.xml")
button = None
for attempt in range(5):
    button = next((node for node in root.iter("node") if node.get("resource-id") == "onboarding_welcome_start_button"), None)
    frame = next(root.iter("node"))
    x0, y0, width, height = map(int, re.findall(r"\d+", frame.get("bounds")))
    if button is not None:
        _, top, _, bottom = map(int, re.findall(r"\d+", button.get("bounds")))
        if top > 0 and bottom < height * 0.9:
            break
        button = None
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
  if grep -Eq 'FATAL EXCEPTION|Fatal signal' "reports/$name-crash.txt"; then exit 1; fi
  grep -q 'AccountAutoDiscoveryContent' "reports/$name-account.xml"
  if [[ "$name" == phone || "$name" == expanded ]]; then
    python3 - "$name" <<'PY'
import re, subprocess, sys, time, xml.etree.ElementTree as ET
name = sys.argv[1]
def adb(*args):
    subprocess.run(["adb",*args],check=True)
def tap(root, key):
    node = next(n for n in root.iter("node") if n.get("resource-id") == key)
    left, top, right, bottom = map(int,re.findall(r"\d+",node.get("bounds")))
    adb("shell","input","tap",str((left+right)//2),str((top+bottom)//2))
root=ET.parse(f"reports/{name}-account.xml")
tap(root,"account_setup_email_address_input")
time.sleep(1)
adb("shell","input","text","antlook.test@hotmail.it")
time.sleep(1)
adb("shell","input","keyevent","KEYCODE_BACK")
time.sleep(1)
adb("shell","uiautomator","dump","/sdcard/input.xml")
adb("pull","/sdcard/input.xml",f"reports/{name}-input.xml")
form=ET.parse(f"reports/{name}-input.xml")
tap(form,"account_setup_next_button")
time.sleep(4)
adb("shell","uiautomator","dump","/sdcard/oauth.xml")
adb("pull","/sdcard/oauth.xml",f"reports/{name}-oauth.xml")
adb("shell","screencap","-p","/sdcard/oauth.png")
adb("pull","/sdcard/oauth.png",f"reports/{name}-oauth.png")
xml=open(f"reports/{name}-oauth.xml").read()
assert 'AccountOAuthContent' in xml or 'text="Sign in"' in xml, 'Missing Microsoft sign-in prompt'
assert 'text="Password"' not in xml
PY
    echo "$name: HOTMAIL.IT OAUTH PROMPT PASS" | tee -a reports/results.txt
  fi
  if [[ "$name" == expanded ]]; then
    # Change the active window without killing the app or re-entering the address.
    for entry in portrait:1848x2448 landscape:2448x1848; do
      IFS=: read -r pose size <<< "$entry"
      adb shell wm size "$size"
      sleep 5
      adb shell uiautomator dump /sdcard/rotated.xml
      adb pull /sdcard/rotated.xml "reports/rotate-$pose.xml"
      adb shell screencap -p /sdcard/rotated.png
      adb pull /sdcard/rotated.png "reports/rotate-$pose.png"
      adb logcat -d -b crash > "reports/rotate-$pose-crash.txt"
      if grep -Eq 'FATAL EXCEPTION|Fatal signal' "reports/rotate-$pose-crash.txt"; then exit 1; fi
      grep -Eq 'AccountOAuthContent|text="Sign in"' "reports/rotate-$pose.xml"
      echo "$pose: LIVE RESIZE OAUTH PROMPT PASS" | tee -a reports/results.txt
    done
  fi
  echo "$name: STARTUP AND ACCOUNT SCREEN PASS" | tee -a reports/results.txt
done

adb install vault-test.apk
for mode in save restore; do
  adb shell am force-stop it.antlook.testvault
  adb shell am instrument -w -e mode "$mode" it.antlook.testvault/com.fsck.k9.preferences.VaultCheck | tee "reports/keystore-$mode.txt"
  grep -Fq "ANDROID_KEYSTORE_PASS_$mode" "reports/keystore-$mode.txt"
  echo "Android Keystore $mode PASS" | tee -a reports/results.txt
done
adb uninstall it.antlook.testvault
