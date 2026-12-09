import pygame
import cv2
import numpy as np
import random
import math
import sys

pygame.init()
W, H = 700, 800
screen = pygame.display.set_mode((W, H))
pygame.display.set_caption("coded.by.adri | Code With Love")
clock = pygame.time.Clock()

BG = (8, 5, 15)
FPS = 60
random.seed(7)
np.random.seed(7)

IMAGE_PATH = "rosellina.jpg"
QUOTE = "I Had No Words,\nSo I Gave You A Rose."
FOCUS_REL = (0.50, 0.25)

WAIT = 7
FLASH_END = 1.6
TRACE_START = 0.2
TRACE_SPREAD = 9.0
SEG_LEN = 140
SEG_SPEED = 60
SEG_MIN_DUR = 1.5
SEG_MAX_DUR = 3.0
FILL_START = 7.0
FILL_END = 13.0
SHIMMER_START = 13.4
SHIMMER_DUR = 2.4
TEXT_START = 14.6
WORD_GAP = 0.35
WORD_DUR = 1.6
TWINKLES = 45
FADE_START = 22.0
DURATION = 24.0

# first three stops are read from the video; the 4th is cut off on screen (fitted from the footage)
STOPS = [(245, 175, 220), (210, 180, 245), (170, 205, 250), (235, 235, 255)]

# ---- values below were NOT visible in the recording: measured from the video frames ----
OUTLINE_COL = (200, 200, 218)
FILL_ALPHA = 0.65          # gradient strength over the background
GRAD_WY, GRAD_WX = 0.8, 0.5  # gradient axis: mostly top->bottom, a bit left->right
BAND = 60                  # softness of the fill wave front
WAVE_K, WAVE_POW = 1100.0, 1.504   # fill wave radius (px) = WAVE_K * progress ** WAVE_POW
SHIMMER_SPEED = 638.0      # shimmer band speed (px/s) along its normal
TEXT_Y = (58, 93)          # vertical centres of the two quote lines
FONT_SIZE = 30


def ease_in_out(x):
    x = min(max(x, 0.0), 1.0)
    return 4 * x ** 3 if x < .5 else 1 - (-2 * x + 2) ** 3 / 2


def ease_sine(x):
    x = min(max(x, 0.0), 1.0)
    return -(math.cos(math.pi * x) - 1) / 2


def ease_out(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def palette(g):
    g = np.clip(g, 0, 1) * (len(STOPS) - 1)
    i = np.minimum(g.astype(int), len(STOPS) - 2)
    f = (g - i)[..., None]
    S = np.array(STOPS, np.float32)
    return S[i] * (1 - f) + S[i + 1] * f


# --------------------------------------------------------------------------- silhouette
def load_mask():
    img = cv2.imread(IMAGE_PATH, cv2.IMREAD_GRAYSCALE)
    if img is None:
        sys.exit(f"Cannot read {IMAGE_PATH}")
    img = cv2.resize(img, (W, H), interpolation=cv2.INTER_AREA)
    _, m = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    if (m > 0).mean() > 0.5:          # figure must be the minority class
        m = 255 - m
    return m


mask = load_mask()
ys, xs = np.nonzero(mask)
bx0, bx1, by0, by1 = xs.min(), xs.max(), ys.min(), ys.max()
FX = bx0 + FOCUS_REL[0] * (bx1 - bx0)
FY = by0 + FOCUS_REL[1] * (by1 - by0)
CX = (bx0 + bx1) / 2

# arrays in pygame (x, y) orientation
mf = (cv2.GaussianBlur(mask, (0, 0), 0.8).astype(np.float32) / 255.0).T
X, Y = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32), indexing="ij")
yn = (Y - by0) / (by1 - by0)
xn = (X - bx0) / (bx1 - bx0)
GRAD = palette((GRAD_WY * yn + GRAD_WX * xn) / (GRAD_WY + GRAD_WX)).astype(np.float32)
R_DIST = np.hypot(X - FX, Y - FY)
R_FULL = float(R_DIST[mf > 0.5].max()) + BAND
S_PROJ = 0.5 * X + 0.87 * Y
S_MIN, S_MAX = float(S_PROJ[mf > 0.5].min()), float(S_PROJ[mf > 0.5].max())
BGF = np.array(BG, np.float32)


