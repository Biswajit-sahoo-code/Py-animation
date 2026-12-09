import pygame
import cv2
import numpy as np
import random
import math
import sys

pygame.init()
W, H = 1080, 1078
screen = pygame.display.set_mode((W, H))
pygame.display.set_caption("coded.by.adri | Neon Heart")
clock = pygame.time.Clock()

BG = (3, 2, 10)
FPS = 60
random.seed(11)
np.random.seed(11)

QUOTE = "Every Beat Says\nI Love You"
CENTER = (W / 2, H / 2 + 74)
SCALE = 346
DEPTH = 0.56
RINGS = 21
POINTS = 128
MERIDIANS = 30
STARS = 150
SPARKS = 120
MINIS = 16

TRACE_START = 0.2
TRACE_END = 3.4
BUILD_START = 2.6
BUILD_END = 6.4
SWING_SPEED = 0.9
BEAT = 1.1
TEXT_START = 8.2
WORD_GAP = 0.32
WORD_DUR = 1.4
FADE_START = 12.8
DURATION = 14.0

STOPS = [(255, 50, 150), (255, 90, 210), (170, 90, 255), (70, 200, 255)]
FOCAL = CAMZ = 4.2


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


def heart_xy(t):
    x = 16 * np.sin(t) ** 3
    y = 13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t)
    return x / 16.0, y / 16.0 + 0.12


def pulse(t):
    ph = (t % BEAT) / BEAT
    p = math.exp(-((ph - 0.05) / 0.05) ** 2) + 0.6 * math.exp(-((ph - 0.27) / 0.06) ** 2)
    return p * ease_out((t - 2.0) / 2.0)


def angle(t):
    return 0.9 * ease_sine((t - 3.0) / 1.5) * math.sin(SWING_SPEED * (t - 6.4))


# ---------------------------------------------------------------- geometry
T_RING = np.linspace(0, 2 * np.pi, POINTS, endpoint=False)
HX, HY = heart_xy(T_RING)
MID = RINGS // 2
V = np.linspace(-1, 1, RINGS) * (math.pi / 2) * 0.93
M_IDX = np.linspace(0, POINTS, MERIDIANS, endpoint=False).astype(int)
D_TIP = np.abs(T_RING - np.pi)          # distance from the bottom tip along the outline


def project(x, y, z, ang, tilt):
    ca, sa = math.cos(ang), math.sin(ang)
    xr = x * ca + z * sa
    zr = -x * sa + z * ca
    ct, st = math.cos(tilt), math.sin(tilt)
    yr = y * ct - zr * st
    zr = y * st + zr * ct
    k = FOCAL / (CAMZ + zr)
    return CENTER[0] + SCALE * k * xr, CENTER[1] - SCALE * k * yr, zr


# ---------------------------------------------------------------- scenery
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
vig = np.clip(np.hypot(xx - W / 2, yy - H / 2 - 40) / 700.0, 0, 1)[..., None]
BGIMG = np.array(BG, np.float32) * vig + np.array((20, 7, 40), np.float32) * (1 - vig) ** 2.2

STAR_XY = np.stack([np.random.randint(0, W, STARS), np.random.randint(0, H, STARS)], 1)
STAR_PH = np.random.uniform(0, 6.28, STARS)
STAR_SP = np.random.uniform(0.8, 3.0, STARS)
STAR_BR = np.random.uniform(0.35, 1.0, STARS)

SP_R = np.random.uniform(1.05, 1.9, SPARKS)
SP_PHI = np.random.uniform(0, 6.28, SPARKS)
SP_Y = np.random.uniform(-1.1, 1.0, SPARKS)
SP_W = np.random.uniform(0.25, 1.1, SPARKS) * np.random.choice([-1, 1], SPARKS)
SP_PH = np.random.uniform(0, 6.28, SPARKS)
SP_SZ = np.random.uniform(0.8, 2.6, SPARKS)
SP_G = np.random.uniform(0, 1, SPARKS)

MINI = [dict(x=random.uniform(90, W - 90), t0=5.0 + i * 0.42, sz=random.uniform(12, 27),
             ph=random.uniform(0, 6.28), g=random.random(), life=random.uniform(4.8, 6.2))
        for i in range(MINIS)]
MT = np.linspace(0, 2 * np.pi, 28)
MX, MY = heart_xy(MT)

# ---------------------------------------------------------------- caption
try:
    FONT = pygame.font.SysFont("georgia,timesnewroman,dejavuserif,serif", 58, italic=True)
