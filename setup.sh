#!/bin/bash
# Gets the M1/M2 port of Splash at the commit these patches were made for, applies them and builds it.
# Usage: ./setup.sh [folder]   (default: ./splash)
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); dir=${1:-$here/splash}
base=9fbac1eeda90a5836629f0e8c01a4c333bb0d211 tree=ff36990322c2d1ff3dd653b59f71fe3f402ab174
[ "$(uname -s)-$(uname -m)" = Darwin-arm64 ] || { echo "This needs a Mac with Apple silicon."; exit 1; }
chip=$(sysctl -n machdep.cpu.brand_string)
case $chip in *M1*|*M2*) ;; *) echo "$chip: this is for M1 and M2. On M3 and newer use the official Splash: https://github.com/incoai/splash"; exit 1;; esac
xcrun -sdk macosx metal --version >/dev/null 2>&1 || { echo "Xcode 26 or newer with the Metal toolchain is needed (xcodebuild -downloadComponent MetalToolchain)."; exit 1; }
[ ! -e "$dir" ] || { echo "$dir exists already; remove it or name another folder."; exit 1; }
git clone --filter=blob:none --no-checkout https://github.com/paperniuk/splash "$dir"
cd "$dir"; git checkout -q --detach $base
for p in "$here"/patches/*.patch; do echo "applying $(basename "$p")"; git apply --index "$p"; done
[ "$(git write-tree)" = $tree ] || { echo "The patched source is not the one that was measured."; exit 1; }
make -j"$(sysctl -n hw.perflevel0.physicalcpu)" all
make install-environment  # the Python packages, into .venv in that folder
echo; echo "Built in $dir. Start it with: ./serve.sh"
