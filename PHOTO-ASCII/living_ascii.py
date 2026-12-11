#!/usr/bin/env python3
"""
LIVING ASCII  -  a photo made of thousands of tiny characters that
fly in, assemble into the picture, and react to your mouse cursor.

Install :  pip install -r requirements.txt     (pygame, numpy, pillow)
Run     :  python living_ascii.py                 (uses ./photo.png)
           python living_ascii.py path/to/me.png  (any image you like)
           python living_ascii.py me.png --pick-eyes   (click the eyes yourself, saved for next time)

The portrait blinks by itself every few seconds. It finds the eyes by itself: saved clicks (me.eyes.json) -> MediaPipe face landmarks
(pip install mediapipe, optional) -> otherwise no blinking.

Controls
    move mouse ........ characters get pushed away + swirl around the cursor
    left click ........ shock-wave burst
    hold right click .. pull characters toward the cursor (black-hole)
    mouse wheel ....... bigger / smaller influence radius
    R ................. replay the intro animation
    S ................. save a screenshot
    H ................. show / hide help text
    ESC / Q ........... quit
"""

import json
import math
import os
import sys
import urllib.request

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

# =====================================================================
#  SETTINGS  (play with these!)
# =====================================================================
IMAGE_PATH = "photo.png"        # default image (or pass a path as argument)
WIN_W, WIN_H = 900, 900         # window size in pixels
FPS = 60

# --- characters ------------------------------------------------------
CELL_W, CELL_H = 6, 9           # size of one character cell (smaller = more detail, slower)
FONT_SIZE = 11                  # glyph size, should fit inside the cell
RAMP = " .:-=+*#%@"             # dark -> bright characters
SHADES = 8                      # brightness levels per character
BG_COLOR = (6, 7, 10)
BASE_COLOR = (236, 240, 255)    # resting characters
ACCENT_COLOR = (255, 190, 90)   # characters that are currently displaced

# --- picture / tone mapping -------------------------------------------
FILL = 0.98                     # portrait size relative to the window (0-1)
MIN_BRIGHTNESS = 0.10           # cells darker than this stay empty (black background)
GAMMA = 0.85                    # <1 brightens midtones
LOCAL_CONTRAST = 0.5            # 0 = off, 1 = max (brings out facial detail)
VIGNETTE = 0.7                  # dim everything away from the face (0 = off)
VIGNETTE_CENTER = (0.48, 0.55)  # where the face is, as fractions of the photo (x, y)
DIM_GREEN = 0.8                 # dim green foliage behind the subject (0 = off)
CIRCLE_CROP = False             # True = keep only a circular part of the photo

# --- blinking ---------------------------------------------------------
BLINK = True
BLINK_EVERY = (7.0, 14.0)       # seconds between blinks (random)
BLINK_SECONDS = 0.22            # how long one blink lasts
# where the eyes are, as fractions of the square photo:
#   None  = automatic -> saved <photo>.eyes.json, else MediaPipe face landmarks, else no blinking
#   [(centre x, centre y, half width, half height), ...] = your own numbers
#   []    = never blink
EYES = None
FACE_MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/face_landmarker/"
                  "face_landmarker/float16/1/face_landmarker.task")
FACE_MODEL_PATH = os.path.join(os.path.expanduser("~"), ".cache", "living_ascii", "face_landmarker.task")

# physics (tuned for 60 fps; everything is scaled by the frame time)
SPRING = 0.040                  # pull back to home position
DAMPING = 0.82                  # velocity kept per frame (lower = more friction)
MOUSE_RADIUS = 120              # influence radius in px
REPEL = 4.2                     # push strength
SWIRL = 1.6                     # sideways swirl around the cursor
DRAG = 0.10                     # how much a fast mouse drags characters along
BURST = 30.0                    # left-click shock-wave strength
ATTRACT = 3.0                   # right-click pull strength
INTRO_SECONDS = 2.2             # how long the "assemble" sweep takes
# =====================================================================


