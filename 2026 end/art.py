# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Created by: Neutron.py
# Instagram: @neutron.py
# GitHub: github.com/Biswajit-sahoo-code
# Original project – Please credit the creator.
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

"""Procedural graphite illustration: paper, strokes, hand, figures, memories, covers."""
import functools
import numpy as np, cv2
from engine import *

def smooth(pts, n=10):
    """Catmull-Rom curve through control points."""
    p = np.array([pts[0]] + list(pts) + [pts[-1]], float)
    out = []
    for i in range(1, len(p) - 2):
        a, b, c, d = p[i-1], p[i], p[i+1], p[i+2]
        for t in np.linspace(0, 1, n, endpoint=False):
            out.append(.5 * (2*b + (c-a)*t + (2*a-5*b+4*c-d)*t*t + (3*b-a-3*c+d)*t**3))
    out.append(p[-2])
    return np.array(out)

def stroke(img, pts, width=3, color=INK, seed=0, jitter=1.3, alpha=235, closed=False, curve=True):
    """An imperfect pencil line: two slightly disagreeing passes."""
    if len(pts) < 2: return
    base = smooth(list(pts) + ([pts[0]] if closed else [])) if curve else np.array(pts, float)
    for k in range(2):
        r = np.random.default_rng(abs(int(seed)) * 7 + k)
        j = r.normal(0, jitter * (1 + k * .7), (len(base), 2))
        j = (j + np.roll(j, 1, 0) + np.roll(j, 2, 0)) / 2
        col = (*color, int(alpha * (1 if k == 0 else .5))) if img.shape[2] == 4 else color
        cv2.polylines(img, [np.round((base + j) * 4).astype(np.int32)], False, col,
                      max(1, int(width if k == 0 else width * .6)), cv2.LINE_AA, 2)

def hatch(img, poly, spacing=11, angle=0.9, color=INK, alpha=120, width=2, seed=0):
    """Cross-hatched shading clipped to a polygon."""
    poly = np.array(poly, np.int32)
    x0, y0 = np.maximum(poly.min(0), 0); x1, y1 = np.minimum(poly.max(0), [img.shape[1], img.shape[0]])
    if x1 <= x0 or y1 <= y0: return
    layer = np.zeros((y1 - y0, x1 - x0), np.uint8)
    r = np.random.default_rng(seed)
    d = np.array([np.cos(angle), np.sin(angle)]); n = np.array([-d[1], d[0]])
    c = np.array([x1 - x0, y1 - y0]) / 2; L = np.hypot(*c) + 10
    for o in np.arange(-L, L, spacing):
        p = c + n * (o + r.normal(0, spacing * .15))
        cv2.line(layer, tuple((p - d * L).astype(int)), tuple((p + d * L).astype(int)), int(alpha), width, cv2.LINE_AA)
    mask = np.zeros_like(layer); cv2.fillPoly(mask, [poly - [x0, y0]], 255, cv2.LINE_AA)
    a = (cv2.min(layer, mask).astype(np.float32) / 255)[..., None]
    roi = img[y0:y1, x0:x1]
    new = np.array((*color, 255) if img.shape[2] == 4 else color, np.float32)
    roi[:] = (roi + (new - roi) * a).astype(np.uint8)

def fill(img, poly, color, alpha=255):
    c = (*color, alpha) if img.shape[2] == 4 else color
    cv2.fillPoly(img, [np.array(poly, np.int32)], c, cv2.LINE_AA)

def ellipse_pts(cx, cy, rx, ry, a0=0, a1=2*np.pi, n=14):
    return [(cx + rx*np.cos(a), cy + ry*np.sin(a)) for a in np.linspace(a0, a1, n)]

