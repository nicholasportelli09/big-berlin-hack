#!/bin/sh
# Evaluate a fine-tuned photo describer end to end on llama.cpp, the way the phone runs it.
# Usage: sh model/specialists/vision/eval_describer.sh <distil-slm-id> <name>   (e.g. 3b72316d-... describer-it1)
# 1. downloads the adapter (account 2 profile), merges it into Qwen3.5-0.8B and converts it to GGUF Q8_0 + F16
#    projector (merge_describer.py) in ~/summit-assets/models/vision/<name>/;
# 2. serves it (port 8097) and describes the 25 Wikimedia photos and the 114 held-out test photos, without a system
#    prompt (the app's way) and with the prompt as system (how distil trains a vision student);
# 3. scores every set through the fine-tuned interpreter (vision-it1 on the 2B Q4_K_M base, a llama-server on port
#    8096 with only that adapter, --lora 0) with camera_path.py, keeping per-row predictions for a recheck.
# Outputs: model/specialists/vision/describer-ft/<name>/ (descriptions, preds, scores.txt).
set -eu
cd "$(dirname "$0")/../../.." || exit 1
ID="$1"; NAME="$2"
A="$HOME/summit-assets/models/adapters/$NAME"; OUT="$HOME/summit-assets/models/vision/$NAME"; R="model/specialists/vision/describer-ft/$NAME"
mkdir -p "$A" "$OUT" "$R"
XDG_CONFIG_HOME="$HOME/.config/distil-profiles/friend1" distil slm download --destination "$A" "$ID" >/dev/null
tar -xf "$A/model.tar" -C "$A"
"$HOME/summit-assets/tools/venv/bin/python" model/specialists/vision/merge_describer.py "$A/model-adapter" "$OUT"
PORT=8197   # our own port: other workers on this Mac run servers on 8091-8097
if lsof -nP -iTCP:$PORT -sTCP:LISTEN >/dev/null 2>&1; then echo "port $PORT is taken; stop" >&2; exit 1; fi
/opt/homebrew/bin/llama-server -m "$OUT/describer-Q8_0.gguf" --mmproj "$OUT/describer-mmproj-F16.gguf" --jinja \
  --chat-template-kwargs '{"enable_thinking": false}' -c 4096 -np 2 --port $PORT > "$R/server.log" 2>&1 &
SERVER=$!
curl -s --retry 90 --retry-delay 1 --retry-connrefused --retry-all-errors -o /dev/null http://127.0.0.1:$PORT/health
if [ "$(lsof -nP -iTCP:$PORT -sTCP:LISTEN -t)" != "$SERVER" ]; then echo "port $PORT is not our server; stop" >&2; exit 1; fi
for SYS in "" --system; do
  TAG=${SYS:+-sys}
  python3 model/specialists/vision/describe.py "$HOME/summit-assets/hazard-photos" --port $PORT --out "$R/legacy$TAG.jsonl" $SYS | tail -1
  python3 model/specialists/vision/describe_export.py "$HOME/summit-assets/vision-data/distil/test.jsonl" "$R/test$TAG.jsonl" --port $PORT --workers 2 $SYS
  python3 - "$R/test$TAG.jsonl" "$R/test_eye$TAG.jsonl" <<'EOF'
import json, sys
eye = set(json.load(open("model/specialists/vision/describer-ft/test_eye_ids.json")))
rows = [json.loads(l) for l in open(sys.argv[1])]
open(sys.argv[2], "w").write("".join(json.dumps(r) + "\n" for r in rows if r["id"] in eye))
EOF
done
kill "$SERVER" 2>/dev/null || true
for SET in legacy legacy-sys test test-sys test_eye test_eye-sys; do
  python3 model/specialists/vision/camera_path.py "$R/$SET.jsonl" --port 8096 --lora 0 --label "cam-$NAME-$SET" \
    --save-preds "$R/preds-$SET.jsonl" | tail -1 | python3 -c "
import json, sys; r = json.loads(sys.stdin.read())
print(f\"$SET: exact {r['per_group']['real_photo']} hazard {r['hazard_match']} action {r['action_match']} no_warning {r['no_warning']} false_alarm {r['false_alarm']}\")" | tee -a "$R/scores.txt"
done
