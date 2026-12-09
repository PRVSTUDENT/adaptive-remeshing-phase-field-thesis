#!/usr/bin/env python3
"""generate_animation.py: Assemble chronological PNG frames into portable MP4 (and optional GIF) animations."""
import glob
import os
import shutil
import subprocess


def build_animation_from_pngs(frame_glob, out_mp4, fps=6, out_gif=None):
    frames = sorted(glob.glob(frame_glob))
    if not frames:
        raise FileNotFoundError(f"No animation frames matched {frame_glob}")
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        os.makedirs(os.path.dirname(out_mp4), exist_ok=True)
        # Use concat demuxer so arbitrary sorted frame filenames work portably
        list_file = out_mp4 + ".frames.txt"
        with open(list_file, "w", encoding="utf-8") as fh:
            for fr in frames:
                fh.write(f"file '{os.path.abspath(fr)}'\nduration {1.0/float(fps):.6f}\n")
        cmd = [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", list_file, "-vsync", "vfr", "-pix_fmt", "yuv420p", out_mp4]
        p = subprocess.run(cmd, capture_output=True, text=True)
        os.remove(list_file)
        if p.returncode != 0:
            raise RuntimeError(f"ffmpeg failed (rc={p.returncode}): {p.stderr[:300]}")
        return out_mp4
    try:
        import imageio.v2 as imageio
        imgs = [imageio.imread(f) for f in frames]
        os.makedirs(os.path.dirname(out_mp4), exist_ok=True)
        if out_gif:
            imageio.mimsave(out_gif, imgs, fps=fps)
            return out_gif
        imageio.mimsave(out_mp4, imgs, fps=fps)
        return out_mp4
    except Exception as exc:
        raise RuntimeError(f"No video encoder available (ffmpeg missing and imageio failed: {exc})")
