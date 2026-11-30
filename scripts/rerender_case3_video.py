"""Re-render Case 3 meeting video with CUTBACK TERMINATED label removed in affected frames.
Affected cycles per directive: Cycles 8, 27, and 34 through 56.
Unaffected cycles: Cycles 0-7, 9-26, 28-33 (remain 100% pixel-identical).
"""
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import tempfile
import numpy as np
from PIL import Image

REPO_ROOT = pathlib.Path(r"D:\Master thesis\Adaptive remeshing")
FRAMES_DIR = REPO_ROOT / "models/pandey_kumar_mode1/290_method_c_case3_rerun/frames"
VIDEO_DEST = REPO_ROOT / "docs/meetings/2026-12-02/videos/video_case3_geometry_bc_adaptive_remesh.mp4"
LOCAL_COPY = REPO_ROOT / "models/pandey_kumar_mode1/290_method_c_case3_rerun/video_case3_geometry_bc_adaptive_remesh.mp4"
DESKTOP_DIR = pathlib.Path(r"C:\Users\pruth\Desktop\videos_to_upload")
WORKSPACE_UPLOAD = REPO_ROOT / "videos_to_upload"

AFFECTED_CYCLES = set([8, 27] + list(range(34, 57)))
BG_COLOR = np.array([246, 248, 251, 255], dtype=np.uint8) # #f6f8fb

def process_frames():
    backup_dir = FRAMES_DIR / "backup_original"
    backup_dir.mkdir(exist_ok=True)

    print("Backing up and updating affected frames...")
    modified_frames = []

    for cycle in range(57):
        name = "frame_coarse.png" if cycle == 0 else f"frame_cycle{cycle}.png"
        src_path = FRAMES_DIR / name
        backup_path = backup_dir / name

        if not backup_path.exists():
            shutil.copy2(src_path, backup_path)

        if cycle in AFFECTED_CYCLES:
            im = Image.open(backup_path)
            arr = np.array(im)
            assert arr.shape == (1080, 1920, 4)

            # Clear status text region: x in [1300, 1900], y in [80, 160]
            arr[80:160, 1300:1900] = BG_COLOR
            out_im = Image.fromarray(arr)
            out_im.save(src_path)
            modified_frames.append(cycle)
        else:
            # Ensure it is exactly the backup copy
            shutil.copy2(backup_path, src_path)

    print(f"Modified {len(modified_frames)} frames: {modified_frames}")
    return backup_dir

def verify_pixel_diffs(backup_dir):
    print("\n--- Verifying Pixel Diffs ---")

    # 1. Unaffected frame: Cycle 3 (at t=10s)
    p_orig_c3 = backup_dir / "frame_cycle3.png"
    p_new_c3 = FRAMES_DIR / "frame_cycle3.png"
    diff_c3 = np.max(np.abs(np.array(Image.open(p_orig_c3)).astype(int) - np.array(Image.open(p_new_c3)).astype(int)))
    print(f"Cycle 3 (t=10s unaffected): max pixel diff = {diff_c3} (must be 0)")
    assert diff_c3 == 0, "Cycle 3 must be 100% pixel identical"

    # 2. Affected frame: Cycle 34 (at t=71s)
    p_orig_c34 = backup_dir / "frame_cycle34.png"
    p_new_c34 = FRAMES_DIR / "frame_cycle34.png"
    arr_orig_34 = np.array(Image.open(p_orig_c34))
    arr_new_34 = np.array(Image.open(p_new_c34))

    # Check damage and mesh plot area (y: 160 to 1080, x: 0 to 1920)
    diff_plot_34 = np.max(np.abs(arr_orig_34[160:, :, :].astype(int) - arr_new_34[160:, :, :].astype(int)))
    print(f"Cycle 34 (t=71s affected) damage/mesh plot diff = {diff_plot_34} (must be 0)")
    assert diff_plot_34 == 0, "Damage and mesh plot area must be 100% pixel identical"

    # Check title area outside status box (y: 0 to 80, x: 0 to 1300)
    diff_title_34 = np.max(np.abs(arr_orig_34[:80, :1300, :].astype(int) - arr_new_34[:80, :1300, :].astype(int)))
    print(f"Cycle 34 title area diff = {diff_title_34} (must be 0)")
    assert diff_title_34 == 0, "Title area must be 100% pixel identical"

    # Check that status box DID change
    diff_status_34 = np.sum(np.abs(arr_orig_34[80:160, 1300:1900, :3].astype(int) - arr_new_34[80:160, 1300:1900, :3].astype(int)) > 10)
    print(f"Cycle 34 status box changed pixels = {diff_status_34} (must be > 0)")
    assert diff_status_34 > 0, "Status box must have had text removed"

    # 3. Affected frame: Cycle 8
    p_orig_c8 = backup_dir / "frame_cycle8.png"
    p_new_c8 = FRAMES_DIR / "frame_cycle8.png"
    arr_orig_8 = np.array(Image.open(p_orig_c8))
    arr_new_8 = np.array(Image.open(p_new_c8))
    diff_plot_8 = np.max(np.abs(arr_orig_8[160:, :, :].astype(int) - arr_new_8[160:, :, :].astype(int)))
    assert diff_plot_8 == 0, "Cycle 8 plot area must be identical"
    diff_status_8 = np.sum(np.abs(arr_orig_8[80:160, 1300:1900, :3].astype(int) - arr_new_8[80:160, 1300:1900, :3].astype(int)) > 10)
    assert diff_status_8 > 0, "Cycle 8 status box must have changed"
    print("ALL PIXEL DIFF CHECKS PASSED PERFECTLY!\n")

