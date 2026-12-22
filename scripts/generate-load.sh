#!/usr/bin/env bash
# Sends a mix of requests to the demo app. Press Ctrl+C to stop.
BASE="${1:-http://localhost:8081}"
while true; do
  curl -s -o /dev/null "$BASE/"
  curl -s -o /dev/null "$BASE/work"
  curl -s -o /dev/null "$BASE/work"
  if (( RANDOM % 10 == 0 )); then curl -s -o /dev/null "$BASE/error"; fi
  if (( RANDOM % 20 == 0 )); then curl -s -o /dev/null "$BASE/slow"; fi
  sleep 0.5
done