# ---------------------------------------------------------------------
#  1.  IMAGE  ->  brightness grids (eyes open / eyes closed)
# ---------------------------------------------------------------------
def load_square(path):
    img = Image.open(path).convert("RGB")
    w, h = img.size
    side = min(w, h)                       # centre-crop to a square, nothing gets stretched
    return img.crop(((w - side) // 2, (h - side) // 2,
                     (w - side) // 2 + side, (h - side) // 2 + side))


def tone_map(img, cols, rows, stretch=None):
    """RGB image -> (rows, cols) brightness 0..1 (+ the tone stretch that was used)."""
    gray = ImageOps.grayscale(img).filter(ImageFilter.GaussianBlur(1))
    small = gray.resize((cols, rows), Image.LANCZOS)
    b = np.asarray(small, dtype=np.float32) / 255.0

    # local contrast: makes eyes, lips, edges pop instead of one flat grey
    if LOCAL_CONTRAST > 0:
        big = np.asarray(small.filter(ImageFilter.GaussianBlur(10)), dtype=np.float32) / 255.0
        b = np.clip(b * (1 - LOCAL_CONTRAST) + (0.5 + (b - big) * 2.2) * LOCAL_CONTRAST, 0, 1)

    # stretch tones, gamma, gentle S-curve
    lo, hi = stretch if stretch else np.percentile(b, [3, 99.5])
    b = np.clip((b - lo) / max(hi - lo, 1e-3), 0, 1) ** GAMMA
    b = b * 0.6 + (b * b * (3 - 2 * b)) * 0.4

    # dim green foliage so the subject stands out
    if DIM_GREEN > 0:
        hsv = np.asarray(img.resize((cols, rows), Image.LANCZOS).convert("HSV"), dtype=np.float32)
        hue, sat = hsv[..., 0] * 360 / 255, hsv[..., 1] / 255
        green = np.clip((hue - 55) / 25, 0, 1) * np.clip((170 - hue) / 25, 0, 1) * np.clip((sat - 0.15) / 0.2, 0, 1)
        b *= 1.0 - DIM_GREEN * green

    yy, xx = np.mgrid[0:rows, 0:cols]
    r = np.hypot((xx + 0.5) / cols - 0.5, (yy + 0.5) / rows - 0.5)

    # vignette around the face: dim the background so the subject stands out
    rv = np.hypot((xx + 0.5) / cols - VIGNETTE_CENTER[0], (yy + 0.5) / rows - VIGNETTE_CENTER[1])
    t = np.clip((rv - 0.2) / 0.32, 0, 1)
    b *= 1.0 - VIGNETTE * (t * t * (3 - 2 * t))

    if CIRCLE_CROP:
        b *= np.clip((0.485 - r) / 0.015, 0, 1)   # soft circular edge
    return b, (lo, hi)


def image_to_grid(path, cols, rows):
    return tone_map(load_square(path), cols, rows)[0]


def closed_eyes_image(img, eyes):
    """Same photo with the eyes shut: skin painted over each eye + a lash line."""
    w, h = img.size
    out = img.copy()
    for cx, cy, rx, ry in eyes:
        X, Y, RX, RY = cx * w, cy * h, rx * w, ry * h
        # skin colour = small patch of cheek just below the eye
        px, py = int(X), int(min(Y + RY * 2.3, h - 4))
        skin = tuple(int(v) for v in np.asarray(img.crop((px - 5, py - 5, px + 5, py + 5))).reshape(-1, 3).mean(0))
        mask = Image.new("L", img.size, 0)
        ImageDraw.Draw(mask).ellipse((X - RX * 1.12, Y - RY * 1.25, X + RX * 1.12, Y + RY * 1.25), fill=255)
        mask = mask.filter(ImageFilter.GaussianBlur(RY * 0.35))
        out = Image.composite(Image.new("RGB", img.size, skin), out, mask)
        # lash line: a shallow curve that sags in the middle
        d = ImageDraw.Draw(out)
        pts = [(X + u * RX, Y + RY * (0.25 + 0.45 * (1 - u * u))) for u in np.linspace(-1, 1, 24)]
        d.line(pts, fill=tuple(int(c * 0.55) for c in skin), width=max(2, int(RY * 0.16)))
    return out


def lid_grid(cols, rows, eyes):
    """-1 outside the eyes; inside, 0 (top of the eye) .. 1 (bottom) - the lid sweeps through it."""
    v = np.full((rows, cols), -1.0, dtype=np.float32)
    yy, xx = np.mgrid[0:rows, 0:cols]
    for cx, cy, rx, ry in eyes:
        dx = (xx + 0.5) / cols - cx
        dy = (yy + 0.5) / rows - cy
        inside = (dx / (rx * 1.1)) ** 2 + (dy / (ry * 1.3)) ** 2 < 1
        v[inside] = np.clip((dy / (ry * 1.3) + 1) / 2, 0, 1)[inside]
    return v


def make_blink(path, cols, rows, eyes=None):
    """-> (closed_eyes_grid, lid_grid), tone-matched to the open-eyes grid."""
    eyes = resolve_eyes(path) if eyes is None else eyes
    img = load_square(path)
    _, stretch = tone_map(img, cols, rows)
    closed, _ = tone_map(closed_eyes_image(img, eyes), cols, rows, stretch)
    return closed, lid_grid(cols, rows, eyes)


# ---------------------------------------------------------------------
#  1b. FINDING THE EYES  (saved clicks -> MediaPipe -> none)
# ---------------------------------------------------------------------
# MediaPipe face-mesh landmark indices that outline each eye
_EYE_A = [33, 7, 163, 144, 145, 153, 154, 155, 133, 173, 157, 158, 159, 160, 161, 246]
_EYE_B = [362, 382, 381, 380, 374, 373, 390, 249, 263, 466, 388, 387, 386, 385, 384, 398]


def eyes_from_points(point_sets):
    """[[(x, y), ...] per eye] (fractions of the photo) -> [(cx, cy, half_w, half_h), ...]"""
    out = []
    for pts in point_sets:
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        rx = (max(xs) - min(xs)) / 2 * 1.05
        ry = max((max(ys) - min(ys)) / 2 * 1.1, rx * 0.42)
        out.append(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, rx, ry))
    return out


def eyes_from_clicks(points, size):
    """pairs of clicks (left corner, right corner of an eye) in pixels -> eyes list."""
    eyes = []
    for i in range(0, len(points) - 1, 2):
        (x0, y0), (x1, y1) = points[i], points[i + 1]
        rx = math.hypot(x1 - x0, y1 - y0) / 2 / size
        eyes.append(((x0 + x1) / 2 / size, (y0 + y1) / 2 / size, rx, rx * 0.45))
    return eyes


def eyes_file(path):
    return os.path.splitext(path)[0] + ".eyes.json"


def save_eyes_file(path, eyes):
    with open(eyes_file(path), "w") as f:
        json.dump({"eyes": [list(map(float, e)) for e in eyes]}, f, indent=1)


def load_eyes_file(path):
    try:
        with open(eyes_file(path)) as f:
            return [tuple(e) for e in json.load(f)["eyes"]]
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _plausible(eyes):
    return len(eyes) > 0 and all(0 < cx < 1 and 0 < cy < 1 and 0.008 < rx < 0.2 for cx, cy, rx, _ in eyes)


def _tasks_landmarks(mp, arr):
    """newer MediaPipe (Tasks API) - needs a small model file, downloaded once."""
    from mediapipe.tasks import python as mpt
    from mediapipe.tasks.python import vision
    if not os.path.exists(FACE_MODEL_PATH):
        os.makedirs(os.path.dirname(FACE_MODEL_PATH), exist_ok=True)
        print("[eyes] downloading the face model once (~4 MB) ...")
        urllib.request.urlretrieve(FACE_MODEL_URL, FACE_MODEL_PATH)
    opts = vision.FaceLandmarkerOptions(
        base_options=mpt.BaseOptions(model_asset_path=FACE_MODEL_PATH),
        num_faces=1, min_face_detection_confidence=0.3)
    with vision.FaceLandmarker.create_from_options(opts) as landmarker:
        res = landmarker.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=arr))
    return res.face_landmarks[0] if res.face_landmarks else None


