#!/usr/bin/env python3
"""
Birthday wish animation: a pink/white 3D fly-through of floating messages
("Happy birthday", "I love you", "You mean so much to me", "Forever 💖") with
giant words whizzing past the camera, glowing bloom and a swerving camera.

Usage:
    python birthday_animation.py                      # -> birthday_animation.mp4
    python birthday_animation.py --name "Priya"       # "Happy birthday Priya"
    python birthday_animation.py --audio music.mp3    # mux a soundtrack
    python birthday_animation.py --preview 2.0 9.5    # save PNG frames at these seconds

Requires: numpy, opencv-python, pillow, and ffmpeg on PATH (for H.264 + audio).
"""
import argparse
import math
import os
import subprocess
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

# ----------------------------------------------------------------------------
# Settings
# ----------------------------------------------------------------------------
W, H = 960, 720            # output size
FPS = 30
DURATION = 19.4            # seconds
SPEED = 2.5                # camera forward speed (world units / second)
TUNNEL_LEN = 70.0          # depth of the repeating tunnel
N_ITEMS = 340              # number of floating small items
N_STARS = 160              # tiny white dots
FOCAL = 0.9 * W
SEED = 7

PINK = (255, 126, 182)     # RGB
PALE_PINK = (255, 178, 214)
WHITE = (255, 255, 255)

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
    "C:/Windows/Fonts/timesbd.ttf",
    "/System/Library/Fonts/Supplemental/Times New Roman Bold.ttf",
    "/Library/Fonts/Times New Roman Bold.ttf",
]


def find_font():
    for p in FONT_CANDIDATES:
        if os.path.exists(p):
            return p
    raise SystemExit("No bold serif font found - edit FONT_CANDIDATES.")


# ----------------------------------------------------------------------------
# Sprite creation (premultiplied BGR uint8 images + mip pyramid)
# ----------------------------------------------------------------------------
SS = 4  # supersampling for icons


def heart_points(cx, cy, size):
    t = np.linspace(0, 2 * np.pi, 120)
    x = 16 * np.sin(t) ** 3
    y = -(13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t))
    s = size / 34.0
    return [(cx + a * s, cy + b * s) for a, b in zip(x, y)]


def draw_heart(img, cx, cy, size, top=(255, 112, 150), bottom=(238, 70, 112)):
    """Gradient heart drawn into an RGBA PIL image."""
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).polygon(heart_points(cx, cy, size), fill=255)
    grad = Image.new("RGBA", img.size)
    gd = ImageDraw.Draw(grad)
    y0, y1 = int(cy - size * 0.55), int(cy + size * 0.55)
    for y in range(max(0, y0), min(img.size[1], y1)):
        k = (y - y0) / max(1, y1 - y0)
        c = tuple(int(top[i] * (1 - k) + bottom[i] * k) for i in range(3)) + (255,)
        gd.line([(0, y), (img.size[0], y)], fill=c)
    img.paste(grad, (0, 0), mask)
    # soft highlight
    hl = Image.new("L", img.size, 0)
    ImageDraw.Draw(hl).ellipse(
        [cx - size * 0.38, cy - size * 0.42, cx - size * 0.08, cy - size * 0.18], fill=120)
    img.paste(Image.new("RGBA", img.size, (255, 200, 215, 255)), (0, 0), hl)


def draw_sparkle(d, cx, cy, r, color=(255, 224, 70, 255)):
    pts = []
    for i in range(8):
        a = i * math.pi / 4 - math.pi / 2
        rr = r if i % 2 == 0 else r * 0.28
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    d.polygon(pts, fill=color)


def icon_sparkling_heart(px):
    s = px * SS
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    draw_heart(img, s * 0.46, s * 0.55, s * 0.62)
    d = ImageDraw.Draw(img)
    draw_sparkle(d, s * 0.80, s * 0.20, s * 0.17)
    draw_sparkle(d, s * 0.16, s * 0.28, s * 0.10)
    draw_sparkle(d, s * 0.84, s * 0.78, s * 0.08)
    return img.resize((px, px), Image.LANCZOS)


def icon_revolving_hearts(px):
    s = px * SS
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([s * 0.06, s * 0.36, s * 0.94, s * 0.78], outline=(255, 214, 230, 255),
              width=int(s * 0.055))
    draw_heart(img, s * 0.30, s * 0.64, s * 0.40)
    draw_heart(img, s * 0.66, s * 0.38, s * 0.46)
    return img.resize((px, px), Image.LANCZOS)


def pil_to_premult_bgr(img_rgba):
    a = np.asarray(img_rgba).astype(np.float32)
    alpha = a[..., 3:4] / 255.0
    rgb = a[..., :3] * alpha
    return np.ascontiguousarray(rgb[..., ::-1].astype(np.uint8))


