# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Created by: Neutron.py
# Instagram: @neutron.py
# GitHub: github.com/Biswajit-sahoo-code
# Original project – Please credit the creator.
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

"""The storyboard: one continuous 25-second film. render_frame(i) -> RGB uint8."""
import functools
import numpy as np, cv2
from engine import *
from art import *

# ---------------- shared set pieces ----------------
rng = np.random.default_rng(2027)
DUST = rng.random((150, 4))

def dust(f, t, amount=1.0):
    pts = [((d[0]*W + 25*np.sin(t*.5 + d[2]*9)) % W, (d[1]*H - t*(8 + 26*d[2])) % H) for d in DUST]
    particles(f, pts, [1 + d[3]*2.6 for d in DUST], [amount*(.08 + .25*d[2]*abs(np.sin(t + d[3]*7))) for d in DUST])

def book_base(f, cam, spread=True):
    """Back boards, page-stack thickness and drop shadow."""
    x0 = -725 if spread else -10
    board = cover(False)[0:400, 0:400]
    warp_quad(f, board, cam.project(rect3(x0, -522, 725, 522, 75)), .55)
    edge = paper(seed=5)[500:900, 300:700]
    for k in range(6, 0, -1):
        z = k * 10
        warp_quad(f, edge, cam.project(rect3(x0 + 18 + k, -505 + k, 704 + k*1.5, 503 + k*1.5, z)), .34 + .075*(6-k))