@functools.lru_cache(maxsize=None)
def paper(w=1400, h=2000, seed=1):
    """Aged ivory paper: fibres, stains, darkened edges."""
    base = np.ones((h, w, 3), np.float32) * np.float32([222, 208, 176])
    base *= (0.93 + 0.11 * noise(w, h, 260, seed))[..., None]
    base *= (0.975 + 0.045 * noise(w, h, 40, seed + 1))[..., None]
    base += (noise(w, h, 3, seed + 2) - .5)[..., None] * 22
    xx = np.minimum(np.arange(w), np.arange(w)[::-1]); yy = np.minimum(np.arange(h), np.arange(h)[::-1])
    edge = np.minimum(xx[None, :], yy[:, None]).astype(np.float32)
    base *= (0.68 + 0.32 * np.clip(edge / 110, 0, 1))[..., None]
    return np.clip(base, 0, 255).astype(np.uint8)

def page(seed=1, left=False, lines=True):
    img = paper(seed=seed).copy()
    if lines:
        for y in range(190, 1900, 84):
            cv2.line(img, (110, y), (1290, y), (185, 169, 140), 1, cv2.LINE_AA)
    # gutter shadow toward the spine
    g = np.linspace(.55, 1, 170, dtype=np.float32)[None, :, None]
    s = img[:, -170:] if left else img[:, :170]
    s[:] = (s * (g[:, ::-1] if left else g)).astype(np.uint8)
    return img

# ---------------- characters ----------------
def person(img, x, y, h, lean=0.0, hand=None, walk=0.0, color=INK, seed=3, sit=False):
    """One consistent character: long coat, scarf, tousled hair, ~7 heads tall. (x,y)=feet."""
    u = h / 100
    hip = np.array([x, y - 47 * u])
    neck = hip + np.array([lean * 30 * u, -34 * u])
    head = neck + np.array([lean * 7 * u + .6 * u, -8.5 * u])
    P = lambda base, dx, dy: (base[0] + dx*u, base[1] + dy*u)
    def limb(pts, w0, w1):
        c = smooth(pts, 10)
        d = np.gradient(c, axis=0); d /= np.linalg.norm(d, axis=1)[:, None] + 1e-6
        n = np.stack([-d[:, 1], d[:, 0]], 1) * np.linspace(w0, w1, len(c))[:, None] * u / 2
        poly = list(c + n) + list((c - n)[::-1])
        fill(img, poly, color)
    for side in (-1, 1):  # trousers and shoes
        ph = walk + (0 if side < 0 else np.pi)
        sw = np.sin(ph) * 9 * u if walk else 0
        foot = (x + side*3.5*u + sw, y - (max(0, np.cos(ph))*2.5*u if walk else 0) - 1.5*u)
        knee = ((hip[0] + side*3*u + foot[0])/2 + .8*u, (hip[1] + foot[1])/2)
        limb([P(hip, side*3, 4), knee, foot], 6.4, 3.4)
        fill(img, ellipse_pts(foot[0] + 1.6*u, foot[1] + .4*u, 3.6*u, 1.9*u), color)
    sh = neck + [0, 3.5 * u]
    def arm(side):
        tip = np.array(hand, float) if (hand is not None and side > 0) else hip + [side*9.5*u, 4*u]
        root = sh + [side*6*u, 0]
        elbow = (root + tip)/2 + [side*1.5*u, 3*u]
        limb([tuple(root), tuple(elbow), tuple(tip)], 5.4, 2.8)
        fill(img, ellipse_pts(tip[0], tip[1], 1.9*u, 2.3*u), color)
    arm(-1)
    flap = np.sin(walk)*1.5 if walk else 0
    coat = [P(neck, -2.5, 0), P(neck, -8, 3), P(neck, -7.4, 13), P(hip, -6, -5), P(hip, -10.5 - flap, 17),
            P(hip, -1, 19), P(hip, .5, 9), P(hip, 2.5, 19), P(hip, 10 + flap, 16.5), P(hip, 6, -5),
            P(neck, 7.4, 13), P(neck, 8, 3), P(neck, 2.5, 0)]
    fill(img, coat, color)
    hatch(img, coat, max(4, int(2*u)), 1.15, (118, 98, 80), 105, 1, seed)
    stroke(img, coat, max(1, .7*u), color, seed, .35*u, closed=True, curve=False)
    for k in (-1, 1):  # lapels
        stroke(img, [P(neck, k*3.5, 1), P(neck, k*.6, 12)], max(1, .6*u), (140, 116, 90), seed + k, .2*u, curve=False)
    arm(1)
    limb([tuple(neck + [0, 2*u]), tuple(head)], 4.2, 3.8)
    fill(img, ellipse_pts(head[0], head[1], 4.9*u, 6.2*u), color)
    fill(img, ellipse_pts(head[0] - 1*u, head[1] - 1.8*u, 6*u, 5.4*u), color)
    for i in range(16):  # tousled hair
        a = np.pi * (.85 + i / 12)
        p = head + [np.cos(a)*5*u - u, np.sin(a)*5*u - 1.5*u]
        stroke(img, [tuple(p), P(p, -2.2, -.6 + (i % 4)*.7), P(p, -3.6, 1 + (i % 3))], max(1, .55*u), color, i + seed, .25*u)
    scarf = [P(neck, -1, 2), P(neck, -9, 4 + np.sin(walk*1.3 + seed*.6)), P(neck, -17, 2.5 + np.sin(walk + seed*.9)*1.5)]
    limb(scarf, 3.6, 1.2)
    limb([P(neck, -3.5, 1), P(neck, 3.5, 1.5)], 3.2, 3.2)