def build_pyramid(img):
    levels = [img]
    while min(levels[-1].shape[:2]) > 8:
        h, w = levels[-1].shape[:2]
        levels.append(cv2.resize(levels[-1], (max(1, w // 2), max(1, h // 2)),
                                 interpolation=cv2.INTER_AREA))
    return levels


def text_sprite(text, color, font_path, size=220, icon=None):
    font = ImageFont.truetype(font_path, size)
    l, t, r, b = font.getbbox(text)
    pad = int(size * 0.08)
    ih = int(size * 0.95) if icon else 0
    gap = int(size * 0.12) if icon else 0
    w = (r - l) + 2 * pad + (ih + gap if icon else 0)
    h = int(size * 1.15)
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.text((pad - l, int(size * 0.12) - t * 0 ), text, font=font, fill=color + (255,))
    if icon is not None:
        icon_img = icon(ih)
        img.alpha_composite(icon_img, (pad + (r - l) + gap, int(size * 0.14)))
    return build_pyramid(pil_to_premult_bgr(img))


def icon_sprite(icon, size=220):
    return build_pyramid(pil_to_premult_bgr(icon(size)))


# ----------------------------------------------------------------------------
# Scene
# ----------------------------------------------------------------------------
class Item:
    __slots__ = ("sprite", "x", "y", "z0", "h", "aspect", "phase", "fixed", "alpha")

    def __init__(self, sprite, x, y, z0, h, phase, fixed=False):
        self.sprite = sprite
        self.x, self.y, self.z0, self.h = x, y, z0, h
        self.aspect = sprite[0].shape[1] / sprite[0].shape[0]
        self.phase = phase
        self.alpha = None
        self.fixed = fixed  # giant "fly-by" items do not wrap around


def build_scene(name, rng):
    font = find_font()
    birthday = "Happy birthday" + (f" {name}" if name else "")
    phrases = {
        "bday": birthday,
        "love": "I love you",
        "mean": "You mean so much to me",
    }
    sprites = {}
    for key, txt in phrases.items():
        for cname, col in (("w", WHITE), ("p", PINK), ("pp", PALE_PINK)):
            sprites[(key, cname)] = text_sprite(txt, col, font)
    for cname, col in (("w", WHITE), ("p", PINK), ("pp", PALE_PINK)):
        sprites[("forever", cname)] = text_sprite("Forever", col, font,
                                                  icon=icon_sparkling_heart)
    sprites[("spark", "")] = icon_sprite(icon_sparkling_heart)
    sprites[("rev", "")] = icon_sprite(icon_revolving_hearts)

    kinds = ["bday", "love", "mean", "forever", "spark", "rev"]
    weights = np.array([0.22, 0.24, 0.20, 0.17, 0.08, 0.09])
    items = []

    placed = []  # (x, y, z, half_w, half_h) of already placed items
    attempts = 0
    while len(items) < N_ITEMS and attempts < N_ITEMS * 120:
        attempts += 1
        k = rng.choice(kinds, p=weights)
        if k in ("spark", "rev"):
            sp = sprites[(k, "")]
            h = rng.uniform(0.22, 0.45)
        else:
            c = "w" if rng.random() < 0.55 else "p"
            sp = sprites[(k, c)]
            h = rng.uniform(0.20, 0.46)
        x, y, z = rng.uniform(-16, 16), rng.uniform(-10, 10), rng.uniform(0.5, TUNNEL_LEN)
        hw = h * sp[0].shape[1] / sp[0].shape[0] / 2 * 1.1 + 0.08
        hh = h / 2 * 1.3 + 0.06
        # keep a clear gap to neighbours at similar depth (and a bigger one in x,y overall)
        ok = True
        for (px, py, pz, pw, ph) in placed:
            dz = abs(z - pz)
            dz = min(dz, TUNNEL_LEN - dz)
            grow = 0.45 + 0.02 * dz          # farther apart in depth -> projections drift, keep more room
            if abs(x - px) < (hw + pw) * grow and abs(y - py) < (hh + ph) * grow:
                ok = False
                break
        if not ok:
            continue
        placed.append((x, y, z, hw, hh))
        items.append(Item(sp, x, y, z, h, rng.uniform(0, 2 * math.pi)))

    # Giant words that rush past the camera at chosen moments (time, kind, colour, x, y, height)
    # (time of closest pass, phrase, colour, x shift, y shift, height) - alternating
    # high / low / left / right so no two zoom-ins travel along the same line
    giants = [
        (1.20, "mean", "p", 0.35, -0.22, 0.50),
        (9.20, "love", "w", -0.30, 0.25, 0.48),
        (11.0, "love", "pp", 0.45, -0.28, 0.55),
        (12.8, "bday", "p", -0.40, 0.22, 0.50),
        (14.6, "mean", "p", 0.30, 0.30, 0.46),
        (16.4, "bday", "w", -0.25, -0.26, 0.52),
        (18.2, "mean", "pp", 0.40, 0.18, 0.48),
    ]
    for (t, k, c, x, y, h) in giants:
        sp = sprites[(k, c)]
        asp = sp[0].shape[1] / sp[0].shape[0]
        # shift so that some word fragment, not the text centre, passes the lens
        x += x * asp * h * 0.9 + rng.uniform(-0.15, 0.15) * asp * h
        items.append(Item(sp, x, y * 1.0, SPEED * t + 1.3, h, 0.0, fixed=True))
    return items


def camera_angles(t):
    """yaw, pitch, roll in radians. Calm drift, plus a big swerve between ~2.8 s and ~8 s."""
    def ease(x, a, b):
        u = min(max((x - a) / (b - a), 0.0), 1.0)
        return u * u * (3 - 2 * u)
    A = ease(t, 2.6, 3.6) * (1 - ease(t, 7.4, 8.4))
    yaw = 0.04 * math.sin(0.7 * t) + A * 0.55 * math.sin(0.9 * (t - 2.7) + 0.3)
    pitch = 0.03 * math.sin(0.5 * t + 1) + A * 0.32 * math.sin(0.7 * (t - 2.7) + 1.0)
    roll = 0.02 * math.sin(0.4 * t) + A * 0.16 * math.sin(0.55 * t)
    return yaw, pitch, roll


def rot_matrix(yaw, pitch, roll):
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)
    cr, sr = math.cos(roll), math.sin(roll)
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Rx = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]])
    Rz = np.array([[cr, -sr, 0], [sr, cr, 0], [0, 0, 1]])
    return Rz @ Rx @ Ry


