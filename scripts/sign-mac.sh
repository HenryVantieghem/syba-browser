#!/bin/bash
# Sign SYBA Browser.app from the inside out. Usage: sign-mac.sh <app> <ardia checkout>
# SIGN_IDENTITY: a Developer ID identity. Without it the app is signed ad hoc, for this Mac only, and
# without the hardened runtime, which refuses libraries that carry no team.
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
app="$(cd "$1" && pwd)"; tree="$(cd "$2" && pwd)"; c="$app/Contents"
identity="${SIGN_IDENTITY:-}"
bundle_id="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["bundle_id"])' "$here/brand/brand.json")"
signing="$tree/packages/ardiacore/scripts/signing"
fw="$c/Frameworks/Chromium Framework.framework"
die() { echo "sign-mac.sh: $*" >&2; exit 1; }
strict=(); loose=(); runtime=()
if [ -n "$identity" ]; then
  strict=(--options restrict,library,kill,runtime); loose=(--options restrict,kill,runtime); runtime=(--options runtime)
fi

sign() {
  local try
  for try in 1 2 3 4; do
    if [ -n "$identity" ]; then codesign --force --timestamp --sign "$identity" "$@" && return 0
    else codesign --force --sign - "$@" && return 0; fi
    sleep 4
  done
  die "couldn't sign ${*: -1}"
}
fwv="$(cd "$fw/Versions/Current" && pwd -P)"
rm -rf "$fw/_CodeSignature" "$fwv/_CodeSignature" "$c/_CodeSignature"
for lib in "$fwv"/Libraries/*.dylib; do sign "$lib"; done
for helper in "$fwv"/Helpers/*.app; do
  case "$(basename "$helper")" in
    *"Renderer).app") sign ${loose[@]+"${loose[@]}"} --entitlements "$signing/renderer.entitlements" "$helper" ;;
    *"GPU).app") sign ${loose[@]+"${loose[@]}"} --entitlements "$signing/gpu.entitlements" "$helper" ;;
    *) sign ${strict[@]+"${strict[@]}"} "$helper" ;;
  esac
done
for tool in chrome_crashpad_handler app_mode_loader web_app_shortcut_copier; do
  [ ! -e "$fwv/Helpers/$tool" ] || sign --identifier "$bundle_id.$tool" ${strict[@]+"${strict[@]}"} "$fwv/Helpers/$tool"
done
sign "$fw"
sp="$c/Frameworks/Sparkle.framework/Versions/B"
for part in "$sp"/XPCServices/*.xpc "$sp/Autoupdate" "$sp/Updater.app"; do
  [ ! -e "$part" ] || sign ${runtime[@]+"${runtime[@]}"} --preserve-metadata=entitlements "$part"
done
sign ${runtime[@]+"${runtime[@]}"} "$c/Frameworks/Sparkle.framework"
for shim in "$c"/Frameworks/*.dylib; do [ ! -e "$shim" ] || sign ${runtime[@]+"${runtime[@]}"} "$shim"; done
if [ -d "$c/Helpers/SYBA.app" ]; then
  sign ${runtime[@]+"${runtime[@]}"} --preserve-metadata=entitlements "$c/Helpers/SYBA.app"
fi
if [ -n "$identity" ]; then
  sign ${runtime[@]+"${runtime[@]}"} --entitlements "$here/scripts/SYBA.entitlements" "$app"
else
  sign --entitlements "$tree/crates/ardia-app/resources/Ardia.entitlements" "$app"
fi
codesign --verify --deep --strict "$app"
