# Read-only hardware & symbol probe for DJI Goggles N3 (zv300) once ADB is connected.
# Never writes /system and never runs DJI self-test scripts.
$ErrorActionPreference = "Continue"
$env:PATH = "d:\android-env\sdk\platform-tools;$env:PATH"

Write-Host "=== 1. ADB Device ===" -ForegroundColor Cyan
adb devices

Write-Host "`n=== 2. Build & Kernel ===" -ForegroundColor Cyan
@'
echo "ro.dji.build.version=$(getprop ro.dji.build.version)"
echo "ro.build.display.id=$(getprop ro.build.display.id)"
echo "ro.product.device=$(getprop ro.product.device)"
echo "uname=$(uname -a)"
echo "selinux=$(getenforce 2>/dev/null || echo unknown)"
'@ | adb shell

Write-Host "`n=== 3. Mounts & /cache/upgrade_test ===" -ForegroundColor Cyan
@'
mount | grep -E ' (/vendor|/data|/cache) '
df -h /vendor /data /cache 2>/dev/null
ls -la /cache/upgrade_test 2>/dev/null
'@ | adb shell

Write-Host "`n=== 4. Input Devices ===" -ForegroundColor Cyan
@'
cat /proc/bus/input/devices
'@ | adb shell

Write-Host "`n=== 5. dji_glasses & libapp_util Key Symbols ===" -ForegroundColor Cyan
@'
for sym in MxBindableAbstractMenu_Reload EwNewStringUtf8 EwNewStringAnsi buzzer_play duss_hal_display_push_frame; do
  hit=$(strings /system/bin/dji_glasses /system/lib64/libapp_util.so /system/lib64/libew_gls.so 2>/dev/null | grep -m1 "^${sym}$")
  echo "$sym => ${hit:-NOT_FOUND}"
done
'@ | adb shell
