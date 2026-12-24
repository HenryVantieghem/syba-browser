#!/bin/bash
# Start a hidden test copy with its own throwaway profile. Usage: run-hidden.sh <app> <profile dir> [port] [args...]
# Prints the process id. Stop it with: kill <pid>
set -euo pipefail
app="$(cd "$1" && pwd)"; mkdir -p "$2"; data="$(cd "$2" && pwd)"; port="${3:-9377}"; shift 3 || shift 2
open -g -n --env ARDIA_BACKGROUND=1 --env ARDIA_DATA_DIR="$data" --env ARDIA_TEST_INPUT=1 --env ARDIA_LOG=info ${TAP:+--env ARDIA_FRAME_TAP="$TAP"} \
  --stdout "$data/out.log" --stderr "$data/err.log" "$app" --args --remote-debugging-port "$port" "$@"
for _ in $(seq 1 40); do
  curl -fs "http://127.0.0.1:$port/json/version" >/dev/null 2>&1 && break
  sleep 0.5
done
pgrep -f "^$app/Contents/MacOS/.*--remote-debugging-port $port" | head -1
