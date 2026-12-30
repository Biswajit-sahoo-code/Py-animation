# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Created by: Neutron.py
# Instagram: @neutron.py
# GitHub: github.com/Biswajit-sahoo-code
# Original project – Please credit the creator.
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

"""Reusable engine: maths, camera, page deformation, compositing, typography, lighting."""
import os, functools
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont

W, H, FPS, DUR, FOCAL = 1080, 1920, 24, 25.0, 2000.0
HERE = os.path.dirname(os.path.abspath(__file__))
GOLD = (255, 196, 104)
IVORY = (236, 226, 200)
INK = (42, 36, 33)

clamp = lambda x, a=0.0, b=1.0: max(a, min(b, x))
lerp = lambda a, b, t: a + (b - a) * t
def ease(t): t = clamp(t); return t * t * (3 - 2 * t)
def seg(t, a, b): return ease((t - a) / (b - a))
def window(t, a, b, fi=0.35, fo=0.35): return min(seg(t, a, a + fi), 1 - seg(t, b - fo, b))

def keyframes(t, keys):
    """Eased interpolation through [(time, (values...)), ...]."""
    if t <= keys[0][0]: return keys[0][1]
    for (a, va), (b, vb) in zip(keys, keys[1:]):
        if t <= b:
            u = seg(t, a, b)
            return tuple(lerp(x, y, u) for x, y in zip(va, vb))
    return keys[-1][1]

