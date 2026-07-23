#!/usr/bin/env bash
# Run CFD verification on every .obj in a directory and print a summary
# table comparing simulated Cd against the guided-generation target.
#
# Usage: verify_batch.sh <obj_dir> <target_cd> [runs_dir]
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

OBJ_DIR="$1"
TARGET_CD="$2"
RUNS_DIR="${3:-$SCRIPT_DIR/../runs}"

mkdir -p "$RUNS_DIR"
SUMMARY="$RUNS_DIR/summary.csv"
echo "file,cd,target_cd,abs_error,pct_error" > "$SUMMARY"

for obj in "$OBJ_DIR"/*.obj; do
    name="$(basename "$obj" .obj)"
    work="$RUNS_DIR/$name"
    echo "########## $name ##########"
    "$SCRIPT_DIR/run_case.sh" "$obj" "$work" "$TARGET_CD" | tee "$RUNS_DIR/$name.log"

    cd_line=$(grep "^Cd (averaged):" "$RUNS_DIR/$name.log" | awk '{print $3}')
    if [[ -n "$cd_line" ]]; then
        abs_err=$(python3 -c "print(f'{$cd_line - $TARGET_CD:.4f}')")
        pct_err=$(python3 -c "print(f'{100*($cd_line - $TARGET_CD)/$TARGET_CD:.1f}')")
        echo "$name,$cd_line,$TARGET_CD,$abs_err,$pct_err" >> "$SUMMARY"
    fi
done

echo
echo "==================== SUMMARY ===================="
column -s, -t "$SUMMARY"
echo "Full results: $SUMMARY"
