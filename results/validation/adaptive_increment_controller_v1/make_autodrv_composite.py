#!/usr/bin/env python3
"""Build a 2x2 composite from four per-cycle mesh+damage PNGs."""
from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("images", nargs=4)
    args = ap.parse_args()
    base = Path(args.dir)
    imgs = [Image.open(base / n).convert("RGB") for n in args.images]
    w, h = imgs[0].size
    canvas = Image.new("RGB", (w * 2, h * 2))
    for i, im in enumerate(imgs):
        canvas.paste(im, ((i % 2) * w, (i // 2) * h))
    canvas.save(base / args.out)
    print(f"COMPOSITE_OK {base / args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
