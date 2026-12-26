# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Created by: Neutron.py
# Instagram: @neutron.py
# GitHub: github.com/Biswajit-sahoo-code
# Original project – Please credit the creator.
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""Render the painting film.  python render.py photo.png -o portrait.mp4"""
import argparse, subprocess, wave, os, tempfile
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from painter import Painter, STYLES

VW, VH, FPS = 1080, 1920, 30
CREAM = np.array([222, 235, 243], np.float32)   # BGR

def font(size, italic=True):
    names = ["/usr/share/fonts/truetype/google-fonts/Lora-%s.ttf" % ("Italic-Variable" if italic else "Variable"),
             "C:/Windows/Fonts/georgiai.ttf" if italic else "C:/Windows/Fonts/georgia.ttf",
             "/System/Library/Fonts/Supplemental/Georgia Italic.ttf", "DejaVuSerif.ttf"]
    for n in names:
        try:
            return ImageFont.truetype(n, size)
        except OSError:
            pass
    return ImageFont.load_default(size)

def text_layer(lines, pill=False):
    """lines: (text, size, y, rgb). Returns (bgr, alpha, y0)."""
    im = Image.new("RGBA", (VW, VH))
    d = ImageDraw.Draw(im)
    for text, size, y, rgb in lines:
        f = font(size)
        while d.textlength(text, font=f) > VW - 110:
            size -= 2
            f = font(size)
        w = d.textlength(text, font=f)
        x = (VW - w) / 2
        if pill:
            d.rounded_rectangle([x - 34, y - 18, x + w + 34, y + size * 1.4 + 8], 40, fill=(24, 16, 22, 185))
        d.text((x + 2, y + 3), text, font=f, fill=(0, 0, 0, 150))
        d.text((x, y), text, font=f, fill=rgb + (255,))
    box = im.getbbox()
    a = np.array(im.crop((0, box[1], VW, box[3])))
    return a[..., 2::-1].astype(np.float32), a[..., 3:].astype(np.float32) / 255, box[1]

def overlay(frame, layer, opacity):
    if opacity <= 0:
        return
    bgr, a, y = layer
    roi = frame[y:y + a.shape[0]]
    roi += (bgr - roi) * a * min(1, opacity)

def fade(t, a, b, d=.45):
    return max(0., min(1., (t - a) / d, (b - t) / d))

def sketch_strokes(p):
    g = cv2.bilateralFilter(p.gray, 9, 50, 7)
    edges = cv2.Canny(g, 35, 90) | cv2.Canny(cv2.GaussianBlur(g, (0, 0), 2.5), 20, 55)
    cs, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
    person = ~p.m["background"]
    cs = [c[:, 0] for c in cs if len(c) > 45]
    cs = [c for c in cs if person[c[:, 1], c[:, 0]].mean() > .5 or len(c) > 180]
    cs = sorted(cs, key=len, reverse=True)[:520]
    rng = np.random.default_rng(3)
    x, y, w, h = p.face
    lines = []
    def construct(cx, cy, ax, ay, a0, a1):
        t = np.linspace(a0, a1, 90)
        return np.stack([x + w * (cx + ax * np.cos(t)), y + h * (cy + ay * np.sin(t))], 1)
    lines += [(construct(.5, .48, .55, .65, -2, 4.6), 70), (construct(.5, .39, .55, .015, 3.14, 6.28), 60),
              (construct(.5, .5, .015, .6, -1.57, 1.57), 60)]
    for c in sorted(cs, key=lambda c: (int(c[:, 1].mean() // 260), c[:, 0].mean())):
        lines.append((c[::4] + rng.normal(0, .8, (len(c[::4]), 2)), int(rng.integers(120, 210))))
    return lines

class Film:
    def __init__(self, p, speed=1.0, progress=None):
        self.p, self.speed, self.progress = p, speed, progress
        H, W = p.H, p.W
        self.canvas = np.ones((H, W, 3), np.float32) * CREAM
        self.height = np.zeros((H, W), np.float32)
        self.cover = np.zeros((H, W), np.float32)
        self.pencil = np.zeros((H, W), np.uint8)

    def display(self, canvas, height, cover, sketch_fade):
        relief = cv2.Sobel(height, cv2.CV_32F, 1, 0) + cv2.Sobel(height, cv2.CV_32F, 0, 1)
        lit = 1 - np.clip(relief * .045 * self.p.st["relief"], -.13, .13)
        ink = 1 - self.pencil.astype(np.float32) / 255 * .8 * sketch_fade * (1 - .85 * cover)
        return canvas * self.p.paper * (lit * ink)[..., None]

    def embroidery(self):
        top = cv2.morphologyEx(self.p.gray, cv2.MORPH_TOPHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13)))
        return (top > 22) & self.p.m["clothes"]

    def plan(self):
        """Stroke lists are built lazily, so detail passes can look at the current canvas."""
        P = self.p.strokes
        return [  # name, seconds, stroke builder
            ("Background", 4.5, lambda: P("background", 30, 4, jitter=30, sigma=9) + P("background", 15, 4, jitter=30, alpha=.9, spacing=1.15)
                                        + P("background", 7, 3, jitter=20, only_error=48, canvas=self.canvas)),
            ("Hair", 6.0, lambda: P("hair", 16, 6, sigma=9, jitter=14) + P("hair", 8, 8, jitter=18, sigma=7, spacing=1.15)
                                  + P("hair", 3, 14, alpha=.75, jitter=26, sigma=5, spacing=2.6)),
            ("Skin & features", 7.5, lambda: P("face", 14, 2, jitter=7, sigma=8) + P("face", 8, 3, alpha=.85, jitter=10, spacing=1.1)
                                  + P("face", 4.5, 3, alpha=.7, jitter=8, sigma=3, spacing=1.2)
                                  + P("features", 3, 3, alpha=.92, jitter=5, sigma=2, spacing=.9)
                                  + P("features", 1.7, 3, jitter=4, sigma=1.5, only_error=16, canvas=self.canvas)),
            ("Clothing & jewellery", 4.5, lambda: P("clothes", 17, 5, sigma=12, jitter=18) + P("clothes", 9, 5, jitter=24, spacing=1.1)
                                  + P("clothes", 3.5, 3, jitter=14, sigma=2, only_error=30, canvas=self.canvas)
                                  + P(self.embroidery(), 2.2, 3, jitter=8, sigma=2, spacing=1.3)),
            ("Finishing touches", 4.0, lambda: P(~self.p.m["face"], 4, 4, alpha=.85, jitter=18, sigma=3,
                                  only_error=45, canvas=self.canvas)
                                  + P("face", 2.6, 3, alpha=.55, jitter=4, sigma=2, only_error=18, canvas=self.canvas)
                                  + P("features", 1.6, 3, alpha=.85, jitter=3, sigma=1.5, only_error=15, canvas=self.canvas)),
        ]

def brush(frame, x, y, size, col, *_):
    """Mouse pointer painting, with a wet dab of the current colour at its tip."""
    cv2.circle(frame, (int(x), int(y)), int(np.clip(size, 5, 24)), col, -1, cv2.LINE_AA)
    q = np.array([(0, 0), (0, 21), (5, 16.5), (8.5, 25), (12.5, 23.3), (9, 15), (16, 14.5)]) * 3.6 + (x, y)
    cv2.fillPoly(frame, [(q + (6, 10)).astype(np.int32)], (30, 22, 25), cv2.LINE_AA)
    cv2.fillPoly(frame, [q.astype(np.int32)], (255, 255, 255), cv2.LINE_AA)
    cv2.polylines(frame, [q.astype(np.int32)], True, (20, 20, 20), 3, cv2.LINE_AA)

def music(path, dur, paint_from, paint_to):
    """Original music-box/pad score plus soft brush swishes, synthesised from scratch."""
    sr = 44100
    out = np.zeros(int(sr * (dur + 3)), np.float32)
    def note(f, t, length, vol, attack):
        n = np.arange(int(sr * length)) / sr
        env = np.minimum(1, n / attack) * np.exp(-n * 3 / length)
        s = (np.sin(2 * np.pi * f * n) + .25 * np.sin(4 * np.pi * f * n) + .08 * np.sin(6 * np.pi * f * n)) * env * vol
        i = int(t * sr)
        s = s[:len(out) - i]
        out[i:i + len(s)] += s.astype(np.float32)
    chords = [(48, 55, 64, 71), (45, 52, 60, 67), (41, 48, 57, 64), (43, 50, 59, 62)]
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)
    beat = 0.375
    for bar in range(int(dur / (beat * 8)) + 1):
        ch, t0 = chords[bar % 4], bar * beat * 8
        if t0 >= dur:
            break
        for m in ch[:3]:
            note(hz(m), t0, 3.6, .07, .6)
        for i, k in enumerate((0, 1, 2, 3, 2, 1, 3, 2)):
            note(hz(ch[k] + 12), t0 + i * beat, 1.4, .09 if i % 2 == 0 else .06, .006)
    rng = np.random.default_rng(5)
    t = paint_from
    while t < paint_to:
        n = int(sr * rng.uniform(.14, .3))
        s = np.convolve(rng.standard_normal(n), np.ones(9) / 9, "same")
        s = np.diff(s, prepend=0) * np.sin(np.linspace(0, np.pi, n)) ** 2 * .12
        i = int(t * sr)
        out[i:i + n] += s.astype(np.float32)
        t += rng.uniform(.25, .5)
    out = out[:int(sr * dur)]
    out *= np.minimum(1, np.minimum(np.arange(len(out)) / sr, (len(out) - np.arange(len(out))) / sr / 2))
    out *= .8 / (np.abs(out).max() + 1e-6)
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((out * 32767).astype(np.int16).tobytes())

def render(photo, out="portrait.mp4", style="oil_pastel", intensity=1.0, speed=1.0, face=None,
           still=None, progress=None, audio=None):
    """Generator: yields (fraction, preview_bgr_or_None) while writing the video."""
    p = Painter(photo, style, intensity, face)
    film = Film(p, speed)
    H, W = p.H, p.W
    ox, oy = (VW - W) // 2, 170 + (1600 - H) // 2
    T = lambda s: s / speed                      # speed scales painting stages only
    intro, sk, reveal, cta = 0.6, 0.0, 4.5, 0.0
    stages = film.plan()
    total = intro + sk + sum(T(s[1]) for s in stages) + reveal + cta
    paint_end = total - reveal - cta
    tmp = tempfile.mkdtemp()
    wav = audio or os.path.join(tmp, "score.wav")
    if not audio:
        music(wav, total, intro, paint_end)
    enc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{VW}x{VH}", "-r", str(FPS), "-i", "-", "-stream_loop", "-1", "-i", wav, "-c:v", "libx264",
        "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
        "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)

    # gallery-wall backdrop with frame shadow
    yy, xx = np.mgrid[:VH, :VW].astype(np.float32)
    vig = 1 - .55 * (((xx - VW / 2) / VW) ** 2 + ((yy - VH / 2) / VH) ** 2)
    back = np.ones((VH, VW, 3), np.float32) * [44, 30, 36] * vig[..., None]
    sh = np.zeros((VH, VW), np.float32)
    cv2.rectangle(sh, (ox, oy + 18), (ox + W + 8, oy + H + 24), 1, -1)
    back *= 1 - .6 * cv2.GaussianBlur(sh, (0, 0), 18)[..., None]
    back = back.astype(np.float32)

    white, gold = (255, 248, 238), (255, 210, 140)
    title = text_layer([("Every face tells a story...", 66, 62, white)])
    on_blank = text_layer([("Every face tells a story...", 68, oy + H // 2 - 50, (80, 55, 60))])
    captions = []
    cap = lambda s, txt: captions.append((s, s + 3, text_layer([(txt, 50, oy + H - 130, white)], pill=True)))
    cap(intro + .3, "It starts with a single stroke...")
    cap(intro + sk + T(10.8), "Thousands of strokes. One beautiful portrait.")
    cap(intro + sk + T(22.7), "Some moments deserve to be painted.")
    final = text_layer([("Your photograph. Your masterpiece.", 58, oy + H - 140, white)], pill=True)
    ask = text_layer([("Want to see yourself", 78, 660, white), ("as a painting?", 78, 760, white)])
    button = text_layer([("Create yours     ", 70, 960, (45, 20, 35))])
    social = text_layer([("Comment  •  Save  •  Share", 48, 1150, gold)])

    fx, fy, fw, fh = p.face
    full = (W / 2, H / 2, 1.0)
    face_c = (fx + fw * .5, fy + fh * .55)
    a = intro + sk
    d = [T(s[1]) for s in stages]
    hs, fs = a + d[0], a + d[0] + d[1]
    cs = fs + d[2]
    keys = [(0, full), (intro, full), (hs, full),
            (hs + d[1] * .4, (fx + fw * .1, fy + fh * .5, 1.65)), (hs + d[1] * .65, (fx + fw * .1, fy + fh * .9, 1.65)),
            (fs, full), (fs + d[2] * .2, (*face_c, 1.6)), (fs + d[2] * .5, (*face_c, 1.75)),
            (fs + d[2] * .65, (fx + fw * .5, fy + fh * .42, 2.5)), (fs + d[2] * .92, (fx + fw * .5, fy + fh * .55, 2.2)),
            (cs + d[3] * .15, full), (cs + d[3] * .55, (W * .62, H * .78, 1.45)), (cs + d[3], full),
            (paint_end, (*face_c, 1.2)), (paint_end + .8, (*face_c, 1.45)), (paint_end + 2.8, full), (total, full)]

    def camera(t):
        for (t0, a0), (t1, a1) in zip(keys, keys[1:]):
            if t0 <= t <= t1:
                k = (t - t0) / max(t1 - t0, 1e-6)
                k = k * k * (3 - 2 * k)
                cx, cy, z = np.array(a0) * (1 - k) + np.array(a1) * k
                break
        else:
            cx, cy, z = full
        cx = np.clip(cx, W / 2 / z, W - W / 2 / z)
        cy = np.clip(cy, H / 2 / z, H - H / 2 / z)
        return np.float32([[z, 0, W / 2 - z * cx], [0, z, H / 2 - z * cy]])

    brush_pos = np.array([W * .8, H * .9])
    frame_no, n_total = 0, int(total * FPS)

    def emit(t, shown, label, tip=None, size=10, col=(60, 60, 60), pencil=False):
        nonlocal brush_pos, frame_no
        M = camera(t)
        view = cv2.warpAffine(shown, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        fr = back.copy()
        roi = fr[oy:oy + H, ox:ox + W]
        roi[:] = view
        if tip is not None:
            brush_pos = brush_pos * .5 + np.asarray(tip) * .5
            q = M[:, :2] @ brush_pos + M[:, 2]
            if -20 < q[0] < W + 20 and -20 < q[1] < H + 20:
                brush(fr, q[0] + ox, q[1] + oy, size * M[0, 0], col, pencil, np.sin(t * 9) * .09)
        if paint_end < t < paint_end + 2.8:                   # light sweep over finished art
            s = (t - paint_end - .6) / 1.8
            band = np.exp(-(((xx[oy:oy + H, ox:ox + W] - ox) + (yy[oy:oy + H, ox:ox + W] - oy) * .4
                             - s * (W + H * .4)) / 90) ** 2)
            roi += band[..., None] * 55
        out8 = np.clip(fr, 0, 255).astype(np.uint8)
        enc.stdin.write(out8.tobytes())
        frame_no += 1
        return out8

    def tick(img):
        return (frame_no / n_total, img if frame_no % 30 == 1 else None)

    now = lambda: frame_no / FPS
    blank = film.display(film.canvas, film.height, film.cover, 0)
    while now() < intro:
        yield tick(emit(now(), blank, None))

    for si, (label, _, build) in enumerate(stages):
        strokes = build()
        n, done = int(d[si] * FPS), 0
        for i in range(n):
            goal = int(round(len(strokes) * ((i + 1) / n) ** 2.3))   # slow first strokes, then a flurry
            for s in strokes[done:goal]:
                p.stamp(film.canvas, film.height, film.cover, s)
            done = max(done, goal)
            cv, ht, co = film.canvas, film.height, film.cover
            tip, size, col = None, 8, (80, 80, 80)
            if done < len(strokes):                                  # the stroke under the brush, growing
                frac = (len(strokes) * ((i + 1) / n) ** 2.3 - done) + .5
                frac = min(1, max(.15, frac if done < 60 else (i % 4 + 1) / 4))
                s = strokes[done]
                cv, ht, co = cv.copy(), ht.copy(), co.copy()
                p.stamp(cv, ht, co, s, frac)
                tip = s[0][min(len(s[0]) - 1, int(len(s[0]) * frac))]
                size, col = s[1] * 1.3, tuple(float(v) for v in s[2])
            sfade = 1 - (i / n) if si == len(stages) - 1 else 1
            sfade = 0 if si == len(stages) - 1 and i == n - 1 else sfade
            yield tick(emit(now(), film.display(cv, ht, co, sfade), label, tip, size, col))
        for s in strokes[done:]:
            p.stamp(film.canvas, film.height, film.cover, s)

    art = film.display(film.canvas, film.height, film.cover, 0)
    cv2.imwrite(still or os.path.splitext(out)[0] + "_painting.png", np.clip(art, 0, 255).astype(np.uint8))
    while frame_no < n_total:
        yield tick(emit(now(), art, None))
    enc.stdin.close()
    if enc.wait():
        raise RuntimeError("ffmpeg failed")
    yield 1.0, np.clip(art, 0, 255).astype(np.uint8)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("photo")
    ap.add_argument("-o", "--out", default="portrait.mp4")
    ap.add_argument("--style", choices=STYLES, default="oil_pastel")
    ap.add_argument("--intensity", type=float, default=1.0, help="stroke density, 0.6-1.6")
    ap.add_argument("--speed", type=float, default=1.0, help="painting speed, 0.7-2.0")
    ap.add_argument("--face", help="x,y,w,h on the resized painting, if detection fails")
    ap.add_argument("--audio", help="your own royalty-free music file")
    a = ap.parse_args()
    face = tuple(map(int, a.face.split(","))) if a.face else None
    last = -1
    for frac, _ in render(a.photo, a.out, a.style, a.intensity, a.speed, face, audio=a.audio):
        if int(frac * 10) > last:
            last = int(frac * 10)
            print(f"{last * 10}%", flush=True)
    print("Saved", a.out)