# ----------------------------------------------------------------------------
# Rendering
# ----------------------------------------------------------------------------
def render_frame(t, items, stars, bg_phase, dt=1.0 / FPS):
    canvas = np.zeros((H, W, 3), np.float32)
    R = rot_matrix(*camera_angles(t))
    cx, cy = W / 2, H / 2

    # ---- stars (tiny dots)
    for sx, sy, sz in stars:
        zr = (sz - SPEED * t) % TUNNEL_LEN
        p = R @ np.array([sx, sy, zr])
        if p[2] < 0.3:
            continue
        u, v = int(cx + FOCAL * p[0] / p[2]), int(cy + FOCAL * p[1] / p[2])
        if 0 <= u < W and 0 <= v < H:
            a = 0.8 * min(1.0, (TUNNEL_LEN - zr) / 12.0)
            canvas[v, u] += 255 * a

    # ---- items, far to near
    order = []
    for it in items:
        zr = (it.z0 - SPEED * t) if it.fixed else (it.z0 - SPEED * t) % TUNNEL_LEN
        order.append((zr, it))
    order.sort(key=lambda a: -a[0])

    # pass 1: project everything
    cand = []
    for zr, it in order:
        if zr < 0.25 or zr > TUNNEL_LEN:
            continue
        bob = 0.12 * math.sin(1.3 * t + it.phase)
        hw, hh = it.h * it.aspect / 2, it.h / 2
        cxw, cyw = it.x, it.y + bob
        corners = np.array([
            [cxw - hw, cyw - hh, zr],
            [cxw + hw, cyw - hh, zr],
            [cxw + hw, cyw + hh, zr],
            [cxw - hw, cyw + hh, zr],
        ])
        pc = corners @ R.T
        if np.any(pc[:, 2] < 0.12):
            continue
        dst = np.stack([cx + FOCAL * pc[:, 0] / pc[:, 2],
                        cy + FOCAL * pc[:, 1] / pc[:, 2]], 1).astype(np.float32)
        bx0, by0 = dst[:, 0].min(), dst[:, 1].min()
        bx1, by1 = dst[:, 0].max(), dst[:, 1].max()
        if bx1 < 0 or by1 < 0 or bx0 > W or by0 > H:
            continue
        left_h = np.linalg.norm(dst[3] - dst[0])
        right_h = np.linalg.norm(dst[2] - dst[1])
        dst_h = max(1.0, (left_h + right_h) / 2)
        if dst_h < 2:
            continue
        cand.append((zr, it, dst, (bx0, by0, bx1, by1), dst_h))

    # pass 2: nearest first - an item that would be covered by a nearer, visible one fades out
    keep = np.zeros((0, 4), np.float32)
    for zr, it, dst, (bx0, by0, bx1, by1), dst_h in sorted(cand, key=lambda c: c[0]):
        visible = True
        if len(keep):
            iw = np.minimum(keep[:, 2], bx1) - np.maximum(keep[:, 0], bx0)
            ih = np.minimum(keep[:, 3], by1) - np.maximum(keep[:, 1], by0)
            inter = np.clip(iw, 0, None) * np.clip(ih, 0, None)
            area = max(1.0, (bx1 - bx0) * (by1 - by0))
            pass  # overlaps between small words are fine - they just glow together
        target = 1.0 if visible else 0.0
        if it.alpha is None:
            it.alpha = target
        else:
            it.alpha += float(np.clip(target - it.alpha, -4.0 * dt, 4.0 * dt))
        if visible:
            keep = np.vstack([keep, [bx0, by0, bx1, by1]])

    # pass 3: draw far to near
    for zr, it, dst, _bb, dst_h in sorted(cand, key=lambda c: -c[0]):
        if it.alpha is None or it.alpha < 0.02:
            continue
        x0, y0 = int(np.floor(dst[:, 0].min())), int(np.floor(dst[:, 1].min()))
        x1, y1 = int(np.ceil(dst[:, 0].max())), int(np.ceil(dst[:, 1].max()))
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, W), min(y1, H)
        if x1 - x0 < 1 or y1 - y0 < 1:
            continue
        lvl = int(max(0, math.floor(math.log2(it.sprite[0].shape[0] / dst_h))))
        lvl = min(lvl, len(it.sprite) - 1)
        img = it.sprite[lvl]
        sh, sw = img.shape[:2]
        src = np.float32([[0, 0], [sw, 0], [sw, sh], [0, sh]])
        M = cv2.getPerspectiveTransform(src, dst - np.float32([x0, y0]))
        patch = cv2.warpPerspective(img, M, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR,
                                    borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        fade_far = min(1.0, (TUNNEL_LEN - zr) / 12.0)
        fade_near = min(1.0, (zr - 0.25) / 0.35)
        canvas[y0:y1, x0:x1] += patch.astype(np.float32) * (fade_far * fade_near * it.alpha)

    canvas = np.clip(canvas, 0, 255)

    # ---- bloom / glow (tight white-pink halo + wide pink haze)
    small = cv2.resize(canvas, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    tight = cv2.GaussianBlur(canvas, (0, 0), 4)
    haze = cv2.GaussianBlur(small, (0, 0), 6)
    haze = cv2.resize(haze, (W, H), interpolation=cv2.INTER_LINEAR)
    lum = haze.mean(axis=2, keepdims=True)
    tint = np.array([0.95, 0.30, 0.75], np.float32)          # BGR -> pink
    out = canvas + 0.40 * tight * np.array([0.9, 0.55, 1.0], np.float32) \
        + 0.75 * lum * tint
    return np.clip(out, 0, 255).astype(np.uint8)


def make_stars(rng):
    return [(rng.uniform(-14, 14), rng.uniform(-10, 10), rng.uniform(0, TUNNEL_LEN))
            for _ in range(N_STARS)]


# ----------------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="birthday_animation.mp4")
    ap.add_argument("--name", default="", help="Optional name -> 'Happy birthday <name>'")
    ap.add_argument("--audio", default=None, help="Optional audio file to add")
    ap.add_argument("--preview", nargs="*", type=float, default=None,
                    help="Only save PNG frames at these times (seconds)")
    args = ap.parse_args()

    rng = np.random.default_rng(SEED)
    items = build_scene(args.name.strip(), rng)
    stars = make_stars(rng)

    if args.preview is not None:
        for t in args.preview:
            for it in items:
                it.alpha = None
            cv2.imwrite(f"preview_{t:05.2f}.png", render_frame(t, items, stars, 0))
        return

    n_frames = int(round(DURATION * FPS))
    tmp = args.out + ".tmp.mp4"
    vw = cv2.VideoWriter(tmp, cv2.VideoWriter_fourcc(*"mp4v"), FPS, (W, H))
    for i in range(n_frames):
        vw.write(render_frame(i / FPS, items, stars, 0))
        if i % 30 == 0:
            print(f"frame {i}/{n_frames}", file=sys.stderr)
    vw.release()

    cmd = ["ffmpeg", "-y", "-v", "error", "-i", tmp]
    if args.audio:
        cmd += ["-i", args.audio, "-map", "0:v", "-map", "1:a", "-shortest", "-c:a", "aac"]
    cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-movflags", "+faststart",
            args.out]
    subprocess.run(cmd, check=True)
    os.remove(tmp)
    print("saved", args.out)


if __name__ == "__main__":
    main()