HAND_BOX, HAND_TIP, _K = (820, 2560), (360, 76), 1.8

@functools.lru_cache(maxsize=None)
def hand_sprite():
    """Clean outlined illustration: back of a hand with the index finger raised."""
    w, h = HAND_BOX
    P = lambda pts: np.array(pts, float) * _K
    line = (84, 50, 34)
    # one silhouette, clockwise from the left of the forearm
    left = [(196, 1400), (194, 1100), (188, 900), (174, 760), (160, 660), (140, 580), (126, 500), (128, 440),
            (142, 385), (160, 345), (170, 320), (169, 240), (171, 160), (174, 100), (180, 62), (200, 42)]
    right = [(222, 50), (232, 80), (235, 150), (240, 205), (240, 250), (246, 300), (252, 318),
             (262, 296), (286, 290), (306, 304), (314, 338), (326, 346), (346, 340), (364, 354), (370, 386),
             (384, 394), (400, 412), (406, 460), (398, 520), (378, 590), (362, 660), (362, 720), (374, 810),
             (392, 900), (412, 1100), (424, 1400)]
    edge = smooth(P(left + right), 14)
    mask = np.zeros((h, w), np.uint8)
    cv2.fillPoly(mask, [np.int32(edge*4)], 255, cv2.LINE_AA, 2)
    col = np.ones((h, w, 3), np.float32) * np.float32([232, 190, 147])
    # soft cel shading hugging the right side and under the knuckles
    shifted = cv2.warpAffine(mask, np.float32([[1, 0, -46], [0, 1, -8]]), (w, h))
    shade = cv2.GaussianBlur(cv2.subtract(mask, shifted), (0, 0), 9).astype(np.float32) / 255
    col *= 1 - shade[..., None] * np.float32([.13, .19, .23])
    col *= (.975 + .05*noise(w, h, 4, 8))[..., None]
    img = np.dstack([np.clip(col, 0, 255), mask]).astype(np.uint8)

    def ink(pts, width=9, seed=0, curve=True):
        stroke(img, list(P(pts)), width, line, seed, .7, 255, curve=curve)

    ink(left + right, 11, 1)
    ink([(170, 320), (172, 380), (168, 430), (156, 456), (146, 452)], 9, 2)       # thumb tucked at the side
    ink([(246, 300), (254, 322), (262, 330)], 8, 3)                               # where the fingers fold
    ink([(314, 338), (320, 356)], 8, 4)
    ink([(370, 386), (373, 404)], 8, 5)
    for k, y in enumerate((178, 262)):                                            # finger joints
        ink([(193, y), (205, y + 4), (219, y + 1)], 8 - k, 6 + k)
        ink([(200, y + 11), (211, y + 12)], 4, 8 + k)
    ink([(250, 470), (256, 515), (255, 560)], 5, 10)                              # tendons
    ink([(274, 505), (272, 535)], 4, 11)
    for k, (x, y) in enumerate(((306, 372), (364, 412))):
        ink([(x, y), (x + 3, y + 16)], 6, 12 + k)
    nail = [(188, 84), (189, 62), (201, 52), (215, 62), (219, 86), (213, 104), (196, 105), (188, 84)]
    fill(img, smooth(P(nail), 12), (247, 222, 200))
    ink(nail, 6, 14)
    ink([(197, 66), (196, 80)], 5, 15)
    return img

