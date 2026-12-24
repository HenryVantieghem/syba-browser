#!/bin/bash
# Make the published Mac download: notarized app, disk image, update archive and signed update feed.
# Usage: release-mac.sh <ardia checkout> <syba-chrome-extension> <watcher .app> <out dir>
# Needs SIGN_IDENTITY (Developer ID), NOTARY_KEY (.p8 file), NOTARY_KEY_ID, NOTARY_ISSUER and
# UPDATE_KEY (the Ed25519 private key whose public half is update_key in brand/brand.json).
# REUSE_APP=1 goes on with the signed app already in <out dir>.
# DOWNLOAD_BASE: where the files will be served; the default is the feed's own folder.
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
: "${SIGN_IDENTITY:?}" "${NOTARY_KEY:?}" "${NOTARY_KEY_ID:?}" "${NOTARY_ISSUER:?}" "${UPDATE_KEY:?}"
mkdir -p "$4"; out="$(cd "$4" && pwd)"
openssl="${OPENSSL:-/opt/homebrew/bin/openssl}"
setting() { awk -F= -v k="$1" '$1==k{print substr($0,length(k)+2)}' "$here/upstream.env"; }
brand() { python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]])' "$here/brand/brand.json" "$1"; }
die() { echo "release-mac.sh: $*" >&2; exit 1; }
name="$(brand app_name)"; version="$(setting SYBA_VERSION)"; build="$(setting SYBA_BUILD)"
base="${DOWNLOAD_BASE:-$(brand updates)}"; base="${base%/}"
stem="$out/SYBA-Browser-$version"; app="$out/$name.app"
[ "$("$openssl" pkey -in "$UPDATE_KEY" -pubout -outform DER | tail -c 32 | base64)" = "$(brand update_key)" ] \
  || die "UPDATE_KEY isn't the key the app trusts"

if [ -n "${REUSE_APP:-}" ]; then codesign --verify --deep --strict "$app"  # go on after a full disk or a lost connection
else "$here/scripts/package-mac.sh" "$1" "$2" "$out" "$3"; fi

notarize() {
  local answer
  answer="$(xcrun notarytool submit "$1" --key "$NOTARY_KEY" --key-id "$NOTARY_KEY_ID" --issuer "$NOTARY_ISSUER" --wait --timeout 1h --output-format json)"
  echo "$answer"
  grep -q '"status" *: *"Accepted"' <<<"$answer" || die "Apple didn't accept $(basename "$1"); ask: xcrun notarytool log <id>"
}
ditto -c -k --keepParent "$app" "$stem.zip"
notarize "$stem.zip"
xcrun stapler staple "$app"
rm "$stem.zip"

staging="$out/.dmg"; raw="$out/.raw.dmg"; mount="$out/.mount"
rm -rf "$staging" "$raw" "$mount"; mkdir "$staging" "$mount"
cp -Rc "$app" "$staging/"; ln -s /Applications "$staging/Applications"
cp "$app/Contents/Resources/AppIcon.icns" "$staging/.VolumeIcon.icns"
cp "$1/scripts/dmg/background.tiff" "$staging/.background.tiff"
python3 "$here/brand/dmg_layout.py" "$1/scripts/dmg/DS_Store" "$name" "$staging/.DS_Store"
hdiutil create -quiet -volname "$name" -srcfolder "$staging" -format UDRW -ov "$raw"
rm -rf "$staging"
hdiutil attach -quiet -nobrowse -noautoopen -mountpoint "$mount" "$raw"
SetFile -a C "$mount"  # shows the volume's own icon
hdiutil detach -quiet "$mount" || { sleep 5; hdiutil detach -quiet "$mount"; }
hdiutil convert -quiet "$raw" -format ULFO -ov -o "$stem.dmg"
rm -rf "$raw" "$mount"
ditto -c -k --keepParent "$app" "$stem.zip"  # after the image, so both never need room at once
codesign --force --timestamp --sign "$SIGN_IDENTITY" "$stem.dmg"
notarize "$stem.dmg"
xcrun stapler staple "$stem.dmg"
spctl --assess --type open --context context:primary-signature -v "$stem.dmg"
spctl --assess --type execute -v "$app"

signature="$("$openssl" pkeyutl -sign -rawin -inkey "$UPDATE_KEY" -in "$stem.zip" | base64 | tr -d '\n')"
cat > "$out/appcast.xml" <<XML
<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0" xmlns:sparkle="http://www.andymatuschak.org/xml-namespaces/sparkle">
  <channel>
    <title>$name</title>
    <item>
      <title>$version</title>
      <pubDate>$(LC_ALL=C date -u '+%a, %d %b %Y %H:%M:%S +0000')</pubDate>
      <sparkle:version>$build</sparkle:version>
      <sparkle:shortVersionString>$version</sparkle:shortVersionString>
      <sparkle:minimumSystemVersion>14.0</sparkle:minimumSystemVersion>
      <sparkle:hardwareRequirements>arm64</sparkle:hardwareRequirements>
      <enclosure url="$base/$(basename "$stem.zip")" length="$(stat -f %z "$stem.zip")" type="application/octet-stream" sparkle:edSignature="$signature"/>
    </item>
  </channel>
</rss>
XML
xmllint --noout "$out/appcast.xml"
(cd "$out" && shasum -a 256 "$(basename "$stem.dmg")" "$(basename "$stem.zip")" | tee SHA256SUMS)
echo "release-mac.sh: $(du -m "$stem.dmg" | cut -f1) MB disk image, $(du -m "$stem.zip" | cut -f1) MB update"
