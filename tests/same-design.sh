#!/bin/bash
# SYBA Browser keeps Ardia's design: shared controls, colors, spacing, type, motion and layout are Ardia's files, unchanged.
# Usage: same-design.sh <branded ardia checkout>. The app icon's mark (winter_icon.rs) and the product's name may differ.
set -euo pipefail
tree="${1:?usage: same-design.sh <branded ardia checkout>}"
changed="$(git -C "$tree" diff -U0 HEAD -- crates/ardia-theme crates/ardia-ui/src/primitives crates/ardia-ui/src/sidebar \
  ':!crates/ardia-theme/src/winter_icon.rs' | grep '^[-+]' | grep -v '^---\|^+++' || true)"
old="$(sed -n 's/^-//p' <<<"$changed" | sed 's/ARDIA/SYBA/g; s/Ardia/SYBA/g; s/ardia/syba/g')"
new="$(sed -n 's/^+//p' <<<"$changed" | sed 's/ARDIA/SYBA/g; s/Ardia/SYBA/g; s/ardia/syba/g')"
if [ "$old" != "$new" ]; then
  echo "same-design.sh: the design differs from Ardia's:" >&2
  diff <(echo "$old") <(echo "$new") >&2 || true
  exit 1
fi
echo "same design as Ardia: $(git -C "$tree" ls-files crates/ardia-theme crates/ardia-ui/src/primitives crates/ardia-ui/src/sidebar | wc -l | tr -d ' ') files, only the name and the icon's mark differ"
