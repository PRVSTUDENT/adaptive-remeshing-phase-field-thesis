import os
import glob
import hashlib
import subprocess

videos = sorted(glob.glob("docs/meetings/2026-12-02/videos/*.mp4"))
print("Found %d videos:" % len(videos))
for v in videos:
    size = os.path.getsize(v)
    sha = hashlib.sha256(open(v, "rb").read()).hexdigest()
    # probe with ffprobe
    cmd = ["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=width,height,codec_name", "-of", "default=noprint_wrappers=1", v]
    probe = subprocess.check_output(cmd).decode("utf-8").strip().replace("\n", ", ")
    print("%s | %d bytes | SHA256: %s | %s" % (os.path.basename(v), size, sha, probe))
