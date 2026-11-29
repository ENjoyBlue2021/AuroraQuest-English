#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MESEN_DIR="$SCRIPT_DIR/Mesen2/bin/linux-x64/Release"
EN_CUE="$SCRIPT_DIR/Aurora Quest - Otaku no Seiza in Another World (English)/Aurora Quest - Otaku no Seiza in Another World (English).cue"
JP_CUE="$SCRIPT_DIR/Aurora Quest - Otaku no Seiza in Another World (Japan)/Aurora Quest - Otaku no Seiza in Another World (Japan).cue"
LUA_SCRIPT="$SCRIPT_DIR/lua/aurora_subs.lua"

GAME_CUE="$EN_CUE"
EXTRA_ARGS=()
for arg in "$@"; do
  if [[ "$arg" == "--jp" ]]; then
    GAME_CUE="$JP_CUE"
  else
    EXTRA_ARGS+=("$arg")
  fi
done

export __NV_PRIME_RENDER_OFFLOAD=1
export __NV_PRIME_RENDER_OFFLOAD_PROVIDER=NVIDIA-G0
export __GLX_VENDOR_LIBRARY_NAME=nvidia
export __VK_LAYER_NV_optimus=NVIDIA_only
export VK_DRIVER_FILES=/usr/share/vulkan/icd.d/nvidia_icd.json

cd "$MESEN_DIR"
exec ./Mesen "$GAME_CUE" "$LUA_SCRIPT" "${EXTRA_ARGS[@]}"
