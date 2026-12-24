#!/bin/bash
set -uo pipefail
floor_gb="${DISK_FLOOR_GB:-2}"
"$@" &
job=$!
trap 'kill -TERM "$job" 2>/dev/null; wait "$job"; exit 143' INT TERM
while kill -0 "$job" 2>/dev/null; do
  free_kb=$(df -k /System/Volumes/Data | awk 'NR==2{print $4}')
  if [ "$free_kb" -lt $((floor_gb * 1024 * 1024)) ]; then
    echo "with-disk-guard: only $((free_kb / 1024)) MB free, stopping the build" >&2
    pkill -TERM -P "$job" 2>/dev/null
    kill -TERM "$job" 2>/dev/null
    wait "$job"
    exit 75
  fi
  sleep 10
done
wait "$job"
