#!/bin/sh
# Train students one after another on one distil account, then pull base vs tuned scores.
# Usage: sh model/specialists/queue_train.sh [profile] <name>:<run>:<dataset-id> [...]
#   e.g. sh model/specialists/queue_train.sh - router:it1-2B:<id-of-the-full-generation>
# Config = model/specialists/<name>/upload/config.yaml (student, tuning) unless <run dir>/input/config.yaml exists.
# Writes model/specialists/<name>/model-training/<run>/{input/,id.txt,output/metrics.json,predictions.jsonl}.
set -u
cd "$(dirname "$0")/../.." || exit 1
P="$1"; shift
[ "$P" != "-" ] && export XDG_CONFIG_HOME="$HOME/.config/distil-profiles/$P"
status() { distil slm status --output json "$1" 2>/dev/null | jq -r '.status // empty'; }
for item in "$@"; do
  name=$(echo "$item" | cut -d: -f1); run=$(echo "$item" | cut -d: -f2); ds=$(echo "$item" | cut -d: -f3)
  d="model/specialists/$name/model-training/$run"
  mkdir -p "$d/input" "$d/output"
  [ -f "$d/input/config.yaml" ] || cp "model/specialists/$name/upload/config.yaml" "$d/input/config.yaml"
  price=$(distil slm create-from-dataset --dry-run --config "$d/input/config.yaml" "$ds" 2>&1 | grep 'Estimated Cost' | awk '{print $3}')
  while :; do
    out=$(distil slm create-from-dataset --output json --config "$d/input/config.yaml" "$ds" 2>&1)
    id=$(echo "$out" | jq -r '.id // empty' 2>/dev/null)
    [ -n "$id" ] && break
    echo "$out" | grep -q "as many jobs as it can" || { echo "$name $run: submit failed: $out"; exit 1; }
    sleep 30
  done
  printf '%s\ndataset %s\nprice %s\n' "$id" "$ds" "$price" > "$d/id.txt"; echo "$name $run submitted $id (dataset $ds, $price)"
  while :; do s=$(status "$id"); case "$s" in JOB_SUCCESS|JOB_FAILURE|JOB_CANCELLED) break;; esac; sleep 30; done
  distil slm metrics --output json "$id" | jq '{base: .base_model_performance, tuned: .tuned_model_performance}' > "$d/output/metrics.json" 2>/dev/null
  distil slm download-predictions --file-name "$d/output/predictions.jsonl" "$id" >/dev/null 2>&1
  distil slm logs --output json "$id" | jq -r .logs > "$d/output/job.log" 2>/dev/null
  echo "$name $run $s $(jq -c '{base: (.base | {binary, tool_call_equivalence}), tuned: (.tuned | {binary, tool_call_equivalence})}' "$d/output/metrics.json" 2>/dev/null)"
done
