#!/bin/sh
# tools/render.sh <name> <scale: 1 = 1080p, 2 = 4K> [extra remotion flags]. Serves the footage, renders, stops the server.
set -e
N=$1; S=$2; shift 2
export MIX_FX_DB=${MIX_FX_DB:--2} MIX_TIMELINE=./sound.mjs MIX_MUSIC=music/bed.wav MIX_OUT=public/mix.wav MIX_STEMS=out/summit
node tools/check-captions.mjs && python3 -I tools/mix.py > out/mix.log
node tools/serve.mjs & SV=$!
trap 'kill $SV 2>/dev/null' EXIT INT TERM
C=${CONCURRENCY:-$(sh "$HOME/.claude/scripts/resource-budget.sh" render 2>/dev/null || echo 2)}
npx remotion render src/index.ts ${COMP:-Summit} "out/$N.mp4" --scale=$S --crf=${CRF:-16} --concurrency=$C --image-format=jpeg --jpeg-quality=95 --gl=angle --timeout=120000 --audio-codec=aac --audio-bitrate=320k --log=error "$@"
