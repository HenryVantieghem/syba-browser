#!/bin/bash
# SYBA Browser keeps Ardia's design: shared controls, colors, spacing, type, motion and layout are Ardia's files, unchanged.
# Usage: same-design.sh <branded ardia checkout>. The app icon's mark (winter_icon.rs), the product's name
# and the exact lines in syba-blue.txt may differ.
set -euo pipefail
tree="${1:?usage: same-design.sh <branded ardia checkout>}"
changed="$(git -C "$tree" diff -U0 HEAD -- crates/ardia-theme crates/ardia-ui/src/primitives crates/ardia-ui/src/sidebar \
  ':!crates/ardia-theme/src/winter_icon.rs' | grep '^[-+]' | grep -v '^---\|^+++' || true)"
blue="$(cd "$(dirname "$0")" && pwd)/syba-blue.txt"
if [ "$(grep -cxFf "$blue" <<<"$changed" || true)" != "$(wc -l <"$blue" | tr -d ' ')" ]; then
  echo "same-design.sh: SYBA's blue is missing or incomplete" >&2
  exit 1
fi
changed="$(grep -vxFf "$blue" <<<"$changed" || true)"
old="$(sed -n 's/^-//p' <<<"$changed" | sed 's/ARDIA/SYBA/g; s/Ardia/SYBA/g; s/ardia/syba/g')"
new="$(sed -n 's/^+//p' <<<"$changed" | sed 's/ARDIA/SYBA/g; s/Ardia/SYBA/g; s/ardia/syba/g')"
if [ "$old" != "$new" ]; then
  echo "same-design.sh: the design differs from Ardia's:" >&2
  diff <(echo "$old") <(echo "$new") >&2 || true
  exit 1
fi
echo "same design as Ardia: $(git -C "$tree" ls-files crates/ardia-theme crates/ardia-ui/src/primitives crates/ardia-ui/src/sidebar | wc -l | tr -d ' ') files, only the name, the icon's mark and SYBA's blue differ"
