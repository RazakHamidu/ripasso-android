#!/bin/bash
# The tests of .github/workflows/device.yml, on the Android adb sees:
# ripasso_device.sh <folder of the test-apk artifact>
# Writes screenshots, logs and results to out/. Removes an installed Ripasso.
set -uo pipefail
APKS=$1
APP=io.github.razakhamidu.ripasso
ACTIVITY=$APP/io.ankidesk.kioku.KiokuActivity
DOCS=/sdcard/Android/data/$APP/files
TOOLS=$(cd "$(dirname "$0")" && pwd)
OUT=out
mkdir -p "$OUT"
TEST=$(find "$APKS" -name 'Ripasso-test.apk' | head -1)
RELEASE=$(find "$APKS" -name 'Ripasso-Android-*.apk' | head -1)
status=0
shot() { adb exec-out screencap -p > "$OUT/$1.png"; }
version() { adb shell dumpsys package $APP | grep -m1 -o 'versionCode=[0-9]*'; }

adb shell getprop ro.product.cpu.abilist
# root reads the app's folder, which other users can't
adb root; sleep 3; adb wait-for-device; adb shell id -un
adb uninstall $APP > /dev/null 2>&1
adb install "$TEST" || exit 1
adb logcat -c
( for i in $(seq 1 40); do sleep 5; shot "test-$(printf %02d "$i")"; done ) &
shots=$!
KIOKU_FLAVOR=ripasso READY_TIMEOUT=240 python3 "$TOOLS/ripasso_apptest.py" first | tee "$OUT/first.txt"
if [ "${PIPESTATUS[0]}" != 0 ]; then
  status=1  # where the app is, if it hangs
  adb shell "debuggerd -b \$(pidof $APP); debuggerd -j \$(pidof $APP)" > "$OUT/stacks.txt" 2>&1
fi
kill $shots 2> /dev/null
adb pull $DOCS/kioku.log "$OUT/first.log" > /dev/null 2>&1
adb pull $DOCS/kioku-stalls.txt "$OUT/stalls.txt" > /dev/null 2>&1
adb logcat -d > "$OUT/first.logcat"
grep -E 'FATAL EXCEPTION|Fatal signal|AndroidRuntime' "$OUT/first.logcat" | head -20

echo "== reminders: in the background, then with the app closed (set by t_leave)"
said() { adb shell dumpsys notification --noredact | grep -c "$1"; }
waiting() { adb shell dumpsys alarm | grep -c "io.ankidesk.kioku.REMINDER"; }
adb shell input keyevent KEYCODE_HOME
left=
for i in $(seq 1 40); do
  if [ -z "$left" ] && adb logcat -d | grep -q "Activity stop timeout.*$APP"; then
    left=stuck  # where, before Android ends it
    echo "!! the app got stuck leaving the screen"
    pid=$(adb shell pidof $APP | tr -d '\r')
    adb shell "debuggerd -b $pid" > "$OUT/stacks-background.txt" 2>&1
    adb shell "debuggerd -j $pid" > "$OUT/java-background.txt" 2>&1
  fi
  [ "$(said "Prova in secondo piano")" != 0 ] && break; sleep 3
done
if [ "$(said "Prova in secondo piano")" != 0 ]; then echo "  PASS  shown in the background, after $((i * 3)) s"
else
  echo "  FAIL  no notification with the app in the background"; status=1
  adb shell dumpsys alarm | grep -B2 -A8 "io.ankidesk.kioku.REMINDER" > "$OUT/alarms-background.txt"
  adb logcat -d > "$OUT/background.logcat"
fi
for _ in $(seq 1 10); do  # Android refuses while the app is still leaving the screen
  sleep 2; adb shell am kill $APP; sleep 1
  adb shell pidof $APP > /dev/null || break
done
adb shell pidof $APP > /dev/null && { echo "!! the app is still running"; status=1; }
adb shell dumpsys alarm | grep -B2 -A8 "io.ankidesk.kioku.REMINDER" > "$OUT/alarms.txt"
# Android 12+ may deliver an alarm that is not exact up to 10 minutes late
for i in $(seq 1 220); do [ "$(said "Prova ad app chiusa")" != 0 ] && break; sleep 3; done
adb logcat -d > "$OUT/reminder.logcat"
if [ "$(said "Prova ad app chiusa")" != 0 ]; then echo "  PASS  shown while closed, after $((i * 3)) s"
else echo "  FAIL  no notification with the app closed"; status=1; fi
adb shell cmd statusbar expand-notifications; sleep 2; shot notification; adb shell cmd statusbar collapse
[ "$(waiting)" != 0 ] && echo "  PASS  the next one is set" || { echo "  FAIL  no alarm for the next one"; status=1; }
adb shell am kill $APP

echo "== update: the APK of the release over the test build"
before=$(version)
rm -rf "$OUT/before" "$OUT/after"
adb shell "ls -la $DOCS $DOCS/Anki2"
adb pull $DOCS/ "$OUT/before" | tail -2
adb install -r "$RELEASE" || status=1
echo "$before -> $(version)"
sleep 5
[ "$(waiting)" != 0 ] && echo "  PASS  reminders set again after the update" || { echo "  FAIL  the update lost the reminders"; status=1; }
adb logcat -c
adb shell am start -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -n $ACTIVITY > /dev/null
sleep 45
shot release
adb shell pidof $APP > /dev/null || { echo "!! the released app is not running"; status=1; }
adb logcat -d > "$OUT/release.logcat"
adb shell am force-stop $APP
adb pull $DOCS/ "$OUT/after" | tail -2
cp "$OUT/after/kioku.log" "$OUT/release.log" 2> /dev/null
python3 "$TOOLS/ripasso_kept.py" "$OUT/before" "$OUT/after" || status=1
rm -rf "$OUT/before" "$OUT/after"
exit $status
