#!/usr/bin/env python3
"""Convert a car .obj mesh to the normalized, axis-aligned .stl OpenFOAM
needs, matching the paper's mesh-preparation step: "all cars are normalized
to have the same length of 3.5 meters."

Usage:
    obj_to_stl.py input.obj output.stl \\
        [--length-axis x] [--width-axis y] [--height-axis z] \\
        [--flip-length] [--car-length 3.5]

Axis flags tell the script which axis of YOUR obj file is the car's
length (nose-to-tail, the flow direction), width, and height (up). Check
your generator's convention before running -- getting this wrong silently
produces a physically wrong (e.g. sideways or upside-down) simulation.
Defaults assume obj x=length, y=width, z=height, nose pointing +x.
"""
import argparse
import sys

AXES = {"x": 0, "y": 1, "z": 2}


def parse_obj(path):
    verts = []
    faces = []
    with open(path, "r") as f:
        for line in f:
            line = line.strip()
            if line.startswith("v "):
                parts = line.split()
                verts.append(tuple(float(p) for p in parts[1:4]))
            elif line.startswith("f "):
                parts = line.split()[1:]
                idx = [int(p.split("/")[0]) for p in parts]
                idx = [i - 1 if i > 0 else len(verts) + i for i in idx]
                # fan-triangulate polygons with >3 vertices
                for i in range(1, len(idx) - 1):
                    faces.append((idx[0], idx[i], idx[i + 1]))
    if not verts or not faces:
        raise ValueError(f"No vertices/faces parsed from {path}")
    return verts, faces


def remap_and_normalize(verts, length_axis, width_axis, height_axis,
                         flip_length, car_length):
    li, wi, hi = AXES[length_axis], AXES[width_axis], AXES[height_axis]

    remapped = [(v[li], v[wi], v[hi]) for v in verts]

    xs = [v[0] for v in remapped]
    ys = [v[1] for v in remapped]
    zs = [v[2] for v in remapped]
    length = max(xs) - min(xs)
    if length <= 0:
        raise ValueError("Degenerate bounding box along length axis")
    scale = car_length / length

    x_min, y_mid, z_min = min(xs), (min(ys) + max(ys)) / 2.0, min(zs)

    out = []
    for x, y, z in remapped:
        nx = (x - x_min) * scale
        ny = (y - y_mid) * scale
        nz = (z - z_min) * scale
        if flip_length:
            nx = car_length - nx
        out.append((nx, ny, nz))
    return out


def write_stl_ascii(path, verts, faces, solid_name="car"):
    with open(path, "w") as f:
        f.write(f"solid {solid_name}\n")
        for a, b, c in faces:
            va, vb, vc = verts[a], verts[b], verts[c]
            e1 = (vb[0] - va[0], vb[1] - va[1], vb[2] - va[2])
            e2 = (vc[0] - va[0], vc[1] - va[1], vc[2] - va[2])
            n = (
                e1[1] * e2[2] - e1[2] * e2[1],
                e1[2] * e2[0] - e1[0] * e2[2],
                e1[0] * e2[1] - e1[1] * e2[0],
            )
            mag = (n[0] ** 2 + n[1] ** 2 + n[2] ** 2) ** 0.5
            if mag > 0:
                n = (n[0] / mag, n[1] / mag, n[2] / mag)
            else:
                n = (0.0, 0.0, 0.0)
            f.write(f"  facet normal {n[0]:.6e} {n[1]:.6e} {n[2]:.6e}\n")
            f.write("    outer loop\n")
            for v in (va, vb, vc):
                f.write(f"      vertex {v[0]:.6e} {v[1]:.6e} {v[2]:.6e}\n")
            f.write("    endloop\n")
            f.write("  endfacet\n")
        f.write(f"endsolid {solid_name}\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                  formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input_obj")
    ap.add_argument("output_stl")
    ap.add_argument("--length-axis", choices=list(AXES), default="x")
    ap.add_argument("--width-axis", choices=list(AXES), default="y")
    ap.add_argument("--height-axis", choices=list(AXES), default="z")
    ap.add_argument("--flip-length", action="store_true",
                     help="use if the nose ends up pointing -x instead of +x")
    ap.add_argument("--car-length", type=float, default=3.5,
                     help="normalized car length in meters (paper default 3.5)")
    args = ap.parse_args()

    verts, faces = parse_obj(args.input_obj)
    verts = remap_and_normalize(
        verts, args.length_axis, args.width_axis, args.height_axis,
        args.flip_length, args.car_length,
    )
    write_stl_ascii(args.output_stl, verts, faces)

    xs = [v[0] for v in verts]
    ys = [v[1] for v in verts]
    zs = [v[2] for v in verts]
    print(f"Wrote {args.output_stl}: {len(verts)} verts, {len(faces)} faces")
    print(f"  bbox x[{min(xs):.3f},{max(xs):.3f}] "
          f"y[{min(ys):.3f},{max(ys):.3f}] z[{min(zs):.3f},{max(zs):.3f}]")


if __name__ == "__main__":
    sys.exit(main())
