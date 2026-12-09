#!/usr/bin/env python3
"""generate_animation.py (RELEASE-G11): Chronologically ordered frame-list -> portable H.264 MP4."""
import os
import shutil
import subprocess


def build_animation_from_ordered_frames(ordered_png_paths, out_mp4, fps=4):
    if fps <= 0:
        raise ValueError(f"FPS must be positive, got {fps}")
    if not ordered_png_paths:
        raise ValueError("Empty ordered frame list")
    for p in ordered_png_paths:
        if not os.path.isfile(p):
            raise FileNotFoundError(f"Missing animation frame: {p}")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found on PATH; install ffmpeg to encode MP4 animations")
    os.makedirs(os.path.dirname(out_mp4), exist_ok=True)
    list_file = out_mp4 + ".concat.txt"
    dur = 1.0 / float(fps)
    with open(list_file, "w", encoding="utf-8") as fh:
        for fr in ordered_png_paths:
            esc = os.path.abspath(fr).replace("\\", "/").replace("'", "'\\''")
            fh.write(f"file '{esc}'\nduration {dur:.6f}\n")
        # Duplicate final frame for ffmpeg concat demuxer compatibility
        last_esc = os.path.abspath(ordered_png_paths[-1]).replace("\\", "/").replace("'", "'\\''")
        fh.write(f"file '{last_esc}'\n")
    # Ensure even pixel dimensions for yuv420p compatibility
    cmd = [
        ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", list_file,
        "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        out_mp4,
    ]
    p = subprocess.run(cmd, capture_output=True, text=True)
    if os.path.isfile(list_file):
        os.remove(list_file)
    if p.returncode != 0 or not os.path.isfile(out_mp4) or os.path.getsize(out_mp4) == 0:
        raise RuntimeError(f"ffmpeg failed (rc={p.returncode}): {p.stderr[-400:]}")
    return out_mp4