def noise(w, h, cell, seed):
    r = np.random.default_rng(seed)
    small = r.random((max(2, h // cell), max(2, w // cell))).astype(np.float32)
    return cv2.resize(small, (w, h), interpolation=cv2.INTER_CUBIC)

# ---------------- camera ----------------
class Camera:
    """Pinhole camera orbiting a target. World: x right, y down, z away."""
    def __init__(self, x=0, y=0, dist=2800, pitch=0.0, yaw=0.0, roll=0.0):
        cp, sp, cy, sy, cr, sr = np.cos(pitch), np.sin(pitch), np.cos(yaw), np.sin(yaw), np.cos(roll), np.sin(roll)
        rx = np.array([[1, 0, 0], [0, cp, sp], [0, -sp, cp]])
        ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
        rz = np.array([[cr, -sr, 0], [sr, cr, 0], [0, 0, 1]])
        self.R = rz @ rx @ ry
        self.target, self.dist = np.array([x, y, 0.0]), dist

    def project(self, pts):
        p = (np.asarray(pts, float) - self.target) @ self.R.T
        z = np.maximum(p[:, 2] + self.dist, 50.0)
        return np.stack([FOCAL * p[:, 0] / z + W / 2, FOCAL * p[:, 1] / z + H / 2], 1).astype(np.float32)

def rect3(x0, y0, x1, y1, z=0.0):
    return [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]

# ---------------- compositing ----------------
def warp_quad(frame, tex, quad, shade=1.0, alpha=1.0):
    """Perspective-map an RGB/RGBA uint8 texture onto a screen quad (TL,TR,BR,BL)."""
    if alpha <= 0.003: return
    quad = np.asarray(quad, np.float32)
    x0, y0 = np.floor(quad.min(0)).astype(int); x1, y1 = np.ceil(quad.max(0)).astype(int) + 1
    x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, W), min(y1, H)
    if x1 - x0 < 1 or y1 - y0 < 1: return
    th, tw = tex.shape[:2]
    src = np.float32([[0, 0], [tw, 0], [tw, th], [0, th]])
    M = cv2.getPerspectiveTransform(src, quad - np.float32([x0, y0]))
    size = (x1 - x0, y1 - y0)
    col = cv2.warpPerspective(tex, M, size, flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    cover = np.zeros(size[::-1], np.uint8)
    cv2.fillConvexPoly(cover, np.round((quad - [x0, y0]) * 8).astype(np.int32), 255, cv2.LINE_AA, 3)
    a = cover.astype(np.float32) * (alpha / 255.0)
    if tex.shape[2] == 4: a *= col[..., 3] * (1 / 255.0)
    roi = frame[y0:y1, x0:x1]
    a = a[..., None]
    roi += (col[..., :3].astype(np.float32) * (shade / 255.0) - roi) * a

def sprite(frame, rgba, cx, cy, scale=1.0, angle=0.0, alpha=1.0, shade=1.0, anchor=(0.5, 0.5)):
    h, w = rgba.shape[:2]
    ax, ay = anchor[0] * w, anchor[1] * h
    c, s = np.cos(angle) * scale, np.sin(angle) * scale
    pts = np.float32([[0, 0], [w, 0], [w, h], [0, h]]) - [ax, ay]
    quad = pts @ np.float32([[c, s], [-s, c]]) + [cx, cy]
    warp_quad(frame, rgba, quad, shade, alpha)

def page_turn(frame, cam, front, back, theta, pw=700, ph=1000, z0=0.0, strips=22, curl=0.9, glow=0.0):
    """Physically styled page bend: the free edge lags behind the hinge."""
    s = np.linspace(0, pw, strips + 1)
    phi = theta - curl * np.sin(theta) * (s / pw)
    ds = pw / strips
    mid = (phi[1:] + phi[:-1]) / 2
    xs = np.r_[0, np.cumsum(np.cos(mid) * ds)]
    zs = z0 - np.r_[0, np.cumsum(np.sin(mid) * ds)]
    items = []
    for i in range(strips):
        q = [(xs[i], -ph / 2, zs[i]), (xs[i+1], -ph / 2, zs[i+1]), (xs[i+1], ph / 2, zs[i+1]), (xs[i], ph / 2, zs[i])]
        depth = (np.array(q) - cam.target) @ cam.R[2]
        items.append((depth.mean(), i, cam.project(q)))
    for _, i, q in sorted(items, key=lambda k: -k[0]):
        is_front = (q[1, 0] - q[0, 0]) > 0
        tex = front if is_front else back
        tw = tex.shape[1]
        a, b = int(i * tw / strips), int((i + 1) * tw / strips)
        if is_front:
            piece = tex[:, a:b + 1]
        else:  # back face is read from the other side
            piece = tex[:, max(tw - b - 1, 0):tw - a]
            q = q[[1, 0, 3, 2]]
        shade = 0.5 + 0.5 * abs(np.cos(mid[i])) + glow
        warp_quad(frame, piece, q, shade)

def add_light(frame, x, y, radius, color=GOLD, strength=1.0):
    """Additive radial light, computed only where it lands."""
    if strength <= 0.003 or radius < 2: return
    x0, y0, x1, y1 = max(int(x - radius), 0), max(int(y - radius), 0), min(int(x + radius), W), min(int(y + radius), H)
    if x1 <= x0 or y1 <= y0: return
    yy, xx = np.ogrid[y0:y1, x0:x1]
    d = np.sqrt(((xx - x) ** 2 + (yy - y) ** 2).astype(np.float32)) / radius
    fall = np.clip(1 - d, 0, 1) ** 2.4
    frame[y0:y1, x0:x1] += fall[..., None] * (np.float32(color) / 255 * strength)

def particles(frame, pts, sizes, bright, color=GOLD):
    """Glowing particle system rendered to a half-resolution additive layer."""
    layer = np.zeros((H // 2, W // 2), np.float32)
    for (x, y), r, b in zip(pts, sizes, bright):
        if b > 0.01 and -20 < x < W + 20 and -20 < y < H + 20:
            cv2.circle(layer, (int(x * 8), int(y * 8)), max(4, int(r * 8)), float(b), -1, cv2.LINE_AA, 4)
    glow = layer + cv2.GaussianBlur(layer, (0, 0), 5) * 1.6
    glow = cv2.resize(glow, (W, H))
    frame += glow[..., None] * (np.float32(color) / 255)

# ---------------- typography ----------------
@functools.lru_cache(maxsize=None)
def font(name, size, weight=500):
    f = ImageFont.truetype(os.path.join(HERE, "fonts", name), size)
    try: f.set_variation_by_axes([weight])
    except Exception: pass
    return f

@functools.lru_cache(maxsize=None)
def text_mask(text, name, size, weight=500, spacing=0):
    f, pad = font(name, size, weight), size // 2 + 10
    width = int(sum(f.getlength(c) + spacing for c in text) if spacing else f.getlength(text))
    img = Image.new("L", (width + pad * 2, int(size * 1.35) + pad * 2), 0)
    d = ImageDraw.Draw(img)
    if spacing:
        x = pad
        for c in text:
            d.text((x, pad), c, font=f, fill=255); x += f.getlength(c) + spacing
    else:
        d.text((pad, pad), text, font=f, fill=255)
    return np.array(img)

def stamp(frame, mask, cx, cy, color, alpha=1.0, shadow=0.0, glow=0.0, reveal=1.0):
    """Composite a text/shape mask, with write-on wipe, soft shadow and gold glow."""
    if alpha <= 0.003 or reveal <= 0: return
    h, w = mask.shape
    x, y = int(cx - w / 2), int(cy - h / 2)
    m = mask.astype(np.float32) / 255
    if reveal < 1:
        m *= np.clip((reveal * (w + 80) - np.arange(w)) / 80, 0, 1).astype(np.float32)
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, H)
    if x1 <= x0 or y1 <= y0: return
    m = m[y0 - y:y1 - y, x0 - x:x1 - x]
    roi = frame[y0:y1, x0:x1]
    if shadow:
        sh = np.clip(cv2.GaussianBlur(m, (0, 0), 14) * 3.0, 0, 1)
        roi *= 1 - (sh * shadow * alpha)[..., None]
    if glow:
        g = cv2.GaussianBlur(m, (0, 0), 12) * 2.2
        roi += g[..., None] * (np.float32(GOLD) / 255 * glow * alpha)
    roi += (np.float32(color) / 255 - roi) * (m * alpha)[..., None]

# ---------------- lens / film ----------------
@functools.lru_cache(maxsize=None)
def _vignette():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = ((xx - W / 2) / (W * 0.78)) ** 2 + ((yy - H / 2) / (H * 0.68)) ** 2
    return np.clip(1.08 - d * 0.62, 0, 1)[..., None]

@functools.lru_cache(maxsize=None)
def _grain():
    r = np.random.default_rng(7)
    return [cv2.resize(r.normal(0, 0.018, (H // 2, W // 2)).astype(np.float32), (W, H))[..., None] for _ in range(6)]

@functools.lru_cache(maxsize=None)
def _dof_mask():
    y = np.abs(np.arange(H, dtype=np.float32) - H * 0.5) / (H * 0.5)
    m = np.clip((y - 0.22) / 0.35, 0, 1)
    m[1610:1810] = 0  # keep the caption band sharp
    return m[:, None, None]

def finish(frame, i, dof=0.0, bloom=0.55):
    """Depth of field, bloom, vignette and grain."""
    if dof > 0.01:
        soft = cv2.resize(cv2.GaussianBlur(cv2.resize(frame, (W // 4, H // 4)), (0, 0), 2.2), (W, H))
        frame += (soft - frame) * (_dof_mask() * dof)
    small = cv2.resize(frame, (W // 8, H // 8), interpolation=cv2.INTER_AREA)
    bright = cv2.GaussianBlur(np.maximum(small - 0.72, 0), (0, 0), 5)
    frame += cv2.resize(bright, (W, H)) * bloom
    frame *= _vignette()
    frame += _grain()[i % 6]
    return (np.clip(frame, 0, 1) * 255).astype(np.uint8)
