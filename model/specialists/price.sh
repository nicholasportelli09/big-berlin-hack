#!/bin/sh
# Price every job of one specialist with --dry-run (free). Usage: sh model/specialists/price.sh <name> [profile]
# profile: a distil login kept under ~/.config/distil-profiles/<profile> (see context/ARCHITECTURE.md); default = main login.
N="$1"; P="${2:-}"
cd "$(dirname "$0")/../.." || exit 1
if [ -n "$P" ]; then export XDG_CONFIG_HOME="$HOME/.config/distil-profiles/$P"; fi
ID=$(cat "model/specialists/$N/dataset_id.txt")
U="model/specialists/$N/upload"
price() { distil "$@" --dry-run 2>&1 | grep -E 'Estimated Cost' | awk '{print $3}'; }
te=$(price teacher-evaluation create-from-dataset --config "$U/config.yaml" --job-description "$U/job_description.json" "$ID")
smoke_cfg=$(mktemp); sed 's/train_generation_target: 1500/train_generation_target: 128/' "$U/config.yaml" > "$smoke_cfg"
sm=$(price dataset generate-synthetic-data-train --config "$smoke_cfg" "$ID")
gen=$(price dataset generate-synthetic-data-train "$ID")
tr=$(price slm create-from-dataset "$ID")
rm -f "$smoke_cfg"
echo "$N  teacher(1 run) $te  smoke(128) $sm  generate(1500) $gen  train(seed rows only) $tr"
