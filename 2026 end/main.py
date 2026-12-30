# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Created by: Neutron.py
# Instagram: @neutron.py
# GitHub: github.com/Biswajit-sahoo-code
# Original project – Please credit the creator.
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

"""THE LAST PAGE - render the film.  Usage: python main.py  [--preview 1 5 12] [--workers N]"""
import argparse, os, shutil, subprocess, sys, time
from multiprocessing import Pool
import cv2
import audio
from engine import W, H, FPS, DUR
from scenes import render_frame

OUT = "output"
CHUNK = 48  # frames per segment (2 s); finished segments are reused, so renders can resume

def ffmpeg_cmd():
    exe = shutil.which("ffmpeg")
    if not exe:
        sys.exit("FFmpeg not found. Install it and make sure it is on your PATH (see README).")
    return exe

def render_chunk(k):
    path = f"{OUT}/parts/{k:03d}.mp4"
    if os.path.exists(path): return k
    cv2.setNumThreads(1)
    p = subprocess.Popen([ffmpeg_cmd(), "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "19",
        "-pix_fmt", "yuv420p", path + ".tmp.mp4"], stdin=subprocess.PIPE)
    for i in range(k*CHUNK, min((k+1)*CHUNK, int(DUR*FPS))):
        p.stdin.write(render_frame(i).tobytes())
    p.stdin.close()
    if p.wait(): raise RuntimeError(f"FFmpeg failed on segment {k}")
    os.replace(path + ".tmp.mp4", path)
    return k

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", nargs="+", type=float, help="save PNG stills at these times (s)")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument("--clean", action="store_true", help="discard cached segments (use after editing code)")
    a = ap.parse_args()
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    if a.clean: shutil.rmtree(f"{OUT}/parts", ignore_errors=True)
    os.makedirs(f"{OUT}/parts", exist_ok=True)
    if a.preview:
        for t in a.preview:
            t0 = time.time()
            cv2.imwrite(f"{OUT}/still_{t:05.2f}.png", render_frame(int(t*FPS))[..., ::-1])
            print(f"t={t}s rendered in {time.time()-t0:.2f}s")
        return
    n = -(-int(DUR*FPS) // CHUNK)
    with Pool(a.workers) as pool:
        for done, k in enumerate(pool.imap_unordered(render_chunk, range(n)), 1):
            print(f"segment {done}/{n} ready", flush=True)
    audio.build(f"{OUT}/soundtrack.wav")
    with open(f"{OUT}/parts/list.txt", "w") as f:
        f.writelines(f"file '{k:03d}.mp4'\n" for k in range(n))
    subprocess.run([ffmpeg_cmd(), "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", f"{OUT}/parts/list.txt",
        "-i", f"{OUT}/soundtrack.wav", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest",
        "-movflags", "+faststart", f"{OUT}/the_last_page.mp4"], check=True)
    print(f"Done: {OUT}/the_last_page.mp4")

if __name__ == "__main__":
    main()
