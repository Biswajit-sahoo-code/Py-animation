#!/usr/bin/env python3
"""
Gojo Satoru - COLOUR Terminal Sketch Animation
=======================================
Recreates a reference image as a full-colour ASCII/Unicode pencil sketch that is
"drawn" stroke by stroke like a human artist, both live in the terminal (ANSI)
and as a 1920x1080 / 30 FPS MP4 video (gojo_terminal_sketch.mp4).

Pipeline
    1. analyse   : segment hair / face / eyes / hand / clothing, detect edges,
                   build a tonal map                                (Analysis)
    2. plan      : turn edges into ordered pen strokes, hatching passes and
                   construction lines, grouped into 7 anatomical stages (Planner)
    3. animate   : a frame generator replays the plan with organic speed (Engine)
    4. render    : the SAME frames go to the terminal and/or the MP4 writer
                   (TerminalRenderer / VideoRenderer)

Usage:  python gojo_terminal_sketch.py --image gojo.jpg
"""
import argparse
import math
import os
import random
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

# --------------------------------------------------------------------------
# Constants
# --------------------------------------------------------------------------
FPS = 30
VIDEO_W, VIDEO_H = 1920, 1080
OUT_NAME = "gojo_terminal_sketch_color.mp4"
CON_COL = (175, 165, 215)      # colour of construction (guide) lines

TONE_RAMP = " .`',:;-~+=!i/|(1{[*?x#%8&@"      # light -> dense
SHADOW_RAMP = "·:/x%#"                          # sparse -> dense (drawn dim)
OUTLINE = "-\\|/"                               # horizontal, \, vertical, /
CON_CHARS = ".·:+"                              # construction (guide) lines
CURSOR = "█"
CHARS = list(dict.fromkeys(" " + TONE_RAMP + SHADOW_RAMP + OUTLINE + CON_CHARS + CURSOR + "_"))
CIDX = {c: i for i, c in enumerate(CHARS)}
SH = 0.28                                       # tone below this = shadow

REG_BG, REG_FACE, REG_EYE, REG_HAIR, REG_HAND, REG_CLOTH = range(6)

STAGE_NAMES = [
    "INITIAL SKETCH  - construction lines",
    "FACIAL OUTLINE  - jaw, ears, cheeks",
    "EYES            - iris, pupil, glints",
    "HAIR            - strand by strand",
    "HAND GESTURE    - fingers & sign",
    "CLOTHING        - collar, folds",
    "FINAL SHADING   - contrast & refine",
]
SHORT_NAMES = ["Initial sketch", "Facial outline", "Eyes", "Hair",
               "Hand gesture", "Clothing", "Final shading"]

BOOT_FRAMES = 90
PAUSE_FRAMES = 10
END_FRAMES = 150
STAGE_FRAMES = [100, 170, 120, 270, 170, 170, 220]


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------
def fill_holes(mask):
    cnts, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    out = np.zeros_like(mask, dtype=np.uint8)
    cv2.drawContours(out, cnts, -1, 1, -1)
    return out


def largest_component(mask):
    n, lab, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=8)
    if n <= 1:
        return mask.astype(np.uint8)
    k = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    return (lab == k).astype(np.uint8)


def ellipse_k(size):
    size = max(1, int(size)) | 1
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size))


def zhang_suen(img):
    """Thin a boolean image to 1-cell wide lines (vectorised Zhang-Suen)."""
    im = img.astype(np.uint8).copy()
    changed = True
    while changed:
        changed = False
        for step in (0, 1):
            p = np.pad(im, 1)
            P2, P3, P4, P5 = p[:-2, 1:-1], p[:-2, 2:], p[1:-1, 2:], p[2:, 2:]
            P6, P7, P8, P9 = p[2:, 1:-1], p[2:, :-2], p[1:-1, :-2], p[:-2, :-2]
            seq = [P2, P3, P4, P5, P6, P7, P8, P9, P2]
            B = sum(seq[:8])
            A = sum(((seq[i] == 0) & (seq[i + 1] == 1)).astype(np.uint8) for i in range(8))
            if step == 0:
                c = (P2 * P4 * P6 == 0) & (P4 * P6 * P8 == 0)
            else:
                c = (P2 * P4 * P8 == 0) & (P2 * P6 * P8 == 0)
            rm = (im == 1) & (B >= 2) & (B <= 6) & (A == 1) & c
            if rm.any():
                im[rm] = 0
                changed = True
    return im.astype(bool)


def smoothstep(u):
    return u * u * (3 - 2 * u)


