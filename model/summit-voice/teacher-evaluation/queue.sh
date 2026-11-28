#!/bin/sh
# Run teacher evaluations one after another (this account runs one job at a time).
# Usage: sh queue.sh <dataset-id> <wait-for-id or -> <run-dir> [<run-dir> ...]
set -u
DS="$1"; WAIT="$2"; shift 2
wait_for() {
  while :; do
    s=$(distil teacher-evaluation status --output json "$1" 2>/dev/null | jq -r '.status // empty')
    case "$s" in JOB_SUCCESS|JOB_FAILURE|JOB_CANCELLED) echo "$1 $s"; return;; esac
    sleep 20
  done
}
[ "$WAIT" != "-" ] && wait_for "$WAIT"
for d in "$@"; do
  id=$(distil teacher-evaluation create-from-dataset --output json --config "$d/input/config.yaml" \
    --job-description "$d/input/job_description.json" "$DS" | jq -r '.id // .error')
  echo "$d submitted: $id"
  echo "$id" > "$d/id.txt"
  case "$id" in *-*-*-*-*) wait_for "$id";; *) exit 1;; esac
done
