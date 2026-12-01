"""Patch Case 3 narrow-band normal input deck (Job 1425066) for full per-increment ODB output.

Revises ONLY the *OUTPUT, FIELD blocks in Step-1 and Step-2 so phase-field damage (SDV1)
and nodal displacements (U) are written at EVERY increment (FREQUENCY=1), preserving mesh
coordinates, element connectivity, boundary conditions, material properties, and solver settings.
Also generates a short 5-increment qualification copy (3 incs Step-1, 2 incs Step-2).
"""
import argparse
import os


OLD_BLOCK = (
    "*OUTPUT, FIELD, FREQUENCY=99999\n"
    "*NODE OUTPUT, NSET=N_RP\n"
    "U, RF\n"
    "*ELEMENT OUTPUT, ELSET=umatelem\n"
    "S, SDV"
)

NEW_BLOCK = (
    "*OUTPUT, FIELD, FREQUENCY=1\n"
    "*NODE OUTPUT, NSET=ALLNODES\n"
    "U\n"
    "*NODE OUTPUT, NSET=N_RP\n"
    "RF\n"
    "*ELEMENT OUTPUT, ELSET=umatelem\n"
    "S, SDV"
)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--dst", required=True)
    ap.add_argument("--qual-dst", required=True)
    args = ap.parse_args()

    text = open(args.src, "r", encoding="utf-8").read().replace("\r\n", "\n")
    count = text.count(OLD_BLOCK)
    if count != 2:
        raise RuntimeError(f"Expected exactly 2 *OUTPUT, FIELD blocks in {args.src}, found {count}")

    revised = text.replace(OLD_BLOCK, NEW_BLOCK)
    if revised.count("*OUTPUT, FIELD, FREQUENCY=1") != 2:
        raise RuntimeError("Failed to verify revised *OUTPUT, FIELD, FREQUENCY=1 count == 2")

    os.makedirs(os.path.dirname(os.path.abspath(args.dst)), exist_ok=True)
    with open(args.dst, "w", encoding="utf-8", newline="\n") as f:
        f.write(revised)

    # Qualification deck: identical mesh, BCs, UEL, and field outputs, capped at 3 Step-1 + 2 Step-2 incs
    qual = revised.replace(
        "*STEP, NAME=Step-1, NLGEOM=NO, INC=10000\n*STATIC\n0.02, 1.0, 1.0e-7, 0.02",
        "*STEP, NAME=Step-1, NLGEOM=NO, INC=10\n*STATIC\n0.02, 0.06, 1.0e-7, 0.02",
    )
    qual = qual.replace(
        "*STEP, NAME=Step-2, NLGEOM=NO, INC=20000\n*STATIC, RIKS\n0.002, 1.0, 1.0E-14, 0.05, 1.0",
        "*STEP, NAME=Step-2, NLGEOM=NO, INC=10\n*STATIC, RIKS\n0.002, 0.004, 1.0E-14, 0.002, 1.0",
    )
    if qual == revised:
        raise RuntimeError("Failed to apply qualification increment caps to Step-1 / Step-2")

    os.makedirs(os.path.dirname(os.path.abspath(args.qual_dst)), exist_ok=True)
    with open(args.qual_dst, "w", encoding="utf-8", newline="\n") as f:
        f.write(qual)

    print(f"Patched {args.dst} and {args.qual_dst} cleanly (2 field-output blocks updated).")


if __name__ == "__main__":
    main()