# --------------------------------------------------------------------------
# 1. IMAGE ANALYSIS
# --------------------------------------------------------------------------
class Analysis:
    """Segments the reference portrait and produces cell-grid maps."""

    def __init__(self, img_bgr, cols, rows, bx=6, by=10):
        self.C, self.R, self.bx, self.by = cols, rows, bx, by
        Wk, Hk = cols * bx, rows * by
        self.Wk, self.Hk = Wk, Hk
        k = Wk / 672.0
        work = cv2.resize(img_bgr, (Wk, Hk), interpolation=cv2.INTER_AREA)
        blur = cv2.GaussianBlur(work, (0, 0), 1.2 * max(k, 0.6))
        hsv = cv2.cvtColor(blur, cv2.COLOR_BGR2HSV)
        h, s, v = [hsv[..., i].astype(np.int32) for i in range(3)]
        yy, xx = np.mgrid[0:Hk, 0:Wk]

        def poly(pts):
            m = np.zeros((Hk, Wk), np.uint8)
            cv2.fillPoly(m, [np.array([[x * Wk, y * Hk] for x, y in pts], np.int32)], 1)
            return m.astype(bool)

        # ---- raw colour masks -------------------------------------------
        skin = (((h <= 20) | (h >= 163)) & (s > 20) & (s < 100) & (v > 140))
        shade_zone = poly([(0.18, 0.36), (0.82, 0.36), (0.82, 0.70), (0.18, 0.70)])
        skin_dark = ((h >= 160) & (h <= 179) & (s > 80) & (v > 40) & (v < 150)) & shade_zone
        eyes = ((h >= 92) & (h <= 116) & (s > 55) & (v > 140))
        eyes &= poly([(0.28, 0.28), (0.85, 0.28), (0.85, 0.58), (0.28, 0.58)])
        eyes = cv2.morphologyEx(eyes.astype(np.uint8), cv2.MORPH_OPEN, ellipse_k(3 * k))
        eyes = cv2.dilate(eyes, ellipse_k(11 * k))
        white = ((s < 62) & (v > 190) & (h <= 142) & ~skin & (eyes == 0))
        white = cv2.morphologyEx(white.astype(np.uint8), cv2.MORPH_OPEN, ellipse_k(3 * k))

        # ---- hair ---------------------------------------------------------
        hair = cv2.morphologyEx(white, cv2.MORPH_CLOSE, ellipse_k(21 * k))
        hair = largest_component(fill_holes(hair))
        hair_top = poly([(0, 0), (1, 0), (1, 0.66), (0, 0.66)])
        hair = (hair.astype(bool) & hair_top)

        # ---- hand (skin inside hand polygon) & face -------------------------
        hand_poly = poly([(0.39, 0.485), (0.48, 0.485), (0.50, 0.62), (0.64, 0.64),
                          (0.68, 0.72), (0.66, 0.90), (0.58, 1.0), (0.33, 1.0),
                          (0.33, 0.80), (0.36, 0.66)])
        skin_c = cv2.morphologyEx((skin | skin_dark).astype(np.uint8), cv2.MORPH_CLOSE, ellipse_k(7 * k))
        skin_c = cv2.morphologyEx(skin_c, cv2.MORPH_OPEN, ellipse_k(3 * k)).astype(bool)
        hand = skin_c & hand_poly & (yy > 0.47 * Hk)
        hand = largest_component(cv2.morphologyEx(hand.astype(np.uint8), cv2.MORPH_CLOSE, ellipse_k(9 * k))).astype(bool)
        face_zone = poly([(0.10, 0.12), (0.90, 0.12), (0.90, 0.72), (0.10, 0.72)])
        face = skin_c & ~hand & face_zone & ~hair
        face = cv2.morphologyEx(face.astype(np.uint8), cv2.MORPH_CLOSE, ellipse_k(11 * k))
        face = largest_component(fill_holes(face)).astype(bool) & ~hand

        # ---- clothing ---------------------------------------------------------
        cloth_poly = poly([(0, 0.72), (0.12, 0.68), (0.30, 0.665), (0.50, 0.66), (0.72, 0.665),
                           (0.88, 0.68), (1.0, 0.70), (1, 1), (0, 1)])
        bgpink = ((h >= 135) & (h <= 172) & (s > 110) & (v > 200))
        bgpink = cv2.morphologyEx(bgpink.astype(np.uint8), cv2.MORPH_OPEN, ellipse_k(5 * k)).astype(bool)
        cloth = cloth_poly & ~bgpink & ~hand & ~hair
        cloth = cv2.morphologyEx(cloth.astype(np.uint8), cv2.MORPH_OPEN, ellipse_k(7 * k))
        n_, lab_, st_, _ = cv2.connectedComponentsWithStats(cloth, connectivity=8)
        keep = np.zeros_like(cloth, bool)
        for i_ in range(1, n_):
            if st_[i_, cv2.CC_STAT_AREA] > 0.004 * Wk * Hk:
                keep |= lab_ == i_
        cloth = keep & ~hand

        eyes = eyes.astype(bool)
        self.masks = dict(face=face, eyes=eyes, hair=hair & ~eyes & ~face, hand=hand, cloth=cloth)

        # ---- cell labels --------------------------------------------------------
        def frac(m):
            return cv2.resize(m.astype(np.float32), (cols, rows), interpolation=cv2.INTER_AREA)

        reg = np.zeros((rows, cols), np.uint8)
        for lab, key, th in ((REG_CLOTH, "cloth", 0.40), (REG_FACE, "face", 0.35),
                             (REG_HAIR, "hair", 0.40), (REG_HAND, "hand", 0.40),
                             (REG_EYE, "eyes", 0.30)):
            reg[frac(self.masks[key]) > th] = lab
        self.reg = reg
        self.subject = reg > 0

        # ---- eye centres (cell coordinates) -------------------------------------------
        n, lab, st, cen = cv2.connectedComponentsWithStats(eyes.astype(np.uint8))
        cands = sorted([(st[i, cv2.CC_STAT_AREA], cen[i]) for i in range(1, n)], key=lambda t: -t[0])[:2]
        if len(cands) < 2:   # fallback guess
            cands = [(1, np.array([0.41 * Wk, 0.43 * Hk])), (1, np.array([0.63 * Wk, 0.44 * Hk]))]
        cs = sorted([c for _, c in cands], key=lambda c: c[0])
        self.eye_px = [np.array(c, float) for c in cs]

        # ---- tone map -------------------------------------------------------------------
        lab_img = cv2.cvtColor(work, cv2.COLOR_BGR2LAB)
        Lc = cv2.createCLAHE(2.0, (8, 8)).apply(lab_img[..., 0]).astype(np.float32) / 255.0
        Lcell = cv2.resize(Lc, (cols, rows), interpolation=cv2.INTER_AREA)
        T = np.zeros((rows, cols), np.float32)
        spec = {REG_HAIR: (0.20, 0.80, 0.8), REG_FACE: (0.22, 0.62, 0.9),
                REG_HAND: (0.22, 0.62, 0.9), REG_CLOTH: (0.05, 0.50, 1.2),
                REG_EYE: (0.62, 0.38, 0.8)}
        for lab_id, (base, span, gam) in spec.items():
            m = reg == lab_id
            if m.sum() < 4:
                continue
            lo, hi = np.percentile(Lcell[m], (3, 97))
            tk = np.clip((Lcell - lo) / max(hi - lo, 1e-3), 0, 1) ** gam
            T[m] = (base + span * tk)[m]
        self.T = T
        # per-cell colour sampled from the reference (saturation boosted, value normalised)
        cc = cv2.resize(work, (cols, rows), interpolation=cv2.INTER_AREA)
        chsv = cv2.cvtColor(cc, cv2.COLOR_BGR2HSV).astype(np.float32)
        chsv[..., 1] = np.clip(chsv[..., 1] * 1.7, 0, 255)
        chsv[..., 2] = np.clip(120 + chsv[..., 2] * 0.55 + 0.0, 0, 255) * 1.0
        chsv[..., 2] = np.maximum(chsv[..., 2], 215)
        self.cellcol = cv2.cvtColor(chsv.astype(np.uint8), cv2.COLOR_HSV2RGB)

        # ---- edges --------------------------------------------------------------------------
        e = cv2.Canny(blur, 45, 130) > 0
        e &= cv2.resize(cv2.dilate(self.subject.astype(np.uint8), np.ones((3, 3), np.uint8)),
                        (Wk, Hk), interpolation=cv2.INTER_NEAREST) > 0
        cnt = e.reshape(rows, by, cols, bx).sum(axis=(1, 3))
        edge = cnt >= max(4, int(0.10 * bx * by))
        edge = zhang_suen(edge)
        n, lab, st, _ = cv2.connectedComponentsWithStats(edge.astype(np.uint8), connectivity=8)
        for i in range(1, n):
            if st[i, cv2.CC_STAT_AREA] < 3:
                edge[lab == i] = False
        self.edge = edge

    def debug_image(self):
        cols = {REG_FACE: (140, 180, 255), REG_EYE: (255, 255, 0), REG_HAIR: (255, 255, 255),
                REG_HAND: (80, 140, 255), REG_CLOTH: (140, 60, 90)}
        out = np.zeros((self.R, self.C, 3), np.uint8)
        for k, c in cols.items():
            out[self.reg == k] = c
        out[self.edge] = (0, 255, 0)
        return cv2.resize(out, (self.C * 8, self.R * 12), interpolation=cv2.INTER_NEAREST)


