# CFD verification for guided-generation OBJ candidates

Runs the exact CFD recipe from the paper *"Surrogate Modeling of Car Drag
Coefficient"* (the one your `Cd` training labels came from) against your
own generated `.obj` files, so you can check whether a candidate's real
drag coefficient actually matches the target you conditioned on.

No surrogate model is involved here on purpose: for a handful of candidates,
running the real CFD is cheaper than standing up and training a surrogate,
and it's the ground truth the paper itself used to label every training
example.

## What this reproduces (from the paper, Tables 1 & 2)

| Setting | Value |
|---|---|
| Domain | 8 m (height) x 14 m (width) x 54 m (length) |
| Car normalization | all cars scaled to 3.5 m length |
| Inlet | velocity inlet, 40 km/h (11.111 m/s) |
| Outlet | pressure outlet |
| Sides / top | symmetry |
| Road / car body | no-slip walls (road has a prism layer) |
| Solver | `simpleFoam` (steady RANS), `potentialFoam` for initialization |
| Iterations | 300, Cd = average of the last 50 |
| Gradient scheme | linear |
| Divergence (momentum) | linearUpwind |
| Divergence (turbulence) | upwind |
| Laplacian / interpolation | linear |
| Pressure solver | GAMG |
| Velocity solver | smoothSolver |
| Non-orthogonal correctors | 2 |

## What the paper does *not* specify (assumptions made here — check these)

- **Turbulence model.** The paper lists boundary conditions and
  discretization schemes but never names a RANS closure. This case uses
  `kOmegaSST`, the standard choice for this exact class of problem
  (external vehicle aerodynamics, steady `simpleFoam`) and what OpenFOAM's
  own `motorBike` tutorial uses. If you know the paper used `kEpsilon`
  instead, edit `case_template/constant/turbulenceProperties`.
- **Car placement inside the domain.** `blockMeshDict` puts the car's nose
  at x=0 with a 12 m upstream fetch and the rest of the 54 m domain
  downstream. Not stated in the paper; adjust `xMin`/`xMax` if you know
  the real placement.
- **Frontal area (`Aref`) for Cd.** Left as `1` in `system/controlDict` —
  Cd is normalized by frontal area, so you should set this to your car's
  actual frontal area (in m^2, after the 3.5 m-length normalization) for
  the number to be truly apples-to-apples with the paper's numbers. If
  left at 1, the printed "Cd" is really `Cd * Aref` — fine for a
  same-Aref-convention sanity check, but set it properly if you want an
  exact match.
- Mesh refinement levels/box sizes in `snappyHexMeshDict` are a reasonable
  generic choice ("finer near the car, coarser away", per the paper's
  wording) — not lifted from the paper, which doesn't give exact numbers.

## Requirements

OpenFOAM (v1912-compatible or newer).

**Do not install via `sudo apt-get install openfoam`** (Ubuntu's
`universe` packaging of OpenFOAM). It is broken in two independent ways,
both confirmed while building this pipeline:

1. Its `etc/bashrc` fails to source at all — it calls
   `bin/foamEtcFile` and `bin/foamCleanPath`, which the package doesn't
   actually ship.
2. Far worse: **any** function object at all (`forceCoeffs`,
   `wallShearStress`, even a bare `postProcess -dict ...` with nothing
   else in it) crashes immediately with:
   ```
   FOAM FATAL IO ERROR:
   error in IOstream "sha1" for operation ... operator<<(Ostream&, const word&)
   file: sha1 at line 0.
   ```
   This happens before any field is even read, so it isn't fixable by
   changing the dict — it's a genuine binary/ABI defect in that package
   build. Since Cd here comes from the `forceCoeffs` function object,
   this package cannot run this pipeline at all.

Instead, install the official upstream build from openfoam.com:

```
curl -s https://dl.openfoam.com/add-debian-repo.sh | sudo bash
sudo apt-get update
sudo apt-get install openfoam2312-default      # or whatever current version add-debian-repo.sh offers
source /usr/lib/openfoam/openfoam2312/etc/bashrc
```

(Exact package/version name may differ — `apt-cache search openfoam` after
adding the repo will show what's available; pick the newest `openfoamNNNN-default`.)
Then either source that `etc/bashrc` in your shell before running the
scripts below, or point `run_case.sh` at it:

```
OPENFOAM_BASHRC=/usr/lib/openfoam/openfoam2312/etc/bashrc scripts/run_case.sh ...
```

`run_case.sh` also has a fallback for the broken Ubuntu `openfoam`
package's missing bashrc (exports `WM_PROJECT_DIR`/`WM_PROJECT`/
`WM_PROJECT_VERSION` directly instead of sourcing it) — that fallback
fixes issue #1 above and got mesh generation working, but issue #2 (the
`sha1` crash) is unavoidable with that package no matter what env vars are
set. It's only there for cases where you don't need the `forceCoeffs`
function object; for actually extracting Cd, use the official openfoam.com
build.

## Usage

Single candidate:

```
scripts/run_case.sh path/to/gen_cd_005_sample_0000.obj runs/sample_0000 0.5
```

(third argument is your guided-generation target Cd, optional — omit it to
just print the simulated Cd with no comparison)

All three candidates in one directory, compared against target Cd 0.5:

```
scripts/verify_batch.sh /path/to/obj_dir 0.5
```

Writes `runs/summary.csv` and prints a table like:

```
file              cd      target_cd  abs_error  pct_error
gen_cd_005_...    0.512   0.5        0.012      2.4
...
```

### If your OBJ's axis convention differs from x=length/y=width/z=height

`obj_to_stl.py` (called automatically by `run_case.sh`) accepts
`--length-axis`, `--width-axis`, `--height-axis`, and `--flip-length` if
your generator uses a different convention. Pass them after the target Cd
argument, e.g.:

```
scripts/run_case.sh model.obj runs/case1 0.5 --length-axis z --height-axis y
```

Getting this wrong silently produces a physically wrong (rotated/upside
down) simulation with a meaningless Cd, so check your generator's axis
convention first.

## Runtime

Per the paper, a single car takes about 6 minutes on a 12-core CPU. This
sandbox ran a synthetic sanity-check geometry (a simple box) through the
full pipeline — surfaceFeatureExtract, blockMesh, snappyHexMesh,
potentialFoam, simpleFoam, Cd extraction — to confirm the case setup
itself is mechanically correct before you point it at real geometry.

## Files

```
case_template/            OpenFOAM case skeleton (copied fresh per run)
  system/                 controlDict, blockMeshDict, snappyHexMeshDict,
                          surfaceFeatureExtractDict, fvSchemes, fvSolution,
                          meshQualityDict
  constant/               transportProperties, turbulenceProperties
  0.orig/                 U, p, k, omega, nut initial/boundary conditions
scripts/
  obj_to_stl.py           OBJ -> normalized, axis-aligned STL
  run_case.sh             full pipeline for one OBJ
  verify_batch.sh         loop run_case.sh over a directory + summary table
  extract_cd.py           parses forceCoeffs output, averages last 50 iters
```