# ---------------- the writer ----------------
def _ik(root, tip, l1, l2, bend):
    """Two-bone joint solve; returns (joint, reachable end)."""
    d = tip - root; dist = np.hypot(*d) + 1e-6
    e = d / dist; dist = min(max(dist, abs(l1 - l2) + 1), l1 + l2 - .5)
    a = (l1*l1 - l2*l2 + dist*dist) / (2*dist); h = np.sqrt(max(l1*l1 - a*a, 0))
    return root + e*a + np.array([-e[1], e[0]])*h*bend, root + e*dist

def writer(layer, x, ground, h, tip, butt, hold, crouch=0.0, step=0.0, striding=0.0):
    """Profile figure gripping a giant pencil with both hands. Page pixels."""
    u = h / 100
    ink, rim, far = (33, 27, 25), (176, 132, 86), (58, 49, 45)
    V = lambda *p: np.array(p, float)
    hip = V(x, ground - (45 - 17*crouch)*u)
    lean = .10 + .75*crouch
    neck = hip + V(np.sin(lean), -np.cos(lean))*31*u
    head = neck + V(np.sin(lean*.6), -np.cos(lean*.6))*9.5*u
    sh = neck + (hip - neck)*.14

    def tube(pts, w0, w1, col):
        c = smooth(pts, 12)
        d = np.gradient(c, axis=0); d /= np.linalg.norm(d, axis=1)[:, None] + 1e-6
        n = np.stack([-d[:, 1], d[:, 0]], 1) * np.linspace(w0, w1, len(c))[:, None]*u/2
        fill(layer, list(c + n) + list((c - n)[::-1]), col)
        for p, w in ((c[0], w0), (c[-1], w1)):
            cv2.circle(layer, (int(p[0]), int(p[1])), int(w*u/2), (*col, 255), -1, cv2.LINE_AA)

    def leg(phase, col):
        sw = np.sin(step + phase)*13*u*striding
        lift = max(0, np.cos(step + phase))*5*u*striding
        foot = V(x + sw + (7 if phase == 0 else -6)*u*(1 - striding), ground - 2*u - lift)
        knee, foot = _ik(hip.copy(), foot, 23*u, 23*u, -1)
        tube([hip, knee], 9, 6, col); tube([knee, foot], 6, 3.6, col)
        fill(layer, smooth([foot + V(-2.5, -2)*u, foot + V(3, -1.5)*u, foot + V(8, 1)*u, foot + V(7, 2.6)*u,
                            foot + V(-2.5, 2.6)*u, foot + V(-2.5, -2)*u], 6), col)

    def arm(target, col, upper):
        elbow, end = _ik(sh.copy(), target, 17*u, 16*u, 1)
        tube([sh, elbow], upper, 4.8, col); tube([elbow, end], 4.8, 3, col)
        return end

    shaft = tip - butt; L = np.linalg.norm(shaft); d = shaft / L; n = V(-d[1], d[0])
    grip_hi, grip_lo = tip - d*L*.50, tip - d*L*.74
    natural = [hip + V(5, 3)*u, hip + V(-2, 3)*u]
    g1 = natural[0]*(1 - hold) + grip_hi*hold
    g2 = natural[1]*(1 - hold) + grip_lo*hold

    leg(np.pi, far)
    far_end = arm(g2, far, 6.5)
    leg(0, ink)
    # coat: fitted shoulders, flaring hem that trails the movement
    fwd = V(np.cos(lean), np.sin(lean))
    P = lambda base, k, dy=0: base + fwd*k*u + V(0, dy*u)
    trail = 3*striding + 1.5*np.sin(step*.5)
    coat = [P(neck, -2.5, -.5), P(neck, -7.5, 4), P(neck, -7, 14), P(hip, -5.5, -4), P(hip, -9 - trail, 13),
            P(hip, -12 - trail, 21 - 6*crouch), P(hip, -1, 20 - 6*crouch), P(hip, 9, 18 - 6*crouch), P(hip, 6.5, 3),
            P(neck, 6, 17), P(neck, 7, 7), P(neck, 3, .5), P(neck, -2.5, -.5)]
    poly = smooth(coat, 8)
    fill(layer, poly, ink)
    hatch(layer, poly, max(5, int(1.7*u)), 1.2, (86, 68, 56), 130, 2, 4)
    stroke(layer, coat, max(2, int(.45*u)), ink, 5, 1.0, closed=True)
    stroke(layer, [P(neck, 4, 2), P(neck, 6.8, 8), P(neck, 6, 17), P(hip, 6.5, 3), P(hip, 8.6, 16 - 6*crouch)], max(2, int(.6*u)), rim, 6, .8, 230)
    stroke(layer, [P(neck, 1, 3), P(neck, 4.5, 12), P(hip, 1.5, 1), P(hip, 2, 18 - 6*crouch)], max(2, int(.4*u)), rim, 7, .8, 140)

    # the pencil
    neck_end = tip - d*30*u/3
    wide = 2.3*u
    body = [butt + n*wide, neck_end + n*wide, neck_end - n*wide, butt - n*wide]
    fill(layer, body, (190, 143, 62))
    fill(layer, [butt, neck_end, neck_end - n*wide, butt - n*wide], (128, 92, 44))
    fill(layer, [neck_end + n*wide, tip, neck_end - n*wide], (214, 184, 142))
    lead = tip - d*3.4*u
    fill(layer, [lead + n*.8*u, tip, lead - n*.8*u], (30, 27, 28))
    fill(layer, [butt + n*wide, butt + d*6*u + n*wide, butt + d*6*u - n*wide, butt - n*wide], (150, 84, 72))
    stroke(layer, body + [butt + n*wide], max(2, int(.45*u)), ink, 8, .9, curve=False)
    stroke(layer, [neck_end + n*wide, tip, neck_end - n*wide], max(2, int(.45*u)), ink, 9, .7, curve=False)

    def fist(p):
        cv2.ellipse(layer, (int(p[0]), int(p[1])), (int(3.2*u), int(2.5*u)), np.degrees(np.arctan2(n[1], n[0])), 0, 360,
                    (150, 112, 86, 255), -1, cv2.LINE_AA)
        for k in (-1.2, .2, 1.6):
            stroke(layer, [p + d*k*u - n*2.4*u, p + d*(k + .3)*u + n*2.2*u], max(1, int(.35*u)), ink, int(k*5) + 20, .3, 220, curve=False)

    if hold > .5: fist(far_end)
    # head in profile
    f = V(np.cos(lean*.6), np.sin(lean*.6)); up = V(f[1], -f[0])
    Q = lambda a, b: head + f*a*u + up*b*u
    tube([neck, head], 4.6, 4.2, ink)
    face = [Q(-1, 6.6), Q(3, 5.6), Q(4.6, 2.6), Q(4.4, .6), Q(6.2, -1.2), Q(4.6, -2.1), Q(4.7, -3.6),
            Q(3.6, -5.8), Q(.5, -5.6), Q(-3.6, -3), Q(-5.6, 1), Q(-4.5, 5), Q(-1, 6.6)]
    fill(layer, smooth(face, 8), ink)
    for i in range(22):  # tousled hair swept back
        a = i / 21
        p = Q(3.4 - 8.2*a, 5.4 - 3.0*a*a + .8*np.sin(i*2.1))
        stroke(layer, [p, p - f*2.8*u + up*(.9 - .2*(i % 4))*u, p - f*4.8*u - up*(.6 + .5*(i % 3))*u],
               max(2, int(.55*u)), ink, i, .5)
    stroke(layer, [Q(1.5, 6), Q(4.3, 3.4), Q(4.4, .8), Q(6, -1.1), Q(4.5, -2.6), Q(3.6, -5.6)], max(2, int(.45*u)), rim, 11, .4, 230)
    wave = np.sin(step*.8 + crouch*4)
    tube([P(neck, 1, 2), P(neck, -7, 3 + wave), P(neck, -14, 6.5 - wave), P(neck, -20, 5 + wave*1.5)], 4.4, 1.2, (96, 66, 48))
    tube([P(neck, -3.4, .5), P(neck, 3.4, 2)], 3.8, 3.8, (96, 66, 48))
    near_end = arm(g1, ink, 7)
    stroke(layer, [sh, _ik(sh.copy(), g1, 17*u, 16*u, 1)[0], near_end], max(2, int(.45*u)), rim, 12, .6, 170)
    fist(near_end)

