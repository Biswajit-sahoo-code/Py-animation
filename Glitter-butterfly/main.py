# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Created by: Neutron.py
# Instagram: @neutron.py
# GitHub: github.com/Biswajit-sahoo-code
# Original project – Please credit the creator.
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Entry point: renders every frame in parallel and pipes the pixels into ffmpeg.
import argparse, os, subprocess, time
from multiprocessing import Pool, cpu_count
import cv2, numpy as np
import imageio_ffmpeg
from scenes import Renderer, TOTAL, FPS

# Each worker process keeps one Renderer, so textures and particles are built only once.
_R = None
def _init():
    global _R; _R = Renderer()
# Render a single frame number inside a worker.
def _work(f):
    return _R.render(f)

# Read the command line, then render either one preview frame or a range of frames.
def main():
    ap = argparse.ArgumentParser(description="Render the blue butterfly animation")
    ap.add_argument('-o','--output', default='butterfly.mp4')
    ap.add_argument('--workers', type=int, default=max(1,min(4,cpu_count()-1)))
    ap.add_argument('--frame', type=int, help='render a single frame to PNG')
    ap.add_argument('--start', type=int, default=0, help='first frame')
    ap.add_argument('--end', type=int, default=TOTAL, help='one past the last frame')
    args = ap.parse_args()
    # Preview mode: save one PNG and stop.
    if args.frame is not None:
        _init(); cv2.imwrite(f'frame_{args.frame:03d}.png', _work(args.frame)); return
    # ffmpeg settings: raw BGR frames come in on stdin, H.264 MP4 goes out.
    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), '-y', '-loglevel','error', '-f','rawvideo', '-pix_fmt','bgr24',
           '-s','1280x720', '-r',str(FPS), '-i','-', '-an', '-c:v','libx264', '-preset','medium',
           '-crf','18', '-pix_fmt','yuv420p', '-movflags','+faststart', args.output]
    enc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    # imap returns frames in order, so they can be written straight to the encoder.
    start = time.time()
    with Pool(args.workers, initializer=_init) as pool:
        for i, frame in enumerate(pool.imap(_work, range(args.start,args.end), chunksize=2)):
            enc.stdin.write(frame.tobytes())
            if i % 30 == 29 or i == args.end-args.start-1:
                print(f'{i+1}/{args.end-args.start} frames, {time.time()-start:.0f}s', flush=True)
    # Closing the pipe lets ffmpeg finish the file.
    enc.stdin.close()
    if enc.wait() != 0: raise SystemExit('ffmpeg failed')
    print('Saved', os.path.abspath(args.output))

# The guard is required for multiprocessing on Windows.
if __name__ == '__main__':
    main()
