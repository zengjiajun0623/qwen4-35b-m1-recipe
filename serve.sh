#!/bin/bash
# Serves Qwen4-35B-A3B on http://127.0.0.1:8000 with the settings that were measured. Extra options go to splash serve.
# SPLASH_DIR names another build folder. The first start downloads about 38 GB.
cd "${SPLASH_DIR:-$(dirname "$0")/splash}" || exit 1
# ANE_MIXER           part of the prefill runs on the Neural Engine (pull request 142)
# ANE_MIXER_MIN_ROWS  prompts shorter than this stay on the GPU, where they are faster
# ANE_MIXER_PAIR      two 2048-token chunks at once, so that the GPU never waits for the Neural Engine
# ANE_MIXER_QK        more of the work moves over while two chunks run
# ANE_MIXER_PAIR_ROWS prompts of about 1400 to 4095 tokens run as two halves in the same way
export SPLASH_ANE_MIXER=1 SPLASH_ANE_MIXER_MIN_ROWS=1408 SPLASH_ANE_MIXER_PAIR=1 SPLASH_ANE_MIXER_QK=1 SPLASH_ANE_MIXER_PAIR_ROWS=640
# caffeinate -s: no system sleep while on the charger
exec caffeinate -s ./splash serve --model unsloth/Qwen4-35B-A3B-GGUF:UD-Q4_K_XL --draft-model incoai/Qwen4-35B-A3B-DFlash2 \
  --host 127.0.0.1 --port 8000 --max-memory 32G "$@"