except Exception:
    FONT = pygame.font.Font(None, 64)

WORDS = []
gi = 0
for li, line in enumerate(QUOTE.split("\n")):
    ws = line.split(" ")
    sp = FONT.size(" ")[0]
    widths = [FONT.size(w)[0] for w in ws]
    x = W / 2 - (sum(widths) + sp * (len(ws) - 1)) / 2
    for w, wd in zip(ws, widths):
        surf = FONT.render(w, True, (255, 232, 246)).convert_alpha()
        sm = pygame.transform.smoothscale(surf, (max(1, wd // 4), max(1, surf.get_height() // 4)))
        glow = pygame.transform.smoothscale(sm, (wd + 24, surf.get_height() + 24))
        glow.fill((255, 90, 200, 170), special_flags=pygame.BLEND_RGBA_MULT)
        WORDS.append({"s": surf, "g": glow, "x": x, "y": 92 + li * 68, "i": gi})
        x += wd + sp
        gi += 1


def seg(img, a, b, col, th):
    cv2.line(img, (int(a[0]), int(a[1])), (int(b[0]), int(b[1])), col, th, cv2.LINE_AA)


# ---------------------------------------------------------------- frame
def draw(t, dt):
    core = np.zeros((H, W, 3), np.uint8)
    beat = pulse(t)
    ang = angle(t)
    tilt = 0.20 + 0.08 * math.sin(0.6 * t)
    grow = 1 + 0.055 * beat
    q = ease_sine((t - TRACE_START) / (TRACE_END - TRACE_START))
    bp = (t - BUILD_START) / (BUILD_END - BUILD_START)

    # unfolding rings: every ring starts on the outline and swings out to its own depth
    u = np.array([ease_out(bp * 1.6 - 0.6 * abs(i - MID) / MID) if i != MID else 1.0 for i in range(RINGS)])
    u = np.clip(u, 0, 1)
    v = V * u
    c = np.cos(v)[:, None] * grow
    X3, Y3 = HX[None, :] * c, HY[None, :] * c
    Z3 = (DEPTH * np.sin(v))[:, None] * np.ones((1, POINTS))
    SX, SY, ZR = project(X3, Y3, Z3, ang, tilt)

    g = (0.85 - Y3) / 1.8 + 0.10 * np.sin(2.2 * t + 4 * X3)
    col = palette(g)
    depth = np.clip(1.2 - 0.6 * (ZR - ZR.min()) / max(np.ptp(ZR), 1e-6), 0.35, 1.2)
    inten = depth * (1 + 0.5 * beat)

    # meridians
    for m in M_IDX:
        for i in range(RINGS - 1):
            a = min(u[i], u[i + 1]) * 0.75
            if a < 0.03:
                continue
            k = inten[i, m] * a
            cc = [int(min(255, col[i, m, j] * k)) for j in range(3)]
            seg(core, (SX[i, m], SY[i, m]), (SX[i + 1, m], SY[i + 1, m]), cc, 1)

    # rings
    for i in range(RINGS):
        if u[i] < 0.03 and i != MID:
            continue
        th = 3 if i == MID else 2
        for p in range(POINTS):
            if i == MID and D_TIP[p] > math.pi * q:
                continue
            p2 = (p + 1) % POINTS
            if i == MID and D_TIP[p2] > math.pi * q + 0.2:
                continue
            k = inten[i, p] * (1.0 if i == MID else u[i])
            cc = [int(min(255, col[i, p, j] * k)) for j in range(3)]
            seg(core, (SX[i, p], SY[i, p]), (SX[i, p2], SY[i, p2]), cc, th)
            if i == MID:
                seg(core, (SX[i, p], SY[i, p]), (SX[i, p2], SY[i, p2]), (255, 235, 248), 1)

    # comet heads while the outline is being traced
    if q < 1.0 or t < TRACE_END + 0.6:
        fade = 1.0 if q < 1 else max(0.0, 1 - (t - TRACE_END) / 0.6)
        if q > 0:
            for sgn in (1, -1):
                tt = math.pi * (1 - q) if sgn == 1 else 2 * math.pi - math.pi * (1 - q)
                hx, hy = heart_xy(np.array([tt]))
                sx, sy, _ = project(hx * grow, hy * grow, np.zeros(1), ang, tilt)
                cv2.circle(core, (int(sx[0]), int(sy[0])), 9, (int(255 * fade),) * 3, -1, cv2.LINE_AA)

    # echo heart on every beat
    if t > BUILD_END:
        e = ((t - BUILD_END) % BEAT) / BEAT
        s = 1 + 0.26 * e
        ex, ey, _ = project(HX * s, HY * s, np.zeros(POINTS), ang, tilt)
        k = (1 - e) ** 2 * 0.45
        cc = [int(255 * k), int(70 * k), int(190 * k)]
        for p in range(POINTS):
            seg(core, (ex[p], ey[p]), (ex[(p + 1) % POINTS], ey[(p + 1) % POINTS]), cc, 2)

    # orbiting sparks
    fin = ease_out((t - BUILD_START - 1.0) / 2.0)
    if fin > 0:
        phi = SP_PHI + SP_W * t
        sx, sy, sz = project(SP_R * np.cos(phi), SP_Y, SP_R * np.sin(phi), 0.0, tilt)
        for n in range(SPARKS):
            tw = (0.5 + 0.5 * math.sin(t * 3 + SP_PH[n])) ** 2
            kk = fin * (0.25 + 0.75 * tw) * (1.1 - 0.35 * sz[n])
            cc = palette(np.array(SP_G[n]))
            cc = [int(min(255, cc[j] * 0.6 * kk + 255 * 0.4 * kk * tw)) for j in range(3)]
            cv2.circle(core, (int(sx[n]), int(sy[n])), max(1, int(SP_SZ[n] * (1.2 - 0.3 * sz[n]))), cc, -1, cv2.LINE_AA)

    # rising mini hearts
    for h in MINI:
        if t < h["t0"]:
            continue
        age = (t - h["t0"]) % h["life"]
        al = math.sin(math.pi * age / h["life"]) ** 1.2
        cx = h["x"] + 26 * math.sin(age * 1.3 + h["ph"])
        cy = H - 40 - age / h["life"] * (H - 150)
        pts = np.stack([cx + MX * h["sz"], cy - MY * h["sz"]], 1).astype(np.int32)
        cc = palette(np.array(h["g"]))
        cv2.polylines(core, [pts], True, [int(cc[j] * al * 0.9) for j in range(3)], 2, cv2.LINE_AA)

    # neon glow: three blur radii added back on top of the crisp tubes
    half = cv2.resize(core, (W // 2, H // 2), interpolation=cv2.INTER_AREA)
    quart = cv2.resize(core, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    g0 = cv2.resize(cv2.GaussianBlur(half, (0, 0), 3.0), (W, H))
    g1 = cv2.resize(cv2.GaussianBlur(quart, (0, 0), 2.2), (W, H))
    g2 = cv2.resize(cv2.GaussianBlur(quart, (0, 0), 7.0), (W, H))
    out = BGIMG + core + 1.9 * g0 + 3.0 * g1 + 4.2 * g2 * (1 + 0.6 * beat)
    out = 255 * (1 - np.exp(-out * 1.35 / 255))

    # twinkling background stars
    tw = 0.5 + 0.5 * np.sin(t * STAR_SP + STAR_PH)
    br = (STAR_BR * (0.25 + 0.75 * tw) * 230)[:, None] * np.array((0.85, 0.9, 1.0))
    out[STAR_XY[:, 1], STAR_XY[:, 0]] += br
    out[np.minimum(STAR_XY[:, 1] + 1, H - 1), STAR_XY[:, 0]] += br * 0.5

    pygame.surfarray.blit_array(screen, np.clip(out, 0, 255).astype(np.uint8).swapaxes(0, 1))

    # caption
    for w in WORDS:
        a = ease_out((t - (TEXT_START + w["i"] * WORD_GAP)) / WORD_DUR)
        if a <= 0:
            continue
        y = w["y"] - w["s"].get_height() / 2 + (1 - a) * 10
        w["g"].set_alpha(int(170 * a))
        screen.blit(w["g"], (w["x"] - 12, y - 12))
        w["s"].set_alpha(int(255 * a))
        screen.blit(w["s"], (w["x"], y))

    if t > FADE_START:
        ov = pygame.Surface((W, H))
        ov.fill((0, 0, 0))
        ov.set_alpha(int(255 * ease_in_out((t - FADE_START) / (DURATION - FADE_START))))
        screen.blit(ov, (0, 0))


def main():
    save = "--save" in sys.argv
    writer = None
    if save:
        writer = cv2.VideoWriter("neon_heart.mp4", cv2.VideoWriter_fourcc(*"mp4v"), 30, (W, H))
    frame, prev, running = 0, 0.0, True
    t_start = pygame.time.get_ticks()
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