# ---------------- memories (each 1240 x 620 at page resolution) ----------------
VW, VH = 1240, 620
def vignette_layers(kind, t):
    """Returns (flat drawing on the paper, raised pop-up layer). Both RGBA."""
    bg = np.zeros((VH, VW, 4), np.uint8); bg[..., :3] = INK
    fg = bg.copy()
    boil = int(t * 8) % 3          # hand-drawn 'boil'
    g = 530
    def ground(x0=80, x1=1160):
        stroke(bg, [(x0, g), ((x0+x1)/2, g + 6), (x1, g - 2)], 4, seed=boil)
        hatch(bg, [(x0+60, g+8), (x1-60, g+8), (x1-200, g+52), (x0+200, g+52)], 13, 2.3, alpha=110)
    if kind == "painting":
        ground()
        frame_ = [(430, 80), (830, 80), (830, 390), (430, 390)]
        for a, b in (((470, 390), (380, 530)), ((790, 390), (890, 530)), ((630, 60), (630, 520))):
            stroke(bg, [a, b], 7, seed=boil, curve=False)
        fill(fg, frame_, (238, 228, 204))
        stroke(fg, frame_, 7, seed=boil, closed=True, curve=False)
        stroke(fg, [(450, 320), (540, 230), (610, 290), (690, 190), (810, 300)], 4, seed=boil)
        hatch(fg, [(450, 320), (540, 232), (610, 292), (600, 370), (455, 372)], 12, .7, alpha=150)
        p = seg(t % 6, .2, 1.4)
        stroke(fg, ellipse_pts(740, 150, 34, 34, 0, 2*np.pi*max(p, .1)), 4, seed=boil)
        person(fg, 300, g, 300, .12, hand=(440 + 40*np.sin(t*5), 250 + 20*np.cos(t*7)), seed=boil)
    elif kind == "plane":
        ground()
        u = (t * .36) % 1.0
        path = [(280 + 800*s, 400 - 320*s + 60*np.sin(s*7)) for s in np.linspace(0, max(u, .03), 30)]
        for i in range(0, 28, 3): stroke(bg, path[i:i+2], 3, alpha=170, curve=False)
        x, y = path[-1]
        wing = [(x+90, y-30), (x-60, y-40), (x-10, y), ]
        for poly, col in ((wing, (244, 236, 214)), ([(x+90, y-30), (x-10, y), (x-35, y+45)], (190, 176, 150))):
            fill(fg, poly, col); stroke(fg, poly, 4, seed=boil, closed=True, curve=False)
        person(fg, 240, g, 260, -.05, hand=(300, 340), seed=boil)
        for i, (cx, cy) in enumerate(((620, 120), (900, 370), (420, 180))):
            stroke(bg, [(cx-80, cy), (cx-30, cy-35), (cx+20, cy-20), (cx+60, cy-40), (cx+110, cy)], 3, alpha=150, seed=i+boil)
    elif kind == "laugh":
        ground()
        b = np.sin(t * 9) * 7
        person(fg, 520, g + b*.3, 360, .16 + b*.006, hand=(625, 330 + b), seed=boil)
        person(fg, 740, g - b*.3, 330, -.18 - b*.006, hand=(820, 300 - b), seed=boil+4)
        for i in range(7):
            a = np.pi * (1.15 + i * .12); r = 190 + 14*np.sin(t*8 + i)
            stroke(bg, [(630 + np.cos(a)*r, 230 + np.sin(a)*r*.8), (630 + np.cos(a)*(r+40), 230 + np.sin(a)*(r+40)*.8)], 4, seed=i)
        stroke(bg, [(160, g), (150, 330), (190, 200)], 14, seed=boil)
        for i in range(14):
            cx, cy = 190 + 90*np.cos(i*2.4), 170 + 70*np.sin(i*1.7)
            stroke(bg, ellipse_pts(cx, cy, 55, 36), 2, seed=i+boil, alpha=160)
    elif kind == "lamp":
        ground()
        cone = [(770, 130), (830, 130), (1010, g), (560, g)]
        fill(bg, cone, (246, 196, 96), int(95 + 12*np.sin(t*11)))
        hatch(bg, [(80, 40), (700, 40), (500, g), (80, g)], 17, 1.15, alpha=85)
        stroke(bg, [(930, g), (925, 120), (880, 75), (805, 85)], 11, seed=boil)
        lamp = [(765, 90), (845, 90), (830, 135), (780, 135)]
        fill(fg, lamp, (255, 214, 130)); stroke(fg, lamp, 5, closed=True, curve=False, seed=boil)
        person(fg, 720, g, 270, -.04 + .01*np.sin(t*2), seed=boil)
        stroke(bg, [(720, g+8), (600, g+40), (540, g+55)], 16, alpha=110)
    elif kind == "window":
        fr = [(360, 50), (900, 50), (900, 550), (360, 550)]
        fill(bg, fr, (112, 112, 116), 215)
        hatch(bg, fr, 14, 1.3, alpha=120)
        person(bg, 640, 740, 640, .08 + .012*np.sin(t*1.8), hand=(700, 420), seed=boil)
        for a, b in (((630, 50), (630, 550)), ((360, 280), (900, 280))):
            stroke(fg, [a, b], 11, seed=boil, curve=False)
        stroke(fg, fr, 15, seed=boil, closed=True, curve=False)
        stroke(fg, [(320, 565), (940, 565)], 20, seed=boil, curve=False)
        r = np.random.default_rng(5)
        for i in range(70):
            x, sp, ph = r.uniform(380, 870), r.uniform(.5, 1.1), r.random()
            y = 60 + ((t*sp + ph) % 1) * 450
            stroke(fg, [(x, y), (x - 6, y + 32)], 2, (232, 236, 240), i, .4, 200, curve=False)
    elif kind == "flower":
        ground(100, 1140)
        crack = [(180, 600), (360, 545), (450, 570), (600, g), (700, 575), (820, 548), (1100, 610)]
        stroke(bg, crack, 7, seed=2, curve=False)
        stroke(bg, [(450, 570), (430, 615)], 4, seed=3); stroke(bg, [(820, 548), (870, 500), (940, 505)], 3, seed=4)
        k = .35 + .65 * seg(t, .5, 1.7)
        sway = 14*np.sin(t*2.2)
        top = (610 + sway, g - 330*k)
        stroke(fg, [(600, g), (585, g - 160*k), top], 9, (48, 62, 38), boil)
        leaf = [(590, g-120*k), (500, g-190*k), (530, g-105*k)]
        fill(fg, leaf, (112, 130, 76)); stroke(fg, leaf, 3, closed=True, seed=boil)
        for i in range(6):
            a = i*np.pi/3 + .3
            c = (top[0] + np.cos(a)*55*k, top[1] + np.sin(a)*55*k)
            pet = ellipse_pts(c[0], c[1], 44*k, 32*k)
            fill(fg, pet, (240, 190, 100)); stroke(fg, pet, 3, seed=i+boil, closed=True)
        fill(fg, ellipse_pts(top[0], top[1], 26*k, 26*k), (120, 74, 30))
    return bg, fg

