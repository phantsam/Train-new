#!/usr/bin/env bash
# Run one OBJ car geometry through the paper's CFD setup and report Cd.
#
# Usage: run_case.sh <input.obj> <work_dir> [target_cd] [extra obj_to_stl.py flags...]
#
# Requires OpenFOAM (v1912-compatible) to be installed and sourced, e.g.:
#   sudo apt-get install openfoam
# This script sources it automatically if OPENFOAM_BASHRC is unset and a
# standard install location is found.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
TEMPLATE="$REPO_ROOT/case_template"

OBJ_FILE="$1"
WORK_DIR="$2"
TARGET_CD="${3:-}"
shift 3 2>/dev/null || shift $#

if [[ -n "${OPENFOAM_BASHRC:-}" ]]; then
    # shellcheck disable=SC1090
    source "$OPENFOAM_BASHRC"
elif [[ -d /usr/share/openfoam/etc ]]; then
    # Ubuntu/Debian 'openfoam' apt package: its own etc/bashrc is broken
    # (missing bin/foamEtcFile & bin/foamCleanPath helper scripts), so set
    # the handful of env vars the solvers actually need directly instead
    # of sourcing it.
    export WM_PROJECT_DIR=/usr/share/openfoam
    export WM_PROJECT=OpenFOAM
    export WM_PROJECT_VERSION=1912
fi

if ! command -v blockMesh >/dev/null; then
    echo "ERROR: OpenFOAM not found on PATH. Install it (e.g. 'sudo apt-get install openfoam')" >&2
    echo "or set OPENFOAM_BASHRC to your installation's etc/bashrc." >&2
    exit 1
fi

echo "==> Setting up case in $WORK_DIR"
rm -rf "$WORK_DIR"
mkdir -p "$(dirname "$WORK_DIR")"
cp -r "$TEMPLATE" "$WORK_DIR"
mkdir -p "$WORK_DIR/0" "$WORK_DIR/constant/triSurface"
cp -r "$WORK_DIR/0.orig/"* "$WORK_DIR/0/"

echo "==> Converting $OBJ_FILE -> car.stl (normalized to 3.5 m)"
python3 "$SCRIPT_DIR/obj_to_stl.py" "$OBJ_FILE" "$WORK_DIR/constant/triSurface/car.stl" "$@"

pushd "$WORK_DIR" >/dev/null

echo "==> surfaceFeatureExtract"
surfaceFeatureExtract > log.surfaceFeatureExtract 2>&1

echo "==> blockMesh"
blockMesh > log.blockMesh 2>&1

echo "==> snappyHexMesh"
snappyHexMesh -overwrite > log.snappyHexMesh 2>&1

echo "==> checkMesh"
checkMesh > log.checkMesh 2>&1 || true

echo "==> potentialFoam (initialization)"
set +e
potentialFoam -writep > log.potentialFoam 2>&1
pf_rc=$?
set -e
if [[ $pf_rc -ne 0 ]]; then
    if grep -q 'error in IOstream "sha1"' log.potentialFoam; then
        echo "ERROR: potentialFoam crashed with the known Ubuntu-'openfoam'-package" >&2
        echo "sha1/function-object bug. See the README's Requirements section:" >&2
        echo "install the official openfoam.com build instead (apt.openfoam.com)." >&2
    fi
    exit $pf_rc
fi

echo "==> simpleFoam (300 iterations)"
set +e
simpleFoam > log.simpleFoam 2>&1
sf_rc=$?
set -e
if [[ $sf_rc -ne 0 ]]; then
    if grep -q 'error in IOstream "sha1"' log.simpleFoam; then
        echo "ERROR: simpleFoam crashed with the known Ubuntu-'openfoam'-package" >&2
        echo "sha1/function-object bug (any functionObject -- forceCoeffs included --" >&2
        echo "crashes this specific apt package immediately). See the README's" >&2
        echo "Requirements section: install the official openfoam.com build instead." >&2
    fi
    exit $sf_rc
fi

popd >/dev/null

echo "==> Cd result"
if [[ -n "$TARGET_CD" ]]; then
    python3 "$SCRIPT_DIR/extract_cd.py" "$WORK_DIR" --target-cd "$TARGET_CD"
else
    python3 "$SCRIPT_DIR/extract_cd.py" "$WORK_DIR"
fi
