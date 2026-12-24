#!/bin/bash
# Compile the branded checkout. Usage: build-mac-binary.sh <ardia checkout>
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
tree="$(cd "${1:?usage: build-mac-binary.sh <ardia checkout>}" && pwd)"
key="$(awk -F= '$1=="ENGINE_KEY"{print substr($2,1,12)}' "$here/../upstream.env")"
export PATH="$HOME/.cargo/bin:$PATH"
export CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$HOME/code/ardia-target}"
export CARGO_PROFILE_RELEASE_LTO=off CARGO_INCREMENTAL=0 MACOSX_DEPLOYMENT_TARGET=14.0
export CARGO_BUILD_JOBS="${CARGO_BUILD_JOBS:-3}"
export ARDIA_LINK_CHROMIUM_FRAMEWORK="$HOME/Library/Caches/ardia-engines/$key/Chromium Framework.framework/Chromium Framework"
[ -f "$ARDIA_LINK_CHROMIUM_FRAMEWORK" ] || { echo "engine $key isn't cached; run scripts/build-gpui-macos.sh --print-framework in the checkout" >&2; exit 1; }
cd "$tree"
exec "$here/with-disk-guard.sh" nice -n 10 cargo build --release --locked -p ardia-app --bin ardia
