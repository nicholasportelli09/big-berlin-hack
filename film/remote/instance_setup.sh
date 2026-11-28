#!/usr/bin/env bash
# Prepare a fresh Verda GPU instance for SUMMIT renders. Run as root ON the instance (verda_run.py does it):
#   bash instance_setup.sh BASE GUARD_MINUTES
# 1. last-resort guard: `shutdown -h +GUARD_MINUTES` (Verda keeps billing a shut-down instance, so the
#    runner's API delete is the real stop; this only guarantees the GPUs stop working if everything else fails)
# 2. NVIDIA driver check (nvidia-smi)  3. runtime libraries + rsync  4. Blender 5.2.1 linux-x64 from
# download.blender.org (or mirrors), SHA-256 pinned  5. Cycles must see OptiX (or CUDA) devices.
# Prints SETUP ... lines; exits non-zero with SETUP_FAIL ... on any problem.
set -uo pipefail
BASE=${1:-/root/summit}
GUARD_MIN=${2:-240}
BL_VER=5.2.1
BL_DIR=/opt/blender-${BL_VER}-linux-x64
BL_TAR=blender-${BL_VER}-linux-x64.tar.xz
BL_SHA256=a31f524fa99a527d3d52b7f5aaa68c34e1a19d5a1c9473f79c5cc610fd5b10e9
MIRRORS="https://download.blender.org/release/Blender5.2
https://mirrors.dotsrc.org/blender/blender-release/Blender5.2
https://ftp.nluug.nl/pub/graphics/blender/release/Blender5.2
https://mirror.clarkson.edu/blender/release/Blender5.2"

fail() { echo "SETUP_FAIL $*"; exit 1; }
T0=$(date +%s)
stamp() { echo "SETUP_TIME $1 $(( $(date +%s) - T0 ))"; }
mkdir -p "$BASE/pkgs" "$BASE/out" "$BASE/state" "$BASE/tools" || fail "cannot create $BASE"

if shutdown -h "+$GUARD_MIN" "summit-film guard" >/dev/null 2>&1; then
  echo "SETUP guard shutdown in ${GUARD_MIN} min"
else
  echo "SETUP WARN could not schedule the shutdown guard"
fi

command -v nvidia-smi >/dev/null || fail "nvidia-smi not found (image without NVIDIA driver?)"
nvidia-smi --query-gpu=index,name,memory.total,driver_version --format=csv,noheader | sed 's/^/SETUP gpu /'
[ "$(nvidia-smi -L 2>/dev/null | grep -c '^GPU')" -ge 1 ] || fail "nvidia-smi lists no GPU"

export DEBIAN_FRONTEND=noninteractive
(
  timeout 240 cloud-init status --wait >/dev/null 2>&1 || true
  apt-get -o DPkg::Lock::Timeout=300 update -qq &&
  apt-get -o DPkg::Lock::Timeout=300 install -y -qq --no-install-recommends \
    libxi6 libxxf86vm1 libxfixes3 libxrender1 libgl1 libegl1 libxkbcommon0 libsm6 libice6 libx11-6 libxext6 \
    rsync xz-utils
) >"$BASE/state/apt.log" 2>&1 &
APT_PID=$!

stamp start
if [ ! -x "$BL_DIR/blender" ]; then
  cd /opt || fail "no /opt"
  TD=$(date +%s)
  ok=0
  for m in $MIRRORS; do
    if curl -fsSL --retry 3 --connect-timeout 20 --max-time 900 -o "$BL_TAR.part" "$m/$BL_TAR" &&
       echo "$BL_SHA256  $BL_TAR.part" | sha256sum -c - >/dev/null 2>&1; then
      mv "$BL_TAR.part" "$BL_TAR"
      echo "SETUP blender downloaded and sha256 verified ($m) in $(( $(date +%s) - TD ))s"
      ok=1
      break
    fi
    echo "SETUP WARN download or checksum failed from $m"
    rm -f "$BL_TAR.part"
  done
  [ "$ok" = 1 ] || fail "Blender $BL_VER download failed on every mirror"
  command -v xz >/dev/null || wait "$APT_PID"
  tar -xf "$BL_TAR" -C /opt || fail "cannot extract $BL_TAR"
  rm -f "$BL_TAR"
  echo "SETUP blender download+verify+extract $(( $(date +%s) - TD ))s"
fi
stamp blender_ready
ln -sfn "$BL_DIR" /opt/blender

wait "$APT_PID" || echo "SETUP WARN apt-get failed (see $BASE/state/apt.log)"
stamp apt_done
command -v rsync >/dev/null && echo "SETUP rsync ok" || echo "SETUP WARN no rsync (the runner falls back to tar)"
MISSING=$(ldd "$BL_DIR/blender" 2>/dev/null | grep 'not found' | awk '{print $1}' | tr '\n' ' ')
[ -z "$MISSING" ] || fail "missing libraries for Blender: $MISSING"
"$BL_DIR/blender" --version 2>/dev/null | head -1 | sed 's/^/SETUP /'

DEV=$("$BL_DIR/blender" -b --factory-startup --python-exit-code 2 -P "$BASE/tools/render_shot.py" -- --list-devices 2>&1 | grep '^DEVICES ')
echo "SETUP cycles $DEV"
echo "$DEV" | grep -q -E '"(OPTIX|CUDA)": \["' || fail "Cycles sees no OptiX/CUDA GPU"
stamp gpu_check_done
echo "SETUP_OK"