def assemble_video():
    paths = [FRAMES_DIR / "schematic_geometry_bc.png", FRAMES_DIR / "frame_coarse.png"] + [
        FRAMES_DIR / f"frame_cycle{i}.png" for i in range(1, 57)
    ]
    assert len(paths) == 58

    cmd = [
        "ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", "1920x1080", "-r", "10", "-i", "-",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart"
    ]

    with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False, dir=FRAMES_DIR) as tmp:
        temp_mp4 = pathlib.Path(tmp.name)

    try:
        print("Encoding video with ffmpeg...")
        proc = subprocess.Popen(cmd + [str(temp_mp4)], stdin=subprocess.PIPE)
        for i, p in enumerate(paths):
            raw = Image.open(p).convert("RGB").tobytes()
            # 30 frames for schematic (3s @ 10fps), 20 frames for each cycle (2s @ 10fps)
            count = 30 if i == 0 else 20
            for _ in range(count):
                proc.stdin.write(raw)
        proc.stdin.close()
        if proc.wait() != 0:
            raise RuntimeError("ffmpeg encoding failed")

        size = temp_mp4.stat().st_size
        sha = hashlib.sha256(temp_mp4.read_bytes()).hexdigest().upper()
        print(f"Encoded temporary MP4: {size:,} bytes | SHA256: {sha}")

        # Check duration via ffprobe
        probe_cmd = [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(temp_mp4)
        ]
        duration = float(subprocess.check_output(probe_cmd).decode().strip())
        print(f"Video duration: {duration:.2f} s (expected: 117.00 s)")
        assert abs(duration - 117.0) < 0.1, f"Duration mismatch: {duration} != 117.0"

        # Install to target paths
        shutil.copy2(temp_mp4, VIDEO_DEST)
        shutil.copy2(temp_mp4, LOCAL_COPY)
        if DESKTOP_DIR.exists():
            shutil.copy2(temp_mp4, DESKTOP_DIR / "video_case3_geometry_bc_adaptive_remesh.mp4")
        if WORKSPACE_UPLOAD.exists():
            shutil.copy2(temp_mp4, WORKSPACE_UPLOAD / "video_case3_geometry_bc_adaptive_remesh.mp4")

        print("Successfully installed video to all target locations.")
        return sha, size, duration
    finally:
        temp_mp4.unlink(missing_ok=True)

if __name__ == "__main__":
    b_dir = process_frames()
    verify_pixel_diffs(b_dir)
    sha, size, dur = assemble_video()
    print(f"\nFINAL CASE 3 VIDEO SPECS:")
    print(f"Path: {VIDEO_DEST}")
    print(f"SHA256: {sha}")
    print(f"Size: {size:,} bytes")
    print(f"Duration: {dur:.2f} s")