# --------------------------------------------------------------------------
# 2. STROKE PLANNING
# --------------------------------------------------------------------------
def trace_strokes(edge):
    """Split a thin edge map into ordered cell paths (pen strokes)."""
    pts = set(zip(*[a.tolist() for a in np.nonzero(edge)]))

    def nbrs(p):
        return [(p[0] + dr, p[1] + dc) for dr in (-1, 0, 1) for dc in (-1, 0, 1)
                if (dr or dc) and (p[0] + dr, p[1] + dc) in pts]

    deg = {p: len(nbrs(p)) for p in pts}
    unvis, strokes = set(pts), []
    while unvis:
        start = min(unvis, key=lambda p: (deg[p], p))
        path, cur, d = [start], start, None
        unvis.discard(start)
        while True:
            cand = [q for q in nbrs(cur) if q in unvis]
            if not cand:
                break
            if d is None:
                q = min(cand, key=lambda q: (abs(q[0] - cur[0]) + abs(q[1] - cur[1]), deg[q]))
            else:
                def score(q):
                    v = np.array([q[0] - cur[0], q[1] - cur[1]], float)
                    return float(v @ d) / (np.linalg.norm(v) + 1e-9) - 0.05 * deg[q]
                q = max(cand, key=score)
            v = np.array([q[0] - cur[0], q[1] - cur[1]], float)
            d = v / (np.linalg.norm(v) + 1e-9) if d is None else 0.6 * d + 0.4 * v / (np.linalg.norm(v) + 1e-9)
            unvis.discard(q)
            path.append(q)
            cur = q
        strokes.append(path)
    return strokes


def hatch_strokes(mask, cw, chh, angle=58.0, spacing=1.0):
    """Parallel diagonal pencil-hatching lines covering `mask` (list of cell paths)."""
    rs, cs = np.nonzero(mask)
    if len(rs) == 0:
        return []
    a = math.radians(angle)
    x, y = cs * cw, rs * chh
    key = np.floor((x * math.sin(a) + y * math.cos(a)) / (chh * spacing)).astype(int)
    t = x * math.cos(a) - y * math.sin(a)
    order = np.lexsort((t, key))
    strokes, cur, last = [], [], None
    for i in order:
        if last is not None and key[i] != last:
            strokes.append(cur)
            cur = []
        cur.append((int(rs[i]), int(cs[i])))
        last = key[i]
    if cur:
        strokes.append(cur)
    return [s if i % 2 == 0 else s[::-1] for i, s in enumerate(strokes)]


@dataclass
class Stage:
    name: str
    ops: list
    frames: int