def detect_eyes(img):
    """Find both eyes with MediaPipe (old or new API). Returns [] if anything goes wrong."""
    try:
        import mediapipe as mp
    except ImportError:
        print("[eyes] mediapipe is not installed (pip install mediapipe)")
        return []
    arr = np.ascontiguousarray(np.asarray(img.convert("RGB")))
    try:
        if hasattr(mp, "solutions"):                       # older MediaPipe
            with mp.solutions.face_mesh.FaceMesh(static_image_mode=True, max_num_faces=1,
                                                 min_detection_confidence=0.3) as fm:
                res = fm.process(arr)
            lms = res.multi_face_landmarks[0].landmark if res.multi_face_landmarks else None
        else:                                              # newer MediaPipe
            lms = _tasks_landmarks(mp, arr)
    except Exception as e:                                 # no model / no internet / odd image
        print(f"[eyes] MediaPipe could not run: {e}")
        return []
    if not lms:
        print("[eyes] no face found in the photo")
        return []
    eyes = eyes_from_points([[(lms[i].x, lms[i].y) for i in idx] for idx in (_EYE_A, _EYE_B)])
    return eyes if _plausible(eyes) else []


def resolve_eyes(path):
    """EYES setting -> saved clicks -> MediaPipe -> [] (no blinking)."""
    if EYES is not None:
        return list(EYES)
    saved = load_eyes_file(path)
    if saved:
        return saved
    eyes = detect_eyes(load_square(path))
    if eyes:
        print("[eyes] found the eyes automatically")
        return eyes
    print("[eyes] eyes not found -> no blinking.  Fix it with:  python living_ascii.py "
          f"{os.path.basename(path)} --pick-eyes")
    return []