# --------------------------------------------------------------------------- outline segments
def smooth(p, k=5):
    pad = np.vstack([p[-k:], p, p[:k]])
    ker = np.ones(2 * k + 1, np.float32) / (2 * k + 1)
    return np.stack([np.convolve(pad[:, i], ker, "same")[k:-k] for i in range(2)], 1)


def build_segments():
    cnts, _ = cv2.findContours(mask, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
    segs = []
    for c in cnts:
        pts = c[:, 0, :].astype(np.float32)
        if len(pts) < 60:
            continue
        pts = smooth(pts)
        pts = np.roll(pts, -random.randrange(len(pts)), axis=0)
        pts = np.vstack([pts, pts[:1]])
        n = len(pts)
        k = max(1, round(n / SEG_LEN))
        edges = np.linspace(0, n - 1, k + 1).astype(int)
        for a, b in zip(edges[:-1], edges[1:]):
            segs.append(pts[a:b + 1])
    dmax = max(np.hypot(s[0, 0] - FX, s[0, 1] - FY) for s in segs)
    out = []
    for s in segs:
        d = np.hypot(s[0, 0] - FX, s[0, 1] - FY)
        t0 = TRACE_START + TRACE_SPREAD * (0.9 * min(d / dmax, 1) + 0.1 * random.random())
        dur = min(max(len(s) / SEG_SPEED, SEG_MIN_DUR), SEG_MAX_DUR)
        out.append({"p": s, "t0": t0, "dur": dur, "baked": False})
    return out


SEGS = build_segments()
baked = pygame.Surface((W, H), pygame.SRCALPHA)

# --------------------------------------------------------------------------- glow sprite
_g = np.linspace(-1, 1, 128, dtype=np.float32)
_gg = np.exp(-((_g[None, :] ** 2 + _g[:, None] ** 2) * 4.5))
GLOW = pygame.Surface((128, 128))
pygame.surfarray.blit_array(GLOW, np.repeat((_gg * 255).astype(np.uint8)[:, :, None], 3, 2))


def add_glow(cx, cy, radius, color, strength):
    if strength <= 0.003 or radius < 2:
        return
    size = max(2, int(radius * 2))
    spr = pygame.transform.smoothscale(GLOW, (size, size))
    k = [int(min(255, c * strength)) for c in color]
    spr.fill(k, special_flags=pygame.BLEND_RGB_MULT)
    screen.blit(spr, (int(cx - size / 2), int(cy - size / 2)), special_flags=pygame.BLEND_RGB_ADD)


# --------------------------------------------------------------------------- twinkles
ring = cv2.dilate(mask, np.ones((61, 61), np.uint8)) & ~cv2.dilate(mask, np.ones((5, 5), np.uint8))
ry, rx = np.nonzero(ring)
TW = []
for _ in range(TWINKLES):
    j = random.randrange(len(ry))
    TW.append((int(rx[j]), int(ry[j]), random.uniform(0, 6.28), random.uniform(1.2, 2.6),
               random.choice([(255, 230, 250), (220, 225, 255), (255, 215, 235)])))

# --------------------------------------------------------------------------- text
try:
    FONT = pygame.font.SysFont("georgia,timesnewroman,dejavuserif,serif", FONT_SIZE, italic=True)
except Exception:
    FONT = pygame.font.Font(None, FONT_SIZE + 6)

WORDS = []
gi = 0
for li, line in enumerate(QUOTE.split("\n")):
    ws = line.split(" ")
    sp = FONT.size(" ")[0]
    widths = [FONT.size(w)[0] for w in ws]
    x = CX - (sum(widths) + sp * (len(ws) - 1)) / 2
    for w, wd in zip(ws, widths):
        surf = FONT.render(w, True, (255, 238, 250)).convert_alpha()
        sm = pygame.transform.smoothscale(surf, (max(1, wd // 4), max(1, surf.get_height() // 4)))
        glow = pygame.transform.smoothscale(sm, (wd + 16, surf.get_height() + 16))
        glow.fill((255, 150, 215, 150), special_flags=pygame.BLEND_RGBA_MULT)
        WORDS.append({"s": surf, "g": glow, "x": x, "y": TEXT_Y[li], "i": gi})
        x += wd + sp
        gi += 1

# --------------------------------------------------------------------------- particles
dust = []
last_t = 0.0


def spawn_front(R):
    for _ in range(4):
        a = random.uniform(0, math.tau)
        rr = R + random.uniform(-25, 15)
        x, y = FX + rr * math.cos(a), FY + rr * math.sin(a)
        if 0 <= x < W and 0 <= y < H and mf[int(x), int(y)] > 0.5:
            dark = random.random() < 0.55
            dust.append([x, y, random.uniform(-6, 6), random.uniform(-14, -2), 0.0,
                         random.uniform(1.0, 2.4), 1 if random.random() < 0.7 else 2,
                         (8, 5, 15) if dark else (255, 225, 245)])


def spawn_ground():
    for _ in range(2):
        side = random.random() < 0.5
        x = random.uniform(bx0 + 5, bx0 + 85) if side else random.uniform(bx1 - 85, bx1 - 5)
        dust.append([x, by1 - random.uniform(0, 6), random.uniform(-5, 5), random.uniform(-12, -3),
                     0.0, random.uniform(1.5, 3.0), 1, (255, 215, 170)])


def bump(t, c, w):
    return max(0.0, math.cos(min(1.0, abs(t - c) / w) * math.pi / 2)) ** 2


# --------------------------------------------------------------------------- frame
def draw(t, dt):
    global last_t
    screen.fill(BG)

    # ---- flash (soft cone-shaped bloom around the focus)
    if t < FLASH_END:
        rk = max(128 * (1 - math.exp(-t / 0.5)), 1.0)
        kk = 0.28 * math.sin(math.pi * t / FLASH_END)
        cone = np.clip(1 - R_DIST / rk, 0, 1) ** 1.15 * kk
        px = pygame.surfarray.pixels3d(screen)
        px[:] = np.clip(px.astype(np.float32) + cone[..., None] * np.array((255, 235, 245), np.float32), 0, 255).astype(np.uint8)
        del px

    # ---- outline tracing
    o_alpha = 1 - ease_in_out((t - (WAIT + 2)) / 4.0)
    dyn = pygame.Surface((W, H), pygame.SRCALPHA)
    heads = []
    for s in SEGS:
        if t < s["t0"]:
            continue
        u = (t - s["t0"]) / s["dur"]
        p = s["p"]
        if u >= 1:
            if not s["baked"]:
                pygame.draw.lines(baked, OUTLINE_COL, False, p.tolist(), 1)
                s["baked"] = True
            fade = 1 - (t - s["t0"] - s["dur"]) / 1.2
            if fade > 0:
                heads.append((p[-1], fade))
        else:
            n = max(2, int(ease_sine(u) * (len(p) - 1)) + 1)
            pygame.draw.lines(dyn, OUTLINE_COL, False, p[:n].tolist(), 1)
            heads.append((p[n - 1], 1.0))
    baked.set_alpha(int(255 * max(o_alpha, 0)))
    screen.blit(baked, (0, 0))
    dyn.set_alpha(int(255 * max(o_alpha, 0)))
    screen.blit(dyn, (0, 0))
    for (hx, hy), a in heads:
        pygame.draw.circle(screen, (int(255 * a), int(255 * a), int(255 * a)), (int(hx), int(hy)), 2)

    # ---- gradient fill (expanding wave from the focus) + shimmer
    f = (t - FILL_START) / (FILL_END - FILL_START)
    if f > 0:
        Rf = WAVE_K * f ** WAVE_POW
        reveal = np.clip((Rf - R_DIST) / BAND, 0, 1)
        reveal = reveal * reveal * (3 - 2 * reveal)
        bright = 1 - 0.09 * bump(t, 13.0, 1.4) - 0.27 * bump(t, 17.4, 3.0)
        A = (reveal * mf * FILL_ALPHA * bright)[..., None]
        px = pygame.surfarray.pixels3d(screen)
        frame = px.astype(np.float32) * (1 - A) + GRAD * A
        if Rf < R_FULL + 40:
            amp = 0.55 * min(Rf / 260.0, 1.0) ** 1.5
            rg = (np.exp(-((R_DIST - Rf) / 9.0) ** 2) * mf * amp)[..., None]
            frame = frame * (1 - rg) + np.array((240, 232, 250), np.float32) * rg
        sc = S_MIN - 57 + SHIMMER_SPEED * (t - SHIMMER_START)
        if S_MIN - 120 < sc < S_MAX + 120:
            d = S_PROJ - sc
            sh = ((0.36 * np.exp(-(d / 16.0) ** 2) + 0.26 * np.exp(-(d / 50.0) ** 2)) * mf)[..., None]
            frame = frame * (1 - sh) + np.array((255, 248, 255), np.float32) * sh
        px[:] = np.clip(frame, 0, 255).astype(np.uint8)
        del px
        if Rf < R_FULL:
            spawn_front(Rf)
        if 0.3 < f < 0.95:
            spawn_ground()

    # ---- rose glow during the shimmer
    gl = math.exp(-((t - (SHIMMER_START + 0.54)) / 0.41) ** 2)
    add_glow(FX, FY + 6, 95, (190, 150, 255), 0.70 * gl)
    add_glow(FX, FY + 6, 36, (245, 225, 255), 0.32 * gl)

    # ---- dust
    for d in dust[:]:
        d[4] += dt
        d[0] += d[2] * dt
        d[1] += d[3] * dt
        if d[4] > d[5]:
            dust.remove(d)
            continue
        a = 1 - d[4] / d[5]
        c = tuple(int(BG[i] + (d[7][i] - BG[i]) * a) for i in range(3))
        pygame.draw.circle(screen, c, (int(d[0]), int(d[1])), d[6])

    # ---- twinkles
    if t > FILL_END - 1.5:
        ramp = min((t - (FILL_END - 1.5)) / 2.0, 1.0)
        for x, y, ph, sp, col in TW:
            b = max(0.0, math.sin(t * sp + ph)) ** 4 * ramp
            if b > 0.05:
                c = tuple(int(v * b) for v in col)
                L = 1 + int(3 * b)
                pygame.draw.line(screen, c, (x - L, y), (x + L, y))
                pygame.draw.line(screen, c, (x, y - L), (x, y + L))

    # ---- quote
    for w in WORDS:
        p = (t - (TEXT_START + w["i"] * WORD_GAP)) / WORD_DUR
        a = ease_out(p)
        if a <= 0:
            continue
        yy = w["y"] - w["s"].get_height() / 2 + (1 - a) * 8
        w["g"].set_alpha(int(150 * a))
        screen.blit(w["g"], (w["x"] - 8, yy - 8))
        w["s"].set_alpha(int(255 * a))
        screen.blit(w["s"], (w["x"], yy))

    # ---- final fade
    if t > FADE_START:
        k = ease_in_out((t - FADE_START) / (DURATION - FADE_START))
        ov = pygame.Surface((W, H))
        ov.fill((0, 0, 0))
        ov.set_alpha(int(255 * k))
        screen.blit(ov, (0, 0))


def main():
    save = "--save" in sys.argv
    writer = None
    if save:
        writer = cv2.VideoWriter("rose_animation.mp4", cv2.VideoWriter_fourcc(*"mp4v"), 30, (W, H))
    frame = 0
    t_start = pygame.time.get_ticks()
    prev = 0.0
    running = True
    while running:
        for e in pygame.event.get():
            if e.type == pygame.QUIT or (e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE):
                running = False
        t = frame / 30 if save else (pygame.time.get_ticks() - t_start) / 1000
        if t >= DURATION:
            break
        draw(t, max(t - prev, 0))
        prev = t
        pygame.display.flip()
        if save:
            arr = np.ascontiguousarray(pygame.surfarray.array3d(screen).swapaxes(0, 1))
            writer.write(cv2.cvtColor(arr, cv2.COLOR_RGB2BGR))
            frame += 1
        else:
            clock.tick(FPS)
    if writer:
        writer.release()
    pygame.quit()


if __name__ == "__main__":
    main()
