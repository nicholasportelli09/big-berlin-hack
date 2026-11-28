#!/bin/sh
# Run synthetic train-row generations one after another on one distil account.
# Usage: sh model/specialists/queue_gen.sh [profile] <name>:<run>:<rows>[:<parent-dataset-id>] [...]
#   e.g. sh model/specialists/queue_gen.sh - router:smoke-1:128 emergency:smoke-1:128
#   rows = train_generation_target for this run (128 for a smoke). The parent is the Dataset in
#   model/specialists/<name>/dataset_id.txt (smokes) or PARENT=<id> for a full run on another parent.
# Writes model/specialists/<name>/synthetic-data-generation-train/<run>/{input/config.yaml,id.txt,output/}.
set -u
cd "$(dirname "$0")/../.." || exit 1
P="$1"; shift
[ "$P" != "-" ] && export XDG_CONFIG_HOME="$HOME/.config/distil-profiles/$P"
status() { distil dataset status --output json "$1" 2>/dev/null | jq -r '.status // empty'; }
for item in "$@"; do
  name=$(echo "$item" | cut -d: -f1); run=$(echo "$item" | cut -d: -f2); rows=$(echo "$item" | cut -d: -f3)
  parent=$(echo "$item" | cut -d: -f4)
  [ -n "$parent" ] || parent="${PARENT:-$(cat "model/specialists/$name/dataset_id.txt")}"
  d="model/specialists/$name/synthetic-data-generation-train/$run"
  mkdir -p "$d/input" "$d/output"
  [ -f "$d/input/config.yaml" ] || cp "model/specialists/$name/upload/config.yaml" "$d/input/config.yaml"
  sed -i '' "s/train_generation_target: [0-9]*/train_generation_target: $rows/" "$d/input/config.yaml"
  cp "model/specialists/$name/upload/job_description.json" "$d/input/job_description.json"
  price=$(distil dataset generate-synthetic-data-train --dry-run --config "$d/input/config.yaml" --job-description "$d/input/job_description.json" "$parent" 2>&1 | grep 'Estimated Cost' | awk '{print $3}')
  while :; do
    out=$(distil dataset generate-synthetic-data-train --output json --config "$d/input/config.yaml" --job-description "$d/input/job_description.json" "$parent" 2>&1)
    id=$(echo "$out" | jq -r '.id // empty' 2>/dev/null)
    [ -n "$id" ] && break
    echo "$out" | grep -q "as many jobs as it can" || { echo "$name $run: submit failed: $out"; exit 1; }
    sleep 30
  done
  printf '%s\nparent %s\nprice %s\n' "$id" "$parent" "$price" > "$d/id.txt"; echo "$name $run submitted $id (parent $parent, $price)"
  while :; do s=$(status "$id"); case "$s" in JOB_SUCCESS|JOB_FAILURE|JOB_CANCELLED) break;; esac; sleep 20; done
  distil dataset download -d "$d/output" "$id" >/dev/null 2>&1
  n=$(wc -l < "$d/output/train.jsonl" 2>/dev/null | tr -d ' ')
  echo "$name $run $s: train.jsonl now $n rows"
done