def pick_eyes(path):
    """Tiny pygame window: click the LEFT then RIGHT corner of each eye, press ENTER."""
    import pygame
    size = 760
    pygame.init()
    screen = pygame.display.set_mode((size, size + 64))
    pygame.display.set_caption("Pick the eyes")
    font = pygame.font.SysFont("consolas,menlo,dejavusansmono,monospace", 16)
    img = load_square(path).resize((size, size), Image.LANCZOS)
    photo = pygame.image.fromstring(img.tobytes(), img.size, "RGB")
    prompts = ["eye 1: click its LEFT corner", "eye 1: click its RIGHT corner",
               "eye 2: click its LEFT corner", "eye 2: click its RIGHT corner"]
    pts, done = [], False
    while not done:
        for e in pygame.event.get():
            if e.type == pygame.QUIT or (e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE):
                pygame.quit()
                return None
            if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and e.pos[1] < size and len(pts) < 4:
                pts.append(e.pos)
            if e.type == pygame.KEYDOWN:
                if e.key == pygame.K_BACKSPACE and pts:
                    pts.pop()
                if e.key in (pygame.K_RETURN, pygame.K_KP_ENTER) and len(pts) >= 2:
                    done = True
        screen.blit(photo, (0, 0))
        pygame.draw.rect(screen, (20, 20, 24), (0, size, size, 64))
        for x, y in pts:
            pygame.draw.circle(screen, (255, 190, 90), (x, y), 4)
        for (cx, cy, rx, ry) in eyes_from_clicks(pts, size):
            pygame.draw.ellipse(screen, (255, 190, 90),
                                (cx * size - rx * size, cy * size - ry * size, 2 * rx * size, 2 * ry * size), 1)
        msg = prompts[len(pts)] if len(pts) < 4 else "ENTER = save and start"
        if len(pts) in (2, 3):
            msg += "   (or ENTER if the photo has one eye)"
        screen.blit(font.render(msg, True, (235, 240, 255)), (12, size + 10))
        screen.blit(font.render("BACKSPACE = undo    ESC = cancel", True, (130, 138, 155)), (12, size + 36))
        pygame.display.flip()
    pygame.quit()
    return eyes_from_clicks(pts, size)


