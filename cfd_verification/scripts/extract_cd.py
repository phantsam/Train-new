#!/usr/bin/env python3
"""Read an OpenFOAM forceCoeffs coefficient.dat file and report Cd averaged
over the last N iterations, matching the paper: "we use the average value
from the last 50 iterations as the final output"."""
import argparse
import glob
import sys


def find_coefficient_file(case_dir):
    matches = sorted(glob.glob(
        f"{case_dir}/postProcessing/forceCoeffsIncompressible/*/coefficient.dat"
    ))
    if not matches:
        matches = sorted(glob.glob(
            f"{case_dir}/postProcessing/forceCoeffsIncompressible/*/forceCoeffs.dat"
        ))
    if not matches:
        raise FileNotFoundError(
            f"No coefficient.dat under {case_dir}/postProcessing/forceCoeffsIncompressible/"
        )
    return matches[-1]


def parse(path):
    header = None
    rows = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            if line.startswith("#"):
                if line.lstrip("#").split()[:1] == ["Time"] or "Time" in line:
                    header = line.lstrip("#").split()
                continue
            rows.append(line.split())
    if header is None:
        raise ValueError(f"Could not find column header in {path}")
    return header, rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("case_dir")
    ap.add_argument("--last-n", type=int, default=50)
    ap.add_argument("--target-cd", type=float, default=None)
    args = ap.parse_args()

    path = find_coefficient_file(args.case_dir)
    header, rows = parse(path)

    if "Cd" not in header:
        raise ValueError(f"No Cd column in {path}; header={header}")
    cd_idx = header.index("Cd")

    tail = rows[-args.last_n:] if len(rows) >= args.last_n else rows
    cds = [float(r[cd_idx]) for r in tail]
    avg_cd = sum(cds) / len(cds)

    print(f"file:            {path}")
    print(f"iterations used: {len(tail)} (of {len(rows)} total)")
    print(f"Cd (averaged):   {avg_cd:.4f}")

    if args.target_cd is not None:
        err = avg_cd - args.target_cd
        pct = 100 * err / args.target_cd
        print(f"target Cd:       {args.target_cd:.4f}")
        print(f"difference:      {err:+.4f}  ({pct:+.1f}%)")


if __name__ == "__main__":
    sys.exit(main())