class Planner:
    """Creates the ordered drawing operations for the 7 stages.

    op = (kind, r, c, char_idx, brightness)
         kind 0 = draw on art layer, 1 = draw on construction layer, 2 = move pencil
    """

    def __init__(self, A: Analysis, cw, chh, seed=7):
        self.A, self.cw, self.chh = A, cw, chh
        self.R, self.C = A.R, A.C
        self.rng = random.Random(seed)
        R, C = self.R, self.C
        self.sim_ch = np.zeros((R, C), np.int16)       # simulated art layer while planning
        self.sim_b = np.zeros((R, C), np.float32)
        self.con_ch = np.zeros((R, C), np.int16)
        self.con_b = np.zeros((R, C), np.float32)
        self._build_targets()
        self.stages = [self._construction(), self._face(), self._eyes(), self._hair(),
                       self._hand(), self._cloth(), self._final()]
        for st, f in zip(self.stages, STAGE_FRAMES):
            st.frames = f

    # ---- target layers ------------------------------------------------------
    def _build_targets(self):
        A, R, C = self.A, self.R, self.C
        reg, T = A.reg, A.T
        # outline strokes with directional characters
        strokes = trace_strokes(A.edge)
        self.ol_ch = np.zeros((R, C), np.int16)
        self.ol_b = np.zeros((R, C), np.float32)
        self.strokes = {k: [] for k in range(1, 6)}
        base_b = {REG_FACE: 0.88, REG_EYE: 1.0, REG_HAIR: 1.0, REG_HAND: 0.9, REG_CLOTH: 0.72}
        for path in strokes:
            labs = []
            for (r, c) in path:
                for dr in (-1, 0, 1):
                    for dc in (-1, 0, 1):
                        rr, cc = r + dr, c + dc
                        if 0 <= rr < R and 0 <= cc < C and reg[rr, cc] > 0:
                            labs.append(int(reg[rr, cc]))
            if not labs:
                continue
            lab = max(set(labs), key=labs.count)
            if len(path) < 2 and lab != REG_EYE:
                continue
            n = len(path)
            for i, (r, c) in enumerate(path):
                a, b = path[max(i - 2, 0)], path[min(i + 2, n - 1)]
                dx, dy = (b[1] - a[1]) * self.cw, (b[0] - a[0]) * self.chh
                if dx == 0 and dy == 0:
                    phi = 0.0
                else:
                    phi = math.atan2(dy, dx) % math.pi
                if phi < math.pi / 8 or phi >= 7 * math.pi / 8:
                    o = 0
                elif phi < 3 * math.pi / 8:
                    o = 1
                elif phi < 5 * math.pi / 8:
                    o = 2
                else:
                    o = 3
                self.ol_ch[r, c] = CIDX[OUTLINE[o]]
                self.ol_b[r, c] = base_b[lab]
            self.strokes[lab].append(path)
        # tone / shadow layers
        self.tone_ch = np.zeros((R, C), np.int16)
        self.tone_b = np.zeros((R, C), np.float32)
        self.sh_ch = np.zeros((R, C), np.int16)
        self.sh_b = np.zeros((R, C), np.float32)
        N = len(TONE_RAMP)
        for r in range(R):
            for c in range(C):
                if reg[r, c] == 0:
                    continue
                t = float(T[r, c])
                if t < SH:
                    d = t / SH
                    self.sh_ch[r, c] = CIDX[SHADOW_RAMP[min(len(SHADOW_RAMP) - 1, int((1 - d) * len(SHADOW_RAMP)))]]
                    self.sh_b[r, c] = 0.22 + 0.16 * d
                else:
                    lvl = max(1, int((t - SH) / (1 - SH) * (N - 1)))
                    self.tone_ch[r, c] = CIDX[TONE_RAMP[lvl]]
                    self.tone_b[r, c] = 0.42 + 0.58 * t
        ol = self.ol_ch > 0
        self.fin_ch = np.where(ol, self.ol_ch, np.where(self.sh_ch > 0, self.sh_ch, self.tone_ch)).astype(np.int16)
        self.fin_b = np.where(ol, self.ol_b, np.where(self.sh_ch > 0, self.sh_b, self.tone_b)).astype(np.float32)

    # ---- op helpers ------------------------------------------------------------
    def _put(self, ops, r, c, ch, b):
        if self.sim_ch[r, c] == ch and abs(self.sim_b[r, c] - b) < 1e-3:
            return
        self.sim_ch[r, c], self.sim_b[r, c] = ch, b
        ops.append((0, r, c, int(ch), float(b)))

    def _move(self, ops, r, c):
        ops.append((2, r, c, 0, 0.0))

    def _stroke_ops(self, ops, strokes, gain):
        """Draw outline strokes; pen lifts between strokes."""
        for path in strokes:
            self._move(ops, *path[0])
            for (r, c) in path:
                self._put(ops, r, c, self.ol_ch[r, c], self.ol_b[r, c] * gain)

    def _tone_ops(self, ops, mask, passes, use_shadow=False, order=None):
        """Hatch-fill `mask` in several passes (light -> final)."""
        m = mask & (self.ol_ch == 0)
        strokes = order if order is not None else hatch_strokes(m, self.cw, self.chh)
        for pi, (frac, gain) in enumerate(passes):
            last = pi == len(passes) - 1
            for s in strokes:
                self._move(ops, *s[0])
                for (r, c) in s:
                    if not m[r, c]:
                        continue
                    if use_shadow and self.sh_ch[r, c] > 0:
                        if last:
                            self._put(ops, r, c, self.sh_ch[r, c], self.sh_b[r, c])
                        continue
                    if self.tone_ch[r, c] == 0:
                        continue
                    if last:
                        self._put(ops, r, c, self.tone_ch[r, c], self.tone_b[r, c] * gain)
                    else:
                        lvl = int(TONE_RAMP.index(CHARS[self.tone_ch[r, c]]) * frac)
                        if lvl > 0:
                            self._put(ops, r, c, CIDX[TONE_RAMP[lvl]], self.tone_b[r, c] * gain)

    def _shadow_ops(self, ops, mask):
        m = mask & (self.sh_ch > 0) & (self.ol_ch == 0)
        for s in hatch_strokes(m, self.cw, self.chh, angle=35, spacing=1.0):
            self._move(ops, *s[0])
            for (r, c) in s:
                self._put(ops, r, c, self.sh_ch[r, c], self.sh_b[r, c])

    def _region(self, lab):
        return self.A.reg == lab

    # ---- stage 1: construction lines -----------------------------------------------
    def _construction(self):
        A = self.A
        ops = []
        bx, by = A.bx, A.by

        def cell(x, y):
            return int(round(y / by - 0.5)), int(round(x / bx - 0.5))

        def raster(p0, p1, dash=2):
            (r0, c0), (r1, c1) = cell(*p0), cell(*p1)
            n = max(abs(r1 - r0), abs(c1 - c0), 1)
            out = []
            for i in range(n + 1):
                r = int(round(r0 + (r1 - r0) * i / n))
                c = int(round(c0 + (c1 - c0) * i / n))
                if 0 <= r < self.R and 0 <= c < self.C and i % dash == 0:
                    out.append((r, c))
            return out

        def poly_pts(pts, dash=2):
            out = []
            for a, b in zip(pts[:-1], pts[1:]):
                out += raster(a, b, dash)
            return out

        e1, e2 = A.eye_px
        mid = (e1 + e2) / 2
        d = float(np.linalg.norm(e2 - e1))
        th = math.atan2(e2[1] - e1[1], e2[0] - e1[0])
        ux, uy = math.cos(th), math.sin(th)          # along eye line
        vx, vy = -uy, ux                              # down the face
        py = by / bx                                  # pixel aspect already isotropic in work space

        def P(a, b):
            """point in face coordinates: a*d along eye-line, b*d down the face"""
            return (mid[0] + (a * ux + b * vx) * d, mid[1] + (a * uy + b * vy) * d)

        def ellipse(ca, cb, ra, rb, t0=0, t1=360, n=90):
            pts = []
            for k in range(n + 1):
                t = math.radians(t0 + (t1 - t0) * k / n)
                pts.append(P(ca + ra * math.cos(t), cb + rb * math.sin(t)))
            return pts

        groups = [
            poly_pts(ellipse(0, -0.12, 1.30, 1.72), 2),                               # head
            poly_pts([P(0, -1.9), P(0, 1.62)], 2),                                    # centre axis
            poly_pts([P(-1.5, 0), P(1.5, 0)], 2),                                     # eye line
            poly_pts([P(-1.25, -0.35), P(1.25, -0.35)], 3),                           # brow line
            poly_pts([P(-1.2, 0.72), P(1.2, 0.72)], 3),                               # nose line
            poly_pts([P(-1.1, 1.02), P(1.1, 1.02)], 3),                               # mouth line
            poly_pts(ellipse(0, -0.55, 1.75, 1.85, 195, 345, 50), 2),                 # hair volume
            poly_pts(ellipse(-1.28, 0.38, 0.18, 0.42), 2),                            # ear L
            poly_pts(ellipse(1.28, 0.38, 0.18, 0.42), 2),                             # ear R
            poly_pts([P(-0.9, 1.45), P(-2.1, 2.6)], 2),                               # shoulder L
            poly_pts([P(0.9, 1.45), P(2.2, 2.6)], 2),                                 # shoulder R
        ]
        hm = A.masks["hand"]
        ys, xs = np.nonzero(hm)
        if len(xs):
            hx, hy = xs.mean(), ys.mean()
            groups.append(poly_pts([(hx, hy - 1.7 * d), (hx - 0.2 * d, hy + 0.6 * d)], 2))   # finger axis
            groups.append(poly_pts([(hx + math.cos(t) * 0.6 * d, hy + 0.25 * d + math.sin(t) * 0.7 * d)
                                    for t in np.linspace(0, 2 * math.pi, 40)], 2))            # palm
        rng = self.rng
        for i, g in enumerate(groups):
            if not g:
                continue
            self._move(ops, *g[0])
            for (r, c) in g:
                ch = CIDX[rng.choice(CON_CHARS)] if i != 0 else CIDX["."]
                ops.append((1, r, c, int(ch), 0.38))
                self.con_ch[r, c], self.con_b[r, c] = ch, 0.38
        return Stage(STAGE_NAMES[0], ops, 0)

    # ---- stage 2: face -------------------------------------------------------------------
    def _face(self):
        ops = []
        st = sorted(self.strokes[REG_FACE], key=lambda p: -len(p))
        k = max(1, len(st) * 2 // 5)
        major, minor = st[:k], sorted(st[k:], key=lambda p: (p[0][0], p[0][1]))
        self._stroke_ops(ops, major, 0.55)
        self._stroke_ops(ops, minor, 0.55)
        face = self._region(REG_FACE)
        self._tone_ops(ops, face, [(0.5, 0.55)])
        return Stage(STAGE_NAMES[1], ops, 0)

    # ---- stage 3: eyes ----------------------------------------------------------------------
    def _eyes(self):
        ops = []
        A = self.A
        eye = self._region(REG_EYE)
        rs, cs = np.nonzero(eye)
        if len(rs) == 0:
            return Stage(STAGE_NAMES[2], ops, 0)
        xmid = np.median(cs)
        for side in (0, 1):
            sm = eye & ((np.arange(self.C)[None, :] < xmid) if side == 0 else (np.arange(self.C)[None, :] >= xmid))
            ys, xs = np.nonzero(sm)
            if len(xs) == 0:
                continue
            cy, cx = ys.mean(), xs.mean()
            paths = [p for p in self.strokes[REG_EYE] if sm[p[len(p) // 2]]]
            self._stroke_ops(ops, paths, 0.8)
            # iris fill from the centre outwards (concentric)
            cells = sorted(zip(ys.tolist(), xs.tolist()),
                           key=lambda p: (p[0] - cy) ** 2 * 3 + (p[1] - cx) ** 2)
            self._move(ops, int(round(cy)), int(round(cx)))
            for (r, c) in cells:
                if self.ol_ch[r, c] == 0 and self.tone_ch[r, c] > 0:
                    self._put(ops, r, c, self.tone_ch[r, c], self.tone_b[r, c] * 0.8)
            ops.append((2, int(round(cy)), int(round(cx)), 0, 0.0))
        return Stage(STAGE_NAMES[2], ops, 0)

    # ---- stage 4: hair ---------------------------------------------------------------------------
    def _hair(self):
        ops = []
        A = self.A
        hair = self._region(REG_HAIR)
        rs, cs = np.nonzero(hair)
        root = (rs.min() + 0.30 * (rs.max() - rs.min()), cs.mean()) if len(rs) else (0, 0)
        oriented = []
        for p in self.strokes[REG_HAIR]:
            d0 = (p[0][0] - root[0]) ** 2 + ((p[0][1] - root[1]) * 0.6) ** 2
            d1 = (p[-1][0] - root[0]) ** 2 + ((p[-1][1] - root[1]) * 0.6) ** 2
            oriented.append(p if d0 <= d1 else p[::-1])          # draw root -> tip

        def ang(p):
            return math.atan2(p[0][0] - root[0], (p[0][1] - root[1]) * 0.6)

        long_ = sorted([p for p in oriented if len(p) >= 7], key=ang)
        short = sorted([p for p in oriented if len(p) < 7], key=ang)
        self._stroke_ops(ops, long_, 0.65)
        self._stroke_ops(ops, short, 0.65)
        self._tone_ops(ops, hair, [(0.4, 0.55), (0.7, 0.7), (1.0, 0.85)])
        return Stage(STAGE_NAMES[3], ops, 0)

    # ---- stage 5: hand ------------------------------------------------------------------------------
    def _hand(self):
        ops = []
        st = sorted(self.strokes[REG_HAND], key=lambda p: (-len(p) // 4, p[0][1]))
        self._stroke_ops(ops, st, 0.6)
        self._tone_ops(ops, self._region(REG_HAND), [(0.5, 0.55), (1.0, 0.8)])
        return Stage(STAGE_NAMES[4], ops, 0)

    # ---- stage 6: clothing ------------------------------------------------------------------------------
    def _cloth(self):
        ops = []
        st = sorted(self.strokes[REG_CLOTH], key=lambda p: (-len(p) // 6, p[0][1]))
        self._stroke_ops(ops, st, 0.6)
        cl = self._region(REG_CLOTH)
        self._tone_ops(ops, cl, [(1.0, 0.7)])
        self._shadow_ops(ops, cl)
        return Stage(STAGE_NAMES[5], ops, 0)

    # ---- stage 7: final shading / refinement ----------------------------------------------------------------
    def _final(self):
        ops = []
        A = self.A
        # (a) darker shadows around hair, face, hand, neck
        for lab in (REG_HAIR, REG_FACE, REG_HAND):
            self._shadow_ops(ops, self._region(lab))
        # (b) erase construction lines (sweeping eraser, top to bottom)
        rs, cs = np.nonzero(self.con_ch > 0)
        order = sorted(zip(rs.tolist(), cs.tolist()), key=lambda p: (p[0] // 3, p[1]))
        for (r, c) in order:
            ops.append((1, r, c, 0, 0.0))
            if (len(ops) % 9) == 0:
                self._move(ops, r, c)
        # (c) re-trace: strengthen lines & tones to final contrast
        diff = (self.sim_ch != self.fin_ch) | (np.abs(self.sim_b - self.fin_b) > 1e-3)
        diff &= A.subject
        for lab in (REG_HAIR, REG_FACE, REG_HAND, REG_CLOTH, REG_EYE):
            m = diff & (A.reg == lab)
            for s in hatch_strokes(m, self.cw, self.chh, angle=72):
                self._move(ops, *s[0])
                for (r, c) in s:
                    self._put(ops, r, c, self.fin_ch[r, c], self.fin_b[r, c])
        return Stage(STAGE_NAMES[6], ops, 0)


# --------------------------------------------------------------------------
# 3. ANIMATION ENGINE (shared by terminal + video)
# --------------------------------------------------------------------------
@dataclass
class FrameState:
    idx: int
    total: int
    phase: str                   # boot | draw | pause | done
    stage: int                   # 0..7 (stage in progress, 1-based; 0 = none)
    stage_progress: float
    progress: float
    ch: np.ndarray
    br: np.ndarray
    cursor: tuple
    log: list
    hud_alpha: float
    banner: str
    col: np.ndarray = None


class Engine:
    def __init__(self, planner: Planner, src_size, cols, rows, log_extra=()):
        self.p = planner
        self.R, self.C = rows, cols
        n_ops = sum(len(s.ops) for s in planner.stages)
        n_strokes = sum(len(v) for v in planner.strokes.values())
        self.total = BOOT_FRAMES + sum(s.frames + PAUSE_FRAMES for s in planner.stages) + END_FRAMES
        self.log = [
            ("PS C:\\gojo> python gojo_terminal_sketch.py", 0),
            ("INITIALIZING ART ENGINE...", 14),
            (f"[ OK ] reference image loaded ({src_size[0]}x{src_size[1]})", 28),
            ("[ OK ] edges / contours / tones analysed", 40),
            ("[ OK ] segmented hair, face, eyes, hand, collar", 52),
            (f"[ OK ] {n_strokes} strokes / {n_ops} marks planned", 64),
            (f"[ OK ] canvas mounted: {cols}x{rows} cells", 76),
        ]

    def run(self):
        R, C = self.R, self.C
        art_ch = np.zeros((R, C), np.int16)
        art_b = np.zeros((R, C), np.float32)
        con_ch = np.zeros((R, C), np.int16)
        con_b = np.zeros((R, C), np.float32)
        ch = np.zeros((R, C), np.int16)
        br = np.zeros((R, C), np.float32)
        col = np.zeros((R, C, 3), np.uint8)
        cursor = None
        f = 0
        ns = len(self.p.stages)

        def comp(r, c):
            if art_ch[r, c] > 0:
                ch[r, c], br[r, c] = art_ch[r, c], art_b[r, c]
                col[r, c] = self.p.A.cellcol[r, c]
            else:
                ch[r, c], br[r, c] = con_ch[r, c], con_b[r, c]
                col[r, c] = CON_COL

        def state(phase, stage, sp, alpha=1.0, banner=""):
            return FrameState(f, self.total, phase, stage, sp, min(1.0, f / self.total),
                              ch, br, cursor, self.log, alpha, banner, col)

        for i in range(BOOT_FRAMES):
            yield state("boot", 0, i / BOOT_FRAMES)
            f += 1
        for si, st in enumerate(self.p.stages):
            self.log.append((f"> STAGE {si + 1}/{ns}  {st.name}", f))
            n, done = len(st.ops), 0
            phase_off = self.p.rng.random() * 6.28
            k = 4 + (si % 3)
            for t in range(1, st.frames + 1):
                u = t / st.frames
                fu = 0.8 * u + 0.2 * smoothstep(u) + 0.55 * math.sin(2 * math.pi * k * u + phase_off) / (2 * math.pi * k)
                fu = 0.8 * u + 0.2 * smoothstep(u) + 0.55 * (math.sin(2 * math.pi * k * u + phase_off) - math.sin(phase_off)) / (2 * math.pi * k)
                target = n if t == st.frames else min(n, max(done, int(round(n * fu))))
                for (kind, r, c, a, b) in st.ops[done:target]:
                    if kind == 0:
                        art_ch[r, c], art_b[r, c] = a, b
                        comp(r, c)
                    elif kind == 1:
                        con_ch[r, c], con_b[r, c] = a, b
                        comp(r, c)
                    else:
                        cursor = (r, c)
                    if kind != 2:
                        cursor = (r, c)
                done = target
                yield state("draw", si + 1, u)
                f += 1
            self.log.append((f"[ OK ] stage {si + 1} complete", f))
            for i in range(PAUSE_FRAMES):
                yield state("pause", si + 1, 1.0)
                f += 1
        # final reveal - guarantee exact target
        ch[:], br[:] = self.p.fin_ch, self.p.fin_b
        col[:] = self.p.A.cellcol
        cursor = None
        self.log.append(("[ OK ] ARTWORK COMPLETED", f))
        msg = "ARTWORK COMPLETED"
        for i in range(END_FRAMES):
            u = i / (END_FRAMES - 1)
            alpha = 1.0 - 0.8 * smoothstep(min(1.0, max(0.0, (i - 30) / 60)))
            typed = msg[:int(max(0, i - 10) / 2.0)]
            pulse = 1.0 + 0.10 * math.sin(math.pi * min(1.0, i / 70))
            fs = state("done", ns, 1.0, alpha, typed)
            fs.br = np.clip(self.p.fin_b * pulse, 0, 1)
            fs.col = col
            fs.cursor = (-1, -1) if (i // 8) % 2 == 0 else None
            yield fs
            f += 1


# --------------------------------------------------------------------------
# 4a. TERMINAL RENDERER (ANSI)
# --------------------------------------------------------------------------
def gray_code(b):
    if b <= 0.02:
        return 233
    if b >= 0.97:
        return 231
    return 232 + int(b * 22.9)


class TerminalRenderer:
    def __init__(self, cols, rows, term_cols, term_rows):
        self.C, self.R = cols, rows
        self.x0 = max(0, (term_cols - cols) // 2)
        self.y0 = 2
        self.tc, self.tr = term_cols, term_rows
        self.prev = [None] * rows
        self.prev_hud = ("", "")
        try:
            import colorama
            colorama.just_fix_windows_console()
        except Exception:
            os.system("")      # enables VT mode on Windows 10/11 consoles

    def start(self):
        sys.stdout.write("\x1b[?1049h\x1b[?25l\x1b[48;5;233m\x1b[2J")
        sys.stdout.flush()

    def stop(self):
        sys.stdout.write("\x1b[0m\x1b[?25h\x1b[?1049l")
        sys.stdout.flush()

    def _row(self, ch_row, br_row, col_row):
        out, last = [], None
        for c, b, k in zip(ch_row, br_row, col_row):
            if c == 0:
                out.append(" ")
                continue
            rgb = (int(k[0] * b), int(k[1] * b), int(k[2] * b))
            if rgb != last:
                out.append(f"\x1b[38;2;{rgb[0]};{rgb[1]};{rgb[2]}m")
                last = rgb
            out.append(CHARS[c])
        return "".join(out)

    def draw(self, fs: FrameState):
        ch, br, col = fs.ch.copy(), fs.br.copy(), fs.col.copy()
        if fs.cursor is not None and fs.phase != "boot":
            blink = fs.phase == "draw" or (fs.idx // 6) % 2 == 0
            r, c = fs.cursor
            if blink and 0 <= r < self.R and 0 <= c < self.C:
                ch[r, c], br[r, c], col[r, c] = CIDX[CURSOR], 0.9, (255, 255, 255)
        buf = []
        for r in range(self.R):
            key = (ch[r].tobytes(), br[r].round(2).tobytes(), col[r].tobytes())
            if self.prev[r] != key:
                self.prev[r] = key
                buf.append(f"\x1b[{self.y0 + r + 1};{self.x0 + 1}H" + self._row(ch[r], br[r], col[r]))
        # HUD
        pct = int(fs.progress * 100)
        if fs.phase == "boot":
            top = "INITIALIZING ART ENGINE" + "." * (1 + (fs.idx // 8) % 3)
        elif fs.phase == "done":
            top = "ARTWORK COMPLETED"[:len(fs.banner)] if fs.banner else ""
            top = fs.banner
        else:
            top = f"STAGE {fs.stage}/7  {SHORT_NAMES[fs.stage - 1].upper()}"
        wbar = max(10, min(40, self.tc - 20))
        filled = int(wbar * fs.progress)
        bar = "[" + "#" * filled + "-" * (wbar - filled) + f"] {pct:3d}%"
        hud = (top, bar)
        if hud != self.prev_hud:
            self.prev_hud = hud
            buf.append(f"\x1b[1;1H\x1b[2K\x1b[38;5;250m" + top.center(self.tc)[:self.tc])
            buf.append(f"\x1b[{self.tr};1H\x1b[2K\x1b[38;5;244m" + bar.center(self.tc)[:self.tc])
        if fs.phase == "boot":       # typed boot log in the canvas area
            lines = []
            for text, start in fs.log:
                if fs.idx >= start:
                    lines.append(text[:max(0, (fs.idx - start) * 3)])
            for i, ln in enumerate(lines[-8:]):
                buf.append(f"\x1b[{self.y0 + 2 + i};3H\x1b[2K\x1b[38;5;246m" + ln[:self.tc - 4])
        elif fs.idx == BOOT_FRAMES:
            for i in range(10):
                buf.append(f"\x1b[{self.y0 + 2 + i};3H\x1b[2K")
            self.prev = [None] * self.R
        sys.stdout.write("".join(buf))
        sys.stdout.flush()


# --------------------------------------------------------------------------
# 4b. VIDEO RENDERER (Pillow + NumPy -> FFmpeg)
# --------------------------------------------------------------------------
def find_font(size):
    for p in ("C:/Windows/Fonts/consola.ttf", "C:/Windows/Fonts/lucon.ttf",
              "/System/Library/Fonts/Menlo.ttc",
              "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
              "/usr/share/fonts/dejavu/DejaVuSansMono.ttf",
              "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf"):
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def build_atlas(cw, chh, fsize):
    font = find_font(fsize)
    atlas = np.zeros((len(CHARS), chh, cw), np.float32)
    for i, c in enumerate(CHARS):
        im = Image.new("L", (cw, chh), 0)
        d = ImageDraw.Draw(im)
        if c == CURSOR:
            d.rectangle([0, 1, cw - 2, chh - 2], fill=255)
        elif c != " ":
            d.text((cw / 2, chh / 2), c, font=font, fill=255, anchor="mm")
        atlas[i] = np.asarray(im, np.float32) / 255.0
    return atlas


class VideoRenderer:
    BG = np.array([12, 12, 13], np.float32)
    FG = np.array([236, 236, 238], np.float32)

    def __init__(self, cols, rows, cw, chh):
        self.C, self.R, self.cw, self.chh = cols, rows, cw, chh
        self.atlas = build_atlas(cw, chh, 11)
        self.aw, self.ah = cols * cw, rows * chh
        self.ax = (VIDEO_W - self.aw) // 2
        self.ay = 44
        self.f_small = find_font(16)
        self.f_mid = find_font(19)
        self.f_big = find_font(30)
        self.base = self._make_base()

    def _make_base(self):
        im = Image.new("RGB", (VIDEO_W, VIDEO_H), tuple(int(x) for x in self.BG))
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, VIDEO_W, 36], fill=(30, 30, 31))
        x = 24
        for i, t in enumerate(("PROBLEMS", "OUTPUT", "DEBUG CONSOLE", "TERMINAL", "PORTS")):
            col = (235, 235, 235) if t == "TERMINAL" else (140, 140, 140)
            d.text((x, 10), t, font=self.f_small, fill=col)
            w = d.textlength(t, font=self.f_small)
            if t == "TERMINAL":
                d.line([x, 34, x + w, 34], fill=(220, 220, 220), width=2)
            x += w + 34
        d.text((VIDEO_W - 380, 10), "python  gojo_terminal_sketch_color.py", font=self.f_small, fill=(120, 120, 120))
        d.line([0, 36, VIDEO_W, 36], fill=(52, 52, 54), width=1)
        d.rectangle([0, VIDEO_H - 30, VIDEO_W, VIDEO_H], fill=(24, 24, 25))
        # canvas frame (subtle corner marks)
        x0, y0, x1, y1 = self.ax - 10, self.ay - 6, self.ax + self.aw + 10, self.ay + self.ah + 6
        for (a, b, dx, dy) in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
            d.line([a, b, a + 22 * dx, b], fill=(70, 70, 72), width=1)
            d.line([a, b, a, b + 22 * dy], fill=(70, 70, 72), width=1)
        # soft vignette
        arr = np.asarray(im, np.float32)
        yy, xx = np.mgrid[0:VIDEO_H, 0:VIDEO_W]
        r = np.sqrt(((xx - VIDEO_W / 2) / (VIDEO_W / 2)) ** 2 + ((yy - VIDEO_H / 2) / (VIDEO_H / 2)) ** 2)
        arr *= (1.0 - 0.22 * np.clip(r - 0.5, 0, 1))[..., None]
        return arr.astype(np.uint8)

    # ----------------------------------------------------------------------
    def render(self, fs: FrameState):
        ch, br, col = fs.ch, fs.br, fs.col
        if fs.cursor is not None and fs.phase != "boot":
            ch, br, col = ch.copy(), br.copy(), col.copy()
            blink = fs.phase == "draw" or (fs.idx // 6) % 2 == 0
            r, c = fs.cursor
            if blink and 0 <= r < self.R and 0 <= c < self.C:
                ch[r, c], br[r, c], col[r, c] = CIDX[CURSOR], 0.95, (255, 255, 255)
        g = self.atlas[ch] * br[:, :, None, None]
        art = g.transpose(0, 2, 1, 3).reshape(self.R * self.chh, self.C * self.cw)
        colpix = np.repeat(np.repeat(col, self.chh, axis=0), self.cw, axis=1).astype(np.float32)
        img = art[..., None] * colpix
        glow = cv2.GaussianBlur(img, (0, 0), 3.0) * 0.45
        frame = self.base.copy()
        y0, x0 = self.ay, self.ax
        region = frame[y0:y0 + self.ah, x0:x0 + self.aw].astype(np.float32) + img + glow
        frame[y0:y0 + self.ah, x0:x0 + self.aw] = np.clip(region, 0, 255).astype(np.uint8)
        im = Image.fromarray(frame)
        d = ImageDraw.Draw(im)
        self._hud(d, fs)
        return np.asarray(im)

    def _hud(self, d, fs):
        a = fs.hud_alpha
        def col(v):
            return tuple(int(12 + (v - 12) * a) for _ in range(3))
        # ---- left: terminal log -----------------------------------------
        y = 62
        lines = []
        for text, start in fs.log:
            if fs.idx >= start:
                n = max(0, (fs.idx - start) * 3)
                lines.append(text[:n])
        for text in lines[-30:]:
            shade = 235 if text.startswith(">") or "INITIAL" in text or "COMPLETED" in text else 150
            d.text((36, y), text[:54], font=self.f_small, fill=col(shade))
            y += 24
        if fs.phase in ("boot", "draw", "pause") and (fs.idx // 8) % 2 == 0:
            d.text((36, y), "█", font=self.f_small, fill=col(200))
        # ---- right: stage checklist -----------------------------------------
        x = VIDEO_W - 540
        d.text((x, 62), "ART ENGINE", font=self.f_mid, fill=col(235))
        d.line([x, 92, x + 470, 92], fill=col(70), width=1)
        for i, n in enumerate(SHORT_NAMES):
            if fs.phase == "done" or (fs.stage > i + 1) or (fs.stage == i + 1 and fs.phase == "pause"):
                mark, v = "[x]", 170
            elif fs.stage == i + 1:
                mark, v = "[>]", 240
            else:
                mark, v = "[ ]", 90
            d.text((x, 108 + i * 30), f"{mark} {i + 1}. {n}", font=self.f_mid, fill=col(v))
        py = 108 + 7 * 30 + 30
        d.text((x, py), "STAGE", font=self.f_small, fill=col(130))
        self._bar(d, x + 90, py + 3, 380, 12, fs.stage_progress if fs.phase != "boot" else 0, col)
        d.text((x, py + 34), "TOTAL", font=self.f_small, fill=col(130))
        self._bar(d, x + 90, py + 37, 380, 12, fs.progress, col)
        d.text((x, py + 70), f"frame {fs.idx + 1:04d}/{fs.total:04d}   {fs.progress * 100:5.1f}%",
               font=self.f_small, fill=col(110))
        d.text((x, py + 96), f"pencil: 2B   mode: full colour",
               font=self.f_small, fill=col(90))
        # ---- boot title in the canvas -----------------------------------------------
        if fs.phase == "boot":
            t = "INITIALIZING ART ENGINE" + "." * (1 + (fs.idx // 8) % 3)
            w = d.textlength(t, font=self.f_big)
            cx = VIDEO_W // 2
            d.text((cx - w / 2, 480), t, font=self.f_big, fill=(225, 225, 225))
            self._bar(d, cx - 220, 534, 440, 10, fs.stage_progress, lambda v: (v, v, v))
        # ---- status bar -----------------------------------------------------------------------
        if fs.phase == "done":
            msg = "  ".join(fs.banner)
            w = d.textlength(msg, font=self.f_mid)
            d.text(((VIDEO_W - w) / 2, VIDEO_H - 27), msg, font=self.f_mid, fill=(235, 235, 235))
        else:
            name = SHORT_NAMES[fs.stage - 1].upper() if fs.stage else "STARTUP"
            d.text((20, VIDEO_H - 25), f"●  PENCIL 2B    {name}", font=self.f_small, fill=(170, 170, 170))
            t = f"{int(fs.idx / FPS) // 60:02d}:{int(fs.idx / FPS) % 60:02d}"
            d.text((VIDEO_W - 90, VIDEO_H - 25), t, font=self.f_small, fill=(170, 170, 170))

    @staticmethod
    def _bar(d, x, y, w, h, p, col):
        d.rectangle([x, y, x + w, y + h], outline=col(100), width=1)
        d.rectangle([x + 2, y + 2, x + 2 + int((w - 4) * max(0, min(1, p))), y + h - 2], fill=col(220))


class VideoWriter:
    def __init__(self, path):
        self.proc = None
        self.cv = None
        try:
            import imageio_ffmpeg
            exe = imageio_ffmpeg.get_ffmpeg_exe()
            cmd = [exe, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                   "-s", f"{VIDEO_W}x{VIDEO_H}", "-r", str(FPS), "-i", "-", "-an",
                   "-c:v", "libx264", "-preset", "medium", "-crf", "16",
                   "-pix_fmt", "yuv420p", "-movflags", "+faststart", path]
            self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        except Exception as e:       # fallback: OpenCV (mp4v)
            print(f"[warn] imageio-ffmpeg unavailable ({e}); falling back to OpenCV mp4v")
            self.cv = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"), FPS, (VIDEO_W, VIDEO_H))

    def write(self, rgb):
        if self.proc:
            self.proc.stdin.write(np.ascontiguousarray(rgb).tobytes())
        else:
            self.cv.write(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))

    def close(self):
        if self.proc:
            self.proc.stdin.close()
            self.proc.wait()
        else:
            self.cv.release()


# --------------------------------------------------------------------------
# Build + run
# --------------------------------------------------------------------------
def build_engine(img, cols, cell_w, cell_h, seed):
    H, W = img.shape[:2]
    rows = int(round(cols * (H / W) * cell_w / cell_h))
    by = int(round(6 * cell_h / cell_w))
    A = Analysis(img, cols, rows, bx=6, by=by)
    P = Planner(A, cell_w, cell_h, seed=seed)
    return A, P, Engine(P, (W, H), cols, rows)


def make_video(img, out_path, seed):
    cw, chh, cols = 7, 12, 112
    A, P, eng = build_engine(img, cols, cw, chh, seed)
    vr = VideoRenderer(cols, A.R, cw, chh)
    vw = VideoWriter(out_path)
    t0 = time.time()
    for fs in eng.run():
        vw.write(vr.render(fs))
        if fs.idx % 30 == 0:
            pct = 100 * fs.idx / fs.total
            print(f"\r  rendering video: {pct:5.1f}%  ({fs.idx}/{fs.total} frames)", end="", flush=True)
    vw.close()
    print(f"\r  rendering video: 100.0%  -> {out_path}  ({eng.total / FPS:.1f}s, {time.time() - t0:.0f}s to render)")


def play_terminal(img, seed):
    size = shutil.get_terminal_size((120, 40))
    avail_r, avail_c = size.lines - 4, size.columns - 2
    cols = max(40, min(112, avail_c, int(avail_r / 0.625)))
    A, P, eng = build_engine(img, cols, 1, 2, seed)
    tr = TerminalRenderer(cols, A.R, size.columns, size.lines)
    tr.start()
    try:
        t0 = time.perf_counter()
        for fs in eng.run():
            tr.draw(fs)
            delay = t0 + (fs.idx + 1) / FPS - time.perf_counter()
            if delay > 0:
                time.sleep(delay)
        time.sleep(2.0)
    except KeyboardInterrupt:
        pass
    finally:
        tr.stop()


def main():
    ap = argparse.ArgumentParser(description="Gojo terminal sketch animation + MP4 exporter")
    ap.add_argument("--image", default="gojo.jpg", help="reference image path")
    ap.add_argument("--out", default=OUT_NAME, help="output MP4 path")
    ap.add_argument("--no-video", action="store_true", help="skip MP4 export")
    ap.add_argument("--no-terminal", action="store_true", help="skip live terminal playback")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--debug-masks", action="store_true", help="save segmentation preview and exit")
    args = ap.parse_args()

    img = cv2.imread(args.image)
    if img is None:
        sys.exit(f"Cannot read image: {args.image}")
    if args.debug_masks:
        A = Analysis(img, 112, 82, 6, 10)
        cv2.imwrite("debug_masks.png", A.debug_image())
        print("saved debug_masks.png")
        return
    if not args.no_video:
        make_video(img, args.out, args.seed)
    if not args.no_terminal:
        play_terminal(img, args.seed)


if __name__ == "__main__":
    main()
