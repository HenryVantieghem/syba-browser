#!/bin/bash
# Wait for a "Mac compile" run, then sign, notarize and put the Mac files on a draft GitHub release.
# Runs on the release Mac, where the keys are. Usage: release-when-compiled.sh <run id> <ardia checkout> <syba-chrome-extension> <watcher .app> <out dir>
# Needs what release-mac.sh needs, and gh signed in. Publishing the draft stays a separate step.
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"; run="$1"; tree="$2"; shield="$3"; watcher="$4"; mkdir -p "$5"; out="$(cd "$5" && pwd)"
version="$(awk -F= '$1=="SYBA_VERSION"{print $2}' "$here/upstream.env")"; tag="v$version"
cd "$here"
say() { echo "$(date '+%H:%M:%S') release-when-compiled.sh: $*"; }
built=""
until [ -n "$built" ]; do
  # Either image will do, so take the first one that is ready.
  built="$(gh run view "$run" --json jobs -q '[.jobs[]|select(.conclusion=="success")|.name|sub("Compile on ";"")][0] // ""' || true)"
  [ -n "$built" ] && break
  if [ "$(gh run view "$run" --json status -q .status || true)" = completed ]; then say "run $run finished without a binary"; exit 1; fi
  sleep 60
done
say "compiled on $built"
keep="$out/.compiled"; rm -rf "$keep/release"; mkdir -p "$keep"  # the blocklists downloaded beside it stay for a second try
gh run download "$run" --name "mac-binary-$built" --dir "$keep"
tar -C "$keep" -xzf "$keep/mac-binary.tar.gz"; rm "$keep/mac-binary.tar.gz"
(cd "$keep/release" && shasum -a 256 -c ../SHA256SUMS)
say "waiting for 2 GB of free disk"
CARGO_TARGET_DIR="$keep" "$here/scripts/when-room.sh" 2 "$here/scripts/release-mac.sh" "$tree" "$shield" "$watcher" "$out"
gh release view "$tag" >/dev/null 2>&1 || gh release create "$tag" --draft --title "SYBA Browser $version" --notes "Being prepared." --target "$(gh run view "$run" --json headSha -q .headSha)"
gh release upload "$tag" --clobber "$out/SYBA-Browser-$version.dmg" "$out/SYBA-Browser-$version.zip" "$out/appcast.xml" "$out/SHA256SUMS"
rm -rf "$keep"
say "the Mac files are on the draft release $tag"