def rays(f, x, y, t, strength, count=9, length=1100):
    """Volumetric light shafts."""
    if strength <= 0.01: return
    layer = np.zeros((H//8, W//8), np.float32)
    for i in range(count):
        a = -np.pi/2 + (i - count/2)*.23 + .05*np.sin(t*.7 + i*2)
        pts = [(x, y)] + [(x + np.cos(a+d)*length, y + np.sin(a+d)*length) for d in (-.035, .035)]
        cv2.fillConvexPoly(layer, (np.array(pts)/8).astype(np.int32), float(.4 + .6*((i*37) % 10)/10))
    layer = cv2.GaussianBlur(layer, (0, 0), 3)
    layer = cv2.resize(layer, (W, H))
    yy, xx = np.ogrid[0:H, 0:W]
    fall = np.clip(1 - np.sqrt(((xx-x)**2 + (yy-y)**2).astype(np.float32))/length, 0, 1)
    f += (layer*fall*strength)[..., None] * (np.float32(GOLD)/255)

def caption(f, t, text, a, b, y, size=78, color=IVORY, name="Caveat.ttf", weight=600, glow=0.0, spacing=0, shadow=.8):
    al = window(t, a, b, .2, .3)
    if al > 0:
        stamp(f, text_mask(text, name, size, weight, spacing), W/2, y - 8*seg(t, a, b), color, al,
              shadow=shadow, glow=glow, reveal=seg(t, a, a + .75))

# ---------------- scene 1: the hook ----------------
def scene_hook(f, t):
    reveal = seg(t, .45, 1.7)
    x, y, d, pitch, yaw = keyframes(t, [(0, (350, 0, 1500, .42, -.30)), (2.3, (350, 0, 2150, .26, -.12)),
                                        (3.0, (120, 0, 2500, .2, 0)), (3.5, (-20, -250, 1750, .32, 0))])
    cam = Camera(x, y - 10*np.sin(t*2), d, pitch, yaw)
    opening = seg(t, 2.38, 3.25)
    book_base(f, cam, spread=False)
    if opening > 0:
        warp_quad(f, page(seed=2), cam.project(rect3(0, -500, 700, 500, -2)))
    theta = opening * np.pi
    if opening < 1:
        page_turn(f, cam, cover(False), page(seed=3, left=True), theta, z0=-8, curl=.12, strips=14)
    else:
        warp_quad(f, page(seed=3, left=True), cam.project(rect3(-700, -500, 0, 500, -2)))
    f *= .025 + .975*reveal
    # the spark: a single gold point, visible from the first frame
    sx, sy = cam.project([(350, -40, -40)])[0]
    flare = seg(t, 0, .45) * (1 - .75*seg(t, .8, 2.0))
    add_light(f, sx, sy, 40 + 520*seg(t, .25, 1.0), strength=flare*.85)
    add_light(f, sx, sy, 26 + 6*np.sin(t*14), (255, 236, 190), 1.3*(1 - seg(t, 1.2, 1.9)))
    if t < 1.6:
        streak = flare * (1 - seg(t, .9, 1.5))
        cv2.line(f, (int(sx - 420*streak), int(sy)), (int(sx + 420*streak), int(sy)), (streak, streak*.8, streak*.5), 2, cv2.LINE_AA)
    rays(f, sx, sy + 300, t, .16*reveal*(1 - opening))
    # the hand reaches in, touches, withdraws
    if 1.0 < t < 3.0:
        come, go = seg(t, 1.05, 2.15), seg(t, 2.4, 2.95)
        tx, ty = cam.project([(350, 170, -20)])[0]
        hx, hy = lerp(1150, tx, come) + 500*go, lerp(2000, ty, come) + 600*go
        sprite(f, hand_sprite(), hx, hy, .56, lerp(-.66, -.48, come), 1 - go, lerp(.6, .97, come),
               anchor=(HAND_TIP[0]/HAND_BOX[0], HAND_TIP[1]/HAND_BOX[1]))
        pulse = seg(t, 2.12, 2.9)
        if 0 < pulse < 1:
            add_light(f, tx, ty, 80 + 600*pulse, strength=1.2*(1 - pulse))
            cv2.circle(f, (int(tx), int(ty)), int(20 + 420*pulse), (1.0*(1-pulse)+.2, .75*(1-pulse)+.15, .4*(1-pulse)), 3, cv2.LINE_AA)
    if opening > 0:
        gx, gy = cam.project([(0, 0, -30)])[0]
        add_light(f, gx, gy, 750, strength=.55*np.sin(np.pi*opening))
    for i, s in enumerate(("Some chapters hurt.", "Some change us.", "Some make us.")):
        caption(f, t, s, .55 + i*.7, 3.2, 290 + i*110, 86)

# ---------------- scene 2: the memories ----------------
# (kind, page x centre, page y centre) in world units
MEM = [("painting", -350, -320), ("plane", 350, -320), ("laugh", 350, 0),
       ("lamp", -350, 0), ("window", -350, 320), ("flower", 350, 320)]

def scene_memories(f, t):
    keys = [(3.0, (-20, -250, 1750, .32, 0))]
    times = [3.6, 4.45, 5.3, 6.1, 6.9, 7.65]
    for k, (tt, (_, mx, my)) in enumerate(zip(times, MEM)):
        side = -1 if mx < 0 else 1
        keys += [(tt - .12, (mx - 14, my + 25, 1300, .36, .09*side)),
                 (tt + .3, (mx + 14, my + 12, 1230, .33, -.02*side))]
    keys.append((8.5, (0, 0, 2900, .25, 0)))
    x, y, d, pitch, yaw = keyframes(t, keys)
    cam = Camera(x, y, d, pitch, yaw)
    book_base(f, cam)
    pages = {-1: page(seed=3, left=True), 1: page(seed=2)}
    raised = []
    for k, (kind, mx, my) in enumerate(MEM):
        c = cam.project([(mx, my, 0)])[0]
        if not (-700 < c[0] < W + 700 and -500 < c[1] < H + 500): continue
        bg, fg = vignette_layers(kind, max(0, t - times[k] + 1.0))
        side = -1 if mx < 0 else 1
        px, py = int(700 + (mx - side*350)*2 - VW/2), int((my + 500)*2 - VH/2)
        blend_rgba(pages[side], bg, px, py)
        raised.append((kind, mx, my, fg, times[k]))
    for side, x0 in ((-1, -700), (1, 0)):
        warp_quad(f, pages[side], cam.project(rect3(x0, -500, x0 + 700, 500, 0)))
    for kind, mx, my, fg, tt in raised:
        lift = 75 * seg(t, tt - .75, tt - .1) * (1 - seg(t, 7.9, 8.4))
        shadow = fg.copy(); shadow[..., :3] = (20, 14, 10); shadow[..., 3] = cv2.GaussianBlur(fg[..., 3], (0, 0), 9)
        q = rect3(mx - 310, my - 155, mx + 310, my + 155, -1)
        if lift > 1:
            warp_quad(f, shadow, cam.project(q) + np.float32([lift*.35, lift*.2]), alpha=.38)
        warp_quad(f, fg, cam.project([(a, b, -lift) for a, b, _ in q]))
    f *= np.float32([1.0, .96, .88])
    lx, ly = cam.project([(x + 180*np.sin(t), y - 200, -100)])[0]
    add_light(f, lx, ly, 900, strength=.17)
    shade = window(t, 3.25, 8.45, .4, .3)
    f[1450:] *= (1 - .9*shade*np.clip((np.arange(H - 1450)/230), 0, 1))[:, None, None].astype(np.float32)
    for s, a, b in (("Some dreams remained dreams.", 3.4, 5.0), ("Some people became memories.", 5.05, 6.65),
                    ("Some battles were fought silently.", 6.7, 8.35)):
        caption(f, t, s, a, b, 1710, 76, shadow=.95)

# ---------------- scene 3: the goodbye ----------------
WORDS = ["HOPE", "FEAR", "LOVE", "REGRET", "GROWTH", "FAILURE", "COURAGE", "MEMORIES"]
TURNS = [9.0, 9.55, 10.03, 10.45, 10.82, 11.14, 11.43, 11.7]
LOOSE = rng.random((90, 8))

@functools.lru_cache(maxsize=None)
def scrap(k):
    img = paper(seed=2)[200*k:200*k+420, 300:600].copy()
    for y in range(70, 390, 45):
        stroke(img, [(40, y), (130, y + 3), (130 + 30*((y*k) % 5), y)], 2, seed=y + k, alpha=150)
    return img

def loose_pages(f, cam, t):
    for i, r in enumerate(LOOSE):
        start = 10.9 + r[0]*1.7
        u = t - start
        if u <= 0: continue
        pos = np.array([150 + 400*r[1] + (r[2]-.5)*900*u, (r[3]-.5)*800 - (80 + 300*r[4])*u + 40*u*u,
                        -40 - 130*u + (900*u if r[5] > .3 else 0)])
        a, b = u*(1 + 4*r[6]) + i, u*(.8 + 3*r[7]) + i*2
        ax = np.array([np.cos(a), np.sin(a)*.4, np.sin(a)])*55
        ay = np.array([-np.sin(a)*np.cos(b), np.cos(b), np.sin(b)])*78
        q = [pos - ax - ay, pos + ax - ay, pos + ax + ay, pos - ax + ay]
        fade = clamp(u*5) * (1 - seg(u, 1.2, 2.6)) * (1 - seg(t, 13.0, 13.7))
        warp_quad(f, scrap(i % 6), cam.project(q), .35 + .65*abs(np.cos(b)), fade)

def catch_moment(f, t):
    """A figure reaches for one last page; it slips through the fingers."""
    al = window(t, 11.6, 13.85, .35, .5)
    if al <= 0: return
    layer = np.zeros((900, 700, 4), np.uint8)
    reach = seg(t, 11.8, 12.5); slip = seg(t, 12.55, 13.5)
    hand = (lerp(300, 430, reach), lerp(600, 330, reach) + 90*slip)
    person(layer, 240, 870, 620, .06 + .2*reach - .12*slip, hand=hand, color=(24, 20, 19), seed=int(t*8) % 3)
    rim = cv2.GaussianBlur(layer[..., 3], (0, 0), 9)
    halo = np.zeros_like(layer); halo[..., :3] = (255, 190, 100); halo[..., 3] = rim
    sprite(f, halo, 70, 1910, 1.0, 0, al*.5, anchor=(.2, 1))
    sprite(f, layer, 70, 1910, 1.0, 0, al, anchor=(.2, 1))
    px = lerp(820, 385, seg(t, 11.7, 12.5)) + 420*slip + 25*np.sin(t*9)*(1-reach)
    py = lerp(800, 1325, seg(t, 11.7, 12.5)) - 700*slip
    sprite(f, scrap(3), px, py, .42, -.4 + 2.6*slip + .15*np.sin(t*7), al*(1 - seg(t, 13.2, 13.8)))

def scene_goodbye(f, t):
    x, y, d, pitch, yaw, roll = keyframes(t, [(8.35, (0, 0, 2900, .25, 0, 0)), (9.2, (130, 0, 2350, .36, -.1, 0)),
        (11.2, (80, 0, 2650, .46, .12, -.02)), (13.2, (330, 40, 1850, .2, 0, 0)), (14.0, (350, 40, 1600, .12, 0, 0))])
    cam = Camera(x, y, d, pitch, yaw, roll)
    book_base(f, cam)
    done = sum(t >= s + .55 for s in TURNS)
    left = word_page(WORDS[done-1]) if done else page(seed=3, left=True)
    thin = 1 - seg(t, 11.9, 12.9)
    warp_quad(f, page(seed=3, left=True), cam.project(rect3(-700, -500, 0, 500)), .9)
    started = sum(t >= s for s in TURNS)
    top = word_page(WORDS[started]) if started < len(WORDS) else page(seed=4, lines=False)
    warp_quad(f, top, cam.project(rect3(0, -500, 700, 500, -1)))
    if started < len(WORDS):
        shown = sum(t >= s + .3 for s in TURNS)
        prev = TURNS[shown-1] + .3 if shown else 8.45
        pulse = window(t, prev, TURNS[shown] + .34 if shown < 8 else 12.6, .14, .14)
        m = text_mask(WORDS[min(shown, 7)], "Caveat.ttf", 180, 700)
        cx, cy = cam.project([(350, -60, -5)])[0]
        add_light(f, cx, cy, 520, strength=.38*pulse)
        caption_al = pulse
        stamp(f, m, W/2, 390, (255, 222, 160), caption_al, shadow=.5, glow=.75)
    for k, s in enumerate(TURNS):
        u = (t - s) / .62
        if 0 < u < 1:
            page_turn(f, cam, word_page(WORDS[k]), page(seed=3, left=True), ease(u)*np.pi, z0=-4, curl=1.1, strips=20)
    loose_pages(f, cam, t)
    f *= 1 - .45*window(t, 11.6, 13.9, .8, .4)
    bx, by = cam.project([(350, 0, -30)])[0]
    add_light(f, bx, by, 620, strength=.16 + .1*(1 - thin))
    catch_moment(f, t)
    caption(f, t, "And just like that...", 12.55, 14.15, 330, 92)
    caption(f, t, "the chapter ends.", 13.0, 14.15, 445, 92)

# ---------------- scene 4: the transformation ----------------
def _digits():
    def two(x): return smooth([(x+10, 40), (x+45, 4), (x+88, 30), (x+70, 80), (x+8, 160), (x+95, 156)], 14)
    zero = lambda x: smooth(ellipse_pts(x+50, 80, 46, 78, -1.6, 4.7, 16), 6)
    seven = lambda x: smooth([(x+4, 14), (x+52, 8), (x+96, 10), (x+60, 75), (x+34, 160)], 14)
    return [fn(x) + [190, 520] for fn, x in ((two, 0), (zero, 120), (two, 240), (seven, 360))]
DIGITS = _digits()     # page units (0..700 x 0..1000)

def written(t):
    """Polyline segments written so far plus current pencil-tip position."""
    u = clamp((t - 15.0) / 1.8) * 4
    segs, tip = [], DIGITS[0][0]
    for i, d in enumerate(DIGITS):
        p = clamp((u - i) / .85)
        if p > 0:
            n = max(2, int(len(d)*p)); segs.append(d[:n]); tip = d[n-1]
        gap = clamp((u - i - .85) / .15)
        if gap > 0 and i < 3: tip = d[-1] + (DIGITS[i+1][0] - d[-1])*gap
    return segs, tip

@functools.lru_cache(maxsize=None)
def sunrise_art():
    """The coloured horizon that grows out of the ink (page resolution)."""
    h, w, hz = 2000, 1400, 1100
    y = np.arange(h, dtype=np.float32)
    stops = [0, 500, 850, hz, h]
    cols = [(62, 74, 112), (150, 112, 130), (238, 150, 96), (255, 214, 140), (232, 196, 138)]
    sky = np.stack([np.interp(y, stops, [c[i] for c in cols]) for i in range(3)], 1).astype(np.float32)
    img = np.repeat(sky[:, None], w, 1) * (0.9 + .18*noise(w, h, 90, 31))[..., None]
    img = np.clip(img + (noise(w, h, 3, 32)[..., None] - .5)*26, 0, 255).astype(np.uint8)
    for k, (base, amp, col) in enumerate(((hz, 70, (142, 104, 112)), (hz+120, 90, (98, 80, 80)), (hz+300, 120, (78, 68, 50)))):
        r = np.random.default_rng(40+k)
        pts = [(x, base - amp*r.random() + amp*.6*np.sin(x/260 + k*2)) for x in range(-60, 1541, 160)]
        poly = list(smooth(pts)) + [(1500, h), (-100, h)]
        fill(img, poly, col); hatch(img, poly, 20, .6 + k*.5, alpha=65, seed=k); stroke(img, pts, 5, seed=k)
    return img

PART = rng.random((650, 6))

def scene_transform(f, t):
    x, y, d, pitch = keyframes(t, [(14.0, (350, 40, 1600, .12)), (15.0, (350, 190, 1330, .1)),
                                   (16.8, (350, 170, 1360, .05)), (18.2, (350, -30, 1420, 0)), (19.0, (350, 0, 1500, .02))])
    cam = Camera(x, y, d, pitch)
    book_base(f, cam)
    warp_quad(f, page(seed=3, left=True), cam.project(rect3(-700, -500, 0, 500)), .85)
    img = page(seed=4, lines=False)
    spread = seg(t, 17.3, 19.0)
    if spread > 0:     # colour floods outward from the sun
        yy, xx = np.mgrid[0:500, 0:350].astype(np.float32)*4
        dist = np.hypot(xx - 700, yy - 960) + 160*noise(350, 500, 24, 51)
        m = cv2.resize(np.clip((spread*1900 - dist)/220, 0, 1), (1400, 2000))
        for y0 in range(0, 2000, 500):
            a = m[y0:y0+500, :, None]; roi = img[y0:y0+500]
            roi[:] = (roi + (sunrise_art()[y0:y0+500] - roi.astype(np.float32))*a).astype(np.uint8)
    rise = seg(t, 17.2, 19.0)
    sun = (350.0, lerp(590, 455, rise))
    if rise > 0 and t > 17.6:
        cv2.circle(img, (700, int(sun[1]*2)), int(150*seg(t, 17.6, 18.5)), (255, 230, 168), -1, cv2.LINE_AA)
        if spread > .5:  # keep the near hill in front of the sun
            a = seg(spread, .5, .9)
            hill = sunrise_art()[1100:1500]
            m = (np.arange(400)[:, None] > 45 + 30*np.sin(np.arange(1400)/260.0))[..., None]*a
            roi = img[1100:1500]; roi[:] = (roi + (hill - roi.astype(np.float32))*m).astype(np.uint8)
    segs, tip = written(t)
    ink_fade = 1 - seg(t, 17.3, 18.3)
    if segs and ink_fade > 0:
        ink = img.copy()
        for k, s in enumerate(segs):
            stroke(ink, list(s*2), 20, (36, 29, 27), k, 2.4, curve=False)
        img = cv2.addWeighted(ink, ink_fade, img, 1 - ink_fade, 0)
    writer_al = 1 - seg(t, 16.95, 17.4)
    if writer_al > 0:   # the character walks in, stoops for the pencil, and writes
        walk_in = seg(t, 14.05, 14.6)
        take = seg(t, 14.78, 15.02)
        crouch = window(t, 14.5, 15.08, .26, .26)
        bx = lerp(-70, 150, walk_in)
        bx = lerp(bx, clamp(tip[0] - 130, 55, 520), seg(t, 14.8, 15.1))
        rest_butt, rest_tip = np.array((150.0, 968.0)), np.array((470.0, 968.0))
        anchor = np.array((bx + 52.0, 772.0))
        d = (tip - anchor) / np.linalg.norm(tip - anchor)
        ptip = rest_tip*(1 - take) + tip*take
        pbutt = rest_butt*(1 - take) + (tip - d*350)*take
        d_now = (ptip - pbutt) / np.linalg.norm(ptip - pbutt)
        pbutt = ptip - d_now*lerp(320, 350, take)
        layer = np.zeros((2000, 1400, 4), np.uint8)
        hold = seg(t, 14.55, 14.78)
        moving = max(1 - walk_in if t > 14.05 else 0, 0)
        stride = max(window(t, 14.0, 14.62, .1, .15), .35*window(t, 15.05, 16.8, .2, .2))
        writer(layer, bx*2, 985*2, 620, ptip*2, pbutt*2, hold, crouch, step=bx*.085, striding=stride)
        a_ = layer[..., 3:].astype(np.float32)*(writer_al*seg(t, 14.0, 14.2)/255)
        ys, xs = np.nonzero(layer[..., 3])
        if len(ys):
            sl = (slice(ys.min(), ys.max() + 1), slice(xs.min(), xs.max() + 1))
            img[sl] = (img[sl] + (layer[sl][..., :3] - img[sl].astype(np.float32))*a_[sl]).astype(np.uint8)
    warp_quad(f, img, cam.project(rect3(0, -500, 700, 500, -1)))
    to3 = lambda p, z=-4: (p[0], p[1] - 500, z)
    if 15.0 < t < 17.0:
        sx, sy = cam.project([to3(tip)])[0]
        add_light(f, sx, sy, 130, strength=.5*(1 - seg(t, 16.75, 17.0)))
    # glowing number
    glow = seg(t, 16.4, 17.1)*(1 - seg(t, 17.5, 18.3))
    glow = max(glow, .35*window(t, 15.0, 16.6, .1, .2))
    if glow > 0 and segs:
        layer = np.zeros((H//4, W//4), np.float32)
        for s in segs:
            pts = cam.project([to3(p) for p in s])/4
            cv2.polylines(layer, [np.int32(pts*4)], False, 1.0, 5, cv2.LINE_AA, 2)
        g = cv2.GaussianBlur(layer, (0, 0), 6)*1.5 + layer*.15
        f *= 1 - .28*glow
        f += cv2.resize(g, (W, H))[..., None]*(np.float32(GOLD)/255*glow)
    # ink becomes particles that gather into the sun
    if 16.9 < t < 19.0:
        allpts = np.concatenate(DIGITS)
        pos, sizes, br = [], [], []
        for i, r in enumerate(PART):
            u = seg(t, 17.0 + r[0]*.65, 17.9 + r[0]*.65 + r[1]*.35)
            start = allpts[int(r[2]*(len(allpts)-1))] + (r[3:5]-.5)*14
            rad, a = 75*np.sqrt(r[3]), r[4]*2*np.pi
            end = np.array(sun) + [rad*np.cos(a), rad*np.sin(a)]
            p = start + (end - start)*u + [np.sin(u*np.pi)*(r[5]-.5)*420, -np.sin(u*np.pi)*90*r[1]]
            pos.append(to3(p, -6 - 160*np.sin(u*np.pi)*r[5]))
            sizes.append(1.2 + 2.6*r[5]); br.append(seg(t, 16.9 + r[0]*.5, 17.2 + r[0]*.5)*(1 - .9*seg(u, .85, 1))*.85)
        particles(f, cam.project(pos), sizes, br)
    sx, sy = cam.project([to3(sun)])[0]
    s = seg(t, 17.7, 18.9)
    add_light(f, sx, sy, 300 + 800*s, strength=.6*s)
    rays(f, sx, sy, t, .28*s, 11, 1300)

# ---------------- scene 5: the final frame ----------------
@functools.lru_cache(maxsize=None)
def horizon():
    """Full-screen final landscape, oversized for a slow push-in."""
    h, w, hz = 2040, 1148, 1330
    y = np.arange(h, dtype=np.float32)
    stops = [0, 500, 950, 1200, hz, h]
    cols = [(14, 16, 30), (34, 38, 68), (112, 78, 100), (226, 132, 84), (255, 208, 132), (200, 150, 96)]
    sky = np.stack([np.interp(y, stops, [c[i] for c in cols]) for i in range(3)], 1).astype(np.float32)
    img = np.repeat(sky[:, None], w, 1)*(.9 + .2*noise(w, h, 110, 61))[..., None]
    img += (noise(w, h, 3, 62)[..., None] - .5)*20
    img = np.clip(img, 0, 255).astype(np.uint8)
    r = np.random.default_rng(63)
    for i in range(46):  # graphite cloud strokes
        cx, cy = r.uniform(0, w), r.uniform(820, 1210)
        stroke(img, [(cx-90, cy), (cx, cy - r.uniform(2, 14)), (cx+110, cy+2)], 2, (150, 92, 92), i, 2.0)
    cv2.circle(img, (w//2, hz - 8), 118, (255, 236, 184), -1, cv2.LINE_AA)
    for k, (base, amp, col) in enumerate(((hz, 36, (112, 82, 92)), (hz+70, 60, (64, 48, 54)), (hz+210, 80, (26, 22, 24)))):
        pts = [(x, base - amp*r.random()*.8 + abs(x - w/2)/w*(-amp*1.4) + amp*.6) for x in range(-40, w+200, 130)]
        poly = list(smooth(pts)) + [(w+200, h), (-100, h)]
        fill(img, poly, col); hatch(img, poly, 17, .5 + k*.6, (14, 12, 14), 95, 2, k)
        stroke(img, pts, 4, (20, 16, 18), k)
    path = list(smooth([(w/2-6, hz+40), (w/2+40, 1470), (w/2-60, 1650), (w/2-260, h)])) + \
           list(smooth([(w/2+340, h), (w/2+90, 1650), (w/2+90, 1470), (w/2+6, hz+40)]))
    fill(img, path, (130, 98, 72)); hatch(img, path, 13, 0.05, (52, 38, 32), 110, 1, 9)
    return img

def scene_final(f, t):
    closing = seg(t, 19.15, 20.25)
    x, y, d, pitch, yaw = keyframes(t, [(19.0, (350, 0, 1500, .02, 0)), (20.1, (150, 0, 2800, .3, .1)),
                                        (20.7, (350, 0, 2200, .26, -.12)), (21.35, (700, 0, 500, .05, -.3))])
    cam = Camera(x, y, d, pitch, yaw)
    theta = (1 - closing)*np.pi
    book_base(f, cam, spread=closing < .5)
    img = page(seed=4, lines=False).copy()
    img[:] = sunrise_art()
    cv2.circle(img, (700, 910), 150, (255, 230, 168), -1, cv2.LINE_AA)
    if closing < 1:
        warp_quad(f, img, cam.project(rect3(0, -500, 700, 500, -1)), 1 - .4*closing)
        page_turn(f, cam, cover(True), page(seed=3, left=True), theta, z0=-10, curl=.1, strips=14)
    else:
        warp_quad(f, cover(True), cam.project(rect3(0, -505, 708, 505, -10)))
    light = seg(t, 19.8, 20.6)
    edge = cam.project([(706, -470, 10), (706, 470, 10)])
    if light > 0:
        layer = np.zeros((H//4, W//4), np.float32)
        cv2.line(layer, tuple((edge[0]/4).astype(int)), tuple((edge[1]/4).astype(int)), 1.0, 3, cv2.LINE_AA)
        g = cv2.GaussianBlur(layer, (0, 0), 9)*9 + layer
        f += cv2.resize(g, (W, H))[..., None]*(np.float32(GOLD)/255*light*(.9 + .1*np.sin(t*12)))
        m = edge.mean(0)
        add_light(f, m[0], m[1], 200 + 1700*seg(t, 20.6, 21.35), (255, 224, 160), light*(.45 + 1.3*seg(t, 20.8, 21.35)))

def scene_horizon(f, t):
    u = seg(t, 21.0, 25.0)
    big = horizon()
    s = lerp(1.07, 1.0, u)
    M = np.float32([[s, 0, W/2 - s*574], [0, s, 1330 - s*1360]])
    f[:] = cv2.warpAffine(big, M, (W, H), borderMode=cv2.BORDER_REPLICATE).astype(np.float32)/255
    add_light(f, W/2, 1300, 620, strength=.42 + .05*np.sin(t*2))
    rays(f, W/2, 1300, t, .2, 13, 1200)
    # a tiny figure walks toward the sunrise
    away = seg(t, 21.0, 25.6)
    fy, fh = lerp(1740, 1545, away), lerp(215, 130, away)
    layer = np.zeros((320, 240, 4), np.uint8)
    person(layer, 120, 290, fh, 0, walk=t*5.2, color=(18, 14, 16), seed=int(t*8) % 3)
    sh = np.zeros((int(fh*1.6), 90, 4), np.uint8)
    cv2.ellipse(sh, (45, int(fh*.8)), (14, int(fh*.75)), 0, 0, 360, (15, 10, 12, 120), -1, cv2.LINE_AA)
    sprite(f, sh, W/2, fy - 4, anchor=(.5, 0))
    sprite(f, layer, W/2, fy, anchor=(.5, 290/320))
    for i in range(3):
        bx = 300 + i*70 + (t-21)*28; by = 930 - i*34 - (t-21)*14; w_ = 16 + 7*np.sin(t*7 + i)
        cv2.polylines(f, [np.int32([(bx-18, by-w_*.5), (bx, by), (bx+18, by-w_*.5)])], False, (.12, .09, .12), 3, cv2.LINE_AA)
    for k, (s_, a, y, sz) in enumerate((("THANK YOU, 2026.", 21.5, 400, 94), ("FOR EVERYTHING.", 22.15, 530, 70),
                                        ("HELLO, 2027.", 22.95, 730, 118))):
        al = seg(t, a, a + .6)
        stamp(f, text_mask(s_, "Cormorant.ttf", sz, 600, 6), W/2, y + 14*(1-al),
              (255, 224, 164) if k == 2 else IVORY, al, shadow=.55, glow=.45 if k == 2 else 0)

# ---------------- timeline ----------------
def render_scene(t):
    f = np.zeros((H, W, 3), np.float32)
    f[:] = (.014, .012, .012)
    if t < 3.25: scene_hook(f, t)
    elif t < 8.4: scene_memories(f, t)
    elif t < 14.0: scene_goodbye(f, t)
    elif t < 19.0: scene_transform(f, t)
    elif t < 21.35: scene_final(f, t)
    else: scene_horizon(f, t)
    return f

def render_frame(i):
    t = i / FPS
    f = render_scene(t)
    # seamless joins: brief dissolves where the set changes
    for cut, fn, half in ((3.25, scene_hook, .25), (8.4, scene_memories, .25), (14.0, scene_goodbye, .2), (19.0, scene_transform, .2)):
        if 0 <= t - cut < half:
            old = np.zeros_like(f); old[:] = (.014, .012, .012); fn(old, t)
            a = (t - cut)/half
            f = old*(1 - a) + f*a
    if 20.95 < t < 21.9:   # pass through the golden light
        flash = window(t, 20.95, 21.9, .4, .5)
        f += (np.float32([1.0, .87, .62]) - f)*min(1.0, flash*1.05)
    dust(f, t, .9 if t < 14 else .7)
    dof = .85*window(t, 3.3, 8.2, .5, .4) + .25*window(t, 11.6, 14.0)
    out = finish(f, i, dof)
    if t > DUR - .25: out = (out*(1 - .5*seg(t, DUR - .25, DUR))).astype(np.uint8)
    return out
