# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Created by: Neutron.py
# Instagram: @neutron.py
# GitHub: github.com/Biswajit-sahoo-code
# Original project – Please credit the creator.
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""Stroke-based oil-pastel portrait painter: analysis, masks and stroke generation."""
import cv2
import numpy as np

STYLES = {  # size, colour jitter, saturation, grain, relief
    "oil_pastel":    dict(size=1.0,  jit=1.0, sat=1.28, grain=0.55, relief=1.0),
    "impressionist": dict(size=1.15, jit=1.7, sat=1.22, grain=0.30, relief=1.2),
    "acrylic":       dict(size=1.1,  jit=0.8, sat=1.50, grain=0.12, relief=0.7),
}

class Painter:
    def __init__(self, path, style="oil_pastel", intensity=1.0, face=None, seed=7):
        self.rng = np.random.default_rng(seed)
        self.st, self.k = STYLES[style], float(intensity)
        img = cv2.imread(path, cv2.IMREAD_COLOR)
        if img is None:
            raise SystemExit(f"Cannot read image: {path}")
        s = min(1000 / img.shape[1], 1560 / img.shape[0])
        self.W, self.H = int(img.shape[1] * s) // 2 * 2, int(img.shape[0] * s) // 2 * 2
        self.photo = cv2.resize(img, (self.W, self.H), interpolation=cv2.INTER_AREA)
        self.face = face or self._find_face()
        self._masks()
        self._target()
        self._textures()

    def _find_face(self):
        det = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
        found = det.detectMultiScale(cv2.cvtColor(self.photo, cv2.COLOR_BGR2GRAY), 1.08, 5, minSize=(100, 100))
        if len(found):
            return tuple(int(v) for v in max(found, key=lambda f: f[2] * f[3]))
        print("No face detected; assuming it is upper-centre. Use --face x,y,w,h to correct.")
        w = int(self.W * .42)
        return ((self.W - w) // 2, int(self.H * .18), w, w)

    def _ellipse(self, cx, cy, ax, ay):
        x, y, w, h = self.face
        m = np.zeros((self.H, self.W), np.uint8)
        cv2.ellipse(m, (int(x + cx * w), int(y + cy * h)), (int(ax * w), int(ay * h)), 0, 0, 360, 255, -1)
        return m > 0

    def _masks(self):
        x, y, w, h = self.face
        H, W = self.H, self.W
        gc = np.full((H, W), cv2.GC_PR_BGD, np.uint8)
        x0, x1 = max(0, int(x - .7 * w)), min(W, int(x + 1.7 * w))
        gc[max(0, int(y - .45 * h)):H, x0:x1] = cv2.GC_PR_FGD
        gc[min(H - 1, int(y + 1.45 * h)):H, int(W * .04):int(W * .96)] = cv2.GC_PR_FGD
        gc[self._ellipse(.5, .55, .34, .42)] = cv2.GC_FGD
        gc[:int(H * .25), :int(W * .04)] = cv2.GC_BGD
        gc[:int(H * .25), int(W * .96):] = cv2.GC_BGD
        small = cv2.resize(self.photo, (W // 2, H // 2))
        sg = cv2.resize(gc, (W // 2, H // 2), interpolation=cv2.INTER_NEAREST)
        cv2.setRNGSeed(1)
        cv2.grabCut(small, sg, None, np.zeros((1, 65)), np.zeros((1, 65)), 5, cv2.GC_INIT_WITH_MASK)
        person = cv2.resize(((sg == 1) | (sg == 3)).astype(np.uint8), (W, H), interpolation=cv2.INTER_NEAREST) > 0

        lab = cv2.cvtColor(self.photo, cv2.COLOR_BGR2LAB).astype(np.float32)
        ycc = cv2.cvtColor(self.photo, cv2.COLOR_BGR2YCrCb)
        face = self._ellipse(.5, .55, .43, .57)
        skin_ref = np.median(lab[self._ellipse(.5, .62, .25, .16)], axis=0)
        top = lab[max(0, int(y - .22 * h)):max(1, y), x:x + w].reshape(-1, 3)
        hair_ref = np.median(top, axis=0) if len(top) else np.array([50., 128, 128])
        dist = lambda ref: np.sqrt((((lab - ref) * [0.6, 1.6, 1.6]) ** 2).sum(2))
        skin = (ycc[..., 1] > 134) & (ycc[..., 2] < 135) & (dist(skin_ref) < 42)
        hair = person & (dist(hair_ref) < 48) & ~(face & skin)
        features = self._ellipse(.3, .39, .15, .08) | self._ellipse(.7, .39, .15, .08) | self._ellipse(.5, .79, .2, .09)
        nose = self._ellipse(.5, .6, .14, .13)
        skin_zone = np.zeros((H, W), bool)
        skin_zone[y:min(H, int(y + 1.9 * h)), max(0, x - w // 8):min(W, x + w + w // 8)] = True
        fz = (face & (skin | features | nose)) | (skin & skin_zone & person) | features
        hair &= ~features
        clothes = person & ~hair & ~fz
        clothes[:int(y + .9 * h)] = False
        clean = lambda m: cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8)) > 0
        self.m = dict(background=~(person | fz) , hair=clean(hair), face=clean(fz),
                      clothes=clean(clothes), features=features)
        # anything in the person not yet claimed joins the hair layer
        self.m["hair"] |= person & ~(self.m["face"] | self.m["clothes"])

    def _target(self):
        smooth = cv2.bilateralFilter(self.photo, 9, 40, 7)
        hsv = cv2.cvtColor(smooth, cv2.COLOR_BGR2HSV).astype(np.float32)
        boost = np.where(self.m["face"], 1 + (self.st["sat"] - 1) * .35, self.st["sat"])
        hsv[..., 1] = np.clip(hsv[..., 1] * boost, 0, 255)
        t = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)
        q = np.clip((t.astype(np.int16) // 20) * 20 + 10, 0, 255)                                  # gentle colour quantisation
        self.target = np.where(self.m["face"][..., None], t, q).astype(np.float32)
        self.gray = cv2.cvtColor(self.photo, cv2.COLOR_BGR2GRAY)

    def _flow(self, sigma):
        g = cv2.GaussianBlur(self.gray.astype(np.float32), (0, 0), 1.2)
        gx, gy = cv2.Scharr(g, cv2.CV_32F, 1, 0), cv2.Scharr(g, cv2.CV_32F, 0, 1)
        blur = lambda a: cv2.GaussianBlur(a, (0, 0), sigma)
        xx, yy, xy = blur(gx * gx), blur(gy * gy), blur(gx * gy)
        ang = 0.5 * np.arctan2(2 * xy, xx - yy) + np.pi / 2
        coh = np.sqrt((xx - yy) ** 2 + 4 * xy ** 2) / (xx + yy + 1e-6)
        return ang.astype(np.float32), coh

    def _textures(self):
        noise = lambda s: cv2.GaussianBlur(self.rng.standard_normal((self.H, self.W)).astype(np.float32), (0, 0), s)
        fine, weave = noise(.8), noise(2.5)
        yy, xx = np.mgrid[:self.H, :self.W]
        cloth = np.sin(xx * 1.6) * np.sin(yy * 1.6)
        g = fine / fine.std() * .6 + weave / weave.std() * .25 + cloth * .35
        self.paper = (1 + g * .022).astype(np.float32)[..., None]
        self.tooth = np.clip(1 + (fine / fine.std() - .3) * self.st["grain"] * .6, .35, 1).astype(np.float32)

    def strokes(self, region, radius, steps, alpha=.93, jitter=8, sigma=5, only_error=None, canvas=None, spacing=1.0):
        """Return stroke tuples (points, radius, colour, alpha, seed) covering a region."""
        mask = self.m[region] if isinstance(region, str) else region
        ang, coh = self._flow(sigma)
        kind = region if isinstance(region, str) else ""
        yy, xx = np.mgrid[:self.H, :self.W].astype(np.float32)
        x, y, w, h = self.face
        if kind == "background":      # swirling broad dabs where the photo has no direction
            base = np.sin(xx / 130) * 1.2 + np.cos(yy / 170) * .9 - .7
            ang = np.where(coh > .45, ang, base)
        elif kind == "face":          # follow the contours of the face
            base = np.arctan2(yy - (y + h * .55), xx - (x + w * .5)) + np.pi / 2
            ang = np.where(coh > .5, ang, base)
        elif kind == "clothes":
            ang = np.where(coh > .25, ang, 1.1 + np.sin(xx / 90) * .5)
        r = max(1.3, radius * self.st["size"])
        gap = max(2.0, r * spacing / np.sqrt(self.k))
        gy, gx = np.meshgrid(np.arange(gap / 2, self.H, gap), np.arange(gap / 2, self.W, gap), indexing="ij")
        pts = np.stack([gx.ravel(), gy.ravel()], 1) + self.rng.uniform(-gap * .45, gap * .45, (gx.size, 2))
        pts[:, 0] = np.clip(pts[:, 0], 0, self.W - 1)
        pts[:, 1] = np.clip(pts[:, 1], 0, self.H - 1)
        ij = pts.astype(int)
        keep = mask[ij[:, 1], ij[:, 0]]
        if only_error is not None:
            err = cv2.GaussianBlur(np.abs(canvas - self.target).mean(2), (0, 0), 1.5)
            keep &= err[ij[:, 1], ij[:, 0]] > only_error
        pts = pts[keep]
        col_img = cv2.GaussianBlur(self.target, (0, 0), max(.6, r * .3))
        out = []
        for px, py in pts:
            c = col_img[int(py), int(px)]
            path, cx, cy, prev = [(px, py)], px, py, None
            for _ in range(steps):
                a = ang[int(cy), int(cx)]
                d = np.array([np.cos(a), np.sin(a)])
                if prev is not None and d @ prev < 0:
                    d = -d
                prev = d
                cx, cy = cx + d[0] * r * .9, cy + d[1] * r * .9
                if not (0 <= cx < self.W and 0 <= cy < self.H) or not mask[int(cy), int(cx)] \
                        or np.abs(col_img[int(cy), int(cx)] - c).sum() > 90:
                    break
                path.append((cx, cy))
            if len(path) == 1:
                path.append((px + r * .6, py - r * .4))
            j = jitter * self.st["jit"]
            col = c + self.rng.normal(0, j * .5) + self.rng.normal(0, j * .5, 3)
            rate = dict(background=.22, clothes=.2, hair=.09).get(kind, .035 if r > 3 else 0)
            if self.rng.random() < rate * self.st["jit"]:        # broken-colour accent (BGR)
                tints = [(48, 10, -30), (-30, 4, 46), (-18, 34, -8), (34, -8, 20), (-34, 16, 30)]
                col = col + np.array(tints[self.rng.integers(5)]) * (.45 if kind in ("face", "hair") else 1)
            out.append((np.array(path, np.float32), r, np.clip(col, 0, 255).astype(np.float32),
                        alpha, int(self.rng.integers(1 << 30))))
        return self._order(out)

    def _order(self, s):
        """Snake through patches so the brush travels like a hand, not at random."""
        cell = 170
        def key(t):
            px, py = t[0][0]
            row = int(py // cell)
            col = int(px // cell)
            return (row, col if row % 2 == 0 else -col, self.rng.random())
        return sorted(s, key=key)

    def stamp(self, canvas, height, cover, stroke, frac=1.0):
        pts, r, col, alpha, seed = stroke
        if frac < 1:
            pts = pts[:max(2, int(np.ceil(len(pts) * frac)))]
        pad = int(r * 2) + 2
        x0, y0 = np.maximum(pts.min(0).astype(int) - pad, 0)
        x1, y1 = np.minimum(pts.max(0).astype(int) + pad, [self.W, self.H])
        if x1 <= x0 or y1 <= y0:
            return
        p = ((pts - [x0, y0]) * 4).astype(np.int32)
        m = np.zeros((y1 - y0, x1 - x0), np.uint8)
        cv2.polylines(m, [p], False, 205, max(1, int(r * 1.7)), cv2.LINE_AA, 2)
        d = pts[-1] - pts[0]
        n = np.array([-d[1], d[0]]) / (np.linalg.norm(d) + 1e-6) * r * 4
        lc = np.random.default_rng(seed)
        for off in (-.55, 0, .55):                                   # bristle ridges
            q = (p + n * off + lc.normal(0, r, 2)).astype(np.int32)
            cv2.polylines(m, [q], False, int(lc.integers(120, 256)), max(1, int(r * .3)), cv2.LINE_AA, 2)
        b = m.astype(np.float32) / 255
        a = np.clip(b * 1.25, 0, 1) * alpha * self.tooth[y0:y1, x0:x1]
        roi = canvas[y0:y1, x0:x1]
        shade = 1 + (b - .75)[..., None] * .26 * self.st["relief"] * (b > 0)[..., None]
        roi += (col * shade - roi) * a[..., None]
        hr = height[y0:y1, x0:x1]
        hr += (b - hr) * a * .6
        cv = cover[y0:y1, x0:x1]
        cv += (1 - cv) * a
