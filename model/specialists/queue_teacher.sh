#!/bin/sh
# Run teacher evaluations one after another on one distil account (an account runs one job at a time).
# Usage: sh model/specialists/queue_teacher.sh [profile] <name>:<run> [<name>:<run> ...]
#   e.g. sh model/specialists/queue_teacher.sh - router:run-1 router:run-2 emergency:run-1
# profile "-" = the main login; otherwise ~/.config/distil-profiles/<profile>.
# Each run writes model/specialists/<name>/teacher-evaluation/<jd>-<run>/{input/,id.txt,output/metrics.json}.
set -u
cd "$(dirname "$0")/../.." || exit 1
P="$1"; shift
[ "$P" != "-" ] && export XDG_CONFIG_HOME="$HOME/.config/distil-profiles/$P"
JD="${JD:-jd-v1}"
status() { distil teacher-evaluation status --output json "$1" 2>/dev/null | jq -r '.status // empty'; }
for item in "$@"; do
  name="${item%%:*}"; run="${item#*:}"
  d="model/specialists/$name/teacher-evaluation/$JD-$run"
  mkdir -p "$d/input" "$d/output"
  [ -f "$d/input/config.yaml" ] || cp "model/specialists/$name/upload/config.yaml" "model/specialists/$name/upload/job_description.json" "$d/input/"
  ds=$(cat "model/specialists/$name/dataset_id.txt")
  while :; do
    out=$(distil teacher-evaluation create-from-dataset --output json --config "$d/input/config.yaml" \
      --job-description "$d/input/job_description.json" "$ds" 2>&1)
    id=$(echo "$out" | jq -r '.id // empty' 2>/dev/null)
    [ -n "$id" ] && break
    echo "$out" | grep -q "as many jobs as it can" || { echo "$name $run: submit failed: $out"; exit 1; }
    sleep 30   # another job still runs on this account
  done
  echo "$id" > "$d/id.txt"; echo "$name $run submitted $id"
  while :; do s=$(status "$id"); case "$s" in JOB_SUCCESS|JOB_FAILURE|JOB_CANCELLED) break;; esac; sleep 20; done
  distil teacher-evaluation metrics --output json "$id" | jq '.teacher_performance' > "$d/output/metrics.json" 2>/dev/null
  distil teacher-evaluation download-predictions --file-name "$d/output/predictions.jsonl" "$id" >/dev/null 2>&1
  echo "$name $run $s $(jq -c '{binary, tool_call_equivalence}' "$d/output/metrics.json" 2>/dev/null)"
done