def blend_rgba(dst, rgba, x, y):
    h, w = rgba.shape[:2]
    a = rgba[..., 3:].astype(np.float32) / 255
    roi = dst[y:y+h, x:x+w]
    roi[:] = (roi + (rgba[..., :3] - roi.astype(np.float32)) * a).astype(np.uint8)

# ---------------- covers and keepsakes ----------------
def ink_text(img, text, cx, cy, size, color, name="Caveat.ttf", weight=600, spacing=0):
    m = text_mask(text, name, size, weight, spacing).astype(np.float32)[..., None] / 255
    h, w = m.shape[:2]; x, y = int(cx - w/2), int(cy - h/2)
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x+w, img.shape[1]), min(y+h, img.shape[0])
    roi = img[y0:y1, x0:x1]
    roi[..., :3] = (roi[..., :3] + (np.float32(color) - roi[..., :3]) * m[y0-y:y1-y, x0-x:x1-x]).astype(np.uint8)

@functools.lru_cache(maxsize=None)
def cover(final=False):
    w, h = 1400, 2000
    tone = (38 + 34*noise(w, h, 140, 21) + 18*noise(w, h, 7, 22) + 9*noise(w, h, 2, 23))
    img = np.dstack([tone*1.12, tone*.86, tone*.68]).clip(0, 255).astype(np.uint8)
    gold = (206, 160, 86)
    for m, wd in ((70, 7), (105, 3)):
        stroke(img, [(m, m), (w-m, m), (w-m, h-m), (m, h-m)], wd, gold, m, 2.5, closed=True, curve=False)
    for cx, cy in ((180, 180), (1220, 180), (180, 1820), (1220, 1820)):
        for k in range(4):
            stroke(img, ellipse_pts(cx, cy, 25 + k*13, 25 + k*13, k*1.5, k*1.5 + 4), 3, gold, k)
    r = np.random.default_rng(9)
    for i in range(90):  # scratches
        p = r.uniform([0, 0], [w, h]); q = p + r.normal(0, 45, 2)
        cv2.line(img, tuple(p.astype(int)), tuple(q.astype(int)), (112, 88, 68), 1, cv2.LINE_AA)
    if not final:
        ink_text(img, "2026", 700, 800, 500, (228, 184, 106), weight=700)
        stroke(img, [(360, 1110), (640, 1070), (1060, 1095)], 7, gold, 4)
        ink_text(img, "a year, in pages", 700, 1230, 110, (190, 156, 100))
    else:
        ink_text(img, "2026 —", 700, 650, 330, (240, 198, 118), weight=700)
        for i, s in enumerate(("THE END OF", "A CHAPTER.")):
            ink_text(img, s, 700, 1010 + i*170, 140, (232, 196, 128), "Cormorant.ttf", 600, 8)
        stroke(img, [(450, 1410), (700, 1390), (950, 1410)], 5, gold, 8)
    return img

