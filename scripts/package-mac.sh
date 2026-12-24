#!/bin/bash
# Turn the compiled binary into SYBA Browser.app.
# Usage: package-mac.sh <ardia checkout> <syba-chrome-extension> <out dir> [<watcher .app>]
# SIGN_IDENTITY signs for release (hardened runtime, timestamp). Without it the app is signed ad hoc,
# for this Mac only, as io.syba.browser.dev, which is the only id that accepts test settings.
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
tree="$(cd "$1" && pwd)"; shield_src="$(cd "$2" && pwd)"; mkdir -p "$3"; out="$(cd "$3" && pwd)"; watcher="${4:-}"
identity="${SIGN_IDENTITY:-}"
export CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$HOME/code/ardia-target}"
setting() { awk -F= -v k="$1" '$1==k{print substr($0,length(k)+2)}' "$here/upstream.env"; }
brand() { python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]])' "$here/brand/brand.json" "$1"; }
die() { echo "package-mac.sh: $*" >&2; exit 1; }
name="$(brand app_name)"; short="$(brand name)"; bundle_id="$(brand bundle_id)"
version="$(setting SYBA_VERSION)"; build="$(setting SYBA_BUILD)"; key="$(setting ENGINE_KEY | cut -c1-12)"
engine="$HOME/Library/Caches/ardia-engines/$key/Chromium Framework.framework"

staged="$out/.staged"; rm -rf "$staged"
ARDIA_DEFER_SIGNING=1 "$tree/scripts/build-gpui-macos.sh" --release --brand release --skip-build --framework "$engine" --out "$staged"
app="$out/$name.app"; rm -rf "$app"; mv "$staged/Ardia.app" "$app"; rm -rf "$staged"
c="$app/Contents"; res="$c/Resources"
for need in Extensions/ublock/manifest.json ContentRules/rulesets.json HSTS; do
  [ -e "$res/$need" ] || die "the app has no $need; the download failed"
done

mv "$c/MacOS/ardia" "$c/MacOS/$short"
strip "$c/MacOS/$short" 2>/dev/null || true
if ! grep -q "@executable_path/../Frameworks" <<<"$(otool -l "$c/MacOS/$short")"; then
  install_name_tool -add_rpath "@executable_path/../Frameworks" "$c/MacOS/$short"
fi

fw="$c/Frameworks/Chromium Framework.framework"
python3 "$here/brand/patch_engine.py" "$fw"
python3 "$here/shield/blocklists.py" "$res/Extensions/ublock"
python3 "$here/shield/bundle.py" "$shield_src" "$res/Extensions/syba-shield"
if [ -n "$watcher" ]; then mkdir -p "$c/Helpers"; ditto "$watcher" "$c/Helpers/SYBA.app"; fi
mkdir -p "$res/Licenses"; cp "$tree"/LICENSE* "$tree/NOTICE" "$here/NOTICE" "$res/Licenses/" 2>/dev/null || die "the licence files are missing"
sparkle="$("$tree/scripts/release/sparkle.sh")"; ditto "$sparkle/Sparkle.framework" "$c/Frameworks/Sparkle.framework"

python3 - "$c/Info.plist" "$tree/crates/ardia-app/resources/release/Info.plist" "$name" "$short" "$version" "$build" \
  "$([ -n "$identity" ] && echo "$bundle_id" || echo "$bundle_id.dev")" <<'PY'
import plistlib, sys
target, release, name, short, version, build, bundle = sys.argv[1:]
info = plistlib.load(open(target, "rb"))
info.update(plistlib.load(open(release, "rb")))
info.update(CFBundleIdentifier=bundle, CFBundleExecutable=short, CFBundleName=name, CFBundleDisplayName=name,
            CFBundleShortVersionString=version, CFBundleVersion=build, LSMinimumSystemVersion="14.0",
            ACUpdateChannel="stable", ArdiaMacApp="gpui")
if bundle.endswith(".dev"):
    info["SUEnableAutomaticChecks"] = info["SUAutomaticallyUpdate"] = False
plistlib.dump(info, open(target, "wb"))
PY

"$here/scripts/sign-mac.sh" "$app" "$tree"
left="$(grep -rlI "ardia\.dev/appcast\|com\.ardia\.browser" "$c/Info.plist" "$fw"/Versions/Current/Helpers/*/Contents/Info.plist || true)"
[ -z "$left" ] || die "still Ardia's: $left"
echo "package-mac.sh: $app ($(du -sh "$app" | cut -f1)), $(plutil -extract CFBundleIdentifier raw "$c/Info.plist") $version ($build)"