# ---------------------------------------------------------------------
#  2.  PARTICLE ENGINE  (pure numpy - no pygame needed)
# ---------------------------------------------------------------------
class ParticleField:
    def __init__(self, brightness, origin, seed=7, blink=None):
        self.rng = np.random.default_rng(seed)
        closed, lid = blink if blink is not None else (brightness, np.full(brightness.shape, -1.0))
        ys, xs = np.nonzero((brightness > MIN_BRIGHTNESS) | (closed > MIN_BRIGHTNESS))
        self.b_open, self.b_closed, self.lid = brightness[ys, xs], closed[ys, xs], lid[ys, xs]
        self.eye = np.nonzero(self.lid >= 0)[0]
        self.blink_on = blink is not None and len(self.eye) > 0
        self.auto_blink = True

        ox, oy = origin
        self.home = np.stack([ox + xs * CELL_W + CELL_W / 2,
                              oy + ys * CELL_H + CELL_H / 2], axis=1).astype(np.float32)
        self.n = len(xs)
        self.base_char = np.zeros(self.n, dtype=np.int32)
        self.shade = np.zeros(self.n, dtype=np.int32)
        self.on = np.ones(self.n, dtype=bool)
        self._levels(slice(None), self.b_open)
        self.phase = self.rng.uniform(0, 2 * np.pi, (self.n, 2)).astype(np.float32)
        self.shimmer = np.zeros(self.n, dtype=np.int32)

        self.radius = float(MOUSE_RADIUS)
        self.reset_intro()

    def _levels(self, idx, b):
        """brightness -> character index, shade, and whether the cell is lit at all."""
        last = len(RAMP) - 1
        self.base_char[idx] = np.clip((b * last + 0.5).astype(np.int32), 1, last)
        self.shade[idx] = np.clip((b * (SHADES - 1) + 0.5).astype(np.int32), 0, SHADES - 1)
        self.on[idx] = b > MIN_BRIGHTNESS

    # -- blink: p = 0 (open) .. 1 (closed).  The lid sweeps down through each eye.
    def set_blink(self, p):
        if not self.blink_on:
            return
        e = self.eye
        w = np.clip((1.25 * p - self.lid[e]) * 4, 0, 1)
        self._levels(e, self.b_open[e] * (1 - w) + self.b_closed[e] * w)

    @staticmethod
    def blink_profile(u):
        """u in 0..1 over one blink -> eyelid position (fast close, short hold, slower open)."""
        x = u / 0.4 if u < 0.4 else 1.0 if u < 0.55 else (1 - u) / 0.45
        return x * x * (3 - 2 * x)

    # -- intro: everything starts scattered and flies home, top -> bottom
    def reset_intro(self):
        ang = self.rng.uniform(0, 2 * np.pi, self.n)
        dist = self.rng.uniform(250, 900, self.n)
        self.pos = self.home + np.stack([np.cos(ang), np.sin(ang)], 1).astype(np.float32) * \
            dist[:, None].astype(np.float32)
        self.vel = np.zeros((self.n, 2), dtype=np.float32)
        y_norm = (self.home[:, 1] - self.home[:, 1].min()) / max(np.ptp(self.home[:, 1]), 1)
        self.delay = (y_norm * INTRO_SECONDS * 0.65 +
                      self.rng.uniform(0, INTRO_SECONDS * 0.35, self.n)).astype(np.float32)
        self.t = 0.0
        self._blink_u = None
        self._next_blink = INTRO_SECONDS + 1.5 + self.rng.uniform(0, 1.5)
        self.set_blink(0.0)

    # -- one physics step.  s = elapsed frames at 60 fps (1.0 = normal)
    def step(self, s, mouse=None, mouse_vel=(0, 0), attract=False, burst=False):
        self.t += s / 60.0
        active = (self.t >= self.delay).astype(np.float32)[:, None]

        acc = SPRING * (self.home - self.pos)

        if mouse is not None:
            diff = self.pos - np.asarray(mouse, dtype=np.float32)
            d = np.sqrt((diff ** 2).sum(1)) + 1e-3
            dirn = diff / d[:, None]
            swirl_dir = np.stack([-dirn[:, 1], dirn[:, 0]], 1)

            fall = np.clip(1.0 - d / self.radius, 0, 1) ** 2
            if attract:
                wide = np.clip(1.0 - d / (self.radius * 1.8), 0, 1) ** 1.5
                acc += -dirn * (wide * ATTRACT)[:, None] + swirl_dir * (wide * ATTRACT * 0.9)[:, None]
            else:
                acc += dirn * (fall * REPEL)[:, None]
                acc += swirl_dir * (fall * SWIRL)[:, None]
            acc += np.asarray(mouse_vel, dtype=np.float32) * (fall * DRAG)[:, None]

            if burst:
                shock = np.clip(1.0 - d / (self.radius * 2.4), 0, 1) ** 1.3
                self.vel += dirn * (shock * BURST)[:, None] * active

        self.vel += acc * s * active
        self.vel *= DAMPING ** s
        self.pos += self.vel * s * active

        # random automatic blinking (sometimes a quick double blink)
        if self.blink_on and self.auto_blink:
            if self._blink_u is None:
                if self.t >= self._next_blink:
                    self._blink_u = 0.0
            else:
                self._blink_u += (s / 60.0) / BLINK_SECONDS
                if self._blink_u >= 1.0:
                    self._blink_u = None
                    self.set_blink(0.0)
                    double = self.rng.random() < 0.1
                    self._next_blink = self.t + (0.18 if double else self.rng.uniform(*BLINK_EVERY))
                else:
                    self.set_blink(self.blink_profile(self._blink_u))

        # "living" shimmer: a few random characters change by +-1 step each frame
        k = max(1, self.n // 70)
        idx = self.rng.integers(0, self.n, k)
        self.shimmer[idx] = self.rng.integers(-1, 2, k)

    # -- what to draw:  glyph index per particle + top-left pixel position
    def draw_data(self):
        last = len(RAMP) - 1
        char = np.clip(self.base_char + self.shimmer, 1, last)
        displaced = (np.hypot(*(self.pos - self.home).T) > 7).astype(np.int32)
        glyph = (char * SHADES + self.shade) * 2 + displaced

        wob = np.sin(self.t * 2.2 + self.phase) * 0.9           # tiny idle breathing
        xy = self.pos + wob - np.array([CELL_W / 2, CELL_H / 2], dtype=np.float32)

        visible = (self.t >= self.delay) & self.on
        return glyph[visible], xy[visible].astype(np.int32)


# ---------------------------------------------------------------------
#  3.  PYGAME FRONT-END
# ---------------------------------------------------------------------
def build_glyphs(pygame, font):
    """Pre-render every (character, brightness, colour) once -> fast blitting."""
    glyphs = []
    for ch in RAMP:
        for shade in range(SHADES):
            f = 0.28 + 0.72 * shade / (SHADES - 1)
            for color in (BASE_COLOR, ACCENT_COLOR):
                rgb = tuple(int(c * f) for c in color)
                cell = pygame.Surface((CELL_W, CELL_H), pygame.SRCALPHA)
                if ch != " ":
                    g = font.render(ch, True, rgb)
                    cell.blit(g, g.get_rect(center=(CELL_W // 2, CELL_H // 2)))
                glyphs.append(cell.convert_alpha())
    return glyphs


def main():
    import pygame

    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    path = args[0] if args else IMAGE_PATH
    if not os.path.exists(path):
        sys.exit(f"Image not found: {path}\n"
                 f"Put your picture next to this script as '{IMAGE_PATH}' "
                 f"or run:  python living_ascii.py your_image.png")

    # find the eyes first (the click-picker opens and closes its own window)
    eyes = []
    if BLINK:
        if "--pick-eyes" in sys.argv:
            eyes = pick_eyes(path) or []
            if eyes:
                save_eyes_file(path, eyes)
                print(f"[eyes] saved to {eyes_file(path)}")
        if not eyes:
            eyes = resolve_eyes(path)

    pygame.init()
    pygame.display.set_caption("Living ASCII")
    screen = pygame.display.set_mode((WIN_W, WIN_H))
    clock = pygame.time.Clock()

    font = pygame.font.SysFont("consolas,menlo,dejavusansmono,couriernew,monospace",
                               FONT_SIZE, bold=True)
    hud_font = pygame.font.SysFont("consolas,menlo,dejavusansmono,couriernew,monospace", 14)
    glyphs = build_glyphs(pygame, font)

    # portrait area, centred in the window
    side = int(min(WIN_W, WIN_H) * FILL)
    cols, rows = side // CELL_W, side // CELL_H
    origin = ((WIN_W - cols * CELL_W) // 2, (WIN_H - rows * CELL_H) // 2)
    blink = make_blink(path, cols, rows, eyes) if eyes else None
    field = ParticleField(image_to_grid(path, cols, rows), origin, blink=blink)

    help_lines = ["move: repel   |  L-click: burst   |  hold R-click: attract",
                  "wheel: radius |  R: replay  |  S: save  |  H: hide  |  ESC: quit"]
    show_help = True
    pmx, pmy = pygame.mouse.get_pos()
    mvx = mvy = 0.0
    shots = 0

    running = True
    while running:
        ms = clock.tick(FPS)
        s = min(ms, 50) / (1000.0 / 60.0)        # frame-rate independent time step
        burst = False

        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                running = False
            elif e.type == pygame.KEYDOWN:
                if e.key in (pygame.K_ESCAPE, pygame.K_q):
                    running = False
                elif e.key == pygame.K_r:
                    field.reset_intro()
                elif e.key == pygame.K_h:
                    show_help = not show_help
                elif e.key == pygame.K_s:
                    shots += 1
                    pygame.image.save(screen, f"living_ascii_{shots}.png")
            elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                burst = True
            elif e.type == pygame.MOUSEWHEEL:
                field.radius = float(np.clip(field.radius + e.y * 12, 40, 400))

        mx, my = pygame.mouse.get_pos()
        inside = pygame.mouse.get_focused()
        # smoothed mouse velocity -> lets a fast swipe "throw" the characters
        mvx = mvx * 0.6 + (mx - pmx) * 0.4
        mvy = mvy * 0.6 + (my - pmy) * 0.4
        pmx, pmy = mx, my

        field.step(s,
                   mouse=(mx, my) if inside else None,
                   mouse_vel=(mvx, mvy),
                   attract=pygame.mouse.get_pressed()[2],
                   burst=burst)

        screen.fill(BG_COLOR)
        glyph_idx, xy = field.draw_data()
        screen.blits([(glyphs[i], p) for i, p in zip(glyph_idx.tolist(), xy.tolist())],
                     doreturn=False)

        if inside:
            pygame.draw.circle(screen, (45, 50, 62), (mx, my), int(field.radius), 1)

        if show_help:
            for i, line in enumerate(help_lines):
                screen.blit(hud_font.render(line, True, (120, 128, 145)), (14, 12 + i * 18))

        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()
