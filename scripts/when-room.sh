#!/bin/bash
# Wait until the disk has room, then run a command. Usage: when-room.sh <GB needed> <command...>
set -euo pipefail
need="$1"; shift
until [ "$(df -k /System/Volumes/Data | awk 'NR==2{print $4}')" -gt $((need * 1024 * 1024)) ]; do sleep 20; done
exec "$@"
