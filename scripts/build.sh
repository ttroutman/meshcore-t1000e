#!/usr/bin/env bash
# Rebuild the firmware: upstream MeshCore at the pinned release, plus the patches in patches/.
#
#   scripts/build.sh                  the two images for normal use (Bluetooth and USB)
#   scripts/build.sh --bench          the bench-test images (never leave one on a device in use)
#   scripts/build.sh <env> [<env>...] any PlatformIO environment(s) of the patched tree
#
# Needs git, python3 and PlatformIO Core ("pio"), on the PATH or in this folder's .venv.
# Network use: one shallow fetch of the pinned commit from the upstream repository, and PlatformIO's own
# downloads (toolchain, libraries) on the first build.
# Everything happens in ./work, which is disposable; the images are copied to ./out.
set -euo pipefail

UPSTREAM_URL="${MESHCORE_URL:-https://github.com/meshcore-dev/MeshCore.git}"
BASE_COMMIT=a2921870ce519bc05db29e1a8aa6d717ba19624c     # upstream tag companion-v1.19.0
EXPECTED_TREE=d9107e046446c3e6d6fef9f2e869ad8f23a82091   # git tree id of the source after all patches
VERSION=v1.19.0-t1p
BENCH_VERSION=BENCH-t1p
PROD_ENVS="t1000e_companion_radio_ble t1000e_companion_radio_usb"
BENCH_ENVS="t1000e_companion_radio_usb_test t1000e_companion_radio_ble_test t1000e_companion_radio_usb_stock"

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
WORK="${WORK_DIR:-$ROOT/work}"
SRC="$WORK/MeshCore"
OUT="$ROOT/out"
[ -d "$ROOT/.venv/bin" ] && PATH="$ROOT/.venv/bin:$PATH"

case "${1:-}" in
  -h|--help) awk 'NR > 1 && /^#/ { sub(/^# ?/, ""); print; next } NR > 1 { exit }' "${BASH_SOURCE[0]}"; exit 0 ;;
  --bench)   ENVS="$BENCH_ENVS" ;;
  "")        ENVS="$PROD_ENVS" ;;
  -*)        echo "error: unknown option $1 (try --help)" >&2; exit 2 ;;
  *)         ENVS="$*" ;;
esac

for tool in git python3 pio; do
  command -v "$tool" >/dev/null 2>&1 || { echo "error: '$tool' not found on the PATH" >&2; exit 1; }
done

# 1. Upstream source at the pinned commit.
if [ ! -d "$SRC/.git" ]; then
  mkdir -p "$SRC"
  git -C "$SRC" init -q
  git -C "$SRC" remote add origin "$UPSTREAM_URL"
fi
git -C "$SRC" config core.abbrev 8
if ! git -C "$SRC" cat-file -e "${BASE_COMMIT}^{commit}" 2>/dev/null; then
  echo "fetching MeshCore ${BASE_COMMIT:0:8} from $UPSTREAM_URL"
  git -C "$SRC" fetch -q --depth 1 origin "$BASE_COMMIT"
fi

# 2. Apply the patches as commits. The committer is fixed and each commit date is the patch's own date, so
#    the id of the last commit (the firmware shows it as the suffix of its version) is the same on every
#    machine for the same set of patches.
git -C "$SRC" am --abort >/dev/null 2>&1 || true
git -C "$SRC" checkout -q -f -B build "$BASE_COMMIT"
GIT_COMMITTER_NAME=patch-build GIT_COMMITTER_EMAIL=build@localhost \
  git -C "$SRC" am -q --whitespace=nowarn --committer-date-is-author-date "$ROOT"/patches/*.patch
TREE=$(git -C "$SRC" rev-parse 'HEAD^{tree}')
ID=$(git -C "$SRC" rev-parse --short HEAD)
if [ "$TREE" != "$EXPECTED_TREE" ]; then
  echo "error: the patched source tree is $TREE but this script expects $EXPECTED_TREE." >&2
  echo "       patches/ and EXPECTED_TREE no longer agree; update one of them." >&2
  exit 1
fi
NPATCH=$(ls "$ROOT"/patches/*.patch | wc -l | tr -d ' ')
echo "source: MeshCore ${BASE_COMMIT:0:8} + $NPATCH patches, build id $ID"

# 3. Build with upstream's own build script (it names the files and makes the .zip and .uf2).
mkdir -p "$OUT"
for env in $ENVS; do
  case "$env" in
    *_test|*_stock) v="$BENCH_VERSION" ;;
    *)              v="$VERSION" ;;
  esac
  echo "building $env as $v-$ID (log: $WORK/$env.log)"
  if ! ( cd "$SRC" && env -u PLATFORMIO_BUILD_FLAGS FIRMWARE_VERSION="$v" bash build.sh build-firmware "$env" ) > "$WORK/$env.log" 2>&1; then
    echo "error: building $env failed; the end of the log:" >&2
    tail -25 "$WORK/$env.log" >&2
    exit 1
  fi
  cp "$SRC"/out/"$env"-*.zip "$SRC"/out/"$env"-*.uf2 "$OUT"/
done

echo "done. Images in $OUT:"
cd "$OUT"
for env in $ENVS; do
  for f in "$env"-*.zip "$env"-*.uf2; do
    [ -e "$f" ] || continue
    python3 -c 'import hashlib, sys; print(hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest() + "  " + sys.argv[1])' "$f"
  done
done
