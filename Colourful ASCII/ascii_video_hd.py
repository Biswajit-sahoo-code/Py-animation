#!/usr/bin/env python3
"""Convert a video to colourful ASCII video (keeps audio).
Needs: pip install opencv-python numpy pillow ; ffmpeg on PATH
Usage: python ascii_video.py input.mp4 output.mp4 --cols 320
"""
import argparse, subprocess
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

CHARS = " .:-=+*cs#%@"   # dark -> bright
CW, CH = 6, 10           # size of one character cell in pixels

def load_font():
    for name in ("DejaVuSansMono-Bold.ttf", "consolab.ttf", "Menlo.ttc", "cour.ttf"):
        try:
            return ImageFont.truetype(name, 10)
        except OSError:
            pass
    return ImageFont.load_default()

def build_atlas():
    font, atlas = load_font(), []
    for ch in CHARS:
        img = Image.new("L", (CW, CH), 0)
        ImageDraw.Draw(img).text((0, -1), ch, fill=255, font=font)
        atlas.append(np.array(img, dtype=np.float32) / 255)
    return np.stack(atlas)

def to_ascii(frame, atlas, cols, rows):
    small = cv2.resize(frame, (cols, rows), interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    idx = (gray.astype(np.float32) / 256 * len(CHARS)).astype(int)

    # boost saturation and brightness so colours pop
    hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV).astype(np.float32)
    hsv[..., 1] = np.clip(hsv[..., 1] * 1.4, 0, 255)
    hsv[..., 2] = np.clip(hsv[..., 2] * 1.3 + 30, 0, 255)
    colour = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR).astype(np.float32)

    mask = atlas[idx].transpose(0, 2, 1, 3).reshape(rows * CH, cols * CW, 1)
    big = np.repeat(np.repeat(colour, CH, axis=0), CW, axis=1)
    # faint colour behind each character makes the picture look more real
    return (big * (0.3 + 0.7 * mask)).astype(np.uint8)

def main():
    p = argparse.ArgumentParser()
    p.add_argument("input")
    p.add_argument("output", nargs="?", default="ascii_hd.mp4")
    p.add_argument("--cols", type=int, default=320, help="characters per row")
    a = p.parse_args()

    cap = cv2.VideoCapture(a.input)
    if not cap.isOpened():
        raise SystemExit("Cannot open input video")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    w, h = cap.get(cv2.CAP_PROP_FRAME_WIDTH), cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
    ok, frame = cap.read()
    if not ok:
        raise SystemExit("No frames found")
    h, w = frame.shape[:2]            # respects phone rotation
    cols = a.cols
    rows = max(1, round(cols * h / w * CW / CH))
    out_w, out_h = cols * CW, rows * CH
    out_w += out_w % 2
    out_h += out_h % 2

    ff = subprocess.Popen([
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{out_w}x{out_h}", "-r", str(fps), "-i", "-",
        "-i", a.input, "-map", "0:v", "-map", "1:a?",
        "-c:v", "libx264", "-crf", "22", "-preset", "medium", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-shortest", a.output], stdin=subprocess.PIPE)

    atlas, n = build_atlas(), 0
    while ok:
        art = to_ascii(frame, atlas, cols, rows)
        art = cv2.copyMakeBorder(art, 0, out_h - art.shape[0], 0, out_w - art.shape[1], cv2.BORDER_CONSTANT)
        ff.stdin.write(art.tobytes())
        n += 1
        ok, frame = cap.read()
    cap.release()
    ff.stdin.close()
    if ff.wait():
        raise SystemExit("ffmpeg failed")
    print(f"Done: {n} frames -> {a.output} ({out_w}x{out_h})")

if __name__ == "__main__":
    main()