@functools.lru_cache(maxsize=None)
def word_page(word):
    img = page(seed=11, lines=True)
    ink_text(img, word, 700, 880, 300 if len(word) < 7 else 250, (38, 30, 27), weight=700)
    stroke(img, [(330, 1080), (720, 1055), (1070, 1070)], 6, seed=len(word))
    k = len(word)
    hatch(img, ellipse_pts(700, 1430, 260, 70), 16, .4 + k*.2, alpha=80, seed=k)
    return img

@functools.lru_cache(maxsize=None)
def pencil_sprite():
    img = np.zeros((900, 120, 4), np.uint8)
    body = [(30, 30), (90, 30), (90, 760), (30, 760)]
    fill(img, body, (178, 134, 60)); hatch(img, [(62, 30), (90, 30), (90, 760), (62, 760)], 9, 1.45, alpha=180)
    fill(img, [(30, 760), (90, 760), (60, 880)], (206, 176, 136))
    fill(img, [(48, 832), (72, 832), (60, 880)], (30, 28, 30))
    fill(img, [(30, 30), (90, 30), (90, 90), (30, 90)], (140, 78, 68))
    for p in ([(30, 30), (30, 760), (60, 880), (90, 760), (90, 30), (30, 30)], [(50, 90), (50, 760)], [(30, 100), (90, 100)]):
        stroke(img, p, 5, seed=len(p), curve=False)
    return img  # tip at (60,880)
