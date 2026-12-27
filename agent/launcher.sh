#!/bin/sh
# The agent command for SYBA Browser: Ardia's own command, unchanged, pointed at SYBA Browser's data folder.
# It sends no usage reports to the Ardia project.
self=$0
while [ -L "$self" ]; do
  link=$(readlink "$self")
  case $link in /*) self=$link ;; *) self=$(dirname "$self")/$link ;; esac
done
here=$(cd "$(dirname "$self")/.." && pwd -P)
if [ "${self##*/}" = syba ]; then
  case ${1:-} in
    check | safety) exec /usr/bin/osascript -l JavaScript "$here/core/syba.js" "$@" ;;
  esac
fi
export ARDIA_DATA_DIR="${ARDIA_DATA_DIR:-$HOME/Library/Application Support/io.syba.browser}"
export ARDIA_TELEMETRY=0
exec "$here/core/ardia" "$@"
